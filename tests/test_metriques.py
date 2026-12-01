import numpy as np

from src.ml.metriques import calculer_metriques


def aff(labels):
    return [{"article_id": str(i), "cluster_id": c} for i, c in enumerate(labels)]


VECTEURS = np.array([[1, 0], [0.9, 0.1], [0, 1], [0.1, 0.9], [-1, 0]], dtype=float)


def test_metriques_contrat_et_valeurs():
    m = calculer_metriques(aff([0, 0, 1, 1, -1]), VECTEURS, 1.23456)
    assert set(m) == {
        "nombre_articles",
        "nombre_themes",
        "taille_mediane",
        "part_bruit",
        "silhouette",
        "duree_secondes",
    }
    assert m["nombre_articles"] == 5
    assert m["nombre_themes"] == 2
    assert m["taille_mediane"] == 2.0
    assert m["part_bruit"] == 0.2
    assert m["silhouette"] > 0.8  # groupes bien séparés
    assert m["duree_secondes"] == 1.235


def test_silhouette_none_si_un_seul_theme():
    assert calculer_metriques(aff([0, 0, 0, 0, -1]), VECTEURS, 0)["silhouette"] is None


def test_tout_en_bruit():
    m = calculer_metriques(aff([-1] * 5), VECTEURS, 0)
    assert (
        m["nombre_themes"],
        m["part_bruit"],
        m["silhouette"],
        m["taille_mediane"],
    ) == (0, 1.0, None, 0.0)
