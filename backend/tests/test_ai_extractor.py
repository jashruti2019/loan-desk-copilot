"""Tests for narration cleaning, grouping and the safety checks on AI labels (fake AI, no network)."""

from datetime import date
from decimal import Decimal as D

from app import ai_extractor
from app.ai_extractor import clean_narration, group_narrations, label_transactions
from app.models import Source, Transaction

SRC = Source(document="bank_statement", page=1, line_text="x")


def txn(i, narration, debit="0", credit="0"):
    return Transaction(index=i, date=date(2026, 6, 1 + i), narration=narration, debit=D(debit),
                       credit=D(credit), balance=D("1000"), source=SRC)


def test_clean_narration_drops_references_dates_and_months():
    assert clean_narration("NEFT CR-ZZHD0001187-ACME TOOLS PVT LTD-SALARY JUN26") == "NEFT CR ACME TOOLS PVT LTD SALARY"
    assert clean_narration("NEFT/ZZHD926074123151/ACME TOOLS/SAL FOR JUN 2026") == "NEFT ACME TOOLS SAL FOR"
    assert clean_narration("UPI-SUNRISE BAKERY-sunrise@zzupi-970044521458") == "UPI SUNRISE BAKERY SUNRISE@ZZUPI"


def test_clean_narration_keeps_bonus_distinct_from_salary():
    assert clean_narration("NEFT CR-X1-ACME-SAL BONUS OCT26") != clean_narration("NEFT CR-X1-ACME-SALARY OCT26")


def test_same_narration_each_month_is_one_group():
    lines = [txn(0, "NACH DR-PINNACLE AUTO-UMRN ZZPI7000012345", debit="3200"),
             txn(1, "NACH DR-PINNACLE AUTO-UMRN ZZPI7000012345", debit="3200"),
             txn(2, "NEFT CR-ZZHD0001187-ACME-SALARY JUL26", credit="50000")]
    groups = group_narrations(lines)
    assert [(d, len(g)) for d, _, g in groups] == [("DR", 2), ("CR", 1)]


def test_labels_apply_to_every_line_in_group_and_bad_labels_are_ignored(monkeypatch):
    lines = [txn(0, "NEFT CR-X-ACME-SALARY JUN26", credit="50000"),
             txn(1, "NEFT CR-X-ACME-SALARY JUL26", credit="50000"),
             txn(2, "UPI-FRIEND-friend@zzupi-123456789012", credit="500"),
             txn(3, "NACH DR-PINNACLE AUTO-UMRN ZZPI7000012345", debit="3200")]
    # ids follow first appearance: 1 = salary group, 2 = friend credit, 3 = NACH
    reply = {"labels": [{"id": 1, "label": "salary"}, {"id": 2, "label": "emi"},   # a credit cannot be an EMI
                        {"id": 3, "label": "emi"}, {"id": 99, "label": "bounce"}]}  # 99 was never sent
    monkeypatch.setattr(ai_extractor, "chat_json", lambda *a, **k: (reply, 7))
    warnings, tokens = label_transactions(lines)
    assert [t.label for t in lines] == ["salary", "salary", "other", "emi"]
    assert lines[3].lender == "PINNACLE AUTO"   # payment words and UMRN removed
    assert tokens == 7 and len(warnings) == 2


# ---------- review fix 6: net pay must come from a 'net pay' / 'net salary' line ----------
from app.ai_extractor import read_salary_slip
from app.pdf_reader import Page

SLIP = Page(number=1, lines=["Employee Name Meera Joshi", "Basic Salary 29,200.00", "Gross Earnings 60,400.00",
                             "Bank A/c XXXXXX3981", "Net Pay: Rs 58,400.00"])


def slip_reply(net_pay):
    return {"employee_name": "Meera Joshi", "employer": "x", "pay_month": "Nov 2026",
            "net_pay": net_pay, "has_one_off_items": False}


def test_net_pay_taken_from_the_net_pay_line(monkeypatch):
    monkeypatch.setattr(ai_extractor, "chat_json", lambda *a, **k: (slip_reply("58,400.00"), 5))
    facts, warnings, _ = read_salary_slip([SLIP])
    assert facts.net_pay == D("58400.00") and facts.net_pay_source.line_text == "Net Pay: Rs 58,400.00"


def test_amount_printed_only_on_another_line_is_refused(monkeypatch):
    monkeypatch.setattr(ai_extractor, "chat_json", lambda *a, **k: (slip_reply("60,400.00"), 5))  # gross, not net
    facts, warnings, _ = read_salary_slip([SLIP])
    assert facts.net_pay is None
    assert any("net pay" in w.lower() for w in warnings)


def test_net_salary_payable_wording_is_accepted(monkeypatch):
    page = Page(number=1, lines=["NET SALARY PAYABLE (A - B): INR 23,800.00"])
    monkeypatch.setattr(ai_extractor, "chat_json", lambda *a, **k: (slip_reply("23,800.00"), 5))
    facts, _, _ = read_salary_slip([page])
    assert facts.net_pay == D("23800.00")


# ---------- Clean lender names ----------
import pytest

from app.narration import lender_name


@pytest.mark.parametrize("narration, name", [
    ("TO NACH-ACME FINANCE LTD-ZZAC7000012345", "ACME FINANCE LTD"),
    ("NACH DR-ACME TWO WHEELER FIN-UMRN ZZAC7000012345", "ACME TWO WHEELER FIN"),
    ("ACH D- ACME CONSUMER FIN-AC4410298", "ACME CONSUMER FIN"),
    ("ECS DR/ACME HOUSING FINANCE", "ACME HOUSING FINANCE"),
    ("BY TRANSFER-NEFT-ACME AUTO LOANS", "ACME AUTO LOANS"),
])
def test_lender_name_drops_payment_words_and_references(narration, name):
    assert lender_name(narration) == name


def test_lender_name_falls_back_when_nothing_is_left():
    assert lender_name("NACH DR") == "NACH DR"
