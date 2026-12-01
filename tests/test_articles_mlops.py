
"""Tests de la selection et de la tracabilite MLOps."""

from datetime import UTC, datetime, timedelta, timezone

import pytest

from src.stockage.articles import (
    calculer_hash_entree,
    creer_instantane,
    definir_fenetre_24h,
)


def exemple_articles():
    date = datetime(2026, 12, 1, 8, 0, tzinfo=UTC)

    return [
        {
            "id": "0000000000000001",
            "source": "Source A",
            "titre": "Actualite economique",
            "extrait": "Evolution des prix.",
            "publie_le": date,
        },
        {
            "id": "0000000000000002",
            "source": "Source B",
            "titre": "Actualite internationale",
            "extrait": "Relations diplomatiques.",
            "publie_le": date + timedelta(hours=1),
        },
    ]


def test_fenetre_24h():
    fin = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)

    debut, resultat_fin = definir_fenetre_24h(fin)

    assert resultat_fin == fin
    assert resultat_fin - debut == timedelta(hours=24)


def test_conversion_utc():
    fin = datetime(
        2026, 12, 1, 13, 0,
        tzinfo=timezone(timedelta(hours=1)),
    )

    _, resultat_fin = definir_fenetre_24h(fin)

    assert resultat_fin.hour == 12
    assert resultat_fin.tzinfo == UTC


def test_refus_date_sans_fuseau():
    with pytest.raises(ValueError):
        definir_fenetre_24h(datetime(2026, 12, 1))


def test_hash_deterministe():
    articles = exemple_articles()

    assert calculer_hash_entree(articles) == calculer_hash_entree(
        articles
    )


def test_hash_independant_ordre():
    articles = exemple_articles()

    assert calculer_hash_entree(articles) == calculer_hash_entree(
        list(reversed(articles))
    )


def test_hash_change_si_contenu_modifie():
    articles = exemple_articles()
    hash_initial = calculer_hash_entree(articles)

    articles[0]["titre"] = "Nouveau titre"

    assert calculer_hash_entree(articles) != hash_initial


def test_hash_longueur():
    assert len(calculer_hash_entree(exemple_articles())) == 64


def test_instantane_serialisable():
    instantane = creer_instantane(exemple_articles())

    assert isinstance(instantane[0]["publie_le"], str)
    assert instantane[0]["publie_le"].endswith("+00:00")


def test_liste_vide():
    assert creer_instantane([]) == []
    assert len(calculer_hash_entree([])) == 64
