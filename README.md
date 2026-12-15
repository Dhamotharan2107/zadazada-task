# Zada Zada Assessment — README

## What is this?

This repository contains my work for the Zada Zada take-home test.
There are **2 tests**, plus a **demo dashboard**.

| Folder | What it is |
|---|---|
| `test1_email_marketing/` | **Test 1** — AI email marketing system + finished campaign |
| `test2_product_seo/` | **Test 2** — AI system to add products (BigCommerce) + finished products |
| `dashboard/` | Demo website showing how the systems work |

---

## How to submit

1. Upload `test1_email_marketing/` to Google Drive → **Folder 1**
2. Upload `test2_product_seo/` to Google Drive → **Folder 2**
3. Share both folders (view-only) with:
   - bharath@zadazada.com
   - santhosh@zadazada.com
4. Submit before: **18 Dec 2026, 12:00 PM IST**

> Keep the `assets/` folders inside — the email mockup and product images need them.

---

## Test 1 — Email Marketing

**Goal:** Build an AI system that turns one campaign idea into a ready-to-send email draft.
**Run done on:** Strawberry Shortcake vape — price dropped from **$21.99 to $16.99**.

### Files in this folder

| File | What it contains |
|---|---|
| `01_System_Overview.md` | How the system works, step by step |
| `flow_diagram.svg` | One-page flow diagram of the system |
| `02_Prompts.md` | The exact AI prompts I used |
| `03_Campaign_....md` | The finished campaign (subject lines A/B, preview text, full email copy, audience rules) |
| `04_Email_Mockup.html` | The email design — open it in a browser to see it |
| `05_QA_Checklist_Completed.md` | Quality checks done before approval |
| `06_Time_Cost_Failure_Modes.md` | Time taken, cost, and what can go wrong |
| `data/` | Campaign data, links/UTM tags, results template, approval log |

### Simple flow

Idea → Brief → AI writes copy → Email design → Choose audience → Automated checks → **Human approval** → Klaviyo draft

> The AI never sends email on its own. A person must approve first. Always.

---

## Test 2 — Product SEO (BigCommerce)

**Goal:** Build an AI system that adds new products to the store with original, SEO-ready content.
**Run done on:** 3 products fully completed in the CSV. All 10 products covered in the sheet.

### The 3 completed products

| Product | Flavors included |
|---|---|
| RAZ RYL Vue 70K Pod | Bitch Please!, Blueberry Watermelon, Blue Raz Blackberry, Blue Raz Dragonade, Pretty in Pink |
| Lost Mary MT35000 Turbo | Polar Mint, Strawberry Banana |
| Geek Bar Pulse X2 | Pink Berry Lemonade, Grape Slush |

### Files in this folder

| File | What it contains |
|---|---|
| `01_System_Overview.md` | How the system works, step by step |
| `flow_diagram.svg` | Flow diagram of the system |
| `02_Prompts_and_Automation.md` | The exact AI prompts I used |
| `data/BigCommerce_Import_....csv` | **The import file** — ready to upload to BigCommerce (hidden/draft) |
| `data/seo_sheet_all_10.xlsx` (+ `.csv`) | All 10 products: keywords, meta title, meta description, web address (slug), category |
| `data/product_specs.json` / `.csv` | Product specs taken from the manufacturer |
| `data/keyword_research.csv` | Keyword list with search numbers |
| `content/` | Original product descriptions written for the 3 products |
| `schema/` | Google structured data (Product + FAQ) for the 3 products |
| `reports/` | Originality (plagiarism) reports for the 3 products |
| `assets/images/` | Manufacturer product images |
| `07_Estimate_Product_11.md` | How long product #11 would take (~55–75 minutes) |
| `08_Assumptions_and_Data_Gaps.md` | Every assumption I made, written clearly |

### Simple flow

Product name → Find keywords → Get specs from manufacturer → Write original content → Add images → Place in categories → Build CSV file → Quality checks → **Human approval**

> Flavors are set up as *options* (variants) of one product — not separate products.

---

## Dashboard (Demo Website)

A small website that shows both systems working.

### How to run it

```bash
cd dashboard
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Then open: **http://127.0.0.1:8000**

### What you can do there

- **Email marketing page** — fill the form → validate the brief → generate the draft campaign
- **Product SEO page** — type a product flavor (example: `Polar Mint`) → generate its draft record
- **Quality control page** — compliance checklist
- Download buttons for the email mockup, CSV file, SEO sheet, and diagrams

> The dashboard only creates drafts. It does **not** send email and does **not** publish products.

---

## Rules followed in both tests

- Adults **21+ only**
- Exact nicotine warning shown: *"WARNING: This product contains nicotine. Nicotine is an addictive chemical."*
- **No health claims** — nothing about quitting smoking or being safer than cigarettes
- Products are **not promoted** to states where they cannot be shipped
- Product specs come only from the **manufacturer**
- All copy is **original** — no competitor text or images were copied

---

## Honest notes

Some tools were not available in my environment, so I did not fake their results:

| Tool | Status |
|---|---|
| Klaviyo | Not connected — I prepared a ready-to-paste draft pack instead |
| Ahrefs / Semrush | Not connected — keyword numbers are marked as estimates |
| Quetext | Not run — reports give instructions for a human to run it |
| BigCommerce | Not connected — CSV is prepared and checked, ready for a test import |

Other notes:

- Segment counts in Test 1 are **sample numbers** (the brief gave segment names only).
- The restricted-state list is a **draft** — it needs legal confirmation before use.
- No real customer data was used anywhere.

---

## Quick start for reviewers

1. **Test 1:** Open `test1_email_marketing/03_Campaign_....md`, then open `04_Email_Mockup.html` in a browser.
2. **Test 2:** Open `test2_product_seo/data/seo_sheet_all_10.xlsx`, then check `data/BigCommerce_Import_....csv`.
3. **Dashboard:** Run the 3 commands above and open http://127.0.0.1:8000
