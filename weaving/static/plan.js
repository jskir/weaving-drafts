"use strict";

// The planning form and its results; the arithmetic is in plan.py.
const planForm = $("plan");
const STORE = "weaving-plan";
// What one imperial unit of each field is in metric.
const TO_METRIC = {
  sett: 1 / 2.54, ppi: 1 / 2.54, hem_ppi: 1 / 2.54, reed: 10 / 2.54,
  width: 2.54, length: 2.54, hem: 2.54, fringe: 2.54,
  loom_back: 2.54, loom_front: 2.54, sample_length: 2.54,
  warp_cone: 0.9144, weft_cone: 0.9144, hem_cone: 0.9144,
};
let units = "imperial";
let latest = 0;

const fields = () => [...planForm.elements].filter((field) => field.name);

/** Cell height over cell width for the drawdown, or 1 when not asked for. */
function proportion() {
  const value = (name) => Number(planForm.elements[name].value);
  // Draw-in packs the ends closer than they were in the reed.
  const ratio = value("sett") * (1 + value("drawin") / 100) / value("ppi");
  return $("proportions").checked && ratio > 0 ? Math.min(4, Math.max(0.25, ratio)) : 1;
}

function settings() {
  const result = {};
  for (const field of fields()) {
    if (field.type === "checkbox") result[field.name] = field.checked;
    else if (field.type !== "number") result[field.name] = field.value;
    else if (field.value !== "") result[field.name] = Number(field.value);
  }
  return result;
}

function showRelevant() {
  const value = (name) => {
    const field = planForm.elements[name];
    if (field.type !== "checkbox") return field.value;
    return field.checked ? "on" : "off";
  };
  for (const label of planForm.querySelectorAll("[data-when]")) {
    label.hidden = !label.dataset.when.split(" ").every((rule) => {
      const [name, wanted] = rule.split("=");
      return value(name) === wanted;
    });
  }
  const metric = units === "metric";
  for (const span of planForm.querySelectorAll(".short")) span.textContent = metric ? "cm" : "in";
  for (const span of planForm.querySelectorAll(".long")) span.textContent = metric ? "m" : "yd";
  planForm.querySelector(".reed-unit").textContent = metric ? "10 cm" : "in";
}

function changeUnits() {
  const next = planForm.elements.units.value;
  if (next === units) return;
  for (const field of fields()) {
    const factor = TO_METRIC[field.name];
    if (!factor || field.value === "") continue;
    const before = field.value;
    // Switching straight back restores the exact number, not a rounded round trip.
    if (before === field.dataset.converted) {
      field.value = field.dataset.original;
    } else {
      const value = Number(before) * (next === "metric" ? factor : 1 / factor);
      field.value = Math.round(value * 100) / 100;
    }
    field.dataset.original = before;
    field.dataset.converted = field.value;
  }
  units = next;
}

function element(tag, text) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  return node;
}

function showPlan(r) {
  const metric = r.units === "metric";
  const short = metric ? "cm" : "in";
  const long = metric ? "m" : "yd";
  const round = (n) => Math.round(n * 10) / 10;
  const up = (n) => Math.ceil(n - 1e-9);
  const size = ([w, l]) => `${round(w)} × ${round(l)} ${short}`;
  const lines = [
    `${r.ends} ends (${r.total_ends} to warp) and ${r.picks} picks per item.`,
    `Width in reed ${round(r.reed_width)} ${short}. Each item is ${size(r.woven)} on the loom, `
      + `about ${size(r.washed)} after washing (not counting hems or fringe).`,
    `Wind a warp ${round(r.warp_length)} ${long} long.`,
  ];
  if (r.sleying) {
    const { pattern, dents, exact } = r.sleying;
    const each = pattern.length === 1 ? `${pattern[0]} in every dent`
      : `repeat ${pattern.join(", ")} across the dents (0 = leave empty)`;
    lines.push(`Sleying: ${each}; ${dents} dents in all${exact ? "" : " (approximate)"}.`);
  }
  const table = element("table");
  const row = (cells, tag = "td", color = null) => {
    const tr = element("tr");
    cells.forEach((value, i) => {
      const cell = element(tag, value);
      if (i === 0 && color) {
        const swatch = element("span");
        swatch.className = "swatch";
        swatch.style.background = color;
        cell.prepend(swatch);
      }
      tr.append(cell);
    });
    table.append(tr);
  };
  row(["Yarn", "Ends", `Amount (${long})`, "Cones or skeins"], "th");
  const yarn = (name, y) =>
    row([name, y.ends ?? "", up(y.amount), y.cones ?? "—"], "td", y.color);
  for (const y of r.warp) yarn(`Warp ${y.color}`, y);
  for (const y of r.weft) yarn(`Weft ${y.color}`, y);
  if (r.hem_yarn) yarn("Hem weft", r.hem_yarn);
  if (r.cut_yarn) row(["Cut-line weft (contrast)", "", up(r.cut_yarn), "—"]);
  $("results").replaceChildren(
    ...lines.map((line) => element("p", line)),
    table,
    ...r.notes.map((note) => element("p", note)),
  );
}

/** Recalculate, keeping only the newest answer. */
async function updatePlan() {
  if (!$("planner").open || !state) return;
  const mine = ++latest;
  try {
    const response = await fetch("/api/plan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(settings()),
    });
    const data = await response.json();
    if (mine !== latest) return;
    if (!response.ok) throw new Error(data.detail || response.statusText);
    showPlan(data);
  } catch (error) {
    if (mine === latest) $("results").replaceChildren(element("p", error.message));
  }
}

function remember() {
  const values = Object.fromEntries(fields().map(
    (field) => [field.name, field.type === "checkbox" ? field.checked : field.value]));
  values.proportions = $("proportions").checked;
  localStorage.setItem(STORE, JSON.stringify(values));
}

function recall() {
  let saved = null;
  try {
    saved = JSON.parse(localStorage.getItem(STORE));
  } catch {
    return;  // a damaged entry just means starting from the defaults
  }
  if (!saved) return;
  for (const field of fields()) {
    if (!(field.name in saved)) continue;
    if (field.type === "checkbox") field.checked = saved[field.name];
    else field.value = saved[field.name];
  }
  units = planForm.elements.units.value;
  $("proportions").checked = saved.proportions;
}

planForm.addEventListener("input", () => {
  changeUnits();
  showRelevant();
  remember();
  updatePlan();
  if (state) draw();
});
planForm.addEventListener("submit", (event) => event.preventDefault());
$("planner").addEventListener("toggle", updatePlan);
document.addEventListener("draftchange", updatePlan);
recall();
showRelevant();
