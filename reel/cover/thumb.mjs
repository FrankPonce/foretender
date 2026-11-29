// Renders the film thumbnail (play button over a film frame): node reel/cover/thumb.mjs
import { chromium } from 'playwright';
import path from 'path';
import { pathToFileURL } from 'url';
const b = await chromium.launch();
const p = await b.newPage({ viewport: { width: 1280, height: 720 } });
await p.goto(pathToFileURL(path.resolve('reel/cover/thumb.html')).href); await p.waitForTimeout(500);
await p.screenshot({ path: 'site/media/film-thumb.jpg', type: 'jpeg', quality: 88 });
await b.close(); console.log('site/media/film-thumb.jpg');
