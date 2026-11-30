"""Collecte des flux RSS listés dans sources.csv.

On ne garde que les champs autorisés : titre, extrait, lien, date (+ la source).
Jamais le texte complet de l'article.
"""

from __future__ import annotations

import csv
import html
import re
from calendar import timegm
from datetime import datetime, timezone
from pathlib import Path

import feedparser
import httpx

USER_AGENT = "LaGazetteBot/0.1 (+https://github.com/chay-crypto/la-gazette)"
TIMEOUT_S = 15
EXTRAIT_MAX = 500  # nombre maximum de caractères gardés pour l'extrait

_URL_RE = re.compile(r"https?://\S+")
_TAG_RE = re.compile(r"<[^>]+>")
_SPACES_RE = re.compile(r"\s+")


def charger_sources(chemin: str | Path = "sources.csv") -> list[dict]:
    """Lit sources.csv et renvoie une liste de sources avec leur URL de flux."""
    sources = []
    with open(chemin, encoding="utf-8", newline="") as f:
        for ligne in csv.DictReader(f):
            url = _URL_RE.search(ligne["acces"])
            if not url:
                continue  # source sans URL exploitable : ignorée
            sources.append(
                {
                    "nom": ligne["nom"].strip(),
                    "type": ligne["type"].strip(),
                    "region": ligne["region"].strip(),
                    "url": url.group(0).rstrip('",'),
                }
            )
    return sources


def nettoyer_texte(texte: str | None) -> str:
    """Retire les balises HTML, décode les entités et normalise les espaces."""
    if not texte:
        return ""
    texte = _TAG_RE.sub(" ", texte)
    texte = html.unescape(texte)
    return _SPACES_RE.sub(" ", texte).strip()


def _date_utc(entree) -> str | None:
    """Date de publication en ISO 8601 UTC, ou None si absente."""
    t = entree.get("published_parsed") or entree.get("updated_parsed")
    if not t:
        return None
    return datetime.fromtimestamp(timegm(t), tz=timezone.utc).isoformat()


def parser_flux(contenu: bytes | str, source: dict) -> list[dict]:
    """Transforme le contenu d'un flux RSS en articles (champs autorisés uniquement)."""
    flux = feedparser.parse(contenu)
    articles = []
    for entree in flux.entries:
        lien = (entree.get("link") or "").strip()
        titre = nettoyer_texte(entree.get("title"))
        if not lien or not titre:
            continue  # article inutilisable sans titre ni lien
        articles.append(
            {
                "source": source["nom"],
                "type": source["type"],
                "titre": titre,
                "extrait": nettoyer_texte(entree.get("summary"))[:EXTRAIT_MAX],
                "lien": lien,
                "date_publication": _date_utc(entree),
            }
        )
    return articles


def telecharger(url: str, client: httpx.Client | None = None) -> httpx.Response:
    """Télécharge un flux en s'identifiant avec notre User-Agent."""
    if client is None:
        with httpx.Client(timeout=TIMEOUT_S, follow_redirects=True) as c:
            return c.get(url, headers={"User-Agent": USER_AGENT})
    return client.get(url, headers={"User-Agent": USER_AGENT})


def collecter_source(source: dict, client: httpx.Client | None = None) -> dict:
    """Collecte une source. Ne lève jamais d'exception : l'erreur est renvoyée."""
    resultat = {
        "source": source["nom"],
        "url": source["url"],
        "collecte_a": datetime.now(timezone.utc).isoformat(),
        "statut_http": None,
        "erreur": None,
        "articles": [],
        "nb_articles": 0,
    }
    try:
        reponse = telecharger(source["url"], client)
        resultat["statut_http"] = reponse.status_code
        if reponse.status_code != 200:
            resultat["erreur"] = f"HTTP {reponse.status_code}"
            return resultat
        resultat["articles"] = parser_flux(reponse.content, source)
    except (
        httpx.HTTPError,
        ValueError,
    ) as e:  # une source en panne ne doit pas arrêter les autres
        resultat["erreur"] = f"{type(e).__name__}: {e}"
    resultat["nb_articles"] = len(resultat["articles"])
    return resultat


def collecter_tout(
    sources: list[dict], client: httpx.Client | None = None
) -> list[dict]:
    """Collecte toutes les sources, une par une."""
    return [collecter_source(s, client) for s in sources]
