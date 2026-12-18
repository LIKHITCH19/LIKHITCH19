"""Redraw the live card from BLS data.

Series CUUR0000SEFV: CPI-U, food away from home, US city average, not
seasonally adjusted. I pull the monthly index, work out the year-over-year
change for the last 24 months, and draw it as assets/live.svg in the same
style as the portfolio site. Runs every Monday in GitHub Actions
(.github/workflows/live-tile.yml). Standard library only.

If BLS doesn't answer, the script draws from the last good data instead.
"""

import html
import json
import sys
import urllib.request
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from live_fonts import DOT, MONO, SANSB  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "cpi_food_away_from_home.json"
OUT = ROOT / "assets" / "live.svg"
SERIES = "CUUR0000SEFV"
URL = "https://api.bls.gov/publicAPI/v1/timeseries/data/"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
RED, SNOW, FOG = "#E2574E", "#F2F2F0", "#8E8E8E"


def fetch():
    this_year = date.today().year
    body = json.dumps({"seriesid": [SERIES],
                       "startyear": str(this_year - 3),
                       "endyear": str(this_year)}).encode()
    req = urllib.request.Request(URL, data=body, headers={
        "Content-Type": "application/json",
        "User-Agent": "profile-live-tile (github.com/LIKHITCH19)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        payload = json.load(r)
    if payload.get("status") != "REQUEST_SUCCEEDED":
        raise RuntimeError(f"BLS said: {payload.get('status')} {payload.get('message')}")
    out = {}
    for row in payload["Results"]["series"][0]["data"]:
        p = row["period"]
        if not p.startswith("M") or p == "M13":
            continue
        try:
            out[f"{row['year']}-{p[1:]}"] = float(row["value"])
        except ValueError:
            continue          # BLS uses "-" for missing months
    return dict(sorted(out.items()))


def yoy(index):
    pts = []
    for k, v in index.items():
        y, m = k.split("-")
        prev = f"{int(y) - 1}-{m}"
        if prev in index:
            pts.append((k, (v / index[prev] - 1) * 100))
    return pts[-24:]


def month(k, short=False):
    y, m = k.split("-")
    return f"{MONTHS[int(m) - 1]} '{y[2:]}" if short else f"{MONTHS[int(m) - 1]} {y}"


def t(x, y, s, fam, size, fill, anchor="start", ls=0):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{fam}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}" letter-spacing="{ls}">{html.escape(s)}</text>')


def render(pts):
    W, H = 440, 228
    vals = [v for _, v in pts]
    lo, hi = min(vals), max(vals)
    pad = max(0.3, (hi - lo) * 0.2)
    lo, hi = lo - pad, hi + pad
    cx0, cx1, cy0, cy1 = 28, 150, 62, 174
    X = lambda i: cx0 + i / (len(vals) - 1) * (cx1 - cx0)
    Y = lambda v: cy1 - (v - lo) / (hi - lo) * (cy1 - cy0)
    path = "M" + " L".join(f"{X(i):.1f} {Y(v):.1f}" for i, v in enumerate(vals))
    latest, k = vals[-1], pts[-1][0]
    css = (f"@font-face{{font-family:LDot;src:url(data:font/woff2;base64,{DOT}) format('woff2')}}"
           f"@font-face{{font-family:LMono;src:url(data:font/woff2;base64,{MONO}) format('woff2')}}"
           f"@font-face{{font-family:LSansB;src:url(data:font/woff2;base64,{SANSB}) format('woff2')}}"
           ".led{animation:led 1.6s steps(2) infinite}@keyframes led{50%{fill:#2c5a43}}"
           "@media (prefers-reduced-motion:reduce){*{animation:none!important}}")
    b = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img">',
         f"<title>Restaurant menu inflation: CPI food away from home {latest:+.1f}% year over year in {month(k)}. Redrawn from BLS every Monday.</title>",
         f"<style>{css}</style>",
         '<defs><radialGradient id="s" cx="28%" cy="18%" r="80%"><stop offset="0" stop-color="#2a2725"/>'
         '<stop offset=".55" stop-color="#121212"/><stop offset="1" stop-color="#0a0a0a"/></radialGradient></defs>',
         f'<rect width="{W}" height="{H}" rx="16" fill="url(#s)"/><rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="15.5" fill="none" stroke="#262626"/>']
    # chart panel
    b.append(f'<rect x="16" y="36" width="146" height="170" rx="8" fill="#0e0e0e" stroke="#262626"/>')
    for v in (lo + (hi - lo) * f for f in (0.15, 0.5, 0.85)):
        b.append(f'<line x1="{cx0}" x2="{cx1}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="#222"/>')
        b.append(t(cx0, Y(v) - 4, f"{v:.1f}%", "LMono", 9, "#6f6f6c"))
    b.append(f'<path d="{path}" fill="none" stroke="{RED}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"/>')
    b.append(f'<circle cx="{X(len(vals) - 1):.1f}" cy="{Y(latest):.1f}" r="4" fill="{RED}" stroke="#0e0e0e" stroke-width="2"/>')
    b.append(t(cx0, 194, month(pts[0][0], True), "LMono", 10, FOG))
    b.append(t(cx1, 194, month(k, True), "LMono", 10, FOG, "end"))
    b.append(f'<circle class="led" cx="30" cy="50" r="4" fill="#55b483"/>')
    b.append(t(40, 54, "LIVE", "LMono", 10, "#9fd5b6", ls=1.2))
    # text
    x = 178
    b.append(t(x, 38, "LIVE · BLS · EVERY MONDAY", "LMono", 11, FOG, ls=1.2))
    b.append(t(x, 64, "Restaurant menu inflation", "LSansB", 16, SNOW))
    b.append(t(x, 84, "the price lever in my Chipotle model", "LMono", 11, "#a9a9a6"))
    b.append(t(x - 2, 136, f"{latest:+.1f}%", "LDot", 44, RED))
    b.append(t(x, 158, "CPI food away from home,", "LMono", 11, "#a9a9a6"))
    b.append(t(x, 173, f"year over year, {month(k)}", "LMono", 11, "#a9a9a6"))
    b.append("</svg>")
    return "".join(b)


def main():
    try:
        index = fetch()
        DATA.parent.mkdir(exist_ok=True)
        DATA.write_text(json.dumps({"series": SERIES, "index": index}, indent=1) + "\n")
    except Exception as e:  # network or API problem: draw from the last good data
        print(f"BLS fetch failed, using saved data: {e}")
        index = json.loads(DATA.read_text())["index"]
    pts = yoy(index)
    if len(pts) < 12:
        print(f"Only {len(pts)} y/y points, keeping the current card")
        return 0
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(render(pts))
    print(f"Latest: {pts[-1][0]} {pts[-1][1]:+.2f}% y/y")
    return 0


if __name__ == "__main__":
    sys.exit(main())
