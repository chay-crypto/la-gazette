
"""Tests unitaires du tracking MLOps."""

from uuid import uuid4

import pytest

from src.stockage.runs import (
    finaliser_run,
    lister_runs,
    recuperer_versions,
)


def test_recuperer_versions():
    versions = recuperer_versions()

    assert isinstance(versions, dict)
    assert "bertopic" in versions
    assert "torch" in versions
    assert "psycopg" in versions
    assert versions["psycopg"] is not None


@pytest.mark.parametrize(
    "statut",
    ["running", "inconnu", ""],
)
def test_statut_final_invalide(statut):
    with pytest.raises(ValueError):
        finaliser_run(uuid4(), statut)


def test_echec_sans_erreur():
    with pytest.raises(ValueError):
        finaliser_run(uuid4(), "failed")


@pytest.mark.parametrize(
    ("hits", "misses"),
    [(-1, 0), (0, -1)],
)
def test_compteurs_negatifs(hits, misses):
    with pytest.raises(ValueError):
        finaliser_run(
            uuid4(),
            "completed",
            cache_hits=hits,
            cache_misses=misses,
        )


@pytest.mark.parametrize("limite", [0, -1])
def test_limite_invalide(limite):
    with pytest.raises(ValueError):
        lister_runs(limite)
