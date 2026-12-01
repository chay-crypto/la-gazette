
"""Tests unitaires de la coherence des resultats ML."""

from copy import deepcopy

import pytest

from src.stockage.themes import valider_resultats


@pytest.fixture
def resultats():
    articles = [
        {"id": "article-1"},
        {"id": "article-2"},
        {"id": "article-3"},
    ]

    themes = [
        {
            "cluster_id": 0,
            "nom": "Actualite economique",
            "mots_cles": ["economie", "budget"],
            "taille": 2,
        }
    ]

    affectations = [
        {"article_id": "article-1", "cluster_id": 0},
        {"article_id": "article-2", "cluster_id": 0},
        {"article_id": "article-3", "cluster_id": -1},
    ]

    return articles, themes, affectations


def test_resultats_valides(resultats):
    valider_resultats(*resultats)


def test_affectation_manquante(resultats):
    articles, themes, affectations = resultats

    with pytest.raises(ValueError):
        valider_resultats(
            articles, themes, affectations[:-1]
        )


def test_affectation_dupliquee(resultats):
    articles, themes, affectations = resultats

    affectations.append(deepcopy(affectations[0]))

    with pytest.raises(ValueError):
        valider_resultats(articles, themes, affectations)


def test_article_inconnu(resultats):
    articles, themes, affectations = resultats

    affectations[0]["article_id"] = "inconnu"

    with pytest.raises(ValueError):
        valider_resultats(articles, themes, affectations)


def test_theme_inconnu(resultats):
    articles, themes, affectations = resultats

    affectations[0]["cluster_id"] = 99

    with pytest.raises(ValueError):
        valider_resultats(articles, themes, affectations)


def test_theme_duplique(resultats):
    articles, themes, affectations = resultats

    themes.append(deepcopy(themes[0]))

    with pytest.raises(ValueError):
        valider_resultats(articles, themes, affectations)


def test_taille_incoherente(resultats):
    articles, themes, affectations = resultats

    themes[0]["taille"] = 10

    with pytest.raises(ValueError):
        valider_resultats(articles, themes, affectations)


def test_nom_vide(resultats):
    articles, themes, affectations = resultats

    themes[0]["nom"] = ""

    with pytest.raises(ValueError):
        valider_resultats(articles, themes, affectations)


def test_cluster_invalide(resultats):
    articles, themes, affectations = resultats

    affectations[0]["cluster_id"] = -2

    with pytest.raises(ValueError):
        valider_resultats(articles, themes, affectations)


def test_uniquement_du_bruit(resultats):
    articles, _, affectations = resultats

    for affectation in affectations:
        affectation["cluster_id"] = -1

    valider_resultats(articles, [], affectations)


def test_resultats_vides():
    valider_resultats([], [], [])


def test_articles_dupliques(resultats):
    articles, themes, affectations = resultats

    articles.append(deepcopy(articles[0]))

    with pytest.raises(ValueError):
        valider_resultats(articles, themes, affectations)
