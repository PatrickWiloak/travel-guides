#!/usr/bin/env python3
"""Shrink site/img/**: max 900px wide, progressive JPEG at quality 78, in place. Idempotent.

Needs Pillow: ~/.cache/motion-studio-venv/bin/python scripts/optimize_images.py
"""
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent.parent
MAX_W = 900

before = after = 0
for p in sorted((ROOT / "site" / "img").rglob("*")):
    if p.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
        continue
    size = p.stat().st_size
    before += size
    im = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
    if im.width > MAX_W:
        im = im.resize((MAX_W, round(im.height * MAX_W / im.width)), Image.LANCZOS)
    out = p.with_suffix(".jpg")
    im.save(out, "JPEG", quality=78, optimize=True, progressive=True)
    if out != p:
        p.unlink()
    after += out.stat().st_size
print(f"images: {before / 1e6:.1f} MB -> {after / 1e6:.1f} MB")
