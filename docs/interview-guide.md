# Interview guide

A plain-words map of the code, the questions I expect, and where to make the changes an interviewer
is likely to ask for during a live session. Line numbers are correct for commit `0c79f60`; if code
moves, search for the name shown next to the line.

## 1. The whole thing in one minute

An officer opens a loan file: an application form (JSON), a salary slip (PDF) and 6 months of bank
statement (PDF). The app:

1. reads the PDFs with **pdfplumber** (plain Python);
2. turns the statement into transactions with a **Python parser** (no AI);
3. asks the **AI** (Groq, `openai/gpt-oss-120b`) for only two reading jobs: the net pay on the slip,
   and a label for each statement line (salary, EMI, bounce, other). **Code checks every answer**;
4. does **all the maths in Python** with `Decimal` (income, EMIs, new EMI, FOIR, balance);
5. applies **8 policy rules** in code and picks APPROVE / REJECT / REFER in code;
6. asks the AI to **word** the note from verified facts only; code checks the note and uses a
   template if the note adds a number, skips a failed rule or names another decision;
7. shows the draft; the **officer** accepts or overrides it (with a reason).

The AI never calculates and never decides. If something cannot be known, it is UNKNOWN, and UNKNOWN
leads to REFER.

## 2. Every important file, in simple words

### Backend (`backend/app/`, Python, FastAPI)

| File | What it does |
|---|---|
| `config.py` | **All the numbers the policy uses**, in one place: interest rate (L17), minimum income (L20), FOIR limit (L21), bounce limit (L22), balance rule (L23), slip vs bank tolerance (L24), months needed (L25), EMI match tolerance (L26), Groq model (L33), prompt versions (L40), upload size limit (L52). Rule titles and the screen read their limits from here. |
| `main.py` | The web server. Endpoints: `/api/health` (L62), `/api/samples` list (L97), `/api/saved/{id}` saved result (L124), `/api/sample-file/...` download a sample file (L136), `/api/analyze/sample/{id}` live run (L144), `/api/analyze` upload (L157). `run_analysis` (L87) turns errors into clear messages: no key → 503, out of quota → 429, unreadable file → 422. |
| `pipeline.py` | **The order of work** for one file. `analyse` (L42) runs: statement (Python), slip (AI + check), labels (AI + check), calculations, rules and decision (L133), facts with sources, note (L186–L191). |
| `pdf_reader.py` | Opens a PDF and returns its lines and tables. Bad file → a message an officer can read. |
| `statement_parser.py` | Turns statement pages into transactions, Python only. Tries ruled tables first, then text lines. Reads account number, holder and period. If it cannot find the columns, the statement is "not read" and its rules become UNKNOWN (this is what happened with test file T05). |
| `ai_extractor.py` | The two AI reading jobs. `read_salary_slip` (L58, prompt at L61): name, employer, month, net pay; then `find_net_pay_line` (L101) **checks that the amount is really printed on the slip**. `label_transactions` (L176, prompt `LABEL_SYSTEM` L149): one label per line; code checks every line got exactly one valid label. |
| `llm_client.py` | The only file that talks to Groq. `chat_json` (L33) asks for JSON that must follow a schema, retries on rate limits, raises `QuotaExceeded` when the free quota is used up, and keeps a cache of replies (`backend/.ai_cache`, not committed) keyed by the exact prompt, so re-running a file costs nothing. |
| `calculations.py` | **All the maths**, small pure functions: `calculate_emi` (L19, reducing balance, rounded to the rupee), `calculate_foir` (L29), `monthly_income` (L62, median salary credit), `average_daily_balance` (L79), `group_bounces` (L108, a return + its penalty = one bounce), `find_existing_emis` (L138), `compare_with_declared` (L248), `balance_break_details` (L283, tampering check). |
| `rules.py` | The 8 policy rules. `rule_titles` (L41) builds titles from `config.py`. `check_rules` (L55) gives each rule PASS / FAIL / UNKNOWN with a detail sentence. `decide` (L135): R5/R6/R7 not PASS → REFER (numbers can't be trusted); else R1/R2/R3 FAIL → REJECT; anything else not PASS → REFER; else APPROVE. |
| `note_writer.py` | The note. Prompt `NOTE_SYSTEM` (L46). `check_note` (L97) refuses a note with a number not in the facts, a wrong rule ID, a failed rule not mentioned, a missing decision or words of another decision. `template_note` (L119) is the fallback. `write_note` (L135). |
| `identity.py` | R5 identity: do form, slip and statement name the same person (names compared word by word)? |
| `alerts.py` | The red boxes: tampering (each break with expected and printed balance) and hidden EMI (lender, amount, FOIR with and without it). |
| `suggestion.py` | "Largest loan that fits", only when FOIR is the **only** failed rule: works out the biggest loan at the same tenure and rate that keeps FOIR at the limit, rounded down to ₹1,000. |
| `working.py` | The working shown when a figure is clicked, e.g. `(5,000 + 9,500 + 7,031) / 40,000 = 53.83%`. |
| `narration.py` | Cleans bank narrations so the same payment looks the same each month (used for grouping). |
| `formatting.py` | Indian number format: `Rs 1,33,097.51`. |
| `models.py` | The data shapes (Pydantic). Money is always `Decimal`; every fact keeps its source (document, page, line). |

Other backend files: `evaluate.py` scores the app against expected answers (`--set dev`, `--fresh`
ignores the cache; the test set needs `--final-test` and was run once). `copy_samples.py` copies the
dev sample files into `backend/samples` during the Vercel build. `saved_results/` holds the real
results of the frozen version for the 10 dev files, so the public demo opens them without using AI.
`tests/` has 172 tests.

### Frontend (`frontend/src/`, React + Vite, plain CSS)

| File | What it does |
|---|---|
| `App.jsx` | The two screens and the address (`#D06`). Loads the list from `/api/samples`, opens saved results, runs live and uploads (`request`, L42). |
| `ApplicantList.jsx` | Screen 1: counts, filters (L5), one row per applicant with the main reason, and the upload card. |
| `ApplicantDetail.jsx` | Screen 2: header and decision badge, alerts, the four figure cards (L66–L71), the FOIR bar (`FoirBar`, L167), note, rules, all facts, the source side panel (`SourcePanel`, L232) and the officer decision box (`OfficerDecisionForm`, L285, sticky at the side on a laptop). |
| `format.js` | Turns backend text into screen text: `rupee` (L7), readable dates (L16), `limits` (L35, reads the policy limits from rule titles), `mainReason` (L53, the short reason in the list), `interestRate` (L90), `foirSplit` (L103). |
| `numbers.js` | Finds the figures inside a sentence so each one can be clicked to show its source. |
| `decisions.js` | Officer decisions, saved in this browser (localStorage). `MIN_REASON` (L4) = 10 characters for an override reason. A decision made on an older draft is shown as outdated. |
| `upload.js` | Checks the three files before sending; 4 MB total (L3) because Vercel refuses bigger requests. |
| `styles.css` | All the look: colours at the top (`--accent`, approve/reject/refer colours), layout breakpoints at 1000px and 700px. |

`frontend/tests/` has 25 tests (run with `npm test`).

### Everything else

| Path | What it is |
|---|---|
| `docs/policy.md` | The made-up lending policy: rules R1–R8 and how each number is defined. |
| `docs/problem.md` | The problem, the user and what "done" means. |
| `docs/evaluation.md` | How it was measured, every run, the test result and the T05 failure. `docs/eval-runs/` has each run's raw output. |
| `data/dev`, `data/test` | Synthetic loan files (10 dev, 5 test) with expected answers (`EXPECTED.md`, `expected.json`). |
| `scripts/make_data.py` | Generates the synthetic files. `check_expected.py` checks the expected answers a second way. `save_results.py` saved the demo results. |
| `Dockerfile`, `docker-compose.yml` | One image: builds the screens, then FastAPI serves screens + API on port 8000. |
| `vercel.json` | Live site: frontend and backend as two Vercel services; `/api/*` goes to the backend. |
| `.github/workflows/ci.yml` | On every push: backend tests, browser tests, build, then the Docker image is started and asked for answers. No API key used. |
| `.githooks/pre-commit` | Stops a commit that contains a Groq key or a `.env` file. |

## 3. Ten likely questions, with answers

**1. Why not let the AI read everything and decide?**
Because a loan decision must be exact and explainable. An LLM can misread a number or do arithmetic
wrong, and I can't show an auditor why it decided. So the AI only does what rules can't do well:
reading a slip whose layout changes, and labelling narrations like `NACH DR QUICKRUPEE`. Everything
after that is code I can test.

**2. How do you stop the AI from making things up?**
Every AI answer is checked by code. The slip's net pay must appear on the slip itself, or it is not
used. Each statement line must get exactly one valid label. The note may only use numbers from the
verified facts, must mention every failed rule and must state the decision code made; if not, a
template note is used. Replies must follow a JSON schema.

**3. What happens when something can't be read?**
The fact stays "unknown", the rule that needs it is UNKNOWN, and UNKNOWN leads to REFER, so a person
looks at it. Nothing is guessed. T05 is the real example: its statement layout was new, no lines were
read, and the file was referred.

**4. How did you measure it, and how do you know you didn't tune to the test?**
15 synthetic files with expected answers: 10 for development, 5 held out. I scored decisions, facts,
rules and labels. The first real-AI dev run was 8/10 decisions; after fixes, 10/10. Then I froze the
code (tag `frozen-before-test`) and ran the test set once: 5/5 decisions, 0 wrong approvals, facts
42/50, rules 32/40. The dev score is after tuning, so the test score is the honest one.

**5. What is the biggest weakness?**
The statement parser only knows the layouts it was built on. T05 got the right decision (REFER) for
the wrong reason: it should have been referred for a hidden EMI, but it was referred because nothing
could be read. Also, 5 test files is a very small test, and all data is synthetic.

**6. Why is the worst mistake a wrong approval?**
A wrong approval gives money to someone who may not repay; a wrong REFER only costs an officer a few
minutes. So the app prefers REFER when unsure, and "wrong approvals" is reported separately: 0 on dev
and 0 on test.

**7. Why does a hidden EMI matter so much (D06)?**
The applicant declared one EMI, but the statement shows another ₹9,500 a month to a lender. With it,
FOIR is 53.83%, over the 50% limit; without it, 30.08%. If you trust the form, you approve someone
who can't afford the loan.

**8. How much does it cost and how fast is it?**
About 2,500 tokens per file. At Groq's price ($0.33 per million input, $0.71 per million output
tokens) that is roughly $0.001–0.002 per file, under $1 a week for 500 files. A fresh run took about
5 seconds per file; a cached replay about 1.7 seconds. The free tier allows about 100 requests a day,
so real volume would need a paid key. (Details in the README.)

**9. Where are officer decisions stored, and why?**
In the officer's own browser (localStorage). The live site is public, so visitors must not see each
other's decisions, and Vercel keeps no files. In a real bank this would be a database with logins and
an audit trail.

**10. What would you do next?**
Handle unknown statement layouts better (for example, detect the columns from the numbers, or let the
AI find the columns and have code check the running balance); more and messier test data; a real
database and logins; scanned PDFs (OCR).

## 4. Five likely live changes, and exactly where to make them

After any change: `cd backend && python -m pytest -q` and `cd frontend && npm test`. Saved results
on the list come from the frozen version and will **not** change; use **Run live** (needs a key) to
see a change on a sample.

### Change 1: "Make the FOIR limit 45%"

- Edit **one line**: `backend/app/config.py` L21, `MAX_FOIR = Decimal("0.50")` → `Decimal("0.45")`
  (and its comment).
- That's all. The rule check (`rules.py` L74), the rule title, the largest-loan suggestion
  (`suggestion.py`), the FOIR bar and the list reason all read it.
- 3 tests will fail on purpose, because they pin today's 50%: `tests/test_rules.py` L45
  (`test_r2_foir_exactly_50_percent_passes`), L152 (`test_rule_titles_are_unchanged...`) and
  `tests/test_suggestion.py` L23. I checked this. Update them to the new limit.
- Use whole percentages: the R2 detail sentence prints the limit with no decimals (`rules.py` L76).
- The same one-place change works for minimum income (L20), bounces (L22), slip tolerance (L24),
  months (L25) and the interest rate (L17).

### Change 2: "Add a rule: loan amount at most ₹10,00,000"

1. `config.py`: add `MAX_LOAN_AMOUNT = Decimal("1000000")` under the other limits (after L26).
2. `rules.py`: add `loan_amount: Decimal` to `RuleInputs` (L16), a title
   in `rule_titles` (L41), e.g. `"R9": f"Loan at most Rs {indian_digits(config.MAX_LOAN_AMOUNT)...}"`,
   and a check at the end of `check_rules` before `return results` (L132):
   `add("R9", title["R9"], "PASS" if f.loan_amount <= config.MAX_LOAN_AMOUNT else "FAIL", "REJECT", ...)`.
3. `decide` (L135): add `"R9"` to the REJECT list: `("R1", "R2", "R3", "R9")`.
4. `pipeline.py` L124, where `RuleInputs(...)` is built: pass `loan_amount=application.loan_amount`.
   `suggestion.py` copies the inputs with `replace`, so it needs no change.
5. Tests: add one PASS and one FAIL test in `tests/test_rules.py`. The screen shows the new rule with
   no change.

### Change 3: "Override reason must be at least 20 characters"

- `frontend/src/decisions.js` L4: `export const MIN_REASON = 10;` → `20`. The form label reads it
  (`ApplicantDetail.jsx` L331). I tried it: all 25 browser tests still pass; the test name in
  `frontend/tests/decisions.test.js` L18 says "10+ characters", so rename it. Run `npm test`.

### Change 4: "Change the colour of REJECT / the main colour"

- `frontend/src/styles.css`, the `:root` block at the top: `--accent` is the main teal; `--approve`,
  `--reject` and `--refer` (with `-soft` backgrounds) are just below it. Change the value, save; Vite reloads the page.

### Change 5: "Use a different Groq model"

- No code change: set `GROQ_MODEL=...` in `.env` (read by `config.py` L33) and restart the server.
- Saved AI replies are keyed by the exact request, which includes the model, so the next run really
  calls the new model. Run `python evaluate.py --set dev --fresh` to compare it (10 files, about 30
  AI calls; mind the free daily limit). Never run the test set again.

**If asked to change a prompt**: prompts are `ai_extractor.py` L61 (slip), L149 (labels) and
`note_writer.py` L46 (note). Bump the matching version in `config.py` L40 so old cached replies are
not reused, then rerun the dev evaluation.

## 5. Numbers to remember

- Dev: first real-AI run 8/10 decisions, final 10/10; facts 94 → 100 of 100; rules 71 → 80 of 80.
- Test (once): 5/5 decisions, 0 wrong approvals, facts 42/50, rules 32/40, T05 right for the wrong reason.
- About 2,500 tokens and about 5 s per file fresh; roughly $0.001–0.002 per file.
- 172 backend tests, 25 browser tests, CI on every push.
