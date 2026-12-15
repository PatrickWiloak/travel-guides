"""scripts/merge_research.py: research rows -> content/<slug>.json."""
import json

import pytest

from conftest import guide, load, run_script, write_json

mr = load("merge_research")


@pytest.fixture
def root(fake_root, monkeypatch):
    monkeypatch.setattr(mr, "ROOT", fake_root)
    write_json(fake_root / "content" / "testville.json", guide())
    return fake_root


def content(root):
    return json.loads((root / "content" / "testville.json").read_text())


def test_merges_fields_across_files_in_order(root, capsys):
    write_json(root / "research" / "testville" / "01.json", [
        {"n": 1, "address": "Via 1", "hours": "9-17", "price": "€5", "booking": "", "url": "https://a.test", "source": "s"},
    ])
    write_json(root / "research" / "testville" / "02.json", [
        {"n": 1, "price": "€6"},  # a later file wins
        {"n": 3, "hours": "10-12", "confidence": "high"},
    ])
    mr.main("testville")
    items = content(root)["items"]
    assert items[0]["address"] == "Via 1" and items[0]["hours"] == "9-17" and items[0]["price"] == "€6"
    assert items[0]["url"] == "https://a.test" and "booking" not in items[0]  # empty values are not written
    assert "source" not in items[0]  # sources stay in research/
    assert items[2]["hours"] == "10-12"
    assert "merged 3 research rows into testville.json" in capsys.readouterr().out


def test_low_confidence_hours_marked_once(root):
    write_json(root / "research" / "testville" / "01.json", [{"n": 2, "hours": "8-20", "confidence": "low"}])
    mr.main("testville")
    assert content(root)["items"][1]["hours"] == "8-20 (unconfirmed; check before you go)"
    mr.main("testville")  # a re-run sets the raw hours again and marks them once
    assert content(root)["items"][1]["hours"] == "8-20 (unconfirmed; check before you go)"


def test_low_confidence_already_marked_is_left_alone(root):
    write_json(root / "research" / "testville" / "01.json",
               [{"n": 2, "hours": "8-20 (unconfirmed)", "confidence": "low"}])
    mr.main("testville")
    assert content(root)["items"][1]["hours"] == "8-20 (unconfirmed)"


def test_low_confidence_without_hours_adds_nothing(root):
    write_json(root / "research" / "testville" / "01.json", [{"n": 2, "price": "€1", "confidence": "low"}])
    mr.main("testville")
    assert "hours" not in content(root)["items"][1]


def test_item_name_mismatch_refuses(root):
    write_json(root / "research" / "testville" / "01.json", [{"n": 1, "item": "Place 2", "hours": "x"}])
    with pytest.raises(SystemExit, match="01.json #1: research is for 'Place 2', item is 'Place 1'"):
        mr.main("testville")
    assert "hours" not in content(root)["items"][0]  # nothing written


@pytest.mark.xfail(strict=True, reason=(
    "BUG scripts/merge_research.py:24 - the reorder guard reads r['item'], but the research rows "
    "carry no 'item' key (research/rome/31-40.json names the place under 'name', the other four "
    "files not at all), so the documented 'a reorder can't misfile a fact' check never runs on "
    "real data and a re-merge after reordering silently files facts on the wrong item."))
def test_name_key_mismatch_refuses(root):
    write_json(root / "research" / "testville" / "01.json", [{"n": 1, "name": "Place 2", "hours": "x"}])
    with pytest.raises(SystemExit):
        mr.main("testville")


def test_output_keeps_unicode_and_trailing_newline(root):
    write_json(root / "research" / "testville" / "01.json", [{"n": 1, "price": "€7"}])
    mr.main("testville")
    raw = (root / "content" / "testville.json").read_text()
    assert "€7" in raw and raw.endswith("}\n")


def test_script_entry_point(root, monkeypatch, capsys):
    (root / "research" / "testville").mkdir(parents=True)
    run_script("merge_research", root, ["testville"], monkeypatch)
    assert "merged 0 research rows" in capsys.readouterr().out
