"""Append-only writes. Snapshots/entries/stats are only ever inserted."""
import sqlite3
from datetime import datetime, timezone

from collector.parse import ListingEntry


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def snapshot_exists(conn, run_date: str, tag: str, listing_type: str) -> bool:
    return conn.execute(
        "SELECT 1 FROM snapshots WHERE run_date=? AND tag=? AND listing_type=?",
        (run_date, tag, listing_type)).fetchone() is not None


def save_snapshot(conn: sqlite3.Connection, tag: str, listing_type: str,
                  entries: list[ListingEntry], now: datetime,
                  total_results: int | None = None) -> int:
    """Insert one snapshot atomically; ranks follow list order starting at 1."""
    if not entries:
        raise ValueError("refusing to write an empty snapshot")
    ts = now.astimezone(timezone.utc).isoformat(timespec="seconds")
    with conn:
        cur = conn.execute(
            "INSERT INTO snapshots (run_at, run_date, tag, listing_type, total_results) VALUES (?,?,?,?,?)",
            (ts, ts[:10], tag, listing_type, total_results))
        sid = cur.lastrowid
        for rank, e in enumerate(entries, start=1):
            conn.execute(
                "INSERT INTO assets (id, url, title, creator, first_seen_at) VALUES (?,?,?,?,?) "
                "ON CONFLICT(id) DO UPDATE SET url=excluded.url, title=excluded.title, "
                "creator=excluded.creator",
                (e.asset_id, e.url, e.title, e.creator, ts))
            conn.execute("INSERT INTO listing_entries (snapshot_id, rank, asset_id) VALUES (?,?,?)",
                         (sid, rank, e.asset_id))
            conn.execute(
                "INSERT INTO asset_stats (asset_id, snapshot_id, price_cents, sale_pct, on_sale, in_bundle) "
                "VALUES (?,?,?,?,?,?)",
                (e.asset_id, sid, e.price_cents, e.sale_pct, int(e.on_sale), int(e.in_bundle)))
            conn.execute("INSERT OR IGNORE INTO tags (asset_id, tag) VALUES (?,?)", (e.asset_id, tag))
    return sid


def assets_missing_page_stats(conn, snapshot_id: int, top_n: int) -> list[tuple[int, str]]:
    """(asset_id, url) for the snapshot's top-N entries not yet collected."""
    rows = conn.execute(
        "SELECT a.id, a.url FROM listing_entries l JOIN assets a ON a.id = l.asset_id "
        "WHERE l.snapshot_id=? AND l.rank<=? AND NOT EXISTS ("
        "  SELECT 1 FROM asset_page_stats p WHERE p.asset_id=l.asset_id AND p.snapshot_id=l.snapshot_id) "
        "ORDER BY l.rank", (snapshot_id, top_n))
    return [(r[0], r[1]) for r in rows]


def save_asset_page(conn, snapshot_id: int, page, now: datetime) -> None:
    ts = now.astimezone(timezone.utc).isoformat(timespec="seconds")
    with conn:
        conn.execute(
            "INSERT INTO asset_page_stats (asset_id, snapshot_id, fetched_at, rating_count, rating_avg) "
            "VALUES (?,?,?,?,?)", (page.asset_id, snapshot_id, ts, page.rating_count, page.rating_avg))
        for t in page.tags:
            conn.execute("INSERT OR IGNORE INTO tags (asset_id, tag) VALUES (?,?)", (page.asset_id, t))
