
"""Tracking PostgreSQL des executions MLOps du TD5."""

from datetime import datetime
from importlib.metadata import PackageNotFoundError, version
from uuid import UUID

from psycopg.types.json import Jsonb

from src.stockage.articles import (
    calculer_hash_entree,
    creer_instantane,
)
from src.stockage.db import connexion


def recuperer_versions() -> dict:
    """Recupere les versions des bibliotheques utilisees."""

    paquets = [
        "sentence-transformers",
        "transformers",
        "torch",
        "numpy",
        "scikit-learn",
        "umap-learn",
        "bertopic",
        "prefect",
        "psycopg",
    ]

    versions = {}

    for paquet in paquets:
        try:
            versions[paquet] = version(paquet)
        except PackageNotFoundError:
            versions[paquet] = None

    return versions


def creer_run(
    articles: list[dict],
    fenetre_debut: datetime,
    fenetre_fin: datetime,
    modele: str,
    revision_modele: str,
    algorithme: str,
    configuration: dict,
    git_sha: str | None = None,
) -> UUID:
    """Cree un run et conserve son jeu de donnees."""

    for date in (fenetre_debut, fenetre_fin):
        if date.tzinfo is None or date.utcoffset() is None:
            raise ValueError("Fuseau horaire obligatoire.")

    if fenetre_debut >= fenetre_fin:
        raise ValueError("Fenetre temporelle invalide.")

    instantane = creer_instantane(articles)
    hash_entree = calculer_hash_entree(articles)

    with connexion() as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO runs (
                fenetre_debut,
                fenetre_fin,
                nombre_articles,
                hash_entree,
                modele,
                revision_modele,
                algorithme,
                configuration,
                versions,
                git_sha,
                articles_entree
            )
            VALUES (
                %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s
            )
            RETURNING id
            """,
            (
                fenetre_debut,
                fenetre_fin,
                len(articles),
                hash_entree,
                modele,
                revision_modele,
                algorithme,
                Jsonb(configuration),
                Jsonb(recuperer_versions()),
                git_sha,
                Jsonb(instantane),
            ),
        )

        return cur.fetchone()["id"]


def lire_run(run_id: UUID) -> dict | None:
    """Recupere toutes les informations d'un run."""

    with connexion() as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT * FROM runs WHERE id = %s",
            (run_id,),
        )

        return cur.fetchone()


def finaliser_run(
    run_id: UUID,
    statut: str,
    metriques: dict | None = None,
    artefacts: dict | None = None,
    cache_hits: int = 0,
    cache_misses: int = 0,
    erreur: str | None = None,
) -> None:
    """Finalise un run encore en cours."""

    if statut not in {"completed", "failed", "skipped"}:
        raise ValueError("Statut final invalide.")

    if cache_hits < 0 or cache_misses < 0:
        raise ValueError("Compteurs de cache invalides.")

    if statut == "failed" and not erreur:
        raise ValueError("Un run en echec doit avoir une erreur.")

    with connexion() as conn, conn.cursor() as cur:
        cur.execute(
            """
            UPDATE runs
            SET
                statut = %s,
                termine_le = NOW(),
                metriques = %s,
                artefacts = %s,
                cache_hits = %s,
                cache_misses = %s,
                erreur = %s
            WHERE id = %s
              AND statut = 'running'
            """,
            (
                statut,
                Jsonb(metriques or {}),
                Jsonb(artefacts or {}),
                cache_hits,
                cache_misses,
                erreur,
                run_id,
            ),
        )

        if cur.rowcount != 1:
            raise ValueError(
                "Run inexistant ou deja finalise."
            )


def lister_runs(limite: int = 10) -> list[dict]:
    """Liste les executions les plus recentes."""

    if limite <= 0:
        raise ValueError("La limite doit etre positive.")

    with connexion() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                id,
                commence_le,
                termine_le,
                statut,
                nombre_articles,
                modele,
                algorithme,
                metriques,
                cache_hits,
                cache_misses,
                erreur
            FROM runs
            ORDER BY commence_le DESC, id DESC
            LIMIT %s
            """,
            (limite,),
        )

        return cur.fetchall()
