# Note de cadrage — La gazette

**Équipe :** Chaima, Ghaith · **Dépôt :** https://github.com/chay-crypto/la-gazette · **Date :** novembre 2026

## 1. Le besoin, avec nos mots

Chaque matin à 7 h, publier une **édition** qui dit de quoi parle la presse française ce jour-là : les grands **thèmes** traités par la presse quotidienne régionale (PQR) et nationale (PQN), pour chaque thème les titres qui en parlent, et un lien vers l'article d'origine. On ne réécrit pas l'actualité : on la **cartographie**.

## 2. Périmètre

| Dedans | Dehors |
|---|---|
| Collecte automatique des flux RSS de ≥ 4 PQR et ≥ 4 PQN (`sources.csv`) | Scraper le texte intégral des articles |
| Stockage brut horodaté, puis nettoyage (dédoublonnage, dates, encodage, < 24 h) | Résumer les articles avec un LLM |
| Regroupement des articles par thèmes | Un beau front / une appli |
| Une édition générée chaque matin (HTML/Markdown statique) | Commentaires, comptes, profils lecteurs |
| Supervision : savoir si l'édition du jour est sortie, complète, à l'heure | Toute donnée personnelle |

Ce qu'on garde par article : **titre, extrait (chapô du flux), lien, date, source**. Jamais l'article entier.

## 3. Contraintes

- Édition disponible à **7 h** ; articles de **moins de 24 h** uniquement.
- **Fenêtre de 24 h glissante** : l'édition de 6 h prend les articles publiés depuis 6 h la veille.
- **Conditions des éditeurs** : flux RSS = usage personnel, non commercial ; on cite la source et on renvoie vers elle ; on respecte `robots.txt` et une fréquence de collecte raisonnable (User-Agent identifié).
- **RGPD** : aucune donnée personnelle collectée ni stockée.
- **Budget zéro** : nos machines pour l'instant, infra de prod fournie au TD 4 ou 6 → tout doit être **conteneurisé et reproductible** pour être déplacé sans réécriture.

## 4. Stack retenue et pourquoi

Issue de la veille éclair (six sujets, deux options chacun) : voir [`veille.md`](veille.md). Après échange avec l'enseignant (30/11), trois choix ont été révisés : **PostgreSQL** au lieu de SQLite, **Prefect** au lieu de cron, **BERTopic** pour les thèmes avec TF-IDF comme référence de comparaison.

| Brique | Choix | Pourquoi |
|---|---|---|
| Langage | **Python 3.12** | Écosystème RSS (`feedparser`), data (`pandas`), NLP (`scikit-learn`, `bertopic`) et orchestration (`prefect`) ; connu de toute l'équipe |
| Collecte | `feedparser` + `httpx` | Les éditeurs exposent du RSS : pas besoin de scraper, c'est légal et stable |
| Stockage brut | Fichiers **JSON par source et par run** (`data/raw/AAAA-MM-JJ/HHMMSS/`) | Rejouable, lisible, zéro infra ; migrable vers un stockage objet (MinIO/S3) |
| Stockage propre | **PostgreSQL** (conteneur, volume Docker persistant) | Collecte toutes les 2 h et traitements peuvent écrire en même temps : un vrai serveur gère la concurrence. Contrainte `UNIQUE` sur l'URL pour dédoublonner, accès réseau pour tous les services, standard en production |
| Thèmes | **BERTopic** (embeddings multilingues + HDBSCAN + mots-clés par thème), **TF-IDF + KMeans comme référence** | Nos textes sont courts (titre + extrait) : les embeddings rapprochent des articles qui parlent du même sujet avec des mots différents. BERTopic donne des mots-clés par thème, donc reste explicable. TF-IDF sert de base de comparaison et de solution de repli. Pas de LLM |
| Livraison | Page **HTML statique** générée (Jinja2) servie par nginx | Simple, robuste, rien à maintenir côté serveur |
| Conteneurs | **Docker + Docker Compose** | Même environnement sur nos postes et en prod |
| Ordonnancement | **Prefect** (serveur + worker auto-hébergés dans Compose) : flow de collecte toutes les 2 h, flow d'édition à 6 h (`Europe/Paris`) | Les flux ne gardent que ~20 articles : il faut passer souvent. Prefect apporte ce que cron n'a pas : reprises automatiques (retries), historique des exécutions, interface web, limite de concurrence. Plus léger qu'Airflow et écrit en Python |
| CI | GitHub Actions (lint, tests, build d'image) + publication des images sur **GHCR** | Gratuit, intégré au dépôt ; images versionnées réutilisables en production |
| Supervision | **Logs structurés** (JSON) + **alerte si pas d'édition à 7 h** (Uptime Kuma auto-hébergé) ; Prometheus + Grafana plus tard | Répond d'abord à « est-ce sorti, complet, à l'heure ? » sans infra lourde |
| Infra as code | Docker Compose maintenant, **Terraform/Ansible** quand l'infra arrive | On décrit l'infra une fois qu'on connaît la cible |

## 5. Alternatives écartées

- **Scraping HTML (BeautifulSoup/Playwright)** : fragile, souvent contraire aux CGU, et on n'a pas besoin du texte intégral.
- **Airflow** : trop lourd (scheduler, webserver, base de métadonnées) pour nos deux flows sur nos machines ; Prefect couvre le besoin plus simplement.
- **cron seul** : simple, mais ni reprise automatique, ni historique, ni alerte si un job ne se lance pas ; tout serait à recoder.
- **Kubernetes** dès maintenant : surdimensionné ; Compose suffit tant que l'infra n'est pas fournie.
- **LLM pour les thèmes ou les résumés** : hors sujet (consigne), coûteux.
- **TF-IDF seul** : conservé comme référence et repli, mais sensible aux synonymes et peu efficace sur des textes courts.
- **API officielles des éditeurs** : quasi inexistantes en accès public gratuit pour la presse française.
- **API commerciales (NewsAPI…)** : payantes ou limitées, et on perd la maîtrise des sources.
- **SQLite** : zéro service, mais un seul écrivain à la fois et pas d'accès réseau : gênant dès que la collecte (toutes les 2 h), les traitements et Prefect tournent en parallèle.
- **Prometheus + Grafana dès maintenant** : trois services de plus pour un job quotidien ; prévu quand l'infra de prod arrive.

## Sources testées et écartées

Tous les flux ont été testés le 30/11/2026 (code HTTP, nombre d'articles, date du dernier article).

| Journal | Résultat | Décision |
|---|---|---|
| La Voix du Nord | HTTP 403, accès refusé aux robots | Écarté : on respecte le refus de l'éditeur |
| Le Télégramme | HTTP 403 | Écarté, même raison |
| Les Échos | HTTP 403 | Écarté, même raison |
| La Dépêche du Midi | HTTP 404, l'adresse n'existe plus | Écarté, remplacé par Midi Libre |
| Le Parisien | HTTP 404 | Écarté |
| Sud Ouest | Non concluant | Non retenu, à retester |
| Ouest-France | Flux OK (HTTP 200) mais robots.txt : `Disallow: /` pour tous les robots | Écarté : l'éditeur interdit l'accès automatique |
| L'Humanité | Flux OK (HTTP 200) mais robots.txt : `Disallow: */feed` | Écarté : les flux sont interdits aux robots |

## 6. Risques

| Risque | Parade |
|---|---|
| Un flux change d'URL ou tombe | Collecte source par source (une panne n'arrête pas tout), alerte si une source renvoie 0 item, sources de réserve dans `sources.csv` |
| Extraits trop courts / payants → thèmes pauvres | Clustering sur titre + extrait, seuil minimal d'articles par thème |
| Doublons (même dépêche AFP dans plusieurs titres) | Dédoublonnage par URL canonique + similarité de titre |
| Dates mal formées / fuseaux | Normalisation en UTC au nettoyage, rejet des items > 24 h |
| Édition pas prête à 7 h | Lancement à 6 h, timeout par étape, alerte, réédition possible à la main |
| Sur-collecte / blocage par un éditeur | Fréquence limitée, User-Agent identifié, cache HTTP (ETag/Last-Modified) |
| Machine perso éteinte la nuit | Accepté jusqu'au TD 4/6 ; tout est conteneurisé pour migrer |
| BERTopic lourd (modèle de plusieurs centaines de Mo, image Docker plus grosse, calcul sans GPU) | Petit modèle multilingue, calcul sur CPU (quelques centaines d'articles par jour), modèle mis en cache dans l'image ; repli automatique sur TF-IDF si BERTopic échoue |
| Thèmes BERTopic peu lisibles ou instables d'un jour à l'autre | Comparaison avec la référence TF-IDF sur les mêmes données ; seuil minimal d'articles par thème |
| Perte des données PostgreSQL | Volume Docker persistant, sauvegarde `pg_dump` régulière ; le brut JSON permet de tout recharger |
| Serveur Prefect arrêté | Flows idempotents relançables à la main ; alerte « pas d'édition à 7 h » indépendante de Prefect |
| Un éditeur bloque les robots (403), comme La Voix du Nord ou Les Échos | On ne contourne pas : la source est écartée et remplacée. Le test des flux est relancé régulièrement |
| Flux limités aux 20 derniers articles : une seule collecte à 6 h rate une partie des 24 h | Collecter plusieurs fois par jour (par exemple toutes les 2 h) et dédoublonner |

## 7. Rôles dans l'équipe

Équipe de deux : chacun porte un bloc, et on relit le travail de l'autre (pull requests).

| Rôle | Qui | Sujets de veille |
|---|---|---|
| **Données** : collecte, `sources.csv`, stockage, qualité, thèmes, édition | Chaima (chay-crypto) | 1. Récupérer · 3. Stocker · 4. Regrouper |
| **DevOps** : Docker, CI, ordonnancement, supervision, infra | Ghaith (ghaithbenhammed) | 2. Faire tourner · 5. Surveiller · 6. Infra en code |

## 8. Suite

- **TD 2 — le socle** : dépôt structuré, Dockerfile + Compose, première CI.
- **TD 3 — la collecte** : lecture des flux de `sources.csv`, écriture du brut horodaté.

Schéma : voir [`architecture.md`](architecture.md).
