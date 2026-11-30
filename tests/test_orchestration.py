"""Tests de la reprise sur erreur transitoire."""

from unittest.mock import patch

from src.orchestration.collecte import collecter_avec_backoff

SOURCE = {"nom": "Journal test"}


def test_backoff_puis_reussite():
    with (
        patch(
            "src.orchestration.collecte.collecter_et_stocker",
            side_effect=[
                {"statut": "erreur_transitoire"},
                {"statut": "erreur_transitoire"},
                {"statut": "ok"},
            ],
        ) as collecte,
        patch("src.orchestration.collecte.time.sleep") as attente,
    ):
        bilan = collecter_avec_backoff(SOURCE)

    assert bilan["statut"] == "ok"
    assert collecte.call_count == 3
    assert [c.args[0] for c in attente.call_args_list] == [2, 4]


def test_erreur_permanente_sans_retry():
    with (
        patch(
            "src.orchestration.collecte.collecter_et_stocker",
            return_value={"statut": "erreur_permanente"},
        ) as collecte,
        patch("src.orchestration.collecte.time.sleep") as attente,
    ):
        bilan = collecter_avec_backoff(SOURCE)

    assert bilan["statut"] == "erreur_permanente"
    assert collecte.call_count == 1
    attente.assert_not_called()


def test_backoff_nombre_maximal_tentatives():
    with (
        patch(
            "src.orchestration.collecte.collecter_et_stocker",
            return_value={"statut": "erreur_transitoire"},
        ) as collecte,
        patch("src.orchestration.collecte.time.sleep") as attente,
    ):
        bilan = collecter_avec_backoff(SOURCE)

    assert bilan["statut"] == "erreur_transitoire"
    assert collecte.call_count == 3
    assert attente.call_count == 2
