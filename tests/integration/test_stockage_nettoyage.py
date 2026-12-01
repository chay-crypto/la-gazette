
"""Tests d'integration du stockage des articles nettoyes."""

import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from src.stockage.db import connexion
from src.stockage.migrations import migrer
from src.stockage.nettoyage import enregistrer_resultats
from src.stockage.sources import importer_sources

pytestmark = pytest.mark.skipif(
    os.getenv("TEST_POSTGRES") != "1",
    reason="PostgreSQL requis",
)


def test_changement_classification():
    migrer()
    importer_sources()

    identifiant = uuid4().hex[:16]
    maintenant = datetime.now(UTC)
    publication = maintenant - timedelta(hours=1)

    with connexion() as conn, conn.cursor() as cur:
        cur.execute("SELECT nom FROM sources ORDER BY nom LIMIT 1")
        source = cur.fetchone()["nom"]

    propre = {
        "id": identifiant,
        "source": source,
        "lien": f"https://example.invalid/test/{identifiant}",
        "titre": "Article de test TD4",
        "extrait": "Extrait de test",
        "rubrique": None,
        "publie_le": publication,
        "recupere_le": maintenant,
        "titre_normalise": "article de test td4",
        "nettoye_le": maintenant,
    }

    rejet = {
        "id": identifiant,
        "source": source,
        "lien": propre["lien"],
        "titre": propre["titre"],
        "regle": "R01_publi",
        "motif": "Publi-reportage",
        "detail": "Rejet simule pour le test",
        "publie_le": publication,
        "nettoye_le": maintenant,
    }

    def verifier():
        with connexion() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) AS total FROM articles_propres "
                "WHERE id = %s",
                (identifiant,),
            )
            propres = cur.fetchone()["total"]

            cur.execute(
                "SELECT COUNT(*) AS total FROM rejets WHERE id = %s",
                (identifiant,),
            )
            rejets = cur.fetchone()["total"]

        return propres, rejets

    try:
        enregistrer_resultats([propre], [])
        assert verifier() == (1, 0)

        enregistrer_resultats([], [rejet])
        assert verifier() == (0, 1)

        enregistrer_resultats([propre], [])
        assert verifier() == (1, 0)

        enregistrer_resultats([propre], [])
        assert verifier() == (1, 0)

    finally:
        with connexion() as conn, conn.cursor() as cur:
            cur.execute(
                "DELETE FROM articles_propres WHERE id = %s",
                (identifiant,),
            )
            cur.execute(
                "DELETE FROM rejets WHERE id = %s",
                (identifiant,),
            )


def test_classification_simultanee_interdite():
    article = {"id": uuid4().hex[:16]}

    with pytest.raises(ValueError):
        enregistrer_resultats([article], [article])
