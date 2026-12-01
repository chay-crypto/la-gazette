
-- TD5 : cache des embeddings et tracking MLOps.

-- 1. Cache persistant des embeddings.

CREATE TABLE IF NOT EXISTS embeddings (
    article_id CHAR(16) NOT NULL,
    hash_contenu CHAR(64) NOT NULL,
    modele TEXT NOT NULL,
    revision_modele TEXT NOT NULL,
    vecteur REAL[] NOT NULL,
    cree_le TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    PRIMARY KEY (
        article_id,
        hash_contenu,
        modele,
        revision_modele
    ),

    CHECK (hash_contenu ~ '^[0-9a-f]{64}$'),
    CHECK (ARRAY_NDIMS(vecteur) = 1),
    CHECK (CARDINALITY(vecteur) = 384),
    CHECK (ARRAY_POSITION(vecteur, NULL) IS NULL)
);


-- 2. Historique et tracabilite des runs.

CREATE TABLE IF NOT EXISTS runs (
    id UUID PRIMARY KEY DEFAULT GEN_RANDOM_UUID(),

    commence_le TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    termine_le TIMESTAMPTZ,

    statut TEXT NOT NULL DEFAULT 'running'
        CHECK (
            statut IN (
                'running',
                'completed',
                'failed',
                'skipped'
            )
        ),

    fenetre_debut TIMESTAMPTZ NOT NULL,
    fenetre_fin TIMESTAMPTZ NOT NULL,

    nombre_articles INTEGER NOT NULL
        CHECK (nombre_articles >= 0),

    hash_entree CHAR(64) NOT NULL
        CHECK (hash_entree ~ '^[0-9a-f]{64}$'),

    modele TEXT NOT NULL,
    revision_modele TEXT NOT NULL,
    algorithme TEXT NOT NULL,

    configuration JSONB NOT NULL,
    versions JSONB NOT NULL DEFAULT '{}'::JSONB,
    git_sha TEXT,

    articles_entree JSONB NOT NULL
        DEFAULT '[]'::JSONB,

    metriques JSONB NOT NULL DEFAULT '{}'::JSONB,
    artefacts JSONB NOT NULL DEFAULT '{}'::JSONB,

    cache_hits INTEGER NOT NULL DEFAULT 0
        CHECK (cache_hits >= 0),

    cache_misses INTEGER NOT NULL DEFAULT 0
        CHECK (cache_misses >= 0),

    erreur TEXT,

    CHECK (fenetre_debut < fenetre_fin),
    CHECK (
        termine_le IS NULL
        OR termine_le >= commence_le
    ),
    CHECK (
        cache_hits + cache_misses <= nombre_articles
    ),
    CHECK (
        JSONB_TYPEOF(articles_entree) = 'array'
    ),
    CHECK (
        JSONB_ARRAY_LENGTH(articles_entree)
        = nombre_articles
    ),
    CHECK (
        (statut = 'running' AND termine_le IS NULL)
        OR
        (statut <> 'running' AND termine_le IS NOT NULL)
    )
);

CREATE INDEX IF NOT EXISTS idx_runs_commence_le
    ON runs (commence_le DESC);

CREATE INDEX IF NOT EXISTS idx_runs_statut
    ON runs (statut);

CREATE INDEX IF NOT EXISTS idx_runs_hash_entree
    ON runs (hash_entree);


-- 3. Themes produits par chaque run.

CREATE TABLE IF NOT EXISTS themes (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    run_id UUID NOT NULL
        REFERENCES runs(id) ON DELETE CASCADE,

    cluster_id INTEGER NOT NULL
        CHECK (cluster_id >= 0),

    nom TEXT NOT NULL
        CHECK (BTRIM(nom) <> ''),

    mots_cles TEXT[] NOT NULL,

    taille INTEGER NOT NULL
        CHECK (taille > 0),

    UNIQUE (run_id, cluster_id),
    UNIQUE (run_id, id, cluster_id)
);


-- 4. Affectations des articles aux themes.

CREATE TABLE IF NOT EXISTS articles_themes (
    run_id UUID NOT NULL
        REFERENCES runs(id) ON DELETE CASCADE,

    article_id CHAR(16) NOT NULL,

    theme_id BIGINT,

    cluster_id INTEGER NOT NULL
        CHECK (cluster_id >= -1),

    bruit BOOLEAN GENERATED ALWAYS AS (
        cluster_id = -1
    ) STORED,

    PRIMARY KEY (run_id, article_id),

    FOREIGN KEY (run_id, theme_id, cluster_id)
        REFERENCES themes(run_id, id, cluster_id),

    CHECK (
        (cluster_id = -1 AND theme_id IS NULL)
        OR
        (cluster_id >= 0 AND theme_id IS NOT NULL)
    )
);

CREATE INDEX IF NOT EXISTS idx_articles_themes_article
    ON articles_themes (article_id);

CREATE INDEX IF NOT EXISTS idx_articles_themes_theme
    ON articles_themes (theme_id);
