/*
 * Stylometry: zero-LLM statistical / stylometric AI-text scorer.
 *
 * Faithful JavaScript port of `service/scripts/score_stylometry.py` from
 * guillaumemeyer/watermarks-remover (MIT), upstream commit
 * ac1711f22c62fd3a5a17cab18f2d6dc480c03342, file sha256
 * 57dcbd2cb1ec30a12d44ba47dac29998bf1f0f139703e0921b4642d83b0e774f, plus the
 * `classify_finding_confidence` helper from `service/scripts/common.py` that
 * `StylometryReport.to_dict()` calls. That helper is the only thing mirrored
 * from common.py; scripts/upstream-sources.json tracks just its slice of the
 * file, because the rest of common.py is filesystem and subprocess plumbing
 * that moves for reasons this port has no stake in. The marker table, sentence splitting,
 * sample (n-1) burstiness, Counter-based MATTR sliding window, sub-score
 * tiers, small-sample dampening, finding strings and 4-decimal rounding mirror
 * upstream so that `score(text).to_dict`-shaped output matches the Python
 * service for the same input. tests/test_stylometry_parity.py enforces that.
 *
 * Python `re` and `str` semantics come from js/pyre.js (`\w`, `\b`, `\s`,
 * str.strip/splitlines, IGNORECASE); `round(x, 4)` and `f"{x:.2f}"` are here,
 * because they are round-half-even on the exact binary value where JS toFixed
 * rounds ties away from zero.
 *
 * Works as a plain <script> (exposes window.Stylometry) and as a CommonJS module.
 */
(function (root) {
  "use strict";

  const DEFAULT_THRESHOLD = 0.65;
  const MIN_SAMPLE_WORDS = 30;
  const FULL_WEIGHT_WORDS = 100;

  /* (python_regex_pattern, human_label, weight) - verbatim from upstream. The
   * second half of the table came in with upstream #258, folded in there from
   * blader/humanizer (Wikipedia "Signs of AI writing") and
   * conorbronsdon/avoid-ai-writing; the weights stay moderate on purpose,
   * because this is a gauge and one hit should not dominate the composite. */
  const AI_PHRASE_PATTERNS = [
    ["\\bdelve(?:s|d)?\\s+into\\b", "delve into", 1.2],
    ["\\ba\\s+testament\\s+to\\b", "a testament to", 1.1],
    ["\\brich\\s+tapestry(?:\\s+of)?\\b", "rich tapestry", 1.3],
    ["\\bplays?\\s+a\\s+(?:pivotal|crucial|vital|key)\\s+role\\b", "plays a pivotal/crucial role", 1.0],
    ["\\bin\\s+(?:today'?s|the)\\s+(?:(?:fast-paced|ever-evolving|digital|rapidly\\s+changing)\\s+)*(?:world|landscape|era|environment)\\b", "in today's fast-paced world/landscape", 1.4],
    ["\\bit\\s+is\\s+(?:important|essential|crucial|worth\\s+noting)\\s+to\\s+(?:note|remember|consider|highlight)\\b", "it is important/crucial to note", 0.9],
    ["\\bnot\\s+only\\b[\\w\\s,]+\\bbut\\s+(?:also\\s+)?(?:serves\\s+to|acts\\s+as|highlights)\\b", "not only ... but also serves to", 0.8],
    ["\\bserve(?:s|d)?\\s+as\\s+a\\s+(?:beacon|reminder|catalyst|cornerstone)\\b", "serves as a beacon/catalyst/cornerstone", 1.1],
    ["\\bunderscore(?:s|d)?\\s+the\\s+(?:importance|need|significance)\\b", "underscores the importance/need", 0.9],
    ["\\bfoster(?:s|ing|ed)?\\s+a\\s+(?:sense|culture|deeper\\s+understanding)\\b", "fosters a sense/culture", 0.9],
    ["\\bseamlessly\\s+(?:integrates?|integrated|blends?|combine[sd]?)\\b", "seamlessly integrates/blends", 1.0],
    ["\\bnavigat(?:e|ing|es|ed)\\s+the\\s+(?:complexities|intricacies|nuances)\\b", "navigating the complexities/nuances", 1.0],
    ["\\bmultifaceted\\s+(?:nature|approach|landscape)\\b", "multifaceted nature/approach", 1.0],
    ["\\bharness(?:ing|ed|es)?\\s+the\\s+power\\s+of\\b", "harnessing the power of", 1.0],
    ["\\ba\\s+myriad\\s+of\\b", "a myriad of", 0.8],
    ["\\bparadigm\\s+shift\\b", "paradigm shift", 0.9],
    ["\\bholistic\\s+(?:approach|view|perspective)\\b", "holistic approach/perspective", 0.9],
    ["\\bin\\s+conclusion\\b[,\\s]", "in conclusion", 0.8],
    ["\\bto\\s+summarize\\b[,\\s]", "to summarize", 0.8],
    ["\\bultimately\\b[,\\s]", "ultimately,", 0.6],
    ["\\bfurthermore\\b[,\\s]", "furthermore,", 0.6],
    ["\\bmoreover\\b[,\\s]", "moreover,", 0.6],
    ["\\bas\\s+an\\s+ai\\b", "as an AI", 1.5],
    ["\\bi\\s+hope\\s+this\\s+helps\\b", "I hope this helps", 1.2],
    ["\\bstands?\\s+as\\s+a\\s+testament\\b", "stands as a testament to", 1.1],
    ["\\bmark(?:s|ing)?\\s+an?\\s+(?:indelible|pivotal|significant|new)\\s+(?:moment|chapter|milestone)\\b", "marking a pivotal moment/chapter", 1.0],
    ["\\b(?:reflecting|symbolizing|showcasing|underscoring)\\s+(?:the|a|its)\\b", "shallow -ing analysis (reflecting/symbolizing/showcasing)", 0.9],
    ["\\b(?:nestled|vibrant|breathtaking)\\b", "sales language (nestled/vibrant)", 0.8],
    ["\\b(?:game[- ]changer|game-changing)\\b", "game-changer", 0.9],
    ["\\b(?:unparalleled|unprecedented)\\b", "unparalleled/unprecedented", 0.7],
    ["\\b(?:world-class|state-of-the-art|cutting-edge)\\b", "world-class/state-of-the-art", 0.8],
    ["\\b(?:revolutionary|groundbreaking)\\b", "revolutionary/groundbreaking", 0.6],
    ["\\b(?:leverag(?:e|ing|ed|es)|utiliz(?:e|ing|ed|es))\\b", "leverage/utilize", 0.8],
    ["\\bboasts?\\b", "boasts (copula avoidance)", 0.6],
    ["\\bit['\\u2019]?s\\s+not\\s+just\\b", "it's not just X, it's Y", 0.8],
    ["\\b(?:not\\s+just\\b.{0,60}\\bbut\\s+also\\b)", "not just X but also Y", 0.8],
    ["\\bdive(?:s|d)?\\s+into\\b", "dive into", 0.7],
    ["\\blet['\\u2019]?s\\s+(?:dive\\s+in|get\\s+started)\\b", "let's dive in", 0.7],
    ["\\bin\\s+order\\s+to\\b", "in order to", 0.6],
    ["\\bdue\\s+to\\s+the\\s+fact\\s+that\\b", "due to the fact that", 0.8],
    ["\\bit(?:['\\u2019]s| is)\\s+worth\\s+noting\\s+that\\b", "it is worth noting that", 0.8],
    ["\\b(?:needless\\s+to\\s+say|it\\s+goes\\s+without\\s+saying)\\b", "needless to say", 0.8],
    ["\\bthe\\s+future\\s+looks\\s+bright\\b", "the future looks bright", 0.9],
    ["\\b(?:sure\\s+thing!?|great\\s+question!?|happy\\s+to\\s+help)\\b", "assistant chatter (sure thing/great question)", 0.6],
  ];

  /* Python `re` / str semantics live in js/pyre.js: this port and the
   * container one both need them, and a second copy is a second place for
   * them to drift. */
  const PyRe = (typeof module !== "undefined" && module.exports)
    ? require("./pyre.js")
    : root.PyRe;
  const { compilePy, pyStrip, pySplitlines, translatePyPattern, pyIsUpper, RE_ALL_SPACE } = PyRe;

  const RE_WORDS = compilePy("\\b[\\w'-]+\\b", false);
  // RE_SENTENCE_SPLIT: candidate split points. extractSentences() decides per
  // match whether the gap really ends a sentence (upstream 7bea111).
  const RE_CHUNK_SPLIT = compilePy("(?<=[.!?])\\s+|\\n+", false);

  /** Python `_starts_sentence(ch)`; `ch` is "" at end of text, which `in "\"'(["` accepts. */
  function startsSentence(ch) {
    if (ch === "") return true;
    return pyIsUpper(ch) || (ch >= "0" && ch <= "9") || "\"'([".includes(ch);
  }

  const MARKERS = AI_PHRASE_PATTERNS.map(([pattern, label, weight]) => ({
    pattern, label, weight, regex: compilePy(pattern, true),
  }));

  /**
   * Python-compatible fixed-point formatting: f"{x:.{digits}f}" — correctly
   * rounded from the exact binary value, ties to even (JS toFixed rounds exact
   * ties away from zero). Only non-negative finite inputs occur in this module.
   */
  function pyFixed(x, digits) {
    if (!Number.isFinite(x)) return String(x);
    const rounded = x.toFixed(digits);
    // toFixed(100) is the exact decimal expansion for any |x| < 1e21 whose
    // fraction has <= 100 digits (true for every value this module formats).
    const exact = Math.abs(x).toFixed(100);
    const tail = exact.slice(exact.indexOf(".") + 1 + digits);
    const isTie = tail[0] === "5" && /^0*$/.test(tail.slice(1));
    if (!isTie) return rounded;
    const last = rounded.charCodeAt(rounded.length - 1) - 48;
    if (last % 2 === 0) return rounded;
    // toFixed went up to an odd digit; Python wants the (even) truncation.
    const dot = exact.indexOf(".");
    return (x < 0 ? "-" : "") + exact.slice(0, digits > 0 ? dot + 1 + digits : dot);
  }

  /** Python round(x, ndigits) for floats. */
  function pyRound(x, ndigits) {
    if (!Number.isFinite(x)) return x;
    return Number.parseFloat(pyFixed(x, ndigits));
  }

  // ---- common.classify_finding_confidence (verbatim port) ---------------

  const CONFIRMED = [
    "c2patool reports", "c2pa-related manifest", "png chunk c2", "png chunk cabx",
    "png chunk jumb", "png chunk jumd", "jpeg app11 segment", "digital_source_type",
    "digitalsourcetype", "trainedalgorithmicmedia", "compositewithtrainedalgorithmicmedia",
    "softwareagent", "web-extension vendor property",
  ];
  const INFORMATIONAL = [
    "cms generator", "customxml parts", "xmp packet present", "unsupported",
    "not fully inspected", "format not", "svg <metadata> present", "not a valid",
    "truncated chunk", "bad segment length", "svg decode note",
  ];
  const PROBABLE = [
    "ai:", "marker:", "meta:", "frontmatter", "json-ld", "attr:", "png ", "jpeg app",
    "exif", "xmp", "interesting", "pdf-structured", "layer-a",
    "web-extension property", "web-extension reference",
  ];

  function classifyFindingConfidence(finding) {
    const t = finding.toLowerCase();
    /* Upstream #273: Layer A space homoglyphs are weaker context than invisible
     * carriers, and the text path already says so. Container formats are
     * classified here instead, so without this the very same non-breaking space
     * reads "informational" in a .txt and "probable" in a .md. */
    if (t.startsWith("layer-a") && t.endsWith("(space)")) return "informational";
    if (CONFIRMED.some((s) => t.includes(s))) return "confirmed";
    if (t.startsWith("info:") || INFORMATIONAL.some((s) => t.includes(s))) return "informational";
    if (t.includes("byte-scan")) return "likely_false_positive";
    if (PROBABLE.some((s) => t.includes(s))) return "probable";
    return "informational";
  }

  // ---- upstream functions ----------------------------------------------

  function extractSentences(text) {
    const cleanLines = [];
    let inCodeBlock = false;
    for (const line of pySplitlines(text)) {
      const trimmed = pyStrip(line);
      if (trimmed.startsWith("```")) {
        inCodeBlock = !inCodeBlock;
        continue;
      }
      if (inCodeBlock || !trimmed) continue;
      cleanLines.push(trimmed);
    }
    const rawText = cleanLines.join("\n");
    if (RE_ALL_SPACE.test(rawText)) return [];
    const chunks = [];
    let last = 0;
    RE_CHUNK_SPLIT.lastIndex = 0;
    let m;
    while ((m = RE_CHUNK_SPLIT.exec(rawText)) !== null) {
      const start = m.index;
      const end = start + m[0].length;
      let split = m[0].indexOf("\n") !== -1;
      if (!split) {
        // One full code point after the gap (Python slices code points).
        let nxt = "";
        if (end < rawText.length) {
          const cp = rawText.codePointAt(end);
          nxt = String.fromCodePoint(cp);
        }
        if (startsSentence(nxt)) {
          // Previous four code points, lowercased.
          let b = start;
          for (let n = 0; n < 4 && b > 0; n++) {
            b--;
            if (b > 0 && (rawText.charCodeAt(b) & 0xfc00) === 0xdc00 &&
                (rawText.charCodeAt(b - 1) & 0xfc00) === 0xd800) b--;
          }
          const prev = rawText.slice(b, start).toLowerCase();
          split = !(prev.endsWith("e.g.") || prev.endsWith("i.e."));
        }
      }
      if (split) {
        chunks.push(rawText.slice(last, start));
        last = end;
      }
    }
    chunks.push(rawText.slice(last));
    const sentences = [];
    for (const c of chunks) {
      const s = pyStrip(c);
      if (s) sentences.push(s);
    }
    return sentences;
  }

  function extractWords(text) {
    const out = [];
    RE_WORDS.lastIndex = 0;
    for (const m of text.matchAll(RE_WORDS)) out.push(m[0].toLowerCase());
    return out;
  }

  /** Returns [mean_len, std_dev, cv|null]. */
  function computeBurstiness(sentences) {
    if (!sentences.length) return [0.0, 0.0, null];
    const lengths = [];
    for (const s of sentences) {
      let L = 0;
      RE_WORDS.lastIndex = 0;
      while (RE_WORDS.exec(s) !== null) L++;
      if (L > 0) lengths.push(L);
    }
    if (lengths.length < 2) {
      const meanLen = lengths.length ? lengths[0] : 0.0;
      return [meanLen, 0.0, null];
    }
    let sum = 0;
    for (const x of lengths) sum += x;
    const meanLen = sum / lengths.length;
    let sq = 0;
    for (const x of lengths) sq += (x - meanLen) * (x - meanLen);
    const variance = sq / (lengths.length - 1);
    const stdDev = Math.sqrt(variance);
    const cv = meanLen > 0 ? stdDev / meanLen : 0.0;
    return [meanLen, stdDev, cv];
  }

  function computeMattr(words, windowSize) {
    if (windowSize === undefined) windowSize = 50;
    const n = words.length;
    if (n === 0) return 0.0;
    if (n <= windowSize) return new Set(words).size / n;

    let totalTtr = 0.0;
    const numWindows = n - windowSize + 1;
    const current = new Map();
    for (let i = 0; i < windowSize; i++) current.set(words[i], (current.get(words[i]) || 0) + 1);
    totalTtr += current.size / windowSize;

    for (let i = 1; i < numWindows; i++) {
      const leaving = words[i - 1];
      const entering = words[i + windowSize - 1];
      const left = current.get(leaving) - 1;
      if (left === 0) current.delete(leaving);
      else current.set(leaving, left);
      current.set(entering, (current.get(entering) || 0) + 1);
      totalTtr += current.size / windowSize;
    }
    return totalTtr / numWindows;
  }

  /* Python's match offsets count code points; a JS string index counts UTF-16
   * code units, so one astral character anywhere before a match (an emoji, a
   * CJK extension ideograph) would shift every span after it. Build a lookup
   * only when the text actually holds a surrogate pair. */
  function codePointIndexer(text) {
    let astral = false;
    for (let i = 0; i < text.length; i++) {
      const c = text.charCodeAt(i);
      if (c >= 0xd800 && c <= 0xdbff) { astral = true; break; }
    }
    if (!astral) return (i) => i;
    const prefix = new Int32Array(text.length + 1);
    let cp = 0;
    for (let i = 0; i < text.length; i++) {
      prefix[i] = cp;
      const c = text.charCodeAt(i);
      if (c >= 0xd800 && c <= 0xdbff && i + 1 < text.length) {
        const d = text.charCodeAt(i + 1);
        if (d >= 0xdc00 && d <= 0xdfff) { i++; prefix[i] = cp; }
      }
      cp++;
    }
    prefix[text.length] = cp;
    return (i) => prefix[i];
  }

  function scanAiPhrases(text) {
    const matches = [];
    const toCp = codePointIndexer(text);
    for (const mk of MARKERS) {
      const found = [];
      const offsets = [];
      mk.regex.lastIndex = 0;
      for (const m of text.matchAll(mk.regex)) {
        found.push(m[0]);
        offsets.push([toCp(m.index), toCp(m.index + m[0].length)]);
      }
      if (found.length) {
        matches.push({
          phrase: mk.label, count: found.length, weight: mk.weight,
          samples: found.slice(0, 3), spans: offsets.slice(0, 10),
        });
      }
    }
    return matches;
  }

  /* Map a composite score to an edit-decision tier. `high` means the text sits
   * at or above the suspicious threshold; `medium`/`low` mean the measurable
   * signals are weaker. `uncalibrated` is returned for samples too short to
   * score at all. */
  function classifyDensity(scoreValue) {
    if (scoreValue === null) return "uncalibrated";
    if (scoreValue >= DEFAULT_THRESHOLD) return "high";
    if (scoreValue >= 0.40) return "medium";
    return "low";
  }

  function toDict(r) {
    return {
      path: r.path,
      word_count: r.word_count,
      sentence_count: r.sentence_count,
      burstiness_cv: r.burstiness_cv !== null ? pyRound(r.burstiness_cv, 4) : null,
      lexical_diversity: pyRound(r.lexical_diversity, 4),
      ai_ngram_density: pyRound(r.ai_ngram_density, 4),
      matched_markers: r.matched_markers,
      score: r.score !== null ? pyRound(r.score, 4) : null,
      confidence_level: r.confidence_level,
      density_tier: r.density_tier,
      status: r.status,
      findings: r.findings,
      findings_confidence: r.findings.map(classifyFindingConfidence),
      notes: r.notes,
    };
  }

  /** score_text_stylometry(text, path).to_dict() */
  function score(text, options) {
    const path = options && options.path !== undefined ? options.path : "<text>";
    text = String(text == null ? "" : text);

    const words = extractWords(text);
    const wordCount = words.length;
    const sentences = extractSentences(text);
    const sentenceCount = sentences.length;
    const findings = [];
    const notes = [];

    // 1. Length guard
    if (wordCount < MIN_SAMPLE_WORDS) {
      const markerMatches = scanAiPhrases(text);
      for (const m of markerMatches) findings.push(`AI phrase marker '${m.phrase}' found (${m.count}x)`);
      notes.push(
        `Sample contains ${wordCount} words; statistical stylometry is uncalibrated below ${MIN_SAMPLE_WORDS} words, so no score is reported`
      );
      /* Upstream #258 stopped reporting 0.0/CLEAN here. Saying a sample is
       * clean is a claim; below the calibration floor there is nothing to base
       * it on, so score and confidence are absent and only the tier is set. */
      return toDict({
        path, word_count: wordCount, sentence_count: sentenceCount, burstiness_cv: null,
        lexical_diversity: computeMattr(words), ai_ngram_density: 0.0,
        matched_markers: markerMatches, score: null, confidence_level: null,
        density_tier: "uncalibrated", status: "insufficient_length", findings, notes,
      });
    }

    // 2. Metrics
    const cv = computeBurstiness(sentences)[2];
    const mattr = computeMattr(words);
    const markerMatches = scanAiPhrases(text);
    let totalMarkerWeight = 0;
    for (const m of markerMatches) totalMarkerWeight += m.count * m.weight;
    const ngramDensity = wordCount > 0 ? totalMarkerWeight / (wordCount / 100.0) : 0.0;

    // 3. Sub-scores
    let burstinessScore;
    if (cv === null) burstinessScore = null;
    else if (cv < 0.25) burstinessScore = 0.95;
    else if (cv < 0.35) burstinessScore = 0.80;
    else if (cv < 0.45) burstinessScore = 0.50;
    else if (cv < 0.55) burstinessScore = 0.25;
    else burstinessScore = 0.05;

    let ngramScore;
    if (ngramDensity >= 2.0) ngramScore = 1.0;
    else if (ngramDensity >= 1.0) ngramScore = 0.75;
    else if (ngramDensity >= 0.5) ngramScore = 0.45;
    else if (ngramDensity > 0) ngramScore = 0.20;
    else ngramScore = 0.0;

    const diversityScore = mattr >= 0.68 && mattr <= 0.76 ? 0.4 : 0.1;

    // 4. Composite & dampening
    let rawComposite;
    if (burstinessScore === null) {
      notes.push(
        "Sentence burstiness unavailable (fewer than 2 parsed sentences — e.g. body wrapped in a code fence); composite renormalized over AI-phrase density and lexical diversity"
      );
      rawComposite = ((ngramScore * 0.45) + (diversityScore * 0.10)) / 0.55;
    } else {
      rawComposite = (burstinessScore * 0.45) + (ngramScore * 0.45) + (diversityScore * 0.10);
    }

    let dampener;
    if (wordCount < FULL_WEIGHT_WORDS) {
      dampener = 0.4 + 0.6 * ((wordCount - MIN_SAMPLE_WORDS) / (FULL_WEIGHT_WORDS - MIN_SAMPLE_WORDS));
      notes.push(
        `Sample word count (${wordCount}) is in calibration range (${MIN_SAMPLE_WORDS}-${FULL_WEIGHT_WORDS}); score dampened by factor ${pyFixed(dampener, 2)}`
      );
    } else {
      dampener = 1.0;
    }

    const finalScore = Math.min(1.0, Math.max(0.0, rawComposite * dampener));

    // 5. Findings & confidence tier
    for (const m of markerMatches) findings.push(`AI cadence phrase '${m.phrase}' (${m.count}x)`);
    if (cv !== null && cv < 0.35 && sentenceCount >= 3) {
      findings.push(`Unnaturally uniform sentence cadence (CV=${pyFixed(cv, 2)} < 0.35)`);
    }
    if (ngramDensity >= 1.0) {
      findings.push(`Elevated AI formulaic transition density (${pyFixed(ngramDensity, 2)}/100w)`);
    }

    let confidence;
    if (finalScore >= 0.75) confidence = "HIGH";
    else if (finalScore >= 0.50) confidence = "MEDIUM";
    else if (finalScore >= 0.25) confidence = "LOW";
    else confidence = "CLEAN";

    return toDict({
      path, word_count: wordCount, sentence_count: sentenceCount, burstiness_cv: cv,
      lexical_diversity: mattr, ai_ngram_density: ngramDensity, matched_markers: markerMatches,
      score: finalScore, confidence_level: confidence,
      density_tier: classifyDensity(finalScore), status: "ok", findings, notes,
    });
  }

  const api = {
    score,
    extractSentences,
    extractWords,
    computeBurstiness,
    computeMattr,
    scanAiPhrases,
    classifyDensity,
    classifyFindingConfidence,
    translatePyPattern,
    pyFixed,
    pyRound,
    DEFAULT_THRESHOLD,
    MIN_SAMPLE_WORDS,
    FULL_WEIGHT_WORDS,
    AI_PHRASE_PATTERNS,
  };
  root.Stylometry = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
