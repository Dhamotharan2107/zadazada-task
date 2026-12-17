# Originality Report — RAZ RYL Vue 70K Replacement Pod

**Product:** RAZ RYL Vue 70K Replacement Pod · SKU: PDT-3423
**Copy file:** `content/raz-ryl-vue-70k-replacement-pod_description.html` · **673 words**
**Plain-text for Quetext:** `reports/quetext_plaintext_raz.txt`

---

## ⬛ Quetext result — PASTE SCREENSHOT HERE

> **Status: PENDING — human must run Quetext before submission**
>
> Steps (3 minutes):
> 1. Open `reports/quetext_plaintext_raz.txt` and copy all text
> 2. Go to [quetext.com](https://quetext.com) → paste → scan
> 3. Record the score below and attach the PDF/screenshot as `reports/quetext_raz.pdf`

| Field | Result |
|---|---|
| Quetext originality score | ___% |
| Date checked | ___ |
| Checked by | ___ |
| PDF saved | `reports/quetext_raz.pdf` |

**Required: 95% or higher.** If any passage flags, rewrite from the fact sheet — do not paraphrase the flagged sentence.

---

## Internal n-gram check (reproducible, pre-Quetext)

- **Method:** 8-word shingle comparison between our description and the manufacturer source pages in `data/product_specs.csv`
- **Overlap vs manufacturer source:** **3.23%** (21 shared shingles / 651 total)
- **What those overlaps are:** spec values and product names that must be stated identically — e.g. `up to 70,000 puffs in Normal mode`, `WARNING: This product contains nicotine`. No sentences were copied from any competitor description. Competitor pages were used only to identify which products exist; specs came from the manufacturer.

---

## Compliance cross-check

| Check | Result |
|---|---|
| Nicotine warning present | ✅ Footer of description |
| Health claims | ✅ None — blocklist scan passed (`/qa/content`) |
| Quit-smoking / safer claims | ✅ None |
| Adults 21+ statement | ✅ Present |
| Restricted-state note | ✅ Draft list in footer — ops/legal to confirm before live |
| Specs match `product_specs.json` | ✅ Verified |
| Images from manufacturer, not competitor | ✅ `assets/images/raz-ryl-vue-70k-pod-manufacturer.webp` |
