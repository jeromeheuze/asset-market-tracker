# Publishing to the website

The Pi never touches the Laravel repo. It PUTs JSON to an API; the site stores it in its database.

## Flow
`deploy/pi/daily.sh` -> `PUT https://10kgame.studio/api/market-data/{name}`, header `Authorization: Bearer <MARKET_DATA_TOKEN>`, body = the JSON object.

Allowed names: `asset_market_data` (daily), `pixel_report_stats` (Sundays). Responses: 200 `{"status":"success",...}`, 401 bad/missing token, 404 unknown name, 413 over 2 MB, 422 body is not a non-empty JSON object, 500 token not configured on the site.

## Health and the online indicator
- `POST /api/tracker/heartbeat` (same bearer token; body `{host, uptime_s, temp_c}`) is sent every 5 min by `asset-market-heartbeat.timer`. Stored as the `tracker_heartbeat` row; its `updated_at` is the device's last-seen time. Online = last heartbeat under 20 min old.
- `GET /health/market-data` (public, no secrets): 200 `status: ok` only when the device is online AND `asset_market_data` was pushed within 36 h AND `pixel_report_stats` within 200 h; otherwise 503. Point an uptime monitor at it.
- Both report pages show a badge under the hero: "Tracker online/offline" plus "Data updated X ago" (amber when stale).

## Site side (10kgamestudio-laravel, Laravel Cloud)
- `MarketDataController@store`, table `market_datasets(name, payload, timestamps)`, route throttled to 30/min, CSRF-exempt.
- Pages read the database first and fall back to the JSON committed in the repo (`public/data/*.json`), so a fresh deploy or an empty database still renders.
- Cloud env: `MARKET_DATA_TOKEN` (secret), `CACHE_STORE=file` (required: the throttle middleware would otherwise use a non-existent `cache` table once a database is attached), database `10kgamestudio_laravel` attached, deploy command `php artisan migrate --force`.

## Pi side
`~/.config/asset-market.env`: `SITE_URL=https://10kgame.studio`, `MARKET_DATA_TOKEN=...`, optional `HC_URL` (healthchecks.io-style ping: /start, success, /fail). Never commit it. The token was generated once and is saved locally (gitignored) in `data/market_data_token.txt` on the dev PC; rotate it by changing the Cloud env var and the Pi env file together.

## Test by hand
```
curl -X PUT -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" --data-binary @data/reports/asset_market_data.json https://10kgame.studio/api/market-data/asset_market_data
```
Check `data/daily.log` on the Pi for lines like `publish asset_market_data -> HTTP 200`.
