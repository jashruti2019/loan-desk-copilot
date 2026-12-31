"""Alerts shown in a box above the findings, with the numbers an officer needs.

- tampering:  each running-balance break with date, expected and printed balance, difference
- hidden_emi: each undeclared EMI with lender and amount, and FOIR with and without it
- mismatch:   slip net pay far from the bank salary, or identity problems
They repeat what the rules found, in more detail. They never change the decision.
"""

from decimal import Decimal

from app import config
from app.calculations import calculate_foir
from app.formatting import inr
from app.models import Alert


def build_alerts(break_details: list[dict], undeclared: list[dict], existing_total: Decimal | None,
                 new_emi: Decimal, income: Decimal | None, foir: Decimal | None,
                 slip_net_pay: Decimal | None, identity_problems: list[str]) -> list[Alert]:
    alerts = []

    if break_details:
        alerts.append(Alert(
            kind="tampering", title="Possible tampering: running balance does not add up (R7)",
            lines=[f"{b['txn'].date}: expected balance {inr(b['expected'])}, printed {inr(b['printed'])}, "
                   f"difference {'+' if b['difference'] > 0 else '-'}{inr(abs(b['difference']))}"
                   for b in break_details],
            sources=[b["txn"].source for b in break_details]))

    if undeclared:
        lines = [f"{e['lender']}: {inr(e['monthly_amount'])} a month in the statement, not on the application form"
                 for e in undeclared]
        if foir is not None and existing_total is not None and income:
            hidden = sum((e["monthly_amount"] for e in undeclared), Decimal("0"))
            without = calculate_foir(existing_total - hidden, new_emi, income)
            it = "it" if len(undeclared) == 1 else "them"
            lines.append(f"FOIR with {it}: {foir * 100:.2f}%; without {it}: {without * 100:.2f}%")
        alerts.append(Alert(kind="hidden_emi", title="EMI in the statement not declared (R8)", lines=lines,
                            sources=[t.source for e in undeclared for t in e["lines"]]))

    mismatch = list(identity_problems)
    if slip_net_pay and income is not None:
        gap = abs(slip_net_pay - income) / slip_net_pay
        if gap > config.SLIP_BANK_TOLERANCE:
            mismatch.append(f"Salary slip net pay {inr(slip_net_pay)} vs bank salary {inr(income)}: "
                            f"{gap * 100:.2f}% apart (limit {config.SLIP_BANK_TOLERANCE * 100:.0f}%)")
    if mismatch:
        alerts.append(Alert(kind="mismatch", title="Documents do not agree (R5)", lines=mismatch))
    return alerts
