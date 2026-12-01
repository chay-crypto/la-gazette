CREATE TABLE IF NOT EXISTS sources (
    nom TEXT PRIMARY KEY,
    type TEXT NOT NULL CHECK (type IN ('PQR', 'PQN')),
    url_flux TEXT NOT NULL UNIQUE,
    actif BOOLEAN NOT NULL DEFAULT TRUE,
    derniere_reussite TIMESTAMPTZ,
    echecs_consecutifs INTEGER NOT NULL DEFAULT 0
        CHECK (echecs_consecutifs >= 0),
    etag TEXT,
    last_modified TEXT
);
