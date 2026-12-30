"""Second, independent check of the expected answers in data/*/*/expected.json.

Run:  python scripts/check_expected.py

make_data.py already stops if its numbers disagree with the hand-written plan.
This script re-derives the key numbers a DIFFERENT way, using only the files
on disk (application.json + transactions_truth.json), so a bug in one method
is unlikely to hide in both:

  * EMI with plain floats (make_data uses Decimal)
  * average balance weighted by how many days each balance lasted
    (make_data walks day by day)
  * bounces counted from distinct bounce dates/labels (return + penalty = one)
  * running-balance breaks re-added from the truth lines

It does NOT run the app. It only reads generated data, so it is safe to run
on data/test (no system output is produced for the test set).
"""

import json
import statistics
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def emi_float(p, n, annual=16.0):
    r = annual / 1200
    return round(p * r * (1 + r) ** n / ((1 + r) ** n - 1))


def check(folder: Path):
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
    opening = float(lines[0]["balance"]) + float(lines[0]["debit"]) - float(lines[0]["credit"])
    if exp["facts"]["balance_breaks"] and exp["facts"]["balance_breaks"][0]["line_index"] == 0:
        problems.append("first line is a break; opening derived from it is unreliable")
    day_close = {}
    for t in lines:
        day_close[date.fromisoformat(t["date"])] = float(t["balance"])
    change_days = sorted(day_close)
    weighted, prev_day, prev_bal = 0.0, start, opening
    for d in change_days:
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


if __name__ == "__main__":
    bad = 0
    for folder in sorted(ROOT.glob("data/*/*")):
        if not (folder / "expected.json").exists():
            continue
        problems = check(folder)
        bad += bool(problems)
        print(f"{folder.name}: {'OK' if not problems else '; '.join(problems)}")
    print("ALL OK" if not bad else f"{bad} applicant(s) disagree")
