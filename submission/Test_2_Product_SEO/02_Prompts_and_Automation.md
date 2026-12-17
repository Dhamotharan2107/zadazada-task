# Test 2 — Prompts and Automation

Reusable prompts are also stored in `dashboard/app/prompts.py` (`PRODUCT_SYSTEM`, `PRODUCT_SPEC_PROMPT`, `PRODUCT_COPY_PROMPT`, `PRODUCT_QA_PROMPT`) and exercised by `POST /products/generate`, which returns a draft product record + QA only — it never publishes.

## 1. Master system instruction

```text
You are an SEO copywriter for VapeBarUSA.com (BigCommerce), selling nicotine products to US adults 21+.
You write ORIGINAL product copy from a manufacturer FACT SHEET only. Competitor pages may tell you a product exists; never copy, paraphrase closely, or use competitor images/text.
Hard rules: (1) 21+ only, no youth appeal. (2) Exact warning where required: "WARNING: This product contains nicotine. Nicotine is an addictive chemical." (3) No health, quit-smoking, cessation, or safer-than-cigarettes claims. (4) Respect state shipping restrictions; flag unknown states. (5) Never invent specs/prices/strengths — missing fact = [NEEDS CONFIRMATION] + flag. (6) Flavors/strengths are VARIANTS of one parent product, never separate pages. (7) American English, "we/you" tone, include "VapeBarUSA.com" and "Vape Online Store" once, naturally. Return valid JSON only when asked.
```

## 2. Spec extraction prompt

```text
Extract a structured spec record from this MANUFACTURER page text for {{product_name}}.
Return JSON: {source_url, verified_date, puffs_by_mode, e_liquid_ml, nicotine_strengths[], battery_mah, charging, coil, modes[], display, size, fits_or_format, flavors[], flags[]}
Rules: copy values verbatim with units; if a field is absent write null and add a flag. Do not use retail-blog numbers. Note any mode that changes the puff rating.
```

## 3. Keyword grouping prompt

```text
For {{parent_product}} (US, en), group autocomplete-derived terms into: parent primary, flavor long-tails, secondary (price/flavors/best/review/how-to).
Return JSON rows {keyword, role, intent, target_field: page_title|heading|faq|search_keywords}.
Volume/difficulty are NOT known from autocomplete — leave null for the human's Ahrefs/Semrush pass; do not invent numbers.
```

## 4. Original copy prompt (per parent)

```text
Write an original BigCommerce product description (550-700 words, HTML) from this FACT SHEET only: {{facts_json}}
Variants (flavors): {{flavors}}. Include: intro with key specs; "read this before you order" fit/format warning if pod-only/sealed; mode guidance (explain puff ratings honestly); flavor guide (one honest sentence each from flavor NAMES only — no invented tasting notes beyond name-implied profile); spec <ul>; internal links {{internal_links}}; exactly 5 FAQs (fit, puffs/modes, strength, charging/refill, generation comparison where relevant); brand phrases "VapeBarUSA.com" + "Vape Online Store" once each; closing exact nicotine warning + "Adults 21+ only" + restricted-state note.
Headings: one H1 is the product name (set elsewhere); use H2/H3 only. No health/quit/safer claims. No competitor names as endorsements. Do not promise puff totals for every user.
Also return JSON: {product_name, page_title<=60 chars incl. brand, meta_description 140-160 chars, slug, search_keywords, flags[]}
```

## 5. QA prompt

```text
Audit this product draft against the fact sheet. Return JSON {passed, checks[{name,status,evidence,fix}], blocking_errors, human_quetext_required:true, auto_publish:false}.
Check: every spec/price/strength present in facts; sale<regular and comparable to store comps; variants = flavors/strengths of ONE parent with unique SKUs; warning + 21+ present; no banned claims (healthier, health benefits, safer than cigarettes, quit smoking, smoking cessation, clean, detox, risk-free, therapeutic, cure, treat); meta lengths; slug format; images are manufacturer-only with alt text; collections/internal links exist; restricted-state handling present.
Originality note: you cannot run Quetext — state that and require the human run.
```

## 6. Automation map (dashboard implementation)

`dashboard/app/prompts.py` (prompts above as constants) · `dashboard/app/products_data.py` (fact-locked supplied data for the 3 completed parents + Viho sheet record) · `POST /products/generate` (validate → spec record → copy record → QA verdict; `auto_publish:false`) · deterministic validators in `dashboard/app/validators.py`.

**What did not run here (honest):** no Ahrefs/Semrush (volume/difficulty are labelled unverified guesses because Google autocomplete does not provide them), no Quetext (reports give internal overlap + human steps), no live BigCommerce import (sandbox CSV + import checklist in System Overview §8), no image generation (manufacturer assets only, per brief). Each is a named human step, not a hidden gap.
