
"""Flow Prefect de collecte et de nettoyage des articles."""

from prefect import flow, get_run_logger, task

from src.orchestration.collecte import executer_collecte
from src.orchestration.nettoyage import nettoyage_qualite
from src.stockage.migrations import migrer
from src.stockage.sources import importer_sources


@task(name="Initialiser PostgreSQL")
def initialiser_base():
    migrer()
    return importer_sources()


@task(name="Collecter les sources actives")
def collecte():
    return executer_collecte()


@flow(name="La Gazette - Collecte RSS", log_prints=True)
def pipeline_collecte():
    logger = get_run_logger()

    nombre = initialiser_base()
    logger.info("Sources configurees : %s", nombre)

    bilans = collecte()

    recus = sum(b["items_recus"] for b in bilans)
    ecrits = sum(b["items_ecrits"] for b in bilans)
    ignores = sum(b["items_ignores"] for b in bilans)
    erreurs = sum(
        b["statut"] not in ("ok", "non_modifie")
        for b in bilans
    )

    logger.info(
        "Bilan : sources=%s recus=%s ecrits=%s ignores=%s erreurs=%s",
        len(bilans),
        recus,
        ecrits,
        ignores,
        erreurs,
    )

    qualite = nettoyage_qualite()

    return {
        "collecte": bilans,
        "qualite": qualite,
    }


if __name__ == "__main__":
    pipeline_collecte()
