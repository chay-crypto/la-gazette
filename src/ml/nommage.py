"""Nommage des thèmes : les mots les plus discriminants de chaque groupe (c-TF-IDF).

c-TF-IDF = on colle tous les textes d'un thème en un seul document, puis un mot pèse
lourd s'il est fréquent dans CE thème et rare dans les autres. C'est la méthode de
BERTopic, réécrite ici pour nommer les thèmes de la même façon quel que soit l'algorithme.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import CountVectorizer

from src.ml.clustering import BRUIT
from src.ml.embeddings import texte_article

# Mots vides français + mots de presse sans valeur de thème : config/mots_vides_fr.txt
FICHIER_MOTS_VIDES = (
    Path(__file__).resolve().parents[2] / "config" / "mots_vides_fr.txt"
)
MOTS_VIDES = sorted(
    ligne.strip()
    for ligne in FICHIER_MOTS_VIDES.read_text(encoding="utf-8").splitlines()
    if ligne.strip() and not ligne.startswith("#")
)


def mots_cles_par_theme(
    textes: Sequence[str], labels: Sequence[int], nombre: int = 5
) -> dict[int, list[str]]:
    """{cluster_id: [mots-clés]} pour chaque thème (le bruit -1 est ignoré)."""
    themes = sorted(set(labels) - {BRUIT})
    if not themes:
        return {}
    documents = [
        " ".join(t for t, c in zip(textes, labels, strict=True) if c == th)
        for th in themes
    ]
    vectoriseur = CountVectorizer(
        stop_words=MOTS_VIDES, token_pattern=r"(?u)\b[^\W\d_]{3,}\b", lowercase=True
    )
    tf = vectoriseur.fit_transform(documents).toarray().astype(float)
    vocabulaire = vectoriseur.get_feature_names_out()
    tf = tf / np.maximum(tf.sum(axis=1, keepdims=True), 1)  # fréquence dans le thème
    moyenne = tf.sum() / len(themes)
    idf = np.log(
        1 + moyenne / np.maximum(tf.sum(axis=0), 1e-12)
    )  # rare ailleurs = fort
    poids = tf * idf
    return {
        th: [vocabulaire[i] for i in np.argsort(-poids[k])[:nombre] if poids[k, i] > 0]
        for k, th in enumerate(themes)
    }


def nommer_themes(
    articles: Sequence[dict], affectations: Sequence[dict], configuration: dict
) -> list[dict]:
    """[{cluster_id, nom, mots_cles, taille}] par taille décroissante (sans le bruit)."""
    conf = configuration["nommage"]
    labels = [a["cluster_id"] for a in affectations]
    textes = [texte_article(a) for a in articles]
    mots = mots_cles_par_theme(textes, labels, conf["mots_cles"])
    themes = []
    for cluster_id, mots_cles in mots.items():
        nom = (
            " · ".join(mots_cles[: conf["mots_dans_le_nom"]]).capitalize()
            or f"Thème {cluster_id}"
        )
        themes.append(
            {
                "cluster_id": cluster_id,
                "nom": nom,
                "mots_cles": mots_cles,
                "taille": labels.count(cluster_id),
            }
        )
    return sorted(themes, key=lambda t: (-t["taille"], t["cluster_id"]))
