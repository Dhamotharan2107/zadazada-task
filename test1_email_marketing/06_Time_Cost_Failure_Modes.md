# Test 1 — Time, Cost, Failure Modes & Learning Loop

## Time & cost to produce one campaign (with this system)

| Step | Human time | AI/machine time | Notes |
|---|---:|---:|---|
| Intake + fact lock (product page → JSON) | 5–8 min | <1 min | Biggest accuracy win; prevents hallucinated specs |
| Brief + copy generation (A/B subjects, body, plain text) | 3–5 min review | 1–2 min | 2 LLM calls (brief, copy) + 1 QA call |
| Design mockup from template | 5–10 min | <1 min | Reuses 600px template; only swap product/offer blocks |
| Segmentation + timing (paste rules, check counts) | 8–12 min | 1 min | Human verifies live Klaviyo count at G4 |
| Automated QA + seed test | 8–12 min | 1 min | Link/UTM/warning/claims scans + manual device check |
| Approvals + Klaviyo draft build | 5–8 min | — | Human pastes HTML/JSON into Klaviyo draft; never auto-sends |
| **Total** | **~35–50 min human** | **~4–6 min machine** | vs ~3–5 hrs fully manual |

**Token/cost estimate (directional, depends on model/pricing):** brief+copy+QA ≈ 6k–10k tokens total → roughly **$0.20–$0.75 per campaign** at typical hosted-LLM prices, plus human review time. Klaviyo ESP cost is per-contact/monthly plan (not per campaign) and is excluded. For this assessment no paid API was called: copy was produced by the agent under the same prompts (see `02_Prompts.md`), and validators/QA run locally/free in the dashboard — stated honestly rather than claiming a live LLM bill.

**Scalability:** a second campaign with a different product reuses brief fields, prompts, template and QA; only the fact JSON + slug/price change. Weekly cadence is realistic for one marketer. Main bottleneck is human gates (G4 counts/states), not generation.

## Where the system is most likely to fail — and how we catch it

| Failure | Impact | Automatic catch | Human catch | Fix loop |
|---|---|---|---|---|
| Hallucinated spec/price | Misleading offer, legal risk | Copy constrained to fact JSON; numeric diff blocks mismatch; missing fact → `[NEEDS CONFIRMATION]` | Reviewer opens product page at G1 | Re-lock facts, regenerate, re-diff |
| Prohibited claim sneaks through (synonym) | Compliance breach | Blocklist regex + LLM QA classifier + warning-presence check | Compliance reviewer at G2/G5 reads every line | Rewrite claim, re-scan; add term to blocklist |
| Wrong segment / under-21 / restricted state included | Illegal/harmful send | Segment definition requires 21+/consent/state gates; unknown = excluded; count sanity (>500, <15% list, ±25% flag) | CRM owner pulls live count + 10% seed audit at G4 | Fix ESP fields/definitions; hold send |
| Broken link / missing UTM | Lost attribution, bad UX | UTM schema validator + link crawler (200 check) | Reviewer clicks every link in seed test | Fix URL, re-crawl |
| Mobile/Outlook rendering break | Unreadable mail, unsubscribes | Table layout, inline CSS, breakpoint + structure checks | Seed on iPhone/Android/Gmail/Outlook at G5 | Adjust template block, re-seed |
| Spam-folder placement | Deliverability loss | Spam-trigger scan, text:image ratio, unsubscribe/address presence | Seed inbox test + SPF/DKIM/DMARC check | Reduce hype words/images, fix auth |
| Accidental auto-send | Irreversible | **No send endpoint exists**; `auto_send:false` hardcoded; export = draft only | Named G6 approver + timestamp | N/A by design |
| CAN-SPAM address missing | Legal risk | Template flags yellow placeholder; QA = HUMAN_REVIEW (blocking) | Sender fills from Klaviyo settings at G6 | Do not schedule until filled |
| A/B winner called too early | Wrong rollout | Rule: ~1,000/variant + 95% confidence or 24h; CTR/order guardrails | Analyst reviews at 72h | Keep testing; log in results CSV |

## Learning loop (how results change the next brief)
1. Human pastes Klaviyo results into `data/campaign_results.csv` at **72 hours** (opens/CTR) and **7 days** (revenue/orders).
2. Learning-loop prompt (`02_Prompts.md` §8) compares to rolling benchmarks (supplied avg **38.77% open / 2.23% CTR / 0.51% orders**; C2's 1.52% orders suggests price-clear subjects can win — hypothesis, not proof).
3. Output: what worked / underperformed / caveats / next-brief changes / prompt updates / next test / fatigue controls.
4. **Anti-overfitting rule:** a prompt change needs two consecutive campaigns or statistical confidence before it becomes permanent.
5. Fatigue controls: suppress anyone emailed in prior 3 days for promos, cap promo frequency, retire 180d+ inactive via re-engagement flow.

## Honest limitations (what did not run live here)
- No Klaviyo account/credentials were supplied → draft/export pack only; live count, seed test, DKIM and send must be done by a human in Klaviyo.
- Segment counts (~5,550 eligible) are **illustrative assumptions** — the PDF supplied segment names only.
- Restricted-state list is a **draft requiring legal confirmation** (store shipping page checked 2026-12-15 does not enumerate states).
- Spam/deliverability and device rendering were checked by template structure + scan, not by a live seed send in this environment.
