"""The officer's final decision: accept the draft, or override it with a reason."""

import json

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app import config
from app.decisions import OfficerDecision, latest_decisions, save_decision
from app.main import app


@pytest.fixture(autouse=True)
def log_file(tmp_path, monkeypatch):
    path = tmp_path / "decisions.jsonl"
    monkeypatch.setattr(config, "DECISIONS_LOG", path)
    return path


def decision(**changes):
    values = {"applicant_id": "D01", "applicant_name": "Meera Joshi", "draft_decision": "APPROVE",
              "action": "accept", "final_decision": "APPROVE", "reason": ""}
    return {**values, **changes}


def test_accept_keeps_the_draft_decision():
    saved = OfficerDecision(**decision())
    assert saved.final_decision == "APPROVE"


def test_accept_must_not_change_the_decision():
    with pytest.raises(ValidationError, match="accept"):
        OfficerDecision(**decision(final_decision="REJECT"))


def test_override_needs_a_reason():
    with pytest.raises(ValidationError, match="reason"):
        OfficerDecision(**decision(action="override", final_decision="REFER", reason="   "))


def test_override_reason_must_say_something():
    with pytest.raises(ValidationError, match="reason"):
        OfficerDecision(**decision(action="override", final_decision="REFER", reason="ok"))


def test_override_must_change_the_decision():
    with pytest.raises(ValidationError, match="different"):
        OfficerDecision(**decision(action="override", final_decision="APPROVE", reason="Looks fine to me"))


def test_saved_decisions_are_appended_and_latest_wins(log_file):
    save_decision(OfficerDecision(**decision()))
    save_decision(OfficerDecision(**decision(action="override", final_decision="REFER",
                                             reason="Employer letter needed")))
    lines = log_file.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2                                  # history is kept, nothing is overwritten
    assert json.loads(lines[0])["action"] == "accept"
    latest = latest_decisions()
    assert latest["D01"].final_decision == "REFER" and latest["D01"].decided_at


def test_no_log_file_means_no_decisions():
    assert latest_decisions() == {}


def test_api_rejects_override_without_reason():
    client = TestClient(app)
    response = client.post("/api/decisions", json=decision(action="override", final_decision="REJECT"))
    assert response.status_code == 422
    assert "reason" in response.text


def test_api_saves_and_lists_decisions():
    client = TestClient(app)
    assert client.post("/api/decisions", json=decision()).status_code == 200
    listed = client.get("/api/decisions").json()
    assert listed["D01"]["action"] == "accept"
