/*
 * Python `re` and `str` semantics, for ports that have to match CPython
 * exactly rather than approximately.
 *
 * JS regexes differ from Python's in ways that change what a ported cleaner
 * keeps and removes:
 *  - `\w` (Unicode alnum + `_`) -> `[\p{L}\p{N}_]` (identical for Unicode 15.0;
 *    characters assigned later may differ by engine Unicode version),
 *  - `\b` (Unicode word boundary; JS `\b` is ASCII-only even with `u`) ->
 *    explicit lookarounds on the same class,
 *  - `\s` / `str.strip()` / `str.splitlines()` -> Python's exact whitespace and
 *    line-break sets (`\x1c-\x1f`, `\x85` included; U+FEFF excluded),
 *  - `re.IGNORECASE` -> `iu`, plus Python's extra `i` ~ `ı`/`İ` equivalence,
 *  - `.` (without DOTALL: anything but `\n`; JS's `.` also refuses `\r`,
 *    U+2028 and U+2029) -> `[^\n]`,
 *  - `\d` (Unicode decimal digits for a str pattern; JS's is ASCII) -> `\p{Nd}`.
 *
 * This lived inside js/stylometry.js until a second port needed the same
 * rules. It is the same code, moved: the stylometry parity suite is what says
 * so, since every one of its marker patterns goes through compilePy().
 *
 * Works as a plain <script> (exposes window.PyRe) and as a CommonJS module.
 */
(function (root) {
  "use strict";

  // Python (Unicode) `\w`: str.isalnum() or "_"  ==  \p{L} | \p{N} | _
  const W_CLASS = "\\p{L}\\p{N}_";
  // Python (Unicode) `\s` == str.isspace() set.
  const S_CLASS = "\\t\\n\\v\\f\\r\\x1c-\\x1f \\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000";
  // Python `\b`: exactly one side of the position is a `\w` character.
  const B_BOUNDARY =
    "(?:(?<=[" + W_CLASS + "])(?![" + W_CLASS + "])|(?<![" + W_CLASS + "])(?=[" + W_CLASS + "]))";

  const RE_ASCII_WORD = /^[A-Za-z0-9_]$/;
  // `\b` next to a literal ASCII word character needs one lookaround, not four.
  const NOT_AFTER_W = "(?<![" + W_CLASS + "])";
  const NOT_BEFORE_W = "(?![" + W_CLASS + "])";

  const RE_STRIP = new RegExp("^[" + S_CLASS + "]+|[" + S_CLASS + "]+$", "gu");
  const RE_SPLITLINES = /\r\n|[\n\v\f\r\x1c\x1d\x1e\x85\u2028\u2029]/u;
  const RE_ALL_SPACE = new RegExp("^[" + S_CLASS + "]*$", "u");

  /** Python str.strip() with no arguments. */
  function pyStrip(s) {
    return s.replace(RE_STRIP, "");
  }

  /** Python str.splitlines() (no keepends). */
  function pySplitlines(s) {
    if (s === "") return [];
    const parts = s.split(RE_SPLITLINES);
    // str.splitlines drops the empty tail produced by a trailing line break.
    if (parts.length && parts[parts.length - 1] === "") parts.pop();
    return parts;
  }

  /* Under IGNORECASE CPython treats i, I, U+0130 (İ) and U+0131 (ı) as one
   * class: it lowercases both sides with the simple mapping (İ -> i) and adds
   * the i/ı pair from its own equivalence table. JS /iu uses Unicode simple
   * case folding, where İ and ı fold to nothing, so it only pairs i with I.
   * Every other CPython equivalence (ſ/s, K/k, µ/μ, ς/σ, the iota forms...)
   * is a simple folding too, so this is the only set JS has to be told about.
   * tests/test_pyre_semantics.py checks single-character classes and literals
   * against CPython over every code point. */
  const I_FAMILY = "iI\u0130\u0131";
  const isIFamily = (cp) => cp === 0x49 || cp === 0x69 || cp === 0x130 || cp === 0x131;
  const coversIFamily = (lo, hi) => [0x49, 0x69, 0x130, 0x131].some((cp) => cp >= lo && cp <= hi);
  const SIMPLE_ESCAPES = { n: 0x0a, t: 0x09, r: 0x0d, f: 0x0c, v: 0x0b, a: 0x07, "0": 0x00 };

  /**
   * The code point an escape stands for, and how many source characters after
   * the backslash it spans; value null for class escapes (\w, \s, \d...),
   * which are never range endpoints.
   */
  function escapeValue(src, k) {
    const n = src[k];
    if (n === "x" && /^[0-9a-fA-F]{2}$/.test(src.slice(k + 1, k + 3))) return [parseInt(src.slice(k + 1, k + 3), 16), 3];
    if (n === "u" && /^[0-9a-fA-F]{4}$/.test(src.slice(k + 1, k + 5))) return [parseInt(src.slice(k + 1, k + 5), 16), 5];
    if (n in SIMPLE_ESCAPES) return [SIMPLE_ESCAPES[n], 1];
    if (/[A-Za-z0-9]/.test(n)) return [null, 1];
    return [n.codePointAt(0), n.length];
  }

  /**
   * Translate an upstream Python-`re` pattern (the subset used by this module)
   * into an equivalent JS source string: `\b`, `\s`, `\w` get Python semantics,
   * and under IGNORECASE the i/I/İ/ı family matches as CPython does, in
   * literals and in character classes, ranges included.
   */
  function translatePyPattern(src, ignoreCase) {
    let out = "";
    let inClass = false;
    // Character-class state: whether the class reaches the i family, the last
    // single atom (a possible range start), a pending range start after "-",
    // and whether the next item is the first one (where "]" is a literal).
    let classCovers = false;
    let lastAtom = null;
    let rangeFrom = null;
    let classFirst = false;
    const classAtom = (cp) => {
      if (rangeFrom !== null) {
        if (coversIFamily(rangeFrom, cp)) classCovers = true;
        rangeFrom = null;
        lastAtom = null;
      } else {
        if (isIFamily(cp)) classCovers = true;
        lastAtom = cp;
      }
    };
    // True when the token just emitted is a bare literal that is guaranteed to
    // consume one word character (so a following `\b` only has to look at the
    // character after it).
    let prevWord = false;
    for (let k = 0; k < src.length; k++) {
      const c = src[k];
      if (inClass) {
        const first = classFirst;
        classFirst = false;
        if (c === "\\") {
          const [cp, span] = escapeValue(src, k + 1);
          const n = src[k + 1];
          if (n === "s") out += S_CLASS;
          else if (n === "w") out += W_CLASS;
          else if (n === "d") out += "\\p{Nd}";
          else out += "\\" + src.slice(k + 1, k + 1 + span);
          k += span;
          if (cp === null) { lastAtom = null; rangeFrom = null; } else classAtom(cp);
          continue;
        }
        if (c === "]" && !first) {
          if (ignoreCase && classCovers) out += I_FAMILY;
          out += "]";
          inClass = false;
          prevWord = false;
          continue;
        }
        if (c === "-" && lastAtom !== null && rangeFrom === null && src[k + 1] !== "]" && k + 1 < src.length) {
          rangeFrom = lastAtom;
          out += "-";
          continue;
        }
        const cp = src.codePointAt(k);
        const ch = String.fromCodePoint(cp);
        k += ch.length - 1;
        // A "]" first in the class is a literal in Python; JS needs it escaped.
        // So does a literal "-": the i family may be appended after it, and a
        // bare "-" there would turn into a range.
        out += ch === "]" || ch === "[" || ch === "-" ? "\\" + ch : ch;
        classAtom(cp);
        continue;
      }
      if (c === "\\") {
        const n = src[k + 1];
        k++;
        if (n === "b") {
          const nx = src[k + 1];
          const nq = src[k + 2];
          if (prevWord) {
            out += NOT_BEFORE_W;
          } else if (nx !== undefined && RE_ASCII_WORD.test(nx) &&
              nq !== "?" && nq !== "*" && !(nq === "{" && (src[k + 3] === "0" || src[k + 3] === ","))) {
            out += NOT_AFTER_W;
          } else {
            out += B_BOUNDARY;
          }
          prevWord = false;
          continue;
        }
        if (n === "s") { out += "[" + S_CLASS + "]"; prevWord = false; continue; }
        if (n === "w") { out += "[" + W_CLASS + "]"; prevWord = false; continue; }
        if (n === "d") { out += "\\p{Nd}"; prevWord = false; continue; }
        const [cp, span] = escapeValue(src, k);
        if (ignoreCase && cp !== null && isIFamily(cp)) {
          out += "[" + I_FAMILY + "]";
          prevWord = true;
        } else {
          out += "\\" + src.slice(k, k + span);
          prevWord = false;
        }
        k += span - 1;
        continue;
      }
      if (c === "[") {
        inClass = true; classFirst = true; classCovers = false; lastAtom = null; rangeFrom = null; prevWord = false;
        out += c;
        if (src[k + 1] === "^") { out += "^"; k++; }
        continue;
      }
      if (c === "." ) { out += "[^\\n]"; prevWord = false; continue; }
      const cp = src.codePointAt(k);
      // Only under IGNORECASE. A case-sensitive Python pattern matches "i" and
      // nothing else, so widening it there would quietly match Turkish text
      // that CPython does not.
      if (ignoreCase && isIFamily(cp)) { out += "[" + I_FAMILY + "]"; prevWord = true; continue; }
      const ch = String.fromCodePoint(cp);
      k += ch.length - 1;
      out += ch;
      prevWord = RE_ASCII_WORD.test(ch);
    }
    return out;
  }

  /** re.compile(pattern, re.IGNORECASE) equivalent (global, unicode). */
  function compilePy(src, ignoreCase) {
    return new RegExp(translatePyPattern(src, ignoreCase), ignoreCase ? "giu" : "gu");
  }

  const RE_ALNUM_CHAR = /^[\p{L}\p{N}]$/u;
  const RE_SPACE_CHAR = new RegExp("^[" + S_CLASS + "]$", "u");

  /** Python str.isalnum() for a single character (letters and numerics, no "_"). */
  function pyIsAlnum(ch) {
    return RE_ALNUM_CHAR.test(ch);
  }

  /** Python str.isspace() for a single character. */
  function pyIsSpace(ch) {
    return RE_SPACE_CHAR.test(ch);
  }

  const RE_UPPER_CHAR = /^\p{Uppercase}$/u;

  /** Python str.isupper() for a single code point (cased and Unicode Uppercase). */
  function pyIsUpper(ch) {
    return RE_UPPER_CHAR.test(ch);
  }

  const api = { pyIsUpper, W_CLASS, S_CLASS, B_BOUNDARY, translatePyPattern, compilePy, pyStrip, pySplitlines,
    pyIsAlnum, pyIsSpace, RE_ALL_SPACE };
  root.PyRe = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
