"use strict";

// Drawing and input only; every change to the draft goes through the server.
const FULL_CELL = 18;
const EDIT_CELL = 8;  // smaller cells are too fiddly to click
const GRID_CELL = 6;  // smaller cells have no grid lines
const GAP = 8;
let CELL = FULL_CELL;  // current cell size, set by the zoom menu
let PICK = FULL_CELL;  // height of a pick row, which differs in true proportions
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
      document.dispatchEvent(new Event("draftchange"));
    } catch (error) {
      $("status").textContent = error.message;
    }
  });
  return queue;
}

// params may be a function, so that toggles read the state left by earlier clicks.
const run = (name, params) => request(`/api/operations/${name}`, params);
const undo = () => request("/api/undo", {});
const redo = () => request("/api/redo", {});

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
    height: bodyY + picks * PICK,
  };
}

/** The largest cell, up to full size, at which the whole draft is visible. */
function fitCell(d, scroller) {
  const across = d.threading.length + d.treadles + 3;
  const down = d.treadling.length * proportion() + d.shafts + 2;
  const width = scroller.clientWidth - 2 * GAP - 2;
  const height = Math.floor(window.innerHeight * 0.75) - 2 * GAP - 2;
  return Math.min(FULL_CELL, width / across, height / down);
}

/**
 * Where the pinned parts are: threading and tie-up stay at the top, treadling and
 * tie-up at the right. A part too big for half the view scrolls with everything else.
 */
function panes(L, scroller) {
  const viewWidth = Math.min(scroller.clientWidth, L.width + 1);
  const viewHeight = Math.min(scroller.clientHeight, L.height + 1);
  const left = scroller.scrollLeft;
  const top = scroller.scrollTop;
  const sideStart = L.sideX - GAP;  // in draft coordinates, like L
  const pinSide = L.width - sideStart < viewWidth / 2;
  const pinTop = L.bodyY < viewHeight / 2;
  // How far the side and top parts are shifted from draft to view coordinates.
  const sideLeft = pinSide ? L.width + 1 - viewWidth : left;
  return {
    viewWidth, viewHeight, left, top, sideLeft,
    headTop: pinTop ? 0 : top,
    sideFrom: sideStart - sideLeft,  // view x where the side part begins
  };
}

/** One pixel per thread, scaled down with smoothing: far faster than drawing cells. */
function drawCloth(g, d, ends, picks, x, y) {
  if (ends[1] < ends[0] || picks[1] < picks[0]) return;
  const image = new ImageData(ends[1] - ends[0] + 1, picks[1] - picks[0] + 1);
  const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
  const warp = d.warp_colors.map(rgb);
  const weft = d.weft_colors.map(rgb);
  let at = 0;
  for (let pick = picks[0]; pick <= picks[1]; pick++) {
    const row = state.treadle_rows[d.treadling[pick - 1] - 1];
    for (let end = ends[1]; end >= ends[0]; end--) {
      const up = row ? row[end - 1] : null;
      const color = up === null ? [221, 221, 221] : up ? warp[end - 1] : weft[pick - 1];
      image.data.set([...color, 255], at);
      at += 4;
    }
  }
  const source = document.createElement("canvas");
  source.width = image.width;
  source.height = image.height;
  source.getContext("2d").putImageData(image, 0, 0);
  g.imageSmoothingQuality = "high";
  g.drawImage(source, x, y, image.width * CELL, image.height * PICK);
}

function draw() {
  const d = state.draft;
  const scroller = canvas.parentElement.parentElement;
  const zoom = $("zoom").value;
  CELL = zoom === "fit" ? fitCell(d, scroller) : Number(zoom);
  PICK = CELL * proportion();
  const L = layout();
  const scale = window.devicePixelRatio || 1;
  // End 1, the tie-up and the treadling are on the right, so keep that edge in view.
  const sheet = $("sheet");
  const fromRight = sheet.dataset.size
    ? scroller.scrollWidth - scroller.clientWidth - scroller.scrollLeft
    : 0;
  const size = `${L.width}x${L.height}`;
  if (sheet.dataset.size !== size) {
    sheet.dataset.size = size;
    sheet.style.width = `${L.width + 1}px`;
    sheet.style.height = `${L.height + 1}px`;
    // Shrink the canvas first so that it cannot hold the scroll area open.
    canvas.style.width = canvas.style.height = "0";
    scroller.scrollLeft = scroller.scrollWidth - scroller.clientWidth - fromRight;
  }
  const { viewWidth, viewHeight, left, top, sideLeft, headTop, sideFrom } = panes(L, scroller);
  canvas.width = viewWidth * scale;
  canvas.height = viewHeight * scale;
  canvas.style.width = `${viewWidth}px`;
  canvas.style.height = `${viewHeight}px`;
  const firstEnd = Math.max(1, L.ends - Math.floor((left + viewWidth) / CELL));
  const lastEnd = Math.min(L.ends, L.ends - Math.floor(left / CELL));
  const firstPick = Math.max(1, Math.floor((top - L.bodyY) / PICK) + 1);
  const lastPick = Math.min(L.picks, Math.floor((top + viewHeight - L.bodyY) / PICK) + 1);
  const g = canvas.getContext("2d");
  g.scale(scale, scale);
  g.font = "10px system-ui, sans-serif";
  g.textAlign = "center";
  g.textBaseline = "middle";
  // Draw in draft coordinates, shifted by how far that part has scrolled.
  const shift = (x, y) => g.setTransform(scale, 0, 0, scale, -x * scale, -y * scale);
  const cover = (x, y, width, height) => {
    shift(0, 0);
    g.fillStyle = "#fff";
    g.fillRect(x, y, width, height);
  };

  const grid = Math.min(CELL, PICK) >= GRID_CELL;
  const cell = (x, y, fill, height = CELL) => {
    if (!grid && fill === "#fff") return;
    g.fillStyle = fill;
    g.fillRect(x, y, CELL, height);
    if (!grid) return;
    g.strokeStyle = "#999";
    g.strokeRect(x + 0.5, y + 0.5, CELL, height);
  };
  const text = (value, x, y, height = CELL) => {
    if (CELL < 12) return;
    g.fillStyle = "#333";
    g.fillText(value, x + CELL / 2, y + height / 2);
  };
  const endX = (end) => (L.ends - end) * CELL;
  const shaftY = (shaft) => L.threadingY + (d.shafts - shaft) * CELL;
  const pickY = (pick) => L.bodyY + (pick - 1) * PICK;

  const axis = $("axis").value;
  const first = Number($("first").value);
  const last = Number($("last").value);
  const selected = (name, n) => axis === name && n >= first && n <= last;

  // Outline the blocks that have no grid lines to show their extent.
  const outline = (x, y, width, height) => {
    if (grid) return;
    g.strokeStyle = "#999";
    g.strokeRect(x, y, width, height);
  };

  // The drawdown first, so that the pinned parts can be painted over it.
  shift(left, top);
  if (!grid) {
    drawCloth(g, d, [firstEnd, lastEnd], [firstPick, lastPick], endX(lastEnd), pickY(firstPick));
  }
  for (let pick = firstPick; grid && pick <= lastPick; pick++) {
    const row = state.treadle_rows[d.treadling[pick - 1] - 1];
    for (let end = firstEnd; end <= lastEnd; end++) {
      const up = row ? row[end - 1] : null;
      const fill = up === null ? "#ddd" : up ? d.warp_colors[end - 1] : d.weft_colors[pick - 1];
      cell(endX(end), pickY(pick), fill, PICK);
    }
  }

  // Treadling, at the right. Start 1px in to keep the drawdown's border.
  cover(sideFrom + 1, 0, viewWidth - sideFrom, viewHeight);
  shift(sideLeft, top);
  outline(L.sideX, L.bodyY, d.treadles * CELL, L.picks * PICK);
  // Short rows cannot each have a number.
  const step = Math.max(1, Math.ceil(10 / PICK));
  for (let pick = firstPick; pick <= lastPick; pick++) {
    const y = pickY(pick);
    for (let t = 1; t <= d.treadles; t++) {
      cell(L.sideX + (t - 1) * CELL, y, d.treadling[pick - 1] === t ? "#222" : "#fff", PICK);
    }
    cell(L.weftX, y, d.weft_colors[pick - 1], PICK);
    if (selected("treadling", pick)) {
      g.fillStyle = "#ffd54f";
      g.fillRect(L.numberX + 2, y, 2 * CELL - 2, PICK);
    }
    if (pick % step === 0) text(pick, L.numberX + CELL / 2, y, PICK);
  }

  // Threading, at the top.
  cover(0, 0, viewWidth, L.bodyY - headTop);
  shift(left, headTop);
  outline(0, L.threadingY, L.ends * CELL, d.shafts * CELL);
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

  // Tie-up, in the corner.
  cover(sideFrom + 1, 0, viewWidth - sideFrom, L.bodyY - headTop);
  shift(sideLeft, headTop);
  outline(L.sideX, L.threadingY, d.treadles * CELL, d.shafts * CELL);
  for (let t = 1; t <= d.treadles; t++) {
    const x = L.sideX + (t - 1) * CELL;
    text(t, x, L.warpY);
    for (let shaft = 1; shaft <= d.shafts; shaft++) {
      cell(x, shaftY(shaft), d.tieup[t - 1].includes(shaft) ? "#222" : "#fff");
    }
  }
  for (let shaft = 1; shaft <= d.shafts; shaft++) text(shaft, L.weftX, shaftY(shaft));
}

function onClick(event) {
  if (!state) return;
  if (CELL < EDIT_CELL) {
    $("notes").textContent = "Zoom in to edit.";
    return;
  }
  const d = state.draft;
  const L = layout();
  const box = canvas.getBoundingClientRect();
  const view = panes(L, canvas.parentElement.parentElement);
  const viewX = event.clientX - box.left;
  const viewY = event.clientY - box.top;
  // Convert to draft coordinates according to which part was clicked.
  const x = viewX + (viewX >= view.sideFrom ? view.sideLeft : view.left);
  const y = viewY + (viewY < L.bodyY - view.headTop ? view.headTop : view.top);
  const color = $("color").value;

  const end = x >= 0 && x < L.ends * CELL ? L.ends - Math.floor(x / CELL) : null;
  const inSide = x >= L.sideX && x < L.sideX + d.treadles * CELL;
  const treadle = inSide ? Math.floor((x - L.sideX) / CELL) + 1 : null;
  const inThreading = y >= L.threadingY && y < L.threadingY + d.shafts * CELL;
  const shaft = inThreading ? d.shafts - Math.floor((y - L.threadingY) / CELL) : null;
  const pick = y >= L.bodyY && y < L.height ? Math.floor((y - L.bodyY) / PICK) + 1 : null;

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
  $("redo").disabled = !state.can_redo;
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
$("zoom").addEventListener("change", () => {
  // Start the new zoom level at end 1 and pick 1.
  delete $("sheet").dataset.size;
  canvas.parentElement.parentElement.scrollTop = 0;
  $("notes").textContent = "";
  if (state) draw();
});
$("undo").addEventListener("click", undo);
$("redo").addEventListener("click", redo);

/** Insert new threads beside the selected run, then select them. */
async function insert(after) {
  const { axis, first, last } = selection();
  const at = after ? last + 1 : first;
  const count = Number($("count").value);
  await run("insert", { axis, at, count, color: $("color").value });
  if ($("status").textContent) return;
  $("first").value = anchor = at;
  $("last").value = at + count - 1;
  draw();
}

$("insert-before").addEventListener("click", () => insert(false));
$("insert-after").addEventListener("click", () => insert(true));
$("delete").addEventListener("click", () => run("delete", selection()));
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
  const key = event.key.toLowerCase();
  if (typing || !(event.ctrlKey || event.metaKey)) return;
  if (key === "z" && !event.shiftKey) {
    event.preventDefault();
    undo();
  } else if (key === "y" || key === "z") {
    event.preventDefault();
    redo();
  }
});

request("/api/draft");
