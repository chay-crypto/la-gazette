"""Collecteur multi-sources : collecte, stocke sans doublon, journalise et compte.

Interface avec la partie orchestration (table sources, backoff, sommeil, Prefect) :
- entrée : une source = {"nom", "type", "url_flux", "etag", "last_modified"} (champs de la table)
- sortie : `collecter_et_stocker` renvoie une ligne de bilan avec le statut, les compteurs
  et les nouveaux etag / last_modified à réenregistrer dans la table sources.
"""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from pathlib import Path

import httpx

from src.collecte.rss import OK, collecter_source
from src.stockage.brut import DOSSIER_PAR_DEFAUT, ecrire_articles

log = logging.getLogger("collecte")


def collecter_et_stocker(
    source: dict,
    base: str | Path = DOSSIER_PAR_DEFAUT,
    client: httpx.Client | None = None,
) -> dict:
    """Collecte une source, écrit ses articles nouveaux et renvoie le bilan (une ligne de log)."""
    resultat = collecter_source(source, client)
    compteurs = ecrire_articles(resultat["articles"], base)
    bilan = {
        "etape": "collecte",
        "source": resultat["source"],
        "statut": resultat["statut"],
        "statut_http": resultat["statut_http"],
        "items_recus": len(resultat["articles"]),
        "items_ecrits": compteurs["ecrits"],
        "items_ignores": compteurs["ignores"],
        "items_sans_lien": resultat["items_sans_lien"],
        "duree_ms": resultat["duree_ms"],
        "erreur": resultat["erreur"],
        "etag": resultat["etag"],
        "last_modified": resultat["last_modified"],
    }
    niveau = logging.INFO if resultat["erreur"] is None else logging.WARNING
    log.log(niveau, json.dumps(bilan, ensure_ascii=False))
    return bilan


def collecter_tout(
    sources: list[dict],
    base: str | Path = DOSSIER_PAR_DEFAUT,
    client: httpx.Client | None = None,
) -> dict:
    """Collecte les sources une par une (pas de parallélisme sur un même éditeur).

    Renvoie le bilan global avec le détail par source.
    """
    debut = datetime.now(UTC)
    details = [collecter_et_stocker(s, base, client) for s in sources]
    bilan = {
        "etape": "collecte",
        "debut": debut.isoformat(),
        "sources": len(details),
        "sources_ok": sum(1 for d in details if d["statut"] == OK),
        "sources_non_modifiees": sum(
            1 for d in details if d["statut"] == "non_modifie"
        ),
        "sources_en_erreur": sum(1 for d in details if d["erreur"]),
        "items_recus": sum(d["items_recus"] for d in details),
        "items_ecrits": sum(d["items_ecrits"] for d in details),
        "items_ignores": sum(d["items_ignores"] for d in details),
        "items_sans_lien": sum(d["items_sans_lien"] for d in details),
        "details": details,
    }
    resume = {k: v for k, v in bilan.items() if k != "details"}
    log.info(json.dumps(resume, ensure_ascii=False))
    return bilan
