# 10-Point Helpful-Content Rubric (Self-Assessment, Not Google Score)

**Purpose:** A deterministic self-assessment of product SEO copy against a 10-point checklist
that evaluates whether the content is genuinely helpful to shoppers, not a Google-ranking
signal. Each point is earned if the criterion is met; points are not awarded if the criterion
fails. The total possible score is 10/10. This is not a replacement for Quetext originality
checking, legal compliance review, or any external SEO platform score.

| # | Criterion | Evidence / Check | Pass (1 point) | Fail (0 points) |
|---|-----------|------------------|----------------|-----------------|
| 1 | **Primary keyword included naturally** | The product's primary keyword (or its core phrase) appears in the first 100 words of `description_html` and in `meta_title` (within 60 chars). | Primary keyword present in both locations, used naturally (not stuffed). | Keyword missing from one or both locations, or stuffed/unnatural. |
| 2 | **Secondary keywords / flavor variants covered** | Each supplied flavor variant name appears at least once in `description_html` (or the equivalent description text). All 10 supplied flavors are referenced. | Every flavor from the seo_sheet_all_10.csv appears in copy; no flavor is omitted. | One or more flavor names are missing from the description. |
| 3 | **Search volume/difficulty labelled as UNVERIFIED GUESSES** | Any mention of `search_volume_unverified_guess_monthly_us` or difficulty scores is immediately preceded or followed by the label "UNVERIFIED GUESS" (e.g., "UNVERIFIED GUESS — 2400 monthly"). | All volume/difficulty figures carry the UNVERIFIED GUESS disclaimer; no figures presented as verified fact. | Volume/difficulty figures are presented without the UNVERIFIED GUESS disclaimer or as facts. |
| 4 | **Collection / internal links present** | The description references at least one collection path (e.g., `/collections/...`) and at least one internal product link (e.g., `/products/...`). | Description contains collection URLs and/or internal link references. | No collection or internal link references in the description. |
| 5 | **Flavor + strength variants documented** | Description lists the available flavors and notes nicotine strength (e.g., "5% (50 mg/mL)") consistently across all variants. | All flavor variants are listed; nicotine strength is stated once and consistently. | Some flavor variants are missing or nicotine strength is inconsistent/omitted. |
| 6 | **State restrictions noted with draft/no-source label** | Restricted states (e.g., "AR, CA, CT, DC, GA, HI, LA, MA, ME, NE, NJ, NY, OH, OR, RI, SD, UT, VT") appear in the description only as a draft list requiring legal/ops confirmation; no source was supplied. | Restricted states are present and labelled as draft with no supplied source; no claim of completeness or legal authority. | Restricted states are missing, presented as confirmed, or labelled without the draft disclaimer. |
| 7 | **Word count in target range (550–700 words)** | `len(description_text.split())` falls between 550 and 700 inclusive. | Word count is 550–700. | Word count < 550 or > 700. |
| 8 | **Exact nicotine warning present** | The exact warning string `WARNING: This product contains nicotine. Nicotine is an addictive chemical.` appears in `description_html`. | Warning is present exactly as specified. | Warning is missing, paraphrased, or differs from the exact required string. |
| 9 | **"21+ only" statement present** | The phrase "21+" or "21 plus" appears in `description_html` (typically in a `<small>` footer). | 21+ statement is present. | 21+ statement is missing. |
| 10 | **No prohibited health/quit/safer claims** | `validate_product_seo`/`check_content_compliance` returns zero errors for prohibited claims (health, quit-smoking, detox, safer-than-cigarettes, fake urgency, guarantees). | Zero prohibited‑claim errors detected. | One or more prohibited‑claim errors detected. |

**Scoring:**
- **8–10/10**: Content is demonstrably helpful and meets the project's deterministic QA standards. Ready for human legal/ops review.
- **5–7/10**: Content meets most standards; targeted fixes needed (typically word‑count, warning, or UNVERIFIED GUESS labelling).
- **0–4/10**: Content has significant gaps; must be rewritten before legal/ops review.

**How to use:** After generating or editing product copy, check each criterion. Award 1 point per passing criterion. The resulting score is a self-assessment only — it does not substitute for Quetext originality, legal compliance, or any external SEO platform evaluation.

---
*Rubric generated automatically as part of the Zada Zada AI Specialist take-home assessment.
Do not present this score as a Google ranking signal or an external platform metric.*