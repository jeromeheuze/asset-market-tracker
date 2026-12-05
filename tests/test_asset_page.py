from pathlib import Path
from datetime import datetime, timezone

import pytest

from collector.parse import ParseError
from collector.parse_asset import parse_asset_page
from db.migrate import connect, migrate
from db.store import assets_missing_page_stats, save_asset_page, save_snapshot
from collector.parse import ListingEntry

FIX = Path(__file__).resolve().parent.parent / "fixtures"


def load(name):
    return (FIX / name).read_text(encoding="utf-8")


def test_rating_and_tags_popular_asset():
    p = parse_asset_page(load("asset_moderninteriors.html"), 671751)
    assert p.rating_count == 617 and p.rating_avg == 4.89
    assert "pixel-art" in p.tags and len(p.tags) >= 5


def test_second_asset():
    p = parse_asset_page(load("asset_timefantasy.html"), 53798)
    assert (p.rating_count, p.rating_avg) == (31, 4.68)
    assert "pixel-art" in p.tags


def test_wrong_id_raises():
    with pytest.raises(ParseError):
        parse_asset_page(load("asset_timefantasy.html"), 1)


def test_non_asset_page_raises():
    with pytest.raises(ParseError):
        parse_asset_page("<html><body>blocked</body></html>", 1)


def test_unrated_asset_has_zero_count():
    html = load("asset_timefantasy.html")
    # strip the rating widget by renaming its class; the page is otherwise valid
    p = parse_asset_page(html.replace('class="aggregate_rating"', 'class="x"'), 53798)
    assert p.rating_count == 0 and p.rating_avg is None


def test_store_page_stats_resumable(tmp_path):
    conn = connect(tmp_path / "t.db"); migrate(conn)
    now = datetime(2026, 12, 5, tzinfo=timezone.utc)
    es = [ListingEntry(i, f"https://x.itch.io/a{i}", f"A{i}", "X", 100, False, None, False) for i in (1, 2, 3)]
    sid = save_snapshot(conn, "pixel-art", "top-sellers", es, now)
    assert [a for a, _ in assets_missing_page_stats(conn, sid, 2)] == [1, 2]
    from collector.parse_asset import AssetPage
    save_asset_page(conn, sid, AssetPage(1, 5, 4.5, ("pixel-art", "rpg")), now)
    assert [a for a, _ in assets_missing_page_stats(conn, sid, 3)] == [2, 3]
    assert conn.execute("SELECT COUNT(*) FROM tags WHERE asset_id=1").fetchone()[0] == 2   # pixel-art deduped
