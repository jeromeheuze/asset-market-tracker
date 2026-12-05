-- Insert-only stats scraped from individual asset pages, one row per asset per snapshot.
-- (asset_stats keeps the listing-derived fields; its rating columns stay unused.)
CREATE TABLE asset_page_stats (
    asset_id     INTEGER NOT NULL REFERENCES assets(id),
    snapshot_id  INTEGER NOT NULL REFERENCES snapshots(id),
    fetched_at   TEXT NOT NULL,
    rating_count INTEGER NOT NULL,
    rating_avg   REAL,                   -- NULL when there are no ratings
    PRIMARY KEY (asset_id, snapshot_id)
);
