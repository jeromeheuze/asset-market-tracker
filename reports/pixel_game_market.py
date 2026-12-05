"""Pixel game market stats from itch.io (for the website's /pixel-report page).

python -m reports.pixel_game_market --out C:/github/10kgamestudio-laravel/public/data/pixel_report_stats.json

Collects result counts for pixel-art tag combinations, then the top-seller listing and the game pages of the
top N sellers (rating, engine, genre). Same politeness rules as the tracker (rate limit, cache, stop on block).
All figures are proxies: itch.io does not expose sales.
"""
import argparse
import json
import statistics
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import httpx

from collector.fetch import Blocked, Fetcher
from collector.parse import ListingEntry, parse_listing, parse_total_results
from collector.parse_game import parse_game_page
from collector.run import user_agent
from reports.weekly import band  # noqa: F401  (price band helper reused for consistency)

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://itch.io/games"

ENGINES = {"godot": "Godot", "unity": "Unity", "gamemaker": "GameMaker", "construct": "Construct",
           "renpy": "Ren'Py", "rpg-maker": "RPG Maker", "defold": "Defold", "pico-8": "PICO-8",
           "love2d": "LÖVE", "unreal-engine": "Unreal Engine", "pygame": "Pygame", "phaser": "Phaser",
           "bitsy": "Bitsy", "twine": "Twine"}
GENRES = {"roguelike": "Roguelike", "platformer": "Platformer", "survival": "Survival", "metroidvania": "Metroidvania",
          "cozy": "Cozy", "management": "Management", "puzzle": "Puzzle", "visual-novel": "Visual Novel",
          "educational": "Educational", "strategy": "Strategy", "city-builder": "City Builder",
          "rpg": "RPG", "horror": "Horror", "adventure": "Adventure", "shooter": "Shooter", "farming": "Farming"}
PRICE_BUCKETS = ["Free / name your price", "$1–3", "$4–7", "$8–12", "$13–20", "$20+"]


def price_bucket(cents):
    if cents is None:
        return "Free / name your price"   # page has no fixed price offer
    p = cents / 100
    return ("Free / name your price" if p == 0 else "$1–3" if p <= 3 else "$4–7" if p <= 7 else
            "$8–12" if p <= 12 else "$13–20" if p <= 20 else "$20+")


def count_for(fetcher, path):
    try:
        return parse_total_results(fetcher.get(f"{BASE}/{path}"))
    except RuntimeError as exc:      # unexpected status (e.g. 404 for an unknown tag slug)
        print(f"  skip {path}: {exc}", flush=True)
        return None


def collect_counts(fetcher):
    out = {"pixel_art_total": count_for(fetcher, "tag-pixel-art"),
           "free": count_for(fetcher, "free/tag-pixel-art"),
           "top_sellers": count_for(fetcher, "top-sellers/tag-pixel-art"),
           "on_sale": count_for(fetcher, "on-sale/tag-pixel-art"), "engines": {}, "genres": {}}
    for group, items in (("engines", ENGINES), ("genres", GENRES)):
        for slug, label in items.items():
            n = count_for(fetcher, f"tag-{slug}/tag-pixel-art")
            print(f"{group} {slug}: {n}", flush=True)
            if n:
                out[group][slug] = {"label": label, "count": n}
    return out


def collect_sellers(fetcher, top_n, pages):
    entries: list[ListingEntry] = []
    seen = set()
    for page in range(1, pages + 1):
        url = f"{BASE}/top-sellers/tag-pixel-art" + ("" if page == 1 else f"?page={page}")
        for e in parse_listing(fetcher.get(url)):
            if e.asset_id not in seen:
                seen.add(e.asset_id)
                entries.append(e)
    entries = entries[:top_n]
    rows = []
    for i, e in enumerate(entries, start=1):
        g = parse_game_page(fetcher.get(e.url), e.asset_id)
        rows.append({"rank": i, "title": e.title, "creator": e.creator, "url": e.url, "price_cents": g.price_cents,
                     "on_sale": e.on_sale, "in_bundle": e.in_bundle, "rating_count": g.rating_count,
                     "rating_avg": g.rating_avg, "genres": list(g.genres), "made_with": list(g.made_with),
                     "platforms": list(g.platforms)})
        if i % 10 == 0:
            print(f"  game pages {i}/{len(entries)}", flush=True)
    return rows


def summarize(rows):
    priced = [r["price_cents"] / 100 for r in rows if r["price_cents"]]
    ratings = [r["rating_count"] for r in rows]
    avg_buckets = Counter()
    for r in rows:
        a = r["rating_avg"]
        avg_buckets["No ratings yet" if a is None else "4.5+" if a >= 4.5 else "4.0–4.49" if a >= 4.0
                    else "3.5–3.99" if a >= 3.5 else "Below 3.5"] += 1
    rated25 = [r for r in rows if r["rating_count"] >= 25 and r["rating_avg"] is not None]
    pick = lambda r: {k: r[k] for k in ("title", "creator", "url", "price_cents", "rating_count", "rating_avg")}
    creators = Counter(r["creator"] for r in rows)
    return {
        "sample_size": len(rows),
        "price_buckets": {b: sum(1 for r in rows if price_bucket(r["price_cents"]) == b) for b in PRICE_BUCKETS},
        "median_price_priced": statistics.median(priced) if priced else None,
        "on_sale_share_pct": round(sum(r["on_sale"] for r in rows) / len(rows) * 100),
        "in_bundle_share_pct": round(sum(r["in_bundle"] for r in rows) / len(rows) * 100),
        "median_rating_count": statistics.median(ratings),
        "rating_avg_buckets": {k: avg_buckets.get(k, 0) for k in ("4.5+", "4.0–4.49", "3.5–3.99", "Below 3.5", "No ratings yet")},
        "top_by_rating_count": [pick(r) for r in sorted(rows, key=lambda r: -r["rating_count"])[:10]],
        "top_by_rating_avg_25plus": [pick(r) for r in sorted(rated25, key=lambda r: (-r["rating_avg"], -r["rating_count"]))[:10]],
        "made_with": dict(Counter(e for r in rows for e in r["made_with"]).most_common(10)),
        "genres": dict(Counter(g for r in rows for g in r["genres"]).most_common(10)),
        "platforms": dict(Counter(p for r in rows for p in r["platforms"]).most_common(6)),
        "top3_creator_share_pct": round(sum(c for _, c in creators.most_common(3)) / len(rows) * 100),
        "top_creators": [{"name": n, "slots": c} for n, c in creators.most_common(3)],
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "data" / "reports" / "pixel_report_stats.json"))
    ap.add_argument("--top", type=int, default=100)
    ap.add_argument("--pages", type=int, default=3)
    args = ap.parse_args(argv)
    today = datetime.now(timezone.utc).date().isoformat()
    with httpx.Client(headers={"User-Agent": user_agent()}, timeout=30, follow_redirects=True) as client:
        fetcher = Fetcher(client, ROOT / "data" / "raw-games", today)
        try:
            counts = collect_counts(fetcher)
            rows = collect_sellers(fetcher, args.top, args.pages)
        except Blocked as exc:
            print(f"BLOCKED: {exc}", file=sys.stderr)
            return 2
    stats = {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "source": "itch.io",
             "counts": counts, "top_sellers": summarize(rows), "requests_made": fetcher.requests_made}
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(stats, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
