"""The working shown when the officer clicks a calculated number."""

from datetime import date
from decimal import Decimal as D

from app.models import DeclaredEmi
from app.working import (average_working, emis_working, foir_working, income_working, new_emi_working,
                         short)


def test_short_drops_zero_paise_and_uses_indian_grouping():
    assert short(D("133097.51")) == "1,33,097.51"
    assert short(D("5000.00")) == "5,000"


def test_foir_working_matches_the_officer_example():
    text = foir_working([D("5000"), D("9500")], D("7031"), D("40000"), D("0.538275"))
    assert text.startswith("(5,000 + 9,500 + 7,031) / 40,000 = 53.83%")


def test_foir_working_without_existing_emis():
    assert foir_working([], D("7031"), D("45000"), D("0.15624")).startswith("7,031 / 45,000 = 15.62%")


def test_income_working_lists_each_month():
    text = income_working({"2026-06": D("40000"), "2026-07": D("0"), "2026-08": D("41000")}, D("40000"))
    assert "2026-06: 40,000" in text and "2026-07: 0" in text and text.endswith("= 40,000")
    assert text.startswith("Median")


def test_emis_working_names_each_loan_and_declared_ones():
    found = [{"lender": "ACME FIN", "monthly_amount": D("5000")}]
    declared = [DeclaredEmi(lender="Other Bank", monthly_amount=D("2000"))]
    text = emis_working(found, declared, D("7000"))
    assert text == "5,000 (ACME FIN) + 2,000 (Other Bank, declared, not in statement) = 7,000"


def test_emis_working_with_none():
    assert emis_working([], [], D("0")).endswith("= 0")


def test_new_emi_working_shows_the_formula_and_inputs():
    text = new_emi_working(D("300000"), 36, D("10547"))
    assert "P = 3,00,000" in text and "n = 36" in text and "16% / 12" in text and text.endswith("10,547 (rounded to the rupee)")


def test_average_working_gives_the_number_of_days():
    text = average_working(date(2026, 6, 1), date(2026, 11, 30), D("133097.51"))
    assert "183 days" in text and "2026-06-01 to 2026-11-30" in text and text.endswith("1,33,097.51")
