"""Parse an individual itch.io asset page. Fails loudly on unexpected markup."""
import re
from dataclasses import dataclass

from selectolax.lexbor import LexborHTMLParser as HTMLParser

from collector.parse import ParseError

_TOOLTIP_RE = re.compile(r"([\d.]+) average rating from ([\d,]+) total ratings")
_TAG_RE = re.compile(r"/tag-([^/?#]+)$")


@dataclass(frozen=True)
class AssetPage:
    asset_id: int
    rating_count: int
    rating_avg: float | None
    tags: tuple[str, ...]


def parse_asset_page(html: str, expected_id: int) -> AssetPage:
    tree = HTMLParser(html)
    ids = {n.attributes.get("data-game_id") for n in tree.css("[data-game_id]")}
    if str(expected_id) not in ids:
        raise ParseError(f"asset page does not contain game id {expected_id} (found {sorted(i for i in ids if i)})")
    if tree.css_first("div.game_info_panel_widget") is None:
        raise ParseError(f"asset {expected_id}: info panel missing, markup changed?")

    agg = tree.css_first("div.aggregate_rating")
    if agg is None:
        rating_count, rating_avg = 0, None   # itch.io omits the widget when nothing is rated
    else:
        m = _TOOLTIP_RE.search(agg.attributes.get("data-tooltip") or "")
        if not m:
            raise ParseError(f"asset {expected_id}: unreadable rating tooltip")
        rating_avg, rating_count = float(m.group(1)), int(m.group(2).replace(",", ""))

    tags = []
    for tr in tree.css("div.game_info_panel_widget tr"):
        cells = tr.css("td")
        if cells and cells[0].text(strip=True) == "Tags":
            for a in tr.css("a"):
                m = _TAG_RE.search(a.attributes.get("href") or "")
                if m:
                    tags.append(m.group(1))
    return AssetPage(expected_id, rating_count, rating_avg, tuple(tags))
