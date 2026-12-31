"""Shared helpers: load the scripts/*.py files as modules, and run a script's source against a
fake repo root (ROOT comes from __file__, so the compiled code keeps its real filename for
coverage while __file__ points into tmp_path)."""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "scripts"


def load(name):
    spec = importlib.util.spec_from_file_location(f"tg_{name}", SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_script(name, fake_root, argv=None, monkeypatch=None):
    """Execute scripts/<name>.py as __main__ with ROOT resolving to fake_root.

    __file__ stays the real path (coverage attributes lines by it); only the script's own
    Path(__file__).resolve() is redirected into fake_root/scripts/."""
    real = SCRIPTS / f"{name}.py"
    fake = fake_root / "scripts" / f"{name}.py"
    fake.parent.mkdir(parents=True, exist_ok=True)
    orig_resolve = Path.resolve
    monkeypatch.setattr(Path, "resolve", lambda self, strict=False: fake if str(self) == str(real) else orig_resolve(self, strict))
    monkeypatch.setattr(sys, "argv", [name] + list(argv or []))
    glb = {"__file__": str(real), "__name__": "__main__"}
    exec(compile(real.read_text(), str(real), "exec"), glb)
    return glb


def item(n, **over):
    it = {"name": f"Place {n}", "cat": "Sights" if n % 2 else "Food", "area": "Centro", "time": "1 hour",
          "cost": "Free" if n % 3 == 0 else "€€", "why": f"Why {n} <matters>", "tip": f"Tip {n} & more"}
    it.update(over)
    return it


def guide(slug="testville", n=3, **over):
    g = {"slug": slug, "city": "Testville", "country": "Testland", "title": f"Top {n} in Testville",
         "description": "A test guide", "checked": "2026-12-06", "intro": "Intro text", "count": n,
         "items": [item(i) for i in range(1, n + 1)]}
    g.update(over)
    return g


@pytest.fixture
def fake_root(tmp_path):
    root = tmp_path / "repo"
    (root / "content").mkdir(parents=True)
    (root / "scripts" / "seo").mkdir(parents=True)
    (root / "scripts" / "seo" / "notify-search-engines.config.json").write_text(json.dumps({"indexNowKey": "abc123key"}))
    (root / "site.json").write_text((REPO / "site.json").read_text())
    (root / "site").mkdir()
    (root / "site" / "site-analytics.js").write_text("// analytics")
    return root


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False))
