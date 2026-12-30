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
| `bank_statement.pdf` | Bank statement, Jun-Nov 2026 (D08 deliberately Jul-Nov), 3 bank layouts |
| `transactions_truth.json` | Every statement line with its true label (salary / emi / bounce / other). For evaluation only - the app never reads it |
| `expected.json` | Expected facts, EMI, FOIR, rule results, failed rules and decision, with working |

## How expected answers were made

1. The decision and failed rules for each case were **written by hand** from
   `docs/policy.md` in the plan inside `scripts/make_data.py` (`planned_decision`,
   `planned_failed_rules`).
2. The script generates the transactions and computes the exact numbers from them.
   It **stops with an error** if the numbers do not give the planned result.
3. `scripts/check_expected.py` re-derives income, EMI, FOIR, average balance,
   bounces and balance breaks a second, different way from the files on disk.

No app output was used. Regenerate with `python scripts/make_data.py`
(deterministic: same files every time) and verify with `python scripts/check_expected.py`.
