"""Static HTML dashboard of the latest snapshots: python -m reports.html

Shows only metrics, titles, creator names and links back to itch.io (no images or descriptions).
All figures are proxies, not sales.
"""
import argparse
import sys
from html import escape
from pathlib import Path

from db.migrate import connect, migrate
from reports.weekly import THIN_DAYS, band, days_between

ROOT = Path(__file__).resolve().parent.parent

CSS = """
body{font:15px/1.5 system-ui,sans-serif;background:#14141c;color:#e8e8f0;margin:0;padding:24px;max-width:1100px;margin:auto}
h1{margin:0 0 4px}h2{margin-top:40px;border-bottom:1px solid #333;padding-bottom:4px}
.note{background:#2a2433;border-left:4px solid #e0a030;padding:10px 14px;margin:14px 0;border-radius:4px}
table{border-collapse:collapse;width:100%;margin:10px 0}th,td{padding:5px 10px;text-align:left;border-bottom:1px solid #2a2a38}
th{color:#9aa;font-weight:600}td.n,th.n{text-align:right;font-variant-numeric:tabular-nums}
a{color:#7fb6ff;text-decoration:none}a:hover{text-decoration:underline}
.tag{display:inline-block;padding:1px 7px;border-radius:9px;font-size:12px;background:#35405a;margin-left:4px}
.sale{background:#5a3a20}.bundle{background:#3a5a3a}.muted{color:#889}
nav a{margin-right:14px}
"""


def money(cents):
    return "n/a" if cents is None else ("$0" if cents == 0 else f"${cents / 100:,.2f}".replace(".00", ""))


def render(conn, listing="top-sellers", top=36) -> str:
    snaps = conn.execute(
        "SELECT s.* FROM snapshots s JOIN (SELECT tag, MAX(run_date) d FROM snapshots WHERE listing_type=? GROUP BY tag) m "
        "ON m.tag=s.tag AND m.d=s.run_date WHERE s.listing_type=? ORDER BY s.tag", (listing, listing)).fetchall()
    days = [r[0] for r in conn.execute("SELECT DISTINCT run_date FROM snapshots ORDER BY run_date")]
    span = days_between(days[0], days[-1]) + 1 if days else 0
    h = [f"<!doctype html><meta charset=utf-8><title>Asset Market Tracker</title><style>{CSS}</style>",
         "<h1>Pixel Asset Market</h1>",
         f"<div class=muted>itch.io {escape(listing)} snapshots, latest {days[-1] if days else 'n/a'}; "
         f"{len(snaps)} tags, top {top} each</div>",
         "<div class=note><b>Estimates only.</b> Rank, price and rating counts are public proxy signals, "
         "not sales figures. "
         + (f"<b>Thin data:</b> {span} day(s) of history (&lt; {THIN_DAYS}); treat trends as anecdotal." if span < THIN_DAYS else "")
         + "</div>"]
    if not snaps:
        return "".join(h) + "<p>No snapshots yet.</p>"
    h.append("<nav>" + "".join(f"<a href='#{escape(s['tag'])}'>{escape(s['tag'])}</a>" for s in snaps) + "</nav>")

    h.append("<h2>Niche overview</h2><table><tr><th>Tag<th class=n>Listings<th class=n>Median ratings (top)"
             "<th class=n>On sale<th class=n>Top-3 creator share</tr>")
    bodies = []
    for s in snaps:
        rows = conn.execute(
            "SELECT l.rank, a.title, a.url, a.creator, st.price_cents, st.on_sale, st.sale_pct, st.in_bundle, "
            "p.rating_count, p.rating_avg FROM listing_entries l JOIN assets a ON a.id=l.asset_id "
            "JOIN asset_stats st ON st.asset_id=l.asset_id AND st.snapshot_id=l.snapshot_id "
            "LEFT JOIN asset_page_stats p ON p.asset_id=l.asset_id AND p.snapshot_id=l.snapshot_id "
            "WHERE l.snapshot_id=? AND l.rank<=? ORDER BY l.rank", (s["id"], top)).fetchall()
        rc = sorted(r["rating_count"] for r in rows if r["rating_count"] is not None)
        creators = {}
        for r in rows:
            creators[r["creator"]] = creators.get(r["creator"], 0) + 1
        share = sum(sorted(creators.values(), reverse=True)[:3]) / max(len(rows), 1) * 100
        h.append(f"<tr><td><a href='#{escape(s['tag'])}'>{escape(s['tag'])}</a>"
                 f"<td class=n>{(s['total_results'] or 0):,}<td class=n>{rc[len(rc)//2] if rc else 'n/a'}"
                 f"<td class=n>{sum(1 for r in rows if r['on_sale'])}/{len(rows)}<td class=n>{share:.0f}%</tr>")
        t = [f"<h2 id='{escape(s['tag'])}'>{escape(s['tag'])}</h2>",
             f"<div class=muted>snapshot {s['run_date']}</div><table><tr><th class=n>#<th>Asset<th>Creator"
             "<th class=n>Price<th>Band<th class=n>Ratings<th class=n>Avg</tr>"]
        for r in rows:
            badges = (f"<span class='tag sale'>-{r['sale_pct']}%</span>" if r["on_sale"] and r["sale_pct"] else
                      "<span class='tag sale'>sale</span>" if r["on_sale"] else "") + \
                     ("<span class='tag bundle'>bundle</span>" if r["in_bundle"] else "")
            t.append(f"<tr><td class=n>{r['rank']}<td><a href='{escape(r['url'])}' rel='noopener'>{escape(r['title'])}</a>{badges}"
                     f"<td>{escape(r['creator'])}<td class=n>{money(r['price_cents'])}<td class=muted>{band(r['price_cents'])}"
                     f"<td class=n>{'n/a' if r['rating_count'] is None else r['rating_count']}"
                     f"<td class=n>{'-' if r['rating_avg'] is None else format(r['rating_avg'], '.2f')}</tr>")
        t.append("</table>")
        bodies.append("".join(t))
    h.append("</table>")
    return "".join(h + bodies)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(ROOT / "data" / "market.db"))
    ap.add_argument("--out", default=str(ROOT / "data" / "reports" / "index.html"))
    args = ap.parse_args(argv)
    conn = connect(args.db)
    migrate(conn)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(conn), encoding="utf-8")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
