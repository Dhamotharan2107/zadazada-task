"""P1 QA, assets, product data, approvals, downloads and report-builder tests."""

from __future__ import annotations

import csv
import copy
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

DASHBOARD_DIR = Path(__file__).resolve().parent.parent
if str(DASHBOARD_DIR) not in sys.path:
    sys.path.insert(0, str(DASHBOARD_DIR))

from fastapi.testclient import TestClient  # noqa: E402

from app import approvals  # noqa: E402
from app import klaviyo_client  # noqa: E402
from app import pipeline as pipeline_module  # noqa: E402
from app import main as main_module  # noqa: E402
from app import settings_store  # noqa: E402
from app.main import app, DOWNLOADS, EMAIL_ASSETS  # noqa: E402
from app.report_builder import build_report  # noqa: E402
from app.validators import (  # noqa: E402
    REQUIRED_WARNING,
    check_spam_triggers,
    validate_email_content,
    validate_email_html,
    validate_link,
    validate_links,
    validate_product_seo,
    validate_url,
    validate_utm,
)

client = TestClient(app)
ORIGINAL_APPROVAL_LOG = Path(__file__).resolve().parents[2] / "test1_email_marketing/data/approval_log.csv"
VALID_HTML = """<!doctype html><html><head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>@media only screen and (max-width:620px){ table{width:100%!important;} }</style>
</head><body><table><tr><td>
<a href="https://vapebarusa.com/products/example?utm_source=klaviyo&utm_medium=email&utm_campaign=x"><img src="https://vapebarusa.com/images/a.jpg" alt="Product image"></a>
<a href="https://vapebarusa.com/pages/privacy-policy">Privacy</a>
</td></tr></table></body></html>"""


class FakeForm:
    def __init__(self, data):
        self.data = data

    def get(self, key, default=None):
        return self.data.get(key, default)

    def getlist(self, key):
        value = self.data.get(key, [])
        return value if isinstance(value, list) else [value]


BASELINE_APPROVAL_ROWS = (
    "gate,reviewer_name,role,date,decision,notes,draft_id\r\n"
    "G1 Brief & facts,,,,PENDING,,\r\n"
    "G2 Copy,,,,PENDING,,\r\n"
    "G3 Design,,,,PENDING,,\r\n"
    "G4 Segment & states,,,,PENDING,,\r\n"
    "G5 QA sign-off,,,,PENDING,,\r\n"
    "G6 Final send,,,,PENDING,,\r\n"
)


def _temp_approval_file(tmpdir: str) -> Path:
    """Seed a temp approval log with only the six baseline PENDING rows.

    The real repository log may carry a reviewer's recorded decisions for
    their own draft ids; copying it wholesale would leak those rows into
    every fixture and make row-count assertions depend on manual usage.
    """
    path = Path(tmpdir) / "approval_log.csv"
    path.write_text(BASELINE_APPROVAL_ROWS, encoding="utf-8")
    return path


def _product_record(**overrides):
    record = {
        "meta_title": "Lost Mary MT35000 Turbo Vape | 35,000 Puffs",
        "meta_description": (
            "Shop the Lost Mary MT35000 Turbo disposable vape with up to 35,000 puffs, 18 mL e-liquid, "
            "1000 mAh USB-C battery and Polar Mint flavor. 21+ only."
        ),
        "slug": "lost-mary-mt35000-turbo-disposable-vape",
        "variants": [{"flavor": "Polar Mint", "sku": "PDT-3424-PM"},
                     {"flavor": "Strawberry Banana", "sku": "PDT-3424-SB"}],
        "faqs": [{"question": "Q1?", "answer": "A1."}, {"question": "Q2?", "answer": "A2."},
                 {"question": "Q3?", "answer": "A3."}],
        "description_html": f"<p>Lost Mary MT35000 Turbo details. {REQUIRED_WARNING} 21+ only.</p>",
        "specs": {"puffs": "Up to 35,000 puffs", "e_liquid": "18 mL prefilled"},
        "status": "FULLY_COMPLETED (CSV)",
        "source_verified": True,
    }
    record.update(overrides)
    return record


def _status_by_check(checks):
    return {c["check"]: c["status"] for c in checks}


class UrlAndUtmValidatorTests(unittest.TestCase):
    def test_valid_https_url_passes_format_and_https(self):
        checks = validate_url("https://vapebarusa.com/products/example", name="hero")
        statuses = _status_by_check(checks)
        self.assertEqual(statuses["hero.url_format"], "pass")
        self.assertEqual(statuses["hero.https"], "pass")

    def test_http_url_fails_production_https_requirement(self):
        checks = validate_url("http://vapebarusa.com/products/example", name="hero")
        statuses = _status_by_check(checks)
        self.assertEqual(statuses["hero.https"], "fail")

    def test_malformed_url_fails(self):
        checks = validate_url("not a url", name="hero")
        statuses = _status_by_check(checks)
        self.assertEqual(statuses["hero.url_format"], "fail")

    def test_placeholder_url_detected(self):
        checks = validate_url("https://example.com/placeholder", name="hero")
        statuses = _status_by_check(checks)
        self.assertEqual(statuses["hero.url_placeholder"], "fail")

    def test_missing_url_fails_and_reachability_not_performed(self):
        checks = validate_url("", name="hero")
        statuses = _status_by_check(checks)
        self.assertEqual(statuses["hero.url_format"], "fail")
        reach = next(c for c in checks if c["check"] == "hero.reachability")
        self.assertEqual(reach["status"], "warn")
        self.assertIn("not checked", reach["message"].lower())
        self.assertEqual(reach["severity"], "warning")

    def test_reachability_is_never_reported_as_passed(self):
        checks = validate_url("https://vapebarusa.com/products/example", name="hero")
        reach = next(c for c in checks if c["check"] == "hero.reachability")
        self.assertNotEqual(reach["status"], "pass")
        self.assertIn("no network request", reach["message"].lower())

    def test_utm_passes_when_all_required_present(self):
        url = ("https://vapebarusa.com/products/x?utm_source=klaviyo&utm_medium=email"
               "&utm_campaign=strawberry_shortcake_price_drop_2026_12_21")
        checks = validate_utm(url, name="hero")
        self.assertTrue(all(c["status"] == "pass" for c in checks))
        self.assertEqual({c["check"] for c in checks},
                         {"hero.utm.utm_source", "hero.utm.utm_medium", "hero.utm.utm_campaign"})

    def test_missing_utm_parameter_fails(self):
        checks = validate_utm("https://vapebarusa.com/products/x?utm_source=klaviyo", name="hero")
        statuses = _status_by_check(checks)
        self.assertEqual(statuses["hero.utm.utm_source"], "pass")
        self.assertEqual(statuses["hero.utm.utm_medium"], "fail")
        self.assertEqual(statuses["hero.utm.utm_campaign"], "fail")

    def test_malformed_utm_value_fails(self):
        url = "https://vapebarusa.com/x?utm_source=klaviyo&utm_medium=em%20ail&utm_campaign=bad value!"
        checks = validate_utm(url, name="hero")
        statuses = _status_by_check(checks)
        self.assertEqual(statuses["hero.utm.utm_medium"], "fail")
        self.assertEqual(statuses["hero.utm.utm_campaign"], "fail")

    def test_validate_links_combines_url_and_utm_checks(self):
        checks = validate_links([
            {"name": "hero", "url": "https://vapebarusa.com/x?utm_source=klaviyo&utm_medium=email&utm_campaign=test",
             "required_utms": ("utm_source", "utm_medium", "utm_campaign")},
            {"name": "shipping", "url": "https://vapebarusa.com/pages/shipping-policy"},
        ])
        self.assertTrue(all(set(c) == {"check", "status", "message", "severity"} for c in checks))
        self.assertTrue(any(c["check"].startswith("hero.utm.") and c["status"] == "pass" for c in checks))
        self.assertTrue(any(c["check"] == "shipping.https" and c["status"] == "pass" for c in checks))


class EmailContentValidatorTests(unittest.TestCase):
    def _content(self, **opts):
        parts = [
            "Strawberry Shortcake is now $16.99.",
            REQUIRED_WARNING,
            "21+ only.",
            "Unsubscribe: {% unsubscribe_link %}",
        ]
        address = opts.get("address", "Vape Bar USA, 123 Real Street, Austin, TX 78701")
        return "\n".join(parts) + "\n" + address

    def _status(self, content, **kw):
        return _status_by_check(validate_email_content(content, **kw))

    def test_valid_content_passes_core_checks(self):
        statuses = self._status(self._content())
        self.assertEqual(statuses["email.physical_address"], "pass")
        self.assertEqual(statuses["email.unsubscribe"], "pass")
        self.assertEqual(statuses["email.nicotine_warning"], "pass")
        self.assertEqual(statuses["email.age_21_plus"], "pass")
        self.assertEqual(statuses["email.prohibited_claims"], "pass")

    def test_missing_address_fails(self):
        content = "\n".join([
            "Strawberry Shortcake is now $16.99.", REQUIRED_WARNING, "21+ only.",
            "Unsubscribe: {% unsubscribe_link %}",
        ])
        statuses = self._status(content, physical_address="")
        self.assertEqual(statuses["email.physical_address"], "fail")

    def test_placeholder_address_fails(self):
        content = self._content(address="[PHYSICAL MAILING ADDRESS — fill from Klaviyo sender settings before sending]")
        statuses = self._status(content, physical_address="[PHYSICAL MAILING ADDRESS — REQUIRED BY CAN-SPAM; fill from Klaviyo sender settings before sending]")
        self.assertEqual(statuses["email.physical_address"], "fail")

    def test_missing_unsubscribe_placeholder_fails(self):
        content = self._content().replace("Unsubscribe: {% unsubscribe_link %}", "Manage your email settings.")
        statuses = self._status(content)
        self.assertEqual(statuses["email.unsubscribe"], "fail")

    def test_missing_nicotine_warning_fails(self):
        statuses = self._status(self._content().replace(REQUIRED_WARNING, "Warning: contains nicotine."))
        self.assertEqual(statuses["email.nicotine_warning"], "fail")

    def test_missing_21_plus_fails(self):
        statuses = self._status(self._content().replace("21+ only.", "Adults only."))
        self.assertEqual(statuses["email.age_21_plus"], "fail")

    def test_prohibited_claims_detected(self):
        content = self._content() + "\nA healthier choice, and you can quit smoking with it."
        statuses = self._status(content)
        self.assertEqual(statuses["email.prohibited_claims"], "fail")

    def test_spam_trigger_is_labelled_heuristic_not_a_score(self):
        checks = check_spam_triggers("ACT NOW! FREE!!! Guaranteed winner — click here")
        self.assertTrue(checks)
        self.assertEqual(checks[0]["check"], "email.spam_triggers_heuristic")
        self.assertEqual(checks[0]["status"], "warn")
        self.assertIn("heuristic", checks[0]["message"].lower())
        self.assertIn("not a spam score", checks[0]["message"].lower())


class EmailHtmlValidatorTests(unittest.TestCase):
    def _status(self, html_text):
        return _status_by_check(validate_email_html(html_text))

    def test_valid_html_passes_all_structure_checks(self):
        statuses = self._status(VALID_HTML)
        for key in ("html.viewport", "html.responsive_media_query", "html.image_alt",
                    "html.image_src", "html.cta_link", "html.table_layout"):
            self.assertEqual(statuses[key], "pass", key)

    def test_missing_viewport_reported_individually(self):
        html_text = VALID_HTML.replace('<meta name="viewport" content="width=device-width, initial-scale=1">', "")
        statuses = self._status(html_text)
        self.assertEqual(statuses["html.viewport"], "fail")
        self.assertEqual(statuses["html.table_layout"], "pass")

    def test_missing_media_query_reported_individually(self):
        html_text = re.sub(r"<style>.*?</style>", "", VALID_HTML, flags=re.S)
        statuses = self._status(html_text)
        self.assertEqual(statuses["html.responsive_media_query"], "fail")
        self.assertEqual(statuses["html.viewport"], "pass")

    def test_missing_alt_and_src_reported(self):
        html_text = VALID_HTML.replace('alt="Product image"', "").replace('src="https://vapebarusa.com/images/a.jpg"', "")
        statuses = self._status(html_text)
        self.assertEqual(statuses["html.image_alt"], "fail")
        self.assertEqual(statuses["html.image_src"], "fail")

    def test_missing_cta_and_table_reported(self):
        html_text = ('<html><head><meta name="viewport" content="width=device-width">'
                     '<style>@media (max-width:600px){}</style></head><body>'
                     '<div><a href="https://vapebarusa.com/pages/privacy-policy">Privacy</a>'
                     '<img src="/email-assets/logo.webp" alt="Logo"></div></body></html>')
        statuses = self._status(html_text)
        self.assertEqual(statuses["html.cta_link"], "fail")
        self.assertEqual(statuses["html.table_layout"], "fail")
        self.assertEqual(statuses["html.image_alt"], "pass")
        self.assertEqual(statuses["html.image_src"], "pass")


class ProductSeoValidatorTests(unittest.TestCase):
    def _status(self, record, all_records=None):
        return _status_by_check(validate_product_seo(record, all_records))

    def test_valid_product_passes_all_checks(self):
        statuses = self._status(_product_record())
        for key in ("product.meta_title", "product.meta_description", "product.slug_format",
                    "product.slug_duplicate", "product.variant_sku_duplicate", "product.faq_count",
                    "product.nicotine_warning", "product.age_21_plus", "product.verified_facts"):
            self.assertEqual(statuses[key], "pass", key)

    def test_meta_title_length_boundaries(self):
        self.assertEqual(self._status(_product_record(meta_title="A" * 41))["product.meta_title"], "warn")
        self.assertEqual(self._status(_product_record(meta_title="A" * 42))["product.meta_title"], "pass")
        self.assertEqual(self._status(_product_record(meta_title="A" * 60))["product.meta_title"], "pass")
        self.assertEqual(self._status(_product_record(meta_title="A" * 61))["product.meta_title"], "fail")
        self.assertEqual(self._status(_product_record(meta_title=""))["product.meta_title"], "fail")

    def test_meta_description_length_boundaries(self):
        self.assertEqual(self._status(_product_record(meta_description="A" * 139))["product.meta_description"], "warn")
        self.assertEqual(self._status(_product_record(meta_description="A" * 140))["product.meta_description"], "pass")
        self.assertEqual(self._status(_product_record(meta_description="A" * 160))["product.meta_description"], "pass")
        self.assertEqual(self._status(_product_record(meta_description="A" * 161))["product.meta_description"], "fail")
        self.assertEqual(self._status(_product_record(meta_description=""))["product.meta_description"], "fail")

    def test_invalid_slug_fails(self):
        for bad in ("Bad Slug", "bad_slug", "-bad", "bad-", "bad--slug", ""):
            self.assertEqual(self._status(_product_record(slug=bad))["product.slug_format"], "fail", bad)
        self.assertEqual(self._status(_product_record(slug="valid-slug-70k"))["product.slug_format"], "pass")

    def test_duplicate_slug_detected(self):
        rec = _product_record()
        dupes = [{"slug": rec["slug"]}, {"slug": rec["slug"]}, {"slug": "other-slug"}]
        self.assertEqual(self._status(rec, dupes)["product.slug_duplicate"], "fail")
        self.assertEqual(self._status(rec, [{"slug": rec["slug"]}, {"slug": "other-slug"}])["product.slug_duplicate"], "pass")

    def test_duplicate_variant_sku_detected(self):
        rec = _product_record(variants=[{"sku": "PDT-3424-PM"}, {"sku": "PDT-3424-PM"}])
        self.assertEqual(self._status(rec)["product.variant_sku_duplicate"], "fail")
        global_records = [{"variant_sku": "PDT-1"}, {"variant_sku": "PDT-1"}, {"variant_sku": "PDT-2"}]
        self.assertEqual(self._status(_product_record(), global_records)["product.global_variant_sku_duplicate"], "fail")

    def test_faq_count_bounds(self):
        self.assertEqual(self._status(_product_record(faqs=[]))["product.faq_count"], "fail")
        self.assertEqual(self._status(_product_record(faqs=[{}] * 2))["product.faq_count"], "fail")
        self.assertEqual(self._status(_product_record(faqs=[{}] * 3))["product.faq_count"], "pass")
        self.assertEqual(self._status(_product_record(faqs=[{}] * 5))["product.faq_count"], "pass")
        self.assertEqual(self._status(_product_record(faqs=[{}] * 6))["product.faq_count"], "fail")

    def test_warning_and_21_plus_in_description(self):
        desc = _product_record()["description_html"].replace(REQUIRED_WARNING, "Warning: nicotine.").replace("21+", "18+")
        statuses = self._status(_product_record(description_html=desc))
        self.assertEqual(statuses["product.nicotine_warning"], "fail")
        self.assertEqual(statuses["product.age_21_plus"], "fail")

    def test_unverified_or_verify_flagged_product_never_passes(self):
        statuses = self._status(_product_record(status="SHEET_ONLY — verify before build"))
        self.assertEqual(statuses["product.verified_facts"], "fail")
        statuses = self._status(_product_record(specs={"puffs": "Up to 75,000 (VERIFY)"}))
        self.assertEqual(statuses["product.verified_facts"], "fail")
        statuses = self._status(_product_record(source_verified=False))
        self.assertEqual(statuses["product.verified_facts"], "fail")


class ProductDataAndListingTests(unittest.TestCase):
    def test_all_10_supplied_products_listed(self):
        r = client.get("/products")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data["supplied_products_count"], 10)
        self.assertEqual(len(data["supplied_products"]), 10)
        self.assertEqual([p["supplied_no"] for p in data["supplied_products"]],
                         [str(i) for i in range(1, 11)])
        skus = [p["variant_sku"] for p in data["supplied_products"]]
        self.assertEqual(len(set(skus)), 10)
        self.assertEqual(data["count"], 4)  # parent products
        self.assertEqual(len(data["parents"]), 4)

    def test_viho_is_visible_but_unverified(self):
        data = client.get("/products").json()
        viho = next(p for p in data["supplied_products"] if p["parent_sku"] == "PDT-3426")
        self.assertEqual(viho["status"], "VERIFY BEFORE GENERATION")
        self.assertFalse(viho["ready_for_generation"])
        parent = next(p for p in data["parents"] if p["parent_sku"] == "PDT-3426")
        self.assertFalse(parent["verified"])
        self.assertEqual(parent["readiness"], "VERIFY BEFORE GENERATION")
        # Product page shows the warning in the option group label.
        page = client.get("/product-content").text
        self.assertIn("VERIFY BEFORE GENERATION", page)

    def test_completed_products_remain_verified_with_mappings(self):
        data = client.get("/products").json()
        for sku in ("PDT-3423", "PDT-3424", "PDT-3425"):
            parent = next(p for p in data["parents"] if p["parent_sku"] == sku)
            self.assertTrue(parent["verified"], sku)
            self.assertEqual(parent["readiness"], "READY FOR GENERATION")
        rows = {p["variant_sku"]: p for p in data["supplied_products"]}
        self.assertEqual(rows["PDT-3423-BP"]["variant_flavor"], "Bitch Please!")
        self.assertEqual(rows["PDT-3424-PM"]["variant_flavor"], "Polar Mint")
        self.assertEqual(rows["PDT-3425-PBL"]["variant_flavor"], "Pink Berry Lemonade")
        self.assertEqual(rows["PDT-3425-GS"]["variant_flavor"], "Grape Slush")
        self.assertEqual(data["supplied_flavor_map"]["Polar Mint"], "PDT-3424")
        self.assertEqual(data["supplied_flavor_map"]["Strawberry Cupcake"], "PDT-3426")

    def test_viho_generation_still_rejected_and_report_fails_it(self):
        r = client.post("/products/generate", json={
            "product_name": "Viho Shadow 75K Disposable Pod", "flavor": "Strawberry Cupcake",
            "parent_sku": "PDT-3426", "source_verified": True,
        })
        self.assertEqual(r.status_code, 422)
        report = build_report(FakeForm({
            "workflow": "products", "product_flavor": "Strawberry Cupcake", "source_verified": "on",
        }))
        card = report["cards"][0]
        self.assertEqual(card["technical_verdict"], "FAIL")
        statuses = {c["name"]: c["status"] for c in card["checks"]}
        self.assertEqual(statuses["Manufacturer source"], "fail")
        self.assertEqual(statuses["Product SEO: product.verified_facts"], "fail")


class ApprovalPersistenceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = _temp_approval_file(self.tmp.name)
        self.generated = Path(self.tmp.name) / "generated"
        self.generated.mkdir()
        self.patchers = [
            patch("app.approvals.APPROVAL_FILE", self.path),
            patch("app.main.GENERATED_DIR", self.generated),
            patch("app.ai_workflows.GENERATED_DIR", self.generated),
        ]
        for patcher in self.patchers:
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_initial_log_stays_pending(self):
        summary = approvals.approval_summary()
        self.assertFalse(summary["all_approved"])
        self.assertEqual(summary["pending"], ["G1", "G2", "G3", "G4", "G5", "G6"])
        self.assertEqual(summary["approved"], [])
        self.assertEqual(summary["rejected"], [])

    def test_record_approval_persists_to_csv_and_survives_fresh_read(self):
        r = client.post("/approval/record", json={
            "gate": "G1", "reviewer": "Local Reviewer", "role": "Marketing lead",
            "decision": "approved", "notes": "Checked brief",
        })
        self.assertEqual(r.status_code, 200, r.text)
        data = r.json()
        self.assertTrue(data["persisted"])
        self.assertEqual(data["recorded"]["decision"], "APPROVED")
        self.assertEqual(data["recorded"]["gate"], "G1 Brief & facts")
        self.assertIn("T", data["recorded"]["date"])
        self.assertFalse(data["auto_send"])
        self.assertFalse(data["auto_publish"])

        # Simulate a fresh process: read directly from the CSV file, no in-memory state.
        with self.path.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        appended = [row for row in rows if row["gate"] == "G1 Brief & facts" and row["decision"] == "APPROVED"]
        self.assertEqual(len(appended), 1)
        self.assertEqual(appended[0]["reviewer_name"], "Local Reviewer")
        # Original pending rows are preserved as the initial reference.
        pending_rows = [row for row in rows if row["decision"] == "PENDING"]
        self.assertEqual(len(pending_rows), 6)

        fresh = approvals.approval_summary(self.path)
        self.assertEqual(fresh["approved"], ["G1"])
        self.assertEqual(fresh["pending"], ["G2", "G3", "G4", "G5", "G6"])
        self.assertFalse(fresh["all_approved"])

    def test_reject_decision_recorded_and_status_updated(self):
        r = client.post("/approval/record", json={
            "gate": "G2 Copy", "reviewer": "Local Reviewer", "decision": "rejected", "notes": "Revise subject",
        })
        self.assertEqual(r.status_code, 200, r.text)
        summary = approvals.approval_summary(self.path)
        self.assertEqual(summary["rejected"], ["G2"])

    def test_invalid_gate_rejected(self):
        for gate in ("G7", "G0", "GA", "G1 Copy", "", "approve all"):
            before = self.path.read_text(encoding="utf-8")
            r = client.post("/approval/record", json={"gate": gate, "reviewer": "Local Reviewer", "decision": "APPROVED"})
            self.assertEqual(r.status_code, 400, gate)
            self.assertEqual(r.json()["error"]["code"], "invalid_gate", gate)
            self.assertEqual(self.path.read_text(encoding="utf-8"), before)

    def test_invalid_decision_rejected(self):
        for decision in ("MAYBE", "PENDING", "", "yes", None):
            before = self.path.read_text(encoding="utf-8")
            r = client.post("/approval/record", json={"gate": "G1", "reviewer": "Local Reviewer", "decision": decision})
            self.assertEqual(r.status_code, 400, decision)
            self.assertEqual(r.json()["error"]["code"], "invalid_decision", decision)
            self.assertEqual(self.path.read_text(encoding="utf-8"), before)

    def test_reviewer_name_required_and_sanitized(self):
        r = client.post("/approval/record", json={"gate": "G1", "reviewer": "  ", "decision": "APPROVED"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["error"]["code"], "invalid_reviewer")
        r = client.post("/approval/record", json={"gate": "G1", "reviewer": "A", "decision": "APPROVED"})
        self.assertEqual(r.status_code, 400)
        r = client.post("/approval/record", json={"gate": "G1", "reviewer": "Line1\nLine2", "decision": "APPROVED"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["recorded"]["reviewer_name"], "Line1 Line2")

    def test_approvals_page_and_form(self):
        page = client.get("/approvals")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Human approval", page.text)
        self.assertIn("Local assessment demo", page.text)
        self.assertIn("G6 Final send", page.text)
        r = client.post("/approvals", data={
            "gate": "G3", "reviewer_name": "Local Reviewer", "role": "Designer",
            "decision": "APPROVED", "notes": "Layout checked",
        })
        self.assertEqual(r.status_code, 200)
        self.assertIn("Recorded APPROVED for G3 Design", r.text)
        self.assertIn("Local Reviewer", r.text)
        # Invalid form decision returns 400 and is not persisted.
        bad = client.post("/approvals", data={"gate": "G3", "reviewer_name": "X Reviewer", "decision": "MAYBE"})
        self.assertEqual(bad.status_code, 400)
        summary = client.get("/api/approvals").json()
        self.assertEqual(summary["approved"], ["G3"])

    def test_original_repo_approval_log_baseline_rows_stay_pending(self):
        """Tests must never write to the real approval log.

        The repository keeps six baseline PENDING rows (one per gate). A
        reviewer's real recorded decisions may legitimately be appended for
        their own draft ids, so this checks the baseline rows rather than
        forbidding decision rows outright.
        """
        text = ORIGINAL_APPROVAL_LOG.read_text(encoding="utf-8")
        parsed = list(csv.DictReader(text.splitlines()))
        baseline = [row for row in parsed if row["decision"] == "PENDING"]
        expected_gates = {"G1 Brief & facts", "G2 Copy", "G3 Design",
                          "G4 Segment & states", "G5 QA sign-off", "G6 Final send"}
        self.assertEqual({row["gate"] for row in baseline}, expected_gates)
        for row in baseline:
            self.assertEqual(row["decision"], "PENDING")
            self.assertFalse(row["reviewer_name"])
        for row in parsed:
            if row["decision"] != "PENDING":
                self.assertIn(row["decision"], ("APPROVED", "REJECTED"))
                self.assertTrue(row["reviewer_name"])
                self.assertTrue(row["date"])
                self.assertTrue(row["draft_id"])


class ApprovalDraftLinkTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = _temp_approval_file(self.tmp.name)
        self.generated = Path(self.tmp.name) / "generated"
        self.generated.mkdir()
        self.patchers = [
            patch("app.approvals.APPROVAL_FILE", self.path),
            patch("app.main.GENERATED_DIR", self.generated),
        ]
        for patcher in self.patchers:
            patcher.start()
            self.addCleanup(patcher.stop)

    def _write_draft(self, draft_id, subject, body, mtime):
        path = self.generated / f"email_{draft_id}.json"
        payload = {
            "draft_id": draft_id,
            "subjects": [{"id": "A", "text": subject}, {"id": "B", "text": "Second subject"}],
            "headline": body,
            "body_sections": [{"heading": "Body", "copy": body}],
        }
        path.write_text(json.dumps(payload), encoding="utf-8")
        os.utime(path, (mtime, mtime))
        return path

    def test_new_draft_starts_pending_and_page_shows_linked_draft(self):
        self._write_draft("draft_a", "Subject A one", "Body copy one", 1000)
        r = client.post("/approval/record", json={
            "gate": "G1", "reviewer": "Local Reviewer", "decision": "APPROVED",
            "draft_id": "draft_a",
        })
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["recorded"]["draft_id"], "draft_a")
        summary_a = client.get("/api/approvals?draft_id=draft_a").json()
        self.assertEqual(summary_a["approved"], ["G1"])

        # A newer draft has its own draft_id and starts completely PENDING.
        self._write_draft("draft_b", "Subject B new", "Body copy new", 2000)
        summary_b = client.get("/api/approvals?draft_id=draft_b").json()
        self.assertEqual(summary_b["pending"], ["G1", "G2", "G3", "G4", "G5", "G6"])
        self.assertEqual(summary_b["approved"], [])

        page = client.get("/approvals")
        self.assertEqual(page.status_code, 200)
        self.assertIn("draft_b", page.text)
        self.assertIn("Subject B new", page.text)
        self.assertIn("Body copy new", page.text)
        self.assertIn("Human approval pending", page.text)
        self.assertIn('name="draft_id" value="draft_b"', page.text)

        # The older draft keeps its own linked decision.
        self.assertEqual(client.get("/api/approvals?draft_id=draft_a").json()["approved"], ["G1"])


class DownloadsAndMockupTests(unittest.TestCase):
    def test_every_mapped_download_returns_200(self):
        self.assertGreater(len(DOWNLOADS), 20)
        for name in DOWNLOADS:
            r = client.get(f"/downloads/{name}")
            self.assertEqual(r.status_code, 200, f"{name}: {r.status_code}")
            self.assertGreater(len(r.content), 0, name)

    def test_every_same_origin_link_on_pages_returns_200(self):
        pages = ["/", "/email-campaign", "/product-content", "/safety-checks",
                 "/files", "/settings", "/approvals", "/workflow-guide", "/pipeline"]
        checked = 0
        for page in pages:
            response = client.get(page)
            self.assertEqual(response.status_code, 200, page)
            for href in set(re.findall(r'href="(/[^"#]*)"', response.text)):
                href = href.replace("&amp;", "&")
                link = client.get(href)
                self.assertEqual(link.status_code, 200, f"{page} -> {href}: {link.status_code}")
                checked += 1
        self.assertGreater(checked, 20)

    def test_required_deliverable_categories_are_mapped(self):
        for name in (
            "description_raz", "description_lm", "description_geek",
            "summary_raz", "summary_lm", "summary_geek",
            "raz_schema_json", "lm_schema_json", "geek_schema_json",
            "raz_schema_html", "lm_schema_html", "geek_schema_html",
            "plagiarism_raz", "plagiarism_lm", "plagiarism_geek",
            "approval_log", "campaign_results_template",
            "email_mockup_html", "email_asset_logo", "email_asset_hero",
        ):
            self.assertIn(name, DOWNLOADS)
            self.assertEqual(client.get(f"/downloads/{name}").status_code, 200, name)
            self.assertTrue(DOWNLOADS[name].is_file(), name)

    def test_plagiarism_report_is_internal_not_fake_quetext(self):
        text = client.get("/downloads/plagiarism_raz").text.lower()
        self.assertIn("internal", text)
        self.assertIn("no score fabricated", text)
        self.assertIn("human quetext run still required", text)

    def test_unknown_download_and_traversal_return_404(self):
        for path in (
            "/downloads/unknown_file",
            "/downloads/..%2F..%2FREADME.md",
            "/downloads/%2e%2e%2fREADME.md",
            "/email-assets/unknown.webp",
            "/email-assets/..%2F..%2Fdashboard%2Fapp%2Fmain.py",
            "/email-assets/%2e%2e%2fmain.py",
        ):
            r = client.get(path)
            self.assertIn(r.status_code, (400, 404, 422), path)
            if r.status_code == 404:
                self.assertNotIn("def email_asset", r.text)

    def test_email_mockup_served_through_dashboard_with_working_images(self):
        r = client.get("/downloads/email_mockup_html")
        self.assertEqual(r.status_code, 200)
        self.assertIn("text/html", r.headers.get("content-type", ""))
        body = r.text
        self.assertIn("<!doctype html>", body.lower())
        srcs = re.findall(r"<img\b[^>]*\bsrc\s*=\s*[\"']([^\"']+)[\"']", body, re.I)
        self.assertGreaterEqual(len(srcs), 2)
        for src in srcs:
            self.assertTrue(src.startswith("/email-assets/"), src)
            img = client.get(src)
            self.assertEqual(img.status_code, 200, src)
            self.assertGreater(len(img.content), 100, src)
            self.assertTrue(img.headers.get("content-type", "").startswith("image/"), src)

    def test_original_source_mockup_and_assets_unchanged(self):
        source = (Path(__file__).resolve().parents[2] / "test1_email_marketing/04_Email_Mockup.html").read_text(encoding="utf-8")
        self.assertIn('src="assets/', source)
        self.assertNotIn("/email-assets/", source)
        for name, path in EMAIL_ASSETS.items():
            self.assertTrue(path.is_file(), name)

    def test_email_assets_route_serves_whitelisted_files(self):
        for name in EMAIL_ASSETS:
            r = client.get(f"/email-assets/{name}")
            self.assertEqual(r.status_code, 200)
            self.assertGreater(len(r.content), 100)
            self.assertTrue(r.headers.get("content-type", "").startswith("image/"), name)
            # Inline serving for <img> embedding; must not force a download.
            disposition = r.headers.get("content-disposition", "")
            self.assertNotIn("attachment", disposition.lower(), name)


class ReportBuilderIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = _temp_approval_file(self.tmp.name)
        self.patcher = patch("app.approvals.APPROVAL_FILE", self.path)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def _email_form(self):
        return FakeForm({
            "workflow": "email", "campaign_name": "Strawberry Shortcake Price Drop",
            "product_name": "Strawberry Shortcake Fruitia X Fifty Bar 20K",
            "original_price": "21.99", "discounted_price": "16.99",
            "segments": ["Engaged 120D"], "exclude_unengaged": "on",
        })

    def _product_form(self, flavor="Polar Mint"):
        return FakeForm({
            "workflow": "products", "product_flavor": flavor, "source_verified": "on",
        })

    def test_report_download_links_all_return_200(self):
        for form in (self._email_form(), self._product_form()):
            report = build_report(form)
            for card in report["cards"]:
                for download in card.get("downloads", []):
                    href = download["href"]
                    response = client.get(href)
                    self.assertEqual(response.status_code, 200, f"{href}: {response.status_code}")

    def test_email_report_shows_individual_checks_kinds_and_missing_address(self):
        report = build_report(self._email_form())
        card = report["cards"][0]
        checks = {c["name"]: c for c in card["checks"]}
        self.assertIn("Email content: email.physical_address", checks)
        self.assertEqual(checks["Email content: email.physical_address"]["status"], "fail")
        self.assertEqual(checks["Email content: email.physical_address"]["kind"], "automated")
        self.assertIn("Email content: email.unsubscribe", checks)
        self.assertEqual(checks["Email content: email.unsubscribe"]["status"], "pass")
        self.assertIn("Email content: email.nicotine_warning", checks)
        self.assertIn("Email content: email.age_21_plus", checks)
        self.assertIn("Email content: email.prohibited_claims", checks)
        self.assertIn("Email content: email.spam_triggers_heuristic", checks)
        self.assertEqual(checks["Email content: email.spam_triggers_heuristic"]["kind"], "heuristic")
        link_reach = [c for c in card["checks"] if c["name"].endswith("reachability")]
        self.assertTrue(link_reach)
        self.assertTrue(all(c["kind"] == "not_performed" and c["status"] == "warn" for c in link_reach))
        self.assertIn("HTML email: html.viewport", checks)
        self.assertIn("HTML email: html.responsive_media_query", checks)
        self.assertIn("HTML email: html.table_layout", checks)
        self.assertIn("Human approval gates", checks)
        self.assertEqual(checks["Human approval gates"]["kind"], "human")
        self.assertEqual(card["technical_verdict"], "FAIL")  # address is still a placeholder
        self.assertEqual(card["human_approval"]["status"], "PENDING")

    def test_email_form_offers_empty_physical_address_field(self):
        r = client.get("/email-campaign")
        self.assertEqual(r.status_code, 200)
        self.assertIn('name="physical_address"', r.text)
        self.assertNotIn('value="[PHYSICAL MAILING ADDRESS', r.text)

    def test_email_report_passes_address_check_when_real_address_submitted(self):
        form = self._email_form()
        real_address = "500 Congress Avenue, Suite 200, Austin, TX 78701"
        form.data["physical_address"] = real_address
        report = build_report(form)
        card = report["cards"][0]
        checks = {c["name"]: c for c in card["checks"]}
        self.assertEqual(checks["Email content: email.physical_address"]["status"], "pass")
        # Reachability remains "not performed" (warn), so technical QA is review, never a hard fail.
        self.assertEqual(card["technical_verdict"], "REVIEW")
        self.assertEqual(card["technical_summary"]["fail"], 0)
        self.assertEqual(card["blockers"], [])
        self.assertEqual(card["email"]["mailing_address"], real_address)
        self.assertNotIn("PHYSICAL MAILING ADDRESS", card["email"]["compliance_footer"])
        self.assertIn("entered", card["email"]["address_note"].lower())

    def test_submitted_placeholder_address_still_fails_technical_qa(self):
        form = self._email_form()
        form.data["physical_address"] = "123 Main Street, Placeholder, TX 00000"
        report = build_report(form)
        card = report["cards"][0]
        checks = {c["name"]: c for c in card["checks"]}
        self.assertEqual(checks["Email content: email.physical_address"]["status"], "fail")
        self.assertEqual(card["technical_verdict"], "FAIL")
        self.assertTrue(any("physical_address" in b["name"] for b in card["blockers"]))

    def test_report_renders_compact_grouped_checks_with_blocker_callout(self):
        r = client.post("/run", data={
            "workflow": "email", "campaign_name": "Strawberry Shortcake Price Drop",
            "product_name": "Strawberry Shortcake Fruitia X Fifty Bar 20K",
            "original_price": "21.99", "discounted_price": "16.99",
            "segments": ["Engaged 120D"], "exclude_unengaged": "on",
        })
        self.assertEqual(r.status_code, 200)
        self.assertIn("Fix before this draft can pass", r.text)
        self.assertIn("Enter your real business mailing address", r.text)
        self.assertIn('class="check-group" open>', r.text)  # failed group is expanded
        self.assertIn("QA checks", r.text)
        self.assertIn("Email content", r.text)
        self.assertIn("email.physical_address", r.text)
        self.assertIn("Link", r.text)
        self.assertIn("not performed", r.text)
        self.assertIn("Email draft preview", r.text)

    def test_pending_human_approval_does_not_fail_technical_qa(self):
        report = build_report(self._product_form("Polar Mint"))
        card = report["cards"][0]
        self.assertEqual(card["human_approval"]["status"], "PENDING")
        self.assertEqual(card["technical_verdict"], "PASS")
        self.assertEqual(card["technical_summary"]["fail"], 0)
        human = next(c for c in card["checks"] if c["kind"] == "human")
        self.assertEqual(human["status"], "warn")

    def test_approved_human_status_comes_only_from_real_records(self):
        report = build_report(self._product_form("Polar Mint"))
        self.assertEqual(report["cards"][0]["human_approval"]["status"], "PENDING")
        for gate in ("G1", "G2", "G3", "G4", "G5", "G6"):
            approvals.record_approval(gate, "Local Reviewer", "APPROVED")
        report = build_report(self._product_form("Polar Mint"))
        card = report["cards"][0]
        self.assertEqual(card["human_approval"]["status"], "APPROVED")
        human = next(c for c in card["checks"] if c["kind"] == "human")
        self.assertEqual(human["status"], "pass")
        self.assertIn("local csv log", human["summary"].lower())
        self.assertEqual(card["technical_verdict"], "PASS")

    def test_rejected_gate_keeps_technical_qa_separate(self):
        approvals.record_approval("G1", "Local Reviewer", "REJECTED", notes="Wrong price")
        report = build_report(self._product_form("Polar Mint"))
        card = report["cards"][0]
        self.assertEqual(card["human_approval"]["status"], "REJECTED")
        self.assertEqual(card["technical_verdict"], "PASS")

    def test_product_report_marks_estimates_and_verified_data_separately(self):
        report = build_report(self._product_form("Polar Mint"))
        product = report["cards"][0]["product"]
        self.assertIn("verified", product["verified_note"].lower())
        self.assertIn("UNVERIFIED GUESSES", product["keyword_note"])
        self.assertIn("not connected", product["keyword_note"].lower())

    def test_run_route_renders_technical_qa_and_pending_approval(self):
        r = client.post("/run", data={
            "workflow": "products", "product_flavor": "Polar Mint", "source_verified": "on",
        })
        self.assertEqual(r.status_code, 200)
        self.assertIn("Technical QA", r.text)
        self.assertIn("Human approval:", r.text)
        self.assertIn("Pending", r.text)
        self.assertNotIn("All gates approved (local log)", r.text)

    def test_run_route_renders_body_section_text_not_dict_methods(self):
        """Body sections must render their copy, never dict method reprs."""
        campaign_path = Path(__file__).resolve().parents[2] / "test1_email_marketing/data/campaign_output.json"
        campaign = json.loads(campaign_path.read_text(encoding="utf-8"))
        sections = [s for s in campaign.get("body_sections", []) if isinstance(s, dict)]
        r = client.get("/run")
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("built-in method", r.text)
        self.assertNotIn("dict object at 0x", r.text)
        for section in sections:
            self.assertIn(str(section.get("heading", "")), r.text)
            self.assertIn(str(section.get("copy", ""))[:40], r.text)


class ProviderSettingsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.settings_path = Path(self.tmp.name) / ".settings.json"
        patcher = patch("app.settings_store.SETTINGS_FILE", self.settings_path)
        patcher.start()
        self.addCleanup(patcher.stop)
        env_patcher = patch.dict(os.environ, {"GROQ_API_KEY": "", "GROQ_MODEL": "", "KLAVIYO_API_KEY": ""}, clear=False)
        env_patcher.start()
        self.addCleanup(env_patcher.stop)

    def test_settings_page_renders_klaviyo_setup_and_test_button(self):
        r = client.get("/settings")
        self.assertEqual(r.status_code, 200)
        self.assertIn('name="klaviyo_api_key"', r.text)
        self.assertIn('id="klaviyo-settings"', r.text)
        self.assertIn("Test Klaviyo connection", r.text)
        self.assertIn("never sends campaigns", r.text)

    def test_save_settings_persists_klaviyo_key_and_masks_it(self):
        secret = "pk_test_klaviyo_secret_1234567890"
        r = client.post("/settings", data={
            "groq_model": "llama-3.3-70b-versatile",
            "klaviyo_api_key": secret,
        })
        self.assertEqual(r.status_code, 200)
        self.assertIn("Klaviyo API key saved", r.text)
        self.assertNotIn(secret, r.text)
        self.assertIn("pk_t", r.text)  # masked form only
        stored = client.get("/settings")
        self.assertNotIn(secret, stored.text)
        saved = settings_store.load_settings()
        self.assertEqual(saved["klaviyo_api_key"], secret)
        if os.name != "nt":  # POSIX file modes do not apply to Windows ACLs
            self.assertEqual(self.settings_path.stat().st_mode & 0o777, 0o600)

    def test_clear_klaviyo_key_keeps_groq_key(self):
        settings_store.save_settings(api_key="gsk_test_123456789", klaviyo_api_key="pk_test_123456789")
        r = client.post("/settings", data={
            "groq_model": "llama-3.3-70b-versatile",
            "clear_klaviyo_key": "on",
        })
        self.assertEqual(r.status_code, 200)
        self.assertIn("Klaviyo API key removed", r.text)
        saved = settings_store.load_settings()
        self.assertEqual(saved["klaviyo_api_key"], "")
        self.assertEqual(saved["groq_api_key"], "gsk_test_123456789")

    def test_klaviyo_connection_requires_key(self):
        ok, msg = settings_store.test_klaviyo_connection({"klaviyo_api_key": ""})
        self.assertFalse(ok)
        self.assertIn("No Klaviyo API key", msg)

    def test_klaviyo_connection_uses_read_only_accounts_endpoint_and_headers(self):
        response = MagicMock(status_code=200)
        response.json.return_value = {"data": [{"attributes": {
            "contact_information": {"organization_name": "Vape Bar USA"}
        }}]}
        settings = {"klaviyo_api_key": "pk_test_abc123"}
        with patch("httpx.get", return_value=response) as mock_get:
            ok, msg = settings_store.test_klaviyo_connection(settings)
        self.assertTrue(ok)
        self.assertIn("Vape Bar USA", msg)
        args, kwargs = mock_get.call_args
        self.assertEqual(args[0], "https://a.klaviyo.com/api/accounts/")
        self.assertEqual(kwargs["headers"]["Authorization"], "Klaviyo-API-Key pk_test_abc123")
        self.assertEqual(kwargs["headers"]["revision"], settings_store.KLAVIYO_REVISION)
        self.assertNotIn("pk_test_abc123", msg)

    def test_klaviyo_connection_handles_rejected_key_and_scope_error(self):
        for status, expected in ((401, "rejected"), (403, "scopes")):
            response = MagicMock(status_code=status)
            with patch("httpx.get", return_value=response):
                ok, msg = settings_store.test_klaviyo_connection({"klaviyo_api_key": "pk_test_abc123"})
            self.assertFalse(ok)
            self.assertIn(str(status), msg)
            self.assertIn(expected, msg)

    def test_settings_test_route_supports_groq_and_klaviyo(self):
        with patch("app.main.test_klaviyo_connection", return_value=(True, "Key works. Connected to Klaviyo account.")) as mock_klaviyo:
            r = client.post("/settings/test", data={"provider": "klaviyo"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("Connected to Klaviyo account", r.text)
        mock_klaviyo.assert_called_once()
        with patch("app.main.test_groq_connection", return_value=(False, "Groq rejected the API key (401).")) as mock_groq:
            r = client.post("/settings/test")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Groq rejected", r.text)
        mock_groq.assert_called_once()

    def test_settings_test_klaviyo_alias_route(self):
        with patch("app.main.test_klaviyo_connection", return_value=(True, "Key works.")) as mock_klaviyo:
            r = client.post("/settings/test/klaviyo")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Key works.", r.text)
        mock_klaviyo.assert_called_once()


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = _temp_approval_file(self.tmp.name)
        self.generated = Path(self.tmp.name) / "generated"
        self.generated.mkdir()
        self.log_path = Path(self.tmp.name) / "klaviyo_push_log.json"
        self.settings_path = Path(self.tmp.name) / ".settings.json"
        self.patchers = [
            patch("app.approvals.APPROVAL_FILE", self.path),
            patch("app.main.GENERATED_DIR", self.generated),
            patch("app.ai_workflows.GENERATED_DIR", self.generated),
            patch("app.pipeline.KLAVIYO_LOG", self.log_path),
            patch("app.settings_store.SETTINGS_FILE", self.settings_path),
            patch.dict(os.environ, {"GROQ_API_KEY": "", "GROQ_MODEL": "", "KLAVIYO_API_KEY": ""}, clear=False),
        ]
        for patcher in self.patchers:
            patcher.start()
            self.addCleanup(patcher.stop)

    def _write_draft(self, draft_id="draft_pipe", qa_passed=True):
        payload = {
            "draft_id": draft_id,
            "campaign_id": "campaign_pipe",
            "campaign_name": "Pipeline Price Drop",
            "status": "DRAFT_HUMAN_APPROVAL_REQUIRED",
            "ai_generated": True,
            "auto_send": False,
            "product": "Strawberry Shortcake Fruitia x Fifty Bar 20K Vape",
            "product_url": "https://vapebarusa.com/products/strawberry-shortcake-fruitia-x-fifty-bar-20k",
            "original_price": 21.99,
            "sale_price": 16.99,
            "headline": "Sweet Deal: $5 Off Strawberry Shortcake Fruitia x Fifty Bar",
            "subjects": [{"id": "A", "text": "Strawberry Shortcake Vape – Now $5 Off!"},
                         {"id": "B", "text": "Save $5 on Strawberry Shortcake Fruitia x Fifty Bar"}],
            "preview_texts": [{"id": "A", "text": "Strawberry Shortcake 20K is now $16.99 — save $5 today."}],
            "body_sections": [{"heading": "Your Sweet Savings", "copy": "Now $16.99 (was $21.99)."}],
            "cta": {"primary_label": "Shop Now", "primary_url": "https://vapebarusa.com/products/x",
                    "secondary_label": "Browse", "secondary_url": "https://vapebarusa.com/collections/x"},
            "warning_exact": REQUIRED_WARNING,
            "generated_by": {"model": "llama-3.3-70b-versatile"},
            "download": {"filename": f"email_{draft_id}.json", "url": f"/generated/email_{draft_id}.json"},
            "qa": {
                "campaign_validation": {"passed": qa_passed, "errors": []},
                "content_compliance": {"passed": qa_passed, "errors": []},
                "fact_consistency": {"passed": qa_passed, "errors": []},
            },
        }
        path = self.generated / f"email_{draft_id}.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        return draft_id

    def _approve_all_gates(self, draft_id):
        for gate in ("G1", "G2", "G3", "G4", "G5", "G6"):
            approvals.record_approval(gate, "Local Reviewer", "APPROVED", draft_id=draft_id)

    def test_pipeline_page_renders_connected_steps(self):
        r = client.get("/pipeline")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Generate the draft with AI", r.text)
        self.assertIn("Run the automated checks", r.text)
        self.assertIn("Human approval gates G1–G6", r.text)
        self.assertIn("Create the Klaviyo draft", r.text)
        self.assertIn("Nothing is sent automatically", r.text)

    def test_guided_next_step_buttons_present_on_pages(self):
        expected = {
            "/": "/pipeline",
            "/email-campaign": "/run",
            "/product-content": "/files",
            "/approvals": "/pipeline",
            "/pipeline": "/files",
            "/files": "/pipeline",
            "/safety-checks": "/pipeline",
        }
        for path, target in expected.items():
            r = client.get(path)
            self.assertEqual(r.status_code, 200, path)
            self.assertIn(f'href="{target}"', r.text, path)

    def test_pipeline_api_lists_stages_and_klaviyo_blockers_without_draft(self):
        state = client.get("/api/pipeline").json()
        stage_ids = [s["id"] for s in state["stages"]]
        self.assertEqual(stage_ids, ["generate", "qa", "approve", "klaviyo"])
        self.assertFalse(state["auto_send"])
        klaviyo = next(s for s in state["stages"] if s["id"] == "klaviyo")
        self.assertEqual(klaviyo["status"], "LOCKED")
        joined = " ".join(klaviyo["blockers"])
        self.assertIn("No Klaviyo API key", joined)

    def test_pipeline_marks_qa_done_for_valid_draft_and_gates_pending(self):
        draft_id = self._write_draft()
        state = client.get("/api/pipeline").json()
        self.assertEqual(state["draft_id"], draft_id)
        by_id = {s["id"]: s for s in state["stages"]}
        self.assertEqual(by_id["generate"]["status"], "DONE")
        self.assertEqual(by_id["qa"]["status"], "DONE")
        self.assertEqual(by_id["approve"]["status"], "BLOCKED")
        self.assertEqual(by_id["klaviyo"]["status"], "LOCKED")
        self.assertIn("G1", " ".join(by_id["approve"]["blockers"]))

    def test_pipeline_qa_blocked_when_draft_fails_checks(self):
        self._write_draft(draft_id="draft_bad", qa_passed=False)
        state = client.get("/api/pipeline").json()
        by_id = {s["id"]: s for s in state["stages"]}
        self.assertEqual(by_id["qa"]["status"], "BLOCKED")
        self.assertTrue(any("did not pass" in b for b in by_id["qa"]["blockers"]))

    def test_klaviyo_push_requires_draft(self):
        r = client.post("/pipeline/klaviyo/push", json={"physical_address": "123 Main St, Austin, TX 78701"})
        self.assertEqual(r.status_code, 404)
        self.assertEqual(r.json()["error"]["code"], "draft_not_found")

    def test_klaviyo_push_blocked_until_every_gate_is_approved(self):
        draft_id = self._write_draft()
        approvals.record_approval("G1", "Local Reviewer", "APPROVED", draft_id=draft_id)
        r = client.post("/pipeline/klaviyo/push", json={
            "draft_id": draft_id,
            "physical_address": "123 Main St, Austin, TX 78701",
        })
        self.assertEqual(r.status_code, 409)
        error = r.json()["error"]
        self.assertEqual(error["code"], "approval_gates_pending")
        self.assertIn("G2", error["message"])

    def test_klaviyo_push_rejects_placeholder_address_after_all_gates(self):
        draft_id = self._write_draft()
        self._approve_all_gates(draft_id)
        r = client.post("/pipeline/klaviyo/push", json={
            "draft_id": draft_id,
            "physical_address": "[PHYSICAL MAILING ADDRESS — REQUIRED BY CAN-SPAM]",
        })
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["error"]["code"], "invalid_address")

    def test_klaviyo_push_requires_configured_key(self):
        draft_id = self._write_draft()
        self._approve_all_gates(draft_id)
        r = client.post("/pipeline/klaviyo/push", json={
            "draft_id": draft_id,
            "physical_address": "123 Main St, Austin, TX 78701",
        })
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["error"]["code"], "klaviyo_not_configured")

    def test_klaviyo_push_creates_draft_content_only_and_logs_it(self):
        draft_id = self._write_draft()
        self._approve_all_gates(draft_id)
        settings_store.save_settings(klaviyo_api_key="pk_test_pipe_key_123")
        hero_upload = MagicMock(status_code=201)
        hero_upload.json.return_value = {"data": {"id": "img_hero",
                                                  "attributes": {"image_url": "https://klaviyo-cdn/hero.jpg"}}}
        logo_upload = MagicMock(status_code=201)
        logo_upload.json.return_value = {"data": {"id": "img_logo",
                                                  "attributes": {"image_url": "https://klaviyo-cdn/logo.png"}}}
        template_response = MagicMock(status_code=201)
        template_response.json.return_value = {"data": {"id": "tpl_pipe"}}
        campaign_response = MagicMock(status_code=201)
        campaign_response.json.return_value = {
            "data": {
                "id": "cmp_pipe",
                "relationships": {"campaign-messages": {"data": [{"type": "campaign-message", "id": "msg_pipe"}]}},
            }
        }
        assign_response = MagicMock(status_code=201)
        assign_response.json.return_value = {"data": {"id": "msg_pipe"}}
        with patch("app.main._convert_webp_to_png_bytes", return_value=b"PNGBYTES"), \
             patch("httpx.post", side_effect=[hero_upload, logo_upload, template_response,
                                              campaign_response, assign_response]) as mock_post:
            r = client.post("/pipeline/klaviyo/push", json={
                "draft_id": draft_id,
                "physical_address": "123 Main St, Austin, TX 78701",
                "segment_id": "SEG123",
            })
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertTrue(body["pushed"])
        self.assertFalse(body["auto_send"])
        self.assertFalse(body["auto_publish"])
        self.assertEqual(body["klaviyo"]["template"]["template_id"], "tpl_pipe")
        campaign = body["klaviyo"]["campaign"]
        self.assertEqual(campaign["campaign_id"], "cmp_pipe")
        self.assertEqual(campaign["message_id"], "msg_pipe")
        self.assertTrue(campaign["template_assigned"])
        called_urls = [call.args[0] if call.args else call.kwargs.get("url") for call in mock_post.call_args_list]
        self.assertTrue(any("/image-upload/" in str(url) for url in called_urls), called_urls)
        self.assertEqual(sum("/image-upload/" in str(url) for url in called_urls), 2)
        self.assertTrue(any("/templates/" in str(url) for url in called_urls), called_urls)
        self.assertTrue(any("/campaigns/" in str(url) for url in called_urls), called_urls)
        self.assertTrue(any("/campaign-message-assign-template" in str(url) for url in called_urls), called_urls)
        for url in called_urls:
            self.assertNotIn("send-jobs", str(url))
            self.assertNotIn("schedule", str(url))
            self.assertNotIn("activate", str(url))
        state = body["state"]
        self.assertEqual(state["push_log"][0]["draft_id"], draft_id)
        self.assertEqual(state["push_log"][0]["segment_id"], "SEG123")
        self.assertEqual(state["push_log"][0]["images"]["hero_url"], "https://klaviyo-cdn/hero.jpg")
        self.assertEqual(state["push_log"][0]["images"]["logo_url"], "https://klaviyo-cdn/logo.png")
        hero_call = mock_post.call_args_list[0]
        self.assertIn("strawberry-shortcake-fruitia-x-fifty-bar-20k.jpg",
                      str(hero_call.kwargs.get("files")))
        logo_call = mock_post.call_args_list[1]
        self.assertIn("vapebarusa_logo.png", str(logo_call.kwargs.get("files")))
        template_payload = json.loads(mock_post.call_args_list[2].kwargs["content"])
        template_attributes = template_payload["data"]["attributes"]
        self.assertEqual(template_payload["data"]["type"], "template")
        self.assertEqual(template_attributes["editor_type"], "CODE")
        pushed_html = template_attributes["html"]
        self.assertIn("{% unsubscribe_link %}", pushed_html)
        self.assertIn("123 Main St, Austin, TX 78701", pushed_html)
        self.assertIn(REQUIRED_WARNING, pushed_html)
        self.assertIn("<h1", pushed_html)
        self.assertIn('src="https://klaviyo-cdn/hero.jpg"', pushed_html)
        self.assertIn('src="https://klaviyo-cdn/logo.png"', pushed_html)
        self.assertIn("text-decoration:line-through", pushed_html)
        campaign_payload = json.loads(mock_post.call_args_list[3].kwargs["content"])
        campaign_attributes = campaign_payload["data"]["attributes"]
        self.assertEqual(campaign_payload["data"]["type"], "campaign")
        self.assertEqual(campaign_attributes["audiences"], {"included": ["SEG123"]})
        messages = campaign_attributes["campaign-messages"]["data"]
        self.assertEqual(messages[0]["type"], "campaign-message")
        self.assertEqual(messages[0]["attributes"]["channel"], "email")
        self.assertEqual(messages[0]["attributes"]["content"]["subject"],
                         "Strawberry Shortcake Vape – Now $5 Off!")
        self.assertEqual(messages[0]["attributes"]["content"]["preview_text"],
                         "Strawberry Shortcake 20K is now $16.99 — save $5 today.")
        assign_payload = json.loads(mock_post.call_args_list[4].kwargs["content"])
        self.assertEqual(assign_payload["data"]["type"], "campaign-message")
        self.assertEqual(assign_payload["data"]["id"], "msg_pipe")
        self.assertEqual(assign_payload["data"]["relationships"]["template"]["data"],
                         {"type": "template", "id": "tpl_pipe"})
        for call in mock_post.call_args_list:
            headers = call.kwargs.get("headers") or {}
            self.assertEqual(headers["revision"], settings_store.KLAVIYO_REVISION)
        template_headers = mock_post.call_args_list[2].kwargs["headers"]
        self.assertEqual(template_headers["content-type"], "application/vnd.api+json")

    def test_klaviyo_push_without_segment_creates_template_only(self):
        draft_id = self._write_draft()
        self._approve_all_gates(draft_id)
        settings_store.save_settings(klaviyo_api_key="pk_test_pipe_key_123")
        hero_upload = MagicMock(status_code=201)
        hero_upload.json.return_value = {"data": {"id": "img_hero",
                                                  "attributes": {"image_url": "https://klaviyo-cdn/hero.jpg"}}}
        logo_upload = MagicMock(status_code=201)
        logo_upload.json.return_value = {"data": {"id": "img_logo",
                                                  "attributes": {"image_url": "https://klaviyo-cdn/logo.png"}}}
        template_response = MagicMock(status_code=201)
        template_response.json.return_value = {"data": {"id": "tpl_only"}}
        with patch("app.main._convert_webp_to_png_bytes", return_value=b"PNGBYTES"), \
             patch("httpx.post", side_effect=[hero_upload, logo_upload, template_response]) as mock_post:
            r = client.post("/pipeline/klaviyo/push", json={
                "draft_id": draft_id,
                "physical_address": "123 Main St, Austin, TX 78701",
            })
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertEqual(body["klaviyo"]["campaign"], None)
        warnings = " ".join(body["klaviyo"]["warnings"])
        self.assertIn("No Klaviyo segment id supplied", warnings)
        self.assertEqual(len(mock_post.call_args_list), 3)
        log_entry = body["state"]["push_log"][0]
        self.assertEqual(log_entry["campaign"], None)
        self.assertEqual(log_entry["segment_id"], None)
        self.assertEqual(log_entry["images"]["hero_url"], "https://klaviyo-cdn/hero.jpg")

    def test_klaviyo_segments_endpoint_requires_key(self):
        r = client.get("/api/klaviyo/segments")
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["segments"], [])
        self.assertEqual(body["error"]["code"], "klaviyo_not_configured")

    def test_klaviyo_segments_endpoint_lists_segments_read_only(self):
        settings_store.save_settings(klaviyo_api_key="pk_test_segments_key")
        segments_response = MagicMock(status_code=200)
        segments_response.json.return_value = {
            "data": [
                {"id": "SEG_A", "attributes": {"name": "Engaged 120D", "is_active": True}},
                {"id": "SEG_B", "attributes": {"name": "Old shoppers", "is_active": False}},
            ],
            "links": {},
        }
        with patch("httpx.get", return_value=segments_response) as mock_get:
            r = client.get("/api/klaviyo/segments")
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertIsNone(body["error"])
        self.assertEqual([s["id"] for s in body["segments"]], ["SEG_A", "SEG_B"])
        self.assertEqual([s["name"] for s in body["segments"]], ["Engaged 120D", "Old shoppers"])
        self.assertEqual([s["is_active"] for s in body["segments"]], [True, False])
        self.assertEqual(mock_get.call_count, 1)
        url = mock_get.call_args_list[0].args[0]
        self.assertEqual(url, "https://a.klaviyo.com/api/segments/")
        kwargs = mock_get.call_args_list[0].kwargs
        self.assertEqual(kwargs["headers"]["Authorization"], "Klaviyo-API-Key pk_test_segments_key")
        self.assertEqual(kwargs["headers"]["revision"], settings_store.KLAVIYO_REVISION)
        self.assertIn("name", kwargs["params"]["fields[segment]"])
        self.assertNotIn(kwargs.get("method"), ("post", "PUT"))

    def test_klaviyo_segments_endpoint_reports_scope_error(self):
        settings_store.save_settings(klaviyo_api_key="pk_test_no_scope")
        segments_response = MagicMock(status_code=403)
        segments_response.json.return_value = {"errors": [{"detail": "forbidden"}]}
        with patch("httpx.get", return_value=segments_response):
            r = client.get("/api/klaviyo/segments")
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["segments"], [])
        self.assertEqual(body["error"]["code"], "insufficient_scope")
        self.assertIn("segments:read", body["error"]["message"])

    def test_pipeline_email_run_reports_ai_error_without_fallback(self):
        with patch("app.main.generate_email_campaign", side_effect=main_module.WorkflowError(
                "missing_api_key", "No Groq API key configured.", 503)):
            r = client.post("/pipeline/email/run", json={})
        self.assertEqual(r.status_code, 503)
        body = r.json()
        self.assertFalse(body["passed"])
        self.assertEqual(body["error"]["code"], "missing_api_key")
        self.assertFalse(body["auto_send"])


if __name__ == "__main__":
    unittest.main()

