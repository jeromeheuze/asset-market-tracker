# Pixel game market report (itch.io + Steam)

Feeds `https://10kgame.studio/pixel-report`. Weekly (Sundays UTC on the Pi), about 140 itch.io requests plus about 7 Steam requests. All figures are proxies; neither store publishes sales.

## itch.io (`python -m reports.pixel_game_market --out PATH`)
- Counts from `.game_count` for: Pixel Art total, free, top-sellers list, on sale, and engine/genre tags combined with Pixel Art.
- Top 100 of the top-sellers list (3 pages x 36), then each game's page (price, rating count/avg, genres, Made with, platforms).
- Output keys: `counts`, `top_sellers` (price buckets, median priced, on-sale share, rating buckets, top by rating count, top by rating avg with 25+ ratings, made_with, genres, platforms, creator concentration), `requests_made`, `generated_at`.
- Writes the whole file. Run it BEFORE steam_pixel.

## Steam (`python -m reports.steam_pixel --out PATH`)
- Endpoint: `https://store.steampowered.com/search/results/?query&tags=3964&filter=topsellers&infinite=1&cc=us&l=english&start=N&count=100` (tag 3964 = Pixel Graphics). The returned `results_html` is parsed for appid, title, price (`data-price-final`, cents, current price including active discounts), discount, review % and count (from the tooltip), and release year.
- `json=1` returns only names and logos: do not use it. SteamSpy's tag endpoint was unreliable (returned `{}` / the same page of games); not used.
- Totals: all Pixel Graphics games, free (`maxprice=free`), and the top-sellers list size (Steam caps it, 1,100 on 2026-12-05).
- 5 pages x 100 = top 500. robots.txt (checked 2026-12-05) does not disallow `/search/results/`. 1 request per 2 s, User-Agent with a contact URL.
- MERGES a `steam` key into the existing file; does not touch the itch.io keys.

## Caveats stated on the page
Tags are self-assigned and overlap; itch.io "free" includes jam and name-your-price games; engine counts are minimums; Steam has no engine field in its public search; Steam prices include active discounts, itch.io prices are list prices; Steam reviews are lifetime totals so older hits dominate review-count rankings.
