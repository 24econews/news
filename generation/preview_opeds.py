"""Preview columns under the current prompt without publishing anything.

For each persona:date pair, writes a new column to a scratch folder, then
prints it next to the published original's headline and length, with the
figure check run against the same digests. Nothing goes in digests/opinion/.

    python generation/preview_opeds.py --out /tmp/oped_preview \
        ricardo-almeida:2026-12-21 camila-duarte:2026-12-22
"""

import argparse
import os
import sys
from datetime import date, timedelta

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, REPO_ROOT)

from generation.oped_builder import OPED_OUTPUT_DIR, _strip_oped_body, run  # noqa: E402
from publishing.briefing_fact_check import find_unverified  # noqa: E402
from publishing.weekly_briefing import COUNTRY_ORDER, digest_path  # noqa: E402


def title_of(path: str) -> str:
    for line in open(path, encoding="utf-8"):
        if line.startswith("> TITLE:"):
            return line.split(":", 1)[1].strip()
    return "?"


def corpus_for(day: date, lookback: int = 5) -> str:
    parts = []
    for country in COUNTRY_ORDER:
        for i in range(lookback):
            p = digest_path(country, day - timedelta(days=i))
            if os.path.exists(p):
                parts.append(open(p, encoding="utf-8").read())
    return "\n".join(parts)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/tmp/oped_preview")
    ap.add_argument("pairs", nargs="+", help="persona-slug:YYYY-MM-DD")
    args = ap.parse_args()

    report = []
    for pair in args.pairs:
        slug, d = pair.split(":")
        day = date.fromisoformat(d)
        run(d, False, 5, True, slug, args.out)
        new_path = os.path.join(args.out, f"{slug}_{d}.md")
        new_body = _strip_oped_body(open(new_path, encoding="utf-8").read())
        orig_path = os.path.join(OPED_OUTPUT_DIR, f"{slug}_{d}.md")
        issues = find_unverified(new_body, corpus_for(day), ref_year=day.year)
        block = [f"\n\n######## {slug} — {d}"]
        if os.path.exists(orig_path):
            orig_body = _strip_oped_body(open(orig_path, encoding="utf-8").read())
            block.append(f"ORIGINAL: {title_of(orig_path)} ({len(orig_body.split())} words)")
        block.append(f"NEW:      {title_of(new_path)} ({len(new_body.split())} words)")
        block.append(f"Unverified figures: {issues or 'none'}")
        block.append("")
        block.append(new_body)
        report.append("\n".join(block))

    out = "\n".join(report)
    print(out)
    with open(os.path.join(args.out, "REPORT.md"), "w", encoding="utf-8") as f:
        f.write(out)


if __name__ == "__main__":
    main()
