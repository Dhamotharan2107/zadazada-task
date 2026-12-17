# Estimate — How Long Would Product #11 Take With This System?

**Short answer: ~50–75 minutes of human time for a typical new flavor-parent (machine generation ~5 minutes), assuming manufacturer specs are reachable.** After the first 3 parents, templates/prompts/QA are reused, so the marginal cost falls with each product. The estimate below is for one *parent* product with up to ~5 flavor variants (the RAZ pattern), which covers several supplied “product names” at once.

| Step | Time | Notes / failure risk |
|---|---:|---|
| 1. Identify parent vs variants; find manufacturer page | 5 min | Biggest time sink if the model has flavor/strength editions (confirm strength published per model) |
| 2. Keyword grouping (autocomplete) + human Ahrefs/Semrush validation | 5 min (+10 min if validating volumes) | Volumes in this run are unverified guesses — budgeting the validation pass is honest |
| 3. Spec extraction → fact JSON (field-level flags) | 8–12 min | Image-heavy pages (VIHO) can double this; PDF/distributor sheet may be needed |
| 4. Original copy gen + human edit (550–700 words, FAQs, meta/slug) | 10–15 min | Generation ~1–2 min; human read is the quality gate |
| 5. Images: download manufacturer asset, rename, alt text, resize | 5–8 min | +10 min if a plain packshot must be requested (RAZ/VIHO flag in this run) |
| 6. CSV build (Product/Variant/Image rows) + price sanity | 5 min | Templated from the 3 completed parents |
| 7. QA: spec diff, claims scan, internal overlap | 5 min | Scripted |
| 8. Human Quetext run + fix flags + high-risk spec re-confirmation | 8–12 min | Quetext itself ~3 min; rewrites dominate when flagged |
| 9. Sandbox import test + preview (first time only ~20 min; ~5 min after) | 5 min | Catches CSV dialect/category mapping issues |
| **Total (steady state)** | **~55–75 min** | First parent of a new brand: add ~20 min. Sheet-only planning row: ~15 min |

**Cost:** LLM/API ~$0.30–$0.80 per parent at typical prices (spec+copy+QA prompts); Ahrefs/Semrush/Quetext are existing SaaS subscriptions (marginal cost per product ≈ $0). Human time dominates. In this assessment no paid APIs were called (agent-produced copy under the same prompts; free local validators), so the dollar figure is an estimate for production use — stated as such.

**What made products 1–3 slower this time (and faster next time):** RAZ pod-vs-kit naming (#5) and the independent-store source caveat cost verification time; Lost Mary strength variants (20 mg exists for other flavors) needed a guardrail; Geek Bar’s mode-rating footnote needed careful copy. Those checks are now written into the prompts/QA, so #11 inherits them. The slowest foreseeable #11 is a VIHO-style image-only spec page: budget 90 minutes and a distributor spec sheet request.
