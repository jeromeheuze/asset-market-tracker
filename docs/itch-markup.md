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
