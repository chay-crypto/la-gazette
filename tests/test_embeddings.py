import os

import numpy as np
import pytest

from src.ml.configuration import charger_configuration
from src.ml.embeddings import hash_contenu, texte_article, vectoriser_articles
from tests.ml_fixtures import faux_articles, faux_encodeur

CONF = charger_configuration()


def test_texte_article_titre_et_extrait():
    assert (
        texte_article({"titre": " Budget ", "extrait": "Le Sénat vote."})
        == "Budget. Le Sénat vote."
    )


def test_texte_article_extrait_manquant_ou_nan():
    assert texte_article({"titre": "Budget", "extrait": None}) == "Budget"
    assert texte_article({"titre": "Budget", "extrait": float("nan")}) == "Budget"
    assert texte_article({"titre": "Budget"}) == "Budget"


def test_hash_contenu_stable_et_sensible_au_texte():
    assert hash_contenu("Budget") == hash_contenu("Budget")
    assert hash_contenu("Budget") != hash_contenu("Budget.")
    assert len(hash_contenu("Budget")) == 64


def test_vectoriser_un_vecteur_par_article_dans_l_ordre():
    articles = faux_articles(par_sujet=3, isoles=1)[:10]  # test sur 10 articles
    vecteurs = vectoriser_articles(articles, CONF, encodeur=faux_encodeur)
    assert vecteurs.shape == (10, 384)
    assert vecteurs.dtype == np.float32
    assert np.allclose(np.linalg.norm(vecteurs, axis=1), 1, atol=1e-5)


def test_vectoriser_liste_vide():
    assert vectoriser_articles([], CONF, encodeur=faux_encodeur).shape == (0, 384)


def test_vectoriser_refuse_une_mauvaise_dimension():
    with pytest.raises(ValueError):
        vectoriser_articles(
            faux_articles()[:2], CONF, encodeur=lambda t: np.zeros((len(t), 10))
        )


@pytest.mark.skipif(
    not os.environ.get("TEST_MODELE_REEL"),
    reason="TEST_MODELE_REEL=1 pour le vrai modèle",
)
def test_vrai_modele_sur_10_articles():
    """Vrai modèle MiniLM (téléchargé) : 10 articles -> 10 vecteurs de 384, sujets proches."""
    articles = faux_articles(par_sujet=3, isoles=1)[:10]
    vecteurs = vectoriser_articles(articles, CONF)
    assert vecteurs.shape == (10, 384)
    meme_sujet = float(vecteurs[0] @ vecteurs[1])
    autre_sujet = float(vecteurs[0] @ vecteurs[3])
    assert meme_sujet > autre_sujet
