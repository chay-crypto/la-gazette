
"""Tests d'integration PostgreSQL du stockage des themes."""

import os
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import psycopg
import pytest

from src.stockage.db import connexion
from src.stockage.migrations import migrer
from src.stockage.runs import creer_run, lire_run
from src.stockage.themes import (
    enregistrer_resultats_run,
    lire_affectations,
    lire_themes,
)

pytestmark = pytest.mark.skipif(
    os.getenv("TEST_POSTGRES") != "1",
    reason="PostgreSQL requis",
)


@pytest.fixture
def run_themes():
    migrer()

    fin = datetime.now(UTC)
    debut = fin - timedelta(hours=24)

    articles = [
        {
            "id": uuid4().hex[:16],
            "source": "Source test",
            "titre": f"Article test {i}",
            "extrait": "Extrait de test",
            "publie_le": fin - timedelta(hours=1),
        }
        for i in range(3)
    ]

    run_id = creer_run(
        articles=articles,
        fenetre_debut=debut,
        fenetre_fin=fin,
        modele="modele-test",
        revision_modele="revision-test",
        algorithme="bertopic",
        configuration={"min_cluster_size": 2},
        git_sha="commit-test",
    )

    resultat = {
        "themes": [
            {
                "cluster_id": 0,
                "nom": "Economie et budget",
                "mots_cles": ["economie", "budget"],
                "taille": 2,
            }
        ],
        "affectations": [
            {
                "article_id": articles[0]["id"],
                "cluster_id": 0,
            },
            {
                "article_id": articles[1]["id"],
                "cluster_id": 0,
            },
            {
                "article_id": articles[2]["id"],
                "cluster_id": -1,
            },
        ],
        "metriques": {
            "nombre_articles": 3,
            "nombre_themes": 1,
            "taille_mediane": 2.0,
            "part_bruit": 0.3333,
            "silhouette": None,
            "duree_secondes": 0.1,
        },
    }

    try:
        yield run_id, resultat
    finally:
        with connexion() as conn, conn.cursor() as cur:
            cur.execute(
                "DELETE FROM runs WHERE id = %s",
                (run_id,),
            )


def test_enregistrement_themes(run_themes):
    run_id, resultat = run_themes

    enregistrer_resultats_run(run_id, resultat, 1, 2)

    themes = lire_themes(run_id)

    assert len(themes) == 1
    assert themes[0]["cluster_id"] == 0
    assert themes[0]["nom"] == "Economie et budget"
    assert themes[0]["taille"] == 2
    assert themes[0]["mots_cles"] == ["economie", "budget"]


def test_enregistrement_affectations(run_themes):
    run_id, resultat = run_themes

    enregistrer_resultats_run(run_id, resultat, 1, 2)

    themes = lire_themes(run_id)
    affectations = lire_affectations(run_id)

    assert len(affectations) == 3

    gardes = [
        a for a in affectations if not a["bruit"]
    ]

    assert len(gardes) == 2

    assert all(
        a["theme_id"] == themes[0]["id"]
        for a in gardes
    )


def test_stockage_bruit(run_themes):
    run_id, resultat = run_themes

    enregistrer_resultats_run(run_id, resultat, 0, 3)

    bruit = [
        a
        for a in lire_affectations(run_id)
        if a["bruit"]
    ]

    assert len(bruit) == 1
    assert bruit[0]["cluster_id"] == -1
    assert bruit[0]["theme_id"] is None


def test_finalisation_atomique(run_themes):
    run_id, resultat = run_themes

    artefacts = enregistrer_resultats_run(
        run_id, resultat, 2, 1
    )

    run = lire_run(run_id)

    assert run["statut"] == "completed"
    assert run["termine_le"] is not None
    assert run["cache_hits"] == 2
    assert run["cache_misses"] == 1
    assert run["metriques"] == resultat["metriques"]
    assert run["artefacts"] == artefacts
    assert artefacts["nombre_themes"] == 1
    assert artefacts["nombre_affectations"] == 3
    assert artefacts["nombre_bruit"] == 1


def test_double_enregistrement(run_themes):
    run_id, resultat = run_themes

    enregistrer_resultats_run(run_id, resultat, 0, 3)

    with pytest.raises(ValueError, match="deja finalise"):
        enregistrer_resultats_run(
            run_id, resultat, 0, 3
        )

    assert len(lire_themes(run_id)) == 1
    assert len(lire_affectations(run_id)) == 3


def test_run_inexistant(run_themes):
    _, resultat = run_themes

    with pytest.raises(ValueError, match="Run inexistant"):
        enregistrer_resultats_run(
            uuid4(), resultat, 0, 3
        )


def test_compteurs_cache_invalides(run_themes):
    run_id, resultat = run_themes

    with pytest.raises(ValueError, match="cache"):
        enregistrer_resultats_run(
            run_id, resultat, 0, 2
        )

    assert lire_run(run_id)["statut"] == "running"
    assert lire_themes(run_id) == []
    assert lire_affectations(run_id) == []


def test_metriques_incoherentes(run_themes):
    run_id, resultat = run_themes

    invalide = deepcopy(resultat)
    invalide["metriques"]["nombre_themes"] = 99

    with pytest.raises(ValueError, match="themes"):
        enregistrer_resultats_run(
            run_id, invalide, 0, 3
        )

    assert lire_run(run_id)["statut"] == "running"
    assert lire_themes(run_id) == []


def test_rollback_postgresql(run_themes):
    run_id, resultat = run_themes

    invalide = deepcopy(resultat)

    # JSONB refuse NaN. L'erreur intervient pendant
    # la finalisation, apres les insertions SQL.
    invalide["metriques"]["silhouette"] = float("nan")

    with pytest.raises(psycopg.Error):
        enregistrer_resultats_run(
            run_id, invalide, 0, 3
        )

    assert lire_themes(run_id) == []
    assert lire_affectations(run_id) == []

    run = lire_run(run_id)

    assert run["statut"] == "running"
    assert run["termine_le"] is None

    # Une nouvelle tentative valide doit fonctionner.
    enregistrer_resultats_run(
        run_id, resultat, 0, 3
    )

    assert lire_run(run_id)["statut"] == "completed"


def test_run_uniquement_bruit(run_themes):
    run_id, resultat = run_themes

    resultat["themes"] = []

    for affectation in resultat["affectations"]:
        affectation["cluster_id"] = -1

    resultat["metriques"]["nombre_themes"] = 0
    resultat["metriques"]["taille_mediane"] = 0.0
    resultat["metriques"]["part_bruit"] = 1.0

    enregistrer_resultats_run(
        run_id, resultat, 0, 3
    )

    assert lire_themes(run_id) == []

    affectations = lire_affectations(run_id)

    assert len(affectations) == 3
    assert all(a["bruit"] for a in affectations)
    assert lire_run(run_id)["statut"] == "completed"
