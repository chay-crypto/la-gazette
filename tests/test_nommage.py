import re

from src.ml.clustering import regrouper_articles
from src.ml.configuration import charger_configuration
from src.ml.embeddings import vectoriser_articles
from src.ml.nommage import MOTS_VIDES, mots_cles_par_theme, nommer_themes
from tests.ml_fixtures import SUJETS, faux_articles, faux_encodeur

CONF = charger_configuration()


def test_mots_cles_discriminants():
    textes = [
        "procès Sarkozy appel",
        "Sarkozy procès arrêt",
        "budget Sénat vote",
        "Sénat budget économies",
    ]
    mots = mots_cles_par_theme(textes, [0, 0, 1, 1], nombre=2)
    assert set(mots[0]) == {"procès", "sarkozy"}
    assert set(mots[1]) == {"budget", "sénat"}


def test_bruit_ignore_et_mots_vides_exclus():
    mots = mots_cles_par_theme(["le budget des Français", "isolé"], [0, -1], nombre=5)
    assert list(mots) == [0]
    assert not set(mots[0]) & set(MOTS_VIDES)


def test_nommer_themes_contrat():
    articles = faux_articles()
    vecteurs = vectoriser_articles(articles, CONF, encodeur=faux_encodeur)
    affectations = regrouper_articles(articles, vecteurs, CONF, "hdbscan")
    themes = nommer_themes(articles, affectations, CONF)
    assert len(themes) == 3
    for t in themes:
        assert set(t) == {"cluster_id", "nom", "mots_cles", "taille"}
        assert t["taille"] == 10
        assert 1 <= len(t["mots_cles"]) <= 5
    # chaque thème est nommé avec les mots d'un seul sujet
    vocabulaires = [
        set(re.findall(r"[^\W\d_]+", titre.lower()))
        for titre in SUJETS.values()
    ]
    for t in themes:
        assert sum(set(t["mots_cles"]) <= v for v in vocabulaires) == 1


def test_aucun_theme():
    assert (
        nommer_themes(
            [{"id": "a", "titre": "x"}], [{"article_id": "a", "cluster_id": -1}], CONF
        )
        == []
    )
