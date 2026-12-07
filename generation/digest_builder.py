"""Build the daily Bloomberg-style narrative digest using Claude."""

import logging
from datetime import date
from typing import List

import anthropic

from ingestion.rss_fetcher import Article

logger = logging.getLogger(__name__)

_TITLES = {
    "argentina": "Argentina: The Economic Pulse",
    "brazil": "Brazil: The Economic Pulse",
    "chile": "Chile: The Economic Pulse",
    "uruguay": "Uruguay: The Economic Pulse",
    "paraguay": "Paraguay: The Economic Pulse",
    "bolivia": "Bolivia: The Economic Pulse",
    "peru": "Peru: The Economic Pulse",
    "colombia": "Colombia: The Economic Pulse",
}

_BYLINES = {
    "argentina": "AI-generated analysis",
    "brazil": "AI-generated analysis",
    "chile": "AI-generated analysis",
    "uruguay": "AI-generated analysis",
    "paraguay": "AI-generated analysis",
    "bolivia": "AI-generated analysis",
    "peru": "AI-generated analysis",
    "colombia": "AI-generated analysis",
}

# Language of the SOURCE articles. Digests are written directly in English
# (since 2026-12) — there is no separate translation step any more.
_LANGUAGES = {
    "argentina": "Spanish",
    "brazil": "Portuguese",
    "chile": "Spanish",
    "uruguay": "Spanish",
    "paraguay": "Spanish",
    "bolivia": "Spanish",
    "peru": "Spanish",
    "colombia": "Spanish",
}

_COUNTRY_NAMES = {
    "argentina": "Argentina",
    "brazil": "Brazil",
    "chile": "Chile",
    "uruguay": "Uruguay",
    "paraguay": "Paraguay",
    "bolivia": "Bolivia",
    "peru": "Peru",
    "colombia": "Colombia",
}

SYSTEM_PROMPT = (
    "You are a senior financial journalist writing for an audience of "
    "sophisticated investors and business executives. Your style is "
    "analytical, precise and authoritative — like Bloomberg or the "
    "Financial Times. You write in clear, confident prose. No bullet "
    "points. No headers within the article. No filler phrases."
)


def build_narrative_digest(
    articles: List[Article],
    digest_date: date,
    country: str = "argentina",
    client: anthropic.Anthropic = None,
) -> str:
    """Generate a Bloomberg-style narrative digest from filtered articles via Claude."""
    title = _TITLES.get(country, _TITLES["argentina"])
    byline = _BYLINES.get(country, _BYLINES["argentina"])
    source_language = _LANGUAGES.get(country, "Spanish")
    country_name = _COUNTRY_NAMES.get(country, country.capitalize())
    date_str = digest_date.isoformat()

    articles_text = _format_articles(articles)

    user_prompt = f"""Based on the following news articles from {country_name}, produce an economic and business report in two parts.

Today's date is {date_str}. Each article below carries a PUBLISHED date.

RECENCY RULE (critical):
- Report as news only developments from the last few days. If an article's PUBLISHED date is noticeably older than {date_str}, do not present its contents as something that is happening now — either drop it, or if it provides necessary background, frame it explicitly as past context (e.g., "in October, the central bank had...") rather than as current news.
- Whenever you cite a quarter, year, or figure (inflation rate, GDP, a deal value, etc.), label it with the year/period the source actually states (e.g., "Q3 2026 earnings," "2025 inflation of X%"). Never strip the year/quarter off a figure so it reads as if it were the latest one.
- Never present an older statement, data point, or announcement as if it were a new development today.

---
PART 1 — MAIN NARRATIVE (600-800 words, hard maximum 850 words, required):

Before writing, identify what is most newsworthy TODAY specifically — what has changed, what is surprising, what connects to global trends, or what contradicts expectations. Lead with that angle. Do not default to a standard macro-overview structure every day.

Possible angles (choose the one that fits today's news best):
- A single dominant story that overshadows everything else
- A tension or contradiction between two economic forces
- A surprising data point or market move that needs explaining
- A corporate or sector story with regional/global implications
- A policy decision and its likely ripple effects
- A longer-term trend that today's news crystallizes

Your opening sentence should immediately signal which angle you have chosen. A reader should know within one sentence what makes today's digest different from yesterday's.

- Weave the most important stories together into flowing, connected prose
- Integrate market data (exchange rates, indices, risk indicators) naturally
- Group related themes: fiscal policy, markets, trade, industry, etc.
- When significant corporate stories exist (earnings results, M&A deals, IPOs, major restructurings), weave them naturally into the narrative. If the company trades internationally, note it explicitly — e.g., "Petrobras, whose ADRs trade on the NYSE, reported quarterly earnings that..."
- End with a forward-looking paragraph on what to watch next
- Write in English. The source articles are in {source_language}: write natural, idiomatic English for an international financial readership, as if the piece had been reported in English — not a translation. Keep every figure, date and percentage exactly as the sources give it.
- Translate translatable acronyms into their standard English form (FMI → IMF, PIB → GDP, BCE → ECB). Keep country-specific institution acronyms that have no English equivalent (e.g. BCRA, BCB, BNDES, BCRP, DANE) and gloss them briefly on first mention (e.g. "the BCRA, Argentina's central bank").
- Keep proper nouns (people, companies, places) in their original form. Do not put quotation marks around a translated statement unless it is a faithful rendering of words the source actually quotes.
- Use American English spelling (labor, program, favor). Leave no untranslated {source_language} words in the prose (write "auctioned", not "licitado"). Refer to institutions by their English description where one exists (e.g. "Chile's central bank" or "the Banco Central de Chile", not a bare "the Banco Central").
- Local-currency amounts: Spanish-language sources often write local pesos with a bare "$". Never leave a bare "$" for a non-US currency — write the currency code (e.g. CLP 1,036 per dollar, ARS 1,450, COP 4,100, PEN S/ 3.75, BRL R$ 5.40). Use "US$" only for US dollars.
- Do not list articles separately — this must read as one unified piece
- Attribute key facts to their sources naturally within the text
- Do NOT insert any headlines, sub-headlines, or title lines inside the narrative body. The narrative should be flowing prose only, with no # headings, no bold title lines, and no lines that summarize the article before the body begins. Start directly with the first sentence of the narrative.
- Do not follow the same paragraph structure every day. Sometimes open with markets, sometimes with a company, sometimes with a political-economic development, sometimes with a data point. The narrative should feel like it was written by a journalist who read today's news and chose the most compelling entry point — not by a system running the same template.

---
PART 2 — CORPORATE WATCH (optional section, include only if warranted):
After the narrative, if the articles contain significant corporate news — M&A deals, earnings that materially beat or missed expectations, IPOs, major restructurings, or notable executive appointments/departures at major companies — add a "## Corporate Watch" section.

Rules for this section:
- Maximum 3 items
- Format each company as its own sub-heading, followed by 1-2 sentences maximum. Do NOT write company names as bolded text inline within a paragraph or list — each company must be a distinct, extractable unit. Example:

### Petrobras (B3: PETR4)
[1-2 sentence update]

### Casas Bahia (B3: BHIA3)
[1-2 sentence update]

- Sub-heading format: "### Company Name (Exchange: TICKER)" — list every exchange the company trades on if more than one, e.g. "### Braskem (NYSE: BAK / B3: BRKM5)"
- Tone: Bloomberg Markets brief — factual, precise, no editorializing
- Make global significance explicit in every item (international listings, cross-border deals, commodity exposure, etc.)
- Write the 1-2 sentence update in English; keep each "### Company Name (Exchange: TICKER)" sub-heading unmodified — company names and tickers are not translated
- If there are no significant corporate stories today, omit this entire section — do NOT force it

---
Articles:
{articles_text}"""

    response = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=8192,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    )
    if response.stop_reason == "max_tokens":
        logger.warning("Digest narrative generation hit max_tokens — output may be truncated. Consider raising max_tokens.")
    narrative = response.content[0].text.strip()

    headline = _generate_headline(narrative, client)
    return f"> TITLE: {headline}\n\n# {title} — {date_str}\n\n*{byline} | {date_str}*\n\n{narrative}"


def _generate_headline(narrative: str, client: anthropic.Anthropic) -> str:
    """Generate a short Bloomberg/NYT-style English headline for the narrative."""
    response = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=50,
        messages=[{
            "role": "user",
            "content": (
                "Write the headline in English, regardless of the language of the narrative "
                "below (it may be in Spanish or Portuguese). Translate any translatable acronyms "
                "into their standard English form — e.g., FMI → IMF, PIB → GDP, BCE → ECB — but "
                "keep country-specific institution acronyms that have no English equivalent as-is "
                "(e.g., BCRA, BCB, BNDES).\n\n"
                "Write a headline (max 12 words) that captures the single most important or "
                "surprising economic development described below. The headline should reflect "
                "what is genuinely new or different today — not a generic summary of ongoing "
                "conditions. Vary the style: sometimes a declarative statement, sometimes a "
                "tension or paradox, sometimes a question, sometimes a single sharp observation. "
                "Avoid starting every headline with the country name followed by a verb.\n\n"
                "Review your headline. If it follows the pattern '[Country] + [verb] + [economic "
                "theme]', rewrite it to be more specific, more surprising, or more vivid. The "
                "best headlines name something concrete, not a category.\n\n"
                "Return ONLY the final headline, nothing else.\n\n"
                + narrative
            ),
        }],
    )
    return response.content[0].text.strip()


def _format_articles(articles: List[Article]) -> str:
    parts = []
    for article in articles:
        content = article.full_summary or article.content or article.summary or ""
        parts.append(
            f"SOURCE: {article.source}\n"
            f"PUBLISHED: {article.published_at.date().isoformat()}\n"
            f"HEADLINE: {article.title}\n"
            f"CONTENT: {content[:2000]}\n"
            "---"
        )
    return "\n".join(parts)
