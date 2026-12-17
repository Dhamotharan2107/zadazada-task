"""Klaviyo draft creation (template + draft campaign only).

This module can create an email template, a draft campaign aimed at one
existing segment, and assign the template to the campaign's email message. It
deliberately has no function that sends, schedules, activates or publishes
anything: the human requester must still schedule the campaign manually inside
Klaviyo after the final gate.

Payloads below follow the Klaviyo OpenAPI spec pinned to revision
2024-10-15 (https://github.com/klaviyo/openapi, tag 2024-10-15):

- POST /api/templates/      -> attributes: name (required), editor_type
                               (required; "CODE" for raw HTML), html.
- POST /api/campaigns/      -> attributes: name, audiences.included (group
                               ids) and campaign-messages (inline messages,
                               each with channel "email") are all required.
- POST /api/campaign-message-assign-template/
                             -> data: campaign-message id plus a template
                               relationship, which clones the reusable
                               template onto the message.
- POST /api/image-upload/   -> multipart file upload (jpeg/png/gif only,
                               max 5MB) hosting the email's logo and hero
                               images inside Klaviyo's asset library.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

try:
    import httpx
except ImportError:  # pragma: no cover - httpx is a dashboard dependency
    httpx = None

from app.settings_store import KLAVIYO_REVISION

API_BASE = "https://a.klaviyo.com/api"
JSON_API = "application/vnd.api+json"
REQUEST_TIMEOUT = 20.0
UPLOAD_MEDIA_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".gif": "image/gif",
}


class KlaviyoError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 400, details=None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details

    def to_dict(self) -> dict:
        payload = {"code": self.code, "message": self.message}
        if self.details is not None:
            payload["details"] = self.details
        return payload


def _headers(api_key: str) -> dict:
    return {
        "Authorization": f"Klaviyo-API-Key {api_key}",
        "revision": KLAVIYO_REVISION,
        "accept": JSON_API,
        "content-type": JSON_API,
    }


def _post(api_key: str, path: str, payload: dict) -> dict:
    if httpx is None:
        raise KlaviyoError("httpx_missing", "httpx is not installed on the server.", 500)
    try:
        response = httpx.post(
            f"{API_BASE}{path}",
            headers=_headers(api_key),
            content=json.dumps(payload),
            timeout=REQUEST_TIMEOUT,
        )
    except Exception as exc:  # network/DNS/timeout
        raise KlaviyoError("network_error", f"Could not reach Klaviyo: {exc}", 502)
    if response.status_code in (200, 201, 204):
        if response.status_code == 204 or not (response.text or "").strip():
            return {}
        try:
            return response.json()
        except ValueError:
            raise KlaviyoError("invalid_response", "Klaviyo returned a non-JSON response.", 502)
    detail = ""
    try:
        detail = json.dumps(response.json())[:1200]
    except ValueError:
        detail = (response.text or "")[:1200]
    if response.status_code == 401:
        raise KlaviyoError("invalid_api_key", "Klaviyo rejected the API key (401). Check the key and try again.", 502, detail)
    if response.status_code == 403:
        raise KlaviyoError(
            "insufficient_scope",
            "Klaviyo accepted the key but denied access (403). The key needs template and campaign write scopes.",
            502,
            detail,
        )
    if response.status_code == 429:
        raise KlaviyoError("rate_limited", "Klaviyo rate-limited the request (429). Try again later.", 502, detail)
    raise KlaviyoError(
        "api_error",
        f"Klaviyo returned HTTP {response.status_code} while creating the draft.",
        502 if response.status_code >= 500 else 400,
        detail,
    )


def _get(api_key: str, path: str, params: dict | None = None) -> dict:
    if httpx is None:
        raise KlaviyoError("httpx_missing", "httpx is not installed on the server.", 500)
    try:
        response = httpx.get(
            f"{API_BASE}{path}",
            headers=_headers(api_key),
            params=params or {},
            timeout=REQUEST_TIMEOUT,
        )
    except Exception as exc:  # network/DNS/timeout
        raise KlaviyoError("network_error", f"Could not reach Klaviyo: {exc}", 502)
    if response.status_code == 200:
        try:
            return response.json()
        except ValueError:
            raise KlaviyoError("invalid_response", "Klaviyo returned a non-JSON response.", 502)
    if response.status_code == 401:
        raise KlaviyoError("invalid_api_key", "Klaviyo rejected the API key (401). Check the key and try again.", 502)
    if response.status_code == 403:
        raise KlaviyoError(
            "insufficient_scope",
            "Klaviyo accepted the key but denied access (403). The key needs the segments:read scope to list segments.",
            502,
        )
    raise KlaviyoError("api_error", f"Klaviyo returned HTTP {response.status_code} while listing segments.", 502)


def list_segments(api_key: str, max_pages: int = 10) -> list[dict]:
    """List the account's Klaviyo segments (id, name, is_active). Read-only.

    Used only to let the reviewer pick an approved segment on the dashboard;
    it never creates or modifies anything in Klaviyo.
    """
    segments: list[dict] = []
    cursor = ""
    for _ in range(max(1, max_pages)):
        params = {"fields[segment]": "name,is_active", "sort": "name"}
        if cursor:
            params["page[cursor]"] = cursor
        data = _get(api_key, "/segments/", params)
        for entry in data.get("data") or []:
            if not isinstance(entry, dict) or not entry.get("id"):
                continue
            attrs = entry.get("attributes") or {}
            segments.append({
                "id": str(entry["id"]),
                "name": str(attrs.get("name") or "(unnamed segment)"),
                "is_active": bool(attrs.get("is_active", True)),
            })
        cursor = str((data.get("links") or {}).get("next") or "")
        if not cursor:
            break
    return segments


def _error_for_response(response, action: str) -> KlaviyoError | None:
    detail = ""
    try:
        detail = json.dumps(response.json())[:1200]
    except ValueError:
        detail = (response.text or "")[:1200]
    status = response.status_code
    if status == 401:
        return KlaviyoError("invalid_api_key", "Klaviyo rejected the API key (401). Check the key and try again.", 502, detail)
    if status == 403:
        return KlaviyoError(
            "insufficient_scope",
            f"Klaviyo accepted the key but denied access (403) while {action}. Check the key's scopes.",
            502,
            detail,
        )
    if status == 429:
        return KlaviyoError("rate_limited", "Klaviyo rate-limited the request (429). Try again later.", 502, detail)
    if status >= 500:
        return KlaviyoError("api_error", f"Klaviyo returned HTTP {status} while {action}.", 502, detail)
    return KlaviyoError("api_error", f"Klaviyo returned HTTP {status} while {action}.", 400, detail)


def upload_image_bytes(api_key: str, filename: str, content: bytes, media_type: str, name: str) -> dict:
    """Upload one image file to Klaviyo's asset library and host it there.

    Draft content only: uploading an image asset has no send semantics.
    Returns the Klaviyo image id and the hosted image URL to embed in the
    email template HTML.
    """
    if httpx is None:
        raise KlaviyoError("httpx_missing", "httpx is not installed on the server.", 500)
    if len(content) > 5 * 1024 * 1024:
        raise KlaviyoError("image_too_large", f"Image '{filename}' exceeds Klaviyo's 5MB upload limit.", 400)
    headers = {
        "Authorization": f"Klaviyo-API-Key {api_key}",
        "revision": KLAVIYO_REVISION,
        "accept": JSON_API,
    }
    try:
        response = httpx.post(
            f"{API_BASE}/image-upload/",
            headers=headers,
            files={"file": (filename, content, media_type)},
            data={"name": name},
            timeout=REQUEST_TIMEOUT,
        )
    except Exception as exc:
        raise KlaviyoError("network_error", f"Could not reach Klaviyo: {exc}", 502)
    if response.status_code not in (200, 201):
        err = _error_for_response(response, f"uploading image '{filename}'")
        raise err or KlaviyoError("api_error", f"Klaviyo returned HTTP {response.status_code} while uploading '{filename}'.", 400)
    try:
        data = response.json().get("data") or {}
    except ValueError:
        raise KlaviyoError("invalid_response", "Klaviyo returned a non-JSON response while uploading the image.", 502)
    attributes = data.get("attributes") or {}
    url = str(attributes.get("image_url") or "")
    if not url:
        raise KlaviyoError("invalid_response", f"Klaviyo did not return an image URL for '{filename}'.", 502)
    return {"image_id": str(data.get("id") or ""), "url": url, "name": name}


def upload_image_file(api_key: str, path, name: str) -> dict:
    """Upload an image file from disk (jpeg/png/gif) to Klaviyo's library."""
    file_path = Path(path)
    media_type = UPLOAD_MEDIA_TYPES.get(file_path.suffix.lower())
    if media_type is None:
        raise KlaviyoError(
            "unsupported_image_format",
            f"Klaviyo image uploads accept jpeg, png and gif only (got '{file_path.name}').",
            400,
        )
    if not file_path.is_file():
        raise KlaviyoError("image_missing", f"Image file '{file_path.name}' was not found.", 400)
    return upload_image_bytes(api_key, file_path.name, file_path.read_bytes(), media_type, name)


def _first_message_id(campaign_response: dict) -> str:
    relationships = (campaign_response.get("data") or {}).get("relationships") or {}
    messages = ((relationships.get("campaign-messages") or {}).get("data")) or []
    for entry in messages:
        if isinstance(entry, dict) and entry.get("id"):
            return str(entry["id"])
    return ""


def create_template(api_key: str, name: str, html_text: str) -> dict:
    """Create a Klaviyo email template from raw HTML. Draft content only."""
    payload = {
        "data": {
            "type": "template",
            "attributes": {
                "name": name,
                "editor_type": "CODE",
                "html": html_text,
            },
        }
    }
    data = _post(api_key, "/templates/", payload)
    template_id = ""
    try:
        template_id = str(data.get("data", {}).get("id", ""))
    except AttributeError:
        template_id = ""
    return {"template_id": template_id, "name": name, "editor_type": "CODE"}


def assign_template_to_message(api_key: str, message_id: str, template_id: str) -> dict:
    """Clone the reusable template onto the campaign's email message."""
    payload = {
        "data": {
            "type": "campaign-message",
            "id": message_id,
            "relationships": {
                "template": {"data": {"type": "template", "id": template_id}},
            },
        }
    }
    data = _post(api_key, "/campaign-message-assign-template", payload)
    return {"message_id": message_id, "template_id": template_id, "response": data or {"ok": True}}


def create_campaign_draft(api_key: str, name: str, segment_id: str, subject: str = "", preview_text: str = "") -> dict:
    """Create a draft campaign in Klaviyo aimed at one existing segment.

    The campaign carries the approved subject line and preview text on an
    inline email message, so the draft in Klaviyo already has its content
    frame. No send/schedule/activate endpoint is ever called; the campaign
    stays a draft until a person schedules it inside Klaviyo.
    """
    content: dict = {}
    if subject:
        content["subject"] = subject
    if preview_text:
        content["preview_text"] = preview_text
    message_attributes = {
        "channel": "email",
        "label": "Email",
        "render_options": {"add_opt_out_language": True},
    }
    if content:
        message_attributes["content"] = content
    payload = {
        "data": {
            "type": "campaign",
            "attributes": {
                "name": name,
                "audiences": {"included": [segment_id]},
                "campaign-messages": {
                    "data": [
                        {"type": "campaign-message", "attributes": message_attributes}
                    ]
                },
                "send_options": {"use_smart_sending": True},
                "tracking_options": {"is_tracking_opens": True, "is_tracking_clicks": True},
            },
        }
    }
    data = _post(api_key, "/campaigns/", payload)
    campaign_id = ""
    try:
        campaign_id = str(data.get("data", {}).get("id", ""))
    except AttributeError:
        campaign_id = ""
    return {
        "campaign_id": campaign_id,
        "name": name,
        "segment_id": segment_id,
        "message_id": _first_message_id(data),
        "status": "DRAFT",
    }


def _first_text(entries) -> str:
    if isinstance(entries, list):
        for entry in entries:
            if isinstance(entry, dict) and entry.get("text"):
                return str(entry["text"])
    return ""


def push_campaign_draft(api_key: str, draft: dict, html_text: str, segment_id: str | None = None) -> dict:
    """Create the Klaviyo template plus, when a segment id exists, the draft campaign."""
    campaign_name = str(draft.get("campaign_name") or draft.get("campaign_id") or "Vape Bar USA draft").strip()
    subject = _first_text(draft.get("subjects"))
    preview_text = _first_text(draft.get("preview_texts"))
    template = create_template(api_key, f"{campaign_name} — template", html_text)
    result = {
        "created": True,
        "pushed_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "template": template,
        "campaign": None,
        "warnings": [],
    }
    if segment_id:
        campaign = create_campaign_draft(
            api_key, f"{campaign_name} — draft", segment_id,
            subject=subject, preview_text=preview_text,
        )
        if campaign["message_id"] and template["template_id"]:
            try:
                assignment = assign_template_to_message(api_key, campaign["message_id"], template["template_id"])
                campaign["template_assigned"] = bool(assignment)
            except KlaviyoError as err:
                campaign["template_assigned"] = False
                result["warnings"].append(
                    "The campaign message could not be linked to the template automatically "
                    f"({err.message}). Assign the template inside Klaviyo before scheduling."
                )
        else:
            campaign["template_assigned"] = False
            result["warnings"].append(
                "Klaviyo did not return a campaign message id, so the template could not be assigned "
                "automatically. Assign the template inside Klaviyo before scheduling."
            )
        result["campaign"] = campaign
    else:
        result["warnings"].append(
            "No Klaviyo segment id supplied, so only the email template was created. Create the campaign in "
            "Klaviyo from this template and pick the approved segment manually."
        )
    result["warnings"].append(
        "The campaign exists as a draft in Klaviyo with its template, subject line and preview text. A person "
        "still has to review it and schedule it manually inside Klaviyo; this dashboard never sends or "
        "schedules anything."
    )
    return result
