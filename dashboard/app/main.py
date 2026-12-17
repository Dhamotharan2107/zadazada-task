import json
from pathlib import Path
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from app.validators import validate_campaign, validate_product, check_content_compliance
from app.products_data import PARENTS, FLAVOR_TO_PARENT, FLAVOR_SUFFIX, WARNING, RESTRICTED_STATES, SUPPLIED_PRODUCTS
from app.prompts import MASTER_SYSTEM, EMAIL_COPY_PROMPT, PRODUCT_COPY_PROMPT
from app.report_builder import build_report
from app.settings_store import load_settings, save_settings, mask_key, test_groq_connection, test_klaviyo_connection, SUGGESTED_MODELS, DEFAULT_MODEL, KLAVIYO_REVISION
from app.ai_workflows import WorkflowError, generate_email_campaign, generate_product_content, GENERATED_DIR
from app import approvals
from app.approvals import ApprovalError, record_approval, approval_summary, DEMO_NOTE
from app import klaviyo_client
from app.klaviyo_client import KlaviyoError
from app import pipeline
from app.pipeline import PipelineError
import re as _re

app = FastAPI(title="Zada Zada AI Automation", description="AI Email Marketing and Product SEO Assessment Workspace — drafts only, human approval required, never sends/publishes.", version="2.0.0")
APP_DIR = Path(__file__).resolve().parent  # dashboard/app/
BASE = APP_DIR.parent.parent  # zada_assessment/
app.mount("/static", StaticFiles(directory=str(APP_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(APP_DIR / "templates"))

DOWNLOADS = {
 # Test 1 — email marketing
 "email_campaign_json": BASE/"test1_email_marketing/data/campaign_output.json",
 "email_mockup_html": BASE/"test1_email_marketing/04_Email_Mockup.html",
 "email_plain_text": BASE/"test1_email_marketing/data/plain_text.txt",
 "test1_flow": BASE/"test1_email_marketing/flow_diagram.svg",
 "links_utm_csv": BASE/"test1_email_marketing/data/links_utm.csv",
 "benchmarks_csv": BASE/"test1_email_marketing/data/benchmarks.csv",
 "approval_log": BASE/"test1_email_marketing/data/approval_log.csv",
 "campaign_results_template": BASE/"test1_email_marketing/data/campaign_results.csv",
 "segment_definition": BASE/"test1_email_marketing/data/segment_definition.txt",
 # Test 2 — product SEO
 "test2_flow": BASE/"test2_product_seo/flow_diagram.svg",
 "bigcommerce_csv": BASE/"test2_product_seo/data/BigCommerce_Import_ProvidedSchema_50col.csv",
 "seo_sheet_csv": BASE/"test2_product_seo/data/seo_sheet_all_10.csv",
 "seo_sheet_xlsx": BASE/"test2_product_seo/data/seo_sheet_all_10.xlsx",
 "product_specs_json": BASE/"test2_product_seo/data/product_specs.json",
 "product_specs_csv": BASE/"test2_product_seo/data/product_specs.csv",
 "keyword_research_csv": BASE/"test2_product_seo/data/keyword_research.csv",
 # Schemas (JSON + HTML snippets)
 "raz_schema_json": BASE/"test2_product_seo/schema/raz-ryl-vue-70k-replacement-pod_schema.json",
 "lm_schema_json": BASE/"test2_product_seo/schema/lost-mary-mt35000-turbo-disposable-vape_schema.json",
 "geek_schema_json": BASE/"test2_product_seo/schema/geek-bar-pulse-x2-disposable-vape_schema.json",
 "raz_schema_html": BASE/"test2_product_seo/schema/raz-ryl-vue-70k-replacement-pod_schema_snippet.html",
 "lm_schema_html": BASE/"test2_product_seo/schema/lost-mary-mt35000-turbo-disposable-vape_schema_snippet.html",
 "geek_schema_html": BASE/"test2_product_seo/schema/geek-bar-pulse-x2-disposable-vape_schema_snippet.html",
 # Product descriptions, summaries and internal originality reports
 "description_raz": BASE/"test2_product_seo/content/raz-ryl-vue-70k-replacement-pod_description.html",
 "description_lm": BASE/"test2_product_seo/content/lost-mary-mt35000-turbo-disposable-vape_description.html",
 "description_geek": BASE/"test2_product_seo/content/geek-bar-pulse-x2-disposable-vape_description.html",
 "summary_raz": BASE/"test2_product_seo/content/raz-ryl-vue-70k-replacement-pod_summary.md",
 "summary_lm": BASE/"test2_product_seo/content/lost-mary-mt35000-turbo-disposable-vape_summary.md",
 "summary_geek": BASE/"test2_product_seo/content/geek-bar-pulse-x2-disposable-vape_summary.md",
 "plagiarism_raz": BASE/"test2_product_seo/reports/plagiarism_raz-ryl-vue-70k-replacement-pod.md",
 "plagiarism_lm": BASE/"test2_product_seo/reports/plagiarism_lost-mary-mt35000-turbo-disposable-vape.md",
 "plagiarism_geek": BASE/"test2_product_seo/reports/plagiarism_geek-bar-pulse-x2-disposable-vape.md",
 # Email mockup assets (explicit map; also served under /email-assets/)
 "email_asset_logo": BASE/"test1_email_marketing/assets/vapebarusa_logo.webp",
 "email_asset_hero": BASE/"test1_email_marketing/assets/strawberry-shortcake-fruitia-x-fifty-bar-20k.jpg",
}

EMAIL_ASSETS = {
 "vapebarusa_logo.webp": BASE/"test1_email_marketing/assets/vapebarusa_logo.webp",
 "strawberry-shortcake-fruitia-x-fifty-bar-20k.jpg": BASE/"test1_email_marketing/assets/strawberry-shortcake-fruitia-x-fifty-bar-20k.jpg",
}

LOGO_ASSET = BASE/"test1_email_marketing/assets/vapebarusa_logo.webp"
HERO_ASSET = BASE/"test1_email_marketing/assets/strawberry-shortcake-fruitia-x-fifty-bar-20k.jpg"


def _convert_webp_to_png_bytes(path) -> bytes | None:
    """Convert the webp logo to png because Klaviyo uploads accept jpeg/png/gif only."""
    try:
        import io
        from PIL import Image
    except ImportError:
        return None
    try:
        with Image.open(path) as image:
            buffer = io.BytesIO()
            image.convert("RGBA").save(buffer, "PNG")
            return buffer.getvalue()
    except Exception:
        return None

def _rewrite_mockup_assets(html_text: str) -> str:
    """Point relative assets/*.ext references in the mockup at the dashboard asset route."""
    return _re.sub(
        r'src=(["\'])assets/([^"\']+)\1',
        lambda m: f"src={m.group(1)}/email-assets/{m.group(2)}{m.group(1)}",
        html_text,
    )
def _parents():
    return [{"sku": sku, "line": p["line"], "flavors": p["flavors"],
             "verified": p.get("verified", False), "readiness": p.get("readiness", "VERIFY BEFORE GENERATION")}
            for sku, p in PARENTS.items()]

@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request):
    return templates.TemplateResponse(request=request, name="index.html", context={"page": "home"})

@app.get("/email-campaign", response_class=HTMLResponse)
def email_campaign_page(request: Request):
    return templates.TemplateResponse(request=request, name="email.html", context={"page": "email"})

@app.get("/product-content", response_class=HTMLResponse)
def product_content_page(request: Request):
    return templates.TemplateResponse(request=request, name="product.html", context={"parents": _parents(), "page": "products"})

@app.get("/safety-checks", response_class=HTMLResponse)
def safety_checks_page(request: Request):
    return templates.TemplateResponse(request=request, name="checks.html", context={"page": "checks"})

@app.get("/files", response_class=HTMLResponse)
def files_page(request: Request):
    return templates.TemplateResponse(request=request, name="files.html", context={"page": "files"})

def _settings_context(message=None, alert_type="ok"):
    settings = load_settings()
    key = settings.get("groq_api_key", "")
    klaviyo_key = settings.get("klaviyo_api_key", "")
    return {
        "page": "settings",
        "current_model": settings.get("groq_model") or DEFAULT_MODEL,
        "current_key_mask": mask_key(key),
        "has_saved_key": bool(key),
        "current_klaviyo_key_mask": mask_key(klaviyo_key),
        "has_saved_klaviyo_key": bool(klaviyo_key),
        "klaviyo_revision": KLAVIYO_REVISION,
        "suggested_models": SUGGESTED_MODELS,
        "message": message,
        "alert_type": alert_type,
    }

@app.get("/settings", response_class=HTMLResponse)
def settings_page(request: Request):
    return templates.TemplateResponse(request=request, name="settings.html", context=_settings_context())

@app.post("/settings", response_class=HTMLResponse)
async def settings_save(request: Request):
    form = await request.form()
    api_key = str(form.get("groq_api_key") or "").strip()
    model = str(form.get("groq_model") or "").strip() or DEFAULT_MODEL
    clear_key = form.get("clear_key") == "on"
    klaviyo_api_key = str(form.get("klaviyo_api_key") or "").strip()
    clear_klaviyo_key = form.get("clear_klaviyo_key") == "on"
    saved = save_settings(
        api_key=api_key,
        model=model,
        clear_key=clear_key,
        klaviyo_api_key=klaviyo_api_key,
        clear_klaviyo_key=clear_klaviyo_key,
    )
    if clear_key:
        msg = "Saved API key removed. Model is still " + saved["groq_model"] + "."
    elif api_key:
        msg = "Settings saved. API key and model are stored on the server."
    else:
        msg = "Model saved as " + saved["groq_model"] + ". Existing API key was kept."
    if clear_klaviyo_key:
        msg += " Klaviyo API key removed."
    elif klaviyo_api_key:
        msg += " Klaviyo API key saved on the server."
    return templates.TemplateResponse(request=request, name="settings.html", context=_settings_context(msg, "ok"))

@app.post("/settings/test", response_class=HTMLResponse)
@app.post("/settings/test/klaviyo", response_class=HTMLResponse)
async def settings_test(request: Request):
    form = await request.form()
    provider = str(form.get("provider") or ("klaviyo" if request.url.path.endswith("/klaviyo") else "groq")).strip().lower()
    settings = load_settings()
    if provider == "klaviyo":
        ok, msg = test_klaviyo_connection(settings)
    else:
        ok, msg = test_groq_connection(settings)
    return templates.TemplateResponse(request=request, name="settings.html", context=_settings_context(msg, "ok" if ok else "bad"))

class _EmptyForm:
    """Form shim for GET /run: no fields, so build_report uses its defaults."""

    def get(self, key, default=None):
        return default

    def getlist(self, key):
        return []


@app.get("/run", response_class=HTMLResponse)
@app.post("/run", response_class=HTMLResponse)
async def run_report(request: Request):
    """Render the QA report page.

    GET renders the report for the locked default campaign inputs so the page
    works as the pipeline's next step; POST re-runs it with the submitted form.
    """
    form = await request.form() if request.method == "POST" else _EmptyForm()
    context = build_report(form)
    context["page"] = "report"
    return templates.TemplateResponse(request=request, name="report.html", context=context)

@app.get("/workflow-guide", response_class=HTMLResponse)
def workflow_guide(request: Request):
    return templates.TemplateResponse(request=request, name="workflow.html", context={"page": "workflow", "summary": approval_summary()})


@app.get("/health")
def health():
    return {"status":"healthy","version":"2.0.0","auto_send":False,"auto_publish":False,"prompts_loaded":True}

@app.get("/prompts")
def prompts():
    return {"master_system":MASTER_SYSTEM,"email_copy_prompt":EMAIL_COPY_PROMPT,"product_copy_prompt":PRODUCT_COPY_PROMPT,
            "note":"Full prompt library: test1_email_marketing/02_Prompts.md and test2_product_seo/02_Prompts_and_Automation.md"}

@app.post("/email/validate")
def email_validate(data: dict):
    result = validate_campaign(data)
    return {"module":"email_marketing","qa":result,"human_approval_required":True,"auto_send":False}

@app.post("/email/generate")
def email_generate(data: dict):
    """Generate a fact-locked email campaign draft with Groq. Draft only — never sends, never falls back to static copy."""
    try:
        campaign = generate_email_campaign(data)
    except WorkflowError as err:
        return JSONResponse(status_code=err.status_code, content={
            "module": "email_marketing", "passed": False, "ai_generated": False,
            "error": err.to_dict(), "human_approval_required": True, "auto_send": False,
        })
    return {
        "module": "email_marketing", "passed": True, "ai_generated": True,
        "human_approval_required": True, "auto_send": False,
        "campaign": campaign, "qa": campaign["qa"], "download": campaign["download"],
        "downloads": {
            "mockup_html": "/downloads/email_mockup_html",
            "plain_text": "/downloads/email_plain_text",
            "flow_diagram": "/downloads/test1_flow",
        },
        "note": "AI-generated draft. Human approval gates G1-G6 remain mandatory; nothing is sent automatically.",
    }

@app.post("/products/validate")
def product_validate(data: dict):
    result = validate_product(data)
    return {"module":"product_seo","qa":result,"ready_for_ai":result["passed"]}

@app.get("/products")
def list_products():
    return {
        "count": len(PARENTS),
        "supplied_products_count": len(SUPPLIED_PRODUCTS),
        "supplied_products": SUPPLIED_PRODUCTS,
        "parents": [
            {"parent_sku": k, "line": v["line"], "slug": v["slug"], "status": v["status"],
             "verified": v.get("verified", False), "readiness": v.get("readiness", "VERIFY BEFORE GENERATION"),
             "flavors": v["flavors"], "price": v["price"], "sale_price": v["sale_price"]}
            for k, v in PARENTS.items()
        ],
        "supplied_flavor_map": FLAVOR_TO_PARENT,
        "restricted_states_draft": RESTRICTED_STATES,
    }

@app.post("/products/generate")
def product_generate(data: dict):
    """Generate product SEO/copy from verified specs with Groq. Draft only — no publishing, no static fallback."""
    try:
        draft = generate_product_content(data)
    except WorkflowError as err:
        return JSONResponse(status_code=err.status_code, content={
            "module": "product_seo", "passed": False, "ai_generated": False,
            "error": err.to_dict(), "human_approval_required": True, "auto_publish": False,
        })
    return {
        "module": "product_seo", "passed": True, "ai_generated": True,
        "human_approval_required": True, "auto_publish": False,
        "product": draft["product"], "generated_by": draft["generated_by"], "qa": draft["qa"],
        "download": draft["download"], "downloads": draft["downloads"],
        "verified": True,
        "note": "AI-generated draft. Human confirmation of specs, Quetext originality, sandbox import and approval remain mandatory. Product Visible=FALSE.",
    }

@app.post("/qa/content")
def content_qa(data: dict):
    return check_content_compliance(data.get("content",""))

def _load_latest_email_draft() -> dict | None:
    """Return the newest generated email draft that carries a draft_id."""
    return pipeline.latest_email_draft()


# ---------------------------------------------------------------------
# Connected pipeline: AI draft -> automated checks -> human gates -> Klaviyo
# ---------------------------------------------------------------------
@app.get("/pipeline", response_class=HTMLResponse)
def pipeline_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="pipeline.html",
        context={"page": "pipeline", "state": pipeline.pipeline_state(), "gates": approvals.GATES},
    )


@app.get("/api/pipeline")
def pipeline_api(draft_id: str = ""):
    return pipeline.pipeline_state(draft_id=draft_id or None)


@app.get("/api/klaviyo/segments")
def klaviyo_segments_api():
    """List the account's Klaviyo segments so a reviewer can pick one.

    Read-only lookup behind the saved Klaviyo key; needs the segments:read
    scope. Returns an error payload instead of raising so the pipeline page
    can keep working and fall back to pasting a segment id by hand.
    """
    settings = load_settings()
    api_key = settings.get("klaviyo_api_key", "")
    if not api_key:
        return {"segments": [], "error": {
            "code": "klaviyo_not_configured",
            "message": "No Klaviyo API key configured. Save one on the Settings page first.",
        }}
    try:
        segments = klaviyo_client.list_segments(api_key)
    except KlaviyoError as err:
        return {"segments": [], "error": err.to_dict()}
    return {"segments": segments, "error": None}


def _draft_summary(campaign: dict) -> dict:
    subjects = campaign.get("subjects") or []
    previews = campaign.get("preview_texts") or []
    generated_by = campaign.get("generated_by") or {}
    return {
        "draft_id": campaign.get("draft_id"),
        "campaign_id": campaign.get("campaign_id"),
        "product": campaign.get("product"),
        "headline": campaign.get("headline"),
        "subjects": [s.get("text") for s in subjects if isinstance(s, dict)],
        "preview_texts": [p.get("text") for p in previews if isinstance(p, dict)],
        "original_price": campaign.get("original_price"),
        "sale_price": campaign.get("sale_price"),
        "model": generated_by.get("model"),
        "download": campaign.get("download"),
    }


@app.post("/pipeline/email/run")
def pipeline_email_run(data: dict | None = None):
    """Run every automatic step (AI draft + deterministic QA) in one call.

    The run stops before the human gates on purpose: gates G1-G6 must be
    recorded by a person before the Klaviyo step unlocks.
    """
    payload = data if isinstance(data, dict) else {}
    locked_input = {
        "campaign_name": str(payload.get("campaign_name") or "Strawberry Shortcake Price Drop").strip(),
        "product_name": str(payload.get("product_name") or "Strawberry Shortcake Fruitia x Fifty Bar 20K").strip(),
        "original_price": payload.get("original_price") if payload.get("original_price") is not None else 21.99,
        "discounted_price": payload.get("discounted_price") if payload.get("discounted_price") is not None else 16.99,
        "audience_segments": payload.get("audience_segments") or ["Engaged 120D", "Active on site"],
        "minimum_age": 21,
        "exclude_unengaged": True,
    }
    try:
        campaign = generate_email_campaign(locked_input)
    except WorkflowError as err:
        return JSONResponse(status_code=err.status_code, content={
            "passed": False,
            "error": err.to_dict(),
            "state": pipeline.pipeline_state(),
            "auto_send": False,
        })
    return {
        "passed": True,
        "stage": "ai_draft_and_checks_complete",
        "next_step": "Record human approvals G1-G6, then push the Klaviyo draft.",
        "campaign": _draft_summary(campaign),
        "state": pipeline.pipeline_state(draft_id=campaign.get("draft_id", "")),
        "auto_send": False,
        "auto_publish": False,
    }


@app.post("/pipeline/klaviyo/push")
def pipeline_klaviyo_push(data: dict | None = None):
    """Create the Klaviyo template (and draft campaign) after all gates pass.

    Blocking rules, enforced before any API call:
      - the draft must exist,
      - every human gate G1-G6 must be APPROVED for that draft,
      - a real CAN-SPAM physical mailing address must be supplied,
      - a Klaviyo API key must be configured.
    The dashboard never calls any Klaviyo send/schedule/activate endpoint.
    """
    payload = data if isinstance(data, dict) else {}
    latest = pipeline.latest_email_draft()
    draft_id = str(payload.get("draft_id") or "").strip() or (str(latest.get("draft_id")) if latest else "")
    draft = pipeline.load_draft(draft_id) or latest
    summary = approval_summary(draft_id=draft_id)
    address = str(payload.get("physical_address") or "").strip()
    segment_id = str(payload.get("segment_id") or "").strip() or None
    try:
        pipeline.validate_push_request(draft, summary, address)
    except PipelineError as err:
        return JSONResponse(status_code=err.status_code, content={
            "passed": False, "error": err.to_dict(),
            "state": pipeline.pipeline_state(draft_id=draft_id or None),
            "auto_send": False, "auto_publish": False,
        })
    settings = load_settings()
    api_key = settings.get("klaviyo_api_key", "")
    if not api_key:
        return JSONResponse(status_code=409, content={
            "passed": False,
            "error": {"code": "klaviyo_not_configured",
                      "message": "No Klaviyo API key configured. Save one on the Settings page first."},
            "state": pipeline.pipeline_state(draft_id=draft_id or None),
            "auto_send": False,
        })
    images: dict = {}
    upload_warnings: list[str] = []
    if HERO_ASSET.is_file():
        try:
            uploaded = klaviyo_client.upload_image_file(api_key, HERO_ASSET, "Strawberry Shortcake hero")
            images["hero_url"] = uploaded["url"]
        except KlaviyoError as err:
            upload_warnings.append("Hero image upload failed: " + err.message)
    else:
        upload_warnings.append("Hero image asset missing, so the email template has no product image.")
    logo_bytes = _convert_webp_to_png_bytes(LOGO_ASSET)
    if logo_bytes:
        try:
            uploaded = klaviyo_client.upload_image_bytes(
                api_key, "vapebarusa_logo.png", logo_bytes, "image/png", "Vape Bar USA logo")
            images["logo_url"] = uploaded["url"]
        except KlaviyoError as err:
            upload_warnings.append("Logo upload failed: " + err.message)
    else:
        upload_warnings.append("Logo could not be converted to PNG for Klaviyo upload; the template uses a text logo.")
    html_text = pipeline.build_klaviyo_html(
        draft, address,
        logo_url=str(images.get("logo_url") or ""),
        hero_url=str(images.get("hero_url") or ""),
    )
    try:
        result = klaviyo_client.push_campaign_draft(api_key, draft, html_text, segment_id=segment_id)
    except KlaviyoError as err:
        return JSONResponse(status_code=err.status_code, content={
            "passed": False, "error": err.to_dict(),
            "state": pipeline.pipeline_state(draft_id=draft_id or None),
            "auto_send": False,
        })
    result.setdefault("warnings", [])
    result["warnings"] = upload_warnings + list(result["warnings"])
    result["images"] = images
    entry = pipeline.record_push({
        "pushed_at": result.get("pushed_at"),
        "draft_id": draft_id,
        "campaign_id": draft.get("campaign_id") if isinstance(draft, dict) else "",
        "template": result.get("template"),
        "campaign": result.get("campaign"),
        "segment_id": segment_id,
        "images": images,
        "physical_address_used": True,
        "gates_approved": summary.get("approved") or [],
        "auto_send": False,
    })
    return {
        "passed": True,
        "pushed": True,
        "klaviyo": result,
        "record": entry,
        "state": pipeline.pipeline_state(draft_id=draft_id or None),
        "auto_send": False,
        "auto_publish": False,
        "note": "Klaviyo draft content created only. A person still schedules the campaign inside Klaviyo; this dashboard has no send endpoint.",
    }


@app.post("/approval/record")
def approval_record(data: dict):
    """Record a human gate decision (G1-G6) to the local CSV approval log."""
    if not isinstance(data, dict):
        return JSONResponse(status_code=400, content={"error": {"code": "invalid_request", "message": "JSON object required."}, "auto_send": False, "auto_publish": False})
    draft_id = str(data.get("draft_id") or "").strip()
    try:
        rec = record_approval(
            gate=data.get("gate"),
            reviewer=data.get("reviewer") or data.get("reviewer_name") or "",
            decision=data.get("decision"),
            notes=data.get("notes", ""),
            role=data.get("role", ""),
            draft_id=draft_id,
        )
    except ApprovalError as err:
        return JSONResponse(status_code=err.status_code, content={
            "error": err.to_dict(), "auto_send": False, "auto_publish": False,
        })
    return {
        "recorded": rec, "persisted": True,
        "recorded_at": rec["date"],
        "summary": approval_summary(draft_id=rec.get("draft_id", "")),
        "auto_send": False, "auto_publish": False,
        "note": "Recorded to dashboard CSV approval log. " + DEMO_NOTE,
    }

def _approvals_context(message=None, alert_type="ok", draft_id=None):
    latest_draft = _load_latest_email_draft()
    active_draft_id = str(latest_draft.get("draft_id")) if latest_draft else ""
    if draft_id is not None:
        active_draft_id = str(draft_id or "").strip()
    summary = approval_summary(draft_id=active_draft_id)
    # Determine the next gate to record: the first pending gate in G1‑G6 order
    order = ["G1", "G2", "G3", "G4", "G5", "G6"]
    next_gate = None
    for g in order:
        if g in summary["pending"]:
            next_gate = g
            break
    linked_draft = latest_draft if latest_draft and latest_draft.get("draft_id") == active_draft_id else None
    return {
        "page": "approvals",
        "summary": summary,
        "linked_draft": linked_draft,
        "draft_id": active_draft_id,
        "gate_options": approvals.GATES,
        "decisions": approvals.VALID_DECISIONS,
        "demo_note": DEMO_NOTE,
        "message": message,
        "alert_type": alert_type,
        "next_gate": next_gate,
    }

@app.get("/approvals", response_class=HTMLResponse)
def approvals_page(request: Request, draft_id: str = ""):
    return templates.TemplateResponse(
        request=request,
        name="approvals.html",
        context=_approvals_context(draft_id=draft_id or None),
    )

@app.post("/approvals", response_class=HTMLResponse)
async def approvals_submit(request: Request):
    form = await request.form()
    submitted_draft_id = str(form.get("draft_id") or "").strip()
    latest_draft = _load_latest_email_draft()
    target_draft_id = submitted_draft_id or (str(latest_draft.get("draft_id")) if latest_draft else "")
    try:
        rec = record_approval(
            gate=str(form.get("gate") or ""),
            reviewer=str(form.get("reviewer_name") or form.get("reviewer") or ""),
            decision=str(form.get("decision") or ""),
            notes=str(form.get("notes") or ""),
            role=str(form.get("role") or ""),
            draft_id=target_draft_id,
        )
        msg = f"Recorded {rec['decision']} for {rec['gate']} by {rec['reviewer_name']} at {rec['date']}."
        if rec.get("draft_id"):
            msg += f" Linked draft: {rec['draft_id']}."
        return templates.TemplateResponse(request=request, name="approvals.html", context=_approvals_context(msg, "ok", draft_id=target_draft_id))
    except ApprovalError as err:
        return templates.TemplateResponse(request=request, name="approvals.html",
                                          context=_approvals_context(err.message, "bad", draft_id=target_draft_id or None), status_code=err.status_code)

@app.get("/api/approvals")
def approvals_api(draft_id: str = ""):
    return approval_summary(draft_id=draft_id)

@app.get("/generated/{filename}")
def generated_download(filename: str):
    """Serve AI-generated draft JSON files saved under dashboard/generated/."""
    if not _re.fullmatch(r"[A-Za-z0-9_\-]+\.json", filename):
        raise HTTPException(status_code=404, detail="Invalid generated filename.")
    base = GENERATED_DIR.resolve()
    path = (base / filename).resolve()
    if path.parent != base or not path.is_file():
        raise HTTPException(status_code=404, detail=f"Generated draft '{filename}' not found.")
    return FileResponse(path, filename=filename, media_type="application/json")

EMAIL_ASSET_MEDIA_TYPES = {
    ".webp": "image/webp",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".svg": "image/svg+xml",
}

@app.get("/email-assets/{filename}")
def email_asset(filename: str):
    """Serve only the two whitelisted email mockup assets (no arbitrary filesystem access)."""
    path = EMAIL_ASSETS.get(filename)
    if path is None or not path.is_file():
        raise HTTPException(status_code=404, detail="Unknown email asset.")
    media_type = EMAIL_ASSET_MEDIA_TYPES.get(path.suffix.lower(), "application/octet-stream")
    # Serve inline with an explicit image media type so the mockup's <img> tags render.
    return FileResponse(path, media_type=media_type)

@app.get("/downloads/{name}")
def download(name: str):
    path = DOWNLOADS.get(name)
    if path is None or not Path(path).is_file():
        raise HTTPException(status_code=404, detail=f"Unknown or missing download '{name}'. Valid: {sorted(DOWNLOADS)}")
    if name == "email_mockup_html":
        rewritten = _rewrite_mockup_assets(Path(path).read_text(encoding="utf-8"))
        return Response(content=rewritten, media_type="text/html; charset=utf-8")
    return FileResponse(path, filename=Path(path).name)
