"""Second, independent check of the synthetic data and its expected answers.

Run:  python scripts/check_expected.py

make_data.py already stops if its numbers disagree with the hand-written plan.
This script checks the result a DIFFERENT way, using only the files on disk,
and it does not import make_data.py, so a bug in the generator cannot hide here.

Part 1 - numbers (from application.json + transactions_truth.json):
  * EMI with plain floats (make_data uses Decimal)
  * average balance weighted by how many days each balance lasted
    (make_data walks day by day)
  * bounces counted from distinct bounce events (return + penalty = one)
  * running-balance breaks re-added from the truth lines

Part 2 - the actual PDFs (read with pdfplumber):
  * every statement line is found, in order, with the right date, debit or
    credit, balance and FULL narration (wrapped lines joined, nothing cut off)
  * narration words never reach into the next column
  * opening balance and months covered match
  * every page is marked SYNTHETIC
  * account numbers are unique; the slip shows the statement's last 4 digits
  * slip net pay matches expected.json

This is a data check, not the app: it is safe to run on data/test.
"""

import json
import re
import statistics
from datetime import date, datetime, timedelta
from pathlib import Path

import pdfplumber

ROOT = Path(__file__).resolve().parent.parent


# ==========================================================================
# Part 1: numbers from the JSON files
# ==========================================================================
def emi_float(p, n, annual=16.0):
    r = annual / 1200
    return round(p * r * (1 + r) ** n / ((1 + r) ** n - 1))


def opening_from_truth(lines):
    first = lines[0]
    return float(first["balance"]) + float(first["debit"]) - float(first["credit"])


def check_numbers(folder: Path):
    app = json.loads((folder / "application.json").read_text())
    exp = json.loads((folder / "expected.json").read_text())
    lines = json.loads((folder / "transactions_truth.json").read_text())
    problems = []

    # Income: median of monthly salary totals
    months = exp["facts"]["months_covered"]
    per_month = {m: 0.0 for m in months}
    for t in lines:
        if t["label"] == "salary":
            per_month[t["date"][:7]] += float(t["credit"])
    income = statistics.median(per_month.values())

    # EMI and FOIR
    new_emi = emi_float(float(app["loan_amount"]), app["tenure_months"])
    existing = float(exp["facts"]["existing_emis_total"])
    foir = (existing + new_emi) / income

    # Average balance: each balance weighted by the number of days it lasted
    y, m = map(int, months[0].split("-"))
    start = date(y, m, 1)
    y, m = map(int, months[-1].split("-"))
    end = date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1)
    opening = opening_from_truth(lines)
    if exp["facts"]["balance_breaks"] and exp["facts"]["balance_breaks"][0]["line_index"] == 0:
        problems.append("first line is a break; opening derived from it is unreliable")
    day_close = {}
    for t in lines:
        day_close[date.fromisoformat(t["date"])] = float(t["balance"])
    weighted, prev_day, prev_bal = 0.0, start, opening
    for d in sorted(day_close):
        weighted += prev_bal * (d - prev_day).days
        prev_day, prev_bal = d, day_close[d]
    weighted += prev_bal * ((end - prev_day).days + 1)
    avg = weighted / ((end - start).days + 1)

    # Bounces: one per distinct "bounce YYYY-MM" event in the truth notes
    events = {t["note"].split(" (")[0] for t in lines if t["label"] == "bounce"}

    # Running balance breaks
    breaks, prev = 0, opening
    for t in lines:
        if abs(prev - float(t["debit"]) + float(t["credit"]) - float(t["balance"])) > 0.005:
            breaks += 1
        prev = float(t["balance"])

    def near(a, b, tol, name):
        if abs(a - b) > tol:
            problems.append(f"{name}: independent={a} expected={b}")

    near(income, float(exp["facts"]["monthly_income"]), 0.01, "income")
    near(new_emi, float(exp["calculations"]["new_emi"]), 0, "new_emi")
    near(foir, float(exp["calculations"]["foir"]), 1e-6, "foir")
    near(avg, float(exp["facts"]["average_balance"]), 0.01, "average_balance")
    near(len(events), exp["facts"]["bounce_count"], 0, "bounces")
    near(breaks, len(exp["facts"]["balance_breaks"]), 0, "balance_breaks")
    return problems


# ==========================================================================
# Part 2: the PDFs themselves
# ==========================================================================
MONEY = re.compile(r"^\d{1,3}(,\d{2,3})*\.\d{2}$|^\d+\.\d{2}$")
NARRATION_HEADERS = {"Narration", "Description", "Particulars"}
DEBIT_HEADERS = {"Withdrawal", "Withdrawals", "Debit"}
CREDIT_HEADERS = {"Deposit", "Deposits", "Credit"}
DATE_FORMATS = ["%d/%m/%y", "%d-%m-%Y", "%d.%m.%Y", "%d %b %Y"]


def to_float(text):
    return float(text.replace(",", ""))


def parse_date(words, i):
    """Try to read a date starting at words[i] (1 word, or 3 words like '05 Jun 2026')."""
    for fmt in DATE_FORMATS:
        n = 3 if " " in fmt else 1
        chunk = " ".join(w["text"] for w in words[i:i + n])
        try:
            return datetime.strptime(chunk, fmt).date()
        except ValueError:
            continue
    return None


def group_lines(words):
    """Group words into visual lines by their vertical position (2 pt tolerance)."""
    lines = []
    for w in sorted(words, key=lambda w: (round(w["top"]), w["x0"])):
        if lines and abs(w["top"] - lines[-1][0]["top"]) <= 2:
            lines[-1].append(w)
        else:
            lines.append([w])
    return [sorted(line, key=lambda w: w["x0"]) for line in lines]


def find_columns(line):
    """If this line is the table header, return the column positions it shows."""
    texts = {w["text"] for w in line}
    if not (texts & NARRATION_HEADERS) or "Balance" not in texts:
        return None
    narr = next(w for w in line if w["text"] in NARRATION_HEADERS)
    to_right = [w["x0"] for w in line if w["x0"] > narr["x1"] + 2]
    cols = {"narr_left": narr["x0"], "narr_right": min(to_right),
            "balance": next(w["x0"] for w in line if w["text"] == "Balance")}
    for w in line:
        if w["text"] in DEBIT_HEADERS:
            cols["debit"] = w["x0"]
        if w["text"] in CREDIT_HEADERS:
            cols["credit"] = w["x0"]
    return cols


def read_statement(pdf_path):
    """Return (header_text, opening_balance, rows, problems) from a statement PDF.

    Each row: {"date", "debit", "credit", "balance", "narration"}.
    """
    rows, problems, opening, cols = [], [], None, None
    header_text = ""
    with pdfplumber.open(pdf_path) as pdf:
        for page_no, page in enumerate(pdf.pages, 1):
            text = page.extract_text() or ""
            if page_no == 1:
                header_text = text
            if "SYNTHETIC" not in text:
                problems.append(f"page {page_no} not marked SYNTHETIC")
            in_table = False
            for line in group_lines(page.extract_words()):
                found = find_columns(line)
                if found:
                    cols, in_table = found, True
                    continue
                if not in_table:
                    continue
                joined = " ".join(w["text"] for w in line).upper()
                if "OPENING BALANCE" in joined:
                    if opening is None:  # ignore the "Opening Balance" in an end-of-statement summary
                        opening = to_float(next(w["text"] for w in reversed(line) if MONEY.match(w["text"])))
                    continue
                if "CLOSING BALANCE" in joined or "SYNTHETIC DOCUMENT" in joined:
                    continue

                narr_words = [w for w in line if cols["narr_left"] - 2 <= w["x0"] < cols["narr_right"]]
                for w in narr_words:  # nothing may run into the next column
                    if w["x1"] > cols["narr_right"] - 1:
                        problems.append(f"page {page_no}: narration word '{w['text']}' touches next column")
                row_date = next((d for d in (parse_date(line, i) for i in range(len(line))) if d), None)
                money = [w for w in line if w["x0"] >= cols["narr_right"] and MONEY.match(w["text"])]

                if row_date and money:  # a transaction line
                    balance = money[-1]
                    amount = money[-2] if len(money) >= 2 else None
                    debit = credit = 0.0
                    if amount is not None:
                        # a Dr/Cr column sits left of Balance (a "CR" after the balance is not one)
                        texts = [w["text"] for w in line if w["x1"] < cols["balance"]]
                        centre = (amount["x0"] + amount["x1"]) / 2
                        if "DR" in texts or "CR" in texts:  # layout with a Dr/Cr column
                            is_debit = "DR" in texts
                        else:
                            is_debit = cols["debit"] <= centre < cols["credit"]
                        if is_debit:
                            debit = to_float(amount["text"])
                        else:
                            credit = to_float(amount["text"])
                    rows.append({"date": row_date, "debit": debit, "credit": credit,
                                 "balance": to_float(balance["text"]),
                                 "narration": " ".join(w["text"] for w in narr_words)})
                elif rows and narr_words and len(narr_words) == len(line):  # wrapped narration
                    rows[-1]["narration"] += " " + " ".join(w["text"] for w in narr_words)
    return header_text, opening, rows, problems


def squash(text):
    return re.sub(r"\s+", "", text)


def check_pdfs(folder: Path, accounts_seen: dict):
    exp = json.loads((folder / "expected.json").read_text())
    truth = json.loads((folder / "transactions_truth.json").read_text())
    header, opening, rows, problems = read_statement(folder / "bank_statement.pdf")

    # Every line, in order
    if len(rows) != len(truth):
        problems.append(f"statement lines found {len(rows)}, truth has {len(truth)}")
    for i, (r, t) in enumerate(zip(rows, truth)):
        want = (t["date"], float(t["debit"]), float(t["credit"]), float(t["balance"]))
        got = (r["date"].isoformat(), r["debit"], r["credit"], r["balance"])
        if got != want:
            problems.append(f"line {i}: pdf {got} != truth {want}")
        if squash(r["narration"]) != squash(t["narration"]):
            problems.append(f"line {i}: narration pdf '{r['narration']}' != truth '{t['narration']}'")

    # Opening balance and months covered
    if opening is None or abs(opening - opening_from_truth(truth)) > 0.005:
        problems.append(f"opening balance pdf={opening} truth={opening_from_truth(truth)}")
    months = sorted({r["date"].strftime("%Y-%m") for r in rows})
    if months != exp["facts"]["months_covered"]:
        problems.append(f"months in pdf {months} != expected {exp['facts']['months_covered']}")

    # Account number: unique, and matches the slip's last 4 digits
    account = re.search(r"(?:Account No|A/C Number|Account Number)\s*:?\s*(\d{8,})", header)
    with pdfplumber.open(folder / "salary_slip.pdf") as slip_pdf:
        slip = "\n".join(p.extract_text() or "" for p in slip_pdf.pages)
    slip_acc = re.search(r"Bank A/c:?\s*X+(\d{4})", slip)
    if not account:
        problems.append("statement account number not found")
    else:
        acc = account.group(1)
        if acc in accounts_seen:
            problems.append(f"account {acc} also used by {accounts_seen[acc]}")
        accounts_seen[acc] = folder.name
        if not slip_acc or slip_acc.group(1) != acc[-4:]:
            problems.append(f"slip account {slip_acc and slip_acc.group(1)} != statement last 4 {acc[-4:]}")

    # Slip net pay and SYNTHETIC mark
    net = re.search(r"(?:Net Pay|NET SALARY PAYABLE[^:]*):\s*(?:Rs|INR)\s*([\d,]+\.\d{2})", slip)
    if not net or to_float(net.group(1)) != float(exp["facts"]["slip_net_pay"]):
        problems.append(f"slip net pay {net and net.group(1)} != expected {exp['facts']['slip_net_pay']}")
    if "SYNTHETIC" not in slip:
        problems.append("slip not marked SYNTHETIC")
    return problems, len(rows)


if __name__ == "__main__":
    bad = 0
    accounts = {}
    for folder in sorted(ROOT.glob("data/*/*")):
        if not (folder / "expected.json").exists():
            continue
        problems = check_numbers(folder)
        pdf_problems, n_rows = check_pdfs(folder, accounts)
        problems += pdf_problems
        bad += bool(problems)
        status = "OK" if not problems else f"{len(problems)} problem(s)"
        print(f"{folder.name}: {status} ({n_rows} statement lines read from PDF)")
        for p in problems[:8]:
            print(f"    - {p}")
    print("ALL OK" if not bad else f"{bad} applicant(s) have problems")
