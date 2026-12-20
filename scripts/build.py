#!/usr/bin/env python3
"""Build the static travel-guide site from content/<slug>.json into dist/.

Each guide is one ranked list ("Top 50 Things to Do in Rome"). Per item: the editorial text, the
visit facts (address, hours, price, booking, official url) and a photo whose credit lives in
content/<slug>.images.json (from scripts/fetch_images.py). The build fails loudly on a malformed
guide (wrong item count, missing field, unknown cost tier) rather than publishing a gap, and lists
any item still missing a photo or visit facts.

Look: gitGood's (black, Geist, green accent, particle background, pill filters, light/dark toggle).

Usage: python3 scripts/build.py
"""
import html
import json
import shutil
import sys
import urllib.parse
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
DIST = ROOT / "dist"
SITE = json.loads((ROOT / "site.json").read_text())

REQUIRED = ("name", "cat", "area", "time", "cost", "why", "tip")
COSTS = {"Free": "Free", "€": "Up to €10", "€€": "€10-30", "€€€": "Over €30"}

e = html.escape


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
        want = g.get("count", 50)
        if len(g["items"]) != want:
            fail(f"{path.name}: {len(g['items'])} items, expected {want}")
        names = set()
        for i, it in enumerate(g["items"], 1):
            for k in REQUIRED:
                if not it.get(k):
                    fail(f"{path.name} #{i} {it.get('name', '?')}: missing '{k}'")
            if it["cost"] not in COSTS:
                fail(f"{path.name} #{i}: unknown cost '{it['cost']}'")
            if it["name"] in names:
                fail(f"{path.name}: duplicate item '{it['name']}'")
            names.add(it["name"])
        img_path = CONTENT / f"{g['slug']}.images.json"
        g["_images"] = json.loads(img_path.read_text()) if img_path.exists() else {}
        guides.append(g)
    if not guides:
        fail("no guides in content/")
    return guides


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
nav.main a{color:var(--fg)}nav.main a:hover,nav.main a.on{color:var(--accent-text)}
.mode{width:26px;height:26px;border-radius:50%;background:var(--accent);border:0;cursor:pointer;box-shadow:0 0 12px var(--glow)}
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
.count{color:var(--fg3);font-size:14px;margin:16px 0 0}
/* items */
ol.list{list-style:none;padding:0;margin:18px 0 0;display:grid;gap:20px}
.item{display:grid;grid-template-columns:minmax(0,5fr) minmax(0,7fr);background:var(--panel);border:1px solid var(--border);border-radius:16px;overflow:hidden;transition:border-color .2s,box-shadow .2s;scroll-margin-top:140px}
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
/* home */
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:18px;margin:30px 0 10px}
.card{display:block;background:var(--panel);border:1px solid var(--border);border-radius:16px;overflow:hidden;transition:all .2s}
.card:hover{border-color:var(--accent);box-shadow:0 0 28px var(--tint2)}
.card .img{aspect-ratio:16/9;background:var(--surface) center/cover}
.card .t{padding:16px 18px}
.card h2{margin:0 0 2px;font-size:22px;font-weight:700}
.card p{margin:0;color:var(--fg3);font-size:14px}
.soon{border-style:dashed;display:grid;place-items:center;min-height:120px;color:var(--fg3)}
/* footer */
footer{border-top:1px solid var(--border);margin-top:64px;padding:36px 0 48px;font-size:14px;color:var(--fg3)}
footer .cols{display:grid;grid-template-columns:2fr 1fr 1fr;gap:24px}
footer h3{color:var(--fg);font-size:14px;font-weight:600;margin:0 0 10px}
footer a:hover{color:var(--accent-text)}
footer ul{list-style:none;margin:0;padding:0;display:grid;gap:6px}
[hidden]{display:none!important}
@media (max-width:820px){.mode{margin-left:auto}.filters{flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;-webkit-overflow-scrolling:touch}.filters::-webkit-scrollbar{display:none}.filters .lbl{display:none}.pill{flex:none}.item{grid-template-columns:1fr}.media{min-height:0;aspect-ratio:16/10}nav.main{display:none}footer .cols{grid-template-columns:1fr}.filters{top:68px}}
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

MODE_BOOT = "<script>try{var m=localStorage.getItem('mode');if(m)document.documentElement.dataset.mode=m}catch(_){}</script>"

FILTER_JS = """
(()=>{const btns=[...document.querySelectorAll('.filters .pill')],items=[...document.querySelectorAll('li.item')],count=document.getElementById('shown');
btns.forEach(b=>b.addEventListener('click',()=>{btns.forEach(x=>x.setAttribute('aria-pressed',x===b));const f=b.dataset.f;let n=0;
items.forEach(li=>{const show=f==='all'||(f==='free'?li.dataset.cost==='Free':li.dataset.cat===f);li.hidden=!show;if(show)n++});count.textContent=n}))})();
"""


def page(title, description, path, body, guides, jsonld=None, script="", og_image=None):
    url = SITE["url"].rstrip("/") + path
    # "<" escaped so text containing "</script>" cannot end the block early (JSON parsers read \u003c as "<")
    ld_json = json.dumps(jsonld, ensure_ascii=False).replace("<", "\\u003c") if jsonld else ""
    ld = f'<script type="application/ld+json">{ld_json}</script>' if jsonld else ""
    og = f'<meta property="og:image" content="{e(SITE["url"].rstrip("/") + og_image)}">' if og_image else ""
    nav = "".join(f'<a href="/{g["slug"]}/"{" class=on" if path == "/" + g["slug"] + "/" else ""}>{e(g["city"])}</a>' for g in guides)
    guide_links = "".join(f'<li><a href="/{g["slug"]}/">Top {len(g["items"])} in {e(g["city"])}</a></li>' for g in guides)
    return f"""<!doctype html>
<html lang="en" data-mode="dark"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">{MODE_BOOT}
<title>{e(title)}</title><meta name="description" content="{e(description)}"><link rel="canonical" href="{e(url)}">
<meta property="og:type" content="article"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(description)}"><meta property="og:url" content="{e(url)}">{og}
<meta name="twitter:card" content="summary_large_image"><meta name="theme-color" content="#000000">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='8' fill='%23000'/%3E%3Cpath d='M16 5l5 11-5 11-5-11z' fill='%2322c55e'/%3E%3C/svg%3E">
{FONTS}<style>{CSS}</style>{ld}</head>
<body><canvas id="bg" aria-hidden="true"></canvas><div class="page">
<header class="top"><div class="wrap"><a class="brand" href="/">{SITE['brand_html']}</a><nav class="main" aria-label="Guides">{nav}</nav>
<button class="mode" type="button" aria-label="Switch light or dark mode" title="Light / dark"></button></div></header>
<main class="wrap">{body}</main>
<footer><div class="wrap cols"><div><a class="brand" href="/">{SITE['brand_html']}</a><p>{SITE['footer']}</p></div>
<div><h3>Guides</h3><ul>{guide_links}</ul></div>
<div><h3>More from Nobler Works</h3><ul><li><a href="https://gitgood.dev">gitGood.dev</a></li><li><a href="https://semantix.chat">Semantix</a></li><li><a href="https://noblerworks.com">noblerworks.com</a></li></ul></div></div></footer>
</div><script>{BG_JS}{script}</script></body></html>
"""


def maps_url(it, g):
    q = f"{it['name']}, {it['address']}" if it.get("address") else f"{it['name']}, {g['city']}"
    return "https://www.google.com/maps/search/?api=1&query=" + urllib.parse.quote(q)


def guide_page(g, guides):
    items, imgs, slug = g["items"], g["_images"], g["slug"]
    cats = []
    for it in items:
        if it["cat"] not in cats:
            cats.append(it["cat"])
    free = sum(1 for it in items if it["cost"] == "Free")
    pills = [f'<button class="pill" type="button" data-f="all" aria-pressed="true">All <small>{len(items)}</small></button>',
             f'<button class="pill" type="button" data-f="free" aria-pressed="false">Free <small>{free}</small></button>']
    for c in cats:
        n = sum(1 for it in items if it["cat"] == c)
        pills.append(f'<button class="pill" type="button" data-f="{e(c)}" aria-pressed="false">{e(c)} <small>{n}</small></button>')

    lis = []
    for i, it in enumerate(items, 1):
        im = imgs.get(it["name"])
        if im:
            artist = e(im["artist"])
            lic = f'<a href="{e(im["license_url"])}" rel="noopener license" target="_blank">{e(im["license"])}</a>' if im.get("license_url") else e(im["license"])
            media = (f'<img src="/img/{slug}/{e(im["file"])}" alt="{e(it["name"])}" loading="{"eager" if i <= 2 else "lazy"}" decoding="async">'
                     f'<div class="credit">Photo: <a href="{e(im["source"])}" rel="noopener" target="_blank">{artist}</a>, {lic}</div>')
        else:
            media = '<div class="ph">Photo coming soon</div>'
        rows = []
        if it.get("address"):
            rows.append(("Address", e(it["address"])))
        rows.append(("Hours", e(it.get("hours") or "Check the official site")))
        rows.append(("Cost", e(it.get("price") or COSTS[it["cost"]])))
        if it.get("booking"):
            rows.append(("Booking", e(it["booking"])))
        rows.append(("Time", e(it["time"])))
        info = "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in rows)
        acts = [f'<a class="btn primary" href="{e(maps_url(it, g))}" rel="noopener" target="_blank">Open in Google Maps</a>']
        if it.get("url"):
            acts.append(f'<a class="btn" href="{e(it["url"])}" rel="noopener" target="_blank">Official site ↗</a>')
        feat = '<div class="feat">★ Top 3 in ' + e(g["city"]) + "</div>" if i <= 3 else ""
        lis.append(f"""<li class="item{' top3' if i <= 3 else ''}" id="{i}" data-cat="{e(it['cat'])}" data-cost="{e(it['cost'])}">
<div class="media">{media}<div class="rank">{i}</div></div>
<div class="body">{feat}<h2>{e(it['name'])}</h2>
<ul class="tags"><li class="c">{e(it['cat'])}</li><li>{e(it['area'])}</li><li>{e(it['cost'])}</li></ul>
<p class="why">{e(it['why'])}</p><dl class="info">{info}</dl>
<div class="tip"><b>Tip:</b> {e(it['tip'])}</div><div class="actions">{''.join(acts)}</div></div></li>""")

    quick = "".join(f'<div class="fact"><h3>{e(k)}</h3><p>{e(v)}</p></div>' for k, v in g.get("quick", []))
    checked = date.fromisoformat(g["checked"]).strftime("%-d %b %Y")
    city = e(g["city"])
    body = f"""<section class="hero"><div class="crumbs"><a href="/">Guides</a> / {e(g['country'])} / {city}</div>
<h1>Top {len(items)} Things to Do in <span class="g">{city}</span></h1>
<p class="sub">Ranked for your first trip, with hours, prices and a tip for each</p>
<p class="lede">{e(g['intro'])}</p>
<ul class="checks"><li><b>{len(items)}</b> places ranked</li><li><b>{free}</b> free</li><li>Checked <b>{checked}</b></li></ul></section>
{f'<div class="facts">{quick}</div>' if quick else ''}
<div class="filters" role="group" aria-label="Filter the list"><span class="lbl">Filter:</span>{''.join(pills)}</div>
<p class="count">Showing <span id="shown">{len(items)}</span> of {len(items)}. Prices and hours change; confirm on the official site before you go.</p>
<ol class="list">{''.join(lis)}</ol>"""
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
    cards = []
    for g in guides:
        first = g["_images"].get(g["items"][0]["name"])
        style = f' style="background-image:url(/img/{g["slug"]}/{first["file"]})"' if first else ""
        cards.append(f'<a class="card" href="/{g["slug"]}/"><div class="img"{style}></div><div class="t"><h2>{e(g["city"])}</h2>'
                     f'<p>{e(g["country"])} · Top {len(g["items"])} things to do, ranked</p></div></a>')
    cards.append('<div class="card soon">More cities coming soon</div>')
    body = f"""<section class="hero"><div class="crumbs">Free travel guides</div>
<h1>Going somewhere? <span class="g">Start here.</span></h1>
<p class="sub">{e(SITE['tagline'])}</p><p class="lede">{e(SITE['home_intro'])}</p>
<ul class="checks"><li>Ranked lists</li><li>Hours and prices</li><li>Google Maps links</li><li>Free, no sign-up</li></ul></section>
<div class="cards">{''.join(cards)}</div>"""
    return page(f"{SITE['brand']}: {SITE['tagline']}", SITE["home_intro"], "/", body, guides)


def main():
    guides = load_guides()
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    (DIST / "index.html").write_text(home_page(guides))
    urls = [("/", max(g["checked"] for g in guides))]
    gaps = []
    for g in guides:
        path, doc = guide_page(g, guides)
        (DIST / g["slug"]).mkdir()
        (DIST / g["slug"] / "index.html").write_text(doc)
        urls.append((path, g["checked"]))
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
    if gaps:
        print(f"WARNING: {len(gaps)} item(s) incomplete:\n  " + "\n  ".join(gaps))


if __name__ == "__main__":
    main()
