"""Parse an individual itch.io GAME page (info panel: genre, made with, platforms, tags, rating).

Fails loudly on unexpected markup, like the other parsers. See docs/itch-markup.md.
"""
import re
from dataclasses import dataclass

from selectolax.lexbor import LexborHTMLParser as HTMLParser

from collector.parse import ParseError

_TOOLTIP_RE = re.compile(r"([\d.]+) average rating from ([\d,]+) total ratings")
_TAG_HREF_RE = re.compile(r"/tag-([^/?#]+)$")
_OFFER_RE = re.compile(r'"offers":.{0,400}?"price":"([\d.]+)"', re.S)
_ORIG_RE = re.compile(r'original_price"[^>]*>\$([\d,.]+)')


@dataclass(frozen=True)
class GamePage:
    game_id: int
    rating_count: int
    rating_avg: float | None
    genres: tuple[str, ...]
    made_with: tuple[str, ...]
    platforms: tuple[str, ...]
    tags: tuple[str, ...]
    price_cents: int | None = None   # list price before any sale discount; None = no fixed price (free / name your price)


def _row_values(row) -> tuple[str, ...]:
    links = [a.text(strip=True) for a in row.css("td")[1].css("a")] if len(row.css("td")) > 1 else []
    return tuple(t for t in links if t)


def parse_game_page(html: str, expected_id: int) -> GamePage:
    tree = HTMLParser(html)
    ids = {n.attributes.get("data-game_id") for n in tree.css("[data-game_id]")}
    if str(expected_id) not in ids:
        raise ParseError(f"game page does not contain game id {expected_id}")
    if tree.css_first("div.game_info_panel_widget") is None:
        raise ParseError(f"game {expected_id}: info panel missing, markup changed?")

    agg = tree.css_first("div.aggregate_rating")
    if agg is None:
        rating_count, rating_avg = 0, None
    else:
        m = _TOOLTIP_RE.search(agg.attributes.get("data-tooltip") or "")
        if not m:
            raise ParseError(f"game {expected_id}: unreadable rating tooltip")
        rating_avg, rating_count = float(m.group(1)), int(m.group(2).replace(",", ""))

    rows = {}
    tag_slugs = ()
    for tr in tree.css("div.game_info_panel_widget tr"):
        cells = tr.css("td")
        if len(cells) < 2:
            continue
        label = cells[0].text(strip=True)
        rows[label] = _row_values(tr)
        if label == "Tags":
            tag_slugs = tuple(m.group(1) for a in tr.css("a") if (m := _TAG_HREF_RE.search(a.attributes.get("href") or "")))
    price = None
    orig = _ORIG_RE.search(html)
    offer = _OFFER_RE.search(html)
    if orig:
        price = round(float(orig.group(1).replace(",", "")) * 100)
    elif offer:
        price = round(float(offer.group(1)) * 100)
    return GamePage(expected_id, rating_count, rating_avg, rows.get("Genre", ()), rows.get("Made with", ()),
                    rows.get("Platforms", ()), tag_slugs, price)
