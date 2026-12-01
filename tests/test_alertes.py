
"""Tests des notifications qualite sans envoi reel de mail."""

from unittest.mock import patch

from src.monitoring.alertes import (
    envoyer_alerte_qualite,
    envoyer_email,
    notifier_qualite,
)


def controle_ok():
    return {
        "nom": "taux_rejet_par_source",
        "ok": True,
        "valeur": {},
        "seuil": 0.8,
    }


def controle_echec():
    return {
        "nom": "taux_rejet_par_source",
        "ok": False,
        "valeur": {"SOURCE_TEST": 0.85},
        "seuil": 0.8,
    }


def test_email_desactive(monkeypatch):
    monkeypatch.setenv("ALERTES_EMAIL_ACTIVE", "false")

    with patch("src.monitoring.alertes.smtplib.SMTP") as smtp:
        assert envoyer_email("Test", "Message") is False
        smtp.assert_not_called()


def test_aucune_alerte_si_controles_ok():
    with patch("src.monitoring.alertes.envoyer_email") as email:
        assert envoyer_alerte_qualite([controle_ok()]) is False
        email.assert_not_called()


def test_alerte_si_controle_echec():
    with patch(
        "src.monitoring.alertes.envoyer_email",
        return_value=True,
    ) as email:
        assert envoyer_alerte_qualite([controle_echec()]) is True
        email.assert_called_once()


def test_alerte_non_repetitive(tmp_path):
    fichier = str(tmp_path / "etat.json")

    with patch(
        "src.monitoring.alertes.envoyer_alerte_qualite",
        return_value=True,
    ) as email:
        assert notifier_qualite([controle_echec()], fichier) is True
        assert notifier_qualite([controle_echec()], fichier) is False
        email.assert_called_once()


def test_nouvelle_alerte_apres_retour_normal(tmp_path):
    fichier = str(tmp_path / "etat.json")

    with patch(
        "src.monitoring.alertes.envoyer_alerte_qualite",
        return_value=True,
    ) as email:
        assert notifier_qualite([controle_echec()], fichier) is True
        assert notifier_qualite([controle_ok()], fichier) is False
        assert notifier_qualite([controle_echec()], fichier) is True
        assert email.call_count == 2


def test_envoi_non_confirme_reessayable(tmp_path):
    fichier = str(tmp_path / "etat.json")

    with patch(
        "src.monitoring.alertes.envoyer_alerte_qualite",
        side_effect=[False, True],
    ) as email:
        assert notifier_qualite([controle_echec()], fichier) is False
        assert notifier_qualite([controle_echec()], fichier) is True
        assert email.call_count == 2
