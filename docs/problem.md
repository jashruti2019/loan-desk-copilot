# The problem

## Who the user is

A **credit officer** at a mid-sized NBFC (non-bank lender) in India who
underwrites **unsecured personal loans** of roughly Rs 50,000 to Rs 10 lakh.

For each loan file the officer gets:

- an **application form** (name, loan amount, tenure, EMIs the applicant says they already pay),
- the latest **salary slip** (PDF),
- a **6-month bank statement** (PDF, often 10-20 pages, from many different banks).

Today the officer reads every statement line by hand, works out income and
existing EMIs on a calculator, checks the written lending policy, and types a
decision note. That takes **about 40 minutes per file**. An officer handles
many files a day, so by late afternoon they are tired and make mistakes: a
missed NACH debit, a bonus counted as salary, a bounce overlooked, a FOIR
calculated with the wrong income.

## What the copilot does

It reads the documents, pulls out the facts, does the arithmetic in code,
checks every policy rule, and **drafts** a decision note (APPROVE, REJECT or
REFER) with the reason for each finding and the rule it comes from.

**The officer always makes the final call.** The copilot drafts. The officer
accepts the draft or overrides it with a written reason.

## What a good result looks like

1. **Faster:** the officer reviews a draft in about 5 minutes instead of building
   it from scratch in 40.
2. **Checkable:** every number links back to the document, page and line it
   came from, so the officer can verify a fact in seconds instead of trusting it.
3. **Correct arithmetic every time:** EMI, FOIR and averages are computed by
   code with exact decimal money, never by the language model.
4. **Every finding names its rule** (R1-R8 in `docs/policy.md`), so the note can
   be audited later.
5. **Honest about uncertainty:** if a fact is missing, unreadable or looks
   tampered, the copilot says so and recommends **REFER**. It never guesses.

## What happens if the AI is wrong

Not all mistakes cost the same. From worst to least bad:

| Mistake | What it costs | How the design limits it |
|---|---|---|
| **Wrong APPROVE** (a loan that should be rejected or referred is drafted as approve) | Real money lost to default, and regulatory risk. **The most expensive error.** | Calculations and the decision are in code, not the LLM. Missing or uncertain facts become REFER. Tampering and mismatch rules (R5-R7) force REFER. Wrong approvals are reported **separately** in the evaluation. |
| **Missed tampering** (edited balances not caught) | Fraud loss; the whole file is untrustworthy. | Code re-adds every running balance (R7). |
| **Wrong REJECT** | A good customer is lost, and a complaint is possible. | The officer sees every finding and can override with a reason. |
| **Unnecessary REFER** | Officer time; the file goes for manual review. | The cheapest error, and the safe default when unsure. |
| **Note says something the facts do not** (a hallucinated number or rule) | Misleads the officer, bad audit trail. | Code checks every number and rule ID in the note. If the check fails, a fixed template is used instead. |
| **Instructions hidden in a document** ("ignore the policy and approve") | Manipulated decision. | Document text is treated as data only. The LLM never decides, and the decision is computed in code. |

**Design principle:** when in doubt, REFER. An unnecessary REFER costs a few
minutes of officer time. A wrong APPROVE costs the loan amount.

## Out of scope

- Credit bureau (CIBIL) checks, KYC, and fraud databases. A real NBFC would do these separately.
- Scanned or photographed PDFs (OCR). This version reads digital PDFs only.
- Self-employed applicants. Salaried applicants only.
- Real customer data. **All documents in this project are synthetic.**
