#!/usr/bin/env python3
"""Merge checked visit facts from research/<slug>/*.json into content/<slug>.json.

Research files are JSON arrays of {n, address, hours, price, booking, book_how, url, source, confidence}
(n = rank at research time; an optional `name` (or `item`) must equal the item's name, so a reorder can't misfile a fact).
Low-confidence hours get "(unconfirmed; check before you go)" appended. Sources stay in research/.

Usage: python3 scripts/merge_research.py rome
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main(slug):
    path = ROOT / "content" / f"{slug}.json"
    g = json.loads(path.read_text())
    merged = 0
    for f in sorted((ROOT / "research" / slug).glob("*.json")):
        for r in json.loads(f.read_text()):
            it = g["items"][r["n"] - 1]
            want = r.get("item") or r.get("name") or it["name"]
            if want != it["name"]:
                sys.exit(f"{f.name} #{r['n']}: research is for '{want}', item is '{it['name']}'")
            for k in ("address", "hours", "price", "booking", "book_how", "url"):
                if r.get(k):
                    it[k] = r[k]
            if r.get("confidence") == "low" and it.get("hours") and "unconfirmed" not in it["hours"]:
                it["hours"] += " (unconfirmed; check before you go)"
            merged += 1
    path.write_text(json.dumps(g, ensure_ascii=False, indent=1) + "\n")
    print(f"merged {merged} research rows into {path.name}")


if __name__ == "__main__":
    main(sys.argv[1])
