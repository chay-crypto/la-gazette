
"""Envoi des alertes qualite par email via SMTP."""

import json
import os
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path


def envoyer_email(sujet: str, contenu: str) -> bool:
    """Envoie un email aux destinataires configures."""

    actif = os.getenv(
        "ALERTES_EMAIL_ACTIVE", "false"
    ).lower() == "true"

    if not actif:
        return False

    hote = os.getenv("SMTP_HOST", "smtp.gmail.com")
    port = int(os.getenv("SMTP_PORT", "587"))
    utilisateur = os.getenv("SMTP_USER", "")
    mot_de_passe = os.getenv("SMTP_PASSWORD", "")

    destinataires = [
        adresse.strip()
        for adresse in os.getenv("SMTP_RECIPIENTS", "").split(",")
        if adresse.strip()
    ]

    if not utilisateur or not mot_de_passe or not destinataires:
        raise ValueError("Configuration SMTP incomplete")

    message = EmailMessage()
    message["Subject"] = sujet
    message["From"] = utilisateur
    message["To"] = ", ".join(destinataires)
    message.set_content(contenu)

    contexte = ssl.create_default_context()

    with smtplib.SMTP(hote, port, timeout=30) as serveur:
        serveur.ehlo()
        serveur.starttls(context=contexte)
        serveur.ehlo()
        serveur.login(utilisateur, mot_de_passe)
        refus = serveur.send_message(message)

        if refus:
            raise RuntimeError("Certains destinataires ont ete refuses")

    return True


def envoyer_alerte_qualite(controles: list[dict]) -> bool:
    """Envoie une alerte si un controle qualite echoue."""

    echecs = [
        controle
        for controle in controles
        if not controle["ok"]
    ]

    if not echecs:
        return False

    lignes = [
        "Bonjour,",
        "",
        "Une anomalie a ete detectee dans le pipeline La Gazette.",
        "",
        "Controles en echec :",
    ]

    for controle in echecs:
        lignes.extend([
            "",
            f"Controle : {controle['nom']}",
            f"Valeur : {controle['valeur']}",
            f"Seuil : {controle['seuil']}",
        ])

    lignes.extend([
        "",
        "Consultez le rapport qualite dans Prefect.",
        "http://localhost:4200",
        "",
        "La Gazette - M2Ops",
        "Notification automatique",
    ])

    return envoyer_email(
        "[LA GAZETTE] Alerte qualite",
        "\n".join(lignes),
    )

def notifier_qualite(
    controles: list[dict],
    fichier_etat: str = "data/alertes/etat_qualite.json",
) -> bool:
    """Notifie uniquement les nouvelles anomalies."""

    chemin = Path(fichier_etat)

    anomalies = set()

    for controle in controles:
        if controle["ok"]:
            continue

        valeur = controle["valeur"]

        if isinstance(valeur, dict) and valeur:
            for source in valeur:
                anomalies.add(f"{controle['nom']}:{source}")
        else:
            anomalies.add(controle["nom"])

    precedentes = set()

    if chemin.exists():
        precedentes = set(
            json.loads(chemin.read_text(encoding="utf-8"))
        )

    nouvelles = anomalies - precedentes
    envoye = False

    if nouvelles:
        envoye = envoyer_alerte_qualite(controles)

        if not envoye:
            return False

    chemin.parent.mkdir(parents=True, exist_ok=True)

    temporaire = chemin.with_suffix(".tmp")
    temporaire.write_text(
        json.dumps(sorted(anomalies)),
        encoding="utf-8",
    )
    temporaire.replace(chemin)

    return envoye
