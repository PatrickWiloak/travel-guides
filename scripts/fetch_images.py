#!/usr/bin/env python3
"""Fetch one freely licensed photo per guide item from Wikimedia Commons.

For each item, takes the lead image of its English Wikipedia article (`wiki`, or `image` = an exact
"File:..." name to override), keeps it only if Commons says it is public domain, CC0, CC BY or
CC BY-SA, saves a 1000px JPEG to site/img/<slug>/<n>.jpg and records the credit in
content/<slug>.images.json. Existing images are kept; delete one (and its manifest entry) to refetch.
Exits non-zero, listing the items, if any item ends without an image.

Usage: python3 scripts/fetch_images.py [slug ...]
"""
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = "travel-guide-image-fetch/0.1 (static site build; contact via site)"
OK_LICENSE = re.compile(r"^(public domain|pd\b|cc0|cc by(-sa)? [0-9.]+|cc by(-sa)?$)", re.I)


def wait(ex, attempt):
    """Back off before a retry: at least as long as a Retry-After header asks. Minutes means "not this
    file" (the original of a photo under 960px wide), so give up on it instead."""
    asked = (getattr(ex, "headers", None) or {}).get("Retry-After", "")
    seconds = int(asked) if asked.isdigit() else 0
    if seconds >= 300:
        raise RuntimeError("refused; pick a photo wider than 960px") from ex
    time.sleep(max(2 ** attempt, seconds))


def api(host, **params):
    params |= {"format": "json", "formatversion": "2"}
    url = f"https://{host}/w/api.php?" + urllib.parse.urlencode(params)
    err = None
    for attempt in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=30) as r:
                return json.load(r)
        except Exception as ex:  # 429s come in bursts; back off up to ~1 min
            err = ex
            wait(ex, attempt)
    raise RuntimeError(f"API failed ({err}): {url}")


def lead_images(titles):
    """{title: lead image filename} in batched queries (one request per 50 titles)."""
    out = {}
    for i in range(0, len(titles), 50):
        d = api("en.wikipedia.org", action="query", prop="pageimages", piprop="name",
                titles="|".join(titles[i:i + 50]), redirects=1)
        q = d["query"]
        back = {}  # resolved title -> requested title
        for kind in ("normalized", "redirects"):
            for m in q.get(kind, []):
                back[m["to"]] = back.get(m["from"], m["from"])
        for page in q["pages"]:
            if page.get("pageimage"):
                out[back.get(page["title"], page["title"])] = page["pageimage"]
    return out


def strip_html(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s or "")).strip()


def commons_infos(filenames):
    """{filename: info} for files on Commons, batched; local/non-free files are simply absent."""
    out = {}
    for i in range(0, len(filenames), 50):
        d = api("commons.wikimedia.org", action="query", prop="imageinfo",
                titles="|".join(f"File:{f}" for f in filenames[i:i + 50]),
                iiprop="url|extmetadata|mime", iiurlwidth=960)
        back = {m["to"]: m["from"] for m in d["query"].get("normalized", [])}
        for page in d["query"]["pages"]:
            if "imageinfo" not in page:
                continue
            ii = page["imageinfo"][0]
            md = ii.get("extmetadata", {})
            name = back.get(page["title"], page["title"]).removeprefix("File:")
            out[name] = {
                "thumb": ii.get("thumburl") or ii["url"],
                "page": ii["descriptionurl"],
                "license": strip_html(md.get("LicenseShortName", {}).get("value", "")),
                "license_url": md.get("LicenseUrl", {}).get("value", ""),
                "artist": strip_html(md.get("Artist", {}).get("value", "")) or "Unknown",
                "mime": ii.get("mime", ""),
            }
    return out


def download(url):
    for attempt in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r:
                return r.read()
        except Exception as ex:
            wait(ex, attempt)
    raise RuntimeError(f"download failed: {url}")


def run(slug):
    g = json.loads((ROOT / "content" / f"{slug}.json").read_text())
    manifest_path = ROOT / "content" / f"{slug}.images.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    out_dir = ROOT / "site" / "img" / slug
    out_dir.mkdir(parents=True, exist_ok=True)
    todo = [(n, it) for n, it in enumerate(g["items"], 1)
            if not (it["name"] in manifest and (out_dir / manifest[it["name"]]["file"]).exists())]
    titles = sorted({it.get("wiki") or it["name"] for _, it in todo if not it.get("image")})
    leads = lead_images(titles) if titles else {}
    want = {n: (it.get("image", "").removeprefix("File:") or leads.get(it.get("wiki") or it["name"])) for n, it in todo}
    infos = commons_infos(sorted({f.replace("_", " ") for f in want.values() if f}))
    missing = []
    for n, it in todo:
        key, filename = it["name"], want[n]
        info = infos.get(filename.replace("_", " ")) if filename else None
        if not info or not OK_LICENSE.match(info["license"]) or not info["mime"].startswith("image/"):
            why = "no lead image" if not filename else f"{filename}: {info['license'] if info else 'not on Commons (non-free?)'}"
            missing.append(f"#{n} {key} ({why})")
            continue
        if info["mime"] == "image/svg+xml":  # logos and maps, never a photo
            missing.append(f"#{n} {key} ({filename}: a logo or map, set `image`)")
            continue
        ext = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}.get(info["mime"], ".jpg")
        dest = out_dir / f"{n}{ext}"
        try:
            dest.write_bytes(download(info["thumb"]))
        except RuntimeError as ex:  # report it and go on; a rerun fetches only what is missing
            missing.append(f"#{n} {key} ({ex})")
            continue
        manifest[key] = {"file": dest.name, "source": info["page"], "license": info["license"],
                         "license_url": info["license_url"], "artist": info["artist"][:120]}
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n")  # per item: a crash keeps credits
        print(f"#{n} {key}: {info['license']} - {info['artist'][:50]}")
        time.sleep(1.5)
    return missing


def main():
    slugs = sys.argv[1:] or [p.stem for p in (ROOT / "content").glob("*.json") if not p.stem.endswith(".images")]
    missing = [m for s in slugs for m in run(s)]
    if missing:
        print("\nNO IMAGE for:\n  " + "\n  ".join(missing), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
