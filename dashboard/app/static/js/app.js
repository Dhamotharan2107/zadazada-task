// Mobile navigation toggle.
var navToggle = document.getElementById("navToggle");
var primaryNav = document.getElementById("primaryNav");
if (navToggle && primaryNav) {
  navToggle.addEventListener("click", function () {
    var open = primaryNav.classList.toggle("open");
    navToggle.setAttribute("aria-expanded", open ? "true" : "false");
  });
  primaryNav.querySelectorAll("a").forEach(function (link) {
    link.addEventListener("click", function () {
      primaryNav.classList.remove("open");
      navToggle.setAttribute("aria-expanded", "false");
    });
  });
}

// Home form: workflow cards control which fields are visible.
var workflowInputs = document.querySelectorAll('input[name="workflow"]');
function currentWorkflow() {
  var checked = document.querySelector('input[name="workflow"]:checked');
  return checked ? checked.value : "both";
}
var WORKFLOW_COPY = {
  both: {
    label: "Email + product content",
    description: "We’ll check both examples and bring your results together in one report."
  },
  email: {
    label: "Email campaign",
    description: "We’ll check the offer, audience and wording, then show you what needs a person."
  },
  products: {
    label: "Product content",
    description: "We’ll check the product details and search content, then show you what needs a person."
  }
};
var summaryLabel = document.querySelector("[data-workflow-label]");
var summaryDescription = document.querySelector("[data-workflow-description]");
var summaryItems = document.querySelectorAll("[data-summary]");

function updateWorkflowSummary(value) {
  var copy = WORKFLOW_COPY[value] || WORKFLOW_COPY.both;
  if (summaryLabel) summaryLabel.textContent = copy.label;
  if (summaryDescription) summaryDescription.textContent = copy.description;
  summaryItems.forEach(function (item) {
    var key = item.dataset.summary;
    item.classList.toggle("is-off", value !== "both" && key !== value);
  });
}

function updateWorkflowFields() {
  if (!workflowInputs.length) return;
  var value = currentWorkflow();
  var emailFields = document.getElementById("emailFields");
  var productFields = document.getElementById("productFields");
  if (emailFields) emailFields.hidden = value === "products";
  if (productFields) productFields.hidden = value === "email";
  updateWorkflowSummary(value);
}
workflowInputs.forEach(function (input) {
  input.addEventListener("change", updateWorkflowFields);
});
updateWorkflowFields();

// Nav shortcuts: pick a workflow then scroll to the form.
document.querySelectorAll("[data-pick-workflow]").forEach(function (link) {
  link.addEventListener("click", function () {
    if (!workflowInputs.length) return;
    var wanted = link.dataset.pickWorkflow;
    workflowInputs.forEach(function (input) {
      input.checked = input.value === wanted;
    });
    updateWorkflowFields();
    var run = document.getElementById("run");
    if (run) run.scrollIntoView({behavior: "smooth", block: "start"});
  });
});

// Report: show only items with problems.
var onlyIssues = document.getElementById("only-issues");
if (onlyIssues) {
  onlyIssues.addEventListener("change", function () {
    document.querySelectorAll(".product").forEach(function (section) {
      section.hidden = onlyIssues.checked && section.dataset.worst === "PASS";
    });
  });
}

// Report: expand or collapse every collapsible check group at once.
var reportDetailsToggle = document.getElementById("toggleReportDetails");
if (reportDetailsToggle) {
  reportDetailsToggle.addEventListener("click", function () {
    var expand = reportDetailsToggle.getAttribute("aria-expanded") !== "true";
    document.querySelectorAll(".report-page details").forEach(function (detail) {
      detail.open = expand;
    });
    reportDetailsToggle.setAttribute("aria-expanded", expand ? "true" : "false");
    reportDetailsToggle.textContent = expand ? "Collapse all details" : "Expand all details";
  });
}

// Home form: live savings message for the price fields.
var originalPrice = document.getElementById("original_price");
var discountedPrice = document.getElementById("discounted_price");
var savingsMessage = document.getElementById("savingsMessage");
var savingsText = document.querySelector("[data-savings-text]");
function money(value) {
  return "$" + value.toFixed(2);
}
function updateSavings() {
  if (!originalPrice || !discountedPrice || !savingsMessage || !savingsText) return;
  var original = parseFloat(originalPrice.value);
  var discounted = parseFloat(discountedPrice.value);
  if (!isFinite(original) || !isFinite(discounted) || original <= 0 || discounted < 0) {
    savingsMessage.classList.add("is-invalid");
    savingsText.textContent = "Enter both prices to see the customer saving.";
    return;
  }
  if (discounted >= original) {
    savingsMessage.classList.add("is-invalid");
    savingsText.textContent = "The new sale price must be lower than the original price.";
    return;
  }
  var saving = original - discounted;
  var percent = Math.round((saving / original) * 100);
  savingsMessage.classList.remove("is-invalid");
  savingsText.textContent = "Customers save " + money(saving) + " (" + percent + "%).";
}
[originalPrice, discountedPrice].forEach(function (input) {
  if (input) input.addEventListener("input", updateSavings);
});
updateSavings();

// Home form: show a spinner while the report is being prepared.
var contentForm = document.getElementById("contentForm");
if (contentForm) {
  contentForm.addEventListener("submit", function () {
    var button = contentForm.querySelector(".submit-button");
    if (!button) return;
    button.classList.add("is-loading");
    button.setAttribute("aria-busy", "true");
  });
}
// Restore the button if the browser shows this page again from cache.
window.addEventListener("pageshow", function () {
  document.querySelectorAll(".submit-button.is-loading").forEach(function (button) {
    button.classList.remove("is-loading");
    button.removeAttribute("aria-busy");
  });
});

// ---------- AI draft generation (email campaign + product content) ----------
(function () {
  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }
  function safeHref(url) {
    if (typeof url !== "string") return null;
    var trimmed = url.trim();
    if (trimmed.indexOf("/") === 0 || trimmed.indexOf("https://") === 0 || trimmed.indexOf("http://") === 0) return trimmed;
    return null;
  }
  function addLink(parent, label, url) {
    var href = safeHref(url);
    if (href) {
      var a = el("a", "ai-link", label);
      a.href = href;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      parent.appendChild(a);
    } else {
      parent.appendChild(el("span", "ai-link-plain", label));
    }
  }
  function addList(parent, items, ordered) {
    var ul = el(ordered ? "ol" : "ul", "ai-list");
    (items || []).forEach(function (item) {
      ul.appendChild(el("li", "", item));
    });
    parent.appendChild(ul);
  }
  function statusPanel(container, message, kind) {
    container.hidden = false;
    container.innerHTML = "";
    container.appendChild(el("div", "ai-panel ai-" + (kind || "loading")));
    var panel = container.firstChild;
    if (kind === "loading") {
      var spinner = el("span", "ai-inline-spinner");
      spinner.setAttribute("aria-hidden", "true");
      panel.appendChild(spinner);
    }
    panel.appendChild(el("p", "ai-status-text", message));
    return panel;
  }
  function errorPanel(container, error) {
    var err = error && typeof error === "object" ? error : { message: String(error || "Generation failed.") };
    var panel = statusPanel(container, "", "error");
    panel.appendChild(el("h3", "", "Generation failed"));
    panel.appendChild(el("p", "", err.message || "The AI request could not be completed."));
    if (err.code) panel.appendChild(el("p", "ai-error-code", "Error code: " + err.code));
    if (err.details) {
      var details = err.details;
      if (details.details && details.details.reason) {
        panel.appendChild(el("p", "ai-error-detail", "Reason: " + String(details.details.reason).slice(0, 600)));
      } else if (details.reason) {
        panel.appendChild(el("p", "ai-error-detail", "Reason: " + String(details.reason).slice(0, 600)));
      }
    }
    if (err.code === "missing_api_key" || err.code === "invalid_api_key") {
      var link = el("a", "button button-primary ai-settings-link", "Open Settings");
      link.href = "/settings";
      panel.appendChild(link);
    }
    panel.appendChild(el("p", "ai-footnote", "No static or fallback copy was substituted. Nothing was sent or published."));
    return panel;
  }
  function section(container, title) {
    var wrap = el("section", "ai-block");
    wrap.appendChild(el("h3", "", title));
    container.appendChild(wrap);
    return wrap;
  }
  function kv(parent, label, value) {
    if (value === undefined || value === null || value === "") return;
    var row = el("p", "ai-kv");
    row.appendChild(el("b", "", label + ": "));
    row.appendChild(el("span", "", value));
    parent.appendChild(row);
  }
  function qaBlock(parent, qa) {
    if (!qa) return;
    var block = el("div", "ai-qa");
    block.appendChild(el("h4", "", "Quality checks"));
    var fact = qa.fact_consistency || {};
    var compliance = qa.content_compliance || {};
    var validation = qa.campaign_validation || qa.product_validation || {};
    kv(block, "Fact consistency", fact.passed ? "Passed" : "Needs review");
    kv(block, "Compliance", compliance.passed ? "Passed" : "Needs review");
    kv(block, "Validation", validation.passed ? "Passed" : "Needs review");
    var issues = []
      .concat(validation.errors || [])
      .concat(compliance.errors || [])
      .concat(fact.errors || [])
      .concat(qa.warnings || []);
    if (issues.length) addList(block, issues);
    if (qa.quetext) kv(block, "Originality", qa.quetext);
    parent.appendChild(block);
  }
  function downloadBlock(parent, data) {
    var block = el("div", "ai-downloads");
    block.appendChild(el("h4", "", "Drafts and downloads"));
    var list = el("div", "ai-download-links");
    var dl = data.download || {};
    if (dl.url && safeHref(dl.url) && dl.url.indexOf("/generated/") === 0) {
      var a = el("a", "button button-primary", "Download generated draft (JSON)");
      a.href = dl.url;
      a.setAttribute("download", dl.filename || "draft.json");
      list.appendChild(a);
    }
    var ex = data.downloads || {};
    Object.keys(ex).forEach(function (key) {
      if (!ex[key]) return;
      var link = el("a", "button button-quiet", key.replace(/_/g, " "));
      var href = safeHref(ex[key]);
      if (href) { link.href = href; link.target = "_blank"; link.rel = "noopener noreferrer"; }
      list.appendChild(link);
    });
    block.appendChild(list);
    parent.appendChild(block);
  }

  function renderEmail(container, data) {
    var c = data.campaign || {};
    container.hidden = false;
    container.innerHTML = "";
    var panel = el("div", "ai-panel ai-success");
    container.appendChild(panel);
    panel.appendChild(el("p", "ai-badge", "AI-GENERATED DRAFT · HUMAN APPROVAL REQUIRED · NOT SENT"));
    panel.appendChild(el("h2", "", c.headline || "Email campaign draft"));
    var gb = c.generated_by || {};
    kv(panel, "Generated by", (gb.provider || "groq") + " · " + (gb.model || "") + (gb.correction_rounds ? " · correction rounds: " + gb.correction_rounds : ""));
    kv(panel, "Product", c.product);
    kv(panel, "Prices", "$" + Number(c.original_price).toFixed(2) + " → $" + Number(c.sale_price).toFixed(2) + " (save $" + Number(c.savings).toFixed(2) + ")");
    var subj = section(panel, "Subject lines");
    addList(subj, (c.subjects || []).map(function (s) {
      return String.fromCharCode(65 + (s.id ? s.id.charCodeAt(0) - 65 : 0)) + ". " + s.text + " (" + s.characters + " chars)" + (s.angle ? " — " + s.angle : "");
    }));
    var prev = section(panel, "Preview text");
    addList(prev, (c.preview_texts || []).map(function (p) { return p.text; }));
    var body = section(panel, "Body copy");
    (c.body_sections || []).forEach(function (b) {
      body.appendChild(el("h4", "", b.heading));
      body.appendChild(el("p", "ai-body-copy", b.copy));
    });
    if (c.compliance_footer) {
      body.appendChild(el("p", "ai-footer-copy", c.compliance_footer));
    }
    var cta = section(panel, "Call to action");
    if (c.cta) {
      var p1 = el("p", "ai-kv");
      p1.appendChild(el("b", "", "Primary: "));
      addLink(p1, c.cta.primary_label || "Primary CTA", c.cta.primary_url);
      cta.appendChild(p1);
      var p2 = el("p", "ai-kv");
      p2.appendChild(el("b", "", "Secondary: "));
      addLink(p2, c.cta.secondary_label || "Secondary CTA", c.cta.secondary_url);
      cta.appendChild(p2);
    }
    if ((c.design_recommendations || []).length) {
      var design = section(panel, "Design recommendations");
      addList(design, c.design_recommendations);
    }
    if ((c.flags || []).length) {
      var flags = section(panel, "Human review flags");
      addList(flags, c.flags);
    }
    qaBlock(panel, data.qa || c.qa);
    downloadBlock(panel, data);
    panel.appendChild(el("p", "ai-footnote", data.note || ""));
  }

  function renderProduct(container, data) {
    var p = data.product || {};
    container.hidden = false;
    container.innerHTML = "";
    var panel = el("div", "ai-panel ai-success");
    container.appendChild(panel);
    panel.appendChild(el("p", "ai-badge", "AI-GENERATED DRAFT · HUMAN APPROVAL REQUIRED · NOT PUBLISHED"));
    panel.appendChild(el("h2", "", p.product_name || "Product content draft"));
    var gb = p.generated_by || data.generated_by || {};
    kv(panel, "Product", (p.product_name || "") + (p.flavor ? " — " + p.flavor : ""));
    kv(panel, "Variant SKU", p.variant_sku);
    kv(panel, "Manufacturer source", p.source_url);
    kv(panel, "Status", p.status);
    kv(panel, "Verified specs only", p.specs_verified ? "Yes" : "No");
    var seo = section(panel, "Search metadata");
    kv(seo, "Meta title", (p.meta_title || "") + " (" + (p.meta_title || "").length + " chars)");
    kv(seo, "Meta description", (p.meta_description || "") + " (" + (p.meta_description || "").length + " chars)");
    kv(seo, "Image alt text", p.image_alt_text);
    var desc = section(panel, "Product description");
    kv(desc, "Word count", p.word_count);
    var text = p.description_text || "";
    text.split(/\n+/).forEach(function (line) {
      if (line.trim()) desc.appendChild(el("p", "ai-body-copy", line.trim()));
    });
    var faq = section(panel, "FAQs");
    (p.faqs || []).forEach(function (f) {
      faq.appendChild(el("h4", "", f.question));
      faq.appendChild(el("p", "ai-body-copy", f.answer));
    });
    var specs = section(panel, "Verified manufacturer specifications");
    var list = el("ul", "ai-list");
    Object.keys(p.verified_specs || {}).forEach(function (key) {
      list.appendChild(el("li", "", key + ": " + p.verified_specs[key]));
    });
    specs.appendChild(list);
    if ((p.category_recommendations || []).length) {
      var cats = section(panel, "Category recommendations");
      addList(cats, p.category_recommendations);
    }
    if ((p.internal_links || []).length) {
      var links = section(panel, "Internal link recommendations");
      p.internal_links.forEach(function (l) {
        var row = el("p", "ai-kv");
        if (typeof l === "string") { row.appendChild(el("span", "", l)); }
        else { addLink(row, l.label || l.url, l.url); }
        links.appendChild(row);
      });
    }
    if (p.estimates && p.estimates.note) {
      var est = section(panel, "Unverified guesses (not verified facts)");
      est.appendChild(el("p", "ai-body-copy", p.estimates.note));
      addList(est, (p.estimates.keyword_estimates || []).map(function (k) {
        return (k.keyword || "") + " — " + (k.role || "keyword") + " · unverified guess volume " + (k.search_volume_unverified_guess_monthly_us || "n/a") + "/mo · KD " + (k.keyword_difficulty_unverified_guess_0_100 || "n/a") + " (unverified guess)";
      }));
    }
    if ((p.flags || []).length) {
      var flags = section(panel, "Human review flags");
      addList(flags, p.flags);
    }
    qaBlock(panel, data.qa);
    downloadBlock(panel, data);
    panel.appendChild(el("p", "ai-footnote", data.note || ""));
  }

  function setLoading(button, container, message) {
    button.classList.add("is-loading");
    button.disabled = true;
    button.setAttribute("aria-busy", "true");
    statusPanel(container, message, "loading");
  }
  function clearLoading(button) {
    button.classList.remove("is-loading");
    button.disabled = false;
    button.removeAttribute("aria-busy");
  }
  async function postJson(url, payload) {
    var response;
    try {
      response = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json", "Accept": "application/json" },
        body: JSON.stringify(payload)
      });
    } catch (networkErr) {
      throw { code: "network_error", message: "Could not reach the dashboard server. Check that it is running and try again." };
    }
    var body = null;
    try { body = await response.json(); } catch (parseErr) { body = null; }
    if (!response.ok) {
      if (body && body.error) throw body.error;
      throw { code: "http_" + response.status, message: "Generation failed (HTTP " + response.status + ")." };
    }
    if (!body || body.passed === false) {
      throw (body && body.error) || { code: "generation_failed", message: "Generation did not complete." };
    }
    return body;
  }

  var emailButton = document.getElementById("emailAiButton");
  var emailResult = document.getElementById("emailAiResult");
  if (emailButton && emailResult) {
    emailButton.addEventListener("click", async function () {
      var form = document.getElementById("contentForm");
      if (!form) return;
      var name = (document.getElementById("campaign_name") || {}).value || "";
      var product = (document.getElementById("product_name") || {}).value || "";
      var original = (document.getElementById("original_price") || {}).value || "";
      var discounted = (document.getElementById("discounted_price") || {}).value || "";
      var segments = [];
      form.querySelectorAll('input[name="segments"]:checked').forEach(function (c) { segments.push(c.value); });
      var exclude = document.getElementById("exclude_unengaged");
      var payload = {
        campaign_name: name.trim(),
        product_name: product.trim(),
        original_price: original === "" ? null : Number(original),
        discounted_price: discounted === "" ? null : Number(discounted),
        audience_segments: segments,
        minimum_age: 21,
        exclude_unengaged: !!(exclude && exclude.checked)
      };
      setLoading(emailButton, emailResult, "Generating your email campaign draft with AI… this can take up to a minute.");
      try {
        var data = await postJson("/email/generate", payload);
        renderEmail(emailResult, data);
      } catch (err) {
        errorPanel(emailResult, err);
      } finally {
        clearLoading(emailButton);
      }
    });
  }

  var productButton = document.getElementById("productAiButton");
  var productResult = document.getElementById("productAiResult");
  if (productButton && productResult) {
    productButton.addEventListener("click", async function () {
      var select = document.getElementById("product_flavor");
      var verified = document.getElementById("source_verified");
      if (!select) return;
      var option = select.options[select.selectedIndex];
      var payload = {
        product_name: select.value,
        flavor: select.value,
        parent_sku: option ? (option.getAttribute("data-sku") || "") : "",
        source_verified: !!(verified && verified.checked)
      };
      setLoading(productButton, productResult, "Generating product content with AI… this can take up to a minute.");
      try {
        var data = await postJson("/products/generate", payload);
        renderProduct(productResult, data);
      } catch (err) {
        errorPanel(productResult, err);
      } finally {
        clearLoading(productButton);
      }
    });
  }
})();
