"""Embeddings : titre + extrait -> vecteur de 384 nombres.

La préparation du texte (texte_article) est la même pour le calcul du vecteur et pour
le hash du contenu qui sert de clé au cache PostgreSQL : un texte modifié = un nouveau
vecteur.
"""

from __future__ import annotations

import hashlib
import math
from collections.abc import Callable, Sequence
from functools import lru_cache

import numpy as np

Encodeur = Callable[[list[str]], np.ndarray]


def texte_article(article: dict) -> str:
    """Texte vectorisé : « titre. extrait » (extrait vide ou manquant toléré)."""
    titre = str(article.get("titre") or "").strip()
    extrait = article.get("extrait")
    if extrait is None or (
        isinstance(extrait, float) and math.isnan(extrait)
    ):  # vide ou NaN (pandas)
        extrait = ""
    extrait = str(extrait).strip()
    return f"{titre}. {extrait}" if extrait else titre


def hash_contenu(texte: str) -> str:
    """Empreinte SHA-256 du texte vectorisé (clé du cache avec le modèle et sa version)."""
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()


@lru_cache(maxsize=2)
def charger_modele(nom: str, appareil: str = "cpu"):
    """Charge le modèle Sentence Transformers une seule fois par processus."""
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(nom, device=appareil)


def version_modele(nom: str, appareil: str = "cpu") -> str:
    """Révision exacte du modèle téléchargé (à tracer dans le run)."""
    modele = charger_modele(nom, appareil)
    infos = getattr(modele, "model_card_data", None)
    revision = getattr(infos, "base_model_revision", None) if infos else None
    return revision or "inconnue"


def encodeur_reel(configuration: dict) -> Encodeur:
    conf = configuration["embeddings"]
    modele = charger_modele(conf["modele"], conf.get("appareil", "cpu"))

    def encoder(textes: list[str]) -> np.ndarray:
        return modele.encode(
            textes,
            batch_size=conf.get("taille_lot", 64),
            normalize_embeddings=conf.get("normaliser", True),
            show_progress_bar=False,
            convert_to_numpy=True,
        )

    return encoder


def vectoriser_articles(
    articles: Sequence[dict], configuration: dict, encodeur: Encodeur | None = None
) -> np.ndarray:
    """Un vecteur par article, dans le même ordre. `encodeur` remplaçable dans les tests."""
    dimension = configuration["embeddings"]["dimension"]
    if not articles:
        return np.zeros((0, dimension), dtype=np.float32)
    encodeur = encodeur or encodeur_reel(configuration)
    vecteurs = np.asarray(
        encodeur([texte_article(a) for a in articles]), dtype=np.float32
    )
    if vecteurs.shape != (len(articles), dimension):
        raise ValueError(
            f"vecteurs de forme {vecteurs.shape}, attendu ({len(articles)}, {dimension})"
        )
    if not np.isfinite(vecteurs).all():
        raise ValueError("vecteurs invalides (NaN ou infini)")
    return vecteurs
