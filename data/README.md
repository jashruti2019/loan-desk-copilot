# Data (all SYNTHETIC)

Every person, employer, bank, lender, IFSC (prefix `ZZ`) and account number here
is invented. Every PDF is marked SYNTHETIC on each page.

```
data/dev/D01..D10   development set - use for building, debugging and prompt changes
data/test/T01..T05  final test set  - DO NOT run the app on these until the final test (Phase 5)
data/EXPECTED.md    summary of expected answers with short working
```

Each applicant folder has:

| File | What it is |
|---|---|
| `application.json` | Application form: name, loan amount, tenure, application date, declared EMIs |
| `salary_slip.pdf` | Latest salary slip (November 2026), 2 layouts |
| `bank_statement.pdf` | Bank statement, Jun-Nov 2026 (D08 deliberately Jul-Nov), 4 bank layouts (see below) |
| `transactions_truth.json` | Every statement line with its true label (salary / emi / bounce / other). For evaluation only - the app never reads it |
| `expected.json` | Expected facts, EMI, FOIR, rule results, failed rules and decision, with working |

## Bank layouts

| Layout | Bank (invented) | Used by | Style |
|---|---|---|---|
| A | Kaveri Valley Bank | D01 D04 D07 D10 T03 | Ruled table, dd/mm/yy, Withdrawal/Deposit columns, Indian digit grouping |
| B | Saptagiri People's Bank | D02 D05 D08 T01 T04 | Ruled table, dd-mm-yyyy, Debit/Credit columns, plain numbers, "CR" after balance |
| C | Lotus Harbour Bank | D03 D06 D09 T02 | No table lines, "05 Jun 2026", one amount column with DR/CR, wrapped narrations |
| D | Vindhya Commercial Bank | **T05 only** | Landscape, serial-number column, date after narration, dd.mm.yyyy, "Cr" suffix |

**Layout D exists only in the final test set.** It checks whether extraction works on a
bank format never seen in development. Never use T05 or layout D for debugging or
prompt changes.

## How expected answers were made

1. The decision and failed rules for each case were **written by hand** from
   `docs/policy.md` in the plan inside `scripts/make_data.py` (`planned_decision`,
   `planned_failed_rules`).
2. The script generates the transactions and computes the exact numbers from them.
   It **stops with an error** if the numbers do not give the planned result.
3. `scripts/check_expected.py` (does not import the generator) re-derives income,
   EMI, FOIR, average balance, bounces and balance breaks a different way, and reads
   every PDF back: every statement line's date, amount, balance and full narration,
   opening balance, months covered, account numbers (unique, slip last 4 digits match),
   slip net pay and the SYNTHETIC mark.

No app output was used. Regenerate with `python scripts/make_data.py`
(deterministic: same files every time; tools pinned in `scripts/requirements.txt`) and verify with `python scripts/check_expected.py`.
