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


# Words that describe HOW money moved, not WHO it went to.
PAYMENT_WORDS = {"TO", "BY", "NACH", "ACH", "ECS", "DR", "D", "CR", "DEBIT", "TRANSFER", "NEFT", "IMPS",
                 "RTGS", "UPI", "SI", "MANDATE"}
TRAILING_WORDS = {"UMRN", "REF", "MANDATE", "EMI"}


def lender_name(text: str) -> str:
    """'TO NACH-QUICKRUPEE FINTECH PVT-ZZQU7000013456' -> 'QUICKRUPEE FINTECH PVT'.

    Payment words are removed from the front, reference words from the end.
    If nothing is left, the cleaned narration is returned unchanged.
    """
    words = clean_narration(text).split()
    start, end = 0, len(words)
    while start < end and words[start] in PAYMENT_WORDS:
        start += 1
    while end > start and words[end - 1] in TRAILING_WORDS:
        end -= 1
    return " ".join(words[start:end]) or " ".join(words)
