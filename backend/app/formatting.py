"""Money in Indian format for the officer: Rs 1,33,097.51 (lakh and crore grouping)."""

from decimal import Decimal, ROUND_HALF_UP


def indian_digits(amount: Decimal) -> str:
    """133097.51 -> '1,33,097.51': last 3 digits, then groups of 2."""
    sign = "-" if amount < 0 else ""
    whole, fraction = f"{abs(amount).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):.2f}".split(".")
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return sign + ",".join(groups + [tail]) + "." + fraction


def inr(amount: Decimal | None) -> str | None:
    return None if amount is None else f"Rs {indian_digits(amount)}"
