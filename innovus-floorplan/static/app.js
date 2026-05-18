const state = {
  scripts: null,
  activeTab: "basic",
  xgbPrediction: null,
  predictionSource: "ai_full",
  recommendations: null,
};

const fields = {
  designName: document.getElementById("designName"),
  siteName: document.getElementById("siteName"),
  dieWidth: document.getElementById("dieWidth"),
  dieHeight: document.getElementById("dieHeight"),
  coreWidth: document.getElementById("coreWidth"),
  coreHeight: document.getElementById("coreHeight"),
  coreMargin: document.getElementById("coreMargin"),
  utilization: document.getElementById("utilization"),
  aspectRatio: document.getElementById("aspectRatio"),
  vddNet: document.getElementById("vddNet"),
  vssNet: document.getElementById("vssNet"),
  ringWidth: document.getElementById("ringWidth"),
  ringSpacing: document.getElementById("ringSpacing"),
  fillerCell: document.getElementById("fillerCell"),
  wellTapCell: document.getElementById("wellTapCell"),
  ioFillerCell: document.getElementById("ioFillerCell"),
  wellTapGap: document.getElementById("wellTapGap"),
};

async function parseApiResponse(res) {
  const text = await res.text();
  try {
    return { data: JSON.parse(text), ok: res.ok, status: res.status };
  } catch {
    throw new Error(
      text.slice(0, 200) || `Server error (${res.status})`
    );
  }
}

async function loadProviders() {
  const select = document.getElementById("provider");
  const { data, ok } = await parseApiResponse(await fetch("/api/providers"));
  if (!ok) throw new Error(data.detail || "Failed to load providers");
  select.innerHTML = "";
  for (const p of data.providers) {
    const opt = document.createElement("option");
    opt.value = p.name;
    opt.textContent = p.active
      ? `${p.name} (default)`
      : `${p.name}${p.model ? ` — ${p.model}` : ""}`;
    if (p.active) opt.selected = true;
    select.appendChild(opt);
  }
}

function fillForm(rec) {
  fields.designName.value = rec.design_name || "design";
  fields.dieWidth.value = rec.die_width_um;
  fields.dieHeight.value = rec.die_height_um;
  fields.coreWidth.value = rec.core_width_um;
  fields.coreHeight.value = rec.core_height_um;
  fields.coreMargin.value = rec.core_margin_um;
  fields.utilization.value = rec.utilization_pct;
  fields.aspectRatio.value = rec.aspect_ratio;
  fields.siteName.value = rec.site_name;
  fields.vddNet.value = rec.power_nets.vdd;
  fields.vssNet.value = rec.power_nets.vss;
  fields.ringWidth.value = rec.ring_width_um;
  fields.ringSpacing.value = rec.ring_spacing_um;
  fields.fillerCell.value = rec.filler_cell;
  fields.wellTapCell.value = rec.well_tap_cell;
  fields.ioFillerCell.value = rec.io_filler_cell;
  fields.wellTapGap.value = rec.well_tap_gap_um;
}

function collectParams() {
  const params = {
    tech_node: document.getElementById("techNode").value,
    design_name: fields.designName.value || "design",
    die_width_um: Number(fields.dieWidth.value),
    die_height_um: Number(fields.dieHeight.value),
    core_width_um: Number(fields.coreWidth.value),
    core_height_um: Number(fields.coreHeight.value),
    core_margin_um: Number(fields.coreMargin.value),
    utilization_pct: Number(fields.utilization.value),
    aspect_ratio: Number(fields.aspectRatio.value),
    site_name: fields.siteName.value,
    power_nets: { vdd: fields.vddNet.value, vss: fields.vssNet.value },
    ring_width_um: Number(fields.ringWidth.value),
    ring_spacing_um: Number(fields.ringSpacing.value),
    filler_cell: fields.fillerCell.value,
    well_tap_cell: fields.wellTapCell.value,
    io_filler_cell: fields.ioFillerCell.value,
    well_tap_gap_um: Number(fields.wellTapGap.value),
  };
  const rec = state.recommendations;
  if (rec) {
    params.core_area_um2 = rec.core_area_um2;
    params.logic_area_um2 = rec.logic_area_um2;
    params.margin_l_um = rec.margin_l_um ?? 10;
    params.margin_b_um = rec.margin_b_um ?? 10;
    params.margin_r_um = rec.margin_r_um ?? 10;
    params.margin_t_um = rec.margin_t_um ?? 10;
  } else {
    const m = Number(fields.coreMargin.value) || 10;
    params.core_area_um2 =
      Number(fields.coreWidth.value) * Number(fields.coreHeight.value);
    params.logic_area_um2 = 0;
    params.margin_l_um = params.margin_b_um = params.margin_r_um = params.margin_t_um = m;
  }
  if (state.xgbPrediction?.effort) {
    params.placement_effort = state.xgbPrediction.effort;
  }
  return params;
}

function renderPredictionSource(data) {
  const el = document.getElementById("predictionSource");
  el.classList.remove("hidden");
  const src = data.prediction_source || "ai_full";
  const matched = data.matched_training_design;
  const trained = (data.trained_designs || []).join(", ");
  let html = `<strong>Prediction path:</strong> ${src}`;
  if (matched) {
    html += `<br/>Matched AI_TCL design: <strong>${matched}</strong>`;
  }
  if (data.xgb_prediction) {
    const x = data.xgb_prediction;
    html += `<br/>XGBoost: util=${x.target_util} aspect=${x.aspect_ratio} effort=${x.effort} `;
    html += `(predicted objective=${Number(x.predicted_objective_score).toFixed(4)})`;
  }
  if (trained) {
    html += `<br/><span style="color:var(--muted)">Trained circuits: ${trained}</span>`;
  }
  el.innerHTML = html;

  const placementTab = document.querySelector('.tab[data-tab="placement"]');
  if (placementTab) {
    placementTab.style.display = data.xgb_prediction ? "inline-block" : "none";
  }
}

function renderSummary(profile, ai, metrics) {
  const v = profile.verilog;
  const s = profile.sdc;
  const el = document.getElementById("analysisSummary");
  el.classList.remove("hidden");
  el.innerHTML = `
    <strong>${v.top_module || "unknown"}</strong> @ ${profile.tech_node}<br/>
    Ports: ${v.total_ports} | Instances: ${v.instance_count.toLocaleString()} |
    Est. gates: ${v.estimated_gate_count.toLocaleString()}<br/>
    Clock: ${s.max_clock_mhz ? s.max_clock_mhz.toFixed(0) + " MHz" : "N/A"} |
    Provider: ${ai.provider} | Confidence: ${ai.confidence}<br/>
    Die area: ${metrics.die_area_um2.toLocaleString()} µm² |
    Core area: ${metrics.core_area_um2.toLocaleString()} µm²
  `;

  const warnEl = document.getElementById("warnings");
  if (ai.warnings?.length) {
    warnEl.classList.remove("hidden");
    warnEl.innerHTML = "<strong>Warnings</strong><ul>" +
      ai.warnings.map((w) => `<li>${w}</li>`).join("") + "</ul>";
  } else {
    warnEl.classList.add("hidden");
  }

  const r = ai.reasoning;
  const reasoningEl = document.getElementById("reasoning");
  reasoningEl.classList.remove("hidden");
  reasoningEl.innerHTML = `
    <strong>AI reasoning</strong><br/>
    <strong>Die:</strong> ${r.die_size}<br/>
    <strong>Util:</strong> ${r.utilization}<br/>
    <strong>Aspect:</strong> ${r.aspect_ratio}<br/>
    <strong>Power:</strong> ${r.power}<br/>
    <strong>Margins:</strong> ${r.margins}
  `;

  const metricsEl = document.getElementById("metrics");
  metricsEl.classList.remove("hidden");
  const utilClass = metrics.utilization_risk ? "risk" : "ok";
  metricsEl.innerHTML = `
    Core area (TCL floorPlan): <strong>${metrics.core_area_um2?.toLocaleString() ?? "—"} µm²</strong>
    (${metrics.core_width_um ?? "—"} × ${metrics.core_height_um ?? "—"} µm)<br/>
    Logic/cell est.: ${metrics.logic_area_um2?.toLocaleString() ?? "—"} µm² |
    Target util: <span class="${utilClass}">${metrics.utilization_pct}%</span>
    | Est. fill: ${metrics.estimated_fill_pct ?? "—"}%
    ${metrics.utilization_risk ? " <span class='risk'>— congestion risk</span>" : ""}
  `;
}

function showTcl() {
  const out = document.getElementById("tclOutput");
  if (!state.scripts) {
    out.textContent = "No scripts generated yet.";
    return;
  }
  let content = state.scripts[state.activeTab];
  if (!content && state.activeTab === "placement") {
    content = "# No XGBoost placement script — analyze a trained circuit first.";
  }
  out.textContent = content || "";
  document.getElementById("downloadBtn").classList.remove("hidden");
}

document.getElementById("analyzeBtn").addEventListener("click", async () => {
  const verilogInput = document.getElementById("verilogFile");
  if (!verilogInput.files.length) {
    alert("Please select a Verilog file.");
    return;
  }

  const form = new FormData();
  form.append("tech_node", document.getElementById("techNode").value);
  form.append("provider", document.getElementById("provider").value);
  form.append("verilog", verilogInput.files[0]);
  const sdcInput = document.getElementById("sdcFile");
  if (sdcInput.files.length) form.append("sdc", sdcInput.files[0]);

  const btn = document.getElementById("analyzeBtn");
  btn.disabled = true;
  btn.textContent = "Analyzing…";

  try {
    const { data, ok } = await parseApiResponse(
      await fetch("/api/analyze", { method: "POST", body: form })
    );
    if (!ok) {
      const msg = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
      throw new Error(msg || "Analysis failed");
    }

    state.xgbPrediction = data.xgb_prediction || null;
    state.predictionSource = data.prediction_source || "ai_full";

    state.recommendations = data.ai_response.recommendations;
    fillForm(data.ai_response.recommendations);
    renderSummary(data.design_profile, data.ai_response, data.metrics);
    renderPredictionSource(data);
  } catch (err) {
    alert(err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "Analyze design";
  }
});

document.getElementById("generateBtn").addEventListener("click", async () => {
  const btn = document.getElementById("generateBtn");
  btn.disabled = true;
  btn.textContent = "Generating…";

  try {
    const { data, ok } = await parseApiResponse(
      await fetch("/api/generate-tcl-from-form", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          params: collectParams(),
          xgb_prediction: state.xgbPrediction,
        }),
      })
    );
    if (!ok) {
      const msg = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
      throw new Error(msg || "TCL generation failed");
    }

    state.scripts = data;
    if (state.xgbPrediction && data.placement) {
      state.activeTab = "placement";
      document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
      document.querySelector('.tab[data-tab="placement"]')?.classList.add("active");
    }
    showTcl();
  } catch (err) {
    alert(err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "Generate TCL scripts";
  }
});

document.querySelectorAll(".tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
    tab.classList.add("active");
    state.activeTab = tab.dataset.tab;
    showTcl();
  });
});

document.getElementById("downloadBtn").addEventListener("click", () => {
  if (!state.scripts) return;
  const name = `${fields.designName.value || "design"}_${state.activeTab}.tcl`;
  const blob = new Blob([state.scripts[state.activeTab] || ""], { type: "text/plain" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  URL.revokeObjectURL(url);
});

loadProviders().catch((err) => console.error("Providers:", err.message));
