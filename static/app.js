// Procurement Intelligence - frontend (no build step)

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const nf = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });
const nf2 = new Intl.NumberFormat("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const rs = (x) => (x == null ? "–" : (x < 0 ? "−₹" : "₹") + nf.format(Math.abs(Math.round(x))));
const lakh = (x) => {
  if (x == null) return "–";
  const a = Math.abs(x), s = x < 0 ? "−" : "";
  if (a >= 1e7) return `${s}₹${(a / 1e7).toFixed(2)} Cr`;
  if (a >= 1e5) return `${s}₹${(a / 1e5).toFixed(2)} L`;
  return `${s}₹${nf.format(Math.round(a))}`;
};
const VC = ["var(--v-a)", "var(--v-b)", "var(--v-c)", "var(--v-d)", "var(--v-e)"];
const vcolor = (k) => VC[(k.charCodeAt(0) - 65) % VC.length];
const icon = {
  check: '<svg viewBox="0 0 24 24"><path d="M5 12.5 10 17 19 7"/></svg>',
  play: '<svg viewBox="0 0 24 24"><path d="M7 5v14l11-7z"/></svg>',
  history: '<svg viewBox="0 0 24 24"><path d="M3 12a9 9 0 1 0 3-6.7L3 8M3 3v5h5M12 7v5l3 2"/></svg>',
  table: '<svg viewBox="0 0 24 24"><path d="M4 5h16v14H4zM4 10h16M4 15h16M10 5v14"/></svg>',
  doc: '<svg viewBox="0 0 24 24"><path d="M6 3h8l4 4v14H6zM14 3v4h4"/></svg>',
  save: '<svg viewBox="0 0 24 24"><path d="M5 4h11l3 3v13H5zM8 4v5h7V4M8 20v-6h8v6"/></svg>',
  arrow: '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2"><path d="M5 12h14M13 6l6 6-6 6"/></svg>',
  chev: '<svg class="chev" viewBox="0 0 24 24"><path d="m6 9 6 6 6-6"/></svg>',
  info: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.5"/></svg>',
  file: '<svg viewBox="0 0 24 24"><path d="M6 3h8l4 4v14H6zM14 3v4h4"/></svg>',
  award: '<svg viewBox="0 0 24 24"><circle cx="12" cy="9" r="6"/><path d="m8.5 14-1.5 7 5-3 5 3-1.5-7"/></svg>',
  copy: '<svg viewBox="0 0 24 24"><path d="M9 9h11v11H9zM5 15H4V4h11v1"/></svg>',
  alert: '<svg viewBox="0 0 24 24"><path d="M12 3 2 20h20zM12 10v4M12 17v.5"/></svg>',
};

// ------------------------------------------------------------------ state + api
const state = {
  config: null,
  key: localStorage.getItem("anthropicKey") || "",
  quotes: { mode: "samples", files: { boq: [], spec: [], quotes: [] }, settings: null, job: null, view: null, runId: null, tab: "compare", sev: new Set(["high", "medium", "low"]), vend: null },
  invoices: { mode: "samples", files: { po: [], grn: [], invoices: [] }, settings: null, job: null, view: null, runId: null },
};

async function api(path, opts = {}) {
  const headers = { ...(opts.headers || {}) };
  if (state.key) headers["X-Api-Key"] = state.key;
  const res = await fetch(path, { ...opts, headers });
  if (!res.ok) {
    let msg = res.statusText;
    try { msg = (await res.json()).detail || msg; } catch {}
    throw new Error(msg);
  }
  return res.json();
}

function toast(msg) {
  const t = $("#toast");
  t.textContent = msg;
  t.classList.add("on");
  clearTimeout(toast._t);
  toast._t = setTimeout(() => t.classList.remove("on"), 2200);
}

const hasKey = () => state.key || state.config?.server_key;

function updateKeyBadge() {
  $("#keyDot").classList.toggle("ok", !!hasKey());
  $("#keyLabel").textContent = hasKey() ? (state.key ? "Using your API key" : "Server API key ready") : "Add Claude API key";
}

function setupKeyDialog() {
  const dlg = $("#keyDialog");
  $("#keyBtn").onclick = () => {
    $("#keyInput").value = state.key;
    $("#keyServerNote").textContent = state.config?.server_key
      ? "This server already has a key configured, so live runs work without one. Adding your own key uses it instead."
      : "No key is configured on this server. Add one to run live evaluations on the samples or your own documents.";
    dlg.showModal();
  };
  dlg.addEventListener("close", () => {
    if (dlg.returnValue === "save") state.key = $("#keyInput").value.trim();
    if (dlg.returnValue === "clear") state.key = "";
    if (dlg.returnValue) {
      state.key ? localStorage.setItem("anthropicKey", state.key) : localStorage.removeItem("anthropicKey");
      updateKeyBadge();
      route();
    }
  });
}

// ------------------------------------------------------------------ router
const routes = { "": renderHome, quotes: renderQuotes, invoices: renderInvoices, architecture: renderArch };
// Deep links: #/quotes/saved/<tab> and #/invoices/saved open the recorded run directly (used for demos and docs).
let deep = [];
function route() {
  const parts = location.hash.replace(/^#\/?/, "").split("/");
  const r = parts[0];
  deep = parts.slice(1);
  $$(".nav a").forEach((a) => a.classList.toggle("active", a.dataset.route === (r || "home")));
  (routes[r] || renderHome)();
  window.scrollTo({ top: 0 });
}

// ------------------------------------------------------------------ shared blocks
function fileRow(name, href, size) {
  return `<div class="file">${icon.file}${href ? `<a href="${href}" target="_blank" rel="noopener">${esc(name)}</a>` : esc(name)}${size ? `<span class="sz">${size}</span>` : ""}</div>`;
}
const kb = (n) => (n > 1048576 ? (n / 1048576).toFixed(1) + " MB" : Math.max(1, Math.round(n / 1024)) + " KB");

function dropzone(task, slot, title, hint, accept, multiple) {
  const files = state[task].files[slot];
  return `<label class="drop" data-task="${task}" data-slot="${slot}">
      <input type="file" accept="${accept}" ${multiple ? "multiple" : ""}>
      <span class="dt">${title}</span><span class="dh">${hint}</span>
      <div class="files">${files.map((f) => fileRow(f.name, null, kb(f.size))).join("")}</div>
    </label>`;
}

function bindDropzones(root, onChange) {
  $$(".drop", root).forEach((d) => {
    const input = $("input", d);
    const set = (list) => {
      const { task, slot } = d.dataset;
      state[task].files[slot] = input.multiple ? [...list] : [...list].slice(0, 1);
      onChange();
    };
    input.onchange = () => set(input.files);
    d.ondragover = (e) => { e.preventDefault(); d.classList.add("drag"); };
    d.ondragleave = () => d.classList.remove("drag");
    d.ondrop = (e) => { e.preventDefault(); d.classList.remove("drag"); set(e.dataTransfer.files); };
  });
}

function sampleList(paths) {
  return `<div class="sample-list">${paths.map((p) => fileRow(p.split("/").pop(), `/samples/${p}`)).join("")}</div>`;
}

function rulesPanel(task, defs) {
  const s = state[task].settings;
  return `<details class="card panel section">
    <summary class="card-head" style="border-bottom:0"><h2 class="sec">Evaluation rules <span class="count">${defs.length}</span></h2>
      <span class="row muted tiny">Changing a rule recomputes instantly, with no new AI calls ${icon.chev}</span></summary>
    <div class="rules" style="border-top:1px solid var(--line-2)">
      ${defs.map(([k, label, step]) => `<label class="field"><span>${label}</span><input type="number" step="${step}" data-rule="${k}" value="${s[k]}"></label>`).join("")}
    </div></details>`;
}

function bindRules(root, task, refresh) {
  let t;
  $$("[data-rule]", root).forEach((inp) => {
    inp.oninput = () => {
      const v = parseFloat(inp.value);
      if (!isNaN(v)) state[task].settings[inp.dataset.rule] = v;
      clearTimeout(t);
      t = setTimeout(refresh, 300);
    };
  });
}

function progressBlock(job, title) {
  if (!job) return "";
  if (job.status === "error") return `<div class="err fade-in">${icon.alert.replace("<svg", '<svg width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8"')}<div><b>Run failed.</b> ${esc(job.error)}</div></div>`;
  if (job.status === "done") return "";
  const steps = job.steps || [];
  return `<div class="card progress fade-in">
      <div><h2 class="sec">${title}</h2><div class="muted tiny">Claude is reading the documents. A run usually takes 1–3 minutes.</div></div>
      <div class="mono muted">${(job.elapsed || 0).toFixed(0)}s</div>
      <div class="bar"><i></i></div>
      <ul class="steps">${steps.map((s, i) => `<li class="${i === steps.length - 1 ? "live" : ""}"><span class="ic">${i === steps.length - 1 ? "" : icon.check}</span>${esc(s.msg)}<span class="t">${s.t}s</span></li>`).join("") || '<li class="live"><span class="ic"></span>Starting…</li>'}</ul>
    </div>`;
}

async function pollJob(task, jobId, onDone) {
  const tick = async () => {
    if (state[task].job?.id !== jobId) return;
    try {
      const j = await api(`/api/jobs/${jobId}`);
      state[task].job = j;
      const box = $(`#${task}-progress`);
      if (box) box.innerHTML = progressBlock(j, task === "quotes" ? "Evaluating bids" : "Matching invoices");
      if (j.status === "done") return onDone(j.run_id);
      if (j.status === "error") return;
    } catch (e) {
      state[task].job = { status: "error", error: e.message };
      const box = $(`#${task}-progress`);
      if (box) box.innerHTML = progressBlock(state[task].job);
      return;
    }
    setTimeout(tick, 1200);
  };
  tick();
}

// ------------------------------------------------------------------ home
function renderHome() {
  $("#app").innerHTML = `
  <section class="hero fade-in"><div class="hero-grid"></div>
    <div class="eyebrow">Unicel Greens · AI Officer assignment</div>
    <h1>From a stack of PDFs to a <em>defensible decision</em>, in minutes.</h1>
    <p>Two working tools for a manufacturing company's money flows. One evaluates vendor bids for a project; the other checks vendor invoices before they are paid. Claude reads the documents and makes the judgement calls. Every rupee is computed by tested code.</p>
    <div class="hero-stats">
      <div><b>2</b><span>working applications</span></div>
      <div><b>9</b><span>Claude steps, schema-validated</span></div>
      <div><b>17</b><span>automated tests on the money logic</span></div>
      <div><b>0</b><span>totals made up by the model</span></div>
    </div>
  </section>

  <div class="grid-2 section">
    <a class="card task-card fade-in" href="#/quotes">
      <div class="tnum">01</div>
      <h3>Bid evaluation</h3>
      <p>Manufacturing project intelligence: compare vendor quotations against the BOQ and technical specification.</p>
      <ul><li>Extracts lines, rates and commercial terms from any quote layout</li><li>Checks every item against the spec and grades each deviation</li><li>Catches arithmetic, total, quantity, GST and missing-item errors</li><li>Normalises bids to a like-for-like landed cost</li><li>Finds split-award and negotiation savings; writes the award memo</li></ul>
      <span class="go">Open bid evaluation ${icon.arrow}</span>
    </a>
    <a class="card task-card fade-in" href="#/invoices">
      <div class="tnum">02</div>
      <h3>Invoice 3-way match</h3>
      <p><b>Finance / Procurement.</b> Invoices get paid on the vendor's figures because checking them against the PO and what stores accepted is slow.</p>
      <ul><li>Reads the PO, GRN register and invoices in any format</li><li>Catches over-billed rates, billing past accepted quantity, over-PO billing</li><li>Detects renumbered duplicate invoices</li><li>Decides approve / hold / reject and computes the payable amount</li><li>Drafts the email to the vendor for every exception</li></ul>
      <span class="go">Open invoice matching ${icon.arrow}</span>
    </a>
  </div>

  <div class="card principle section fade-in">
    <div><div class="eyebrow">Claude does</div><h4>The reading and the judgement</h4><p>Turning messy PDFs and spreadsheets into validated structures, and deciding whether "20 kA for 3 s" meets a "25 kA for 3 s" spec, with the evidence quoted.</p></div>
    <div><div class="eyebrow" style="color:var(--amber)">Code does</div><h4>Every number</h4><p>Arithmetic checks, normalisation, eligibility, savings and payable amounts are plain, unit-tested Python. The figures can be audited, and the model never produces a total.</p></div>
  </div>
  <p class="muted tiny section">The sample documents are fictitious: invented vendors, makes and prices with deliberately planted errors. Open a saved run on either task to see results without an API key.</p>`;
}

// ------------------------------------------------------------------ task 1
const Q_RULES = [
  ["expected_gst_pct", "Applicable GST %", 1], ["freight_loading_pct", "Freight loading if extra (%)", 0.5],
  ["cost_of_capital_pct", "Cost of capital (% p.a.)", 1], ["max_advance_pct", "Max advance allowed (%)", 5],
  ["required_delivery_weeks", "Required delivery (weeks)", 1], ["min_warranty_months", "Minimum warranty (months)", 1],
];

function renderQuotes() {
  const st = state.quotes, cfg = state.config;
  st.settings ||= { ...cfg.defaults.quotes };
  const ss = cfg.samples.quotes;
  const ready = st.mode === "samples" || (st.files.boq.length && st.files.spec.length && st.files.quotes.length >= 2);
  $("#app").innerHTML = `
  <div class="header-block fade-in">
    <div class="eyebrow">Task 1 · Projects &amp; procurement</div>
    <h1 class="page">Bid <em>evaluation</em></h1>
    <p class="lede">Techno-commercial evaluation of vendor quotations against the BOQ and technical specification, ending in an award recommendation you can defend.</p>
  </div>
  <div class="card fade-in">
    <div class="card-head"><h2 class="sec">Documents</h2>
      <div class="seg"><button data-mode="samples" class="${st.mode === "samples" ? "on" : ""}">Sample package</button><button data-mode="upload" class="${st.mode === "upload" ? "on" : ""}">Upload your own</button></div></div>
    <div class="card-pad">
      ${st.mode === "samples" ? `
        <div class="sample-note">${icon.info}<div><b>11 kV / LT electrical package for a new production line.</b> 10 BOQ items, a technical spec and 3 quotations from fictitious vendors. The cheapest-looking bid hides a few problems.</div></div>
        ${sampleList([ss.boq, ...ss.spec, ...ss.quotes])}` : `
        <div class="docs-grid">
          ${dropzone("quotes", "boq", "Bill of quantities", "XLSX, PDF or CSV", ".xlsx,.pdf,.csv", false)}
          ${dropzone("quotes", "spec", "Technical specification", "PDF, XLSX or TXT · one or more", ".pdf,.xlsx,.txt", true)}
          ${dropzone("quotes", "quotes", "Vendor quotations", "One file per vendor · at least two", ".pdf,.xlsx", true)}
        </div>`}
    </div>
  </div>
  ${rulesPanel("quotes", Q_RULES)}
  <div class="row section">
    <button class="btn primary" id="q-run" ${ready && hasKey() ? "" : "disabled"}>${icon.play}Run evaluation</button>
    ${cfg.saved.quotes && st.mode === "samples" ? `<button class="btn" id="q-saved">${icon.history}Open saved sample run</button>` : ""}
    ${!hasKey() ? `<span class="muted tiny">Live runs need a Claude API key: <a href="#" id="q-key">add one</a>.</span>` : ""}
  </div>
  <div id="quotes-progress" class="section">${progressBlock(st.job, "Evaluating bids")}</div>
  <div id="quotes-results"></div>`;

  $$(".seg button").forEach((b) => (b.onclick = () => { st.mode = b.dataset.mode; renderQuotes(); }));
  bindDropzones($("#app"), renderQuotes);
  bindRules($("#app"), "quotes", () => st.runId && loadQuotesView());
  $("#q-key")?.addEventListener("click", (e) => { e.preventDefault(); $("#keyBtn").click(); });
  $("#q-saved")?.addEventListener("click", async () => {
    const { run_id } = await api("/api/saved/quotes", { method: "POST" });
    st.runId = run_id; st.job = null; $("#quotes-progress").innerHTML = "";
    loadQuotesView(true);
  });
  $("#q-run").onclick = async () => {
    const fd = new FormData();
    fd.append("use_samples", st.mode === "samples");
    fd.append("settings", JSON.stringify(st.settings));
    if (st.mode === "upload") {
      st.files.boq.forEach((f) => fd.append("boq", f));
      st.files.spec.forEach((f) => fd.append("spec", f));
      st.files.quotes.forEach((f) => fd.append("quotes", f));
    }
    try {
      const { job_id } = await api("/api/quotes/run", { method: "POST", body: fd });
      st.job = { id: job_id, status: "running", steps: [] };
      st.view = null; $("#quotes-results").innerHTML = "";
      pollJob("quotes", job_id, (runId) => { st.runId = runId; loadQuotesView(true); });
    } catch (e) { st.job = { status: "error", error: e.message }; $("#quotes-progress").innerHTML = progressBlock(st.job); }
  };
  if (st.view) drawQuotes();
  if (deep[0] === "saved" && cfg.saved.quotes && !st.view) {
    if (deep[1]) st.tab = deep[1];
    api("/api/saved/quotes", { method: "POST" }).then(({ run_id }) => { st.runId = run_id; loadQuotesView(false); });
  }
}

async function loadQuotesView(scroll) {
  const st = state.quotes;
  try {
    st.view = await api(`/api/runs/${st.runId}?settings=${encodeURIComponent(JSON.stringify(st.settings))}`);
    drawQuotes();
    if (scroll) $("#quotes-results").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (e) { toast(e.message); }
}

function drawQuotes() {
  const st = state.quotes, v = st.view;
  const names = Object.fromEntries(v.vendors.map((x) => [x.key, x.name]));
  st.vend ||= new Set(v.vendors.map((x) => x.key));
  const best = v.summaries.find((s) => s.vendor === v.best_single);
  const high = v.issues.filter((i) => i.severity === "high").length;
  const compliant = v.summaries.filter((s) => s.fully_acceptable).length;
  const settingsQ = encodeURIComponent(JSON.stringify(st.settings));
  const rec = v.recommendation;

  const vendorCards = v.summaries.map((s) => {
    const parts = [["b", s.at_boq_qty], ["m", s.missing_item_loading], ["f", s.freight_loading], ["a", s.advance_finance_cost]];
    const max = Math.max(...v.summaries.map((x) => x.normalised_total));
    const iss = v.issues.filter((i) => i.vendor === s.vendor);
    const t = v.vendors.find((x) => x.key === s.vendor).terms;
    const st_ = st.settings;
    return `<div class="card vcard ${s.vendor === v.best_single ? "win" : ""}" style="--vc:${vcolor(s.vendor)}">
      <div class="rank">#${s.rank}</div>
      <div class="vtag"><span class="vkey">${s.vendor}</span><span class="vn">${esc(s.name)}</span></div>
      <div class="row" style="gap:8px">${s.fully_acceptable ? '<span class="chip ok"><span class="d"></span>Eligible for award</span>' : '<span class="chip bad"><span class="d"></span>Not eligible as offered</span>'}
        <span class="chip">${s.items_acceptable}/${v.boq.length} items compliant</span></div>
      <div><div class="tot num">${lakh(s.normalised_total)}<small>normalised, ex-GST</small></div>
        <div class="muted tiny" style="margin-top:4px">Quoted ${lakh(s.stated_subtotal)} · ${s.normalised_total >= (s.stated_subtotal || 0) ? "+" : ""}${lakh(s.normalised_total - (s.stated_subtotal || 0))} net corrections &amp; loadings</div></div>
      <div><div class="costbar" style="width:${(s.normalised_total / max) * 100}%">${parts.map(([c, x]) => `<i class="${c}" style="width:${(x / s.normalised_total) * 100}%"></i>`).join("")}</div></div>
      <div class="terms">
        <div><span>Delivery</span><b class="${(s.delivery_weeks || 0) > st_.required_delivery_weeks ? "bad" : ""}">${s.delivery_weeks ?? "–"} wk</b></div>
        <div><span>Advance</span><b class="${(s.advance_pct || 0) > st_.max_advance_pct ? "bad" : ""}">${s.advance_pct ?? "–"}%</b></div>
        <div><span>Warranty</span><b class="${(s.warranty_months || 99) < st_.min_warranty_months ? "bad" : ""}">${s.warranty_months ?? "–"} mo</b></div>
      </div>
      <div class="vstats">${["high", "medium", "low"].map((sv) => { const n = iss.filter((i) => i.severity === sv).length; return n ? `<span class="chip ${sv === "high" ? "bad" : sv === "medium" ? "warn" : ""}">${n} ${sv}</span>` : ""; }).join("")}
        <span class="chip" title="${esc(t.freight_text)}">Freight: ${t.freight_included ? "included" : "extra"}</span></div>
    </div>`;
  }).join("");

  const tabs = [["compare", "Item comparison"], ["findings", "Findings", v.issues.length], ["savings", "Savings"], ["rec", "Recommendation"], ["spec", "Spec compliance"], ["data", "Extracted data"]];

  $("#quotes-results").innerHTML = `
  <div class="section fade-in">
    <div class="row" style="justify-content:space-between;margin-bottom:14px">
      <h2 class="sec">Result ${v.run_id.startsWith("saved") ? '<span class="chip info">saved sample run</span>' : '<span class="chip ok">live run</span>'}</h2>
      <div class="row">
        <a class="btn sm" href="/api/runs/${v.run_id}/report.xlsx?settings=${settingsQ}">${icon.table}Excel report</a>
        <a class="btn sm" href="/api/runs/${v.run_id}/report.html?settings=${settingsQ}">${icon.doc}HTML report</a>
        ${state.config.allow_save && !v.run_id.startsWith("saved") ? `<button class="btn sm" id="q-save">${icon.save}Save as sample</button>` : ""}
      </div>
    </div>
    <div class="card verdict">
      <div class="verdict-main">
        <div class="lbl">Recommended single award</div>
        <div class="who">${esc(best ? best.name : "No bid is fully compliant")}</div>
        <div class="amt num">${best ? rs(best.normalised_total) + " normalised · ex-GST" : ""}</div>
        <p>${esc(rec.executive_summary)}</p>
      </div>
      <div class="kpis">
        <div class="kpi good"><span>Split-award saving</span><b class="num">${lakh(v.split.saving)}</b><small>vs best single vendor</small></div>
        <div class="kpi good"><span>Negotiation potential</span><b class="num">${lakh(v.negotiation.potential)}</b><small>to compliant L1 rates</small></div>
        <div class="kpi bad"><span>High-severity findings</span><b>${high}</b><small>${v.issues.length} findings in total</small></div>
        <div class="kpi"><span>Bids eligible for award</span><b>${compliant} of ${v.summaries.length}</b><small>meets spec, warranty and delivery</small></div>
      </div>
    </div>
    <div class="card award section" style="margin-top:14px">${icon.award}<p><b>Award strategy.</b> ${esc(rec.recommended_strategy)}</p></div>
  </div>

  <div class="section"><div class="row" style="justify-content:space-between;margin-bottom:12px"><h2 class="sec">Bids, normalised <span class="count">${v.summaries.length}</span></h2>
    <div class="legend"><span><i style="background:#7a8a80"></i>Price at BOQ qty</span><span><i style="background:#e05d47"></i>Missing-item loading</span><span><i style="background:#e0a64b"></i>Freight loading</span><span><i style="background:#8c9bd9"></i>Cost of advance</span></div></div>
    <div class="vendors">${vendorCards}</div></div>

  <div class="tabs">${tabs.map(([k, l, n]) => `<button data-tab="${k}" class="${st.tab === k ? "on" : ""}">${l}${n != null ? `<span class="count">${n}</span>` : ""}</button>`).join("")}</div>
  <div id="q-tab"></div>
  <div class="usage">${v.usage.calls ? `<span>${v.usage.calls} Claude calls</span><span>${nf.format(v.usage.input_tokens)} in / ${nf.format(v.usage.output_tokens)} out tokens</span><span>≈ $${v.usage.cost_usd.toFixed(2)}</span>` : ""}<span>model ${esc(v.model)}</span></div>`;

  $$(".tabs button").forEach((b) => (b.onclick = () => { st.tab = b.dataset.tab; $$(".tabs button").forEach((x) => x.classList.toggle("on", x === b)); drawQuoteTab(); }));
  $("#q-save")?.addEventListener("click", async () => { await api(`/api/runs/${v.run_id}/save`, { method: "POST" }); state.config.saved.quotes = true; toast("Saved as the sample run"); });
  drawQuoteTab();
}

function drawQuoteTab() {
  const st = state.quotes, v = st.view, box = $("#q-tab");
  const names = Object.fromEntries(v.vendors.map((x) => [x.key, x.name]));
  const vt = (k) => `<span class="vtag" style="--vc:${vcolor(k)}"><span class="vkey">${k}</span>${esc(names[k])}</span>`;

  if (st.tab === "compare") {
    box.innerHTML = `<div class="card tbl-wrap fade-in"><table class="tbl mx"><thead><tr><th>#</th><th>BOQ item</th><th class="r">Qty</th>${v.vendors.map((x) => `<th>${vt(x.key)}</th>`).join("")}</tr></thead><tbody>
      ${v.matrix.map((it) => `<tr><td class="ref">${esc(it.ref)}</td><td class="desc">${esc(it.description)}</td><td class="r num" style="white-space:nowrap">${nf.format(it.qty)} ${esc(it.unit)}</td>
        ${v.vendors.map((x) => { const c = it.cells[x.key];
          if (!c.quoted) return `<td class="cell"><div class="c nq">Not quoted</div></td>`;
          const cls = !c.acceptable ? "dev" : c.is_l1_acceptable ? "l1" : "";
          return `<td class="cell"><div class="c ${cls}"><div class="rate">${rs(c.rate)}</div><div class="mk">${esc(c.make || "")}${c.qty !== it.qty ? ` · <b style="color:var(--red)">qty ${nf.format(c.qty)}</b>` : ""}</div>${c.deviation_text ? `<div class="dv">${esc(c.deviation_text)}</div>` : ""}</div></td>`; }).join("")}</tr>`).join("")}
      </tbody></table></div>
      <div class="legend section" style="margin-top:12px"><span><i style="background:var(--leaf)"></i>L1 = lowest compliant rate</span><span><i style="background:#e9b4a8"></i>Deviates from specification</span><span><i style="background:#ddd"></i>Not quoted</span></div>`;
  }

  if (st.tab === "findings") {
    const list = v.issues.filter((i) => st.sev.has(i.severity) && st.vend.has(i.vendor))
      .sort((a, b) => ["high", "medium", "low"].indexOf(a.severity) - ["high", "medium", "low"].indexOf(b.severity));
    box.innerHTML = `<div class="card fade-in">
      <div class="filters"><span class="lbl">Severity</span>${["high", "medium", "low"].map((s) => `<button class="chip ${st.sev.has(s) ? (s === "high" ? "bad" : s === "medium" ? "warn" : "") : "off"}" data-sev="${s}">${s}</button>`).join("")}
        <span class="lbl" style="margin-left:14px">Vendor</span>${v.vendors.map((x) => `<button class="chip ${st.vend.has(x.key) ? "" : "off"}" data-vend="${x.key}"><span class="vkey" style="--vc:${vcolor(x.key)};width:16px;height:16px;font-size:10px">${x.key}</span>${esc(x.name.split(" ")[0])}</button>`).join("")}
        <span class="muted tiny" style="margin-left:auto">${list.length} shown</span></div>
      ${list.map((i) => `<div class="finding"><span class="sev ${i.severity}"><i></i>${i.severity.toUpperCase()}</span>
        <div>${vt(i.vendor)}<span class="cat">${esc(i.category.replace("_", " "))}${i.boq_ref ? ` · item ${esc(i.boq_ref)}` : ""}</span></div>
        <div class="msg">${esc(i.message)}</div><div class="imp num">${i.impact_inr ? rs(i.impact_inr) : ""}</div></div>`).join("") || '<div class="empty">No findings match the filters.</div>'}
    </div>`;
    $$("[data-sev]", box).forEach((b) => (b.onclick = () => { st.sev.has(b.dataset.sev) ? st.sev.delete(b.dataset.sev) : st.sev.add(b.dataset.sev); drawQuoteTab(); }));
    $$("[data-vend]", box).forEach((b) => (b.onclick = () => { st.vend.has(b.dataset.vend) ? st.vend.delete(b.dataset.vend) : st.vend.add(b.dataset.vend); drawQuoteTab(); }));
  }

  if (st.tab === "savings") {
    const max = Math.max(v.best_single_total || 0, v.split.total || 0);
    const byVendor = {};
    v.split.award.forEach((a) => (byVendor[a.vendor] = (byVendor[a.vendor] || 0) + a.amount));
    const bestKey = v.best_single;
    box.innerHTML = `<div class="grid-2 fade-in">
      <div class="card">
        <div class="card-head"><h2 class="sec">Single award vs split award</h2>${v.split.saving > 0 ? `<span class="saving-pill">Save ${lakh(v.split.saving)}</span>` : ""}</div>
        <div class="compare">
          ${bestKey ? `<div class="cmp-row"><div>${vt(bestKey)}<div class="muted tiny">all items</div></div><div class="bar"><i style="width:${(v.best_single_total / max) * 100}%;background:${vcolor(bestKey)}"></i></div><div class="v num">${lakh(v.best_single_total)}</div></div>` : ""}
          ${v.split.total ? `<div class="cmp-row"><div><b>Split award</b><div class="muted tiny">cheapest compliant per item</div></div>
            <div class="bar" style="width:${(v.split.total / max) * 100}%">${Object.entries(byVendor).map(([k, amt]) => `<i title="${esc(names[k])}" style="width:${(amt / v.split.total) * 100}%;background:${vcolor(k)}"></i>`).join("")}</div><div class="v num">${lakh(v.split.total)}</div></div>` : '<div class="muted">No split award possible: some item has no compliant offer from an eligible vendor.</div>'}
        </div>
        <div class="award-items">${v.split.award.map((a) => `<span class="ai" style="--vc:${vcolor(a.vendor)}"><span class="vkey">${a.vendor}</span>Item ${esc(a.ref)} · ${lakh(a.amount)}</span>`).join("")}</div>
      </div>
      <div class="card">
        <div class="card-head"><h2 class="sec">Negotiation targets${bestKey ? ` with ${esc(names[bestKey].split(" ")[0])}` : ""}</h2><span class="saving-pill">${lakh(v.negotiation.potential)}</span></div>
        <div class="tbl-wrap"><table class="tbl"><thead><tr><th>Item</th><th class="r">Current</th><th class="r">Target</th><th>Benchmark</th><th class="r">Saving</th></tr></thead><tbody>
          ${v.negotiation.targets.map((t) => `<tr><td class="mono">${esc(t.boq_ref)}</td><td class="r num">${rs(t.current_rate)}</td><td class="r num"><b>${rs(t.target_rate)}</b></td><td>${vt(t.benchmark_vendor)}</td><td class="r num" style="color:var(--leaf);font-weight:600">${rs(t.saving)}</td></tr>`).join("") || '<tr><td colspan="5" class="empty">No targets</td></tr>'}
        </tbody></table></div>
        <div class="card-pad muted tiny" style="padding-top:10px">Benchmarks use only offers that meet the specification. A cheaper non-compliant price is not a fair target.</div>
      </div></div>`;
  }

  if (st.tab === "rec") {
    const r = v.recommendation;
    box.innerHTML = `<div class="grid-2 fade-in">
      <div class="card card-pad"><h3>Ranking</h3><ul class="reclist">${[...r.ranking].sort((a, b) => a.rank - b.rank).map((x) => `<li><span class="n">${x.rank}</span><div><b>${esc(x.vendor)}</b><br>${esc(x.rationale)}</div></li>`).join("")}</ul></div>
      <div class="card card-pad"><h3>Negotiation points</h3><ul class="reclist">${r.negotiation_points.map((n) => `<li><div><b>${esc(n.vendor)}</b>${n.boq_ref ? ` · item ${esc(n.boq_ref)}` : ""}<br>${esc(n.point)}<br><span class="tgt">Target: ${esc(n.target)}</span></div></li>`).join("") || "<li>None</li>"}</ul></div>
      <div class="card card-pad"><h3>Clarify before issuing the PO</h3><ul class="reclist">${r.clarifications.map((c) => `<li><div><b>${esc(c.vendor)}</b><br>${esc(c.question)}</div></li>`).join("") || "<li>None</li>"}</ul></div>
      <div class="card card-pad"><h3>Risks</h3><ul class="reclist">${r.risks.map((x) => `<li>${esc(x)}</li>`).join("") || "<li>None</li>"}</ul></div>
    </div>`;
  }

  if (st.tab === "spec") {
    box.innerHTML = `<div class="card fade-in">${v.vendors.map((x, i) => { const c = v.compliance[x.key];
      const devs = c.items.filter((it) => it.status !== "compliant").length;
      return `<details class="acc" ${i === 0 ? "open" : ""} style="${i === 0 ? "border-top:0" : ""}"><summary>${vt(x.key)}<span class="chip ${devs ? "bad" : "ok"}">${devs ? devs + " items not compliant" : "All items compliant"}</span>${icon.chev}</summary>
        <div class="tbl-wrap"><table class="tbl"><thead><tr><th>Item</th><th>Status</th><th>Deviation</th><th>Evidence</th></tr></thead><tbody>
          ${c.items.map((it) => `<tr><td class="mono">${esc(it.boq_ref)}</td><td><span class="chip ${it.status === "compliant" ? "ok" : it.status === "unclear" ? "warn" : "bad"}">${esc(it.status.replace("_", " "))}</span></td>
            <td>${it.deviations.map((d) => `<div><b>${esc(d.parameter)}</b>: ${esc(d.offered)} <span class="muted">vs ${esc(d.required)}</span> <span class="chip ${d.severity === "minor" ? "" : "bad"}" style="height:20px">${d.severity}</span></div>`).join("") || '<span class="muted">–</span>'}</td>
            <td class="muted">${esc(it.note)}</td></tr>`).join("")}
          ${c.commercial.map((cc) => `<tr><td class="mono">${esc(cc.topic)}</td><td><span class="chip ${cc.status === "meets" ? "ok" : cc.status === "unclear" ? "warn" : "bad"}">${esc(cc.status)}</span></td><td>${esc(cc.offered)} <span class="muted">vs ${esc(cc.required)}</span></td><td></td></tr>`).join("")}
        </tbody></table></div></details>`; }).join("")}</div>`;
  }

  if (st.tab === "data") {
    box.innerHTML = `<div class="grid-2 fade-in">${v.vendors.map((x) => `<div class="card"><div class="card-head">${vt(x.key)}<span class="muted tiny mono">${esc(x.quote_no || "")} · ${esc(x.date || "")}</span></div>
      <div class="card-pad"><div class="terms" style="grid-template-columns:1fr 1fr">${Object.entries(x.terms).map(([k, val]) => `<div><span>${esc(k.replace(/_/g, " "))}</span><b style="font-weight:500;font-size:12.5px">${esc(val ?? "–")}</b></div>`).join("")}</div>
      <p class="muted tiny" style="margin:12px 0 0">GSTIN ${esc(x.gstin || "–")}</p></div></div>`).join("")}
      <div class="card"><div class="card-head"><h2 class="sec">Specification as read by Claude</h2><span class="count mono">${v.spec.item_requirements.length} requirements</span></div>
        <div class="tbl-wrap" style="max-height:420px"><table class="tbl"><thead><tr><th>Item</th><th>Parameter</th><th>Required</th></tr></thead><tbody>
        ${v.spec.item_requirements.map((r) => `<tr><td class="mono">${esc(r.boq_ref)}</td><td>${esc(r.parameter)}</td><td>${esc(r.required_value)}</td></tr>`).join("")}</tbody></table></div></div></div>`;
  }
}

// ------------------------------------------------------------------ task 2
const I_RULES = [["price_tolerance_pct", "Price tolerance (%)", 0.5], ["qty_tolerance_pct", "Quantity tolerance (%)", 0.5]];

function renderInvoices() {
  const st = state.invoices, cfg = state.config;
  st.settings ||= { ...cfg.defaults.invoices };
  const ss = cfg.samples.invoices;
  const ready = st.mode === "samples" || (st.files.po.length && st.files.grn.length && st.files.invoices.length);
  $("#app").innerHTML = `
  <div class="header-block fade-in">
    <div class="eyebrow">Task 2 · Finance &amp; accounts payable</div>
    <h1 class="page">Invoice <em>3-way match</em></h1>
    <p class="lede">Checks every vendor invoice against the purchase order and what stores actually accepted, <b>before</b> it is paid. It decides approve, hold or reject, says what is payable, and drafts the email to the vendor.</p>
  </div>
  <div class="card flow fade-in">
    <div><div class="eyebrow">The problem</div><p class="prose" style="margin:6px 0 0">Part deliveries, rejected material, rate changes and re-sent invoices pile up around project sites. Manual matching is slow, so invoices get paid on the vendor's figures.</p></div>
    <div><div class="eyebrow">The cost</div><p class="prose" style="margin:6px 0 0">For illustration: if 0.2% of spend leaks through over-billing or duplicates, that is <b>₹10 lakh a year on ₹50 crore</b> of purchases, before the clerk hours.</p></div>
    <div><div class="eyebrow">The fix</div><p class="prose" style="margin:6px 0 0">Claude reads the documents in any format. Code applies the finance team's own controls. The clerk gets a decision, an amount, and a ready-to-send email.</p></div>
  </div>
  <div class="card section fade-in">
    <div class="card-head"><h2 class="sec">Documents</h2>
      <div class="seg"><button data-mode="samples" class="${st.mode === "samples" ? "on" : ""}">Sample batch</button><button data-mode="upload" class="${st.mode === "upload" ? "on" : ""}">Upload your own</button></div></div>
    <div class="card-pad">
      ${st.mode === "samples" ? `
        <div class="sample-note">${icon.info}<div><b>One cable PO, two deliveries, three invoices</b> from a fictitious vendor. The GRN register includes a partial rejection at stores.</div></div>
        ${sampleList([ss.po, ss.grn, ...ss.invoices])}` : `
        <div class="docs-grid">
          ${dropzone("invoices", "po", "Purchase order", "PDF or XLSX", ".pdf,.xlsx", false)}
          ${dropzone("invoices", "grn", "Goods receipts", "GRN register: XLSX, PDF or CSV", ".xlsx,.pdf,.csv", false)}
          ${dropzone("invoices", "invoices", "Vendor invoices", "One or more · PDF or XLSX", ".pdf,.xlsx", true)}
        </div>`}
    </div>
  </div>
  ${rulesPanel("invoices", I_RULES)}
  <div class="row section">
    <button class="btn primary" id="i-run" ${ready && hasKey() ? "" : "disabled"}>${icon.play}Run match</button>
    ${cfg.saved.invoices && st.mode === "samples" ? `<button class="btn" id="i-saved">${icon.history}Open saved sample run</button>` : ""}
    ${!hasKey() ? `<span class="muted tiny">Live runs need a Claude API key: <a href="#" id="i-key">add one</a>.</span>` : ""}
  </div>
  <div id="invoices-progress" class="section">${progressBlock(st.job, "Matching invoices")}</div>
  <div id="invoices-results"></div>`;

  $$(".seg button").forEach((b) => (b.onclick = () => { st.mode = b.dataset.mode; renderInvoices(); }));
  bindDropzones($("#app"), renderInvoices);
  bindRules($("#app"), "invoices", () => st.runId && loadInvoicesView());
  $("#i-key")?.addEventListener("click", (e) => { e.preventDefault(); $("#keyBtn").click(); });
  $("#i-saved")?.addEventListener("click", async () => {
    const { run_id } = await api("/api/saved/invoices", { method: "POST" });
    st.runId = run_id; st.job = null; $("#invoices-progress").innerHTML = "";
    loadInvoicesView(true);
  });
  $("#i-run").onclick = async () => {
    const fd = new FormData();
    fd.append("use_samples", st.mode === "samples");
    fd.append("settings", JSON.stringify(st.settings));
    if (st.mode === "upload") {
      st.files.po.forEach((f) => fd.append("po", f));
      st.files.grn.forEach((f) => fd.append("grn", f));
      st.files.invoices.forEach((f) => fd.append("invoices", f));
    }
    try {
      const { job_id } = await api("/api/invoices/run", { method: "POST", body: fd });
      st.job = { id: job_id, status: "running", steps: [] };
      st.view = null; $("#invoices-results").innerHTML = "";
      pollJob("invoices", job_id, (runId) => { st.runId = runId; loadInvoicesView(true); });
    } catch (e) { st.job = { status: "error", error: e.message }; $("#invoices-progress").innerHTML = progressBlock(st.job); }
  };
  if (st.view) drawInvoices();
  if (deep[0] === "saved" && cfg.saved.invoices && !st.view) {
    api("/api/saved/invoices", { method: "POST" }).then(({ run_id }) => { st.runId = run_id; loadInvoicesView(false); });
  }
}

async function loadInvoicesView(scroll) {
  const st = state.invoices;
  try {
    st.view = await api(`/api/runs/${st.runId}?settings=${encodeURIComponent(JSON.stringify(st.settings))}`);
    drawInvoices();
    if (scroll) $("#invoices-results").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (e) { toast(e.message); }
}

function drawInvoices() {
  const st = state.invoices, v = st.view, b = v.batch, t = b.totals, n = v.narrative;
  const notes = Object.fromEntries(n.invoices.map((x) => [x.invoice_no, x]));
  const settingsQ = encodeURIComponent(JSON.stringify(st.settings));
  const order = { REJECT: 0, HOLD: 1, APPROVE: 2 };
  const invs = [...b.invoices].sort((a, c) => order[a.decision] - order[c.decision]);

  $("#invoices-results").innerHTML = `
  <div class="section fade-in">
    <div class="row" style="justify-content:space-between;margin-bottom:14px">
      <h2 class="sec">Result ${v.run_id.startsWith("saved") ? '<span class="chip info">saved sample run</span>' : '<span class="chip ok">live run</span>'}</h2>
      <div class="row">
        <a class="btn sm" href="/api/runs/${v.run_id}/report.xlsx?settings=${settingsQ}">${icon.table}Excel report</a>
        ${state.config.allow_save && !v.run_id.startsWith("saved") ? `<button class="btn sm" id="i-save">${icon.save}Save as sample</button>` : ""}
      </div>
    </div>
    <div class="card verdict">
      <div class="verdict-main">
        <div class="lbl">PO ${esc(b.po_no)} · ${esc(b.vendor)}</div>
        <div class="who">${lakh(t.blocked_incl_gst)} <span style="font-size:22px;color:var(--muted)">stopped before payment</span></div>
        <div class="row" style="margin-top:10px"><span class="decision APPROVE">${t.approve} APPROVE</span><span class="decision HOLD">${t.hold} HOLD</span><span class="decision REJECT">${t.reject} REJECT</span></div>
        <p>${esc(n.summary)}</p>
      </div>
      <div class="kpis">
        <div class="kpi"><span>Invoices checked</span><b>${t.invoices}</b><small>against PO and GRN</small></div>
        <div class="kpi"><span>Billed</span><b class="num">${lakh(t.billed)}</b><small>ex-GST</small></div>
        <div class="kpi good"><span>Payable now</span><b class="num">${lakh(t.payable)}</b><small>ex-GST, at PO rates</small></div>
        <div class="kpi bad"><span>Blocked</span><b class="num">${lakh(t.blocked)}</b><small>ex-GST · ${lakh(t.blocked_incl_gst)} incl. GST</small></div>
      </div>
    </div>
  </div>

  <div class="section stack">
    ${invs.map((inv) => { const note = notes[inv.invoice_no];
      return `<div class="card inv fade-in">
        <div class="inv-head">
          <span class="decision ${inv.decision}">${inv.decision}</span>
          <div><div class="inv-no">${esc(inv.invoice_no)}</div><div class="muted tiny">Dated ${esc(inv.invoice_date || "–")}${inv.duplicate_of ? ` · duplicate of <b>${esc(inv.duplicate_of)}</b>` : ""}</div></div>
          <div class="money"><div><span>Billed</span><b class="num">${rs(inv.billed_taxable)}</b></div><div><span>Payable</span><b class="num">${rs(inv.payable_taxable)}</b></div>${inv.blocked_taxable ? `<div class="blk"><span>Blocked</span><b class="num">${rs(inv.blocked_taxable)}</b></div>` : ""}</div>
        </div>
        <div class="inv-body">
          ${note ? `<p class="inv-note">${esc(note.explanation)}</p>` : ""}
          ${inv.exceptions.length ? `<div class="exc">${inv.exceptions.map((e) => `<div><span class="k ${e.severity}">${esc(e.kind.replace(/_/g, " "))}</span><span>${esc(e.message)}</span></div>`).join("")}</div>` : ""}
          ${inv.lines.length ? `<div class="tbl-wrap" style="border:1px solid var(--line-2);border-radius:10px"><table class="tbl"><thead><tr><th>PO line</th><th>Description</th><th class="r">Billed qty</th><th class="r">Accepted</th><th class="r">Billed rate</th><th class="r">PO rate</th><th class="r">Payable</th></tr></thead><tbody>
            ${inv.lines.map((l) => `<tr><td class="mono">${esc(l.po_line || "–")}</td><td>${esc(l.description)}</td>
              <td class="r num" style="${l.qty_accepted != null && l.qty_billed > l.qty_accepted ? "color:var(--red);font-weight:600" : ""}">${nf.format(l.qty_billed)}</td>
              <td class="r num">${l.qty_accepted == null ? "–" : nf.format(l.qty_accepted)}</td>
              <td class="r num" style="${l.po_rate != null && l.rate_billed > l.po_rate ? "color:var(--red);font-weight:600" : ""}">${nf2.format(l.rate_billed)}</td>
              <td class="r num">${l.po_rate == null ? "–" : nf2.format(l.po_rate)}</td><td class="r num"><b>${rs(l.payable_value)}</b></td></tr>`).join("")}
          </tbody></table></div>` : ""}
          ${note && note.vendor_email_body ? `<div class="email"><div class="email-head">${icon.doc.replace("<svg", '<svg width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.7"')}<b>${esc(note.vendor_email_subject || "Email to vendor")}</b>
            <button class="btn sm" data-copy="${esc(inv.invoice_no)}">${icon.copy}Copy email</button></div><pre>${esc(note.vendor_email_body)}</pre></div>` : ""}
        </div></div>`; }).join("")}
  </div>

  <div class="grid-2 section">
    <div class="card card-pad fade-in"><h3>Process insights</h3><ul class="reclist">${n.process_insights.map((x) => `<li>${esc(x)}</li>`).join("") || "<li>None</li>"}</ul></div>
    <div class="card fade-in"><div class="card-head"><h2 class="sec">PO line status</h2></div><div class="tbl-wrap"><table class="tbl"><thead><tr><th>Line</th><th>Item</th><th class="r">PO qty</th><th class="r">Accepted</th><th class="r">Billed</th><th class="r">Open</th></tr></thead><tbody>
      ${b.po_line_status.map((s) => `<tr><td class="mono">${esc(s.po_line)}</td><td>${esc(s.description)}</td><td class="r num">${nf.format(s.po_qty)}</td><td class="r num">${nf.format(s.accepted)}</td><td class="r num">${nf.format(s.billed_valid)}</td><td class="r num" style="${s.open_qty < 0 ? "color:var(--red);font-weight:600" : ""}">${nf.format(s.open_qty)}</td></tr>`).join("")}
    </tbody></table></div></div>
  </div>
  <div class="usage">${v.usage.calls ? `<span>${v.usage.calls} Claude calls</span><span>${nf.format(v.usage.input_tokens)} in / ${nf.format(v.usage.output_tokens)} out tokens</span><span>≈ $${v.usage.cost_usd.toFixed(2)}</span>` : ""}<span>model ${esc(v.model)}</span></div>`;

  $$("[data-copy]").forEach((btn) => (btn.onclick = async () => {
    const note = notes[btn.dataset.copy];
    await navigator.clipboard.writeText(`Subject: ${note.vendor_email_subject}\n\n${note.vendor_email_body}`);
    toast("Email copied");
  }));
  $("#i-save")?.addEventListener("click", async () => { await api(`/api/runs/${v.run_id}/save`, { method: "POST" }); state.config.saved.invoices = true; toast("Saved as the sample run"); });
}

// ------------------------------------------------------------------ architecture
function renderArch() {
  $("#app").innerHTML = `
  <div class="header-block fade-in"><div class="eyebrow">How it works</div><h1 class="page">Architecture</h1>
    <p class="lede">A small pipeline with a clear split: Claude reads and judges, and Python counts. The same pattern runs both tasks.</p></div>
  <div class="card arch fade-in">
    <div class="col"><div class="lane">Inputs</div><div class="node"><b>BOQ</b><span>XLSX / PDF / CSV</span></div><div class="node"><b>Specification</b><span>PDF, one or more</span></div><div class="node"><b>Quotations</b><span>one per vendor</span></div></div>
    <div class="arrow"></div>
    <div class="col llm"><div class="lane">Claude · ${esc(state.config.model)}</div><div class="node"><b>Extraction</b><span>native PDF input → Pydantic schemas, numbers copied as printed</span></div><div class="node"><b>Spec compliance</b><span>per vendor, per item; severity + quoted evidence</span></div></div>
    <div class="arrow"></div>
    <div class="col py"><div class="lane">Python · unit-tested</div><div class="node"><b>Checks</b><span>arithmetic, totals, qty vs BOQ, GST, missing items</span></div><div class="node"><b>Normalise &amp; optimise</b><span>BOQ qty, loadings, cost of advance, eligibility, L1, split award, targets</span></div></div>
    <div class="arrow"></div>
    <div class="col"><div class="lane">Outputs</div><div class="node" style="background:#f1f8f3;border-color:#cfe7d7"><b>Recommendation</b><span>Claude, from computed figures only</span></div><div class="node out"><b>Dashboard · Excel · HTML</b><span>this app</span></div></div>
  </div>
  <div class="grid-2 section">
    <div class="card"><div class="card-head"><h2 class="sec">Who does what</h2></div><div class="tbl-wrap"><table class="tbl"><thead><tr><th>Concern</th><th>Handled by</th><th>Why</th></tr></thead><tbody>
      <tr><td>Reading varied PDF and Excel layouts</td><td>Claude, native PDF</td><td class="muted">No per-vendor templates; scanned pages work</td></tr>
      <tr><td>Structure</td><td>Structured outputs</td><td class="muted">Validated against schemas, never free text</td></tr>
      <tr><td>Totals, savings, payable amounts</td><td>Python</td><td class="muted">Auditable, repeatable, tested</td></tr>
      <tr><td>Is 20 kA acceptable for a 25 kA spec?</td><td>Claude, high effort</td><td class="muted">Domain reading, with evidence quoted</td></tr>
      <tr><td>Award memo, vendor emails</td><td>Claude</td><td class="muted">Uses only the figures it is given</td></tr>
    </tbody></table></div></div>
    <div class="card card-pad"><h3>Controls built in</h3><ul class="reclist">
      <li>Amounts are copied as printed, so arithmetic errors surface instead of being silently fixed.</li>
      <li>Bids are compared at BOQ quantities, so a short-quoted quantity cannot look cheaper.</li>
      <li>Unquoted items are loaded at the highest rate quoted by another bidder.</li>
      <li>Award eligibility requires every item compliant and warranty and delivery minimums met.</li>
      <li>Negotiation targets are benchmarked only against compliant offers.</li>
      <li>Refusals, truncation and API errors are handled explicitly; server-side model fallback is enabled.</li>
    </ul></div>
  </div>
  <div class="grid-3 section">
    <div class="card card-pad"><div class="eyebrow">Stack</div><p class="prose" style="margin-top:8px">Python 3.12 · FastAPI · Anthropic SDK · Pydantic · openpyxl · pytest. Frontend: hand-written HTML, CSS and JavaScript with no build step. One Docker image.</p></div>
    <div class="card card-pad"><div class="eyebrow">Runs as jobs</div><p class="prose" style="margin-top:8px">Each evaluation runs in the background. Vendors are processed in parallel, and the page polls for live progress. Changing a rule recomputes from stored results, with no new AI calls.</p></div>
    <div class="card card-pad"><div class="eyebrow">Next for production</div><p class="prose" style="margin-top:8px">ERP integration for POs and GRNs; item master for makes and GST; historical rate benchmarks; approval workflow with audit log; an eval set of past bids to track accuracy.</p></div>
  </div>`;
}

// ------------------------------------------------------------------ boot
(async function boot() {
  try {
    state.config = await api("/api/config");
  } catch (e) {
    $("#app").innerHTML = `<div class="err">Could not reach the server: ${esc(e.message)}</div>`;
    return;
  }
  setupKeyDialog();
  updateKeyBadge();
  window.addEventListener("hashchange", route);
  route();
})();
