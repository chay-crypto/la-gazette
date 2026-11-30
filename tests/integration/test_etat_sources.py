"""Tests de persistance des etats dans PostgreSQL."""

import os

import pytest

from src.stockage.db import connexion
from src.stockage.sources import (
    enregistrer_echec,
    enregistrer_reussite,
    sources_actives,
)

pytestmark = pytest.mark.skipif(
    os.getenv("TEST_POSTGRES") != "1",
    reason="Test PostgreSQL a lancer explicitement",
)

NOM = "Journal fictif test"


@pytest.fixture
def source_test():
    with connexion() as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO sources (nom, type, url_flux)
            VALUES (%s, 'PQR', 'https://example.invalid/rss')
            """,
            (NOM,),
        )

    try:
        yield NOM
    finally:
        with connexion() as conn, conn.cursor() as cur:
            cur.execute(
                "DELETE FROM sources WHERE nom = %s",
                (NOM,),
            )


def test_sommeil_apres_trois_echecs(source_test):
    for nombre in range(1, 4):
        etat = enregistrer_echec(source_test)
        assert etat["echecs_consecutifs"] == nombre
        assert etat["actif"] == (nombre < 3)

    noms_actifs = [s["nom"] for s in sources_actives()]
    assert source_test not in noms_actifs


def test_reussite_remet_compteur_a_zero(source_test):
    enregistrer_echec(source_test)
    enregistrer_echec(source_test)

    enregistrer_reussite(
        source_test,
        '"etag-test"',
        "Mon, 30 Nov 2026 10:00:00 GMT",
    )

    with connexion() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT * FROM sources WHERE nom = %s",
            (source_test,),
        )
        etat = cur.fetchone()

    assert etat["echecs_consecutifs"] == 0
    assert etat["actif"] is True
    assert etat["derniere_reussite"] is not None
    assert etat["etag"] == '"etag-test"'
    assert etat["last_modified"] is not None
