"""Export latest snapshot metrics as JSON for the website: python -m reports.export_json [--out PATH]

Only metrics, titles, creator names and itch.io links. All figures are proxies, not sales.
"""
import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

from db.migrate import connect, migrate
from reports.weekly import PRICE_BANDS, THIN_DAYS, band, days_between, entries

ROOT = Path(__file__).resolve().parent.parent


def export(conn, listing="top-sellers", top=36, show=15) -> dict:
    days = [r[0] for r in conn.execute("SELECT DISTINCT run_date FROM snapshots ORDER BY run_date")]
    history = days_between(days[0], days[-1]) + 1 if days else 0
    tags = []
    for s in conn.execute(
            "SELECT s.* FROM snapshots s JOIN (SELECT tag, MAX(run_date) d FROM snapshots WHERE listing_type=? "
            "GROUP BY tag) m ON m.tag=s.tag AND m.d=s.run_date WHERE s.listing_type=? ORDER BY s.tag",
            (listing, listing)).fetchall():
        rows = entries(conn, s["id"], top)
        # growth vs the earliest snapshot within the previous 7 days (inclusive)
        start = (datetime.fromisoformat(s["run_date"]) - timedelta(days=7)).date().isoformat()
        first = conn.execute(
            "SELECT id, run_date FROM snapshots WHERE tag=? AND listing_type=? AND run_date BETWEEN ? AND ? "
            "ORDER BY run_date LIMIT 1", (s["tag"], listing, start, s["run_date"])).fetchone()
        span = days_between(first["run_date"], s["run_date"]) if first else 0
        prev = {}
        if span >= 1:
            prev = {r[0]: r[1] for r in conn.execute(
                "SELECT asset_id, rating_count FROM asset_page_stats WHERE snapshot_id=?", (first["id"],))}
        items, growth_total, growth_n = [], 0.0, 0
        for r in rows:
            g = None
            if r["rating_count"] is not None and r["id"] in prev:
                g = round((r["rating_count"] - prev[r["id"]]) / span * 7, 1)
                growth_total += g
                growth_n += 1
            avg = conn.execute("SELECT rating_avg FROM asset_page_stats WHERE asset_id=? AND snapshot_id=?",
                               (r["id"], s["id"])).fetchone()
            items.append({"rank": r["rank"], "title": r["title"], "url": conn.execute(
                "SELECT url FROM assets WHERE id=?", (r["id"],)).fetchone()[0], "creator": r["creator"],
                "price_cents": r["price_cents"], "on_sale": bool(r["on_sale"]), "sale_pct": r["sale_pct"],
                "in_bundle": bool(r["in_bundle"]), "rating_count": r["rating_count"],
                "rating_avg": avg[0] if avg else None, "growth_per_week": g})
        ratings = sorted(r["rating_count"] for r in rows if r["rating_count"] is not None)
        creators = Counter(r["creator"] for r in rows)
        bands = Counter(band(r["price_cents"]) for r in rows)
        listings = s["total_results"]
        tags.append({
            "tag": s["tag"], "snapshot_date": s["run_date"], "listings": listings, "analysed": len(rows),
            "median_ratings": ratings[len(ratings) // 2] if ratings else None,
            "price_bands": {n: bands.get(n, 0) for n, _, _ in PRICE_BANDS},
            "on_sale": sum(1 for r in rows if r["on_sale"]), "in_bundle": sum(1 for r in rows if r["in_bundle"]),
            "top3_creator_share": round(sum(c for _, c in creators.most_common(3)) / max(len(rows), 1) * 100),
            "top_creators": [{"name": n, "slots": c} for n, c in creators.most_common(3)],
            "growth_per_week": round(growth_total, 1) if growth_n else None, "growth_assets": growth_n,
            "heat_per_1k_listings": round(growth_total / listings * 1000, 2) if growth_n and listings else None,
            "top": items[:show]})
    return {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "listing": listing, "history_days": history, "thin_data": history < THIN_DAYS,
            "first_snapshot": days[0] if days else None, "last_snapshot": days[-1] if days else None,
            "tags": tags}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "market.db"))
    ap.add_argument("--out", default=str(ROOT / "data" / "reports" / "asset_market_data.json"))
    args = ap.parse_args(argv)
    conn = connect(args.db)
    migrate(conn)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(export(conn), indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
