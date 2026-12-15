# Zada Zada Take-Home Assessment — Submission Guide

**Deadline (per brief):** 12/18/2026 12:00 PM IST · **Submit:** one Google Drive folder per test, view-only, to bharath@zadazada.com and santhosh@zadazada.com.
Upload `test1_email_marketing/` as Folder 1 and `test2_product_seo/` as Folder 2 (include each folder's `assets/` so the email mockup and product images render). This root README and `dashboard/` are supporting evidence — include the dashboard folder inside whichever folder you prefer, or as a third “code” folder with a pointer note.

## Folder map → brief deliverables

### Test 1 — `test1_email_marketing/` (AI email marketing)
| Required | File |
|---|---|
| One-page flow diagram | `flow_diagram.svg` (+ Mermaid in 01 §4) |
| Actual prompts/system instructions | `02_Prompts.md` (also `dashboard/app/prompts.py`) |
| Finished campaign: A/B subjects, preview, body | `03_Campaign_Strawberry_Shortcake_Price_Drop.md` §2–3 + `data/campaign_output.json` + `data/plain_text.txt` |
| Design mockup + alt text | `04_Email_Mockup.html` (open in browser; assets in `assets/`) |
| Segment definition (+ unengaged handling) | 03 §5 + `data/segment_definition.txt` |
| Completed QA checklist | `05_QA_Checklist_Completed.md` (+ checklist in 03 §8) |
| Time & cost; failure modes | `06_Time_Cost_Failure_Modes.md` |
| Link/UTM, benchmarks, results template, approvals | `data/links_utm.csv`, `data/benchmarks.csv`, `data/campaign_results.csv`, `data/approval_log.csv` |
| System explanation | `01_System_Overview.md` |

### Test 2 — `test2_product_seo/` (AI product addition)
| Required | File |
|---|---|
| System doc + flow diagram | `01_System_Overview.md` + `flow_diagram.svg` |
| Prompts/scripts/automations | `02_Prompts_and_Automation.md` + `dashboard/app/prompts.py`, `products_data.py` |
| 3 products fully completed, BigCommerce import-ready CSV | `data/BigCommerce_Import_ProvidedSchema_50col.csv` (exact supplied 50-col schema; 3 Products + 9 Variants + 4 Images; Visible=FALSE) — read import checklist in 01 §8 first |
| Original copy for the 3 | `content/<slug>_description.html` (CSV Description source) + `content/<slug>_summary.md` |
| All-10 sheet (keywords/meta/slug/placement) | `data/seo_sheet_all_10.csv` + `.xlsx`; keyword detail in `data/keyword_research.csv` |
| Specs (manufacturer-locked) | `data/product_specs.json` + `.csv` |
| Schema (Product + FAQ) | `schema/<slug>_schema.json` + `_snippet.html` ×3 |
| Plagiarism reports (3) | `reports/plagiarism_<slug>.md` — internal overlap done; **human Quetext still required (no score faked)** |
| Estimate for product #11 | `07_Estimate_Product_11.md` |
| Assumptions/gaps | `08_Assumptions_and_Data_Gaps.md` |

### Dashboard — `dashboard/` (working demo)
Run: `cd dashboard && pip install -r requirements.txt && uvicorn app.main:app --reload` → http://127.0.0.1:8000
Endpoints: starter `/email/validate`, `/products/validate`, `/qa/content` (kept compatible) **plus** `/email/generate`, `/products/generate`, `/products`, `/prompts`, `/approval/record`, `/downloads/<name>`, `/health`. There is **no send/publish endpoint** by design (`auto_send:false`, `auto_publish:false`).

## Tools used & honesty notes
- Agent/LLM copy under the documented prompts; local Python generation/validation/QA scripts; Google autocomplete (US) for keyword terms. **Not available/connected:** Klaviyo, Ahrefs/Semrush, Quetext, BigCommerce sandbox — each appears as a labelled human step with exact instructions, never as a fabricated result.
- No real customer data; segment counts (~5,550) are illustrative assumptions (PDF gave names only). Restricted-state lists are draft configs requiring legal confirmation. No competitor copy/images used in Test 2.
- Compliance everywhere: 21+, exact nicotine warning, no health/quit/safer claims (blocklist + human gates), state restrictions, human approval before any send/import.
