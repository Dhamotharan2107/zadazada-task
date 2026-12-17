# Tools and Assumptions — Test 2: Product SEO

## Tools Used
- **Groq LLM** (`openai/gpt-oss-120b`) via `app.ai_client.chat_json` with `max_tokens=4500`, `temperature=0.4`; initial product runs hit 429 rate limits (3 retries for RAZ, 4 for Geek, 1 for Lost Mary).
- **Python `unittest`** suite (`dashboard/tests/test_ai_integration.py`, `dashboard/tests/test_p1_qa.py`) — 109 tests passing.
- **CSV/JSON data files** — `test2_product_seo/data/seo_sheet_all_10.csv`, `test2_product_seo/data/keyword_research.csv`, `test2_product_seo/data/BigCommerce_Import_ProvidedSchema_50col.csv`, `test2_product_seo/data/product_specs.json`, `test2_product_seo/data/product_specs.csv`.
- **Validator functions** — `validate_product_content_quality`, `validate_product_seo`, `validate_product` from `dashboard/app/validators.py`.
- **AI workflow** — `dashboard/app/ai_workflows.py` — `generate_product_content` builds briefs from verified facts and calls `ai_client.chat_json`.
- **Report builder** — `dashboard/app/report_builder.py` — renders product report cards with technical verdict, human approval, product verification notes.
- **Node `npx` / `node --check`** — JS syntax validation for `dashboard/app/static/js/app.js`.

## Assumptions
- The Groq model `openai/gpt-oss-120b` is available and rate-limited at ~8000 tokens/minute; 429 retries succeed after ~15–70s. Initial product runs hit 429 three times (RAZ) and four times (Geek).
- Manufacturer specs are "verified" per `product_specs.json`/`product_specs.csv`; `VERIFY` flags in specs blob block generation until human confirmation.
- All 10 supplied product names map as flavor variants across 3 parent models (RAZ: 5 variants, Lost Mary: 2, Geek Bar: 2, Viho: 1 sheet-only). Viho's specs are image-heavy and not machine-readable; a human must transcribe before this parent is built.
- Keyword volumes/difficulties are **unverified guesses** (Google autocomplete does not provide volume or difficulty numbers); Ahrefs/Semrush are not connected. All such figures must be labelled "UNVERIFIED GUESS" and never presented as verified facts.
- Restricted states draft list is identical across all 10 entries: `AR, CA, CT, DC, GA, HI, LA, MA, ME, NE, NJ, NY, OH, OR, RI, SD, UT, VT` — **no source was supplied for this list**; labelled as draft; legal/ops must confirm before go-live.
- Product Visible=FALSE in BigCommerce import; no auto-publish endpoint exists. All generated content is draft for human approval only.
- Word count target for `description_html` is 550-700 words (aim 550-700). Live Groq outputs: Lost Mary 516 words (below target), Geek Bar 546 words (below target), RAZ 666 words (within target).
- H1 is satisfied by the supplied product name/H1; description must contain ≥2 unique non-empty H2 headings.
- American English heuristic: British spellings (flavour, colour, centre, etc.) are flagged for correction.
- "we/you" tone heuristic: copy must use both "we/our" and "you/your" wording.
- Nicotine warning must appear exactly as `WARNING: This product contains nicotine. Nicotine is an addictive chemical.` in description_html.
- "21+ only" statement must appear in description_html (typically in a `<small>` footer).
- No prohibited health/quit-smoking/detox/safer-than-cigarettes claims, no fake urgency, no guarantees.
- Brand phrases "VapeBarUSA.com" and "Vape Online Store" must appear exactly once and naturally in description_html.
- BigCommerce_Import_ProvidedSchema_50col.csv must remain 50 columns, 16 rows (3 Products + 9 Variants + 4 Images), Product Visible=FALSE.
- SEO sheet meta values must be consistent across `seo_sheet_all_10.csv`, `.xlsx`, and the BigCommerce import CSV description/page title/meta description fields.
- The `source_verified` field and status must be `FULLY_COMPLETED` for AI generation to proceed; otherwise a `WorkflowError("unverified_product")` is raised.

## Key Data Constraints
- Send date: **Monday, December 21, 2026, 11:00 AM ET** (consistent with Test 1 campaign).
- UTM campaign/term IDs: `2026_12_21` across all product SEO docs.
- Meta titles ≤60 chars; meta descriptions 140-160 chars.
- Description word count 550-700 (target); 450-800 accepted but flagged.
- Each product must have 3-5 FAQs with non-empty question+answer pairs.
- Slug format: lowercase letters, digits, single hyphens only; must be unique across all 10 supplied rows.
- Variant SKUs must be unique per parent; duplicate SKUs across records cause test failures.
- All product copy must be original; Quetext originality run (>=95%) required before publishing (not faked in automated checks).
- Viho parent (PDT-3426) is sheet-only; its description must not carry unverified 75,000-puff claims until a human transcribes from the official VIHO spec sheet.
- Live run evidence is not part of the final submission folder; the final deliverables are listed in `submission/Test_2_Product_SEO/`.