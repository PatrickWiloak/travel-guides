#!/usr/bin/env bash
# The pytest suite for the build/ranking/rendering scripts, with the coverage floor from
# pyproject.toml (fails under it). The pre-push gate runs this (.ci-local.json "test").
#
# Tools come from requirements-dev.txt through uv's cache (nothing installed in the repo or the
# system Python), on the same python3 the build and deploy use. No uv = a failure, not a skip.
#
# Not covered here, on purpose: scripts/seo/notify-search-engines.mjs and scripts/check-ci-local.mjs
# are generated copies of engineering-standards templates, tested at their source;
# scripts/deploy-pages.sh is the deploy (git push to gh-pages + live checks) - its build half is
# the build.py tested here.
set -euo pipefail
cd "$(dirname "$0")/.."
command -v uv >/dev/null 2>&1 || { echo "[test] UNCHECKED: uv not on PATH - refusing to report a pass" >&2; exit 1; }
exec uv run --quiet --no-project --python "$(command -v python3)" --with-requirements requirements-dev.txt -- python -m pytest "$@"
