"""Connected pipeline state: AI draft -> automated QA -> human gates -> Klaviyo draft.

The dashboard runs every automatic step itself and stops at the human approval
gates. The Klaviyo step only unlocks when all gates G1-G6 are recorded as
APPROVED for the active draft, a real CAN-SPAM mailing address is supplied and
a Klaviyo API key is configured. Even then the dashboard only creates draft
content in Klaviyo; it never sends or schedules a campaign.
"""

from __future__ import annotations

import html as html_lib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

from app import approvals
from app import ai_workflows
from app.settings_store import load_settings

APP_DIR = Path(__file__).resolve().parent
DASHBOARD_DIR = APP_DIR.parent
KLAVIYO_LOG = DASHBOARD_DIR / "generated/klaviyo_push_log.json"

GATE_ORDER = ["G1", "G2", "G3", "G4", "G5", "G6"]


class PipelineError(Exception):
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


def _generated_dir() -> Path:
    """Resolve the generated-draft directory.

    The main module re-exports GENERATED_DIR and the tests patch that reference,
    so prefer it when present and fall back to the workflows module default.
    """
    try:
        from app import main as main_module
        candidate = getattr(main_module, "GENERATED_DIR", None)
        if candidate is not None:
            return Path(candidate)
    except Exception:  # pragma: no cover - import guard during app start-up
        pass
    return Path(ai_workflows.GENERATED_DIR)


def _iter_draft_files() -> list[Path]:
    base = _generated_dir()
    if not base.exists():
        return []
    return sorted(
        [p for p in base.glob("email_*.json") if p.is_file()],
        key=lambda p: (p.stat().st_mtime, p.name),
        reverse=True,
    )


def latest_email_draft() -> dict | None:
    """Newest generated email draft carrying a draft_id."""
    for path in _iter_draft_files():
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(payload, dict) and payload.get("draft_id"):
            return payload
    return None


def load_draft(draft_id: str) -> dict | None:
    wanted = str(draft_id or "").strip()
    if not wanted:
        return None
    for path in _iter_draft_files():
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(payload, dict) and str(payload.get("draft_id", "")) == wanted:
            return payload
    return None


def _qa_verdict(draft: dict | None) -> dict:
    if not draft:
        return {"status": "PENDING", "blockers": ["No AI-generated draft yet. Run step 1 first."]}
    qa = draft.get("qa") or {}
    blockers: list[str] = []
    passed_all = True
    labels = {
        "campaign_validation": "Campaign inputs",
        "content_compliance": "Compliance scan",
        "fact_consistency": "Fact consistency",
    }
    for key, label in labels.items():
        block = qa.get(key)
        if isinstance(block, dict):
            ok = bool(block.get("passed"))
            passed_all = passed_all and ok
            if not ok:
                blockers.append(f"{label} did not pass. Fix the inputs and generate again.")
        else:
            passed_all = False
            blockers.append(f"{label} result is missing from the draft.")
    warnings = []
    for block in qa.values():
        if isinstance(block, dict):
            warnings.extend(str(w) for w in (block.get("warnings") or []))
    if draft.get("ai_generated") is not True:
        blockers.append("Draft is not marked AI-generated; regenerate it from the pipeline page.")
    status = "DONE" if passed_all and not blockers else "BLOCKED"
    return {"status": status, "blockers": blockers, "warnings": warnings[:8]}


def _address_is_real(address: str) -> bool:
    value = str(address or "").strip()
    if len(value) < 8:
        return False
    upper = value.upper()
    if "PHYSICAL MAILING ADDRESS" in upper or "PLACEHOLDER" in upper or "TBD" in upper or "EXAMPLE" in upper:
        return False
    if re.search(r"[\[\{]", value):
        return False
    return True


def read_push_log(limit: int = 5) -> list[dict]:
    path = KLAVIYO_LOG
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if isinstance(data, list):
        return [entry for entry in data if isinstance(entry, dict)][-limit:][::-1]
    return []


def record_push(entry: dict) -> dict:
    path = KLAVIYO_LOG
    path.parent.mkdir(parents=True, exist_ok=True)
    log: list[dict] = []
    if path.is_file():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(existing, list):
                log = [e for e in existing if isinstance(e, dict)]
        except (OSError, ValueError):
            log = []
    log.append(entry)
    path.write_text(json.dumps(log, indent=2, ensure_ascii=False), encoding="utf-8")
    return entry


def pipeline_state(draft_id: str | None = None) -> dict:
    latest = latest_email_draft()
    active_id = str(draft_id or "").strip() or (str(latest.get("draft_id")) if latest else "")
    draft = load_draft(active_id) if active_id else None
    if draft is None and latest is not None:
        draft = latest
    summary = approvals.approval_summary(draft_id=active_id)
    settings = load_settings()
    has_key = bool(settings.get("klaviyo_api_key"))

    pending_gates = list(summary.get("pending") or [])
    rejected_gates = list(summary.get("rejected") or [])
    qa = _qa_verdict(draft)

    generate_blockers = [] if draft else ["No AI draft yet. Click 'Generate draft + run checks'."]
    approve_blockers = []
    if not draft:
        approve_blockers.append("A draft must exist before gates can be recorded for it.")
    approve_blockers.extend(f"{gate} is still pending." for gate in pending_gates)
    approve_blockers.extend(f"{gate} was REJECTED. Fix the draft, regenerate and record a new decision." for gate in rejected_gates)

    klaviyo_blockers = []
    if not draft:
        klaviyo_blockers.append("No approved draft to push.")
    if pending_gates:
        klaviyo_blockers.append("All human gates G1-G6 must be APPROVED before Klaviyo. Pending: " + ", ".join(pending_gates) + ".")
    if rejected_gates:
        klaviyo_blockers.append("Rejected gates block the Klaviyo step: " + ", ".join(rejected_gates) + ".")
    if not has_key:
        klaviyo_blockers.append("No Klaviyo API key configured. Add one on the Settings page (write scopes for templates/campaigns needed).")

    draft_summary = None
    if draft:
        subjects = draft.get("subjects") or []
        draft_summary = {
            "draft_id": str(draft.get("draft_id", "")),
            "campaign_id": str(draft.get("campaign_id", "")),
            "product": str(draft.get("product", "")),
            "headline": str(draft.get("headline", "")),
            "subject_count": len(subjects),
            "subjects": [str(s.get("text", "")) for s in subjects if isinstance(s, dict)],
            "original_price": draft.get("original_price"),
            "sale_price": draft.get("sale_price"),
            "generated_by": (draft.get("generated_by") or {}).get("model") if isinstance(draft.get("generated_by"), dict) else None,
            "download": draft.get("download"),
        }

    return {
        "auto_send": False,
        "auto_publish": False,
        "draft_id": active_id,
        "draft": draft_summary,
        "klaviyo_configured": has_key,
        "approvals": {
            "gates": summary.get("gates") or [],
            "pending": pending_gates,
            "approved": list(summary.get("approved") or []),
            "rejected": rejected_gates,
            "all_approved": bool(summary.get("all_approved")),
        },
        "push_log": read_push_log(),
        "stages": [
            {"id": "generate", "title": "Generate the draft with AI", "auto": True,
             "status": "DONE" if draft else "PENDING", "blockers": generate_blockers, "warnings": []},
            {"id": "qa", "title": "Run the automated checks", "auto": True,
             "status": qa["status"], "blockers": qa["blockers"], "warnings": qa.get("warnings", [])},
            {"id": "approve", "title": "Human approval gates G1-G6", "auto": False,
             "status": "DONE" if (draft and not pending_gates and not rejected_gates) else ("BLOCKED" if draft else "PENDING"),
             "blockers": approve_blockers, "warnings": []},
            {"id": "klaviyo", "title": "Create the Klaviyo draft", "auto": False,
             "status": "READY" if draft and not klaviyo_blockers else "LOCKED",
             "blockers": klaviyo_blockers, "warnings": []},
        ],
        "note": "Automatic steps run end-to-end. The Klaviyo step stays locked until every human gate is APPROVED; even then the dashboard only creates draft content in Klaviyo and never sends or schedules.",
    }


def build_klaviyo_html(draft: dict, physical_address: str, logo_url: str = "", hero_url: str = "") -> str:
    """Compose a responsive, image-rich, Klaviyo-ready HTML email from the approved draft."""
    address = str(physical_address or "").strip()
    escape = html_lib.escape

    def esc(value) -> str:
        return escape(str(value or ""))

    subjects = draft.get("subjects") or []
    subject_a = esc(subjects[0].get("text", "")) if subjects and isinstance(subjects[0], dict) else ""
    previews = draft.get("preview_texts") or []
    preview = esc(previews[0].get("text", "")) if previews and isinstance(previews[0], dict) else ""
    headline = esc(draft.get("headline"))
    cta = draft.get("cta") or {}
    sections = draft.get("body_sections") or []
    logo_url = str(logo_url or "").strip()
    hero_url = str(hero_url or "").strip()

    original_price = draft.get("original_price")
    sale_price = draft.get("sale_price")
    try:
        original_value = float(original_price)
    except (TypeError, ValueError):
        original_value = None
    try:
        sale_value = float(sale_price)
    except (TypeError, ValueError):
        sale_value = None
    savings = None
    if original_value is not None and sale_value is not None and original_value > sale_value:
        savings = original_value - sale_value

    price_block = ""
    if sale_value is not None:
        price_block = (
            "<p style=\"font-family:Arial,Helvetica,sans-serif;font-size:16px;color:#444;margin:0 0 18px;\">"
        )
        if original_value is not None and original_value > sale_value:
            price_block += (
                "<span style=\"text-decoration:line-through;color:#888;\">$" + f"{original_value:.2f}" + "</span> "
                "<span style=\"display:inline-block;background:#0f6c46;color:#ffffff;font-weight:bold;"
                "font-size:20px;padding:6px 14px;border-radius:8px;margin:0 6px;\">$" + f"{sale_value:.2f}" + "</span>"
            )
            if savings is not None:
                price_block += "<span style=\"color:#0f6c46;font-weight:bold;\">You save $" + f"{savings:.2f}" + "</span>"
        else:
            price_block += "<span style=\"font-weight:bold;font-size:20px;\">$" + f"{sale_value:.2f}" + "</span>"
        price_block += "</p>"

    logo_html = (
        "<img src=\"" + escape(logo_url, quote=True) + "\" alt=\"Vape Bar USA\" width=\"150\" "
        "style=\"display:block;margin:0 auto 4px;border:0;height:auto;\">"
        if logo_url else
        "<span style=\"font-size:20px;letter-spacing:2px;\">VAPE BAR USA</span>"
    )
    hero_html = (
        "<tr><td style=\"padding:0;\"><a href=\"" + escape(str(cta.get("primary_url") or draft.get("product_url") or ""), quote=True) + "\">"
        "<img src=\"" + escape(hero_url, quote=True) + "\" alt=\"" + esc(draft.get("product")) + "\" width=\"600\" "
        "style=\"display:block;width:100%;max-width:600px;height:auto;border:0;border-radius:10px 10px 0 0;\"></a></td></tr>"
        if hero_url else ""
    )

    body_html = []
    for section in sections:
        body_html.append(
            "<h2 style=\"font-family:Arial,Helvetica,sans-serif;font-size:20px;line-height:1.3;"
            "margin:0 0 8px;color:#111;\">" + esc(section.get("heading")) + "</h2>"
            "<p style=\"font-family:Arial,Helvetica,sans-serif;font-size:16px;line-height:1.6;"
            "margin:0 0 20px;color:#222;\">" + esc(section.get("copy")) + "</p>"
        )

    primary_url = str(cta.get("primary_url") or draft.get("product_url") or "")
    secondary_url = str(cta.get("secondary_url") or "")
    buttons = ""
    if primary_url:
        buttons += (
            "<p style=\"margin:0 0 10px;\"><a href=\"" + escape(primary_url, quote=True) + "\" "
            "style=\"display:inline-block;background:#0f6c46;color:#ffffff;font-family:Arial,Helvetica,sans-serif;"
            "font-size:18px;font-weight:bold;padding:16px 34px;border-radius:10px;text-decoration:none;\">"
            + esc(cta.get("primary_label") or "Shop now") + "</a></p>"
        )
    if secondary_url:
        buttons += (
            "<p style=\"margin:0 0 10px;\"><a href=\"" + escape(secondary_url, quote=True) + "\" "
            "style=\"display:inline-block;color:#0f6c46;font-family:Arial,Helvetica,sans-serif;font-size:15px;"
            "text-decoration:underline;\">" + esc(cta.get("secondary_label") or "Browse the collection") + "</a></p>"
        )

    warning = str(draft.get("warning_exact") or
                  "WARNING: This product contains nicotine. Nicotine is an addictive chemical.")

    html_text = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{subject_a}</title>
</head>
<body style="margin:0;padding:0;background:#eef2f0;">
<div style="display:none;max-height:0;overflow:hidden;">{preview}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#eef2f0;">
<tr><td align="center" style="padding:20px 12px;">
<table role="presentation" width="600" cellpadding="0" cellspacing="0" style="max-width:600px;width:100%;background:#ffffff;border-radius:12px;overflow:hidden;box-shadow:0 2px 10px rgba(15,34,30,.12);">
{hero_html}
<tr><td align="center" style="padding:22px 24px 8px;background:#111;color:#ffffff;font-family:Arial,Helvetica,sans-serif;">
{logo_html}
<span style="display:block;font-size:12px;letter-spacing:1px;color:#cfe6da;margin-top:6px;\">21+ ONLY &middot; VAPEBARUSA.COM</span>
</td></tr>
<tr><td style="padding:28px 28px 8px;font-family:Arial,Helvetica,sans-serif;">
<h1 style="font-family:Arial,Helvetica,sans-serif;font-size:26px;line-height:1.25;margin:0 0 12px;color:#0f2d20;\">{headline}</h1>
{price_block}
{''.join(body_html)}
{buttons}
<p style="font-family:Arial,Helvetica,sans-serif;font-size:14px;line-height:1.5;margin:26px 0 0;padding:14px;background:#f4f6f5;border-left:5px solid #0f6c46;border-radius:6px;color:#111;font-weight:bold;\">{escape(warning)}</p>
<p style="font-family:Arial,Helvetica,sans-serif;font-size:12px;line-height:1.6;color:#555;margin:18px 0 0;">
Vape Bar USA &middot; {escape(address)}<br>
21+ only. Shipping restrictions apply. Price shown at checkout; offer valid while supplies last.<br>
You are receiving this email because you opted in at vapebarusa.com.<br>
Unsubscribe: {{% unsubscribe_link %}} &middot; <a href="https://vapebarusa.com/pages/shipping-policy" style="color:#0f6c46;">Shipping Policy</a> &middot; <a href="https://vapebarusa.com/pages/privacy-policy" style="color:#0f6c46;">Privacy Policy</a>
</p>
</td></tr>
</table>
</td></tr>
</table>
</body>
</html>"""
    return html_text


def validate_push_request(draft: dict, summary: dict, address: str) -> None:
    """Blocking validations shared by the API route and the tests."""
    if draft is None:
        raise PipelineError("draft_not_found", "No generated draft exists yet. Run the pipeline first.", 404)
    if not summary.get("all_approved"):
        pending = ", ".join(summary.get("pending") or []) or "some gates"
        raise PipelineError(
            "approval_gates_pending",
            "Klaviyo push is blocked until every human gate G1-G6 is APPROVED. Pending: " + pending + ".",
            409,
            {"pending": summary.get("pending") or [], "rejected": summary.get("rejected") or []},
        )
    if not _address_is_real(address):
        raise PipelineError(
            "invalid_address",
            "Enter the real CAN-SPAM physical mailing address. Placeholders are rejected on purpose.",
            400,
        )
