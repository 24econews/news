"""Write the French version of the day's opinion column(s).

Starts on START_DATE (Monday 4 January 2027); before that it does nothing.
For each regular column dated today (special-edition pieces are skipped),
Sonnet writes digests/opinion/<persona>_<date>.fr.md: same structure and
figures, French prose. The columnist's lens and the bio line are fixed
French strings, not translated each time.

Never blocks the run: a column whose French version fails the paragraph or
figure check is retried once, then skipped with a warning.

Usage:
    python generation/french_oped.py --date 2027-01-04
    python generation/french_oped.py --date 2026-12-15 --force --preview   # test before the start date
"""

import argparse
import glob
import json
import logging
import os
import re
import sys
from datetime import date

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, REPO_ROOT)

from generation.french_digest import call_sonnet, changed_figures  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("french_oped")

START_DATE = date(2027, 1, 4)
OPED_DIR = os.path.join(REPO_ROOT, "digests", "opinion")
SPECIAL_DIR = os.path.join(REPO_ROOT, "digests", "special")

FRENCH_LENSES = {
    "Market-liberal / fiscal conservative": "Libéral / orthodoxie budgétaire",
    "Social-democratic / pro-redistribution": "Social-démocrate / redistribution",
    "Centrist institutionalist / technocrat": "Centriste institutionnaliste / technocrate",
    "Regional sovereigntist": "Souverainiste régionale",
    "Geopolitical realist": "Réaliste géopolitique",
    "Agribusiness specialist / pragmatic": "Spécialiste de l'agro-industrie / pragmatique",
    "Techno-optimist / critical of hype": "Techno-optimiste / critique de l'emballement",
    "Commodities / resource economics": "Matières premières / économie des ressources",
}

PROMPT = """Tu es un éditorialiste économique francophone de haut niveau. Voici une tribune de {persona} ({lens}), publiée en anglais par 24EcoNews. Écris-en la version française, publiée sous la même signature.

- Écris un français naturel, vif et argumenté, comme une tribune des Echos ou du Monde : garde le ton, la conviction et le style de l'auteur — pas une traduction mot à mot.
- Ne change aucun fait : chaque chiffre, date, pourcentage, nom et citation reste exactement le même ; seule la typographie change (virgule décimale, espace pour les milliers, espace avant « % : ; ? ! », « billion » anglais = « milliard »). Garde les codes de devise (US$, R$, ARS…).
- Sigles à la française (FMI, PIB, BCE, OCDE, BID, Banque mondiale) ; garde les sigles locaux (BCRA, BCB, RIGI…).
- Citations entre guillemets français « », traduites fidèlement.
- Même nombre de paragraphes, dans le même ordre, séparés par une ligne vide. Pas de titre ni de signature dans le texte.

Réponds exactement sous cette forme :
TITRE: <titre français, majuscule initiale seulement>

<les paragraphes>

TITRE ANGLAIS : {title}

TEXTE ANGLAIS :
{body}"""


def special_edition_files() -> set[str]:
    names = set()
    for path in glob.glob(os.path.join(SPECIAL_DIR, "*.json")):
        try:
            with open(path, encoding="utf-8") as f:
                names.update(os.path.basename(p["path"]) for p in json.load(f).get("pieces", []))
        except Exception:
            continue
    return names


def parse(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        content = f.read()
    meta = dict(re.findall(r"^>\s*([A-Z_]+):\s*(.+)$", content, re.MULTILINE))
    lines = content.split("\n")
    i = 0
    while i < len(lines) and lines[i].startswith(">"):
        i += 1
    body = "\n".join(lines[i:]).rsplit("\n---\n", 1)[0].strip()
    return {"persona": meta.get("PERSONA", "").strip(), "lens": meta.get("LENS", "").strip(),
            "title": meta.get("TITLE", "").strip(), "body": body}


def paragraphs(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]


def problems(en_body: str, fr: str) -> list[str]:
    m = re.match(r"^TITRE:\s*(.+)\n", fr)
    if not m:
        return ["missing 'TITRE:' first line"]
    fr_body = fr[m.end():].strip()
    issues = []
    if len(paragraphs(fr_body)) != len(paragraphs(en_body)):
        issues.append(f"{len(paragraphs(fr_body))} paragraphs instead of {len(paragraphs(en_body))}")
    ratio = len(fr_body) / max(len(en_body), 1)
    if not 0.9 <= ratio <= 1.5:
        issues.append(f"length ratio {ratio:.2f} is outside 0.9–1.5")
    bad = changed_figures(en_body, fr_body)
    if bad:
        issues.append(f"figures not in the English version: {', '.join(bad[:10])}")
    return issues


def build(path: str, day: date) -> str | None:
    col = parse(path)
    lens_fr = FRENCH_LENSES.get(col["lens"], col["lens"])
    prompt = PROMPT.format(persona=col["persona"], lens=lens_fr, title=col["title"], body=col["body"])
    fr = call_sonnet(prompt)
    issues = problems(col["body"], fr)
    if issues:
        logger.warning(f"[{os.path.basename(path)}] French draft has problems, retrying once: {issues}")
        fr = call_sonnet(prompt + "\n\nUN PREMIER ESSAI A ÉCHOUÉ POUR CES RAISONS — corrige-les :\n- " + "\n- ".join(issues))
        issues = problems(col["body"], fr)
        if issues:
            logger.error(f"[{os.path.basename(path)}] French version skipped: {issues}")
            return None
    m = re.match(r"^TITRE:\s*(.+)\n", fr)
    title_fr, body_fr = m.group(1).strip(), fr[m.end():].strip()
    bio = (f"*{col['persona']} fait partie des huit chroniqueurs réguliers de 24EcoNews, "
           "chacun représentant une perspective éditoriale distincte sur l'économie de la région.*")
    return (f"> PERSONA: {col['persona']}\n> LENS: {lens_fr}\n> TITLE: {title_fr}\n> DATE: {day.isoformat()}\n\n"
            f"{body_fr}\n\n---\n\n{bio}\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--date", default=None)
    parser.add_argument("--force", action="store_true", help="ignore the start date and overwrite an existing .fr.md")
    parser.add_argument("--preview", action="store_true", help="print instead of saving")
    args = parser.parse_args()
    day = date.fromisoformat(args.date) if args.date else date.today()

    if day < START_DATE and not args.force:
        logger.info(f"French columns start on {START_DATE} — nothing to do for {day}.")
        return

    special = special_edition_files()
    columns = [p for p in sorted(glob.glob(os.path.join(OPED_DIR, f"*_{day.isoformat()}.md")))
               if os.path.basename(p) not in special]
    if not columns:
        logger.info(f"No regular column dated {day}.")
        return
    for path in columns:
        fr_path = path[:-3] + ".fr.md"
        if os.path.exists(fr_path) and not (args.force or args.preview):
            logger.info(f"{os.path.basename(fr_path)} already exists — skipping")
            continue
        try:
            fr = build(path, day)
        except Exception as exc:  # never block the daily run
            logger.error(f"[{os.path.basename(path)}] French version failed: {exc}")
            continue
        if fr is None:
            continue
        if args.preview:
            print(fr)
        else:
            with open(fr_path, "w", encoding="utf-8") as f:
                f.write(fr)
            logger.info(f"Wrote {os.path.relpath(fr_path, REPO_ROOT)}")


if __name__ == "__main__":
    main()
