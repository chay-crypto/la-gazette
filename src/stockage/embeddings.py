
"""Cache PostgreSQL des embeddings du TD5."""

import math
import re
from collections.abc import Sequence

from src.stockage.db import connexion

DIMENSION_EMBEDDING = 384


def valider_vecteur(vecteur: Sequence[float]) -> list[float]:
    """Valide et convertit un embedding en liste de nombres."""

    valeurs = [float(valeur) for valeur in vecteur]

    if len(valeurs) != DIMENSION_EMBEDDING:
        raise ValueError(
            f"Embedding invalide : {len(valeurs)} dimensions "
            f"au lieu de {DIMENSION_EMBEDDING}."
        )

    if not all(math.isfinite(valeur) for valeur in valeurs):
        raise ValueError(
            "Un embedding ne doit contenir ni NaN ni infini."
        )

    return valeurs


def valider_hash_contenu(hash_contenu: str) -> None:
    """Verifie le format SHA-256 du hash."""

    if not re.fullmatch(r"[0-9a-f]{64}", hash_contenu):
        raise ValueError("Hash de contenu SHA-256 invalide.")


def charger_embeddings_cache(
    cles: list[tuple[str, str]],
    modele: str,
    revision_modele: str,
) -> dict[tuple[str, str], list[float]]:
    """Recupere les embeddings existants pour les cles demandees."""

    if not cles:
        return {}

    cles_uniques = list(dict.fromkeys(cles))

    for _, hash_contenu in cles_uniques:
        valider_hash_contenu(hash_contenu)

    article_ids = [cle[0] for cle in cles_uniques]
    hashes = [cle[1] for cle in cles_uniques]

    with connexion() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                e.article_id,
                e.hash_contenu,
                e.vecteur
            FROM embeddings AS e
            JOIN UNNEST(
                %s::TEXT[],
                %s::TEXT[]
            ) AS demandes(article_id, hash_contenu)
                ON e.article_id = demandes.article_id
               AND e.hash_contenu = demandes.hash_contenu
            WHERE e.modele = %s
              AND e.revision_modele = %s
            """,
            (
                article_ids,
                hashes,
                modele,
                revision_modele,
            ),
        )

        return {
            (ligne["article_id"], ligne["hash_contenu"]):
                ligne["vecteur"]
            for ligne in cur.fetchall()
        }


def enregistrer_embeddings(
    embeddings: list[dict],
    modele: str,
    revision_modele: str,
) -> int:
    """Enregistre les nouveaux vecteurs sans creer de doublons."""

    if not embeddings:
        return 0

    lignes = []

    for embedding in embeddings:
        hash_contenu = embedding["hash_contenu"]

        valider_hash_contenu(hash_contenu)

        lignes.append(
            (
                embedding["article_id"],
                hash_contenu,
                modele,
                revision_modele,
                valider_vecteur(embedding["vecteur"]),
            )
        )

    with connexion() as conn, conn.cursor() as cur:
        cur.executemany(
            """
            INSERT INTO embeddings (
                article_id,
                hash_contenu,
                modele,
                revision_modele,
                vecteur
            )
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (
                article_id,
                hash_contenu,
                modele,
                revision_modele
            )
            DO NOTHING
            """,
            lignes,
        )

        return cur.rowcount
