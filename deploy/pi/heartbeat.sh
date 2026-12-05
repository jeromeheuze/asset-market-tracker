#!/usr/bin/env bash
# Tells the website "this Pi is online". Run every 5 minutes by asset-market-heartbeat.timer.
set -uo pipefail
# shellcheck disable=SC1090
[ -f "$HOME/.config/asset-market.env" ] && . "$HOME/.config/asset-market.env"
: "${SITE_URL:?}"; : "${MARKET_DATA_TOKEN:?}"
up=$(cut -d. -f1 /proc/uptime 2>/dev/null || echo 0)
t=$(cat /sys/class/thermal/thermal_zone0/temp 2>/dev/null || echo 0)
body=$(printf '{"host":"%s","uptime_s":%s,"temp_c":%s}' "$(hostname)" "$up" "$((t / 1000))")
curl -fsS -m 15 -X POST -H "Authorization: Bearer $MARKET_DATA_TOKEN" -H "Content-Type: application/json" \
  -d "$body" "$SITE_URL/api/tracker/heartbeat" >/dev/null
