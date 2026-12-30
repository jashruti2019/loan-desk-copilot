# Personal Loan Credit Policy (SYNTHETIC, for this project only)

This is the written policy the copilot checks. Every finding in a decision
note must name one of the rule IDs below. All limits and the interest rate
live in **one config file** in the code, so a policy change is a one-line edit.

## 1. Loan terms

| Item | Value |
|---|---|
| Interest rate | **16% a year**, reducing balance, charged monthly (16 / 12 = 1.3333% a month) |
| New EMI formula | `EMI = P x r x (1+r)^n / ((1+r)^n - 1)`, where P = loan amount, r = monthly rate, n = tenure in months |
| EMI rounding | Rounded to the **nearest whole rupee** (0.50 rounds up) |
| Money | All money is handled as exact decimals, never floating point |

## 2. Definitions

**Application form.** This gives the applicant's name, the loan amount, the tenure
in months, the application date, and the EMIs the applicant declares they already pay.

**Statement period.** The bank statement must cover the **6 full calendar
months before the application month**. Example: application dated
December 2026 → June to November 2026.

**Net monthly income.** This is the applicant's typical net monthly salary as seen in the
bank statement:
1. Take the credits that are salary from the employer.
2. Exclude bonuses, incentives, arrears, reimbursements, refunds, transfers from
   people, and any other one-off credit.
3. Add up the salary credits in each calendar month.
4. Income = the **median** of those monthly totals.

The median is used so that one unusual month cannot move the income.
If no salary credits are found, income is **unknown**.

**Salary slip net pay.** This is the regular monthly net pay on the latest salary slip,
excluding one-off items such as bonus.

**Existing EMIs.** These are all loan EMIs found in the bank statement, **declared or not**,
each counted at its usual monthly amount. Any declared EMI that is not visible in
the statement (for example, paid from another account) is added as well, so
nothing declared is dropped. Investments (SIP), insurance premiums, rent and
utility bills are **not** EMIs.

**FOIR** (Fixed Obligation to Income Ratio) = (existing EMIs + new EMI) / net monthly income.
It is compared exactly. It is never rounded before the comparison.

**Average balance.** This is the average of the **daily closing balances** over every calendar day of
the statement period. A day with no transaction keeps the previous day's
closing balance. Days before the first transaction use the opening balance.

**Identity check (part of R5).** The documents must belong to the applicant:
- the applicant's name on the application form, the salary slip and the bank
  statement must match, ignoring upper/lower case and extra spaces. A name
  matches if every word of the shorter name appears in the longer one (so
  "Meera S Joshi" matches "Meera Joshi"; "Meera Joshi" does not match "Rahul Verma");
- the last 4 digits of the bank account printed on the salary slip must equal
  the last 4 digits of the bank statement account number.

If any of these clearly do not match, or cannot be read, R5 is **UNKNOWN**
with the reason, which leads to REFER. The copilot never assumes the
documents belong together.

**Bounce.** This is an EMI, NACH, ACH, ECS or cheque payment that was returned or dishonoured
(for example, for insufficient funds). A return line and its related
penalty or return charge lines **count as one bounce**.

## 3. Rules

| ID | Rule | If it fails |
|---|---|---|
| **R1** | Net monthly income is **at least Rs 25,000** | REJECT |
| **R2** | FOIR is **at most 50%** (exactly 50% passes) | REJECT |
| **R3** | **At most 2 bounces** in the 6-month statement period | REJECT |
| **R4** | Average balance is **at least 1 x the new EMI** | REFER |
| **R5** | Salary slip net pay matches the bank salary credit (net monthly income) **within 5%**: `abs(slip - bank) / slip <= 5%`, **and** the documents belong to the same person (identity check below) | REFER |
| **R6** | The statement covers **6 full months** (the statement period above) with no missing month | REFER |
| **R7** | Running balances add up: for every line, `previous balance - withdrawal + deposit = balance` (to the paisa), starting from the opening balance | REFER (possible tampering) |
| **R8** | Every EMI found in the statement **was declared** on the application (same monthly amount within 1%) | REFER |

## 4. Missing or uncertain facts

If a fact a rule needs is missing, unreadable or uncertain, that rule's result
is **UNKNOWN**. An UNKNOWN result is treated like a REFER failure. The copilot
**never guesses** a missing value.

## 5. Final recommendation (priority order)

1. If **R5, R6 or R7** failed or is UNKNOWN → **REFER**. The numbers cannot be
   trusted, so no other rule can safely decide.
2. Otherwise, if any of **R1, R2, R3** failed → **REJECT**.
3. Otherwise, if any of **R4, R8** failed, or any rule is UNKNOWN → **REFER**.
4. Otherwise → **APPROVE**.

**All findings are always shown**, including passed rules, whatever the final
recommendation.

## 6. Who decides

The copilot only **drafts** a recommendation. The credit officer makes the
final decision and may override the draft. An override must include a written reason.
