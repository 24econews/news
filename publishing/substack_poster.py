"""Post a short version of the day's opinion column to Substack.

The post carries the column's title, a subtitle naming the columnist, the
opening paragraphs, and a link to the full column on 24econews.com — so
Substack sends readers to the site rather than competing with it.

Substack has no official publishing API. This uses the community library
python-substack, logged in with the account's browser session cookie
(GitHub secret SUBSTACK_COOKIES, "substack.sid=..."), so it can stop working
if Substack changes its site or the cookie expires. It never blocks the run.

Duplicate guard: a successful post writes digests/substack/<column>.posted;
a re-run skips any column that already has one.

Settings (environment):
    SUBSTACK_COOKIES          session cookie string (required)
    SUBSTACK_PUBLICATION_URL  e.g. https://24econews.substack.com (required)
    SUBSTACK_SEND_EMAIL       "true" to also email Substack subscribers (default: false — web and app only)

Usage:
    python publishing/substack_poster.py --date 2026-12-18            # post today's column
    python publishing/substack_poster.py --date 2026-12-18 --dry-run  # print the post, don't send
    python publishing/substack_poster.py --catch-up 2                  # today and the 2 previous days (Mac job)
    python publishing/substack_poster.py --check                       # log in only, post nothing

Runs on Olivier's Mac (scripts/mac/), not on GitHub: Substack's Cloudflare
protection blocks GitHub's servers. Settings come from the project's .env.
"""

import argparse
import glob
import os
import re
import sys
from datetime import date, timedelta

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, REPO_ROOT)

from generation.slugify import build_opinion_url  # noqa: E402

try:
    from dotenv import load_dotenv

    load_dotenv(os.path.join(REPO_ROOT, ".env"))
except ImportError:
    pass

OPED_DIR = os.path.join(REPO_ROOT, "digests", "opinion")
MARKER_DIR = os.path.join(REPO_ROOT, "digests", "substack")
SPECIAL_DIR = os.path.join(REPO_ROOT, "digests", "special")
SITE = "https://www.24econews.com"
TEASER_PARAGRAPHS = 3
TEASER_MAX_WORDS = 260


def special_edition_files() -> set[str]:
    import json

    names = set()
    for path in glob.glob(os.path.join(SPECIAL_DIR, "*.json")):
        try:
            with open(path, encoding="utf-8") as f:
                for piece in json.load(f).get("pieces", []):
                    names.add(os.path.basename(piece["path"]))
        except Exception:
            continue
    return names


def parse_column(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        content = f.read()
    meta = dict(re.findall(r"^>\s*([A-Z_]+):\s*(.+)$", content, re.MULTILINE))
    lines = content.split("\n")
    i = 0
    while i < len(lines) and lines[i].startswith(">"):
        i += 1
    body = "\n".join(lines[i:]).rsplit("\n---\n", 1)[0]  # drop the bio block
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip() and p.strip() != "---"]
    return {
        "persona": meta.get("PERSONA", "").strip(),
        "lens": meta.get("LENS", "").strip(),
        "title": meta.get("TITLE", "").strip(),
        "paragraphs": paragraphs,
    }


def build_post(col: dict, slug: str, day: date) -> dict:
    teaser, words = [], 0
    for p in col["paragraphs"]:
        if len(teaser) >= TEASER_PARAGRAPHS or (teaser and words + len(p.split()) > TEASER_MAX_WORDS):
            break
        teaser.append(p)
        words += len(p.split())
    url = f"{SITE}{build_opinion_url(slug, day.isoformat(), col['title'])}?utm_source=substack&utm_medium=post&utm_campaign=opinion"
    markdown = "\n\n".join(teaser + [f"**[Read the full column on 24EcoNews →]({url})**"])
    return {
        "title": col["title"],
        "subtitle": f"{col['persona']} — {col['lens']}",
        "markdown": markdown,
        "url": url,
    }


def wait_for_network(host: str = "substack.com", tries: int = 18, pause: int = 10) -> bool:
    """A Mac that just woke up may run the job before Wi-Fi is back: wait up
    to three minutes for the network before giving up."""
    import socket
    import time

    for attempt in range(tries):
        try:
            socket.getaddrinfo(host, 443)
            return True
        except OSError:
            if attempt == 0:
                print(f"[substack] No network yet — waiting up to {tries * pause}s for it.")
            time.sleep(pause)
    return False


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--date", default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--check", action="store_true", help="log in and report the account; post nothing")
    parser.add_argument("--catch-up", type=int, default=0, metavar="N",
                        help="also post unposted columns from the N previous days (for a Mac that was asleep)")
    args = parser.parse_args()
    day = date.fromisoformat(args.date) if args.date else date.today()
    days = [day - timedelta(days=n) for n in range(args.catch_up, -1, -1)]

    if args.check:
        from substack import Api

        missing = [k for k in ("SUBSTACK_COOKIES", "SUBSTACK_PUBLICATION_URL") if not os.getenv(k, "").strip()]
        if missing:
            sys.exit(f"[substack] Missing secret(s): {', '.join(missing)}")
        api = Api(cookies_string=os.environ["SUBSTACK_COOKIES"].strip(),
                  publication_url=os.environ["SUBSTACK_PUBLICATION_URL"].strip())
        profile = api.get_user_profile()
        drafts = api.get_drafts(limit=1)
        print(f"[substack] Logged in as {profile.get('name')!r}; publication reachable "
              f"({len(drafts) if isinstance(drafts, list) else 'ok'} draft(s) listed). "
              f"Email to subscribers: {os.getenv('SUBSTACK_SEND_EMAIL', 'false')}")
        return

    special = special_edition_files()
    columns = [
        c for d in days for c in sorted(glob.glob(os.path.join(OPED_DIR, f"*_{d.isoformat()}.md")))
        if os.path.basename(c) not in special
    ]
    if not columns:
        print(f"[substack] No regular opinion column dated {days[0]} to {day} — nothing to post.")
        return

    cookies = os.getenv("SUBSTACK_COOKIES", "").strip()
    pub_url = os.getenv("SUBSTACK_PUBLICATION_URL", "").strip()
    send_email = os.getenv("SUBSTACK_SEND_EMAIL", "false").strip().lower() == "true"
    if not args.dry_run and not (cookies and pub_url):
        print("[substack] SUBSTACK_COOKIES / SUBSTACK_PUBLICATION_URL not set — skipping.")
        return

    api = None
    for path in columns:
        name = os.path.basename(path)[:-3]
        slug, col_date = name.rsplit("_", 1)
        col_day = date.fromisoformat(col_date)
        marker = os.path.join(MARKER_DIR, f"{name}.posted")
        if os.path.exists(marker) and not args.dry_run:
            print(f"[substack] {name} already posted — skipping.")
            continue

        post = build_post(parse_column(path), slug, col_day)
        if args.dry_run:
            print(f"TITLE: {post['title']}\nSUBTITLE: {post['subtitle']}\n\n{post['markdown']}\n")
            continue

        if api is None:
            if not wait_for_network():
                sys.exit("[substack] Still no network after waiting — will retry at the next scheduled run.")
            from substack import Api

            api = Api(cookies_string=cookies, publication_url=pub_url)
        result = api.create_draft_from_markdown(
            title=post["title"],
            subtitle=post["subtitle"],
            markdown=post["markdown"],
            tags=["Opinion"],
            prepublish=True,
            publish=True,
            send=send_email,
        )
        draft_id = (result.get("draft") or {}).get("id")
        os.makedirs(MARKER_DIR, exist_ok=True)
        with open(marker, "w", encoding="utf-8") as f:
            f.write(f"posted {date.today().isoformat()} draft_id={draft_id} emailed={send_email}\n")
        print(f"[substack] Published {name} (post {draft_id}, emailed={send_email})")


if __name__ == "__main__":
    main()
