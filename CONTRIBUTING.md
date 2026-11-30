# Contribuer à La gazette

## Branches

- `main` doit toujours être déployable. Personne ne pousse directement dessus.
- Une branche par sujet, créée depuis `main` à jour :
  - `feature/<sujet>` pour une nouvelle fonctionnalité (ex. `feature/collecte`, `feature/infra`)
  - `fix/<sujet>` pour une correction
  - `docs/<sujet>` pour la documentation seule
- On supprime la branche une fois qu'elle est mergée.

## Commits

Format : `type : description courte`, en français, à l'impératif ou au nom.

| Type | Pour |
|---|---|
| `feat` | une fonctionnalité |
| `fix` | une correction de bug |
| `docs` | la documentation |
| `test` | des tests |
| `ci` | la CI, Docker, l'infra |
| `chore` | le reste (dépendances, rangement) |

Exemples :

```
feat : collecte des flux RSS listés dans sources.csv
fix : date de publication convertie en UTC
docs : ajout de la stratégie CI/CD
```

Un commit = un changement cohérent. On ne commite jamais de secrets, de `.env` ni le dossier `data/`.

## Pull requests

1. Avant d'ouvrir la PR : `bin/test` passe en local.
2. On ouvre une PR vers `main` avec une description courte : ce qui change et comment le tester.
3. La CI doit être verte. Une CI rouge bloque le merge.
4. L'autre membre de l'équipe relit (même rapidement) et approuve.

## Qui merge

C'est **la personne qui relit** qui merge, après son approbation et une CI verte :

- Chaima relit et merge les PR de Ghaith ;
- Ghaith relit et merge les PR de Chaima.

En cas d'urgence (l'autre est absent), l'auteur peut merger lui-même une PR de documentation, jamais une PR qui touche au code ou à la CI.

## Avant de commencer à travailler

```bash
git checkout main
git pull
git checkout -b feature/<sujet>
```
