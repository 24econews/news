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


TICKER_RE = re.compile(r"\((?:[^()]*?\b(?:HKEX|NYSE|Nasdaq|B3|BME|BYMA|BCS|BVL|BVC|BVMF|LSE|TSX|ASX|SSE|SZSE|TSE|Euronext|Xetra)\b[^()]*)\)", re.IGNORECASE)


def _clean(text: str) -> str:
    text = LINK_TARGET_RE.sub("]", text)
    text = URL_RE.sub("", text)
    # Company headings and stock tickers are not claims to check.
    text = re.sub(r"^#{1,6} .*$", "", text, flags=re.MULTILINE)
    return TICKER_RE.sub("", text)


def _words_to_number(phrase: str) -> float | None:
    tokens = [t for t in re.split(r"[\s-]+", phrase.lower()) if t and t != "and"]
    if not tokens:
        return None
    total, current = 0.0, 0.0
    for i, t in enumerate(tokens):
        if t in ("a", "an"):
            current = current or 1
        elif t == "half":
            # "half a billion" → 0.5; "three and a half trillion" → 3.5
            current = current + 0.5 if current else 0.5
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


# Spanish/Portuguese sources: decimal comma, thousands dot, and their own
# scale words. "billón/billones" is 10^12 in Spanish but some outlets use it
# loosely, so both readings are accepted.
ROMANCE_NUM_RE = re.compile(
    r"(?<![\w.,])(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)"
    r"(\s?%|\s?por\s?ciento|\s?(?:mil\s+millones|mil\s+milh(?:ões|oes)|millones|millón|millon|"
    r"milh(?:ões|oes|ão|ao)|bilh(?:ões|oes|ão|ao)|billones|billón|billon|trilh(?:ões|oes|ão|ao)|"
    r"mil(?:es)?|bi|mi|mm|mn|bn)\b|\s?(?:puntos\s+básicos|pontos[\s-]base|pb|bps))?",
    re.IGNORECASE,
)
ROMANCE_SCALES = [
    (r"mil\s+mil", [1e9]), (r"^bilh|^bi$|^bn$", [1e9]), (r"^trilh", [1e12]),
    (r"^billon|^billón|^billones", [1e12, 1e9]), (r"^mill|^milh|^mi$|^mm$|^mn$", [1e6]),
    (r"^mil", [1e3]),
]


def _romance_readings(num: str) -> list[float]:
    """Every plausible value of a number written Spanish/Portuguese-style."""
    out = []
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?", num):
        out.append(float(num.replace(".", "").replace(",", ".")))
    if "," in num and "." not in num:
        out.append(float(num.replace(",", ".")))
    if re.fullmatch(r"\d+(?:\.\d+)?", num):
        out.append(float(num))
    if re.fullmatch(r"\d{1,3}(?:,\d{3})+", num):
        out.append(float(num.replace(",", "")))
    return out


def _add_romance_values(corpus: str, vals: dict[str, list[float]]) -> None:
    for m in ROMANCE_NUM_RE.finditer(corpus):
        unit = (m.group(2) or "").strip().lower()
        for v in _romance_readings(m.group(1)):
            vals["plain"].append(v)
            if "%" in unit or "ciento" in unit:
                vals["pct"].append(v)
                continue
            if any(k in unit for k in ("básicos", "basicos", "base", "pb", "bps")):
                vals["bps"].append(v)
                continue
            scales = [1.0]
            for pat, sc in ROMANCE_SCALES:
                if unit and re.search(pat, unit):
                    scales = sc
                    break
            for sc in scales:
                vals["amount"].append(v * sc)


ROMANCE_WORD_NUMBERS = {
    "un": 1, "una": 1, "um": 1, "uma": 1, "dos": 2, "dois": 2, "duas": 2, "tres": 3, "três": 3,
    "cuatro": 4, "quatro": 4, "cinco": 5, "seis": 6, "siete": 7, "sete": 7, "ocho": 8, "oito": 8,
    "nueve": 9, "nove": 9, "diez": 10, "dez": 10, "medio": 0.5, "meio": 0.5,
}
ROMANCE_SPELLED_RE = re.compile(
    r"\b(" + "|".join(sorted(ROMANCE_WORD_NUMBERS, key=len, reverse=True)) + r")\s+"
    r"(mil\s+millones|mil\s+milh(?:ões|oes)|millones|millón|millon|milh(?:ões|oes|ão|ao)|"
    r"bilh(?:ões|oes|ão|ao)|billones|billón|billon|trilh(?:ões|oes|ão|ao))\b",
    re.IGNORECASE,
)

# "1.3 and 1.4%", "1,3 y 1,4%", "US$9 billion to US$13 billion", "9.000 y 13.000 millones":
# the unit is written once, after the second number, but applies to both.
RANGE_RE = re.compile(
    r"(\d[\d.,]*)\s*(?:%\s*)?(?:y|e|a|al|and|to|-|–|—)\s*(?:US\$|R\$|\$|USD|BRL)?\s*(\d[\d.,]*)"
    r"\s*(%|por\s?ciento|(?:mil\s+)?(?:trillion|billion|million|thousand|bn|mn|millones|millón|"
    r"milh(?:ões|ão)|bilh(?:ões|ão)|billones|billón))",
    re.IGNORECASE,
)


def _add_spelled_and_ranges(corpus: str, vals: dict[str, list[float]], multilingual: bool) -> None:
    if multilingual:
        for m in ROMANCE_SPELLED_RE.finditer(corpus):
            n = ROMANCE_WORD_NUMBERS[m.group(1).lower()]
            unit = m.group(2).lower()
            for pat, scales in ROMANCE_SCALES:
                if re.search(pat, unit):
                    vals["amount"].extend(n * sc for sc in scales)
                    break
    for m in RANGE_RE.finditer(corpus):
        unit = m.group(3).lower()
        readings = _romance_readings(m.group(1)) if multilingual else []
        try:
            readings.append(float(m.group(1).replace(",", "")))
        except ValueError:
            pass
        for v in readings:
            if "%" in unit or "ciento" in unit:
                vals["pct"].append(v)
                continue
            scales = [SCALES[unit]] if unit in SCALES else []
            if not scales:
                for pat, sc in ROMANCE_SCALES:
                    if re.search(pat, unit):
                        scales = sc
                        break
            vals["amount"].extend(v * sc for sc in scales)


def corpus_values(corpus: str, multilingual: bool = False) -> dict[str, list[float]]:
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
    if multilingual:
        _add_romance_values(corpus, vals)
    _add_spelled_and_ranges(corpus, vals, multilingual)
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


ROMANCE_NUMBERS = {
    1: "uno|una|um|uma", 2: "dos|dois|duas", 3: "tres|três", 4: "cuatro|quatro", 5: "cinco",
    6: "seis", 7: "siete|sete", 8: "ocho|oito", 9: "nueve|nove", 10: "diez|dez",
    15: "quince|quinze", 20: "veinte|vinte", 30: "treinta|trinta",
}
_EN_NUM = {v: k for k, v in {**UNITS, **TENS}.items()}


def _span_grounded_multilingual(n: int, unit: str, corpus: str, ref_year: int | None) -> bool:
    words = "|".join(filter(None, [str(n), _EN_NUM.get(n, ""), ROMANCE_NUMBERS.get(n, "")]))
    units = {
        "year": r"years?|años?|anos?", "month": r"months?|meses|mês|mes",
        "week": r"weeks?|semanas?", "decade": r"decades?|décadas?|decadas?",
    }[unit]
    if re.search(rf"\b(?:{words})[\s-]*(?:{units})\b", corpus, re.IGNORECASE):
        return True
    if unit == "year" and ref_year:  # "since 2022" in the source grounds a "four-year" claim in 2026
        for m in re.finditer(r"\b(?:desde|since|después de|depois de)\b[^.]{0,40}?\b((?:19|20)\d{2})\b", corpus, re.IGNORECASE):
            if abs((ref_year - int(m.group(1))) - n) <= 1:
                return True
    return False


def find_unverified(text: str, corpus: str, multilingual: bool = False, ref_year: int | None = None) -> list[dict]:
    """Return [{'claim', 'kind', 'sentence'}] for claims not supported by corpus.

    multilingual=True also reads the corpus as Spanish/Portuguese (number
    formats, scale words, "desde 2022", "cuatro años") — for checking an
    English digest against its source articles. ref_year is the year the text
    was written, used to match "four-year low" against "desde 2022".
    """
    issues = []
    cleaned = _clean(text)
    vals = corpus_values(corpus, multilingual)
    corpus_norm = _norm_span(corpus)
    corpus_lower = corpus.lower()

    for m in NUM_RE.finditer(cleaned):
        raw, unit = m.group(1), m.group(2)
        v, kind = _value(raw, unit)
        is_year = kind == "plain" and re.fullmatch(r"(19|20)\d{2}", raw)
        small = kind == "plain" and "." not in raw and "," not in raw and v < 100
        if is_year or small:
            continue
        if kind == "plain":
            pool = vals["plain"] + vals["amount"]
        elif kind == "bps":
            pool = vals["bps"] + vals["plain"]
        else:
            pool = vals[kind]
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
                if not ok and multilingual:
                    ok = re.search(rf"\b(?:desde|since)\b[^.]{{0,40}}?{year}", corpus, re.IGNORECASE) is not None
            elif span:
                ok = _norm_span(span.group(0)) in corpus_norm
                if not ok and multilingual:
                    sm = re.match(r"(\d+)\s+(year|month|week|decade)", _norm_span(span.group(0)))
                    if sm:
                        ok = _span_grounded_multilingual(int(sm.group(1)), sm.group(2), corpus, ref_year)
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
