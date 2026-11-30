"""Planification automatique de la collecte."""

from src.orchestration.flow import pipeline_collecte

if __name__ == "__main__":
    pipeline_collecte.serve(
        name="collecte-30min",
        cron="*/30 * * * *",
        limit=1,
    )
