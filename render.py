#!/usr/bin/env python3
"""Render the profile README cards into cards/.

  python render.py              animated cards
  STATIC=1 python render.py     final frame only, plus preview.html to screenshot
  SAMPLE=1 python render.py     made-up contribution data, labelled as sample

Needs fonttools (pyftsubset on PATH) and Pillow. Edit the CONFIG block to change content.
"""
import base64, datetime as dt, json, os, random, subprocess, tempfile
from functools import lru_cache
from pathlib import Path
from xml.sax.saxutils import escape

from fontTools.ttLib import TTFont
from PIL import Image, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "cards"
DATA = ROOT / "data" / "contributions.json"
STATIC = os.environ.get("STATIC") == "1"
SAMPLE = os.environ.get("SAMPLE") == "1"

# ---------------------------------------------------------------- CONFIG
NAME = "Harsh Raj"
ROLE = "CYBER SECURITY ENGINEER"
BIO = ["I focus on network security and on building",
       "backends that are hard to break into."]
SITE = "hraj24.github.io/portfolio"
PORTRAIT = ROOT / "assets" / "portrait.png"      # cut-out with transparency, or None

# Colours taken from the portfolio's style.css
BRAND = "#353535"      # buttons, bars, graph
INK = "#000000"        # headings
MUTED = "#555555"      # body text
LINE_C = "#a3a3a3"     # card borders
PANEL = "#fafafa"      # project card background
WHITE = "#ffffff"
RAMP = ["#ebebeb", "#c4c4c4", "#8f8f8f", "#616161", BRAND]   # graph levels 0-4

TILES = [  # slug, title, subtitle   (links live in README.md)
    ("portfolio", "Portfolio", "About me and CV"),
    ("linkedin", "LinkedIn", "Let's connect"),
    ("email", "Email", "harshraj200324@gmail.com"),
]
PROJECTS = [  # slug, title, description, tags
    ("netra", "NETRA 2.0",
     "Federated-learning MLOps platform for 6G network analytics, with SHAP "
     "explainability and drift detection.",
     ["Python", "FastAPI", "React", "Docker"]),
    ("familyvault", "FamilyVault",
     "Containerised, secure document management platform for families.",
     ["Spring Boot", "React", "PostgreSQL", "MinIO"]),
    ("zerodha", "Zerodha Clone",
     "Trading platform modelled on Zerodha: landing site, dashboard and backend API.",
     ["React", "Node.js", "Express", "MongoDB"]),
]

# ---------------------------------------------------------------- FONTS
# key: (file, family, weight, style)
FONTS = {
    400: ("Poppins-Regular.ttf", "P", 400, "normal"),
    500: ("Poppins-Medium.ttf", "P", 500, "normal"),
    700: ("Poppins-Bold.ttf", "P", 700, "normal"),
    "serif": ("instrument-serif-latin-400-normal.woff", "S", 400, "normal"),
    "italic": ("instrument-serif-latin-400-italic.woff", "S", 400, "italic"),
    "mono": ("geist-mono-latin-400-normal.woff", "M", 400, "normal"),
}

def font_path(key):
    return ROOT / "fonts" / FONTS[key][0]

@lru_cache
def metrics(key):
    f = TTFont(font_path(key))
    return f.getBestCmap(), f["hmtx"].metrics, f["head"].unitsPerEm

def width(text, size, key=400):
    cmap, hmtx, upm = metrics(key)
    return sum(hmtx[cmap.get(ord(c), ".notdef")][0] for c in text) * size / upm

def wrap(text, size, max_width):
    lines = [""]
    for word in text.split():
        trial = f"{lines[-1]} {word}".strip()
        if width(trial, size) <= max_width or not lines[-1]:
            lines[-1] = trial
        else:
            lines.append(word)
    return lines

def woff_uri(weight, chars):
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "s.woff"
        txt = Path(tmp) / "chars.txt"
        txt.write_text("".join(sorted(chars)), encoding="utf-8")
        subprocess.run(
            ["pyftsubset", str(font_path(weight)), f"--text-file={txt}",
             "--flavor=woff", "--no-recalc-timestamp", f"--output-file={out}"],
            check=True, capture_output=True)
        return "data:font/woff;base64," + base64.b64encode(out.read_bytes()).decode()

# ---------------------------------------------------------------- CARD
class Card:
    def __init__(self, w, h, label, fill=WHITE, stroke=LINE_C):
        self.w, self.h, self.label = w, h, label
        self.used = {}
        self.body = [f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="28" '
                     f'fill="{fill}" stroke="{stroke}" stroke-width="1.6"/>']

    def add(self, markup):
        self.body.append(markup)

    def text(self, x, y, s, size, weight=400, fill=MUTED, anchor="start",
             anim=None, delay=0, extra=""):
        self.used.setdefault(weight, set()).update(s)
        _, family, w, style = FONTS[weight]
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" '
                 f'font-family="{family}" font-weight="{w}" font-style="{style}" fill="{fill}" text-anchor="{anchor}"{extra}'
                 f'{motion(anim, delay)}>{escape(s)}</text>')

    def smil(self, markup):
        """Decoration driven by SMIL. CSS cannot pause SMIL, so these elements
        are hidden under reduced motion and left out of STATIC renders."""
        if not STATIC:
            self.add(f'<g class="smil">{markup}</g>')

    def save(self, slug):
        css = []
        for key, chars in sorted(self.used.items(), key=lambda kv: str(kv[0])):
            _, family, w, style = FONTS[key]
            css.append(f"@font-face{{font-family:{family};font-weight:{w};font-style:{style};"
                       f"src:url({woff_uri(key, chars)}) format('woff')}}")
        if not STATIC:
            css.append(
                "@keyframes rise{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}"
                "@keyframes fade{from{opacity:0}to{opacity:1}}"
                "@keyframes grow{from{transform:scaleY(0)}to{transform:scaleY(1)}}"
                "@keyframes wipe{from{transform:scaleX(0)}to{transform:scaleX(1)}}"
                ".rise{animation:rise .6s ease-out both}"
                ".fade{animation:fade .5s ease-out both}"
                ".grow{animation:grow .7s cubic-bezier(.2,.8,.2,1) both;transform-box:fill-box;transform-origin:bottom}"
                ".wipe{animation:wipe .7s ease-out both;transform-box:fill-box;transform-origin:left}"
                "@media (prefers-reduced-motion:reduce){*{animation:none!important}.smil{display:none}}")
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" '
               f'viewBox="0 0 {self.w} {self.h}" role="img" aria-label="{escape(self.label, {chr(34): "&quot;"})}">'
               f'<style>{"".join(css)}</style>{"".join(self.body)}</svg>\n')
        (OUT / f"{slug}.svg").write_text(svg, encoding="utf-8")

def motion(anim, delay):
    if STATIC or not anim:
        return ""
    return f' class="{anim}" style="animation-delay:{delay:.2f}s"'

# ---------------------------------------------------------------- CARDS
# Delays are on one shared clock: hero, tiles, chart, projects, graph.
T_HERO, T_TILES, T_CHART, T_PROJECTS = 0.0, 1.1, 1.8, 3.2
T_GRAPH = T_PROJECTS + 0.5 * len(PROJECTS) + 0.2

def ascii_art(path, cols, cell_w, cell_h):
    """Turn a cut-out photo into rows of characters, denser where darker."""
    ramp = " .':-=+*#%@"
    src = Image.open(path).convert("RGBA")
    rows = round(cols * cell_w * src.height / src.width / cell_h)
    alpha = src.getchannel("A")
    grey = ImageOps.autocontrast(src.convert("L"), cutoff=1, mask=alpha)
    grey = grey.filter(ImageFilter.UnsharpMask(radius=4, percent=160))
    grey = grey.resize((cols, rows), Image.LANCZOS)
    alpha = alpha.resize((cols, rows), Image.LANCZOS)
    lines = []
    for y in range(rows):
        line = ""
        for x in range(cols):
            if alpha.getpixel((x, y)) < 128:
                line += " "
                continue
            dark = (1 - grey.getpixel((x, y)) / 255) ** 1.15
            fade = min(1, (rows - y) / (rows * .12))      # soften the neck
            line += ramp[max(1, round(dark * fade * (len(ramp) - 1)))]
        lines.append(line)
    return lines

def hero():
    c = Card(900, 440, f"{NAME}, {ROLE.title()}. {' '.join(BIO)}", "#f3f3f1", "#e4e4e0")
    c.add(f'<rect x="50" y="46" width="9" height="9" rx="2" fill="{BRAND}"{motion("fade", T_HERO)}/>')
    c.smil(f'<rect x="50" y="46" width="9" height="9" rx="2" fill="#f3f3f1" opacity="0">'
           f'<animate attributeName="opacity" values="0;.8;0" begin="1.5s" dur="2s" repeatCount="indefinite"/></rect>')
    c.text(70, 55, ROLE, 14, "mono", MUTED, anim="rise", delay=T_HERO, extra=' letter-spacing="1.6"')
    first, _, last = NAME.partition(" ")
    c.text(44, 178, first, 132, "serif", INK, anim="rise", delay=T_HERO + .15)
    c.text(50, 278, last, 132, "italic", INK, anim="rise", delay=T_HERO + .3)
    for n, line in enumerate(BIO):
        c.text(50, 338 + 28 * n, line, 18, anim="rise", delay=T_HERO + .5 + .1 * n)
    c.text(50, 408, SITE, 14, "mono", INK, anim="rise", delay=T_HERO + .8)
    ax = 50 + width(SITE, 14, "mono") + 14
    c.add(f'<path d="M{ax:.1f} 408l10-10m-8 0h8v8" fill="none" stroke="{BRAND}" stroke-width="1.6"{motion("fade", T_HERO + 1)}/>')

    if PORTRAIT and PORTRAIT.exists():
        cell_w, cell_h, cols = 3.0, 5.0, 100
        lines = ascii_art(PORTRAIT, cols, cell_w, cell_h)
        top = (440 - cell_h * len(lines)) / 2
        for n, line in enumerate(lines):
            c.text(545, top + cell_h * (n + 1), line, 5, "mono", "#2b2b2b", anim="fade",
                   delay=T_HERO + .2 + .012 * n,
                   extra=f' xml:space="preserve" textLength="{cols * cell_w:.0f}" lengthAdjust="spacingAndGlyphs"')
    c.save("hero")

def tiles():
    for i, (slug, title, sub) in enumerate(TILES):
        c = Card(292.5, 112, f"{title}: {sub}")
        d = T_TILES + .15 * i
        c.text(24, 50, title, 23, 700, INK, anim="rise", delay=d)
        size = min(14.0, round(14 * 244 / width(sub, 14), 1))
        c.text(24, 80, sub, size, anim="rise", delay=d + .1)
        c.add(f'<path d="M253 45l13-13m-10 0h10v10" fill="none" stroke="{BRAND}" stroke-width="2.4" '
              f'stroke-linecap="round" stroke-linejoin="round"{motion("fade", d + .3)}/>')
        c.save(f"tile-{slug}")

def project_cards():
    for i, (slug, title, desc, tags) in enumerate(PROJECTS):
        lines = wrap(desc, 17, 836)
        h = 134 + 27 * len(lines)
        c = Card(900, h, f"{title}. {desc}", PANEL)
        d = T_PROJECTS + .5 * i
        c.text(32, 52, title, 27, 700, INK, anim="rise", delay=d)
        for n, line in enumerate(lines):
            c.text(32, 86 + 27 * n, line, 17, anim="rise", delay=d + .12 + .08 * n)
        x = 32
        for n, tag in enumerate(tags):
            w = width(tag, 14, 500) + 30
            c.add(f'<g{motion("fade", d + .35 + .08 * n)}><rect x="{x:.1f}" y="{h-52}" width="{w:.1f}" '
                  f'height="30" rx="15" fill="{WHITE}" stroke="{BRAND}" stroke-width="1.2"/>')
            c.text(x + w / 2, h - 32, tag, 14, 500, INK, "middle")
            c.add("</g>")
            x += w + 10
        c.save(f"project-{slug}")

# ---------------------------------------------------------------- DATA
def sample_days():
    rng = random.Random(7)
    today = dt.date.today()
    start = today - dt.timedelta(days=364 + (today.weekday() + 1) % 7)
    days = []
    for n in range((today - start).days + 1):
        count = rng.choice([0, 0, 0, 1, 2, 3, 5, 8])
        level = 0 if not count else min(4, 1 + count // 2)
        days.append({"date": str(start + dt.timedelta(n)), "count": count, "level": level})
    return days

def load_days():
    if SAMPLE:
        return sample_days()
    if not DATA.exists():
        return []
    return sorted(json.loads(DATA.read_text())["days"], key=lambda d: d["date"])

def stats(days):
    streak = 0
    tail = days[:-1] if days and days[-1]["count"] == 0 else days   # today may not be over
    for d in reversed(tail):
        if not d["count"]:
            break
        streak += 1
    best = max(days, key=lambda d: d["count"], default=None)
    return streak, sum(1 for d in days if d["count"]), best

def monthly(days):
    """Last 12 calendar months, oldest first, as ((year, month), total)."""
    last = dt.date.fromisoformat(days[-1]["date"])
    end = last.year * 12 + last.month - 1
    keys = [(m // 12, m % 12 + 1) for m in range(end - 11, end + 1)]
    totals = dict.fromkeys(keys, 0)
    for d in days:
        day = dt.date.fromisoformat(d["date"])
        if (day.year, day.month) in totals:
            totals[day.year, day.month] += d["count"]
    return list(totals.items())

def note(c):
    if SAMPLE:
        c.text(868, 44, "SAMPLE DATA", 14, 700, "#b00020", "end")

def chart(days):
    c = Card(900, 390, "Contributions per month, current streak, active days and busiest day")
    c.text(32, 48, "Contributions per month", 22, 700, INK, anim="rise", delay=T_CHART)
    note(c)
    if not days:
        c.text(450, 215, "Waiting for the first daily refresh", 18, anchor="middle")
        return c.save("activity")

    streak, active, best = stats(days)
    if best and best["count"]:
        when = dt.date.fromisoformat(best["date"]).strftime("%d %b %Y")
        busiest = (str(best["count"]), f"busiest day, {when}")
    else:
        busiest = ("0", "busiest day")
    boxes = [(str(streak), "day current streak"), (str(active), "active days in the past year"), busiest]
    for i, (big, small) in enumerate(boxes):
        x, d = 32 + i * 284, T_CHART + .15 + .12 * i
        c.add(f'<rect x="{x}" y="72" width="268" height="88" rx="18" fill="{PANEL}" stroke="{LINE_C}"{motion("fade", d)}/>')
        c.text(x + 134, 116, big, 32, 700, INK, "middle", "rise", d + .1)
        c.text(x + 134, 143, small, 13, anchor="middle", anim="rise", delay=d + .15)

    months = monthly(days)
    peak = max(v for _, v in months) or 1
    for i, ((year, month), total) in enumerate(months):
        x, d = 40 + i * 69, T_CHART + .6 + .06 * i
        h = max(3, 140 * total / peak)
        c.add(f'<rect x="{x}" y="{350-h:.1f}" width="46" height="{h:.1f}" rx="{min(8, h/2):.1f}" '
              f'fill="{BRAND if total else LINE_C}"{motion("grow", d)}/>')
        c.text(x + 23, 342 - h, str(total), 13, 500, INK, "middle", "fade", d + .4)
        c.text(x + 23, 371, dt.date(year, month, 1).strftime("%b"), 13, anchor="middle")
    c.save("activity")

def graph(days):
    c = Card(900, 210, "Contribution graph for the past year")
    c.text(32, 46, "Contribution graph", 22, 700, INK, anim="rise", delay=T_GRAPH)
    note(c)
    if not days:
        c.text(450, 125, "Waiting for the first daily refresh", 18, anchor="middle")
        return c.save("graph")

    first = dt.date.fromisoformat(days[0]["date"])
    origin = first - dt.timedelta(days=(first.weekday() + 1) % 7)     # Sunday
    columns = {}
    for d in days:
        offset = (dt.date.fromisoformat(d["date"]) - origin).days
        columns.setdefault(offset // 7, []).append((offset % 7, d))
    weeks = sorted(columns)[-53:]
    best = max(days, key=lambda d: d["count"])
    ring = ""
    for col, week in enumerate(weeks):
        x = 32 + col * 15.8
        c.add(f'<g{motion("fade", T_GRAPH + .2 + .025 * col)}>')
        for row, d in columns[week]:
            y = 68 + row * 15.8
            c.add(f'<rect x="{x:.1f}" y="{y:.1f}" width="12.8" height="12.8" rx="3" fill="{RAMP[d["level"]]}"/>')
            if d is best and d["count"]:
                ring = (f'<rect x="{x-2:.1f}" y="{y-2:.1f}" width="16.8" height="16.8" rx="5" fill="none" '
                        f'stroke="{INK}" stroke-width="1.5" opacity="0">'
                        f'<animate attributeName="opacity" values="0;1;0" begin="{T_GRAPH+1.8:.1f}s" '
                        f'dur="2.4s" repeatCount="indefinite"/></rect>')
        c.add("</g>")
    c.smil(ring)
    c.save("graph")

def preview():
    def img(slug, w="100%"):
        return f'<img src="cards/{slug}.svg" width="{w}">'
    rows = [img("hero"), " ".join(img(f"tile-{t[0]}", "32.5%") for t in TILES), img("activity"),
            *[img(f"project-{p[0]}") for p in PROJECTS], img("graph")]
    (ROOT / "preview.html").write_text(
        '<!doctype html><meta charset="utf-8"><body style="max-width:846px;margin:24px auto">'
        + "".join(f"<p>{r}</p>" for r in rows), encoding="utf-8")

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    days = load_days()
    hero(); tiles(); chart(days); project_cards(); graph(days)
    if STATIC:
        preview()
    print(f"Rendered {len(list(OUT.glob('*.svg')))} cards, {len(days)} days of data")
