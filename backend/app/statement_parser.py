"""Turn bank statement pages into transactions, using Python only (no AI).

Two ways to find transaction lines, tried in order:
  1. Ruled tables: find the header row by its words (date, narration, debit,
     credit, balance) and read each column by position.
  2. Text lines shaped like:  <date> <narration> <amount> DR|CR <balance>
     (statements without table lines). Wrapped narration lines are joined.

If neither finds any transactions, UnknownLayoutError is raised: the app then
says so and recommends REFER. It never guesses.
"""

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from app.models import Source, Statement, Transaction
from app.pdf_reader import Page


class UnknownLayoutError(Exception):
    """No transactions could be found: the statement layout is not supported."""


# ---------------------------------------------------------------- small parsers
# Date formats seen in the development statements. Others are deliberately not guessed.
DATE_FORMATS = {
    r"\d{2}/\d{2}/\d{4}": "%d/%m/%Y",          # 05/06/2026
    r"\d{2}/\d{2}/\d{2}": "%d/%m/%y",          # 05/06/26
    r"\d{2}-\d{2}-\d{4}": "%d-%m-%Y",          # 05-06-2026
    r"\d{2} [A-Z][a-z]{2} \d{4}": "%d %b %Y",  # 05 Jun 2026
}
DATE_ANYWHERE = re.compile("|".join(f"({p})" for p in DATE_FORMATS))
AMOUNT = r"\d{1,3}(?:,\d{2,3})*\.\d{2}|\d+\.\d{2}"   # 1,23,456.00 or 123,456.00 or 123456.00


def parse_date(text: str) -> date | None:
    text = (text or "").strip()
    for pattern, fmt in DATE_FORMATS.items():
        if re.fullmatch(pattern, text):
            try:
                return datetime.strptime(text, fmt).date()
            except ValueError:
                return None
    return None


def parse_amount(text: str | None) -> Decimal | None:
    """'1,23,456.00' -> Decimal('123456.00'); a trailing DR means a negative balance."""
    if not text:
        return None
    cleaned = text.replace(",", "").replace("Rs", "").replace("INR", "").strip()
    negative = cleaned.upper().endswith("DR")
    cleaned = re.sub(r"(?i)\s*(CR|DR)$", "", cleaned).strip()
    if not re.fullmatch(r"\d+\.\d{2}", cleaned):
        return None
    try:
        value = Decimal(cleaned)
    except InvalidOperation:
        return None
    return -value if negative else value


def clean(cell: str | None) -> str:
    return " ".join((cell or "").split())   # newlines inside a table cell -> single spaces


# ---------------------------------------------------------------- header facts
def find_account_number(lines: list[str]) -> str | None:
    for line in lines:
        m = re.search(r"(?i)(?:account|a/c)\s*(?:no|number)\.?\s*:?\s*(\d{6,})", line)
        if m:
            return m.group(1)
    return None


def find_account_holder(lines: list[str]) -> str | None:
    """The account holder's name from the header, e.g. 'Account Holder: MEERA JOSHI'."""
    for line in lines:
        m = re.search(r"(?i)(?:account holder|customer name|account name)\s*:?\s*([A-Za-z][A-Za-z .]*[A-Za-z])", line)
        if m:
            return m.group(1).strip()
    return None


def find_period(lines: list[str]) -> tuple[date | None, date | None]:
    """First line that mentions a period and holds two dates."""
    for line in lines:
        if re.search(r"(?i)period|from", line):
            found = [parse_date(m.group(0)) for m in DATE_ANYWHERE.finditer(line)]
            found = [d for d in found if d]
            if len(found) >= 2:
                return found[0], found[1]
    return None, None


# ---------------------------------------------------------------- 1. ruled tables
def find_columns(header: list[str | None]) -> dict[str, int] | None:
    """Map column roles to positions using the header words. None if not a statement header."""
    words = [clean(h).lower() for h in header]
    roles = {
        "date": ("date",),
        "narration": ("narration", "description", "particulars", "details"),
        "debit": ("withdrawal", "debit"),
        "credit": ("deposit", "credit"),
        "balance": ("balance",),
    }
    columns = {}
    for role, keys in roles.items():
        for i, w in enumerate(words):
            if any(k in w for k in keys) and i not in columns.values():
                columns[role] = i
                break
    return columns if len(columns) == len(roles) else None


def rows_from_tables(pages: list[Page]) -> tuple[list[dict], dict | None]:
    rows, opening = [], None
    for page in pages:
        for table in page.tables:
            if not table:
                continue
            cols = find_columns(table[0])
            if not cols:
                continue
            for cells in table[1:]:
                get = lambda role: clean(cells[cols[role]]) if cols[role] < len(cells) else ""
                line_text = " | ".join(clean(c) for c in cells if clean(c))
                day = parse_date(get("date"))
                if day is None:
                    if "opening balance" in get("narration").lower() and opening is None:
                        opening = {"balance": parse_amount(get("balance")), "page": page.number, "text": line_text}
                    continue
                rows.append({"date": day, "narration": get("narration"),
                             "debit": parse_amount(get("debit")) or Decimal("0"),
                             "credit": parse_amount(get("credit")) or Decimal("0"),
                             "balance": parse_amount(get("balance")),
                             "page": page.number, "text": line_text})
    return rows, opening


# ---------------------------------------------------------------- 2. text lines
TEXT_ROW = re.compile(
    rf"^(?P<date>{DATE_ANYWHERE.pattern})\s+(?P<narration>.*?)\s+(?P<amount>{AMOUNT})\s+"
    rf"(?P<kind>DR|CR|Dr|Cr)\s+(?P<balance>(?:{AMOUNT})(?:\s*(?:CR|DR|Cr|Dr))?)$")


def rows_from_text(pages: list[Page]) -> tuple[list[dict], dict | None]:
    rows, opening = [], None
    for page in pages:
        last_row_on_page = None
        for line in page.lines:
            m = TEXT_ROW.match(line)
            if m and parse_date(m.group("date")):
                amount = parse_amount(m.group("amount"))
                is_debit = m.group("kind").upper() == "DR"
                row = {"date": parse_date(m.group("date")), "narration": m.group("narration"),
                       "debit": amount if is_debit else Decimal("0"),
                       "credit": Decimal("0") if is_debit else amount,
                       "balance": parse_amount(m.group("balance")), "page": page.number, "text": line}
                rows.append(row)
                last_row_on_page = row
            elif "opening balance" in line.lower() and opening is None:
                amounts = re.findall(AMOUNT, line)
                if amounts:
                    opening = {"balance": parse_amount(amounts[-1]), "page": page.number, "text": line}
            elif (last_row_on_page is not None and not re.search(AMOUNT, line)
                  and not re.search(r"(?i)\bpage \d+$", line)):
                # a wrapped narration line belongs to the line above it
                last_row_on_page["narration"] += " " + line
                last_row_on_page["text"] += " " + line
            else:
                last_row_on_page = None   # a header, footer or summary line ends the wrap
    return rows, opening


# ---------------------------------------------------------------- main entry
def parse_statement(pages: list[Page]) -> Statement:
    first_page = pages[0].lines
    rows, opening = rows_from_tables(pages)
    if not rows:
        rows, opening = rows_from_text(pages)
    if not rows:
        raise UnknownLayoutError(
            "No transaction lines could be read from the bank statement. Its layout is not supported "
            "yet, so the file needs a manual review.")
    if any(r["balance"] is None for r in rows):
        bad = next(r for r in rows if r["balance"] is None)
        raise UnknownLayoutError(f"A balance could not be read on page {bad['page']}: '{bad['text']}'.")

    transactions = [
        Transaction(index=i, date=r["date"], narration=r["narration"], debit=r["debit"], credit=r["credit"],
                    balance=r["balance"], source=Source(document="bank_statement", page=r["page"], line_text=r["text"]))
        for i, r in enumerate(rows)
    ]
    start, end = find_period(first_page)
    return Statement(
        account_number=find_account_number(first_page),
        account_holder=find_account_holder(first_page),
        period_start=start, period_end=end,
        opening_balance=opening["balance"] if opening else None,
        opening_source=Source(document="bank_statement", page=opening["page"], line_text=opening["text"]) if opening else None,
        transactions=transactions,
    )
