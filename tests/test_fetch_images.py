"""scripts/fetch_images.py: Wikipedia lead image -> Commons licence check -> site/img + credits.
The network is faked at urllib.request.urlopen; no test touches Wikimedia."""
import io
import json
import urllib.parse

import pytest

from conftest import guide, item, load, run_script, write_json

fi = load("fetch_images")


class FakeNet:
    """Routes api() and download() calls; records every URL asked for."""

    def __init__(self, wiki=None, commons=None, files=None, fail_first=0):
        self.wiki, self.commons, self.files = wiki or {}, commons or {}, files or {}
        self.fail_first, self.urls = fail_first, []

    def __call__(self, req, timeout=None):
        url = req.full_url
        self.urls.append(url)
        assert req.get_header("User-agent") == fi.UA
        if self.fail_first:
            self.fail_first -= 1
            raise OSError("429 Too Many Requests")
        if url in self.files:
            return io.BytesIO(self.files[url])
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(url).query))
        host = urllib.parse.urlsplit(url).netloc
        body = (self.wiki if host == "en.wikipedia.org" else self.commons)(q)
        return io.BytesIO(json.dumps(body).encode())


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    slept = []
    monkeypatch.setattr(fi.time, "sleep", slept.append)
    return slept


def commons_page(title, license="CC BY-SA 4.0", mime="image/jpeg", artist="<a href='u'>Jane</a>  Doe", thumb=True):
    ii = {"url": f"https://upload.test/{title}", "descriptionurl": f"https://commons.test/wiki/{title}", "mime": mime,
          "extmetadata": {"LicenseShortName": {"value": license}, "LicenseUrl": {"value": "https://cc.test/l"},
                          "Artist": {"value": artist}}}
    if thumb:
        ii["thumburl"] = f"https://upload.test/thumb/{title}"
    return {"title": title, "imageinfo": [ii]}


# ---------- helpers ----------

def test_api_adds_format_and_returns_json(monkeypatch):
    net = FakeNet(wiki=lambda q: {"ok": q["action"], "fv": q["formatversion"], "fmt": q["format"]})
    monkeypatch.setattr(fi.urllib.request, "urlopen", net)
    assert fi.api("en.wikipedia.org", action="query") == {"ok": "query", "fv": "2", "fmt": "json"}


def test_api_retries_with_backoff_then_succeeds(monkeypatch, no_sleep):
    net = FakeNet(wiki=lambda q: {"ok": 1}, fail_first=2)
    monkeypatch.setattr(fi.urllib.request, "urlopen", net)
    assert fi.api("en.wikipedia.org", action="query") == {"ok": 1}
    assert no_sleep == [1, 2]


def test_api_gives_up_after_six_tries(monkeypatch, no_sleep):
    monkeypatch.setattr(fi.urllib.request, "urlopen", FakeNet(fail_first=99))
    with pytest.raises(RuntimeError, match="API failed \\(429 Too Many Requests\\)"):
        fi.api("en.wikipedia.org", action="query")
    assert no_sleep == [1, 2, 4, 8, 16, 32]


def test_download_retries_then_gives_up(monkeypatch, no_sleep):
    net = FakeNet(files={"https://f.test/a": b"bytes"}, fail_first=1)
    monkeypatch.setattr(fi.urllib.request, "urlopen", net)
    assert fi.download("https://f.test/a") == b"bytes"
    monkeypatch.setattr(fi.urllib.request, "urlopen", FakeNet(fail_first=99))
    with pytest.raises(RuntimeError, match="download failed: https://f.test/b"):
        fi.download("https://f.test/b")


def test_retry_waits_as_long_as_the_server_asks(no_sleep):
    ex = OSError("429")
    ex.headers = {"Retry-After": "30"}
    fi.wait(ex, 1)
    ex.headers = {"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT"}  # a date: use our own back-off
    fi.wait(ex, 3)
    assert no_sleep == [30, 8]


def test_a_wait_of_minutes_is_a_refusal_not_a_wait(no_sleep):
    ex = OSError("429")
    ex.headers = {"Retry-After": "600"}
    with pytest.raises(RuntimeError, match="wider than 960px"):
        fi.wait(ex, 0)
    assert no_sleep == []


def test_one_failed_download_does_not_stop_the_rest(monkeypatch, tmp_path):
    monkeypatch.setattr(fi, "ROOT", tmp_path)
    write_json(tmp_path / "content" / "x.json", {"items": [item(1, image="File:a.jpg"), item(2, image="File:b.jpg")]})
    monkeypatch.setattr(fi, "commons_infos", lambda names: {n: {"thumb": n, "page": "p", "license": "CC0", "license_url": "", "artist": "A", "mime": "image/jpeg"} for n in names})

    def download(url):
        if url == "a.jpg":
            raise RuntimeError("download failed: a.jpg")
        return b"jpg"
    monkeypatch.setattr(fi, "download", download)
    assert fi.run("x") == ["#1 Place 1 (download failed: a.jpg)"]
    assert (tmp_path / "site" / "img" / "x" / "2.jpg").read_bytes() == b"jpg"


def test_strip_html():
    assert fi.strip_html("<a href='x'>Jane</a>\n  <b>Doe</b> ") == "Jane Doe"
    assert fi.strip_html(None) == ""


@pytest.mark.parametrize("lic,ok", [
    ("Public domain", True), ("PD-old", True), ("CC0", True), ("CC BY 4.0", True), ("CC BY-SA 3.0", True),
    ("CC BY-SA", True), ("cc by 2.0 de", True),
    ("CC BY-NC 4.0", False), ("CC BY-ND 4.0", False), ("CC BY-NC-SA 4.0", False), ("Fair use", False), ("", False),
])
def test_license_allow_list(lic, ok):
    assert bool(fi.OK_LICENSE.match(lic)) is ok


def test_lead_images_batches_and_maps_redirects_back(monkeypatch):
    titles = [f"T{i}" for i in range(51)]

    def wiki(q):
        asked = q["titles"].split("|")
        pages = [{"title": "Resolved" if t == "T0" else t, **({"pageimage": f"{t}.jpg"} if t != "T5" else {})} for t in asked]
        res = {"pages": pages}
        if "T0" in asked:
            res["normalized"] = [{"from": "T0", "to": "T0n"}]
            res["redirects"] = [{"from": "T0n", "to": "Resolved"}]
        return {"query": res}

    net = FakeNet(wiki=wiki)
    monkeypatch.setattr(fi.urllib.request, "urlopen", net)
    out = fi.lead_images(titles)
    assert len(net.urls) == 2  # 50 per request
    assert out["T0"] == "T0.jpg"  # normalized + redirected title maps back to the one asked for
    assert "T5" not in out and out["T50"] == "T50.jpg"


def test_commons_infos_parses_metadata_and_skips_local_files(monkeypatch):
    def commons(q):
        assert q["titles"] == "File:a b.jpg|File:local.jpg|File:c.png"
        return {"query": {"normalized": [{"from": "File:c.png", "to": "File:C.png"}],
                          "pages": [commons_page("File:a b.jpg"), {"title": "File:local.jpg", "missing": True},
                                    commons_page("File:C.png", license="CC0", mime="image/png", artist="", thumb=False)]}}

    monkeypatch.setattr(fi.urllib.request, "urlopen", FakeNet(commons=commons))
    out = fi.commons_infos(["a b.jpg", "local.jpg", "c.png"])
    assert set(out) == {"a b.jpg", "c.png"}
    assert out["a b.jpg"] == {"thumb": "https://upload.test/thumb/File:a b.jpg", "page": "https://commons.test/wiki/File:a b.jpg",
                              "license": "CC BY-SA 4.0", "license_url": "https://cc.test/l", "artist": "Jane Doe", "mime": "image/jpeg"}
    assert out["c.png"]["thumb"] == "https://upload.test/File:C.png"  # no thumb -> original
    assert out["c.png"]["artist"] == "Unknown"


# ---------- run / main ----------

@pytest.fixture
def root(fake_root, monkeypatch):
    monkeypatch.setattr(fi, "ROOT", fake_root)
    return fake_root


def setup_guide(root):
    g = guide(n=5)
    g["items"][0]["wiki"] = "Colosseum"                     # ok, CC BY-SA, jpeg
    g["items"][1]["image"] = "File:Override_pic.png"        # explicit file override, png
    # item 3: no lead image on Wikipedia
    # item 4: lead image is non-free (not on Commons)
    # item 5: lead image has a disallowed licence
    write_json(root / "content" / "testville.json", g)
    return g


def site_net():
    def wiki(q):
        assert "Override" not in q["titles"]  # an override is never looked up on Wikipedia
        return {"query": {"pages": [{"title": "Colosseum", "pageimage": "Colosseo_2020.jpg"},
                                    {"title": "Place 3"},
                                    {"title": "Place 4", "pageimage": "Nonfree.jpg"},
                                    {"title": "Place 5", "pageimage": "NC.jpg"}]}}

    def commons(q):
        return {"query": {"pages": [commons_page("File:Colosseo 2020.jpg"),
                                    commons_page("File:Override pic.png", license="CC0", mime="image/png"),
                                    commons_page("File:NC.jpg", license="CC BY-NC 4.0")]}}

    return FakeNet(wiki=wiki, commons=commons, files={
        "https://upload.test/thumb/File:Colosseo 2020.jpg": b"JPEG1",
        "https://upload.test/thumb/File:Override pic.png": b"PNG2"})


def test_run_saves_free_images_credits_and_reports_the_rest(root, monkeypatch, capsys):
    setup_guide(root)
    monkeypatch.setattr(fi.urllib.request, "urlopen", site_net())
    missing = fi.run("testville")
    assert (root / "site" / "img" / "testville" / "1.jpg").read_bytes() == b"JPEG1"
    assert (root / "site" / "img" / "testville" / "2.png").read_bytes() == b"PNG2"
    man = json.loads((root / "content" / "testville.images.json").read_text())
    assert man["Place 1"] == {"file": "1.jpg", "source": "https://commons.test/wiki/File:Colosseo 2020.jpg",
                              "license": "CC BY-SA 4.0", "license_url": "https://cc.test/l", "artist": "Jane Doe"}
    assert man["Place 2"]["file"] == "2.png" and set(man) == {"Place 1", "Place 2"}
    assert missing == ["#3 Place 3 (no lead image)",
                       "#4 Place 4 (Nonfree.jpg: not on Commons (non-free?))",
                       "#5 Place 5 (NC.jpg: CC BY-NC 4.0)"]
    assert "#1 Place 1: CC BY-SA 4.0 - Jane Doe" in capsys.readouterr().out


def test_run_skips_items_already_fetched_and_rejects_non_images(root, monkeypatch):
    g = guide(n=2)
    write_json(root / "content" / "testville.json", g)
    out = root / "site" / "img" / "testville"
    out.mkdir(parents=True)
    (out / "1.jpg").write_bytes(b"old")
    write_json(root / "content" / "testville.images.json", {"Place 1": {"file": "1.jpg"}})

    def wiki(q):
        assert q["titles"] == "Place 2"  # Place 1 has its file on disk
        return {"query": {"pages": [{"title": "Place 2", "pageimage": "Clip.ogv"}]}}

    monkeypatch.setattr(fi.urllib.request, "urlopen", FakeNet(
        wiki=wiki, commons=lambda q: {"query": {"pages": [commons_page("File:Clip.ogv", license="CC0", mime="video/ogg")]}}))
    assert fi.run("testville") == ["#2 Place 2 (Clip.ogv: CC0)"]
    assert (out / "1.jpg").read_bytes() == b"old"


def test_run_with_everything_fetched_asks_nothing(root, monkeypatch):
    g = guide(n=1)
    g["items"][0]["image"] = "File:X.jpg"
    write_json(root / "content" / "testville.json", g)
    net = FakeNet(commons=lambda q: {"query": {"pages": []}})
    monkeypatch.setattr(fi.urllib.request, "urlopen", net)
    assert fi.run("testville") == ["#1 Place 1 (X.jpg: not on Commons (non-free?))"]
    assert all("wikipedia" not in u for u in net.urls)


def test_main_exits_nonzero_listing_missing(root, monkeypatch, capsys):
    setup_guide(root)
    write_json(root / "content" / "testville.images.json", {})
    monkeypatch.setattr(fi.urllib.request, "urlopen", site_net())
    monkeypatch.setattr(fi.sys, "argv", ["fetch_images.py"])  # no slug -> every guide, not the manifest
    with pytest.raises(SystemExit) as ex:
        fi.main()
    assert ex.value.code == 1
    assert "NO IMAGE for:\n  #3 Place 3" in capsys.readouterr().err


def test_main_all_present_exits_cleanly(root, monkeypatch):
    write_json(root / "content" / "testville.json", guide(n=1))
    out = root / "site" / "img" / "testville"
    out.mkdir(parents=True)
    (out / "1.jpg").write_bytes(b"x")
    write_json(root / "content" / "testville.images.json", {"Place 1": {"file": "1.jpg"}})
    monkeypatch.setattr(fi.sys, "argv", ["fetch_images.py", "testville"])
    fi.main()


def test_script_entry_point(fake_root, monkeypatch):
    write_json(fake_root / "content" / "testville.json", guide(n=0, count=0, items=[]))
    run_script("fetch_images", fake_root, ["testville"], monkeypatch)
    assert (fake_root / "site" / "img" / "testville").is_dir()


def test_run_refuses_a_vector_logo(root, monkeypatch):
    write_json(root / "content" / "testville.json", guide(n=1))
    monkeypatch.setattr(fi.urllib.request, "urlopen", FakeNet(
        wiki=lambda q: {"query": {"pages": [{"title": "Place 1", "pageimage": "Logo.svg"}]}},
        commons=lambda q: {"query": {"pages": [commons_page("File:Logo.svg", license="CC0", mime="image/svg+xml")]}}))
    assert fi.run("testville") == ["#1 Place 1 (Logo.svg: a logo or map, set `image`)"]
