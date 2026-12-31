# travel-guides ("Nobler Travel", working title)

Nobler Works free travel guides: ranked "Top 50 things to do in <city>" pages, ads later. Started 2026-12-06. Prod-only static site at **travel.noblerworks.com** (GitHub Pages from `gh-pages`, Route 53 CNAME in NW -> patrickwiloak.github.io; public repo). "Nobler Travel" stays the brand; an own domain may come later (change `site.json` url).

- One guide = one `content/<slug>.json`; `python3 scripts/build.py` writes `dist/` (gitignored). The build fails on a wrong item count, missing field or unknown cost tier, and warns on any item without a photo or hours.
- Deploy: `ship travel-guides -- scripts/deploy-pages.sh` (builds, refuses on incomplete items, pushes gh-pages, verifies live index.html, pings IndexNow + Search Console via `scripts/seo/`, a stamped copy of the engineering-standards template).
- Look matches gitGood (black, Geist, green accent, particle background, pill filters, light/dark toggle); keep it that way.
- Visit facts: research rows with sources in `research/<slug>/*.json` -> `scripts/merge_research.py <slug>` (low confidence gets "unconfirmed" on its hours). Never type a price or hour without a source row.
- `"draft": true` keeps an unfinished guide off the site (`build.py --drafts` previews it); remove it once all 50 photos are checked.
- Each guide also builds `/<slug>/itinerary/` (from `plans`: exact item names per day) and `/<slug>/book-ahead/` (from `booking` + `book_how`). `currency` (€, £, $ or ¥) sets the price tiers.
- `checked` = the day every fact in the guide was checked (shown to visitors); `updated` = last edit (sitemap only).
- `closed_mon` (true/false) drives the "Open Mondays" filter; the build fails if the hours look like a Monday closing and it isn't set. "Book ahead" = booking Required or Recommended.
- The build prints `RECHECK:` for full dates in the facts ("to 28 Feb 2027") that have passed or fall within 14 days. It doesn't block a deploy; re-check those facts.
- Photos: `scripts/fetch_images.py` (Wikimedia Commons, PD/CC0/CC BY/CC BY-SA only, credits in `content/<slug>.images.json`; `image: "File:..."` overrides a bad lead image), then `~/.cache/motion-studio-venv/bin/python scripts/optimize_images.py` (also writes the 320px `t/` copies phones load). Look at each photo: Wikipedia lead images are sometimes floor plans or the wrong place. Wikipedia rate-limits (429) bursts; wait and rerun. Pick files wider than 960px (Wikimedia refuses bots the originals of smaller ones); to find a better photo, list the files in the article or a Commons category, since Commons search is often too busy. Check the credit too: for photos of art, Commons sometimes names the sculptor, not the photographer.
- Brand, URL and footer live in `site.json` only, so a rename is one file.
- Every item is a factual claim: check prices, fees and booking rules against an official source and bump `checked`. Prefer durable facts (cost tiers, "book ahead") over exact hours.
- Rank for a first-time visitor; cross-references say "number N", so re-check them after reordering.
- Never imitate another guide brand's name, look or text.
- **Analytics + cookie banner**: `site/site-analytics.js` is a byte-identical copy of `engineering-standards/scripts/templates/site-analytics.js` (edit there, copy to all eight content sites). Nothing loads from Google before Accept; GA4 property 569180917, split by hostname.
