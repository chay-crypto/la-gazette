# La gazette

Projet M2Ops (M2 Data Engineering & IA, EFREI, 2026-2027).

Chaque matin à 7 h, La gazette publie une édition qui résume **les thèmes abordés par la presse quotidienne régionale et nationale**. Pour chaque thème, elle liste les titres qui en parlent et donne le lien vers l'article d'origine. Le pipeline ne garde que le titre, l'extrait, le lien et la date de chaque article, jamais le texte complet.

## Pipeline

collecte RSS → stockage brut (JSON) → nettoyage + qualité (PostgreSQL) → regroupement par thèmes (BERTopic) → édition HTML → supervision

## Documentation

- [Note de cadrage](docs/cadrage.md)
- [Veille technologique](docs/veille.md)
- [Architecture](docs/architecture.md)
- [Sources](sources.csv)

## Structure

```
docs/        cadrage, veille, architecture
src/         code du pipeline (collecte, stockage, nettoyage…)
tests/       tests
data/        données locales (non versionnées)
sources.csv  journaux suivis et leurs flux
```

## Équipe

- Chaima(chay-crypto) : données
- Ghaith Ben Hammed (ghaithbenhammed) : DevOps
