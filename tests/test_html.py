from datetime import datetime, timezone

from collector.parse import ListingEntry
from db.migrate import connect, migrate
from db.store import save_snapshot
from reports.html import money, render


def test_money():
    assert money(None) == "n/a" and money(0) == "$0" and money(1500) == "$15" and money(250) == "$2.50"


def test_render_escapes_and_labels(tmp_path):
    conn = connect(tmp_path / "t.db"); migrate(conn)
    e = ListingEntry(1, "https://x.itch.io/a", "<script>alert(1)</script>", "A&B", 500, False, None, False)
    save_snapshot(conn, "ui", "top-sellers", [e], datetime(2026, 12, 5, tzinfo=timezone.utc), 99)
    html = render(conn)
    assert "<script>alert" not in html and "&lt;script&gt;" in html and "A&amp;B" in html
    assert "Estimates only" in html and "Thin data" in html


def test_render_empty(tmp_path):
    conn = connect(tmp_path / "t.db"); migrate(conn)
    assert "No snapshots yet" in render(conn)
