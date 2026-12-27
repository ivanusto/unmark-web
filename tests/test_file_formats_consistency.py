"""The formats the page routes, offers in its file picker and names in its text.

XLSX and PPTX cleaned fine through a server for months while the picker hid
them and, with no server, the page called them unsupported instead of saying
one was needed. Nothing compared the lists, so nothing noticed.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
APP = (ROOT / "js" / "app.js").read_text(encoding="utf-8")
HTML = (ROOT / "index.html").read_text(encoding="utf-8")
I18N = (ROOT / "js" / "i18n.js").read_text(encoding="utf-8")

# Upstream cleans these too; the page has never offered them.
NOT_OFFERED = {"mdx", "tex", "ltx"}
# Spellings the text folds into one name.
SAME_AS = {"jpg": "jpeg", "heif": "heic", "tif": "tiff", "htm": "html", "md": "markdown"}


def _set(name: str) -> set[str]:
    m = re.search(rf"const {name} = new Set\(\[([^\n]*?)\]\)", APP)
    assert m, f"could not find {name} in js/app.js"
    return set(re.findall(r'"([a-z0-9]+)"', m.group(1)))


def _container_kind() -> set[str]:
    m = re.search(r"const CONTAINER_KIND = \{([^}]*)\}", APP)
    assert m, "could not find CONTAINER_KIND in js/app.js"
    return set(re.findall(r"(\w+):", m.group(1)))


def _routed() -> set[str]:
    return (_set("IMAGE_EXT") | _set("AV_EXT") | _set("AV_SERVER_ONLY_EXT") | _set("PLAIN_TEXT_EXT")
            | _set("SERVER_ONLY_EXT") | _container_kind())


def test_file_picker_offers_exactly_what_the_page_routes() -> None:
    m = re.search(r'id="file-input"[^>]*accept="([^"]*)"', HTML)
    assert m
    assert {e.strip().lstrip(".") for e in m.group(1).split(",")} == _routed()


def test_every_language_names_every_format_a_server_takes() -> None:
    texts = re.findall(r'dropDescServer: "([^"]*)"', I18N)
    assert len(texts) == 3
    wanted = {SAME_AS.get(e, e) for e in _routed()}
    for text in texts:
        named = set(re.findall(r"[a-z0-9]+", text.lower()))
        assert wanted <= named, wanted - named


def test_every_language_says_which_documents_need_a_server() -> None:
    texts = re.findall(r'dropDescBrowser: "([^"]*)"', I18N)
    texts += re.findall(r'data-i18n="dropDescBrowser">([^<]*)<', HTML)
    assert len(texts) == 4
    for text in texts:
        named = set(re.findall(r"[a-z0-9]+", text.lower()))
        assert _set("SERVER_ONLY_EXT") <= named, _set("SERVER_ONLY_EXT") - named


def test_document_formats_match_upstream() -> None:
    scripts = Path(os.environ.get("WATERMARKS_UPSTREAM_DIR", ROOT.parent / "watermarks-remover")) / "service" / "scripts"
    if not (scripts / "format_dispatch.py").is_file():
        pytest.skip("needs an upstream checkout (WATERMARKS_UPSTREAM_DIR)")
    sys.path.insert(0, str(scripts))
    try:
        import format_dispatch  # type: ignore
    finally:
        sys.path.remove(str(scripts))
    upstream = {e.lstrip(".") for e in format_dispatch.CONTAINER_EXTS}
    assert _container_kind() | _set("SERVER_ONLY_EXT") == upstream - NOT_OFFERED
