"""Policy rules R1-R8 and the final recommendation (docs/policy.md sections 3-5).

Each rule gets the facts it needs. If a fact is missing (None), the rule is
UNKNOWN, which counts like a REFER failure. Rules never guess.
"""

from dataclasses import dataclass, field
from decimal import Decimal

from app import config
from app.formatting import indian_digits, inr
from app.models import RuleResult


@dataclass
class RuleInputs:
    income: Decimal | None
    foir: Decimal | None
    bounce_count: int | None
    average_balance: Decimal | None
    new_emi: Decimal
    slip_net_pay: Decimal | None
    months_covered: list[str]
    months_required: list[str]
    balance_break_count: int | None          # None = could not check
    undeclared_emis: list[str] | None        # 'LENDER (Rs X a month)'; None = could not check
    identity_problems: list[str] = field(default_factory=list)   # empty = documents belong together
    reasons_unknown: dict[str, str] = field(default_factory=dict)  # optional extra detail


def rs(x: Decimal) -> str:
    """Money in sentences, Indian format, e.g. Rs 1,33,097.51."""
    return inr(x)


def plain(x: Decimal) -> str:
    """50.00 -> '50', 0.5 -> '0.5' (no trailing zeros)."""
    return f"{x.normalize():f}"


def rule_titles() -> dict[str, str]:
    """Rule titles, built from the limits in config.py so a limit is changed in one place."""
    return {
        "R1": f"Net income at least Rs {indian_digits(config.MIN_NET_INCOME).removesuffix('.00')}",
        "R2": f"FOIR at most {plain(config.MAX_FOIR * 100)}%",
        "R3": f"At most {config.MAX_BOUNCES} bounces in {config.REQUIRED_MONTHS} months",
        "R4": f"Average balance at least {plain(config.MIN_BALANCE_TO_EMI)} new EMI",
        "R5": f"Salary slip matches bank salary within {plain(config.SLIP_BANK_TOLERANCE * 100)}%",
        "R6": f"{config.REQUIRED_MONTHS} full months of statements",
        "R7": "Running balances add up",
        "R8": "All EMIs in the statement were declared",
    }


def check_rules(f: RuleInputs) -> list[RuleResult]:
    results = []
    title = rule_titles()

    def add(rule_id, title, status, if_failed, detail):
        results.append(RuleResult(rule_id=rule_id, title=title, status=status, if_failed=if_failed, detail=detail))

    # R1 income
    if f.income is None:
        add("R1", title["R1"], "UNKNOWN", "REJECT", "Income could not be found in the statement.")
    else:
        ok = f.income >= config.MIN_NET_INCOME
        add("R1", title["R1"], "PASS" if ok else "FAIL", "REJECT",
            f"Net monthly income {rs(f.income)} {'>=' if ok else '<'} {rs(config.MIN_NET_INCOME)}.")

    # R2 FOIR
    if f.foir is None:
        add("R2", title["R2"], "UNKNOWN", "REJECT", "FOIR cannot be calculated without income.")
    else:
        ok = f.foir <= config.MAX_FOIR
        add("R2", title["R2"], "PASS" if ok else "FAIL", "REJECT",
            f"FOIR {f.foir * 100:.2f}% {'<=' if ok else '>'} {config.MAX_FOIR * 100:.0f}%.")

    # R3 bounces
    if f.bounce_count is None:
        add("R3", title["R3"], "UNKNOWN", "REJECT", "Bounces could not be counted.")
    else:
        ok = f.bounce_count <= config.MAX_BOUNCES
        add("R3", title["R3"], "PASS" if ok else "FAIL", "REJECT",
            f"{f.bounce_count} bounce(s) found; limit {config.MAX_BOUNCES}.")

    # R4 average balance vs new EMI
    needed = f.new_emi * config.MIN_BALANCE_TO_EMI
    if f.average_balance is None:
        add("R4", title["R4"], "UNKNOWN", "REFER", "Average balance could not be calculated.")
    else:
        ok = f.average_balance >= needed
        add("R4", title["R4"], "PASS" if ok else "FAIL", "REFER",
            f"Average daily balance {rs(f.average_balance)} {'>=' if ok else '<'} new EMI {rs(needed)}.")

    # R5 slip vs bank salary
    if f.identity_problems:
        add("R5", title["R5"], "UNKNOWN", "REFER",
            "Identity check: " + " ".join(f.identity_problems))
    elif f.slip_net_pay is None or f.income is None:
        add("R5", title["R5"], "UNKNOWN", "REFER",
            "Slip net pay or bank salary is missing, so they cannot be compared.")
    else:
        gap = abs(f.slip_net_pay - f.income) / f.slip_net_pay
        ok = gap <= config.SLIP_BANK_TOLERANCE
        add("R5", title["R5"], "PASS" if ok else "FAIL", "REFER",
            f"Slip net pay {rs(f.slip_net_pay)} vs bank salary {rs(f.income)}: {gap * 100:.2f}% apart.")

    # R6 six full months
    missing = [m for m in f.months_required if m not in f.months_covered]
    if not f.months_covered:
        add("R6", title["R6"], "UNKNOWN", "REFER", "The statement period could not be read.")
    else:
        add("R6", title["R6"], "FAIL" if missing else "PASS", "REFER",
            f"Needed {', '.join(f.months_required)}." + (f" Missing: {', '.join(missing)}." if missing else " All present."))

    # R7 running balances
    if f.balance_break_count is None:
        add("R7", title["R7"], "UNKNOWN", "REFER", "Running balances could not be checked.")
    else:
        ok = f.balance_break_count == 0
        add("R7", title["R7"], "PASS" if ok else "FAIL", "REFER",
            "Every line adds up." if ok else
            f"{f.balance_break_count} line(s) do not add up: possible tampering.")

    # R8 all EMIs declared
    if f.undeclared_emis is None:
        add("R8", title["R8"], "UNKNOWN", "REFER", "EMIs could not be checked.")
    else:
        ok = not f.undeclared_emis
        add("R8", title["R8"], "PASS" if ok else "FAIL", "REFER",
            "All EMIs found were declared." if ok else f"Not declared: {', '.join(f.undeclared_emis)}.")
    return results


def decide(results: list[RuleResult]) -> str:
    """Policy section 5: trust rules first, then reject rules, then refer rules."""
    status = {r.rule_id: r.status for r in results}
    if any(status[r] != "PASS" for r in ("R5", "R6", "R7")):
        return "REFER"            # numbers cannot be trusted
    if any(status[r] == "FAIL" for r in ("R1", "R2", "R3")):
        return "REJECT"
    if any(s != "PASS" for s in status.values()):
        return "REFER"            # R4/R8 failed, or something is UNKNOWN
    return "APPROVE"
