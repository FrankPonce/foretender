"""Build the README banner and figures (static SVG) from the result files in data/out/.

  assets/banner.svg           wordmark + the evidence -> alert -> tender timeline motif
  docs/fig_placebo.svg        real vs placebo strict precision on test, per date-driven rule
  docs/fig_cases.svg          the three verified cases on one time axis
Usage: uv run python src/make_figures.py
"""
import os
from datetime import date

import pandas as pd

ROOT = os.path.join(os.path.dirname(__file__), "..")
OUT = os.path.join(ROOT, "data", "out")
INK, INK2, MUTED, GRID, PAPER = "#0f1b2d", "#475467", "#8a94a6", "#e4e0d6", "#faf8f3"
REAL, PLACEBO = "#1d4ed8", "#c2410c"
FONT = "font-family=\"Inter, 'Segoe UI', Helvetica, Arial, sans-serif\""


def banner():
    w, h = 1280, 320
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
         f'aria-label="Foretender: win before the tender drops">',
         f'<rect width="{w}" height="{h}" fill="{INK}"/>']
    for i in range(0, w, 32):  # faint ledger lines
        s.append(f'<line x1="{i}" y1="0" x2="{i}" y2="{h}" stroke="#16263d" stroke-width="1"/>')
    s += [f'<text x="72" y="138" {FONT} font-size="84" font-weight="800" fill="{PAPER}" letter-spacing="-2">fore<tspan fill="#f2b84b">tender</tspan></text>',
          f'<text x="76" y="188" {FONT} font-size="28" fill="#c9d2e3">Win before the tender drops.</text>',
          f'<text x="76" y="228" {FONT} font-size="18" fill="#8fa0bd">Explicit rules over 5.97M public EU notices. Every alert carries its evidence. Every rule is tested against a placebo.</text>']
    # timeline motif: evidence -> alert -> tender
    y, x0, x1, x2 = 276, 76, 520, 860
    s += [f'<line x1="{x0}" y1="{y}" x2="{x2 + 120}" y2="{y}" stroke="#3a4d6b" stroke-width="2"/>',
          f'<line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="#f2b84b" stroke-width="4" stroke-linecap="round"/>']
    for x, lab, col in ((x0, "2021-02 · buyer writes \"next notice: 2026\"", "#c9d2e3"), (x1, "2025-07 · alert", "#f2b84b"),
                        (x2, "2026-10 · tender published", PAPER)):
        s += [f'<circle cx="{x}" cy="{y}" r="8" fill="{col}" stroke="{INK}" stroke-width="3"/>',
              f'<text x="{x + 14}" y="{y - 14}" {FONT} font-size="15" fill="{col}">{lab}</text>']
    s.append("</svg>")
    return "\n".join(s)


def fig_placebo():
    T = pd.read_csv(os.path.join(OUT, "strict_eval.csv"))
    T = T[T.split == "test"].set_index("rule")
    rows = [("R2_declared_recurrence", "Buyer-declared next notice (R2)"),
            ("R1b_expiry_single_bid", "Contract end, single bid (R1b)"),
            ("R1c_expiry_no_competition", "Contract end, no competition (R1c)"),
            ("R1a_contract_expiry", "Contract end (R1a)"),
            ("R0a_PIN", "Prior information notice (R0, baseline)")]
    w, top, rh, left, right = 900, 96, 54, 330, 120
    h = top + rh * len(rows) + 70
    X = lambda v: left + v / 0.6 * (w - left - right)  # noqa: E731  (0..60%)
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
         f'aria-label="Real versus placebo precision per rule on the test period">',
         f'<rect width="{w}" height="{h}" rx="12" fill="{PAPER}"/>',
         f'<text x="28" y="40" {FONT} font-size="20" font-weight="700" fill="{INK}">Do the rule\'s dates carry information?</text>',
         f'<text x="28" y="64" {FONT} font-size="14" fill="{INK2}">Share of test alerts followed by the same-object call inside the window, with real dates vs dates borrowed from another alert</text>']
    for v in (0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6):
        s += [f'<line x1="{X(v):.1f}" y1="{top - 10}" x2="{X(v):.1f}" y2="{top + rh * len(rows) - 14}" stroke="{GRID}" stroke-width="1"/>',
              f'<text x="{X(v):.1f}" y="{top + rh * len(rows) + 6}" {FONT} font-size="12" fill="{MUTED}" text-anchor="middle">{int(v * 100)}%</text>']
    for i, (k, lab) in enumerate(rows):
        r = T.loc[k]
        y = top + i * rh + 12
        real, plc = r.real_precision_on_placebo_subset, r.placebo_precision
        s += [f'<text x="28" y="{y + 5}" {FONT} font-size="15" fill="{INK}">{lab}</text>',
              f'<line x1="{X(plc):.1f}" y1="{y}" x2="{X(real):.1f}" y2="{y}" stroke="{MUTED}" stroke-width="2"/>',
              f'<circle cx="{X(plc):.1f}" cy="{y}" r="7" fill="{PLACEBO}" stroke="{PAPER}" stroke-width="2"><title>placebo {plc:.1%}</title></circle>',
              f'<circle cx="{X(real):.1f}" cy="{y}" r="7" fill="{REAL}" stroke="{PAPER}" stroke-width="2"><title>real {real:.1%}</title></circle>',
              f'<text x="{w - 28}" y="{y + 5}" {FONT} font-size="15" font-weight="700" fill="{INK}" text-anchor="end">{real / plc:.2f}×</text>']
    ly = top + rh * len(rows) + 40
    s += [f'<circle cx="34" cy="{ly - 5}" r="6" fill="{REAL}"/><text x="46" y="{ly}" {FONT} font-size="13" fill="{INK2}">real dates</text>',
          f'<circle cx="140" cy="{ly - 5}" r="6" fill="{PLACEBO}"/><text x="152" y="{ly}" {FONT} font-size="13" fill="{INK2}">placebo dates (same buyer, same object)</text>',
          f'<text x="{w - 28}" y="{ly}" {FONT} font-size="13" fill="{INK2}" text-anchor="end">lift = real / placebo</text>', "</svg>"]
    return "\n".join(s)


def fig_cases():
    cases = [("Arrasate-Mondragón · urban buses (R2)", date(2021, 2, 10), date(2025, 7, 1), date(2026, 10, 19)),
             ("Komunala Sevnica · insurance (R1)", date(2021, 12, 17), date(2025, 9, 30), date(2026, 10, 12)),
             ("Konstant Net · grid works (R1 + R2)", date(2018, 10, 13), date(2025, 7, 1), date(2026, 1, 6))]
    w, top, rh, left, right = 900, 92, 64, 300, 40
    h = top + rh * len(cases) + 64
    t0, t1 = date(2018, 1, 1), date(2027, 6, 1)
    X = lambda d: left + (d - t0).days / (t1 - t0).days * (w - left - right)  # noqa: E731
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="Three verified cases on a time axis">',
         f'<rect width="{w}" height="{h}" rx="12" fill="{PAPER}"/>',
         f'<text x="28" y="40" {FONT} font-size="20" font-weight="700" fill="{INK}">Evidence public, alert raised, tender published</text>',
         f'<text x="28" y="64" {FONT} font-size="14" fill="{INK2}">Three verified cases. None had a prior information notice or market consultation.</text>']
    for yv in range(2018, 2028):
        x = X(date(yv, 1, 1))
        s += [f'<line x1="{x:.1f}" y1="{top - 12}" x2="{x:.1f}" y2="{top + rh * len(cases) - 20}" stroke="{GRID}"/>',
              f'<text x="{x:.1f}" y="{top + rh * len(cases)}" {FONT} font-size="12" fill="{MUTED}" text-anchor="middle">{yv}</text>']
    for i, (lab, ev, al, tn) in enumerate(cases):
        y = top + i * rh + 8
        s += [f'<text x="28" y="{y + 5}" {FONT} font-size="15" fill="{INK}">{lab}</text>',
              f'<line x1="{X(ev):.1f}" y1="{y}" x2="{X(al):.1f}" y2="{y}" stroke="{GRID}" stroke-width="2" stroke-dasharray="4 4"/>',
              f'<line x1="{X(al):.1f}" y1="{y}" x2="{X(tn):.1f}" y2="{y}" stroke="{REAL}" stroke-width="4" stroke-linecap="round"/>',
              f'<circle cx="{X(ev):.1f}" cy="{y}" r="6" fill="{PAPER}" stroke="{INK2}" stroke-width="2"><title>evidence public {ev}</title></circle>',
              f'<circle cx="{X(al):.1f}" cy="{y}" r="6" fill="{REAL}"><title>alert {al}</title></circle>',
              f'<circle cx="{X(tn):.1f}" cy="{y}" r="7" fill="{INK}"><title>tender {tn}</title></circle>',
              f'<text x="{(X(al) + X(tn)) / 2:.1f}" y="{y - 12}" {FONT} font-size="13" fill="{REAL}" text-anchor="middle">{(tn - al).days} days</text>']
    ly = top + rh * len(cases) + 34
    s += [f'<circle cx="34" cy="{ly - 5}" r="6" fill="{PAPER}" stroke="{INK2}" stroke-width="2"/><text x="46" y="{ly}" {FONT} font-size="13" fill="{INK2}">evidence public</text>',
          f'<circle cx="170" cy="{ly - 5}" r="6" fill="{REAL}"/><text x="182" y="{ly}" {FONT} font-size="13" fill="{INK2}">alert (simulated, frozen rule)</text>',
          f'<circle cx="390" cy="{ly - 5}" r="6" fill="{INK}"/><text x="402" y="{ly}" {FONT} font-size="13" fill="{INK2}">tender published</text>', "</svg>"]
    return "\n".join(s)


def main():
    os.makedirs(os.path.join(ROOT, "assets"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
    for path, svg in (("assets/banner.svg", banner()), ("docs/fig_placebo.svg", fig_placebo()), ("docs/fig_cases.svg", fig_cases())):
        open(os.path.join(ROOT, path), "w", encoding="utf-8").write(svg)
        print("wrote", path)


if __name__ == "__main__":
    main()
