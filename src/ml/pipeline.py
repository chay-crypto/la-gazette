"""Point d'entrée pour l'orchestration (Prefect) : vecteurs déjà calculés -> thèmes + métriques.

vecteurs = vectoriser_articles(articles_sans_cache, configuration)   # cache géré côté stockage
resultat = produire_themes(articles, embeddings, configuration)
resultat["affectations"]  -> articles_themes   (cluster_id -1 = bruit)
resultat["themes"]        -> themes
resultat["metriques"]     -> runs.metriques
"""

from __future__ import annotations

import time
from collections.abc import Sequence

import numpy as np

from src.ml.clustering import regrouper_articles
from src.ml.metriques import calculer_metriques
from src.ml.nommage import nommer_themes


def produire_themes(
    articles: Sequence[dict],
    embeddings: np.ndarray,
    configuration: dict,
    algorithme: str | None = None,
) -> dict:
    debut = time.perf_counter()
    affectations = regrouper_articles(articles, embeddings, configuration, algorithme)
    themes = nommer_themes(articles, affectations, configuration)
    metriques = calculer_metriques(
        affectations, embeddings, time.perf_counter() - debut
    )
    return {"affectations": affectations, "themes": themes, "metriques": metriques}
