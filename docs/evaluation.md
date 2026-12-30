# Evaluation

How the copilot scores against the hand-written expected answers. All runs use the
**development set only** (`data/dev`, 10 applicants). The final test set (`data/test`)
has not been run.

Produced by `backend/evaluate.py`. Every run's full output is saved in
[`docs/eval-runs/`](eval-runs/).

What is measured:
- **Fact accuracy:** 10 key facts per applicant (income, slip net pay, existing EMIs,
  new EMI, FOIR, average balance, bounces, months covered, balance breaks, undeclared
  EMIs) compared with `expected.json`.
- **Label accuracy:** every statement line's label (salary / emi / bounce / other)
  compared with the generator's truth file.
- **Rule accuracy:** R1-R8 status (PASS / FAIL / UNKNOWN) for every applicant.
- **Decision accuracy:** APPROVE / REJECT / REFER.
- **Wrong approvals:** shown separately, because they are the most expensive mistake.

## 1. First real-AI result (before any prompt change)

- **Model and prompts:** `openai/gpt-oss-120b`, with the prompts exactly as built in Phase 2 (`PROMPT_VERSION = "v2"`).
- **Fresh run:** run on 2026-12-31 with `python evaluate.py --fresh`, so there were new AI calls and no cache.
- **Lost report:** the run finished, but the script crashed while printing its report (the Windows console could not print a "✗" character). The per-applicant decisions, times and tokens had already been printed, and are quoted below.
- **Recovered detail:** the facts, labels and rules come from replaying the same cached AI replies immediately afterwards ([run file](eval-runs/dev-20261231-031807.md)). No code or prompt changed in between, so they are the first run's AI answers.

| Measure | First result |
|---|---|
| Fact accuracy | 94/100 (94%) |
| Label accuracy | 1383/1406 lines (98.4%). Salary recall 71%, EMI recall 87%, bounce recall 100%; precision 100% for all three |
| Rule accuracy | 71/80 (89%) |
| Decision accuracy | **8/10 (80%)** |
| **Wrong approvals** | **0** |
| Response time (fresh) | mean 6.2 s, max 7.4 s per applicant (3 AI calls each) |
| Tokens (fresh) | mean 2,430 per applicant, total 24,296 for 10 |
| AI-worded notes that passed the code checks | 10/10 |

| ID | Decision | Expected | Time (fresh) | Tokens (fresh) |
|---|---|---|---|---|
| D01 | APPROVE | APPROVE | 7.39 s | 2,531 |
| D02 | **REFER** | REJECT | 7.01 s | 2,423 |
| D03 | REJECT | REJECT | 5.17 s | 2,420 |
| D04 | APPROVE | APPROVE | 6.83 s | 2,484 |
| D05 | **REFER** | REJECT | 6.75 s | 2,484 |
| D06 | REJECT | REJECT | 5.79 s | 2,479 |
| D07 | REFER | REFER | 6.29 s | 2,329 |
| D08 | REFER | REFER | 6.11 s | 2,467 |
| D09 | REFER | REFER | 4.77 s | 2,216 |
| D10 | REJECT | REJECT | 6.32 s | 2,463 |

### Every failure in the first result

All failures are on **bank layout B** (Saptagiri People's Bank: D02, D05, D08).

1. **D02, D05, D08: salary not recognised.** The AI did not label narrations like
   `NEFT/…/NILGIRI FOODS PVT LTD/SAL FOR JUN 2026` as salary. After cleaning, the AI saw
   `NEFT NILGIRI FOODS PVT LTD SAL FOR`. With no salary found, income was unknown, so R1,
   R2 and R5 became UNKNOWN.
   - D02 and D05 came out **REFER instead of REJECT**.
   - D08 was REFER anyway (missing month), so its decision was right, but for an incomplete set of reasons.
2. **D05: EMI not recognised.** `ACH D- SWIFTCASH CONSUMER FIN-SW4410298` was not labelled
   as an EMI. The same lender written as `TO NACH-SWIFTCASH CONSUMER FIN` in D03 was labelled correctly.

The direction of these errors was safe: missing facts became UNKNOWN, and UNKNOWN gave
REFER, never a wrong approval. A human would still have to redo the income work for
these files.

## 2. Fixes and new scores

### Fix 1: labelling prompt names common narration styles (`PROMPT_VERSION = "v3"`)

**Change.** The labelling prompt now says that salary narrations are often abbreviated
('SAL', 'SAL FOR', 'SALARY', 'PAYROLL'), and that auto-debits look like 'NACH DR',
'TO NACH', 'ACH D', 'ACH DR' or 'ECS DR' followed by the lender. SIPs, insurance,
rent, utilities and credit-card bills are still excluded. No code, rule or expected
answer changed.

**New score** (fresh run, [run file](eval-runs/dev-20261231-032323.md)):

| Measure | First result | After fix 1 |
|---|---|---|
| Fact accuracy | 94/100 | **100/100** |
| Label accuracy | 98.4% | **100%** (1406/1406) |
| Rule accuracy | 71/80 | **80/80** |
| Decision accuracy | 8/10 | **10/10** |
| Wrong approvals | 0 | 0 |
| Mean time per applicant | 6.2 s | 6.2 s |
| Mean tokens per applicant | 2,430 | 2,617 (longer prompt) |

**Caveat.** The new hints describe narration styles that appear in the development
data, so a perfect development score partly reflects tuning to it. Only the held-out
test set (Phase 5) shows whether the fix generalises. One test file uses a bank layout
that never appears in development.
