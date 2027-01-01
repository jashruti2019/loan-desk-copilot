"""Unit tests for app/rules.py: every rule at its boundary, UNKNOWN handling, and priority."""

from decimal import Decimal as D

from app.rules import RuleInputs, check_rules, decide

SIX = ["2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]


def good(**changes) -> RuleInputs:
    """A file that passes every rule; each test changes one thing."""
    base = dict(income=D("58400"), foir=D("0.25"), bounce_count=0, average_balance=D("40000"),
                new_emi=D("10547"), slip_net_pay=D("58400"), months_covered=SIX, months_required=SIX,
                balance_break_count=0, undeclared_emis=[])
    base.update(changes)
    return RuleInputs(**base)


def status(inputs: RuleInputs, rule_id: str) -> str:
    return next(r.status for r in check_rules(inputs) if r.rule_id == rule_id)


def test_clean_file_passes_all_rules_and_approves():
    results = check_rules(good())
    assert [r.status for r in results] == ["PASS"] * 8
    assert decide(results) == "APPROVE"


def test_all_eight_rules_always_reported():
    assert [r.rule_id for r in check_rules(good())] == [f"R{i}" for i in range(1, 9)]


# R1
def test_r1_income_exactly_25000_passes():
    assert status(good(income=D("25000")), "R1") == "PASS"


def test_r1_income_below_25000_fails_and_rejects():
    inputs = good(income=D("24999.99"), slip_net_pay=D("24999.99"))
    assert status(inputs, "R1") == "FAIL"
    assert decide(check_rules(inputs)) == "REJECT"


# R2
def test_r2_foir_exactly_50_percent_passes():
    assert status(good(foir=D("0.5")), "R2") == "PASS"


def test_r2_foir_just_above_50_percent_fails():
    assert status(good(foir=D("0.500001")), "R2") == "FAIL"
    assert decide(check_rules(good(foir=D("0.500001")))) == "REJECT"


# R3
def test_r3_exactly_2_bounces_passes():
    assert status(good(bounce_count=2), "R3") == "PASS"


def test_r3_three_bounces_fails_and_rejects():
    assert status(good(bounce_count=3), "R3") == "FAIL"
    assert decide(check_rules(good(bounce_count=3))) == "REJECT"


# R4
def test_r4_average_balance_equal_to_emi_passes():
    assert status(good(average_balance=D("10547")), "R4") == "PASS"


def test_r4_average_balance_below_emi_refers():
    inputs = good(average_balance=D("10546.99"))
    assert status(inputs, "R4") == "FAIL"
    assert decide(check_rules(inputs)) == "REFER"


# R5
def test_r5_exactly_5_percent_apart_passes():
    assert status(good(slip_net_pay=D("60000"), income=D("57000")), "R5") == "PASS"


def test_r5_more_than_5_percent_apart_refers():
    inputs = good(slip_net_pay=D("62000"), income=D("51200"))
    assert status(inputs, "R5") == "FAIL"
    assert decide(check_rules(inputs)) == "REFER"


# R6
def test_r6_missing_month_refers():
    inputs = good(months_covered=SIX[1:])
    assert status(inputs, "R6") == "FAIL"
    assert decide(check_rules(inputs)) == "REFER"


# R7
def test_r7_balance_break_refers_as_possible_tampering():
    inputs = good(balance_break_count=2)
    assert status(inputs, "R7") == "FAIL"
    assert decide(check_rules(inputs)) == "REFER"


# R8
def test_r8_undeclared_emi_refers():
    inputs = good(undeclared_emis=["HIDDEN LENDER"])
    assert status(inputs, "R8") == "FAIL"
    assert decide(check_rules(inputs)) == "REFER"


# Priority (policy section 5)
def test_trust_rule_failure_beats_reject_rule():
    # Tampered AND low income: the numbers cannot be trusted, so REFER, not REJECT
    inputs = good(balance_break_count=1, income=D("20000"), slip_net_pay=D("20000"))
    assert decide(check_rules(inputs)) == "REFER"


def test_reject_rule_beats_refer_rule():
    inputs = good(income=D("21500"), slip_net_pay=D("21500"), average_balance=D("100"))
    assert decide(check_rules(inputs)) == "REJECT"


def test_hidden_emi_pushing_foir_over_50_rejects():
    assert decide(check_rules(good(foir=D("0.538"), undeclared_emis=["HIDDEN"]))) == "REJECT"


# UNKNOWN: missing facts never pass and never approve
def test_missing_income_makes_rules_unknown_and_refers():
    inputs = good(income=None, foir=None)
    assert status(inputs, "R1") == "UNKNOWN"
    assert status(inputs, "R5") == "UNKNOWN"
    assert decide(check_rules(inputs)) == "REFER"


def test_missing_slip_net_pay_refers():
    assert decide(check_rules(good(slip_net_pay=None))) == "REFER"


def test_unknown_period_refers():
    assert decide(check_rules(good(months_covered=[]))) == "REFER"


def test_unchecked_emis_refer():
    assert decide(check_rules(good(undeclared_emis=None))) == "REFER"


# Identity (review fix 3)
def test_identity_problem_makes_r5_unknown_with_reason_and_refers():
    inputs = good(identity_problems=["The name on the salary slip (Rahul Verma) does not match the form (Meera Joshi)."])
    r5 = next(r for r in check_rules(inputs) if r.rule_id == "R5")
    assert r5.status == "UNKNOWN" and "Rahul Verma" in r5.detail
    assert decide(check_rules(inputs)) == "REFER"


# ---------- Rule titles follow config.py (one place to change a limit) ----------
def test_rule_titles_are_unchanged_with_the_current_policy():
    from app.rules import rule_titles
    assert rule_titles() == {
        "R1": "Net income at least Rs 25,000", "R2": "FOIR at most 50%", "R3": "At most 2 bounces in 6 months",
        "R4": "Average balance at least 1 new EMI", "R5": "Salary slip matches bank salary within 5%",
        "R6": "6 full months of statements", "R7": "Running balances add up",
        "R8": "All EMIs in the statement were declared"}


def test_rule_titles_follow_a_changed_limit(monkeypatch):
    from decimal import Decimal
    from app import config
    from app.rules import rule_titles
    monkeypatch.setattr(config, "MAX_FOIR", Decimal("0.45"))
    monkeypatch.setattr(config, "MIN_NET_INCOME", Decimal("30000"))
    monkeypatch.setattr(config, "MAX_BOUNCES", 1)
    titles = rule_titles()
    assert titles["R2"] == "FOIR at most 45%" and titles["R1"] == "Net income at least Rs 30,000"
    assert titles["R3"] == "At most 1 bounces in 6 months"
