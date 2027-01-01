# Demo video script (4 minutes)

**Before recording**
- Open https://loan-desk-copilot.vercel.app/ in a fresh browser window at laptop size. A private window starts with no recorded decisions.
- In a second tab, open the README on GitHub and scroll to **How well it works**.
- The times in brackets are a guide. Speak slowly. **Bold** text is what you click.

---

### 0:00 – 0:25 · The problem

> "This is Loan Desk Copilot. It is for a credit officer at an NBFC who checks personal-loan files. Today they read a six-month bank statement by hand, work out income and EMIs on a calculator and write a note: about forty minutes a file, and tired people miss things.
> The copilot reads the documents, checks them against an eight-rule lending policy and drafts a decision. The officer always makes the final call."

### 0:25 – 0:50 · The list

Show the applicant list.

> "Here are ten synthetic applicants. Each row shows the draft decision and the main reason in a few words. For example, Arjun: hidden EMI of nine and a half thousand, FOIR 53.83%.
> These are saved results from the exact version I froze before the final test, so opening them costs no AI quota."

Click **Reject** in the filters, then **All**.

### 0:50 – 1:40 · D01: an approval you can check

Click the row **Meera Joshi**.

> "Meera is drafted APPROVE. The four cards are the numbers the decision rests on."

Click the **Monthly income** card.

> "Every number opens its source. Income is the median of the six salary credits in the bank statement, and here are the exact statement lines, with the page each one is on. The salary slip is only a cross-check."

Click **Close**. Point at the FOIR bar.

> "FOIR, all EMIs including the new one as a share of income, is 23.54%, well inside the 50% limit. It is calculated in code, not by the AI."

Point at **Please check**.

> "It also flags a recurring debit it did not count as a loan, a mutual fund SIP, so the officer can confirm it."

Click **Accept draft (APPROVE)**.

> "The officer accepts, and the decision is recorded with the time."

### 1:40 – 2:30 · D06: a hidden loan

Click **← All applicants**, then **Arjun Mehta**.

> "Arjun is drafted REJECT. The red alert says why: a loan of ₹9,500 a month from QuickRupee is in his statement but not on his application.
> The FOIR bar shows both views: 30.08% without that loan, which would pass, and 53.83% with it, which is over the limit. So this hidden loan is what decides the file."

Click the underlined **53.83%** in the draft note.

> "The note is worded by the AI, but code checks every number and rule in it. If the AI wrote anything the facts don't support, the app would use a fixed template instead. Here is the working: five thousand plus nine and a half thousand plus the new EMI, divided by income."

Click **Close**.

### 2:30 – 3:05 · D07: tampering, and an override

Click **← All applicants**, then **Priya Deshmukh**.

> "Priya's numbers look healthy, but the copilot re-adds every running balance. On 1 September the balance jumps by ₹35,000 that no transaction explains, and on 1 October it drops back. That looks like an edited statement, so the draft is REFER: the copilot never approves a file it cannot trust."

Click **Override**. Choose **REJECT**. Type: `Bank confirmed the statement was edited.` Click **Save override**.

> "The officer can override, but only with a reason. Here the bank confirmed the edit, so the officer rejects it."

### 3:05 – 3:40 · Honest results

Switch to the README tab, at **How well it works**.

> "I tested it against answers I decided before running it. On the ten development files it got all ten decisions right, with zero wrong approvals. Then I froze the code and ran five held-out test files once: five out of five decisions, zero wrong approvals.
> But one is right for the wrong reason. T05 uses a bank layout the app had never seen. It could not read a single line, so it referred the file, which is the safe result, but it never found the hidden loan the test was about. That is the main thing that doesn't work yet: new bank formats."

### 3:40 – 4:00 · One decision I am proud of

[SHRUTI TO CONFIRM: Choose the decision you want to talk about. Suggested:]

> "The decision I'm proudest of is that the AI never decides. It reads documents and words the note, and code does the maths, checks the eight rules and makes the decision. When anything is unclear, the answer is REFER. T05 shows why this matters: even when reading failed completely, the app didn't guess and didn't approve."

> "Thanks for watching. The live link and the full evaluation are in the README."

---

**If you have time, or in the interview:** open D03 to show the suggestion. FOIR is its only failed rule, so the app shows the largest loan that fits, ₹91,000, labelled as a suggestion, not an approval. Use **Run live** once, to show a real AI run (a few seconds); each run uses some of the free daily AI quota.
