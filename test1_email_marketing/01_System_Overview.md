# Test 1 — AI-Assisted Email Marketing System (Vape Bar USA)

## 1. What the system does

This system turns one campaign idea into a **review-ready, send-ready draft in Klaviyo** for Vape Bar USA. It does **not** send email. A person approves every draft before anything leaves the workspace.

The system is built as a repeatable pipeline:

**Brief → Source facts lock → AI copy → Design/mockup → Segmentation → Send timing → Automated QA → Human approval → Klaviyo draft / export → Send (human) → Results → Learning loop**

The finished run in this folder is for the supplied campaign:

- **Product:** Strawberry Shortcake Fruitia x Fifty Bar 20K Vape
- **Offer:** Price drop from **$21.99 to $16.99** (save $5.00 / 22.7%)
- **Product URL:** https://vapebarusa.com/products/strawberry-shortcake-fruitia-x-fifty-bar-20k

## 2. Inputs and data used

| Input | Source | How it is used |
|---|---|---|
| Brand guidelines | vapebarusa.com (checked 2026-12-15) | Logo, black/white minimal storefront styling, product image, store policies, 21+ and nicotine warning language |
| Past campaign results | Assessment PDF: Campaign 1 (35.16% open / 2.11% CTR / 0.00% order), Campaign 2 (44.19% / 2.10% / 1.52%), Campaign 3 (36.95% / 2.48% / 0.00%); average 38.77% / 2.23% / 0.51% | Benchmarks, hypotheses, send-time and subject-line plan, learning-loop targets |
| Sample segment names | Assessment PDF: Engaged 120D, Recent Purchasers – 7 Days, Potential Purchasers, Active on site | Segment include/exclude logic. **Assumption flag:** the PDF gave segment names but no counts; illustrative counts are marked as assumptions below and must be replaced by live Klaviyo counts before approval |
| Product facts | vapebarusa.com product page (checked 2026-12-15): 20,000 puffs, 18 mL, 5% / 50 mg nicotine, 800 mAh rechargeable battery, dual parallel mesh coil, USB-C, active boost mode, adjustable airflow, LED display, anti-burn technology, assembled and filled in USA, $21.99 → $16.99 | Source-locked fact sheet; copy may only use these facts |
| Compliance rules | Assessment PDF compliance section + store footer warning | Hard rules in prompts, QA and human review gates |

## 3. Architecture (components)

1. **Intake form / campaign brief builder**
   - Captures campaign name, product URL, offer, dates, audience goal, product preference, exclusions.
   - Pulls product facts into a structured `facts` JSON block so the LLM cannot invent specs or prices.
2. **Copy generator**
   - Uses a locked system prompt + brief + fact JSON.
   - Outputs structured JSON: 2+ subject lines (A/B), preview text, preheader, headline, body sections, CTA labels, alt text, plain-text version.
   - Requires A/B variants to differ by angle (not punctuation).
3. **Design/mockup builder**
   - Renders a designer-ready, table-based responsive HTML email from a template with brand logo, hero image, offer badge, spec grid, CTA and compliance footer.
   - All images have filenames and alt text; mobile breakpoint stacks to one column; plain-text fallback included.
4. **Segmentation planner**
   - Translates campaign goal into include/exclude rules across engagement, purchase recency, product preference, age/consent and state eligibility.
   - Produces a Klaviyo segment definition, exclusion list and QA checks (count, overlap, suppression).
5. **Send timing planner**
   - Recommends day/time with timezone and reasoning against benchmark performance; supports A/B split.
6. **QA engine**
   - Runs automated checks: link reachability, UTM parameters, required warnings, prohibited health/quit/safer claims, price/spec match against fact sheet, subject/preview length, mobile HTML structure, spam trigger scan, unsubscribe and physical address presence.
   - Returns pass/fail + warnings + items requiring human approval.
7. **Human approval gate**
   - Reviewer checklist in dashboard/QA file. Draft stays in “Draft / Ready for approval” state. No API send endpoint is exposed.
8. **Klaviyo draft / export**
   - Exports HTML + campaign JSON + segment rules for a human to paste/import into a Klaviyo draft campaign. In production this maps to Klaviyo Templates/Campaigns API using a draft-only key; sending remains manual.
9. **Learning loop**
   - Logs opens, clicks, placed orders, revenue, unsubscribes, spam complaints, A/B winner.
   - Feeds summary into the next brief and prompt notes (e.g., winning subject angle, beat send day/time, fatigue cap).

## 4. Flow diagram (one page)

- Visual: [`flow_diagram.svg`](flow_diagram.svg) (also open in browser or import into Google Slides/Drawings).
- Mermaid version for quick editing:

```mermaid
flowchart TD
    A[Campaign idea / product URL] --> B[Brief builder + fact lock]
    B --> C[AI copy generator\nsystem prompt + facts JSON]
    C --> D[Design/mockup builder\nHTML template + alt text]
    B --> E[Segmentation planner\ninclude/exclude rules]
    B --> F[Send timing planner]
    C --> G[Automated QA\nlinks, UTM, warnings, claims, specs, spam, mobile]
    D --> G
    E --> G
    F --> G
    G -->|Fail| H[Fix brief / prompt / asset]
    H --> B
    G -->|Pass + flags| I{Human approval gate}
    I -->|Reject or edit| H
    I -->|Approve| J[Klaviyo draft / export\nNO auto-send]
    J --> K[Human schedules/sends]
    K --> L[Results + A/B winner]
    L --> M[Learning loop\nupdate next brief + prompts]
    M --> B
```

## 5. Human review and approval points

| Gate | Who | What they approve |
|---|---|---|
| G1 — Brief & facts | Marketing lead | Product, price, offer, source facts, campaign dates |
| G2 — Copy | Brand/marketing reviewer | Subject lines, preview text, body, claims, tone, 21+ and nicotine warning |
| G3 — Design | Designer / marketing | Layout, logo, product image rights, alt text, mobile rendering, dark mode |
| G4 — Segment & states | CRM owner + compliance/ops | Segment counts, exclusions, unengaged suppression, restricted-state exclusions |
| G5 — QA sign-off | QA reviewer | Automated checks + test send on mobile/desktop + spam/deliverability check |
| G6 — Final send | Authorised sender | Export into Klaviyo draft, confirm sender identity, schedule/send manually |

**Hard rule:** the AI and dashboard never call Klaviyo’s send endpoint and never publish or send anything on their own.

## 6. Compliance rules built into the system

- **21+ only:** age statement in email footer and audience gate (minimum age 21, unknown age excluded). Copy, imagery and targeting do not appeal to under-21s; no school/candy/party/gaming youth cues.
- **Nicotine warning:** exact statement `WARNING: This product contains nicotine. Nicotine is an addictive chemical.` appears in the email body/footer and is checked by QA wherever product appears. Product image also carries the warning from the store asset.
- **No health claims:** blocklist + semantic check for “healthier”, “health benefits”, “safer than cigarettes”, “quit smoking”, “smoking cessation”, “harmful”, “risk-free”, “clean”, “detox”, “therapeutic” and similar. Claims are blocked before human review.
- **State shipping restrictions:** send excludes restricted states and non-shippable destinations (international, PO/APO/FPO). The state list is configurable and flagged for compliance verification; if the store’s ESP profile lacks a state field, the send is held until state-level eligibility can be applied.
- **No misleading pricing:** sale price must be lower than original, match product page fact snapshot, and “was” price is real.

## 7. Assumptions and gaps (explicit)

1. The assessment PDF supplied segment **names** but not actual list counts; illustrative counts in segment tables are assumptions for sizing only and must be replaced by live Klaviyo counts before approval.
2. Klaviyo API credentials and the actual Klaviyo account were not supplied. The system produces a Klaviyo-ready draft/export; a person pastes/imports into Klaviyo and sends manually.
3. VapeBarUSA’s published shipping policy does not enumerate restricted states. The system uses a configurable restricted-state list based on public state-law summaries checked 2026-12-15 and requires compliance/legal confirmation before sending. This is not legal advice.
4. The “past campaign results” are the three aggregate rows supplied; raw click/revenue data was not provided.
5. No real customer data was used. All segment logic is based only on the supplied segment names and generic engagement/recency definitions.
6. CAN-SPAM requires a physical postal address; the template includes a clearly marked placeholder that must be filled from the store’s sender settings before sending.

## 8. Failure modes and how the system catches them

| Where it can fail | Why it matters | Automatic catch | Human catch |
|---|---|---|---|
| Wrong/hallucinated spec or price | Misleading offer / legal risk | Copy is generated only from locked facts JSON; regex/numeric diff against fact sheet blocks mismatches | Reviewer opens product page and confirms price/specs; fact snapshot timestamp visible |
| Prohibited claim or youth appeal | Compliance breach | Prohibited-claim regex + LLM classifier + warning presence check; tone rubric | Compliance reviews copy and imagery at G2/G4 |
| Wrong segment / restricted state / under-21 | Illegal or harmful send | Segment rule checks: 21+, opt-in, state exclusions, unengaged suppression, seed count must match | CRM owner reviews live count and 10% test seed |
| Broken/missing UTM or link | Attribution loss / bad UX | Link crawler checks 200 status + UTM parameter schema; fails on missing tags | Reviewer clicks every link in test send |
| Mobile/Outlook rendering break | Unreadable email / unsubscribes | Template is table-based, inline CSS, single-column breakpoint; HTML structure checks | Seed test on iPhone, Android, Gmail, Outlook desktop/web |
| Spam filter placement | Low deliverability | Spam-trigger scan, text/image ratio check, unsubscribe + address present, auth checklist | Seed inbox test + Klaviyo deliverability check before send |
| Accidental auto-send | Irreversible mistake | No send endpoint; dashboard hardcodes `auto_send: false`; export only to draft | Final human approval gate G6 with named approver + timestamp |

## 9. Scalability

- Each new campaign reuses the same brief fields, prompts, template blocks and QA gates.
- Typical time with the system: **35–45 minutes human time** (see `06_Time_Cost_Failure_Modes.md`) vs several hours from scratch.
- Cost per campaign: **~$0.30–$0.75 in LLM/API usage** plus human review time; exact table in the time/cost document.
- New products/campaign types only need a new fact JSON and optional new template block; QA and compliance checks remain shared.
