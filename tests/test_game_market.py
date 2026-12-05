from pathlib import Path

from collector.parse_game import parse_game_page
from reports.pixel_game_market import price_bucket, summarize

FIX = Path(__file__).resolve().parent.parent / "fixtures"


def test_parse_game_page_fixture():
    g = parse_game_page((FIX / "game_trench_engr.html").read_text(encoding="utf-8"), 5386188)
    assert g.rating_count == 5 and g.rating_avg == 4.8 and g.price_cents == 2499   # original price, not the 19.99 sale price
    assert "Strategy" in g.genres and g.made_with == ("MonoGame",) and "pixel-art" in g.tags


def test_game_page_wrong_id_raises():
    import pytest
    from collector.parse import ParseError
    with pytest.raises(ParseError):
        parse_game_page((FIX / "game_trench_engr.html").read_text(encoding="utf-8"), 1)


def test_price_bucket():
    assert price_bucket(None) == "Free / name your price" and price_bucket(0) == "Free / name your price"
    assert price_bucket(299) == "$1–3" and price_bucket(499) == "$4–7" and price_bucket(1999) == "$13–20"
    assert price_bucket(2500) == "$20+"


def test_summarize():
    rows = [{"title": f"G{i}", "creator": "A" if i < 2 else "B", "url": "u", "price_cents": p, "on_sale": i == 0,
             "in_bundle": False, "rating_count": n, "rating_avg": a, "genres": ["RPG"], "made_with": ["Godot"],
             "platforms": ["Windows"]} for i, (p, n, a) in enumerate([(500, 100, 4.9), (None, 0, None), (1500, 30, 4.2), (300, 5, 3.0)])]
    s = summarize(rows)
    assert s["sample_size"] == 4 and s["price_buckets"]["$4–7"] == 1 and s["price_buckets"]["Free / name your price"] == 1
    assert s["on_sale_share_pct"] == 25 and s["median_price_priced"] == 5.0
    assert s["rating_avg_buckets"]["4.5+"] == 1 and s["rating_avg_buckets"]["No ratings yet"] == 1
    assert s["top_by_rating_count"][0]["rating_count"] == 100
    assert [r["title"] for r in s["top_by_rating_avg_25plus"]] == ["G0", "G2"]
