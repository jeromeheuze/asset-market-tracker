"""Parse itch.io listing pages (/game-assets/<type>/tag-<tag>).

Parsers fail loudly: any structural surprise raises ParseError rather than
returning partial or empty data. Markup assumptions are in docs/itch-markup.md.
"""
import re
from dataclasses import dataclass

from selectolax.lexbor import LexborHTMLParser as HTMLParser


class ParseError(Exception):
    pass


@dataclass(frozen=True)
class ListingEntry:
    asset_id: int
    url: str
    title: str
    creator: str
    price_cents: int | None   # minimum price from the "Pay $X or more" tooltip; None = no price tag
    on_sale: bool
    sale_pct: int | None
    in_bundle: bool


_PRICE_RE = re.compile(r"\$\s*([\d,]+(?:\.\d{1,2})?)")
_PCT_RE = re.compile(r"-(\d+)%")


def _text(node) -> str:
    return node.text(strip=True) if node is not None else ""


def parse_listing(html: str) -> list[ListingEntry]:
    cells = HTMLParser(html).css("div.game_cell")
    if not cells:
        raise ParseError("no div.game_cell found: markup changed, blocked, or wrong page")
    entries = []
    for cell in cells:
        gid = cell.attributes.get("data-game_id")
        link = cell.css_first("div.game_title a.title")
        author = cell.css_first("div.game_author a")
        if not gid or not gid.isdigit() or link is None or author is None:
            raise ParseError(f"incomplete game_cell (id={gid!r})")
        url = link.attributes.get("href") or ""
        title = _text(link)
        creator = _text(author)
        if not url.startswith("https://") or not title or not creator:
            raise ParseError(f"empty url/title/creator in game_cell {gid}")

        price_cents = None
        on_sale = False
        sale_pct = None
        in_bundle = False
        tag = cell.css_first("a.price_tag")
        if tag is not None:
            m = _PRICE_RE.search(tag.attributes.get("title") or "")
            if m:
                price_cents = round(float(m.group(1).replace(",", "")) * 100)
            on_sale = "sale" in (tag.attributes.get("class") or "").split()
            badge = _text(tag.css_first("div.sale_tag"))
            pm = _PCT_RE.search(badge)
            if pm:
                sale_pct = int(pm.group(1))
            in_bundle = badge.lower() == "in bundle"
        entries.append(ListingEntry(int(gid), url, title, creator, price_cents,
                                    on_sale, sale_pct, in_bundle))
    return entries


def parse_total_results(html: str) -> int:
    """Total listings in the filtered view, e.g. '25,765 results' (first page only)."""
    node = HTMLParser(html).css_first(".game_count")
    m = re.search(r"([\d,]+)\s+results?", _text(node)) if node is not None else None
    if not m:
        raise ParseError("result count (.game_count) not found")
    return int(m.group(1).replace(",", ""))
