"""Write the French edition of each country's daily digest.

Runs after the English digests are final (cross-links and Related Opinion
added). For every country with today's digest_<date>.en.md and no .fr.md
yet, Sonnet writes digest_<date>.fr.md: same structure, same figures, same
links, French prose for a French financial readership.

Machine markers the website parses stay in English (## Related Coverage,
→ See also:, ## Related Opinion, By ...); the site shows them in French.

The step never blocks the run: a country whose French version fails a
structure or figure check is retried once, then skipped with a warning.

Usage:
    python generation/french_digest.py                    # today (UTC)
    python generation/french_digest.py --date 2026-12-17  # a given day
    python generation/french_digest.py --date 2026-12-17 --country chile --force
    python generation/french_digest.py --date 2026-12-17 --country chile --preview  # print, don't save
"""

import argparse
import logging
import os
import re
import sys
from datetime import date

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, REPO_ROOT)

from publishing.briefing_fact_check import corpus_values  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("french_digest")

MODEL = "claude-sonnet-4-6"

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

FRENCH_NAMES = {
    "argentina": "Argentine", "brazil": "Brésil", "chile": "Chili", "uruguay": "Uruguay",
    "paraguay": "Paraguay", "bolivia": "Bolivie", "peru": "Pérou", "colombia": "Colombie",
}

PROMPT = """Tu es un journaliste économique francophone de haut niveau (style Les Echos, Le Monde Économie). Voici le digest économique du jour sur {country_fr}, rédigé en anglais. Écris-en la version française.

RÈGLES DE FOND
- Écris un français naturel et idiomatique pour un lectorat d'investisseurs et de décideurs, comme si l'article avait été rédigé directement en français — pas une traduction mot à mot.
- Ne change aucun fait. Chaque chiffre, date, pourcentage, nom et citation doit rester exactement le même : seule la typographie change. N'ajoute rien, ne retire rien, ne recalcule rien.
- Typographie française : virgule décimale (4,8 %), espace pour les milliers (1 036,50), espace avant « % », « : », « ; », « ? », « ! ». « billion » anglais = « milliard » ; « trillion » anglais = « billion » (mille milliards).
- Devises : garde les codes et symboles du texte anglais (R$ 17,2 milliards, US$ 1,9 milliard, CLP 1 036 pour un dollar, BRL, ARS, COP, PEN, S/).
- Sigles : utilise la forme française usuelle (IMF → FMI, GDP → PIB, ECB → BCE, OECD → OCDE, IDB → BID, World Bank → Banque mondiale). Garde les sigles locaux (BCRA, BCB, BCRP, BNDES, DANE, Copom…) et leur glose, traduite.
- Garde en l'état les noms propres (personnes, entreprises, lieux) et les termes locaux déjà en espagnol ou portugais.
- Citations : traduis fidèlement ce qui est entre guillemets, avec des guillemets français « ».
- Titres en français avec une majuscule initiale seulement (pas de Majuscule À Chaque Mot).

RÈGLES DE STRUCTURE (impératives — le site lit ces repères)
- Première ligne de ta réponse : « > TITLE: » suivi du titre en français, puis une ligne vide.
- Puis le corps du texte, paragraphe par paragraphe, dans le même ordre, sans titre ni sous-titre ajouté.
- Recopie EXACTEMENT, sans les traduire, ces lignes-repères quand elles existent : « --- », « ## Why it matters », « ## Corporate Watch », « ## Related Coverage », « ## Related Opinion ». Le site les affiche lui-même en français.
- Sous-titres d'entreprises « ### Nom (Bourse: TICKER) » : recopie-les tels quels.
- Dans « ## Related Coverage » : traduis la ligne en gras **…** et le paragraphe qui suit ; sur chaque ligne « → See also: 🇨🇱 Chile: Titre — /chemin », garde « → See also: », le drapeau et le chemin final (après « — ») exactement, et traduis seulement le nom du pays et le titre.
- Dans « ## Related Opinion » : garde le lien [Titre](url) avec l'URL inchangée et traduis le titre ; garde le début « By » de la ligne de signature et traduis le reste.
- Ne recopie pas les lignes « > IMAGE_… », le titre « # … » ni la ligne en italique *AI-generated analysis | date* : elles sont retirées ici et gérées à part.

Réponds uniquement avec le texte français.

TEXTE ANGLAIS :
{body}"""


def split_english(en: str) -> tuple[list[str], str, str]:
    """Return (image metadata lines, english TITLE, body without metadata/header/byline)."""
    lines = en.split("\n")
    meta = [ln for ln in lines if re.match(r"^> IMAGE_[A-Z_]+:", ln)]
    title_m = re.search(r"^>\s*TITLE:\s*([\s\S]+?)(?=\n\s*\n)", en, re.MULTILINE)
    title = re.sub(r"\s+", " ", title_m.group(1)).strip() if title_m else ""
    body = en
    if title_m:
        body = body.replace(title_m.group(0), "", 1)
    body = "\n".join(ln for ln in body.split("\n") if not re.match(r"^> IMAGE_[A-Z_]+:", ln))
    body = re.sub(r"^# .+$", "", body, count=1, flags=re.MULTILINE)
    body = re.sub(r"^\*AI-generated analysis \| [^*]+\*$", "", body, count=1, flags=re.MULTILINE)
    return meta, title, body.strip()


def markers(text: str) -> list[str]:
    keep = []
    for ln in text.split("\n"):
        s = ln.strip()
        if s in ("---", "## Why it matters", "## Corporate Watch", "## Related Coverage", "## Related Opinion") or s.startswith("### "):
            keep.append(s)
    return keep


def urls(text: str) -> list[str]:
    found = re.findall(r"\]\(([^)]+)\)", text)
    found += [m.strip() for m in re.findall(r"^→ See also:.* — (\S+)\s*$", text, re.MULTILINE)]
    return sorted(found)


FR_NUM_RE = re.compile(
    r"(?<![\w,])(\d{1,3}(?:[ \u00a0\u202f]\d{3})+|\d+)(?:,(\d+))?"
    r"(\s?%|\s?(?:milliards?|millions?|billions?|mille|Md|M)\b|\s?points? de base\b|\s?pb\b)?"
)
FR_SCALES = {"milliard": 1e9, "milliards": 1e9, "md": 1e9, "million": 1e6, "millions": 1e6,
             "m": 1e6, "billion": 1e12, "billions": 1e12, "mille": 1e3}


def changed_figures(en_body: str, fr_body: str) -> list[str]:
    """Figures in the French text whose value appears nowhere in the English."""
    vals = corpus_values(en_body)
    pool = vals["pct"] + vals["bps"] + vals["amount"] + vals["plain"]
    bad = []
    for m in FR_NUM_RE.finditer(re.sub(r"\]\([^)]*\)|/[a-z]+/\d{4}-\d{2}-\d{2}\S*", "", fr_body)):
        whole = re.sub(r"[ \u00a0\u202f]", "", m.group(1))
        v = float(whole + ("." + m.group(2) if m.group(2) else ""))
        unit = (m.group(3) or "").strip().lower()
        if not m.group(2) and not unit and (v < 100 or re.fullmatch(r"(19|20)\d{2}", whole)):
            continue
        scale = FR_SCALES.get(unit, 1.0)
        candidates = [v, v * scale]
        if not any(abs(c - p) <= max(abs(p) * 0.005, 1e-9) for c in candidates for p in pool):
            bad.append(m.group(0).strip())
    return bad


def problems(en_body: str, fr_text: str) -> list[str]:
    issues = []
    if not re.match(r"^>\s*TITLE:\s*\S", fr_text):
        issues.append("missing '> TITLE:' first line")
    fr_body = re.sub(r"^>\s*TITLE:.*\n", "", fr_text, count=1).strip()
    if markers(en_body) != markers(fr_body):
        issues.append(f"structure lines differ: expected {markers(en_body)}, got {markers(fr_body)}")
    if urls(en_body) != urls(fr_body):
        issues.append("links differ from the English version")
    ratio = len(fr_body) / max(len(en_body), 1)
    if not 0.9 <= ratio <= 1.5:
        issues.append(f"length ratio {ratio:.2f} is outside 0.9–1.5")
    bad = changed_figures(en_body, fr_body)
    if bad:
        issues.append(f"figures not in the English version: {', '.join(bad[:10])}")
    return issues


def call_sonnet(prompt: str) -> str:
    import anthropic
    from dotenv import load_dotenv

    load_dotenv()
    client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
    resp = client.messages.create(model=MODEL, max_tokens=8000, messages=[{"role": "user", "content": prompt}])
    if resp.stop_reason == "max_tokens":
        raise RuntimeError("hit max_tokens")
    return resp.content[0].text.strip()


def build_french(country: str, day: date, en: str) -> str | None:
    meta, _, body = split_english(en)
    prompt = PROMPT.format(country_fr=FRENCH_NAMES[country], body=body)
    fr_text = call_sonnet(prompt)
    issues = problems(body, fr_text)
    if issues:
        logger.warning(f"[{country}] French draft has problems, retrying once: {issues}")
        retry = prompt + "\n\nUN PREMIER ESSAI A ÉCHOUÉ POUR CES RAISONS — corrige-les :\n- " + "\n- ".join(issues)
        fr_text = call_sonnet(retry)
        issues = problems(body, fr_text)
        if issues:
            logger.error(f"[{country}] French version skipped: {issues}")
            return None
    title_m = re.match(r"^>\s*TITLE:\s*(.+)$", fr_text, re.MULTILINE)
    fr_title = title_m.group(1).strip()
    fr_body = re.sub(r"^>\s*TITLE:.*\n", "", fr_text, count=1).strip()
    d = day.isoformat()
    header = "\n".join(meta + [f"> TITLE: {fr_title}"])
    return (f"{header}\n\n# {FRENCH_NAMES[country]} : le pouls économique — {d}\n\n"
            f"*Analyse générée par IA | {d}*\n\n{fr_body}\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--date", default=None)
    parser.add_argument("--country", default=None, choices=sorted(COUNTRY_DIRS))
    parser.add_argument("--force", action="store_true", help="overwrite an existing .fr.md")
    parser.add_argument("--preview", action="store_true", help="print the French version instead of saving it")
    args = parser.parse_args()
    day = date.fromisoformat(args.date) if args.date else date.today()

    done, skipped = 0, 0
    for country in [args.country] if args.country else list(COUNTRY_DIRS):
        base = os.path.join(REPO_ROOT, COUNTRY_DIRS[country], f"digest_{day.isoformat()}")
        en_path, fr_path = base + ".en.md", base + ".fr.md"
        if not os.path.exists(en_path):
            logger.info(f"[{country}] No English digest for {day} — nothing to do")
            continue
        if os.path.exists(fr_path) and not (args.force or args.preview):
            logger.info(f"[{country}] French version already exists — skipping")
            continue
        try:
            with open(en_path, encoding="utf-8") as f:
                fr = build_french(country, day, f.read())
        except Exception as exc:  # never block the daily run
            logger.error(f"[{country}] French version failed: {exc}")
            fr = None
        if fr is None:
            skipped += 1
            continue
        if args.preview:
            print(fr)
        else:
            with open(fr_path, "w", encoding="utf-8") as f:
                f.write(fr)
            logger.info(f"[{country}] Wrote {os.path.relpath(fr_path, REPO_ROOT)}")
        done += 1
    logger.info(f"French digests: {done} written, {skipped} skipped")


if __name__ == "__main__":
    main()
