// Renders the cover images: node reel/cover/shoot.mjs (from the project root)
import { chromium } from 'playwright';
import path from 'path';
import { pathToFileURL } from 'url';
const d = path.resolve('reel/cover');
const b = await chromium.launch();
for (const [f, w, h, out] of [['cover.html', 1600, 900, 'cover.png'], ['cover_portrait.html', 1200, 1400, 'cover_portrait.png']]) {
  const p = await b.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 2 });
  await p.goto(pathToFileURL(path.join(d, f)).href); await p.waitForTimeout(600);
  await p.screenshot({ path: path.join(d, out) }); console.log(out);
}
await b.close();
