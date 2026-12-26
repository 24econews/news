"""Add a short "Why it matters" analysis to the top of each daily digest.

Runs after the country pipelines and before cross-linking and the French
edition. For every country with today's digest_<date>.en.md that has no
"## Why it matters" section yet, Sonnet writes 100-160 words of our own
analysis: what today's news means, how it fits the country's recent trend
(from our previous digests) and what to watch. It may use only facts and
figures found in that material; a figure check runs on the result, with one
correction attempt, and the box is left out rather than published unverified.

The section sits right after the "*AI-generated analysis | date*" line:

    ## Why it matters

    <two short paragraphs>

    ---

The trailing "---" ends the box for every parser (website, Bluesky teaser,
French edition). The step never blocks the run.

Usage:
    python generation/why_it_matters.py                     # today (UTC)
    python generation/why_it_matters.py --date 2026-12-23 --country brazil --preview
"""

import argparse
import glob
import logging
import os
import re
import sys
from datetime import date

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, REPO_ROOT)

from publishing.briefing_fact_check import find_unverified  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("why_it_matters")

MODEL = "claude-sonnet-4-6"
HEADING = "## Why it matters"
PREVIOUS_DIGESTS = 6
MIN_WORDS, MAX_WORDS = 80, 190

COUNTRY_DIRS = {
    "argentina": "digests",
    "brazil": "digests/brazil",
    "chile": "digests/chile",
    "uruguay": "digests/uruguay",
    "paraguay": "digests/paraguay",
    "bolivia": "digests/bolivia",
    "peru": "digests/peru",
    "colombia": "digests/colombia",
}
NAMES = {c: c.capitalize() for c in COUNTRY_DIRS}

PROMPT = """You are the editor of 24EcoNews, an economic news site on South America. Below is today's {country} digest, followed by our recent {country} digests and our 2026 year-end outlook for {country}.

Write the "Why it matters" box that opens today's digest: our own analysis, not a summary.

- 110 to 150 words in total, in two short paragraphs. This limit is strict: the box is cut if it runs longer.
- First paragraph: what today's main development means and how it fits the trend of the past days or weeks in {country}. Connect it to something specific from the recent digests or the outlook.
- Second paragraph: who is affected (savers, exporters, investors, the government's plans) and the one thing to watch next.
- Be analytical and plain. No hype, no "In conclusion", no rhetorical questions, no first person, no headings, no bullet points, no bold.
- FACT RULE: every fact, name, date and figure must appear in the material below. Do not add numbers from general knowledge, do not round or recompute, and use at most three figures. If in doubt, leave the figure out.

Reply with the two paragraphs only.

TODAY'S DIGEST ({day}):
{today}

RECENT DIGESTS:
{recent}

2026 OUTLOOK — WHAT TO WATCH IN 2027:
{outlook}"""

SHORTEN = """Shorten this text to between 110 and 150 words, in two paragraphs. Keep its meaning and its facts; add nothing new. Reply with the shortened text only.

TEXT:
{text}"""

RETRY = """

A first draft used figures or claims that are not in the material: {issues}
Rewrite it without them. Use fewer figures rather than different ones."""


def narrative(text: str) -> str:
    """Digest body without metadata, heading, byline, related blocks or an existing box."""
    body = re.sub(r"^>.*$", "", text, flags=re.MULTILINE)
    body = re.sub(r"^# .+$", "", body, count=1, flags=re.MULTILINE)
    body = re.sub(r"^\*AI-generated analysis \| [^*]+\*$", "", body, count=1, flags=re.MULTILINE)
    body = re.split(r"\n(?:---\n)?## Related (?:Coverage|Opinion)", body)[0]
    body = re.sub(r"## Why it matters\n[\s\S]*?\n---\n", "", body)
    return body.strip()


def recent_context(folder: str, day: date) -> str:
    files = sorted(glob.glob(os.path.join(folder, "digest_????-??-??.en.md")))
    files = [f for f in files if os.path.basename(f)[7:17] < day.isoformat()][-PREVIOUS_DIGESTS:]
    blocks = []
    for f in files:
        text = open(f, encoding="utf-8").read()
        title = (re.search(r"^>\s*TITLE:\s*(.+)$", text, re.MULTILINE) or [None, ""])[1]
        paras = [p for p in narrative(text).split("\n\n") if p.strip() and not p.startswith(("#", "---"))]
        blocks.append(f"[{os.path.basename(f)[7:17]}] {title.strip()}\n" + "\n".join(paras[:2]))
    return "\n\n".join(blocks) or "(none)"


def outlook(country: str) -> str:
    path = os.path.join(REPO_ROOT, "digests", "review", "2026", f"{country}.md")
    if not os.path.exists(path):
        return "(none)"
    text = open(path, encoding="utf-8").read()
    m = re.search(r"## What to watch in 2027\n([\s\S]+?)(?:\n## |\Z)", text)
    return m.group(1).strip() if m else "(none)"


def call_sonnet(prompt: str) -> str:
    import anthropic
    from dotenv import load_dotenv

    load_dotenv()
    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    resp = client.messages.create(model=MODEL, max_tokens=1000, messages=[{"role": "user", "content": prompt}])
    return resp.content[0].text.strip()


def tidy(text: str) -> str:
    text = re.sub(r"^#+ .*$", "", text, flags=re.MULTILINE)
    text = text.replace("**", "")
    paras = [re.sub(r"\s+", " ", p).strip() for p in text.split("\n\n") if p.strip()]
    return "\n\n".join(p for p in paras if p != "---")


def build_box(country: str, day: date, digest_text: str, folder: str) -> str | None:
    today = narrative(digest_text)
    recent = recent_context(folder, day)
    look = outlook(country)
    prompt = PROMPT.format(country=NAMES[country], day=day.isoformat(), today=today, recent=recent, outlook=look)
    corpus = "\n\n".join([today, recent, look])

    box = tidy(call_sonnet(prompt))
    issues = find_unverified(box, corpus, ref_year=day.year)
    if issues:
        claims = ", ".join(i["claim"] for i in issues[:6])
        logger.warning(f"[{country}] Unverified in first draft ({claims}) — retrying once")
        box = tidy(call_sonnet(prompt + RETRY.format(issues=claims)))
        issues = find_unverified(box, corpus, ref_year=day.year)
        if issues:
            logger.error(f"[{country}] Box left out, still unverified: {[i['claim'] for i in issues]}")
            return None
    if len(box.split()) > MAX_WORDS:
        logger.info(f"[{country}] {len(box.split())} words — shortening")
        box = tidy(call_sonnet(SHORTEN.format(text=box)))
        issues = find_unverified(box, corpus, ref_year=day.year)
        if issues:
            logger.error(f"[{country}] Box left out after shortening, unverified: {[i['claim'] for i in issues]}")
            return None
    words = len(box.split())
    if not MIN_WORDS <= words <= MAX_WORDS:
        logger.error(f"[{country}] Box left out: {words} words")
        return None
    return box


def insert_box(digest_text: str, box: str) -> str | None:
    m = re.search(r"^\*AI-generated analysis \| [^*]+\*$", digest_text, re.MULTILINE)
    if not m:
        return None
    return digest_text[: m.end()] + f"\n\n{HEADING}\n\n{box}\n\n---" + digest_text[m.end():]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--date", default=None)
    parser.add_argument("--country", default=None, choices=sorted(COUNTRY_DIRS))
    parser.add_argument("--preview", action="store_true", help="print the box instead of saving it")
    args = parser.parse_args()
    day = date.fromisoformat(args.date) if args.date else date.today()

    done = skipped = 0
    for country in [args.country] if args.country else list(COUNTRY_DIRS):
        folder = os.path.join(REPO_ROOT, COUNTRY_DIRS[country])
        en_path = os.path.join(folder, f"digest_{day.isoformat()}.en.md")
        md_path = os.path.join(folder, f"digest_{day.isoformat()}.md")
        if not os.path.exists(en_path):
            logger.info(f"[{country}] No digest for {day}")
            continue
        en = open(en_path, encoding="utf-8").read()
        if HEADING in en and not args.preview:
            logger.info(f"[{country}] Already has a Why it matters box")
            continue
        try:
            box = build_box(country, day, en, folder)
        except Exception as exc:  # never block the daily run
            logger.error(f"[{country}] Why it matters failed: {exc}")
            box = None
        if box is None:
            skipped += 1
            continue
        if args.preview:
            print(f"--- {country} ({len(box.split())} words)\n{box}\n")
            done += 1
            continue
        new_en = insert_box(en, box)
        if new_en is None:
            logger.error(f"[{country}] No byline line to anchor the box — skipped")
            skipped += 1
            continue
        same = os.path.exists(md_path) and open(md_path, encoding="utf-8").read() == en
        for path in [en_path] + ([md_path] if same else []):
            with open(path, "w", encoding="utf-8") as f:
                f.write(new_en)
        logger.info(f"[{country}] Added Why it matters ({len(box.split())} words)")
        done += 1
    logger.info(f"Why it matters: {done} added, {skipped} skipped")


if __name__ == "__main__":
    main()
