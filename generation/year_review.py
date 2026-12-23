"""2026 year-in-review special edition: one review per country, and one
2026-review-plus-2027-perspective column per columnist.

Everything is grounded in what 24EcoNews published during the year:

  1. summaries  — Haiku condenses each country's daily digests, month by
                  month, into dated bullet points with exact figures.
  2. reviews    — Sonnet writes each country's review from its monthly
                  summaries plus a researched source pack
                  (generation/review_sources/<country>_2026.md) for the
                  months before our coverage began: January–May for the six
                  countries covered since late May / June, and January to
                  early December for Peru and Colombia (covered since
                  December 8).
  3. columns    — Sonnet writes each columnist's piece from the eight
                  country reviews and the columnist's own 2026 columns.

Every review and column goes through the same figure / time-comparison
check as the daily digests (publishing/briefing_fact_check.py), with one
correction pass. The flags and corrections are written to a report for
human review.

Output is DRAFTS ONLY, under review/2026/ (not read by the website):
    review/2026/summaries/<country>/<YYYY-MM>.md
    review/2026/drafts/<country>.md
    review/2026/drafts/columns/<persona>_<publish date>.md
    review/2026/drafts/REPORT.md
publish_year_review.py moves approved drafts to where the site reads them.

Usage (runs on GitHub, where the API key is: .github/workflows/year_review.yml):
    python generation/year_review.py --stage summaries
    python generation/year_review.py --stage reviews [--country peru]
    python generation/year_review.py --stage columns [--persona ricardo-almeida]
    python generation/year_review.py --stage all
"""

import argparse
import glob
import json
import logging
import os
import re
import sys
from datetime import date, timedelta

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, REPO_ROOT)
sys.path.insert(0, os.path.join(REPO_ROOT, "publishing"))

from generation.oped_personas import PERSONAS, PERSONAS_BY_SLUG  # noqa: E402
from publishing.briefing_fact_check import find_unverified  # noqa: E402
from publishing.weekly_briefing import COUNTRY_DISPLAY_NAMES, digest_path, parse_country_digest  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
                    datefmt="%Y-%m-%d %H:%M:%S")
logger = logging.getLogger("year_review")

YEAR = 2026
PUBLISH_DATE = date(2026, 12, 23)
COUNTRIES = ["argentina", "brazil", "chile", "uruguay", "paraguay", "bolivia", "peru", "colombia"]
RESEARCHED = set(COUNTRIES)  # every country has a research pack for the months before our coverage
COVERAGE_START = {c: "June" for c in COUNTRIES} | {"argentina": "late May", "brazil": "late May",
                                                  "peru": "December 8", "colombia": "December 8"}

OUT = os.path.join(REPO_ROOT, "review", str(YEAR))
SUMMARY_DIR = os.path.join(OUT, "summaries")
DRAFT_DIR = os.path.join(OUT, "drafts")
COLUMN_DIR = os.path.join(DRAFT_DIR, "columns")
REPORT_PATH = os.path.join(DRAFT_DIR, "REPORT.md")
SOURCES_DIR = os.path.join(SCRIPT_DIR, "review_sources")
OPED_DIR = os.path.join(REPO_ROOT, "digests", "opinion")

HAIKU = "claude-haiku-4-5"
SONNET = "claude-sonnet-4-6"

_client = None


def client():
    global _client
    if _client is None:
        import anthropic
        from dotenv import load_dotenv

        load_dotenv()
        _client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    return _client


def ask(model: str, prompt: str, max_tokens: int, system: str | None = None) -> str:
    kwargs = {"model": model, "max_tokens": max_tokens, "messages": [{"role": "user", "content": prompt}]}
    if system:
        kwargs["system"] = system
    with client().messages.stream(**kwargs) as stream:
        for _ in stream.text_stream:
            pass
        msg = stream.get_final_message()
    if msg.stop_reason == "max_tokens":
        logger.warning(f"{model} hit max_tokens — output may be truncated")
    return msg.content[0].text.strip()


# ── Sources ──────────────────────────────────────────────────────────────────

def year_days() -> list[date]:
    d, out = date(YEAR, 1, 1), []
    while d.year == YEAR:
        out.append(d)
        d += timedelta(days=1)
    return out


def country_digests(country: str) -> list[dict]:
    out = []
    for day in year_days():
        path = digest_path(country, day)
        if os.path.exists(path):
            out.append(parse_country_digest(path, country, day))
    return out


def digest_text(d: dict) -> str:
    block = f"### {d['date']} — {d['title']}\n{d['narrative']}\n"
    if d.get("corporate_watch"):
        block += f"\n{d['corporate_watch']}\n"
    return block


def research_pack(country: str) -> str:
    path = os.path.join(SOURCES_DIR, f"{country}_{YEAR}.md")
    if not os.path.exists(path):
        raise FileNotFoundError(f"Missing research pack for {country}: {path}")
    with open(path, encoding="utf-8") as f:
        return f.read()


def summaries_text(country: str) -> str:
    files = sorted(glob.glob(os.path.join(SUMMARY_DIR, country, f"{YEAR}-*.md")))
    return "\n\n".join(open(f, encoding="utf-8").read() for f in files)


def country_corpus(country: str) -> str:
    """Everything a country review may draw a figure from."""
    parts = [summaries_text(country)] + [digest_text(d) for d in country_digests(country)]
    if country in RESEARCHED:
        parts.insert(0, research_pack(country))
    return "\n".join(parts)


# ── Stage 1: monthly summaries ──────────────────────────────────────────────

SUMMARY_PROMPT = """Below are 24EcoNews's daily economic digests on {country} for {month}. Condense them into the month's key economic developments, for a writer preparing a review of the year.

Rules:
- 12 to 20 bullet points, most important first, grouped loosely by theme (growth and activity, inflation and rates, currency and markets, public finances and debt, trade and commodities, politics and policy, companies).
- Each bullet: the development, with the EXACT figures, dates, names and sources as the digests state them. Copy figures exactly (same number, same unit, same currency code). Never round, convert, add up or compare figures yourself.
- Where digests on different days give different figures for the same thing, give both with their dates.
- No commentary, no forecasts of your own.
- Start with the line: ## {country} — {month}

DIGESTS:
{digests}"""


def run_summaries(countries: list[str], force: bool) -> None:
    for country in countries:
        by_month: dict[str, list[dict]] = {}
        for d in country_digests(country):
            by_month.setdefault(d["date"].isoformat()[:7] if hasattr(d["date"], "isoformat") else str(d["date"])[:7], []).append(d)
        for month, digests in sorted(by_month.items()):
            path = os.path.join(SUMMARY_DIR, country, f"{month}.md")
            if os.path.exists(path) and not force:
                logger.info(f"[{country}] {month} summary exists — skipping")
                continue
            month_name = date.fromisoformat(month + "-01").strftime("%B %Y")
            text = ask(HAIKU, SUMMARY_PROMPT.format(country=COUNTRY_DISPLAY_NAMES[country], month=month_name,
                                                    digests="\n".join(digest_text(d) for d in digests)), 3000)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(text + "\n")
            logger.info(f"[{country}] {month}: {len(digests)} digests → {len(text.split())}-word summary")


# ── Fact check (shared) ─────────────────────────────────────────────────────

report_lines: list[str] = []


def fix_unverified(kind: str, label: str, text: str, corpus: str, correction_sources: str) -> str:
    issues = find_unverified(text, corpus)
    if not issues:
        report_lines.append(f"- **{label}**: all figures and time comparisons found in the sources.")
        return text
    listing = "\n".join(f'- [{i["kind"]}] "{i["claim"]}" in: {i["sentence"]}' for i in issues)
    prompt = (
        f"You are fact-checking a 24EcoNews {kind} against its source material. An automated check found "
        f"these claims that do not appear in the sources:\n\n{listing}\n\n"
        "For each flagged sentence: if the sources support the claim (perhaps worded or formatted differently), "
        "leave it out of your answer. Otherwise give a corrected sentence in which the claim matches what the "
        "sources state, or the claim is removed. Never compute your own totals, conversions or changes, and "
        "never add a comparison over time that the sources do not state.\n\n"
        'Answer with JSON only: a list of {"original": <the flagged sentence, copied exactly>, "replacement": '
        '<the corrected sentence>}. Answer [] if every claim is supported. Write nothing before or after the JSON.'
        f"\n\nSOURCES:\n{correction_sources}"
    )
    raw = ask(SONNET, prompt, 3000)
    start, end = raw.find("["), raw.rfind("]")
    try:
        fixes = json.loads(raw[start:end + 1]) if start != -1 and end > start else []
    except json.JSONDecodeError:
        fixes = []
    applied = []
    for fix in fixes if isinstance(fixes, list) else []:
        orig, rep = fix.get("original", ""), (fix.get("replacement") or "").strip()
        if not orig or orig not in text or rep == orig.strip() or orig.strip().startswith("#"):
            continue
        before = {i["claim"].lower() for i in find_unverified(orig, corpus)}
        after = {i["claim"].lower() for i in find_unverified(rep, corpus)}
        if after - before:
            continue
        text = text.replace(orig, rep, 1)
        applied.append((orig, rep))
    remaining = find_unverified(text, corpus)
    report_lines.append(f"- **{label}**: {len(issues)} flag(s), {len(applied)} sentence(s) corrected, "
                        f"{len(remaining)} still unverified.")
    for o, r in applied:
        report_lines.append(f"    - corrected: “{o}” → “{r}”")
    for i in remaining:
        report_lines.append(f"    - CHECK BY HAND: [{i['kind']}] “{i['claim']}” — {i['sentence']}")
    return text


# ── Stage 2: country reviews ────────────────────────────────────────────────

REVIEW_PROMPT = """You are the senior economics editor of 24EcoNews, which covers the economies of South America for investors, economists and policymakers. Write {country}: 2026 in review — the essential account of the country's economic year, for readers who want to understand what happened and why it matters for 2027.

SOURCES: use ONLY the source material below{source_note}. Every figure, date, name and quote must come from it, stated exactly as there. Never round, convert currencies, add up, average or compare figures yourself, and never add a comparison over time ("highest since…", "N-year low", "record") that the sources do not state. Where sources disagree, attribute each version. Do not use your own background knowledge of {year} events: it is out of date.

FORMAT (Markdown):
> TITLE: <a sharp headline for the year, sentence case, max 12 words>
> STANDFIRST: <one sentence, max 35 words, summing up the year>

## The year in numbers
<5 or 6 bullet points: the defining figures of the year, each with what it measures and when>

<then 4 or 5 sections, each with a short "## " heading of your choice, telling the story of the year by theme — growth and activity, prices and rates, currency and markets, public finances, politics and policy, trade and commodities, companies — in the order that matters most for this country>

## What to watch in 2027
<one paragraph on the open questions the year leaves, framed as questions or scenarios grounded in the sources — never as predictions>

STYLE AND DISCIPLINE:
- HARD LIMIT: 1,100 to 1,400 words in all. This is a review, not a data dump: tell the story of the year and choose the few figures that matter — no more than three figures in any paragraph, and the year in numbers bullets carry one figure each.
- Each themed section: two or three paragraphs. Get the chronology right (January before June before July).
- TODAY IS {today}. Everything dated before today has happened: never present a past event or deadline as upcoming. "What to watch in 2027" is one paragraph of at most 120 words, about genuinely open questions.
- Be precise about political events: name an election only as the sources describe it.
- Clear, authoritative, analytical, in the tone of The Economist or the Financial Times. American spelling. Currency codes as in the sources (BRL, ARS, US$…). No bold or italic text. No horizontal rules. No mention of "digests", "sources", "24EcoNews coverage" or how this was written.
- The first two lines must be exactly "> TITLE: …" and "> STANDFIRST: …" in plain text.

SOURCE MATERIAL:
{material}"""


CUT_PROMPT = """This year-in-review article runs {words} words. Cut it to about 1,300 words. Keep the "> TITLE:" and "> STANDFIRST:" lines, the "## The year in numbers" section and the section structure. Cut repetition and secondary figures first; keep every remaining figure exactly as written; add nothing new. Return only the article.

"""


def tidy(text: str) -> str:
    """Plain title lines, no bold/italic markers, no horizontal rules."""
    lines = []
    for ln in text.strip().split("\n"):
        if ln.strip() == "---":
            continue
        if re.match(r"^>\s*\**\s*(TITLE|STANDFIRST)", ln):
            ln = re.sub(r"\*+", "", ln)
            ln = re.sub(r"^>\s*(TITLE|STANDFIRST)\s*:\s*", lambda m: f"> {m.group(1)}: ", ln)
        else:
            ln = re.sub(r"\*\*(.+?)\*\*", r"\1", ln)
        lines.append(ln)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def run_reviews(countries: list[str]) -> None:
    for country in countries:
        name = COUNTRY_DISPLAY_NAMES[country]
        start = COVERAGE_START[country]
        material = (f"RESEARCHED FACT PACK — the months before our daily coverage began ({start}), with sources:\n"
                    + research_pack(country)
                    + f"\n\nOUR DAILY COVERAGE FROM {start.upper()} — month-by-month notes:\n" + summaries_text(country))
        note = (f" — a researched fact pack for the months before {start}, then month-by-month notes on our daily "
                "coverage. Give the whole year its due weight, not only the months we covered day by day")
        text = ask(SONNET, REVIEW_PROMPT.format(country=name, year=YEAR, source_note=note, material=material,
                                                today=date.today().strftime("%B %-d, %Y")), 6000)
        text = tidy(text)
        if len(text.split()) > 1500:
            logger.info(f"[{country}] {len(text.split())} words — asking for a cut to 1,300")
            text = tidy(ask(SONNET, CUT_PROMPT.format(words=len(text.split())) + text, 6000))
        text = fix_unverified("country review", f"{name} review", text, country_corpus(country), material)
        os.makedirs(DRAFT_DIR, exist_ok=True)
        with open(os.path.join(DRAFT_DIR, f"{country}.md"), "w", encoding="utf-8") as f:
            f.write(text.strip() + "\n")
        logger.info(f"[{country}] review: {len(text.split())} words")


# ── Stage 3: columnists ─────────────────────────────────────────────────────

COLUMN_PROMPT = """You are {name}, one of 24EcoNews's eight regular opinion columnists.

YOUR PERSPECTIVE: {lens}
YOUR STYLE: {style}

Write your year-end column for the 2026 review special edition: half a verdict on 2026 seen through your perspective — what the year proved, what it exposed, where you were right and where events surprised you (refer to your own columns below by their argument, honestly) — and half a perspective on 2027: the two or three questions that will decide the year for South America's economies from your point of view, and what you will be watching.

RULES:
- Ground every figure, date, name and quote in the material below (the eight country reviews and your own 2026 columns), stated exactly as there. Never round, convert, add up or compare figures yourself; never add a time comparison the material does not state. Do not use background knowledge of 2026 events.
- 2027 is the future: write in terms of questions, risks and scenarios ("if…", "the test will be…"), never as forecasts presented as fact, and never invent forecast numbers.
- Range across the region where your perspective calls for it; you need not cover every country.
- 800 to 950 words. A strong argument with a clear thesis, in your own voice. No section headings, no bullet points.
- First line: TITLE: <your headline, max 14 words>. Then a blank line, then the column.

THE EIGHT COUNTRY REVIEWS OF 2026:
{reviews}

YOUR 2026 COLUMNS (title, date and opening):
{own}"""


def own_columns(slug: str) -> str:
    rows = []
    for path in sorted(glob.glob(os.path.join(OPED_DIR, f"{slug}_{YEAR}-*.md"))):
        if path.endswith(".fr.md"):
            continue
        content = open(path, encoding="utf-8").read()
        meta = dict(re.findall(r"^>\s*([A-Z_]+):\s*(.+)$", content, re.MULTILINE))
        body = re.sub(r"^(>.*\n)+", "", content).rsplit("\n---\n", 1)[0].strip()
        paras = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip() and p.strip() != "---"]
        rows.append(f"- {meta.get('DATE', '')} — {meta.get('TITLE', '')}: {' '.join(paras[:2])}")
    return "\n".join(rows)


def run_columns(slugs: list[str]) -> None:
    reviews = []
    for country in COUNTRIES:
        path = os.path.join(DRAFT_DIR, f"{country}.md")
        if not os.path.exists(path):
            raise FileNotFoundError(f"Run --stage reviews first: {path} is missing")
        reviews.append(open(path, encoding="utf-8").read())
    reviews_text = "\n\n---\n\n".join(reviews)
    corpus_all = reviews_text + "\n" + "\n".join(summaries_text(c) for c in COUNTRIES) + "\n" + \
        "\n".join(research_pack(c) for c in RESEARCHED)
    os.makedirs(COLUMN_DIR, exist_ok=True)
    for slug in slugs:
        p = PERSONAS_BY_SLUG[slug]
        own = own_columns(slug)
        raw = ask(SONNET, COLUMN_PROMPT.format(name=p.name, lens=p.lens_full, style=p.style,
                                               reviews=reviews_text, own=own), 4000)
        m = re.match(r"^TITLE:\s*(.+)\n", raw)
        title = m.group(1).strip().strip('"') if m else f"{p.name} on 2026 and the year ahead"
        body = raw[m.end():].strip() if m else raw
        body = fix_unverified("opinion column", f"{p.name} column", body, corpus_all + "\n" + own,
                              reviews_text + "\n\n" + own)
        d = PUBLISH_DATE.isoformat()
        out = (f"> PERSONA: {p.name}\n> LENS: {p.lens_short}\n> TITLE: {title}\n> DATE: {d}\n\n{body}\n\n---\n\n"
               f"*{p.bio}*\n")
        with open(os.path.join(COLUMN_DIR, f"{slug}_{d}.md"), "w", encoding="utf-8") as f:
            f.write(out)
        logger.info(f"[{slug}] column: {len(body.split())} words — {title}")


def write_report(stage: str) -> None:
    if not report_lines:
        return
    os.makedirs(DRAFT_DIR, exist_ok=True)
    with open(REPORT_PATH, "a", encoding="utf-8") as f:
        f.write(f"\n## Fact check — stage {stage} ({date.today().isoformat()})\n\n" + "\n".join(report_lines) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--stage", required=True, choices=["summaries", "reviews", "columns", "all"])
    parser.add_argument("--country", choices=COUNTRIES)
    parser.add_argument("--persona", choices=sorted(PERSONAS_BY_SLUG))
    parser.add_argument("--force", action="store_true", help="redo monthly summaries that already exist")
    args = parser.parse_args()
    countries = [args.country] if args.country else COUNTRIES
    slugs = [args.persona] if args.persona else [p.slug for p in PERSONAS]

    if args.stage in ("summaries", "all"):
        run_summaries(countries, args.force)
    if args.stage in ("reviews", "all"):
        run_reviews(countries)
        write_report("reviews")
        report_lines.clear()
    if args.stage in ("columns", "all"):
        run_columns(slugs)
        write_report("columns")


if __name__ == "__main__":
    main()
