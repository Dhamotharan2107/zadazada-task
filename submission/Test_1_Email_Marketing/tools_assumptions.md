# Tools and Assumptions — Test 1: Email Marketing

## Tools Used
- **Groq LLM** (`openai/gpt-oss-120b`) via `app.ai_client.chat_json` with `max_tokens=4500`, `temperature=0.4`
- **Python `unittest`** suite (`dashboard/tests/test_ai_integration.py`, `dashboard/tests/test_p1_qa.py`) — 109 tests passing
- **CSV/JSON data files** — `test1_email_marketing/data/campaign_output.json`, `test1_email_marketing/data/links_utm.csv`, `test1_email_marketing/data/benchmarks.csv`
- **Validator functions** — `validate_product_content_quality`, `validate_product_seo`, `check_content_compliance` from `dashboard/app/validators.py`
- **Report builder** — `dashboard/app/report_builder.py` — renders individual check cards, technical verdict, human approval gates
- **Node `npx` / `node --check`** — JS syntax validation for `dashboard/app/static/js/app.js`

## Assumptions
- The Groq model `openai/gpt-oss-120b` is available and rate-limited at ~8000 tokens/minute; 429 retries succeed after ~15–70s waiting.
- No live Klaviyo campaign/segment activation; Klaviyo settings are read-only connection test only.
- Physical mailing address is a placeholder ("123 Main Street, Placeholder, TX 00000") unless a real address is explicitly supplied; address check is automated, reachability is `not_performed` → technical verdict becomes `REVIEW`.
- Brief PDF and workflow process doc are absent from the workspace; comparison is made against the user's enumerated requirement list only.
- All price figures in email copy are locked to the submitted `original_price` / `discounted_price` from `campaign_output.json`; no other prices may appear.
- The ` physical_address` field in the email form, if left as `[PHYSICAL MAILING ADDRESS ...]`, causes a technical QA failure (verdict `FAIL`); a real address passes the physical-address check while link reachability remains `not_performed` (warn), making technical verdict `REVIEW`, not `PASS`.
- UTM campaign IDs use the send date: `2026_12_21` (changed from `2026_12_17` to be after the 18 Dec review period).
- No API keys, `.settings.json`, or generated local drafts containing secrets are printed or packaged in any output.

## Key Data Constraints
- Send date: **Monday, December 21, 2026, 11:00 AM ET** (after the 18 Dec review period).
- UTM campaign/term IDs: `2026_12_21` (all `03_Campaign...md`, `04_Email_Mockup.html`, `links_utm.csv`, `campaign_output.json`, `campaign_results.csv` updated accordingly).
- Two subject lines required, each ≤60 chars, both must include the sale price and "Strawberry Shortcake" / "Fifty Bar" branding.
- Compliance footer must contain the exact nicotine warning (`WARNING: This product contains nicotine. Nicotine is an addictive chemical.`) and the `21+` statement.
- CTA must have `primary_label` and `secondary_label`.
- Flags must include "Confirm physical mailing address before sending."

## Open Points (unresolved; do not present as verified)
- **Was-price conflict:** live site showed was **$24.99**, while the brief says **$21.99**. The campaign keeps the brief-supplied $21.99 → $16.99 offer and requires human confirmation.
- **Restricted-state list:** the draft list has **no supplied source**; legal/ops must confirm it before send.
- **URL spelling:** brief URL says `fiftybar`, store uses `fifty-bar`; the draft uses the store-style `fifty-bar` product URL pending human confirmation.

