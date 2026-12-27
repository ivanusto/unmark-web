"""What the page asks the upstream service to do, and what it does when refused.

Two things here change a user's file: whether plain text is rewritten by a
model (Layer B) and whether an Office document keeps its title.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
NODE = shutil.which("node")
OK = {"status": 200}
OLD_SERVICE = {"status": 400, "error": "unknown option: layer_b"}

pytestmark = pytest.mark.skipif(NODE is None, reason="needs node")


def _run(name: str, *, keep: bool = False, rewrite: bool = False, reply: dict = OK, **extra) -> dict:
    req = {"name": name, "keepMeta": keep, "rewrite": rewrite, "reply": reply, **extra}
    proc = subprocess.run([NODE, str(ROOT / "tests" / "server_clean_cli.js")], input=json.dumps(req),
                          capture_output=True, text=True, check=True, timeout=30)
    return json.loads(proc.stdout)


def test_plain_text_is_not_rewritten_unless_asked() -> None:
    got = _run("a.txt")
    assert got["options"]["layer_b"] is False
    assert got["result"]["onDevice"] is False


def test_ticking_rewrite_leaves_layer_b_to_the_service() -> None:
    # Omitted rather than true: services up to v0.7.0 reject the key itself.
    assert "layer_b" not in _run("a.txt", rewrite=True)["options"]


@pytest.mark.parametrize("name", ["a.docx", "a.md", "a.png", "a.mp4", "a.pdf"])
@pytest.mark.parametrize("rewrite", [False, True])
def test_layer_b_is_never_sent_for_other_formats(name: str, rewrite: bool) -> None:
    assert "layer_b" not in _run(name, rewrite=rewrite)["options"]


@pytest.mark.parametrize("name", ["a.docx", "a.png", "a.txt"])
@pytest.mark.parametrize("keep", [False, True])
def test_strip_all_metadata_follows_the_keep_checkbox(name: str, keep: bool) -> None:
    options = _run(name, keep=keep)["options"]
    assert options["keep_non_ai_metadata"] is keep
    assert options["strip_all_metadata"] is (not keep)


def test_older_service_falls_back_to_this_device() -> None:
    got = _run("a.txt", reply=OLD_SERVICE)
    assert got["result"] == {"onDevice": True, "findings": ["cleanText", "serverNoLayerB"]}


def test_fallback_keeps_the_browser_size_limit() -> None:
    assert _run("a.txt", reply=OLD_SERVICE, size=(64 << 20) + 1)["error"] == "errTooLarge"


@pytest.mark.parametrize("reply", [
    {"status": 400, "error": "Layer B rewrite is required for text cleaning"},
    {"status": 400, "error": "unknown option: strip_all_metadata"},
    {"status": 500, "error": "unknown option: layer_b"},
    {"status": 401, "error": "unauthorized"},
])
def test_other_errors_are_reported_not_swallowed(reply: dict) -> None:
    assert _run("a.txt", reply=reply)["error"] == reply["error"]


def test_rewrite_checkbox_starts_hidden_and_unticked() -> None:
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    label = re.search(r'<label[^>]*id="opt-server-rewrite-wrap"[^>]*>.*?</label>', html, re.S)
    assert label and " hidden>" in label.group(0)
    box = re.search(r'<input[^>]*id="opt-server-rewrite"[^>]*>', label.group(0))
    assert box and "checked" not in box.group(0)
