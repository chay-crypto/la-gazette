# Veille éclair — La gazette

Six sujets. Pour chacun : deux options, leurs limites, notre reco. Les choix retenus sont repris dans [`cadrage.md`](cadrage.md).

> **Mise à jour du 30/11 (après échange avec l'enseignant)** : les recos des sujets 2, 3 et 4 ont été révisées : Prefect au lieu de cron, PostgreSQL au lieu de SQLite, BERTopic avec TF-IDF comme référence.

## 1. Récupérer la presse — comment on y accède, sous quelle forme, les pièges

|          | Option A : flux RSS / Atom                                                                                                                 | Option B : API officielle de l'éditeur                                                                                   |
| -------- | ------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------ |
| Principe | L'éditeur publie un XML (titre, chapô, lien, date) prévu pour être lu par des machines                                                     | L'éditeur expose une API JSON documentée, souvent avec une clé                                                           |
| Limites  | Extrait parfois très court ; flux qui changent d'URL ou disparaissent sans prévenir ; dates mal formées ; volume variable selon les titres | Quasi aucune API publique et gratuite chez les quotidiens français ; quand elle existe : clé, quotas, contrat commercial |

Écartés aussi : le **scraping HTML** (souvent contraire aux CGU, casse à chaque refonte, pousse à garder le texte intégral, hors sujet) et les **agrégateurs payants** (NewsAPI…).

**Reco : RSS.** C'est le canal que l'éditeur ouvre aux machines, et il donne exactement ce qu'on a le droit de garder : titre, extrait, lien, date. **Pièges à gérer :** vérifier le `robots.txt` et les CGU, s'identifier avec un User-Agent, utiliser le cache HTTP (ETag / Last-Modified), normaliser les fuseaux horaires et repérer les dépêches AFP reprises par plusieurs titres.

## 2. Faire tourner chaque matin — comment, où, et comment relancer

|          | Option A : cron (dans un conteneur, ou cron de l'hôte qui lance `docker compose run`)                                                  | Option B : orchestrateur (Airflow / Prefect)                                                                                             |
| -------- | -------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| Principe | Cron planifie la collecte toutes les 2 h et la génération quotidienne de l'édition à partir de 6 h.                                    | Les étapes forment un DAG avec planification, reprises automatiques et interface web                                                     |
| Limites  | Pas de reprise automatique ni d'historique des exécutions ; rien ne prévient si le job ne s'est pas lancé (il faut l'ajouter soi-même) | Airflow est lourd (scheduler, base de métadonnées, webserver) pour un seul job par jour sur un portable ; une brique de plus à maintenir |

**Reco : Prefect** (révisée ; reco initiale : cron). Nos besoins dépassent ce que cron offre seul : deux rythmes (collecte toutes les 2 h, édition à 6 h), reprises en cas d'erreur réseau, historique pour savoir ce qui a tourné. Prefect les fournit nativement, s'écrit en Python pur (des fonctions décorées `@flow` / `@task`) et s'auto-héberge en deux conteneurs, contrairement à Airflow qui demande scheduler, webserver et base de métadonnées. Les étapes restent idempotentes : relancer un flow ne crée pas de doublons. Un heartbeat de succès est envoyé uniquement après vérification de la publication de l'édition du jour.

### Stratégie d'exécution et de reprise

- Flow de collecte RSS toutes les 2 h (planification Prefect `0 */2 * * *`).
- Flow quotidien (nettoyage, thèmes, édition) à partir de 6 h,
  après la collecte de 6 h.
- Fuseau horaire : `Europe/Paris`.
- Serveur Prefect et worker exécutés dans des conteneurs (Docker Compose).
- Édition disponible au plus tard à 7 h.
- Relances limitées en cas d'erreur temporaire (`retries` des tâches Prefect).
- Limite de concurrence Prefect pour éviter deux exécutions du même flow en parallèle.
- Étapes idempotentes pour permettre leur rejeu.
- Heartbeat de succès de l'édition uniquement après
  vérification de sa publication.

La collecte régulière réduit le risque de manquer
des articles lorsque les flux RSS sont limités
aux dernières publications.

En local, la machine et Docker doivent rester allumés.
En production, le pipeline sera hébergé sur une
infrastructure disponible en permanence.

### Références techniques

- [Cron](https://man7.org/linux/man-pages/man5/crontab.5.html)
- [Apache Airflow](https://airflow.apache.org/docs/)
- [Prefect](https://docs.prefect.io/)

## 3. Stocker — le brut, le propre, sous quelle forme

Le **brut** est conservé en JSON horodaté par source et par exécution (`data/raw/AAAA-MM-JJ/HHMMSS/source.json`), avec uniquement les champs autorisés et les métadonnées techniques de collecte. Le choix porte sur le **propre**.

|          | Option A : SQLite                                                                                          | Option B : PostgreSQL                                                                             |
| -------- | ---------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------- |
| Principe | Une base SQL dans un seul fichier (`data/gazette.db`), lue et écrite par le pipeline                       | Un serveur de base de données dans son propre conteneur                                           |
| Limites  | Un seul écrivain à la fois ; pas d'accès réseau ; moins adapté si plusieurs services écrivent en parallèle | Un service de plus à faire tourner, configurer, sauvegarder ; surdimensionné pour un lot par jour |

**Reco : PostgreSQL** (révisée ; reco initiale : SQLite). Avec une collecte toutes les 2 h, des traitements et Prefect qui tournent en parallèle, plusieurs processus peuvent écrire en même temps : PostgreSQL gère cette concurrence, SQLite non. Il est accessible par le réseau depuis tous les conteneurs, c'est le standard qu'on retrouvera en production, et une contrainte `UNIQUE` sur l'URL canonique règle le dédoublonnage. Le coût (un service de plus) est absorbé par Docker Compose et un volume persistant, avec une sauvegarde `pg_dump`.

Le brut est conservé en JSON horodaté par source et
par exécution, avec uniquement les champs autorisés
et les métadonnées techniques de collecte.

## 4. Regrouper des textes — par thèmes, avec quelles approches

|          | Option A : TF-IDF + clustering (KMeans / HDBSCAN)                                                                                            | Option B : embeddings de phrases (sentence-transformers) + clustering, ou BERTopic                               |
| -------- | -------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------- |
| Principe | Chaque article devient un vecteur de mots pondérés ; on regroupe les vecteurs proches et on nomme chaque groupe avec ses mots les plus forts | Un modèle pré-entraîné encode le sens du texte, ce qui rapproche des articles qui n'utilisent pas les mêmes mots |
| Limites  | Sensible aux synonymes ; textes courts (titre + chapô) donc vecteurs creux ; il faut choisir le nombre de clusters (KMeans)                  | Modèle de plusieurs centaines de Mo, plus lent sans GPU, moins explicable, image Docker plus lourde              |

**Reco : B avec BERTopic, et A comme référence** (révisée ; reco initiale : A seul). Nos textes sont courts (titre + extrait) : TF-IDF y voit peu de mots en commun, alors que les embeddings rapprochent des articles qui parlent du même sujet avec des mots différents. BERTopic enchaîne embeddings, HDBSCAN (pas besoin de fixer le nombre de thèmes) et un TF-IDF par thème qui donne des mots-clés lisibles, donc le résultat reste explicable. On utilisera un petit modèle multilingue (français) sur CPU. TF-IDF + KMeans tourne en parallèle sur les mêmes données comme **base de comparaison** (cohérence des thèmes, nombre d'articles non classés) et comme **solution de repli** si BERTopic échoue. Dans les deux cas, pas de LLM : c'est hors sujet.

## 5. Surveiller — métriques, alertes, journaux

|          | Option A : Prometheus + Grafana (+ Alertmanager)                                                                                                         | Option B : logs structurés + ping de vie externe (healthchecks.io, Uptime Kuma)                                     |
| -------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| Principe | Chaque étape expose ou pousse des métriques (items par source, taux de rejet, durée, heure de publication) ; des tableaux de bord et des règles d'alerte | Logs JSON par étape ; à la fin de l'exécution, un ping prévient un service qui alerte s'il ne reçoit rien avant 7 h |
| Limites  | Trois services de plus ; un job par lot doit passer par le Pushgateway                                                                                   | Pas de courbes ni d'historique fin ; un service externe (gratuit, mais tiers)                                       |

**Reco : B tout de suite, A ensuite.** Dès le départ, des logs structurés et une alerte « pas d'édition à 7 h » (Uptime Kuma auto-hébergé, budget zéro). Quand l'infra de prod arrive, on ajoute Prometheus + Grafana pour suivre la qualité : nombre d'items par source, sources muettes, nombre de thèmes.

### Stratégie de supervision

Les logs structurés au format JSON contiendront :

- La date et l'heure de l'événement.
- L'identifiant de l'exécution (run_id).
- Le nom de l'étape.
- Le niveau du log (INFO, WARNING, ERROR).
- Le nombre d'articles traités.
- La durée et le statut de l'opération.

Indicateurs à surveiller :

- Nombre d'articles collectés par source.
- Nombre de sources en échec.
- Nombre et taux d'articles rejetés.
- Durée totale du pipeline.
- Disponibilité de l'édition du jour à 7 h.

Une alerte sera déclenchée si l'édition du jour
n'est pas disponible à 7 h.

Limite : si Uptime Kuma et le pipeline tournent
sur la même machine, une panne complète de celle-ci
ne pourra pas être détectée localement.

### Références techniques

- [Python logging](https://docs.python.org/3/library/logging.html)
- [Uptime Kuma](https://github.com/louislam/uptime-kuma)
- [Prometheus](https://prometheus.io/docs/)
- [Grafana](https://grafana.com/docs/)

## 6. Décrire l'infrastructure en code — quelles options, pour quel hébergement

|          | Option A : Docker Compose (+ Ansible pour préparer la machine)                             | Option B : Terraform (+ Kubernetes / Helm)                                                                                |
| -------- | ------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------- |
| Principe | Un `compose.yaml` décrit tous les services ; Ansible installe Docker et déploie sur une VM | Terraform crée les ressources chez un fournisseur (VM, réseau, stockage) ; Kubernetes orchestre les conteneurs            |
| Limites  | Une seule machine, pas de haute disponibilité ; Compose ne crée pas la VM                  | Sur-dimensionné pour un job quotidien ; courbe d'apprentissage ; Terraform n'a d'intérêt que si on a un fournisseur cible |

**Reco : Compose dès le TD 2**, pour avoir le même environnement sur tous nos postes. Le choix entre **Ansible** (on nous donne une VM) et **Terraform** (on nous donne un compte cloud) se fera quand l'infra sera connue (TD 4 ou 6). On ne décrit pas une cible qu'on ne connaît pas encore.

### Stratégie d'infrastructure et de reproductibilité

Dès le TD 2, notre infrastructure locale sera décrite
dans des fichiers versionnés dans Git.

- `Dockerfile` : environnement Python et dépendances.
- `compose.yaml` : configuration des services et volumes.
- `requirements.txt` : versions des dépendances Python.
- `.env.example` : exemple des variables de configuration.
- `.gitignore` : exclusion des données locales et secrets.
- `.dockerignore` : exclusion des fichiers inutiles
  lors de la construction de l'image Docker.

Les données brutes et la base PostgreSQL seront conservées
dans un stockage persistant, indépendant du cycle de vie
des conteneurs.

Les secrets ne seront jamais commités dans Git.

L'environnement devra pouvoir être reconstruit à partir
du dépôt Git, sans configuration manuelle spécifique
à un membre de l'équipe.

### Évolution vers la production

- Développement : Docker Compose sur nos machines.
- Production sur une VM existante : Ansible + Docker Compose.
- Production nécessitant la création de ressources cloud :
  Terraform, éventuellement complété par Ansible.

Le choix définitif dépendra de l'infrastructure fournie
par l'établissement et de la contrainte de budget zéro.

Kubernetes est écarté à ce stade en raison de sa complexité
et de l'absence de besoin de haute disponibilité.

### Références techniques

- [Docker](https://docs.docker.com/)
- [Docker Compose](https://docs.docker.com/compose/)
- [Ansible](https://docs.ansible.com/)
- [Terraform](https://developer.hashicorp.com/terraform/docs)
