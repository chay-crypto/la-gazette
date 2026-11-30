"""Orchestration de la collecte et gestion des echecs."""

import json
import logging
import time

from src.collecte.collecteur import collecter_et_stocker
from src.stockage.sources import (
    enregistrer_echec,
    enregistrer_reussite,
    sources_actives,
)

log = logging.getLogger(__name__)

DELAIS_BACKOFF = (2, 4)
STATUTS_REUSSITE = ("ok", "non_modifie")


def collecter_avec_backoff(source):
    bilan = collecter_et_stocker(source)

    for delai in DELAIS_BACKOFF:
        if bilan["statut"] != "erreur_transitoire":
            break

        log.warning(
            json.dumps(
                {
                    "evenement": "backoff",
                    "source": source["nom"],
                    "attente_secondes": delai,
                },
                ensure_ascii=False,
            )
        )

        time.sleep(delai)
        bilan = collecter_et_stocker(source)

    return bilan


def traiter_source(source):
    bilan = collecter_avec_backoff(source)

    if bilan["statut"] in STATUTS_REUSSITE:
        etag = bilan["etag"]
        last_modified = bilan["last_modified"]

        if bilan["statut"] == "non_modifie":
            etag = etag or source.get("etag")
            last_modified = last_modified or source.get("last_modified")

        enregistrer_reussite(
            source["nom"],
            etag,
            last_modified,
        )
    else:
        etat = enregistrer_echec(source["nom"])

        log.warning(
            json.dumps(
                {
                    "evenement": "echec_source",
                    "source": source["nom"],
                    "echecs_consecutifs": etat["echecs_consecutifs"],
                    "actif": etat["actif"],
                },
                ensure_ascii=False,
            )
        )

        if not etat["actif"]:
            log.error(
                json.dumps(
                    {
                        "evenement": "mise_en_sommeil",
                        "source": source["nom"],
                        "raison": bilan["erreur"],
                    },
                    ensure_ascii=False,
                )
            )

    return bilan


def executer_collecte():
    sources = sources_actives()
    return [traiter_source(source) for source in sources]


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    executer_collecte()
