"""Build the weekly NotebookLM "podcast pack" (Fridays, after the weekly briefing).

Writes digests/podcast/podcast_pack_<friday>.md, which holds:
  1. the steps to follow in NotebookLM, and the Customize prompt to paste;
  2. the source text to paste as a NotebookLM "Copied text" source: the
     week's briefing plus every opinion column published since last Friday
     (same window as the briefing's Opinion This Week section).

No API calls: this only assembles files the pipeline already wrote.

Usage:
    python publishing/podcast_pack.py                   # today's date (must be the briefing date)
    python publishing/podcast_pack.py --date 2026-12-11 # rebuild for a past Friday
"""

import argparse
import os
import re
import sys
from datetime import date, timedelta

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPT_DIR)
WEEKLY_DIR = os.path.join(REPO_ROOT, "digests", "weekly")
OPED_DIR = os.path.join(REPO_ROOT, "digests", "opinion")
PODCAST_DIR = os.path.join(REPO_ROOT, "digests", "podcast")

# Kept under 500 characters so it fits NotebookLM's Customize box.
CUSTOMIZE_PROMPT = (
    "Debate format, 15-20 minutes (never over 20), for the 24EcoNews weekly podcast. "
    "Open with the week's big picture across the 8 countries, then take each "
    "opinion column in turn: name the columnist, state their argument, and "
    "argue for and against it. Use only figures in the sources; never invent "
    "or round numbers. Say once that the hosts are AI voices. Close with what "
    "to watch next week. Audience: investors and economists. Keep it lively, "
    "with natural banter and the odd dry joke, but no hype."
)

FILENAME_RE = re.compile(r"^([a-z-]+)_(\d{4}-\d{2}-\d{2})\.md$")


def oped_parts(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        content = f.read()
    meta = dict(re.findall(r"^>\s*([A-Z_]+):\s*(.+)$", content, re.MULTILINE))
    lines = content.split("\n")
    i = 0
    while i < len(lines) and lines[i].startswith(">"):
        i += 1
    rest = "\n".join(lines[i:])
    chunks = re.split(r"\n---\n", rest)
    # Last chunk is the bio disclosure. If there are 3+ chunks, the first is a
    # note on story choice that precedes the column itself: drop it too.
    if len(chunks) >= 3:
        body = "\n---\n".join(chunks[1:-1])
    elif len(chunks) == 2:
        body = chunks[0]
    else:
        body = rest
    return {
        "persona": meta.get("PERSONA", "").strip(),
        "lens": meta.get("LENS", "").strip(),
        "title": meta.get("TITLE", "").strip(),
        "body": body.strip(),
    }


def week_opeds(friday: date) -> list[dict]:
    since = friday - timedelta(days=7)  # exclusive, same window as weekly_briefing
    pieces = []
    for fname in sorted(os.listdir(OPED_DIR)):
        m = FILENAME_RE.match(fname)
        if not m:
            continue
        d = date.fromisoformat(m.group(2))
        if since < d <= friday:
            p = oped_parts(os.path.join(OPED_DIR, fname))
            p["date"] = d
            pieces.append(p)
    pieces.sort(key=lambda p: p["date"])
    return pieces


def build(friday: date) -> str:
    briefing_path = os.path.join(WEEKLY_DIR, f"briefing_{friday.isoformat()}.md")
    if not os.path.exists(briefing_path):
        raise FileNotFoundError(f"No briefing for {friday.isoformat()}: {briefing_path}")
    with open(briefing_path, encoding="utf-8") as f:
        briefing = f.read().strip()
    # Links are noise in audio; keep the link text only.
    briefing = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", briefing)

    opeds = week_opeds(friday)
    if not opeds:
        print(f"[podcast_pack] Warning: no opinion columns found for the week ending {friday}")

    columnists = ", ".join(f"{p['persona']} ({p['lens']})" for p in opeds) or "none this week"
    out = [
        f"# 24EcoNews podcast pack — week ending {friday.strftime('%A, %B %-d, %Y')}",
        "",
        "## Steps in NotebookLM",
        "",
        "1. Create a new notebook named \"24EcoNews Weekly — " + friday.isoformat() + "\".",
        "2. Add source → Copied text → paste everything below the SOURCE TEXT line.",
        "3. Audio Overview → Customize → choose **Debate**, length **Default**, then paste the prompt below.",
        "4. Generate, listen to the whole episode, and check every figure against the briefing before publishing.",
        "5. Download the audio and publish it on Substack as a podcast episode, labelled as an AI-generated audio discussion.",
        "",
        "## Customize prompt (paste into NotebookLM)",
        "",
        "```",
        CUSTOMIZE_PROMPT,
        "```",
        "",
        f"Columnists this week: {columnists}.",
        "",
        "=============== SOURCE TEXT — copy everything below this line ===============",
        "",
        "24EcoNews is an AI-generated economic news service covering Argentina, Brazil, Chile, "
        "Uruguay, Paraguay, Bolivia, Peru and Colombia. Its opinion columnists are AI personas, "
        "each with a fixed editorial perspective.",
        "",
        "PART 1 — THE WEEKLY BRIEFING",
        "",
        briefing,
        "",
        "PART 2 — THIS WEEK'S OPINION COLUMNS",
    ]
    for p in opeds:
        out += [
            "",
            f"### {p['title']}",
            f"By {p['persona']} — {p['lens']} — published {p['date'].strftime('%A, %B %-d')}",
            "",
            p["body"],
        ]
    return "\n".join(out) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--date", default=None, help="Briefing date (YYYY-MM-DD); defaults to today (UTC)")
    args = parser.parse_args()
    friday = date.fromisoformat(args.date) if args.date else date.today()

    text = build(friday)
    os.makedirs(PODCAST_DIR, exist_ok=True)
    out_path = os.path.join(PODCAST_DIR, f"podcast_pack_{friday.isoformat()}.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(text)
    words = len(text.split())
    print(f"[podcast_pack] Wrote {out_path} ({words} words)")
    if len(CUSTOMIZE_PROMPT) > 500:
        sys.exit(f"Customize prompt is {len(CUSTOMIZE_PROMPT)} characters — over NotebookLM's limit")


if __name__ == "__main__":
    main()
