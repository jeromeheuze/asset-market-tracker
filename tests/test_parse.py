from pathlib import Path

import pytest

from collector.parse import ParseError, parse_listing, parse_total_results

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "pixel-art_top-sellers.html"


@pytest.fixture(scope="module")
def entries():
    return parse_listing(FIXTURE.read_text(encoding="utf-8"))


def test_page_has_36_unique_entries(entries):
    assert len(entries) == 36
    assert len({e.asset_id for e in entries}) == 36


def test_first_entry_fields(entries):
    e = entries[0]
    assert e.asset_id == 671751
    assert e.url == "https://limezu.itch.io/moderninteriors"
    assert e.title == "Modern Interiors - RPG Tileset [16X16]"
    assert e.creator == "LimeZu"
    assert e.on_sale and e.sale_pct == 50


def test_price_and_sale_parsing(entries):
    swords = next(e for e in entries if e.asset_id == 5221938)
    assert swords.price_cents == 1500 and swords.on_sale and swords.sale_pct == 50


def test_bundle_flag(entries):
    tf = next(e for e in entries if e.asset_id == 53798)
    assert tf.in_bundle and tf.price_cents == 1000 and not tf.on_sale


def test_all_entries_complete(entries):
    assert all(e.title and e.creator and e.url.startswith("https://") for e in entries)


def test_empty_page_raises():
    with pytest.raises(ParseError):
        parse_listing("<html><body>nothing here</body></html>")


def test_incomplete_cell_raises():
    with pytest.raises(ParseError):
        parse_listing('<div class="game_cell" data-game_id="1"></div>')


def test_total_results():
    assert parse_total_results(FIXTURE.read_text(encoding="utf-8")) == 25765


def test_total_results_missing_raises():
    with pytest.raises(ParseError):
        parse_total_results("<html></html>")
