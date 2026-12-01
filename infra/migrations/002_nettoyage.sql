
CREATE TABLE IF NOT EXISTS articles_propres (
    id CHAR(16) PRIMARY KEY,
    source TEXT NOT NULL REFERENCES sources(nom),
    lien TEXT NOT NULL,
    titre TEXT NOT NULL CHECK (BTRIM(titre) <> ''),
    extrait TEXT NOT NULL DEFAULT ''
        CHECK (CHAR_LENGTH(extrait) <= 300),
    rubrique TEXT,
    publie_le TIMESTAMPTZ NOT NULL
        CHECK (publie_le <= NOW()),
    recupere_le TIMESTAMPTZ NOT NULL,
    titre_normalise TEXT NOT NULL,
    nettoye_le TIMESTAMPTZ NOT NULL,
    UNIQUE (source, lien)
);

CREATE INDEX IF NOT EXISTS idx_articles_propres_publie_le
    ON articles_propres (publie_le);

CREATE INDEX IF NOT EXISTS idx_articles_propres_source
    ON articles_propres (source);

CREATE TABLE IF NOT EXISTS rejets (
    id CHAR(16) PRIMARY KEY,
    source TEXT NOT NULL,
    lien TEXT NOT NULL,
    titre TEXT,
    regle TEXT NOT NULL CHECK (
        regle IN (
            'R01_publi',
            'R02_horoscope',
            'R03_programme_tv',
            'R04_jeux',
            'R05_titre_vide',
            'R06_date_future',
            'R07_date_absente',
            'R08_encodage',
            'R09_doublon_exact',
            'R10_doublon_approx',
            'R11_titre_gabarit'
        )
    ),
    motif TEXT NOT NULL,
    detail TEXT,
    publie_le TIMESTAMPTZ,
    nettoye_le TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_rejets_source
    ON rejets (source);

CREATE INDEX IF NOT EXISTS idx_rejets_regle
    ON rejets (regle);
