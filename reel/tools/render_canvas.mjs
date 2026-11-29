// Renders the film by reading frames straight from its canvas (no page screenshots, which stall for WebGL
// pages in headless Chromium on this Windows GPU). Frame-exact: window.seek(t) paints frame t.
//   node reel/tools/render_canvas.mjs --film reel [--fps 60] [--from 0 --to 86] [--workers 3] [--samples 8]
//        [--at 4,12]  stills only -> out/<film>/stills/   [--every 4] contact sheet -> out/<film>/contact.png
// Output: out/<film>/video_16x9.mp4 (picture only; mix.mjs adds the sound)
import { chromium } from 'playwright';
import fs from 'fs';
import path from 'path';
import http from 'http';
import { spawn, execFileSync } from 'child_process';

const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf(`--${k}`); return i >= 0 ? args[i + 1] : d; };
const FILM = opt('film', 'reel'), FPS = +opt('fps', 60), WORKERS = +opt('workers', 3), SAMPLES = opt('samples', '8');
const ROOT = process.cwd(), OUT = path.join(ROOT, 'out', FILM);
fs.mkdirSync(OUT, { recursive: true });
const film = JSON.parse(fs.readFileSync(path.join(FILM, 'film.json'), 'utf8'));
const DUR = +film.duration;

// static server rooted at the project (the film's import map points at /node_modules)
const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.json': 'application/json', '.png': 'image/png', '.jpg': 'image/jpeg', '.ttf': 'font/ttf', '.woff2': 'font/woff2', '.wav': 'audio/wav', '.mp3': 'audio/mpeg' };
const server = http.createServer((req, res) => {
  const p = path.join(ROOT, decodeURIComponent(req.url.split('?')[0]));
  fs.readFile(p, (e, d) => { if (e) { res.writeHead(404); res.end(); return; } res.writeHead(200, { 'Content-Type': TYPES[path.extname(p)] || 'application/octet-stream' }); res.end(d); });
}).listen(0);
const port = server.address().port;
const url = `http://127.0.0.1:${port}/${FILM}/index.html?render=1&blur=1&fps=${FPS}&s=${SAMPLES}`;

const browser = await chromium.launch({ args: ['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist', '--font-render-hinting=none', '--disable-lcd-text'] });
async function openPage() {
  const p = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  p.on('pageerror', (e) => console.error('pageerror:', e.message));
  await p.goto(url);
  await p.waitForFunction(() => window.filmReady, null, { timeout: 180000 });
  return p;
}
async function grab(p, t, quality = 0.95) {
  const b64 = await p.evaluate(async ({ t, q }) => {
    await window.seek(t);
    const c = document.getElementById('film');
    const blob = await new Promise((r) => c.toBlob(r, 'image/jpeg', q));
    const buf = new Uint8Array(await blob.arrayBuffer()); let s = ''; for (let i = 0; i < buf.length; i += 32768) s += String.fromCharCode(...buf.subarray(i, i + 32768));
    return btoa(s);
  }, { t, q: quality });
  return Buffer.from(b64, 'base64');
}
const pages = await Promise.all(Array.from({ length: WORKERS }, openPage));
const gl = await pages[0].evaluate(() => { const c = document.createElement('canvas').getContext('webgl2'); const e = c.getExtension('WEBGL_debug_renderer_info'); return c.getParameter(e.UNMASKED_RENDERER_WEBGL); });
console.log('WebGL:', gl);

async function runJobs(jobs, fn) {
  let next = 0, done = 0; const t0 = Date.now();
  await Promise.all(pages.map(async (p) => { while (next < jobs.length) { const j = jobs[next++]; await fn(p, j); done++; if (done % 60 === 0) console.log(`${done}/${jobs.length} frames, ${((Date.now() - t0) / done).toFixed(0)} ms/frame`); } }));
}

if (opt('at')) {
  const dir = path.join(OUT, 'stills'); fs.mkdirSync(dir, { recursive: true });
  await runJobs(opt('at').split(',').map(Number), async (p, t) => fs.writeFileSync(path.join(dir, `t${t.toFixed(2)}.jpg`), await grab(p, t)));
  console.log('stills ->', dir);
} else if (opt('every')) {
  const every = +opt('every'), beats = JSON.parse(fs.readFileSync(path.join(FILM, 'beats.json'), 'utf8'));
  const times = []; for (let u = 0; beats.offset + u * beats.period < DUR; u += every) times.push(+(beats.offset + u * beats.period).toFixed(3));
  const dir = path.join(OUT, 'contact'); fs.rmSync(dir, { recursive: true, force: true }); fs.mkdirSync(dir, { recursive: true });
  await runJobs(times.map((t, i) => [i, t]), async (p, [i, t]) => fs.writeFileSync(path.join(dir, `${String(i).padStart(4, '0')}.jpg`), await grab(p, t, 0.85)));
  // tile 6 across, with each frame's time burned in
  const cols = 6, n = times.length;
  execFileSync('ffmpeg', ['-v', 'error', '-y', '-framerate', '1', '-i', path.join(dir, '%04d.jpg'), '-vf', `scale=480:-2,tile=${cols}x${Math.ceil(n / cols)}:padding=6:color=0x222222`, '-frames:v', '1', path.join(OUT, 'contact.png')]);
  fs.writeFileSync(path.join(OUT, 'contact_times.json'), JSON.stringify(times));
  console.log('contact ->', path.join(OUT, 'contact.png'), n, 'frames');
} else {
  const from = +opt('from', 0), to = +opt('to', DUR);
  const n = Math.round((to - from) * FPS);
  const dir = path.join(OUT, 'frames'); fs.rmSync(dir, { recursive: true, force: true }); fs.mkdirSync(dir, { recursive: true });
  await runJobs([...Array(n).keys()], async (p, i) => fs.writeFileSync(path.join(dir, `${String(i).padStart(5, '0')}.jpg`), await grab(p, from + i / FPS)));
  const out = path.join(OUT, from === 0 && to === DUR ? 'video_16x9.mp4' : `range_${from}-${to}.mp4`);
  execFileSync('ffmpeg', ['-v', 'error', '-y', '-framerate', String(FPS), '-i', path.join(dir, '%05d.jpg'), '-c:v', 'libx264', '-crf', '16', '-preset', 'slow', '-pix_fmt', 'yuv420p', '-r', String(FPS), out]);
  console.log('video ->', out);
}
await browser.close(); server.close();
