"""scripts/build.py: guide validation, page rendering and the dist/ build."""
import json
import re
from datetime import date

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
    g["items"][0].update(address="Piazza 1", hours="9-17", price="€18", booking="Required", url="https://x.test/a?b=1&c=2")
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
    assert "<dt>Address</dt><dd>Piazza 1</dd>" in doc and "<dt>Booking</dt><dd>Required</dd>" in doc
    assert "<dd>Check the official site</dd>" in doc  # item 2 has no hours
    assert "<dt>Cost</dt><dd>€10-30</dd>" in doc  # tier label when no exact price
    # filter pills: all, free, then categories in first-seen order with counts
    assert 'data-f="all" aria-pressed="true">All <small>4</small>' in doc
    assert 'data-f="free" aria-pressed="false">Free <small>1</small>' in doc
    assert doc.index('data-cat="Sights"') < doc.index('data-cat="Food"')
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
    assert '<img src="/img/testville/1.jpg" srcset="/img/testville/t/1.jpg 320w, /img/testville/1.jpg 900w"' in doc
    assert '<a class="card" data-q="paris italy" href="/paris/"><div class="img"></div>' in doc
    assert "<title>Nobler Travel: Free city guides, ranked</title>" in doc


def test_home_page_groups_cities_by_region_and_skips_empty_ones():
    here = {**guide(), "_images": {}}
    doc = build.home_page([{**here, "country": "Japan"}, {**here, "country": "Italy"}])
    assert re.findall(r'<h2 class="region">([^<]+)', doc) == ["Europe", "Asia"]


def test_home_page_search_data_has_no_accents():
    doc = build.home_page([{**guide(), "city": "Málaga", "country": "Spain", "_images": {}}])
    assert 'data-q="malaga spain"' in doc and '<section class="place" data-q="europe">' in doc
    assert 'class="find" hidden' in doc  # shown by script, so no dead box without JavaScript


def test_country_without_a_region_fails(b, fake_root):
    put(fake_root, guide(country="Atlantis"))
    with pytest.raises(SystemExit, match="Atlantis.*no region"):
        b.load_guides()


def test_filter_data_comes_from_the_item_fields():
    g = guide()
    g["items"][0].update(booking="Recommended", closed_mon=True, area="Monti & Co")
    g["items"][1].update(booking="Not needed")
    _, doc = render(g)
    assert 'data-area="Monti &amp; Co" data-free="0" data-book="1" data-mon="0">' in doc
    assert 'data-area="Centro" data-free="0" data-book="0" data-mon="1">' in doc
    assert 'data-f="book" aria-pressed="false">Book ahead <small>1</small>' in doc
    assert 'data-f="mon" aria-pressed="false">Open Mondays <small>2</small>' in doc
    assert doc.count('<option value="Centro">') == 1 and doc.count("<li>Book ahead</li>") == 1


def test_report_link_names_the_place():
    _, doc = render(guide())
    assert "mailto:admin@noblerworks.com?subject=Mistake%3A%20Testville%2C%20Place%202&amp;body=" in doc


def test_small_photo_offered_only_when_it_exists(b, fake_root):
    im = {"artist": "A", "license": "CC0", "source": "s"}
    thumbs = fake_root / "site" / "img" / "testville" / "t"
    thumbs.mkdir(parents=True)
    (thumbs / "1.jpg").write_bytes(b"jpg")
    _, doc = render(guide(), {"Place 1": {"file": "1.jpg", **im}, "Place 2": {"file": "2.jpg", **im}})
    assert 'srcset="/img/testville/t/1.jpg 320w, /img/testville/1.jpg 900w"' in doc
    assert "/t/2.jpg" not in doc


def rich(**over):
    g = guide(n=5, plans=[{"title": "1 day", "intro": "Quick", "days": [{"title": "Centre", "stops": ["Place 1", "Place 2", "Place 3"], "note": "Go early"}]},
                          {"title": "2 days", "intro": "Slower", "days": [{"title": "A", "stops": ["Place 1", "Place 2"], "note": "x"},
                                                                         {"title": "B", "stops": ["Place 4", "Place 5"], "note": "y"}]}])
    g["items"][0].update(booking="Required", book_how="Opens 30 days before", url="https://x.test/", price="€18", closed_mon=True)
    g["items"][1].update(booking="Recommended")
    g["items"][2].update(booking="Not needed", tip="Pair with it (number 2).")
    return {**g, **over}


def test_booking_page_groups_places_by_need():
    g = {**rich(), "_images": {}}
    path, doc = build.book_page(g, [g])
    assert path == "/testville/book-ahead/"
    assert doc.index("You need a booking") < doc.index("Opens 30 days before") < doc.index("Book if you can") < doc.index("Just turn up")
    assert "Reserve with the place directly." in doc  # Place 2 has no booking detail or site
    assert doc.count("Official site ↗") == 1
    assert '<ul class="walkin"><li><a href="/testville/#3">Place 3</a></li></ul>' in doc
    assert "1 need a booking and 1 are easier with one" in doc and "og:image" not in doc


def test_footer_lists_extra_pages_only_for_the_current_guide():
    here, other = {**rich(), "_images": {}}, {**rich(slug="elsewhere", city="Elsewhere"), "_images": {}}
    _, doc = build.book_page(here, [here, other])
    foot = doc.split("<footer>")[1]
    assert 'href="/testville/itinerary/"' in foot and 'href="/elsewhere/"' in foot and "/elsewhere/itinerary/" not in foot
    assert "/itinerary/" not in build.home_page([here, other]).split("<footer>")[1]


def test_booking_page_leaves_out_empty_groups():
    g = {**guide(n=1), "_images": {"Place 1": {"file": "1.jpg"}}}
    g["items"][0].update(booking="Recommended", book_how="Online")
    _, doc = build.book_page(g, [g])
    assert "You need a booking" not in doc and "Just turn up" not in doc
    assert "/img/testville/1.jpg" in doc  # og:image


def test_itinerary_page_days_routes_and_monday_notes():
    g = {**rich(), "_images": {}}
    path, doc = build.itinerary_page(g, [g])
    assert path == "/testville/itinerary/"
    assert "<title>Testville Itinerary: 1 day or 2 days (2026) | Nobler Travel</title>" in doc
    assert doc.count("<b>Closed Mondays:</b> Place 1") == 2
    assert "origin=Place%201%2C%20Testville&amp;destination=Place%203%2C%20Testville&amp;waypoints=Place%202%2C%20Testville" in doc
    assert doc.count("waypoints=") == 1  # two-stop days have none


def test_guide_page_links_extra_pages_and_numbers():
    _, doc = render(rich())
    assert 'href="/testville/itinerary/">Testville in 1 to 2 days</a>' in doc
    assert '<a href="/testville/book-ahead/#1">how to book</a>' in doc
    assert '<a href="#2">number 2</a>' in doc
    assert 'class="subs"' not in render(guide())[1]


def test_currency_sets_the_price_tiers(b, fake_root):
    g = guide(currency="£")
    for it, c in zip(g["items"], ("£", "££", "£££")):
        it["cost"] = c
    put(fake_root, g)
    (g,) = b.load_guides()
    _, doc = b.guide_page(g, [g])
    assert "Up to £10" in doc and "£10-30" in doc and "Over £30" in doc
    put(fake_root, guide(currency="?"))
    with pytest.raises(SystemExit, match="unknown currency"):
        b.load_guides()


def test_unknown_booking_and_plan_stop_fail(b, fake_root):
    g = guide()
    g["items"][0]["booking"] = "Maybe"
    put(fake_root, g)
    with pytest.raises(SystemExit, match="unknown booking 'Maybe'"):
        b.load_guides()
    g = rich()
    g["plans"][0]["days"][0]["stops"][1] = "Nowhere"
    put(fake_root, g)
    with pytest.raises(SystemExit, match="plan '1 day' stops at 'Nowhere'"):
        b.load_guides()


def test_main_writes_the_extra_pages_and_updated_date(b, fake_root):
    put(fake_root, rich(updated="2026-12-20"))
    b.main()
    dist = fake_root / "dist"
    assert (dist / "testville" / "itinerary" / "index.html").exists() and (dist / "testville" / "book-ahead" / "index.html").exists()
    sm = (dist / "sitemap.xml").read_text()
    assert "testville/book-ahead/</loc><lastmod>2026-12-20<" in sm and "testville/itinerary/</loc>" in sm


# ---------- facts that go out of date ----------

@pytest.mark.parametrize("hours", ["Tue-Sun 9:00-19:00", "Daily; closed Mondays", "Fri-Sun, guided visits"])
def test_monday_closing_must_be_stated(b, fake_root, hours):
    g = guide()
    g["items"][1]["hours"] = hours
    put(fake_root, g)
    with pytest.raises(SystemExit, match="#2 Place 2: hours suggest it may be closed on Mondays"):
        b.load_guides()
    g["items"][1]["closed_mon"] = False
    put(fake_root, g)
    assert b.load_guides()


def test_dated_facts_passed_and_due_soon():
    g = guide(quick=[["Note", "Works until 1 Mar 2027"]])
    g["items"][0].update(hours="Winter (to 28 Feb 2027) 9-16", price="€7 (since Jul 2026)")
    g["items"][1].update(price="€22 from 1 Jan 2027", why="Named after the rising of 2 May 1808.")

    def due(d):
        return build.dated_facts([g], date.fromisoformat(d))
    assert due("2026-12-01") == []
    assert due("2026-12-26") == ["testville #2 Place 2, price: 1 Jan 2027 is in 6 day(s)"]
    assert due("2027-02-28") == ["testville #1 Place 1, hours: 28 Feb 2027 is in 0 day(s)",
                                 "testville #2 Place 2, price: 1 Jan 2027 has passed",
                                 "testville quick facts, Note: 1 Mar 2027 is in 1 day(s)"]


def test_main_lists_dated_facts_without_blocking_the_deploy(b, fake_root, capsys):
    g = guide(n=1)
    g["items"][0]["hours"] = "Until 1 Jan 2020"
    put(fake_root, g, {"Place 1": {"file": "1.jpg", "artist": "A", "license": "CC0", "source": "s"}})
    b.main()
    out = capsys.readouterr().out
    assert "RECHECK: 1 dated fact(s)" in out and "1 Jan 2020 has passed" in out
    assert "WARNING" not in out  # deploy-pages.sh refuses on WARNING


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
        g = json.loads(p.read_text())
        if g.get("draft"):
            continue
        doc = (tmp_path / "dist" / p.stem / "index.html").read_text()
        for src in re.findall(r'<img src="(/img/[^"]+)"', doc):
            assert (REPO / "site" / src.lstrip("/")).exists(), src
        assert doc.count('<li class="item') == len(g["items"]) == g.get("count", 50)


def test_yen_price_tiers():
    assert build.costs({"currency": "¥"}) == {
        "Free": "Free", "¥": "Up to ¥1,500", "¥¥": "¥1,500-5,000", "¥¥¥": "Over ¥5,000"}
    assert build.costs({"currency": "CZK"}) == {
        "Free": "Free", "$": "Up to CZK 250", "$$": "CZK 250-750", "$$$": "Over CZK 750"}


def test_a_draft_stays_off_the_site_until_asked_for(b, fake_root, capsys, monkeypatch):
    photo = {"Place 1": {"file": "1.jpg", "artist": "A", "license": "CC0", "source": "s"}}
    ready = guide(n=1)
    ready["items"][0]["hours"] = "Always open"
    put(fake_root, ready, photo)
    put(fake_root, guide(slug="draftville", n=1, draft=True))
    b.main()
    out = capsys.readouterr().out
    assert "drafts left out: draftville" in out and "WARNING" not in out
    assert not (fake_root / "dist" / "draftville").exists()
    assert "draftville" not in (fake_root / "dist" / "index.html").read_text() + (fake_root / "dist" / "sitemap.xml").read_text()
    monkeypatch.setattr(b.sys, "argv", ["build.py", "--drafts"])
    b.main()
    assert (fake_root / "dist" / "draftville" / "index.html").exists()
