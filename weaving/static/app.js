"use strict";

// Drawing and input only; every change to the draft goes through the server.
const CELL = 18;
const GAP = 8;
const $ = (id) => document.getElementById(id);
const canvas = $("draft");
let state = null;
let queue = Promise.resolve();

function request(path, body) {
  // Requests run one at a time so quick clicks are applied in order.
  queue = queue.then(async () => {
    try {
      const options = body === undefined ? {} : {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(typeof body === "function" ? body() : body),
      };
      const response = await fetch(path, options);
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || response.statusText);
      state = data;
      $("status").textContent = "";
      $("notes").textContent = (data.notes || []).join(" ");
      syncControls();
      draw();
    } catch (error) {
      $("status").textContent = error.message;
    }
  });
  return queue;
}

// params may be a function, so that toggles read the state left by earlier clicks.
const run = (name, params) => request(`/api/operations/${name}`, params);
const undo = () => request("/api/undo", {});

function layout() {
  const d = state.draft;
  const ends = d.threading.length;
  const picks = d.treadling.length;
  const warpY = CELL;
  const threadingY = warpY + CELL + GAP;
  const bodyY = threadingY + d.shafts * CELL + GAP;
  const sideX = ends * CELL + GAP;
  const weftX = sideX + d.treadles * CELL + GAP;
  const numberX = weftX + CELL;
  return {
    ends, picks, warpY, threadingY, bodyY, sideX, weftX, numberX,
    width: numberX + 2 * CELL,
    height: bodyY + picks * CELL,
  };
}

function draw() {
  const d = state.draft;
  const L = layout();
  const scale = window.devicePixelRatio || 1;
  // End 1, the tie-up and the treadling are on the right, so keep that edge in view.
  const scroller = canvas.parentElement.parentElement;
  const sheet = $("sheet");
  const fromRight = sheet.style.width
    ? scroller.scrollWidth - scroller.clientWidth - scroller.scrollLeft
    : 0;
  const resized = sheet.style.width !== `${L.width + 1}px`
    || sheet.style.height !== `${L.height + 1}px`;
  if (resized) {
    sheet.style.width = `${L.width + 1}px`;
    sheet.style.height = `${L.height + 1}px`;
    // Shrink the canvas first so that it cannot hold the scroll area open.
    canvas.style.width = canvas.style.height = "0";
    scroller.scrollLeft = scroller.scrollWidth - scroller.clientWidth - fromRight;
  }
  const viewWidth = Math.min(scroller.clientWidth, L.width + 1);
  const viewHeight = Math.min(scroller.clientHeight, L.height + 1);
  const left = scroller.scrollLeft;
  const top = scroller.scrollTop;
  canvas.width = viewWidth * scale;
  canvas.height = viewHeight * scale;
  canvas.style.width = `${viewWidth}px`;
  canvas.style.height = `${viewHeight}px`;
  const firstEnd = Math.max(1, L.ends - Math.floor((left + viewWidth) / CELL));
  const lastEnd = Math.min(L.ends, L.ends - Math.floor(left / CELL));
  const firstPick = Math.max(1, Math.floor((top - L.bodyY) / CELL) + 1);
  const lastPick = Math.min(L.picks, Math.floor((top + viewHeight - L.bodyY) / CELL) + 1);
  const g = canvas.getContext("2d");
  g.scale(scale, scale);
  g.translate(-left, -top);
  g.font = "10px system-ui, sans-serif";
  g.textAlign = "center";
  g.textBaseline = "middle";

  const cell = (x, y, fill) => {
    g.fillStyle = fill;
    g.fillRect(x, y, CELL, CELL);
    g.strokeStyle = "#999";
    g.strokeRect(x + 0.5, y + 0.5, CELL, CELL);
  };
  const text = (value, x, y) => {
    g.fillStyle = "#333";
    g.fillText(value, x + CELL / 2, y + CELL / 2);
  };
  const endX = (end) => (L.ends - end) * CELL;
  const shaftY = (shaft) => L.threadingY + (d.shafts - shaft) * CELL;
  const pickY = (pick) => L.bodyY + (pick - 1) * CELL;

  const axis = $("axis").value;
  const first = Number($("first").value);
  const last = Number($("last").value);
  const selected = (name, n) => axis === name && n >= first && n <= last;

  for (let end = firstEnd; end <= lastEnd; end++) {
    const x = endX(end);
    if (selected("threading", end)) {
      g.fillStyle = "#ffd54f";
      g.fillRect(x, 0, CELL, CELL);
    }
    // Three-digit numbers are too wide to label every column.
    if (end < 100 || end % 2 === 0) text(end, x, 0);
    cell(x, L.warpY, d.warp_colors[end - 1]);
    for (let shaft = 1; shaft <= d.shafts; shaft++) {
      cell(x, shaftY(shaft), d.threading[end - 1] === shaft ? "#222" : "#fff");
    }
  }

  for (let t = 1; t <= d.treadles; t++) {
    const x = L.sideX + (t - 1) * CELL;
    text(t, x, L.warpY);
    for (let shaft = 1; shaft <= d.shafts; shaft++) {
      cell(x, shaftY(shaft), d.tieup[t - 1].includes(shaft) ? "#222" : "#fff");
    }
  }
  for (let shaft = 1; shaft <= d.shafts; shaft++) text(shaft, L.weftX, shaftY(shaft));

  for (let pick = firstPick; pick <= lastPick; pick++) {
    const y = pickY(pick);
    const row = state.treadle_rows[d.treadling[pick - 1] - 1];
    for (let end = firstEnd; end <= lastEnd; end++) {
      const up = row ? row[end - 1] : null;
      const fill = up === null ? "#ddd" : up ? d.warp_colors[end - 1] : d.weft_colors[pick - 1];
      cell(endX(end), y, fill);
    }
    for (let t = 1; t <= d.treadles; t++) {
      cell(L.sideX + (t - 1) * CELL, y, d.treadling[pick - 1] === t ? "#222" : "#fff");
    }
    cell(L.weftX, y, d.weft_colors[pick - 1]);
    if (selected("treadling", pick)) {
      g.fillStyle = "#ffd54f";
      g.fillRect(L.numberX + 2, y, 2 * CELL - 2, CELL);
    }
    text(pick, L.numberX + CELL / 2, y);
  }
}

function onClick(event) {
  if (!state) return;
  const d = state.draft;
  const L = layout();
  const box = canvas.getBoundingClientRect();
  const x = event.clientX - box.left + canvas.parentElement.parentElement.scrollLeft;
  const y = event.clientY - box.top + canvas.parentElement.parentElement.scrollTop;
  const color = $("color").value;

  const end = x >= 0 && x < L.ends * CELL ? L.ends - Math.floor(x / CELL) : null;
  const inSide = x >= L.sideX && x < L.sideX + d.treadles * CELL;
  const treadle = inSide ? Math.floor((x - L.sideX) / CELL) + 1 : null;
  const inThreading = y >= L.threadingY && y < L.threadingY + d.shafts * CELL;
  const shaft = inThreading ? d.shafts - Math.floor((y - L.threadingY) / CELL) : null;
  const pick = y >= L.bodyY && y < L.height ? Math.floor((y - L.bodyY) / CELL) + 1 : null;

  if (end && y < CELL) {
    select("threading", end, event.shiftKey);
  } else if (end && y >= L.warpY && y < L.warpY + CELL) {
    run("set_color", { axis: "threading", first: end, last: end, color });
  } else if (end && shaft) {
    run("set_end", () => ({ end, shaft: state.draft.threading[end - 1] === shaft ? null : shaft }));
  } else if (treadle && shaft) {
    run("set_tieup", () => (
      { treadle, shaft, raised: !state.draft.tieup[treadle - 1].includes(shaft) }));
  } else if (treadle && pick) {
    run("set_pick", () => (
      { pick, treadle: state.draft.treadling[pick - 1] === treadle ? null : treadle }));
  } else if (pick && x >= L.weftX && x < L.weftX + CELL) {
    run("set_color", { axis: "treadling", first: pick, last: pick, color });
  } else if (pick && x >= L.numberX) {
    select("treadling", pick, event.shiftKey);
  }
}

let anchor = 1;

function select(axis, n, extend) {
  if (!extend || $("axis").value !== axis) anchor = n;
  $("axis").value = axis;
  $("first").value = Math.min(anchor, n);
  $("last").value = Math.max(anchor, n);
  draw();
}

function syncControls() {
  const d = state.draft;
  const fields = $("size").elements;
  fields.shafts.value = d.shafts;
  fields.treadles.value = d.treadles;
  fields.ends.value = d.threading.length;
  fields.picks.value = d.treadling.length;
  $("undo").disabled = !state.can_undo;
}

function selection() {
  return {
    axis: $("axis").value,
    first: Number($("first").value),
    last: Number($("last").value),
  };
}

async function openFile(file) {
  const text = await file.text();
  let opened = false;
  await request("/api/wif", () => {
    opened = true;
    return { text };
  });
  // Keep the old name if the file was refused.
  if (opened && !$("status").textContent) {
    $("filename").value = file.name.replace(/\.wif$/i, "");
  }
}

function saveFile() {
  // Queued so that the file includes any edit still in flight.
  queue = queue.then(async () => {
    try {
      const response = await fetch("/api/wif");
      if (!response.ok) throw new Error(response.statusText);
      const link = document.createElement("a");
      link.href = URL.createObjectURL(await response.blob());
      link.download = `${$("filename").value.trim() || "draft"}.wif`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    } catch (error) {
      $("status").textContent = error.message;
    }
  });
}

$("open").addEventListener("click", () => $("file").click());
$("file").addEventListener("change", (event) => {
  const [file] = event.target.files;
  event.target.value = "";  // so the same file can be chosen again
  if (file) openFile(file);
});
$("save").addEventListener("click", saveFile);
canvas.addEventListener("click", onClick);
const redraw = () => requestAnimationFrame(() => state && draw());
canvas.parentElement.parentElement.addEventListener("scroll", redraw);
window.addEventListener("resize", redraw);
$("undo").addEventListener("click", undo);
$("new").addEventListener("click", () => run("new", {}));
$("size").addEventListener("submit", (event) => {
  event.preventDefault();
  const values = [...new FormData(event.target)].map(([key, value]) => [key, Number(value)]);
  run("resize", Object.fromEntries(values));
});
$("repeat").addEventListener("click", () =>
  run("repeat", { ...selection(), copies: Number($("copies").value) }));
$("mirror-point").addEventListener("click", () =>
  run("mirror", { ...selection(), double_turn: false }));
$("mirror-full").addEventListener("click", () =>
  run("mirror", { ...selection(), double_turn: true }));
$("reverse").addEventListener("click", () => run("reverse", selection()));
$("paint").addEventListener("click", () =>
  run("set_color", { ...selection(), color: $("color").value }));
for (const id of ["axis", "first", "last"]) {
  $(id).addEventListener("input", () => {
    anchor = Number($("first").value);
    if (state) draw();
  });
}
document.addEventListener("keydown", (event) => {
  const typing = event.target.matches("input[type=number], #filename");
  const isUndo = (event.ctrlKey || event.metaKey) && !event.shiftKey
    && event.key.toLowerCase() === "z";
  if (isUndo && !typing) {
    event.preventDefault();
    undo();
  }
});

request("/api/draft");
