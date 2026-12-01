"""Métriques d'un regroupement, enregistrées dans chaque run."""

from __future__ import annotations

from collections.abc import Sequence
from statistics import median

import numpy as np
from sklearn.metrics import silhouette_score

from src.ml.clustering import BRUIT


def calculer_metriques(
    affectations: Sequence[dict], embeddings: np.ndarray, duree_secondes: float
) -> dict:
    """nombre_articles, nombre_themes, taille_mediane, part_bruit, silhouette, duree_secondes.

    La silhouette (de -1 à 1 : plus c'est haut, plus les thèmes sont nets et séparés) est
    calculée sans le bruit, en distance cosinus. Elle vaut None s'il y a moins de 2 thèmes
    ou si chaque article est seul dans son thème (calcul impossible).
    """
    labels = np.array([a["cluster_id"] for a in affectations])
    n = len(labels)
    garde = labels != BRUIT
    themes = sorted(set(labels[garde].tolist()))
    tailles = [int((labels == t).sum()) for t in themes]
    silhouette = None
    if 2 <= len(themes) < int(garde.sum()):
        silhouette = round(
            float(silhouette_score(embeddings[garde], labels[garde], metric="cosine")),
            4,
        )
    return {
        "nombre_articles": n,
        "nombre_themes": len(themes),
        "taille_mediane": float(median(tailles)) if tailles else 0.0,
        "part_bruit": round(float((~garde).sum() / n), 4) if n else 0.0,
        "silhouette": silhouette,
        "duree_secondes": round(float(duree_secondes), 3),
    }
