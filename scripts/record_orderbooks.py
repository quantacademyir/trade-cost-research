#!/usr/bin/env python3
"""ضبط snapshot دفتر سفارش از چند صرافی (فقط کتابخانه استاندارد، بدون کلید API).

استفاده:
  python3 scripts/record_orderbooks.py --once                 # یک دور، برای تست
  python3 scripts/record_orderbooks.py --interval 600 --hours 72

خروجی: data/orderbooks/YYYY-MM-DD.jsonl.gz  (هر خط یک snapshot)
هر خط: {"ts": ISO-UTC, "venue", "symbol", "bids": [[p,q],...], "asks": [[p,q],...], "ok": true}
خطاها هم با "ok": false ثبت می‌شوند تا پایداری API قابل‌اندازه‌گیری باشد.
"""
import argparse, gzip, json, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path

MARKETS = ["BTCUSDT", "ETHUSDT"]

def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "quant-academy-research"})
    return json.load(urllib.request.urlopen(req, timeout=20))

def _pairs(rows):
    return [[float(r[0]), float(r[1])] for r in rows]

# Each venue function gets the market name (e.g. "BTCUSDT") and returns (bids, asks).

def bybit(m):
    d = _get(f"https://api.bybit.com/v5/market/orderbook?category=spot&symbol={m}&limit=200")["result"]
    return _pairs(d["b"]), _pairs(d["a"])

def okx(m):
    d = _get(f"https://www.okx.com/api/v5/market/books?instId={m[:3]}-USDT&sz=400")["data"][0]
    return _pairs(d["bids"]), _pairs(d["asks"])

def binance(m):
    d = _get(f"https://api.binance.com/api/v3/depth?symbol={m}&limit=5000")
    return _pairs(d["bids"]), _pairs(d["asks"])

def kraken(m):
    pair = {"BTCUSDT": "XBTUSDT", "ETHUSDT": "ETHUSDT"}[m]
    d = _get(f"https://api.kraken.com/0/public/Depth?pair={pair}&count=500")
    if d.get("error"):
        raise RuntimeError(d["error"])
    book = next(iter(d["result"].values()))
    return _pairs(book["bids"]), _pairs(book["asks"])

def kucoin(m):
    d = _get(f"https://api.kucoin.com/api/v1/market/orderbook/level2_100?symbol={m[:3]}-USDT")["data"]
    return _pairs(d["bids"]), _pairs(d["asks"])

def gate(m):
    d = _get(f"https://api.gateio.ws/api/v4/spot/order_book?currency_pair={m[:3]}_USDT&limit=100")
    return _pairs(d["bids"]), _pairs(d["asks"])

def lbank(m):
    d = _get(f"https://api.lbkex.com/v2/depth.do?symbol={m[:3].lower()}_usdt&size=200")
    if str(d.get("result")).lower() != "true":
        raise RuntimeError(f"lbank result {d.get('result')}")
    return _pairs(d["data"]["bids"]), _pairs(d["data"]["asks"])

def nobitex(m):  # USDTIRT is quoted in rial
    d = _get(f"https://apiv2.nobitex.ir/v3/orderbook/{m}")
    if d.get("status") != "ok":
        raise RuntimeError(f"nobitex status {d.get('status')}")
    return _pairs(d["bids"]), _pairs(d["asks"])

def wallex(m):  # USDTTMN is quoted in toman
    d = _get(f"https://api.wallex.ir/v1/depth?symbol={m}")
    if not d.get("success"):
        raise RuntimeError("wallex: unsuccessful reply")
    side = lambda rows: [[float(r["price"]), float(r["quantity"])] for r in rows]
    return side(d["result"]["bid"]), side(d["result"]["ask"])

# venue -> (function, markets). Same list as the server recording used in the post.
VENUES = {
    "bybit": (bybit, MARKETS), "okx": (okx, MARKETS), "binance": (binance, MARKETS),
    "kraken": (kraken, MARKETS), "kucoin": (kucoin, MARKETS), "gate": (gate, MARKETS),
    "lbank": (lbank, MARKETS),
    "nobitex": (nobitex, MARKETS + ["USDTIRT"]), "wallex": (wallex, MARKETS + ["USDTTMN"]),
}

def snapshot_round(outdir: Path):
    now = datetime.now(timezone.utc)
    path = outdir / f"{now:%Y-%m-%d}.jsonl.gz"
    n_ok = n_fail = 0
    with gzip.open(path, "at", encoding="utf-8") as f:
        for venue, (fn, markets) in VENUES.items():
            for market in markets:
                ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
                rec = {"ts": ts, "venue": venue, "symbol": market}
                try:
                    bids, asks = fn(market)
                    if not bids or not asks:
                        raise RuntimeError("empty book")
                    rec.update(ok=True, bids=bids, asks=asks)
                    n_ok += 1
                except Exception as e:
                    rec.update(ok=False, error=f"{type(e).__name__}: {e}"[:200])
                    n_fail += 1
                f.write(json.dumps(rec, separators=(",", ":")) + "\n")
    return n_ok, n_fail

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--interval", type=int, default=600, help="ثانیه بین دورها")
    ap.add_argument("--hours", type=float, default=72)
    ap.add_argument("--out", default="data/orderbooks")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    end = time.time() + a.hours * 3600
    while True:
        t0 = time.time()
        ok, fail = snapshot_round(out)
        print(f"{datetime.now(timezone.utc):%F %T}Z ok={ok} fail={fail}", flush=True)
        if a.once or time.time() + a.interval > end:
            break
        time.sleep(max(1, a.interval - (time.time() - t0)))

if __name__ == "__main__":
    main()
