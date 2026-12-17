"""AI-powered generation workflows for Task 1 (email) and Task 2 (product SEO).

These functions build fact-locked briefs from the existing data files, call
ai_client.chat_json with the existing prompt library, validate the AI output
against the locked facts and compliance rules, and return structured draft
records. Nothing is sent, published or auto-approved. No static copy is ever
returned as a fallback when generation fails.
"""

from __future__ import annotations

import csv
import html
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from app import ai_client
from app.ai_client import AIError
from app.products_data import FLAVOR_SUFFIX, RESTRICTED_STATES, WARNING
from app.prompts import EMAIL_COPY_PROMPT, MASTER_SYSTEM, PRODUCT_COPY_PROMPT, PRODUCT_SYSTEM
from app.validators import (
    check_content_compliance,
    validate_campaign,
    validate_product,
    validate_product_content_quality,
    validate_product_seo,
    validate_url,
)

APP_DIR = Path(__file__).resolve().parent
DASHBOARD_DIR = APP_DIR.parent
BASE = DASHBOARD_DIR.parent
GENERATED_DIR = DASHBOARD_DIR / "generated"
TEST1_DIR = BASE / "test1_email_marketing"
TEST2_DIR = BASE / "test2_product_seo"

EMAIL_LOCKED_PRODUCT = "Strawberry Shortcake Fruitia x Fifty Bar 20K Vape"
EMAIL_PRODUCT_ALIASES = (
    "strawberry shortcake",
    "fruitia x fifty bar",
    "fifty bar 20k",
    "fruitia",
)


class WorkflowError(Exception):
    """Structured workflow error returned to API clients."""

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


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _slug(value: str) -> str:
    value = re.sub(r"[^a-z0-9]+", "_", (value or "").lower()).strip("_")
    return value or "draft"


def _save_generated(prefix: str, payload: dict) -> dict:
    GENERATED_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{prefix}_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}.json"
    path = GENERATED_DIR / filename
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"filename": filename, "url": f"/generated/{filename}"}


def _strip_html(value: str) -> str:
    text = re.sub(r"<[^>]+>", " ", value or "")
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def _money(value: float) -> str:
    return f"${value:.2f}"


# =====================================================================
# TASK 1 — Email campaign generation
# =====================================================================
def _load_locked_email_source() -> dict:
    path = TEST1_DIR / "data/campaign_output.json"
    if not path.exists():
        raise WorkflowError("locked_source_missing", "Locked campaign source data is missing.", 500)
    return json.loads(path.read_text(encoding="utf-8"))


def _email_qa_errors(campaign: dict, brief: dict) -> list[str]:
    """Deterministic checks that generated copy matches the locked facts."""
    errors: list[str] = []
    subjects = campaign.get("subjects")
    previews = campaign.get("preview_texts")
    body = campaign.get("body_sections")
    headline = campaign.get("headline") or ""
    cta = campaign.get("cta") or {}

    if not isinstance(subjects, list) or len(subjects) != 2:
        errors.append("Return exactly two subject lines in subjects[].")
    else:
        for s in subjects:
            text = str(s.get("text", "")).strip() if isinstance(s, dict) else str(s).strip()
            if not text:
                errors.append("Each subject line must have non-empty text.")
            elif len(text) > 60:
                errors.append(f"Subject line is {len(text)} chars (max 60): {text!r}")
    if not isinstance(previews, list) or not previews:
        errors.append("Include preview_texts[] with at least one preview text.")
    else:
        for p in previews:
            text = str(p.get("text", "")).strip() if isinstance(p, dict) else str(p).strip()
            if not (40 <= len(text) <= 90):
                errors.append(f"Preview text must be 40-90 chars (got {len(text)}): {text!r}")
    if not headline or not isinstance(headline, str):
        errors.append("headline is required.")
    if not isinstance(body, list) or not body:
        errors.append("body_sections[] must contain at least one {heading, copy} section.")
    else:
        for section in body:
            if not isinstance(section, dict) or not str(section.get("copy", "")).strip():
                errors.append("Each body section needs heading and copy.")
    if not isinstance(cta, dict) or not cta.get("primary_label") or not cta.get("secondary_label"):
        errors.append("cta must include primary_label and secondary_label.")

    parts = [headline, str(cta.get("primary_label", "")), str(cta.get("secondary_label", "")),
             str(campaign.get("compliance_footer", ""))]
    if isinstance(subjects, list):
        parts += [str(s.get("text", "")) if isinstance(s, dict) else str(s) for s in subjects]
    if isinstance(previews, list):
        parts += [str(p.get("text", "")) if isinstance(p, dict) else str(p) for p in previews]
    if isinstance(body, list):
        parts += [str(s.get("copy", "")) if isinstance(s, dict) else "" for s in body]
    full_text = "\n".join(parts)

    # Prohibited claims
    compliance = check_content_compliance(full_text)
    for err in compliance["errors"]:
        errors.append(err)
    if WARNING not in full_text:
        errors.append(f"Exact nicotine warning is required in the body or footer: {WARNING}")
    if "21+" not in full_text and "21 +" not in full_text:
        errors.append("Include the 21+ statement in the compliance footer.")

    # Prices: only the submitted prices and their saving may appear.
    original = brief["original_price"]
    discounted = brief["discounted_price"]
    saving = round(original - discounted, 2)
    allowed_amounts = [original, discounted, saving]
    for match in re.finditer(r"\$\s?(\d[\d,]*(?:\.\d{1,2})?)", full_text):
        raw = match.group(1).replace(",", "")
        try:
            amount = float(raw)
        except ValueError:
            continue
        if not any(abs(amount - allowed) < 0.011 for allowed in allowed_amounts):
            errors.append(
                f"Copy mentions ${amount:.2f}, which is not a locked price "
                f"(allowed: {_money(original)}, {_money(discounted)}, {_money(saving)})."
            )
    if not re.search(rf"\$\s?{discounted:.2f}", full_text):
        errors.append(f"Copy must state the sale price {_money(discounted)}.")
    if not re.search(rf"\$\s?{original:.2f}", full_text):
        errors.append(f"Copy must state the original price {_money(original)}.")

    # Locked specs: every unit-bearing number in copy must match a number in
    # the supplied fact sheet (supports a new fact sheet, not just one product).
    facts = brief["facts_locked"]
    allowed_numbers = _collect_numbers(facts)
    unit_patterns = [
        (r"(\d[\d,]*(?:\.\d+)?)\s*(k)?\s*[- ]?puffs?\b", "puffs", True),
        (r"(\d+(?:\.\d+)?)\s*ml\b", "mL", False),
        (r"(\d[\d,]*)\s*mg\s*/?\s*ml", "mg/mL", False),
        (r"(\d[\d,]*)\s*mah\b", "mAh", False),
        (r"(\d+(?:\.\d+)?)\s*%\s*nicotine|nicotine[^.\d]{0,20}(\d+(?:\.\d+)?)\s*%", "nicotine %", False),
        (r"(\d+(?:\.\d+)?)\s*(?:Ω|ohm\b)", "ohm", False),
        (r"(\d+(?:\.\d+)?)\s*mm\b", "mm", False),
    ]
    for pattern, label, allow_k in unit_patterns:
        for match in re.finditer(pattern, full_text, re.I):
            raw = next((g for g in match.groups() if g), None)
            if raw is None:
                continue
            value = float(raw.replace(",", ""))
            if label == "puffs" and allow_k and len(match.groups()) > 1 and match.group(2):
                value *= 1000
            if not any(abs(value - allowed) < 0.02 for allowed in allowed_numbers):
                allowed_display = ", ".join(f"{n:g}" for n in sorted(allowed_numbers)) or "none"
                errors.append(
                    f"Copy claims {match.group(0)!r} ({label}), which is not in the supplied fact sheet "
                    f"(allowed numeric facts: {allowed_display})."
                )
    return errors


def _collect_numbers(value) -> set[float]:
    """Recursively collect every numeric value from a fact sheet (numbers and strings)."""
    nums: set[float] = set()
    if isinstance(value, bool):
        return nums
    if isinstance(value, (int, float)):
        nums.add(float(value))
    elif isinstance(value, str):
        for m in re.finditer(r"\d[\d,]*(?:\.\d+)?", value):
            try:
                nums.add(float(m.group(0).replace(",", "")))
            except ValueError:
                pass
    elif isinstance(value, dict):
        for v in value.values():
            nums |= _collect_numbers(v)
    elif isinstance(value, (list, tuple)):
        for v in value:
            nums |= _collect_numbers(v)
    return nums


def _email_normalize(campaign: dict, brief: dict, data: dict, meta: dict, qa_input: dict, generated_at: str) -> dict:
    subjects = []
    for i, s in enumerate(campaign.get("subjects", [])[:2]):
        text = str(s.get("text", "")).strip() if isinstance(s, dict) else str(s).strip()
        angle = str(s.get("angle", "")).strip() if isinstance(s, dict) else ""
        subjects.append({"id": chr(65 + i), "text": text, "angle": angle, "characters": len(text)})
    previews = []
    for i, p in enumerate(campaign.get("preview_texts", [])[:2]):
        text = str(p.get("text", "")).strip() if isinstance(p, dict) else str(p).strip()
        previews.append({"id": chr(65 + i), "text": text})

    body_sections = []
    for section in campaign.get("body_sections", []):
        body_sections.append({
            "heading": str(section.get("heading", "")).strip(),
            "copy": str(section.get("copy", "")).strip(),
        })

    links = brief["links"]
    cta = campaign.get("cta") if isinstance(campaign.get("cta"), dict) else {}
    normalized_cta = {
        "primary_label": str(cta.get("primary_label", "")).strip(),
        "primary_url": links["hero_cta"],
        "secondary_label": str(cta.get("secondary_label", "")).strip(),
        "secondary_url": links["secondary_cta"],
    }

    copy_parts = [normalized_cta["primary_label"], normalized_cta["secondary_label"]]
    copy_parts += [s["text"] for s in subjects] + [p["text"] for p in previews]
    copy_parts += [str(campaign.get("headline", ""))]
    copy_parts += [f"{b['heading']} {b['copy']}" for b in body_sections]
    copy_parts += [str(campaign.get("compliance_footer", ""))]
    compliance = check_content_compliance("\n".join(copy_parts))

    result = {
        "draft_id": f"email_{uuid.uuid4().hex[:12]}",
        "campaign_id": brief["campaign_id"],
        "status": "DRAFT_HUMAN_APPROVAL_REQUIRED",
        "ai_generated": True,
        "generated_by": {
            "provider": meta.get("provider", "groq"),
            "model": meta.get("model"),
            "generated_at": generated_at,
            "attempts": meta.get("attempts"),
            "correction_rounds": meta.get("correction_rounds", 0),
            "duration_ms": meta.get("duration_ms"),
            "usage": meta.get("usage"),
            "raw_model_output": meta.get("raw_content"),
        },
        "auto_send": False,
        "human_approval_required": True,
        "brand": brief["brand"],
        "product": brief["product"],
        "product_url": brief["product_url"],
        "original_price": brief["original_price"],
        "sale_price": brief["discounted_price"],
        "savings": round(brief["original_price"] - brief["discounted_price"], 2),
        "savings_percent": round((brief["original_price"] - brief["discounted_price"]) / brief["original_price"] * 100, 2),
        "utm": links,
        "subjects": subjects,
        "preview_texts": previews,
        "headline": str(campaign.get("headline", "")).strip(),
        "body_sections": body_sections,
        "cta": normalized_cta,
        "design_recommendations": campaign.get("design_recommendations", []),
        "alt_text": campaign.get("alt_text", {}),
        "compliance_footer": str(campaign.get("compliance_footer", "")).strip(),
        "warning_exact": WARNING,
        "unsubscribe_tag": "{% unsubscribe_link %}",
        "physical_address": "[PHYSICAL MAILING ADDRESS — REQUIRED BY CAN-SPAM; fill from Klaviyo sender settings before sending]",
        "segment": brief["segment"],
        "send_timing": brief["send_timing"],
        "benchmarks": brief["benchmarks"],
        "facts_snapshot": brief["facts_locked"],
        "flags": list(dict.fromkeys(brief["human_gates"] + [str(f) for f in campaign.get("flags", []) if f])),
        "qa": {
            "campaign_validation": validate_campaign(qa_input),
            "content_compliance": compliance,
            "fact_consistency": {"passed": True, "errors": []},
            "ai_output_reviewed": "Automated checks passed; human must still read the full draft.",
        },
        "human_gates": ["G1 Brief & facts", "G2 Copy", "G3 Design", "G4 Segment & states", "G5 QA sign-off", "G6 Final send"],
        "note": "AI-generated draft. Human approval gates G1-G6 remain mandatory. Nothing is sent automatically.",
    }
    return result


def generate_email_campaign(data: dict) -> dict:
    """Build a fact-locked brief, call the AI model, validate and return a draft.

    Accepts either the original locked Strawberry Shortcake brief (backwards
    compatible) or a new ``fact_sheet`` object:
        fact_sheet: {
          product_name (or product), specs (or facts),
          original_price, discounted_price (or sale_price),
          product_url, restricted_states (list of 2-letter codes),
          optional: collection_url, brand, source, segment_definition,
                    benchmarks, send_timing, illustrative_eligible_estimate
        }
    Prices may also be supplied at the top level. Specs and prices are never
    invented: a fact sheet is required for any product other than the locked one.
    """
    if not isinstance(data, dict):
        raise WorkflowError("invalid_request", "Request body must be a JSON object.")

    raw_fact_sheet = data.get("fact_sheet")
    if raw_fact_sheet is not None and not isinstance(raw_fact_sheet, dict):
        raise WorkflowError("validation_error", "fact_sheet must be a JSON object.", 400)
    fact_sheet = dict(raw_fact_sheet or {})
    using_fact_sheet = bool(fact_sheet)

    def _num(key, required=True):
        value = data.get(key)
        if value in (None, "") and using_fact_sheet:
            if key == "original_price":
                value = fact_sheet.get("original_price", fact_sheet.get("regular_price", fact_sheet.get("price_regular")))
            elif key == "discounted_price":
                value = fact_sheet.get("discounted_price", fact_sheet.get("sale_price", fact_sheet.get("price_sale")))
        if value in (None, ""):
            if required:
                raise WorkflowError("validation_error", f"{key} is required.", 400)
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            raise WorkflowError("validation_error", f"{key} must be a number.", 400)

    original_price = _num("original_price")
    discounted_price = _num("discounted_price")
    campaign_name = str(data.get("campaign_name") or fact_sheet.get("campaign_name") or "").strip()
    product_name = str(
        data.get("product_name") or fact_sheet.get("product_name") or fact_sheet.get("product") or ""
    ).strip()
    segments = data.get("audience_segments")
    if segments is None:
        segments = data.get("segments")
    if segments is None and using_fact_sheet:
        segments = fact_sheet.get("audience_segments", fact_sheet.get("segments"))
    if isinstance(segments, str):
        segments = [s.strip() for s in segments.split(",") if s.strip()]
    if not isinstance(segments, list):
        segments = []
    segments = [str(s).strip() for s in segments if str(s).strip()]
    minimum_age = data.get("minimum_age", 21)
    try:
        minimum_age = int(minimum_age)
    except (TypeError, ValueError):
        minimum_age = 0
    exclude_unengaged = data.get("exclude_unengaged") is True

    if not campaign_name:
        raise WorkflowError("validation_error", "campaign_name is required.", 400)
    if not product_name:
        raise WorkflowError("validation_error", "product_name is required (top level or in fact_sheet).", 400)
    if discounted_price is None or original_price is None:
        raise WorkflowError("validation_error", "original_price and discounted_price are required.", 400)
    if original_price <= 0:
        raise WorkflowError("validation_error", "original_price must be greater than 0.", 400)
    if discounted_price <= 0:
        raise WorkflowError("validation_error", "discounted_price must be greater than 0.", 400)
    if discounted_price >= original_price:
        raise WorkflowError("validation_error", "discounted_price must be lower than original_price.", 400)
    if minimum_age < 21:
        raise WorkflowError("validation_error", "Audience must be restricted to adults 21+.", 400)
    if not segments:
        raise WorkflowError("validation_error", "At least one audience segment is required.", 400)
    if not exclude_unengaged:
        raise WorkflowError("validation_error", "Unengaged audience exclusion is required.", 400)

    source = {} if using_fact_sheet else _load_locked_email_source()
    source_segment = source.get("segment") or {}

    if using_fact_sheet:
        facts = fact_sheet.get("specs")
        if facts is None:
            facts = fact_sheet.get("facts", fact_sheet.get("facts_locked"))
        if not isinstance(facts, dict) or not facts:
            raise WorkflowError(
                "validation_error",
                "fact_sheet.specs must be a non-empty object of product specifications.",
                400,
            )
        facts = dict(facts)
        facts_blob = json.dumps(facts, ensure_ascii=False)
        if re.search(r"\b(VERIFY|TODO|TBD|PLACEHOLDER)\b|\[NEEDS CONFIRMATION\]", facts_blob, re.I):
            raise WorkflowError(
                "validation_error",
                "fact_sheet.specs contains placeholder/VERIFY text. Confirm the facts before generation; specifications are never invented.",
                400,
            )
        product_url = str(fact_sheet.get("product_url") or data.get("product_url") or "").strip()
        if not product_url:
            raise WorkflowError("validation_error", "fact_sheet.product_url is required.", 400)
        url_checks = validate_url(product_url, name="fact_sheet.product_url")
        if any(c["status"] == "fail" for c in url_checks):
            raise WorkflowError(
                "validation_error",
                "fact_sheet.product_url must be a valid HTTPS product URL (not a placeholder).",
                400,
                url_checks,
            )
        collection_url = str(fact_sheet.get("collection_url") or data.get("collection_url") or "https://vapebarusa.com/").strip()
        c_checks = validate_url(collection_url, name="fact_sheet.collection_url")
        if any(c["status"] == "fail" for c in c_checks):
            raise WorkflowError(
                "validation_error",
                "fact_sheet.collection_url must be a valid HTTPS URL (not a placeholder).",
                400,
                c_checks,
            )
        raw_restricted = fact_sheet.get("restricted_states", data.get("restricted_states"))
        if isinstance(raw_restricted, str):
            raw_restricted = [s.strip() for s in raw_restricted.split(",") if s.strip()]
        if not isinstance(raw_restricted, list) or not raw_restricted:
            raise WorkflowError(
                "validation_error",
                "fact_sheet.restricted_states is required (non-empty list of two-letter US state codes).",
                400,
            )
        bad_states = [str(s).strip() for s in raw_restricted if not re.fullmatch(r"[A-Za-z]{2}", str(s).strip())]
        if bad_states:
            raise WorkflowError(
                "validation_error",
                "fact_sheet.restricted_states must contain two-letter state codes; invalid: " + ", ".join(bad_states),
                400,
            )
        restricted_states = list(dict.fromkeys(str(s).strip().upper() for s in raw_restricted))
        brand = str(fact_sheet.get("brand") or "Vape Bar USA").strip()
        facts_source = str(fact_sheet.get("source") or fact_sheet.get("source_url") or "user-supplied fact sheet (human must verify)").strip()
        benchmarks = fact_sheet.get("benchmarks") if isinstance(fact_sheet.get("benchmarks"), dict) else {}
        send_timing = fact_sheet.get("send_timing") if isinstance(fact_sheet.get("send_timing"), dict) else {}
        segment_definition = str(fact_sheet.get("segment_definition") or "").strip() or (
            "age_verified_21=true AND email_consent=true AND country=US AND state NOT IN ["
            + ",".join(restricted_states)
            + "] AND NOT Recent Purchasers-7Days AND selected segments: "
            + "; ".join(segments)
        )
        estimate = fact_sheet.get("illustrative_eligible_estimate")
        segment_note = "Counts (if any) are illustrative assumptions; replace with live Klaviyo counts at G4."
    else:
        if not any(alias in product_name.lower() for alias in EMAIL_PRODUCT_ALIASES):
            raise WorkflowError(
                "unknown_product",
                "No locked fact sheet exists for this product. Supply a fact_sheet (product, specs, prices, "
                "product URL, restricted states) for new products; specifications are never invented.",
                400,
                {"supported_product": EMAIL_LOCKED_PRODUCT},
            )
        facts = dict(source.get("facts_snapshot") or {})
        if not facts:
            raise WorkflowError("locked_source_missing", "Locked product facts are missing from campaign_output.json.", 500)
        product_url = str(source.get("product_url") or "https://vapebarusa.com/products/strawberry-shortcake-fruitia-x-fifty-bar-20k")
        collection_url = "https://vapebarusa.com/collections/fruitia-x-fifty-bar"
        restricted_states = list(RESTRICTED_STATES)
        brand = source.get("brand", "Vape Bar USA")
        facts_source = str(facts.get("source") or "locked campaign_output.json fact snapshot")
        benchmarks = source.get("benchmarks") or {}
        send_timing = source.get("send_timing") or {}
        segment_definition = source_segment.get("definition", "")
        estimate = source_segment.get("illustrative_eligible_estimate")
        segment_note = "Counts are illustrative assumptions; replace with live Klaviyo counts at G4."

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    utm_campaign = f"{_slug(campaign_name)}_{stamp}"
    utm_term = "_".join(_slug(s) for s in segments)
    common = f"utm_source=klaviyo&utm_medium=email&utm_campaign={utm_campaign}"
    separator = "&" if "?" in product_url else "?"
    c_separator = "&" if "?" in collection_url else "?"
    links = {
        "campaign": utm_campaign,
        "logo": f"https://vapebarusa.com/?{common}&utm_content=logo",
        "hero_cta": f"{product_url}{separator}{common}&utm_content=hero_cta&utm_term={utm_term}",
        "secondary_cta": f"{collection_url}{c_separator}{common}&utm_content=secondary_cta&utm_term={utm_term}",
        "footer_shipping": "https://vapebarusa.com/pages/shipping-policy",
        "footer_privacy": "https://vapebarusa.com/pages/privacy-policy",
        "unsubscribe": "{% unsubscribe_link %}",
    }
    savings = round(original_price - discounted_price, 2)
    brief_product = product_name if using_fact_sheet else EMAIL_LOCKED_PRODUCT
    brief = {
        "campaign_name": campaign_name,
        "campaign_id": utm_campaign,
        "brand": brand,
        "product": brief_product,
        "product_url": product_url,
        "original_price": original_price,
        "discounted_price": discounted_price,
        "savings": savings,
        "savings_percent": round(savings / original_price * 100, 1),
        "audience_segments": segments,
        "minimum_age": 21,
        "exclude_unengaged": True,
        "facts_locked": facts,
        "facts_source": facts_source,
        "restricted_states_draft": restricted_states,
        "links": links,
        "send_timing": send_timing,
        "benchmarks": benchmarks,
        "segment": {
            "name": f"{_slug(campaign_name)}_Eligible_21",
            "definition": segment_definition,
            "selected_segments": segments,
            "illustrative_eligible_estimate": estimate,
            "note": segment_note,
        },
        "human_gates": [
            "HUMAN: fill physical CAN-SPAM mailing address",
            "HUMAN: verify supplied fact sheet/specs and prices against the live source",
            "HUMAN: confirm live segment counts",
            "HUMAN: confirm restricted-state list with legal/ops",
            "HUMAN: named approval at G6 before any manual Klaviyo send",
        ],
    }

    qa_input = {
        "campaign_name": campaign_name,
        "product_name": product_name,
        "original_price": original_price,
        "discounted_price": discounted_price,
        "audience_segments": segments,
        "minimum_age": 21,
        "exclude_unengaged": True,
    }
    pre_qa = validate_campaign(qa_input)
    if not pre_qa["passed"]:
        raise WorkflowError("validation_error", "Campaign inputs failed validation.", 400, pre_qa)

    def _validate(candidate: dict) -> None:
        errors = _email_qa_errors(candidate, brief)
        if errors:
            raise ValueError("; ".join(errors[:12]))

    system_prompt = MASTER_SYSTEM + "\n\n" + EMAIL_COPY_PROMPT + """

You are generating an EMAIL CAMPAIGN DRAFT as strict JSON. Use ONLY the supplied BRIEF + FACTS JSON.
Rules:
- Do not invent or change any product specification, price, discount or link. Every spec and price you write must match FACTS_LOCKED / BRIEF exactly.
- The only dollar amounts allowed are original_price, discounted_price and the saving between them.
- Include the exact nicotine warning in a body section and in compliance_footer, and include 21+ in compliance_footer.
- Return JSON with exactly these keys:
  subjects: [{id:"A"|"B", text, angle}] (exactly 2, each <=60 chars, different angles),
  preview_texts: [{id:"A"|"B", text}] (each 40-90 chars),
  headline: string,
  body_sections: [{heading, copy}] (120-220 words total body copy),
  cta: {primary_label, secondary_label},
  design_recommendations: [string],
  alt_text: {logo, hero_image},
  compliance_footer: string,
  flags: [string]
- No health, quit-smoking or safer-than-cigarettes claims. No fake urgency, no ALL CAPS, no "FREE!!!", no "Re:".
- Never claim the email was sent or approved."""

    user_prompt = "BRIEF + FACTS JSON:\n" + json.dumps(brief, indent=2) + "\n\nReturn the JSON object only."

    try:
        campaign, meta = ai_client.chat_json(
            system_prompt,
            user_prompt,
            validator=_validate,
            temperature=0.4,
            max_tokens=6000,
            correction_rounds=2,
        )
    except AIError as exc:
        raise WorkflowError(exc.code, exc.message, _status_for_ai_error(exc), exc.details)

    generated_at = _now_iso()
    result = _email_normalize(campaign, brief, data, meta, qa_input, generated_at)
    saved = _save_generated("email", result)
    result["download"] = saved
    # Persist the download URL inside the saved file as well.
    try:
        (GENERATED_DIR / saved["filename"]).write_text(
            json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    except OSError:
        pass
    return result


def _status_for_ai_error(exc: AIError) -> int:
    if exc.code == "missing_api_key":
        return 503
    if exc.code in ("invalid_api_key", "rate_limited", "upstream_unavailable", "timeout", "network_error"):
        return 502
    if exc.code == "invalid_ai_output":
        return 502
    if exc.code == "api_error":
        return 502 if (exc.status_code or 500) >= 500 else 400
    return 502


# =====================================================================
# TASK 2 — Product content generation
# =====================================================================
def _load_product_data() -> tuple[dict, list[dict]]:
    specs_path = TEST2_DIR / "data/product_specs.json"
    sheet_path = TEST2_DIR / "data/seo_sheet_all_10.csv"
    keyword_path = TEST2_DIR / "data/keyword_research.csv"
    if not specs_path.exists() or not sheet_path.exists():
        raise WorkflowError("locked_source_missing", "Product spec or SEO sheet data is missing.", 500)
    specs = json.loads(specs_path.read_text(encoding="utf-8"))
    with sheet_path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    keywords: list[dict] = []
    if keyword_path.exists():
        with keyword_path.open(encoding="utf-8-sig", newline="") as f:
            keywords = list(csv.DictReader(f))
    return specs, rows, keywords


def _resolve_product(data: dict, specs: dict, rows: list[dict]):
    """Resolve product input to (parent_key, parent, flavor, seo_row)."""
    raw = str(data.get("product_name") or data.get("sku") or data.get("parent_sku") or "").strip()
    parent_sku = str(data.get("parent_sku") or "").strip().upper()
    requested_flavor = str(data.get("flavor") or "").strip()
    parents = specs.get("parents", {})

    parent_key = None
    if parent_sku:
        for key, parent in parents.items():
            if parent.get("parent_sku", "").upper() == parent_sku:
                parent_key = key
                break
    if parent_key is None and raw:
        # Exact SKU (parent or variant) from the SEO sheet
        for row in rows:
            if raw.upper() in (row.get("parent_sku", "").upper(), row.get("variant_sku", "").upper()):
                parent_key = next((k for k, p in parents.items() if p.get("parent_sku", "").upper() == row["parent_sku"].upper()), None)
                if not requested_flavor and row.get("variant_flavor"):
                    requested_flavor = row["variant_flavor"]
                break
    if parent_key is None and raw:
        low = raw.lower()
        # Flavor match (exact first, then substring), only for fully built parents unless parent line matches
        for row in rows:
            flavor = (row.get("variant_flavor") or "").strip()
            if flavor and (flavor.lower() == low or low == row.get("variant_sku", "").lower()):
                parent_key = next((k for k, p in parents.items() if p.get("parent_sku", "").upper() == row["parent_sku"].upper()), None)
                requested_flavor = flavor
                break
    if parent_key is None and raw:
        low = raw.lower()
        for key, parent in parents.items():
            line = parent.get("line", "").lower()
            slug = parent.get("slug", "").lower()
            if low and (low in line or line in low or low == slug or low == parent.get("parent_sku", "").lower()):
                parent_key = key
                break
    if parent_key is None and raw:
        low = raw.lower()
        for row in rows:
            flavor = (row.get("variant_flavor") or "").strip()
            if flavor and (flavor.lower() in low or low in flavor.lower()):
                parent_key = next((k for k, p in parents.items() if p.get("parent_sku", "").upper() == row["parent_sku"].upper()), None)
                requested_flavor = flavor
                break

    if parent_key is None:
        return None, None, requested_flavor, None, raw

    parent = parents[parent_key]
    flavor = requested_flavor
    if not flavor and isinstance(data.get("product_name"), str):
        candidate = data["product_name"].strip()
        if candidate in parent.get("variants", []):
            flavor = candidate
    if not flavor:
        flavor = parent.get("variants", [""])[0]

    seo_row = None
    for row in rows:
        if row.get("parent_sku", "").upper() == parent.get("parent_sku", "").upper() and row.get("variant_flavor") == flavor:
            seo_row = row
            break
    if seo_row is None:
        for row in rows:
            if row.get("parent_sku", "").upper() == parent.get("parent_sku", "").upper():
                seo_row = row
                if not flavor:
                    flavor = row.get("variant_flavor", "")
                break
    return parent_key, parent, flavor, seo_row, raw


def _spec_numbers(text: str) -> set[float]:
    nums: set[float] = set()
    for m in re.finditer(r"\d[\d,]*(?:\.\d+)?", text or ""):
        try:
            nums.add(float(m.group(0).replace(",", "")))
        except ValueError:
            pass
    return nums


def _product_qa_errors(candidate: dict, facts: dict, allowed_prices: list[float]) -> list[str]:
    errors: list[str] = []
    meta_title = str(candidate.get("meta_title") or candidate.get("page_title") or "").strip()
    meta_desc = str(candidate.get("meta_description") or candidate.get("meta_desc") or "").strip()
    description = str(candidate.get("description_html") or candidate.get("description") or "").strip()
    faqs = candidate.get("faqs") or candidate.get("faq")
    image_alt = str(
        candidate.get("image_alt_text") or candidate.get("image_alt") or candidate.get("alt_text") or ""
    ).strip()

    if not meta_title:
        errors.append("meta_title is required.")
    elif len(meta_title) > 60:
        errors.append(f"meta_title is {len(meta_title)} chars (must be <=60).")
    if not meta_desc:
        errors.append("meta_description is required.")
    elif not (140 <= len(meta_desc) <= 160):
        errors.append(f"meta_description is {len(meta_desc)} chars (must be 140-160).")
    if not description:
        errors.append("description_html is required.")
    else:
        words = len(_strip_html(description).split())
        if words < 450:
            errors.append(f"description_html is too short ({words} words; target 550-700).")
        if words > 800:
            errors.append(f"description_html is too long ({words} words; target 550-700).")
    if not isinstance(faqs, list) or not (3 <= len(faqs) <= 5):
        errors.append("faqs must contain 3-5 items.")
    else:
        for i, faq in enumerate(faqs, 1):
            if not isinstance(faq, dict) or not str(faq.get("question") or faq.get("q") or "").strip() or not str(faq.get("answer") or faq.get("a") or "").strip():
                errors.append(f"FAQ #{i} needs a non-empty question and answer.")
    if not image_alt:
        errors.append("image_alt_text is required.")

    # Product content QA: H1, H2 sections, brand phrases, American English and
    # we/you tone (shared with the dashboard product report validator).
    content_record = {
        "product_name": candidate.get("product_name") or facts.get("parent_line") or "",
        "h1": candidate.get("h1") or facts.get("parent_line") or "",
        "description_html": description,
        "description_text": _strip_html(description),
    }
    for quality_check in validate_product_content_quality(content_record):
        if quality_check["status"] == "fail":
            errors.append(quality_check["message"])

    description_text = _strip_html(description)
    faq_text = " ".join(
        f"{f.get('question') or f.get('q') or ''} {f.get('answer') or f.get('a') or ''}"
        for f in faqs if isinstance(f, dict)
    ) if isinstance(faqs, list) else ""
    full_text = "\n".join([meta_title, meta_desc, description_text, faq_text])

    compliance = check_content_compliance(full_text)
    for err in compliance["errors"]:
        errors.append(err)
    if WARNING not in full_text:
        errors.append(f"Exact nicotine warning is required in the description or FAQs: {WARNING}")
    if "21+" not in full_text:
        errors.append("Include the 21+ statement in the description footer.")

    # Dollar amounts must match the supplied regular/sale price.
    for match in re.finditer(r"\$\s?(\d[\d,]*(?:\.\d{1,2})?)", full_text):
        try:
            amount = float(match.group(1).replace(",", ""))
        except ValueError:
            continue
        if not any(abs(amount - price) < 0.011 for price in allowed_prices):
            errors.append(f"Copy mentions ${amount:.2f}, which is not a supplied price.")

    # Manufacturer specs: every unit-bearing number must appear in verified specs.
    spec_text = json.dumps(facts, ensure_ascii=False)
    spec_nums = _spec_numbers(spec_text)
    unit_patterns = [
        (r"(\d[\d,]*(?:\.\d+)?)\s*(k)?\s*[- ]?puffs?\b", "puffs"),
        (r"(\d+(?:\.\d+)?)\s*ml\b", "mL"),
        (r"(\d[\d,]*)\s*mah\b", "mAh"),
        (r"(\d+(?:\.\d+)?)\s*(?:Ω|ohm)", "ohm"),
        (r"(\d+)\s*mg\s*/?\s*ml", "mg/mL"),
        (r"(\d+(?:\.\d+)?)\s*%\s*nicotine|nicotine[^.\d]{0,20}(\d+(?:\.\d+)?)\s*%", "nicotine %"),
        (r"(\d+(?:\.\d+)?)\s*mm\b", "mm"),
    ]
    for pattern, label in unit_patterns:
        for match in re.finditer(pattern, full_text, re.I):
            raw = next((g for g in match.groups() if g), None)
            if raw is None:
                continue
            value = float(raw.replace(",", ""))
            if label == "puffs" and len(match.groups()) > 1 and match.group(2):
                value *= 1000
            if not any(abs(value - allowed) < 0.01 for allowed in spec_nums):
                errors.append(f"Copy cites {match.group(0)!r} ({label}), which is not in the verified manufacturer specs.")
    return errors


def generate_product_content(data: dict) -> dict:
    """Generate product SEO/copy from verified specs. No publishing."""
    if not isinstance(data, dict):
        raise WorkflowError("invalid_request", "Request body must be a JSON object.")
    specs, rows, keywords = _load_product_data()
    parent_key, parent, flavor, seo_row, raw = _resolve_product(data, specs, rows)
    if parent_key is None:
        raise WorkflowError(
            "unknown_product",
            f"Unknown supplied product '{raw or 'empty'}'. Use a supplied flavor, SKU or parent product line.",
            400,
        )

    # Never mark unverified/sheet-only products as verified.
    status = (seo_row or {}).get("status", "")
    specs_dict = parent.get("specs", {})
    spec_blob = json.dumps(specs_dict, ensure_ascii=False)
    if re.search(r"\bVERIFY\b", spec_blob) or (status and not status.upper().startswith("FULLY_COMPLETED")):
        raise WorkflowError(
            "unverified_product",
            f"'{parent.get('line')}' is not verified yet (status: {status or 'specs flagged VERIFY'}). "
            "Confirm the manufacturer specs before generating content; unverified products are never marked as verified.",
            422,
            {"parent_sku": parent.get("parent_sku"), "status": status, "flavor": flavor},
        )
    if data.get("source_verified") is False:
        raise WorkflowError(
            "manufacturer_not_verified",
            "Manufacturer specifications must be marked as verified before AI generation.",
            400,
        )

    variants = []
    for v in parent.get("variants", []):
        variant_row = next((r for r in rows if r.get("parent_sku") == parent.get("parent_sku") and r.get("variant_flavor") == v), None)
        variants.append({
            "flavor": v,
            "sku": (variant_row or {}).get("variant_sku") or f"{parent.get('parent_sku')}-{FLAVOR_SUFFIX.get(v, v[:2].upper())}",
        })
    variant_sku = next((v["sku"] for v in variants if v["flavor"] == flavor), None)

    price_regular = float((seo_row or {}).get("price_regular") or 0) or None
    price_sale = float((seo_row or {}).get("price_sale") or 0) or None
    projected_prices = [p for p in (price_regular, price_sale) if p]
    kw_rows = [
        {
            "keyword": k.get("keyword"),
            "role": k.get("role"),
            "search_volume_unverified_guess_monthly_us": k.get("search_volume_unverified_guess_monthly_us"),
            "keyword_difficulty_unverified_guess_0_100": k.get("keyword_difficulty_unverified_guess_0_100"),
            "source": k.get("source"),
            "note": k.get("note"),
        }
        for k in keywords
        if k.get("supplied_no") == (seo_row or {}).get("supplied_no")
    ]

    verified_facts = {
        "parent_sku": parent.get("parent_sku"),
        "parent_line": parent.get("line"),
        "slug": parent.get("slug"),
        "source_url": parent.get("source_url"),
        "source_note": parent.get("source_note"),
        "manufacturer_specs": specs_dict,
        "variants": [v["flavor"] for v in variants],
        "warnings_required": WARNING,
    }
    estimates = {
        "keyword_estimates": kw_rows,
        "note": "Keyword volumes/difficulty are UNVERIFIED GUESSES (Google autocomplete does not provide them; Ahrefs/Semrush not connected). Do not present them as verified facts in copy.",
    }
    supplied_store_data = {
        "flavor": flavor,
        "variant_sku": variant_sku,
        "supplied_number": (seo_row or {}).get("supplied_no"),
        "price_regular": price_regular,
        "price_sale": price_sale,
        "restricted_states_draft": RESTRICTED_STATES,
        "image_local": (seo_row or {}).get("image_local"),
        "image_source_url": (seo_row or {}).get("image_source_url"),
        "existing_collections": (seo_row or {}).get("collections"),
        "existing_internal_links": (seo_row or {}).get("internal_links"),
        "existing_primary_keyword": (seo_row or {}).get("primary_keyword_flavor") or (seo_row or {}).get("primary_keyword_parent"),
    }
    brief = {
        "verified_facts": verified_facts,
        "estimates_not_for_copy": estimates,
        "supplied_store_data": supplied_store_data,
        "compliance": {
            "warning_exact": WARNING,
            "age": "21+ only; no youth appeal",
            "forbidden": "health/quit-smoking/safer-than-cigarettes claims, fake urgency, guarantees",
            "unknown_spec": "Never invent a spec. If not in verified_facts, omit it.",
        },
    }

    def _validate(candidate: dict) -> None:
        errors = _product_qa_errors(candidate, verified_facts, projected_prices)
        if errors:
            raise ValueError("; ".join(errors[:12]))

    system_prompt = PRODUCT_SYSTEM + "\n\n" + PRODUCT_COPY_PROMPT + """

You are generating PRODUCT CONTENT as strict JSON from the supplied VERIFIED FACTS.
Rules:
- Use ONLY verified_facts.manufacturer_specs. Never invent puffs, mL, nicotine strength, battery, coil, size or features. Omit missing specs rather than guessing.
- estimates_not_for_copy contain UNVERIFIED GUESSES only; never mention or quote search volumes/difficulty.
- Write original copy in American English with a natural "we/you" tone (use both "we/our" and "you/your"). 550-700 words in description_html with at least two clear, unique H2 section headings (h2/h3/p/ul), a specification list, and do not put an H1 in the HTML (the product name is the page H1).
- Mention both brand phrases exactly once and naturally in description_html: "VapeBarUSA.com" and "Vape Online Store".
- Include the exact nicotine warning and an "21+ only" statement in description_html.
- No health, quit-smoking, detox, safer-than-cigarettes or other prohibited claims.
- Return JSON with exactly these keys:
  meta_title (<=60 chars),
  meta_description (140-160 chars),
  description_html (original HTML using h2/h3/p/ul, 550-700 words),
  faqs: [{question, answer}] (3-5 items),
  image_alt_text: string,
  category_recommendations: [string],
  internal_links: [{label, url}] (recommendations only; use supplied collection/product paths),
  flags: [string]
- Do not publish or claim approval. The output is a draft for human review."""

    user_prompt = "VERIFIED FACTS + SUPPLIED DATA:\n" + json.dumps(brief, indent=2) + "\n\nReturn the JSON object only."

    try:
        content, meta = ai_client.chat_json(
            system_prompt,
            user_prompt,
            validator=_validate,
            temperature=0.4,
            max_tokens=7000,
            correction_rounds=2,
        )
    except AIError as exc:
        raise WorkflowError(exc.code, exc.message, _status_for_ai_error(exc), exc.details)

    generated_at = _now_iso()
    meta_title = str(content.get("meta_title") or content.get("page_title") or "").strip()
    meta_description = str(content.get("meta_description") or content.get("meta_desc") or "").strip()
    description_html = str(content.get("description_html") or content.get("description") or "").strip()
    raw_faqs = content.get("faqs") or content.get("faq") or []
    faqs = [
        {"question": str(f.get("question") or f.get("q") or "").strip(),
         "answer": str(f.get("answer") or f.get("a") or "").strip()}
        for f in raw_faqs if isinstance(f, dict)
    ][:5]
    image_alt_text = str(
        content.get("image_alt_text") or content.get("image_alt") or content.get("alt_text") or ""
    ).strip()
    category_recommendations = [str(c).strip() for c in content.get("category_recommendations", []) if str(c).strip()][:10]
    internal_links_raw = content.get("internal_links", [])
    internal_links = []
    for link in internal_links_raw if isinstance(internal_links_raw, list) else []:
        if isinstance(link, dict) and link.get("url"):
            internal_links.append({"label": str(link.get("label", "")).strip(), "url": str(link.get("url")).strip()})
        elif isinstance(link, str) and link.strip():
            internal_links.append({"label": link.strip(), "url": link.strip()})

    description_text = _strip_html(description_html)
    compliance = check_content_compliance("\n".join([meta_title, meta_description, description_text] + [f"{f['question']} {f['answer']}" for f in faqs]))
    product_qa = validate_product({
        "product_name": parent.get("line"),
        "manufacturer_url": parent.get("source_url"),
        "source_verified": True,
        "restricted_states": RESTRICTED_STATES,
        "product_name_hint": flavor,
    })
    product_qa["warnings"] = list(product_qa.get("warnings", [])) + [
        "Human must re-confirm manufacturer specs/source note before go-live.",
        "Quetext originality run (>=95%) required before publishing.",
        "Product Visible=FALSE; no auto-publish endpoint exists.",
    ]
    word_count = len(description_text.split())
    warnings = []
    if not (550 <= word_count <= 700):
        warnings.append(f"Description word count is {word_count} (target 550-700).")
    warnings += [str(f) for f in content.get("flags", []) if f]

    result = {
        "module": "product_seo",
        "status": "DRAFT_HUMAN_APPROVAL_REQUIRED",
        "ai_generated": True,
        "generated_by": {
            "provider": meta.get("provider", "groq"),
            "model": meta.get("model"),
            "generated_at": generated_at,
            "attempts": meta.get("attempts"),
            "correction_rounds": meta.get("correction_rounds", 0),
            "duration_ms": meta.get("duration_ms"),
            "usage": meta.get("usage"),
            "raw_model_output": meta.get("raw_content"),
        },
        "passed": True,
        "human_approval_required": True,
        "auto_publish": False,
        "verified": True,
        "product": {
            "parent_key": parent_key,
            "parent_sku": parent.get("parent_sku"),
            "product_name": parent.get("line"),
            "flavor": flavor,
            "variant_sku": variant_sku,
            "slug": parent.get("slug"),
            "url": f"/products/{parent.get('slug')}",
            "status": "DRAFT_AI_GENERATED — HUMAN REVIEW REQUIRED",
            "source_status": status,
            "source_url": parent.get("source_url"),
            "source_note": parent.get("source_note"),
            "price": price_regular,
            "sale_price": price_sale,
            "verified_specs": specs_dict,
            "variants": variants,
            "specs_verified": True,
            "estimates": estimates,
            "meta_title": meta_title,
            "meta_description": meta_description,
            "description_html": description_html,
            "description_text": description_text,
            "word_count": word_count,
            "faqs": faqs,
            "image_alt_text": image_alt_text,
            "image_local": supplied_store_data["image_local"],
            "category_recommendations": category_recommendations,
            "collections": (seo_row or {}).get("collections", ""),
            "internal_links": internal_links or [
                s.strip() for s in ((seo_row or {}).get("existing_internal_links") or "").split(";") if s.strip()
            ],
            "primary_keyword": supplied_store_data["existing_primary_keyword"],
            "warning": WARNING,
            "restricted_states_draft": RESTRICTED_STATES,
            "bigcommerce_export": {
                "Item Type": "Product",
                "Product Code/SKU": parent.get("parent_sku"),
                "Product Name": parent.get("line"),
                "Options": f"Name=Flavor|Values={', '.join(parent.get('variants', []))}",
                "Price": price_regular,
                "Sale Price": price_sale,
                "Page Title": meta_title,
                "Meta Description": meta_description,
                "Product URL": f"/products/{parent.get('slug')}",
                "Description": description_html,
                "Search Keywords": (seo_row or {}).get("secondary_keywords", ""),
                "Category": "; ".join(category_recommendations) or (seo_row or {}).get("collections", ""),
                "Image URL (Import)": (seo_row or {}).get("image_source_url", ""),
                "Image Description": image_alt_text,
                "Product Visible": "FALSE",
            },
        },
        "qa": {
            "product_validation": product_qa,
            "content_compliance": compliance,
            "fact_consistency": {"passed": True, "errors": [], "verified_specs_only": True},
            "warnings": warnings,
            "quetext": "HUMAN_STEP_REQUIRED — no originality score is generated or faked.",
        },
        "downloads": {
            "bigcommerce_csv": "/downloads/bigcommerce_csv",
            "seo_sheet": "/downloads/seo_sheet_csv",
            "specs_json": "/downloads/product_specs_json",
        },
        "note": "Draft only. Human must confirm VERIFY flags, run Quetext >=95%, sandbox-import, then approve. Product Visible=FALSE.",
    }
    saved = _save_generated("product", result)
    result["download"] = saved
    try:
        (GENERATED_DIR / saved["filename"]).write_text(
            json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    except OSError:
        pass
    return result
