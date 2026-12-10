"use strict";

const MEASURES = {
  overlap: ["Overlap", "how much ink the two letters share once aligned"],
  contour: ["Stroke path", "how close the centre lines of the strokes run"],
  orientation: ["Stroke direction", "whether strokes run the same way in each region"],
  moments: ["Overall shape", "Hu moments, independent of size and rotation"],
  stroke: ["Pen width", "distribution of stroke thickness"],
};

const $ = (sel, root = document) => root.querySelector(sel);
const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

// ---------------------------------------------------------------- engine

const worker = new Worker("worker.js");
let ready = false;
let nextId = 1;
const pending = new Map();
let onProgress = null;

worker.onmessage = (event) => {
  const msg = event.data;
  if (msg.type === "status") {
    $("#engine-text").textContent = msg.text;
  } else if (msg.type === "ready") {
    ready = true;
    $("#engine").classList.add("is-ready");
    $("#engine-text").textContent = "Ready";
    updateButtons();
  } else if (msg.type === "fatal") {
    $("#engine").classList.add("is-error");
    $("#engine-text").textContent = "The analysis engine could not start: " + msg.message + ". Check the internet connection and reload the page.";
  } else if (msg.type === "progress") {
    if (onProgress) onProgress(msg.done, msg.total);
  } else if (pending.has(msg.id)) {
    const { resolve, reject } = pending.get(msg.id);
    pending.delete(msg.id);
    if (msg.type === "result") resolve(msg.result);
    else reject(new Error(msg.message));
  }
};

function run(request) {
  const id = nextId++;
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    worker.postMessage({ id, ...request });
  });
}

// ---------------------------------------------------------------- helpers

async function fileToEntry(file) {
  const bytes = new Uint8Array(await file.arrayBuffer());
  const name = file.name.replace(/\.[^.]+$/, "");
  const url = URL.createObjectURL(file);
  const img = await loadImage(url);
  return { name, bytes, url, img };
}

async function urlToEntry(url, name) {
  const res = await fetch(url);
  if (!res.ok) throw new Error("Could not load " + url);
  const blob = await res.blob();
  return fileToEntry(new File([blob], name + ".png", { type: blob.type }));
}

function loadImage(url) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error("This file is not an image the browser can open."));
    img.src = url;
  });
}

function pct(v) {
  return Math.round(v * 100);
}

function download(a, content, type) {
  const blob = content instanceof Blob ? content : new Blob([content], { type });
  a.href = URL.createObjectURL(blob);
}

function showError(where, text) {
  let box = $(".error", where);
  if (!box) {
    box = document.createElement("p");
    box.className = "error";
    box.setAttribute("role", "alert");
    where.appendChild(box);
  }
  box.textContent = text;
  box.hidden = !text;
}

function weightsFrom(container) {
  const w = {};
  $$("input[type=range]", container).forEach((input) => { w[input.name] = Number(input.value); });
  return w;
}

function buildWeights(container) {
  for (const [key, [label]] of Object.entries(MEASURES)) {
    const row = document.createElement("label");
    row.className = "weight";
    row.innerHTML = `<span>${label}</span><input type="range" name="${key}" min="0" max="3" step="0.5" value="1"><output>1</output>`;
    const input = $("input", row);
    input.addEventListener("input", () => { $("output", row).textContent = input.value; });
    container.appendChild(row);
  }
}

// ---------------------------------------------------------------- tabs

$$(".tabs [role=tab]").forEach((tab) => {
  tab.addEventListener("click", () => selectTab(tab));
  tab.addEventListener("keydown", (e) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    const tabs = $$(".tabs [role=tab]");
    const i = (tabs.indexOf(tab) + (e.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length;
    tabs[i].focus();
    selectTab(tabs[i]);
  });
});

function selectTab(tab) {
  $$(".tabs [role=tab]").forEach((t) => {
    const on = t === tab;
    t.setAttribute("aria-selected", on);
    t.tabIndex = on ? 0 : -1;
    $("#" + t.getAttribute("aria-controls")).hidden = !on;
  });
}

// ---------------------------------------------------------------- two letters

const slots = {};

for (const el of $$(".slot")) {
  const key = el.dataset.slot;
  const slot = { el, key, entry: null, roi: null };
  slots[key] = slot;
  const drop = $(".drop", el);
  const input = $("input", el);
  const canvas = $("canvas", el);

  drop.addEventListener("click", () => { if (!slot.entry) input.click(); });
  drop.addEventListener("keydown", (e) => {
    if ((e.key === "Enter" || e.key === " ") && !slot.entry) { e.preventDefault(); input.click(); }
  });
  $(".replace", el).addEventListener("click", () => input.click());
  input.addEventListener("change", () => { if (input.files[0]) setSlot(slot, input.files[0]); input.value = ""; });
  addDropHandlers(drop, (files) => setSlot(slot, files[0]));
  $(".clear-roi", el).addEventListener("click", () => { slot.roi = null; drawSlot(slot); });
  addRoiHandlers(slot, canvas);
}

function addDropHandlers(el, onFiles) {
  el.addEventListener("dragover", (e) => { e.preventDefault(); el.classList.add("is-over"); });
  el.addEventListener("dragleave", () => el.classList.remove("is-over"));
  el.addEventListener("drop", (e) => {
    e.preventDefault();
    el.classList.remove("is-over");
    const files = Array.from(e.dataTransfer.files).filter((f) => f.type.startsWith("image/"));
    if (files.length) onFiles(files);
  });
}

async function setSlot(slot, fileOrEntry) {
  try {
    slot.entry = fileOrEntry instanceof File ? await fileToEntry(fileOrEntry) : fileOrEntry;
  } catch (err) {
    showError(slot.el, err.message);
    return;
  }
  showError(slot.el, "");
  slot.roi = null;
  slot.el.classList.add("has-image");
  $(".drop-hint", slot.el).hidden = true;
  $("canvas", slot.el).hidden = false;
  $(".slot-tools", slot.el).hidden = false;
  $(".tip", slot.el).hidden = false;
  $(".slot-name", slot.el).textContent = slot.entry.name;
  drawSlot(slot);
  updateButtons();
}

function drawSlot(slot, drag) {
  const canvas = $("canvas", slot.el);
  const img = slot.entry.img;
  const maxW = canvas.parentElement.clientWidth - 2;
  const scale = Math.min(1, maxW / img.naturalWidth, 340 / img.naturalHeight);
  canvas.width = Math.round(img.naturalWidth * scale);
  canvas.height = Math.round(img.naturalHeight * scale);
  canvas.dataset.scale = scale;
  const ctx = canvas.getContext("2d");
  ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
  const r = drag || (slot.roi && slot.roi.map((v) => v * scale));
  if (r) {
    ctx.fillStyle = "rgba(233, 238, 241, 0.72)";
    ctx.fillRect(0, 0, canvas.width, r[1]);
    ctx.fillRect(0, r[1] + r[3], canvas.width, canvas.height - r[1] - r[3]);
    ctx.fillRect(0, r[1], r[0], r[3]);
    ctx.fillRect(r[0] + r[2], r[1], canvas.width - r[0] - r[2], r[3]);
    ctx.strokeStyle = getComputedStyle(slot.el).getPropertyValue("--hand").trim();
    ctx.lineWidth = 2;
    ctx.strokeRect(r[0] + 1, r[1] + 1, r[2] - 2, r[3] - 2);
  }
  $(".clear-roi", slot.el).hidden = !slot.roi;
}

function addRoiHandlers(slot, canvas) {
  let start = null;
  const point = (e) => {
    const b = canvas.getBoundingClientRect();
    return [Math.max(0, Math.min(b.width, e.clientX - b.left)), Math.max(0, Math.min(b.height, e.clientY - b.top))];
  };
  canvas.addEventListener("pointerdown", (e) => {
    start = point(e);
    canvas.setPointerCapture(e.pointerId);
  });
  canvas.addEventListener("pointermove", (e) => {
    if (!start) return;
    const p = point(e);
    drawSlot(slot, [Math.min(start[0], p[0]), Math.min(start[1], p[1]), Math.abs(p[0] - start[0]), Math.abs(p[1] - start[1])]);
  });
  canvas.addEventListener("pointerup", (e) => {
    if (!start) return;
    const p = point(e);
    const s = Number(canvas.dataset.scale);
    const r = [Math.min(start[0], p[0]), Math.min(start[1], p[1]), Math.abs(p[0] - start[0]), Math.abs(p[1] - start[1])];
    start = null;
    slot.roi = r[2] > 6 && r[3] > 6 ? r.map((v) => Math.round(v / s)) : null;
    drawSlot(slot);
  });
}

window.addEventListener("resize", () => Object.values(slots).forEach((s) => s.entry && drawSlot(s)));

buildWeights($("#weights-pair"));

$$("[data-example]").forEach((btn) => btn.addEventListener("click", async () => {
  const [a, b] = btn.dataset.example.split(",");
  await setSlot(slots.a, await urlToEntry(`examples/A/${a}.png`, a));
  await setSlot(slots.b, await urlToEntry(`examples/A/${b}.png`, b));
  if (ready) $("#run-pair").click();
}));

$("#run-pair").addEventListener("click", async () => {
  const btn = $("#run-pair");
  const panel = $("#panel-pair");
  btn.disabled = true;
  btn.textContent = "Comparing";
  showError(panel, "");
  try {
    const res = await run({
      type: "pair",
      a: { name: slots.a.entry.name, bytes: slots.a.entry.bytes, roi: slots.a.roi },
      b: { name: slots.b.entry.name, bytes: slots.b.entry.bytes, roi: slots.b.roi },
      weights: weightsFrom($("#weights-pair")),
      align: $("#align").checked,
    });
    showPair(res);
  } catch (err) {
    showError(panel, "The comparison failed: " + err.message);
  } finally {
    btn.textContent = "Compare letters";
    updateButtons();
  }
});

// Ranges from the validation on synthetic letters (README, Validation):
// same-hand pairs scored 0.62 or more, different-hand pairs 0.51 or less.
function verdict(v) {
  if (v >= 0.62) return "In the range of same-hand pairs in the validation on synthetic letters (62% and above).";
  if (v > 0.51) return "Between the ranges of same-hand and different-hand pairs in the validation: look at the single measures.";
  return "In the range of different-hand pairs in the validation on synthetic letters (51% and below).";
}

function showPair(res) {
  const box = $("#result-pair");
  box.hidden = false;
  $("#score-pair").textContent = pct(res.similarity);
  $("#note-pair").textContent = verdict(res.similarity);
  const list = $("#measures-pair");
  list.innerHTML = "";
  for (const [key, value] of Object.entries(res.scores)) {
    const [label, desc] = MEASURES[key];
    const li = document.createElement("li");
    li.innerHTML = `<span class="m-name">${label}</span><span class="m-bar"><span style="width:${(value * 100).toFixed(1)}%"></span></span><span class="m-val">${pct(value)}</span><span class="m-desc">${desc}</span>`;
    list.appendChild(li);
  }
  $("#figure-pair").src = "data:image/png;base64," + res.figure;
  const base = `${slots.a.entry.name}_vs_${slots.b.entry.name}`;
  const png = $("#dl-pair-png");
  png.href = $("#figure-pair").src;
  png.download = base + ".png";
  const json = $("#dl-pair-json");
  const report = { image1: slots.a.entry.name, image2: slots.b.entry.name, roi1: slots.a.roi, roi2: slots.b.roi,
    similarity: res.similarity, measures: res.scores, alignment: res.alignment };
  download(json, JSON.stringify(report, null, 2), "application/json");
  json.download = base + ".json";
  box.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" });
}

// ---------------------------------------------------------------- set

let setEntries = [];

const dropSet = $("#drop-set");
dropSet.addEventListener("click", (e) => { if (e.target === dropSet || e.target.classList.contains("drop-hint")) $("input", dropSet).click(); });
dropSet.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); $("input", dropSet).click(); } });
$("input", dropSet).addEventListener("change", (e) => { addToSet(Array.from(e.target.files)); e.target.value = ""; });
addDropHandlers(dropSet, addToSet);

async function addToSet(files) {
  const panel = $("#panel-set");
  showError(panel, "");
  for (const f of files) {
    try {
      const entry = await fileToEntry(f);
      let name = entry.name;
      for (let k = 2; setEntries.some((e) => e.name === name); k++) name = `${entry.name}_${k}`;
      entry.name = name;
      setEntries.push(entry);
    } catch (err) {
      showError(panel, `${f.name}: ${err.message}`);
    }
  }
  renderThumbs();
}

function renderThumbs() {
  const ul = $("#thumbs");
  ul.innerHTML = "";
  setEntries.forEach((entry, i) => {
    const li = document.createElement("li");
    li.innerHTML = `<img alt=""><span></span><button class="remove" aria-label="Remove ${entry.name}">×</button>`;
    $("img", li).src = entry.url;
    $("span", li).textContent = entry.name;
    $("button", li).addEventListener("click", () => { setEntries.splice(i, 1); renderThumbs(); });
    ul.appendChild(li);
  });
  $("#clear-set").hidden = setEntries.length === 0;
  updateButtons();
}

$("#clear-set").addEventListener("click", () => { setEntries = []; renderThumbs(); });

$("#example-set").addEventListener("click", async () => {
  const names = [];
  for (let h = 1; h <= 3; h++) for (let s = 1; s <= 4; s++) names.push(`A_hand_${h}_${s}`);
  setEntries = [];
  for (const n of names) setEntries.push(await urlToEntry(`examples/A/${n}.png`, n));
  renderThumbs();
  $("#groups").value = 3;
});

$("#run-set").addEventListener("click", async () => {
  const btn = $("#run-set");
  const panel = $("#panel-set");
  const prog = $("#progress");
  btn.disabled = true;
  showError(panel, "");
  prog.hidden = false;
  $(".bar", prog).style.width = "0%";
  $(".progress-text", prog).textContent = "Preparing " + setEntries.length + " letters";
  onProgress = (done, total) => {
    $(".bar", prog).style.width = (100 * done / total).toFixed(1) + "%";
    $(".progress-text", prog).textContent = `Compared ${done} of ${total} letters with the rest`;
  };
  try {
    const res = await run({
      type: "set",
      items: setEntries.map((e) => ({ name: e.name, bytes: e.bytes })),
      clusters: Number($("#groups").value) || null,
    });
    showSet(res);
  } catch (err) {
    showError(panel, "The comparison failed: " + err.message);
  } finally {
    onProgress = null;
    prog.hidden = true;
    updateButtons();
  }
});

function showSet(res) {
  const box = $("#result-set");
  box.hidden = false;
  const byName = Object.fromEntries(setEntries.map((e) => [e.name, e]));
  const groups = $("#groups-out");
  groups.innerHTML = "";
  if (res.groups) {
    const h = document.createElement("h3");
    h.textContent = res.groups.length === 1 ? "One group" : `${res.groups.length} groups`;
    groups.appendChild(h);
    res.groups.forEach((members, i) => {
      const div = document.createElement("div");
      div.className = "group";
      div.innerHTML = `<p class="group-name">Group ${i + 1}</p><ul></ul>`;
      for (const name of members) {
        const li = document.createElement("li");
        li.innerHTML = `<img alt=""><span></span>`;
        $("img", li).src = byName[name] ? byName[name].url : "";
        $("span", li).textContent = name;
        $("ul", div).appendChild(li);
      }
      groups.appendChild(div);
    });
  } else {
    groups.innerHTML = "<p class=\"hint\">Set the number of groups to split the letters into hands.</p>";
  }
  $("#figure-set").src = "data:image/png;base64," + res.figure;
  $("#dl-set-png").href = $("#figure-set").src;
  download($("#dl-set-matrix"), res.matrix_csv, "text/csv");
  download($("#dl-set-pairs"), res.pairs_csv, "text/csv");
  const tbody = $("#pairs-out tbody");
  tbody.innerHTML = "";
  for (const p of res.top_pairs) {
    const tr = document.createElement("tr");
    tr.innerHTML = "<td></td><td></td><td></td>";
    tr.children[0].textContent = p.a;
    tr.children[1].textContent = p.b;
    tr.children[2].textContent = pct(p.similarity) + "%";
    tbody.appendChild(tr);
  }
  box.scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth", block: "start" });
}

// ---------------------------------------------------------------- common

function updateButtons() {
  const pairBtn = $("#run-pair");
  pairBtn.disabled = !(ready && slots.a.entry && slots.b.entry);
  pairBtn.title = ready ? "" : "The analysis engine is still loading";
  const setBtn = $("#run-set");
  setBtn.disabled = !(ready && setEntries.length >= 2);
  setBtn.textContent = setEntries.length >= 2
    ? `Compare all ${setEntries.length * (setEntries.length - 1) / 2} pairs` : "Compare all pairs";
}

const defs = $("#defs");
for (const [label, desc] of Object.values(MEASURES)) {
  const dt = document.createElement("dt");
  dt.textContent = label;
  const dd = document.createElement("dd");
  dd.textContent = desc.charAt(0).toUpperCase() + desc.slice(1) + ".";
  defs.append(dt, dd);
}
