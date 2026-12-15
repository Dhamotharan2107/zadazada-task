import re

PROHIBITED_CLAIMS = [
    r"\bhealthier\b", r"\bhealth benefits?\b", r"\bsafer than cigarettes?\b",
    r"\bquit smoking\b", r"\bsmoking cessation\b", r"\bdetox\b", r"\brisk-free\b",
    r"\btherapeutic\b", r"\bcleanse\b",
]
REQUIRED_WARNING = "WARNING: This product contains nicotine. Nicotine is an addictive chemical."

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
    if "Recent Purchasers - 7 Days" in segs and data.get("campaign_type","price_drop")=="price_drop":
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
