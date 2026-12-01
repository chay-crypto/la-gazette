from src.ml.configuration import charger_configuration
from src.ml.embeddings import vectoriser_articles
from src.ml.pipeline import produire_themes
from tests.ml_fixtures import faux_articles, faux_encodeur

CONF = charger_configuration()


def test_produire_themes_bout_en_bout():
    articles = faux_articles()
    vecteurs = vectoriser_articles(articles, CONF, encodeur=faux_encodeur)
    r = produire_themes(articles, vecteurs, CONF, algorithme="hdbscan")
    assert set(r) == {"affectations", "themes", "metriques"}
    assert r["metriques"]["nombre_themes"] == len(r["themes"]) == 3
    assert r["metriques"]["part_bruit"] == round(3 / 33, 4)


def test_configuration_lisible():
    assert CONF["embeddings"]["dimension"] == 384
    assert CONF["algorithme"] in {"kmeans", "hdbscan", "bertopic"}
    assert (
        CONF["themes"]["minimum"]
        <= CONF["themes"]["cible"]
        <= CONF["themes"]["maximum"]
    )
