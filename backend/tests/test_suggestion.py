"""Largest loan that fits when FOIR is the only failed rule (a suggestion, never an approval)."""

from decimal import Decimal as D

from app.calculations import calculate_emi, calculate_foir
from app.rules import RuleInputs, check_rules, decide
from app.suggestion import largest_loan

MONTHS = ["2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]


def inputs(**changes):
    values = dict(income=D("45000"), foir=None, bounce_count=0, average_balance=D("60000"), new_emi=D("7031"),
                  slip_net_pay=D("45000"), months_covered=MONTHS, months_required=MONTHS,
                  balance_break_count=0, undeclared_emis=[])
    values.update(changes)
    f = RuleInputs(**values)
    if f.foir is None:
        f.foir = calculate_foir(D("19300"), f.new_emi, f.income)       # 58.51%: R2 fails
    return f


def test_foir_only_failure_gives_the_largest_loan_rounded_down_to_1000():
    f = inputs()
    s = largest_loan(f, check_rules(f), existing_total=D("19300"), tenure_months=36)
    # worked by hand: max EMI 22,500 - 19,300 = 3,200; 3,200 x 28.4455 = 91,026 -> 91,000
    assert s.loan_amount == D("91000")
    assert s.loan_amount % 1000 == 0
    assert calculate_foir(D("19300"), calculate_emi(s.loan_amount + 1000, 36), D("45000")) > D("0.50")
    assert s.emi == calculate_emi(D("91000"), 36) and s.foir <= D("0.50")


def test_suggestion_passes_every_rule_when_rechecked():
    f = inputs()
    s = largest_loan(f, check_rules(f), existing_total=D("19300"), tenure_months=36)
    f.new_emi, f.foir = s.emi, s.foir
    assert decide(check_rules(f)) == "APPROVE"


def test_no_suggestion_when_another_rule_also_failed():
    f = inputs(undeclared_emis=["ACME FIN (Rs 9,500.00 a month)"])     # R8 fails too, like D06
    assert largest_loan(f, check_rules(f), existing_total=D("19300"), tenure_months=36) is None


def test_no_suggestion_when_foir_passes():
    f = inputs(foir=D("0.30"))
    assert largest_loan(f, check_rules(f), existing_total=D("6000"), tenure_months=36) is None


def test_no_suggestion_when_existing_emis_already_use_the_limit():
    f = inputs(foir=calculate_foir(D("23000"), D("7031"), D("45000")))
    assert largest_loan(f, check_rules(f), existing_total=D("23000"), tenure_months=36) is None
