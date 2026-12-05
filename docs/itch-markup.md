# itch.io markup assumptions (verified 2026-12-05)

- robots.txt (checked 2026-12-05) disallows `/search`, `/embed/`, `/checkout/`, downloads etc. `/game-assets/...` listings are allowed.
- Listing URL: `https://itch.io/game-assets/<top-sellers|newest|top-rated>/tag-<tag>`, pagination `?page=N`, 36 cells per page.
- Each result is `div.game_cell[data-game_id]`; title/url in `div.game_title a.title`; creator in `div.game_author a` (first link).
- Price: `a.price_tag` with `title="Pay $X or more for this asset pack"`. The tooltip price is the CURRENT price (already discounted during a sale); `$0` can mean pay-what-you-want/free. Class `sale` on the tag marks a sale; `div.sale_tag` holds `-NN%` or `In bundle`.
- Cells with no `a.price_tag` exist (about 4 of 36 on the fixture); stored as `price_cents = NULL` (meaning unknown, possibly free). Verify when asset-page collection is added.
- The listing does NOT include rating counts, comments or update dates. Those need individual asset pages (not built yet).
- Fixture `fixtures/pixel-art_top-sellers.html` is a real page, used only for parser tests.
- selectolax: use the lexbor backend (modest backend raises ImportError).
- Tag `isekai` has NO game-assets listing (page renders with zero cells, 2026-12-05); the parser raises by design. `japanese` and `anime` return results. Choose themed tags that exist before adding them to the daily list.

## Asset pages (verified 2026-12-05)
- Rating: `div.aggregate_rating[data-tooltip="4.89 average rating from 617 total ratings"]`. The widget is absent when unrated; stored as count 0, avg NULL.
- Tags: info-panel row whose first cell is "Tags"; slugs come from `/game-assets/tag-<slug>` hrefs.
- Page identity check: `[data-game_id]` must equal the expected asset id, otherwise ParseError.
- NOT collected (no reliable total on the page): comment count (paginated), devlog count, last-updated date. The columns exist in `asset_stats` but stay NULL.
- Data lands in `asset_page_stats` (insert-only, per asset per snapshot). A run costs ~180 requests (~7 min at 2s + jitter); runs are resumable.

## Report notes
- "free/unknown" price band merges price $0 (free or pay-what-you-want) with cells that have no price tag; they can't be told apart from listings alone.
- Not yet in the report: tag/niche heat, calibration (needs the owner's real sales via the API), rank change during sales (needs multi-week data).

## Niche heat
- Listing total comes from `.game_count` ("25,765 results") on page 1 and is stored in `snapshots.total_results` (migration 003). Snapshots taken 2026-12-05 were backfilled from the cached HTML.
- Heat = summed weekly rating growth of the top 36 / total listings x 1,000. It needs 2+ days of asset pages; until then the report shows listings and median ratings only.
