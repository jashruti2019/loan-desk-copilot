<p align="center"><img src="docs/images/logo-full.png" alt="Loan Desk Copilot logo" width="260"></p>

# Loan Desk Copilot

**Live demo:** https://loan-desk-copilot.vercel.app/ (synthetic documents only)
**Demo video (4 min):** https://drive.google.com/file/d/19ys9zmWca99UUsrgyJiMpYWgvlid1Sr7/view?usp=drive_link

An AI copilot for a credit officer at an Indian NBFC. It reads a personal-loan applicant's documents, checks them against a written lending policy and **drafts** a decision note: APPROVE, REJECT or REFER. The officer makes the final decision.

![One applicant's file: draft decision, hidden-EMI alert, key numbers, FOIR against the 50% limit, and the officer's decision panel](docs/images/d06-detail.png)

## The problem

A credit officer gets an application form, a salary slip and a 6-month bank statement for each loan. Today they read every statement line by hand, work out income and existing EMIs on a calculator, check the policy and type a note: about 40 minutes a file. Tired officers miss things: a NACH debit for a loan the applicant did not declare, a bonus counted as salary, a bounced payment, a balance someone edited.

Mistakes do not cost the same. **A wrong APPROVE costs the loan amount**; an unnecessary REFER costs a few minutes of the officer's time. So the copilot is built to refer whenever it is unsure, and to show where every number came from. More in [docs/problem.md](docs/problem.md).

## What it does

1. Reads the three documents (digital PDFs and a JSON form).
2. Pulls out the facts: income, existing EMIs, average balance, bounces, months covered.
3. Calculates EMI, FOIR and averages **in code**, with exact decimal money.
4. Checks 8 policy rules, R1-R8 ([docs/policy.md](docs/policy.md)), and names the rule behind every finding.
5. Drafts a short note. Every figure can be clicked to see its working and the document, page and exact line it was read from.
6. Flags tampering (balances that do not add up), hidden EMIs, and a slip or identity that does not match the statement.
7. The officer accepts the draft or overrides it with a written reason.

## How it works

```mermaid
flowchart LR
    A[Application form<br/>JSON] --> C
    S[Salary slip<br/>PDF] --> R[Read PDF text<br/>pdfplumber]
    B[Bank statement<br/>PDF] --> R
    R --> P[Parse statement lines<br/>Python, no AI]
    R --> X[AI reads slip net pay<br/>code checks it is printed]
    P --> L[AI labels lines<br/>salary / EMI / bounce / other<br/>code rejects impossible labels]
    X --> C[Calculations in code<br/>income, EMIs, FOIR,<br/>average balance, bounces,<br/>balance re-add]
    L --> C
    C --> K[Rules R1-R8 in code<br/>decision in code]
    K --> N[AI words the note<br/>code checks every number<br/>and rule, else template]
    N --> O[Officer: accept<br/>or override with reason]
```

The AI (Groq, `openai/gpt-oss-120b`) is used for **reading** and **wording** only, in three calls per file. It never calculates and never decides.

## Key decisions, and why

| Decision | Why |
|---|---|
| **Code decides; the AI only reads and words.** | The brief's most common mistake is letting the language model do maths or make up facts. EMI, FOIR, averages, the 8 rules and the decision are plain Python with `Decimal` money, so the same file always gives the same answer and every step has a unit test. |
| **Statement lines are parsed by Python, not the AI.** | The AI only labels lines it is given (by id). It cannot invent a transaction, and code rejects impossible labels (a debit called salary, a credit called an EMI). |
| **REFER when unsure.** | A missing or unreadable fact becomes UNKNOWN, and UNKNOWN leads to REFER. Tampering and mismatch rules (R5-R7) always refer. An unnecessary REFER is the cheapest error; a wrong APPROVE the most expensive. |
| **Income = median of the monthly salary credits in the bank statement.** | The statement shows what was actually paid. A median ignores one-off bonus or arrears months, and a missing salary month counts as 0, which pulls income down (cautious). The salary slip is only a cross-check (R5: within 5%). |
| **Notes are checked by code.** | Every number, rule ID, rule status and decision word in the AI's note must match the facts. If not, a fixed template is used instead, so the note can never state something the facts do not. |
| **No vector search or RAG.** | The policy is 8 short rules and each file is 3 documents. The copilot must look at *every* statement line (one missed NACH line changes FOIR), so retrieving "similar" chunks would add a way to miss facts and buys nothing. |
| **The test set was frozen and run once.** | 5 test applicants were kept out of all development. Their answers were written from the policy before the app existed, and the app ran on them once, on the git tag `frozen-before-test`, with nothing fixed afterwards. |
| **The demo opens saved results.** | The free AI tier allows about 100 requests a day. Opening a sample shows the frozen version's real result, with its date, and costs nothing; "Run live" and uploads call the AI. |

## How well it works

Measured by [`backend/evaluate.py`](backend/evaluate.py) against hand-written expected answers. Full details and every run: [docs/evaluation.md](docs/evaluation.md).

| | Decisions | Wrong approvals | Facts | Rules | Statement line labels |
|---|---|---|---|---|---|
| First real-AI run, dev set (10 applicants) | 8/10 | 0 | 94/100 | 71/80 | 98.4% |
| Final dev run, fresh AI calls, frozen version | 10/10 | 0 | 100/100 | 80/80 | 100% |
| **Test set, 5 applicants, run once** | **5/5** | **0** | 42/50 | 32/40 | 100% of lines read |

**Where it went wrong:**
- **First dev run, 2 wrong decisions (D02, D05), both REFER instead of REJECT.** On one bank layout the AI did not recognise salary written as `SAL FOR JUN 2026`, or an EMI written `ACH D- SWIFTCASH`. Income became unknown, so the files were referred: the safe direction. Fixed by naming these narration styles in the labelling prompt.
- **Test T05 is right for the wrong reason.** T05's bank statement uses a layout never seen in development. The app read **none** of its 157 transaction lines, so every statement rule became UNKNOWN and the file was referred. The expected REFER was for a hidden EMI, which the app never found. The officer gets the right recommendation but no help with the statement. This is the one real weakness the test found, and it was not fixed after the test.

**Limits of these numbers:** 5 test files is a very small test (one more mistake would mean 80%). The dev scores were reached after tuning on the dev set. Test files T01-T04 use the same bank layouts as the dev set. The T05 layout was designed by Claude (with a checker that confirmed it extracts correctly), so it is a **held-out** format, not a truly unseen one.

## Response time and cost

- **Time:** 5.3 s per file on average (max 6.3 s) in the final fresh dev run; 4.8 s on the test set. Most of it is the 3 AI calls per file: replaying saved AI replies, the same files take about 1.7 s ([run](docs/eval-runs/dev-20261231-180206.md)).
- **Tokens:** about 2,660 per file.
- **AI cost:** Groq lists `openai/gpt-oss-120b` at $0.33 per million input tokens and $0.71 per million output tokens (console.groq.com, checked 31 Dec 2026). The runs record total tokens, not the split, so the cost per file is between $0.0009 (all input) and $0.0019 (all output). In rupees, at about ₹85 to the dollar:

| | AI cost |
|---|---|
| Per file | about ₹0.08 to ₹0.16 |
| 500 files a week | about ₹40 to ₹80 a week ($0.45 to $0.95) |

- **Caveats:** the free Groq tier allows about 100 requests a day, which is about 33 files, so 500 files a week needs Groq's paid plan. The free Vercel hosting plan is for non-commercial use, so a real deployment would also need paid hosting, which is not priced here. I have not measured how much officer time this saves: it has not been tested with real officers.

## Run it

**Live:** https://loan-desk-copilot.vercel.app/ : no setup needed.

**One command (Docker):**

```bash
git clone https://github.com/jashruti2019/loan-desk-copilot.git
cd loan-desk-copilot
docker compose up --build
```

Then open http://localhost:8000. It works without an AI key: the 10 sample files open with their saved results. For live runs and uploads, copy `.env.example` to `.env` and add a free Groq key from https://console.groq.com/keys before starting.

**Without Docker** (Python 3.12 and Node.js 24):

```bash
git clone https://github.com/jashruti2019/loan-desk-copilot.git
cd loan-desk-copilot
cd frontend
npm ci
npm run build
cd ../backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --port 8000
```

Then open http://localhost:8000.

**Tests:** `python -m pytest -q` in `backend/` (172 tests) and `npm test` in `frontend/` (25 tests). GitHub Actions runs both on every push, then builds the Docker image, starts it and checks that it responds, all without an AI key.

**Evaluation:** `python evaluate.py` in `backend/` scores the dev set (needs a key, or reuses saved AI replies). The test set is locked behind `--final-test` and has been run once.

## What does not work yet

- **New bank layouts are not read.** The parser knows the 3 layouts in the dev set. An unknown layout gives a clear "needs manual review" REFER (T05), not help.
- **No scanned PDFs (OCR)**, no Hindi or Marathi documents, no self-employed applicants. Credit bureau and KYC checks are out of scope.
- **Officer decisions live only in the visitor's browser.** There is no login, shared audit log or database.
- **The free AI tier** limits live runs to about 33 files a day.
- **Not every figure is clickable.** The main facts are; per-lender amounts and the balances inside alerts are plain text (their statement lines are one click away).
- **Not tested with officers**, so any time saving is unmeasured.
- **Untested on real files:** the paths for an EMI that changes midway, and a declared old amount, are covered by unit tests only.

## What I would do next

1. **Read any bank layout:** let the AI map an unknown statement's columns, then keep the code checks (every running balance re-added, totals matched) so a wrong reading is caught, not trusted.
2. **Pilot with 2-3 credit officers:** measure review time, how often they override, and why.
3. **A shared audit log with login**, so every draft, override and reason is stored on the server.
4. **OCR for scanned statements**, with extra checks because scanned numbers are less reliable.
5. **A larger, more varied test set**, ideally with formats I did not design.

## Repository

| Path | What is in it |
|---|---|
| [`backend/app/`](backend/app/) | The pipeline: PDF reading, statement parsing, AI calls, calculations, rules, note checks, API |
| [`backend/tests/`](backend/tests/) | 172 unit and API tests (no network, no key) |
| [`frontend/src/`](frontend/src/) | The two screens (React + Vite, plain CSS) |
| [`data/`](data/) | 10 dev and 5 test applicants, all synthetic, with expected answers ([data/README.md](data/README.md)) |
| [`docs/`](docs/) | [Problem](docs/problem.md), [policy](docs/policy.md), [evaluation](docs/evaluation.md), [demo script](docs/demo-script.md) |
| [`scripts/`](scripts/) | Data generator and independent checker; saved-results script |
| [`AI_USE.md`](AI_USE.md) | How AI tools were used to build this |

All documents are synthetic. No real customer, bank or personal data is used. API keys stay in `.env`, which git ignores; a pre-commit hook in `.githooks/` blocks keys (enable with `git config core.hooksPath .githooks`).
