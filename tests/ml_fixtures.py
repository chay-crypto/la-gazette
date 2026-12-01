"""Faux articles et faux vecteurs pour tester le ML sans télécharger le modèle."""

import numpy as np

SUJETS = {
    "sarkozy": "Procès Sarkozy : la cour d'appel rend son arrêt sur le financement libyen",
    "budget": "Budget 2027 : le Sénat vote le projet de loi de finances et les économies",
    "rugby": "Rugby : le XV de France prépare le Tournoi avec Dupont et Bielle-Biarrey",
}
DIMENSION = 384


def faux_articles(par_sujet: int = 10, isoles: int = 3) -> list[dict]:
    articles = []
    for sujet, titre in SUJETS.items():
        for i in range(par_sujet):
            articles.append(
                {"id": f"{sujet}{i:02d}", "titre": f"{titre} ({i})", "extrait": None}
            )
    for i in range(isoles):
        articles.append(
            {
                "id": f"isole{i}",
                "titre": f"Fait divers sans rapport numéro {i}",
                "extrait": "",
            }
        )
    return articles


def faux_encodeur(textes: list[str]) -> np.ndarray:
    """Un axe par sujet + un peu de bruit : les articles d'un même sujet sont proches."""
    rng = np.random.default_rng(0)
    vecteurs = rng.normal(0, 0.05, (len(textes), DIMENSION))
    for k, t in enumerate(textes):
        for axe, mot in enumerate(["Sarkozy", "Budget", "Rugby"]):
            if mot in t:
                vecteurs[k, axe] += 1.0
        if "sans rapport" in t:
            vecteurs[k, 10 + k % 300] += 1.0  # chaque isolé dans sa propre direction
    return vecteurs / np.linalg.norm(vecteurs, axis=1, keepdims=True)
