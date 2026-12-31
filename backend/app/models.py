"""Data shapes used across the app (Pydantic validates them).

Money is always Decimal. Every fact keeps where it came from (document, page, line text).
"""

from datetime import date
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, Field

Label = Literal["salary", "emi", "bounce", "other"]
Status = Literal["PASS", "FAIL", "UNKNOWN"]
Decision = Literal["APPROVE", "REJECT", "REFER"]


class Source(BaseModel):
    """Where a fact was read: the document, the page and the exact line text."""
    document: Literal["bank_statement", "salary_slip", "application"]
    page: Optional[int] = None
    line_text: str


# ---------- Application form ----------
class DeclaredEmi(BaseModel):
    lender: str
    monthly_amount: Decimal = Field(gt=0)


class Application(BaseModel):
    applicant_id: str = ""
    name: str
    employer: str = ""
    application_date: date
    loan_amount: Decimal = Field(gt=0)
    tenure_months: int = Field(gt=0, le=120)
    declared_emis: list[DeclaredEmi] = []


# ---------- Bank statement ----------
class Transaction(BaseModel):
    index: int
    date: date
    narration: str
    debit: Decimal = Decimal("0")
    credit: Decimal = Decimal("0")
    balance: Decimal
    source: Source
    label: Optional[Label] = None    # filled in by the AI labeller
    lender: Optional[str] = None     # for EMI lines: which lender (from the AI)


class Statement(BaseModel):
    account_number: Optional[str] = None
    account_holder: Optional[str] = None
    period_start: Optional[date] = None
    period_end: Optional[date] = None
    opening_balance: Optional[Decimal] = None
    opening_source: Optional[Source] = None
    transactions: list[Transaction] = []


# ---------- Salary slip ----------
class SlipFacts(BaseModel):
    employee_name: Optional[str] = None
    employer: Optional[str] = None
    pay_month: Optional[str] = None
    net_pay: Optional[Decimal] = None   # regular monthly net pay, no one-off items
    net_pay_source: Optional[Source] = None
    account_last4: Optional[str] = None  # last 4 digits of the bank account printed on the slip


# ---------- Results ----------
class Fact(BaseModel):
    """One fact shown to the officer, with its value, sources and how sure we are."""
    name: str
    value: Optional[str] = None
    status: Literal["ok", "missing", "uncertain"] = "ok"
    sources: list[Source] = []
    note: str = ""
    working: str = ""            # how a calculated number was worked out, with the real inputs


class RuleResult(BaseModel):
    rule_id: str
    title: str
    status: Status
    if_failed: Decision        # what failing this rule leads to
    detail: str                # plain sentence with the numbers used


class Alert(BaseModel):
    """A problem the officer must see first: tampering, a hidden EMI, a slip or identity mismatch."""
    kind: Literal["tampering", "hidden_emi", "mismatch"]
    title: str
    lines: list[str]
    sources: list[Source] = []


class Suggestion(BaseModel):
    """Largest loan that fits when FOIR is the only failed rule. A suggestion, never an approval."""
    loan_amount: Decimal
    tenure_months: int
    emi: Decimal
    foir: Decimal


class Note(BaseModel):
    text: str
    written_by: Literal["ai", "template"]
    check_problems: list[str] = []   # why the AI note was rejected, if it was


class AnalysisResult(BaseModel):
    applicant_id: str
    applicant_name: str
    decision: Decision
    facts: list[Fact]
    rules: list[RuleResult]
    note: Note
    warnings: list[str] = []
    checks: list[str] = []        # things the officer should look at; they do not change the decision
    alerts: list[Alert] = []      # serious findings shown in a box above the policy findings
    suggestion: Optional[Suggestion] = None   # only when FOIR is the only failed rule
    key_facts: dict = {}          # the main numbers in machine-readable form (for evaluation and export)
    transactions: list[Transaction] = []   # every statement line with its label and source
    seconds: float = 0
    tokens: int = 0
    draft_id: str = ""            # changes when the decision, a rule or a key number changes
