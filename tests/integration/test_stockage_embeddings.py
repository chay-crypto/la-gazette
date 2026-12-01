
"""Tests d'integration PostgreSQL du cache des embeddings."""

import hashlib
import os
from uuid import uuid4

import pytest

from src.stockage.db import connexion
from src.stockage.embeddings import (
    charger_embeddings_cache,
    enregistrer_embeddings,
)
from src.stockage.migrations import migrer

pytestmark = pytest.mark.skipif(
    os.getenv("TEST_POSTGRES") != "1",
    reason="Tests PostgreSQL desactives.",
)


@pytest.fixture
def donnees_cache():
    migrer()

    article_id = uuid4().hex[:16]
    modele = "modele-test-cache"
    revision = "revision-test"

    hash_contenu = hashlib.sha256(
        b"Article de test"
    ).hexdigest()

    embedding = {
        "article_id": article_id,
        "hash_contenu": hash_contenu,
        "vecteur": [0.125] * 384,
    }

    try:
        yield embedding, modele, revision
    finally:
        with connexion() as conn, conn.cursor() as cur:
            cur.execute(
                """
                DELETE FROM embeddings
                WHERE article_id = %s
                  AND modele = %s
                """,
                (article_id, modele),
            )


def test_cache_miss(donnees_cache):
    embedding, modele, revision = donnees_cache

    cle = (
        embedding["article_id"],
        embedding["hash_contenu"],
    )

    assert charger_embeddings_cache(
        [cle], modele, revision
    ) == {}


def test_cache_hit(donnees_cache):
    embedding, modele, revision = donnees_cache

    assert enregistrer_embeddings(
        [embedding], modele, revision
    ) == 1

    cle = (
        embedding["article_id"],
        embedding["hash_contenu"],
    )

    cache = charger_embeddings_cache(
        [cle], modele, revision
    )

    assert cle in cache
    assert cache[cle] == pytest.approx(
        embedding["vecteur"]
    )


def test_cache_idempotent(donnees_cache):
    embedding, modele, revision = donnees_cache

    assert enregistrer_embeddings(
        [embedding], modele, revision
    ) == 1

    assert enregistrer_embeddings(
        [embedding], modele, revision
    ) == 0


def test_invalidation_contenu(donnees_cache):
    embedding, modele, revision = donnees_cache

    enregistrer_embeddings(
        [embedding], modele, revision
    )

    nouveau_hash = hashlib.sha256(
        b"Article modifie"
    ).hexdigest()

    cle = (embedding["article_id"], nouveau_hash)

    assert charger_embeddings_cache(
        [cle], modele, revision
    ) == {}


def test_invalidation_revision(donnees_cache):
    embedding, modele, revision = donnees_cache

    enregistrer_embeddings(
        [embedding], modele, revision
    )

    cle = (
        embedding["article_id"],
        embedding["hash_contenu"],
    )

    assert charger_embeddings_cache(
        [cle], modele, "nouvelle-revision"
    ) == {}


def test_invalidation_modele(donnees_cache):
    embedding, modele, revision = donnees_cache

    enregistrer_embeddings(
        [embedding], modele, revision
    )

    cle = (
        embedding["article_id"],
        embedding["hash_contenu"],
    )

    assert charger_embeddings_cache(
        [cle], "autre-modele", revision
    ) == {}


def test_cache_plusieurs_articles(donnees_cache):
    embedding, modele, revision = donnees_cache

    enregistrer_embeddings(
        [embedding], modele, revision
    )

    cle_existante = (
        embedding["article_id"],
        embedding["hash_contenu"],
    )

    cle_absente = (
        uuid4().hex[:16],
        embedding["hash_contenu"],
    )

    cache = charger_embeddings_cache(
        [cle_existante, cle_absente],
        modele,
        revision,
    )

    assert len(cache) == 1
    assert cle_existante in cache
    assert cle_absente not in cache
