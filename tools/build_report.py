"""Builds site/report.html from WRITEUP.md (the full evaluation, readable on the site).
Run: uv run --with markdown python tools/build_report.py
"""
import re
from pathlib import Path

import markdown

src = Path("WRITEUP.md").read_text(encoding="utf8")
md = markdown.Markdown(extensions=["tables", "toc", "sane_lists"], extension_configs={"toc": {"toc_depth": "2-3"}})
body = md.convert(src)
toc = md.toc
body = re.sub(r'<a href="(https?://[^"]+)"', r'<a href="\1" target="_blank" rel="noopener"', body)
body = re.sub(r'<p><a href="([^"]+\.mp4)"[^>]*><img alt="[^"]*" src="[^"]*film-thumb\.jpg" ?/?></a></p>',
              r'<figure class="film"><video src="media/foretender-film.mp4" poster="media/film-poster.jpg" controls playsinline preload="none"></video></figure>', body)
body = body.replace("<table>", '<div class="tw"><table>').replace("</table>", "</table></div>")

CSS = Path(__file__).with_name("report.css").read_text(encoding="utf8")
JS = """
const links = [...document.querySelectorAll('nav.toc a')];
const heads = links.map(a => document.getElementById(decodeURIComponent(a.hash.slice(1)))).filter(Boolean);
addEventListener('scroll', () => {
  let cur = heads[0];
  for (const h of heads) if (h.getBoundingClientRect().top < 120) cur = h;
  links.forEach(a => a.classList.toggle('on', !!cur && a.hash === '#' + cur.id));
}, { passive: true });
"""

page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Foretender · full report</title>
<meta name="description" content="The full evaluation behind Foretender: data, rules, placebo tests, results, cases, failures and the UK out-of-sample check.">
<link rel="icon" href="img/logo.svg" type="image/svg+xml">
<style>{CSS}</style></head>
<body>
<header class="top">
  <a class="brand" href="./"><img src="img/logo.svg" alt="">Foretender</a>
  <span class="sp"></span>
  <a class="l" href="./">&larr; Back to the story</a>
  <a class="l" href="media/foretender-film.mp4" target="_blank" rel="noopener">&#9654; Film</a>
  <a class="l" href="https://github.com/FrankPonce/foretender" target="_blank" rel="noopener">Code</a>
  <button class="b" onclick="print()">Print / PDF</button>
</header>
<section class="hero"><div class="w">
  <div class="k">Full report &middot; Viran challenge &middot; PromptHack 05</div>
  <h1>Which public signals actually see a tender coming</h1>
  <p>The complete evaluation behind Foretender: the data, every rule, the placebo test each one had to beat, the results with their misses, three verified cases, what failed, and an out-of-sample check on the UK.</p>
  <div class="nums">
    <div><b>5.97M</b><span>TED notices, 2018 to 27 Nov 2026</span></div>
    <div><b>1.36&times;</b><span>buyer-declared dates vs the placebo</span></div>
    <div><b>93.7%</b><span>precision of the narrow track-record list (1,300 alerts)</span></div>
    <div><b>1.01&times;</b><span>contract end dates alone: no timing edge</span></div>
  </div>
</div></section>
<div class="layout">
  <nav class="toc"><div class="tt">Contents</div>{toc}</nav>
  <article>
{body}
  <div class="end">Generated from <a href="https://github.com/FrankPonce/foretender/blob/main/WRITEUP.md" target="_blank" rel="noopener">WRITEUP.md</a> in the repository. The numbers come from the scripts in <code>src/</code> and their outputs in <code>data/out/</code>.</div>
  </article>
</div>
<script>{JS}</script>
</body></html>
"""
Path("site/report.html").write_text(page, encoding="utf8")
print("site/report.html", len(page))
