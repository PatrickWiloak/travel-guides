"""scripts/optimize_images.py: shrink site/img/** to <=900px progressive JPEGs, in place."""
import pytest

PIL = pytest.importorskip("PIL")  # scripts/test.sh always provides Pillow; this only guards a bare run
from PIL import Image  # noqa: E402

import json  # noqa: E402

from conftest import run_script, write_json  # noqa: E402


def test_resizes_converts_and_is_idempotent(fake_root, capsys, monkeypatch):
    img = fake_root / "site" / "img" / "rome"
    img.mkdir(parents=True)
    Image.new("RGB", (1800, 1200), "red").save(img / "1.jpg", quality=95)
    Image.new("RGBA", (400, 300), (0, 255, 0, 128)).save(img / "2.png")
    Image.new("RGB", (1000, 500), "blue").save(img / "3.webp")
    (img / "credits.txt").write_text("not an image")

    run_script("optimize_images", fake_root, monkeypatch=monkeypatch)

    assert sorted(p.name for p in img.iterdir()) == ["1.jpg", "2.jpg", "3.jpg", "credits.txt", "t"]
    with Image.open(img / "1.jpg") as a:
        assert a.size == (900, 600) and a.format == "JPEG" and a.info.get("progressive") == 1
    with Image.open(img / "2.jpg") as c:
        assert c.size == (400, 300) and c.mode == "RGB"  # small images keep their size
    with Image.open(img / "3.jpg") as d:
        assert d.size == (900, 450)
    for name, size in (("1.jpg", (320, 213)), ("2.jpg", (320, 240)), ("3.jpg", (320, 160))):
        with Image.open(img / "t" / name) as t:
            assert t.size == size
    assert capsys.readouterr().out.startswith("images: ")

    before = {p.name: p.read_bytes() for p in img.glob("*.jpg")}
    run_script("optimize_images", fake_root, monkeypatch=monkeypatch)
    assert sorted(p.name for p in img.iterdir()) == ["1.jpg", "2.jpg", "3.jpg", "credits.txt", "t"]
    assert {p.name: p.read_bytes() for p in img.glob("*.jpg")} == before  # not re-encoded again
    assert sorted(p.name for p in (img / "t").iterdir()) == ["1.jpg", "2.jpg", "3.jpg"]


def test_credits_follow_a_converted_file(fake_root, monkeypatch):
    img = fake_root / "site" / "img" / "rome"
    img.mkdir(parents=True)
    Image.new("RGB", (400, 300), "red").save(img / "2.png")
    credits = fake_root / "content" / "rome.images.json"
    write_json(credits, {"A": {"file": "2.png"}, "B": {"file": "3.png"}})  # 3.png is not there
    write_json(fake_root / "content" / "paris.images.json", {"C": {"file": "1.jpg"}})
    run_script("optimize_images", fake_root, monkeypatch=monkeypatch)
    assert json.loads(credits.read_text()) == {"A": {"file": "2.jpg"}, "B": {"file": "3.png"}}
