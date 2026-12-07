#!/usr/bin/env python3
"""Build the static travel-guide site from content/*.json into dist/.

Each content file is one ranked guide ("Top 50 Things to Do in Rome"). The build fails loudly on a
malformed guide (wrong item count, missing field, unknown cost tier) rather than publishing a gap.

Usage: python3 scripts/build.py
"""
import html
import json
import sys
import urllib.parse
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"
DIST = ROOT / "dist"
SITE = json.loads((ROOT / "site.json").read_text())

REQUIRED = ("name", "cat", "area", "time", "cost", "why", "tip")
COSTS = {"Free": "Free", "€": "Under €10", "€€": "€10-30", "€€€": "Over €30"}

e = html.escape


def fail(msg):
    sys.exit(f"build failed: {msg}")


def load_guides():
    guides = []
    for path in sorted(CONTENT.glob("*.json")):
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
        guides.append(g)
    if not guides:
        fail("no guides in content/")
    return guides


CSS = """
:root{--bg:#faf6ef;--card:#fff;--ink:#1f1b16;--muted:#6b6257;--line:#e6ddcf;--accent:#b4492c;--accent-ink:#fff;--tip:#f3ede2;--chip:#efe7da}
@media (prefers-color-scheme:dark){:root{--bg:#17140f;--card:#211d17;--ink:#f1ebe1;--muted:#a79e91;--line:#3a332a;--accent:#e07a55;--accent-ink:#17140f;--tip:#2a251d;--chip:#2e281f}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif}
a{color:var(--accent)}
.wrap{max-width:820px;margin:0 auto;padding:0 20px}
header.top{border-bottom:1px solid var(--line)}
header.top .wrap{display:flex;align-items:center;justify-content:space-between;height:58px}
.brand{font-weight:700;text-decoration:none;color:var(--ink);letter-spacing:.2px}
.brand span{color:var(--accent)}
h1,h2,h3{font-family:"Iowan Old Style","Palatino Linotype",Palatino,Georgia,serif;line-height:1.2}
h1{font-size:clamp(30px,5vw,44px);margin:36px 0 8px}
.lede{font-size:19px;color:var(--muted);margin:0 0 20px}
.meta{font-size:14px;color:var(--muted)}
table.quick{width:100%;border-collapse:collapse;margin:24px 0;font-size:15px;background:var(--card);border:1px solid var(--line);border-radius:10px;overflow:hidden}
table.quick th,table.quick td{padding:10px 14px;text-align:left;vertical-align:top;border-bottom:1px solid var(--line)}
table.quick tr:last-child th,table.quick tr:last-child td{border-bottom:0}
table.quick th{width:34%;font-weight:600}
.filters{position:sticky;top:0;z-index:5;background:var(--bg);padding:12px 0;border-bottom:1px solid var(--line);display:flex;flex-wrap:wrap;gap:8px}
.filters button{font:inherit;font-size:14px;border:1px solid var(--line);background:var(--chip);color:var(--ink);border-radius:999px;padding:5px 12px;cursor:pointer}
.filters button[aria-pressed=true]{background:var(--accent);color:var(--accent-ink);border-color:var(--accent)}
.filters button:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
ol.list{list-style:none;padding:0;margin:20px 0}
li.item{display:grid;grid-template-columns:56px 1fr;gap:16px;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:20px;margin:0 0 14px}
.rank{font-family:Georgia,serif;font-size:34px;font-weight:700;color:var(--accent);line-height:1;text-align:right}
.item h2{font-size:23px;margin:0 0 8px}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 10px;padding:0;list-style:none}
.chips li{font-size:13px;background:var(--chip);border-radius:6px;padding:2px 8px;color:var(--muted)}
.item p{margin:0 0 10px}
.tip{background:var(--tip);border-radius:8px;padding:10px 12px;font-size:15px}
.tip b{color:var(--accent)}
.links{font-size:14px;margin-top:10px;display:flex;gap:16px}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:14px;margin:24px 0}
.cards a{display:block;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px;text-decoration:none;color:var(--ink)}
.cards a:hover{border-color:var(--accent)}
.cards h2{margin:0 0 4px;font-size:22px}
footer{border-top:1px solid var(--line);margin-top:40px;padding:24px 0 40px;font-size:14px;color:var(--muted)}
[hidden]{display:none!important}
@media (max-width:560px){li.item{grid-template-columns:1fr;gap:4px}.rank{text-align:left;font-size:26px}}
"""

FILTER_JS = """
(()=>{const btns=[...document.querySelectorAll('.filters button')],items=[...document.querySelectorAll('li.item')],count=document.getElementById('shown');
btns.forEach(b=>b.addEventListener('click',()=>{btns.forEach(x=>x.setAttribute('aria-pressed',x===b));const f=b.dataset.f;let n=0;
items.forEach(li=>{const show=f==='all'||(f==='free'?li.dataset.cost==='Free':li.dataset.cat===f);li.hidden=!show;if(show)n++});count.textContent=n}))})();
"""


def page(title, description, path, body, jsonld=None, script=""):
    url = SITE["url"].rstrip("/") + path
    ld = f'<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>' if jsonld else ""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(description)}"><link rel="canonical" href="{e(url)}">
<meta property="og:type" content="article"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(description)}"><meta property="og:url" content="{e(url)}">
<meta name="twitter:card" content="summary"><link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Ccircle cx='16' cy='16' r='15' fill='%23b4492c'/%3E%3Cpath d='M16 6l4 10-4 10-4-10z' fill='%23fff'/%3E%3C/svg%3E"><style>{CSS}</style>{ld}</head>
<body><header class="top"><div class="wrap"><a class="brand" href="/">{SITE['brand_html']}</a><span class="meta">Free travel guides</span></div></header>
<main class="wrap">{body}</main>
<footer><div class="wrap">{SITE['footer']}</div></footer>{f'<script>{script}</script>' if script else ''}</body></html>
"""


def guide_page(g):
    items = g["items"]
    cats = []
    for it in items:
        if it["cat"] not in cats:
            cats.append(it["cat"])
    free = sum(1 for it in items if it["cost"] == "Free")
    buttons = [f'<button type="button" data-f="all" aria-pressed="true">All {len(items)}</button>',
               f'<button type="button" data-f="free" aria-pressed="false">Free ({free})</button>']
    for c in cats:
        n = sum(1 for it in items if it["cat"] == c)
        buttons.append(f'<button type="button" data-f="{e(c)}" aria-pressed="false">{e(c)} ({n})</button>')

    lis = []
    for i, it in enumerate(items, 1):
        maps = "https://www.google.com/maps/search/?api=1&query=" + urllib.parse.quote(f"{it['name']}, {g['city']}")
        links = [f'<a href="{e(maps)}" rel="noopener" target="_blank">Map</a>']
        if it.get("url"):
            links.append(f'<a href="{e(it["url"])}" rel="noopener" target="_blank">Official site</a>')
        lis.append(f"""<li class="item" id="{i}" data-cat="{e(it['cat'])}" data-cost="{e(it['cost'])}">
<div class="rank">{i}</div><div><h2>{e(it['name'])}</h2>
<ul class="chips"><li>{e(it['cat'])}</li><li>{e(it['area'])}</li><li>{e(it['time'])}</li><li>{e(it['cost'])}{'' if it['cost'] == 'Free' else ' · ' + e(COSTS[it['cost']])}</li></ul>
<p>{e(it['why'])}</p><div class="tip"><b>Tip:</b> {e(it['tip'])}</div><div class="links">{' '.join(links)}</div></div></li>""")

    quick = "".join(f"<tr><th>{e(k)}</th><td>{e(v)}</td></tr>" for k, v in g.get("quick", []))
    checked = date.fromisoformat(g["checked"]).strftime("%-d %B %Y")
    body = f"""<h1>{e(g['title'])}</h1>
<p class="lede">{e(g['intro'])}</p>
<p class="meta">Last checked {checked}. Prices and opening rules change; confirm on the official site before you go.</p>
{f'<table class="quick">{quick}</table>' if quick else ''}
<div class="filters" role="group" aria-label="Filter the list">{''.join(buttons)}</div>
<p class="meta">Showing <span id="shown">{len(items)}</span> of {len(items)}</p>
<ol class="list">{''.join(lis)}</ol>"""
    path = f"/{g['slug']}/"
    jsonld = {
        "@context": "https://schema.org", "@type": "ItemList", "name": g["title"],
        "description": g["description"], "numberOfItems": len(items),
        "itemListElement": [{"@type": "ListItem", "position": i,
                             "item": {"@type": "TouristAttraction", "name": it["name"], "description": it["why"],
                                      "url": SITE["url"].rstrip("/") + f"{path}#{i}"}}
                            for i, it in enumerate(items, 1)],
    }
    return path, page(f"{g['title']} ({g['checked'][:4]}) | {SITE['brand']}", g["description"], path, body, jsonld, FILTER_JS)


def home_page(guides):
    cards = "".join(f'<a href="/{g["slug"]}/"><h2>{e(g["city"])}</h2><div class="meta">{e(g["country"])} · Top {len(g["items"])} ranked</div></a>' for g in guides)
    body = f"""<h1>{e(SITE['tagline'])}</h1><p class="lede">{e(SITE['home_intro'])}</p><div class="cards">{cards}</div>"""
    return page(f"{SITE['brand']}: {SITE['tagline']}", SITE["home_intro"], "/", body)


def main():
    guides = load_guides()
    if DIST.exists():
        for p in sorted(DIST.rglob("*"), reverse=True):
            p.unlink() if p.is_file() else p.rmdir()
    DIST.mkdir(exist_ok=True)
    (DIST / "index.html").write_text(home_page(guides))
    urls = ["/"]
    for g in guides:
        path, doc = guide_page(g)
        out = DIST / g["slug"]
        out.mkdir()
        (out / "index.html").write_text(doc)
        urls.append(path)
    base = SITE["url"].rstrip("/")
    (DIST / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                      + "".join(f"  <url><loc>{base}{u}</loc></url>\n" for u in urls) + "</urlset>\n")
    (DIST / "robots.txt").write_text(f"User-agent: *\nAllow: /\nSitemap: {base}/sitemap.xml\n")
    print(f"built {len(guides)} guide(s), {sum(len(g['items']) for g in guides)} items -> {DIST}")


if __name__ == "__main__":
    main()
