#!/usr/bin/env python3
"""اندازه‌گیری اسپرد و هزینه اجرا (slippage + اثر بازار) از فایل‌های ضبط‌شده.

استفاده:
  python3 scripts/analyze_orderbooks.py data/orderbooks/*.jsonl.gz
  python3 scripts/analyze_orderbooks.py data/orderbooks/*.jsonl.gz --csv data/analysis/summary.csv

برای هر snapshot موفق:
  - قیمت وسط (mid) = میانگین بهترین خرید و فروش
  - اسپرد = (ask0 - bid0) / mid، به bps
  - هزینه اجرای یک سفارش بازار با ارزش مشخص (دلاری) نسبت به mid، به bps:
      خرید: میانگین قیمت پرشده از asks؛ فروش: از bids.
    این عدد شامل نصف اسپرد و لغزش (عمق) است و **کارمزد را شامل نمی‌شود**.
  - اگر عمق کافی نباشد، آن snapshot برای آن اندازه «ناکافی» حساب می‌شود
    و در میانه هزینه نمی‌آید (درصد ناکافی جدا گزارش می‌شود).

بازارهای USDT/ریال و USDT/تومان: پایه خود USDT است، پس ارزش سفارش = تعداد USDT.
فقط کتابخانه استاندارد.
"""
import argparse, csv, gzip, json, statistics, sys
from collections import defaultdict

SIZES_USD = [1_000, 10_000, 100_000, 1_000_000]


def fill(levels, usd, base_is_usd):
    """میانگین قیمت پر شدن سفارش با ارزش usd؛ None اگر عمق کافی نباشد."""
    if base_is_usd:  # USDT/IRT: حجم برحسب USDT
        need, got, cost = usd, 0.0, 0.0
        for p, q in levels:
            take = min(q, need - got)
            got += take
            cost += take * p
            if got >= need - 1e-9:
                return cost / got
        return None
    spent, qty = 0.0, 0.0  # BTC/USDT: ارزش برحسب quote
    for p, q in levels:
        take = min(p * q, usd - spent)
        spent += take
        qty += take / p
        if spent >= usd - 1e-9:
            return spent / qty
    return None


def analyze(paths):
    spread = defaultdict(list)                       # (venue, market) -> bps
    cost = defaultdict(lambda: defaultdict(list))    # (venue, market, side, size) -> list
    short = defaultdict(int)                         # ... -> count of insufficient depth
    seen = defaultdict(int)                          # (venue, market) -> snapshots ok
    errors = defaultdict(int)
    total = defaultdict(int)
    for path in paths:
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                key = (r["venue"], r["symbol"])
                total[key] += 1
                if not r["ok"]:
                    errors[key] += 1
                    continue
                bids = sorted(r["bids"], key=lambda x: -x[0])
                asks = sorted(r["asks"], key=lambda x: x[0])
                mid = (bids[0][0] + asks[0][0]) / 2
                if asks[0][0] < bids[0][0]:  # دفتر ناسازگار؛ رد می‌کنیم
                    continue
                seen[key] += 1
                spread[key].append((asks[0][0] - bids[0][0]) / mid * 1e4)
                base_is_usd = r["symbol"].startswith("USDT")
                for size in SIZES_USD:
                    for side, book in (("buy", asks), ("sell", bids)):
                        avg = fill(book, size, base_is_usd)
                        k = (r["venue"], r["symbol"], side, size)
                        if avg is None:
                            short[k] += 1
                        else:
                            bps = (avg / mid - 1) * 1e4 if side == "buy" else (1 - avg / mid) * 1e4
                            cost[k]["bps"].append(bps)
    return spread, cost, short, seen, errors, total


def summarize(paths):
    """جدول خلاصه برای هر (صرافی، بازار): فهرست دیکشنری‌ها و ترتیب ستون‌ها."""
    spread, cost, short, seen, errors, total = analyze(paths)
    rows = []
    for (venue, market) in sorted(total):
        n = seen[(venue, market)]
        row = {"venue": venue, "market": market, "snapshots": total[(venue, market)],
               "ok": n, "failed_pct": round(100 * errors[(venue, market)] / total[(venue, market)], 1)}
        if n:
            sp = spread[(venue, market)]
            row["spread_bps_median"] = round(statistics.median(sp), 2)
            row["spread_bps_p90"] = round(sorted(sp)[int(0.9 * (len(sp) - 1))], 2)
            for size in SIZES_USD:
                vals = []
                for side in ("buy", "sell"):
                    vals += cost.get((venue, market, side, size), {}).get("bps", [])
                nshort = short[(venue, market, "buy", size)] + short[(venue, market, "sell", size)]
                tot = len(vals) + nshort
                row[f"cost_bps_{size}"] = round(statistics.median(vals), 2) if vals else ""
                row[f"insufficient_pct_{size}"] = round(100 * nshort / tot, 1) if tot else ""
        rows.append(row)
    cols = ["venue", "market", "snapshots", "ok", "failed_pct", "spread_bps_median", "spread_bps_p90"]
    for size in SIZES_USD:
        cols += [f"cost_bps_{size}", f"insufficient_pct_{size}"]
    return rows, cols


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--csv")
    a = ap.parse_args()
    rows, cols = summarize(a.files)
    print("| " + " | ".join(cols) + " |")
    print("|" + "---|" * len(cols))
    for r in rows:
        print("| " + " | ".join(str(r.get(c, "")) for c in cols) + " |")
    if a.csv:
        import os
        os.makedirs(os.path.dirname(a.csv) or ".", exist_ok=True)
        with open(a.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows(rows)
        print(f"\nCSV: {a.csv}", file=sys.stderr)


if __name__ == "__main__":
    main()
