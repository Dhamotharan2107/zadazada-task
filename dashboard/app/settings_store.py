"""Local settings store for the dashboard (Groq + Klaviyo API keys).

Keys are written to dashboard/.settings.json (git-ignored, chmod 600) and are
never sent back to the browser in full. Environment variables GROQ_API_KEY,
GROQ_MODEL and KLAVIYO_API_KEY are used as defaults when no saved value exists.
The Klaviyo key is only used for read-only connection checks; this dashboard
never sends email, activates campaigns, or publishes products.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

SETTINGS_FILE = Path(__file__).resolve().parent.parent / ".settings.json"

DEFAULT_MODEL = "llama-3.3-70b-versatile"
KLAVIYO_REVISION = "2024-10-15"
SUGGESTED_MODELS = [
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
    "qwen/qwen3-32b",
    "meta-llama/llama-4-scout-17b-16e-instruct",
    "meta-llama/llama-4-maverick-17b-128e-instruct",
]


def _read_file() -> dict:
    if not SETTINGS_FILE.exists():
        return {}
    try:
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def load_settings() -> dict:
    saved = _read_file()
    api_key = (saved.get("groq_api_key") or os.environ.get("GROQ_API_KEY") or "").strip()
    model = (saved.get("groq_model") or os.environ.get("GROQ_MODEL") or DEFAULT_MODEL).strip()
    klaviyo_api_key = (saved.get("klaviyo_api_key") or os.environ.get("KLAVIYO_API_KEY") or "").strip()
    return {
        "groq_api_key": api_key,
        "groq_model": model or DEFAULT_MODEL,
        "klaviyo_api_key": klaviyo_api_key,
    }


def save_settings(api_key: str | None = None, model: str | None = None, clear_key: bool = False,
                  klaviyo_api_key: str | None = None, clear_klaviyo_key: bool = False) -> dict:
    saved = _read_file()
    if clear_key:
        saved.pop("groq_api_key", None)
    elif api_key:
        saved["groq_api_key"] = api_key.strip()
    if clear_klaviyo_key:
        saved.pop("klaviyo_api_key", None)
    elif klaviyo_api_key:
        saved["klaviyo_api_key"] = klaviyo_api_key.strip()
    if model and model.strip():
        saved["groq_model"] = model.strip()
    SETTINGS_FILE.write_text(json.dumps(saved, indent=2), encoding="utf-8")
    try:
        SETTINGS_FILE.chmod(0o600)
    except OSError:
        pass
    return load_settings()


def mask_key(key: str) -> str:
    if not key:
        return ""
    if len(key) <= 8:
        return "•" * len(key)
    return f"{key[:4]}{'•' * 8}{key[-4:]}"


def test_groq_connection(settings: dict) -> tuple[bool, str]:
    key = settings.get("groq_api_key", "")
    if not key:
        return False, "No API key saved yet."
    try:
        import httpx
    except ImportError:
        return False, "httpx is not installed on the server."
    try:
        response = httpx.get(
            "https://api.groq.com/openai/v1/models",
            headers={"Authorization": f"Bearer {key}"},
            timeout=10.0,
        )
    except Exception as exc:  # network/DNS/timeout
        return False, f"Could not reach Groq: {exc}"
    if response.status_code == 200:
        try:
            ids = [m.get("id") for m in response.json().get("data", []) if isinstance(m, dict)]
        except ValueError:
            ids = []
        model = settings.get("groq_model", "")
        if ids and model and model not in ids:
            return True, f"Key works, but model '{model}' was not in the account's model list."
        return True, "Key works. Groq API is reachable."
    if response.status_code == 401:
        return False, "Groq rejected the API key (401). Check the key and try again."
    return False, f"Groq returned HTTP {response.status_code}."


def test_klaviyo_connection(settings: dict) -> tuple[bool, str]:
    """Read-only Klaviyo connection test (GET /api/accounts/). Never sends email."""
    key = settings.get("klaviyo_api_key", "")
    if not key:
        return False, "No Klaviyo API key saved yet."
    try:
        import httpx
    except ImportError:
        return False, "httpx is not installed on the server."
    headers = {
        "Authorization": f"Klaviyo-API-Key {key}",
        "revision": KLAVIYO_REVISION,
        "accept": "application/json",
    }
    try:
        response = httpx.get(
            "https://a.klaviyo.com/api/accounts/",
            headers=headers,
            timeout=10.0,
        )
    except Exception as exc:  # network/DNS/timeout
        return False, f"Could not reach Klaviyo: {exc}"
    if response.status_code == 200:
        try:
            data = response.json().get("data", [])
        except ValueError:
            data = []
        if isinstance(data, list) and data and isinstance(data[0], dict):
            attrs = data[0].get("attributes") or {}
            contact = attrs.get("contact_information") or {}
            if not isinstance(contact, dict):
                contact = {}
            account_name = (
                contact.get("organization_name")
                or contact.get("company_name")
                or attrs.get("name")
                or ""
            )
            if account_name:
                return True, f"Key works. Connected to Klaviyo account '{account_name}'."
        return True, "Key works. Klaviyo API is reachable."
    if response.status_code == 401:
        return False, "Klaviyo rejected the API key (401). Check the key and try again."
    if response.status_code == 403:
        return False, "Klaviyo accepted the key but denied access (403). Check the key's API scopes/permissions."
    if response.status_code == 429:
        return False, "Klaviyo rate-limited the connection test (429). Try again later."
    return False, f"Klaviyo returned HTTP {response.status_code}."
