# Running the tracker on a Raspberry Pi

1. **Stop the Windows task first** so two machines don't both snapshot:
   `schtasks /Change /TN "AssetMarketTracker" /DISABLE`
2. On the Pi: `git clone https://github.com/jeromeheuze/asset-market-tracker.git ~/asset-market-tracker`
3. Copy the history once from the PC (append-only DB, so only ever copy it once):
   `scp C:/github/asset-market-tracker/data/market.db <user>@<pi>:~/asset-market-tracker/data/`
4. `bash deploy/pi/setup_pi.sh`, then edit `~/.config/asset-market.env` and set
   `MARKET_DATA_TOKEN` to the same value as the website's `MARKET_DATA_TOKEN` env var.
5. Test: `FORCE_GAME_STATS=1 sudo -E systemctl start asset-market.service`, then `tail -f data/daily.log`
   (look for `publish ... -> HTTP 200`).

Daily at 09:00: collect 5 tags, weekly report, dashboard, then
`PUT $SITE_URL/api/market-data/asset_market_data`. Sundays (UTC) also itch.io + Steam
game stats -> `pixel_report_stats`. The website stores them in its database; no git or deploy needed.
Heartbeat: `asset-market-heartbeat.timer` POSTs to `$SITE_URL/api/tracker/heartbeat` every 5 minutes (host, uptime, CPU temp). The report pages show "Tracker online" while the last heartbeat is under 20 minutes old, and `/health/market-data` returns 503 when the device or data is stale.
Alerts: set `HC_URL` to a healthchecks.io check; it gets /start, success, or /fail pings.
Mining can keep running; the job runs at Nice=10.
