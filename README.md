# Nobler Travel (working title)

Free, ranked city guides from Nobler Works: "Top 50 things to do in Rome", with tickets, timing and a tip for each item.

```bash
python3 scripts/build.py                     # content/*.json -> dist/
python3 -m http.server 8765 --directory dist # preview at http://127.0.0.1:8765/
```

Add a city: copy `content/rome.json` to `content/<slug>.json`, write 50 checked items, build.
