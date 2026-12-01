"""Collecte des flux RSS / Atom listés dans sources.csv.

Chaque item est transformé selon le contrat des articles bruts (voir docs/donnees.md) :
id, source, lien, titre, resume, publie_le, recupere_le, rubrique, payload.
On ne garde jamais le texte intégral, les images ni les auteurs.
"""

from __future__ import annotations

import csv
import hashlib
import html
import re
import time
from calendar import timegm
from datetime import UTC, datetime
from pathlib import Path

import feedparser
import httpx

USER_AGENT = "LaGazetteBot/0.1 (+https://github.com/chay-crypto/la-gazette)"
TIMEOUT_S = 15
RESUME_MAX = 500  # nombre maximum de caractères gardés pour le résumé
# Plafond du summary brut dans payload : certains éditeurs y mettent presque tout
# l'article, or on ne stocke jamais le texte intégral.
PAYLOAD_SUMMARY_MAX = 1000

# Champs du flux gardés tels que reçus dans "payload" (pas de content, media, auteur)
CHAMPS_PAYLOAD = ("id", "title", "link", "summary", "published", "updated")

# Statuts possibles d'une collecte de source
OK = "ok"
NON_MODIFIE = "non_modifie"  # HTTP 304 : rien de nouveau depuis le dernier passage
# à réessayer plus tard (réseau, timeout, 429, 5xx)
ERREUR_TRANSITOIRE = "erreur_transitoire"
# compte pour la mise en sommeil (404, 403, flux cassé)
ERREUR_PERMANENTE = "erreur_permanente"

_URL_RE = re.compile(r"https?://\S+")
_TAG_RE = re.compile(r"<[^>]+>")
_SPACES_RE = re.compile(r"\s+")


def charger_sources(chemin: str | Path = "sources.csv") -> list[dict]:
    """Lit sources.csv. Les clés suivent la table sources (nom, type, url_flux)."""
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
                    "url_flux": url.group(0).rstrip('",'),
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


def identifiant(source: str, lien: str) -> str:
    """Identifiant stable d'un article, calculé sur la clé naturelle (source, lien)."""
    return hashlib.sha256(f"{source}|{lien}".encode()).hexdigest()[:16]


def _date_utc(entree) -> str | None:
    """Date de publication (pubDate en RSS, published/updated en Atom) en ISO 8601 UTC."""
    # dict.get : on lit les vrais champs, sans la correspondance dépréciée de feedparser
    t = dict.get(entree, "published_parsed") or dict.get(entree, "updated_parsed")
    if not t:
        return None
    return datetime.fromtimestamp(timegm(t), tz=UTC).isoformat()


def _rubrique(entree) -> str | None:
    """Rubrique : la première catégorie du flux (<category> en RSS, <category term> en Atom)."""
    tags = entree.get("tags") or []
    for tag in tags:
        terme = nettoyer_texte(tag.get("term"))
        if terme:
            return terme
    return None


def _payload(entree) -> dict:
    """Les champs utiles de l'item tels que reçus, sans texte intégral ni image ni auteur."""
    payload = {
        k: dict.get(entree, k)
        for k in CHAMPS_PAYLOAD
        if dict.get(entree, k) is not None
    }
    if isinstance(payload.get("summary"), str):
        payload["summary"] = payload["summary"][:PAYLOAD_SUMMARY_MAX]
    tags = [t.get("term") for t in entree.get("tags") or [] if t.get("term")]
    if tags:
        payload["categories"] = tags
    return payload


def parser_flux_detail(
    contenu: bytes | str, source: dict, recupere_le: str | None = None
) -> tuple[list[dict], int]:
    """Transforme un flux RSS 2.0 ou Atom en articles bruts conformes au contrat.

    Préparation minimale seulement (balises HTML retirées) : le vrai nettoyage
    et les rejets (titre vide, etc.) sont faits au TD 4. Les items sans titre sont
    donc gardés. Seuls les items sans lien sont écartés, car le lien fait partie de
    la clé (source, lien) : ils sont comptés pour apparaître dans les journaux.
    Renvoie (articles, nombre d'items sans lien).
    """
    recupere_le = recupere_le or datetime.now(UTC).isoformat()
    flux = feedparser.parse(contenu)
    articles = []
    sans_lien = 0
    for entree in flux.entries:
        lien = (entree.get("link") or "").strip()
        if not lien:
            sans_lien += 1
            continue
        articles.append(
            {
                "id": identifiant(source["nom"], lien),
                "source": source["nom"],
                "lien": lien,
                "titre": nettoyer_texte(entree.get("title")),
                "resume": nettoyer_texte(entree.get("summary"))[:RESUME_MAX],
                "publie_le": _date_utc(entree),
                "recupere_le": recupere_le,
                "rubrique": _rubrique(entree),
                "payload": _payload(entree),
            }
        )
    return articles, sans_lien


def parser_flux(
    contenu: bytes | str, source: dict, recupere_le: str | None = None
) -> list[dict]:
    """Comme parser_flux_detail, sans le compteur d'items sans lien."""
    return parser_flux_detail(contenu, source, recupere_le)[0]


def entetes_conditionnels(source: dict) -> dict:
    """En-têtes HTTP envoyés pour ne pas retélécharger un flux inchangé."""
    entetes = {"User-Agent": USER_AGENT}
    if source.get("etag"):
        entetes["If-None-Match"] = source["etag"]
    if source.get("last_modified"):
        entetes["If-Modified-Since"] = source["last_modified"]
    return entetes


def classer_statut_http(code: int) -> str:
    """Classe une réponse HTTP : succès, inchangé, erreur à réessayer ou erreur durable."""
    if code == 200:
        return OK
    if code == 304:
        return NON_MODIFIE
    if code in (408, 425, 429) or code >= 500:
        return ERREUR_TRANSITOIRE
    return ERREUR_PERMANENTE


def collecter_source(source: dict, client: httpx.Client | None = None) -> dict:
    """Interroge une source une fois. Ne lève jamais d'exception.

    `source` contient au moins nom et url_flux ; etag et last_modified sont optionnels
    (ils viennent de la table sources). Le résultat renvoie les nouveaux etag et
    last_modified à enregistrer, le statut et les articles parsés.
    """
    debut = time.monotonic()
    resultat = {
        "source": source["nom"],
        "url_flux": source["url_flux"],
        "statut": None,
        "statut_http": None,
        "erreur": None,
        "etag": source.get("etag"),
        "last_modified": source.get("last_modified"),
        "articles": [],
        "items_sans_lien": 0,
    }
    proprietaire = client is None
    client = client or httpx.Client(timeout=TIMEOUT_S, follow_redirects=True)
    try:
        reponse = client.get(source["url_flux"], headers=entetes_conditionnels(source))
        resultat["statut_http"] = reponse.status_code
        resultat["statut"] = classer_statut_http(reponse.status_code)
        if resultat["statut"] == OK:
            resultat["etag"] = reponse.headers.get("ETag") or resultat["etag"]
            resultat["last_modified"] = (
                reponse.headers.get("Last-Modified") or resultat["last_modified"]
            )
            articles, sans_lien = parser_flux_detail(reponse.content, source)
            resultat["articles"] = articles
            resultat["items_sans_lien"] = sans_lien
            if (
                not articles
                and not sans_lien
                and feedparser.parse(reponse.content).bozo
            ):
                resultat["statut"] = ERREUR_PERMANENTE
                resultat["erreur"] = "flux illisible"
        elif resultat["statut"] != NON_MODIFIE:
            resultat["erreur"] = f"HTTP {reponse.status_code}"
    except httpx.HTTPError as e:  # réseau, timeout, DNS : on réessaiera plus tard
        resultat["statut"] = ERREUR_TRANSITOIRE
        resultat["erreur"] = f"{type(e).__name__}: {e}"
    finally:
        if proprietaire:
            client.close()
    resultat["duree_ms"] = round((time.monotonic() - debut) * 1000)
    return resultat
