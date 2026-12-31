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

### Fix 2: short officer-style note and Indian number format (note prompt v4, then v5)

**Change.**
- Money shown to the officer uses Indian grouping (Rs 1,33,097.51).
- The note prompt asks for what an officer writes:
  - the recommendation first;
  - only the failed or unknown rules, with their IDs and numbers;
  - one sentence with the other key figures;
  - for R5/R6/R7 problems, a warning that the figures cannot be relied on;
  - the closing line that the officer decides.
- It must not go through R1 to R8 one by one.
- v4 still produced an R1-R8 walk-through for APPROVE files, so v5 adds: "cite rule IDs only for failed or unknown rules; if everything passed, say all policy checks passed".
- The code checks on the note did not change: numbers, rule IDs, statuses and decision words are still checked, and the template is used if the note fails.

**New score.**

| Measure | After fix 1 | After fix 2 (v4 note, fresh) | After fix 2 (v5 note) |
|---|---|---|---|
| Fact accuracy | 100/100 | 100/100 | 100/100 |
| Label accuracy | 100% | 100% | 100% |
| Rule accuracy | 80/80 | 80/80 | 80/80 |
| Decision accuracy | 10/10 | 10/10 | 10/10 |
| Wrong approvals | 0 | 0 | 0 |
| AI notes that passed the code checks | 10/10 | 10/10 | 10/10 |
| Mean time / tokens per applicant | 6.2 s / 2,617 | 6.8 s / 2,796 | not comparable (see below) |

- **v4 note, fresh.** [Run file](eval-runs/dev-20261231-032902.md): every AI call was new.
- **v5 note.** [Run file](eval-runs/dev-20261231-172901.md): run with `--patient`, without `--fresh`. Only the note was asked again; the slip and label answers are the saved v4-run replies from the same prompt versions. Its time and token figures therefore cover only the note calls (about 990 tokens per note) and cannot be compared with the fresh runs.
- **Example (D01, APPROVE, 24 words).** "Recommendation: APPROVE. All policy checks passed. Income Rs 58,400.00, FOIR 23.54%, average balance Rs 1,33,097.51, bounces 0. Final decision rests with the credit officer."

**Remaining weaknesses in the v5 notes** (all 10 passed the code checks; these are wording issues, not wrong facts):
- D02 states the income twice.
- D08 (R6 failed) does not add the "cannot be relied on until verified" sentence that D07 and D09 do.
- Note length varies from 24 to 72 words.

**The 03:33 run is NOT a real score.** [`dev-20261231-033354`](eval-runs/dev-20261231-033354.md)
- **What happened.** The free Groq limit of 100 requests a day ran out during this run. 8 of 10 applicants got rate-limit errors, so their slip and labels were never read and they fell to UNKNOWN/REFER. It shows 5/10 decisions and 53/100 facts, but that measures the quota, not the copilot.
- **The file.** It is kept for the record and marked as not a real score inside the file.
- **What changed because of it.** AI replies are now cached per prompt, so changing the note prompt re-asks only the note. `evaluate.py --patient` waits out rate limits instead of failing.

### Code fixes made during this phase (no score change on the dev set)

These came from review findings. Each was written test-first.
- Separate loans from the same lender.
- Bounces from different lenders on the same day.
- Identity check (R5).
- Note status and contradiction checks.
- Recurring NACH/ACH/ECS debit check.
- Net pay only from a net pay line.
- **One loan whose EMI changes midway** (e.g. Rs 5,000 then Rs 5,200) is counted once, at the latest amount, with a note for the officer. Two loans in the same months still count as two, and an unclear pattern keeps both (the safer, higher FOIR) and shows a warning. No dev file has this pattern, so it is covered by unit tests only.

### Summary

| | First result | Final (dev) |
|---|---|---|
| Decision accuracy | 8/10 | 10/10 |
| Fact accuracy | 94/100 | 100/100 |
| Label accuracy | 98.4% | 100% |
| Rule accuracy | 71/80 | 80/80 |
| Wrong approvals | 0 | 0 |

These are development-set numbers after tuning on the development set. The held-out test set has not been run.

## 3. Phase 4 (extras) and the score afterwards

**What changed** (code only; no prompt, rule or expected answer changed):
- Uploads get their own ID from the app.
- Officer decisions are kept in the browser, and a decision is marked outdated when the draft changes.
- An old declared EMI amount counts as declared.
- Lender names are clean and shown with the monthly amount.
- Clicking a figure shows its source and working.
- An alert box covers tampering, hidden EMIs and slip or identity mismatches.
- When FOIR is the only failed rule, the largest loan that fits is shown as a suggestion.

**Score** ([run file](eval-runs/dev-20261231-180206.md)):

| Measure | Before Phase 4 | After Phase 4 |
|---|---|---|
| Fact accuracy | 100/100 | 100/100 |
| Label accuracy | 100% | 100% |
| Rule accuracy | 80/80 | 80/80 |
| Decision accuracy | 10/10 | 10/10 |
| Wrong approvals | 0 | 0 |
| AI notes that passed the code checks | 10/10 | 10/10 |

**How it was run.**
- The run used `--patient`, without `--fresh`. The slip and label answers are the saved replies from the earlier fresh run. Phase 4 changed only code that runs after the AI, so this measures the Phase 4 changes. It does not re-measure the AI.
- Only D06's note was asked again: its R8 detail now reads "QUICKRUPEE FINTECH PVT (Rs 9,500.00 a month)". The other nine notes were served from the cache, because the facts they are given did not change.
- Time and tokens in this run are therefore not comparable with the fresh runs.

**What the new parts show on the dev set:**
- **D07 alert:** "2026-09-01: expected balance Rs 95,685.22, printed Rs 1,30,685.22, difference +Rs 35,000.00", and the reverse on 2026-10-01.
- **D06 alert:** "QUICKRUPEE FINTECH PVT: Rs 9,500.00 a month ..." and "FOIR with it: 53.83%; without it: 30.08%".
- **D09 alert:** slip Rs 62,000.00 vs bank Rs 51,200.00, 17.42% apart.
- **D03 suggestion:** FOIR is its only failed rule, so it gets a suggestion of Rs 91,000 over 36 months (EMI Rs 3,199, FOIR 49.998%). This matches the hand calculation. D06 gets no suggestion because R8 also failed.
- **Untested on dev:** the EMI-change and declared-old-amount paths never occur in the dev data. They are covered by unit tests only.

## 4. Fresh dev run on the version frozen before the test

Before the final test, the dev set was run once more with `--fresh`, so every AI call was new on the exact code that is frozen ([run file](eval-runs/dev-20261231-181420.md)):

| Measure | Result |
|---|---|
| Fact accuracy | 100/100 |
| Label accuracy | 1406/1406 (100%) |
| Rule accuracy | 80/80 |
| Decision accuracy | 10/10 |
| Wrong approvals | 0 |
| AI notes that passed the code checks | 10/10 |
| Time per applicant | mean 5.3 s, max 6.3 s (3 AI calls each) |
| Tokens per applicant | mean 2,660, total 26,605 |

This version is tagged `frozen-before-test` in git. The test set is run once on it.
