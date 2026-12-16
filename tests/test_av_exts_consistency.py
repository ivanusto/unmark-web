"""js/app.js owns a copy of the audio/video extension list. It must not drift.

The page routes a dropped file by extension before any engine is loaded, so it
cannot read AvMeta.AV_EXTS to do it. Two lists that must agree and nothing
checking that they do is how a newly supported format ends up read whole into
the tab instead of going through the slice driver, with no error anywhere.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(NODE is None, reason="needs node")


def test_page_av_extensions_match_the_engine() -> None:
    proc = subprocess.run([NODE, str(ROOT / "tests" / "av_exts_cli.js")],
                          capture_output=True, text=True, check=True)
    got = json.loads(proc.stdout)
    assert got["page"] is not None, "could not find AV_EXT in js/app.js"
    assert got["serverOnlyAv"] is not None, "could not find AV_SERVER_ONLY_EXT in js/app.js"
    page, server_only = set(got["page"]), set(got["serverOnlyAv"])
    assert page | server_only == set(got["engine"])
    assert not (page & server_only)
    # The page must route the server-only ones to the server, not offer them locally.
    assert got["serverOnlySpreadsAv"], "SERVER_ONLY_EXT must include AV_SERVER_ONLY_EXT"


def test_engine_extensions_match_upstream() -> None:
    scripts = Path(os.environ.get("WATERMARKS_UPSTREAM_DIR", ROOT.parent / "watermarks-remover")) / "service" / "scripts"
    if not (scripts / "av_meta.py").is_file():
        pytest.skip("needs an upstream checkout (WATERMARKS_UPSTREAM_DIR)")
    sys.path.insert(0, str(scripts))
    try:
        import av_meta  # type: ignore
    finally:
        sys.path.remove(str(scripts))
    proc = subprocess.run([NODE, str(ROOT / "tests" / "av_exts_cli.js")],
                          capture_output=True, text=True, check=True)
    engine = set(json.loads(proc.stdout)["engine"])
    assert engine == {e.lstrip(".") for e in av_meta.AV_EXTS}
