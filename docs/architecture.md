# Architecture — La gazette

```mermaid
flowchart LR
    subgraph EXT["Éditeurs de presse"]
        RSS["Flux RSS PQR + PQN<br/>(sources.csv)"]
    end

    subgraph HOST["Docker Compose — nos machines, puis infra de prod (TD 4/6)"]
        ORCH(["Orchestrateur Prefect<br/>flow collecte : /2 h<br/>flow édition : 06:00"])

        C["1. Collecte<br/>Python · feedparser"]
        B[("2. Stockage brut<br/>JSON horodatés<br/>data/raw/AAAA-MM-JJ/HHMMSS/")]
        N["3. Nettoyage + qualité<br/>dédoublonnage, dates UTC,<br/>filtre &lt; 24 h, contrôles"]
        P[("Base propre<br/>PostgreSQL<br/>table articles")]
        T["4. Thèmes<br/>BERTopic<br/>(référence : TF-IDF)"]
        L["5. Livraison<br/>HTML statique (Jinja2)<br/>servi par nginx"]
        S["6. Supervision<br/>logs JSON<br/>+ alerte si pas d'édition à 7 h"]
    end

    LECTEUR(["Lecteur<br/>édition de 07:00"])

    RSS -- "titre, extrait, lien, date" --> C
    ORCH -. déclenche .-> C
    ORCH -. déclenche .-> N
    C -- "items bruts" --> B
    B --> N
    N -- "articles propres" --> P
    P --> T
    T -- "thèmes + articles" --> L
    L --> LECTEUR

    C -. "nb items / source" .-> S
    N -. "taux de rejet" .-> S
    T -. "nb thèmes" .-> S
    L -. "édition publiée ? à l'heure ?" .-> S
```

## Ce qui circule entre les boîtes

| De → vers | Contenu |
|---|---|
| Flux → Collecte | XML RSS : titre, description (extrait), lien, date de publication |
| Collecte → Brut | Un JSON par source et par run, tel que reçu + métadonnées (source, heure de collecte, statut HTTP) |
| Brut → Nettoyage | Items bruts du jour |
| Nettoyage → Base propre | Table `articles` (source, type PQR/PQN, titre, extrait, url unique, date UTC) |
| Base propre → Thèmes | Articles des dernières 24 h |
| Thèmes → Livraison | Liste de thèmes (mots-clés, nb d'articles, sources) + articles rattachés |
| Toutes → Supervision | Métriques et logs de chaque étape |

## Où ça tourne

Tout tourne en conteneurs Docker orchestrés par Docker Compose : `postgres` (base propre), `prefect-server` (planification, historique, interface web), `prefect-worker` (exécute les flows Python : collecte toutes les 2 h, nettoyage + thèmes + édition à 6 h), `nginx` (sert l'édition), `uptime-kuma` (alerte). Les images sont construites par GitHub Actions et publiées sur GHCR. Le brut JSON et les données PostgreSQL sont dans des volumes Docker persistants. Prometheus + Grafana s'ajouteront avec l'infra de prod. Sur nos postes jusqu'à la mise à disposition de l'infra (TD 4 ou 6), puis déployé à l'identique.
