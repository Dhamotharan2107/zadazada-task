# Test 1 — Time, Cost, Failure Modes & Learning Loop

## Time & cost to produce one campaign (with this system)

| Step | Human time | AI/machine time | Notes |
|---|---:|---:|---|
| Intake + fact lock (product page → JSON) | 5–8 min | <1 min | Biggest accuracy win; prevents hallucinated specs |
| Brief + copy generation (A/B subjects, body, plain text) | 3–5 min review | 1–2 min | 2 LLM calls (brief, copy); QA runs deterministic local checks (no LLM QA call) |
| Design mockup from template | 5–10 min | <1 min | Reuses 600px template; only swap product/offer blocks |
| Segmentation + timing (paste rules, check counts) | 8–12 min | 1 min | Human verifies live Klaviyo count at G4 |
| Automated QA + seed test | 8–12 min | 1 min | Deterministic URL/UTM format, warning/21+, claims blocklist and HTML-structure heuristics + manual link/device/seed checks |
| Approvals + Klaviyo draft build | 5–8 min | — | Human pastes HTML/JSON into Klaviyo draft; never auto-sends |
| **Total** | **~35–50 min human** | **~4–6 min machine** | vs ~3–5 hrs fully manual |

**Token/cost estimate (directional, depends on model/pricing):** brief+copy ≈ 6k–10k tokens total → roughly **$0.20–$0.75 per campaign** at typical hosted-LLM prices, plus human review time; local validators are deterministic and add no API cost. Klaviyo ESP cost is per-contact/monthly plan (not per campaign) and is excluded. The static campaign copy in this folder was produced under the same prompts without a paid API call (see `02_Prompts.md`); the dashboard can use Groq when configured, and validators/QA run locally/free — stated honestly rather than claiming a live LLM bill.

**Scalability:** a second campaign with a different product reuses brief fields, prompts, template and QA; only the fact JSON + slug/price change. Weekly cadence is realistic for one marketer. Main bottleneck is human gates (G4 counts/states), not generation.

## Where the system is most likely to fail — and how we catch it

| Failure | Impact | Automated / heuristic catch | Human / external catch | Fix loop |
|---|---|---|---|---|
| Hallucinated spec/price | Misleading offer, legal risk | Copy constrained to locked fact JSON; deterministic numeric/regex price-spec consistency and required-field checks block mismatches; missing/unverified facts are flagged for review, never auto-filled | Reviewer opens product page and verifies facts at G1 | Re-lock facts, regenerate, re-run checks |
| Prohibited claim sneaks through (synonym) | Compliance breach | Deterministic prohibited-claim blocklist/phrase scan (heuristic keyword check, **not** LLM/semantic classification) + exact nicotine-warning presence check + 21+ presence check | Compliance reviewer at G2/G5 reads every line and checks tone/youth appeal | Rewrite claim, re-scan; add term to blocklist |
| Wrong segment / under-21 / restricted state included | Illegal/harmful send | Required-field/rule checks for documented 21+/opt-in/suppression/state fields; **live Klaviyo counts and state eligibility are not connected or verified automatically** | CRM owner pulls live count, checks exclusions and runs 10% seed audit at G4; legal/ops confirms restricted-state list | Fix ESP fields/definitions; hold send |
| Broken link / missing UTM | Lost attribution, bad UX | Deterministic static URL/HTTPS + UTM parameter format and required-placement checks; **link reachability (HTTP 200) is not checked automatically** (`not_performed` warning, not a pass) | Reviewer clicks every link in seed test at G5 | Fix URL, re-check format; human re-clicks link |
| Mobile/Outlook rendering break | Unreadable mail, unsubscribes | Heuristic HTML structure checks (600px table, inline CSS, viewport meta, single-column media query, alt text, CTA size); **no real-client rendering test** | Seed test on iPhone/Android/Gmail/Outlook at G3/G5 | Adjust template block, re-seed |
| Spam-folder placement | Deliverability loss | Heuristic spam-trigger list scan, unsubscribe-tag presence and physical-address placeholder detection; **no deliverability score and no SPF/DKIM/DMARC check automated** | Seed inbox/spam test + Klaviyo deliverability/SPF-DKIM-DMARC check at G5 (external/manual) | Reduce hype words/images, fix auth |
| Accidental auto-send | Irreversible | **No send endpoint exists**; `auto_send:false` hardcoded; export = draft only | Named G6 approver + timestamp | N/A by design |
| CAN-SPAM address missing | Legal risk | Placeholder/required-address detection fails email technical QA while the placeholder remains (flagged, not passed) | Sender fills real physical address from Klaviyo sender settings at G6 | Do not schedule until filled |
| A/B winner called too early | Wrong rollout | Documented rule only (~1,000/variant + 95% confidence or 24h; CTR/order guardrails) — **not an automated statistical test** | Analyst reviews results at 72h | Keep testing; human logs results in results CSV |

## Learning loop (how results change the next brief)
1. Human pastes Klaviyo results into `data/campaign_results.csv` at **72 hours** (opens/CTR) and **7 days** (revenue/orders).
2. Learning-loop prompt (`02_Prompts.md` §8) compares to rolling benchmarks (supplied avg **38.77% open / 2.23% CTR / 0.51% orders**; C2's 1.52% orders suggests price-clear subjects can win — hypothesis, not proof).
3. Output: what worked / underperformed / caveats / next-brief changes / prompt updates / next test / fatigue controls.
4. **Anti-overfitting rule:** a prompt change needs two consecutive campaigns or statistical confidence before it becomes permanent.
5. Fatigue controls: suppress anyone emailed in prior 3 days for promos, cap promo frequency, retire 180d+ inactive via re-engagement flow.

## Honest limitations (what did not run live here)
- **Automated checks are deterministic only:** URL/UTM format, required fields, exact warning/21+ presence, prohibited-claim blocklist, price/spec consistency and HTML/SEO structure checks. Spam-trigger detection and HTML structure are heuristics, not proof of deliverability, rendering or compliance.
- **Heuristic only:** spam-trigger list scan, HTML structure checks; there is no LLM/semantic claim classifier and no automated link-reachability crawler.
- **Human checks (not automated and not claimed as passed):** clicking every link, inbox/spam and real-client rendering, legal/compliance review, CAN-SPAM address verification, product-fact verification against source pages, and all approval gates G1–G6.
- **External services not connected/unavailable in this environment:** Klaviyo (live segments, previews, deliverability/auth, send), Quetext (originality scan/score), BigCommerce (sandbox import), Ahrefs/Semrush (keyword volumes/difficulty are unverified guesses only). No Quetext, Klaviyo, BigCommerce or Ahrefs/Semrush result is claimed.
- No Klaviyo account/credentials were supplied → draft/export pack only; live count, seed test, DKIM/DMARC and send must be done by a human in Klaviyo.
- Segment counts (~5,550 eligible) are **illustrative assumptions** — the PDF supplied segment names only.
- Restricted-state list is a **draft requiring legal confirmation** (store shipping page checked 2026-12-15 does not enumerate states).
- Spam/deliverability and device rendering were not verified by a live seed send in this environment; readiness is documented as unperformed/manual above.

## Open points (unresolved — human confirmation required)
- **Live “was” price vs brief:** the live site showed **$24.99** as the “was” price, while the brief says **$21.99**. The campaign uses the brief figure and must not be treated as resolved until a person confirms the reference price.
- **Restricted-state list source:** no source was supplied for the restricted-state draft list (AR, CA, CT, DC, GA, HI, LA, MA, ME, NE, NJ, NY, OH, OR, RI, SD, UT, VT); legal/ops must confirm.
- **Brief URL vs store URL:** the brief says `fiftybar` while the store uses `fifty-bar`; verify the final live product URL before send.

