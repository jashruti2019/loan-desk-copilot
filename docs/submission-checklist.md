# Submission checklist

Every requirement, rule, scoring point, "what we value" and "common mistake" in the assignment PDF
(*FDE Take-Home Assignment, cs.ai*, pages 1–5), with its status and where to find the proof.
Checked on 2027-01-01 at commit `a3e51ee` or later.

**Status:** ✅ done and checked · 🟡 done with a limit (explained) · ⬜ Shruti must do · ➖ optional, not done

## 1. The core (Problem 1, page 2)

| # | Requirement | Status | Proof |
|---|---|---|---|
| C1 | Read an applicant's documents (text or PDF) and pull out monthly income, existing EMIs, average balance, bounced payments | ✅ | PDFs read with pdfplumber ([`pdf_reader.py`](../backend/app/pdf_reader.py)), statement parsed in Python ([`statement_parser.py`](../backend/app/statement_parser.py)); the four facts in [`calculations.py`](../backend/app/calculations.py) (`monthly_income`, `find_existing_emis`, `average_daily_balance`, `group_bounces`). Facts scored 100/100 on dev and 42/50 on test ([evaluation](evaluation.md#5-final-test-datatest-run-once)). |
| C2 | Calculate EMI, FOIR and eligibility **in code**, not with the LLM | ✅ | `calculate_emi`, `calculate_foir` in [`calculations.py`](../backend/app/calculations.py) with `Decimal`; eligibility is `decide` in [`rules.py`](../backend/app/rules.py). The AI is never asked for a number it could calculate: see the three prompts in [`ai_extractor.py`](../backend/app/ai_extractor.py) and [`note_writer.py`](../backend/app/note_writer.py). |
| C3 | A short lending policy you write (5 or more rules); say which rule each finding comes from | ✅ | 8 rules in [`docs/policy.md`](policy.md). Every rule result, alert and note sentence cites its rule ID (R1–R8); the note checker refuses a note that skips a failed rule ([`check_note`](../backend/app/note_writer.py)). |
| C4 | Draft decision note (approve, reject or refer) with reasons, so a human makes the final call | ✅ | Note on the detail screen; officer must accept or override with a reason ([`OfficerDecisionForm`](../frontend/src/ApplicantDetail.jsx), [`decisions.js`](../frontend/src/decisions.js)). Screenshot: [`docs/images/d06-detail.png`](images/d06-detail.png). |
| C5 | Data: around 10 fake applicants, easy and tricky cases; never real documents | ✅ | 10 dev ([`data/dev`](../data/dev)) + 5 test ([`data/test`](../data/test)), all synthetic, made by [`scripts/make_data.py`](../scripts/make_data.py); cases listed in [`data/README.md`](../data/README.md) and [`data/EXPECTED.md`](../data/EXPECTED.md) (hidden EMI, tampering, missing month, bonus month, name mismatch, bounces…). |

## 2. "Ideas to go further" (page 2; extra credit only when the core is solid)

| Idea | Status | Proof |
|---|---|---|
| Spot inconsistent or tampered documents | ✅ | R7 running-balance check (D07), R5 slip vs bank salary and names (D09), R6 missing month (D08), R8 undeclared EMIs (D06). Alerts in [`alerts.py`](../backend/app/alerts.py). |
| Show where every number came from | ✅ | Click any figure: source lines and working ([`working.py`](../backend/app/working.py), `SourcePanel` in [`ApplicantDetail.jsx`](../frontend/src/ApplicantDetail.jsx)). |
| Read scanned images | ➖ | Not done; listed in [README, what does not work](../README.md#what-does-not-work-yet). |
| Compare a small open model with a large one | ➖ | Not done. |
| Support Hindi or Marathi documents | ➖ | Not done. |
| Own extras | ✅ | Largest loan that fits when FOIR is the only failure ([`suggestion.py`](../backend/app/suggestion.py)); upload your own file; live re-run. |

## 3. What to submit (page 4)

| # | Item | Status | Proof |
|---|---|---|---|
| S1 | Email one link to the GitHub repository before the deadline | ⬜ **Shruti must do** | Repo: https://github.com/jashruti2019/loan-desk-copilot (public). |
| S2 | Working code, runnable with one command (Docker or short script), or a live link | ✅ | Live: https://loan-desk-copilot.vercel.app/ (checked 2027-01-01, both screen sizes). One command: `docker compose up --build` ([README, run it](../README.md#run-it)); CI builds and starts the image on every push. Fresh clone on a new folder run by the README's non-Docker steps (see section 8). |
| S3 | Your data: fake documents and test examples | ✅ | [`data/`](../data): PDFs, application forms, expected answers, line-by-line truth. |
| S4 | README: problem in your words, how it works (diagram), key decisions and why, what doesn't work yet, what's next | ✅ | [`README.md`](../README.md): sections *The problem*, *How it works* (mermaid diagram), *Key decisions, and why*, *What does not work yet*, *What I would do next*. |
| S5 | How well it works: test examples right, and where it goes wrong | ✅ | [README, how well it works](../README.md#how-well-it-works); full detail in [`docs/evaluation.md`](evaluation.md) incl. T05 right for the wrong reason and every failure. |
| S6 | 3–5 minute demo video (Loom, unlisted YouTube or Drive), working app + one decision you're proud of | ⬜ **Shruti must do** | Script ready: [`docs/demo-script.md`](demo-script.md) (4 minutes). Then replace "_link to be added_" at the top of the README. |
| S7 | Short AI-use note: tools and what for | 🟡 draft done, ⬜ **Shruti must confirm** | [`AI_USE.md`](../AI_USE.md). It has `[SHRUTI TO CONFIRM: ...]` markers for things only Shruti knows; remove each after checking. |
| S8 | Commit as you go | 🟡 | 74+ small commits, each with a clear message, in working order (plan → data → core → evaluation → extras → test → packaging). Limit: all dates fall on 2026-12-31 and 2027-01-01 because the history was rewritten once (to change the commit author and remove attribution lines); this is disclosed in `AI_USE.md` and must be confirmed by Shruti. |
| S9 | Optional bonus: rough running cost and response time | ✅ | [README, response time and cost](../README.md#response-time-and-cost): per file and per 500 files a week, with the Groq price source. |

## 4. How we evaluate (page 5)

| Weight | What great looks like | Where the repo shows it |
|---|---|---|
| **It works, 30%** | We can run it; solves the core problem end to end | Live link and Docker (S2); end-to-end upload and live run work on the live site (section 8); 172 backend + 25 browser tests and CI. |
| **AI and engineering quality, 25%** | Sensible AI use, exact code where it matters, clean structure, handles errors | AI only reads and words; maths and rules in code; every AI answer checked ([README, key decisions](../README.md#key-decisions-and-why)). Errors handled: an unreadable PDF or unknown statement layout gives a warning and a REFER draft (never a guess); bad application JSON → 400 with the field names; no key → 503; quota used → 429; upload over 4 MB → refused in the browser and by the server (413). Policy limits in one place ([`config.py`](../backend/app/config.py)). |
| **Evaluation and honesty, 20%** | Real test examples, clear numbers, frank notes on what fails | Held-out test set run once on a frozen tag; first and final dev scores both shown; T05 failure explained; limits of a 5-file test stated ([evaluation](evaluation.md#how-much-this-test-shows-read-before-trusting-the-numbers)). |
| **Product and business thinking, 15%** | Built for the actual user; clear on cost, risk, what matters to the business | User and cost of errors in [`docs/problem.md`](problem.md); wrong approvals counted separately (0 on dev and test); unsure → REFER; officer always decides; cost per file and per week. |
| **Communication, 10%** | README and video a busy manager can follow in 10 minutes | README is short, with screenshot, diagram and a results table first; video ⬜ Shruti. |

## 5. What we value (page 4)

| Value | Status | Proof |
|---|---|---|
| A working core over many half-finished features | ✅ | The four core steps work on all 15 files; extras added only after the core scored 10/10 on dev. |
| Simple design: plain code for exact things, AI for reading and summarising | ✅ | C2; diagram in README. |
| Honesty: telling what doesn't work | ✅ | [README, what does not work yet](../README.md#what-does-not-work-yet); T05; AI_USE.md. |
| Thinking like the user: who uses it, what if the AI is wrong | ✅ | [`docs/problem.md`](problem.md); AI checks; template note fallback; UNKNOWN → REFER; "Final decision rests with the credit officer". |

## 6. Common mistakes to avoid (page 4)

| Mistake | Avoided? | Proof |
|---|---|---|
| Most of the week on the interface instead of the core | ✅ | Design pass was one round after Phase 5; the history shows core, data and evaluation first. |
| LLM doing calculations or making up facts | ✅ | C2; note checker refuses unknown numbers. |
| No test examples | ✅ | 5 held-out test files with answers decided before the run: test data committed 2026-12-31 02:11 (`3a3eb72`), test run after the tag `frozen-before-test` (`3f3a351`, 18:14). |
| Everything in one commit on the last day | 🟡 | See S8. |
| README that lists technologies but doesn't explain decisions | ✅ | README's key decisions table gives the reason for each choice. |

## 7. Rules (page 5)

| Rule | Status | Proof |
|---|---|---|
| Work alone; any AI tools, but be ready to explain every part | 🟡 | [`docs/interview-guide.md`](interview-guide.md) explains every file, 10 questions, 5 live changes. Being ready is ⬜ Shruti. |
| Don't copy another person's project | ✅ | Built in this repo from an empty start (first commit adds `.gitignore` and `.env.example`). |
| Only synthetic or public data | ✅ | All data generated by `scripts/make_data.py`; names and banks invented. |
| Keep API keys out of the repo; use `.env.example` | ✅ | [`.env.example`](../.env.example); `.env` in `.gitignore`; pre-commit hook blocks keys and `.env` ([`.githooks/pre-commit`](../.githooks/pre-commit)); no `.env` is tracked (checked with `git ls-files`). |
| Late submissions not accepted | ⬜ **Shruti** | Send the email before the deadline. |
| Build review: make a small change live | 🟡 | Practised changes with exact lines in the [interview guide](interview-guide.md#4-five-likely-live-changes-and-exactly-where-to-make-them). |

## 8. Final checks run for this submission

| Check | Result |
|---|---|
| Backend tests | 172 passed (with and without an API key). |
| Browser tests and build | 25 passed; build ok. |
| 10 dev decisions unchanged | Live `/api/samples`: D01 APPROVE, D02 REJECT, D03 REJECT, D04 APPROVE, D05 REJECT, D06 REJECT, D07 REFER, D08 REFER, D09 REFER, D10 REJECT. Offline replay of all 10 from saved AI replies gives results identical to the saved ones (decisions, rule statuses, titles, facts, notes). |
| Protected items | No change to AI prompts, calculations, policy rules, expected answers, saved results or recorded scores; the test set was not run again. |
| GitHub Actions | Every push on 2027-01-01 passed (tests, build, Docker image started and answering), up to `bae0a46`. |
| Live site | https://loan-desk-copilot.vercel.app/ serves the same build as the latest commit. Checked at 1366×768 and 390 px: no sideways scrolling; the officer's Accept and Override stay on screen while scrolling on a laptop; a "Go to officer decision" link on a phone; upload help text spaced from the file boxes. 12 of 12 click-through checks passed, including a real upload analysed by the AI. |
| Fresh clone | New folder on D:, new Python environment and empty npm cache, no `.env`: the README's non-Docker steps work as written; the 10 saved results open; a live run without a key returns the clear 503 message; 172 + 25 tests pass. Docker is not installed on this computer, so the Docker command is checked by GitHub Actions only. |
| Links | All relative links and section anchors in the docs resolve; external links answer 200. |

## 9. Only Shruti can do or confirm

1. Record the 3–5 minute video from [`docs/demo-script.md`](demo-script.md), upload it (unlisted), and put the link at the top of the README.
2. Fill the proud-decision line marked `[SHRUTI TO CONFIRM]` in the demo script.
3. Go through every `[SHRUTI TO CONFIRM: ...]` in [`AI_USE.md`](../AI_USE.md) and remove the markers.
4. Email the repository link before the deadline.
5. Read the interview guide and try one live change yourself.
