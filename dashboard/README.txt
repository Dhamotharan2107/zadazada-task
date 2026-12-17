ZADA ZADA AI STUDIO - DASHBOARD

Run from this folder (dashboard/):
  pip install -r requirements.txt
  uvicorn app.main:app --reload
Open http://127.0.0.1:8000 (/health and /docs also available)

The UI follows the same green format as the first task repo, upgraded with navigation:
- Sticky top navigation (mobile menu included) with workflow shortcuts, checks, downloads and API docs
- Home page: hero summary, workflow form, "What gets checked" cards, downloads section
- Report page: header totals, QA summary table, draft on the left, QA checks on the right
- Verdicts: Pass / Needs review / Fail
- Filter: Show only items with problems
- Download links on every report card

Starter endpoints kept compatible: POST /email/validate, POST /products/validate, POST /qa/content
Also: POST /email/generate, POST /products/generate, GET /products, GET /prompts,
POST /approval/record and GET/POST /approvals (approval records persist to the local CSV
approval log; the approval interface/API is unauthenticated and demo-only, not production-grade
auth), GET /api/approvals, GET /downloads/<name>, GET /email-assets/<filename>
(now with correct image/webp content types), GET /generated/<filename>, GET /health.
Connected pipeline: GET /pipeline (page), GET /api/pipeline (state),
POST /pipeline/email/run (runs the AI draft + every automated check in one call),
POST /pipeline/klaviyo/push (creates the Klaviyo template and, when a segment id is
supplied, a draft campaign — blocked unless all gates G1-G6 are APPROVED, a real CAN-SPAM
address is supplied and a Klaviyo key is configured; push attempts are logged to
dashboard/generated/klaviyo_push_log.json).
Form report endpoint: POST /run

IMPORTANT: Drafts only. There is deliberately NO send or publish endpoint (auto_send=false,
auto_publish=false). A named human must complete approval gates, run Quetext, and import/send manually.
Automated checks do not replace human/legal review.

Recent additions (this session):
- Connected pipeline page (/pipeline) with one-click draft+checks, live G1-G6 gate chips and a
  Klaviyo stage that unlocks only after full human approval; Klaviyo push creates template/
  draft-campaign content only and is logged locally. New modules: app/pipeline.py,
  app/klaviyo_client.py; new page template pipeline.html + static/js/pipeline.js.
- H1 headings added to the three completed product description files (root + submission copies).
- tools_assumptions.md files in both test1 and test2 folders.
- requirements_comparison_matrix.md at repo root — notes that brief PDF/workflow doc is absent.
- helpful_content_rubric.md and all_10_names_coverage.md in test2_product_seo.
- submission/ folders with live-run evidence for both tests.