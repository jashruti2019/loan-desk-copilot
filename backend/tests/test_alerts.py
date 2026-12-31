"""The alert box: tampering, hidden EMIs, slip or identity mismatch."""

from datetime import date
from decimal import Decimal as D

from app.alerts import build_alerts
from app.calculations import balance_break_details
from app.models import Source, Transaction

SRC = Source(document="bank_statement", page=2, line_text="14/08/2026 UPI-SHOP 50.00 36,050.00")


def line(i, day, debit="0", credit="0", balance="0", narration="X"):
    return Transaction(index=i, date=day, narration=narration, debit=D(debit), credit=D(credit), balance=D(balance),
                       source=SRC)


def test_break_details_give_expected_printed_and_difference():
    lines = [line(0, date(2026, 8, 1), credit="100", balance="1100"),
             line(1, date(2026, 8, 14), debit="50", balance="36050")]        # should be 1,050
    [detail] = balance_break_details(D("1000"), lines)
    assert detail["txn"].index == 1
    assert detail["expected"] == D("1050") and detail["printed"] == D("36050") and detail["difference"] == D("35000")


def base(**changes):
    values = dict(break_details=[], undeclared=[], existing_total=D("0"), new_emi=D("7031"), income=D("40000"),
                  foir=D("0.2"), slip_net_pay=D("40000"), identity_problems=[])
    return {**values, **changes}


def test_no_problems_no_alerts():
    assert build_alerts(**base()) == []


def test_tampering_alert_shows_date_expected_printed_and_difference():
    t = line(1, date(2026, 8, 14), debit="50", balance="36050")
    [alert] = build_alerts(**base(break_details=[{"txn": t, "expected": D("1050"), "printed": D("36050"),
                                                  "difference": D("35000")}]))
    assert alert.kind == "tampering"
    text = " ".join(alert.lines)
    assert "2026-08-14" in text and "Rs 1,050.00" in text and "Rs 36,050.00" in text and "Rs 35,000.00" in text
    assert alert.sources == [SRC]


def test_hidden_emi_alert_shows_lender_amount_and_foir_with_and_without_it():
    hidden = {"lender": "QUICKRUPEE FINTECH PVT", "monthly_amount": D("9500"), "lines": [line(3, date(2026, 6, 7))]}
    # existing 5,000 + 9,500, new EMI 7,031, income 40,000: FOIR 53.83% with it, 30.08% without it
    [alert] = build_alerts(**base(undeclared=[hidden], existing_total=D("14500"), foir=D("0.538275")))
    text = " ".join(alert.lines)
    assert alert.kind == "hidden_emi"
    assert "QUICKRUPEE FINTECH PVT" in text and "Rs 9,500.00 a month" in text
    assert "53.83%" in text and "30.08%" in text


def test_slip_mismatch_alert():
    [alert] = build_alerts(**base(slip_net_pay=D("62000"), income=D("51200")))
    assert alert.kind == "mismatch" and "17.42%" in " ".join(alert.lines)


def test_small_slip_difference_is_not_an_alert():
    assert build_alerts(**base(slip_net_pay=D("40000"), income=D("39000"))) == []


def test_identity_problem_alert():
    [alert] = build_alerts(**base(identity_problems=["The name on the salary slip does not match the form."]))
    assert alert.kind == "mismatch" and "does not match" in alert.lines[0]
