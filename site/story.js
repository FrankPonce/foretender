// Foretender story: scroll-driven scenes on a 1600x900 stage (engine from the Yövuoro site).
// Every number on the page is copied from data/out/*.csv via WRITEUP.md; nothing is computed here.
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;

function countUp(span, on) {
  const tgt = parseFloat(span.dataset.count), dec = +(span.dataset.dec || 0);
  cancelAnimationFrame(span._raf);
  const fmt = (v) => Number(v.toFixed(dec)).toLocaleString("en-US", { minimumFractionDigits: dec, maximumFractionDigits: dec });
  if (!on) { span.textContent = fmt(0); return; }
  if (reduce || window.__frozen) { span.textContent = fmt(tgt); return; }
  const t0 = performance.now(), dur = 1300;
  const tick = (t) => { const p = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - p, 3); span.textContent = fmt(tgt * e); if (p < 1) span._raf = requestAnimationFrame(tick); };
  span._raf = requestAnimationFrame(tick);
}


// ------------------------------------------------------------------ dot field in the model diagram
{ const d = $("#dots"); if (d) for (let i = 0; i < 192; i++) { const e = document.createElement("i"); if ([37, 90, 141].includes(i)) e.className = "h"; d.appendChild(e); } }

// ------------------------------------------------------------------ waffles: n cells, k highlighted, c columns
$$("[data-waffle]").forEach((w) => {
  const [n, k, c] = w.dataset.waffle.split(",").map(Number);
  w.style.gridTemplateColumns = `repeat(${c}, auto)`;
  w.style.justifyContent = "start";
  const small = w.classList.contains("small");
  const miss = new Set();
  if (small) { let seed = 7; while (miss.size < n - k) { seed = (seed * 9301 + 49297) % 233280; miss.add(Math.floor((seed / 233280) * n)); } }
  for (let i = 0; i < n; i++) { const d = document.createElement("i"); if (small && miss.has(i)) d.classList.add("miss"); w.appendChild(d); }
  w._k = k; w._small = small;
});
const fillWaffle = (w, on) => {
  [...w.children].forEach((d, i) => {
    const isMiss = d.classList.contains("miss");
    d.style.transitionDelay = on && !window.__frozen ? `${Math.min(1200, i * (w._small ? 0.6 : 12))}ms` : "0ms";
    d.classList.toggle("on", on && (w._small ? !isMiss : i < w._k));
    d.classList.toggle("on2", on && isMiss);
  });
};

// ------------------------------------------------------------------ horizontal timeline: vertical scroll drives scenes and steps
const scenes = $$(".scene");
{ let n = 0; for (const sc of scenes) { const b = sc.querySelector(".tag b"); if (!b || sc.id === "title") continue; b.textContent = String(++n).padStart(2, "0"); } }
const stages = $$(".stage");
function fit() {
  const w = document.documentElement.clientWidth, s = Math.min(w / 1600, (innerHeight - 40) / 900);
  stages.forEach((st) => (st.style.transform = `translate(-50%, -52%) scale(${s})`));
}
const STEP_VH = 70, SCENE_VH = 60;                 // scroll distance per step and per scene change
let starts = [], total = 0;
function layout() {
  starts = []; total = 0;
  scenes.forEach((sc) => { starts.push(total); total += (SCENE_VH + +sc.dataset.steps * STEP_VH) * innerHeight / 100; });
  $("#scroller").style.height = `${total + innerHeight}px`;
  fit();
}
addEventListener("resize", () => { layout(); update(); });
layout();

const ribbon = $("#ribbon"), rline = $(".rline", ribbon), rfill = $("#rfill");
const stops = scenes.map((sc, i) => {
  const a = document.createElement("a");
  a.className = "rstop"; a.href = `#${sc.id}`;
  a.style.left = `${(i / (scenes.length - 1)) * 100}%`;
  a.innerHTML = `<i></i><span>${sc.dataset.label || sc.id}</span>`;
  a.addEventListener("click", (e) => { e.preventDefault(); scrollTo({ top: starts[i] + 2, behavior: reduce ? "auto" : "smooth" }); });
  rline.appendChild(a);
  return a;
});

const hooks = {};
const state = new Map();
function apply(sc, step) {
  $$("[data-s]", sc).forEach((e) => {
    const on = step >= +e.dataset.s && (e.dataset.out === undefined || step < +e.dataset.out);
    if (e.dataset.count !== undefined) { if (on !== !!e._on) countUp(e, on); e._on = on; }
    else if (e.dataset.waffle) { if (on !== !!e._on) fillWaffle(e, on); e._on = on; }
    else e.classList.toggle("in", on);
  });
  hooks[sc.id]?.(step);
}
let cur = -1;
function update() {
  if (window.__frozen) return;
  const y = scrollY;
  let i = starts.length - 1;
  while (i > 0 && y < starts[i]) i--;
  const sc = scenes[i], n = +sc.dataset.steps;
  const local = (y - starts[i]) / (innerHeight / 100);
  const step = Math.min(n - 1, Math.max(0, Math.floor((local - SCENE_VH * 0.25) / STEP_VH)));
  if (i !== cur) {
    cur = i;
    $("#hrow").style.transform = `translateX(${-i * 100}vw)`;
    document.body.classList.toggle("dark", sc.classList.contains("dark"));
    scenes.forEach((o, k) => { if (k !== i) { const st = k < i ? +o.dataset.steps - 1 : -1; state.set(o, st); apply(o, st); } });
  }
  if (state.get(sc) !== step) { state.set(sc, step); apply(sc, step); }
  rfill.style.width = `${Math.min(1, y / Math.max(1, total - 1)) * 100}%`;
  stops.forEach((a, k) => { a.classList.toggle("on", k === i); a.classList.toggle("done", k <= i); });
}
addEventListener("scroll", () => requestAnimationFrame(update), { passive: true });

// ------------------------------------------------------------------ the tuning dial (data/out/dial.csv)
const DIAL = [
  { name: "Every rule, including PINs", alerts: 124748, prec: 35.1, caught: 26241, share: 8.9, warn: 49,
    knob: "Widest net. About two false alerts for every right one, and it catches the most re-tenders." },
  { name: "Rules R1–R4, no PINs", alerts: 107765, prec: 32.5, caught: 22689, share: 7.7, warn: 56,
    knob: "What PIN feeds never show: 22,689 re-tenders caught from contract ends, declared dates, failed lots and modifications." },
  { name: "Contract end dates only", alerts: 36164, prec: 26.9, caught: 7876, share: 2.7, warn: 91,
    knob: "The classic signal: the longest warning (three months), but the least precise on its own." },
  { name: "Contract end, no renewal stated", alerts: 31387, prec: 29.0, caught: 7341, share: 2.5, warn: 88,
    knob: "Drop alerts whose award still allows renewals: fewer false alerts at almost no cost in recall." },
  { name: "90% rule list", alerts: 2129, prec: 91.2, caught: 748, share: 0.25, warn: 32,
    knob: "Only buyers whose earlier alerts came true on time. Nine in ten right; recall drops to a sliver." },
  { name: "95% rule list", alerts: 1300, prec: 93.7, caught: 328, share: 0.11, warn: 34,
    knob: "Chosen at 95% on 2018–2025 data, 93.7% on new data. A bid team can staff against this list." },
];
(function dial() {
  const inp = $("#dialr"), ticks = $$("#dticks span");
  const fmt = (v, d = 0) => Number(v).toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
  const show = (i) => {
    const d = DIAL[i];
    $("#d-name").textContent = `${i + 1}. ${d.name}`;
    $("#d-alerts").textContent = fmt(d.alerts);
    $("#d-prec").textContent = `${fmt(d.prec, 1)}%`;
    $("#d-false").textContent = fmt(Math.round(d.alerts * (1 - d.prec / 100)));
    $("#d-caught").textContent = fmt(d.caught);
    $("#d-share").textContent = `${d.share < 1 ? fmt(d.share, 2) : fmt(d.share, 1)}% of all re-tenders`;
    $("#d-warn").textContent = `${d.warn} days`;
    $("#d-knob").textContent = d.knob;
    ticks.forEach((t, k) => t.classList.toggle("on", k === i));
  };
  inp.addEventListener("input", () => show(+inp.value));
  ticks.forEach((t, k) => t.addEventListener("click", () => { inp.value = k; show(k); }));
  show(+inp.value);
  hooks.dial = (s) => { if (s >= 1 && !inp._touched) { inp.value = s === 1 ? 1 : 5; show(+inp.value); } };
  inp.addEventListener("pointerdown", () => (inp._touched = true));
})();

// ------------------------------------------------------------------ keyboard: step like slides
function stepTargets() {
  const out = [];
  scenes.forEach((sc, i) => { const n = +sc.dataset.steps; for (let k = 0; k < n; k++) out.push(Math.round(starts[i] + (SCENE_VH * 0.25 + (k + 0.5) * STEP_VH) * innerHeight / 100)); });
  return out;
}
addEventListener("keydown", (e) => {
  if (e.target.tagName === "INPUT") return;
  const fwd = ["ArrowRight", "ArrowDown", "PageDown", " "].includes(e.key), bwd = ["ArrowLeft", "ArrowUp", "PageUp"].includes(e.key);
  if (!fwd && !bwd) return;
  e.preventDefault();
  const tg = stepTargets(), y = scrollY;
  const next = fwd ? tg.find((v) => v > y + 4) : [...tg].reverse().find((v) => v < y - 4);
  if (next !== undefined) scrollTo({ top: next, behavior: reduce ? "auto" : "smooth" });
});
update();

// ?at=<scene>:<step> renders one step statically (screenshots / PDF export)
{
  const at = new URLSearchParams(location.search).get("at");
  if (at) {
    const [id, k] = at.split(":"), sc = document.getElementById(id);
    if (sc) {
      const i = scenes.indexOf(sc), step = Math.min(+k, +sc.dataset.steps - 1);
      window.__frozen = true; document.body.classList.add("frozen");
      $("#hrow").style.transition = "none";
      $("#hrow").style.transform = `translateX(${-i * 100}vw)`;
      document.querySelectorAll(".r, .bfill").forEach((e) => (e.style.transition = "none"));
      scenes.forEach((o, j) => apply(o, j < i ? +o.dataset.steps - 1 : j === i ? step : -1));
      $$("[data-count]", sc).forEach((e) => { if (e.classList.contains("in") || +e.dataset.s <= step) e.textContent = Number(parseFloat(e.dataset.count).toFixed(+(e.dataset.dec || 0))).toLocaleString("en-US", { minimumFractionDigits: +(e.dataset.dec || 0) }); });
      if (id === "dial") { $("#dialr").value = 1; $("#dialr").dispatchEvent(new Event("input")); }
      document.body.classList.toggle("dark", sc.classList.contains("dark"));
      stops.forEach((a, k2) => { a.classList.toggle("on", k2 === i); a.classList.toggle("done", k2 <= i); });
      rfill.style.width = `${(i / (scenes.length - 1)) * 100}%`;
    }
  }
}
