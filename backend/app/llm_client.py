"""The only place that talks to the Groq API.

One function: chat_json(). It sends a prompt, asks for JSON that follows a
schema, and returns the parsed JSON plus the tokens used. Every failure
becomes AIError with a plain message; nothing is invented on failure.
"""

import json
import time

import httpx

from app import config


class AIError(Exception):
    """The AI step failed (no key, timeout, rate limit, bad reply)."""


def chat_json(system: str, user: str, schema: dict, schema_name: str, max_tokens: int = 4000) -> tuple[dict, int]:
    if not config.GROQ_API_KEY:
        raise AIError("No GROQ_API_KEY is set. Add it to the .env file and restart the server.")

    payload = {
        "model": config.GROQ_MODEL,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "temperature": 0,
        "max_completion_tokens": max_tokens,
        "reasoning_effort": "low",   # gpt-oss models think before answering; keep it short
        "response_format": {"type": "json_schema",
                            "json_schema": {"name": schema_name, "strict": True, "schema": schema}},
    }
    headers = {"Authorization": f"Bearer {config.GROQ_API_KEY}"}

    problem = "unknown error"
    for attempt in range(1 + config.GROQ_MAX_RETRIES):
        try:
            response = httpx.post(config.GROQ_URL, json=payload, headers=headers,
                                  timeout=config.GROQ_TIMEOUT_SECONDS)
        except httpx.TimeoutException:
            problem = f"the AI service did not answer within {config.GROQ_TIMEOUT_SECONDS} seconds"
            continue
        except httpx.HTTPError as exc:
            raise AIError(f"Could not reach the AI service ({type(exc).__name__}).") from exc

        if response.status_code == 429:      # rate limited: wait as told, if the wait is short
            wait = float(response.headers.get("retry-after", "5"))
            problem = "the free AI quota is used up for now (rate limit)"
            if wait > 30 or attempt == config.GROQ_MAX_RETRIES:
                break
            time.sleep(wait)
            continue
        if response.status_code >= 400:
            raise AIError(f"The AI service returned an error ({response.status_code}): {error_text(response)}")

        body = response.json()
        try:
            content = body["choices"][0]["message"]["content"]
            data = json.loads(content)
        except (KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            raise AIError("The AI reply was not valid JSON.") from exc
        return data, int(body.get("usage", {}).get("total_tokens", 0))

    raise AIError(f"AI step failed: {problem}. Please try again later.")


def error_text(response: httpx.Response) -> str:
    try:
        return str(response.json().get("error", {}).get("message", ""))[:200]
    except ValueError:
        return response.text[:200]
