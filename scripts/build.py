#!/usr/bin/env python3
"""Build the static travel-guide site from content/<slug>.json into dist/.

Each guide is one ranked list ("Top 50 Things to Do in Rome"). Per item: the editorial text, the
visit facts (address, hours, price, booking, official url) and a photo whose credit lives in
content/<slug>.images.json (from scripts/fetch_images.py). The build fails loudly on a malformed
guide (wrong item count, missing field, unknown cost tier) rather than publishing a gap, and lists
any item still missing a photo or visit facts. It also lists dated facts ("to 28 Feb 2027") that have
passed or are about to; those never block a deploy.

Look: gitGood's (black, Geist, green accent, particle background, pill filters, light/dark toggle).

Usage: python3 scripts/build.py
"""
import html
import json
import re
import shutil
import sys
import unicodedata
import urllib.parse
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
DIST = ROOT / "dist"
SITE = json.loads((ROOT / "site.json").read_text())

REQUIRED = ("name", "cat", "area", "time", "cost", "why", "tip")
CURRENCIES = {"€": ("10", "30"), "£": ("10", "30"), "$": ("10", "30"), "¥": ("1,500", "5,000")}  # price-tier limits
# Currencies written as a code: the tiers stay $, $$, $$$ and the label gives local prices ("CZK 250-750").
CODES = {
    "CZK": ("250", "750"), "HUF": ("4,000", "12,000"), "PLN": ("40", "130"), "DKK": ("75", "225"),
    "SEK": ("110", "330"), "NOK": ("120", "350"), "ISK": ("1,500", "4,500"), "CHF": ("10", "30"),
    "TRY": ("500", "1,500"), "AED": ("40", "120"), "MAD": ("100", "300"), "EGP": ("500", "1,500"),
    "ZAR": ("200", "600"), "THB": ("350", "1,000"), "KRW": ("15,000", "45,000"), "TWD": ("350", "1,000"),
    "IDR": ("180,000", "550,000"), "VND": ("300,000", "900,000"), "INR": ("900", "2,700"), "MXN": ("200", "600"),
    "ARS": ("15,000", "45,000"), "BRL": ("60", "180"), "PEN": ("40", "120"), "COP": ("40,000", "120,000"),
    "CAD": ("15", "45"), "AUD": ("15", "45"), "NZD": ("20", "55"), "SGD": ("15", "45"),
    "HKD": ("90", "270")}
BOOKING = ("Required", "Recommended", "Not needed")

BOOK_AHEAD = ("Required", "Recommended")
# Hours that sound shut on Mondays: the item must then say so itself (closed_mon true or false),
# because the "Open Mondays" filter trusts that field and not the wording.
MONDAY_HINT = re.compile(r"closed (on )?mon|\b(tue|wed|thu|fri|sat|sun)[a-z]*-(sat|sun)", re.I)
FULL_DATE = re.compile(r"\b\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) 20\d{2}\b")
SOON_DAYS = 14

# Home page headings, in this order; a new country needs a line here (the build fails without it).
REGIONS = {
    "Europe": ("Austria", "Belgium", "Croatia", "Czechia", "Denmark", "Estonia", "Finland", "France", "Germany", "Greece", "Hungary",
     "Iceland", "Ireland", "Italy", "Latvia", "Lithuania", "Malta", "Netherlands", "Norway", "Poland", "Portugal", "Slovenia", "Spain",
     "Sweden", "Switzerland", "Turkey", "United Kingdom"),
    "United States": ("United States",),
    "Canada and Latin America": ("Argentina", "Brazil", "Canada", "Colombia", "Mexico", "Peru"),
    "Asia": ("China", "India", "Indonesia", "Japan", "Singapore", "South Korea", "Taiwan", "Thailand", "Vietnam"),
    "Middle East and Africa": ("Egypt", "Morocco", "South Africa", "United Arab Emirates"),
    "Australia and New Zealand": ("Australia", "New Zealand"),
}

e = html.escape


def costs(g):
    """{tier: label} in the guide's currency, e.g. "££" -> "£10-30"."""
    c = g.get("currency", "€")
    if c in CODES:
        low, high = CODES[c]
        return {"Free": "Free", "$": f"Up to {c} {low}", "$$": f"{c} {low}-{high}", "$$$": f"Over {c} {high}"}
    low, high = CURRENCIES[c]
    return {"Free": "Free", c: f"Up to {c}{low}", c * 2: f"{c}{low}-{high}", c * 3: f"Over {c}{high}"}


def fail(msg):
    sys.exit(f"build failed: {msg}")


def load_guides():
    guides = []
    for path in sorted(p for p in CONTENT.glob("*.json") if "." not in p.stem):
        g = json.loads(path.read_text())
        for k in ("slug", "city", "country", "title", "description", "checked", "intro", "items"):
            if not g.get(k):
                fail(f"{path.name}: missing '{k}'")
        if g["slug"] != path.stem:
            fail(f"{path.name}: slug '{g['slug']}' must match the file name")
        if not any(g["country"] in countries for countries in REGIONS.values()):
            fail(f"{path.name}: country '{g['country']}' is in no region; add it to REGIONS in build.py")
        want = g.get("count", 50)
        if len(g["items"]) != want:
            fail(f"{path.name}: {len(g['items'])} items, expected {want}")
        if g.get("currency", "€") not in {**CURRENCIES, **CODES}:
            fail(f"{path.name}: unknown currency '{g['currency']}'")
        names = set()
        for i, it in enumerate(g["items"], 1):
            for k in REQUIRED:
                if not it.get(k):
                    fail(f"{path.name} #{i} {it.get('name', '?')}: missing '{k}'")
            if it["cost"] not in costs(g):
                fail(f"{path.name} #{i}: unknown cost '{it['cost']}'")
            if it.get("booking", BOOKING[0]) not in BOOKING:
                fail(f"{path.name} #{i} {it['name']}: unknown booking '{it['booking']}'")
            if MONDAY_HINT.search(it.get("hours", "")) and "closed_mon" not in it:
                fail(f"{path.name} #{i} {it['name']}: hours suggest it may be closed on Mondays; set 'closed_mon' to true or false")
            if it["name"] in names:
                fail(f"{path.name}: duplicate item '{it['name']}'")
            names.add(it["name"])
        for plan in g.get("plans", []):
            for day in plan["days"]:
                for stop in day["stops"]:
                    if stop not in names:
                        fail(f"{path.name}: plan '{plan['title']}' stops at '{stop}', which is not in the list")
        img_path = CONTENT / f"{g['slug']}.images.json"
        g["_images"] = json.loads(img_path.read_text()) if img_path.exists() else {}
        guides.append(g)
    if not guides:
        fail("no guides in content/")
    return guides


def dated_facts(guides, today):
    """Lines for every full date in a guide's facts that has passed or falls within SOON_DAYS."""
    lines = []
    for g in guides:
        texts = [(f"#{i} {it['name']}", k, it.get(k) or "") for i, it in enumerate(g["items"], 1)
                 for k in ("hours", "price", "booking", "book_how", "why", "tip")]
        texts += [("quick facts", k, v) for k, v in g.get("quick", [])]
        for where, k, text in texts:
            for d in FULL_DATE.findall(text):
                left = (datetime.strptime(d, "%d %b %Y").date() - today).days
                if left <= SOON_DAYS:
                    lines.append(f"{g['slug']} {where}, {k}: {d} {'has passed' if left < 0 else f'is in {left} day(s)'}")
    return lines


FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
         '<link href="https://fonts.googleapis.com/css2?family=Geist:wght@400;500;600;700;800&family=Geist+Mono:wght@500&display=swap" rel="stylesheet">')

CSS = """
:root,[data-mode=dark]{--bg:#000;--fg:#fff;--fg2:rgba(255,255,255,.7);--fg3:rgba(255,255,255,.55);--panel:#000;--panel-h:#0a0a0a;--border:#1a1a1a;--border-h:#333;--surface:#111;--surface2:#1a1a1a;
--accent:#22c55e;--accent-text:#22c55e;--accent-on:#000;--tint:rgba(34,197,94,.1);--tint2:rgba(34,197,94,.2);--glow:rgba(34,197,94,.35);color-scheme:dark}
[data-mode=light]{--bg:#fff;--fg:#0f172a;--fg2:rgba(15,23,42,.7);--fg3:rgba(15,23,42,.65);--panel:#fff;--panel-h:#f8fafc;--border:#e2e8f0;--border-h:#cbd5e1;--surface:#f1f5f9;--surface2:#e2e8f0;
--accent-text:#137036;--tint:rgba(34,197,94,.1);--tint2:rgba(34,197,94,.18);--glow:rgba(34,197,94,.25);color-scheme:light}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.6 Geist,ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;-webkit-font-smoothing:antialiased}
a{color:inherit;text-decoration:none}
p a,.prose a{color:var(--accent-text);text-decoration:underline;text-underline-offset:2px}
#bg{position:fixed;inset:0;width:100%;height:100%;pointer-events:none;z-index:0}
.page{position:relative;z-index:1}
.wrap{max-width:1120px;margin:0 auto;padding:0 24px}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
/* header */
header.top{position:sticky;top:0;z-index:20;background:color-mix(in srgb,var(--bg) 82%,transparent);backdrop-filter:blur(10px);border-bottom:1px solid var(--border)}
header.top .wrap{display:flex;align-items:center;gap:24px;height:68px}
.brand{font-weight:700;font-size:20px;letter-spacing:-.01em}
.brand b{color:var(--accent);font-weight:700}
nav.main{display:flex;gap:20px;margin-left:auto;font-size:15px}
nav.main details{position:relative}nav.main summary{cursor:pointer;padding:8px 4px;list-style:none}nav.main summary::-webkit-details-marker{display:none}nav.main summary::after{content:" ▾";color:var(--accent-text)}
nav.main .menu{position:absolute;right:0;top:44px;width:min(330px,88vw);max-height:calc(100vh - 80px);overflow-y:auto;display:grid;grid-template-columns:1fr 1fr;background:var(--bg);border:1px solid var(--border-h);border-radius:12px;padding:6px}
nav.main .menu a{padding:9px 14px;border-radius:8px}nav.main .menu a:hover{background:var(--surface)}
nav.main a{color:var(--fg)}nav.main a:hover,nav.main a.on{color:var(--accent-text)}
.mode{width:40px;height:40px;border-radius:50%;display:grid;place-items:center;padding:0;background:var(--tint);color:var(--accent-text);border:1px solid var(--tint2);cursor:pointer}
.mode:hover{border-color:var(--accent)}
[data-mode=dark] .mode .moon,[data-mode=light] .mode .sun{display:none}
.btn{display:inline-flex;align-items:center;gap:8px;font:600 15px Geist,sans-serif;border-radius:10px;padding:10px 16px;border:1px solid var(--border-h);background:transparent;color:var(--fg);cursor:pointer;transition:all .15s}
.btn:hover{border-color:var(--accent);color:var(--accent-text)}
.btn.primary{background:var(--accent);border-color:var(--accent);color:var(--accent-on);box-shadow:0 0 18px var(--glow)}
.btn.primary:hover{filter:brightness(1.08);color:var(--accent-on)}
/* hero */
.hero{padding:64px 0 28px;text-align:center}
.crumbs{font:500 13px "Geist Mono",monospace;color:var(--fg3);letter-spacing:.04em;text-transform:uppercase}
.crumbs a:hover{color:var(--accent-text)}
h1{font-size:clamp(34px,6vw,60px);line-height:1.05;letter-spacing:-.03em;font-weight:800;margin:14px 0 10px}
h1 .g{color:var(--accent)}
.sub{color:var(--accent-text);font-size:clamp(18px,2.4vw,22px);font-weight:500;margin:0 0 14px}
.lede{color:var(--fg2);max-width:720px;margin:0 auto 18px;font-size:17px}
.checks{display:flex;flex-wrap:wrap;justify-content:center;gap:8px 22px;color:var(--fg3);font-size:15px;margin:0;padding:0;list-style:none}
.checks li::before{content:"✓ ";color:var(--accent)}
.checks b{color:var(--fg);font-weight:600}
/* quick facts */
.facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin:34px 0}
.fact{background:var(--panel);border:1px solid var(--border);border-radius:12px;padding:16px}
.fact h3{margin:0 0 4px;font:500 12px "Geist Mono",monospace;letter-spacing:.06em;text-transform:uppercase;color:var(--accent-text)}
.fact p{margin:0;color:var(--fg2);font-size:14.5px;line-height:1.5}
/* filters */
.filters{position:sticky;top:68px;z-index:10;background:color-mix(in srgb,var(--bg) 88%,transparent);backdrop-filter:blur(10px);padding:14px 0;display:flex;flex-wrap:wrap;align-items:center;gap:8px;border-bottom:1px solid var(--border)}
.filters .lbl{color:var(--fg3);font-size:14px;margin-right:4px}
.pill{font:500 14px Geist,sans-serif;border:1px solid var(--border-h);background:var(--surface);color:var(--fg);border-radius:999px;padding:5px 13px;cursor:pointer;transition:all .15s}
.pill small{color:var(--fg3);font-size:12px;margin-left:2px}
.pill:hover{border-color:var(--accent)}
.pill[aria-pressed=true]{background:var(--tint2);border-color:var(--accent);color:var(--accent-text)}
.filters select{font:500 14px Geist,sans-serif;border:1px solid var(--border-h);background:var(--surface);color:var(--fg);border-radius:999px;padding:5px 10px;cursor:pointer}
.filters select.on{border-color:var(--accent);color:var(--accent-text)}
.none{text-align:center;color:var(--fg2);padding:40px 0}
.count{color:var(--fg3);font-size:14px;margin:16px 0 0}
/* items */
ol.list{list-style:none;padding:0;margin:18px 0 0;display:grid;gap:20px;scroll-margin-top:176px}
.tg{display:none}
.item{position:relative;display:grid;grid-template-columns:minmax(0,5fr) minmax(0,7fr);background:var(--panel);border:1px solid var(--border);border-radius:16px;overflow:hidden;transition:border-color .2s,box-shadow .2s;scroll-margin-top:176px}
.item:hover{border-color:var(--border-h)}
.item.top3{border-color:color-mix(in srgb,var(--accent) 55%,var(--border))}
.item.top3:hover{box-shadow:0 0 28px var(--tint2)}
.media{position:relative;background:var(--surface);min-height:260px}
.media img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.media .ph{position:absolute;inset:0;display:grid;place-items:center;color:var(--fg3);font-size:14px}
.rank{position:absolute;top:14px;left:14px;min-width:46px;height:46px;padding:0 10px;border-radius:999px;background:var(--accent);color:#000;font:800 20px Geist,sans-serif;display:grid;place-items:center;box-shadow:0 4px 18px rgba(0,0,0,.45)}
.credit{position:absolute;left:0;right:0;bottom:0;padding:18px 10px 6px;font-size:11px;color:rgba(255,255,255,.8);background:linear-gradient(transparent,rgba(0,0,0,.7));white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.credit a{text-decoration:underline}
.body{padding:22px 24px 22px}
.feat{display:inline-flex;align-items:center;gap:6px;font-size:12.5px;color:var(--accent-text);background:var(--tint);border:1px solid var(--tint2);padding:2px 10px;border-radius:999px;margin-bottom:10px}
.item h2{font-size:24px;line-height:1.2;letter-spacing:-.015em;margin:0 0 10px;font-weight:700}
.tags{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 12px;padding:0;list-style:none}
.tags li{font-size:12.5px;color:var(--fg2);background:var(--surface);border:1px solid var(--border);border-radius:999px;padding:1px 10px}
.tags li.c{color:var(--accent-text);border-color:var(--tint2);background:var(--tint)}
.why{color:var(--fg2);margin:0 0 14px}
dl.info{display:grid;grid-template-columns:auto 1fr;gap:8px 14px;margin:0 0 14px;padding:14px;border-radius:12px;background:var(--surface);border:1px solid var(--border);font-size:14.5px}
dl.info dt{font:500 11.5px "Geist Mono",monospace;letter-spacing:.06em;text-transform:uppercase;color:var(--fg3);padding-top:3px}
dl.info dd{margin:0;color:var(--fg)}
.tip{border-left:3px solid var(--accent);background:var(--tint);border-radius:0 10px 10px 0;padding:10px 14px;font-size:14.5px;color:var(--fg2);margin:0 0 16px}
.tip b{color:var(--accent-text)}
.actions{display:flex;flex-wrap:wrap;gap:10px}
.actions .btn{font-size:14px;padding:8px 14px}
.report{display:inline-block;margin-top:14px;font-size:13px;color:var(--fg3);text-decoration:underline;text-underline-offset:2px}
.report:hover{color:var(--accent-text)}
.subs{display:flex;flex-wrap:wrap;justify-content:center;gap:10px;margin:20px 0 0}
/* itinerary and booking pages */
.narrow{max-width:760px;margin:0 auto}
.sec{font-size:28px;letter-spacing:-.02em;margin:48px 0 12px;scroll-margin-top:90px}
.n{display:inline-grid;place-items:center;min-width:28px;height:28px;padding:0 6px;margin-right:10px;border-radius:999px;background:var(--accent);color:#000;font-weight:800;font-size:13px}
.slots,.stops{list-style:none;padding:0;margin:0;display:grid;gap:12px}
.slot,.day{background:var(--panel);border:1px solid var(--border);border-radius:16px;padding:18px 20px;scroll-margin-top:90px}
.day{margin:14px 0}.day .dt{font-size:20px;margin:0 0 14px}
.slot h3,.stops h3{margin:0;font-size:17px}.slot h3 a:hover,.stops h3 a:hover{color:var(--accent-text)}
.slot p,.day p{color:var(--fg2);margin:8px 0 14px}.slot .price{color:var(--fg);margin-bottom:0}.stops p{margin:2px 0 0 38px;font-size:14.5px}.day>.stops{margin-bottom:14px}
.walkin{columns:2 240px;padding-left:20px;color:var(--fg2)}.walkin a:hover{color:var(--accent-text)}
dd a{color:var(--accent-text);text-decoration:underline;text-underline-offset:2px}
/* home */
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:18px;margin:14px 0 10px}
.find{display:flex;align-items:center;gap:14px;margin:34px 0 0}
.find input{flex:1;max-width:420px;font:inherit;font-size:16px;color:var(--fg);background:var(--surface);border:1px solid var(--border-h);border-radius:999px;padding:11px 18px}
.find input:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
.find span{color:var(--fg3);font-size:14px;white-space:nowrap}
.find[hidden],.place[hidden],.card[hidden],.nohit[hidden]{display:none}
.region{margin:34px 0 0;font-size:24px;font-weight:700}
.card{display:block;background:var(--panel);border:1px solid var(--border);border-radius:16px;overflow:hidden;transition:all .2s}
.card:hover{border-color:var(--accent);box-shadow:0 0 28px var(--tint2)}
.card .img{aspect-ratio:16/9;background:var(--surface)}.card .img img{width:100%;height:100%;object-fit:cover;object-position:50% 15%;display:block}
.card .t{padding:16px 18px}
.card h3{margin:0 0 2px;font-size:22px;font-weight:700}
.card p{margin:0;color:var(--fg3);font-size:14px}
/* footer */
footer{border-top:1px solid var(--border);margin-top:64px;padding:36px 0 48px;font-size:14px;color:var(--fg3)}
footer .cols{display:grid;grid-template-columns:2fr 1fr;gap:24px}
footer .all{margin-bottom:28px}footer .all ul{display:block;columns:150px;column-gap:24px}footer .all li{margin-bottom:6px;break-inside:avoid}
footer h3{color:var(--fg);font-size:14px;font-weight:600;margin:0 0 10px}
footer a:hover{color:var(--accent-text)}
footer ul{list-style:none;margin:0;padding:0;display:grid;gap:6px}
[hidden]{display:none!important}
@media (max-width:820px){.filters{flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;-webkit-overflow-scrolling:touch}.filters::-webkit-scrollbar{display:none}.filters .lbl{display:none}.pill{flex:none}.item{grid-template-columns:1fr}.media{min-height:0;aspect-ratio:16/10}footer .cols{grid-template-columns:1fr}.filters{top:68px}
.hero{padding:28px 0 16px}.lede{font-size:16px}.facts{display:flex;overflow-x:auto;margin:16px -24px;padding:0 24px;scrollbar-width:none}.facts::-webkit-scrollbar{display:none}.fact{flex:0 0 220px;padding:12px 14px}
/* compact rows: only with JS (class js), so the full list still shows without it */
ol.list,.item{scroll-margin-top:140px}
.js ol.list{gap:10px}
.js .tg{position:absolute;z-index:3;display:flex;align-items:center;justify-content:flex-end;padding:0 14px;inset:0;width:100%;background:none;border:0;border-radius:16px;color:var(--fg3);cursor:pointer}
.js .tg:focus-visible{outline-offset:-3px}
.js .tg svg{transition:transform .15s}
.js .item.open .tg{inset:12px 12px auto auto;width:44px;height:44px;padding:0;justify-content:center;border-radius:50%;background:rgba(0,0,0,.65);color:#fff}
.js .item.open .tg svg{transform:rotate(180deg)}
.js .item:not(.open){grid-template-columns:104px 1fr}
.js .item:not(.open) .media{aspect-ratio:auto;min-height:104px}
.js .item:not(.open) .rank{top:8px;left:8px;min-width:30px;height:30px;padding:0 7px;font-size:14px}
.js .item:not(.open) .body{padding:12px 42px 12px 14px;align-self:center}
.js .item:not(.open) h2{font-size:17px;margin-bottom:8px}
.js .item:not(.open) .tags{margin:0}
.js .item:not(.open) :is(.more,.feat,.credit,.tags .c){display:none}}
"""

# Vanilla port of gitGood's ParticleBackground: drifting dots in three layers, accent-coloured
# links between near neighbours, mouse push. Starts when idle, pauses when hidden, static under
# reduced motion.
BG_JS = """
(()=>{const c=document.getElementById('bg'),x=c.getContext('2d');if(!x)return;const R=matchMedia('(prefers-reduced-motion: reduce)').matches;
let W,H,P=[],m={x:-1e3,y:-1e3},raf=0,run=false;const A='#22c55e';
function size(){W=c.width=innerWidth;H=c.height=innerHeight}
function init(){size();const n=Math.max(24,Math.min(110,Math.round(W*H/(1920*1080)*110)));P=[];
for(let i=0;i<n;i++){const l=i<n*.22?0:i<n*.56?1:2,k=[.3,.6,1][l];P.push({x:Math.random()*W,y:Math.random()*H,vx:(Math.random()-.5)*.6*k,vy:(Math.random()-.5)*.6*k,
s:l===0?Math.random()*4+2:l===1?Math.random()*2.5+1:Math.random()*1.5+.5,o:l===0?Math.random()*.13+.03:l===1?Math.random()*.2+.07:Math.random()*.33+.13,
w:Math.random()<.15?'#fff':A,p:Math.random()*6.28,ps:Math.random()*.025+.008,l})}}
function draw(t){x.clearRect(0,0,W,H);const light=document.documentElement.dataset.mode==='light';
for(const p of P){if(!R){p.p+=p.ps;const dx=p.x-m.x,dy=p.y-m.y,d=Math.hypot(dx,dy),r=80+p.l*27;if(d<r&&d>0){const f=(r-d)/r*(.3+p.l*.2);p.vx+=dx/d*f*.08;p.vy+=dy/d*f*.08}
p.vx*=.985;p.vy*=.985;p.x+=p.vx+Math.sin(t*1.5+p.y*.008)*(.1+p.l*.1);p.y+=p.vy+Math.cos(t*1.2+p.x*.008)*(.1+p.l*.1);
if(p.x<-20)p.x=W+20;if(p.x>W+20)p.x=-20;if(p.y<-20)p.y=H+20;if(p.y>H+20)p.y=-20}
const s=p.s*(.25*Math.sin(p.p)+1),o=p.o*(.7+.3*Math.sin(p.p))*(light?.8:1);x.fillStyle=light&&p.w==='#fff'?'#0f172a':p.w;
x.globalAlpha=o*.15;x.beginPath();x.arc(p.x,p.y,s*3,0,6.28);x.fill();x.globalAlpha=o;x.beginPath();x.arc(p.x,p.y,s,0,6.28);x.fill()}
const L=P.filter(p=>p.l>0);x.strokeStyle=A;x.lineWidth=.8;
for(let i=0;i<L.length;i++)for(let j=i+1;j<L.length;j++){const a=L[i],b=L[j],d=Math.hypot(a.x-b.x,a.y-b.y);if(d<107){x.globalAlpha=(1-d/107)*.17;x.beginPath();x.moveTo(a.x,a.y);x.lineTo(b.x,b.y);x.stroke()}}
x.globalAlpha=1}
let t=0;function loop(){t+=.008;draw(t);raf=requestAnimationFrame(loop)}
function start(){if(run||R)return;run=true;loop()}function stop(){run=false;cancelAnimationFrame(raf)}
init();addEventListener('resize',()=>{size();if(R)draw(0)});addEventListener('mousemove',ev=>{m={x:ev.clientX,y:ev.clientY}});
const go=()=>{if(R){draw(0);return}if(!document.hidden)start();document.addEventListener('visibilitychange',()=>document.hidden?stop():start())};
const idle=()=>('requestIdleCallback'in window?requestIdleCallback(go,{timeout:3000}):setTimeout(go,1200));document.readyState==='complete'?idle():addEventListener('load',idle,{once:true})})();
document.querySelector('.mode')?.addEventListener('click',()=>{const d=document.documentElement,n=d.dataset.mode==='light'?'dark':'light';d.dataset.mode=n;try{localStorage.setItem('mode',n)}catch(_){}});
"""

_SVG = 'width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"'
# The icon shows the mode a click switches to.
MODE_ICONS = (f'<svg class="sun" {_SVG}><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>'
              f'<svg class="moon" {_SVG}><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg>')
CHEVRON = f'<svg {_SVG}><path d="M6 9l6 6 6-6"/></svg>'

MODE_BOOT = "<script>document.documentElement.classList.add('js');try{var m=localStorage.getItem('mode');if(m)document.documentElement.dataset.mode=m}catch(_){}</script>"

# Filters combine (free + open Mondays + one area ...) and live in the query string, so a filtered
# list can be shared. On phones the rows are collapsed; the .tg button or an #item link opens one.
FILTER_JS = """
(()=>{const $=s=>[...document.querySelectorAll(s)],pills=$('.filters .pill'),area=document.querySelector('.filters select'),items=$('li.item'),
count=document.getElementById('shown'),none=document.querySelector('.none'),list=document.querySelector('ol.list'),flags=['free','book','mon'];
let st={};const q=new URLSearchParams(location.search);
flags.forEach(f=>{if(q.get(f)==='1')st[f]=1});
if(pills.some(b=>b.dataset.cat&&b.dataset.cat===q.get('cat')))st.cat=q.get('cat');
if([...area.options].some(o=>o.value&&o.value===q.get('area')))st.area=q.get('area');
function apply(){let n=0;items.forEach(li=>{const d=li.dataset,show=flags.every(f=>!st[f]||d[f]==='1')&&(!st.cat||d.cat===st.cat)&&(!st.area||d.area===st.area);li.hidden=!show;if(show)n++});
count.textContent=n;none.hidden=n>0;area.value=st.area||'';area.classList.toggle('on',!!st.area);
pills.forEach(b=>b.setAttribute('aria-pressed',b.dataset.cat?st.cat===b.dataset.cat:b.dataset.f==='all'?!Object.keys(st).length:!!st[b.dataset.f]))}
function changed(){apply();const p=new URLSearchParams(location.search);[...flags,'cat','area'].forEach(k=>st[k]?p.set(k,st[k]):p.delete(k));
const s=p.toString();history.replaceState(null,'',location.pathname+(s?'?'+s:''));
if(list.getBoundingClientRect().top<0)(none.hidden?list:none.parentNode).scrollIntoView({behavior:'instant'})}
function toggle(k,v){if(st[k]===v)delete st[k];else st[k]=v}
pills.forEach(b=>b.addEventListener('click',()=>{const d=b.dataset;if(d.cat)toggle('cat',d.cat);else if(d.f==='all')st={};else toggle(d.f,1);changed()}));
area.addEventListener('change',()=>{if(area.value)st.area=area.value;else delete st.area;changed()});
none.querySelector('button').addEventListener('click',()=>{st={};changed();pills[0].focus()});
function open(li,on){li.classList.toggle('open',on);li.querySelector('.tg').setAttribute('aria-expanded',on);const im=li.querySelector('.media img');if(on&&im&&im.srcset)im.sizes='100vw'}
items.forEach(li=>li.querySelector('.tg').addEventListener('click',()=>open(li,!li.classList.contains('open'))));
function hash(){const li=items.find(x=>'#'+x.id===location.hash);if(!li)return;if(li.hidden){st={};const h=location.hash;changed();history.replaceState(null,'',location.pathname+h)}open(li,true);li.scrollIntoView({behavior:'instant'})}
apply();hash();addEventListener('hashchange',hash)})();
"""


def report_link(where):
    """A prefilled email; `where` names the guide and place."""
    return f"mailto:{SITE['report_email']}?" + urllib.parse.urlencode(
        {"subject": f"Mistake: {where}", "body": "What is wrong, and where can we check it (a link helps)?\r\n\r\n"}, quote_via=urllib.parse.quote)


def page(title, description, path, body, guides, jsonld=None, script="", og_image=None):
    url = SITE["url"].rstrip("/") + path
    # "<" escaped so text containing "</script>" cannot end the block early (JSON parsers read \u003c as "<")
    ld_json = json.dumps(jsonld, ensure_ascii=False).replace("<", "\\u003c") if jsonld else ""
    ld = f'<script type="application/ld+json">{ld_json}</script>' if jsonld else ""
    og = f'<meta property="og:image" content="{e(SITE["url"].rstrip("/") + og_image)}">' if og_image else ""
    nav = "".join(f'<a href="/{g["slug"]}/"{" class=on" if path.startswith("/" + g["slug"] + "/") else ""}>{e(g["city"])}</a>' for g in sorted(guides, key=lambda g: plain(g["city"])))
    guide_links = "".join(f'<li><a href="{u}">{e(t)}</a></li>' for g in guides
                          for u, t in [(f"/{g['slug']}/", f"{g['city']}")] + [(u, f"{g['city']}: {t.lower()}" if t.startswith("What") else t) for u, t in subpages(g) if path.startswith(f"/{g['slug']}/")])
    return f"""<!doctype html>
<html lang="en" data-mode="dark"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">{MODE_BOOT}
<title>{e(title)}</title><meta name="description" content="{e(description)}"><link rel="canonical" href="{e(url)}">
<meta property="og:type" content="article"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(description)}"><meta property="og:url" content="{e(url)}">{og}
<meta name="twitter:card" content="summary_large_image"><meta name="theme-color" content="#000000">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='8' fill='%23000'/%3E%3Cpath d='M16 5l5 11-5 11-5-11z' fill='%2322c55e'/%3E%3C/svg%3E">
{FONTS}<style>{CSS}</style>{ld}</head>
<body><canvas id="bg" aria-hidden="true"></canvas><div class="page">
<header class="top"><div class="wrap"><a class="brand" href="/">{SITE['brand_html']}</a><nav class="main" aria-label="Guides"><details><summary>Cities</summary><div class="menu">{nav}</div></details></nav>
<button class="mode" type="button" aria-label="Switch light or dark mode" title="Light / dark">{MODE_ICONS}</button></div></header>
<main class="wrap">{body}</main>
<footer><div class="wrap all"><h3>Guides</h3><ul>{guide_links}</ul></div><div class="wrap cols"><div><a class="brand" href="/">{SITE['brand_html']}</a><p>{SITE['footer']}</p><p><a class="report" href="{e(report_link(title))}">Report a mistake</a></p></div>
<div><h3>More from Nobler Works</h3><ul><li><a href="https://gitgood.dev">gitGood.dev</a></li><li><a href="https://semantix.chat">Semantix</a></li><li><a href="https://noblerworks.com">noblerworks.com</a></li></ul></div></div></footer>
</div><script>{BG_JS}{script}</script></body></html>
"""


FIND_JS = """
(function(){var box=document.querySelector('.find'),inp=box.querySelector('input'),out=box.querySelector('span'),none=document.querySelector('.nohit');
box.hidden=false;
function norm(s){return s.normalize('NFD').replace(/[\\u0300-\\u036f]/g,'').toLowerCase()}
inp.addEventListener('input',function(){var qs=norm(inp.value).split(/\\s+/).filter(Boolean),n=0;
document.querySelectorAll('.place').forEach(function(sec){var any=false;
sec.querySelectorAll('.card').forEach(function(c){var ws=(c.dataset.q+' '+sec.dataset.q).split(' ');
var ok=qs.every(function(q){return ws.some(function(w){return w.indexOf(q)===0})});c.hidden=!ok;if(ok){any=true;n++}});sec.hidden=!any});
out.textContent=n===1?'1 guide':n+' guides';none.hidden=n>0})})();
"""


def plain(s):
    """Lower case without accents: what the home page search compares."""
    return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c)).lower()


def maps_query(it, g):
    return f"{it['name']}, {it['address']}" if it.get("address") else f"{it['name']}, {g['city']}"


def maps_url(it, g):
    return "https://www.google.com/maps/search/?api=1&query=" + urllib.parse.quote(maps_query(it, g))


def link_numbers(text):
    """"(number 17)" in a tip links to that item."""
    return re.sub(r"\bnumber (\d+)", r'<a href="#\1">number \1</a>', text)


def subpages(g):
    """[(path, label)] of the extra pages this guide has the data for."""
    out = []
    if g.get("plans"):
        out.append((f"/{g['slug']}/itinerary/", f"{g['city']} in {len(g['plans'][0]['days'])} to {len(g['plans'][-1]['days'])} days"))
    if any(it.get("book_how") for it in g["items"]):
        out.append((f"/{g['slug']}/book-ahead/", "What to book ahead"))
    return out


def subpage(g, guides, path, h1, sub, lede, body, title, description):
    checked = date.fromisoformat(g["checked"]).strftime("%-d %b %Y")
    first = g["_images"].get(g["items"][0]["name"])
    links = "".join(f'<a class="btn" href="{u}">{e(t)}</a>' for u, t in [(f"/{g['slug']}/", f"{g['city']}")] + subpages(g) if u != path)
    doc = f"""<section class="hero"><div class="crumbs"><a href="/">Guides</a> / <a href="/{g['slug']}/">{e(g['city'])}</a></div>
<h1>{h1}</h1><p class="sub">{e(sub)}</p><p class="lede">{e(lede)}</p>
<ul class="checks"><li>Checked <b>{checked}</b></li></ul><div class="subs">{links}</div></section>
<div class="narrow">{body}</div>"""
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": n, "name": name, "item": SITE["url"].rstrip("/") + u}
        for n, (name, u) in enumerate([("Guides", "/"), (g["city"], f"/{g['slug']}/"), (title, path)], 1)]}
    return path, page(f"{title} ({g['checked'][:4]}) | {SITE['brand']}", description, path, doc, guides, crumbs,
                      og_image=f"/img/{g['slug']}/{first['file']}" if first else None)


def book_page(g, guides):
    """Every place that needs or rewards a booking, from the same facts as the main list."""
    tiers, slug, city = costs(g), g["slug"], g["city"]

    def row(i, it):
        how = it.get("book_how") or ("Book on the official site." if it.get("url") else "Reserve with the place directly.")
        link = f'<a class="btn primary" href="{e(it["url"])}" rel="noopener" target="_blank">Official site ↗</a>' if it.get("url") else ""
        return f"""<li class="slot" id="{i}"><h3><a href="/{slug}/#{i}"><span class="n">{i}</span>{e(it['name'])}</a></h3>
<p class="price">{e(it.get('price') or tiers[it['cost']])}</p><p>{e(how)}</p>{link}</li>"""
    items = list(enumerate(g["items"], 1))
    body = ""
    for level, head in (("Required", "You need a booking"), ("Recommended", "Book if you can")):
        rows = "".join(row(i, it) for i, it in items if it.get("booking") == level)
        if rows:
            body += f'<h2 class="sec">{head}</h2><ul class="slots">{rows}</ul>'
    walk = "".join(f'<li><a href="/{slug}/#{i}">{e(it["name"])}</a></li>' for i, it in items if it.get("booking") == "Not needed")
    if walk:
        body += f'<h2 class="sec">Just turn up</h2><ul class="walkin">{walk}</ul>'
    need = sum(1 for it in g["items"] if it.get("booking") == "Required")
    return subpage(g, guides, f"/{slug}/book-ahead/", f'What to Book Ahead in <span class="g">{e(city)}</span>',
                   "What sells out, when tickets open and what to do if you miss them",
                   f"Of our top {len(items)} places in {city}, {need} need a booking and {sum(1 for it in g['items'] if it.get('booking') == 'Recommended')} are easier with one. Buy on the official sites linked here.",
                   body, f"What to Book Ahead in {city}",
                   f"Which {city} sights need a booking, when tickets go on sale, what they cost and what to do if they are sold out. Official links for each.")


def day_map(stops, g):
    """Google Maps directions through a day's stops, in order."""
    q = [maps_query(it, g) for it in stops]
    params = {"api": "1", "origin": q[0], "destination": q[-1]}
    if q[1:-1]:
        params["waypoints"] = "|".join(q[1:-1])
    return "https://www.google.com/maps/dir/?" + urllib.parse.urlencode(params, quote_via=urllib.parse.quote)


def itinerary_page(g, guides):
    slug, city, by_name = g["slug"], g["city"], {it["name"]: (i, it) for i, it in enumerate(g["items"], 1)}
    body = '<div class="subs">' + "".join(f'<a class="btn" href="#plan-{n}">{e(p["title"])}</a>' for n, p in enumerate(g["plans"], 1)) + "</div>"
    for n, p in enumerate(g["plans"], 1):
        body += f'<h2 class="sec" id="plan-{n}">{e(city)} in {e(p["title"])}</h2><p class="why">{e(p["intro"])}</p>'
        for d, day in enumerate(p["days"], 1):
            stops = [by_name[s] for s in day["stops"]]
            rows = "".join(f"""<li><h3><a href="/{slug}/#{i}"><span class="n">{i}</span>{e(it['name'])}</a></h3>
<p>{e(it['area'])} · {e(it['time'])}{' · Book ahead' if it.get('booking') in BOOK_AHEAD else ''}</p></li>""" for i, it in stops)
            shut = [it["name"] for _, it in stops if it.get("closed_mon")]
            mon = f'<p class="tip"><b>Closed Mondays:</b> {e(", ".join(shut))}</p>' if shut else ""
            body += (f'<section class="day"><h3 class="dt">Day {d}: {e(day["title"])}</h3><ol class="stops">{rows}</ol>'
                     f'<p>{e(day["note"])}</p>{mon}<a class="btn" href="{e(day_map([it for _, it in stops], g))}" rel="noopener" target="_blank">See the route in Google Maps</a></section>')
    names = " or ".join(filter(None, [", ".join(p["title"] for p in g["plans"][:-1]), g["plans"][-1]["title"]]))
    return subpage(g, guides, f"/{slug}/itinerary/", f'{e(city)} in <span class="g">{e(names)}</span>',
                   "Day plans grouped by area, so you walk more and commute less",
                   f"Each stop links to its hours, price and tip in our {city} list. The numbers are its rank there.",
                   body, f"{city} Itinerary: {names}",
                   f"{city} in {names}: day plans grouped by area, with what to book ahead, what closes on Mondays and a map route for each day.")


def guide_page(g, guides):
    items, imgs, slug = g["items"], g["_images"], g["slug"]
    tiers, subs = costs(g), subpages(g)
    cats = []
    for it in items:
        if it["cat"] not in cats:
            cats.append(it["cat"])
    free = sum(1 for it in items if it["cost"] == "Free")
    book = sum(1 for it in items if it.get("booking") in BOOK_AHEAD)
    mon = sum(1 for it in items if not it.get("closed_mon"))
    pills = [f'<button class="pill" type="button" data-f="all" aria-pressed="true">All <small>{len(items)}</small></button>',
             f'<button class="pill" type="button" data-f="free" aria-pressed="false">Free <small>{free}</small></button>',
             f'<button class="pill" type="button" data-f="book" aria-pressed="false">Book ahead <small>{book}</small></button>',
             f'<button class="pill" type="button" data-f="mon" aria-pressed="false">Open Mondays <small>{mon}</small></button>',
             '<select aria-label="Area"><option value="">All areas</option>'
             + "".join(f'<option value="{e(a)}">{e(a)}</option>' for a in sorted({it["area"] for it in items})) + "</select>"]
    for c in cats:
        n = sum(1 for it in items if it["cat"] == c)
        pills.append(f'<button class="pill" type="button" data-cat="{e(c)}" aria-pressed="false">{e(c)} <small>{n}</small></button>')

    lis = []
    for i, it in enumerate(items, 1):
        im = imgs.get(it["name"])
        if im:
            artist = e(im["artist"])
            lic = f'<a href="{e(im["license_url"])}" rel="noopener license" target="_blank">{e(im["license"])}</a>' if im.get("license_url") else e(im["license"])
            src = f"/img/{slug}/{e(im['file'])}"
            # phones show a small square until the row is opened, so give them the 320px copy
            small = (f' srcset="/img/{slug}/t/{e(im["file"])} 320w, {src} 900w" sizes="(max-width:820px) 106px, 460px"'
                     if (ROOT / "site" / "img" / slug / "t" / im["file"]).exists() else "")
            media = (f'<img src="{src}"{small} alt="{e(it["name"])}" loading="{"eager" if i <= 2 else "lazy"}" decoding="async">'
                     f'<div class="credit">Photo: <a href="{e(im["source"])}" rel="noopener" target="_blank">{artist}</a>, {lic}</div>')
        else:
            media = '<div class="ph">Photo coming soon</div>'
        rows = []
        if it.get("address"):
            rows.append(("Address", e(it["address"])))
        rows.append(("Hours", e(it.get("hours") or "Check the official site")))
        rows.append(("Cost", e(it.get("price") or tiers[it["cost"]])))
        if it.get("booking"):
            how = f' (<a href="/{slug}/book-ahead/#{i}">how to book</a>)' if it.get("book_how") else ""
            rows.append(("Booking", e(it["booking"]) + how))
        rows.append(("Time", e(it["time"])))
        info = "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in rows)
        acts = [f'<a class="btn primary" href="{e(maps_url(it, g))}" rel="noopener" target="_blank">Open in Google Maps</a>']
        if it.get("url"):
            acts.append(f'<a class="btn" href="{e(it["url"])}" rel="noopener" target="_blank">Official site ↗</a>')
        feat = '<div class="feat">★ Top 3 in ' + e(g["city"]) + "</div>" if i <= 3 else ""
        lis.append(f"""<li class="item{' top3' if i <= 3 else ''}" id="{i}" data-cat="{e(it['cat'])}" data-area="{e(it['area'])}" data-free="{int(it['cost'] == 'Free')}" data-book="{int(it.get('booking') in BOOK_AHEAD)}" data-mon="{int(not it.get('closed_mon'))}">
<button class="tg" type="button" aria-expanded="false" aria-controls="d{i}" aria-label="Details: {e(it['name'])}">{CHEVRON}</button>
<div class="media">{media}<div class="rank">{i}</div></div>
<div class="body">{feat}<h2>{e(it['name'])}</h2>
<ul class="tags"><li class="c">{e(it['cat'])}</li><li>{e(it['area'])}</li><li>{e(tiers[it['cost']])}</li>{'<li>Book ahead</li>' if it.get('booking') in BOOK_AHEAD else ''}</ul>
<div class="more" id="d{i}"><p class="why">{e(it['why'])}</p><dl class="info">{info}</dl>
<div class="tip"><b>Tip:</b> {link_numbers(e(it['tip']))}</div><div class="actions">{''.join(acts)}</div>
<a class="report" href="{e(report_link(f"{g['city']}, {it['name']}"))}">Report a mistake</a></div></div></li>""")

    extra = "".join(f'<a class="btn" href="{u}">{e(t)}</a>' for u, t in subs)
    extra = f'<div class="subs">{extra}</div>' if extra else ""
    quick = "".join(f'<div class="fact"><h3>{e(k)}</h3><p>{e(v)}</p></div>' for k, v in g.get("quick", []))
    checked = date.fromisoformat(g["checked"]).strftime("%-d %b %Y")
    city = e(g["city"])
    body = f"""<section class="hero"><div class="crumbs"><a href="/">Guides</a> / {e(g['country'])} / {city}</div>
<h1>Top {len(items)} Things to Do in <span class="g">{city}</span></h1>
<p class="sub">Ranked for your first trip, with hours, prices and a tip for each</p>
<p class="lede">{e(g['intro'])}</p>
<ul class="checks"><li><b>{len(items)}</b> places ranked</li><li><b>{free}</b> free</li><li>Checked <b>{checked}</b></li></ul>
{extra}</section>
{f'<div class="facts">{quick}</div>' if quick else ''}
<div class="filters" role="group" aria-label="Filter the list"><span class="lbl">Filter:</span>{''.join(pills)}</div>
<p class="count">Showing <span id="shown">{len(items)}</span> of {len(items)}. Prices and hours change; confirm on the official site before you go.</p>
<div><p class="none" hidden>No places match these filters. <button class="btn" type="button">Clear filters</button></p>
<ol class="list">{''.join(lis)}</ol></div>"""
    path = f"/{slug}/"
    base = SITE["url"].rstrip("/")
    jsonld = {
        "@context": "https://schema.org", "@type": "ItemList", "name": g["title"],
        "description": g["description"], "numberOfItems": len(items),
        "itemListElement": [{"@type": "ListItem", "position": i,
                             "item": {"@type": "TouristAttraction", "name": it["name"], "description": it["why"],
                                      "url": f"{base}{path}#{i}",
                                      **({"address": it["address"]} if it.get("address") else {}),
                                      **({"image": f"{base}/img/{slug}/{imgs[it['name']]['file']}"} if it["name"] in imgs else {})}}
                            for i, it in enumerate(items, 1)],
    }
    first = imgs.get(items[0]["name"])
    og = f"/img/{slug}/{first['file']}" if first else None
    return path, page(f"{g['title']} ({g['checked'][:4]}) | {SITE['brand']}", g["description"], path, body, guides, jsonld, FILTER_JS, og)


def home_page(guides):
    def card(g):
        first = g["_images"].get(g["items"][0]["name"])
        src = f'/img/{g["slug"]}/'
        img = (f'<img src="{src}{first["file"]}" srcset="{src}t/{first["file"]} 320w, {src}{first["file"]} 900w" sizes="(max-width:560px) 92vw, 340px"'
               ' alt="" loading="lazy" decoding="async">') if first else ""
        return (f'<a class="card" data-q="{e(plain(g["city"] + " " + g["country"]))}" href="/{g["slug"]}/"><div class="img">{img}</div><div class="t"><h3>{e(g["city"])}</h3>'
                f'<p>{e(g["country"])} · Top {len(g["items"])} things to do, ranked</p></div></a>')

    sections = []
    for region, countries in REGIONS.items():
        here = [card(g) for g in guides if g["country"] in countries]
        if here:
            sections.append(f'<section class="place" data-q="{plain(region)}"><h2 class="region">{region}</h2><div class="cards">{"".join(here)}</div></section>')
    body = f"""<section class="hero"><div class="crumbs">Free travel guides</div>
<h1>Going somewhere? <span class="g">Start here.</span></h1>
<p class="sub">{e(SITE['tagline'])}</p><p class="lede">{e(SITE['home_intro'])}</p>
<ul class="checks"><li>Ranked lists</li><li>Hours and prices</li><li>Google Maps links</li><li>Free, no sign-up</li></ul></section>
<div class="find" hidden><input type="search" aria-label="Find a city or country" placeholder="Find a city or country" autocomplete="off"><span role="status">{len(guides)} guides</span></div>
<p class="lede nohit" hidden>No guide matches that yet. Try a country or another city.</p>
{''.join(sections)}"""
    return page(f"{SITE['brand']}: {SITE['tagline']}", SITE["home_intro"], "/", body, guides, script=FIND_JS)


def main():
    every = load_guides()  # drafts are validated too, but built only with --drafts
    guides = [g for g in every if not g.get("draft") or "--drafts" in sys.argv]
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    (DIST / "index.html").write_text(home_page(guides))
    # `updated` (optional) = last edit; `checked` = the day all of the facts were checked, which visitors see
    changed = {g["slug"]: max(g["checked"], g.get("updated", "")) for g in guides}
    urls = [("/", max(changed.values()))]
    gaps = []
    for g in guides:
        path, doc = guide_page(g, guides)
        (DIST / g["slug"]).mkdir()
        (DIST / g["slug"] / "index.html").write_text(doc)
        urls.append((path, changed[g["slug"]]))
        for want, make in (("itinerary", itinerary_page), ("book-ahead", book_page)):
            if any(u.endswith(f"/{want}/") for u, _ in subpages(g)):
                sub, doc = make(g, guides)
                (DIST / g["slug"] / want).mkdir()
                (DIST / g["slug"] / want / "index.html").write_text(doc)
                urls.append((sub, changed[g["slug"]]))
        src = ROOT / "site" / "img" / g["slug"]
        if src.exists():
            shutil.copytree(src, DIST / "img" / g["slug"])
        for i, it in enumerate(g["items"], 1):
            miss = [k for k in ("photo", "hours") if (k == "photo" and it["name"] not in g["_images"]) or (k == "hours" and not it.get("hours"))]
            if miss:
                gaps.append(f"{g['slug']} #{i} {it['name']}: no {' or '.join(miss)}")
    base = SITE["url"].rstrip("/")
    (DIST / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                      + "".join(f"  <url><loc>{base}{u}</loc><lastmod>{d}</lastmod></url>\n" for u, d in urls) + "</urlset>\n")
    (DIST / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n")
    # GitHub Pages: custom domain, no Jekyll, a 404 page; IndexNow proves the site with a key file.
    (DIST / "CNAME").write_text(base.split("://", 1)[1] + "\n")
    (DIST / ".nojekyll").write_text("")
    (DIST / "404.html").write_text(page(f"Page not found | {SITE['brand']}", "Page not found.", "/404.html",
        '<section class="hero"><h1>Page not found</h1><p class="sub"><a href="/">Back to all guides</a></p></section>', guides))
    key = json.loads((ROOT / "scripts" / "seo" / "notify-search-engines.config.json").read_text())["indexNowKey"]
    (DIST / f"{key}.txt").write_text(key)
    print(f"built {len(guides)} guide(s), {sum(len(g['items']) for g in guides)} items -> {DIST}")
    if len(guides) < len(every):
        print("drafts left out: " + ", ".join(g["slug"] for g in every if g not in guides))
    if gaps:
        print(f"WARNING: {len(gaps)} item(s) incomplete:\n  " + "\n  ".join(gaps))
    dated = dated_facts(guides, date.today())
    if dated:
        print(f"RECHECK: {len(dated)} dated fact(s) passed or due within {SOON_DAYS} days:\n  " + "\n  ".join(dated))


if __name__ == "__main__":
    main()
