# Asset Market Tracker

Daily snapshots of itch.io game-asset listings, used to estimate (via proxies, never real sales) which asset types sell, plus a weekly itch.io + Steam pixel-game market report. See CLAUDE.md for rules.

```
pip install -r requirements.txt
copy .env.example .env        # set TRACKER_CONTACT_URL
python -m collector.run --tags pixel-art,tileset,ui,sfx,music --pages 2
python -m reports.weekly
python -m pytest
```
Data lands in `data/market.db`; raw HTML cache in `data/raw/<date>/`. Re-running the same day skips tags already snapshotted.

Production runs on a Raspberry Pi (`deploy/pi/`), which publishes JSON to the 10kgame.studio API. Docs: `docs/itch-markup.md`, `docs/pixel-game-market.md`, `docs/publishing.md`, `deploy/pi/README.md`.
