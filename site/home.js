const $ = (s, r = document) => r.querySelector(s);
const ted = (n) => `<a href="https://ted.europa.eu/en/notice/-/detail/${n}" target="_blank" rel="noopener">${n}</a>`;
const fmtD = (s) => new Date(s + "T00:00:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

/* ---------- replay ---------- */
const CASES = [
  { img: "img/r/town_es.webp", alt: "A Basque town under the mountains, a red bus at its stop",
    src: "069359-2021", srcDate: "2021-02-10", srcKind: "Contract notice, field “next notices expected”",
    quote: "Año 2026.",
    ctx: "Arrasate-Mondragón (Spain) tendering its urban bus service wrote down when it would tender again.",
    alert: "2025-07-01", buy: "Urban bus passenger transport service, Arrasate-Mondragón",
    win: "1 Jul 2025 to 31 Dec 2026", sig: "Buyer-declared next-notice date",
    pub: "2026-10-19", tno: "721932-2026", ttitle: "Servicio público de transporte urbano de viajeros en autobús de Arrasate",
    act: "Use the time to shape a bus-service bid, not rush one.",
    steps: ["Confirm the timetable and contract model with the municipality.", "Study the current routes, fleet and ridership in the previous file.", "Line up vehicles, depot space and drivers; the estimated value rose from €3.4M to €10.5M."] },
  { img: "img/r/grid.webp", alt: "Power pylons, a substation, a wind turbine and a crew van",
    src: "449212-2018", srcDate: "2018-10-13", srcKind: "Contract notice, field “next notices expected”",
    quote: "Forventet tidspunkt for yderligere bekendtgørelser: 1.2.2026",
    ctx: "Konstant Net (Denmark), hiring crews for eight years of power-line work, stated its next call date in 2018.",
    alert: "2025-07-01", buy: "Construction, operation and maintenance of the electricity grid",
    win: "1 Jul 2025 to 31 Dec 2026", sig: "Buyer-declared next-notice date",
    pub: "2026-01-06", tno: "4503-2026", ttitle: "EU-udbud af anlæg, drift og vedligehold af elforsyningsnettet",
    act: "Use the months to build a consortium that can carry the scope.",
    steps: ["Confirm the 2026 timetable and lot structure.", "Map the 2018 scope and who delivered it.", "Secure crews, equipment and partners for a contract estimated at 1.63 billion DKK."] },
  { img: "img/r/depot.webp", alt: "A utility depot, its vehicles and an insurance policy",
    src: "647235-2021", srcDate: "2021-12-17", srcKind: "Award notice",
    quote: "Zavarovanje premoženja, vozil in odgovornosti v obdobju od 1.1.2022 do 31.12.2026 · Number of tenders received: 1",
    ctx: "Komunala Sevnica (Slovenia) insured property, vehicles and liability for five years; one insurer bid.",
    alert: "2025-09-30", buy: "Property, vehicle and liability insurance from 1 January 2027",
    win: "30 Sep 2025 to 2 Mar 2027", sig: "Contract end date + single bid last time",
    pub: "2026-10-12", tno: "700497-2026", ttitle: "Zavarovanje premoženja, vozil in odgovornosti v obdobju od 1.1.2027 do 31.12.2031",
    act: "Use the extra time to prepare the difficult parts.",
    steps: ["Validate the procurement timetable with the buyer's published plans.", "Review the previous fleet, property and liability requirements.", "Prepare references and arrange suitable capacity or reinsurance partners."] }
];
const days = (a, b) => Math.round((new Date(b) - new Date(a)) / 864e5);
function showCase(i) {
  const c = CASES[i];
  document.querySelectorAll(".tabs button").forEach((b) => b.setAttribute("aria-selected", +b.dataset.case === i));
  $("#rp-img").src = c.img; $("#rp-img").alt = c.alt;
  $("#rp-src").innerHTML = `${c.srcKind} · ${ted(c.src)} · published ${fmtD(c.srcDate)}`;
  $("#rp-quote").textContent = `“${c.quote}”`;
  $("#rp-ctx").textContent = c.ctx;
  $("#rp-alert").textContent = fmtD(c.alert);
  $("#rp-buy").textContent = c.buy; $("#rp-win").textContent = c.win; $("#rp-sig").textContent = c.sig;
  $("#rp-pub").textContent = `Matching tender published ${fmtD(c.pub)}.`;
  $("#rp-days").textContent = days(c.alert, c.pub);
  $("#rp-tsrc").innerHTML = `Contract notice · ${ted(c.tno)}`;
  $("#rp-ttitle").textContent = `“${c.ttitle}”`;
  $("#rp-out").classList.remove("open");
  $("#ac-h").textContent = c.act;
  $("#ac-list").innerHTML = c.steps.map((s) => `<li>${s}</li>`).join("");
}
document.querySelectorAll(".tabs button").forEach((b) => b.addEventListener("click", () => showCase(+b.dataset.case)));
$("#rp-reveal").addEventListener("click", () => $("#rp-out").classList.add("open"));
showCase(0);

/* ---------- results dial ---------- */
const DIAL = [
  { name: "Every rule, including PINs", alerts: 124748, prec: 35.1, caught: 26241, share: 8.9, warn: 49,
    knob: "Widest net: about two false alerts for every right one, and the most re-tenders caught." },
  { name: "Rules R1–R4, no PINs", alerts: 107765, prec: 32.5, caught: 22689, share: 7.7, warn: 56,
    knob: "What PIN feeds never show: re-tenders found from contract ends, declared dates, failed lots and modifications." },
  { name: "Contract end dates only", alerts: 36164, prec: 26.9, caught: 7876, share: 2.7, warn: 91,
    knob: "The classic signal: the longest warning, the least precise, and no better timing than the placebo." },
  { name: "Contract end, no renewal stated", alerts: 31387, prec: 29.0, caught: 7341, share: 2.5, warn: 88,
    knob: "Drop alerts whose award still allows renewals: fewer false alerts at almost no cost in recall." },
  { name: "90% buyer track-record list", alerts: 2129, prec: 91.2, caught: 748, share: 0.25, warn: 32,
    knob: "Only buyers whose earlier alerts came true on time. Nine in ten right; recall drops to a sliver." },
  { name: "95% buyer track-record list", alerts: 1300, prec: 93.7, caught: 328, share: 0.11, warn: 34,
    knob: "Chosen at 95% on windows ending by May 2025, 93.7% on later windows. A shortlist to staff against, not a market scan." },
];
const n = (v) => v.toLocaleString("en-US");
const sel = $("#dsel");
DIAL.forEach((d, i) => sel.insertAdjacentHTML("beforeend", `<option value="${i}">${d.name}</option>`));
const SV = { prec: 0, caught: 0, warn: 0, share: 0 };
let statRaf = 0;
function tweenStats(d) {
  const from = { ...SV }, to = { prec: d.prec, caught: d.caught, warn: d.warn, share: d.share }, t0 = performance.now(), D = 900;
  const fmt = { prec: (v) => v.toFixed(1) + "%", caught: (v) => Math.round(v).toLocaleString("en-US"), warn: (v) => Math.round(v) + " days", share: (v) => (v < 1 ? v.toFixed(2) : v.toFixed(1)) + "%" };
  const bar = { prec: (v) => v, caught: (v) => v / 26241 * 100, warn: (v) => v / 91 * 100, share: (v) => v / 8.9 * 100 };
  cancelAnimationFrame(statRaf);
  const step = (now) => {
    const p = Math.min(1, (now - t0) / D), e = 1 - Math.pow(1 - p, 4);
    for (const k in to) {
      SV[k] = from[k] + (to[k] - from[k]) * e;
      $("#s-" + k).textContent = fmt[k](SV[k]);
      $("#b-" + k).style.width = Math.max(1.5, bar[k](SV[k])) + "%";
    }
    if (p < 1) statRaf = requestAnimationFrame(step);
  };
  statRaf = requestAnimationFrame(step);
  document.querySelectorAll(".stats .st").forEach((el, i) => { el.classList.remove("pulse"); void el.offsetWidth; el.style.animationDelay = i * 70 + "ms"; el.classList.add("pulse"); });
}
function setDial(k) {
  const d = DIAL[k]; sel.value = k;
  document.querySelectorAll(".mode").forEach((b) => b.setAttribute("aria-pressed", +b.dataset.k === k));
  tweenStats(d);
  const miss = Math.round(d.alerts * (1 - d.prec / 100));
  $("#s-under").textContent = `${n(d.alerts)} alerts; ${n(miss)} did not match a tender inside their window.`;
  $("#s-knob").textContent = d.knob;
}
document.querySelectorAll(".mode").forEach((b) => b.addEventListener("click", () => setDial(+b.dataset.k)));
sel.addEventListener("change", () => setDial(+sel.value));
setDial(1);

/* ---------- future alerts ---------- */
const FUT = [
  { b: "Mitteldeutscher Rundfunk (DE)", o: "Framework: supply, hardware and software service for Cisco products", w: "May–Nov 2027",
    q: "“3. Quartal 2027”", src: "464638-2023", sd: "31 Jul 2023", sig: "Declared next-notice date",
    u: "A quarter written in 2023; budgets and vendor strategy may have changed.", n: "Check partner authorisation and the 2023 lot structure." },
  { b: "AIFE (FR)", o: "Public finance IT agency tender AIFE_AO_TM_2022", w: "Mar–Sep 2027",
    q: "“Le prochain appel d'offres devrait être publié en juin 2027.”", src: "326210-2021", sd: "29 Jun 2021", sig: "Declared next-notice date",
    u: "“Devrait”: the buyer says should, not will.", n: "Read the 2021 scope and who won it; ask whether a market consultation is planned." },
  { b: "RATP (FR)", o: "Framework for installing telecom equipment and industrial systems", w: "Apr–Oct 2027",
    q: "“Juillet 2027”", src: "430708-2022", sd: "5 Aug 2022", sig: "Declared next-notice date",
    u: "A month named in 2022; large frameworks often slip by a quarter.", n: "Map the current lots and the incumbent's delivery record." },
  { b: "Thüga Aktiengesellschaft (DE)", o: "AC charging infrastructure 2024", w: "May–Nov 2027",
    q: "“August 2027”", src: "545039-2023", sd: "11 Sep 2023", sig: "Declared next-notice date",
    u: "A fast-moving market; the next round may change scope or technology.", n: "Review the 2024 specification and prepare product certifications." },
];
$("#fut").innerHTML = FUT.map((f) => `<article class="fc rv"><div class="fb">${f.b}</div><div class="fo">${f.o}</div><span class="fw">Expected ${f.w}</span>
  <dl><dt>Public clue</dt><dd><b>${f.q}</b> · ${ted(f.src)}, ${f.sd}</dd><dt>Signal</dt><dd>${f.sig}</dd>
  <dt>Uncertainty</dt><dd>${f.u}</dd><dt>Next step</dt><dd>${f.n}</dd></dl></article>`).join("");

/* ---------- competitor lookup ---------- */
let SUP = null;
const RULE = { R2_declared_recurrence: "declared date", R1b_expiry_single_bid: "contract end", R1c_expiry_no_competition: "contract end · no competition", R1a_contract_expiry: "contract end" };
let SUPP = null;
function loadSup() {
  if (!SUPP) SUPP = fetch("data/competitors.json").then((r) => r.json()).then((d) => {
    SUP = d.suppliers;
    $("#clist").innerHTML = SUP.map((s) => `<option value="${s.n.replace(/"/g, "&quot;")}">`).join("");
    return SUP;
  });
  return SUPP;
}
function showSup(s0) {
  const s = { n: s0.n, o: s0.o.filter((o) => o.we >= "2026-12-15") };
  const cnt = s.o.length;
  $("#cres").innerHTML = `<p class="ch">${s.n}: ${cnt}${s0.o.length === 30 ? "+" : ""} candidate re-tenders to check</p>` + s.o.map((o) => `<div class="co">
    <b>${o.b}</b> <span class="y">(${o.c})</span><br>${o.t}<br>
    <span class="w">Window ${o.ws} → ${o.we}</span> · <span class="y">${(o.rule.startsWith("R2") ? "Declared next-notice date" : "Expiry-based candidate · recurrence unconfirmed")}${o.bids != null ? ` · last time ${o.bids} bid${o.bids === 1 ? "" : "s"}` : ""}</span><br>
    <span class="y">${o.why} Evidence: ${ted(o.src)}</span></div>`).join("");
}
const cq = $("#cq");
cq.addEventListener("focus", loadSup, { once: true });
const onQ = async () => {
  const q = cq.value.trim().toLowerCase(); if (q.length < 3) return;
  const S = await loadSup();
  const hit = S.find((s) => s.n.toLowerCase() === q) || S.find((s) => s.n.toLowerCase().startsWith(q)) || S.find((s) => s.n.toLowerCase().includes(q));
  if (hit) showSup(hit); else $("#cres").innerHTML = `<p class="small">No supplier with two or more open alerts matches “${cq.value.replace(/</g, "&lt;")}”.</p>`;
};
["input", "change", "keyup"].forEach((ev) => cq.addEventListener(ev, onQ));

/* ---------- reveal on scroll ---------- */
document.querySelectorAll("section h2, .replay, .stats, .sig, .steps, .comp").forEach((e) => e.classList.add("rv"));
const io = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }), { threshold: 0.12 });
document.querySelectorAll(".rv").forEach((e) => io.observe(e));

/* ---------- autoplay: show a case, reveal it, move to the next ---------- */
const AUTO = { on: !matchMedia("(prefers-reduced-motion: reduce)").matches, t: null, phase: 0, cur: 0, visible: false };
const btn = $("#auto"), bar = $("#abar");
function tick(ms) { bar.classList.remove("run"); void bar.offsetWidth; bar.style.setProperty("--d", ms + "ms"); bar.classList.add("run"); }
function schedule() {
  clearTimeout(AUTO.t); bar.classList.remove("run");
  if (!AUTO.on || !AUTO.visible) return;
  if (AUTO.phase === 0) { tick(3500); AUTO.t = setTimeout(() => { $("#rp-out").classList.add("open"); AUTO.phase = 1; schedule(); }, 3500); }
  else { tick(5000); AUTO.t = setTimeout(() => { AUTO.cur = (AUTO.cur + 1) % CASES.length; showCase(AUTO.cur); AUTO.phase = 0; schedule(); }, 5000); }
}
function setAuto(on) {
  AUTO.on = on; btn.setAttribute("aria-pressed", on);
  btn.firstChild.textContent = on ? "❚❚" : "▶"; btn.childNodes[1].textContent = on ? " Autoplay on" : " Autoplay off";
  schedule();
}
btn.addEventListener("click", () => setAuto(!AUTO.on));
document.querySelectorAll(".tabs button[data-case]").forEach((b) => b.addEventListener("click", () => { AUTO.cur = +b.dataset.case; AUTO.phase = 0; setAuto(false); }));
$("#rp-reveal").addEventListener("click", () => setAuto(false));
new IntersectionObserver(([e]) => { AUTO.visible = e.isIntersecting; schedule(); }, { threshold: 0.35 }).observe($(".replay"));
setAuto(AUTO.on);

/* ---------- horizontal timeline for the selected case ---------- */
const T0 = Date.UTC(2018, 0, 1), T1 = Date.UTC(2027, 6, 1);
const X = (d) => 4 + 92 * (Date.parse(d) - T0) / (T1 - T0);
function drawTL(i, open) {
  const c = CASES[i], tl = $("#tl");
  const short = (d) => new Date(d + "T00:00:00Z").toLocaleDateString("en-GB", { month: "short", year: "numeric", timeZone: "UTC" });
  let h = `<div class="ax"></div>`;
  for (let y = 2018; y <= 2027; y++) h += `<span class="yr" style="left:${X(y + "-01-01")}%">${y}</span>`;
  h += `<div class="span" style="left:${X(c.alert)}%;width:${X(c.pub) - X(c.alert)}%"></div>`;
  h += `<i class="pt c1" style="left:${X(c.srcDate)}%"></i><span class="lb c1" style="left:${X(c.srcDate)}%">Clue published<small>${short(c.srcDate)}</small></span>`;
  h += `<i class="pt c2" style="left:${X(c.alert)}%"></i><span class="lb c2" style="left:${Math.min(X(c.alert), 84)}%">Alert<small>${short(c.alert)}</small></span>`;
  h += `<i class="pt c3 ${open ? "" : "hid"}" style="left:${X(c.pub)}%"></i><span class="lb c3 ${open ? "" : "hid"}" style="left:${Math.min(X(c.pub), 92)}%">Tender<small>${short(c.pub)}</small></span>`;
  tl.innerHTML = h; tl.classList.toggle("go", open);
}
const _show = showCase;
showCase = function (i) { _show(i); drawTL(i, false); };
new MutationObserver(() => { const i = +document.querySelector('.tabs button[aria-selected="true"]').dataset.case; const op = $("#rp-out").classList.contains("open"); if (op) drawTL(i, true); })
  .observe($("#rp-out"), { attributes: true, attributeFilter: ["class"] });
drawTL(0, false);

/* ================= horizontal engine: vertical scroll drives the sideways track ================= */
const panels = [...document.querySelectorAll(".panel")], track = $("#track"), N = panels.length;
const SEG = 1.5;          // viewport heights of scroll per panel
const HOLD = 0.55;        // share of each segment the panel holds still before sliding
const reduceM = matchMedia("(prefers-reduced-motion: reduce)").matches;
$("#spacer").style.height = `${(N - 1) * SEG * 100 + 100}vh`;
const ease = (t) => t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
const rl = $(".rl"), rstops = panels.map((p, i) => {
  const a = document.createElement("a"); a.className = "rs"; a.href = "#" + p.id;
  a.style.left = `${(i / (N - 1)) * 100}%`; a.innerHTML = `<i></i><span>${p.dataset.label}</span>`;
  a.addEventListener("click", (e) => { e.preventDefault(); go(i); }); rl.appendChild(a); return a;
});
const yOf = (i) => i * SEG * innerHeight;
function go(i) { scrollTo({ top: yOf(Math.max(0, Math.min(N - 1, i))) + 1, behavior: reduceM ? "auto" : "smooth" }); }
document.querySelectorAll('a[href^="#"]').forEach((a) => {
  const i = panels.findIndex((p) => "#" + p.id === a.getAttribute("href"));
  if (i >= 0 && !a.classList.contains("rs")) a.addEventListener("click", (e) => { e.preventDefault(); go(i); });
});
let active = -1;
function fit() {
  panels.forEach((p) => {
    const inn = p.querySelector(".inner"); inn.style.transform = "";
    const avail = innerHeight - 170, h = inn.scrollHeight;
    if (h > avail) inn.style.transform = `scale(${Math.max(0.6, avail / h)})`;
  });
}
function frame() {
  const f = scrollY / (SEG * innerHeight);
  const i = Math.min(N - 1, Math.floor(f)), t = f - i;
  const x = i >= N - 1 ? N - 1 : i + ease(Math.max(0, (t - HOLD) / (1 - HOLD)));
  track.style.transform = `translateX(${-x * 100}vw)`;
  const a = Math.round(x);
  if (a !== active) {
    active = a;
    panels.forEach((p, k) => p.classList.toggle("on", k === a || (k <= a && false)));
    rstops.forEach((s, k) => { s.classList.toggle("on", k === a); s.classList.toggle("done", k <= a); });
  }
  $("#rf").style.width = `${(x / (N - 1)) * 100}%`;
}
addEventListener("scroll", () => requestAnimationFrame(frame), { passive: true });
addEventListener("resize", () => { fit(); frame(); });
addEventListener("keydown", (e) => {
  if (["INPUT", "SELECT", "VIDEO"].includes(e.target.tagName) || !document.getElementById("film").hidden) return;
  const fwd = ["ArrowRight", "ArrowDown", "PageDown", " "].includes(e.key), bwd = ["ArrowLeft", "ArrowUp", "PageUp"].includes(e.key);
  if (!fwd && !bwd) return; e.preventDefault(); go(active + (fwd ? 1 : -1));
});
// ?at=<panelId> shows one panel without motion (screenshots)
const at = new URLSearchParams(location.search).get("at");
if (at) { const i = panels.findIndex((p) => p.id === at); if (i >= 0) { document.body.classList.add("frozen"); scrollTo(0, yOf(i) + 1); } }
fit(); frame();
document.fonts?.ready.then(() => { fit(); });

/* ================= fluid motion: eased track + per-element parallax at uneven rates ================= */
const PAR = panels.map((p) => {
  const els = [...p.querySelectorAll(".inner > *, .hero-txt > *, .col, .fc, .stats > div, .steps > div, .tabs, .tl, .sig tr, .comp > *, .action > *, .row > *")]
    .filter((e) => !e.classList.contains("float"));
  // deterministic, uneven depths: neighbours never share a rate
  return els.map((e, k) => ({ e, dx: [0.10, 0.34, 0.20, 0.46, 0.14, 0.38, 0.26, 0.52][k % 8] * (k % 3 === 2 ? -0.6 : 1), dy: [3, -4, 6, -2, 5, -5, 2, -6][k % 8] }));
});
let xCur = 0;
const targetX = () => {
  const f = scrollY / (SEG * innerHeight), i = Math.min(N - 1, Math.floor(f)), t = f - i;
  return i >= N - 1 ? N - 1 : i + ease(Math.max(0, (t - HOLD) / (1 - HOLD)));
};
function loop() {
  const tx = targetX();
  xCur += (tx - xCur) * (reduceM || document.body.classList.contains("frozen") ? 1 : 0.11);
  if (Math.abs(tx - xCur) < 0.0004) xCur = tx;
  track.style.transform = `translate3d(${-xCur * 100}vw,0,0)`;
  panels.forEach((p, k) => {
    const d = k - xCur;                       // -1..1 while a panel is entering/leaving
    if (Math.abs(d) > 1.2) return;
    PAR[k].forEach(({ e, dx, dy }) => { e.style.translate = reduceM ? "" : `${-d * dx * 24}vw ${Math.abs(d) * dy}vh`; });
  });
  $("#rf").style.width = `${(xCur / (N - 1)) * 100}%`;
  requestAnimationFrame(loop);
}
// the scroll handler keeps active-state/ribbon; the loop now owns the track position
const _frame = frame;
frame = function () { _frame(); track.style.transform = `translate3d(${-xCur * 100}vw,0,0)`; };
if (at) xCur = targetX();
requestAnimationFrame(loop);

document.querySelectorAll(".chips button").forEach((b) => b.addEventListener("click", async () => { cq.value = b.dataset.q; await onQ(); }));

/* ---------- film overlay ---------- */
const FILM = $("#film"), FV = $("#film-v");
function openFilm() { FILM.hidden = false; requestAnimationFrame(() => FILM.classList.add("on")); FV.currentTime = 0; FV.play().catch(() => {}); setAuto(false); }
function closeFilm() { FV.pause(); FILM.classList.remove("on"); setTimeout(() => (FILM.hidden = true), 350); }
document.querySelectorAll("[data-film]").forEach((b) => b.addEventListener("click", openFilm));
$("#film-x").addEventListener("click", closeFilm);
FILM.addEventListener("click", (e) => { if (e.target === FILM) closeFilm(); });
addEventListener("keydown", (e) => { if (e.key === "Escape" && !FILM.hidden) closeFilm(); }, true);
