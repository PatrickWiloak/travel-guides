# travel-guides ("Nobler Travel", working title)

Nobler Works free travel guides: ranked "Top 50 things to do in <city>" pages, ads later. Started 2026-12-06. Prod-only static site; **not deployed yet** (planned: GitHub Pages + Route 53 CNAME in NW, like forbidden-knowledge).

- One guide = one `content/<slug>.json`; `python3 scripts/build.py` writes `dist/` (gitignored). The build fails on a wrong item count, missing field or unknown cost tier.
- Brand, URL and footer live in `site.json` only, so a rename is one file.
- Every item is a factual claim: check prices, fees and booking rules against an official source and bump `checked`. Prefer durable facts (cost tiers, "book ahead") over exact hours.
- Rank for a first-time visitor; cross-references say "number N", so re-check them after reordering.
- Never imitate another guide brand's name, look or text.
