from datetime import datetime, timezone

import httpx
import pytest

from collector.fetch import Blocked, Fetcher
from collector.parse import ListingEntry
from db.migrate import connect, migrate
from db.store import save_snapshot, snapshot_exists

NOW = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)


def entry(i, price=500):
    return ListingEntry(i, f"https://x.itch.io/a{i}", f"A{i}", "X", price, False, None, False)


@pytest.fixture
def conn(tmp_path):
    c = connect(tmp_path / "t.db")
    migrate(c)
    return c


def test_migrate_is_idempotent(conn):
    assert migrate(conn) == []


def test_snapshot_roundtrip_and_append_only(conn):
    s1 = save_snapshot(conn, "pixel-art", "top-sellers", [entry(1), entry(2)], NOW)
    assert snapshot_exists(conn, "2026-12-04", "pixel-art", "top-sellers")
    later = datetime(2026, 12, 5, 12, 0, tzinfo=timezone.utc)
    s2 = save_snapshot(conn, "pixel-art", "top-sellers", [entry(2, 700), entry(1)], later)
    assert s2 != s1
    ranks = conn.execute("SELECT rank FROM listing_entries WHERE snapshot_id=? AND asset_id=2", (s2,)).fetchone()[0]
    assert ranks == 1
    # history of the first snapshot is untouched, first_seen_at not overwritten
    assert conn.execute("SELECT price_cents FROM asset_stats WHERE snapshot_id=? AND asset_id=2", (s1,)).fetchone()[0] == 500
    assert conn.execute("SELECT first_seen_at FROM assets WHERE id=1").fetchone()[0].startswith("2026-12-04")


def test_same_day_duplicate_snapshot_rejected(conn):
    save_snapshot(conn, "pixel-art", "top-sellers", [entry(1)], NOW)
    with pytest.raises(Exception):
        save_snapshot(conn, "pixel-art", "top-sellers", [entry(1)], NOW)


def test_empty_snapshot_refused(conn):
    with pytest.raises(ValueError):
        save_snapshot(conn, "pixel-art", "top-sellers", [], NOW)


def make_fetcher(tmp_path, handler, sleeps):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return Fetcher(client, tmp_path, "2026-12-04", sleep=sleeps.append, jitter=0)


def test_cache_prevents_refetch(tmp_path):
    calls = []
    def h(req):
        calls.append(1)
        return httpx.Response(200, text="ok")
    f = make_fetcher(tmp_path, h, [])
    assert f.get("https://itch.io/a") == "ok" and f.get("https://itch.io/a") == "ok"
    assert len(calls) == 1


def test_backoff_on_429_then_success(tmp_path):
    codes = iter([429, 503, 200])
    sleeps = []
    f = make_fetcher(tmp_path, lambda r: httpx.Response(next(codes), text="ok"), sleeps)
    assert f.get("https://itch.io/a") == "ok"
    assert [s for s in sleeps if s >= 4] == [4, 8]   # exponential backoff (ignoring throttle sleeps)


def test_rate_limit_between_requests(tmp_path):
    sleeps = []
    f = make_fetcher(tmp_path, lambda r: httpx.Response(200, text="ok"), sleeps)
    f.get("https://itch.io/a"); f.get("https://itch.io/b")
    assert any(s > 0 for s in sleeps)


def test_403_raises_blocked(tmp_path):
    f = make_fetcher(tmp_path, lambda r: httpx.Response(403), [])
    with pytest.raises(Blocked):
        f.get("https://itch.io/a")
