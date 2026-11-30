"""Lance une collecte complète à la main : python -m src.collecte

En attendant la table sources dans PostgreSQL, les etag / last_modified sont gardés
dans un petit fichier d'état local (data/etat_sources.json) pour que deux passages
de suite envoient bien les en-têtes conditionnels.
"""

import json
import logging
import os
import sys
from pathlib import Path

from src.collecte.collecteur import collecter_tout
from src.collecte.rss import charger_sources

logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)
logging.getLogger("httpx").setLevel(logging.WARNING)  # pas une ligne par requête HTTP

ETAT = Path(os.environ.get("ETAT_SOURCES", "data/etat_sources.json"))


def lire_etat() -> dict:
    if ETAT.exists():
        return json.loads(ETAT.read_text(encoding="utf-8"))
    return {}


def ecrire_etat(etat: dict) -> None:
    ETAT.parent.mkdir(parents=True, exist_ok=True)
    ETAT.write_text(json.dumps(etat, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> int:
    etat = lire_etat()
    sources = charger_sources("sources.csv")
    for s in sources:
        s.update(etat.get(s["nom"], {}))  # etag et last_modified du passage précédent
    bilan = collecter_tout(sources)
    for d in bilan["details"]:
        etat[d["source"]] = {"etag": d["etag"], "last_modified": d["last_modified"]}
    ecrire_etat(etat)
    return 0 if bilan["sources_en_erreur"] < bilan["sources"] else 1


if __name__ == "__main__":
    sys.exit(main())
