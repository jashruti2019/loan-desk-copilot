"""All arithmetic, in plain Python with Decimal. The LLM never calculates.

Each function is small and pure (same input -> same output), so it is easy to test.
Definitions follow docs/policy.md section 2.
"""

import re
import statistics
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

from app import config
from app.formatting import inr
from app.models import DeclaredEmi, Transaction
from app.narration import clean_narration, lender_name


def calculate_emi(principal: Decimal, months: int, annual_rate: Decimal = config.ANNUAL_INTEREST_RATE) -> Decimal:
    """EMI = P x r x (1+r)^n / ((1+r)^n - 1), rounded to the nearest rupee."""
    r = annual_rate / Decimal(1200)          # monthly rate, e.g. 16% -> 0.013333...
    if r == 0:
        return (principal / months).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    growth = (1 + r) ** months
    emi = principal * r * growth / (growth - 1)
    return emi.quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def calculate_foir(existing_emis: Decimal, new_emi: Decimal, income: Decimal | None) -> Decimal | None:
    """FOIR = (existing EMIs + new EMI) / income. None if income is unknown or zero."""
    if not income:
        return None
    return (existing_emis + new_emi) / income


def required_months(application_date: date, count: int = config.REQUIRED_MONTHS) -> list[str]:
    """The `count` full calendar months before the application month, as 'YYYY-MM'."""
    months = []
    y, m = application_date.year, application_date.month
    for _ in range(count):
        m -= 1
        if m == 0:
            y, m = y - 1, 12
        months.append(f"{y}-{m:02d}")
    return sorted(months)


def months_covered(period_start: date | None, period_end: date | None) -> list[str]:
    """Calendar months fully inside the statement period, as 'YYYY-MM'."""
    if not period_start or not period_end:
        return []
    months = []
    d = date(period_start.year, period_start.month, 1)
    while d <= period_end:
        next_month = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
        if period_start <= d and next_month - timedelta(days=1) <= period_end:
            months.append(f"{d.year}-{d.month:02d}")
        d = next_month
    return months


def monthly_income(transactions: list[Transaction], months: list[str]) -> tuple[Decimal | None, dict[str, Decimal]]:
    """Median of monthly salary totals. Bonuses are labelled 'other', so they are left out.

    A month with no salary counts as 0, so missing salaries pull income down (cautious).
    Returns (income, totals_by_month). Income is None if no salary was found at all.
    """
    totals = {m: Decimal("0") for m in months}
    for t in transactions:
        month = f"{t.date.year}-{t.date.month:02d}"
        if t.label == "salary" and month in totals:
            totals[month] += t.credit
    if not months or not any(totals.values()):
        return None, totals
    income = Decimal(statistics.median(totals.values()))
    return income.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), totals


def average_daily_balance(opening: Decimal, transactions: list[Transaction], start: date, end: date) -> Decimal:
    """Average of closing balances for every calendar day from start to end.

    A day with no transaction keeps the previous closing balance; days before the
    first transaction use the opening balance.
    """
    closing = {}
    for t in transactions:          # in statement order, so the day's last line wins
        closing[t.date] = t.balance
    balance, total, days = opening, Decimal("0"), 0
    day = start
    while day <= end:
        balance = closing.get(day, balance)
        total += balance
        days += 1
        day += timedelta(days=1)
    return (total / days).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


CHARGE_WORDS = re.compile(r"\b(GST|IGST|CGST|SGST|PENALTY|FEE|FEES)\b")
GENERIC_WORDS = {"NACH", "ACH", "ECS", "RETURN", "RTN", "CHGS", "CHG", "CHARGES", "INSUFFICIENT", "FUNDS",
                 "BAL", "BALANCE", "BOUNCE", "PENALTY", "INCL", "FROM", "WITH"}


def lender_words(narration: str) -> set[str]:
    """Words that may name the lender (long, not generic), used to pair a charge with its return."""
    return {w for w in re.split(r"[^A-Z]+", narration.upper()) if len(w) >= 4 and w not in GENERIC_WORDS}


def group_bounces(transactions: list[Transaction], gap_days: int = config.BOUNCE_GROUP_DAYS) -> list[list[Transaction]]:
    """One group per bounce: a returned payment plus its own charge, GST or penalty lines.

    * A bounce line is a CHARGE if it mentions GST, penalty or fee; otherwise it is a RETURN.
    * Each return is one bounce (two lenders returned on the same day = two bounces).
    * A charge joins a return made 0 to `gap_days` days earlier, preferring the
      same lender, then the closest one.
    * A charge with no return nearby counts as its own bounce, so the count is never lowered.
    """
    lines = [t for t in transactions if t.label == "bounce"]
    returns = [t for t in lines if not CHARGE_WORDS.search(t.narration.upper())]
    groups = {id(r): [r] for r in returns}
    unmatched = []
    for charge in (t for t in lines if CHARGE_WORDS.search(t.narration.upper())):
        near = [r for r in returns if 0 <= (charge.date - r.date).days <= gap_days]
        if not near:
            unmatched.append([charge])
            continue
        same_lender = [r for r in near if lender_words(r.narration) & lender_words(charge.narration)]
        candidates = same_lender or near
        # closest in time; among equals, the return with the fewest charges so far
        best = min(candidates, key=lambda r: ((charge.date - r.date).days, len(groups[id(r)])))
        groups[id(best)].append(charge)
    return [groups[id(r)] for r in returns] + unmatched


def month_of(t: Transaction) -> str:
    return f"{t.date.year}-{t.date.month:02d}"


def find_existing_emis(transactions: list[Transaction]) -> list[dict]:
    """Every separate monthly loan becomes one EMI entry.

    EMI debits are grouped by lender and exact amount, so two loans from the same
    lender with different amounts stay separate. Inside a group, the number of
    loans is the most common count of debits per month (ties: the larger), so two
    loans with the SAME amount give 2. Months with a bounce are left out of that
    count, because a retry after a bounce adds an extra debit in that month.

    Then one loan whose EMI changed midway is joined back together: see
    join_changed_emis.
    """
    bounce_months = {month_of(t) for t in transactions if t.label == "bounce"}
    groups: dict[tuple[str, Decimal], list[Transaction]] = defaultdict(list)
    for t in transactions:
        if t.label == "emi" and t.debit > 0:
            groups[((t.lender or t.narration).strip().upper(), t.debit)].append(t)

    emis = []
    for (lender, amount), lines in groups.items():
        per_month = Counter(month_of(t) for t in lines)
        clean_months = [n for m, n in per_month.items() if m not in bounce_months] or list(per_month.values())
        how_often = Counter(clean_months)            # e.g. {1: 5} -> one debit a month in 5 months
        top = max(how_often.values())
        loans = max(count for count, n in how_often.items() if n == top)
        if loans == 1:
            emis.append({"lender": lender, "monthly_amount": amount, "lines": lines})
        else:
            for k in range(loans):
                emis.append({"lender": f"{lender} (loan {k + 1} of {loans})", "monthly_amount": amount,
                             "lines": lines})
    return join_changed_emis(emis)


def join_changed_emis(emis: list[dict]) -> list[dict]:
    """Same lender, different amounts, never in the same month: one loan whose EMI changed.

    - Clean change (every month of the old amount comes before every month of the new
      one): one loan at the LATEST amount, with a "changed" note for the officer.
    - Amounts in the same months: two loans running together, kept as two.
    - Anything else (e.g. amounts alternating month by month) is unclear: both are
      kept, which gives the higher and safer FOIR, with a "warning" for the officer.
    Only single-loan entries are joined; same-amount pairs are left as they are.
    """
    def months(e):
        return {month_of(t) for t in e["lines"]}

    result, by_lender = [], defaultdict(list)
    for e in emis:
        if " (loan " in e["lender"]:
            result.append(e)
        else:
            by_lender[e["lender"]].append(e)

    for lender, items in by_lender.items():
        items.sort(key=lambda e: min(months(e)))
        current = items[0]
        for nxt in items[1:]:
            if max(months(current)) < min(months(nxt)):              # clean change
                change = (f"EMI for {lender} changed from {inr(current['monthly_amount'])} to "
                          f"{inr(nxt['monthly_amount'])} in {min(months(nxt))}; counted once, at the latest amount")
                current = {"lender": lender, "monthly_amount": nxt["monthly_amount"],
                           "lines": current["lines"] + nxt["lines"],
                           "previous_amounts": current.get("previous_amounts", []) + [current["monthly_amount"]],
                           "changed_in": min(months(nxt)),
                           "changed": "; ".join(filter(None, [current.get("changed"), change]))}
            else:
                if not months(current) & months(nxt):                # no shared month, but interleaved
                    note = (f"{lender}: debits of {inr(current['monthly_amount'])} and {inr(nxt['monthly_amount'])} "
                            "alternate between months; counted as two loans, please check")
                    current["warning"] = nxt["warning"] = note
                result.append(current)
                current = nxt
        result.append(current)
    return result


MANDATE = re.compile(r"\b(NACH|ACH|ECS)\b")


def recurring_debits_not_emi(transactions: list[Transaction], min_months: int = 3) -> list[dict]:
    """NACH/ACH/ECS debits that repeat in `min_months`+ months but were not labelled EMI.

    These are shown to the officer to check (a missed EMI would change FOIR).
    They do not change the decision.
    """
    groups: dict[str, list[Transaction]] = defaultdict(list)
    for t in transactions:
        if t.debit > 0 and t.label not in ("emi", "bounce") and MANDATE.search(t.narration.upper()):
            groups[clean_narration(t.narration)].append(t)
    found = []
    for narration, lines in groups.items():
        months = {month_of(t) for t in lines}
        if len(months) >= min_months:
            amount = Counter(t.debit for t in lines).most_common(1)[0][0]
            found.append({"narration": lender_name(narration), "amount": amount, "months": len(months),
                          "lines": lines})
    return found


def emi_label(emi: dict) -> str:
    """'QUICKRUPEE FINTECH PVT (Rs 9,500.00 a month)': how an EMI is named everywhere."""
    return f"{emi['lender']} ({inr(emi['monthly_amount'])} a month)"


def amounts_match(a: Decimal, b: Decimal, tolerance: Decimal = config.EMI_MATCH_TOLERANCE) -> bool:
    """True if a and b differ by at most `tolerance` (1%) of b."""
    return abs(a - b) <= tolerance * b


def compare_with_declared(found: list[dict], declared: list[DeclaredEmi]) -> tuple[list[dict], list[DeclaredEmi]]:
    """Return (EMIs in the statement that were not declared, declared EMIs not seen in the statement).

    Each declared EMI can match only one statement EMI, by amount within 1%.
    First pass: the current amount. Second pass: for a loan whose EMI changed,
    an OLD amount also counts as declared (the form was filled in before the
    change). Its entry gets "declared_old_amount" so the officer sees a note;
    FOIR still uses the latest amount.
    """
    unmatched_declared = list(declared)
    left = []
    for emi in found:
        match = next((d for d in unmatched_declared if amounts_match(emi["monthly_amount"], d.monthly_amount)), None)
        if match:
            unmatched_declared.remove(match)
        else:
            left.append(emi)
    undeclared = []
    for emi in left:
        match = next((d for d in unmatched_declared
                      if any(amounts_match(old, d.monthly_amount) for old in emi.get("previous_amounts", []))), None)
        if match:
            unmatched_declared.remove(match)
            emi["declared_old_amount"] = match.monthly_amount
        else:
            undeclared.append(emi)
    return undeclared, unmatched_declared


def existing_emi_total(found: list[dict], declared_not_found: list[DeclaredEmi]) -> Decimal:
    """All EMIs in the statement, plus declared EMIs paid elsewhere (not in the statement)."""
    return sum((e["monthly_amount"] for e in found), Decimal("0")) + \
        sum((d.monthly_amount for d in declared_not_found), Decimal("0"))


def balance_break_details(opening: Decimal, transactions: list[Transaction]) -> list[dict]:
    """Lines where previous balance - debit + credit does not equal the printed balance.

    Each break: {"txn", "expected", "printed", "difference"}. The check restarts from
    each printed balance, so one edited line usually shows as two breaks (the edited
    line and the line after it).
    """
    breaks = []
    previous = opening
    for t in transactions:
        expected = previous - t.debit + t.credit
        if expected != t.balance:
            breaks.append({"txn": t, "expected": expected, "printed": t.balance, "difference": t.balance - expected})
        previous = t.balance
    return breaks


def balance_breaks(opening: Decimal, transactions: list[Transaction]) -> list[Transaction]:
    """The lines that do not add up (see balance_break_details)."""
    return [b["txn"] for b in balance_break_details(opening, transactions)]
