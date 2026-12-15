const titles = {overview:"Overview",email:"Email marketing",products:"Product SEO",quality:"Quality control"};
const pages = [...document.querySelectorAll(".page")];
function showPage(name){
  pages.forEach(p=>p.classList.toggle("active",p.id===`page-${name}`));
  document.querySelectorAll(".nav-item").forEach(b=>b.classList.toggle("active",b.dataset.page===name));
  document.getElementById("pageTitle").textContent=titles[name]||"Overview";
  document.getElementById("crumb").textContent=(titles[name]||"Overview").toUpperCase();
  document.getElementById("sidebar").classList.remove("open");
}
document.querySelectorAll("[data-page]").forEach(b=>b.addEventListener("click",()=>showPage(b.dataset.page)));
document.querySelectorAll("[data-go]").forEach(b=>b.addEventListener("click",()=>showPage(b.dataset.go)));
document.getElementById("menuBtn").addEventListener("click",()=>document.getElementById("sidebar").classList.toggle("open"));

const API_BASE = ""; // Same-origin FastAPI. Change this if frontend and API run on different hosts.
function renderResult(target, result){
  const el=document.getElementById(target);
  const errors=result.errors||[];
  const warnings=result.warnings||[];
  el.innerHTML=`<div class="result-summary ${result.passed?"ok":"bad"}"><strong>${result.passed?"Checks passed":"Action required"}</strong><span>${errors.length} error(s) · ${warnings.length} warning(s)</span></div>
  ${errors.length?`<div class="result-list"><b>Errors</b>${errors.map(x=>`<p>• ${escapeHtml(x)}</p>`).join("")}</div>`:""}
  ${warnings.length?`<div class="result-list"><b>Warnings</b>${warnings.map(x=>`<p>• ${escapeHtml(x)}</p>`).join("")}</div>`:""}
  ${!errors.length&&!warnings.length?'<p class="success-note">No validation errors were returned. Complete the remaining manual review gates.</p>':""}`;
}
function escapeHtml(s){return String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}
async function postJSON(path,data,target){
  const el=document.getElementById(target);
  el.innerHTML='<div class="loading-state">Running validation…</div>';
  try{
    const response=await fetch(`${API_BASE}${path}`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});
    const result=await response.json();
    if(!response.ok) throw new Error(result.detail?JSON.stringify(result.detail):`HTTP ${response.status}`);
    renderResult(target,result.qa||result);
  }catch(err){
    el.innerHTML=`<div class="result-summary bad"><strong>Could not reach the API</strong><span>${escapeHtml(err.message)}</span></div><p class="api-help">Start FastAPI with <code>uvicorn app.main:app --reload</code> and refresh this page.</p>`;
  }
}
document.getElementById("emailForm").addEventListener("submit",e=>{
  e.preventDefault();const f=new FormData(e.currentTarget);
  const data={campaign_name:f.get("campaign_name"),product_name:f.get("product_name"),original_price:Number(f.get("original_price")),discounted_price:Number(f.get("discounted_price")),audience_segments:f.getAll("segments"),previous_open_rate:Number(f.get("previous_open_rate")),previous_ctr:Number(f.get("previous_ctr")),previous_order_rate:Number(f.get("previous_order_rate")),minimum_age:21,exclude_unengaged:f.get("exclude_unengaged")==="on"};
  postJSON("/email/validate",data,"emailResult");
});
document.getElementById("productForm").addEventListener("submit",e=>{
  e.preventDefault();const f=new FormData(e.currentTarget);
  const puff=f.get("puff_count");
  const data={product_name:f.get("product_name"),manufacturer_url:f.get("manufacturer_url")||null,puff_count:puff?Number(puff):null,liquid_volume:f.get("liquid_volume")||null,nicotine_strength:f.get("nicotine_strength")||null,battery:f.get("battery")||null,flavors:(f.get("flavors")||"").split(",").map(x=>x.trim()).filter(Boolean),restricted_states:(f.get("restricted_states")||"").split(",").map(x=>x.trim()).filter(Boolean),source_verified:f.get("source_verified")==="on"};
  postJSON("/products/validate",data,"productResult");
});
async function postGenerated(path,data,target,buildHtml){
  const el=document.getElementById(target); el.innerHTML='<div class="loading-state">Generating draft…</div>';
  try{
    const response=await fetch(`${API_BASE}${path}`,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});
    const result=await response.json(); if(!response.ok) throw new Error(result.detail?JSON.stringify(result.detail):`HTTP ${response.status}`);
    el.innerHTML=buildHtml(result);
  }catch(err){ el.innerHTML=`<div class="result-summary bad"><strong>Could not reach the API</strong><span>${escapeHtml(err.message)}</span></div>`; }
}
function emailFormData(){
  const f=new FormData(document.getElementById("emailForm"));
  return {campaign_name:f.get("campaign_name"),product_name:f.get("product_name"),original_price:Number(f.get("original_price")),discounted_price:Number(f.get("discounted_price")),audience_segments:f.getAll("segments"),minimum_age:21,exclude_unengaged:f.get("exclude_unengaged")==="on"};
}
const eg=document.getElementById("emailGenerateBtn");
if(eg) eg.addEventListener("click",()=>postGenerated("/email/generate",emailFormData(),"emailGenerated",r=>{
  const c=r.campaign||{}; const subs=(c.subjects||[]).map(s=>`<p>• <b>${escapeHtml(s.id)}:</b> ${escapeHtml(s.text)}</p>`).join("");
  return `<div class="result-summary ${r.qa&&r.qa.passed?"ok":"bad"}"><strong>Draft generated — human approval required</strong><span>auto_send: ${r.auto_send} · QA passed: ${r.qa?r.qa.passed:"?"}</span></div>${subs}<p class="success-note">${escapeHtml(c.headline||"")} — ${escapeHtml(r.note||"")}</p>`;
}));
const pg=document.getElementById("productGenerateBtn");
if(pg) pg.addEventListener("click",()=>{
  const f=new FormData(document.getElementById("productForm"));
  postGenerated("/products/generate",{product_name:f.get("product_name")},"productGenerated",r=>{
    if(!r.product) return `<div class="result-summary bad"><strong>Action required</strong><span>${escapeHtml((r.errors||[]).join(" "))}</span></div>`;
    const p=r.product; const vars=(p.variants||[]).map(v=>`<p>• ${escapeHtml(v.flavor)} — ${escapeHtml(v.sku)}</p>`).join("");
    return `<div class="result-summary ok"><strong>${escapeHtml(p.product_name)}</strong><span>${escapeHtml(p.slug)} · $${p.sale_price} sale · status ${escapeHtml(p.status)}</span></div>${vars}<p class="success-note">${escapeHtml(p.meta_title||"")} · Quetext: human step required.</p>`;
  });
});
function updateCount(){const n=document.querySelectorAll(".review-list input:checked").length;document.getElementById("checkCount").textContent=`${n} of 8 verified`;}
document.querySelectorAll(".review-list input").forEach(x=>x.addEventListener("change",updateCount));
document.getElementById("resetChecks").addEventListener("click",()=>{document.querySelectorAll(".review-list input").forEach(x=>x.checked=false);updateCount();});
