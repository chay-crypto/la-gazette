
"""Tests des seuils stricts de qualite."""

from datetime import UTC, datetime, timedelta

import pytest

from src.nettoyage.nettoyage import controler
from src.nettoyage.regles import r06_date_future


def test_date_future_une_seconde():
    maintenant = datetime.now(UTC)
    article = {
        "publie_le": maintenant + timedelta(seconds=1),
    }

    assert r06_date_future(article, maintenant) is not None


def test_date_presente_autorisee():
    maintenant = datetime.now(UTC)
    article = {"publie_le": maintenant}

    assert r06_date_future(article, maintenant) is None


@pytest.mark.parametrize(
    ("entrees", "rejetes", "attendu"),
    [
        (0, 0, True),
        (1, 1, False),
        (5, 4, True),
        (20, 17, False),
        (10000, 8001, False),
    ],
)
def test_seuil_rejet_source(entrees, rejetes, attendu):
    rapport = {
        "par_source": {
            "SOURCE_TEST": {
                "entrees": entrees,
                "rejetes": rejetes,
                "taux_rejet": (
                    round(rejetes / entrees, 3)
                    if entrees else 0
                ),
            }
        }
    }

    controles = controler([], rapport)

    controle = next(
        c for c in controles
        if c["nom"] == "taux_rejet_par_source"
    )

    assert controle["ok"] is attendu
