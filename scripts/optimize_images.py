#!/usr/bin/env python3
"""Shrink site/img/**: max 900px wide, progressive JPEG at quality 78, in place, plus a 320px copy
in t/ for the phone list. Idempotent: a file already in that shape is not re-encoded.

Needs Pillow: ~/.cache/motion-studio-venv/bin/python scripts/optimize_images.py
"""
import json
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
MAX_W = 900
THUMB_W = 320


def shrink(im, width):
    return im if im.width <= width else im.resize((width, round(im.height * width / im.width)), Image.LANCZOS)


before = after = 0
for p in sorted((ROOT / "site" / "img").rglob("*")):
    if p.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp") or p.parent.name == "t":
        continue
    size = p.stat().st_size
    before += size
    im = Image.open(p)
    done = p.suffix == ".jpg" and im.width <= MAX_W and im.info.get("progressive")
    im = ImageOps.exif_transpose(im).convert("RGB")
    out = p.with_suffix(".jpg")
    if not done:
        im = shrink(im, MAX_W)
        im.save(out, "JPEG", quality=78, optimize=True, progressive=True)
        if out != p:
            p.unlink()
    thumb = p.parent / "t" / out.name
    if not done or not thumb.exists():
        thumb.parent.mkdir(exist_ok=True)
        shrink(im, THUMB_W).save(thumb, "JPEG", quality=72, optimize=True, progressive=True)
    after += out.stat().st_size
# a .png that became .jpg above: point its credit entry at the new file
for path in (ROOT / "content").glob("*.images.json"):
    manifest = json.loads(path.read_text())
    folder, changed = ROOT / "site" / "img" / path.name.split(".")[0], False
    for v in manifest.values():
        jpg = str(Path(v["file"]).with_suffix(".jpg"))
        if v["file"] != jpg and (folder / jpg).exists():
            v["file"], changed = jpg, True
    if changed:
        path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n")
print(f"images: {before / 1e6:.1f} MB -> {after / 1e6:.1f} MB")
