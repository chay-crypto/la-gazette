
"""Tests PostgreSQL du tracking des runs MLOps."""

import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from src.stockage.articles import calculer_hash_entree
from src.stockage.db import connexion
from src.stockage.migrations import migrer
from src.stockage.runs import (
    creer_run,
    finaliser_run,
    lire_run,
    lister_runs,
)

pytestmark = pytest.mark.skipif(
    os.getenv("TEST_POSTGRES") != "1",
    reason="Tests PostgreSQL desactives.",
)


@pytest.fixture
def run_test():
    migrer()

    fin = datetime.now(UTC)
    debut = fin - timedelta(hours=24)

    articles = [
        {
            "id": uuid4().hex[:16],
            "source": "Source test",
            "titre": "Article de test MLOps",
            "extrait": "Extrait de test.",
            "publie_le": fin - timedelta(hours=1),
        }
    ]

    run_id = creer_run(
        articles=articles,
        fenetre_debut=debut,
        fenetre_fin=fin,
        modele="modele-test",
        revision_modele="revision-test",
        algorithme="bertopic",
        configuration={"min_cluster_size": 5},
        git_sha="commit-test",
    )

    try:
        yield run_id, articles
    finally:
        with connexion() as conn, conn.cursor() as cur:
            cur.execute(
                "DELETE FROM runs WHERE id = %s",
                (run_id,),
            )


def test_creation_run(run_test):
    run_id, articles = run_test
    run = lire_run(run_id)

    assert run["statut"] == "running"
    assert run["nombre_articles"] == 1
    assert run["termine_le"] is None
    assert run["hash_entree"] == calculer_hash_entree(
        articles
    )


def test_instantane_run(run_test):
    run_id, articles = run_test
    run = lire_run(run_id)

    assert len(run["articles_entree"]) == 1
    assert (
        run["articles_entree"][0]["id"]
        == articles[0]["id"]
    )


def test_configuration_run(run_test):
    run_id, _ = run_test
    run = lire_run(run_id)

    assert run["configuration"] == {
        "min_cluster_size": 5
    }
    assert run["algorithme"] == "bertopic"
    assert run["revision_modele"] == "revision-test"
    assert run["git_sha"] == "commit-test"
    assert "psycopg" in run["versions"]


def test_run_completed(run_test):
    run_id, _ = run_test

    finaliser_run(
        run_id,
        "completed",
        metriques={"nombre_themes": 1},
        artefacts={"type": "test"},
        cache_hits=1,
    )

    run = lire_run(run_id)

    assert run["statut"] == "completed"
    assert run["termine_le"] is not None
    assert run["metriques"]["nombre_themes"] == 1
    assert run["artefacts"]["type"] == "test"
    assert run["cache_hits"] == 1


def test_run_failed(run_test):
    run_id, _ = run_test

    finaliser_run(
        run_id,
        "failed",
        erreur="Erreur ML simulee",
    )

    run = lire_run(run_id)

    assert run["statut"] == "failed"
    assert run["erreur"] == "Erreur ML simulee"
    assert run["termine_le"] is not None


def test_run_skipped(run_test):
    run_id, _ = run_test

    finaliser_run(
        run_id,
        "skipped",
        artefacts={"raison": "Articles insuffisants"},
    )

    assert lire_run(run_id)["statut"] == "skipped"


def test_double_finalisation(run_test):
    run_id, _ = run_test

    finaliser_run(run_id, "completed")

    with pytest.raises(ValueError):
        finaliser_run(run_id, "completed")


def test_run_inexistant():
    assert lire_run(uuid4()) is None


def test_finalisation_run_inexistant():
    with pytest.raises(ValueError):
        finaliser_run(uuid4(), "completed")


def test_lister_runs(run_test):
    run_id, _ = run_test

    runs = lister_runs(100)

    assert any(run["id"] == run_id for run in runs)
