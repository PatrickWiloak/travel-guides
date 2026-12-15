"""scripts/build.py: guide validation, page rendering and the dist/ build."""
import json
import re

import pytest

from conftest import REPO, guide, item, load, run_script, write_json

build = load("build")


@pytest.fixture
def b(fake_root, monkeypatch):
    monkeypatch.setattr(build, "ROOT", fake_root)
    monkeypatch.setattr(build, "CONTENT", fake_root / "content")
    monkeypatch.setattr(build, "DIST", fake_root / "dist")
    return build


def put(root, g, images=None):
    write_json(root / "content" / f"{g['slug']}.json", g)
    if images is not None:
        write_json(root / "content" / f"{g['slug']}.images.json", images)


# ---------- load_guides: the build refuses a malformed guide ----------

def test_load_guides_reads_guide_and_its_images(b, fake_root):
    put(fake_root, guide(), {"Place 1": {"file": "1.jpg"}})
    (g,) = b.load_guides()
    assert g["slug"] == "testville" and g["_images"] == {"Place 1": {"file": "1.jpg"}}


def test_images_manifest_is_not_loaded_as_a_guide(b, fake_root):
    put(fake_root, guide())  # no images file -> empty mapping
    write_json(fake_root / "content" / "other.images.json", {})
    (g,) = b.load_guides()
    assert g["_images"] == {}


def test_no_guides_fails(b):
    with pytest.raises(SystemExit, match="no guides in content/"):
        b.load_guides()


@pytest.mark.parametrize("key", ["slug", "city", "country", "title", "description", "checked", "intro", "items"])
def test_missing_guide_field_fails(b, fake_root, key):
    g = guide()
    g[key] = "" if key != "items" else []
    put(fake_root, {**g, "slug": "testville"} if key == "slug" else g)
    if key == "slug":
        (fake_root / "content" / "testville.json").write_text(json.dumps({**g, "slug": ""}))
    with pytest.raises(SystemExit, match=f"missing '{key}'"):
        b.load_guides()


def test_slug_must_match_file_name(b, fake_root):
    write_json(fake_root / "content" / "rome.json", guide(slug="paris"))
    with pytest.raises(SystemExit, match="slug 'paris' must match the file name"):
        b.load_guides()


def test_item_count_defaults_to_50(b, fake_root):
    g = guide()
    del g["count"]
    put(fake_root, g)
    with pytest.raises(SystemExit, match="3 items, expected 50"):
        b.load_guides()


def test_wrong_item_count_fails(b, fake_root):
    put(fake_root, guide(count=4))
    with pytest.raises(SystemExit, match="3 items, expected 4"):
        b.load_guides()


@pytest.mark.parametrize("key", ["name", "cat", "area", "time", "cost", "why", "tip"])
def test_missing_item_field_fails(b, fake_root, key):
    g = guide()
    del g["items"][1][key]
    put(fake_root, g)
    with pytest.raises(SystemExit, match=rf"#2 .*missing '{key}'"):
        b.load_guides()


def test_unknown_cost_tier_fails(b, fake_root):
    g = guide()
    g["items"][0]["cost"] = "$$"
    put(fake_root, g)
    with pytest.raises(SystemExit, match="#1: unknown cost '\\$\\$'"):
        b.load_guides()


def test_duplicate_item_fails(b, fake_root):
    g = guide()
    g["items"][2]["name"] = "Place 1"
    put(fake_root, g)
    with pytest.raises(SystemExit, match="duplicate item 'Place 1'"):
        b.load_guides()


# ---------- rendering ----------

def test_maps_url_prefers_address_and_falls_back_to_city():
    g = {"city": "Rome"}
    assert b_maps(item(1, address="Via 1, Roma"), g).endswith("query=Place%201%2C%20Via%201%2C%20Roma")
    assert b_maps(item(1), g).endswith("query=Place%201%2C%20Rome")


def b_maps(it, g):
    return build.maps_url(it, g)


def render(g, images=None):
    g = {**g, "_images": images or {}}
    return build.guide_page(g, [g])


def test_guide_page_renders_items_ranks_filters_and_escapes():
    g = guide(n=4, quick=[["Getting around", "Walk <everywhere>"]])
    g["items"][0].update(address="Piazza 1", hours="9-17", price="€18", booking="Book ahead", url="https://x.test/a?b=1&c=2")
    path, doc = render(g)
    assert path == "/testville/"
    assert "<title>Top 4 in Testville (2026) | Nobler Travel</title>" in doc
    assert 'id="4"' in doc and 'id="5"' not in doc
    assert doc.count('class="item top3"') == 3
    assert doc.count("★ Top 3 in Testville") == 3
    # escaped text, never raw
    visible = doc.split('<script type="application/ld+json">')[0] + doc.split("</script>", 2)[-1]
    assert "Why 1 &lt;matters&gt;" in doc and "<matters>" not in visible
    assert "Walk &lt;everywhere&gt;" in doc and '<div class="facts">' in doc
    assert "https://x.test/a?b=1&amp;c=2" in doc and "Official site" in doc
    # visit facts: given values, then the fallbacks
    assert "<dt>Address</dt><dd>Piazza 1</dd>" in doc and "<dt>Booking</dt><dd>Book ahead</dd>" in doc
    assert "<dd>Check the official site</dd>" in doc  # item 2 has no hours
    assert "<dt>Cost</dt><dd>€10-30</dd>" in doc  # tier label when no exact price
    # filter pills: all, free, then categories in first-seen order with counts
    assert 'data-f="all" aria-pressed="true">All <small>4</small>' in doc
    assert 'data-f="free" aria-pressed="false">Free <small>1</small>' in doc
    assert doc.index('data-f="Sights"') < doc.index('data-f="Food"')
    assert "Checked <b>6 Dec 2026</b>" in doc
    assert "Photo coming soon" in doc and "og:image" not in doc


def test_guide_page_without_quick_facts_has_no_facts_block():
    _, doc = render(guide())
    assert '<div class="facts">' not in doc


def test_guide_page_photos_credit_licence_and_og_image():
    imgs = {"Place 1": {"file": "1.jpg", "artist": "A <b>", "license": "CC BY-SA 4.0",
                        "license_url": "https://cc.test/by-sa", "source": "https://commons.test/1"},
            "Place 3": {"file": "3.jpg", "artist": "C", "license": "Public domain", "source": "https://commons.test/3"}}
    _, doc = render(guide(), imgs)
    assert '<img src="/img/testville/1.jpg" alt="Place 1" loading="eager"' in doc
    assert 'loading="lazy"' in doc  # item 3 is past the first two
    assert '<a href="https://cc.test/by-sa" rel="noopener license" target="_blank">CC BY-SA 4.0</a>' in doc
    assert "A &lt;b&gt;" in doc
    assert ", Public domain</div>" in doc  # no licence url -> plain text
    assert 'og:image" content="https://travel.noblerworks.com/img/testville/1.jpg"' in doc
    ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', doc).group(1))
    assert ld["numberOfItems"] == 3
    first, second = ld["itemListElement"][0]["item"], ld["itemListElement"][1]["item"]
    assert first["image"].endswith("/img/testville/1.jpg") and "image" not in second
    assert first["url"] == "https://travel.noblerworks.com/testville/#1"


@pytest.mark.xfail(strict=True, reason=(
    "BUG scripts/build.py:204 - the JSON-LD block is json.dumps() output dropped raw into "
    "<script type=application/ld+json>; json.dumps does not escape '<', so an item 'why' (or name) "
    "containing '</script>' ends the script element early and the rest renders as page HTML."))
def test_jsonld_cannot_close_its_script_tag():
    g = guide()
    g["items"][0]["why"] = "Ends here </script><b>injected</b>"
    _, doc = render(g)
    assert "<b>injected</b>" not in doc


def test_jsonld_address_only_when_known():
    g = guide()
    g["items"][0]["address"] = "Via Roma 1"
    _, doc = render(g)
    ld = json.loads(re.search(r'<script type="application/ld\+json">(.*?)</script>', doc).group(1))
    assert ld["itemListElement"][0]["item"]["address"] == "Via Roma 1"
    assert "address" not in ld["itemListElement"][1]["item"]


def test_page_nav_marks_current_guide():
    g1, g2 = {**guide(), "_images": {}}, {**guide(slug="paris"), "city": "Paris", "_images": {}}
    doc = build.page("T", "D", "/paris/", "<p>x</p>", [g1, g2])
    assert '<a href="/paris/" class=on>Paris</a>' in doc
    assert '<a href="/testville/">Testville</a>' in doc
    assert '<link rel="canonical" href="https://travel.noblerworks.com/paris/">' in doc
    assert "application/ld+json" not in doc


def test_home_page_cards_with_and_without_photo():
    g1 = {**guide(), "_images": {"Place 1": {"file": "1.jpg"}}}
    g2 = {**guide(slug="paris"), "city": "Paris", "_images": {}}
    doc = build.home_page([g1, g2])
    assert 'style="background-image:url(/img/testville/1.jpg)"' in doc
    assert '<a class="card" href="/paris/"><div class="img"></div>' in doc
    assert "More cities coming soon" in doc
    assert "<title>Nobler Travel: Free city guides, ranked</title>" in doc


# ---------- main: the whole dist/ ----------

def test_main_writes_site_and_warns_on_gaps(b, fake_root, capsys):
    g = guide()
    g["items"][0]["hours"] = "9-5"
    put(fake_root, g, {"Place 1": {"file": "1.jpg", "artist": "A", "license": "CC0", "source": "s"},
                       "Place 2": {"file": "2.jpg", "artist": "B", "license": "CC0", "source": "s"}})
    img = fake_root / "site" / "img" / "testville"
    img.mkdir(parents=True)
    (img / "1.jpg").write_bytes(b"jpg")
    stale = fake_root / "dist"
    stale.mkdir()
    (stale / "old.html").write_text("stale")

    b.main()

    dist = fake_root / "dist"
    assert not (dist / "old.html").exists()  # dist/ is rebuilt from scratch
    assert (dist / "index.html").exists() and (dist / "testville" / "index.html").exists()
    assert (dist / "img" / "testville" / "1.jpg").read_bytes() == b"jpg"
    sm = (dist / "sitemap.xml").read_text()
    assert "<loc>https://travel.noblerworks.com/</loc><lastmod>2026-12-06</lastmod>" in sm
    assert "<loc>https://travel.noblerworks.com/testville/</loc>" in sm
    assert (dist / "robots.txt").read_text().endswith("Sitemap: https://travel.noblerworks.com/sitemap.xml\n")
    assert (dist / "CNAME").read_text() == "travel.noblerworks.com\n"
    assert (dist / ".nojekyll").read_text() == ""
    assert "Page not found" in (dist / "404.html").read_text()
    assert (dist / "abc123key.txt").read_text() == "abc123key"
    out = capsys.readouterr().out
    assert "built 1 guide(s), 3 items" in out
    assert "WARNING: 2 item(s) incomplete" in out
    assert "testville #2 Place 2: no hours" in out
    assert "testville #3 Place 3: no photo or hours" in out
    assert "#1 Place 1" not in out


def test_main_home_lastmod_is_newest_guide_and_no_warning_when_complete(b, fake_root, capsys):
    for slug, checked in (("aaa", "2026-01-02"), ("bbb", "2026-11-30")):
        g = guide(slug=slug, n=1, checked=checked)
        g["items"][0]["hours"] = "always"
        put(fake_root, g, {"Place 1": {"file": "1.jpg", "artist": "A", "license": "CC0", "source": "s"}})
    b.main()
    sm = (fake_root / "dist" / "sitemap.xml").read_text()
    assert "<loc>https://travel.noblerworks.com/</loc><lastmod>2026-11-30</lastmod>" in sm
    assert not (fake_root / "dist" / "img").exists()  # no site/img for these guides
    assert "WARNING" not in capsys.readouterr().out


def test_script_entry_point(fake_root, monkeypatch, capsys):
    put(fake_root, guide(n=1, checked="2026-12-01"))
    run_script("build", fake_root, monkeypatch=monkeypatch)
    assert "built 1 guide(s), 1 items" in capsys.readouterr().out
    assert (fake_root / "dist" / "index.html").exists()


def test_real_content_passes_validation_and_renders(tmp_path, monkeypatch, capsys):
    """The committed guides build with no gaps - the same check deploy-pages.sh refuses on."""
    monkeypatch.setattr(build, "DIST", tmp_path / "dist")
    build.main()
    out = capsys.readouterr().out
    assert "WARNING" not in out
    for p in (REPO / "content").glob("*.json"):
        if "." in p.stem:
            continue
        doc = (tmp_path / "dist" / p.stem / "index.html").read_text()
        g = json.loads(p.read_text())
        assert doc.count('<li class="item') == len(g["items"]) == g.get("count", 50)
