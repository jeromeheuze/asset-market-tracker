from datetime import datetime, timezone

from collector.parse import ListingEntry
from collector.parse_asset import AssetPage
from db.migrate import connect, migrate
from db.store import save_asset_page, save_snapshot
from reports.export_json import export


def ts(d):
    return datetime(2026, 12, d, 9, tzinfo=timezone.utc)


def test_export_growth_and_heat(tmp_path):
    conn = connect(tmp_path / "t.db"); migrate(conn)
    e = ListingEntry(1, "https://x.itch.io/a", "A", "C", 500, False, None, False)
    for d, n in ((1, 10), (8, 24)):
        sid = save_snapshot(conn, "tileset", "top-sellers", [e], ts(d), total_results=2000)
        save_asset_page(conn, sid, AssetPage(1, n, 4.5, ()), ts(d))
    data = export(conn)
    t = data["tags"][0]
    assert t["growth_per_week"] == 14.0 and t["heat_per_1k_listings"] == 7.0
    assert t["top"][0]["growth_per_week"] == 14.0 and data["thin_data"] is True


def test_export_single_day_has_no_growth(tmp_path):
    conn = connect(tmp_path / "t.db"); migrate(conn)
    e = ListingEntry(1, "https://x.itch.io/a", "A", "C", 500, False, None, False)
    save_snapshot(conn, "ui", "top-sellers", [e], ts(1), total_results=10)
    t = export(conn)["tags"][0]
    assert t["growth_per_week"] is None and t["heat_per_1k_listings"] is None
