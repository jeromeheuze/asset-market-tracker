-- Append-only snapshot model. All timestamps are UTC ISO-8601 strings.
CREATE TABLE snapshots (
    id           INTEGER PRIMARY KEY,
    run_at       TEXT NOT NULL,
    run_date     TEXT NOT NULL,          -- UTC date, enforces once-per-day per tag/listing
    tag          TEXT NOT NULL,
    listing_type TEXT NOT NULL,
    UNIQUE (run_date, tag, listing_type)
);

CREATE TABLE assets (
    id            INTEGER PRIMARY KEY,   -- itch.io game_id
    url           TEXT NOT NULL,
    title         TEXT NOT NULL,         -- latest seen title
    creator       TEXT NOT NULL,
    first_seen_at TEXT NOT NULL
);

CREATE TABLE listing_entries (
    snapshot_id INTEGER NOT NULL REFERENCES snapshots(id),
    rank        INTEGER NOT NULL,
    asset_id    INTEGER NOT NULL REFERENCES assets(id),
    PRIMARY KEY (snapshot_id, rank)
);

-- Per-snapshot stats. Listing pages only give price/sale info; rating and
-- comment fields stay NULL until asset-page collection exists.
CREATE TABLE asset_stats (
    asset_id      INTEGER NOT NULL REFERENCES assets(id),
    snapshot_id   INTEGER NOT NULL REFERENCES snapshots(id),
    price_cents   INTEGER,
    currency      TEXT NOT NULL DEFAULT 'USD',
    sale_pct      INTEGER,
    on_sale       INTEGER NOT NULL DEFAULT 0,
    in_bundle     INTEGER NOT NULL DEFAULT 0,
    rating_count  INTEGER,
    rating_avg    REAL,
    comment_count INTEGER,
    devlog_count  INTEGER,
    updated_at    TEXT,
    PRIMARY KEY (asset_id, snapshot_id)
);

CREATE TABLE tags (
    asset_id INTEGER NOT NULL REFERENCES assets(id),
    tag      TEXT NOT NULL,
    PRIMARY KEY (asset_id, tag)
);
