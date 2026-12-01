
"""Orchestration du nettoyage et des controles qualite."""

from prefect import get_run_logger, task
from prefect.artifacts import create_markdown_artifact, create_table_artifact

from src.monitoring.alertes import notifier_qualite
from src.nettoyage.nettoyage import (
    charger_articles_bruts,
    controler,
    ecrire_rapport,
    nettoyer,
    rapport_markdown,
)
from src.stockage.nettoyage import enregistrer_resultats


@task(name="Nettoyer les articles et controler la qualite")
def nettoyage_qualite():
    logger = get_run_logger()

    articles = charger_articles_bruts()
    resultat = nettoyer(articles)

    bilan = enregistrer_resultats(
        resultat["propres"],
        resultat["rejets"],
    )

    rapport = resultat["rapport"]

    controles = controler(
        resultat["propres"],
        rapport,
    )

    chemin = ecrire_rapport(
        rapport,
        controles,
        dossier="data/rapports",
    )

    logger.info(
        "Qualite : entrees=%s propres=%s rejets=%s taux_rejet=%.2f%%",
        rapport["entrees"],
        bilan["propres"],
        bilan["rejets"],
        rapport["taux_rejet"] * 100,
    )

    for controle in controles:
        if controle["ok"]:
            logger.info("Controle OK : %s", controle)
        else:
            logger.error("Controle ECHEC : %s", controle)

    create_markdown_artifact(
        key="rapport-qualite",
        markdown=rapport_markdown(rapport, controles),
        description="Rapport qualite du dernier passage TD4",
    )

    create_table_artifact(
        key="metriques-qualite",
        table=[
            {
                "source": source,
                "entrees": chiffres["entrees"],
                "gardes": chiffres["gardes"],
                "rejetes": chiffres["rejetes"],
                "taux_rejet_pct": round(
                    chiffres["taux_rejet"] * 100, 2
                ),
            }
            for source, chiffres in rapport["par_source"].items()
        ],
        description="Indicateurs de qualite par source RSS",
    )

    logger.info("Rapport qualite : %s", chemin)

    if notifier_qualite(controles):
        logger.warning("Alerte qualite envoyee par email")
    else:
        logger.info("Aucune nouvelle notification qualite")

    return {
        "rapport": rapport,
        "controles": controles,
        "fichier": str(chemin),
    }
