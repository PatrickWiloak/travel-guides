# Nobler Travel (working title)

Free, ranked city guides from Nobler Works: "Top 50 things to do in Rome", with tickets, timing and a tip for each item.

```bash
python3 scripts/build.py                     # content/*.json -> dist/
python3 -m http.server 8765 --directory dist # preview at http://127.0.0.1:8765/
```

Add a city: copy `content/rome.json` to `content/<slug>.json`, write 50 checked items and the day plans, put sourced facts in `research/<slug>/`, run `scripts/merge_research.py <slug>` and `scripts/fetch_images.py <slug>`, then build.

Live at https://travel.noblerworks.com. Publish with `ship travel-guides -- scripts/deploy-pages.sh` (`--dry-run` builds only).

Photos are from Wikimedia Commons under their own licenses (credited on each card and in `content/*.images.json`).

## License

Text, data and code: all rights reserved, see [LICENSE](LICENSE). Photos keep their own licenses.
