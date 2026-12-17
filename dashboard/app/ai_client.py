"""Groq (OpenAI-compatible) chat completions client for the dashboard.

Reads the API key and model from settings_store.load_settings(). Never logs or
returns the API key. All failures are raised as structured AIError instances.
"""

from __future__ import annotations

import json
import time
from typing import Any, Callable

import httpx

from app.settings_store import DEFAULT_MODEL, load_settings

GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"

# Transient HTTP statuses that are worth retrying.
_RETRYABLE_STATUS = {408, 409, 425, 429, 500, 502, 503, 504}


class AIError(Exception):
    """Structured AI client error. Safe to serialize into API responses."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int | None = None,
        details: Any = None,
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details
        self.retryable = retryable

    def to_dict(self) -> dict:
        payload = {"code": self.code, "message": self.message}
        if self.status_code is not None:
            payload["upstream_status"] = self.status_code
        if self.details is not None:
            payload["details"] = self.details
        return payload


def _scrub(text: str, api_key: str) -> str:
    """Remove the API key from any string that may end up in a response/log."""
    if api_key and api_key in text:
        text = text.replace(api_key, "***")
    return text


def _extract_json(content: str) -> dict:
    """Parse a JSON object from model output (tolerates code fences/prose)."""
    if not isinstance(content, str) or not content.strip():
        raise ValueError("Model returned an empty response.")
    text = content.strip()
    if text.startswith("```"):
        # Drop the first fence line and the trailing fence.
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        parsed = json.loads(text)
    except ValueError:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end <= start:
            raise ValueError("Model response did not contain a JSON object.")
        try:
            parsed = json.loads(text[start : end + 1])
        except ValueError as exc:
            raise ValueError(f"Model response was not valid JSON: {exc}") from exc
    if not isinstance(parsed, dict):
        raise ValueError("Model response JSON must be an object.")
    return parsed


def _retry_delay(response: httpx.Response | None, attempt: int) -> float:
    if response is not None:
        retry_after = response.headers.get("retry-after")
        if retry_after:
            try:
                return min(max(float(retry_after), 0.0), 10.0)
            except ValueError:
                pass
    return min(0.5 * (2**attempt), 4.0)


def _error_from_http(response: httpx.Response, api_key: str) -> AIError:
    status = response.status_code
    snippet = ""
    try:
        body = response.json()
        err = body.get("error") if isinstance(body, dict) else None
        if isinstance(err, dict):
            snippet = str(err.get("message") or "")
        elif isinstance(err, str):
            snippet = err
    except Exception:
        snippet = (response.text or "")[:200]
    snippet = _scrub(snippet.strip(), api_key)[:300]

    if status in (401, 403):
        return AIError(
            "invalid_api_key",
            "Groq rejected the API key. Check the key on the Settings page.",
            status_code=status,
        )
    if status == 429:
        return AIError(
            "rate_limited",
            "Groq rate limit reached. Please try again shortly.",
            status_code=status,
            retryable=True,
        )
    if status >= 500 or status in (408, 409, 425):
        return AIError(
            "upstream_unavailable",
            "Groq is temporarily unavailable. Please try again shortly.",
            status_code=status,
            retryable=True,
        )
    message = "Groq rejected the request"
    if snippet:
        message += f": {snippet}"
    return AIError("api_error", message, status_code=status)


def chat_json(
    system_prompt: str,
    user_prompt: str,
    *,
    settings: dict | None = None,
    validator: Callable[[dict], None] | None = None,
    max_retries: int = 2,
    correction_rounds: int = 1,
    timeout: float = 60.0,
    temperature: float = 0.4,
    max_tokens: int = 4000,
) -> tuple[dict, dict]:
    """Call Groq chat completions and return (parsed_json, metadata).

    ``validator`` may raise ValueError to trigger controlled correction
    round-trips (up to ``correction_rounds``). Raises AIError on any failure.
    The API key is never returned.
    """
    cfg = settings if settings is not None else load_settings()
    api_key = (cfg.get("groq_api_key") or "").strip()
    model = (cfg.get("groq_model") or DEFAULT_MODEL).strip() or DEFAULT_MODEL

    if not api_key:
        raise AIError(
            "missing_api_key",
            "No Groq API key is configured. Open Settings and add your Groq API key before generating.",
        )

    messages: list[dict[str, str]] = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
    use_json_mode = True
    corrections_used = 0
    last_error: AIError | None = None
    total_attempts = 0
    started = time.monotonic()

    while True:
        # --- transport retry loop for a single model turn ---
        response: httpx.Response | None = None
        for attempt in range(max_retries + 1):
            total_attempts += 1
            payload: dict[str, Any] = {
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
            if use_json_mode:
                payload["response_format"] = {"type": "json_object"}
            try:
                response = httpx.post(
                    GROQ_CHAT_URL,
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json=payload,
                    timeout=timeout,
                )
            except httpx.TimeoutException:
                last_error = AIError(
                    "timeout",
                    "Groq did not respond in time. Please try again.",
                    retryable=True,
                )
                if attempt < max_retries:
                    time.sleep(min(0.5 * (2**attempt), 4.0))
                    continue
                raise last_error
            except httpx.RequestError as exc:
                last_error = AIError(
                    "network_error",
                    _scrub(f"Could not reach Groq: {exc}", api_key),
                    retryable=True,
                )
                if attempt < max_retries:
                    time.sleep(min(0.5 * (2**attempt), 4.0))
                    continue
                raise last_error

            if response.status_code == 200:
                break

            # Some models may not accept response_format; retry once without it.
            if response.status_code == 400 and use_json_mode:
                lowered = (response.text or "").lower()
                if "response_format" in lowered or "json_object" in lowered:
                    use_json_mode = False
                    response = None
                    continue

            err = _error_from_http(response, api_key)
            last_error = err
            if err.retryable and attempt < max_retries:
                time.sleep(_retry_delay(response, attempt))
                continue
            raise err

        if response is None:
            raise last_error or AIError("upstream_error", "Groq request failed.")

        # --- parse + validate, with one controlled correction round-trip ---
        try:
            body = response.json()
            choices = body.get("choices") if isinstance(body, dict) else None
            content = None
            if isinstance(choices, list) and choices:
                message = choices[0].get("message") if isinstance(choices[0], dict) else None
                if isinstance(message, dict):
                    content = message.get("content")
            raw_text = content if isinstance(content, str) else ""
            parsed = _extract_json(raw_text)

            if validator is not None:
                validator(parsed)

            metadata = {
                "provider": "groq",
                "model": model,
                "usage": body.get("usage") if isinstance(body, dict) else None,
                "attempts": total_attempts,
                "correction_rounds": corrections_used,
                "duration_ms": int((time.monotonic() - started) * 1000),
                # Raw model text (scrubbed) so callers can save/audit the actual
                # model output, model name, timing and token usage.
                "raw_content": _scrub(raw_text, api_key),
            }
            return parsed, metadata
        except ValueError as exc:
            problem = _scrub(str(exc), api_key)
            if corrections_used < max(0, correction_rounds):
                corrections_used += 1
                bad_content = raw_text if "raw_text" in locals() else ""
                finish_reason = ""
                try:
                    choice = (body.get("choices") or [{}])[0] if isinstance(body, dict) else {}
                    finish_reason = str(choice.get("finish_reason") or "")
                except Exception:
                    finish_reason = ""
                truncation_note = ""
                if finish_reason == "length":
                    truncation_note = (
                        " Your previous output was cut off by the token limit: make the JSON "
                        "measurably shorter (trim description_html wording, keep all sections) "
                        "so every required key fits, and end with a closing brace."
                    )
                messages = messages[:2] + [
                    {"role": "assistant", "content": bad_content[:6000]},
                    {
                        "role": "user",
                        "content": (
                            "Your previous response failed validation: "
                            f"{problem}\n\nReturn ONLY a corrected JSON object that fixes this "
                            "problem and still follows every instruction in the original brief. "
                            "Include every required key, including faqs (3-5 items) and "
                            "image_alt_text." + truncation_note +
                            " Do not include prose or code fences."
                        ),
                    },
                ]
                use_json_mode = True
                continue
            raise AIError(
                "invalid_ai_output",
                f"The AI response could not be used after {corrections_used} correction attempt(s).",
                details={"reason": problem},
            ) from exc
        except AIError:
            raise
        except Exception as exc:  # malformed upstream payload
            raise AIError(
                "invalid_ai_output",
                "Groq returned an unexpected response format.",
                details={"reason": _scrub(str(exc), api_key)},
            ) from exc
