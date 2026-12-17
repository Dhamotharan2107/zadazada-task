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
auth), GET /api/approvals, GET /downloads/<name>, GET /email-assets/<filename>,
GET /generated/<filename>, GET /health
Form report endpoint: POST /run

IMPORTANT: Drafts only. There is deliberately NO send or publish endpoint (auto_send=false,
auto_publish=false). A named human must complete approval gates, run Quetext, and import/send manually.
Automated checks do not replace human/legal review.

Recent additions (this session):
- tools_assumptions.md files in both test1 and test2 folders.
- requirements_comparison_matrix.md at repo root — notes that brief PDF/workflow doc is absent.
- helpful_content_rubric.md and all_10_names_coverage.md in test2_product_seo.
- submission/ folders with live-run evidence for both tests.