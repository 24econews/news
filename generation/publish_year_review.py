"""Move the approved 2026 review drafts to where the website reads them.

Run AFTER Olivier approves the drafts (they live on branch
review-2026-drafts under review/2026/drafts/):

    git checkout main
    git checkout origin/review-2026-drafts -- review/2026/drafts
    python generation/publish_year_review.py

It copies:
    review/2026/drafts/<country>.md             → digests/review/2026/<country>.md
    review/2026/drafts/columns/<slug>_<date>.md → digests/opinion/<slug>_<date>.md
and writes the special-edition manifest digests/special/review-2026.json,
so the weekly briefing and the Substack job treat the columns as a special
edition. Nothing appears on the site before REVIEW_PUBLISH_DATE (2026-12-30):
the review pages and the columns are both date-gated.
"""

import glob
import json
import os
import re
import shutil
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DRAFTS = os.path.join(REPO, "review", "2026", "drafts")
PUBLISH_DATE = "2026-12-30"


def main() -> None:
    countries = sorted(glob.glob(os.path.join(DRAFTS, "*.md")))
    countries = [p for p in countries if not os.path.basename(p).startswith("REPORT")]
    columns = sorted(glob.glob(os.path.join(DRAFTS, "columns", f"*_{PUBLISH_DATE}.md")))
    if len(countries) != 8 or len(columns) != 8:
        sys.exit(f"Expected 8 country reviews and 8 columns, found {len(countries)} and {len(columns)}")

    out_dir = os.path.join(REPO, "digests", "review", "2026")
    os.makedirs(out_dir, exist_ok=True)
    for p in countries:
        shutil.copy(p, os.path.join(out_dir, os.path.basename(p)))

    pieces = []
    for p in columns:
        dest = os.path.join(REPO, "digests", "opinion", os.path.basename(p))
        shutil.copy(p, dest)
        content = open(p, encoding="utf-8").read()
        meta = dict(re.findall(r"^>\s*([A-Z_]+):\s*(.+)$", content, re.MULTILINE))
        pieces.append({"persona": meta.get("PERSONA", ""), "title": meta.get("TITLE", ""),
                       "path": os.path.relpath(dest, REPO), "needs_human_review": False})

    manifest = {"edition": "review-2026", "publish_date": PUBLISH_DATE, "pieces": pieces}
    with open(os.path.join(REPO, "digests", "special", "review-2026.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(f"Published {len(countries)} reviews and {len(columns)} columns for {PUBLISH_DATE}.")


if __name__ == "__main__":
    main()
