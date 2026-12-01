import pytest

from src.ml.clustering import BRUIT, regrouper_articles
from src.ml.configuration import charger_configuration
from src.ml.embeddings import vectoriser_articles
from tests.ml_fixtures import faux_articles, faux_encodeur

CONF = charger_configuration()
ARTICLES = faux_articles()
VECTEURS = vectoriser_articles(ARTICLES, CONF, encodeur=faux_encodeur)


def groupes(affectations):
    par_cluster = {}
    for a in affectations:
        par_cluster.setdefault(a["cluster_id"], set()).add(a["article_id"][:-2])
    return par_cluster


@pytest.mark.parametrize("algorithme", ["kmeans", "hdbscan"])
def test_sortie_commune(algorithme):
    affectations = regrouper_articles(ARTICLES, VECTEURS, CONF, algorithme)
    assert [a["article_id"] for a in affectations] == [a["id"] for a in ARTICLES]
    assert all(isinstance(a["cluster_id"], int) for a in affectations)


def test_hdbscan_retrouve_les_trois_sujets_et_met_les_isoles_en_bruit():
    affectations = regrouper_articles(ARTICLES, VECTEURS, CONF, "hdbscan")
    themes = {c: s for c, s in groupes(affectations).items() if c != BRUIT}
    assert sorted(len(s) for s in themes.values()) == [1, 1, 1]  # un sujet par thème
    bruit = [a for a in affectations if a["cluster_id"] == BRUIT]
    assert {a["article_id"] for a in bruit} == {"isole0", "isole1", "isole2"}


def test_kmeans_respecte_le_nombre_de_groupes_et_n_a_pas_de_bruit():
    conf = {**CONF, "kmeans": {"n_clusters": 3, "random_state": 42}}
    affectations = regrouper_articles(ARTICLES, VECTEURS, conf, "kmeans")
    assert {a["cluster_id"] for a in affectations} == {0, 1, 2}


def test_trop_peu_d_articles_tout_en_bruit():
    affectations = regrouper_articles(ARTICLES[:5], VECTEURS[:5], CONF, "hdbscan")
    assert {a["cluster_id"] for a in affectations} == {BRUIT}


def test_themes_numerotes_par_taille():
    affectations = regrouper_articles(ARTICLES, VECTEURS, CONF, "hdbscan")
    tailles = [sum(a["cluster_id"] == c for a in affectations) for c in (0, 1, 2)]
    assert tailles == sorted(tailles, reverse=True)


def test_nombre_d_embeddings_different_refuse():
    with pytest.raises(ValueError):
        regrouper_articles(ARTICLES, VECTEURS[:-1], CONF)


def test_algorithme_inconnu():
    with pytest.raises(ValueError):
        regrouper_articles(ARTICLES, VECTEURS, CONF, "magie")


def test_bertopic_retrouve_les_sujets():
    pytest.importorskip("bertopic")
    affectations = regrouper_articles(ARTICLES, VECTEURS, CONF, "bertopic")
    themes = {c: s for c, s in groupes(affectations).items() if c != BRUIT}
    sujets = [
        s - {"isol"} for s in themes.values()
    ]  # les isolés peuvent être rattachés
    assert len(themes) == 3
    assert all(len(s) == 1 for s in sujets)  # jamais deux sujets mélangés
