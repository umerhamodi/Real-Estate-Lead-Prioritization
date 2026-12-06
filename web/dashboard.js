"use strict";
const by = id => document.getElementById(id);
const pct = value => value === null ? "—" : `${(value * 100).toFixed(1)}%`;
const count = value => new Intl.NumberFormat("en").format(value);
let mode = "pso", controller, debounce;
const budget = by("budget"), threshold = by("threshold"), notice = by("load"), link = by("export");
function params() {
  return new URLSearchParams({budget: budget.value, threshold: mode === "pso" ? "pso" : threshold.value});
}
function append(parent, tag, value, className) {
  const node = document.createElement(tag);
  if (value !== undefined) node.textContent = value;
  if (className) node.className = className;
  parent.append(node);
  return node;
}
function compare(data) {
  const root = by("comparison"); root.replaceChildren();
  const max = Math.max(1, Math.abs(data.fixed.simulated_net_value), Math.abs(data.optimized.simulated_net_value));
  for (const [label, result, cls] of [["Fixed 0.50", data.fixed, ""], ["PSO-tuned", data.optimized, "opt"]]) {
    const row = append(root, "div", undefined, "comparison-row");
    const line = append(row, "div", undefined, "bar-label");
    append(line, "span", label); append(line, "span", `${count(result.simulated_net_value)} pts`);
    const bar = append(append(row, "div", undefined, "track"), "div", undefined, `bar ${cls}${result.simulated_net_value < 0 ? " negative" : ""}`);
    bar.style.width = `${100 * Math.abs(result.simulated_net_value) / max}%`;
    append(row, "div", `${result.reviewed} reviews · ${result.conversions_in_queue} conversions · ${pct(result.precision)} precision`, "bar-caption");
  }
  const delta = data.optimized.simulated_net_value - data.fixed.simulated_net_value;
  by("tradeoff").textContent = `At this budget, PSO delivers ${count(Math.abs(delta))} ${delta >= 0 ? "more" : "fewer"} simulated points on the test set. The optimal validation cutoff may not win on new data.`;
}
function render(data) {
  const m = data.selected;
  by("reviewed").textContent = count(m.reviewed);
  by("precision").textContent = pct(m.precision);
  by("recall").textContent = pct(m.recall);
  by("value").textContent = count(m.simulated_net_value);
  by("record-note").textContent = `Of ${data.test_records} held-out leads`;
  by("threshold-value").textContent = data.threshold.toFixed(3);
  if (mode === "pso") threshold.value = data.threshold;
  compare(data);
  const rows = by("queue"); rows.replaceChildren();
  for (const row of data.queue.slice(0, 5)) {
    const tr = append(rows, "tr"); append(tr, "td", row.id);
    append(append(tr, "td"), "span", pct(row.score), "score");
    append(tr, "td", row.views); append(tr, "td", row.visits);
  }
  if (!data.queue.length) { const td = append(append(rows, "tr"), "td", "No leads meet this cutoff."); td.colSpan = 4; }
  notice.classList.remove("error");
  notice.textContent = `${data.mode} policy · ${data.budget_percent}% review cap · 700 train / 250 validation / ${data.test_records} test records`;
  by("metrics").setAttribute("aria-busy", "false");
  link.href = `/api/queue.csv?${params()}`; link.classList.remove("disabled"); link.removeAttribute("aria-disabled");
}
async function update() {
  controller?.abort(); controller = new AbortController();
  const active = controller;
  by("metrics").setAttribute("aria-busy", "true");
  try {
    const response = await fetch(`/api/dashboard?${params()}`, {signal: active.signal});
    if (!response.ok) throw new Error((await response.json()).error || "Unable to load the model.");
    const data = await response.json();
    if (active === controller) render(data);
  } catch (e) {
    if (e.name !== "AbortError") { notice.textContent = e.message; notice.classList.add("error"); by("metrics").setAttribute("aria-busy", "false"); }
  }
}
function schedule() {
  controller?.abort();
  link.classList.add("disabled"); link.setAttribute("aria-disabled", "true");
  by("metrics").setAttribute("aria-busy", "true");
  by("budget-value").textContent = `${budget.value}%`;
  if (mode === "manual") by("threshold-value").textContent = Number(threshold.value).toFixed(3);
  clearTimeout(debounce); debounce = setTimeout(update, 110);
}
link.addEventListener("click", event => { if (link.getAttribute("aria-disabled") === "true") event.preventDefault(); });
budget.addEventListener("input", schedule);
threshold.addEventListener("input", () => { mode = "manual"; schedule(); });
by("pso").addEventListener("click", () => { mode = "pso"; schedule(); });
update();

