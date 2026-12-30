"""Write the decision note: the AI only words it; code checks it; a template is the fallback.

The AI gets a block of VERIFIED facts (built by code) and the decision code
already made. It may not change anything. After it answers, code checks:
  1. every number in the note appears in the verified facts,
  2. only rule IDs R1-R8 appear, and every failed or unknown rule is mentioned,
  3. the decision word is the one code made, and no other decision word appears.
If any check fails (or the AI call fails), a fixed template note is used.
"""

import re
from decimal import Decimal

from app.llm_client import AIError, chat_json
from app.models import Note, RuleResult

DECISIONS = ("APPROVE", "REJECT", "REFER")
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
RULE_ID = re.compile(r"\bR\d+\b")

NOTE_SCHEMA = {
    "type": "object",
    "properties": {"note": {"type": "string"}},
    "required": ["note"],
    "additionalProperties": False,
}

NOTE_SYSTEM = (
    "You write a short credit decision note (80-160 words, plain text, no markdown) for a credit "
    "officer at an Indian NBFC. Use ONLY the verified facts given. Do not add, round or calculate "
    "any number; copy numbers exactly as written. Start with 'Recommendation: <DECISION>.' using the "
    "decision given, then give the reasons, naming the rule ID (R1-R8) behind each finding. Mention "
    "every rule that FAILED or is UNKNOWN. Do not write the words APPROVE, REJECT or REFER in capitals "
    "except the given decision. End by saying the officer makes the final decision."
)


def numbers_in(text: str) -> set[Decimal]:
    """All numbers in a text, as values (so 58,400 and 58400.00 are the same number)."""
    text = RULE_ID.sub(" ", text)      # 'R7' is a rule ID, not the number 7
    return {Decimal(n.replace(",", "").rstrip(".")) for n in NUMBER.findall(text) if n.replace(",", "").rstrip(".")}


def check_note(note: str, facts_text: str, decision: str, rules: list[RuleResult]) -> list[str]:
    """Return a list of problems; an empty list means the note is safe to show."""
    problems = []
    unknown_numbers = numbers_in(note) - numbers_in(facts_text)
    if unknown_numbers:
        problems.append("numbers not in the verified facts: " + ", ".join(sorted(str(n) for n in unknown_numbers)))
    mentioned = set(RULE_ID.findall(note))
    valid = {r.rule_id for r in rules}
    if mentioned - valid:
        problems.append("unknown rule IDs: " + ", ".join(sorted(mentioned - valid)))
    must_mention = {r.rule_id for r in rules if r.status != "PASS"}
    if must_mention - mentioned:
        problems.append("failed or unknown rules not mentioned: " + ", ".join(sorted(must_mention - mentioned)))
    if decision not in note:
        problems.append(f"the decision {decision} is missing")
    others = [d for d in DECISIONS if d != decision and re.search(rf"\b{d}\b", note)]
    if others:
        problems.append("a different decision word appears: " + ", ".join(others))
    return problems


def template_note(decision: str, rules: list[RuleResult]) -> str:
    """Fixed wording built only from the rule results. Always correct, never creative."""
    failed = [r for r in rules if r.status == "FAIL"]
    unknown = [r for r in rules if r.status == "UNKNOWN"]
    passed = [r.rule_id for r in rules if r.status == "PASS"]
    parts = [f"Recommendation: {decision}."]
    for r in failed:
        parts.append(f"{r.rule_id} failed ({r.title}): {r.detail}")
    for r in unknown:
        parts.append(f"{r.rule_id} could not be checked ({r.title}): {r.detail}")
    if passed:
        parts.append(f"Passed: {', '.join(passed)}.")
    parts.append("This is a draft; the credit officer makes the final decision.")
    return " ".join(parts)


def write_note(facts_text: str, decision: str, rules: list[RuleResult]) -> tuple[Note, int]:
    """Returns (note, tokens). Never raises: falls back to the template."""
    user = f"Decision (made by code, do not change): {decision}\n\nVerified facts:\n{facts_text}"
    try:
        data, tokens = chat_json(NOTE_SYSTEM, user, NOTE_SCHEMA, "decision_note", max_tokens=2000)
    except AIError as exc:
        return Note(text=template_note(decision, rules), written_by="template",
                    check_problems=[f"AI note not available: {exc}"]), 0
    text = str(data.get("note", "")).strip()
    problems = check_note(text, facts_text, decision, rules) if text else ["the AI returned an empty note"]
    if problems:
        return Note(text=template_note(decision, rules), written_by="template", check_problems=problems), tokens
    return Note(text=text, written_by="ai"), tokens
