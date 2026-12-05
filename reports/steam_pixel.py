"""Steam "Pixel Graphics" (tag 3964) market snapshot via Steam's public store search.

Merges a `steam` block into the stats JSON written by reports.pixel_game_market.
Usage: python -m reports.steam_pixel --out path/to/pixel_report_stats.json [--pages 5]
Polite: 1 request / 2s, identified User-Agent. Metrics only; no sales data exists.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import statistics
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import httpx

URL = "https://store.steampowered.com/search/results/"
UA = "10kgame-market-research/1.0 (+https://10kgame.studio/pixel-report)"
TAG = 3964

ROW = re.compile(r'<a href="https://store\.steampowered\.com/app/(\d+)/.*?</a>', re.S)
TITLE = re.compile(r'class="title">(.*?)</span>', re.S)
REVIEW = re.compile(r'data-tooltip-html="([^"]*?)(?:&lt;br&gt;)(\d+)% of the ([\d,]+) user reviews')
PRICE = re.compile(r'data-price-final="(\d+)"')
DISC = re.compile(r'data-discount="(\d+)"')
RELEASED = re.compile(r'search_released[^>]*>\s*([^<]*?)\s*<', re.S)


def parse_rows(page_html: str) -> list[dict]:
    out = []
    for m in ROW.finditer(page_html):
        row = m.group(0)
        t = TITLE.search(row)
        rv = REVIEW.search(row)
        pr = PRICE.search(row)
        di = DISC.search(row)
        rel = RELEASED.search(row)
        year = None
        if rel:
            y = re.search(r"(20\d\d|19\d\d)", rel.group(1))
            year = int(y.group(1)) if y else None
        out.append({
            "appid": int(m.group(1)),
            "title": html.unescape(t.group(1).strip()) if t else "",
            "price_cents": int(pr.group(1)) if pr else None,
            "discount_pct": int(di.group(1)) if di else 0,
            "review_pct": int(rv.group(2)) if rv else None,
            "review_count": int(rv.group(3).replace(",", "")) if rv else 0,
            "review_label": html.unescape(rv.group(1)).strip() if rv else None,
            "year": year,
        })
    return out


def fetch(client: httpx.Client, **params) -> dict:
    base = {"query": "", "tags": TAG, "infinite": 1, "cc": "us", "l": "english"}
    r = client.get(URL, params={**base, **params})
    r.raise_for_status()
    time.sleep(2.0)
    return r.json()


def bucket_price(cents):
    if cents is None or cents == 0:
        return "Free"
    d = cents / 100
    for hi, name in [(5, "Under $5"), (10, "$5–9.99"), (15, "$10–14.99"), (20, "$15–19.99")]:
        if d < hi:
            return name
    return "$20+"


def bucket_review(pct, count):
    if pct is None or count < 10:
        return "Too few reviews"
    if pct >= 90:
        return "90%+"
    if pct >= 80:
        return "80–89%"
    if pct >= 70:
        return "70–79%"
    return "Under 70%"


def summarize(rows: list[dict], totals: dict) -> dict:
    n = len(rows)
    priced = [r["price_cents"] for r in rows if r["price_cents"]]
    pb = Counter(bucket_price(r["price_cents"]) for r in rows)
    order = ["Free", "Under $5", "$5–9.99", "$10–14.99", "$15–19.99", "$20+"]
    rb = Counter(bucket_review(r["review_pct"], r["review_count"]) for r in rows)
    rorder = ["90%+", "80–89%", "70–79%", "Under 70%", "Too few reviews"]
    counts = [r["review_count"] for r in rows]
    years = Counter(r["year"] for r in rows if r["year"])
    top = sorted(rows, key=lambda r: -r["review_count"])[:10]
    best = sorted([r for r in rows if r["review_count"] >= 500 and r["review_pct"]],
                  key=lambda r: (-r["review_pct"], -r["review_count"]))[:10]
    fmt = lambda r: {**r, "url": f"https://store.steampowered.com/app/{r['appid']}/"}
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "totals": totals,
        "sample_size": n,
        "median_price_priced": round(statistics.median(priced) / 100, 2) if priced else None,
        "free_share_pct": round(100 * (n - len(priced)) / n) if n else 0,
        "on_sale_share_pct": round(100 * sum(1 for r in rows if r["discount_pct"]) / n) if n else 0,
        "price_buckets": {k: pb.get(k, 0) for k in order},
        "review_buckets": {k: rb.get(k, 0) for k in rorder},
        "median_review_count": statistics.median(counts) if counts else 0,
        "release_years": {str(y): c for y, c in sorted(years.items(), reverse=True)[:8]},
        "top_by_review_count": [fmt(r) for r in top],
        "top_by_review_pct_500plus": [fmt(r) for r in best],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--pages", type=int, default=5)
    a = ap.parse_args()
    rows: list[dict] = []
    top_total = 0
    with httpx.Client(headers={"User-Agent": UA}, timeout=30) as c:
        req = 0
        for p in range(a.pages):
            d = fetch(c, filter="topsellers", start=p * 100, count=100)
            req += 1
            got = parse_rows(d["results_html"])
            if p == 0:
                top_total = d["total_count"]
            rows += got
            if len(got) < 100:
                break
        all_total = fetch(c, start=0, count=1)["total_count"]
        free_total = fetch(c, start=0, count=1, maxprice="free")["total_count"]
        req += 2
    seen, uniq = set(), []
    for r in rows:
        if r["appid"] not in seen:
            seen.add(r["appid"])
            uniq.append(r)
    s = summarize(uniq, {"pixel_graphics_total": all_total, "free": free_total,
                         "topsellers_list": top_total})
    s["requests_made"] = req
    path = Path(a.out)
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    data["steam"] = s
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"steam: {len(uniq)} games, totals={s['totals']}, median ${s['median_price_priced']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
