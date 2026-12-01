"""Exploration des vrais articles bruts pour trouver les pollueurs : python -m src.nettoyage.explorer

Affiche les rejets du nettoyage, regroupés par règle, avec des exemples réels.
Sert à écrire docs/qualite.md avec de vrais exemples et à repérer les règles
trop gourmandes (un vrai article rejeté) ou trop laxistes (un pollueur gardé).
"""

from collections import Counter

from src.nettoyage.nettoyage import charger_articles_bruts, nettoyer


def main() -> None:
    resultat = nettoyer(charger_articles_bruts())
    rapport = resultat["rapport"]
    print(
        f"{rapport['entrees']} entrés, {rapport['gardes']} gardés, {rapport['rejetes']} rejetés\n"
    )

    for regle_id, nombre in rapport["par_regle"].items():
        if not nombre:
            continue
        print(f"=== {regle_id} ({nombre}) ===")
        for r in [r for r in resultat["rejets"] if r["regle"] == regle_id][:5]:
            print(f"  [{r['source']}] {r['titre'] or '(vide)'}  ->  {r['detail']}")
            print(f"      {r['lien']}")
        print()

    print("=== Rubriques des articles gardés (pour repérer d'autres pollueurs) ===")
    for rubrique, n in Counter(p["rubrique"] for p in resultat["propres"]).most_common(
        25
    ):
        print(f"  {n:4d}  {rubrique}")


if __name__ == "__main__":
    main()
