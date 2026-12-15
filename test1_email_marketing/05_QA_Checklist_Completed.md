# Test 1 — Completed QA Checklist (Strawberry Shortcake Price Drop)

**Campaign:** `strawberry_shortcake_price_drop_2026_12_17` · **Status:** DRAFT — human approval required (`auto_send: false`)
**How to use:** Automated checks were run against `data/campaign_output.json` + `04_Email_Mockup.html` (see dashboard `POST /email/generate` and `/qa/content`). Items marked **HUMAN** block scheduling until signed in `data/approval_log.csv`. Nothing here is legal advice.

## Automated + template checks

| # | Check | Result | Evidence |
|---|---|---|---|
| 1 | Audience restricted to 21+ | PASS | Segment gate `age_verified_21=true`; unknown age held; header badge + footer "21+ only" |
| 2 | Exact nicotine warning in body AND footer | PASS | `WARNING: This product contains nicotine. Nicotine is an addictive chemical.` appears in compliance block, footer, plain text; also printed on pack image |
| 3 | No health / quit / safer claims | PASS (scan) | Blocklist scan passed in dashboard/QA; human compliance sign-off still required at G2/G5 |
| 4 | Price = product page, sale < original | PASS | $21.99 → $16.99, save $5.00 (22.7%); fact snapshot 2026-12-15 |
| 5 | Specs = source page | PASS | 20,000 puffs · 18 mL · 5% (50 mg/mL) · 800 mAh · dual parallel mesh · USB-C · active boost · adjustable airflow · LED · anti-burn · USA filled |
| 6 | Subjects ≤60 chars, different angles; preview 40–90 | PASS | A 45 chars price-led; B 51 chars savings+name; previews 72/80 chars |
| 7 | Links HTTPS + UTM schema | PASS (built) | utm_source=klaviyo, utm_medium=email, utm_campaign=strawberry_shortcake_price_drop_2026_12_17 on logo/hero/secondary; see `data/links_utm.csv` |
| 8 | Unsubscribe present | PASS (tag) | `{% unsubscribe_link %}` in footer + plain text; preview in Klaviyo at G5 |
| 9 | Mobile structure | PASS (template) | 600px table, inline CSS, viewport meta, ≤620px single-column media query, 16px body, 48px+ CTA, alt text on both images |
| 10 | Spam-trigger scan | PASS (scan) | No ALL CAPS subject, no "FREE!!!"/"Re:", no attachments, balanced text:image; seed-test inbox + SPF/DKIM/DMARC still required |
| 11 | Unengaged excluded | PASS | 180d+ inactive suppressed; 2-step re-engagement → sunset (see 03 §5) |
| 12 | Recent 7-day purchasers excluded | PASS | Excluded from promo segment |
| 13 | Restricted states / international / PO-APO-FPO excluded | PASS (rule built) | Draft list excluded; unknown state held — **HUMAN confirm list at G4** |
| 14 | Auto-send disabled | PASS | No send endpoint; dashboard returns `auto_send:false`; Klaviyo draft/export only |

## Human gates (blocking — must sign before send)

| Gate | Owner | Item | Status |
|---|---|---|---|
| G1 | Marketing lead | Brief, facts, price/dates | PENDING — record in approval_log.csv |
| G2 | Brand + compliance | Copy, claims, tone, warning, imagery (no under-21 appeal) | PENDING |
| G3 | Designer | Layout, logo/image rights, alt text, dark mode, mobile/desktop render | PENDING + seed test |
| G4 | CRM + compliance/ops | **Live segment counts** (illustrative ~5,550 is an assumption), exclusion overlap, restricted-state confirmation | PENDING |
| G5 | QA reviewer | Click every link, seed on iPhone/Android/Gmail/Outlook, spam placement, unsubscribe preview | PENDING |
| G6 | Authorised sender | **Fill physical CAN-SPAM mailing address** from Klaviyo sender settings; confirm sender identity; schedule manually Thu 17 Dec 2026 11:00 ET | PENDING |

**QA outcome:** automated checks pass; campaign is **NOT send-ready until G1–G6 are signed and the CAN-SPAM address + live counts + state list are confirmed.** That is by design — those are human/legal facts the AI must not invent.

## Seed-test script for the human reviewer (5 minutes)
1. Send Klaviyo test to internal seeds; confirm subject A/B + preview render, preheader hidden, images load with alt fallback, warning readable without images.
2. Click logo / hero / secondary / shipping / privacy until 200 pages; confirm UTMs land in GA/Klaviyo click tracking.
3. Check iPhone + Android + Gmail web + Outlook desktop; confirm single-column stack, CTA tappable, dark-mode contrast.
4. Confirm unsubscribe + manage-preferences work; confirm physical address prints (not the yellow placeholder).
5. Check inbox vs spam folder; run Klaviyo deliverability/SPF-DKIM-DMARC check. Log results in `data/approval_log.csv`.
