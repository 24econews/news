"""Preview a digest written directly in English, without publishing anything.

Fetches today's feeds for one country, runs the relevance filter and the
(English) digest builder, and writes the result to /tmp/preview_<country>.md.
Does NOT touch the article database, the digests/ folder, git, or Bluesky.
Costs one country's worth of Claude calls (Haiku filter + one Sonnet digest).

Usage: python3.11 scripts/preview_english_digest.py --country chile
"""

import argparse
import os
import sys
from datetime import date

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)
sys.path.insert(0, os.path.join(REPO_ROOT, "scheduler"))

import anthropic
from dotenv import load_dotenv

from daily_pipeline import COUNTRY_SETTINGS, load_config
from ingestion.rss_fetcher import fetch_all_feeds
from processing.relevance_filter import filter_articles
from generation.digest_builder import build_narrative_digest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--country", required=True, choices=sorted(COUNTRY_SETTINGS))
    args = parser.parse_args()

    load_dotenv(os.path.join(REPO_ROOT, ".env"))
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    settings = COUNTRY_SETTINGS[args.country]
    config = load_config(settings["config_file"])

    articles = fetch_all_feeds(config)
    kwargs = {"system_prompt": settings["relevance_prompt"]} if settings["relevance_prompt"] else {}
    relevant = filter_articles(articles, client, **kwargs)
    print(f"{args.country}: {len(relevant)}/{len(articles)} relevant articles")

    digest = build_narrative_digest(relevant, date.today(), country=args.country, client=client)
    out = f"/tmp/preview_{args.country}.md"
    with open(out, "w", encoding="utf-8") as f:
        f.write(digest)
    print(f"Preview written to {out} ({len(digest.split())} words)")


if __name__ == "__main__":
    main()
