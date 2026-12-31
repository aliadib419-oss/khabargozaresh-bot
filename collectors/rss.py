"""جمع‌آوری خبر از یک فید RSS و یکدست‌سازی آن."""
import calendar
import re

import feedparser
import requests

_IMG_RE = re.compile(r'<img[^>]+src=["\']([^"\']+)["\']', re.I)
_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; KhabarBot/1.0)"}


def _clean_summary(entry):
    """متن خلاصه/توضیح را از HTML تمیز می‌کند و برمی‌گرداند."""
    blob = entry.get("summary") or entry.get("description") or ""
    if not blob:
        c = entry.get("content")
        if isinstance(c, list) and c:
            blob = c[0].get("value", "")
        elif isinstance(c, str):
            blob = c
    blob = blob or ""
    # حذف اسکریپت/استایل و تگ‌ها
    blob = re.sub(r"(?is)<(script|style).*?>.*?</\1>", " ", blob)
    blob = _TAG_RE.sub(" ", blob)
    # تبدیل موجودیت‌های HTML رایج
    for a, b in (
        ("&nbsp;", " "),
        ("&amp;", "&"),
        ("&quot;", '"'),
        ("&#39;", "'"),
        ("&lt;", "<"),
        ("&gt;", ">"),
        ("&hellip;", "…"),
    ):
        blob = blob.replace(a, b)
    blob = _WS_RE.sub(" ", blob).strip()
    return blob


def _published_ts(entry):
    for key in ("published_parsed", "updated_parsed"):
        st = entry.get(key)
        if st:
            try:
                return calendar.timegm(st)
            except Exception:
                pass
    return 0


def _find_image(entry):
    # ۱) media:thumbnail
    for mt in entry.get("media_thumbnail", []) or []:
        url = mt.get("url")
        if url:
            return url
    # ۲) media:content
    for mc in entry.get("media_content", []) or []:
        url = mc.get("url")
        if url:
            return url
    # ۳) enclosure
    for enc in entry.get("enclosures", []) or []:
        if (enc.get("type", "").startswith("image")) and enc.get("href"):
            return enc["href"]
    for link in entry.get("links", []) or []:
        if link.get("rel") == "enclosure" and link.get("type", "").startswith("image"):
            return link.get("href")
    # ۴) اولین <img> در خلاصه/متن
    for field in ("summary", "content"):
        blob = entry.get(field)
        if isinstance(blob, list) and blob:
            blob = blob[0].get("value", "")
        blob = blob or ""
        m = _IMG_RE.search(blob)
        if m:
            return m.group(1)
    return None


def fetch_source(source):
    """یک منبع را می‌گیرد و لیستی از خبرهای یکدست‌شده برمی‌گرداند."""
    name = source.get("name") or source["url"]
    url = source["url"]
    try:
        r = requests.get(url, headers=_HEADERS, timeout=20)
        feed = feedparser.parse(r.content)
    except Exception as e:
        print(f"[warn] خطای دریافت فید {name}: {e}")
        return []

    items = []
    for entry in feed.entries:
        title = (entry.get("title") or "").strip()
        link = (entry.get("link") or "").strip()
        if not title or not link:
            continue
        items.append(
            {
                "source": name,
                "title": title,
                "link": link,
                "image": _find_image(entry),
                "summary": _clean_summary(entry),
                "ts": _published_ts(entry),
                "category": source.get("category") or "political",
                "keep_all": bool(source.get("all")),
            }
        )
    return items
