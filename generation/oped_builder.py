"""Generate the Mercosur OpEd piece for 24EcoNews's Opinion section.

Publishes Monday/Tuesday/Thursday/Friday (Wednesday skipped), cycling
deterministically through eight recurring opinion columnists (see
oped_personas.py). Each piece is grounded in recent Brazil and
Mercosur-wide daily digests but argued from the assigned columnist's
stated ideological perspective.
"""

import argparse
import logging
import os
import re
import sys
from datetime import date, timedelta

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, REPO_ROOT)

from generation.oped_personas import PERSONAS, PERSONAS_BY_SLUG, Persona  # noqa: E402
from publishing.weekly_briefing import (  # noqa: E402
    COUNTRY_DISPLAY_NAMES,
    COUNTRY_ORDER,
    FLAGS,
    digest_path,
    parse_country_digest,
)

OPED_OUTPUT_DIR = os.path.join(REPO_ROOT, "digests", "opinion")

MODEL = "claude-sonnet-4-6"

# Fixed reference point for the rotation — the first Monday the OpEd
# section is live. Persona assignment is computed from the count of
# Mon/Tue/Thu/Fri publishing days elapsed since this date, so no external
# state (files, DB) is needed to know whose turn it is.
START_DATE = date(2026, 8, 3)

OPED_WEEKDAYS = (0, 1, 3, 4)  # Monday, Tuesday, Thursday, Friday (Wednesday skipped)

TARGET_MIN_WORDS = 550
TARGET_MAX_WORDS = 700
# Above this, the column gets one revision pass (see revise_oped()).
HARD_MAX_WORDS = 700

OPINION_PROMPT_TEMPLATE = """You are {name}, {lens}, writing a 550-700 word opinion column for 24EcoNews's Opinion section.

Your rhetorical style: {style}

The question only you ask: {angle}
Choose a story where that question gives an argument a columnist with a different perspective would not make, and answer it. Never mention other columnists, "my column", "this column" or "the question" in the text — readers see only your argument.

Below is recent factual reporting on economic and political developments in Brazil, Argentina, Chile, Uruguay, Paraguay, Bolivia, Peru and Colombia.

CHOOSING THE SUBJECT
Survey the material from all eight countries before choosing — not just the country with the most coverage. Brazil generates the most headlines because of its size; do not default to it for that reason.
{country_nudge}
Pick ONE story that your question fits — a single decision, policy, data release or conflict — on which reasonable people looking at the same facts would disagree. The column is about that story only. Other countries or stories may appear in one sentence of comparison at most; never survey the region.

THE ARGUMENT
- State your thesis in the first two sentences, as a claim a reader could reject. Not a question, not "it is complicated", not a scene-setting anecdote.
- Every paragraph must advance that single thesis. Use the facts as evidence for it, not as a tour of the data: at most two figures in any paragraph and about eight in the whole column. Choose the figures that prove the point and leave the rest out.
- Include one paragraph that states the strongest objection to your thesis fairly, then answers it. Do not end that paragraph by conceding the argument away.
- End with a commitment: what a named government, central bank or institution should do, or what will happen if it does not. The last sentence is a statement, never a question.
- Predictions are qualitative or use only thresholds that appear in the reporting. Never invent a forecast number (an exchange rate, a growth rate, a date) of your own.
- Do not do your own arithmetic. Use figures exactly as the reporting gives them; never compute a new total, difference, share or loss.
- Write with conviction from your stated perspective. Be willing to criticize your own side when the facts warrant it — by holding it to your principles, never by abandoning them. Your conclusion must be one your perspective would reach; if the honest conclusion of a story runs against your principles, choose a different story.

RULES THAT ARE NEVER BROKEN
- Every fact, figure, date and event must come from the reporting below. Do not fabricate data, quotes or events. You may interpret and draw conclusions the reporting does not state.
- If the reporting is thin on a point you want to make, argue it qualitatively. Never fill the gap with a figure, a group, a date or an event that is not in the reporting.
- Attack policies, institutions, decisions and track records — never a person's character, and never a candidate or party as such. Never tell readers how to vote.
- Describe corruption, fraud or incompetence only as a court, prosecutor, commission, auditor, regulator or official data reports it, and attribute it to that source.
- Do not quote politicians or officials directly unless the exact words appear in the reporting.
- Banned words and phrases: "mask" or "masks" in any form, "paradox", "remains to be seen", "time will tell", "only time will tell", "none of this means", "make no mistake", "everyone knows", "at a crossroads", "a wake-up call".

FORMAT
Do not include a byline or title — just the piece itself. Do your survey and story selection silently: your output is published exactly as written, so it must contain ONLY the column — no note explaining your choice, no "---" separator lines, no headings, and no references to "this week's material", "the grounding material", "the reporting provided" or "this column". Stay under 700 words."""

# Word-boundary patterns for each country's name plus its common English
# adjectival form (e.g. "Brazilian"), used to mechanically infer which
# country a past piece was actually about — see infer_primary_country().
COUNTRY_MENTION_PATTERNS = {
    "brazil": r"Brazil(?:ian)?",
    "argentina": r"Argentin(?:a|e|ian)",
    "chile": r"Chile|Chilean",
    "uruguay": r"Uruguay(?:an)?",
    "paraguay": r"Paraguay(?:an)?",
    "bolivia": r"Bolivia(?:n)?",
    "peru": r"Peru(?:vian)?",
    "colombia": r"Colombia(?:n)?",
}


def is_oped_day(day: date) -> bool:
    return day.weekday() in OPED_WEEKDAYS


def _count_oped_days_before(day: date) -> int:
    """Count Mon/Tue/Thu/Fri dates in [START_DATE, day)."""
    if day <= START_DATE:
        return 0
    count = 0
    cur = START_DATE
    while cur < day:
        if is_oped_day(cur):
            count += 1
        cur += timedelta(days=1)
    return count


def persona_for_date(day: date) -> Persona:
    if not is_oped_day(day):
        raise ValueError(f"{day.isoformat()} is not an OpEd day (Mon/Tue/Thu/Fri)")
    index = _count_oped_days_before(day) % len(PERSONAS)
    return PERSONAS[index]


def gather_recent_digests(reference_day: date, lookback_days: int = 5) -> list[dict]:
    """Return parsed digests for Brazil + Mercosur from the lookback window, most recent last."""
    days = [reference_day - timedelta(days=i) for i in range(lookback_days)]
    days.reverse()  # oldest first, so material reads chronologically

    results = []
    for country in COUNTRY_ORDER:
        for day in days:
            path = digest_path(country, day)
            if os.path.exists(path):
                results.append(parse_country_digest(path, country, day))
                logger.info(f"[{country}] Using digest from {day.isoformat()} ({path})")
    return results


def infer_primary_country(piece_body: str) -> str | None:
    """Infer which country a past piece was mainly about by counting name mentions.

    Returns None when no country has a clear plurality (zero mentions, or a
    tie for the top spot) — an ambiguous piece shouldn't count toward or
    break a streak either way.
    """
    counts = {
        country: len(re.findall(rf"\b(?:{pattern})\b", piece_body, re.IGNORECASE))
        for country, pattern in COUNTRY_MENTION_PATTERNS.items()
    }
    ranked = sorted(counts.items(), key=lambda kv: kv[1], reverse=True)
    top_country, top_count = ranked[0]
    runner_up_count = ranked[1][1]
    if top_count == 0 or top_count == runner_up_count:
        return None
    return top_country


def _strip_oped_body(content: str) -> str:
    """Strip the '> FIELD: ...' metadata block and trailing bio disclosure, mirroring save_oped's format."""
    lines = content.split("\n")
    i = 0
    while i < len(lines) and lines[i].startswith(">"):
        i += 1
    if i < len(lines) and lines[i].strip() == "":
        i += 1
    body = "\n".join(lines[i:])
    # rsplit on the LAST "\n---\n", not the first — Sonnet sometimes uses "---"
    # as a stylistic mid-piece divider, and save_oped's bio-block separator is
    # always the final one in the file, so splitting on the first occurrence
    # would truncate the body at that internal divider instead.
    return body.rsplit("\n---\n", 1)[0].strip()


def get_recent_country_streak(before_day: date, lookback_files: int = 10, extra_dir: str | None = None) -> list[str]:
    """Return inferred primary countries for the most recent published pieces before before_day, newest first.

    extra_dir (preview runs only): columns written there replace the
    published column of the same date, so a sequence of preview runs sees
    its own earlier output, as the real rotation would.
    """
    filename_re = re.compile(r"^([a-z-]+)_(\d{4}-\d{2}-\d{2})\.md$")
    by_date: dict[date, str] = {}
    for folder in [OPED_OUTPUT_DIR, extra_dir]:
        if not folder or not os.path.isdir(folder):
            continue
        for fname in os.listdir(folder):
            match = filename_re.match(fname)
            if not match:
                continue
            file_date = date.fromisoformat(match.group(2))
            if file_date < before_day:
                by_date[file_date] = os.path.join(folder, fname)

    countries = []
    for file_date in sorted(by_date, reverse=True)[:lookback_files]:
        with open(by_date[file_date], encoding="utf-8") as f:
            body = _strip_oped_body(f.read())
        country = infer_primary_country(body)
        if country:
            countries.append(country)
    return countries


def build_prompt(persona: Persona, digests: list[dict], avoid_countries: list[str] | None = None) -> str:
    country_nudge = ""
    if avoid_countries:
        names = " or ".join(COUNTRY_DISPLAY_NAMES[c] for c in avoid_countries)
        country_nudge = (
            f"\nIMPORTANT: The two previous columns were about {names}. "
            f"This column MUST be about a different country. Do not choose {names} as your subject, "
            "even if its news is more dramatic.\n"
        )

    instructions = OPINION_PROMPT_TEMPLATE.format(
        name=persona.name,
        lens=persona.lens_full,
        style=persona.style,
        angle=persona.angle or "What does your perspective see in this story that others miss?",
        country_nudge=country_nudge,
    )

    material_blocks = ["\n\n---\nRECENT REPORTING (Brazil and Mercosur):\n"]
    for d in digests:
        flag = FLAGS[d["country"]]
        name = COUNTRY_DISPLAY_NAMES[d["country"]]
        block = f"\n### {flag} {name} — {d['date']}\nTITLE: {d['title']}\n{d['narrative']}\n"
        if d["corporate_watch"]:
            block += f"\n{d['corporate_watch']}\n"
        material_blocks.append(block)

    return instructions + "\n".join(material_blocks)


def generate_oped(prompt: str) -> str:
    import anthropic
    from dotenv import load_dotenv

    load_dotenv()
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise EnvironmentError("ANTHROPIC_API_KEY is not set. Add it to your .env file.")

    client = anthropic.Anthropic(api_key=api_key)
    with client.messages.stream(
        model=MODEL,
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}],
    ) as stream:
        for _ in stream.text_stream:
            pass
        final_message = stream.get_final_message()
    if final_message.stop_reason == "max_tokens":
        logger.warning("OpEd generation hit max_tokens — output may be truncated. Consider raising max_tokens.")
    return final_message.content[0].text.strip()


BANNED_PATTERNS = [
    r"\bmask(?:s|ed|ing)?\b", r"\bparadox", r"remains to be seen", r"time will tell",
    r"none of this means", r"make no mistake", r"everyone knows", r"at a crossroads",
    r"wake-up call", r"other columnists?", r"\bmy column\b", r"\bthis column\b",
    r"\bthe question (?:that defines|only)",
]


def oped_problems(piece: str) -> list[str]:
    """Mechanical checks on a draft column; each problem is an instruction for revise_oped()."""
    problems = []
    words = len(piece.split())
    if words > HARD_MAX_WORDS:
        problems.append(
            f"It is {words} words. Cut it to between 560 and 640 words (count them) by removing secondary "
            "figures, repeated points and any sentence that does not advance the thesis."
        )
    for pat in BANNED_PATTERNS:
        for m in re.finditer(pat, piece, re.IGNORECASE):
            start = piece.rfind(".", 0, m.start()) + 1
            end = piece.find(".", m.end())
            sentence = piece[start:end + 1 if end != -1 else len(piece)].strip()
            problems.append(f"Rewrite this sentence without the phrase \"{m.group(0)}\": {sentence}")
    last = piece.strip().split("\n")[-1].strip()
    if last.endswith("?"):
        problems.append("The last sentence is a question. End with a statement that commits.")
    return problems


REVISE_PROMPT = """Revise the opinion column below to fix these problems:

{problems}

Keep the thesis in the first two sentences, the paragraph that answers the strongest objection, and the committed ending. Change nothing else. Do not add any new fact, figure or claim, and do not change any figure that stays.

Return ONLY the revised column, with no note, title or "---" lines.

COLUMN:
"""


def revise_oped(piece: str, problems: list[str]) -> str:
    import anthropic
    from dotenv import load_dotenv

    load_dotenv()
    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    response = client.messages.create(
        model=MODEL,
        max_tokens=2048,
        messages=[{"role": "user", "content": REVISE_PROMPT.format(problems="\n".join(f"- {p}" for p in problems)) + piece}],
    )
    return response.content[0].text.strip()


def generate_headline(piece: str) -> str:
    import anthropic
    from dotenv import load_dotenv

    load_dotenv()
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise EnvironmentError("ANTHROPIC_API_KEY is not set. Add it to your .env file.")

    client = anthropic.Anthropic(api_key=api_key)
    response = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=50,
        messages=[{
            "role": "user",
            "content": (
                "Write a headline (max 12 words) that states the central argument of "
                "the opinion column below as a claim, with an active verb, the way a "
                "newspaper op-ed headline does — e.g. 'Chile Should Cut Rates Now, Not "
                "in March'. Title Case, no final period. It must not claim more than the "
                "column argues: use the column's own recommendation, in its own terms. Name the country or institution. No questions, no colons "
                "used to split a topic from a teaser, and never the words 'masks', "
                "'paradox', 'cannot hide' or 'reveals'.\n\n"
                "Return ONLY the final headline, nothing else.\n\n" + piece
            ),
        }],
    )
    return response.content[0].text.strip().strip('"').rstrip(".")


def strip_planning_note(piece: str) -> str:
    """Remove a story-selection note Sonnet sometimes writes before the column.

    The leak always takes the same shape: a short note, then a "---" line, then
    the column. A stylistic "---" divider inside a column comes much later, so
    only a lead-in under 30% of the piece's words is treated as a note.
    """
    parts = re.split(r"\n\s*---\s*\n", piece.strip(), maxsplit=1)
    if len(parts) == 2:
        lead, rest = parts
        if len(lead.split()) < 0.3 * len(piece.split()):
            logger.warning(f"Stripped a {len(lead.split())}-word planning note from the OpEd output: {lead[:120]!r}")
            return rest.strip()
    return piece.strip()


def save_oped(persona: Persona, day: date, headline: str, piece: str, out_dir: str | None = None) -> str:
    piece = strip_planning_note(piece)
    out_dir = out_dir or OPED_OUTPUT_DIR
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"{persona.slug}_{day.isoformat()}.md")
    metadata = (
        f"> PERSONA: {persona.name}\n"
        f"> LENS: {persona.lens_short}\n"
        f"> TITLE: {headline}\n"
        f"> DATE: {day.isoformat()}\n"
    )
    # Deterministic, code-appended disclosure — not left to Sonnet to include or phrase.
    bio_block = f"\n---\n\n*{persona.bio}*\n"
    with open(path, "w", encoding="utf-8") as f:
        f.write(metadata + "\n" + piece + "\n" + bio_block)
    return path


def run(date_arg: str | None, dry_run: bool, lookback_days: int, force: bool, persona_slug: str | None = None, output_dir: str | None = None) -> None:
    day = date.fromisoformat(date_arg) if date_arg else date.today()

    if not is_oped_day(day):
        raise ValueError(
            f"{day.isoformat()} ({day.strftime('%A')}) is not an OpEd day — "
            "OpEd pieces publish Monday, Tuesday, Thursday, and Friday only."
        )

    if persona_slug is not None:
        if persona_slug not in PERSONAS_BY_SLUG:
            raise ValueError(
                f"Unknown persona slug {persona_slug!r} — expected one of {sorted(PERSONAS_BY_SLUG)}"
            )
        persona = PERSONAS_BY_SLUG[persona_slug]
        logger.info(f"--persona override: forcing columnist {persona.name} (rotation would assign {persona_for_date(day).name})")
    else:
        persona = persona_for_date(day)

    logger.info(f"=== OpEd for {day.isoformat()} ({day.strftime('%A')}) — columnist: {persona.name} ===")

    existing_path = os.path.join(output_dir or OPED_OUTPUT_DIR, f"{persona.slug}_{day.isoformat()}.md")
    if not dry_run and os.path.exists(existing_path) and not force:
        raise FileExistsError(
            f"{existing_path} already exists — pass --force to regenerate and overwrite it."
        )

    digests = gather_recent_digests(day, lookback_days)
    if not digests:
        raise RuntimeError(
            f"No digest material found in the {lookback_days} days ending {day.isoformat()} — aborting"
        )

    recent_countries = get_recent_country_streak(day, extra_dir=output_dir)
    # Never the same country as either of the two previous columns.
    avoid_countries = list(dict.fromkeys(recent_countries[:2]))
    if avoid_countries:
        logger.info(f"Previous two columns were about {avoid_countries} — this one must be about another country")

    prompt = build_prompt(persona, digests, avoid_countries)

    if dry_run:
        print(f"=== DRY RUN — OpEd for {day.isoformat()} ({day.strftime('%A')}) ===\n")
        print(f"Columnist:  {persona.name}")
        print(f"Lens:       {persona.lens_short}")
        print(f"Slug:       {persona.slug}")
        if persona_slug is not None:
            print(f"Rotation index: {_count_oped_days_before(day) % len(PERSONAS)} (of {len(PERSONAS)}) — OVERRIDDEN via --persona, would normally be {persona_for_date(day).name}")
        else:
            print(f"Rotation index: {_count_oped_days_before(day) % len(PERSONAS)} (of {len(PERSONAS)})")
        print(f"\nGrounding material: {len(digests)} digest(s) from {lookback_days}-day lookback")
        for d in digests:
            print(f"  - [{d['country']}] {d['date']}: {d['title']}")
        print(f"\nRecent country streak (newest first, up to 10): {recent_countries}")
        print(f"Countries to avoid this run: {avoid_countries}")
        print(f"\nWould save to: {os.path.join(OPED_OUTPUT_DIR, f'{persona.slug}_{day.isoformat()}.md')}")
        print("\n--- FULL PROMPT ---\n")
        print(prompt)
        print("\nDry run — Sonnet API not called, no file saved.")
        return

    logger.info("Generating OpEd piece via Claude Sonnet…")
    piece = strip_planning_note(generate_oped(prompt))
    problems = oped_problems(piece)
    if problems:
        logger.info(f"Revising the column for {len(problems)} problem(s): {problems}")
        piece = strip_planning_note(revise_oped(piece, problems))
        remaining = oped_problems(piece)
        if remaining:
            logger.warning(f"Problems left after revision: {remaining}")

    logger.info("Generating headline via Claude Haiku…")
    headline = generate_headline(piece)

    path = save_oped(persona, day, headline, piece, out_dir=output_dir)
    logger.info(f"OpEd piece saved to {path}")

    word_count = len(piece.split())
    inferred_country = infer_primary_country(piece)
    print(piece)
    print("\n=== SUMMARY ===")
    print(f"Columnist: {persona.name} ({persona.lens_short})")
    print(f"Headline: {headline}")
    print(f"Word count: {word_count}")
    print(f"Inferred subject country: {inferred_country or 'unclear'}")
    if not (TARGET_MIN_WORDS <= word_count <= HARD_MAX_WORDS):
        logger.warning(f"Word count {word_count} is outside the target {TARGET_MIN_WORDS}-{TARGET_MAX_WORDS} range.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate the Mercosur OpEd piece for 24EcoNews's Opinion section.")
    parser.add_argument("--date", default=None, help="Publication date (YYYY-MM-DD), must be Mon/Tue/Thu/Fri; defaults to today")
    parser.add_argument("--lookback-days", type=int, default=5, help="How many days of digests to use as grounding material (default 5)")
    parser.add_argument("--dry-run", action="store_true", help="Show persona selection and prompt without calling the API or saving")
    parser.add_argument("--force", action="store_true", help="Overwrite an existing OpEd file for this persona/date instead of erroring")
    parser.add_argument("--persona", default=None, choices=sorted(PERSONAS_BY_SLUG), help="TESTING ONLY: override the rotation and force a specific persona by slug")
    parser.add_argument("--output-dir", default=None, help="TESTING ONLY: write the column to this folder instead of digests/opinion/")
    args = parser.parse_args()

    try:
        run(args.date, args.dry_run, args.lookback_days, args.force, args.persona, args.output_dir)
    except Exception as exc:
        logger.error(f"OpEd generation failed: {exc}")
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
