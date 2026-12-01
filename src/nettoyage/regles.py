"""Règles d'exclusion : ce qui n'a rien à faire dans la gazette.

Chaque règle a un identifiant stable (R01_publi, R02_horoscope…) pour que le rapport
compte les rejets par règle. Les mots-clés sont dans des listes lisibles ci-dessous :
on règle une règle trop gourmande en modifiant sa liste, pas le code.
Toutes les comparaisons se font sur des textes en minuscules, sans accents ni ponctuation.
Documentation de chaque règle : docs/qualite.md.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta

from src.nettoyage.normalisation import a_encodage_casse, titre_comparable

# --- Listes de mots-clés (minuscules, sans accents) -----------------------------

PUBLI = [
    "publi reportage",
    "publireportage",
    "contenu partenaire",
    "contenu sponsorise",
    "article sponsorise",
    "en partenariat avec",
    "communique de presse",
    "code promo",
    "bon plan",
    "bons plans",
    "vente flash",
]
HOROSCOPE = ["horoscope", "astrologie", "astrologique", "votre signe"]
PROGRAMME_TV = [
    "programme tv",
    "programme tele",
    "ce soir a la tele",
    "ce soir a la tv",
    "a la tele ce soir",
    "que regarder ce soir",
    "quel film regarder",
]
JEUX = [
    "jeu concours",
    "a gagner",
    "gagnez",
    "mots croises",
    "mots fleches",
    "sudoku",
    "quiz",
    "testez vos connaissances",
    "resultat du loto",
    "resultats du loto",
    "tirage du loto",
    "euromillions",
    "keno",
]

# Variables de gabarit laissées telles quelles par le site de l'éditeur ($content.Title, {{ titre }})
GABARIT = re.compile(r"\$[A-Za-z_]+\.[A-Za-z_]+|\{\{.*?\}\}|%[A-Z_]{3,}%")

TITRE_MIN = 3  # caractères : en dessous, le titre est considéré comme vide
TOLERANCE_FUTUR = timedelta(minutes=15)  # décalage d'horloge accepté côté éditeur
SEUIL_JACCARD = 0.8  # similarité des mots du titre au-delà de laquelle c'est un doublon
MOTS_MIN_JACCARD = 4  # en dessous, les titres sont trop courts pour être comparés


def _contient(texte: str, mots: list[str]) -> str | None:
    """Renvoie le premier mot-clé trouvé (mot entier) dans le texte, sinon None."""
    for mot in mots:
        if re.search(rf"\b{re.escape(mot)}\b", texte):
            return mot
    return None


def _texte(article: dict, avec_extrait: bool = False) -> str:
    morceaux = [
        article["titre_normalise"],
        titre_comparable(article.get("rubrique") or ""),
    ]
    if avec_extrait:
        morceaux.append(titre_comparable(article.get("extrait") or ""))
    return " | ".join(morceaux)


@dataclass(frozen=True)
class Regle:
    id: str
    nom: str
    ecarte: str
    pourquoi: str


REGLES = {
    r.id: r
    for r in [
        Regle(
            "R01_publi",
            "Publi-reportage",
            "contenus sponsorisés, partenaires, bons plans",
            "de la publicité, pas de l'information",
        ),
        Regle(
            "R02_horoscope",
            "Horoscope",
            "horoscopes et astrologie",
            "ni une actualité ni un thème",
        ),
        Regle(
            "R03_programme_tv",
            "Programme TV",
            "programmes et sélections télé du soir",
            "un service, pas une actualité",
        ),
        Regle(
            "R04_jeux",
            "Jeux et concours",
            "jeux, concours, quiz, résultats de loterie",
            "pas de l'information",
        ),
        Regle(
            "R05_titre_vide",
            "Titre vide",
            "articles sans titre exploitable",
            "impossible à classer ou à afficher",
        ),
        Regle(
            "R06_date_future",
            "Date dans le futur",
            "date de publication après maintenant",
            "date fausse : fausserait la fenêtre de 24 h",
        ),
        Regle(
            "R07_date_absente",
            "Date absente",
            "articles sans date de publication",
            "impossible de savoir s'il a moins de 24 h",
        ),
        Regle(
            "R08_encodage",
            "Encodage cassé",
            "textes encore illisibles (Ã©) après réparation",
            "illisible dans la gazette",
        ),
        Regle(
            "R09_doublon_exact",
            "Doublon exact",
            "même titre qu'un article déjà gardé",
            "dépêche reprise à l'identique par plusieurs titres",
        ),
        Regle(
            "R10_doublon_approx",
            "Doublon approximatif",
            f"titre presque identique (Jaccard ≥ {SEUIL_JACCARD}) à un article gardé",
            "même dépêche légèrement réécrite",
        ),
        Regle(
            "R11_titre_gabarit",
            "Titre de gabarit",
            "titres non remplis par le site ($content.TitleNoTags)",
            "le flux publie une variable à la place du vrai titre",
        ),
    ]
}


# --- Règles sur un article seul ------------------------------------------------
# Chaque fonction renvoie un détail (str) si l'article doit être rejeté, sinon None.


def r01_publi(a: dict, maintenant: datetime) -> str | None:
    mot = _contient(_texte(a, avec_extrait=True), PUBLI)
    return f"mot-clé « {mot} »" if mot else None


def r02_horoscope(a: dict, maintenant: datetime) -> str | None:
    mot = _contient(_texte(a), HOROSCOPE)
    return f"mot-clé « {mot} »" if mot else None


def r03_programme_tv(a: dict, maintenant: datetime) -> str | None:
    mot = _contient(_texte(a), PROGRAMME_TV)
    return f"mot-clé « {mot} »" if mot else None


def r04_jeux(a: dict, maintenant: datetime) -> str | None:
    mot = _contient(_texte(a), JEUX)
    return f"mot-clé « {mot} »" if mot else None


def r05_titre_vide(a: dict, maintenant: datetime) -> str | None:
    return "titre vide" if len(a["titre"]) < TITRE_MIN else None


def r11_titre_gabarit(a: dict, maintenant: datetime) -> str | None:
    trouve = GABARIT.search(a["titre"])
    return f"variable « {trouve.group()} » dans le titre" if trouve else None


def r06_date_future(a: dict, maintenant: datetime) -> str | None:
    date = a["publie_le"]
    if date and date > maintenant + TOLERANCE_FUTUR:
        return f"publié le {date.isoformat()}"
    return None


def r07_date_absente(a: dict, maintenant: datetime) -> str | None:
    return "pas de date de publication" if a["publie_le"] is None else None


def r08_encodage(a: dict, maintenant: datetime) -> str | None:
    for champ in ("titre", "extrait"):
        if a_encodage_casse(a.get(champ) or ""):
            return f"encodage cassé dans {champ}"
    return None


# Ordre d'application : le premier motif trouvé est celui gardé dans `rejets`.
REGLES_ARTICLE = [
    ("R05_titre_vide", r05_titre_vide),
    ("R11_titre_gabarit", r11_titre_gabarit),
    ("R08_encodage", r08_encodage),
    ("R07_date_absente", r07_date_absente),
    ("R06_date_future", r06_date_future),
    ("R01_publi", r01_publi),
    ("R02_horoscope", r02_horoscope),
    ("R03_programme_tv", r03_programme_tv),
    ("R04_jeux", r04_jeux),
]


def premiere_regle(a: dict, maintenant: datetime) -> tuple[str, str] | None:
    """(id de règle, détail) de la première règle qui rejette l'article, sinon None."""
    for regle_id, regle in REGLES_ARTICLE:
        detail = regle(a, maintenant)
        if detail:
            return regle_id, detail
    return None


# --- Doublons : comparaison entre articles ------------------------------------


def jaccard(a: str, b: str) -> float:
    """Similarité de Jaccard entre les ensembles de mots de deux textes (0 à 1)."""
    mots_a, mots_b = set(a.split()), set(b.split())
    if not mots_a or not mots_b:
        return 0.0
    return len(mots_a & mots_b) / len(mots_a | mots_b)


class DetecteurDoublons:
    """Garde en mémoire les titres déjà acceptés et signale les doublons."""

    def __init__(self, seuil: float = SEUIL_JACCARD):
        self.seuil = seuil
        self.titres: dict[str, str] = {}  # titre normalisé -> id de l'article gardé

    def verifier(self, a: dict) -> tuple[str, str] | None:
        titre = a["titre_normalise"]
        if titre in self.titres:
            return "R09_doublon_exact", f"même titre que {self.titres[titre]}"
        if len(titre.split()) >= MOTS_MIN_JACCARD:
            for autre, autre_id in self.titres.items():
                if len(autre.split()) < MOTS_MIN_JACCARD:
                    continue
                score = jaccard(titre, autre)
                if score >= self.seuil:
                    return "R10_doublon_approx", f"Jaccard {score:.2f} avec {autre_id}"
        return None

    def ajouter(self, a: dict) -> None:
        self.titres[a["titre_normalise"]] = a["id"]
