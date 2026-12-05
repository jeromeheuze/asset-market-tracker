# Asset Market Tracker

Daily snapshots of itch.io game-asset listings, used to estimate (via proxies, never real sales) which asset types sell. See CLAUDE.md for rules.

```
pip install -r requirements.txt
copy .env.example .env        # set TRACKER_CONTACT_URL
python -m collector.run --tags pixel-art,tileset
python -m pytest
```
Data lands in `data/market.db`; raw HTML cache in `data/raw/<date>/`. Re-running the same day skips tags already snapshotted.
