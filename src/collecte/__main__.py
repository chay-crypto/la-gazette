"""Lance une collecte complète : python -m src.collecte"""

import json
import logging
import sys

from src.collecte.rss import charger_sources, collecter_tout
from src.stockage.brut import sauver_brut

logging.basicConfig(level=logging.INFO, format="%(message)s", stream=sys.stdout)
log = logging.getLogger("collecte")


def main() -> int:
    sources = charger_sources("sources.csv")
    resultats = collecter_tout(sources)
    fichiers = sauver_brut(resultats)
    for r in resultats:
        log.info(
            json.dumps(
                {
                    "etape": "collecte",
                    "source": r["source"],
                    "statut_http": r["statut_http"],
                    "nb_articles": len(r["articles"]),
                    "erreur": r["erreur"],
                },
                ensure_ascii=False,
            )
        )
    en_echec = sum(1 for r in resultats if r["erreur"])
    log.info(
        json.dumps(
            {
                "etape": "collecte",
                "sources": len(resultats),
                "en_echec": en_echec,
                "dossier": str(fichiers[0].parent) if fichiers else None,
            },
            ensure_ascii=False,
        )
    )
    return 0 if en_echec < len(resultats) else 1  # échec seulement si tout a échoué


if __name__ == "__main__":
    sys.exit(main())
