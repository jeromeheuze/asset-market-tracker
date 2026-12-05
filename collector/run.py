"""Take listing snapshots: python -m collector.run --tags pixel-art,tileset"""
import argparse
import os
import sys
from pathlib import Path

import httpx

from collector.fetch import Blocked, Fetcher
from collector.parse import ParseError, parse_listing, parse_total_results
from collector.parse_asset import parse_asset_page
from db.migrate import connect, migrate
from db.store import (assets_missing_page_stats, save_asset_page, save_snapshot, utcnow)

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://itch.io/game-assets"
LISTING_TYPES = ("top-sellers", "newest", "top-rated")


def listing_url(listing_type: str, tag: str, page: int) -> str:
    url = f"{BASE}/{listing_type}/tag-{tag}"
    return url if page == 1 else f"{url}?page={page}"


def user_agent() -> str:
    contact = os.environ.get("TRACKER_CONTACT_URL", "https://10kgamestudio.com")
    return f"AssetMarketTracker/0.1 (+{contact}; research bot, respects robots.txt)"


def snapshot_tag(conn, fetcher, tag, listing_type, pages, now) -> int | None:
    run_date = now.date().isoformat()
    row = conn.execute("SELECT id FROM snapshots WHERE run_date=? AND tag=? AND listing_type=?",
                       (run_date, tag, listing_type)).fetchone()
    if row:
        print(f"skip listing {tag}/{listing_type}: already snapshotted {run_date}")
        return row[0]
    entries, seen, total = [], set(), None
    for page in range(1, pages + 1):
        html = fetcher.get(listing_url(listing_type, tag, page))
        if page == 1:
            total = parse_total_results(html)
        for e in parse_listing(html):
            if e.asset_id not in seen:   # pages can overlap if the list shifts mid-run
                seen.add(e.asset_id)
                entries.append(e)
    sid = save_snapshot(conn, tag, listing_type, entries, now, total)
    print(f"saved {tag}/{listing_type}: {len(entries)} entries of {total} total (snapshot {sid})")
    return sid


def collect_asset_pages(conn, fetcher, snapshot_id, top_n, now) -> int:
    """Fetch asset pages for the snapshot's top-N; resumable, skips already collected."""
    todo = assets_missing_page_stats(conn, snapshot_id, top_n)
    for asset_id, url in todo:
        save_asset_page(conn, snapshot_id, parse_asset_page(fetcher.get(url), asset_id), now)
    if todo:
        print(f"  collected {len(todo)} asset pages for snapshot {snapshot_id}")
    return len(todo)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tags", required=True, help="comma-separated, e.g. pixel-art,tileset")
    ap.add_argument("--listing", default="top-sellers", choices=LISTING_TYPES)
    ap.add_argument("--pages", type=int, default=2, help="36 entries per page")
    ap.add_argument("--page-top", type=int, default=36,
                    help="fetch asset pages for the top N per tag (0 disables)")
    ap.add_argument("--db", default=str(ROOT / "data" / "market.db"))
    args = ap.parse_args(argv)

    Path(args.db).parent.mkdir(parents=True, exist_ok=True)
    conn = connect(args.db)
    migrate(conn)
    now = utcnow()
    failed = False
    with httpx.Client(headers={"User-Agent": user_agent()}, timeout=30, follow_redirects=True) as client:
        fetcher = Fetcher(client, ROOT / "data" / "raw", now.date().isoformat())
        for tag in [t.strip() for t in args.tags.split(",") if t.strip()]:
            try:
                sid = snapshot_tag(conn, fetcher, tag, args.listing, args.pages, now)
                if args.page_top > 0 and sid is not None:
                    collect_asset_pages(conn, fetcher, sid, args.page_top, now)
            except Blocked as exc:
                print(f"BLOCKED: {exc}", file=sys.stderr)
                return 2
            except ParseError as exc:
                print(f"PARSE ERROR on {tag}: {exc}", file=sys.stderr)
                failed = True   # keep going: one empty/odd tag must not block the others
    return 3 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
