"""Supplied product data for the dashboard, loaded from the source files.

Source of truth:
  - test2_product_seo/data/product_specs.json   (parent specs, variants, source URLs)
  - test2_product_seo/data/seo_sheet_all_10.csv (all 10 supplied rows, statuses, prices, SKUs)

No specs, prices or variants are hard-coded here. Sheet-only / unverified
products are exposed with a clear "VERIFY BEFORE GENERATION" readiness state
and are rejected by the AI/product generation workflow.
"""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
BASE = APP_DIR.parent.parent
SPECS_FILE = BASE / "test2_product_seo/data/product_specs.json"
SEO_SHEET_FILE = BASE / "test2_product_seo/data/seo_sheet_all_10.csv"

_DEFAULT_WARNING = "WARNING: This product contains nicotine. Nicotine is an addictive chemical."
_DEFAULT_RESTRICTED = ["AR", "CA", "CT", "DC", "GA", "HI", "LA", "MA", "ME", "NE", "NJ", "NY", "OH", "OR", "RI", "SD", "UT", "VT"]
_FALLBACK_SUFFIX = {
    "Bitch Please!": "BP", "Blueberry Watermelon": "BW", "Blue Raz Blackberry": "BRB",
    "Blue Raz Dragonade": "BRD", "Pretty in Pink": "PP", "Polar Mint": "PM",
    "Strawberry Banana": "SB", "Strawberry Cupcake": "SC",
    "Pink Berry Lemonade": "PBL", "Grape Slush": "GS",
}


def _load_specs() -> dict:
    try:
        return json.loads(SPECS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _load_seo_rows() -> list[dict]:
    try:
        with SEO_SHEET_FILE.open(encoding="utf-8-sig", newline="") as handle:
            return list(csv.DictReader(handle))
    except OSError:
        return []


def _parse_restricted_states(raw) -> list[str]:
    if isinstance(raw, list):
        return [str(s).strip().upper() for s in raw if str(s).strip()]
    match = re.search(r":\s*([A-Z]{2}(?:\s*,\s*[A-Z]{2})+)", str(raw or ""))
    if match:
        return [s.strip() for s in match.group(1).split(",") if s.strip()]
    return list(_DEFAULT_RESTRICTED)


def _to_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _build_data():
    specs_doc = _load_specs()
    rows = _load_seo_rows()
    specs_parents = specs_doc.get("parents") or {}
    warning = specs_doc.get("warning_exact") or _DEFAULT_WARNING
    restricted = _parse_restricted_states(specs_doc.get("restricted_states_draft"))

    parents: dict[str, dict] = {}
    flavor_to_parent: dict[str, str] = {}
    suffix: dict[str, str] = {}
    for key, sp in specs_parents.items():
        sku = str(sp.get("parent_sku") or "").upper()
        if not sku:
            continue
        prow_rows = [r for r in rows if str(r.get("parent_sku") or "").upper() == sku]
        first = prow_rows[0] if prow_rows else {}
        statuses = [str(r.get("status") or "").strip() for r in prow_rows if str(r.get("status") or "").strip()]
        sheet_status = first.get("status") or "UNVERIFIED"
        all_completed = bool(statuses) and all(s.upper().startswith("FULLY_COMPLETED") for s in statuses)
        specs = sp.get("specs") or {}
        specs_blob = json.dumps(specs, ensure_ascii=False)
        verified = all_completed and not re.search(r"\bVERIFY\b", specs_blob)
        status = "FULLY_COMPLETED" if all_completed else sheet_status

        flavors = [str(v) for v in (sp.get("variants") or [])]
        for row in prow_rows:
            flavor = str(row.get("variant_flavor") or "").strip()
            if flavor and flavor not in flavors:
                flavors.append(flavor)

        variants = []
        for flavor in flavors:
            row = next((r for r in prow_rows if r.get("variant_flavor") == flavor), None)
            variant_sku = str((row or {}).get("variant_sku") or "").strip()
            if not variant_sku:
                variant_sku = f"{sku}-{_FALLBACK_SUFFIX.get(flavor, flavor[:2].upper())}"
            if variant_sku.startswith(sku + "-"):
                suffix[flavor] = variant_sku[len(sku) + 1:]
            variants.append({"flavor": flavor, "sku": variant_sku})
            flavor_to_parent[flavor] = sku

        price = _to_float(first.get("price_regular"))
        sale_price = _to_float(first.get("price_sale"))
        parents[sku] = {
            "key": key,
            "parent_sku": sku,
            "line": sp.get("line") or first.get("parent_product") or sku,
            "slug": sp.get("slug") or first.get("url_slug") or "",
            "source_url": sp.get("source_url") or "",
            "source_note": sp.get("source_note") or "",
            "specs": specs,
            "flavors": flavors,
            "variants": variants,
            "price": price if price is not None else 0.0,
            "sale_price": sale_price if sale_price is not None else 0.0,
            "meta_title": first.get("meta_title") or "",
            "meta_description": first.get("meta_description") or "",
            "status": status,
            "sheet_status": sheet_status,
            "verified": verified,
            "readiness": "READY FOR GENERATION" if verified else "VERIFY BEFORE GENERATION",
        }

    supplied_products = []
    for row in rows:
        sku = str(row.get("parent_sku") or "").upper()
        parent = parents.get(sku)
        supplied_products.append({
            "supplied_no": row.get("supplied_no") or "",
            "supplied_product_name": row.get("supplied_product_name") or "",
            "parent_sku": sku,
            "parent_line": row.get("parent_product") or (parent or {}).get("line") or "",
            "variant_flavor": row.get("variant_flavor") or "",
            "variant_sku": row.get("variant_sku") or "",
            "slug": row.get("url_slug") or (parent or {}).get("slug") or "",
            "status": "READY FOR GENERATION" if parent and parent["verified"] else "VERIFY BEFORE GENERATION",
            "source_status": row.get("status") or "",
            "ready_for_generation": bool(parent and parent["verified"]),
            "price": _to_float(row.get("price_regular")),
            "sale_price": _to_float(row.get("price_sale")),
        })
    return warning, restricted, parents, flavor_to_parent, suffix, supplied_products


WARNING, RESTRICTED_STATES, PARENTS, FLAVOR_TO_PARENT, FLAVOR_SUFFIX, SUPPLIED_PRODUCTS = _build_data()
SUPPLIED_PRODUCT_COUNT = len(SUPPLIED_PRODUCTS)
