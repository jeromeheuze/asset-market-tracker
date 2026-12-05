@echo off
cd /d "%~dp0"
python -m collector.run --tags pixel-art,tileset,ui,sfx,music --pages 2 >> data\daily.log 2>&1
python -m reports.weekly >> data\daily.log 2>&1
python -m reports.html
