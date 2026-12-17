"""Deterministic grounding check for the weekly briefing.

Finds claims in generated text that do not appear in the week's source DATA:

  * figures — percentages, currency amounts, scaled numbers ("17.2 billion"),
    comma-grouped numbers and decimals, compared by VALUE (so "US$1.9 billion"
    matches "USD 1,900 million" in a digest);
  * spelled-out amounts — "a trillion reais", "four hundred ninety-two million
    dollars", "half a billion" — converted to a value and compared the same way;
  * time comparisons — "four-year low", "highest since October 2008",
    "weakest in two decades" — which must appear in the DATA in the same terms.

It never calls an API. weekly_briefing.py uses the result to regenerate the
greeting and to send flagged body sentences back for correction.
"""

import re

SCALES = {
    "thousand": 1e3, "k": 1e3,
    "million": 1e6, "mn": 1e6, "m": 1e6,
    "billion": 1e9, "bn": 1e9, "b": 1e9,
    "trillion": 1e12, "tn": 1e12,
}

UNITS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
    "seventeen": 17, "eighteen": 18, "nineteen": 19,
}
TENS = {
    "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
    "seventy": 70, "eighty": 80, "ninety": 90,
}
BIG = {"thousand": 1e3, "million": 1e6, "billion": 1e9, "trillion": 1e12}
NUMBER_WORDS = set(UNITS) | set(TENS) | set(BIG) | {"hundred", "a", "an", "half", "and"}

# Small counts and calendar numbers are not checked: "8 countries", "two-thirds",
# "Q3", "2027". Anything with a unit, a decimal, or a thousands group is.
NUM_RE = re.compile(
    r"(?<![\w.])(\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?)"
    r"(\s?%|\s?(?:trillion|billion|million|thousand|bn|mn|tn)\b|\s?basis points|\s?bps\b)?",
    re.IGNORECASE,
)
LINK_TARGET_RE = re.compile(r"\]\([^)]*\)")
URL_RE = re.compile(r"https?://\S+")

SPELLED_RE = re.compile(
    r"\b((?:(?:a|an|half|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|"
    r"fifty|sixty|seventy|eighty|ninety|hundred|and)[\s-]+)+(?:thousand|million|billion|trillion))\b",
    re.IGNORECASE,
)

NUM_WORD = (
    r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty)"
)
EXTREME = (
    r"(?:low|high|lows|highs|peak|trough|record|best|worst|weakest|strongest|lowest|highest|"
    r"biggest|largest|smallest|sharpest|steepest|fastest|slowest)"
)
SUPERLATIVE = (
    r"(?:highest|lowest|weakest|strongest|biggest|largest|smallest|worst|best|sharpest|"
    r"steepest|fastest|slowest|deepest|first)"
)
MONTHS = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
TIME_PATTERNS = [
    # "four-year low", "10-year high", "two-decade low"
    re.compile(rf"\b{NUM_WORD}[\s-](?:year|month|week|decade)s?[\s-]{EXTREME}\b", re.IGNORECASE),
    # "highest since October 2008", "weakest since early 2025", "first time since 2019"
    re.compile(
        rf"\b{SUPERLATIVE}\b[^.;:]{{0,60}}?\bsince\s+(?:(?:early|late|mid)[\s-]+)?(?:{MONTHS}\s+)?(?:\d{{4}}|the\s+\d{{4}}s)",
        re.IGNORECASE,
    ),
    # "weakest in two decades", "lowest in 15 years"
    re.compile(rf"\b{SUPERLATIVE}\b[^.;:]{{0,40}}?\bin\s+(?:over\s+|more than\s+|nearly\s+|almost\s+)?{NUM_WORD}\s+(?:years|decades|months)\b", re.IGNORECASE),
]
ANCHOR_RE = re.compile(rf"since\s+(?:(?:early|late|mid)[\s-]+)?(?:{MONTHS}\s+)?(?:\d{{4}}|the\s+\d{{4}}s)", re.IGNORECASE)
SPAN_RE = re.compile(rf"{NUM_WORD}[\s-](?:year|month|week|decade)s?\b|{NUM_WORD}\s+(?:years|decades|months)\b", re.IGNORECASE)


def _clean(text: str) -> str:
    text = LINK_TARGET_RE.sub("]", text)
    return URL_RE.sub("", text)


def _words_to_number(phrase: str) -> float | None:
    tokens = [t for t in re.split(r"[\s-]+", phrase.lower()) if t and t != "and"]
    if not tokens:
        return None
    total, current = 0.0, 0.0
    for i, t in enumerate(tokens):
        if t in ("a", "an"):
            current = current or 1
        elif t == "half":
            current = 0.5  # "half a billion"
        elif t in UNITS:
            current += UNITS[t]
        elif t in TENS:
            current += TENS[t]
        elif t == "hundred":
            current = (current or 1) * 100
        elif t in BIG:
            total += (current or 1) * BIG[t]
            current = 0
        else:
            return None
    return total + current


def _value(num: str, unit: str | None) -> tuple[float, str]:
    v = float(num.replace(",", ""))
    unit = (unit or "").strip().lower()
    if unit == "%":
        return v, "pct"
    if unit in ("basis points", "bps"):
        return v, "bps"
    if unit in SCALES:
        return v * SCALES[unit], "amount"
    return v, "plain"


def corpus_values(corpus: str) -> dict[str, list[float]]:
    vals: dict[str, list[float]] = {"pct": [], "bps": [], "amount": [], "plain": []}
    for m in NUM_RE.finditer(_clean(corpus)):
        v, kind = _value(m.group(1), m.group(2))
        vals[kind].append(v)
        if kind != "plain":
            vals["plain"].append(float(m.group(1).replace(",", "")))
        if kind in ("pct", "bps"):
            vals["amount"].append(v)
        if kind == "plain":
            vals["amount"].append(v)
    for m in SPELLED_RE.finditer(corpus):
        v = _words_to_number(m.group(1))
        if v:
            vals["amount"].append(v)
    return vals


def _found(v: float, pool: list[float]) -> bool:
    return any(abs(v - p) <= max(abs(p) * 0.005, 1e-9) for p in pool)


def _sentence_of(text: str, start: int, end: int) -> str:
    left = max(text.rfind(". ", 0, start), text.rfind("\n", 0, start))
    right_candidates = [i for i in (text.find(". ", end), text.find("\n", end)) if i != -1]
    right = min(right_candidates) if right_candidates else len(text)
    return text[left + 1 : right + 1].strip()


def _norm_span(s: str) -> str:
    s = s.lower().replace("-", " ")
    for w, n in {**UNITS, **TENS}.items():
        s = re.sub(rf"\b{w}\b", str(n), s)
    s = re.sub(r"\b(\d+) (year|month|week|decade)s?\b", r"\1 \2", s)
    return s


def find_unverified(text: str, corpus: str) -> list[dict]:
    """Return [{'claim', 'kind', 'sentence'}] for claims not supported by corpus."""
    issues = []
    cleaned = _clean(text)
    vals = corpus_values(corpus)
    corpus_norm = _norm_span(corpus)
    corpus_lower = corpus.lower()

    for m in NUM_RE.finditer(cleaned):
        raw, unit = m.group(1), m.group(2)
        v, kind = _value(raw, unit)
        is_year = kind == "plain" and re.fullmatch(r"(19|20)\d{2}", raw)
        small = kind == "plain" and "." not in raw and "," not in raw and v < 100
        if is_year or small:
            continue
        pool = vals[kind] if kind != "plain" else vals["plain"] + vals["amount"]
        if not _found(v, pool):
            issues.append({"claim": m.group(0).strip(), "kind": "figure",
                           "sentence": _sentence_of(cleaned, m.start(), m.end())})

    for m in SPELLED_RE.finditer(cleaned):
        v = _words_to_number(m.group(1))
        if v and not _found(v, vals["amount"]):
            issues.append({"claim": m.group(0), "kind": "spelled-out amount",
                           "sentence": _sentence_of(cleaned, m.start(), m.end())})

    for pat in TIME_PATTERNS:
        for m in pat.finditer(cleaned):
            claim = m.group(0)
            anchor = ANCHOR_RE.search(claim)
            span = SPAN_RE.search(claim)
            if anchor:
                a = anchor.group(0)
                year = re.search(r"\d{4}", a).group(0)
                month = re.search(MONTHS, a, re.IGNORECASE)
                if month:  # a precise anchor must match exactly
                    ok = a.lower() in corpus_lower
                else:      # "since 2021" is grounded by "since March-May 2021"
                    ok = re.search(rf"since\s[^.]{{0,25}}?{year}", corpus, re.IGNORECASE) is not None
            elif span:
                ok = _norm_span(span.group(0)) in corpus_norm
            else:
                ok = claim.lower() in corpus_lower
            if not ok:
                issues.append({"claim": claim, "kind": "time comparison",
                               "sentence": _sentence_of(cleaned, m.start(), m.end())})

    seen, unique = set(), []
    for i in issues:
        key = (i["claim"].lower(), i["sentence"])
        if key not in seen:
            seen.add(key)
            unique.append(i)
    return unique
