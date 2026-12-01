
"""Stockage transactionnel des resultats du clustering TD5."""

from collections import Counter
from uuid import UUID

from psycopg.types.json import Jsonb

from src.stockage.db import connexion


def valider_resultats(
    articles: list[dict],
    themes: list[dict],
    affectations: list[dict],
) -> None:
    """Verifie la coherence des resultats ML."""

    ids_attendus = {article["id"] for article in articles}

    if len(ids_attendus) != len(articles):
        raise ValueError("Articles en entree dupliques.")

    ids_affectes = [
        affectation["article_id"]
        for affectation in affectations
    ]

    if len(ids_affectes) != len(set(ids_affectes)):
        raise ValueError("Affectations dupliquees.")

    if set(ids_affectes) != ids_attendus:
        raise ValueError(
            "Les affectations ne correspondent pas aux articles."
        )

    clusters = [theme["cluster_id"] for theme in themes]

    if len(clusters) != len(set(clusters)):
        raise ValueError("Themes dupliques.")

    if any(cluster < 0 for cluster in clusters):
        raise ValueError("Identifiant de theme invalide.")

    compteurs = Counter(
        affectation["cluster_id"]
        for affectation in affectations
    )

    if any(cluster < -1 for cluster in compteurs):
        raise ValueError("Identifiant de cluster invalide.")

    clusters_affectes = set(compteurs) - {-1}

    if clusters_affectes != set(clusters):
        raise ValueError(
            "Incoherence entre themes et affectations."
        )

    for theme in themes:
        if not theme["nom"].strip():
            raise ValueError("Nom de theme vide.")

        if theme["taille"] != compteurs[theme["cluster_id"]]:
            raise ValueError("Taille de theme incoherente.")


def enregistrer_resultats_run(
    run_id: UUID,
    resultat: dict,
    cache_hits: int,
    cache_misses: int,
) -> dict:
    """Stocke les resultats et finalise le run atomiquement."""

    themes = resultat["themes"]
    affectations = resultat["affectations"]
    metriques = resultat["metriques"]

    if cache_hits < 0 or cache_misses < 0:
        raise ValueError("Compteurs de cache invalides.")

    with connexion() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT statut, articles_entree, nombre_articles
            FROM runs
            WHERE id = %s
            FOR UPDATE
            """,
            (run_id,),
        )

        run = cur.fetchone()

        if run is None:
            raise ValueError("Run inexistant.")

        if run["statut"] != "running":
            raise ValueError("Run deja finalise.")

        valider_resultats(
            run["articles_entree"],
            themes,
            affectations,
        )

        if cache_hits + cache_misses != run["nombre_articles"]:
            raise ValueError("Compteurs de cache incoherents.")

        if metriques["nombre_articles"] != run["nombre_articles"]:
            raise ValueError("Nombre d'articles incoherent.")

        if metriques["nombre_themes"] != len(themes):
            raise ValueError("Nombre de themes incoherent.")

        ids_themes = {}

        for theme in themes:
            cur.execute(
                """
                INSERT INTO themes (
                    run_id,
                    cluster_id,
                    nom,
                    mots_cles,
                    taille
                )
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    run_id,
                    theme["cluster_id"],
                    theme["nom"],
                    theme["mots_cles"],
                    theme["taille"],
                ),
            )

            ids_themes[theme["cluster_id"]] = cur.fetchone()["id"]

        lignes = [
            (
                run_id,
                affectation["article_id"],
                ids_themes.get(affectation["cluster_id"]),
                affectation["cluster_id"],
            )
            for affectation in affectations
        ]

        if lignes:
            cur.executemany(
                """
                INSERT INTO articles_themes (
                    run_id,
                    article_id,
                    theme_id,
                    cluster_id
                )
                VALUES (%s, %s, %s, %s)
                """,
                lignes,
            )

        nombre_bruit = sum(
            affectation["cluster_id"] == -1
            for affectation in affectations
        )

        artefacts = {
            "stockage": "postgresql",
            "run_id": str(run_id),
            "tables": ["themes", "articles_themes"],
            "nombre_themes": len(themes),
            "nombre_affectations": len(affectations),
            "nombre_bruit": nombre_bruit,
        }

        cur.execute(
            """
            UPDATE runs
            SET
                statut = 'completed',
                termine_le = NOW(),
                metriques = %s,
                artefacts = %s,
                cache_hits = %s,
                cache_misses = %s,
                erreur = NULL
            WHERE id = %s
              AND statut = 'running'
            """,
            (
                Jsonb(metriques),
                Jsonb(artefacts),
                cache_hits,
                cache_misses,
                run_id,
            ),
        )

        if cur.rowcount != 1:
            raise ValueError("Finalisation du run impossible.")

        return artefacts


def lire_themes(run_id: UUID) -> list[dict]:
    """Recupere les themes d'un run par taille decroissante."""

    with connexion() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT *
            FROM themes
            WHERE run_id = %s
            ORDER BY taille DESC, cluster_id
            """,
            (run_id,),
        )

        return cur.fetchall()


def lire_affectations(run_id: UUID) -> list[dict]:
    """Recupere les affectations, y compris le bruit."""

    with connexion() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT *
            FROM articles_themes
            WHERE run_id = %s
            ORDER BY cluster_id, article_id
            """,
            (run_id,),
        )

        return cur.fetchall()
