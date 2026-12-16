"""js/pyre.js against CPython's `re`, directly rather than through a port.

js/stylometry.js and js/container_meta.js both build their patterns with
compilePy, so every one of their parity tests depends on this translation being
right. None of them would notice a rule that no shipping pattern happens to
use: the literal `i` was widened to also match `ı` and `İ` whether or not the
pattern asked for IGNORECASE, and the only reason that was not a live defect is
that no case-sensitive pattern in this repository contains an `i`.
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

pytestmark = pytest.mark.skipif(NODE is None, reason="needs node")

# (pattern, ignore_case, subject)
CASES = [
    # The i/ı/İ equivalence, which holds under IGNORECASE and only there.
    ("i", False, "i"), ("i", False, "I"), ("i", False, "İ"), ("i", False, "ı"),
    ("i", True, "i"), ("i", True, "I"), ("i", True, "İ"), ("i", True, "ı"),
    ("I", False, "i"), ("I", False, "I"), ("I", False, "İ"), ("I", False, "ı"),
    ("I", True, "i"), ("I", True, "I"), ("I", True, "İ"), ("I", True, "ı"),
    ("[il]", False, "ı"), ("[il]", True, "ı"), ("[il]", False, "l"),
    ("digital", False, "a DIGITAL thing"), ("digital", True, "a DIGITAL thing"),
    ("digital", True, "a DİGİTAL thing"),
    # Python's \b is Unicode-aware; JS's own \b is not.
    ("\\baigc\\b", True, "aigc"), ("\\baigc\\b", True, "xaigc"), ("\\baigc\\b", True, "中aigc"),
    ("\\baigc\\b", True, "aigcx"), ("\\baigc\\b", True, " aigc "),
    ("\\bc2pa\\b", True, "a c2pa manifest"), ("\\bc2pa\\b", True, "xc2pa"),
    # Python's \s and \w sets.
    ("a\\s+b", False, "a b"), ("a\\s+b", False, "a b"), ("a\\s+b", False, "a﻿b"),
    ("a\\s+b", False, "a\x1cb"), ("a\\s+b", False, "a \t b"),
    ("\\w+", False, "中文"), ("\\w+", False, "__x"), ("\\w+", False, "!!"),
    ("[\\w-]+", False, "a-b_c"),
    # Python's `.` without DOTALL refuses only "\n"; JS's also refuses "\r",
    # U+2028 and U+2029. Upstream #366 and #373 are the first patterns here to
    # lean on it: `dall.?e`, `content.?credential`, and a tempered dot that
    # reads an attribute value up to its closing quote.
    ("a.b", False, "a\rb"), ("a.b", False, "a\u2028b"), ("a.b", False, "a\u2029b"),
    ("a.b", False, "a\nb"), ("a.b", False, "a\x85b"), ("a[.]b", False, "axb"), ("a\\.b", False, "axb"),
    ("content.?credential", True, "Content\rCredential"),
    ("(\"|')((?:(?!\\1).)*)\\1", False, '"Bob\'s\rline"'),
    ("(\"|')((?:(?!\\1).)*)\\1", False, '"Bob\'s\nline"'),
    # Python's `\d` in a str pattern is any Unicode decimal digit.
    ("\\bgpt-?\\d", True, "gpt-\u0664"), ("\\bgpt-?\\d", True, "GPT\uff15"),
    ("\\bgpt-?\\d", True, "gpt-\u00b2"), ("[\\d]+", False, "\u0967\u0968"),
    # The marker alternation this port actually ships.
    ("\\b(?:generated|created|made|written|produced|authored)\\s+(?:with|by|using)\\b", True,
     "Generated with Claude Code"),
    ("\\b(?:generated|created|made|written|produced|authored)\\s+(?:with|by|using)\\b", True,
     "regenerated with care"),
    ("\\b(?:generated|created|made|written|produced|authored)\\s+(?:with|by|using)\\b", True,
     "written  by hand"),
]


# \b next to a literal ASCII word char is emitted as a single lookaround; every
# neighbour that is not guaranteed to be such a char must keep the full form.
_BOUNDARY_PATTERNS = [
    "\\bdelve", "delve\\b", "\\bdelve(?:s|d)?\\b", "\\ba?", "a?\\b", "\\ba*b", "a*\\b", "\\ba{0,2}b",
    "\\ba+", "a+\\b", "\\b(?:x|y)", "(?:x|y)\\b", "\\bx|y\\b", "x\\b|\\by",
    "\\b\\d", "\\d\\b", "\\b[xy]", "[xy]\\b", "\\b_", "_\\b", "\\b9", "9\\b", "\\bi", "i\\b",
    "\\bk", "s\\b", "x{2}\\b", "\\bx{2}", "\\bx{0}y", "\\b-", "-\\b", "\\b\\b", "x\\b\\bx",
]
_BOUNDARY_SUBJECTS = [
    "", "x", "xx", "y", "a", "ab", " a ", "-a", "a-", "\u00e9a", "a\u00e9", "\u0131a", "a\u0131", "\u0130a", "a\u0130",
    "1a", "a1", "_a", "a_", "\u4e2da", "a\u4e2d", "delve", "delves", "delved ", " delve ", "xdelve", "delvex",
    "\u00e9delve", "delve\u00e9", "9", "19", "_", "__", "-", " - ", "a-b", "I", "i", "K", "\u212a", "S", "\u017f",
    "\u0664a", "a\u0664", "xy", "x y", "xxy", "xxx", "\u00b2x", "x\u00b2",
]
_BOUNDARY_CASES = [(p, ic, s) for p in _BOUNDARY_PATTERNS for ic in (False, True) for s in _BOUNDARY_SUBJECTS]


@pytest.mark.parametrize("pattern", _BOUNDARY_PATTERNS)
def test_boundary_shortcuts_match_cpython(pattern: str) -> None:
    cases = [c for c in _BOUNDARY_CASES if c[0] == pattern]
    expected = []
    for p, ic, subj in cases:
        m = re.compile(p, re.IGNORECASE if ic else 0).search(subj)
        expected.append(m.start() if m else None)
    assert _js(cases) == expected


def _js(cases: list[tuple[str, bool, str]]) -> list[int | None]:
    proc = subprocess.run([NODE, str(ROOT / "tests" / "pyre_cli.js")],
                          input=json.dumps({"cases": cases}), capture_output=True, text=True, check=True)
    return json.loads(proc.stdout)["found"]


@pytest.mark.parametrize("pattern,ignore_case,subject", CASES)
def test_compile_py_matches_cpython(pattern: str, ignore_case: bool, subject: str) -> None:
    m = re.compile(pattern, re.IGNORECASE if ignore_case else 0).search(subject)
    expected = m.start() if m else None
    assert _js([(pattern, ignore_case, subject)])[0] == expected


def test_py_is_upper_matches_cpython() -> None:
    """pyIsUpper == chr(cp).isupper() for every code point.

    Node's ICU and this CPython may ship different Unicode versions; code points
    unassigned (Cn) in either one are excluded, and the raw mismatch count is
    printed (run with -s) so a real divergence is not hidden by the exclusion.
    """
    import unicodedata
    script = (
        "const {pyIsUpper}=require(%s);const out=[];"
        "for(let cp=0;cp<=0x10FFFF;cp++){if(cp>=0xD800&&cp<=0xDFFF)continue;"
        "const ch=String.fromCodePoint(cp);"
        "out.push((pyIsUpper(ch)?1:0)|(/\\p{Cn}/u.test(ch)?2:0));}"
        "process.stdout.write(Buffer.from(out).toString('latin1'));"
    ) % json.dumps(str(ROOT / "js" / "pyre.js"))
    proc = subprocess.run([NODE, "-e", script], capture_output=True, check=True)
    flags = proc.stdout
    mismatches, excluded, i = 0, 0, 0
    bad = []
    for cp in range(0x110000):
        if 0xD800 <= cp <= 0xDFFF:
            continue
        f = flags[i]
        i += 1
        ch = chr(cp)
        if bool(f & 1) != ch.isupper():
            mismatches += 1
            if (f & 2) or unicodedata.category(ch) == "Cn":
                excluded += 1
            else:
                bad.append(hex(cp))
    print(f"pyIsUpper mismatches before exclusion: {mismatches}, excluded as unassigned: {excluded}")
    assert not bad, bad[:20]


# Character classes and literals under IGNORECASE. CPython treats i, I, İ and ı
# as one class (simple lowercase plus its own i/ı equivalence); JS /iu folds
# only i/I, so compilePy appends the family to any class that reaches it, ranges
# included. Each pattern is compared one character at a time over every code
# point that has any case behaviour at all, plus Latin-1 and the ASCII punctuation
# a misplaced "-" could turn into a range.
_IGNORECASE_PATTERNS = [
    "[a-z]", "[A-Z]", "[a-zA-Z]", "[h-j]", "[a-h]", "[j-z]", "[x-z]", "[e-g]",
    "[^a-z]", "[^A-Z]", "[\\x41-\\x5a]", "[\\x69]", "[\\u0130-\\u0131]",
    "[ıİ]", "[İ]", "[ı]", "[I]", "[i]", "i", "I", "ı", "İ", "\\x49", "\\u0131",
    "[s]", "[k]", "[μ]", "[σ]", "[ß]", "[ǅ]", "[ω]",
    "[a-zA-Z0-9_]", "[A-Za-z0-9_.-]", "[a-z\\d]",
    "[-a]", "[a-]", "[^-i]", "[-i]", "[i-]", "[.-]", "[\\]i]", "[]i]", "[^]i]", "[\\-i]",
]


def _case_candidates() -> list[int]:
    cps = set(range(0x250))
    for cp in range(0x110000):
        if 0xD800 <= cp <= 0xDFFF:
            continue
        ch = chr(cp)
        if ch.lower() != ch or ch.upper() != ch or ch.casefold() != ch:
            cps.add(cp)
    return sorted(cps)


def test_ignorecase_classes_match_cpython() -> None:
    import unicodedata
    cands = _case_candidates()
    # Input over stdin, one result per pattern; a pattern the translation turns
    # into an invalid JS regex comes back as null rather than aborting the run.
    script = (
        "const P=require(%s);let raw='';process.stdin.on('data',(c)=>raw+=c);"
        "process.stdin.on('end',()=>{const {cands,pats}=JSON.parse(raw);const out={};"
        "for(const p of pats){let re;try{re=new RegExp('^(?:'+P.translatePyPattern(p,true)+')$','iu');}"
        "catch(e){out[p]=null;continue;}"
        "out[p]=cands.filter((cp)=>re.test(String.fromCodePoint(cp)));}"
        "process.stdout.write(JSON.stringify(out));});"
    ) % json.dumps(str(ROOT / "js" / "pyre.js"))
    js = json.loads(subprocess.run([NODE, "-e", script], input=json.dumps({"cands": cands, "pats": _IGNORECASE_PATTERNS}),
                                   capture_output=True, text=True, check=True).stdout)
    bad = {}
    for p in _IGNORECASE_PATTERNS:
        r = re.compile(p, re.IGNORECASE)
        py = {cp for cp in cands if r.fullmatch(chr(cp))}
        if js[p] is None:
            bad[p] = "invalid JS regex"
            continue
        diff = sorted(cp for cp in py ^ set(js[p]) if unicodedata.category(chr(cp)) != "Cn")
        if diff:
            bad[p] = [hex(cp) for cp in diff[:12]]
    assert not bad, bad


def test_ignorecase_word_class_u0345_known_divergence() -> None:
    """U+0345 COMBINING GREEK YPOGEGRAMMENI: the one code point left over.

    It is Mn, so CPython's \\w never matches it, IGNORECASE or not. JS /iu
    compares case-folded characters, and U+0345 folds to U+03B9 (a letter), so
    [\\p{L}\\p{N}_] under /iu matches it and no class or lookaround can tell it
    from ι in that mode. Only regexp modifiers ((?-i:...)) could, and the
    engines this page targets do not all have them yet. This pins the
    divergence so that a fix (or an engine change) is noticed.
    """
    script = ("const P=require(%s);process.stdout.write(JSON.stringify("
              "[new RegExp('^'+P.translatePyPattern('\\\\w',true)+'$','iu').test('\\u0345'),"
              "new RegExp('^'+P.translatePyPattern('\\\\w',true)+'$','iu').test('\\u03b9')]))"
              ) % json.dumps(str(ROOT / "js" / "pyre.js"))
    got = json.loads(subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True).stdout)
    assert re.fullmatch(r"\w", "ͅ", re.I) is None
    assert re.fullmatch(r"\w", "ι", re.I) is not None
    assert got == [True, True]
