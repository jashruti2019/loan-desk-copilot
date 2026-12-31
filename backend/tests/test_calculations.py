"""Unit tests for app/calculations.py. Numbers are made up here, not read from data files."""

from datetime import date
from decimal import Decimal as D

from app.calculations import (average_daily_balance, balance_breaks, calculate_emi, calculate_foir,
                              compare_with_declared, existing_emi_total, find_existing_emis,
                              group_bounces, monthly_income, months_covered, required_months)
from app.models import DeclaredEmi, Source, Transaction

SRC = Source(document="bank_statement", page=1, line_text="test line")


def txn(i, day, narration="X", debit="0", credit="0", balance="0", label="other", lender=None):
    return Transaction(index=i, date=day, narration=narration, debit=D(debit), credit=D(credit),
                       balance=D(balance), source=SRC, label=label, lender=lender)


# ---------- EMI ----------
def test_emi_one_lakh_36_months_at_16_percent():
    # Worked by hand: r = 0.013333, (1+r)^36 = 1.61101, EMI = 3,515.7 -> 3,516
    assert calculate_emi(D("100000"), 36) == D("3516")


def test_emi_other_known_values():
    assert calculate_emi(D("300000"), 36) == D("10547")
    assert calculate_emi(D("200000"), 24) == D("9793")


def test_emi_one_month_is_principal_plus_one_month_interest():
    # 1,00,000 x (1 + 0.16/12) = 1,01,333.33 -> 1,01,333
    assert calculate_emi(D("100000"), 1) == D("101333")


def test_emi_is_a_whole_rupee():
    assert calculate_emi(D("123457"), 17) == calculate_emi(D("123457"), 17).quantize(D("1"))


# ---------- FOIR ----------
def test_foir_formula():
    assert calculate_foir(D("3200"), D("10547"), D("58400")) == (D("3200") + D("10547")) / D("58400")


def test_foir_exactly_50_percent_is_exact():
    assert calculate_foir(D("9000"), D("8789"), D("35578")) == D("0.5")


def test_foir_unknown_without_income():
    assert calculate_foir(D("0"), D("5000"), None) is None
    assert calculate_foir(D("0"), D("5000"), D("0")) is None


# ---------- Months ----------
def test_required_months_are_six_full_months_before_application():
    assert required_months(date(2026, 12, 2)) == ["2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]


def test_required_months_across_new_year():
    assert required_months(date(2027, 2, 10)) == ["2026-08", "2026-09", "2026-10", "2026-11", "2026-12", "2027-01"]


def test_months_covered_only_counts_full_months():
    assert months_covered(date(2026, 6, 1), date(2026, 11, 30))[0] == "2026-06"
    assert months_covered(date(2026, 6, 2), date(2026, 11, 30))[0] == "2026-07"   # June not full
    assert months_covered(date(2026, 6, 1), date(2026, 11, 29))[-1] == "2026-10"  # November not full
    assert months_covered(None, None) == []


# ---------- Income ----------
def test_income_is_median_and_ignores_bonus_labelled_other():
    months = ["2026-06", "2026-07", "2026-08"]
    lines = [txn(0, date(2026, 6, 1), credit="23800", label="salary"),
             txn(1, date(2026, 7, 1), credit="23800", label="salary"),
             txn(2, date(2026, 7, 20), credit="60000", label="other"),   # bonus
             txn(3, date(2026, 8, 1), credit="23800", label="salary")]
    income, totals = monthly_income(lines, months)
    assert income == D("23800.00")
    assert totals["2026-07"] == D("23800")


def test_income_median_resists_one_odd_month_even_if_bonus_mislabelled():
    months = ["2026-06", "2026-07", "2026-08"]
    lines = [txn(0, date(2026, 6, 1), credit="23800", label="salary"),
             txn(1, date(2026, 7, 1), credit="83800", label="salary"),
             txn(2, date(2026, 8, 1), credit="23800", label="salary")]
    assert monthly_income(lines, months)[0] == D("23800.00")


def test_income_unknown_when_no_salary():
    income, _ = monthly_income([txn(0, date(2026, 6, 1), credit="500")], ["2026-06"])
    assert income is None


# ---------- Average balance ----------
def test_average_balance_carries_forward_days_without_transactions():
    # 1-10 June: opening 1,000 (10 days); 11-30 June: 4,000 (20 days) -> (10,000 + 80,000) / 30 = 3,000
    lines = [txn(0, date(2026, 6, 11), credit="3000", balance="4000")]
    assert average_daily_balance(D("1000"), lines, date(2026, 6, 1), date(2026, 6, 30)) == D("3000.00")


def test_average_balance_uses_last_line_of_the_day():
    lines = [txn(0, date(2026, 6, 1), credit="5000", balance="6000"),
             txn(1, date(2026, 6, 1), debit="4000", balance="2000")]
    assert average_daily_balance(D("1000"), lines, date(2026, 6, 1), date(2026, 6, 2)) == D("2000.00")


# ---------- Bounces ----------
def test_return_and_penalty_count_as_one_bounce():
    lines = [txn(0, date(2026, 7, 5), "NACH RETURN CHGS-INSUFFICIENT FUNDS-PINNACLE AUTO", debit="590", label="bounce"),
             txn(1, date(2026, 7, 6), "TO NACH-PINNACLE AUTO-BOUNCE PENALTY", debit="750", label="bounce")]
    assert len(group_bounces(lines)) == 1


def test_bounces_in_different_months_are_separate():
    lines = [txn(0, date(2026, 8, 5), "NACH RETURN CHGS-INSUFFICIENT FUNDS-PINNACLE", debit="590", label="bounce"),
             txn(1, date(2026, 8, 6), "TO NACH-PINNACLE-BOUNCE PENALTY", debit="750", label="bounce"),
             txn(2, date(2026, 10, 5), "NACH RETURN CHGS-INSUFFICIENT FUNDS-PINNACLE", debit="590", label="bounce"),
             txn(3, date(2026, 10, 6), "TO NACH-PINNACLE-BOUNCE PENALTY", debit="750", label="bounce")]
    assert len(group_bounces(lines)) == 2   # 4 lines = exactly 2 bounces


def test_return_and_gst_line_same_day_count_as_one():
    lines = [txn(0, date(2026, 7, 5), "ACH D- RETURN-SWIFTCASH CONSUMER FIN-INSUFFICIENT BAL", debit="500", label="bounce"),
             txn(1, date(2026, 7, 5), "GST ON ACH RTN CHGS PENALTY", debit="90", label="bounce")]
    assert len(group_bounces(lines)) == 1


def test_two_lenders_returned_on_same_day_are_two_bounces():   # review fix 2
    lines = [txn(0, date(2026, 7, 5), "ACH D- RETURN-SWIFTCASH CONSUMER FIN-INSUFFICIENT BAL", debit="500", label="bounce"),
             txn(1, date(2026, 7, 5), "ACH D- RETURN-PINNACLE AUTO FINANCE-INSUFFICIENT BAL", debit="500", label="bounce"),
             txn(2, date(2026, 7, 5), "GST ON ACH RTN CHGS PENALTY", debit="90", label="bounce"),
             txn(3, date(2026, 7, 5), "GST ON ACH RTN CHGS PENALTY", debit="90", label="bounce")]
    groups = group_bounces(lines)
    assert len(groups) == 2
    assert sorted(len(g) for g in groups) == [2, 2]   # each return keeps one GST line


def test_charge_with_no_return_still_counts_as_a_bounce():
    lines = [txn(0, date(2026, 7, 5), "NACH DR RTN-PINNACLE-FUNDS INSUFFICIENT", debit="500", label="bounce"),
             txn(1, date(2026, 9, 20), "NACH RTN PENALTY INCL GST", debit="90", label="bounce")]  # far from any return
    assert len(group_bounces(lines)) == 2


def test_penalty_attaches_to_the_return_of_the_same_lender():
    lines = [txn(0, date(2026, 7, 5), "NACH RETURN-SWIFTCASH-INSUFFICIENT FUNDS", debit="500", label="bounce"),
             txn(1, date(2026, 7, 6), "NACH RETURN-PINNACLE-INSUFFICIENT FUNDS", debit="500", label="bounce"),
             txn(2, date(2026, 7, 7), "TO NACH-SWIFTCASH-BOUNCE PENALTY", debit="750", label="bounce")]
    groups = group_bounces(lines)
    swift = next(g for g in groups if "SWIFTCASH" in g[0].narration)
    assert len(groups) == 2 and len(swift) == 2


# ---------- Existing EMIs ----------
def test_existing_emis_grouped_by_lender_with_usual_amount():
    lines = [txn(i, date(2026, 6 + i, 5), debit="3200", label="emi", lender="Pinnacle Auto") for i in range(3)]
    found = find_existing_emis(lines)
    assert len(found) == 1 and found[0]["monthly_amount"] == D("3200")


def test_declared_emi_missing_from_statement_still_counts_in_total():
    found = find_existing_emis([txn(0, date(2026, 6, 5), debit="3200", label="emi", lender="A")])
    declared = [DeclaredEmi(lender="A", monthly_amount=D("3200")),
                DeclaredEmi(lender="Paid from other bank", monthly_amount=D("5000"))]
    undeclared, not_found = compare_with_declared(found, declared)
    assert undeclared == []
    assert [d.monthly_amount for d in not_found] == [D("5000")]
    assert existing_emi_total(found, not_found) == D("8200")


def test_hidden_emi_is_reported_as_undeclared_and_counted():
    found = find_existing_emis([txn(0, date(2026, 6, 4), debit="5000", label="emi", lender="Declared Co"),
                                txn(1, date(2026, 6, 8), debit="9500", label="emi", lender="Hidden Co")])
    undeclared, not_found = compare_with_declared(found, [DeclaredEmi(lender="Declared Co", monthly_amount=D("5000"))])
    assert [e["lender"] for e in undeclared] == ["HIDDEN CO"]
    assert existing_emi_total(found, not_found) == D("14500")


def test_declared_amount_matches_within_one_percent_only():
    found = find_existing_emis([txn(0, date(2026, 6, 5), debit="3232", label="emi", lender="A")])
    assert compare_with_declared(found, [DeclaredEmi(lender="A", monthly_amount=D("3200"))])[0] == []   # 1.0% off
    found = find_existing_emis([txn(0, date(2026, 6, 5), debit="3233", label="emi", lender="A")])
    assert len(compare_with_declared(found, [DeclaredEmi(lender="A", monthly_amount=D("3200"))])[0]) == 1


# ---------- Running balance ----------
def test_balance_breaks_found_where_lines_do_not_add_up():
    lines = [txn(0, date(2026, 9, 1), credit="100", balance="1100"),
             txn(1, date(2026, 9, 2), debit="50", balance="36050"),   # edited: should be 1,050
             txn(2, date(2026, 9, 3), debit="50", balance="36000")]
    assert [t.index for t in balance_breaks(D("1000"), lines)] == [1]


# ---------- Existing EMIs: separate loans (review fix 1) ----------
def monthly(lender, amount, months=(6, 7, 8), day=5, start_index=0):
    return [txn(start_index + i, date(2026, m, day), narration=f"NACH DR-{lender}", debit=amount, label="emi",
                lender=lender) for i, m in enumerate(months)]


def test_two_loans_from_same_lender_with_different_amounts_are_two_emis():
    lines = monthly("PINNACLE", "9000") + monthly("PINNACLE", "6000", day=7, start_index=10)
    found = find_existing_emis(lines)
    assert sorted(e["monthly_amount"] for e in found) == [D("6000"), D("9000")]
    assert existing_emi_total(found, []) == D("15000")


def test_two_loans_from_same_lender_with_same_amount_are_two_emis():
    lines = monthly("PINNACLE", "5000") + monthly("PINNACLE", "5000", day=20, start_index=10)
    found = find_existing_emis(lines)
    assert len(found) == 2 and existing_emi_total(found, []) == D("10000")


def test_second_same_amount_loan_is_flagged_undeclared_when_only_one_declared():
    lines = monthly("PINNACLE", "5000") + monthly("PINNACLE", "5000", day=20, start_index=10)
    undeclared, _ = compare_with_declared(find_existing_emis(lines), [DeclaredEmi(lender="Pinnacle", monthly_amount=D("5000"))])
    assert len(undeclared) == 1


def test_retry_after_bounce_is_not_a_second_loan():
    lines = monthly("SWIFTCASH", "8400", months=(6, 7, 8, 9, 10, 11))
    lines += [txn(50, date(2026, 7, 5), narration="ACH RETURN SWIFTCASH", debit="500", label="bounce"),
              txn(51, date(2026, 7, 12), narration="NACH DR-SWIFTCASH", debit="8400", label="emi", lender="SWIFTCASH")]
    found = find_existing_emis(lines)
    assert len(found) == 1 and found[0]["monthly_amount"] == D("8400")


# ---------- One loan whose EMI changes midway ----------
def test_emi_that_changes_midway_is_one_loan_at_the_latest_amount():
    lines = monthly("PINNACLE", "5000", months=(6, 7, 8)) + monthly("PINNACLE", "5200", months=(9, 10, 11), start_index=10)
    found = find_existing_emis(lines)
    assert len(found) == 1
    assert found[0]["monthly_amount"] == D("5200")
    assert len(found[0]["lines"]) == 6                      # every debit stays as evidence
    assert "5,000" in found[0]["changed"] and "2026-09" in found[0]["changed"]
    assert existing_emi_total(found, []) == D("5200")


def test_two_loans_from_same_lender_in_the_same_months_are_still_two():
    lines = monthly("PINNACLE", "5000", months=(6, 7, 8, 9, 10, 11))
    lines += monthly("PINNACLE", "5200", months=(9, 10, 11), day=20, start_index=10)   # second loan started in Sep
    found = find_existing_emis(lines)
    assert sorted(e["monthly_amount"] for e in found) == [D("5000"), D("5200")]
    assert not any(e.get("warning") for e in found)


def test_different_lenders_are_never_merged():
    lines = monthly("PINNACLE", "5000", months=(6, 7, 8)) + monthly("SWIFTCASH", "5200", months=(9, 10, 11), start_index=10)
    assert len(find_existing_emis(lines)) == 2


def test_unclear_amount_pattern_keeps_both_and_warns_the_officer():
    # amounts alternate month by month: neither a clean change nor two loans running together
    lines = monthly("PINNACLE", "5000", months=(6, 8, 10)) + monthly("PINNACLE", "5200", months=(7, 9, 11), start_index=10)
    found = find_existing_emis(lines)
    assert len(found) == 2                                  # counted separately: the safer (higher) FOIR
    assert any("please check" in (e.get("warning") or "") for e in found)


# ---------- Declared at the old amount after the EMI changed ----------
def changed_loan():
    return monthly("PINNACLE", "5000", months=(6, 7, 8)) + monthly("PINNACLE", "5200", months=(9, 10, 11), start_index=10)


def test_old_declared_amount_counts_as_declared_and_foir_uses_latest():
    found = find_existing_emis(changed_loan())
    declared = [DeclaredEmi(lender="Pinnacle Auto", monthly_amount=D("5000"))]
    undeclared, declared_missing = compare_with_declared(found, declared)
    assert undeclared == [] and declared_missing == []          # not undeclared, not counted twice
    assert existing_emi_total(found, declared_missing) == D("5200")
    assert found[0]["declared_old_amount"] == D("5000")         # the pipeline shows the officer a note


def test_declared_latest_amount_needs_no_note():
    found = find_existing_emis(changed_loan())
    undeclared, _ = compare_with_declared(found, [DeclaredEmi(lender="Pinnacle", monthly_amount=D("5200"))])
    assert undeclared == [] and "declared_old_amount" not in found[0]


def test_old_amount_match_does_not_steal_a_declaration_from_an_exact_match():
    found = find_existing_emis(changed_loan() + monthly("SWIFTCASH", "5000", months=(6, 7, 8, 9, 10, 11), day=9, start_index=30))
    undeclared, _ = compare_with_declared(found, [DeclaredEmi(lender="SwiftCash", monthly_amount=D("5000"))])
    assert [e["lender"] for e in undeclared] == ["PINNACLE"]    # the Rs 5,000 declaration belongs to SWIFTCASH


# ---------- review fix 5: recurring debits not counted as EMI ----------
from app.calculations import recurring_debits_not_emi


def test_recurring_nach_debit_not_labelled_emi_is_reported():
    lines = [txn(i, date(2026, m, 10), narration=f"NACH DR-ASHOKA MUTUAL FUND SIP-UMRN ZZAS70000{m}2345", debit="2500")
             for i, m in enumerate((6, 7, 8))]
    found = recurring_debits_not_emi(lines)
    assert len(found) == 1 and found[0]["months"] == 3 and found[0]["amount"] == D("2500")
    assert "MUTUAL FUND SIP" in found[0]["narration"]


def test_recurring_debit_already_labelled_emi_is_not_reported():
    lines = [txn(i, date(2026, m, 5), narration="NACH DR-PINNACLE-UMRN ZZPI7000012345", debit="3200", label="emi")
             for i, m in enumerate((6, 7, 8))]
    assert recurring_debits_not_emi(lines) == []


def test_only_two_months_or_non_mandate_debits_are_not_reported():
    two = [txn(i, date(2026, m, 10), narration="ACH D- SOME INSURER-PL123456", debit="1850") for i, m in enumerate((6, 7))]
    upi = [txn(9 + i, date(2026, m, 3), narration="UPI-RAMESH PROPERTIES RENT-ramesh@zzupi", debit="14000")
           for i, m in enumerate((6, 7, 8))]
    assert recurring_debits_not_emi(two + upi) == []
