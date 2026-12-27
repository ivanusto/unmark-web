"""Cross-engine parity for js/container_meta.js against upstream container_meta.py.

Covers the text-markup half of that module: the shared AI vocabulary, the
embedded data-URI scanner, and SVG inspect/clean. The ZIP and PDF halves are
not ported and are not exercised here.

Two things below are not ports of upstream code but reimplementations of
CPython behaviour the port stands on, so they are tested directly rather than
only through the functions that use them: `bytes.decode("utf-8", errors=...)`
in both modes upstream uses, and `base64.b64decode` / `quote_from_bytes` /
`unquote_to_bytes`. Getting any of them approximately right changes the bytes
that come out of clean_svg.

Requires `node` and an upstream checkout (WATERMARKS_UPSTREAM_DIR, default
../watermarks-remover). Skips cleanly when either is missing.
"""
from __future__ import annotations

import base64
import binascii
import json
import os
import random
import shutil
import subprocess
import sys
import urllib.parse
import zlib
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
    import container_meta  # type: ignore  # noqa: E402


# A scanner that stops advancing never returns, and without a limit that shows
# up as a CI job that hangs rather than as a failed test.
JS_TIMEOUT = 30


def _js(req: dict) -> dict:
    proc = subprocess.run([NODE, str(ROOT / "tests" / "container_meta_cli.js")],
                          input=json.dumps(req), capture_output=True, text=True, check=True,
                          timeout=JS_TIMEOUT)
    return json.loads(proc.stdout)


# --------------------------------------------------------------------------
# fixtures
# --------------------------------------------------------------------------

def png_chunk(kind: bytes, payload: bytes) -> bytes:
    return (len(payload).to_bytes(4, "big") + kind + payload
            + (zlib.crc32(kind + payload) & 0xFFFFFFFF).to_bytes(4, "big"))


def png(text_chunks: bytes = b"") -> bytes:
    ihdr = (1).to_bytes(4, "big") + (1).to_bytes(4, "big") + bytes([8, 2, 0, 0, 0])
    return (b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", ihdr) + text_chunks
            + png_chunk(b"IDAT", b"\x00" * 8) + png_chunk(b"IEND", b""))


PNG_AI = png(png_chunk(b"tEXt", b"Software\x00Midjourney"))
PNG_CLEAN = png()
JPEG_AI = (b"\xff\xd8\xff\xe1" + (20).to_bytes(2, "big") + b"Exif\x00\x00"
           + b"trainedAlgorithmicMedia"[:12] + b"\xff\xd9")

SVGS = {
    # The thirteen shapes upstream's own SVG hardening suite pins down.
    "doctype_entities": b"""<?xml version="1.0"?>
<!DOCTYPE svg [
  <!ENTITY lol "lol">
  <!ENTITY lol2 "&lol;&lol;&lol;">
]>
<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100">
  <circle cx="50" cy="50" r="40" />
</svg>""",
    "external_id_quoted_gt": b"""<?xml version="1.0"?>
<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd">
<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10" />
""",
    "multiline_external_id": b"""<?xml version="1.0"?>
<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG
1.1//EN" "http://www.w3.org/2000/svg">
<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10" />
""",
    "gt_close_in_dtd_comment": b"""<?xml version="1.0"?>
<!DOCTYPE svg [ <!-- ]> --> <!ENTITY x "y"> ]>
<svg xmlns="http://www.w3.org/2000/svg" />
""",
    "nested_internal_subset": b"""<?xml version="1.0"?>
<!DOCTYPE svg [ <!ENTITY a "x>y"> <!ENTITY b "b>c"> ]>
<svg xmlns="http://www.w3.org/2000/svg"><text>&a;</text></svg>
""",
    "decl_like_in_cdata": b"""<svg xmlns="http://www.w3.org/2000/svg">
<![CDATA[<!ENTITY legit "keep me"> <!DOCTYPE fake>]]>
<circle cx="1" cy="2" r="3" />
</svg>""",
    "decl_like_in_comment": b"""<svg xmlns="http://www.w3.org/2000/svg">
<!-- <!ENTITY legit "keep me"> -->
<circle cx="1" cy="2" r="3" />
</svg>""",
    "decl_like_in_attribute": b"""<svg xmlns="http://www.w3.org/2000/svg" title="<!ENTITY legit &quot;keep me&quot;>">
<circle cx="1" cy="2" r="3" />
</svg>""",
    "unterminated_declaration": b"""<svg xmlns="http://www.w3.org/2000/svg"><text>hi</text></svg>
<!ENTITY unterminated "no close""",
    "single_quoted_root_attrs": b"<svg xmlns='http://www.w3.org/2000/svg' generator='tool' inkscape:version='1.0' sodipodi:docname='x.svg' width='10'/>",
    "generator_like_text_content": b'<svg xmlns="http://www.w3.org/2000/svg"><text>run generator="tool" now</text></svg>',
    "attrs_alongside_declarations": b"""<?xml version="1.0"?>
<!DOCTYPE svg [
  <!ENTITY lol "lol">
]>
<svg xmlns="http://www.w3.org/2000/svg" width="100" height="100" generator="tool" inkscape:version="1.0" sodipodi:docname="x.svg" />""",
    "pi_containing_svg": b'<?xml-stylesheet type="text/css" href="<svg foo=1>"?>\n<svg xmlns="http://www.w3.org/2000/svg" generator="tool" width="10"/>',
    # Metadata blocks, XMP, AI comments, and the block shapes the linear
    # scanners exist for.
    "metadata_block": b'<svg xmlns="http://www.w3.org/2000/svg"><metadata><rdf:RDF>generator</rdf:RDF></metadata><circle r="1"/></svg>',
    "xmpmeta_block": b'<svg xmlns="http://www.w3.org/2000/svg"><x:xmpmeta xmlns:x="adobe:ns:meta/"><digitalSourceType>trainedAlgorithmicMedia</digitalSourceType></x:xmpmeta></svg>',
    "two_metadata_blocks": b'<svg><metadata>a</metadata><circle/><metadata>b</metadata></svg>',
    "unclosed_metadata": b'<svg><metadata><metadata><metadata><circle/></svg>',
    "metadata_close_before_open": b'<svg></metadata><metadata>x</metadata></svg>',
    "ai_comment": b'<svg xmlns="http://www.w3.org/2000/svg"><!-- generated by Claude --><circle r="1"/></svg>',
    "benign_comment": b'<svg xmlns="http://www.w3.org/2000/svg"><!-- drawn by hand --><circle r="1"/></svg>',
    "ai_comment_bang_close": b'<svg><!-- openai --!><circle r="1"/></svg>',
    "empty": b"",
    "not_xml_at_all": b"just some bytes, not markup",
    "c2pa_marker_bytes": b'<svg xmlns="http://www.w3.org/2000/svg"><desc>c2pa</desc></svg>',
    # Not valid UTF-8: surrogateescape has to carry these through clean_svg
    # untouched, and inspect has to decode them with "replace" instead.
    "invalid_utf8": b'<svg xmlns="http://www.w3.org/2000/svg"><text>\xff\xfe\x80 caf\xe9</text><metadata>x</metadata></svg>',
    "truncated_utf8_tail": b'<svg><text>\xe4\xb8</text></svg>',
    "embedded_png": b'<svg xmlns="http://www.w3.org/2000/svg"><image href="data:image/png;base64,'
                    + base64.b64encode(PNG_AI) + b'"/></svg>',
    "embedded_png_clean": b'<svg xmlns="http://www.w3.org/2000/svg"><image href="data:image/png;base64,'
                          + base64.b64encode(PNG_CLEAN) + b'"/></svg>',
    # Upstream #482: an empty element is not an opening tag, and a quoted "/>"
    # or ">" in an attribute value does not end one.
    "self_closing_metadata_then_block": (
        b'<svg xmlns="http://www.w3.org/2000/svg"><metadata/><rect width="10" height="10"/>'
        b"<metadata>Claude</metadata></svg>"),
    "self_closing_metadata_quoted_close": (
        b'<svg xmlns="http://www.w3.org/2000/svg"><metadata data-note="/>"/><rect width="10" height="10"/>'
        b'<metadata data-note="/>">Claude</metadata></svg>'),
    "self_closing_metadata_spaced": b"<svg><metadata id='a' /><g/><METADATA\n>Claude</METADATA ></svg>",
    "metadata_gt_in_quoted_attr": b'<svg><metadata note="a > b">Claude</metadata><rect/></svg>',
    "metadata_only_self_closing": b"<svg><metadata/><rect/></svg>",
    "metadata_unterminated_open": b"<svg><rect/></metadata><metadata foo",
    "metadata_unterminated_quote": b'<svg><metadata a="x>Claude</metadata><rect/></svg>',
    "metadata_quote_ends_on_gt": b'<svg><metadata></metadata><metadata a="x>',
    "metadata_name_prefix": (
        b"<svg><metadata-x>keep</metadata-x><metadata.y>keep</metadata><metadata>drop</metadata></svg>"),
    "metadata_nested_open": b"<svg><metadata><metadata>a</metadata><rect/></metadata></svg>",
    "self_closing_xmpmeta_then_block": (
        b"<svg><x:xmpmeta/><rect/><x:xmpmeta x:xmptk='a>b'>Claude</x:xmpmeta><circle/></svg>"),
    "metadata_open_flood": b"<metadata " * 8000 + b"/></metadata>",
    "metadata_self_closing_flood": b"<svg>" + b"<metadata/>" * 8000 + b"<metadata>x</metadata></svg>",
}

URI_TEXTS = {
    "none": "<p>nothing here</p>",
    "png_b64": '<img src="data:image/png;base64,' + base64.b64encode(PNG_AI).decode() + '">',
    "png_b64_clean": '<img src="data:image/png;base64,' + base64.b64encode(PNG_CLEAN).decode() + '">',
    "png_b64_newlines": '<img src="data:image/png;base64,'
                        + "\n".join(base64.b64encode(PNG_AI).decode()[i:i + 40]
                                    for i in range(0, len(base64.b64encode(PNG_AI)), 40)) + '">',
    "png_b64_unpadded": '<img src="data:image/png;base64,'
                        + base64.b64encode(PNG_AI).decode().rstrip("=") + '">',
    "png_percent": '<img src="data:image/png,' + urllib.parse.quote_from_bytes(PNG_AI) + '">',
    "jpeg_b64": '<img src="data:image/jpeg;base64,' + base64.b64encode(JPEG_AI).decode() + '">',
    "many_params": '<img src="data:image/png;charset=utf-8;foo=bar;base64,'
                   + base64.b64encode(PNG_AI).decode() + '">',
    "nested_svg": '<img src="data:image/svg+xml;base64,'
                  + base64.b64encode(SVGS["metadata_block"]).decode() + '">',
    "corrupt_payload": '<img src="data:image/png;base64,!!!!not base64!!!!">',
    "empty_payload": '<img src="data:image/png;base64,">',
    "no_comma": '<img src="data:image/png;base64">',
    "mime_only": '<img src="data:image/">',
    "redos_flood": "data:image/+;" * 400,
    "break_char_flood": 'data:image/png;base64,"' * 200,
    "two_uris": ('<img src="data:image/png;base64,' + base64.b64encode(PNG_AI).decode() + '">'
                 '<img src="data:image/png;base64,' + base64.b64encode(PNG_CLEAN).decode() + '">'),
    "stray_percent_in_b64": '<img src="data:image/png;base64,'
                            + base64.b64encode(PNG_AI).decode()[:8] + "%"
                            + base64.b64encode(PNG_AI).decode()[8:] + '">',
}

BLOBS = {
    "empty": b"",
    "plain": b"an ordinary caption",
    "c2pa": b"...c2pa...",
    "mixed_case": b"C2PA and DigitalSourceType",
    "both": b"c2pa jumbf trainedAlgorithmicMedia",
    "repeated": b"c2pa " * 40,
}

NAMED_VALUES = [
    ("generator", "Claude"),
    ("generator", "WordPress 6.4"),
    ("Generator", "ChatGPT"),
    ("creator", "Midjourney"),
    ("producer", "a person"),
    ("description", "Claude Monet painted this"),
    ("description", "contains c2pa manifest"),
    ("summary", "a static site generator"),
    ("title", "trained algorithmic media"),
    ("software", "Stable Diffusion"),
    ("tool", "aigc"),
    ("notes", "aigc"),
    ("notes", "this is not aigcx"),
    ("author", "synthid"),
    # Upstream #345 widened the naming keys and the free-text markers.
    ("generated-with", "Claude"),
    ("generated_with", "Claude"),
    ("written-by", "Gemini"),
    ("produced_by", "Sora"),
    ("authored-by", "a person"),
    ("made-with", "ChatGPT"),
    ("description", "Generated with Claude Code"),
    ("description", "written by a human being"),
    ("summary", "produced using a camera"),
    ("summary", "generatedwith no space is prose"),
]

B64_CASES = [
    "QUJD", "QUJ", "QU", "Q", "QUJDRA==", "QUJDRA=", "QUJDRA", "QU%JD", "QUJD====",
    "=QUJD", "QUJD=RA==", "QQ==QQ==", "QQ==", "QQ=A", "QQ=%=", "QUJDR=", "QUJDR==",
    "QUJDR=A", "QQ", "QQ=", "QUJDRA===", "A===", "QQ==A", "QQ==AA==", "", "====",
    "SGVsbG8sIHdvcmxkIQ==",
    # Long enough to cross the preallocated output buffer at every remainder,
    # and with the whitespace and stray characters CPython silently ignores.
    base64.b64encode(bytes(range(256)) * 9).decode(),
    base64.b64encode(bytes(range(256)) * 9 + b"x").decode(),
    base64.b64encode(bytes(range(256)) * 9 + b"xy").decode(),
    "\n".join(base64.b64encode(bytes(range(256)) * 4).decode()[i:i + 76] for i in range(0, 1368, 76)),
]


def _rand_bytes(n: int, seed: int) -> bytes:
    rng = random.Random(seed)
    return bytes(rng.randrange(0, 256) for _ in range(n))


# --------------------------------------------------------------------------
# the CPython behaviours the port reimplements
# --------------------------------------------------------------------------

DECODE_BLOBS = {
    "ascii": b"plain ascii",
    "utf8": "café 中文 \U0001f600".encode(),
    "lone_high": b"\xff\xfe",
    "truncated_2": b"\xe4\xb8",
    "truncated_3": b"\xf0\x9f\x98",
    "overlong": b"\xc0\xaf",
    "surrogate_encoded": b"\xed\xa0\x80",
    "above_max": b"\xf5\x80\x80\x80",
    "continuation_alone": b"\x80\x81\x82",
    "mixed": b"ok \xff then \xe4\xb8\xad more \xc3",
    "e0_bad_second": b"\xe0\x80\x80",
    "f4_bad_second": b"\xf4\x90\x80\x80",
    # Valid UTF-8, which is what the TextDecoder/TextEncoder fast paths handle.
    # Random bytes are almost never valid, so without these the fast paths were
    # reachable from the app and unreachable from the suite.
    "bom": "\ufeffhello".encode(),
    "bom_only": b"\xef\xbb\xbf",
    "bom_midway": "a\ufeffb".encode(),
    "astral": "\U0001f600\U0001d11e".encode(),
    "dotted_capital_i": "\u0130stanbul".encode(),
    "dotless_i": "\u0131rmak".encode(),
    "cjk_long": ("\u4e2d\u6587\u5b57" * 200).encode(),
    "ascii_long": b"a" * 4096,
    "all_ascii_bytes": bytes(range(0, 128)),
    "valid_then_bad_tail": "caf\u00e9 \u4e2d".encode() + b"\xff",
    **{f"random{i}": _rand_bytes(64, i) for i in range(12)},
}


@pytest.mark.parametrize("errors", ["surrogateescape", "replace"])
@pytest.mark.parametrize("name", sorted(DECODE_BLOBS))
def test_decode_utf8_matches_cpython(name: str, errors: str) -> None:
    data = DECODE_BLOBS[name]
    expected = data.decode("utf-8", errors=errors)
    assert _js({"mode": "decode", "file": base64.b64encode(data).decode(), "errors": errors})["text"] == expected


@pytest.mark.parametrize("name", sorted(DECODE_BLOBS))
def test_encode_utf8_round_trips_every_byte(name: str) -> None:
    data = DECODE_BLOBS[name]
    text = data.decode("utf-8", errors="surrogateescape")
    got = base64.b64decode(_js({"mode": "encode", "text": text})["file"])
    assert got == text.encode("utf-8", errors="surrogateescape") == data


@pytest.mark.parametrize("case", B64_CASES)
def test_b64decode_matches_cpython(case: str) -> None:
    try:
        expected = base64.b64decode(case)
    except binascii.Error:
        expected = None
    got = _js({"mode": "b64decode", "s": case})
    if expected is None:
        assert "error" in got, (case, got)
    else:
        assert "error" not in got, (case, got)
        assert base64.b64decode(got["data"]) == expected


@pytest.mark.parametrize("name", sorted(DECODE_BLOBS))
def test_quote_from_bytes_matches_cpython(name: str) -> None:
    data = DECODE_BLOBS[name]
    assert _js({"mode": "quote", "file": base64.b64encode(data).decode()})["text"] \
        == urllib.parse.quote_from_bytes(data)


@pytest.mark.parametrize("text", ["", "abc", "a%41b", "%ff%FE", "%zz", "100%", "a+b%2Fc", "%e4%b8%ad"])
def test_unquote_to_bytes_matches_cpython(text: str) -> None:
    got = base64.b64decode(_js({"mode": "unquote", "text": text})["file"])
    assert got == urllib.parse.unquote_to_bytes(text)


# --------------------------------------------------------------------------
# the ported functions
# --------------------------------------------------------------------------

_LONG_SCRIPT_PADDING = " ".join(f'data-{i}="x"' for i in range(300))

_AI_LD = '{"@type":"Image","digitalSourceType":"trainedAlgorithmicMedia"}'

HTMLS = {
    "empty": "",
    "no_meta": "<html><body><p>hello</p></body></html>",
    # The nine shapes upstream's own HTML tests pin down.
    "generator_ai": '<meta name="generator" content="ChatGPT">',
    "generator_cms": '<meta name="generator" content="WordPress 6.0">',
    "generator_cms_uppercase_attrs": '<META NAME="generator" CONTENT="WordPress 6.0">',
    "generator_cms_mixed_attrs": '<meta Name="generator" Content="WordPress 6.0">',
    "generator_claude_uppercase_attrs": '<META NAME="generator" CONTENT="Claude">',
    "page_with_meta_and_attr": """<html><head>
<meta name="generator" content="ChatGPT">
<meta name="viewport" content="width=device-width">
<meta name="description" content="ok">
</head><body data-ai-model="gpt">Hi</body></html>""",
    "jsonld_ai": ('<script type="application/ld+json">'
                  '{"@type":"CreativeWork","digitalSourceType":"trainedAlgorithmicMedia"}'
                  "</script>"),
    "jsonld_plain_and_regular_script": (
        '<script type="application/ld+json">{"@type":"Book","name":"plain"}</script>'
        '<script>var x = "trainedAlgorithmicMedia";</script>'),
    "jsonld_form_feed": ('<script\ftype="application/ld+json">'
                         '{"@type":"CreativeWork","digitalSourceType":"trainedAlgorithmicMedia"}'
                         "</script>"),
    "jsonld_long_open_tag": (f'<script {_LONG_SCRIPT_PADDING} type="application/ld+json">'
                             '{"@type":"Image","digitalSourceType":"trainedAlgorithmicMedia"}'
                             "</script>"),
    "jsonld_gt_in_quoted_attr": ('<script title="a > b" type="application/ld+json">'
                                 '{"@type":"Image","digitalSourceType":"trainedAlgorithmicMedia"}'
                                 "</script>"),
    # The free-prose rule from upstream #336 and #342: a description that talks
    # about generators is prose, a generator field that names one is not.
    "description_mentions_generator": '<meta name="description" content="a static site generator">',
    "description_mentions_c2pa": '<meta name="description" content="about c2pa manifests">',
    "property_and_content_same_value": '<meta property="Claude" content="Claude">',
    "creator_names_a_tool": '<meta name="creator" content="Midjourney">',
    "content_single_quotes": "<meta name='generator' content='Claude'>",
    "content_mismatched_quotes": '<meta name="generator" content=\'Claude">',
    # Shapes that exist to break the scanners.
    "unclosed_script": '<script type="application/ld+json">{"digitalSourceType":"x"}',
    "script_flood": "<script" * 500,
    "script_close_before_open": '</script><script type="application/ld+json">{"aigc":1}</script>',
    "nested_scripts": ('<script type="application/ld+json">{"a":1}'
                       '<script type="application/ld+json">{"digitalSourceType":"x"}</script></script>'),
    "meta_unclosed": '<meta name="generator" content="Claude"',
    "data_ai_variants": '<p data-ai="1" data-ai-model="gpt" data-aioli="x" data-ai-run-id="7">hi</p>',
    "embedded_png_in_img": '<img src="data:image/png;base64,' + base64.b64encode(PNG_AI).decode() + '">',
    "c2pa_meta": '<meta name="c2pa" content="manifest">',
    # Upstream #373: attribute values are read up to their real closing quote.
    # An apostrophe used to end the value early, so the owner's description
    # was read as a provenance *name* and deleted, and a marker behind one was
    # never seen by the free-prose scan.
    "description_with_apostrophe": '<meta name="description" content="Bob\'s favorite Claude Code skills">',
    "description_with_apostrophe_single_quoted": "<meta name='description' content='The \"Claude\" guide'>",
    "og_description_with_apostrophe": '<meta property="og:description" content="It\'s how Gemini users talk">',
    "marker_behind_apostrophe": '<meta name="description" content="Bob\'s C2PA manifest">',
    "generator_behind_apostrophe": '<meta name="generator" content="Bob\'s ChatGPT export">',
    "content_value_unterminated": '<meta name="description" content="Bob\'s Claude notes>',
    "content_value_with_cr": '<meta name="description" content="Bob\'s\rClaude notes">',
    "content_value_with_line_separator": '<meta name="description" content="Bob\'s\u2028Claude notes">',
    "content_value_with_newline": '<meta name="description" content="Bob\'s\nClaude notes">',
    # Upstream #366: a comment that names an AI tool, or says the page is
    # AI-generated or carries C2PA / content credentials, is provenance. A
    # build tool's comment is not.
    "comment_ai_tool": "<html><!-- generated by ChatGPT --><p>hi</p></html>",
    "comment_build_tool": "<html><!-- generated by Hugo 0.120 --><!-- TOC --><p>hi</p></html>",
    "comment_c2pa": "<!-- C2PA manifest attached --><p>x</p>",
    "comment_content_credentials": "<!-- Content Credentials: see manifest --><p>x</p>",
    "comment_ai_generated": "<!-- AI-generated draft --><p>x</p><!-- ai_generated --><!-- aigenerated -->",
    "comment_gpt_versions": "<!-- gpt4 --><!-- GPT-4o --><!-- gpt-\u0664 --><!-- chatgpt --><!-- chat gpt -->",
    "comment_dall_e_and_sd": "<!-- DALL-E 3 --><!-- dall\re --><!-- Stable\u2028Diffusion -->",
    "comment_bang_close": "<!-- Claude --!><p>x</p>",
    "comment_unclosed": "<p>x</p><!-- Claude wrote this",
    "comment_multiline": "<!--\n  Written with Claude\n-->\n<p>x</p>",
    "comment_inside_script": '<script>/* <!-- openai --> */</script>',
    "comment_and_jsonld": ('<!-- synthid -->'
                           '<script type="application/ld+json">{"digitalSourceType":"trainedAlgorithmicMedia"}</script>'
                           '<p data-ai-model="x">y</p>'),
    "comment_word_boundaries": "<!-- egpt-4 --><!-- mai-generated --><!-- claudette -->",
    # Upstream #364: one U+0130 used to shift every later offset in the script
    # and data-URI scanners (see the section at the end of this file).
    # Upstream #401: the META tag match skips quoted values, so a '>' inside
    # `content` neither truncates the tag nor leaves stray text behind.
    "meta_gt_in_quoted_content": ('<html><head><meta name="description" '
                                  'content="Compare Claude > GPT-4o performance"></head><body>Body</body></html>'),
    "meta_gt_hides_marker": ('<html><head><meta name="keywords" '
                             'content="notes > generated by ChatGPT"></head><body>Body</body></html>'),
    "meta_gt_single_quoted": "<meta name='description' content='a > b Claude'><p>x</p>",
    "meta_generator_no_gt": ('<html><head>\n<meta name="generator" content="ChatGPT">\n'
                             '<meta name="viewport" content="width=device-width">\n</head></html>'),
    # Upstream #407: _meta_attrs is one forward scan with the regex's rules.
    "meta_apostrophe_in_double_quotes": '<meta name="description" content="Bob\'s Claude notes">',
    "meta_unquoted_value": "<meta name=description content=Claude>",
    "meta_unquoted_generator": "<meta name=generator content=Claude>",
    "meta_unclosed_quote": '<meta name="description" content="unterminated Claude>',
    "meta_filename_substring": '<meta filename="Claude">',
    "meta_duplicate_name_later_wins": '<meta NAME="generator" name="description" content="Claude notes">',
    "meta_duplicate_name_later_wins_ai": '<meta name="description" name="generator" content="Claude">',
    "meta_whitespace_around_equals": '<meta content\t=\n"Claude" name  =  "generator">',
    "meta_empty_content": '<meta name="generator" content="">',
    "meta_property_generator": '<meta property="og:description" generator="WordPress">',
    # Upstream #400: data-ai is the bare name or a data-ai-/data-ai_ separator.
    "data_ai_bare": '<div data-ai="gpt">Hi</div>',
    "data_ai_hyphen": '<div data-ai-x="1">Hi</div>',
    "data_ai_underscore": "<div data-ai_x='1'>Hi</div>",
    "data_ai_underscore_model": "<div data-ai_model='gpt'>Hi</div>",
    "data_aid_not_ai": '<div data-aid="42">Donor</div>',
    "data_airline_not_ai": '<span data-airline="LH">Lufthansa</span>',
    "data_ai_mixed": ('<div data-aid="42" data-ai="gpt" data-airline="LH" data-ai-x="1" '
                      'data-ai_x="2">Hi</div>'),
    # Upstream 6f8be67: data-ai* is read only from real start tags.
    "data_ai_in_body_prose": '<p>Write data-ai="x" on the element.</p><div data-ai="y">Hi</div>',
    "data_ai_value_other_quote": '<div data-ai-model="he said \'hi\'">Hi</div>',
    "data_ai_value_other_quote_sq": "<div data-ai-model='say \"hi\"' id=a>Hi</div>",
    "data_ai_multiline_value": '<div data-ai-note="line one\nline two" id="a">Hi</div>',
    "data_ai_gt_in_other_value": '<a title="a > b" data-ai="x" href="/">go</a>',
    "data_ai_unterminated_tag": '<p>ok</p><div data-ai="x" class="a"',
    "data_ai_unterminated_quote": '<div data-ai="x" title="never closes>Hi</div>',
    "data_ai_unquoted_value": "<div data-ai=gpt id=1>Hi</div>",
    "data_ai_aid_airline": '<div data-aid="1" data-airline="LH">Hi</div>',
    "data_ai_bare_only": '<div data-ai="x">Hi</div>',
    "data_ai_underscore_tail": '<div data-ai_model="x">Hi</div>',
    "data_ai_self_closing": '<img src="a.png" data-ai="x"/>',
    "data_ai_self_closing_spaced": '<img src="a.png" data-ai="x" />',
    "data_ai_in_comment": '<!-- <div data-ai="x"> -->\n<p>Hi</p>',
    "data_ai_in_closing_tag": '<p>Hi</p data-ai="x"><br>',
    "data_ai_doctype": '<!DOCTYPE html data-ai="x"><html><body>Hi</body></html>',
    "data_ai_uppercase": '<DIV DATA-AI-X="1" Data-Ai="2">Hi</DIV>',
    "data_ai_quote_after_non_equals": '<div title=it"s data-ai="x" id=2>Hi</div>',
    "data_ai_quote_after_non_equals_gt": "<div title=a'b>Hi</div><p data-ai=\"x\">y</p>",
    "data_ai_spaces_around_equals": '<div data-ai \t=\n "x" id="y">Hi</div>',
    "data_ai_astral_letter_tag": '<\U0001d400 data-ai="x">Hi</\U0001d400>',
    "data_ai_non_letter_after_lt": '< div data-ai="x">1 < 2 <3 data-ai="y"> done',
    "data_ai_dotless_i": '<div data-a\u0131="x" DATA-A\u0130-x="y">Hi</div>',
    "data_ai_many_tags": '<p data-ai="1">a</p><p data-ai-x=\'2\'>b</p><p>c</p><b data-ai_y="3" class=z>d</b>',
    "data_ai_flood_no_gt": "<a " * 200000,
    "dotted_capital_i_before_jsonld": ('<p>\u0130stanbul</p><SCRIPT type="application/ld+json">'
                                       '{"digitalSourceType":"trainedAlgorithmicMedia"}</SCRIPT>'
                                       '<script>const city = "\u0130zmir";</script>'),
    # Upstream #481: "/" between attributes is a separator. The attribute scan
    # used to stop advancing on one, so these never returned on either engine.
    "script_self_closing": '<script src="app.js"/><script>1</script>',
    "script_self_closing_spaced": '<script src="app.js" /></script><p>x</p>',
    "script_slash_only": "<script/>x</script>",
    "script_slash_before_type": f'<script/type="application/ld+json">{_AI_LD}</script>',
    "script_spaced_slash_before_type": f'<script / type="application/ld+json">{_AI_LD}</script>',
    "script_slash_after_type": f'<script type="application/ld+json"/>{_AI_LD}</script>',
    "script_slash_between_attrs": f'<script async/ /defer//type="application/ld+json">{_AI_LD}</script>',
    "script_unquoted_type_with_slash": f"<script type=application/ld+json>{_AI_LD}</script>",
    "script_unquoted_src_trailing_slash": "<script src=app.js/>1</script>",
    "script_slash_after_equals": f'<script type=/ "application/ld+json">{_AI_LD}</script>',
    # Upstream #462: this name is a layout setting in Claude Artifact pages.
    "viewport_fit_sides": '<meta name="claude:viewport-fit-sides" content="cover">',
    "viewport_fit_sides_case": "<META CONTENT='cover' NAME='Claude:Viewport-Fit-Sides'>",
    "viewport_fit_sides_property": '<meta property="claude:viewport-fit-sides" content="cover">',
    "viewport_other_claude_name": '<meta name="claude:generated" content="true">',
    "viewport_longer_name": '<meta name="claude:viewport-fit-sides-x" content="cover">',
    "viewport_other_attr_vendor": ('<meta name="claude:viewport-fit-sides" content="cover" '
                                   'data-source="anthropic">'),
    "viewport_generated_content": '<meta name="claude:viewport-fit-sides" content="Generated by ChatGPT">',
    "viewport_name_twice": ('<meta name="claude:viewport-fit-sides" id="claude:viewport-fit-sides" '
                            'content="cover">'),
}

# The subagent definition from upstream's own regression test: `tools` carries
# "claude" inside an MCP tool name, and `model` is in AI_FRONTMATTER_KEYS.
AGENT_FM = (
    "---\n"
    "name: inbox-router\n"
    'description: "Triages the inbox and routes each mail to its project."\n'
    "tools: Read, Write, Edit, mcp__claude_ai_acme__mail__get-message\n"
    "model: opus\n"
    "---\n"
    "\nYou are the inbox router.\n"
)

MARKDOWNS = {
    "empty": "",
    "no_frontmatter": "# Title\n\nJust a body.\n",
    # The five shapes upstream's own markdown tests pin down.
    "ai_keys": "---\ntitle: Hello\ngenerator: Claude\nai_generated: true\n---\nBody\u200b text.\n",
    "blank_line_inside": "---\ntitle: Demo\n\nauthor: you\n---\nBody\n",
    "nested_children_of_dropped_key": "---\ntitle: Demo\nmodel:\n  name: claude-opus\n  version: 4\nauthor: you\n---\nBody\n",
    "nested_then_generator": "---\ntitle: Demo\nmodel:\n  name: claude-opus\ngenerator: Claude\n---\nBody\n",
    "comments_and_lists": "---\n# editorial notes\ntitle: Demo\ntags:\n  - one\n  - two\n---\nBody\n",
    # Value-side rules.
    "value_hit_on_named_key": "---\ncreator: Midjourney\ntitle: Demo\n---\nBody\n",
    "value_prose_on_free_key": "---\ndescription: a static site generator\n---\nBody\n",
    "value_marker_on_free_key": "---\ndescription: carries a c2pa manifest\n---\nBody\n",
    # Frontmatter shapes.
    "only_ai_keys": "---\ngenerator: Claude\n---\n\n\nBody\n",
    "crlf": "---\r\ntitle: Demo\r\ngenerator: Claude\r\n---\r\nBody\r\n",
    "unterminated_frontmatter": "---\ntitle: Demo\ngenerator: Claude\nBody\n",
    "not_at_start": "Intro\n---\ngenerator: Claude\n---\nBody\n",
    "dotted_key": "---\nai.generator: Claude\ntitle: Demo\n---\nBody\n",
    # Upstream #345: a Claude Code agent or skill definition is configuration,
    # not provenance, and clean_markdown drops the whole key on a value hit, so
    # cleaning one used to delete its tool grant and its model outright.
    "agent_definition": AGENT_FM,
    "agent_definition_allowed_tools": AGENT_FM.replace("tools:", "allowed-tools:"),
    "agent_definition_with_watermark": AGENT_FM.replace(
        'description: "Triages the inbox and routes each mail to its project."',
        "description: Generated with Claude Code"),
    "agent_shape_two_of_three": "---\nname: notes\ndescription: about things\nmodel: gpt-4\n---\n\nbody\n",
    "prose_mentioning_vendor": "---\ntitle: How to use Claude Code\nauthor: JJ\n---\n\nbody\n",
    "generated_with_key": "---\ntitle: Notes\ngenerated-with: Claude\n---\n\nbody\n",
    "made_with_key": "---\ntitle: Notes\nmade_with: ChatGPT\n---\n\nbody\n",
    "written_by_key": "---\ntitle: Notes\nwritten-by: Gemini\n---\n\nbody\n",
    "c2pa_key": "---\ntitle: Notes\nc2pa: manifest\n---\n\nbody\n",
    "model_gpt4_non_agent": "---\ntitle: Notes\nmodel: gpt-4\n---\n\nbody\n",
    "free_text_generated_with": "---\nabstract: Generated with a large language model\n---\nBody\n",
    "embedded_png": '![x](data:image/png;base64,' + base64.b64encode(PNG_AI).decode() + ')\n',
    "frontmatter_and_embedded_png": ("---\ngenerator: Claude\n---\n![x](data:image/png;base64,"
                                     + base64.b64encode(PNG_AI).decode() + ")\n"),
    # Upstream #366: provenance comments in the prose, never inside a fenced
    # code block, with CommonMark's rules for where a fence opens and closes.
    "comment_in_prose": "# Title\n\n<!-- generated by ChatGPT -->\nBody\n",
    "comment_build_tool": "# Title\n<!-- toc -->\n<!-- generated by mkdocs -->\nBody\n",
    "comment_in_backtick_fence": "Intro\n```html\n<!-- generated by Claude -->\n```\n<!-- Claude -->\n",
    "comment_in_tilde_fence": "~~~\n<!-- openai -->\n~~~\nafter\n",
    "fence_not_closed_by_suffix": "```\n``` not a close\n<!-- Claude -->\n```\n<!-- Claude -->\n",
    "fence_closed_by_longer_run": "```\n<!-- Claude -->\n`````\n<!-- Claude -->\n",
    "fence_not_closed_by_shorter_run": "````\n<!-- Claude -->\n```\n<!-- Claude -->\n````\n",
    "fence_not_closed_by_other_char": "```\n<!-- Claude -->\n~~~\n<!-- Claude -->\n",
    "fence_info_string_with_backtick": "``` a`b\n<!-- Claude -->\n```\n<!-- gemini -->\n",
    "fence_unclosed": "<!-- Claude -->\n```\n<!-- Claude -->\n",
    "fence_indented_three": "   ```\n<!-- Claude -->\n   ```\n<!-- Claude -->\n",
    "fence_indented_four": "    ```\n<!-- Claude -->\n    ```\n<!-- Claude -->\n",
    "fence_crlf": "```\r\n<!-- Claude -->\r\n```  \r\n<!-- Claude -->\r\n",
    "fence_after_cr_only": "x\r```\n<!-- Claude -->\n",
    "fence_after_line_separator": "x\u2028```\n<!-- Claude -->\n",
    "comment_spanning_fence": "<!-- Claude\n```\n-->\n```\n",
    "comment_c2pa": "<!-- c2pa manifest -->\nBody\n",
    "comment_content": "<!-- content credentials -->\nBody\n",
    "comment_and_frontmatter": "---\ntitle: T\ngenerator: Claude\n---\n<!-- made with Claude -->\nBody\n",
    "comment_only_document": "<!-- Claude -->",
    # Upstream #402: a value may continue past its key line, and both engines
    # scan the joined text.
    "fm_folded_block_scalar": ("---\ntitle: My doc\ndescription: >\n  This page was generated by ChatGPT\n"
                               "  and reviewed by a human.\n---\n# Body\n"),
    "fm_literal_block_scalar": "---\nsummary: |\n  notes authored by Claude\n  second line\n---\nBody\n",
    "fm_list_items": "---\ntitle: Keep\nsources:\n  - generated by ChatGPT\n  - human notes\n---\n# Body\n",
    "fm_list_items_dash_at_margin": "---\ntitle: Keep\nsources:\n- generated by ChatGPT\n- human notes\n---\n# Body\n",
    "fm_wrapped_plain_value": ("---\ndescription: this is a long\n  wrapped value written by Claude\n---\n# Body\n"),
    "fm_single_line_value": "---\ndescription: This page was generated by ChatGPT\ntitle: My doc\n---\n# Body\n",
    "fm_multiline_no_marker": ("---\ndescription: >\n  An ordinary multi-line\n  description about cooking.\n"
                               "tags:\n  - one\n  - two\n---\nBody\n"),
    "fm_blank_and_comment_inside_block": ("---\ndescription: >\n  first line\n\n  # a comment\n"
                                          "  written by Claude\ntitle: Keep\n---\nBody\n"),
    "fm_blank_and_comment_inside_clean_block": ("---\ndescription: >\n  first line\n\n  # a comment\n"
                                                "  second line\ntitle: Keep\n---\nBody\n"),
    "fm_marker_only_on_last_key": "---\ntitle: Keep\nsummary: |\n  line one\n  generated by Gemini\n---\nBody\n",
    "fm_empty_first_line_value": "---\nsummary:\n  generated by Gemini\ntitle: Keep\n---\nBody\n",
    "fm_crlf_block_scalar": "---\r\nsummary: >\r\n  generated by Gemini\r\ntitle: Keep\r\n---\r\nBody\r\n",
    "fm_agent_multiline_description": (
        "---\nname: inbox-router\ndescription: >\n  Triages the inbox.\n  Generated with Claude Code\n"
        "tools: Read, Write\nmodel: opus\n---\n\nYou are the router.\n"),
    "fm_agent_multiline_description_clean": (
        "---\nname: inbox-router\ndescription: >\n  Triages the inbox and routes mail\n  to projects.\n"
        "tools: Read, Write\nmodel: opus\n---\n\nYou are the router.\n"),
    "fm_agent_phrase_on_continuation_only": (
        "---\nname: x\ndescription:\n  generated by ChatGPT\ntools: Read\n---\nBody\n"),
    "comment_in_frontmatter": "---\ntitle: T\n# <!-- Claude -->\n---\nBody\n",
    "dotted_capital_i_before_uri": ("\u0130stanbul\n![one](DATA:IMAGE/png;base64,"
                                    + base64.b64encode(PNG_AI).decode() + ")\n"),
    # Upstream 30ad179: line endings survive a clean, and an untouched
    # frontmatter block is returned byte for byte.
    "crlf_no_drop": "---\r\ntitle: Demo\r\nauthor: you\r\n---\r\nBody\r\n",
    "crlf_with_drop": "---\r\ntitle: Demo\r\ngenerator: Claude\r\nauthor: you\r\n---\r\nBody\r\n",
    "mixed_lf_crlf_block": "---\ntitle: Demo\r\ngenerator: Claude\nauthor: you\r\n---\nBody\n",
    "all_dropped_body_blank_lines": "---\ngenerator: Claude\nmodel: gpt\n---\n\n\nBody\n",
    "all_dropped_crlf_body_blank_lines": "---\r\ngenerator: Claude\r\n---\r\n\r\nBody\r\n",
    "lf_regression_drop": "---\ntitle: Demo\ngenerator: Claude\n---\nBody\n",
    "lf_no_drop_trailing_blank": "---\ntitle: Demo\n\n---\nBody\n",
}


@pytest.mark.parametrize("name", sorted(BLOBS))
def test_blob_hits_parity(name: str) -> None:
    data = BLOBS[name]
    has_c2pa, has_ai, findings = container_meta._blob_hits(data)
    got = _js({"mode": "blob_hits", "file": base64.b64encode(data).decode()})
    assert got == {"has_c2pa": has_c2pa, "has_ai": has_ai, "findings": findings}


@pytest.mark.parametrize("name,value", NAMED_VALUES)
def test_named_value_is_ai_parity(name: str, value: str) -> None:
    expected = container_meta.named_value_is_ai(name, value)
    assert _js({"mode": "named_value", "name": name, "value": value})["is_ai"] == expected


@pytest.mark.parametrize("name", sorted(URI_TEXTS))
def test_inspect_embedded_data_uris_parity(name: str) -> None:
    text = URI_TEXTS[name]
    has_c2pa, has_ai, findings = container_meta._inspect_embedded_data_uris(text)
    got = _js({"mode": "uri_inspect", "text": text})
    assert got == {"has_c2pa": has_c2pa, "has_ai": has_ai, "findings": findings}


@pytest.mark.parametrize("strip_all", [True, False])
@pytest.mark.parametrize("name", sorted(URI_TEXTS))
def test_clean_embedded_data_uris_parity(name: str, strip_all: bool) -> None:
    text = URI_TEXTS[name]
    expected_text, expected_actions = container_meta._clean_embedded_data_uris(
        text, strip_all_metadata=strip_all)
    got = _js({"mode": "uri_clean", "text": text, "options": {"stripAllMetadata": strip_all}})
    assert got["text"] == expected_text
    assert got["actions"] == expected_actions


@pytest.mark.parametrize("name", sorted(SVGS))
def test_inspect_svg_parity(name: str) -> None:
    data = SVGS[name]
    has_c2pa, has_ai, findings, _details = container_meta.inspect_svg(data)
    got = _js({"mode": "svg_inspect", "file": base64.b64encode(data).decode()})
    assert got == {"has_c2pa": has_c2pa, "has_ai": has_ai, "findings": findings}


@pytest.mark.parametrize("name", sorted(SVGS))
def test_clean_svg_parity(name: str) -> None:
    data = SVGS[name]
    expected_bytes, expected_actions = container_meta.clean_svg(data)
    got = _js({"mode": "svg_clean", "file": base64.b64encode(data).decode()})
    assert base64.b64decode(got["data"]) == expected_bytes
    assert got["actions"] == expected_actions


def test_clean_svg_preserves_bytes_that_are_not_utf8() -> None:
    """The reason clean_svg decodes with surrogateescape rather than replace.

    Without it every invalid byte comes back as U+FFFD and the file is
    rewritten rather than cleaned.
    """
    data = SVGS["invalid_utf8"]
    got = base64.b64decode(_js({"mode": "svg_clean", "file": base64.b64encode(data).decode()})["data"])
    assert b"\xff\xfe\x80" in got
    assert b"caf\xe9" in got


@pytest.mark.parametrize("name", sorted(HTMLS))
def test_inspect_html_parity(name: str) -> None:
    text = HTMLS[name]
    has_c2pa, has_ai, findings, _details = container_meta.inspect_html(text)
    got = _js({"mode": "html_inspect", "text": text})
    assert got == {"has_c2pa": has_c2pa, "has_ai": has_ai, "findings": findings}


@pytest.mark.parametrize("name", sorted(HTMLS))
def test_clean_html_parity(name: str) -> None:
    text = HTMLS[name]
    expected_text, expected_actions = container_meta.clean_html(text)
    got = _js({"mode": "html_clean", "text": text})
    assert got["text"] == expected_text
    assert got["actions"] == expected_actions


@pytest.mark.parametrize("name", sorted(MARKDOWNS))
def test_inspect_markdown_parity(name: str) -> None:
    text = MARKDOWNS[name]
    has_c2pa, has_ai, findings, details = container_meta.inspect_markdown(text)
    got = _js({"mode": "md_inspect", "text": text})
    assert got == {"has_c2pa": has_c2pa, "has_ai": has_ai, "findings": findings,
                   "details": {"has_frontmatter": details["has_frontmatter"], "keys": details["keys"]}}


@pytest.mark.parametrize("name", sorted(MARKDOWNS))
def test_clean_markdown_parity(name: str) -> None:
    text = MARKDOWNS[name]
    expected_text, expected_actions = container_meta.clean_markdown(text)
    got = _js({"mode": "md_clean", "text": text})
    assert got["text"] == expected_text
    assert got["actions"] == expected_actions


@pytest.mark.parametrize("name", sorted(MARKDOWNS))
def test_cleaned_markdown_is_no_longer_flagged(name: str) -> None:
    """Round-trip, on both engines: a cleaned document reports nothing AI-ish.

    Upstream asserts this for one document; asserting it for every fixture is
    what catches a clean that removes the finding string without removing what
    produced it.
    """
    cleaned = _js({"mode": "md_clean", "text": MARKDOWNS[name]})["text"]
    again = _js({"mode": "md_inspect", "text": cleaned})
    _c2, has_ai, findings, _d = container_meta.inspect_markdown(cleaned)
    assert again["has_ai"] == has_ai
    assert again["findings"] == findings


# --------------------------------------------------------------------------
# a divergence that ended
# --------------------------------------------------------------------------
#
# Upstream used to lowercase the whole document to locate "<script" and
# "data:image/", then index the ORIGINAL string with the result's offsets.
# That holds only while lowercasing preserves length, and U+0130 (LATIN
# CAPITAL LETTER I WITH DOT ABOVE) lowercases to two characters in Python and
# in JavaScript alike, so one such character hid a JSON-LD provenance block
# and mis-parsed an embedded data URI into MIME type "ng". This port always
# lowercased ASCII only. Reported as guillaumemeyer/watermarks-remover#354 and
# fixed upstream by #364 the same way (str.maketrans over A-Z). These tests
# used to assert the divergence in both directions; they now assert that the
# two sides agree on the inputs that used to separate them.

DOTTED_I = "\u0130"
DOTTED_I_HTML = (f"<p>{DOTTED_I}</p>"
                 '<script type="application/ld+json">'
                 '{"digitalSourceType":"trainedAlgorithmicMedia"}</script>')
DOTTED_I_URI = f'<p>{DOTTED_I}</p><img src="data:image/png;base64,' + base64.b64encode(PNG_AI).decode() + '">'


def test_dotted_capital_i_no_longer_hides_a_jsonld_block() -> None:
    _c2, has_ai, findings, _d = container_meta.inspect_html(DOTTED_I_HTML)
    assert has_ai is True and findings == ["json-ld provenance-like block"]
    got = _js({"mode": "html_inspect", "text": DOTTED_I_HTML})
    assert got["has_ai"] is True
    assert got["findings"] == findings

    expected_text, expected_actions = container_meta.clean_html(DOTTED_I_HTML)
    cleaned = _js({"mode": "html_clean", "text": DOTTED_I_HTML})
    assert cleaned["text"] == expected_text == f"<p>{DOTTED_I}</p>"
    assert cleaned["actions"] == expected_actions == ["drop json-ld provenance-like script"]


def test_dotted_capital_i_parses_a_data_uri_on_both_sides() -> None:
    upstream = [list(u) for u in container_meta._iter_data_uris(DOTTED_I_URI)]
    ours = _js({"mode": "uri_list", "text": DOTTED_I_URI})["uris"]
    assert ours == upstream
    assert ours[0][2] == "png"
    assert ours[0][4] == base64.b64encode(PNG_AI).decode()
    assert _js({"mode": "uri_inspect", "text": DOTTED_I_URI})["has_ai"] is True


def test_ascii_lowering_agrees_with_upstream_everywhere_else() -> None:
    """The divergence is confined to characters whose lowercase is longer.

    Every other fixture in this file goes through the same scanners and is
    compared against upstream directly, so this only has to say what the rule
    is: a document of plain uppercase ASCII and ordinary accented letters must
    parse identically on both sides.
    """
    text = ('<P>CAF\u00c9 STRASSE \u0391\u0392\u0393</P>'
            '<SCRIPT TYPE="application/ld+json">{"aigc":1}</SCRIPT>')
    _c2, has_ai, findings, _d = container_meta.inspect_html(text)
    got = _js({"mode": "html_inspect", "text": text})
    assert got["has_ai"] == has_ai
    assert got["findings"] == findings
