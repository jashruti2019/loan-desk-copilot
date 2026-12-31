"""Tests for app/llm_client.py with a fake HTTP layer (no network)."""

import json

import httpx
import pytest

from app import config, llm_client
from app.llm_client import AIError, chat_json

SCHEMA = {"type": "object", "properties": {"x": {"type": "integer"}}, "required": ["x"], "additionalProperties": False}


def reply(status=200, content='{"x": 1}', headers=None, tokens=42):
    body = {"choices": [{"message": {"content": content}}], "usage": {"total_tokens": tokens}}
    return httpx.Response(status, json=body, headers=headers or {}, request=httpx.Request("POST", config.GROQ_URL))


@pytest.fixture
def setup(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(config, "AI_CACHE_DIR", tmp_path)
    monkeypatch.setattr(llm_client.time, "sleep", lambda s: None)
    calls = []

    def install(*responses):
        queue = list(responses)
        monkeypatch.setattr(llm_client.httpx, "post", lambda *a, **k: calls.append(k) or queue.pop(0))
        return calls
    return install


def test_success_returns_data_and_tokens(setup):
    setup(reply())
    assert chat_json("s", "u", SCHEMA, "t") == ({"x": 1}, 42)


def test_same_request_is_served_from_cache_with_zero_tokens(setup):
    calls = setup(reply())
    chat_json("s", "same document", SCHEMA, "t")
    assert chat_json("s", "same document", SCHEMA, "t") == ({"x": 1}, 0)
    assert len(calls) == 1


def test_rate_limit_waits_and_retries_then_succeeds(setup):
    calls = setup(reply(429, headers={"retry-after": "1"}), reply())
    assert chat_json("s", "u", SCHEMA, "t")[0] == {"x": 1}
    assert len(calls) == 2


def test_rate_limit_gives_up_after_limited_retries(setup):
    calls = setup(*[reply(429, headers={"retry-after": "1"})] * (config.GROQ_MAX_RETRIES + 1))
    with pytest.raises(AIError, match="rate limit"):
        chat_json("s", "u", SCHEMA, "t")
    assert len(calls) == config.GROQ_MAX_RETRIES + 1


def test_invalid_json_reply_is_a_clear_error(setup):
    setup(reply(content="this is not json"))
    with pytest.raises(AIError, match="not valid JSON"):
        chat_json("s", "u", SCHEMA, "t")


def test_missing_key_is_a_clear_error(monkeypatch):
    monkeypatch.setattr(config, "GROQ_API_KEY", "")
    with pytest.raises(AIError, match="GROQ_API_KEY"):
        chat_json("s", "u", SCHEMA, "t")


def test_cache_file_does_not_contain_the_key(setup, tmp_path):
    setup(reply())
    chat_json("s", "u", SCHEMA, "t")
    saved = "".join(p.read_text() for p in tmp_path.iterdir())
    assert "test-key" not in saved and json.loads(saved) == {"data": {"x": 1}}


def test_changing_one_prompt_version_keeps_other_prompts_cached(setup, monkeypatch):
    calls = setup(reply(), reply(), reply())
    chat_json("s", "doc", SCHEMA, "statement_labels")
    chat_json("s", "doc", SCHEMA, "decision_note")
    monkeypatch.setitem(config.PROMPT_VERSIONS, "decision_note", "v99")   # only the note prompt changed
    chat_json("s", "doc", SCHEMA, "statement_labels")                      # still cached
    chat_json("s", "doc", SCHEMA, "decision_note")                         # new call
    assert len(calls) == 3


# ---------- Public demo: quota and read-only disk ----------
from app.llm_client import QuotaExceeded


def test_long_rate_limit_raises_quota_exceeded_with_the_wait(setup):
    setup(reply(429, headers={"retry-after": "840"}))
    with pytest.raises(QuotaExceeded, match="14 minutes"):
        chat_json("s", "u", SCHEMA, "t")


def test_quota_exceeded_is_still_an_ai_error(setup):
    setup(reply(429, headers={"retry-after": "840"}))
    with pytest.raises(AIError):
        chat_json("s", "u", SCHEMA, "t")


def test_answer_still_returned_when_the_cache_cannot_be_written(setup, monkeypatch, tmp_path):
    blocker = tmp_path / "a-file"
    blocker.write_text("x")
    monkeypatch.setattr(config, "AI_CACHE_DIR", blocker / "cache")    # mkdir under a file fails
    setup(reply())
    assert chat_json("s", "u", SCHEMA, "t") == ({"x": 1}, 42)
