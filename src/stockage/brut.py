"""Stockage brut : un fichier JSON par article dans articles_bruts/.

Arborescence : <ARTICLES_BRUTS_DIR>/<source>/<id>.json
L'id est calculé sur (source, lien) : un article déjà écrit n'est jamais réécrit.
"""

from __future__ import annotations

import json
import os
import re
import unicodedata
from pathlib import Path

# Dans Docker, data/ est un volume persistant : articles_bruts/ y survit aux conteneurs.
DOSSIER_PAR_DEFAUT = os.environ.get("ARTICLES_BRUTS_DIR", "data/articles_bruts")


def slug(nom: str) -> str:
    """« L'Est Républicain » -> « l-est-republicain » (nom de dossier sûr)."""
    nom = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", nom.lower()).strip("-")


def chemin_article(article: dict, base: str | Path = DOSSIER_PAR_DEFAUT) -> Path:
    return Path(base) / slug(article["source"]) / f"{article['id']}.json"


def ecrire_articles(
    articles: list[dict], base: str | Path = DOSSIER_PAR_DEFAUT
) -> dict:
    """Écrit les articles nouveaux et ignore ceux déjà présents.

    Renvoie les compteurs {"ecrits": n, "ignores": n}.
    """
    ecrits = ignores = 0
    for article in articles:
        chemin = chemin_article(article, base)
        if chemin.exists():
            ignores += 1
            continue
        chemin.parent.mkdir(parents=True, exist_ok=True)
        provisoire = chemin.with_suffix(".tmp")
        provisoire.write_text(
            json.dumps(article, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        # écriture atomique : jamais de fichier à moitié écrit
        provisoire.replace(chemin)
        ecrits += 1
    return {"ecrits": ecrits, "ignores": ignores}


def compter_articles(base: str | Path = DOSSIER_PAR_DEFAUT) -> dict[str, int]:
    """Nombre d'articles stockés par source (utile pour le bilan de la séance)."""
    base = Path(base)
    if not base.exists():
        return {}
    return {
        d.name: len(list(d.glob("*.json")))
        for d in sorted(base.iterdir())
        if d.is_dir()
    }
