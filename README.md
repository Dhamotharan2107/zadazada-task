# Zada Zada assessment: AI email marketing + BigCommerce product SEO

Two take-home tasks plus a local demo dashboard. Each task has a finished example, the exact prompts used,
QA checks and clear notes on what could not be run live. Nothing sends email or publishes products on its own.

## Files
| File / folder | What it is |
|---|---|
| `test1_email_marketing/` | **Task 1:** email marketing system + finished Strawberry Shortcake campaign |
| `test2_product_seo/` | **Task 2:** product SEO system (BigCommerce) + 3 completed products |
| `dashboard/` | Local demo website showing both workflows |
| `README.md` | This guide |
| `requirements_comparison_matrix.md` | Comparison of user-requested brief/workflow doc vs. actual files; notes absent brief source. |
| `test1_email_marketing/tools_assumptions.md` | Tools and assumptions for Test 1 (Groq API, unittest, data files, key constraints). |
| `test2_product_seo/tools_assumptions.md` | Tools and assumptions for Test 2 (Groq API, unittest, data files, key constraints). |
| `test2_product_seo/helpful_content_rubric.md` | 10-point helpful-content self-assessment rubric (not a Google score). |
| `test2_product_seo/all_10_names_coverage.md` | Verification that all 10 supplied names cover keywords, volume/difficulty, collections, internal links, flavor+strength variants, and restricted-states draft lists (volume/difficulty are UNVERIFIED GUESS-labelled; restricted states are draft with no supplied source). |
| `submission/Test_1_Email_Marketing/` | Submission folder with live-run evidence, flow diagram, prompts, final outputs. |
| `submission/Test_2_Product_SEO/` | Submission folder with live-run evidence, flow diagram, prompts, final outputs. |

## Start here (reviewer tour)
| # | Open this | What it shows |
|---|---|---|
| 1 | `test1_email_marketing/04_Email_Mockup.html` | Finished email design (open in a browser) |
| 2 | `test1_email_marketing/03_Campaign_Strawberry_Shortcake_Price_Drop.md` | A/B subjects, preview text, copy, audience rules, UTM links |
| 3 | `test2_product_seo/data/seo_sheet_all_10.xlsx` | All 10 products: keywords, meta title, meta description, slug, category |
| 4 | `test2_product_seo/data/BigCommerce_Import_ProvidedSchema_50col.csv` | Draft import file: 3 products, 9 variants, 4 images |
| 5 | `dashboard/` | Run the 3 commands below and open http://127.0.0.1:8000 |

## Run the dashboard
```
cd dashboard
pip install -r requirements.txt
uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000. Needs Python 3.9 or newer.

What the UI does:
- Sticky green navigation bar (works on mobile too) with shortcuts to each workflow, checks and downloads.
- Pick Task 1, Task 2 or both, then click **Run QA report**.
- The report shows totals, a QA summary table, the draft on the left and the QA checks on the right.
- Every item has a verdict: **Pass**, **Needs review** or **Fail**.
- Download links give the email mockup, plain text, CSVs, SEO sheet, schemas and flow diagrams.
- **Pipeline page** (`/pipeline`): one connected flow — "Generate draft + run checks" runs every automatic step in one click, the approval stage shows live G1–G6 chips and links to the approval page, and the Klaviyo step stays visibly locked (with the exact blockers listed) until every gate is approved, a real CAN-SPAM mailing address is entered and a Klaviyo key is configured. After that it creates the Klaviyo template (and a draft campaign when a Klaviyo segment id is pasted) — it still never sends or schedules.
- The old JSON endpoints still work under `/email/*`, `/products/*` and `/qa/*` (see `/docs`).

The dashboard only creates drafts. There is no send or publish endpoint.

## Task 1: Email marketing
**Goal:** turn one campaign idea into a ready-to-send email draft.
**Finished run:** Strawberry Shortcake vape, price dropped from **$21.99 to $16.99**.

```
Idea -> Brief -> Lock product facts -> AI writes copy -> Email design -> Choose audience
     -> Automated checks -> Human approval -> Klaviyo draft
```

| File | What it contains |
|---|---|
| `01_System_Overview.md` | How the system works, step by step |
| `flow_diagram.svg` | One-page flow diagram |
| `02_Prompts.md` | The exact AI prompts used |
| `03_Campaign_Strawberry_Shortcake_Price_Drop.md` | The finished campaign |
| `04_Email_Mockup.html` | The email design |
| `05_QA_Checklist_Completed.md` | Quality checks before approval |
| `06_Time_Cost_Failure_Modes.md` | Time, cost, failure modes and learning loop |
| `07_Estimate_Product_11.md` | Estimate of effort for product #11 |
| `data/` | Campaign JSON, plain text, UTM links, segment rules, approval log, results template, tools_assumptions.md |

The AI never sends email. A person must approve it first (gates G1-G6).

## Task 2: Product SEO (BigCommerce)
**Goal:** add new products with original, SEO-ready content.
**Finished run:** 3 parent products fully completed; all 10 supplied products covered in the SEO sheet.

```
Product name -> Find keywords -> Get manufacturer specs -> Write original content
             -> Add images -> Choose categories -> Build CSV -> Checks -> Human approval
```

| Parent product | Flavors set up as variants |
|---|---|
| RAZ RYL Vue 70K Replacement Pod | Bitch Please!, Blueberry Watermelon, Blue Raz Blackberry, Blue Raz Dragonade, Pretty in Pink |
| Lost Mary MT35000 Turbo | Polar Mint, Strawberry Banana |
| Geek Bar Pulse X2 | Pink Berry Lemonade, Grape Slush |

Flavors are variants of one product, not separate products.

| File | What it contains |
|---|---|
| `01_System_Overview.md` | How the system works, step by step |
| `flow_diagram.svg` | One-page flow diagram |
| `02_Prompts_and_Automation.md` | The exact AI prompts used |
| `07_Estimate_Product_11.md` | Estimate of effort for product #11 |
| `08_Assumptions_and_Data_Gaps.md` | Every assumption made, written clearly |
| `data/BigCommerce_Import_ProvidedSchema_50col.csv` | Draft import file, ready for a test import |
| `data/seo_sheet_all_10.xlsx` / `.csv` | All 10 products: keywords, meta title, description, slug, category |
| `data/product_specs.json` / `.csv` | Specs taken from the manufacturer |
| `data/keyword_research.csv` | Keyword list with UNVERIFIED GUESS volume/difficulty numbers (Google autocomplete does not provide them) |
| `data/tools_assumptions.md` | Tools and assumptions for Test 2 |
| `content/` | Original descriptions for the 3 completed products |
| `schema/` | Product + FAQ structured data |
| `reports/` | Originality reports for the 3 products |
| `assets/images/` | Manufacturer product images |
| `helpful_content_rubric.md` | 10-point helpful-content self-assessment rubric |
| `all_10_names_coverage.md` | All-10-names coverage verification artifact |

## What the checks cover
Both tasks follow the same rules:

1. **Age:** adults 21+ only.
2. **Nicotine warning:** exact text - *"WARNING: This product contains nicotine. Nicotine is an addictive chemical."*
3. **Health claims:** none - nothing about quitting smoking or being safer than cigarettes.
4. **Shipping rules:** products are not promoted to states where they cannot be shipped.
5. **Specs and prices:** come only from the locked product facts / manufacturer source.
6. **Originality:** all copy is original; no competitor text or images copied.
7. **Human approval:** required before any send or import.

## Common changes
| I want to... | Go to |
|---|---|
| Change the email copy / subjects | `test1_email_marketing/03_Campaign_Strawberry_Shortcake_Price_Drop.md` |
| Change the email design | `test1_email_marketing/04_Email_Mockup.html` |
| Change AI prompts | `02_Prompts.md` in each task folder, and `dashboard/app/prompts.py` |
| Change dashboard form defaults | `dashboard/app/templates/index.html` |
| Change dashboard colours or layout | `dashboard/app/static/css/styles.css` |
| Change the product responses | `dashboard/app/products_data.py` |
| Add or edit a validation rule | `dashboard/app/validators.py` |
| Change downloadable files | `DOWNLOADS` in `dashboard/app/main.py` |
| Change the pipeline stages or Klaviyo push rules | `dashboard/app/pipeline.py` |
| Change what gets created in Klaviyo | `dashboard/app/klaviyo_client.py` |
| Change the pipeline page layout | `dashboard/app/templates/pipeline.html` + `dashboard/app/static/js/pipeline.js` |
| Change the SEO sheet or CSV | Files under `test2_product_seo/data/` |

## Known limits
Some tools were not available, so no results were faked:

| Tool | Status |
|---|---|
| Klaviyo | Not connected - ready-to-paste draft pack prepared instead |
| Ahrefs / Semrush | Not connected - keyword volume/difficulty numbers marked as unverified guesses |
| Quetext | Not run - reports include steps for a human to run it |
| BigCommerce | Not connected - CSV prepared and checked, ready for a test import |

Other notes:
- Segment counts in Task 1 are sample numbers (the brief gave segment names only).
- The restricted-state list is a draft and needs legal confirmation before use.
- Groq-backed AI generation is available in the dashboard when a Groq API key is configured in Settings. Email and product generation both use locked/verified source facts and validation checks, and outputs are saved as drafts requiring human review and approval. No automatic sending or publishing occurs. The static campaign/product deliverables in the assessment folders were produced under the same prompts without a paid API call; validators run locally.
- Automated checks catch a lot, but a person must still read every draft. A claim in new wording can slip past keyword checks.
- No real customer data was used anywhere.

## Submit
1. Upload `test1_email_marketing/` to Google Drive as **Folder 1**.
2. Upload `test2_product_seo/` to Google Drive as **Folder 2**.
3. Share both folders (view-only) with:
   - bharath@zadazada.com
   - santhosh@zadazada.com
4. Submit before **18 Dec 2026, 12:00 PM IST**.

Keep the `assets/` folders inside each task folder - the email mockup and product images need them.

## Recent additions (this session)
- **Connected pipeline page + Klaviyo draft push (`/pipeline`)** — "Generate draft + run checks" runs the AI draft and every automated check in one click; the Klaviyo stage is locked until all six human gates are APPROVED for the draft, a real CAN-SPAM address is entered and a Klaviyo key exists; it then creates only template/draft-campaign content in Klaviyo (no send/schedule/activate call exists). Routes: `GET /pipeline`, `GET /api/pipeline`, `POST /pipeline/email/run`, `POST /pipeline/klaviyo/push`; new modules `dashboard/app/pipeline.py` and `dashboard/app/klaviyo_client.py`; page `templates/pipeline.html` + `static/js/pipeline.js`.
- **H1 added to every completed product description** (`test2_product_seo/content/` and `submission/Test_2_Product_SEO/content/`), so the "H1" deliverable claim now matches the files.
- **Email asset content-type fix** — `/email-assets/vapebarusa_logo.webp` now serves `image/webp`, so the mockup's images render through the dashboard; two previously failing tests now pass.
- **Windows-safe settings permission test** — the POSIX `0o600` assertion is skipped on Windows (ACLs, not POSIX modes); the Groq connection helper import no longer gets collected as a pytest item. Suite result: **122 passed**.
- `requirements_comparison_matrix.md` — explicit note that brief PDF/workflow doc is absent from workspace.
- `test1_email_marketing/tools_assumptions.md` and `test2_product_seo/tools_assumptions.md` — per-test tools/assumptions notes.
- `test2_product_seo/helpful_content_rubric.md` — 10-point self-assessment rubric.
- `test2_product_seo/all_10_names_coverage.md` — all-10-names coverage verification.
- `submission/Test_1_Email_Marketing/` and `submission/Test_2_Product_SEO/` — submission folders with live-run evidence.