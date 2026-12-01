
"""Persistance des articles propres et des rejets dans PostgreSQL."""

from src.stockage.db import connexion

SQL_PROPRES = """
INSERT INTO articles_propres (
    id, source, lien, titre, extrait, rubrique,
    publie_le, recupere_le, titre_normalise, nettoye_le
)
VALUES (
    %(id)s, %(source)s, %(lien)s, %(titre)s,
    %(extrait)s, %(rubrique)s, %(publie_le)s,
    %(recupere_le)s, %(titre_normalise)s, %(nettoye_le)s
)
ON CONFLICT (id) DO UPDATE SET
    source = EXCLUDED.source,
    lien = EXCLUDED.lien,
    titre = EXCLUDED.titre,
    extrait = EXCLUDED.extrait,
    rubrique = EXCLUDED.rubrique,
    publie_le = EXCLUDED.publie_le,
    recupere_le = EXCLUDED.recupere_le,
    titre_normalise = EXCLUDED.titre_normalise,
    nettoye_le = EXCLUDED.nettoye_le
"""

SQL_REJETS = """
INSERT INTO rejets (
    id, source, lien, titre, regle, motif,
    detail, publie_le, nettoye_le
)
VALUES (
    %(id)s, %(source)s, %(lien)s, %(titre)s,
    %(regle)s, %(motif)s, %(detail)s,
    %(publie_le)s, %(nettoye_le)s
)
ON CONFLICT (id) DO UPDATE SET
    source = EXCLUDED.source,
    lien = EXCLUDED.lien,
    titre = EXCLUDED.titre,
    regle = EXCLUDED.regle,
    motif = EXCLUDED.motif,
    detail = EXCLUDED.detail,
    publie_le = EXCLUDED.publie_le,
    nettoye_le = EXCLUDED.nettoye_le
"""


def enregistrer_resultats(propres: list[dict], rejets: list[dict]) -> dict:
    """Enregistre les resultats dans une transaction unique."""
    ids_propres = [article["id"] for article in propres]
    ids_rejets = [article["id"] for article in rejets]

    if set(ids_propres) & set(ids_rejets):
        raise ValueError("Un article ne peut pas etre propre et rejete")

    with connexion() as conn, conn.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(10002)")

        if propres:
            cur.execute(
                "DELETE FROM rejets WHERE id::text = ANY(%s)",
                (ids_propres,),
            )
            cur.executemany(SQL_PROPRES, propres)

        if rejets:
            cur.execute(
                "DELETE FROM articles_propres WHERE id::text = ANY(%s)",
                (ids_rejets,),
            )
            cur.executemany(SQL_REJETS, rejets)

    return {
        "propres": len(propres),
        "rejets": len(rejets),
    }
