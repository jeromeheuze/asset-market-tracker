from datetime import datetime, timezone

from collector.parse import ListingEntry
from collector.parse_asset import AssetPage
from db.migrate import connect, migrate
from db.store import save_asset_page, save_snapshot
from reports.weekly import band, build_report


def ts(d):
    return datetime(2026, 12, d, 9, tzinfo=timezone.utc)


def e(i, price, creator="C", sale=False):
    return ListingEntry(i, f"https://x.itch.io/a{i}", f"A{i}", creator, price, sale, 50 if sale else None, False)


def test_band():
    assert band(None) == "free/unknown" and band(0) == "free/unknown"
    assert band(499) == "$0.01-$4.99" and band(500) == "$5-$9.99" and band(2500) == "$20+"


def test_report_velocity_growth_and_flags(tmp_path):
    conn = connect(tmp_path / "t.db"); migrate(conn)
    s1 = save_snapshot(conn, "pixel-art", "top-sellers", [e(1, 500), e(2, 1500), e(3, 0)], ts(1))
    for i, n in ((1, 10), (2, 20), (3, 0)):
        save_asset_page(conn, s1, AssetPage(i, n, 4.5, ()), ts(1))
    s2 = save_snapshot(conn, "pixel-art", "top-sellers", [e(2, 1500), e(4, 300, sale=True), e(1, 500)], ts(8))
    for i, n in ((1, 17), (2, 20), (4, 1)):
        save_asset_page(conn, s2, AssetPage(i, n, 4.5, ()), ts(8))
    text = build_report(conn, "2026-12-08", 8, 36)
    assert "estimates/proxies" in text and "Thin data" in text
    assert "1 entered, 1 exited" in text
    assert "+7.0/wk" in text                       # asset 1: 10 -> 17 over 7 days
    assert "1/3 on sale" in text
    assert "## Niche heat" in text
    # total_results was not recorded for these snapshots -> listings n/a, heat n/a
    assert "| pixel-art | n/a |" in text


def test_heat_computed_with_listing_counts(tmp_path):
    conn = connect(tmp_path / "t.db"); migrate(conn)
    s1 = save_snapshot(conn, "tileset", "top-sellers", [e(1, 500)], ts(1), total_results=2000)
    save_asset_page(conn, s1, AssetPage(1, 10, 4.5, ()), ts(1))
    s2 = save_snapshot(conn, "tileset", "top-sellers", [e(1, 500)], ts(8), total_results=2000)
    save_asset_page(conn, s2, AssetPage(1, 24, 4.5, ()), ts(8))
    text = build_report(conn, "2026-12-08", 8, 36)
    assert "| tileset | 2,000 | 24 | 14.0 | 7.00 |" in text   # 14 ratings/wk per 2,000 listings = 7 per 1k


def test_single_snapshot_degrades_gracefully(tmp_path):
    conn = connect(tmp_path / "t.db"); migrate(conn)
    save_snapshot(conn, "ui", "top-sellers", [e(1, 100)], ts(1))
    text = build_report(conn, "2026-12-07", 7, 36)
    assert "needs at least 2 snapshots" in text and "not computable yet" in text


def test_empty_db(tmp_path):
    conn = connect(tmp_path / "t.db"); migrate(conn)
    assert "No snapshots" in build_report(conn, "2026-12-07", 7, 36)
