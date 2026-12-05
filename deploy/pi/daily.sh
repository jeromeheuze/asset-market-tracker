#!/usr/bin/env bash
# Daily job on the Raspberry Pi: collect -> reports -> PUT the JSON to the website API.
# Config comes from ~/.config/asset-market.env (see README.md).
set -uo pipefail
cd "$(dirname "$0")/../.."
ROOT="$(pwd)"
# shellcheck disable=SC1090
[ -f "$HOME/.config/asset-market.env" ] && . "$HOME/.config/asset-market.env"
: "${SITE_URL:?set SITE_URL in ~/.config/asset-market.env}"
: "${MARKET_DATA_TOKEN:?set MARKET_DATA_TOKEN in ~/.config/asset-market.env}"
OUT="$ROOT/data/reports"
PY="$ROOT/.venv/bin/python"
LOG="$ROOT/data/daily.log"
mkdir -p "$ROOT/data"
ping_hc() { [ -n "${HC_URL:-}" ] && curl -fsS -m 10 --retry 3 "$HC_URL$1" >/dev/null 2>&1 || true; }
ping_hc /start

fail=0
run() { echo "== $(date -u +%FT%TZ) $*" >> "$LOG"; "$@" >> "$LOG" 2>&1 || { echo "FAILED: $*" >> "$LOG"; fail=1; }; }

run "$PY" -m collector.run --tags pixel-art,tileset,ui,sfx,music --pages 2
run "$PY" -m reports.weekly
run "$PY" -m reports.html
run "$PY" -m reports.export_json --out "$OUT/asset_market_data.json"

# Game-market stats (itch.io top sellers + Steam) are heavier (~140 requests): Sundays only,
# or whenever FORCE_GAME_STATS=1.
if [ "$(date -u +%u)" = "7" ] || [ "${FORCE_GAME_STATS:-0}" = "1" ]; then
  run "$PY" -m reports.pixel_game_market --out "$OUT/pixel_report_stats.json"
  run "$PY" -m reports.steam_pixel --out "$OUT/pixel_report_stats.json"
fi

# Publish: PUT each fresh dataset to the website API (stored in its database).
publish() {
  [ -f "$OUT/$1.json" ] || return 0
  code=$(curl -sS -o /tmp/market-publish.out -w '%{http_code}' -m 60 --retry 3 -X PUT     -H "Authorization: Bearer $MARKET_DATA_TOKEN" -H "Content-Type: application/json"     --data-binary "@$OUT/$1.json" "$SITE_URL/api/market-data/$1" 2>>"$LOG") || code=000
  echo "publish $1 -> HTTP $code $(cat /tmp/market-publish.out 2>/dev/null)" >> "$LOG"
  [ "$code" = "200" ] || fail=1
}
if [ "$fail" = "0" ]; then
  publish asset_market_data
  # pixel_report_stats only when it was refreshed in this run window (Sundays / forced)
  if [ "$(date -u +%u)" = "7" ] || [ "${FORCE_GAME_STATS:-0}" = "1" ]; then publish pixel_report_stats; fi
fi

if [ "$fail" = "0" ]; then ping_hc ""; else ping_hc /fail; fi
exit "$fail"
