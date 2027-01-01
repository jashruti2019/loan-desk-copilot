"""End-to-end tests of app/pipeline.py with a FAKE AI (no network, no key needed).

The fake labeller below uses simple keywords. It exists only to test the
plumbing offline; the real app uses the Groq model.
"""

import json
from pathlib import Path

import pytest

from app import ai_extractor, config, note_writer
from app.models import Application
from app.pipeline import analyse

D01 = Path(__file__).resolve().parents[2] / "data" / "dev" / "D01"


def load_d01():
    return (Application.model_validate(json.loads((D01 / "application.json").read_text())),
            (D01 / "salary_slip.pdf").read_bytes(), (D01 / "bank_statement.pdf").read_bytes())


def fake_chat(slip_net_pay: str):
    """Build a fake chat_json that answers each of the three prompts."""
    def chat(system, user, schema, schema_name, max_tokens=4000):
        if schema_name == "salary_slip":
            return {"employee_name": "Meera Joshi", "employer": "x", "pay_month": "November 2026",
                    "net_pay": slip_net_pay, "has_one_off_items": False}, 10
        if schema_name == "statement_labels":
            labels = []
            for line in user.splitlines():
                parts = line.split(" | ")      # id | DR/CR | cleaned narration
                if len(parts) != 3:
                    continue
                gid, kind, narration = int(parts[0]), parts[1], parts[2]
                if kind == "CR" and "SALARY" in narration:
                    labels.append({"id": gid, "label": "salary"})
                elif kind == "DR" and narration.startswith("NACH DR") and "MUTUAL FUND" not in narration:
                    labels.append({"id": gid, "label": "emi"})
            return {"labels": labels}, 20
        return {"note": "not checked here"}, 5
    return chat


@pytest.fixture
def with_fake_ai(monkeypatch):
    def install(slip_net_pay="58,400.00"):
        monkeypatch.setattr(ai_extractor, "chat_json", fake_chat(slip_net_pay))
        monkeypatch.setattr(note_writer, "chat_json", fake_chat(slip_net_pay))
    return install


def test_d01_end_to_end_with_fake_ai_approves(with_fake_ai):
    with_fake_ai()
    result = analyse(*load_d01())
    assert result.decision == "APPROVE"
    assert [r.status for r in result.rules] == ["PASS"] * 8
    income = next(f for f in result.facts if f.name.startswith("Net monthly income"))
    assert income.value == "Rs 58,400.00" and len(income.sources) == 6
    assert result.note.written_by == "template"   # the fake note fails the checks, so the template is used
    assert result.tokens > 0


def test_invented_slip_amount_is_not_used(with_fake_ai):
    with_fake_ai(slip_net_pay="99,999.00")      # not printed on the slip
    result = analyse(*load_d01())
    assert next(r for r in result.rules if r.rule_id == "R5").status == "UNKNOWN"
    assert result.decision == "REFER"
    assert any("net pay" in w and "not used" in w for w in result.warnings)


def test_no_api_key_gives_clear_error_and_refer(monkeypatch):
    monkeypatch.setattr(config, "GROQ_API_KEY", "")
    result = analyse(*load_d01())
    assert result.decision == "REFER"
    assert any("GROQ_API_KEY" in w for w in result.warnings)
    assert result.note.written_by == "template"


def test_bad_statement_pdf_gives_clear_error_and_refer(with_fake_ai):
    with_fake_ai()
    application, slip, _ = load_d01()
    result = analyse(application, slip, b"not a pdf")
    assert result.decision == "REFER"
    assert any("not a PDF" in w for w in result.warnings)


def test_slip_of_a_different_person_gives_refer(with_fake_ai):
    """Review fix 3: the slip and statement say Meera Joshi but the form says someone else."""
    with_fake_ai()
    application, slip, statement = load_d01()
    application.name = "Rahul Verma"
    result = analyse(application, slip, statement)
    r5 = next(r for r in result.rules if r.rule_id == "R5")
    assert r5.status == "UNKNOWN" and "Rahul Verma" in r5.detail
    assert result.decision == "REFER"


def test_d01_sip_is_shown_as_recurring_debit_to_check_without_changing_decision(with_fake_ai):
    """Review fix 5: the SIP is not an EMI, but the officer is asked to check it."""
    with_fake_ai()
    result = analyse(*load_d01())
    assert result.decision == "APPROVE"
    assert any("Recurring debit not counted as an EMI" in c and "MUTUAL FUND SIP" in c for c in result.checks)


def test_draft_id_is_stable_and_changes_when_the_draft_changes(with_fake_ai):
    with_fake_ai()
    application, slip, statement = load_d01()
    first, again = analyse(application, slip, statement), analyse(application, slip, statement)
    assert first.draft_id and first.draft_id == again.draft_id
    bigger = application.model_copy(update={"loan_amount": application.loan_amount * 3})
    assert analyse(bigger, slip, statement).draft_id != first.draft_id


def test_officer_sees_a_note_when_the_old_emi_amount_was_declared(with_fake_ai, monkeypatch):
    """D01 declares Rs 3,200; pretend the last three debits rose to Rs 3,300."""
    from decimal import Decimal
    from app import pipeline
    with_fake_ai()
    real = pipeline.calc.find_existing_emis

    def raised(txns):
        emi_lines = [t for t in txns if t.label == "emi"]
        for t in emi_lines[3:]:
            t.debit = Decimal("3300.00")   # parsed amounts carry 2 decimals
        return real(txns)
    monkeypatch.setattr(pipeline.calc, "find_existing_emis", raised)
    result = analyse(*load_d01())
    assert any("declared EMI Rs 3,200.00" in c and "FOIR uses Rs 3,300.00" in c for c in result.checks)
    assert next(r for r in result.rules if r.rule_id == "R8").status == "PASS"
    assert result.key_facts["existing_emis_total"] == "3300.00"


def test_lender_names_are_clean_and_show_the_monthly_amount(with_fake_ai):
    with_fake_ai()
    application, slip, statement = load_d01()
    undeclared = application.model_copy(update={"declared_emis": []})   # D01's EMI is now undeclared
    result = analyse(undeclared, slip, statement)
    r8 = next(r for r in result.rules if r.rule_id == "R8")
    assert r8.status == "FAIL" and "PINNACLE AUTO FINANCE (Rs 3,200.00 a month)" in r8.detail
    assert "NACH" not in r8.detail
    emis = next(f for f in result.facts if f.name.startswith("Existing EMIs"))
    assert "PINNACLE AUTO FINANCE (Rs 3,200.00 a month)" in emis.note
    assert any("ASHOKA MUTUAL FUND SIP" in c and "NACH" not in c for c in result.checks)
    assert result.key_facts["undeclared_emis"] == ["PINNACLE AUTO FINANCE"]


def test_calculated_facts_carry_their_working(with_fake_ai):
    with_fake_ai()
    result = analyse(*load_d01())
    working = {f.name: f.working for f in result.facts}
    assert working["FOIR"].startswith("(3,200 + 10,547) / 58,400 = 23.54%")
    assert working["Existing EMIs (statement + declared elsewhere)"] == "3,200 (PINNACLE AUTO FINANCE) = 3,200"
    assert working["New EMI (16% a year)"].endswith("10,547 (rounded to the rupee)")
    assert working["Net monthly income (median salary credit)"].startswith("Median")
    assert "days" in working["Average daily balance"]


def test_alerts_in_the_result(with_fake_ai):
    with_fake_ai()
    application, slip, statement = load_d01()
    assert analyse(application, slip, statement).alerts == []
    result = analyse(application.model_copy(update={"declared_emis": []}), slip, statement)
    [alert] = result.alerts
    assert alert.kind == "hidden_emi" and "PINNACLE AUTO FINANCE" in alert.lines[0]
    assert "FOIR with it: 23.54%; without it: 18.06%" in alert.lines[-1]


def test_suggestion_only_when_foir_is_the_only_failure(with_fake_ai):
    from decimal import Decimal
    with_fake_ai()
    application, slip, statement = load_d01()
    assert analyse(application, slip, statement).suggestion is None            # approved: nothing to suggest
    too_big = application.model_copy(update={"loan_amount": Decimal("1500000")})
    result = analyse(too_big, slip, statement)
    assert [r.rule_id for r in result.rules if r.status != "PASS"] == ["R2"]
    s = result.suggestion
    assert s and s.loan_amount % 1000 == 0 and s.loan_amount < Decimal("1500000") and s.foir <= Decimal("0.50")
    assert s.tenure_months == application.tenure_months
    assert result.decision == "REJECT"                                        # the suggestion changes nothing


def test_out_of_quota_is_not_turned_into_a_refer(monkeypatch):
    """A live run that hits the daily quota must say so, not return a REFER draft."""
    from app.llm_client import QuotaExceeded

    def out_of_quota(*args, **kwargs):
        raise QuotaExceeded("quota used up")
    monkeypatch.setattr(ai_extractor, "chat_json", out_of_quota)
    with pytest.raises(QuotaExceeded):
        analyse(*load_d01())


def test_new_emi_fact_names_the_rate_from_config(with_fake_ai, monkeypatch):
    from decimal import Decimal
    with_fake_ai()
    monkeypatch.setattr(config, "ANNUAL_INTEREST_RATE", Decimal("18"))
    names = [f.name for f in analyse(*load_d01()).facts]
    assert "New EMI (18% a year)" in names
