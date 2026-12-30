"""Tests for app/pdf_reader.py and app/statement_parser.py (development data only)."""

from datetime import date
from decimal import Decimal as D
from pathlib import Path

import pytest

from app.calculations import balance_breaks
from app.pdf_reader import Page, PdfReadError, read_pdf
from app.statement_parser import (UnknownLayoutError, find_account_number, find_period, parse_amount,
                                  parse_date, parse_statement)

DEV = Path(__file__).resolve().parents[2] / "data" / "dev"


# ---------- bad files ----------
def test_empty_file_is_rejected_clearly():
    with pytest.raises(PdfReadError, match="empty"):
        read_pdf(b"", "bank_statement.pdf")


def test_non_pdf_is_rejected_clearly():
    with pytest.raises(PdfReadError, match="not a PDF"):
        read_pdf(b"hello, I am a text file", "bank_statement.pdf")


def test_damaged_pdf_is_rejected_clearly():
    with pytest.raises(PdfReadError):
        read_pdf(b"%PDF-1.4\n this is not really a pdf body", "bank_statement.pdf")


def test_unknown_layout_raises_instead_of_guessing():
    pages = [Page(number=1, lines=["Dear customer, thank you for banking with us.", "Regards"])]
    with pytest.raises(UnknownLayoutError, match="not supported"):
        parse_statement(pages)


def test_unsupported_date_format_is_not_guessed():
    # 05.06.2026 is not a format the parser knows, so the line is not read as a transaction
    pages = [Page(number=1, lines=["05.06.2026 SOME PAYMENT 1,000.00 DR 9,000.00"])]
    with pytest.raises(UnknownLayoutError):
        parse_statement(pages)


# ---------- small parsers ----------
def test_parse_amount_formats():
    assert parse_amount("1,23,456.00") == D("123456.00")
    assert parse_amount("123,456.78") == D("123456.78")
    assert parse_amount("58200.00 CR") == D("58200.00")
    assert parse_amount("1,500.00 Dr") == D("-1500.00")
    assert parse_amount("") is None
    assert parse_amount("abc") is None


def test_parse_date_formats():
    assert parse_date("05/06/26") == date(2026, 6, 5)
    assert parse_date("05-06-2026") == date(2026, 6, 5)
    assert parse_date("05 Jun 2026") == date(2026, 6, 5)
    assert parse_date("31/02/26") is None


def test_header_facts():
    lines = ["Account No: 50100417263981 Account Type: SAVINGS", "Statement Period: 01/06/2026 To 30/11/2026"]
    assert find_account_number(lines) == "50100417263981"
    assert find_period(lines) == (date(2026, 6, 1), date(2026, 11, 30))


def test_text_layout_joins_wrapped_narration():
    pages = [Page(number=1, lines=[
        "B/F OPENING BALANCE 1,000.00",
        "01 Jun 2026 BY TRANSFER-NEFT-SOME EMPLOYER 40,000.00 CR 41,000.00",
        "LTD-SALARY-JUN26",
        "02 Jun 2026 TO UPI SHOP 500.00 DR 40,500.00",
        "SYNTHETIC DOCUMENT - not a real bank document Page 1",
    ])]
    st = parse_statement(pages)
    assert st.opening_balance == D("1000.00")
    assert [t.narration for t in st.transactions] == [
        "BY TRANSFER-NEFT-SOME EMPLOYER LTD-SALARY-JUN26", "TO UPI SHOP"]
    assert st.transactions[0].credit == D("40000.00") and st.transactions[1].debit == D("500.00")


# ---------- a real development statement ----------
def test_d01_statement_reads_completely():
    st = parse_statement(read_pdf((DEV / "D01" / "bank_statement.pdf").read_bytes()))
    assert st.period_start == date(2026, 6, 1) and st.period_end == date(2026, 11, 30)
    assert st.opening_balance is not None
    assert len(st.transactions) > 100
    assert balance_breaks(st.opening_balance, st.transactions) == []   # every line was read correctly
    first = st.transactions[0]
    assert first.source.page == 1 and first.narration in first.source.line_text
