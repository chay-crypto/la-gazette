"""Application des migrations SQL versionnees."""

from pathlib import Path

from src.stockage.db import connexion

DOSSIER = Path("infra/migrations")


def migrer():
    with connexion() as conn, conn.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(10001)")

        cur.execute("""
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version TEXT PRIMARY KEY,
                    appliquee_le TIMESTAMPTZ NOT NULL DEFAULT NOW()
                )
            """)

        for fichier in sorted(DOSSIER.glob("*.sql")):
            cur.execute(
                "SELECT 1 FROM schema_migrations WHERE version = %s",
                (fichier.name,),
            )

            if cur.fetchone():
                continue

            cur.execute(fichier.read_text(encoding="utf-8"))

            cur.execute(
                "INSERT INTO schema_migrations (version) VALUES (%s)",
                (fichier.name,),
            )

            print(f"Migration appliquee : {fichier.name}")


if __name__ == "__main__":
    migrer()
