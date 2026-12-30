"""Tests for the note checker and template in app/note_writer.py."""

from app.models import RuleResult
from app.note_writer import check_note, template_note

FACTS = ("- Net monthly income: Rs 58,400.00\n- New EMI: Rs 10,547.00\n- FOIR: 23.54%\n"
         "- R1 PASS: Net income at least Rs 25,000. Net monthly income Rs 58,400.00 >= Rs 25,000.00.\n"
         "- R4 FAIL: Average balance at least 1 new EMI. Average daily balance Rs 9,000.00 < new EMI Rs 10,547.00.")


def rules(r4="FAIL"):
    base = [RuleResult(rule_id=f"R{i}", title=f"rule {i}", status="PASS", if_failed="REFER", detail="ok")
            for i in range(1, 9)]
    base[3] = RuleResult(rule_id="R4", title="Average balance", status=r4, if_failed="REFER",
                         detail="Average daily balance Rs 9,000.00 < new EMI Rs 10,547.00.")
    return base


GOOD = ("Recommendation: REFER. Income is Rs 58,400.00 (R1 passed). The average balance of Rs 9,000.00 "
        "is below the new EMI of Rs 10,547 (R4). The officer makes the final decision.")


def test_good_note_passes():
    assert check_note(GOOD, FACTS, "REFER", rules()) == []


def test_invented_number_is_caught():
    bad = GOOD.replace("Rs 58,400.00", "Rs 62,000.00")
    assert any("numbers not in the verified facts" in p for p in check_note(bad, FACTS, "REFER", rules()))


def test_rule_ids_are_not_mistaken_for_numbers():
    assert check_note(GOOD + " See R8.", FACTS, "REFER", rules()) == []


def test_unknown_rule_id_is_caught():
    assert any("unknown rule" in p for p in check_note(GOOD + " Also R9.", FACTS, "REFER", rules()))


def test_failed_rule_must_be_mentioned():
    note = "Recommendation: REFER. Income is Rs 58,400.00. The officer makes the final decision."
    assert any("not mentioned: R4" in p for p in check_note(note, FACTS, "REFER", rules()))


def test_wrong_or_extra_decision_is_caught():
    assert check_note(GOOD.replace("REFER", "APPROVE"), FACTS, "REFER", rules())
    assert any("different decision" in p for p in check_note(GOOD + " Policy says APPROVE.", FACTS, "REFER", rules()))


def test_template_names_failed_rules_and_decision():
    text = template_note("REFER", rules())
    assert text.startswith("Recommendation: REFER.")
    assert "R4 failed" in text and "final decision" in text


# ---------- review fix 4: wrong rule status and contradicting words ----------
def test_wrong_status_for_a_rule_is_caught():
    bad = GOOD.replace("is below the new EMI of Rs 10,547 (R4)", "passed R4 against the new EMI of Rs 10,547")
    assert any("R4" in p and "status" in p for p in check_note(bad, FACTS, "REFER", rules()))


def test_passed_rule_described_as_failed_is_caught():
    bad = GOOD.replace("(R1 passed)", "(R1 failed)")
    assert any("R1" in p for p in check_note(bad, FACTS, "REFER", rules()))


def test_rule_marked_unknown_wrongly_is_caught():
    bad = GOOD.replace("(R1 passed)", "(R1 could not be checked)")
    assert any("R1" in p for p in check_note(bad, FACTS, "REFER", rules()))


def test_mixed_statuses_in_one_sentence_cannot_be_verified():
    bad = GOOD.replace("(R1 passed)", "(R1 passed but R4 failed)")
    assert any("mixes" in p for p in check_note(bad, FACTS, "REFER", rules()))


def test_words_contradicting_the_decision_are_caught():
    for phrase in ("The loan should be rejected.", "This can be approved.", "Recommend decline."):
        assert check_note(GOOD + " " + phrase, FACTS, "REFER", rules()), phrase


def test_decision_own_word_in_lower_case_is_fine():
    note = GOOD.replace("Recommendation: REFER.", "Recommendation: REFER. The file is referred for review.")
    assert check_note(note, FACTS, "REFER", rules()) == []


def test_template_always_passes_the_checker():
    mixed = rules()
    mixed[4] = RuleResult(rule_id="R5", title="Salary slip matches bank salary within 5%", status="UNKNOWN",
                          if_failed="REFER", detail="Identity check: The name could not be read.")
    text = template_note("REFER", mixed)
    facts = FACTS + "\n- R5 UNKNOWN: Salary slip matches bank salary within 5%. Identity check: The name could not be read."
    assert check_note(text, facts, "REFER", mixed) == []
