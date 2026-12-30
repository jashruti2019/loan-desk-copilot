"""Tests for the identity check (policy R5): names and account last 4 digits."""

from app.identity import check_identity, names_match
from app.pdf_reader import Page
from app.statement_parser import find_account_holder


def test_names_match_ignoring_case_and_spaces():
    assert names_match("Meera Joshi", "  MEERA   JOSHI ")


def test_middle_initial_still_matches():
    assert names_match("Meera S Joshi", "Meera Joshi")


def test_different_people_do_not_match():
    assert not names_match("Meera Joshi", "Rahul Verma")
    assert not names_match("Meera Joshi", "Meera Kulkarni")


def test_all_matching_gives_no_problems():
    assert check_identity("Meera Joshi", "MEERA JOSHI", "Meera Joshi", "3981", "50100417263981") == []


def test_name_mismatch_is_reported():
    problems = check_identity("Meera Joshi", "Rahul Verma", "Meera Joshi", "3981", "50100417263981")
    assert len(problems) == 1 and "salary slip" in problems[0]


def test_account_digits_mismatch_is_reported():
    problems = check_identity("Meera Joshi", "Meera Joshi", "Meera Joshi", "1234", "50100417263981")
    assert len(problems) == 1 and "1234" in problems[0]


def test_unreadable_values_are_reported_not_assumed():
    problems = check_identity("Meera Joshi", None, None, None, None)
    assert len(problems) == 3   # slip name, statement name, account digits


def test_account_holder_read_from_statement_header():
    assert find_account_holder(["Kaveri Valley Bank Ltd (SYNTHETIC)", "Account Holder: MEERA JOSHI"]) == "MEERA JOSHI"
    assert find_account_holder(["Customer Name : Kavya Nair"]) == "Kavya Nair"
    assert find_account_holder(["no name here"]) is None
