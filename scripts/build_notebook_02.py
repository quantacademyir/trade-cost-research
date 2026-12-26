"""Builds notebooks/02-spread-and-slippage.ipynb from the cells below and runs it.

Usage: python3 scripts/build_notebook_02.py     (needs pandas, matplotlib, nbformat, nbconvert, ipykernel)
"""
from pathlib import Path

import nbformat
from nbconvert.preprocessors import ExecutePreprocessor

ROOT = Path(__file__).resolve().parent.parent
md = nbformat.v4.new_markdown_cell
code = nbformat.v4.new_code_cell

cells = [
md("""# اسپرد و هزینه اجرا روی دفتر سفارش واقعی

**آموزشی است و توصیه سرمایه‌گذاری نیست.** این نوت‌بوک هیچ صرافی را توصیه نمی‌کند و قیمت را پیش‌بینی نمی‌کند. فقط اندازه می‌گیرد: اگر همین حالا یک سفارش بازار با ارزش مشخص بدهی، نسبت به قیمت وسط چقدر بیشتر می‌پردازی؟

برای هر snapshot از دفتر سفارش:

- **قیمت وسط (mid):** میانگین بهترین قیمت خرید و فروش.
- **اسپرد:** فاصله بهترین فروش و بهترین خرید، به bps (۱ bps = ۰٫۰۱٪).
- **هزینه اجرا:** میانگین قیمتی که سفارش بازار از دفتر می‌خورد، نسبت به mid. این هم نصف اسپرد را شامل می‌شود هم لغزش (عمق). **کارمزد را شامل نمی‌شود.**

**داده:** خودمان هر ۱۰ دقیقه یک عکس از دفتر سفارش BTC/USDT، ETH/USDT و (در دو صرافی ایرانی) USDT/ریال و USDT/تومان گرفتیم، از یک سرور داخل ایران، از ۱۷ تا ۲۴ نوامبر ۲۰۲۶. داده خام در repo نیست؛ اگر فایلی در `data/orderbooks/` نباشد، نوت‌بوک خودش یک دور می‌گیرد، و برای ضبط طولانی از `scripts/record_orderbooks.py` استفاده کن. خلاصه اعدادی که در پست آمده در `results/` است.

**آنچه محدودیت اندازه‌گیری است:**

- ما فقط **عمق نمایش‌داده‌شده** را می‌بینیم، نه عمق قابل‌اجرا.
- هر API فقط چند سطح اول را می‌دهد (Nobitex ۲۴، Wallex ۵۰، Gate و KuCoin ۱۰۰، LBank ۲۰۰). اگر سفارش از این پنجره بزرگ‌تر باشد، آن snapshot «ناکافی» است، **نه اینکه بازار واقعاً عمق ندارد**.
- Binance، OKX و Kraken از سرور ما بسته بودند و Bybit فقط حدود ۲۸٪ مواقع جواب داد؛ در تحلیل نیستند."""),

code("""import sys, glob, gzip, json, statistics, subprocess
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
if not (ROOT / "scripts" / "analyze_orderbooks.py").exists():
    # Opened on its own (e.g. in Colab): get the helper scripts from GitHub.
    ROOT = Path.cwd() / "trade-cost-research"
    if not ROOT.exists():
        subprocess.run(["git", "clone", "--depth", "1", "https://github.com/quantacademyir/trade-cost-research.git", str(ROOT)], check=True)
sys.path.insert(0, str(ROOT / "scripts"))
import analyze_orderbooks as ob

(ROOT / "images").mkdir(exist_ok=True)
pd.set_option("display.width", 200)
print("repo:", ROOT.name)

# Three colours only (the site palette has three): group = kind of venue; marker = the venue itself.
C = plt.rcParams["axes.prop_cycle"].by_key()["color"]
GROUP = {"gate": 0, "kucoin": 0, "binance": 0, "bybit": 0, "okx": 0, "kraken": 0, "nobitex": 1, "wallex": 1, "lbank": 2}
GROUP_NAME = ["global exchange", "Iranian exchange (Nobitex, Wallex)", "LBank (atypical displayed depth)"]
MARKER = {"gate": "o", "kucoin": "s", "binance": "D", "bybit": "v", "okx": "P", "kraken": "X", "nobitex": "o", "wallex": "s", "lbank": "^"}"""),

md("## ۱. داده"),

code("""files = sorted(glob.glob(str(ROOT / "data" / "orderbooks" / "*.jsonl.gz")))
if not files:
    # No recorded data on disk: take one round now so the notebook still runs.
    import record_orderbooks as rec
    out = ROOT / "data" / "orderbooks"; out.mkdir(parents=True, exist_ok=True)
    print("no data found; recorded one round now (ok, failed):", rec.snapshot_round(out))
    print("NOTE: one snapshot from your network, so the numbers differ from the post (8 days).")
    files = sorted(glob.glob(str(out / "*.jsonl.gz")))
print(len(files), "day file(s):", Path(files[0]).name, "...", Path(files[-1]).name)"""),

code("""rows, cols = ob.summarize(files)
df = pd.DataFrame(rows)
df["coverage_pct"] = (100 * df["ok"] / df["snapshots"]).round(1)
df[["venue", "market", "snapshots", "ok", "coverage_pct"]].to_string(index=False)"""),

md("""## ۲. کدام بازارها قابل‌استفاده‌اند؟

قاعده‌ای که از قبل می‌گذاریم: بازاری که در **کمتر از ۹۰٪** snapshotها جواب داده، در مقایسه نمی‌آید. دلیل: اگر فقط وقتی جواب داده که شرایط خاصی بوده (مثلاً ساعت خاص)، میانه‌اش نمایندهٔ کل نیست."""),

code("""USABLE = df[df["coverage_pct"] >= 90].copy()
dropped = df[df["coverage_pct"] < 90][["venue", "market", "coverage_pct"]]
print("excluded (coverage < 90%):")
print(dropped.to_string(index=False))
print()
print("kept:", sorted(set(USABLE["venue"])))"""),

md("""## ۳. اسپرد

میانهٔ اسپرد به bps. محور افقی لگاریتمی است: اسپرد صرافی‌های بزرگ جهانی ۲ تا ۳ مرتبه کوچک‌تر از صرافی‌های ایرانی است."""),

code("""sp = USABLE.dropna(subset=["spread_bps_median"]).copy()
sp["label"] = sp["venue"] + "  " + sp["market"]
sp = sp.sort_values("spread_bps_median")
# A spread of 0.00 bps (tick-size limited) cannot be drawn on a log axis; floor it at 0.01.
sp["x"] = sp["spread_bps_median"].clip(lower=0.01)

fig, ax = plt.subplots(figsize=(8, 6))
bars = ax.barh(sp["label"], sp["x"], color=[C[GROUP[v]] for v in sp["venue"]])
for bar, v in zip(bars, sp["venue"]):
    if v == "lbank":  # atypical displayed depth (section 5): hatched, not a reference
        bar.set_hatch("//"); bar.set_alpha(0.6)
from matplotlib.patches import Patch
ax.legend(handles=[Patch(color=C[i], label=GROUP_NAME[i]) for i in range(3)], fontsize=8, loc="upper right")
ax.set_xscale("log")
ax.set_xlabel("median bid-ask spread, bps (log scale; floor 0.01)")
ax.set_title("Spread by venue and market")
ax.invert_yaxis()
plt.tight_layout(); plt.savefig(ROOT / "images" / "spread-by-venue.png", dpi=130); plt.show()
sp[["venue", "market", "spread_bps_median", "spread_bps_p90"]].to_string(index=False)"""),

md("""## ۴. هزینه اجرا بر حسب اندازه سفارش

برای هر اندازه، فقط وقتی عدد می‌گذاریم که **حداکثر ۵٪** snapshotها عمق کافی نداشته باشند. میانه فقط روی snapshotهایی است که سفارش پر شده؛ اگر بیشترشان ناکافی باشند، میانه سوگیرانه است (فقط روزهای خوب را می‌بیند) و نباید چاپ شود."""),

code("""SIZES = [1_000, 10_000, 100_000, 1_000_000]
MAX_SHORT = 5.0
pts = []
for _, r in USABLE.iterrows():
    for s in SIZES:
        c, sh = r.get(f"cost_bps_{s}"), r.get(f"insufficient_pct_{s}")
        if pd.notna(c) and c != "" and pd.notna(sh) and sh != "" and float(sh) <= MAX_SHORT:
            pts.append({"venue": r["venue"], "market": r["market"], "size_usd": s, "cost_bps": float(c)})
P = pd.DataFrame(pts)

fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
for ax, mkt in zip(axes, ["BTCUSDT", "ETHUSDT"]):
    for v, g in P[P["market"] == mkt].groupby("venue"):
        g = g.sort_values("size_usd")
        ax.plot(g["size_usd"], g["cost_bps"].clip(lower=0.01), marker=MARKER[v], color=C[GROUP[v]],
                linestyle="--" if v == "lbank" else "-", alpha=0.7 if v == "lbank" else 1, label=v)
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_title(mkt); ax.set_xlabel("order size, USD (log)")
axes[0].set_ylabel("execution cost vs mid, bps (log; floor 0.01)")
fig.suptitle("Market-order cost by size (points shown only if <=5% snapshots lacked depth)")
handles = {}
for ax in axes:
    for h, l in zip(*ax.get_legend_handles_labels()):
        handles.setdefault(l, h)
fig.legend(list(handles.values()), list(handles.keys()), loc="lower center", ncol=len(handles), fontsize=9, frameon=False)
plt.tight_layout(rect=(0, 0.07, 1, 0.95)); plt.savefig(ROOT / "images" / "cost-by-size.png", dpi=130); plt.show()
P.pivot_table(index=["market", "venue"], columns="size_usd", values="cost_bps").round(2)"""),

md("""## ۵. چرا بعضی اندازه‌ها عدد ندارند

سه چیز عمق قابل‌دیدن را محدود می‌کند: تعداد سطح‌هایی که API می‌دهد، حجم سطح اول، و پهنای قیمتی کل دفتر. برای BTC/USDT:"""),

code("""depth = {}
for path in files:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if not r["ok"] or r["symbol"] != "BTCUSDT":
                continue
            a = sorted(r["asks"])
            d = depth.setdefault(r["venue"], {"levels": [], "top_usd": [], "span_bps": [], "for_10k": []})
            spent = 0
            for n, (pr, q) in enumerate(a, 1):  # levels a $10k buy walks through (None if the book is too thin)
                spent += pr * q
                if spent >= 10_000:
                    d["for_10k"].append(n); break
            d["levels"].append(len(a))
            d["top_usd"].append(a[0][0] * a[0][1])
            d["span_bps"].append((a[-1][0] / a[0][0] - 1) * 1e4)
D = pd.DataFrame({
    v: {"levels": int(statistics.median(d["levels"])),
        "top_ask_usd": round(statistics.median(d["top_usd"])),
        "levels_for_10k_buy": statistics.median(d["for_10k"]) if d["for_10k"] else None,
        "book_span_bps": round(statistics.median(d["span_bps"]), 1),
        "snapshots": len(d["levels"])}
    for v, d in depth.items()
}).T
D.sort_values("top_ask_usd")"""),

md("""`top_ask_usd` ارزش دلاری بهترین قیمت فروش است، `levels_for_10k_buy` تعداد سطح‌هایی که یک خرید ۱۰ هزار دلاری (میانه) از آن‌ها می‌گذرد، و `book_span_bps` فاصلهٔ قیمتی بین بهترین و دورترین سطح نمایش‌داده‌شده. هرچه دفتر باریک‌تر و سطح اول کوچک‌تر باشد، سفارش زودتر از پنجره بیرون می‌زند.

دو نکته دربارهٔ خواندن این جدول:

- **LBank** حجم سطح اول و پهنای دفتر غیرمعمول دارد (سطح اول چند برابر صرافی‌های دیگر و ۲۰۰ سطح تا چند ده درصد دورتر). این **عمق نمایش‌داده‌شده** است؛ از این داده نمی‌توانیم بگوییم چقدرش قابل‌اجراست. در نتیجه LBank را مرجع «قیمت جهانی» نمی‌گیریم.
- **Nobitex و Wallex** سطح اول BTC کمتر از ۲۰۰ دلار است؛ برای همین هزینهٔ سفارش ۱۰ هزار دلاری روی آن‌ها از چند ده bps شروع می‌شود."""),

md("""## ۶. مقایسه قیمت‌ها در یک زمان

قیمت mid هر صرافی ایرانی را با میانگین mid دو صرافی جهانی با داده پایدار (Gate و KuCoin) در **همان دقیقه** می‌سنجیم. دو جفت‌ارز USDT/ریال هم با هم مقایسه می‌شوند."""),

code("""mids = {}  # minute -> {(venue, market): mid}
for path in files:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if not r["ok"]:
                continue
            bid = max(x[0] for x in r["bids"]); ask = min(x[0] for x in r["asks"])
            if ask < bid:
                continue
            mids.setdefault(r["ts"][:16], {})[(r["venue"], r["symbol"])] = (bid + ask) / 2

def pct(xs, q): return sorted(xs)[int(q * (len(xs) - 1))]
def summarize_gap(xs):
    if not xs:  # a venue did not answer from this network
        return {"n": 0, "median_bps": None, "p10_bps": None, "p90_bps": None}
    return {"n": len(xs), "median_bps": round(statistics.median(xs), 1),
            "p10_bps": round(pct(xs, .1), 1), "p90_bps": round(pct(xs, .9), 1)}

out = {}
for mkt in ["BTCUSDT", "ETHUSDT"]:
    for v in ["nobitex", "wallex"]:
        xs = []
        for m in mids.values():
            ref = [m[(g, mkt)] for g in ("gate", "kucoin") if (g, mkt) in m]
            if len(ref) == 2 and (v, mkt) in m:
                xs.append((m[(v, mkt)] / (sum(ref) / 2) - 1) * 1e4)
        out[f"{v} {mkt} vs Gate/KuCoin"] = summarize_gap(xs)
xs = [(m[("nobitex", "USDTIRT")] / 10 / m[("wallex", "USDTTMN")] - 1) * 1e4
      for m in mids.values() if ("nobitex", "USDTIRT") in m and ("wallex", "USDTTMN") in m]
out["USDT price: Nobitex IRT/10 vs Wallex TMN"] = summarize_gap(xs)
usdt_tmn = [m[("wallex", "USDTTMN")] for m in mids.values() if ("wallex", "USDTTMN") in m]
if usdt_tmn:
    print("Wallex USDT/TMN: min", round(min(usdt_tmn)), "median", round(statistics.median(usdt_tmn)), "max", round(max(usdt_tmn)))
pd.DataFrame(out).T"""),

md("""## ۷. نتیجه و آنچه نمی‌دانیم

این عددها از ضبط ۸ روزه خودمان است (۱۷ تا ۲۴ نوامبر ۲۰۲۶). اگر نوت‌بوک را بدون آن داده اجرا کرده‌ای، جدول‌های بالا فقط یک لحظه از شبکه خودت را نشان می‌دهند.

آنچه اندازه گرفتیم:

- روی BTC، هزینهٔ سفارش ۱ هزار دلاری در Gate و KuCoin حدود ۰٫۰۱ bps و در Nobitex و Wallex حدود ۹ تا ۱۳ bps است؛ برای ۱۰ هزار دلار، Gate و KuCoin کمتر از ۰٫۴ bps و Nobitex و Wallex حدود ۲۳ تا ۵۳ bps. روی ETH الگو مشابه است. (LBank را به‌خاطر عمق غیرمعمول در این مقایسه حساب نمی‌کنیم.)
- قیمت mid ایرانی‌ها با میانگین دو صرافی جهانی تفاوت **سیستماتیک** ندارد، ولی پراکندگیِ هم‌اندازهٔ اسپرد خودشان دارد.

آنچه نمی‌دانیم:

- سفارش‌های ۱۰۰ هزار دلار و بالاتر روی صرافی‌های ایرانی را نمی‌توانیم اندازه بگیریم، چون API فقط ۲۴ تا ۵۰ سطح می‌دهد. نتیجه نمی‌گیریم که عمق ندارند.
- عمق نمایش‌داده‌شده ≠ عمق قابل‌اجرا؛ هیچ سفارشی را واقعاً نفرستادیم.
- ۸ روز است و فقط از یک سرور و یک شبکه. رفتار در ساعت‌ها و روزهای دیگر ممکن است فرق کند.
- کارمزد در اعداد نیست.
- Binance، OKX و Kraken از این سرور بسته بودند و Bybit فقط حدود ۲۸٪ مواقع جواب داد؛ دربارهٔ آن‌ها چیزی نمی‌گوییم.
- Nobitex USDT/ریال حدود نیمی از مواقع خطای ۴۰۳ (Cloudflare) داد؛ فقط روی حدود ۵۲٪ snapshotها حساب شده."""),
]

nb = nbformat.v4.new_notebook()
nb.cells = cells
nb.metadata = {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}}
ExecutePreprocessor(timeout=600, kernel_name="python3").preprocess(nb, {"metadata": {"path": str(ROOT / "notebooks")}})
out = ROOT / "notebooks" / "02-spread-and-slippage.ipynb"
out.parent.mkdir(exist_ok=True)
nbformat.write(nb, out)
print("wrote", out)
