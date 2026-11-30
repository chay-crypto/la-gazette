# La gazette

Projet M2Ops (M2 Data Engineering & IA, EFREI, 2026-2027).

Chaque matin à 7 h, La gazette publie une édition qui résume les thèmes abordés par la presse quotidienne régionale et nationale. Pour chaque thème, elle liste les journaux qui en parlent et donne le lien vers l'article d'origine. On ne garde que le titre, l'extrait, le lien et la date de chaque article, jamais le texte complet.

## Lancer le projet

Il faut Docker et Git.

```bash
git clone https://github.com/chay-crypto/la-gazette.git && cd la-gazette
bin/dev
```

`bin/dev` démarre l'environnement de dev avec Docker Compose (l'application et PostgreSQL).

## Tester

```bash
bin/test
```

`bin/test` lance le lint (ruff) et les tests (pytest) dans le conteneur. Les tests n'ont pas besoin d'internet : ils utilisent un flux RSS d'exemple (`tests/fixtures/flux_exemple.xml`).

Sans Docker, en local :

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q
```

## Lancer une collecte à la main

```bash
python -m src.collecte
```

La commande lit les flux de `sources.csv` et écrit un fichier JSON par article dans `data/articles_bruts/<source>/`. Un article déjà collecté n'est jamais réécrit : on peut la relancer sans créer de doublon. Une ligne de log par journal indique le statut, les articles reçus, écrits, ignorés et la durée. Le format des données est décrit dans [docs/donnees.md](docs/donnees.md).

## Contribuer

Les règles de l'équipe (branches, commits, revue, qui merge) sont dans [CONTRIBUTING.md](CONTRIBUTING.md).

## Pipeline

collecte RSS → stockage brut (JSON) → nettoyage et qualité (PostgreSQL) → regroupement par thèmes (BERTopic) → édition HTML → supervision

## Structure

```
src/         code du pipeline (collecte, stockage, nettoyage…)
tests/       tests et fixtures
docs/        cadrage, veille, architecture, stratégie CI/CD
infra/       fichiers d'infrastructure
bin/         scripts dev et test
data/        données locales (non versionnées)
sources.csv  journaux suivis et adresses de leurs flux
```

## Documentation

- [Note de cadrage](docs/cadrage.md)
- [Veille technologique](docs/veille.md)
- [Architecture](docs/architecture.md)
- [Dictionnaire de données](docs/donnees.md)
- [Stratégie CI/CD](docs/ci-cd.md)
- [Sources](sources.csv)

## Équipe

- Chaima (chay-crypto) : données
- Ghaith Ben Hammed (ghaithbenhammed) : DevOps
