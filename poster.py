"""ارسال خبر به کانال تلگرام.

قالب پست (HTML): تیتر بولد + متن/خلاصه‌ی خبر + منبع + یک لینک مخفی روی کلمه.
اگر عکس باشد با sendPhoto و در غیر این صورت / در خطای عکس با sendMessage ارسال می‌شود.
"""
import html

import requests

API = "https://api.telegram.org/bot{token}/{method}"

# سقف کاراکترِ کپشن عکس در تلگرام
_CAP_LIMIT = 1024


def _post(token, method, payload, files=None):
    url = API.format(token=token, method=method)
    r = requests.post(url, data=payload, files=files, timeout=30)
    return r.json()


# انتخاب‌گر ایموجی مناسب موضوع خبر (واژه‌های فارسی + انگلیسی)
_EMOJI_RULES = [
    ("☢️", ["هسته‌ای", "هستی", "اورانیوم", "نوتر", "nuclear", "atomic", "uranium", "reactor"]),
    ("⚔️", ["حمله", "جنگ", "بمباران", "حمل", "تیغ", "آتش", "strike", "attack", "war", "bomb",
            "airstrike", "offensive", "missile", "mوشک", "shooting", "invasion"]),
    ("🪖", ["نظامی", "ارتش", "سپاه", "نیروی", "دفاع", "idf", "irgc", "army", "military",
            "navy", "general", "commander", "سرباز"]),
    ("🚨", ["کشته", "قربانی", "تصادف", "سانحه", "سوگ", "جان", "accident", "killed", "dead",
            "died", "crash", "fire", "حریق", "آتش‌سوزی", "collapse"]),
    ("🕊️", ["مذاکره", "صلح", "توافق", "دیپلمات", "آتش‌بس", "گفت‌وگو", "peace", "talks",
            "agreement", "deal", "ceasefire", "diplomat", "negotiat"]),
    ("🗳️", ["انتخابات", "رئیس‌جمهور", "رای", "مجلس", "پارلمان", "senate", "election",
            "president", "trump", "vote", "ballot", "campaign"]),
    ("💰", ["اقتصاد", "تحریم", "نفت", "بازار", "قیمت", "مالی", "دلار", "ریال", "صادرات",
            "واردات", "tariff", "sanction", "oil", "economy", "inflation", "market", "dollar",
            "export", "trade", "bank", "بودجه"]),
    ("🛰️", ["ماهواره", "فضا", "پرتاب", "satellite", "space", "rocket", "launch"]),
    ("🌍", ["جهانی", "بین‌الملل", "خاورمیانه", "global", "world", "united nations", "un ",
            "خاور میانه", "middle east"]),
]


def pick_emoji(text: str) -> str:
    low = (text or "").lower()
    for emoji, words in _EMOJI_RULES:
        for w in words:
            if w in low:
                return emoji
    return "🔴"


# برچسب دسته‌ی خبر (نمایش بالای تیتر)
_CATEGORY_LABEL = {
    "political": "🏛 سیاسی",
    "economic": "💰 اقتصادی",
}


def build_caption(item, link_text="لینک منبع", channel_url="", channel_link_text="عضویت در کانال"):
    title = (item.get("title") or "").strip()
    source = (item.get("source") or "").strip()
    link = (item.get("link") or "").strip()
    summary = (item.get("summary") or "").strip()
    category = (item.get("category") or "political").lower()

    emoji = pick_emoji(title + " " + summary)
    e_title = html.escape(title)
    e_source = html.escape(source)
    e_summary = html.escape(summary)

    parts = []
    label = _CATEGORY_LABEL.get(category, "🏛 سیاسی")
    parts.append(label)
    parts.append(f"<b>{emoji} {e_title} {emoji}</b>")
    if e_summary:
        parts.append(e_summary)

    footer = f"📰 {e_source}"
    if link:
        safe_url = html.escape(link, quote=True)
        footer += f'  ·  <a href="{safe_url}">{html.escape(link_text)}</a>'
    parts.append(footer)

    # خط پایین: لینک کانال (مخفی روی کلمه) برای عضویت/فوروارد
    if channel_url:
        safe_ch = html.escape(channel_url, quote=True)
        parts.append(f'🔗 <a href="{safe_ch}">{html.escape(channel_link_text)}</a>')

    caption = "\n\n".join(parts)
    if len(caption) > _CAP_LIMIT:
        caption = caption[: _CAP_LIMIT - 1] + "…"
    return caption


def send_news(token, chat_id, item, channel_url="", channel_link_text="عضویت در کانال"):
    """item: dict با کلیدهای title, link, source, image(optional), summary(optional)."""
    caption = build_caption(item, channel_url=channel_url, channel_link_text=channel_link_text)
    image = (item.get("image") or "").strip()

    payload = {
        "chat_id": chat_id,
        "caption": caption,
        "parse_mode": "HTML",
        "disable_web_page_preview": "false",
    }

    if image:
        payload["photo"] = image
        try:
            data = _post(token, "sendPhoto", payload)
            if data.get("ok"):
                return True, "photo"
            err = data.get("description", "")
            low = err.lower()
            # اگر مشکل از خودِ عکس/لینک آن بود، متنی می‌فرستیم
            if "photo" in low or "url" in low or "file" in low or "download" in low:
                payload.pop("photo", None)
            else:
                return False, err
        except Exception:  # شبکه/تایم‌اوت
            payload.pop("photo", None)

    # ارسال فقط-متنی
    text_payload = {
        "chat_id": chat_id,
        "text": caption,
        "parse_mode": "HTML",
        "disable_web_page_preview": "false",
    }
    data = _post(token, "sendMessage", text_payload)
    return data.get("ok", False), data.get("description", "text")
