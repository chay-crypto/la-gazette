"""Nettoyage : articles bruts → articles propres + rejets + rapport de qualité.

Interface avec l'orchestration (Prefect, tables PostgreSQL, métriques, alertes) :
    resultat = nettoyer(charger_articles_bruts())
    resultat["propres"]   -> lignes de la table articles_propres
    resultat["rejets"]    -> lignes de la table rejets
    resultat["rapport"]   -> chiffres du passage (à écrire avec ecrire_rapport)
    controles = controler(resultat["propres"], resultat["rapport"])
Contrat des champs : docs/donnees.md.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

from src.nettoyage.normalisation import normaliser_article
from src.nettoyage.regles import REGLES, DetecteurDoublons, premiere_regle
from src.stockage.brut import DOSSIER_PAR_DEFAUT

TAUX_REJET_MAX = 0.8  # contrôle : une source ne doit pas voir plus de 80 % de rejets
ENTREES_MIN_CONTROLE = (
    5  # sous ce volume, le taux de rejet d'une source n'est pas significatif
)


def charger_articles_bruts(base: str | Path = DOSSIER_PAR_DEFAUT) -> list[dict]:
    """Lit tous les articles de articles_bruts/<source>/<id>.json (ignore les autres JSON)."""
    articles = []
    for chemin in sorted(Path(base).glob("*/*.json")):
        donnees = json.loads(chemin.read_text(encoding="utf-8"))
        if isinstance(donnees, dict) and "id" in donnees and "lien" in donnees:
            articles.append(donnees)
    return articles


def _iso(date: datetime | None) -> str | None:
    return date.isoformat() if date else None


def _ordre(a: dict) -> tuple:
    """Le plus ancien d'abord : en cas de doublon, on garde la première publication."""
    tres_tard = datetime.max.replace(tzinfo=UTC)
    return (a["publie_le"] or tres_tard, a["recupere_le"] or tres_tard, a["id"])


def nettoyer(articles_bruts: list[dict], maintenant: datetime | None = None) -> dict:
    """Applique la normalisation puis les règles R01…R10. Fonction pure (pas d'écriture)."""
    maintenant = maintenant or datetime.now(UTC)
    nettoye_le = maintenant.isoformat()
    normalises = sorted((normaliser_article(b) for b in articles_bruts), key=_ordre)
    doublons = DetecteurDoublons()
    propres, rejets = [], []

    for a in normalises:
        rejet = premiere_regle(a, maintenant) or doublons.verifier(a)
        if rejet:
            regle_id, detail = rejet
            rejets.append(
                {
                    "id": a["id"],
                    "source": a["source"],
                    "lien": a["lien"],
                    "titre": a["titre"],
                    "regle": regle_id,
                    "motif": REGLES[regle_id].nom,
                    "detail": detail,
                    "publie_le": _iso(a["publie_le"]),
                    "nettoye_le": nettoye_le,
                }
            )
            continue
        doublons.ajouter(a)
        propres.append(
            {
                "id": a["id"],
                "source": a["source"],
                "lien": a["lien"],
                "titre": a["titre"],
                "extrait": a["extrait"],
                "rubrique": a["rubrique"],
                "publie_le": _iso(a["publie_le"]),
                "recupere_le": _iso(a["recupere_le"]),
                "titre_normalise": a["titre_normalise"],
                "nettoye_le": nettoye_le,
            }
        )

    return {
        "propres": propres,
        "rejets": rejets,
        "rapport": construire_rapport(normalises, rejets, maintenant),
    }


def construire_rapport(
    normalises: list[dict], rejets: list[dict], maintenant: datetime
) -> dict:
    """Combien d'items entrés, gardés, rejetés par règle et par source, top 5 des rejets."""
    entrees_par_source = Counter(a["source"] for a in normalises)
    rejets_par_source: dict[str, Counter] = defaultdict(Counter)
    for r in rejets:
        rejets_par_source[r["source"]][r["regle"]] += 1

    par_source = {}
    for source, entrees in sorted(entrees_par_source.items()):
        nb_rejets = sum(rejets_par_source[source].values())
        par_source[source] = {
            "entrees": entrees,
            "gardes": entrees - nb_rejets,
            "rejetes": nb_rejets,
            "taux_rejet": round(nb_rejets / entrees, 3),
            "par_regle": dict(rejets_par_source[source].most_common()),
        }

    par_regle = Counter(r["regle"] for r in rejets)
    top = []
    for regle_id, nombre in par_regle.most_common(5):
        exemples = [
            r["titre"] or "(titre vide)" for r in rejets if r["regle"] == regle_id
        ][:3]
        top.append(
            {
                "regle": regle_id,
                "motif": REGLES[regle_id].nom,
                "nombre": nombre,
                "exemples": exemples,
            }
        )

    total = len(normalises)
    return {
        "date": maintenant.date().isoformat(),
        "genere_le": maintenant.isoformat(),
        "entrees": total,
        "gardes": total - len(rejets),
        "rejetes": len(rejets),
        "taux_rejet": round(len(rejets) / total, 3) if total else 0.0,
        "par_regle": {rid: par_regle.get(rid, 0) for rid in REGLES},
        "par_source": par_source,
        "top_rejets": top,
    }


def controler(
    propres: list[dict], rapport: dict, maintenant: datetime | None = None
) -> list[dict]:
    """Contrôles de données : des faits vérifiés sur les données réelles après un passage.

    Renvoie une liste de {nom, ok, valeur, seuil}. L'orchestrateur publie ces chiffres
    en métriques et alerte quand un contrôle est faux.
    """
    maintenant = maintenant or datetime.now(UTC)
    futures = sum(
        1
        for p in propres
        if p["publie_le"] and datetime.fromisoformat(p["publie_le"]) > maintenant
    )
    titres_vides = sum(1 for p in propres if not p["titre"].strip())
    cles = [(p["source"], p["lien"]) for p in propres]
    doublons = len(cles) - len(set(cles))
    sources_trop_rejetees = {
        source: s["taux_rejet"]
        for source, s in rapport["par_source"].items()
        if s["entrees"] >= ENTREES_MIN_CONTROLE and s["taux_rejet"] > TAUX_REJET_MAX
    }
    return [
        {
            "nom": "aucune_date_future",
            "ok": futures == 0,
            "valeur": futures,
            "seuil": 0,
        },
        {
            "nom": "aucun_titre_vide",
            "ok": titres_vides == 0,
            "valeur": titres_vides,
            "seuil": 0,
        },
        {
            "nom": "aucun_doublon_source_lien",
            "ok": doublons == 0,
            "valeur": doublons,
            "seuil": 0,
        },
        {
            "nom": "taux_rejet_par_source",
            "ok": not sources_trop_rejetees,
            "valeur": sources_trop_rejetees,
            "seuil": TAUX_REJET_MAX,
        },
    ]


def rapport_markdown(rapport: dict, controles: list[dict] | None = None) -> str:
    """Rapport lisible : le chiffre qui compte en premier, puis le détail."""
    lignes = [
        f"# Rapport qualité du {rapport['date']}",
        "",
        (
            f"**{rapport['entrees']} articles entrés, {rapport['gardes']} gardés, "
            f"{rapport['rejetes']} rejetés ({rapport['taux_rejet']:.0%}).**"
        ),
        "",
        "## Rejets par règle",
        "",
        "| Règle | Motif | Rejets |",
        "|---|---|---|",
    ]
    for regle_id, nombre in rapport["par_regle"].items():
        lignes.append(f"| `{regle_id}` | {REGLES[regle_id].nom} | {nombre} |")
    lignes += [
        "",
        "## Par source",
        "",
        "| Source | Entrés | Gardés | Rejetés | Taux de rejet | Règles |",
        "|---|---|---|---|---|---|",
    ]
    for source, s in rapport["par_source"].items():
        regles = ", ".join(f"{r} : {n}" for r, n in s["par_regle"].items()) or "-"
        lignes.append(
            f"| {source} | {s['entrees']} | {s['gardes']} | {s['rejetes']} | "
            f"{s['taux_rejet']:.0%} | {regles} |"
        )
    lignes += ["", "## Les cinq rejets les plus fréquents", ""]
    for t in rapport["top_rejets"]:
        exemples = " ; ".join(f"« {e} »" for e in t["exemples"])
        lignes.append(
            f"- `{t['regle']}` ({t['motif']}) : {t['nombre']} rejets. Exemples : {exemples}"
        )
    if not rapport["top_rejets"]:
        lignes.append("- Aucun rejet.")
    if controles is not None:
        lignes += [
            "",
            "## Contrôles de données",
            "",
            "| Contrôle | Résultat | Valeur | Seuil |",
            "|---|---|---|---|",
        ]
        for c in controles:
            lignes.append(
                f"| {c['nom']} | {'OK' if c['ok'] else 'ÉCHEC'} | {c['valeur']} | {c['seuil']} |"
            )
    return "\n".join(lignes) + "\n"


def ecrire_rapport(
    rapport: dict, controles: list[dict] | None = None, dossier: str | Path = "rapports"
) -> Path:
    """Archive le rapport : rapports/qualite-AAAA-MM-JJ.md (+ la même chose en .json)."""
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    chemin = dossier / f"qualite-{rapport['date']}.md"
    chemin.write_text(rapport_markdown(rapport, controles), encoding="utf-8")
    donnees = {**rapport, "controles": controles}
    chemin.with_suffix(".json").write_text(
        json.dumps(donnees, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return chemin
