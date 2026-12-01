"""Normalisation des articles bruts : une fonction pure par transformation.

Chaque fonction prend une valeur et en renvoie une nouvelle, sans effet de bord :
elles se testent une par une et s'enchaînent dans `normaliser_article`.
"""

from __future__ import annotations

import html
import re
import unicodedata
from datetime import UTC, datetime

EXTRAIT_MAX = 300  # longueur maximale de l'extrait gardé dans articles_propres

_TAG_RE = re.compile(r"<[^>]+>")
_ESPACES_RE = re.compile(r"\s+")
_PONCTUATION_RE = re.compile(r"[^\w\s]")
# Marqueurs typiques d'un texte UTF-8 relu en latin-1 : « Ã© » au lieu de « é »
_MOJIBAKE_RE = re.compile(r"Ã[\x80-\xbf]|Â[\x80-\xbf]|â€")


def retirer_html(texte: str) -> str:
    """Supprime les balises HTML (<p>, <b>, <br/>…)."""
    return _TAG_RE.sub(" ", texte or "")


def decoder_entites(texte: str) -> str:
    """Décode les entités HTML : &amp; → &, &#8217; → ’, &nbsp; → espace."""
    return html.unescape(texte or "").replace("\xa0", " ")


def a_encodage_casse(texte: str) -> bool:
    """Vrai si le texte contient des traces d'encodage cassé (Ã©, â€™…)."""
    return bool(_MOJIBAKE_RE.search(texte or ""))


def reparer_encodage(texte: str) -> str:
    """Répare un texte UTF-8 qui a été lu comme du latin-1 (« Ã© » → « é »).

    Si la réparation échoue, le texte est renvoyé tel quel (la règle d'exclusion
    sur l'encodage le rejettera ensuite).
    """
    if not a_encodage_casse(texte):
        return texte
    for codec in ("cp1252", "latin-1"):
        try:
            repare = texte.encode(codec).decode("utf-8")
        except (UnicodeEncodeError, UnicodeDecodeError):
            continue
        if not a_encodage_casse(repare):
            return repare
    return texte


def normaliser_espaces(texte: str) -> str:
    """Remplace tous les blancs (retours à la ligne, tabulations…) par un seul espace."""
    return _ESPACES_RE.sub(" ", texte or "").strip()


def normaliser_unicode(texte: str) -> str:
    """Forme Unicode canonique (NFC) : « é » écrit d'une seule façon."""
    return unicodedata.normalize("NFC", texte or "")


def borner_extrait(texte: str, longueur: int = EXTRAIT_MAX) -> str:
    """Coupe l'extrait à `longueur` caractères, sur un mot entier, avec « … »."""
    if len(texte) <= longueur:
        return texte
    coupe = texte[:longueur].rsplit(" ", 1)[0].rstrip(" ,;:.")
    return coupe + "…"


def date_utc(valeur: str | None) -> datetime | None:
    """Lit une date ISO 8601 et la renvoie en UTC (None si absente ou illisible)."""
    if not valeur:
        return None
    try:
        date = datetime.fromisoformat(valeur)
    except ValueError:
        return None
    if date.tzinfo is None:
        date = date.replace(tzinfo=UTC)  # date sans fuseau : considérée comme UTC
    return date.astimezone(UTC)


def nettoyer_texte(texte: str | None) -> str:
    """Enchaîne les transformations de texte dans le bon ordre."""
    texte = decoder_entites(texte or "")
    texte = retirer_html(texte)
    texte = reparer_encodage(texte)
    texte = normaliser_unicode(texte)
    return normaliser_espaces(texte)


def titre_comparable(titre: str) -> str:
    """Forme du titre pour comparer deux articles : minuscules, sans accents ni ponctuation."""
    sans_accents = unicodedata.normalize("NFKD", titre.lower())
    sans_accents = "".join(c for c in sans_accents if not unicodedata.combining(c))
    return normaliser_espaces(_PONCTUATION_RE.sub(" ", sans_accents))


def normaliser_article(brut: dict) -> dict:
    """Article brut (contrat articles_bruts) → champs normalisés, sans rien rejeter."""
    titre = nettoyer_texte(brut.get("titre"))
    return {
        "id": brut["id"],
        "source": brut["source"],
        "lien": (brut.get("lien") or "").strip(),
        "titre": titre,
        "extrait": borner_extrait(nettoyer_texte(brut.get("resume"))),
        "rubrique": nettoyer_texte(brut.get("rubrique")) or None,
        "publie_le": date_utc(brut.get("publie_le")),
        "recupere_le": date_utc(brut.get("recupere_le")),
        "titre_normalise": titre_comparable(titre),
    }
