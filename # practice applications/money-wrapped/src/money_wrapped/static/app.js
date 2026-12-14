/* Money Wrapped front end. Plain JavaScript, no build step.
   The server does all the analysis; this file only draws what it returns.
   Results live in memory (the `state` object) and vanish on reload. */

"use strict";

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => [...document.querySelectorAll(sel)];

const state = {
  data: null,        // full /api/analyze response
  slide: 0,
  theme: "carnival",
  cardUrl: null,
  chartsDrawn: new Set(),
  tone: "honest",
};

const CARD_THEMES = { carnival: "#F72585", sunset: "#D53A9D", ocean: "#1A7F9C" };
const THEME_COUNT = 8;

/* ---------------- helpers ---------------- */

function money(v) {
  const sign = v < 0 ? "-" : "";
  const a = Math.abs(v);
  const body = a >= 100
    ? a.toLocaleString("en-TT", { maximumFractionDigits: 0 })
    : a.toLocaleString("en-TT", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  return `${sign}TT$${body}`;
}
const pct = (v) => `${Math.round(v * 100)}%`;
const niceDate = (iso) =>
  new Date(iso + "T00:00:00").toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" });

function el(tag, attrs = {}, children = []) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else if (k === "text") node.textContent = v;
    else node.setAttribute(k, v);
  }
  for (const c of [].concat(children)) if (c != null) node.append(c);
  return node;
}

function show(viewId) {
  for (const id of ["landing", "loading", "story", "nerd", "roast"]) {
    $("#" + id).hidden = id !== viewId;
  }
  document.body.style.overflow = viewId === "story" ? "hidden" : "";
  window.scrollTo(0, 0);
  if (viewId === "story") renderSlide(0);
  if (viewId === "nerd") renderNerd();
}

function go(view) {
  if (view === "landing") {
    state.data = null;
    state.chartsDrawn.clear();
    if (state.cardUrl) URL.revokeObjectURL(state.cardUrl);
    state.cardUrl = null;
    $("#roast-card").hidden = true;
    resetUpload();
  }
  if (view !== "landing" && !state.data) view = "landing";
  if (view === "story") { state.slide = 0; }
  show(view);
}

/* ---------------- upload ---------------- */

const fileInput = $("#file");
const dropZone = $("#drop-zone");

function setFile(file) {
  if (!file) return;
  const dt = new DataTransfer();
  dt.items.add(file);
  fileInput.files = dt.files;
  $("#file-name").textContent = `${file.name} · ${(file.size / 1024).toFixed(0)} KB`;
  dropZone.classList.add("has-file");
  $("#wrap-btn").disabled = false;
  hideError();
}

function resetUpload() {
  fileInput.value = "";
  $("#file-name").textContent = "or tap to choose a file";
  dropZone.classList.remove("has-file");
  $("#wrap-btn").disabled = true;
}

function showError(msg) { const e = $("#upload-error"); e.textContent = msg; e.hidden = false; }
function hideError() { $("#upload-error").hidden = true; }

fileInput.addEventListener("change", () => setFile(fileInput.files[0]));
["dragenter", "dragover"].forEach((ev) => dropZone.addEventListener(ev, (e) => {
  e.preventDefault(); dropZone.classList.add("over");
}));
["dragleave", "drop"].forEach((ev) => dropZone.addEventListener(ev, (e) => {
  e.preventDefault(); dropZone.classList.remove("over");
}));
dropZone.addEventListener("drop", (e) => setFile(e.dataTransfer.files[0]));

async function request(url, options) {
  const res = await fetch(url, options);
  if (!res.ok) {
    let detail = `Something went wrong (${res.status}).`;
    try { const body = await res.json(); if (body.detail) detail = typeof body.detail === "string" ? body.detail : detail; } catch {}
    throw new Error(detail);
  }
  return res;
}

async function runAnalysis(promiseFactory) {
  hideError();
  show("loading");
  const started = Date.now();
  try {
    const res = await promiseFactory();
    state.data = await res.json();
    const wait = Math.max(0, 900 - (Date.now() - started)); // let the printer finish a sheet
    setTimeout(() => go("story"), wait);
  } catch (err) {
    show("landing");
    showError(err.message);
  }
}

$("#upload-form").addEventListener("submit", (e) => {
  e.preventDefault();
  const file = fileInput.files[0];
  if (!file) { showError("Choose a CSV file first, or try the sample year."); return; }
  const form = new FormData();
  form.append("file", file);
  form.append("use_ai", $("#use-ai").checked ? "true" : "false");
  runAnalysis(() => request("/api/analyze", { method: "POST", body: form }));
});

$("#sample-btn").addEventListener("click", () =>
  runAnalysis(() => request("/api/sample", { method: "POST" })));

/* ---------------- story ---------------- */

function renderSlide(i, direction = 1) {
  const slides = state.data.slides;
  state.slide = Math.max(0, Math.min(i, slides.length - 1));
  const s = slides[state.slide];
  const story = $("#story");
  const last = state.slide === slides.length - 1;

  story.className = `view story theme-${s.theme % THEME_COUNT}` + (last ? " at-end" : "");

  $("#progress").replaceChildren(...slides.map((_, j) =>
    el("span", { class: j <= state.slide ? "done" : "" })));

  const slide = $("#slide");
  slide.className = `slide${s.big ? " big" : ""}${last ? " outro" : ""}`;
  const list = s.items.length
    ? el(s.numbered_from ? "ol" : "ul", s.numbered_from ? { start: s.numbered_from } : {},
        s.items.map((t) => el("li", { text: t })))
    : null;
  slide.replaceChildren(...[
    el("p", { class: "kicker", text: s.kicker }),
    el("h2", { text: s.headline }),
    s.caption ? el("p", { class: "caption", text: s.caption }) : null,
    list,
    s.small ? el("p", { class: "small", text: s.small }) : null,
  ].filter(Boolean));
  slide.setAttribute("aria-label", `Slide ${state.slide + 1} of ${slides.length}`);
  void slide.offsetWidth; // restart the entrance animation
  slide.classList.add(direction >= 0 ? "enter" : "enter-back");

  $("#story-end").hidden = !last;
  $("#tap-next").hidden = last;
  $("#sample-flag").hidden = !state.data.sample;
  if (last) loadCard();
}

const next = () => { if (state.slide < state.data.slides.length - 1) renderSlide(state.slide + 1, 1); };
const prev = () => { if (state.slide > 0) renderSlide(state.slide - 1, -1); };

$("#tap-next").addEventListener("click", next);
$("#tap-prev").addEventListener("click", prev);
$("#story-close").addEventListener("click", () => go("nerd"));

document.addEventListener("keydown", (e) => {
  if ($("#story").hidden) return;
  if (e.key === "ArrowRight" || e.key === " ") { e.preventDefault(); next(); }
  if (e.key === "ArrowLeft") prev();
  if (e.key === "Escape") go("nerd");
});

let touchX = null;
$("#story").addEventListener("touchstart", (e) => { touchX = e.touches[0].clientX; }, { passive: true });
$("#story").addEventListener("touchend", (e) => {
  if (touchX === null) return;
  const dx = e.changedTouches[0].clientX - touchX;
  if (Math.abs(dx) > 50) (dx < 0 ? next : prev)();
  touchX = null;
});

/* share card */
function buildThemePicker() {
  $("#theme-pick").replaceChildren(...Object.entries(CARD_THEMES).map(([name, color]) => {
    const b = el("button", { role: "radio", "aria-checked": String(name === state.theme),
      "aria-label": `${name} colours`, style: `background:${color}` });
    b.addEventListener("click", () => { state.theme = name; buildThemePicker(); loadCard(true); });
    return b;
  }));
}

async function loadCard(force = false) {
  if (state.cardUrl && !force) { $("#card-img").src = state.cardUrl; return; }
  buildThemePicker();
  try {
    const res = await request("/api/share-card", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ insights: state.data.insights, theme: state.theme }),
    });
    const blob = await res.blob();
    if (state.cardUrl) URL.revokeObjectURL(state.cardUrl);
    state.cardUrl = URL.createObjectURL(blob);
    $("#card-img").src = state.cardUrl;
    $("#card-download").href = state.cardUrl;
  } catch { /* the card is a bonus; the story still works */ }
}

/* ---------------- nerd mode ---------------- */

const PANELS = {
  "t-flow": ["sankey", "categories", "drift"],
  "t-time": ["heatmap", "weekday", "payday", "monthly", "balance"],
};

function drawCharts(tabId) {
  if (!window.Plotly) return;
  for (const name of PANELS[tabId] || []) {
    const fig = state.data.charts[name];
    const node = $("#c-" + name);
    if (!fig) { node.hidden = true; continue; }
    node.hidden = false;
    if (state.chartsDrawn.has(name)) { Plotly.Plots.resize(node); continue; }
    // Titles go in HTML so they can wrap on small screens.
    const layout = { ...fig.layout, title: undefined, margin: { ...fig.layout.margin, t: 10 } };
    const title = fig.layout.title && fig.layout.title.text;
    if (title) node.before(el("h3", { class: "chart-title", text: title }));
    Plotly.newPlot(node, fig.data, layout, { displayModeBar: false, responsive: true });
    state.chartsDrawn.add(name);
  }
}

function selectTab(tabId) {
  for (const tab of $$('[role="tab"]')) {
    const on = tab.id === tabId;
    tab.setAttribute("aria-selected", String(on));
    tab.tabIndex = on ? 0 : -1;
    $("#" + tab.getAttribute("aria-controls")).hidden = !on;
  }
  drawCharts(tabId);
}

$$('[role="tab"]').forEach((tab, i, all) => {
  tab.addEventListener("click", () => selectTab(tab.id));
  tab.addEventListener("keydown", (e) => {
    const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
    if (!step) return;
    const nextTab = all[(i + step + all.length) % all.length];
    nextTab.focus(); selectTab(nextTab.id);
  });
});

function table(columns, rows, emptyText) {
  if (!rows.length) return el("p", { class: "empty", text: emptyText });
  const head = el("tr", {}, columns.map((c) => el("th", { class: c.num ? "num" : "", text: c.label })));
  const body = rows.map((r) => el("tr", {}, columns.map((c) => {
    const td = el("td", { class: (c.num ? "num " : "") + (c.cls ? c.cls(r) : ""), text: c.value(r) });
    return td;
  })));
  return el("table", {}, [el("thead", {}, head), el("tbody", {}, body)]);
}

function totalsBlock(ins) {
  const subsYear = ins.subscriptions.reduce((a, s) => a + s.yearly_cost, 0);
  const items = [
    ["Money in", money(ins.total_in)],
    ["Money out", money(ins.total_out)],
    ["Net", money(ins.total_in - ins.total_out)],
    ["Average day", money(ins.avg_daily_spend), "excluding transfers"],
    ["Subscriptions", String(ins.subscriptions.length), `${money(subsYear)} a year`],
    ["No-spend days", String(ins.no_spend_days), `longest streak ${ins.longest_no_spend_streak}`],
  ];
  return items.map(([label, value, sub]) =>
    el("dl", { class: "total" }, [el("dt", { text: label }),
      el("dd", {}, [value, sub ? el("small", { text: sub }) : null])]));
}

function renderTransactions(filter = "") {
  const q = filter.trim().toLowerCase();
  const rows = state.data.transactions.filter((t) =>
    !q || t.merchant.toLowerCase().includes(q) || t.category.toLowerCase().includes(q)
       || t.description.toLowerCase().includes(q));
  const shown = rows.slice(0, 400);
  $("#txn-table").replaceChildren(table([
    { label: "Date", value: (t) => t.date },
    { label: "Shop", value: (t) => t.merchant },
    { label: "Category", value: (t) => t.category },
    { label: "Amount", num: true, value: (t) => (t.direction === "credit" ? "+" : "−") + money(t.amount),
      cls: (t) => (t.direction === "credit" ? "credit" : "") },
  ], shown, "No transactions match that search."));
  if (rows.length > shown.length) {
    $("#txn-table").append(el("p", { class: "empty", text: `Showing ${shown.length} of ${rows.length}. Search to narrow it down, or download the CSV.` }));
  }
}

function renderNerd() {
  const d = state.data, ins = d.insights;
  $("#nerd-period").textContent =
    `${niceDate(ins.period_start)} to ${niceDate(ins.period_end)}, ${ins.transaction_count} transactions` +
    (d.sample ? " (sample data)" : "");
  $("#totals").replaceChildren(...totalsBlock(ins));

  $("#subs-table").replaceChildren(table([
    { label: "Shop", value: (s) => s.merchant },
    { label: "Usually", num: true, value: (s) => money(s.typical_amount) },
    { label: "Every", value: (s) => s.frequency.replace("ly", "").replace("dai", "day") },
    { label: "Per year", num: true, value: (s) => money(s.yearly_cost) },
    { label: "Last charged", value: (s) => s.last_charged },
  ], ins.subscriptions, "No subscriptions found."));

  $("#recurring-table").replaceChildren(table([
    { label: "Payee", value: (r) => r.merchant },
    { label: "Category", value: (r) => r.category },
    { label: "Usually", num: true, value: (r) => money(r.typical_amount) },
    { label: "Every", value: (r) => r.frequency.replace("ly", "") },
    { label: "Per year", num: true, value: (r) => money(r.yearly_cost) },
  ], ins.recurring, "No regular payments found."));

  $("#anomaly-table").replaceChildren(table([
    { label: "Date", value: (a) => a.date },
    { label: "Shop", value: (a) => a.merchant },
    { label: "Amount", num: true, value: (a) => money(a.amount) },
    { label: "Usually", num: true, value: (a) => money(a.usual_amount) },
    { label: "Times usual", num: true, value: (a) => `${a.times_usual}×` },
  ], ins.anomalies, "Nothing out of the ordinary. Your habits are consistent."));

  const br = d.burn_rate;
  $("#burn-rate").textContent = br
    ? `At your average of ${money(br.avg_daily_spend)} a day, your balance would be about ${money(br.projected)} in ${br.days_left} days. A rough estimate that ignores upcoming bills and income.`
    : "";

  const labels = { rule: "matched by rules", ai: "by AI", default: "not recognised" };
  $("#coverage").textContent = "How transactions were categorised: " +
    Object.entries(d.coverage).map(([k, v]) => `${pct(v)} ${labels[k] || k}`).join(", ") + ".";
  renderTransactions($("#txn-search").value);

  const errs = $("#parse-errors");
  errs.hidden = !d.parse_errors.length;
  if (d.parse_errors.length) {
    errs.querySelector("summary").textContent = `${d.parse_errors.length} rows couldn't be read`;
    errs.querySelector("ul").replaceChildren(...d.parse_errors.map((e) =>
      el("li", { text: `Line ${e.line}: ${e.reason}` })));
  }

  const current = $('[role="tab"][aria-selected="true"]').id;
  // Plotly loads with `defer`; wait for it if the page was very quick.
  const tryDraw = (n = 0) => (window.Plotly ? selectTab(current) : n < 50 && setTimeout(() => tryDraw(n + 1), 100));
  tryDraw();
}

$("#txn-search").addEventListener("input", (e) => renderTransactions(e.target.value));

$("#csv-download").addEventListener("click", () => {
  const cols = ["date", "merchant", "category", "amount", "direction", "description", "method"];
  const esc = (v) => { const s = String(v); return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s; };
  const csv = [cols.join(",")]
    .concat(state.data.transactions.map((t) => cols.map((c) => esc(t[c])).join(",")))
    .join("\n");
  const url = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
  const a = el("a", { href: url, download: "money-wrapped-transactions.csv" });
  document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

window.addEventListener("resize", () => {
  if ($("#nerd").hidden || !window.Plotly) return;
  $$(".chart").forEach((n) => { if (n.offsetParent) Plotly.Plots.resize(n); });
});

/* ---------------- roast ---------------- */

$$("[data-tone]").forEach((b) => b.addEventListener("click", () => {
  state.tone = b.dataset.tone;
  $$("[data-tone]").forEach((x) => x.setAttribute("aria-checked", String(x === b)));
}));

$("#roast-btn").addEventListener("click", async () => {
  const btn = $("#roast-btn");
  btn.disabled = true; btn.textContent = "Sharpening jokes…";
  try {
    const res = await request("/api/roast", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ insights: state.data.insights, tone: state.tone, use_ai: $("#roast-ai").checked }),
    });
    const r = await res.json();
    $("#roast-lines").replaceChildren(...r.roast.split("\n").filter(Boolean).map((t) => el("p", { text: t })));
    $("#roast-compliment").textContent = r.compliment;
    $("#roast-card").hidden = false;
  } catch (err) {
    $("#roast-lines").replaceChildren(el("p", { text: err.message }));
    $("#roast-compliment").textContent = "";
    $("#roast-card").hidden = false;
  } finally {
    btn.disabled = false; btn.textContent = "Roast me again";
  }
});

/* ---------------- navigation + startup ---------------- */

document.addEventListener("click", (e) => {
  const target = e.target.closest("[data-go]");
  if (target) go(target.dataset.go);
});

(async function init() {
  try {
    const res = await fetch("/api/health");
    const h = await res.json();
    $("#ai-toggle").hidden = !h.ai_available;
    $("#roast-ai-toggle").hidden = !h.ai_available;
  } catch { /* offline preview: the AI toggles just stay hidden */ }
})();
