# Veille éclair — La gazette

Six sujets. Pour chacun : deux options, leurs limites, notre reco. Les choix retenus sont repris dans [`cadrage.md`](cadrage.md).

## 1. Récupérer la presse — comment on y accède, sous quelle forme, les pièges

| | Option A : flux RSS / Atom | Option B : API officielle de l'éditeur |
|---|---|---|
| Principe | L'éditeur publie un XML (titre, chapô, lien, date) prévu pour être lu par des machines | L'éditeur expose une API JSON documentée, souvent avec une clé |
| Limites | Extrait parfois très court ; flux qui changent d'URL ou disparaissent sans prévenir ; dates mal formées ; volume variable selon les titres | Quasi aucune API publique et gratuite chez les quotidiens français ; quand elle existe : clé, quotas, contrat commercial |

Écartés aussi : le **scraping HTML** (souvent contraire aux CGU, casse à chaque refonte, pousse à garder le texte intégral, hors sujet) et les **agrégateurs payants** (NewsAPI…).

**Reco : RSS.** C'est le canal que l'éditeur ouvre aux machines, et il donne exactement ce qu'on a le droit de garder : titre, extrait, lien, date. **Pièges à gérer :** vérifier le `robots.txt` et les CGU, s'identifier avec un User-Agent, utiliser le cache HTTP (ETag / Last-Modified), normaliser les fuseaux horaires et repérer les dépêches AFP reprises par plusieurs titres.

## 2. Faire tourner chaque matin — comment, où, et comment relancer

| | Option A : cron (dans un conteneur, ou cron de l'hôte qui lance `docker compose run`) | Option B : orchestrateur (Airflow / Prefect) |
|---|---|---|
| Principe | Une ligne de planification lance le pipeline à 6 h | Les étapes forment un DAG avec planification, reprises automatiques et interface web |
| Limites | Pas de reprise automatique ni d'historique des exécutions ; rien ne prévient si le job ne s'est pas lancé (il faut l'ajouter soi-même) | Airflow est lourd (scheduler, base de métadonnées, webserver) pour un seul job par jour sur un portable ; une brique de plus à maintenir |

**Reco : cron + un script idempotent par étape.** Relancer, c'est relancer la commande : chaque étape peut être rejouée sans créer de doublons, et le brut du jour est conservé. Un « heartbeat » est envoyé à la supervision à la fin de chaque exécution. **Prefect** est le plan B si le pipeline se complexifie ; il est plus léger qu'Airflow et s'écrit en Python pur.

## 3. Stocker — le brut, le propre, sous quelle forme

Dans les deux cas, le **brut** est gardé tel que reçu, en JSON horodaté (`data/raw/AAAA-MM-JJ/source.json`), pour pouvoir tout rejouer. Le choix porte sur le **propre**.

| | Option A : SQLite | Option B : PostgreSQL |
|---|---|---|
| Principe | Une base SQL dans un seul fichier (`data/gazette.db`), lue et écrite par le pipeline | Un serveur de base de données dans son propre conteneur |
| Limites | Un seul écrivain à la fois ; pas d'accès réseau ; moins adapté si plusieurs services écrivent en parallèle | Un service de plus à faire tourner, configurer, sauvegarder ; surdimensionné pour un lot par jour |

**Reco : SQLite.** Le pipeline écrit une fois par jour, seul : la limite d'un écrivain ne nous gêne pas. C'est zéro infra, le fichier est dans un volume Docker, et une contrainte `UNIQUE` sur l'URL canonique règle le dédoublonnage. Comme c'est du SQL standard, passer à PostgreSQL plus tard (si l'infra de prod ou plusieurs écrivains le demandent) ne change pas la logique.

## 4. Regrouper des textes — par thèmes, avec quelles approches

| | Option A : TF-IDF + clustering (KMeans / HDBSCAN) | Option B : embeddings de phrases (sentence-transformers) + clustering, ou BERTopic |
|---|---|---|
| Principe | Chaque article devient un vecteur de mots pondérés ; on regroupe les vecteurs proches et on nomme chaque groupe avec ses mots les plus forts | Un modèle pré-entraîné encode le sens du texte, ce qui rapproche des articles qui n'utilisent pas les mêmes mots |
| Limites | Sensible aux synonymes ; textes courts (titre + chapô) donc vecteurs creux ; il faut choisir le nombre de clusters (KMeans) | Modèle de plusieurs centaines de Mo, plus lent sans GPU, moins explicable, image Docker plus lourde |

**Reco : A pour démarrer.** C'est rapide, explicable (on peut montrer pourquoi un article est dans un thème) et ça tourne partout. HDBSCAN évite de fixer le nombre de thèmes. On passera à B seulement si la qualité des thèmes est mauvaise sur nos données réelles. Dans les deux cas, pas de LLM : c'est hors sujet.

## 5. Surveiller — métriques, alertes, journaux

| | Option A : Prometheus + Grafana (+ Alertmanager) | Option B : logs structurés + ping de vie externe (healthchecks.io, Uptime Kuma) |
|---|---|---|
| Principe | Chaque étape expose ou pousse des métriques (items par source, taux de rejet, durée, heure de publication) ; des tableaux de bord et des règles d'alerte | Logs JSON par étape ; à la fin de l'exécution, un ping prévient un service qui alerte s'il ne reçoit rien avant 7 h |
| Limites | Trois services de plus ; un job par lot doit passer par le Pushgateway | Pas de courbes ni d'historique fin ; un service externe (gratuit, mais tiers) |

**Reco : B tout de suite, A ensuite.** Dès le départ, des logs structurés et une alerte « pas d'édition à 7 h » (Uptime Kuma auto-hébergé, budget zéro). Quand l'infra de prod arrive, on ajoute Prometheus + Grafana pour suivre la qualité : nombre d'items par source, sources muettes, nombre de thèmes.

## 6. Décrire l'infrastructure en code — quelles options, pour quel hébergement

| | Option A : Docker Compose (+ Ansible pour préparer la machine) | Option B : Terraform (+ Kubernetes / Helm) |
|---|---|---|
| Principe | Un `compose.yaml` décrit tous les services ; Ansible installe Docker et déploie sur une VM | Terraform crée les ressources chez un fournisseur (VM, réseau, stockage) ; Kubernetes orchestre les conteneurs |
| Limites | Une seule machine, pas de haute disponibilité ; Compose ne crée pas la VM | Sur-dimensionné pour un job quotidien ; courbe d'apprentissage ; Terraform n'a d'intérêt que si on a un fournisseur cible |

**Reco : Compose dès le TD 2**, pour avoir le même environnement sur tous nos postes. Le choix entre **Ansible** (on nous donne une VM) et **Terraform** (on nous donne un compte cloud) se fera quand l'infra sera connue (TD 4 ou 6). On ne décrit pas une cible qu'on ne connaît pas encore.
