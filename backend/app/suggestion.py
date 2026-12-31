"""Largest loan that fits, when FOIR (R2) is the ONLY failed rule.

Worked out in code, at the same tenure and 16% rate:
  1. the most EMI that keeps FOIR at 50%: 50% x income - existing EMIs
  2. the loan that gives that EMI (EMI formula turned around), rounded DOWN to Rs 1,000
  3. every rule is checked again with the new EMI and FOIR; if the result is not
     APPROVE, try Rs 1,000 less (EMI rounding can push FOIR just over 50%)
It is shown to the officer as a suggestion, not an approval: the applicant asked for
a different amount, and the officer decides.
"""

from dataclasses import replace
from decimal import ROUND_DOWN, Decimal

from app import config
from app.calculations import calculate_emi, calculate_foir
from app.models import RuleResult, Suggestion
from app.rules import RuleInputs, check_rules, decide

STEP = Decimal("1000")
MAX_TRIES = 20


def largest_loan(inputs: RuleInputs, rules: list[RuleResult], existing_total: Decimal | None,
                 tenure_months: int) -> Suggestion | None:
    failed = [r.rule_id for r in rules if r.status != "PASS"]
    if failed != ["R2"] or inputs.income is None or existing_total is None:
        return None
    max_emi = config.MAX_FOIR * inputs.income - existing_total
    if max_emi <= 0:
        return None
    r = config.ANNUAL_INTEREST_RATE / Decimal(1200)
    growth = (1 + r) ** tenure_months
    principal = max_emi * (growth - 1) / (r * growth)
    amount = (principal / STEP).to_integral_value(rounding=ROUND_DOWN) * STEP
    for _ in range(MAX_TRIES):
        if amount <= 0:
            return None
        emi = calculate_emi(amount, tenure_months)
        foir = calculate_foir(existing_total, emi, inputs.income)
        if decide(check_rules(replace(inputs, new_emi=emi, foir=foir))) == "APPROVE":
            return Suggestion(loan_amount=amount, tenure_months=tenure_months, emi=emi, foir=foir)
        amount -= STEP
    return None
