# Plagiarism / Originality Report — Lost Mary MT35000 Turbo Disposable Vape

**Product:** Lost Mary MT35000 Turbo Disposable Vape · **Parent SKU:** PDT-3424 · **Slug:** `/lost-mary-mt35000-turbo-disposable-vape` · **Draft URL:** https://vapebarusa.com/products/lost-mary-mt35000-turbo-disposable-vape
**Copy file checked:** `content/lost-mary-mt35000-turbo-disposable-vape_description.html` (575 words incl. specs/FAQs)
**Date:** 2026-12-15 · **Status: INTERNAL CHECK DONE — HUMAN QUETEXT RUN STILL REQUIRED (no score fabricated)**

## What was checked (internal, reproducible)
- **Method:** stripped our description to plain text, built all 8-word shingles (n-grams), and compared them against 8-word shingles from the manufacturer source page(s) listed in `data/product_specs.csv`. Shared shingles = sequences appearing in both.
- **Internal 8-gram overlap vs manufacturer source text:** **1.08%** (6 shared shingles / 558 in our copy).
- **Interpretation:** shared sequences are expected only where facts must be stated identically (product names, spec values like "up to 70,000 puffs in Normal mode", dimensions). Sentences, structure, FAQs and calls-to-action were written fresh from the fact sheet; no competitor description was opened for copy (competitor pages were used only to learn which products/flavors exist as supplied) and no competitor images were used.
- **Shared-sequence examples (for the human reviewer to eyeball):** ['an 18 ml prefilled tank, a 1000 mah', 'product contains nicotine. nicotine is an addictive chemical.', 'warning this product contains nicotine. nicotine is an', 'nicotine 5% 50 mg ml battery 1000 mah', 'what is the difference between smooth and turbo']

## Quetext (required before live — human step, ~3 minutes)
The brief requires a Quetext originality score of **95% or higher**. Quetext was **not available in this environment (no account/credentials)**, so this report does **not** claim a Quetext score. Before go-live a human must:
1. Paste the plain text of `content/lost-mary-mt35000-turbo-disposable-vape_description.html` (remove HTML tags; keep headings/FAQs) into Quetext.
2. Confirm **originality ≥95%**. If any passage flags, rewrite that passage in your own words and re-run — do not paraphrase a competitor sentence, write from the fact pattern instead.
3. Save the Quetext PDF/screenshot as `reports/quetext_lost-mary-mt35000-turbo-disposable-vape.pdf` next to this file and change Status above to include the score + date + reviewer name.
4. Also run a web copy check (exact-phrase search on 2–3 unique sentences) because Quetext compares against web-indexed text.

## Spec & compliance cross-check (our QA)
- Specs match `data/product_specs.json` / manufacturer source (see source_note flags in `data/product_specs.csv` — any `VERIFY_BEFORE_LIVE` field must be confirmed before publishing).
- No health / quit-smoking / safer-than-cigarettes claims (blocklist scan in dashboard `/qa/content`).
- Exact warning present in description footer: `WARNING: This product contains nicotine. Nicotine is an addictive chemical.`
- Price sanity: sale < regular, in line with comparable store listings (see System Overview §7).
- State handling: draft restricted-state list in copy footer; do not publish until ops/legal confirm the live store list.
