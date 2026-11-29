// Captures real screens of the live site for the film (assets/shots/*.png)
import { chromium } from 'playwright';
const B = 'https://foretender-phi.vercel.app/';
const br = await chromium.launch();
const p = await br.newPage({ viewport: { width: 1440, height: 860 }, deviceScaleFactor: 2 });
const shot = async (q, name, fn) => { await p.goto(B + q, { waitUntil: 'networkidle' }); await p.waitForTimeout(1200); if (fn) await fn(); await p.waitForTimeout(900); await p.screenshot({ path: `reel/assets/shots/${name}.png` }); console.log(name); };
await shot('?at=top', 'hero');
await shot('?at=replay', 'replay', async () => { await p.click('#auto'); await p.click('#rp-reveal'); await p.waitForTimeout(1500); });
await shot('?at=comp', 'comp', async () => { await p.click('.chips button'); await p.waitForTimeout(2500); });
await shot('?at=results', 'results');
await shot('?at=future', 'future');
await br.close();
