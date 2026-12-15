# Test 2 — Assumptions, Data Gaps & Honest Failures

| # | Assumption / gap | Why it was needed | What a human must do before live |
|---|---|---|---|
| 1 | 10 supplied names = 4 parents; flavors are variants | Brief requires variants-not-pages; names cluster by model line | Confirm no supplied name is meant as a standalone kit (see #2) |
| 2 | #5 “Pretty in Pink … Kit” built as pod flavor variant PDT-3423-PP | Same parent/format instruction | **Ops confirm pod vs kit contents + price. If kit, create separate kit parent/SKU.** |
| 3 | RAZ specs from raz-vape.com listing (16 mL, 70k/35k, dual 0.6Ω, 200 mAh pod cell) | Brand HQ product page was not retrievable as a clean spec sheet; listing discloses independent-store status | Re-confirm against RAZ official spec sheet; remove pod-cell figure if unconfirmed |
| 4 | Geek Pulse-mode ~25,000 puffs | Manufacturer publishes 50,000 Regular (internal-testing footnote); Pulse figure is retailer consensus | Confirm on Geek Bar spec sheet or soften copy to “about half” |
| 5 | Lost Mary strengths = 5% only for Polar Mint / Strawberry Banana | Official Parameters publish 50 mg/mL for the model | Confirm per-flavor strengths with manufacturer/distributor before adding 2%/0% variants |
| 6 | VIHO Shadow specs (20 mL, 75k/35k, 1000+250 mAh) sheet-only | Manufacturer page is image-heavy, little readable spec text | Transcribe from VIHO official spec panel + hi-res packshot before building parent |
| 7 | Keyword volumes/difficulty are estimates | Ahrefs/Semrush not connected; Google autocomplete gives terms, not volumes | Validate in Ahrefs/SEMrush; update `keyword_research.csv` |
| 8 | Quetext not run | No Quetext account/credentials in environment | Human runs Quetext (≥95% originality), saves PDF in `reports/` — internal 8-gram overlap is **not** a Quetext score |
| 9 | Restricted-state list is a draft config | Store shipping policy (checked 2026-12-15) does not enumerate states; manufacturer notes e.g. California flavor-sale limits | Legal/ops confirm live list; wire CSV/store shipping zones to it |
| 10 | Prices are comp-based placeholders | No cost/margin data supplied | Ops set regular/sale from cost sheet; keep sale<regular sanity check |
| 11 | Category names in CSV need ID mapping; LM dimensions entered in mm | Sample export left Category blank; units not stated in sample | Map in BC sandbox import test; convert units to store default |
| 12 | Brand ID / UPC / weights blank (zeros) like sample export | Not supplied; inventing IDs would corrupt import | Fill from catalog/ERP at import |

**Failed / not run:** live BigCommerce import (no sandbox credentials — CSV + checklist instead), Quetext, Ahrefs, Google Rich Results validation (schema JSON provided for that test), live-store posting. **No competitor copy/images were used** at any point.
