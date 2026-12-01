"""Compare K-means, HDBSCAN et BERTopic sur un même CSV d'articles propres.

    python -m src.ml.comparer data/articles_propres_24h.csv

Calcule les vecteurs une seule fois (mis en cache dans un .npy à côté du CSV), puis
lance les trois méthodes sur EXACTEMENT les mêmes vecteurs et écrit
rapports/comparaison-clustering.md (+ .json) avec métriques et exemples de thèmes.
"""

from __future__ import annotations

import csv
import hashlib
import json
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

from src.ml.configuration import charger_configuration
from src.ml.embeddings import texte_article, vectoriser_articles
from src.ml.pipeline import produire_themes

# (nom affiché, algorithme, paramètres modifiés par rapport à config/clustering.yaml)
VARIANTES = [
    ("kmeans", "kmeans", {}),
    ("hdbscan", "hdbscan", {}),
    (
        "bertopic_fusion_10",
        "bertopic",
        {"fusion_si_trop": True, "hdbscan": {"min_cluster_size": 5, "min_samples": 3}},
    ),
    (
        "bertopic_mcs5",
        "bertopic",
        {"hdbscan": {"min_cluster_size": 5, "min_samples": 3}},
    ),
    ("bertopic_mcs8 (retenu)", "bertopic", {}),
]


def configuration_variante(configuration: dict, modifs: dict) -> dict:
    bertopic = {**configuration["bertopic"], **modifs}
    return {**configuration, "bertopic": bertopic}


def lire_csv(chemin: Path) -> list[dict]:
    with open(chemin, encoding="utf-8", newline="") as f:
        articles = list(csv.DictReader(f))
    return sorted(
        articles, key=lambda a: (a["publie_le"], a["id"])
    )  # ordre déterministe


def vecteurs_avec_cache(
    articles: list[dict], configuration: dict, chemin_csv: Path
) -> tuple:
    empreinte = hashlib.sha256(
        (
            configuration["embeddings"]["modele"]
            + "".join(texte_article(a) for a in articles)
        ).encode()
    ).hexdigest()[:16]
    cache = chemin_csv.with_name(f"{chemin_csv.stem}.embeddings-{empreinte}.npy")
    if cache.exists():
        return np.load(cache), 0.0, True
    debut = time.perf_counter()
    vecteurs = vectoriser_articles(articles, configuration)
    duree = time.perf_counter() - debut
    np.save(cache, vecteurs)
    return vecteurs, duree, False


def exemples(articles: list[dict], resultat: dict, n: int = 3) -> dict:
    titres: dict[int, list[str]] = {}
    par_id = {a["id"]: a for a in articles}
    for aff in resultat["affectations"]:
        titres.setdefault(aff["cluster_id"], []).append(
            par_id[aff["article_id"]]["titre"]
        )
    return {cid: t[:n] for cid, t in titres.items()}


def rapport_markdown(info: dict, resultats: dict) -> str:
    lignes = [
        "# Comparaison des méthodes de regroupement",
        "",
        (
            f"- Données : `{info['fichier']}` (sha256 `{info['sha256'][:16]}…`), "
            f"{info['nombre_articles']} articles, du {info['debut']} au {info['fin']}"
        ),
        f"- Sources : {info['sources']}",
        (
            f"- Modèle : `{info['modele']}` ({info['dimension']} dimensions), "
            f"vectorisation {info['duree_vectorisation']} s"
            + (" (cache)" if info["cache"] else "")
        ),
        "",
        "## Métriques",
        "",
        "| Méthode | Thèmes | Taille médiane | Bruit | Silhouette | Durée (s) |",
        "|---|---|---|---|---|---|",
    ]
    for algo, r in resultats.items():
        m = r["metriques"]
        sil = "non calculable" if m["silhouette"] is None else m["silhouette"]
        lignes.append(
            f"| {algo} | {m['nombre_themes']} | {m['taille_mediane']} | "
            f"{m['part_bruit']:.0%} | {sil} | {m['duree_secondes']} |"
        )
    for algo, r in resultats.items():
        lignes += ["", f"## {algo} : thèmes produits", ""]
        for th in r["themes"]:
            lignes.append(
                f"- **{th['nom']}** ({th['taille']} articles) — mots-clés : "
                f"{', '.join(th['mots_cles'])}"
            )
            for titre in r["exemples"].get(th["cluster_id"], []):
                lignes.append(f"  - {titre}")
        bruit = r["exemples"].get(-1)
        if bruit:
            lignes.append(
                f"- *Bruit* ({r['metriques']['part_bruit']:.0%}) — ex. : {bruit[0]}"
            )
    return "\n".join(lignes) + "\n"


def main(argv: list[str]) -> int:
    if not argv:
        print("usage : python -m src.ml.comparer <articles.csv>")
        return 2
    chemin = Path(argv[0])
    configuration = charger_configuration()
    articles = lire_csv(chemin)
    vecteurs, duree_vect, cache = vecteurs_avec_cache(articles, configuration, chemin)
    info = {
        "fichier": chemin.name,
        "sha256": hashlib.sha256(chemin.read_bytes()).hexdigest(),
        "nombre_articles": len(articles),
        "debut": min(a["publie_le"] for a in articles),
        "fin": max(a["publie_le"] for a in articles),
        "sources": ", ".join(
            f"{s} {n}" for s, n in Counter(a["source"] for a in articles).most_common()
        ),
        "modele": configuration["embeddings"]["modele"],
        "dimension": configuration["embeddings"]["dimension"],
        "duree_vectorisation": round(duree_vect, 1),
        "cache": cache,
    }
    resultats = {}
    for nom, algo, modifs in VARIANTES:
        conf = configuration_variante(configuration, modifs)
        r = produire_themes(articles, vecteurs, conf, algorithme=algo)
        r["exemples"] = exemples(articles, r)
        resultats[nom] = r
        print(json.dumps({"variante": nom, **r["metriques"]}, ensure_ascii=False))

    dossier = Path("rapports")
    dossier.mkdir(exist_ok=True)
    (dossier / "comparaison-clustering.md").write_text(
        rapport_markdown(info, resultats), encoding="utf-8"
    )
    sortie = {
        "info": info,
        **{
            a: {k: v for k, v in r.items() if k != "exemples"}
            for a, r in resultats.items()
        },
    }
    (dossier / "comparaison-clustering.json").write_text(
        json.dumps(sortie, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )
    print("rapport : rapports/comparaison-clustering.md")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
