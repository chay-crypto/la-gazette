"""Stockage brut : un fichier JSON par source et par exécution.

Arborescence : data/raw/AAAA-MM-JJ/HHMMSS/<source>.json
"""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path


def slug(nom: str) -> str:
    """« L'Est Républicain » -> « l-est-republicain » (nom de fichier sûr)."""
    nom = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", nom.lower()).strip("-")


def dossier_execution(base: str | Path, quand: datetime) -> Path:
    """Dossier d'une exécution : base/AAAA-MM-JJ/HHMMSS (heure UTC)."""
    quand = quand.astimezone(timezone.utc)
    return Path(base) / quand.strftime("%Y-%m-%d") / quand.strftime("%H%M%S")


def sauver_brut(
    resultats: list[dict], base: str | Path = "data/raw", quand: datetime | None = None
) -> list[Path]:
    """Écrit un JSON par source. Renvoie la liste des fichiers écrits."""
    quand = quand or datetime.now(timezone.utc)
    dossier = dossier_execution(base, quand)
    dossier.mkdir(parents=True, exist_ok=True)
    fichiers = []
    for resultat in resultats:
        chemin = dossier / f"{slug(resultat['source'])}.json"
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump(resultat, f, ensure_ascii=False, indent=2)
        fichiers.append(chemin)
    return fichiers
