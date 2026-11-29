// Foretender: the film. A pure function of time: window.seek(t) paints frame t (lib/motion.js).
// Voice-led: type lands on the words George says (assets/vo_words.json, from the ElevenLabs alignment).
// Real product only: the notices are real TED notices, the screens are captures of the live site (assets/shots).
import * as M from './lib/motion.js';
import * as G from './lib/gl.js';

const { W, H, E, clamp, lerp, font, fill, rrect, mulberry32 } = M;
const THREE = G.THREE;

// ---------------------------------------------------------------- brand (the site's palette)
const C = { paper: '#FAF8F3', sand: '#F1EDE3', navy: '#0F1B2D', navy2: '#16233B', slate: '#3A4660', mute: '#6B7487',
  amber: '#F2B84B', amberD: '#B7791F', green: '#2F855A', red: '#C53030' };
const UI = 'UI';
const T = (t, a, b) => clamp((t - a) / (b - a));
const ease = E.outCubic, easeIO = E.inOutCubic;

// scene boundaries (seconds), cut on the spoken word
const S = { hook: [0, 10.1], sea: [10.1, 17.55], clue: [17.55, 28.7], line: [28.7, 38.95], plac: [38.95, 47.45], comp: [47.45, 55.1], end: [55.1, 62] };

// ---------------------------------------------------------------- voice
let WORDS = [];
function phrase(str, after = 0) {
  const out = []; let tt = after;
  for (const s of str.split(' ')) {
    const bare = s.replace(/[^\w'-]/g, '').toLowerCase();
    const w = WORDS.find((x) => x.t0 >= tt - 0.05 && x.w.replace(/[^\w'-]/g, '').toLowerCase() === bare);
    const t = w ? w.t0 : tt + 0.25; tt = t + 0.01;
    out.push({ s, t });
  }
  return out;
}
// a line whose words rise and sharpen in as they are spoken
function say(ctx, words, x, y, size, t, o = {}) {
  const { color = C.navy, hi = [], hiColor = C.amberD, weight = 700, out = Infinity, align = 'left', lead = 0.15 } = o;
  ctx.save(); ctx.textBaseline = 'alphabetic'; ctx.font = font(size, weight, UI);
  const sp = size * 0.27, ws = words.map((w) => ctx.measureText(w.s).width);
  const tot = ws.reduce((a, b) => a + b, 0) + sp * (words.length - 1);
  let cx = align === 'center' ? x - tot / 2 : x;
  const ok = Number.isFinite(out) ? E.inCubic(T(t, out, out + 0.4)) : 0;
  words.forEach((w, i) => {
    const k = ease(T(t, w.t - lead, w.t + 0.4));
    if (k > 0) {
      ctx.globalAlpha = k * (1 - ok);
      const b = (1 - k) * 12 + ok * 8; ctx.filter = b > 0.3 ? `blur(${b.toFixed(1)}px)` : 'none';
      ctx.fillStyle = hi.includes(w.s) ? hiColor : color;
      ctx.fillText(w.s, cx, y + (1 - k) * size * 0.22 - ok * size * 0.1);
    }
    cx += ws[i] + sp;
  });
  ctx.restore(); return tot;
}
function label(ctx, str, x, y, size, color, a = 1, align = 'left', weight = 700, track = 0.14) {
  ctx.save(); ctx.globalAlpha = a; ctx.font = font(size, weight, UI); ctx.fillStyle = color; ctx.textAlign = align;
  ctx.letterSpacing = `${(track * size).toFixed(1)}px`; ctx.fillText(str, x, y); ctx.restore();
}

// ---------------------------------------------------------------- shared 3-D bits
const IMGS = {};
async function loadImg(k, src) { const im = new Image(); im.src = src; await im.decode(); IMGS[k] = im; }
function blobShadow(w, h, a = 0.35) {
  const tx = G.canvasTexture(256, 256);
  tx.draw((c) => { const g = c.createRadialGradient(128, 128, 10, 128, 128, 128); g.addColorStop(0, `rgba(15,27,45,${a})`); g.addColorStop(1, 'rgba(15,27,45,0)'); c.fillStyle = g; c.fillRect(0, 0, 256, 256); });
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: tx, transparent: true, depthWrite: false }));
  m.rotation.x = -Math.PI / 2; return m;
}

// a TED notice, drawn into a texture (real wording; mode 0 = new call, 1 = Arrasate 2021)
function drawNotice(c, w, h, mode, hl = 0) {
  c.fillStyle = '#fff'; c.fillRect(0, 0, w, h);
  c.fillStyle = C.navy; c.fillRect(0, 0, w, 120);
  c.font = font(44, 700, UI); c.fillStyle = C.amber; c.fillText(mode ? 'TED · CONTRACT NOTICE · 069359-2021' : 'TED · CALL FOR TENDERS', 48, 78);
  c.fillStyle = C.navy; c.font = font(56, 700, UI);
  const lines = mode ? ['Ayuntamiento de', 'Arrasate-Mondragón'] : ['Urban bus passenger', 'transport service'];
  lines.forEach((l, i) => c.fillText(l, 48, 220 + i * 70));
  c.font = font(36, 400, UI); c.fillStyle = C.mute;
  c.fillText(mode ? 'Servicio público de transporte urbano' : 'Deadline for tenders:', 48, 400);
  c.fillText(mode ? 'de viajeros en autobús · 10 Feb 2021' : 'in 30 days', 48, 448);
  for (let i = 0; i < 6; i++) { c.fillStyle = '#EFEADF'; rrect(c, 48, 520 + i * 74, w - 96 - (i % 3) * 120, 34, 17); c.fill(); }
  // the field almost nobody fills in
  const y = 1000;
  c.fillStyle = mode ? `rgba(253,243,223,${0.35 + 0.65 * hl})` : '#F6F3EC'; rrect(c, 32, y - 70, w - 64, 200, 18); c.fill();
  if (mode && hl > 0) { c.strokeStyle = C.amber; c.lineWidth = 6 * hl; rrect(c, 32, y - 70, w - 64, 200, 18); c.stroke(); }
  c.font = font(34, 700, UI); c.fillStyle = C.mute; c.fillText('VI.1  Estimated timing of further notices', 60, y - 10);
  c.font = font(64, 700, UI); c.fillStyle = mode ? C.navy : '#C9C1AF'; c.fillText(mode ? 'Año 2026.' : '—', 60, y + 80);
}

// ---------------------------------------------------------------- 3-D set: the desk (one notice)
function deskSet() {
  const scene = new THREE.Scene(), cam = G.camera(30, 0.1, 200);
  G.keyLights(scene, { key: 2.2, rim: 1.2, fill: 0.9, keyPos: [-4, 9, 6], rimPos: [6, 4, -4], keyColor: 0xfff6e8, rimColor: 0xffe2b0 });
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(60, 60), new THREE.MeshStandardMaterial({ color: 0xf1ede3, roughness: 1 }));
  floor.rotation.x = -Math.PI / 2; scene.add(floor);
  const tex = G.canvasTexture(1024, 1400);
  const side = new THREE.MeshStandardMaterial({ color: 0xe8e2d4, roughness: 0.8 });
  const front = new THREE.MeshStandardMaterial({ map: tex, roughness: 0.65, envMap: G.ENV, envMapIntensity: 0.25 });
  const card = new THREE.Mesh(new THREE.BoxGeometry(3.2, 0.05, 4.375), [side, side, front, side, side, side]);
  scene.add(card);
  const sh = blobShadow(5.4, 6.4, 0.4); sh.position.y = 0.002; scene.add(sh);
  // a stack of older notices to one side
  const stack = new THREE.Group(), rnd = mulberry32(5);
  for (let i = 0; i < 9; i++) { const m = new THREE.Mesh(new THREE.BoxGeometry(3.2, 0.04, 4.375), new THREE.MeshStandardMaterial({ color: i % 3 ? 0xffffff : 0xf6f1e6, roughness: 0.8 })); m.position.set((rnd() - 0.5) * 0.25, 0.02 + i * 0.045, (rnd() - 0.5) * 0.25); m.rotation.y = (rnd() - 0.5) * 0.2; stack.add(m); }
  stack.position.set(-4.6, 0, -1.2); scene.add(stack);
  const ssh = blobShadow(5, 6, 0.3); ssh.position.set(-4.6, 0.001, -1.2); scene.add(ssh);
  let lastKey = '';
  return {
    scene, camera: cam,
    update(t, u, o) {
      const { mode = 0, drop = 1, hl = 0, cam: cp, look = [0, 0, 0], stackA = 1 } = o;
      const key = `${mode}|${hl.toFixed(2)}`;
      if (key !== lastKey) { tex.draw((c, w, h) => drawNotice(c, w, h, mode, hl)); lastKey = key; }
      // the drop: falls, lands with a little settle
      const y = 6 * (1 - drop) ** 2 + 0.03 + M.wobble(Math.max(0, o.landT ?? -1), 3.2, 7) * 0.05;
      card.position.set(0.4, y, 0); card.rotation.set(-0.5 * (1 - drop), 0.18 - 0.25 * (1 - drop), 0.12 * (1 - drop));
      sh.material.opacity = 0.25 + 0.75 * drop; sh.scale.setScalar(1.6 - 0.6 * drop); sh.position.x = 0.4;
      stack.visible = ssh.visible = stackA > 0.01;
      G.lookFrom(cam, cp, look);
    },
  };
}

// ---------------------------------------------------------------- 3-D set: the sea of notices
function seaSet() {
  const scene = new THREE.Scene(), cam = G.camera(38, 0.1, 400);
  scene.background = new THREE.Color(0x0f1b2d); scene.fog = new THREE.Fog(0x0f1b2d, 12, 70);
  G.keyLights(scene, { key: 1.1, rim: 0.8, fill: 0.35, keyColor: 0xfff1d6, rimColor: 0x9fb8ff });
  const NX = 90, NZ = 70, n = NX * NZ;
  const geo = new THREE.BoxGeometry(0.62, 0.03, 0.85);
  const mat = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 0.8, envMap: G.ENV, envMapIntensity: 0.15 });
  const mesh = new THREE.InstancedMesh(geo, mat, n);
  const rnd = mulberry32(21), base = [], col = new THREE.Color();
  for (let i = 0; i < n; i++) {
    const x = (i % NX - NX / 2) * 0.9 + (rnd() - 0.5) * 0.2, z = -Math.floor(i / NX) * 1.15 + (rnd() - 0.5) * 0.2;
    const clue = rnd() < 0.012;
    base.push({ x, z, r: (rnd() - 0.5) * 0.3, ph: rnd() * 6.28, clue, lift: clue ? 0.4 + rnd() * 0.5 : 0 });
    mesh.setColorAt(i, col.set(clue ? 0xffc85a : (rnd() < 0.5 ? 0x5a6b8c : 0x3a4a68)));
  }
  scene.add(mesh);
  const glowMat = new THREE.MeshBasicMaterial({ color: 0xf2b84b });
  const dm = new THREE.Object3D();
  return {
    scene, camera: cam, bloom: 0.55, bloomThreshold: 0.92, bloomRadius: 0.4,
    update(t, u, o) {
      const { p = 0, clue = 0 } = o;
      base.forEach((b, i) => {
        const y = Math.sin(t * 0.8 + b.ph) * 0.03 + (b.clue ? b.lift * ease(clamp(clue * 1.4 - (b.ph / 6.28) * 0.4)) : 0);
        dm.position.set(b.x, y, b.z); dm.rotation.set(0, b.r, 0); dm.updateMatrix(); mesh.setMatrixAt(i, dm.matrix);
      });
      mesh.instanceMatrix.needsUpdate = true;
      mat.emissive = mat.emissive || new THREE.Color();
      // camera: a slow log-space glide over the field, rising to see its size
      const z = lerp(6, -14, p), yy = 2.2 * (4.5 / 2.2) ** p;
      G.lookFrom(cam, [Math.sin(p * 0.8) * 2, yy, z], [0, 0, z - 9]);
    },
  };
}

// ---------------------------------------------------------------- 3-D set: the timeline 2021 → 2027
const YEAR = (d) => { const [y, m] = d.split('-').map(Number); return y + (m - 1) / 12; };
const X0 = 2020.5, XS = 2.2;
const xOf = (d) => (YEAR(d) - X0) * XS;
function lineSet() {
  const scene = new THREE.Scene(), cam = G.camera(32, 0.1, 300);
  G.keyLights(scene, { key: 2.0, rim: 1.0, fill: 1.0, keyPos: [-5, 10, 8], keyColor: 0xfff6e8 });
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(200, 60), new THREE.MeshStandardMaterial({ color: 0xf1ede3, roughness: 1 }));
  floor.rotation.x = -Math.PI / 2; floor.position.x = 8; scene.add(floor);
  const rail = new THREE.Mesh(new THREE.BoxGeometry(XS * 7, 0.08, 0.16), new THREE.MeshStandardMaterial({ color: 0xd8cdb6, roughness: 0.8 }));
  rail.position.set(XS * 3.5, 0.04, 0); scene.add(rail);
  const span = new THREE.Mesh(new THREE.BoxGeometry(1, 0.1, 0.22), new THREE.MeshStandardMaterial({ color: 0x2f855a, emissive: 0x2f855a, emissiveIntensity: 0.2, roughness: 0.5 }));
  scene.add(span);
  const ticks = [];
  for (let y = 2021; y <= 2027; y++) { const m = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.12, 0.7), new THREE.MeshStandardMaterial({ color: 0xc9c1af })); m.position.set((y - X0) * XS, 0.06, 0); scene.add(m); ticks.push(m); }
  const pillar = (color) => { const g = new THREE.Group(); const p = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.16, 1, 32), new THREE.MeshStandardMaterial({ color, roughness: 0.35, metalness: 0.1, envMap: G.ENV, envMapIntensity: 0.4 })); p.position.y = 0.5; const s = new THREE.Mesh(new THREE.SphereGeometry(0.3, 32, 16), p.material); s.position.y = 1.05; g.add(p, s); g.add(Object.assign(blobShadow(1.4, 1.4, 0.35), {})); return g; };
  const P = { clue: pillar(0x3a4660), alert: pillar(0xf2b84b), tender: pillar(0x2f855a) };
  P.clue.position.x = xOf('2021-02'); P.alert.position.x = xOf('2025-07'); P.tender.position.x = xOf('2026-10');
  Object.values(P).forEach((g) => scene.add(g));
  return {
    scene, camera: cam,
    update(t, u, o) {
      const { h = {}, spanK = 0, camX = 4, dist = 9 } = o;
      for (const k in P) { const v = h[k] || 0; P[k].scale.set(1, Math.max(0.001, v * 2.2), 1); P[k].visible = v > 0.001; P[k].children[1].scale.y = 1 / Math.max(0.001, v * 2.2); }
      const a = xOf('2025-07'), b = xOf('2026-10');
      span.scale.x = Math.max(0.001, (b - a) * spanK); span.position.set(a + (b - a) * spanK / 2, 0.08, 0); span.visible = spanK > 0.001;
      G.lookFrom(cam, [camX - 1.2, dist * 0.55, dist], [camX, 0.8, 0]); cam.updateMatrixWorld(); cam.updateProjectionMatrix();
      this.screen = Object.fromEntries(Object.entries(P).map(([k, g]) => { const v = new THREE.Vector3(g.position.x, 2.6 * (h[k] || 0) + 0.4, 0).project(cam); return [k, [(v.x + 1) / 2 * W, (1 - v.y) / 2 * H]]; }));
      this.ticks = ticks.map((m, i) => { const v = new THREE.Vector3(m.position.x, 0, 0.9).project(cam); return [2021 + i, (v.x + 1) / 2 * W, (1 - v.y) / 2 * H]; });
    },
  };
}

// ---------------------------------------------------------------- 3-D set: the placebo test (bars)
function barSet() {
  const scene = new THREE.Scene(), cam = G.camera(30, 0.1, 200);
  G.keyLights(scene, { key: 2.2, rim: 1.2, fill: 0.9, keyPos: [-5, 10, 8], keyColor: 0xfff6e8 });
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(80, 60), new THREE.MeshStandardMaterial({ color: 0xf1ede3, roughness: 1 }));
  floor.rotation.x = -Math.PI / 2; scene.add(floor);
  const bar = (color, x) => { const m = new THREE.Mesh(new THREE.BoxGeometry(1, 1, 1), new THREE.MeshStandardMaterial({ color, roughness: 0.45, envMap: G.ENV, envMapIntensity: 0.4 })); m.position.x = x; scene.add(m); const s = blobShadow(2, 2, 0.3); s.position.set(x, 0.002, 0); scene.add(s); return m; };
  // contract end vs its placebo (28.3% vs 28.1%); declared date vs its placebo (lift 1.36x)
  const B = [bar(0x8c98ae, -3.2), bar(0xc9c1af, -1.9), bar(0xf2b84b, 1.9), bar(0xc9c1af, 3.2)];
  const H0 = [2.83, 2.81, 3.4, 2.5];
  return {
    scene, camera: cam,
    update(t, u, o) {
      const { k = [0, 0, 0, 0], az = 0 } = o;
      B.forEach((m, i) => { const hh = Math.max(0.001, H0[i] * k[i]); m.scale.set(1.0, hh, 1.0); m.position.y = hh / 2; });
      G.lookFrom(cam, [Math.sin(az) * 13, 5.2, Math.cos(az) * 13], [0, 1.6, 0]); cam.updateMatrixWorld(); cam.updateProjectionMatrix();
      this.screen = B.map((m) => { const v = new THREE.Vector3(m.position.x, m.scale.y + 0.45, 0).project(cam); return [(v.x + 1) / 2 * W, (1 - v.y) / 2 * H]; });
      this.base = B.map((m) => { const v = new THREE.Vector3(m.position.x, 0, 0.9).project(cam); return [(v.x + 1) / 2 * W, (1 - v.y) / 2 * H]; });
    },
  };
}

// ---------------------------------------------------------------- 3-D set: the live site on a floating screen
function screenSet() {
  const scene = new THREE.Scene(), cam = G.camera(30, 0.1, 200);
  G.keyLights(scene, { key: 1.6, rim: 1.0, fill: 1.0 });
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(80, 60), new THREE.MeshStandardMaterial({ color: 0xf1ede3, roughness: 1 }));
  floor.rotation.x = -Math.PI / 2; floor.position.y = -2.6; scene.add(floor);
  const mk = (img) => { const tx = new THREE.Texture(img); tx.colorSpace = THREE.SRGBColorSpace; tx.anisotropy = 8; tx.needsUpdate = true; return tx; };
  const scr = new THREE.Mesh(new THREE.BoxGeometry(7.2, 4.3, 0.06), [0, 0, 0, 0, 1, 0].map((i) => i ? new THREE.MeshBasicMaterial({ map: mk(IMGS.comp), toneMapped: false }) : new THREE.MeshStandardMaterial({ color: 0x0f1b2d })));
  scene.add(scr);
  const sh = blobShadow(9, 3, 0.35); sh.position.y = -2.59; scene.add(sh);
  return {
    scene, camera: cam,
    update(t, u, o) {
      const { p = 0 } = o;
      scr.rotation.set(-0.04 + 0.03 * p, lerp(-0.22, 0.12, easeIO(p)), 0);
      scr.position.y = 0.15 + Math.sin(t * 0.9) * 0.05;
      const d = 9.6 * (0.82 / 1) ** p;
      G.lookFrom(cam, [lerp(0.8, -0.4, p), 0.4, d], [lerp(0.1, 0.3, p), -0.1, 0]);
    },
  };
}

let DESK, SEA, LINE, BARS, SCR;

// ---------------------------------------------------------------- scenes
function sHook(ctx, t, u) {
  fill(ctx, C.sand);
  const drop = E.inQuad(T(t, 1.6, 2.55));
  const p = easeIO(T(t, 0, 10.1));
  G.renderSet(ctx, DESK, t, u, { mode: 0, drop, landT: t - 2.55, cam: [lerp(1.6, 0.4, p), lerp(7.2, 6.0, p), lerp(7.4, 5.6, p)], look: [lerp(-0.6, 0.2, p), 0, 0.2] });
  say(ctx, phrase('A public tender drops.', 1.3), 140, 230, 84, t, { out: 4.9 });
  // the 30-day clock
  const k = ease(T(t, 3.6, 4.3)), ko = E.inCubic(T(t, 8.9, 9.6));
  if (k > 0) {
    ctx.save(); ctx.globalAlpha = k * (1 - ko);
    ctx.fillStyle = C.red; rrect(ctx, 1450, 170 + (1 - k) * 30, 330, 190, 26); ctx.fill();
    const days = Math.max(0, 30 - Math.floor(T(t, 5.2, 9.6) * 9));
    label(ctx, String(days), 1615, 300 + (1 - k) * 30, 120, '#fff', k * (1 - ko), 'center', 700, -0.02);
    label(ctx, 'DAYS LEFT', 1615, 345 + (1 - k) * 30, 24, '#fff', 0.9 * k * (1 - ko), 'center', 700, 0.2);
    ctx.restore();
  }
  say(ctx, phrase('The buyer wrote the specification months ago,', 5.1), 140, 880, 54, t, { color: C.slate, out: 9.6, hi: ['months', 'ago,'] });
  say(ctx, phrase('with whoever talked to them first.', 7.8), 140, 950, 54, t, { color: C.slate, out: 9.6 });
}
function sSea(ctx, t, u) {
  const [a, b] = S.sea, p = T(t, a, b);
  G.renderSet(ctx, SEA, t, u, { p: easeIO(p), clue: T(t, 16.0, 17.2) });
  const w = phrase('Foretender reads every EU tender notice since 2018.', a);
  ctx.save(); ctx.shadowColor = 'rgba(15,27,45,0.8)'; ctx.shadowBlur = 30;
  say(ctx, w, 140, 200, 64, t, { color: '#fff', hi: ['Foretender'], hiColor: C.amber });
  const k = ease(T(t, 14.6, 15.4));
  if (k > 0) { label(ctx, '5.97M', 140, 420, 190 * (0.9 + 0.1 * k), C.amber, k, 'left', 700, -0.03); label(ctx, 'public notices · 2018 to Nov 2026', 150, 480, 34, '#E2E8F0', k, 'left', 600, 0.02); }
  say(ctx, phrase('Looking for clues.', 16.2), 140, 980, 56, t, { color: '#fff', hi: ['clues.'], hiColor: C.amber });
  ctx.restore();
}
function sClue(ctx, t, u) {
  fill(ctx, C.sand);
  const [a, b] = S.clue, p = T(t, a, b);
  const hl = ease(T(t, 25.3, 26.4));
  const push = easeIO(T(t, 22.6, 27.2));
  G.renderSet(ctx, DESK, t, u, { mode: 1, drop: 1, hl, landT: -1, stackA: 0,
    cam: [lerp(-2.6, 0.5, push) + 0.3 * Math.sin(p * 2), lerp(8.2, 5.2, push), lerp(4.2, 2.9, push)], look: [lerp(0.2, 0.45, push), 0, lerp(-0.2, 0.95, push)] });
  // the town (the brand's own 3-D cut-out) floats in on the left before the push
  const ti = ease(T(t, 18.6, 19.6)), to = E.inCubic(T(t, 22.4, 23.2));
  if (ti > 0 && IMGS.town) { ctx.save(); ctx.globalAlpha = ti * (1 - to); const s = 0.55; ctx.drawImage(IMGS.town, 90 - (1 - ti) * 80 - to * 120, 300 + Math.sin(t * 1.1) * 6, IMGS.town.width * s, IMGS.town.height * s); ctx.restore(); }
  say(ctx, phrase('2021 · Arrasate, Spain tenders its bus service.', a), 140, 180, 54, t, { out: 22.4, hi: ['2021'] });
  const w2 = [{ s: 'A', t: 22.86 }, { s: 'field', t: 23.26 }, { s: 'almost', t: 23.66 }, { s: 'nobody', t: 23.98 }, { s: 'fills', t: 24.54 }, { s: 'in:', t: 24.78 }];
  say(ctx, w2, 140, 180, 54, t, { color: C.slate });
  const k = ease(T(t, 26.1, 26.8));
  if (k > 0) { ctx.save(); ctx.globalAlpha = k; ctx.fillStyle = C.navy; rrect(ctx, 1240, 860, 560, 120, 60); ctx.fill(); label(ctx, '“next notice: 2026”', 1520, 935, 40, C.amber, 1, 'center', 700, 0); ctx.restore(); }
}
function sLine(ctx, t, u) {
  fill(ctx, C.sand);
  const [a, b] = S.line;
  const h = { clue: ease(T(t, a, a + 0.9)), alert: ease(T(t, 29.6, 30.6)), tender: ease(T(t, 32.9, 33.9)) };
  const camX = lerp(xOf('2023-01'), xOf('2025-02'), easeIO(T(t, a, 34.5)));
  G.renderSet(ctx, LINE, t, u, { h, spanK: easeIO(T(t, 35.6, 37.6)), camX, dist: lerp(17, 15, T(t, a, b)) });
  const L = LINE.screen;
  ctx.save();
  LINE.ticks.forEach(([y, x, yy]) => label(ctx, String(y), x, yy + 34, 26, C.mute, 1, 'center', 700, 0.02));
  const tag = (k, x, y, top, sub, col) => { if (h[k] < 0.05) return; label(ctx, top, x, y - 46, 30, col, h[k], 'center', 700, 0.04); label(ctx, sub, x, y - 12, 24, C.mute, h[k], 'center', 600, 0.02); };
  tag('clue', ...L.clue, 'Clue published', 'Feb 2021', C.slate);
  tag('alert', ...L.alert, 'Alert', 'Jul 2025', C.amberD);
  tag('tender', ...L.tender, 'Tender', 'Oct 2026', C.green);
  ctx.restore();
  const k = ease(T(t, 35.8, 36.8));
  if (k > 0) { label(ctx, String(Math.round(475 * E.outQuint(T(t, 35.8, 37.6)))), 140, 300, 220, C.green, k, 'left', 700, -0.03); label(ctx, 'days of warning', 150, 365, 44, C.navy, k, 'left', 700, 0); }
  say(ctx, phrase('Foretender raised the alert in July 2025.', 28.9), 140, 160, 50, t, { out: 32.3, hi: ['alert'] });
  say(ctx, phrase('The tender dropped in October 2026.', 32.5), 140, 160, 50, t, { out: 35.5 });
  label(ctx, 'Retrospective replay · TED 069359-2021 → 721932-2026', 140, 1010, 24, C.mute, ease(T(t, 36, 37)), 'left', 600, 0.04);
}
function sPlac(ctx, t, u) {
  fill(ctx, C.sand);
  const [a, b] = S.plac;
  const k = [ease(T(t, 42.0, 42.9)), ease(T(t, 42.3, 43.2)), ease(T(t, 44.9, 45.9)), ease(T(t, 45.2, 46.1))];
  G.renderSet(ctx, BARS, t, u, { k, az: lerp(-0.25, 0.2, easeIO(T(t, a, b))) });
  const L = BARS.screen, Bs = BARS.base;
  const lab = [['28.3%', 'contract end'], ['28.1%', 'placebo'], ['1.36×', 'declared date'], ['1.00×', 'placebo']];
  L.forEach(([x, y], i) => { if (k[i] < 0.05) return; label(ctx, lab[i][0], x, y, 40, i === 2 ? C.amberD : C.navy, k[i], 'center', 700, 0); label(ctx, lab[i][1], Bs[i][0], Bs[i][1] + 40, 24, C.mute, k[i], 'center', 700, 0.04); });
  say(ctx, phrase('Every signal has to beat a placebo.', 39.1), 140, 170, 60, t, { hi: ['placebo.'] });
  const v1 = ease(T(t, 43.6, 44.1)), v2 = ease(T(t, 46.4, 46.9));
  if (v1 > 0) label(ctx, 'Contract end dates alone: no better than the placebo.', 140, 975, 34, C.red, v1, 'left', 700, 0);
  if (v2 > 0) label(ctx, 'Dates the buyer writes down: 1.36× the placebo.', 140, 1030, 34, C.green, v2, 'left', 700, 0);
}
function sComp(ctx, t, u) {
  fill(ctx, C.sand);
  const [a, b] = S.comp;
  G.renderSet(ctx, SCR, t, u, { p: T(t, a, b) });
  ctx.save(); const g = ctx.createLinearGradient(0, 0, 0, 260); g.addColorStop(0, 'rgba(241,237,227,0.95)'); g.addColorStop(1, 'rgba(241,237,227,0)'); ctx.fillStyle = g; ctx.fillRect(0, 0, W, 260); ctx.restore();
  say(ctx, phrase('Name a competitor. See which public customers to research first.', 47.6), 140, 130, 48, t, { hi: ['competitor.'] });
  say(ctx, phrase('Every alert comes with the notice that proves it.', 52.2), 140, 1000, 44, t, { color: C.slate, hi: ['proves', 'it.'] });
}
function sEnd(ctx, t, u) {
  fill(ctx, C.navy);
  const [a] = S.end;
  const k = ease(T(t, a + 0.1, a + 0.9));
  ctx.save(); ctx.globalAlpha = k;
  ctx.font = font(170, 800, UI); ctx.textAlign = 'center'; ctx.letterSpacing = '-5px';
  const x = W / 2, y = 520 + (1 - k) * 40;
  const w1 = ctx.measureText('Fore').width, w2 = ctx.measureText('tender').width, x0 = x - (w1 + w2) / 2;
  ctx.textAlign = 'left'; ctx.fillStyle = '#fff'; ctx.fillText('Fore', x0, y); ctx.fillStyle = C.amber; ctx.fillText('tender', x0 + w1, y);
  ctx.restore();
  say(ctx, phrase('Win before the tender drops.', 56.4), W / 2, 640, 60, t, { color: '#E2E8F0', align: 'center', weight: 600, hi: ['drops.'], hiColor: C.amber });
  label(ctx, 'foretender-phi.vercel.app', W / 2, 760, 30, '#94A3B8', ease(T(t, 58.6, 59.4)), 'center', 600, 0.06);
  label(ctx, 'PromptHack 05 · Viran challenge', W / 2, 1000, 22, '#94A3B8', ease(T(t, 59, 59.8)), 'center', 700, 0.2);
}

// cuts are slides: the outgoing scene leaves left as the incoming one arrives (both on screen)
const SCENES = [['hook', sHook], ['sea', sSea], ['clue', sClue], ['line', sLine], ['plac', sPlac], ['comp', sComp], ['end', sEnd]];
const WIPE = 0.7;
let buf = null, bctx = null;
M.film({
  fonts: [font(24, 400, UI), font(24, 700, UI)],
  samples: (t) => { const n = Number(new URLSearchParams(location.search).get('s') || 6); return Object.values(S).some(([a]) => a > 0 && t >= a - 0.05 && t < a + WIPE + 0.05) ? 1 : n; },
  async init() {
    const vo = await fetch('assets/vo_words.json').then((r) => r.json());
    WORDS = vo.words;
    await Promise.all([loadImg('comp', 'assets/shots/comp.png'), loadImg('town', 'assets/town_es.webp')]);
    await G.initGL({ exposure: 1.0 });
    DESK = deskSet(); SEA = seaSet(); LINE = lineSet(); BARS = barSet(); SCR = screenSet();
    buf = document.createElement('canvas'); buf.width = W; buf.height = H; bctx = buf.getContext('2d');
  },
  draw(ctx, u, t) {
    const i = SCENES.findIndex(([k]) => t < S[k][1]);
    const idx = i < 0 ? SCENES.length - 1 : i;
    const [k, fn] = SCENES[idx];
    const start = S[k][0];
    fn(ctx, t, u);
    // incoming slide: the previous scene's last frame slides out left while this one slides in
    if (idx > 0 && t < start + WIPE) {
      const p = E.inOutCubic(T(t, start, start + WIPE));
      const [, prev] = SCENES[idx - 1];
      bctx.setTransform(1, 0, 0, 1, 0, 0); bctx.globalAlpha = 1;
      prev(bctx, start - 0.001, u);
      const snap = ctx.getImageData ? null : null;
      // move the current frame right-to-place and draw the previous one leaving
      ctx.save(); ctx.globalCompositeOperation = 'source-over';
      const cur = document.createElement('canvas'); cur.width = W; cur.height = H; cur.getContext('2d').drawImage(ctx.canvas, 0, 0);
      ctx.fillStyle = C.navy; ctx.fillRect(0, 0, W, H);
      ctx.drawImage(buf, -p * W, 0);
      ctx.drawImage(cur, (1 - p) * W, 0);
      ctx.restore();
    }
  },
  post(ctx) {
    const g = ctx.createRadialGradient(W / 2, H / 2, H * 0.45, W / 2, H / 2, W * 0.78);
    g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(1, 'rgba(15,27,45,0.18)'); ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
  },
});
