"""The working behind each calculated number, shown when the officer clicks it.

Plain text with the real inputs, e.g. FOIR: '(5,000 + 9,500 + 7,031) / 40,000 = 53.83%'.
These functions only describe numbers that calculations.py already worked out.
"""

from datetime import date
from decimal import Decimal

from app import config
from app.formatting import indian_digits
from app.models import DeclaredEmi


def short(amount: Decimal) -> str:
    """Indian grouping without '.00': 5000.00 -> '5,000', 133097.51 -> '1,33,097.51'."""
    text = indian_digits(amount)
    return text[:-3] if text.endswith(".00") else text


def income_working(totals: dict[str, Decimal], income: Decimal) -> str:
    months = ", ".join(f"{m}: {short(v)}" for m, v in totals.items())
    return f"Median of the monthly salary totals ({months}) = {short(income)}"


def emis_working(found: list[dict], declared_missing: list[DeclaredEmi], total: Decimal) -> str:
    parts = [f"{short(e['monthly_amount'])} ({e['lender']})" for e in found]
    parts += [f"{short(d.monthly_amount)} ({d.lender}, declared, not in statement)" for d in declared_missing]
    if not parts:
        return "No EMIs in the statement and none declared elsewhere = 0"
    return f"{' + '.join(parts)} = {short(total)}"


def new_emi_working(principal: Decimal, months: int, emi: Decimal) -> str:
    rate = config.ANNUAL_INTEREST_RATE
    monthly = (rate / 12).quantize(Decimal("0.0001"))
    return (f"EMI = P x r x (1+r)^n / ((1+r)^n - 1), with P = {short(principal)}, "
            f"r = {rate:g}% / 12 = {monthly}% a month, n = {months} months = {short(emi)} (rounded to the rupee)")


def foir_working(existing: list[Decimal], new_emi: Decimal, income: Decimal, foir: Decimal) -> str:
    amounts = [short(a) for a in existing] + [short(new_emi)]
    top = f"({' + '.join(amounts)})" if len(amounts) > 1 else amounts[0]
    return f"{top} / {short(income)} = {foir * 100:.2f}%   (existing EMIs + new EMI) / monthly income"


def average_working(start: date, end: date, average: Decimal) -> str:
    days = (end - start).days + 1
    return (f"Mean of the closing balance on each of the {days} days from {start} to {end} "
            f"(days without a transaction keep the previous balance) = {short(average)}")
