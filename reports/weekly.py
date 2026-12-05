"""Weekly Markdown report: python -m reports.weekly [--end YYYY-MM-DD] [--days 7] [--top 36]

All figures are proxies computed from public listing data, not sales.
"""
import argparse
import sys
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from db.migrate import connect, migrate

ROOT = Path(__file__).resolve().parent.parent
THIN_DAYS = 21
PRICE_BANDS = [("free/unknown", None, 0), ("$0.01-$4.99", 1, 499), ("$5-$9.99", 500, 999),
               ("$10-$19.99", 1000, 1999), ("$20+", 2000, None)]


def band(price_cents):
    if price_cents is None:
        return PRICE_BANDS[0][0]
    for name, lo, hi in PRICE_BANDS[1:]:
        if price_cents >= lo and (hi is None or price_cents <= hi):
            return name
    return PRICE_BANDS[0][0]


def snapshots_for(conn, tag, listing, start, end):
    return conn.execute(
        "SELECT id, run_date FROM snapshots WHERE tag=? AND listing_type=? AND run_date BETWEEN ? AND ? "
        "ORDER BY run_date", (tag, listing, start, end)).fetchall()


def entries(conn, sid, top):
    return conn.execute(
        "SELECT l.rank, a.id, a.title, a.creator, s.price_cents, s.on_sale, s.in_bundle, s.sale_pct, "
        "p.rating_count FROM listing_entries l JOIN assets a ON a.id=l.asset_id "
        "JOIN asset_stats s ON s.asset_id=l.asset_id AND s.snapshot_id=l.snapshot_id "
        "LEFT JOIN asset_page_stats p ON p.asset_id=l.asset_id AND p.snapshot_id=l.snapshot_id "
        "WHERE l.snapshot_id=? AND l.rank<=? ORDER BY l.rank", (sid, top)).fetchall()


def days_between(a: str, b: str) -> int:
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def tag_section(conn, tag, listing, start, end, top):
    snaps = snapshots_for(conn, tag, listing, start, end)
    out = [f"## {tag} ({listing})", ""]
    if not snaps:
        return out + ["_No snapshots in this period._", ""], None
    first, last = snaps[0], snaps[-1]
    cur = entries(conn, last["id"], top)
    span = days_between(first["run_date"], last["run_date"])
    out.append(f"Snapshots: {len(snaps)} ({first['run_date']} to {last['run_date']}), top {len(cur)} analysed.")
    out.append("")

    # Rank velocity
    if len(snaps) < 2:
        out += ["**Rank velocity:** needs at least 2 snapshots (have 1).", ""]
    else:
        prev = {e["id"]: e for e in entries(conn, first["id"], top)}
        now = {e["id"]: e for e in cur}
        entered = [e for i, e in now.items() if i not in prev]
        exited = [e for i, e in prev.items() if i not in now]
        moved = sorted(((prev[i]["rank"] - e["rank"], e) for i, e in now.items() if i in prev),
                       key=lambda x: -abs(x[0]))
        out.append(f"**Rank velocity** ({first['run_date']} -> {last['run_date']}): "
                   f"{len(entered)} entered, {len(exited)} exited the top {top}.")
        for d, e in moved[:5]:
            if d:
                out.append(f"- {e['title']} by {e['creator']}: {'+' if d > 0 else ''}{d} ranks (now #{e['rank']})")
        for e in entered[:5]:
            out.append(f"- NEW: {e['title']} by {e['creator']} (#{e['rank']})")
        out.append("")

    # Rating-count growth per week (main buyer proxy)
    growth = []
    total_growth = None
    if span >= 1:
        prev_r = {r["asset_id"]: r["rating_count"] for r in conn.execute(
            "SELECT asset_id, rating_count FROM asset_page_stats WHERE snapshot_id=?", (first["id"],))}
        for e in cur:
            if e["rating_count"] is not None and e["id"] in prev_r:
                growth.append(((e["rating_count"] - prev_r[e["id"]]) / span * 7, e))
    if growth:
        growth.sort(key=lambda x: -x[0])
        total = total_growth = sum(g for g, _ in growth)
        out.append(f"**Rating-count growth/week** (proxy for buyers; {len(growth)} assets, total {total:.1f}/wk):")
        for g, e in growth[:5]:
            out.append(f"- {e['title']} by {e['creator']}: +{g:.1f}/wk (now {e['rating_count']} ratings)")
    else:
        out.append("**Rating-count growth/week:** not computable yet (needs asset pages on 2+ different days).")
    out.append("")

    # Price bands
    bands = Counter(band(e["price_cents"]) for e in cur)
    out.append("**Price bands** (current listed price, discounts included): " +
               ", ".join(f"{n}: {bands.get(n, 0)}" for n, _, _ in PRICE_BANDS))
    out.append("")

    # Sale / bundle
    on_sale = [e for e in cur if e["on_sale"]]
    bundled = [e for e in cur if e["in_bundle"]]
    out.append(f"**Sales/bundles:** {len(on_sale)}/{len(cur)} on sale, {len(bundled)}/{len(cur)} in a bundle.")
    out.append("")

    # Creator concentration
    by_creator = Counter(e["creator"] for e in cur)
    top3 = by_creator.most_common(3)
    share = sum(c for _, c in top3) / len(cur) * 100
    out.append(f"**Creator concentration:** top 3 creators hold {share:.0f}% of slots (" +
               ", ".join(f"{n} {c}" for n, c in top3) + ").")
    out.append("")
    total_results = conn.execute("SELECT total_results FROM snapshots WHERE id=?", (last["id"],)).fetchone()[0]
    ratings = [e["rating_count"] for e in cur if e["rating_count"] is not None]
    stats = {"tag": tag, "listings": total_results, "growth": total_growth, "growth_n": len(growth),
             "median_ratings": sorted(ratings)[len(ratings) // 2] if ratings else None, "n": len(cur)}
    return out, stats


def heat_section(stats):
    """Demand proxy (rating growth of the top sellers) vs competition (listings in the tag)."""
    out = ["## Niche heat", "",
           "Demand proxy = weekly rating-count growth summed over the tag's top sellers. "
           "Competition = total listings in the tag. Heat = demand per 1,000 listings. "
           "Higher heat suggests more buyer activity per competing listing; it is a rough proxy only.", "",
           "| Tag | Listings | Top-seller median ratings | Rating growth/wk | Heat (growth per 1k listings) |",
           "|---|---:|---:|---:|---:|"]
    def heat(s):
        return s["growth"] / s["listings"] * 1000 if s["growth"] is not None and s["listings"] else None
    for s in sorted(stats, key=lambda s: (heat(s) is None, -(heat(s) or 0), s["tag"])):
        h = heat(s)
        out.append(f"| {s['tag']} | {s['listings']:,} | {s['median_ratings']} | "
                   f"{'n/a' if s['growth'] is None else format(s['growth'], '.1f')} | "
                   f"{'n/a' if h is None else format(h, '.2f')} |"
                   if s["listings"] is not None else
                   f"| {s['tag']} | n/a | {s['median_ratings']} | "
                   f"{'n/a' if s['growth'] is None else format(s['growth'], '.1f')} | n/a |")
    if all(heat(s) is None for s in stats):
        out += ["", "_Heat needs asset pages on 2+ different days and a listing count; not computable yet._"]
    out.append("")
    return out


def build_report(conn, end: str, days: int, top: int, listing="top-sellers") -> str:
    start = (date.fromisoformat(end) - timedelta(days=days - 1)).isoformat()
    tags = [r[0] for r in conn.execute(
        "SELECT DISTINCT tag FROM snapshots WHERE listing_type=? AND run_date BETWEEN ? AND ? ORDER BY tag",
        (listing, start, end))]
    all_days = [r[0] for r in conn.execute("SELECT DISTINCT run_date FROM snapshots ORDER BY run_date")]
    history_days = days_between(all_days[0], all_days[-1]) + 1 if all_days else 0

    lines = [f"# Asset market weekly report: {start} to {end}", "",
             "> All figures are **estimates/proxies** from public itch.io listing and page data "
             "(rank, price, rating counts). They are not sales figures.", ""]
    if history_days < THIN_DAYS:
        lines += [f"> **Thin data:** the database spans {history_days} day(s) of snapshots "
                  f"(< {THIN_DAYS}). Treat trends as anecdotal.", ""]
    if not tags:
        lines += ["_No snapshots in this period._"]
        return "\n".join(lines) + "\n"
    sample = 0
    sections, all_stats = [], []
    for tag in tags:
        sec, st = tag_section(conn, tag, listing, start, end, top)
        sections += sec
        if st:
            all_stats.append(st)
            sample += st["n"]
    lines += [f"Sample: {len(tags)} tags, latest-snapshot entries analysed: {sample}, listing: {listing}.", ""]
    lines += heat_section(all_stats)
    return "\n".join(lines + sections) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--end", default=datetime.now(timezone.utc).date().isoformat(), help="last UTC date (default today)")
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--top", type=int, default=36)
    ap.add_argument("--db", default=str(ROOT / "data" / "market.db"))
    ap.add_argument("--out-dir", default=str(ROOT / "data" / "reports"))
    args = ap.parse_args(argv)
    conn = connect(args.db)
    migrate(conn)
    text = build_report(conn, args.end, args.days, args.top)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"weekly-{args.end}.md"
    path.write_text(text, encoding="utf-8")
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
