"""Run one loan file from documents to draft note, in this order:

  1. read PDFs              (pdf_reader)        -> text lines and tables
  2. parse the statement    (statement_parser)  -> transactions, period, opening balance
  3. AI reading             (ai_extractor)      -> slip net pay, transaction labels
  4. calculate              (calculations)      -> income, EMIs, FOIR, average balance, bounces
  5. check the policy       (rules)             -> R1-R8 results and the recommendation
  6. write the note         (note_writer)       -> AI wording checked by code, or a template

A failure in any step becomes a warning and the affected facts become
unknown, which leads to REFER. Nothing is guessed.
"""

import hashlib
import json
import logging
import time
from decimal import Decimal

from app import calculations as calc
from app import config
from app.ai_extractor import label_transactions, read_salary_slip
from app import working as w
from app.alerts import build_alerts
from app.suggestion import largest_loan
from app.formatting import indian_digits, inr
from app.identity import check_identity
from app.llm_client import AIError, QuotaExceeded
from app.models import AnalysisResult, Application, Fact, SlipFacts, Source, Statement
from app.note_writer import write_note
from app.pdf_reader import PdfReadError, read_pdf
from app.rules import RuleInputs, check_rules, decide
from app.statement_parser import UnknownLayoutError, parse_statement

log = logging.getLogger("loan_desk.usage")


def money(x: Decimal | None) -> str | None:
    return inr(x)   # Indian format, e.g. Rs 1,33,097.51


def analyse(application: Application, slip_pdf: bytes, statement_pdf: bytes) -> AnalysisResult:
    started = time.perf_counter()
    warnings: list[str] = []
    tokens = 0

    # 1-2. Bank statement: Python only
    statement: Statement | None = None
    try:
        statement = parse_statement(read_pdf(statement_pdf, "The bank statement"))
    except (PdfReadError, UnknownLayoutError) as exc:
        warnings.append(str(exc))

    # 3a. Salary slip: AI reads it, code verifies the amount is printed on it
    slip = SlipFacts()
    try:
        slip, slip_warnings, used = read_salary_slip(read_pdf(slip_pdf, "The salary slip"))
        warnings += slip_warnings
        tokens += used
    except PdfReadError as exc:
        warnings.append(str(exc))
    except QuotaExceeded:
        raise                     # out of quota: say so; never a REFER draft made without the AI
    except AIError as exc:
        warnings.append(f"Salary slip not read: {exc}")

    # 3b. Transaction labels: AI labels, code checks
    labelled = False
    if statement:
        try:
            label_warnings, used = label_transactions(statement.transactions)
            warnings += label_warnings
            tokens += used
            labelled = True
        except QuotaExceeded:
            raise
        except AIError as exc:
            warnings.append(f"Statement lines not labelled: {exc}")

    # 4. Calculations (each fact stays None when it cannot be known)
    new_emi = calc.calculate_emi(application.loan_amount, application.tenure_months)
    months_required = calc.required_months(application.application_date)
    txns = statement.transactions if statement else []
    months_with_lines = {f"{t.date.year}-{t.date.month:02d}" for t in txns}
    months_covered = [m for m in calc.months_covered(statement.period_start, statement.period_end)
                      if m in months_with_lines] if statement else []

    income, salary_by_month = (calc.monthly_income(txns, months_covered) if labelled else (None, {}))
    found_emis, undeclared, declared_missing, existing_total, bounces = [], None, [], None, None
    if labelled:
        found_emis = calc.find_existing_emis(txns)
        undeclared, declared_missing = calc.compare_with_declared(found_emis, application.declared_emis)
        existing_total = calc.existing_emi_total(found_emis, declared_missing)
        bounces = calc.group_bounces(txns)
    foir = calc.calculate_foir(existing_total, new_emi, income) if existing_total is not None else None
    checks = [f"Recurring debit not counted as an EMI, please check: {r['narration']} "
              f"({inr(r['amount'])} in {r['months']} months)"
              for r in (calc.recurring_debits_not_emi(txns) if labelled else [])]
    checks += [e["changed"] for e in found_emis if e.get("changed") and not e.get("declared_old_amount")]
    checks += [f"{e['lender']}: declared EMI {inr(e['declared_old_amount'])}, but the statement shows "
               f"{inr(e['monthly_amount'])} since {e['changed_in']}. Treated as declared; FOIR uses "
               f"{inr(e['monthly_amount'])}" for e in found_emis if e.get("declared_old_amount")]
    warnings += sorted({e["warning"] for e in found_emis if e.get("warning")})

    average = breaks = None
    break_details = []
    if statement and statement.opening_balance is not None:
        break_details = calc.balance_break_details(statement.opening_balance, txns)
        breaks = [b["txn"] for b in break_details]
        if statement.period_start and statement.period_end:
            average = calc.average_daily_balance(statement.opening_balance, txns,
                                                 statement.period_start, statement.period_end)
    elif statement:
        warnings.append("The opening balance was not found, so balances and the average cannot be checked.")

    identity_problems = check_identity(
        application.name, slip.employee_name, statement.account_holder if statement else None,
        slip.account_last4, statement.account_number if statement else None)

    alerts = build_alerts(break_details, undeclared or [], existing_total, new_emi, income, foir,
                          slip.net_pay, identity_problems)

    # 5. Rules and recommendation
    inputs = RuleInputs(
        income=income, foir=foir, bounce_count=len(bounces) if bounces is not None else None,
        average_balance=average, new_emi=new_emi, slip_net_pay=slip.net_pay,
        months_covered=months_covered, months_required=months_required,
        balance_break_count=len(breaks) if breaks is not None else None,
        undeclared_emis=[calc.emi_label(e) for e in undeclared] if undeclared is not None else None,
        identity_problems=identity_problems,
    )
    rules = check_rules(inputs)
    decision = decide(rules)
    suggestion = largest_loan(inputs, rules, existing_total, application.tenure_months)

    # Facts shown to the officer, each with its sources
    def lines_of(items):
        return [t.source for t in items]

    facts = [
        Fact(name="Net monthly income (median salary credit)", value=money(income),
             status="ok" if income is not None else "missing",
             sources=lines_of(t for t in txns if t.label == "salary"),
             note="Salary by month: " + ", ".join(f"{m}: {indian_digits(v)}" for m, v in salary_by_month.items()),
             working=w.income_working(salary_by_month, income) if income is not None else ""),
        Fact(name="Salary slip net pay", value=money(slip.net_pay),
             status="ok" if slip.net_pay is not None else "missing",
             sources=[slip.net_pay_source] if slip.net_pay_source else []),
        Fact(name="Existing EMIs (statement + declared elsewhere)", value=money(existing_total),
             status="ok" if existing_total is not None else "missing",
             sources=[s for e in found_emis for s in lines_of(e["lines"])],
             note="; ".join([calc.emi_label(e) for e in found_emis] +
                            [f"{d.lender} ({inr(d.monthly_amount)} a month, declared, not in statement)"
                             for d in declared_missing]),
             working=w.emis_working(found_emis, declared_missing, existing_total) if existing_total is not None else ""),
        Fact(name=f"New EMI ({config.ANNUAL_INTEREST_RATE.normalize():f}% a year)", value=money(new_emi),
             sources=[Source(document="application", line_text=
                             f"Loan {inr(application.loan_amount)} over {application.tenure_months} months")],
             working=w.new_emi_working(application.loan_amount, application.tenure_months, new_emi)),
        Fact(name="FOIR", value=f"{foir * 100:.2f}%" if foir is not None else None,
             status="ok" if foir is not None else "missing",
             working=w.foir_working([e["monthly_amount"] for e in found_emis] +
                                    [d.monthly_amount for d in declared_missing], new_emi, income, foir)
             if foir is not None else ""),
        Fact(name="Average daily balance", value=money(average), status="ok" if average is not None else "missing",
             sources=[statement.opening_source] if statement and statement.opening_source else [],
             working=w.average_working(statement.period_start, statement.period_end, average)
             if average is not None else ""),
        Fact(name="Bounces", value=str(len(bounces)) if bounces is not None else None,
             status="ok" if bounces is not None else "missing",
             sources=[s for g in (bounces or []) for s in lines_of(g)]),
        Fact(name="Months covered", value=", ".join(months_covered) or None,
             status="ok" if months_covered else "missing"),
        Fact(name="Identity check (form, slip, statement)",
             value="Names and account digits match" if not identity_problems else "; ".join(identity_problems),
             status="ok" if not identity_problems else "uncertain",
             sources=[Source(document="application", line_text=f"Name: {application.name}")]
             + ([Source(document="bank_statement", page=1, line_text=f"Account holder: {statement.account_holder}, "
                        f"account {statement.account_number}")] if statement else [])
             + ([Source(document="salary_slip", line_text=f"Employee: {slip.employee_name}, account ending "
                        f"{slip.account_last4}")] if slip.employee_name or slip.account_last4 else [])),
        Fact(name="Running-balance breaks", value=str(len(breaks)) if breaks is not None else None,
             status="ok" if breaks is not None else "missing", sources=lines_of(breaks or [])),
    ]

    # 6. Note: facts text is the ONLY thing the AI may use
    facts_text = "\n".join(
        [f"Applicant: {application.name}. Loan {money(application.loan_amount)} over {application.tenure_months} months."]
        + [f"- {f.name}: {f.value if f.value is not None else 'not available'}" for f in facts]
        + [f"- {r.rule_id} {r.status}: {r.title}. {r.detail}" for r in rules])
    note, used = write_note(facts_text, decision, rules)
    tokens += used

    seconds = round(time.perf_counter() - started, 2)
    # Usage log: tokens per applicant (cached AI answers count 0). Never logs the key or documents.
    log.info("applicant=%s model=%s tokens=%d seconds=%.2f decision=%s note=%s",
             application.applicant_id or "upload", config.GROQ_MODEL, tokens, seconds, decision, note.written_by)
    key_facts = {
        "monthly_income": str(income) if income is not None else None,
        "slip_net_pay": str(slip.net_pay) if slip.net_pay is not None else None,
        "existing_emis_total": str(existing_total) if existing_total is not None else None,
        "new_emi": str(new_emi),
        "foir_percent": f"{foir * 100:.2f}" if foir is not None else None,
        "average_balance": str(average) if average is not None else None,
        "bounce_count": len(bounces) if bounces is not None else None,
        "months_covered": months_covered,
        "balance_breaks": len(breaks) if breaks is not None else None,
        "undeclared_emis": [e["lender"] for e in undeclared] if undeclared is not None else None,
    }
    # Fingerprint of the draft: if the file is analysed again and this changes, an
    # officer decision recorded against the old draft is shown as outdated.
    draft = json.dumps({"decision": decision, "rules": [r.status for r in rules], "key_facts": key_facts},
                       sort_keys=True)
    return AnalysisResult(
        applicant_id=application.applicant_id, applicant_name=application.name, decision=decision,
        facts=facts, rules=rules, note=note, warnings=warnings, checks=checks, alerts=alerts, suggestion=suggestion,
        key_facts=key_facts, transactions=txns, seconds=seconds, tokens=tokens,
        draft_id=hashlib.sha256(draft.encode()).hexdigest()[:12])
