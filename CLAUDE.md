# CLAUDE.md — Asset Market Tracker (itch.io)

Instructions for Claude Code working in this repo.

## Project purpose
Build a market-intelligence tool that snapshots itch.io game-asset listings over time and turns them into reports on what asset types are selling. itch.io does not expose other sellers' sales, so everything here is built from proxy signals (rank, rating counts, price, tags, update dates). Never present proxies as real sales figures.

Primary uses:
1. Internal research: decide which asset packs to make next (pixel art, tilesets, UI, SFX, music, isekai themes).
2. Possible product: monthly "Pixel Asset Market" report and/or a public leaderboard site under 10k Game Studio.

## Stack
- Scraper/collector: Python 3.11+, `httpx`, `selectolax` (lexbor backend).
- Storage: SQLite (`data/market.db`), plain SQL migrations in `migrations/`.
- Reports: Python generating Markdown first; HTML/PDF later.
- Frontend (later, optional): Laravel + Blade. No WordPress.
- Keep dependencies minimal. Ask before adding a new one.

## Repo layout
```
/collector      scraping + parsing code
/db             schema, migrations, query helpers
/reports        report generators and templates
/tests          parser tests with saved HTML fixtures
/fixtures       saved sample HTML pages (small, committed)
/data           SQLite db, raw cache (gitignored)
/docs           specs and notes
```

## Data sources, in priority order
1. Ranked listing pages: top-sellers, newest, top-rated under `/game-assets`, filtered by tag (e.g. `pixel-art`, `tileset`, `ui`, `sfx`, `music`, `isekai`). Best signal.
2. Individual asset pages: price, tags, rating count and average, comment count, devlog count, release and last-updated dates, sale badge.
3. Official itch.io API: only for the owner's own account (own games, purchases, keys). Use it to calibrate proxies against real sales. Never used for other sellers' data.

## Scraping rules (non-negotiable)
- Check and respect `robots.txt` and itch.io terms before adding any new endpoint.
- Identify the bot with a clear User-Agent including a contact URL.
- Rate limit: at most 1 request per 2 seconds, with jitter. Back off exponentially on 429/5xx.
- Cache raw HTML on disk keyed by URL and date. Never refetch a page already fetched in the same snapshot run.
- Snapshot cadence: once daily per tag at most. No hammering, no parallel bursts.
- No login-gated scraping, no bypassing blocks or CAPTCHAs. If blocked, stop and report.
- Do not republish creators' images, descriptions, or files. Store and show only metrics, titles, creator names, and links back to itch.io.

## Data model (starting point)
- `snapshots(id, run_at, tag, listing_type)`
- `listing_entries(snapshot_id, rank, asset_id)`
- `assets(id, url, title, creator, first_seen_at)`
- `asset_stats(asset_id, snapshot_id, price_cents, rating_count, rating_avg, comment_count, devlog_count, updated_at, on_sale)`
- `tags(asset_id, tag)`

Rules: append-only snapshots (never overwrite history), store UTC timestamps, store prices as integer cents with currency.

## Metrics the reports compute
- Rank velocity: entries/exits and movement in top-N per tag per period.
- Rating-count growth per week: main buyer proxy.
- Price-band analysis: distribution of top-seller prices.
- Tag/niche heat: demand proxy vs. number of competing listings.
- Sale and bundle effect: rank change during sales.
- Creator concentration: share of top slots held by the biggest creators.
- Calibration: compare proxies to the owner's real sales and report the correlation.

Every report must label figures as estimates/proxies, state the date range and sample size, and flag thin data (fewer than ~3 weeks of snapshots).

## How to work
- Plan first for anything touching more than 3 files; summarize the plan in a few lines, then build.
- Work in small steps. Run tests after each meaningful change.
- Parsers get tests built on saved HTML fixtures. When itch.io markup changes, update the fixture and the parser together. Parsers must fail loudly (raise, log) rather than silently write empty data.
- Never write secrets (API keys) into code or commits. Use `.env`, and keep `.env.example` current.
- Don't delete or rewrite existing snapshot data. Schema changes go through migrations.
- Prefer clear, boring code over clever code. Add comments only where intent isn't obvious.

## Commands (keep this section updated)
```
python -m collector.run --tags pixel-art,tileset   # snapshots + asset pages for top 36 (--pages N, --page-top N, --listing ...)
python -m reports.weekly                           # weekly report -> data/reports/weekly-<date>.md (--end, --days, --top)
python -m pytest                                   # run tests
python -m reports.html                             # static dashboard -> data/reports/index.html
```

## Definition of done for a task
- Code runs end to end on a small real or fixture dataset.
- Tests added or updated and passing.
- README/CLAUDE.md commands updated if they changed.
- Any assumption about itch.io markup or behavior is noted in `/docs`.

## Milestones
1. Schema + migrations. (done)
2. Collector for one tag (`pixel-art`) top-sellers listing, with fixtures and tests. (done)
3. Daily snapshot runner for 5-10 tags.
4. Weekly Markdown report with rank velocity, price bands, and rating-count growth. (done; needs 2+ days of data to show trends)
5. Run for 3-4 weeks, then evaluate whether the signal is good enough to productize.

## Open questions (ask the owner, don't guess)
- Internal tool only, or sold as a report/product?
- Which tags matter most for the first run?
- Include other marketplaces (Unity Asset Store, Fab, GameDev Market, OpenGameArt) in v2?
