"""The credit officer's final decision on a file.

The copilot only drafts. The officer either accepts the draft or overrides it,
and an override must say why. Every decision is appended as one JSON line to
logs/decisions.jsonl (not committed), so the history is kept and nothing is
overwritten. There is no database and no login, as the brief asks.
"""

import json
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, model_validator

from app import config

MIN_REASON_LENGTH = 10   # "ok" or "fine" is not a reason


class OfficerDecision(BaseModel):
    applicant_id: str
    applicant_name: str
    draft_decision: Literal["APPROVE", "REJECT", "REFER"]
    action: Literal["accept", "override"]
    final_decision: Literal["APPROVE", "REJECT", "REFER"]
    reason: str = ""
    decided_at: str = ""

    @model_validator(mode="after")
    def check_action(self):
        self.reason = self.reason.strip()
        if self.action == "accept" and self.final_decision != self.draft_decision:
            raise ValueError("To accept, the final decision must be the draft decision.")
        if self.action == "override":
            if self.final_decision == self.draft_decision:
                raise ValueError("An override must choose a different decision from the draft.")
            if len(self.reason) < MIN_REASON_LENGTH:
                raise ValueError(f"An override needs a reason of at least {MIN_REASON_LENGTH} characters.")
        return self


def save_decision(decision: OfficerDecision) -> OfficerDecision:
    decision.decided_at = datetime.now().isoformat(timespec="seconds")
    config.DECISIONS_LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(config.DECISIONS_LOG, "a", encoding="utf-8") as log:
        log.write(decision.model_dump_json() + "\n")
    return decision


def latest_decisions() -> dict[str, OfficerDecision]:
    """The most recent decision for each applicant."""
    if not config.DECISIONS_LOG.exists():
        return {}
    latest = {}
    for line in config.DECISIONS_LOG.read_text(encoding="utf-8").splitlines():
        if line.strip():
            item = OfficerDecision.model_validate(json.loads(line))
            latest[item.applicant_id] = item
    return latest
