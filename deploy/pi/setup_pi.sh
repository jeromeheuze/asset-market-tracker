#!/usr/bin/env bash
# One-time setup on the Raspberry Pi (Raspberry Pi OS Bookworm, Python 3.11+).
# Run from the tracker checkout:  bash deploy/pi/setup_pi.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
ROOT="$(pwd)"

sudo apt-get update -qq
sudo apt-get install -y python3-venv git curl

python3 -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt
.venv/bin/python -m pytest -q

mkdir -p data "$HOME/.config"
if [ ! -f "$HOME/.config/asset-market.env" ]; then
  cat > "$HOME/.config/asset-market.env" <<ENV
# Path to a clone of the website repo (needs push access, see README.md)
LARAVEL_REPO=$HOME/10kgamestudio-laravel
# Optional healthchecks.io / ntfy-style ping URL (no trailing slash)
HC_URL=
ENV
  echo "Created ~/.config/asset-market.env - edit it."
fi

chmod +x deploy/pi/daily.sh
sed "s#/home/pi/asset-market-tracker#$ROOT#g; s#^User=.*#User=$USER#" deploy/pi/asset-market.service | sudo tee /etc/systemd/system/asset-market.service >/dev/null
sudo cp deploy/pi/asset-market.timer /etc/systemd/system/asset-market.timer
sudo systemctl daemon-reload
sudo systemctl enable --now asset-market.timer
systemctl list-timers asset-market.timer --no-pager
echo "Done. Test now with: sudo systemctl start asset-market.service && tail -f data/daily.log"
