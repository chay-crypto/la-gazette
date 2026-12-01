"""Gestion des sources de collecte dans PostgreSQL."""

from src.collecte.rss import charger_sources
from src.stockage.db import connexion


def importer_sources(chemin="sources.csv"):
    sources = charger_sources(chemin)

    with connexion() as conn, conn.cursor() as cur:
        for source in sources:
            cur.execute(
                """
                INSERT INTO sources (nom, type, url_flux)
                VALUES (%s, %s, %s)
                ON CONFLICT (nom) DO UPDATE SET
                    type = EXCLUDED.type,
                    url_flux = EXCLUDED.url_flux
                """,
                (
                    source["nom"],
                    source["type"],
                    source["url_flux"],
                ),
            )

    return len(sources)


def sources_actives():
    with connexion() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT *
            FROM sources
            WHERE actif = TRUE
            ORDER BY nom
            """
        )
        return cur.fetchall()


if __name__ == "__main__":
    nombre = importer_sources()
    print(f"{nombre} sources importees ou mises a jour")


def enregistrer_reussite(nom, etag, last_modified):
    with connexion() as conn, conn.cursor() as cur:
        cur.execute(
            """
            UPDATE sources
            SET derniere_reussite = NOW(),
                echecs_consecutifs = 0,
                etag = %s,
                last_modified = %s
            WHERE nom = %s
            """,
            (etag, last_modified, nom),
        )


def enregistrer_echec(nom):
    with connexion() as conn, conn.cursor() as cur:
        cur.execute(
            """
            UPDATE sources
            SET echecs_consecutifs = echecs_consecutifs + 1,
                actif = CASE
                    WHEN echecs_consecutifs + 1 >= 3 THEN FALSE
                    ELSE actif
                END
            WHERE nom = %s
            RETURNING nom, actif, echecs_consecutifs
            """,
            (nom,),
        )
        return cur.fetchone()
