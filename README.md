# trade-cost-research

پژوهش کمی روی هزینه معامله، از [Quant Academy](https://quantacademy.ir). **آموزشی است و توصیه سرمایه‌گذاری نیست.**

| نوت‌بوک | موضوع |
|---|---|
| [notebooks/02-spread-and-slippage.ipynb](notebooks/02-spread-and-slippage.ipynb) | اسپرد و هزینه اجرای سفارش بازار روی دفتر سفارش واقعی (Nobitex، Wallex، Gate، KuCoin، LBank) |

پست ۱ (نقشه انواع معامله) نوت‌بوک ندارد. پست ۳ (مقایسه با قیمت‌های OTC و P2P) بعداً اضافه می‌شود.

## اجرا

[اجرا در Colab](https://colab.research.google.com/github/quantacademyir/trade-cost-research/blob/main/notebooks/02-spread-and-slippage.ipynb)، یا روی کامپیوتر خودت:

```
pip install -r requirements.txt
python3 scripts/record_orderbooks.py --interval 600 --hours 72   # ضبط دفتر سفارش (بدون کلید API)
python3 scripts/analyze_orderbooks.py data/orderbooks/*.jsonl.gz # جدول خلاصه
python3 scripts/build_notebook_02.py                              # نوت‌بوک را می‌سازد و اجرا می‌کند
```

- **داده خام در repo نیست** (شرایط بازنشر دفتر سفارش صرافی‌ها نامشخص است). اگر `data/orderbooks/` خالی باشد، نوت‌بوک خودش یک دور می‌گیرد؛ عددهایش با پست فرق دارد، و صرافی‌هایی که از شبکه‌ات جواب ندهند در نتیجه نمی‌آیند.
- جدول خلاصه اعداد پست در `results/` است: `summary-2026-11-17_to_24.csv` (۸ روز، هر ۱۰ دقیقه، از یک سرور داخل ایران).
- هر خط فایل ضبط‌شده یک snapshot است: `{"ts", "venue", "symbol", "ok", "bids", "asks"}`؛ درخواست‌های ناموفق با `"ok": false` و متن خطا ثبت می‌شوند.

## محدودیت‌ها

- **عمق نمایش‌داده‌شده**، نه قابل‌اجرا؛ هیچ سفارشی نفرستاده‌ایم.
- هر API فقط چند سطح اول را می‌دهد (Nobitex ۲۴، Wallex ۵۰، Gate و KuCoin ۱۰۰، LBank ۲۰۰)، پس سفارش‌های بزرگ‌تر از آن پنجره اندازه‌گیری نمی‌شوند.
- Binance، OKX و Kraken از سرور ضبط بسته بودند، Bybit فقط حدود ۲۸٪ مواقع جواب داد و Nobitex USDT/ریال حدود ۴۸٪ مواقع خطای ۴۰۳ داد؛ این‌ها در مقایسه نیستند.
- کارمزد در هیچ عددی نیست.

## مجوز

کد با مجوز MIT منتشر شده است ([LICENSE](LICENSE)).
