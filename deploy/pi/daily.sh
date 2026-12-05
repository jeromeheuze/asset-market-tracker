#!/usr/bin/env bash
# Daily job on the Raspberry Pi: collect -> reports -> publish JSON to the website repo.
# Config comes from ~/.config/asset-market.env (see README.md).
set -uo pipefail
cd "$(dirname "$0")/../.."
ROOT="$(pwd)"
# shellcheck disable=SC1090
[ -f "$HOME/.config/asset-market.env" ] && . "$HOME/.config/asset-market.env"
: "${LARAVEL_REPO:?set LARAVEL_REPO in ~/.config/asset-market.env}"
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
run "$PY" -m reports.export_json --out "$LARAVEL_REPO/public/data/asset_market_data.json"

# Game-market stats (itch.io top sellers + Steam) are heavier (~140 requests): Sundays only,
# or whenever FORCE_GAME_STATS=1.
if [ "$(date -u +%u)" = "7" ] || [ "${FORCE_GAME_STATS:-0}" = "1" ]; then
  run "$PY" -m reports.pixel_game_market --out "$LARAVEL_REPO/public/data/pixel_report_stats.json"
  run "$PY" -m reports.steam_pixel --out "$LARAVEL_REPO/public/data/pixel_report_stats.json"
fi

# Publish: commit changed data files and push (the push triggers the site deploy).
if [ "$fail" = "0" ]; then
  cd "$LARAVEL_REPO"
  git add public/data/asset_market_data.json public/data/pixel_report_stats.json 2>>"$LOG"
  if ! git diff --cached --quiet; then
    git commit -q -m "Data: daily market update $(date -u +%F)" >> "$LOG" 2>&1 \
      && git pull -q --rebase >> "$LOG" 2>&1 \
      && git push -q >> "$LOG" 2>&1 || { echo "FAILED: publish" >> "$LOG"; fail=1; }
  fi
fi

if [ "$fail" = "0" ]; then ping_hc ""; else ping_hc /fail; fi
exit "$fail"
