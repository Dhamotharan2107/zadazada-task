# Test 2 — AI-Assisted Product Addition System (Vape Bar USA, BigCommerce)

## 1. What the system does

Turns a supplied product name into a **draft, import-ready BigCommerce product** with original SEO copy — and stops at human approval. Nothing publishes itself. The run in this folder covers all 10 supplied names in the planning sheet and fully completes 3 parent products in the CSV:

| Parent (CSV Product row) | Supplied names as variants | Parent SKU | Slug |
|---|---|---|---|
| RAZ RYL Vue 70K Replacement Pod | #1 Bitch Please! · #2 Blueberry Watermelon · #3 Blue Raz Blackberry · #4 Blue Raz Dragonade · #5 Pretty in Pink* | PDT-3423 | `raz-ryl-vue-70k-replacement-pod` |
| Lost Mary MT35000 Turbo | #6 Polar Mint · #7 Strawberry Banana | PDT-3424 | `lost-mary-mt35000-turbo-disposable-vape` |
| Geek Bar Pulse X2 | #9 Pink Berry Lemonade · #10 Grape Slush | PDT-3425 | `geek-bar-pulse-x2-disposable-vape` |
| Viho Shadow 75K Pod (sheet only) | #8 Strawberry Cupcake | PDT-3426 (reserved) | `viho-shadow-75k-disposable-pod` |

\* #5 was supplied as “Kit”; built as a pod flavor variant per “flavors = variants of one product” — ops must confirm pod vs kit before live (see `08_Assumptions_and_Data_Gaps.md`). Flavors/strengths are **variants of one product**, never separate product pages.

## 2. Pipeline

**Supplied name → Google-autocomplete keyword grouping (US) → Manufacturer spec extraction (structured JSON) → Original copy (title/H1/H2/FAQs/meta/slug) → Manufacturer images (filename + alt) → Collection/internal-link placement → Product+FAQ schema → BigCommerce CSV (draft, Product Visible=FALSE) → QA (spec diff, claims blocklist, price sanity, states, internal originality check) → Human approval + human Quetext run → Import (human, sandbox)**

Competitor pages were used **only** to know which products/flavors exist (the supplied list already did that). No competitor description text or images were copied; copy was written from fact sheets in a “we/you”, American-English voice, aiming at Google Helpful Content (first-hand-style fit guidance, honest mode/puff caveats, no filler).

## 3. Keyword research (honest method)

- Terms were harvested from **Google autocomplete (US, en)** on 2026-12-15 for each parent + flavor (e.g. “lost mary mt35000 turbo flavors / price / best flavors”, “geek bar pulse x2 best flavors / price”, “raz vue 70k pod flavors”, “viho shadow 75k pod/kit”).
- **Search volume/difficulty in `data/keyword_research.csv` are UNVERIFIED GUESSES**, because Google autocomplete does not provide volume or difficulty and Ahrefs/Semrush were not connected in this environment. They are labelled as unverified guesses in every row and must be validated before spending. Parent terms rank the parent page; flavor long-tails support variant headings/FAQs/search keywords without creating thin duplicate pages.
- Meta titles ≤60 chars and descriptions 130–160 chars in `data/seo_sheet_all_10.csv/.xlsx` (verified by script).

## 4. Spec extraction — manufacturer only

`data/product_specs.json` (one record per parent: puffs, mL, nicotine, battery, coil, fit/modes, size where published) + `data/product_specs.csv` (field-level source URL, verified date, flags). Sources: official Lost Mary page (`lostmary.com/product/mt35000-turbo.html`), Geek Bar (`geekbar.com/product/PULSE-X-2.html`), RAZ RYL Vue 70K listing (`raz-vape.com/...` — that storefront discloses it is an independent US store, so RAZ pod-cell/fit figures are flagged VERIFY_BEFORE_LIVE), VIHO Shadow (image-heavy page; sheet-only, verify before build). Anything the manufacturer does not publish is flagged, never invented (e.g. Lost Mary charge time; Geek Pulse-mode puff figure is labelled retailer consensus).

## 5. Original content

Per completed parent: `content/<slug>_description.html` (the exact HTML placed in the CSV Description column, ~575–670 words: intro, fit/mode guidance, flavor guide, spec list, internal links, 5 FAQs, warning footer), `content/<slug>_summary.md` (title/meta/H1/H2s/collections/images/schema map), and `schema/<slug>_schema.json` + `_snippet.html` (Product + FAQPage @graph; offers per variant SKU; sandbox availability `PreOrder` until live).

Brand keywords “VapeBarUSA.com” and “Vape Online Store” appear naturally once per description. Content standards built into the prompt: American English, we/you tone, no health claims, exact nicotine warning, state-restriction note.

## 6. Images

Manufacturer assets only, saved under `assets/images/` with descriptive filenames + alt text (SEO sheet + CSV Image Description). RAZ banner (800×800) and VIHO low-res image (253×574) carry explicit “get a plain packshot / hi-res” flags before live. No competitor images.

## 7. Store placement, variants, prices

- **Placement** (verified against the live store sitemap): parent collections + puff-count collections + `disposable-vape`; internal links point to existing collections/products (e.g. Rocket Freeze MT35000, Pink Berry Lemonade Pulse X, Bitch Please! Classic 35K) — full map in SEO sheet.
- **Variants:** one Flavor dropdown per parent (`Type=Dropdown|Name=Flavor|Value=…`), unique variant SKUs, 100 stock / low-stock 10 / by-product tracking mirroring the supplied sample export.
- **Price sanity** (sale vs comparable live listings): RAZ pod $21.99→$18.99 (Vue 50K pod $19.99 was $24.99; spec-list $19.99) · Lost Mary $24.99→$20.99 (= existing MT35000 listings) · Pulse X2 $29.99→$24.99 (= Blue Razz Bull X2 $24.99) · Viho pod sheet-only $19.99→$14.99 (=GXstore pod comparable; verify). Retail/Cost = 0 like the sample export; fill cost before live margin checks.
- **Draft safety:** `Product Visible=FALSE`, Channels=1, New condition, no UPC/brand IDs invented (blank like samples — map real Brand/Category IDs at import).

## 8. BigCommerce CSV — read this before importing

`data/BigCommerce_Import_ProvidedSchema_50col.csv` uses the **exact 50 headers** from the supplied export sheet. Row types: `Product` (parent; Description/Page Title/URL/Meta/thumbnail) → `Variant` rows (SKU + Flavor option + price/sale + variant image) → `Image` rows (gallery, linked by parent SKU). 16 rows total: 3 Products, 9 Variants, 4 Images. New SKUs continue the sample sequence (…PDT-3422 → PDT-3423…).

Before a real import a human must: (1) confirm winning row-type/Options dialect in a BigCommerce sandbox (this file follows the legacy template dialect `Type=Dropdown|Name=Flavor|Value=…`); (2) map Category names→IDs and fill Brand ID/weight units (Lost Mary dimensions entered as published mm — convert if the store uses inches); (3) import as **draft**, preview, then delete/replace the duplicate test. That sandbox test — not blind faith — is the “import-ready” claim.

## 9. QA gates (human always decides)

| Gate | Check | Status in this run |
|---|---|---|
| S1 Specs vs manufacturer | Field-level diff prompt + CSV flags | Done for LM/Geek/RAZ with flags listed; VIHO held at sheet |
| S2 Copy originality | Internal 8-gram overlap (reports/) + **human Quetext ≥95%** | Internal: RAZ 3.23% / LM 1.08% / Geek 0.52% shared 8-grams (spec phrases). **Quetext NOT run — no access; human must run + save PDF** |
| S3 Claims/compliance | Blocklist (healthier/quit/safer…), warning present, 21+ | Pass by scan; human read at approval |
| S4 Price/variant sanity | Sale<regular, unique SKUs, variants under parent | Pass (script-verified) |
| S5 States/images/links | Restricted list configurable; manufacturer images + alts; internal URLs exist in sitemap | Pass with legal-confirm flag |

## 10. Failure modes this mix was chosen to expose

Many-flavor parent (RAZ 5) → variant dropdown, not 5 pages · “Kit vs Pod” naming trap (#5) → flagged, not silently priced · Strength trap (Lost Mary 20 mg exists on store for other flavors) → only manufacturer-published 50 mg built · Image-heavy manufacturer page (VIHO) → sheet-only + verify task · Mode-dependent puffs (all three) → copy explains ratings instead of promising totals · California/manufacturer state notes → draft restricted list + legal confirm.

See `07_Estimate_Product_11.md` for timings and `08_Assumptions_and_Data_Gaps.md` for every assumption.
