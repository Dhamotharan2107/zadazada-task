ZADA ZADA AI STUDIO - DASHBOARD (EXTENDED)

Run from this folder (dashboard/):
  pip install -r requirements.txt
  uvicorn app.main:app --reload
Open http://127.0.0.1:8000 (/health and /docs also available)

Pages: Overview · Email marketing · Product SEO · Quality control
Starter endpoints kept compatible: POST /email/validate, POST /products/validate, POST /qa/content
Added: POST /email/generate (fact-locked Klaviyo draft pack), POST /products/generate (draft product record by supplied flavor/parent SKU), GET /products, GET /prompts, POST /approval/record (in-memory demo log), GET /downloads/<name> (mockup/plain text/CSVs/SEO sheet/schemas/flow diagrams), GET /health

IMPORTANT: Drafts only. There is deliberately NO send or publish endpoint (auto_send=false, auto_publish=false). A named human must complete approval gates, run Quetext, and import/send manually. Automated checks do not replace human/legal review.
Prompts: app/prompts.py (full text in ../test1_email_marketing/02_Prompts.md and ../test2_product_seo/02_Prompts_and_Automation.md). Fact-locked product data: app/products_data.py.
