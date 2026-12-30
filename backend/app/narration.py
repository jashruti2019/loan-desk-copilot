"""Clean a bank narration so the same payment looks the same every month.

Used to group lines before AI labelling and to spot recurring debits.
"""

import re

MONTHS = "JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC"


def clean_narration(text: str) -> str:
    """'NEFT CR-ZZHD0001187-ACME LTD-SALARY JUN26' -> 'NEFT CR ACME LTD SALARY'."""
    words = re.split(r"[\s\-/|]+", text.upper())
    kept = []
    for w in words:
        if not w or sum(c.isdigit() for c in w) >= 4:      # reference, UTR, card, account, full date
            continue
        if re.fullmatch(rf"({MONTHS})[A-Z]*\d{{0,4}}|\d{{1,4}}", w):   # JUN26, JUNE, 2026, 05
            continue
        kept.append(w)
    return " ".join(kept)
