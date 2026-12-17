# Test 1 — Completed QA Checklist (Strawberry Shortcake Price Drop)

**Campaign:** `strawberry_shortcake_price_drop_2026_12_21` · **Status:** DRAFT — human approval required (`auto_send: false`)
**How to use:** Checks below were run against `data/campaign_output.json` + `04_Email_Mockup.html` (dashboard report builder / `/qa/content` / `POST /email/generate`). **Automation labels:**
- **AUTOMATED** — deterministic code check with a structured `{check, status, message, severity}` result.
- **HEURISTIC** — rule-based approximation (spam triggers, HTML structure) and not proof of deliverability, rendering or compliance.
- **HUMAN** — must be checked and signed by a person in `data/approval_log.csv` (G1–G6) before scheduling.
- **NOT PERFORMED / EXTERNAL** — requires a connected service or live test that is not available in this workspace.

Technical QA status is reported separately from human approval status. Pending human gates do not make technical QA fail, but they still block sending. Nothing here is legal advice.

## Technical QA checks

| # | Check | Kind | Result | Evidence / limitation |
|---|---|---|---|---|
| 1 | Audience restricted to 21+ | AUTOMATED (content) / HUMAN (segment) | PASS (content) / PENDING (segment) | Segment gate `age_verified_21=true`; unknown age held; header badge + footer "21+ only". Live Klaviyo segment counts/exclusions are **not connected** — G4 required |
| 2 | Exact nicotine warning in body AND footer | AUTOMATED | PASS | `WARNING: This product contains nicotine. Nicotine is an addictive chemical.` appears in compliance block, footer and plain text; also printed on pack image |
| 3 | No health / quit / safer claims | HEURISTIC (blocklist) | PASS (scan) | Keyword/phrase blocklist scan only — **no LLM/semantic classifier**. Human compliance sign-off still required at G2/G5 |
| 4 | Price = product page, sale < original | AUTOMATED (fact consistency) | PASS | $21.99 → $16.99, save $5.00 (22.7%); fact snapshot 2026-12-15 (human confirms live page at G1) |
| 5 | Specs = source page | AUTOMATED (fact consistency) | PASS | 20,000 puffs · 18 mL · 5% (50 mg/mL) · 800 mAh · dual parallel mesh · USB-C · active boost · adjustable airflow · LED · anti-burn · USA filled — checked against locked fact JSON; source verification is human |
| 6 | Subjects ≤60 chars, different angles; preview 40–90 | AUTOMATED | PASS | A 45 chars price-led; B 51 chars savings+name; previews 72/80 chars |
| 7 | Links HTTPS + UTM schema | AUTOMATED (static) | PASS (format) | utm_source=klaviyo, utm_medium=email, utm_campaign=strawberry_shortcake_price_drop_2026_12_21 on logo/hero/secondary; see `data/links_utm.csv`. **Reachability (HTTP 200) is NOT checked automatically** (`not_performed`, warning) — human clicks every link at G5 |
| 8 | Unsubscribe present | AUTOMATED (tag presence) | PASS (tag) | `{% unsubscribe_link %}` in footer + plain text; live unsubscribe preview is HUMAN at G5 |
| 9 | Mobile structure | HEURISTIC (HTML structure) | PASS (structure) | 600px table, inline CSS, viewport meta, ≤620px single-column media query, 16px body, 48px+ CTA, alt text on both images. **No real rendering test** — manual seed test at G3/G5 |
| 10 | Spam-trigger scan | HEURISTIC | PASS (heuristic) | No ALL CAPS subject, no "FREE!!!"/"Re:", no attachments, text/image heuristic. **No deliverability score**; seed inbox test + SPF/DKIM/DMARC check are MANUAL/EXTERNAL at G5 |
| 11 | Unengaged excluded | HUMAN (rule documented) | PENDING | 180d+ inactive suppression and 2-step re-engagement → sunset are documented in 03 §5 but **live Klaviyo suppression is not connected/verified** — G4 |
| 12 | Recent 7-day purchasers excluded | HUMAN (rule documented) | PENDING | Exclusion listed in segment plan; live overlap check not connected — G4 |
| 13 | Restricted states / international / PO-APO-FPO excluded | HUMAN (rule documented) | PENDING | Draft list documented in plan; **state list requires compliance/legal confirmation**; unknown state held — G4 |
| 14 | Physical CAN-SPAM address | AUTOMATED (placeholder detection) | FAIL/WARN until replaced | Template currently contains a clearly marked placeholder; missing/placeholder address fails email technical QA. Real sender address must be supplied by a human at G6 |
| 15 | Auto-send disabled | AUTOMATED / DESIGN | PASS | No send endpoint; dashboard returns `auto_send:false`; Klaviyo draft/export only |

## Human gates (blocking — must sign before send)

| Gate | Owner | Item | Status |
|---|---|---|---|
| G1 | Marketing lead | Brief, facts, live price/dates | PENDING — record in approval_log.csv |
| G2 | Brand + compliance | Copy, claims, tone, warning, imagery (no under-21 appeal) | PENDING |
| G3 | Designer | Layout, logo/image rights, alt text, dark mode, mobile/desktop render | PENDING + seed test |
| G4 | CRM + compliance/ops | **Live segment counts** (illustrative ~5,550 is an assumption), exclusion overlap, restricted-state confirmation | PENDING |
| G5 | QA reviewer | Click every link, seed on iPhone/Android/Gmail/Outlook, spam placement, SPF/DKIM/DMARC, unsubscribe preview | PENDING |
| G6 | Authorised sender | **Fill physical CAN-SPAM mailing address** from Klaviyo sender settings; confirm sender identity; schedule manually Mon 21 Dec 2026 11:00 ET | PENDING |

**QA outcome:** technical QA passes only on the automated/heuristic checks it can actually run; reachability, deliverability and live segment/state data are explicitly **not performed** here. Campaign is **NOT send-ready until G1–G6 are signed and the CAN-SPAM address + live counts + state list are confirmed.** That is by design — those are human/legal facts the AI must not invent.

## External services status

| Service | Status | Note |
|---|---|---|
| Klaviyo | NOT CONNECTED | No draft push, segment count or deliverability check; exports are manual. No send endpoint exists |
| BigCommerce | NOT CONNECTED | CSV is export-only; no sandbox import test was run (Test 2 scope) |
| Quetext | NOT CONNECTED | No Quetext scan or score; local reports are word-overlap only and labelled as such |
| Ahrefs / Semrush | NOT CONNECTED | No live keyword-volume data; volume/difficulty figures are clearly labelled unverified guesses (Google autocomplete does not provide them) |
| Link crawler / real-client rendering / deliverability auth | NOT IMPLEMENTED | Manual checklist steps at G5 |

## Seed-test script for the human reviewer (5 minutes)
1. Send Klaviyo test to internal seeds; confirm subject A/B + preview render, preheader hidden, images load with alt fallback, warning readable without images.
2. Click logo / hero / secondary / shipping / privacy until 200 pages; confirm UTMs land in GA/Klaviyo click tracking. (This covers the link-reachability check the automation does not perform.)
3. Check iPhone + Android + Gmail web + Outlook desktop; confirm single-column stack, CTA tappable, dark-mode contrast.
4. Confirm unsubscribe + manage-preferences work; confirm physical address prints (not the yellow placeholder).
5. Check inbox vs spam folder; run Klaviyo deliverability/SPF-DKIM-DMARC check. Log results in `data/approval_log.csv`.
