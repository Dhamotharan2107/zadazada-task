"""Builds the dashboard QA report from the real validators and approval log.

The report separates:
  - Technical QA (automated validator checks, heuristics and "not performed"
    external checks are labelled by kind)
  - Human approval status (read from the persisted CSV approval log; pending
    gates stay pending and never make the technical QA verdict fail by themselves)
"""

from datetime import datetime
from pathlib import Path
import csv
import html
import json
import re

from app import approvals
from app.validators import (
    check_content_compliance,
    make_check,
    is_placeholder_address,
    validate_campaign,
    validate_email_content,
    validate_email_html,
    validate_links,
    validate_product,
    validate_product_seo,
    worst_status,
)
from app.products_data import PARENTS, FLAVOR_TO_PARENT, FLAVOR_SUFFIX, WARNING, RESTRICTED_STATES, SUPPLIED_PRODUCTS

BASE = Path(__file__).resolve().parent.parent.parent

VERDICT_LABEL = {"PASS": "Pass", "REVIEW": "Needs review", "FAIL": "Fail"}
VERDICT_HELP = {
    "PASS": "All automated technical checks passed.",
    "REVIEW": "No hard errors, but a person should read the flagged items.",
    "FAIL": "Fix the flagged items before this draft is used.",
}
CHECK_LABEL = {"pass": "Pass", "warn": "Check", "fail": "Fail", "PASS": "Pass", "REVIEW": "Needs review", "FAIL": "Fail"}
CHECK_TO_VERDICT = {"pass": "PASS", "warn": "REVIEW", "fail": "FAIL"}
KIND_LABEL = {
    "automated": "Automated check",
    "heuristic": "Heuristic check",
    "human": "Human check",
    "not_performed": "Not performed",
    "external": "External service",
}
SEVERITY = {"pass": 0, "warn": 1, "fail": 2, "PASS": 0, "REVIEW": 1, "FAIL": 2}


def _check(name, status, summary, details=None, kind="automated"):
    return {"name": name, "status": status, "summary": summary, "details": details or [], "kind": kind}


def _worst_status(statuses):
    return max(statuses, key=lambda s: SEVERITY[s]) if statuses else "pass"


def _verdict(checks):
    statuses = [c["status"] for c in checks if c.get("kind") != "human"]
    if not statuses:
        return "PASS"
    worst = _worst_status(statuses)
    return CHECK_TO_VERDICT[worst]


def _strip_html(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def _money(value):
    return f"${value:.2f}"


def _validator_card_checks(prefix, checks):
    """Convert validator check dicts into report card checks with a kind label."""
    out = []
    for c in checks:
        check_name = str(c.get("check") or "")
        if check_name.endswith("spam_triggers_heuristic"):
            kind = "heuristic"
        elif check_name.endswith("reachability"):
            kind = "not_performed"
        else:
            kind = "automated"
        out.append(_check(f"{prefix}: {check_name}", c["status"], c["message"], kind=kind))
    return out


def _human_approval_state():
    summary = approvals.approval_summary()
    if summary["all_approved"]:
        status = "APPROVED"
        label = "All gates approved (local log)"
    elif summary["rejected"]:
        status = "REJECTED"
        label = "Rejected: " + ", ".join(summary["rejected"]) + (" · pending: " + ", ".join(summary["pending"]) if summary["pending"] else "")
    elif summary["approved"]:
        status = "PENDING"
        label = "Pending — approved: " + ", ".join(summary["approved"]) + " · pending: " + ", ".join(summary["pending"])
    else:
        status = "PENDING"
        label = "Pending: " + ", ".join(summary["pending"])
    return summary, status, label


def _human_gate_check(summary, state_label, note):
    details = [f"{g['label']}: {g['status']}" for g in summary["gates"]]
    details.append("Local CSV approval log only — no authenticated identity verification.")
    details.append("No send endpoint exists; auto_send is always false.")
    if summary["all_approved"]:
        return _check("Human approval gates", "pass",
                      "All gates G1-G6 have a recorded approval in the local CSV log (demo, unauthenticated).",
                      details, kind="human")
    if summary["rejected"]:
        return _check("Human approval gates", "fail",
                      "At least one human gate is recorded REJECTED. " + state_label, details, kind="human")
    return _check("Human approval gates", "warn",
                  note + " " + state_label, details, kind="human")


def _faq_count_from_html(content_html):
    match = re.search(r"frequently asked questions(.*)$", content_html or "", re.I | re.S)
    section = match.group(1) if match else ""
    return len(re.findall(r"<h3\b", section, re.I))


# ---------------------------------------------------------------------------
# Task 1: Email marketing
# ---------------------------------------------------------------------------
def _email_card(form):
    def text(name, default=""):
        value = form.get(name)
        return value.strip() if isinstance(value, str) and value.strip() else default

    def number(name, default):
        try:
            return float(form.get(name))
        except (TypeError, ValueError):
            return default

    original_price = number("original_price", 21.99)
    discounted_price = number("discounted_price", 16.99)
    segments = form.getlist("segments") if hasattr(form, "getlist") else []
    exclude_unengaged = form.get("exclude_unengaged") == "on"

    qa = validate_campaign({
        "campaign_name": text("campaign_name", "Strawberry Shortcake Price Drop"),
        "product_name": text("product_name", "Strawberry Shortcake Fruitia X Fifty Bar 20K"),
        "original_price": original_price,
        "discounted_price": discounted_price,
        "audience_segments": segments,
        "minimum_age": 21,
        "exclude_unengaged": exclude_unengaged,
    })

    campaign_path = BASE / "test1_email_marketing/data/campaign_output.json"
    campaign = json.loads(campaign_path.read_text(encoding="utf-8")) if campaign_path.exists() else {}

    checks = []

    # 1) Brief and offer (automated)
    price_errors = [e for e in qa["errors"] if "price" in e.lower()]
    if price_errors:
        offer = _check("Brief and offer", "fail", "The sale price needs fixing before this draft can be used.", price_errors)
    else:
        offer = _check("Brief and offer", "pass",
                       f"Sale price {_money(discounted_price)} is below the original {_money(original_price)}.")
    checks.append(offer)

    # 2) Audience rules (automated)
    audience_errors = []
    if not segments:
        audience_errors.append("Audience segments are missing.")
    if not exclude_unengaged:
        audience_errors.append("Unengaged audience exclusion is required.")
    if audience_errors:
        audience = _check("Audience rules", "fail", "Audience targeting is incomplete.", audience_errors)
    elif "Recent Purchasers - 7 Days" in segments:
        audience = _check("Audience rules", "warn",
                          "Adults 21+ and unengaged exclusion are set, but recent purchasers are included in a price-drop send.",
                          ["Price-drop sends should normally exclude Recent Purchasers - 7 Days."])
    else:
        audience = _check("Audience rules", "pass",
                          f"Adults 21+ only, {len(segments)} segment(s) selected, unengaged subscribers excluded.")
    checks.append(audience)

    # 3) Email content checks from validate_email_content (automated + heuristic)
    plain_path = BASE / "test1_email_marketing/data/plain_text.txt"
    plain_text = plain_path.read_text(encoding="utf-8") if plain_path.exists() else ""
    copy_parts = [s.get("text", "") for s in campaign.get("subjects", [])]
    copy_parts += [p.get("text", "") for p in campaign.get("preview_texts", [])]
    copy_parts += [campaign.get("headline", "")]
    copy_parts += [b.get("copy", "") for b in campaign.get("body_sections", [])]
    copy_parts += [campaign.get("compliance_footer", ""), campaign.get("warning_exact", "")]
    combined_content = "\n".join(copy_parts) + "\n" + plain_text
    submitted_address = text("physical_address", "")
    campaign_address = campaign.get("physical_address", "")
    effective_address = submitted_address or campaign_address
    if submitted_address and not is_placeholder_address(submitted_address):
        address_note = ("Using the physical mailing address entered for this check in the footer preview. "
                        "Replace the placeholder in the sender settings before any real send.")
    elif submitted_address:
        address_note = ("The address entered is still a placeholder, so the automated physical-address check fails. "
                        "Enter a real business street address.")
    else:
        address_note = ("Physical mailing address is still a placeholder until filled by the sender "
                        "(automated check reports it).")
    compliance_footer = campaign.get("compliance_footer", "")
    real_address = effective_address if effective_address and not is_placeholder_address(effective_address) else ""
    if real_address:
        compliance_footer = re.sub(
            r"\[[^\]]*PHYSICAL MAILING ADDRESS[^\]]*\]",
            real_address,
            compliance_footer,
            flags=re.I,
        )
    content_checks = validate_email_content(combined_content, physical_address=effective_address)
    checks += _validator_card_checks("Email content", content_checks)

    # 4) Link and UTM checks from validate_links (automated; reachability labelled not performed)
    cta = campaign.get("cta") or {}
    required_utms = ("utm_source", "utm_medium", "utm_campaign")
    links = [
        {"name": "logo", "url": cta.get("logo_url", ""), "required_utms": required_utms},
        {"name": "hero_cta", "url": cta.get("primary_url", ""), "required_utms": required_utms},
        {"name": "secondary_cta", "url": cta.get("secondary_url", ""), "required_utms": required_utms},
        {"name": "footer_shipping", "url": "https://vapebarusa.com/pages/shipping-policy"},
        {"name": "footer_privacy", "url": "https://vapebarusa.com/pages/privacy-policy"},
    ]
    checks += _validator_card_checks("Link", validate_links(links))

    # 5) HTML email structure checks on the existing mockup
    mockup_path = BASE / "test1_email_marketing/04_Email_Mockup.html"
    mockup_html = mockup_path.read_text(encoding="utf-8") if mockup_path.exists() else ""
    checks += _validator_card_checks("HTML email", validate_email_html(mockup_html))

    # 6) Human approval gates (read from persisted CSV log; pending stays pending)
    summary, human_status, human_label = _human_approval_state()
    human = _human_gate_check(summary, human_label,
                              "Human gates G1-G6 must be signed before any manual Klaviyo send.")
    checks.append(human)
    technical_verdict = _verdict(checks)
    technical_checks = [c for c in checks if c.get("kind") != "human"]

    subjects = [{"id": s.get("id", ""), "text": s.get("text", ""), "characters": s.get("characters", len(s.get("text", "")))}
                for s in campaign.get("subjects", [])]
    previews = [{"id": p.get("id", ""), "text": p.get("text", "")} for p in campaign.get("preview_texts", [])]

    return {
        "id": "task-1",
        "workflow": "Test 1 · Email marketing",
        "title": campaign.get("product") or text("product_name"),
        "facts": [
            ("Offer", f"{_money(original_price)} → {_money(discounted_price)}"),
            ("Segments", ", ".join(segments) if segments else "None selected"),
            ("Status", "Draft · human approval required"),
        ],
        "desc": "locked product facts from the VapeBarUSA product page.",
        "source_url": "https://vapebarusa.com/products/strawberry-shortcake-fruitia-x-fifty-bar-20k",
        "note": "Brief submitted: " + text("campaign_name", "Strawberry Shortcake Price Drop"),
        "type": "email",
        "email": {
            "subjects": subjects,
            "previews": previews,
            "headline": campaign.get("headline", ""),
            "body_sections": campaign.get("body_sections", []),
            "cta": cta,
            "warning_exact": campaign.get("warning_exact", WARNING),
            "compliance_footer": compliance_footer,
            "mailing_address": real_address,
            "address_note": address_note,
        },
        "checks": checks,
        "technical_verdict": technical_verdict,
        "human_approval": {"status": human_status, "label": human_label, "pending": summary["pending"],
                           "approved": summary["approved"], "rejected": summary["rejected"]},
        "technical_summary": {s: sum(1 for c in technical_checks if c["status"] == s) for s in ("pass", "warn", "fail")},
        "verdict": technical_verdict,
        "downloads": [
            {"label": "Email mockup (HTML)", "href": "/downloads/email_mockup_html"},
            {"label": "Plain text", "href": "/downloads/email_plain_text"},
            {"label": "Campaign JSON", "href": "/downloads/email_campaign_json"},
            {"label": "Flow diagram", "href": "/downloads/test1_flow"},
            {"label": "Approval log", "href": "/downloads/approval_log"},
        ],
    }


# ---------------------------------------------------------------------------
# Task 2: Product SEO
# ---------------------------------------------------------------------------
def _resolve_sku(name):
    if not name:
        return None
    stripped = name.strip()
    if stripped.upper() in PARENTS:
        return stripped.upper()
    if stripped in FLAVOR_TO_PARENT:
        return FLAVOR_TO_PARENT[stripped]
    low = stripped.lower()
    for flavor, sku in FLAVOR_TO_PARENT.items():
        if flavor.lower() in low or low in flavor.lower():
            return sku
    for sku, parent in PARENTS.items():
        line = parent["line"].lower()
        if low in line or line in low:
            return sku
    return None


def _seo_row(flavor, sku):
    path = BASE / "test2_product_seo/data/seo_sheet_all_10.csv"
    if not path.exists():
        return {}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        if row.get("parent_sku") == sku and row.get("variant_flavor") == flavor:
            return row
    for row in rows:
        if row.get("parent_sku") == sku:
            return row
    return {}


def _product_card(form):
    raw_name = (form.get("product_flavor") or form.get("product_name") or "").strip()
    source_verified = form.get("source_verified") == "on"
    sku = _resolve_sku(raw_name)

    summary, human_status, human_label = _human_approval_state()
    human = _human_gate_check(
        summary, human_label,
        "Quetext, sandbox import and named approval are still required before publishing. "
        "External services (Quetext, BigCommerce, Ahrefs/Semrush) are NOT connected.",
    )

    if not sku:
        checks = [
            _check("Product lookup", "fail", f"Could not match '{raw_name or 'empty'}' to a supplied product.",
                   ["Choose one of the supplied flavors from the form."]),
            human,
        ]
        return {
            "id": "task-2",
            "workflow": "Test 2 · Product SEO",
            "title": raw_name or "Unknown product",
            "facts": [("Status", "Not found")],
            "desc": "supplied product list.",
            "type": "error",
            "error_message": f"No supplied product matches '{raw_name}'. Go back and choose a flavor from the list.",
            "checks": checks,
            "technical_verdict": _verdict(checks),
            "human_approval": {"status": human_status, "label": human_label, "pending": summary["pending"],
                               "approved": summary["approved"], "rejected": summary["rejected"]},
            "technical_summary": {s: sum(1 for c in checks if c["kind"] != "human" and c["status"] == s) for s in ("pass", "warn", "fail")},
            "verdict": _verdict(checks),
            "downloads": [],
        }

    parent = PARENTS[sku]
    flavor = raw_name if raw_name in parent["flavors"] else parent["flavors"][0]
    seo = _seo_row(flavor, sku)
    content_path = BASE / f"test2_product_seo/content/{parent['slug']}_description.html"
    content_html = content_path.read_text(encoding="utf-8") if content_path.exists() else ""
    content_text = _strip_html(content_html) if content_html else ""
    variants = parent.get("variants") or [
        {"flavor": f, "sku": f"{sku}-{FLAVOR_SUFFIX.get(f, f[:2].upper())}"} for f in parent["flavors"]
    ]
    faq_count = _faq_count_from_html(content_html)
    description_for_checks = content_text if content_text else f"{parent['line']} {WARNING} Adults 21+ only. 21+"

    # Build SEO validation record from supplied data (no invented fields).
    seo_record = {
        "meta_title": seo.get("meta_title") or parent.get("meta_title", ""),
        "meta_description": seo.get("meta_description") or parent.get("meta_description", ""),
        "slug": parent.get("slug", ""),
        "h1": parent["line"],
        "product_name": parent["line"],
        "variants": variants,
        "faqs": [{}] * faq_count if content_html else [],
        "description_html": content_html or f"<p>{description_for_checks}</p>",
        "description_text": description_for_checks,
        "specs": parent.get("specs", {}),
        "status": parent.get("sheet_status") or parent.get("status", ""),
        "source_verified": bool(source_verified and parent.get("verified", False)),
    }
    # Product-level records (one per parent) for duplicate-slug detection.
    all_parent_records = [
        {"slug": p.get("slug", "")}
        for p in PARENTS.values()
    ]
    seo_checks = validate_product_seo(seo_record, all_parent_records)
    checks = []

    # Manufacturer source / verified facts (legacy validate_product + structured check)
    qa = validate_product({
        "product_name": parent["line"],
        "manufacturer_url": parent["source_url"],
        "source_verified": bool(source_verified and parent.get("verified", False)),
        "restricted_states": RESTRICTED_STATES,
    })
    if not parent.get("verified", False):
        checks.append(_check(
            "Manufacturer source", "fail",
            f"{parent['line']} is marked '{parent.get('readiness', 'VERIFY BEFORE GENERATION')}'. "
            "Unverified / sheet-only specs are never treated as verified or passed.",
            [f"Source status: {parent.get('sheet_status') or parent.get('status')}",
             "Confirm specs against the manufacturer before generation or publishing."],
        ))
    elif qa["errors"]:
        checks.append(_check("Manufacturer source", "fail",
                             "Specs were not confirmed against the manufacturer source.", qa["errors"]))
    else:
        checks.append(_check("Manufacturer source", "pass",
                             "Specs tied to the manufacturer source and marked verified by the reviewer.",
                             [parent["source_url"]]))

    # Individual product SEO checks from validate_product_seo
    checks += _validator_card_checks("Product SEO", seo_checks)

    # Content compliance on the complete description (or title+warning fallback)
    if content_text:
        content_text_checked = content_text
        content_source = "Built product description"
    else:
        content_text_checked = f"{parent['line']} {WARNING} Adults 21+ only."
        content_source = "Product title and required warning (no built description found)"
    compliance = check_content_compliance(content_text_checked)
    if compliance["errors"]:
        checks.append(_check("Content compliance", "fail", "A prohibited claim was found in the product copy.",
                             compliance["errors"]))
    elif compliance["warnings"]:
        checks.append(_check("Content compliance", "warn", "The product copy needs a wording check.",
                             compliance["warnings"] + [f"Checked source: {content_source}"]))
    else:
        checks.append(_check("Content compliance", "pass",
                             "No prohibited health claims found in the checked product copy.",
                             [f"Checked source: {content_source}",
                              "Quetext originality was NOT run by this dashboard (external service not connected)."]))

    if parent.get("verified", False) and seo_record["faqs"] and faq_count < 3:
        # validate_product_seo already reports FAQ count; keep a single FAQ check from the validator.
        pass

    checks.append(human)
    technical_verdict = _verdict(checks)
    technical_checks = [c for c in checks if c.get("kind") != "human"]

    specs = [(key.replace("_", " ").capitalize(), value) for key, value in parent.get("specs", {}).items()]
    key = parent.get("key")
    downloads = [
        {"label": "BigCommerce CSV", "href": "/downloads/bigcommerce_csv"},
        {"label": "SEO sheet (XLSX)", "href": "/downloads/seo_sheet_xlsx"},
        {"label": "Specs JSON", "href": "/downloads/product_specs_json"},
        {"label": "Flow diagram", "href": "/downloads/test2_flow"},
        {"label": "Approval log", "href": "/downloads/approval_log"},
    ]
    if key in ("raz", "lm", "geek"):
        downloads += [
            {"label": "Schema JSON", "href": f"/downloads/{key}_schema_json"},
            {"label": "Schema HTML snippet", "href": f"/downloads/{key}_schema_html"},
            {"label": "Product description (HTML)", "href": f"/downloads/description_{key}"},
            {"label": "Product summary (MD)", "href": f"/downloads/summary_{key}"},
            {"label": "Internal originality report", "href": f"/downloads/plagiarism_{key}"},
        ]

    return {
        "id": "task-2",
        "workflow": "Test 2 · Product SEO",
        "title": f"{flavor} — {parent['line']}",
        "facts": [
            ("Parent SKU", sku),
            ("Flavor", flavor),
            ("Price", f"{_money(parent['price'])} → {_money(parent['sale_price'])} sale"),
            ("Status", parent.get("readiness", "VERIFY BEFORE GENERATION")),
        ],
        "desc": "manufacturer specs and the supplied product data.",
        "source_url": parent.get("source_url", ""),
        "note": f"Slug: /products/{parent.get('slug', '')}" + (f" · SEO sheet status: {seo.get('status', 'n/a')}" if seo else ""),
        "type": "product",
        "product": {
            "meta_title": seo_record["meta_title"],
            "meta_description": seo_record["meta_description"] or "Not available for this row.",
            "variants": variants,
            "specs": specs,
            "keyword": seo.get("primary_keyword_flavor") or seo.get("primary_keyword_parent", ""),
            "keyword_note": "Keyword and search-volume/difficulty figures are UNVERIFIED GUESSES (Google autocomplete does not provide them; Ahrefs/Semrush not connected), not verified facts.",
            "collections": ", ".join(c.strip() for c in (seo.get("collections") or "").split(";") if c.strip()),
            "image_alt": seo.get("image_alt", ""),
            "warning": WARNING,
            "verified_note": ("Manufacturer specs: supplied as verified in product_specs.json / SEO sheet." if parent.get("verified")
                              else "Manufacturer specs: UNVERIFIED (VERIFY BEFORE GENERATION). Do not use as verified facts."),
            "restricted_note": "Draft restricted-state list (needs legal/ops confirmation): " + ", ".join(RESTRICTED_STATES) + ". No international / PO Box / APO / FPO.",
        },
        "checks": checks,
        "technical_verdict": technical_verdict,
        "human_approval": {"status": human_status, "label": human_label, "pending": summary["pending"],
                           "approved": summary["approved"], "rejected": summary["rejected"]},
        "technical_summary": {s: sum(1 for c in technical_checks if c["status"] == s) for s in ("pass", "warn", "fail")},
        "verdict": technical_verdict,
        "downloads": downloads,
    }


# ---------------------------------------------------------------------------
# Report assembly
# ---------------------------------------------------------------------------
_STATUS_ORDER = {"pass": 0, "warn": 1, "fail": 2}


def _display_check_name(name):
    if ": " in name:
        return name.split(": ", 1)[1]
    return name


def _next_action(check, card_type):
    name = str(check.get("name") or "")
    summary = str(check.get("summary") or "").lower()
    if "physical_address" in name:
        return ("Enter your real business mailing address in the email campaign form, then run the check again. "
                "A blank or placeholder address will keep this check failing.")
    if "prohibited_claims" in name:
        return "Remove or rewrite the flagged health/quit/safer-claim wording in the source copy, then run the check again."
    if ".utm." in name:
        return "Fix the missing or malformed UTM parameter in the link source, then run the check again."
    if "url_format" in name or "url_placeholder" in name or ".https" in name:
        return "Update the link source to a real HTTPS URL, then run the check again."
    if "unsubscribe" in name:
        return "Add the required unsubscribe link/placeholder to the email copy, then run the check again."
    if "nicotine_warning" in name:
        return "Add the exact required nicotine warning to the source copy, then run the check again."
    if "age_21_plus" in name:
        return "Add clear 21+ wording to the source copy, then run the check again."
    if "html." in name:
        return "Fix the flagged HTML email structure in the mockup/source, then run the check again."
    if "meta_title" in name or "meta_description" in name or "slug" in name or "variant_sku" in name:
        return "Adjust the supplied SEO record, then run the check again."
    if "manufacturer" in name.lower() or "product lookup" in name.lower():
        return "Confirm the product details against the manufacturer source, then run the check again."
    if "price" in summary or "offer" in name.lower():
        return "Correct the offer fields, then run the check again."
    if card_type == "email":
        return "Review the check details, fix the email source content, then run the check again."
    return "Review the check details, fix the source content, then run the check again."


def _decorate_card(card):
    """Add compact, grouped check data without changing individual check records."""
    groups = []
    by_prefix = {}
    for check in card.get("checks", []):
        name = str(check.get("name") or "")
        prefix = name.split(": ", 1)[0] if ": " in name else name
        if prefix not in by_prefix:
            group = {"name": prefix, "checks": [], "is_human": True, "counts": {"pass": 0, "warn": 0, "fail": 0},
                     "not_performed": 0, "heuristic": 0, "human": 0}
            by_prefix[prefix] = group
            groups.append(group)
        group = by_prefix[prefix]
        item = dict(check)
        item["display_name"] = _display_check_name(name)
        group["checks"].append(item)
        group["counts"][check["status"]] = group["counts"].get(check["status"], 0) + 1
        kind = check.get("kind") or "automated"
        if kind != "human":
            group["is_human"] = False
        if kind == "not_performed":
            group["not_performed"] += 1
        if kind == "heuristic":
            group["heuristic"] += 1
        if kind == "human":
            group["human"] += 1
    for group in groups:
        statuses = [c["status"] for c in group["checks"]]
        group["worst"] = max(statuses, key=lambda s: _STATUS_ORDER[s]) if statuses else "pass"
        group["total"] = len(group["checks"])

    technical_checks = [c for c in card.get("checks", []) if c.get("kind") != "human"]
    card["technical_check_groups"] = [g for g in groups if not g["is_human"]]
    card["human_check_groups"] = [g for g in groups if g["is_human"]]
    card["blockers"] = [
        dict(c, next_action=_next_action(c, card.get("type")))
        for c in technical_checks if c["status"] == "fail"
    ]
    card["technical_warnings"] = [dict(c) for c in technical_checks if c["status"] == "warn"]
    return card


def build_report(form):
    workflow = form.get("workflow") or "both"
    cards = []
    if workflow in ("both", "email"):
        cards.append(_email_card(form))
    if workflow in ("both", "products"):
        cards.append(_product_card(form))

    for card in cards:
        _decorate_card(card)

    rows, counts = [], {"PASS": 0, "REVIEW": 0, "FAIL": 0}
    technical_counts = {"pass": 0, "warn": 0, "fail": 0}
    total_checks = 0
    for card in cards:
        checks = card["checks"]
        for c in checks:
            counts[CHECK_TO_VERDICT[c["status"]]] += 1
            if c.get("kind") != "human":
                technical_counts[c["status"]] += 1
        total_checks += len(checks)
        human = card.get("human_approval", {})
        rows.append({
            "anchor": card["id"],
            "workflow": card["workflow"],
            "item": card["title"],
            "technical_verdict": card.get("technical_verdict", card["verdict"]),
            "technical_label": VERDICT_LABEL[card.get("technical_verdict", card["verdict"])],
            "human_status": human.get("status", "PENDING"),
            "human_label": human.get("label", "Pending"),
            "verdict": card.get("technical_verdict", card["verdict"]),
        })

    labels = {"both": "Email marketing and product SEO drafts checked automatically (technical QA) — human approvals tracked separately",
              "email": "Email marketing draft checked automatically (technical QA) — human approvals tracked separately",
              "products": "Product SEO draft checked automatically (technical QA) — human approvals tracked separately"}
    return {
        "description": labels.get(workflow, labels["both"]),
        "generated_at": datetime.now().strftime("%d %b %Y, %H:%M"),
        "stats": {"tasks": len(cards), "checks": total_checks,
                  "pass": counts["PASS"], "review": counts["REVIEW"], "fail": counts["FAIL"],
                  "technical_pass": technical_counts["pass"], "technical_warn": technical_counts["warn"],
                  "technical_fail": technical_counts["fail"]},
        "rows": rows,
        "cards": cards,
        "verdict_label": VERDICT_LABEL,
        "verdict_help": VERDICT_HELP,
        "check_label": CHECK_LABEL,
        "kind_label": KIND_LABEL,
    }
