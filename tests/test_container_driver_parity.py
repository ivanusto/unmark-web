"""EngineOps drivers (cleanContainerFile / cleanTextFile) vs upstream's byte-level drivers.

Covers the UTF-8 BOM rule of upstream 30ad179: a leading EF BB BF is an
encoding signature and survives a clean, while any later U+FEFF is still a
Layer A carrier and goes. Upstream reference is clean_container(...,
also_layer_a_text=True) and clean_file.py's text path (decode_utf8_bom,
clean_text, encode_utf8_bom). Both sides use normalize_spaces=True.
"""

from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
UPSTREAM = Path(os.environ.get("WATERMARKS_UPSTREAM_DIR", ROOT.parent / "watermarks-remover"))
SCRIPTS = UPSTREAM / "service" / "scripts"
NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(
    NODE is None or not (SCRIPTS / "container_meta.py").is_file(),
    reason="needs node and an upstream checkout (WATERMARKS_UPSTREAM_DIR)",
)

if (SCRIPTS / "container_meta.py").is_file():
    sys.path.insert(0, str(SCRIPTS))
    from common import decode_utf8_bom, encode_utf8_bom  # type: ignore  # noqa: E402
    from container_meta import clean_container  # type: ignore  # noqa: E402
    from text_unicode import clean_text  # type: ignore  # noqa: E402

BOM = b"\xef\xbb\xbf"


def _js(req: dict) -> dict:
    req = dict(req, file=base64.b64encode(req["file"]).decode())
    proc = subprocess.run([NODE, str(ROOT / "tests" / "container_driver_cli.js")],
                          input=json.dumps(req), capture_output=True, text=True, check=True)
    out = json.loads(proc.stdout)
    out["buffer"] = base64.b64decode(out["buffer"])
    return out


def _upstream_container(tmp_path: Path, data: bytes, fmt: str) -> bytes:
    src, dest = tmp_path / "in", tmp_path / "out"
    src.write_bytes(data)
    clean_container(src, dest, fmt, also_layer_a_text=True, normalize_spaces=True)
    return dest.read_bytes()


def _upstream_text(data: bytes) -> bytes:
    text, bom = decode_utf8_bom(data)
    cleaned, _stats = clean_text(text)
    return encode_utf8_bom(cleaned, bom=bom)


HTML = "<html><body>Hi​ there <b>x</b> y</body></html>\n"
HTML_META = '<meta name="generator" content="Claude"><p data-ai="x">T​ext</p>\n'
MD = "---\ntitle: T\ngenerator: Claude\n---\nBody​ text\n"
MD_CRLF = "---\r\ntitle: T\r\ngenerator: Claude\r\n---\r\nBody​\r\n"

CASES = {
    "bom_kept": BOM + HTML.encode(),
    "bom_plus_later_feff": BOM + "<p>a﻿b</p>\n".encode(),
    "no_bom": HTML.encode(),
    "invalid_utf8": BOM + b"<p>caf\xe9 \xff\xfe</p>\n",
    "invalid_utf8_no_bom": b"<p>caf\xe9 \xff</p>\n",
    "bom_only": BOM,
    "empty": b"",
    "double_bom": BOM + BOM + b"<p>x</p>",
    "meta_dropped": BOM + HTML_META.encode(),
}
MD_CASES = {
    "bom_kept": BOM + MD.encode(),
    "bom_crlf": BOM + MD_CRLF.encode(),
    "no_bom": MD.encode(),
    "bom_plus_later_feff": BOM + b"# T\n\xef\xbb\xbfx\n",
    "invalid_utf8": BOM + b"---\ntitle: a\xff\n---\nb\n",
    "bom_only": BOM,
}


@pytest.mark.parametrize("name", sorted(CASES))
def test_clean_html_driver_parity(tmp_path: Path, name: str) -> None:
    got = _js({"op": "cleanContainerFile", "kind": "html", "file": CASES[name]})
    assert got["buffer"] == _upstream_container(tmp_path, CASES[name], "html")


@pytest.mark.parametrize("name", sorted(MD_CASES))
def test_clean_markdown_driver_parity(tmp_path: Path, name: str) -> None:
    got = _js({"op": "cleanContainerFile", "kind": "markdown", "file": MD_CASES[name]})
    assert got["buffer"] == _upstream_container(tmp_path, MD_CASES[name], "markdown")


@pytest.mark.parametrize("name", sorted(CASES))
def test_clean_text_driver_parity(name: str) -> None:
    got = _js({"op": "cleanTextFile", "file": CASES[name]})
    assert got["buffer"] == _upstream_text(CASES[name])
    assert got["transferred"]


def test_leading_bom_survives_and_embedded_one_goes() -> None:
    got = _js({"op": "cleanTextFile", "file": BOM + b"a\xef\xbb\xbfb"})
    assert got["buffer"] == BOM + b"ab"


def test_svg_keeps_leading_bom() -> None:
    # Not byte-compared with upstream: our SVG path adds a Layer A pass that
    # upstream's bytes-only clean_svg lacks, and that pass would strip the BOM
    # as U+FEFF. The documented behaviour is that the signature survives and
    # an embedded U+FEFF is removed.
    svg = BOM + b'<svg xmlns="http://www.w3.org/2000/svg"><text>a\xef\xbb\xbfb\xe2\x80\x8bc</text></svg>'
    got = _js({"op": "cleanContainerFile", "kind": "svg", "file": svg})
    assert got["buffer"].startswith(BOM)
    assert got["buffer"][3:] == b'<svg xmlns="http://www.w3.org/2000/svg"><text>abc</text></svg>'
