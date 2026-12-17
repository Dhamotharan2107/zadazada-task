"""Phase 2 AI integration tests (mocked Groq responses; no real API calls).

Run from the workspace root:
    python3 -m unittest discover -s dashboard/tests -v
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

DASHBOARD_DIR = Path(__file__).resolve().parent.parent
if str(DASHBOARD_DIR) not in sys.path:
    sys.path.insert(0, str(DASHBOARD_DIR))

import httpx  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import ai_client  # noqa: E402
from app.ai_client import AIError  # noqa: E402
from app import ai_workflows  # noqa: E402
from app.main import app  # noqa: E402
from app.products_data import WARNING  # noqa: E402
from app import settings_store as settings_store_module  # noqa: E402
from app.validators import validate_product_content_quality, validate_product_seo  # noqa: E402

client = TestClient(app)
TEST_SETTINGS = {"groq_api_key": "gsk_test_secret_key_123456", "groq_model": "llama-3.3-70b-versatile"}


def _completion(content: str, status: int = 200):
    return httpx.Response(
        status,
        json={
            "choices": [{"message": {"role": "assistant", "content": content}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 20},
        },
        request=httpx.Request("POST", ai_client.GROQ_CHAT_URL),
    )


def _email_candidate(**overrides):
    body_copy = (
        "Strawberry Shortcake Fruitia x Fifty Bar 20K is now $16.99, down from $21.99, so you save $5.00. "
        "It delivers up to 20,000 puffs with 18 mL of e-liquid, 5% (50 mg/mL) nicotine and an 800 mAh battery. "
        f"{WARNING} 21+ only."
    )
    candidate = {
        "subjects": [
            {"id": "A", "text": "Strawberry Shortcake is now $16.99", "angle": "price"},
            {"id": "B", "text": "Save $5.00 on a 20K favorite", "angle": "savings"},
        ],
        "preview_texts": [
            {"id": "A", "text": "Strawberry Shortcake 20K is down to $16.99 while the offer lasts."},
        ],
        "headline": "Strawberry Shortcake just dropped to $16.99",
        "body_sections": [
            {"heading": "A sweeter price", "copy": body_copy},
            {"heading": "Details to know", "copy": "Check the product page for full details. 21+ only."},
        ],
        "cta": {"primary_label": "Shop the offer", "secondary_label": "See the collection"},
        "design_recommendations": ["Use a large product hero image with the sale price."],
        "alt_text": {"logo": "Vape Bar USA logo", "hero_image": "Strawberry Shortcake 20K vape device"},
        "compliance_footer": f"{WARNING} 21+ only. Unsubscribe anytime.",
        "flags": ["Confirm physical mailing address before sending."],
    }
    candidate.update(overrides)
    return candidate


def _product_description():
    sentences = [
        "The Lost Mary MT35000 Turbo Disposable Vape is a sealed rechargeable device built for adult vapers aged 21+.",
        "Its manufacturer-listed specification includes up to 35,000 puffs, with performance depending on the selected mode.",
        "The prefilled pod holds 18 mL of e-liquid and is not refillable.",
        "Nicotine strength is listed by the manufacturer as 5% (50 mg/mL).",
        "A 1000 mAh battery supports USB-C charging between sessions.",
        "A blend-in display keeps the front of the device clean while showing useful information.",
        "The compact body measures 106 x 43 x 23 mm, making it easy to carry.",
        "Polar Mint is one of the supplied flavor options for this parent product.",
        "The product listing should present only verified manufacturer specifications and avoid unsupported claims.",
        "Adult customers should review the nicotine warning and local shipping restrictions before ordering.",
        "We stock the Lost Mary MT35000 Turbo at VapeBarUSA.com, your Vape Online Store for adult shoppers.",
        "Before you order, check the specifications and shipping restrictions on this page.",
    ]
    html_parts = ["<h2>Lost Mary MT35000 Turbo overview</h2><p>"]
    words = 0
    paragraphs = []
    while words < 560:
        para = " ".join(sentences)
        paragraphs.append("<p>" + para + "</p>")
        words += len(para.split())
    html_parts.append("</section>".join(paragraphs))
    html_parts.append("<h2>Specifications and support</h2><h3>Specifications</h3><ul><li>Puffs: up to 35,000 (mode-dependent)</li>"
                      "<li>E-liquid: 18 mL prefilled</li><li>Nicotine: 5% (50 mg/mL)</li>"
                      "<li>Battery: 1000 mAh USB-C</li><li>Size: 106 x 43 x 23 mm</li></ul>")
    html_parts.append(f"<p>{WARNING} 21+ only.</p>")
    return "".join(html_parts)


def _product_candidate(**overrides):
    candidate = {
        "meta_title": "Lost Mary MT35000 Turbo Vape | 35,000 Puffs",
        "meta_description": (
            "Shop the Lost Mary MT35000 Turbo disposable vape with up to 35,000 puffs, 18 mL e-liquid, "
            "1000 mAh USB-C battery and Polar Mint flavor. 21+ only."
        ),
        "description_html": _product_description(),
        "faqs": [
            {"question": "How many puffs does the Lost Mary MT35000 Turbo deliver?",
             "answer": "The manufacturer lists up to 35,000 puffs, depending on the mode you use."},
            {"question": "How much e-liquid does it hold?",
             "answer": "It comes prefilled with 18 mL of e-liquid and is not refillable."},
            {"question": "What nicotine strength is listed?",
             "answer": "The manufacturer lists 5% (50 mg/mL) nicotine strength."},
        ],
        "image_alt_text": "Lost Mary MT35000 Turbo disposable vape in Polar Mint",
        "category_recommendations": ["Disposable Vapes", "Lost Mary"],
        "internal_links": [{"label": "Lost Mary collection", "url": "/collections/lost-mary"}],
        "flags": ["Confirm shipping restrictions before publishing."],
    }
    candidate.update(overrides)
    return candidate


class FakeResponse:
    def __init__(self, status_code, body):
        self.status_code = status_code
        self._body = body
        self.headers = {}
        self.text = json.dumps(body)
        self.request = httpx.Request("POST", ai_client.GROQ_CHAT_URL)

    def json(self):
        return self._body


def _ok(content):
    return FakeResponse(200, {"choices": [{"message": {"content": content}}], "usage": {}})


class AIClientTests(unittest.TestCase):
    def test_missing_api_key(self):
        with self.assertRaises(AIError) as ctx:
            ai_client.chat_json("sys", "user", settings={"groq_api_key": "", "groq_model": "m"})
        self.assertEqual(ctx.exception.code, "missing_api_key")
        self.assertIn("Settings", ctx.exception.message)

    def test_invalid_api_key_401(self):
        resp = FakeResponse(401, {"error": {"message": "Invalid API Key"}})
        with patch("app.ai_client.httpx.post", return_value=resp) as mock_post, \
             patch("app.ai_client.time.sleep"):
            with self.assertRaises(AIError) as ctx:
                ai_client.chat_json("sys", "user", settings=TEST_SETTINGS)
        self.assertEqual(ctx.exception.code, "invalid_api_key")
        self.assertEqual(ctx.exception.status_code, 401)
        self.assertEqual(mock_post.call_count, 1)
        self.assertNotIn(TEST_SETTINGS["groq_api_key"], json.dumps(ctx.exception.to_dict()))

    def test_valid_connection_settings_test(self):
        resp = MagicMock(status_code=200)
        resp.json.return_value = {"data": [{"id": "llama-3.3-70b-versatile"}]}
        with patch("httpx.get", return_value=resp):
            ok, msg = settings_store_module.test_groq_connection(TEST_SETTINGS)
        self.assertTrue(ok)
        self.assertIn("Key works", msg)

    def test_connection_invalid_key(self):
        resp = MagicMock(status_code=401)
        with patch("httpx.get", return_value=resp):
            ok, msg = settings_store_module.test_groq_connection(TEST_SETTINGS)
        self.assertFalse(ok)
        self.assertIn("401", msg)

    def test_rate_limit_retries_then_succeeds(self):
        responses = [
            FakeResponse(429, {"error": {"message": "rate limited"}}),
            _ok(json.dumps({"ok": True})),
        ]
        with patch("app.ai_client.httpx.post", side_effect=responses) as mock_post, \
             patch("app.ai_client.time.sleep") as mock_sleep:
            parsed, meta = ai_client.chat_json("sys", "user", settings=TEST_SETTINGS)
        self.assertEqual(parsed, {"ok": True})
        self.assertEqual(mock_post.call_count, 2)
        self.assertEqual(meta["attempts"], 2)
        mock_sleep.assert_called_once()

    def test_rate_limit_exhausted(self):
        resp = FakeResponse(429, {"error": {"message": "rate limited"}})
        with patch("app.ai_client.httpx.post", return_value=resp), \
             patch("app.ai_client.time.sleep"):
            with self.assertRaises(AIError) as ctx:
                ai_client.chat_json("sys", "user", settings=TEST_SETTINGS, max_retries=2)
        self.assertEqual(ctx.exception.code, "rate_limited")

    def test_5xx_retries_then_unavailable(self):
        resp = FakeResponse(503, {"error": {"message": "down"}})
        with patch("app.ai_client.httpx.post", return_value=resp) as mock_post, \
             patch("app.ai_client.time.sleep"):
            with self.assertRaises(AIError) as ctx:
                ai_client.chat_json("sys", "user", settings=TEST_SETTINGS, max_retries=2)
        self.assertEqual(ctx.exception.code, "upstream_unavailable")
        self.assertEqual(mock_post.call_count, 3)

    def test_timeout(self):
        with patch("app.ai_client.httpx.post", side_effect=httpx.ReadTimeout("slow")), \
             patch("app.ai_client.time.sleep"):
            with self.assertRaises(AIError) as ctx:
                ai_client.chat_json("sys", "user", settings=TEST_SETTINGS, max_retries=1)
        self.assertEqual(ctx.exception.code, "timeout")

    def test_invalid_json_triggers_correction_round_trip(self):
        responses = [
            FakeResponse(200, {"choices": [{"message": {"content": "not json at all"}}]}),
            _ok(json.dumps({"ok": True})),
        ]
        with patch("app.ai_client.httpx.post", side_effect=responses) as mock_post, \
             patch("app.ai_client.time.sleep"):
            parsed, meta = ai_client.chat_json("sys", "user", settings=TEST_SETTINGS)
        self.assertEqual(parsed, {"ok": True})
        self.assertEqual(meta["correction_rounds"], 1)
        self.assertEqual(mock_post.call_count, 2)
        second_payload = mock_post.call_args_list[1].kwargs["json"]
        self.assertIn("failed validation", second_payload["messages"][-1]["content"])

    def test_invalid_json_twice_returns_structured_error(self):
        bad = FakeResponse(200, {"choices": [{"message": {"content": "still not json"}}]})
        with patch("app.ai_client.httpx.post", return_value=bad) as mock_post, \
             patch("app.ai_client.time.sleep"):
            with self.assertRaises(AIError) as ctx:
                ai_client.chat_json("sys", "user", settings=TEST_SETTINGS)
        self.assertEqual(ctx.exception.code, "invalid_ai_output")
        self.assertEqual(mock_post.call_count, 2)

    def test_validator_failure_is_sent_back_for_correction(self):
        calls = {"n": 0}

        def validator(data):
            if data.get("value") != "good":
                raise ValueError("value must be good")

        responses = [
            _ok(json.dumps({"value": "bad"})),
            _ok(json.dumps({"value": "good"})),
        ]
        with patch("app.ai_client.httpx.post", side_effect=responses) as mock_post, \
             patch("app.ai_client.time.sleep"):
            parsed, meta = ai_client.chat_json("sys", "user", settings=TEST_SETTINGS, validator=validator)
        self.assertEqual(parsed["value"], "good")
        self.assertEqual(meta["correction_rounds"], 1)
        self.assertEqual(mock_post.call_count, 2)


class EmailEndpointTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.patch_generated = patch("app.ai_workflows.GENERATED_DIR", Path(self.tmp.name))
        self.patch_generated.start()
        self.addCleanup(self.patch_generated.stop)
        self.patch_main_generated = patch("app.main.GENERATED_DIR", Path(self.tmp.name))
        self.patch_main_generated.start()
        self.addCleanup(self.patch_main_generated.stop)

    def _payload(self, **overrides):
        payload = {
            "campaign_name": "Strawberry Shortcake Price Drop",
            "product_name": "Strawberry Shortcake Fruitia X Fifty Bar 20K",
            "original_price": 21.99,
            "discounted_price": 16.99,
            "audience_segments": ["Engaged 120D", "Active on site"],
            "minimum_age": 21,
            "exclude_unengaged": True,
        }
        payload.update(overrides)
        return payload

    def test_email_generate_success_with_mocked_groq(self):
        responses = [_ok(json.dumps(_email_candidate()))]
        with patch("app.ai_client.httpx.post", side_effect=responses) as mock_post, \
             patch("app.ai_client.load_settings", return_value=TEST_SETTINGS), \
             patch("app.ai_client.time.sleep"):
            r = client.post("/email/generate", json=self._payload())
        self.assertEqual(r.status_code, 200, r.text)
        data = r.json()
        self.assertTrue(data["passed"])
        self.assertTrue(data["ai_generated"])
        self.assertTrue(data["human_approval_required"])
        self.assertFalse(data["auto_send"])
        c = data["campaign"]
        self.assertEqual(c["status"], "DRAFT_HUMAN_APPROVAL_REQUIRED")
        self.assertTrue(c["qa"]["fact_consistency"]["passed"])
        self.assertTrue(c["qa"]["content_compliance"]["passed"])
        self.assertTrue(c["qa"]["campaign_validation"]["passed"])
        self.assertEqual(len(c["subjects"]), 2)
        self.assertEqual(c["product"], "Strawberry Shortcake Fruitia x Fifty Bar 20K Vape")
        # CTA URLs come from locked UTM links, not from the model.
        self.assertIn("utm_source=klaviyo", c["cta"]["primary_url"])
        self.assertIn("utm_content=hero_cta", c["cta"]["primary_url"])
        self.assertIn("utm_campaign=strawberry_shortcake_price_drop_", c["cta"]["primary_url"])
        # Download URL is saved and served.
        self.assertTrue(data["download"]["url"].startswith("/generated/"))
        dl = client.get(data["download"]["url"])
        self.assertEqual(dl.status_code, 200)
        saved = dl.json()
        self.assertEqual(saved["campaign_id"], c["campaign_id"])
        self.assertTrue(c.get("draft_id"))
        self.assertEqual(saved.get("draft_id"), c["draft_id"])
        # Model received a fact-locked brief, not a request to copy static JSON.
        call = mock_post.call_args
        self.assertEqual(call.kwargs["json"]["model"], TEST_SETTINGS["groq_model"])
        prompt_text = call.kwargs["json"]["messages"][1]["content"]
        self.assertIn("facts_locked", prompt_text)
        self.assertIn("20000", prompt_text)
        self.assertIn("utm_content=hero_cta", prompt_text)
        # Request includes response_format and Authorization header.
        self.assertEqual(call.kwargs["json"]["response_format"], {"type": "json_object"})
        self.assertIn("Bearer gsk_test", call.kwargs["headers"]["Authorization"])

    def test_email_missing_key_returns_clear_error_not_static_copy(self):
        with patch("app.ai_client.load_settings", return_value={"groq_api_key": "", "groq_model": "m"}):
            r = client.post("/email/generate", json=self._payload())
        self.assertEqual(r.status_code, 503)
        data = r.json()
        self.assertFalse(data["passed"])
        self.assertFalse(data["ai_generated"])
        self.assertEqual(data["error"]["code"], "missing_api_key")
        self.assertIn("Settings", data["error"]["message"])
        self.assertNotIn("campaign", data)
        self.assertEqual(list(Path(self.tmp.name).iterdir()), [])

    def test_email_price_mismatch_is_rejected_and_corrected(self):
        candidate = _email_candidate()
        candidate["body_sections"][0]["copy"] = candidate["body_sections"][0]["copy"].replace("$16.99", "$17.99")
        # Both the first response and the corrected response keep the wrong price.
        responses = [_ok(json.dumps(candidate)), _ok(json.dumps(candidate))]
        with patch("app.ai_client.httpx.post", side_effect=responses) as mock_post, \
             patch("app.ai_client.load_settings", return_value=TEST_SETTINGS), \
             patch("app.ai_client.time.sleep"):
            r = client.post("/email/generate", json=self._payload())
        self.assertEqual(r.status_code, 502)
        data = r.json()
        self.assertFalse(data["passed"])
        self.assertEqual(data["error"]["code"], "invalid_ai_output")
        self.assertIn("not a locked price", data["error"]["details"]["reason"])
        self.assertEqual(mock_post.call_count, 2)
        self.assertNotIn("campaign", data)
        self.assertEqual(list(Path(self.tmp.name).iterdir()), [])

    def test_email_price_mismatch_corrected_on_second_round(self):
        bad = _email_candidate()
        bad["body_sections"][0]["copy"] = bad["body_sections"][0]["copy"].replace("$16.99", "$17.99")
        good = _email_candidate()
        responses = [_ok(json.dumps(bad)), _ok(json.dumps(good))]
        with patch("app.ai_client.httpx.post", side_effect=responses) as mock_post, \
             patch("app.ai_client.load_settings", return_value=TEST_SETTINGS), \
             patch("app.ai_client.time.sleep"):
            r = client.post("/email/generate", json=self._payload())
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(mock_post.call_count, 2)
        self.assertEqual(r.json()["campaign"]["generated_by"]["correction_rounds"], 1)

    def test_email_unknown_product_rejected_without_ai_call(self):
        with patch("app.ai_client.chat_json") as mock_chat:
            r = client.post("/email/generate", json=self._payload(product_name="Mystery Vape 999K"))
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["error"]["code"], "unknown_product")
        mock_chat.assert_not_called()

    def test_email_invalid_prices_rejected(self):
        r = client.post("/email/generate", json=self._payload(discounted_price=99.0))
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["error"]["code"], "validation_error")

    def test_email_requires_age_and_unengaged_exclusion(self):
        r = client.post("/email/generate", json=self._payload(minimum_age=18))
        self.assertEqual(r.status_code, 400)
        r = client.post("/email/generate", json=self._payload(exclude_unengaged=False))
        self.assertEqual(r.status_code, 400)

    def test_email_prohibited_claim_rejected(self):
        bad = _email_candidate()
        bad["headline"] = "A healthier choice"
        responses = [_ok(json.dumps(bad)), _ok(json.dumps(bad))]
        with patch("app.ai_client.httpx.post", side_effect=responses), \
             patch("app.ai_client.load_settings", return_value=TEST_SETTINGS), \
             patch("app.ai_client.time.sleep"):
            r = client.post("/email/generate", json=self._payload())
        self.assertEqual(r.status_code, 502)
        self.assertIn("prohibited claim", r.json()["error"]["details"]["reason"].lower())

    def test_email_upstream_429_exhausted(self):
        resp = _ok("{}")
        resp.status_code = 429
        resp._body = {"error": {"message": "rate limited"}}
        with patch("app.ai_client.httpx.post", return_value=resp), \
             patch("app.ai_client.load_settings", return_value=TEST_SETTINGS), \
             patch("app.ai_client.time.sleep"):
            r = client.post("/email/generate", json=self._payload())
        self.assertEqual(r.status_code, 502)
        self.assertEqual(r.json()["error"]["code"], "rate_limited")
        self.assertNotIn("campaign", r.json())

    def _fact_sheet(self, **overrides):
        sheet = {
            "product_name": "Blue Razz Ice Geek Bar Pulse X2 Disposable Vape",
            "specs": {
                "puffs": "Up to 50,000 puffs (Regular mode)",
                "e_liquid_ml": 18,
                "nicotine": "5% (50 mg/mL)",
                "battery_mah": 1000,
                "coil": "0.6 ohm dual mesh",
                "charging": "USB-C",
            },
            "original_price": 29.99,
            "discounted_price": 24.99,
            "product_url": "https://vapebarusa.com/products/geek-bar-pulse-x2-disposable-vape",
            "collection_url": "https://vapebarusa.com/collections/geek-bar-pulse-x2",
            "restricted_states": ["AR", "CA", "CT", "DC", "GA", "HI"],
            "source": "manufacturer fact sheet checked 2026-12-15",
        }
        sheet.update(overrides)
        return sheet

    def _fact_sheet_payload(self, **overrides):
        payload = {
            "campaign_name": "Geek Bar Pulse X2 Price Drop",
            "audience_segments": ["Engaged 120D"],
            "minimum_age": 21,
            "exclude_unengaged": True,
            "fact_sheet": self._fact_sheet(),
        }
        payload.update(overrides)
        return payload

    def _fact_sheet_candidate(self):
        candidate = _email_candidate()
        candidate["body_sections"][0]["copy"] = (
            "Blue Razz Ice Geek Bar Pulse X2 is now $24.99, down from $29.99, so you save $5.00. "
            "It delivers up to 50,000 puffs with 18 mL of e-liquid, 5% (50 mg/mL) nicotine and a 1000 mAh battery. "
            f"{WARNING} 21+ only."
        )
        candidate["headline"] = "Geek Bar Pulse X2 is now $24.99"
        candidate["subjects"][0]["text"] = "Geek Bar Pulse X2 is now $24.99"
        # Replace any other stale prices in previews/body/design copy.
        return json.loads(json.dumps(candidate)
                          .replace("$16.99", "$24.99")
                          .replace("$21.99", "$29.99"))

    def test_email_fact_sheet_accepts_new_product(self):
        candidate = self._fact_sheet_candidate()
        with patch("app.ai_client.httpx.post", return_value=_ok(json.dumps(candidate))) as mock_post, \
             patch("app.ai_client.load_settings", return_value=TEST_SETTINGS), \
             patch("app.ai_client.time.sleep"):
            r = client.post("/email/generate", json=self._fact_sheet_payload())
        self.assertEqual(r.status_code, 200, r.text)
        data = r.json()
        self.assertTrue(data["passed"])
        c = data["campaign"]
        self.assertEqual(c["product"], "Blue Razz Ice Geek Bar Pulse X2 Disposable Vape")
        self.assertEqual(c["original_price"], 29.99)
        self.assertEqual(c["sale_price"], 24.99)
        self.assertEqual(c["product_url"], "https://vapebarusa.com/products/geek-bar-pulse-x2-disposable-vape")
        self.assertIn("geek-bar-pulse-x2", c["cta"]["primary_url"])
        self.assertIn("geek-bar-pulse-x2", c["cta"]["secondary_url"])
        self.assertIn("50,000", json.dumps(c["facts_snapshot"]))
        # Raw output, model, timing and token usage are preserved for evidence.
        gen = c["generated_by"]
        self.assertEqual(gen["model"], TEST_SETTINGS["groq_model"])
        self.assertIn("raw_model_output", gen)
        self.assertIn("usage", gen)
        self.assertIn("duration_ms", gen)
        prompt_text = mock_post.call_args.kwargs["json"]["messages"][1]["content"]
        self.assertIn("Blue Razz Ice Geek Bar Pulse X2", prompt_text)
        self.assertIn('"product_url": "https://vapebarusa.com/products/geek-bar-pulse-x2-disposable-vape"', prompt_text)
        self.assertIn("restricted_states_draft", prompt_text)
        self.assertIn("AR", prompt_text)
        # Default locked product remains available when no fact_sheet is sent.
        self.assertEqual(ai_workflows.EMAIL_LOCKED_PRODUCT, "Strawberry Shortcake Fruitia x Fifty Bar 20K Vape")

    def test_email_fact_sheet_invented_spec_is_rejected(self):
        bad = self._fact_sheet_candidate()
        bad["body_sections"][0]["copy"] = bad["body_sections"][0]["copy"].replace("50,000", "99,000")
        responses = [_ok(json.dumps(bad)), _ok(json.dumps(bad))]
        with patch("app.ai_client.httpx.post", side_effect=responses), \
             patch("app.ai_client.load_settings", return_value=TEST_SETTINGS), \
             patch("app.ai_client.time.sleep"):
            r = client.post("/email/generate", json=self._fact_sheet_payload())
        self.assertEqual(r.status_code, 502)
        self.assertEqual(r.json()["error"]["code"], "invalid_ai_output")
        self.assertIn("not in the supplied fact sheet", r.json()["error"]["details"]["reason"])

    def test_email_fact_sheet_requires_complete_fields(self):
        cases = [
            {"fact_sheet": self._fact_sheet(specs={})},
            {"fact_sheet": self._fact_sheet(restricted_states=[])},
            {"fact_sheet": self._fact_sheet(product_url="https://example.com/placeholder")},
            {"fact_sheet": self._fact_sheet(restricted_states=["California"])},
            {"fact_sheet": self._fact_sheet(specs={"puffs": "VERIFY before use"})},
        ]
        for payload_overrides in cases:
            with patch("app.ai_client.chat_json") as mock_chat:
                r = client.post("/email/generate", json=self._fact_sheet_payload(**payload_overrides))
            self.assertEqual(r.status_code, 400, payload_overrides)
            self.assertEqual(r.json()["error"]["code"], "validation_error")
            mock_chat.assert_not_called()
        # Missing prices are rejected too.
        r = client.post("/email/generate", json={
            "campaign_name": "x", "audience_segments": ["Engaged 120D"],
            "minimum_age": 21, "exclude_unengaged": True,
            "fact_sheet": {k: v for k, v in self._fact_sheet().items()
                           if k not in ("original_price", "discounted_price")},
        })
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["error"]["code"], "validation_error")


class ProductEndpointTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.patch_generated = patch("app.ai_workflows.GENERATED_DIR", Path(self.tmp.name))
        self.patch_generated.start()
        self.addCleanup(self.patch_generated.stop)
        self.patch_main_generated = patch("app.main.GENERATED_DIR", Path(self.tmp.name))
        self.patch_main_generated.start()
        self.addCleanup(self.patch_main_generated.stop)

    def _payload(self, **overrides):
        payload = {
            "product_name": "Polar Mint",
            "flavor": "Polar Mint",
            "parent_sku": "PDT-3424",
            "source_verified": True,
        }
        payload.update(overrides)
        return payload

    def test_product_generate_success_with_mocked_groq(self):
        candidate = _product_candidate()
        # Ensure meta description length is in range for the test fixture.
        self.assertTrue(140 <= len(candidate["meta_description"]) <= 160, len(candidate["meta_description"]))
        with patch("app.ai_client.httpx.post", return_value=_ok(json.dumps(candidate))) as mock_post, \
             patch("app.ai_client.load_settings", return_value=TEST_SETTINGS), \
             patch("app.ai_client.time.sleep"):
            r = client.post("/products/generate", json=self._payload())
        self.assertEqual(r.status_code, 200, r.text)
        data = r.json()
        self.assertTrue(data["passed"])
        self.assertTrue(data["ai_generated"])
        self.assertTrue(data["human_approval_required"])
        self.assertFalse(data["auto_publish"])
        self.assertTrue(data["verified"])
        p = data["product"]
        self.assertEqual(p["parent_sku"], "PDT-3424")
        self.assertEqual(p["variant_sku"], "PDT-3424-PM")
        self.assertTrue(p["specs_verified"])
        self.assertEqual(p["bigcommerce_export"]["Product Visible"], "FALSE")
        self.assertEqual(p["bigcommerce_export"]["Product Code/SKU"], "PDT-3424")
        self.assertEqual(p["bigcommerce_export"]["Description"], candidate["description_html"])
        self.assertIn("5% (50 mg/mL)", json.dumps(p["verified_specs"]))
        # Estimates are kept separate from verified facts.
        self.assertIn("UNVERIFIED GUESSES", p["estimates"]["note"])
        self.assertTrue(data["qa"]["product_validation"]["passed"])
        self.assertTrue(data["qa"]["fact_consistency"]["verified_specs_only"])
        self.assertIn("no originality score", data["qa"]["quetext"])
        self.assertIn("HUMAN", data["qa"]["quetext"])
        self.assertTrue(data["download"]["url"].startswith("/generated/"))
        prompt_text = mock_post.call_args.kwargs["json"]["messages"][1]["content"]
        self.assertIn("verified_facts", prompt_text)
        self.assertIn("18 mL", prompt_text)
        self.assertIn("estimates_not_for_copy", prompt_text)
        # Verify sample spec values are not passed as verified for another product.
        self.assertNotIn("75,000", prompt_text)

    def test_product_never_marks_viho_verified(self):
        with patch("app.ai_client.chat_json") as mock_chat:
            r = client.post("/products/generate", json=self._payload(
                product_name="Viho Shadow 75K Disposable Pod", flavor="Strawberry Cupcake",
                parent_sku="PDT-3426"))
        self.assertEqual(r.status_code, 422)
        error = r.json()["error"]
        self.assertEqual(error["code"], "unverified_product")
        self.assertEqual(error["details"]["parent_sku"], "PDT-3426")
        self.assertIn("not verified", error["message"])
        self.assertFalse(r.json()["verified"] if "verified" in r.json() else False)
        mock_chat.assert_not_called()

    def test_product_source_unverified_rejected(self):
        with patch("app.ai_client.chat_json") as mock_chat:
            r = client.post("/products/generate", json=self._payload(source_verified=False))
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["error"]["code"], "manufacturer_not_verified")
        mock_chat.assert_not_called()

    def test_product_unknown_rejected(self):
        with patch("app.ai_client.chat_json") as mock_chat:
            r = client.post("/products/generate", json={"product_name": "Nonexistent Flavor 9000"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["error"]["code"], "unknown_product")
        mock_chat.assert_not_called()

    def test_product_invented_spec_is_rejected(self):
        bad = _product_candidate()
        bad["faqs"][0]["answer"] = "The manufacturer lists up to 99,000 puffs per device."
        responses = [_ok(json.dumps(bad)), _ok(json.dumps(bad))]
        with patch("app.ai_client.httpx.post", side_effect=responses), \
             patch("app.ai_client.load_settings", return_value=TEST_SETTINGS), \
             patch("app.ai_client.time.sleep"):
            r = client.post("/products/generate", json=self._payload())
        self.assertEqual(r.status_code, 502)
        data = r.json()
        self.assertEqual(data["error"]["code"], "invalid_ai_output")
        self.assertIn("not in the verified manufacturer specs", data["error"]["details"]["reason"])
        self.assertNotIn("product", data)

    def test_product_unsupported_price_is_rejected(self):
        bad = _product_candidate()
        bad["description_html"] = bad["description_html"].replace("</p>", " Now only $9.99.</p>", 1)
        with patch("app.ai_client.chat_json", side_effect=AIError("invalid_ai_output", "bad output", details={"reason": "not a supplied price"})):
            r = client.post("/products/generate", json=self._payload())
        self.assertEqual(r.status_code, 502)
        self.assertEqual(r.json()["error"]["code"], "invalid_ai_output")

    def test_product_missing_key_returns_clear_error(self):
        with patch("app.ai_client.load_settings", return_value={"groq_api_key": "", "groq_model": "m"}):
            r = client.post("/products/generate", json=self._payload())
        self.assertEqual(r.status_code, 503)
        data = r.json()
        self.assertEqual(data["error"]["code"], "missing_api_key")
        self.assertNotIn("product", data)
        self.assertEqual(list(Path(self.tmp.name).iterdir()), [])

    def test_product_invalid_ai_json(self):
        responses = [_ok("not valid json"), _ok("still not valid json")]
        with patch("app.ai_client.httpx.post", side_effect=responses), \
             patch("app.ai_client.load_settings", return_value=TEST_SETTINGS), \
             patch("app.ai_client.time.sleep"):
            r = client.post("/products/generate", json=self._payload())
        self.assertEqual(r.status_code, 502)
        self.assertEqual(r.json()["error"]["code"], "invalid_ai_output")
        self.assertNotIn("product", r.json())


class ProductContentQualityTests(unittest.TestCase):
    def _record(self, **overrides):
        rec = {
            "product_name": "Lost Mary MT35000 Turbo Disposable Vape",
            "h1": "Lost Mary MT35000 Turbo Disposable Vape",
            "meta_title": "Lost Mary MT35000 Turbo Vape | 35,000 Puffs",
            "meta_description": (
                "Shop the Lost Mary MT35000 Turbo disposable vape with up to 35,000 puffs, 18 mL e-liquid, "
                "1000 mAh USB-C battery and Polar Mint flavor. 21+ only."
            ),
            "slug": "lost-mary-mt35000-turbo-disposable-vape",
            "faqs": [{"question": "Q?", "answer": "A."}] * 3,
            "description_html": _product_description(),
            "specs": {"puffs": "Up to 35,000 puffs", "e_liquid": "18 mL"},
            "status": "FULLY_COMPLETED (CSV)",
            "source_verified": True,
        }
        rec.update(overrides)
        return rec

    def _statuses(self, rec):
        return {c["check"]: c["status"] for c in validate_product_seo(rec)}

    def test_valid_product_passes_new_content_checks(self):
        statuses = self._statuses(self._record())
        for key in ("product.h1", "product.h2", "product.description",
                    "product.brand_vapebarusa", "product.brand_vape_online_store",
                    "product.american_english", "product.we_you_tone",
                    "product.prohibited_claims"):
            self.assertEqual(statuses[key], "pass", key)

    def test_missing_brand_phrases_fail(self):
        rec = self._record()
        rec["description_html"] = rec["description_html"].replace("VapeBarUSA.com", "our shop").replace("Vape Online Store", "vape shop")
        statuses = self._statuses(rec)
        self.assertEqual(statuses["product.brand_vapebarusa"], "fail")
        self.assertEqual(statuses["product.brand_vape_online_store"], "fail")

    def test_missing_h1_and_h2s_fail(self):
        rec = self._record(description_html="<p>Just text with you and we. " + WARNING + " 21+ only.</p>",
                           h1="", product_name="")
        statuses = self._statuses(rec)
        self.assertEqual(statuses["product.h1"], "fail")
        self.assertEqual(statuses["product.h2"], "fail")

    def test_h1_tag_in_description_is_accepted_and_duplicate_fails(self):
        html = "<h1>Lost Mary MT35000 Turbo Disposable Vape</h1>" + _product_description()
        self.assertEqual(self._statuses(self._record(description_html=html, h1=""))["product.h1"], "pass")
        html2 = html.replace("<h2>", "<h1>Extra</h1><h2>", 1)
        self.assertEqual(self._statuses(self._record(description_html=html2, h1=""))["product.h1"], "fail")

    def test_british_spelling_and_missing_we_you_tone_fail(self):
        rec = self._record()
        rec["description_html"] = rec["description_html"].replace("flavor", "flavour").replace(" you ", " one ").replace(" your ", " the ")
        rec["description_html"] = rec["description_html"].replace("We ", "The store ").replace(" we ", " the store ")
        statuses = self._statuses(rec)
        self.assertEqual(statuses["product.american_english"], "fail")
        self.assertEqual(statuses["product.we_you_tone"], "fail")

    def test_quality_checks_are_also_available_individually(self):
        statuses = {c["check"]: c["status"] for c in validate_product_content_quality(self._record())}
        self.assertEqual(statuses["product.h1"], "pass")
        self.assertEqual(statuses["product.h2"], "pass")
        self.assertEqual(statuses["product.we_you_tone"], "pass")


class RoutingAndRegressionTests(unittest.TestCase):
    def test_existing_pages_still_render(self):
        for path in ["/", "/email-campaign", "/product-content", "/safety-checks", "/files", "/settings"]:
            r = client.get(path)
            self.assertEqual(r.status_code, 200, path)
        self.assertIn("Generate draft with AI", client.get("/email-campaign").text)
        self.assertIn("Generate draft with AI", client.get("/product-content").text)

    def test_generated_download_rejects_traversal_and_bad_names(self):
        r = client.get("/generated/..%2F..%2Fsettings.json")
        self.assertIn(r.status_code, (404, 400, 422))
        r = client.get("/generated/notjson.txt")
        self.assertEqual(r.status_code, 404)

    def test_existing_validate_and_products_routes_preserved(self):
        r = client.post("/email/validate", json={
            "original_price": 21.99, "discounted_price": 16.99, "minimum_age": 21,
            "audience_segments": ["Engaged 120D"], "exclude_unengaged": True,
        })
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()["auto_send"])
        r = client.get("/products")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["count"], 4)
        r = client.get("/downloads/email_campaign_json")
        self.assertEqual(r.status_code, 200)


if __name__ == "__main__":
    unittest.main()
