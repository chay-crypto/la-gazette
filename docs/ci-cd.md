# Stratégie CI/CD — La Gazette

- Le dépôt GitHub utilise une branche `main` maintenue déployable et des branches par sujet.
- GitHub Actions déclenche la CI à chaque push et à chaque pull request vers `main`.
- Le workflow `.github/workflows/ci.yml` utilise Ubuntu et Python 3.12.
- Ruff vérifie la qualité du code avant l'exécution des tests unitaires Pytest.
- Si le lint ou les tests échouent, les étapes suivantes ne sont pas exécutées.
- Le Dockerfile multi-stage construit une image exécutée avec un utilisateur non-root.
- Chaque image reçoit un tag UTC au format `YYYYMMDDHHMMSS-sha`, avec le SHA court du commit.
- Après un push réussi, l'image est publiée dans `ghcr.io/chay-crypto/la-gazette` via `GITHUB_TOKEN`.
- Les pull requests nécessitent une CI verte et une revue par l'autre membre avant fusion.
- Le développement local repose sur Docker Compose, `bin/dev` et `bin/test`. Aucun déploiement automatique n'est réalisé au TD2.
