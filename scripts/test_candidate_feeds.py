"""Test candidate RSS feeds for new countries (no Anthropic calls, no writes).

For each candidate: HTTP/parse status, total items, items within 96h,
and the 3 newest titles. Uses the pipeline's honest User-Agent.

Usage: python3.11 scripts/test_candidate_feeds.py
"""

import sys
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

import feedparser

UA = "24EcoNewsBot/1.0 (+https://www.24econews.com/contact)"
MAX_AGE_H = 96


def gn(query: str, gl: str) -> str:
    q = query.replace(" ", "+")
    return f"https://news.google.com/rss/search?q={q}+when:2d&hl=es-419&gl={gl}&ceid={gl}:es-419"


CANDIDATES = {
    "peru": [
        ("Gestión (direct)", "https://gestion.pe/arcio/rss/category/economia/"),
        ("Gestión (GN)", gn("economia site:gestion.pe", "PE")),
        ("El Comercio (direct)", "https://elcomercio.pe/arcio/rss/category/economia/"),
        ("El Comercio (GN)", gn("economia site:elcomercio.pe", "PE")),
        ("La República PE (GN)", gn("economia site:larepublica.pe", "PE")),
        ("RPP (GN)", gn("economia site:rpp.pe", "PE")),
        ("Andina (GN)", gn("economia site:andina.pe", "PE")),
        ("Semana Económica (GN)", gn("site:semanaeconomica.com", "PE")),
        ("Perú Economía (GN)", gn("economia peru", "PE")),
    ],
    "colombia": [
        ("Portafolio (direct)", "https://www.portafolio.co/rss/economia.xml"),
        ("Portafolio (GN)", gn("economia site:portafolio.co", "CO")),
        ("La República CO (direct)", "https://www.larepublica.co/rss/economia"),
        ("La República CO (GN)", gn("economia site:larepublica.co", "CO")),
        ("Valora Analitik (direct)", "https://www.valoraanalitik.com/feed/"),
        ("Valora Analitik (GN)", gn("site:valoraanalitik.com", "CO")),
        ("El Tiempo (GN)", gn("economia site:eltiempo.com", "CO")),
        ("El Espectador (GN)", gn("economia site:elespectador.com", "CO")),
        ("Colombia Economía (GN)", gn("economia colombia", "CO")),
    ],
}


def age_hours(entry, now):
    for attr in ("published", "updated"):
        raw = getattr(entry, attr, None)
        if raw:
            try:
                return (now - parsedate_to_datetime(raw)).total_seconds() / 3600
            except Exception:
                pass
    return None


def main():
    now = datetime.now(timezone.utc)
    for country, feeds in CANDIDATES.items():
        print(f"\n=================== {country.upper()} ===================")
        for name, url in feeds:
            try:
                f = feedparser.parse(url, request_headers={"User-Agent": UA})
            except Exception as exc:
                print(f"\n{name}: ERROR {exc}")
                continue
            status = getattr(f, "status", "?")
            items = f.entries
            ages = [age_hours(e, now) for e in items]
            fresh = [e for e, a in zip(items, ages) if a is not None and a <= MAX_AGE_H]
            nodate = sum(1 for a in ages if a is None)
            print(f"\n{name}: HTTP {status} | {len(items)} items | {len(fresh)} within 96h | {nodate} undated")
            for e in fresh[:3]:
                print(f"   - {getattr(e, 'title', '')[:110]}")
    sys.stdout.flush()


if __name__ == "__main__":
    main()
