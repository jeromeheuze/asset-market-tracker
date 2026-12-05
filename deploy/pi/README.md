# Running the tracker on a Raspberry Pi

1. **Stop the Windows task first** so two machines don't both snapshot:
   `schtasks /Change /TN "AssetMarketTracker" /DISABLE`
2. On the Pi: `git clone <tracker repo> ~/asset-market-tracker`
3. Copy the history once from the PC (append-only DB, so only ever copy it once):
   `scp C:/github/asset-market-tracker/data/market.db pi@<pi>:~/asset-market-tracker/data/`
4. Clone the website repo for publishing: `git clone <laravel repo> ~/10kgamestudio-laravel`
   and give the Pi push access with a **deploy key** (GitHub repo -> Settings -> Deploy keys,
   tick "Allow write access"; generate with `ssh-keygen -t ed25519 -f ~/.ssh/laravel_deploy`,
   use the `git@github.com:` remote and an `~/.ssh/config` Host entry pointing at that key).
   Set `git config user.name/user.email` in that clone.
5. `bash deploy/pi/setup_pi.sh`, then edit `~/.config/asset-market.env`.
6. Test: `FORCE_GAME_STATS=1 sudo -E systemctl start asset-market.service`, then `tail -f data/daily.log`.

Daily at 09:00: collect 5 tags, weekly report, dashboard, export `asset_market_data.json`.
Sundays (UTC): also itch.io + Steam game stats -> `pixel_report_stats.json`.
Changed JSON is committed and pushed to the website repo, which triggers the deploy.
Alerts: set `HC_URL` to a healthchecks.io check; it gets /start, success, or /fail pings.
Mining can keep running; the job runs at Nice=10.
