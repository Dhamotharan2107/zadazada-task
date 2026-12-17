"""Validation and QA helpers for the dashboard.

Legacy helpers (`validate_campaign`, `validate_product`,
`check_content_compliance`) keep their original return shapes so existing
callers and the Phase 2 AI workflow continue to work.

P1 adds focused, testable validators that return lists of structured checks:

    {"check": str, "status": "pass" | "warn" | "fail",
     "message": str, "severity": "info" | "warning" | "error"}

Heuristics (spam-trigger scan) are labelled as heuristics and never presented
as guaranteed compliance or deliverability scores. URL reachability is never
reported as passed unless an actual HTTP check was performed; these helpers do
not perform network checks and label reachability as "not performed".
"""

from __future__ import annotations

import html
import re
from urllib.parse import parse_qs, urlparse

PROHIBITED_CLAIMS = [
    r"\bhealthier\b", r"\bhealth benefits?\b", r"\bsafer than cigarettes?\b",
    r"\bquit smoking\b", r"\bsmoking cessation\b", r"\bdetox\b", r"\brisk-free\b",
    r"\btherapeutic\b", r"\bcleanse\b",
]
REQUIRED_WARNING = "WARNING: This product contains nicotine. Nicotine is an addictive chemical."
REQUIRED_UTMS = ("utm_source", "utm_medium", "utm_campaign")
UTM_VALUE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._\-]*$")
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
PLACEHOLDER_URL_TOKENS = (
    "example.com", "example.org", "placeholder", "yourdomain", "your-domain",
    "replace-me", "replace_me", "todo", "tbd", "insert-url", "insert_url", "lorem",
)
PLACEHOLDER_ADDRESS_TOKENS = (
    "physical mailing address", "fill from", "placeholder", "insert address",
    "your address", "add address", "123 main", "street address", "[address", "todo",
)
SPAM_TRIGGER_PHRASES = (
    "free!!!", "free!!", "act now", "limited time only", "buy now", "order now",
    "guaranteed", "100% free", "winner", "congratulations you", "cash bonus",
    "urgent", "risk-free", "no risk", "click here", "all caps", "re:",
)
STATUS_SEVERITY = {"pass": "info", "warn": "warning", "fail": "error"}


# ---------------------------------------------------------------------------
# Structured check helper
# ---------------------------------------------------------------------------
def make_check(check: str, status: str, message: str, severity: str | None = None) -> dict:
    if status not in STATUS_SEVERITY:
        raise ValueError(f"Unsupported check status: {status!r}")
    return {
        "check": check,
        "status": status,
        "message": message,
        "severity": severity or STATUS_SEVERITY[status],
    }


def worst_status(checks) -> str:
    order = {"pass": 0, "warn": 1, "fail": 2}
    statuses = [(c["status"] if isinstance(c, dict) else c) for c in (checks or [])]
    return max(statuses, key=lambda s: order[s], default="pass")


# ---------------------------------------------------------------------------
# Legacy validators (kept for backwards compatibility)
# ---------------------------------------------------------------------------
def validate_campaign(data: dict):
    errors, warnings = [], []
    if data.get("minimum_age", 0) < 21:
        errors.append("Audience must be restricted to adults 21+.")
    if not data.get("audience_segments"):
        errors.append("Audience segments are missing.")
    if data.get("exclude_unengaged") is not True:
        errors.append("Unengaged audience exclusion is required.")
    if data.get("discounted_price", 0) <= 0:
        errors.append("Invalid discounted price.")
    if data.get("discounted_price", 0) > data.get("original_price", 0):
        errors.append("Discounted price exceeds original price.")
    segs = data.get("audience_segments") or []
    if "Recent Purchasers - 7 Days" in segs and data.get("campaign_type", "price_drop") == "price_drop":
        warnings.append("Price-drop sends should normally exclude Recent Purchasers - 7 Days.")
    warnings.append("Verify the required nicotine warning and all applicable marketing rules manually.")
    warnings.append("Confirm audience eligibility and state restrictions before any campaign is approved.")
    warnings.append("Human gates G1-G6 required; auto_send is always False.")
    return {"passed": len(errors) == 0, "errors": errors, "warnings": warnings}


def validate_product(data: dict):
    errors, warnings = [], []
    if not data.get("manufacturer_url"):
        errors.append("Manufacturer source URL missing.")
    if not data.get("source_verified"):
        errors.append("Manufacturer specifications need verification.")
    if not data.get("product_name"):
        errors.append("Product name missing.")
    if not data.get("restricted_states"):
        warnings.append("Shipping restrictions must be researched and verified.")
    warnings.append("Confirm the required nicotine warning, product image rights, price and variant data.")
    warnings.append("Human Quetext run (>=95% originality) required before publish; auto_publish is always False.")
    return {"passed": len(errors) == 0, "errors": errors, "warnings": warnings}


def check_content_compliance(content: str):
    errors, warnings = [], []
    for pattern in PROHIBITED_CLAIMS:
        if re.search(pattern, content, re.IGNORECASE):
            errors.append(f"Potentially prohibited claim detected: {pattern}")
    if content and REQUIRED_WARNING not in content:
        warnings.append("Exact nicotine warning not found in supplied content (required wherever product appears).")
    if content and "21+" not in content:
        warnings.append("21+ statement not found in supplied content.")
    return {"passed": len(errors) == 0, "errors": errors, "warnings": warnings}


# ---------------------------------------------------------------------------
# URL / UTM validation
# ---------------------------------------------------------------------------
def _is_placeholder_url(url: str) -> bool:
    low = (url or "").strip().lower()
    if not low:
        return True
    if any(token in low for token in PLACEHOLDER_URL_TOKENS):
        return True
    if "{{" in low or "}}" in low or "{%" in low or "%}" in low:
        return True
    return False


def validate_url(url: str, *, require_https: bool = True, name: str = "link",
                 placeholder: bool = True) -> list[dict]:
    """Validate one URL's shape. Does not perform a network request."""
    checks: list[dict] = []
    raw = (url or "").strip() if isinstance(url, str) else ""
    if not raw:
        checks.append(make_check(f"{name}.url_format", "fail", "URL is missing."))
        checks.append(make_check(f"{name}.https", "fail", "HTTPS cannot be checked because the URL is missing."))
        checks.append(make_check(f"{name}.reachability", "warn",
                                 "Reachability not checked: no network request was performed."))
        return checks

    if placeholder and _is_placeholder_url(raw):
        checks.append(make_check(f"{name}.url_placeholder", "fail",
                                 f"URL looks like a placeholder and must be replaced: {raw}"))

    parsed = urlparse(raw)
    fmt_ok = parsed.scheme in ("http", "https") and bool(parsed.netloc) and (
        "." in parsed.netloc.split(":")[0] or parsed.netloc.startswith("localhost")
    ) and not any(ch.isspace() for ch in raw)
    if fmt_ok:
        checks.append(make_check(f"{name}.url_format", "pass", f"URL format is valid: {raw}"))
    else:
        checks.append(make_check(f"{name}.url_format", "fail", f"URL is malformed: {raw}"))

    if parsed.scheme == "https" and fmt_ok:
        checks.append(make_check(f"{name}.https", "pass", "URL uses HTTPS."))
    elif parsed.scheme == "http" and fmt_ok:
        checks.append(make_check(f"{name}.https", "fail" if require_https else "warn",
                                 "URL uses plain HTTP; production-facing links require HTTPS."))
    else:
        checks.append(make_check(f"{name}.https", "fail", "URL must use HTTPS."))

    checks.append(make_check(f"{name}.reachability", "warn",
                             "Reachability not checked: no network request was performed; this is not a guarantee that the URL is live."))
    return checks


def validate_utm(url: str, *, required: tuple[str, ...] = REQUIRED_UTMS,
                 name: str = "link") -> list[dict]:
    """Validate required UTM parameters exist and are well-formed."""
    checks: list[dict] = []
    raw = (url or "").strip() if isinstance(url, str) else ""
    parsed = urlparse(raw)
    query = parse_qs(parsed.query, keep_blank_values=True)
    for param in required:
        values = query.get(param)
        if not values:
            checks.append(make_check(f"{name}.utm.{param}", "fail",
                                     f"Required UTM parameter '{param}' is missing."))
            continue
        value = (values[0] or "").strip()
        if not value or not UTM_VALUE_RE.match(value):
            checks.append(make_check(f"{name}.utm.{param}", "fail",
                                     f"UTM parameter '{param}' is malformed: {value!r}."))
        else:
            checks.append(make_check(f"{name}.utm.{param}", "pass",
                                     f"UTM parameter '{param}' is valid: {value}."))
    return checks


def validate_link(url: str, *, name: str = "link", require_https: bool = True,
                  required_utms: tuple[str, ...] = ()) -> list[dict]:
    checks = validate_url(url, require_https=require_https, name=name)
    if required_utms:
        checks += validate_utm(url, required=required_utms, name=name)
    return checks


def validate_links(links: list[dict]) -> list[dict]:
    """Validate a list of {name, url, required_utms?, require_https?} dicts."""
    checks: list[dict] = []
    for link in links or []:
        if not isinstance(link, dict):
            continue
        checks += validate_link(
            str(link.get("url") or ""),
            name=str(link.get("name") or "link"),
            require_https=bool(link.get("require_https", True)),
            required_utms=tuple(link.get("required_utms") or ()),
        )
    return checks


# ---------------------------------------------------------------------------
# Email content / HTML checks
# ---------------------------------------------------------------------------
def is_placeholder_address(address: str | None) -> bool:
    low = (address or "").strip().lower()
    if not low:
        return True
    return any(token in low for token in PLACEHOLDER_ADDRESS_TOKENS)


def check_spam_triggers(content: str) -> list[dict]:
    """Heuristic phrase scan only — not a spam score or deliverability test."""
    text = (content or "")
    low = text.lower()
    found = [phrase for phrase in SPAM_TRIGGER_PHRASES if phrase in low]
    checks: list[dict] = []
    # ALL CAPS word check (ignoring short acronyms and the required warning line).
    stripped = text.replace(REQUIRED_WARNING, " ")
    stripped = re.sub(r"\[[^\]]+\]", " ", stripped)
    caps_words = [w for w in re.findall(r"\b[A-Z]{5,}\b", stripped) if w not in ("WARNING",)]
    if caps_words:
        found.append("ALL-CAPS words: " + ", ".join(sorted(set(caps_words))[:5]))
    if found:
        checks.append(make_check(
            "email.spam_triggers_heuristic", "warn",
            "Heuristic spam-trigger phrases found (not a spam score; no deliverability test was run): "
            + "; ".join(found),
        ))
    else:
        checks.append(make_check(
            "email.spam_triggers_heuristic", "pass",
            "Heuristic spam-trigger phrase scan found none of the listed phrases. This is not a spam score or inbox-placement guarantee.",
        ))
    return checks


def validate_email_content(content: str, *, physical_address: str | None = None) -> list[dict]:
    """Automated email content checks. Content may be plain text or HTML."""
    text = html.unescape(re.sub(r"<[^>]+>", " ", content or ""))
    checks: list[dict] = []

    address_value = physical_address if physical_address is not None else ""
    # If no explicit address argument, look for a mailing-address line in the content.
    if physical_address is None:
        match = re.search(r"(?:mailing address|physical address|address)\s*[:\-]\s*([^\n<]{3,120})", text, re.I)
        if match:
            address_value = match.group(1).strip()
        else:
            street = re.search(
                r"([A-Za-z0-9][A-Za-z0-9 .,'\-]{4,120}\b(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Drive|Dr|Lane|Ln|Way|Suite|Ste)\b\.?[^\n<]{0,60})",
                text, re.I,
            )
            address_value = street.group(1).strip() if street else ""
    placeholder = is_placeholder_address(address_value)
    if physical_address is not None and is_placeholder_address(physical_address):
        placeholder = True
    if placeholder:
        checks.append(make_check(
            "email.physical_address", "fail",
            "Physical mailing address is missing or still a placeholder (required by CAN-SPAM before sending).",
        ))
    else:
        checks.append(make_check("email.physical_address", "pass",
                                 "A non-placeholder physical mailing address is present."))

    if re.search(r"\{%\s*unsubscribe_link\s*%\}|\{\{\s*unsubscribe[^}]*\}\}|\*\|UNSUBSCRIBE\*\|", content or "", re.I):
        checks.append(make_check("email.unsubscribe", "pass",
                                 "Unsubscribe placeholder/link is present."))
    else:
        checks.append(make_check("email.unsubscribe", "fail",
                                 "Required unsubscribe placeholder (e.g. {% unsubscribe_link %}) is missing."))

    if REQUIRED_WARNING in (content or ""):
        checks.append(make_check("email.nicotine_warning", "pass",
                                 "Exact required nicotine warning is present."))
    else:
        checks.append(make_check("email.nicotine_warning", "fail",
                                 f"Exact required nicotine warning is missing: {REQUIRED_WARNING}"))

    if re.search(r"21\s*\+|21\s+and\s+over|21\s+or\s+older|at\s+least\s+21", text, re.I):
        checks.append(make_check("email.age_21_plus", "pass", "21+ wording is present."))
    else:
        checks.append(make_check("email.age_21_plus", "fail", "Required 21+ wording is missing."))

    claim_errors = [e for e in check_content_compliance(content or "")["errors"] if "prohibited claim" in e.lower()]
    if claim_errors:
        checks.append(make_check("email.prohibited_claims", "fail",
                                 "Prohibited health/unsupported claim wording detected: " + "; ".join(claim_errors)))
    else:
        checks.append(make_check("email.prohibited_claims", "pass",
                                 "No prohibited health/quit/safer-claim blocklist phrases found."))

    checks += check_spam_triggers(content or "")
    return checks


def validate_email_html(html_text: str) -> list[dict]:
    """Basic structural checks on the rendered email HTML."""
    source = html_text or ""
    checks: list[dict] = []

    viewport = re.search(r"<meta[^>]+name\s*=\s*[\"']?viewport[\"']?", source, re.I)
    checks.append(make_check("html.viewport", "pass" if viewport else "fail",
                             "Viewport meta tag is present." if viewport else "Viewport meta tag is missing."))

    media = re.search(r"@media[^{]*\(", source, re.I)
    checks.append(make_check("html.responsive_media_query", "pass" if media else "fail",
                             "Responsive @media query is present." if media else "Responsive @media query is missing."))

    images = re.findall(r"<img\b[^>]*>", source, re.I)
    if not images:
        checks.append(make_check("html.image_alt", "fail", "No <img> elements found; image alt text cannot be verified."))
        checks.append(make_check("html.image_src", "fail", "No <img> elements found; image sources cannot be verified."))
    else:
        missing_alt = []
        for idx, tag in enumerate(images, 1):
            alt_match = re.search(r"\balt\s*=\s*([\"'])(.*?)\1", tag, re.I | re.S)
            if not alt_match or not alt_match.group(2).strip():
                missing_alt.append(f"Image #{idx}")
        if missing_alt:
            checks.append(make_check("html.image_alt", "fail",
                                     "Image(s) missing non-empty alt attribute: " + ", ".join(missing_alt)))
        else:
            checks.append(make_check("html.image_alt", "pass",
                                     f"All {len(images)} image(s) have non-empty alt text."))

        missing_src = []
        placeholder_src = []
        for idx, tag in enumerate(images, 1):
            src_match = re.search(r"\bsrc\s*=\s*([\"'])(.*?)\1", tag, re.I | re.S)
            src = src_match.group(2).strip() if src_match else ""
            if not src:
                missing_src.append(f"Image #{idx}")
            elif _is_placeholder_url(src) and not src.startswith(("assets/", "/email-assets/")):
                placeholder_src.append(f"Image #{idx}: {src}")
        if missing_src:
            checks.append(make_check("html.image_src", "fail",
                                     "Image(s) missing src attribute: " + ", ".join(missing_src)))
        elif placeholder_src:
            checks.append(make_check("html.image_src", "fail",
                                     "Image(s) use placeholder sources: " + ", ".join(placeholder_src)))
        else:
            checks.append(make_check("html.image_src", "pass",
                                     f"All {len(images)} image(s) have a source reference."))

    # CTA: an anchor linking to a product/collection/http(s) page that is not unsubscribe/preferences/footer policy.
    cta_found = False
    for href_match in re.finditer(r"<a\b[^>]*href\s*=\s*([\"'])(.*?)\1", source, re.I | re.S):
        href = href_match.group(2).strip()
        low = href.lower()
        if not href or low.startswith(("{%", "{{", "#", "mailto:", "tel:")):
            continue
        if "unsubscribe" in low or "manage_preferences" in low or "privacy-policy" in low or "shipping-policy" in low:
            continue
        if low.startswith("http://") or low.startswith("https://") or low.startswith("/"):
            cta_found = True
            break
    checks.append(make_check("html.cta_link", "pass" if cta_found else "fail",
                             "A CTA link is present." if cta_found else "No CTA link was found in the HTML."))

    has_table = bool(re.search(r"<table\b", source, re.I))
    checks.append(make_check("html.table_layout", "pass" if has_table else "fail",
                             "Table-based email layout is present." if has_table else "No table-based email layout found."))
    return checks


# ---------------------------------------------------------------------------
# Product SEO validation
# ---------------------------------------------------------------------------
BRITISH_SPELLING_RE = re.compile(
    r"\b(flavour(?:s|ed|ing|ful)?|colour(?:s|ed|ing|ful)?|centre(?:s|d)?|"
    r"personalised|personalise|organis(?:e|ed|es|ing|ation)|favourite(?:s)?|"
    r"litre(?:s)?|millilitre(?:s)?|optimis(?:e|ed|es|ing)|analys(?:e|ed|es|ing)|"
    r"licence|defence|behaviour(?:s)?|recognis(?:e|ed|es|ing)|realis(?:e|ed|es|ing))\b",
    re.I,
)


def _product_plain_text(rec: dict) -> str:
    """Return plain text for copy checks, preferring supplied description_text."""
    description = rec.get("description_text")
    if description is None:
        description = rec.get("description")
    if description is None:
        description = rec.get("description_html") or ""
    return html.unescape(re.sub(r"<[^>]+>", " ", str(description or "")))


def validate_product_content_quality(record: dict) -> list[dict]:
    """Checks requested for product copy: H1, H2s, identity/tone and brand phrases.

    These are deterministic text heuristics (not a semantic review or a Google score).
    """
    rec = record or {}
    checks: list[dict] = []
    html_source = str(rec.get("description_html") or "")
    plain = _product_plain_text(rec)
    plain_norm = re.sub(r"\s+", " ", plain).strip()

    # H1: either an <h1> in the description or a supplied product name/H1
    # (BigCommerce renders the product name as the page H1).
    h1_tags = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t))).strip()
               for t in re.findall(r"<h1\b[^>]*>(.*?)</h1>", html_source, re.I | re.S)]
    provided_h1 = str(rec.get("h1") or rec.get("product_name") or "").strip()
    if len(h1_tags) > 1:
        checks.append(make_check("product.h1", "fail",
                                 f"Description contains {len(h1_tags)} H1 headings; keep one page H1."))
    elif h1_tags and h1_tags[0]:
        if provided_h1 and provided_h1.lower() != h1_tags[0].lower():
            checks.append(make_check("product.h1", "warn",
                                     f"Description H1 '{h1_tags[0]}' differs from supplied product name '{provided_h1}'."))
        else:
            checks.append(make_check("product.h1", "pass", f"H1 is present: {h1_tags[0]}"))
    elif provided_h1:
        checks.append(make_check("product.h1", "pass",
                                 f"H1 is supplied as the product name (rendered by the product template): {provided_h1}"))
    else:
        checks.append(make_check("product.h1", "fail",
                                 "No H1 found in the description and no product name/H1 field was supplied."))

    # H2s: at least two non-empty, unique section headings.
    h2_tags = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t))).strip()
               for t in re.findall(r"<h2\b[^>]*>(.*?)</h2>", html_source, re.I | re.S)]
    if len(h2_tags) < 2:
        checks.append(make_check("product.h2", "fail",
                                 f"Description has {len(h2_tags)} H2 heading(s); expected at least 2 clear H2 sections."))
    elif any(not h for h in h2_tags):
        checks.append(make_check("product.h2", "fail", "Description contains an empty H2 heading."))
    elif len({h.lower() for h in h2_tags}) != len(h2_tags):
        checks.append(make_check("product.h2", "fail", "Description contains duplicate H2 headings."))
    else:
        checks.append(make_check("product.h2", "pass",
                                 f"Description has {len(h2_tags)} unique H2 headings: " + " | ".join(h2_tags[:6])))

    # Brand phrases required by the brief, each appearing naturally.
    for check_name, phrase in (("product.brand_vapebarusa", "VapeBarUSA.com"),
                               ("product.brand_vape_online_store", "Vape Online Store")):
        if phrase in plain:
            checks.append(make_check(check_name, "pass", f"Required brand phrase is present: {phrase}"))
        else:
            checks.append(make_check(check_name, "fail", f"Required brand phrase is missing: {phrase}"))

    # American English heuristic (British spellings are flagged for correction).
    british = sorted({m.group(0) for m in BRITISH_SPELLING_RE.finditer(plain)})
    if british:
        checks.append(make_check("product.american_english", "fail",
                                 "Possible British spelling(s) found; use American English: " + ", ".join(british)))
    else:
        checks.append(make_check("product.american_english", "pass",
                                 "No listed British spellings found (heuristic scan; not a full language check)."))

    # "we/you" tone heuristic: both first-person plural and second-person wording.
    has_we = bool(re.search(r"\b(we|our|us)\b", plain_norm, re.I))
    has_you = bool(re.search(r"\b(you|your|you're|you'll|you've)\b", plain_norm, re.I))
    if has_we and has_you:
        checks.append(make_check("product.we_you_tone", "pass",
                                 "Copy uses both 'we/our' and 'you/your' wording (we/you tone heuristic)."))
    else:
        missing = []
        if not has_we:
            missing.append("we/our")
        if not has_you:
            missing.append("you/your")
        checks.append(make_check("product.we_you_tone", "fail",
                                 "Copy is missing expected we/you tone wording: " + ", ".join(missing)))
    return checks


def validate_product_seo(record: dict, all_records: list[dict] | None = None,
                         description_text: str | None = None) -> list[dict]:
    """Validate product SEO fields, variants, FAQs, warnings and verification.

    record keys (all optional, checked when supplied):
      meta_title, meta_description, slug, variants (list of {sku} or str),
      faqs (list), description_html / description_text / description,
      source_verified (bool), specs (dict), status (str), variant_skus (list[str])
    """
    checks: list[dict] = []
    rec = record or {}

    meta_title = str(rec.get("meta_title") or "").strip()
    title_len = len(meta_title)
    if not meta_title:
        checks.append(make_check("product.meta_title", "fail", "Meta title is missing."))
    elif title_len > 60:
        checks.append(make_check("product.meta_title", "fail",
                                 f"Meta title is {title_len} characters (maximum 60)."))
    elif title_len < 42:
        checks.append(make_check("product.meta_title", "warn",
                                 f"Meta title is {title_len} characters (target 42-60)."))
    else:
        checks.append(make_check("product.meta_title", "pass",
                                 f"Meta title is {title_len} characters (target 42-60)."))

    meta_desc = str(rec.get("meta_description") or "").strip()
    desc_len = len(meta_desc)
    if not meta_desc:
        checks.append(make_check("product.meta_description", "fail", "Meta description is missing."))
    elif desc_len > 160:
        checks.append(make_check("product.meta_description", "fail",
                                 f"Meta description is {desc_len} characters (maximum 160)."))
    elif desc_len < 140:
        checks.append(make_check("product.meta_description", "warn",
                                 f"Meta description is {desc_len} characters (target 140-160)."))
    else:
        checks.append(make_check("product.meta_description", "pass",
                                 f"Meta description is {desc_len} characters (target 140-160)."))

    slug = str(rec.get("slug") or "").strip()
    if not slug or not SLUG_RE.match(slug):
        checks.append(make_check("product.slug_format", "fail",
                                 f"URL slug is missing or invalid (lowercase letters, digits and single hyphens only): {slug!r}"))
    else:
        checks.append(make_check("product.slug_format", "pass", f"URL slug format is valid: {slug}"))

    others = all_records if all_records is not None else []
    other_slugs = []
    for other in others:
        if not isinstance(other, dict):
            continue
        oslug = str(other.get("slug") or "").strip()
        if oslug:
            other_slugs.append(oslug)
    if slug and other_slugs:
        counts = {}
        for s in other_slugs:
            counts[s] = counts.get(s, 0) + 1
        dupes = sorted(s for s, n in counts.items() if n > 1)
        if slug in dupes:
            checks.append(make_check("product.slug_duplicate", "fail",
                                     f"Slug '{slug}' is duplicated across {counts[slug]} supplied records."))
        elif dupes:
            checks.append(make_check("product.slug_duplicate", "warn",
                                     "Duplicate slug(s) detected in supplied records: " + ", ".join(dupes)))
        else:
            checks.append(make_check("product.slug_duplicate", "pass", f"No duplicate slug detected for '{slug}'."))
    elif slug:
        checks.append(make_check("product.slug_duplicate", "pass", "No duplicate slug detected."))

    # Variant SKUs: record.variants or record.variant_skus; optional global uniqueness.
    skus: list[str] = []
    for v in rec.get("variants") or []:
        if isinstance(v, dict):
            sku = str(v.get("sku") or "").strip()
            if sku:
                skus.append(sku)
        elif isinstance(v, str) and v.strip():
            skus.append(v.strip())
    skus += [str(s).strip() for s in (rec.get("variant_skus") or []) if str(s).strip()]
    if skus:
        seen, dupes = set(), []
        for sku in skus:
            if sku in seen and sku not in dupes:
                dupes.append(sku)
            seen.add(sku)
        if dupes:
            checks.append(make_check("product.variant_sku_duplicate", "fail",
                                     "Duplicate variant SKU(s) detected: " + ", ".join(dupes)))
        else:
            checks.append(make_check("product.variant_sku_duplicate", "pass",
                                     f"All {len(skus)} variant SKU(s) are unique."))
    if all_records:
        all_skus = []
        for other in all_records:
            if isinstance(other, dict) and other.get("variant_sku"):
                all_skus.append(str(other["variant_sku"]).strip())
        if all_skus:
            dupes = sorted({s for s in all_skus if all_skus.count(s) > 1})
            if dupes:
                checks.append(make_check("product.global_variant_sku_duplicate", "fail",
                                         "Duplicate variant SKU(s) across supplied rows: " + ", ".join(dupes)))
            else:
                checks.append(make_check("product.global_variant_sku_duplicate", "pass",
                                         f"All {len(all_skus)} supplied variant SKUs are unique."))

    if "faqs" in rec:
        faqs = rec.get("faqs")
        if not isinstance(faqs, list) or not (3 <= len(faqs) <= 5):
            count = len(faqs) if isinstance(faqs, list) else 0
            checks.append(make_check("product.faq_count", "fail",
                                     f"FAQ count is {count}; expected 3-5."))
        else:
            checks.append(make_check("product.faq_count", "pass", f"FAQ count is {len(faqs)} (expected 3-5)."))

    description = description_text
    if description is None:
        description = rec.get("description_text")
    if description is None:
        description = rec.get("description_html") or rec.get("description") or ""
    plain = html.unescape(re.sub(r"<[^>]+>", " ", str(description or "")))
    if any(k in rec for k in ("description", "description_html", "description_text")) or description_text is not None:
        if REQUIRED_WARNING in plain:
            checks.append(make_check("product.nicotine_warning", "pass",
                                     "Exact required nicotine warning is present in the description."))
        else:
            checks.append(make_check("product.nicotine_warning", "fail",
                                     "Exact required nicotine warning is missing from the description."))
        if re.search(r"21\s*\+|21\s+and\s+over|21\s+or\s+older|at\s+least\s+21", plain, re.I):
            checks.append(make_check("product.age_21_plus", "pass", "21+ wording is present in the description."))
        else:
            checks.append(make_check("product.age_21_plus", "fail", "Required 21+ wording is missing from the description."))

    # Description presence/word-count and requested product content QA checks.
    if any(k in rec for k in ("description", "description_html", "description_text")) or description_text is not None:
        words = len(plain.split())
        if words == 0:
            checks.append(make_check("product.description", "fail", "Product description is missing or empty."))
        elif words < 450:
            checks.append(make_check("product.description", "fail",
                                     f"Product description is too short ({words} words; target 450-800, aim 550-700)."))
        elif words > 800:
            checks.append(make_check("product.description", "fail",
                                     f"Product description is too long ({words} words; target 450-800, aim 550-700)."))
        else:
            checks.append(make_check("product.description", "pass",
                                     f"Product description is present ({words} words; target 450-800)."))
        quality_record = dict(rec)
        quality_record["description_text"] = plain
        checks += validate_product_content_quality(quality_record)
        claims = check_content_compliance(plain)["errors"]
        if claims:
            checks.append(make_check("product.prohibited_claims", "fail",
                                     "Prohibited health/quit/safer claim wording detected: " + "; ".join(claims)))
        else:
            checks.append(make_check("product.prohibited_claims", "pass",
                                     "No prohibited health/quit/safer claim blocklist phrases found."))

    # Verified-facts guard: never treat VERIFY / sheet-only / unverified data as verified.
    specs_blob = str(rec.get("specs") or "")
    has_verify = bool(re.search(r"\bVERIFY\b", specs_blob))
    status = str(rec.get("status") or "").strip()
    status_ok = (not status) or status.upper().startswith("FULLY_COMPLETED")
    source_verified = rec.get("source_verified")
    if "source_verified" in rec or status or specs_blob:
        if source_verified is False or has_verify or not status_ok:
            reasons = []
            if source_verified is False:
                reasons.append("reviewer has not marked the manufacturer source verified")
            if has_verify:
                reasons.append("specs contain VERIFY flags")
            if not status_ok:
                reasons.append(f"source status is '{status}'")
            checks.append(make_check("product.verified_facts", "fail",
                                     "Product is NOT verified for generation/publish: " + "; ".join(reasons) + "."))
        else:
            checks.append(make_check("product.verified_facts", "pass",
                                     "Manufacturer specs are marked verified."))
    return checks
