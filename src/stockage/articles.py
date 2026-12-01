
"""Selection et tracabilite des articles utilises pour le clustering."""

import hashlib
import json
from datetime import UTC, datetime, timedelta

from src.stockage.db import connexion


def definir_fenetre_24h(
    fin: datetime | None = None,
) -> tuple[datetime, datetime]:
    """Retourne une fenetre de 24 heures en UTC."""

    if fin is None:
        fin = datetime.now(UTC)

    if fin.tzinfo is None or fin.utcoffset() is None:
        raise ValueError("La date de fin doit avoir un fuseau horaire.")

    fin = fin.astimezone(UTC)
    debut = fin - timedelta(hours=24)

    return debut, fin


def charger_articles_24h(
    fin: datetime | None = None,
) -> list[dict]:
    """Charge les articles propres de la fenetre de 24 heures."""

    debut, fin = definir_fenetre_24h(fin)

    with connexion() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                id,
                source,
                titre,
                extrait,
                lien,
                rubrique,
                publie_le,
                recupere_le
            FROM articles_propres
            WHERE publie_le >= %s
              AND publie_le < %s
            ORDER BY publie_le, id
            """,
            (debut, fin),
        )

        return cur.fetchall()


def serialiser_article(article: dict) -> dict:
    """Convertit un article en objet compatible JSON."""

    resultat = {}

    for cle, valeur in article.items():
        if isinstance(valeur, datetime):
            if valeur.tzinfo is None or valeur.utcoffset() is None:
                raise ValueError(f"Date sans fuseau horaire : {cle}")

            resultat[cle] = valeur.astimezone(UTC).isoformat()
        else:
            resultat[cle] = valeur

    return resultat


def creer_instantane(articles: list[dict]) -> list[dict]:
    """Construit un instantane deterministe des articles."""

    instantane = [
        serialiser_article(article)
        for article in articles
    ]

    return sorted(
        instantane,
        key=lambda article: (
            article["publie_le"],
            article["id"],
        ),
    )


def calculer_hash_entree(articles: list[dict]) -> str:
    """Calcule le SHA-256 de l'instantane des donnees."""

    instantane = creer_instantane(articles)

    contenu = json.dumps(
        instantane,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )

    return hashlib.sha256(
        contenu.encode("utf-8")
    ).hexdigest()
