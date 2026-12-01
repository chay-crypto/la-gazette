"""Lance un nettoyage à la main : python -m src.nettoyage

Lit articles_bruts/, applique la normalisation et les règles, écrit le rapport dans
rapports/qualite-AAAA-MM-JJ.md et affiche les contrôles. En production, c'est
l'orchestrateur qui appelle nettoyer() et écrit dans PostgreSQL.
"""

import json
import os
import sys

from src.nettoyage.nettoyage import (
    charger_articles_bruts,
    controler,
    ecrire_rapport,
    nettoyer,
)


def main() -> int:
    resultat = nettoyer(charger_articles_bruts())
    controles = controler(resultat["propres"], resultat["rapport"])
    chemin = ecrire_rapport(
        resultat["rapport"], controles, os.environ.get("RAPPORTS_DIR", "rapports")
    )
    resume = {
        k: resultat["rapport"][k]
        for k in ("entrees", "gardes", "rejetes", "taux_rejet")
    }
    print(
        json.dumps(
            {"etape": "nettoyage", **resume, "rapport": str(chemin)}, ensure_ascii=False
        )
    )
    for c in controles:
        print(json.dumps({"etape": "controle", **c}, ensure_ascii=False))
    return 0 if all(c["ok"] for c in controles) else 1


if __name__ == "__main__":
    sys.exit(main())
