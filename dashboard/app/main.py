from pathlib import Path
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from app.validators import validate_campaign, validate_product, check_content_compliance
from app.products_data import PARENTS, FLAVOR_TO_PARENT, FLAVOR_SUFFIX, WARNING, RESTRICTED_STATES
from app.prompts import MASTER_SYSTEM, EMAIL_COPY_PROMPT, PRODUCT_COPY_PROMPT

app = FastAPI(title="Zada Zada AI Automation", description="AI Email Marketing and Product SEO Assessment Workspace — drafts only, human approval required, never sends/publishes.", version="2.0.0")
BASE = Path(__file__).resolve().parent.parent.parent  # zada_assessment/
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")
APPROVALS: list[dict] = []  # in-memory demo log (production: DB/CRM); never auto-approves

DOWNLOADS = {
 "email_campaign_json": BASE/"test1_email_marketing/data/campaign_output.json",
 "email_mockup_html": BASE/"test1_email_marketing/04_Email_Mockup.html",
 "email_plain_text": BASE/"test1_email_marketing/data/plain_text.txt",
 "test1_flow": BASE/"test1_email_marketing/flow_diagram.svg",
 "test2_flow": BASE/"test2_product_seo/flow_diagram.svg",
 "bigcommerce_csv": BASE/"test2_product_seo/data/BigCommerce_Import_ProvidedSchema_50col.csv",
 "seo_sheet_csv": BASE/"test2_product_seo/data/seo_sheet_all_10.csv",
 "seo_sheet_xlsx": BASE/"test2_product_seo/data/seo_sheet_all_10.xlsx",
 "product_specs_json": BASE/"test2_product_seo/data/product_specs.json",
 "keyword_research_csv": BASE/"test2_product_seo/data/keyword_research.csv",
 "raz_schema_json": BASE/"test2_product_seo/schema/raz-ryl-vue-70k-replacement-pod_schema.json",
 "lm_schema_json": BASE/"test2_product_seo/schema/lost-mary-mt35000-turbo-disposable-vape_schema.json",
 "geek_schema_json": BASE/"test2_product_seo/schema/geek-bar-pulse-x2-disposable-vape_schema.json",
}

@app.get("/", response_class=HTMLResponse)
def dashboard(request: Request):
    return templates.TemplateResponse(request=request, name="index.html", context={})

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
    """Returns the fact-locked Strawberry Shortcake draft (validates first). Draft/export only — no Klaviyo send endpoint exists."""
    qa = validate_campaign(data)
    draft_path = DOWNLOADS["email_campaign_json"]
    import json as _json
    campaign = _json.loads(draft_path.read_text()) if draft_path.exists() else {}
    if data.get("discounted_price") and campaign:
        campaign = {**campaign, "requested_discounted_price": data.get("discounted_price")}
    return {"module":"email_marketing","human_approval_required":True,"auto_send":False,
            "qa":qa,"campaign":campaign,
            "downloads":{"mockup_html":"/downloads/email_mockup_html","plain_text":"/downloads/email_plain_text","flow_diagram":"/downloads/test1_flow"},
            "note":"Human must complete gates G1-G6 (physical CAN-SPAM address, live segment counts, restricted-state confirmation) before any manual Klaviyo send."}

@app.post("/products/validate")
def product_validate(data: dict):
    result = validate_product(data)
    return {"module":"product_seo","qa":result,"ready_for_ai":result["passed"]}

@app.get("/products")
def list_products():
    return {"count":len(PARENTS),"parents":[{"parent_sku":k,"line":v["line"],"slug":v["slug"],"status":v["status"],"flavors":v["flavors"],"price":v["price"],"sale_price":v["sale_price"]} for k,v in PARENTS.items()],
            "supplied_flavor_map":FLAVOR_TO_PARENT,"restricted_states_draft":RESTRICTED_STATES}

@app.post("/products/generate")
def product_generate(data: dict):
    """Fact-locked draft record for a supplied flavor/parent. No publishing. Quetext flagged as human step."""
    name = (data.get("product_name") or "").strip()
    sku = data.get("parent_sku") or FLAVOR_TO_PARENT.get(name)
    # fuzzy: match flavor substring
    if not sku:
        for flavor,psku in FLAVOR_TO_PARENT.items():
            if flavor.lower() in name.lower() or name.lower() in flavor.lower(): sku=psku; break
    if not sku:
        return {"module":"product_seo","passed":False,"errors":[f"Unknown supplied product '{name}'. Use one of the 10 supplied flavors or a parent SKU from GET /products."],"human_approval_required":True,"auto_publish":False}
    p = PARENTS[sku]
    qa = validate_product({"product_name":p["line"],"manufacturer_url":p["source_url"],"source_verified":True,"restricted_states":RESTRICTED_STATES})
    content_qa = check_content_compliance(p["line"]+" "+WARNING)
    return {"module":"product_seo","passed":bool(qa["passed"] and content_qa["passed"]),"human_approval_required":True,"auto_publish":False,
      "product":{"parent_sku":sku,"product_name":p["line"],"slug":p["slug"],"url":f"/products/{p['slug']}","status":p["status"],"price":p["price"],"sale_price":p["sale_price"],"meta_title":p["meta_title"],"specs":p["specs"],"variants":[{"flavor":f,"sku":f"{sku}-{FLAVOR_SUFFIX.get(f, f[:2].upper())}"} for f in p["flavors"]],"source_url":p["source_url"],"warning":WARNING},
      "qa":{"product_validation":qa,"content_compliance":content_qa,"quetext":"HUMAN_STEP_REQUIRED — see reports/plagiarism_*.md (no score faked)"},
      "downloads":{"bigcommerce_csv":"/downloads/bigcommerce_csv","seo_sheet":"/downloads/seo_sheet_csv","schema_json":f"/downloads/{p['key']}_schema_json" if p["key"] in ("raz","lm","geek") else None,"specs_json":"/downloads/product_specs_json"},
      "note":"Draft only (Product Visible=FALSE in CSV). Human: confirm VERIFY flags, run Quetext >=95%, sandbox-import test, then approve."}

@app.post("/qa/content")
def content_qa(data: dict):
    return check_content_compliance(data.get("content",""))

@app.post("/approval/record")
def approval_record(data: dict):
    rec={"gate":data.get("gate",""),"reviewer":data.get("reviewer",""),"decision":data.get("decision",""),"notes":data.get("notes",""),"auto_send":False,"auto_publish":False}
    APPROVALS.append(rec)
    return {"recorded":rec,"total_in_memory":len(APPROVALS),"note":"Demo in-memory log only; production must persist to CRM with authenticated reviewer identity."}

@app.get("/downloads/{name}")
def download(name: str):
    key = "lm_schema_json" if name=="lm_schema_json" else "geek_schema_json" if name=="geek_schema_json" else "raz_schema_json" if name=="raz_schema_json" else name
    path = DOWNLOADS.get(key)
    if path is None or not Path(path).exists():
        raise HTTPException(status_code=404, detail=f"Unknown or missing download '{name}'. Valid: {sorted(DOWNLOADS)}")
    return FileResponse(path, filename=Path(path).name)
