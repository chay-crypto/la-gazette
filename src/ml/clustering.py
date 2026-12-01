"""Regroupement des articles à partir de leurs embeddings (déjà calculés, jamais recalculés ici).

Trois algorithmes, choisis dans config/clustering.yaml :
- kmeans   : nombre de groupes fixé, pas de bruit ;
- hdbscan  : nombre de groupes trouvé seul, articles isolés classés en bruit (-1) ;
- bertopic : UMAP (réduction à 5 dimensions) + HDBSCAN, bruit (-1) ; fusion des thèmes
  proches seulement si `fusion_si_trop` est activé (désactivé : elle mélangeait des sujets).
Sortie commune : [{"article_id", "cluster_id"}], cluster_id = -1 pour le bruit.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from sklearn.cluster import HDBSCAN, KMeans

from src.ml.embeddings import texte_article

BRUIT = -1


def _kmeans(vecteurs: np.ndarray, conf: dict) -> np.ndarray:
    k = min(conf["n_clusters"], len(vecteurs))
    return KMeans(
        n_clusters=k, random_state=conf.get("random_state", 42), n_init=10
    ).fit_predict(vecteurs)


def _hdbscan(vecteurs: np.ndarray, conf: dict) -> np.ndarray:
    return HDBSCAN(
        min_cluster_size=conf["min_cluster_size"], min_samples=conf.get("min_samples")
    ).fit_predict(vecteurs)


def _bertopic(
    textes: list[str], vecteurs: np.ndarray, configuration: dict
) -> np.ndarray:
    from bertopic import BERTopic
    from umap import UMAP

    conf = configuration["bertopic"]
    umap = UMAP(**conf["umap"])
    hdbscan = HDBSCAN(
        min_cluster_size=conf["hdbscan"]["min_cluster_size"],
        min_samples=conf["hdbscan"].get("min_samples"),
    )
    modele = BERTopic(
        embedding_model=None,
        umap_model=umap,
        hdbscan_model=hdbscan,
        calculate_probabilities=False,
    )
    labels, _ = modele.fit_transform(textes, embeddings=vecteurs)
    maximum = configuration["themes"]["maximum"]
    if conf.get("fusion_si_trop", False) and len(set(labels) - {BRUIT}) > maximum:
        modele.reduce_topics(
            textes, nr_topics=maximum + 1
        )  # +1 : le groupe bruit compte
        labels = modele.topics_
    return np.asarray(labels)


def _renumeroter(labels: np.ndarray) -> np.ndarray:
    """Thèmes numérotés 0, 1, 2… par taille décroissante ; le bruit reste -1."""
    tailles = {c: int((labels == c).sum()) for c in set(labels.tolist()) - {BRUIT}}
    ordre = sorted(tailles, key=lambda c: (-tailles[c], c))
    correspondance = {ancien: nouveau for nouveau, ancien in enumerate(ordre)}
    return np.array([correspondance.get(int(c), BRUIT) for c in labels])


def regrouper_articles(
    articles: Sequence[dict],
    embeddings: np.ndarray,
    configuration: dict,
    algorithme: str | None = None,
) -> list[dict]:
    """Affecte chaque article à un thème (ou au bruit). Même ordre que `articles`."""
    algorithme = algorithme or configuration["algorithme"]
    if len(articles) != len(embeddings):
        raise ValueError("autant d'embeddings que d'articles attendus")
    if len(articles) < configuration["themes"]["articles_minimum"]:
        labels = np.full(len(articles), BRUIT)  # trop peu d'articles : pas de thème
    elif algorithme == "kmeans":
        labels = _kmeans(embeddings, configuration["kmeans"])
    elif algorithme == "hdbscan":
        labels = _hdbscan(embeddings, configuration["hdbscan"])
    elif algorithme == "bertopic":
        labels = _bertopic(
            [texte_article(a) for a in articles], embeddings, configuration
        )
    else:
        raise ValueError(f"algorithme inconnu : {algorithme}")
    labels = _renumeroter(np.asarray(labels))
    return [
        {"article_id": a["id"], "cluster_id": int(c)}
        for a, c in zip(articles, labels, strict=True)
    ]
