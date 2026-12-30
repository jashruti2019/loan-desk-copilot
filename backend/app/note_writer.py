"""Write the decision note: the AI only words it; code checks it; a template is the fallback.

The AI gets a block of VERIFIED facts (built by code) and the decision code
already made. It may not change anything. After it answers, code checks:
  1. every number in the note appears in the verified facts,
  2. only rule IDs R1-R8 appear, and every failed or unknown rule is mentioned,
  3. the decision word is the one code made, and no other decision word appears,
  4. every rule given a status in a sentence (passed / failed / could not be
     checked) has that real status, and no sentence mixes statuses,
  5. no word contradicts the decision (e.g. "approved" or "should be rejected"
     in a REFER note).
If any check fails (or the AI call fails), a fixed template note is used.
"""

import re
from decimal import Decimal

from app.llm_client import AIError, chat_json
from app.models import Note, RuleResult

DECISIONS = ("APPROVE", "REJECT", "REFER")
NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
RULE_ID = re.compile(r"\bR\d+\b")

# Words that describe a rule's status. FAIL and UNKNOWN phrases are checked first
# so that "not met" is not read as "met".
STATUS_WORDS = [
    ("UNKNOWN", re.compile(r"\b(unknown|could not be (checked|verified|read)|cannot be (checked|verified)|not checked)\b", re.I)),
    ("FAIL", re.compile(r"\b(fail|fails|failed|not met|does not meet|breach|breached)\b", re.I)),
    ("PASS", re.compile(r"\b(pass|passes|passed|met|meets|satisfied|satisfies)\b", re.I)),
]
# Word families per decision; a note may only use its own decision's family.
DECISION_WORDS = {
    "APPROVE": re.compile(r"\b(approve|approves|approved|approval|approving)\b", re.I),
    "REJECT": re.compile(r"\b(reject|rejects|rejected|rejection|rejecting|decline|declines|declined)\b", re.I),
    "REFER": re.compile(r"\b(refer|refers|referred|referral|referring)\b", re.I),
}

NOTE_SCHEMA = {
    "type": "object",
    "properties": {"note": {"type": "string"}},
    "required": ["note"],
    "additionalProperties": False,
}

NOTE_SYSTEM = (
    "You draft a short decision note, the way an experienced credit officer at an Indian NBFC writes "
    "one in a loan file: 3 to 5 plain sentences, about 60-110 words, no lists, no markdown.\n"
    "1. Start with 'Recommendation: <DECISION>.' using the decision given.\n"
    "2. Explain the deciding reasons: every rule that FAILED or is UNKNOWN, with its rule ID in "
    "brackets, e.g. '(R7)', and the key numbers behind it.\n"
    "3. In one sentence, summarise the other key numbers (income, FOIR, average balance, bounces). "
    "Cite rule IDs ONLY for rules that failed or are unknown; never go through R1 to R8. If everything "
    "passed, simply say all policy checks passed. If R5, R6 or R7 failed or is unknown, say the "
    "figures cannot be relied on until verified, and do not call anything healthy.\n"
    "4. End with: 'Final decision rests with the credit officer.'\n"
    "Rules: use ONLY the verified facts given; copy numbers exactly as written (do not round, convert "
    "or calculate). Put only one rule status in a sentence. Use the words approve/reject/refer (in any "
    "form) only for the given decision."
)


def numbers_in(text: str) -> set[Decimal]:
    """All numbers in a text, as values (so 58,400 and 58400.00 are the same number)."""
    text = RULE_ID.sub(" ", text)      # 'R7' is a rule ID, not the number 7
    return {Decimal(n.replace(",", "").rstrip(".")) for n in NUMBER.findall(text) if n.replace(",", "").rstrip(".")}


def statuses_in(sentence: str) -> set[str]:
    found, rest = set(), sentence
    for status, pattern in STATUS_WORDS:
        if pattern.search(rest):
            found.add(status)
            rest = pattern.sub(" ", rest)   # so 'not met' is not also counted as 'met'
    return found


def check_statuses(note: str, rules: list[RuleResult]) -> list[str]:
    """Each sentence naming rules and a status must give those rules their real status."""
    actual = {r.rule_id: r.status for r in rules}
    problems = []
    for sentence in re.split(r"(?<=[.;!?])\s+|\n+", note):
        ids = [i for i in RULE_ID.findall(sentence) if i in actual]
        said = statuses_in(sentence)
        if not ids or not said:
            continue
        if len(said) > 1:
            problems.append(f"a sentence mixes statuses, so it cannot be checked: '{sentence.strip()}'")
            continue
        status = said.pop()
        for rule_id in ids:
            if actual[rule_id] != status:
                problems.append(f"{rule_id} is described with status {status} but its real status is {actual[rule_id]}")
    return problems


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
    others = [d for d in DECISIONS if d != decision and DECISION_WORDS[d].search(note)]
    if others:
        problems.append("words of a different decision appear: " + ", ".join(others))
    problems += check_statuses(note, rules)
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
