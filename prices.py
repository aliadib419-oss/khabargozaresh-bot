"""جمع‌آوری قیمت‌ها (تتر، دلار، یورو، طلای ۱۸ و ۲۴ عیار) و ارسال پست قیمت.

منابع:
  - ولکس (wallex.ir): تتر → تومان  (API عمومی /v1/markets)
  - tgju.org (شبکه اطلاع‌رسانی طلا و ارز): دلار، یورو، طلای ۱۸/۲۴ عیار
    از طریق API عمومی ویجت: /v1/widget/tmp?keys=...  (مقادیر به ریال)

هر منبع در صورت خطا جدا مدیریت می‌شود تا پست قیمت همیشه ساخته شود.
"""
import time

import requests

_HEADERS = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.tgju.org/"}

# کلیدهای item_id در tgju (بازار طلا/ارز)
TGJU_KEYS = {
    "dollar": 137203,   # دلار آزاد
    "euro": 137205,     # یورو
    "gold18": 137121,   # طلای ۱۸ عیار (هر گرم)
    "gold24": 137122,   # طلای ۲۴ عیار (هر گرم)
}
_WALLEX_SYMBOL = "USDTTMN"  # تتر → تومان


def _fmt(num):
    """عدد را با جداکننده‌ی هزارگان می‌سازد؛ None → '—'."""
    if num is None:
        return "—"
    try:
        return f"{int(round(float(num))):,}".replace(",", "٬")
    except Exception:
        return "—"


def fetch_tether_wallex():
    """قیمت تتر به تومان از ولکس؛ در خطا None."""
    try:
        r = requests.get("https://api.wallex.ir/v1/markets", headers=_HEADERS, timeout=25)
        sym = r.json()["result"]["symbols"][_WALLEX_SYMBOL]
        return float(sym["stats"]["lastPrice"])
    except Exception:
        return None


def fetch_tgju():
    """دلار/یورو/طلا به تومان از tgju؛ dict با کلیدهای dollar/euro/gold18/gold24."""
    out = {"dollar": None, "euro": None, "gold18": None, "gold24": None}
    try:
        keys = ",".join(str(v) for v in TGJU_KEYS.values())
        url = f"https://api.tgju.org/v1/widget/tmp?keys={keys}"
        r = requests.get(url, headers=_HEADERS, timeout=25)
        inds = r.json()["response"]["indicators"]
        id2name = {v: k for k, v in TGJU_KEYS.items()}
        for ind in inds:
            name = id2name.get(ind.get("item_id"))
            if not name:
                continue
            try:
                rial = float(str(ind["p"]).replace(",", ""))
                out[name] = rial / 10.0  # ریال → تومان
            except Exception:
                pass
    except Exception:
        pass
    return out


def fetch_prices():
    """همه‌ی قیمت‌ها را یک‌جا برمی‌گرداند (هرکدام ممکن است None باشد)."""
    tg = fetch_tgju()
    return {
        "tether": fetch_tether_wallex(),
        "dollar": tg["dollar"],
        "euro": tg["euro"],
        "gold18": tg["gold18"],
        "gold24": tg["gold24"],
    }


def build_price_message(p, channel_url="", channel_link_text="عضویت در کانال"):
    """متن HTML پست قیمت (بدون عکس)."""
    now = time.strftime("%Y-%m-%d  %H:%M")
    lines = [f"📊 <b>قیمت‌ها</b> — {now}", ""]
    lines.append(f"💵 <b>تتر (USDT):</b> {_fmt(p.get('tether'))} تومان  ·  ولکس")
    lines.append(f"💵 <b>دلار آزاد:</b> {_fmt(p.get('dollar'))} تومان  ·  tgju")
    lines.append(f"💶 <b>یورو:</b> {_fmt(p.get('euro'))} تومان  ·  tgju")
    lines.append(f"🥇 <b>طلای ۱۸ عیار:</b> {_fmt(p.get('gold18'))} تومان/گرم  ·  tgju")
    lines.append(f"🥇 <b>طلای ۲۴ عیار:</b> {_fmt(p.get('gold24'))} تومان/گرم  ·  tgju")
    lines.append("")
    lines.append("🔗 tgju.org  ·  wallex.ir")
    if channel_url:
        safe = _esc(channel_url)
        lines.append(f'🔗 <a href="{safe}">{_esc(channel_link_text)}</a>')
    return "\n".join(lines)


def _esc(s):
    import html as _h
    return _h.escape(s or "", quote=True)


def send_prices(token, chat_id, p, channel_url="", channel_link_text="عضویت در کانال"):
    """پست قیمت را ارسال می‌کند. برمی‌گرداند (ok, description)."""
    text = build_price_message(p, channel_url=channel_url, channel_link_text=channel_link_text)
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            data={"chat_id": chat_id, "text": text, "parse_mode": "HTML",
                  "disable_web_page_preview": "true"},
            timeout=30,
        )
        d = r.json()
        return d.get("ok", False), d.get("description", "sent")
    except Exception as e:
        return False, str(e)[:80]
