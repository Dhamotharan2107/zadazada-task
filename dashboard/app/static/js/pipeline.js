// Connected pipeline page: draft -> automated checks -> human gates -> Klaviyo draft.
// Vanilla JS, no build step. All rendering uses textContent only.
(function () {
  "use strict";

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function stageNode(id) {
    return document.getElementById("stage-" + id);
  }

  function setChip(stage, label, kind) {
    var node = stageNode(stage);
    if (!node) return;
    var chip = node.querySelector("[data-chip]");
    if (!chip) return;
    chip.textContent = label;
    chip.className = "pl-chip " + (kind || "pending");
    node.classList.toggle("locked", kind === "locked");
  }

  function setList(stage, selector, items) {
    var node = stageNode(stage);
    if (!node) return;
    var holder = node.querySelector(selector);
    if (!holder) return;
    holder.innerHTML = "";
    (items || []).forEach(function (item) {
      holder.appendChild(el("li", "", item));
    });
    holder.hidden = !(items || []).length;
  }

  function chipForStatus(status) {
    if (status === "DONE") return ["Done", "done"];
    if (status === "READY") return ["Ready", "ready"];
    if (status === "BLOCKED") return ["Blocked", "locked"];
    return ["Pending", "pending"];
  }

  function renderDraft(draft) {
    var node = stageNode("generate");
    if (!node) return;
    var holder = node.querySelector("[data-draft]");
    if (!holder) return;
    holder.innerHTML = "";
    if (!draft) {
      holder.hidden = true;
      return;
    }
    var line = function (label, value) {
      var p = el("p", "");
      p.appendChild(el("b", "", label + ": "));
      p.appendChild(el("span", "", value === undefined || value === null ? "" : value));
      holder.appendChild(p);
    };
    line("Draft id", draft.draft_id);
    line("Product", draft.product);
    line("Prices", "$" + Number(draft.original_price).toFixed(2) + " → $" + Number(draft.sale_price).toFixed(2));
    (draft.subjects || []).forEach(function (subject, index) {
      line("Subject " + String.fromCharCode(65 + index), subject);
    });
    if (draft.model) line("Model", draft.model);
    if (draft.download && draft.download.url) {
      var a = el("a", "", "Download the draft JSON");
      a.href = draft.download.url;
      a.setAttribute("download", draft.download.filename || "draft.json");
      holder.appendChild(a);
    }
    holder.hidden = false;
  }

  function renderGates(gates) {
    var holder = document.querySelector("[data-gates]");
    if (!holder) return;
    holder.innerHTML = "";
    (gates || []).forEach(function (gate) {
      var cls = gate.status === "APPROVED" ? "approved" : (gate.status === "REJECTED" ? "rejected" : "pending");
      holder.appendChild(el("span", "pl-gate " + cls, gate.id + " " + gate.name + " — " + gate.status));
    });
  }

  function renderLogs(logs) {
    var holder = document.querySelector("[data-logs]");
    if (!holder) return;
    var list = holder.querySelector("ul");
    if (!list) return;
    list.innerHTML = "";
    (logs || []).forEach(function (entry) {
      var campaign = entry.campaign || {};
      var campaignText;
      if (campaign.campaign_id) {
        campaignText = "campaign " + campaign.campaign_id + " created" +
          (campaign.template_assigned === false ? ", template assignment pending" : ", template assigned");
      } else {
        campaignText = entry.segment_id
          ? "campaign not created"
          : "campaign skipped — no segment chosen";
      }
      var images = entry.images || {};
      var imageText = (images.hero_url && images.logo_url)
        ? "hero + logo hosted in Klaviyo"
        : (images.hero_url || images.logo_url ? "partial images hosted" : "no images hosted");
      var text = (entry.pushed_at || "") + " · draft " + (entry.draft_id || "") +
        " · template " + ((entry.template || {}).template_id || "created") +
        " · " + campaignText +
        (entry.segment_id ? " · segment " + entry.segment_id : "") +
        " · " + imageText +
        " · auto-send off";
      list.appendChild(el("li", "", text));
    });
    holder.hidden = !(logs || []).length;
  }

  function setResult(stageId, ok, title, lines) {
    var node = stageNode(stageId);
    if (!node) return;
    var holder = node.querySelector("[data-result]");
    if (!holder) return;
    holder.innerHTML = "";
    holder.className = "pl-result " + (ok ? "ok" : "bad");
    holder.appendChild(el("b", "", title));
    (lines || []).forEach(function (line) {
      holder.appendChild(el("p", "", line));
    });
    holder.hidden = false;
  }

  function renderState(state) {
    (state.stages || []).forEach(function (stage) {
      var parts = chipForStatus(stage.status);
      setChip(stage.id, stage.status === "LOCKED" ? "Locked" : parts[0], stage.status === "LOCKED" ? "locked" : parts[1]);
      setList(stage.id, "[data-blockers]", stage.blockers);
      setList(stage.id, "[data-warnings]", stage.warnings);
    });
    renderDraft(state.draft);
    renderGates((state.approvals || {}).gates);
    renderLogs(state.push_log);

    // Determine the current active pipeline stage and expose it for the steps-strip.
    var stageOrder = ["generate", "qa", "approve", "klaviyo"];
    var activeStage = "generate";
    var stages = state.stages || [];
    for (var si = stages.length - 1; si >= 0; si--) {
      var s = stages[si];
      if (s.status === "DONE" || s.status === "READY") { activeStage = s.id; break; }
    }
    // If Klaviyo is DONE, stay on stage 4; if approve is READY, move to stage 3; etc.
    var stageToStep = { generate: 1, qa: 2, approve: 3, klaviyo: 4 };
    var activeStep = stageToStep[activeStage] || 1;
    for (var pi = 1; pi <= 4; pi++) {
      var tile = document.getElementById("step-pipeline-" + pi);
      if (tile) tile.classList.toggle("step-active", pi === activeStep);
    }
    window.__pipelineStage = activeStage;
    document.dispatchEvent(new CustomEvent("pipelineStageChange", { detail: { stage: activeStage } }));

    var klaviyoStage = (state.stages || []).filter(function (s) { return s.id === "klaviyo"; })[0] || {};
    var form = document.querySelector("[data-form]");
    var pushButton = document.getElementById("klaviyoPush");
    var unlocked = klaviyoStage.status === "READY";
    if (form) form.hidden = !unlocked;
    if (pushButton) pushButton.disabled = !unlocked;
    if (unlocked) loadSegments();

    var approvalsLink = document.getElementById("approvalsLink");
    if (approvalsLink && state.draft_id) {
      approvalsLink.href = "/approvals?draft_id=" + encodeURIComponent(state.draft_id);
    }
  }

  function refreshState() {
    return fetch("/api/pipeline", { headers: { "Accept": "application/json" } })
      .then(function (response) { return response.json(); })
      .then(function (state) {
        renderState(state);
        return state;
      });
  }

  function busy(button, busyOn, message) {
    if (!button) return;
    button.disabled = busyOn;
    button.classList.toggle("is-loading", !!busyOn);
    button.setAttribute("aria-busy", busyOn ? "true" : "false");
    if (busyOn && message && stageNode("generate")) {
      setResult("generate", true, message, []);
    }
  }

  async function postJson(url, payload) {
    var response;
    try {
      response = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json", "Accept": "application/json" },
        body: JSON.stringify(payload || {})
      });
    } catch (networkErr) {
      throw { code: "network_error", message: "Could not reach the dashboard server. Check that it is running and try again." };
    }
    var body = null;
    try { body = await response.json(); } catch (parseErr) { body = null; }
    if (!response.ok || (body && body.passed === false)) {
      throw (body && body.error) || { code: "http_" + response.status, message: "The request failed (HTTP " + response.status + ")." };
    }
    return body;
  }

  var runButton = document.getElementById("runAutoSteps");
  if (runButton) {
    runButton.addEventListener("click", async function () {
      busy(runButton, true, "Generating the draft and running every automatic check… this can take up to a minute.");
      try {
        var data = await postJson("/pipeline/email/run", {});
        setResult("generate", true, "Draft generated and checks completed.", [
          "Product: " + ((data.campaign || {}).product || ""),
          "Subjects: " + ((data.campaign || {}).subjects || []).join(" | "),
          "Next step: record approvals G1-G6, then create the Klaviyo draft."
        ]);
        renderState(data.state || {});
      } catch (err) {
        setResult("generate", false, "Generation failed", [(err && err.message) || "The AI request could not be completed.",
          "Nothing was sent or published. No fallback copy was used."]);
        refreshState();
      } finally {
        busy(runButton, false);
      }
    });
  }

  var refreshButton = document.getElementById("refreshPipeline");
  if (refreshButton) {
    refreshButton.addEventListener("click", function () { refreshState(); });
  }

  var pushButton = document.getElementById("klaviyoPush");
  if (pushButton) {
    pushButton.addEventListener("click", async function () {
      var address = (document.getElementById("physical_address") || {}).value || "";
      var segment = (document.getElementById("segment_id") || {}).value || "";
      busy(pushButton, true);
      try {
        var data = await postJson("/pipeline/klaviyo/push", {
          physical_address: address.trim(),
          segment_id: segment.trim()
        });
        var k = data.klaviyo || {};
        var lines = [
          "Template created in Klaviyo" + (((k.template || {}) || {}).template_id ? " (id " + k.template.template_id + ")" : "") + ".",
          (k.campaign && k.campaign.campaign_id)
            ? "Draft campaign created (id " + k.campaign.campaign_id + ")" +
              (k.campaign.message_id ? " with email message " + k.campaign.message_id : "") +
              (k.campaign.template_assigned === false ? "; assign the template in Klaviyo before scheduling." : "; template assigned to the message.") + "."
            : "Campaign not created — supply a Klaviyo segment id to also create the draft campaign."
        ];
        (k.warnings || []).forEach(function (warning) { lines.push(warning); });
        var imgs = k.images || {};
        if (imgs.hero_url) lines.push("Product image hosted in Klaviyo: " + imgs.hero_url);
        if (imgs.logo_url) lines.push("Logo hosted in Klaviyo: " + imgs.logo_url);
        lines.push("Nothing was scheduled or sent. A person schedules the campaign inside Klaviyo.");
        setResult("klaviyo", true, "Klaviyo draft content created.", lines);
        renderState(data.state || {});
      } catch (err) {
        var detailLines = [(err && err.message) || "The request failed."];
        if (err && err.details) detailLines.push("Klaviyo response: " + String(err.details));
        setResult("klaviyo", false, "Klaviyo draft not created", detailLines);
        refreshState();
      } finally {
        busy(pushButton, false);
      }
    });
  }

  var segmentsLoaded = false;
  function loadSegments(force) {
    var holder = document.getElementById("segmentOptions");
    var hint = document.getElementById("segmentHint");
    if (!holder) return;
    if (segmentsLoaded && !force) return;
    fetch("/api/klaviyo/segments", { headers: { "Accept": "application/json" } })
      .then(function (response) { return response.json(); })
      .then(function (data) {
        segmentsLoaded = true;
        var segments = data.segments || [];
        holder.innerHTML = "";
        segments.forEach(function (segment) {
          var option = document.createElement("option");
          option.value = segment.id;
          option.label = segment.name + (segment.is_active === false ? " (inactive)" : "");
          holder.appendChild(option);
        });
        if (hint) {
          hint.textContent = segments.length
            ? segments.length + " segment(s) loaded from your Klaviyo account. Pick the approved audience."
            : ((data.error || {}).message || "No segments came back from Klaviyo. Paste a segment id by hand.");
        }
      })
      .catch(function () {
        if (hint) hint.textContent = "Could not load segments. Paste a segment id by hand.";
      });
  }

  refreshState();
  loadSegments();
})();
