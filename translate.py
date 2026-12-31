"""ترجمه‌ی خبر به فارسی با یک مدل زبانی (سازگار با رابط OpenAI).

با یک فراخوانی، هم تیتر و هم خلاصه‌ی کوتاهِ خبر به فارسی تولید می‌شود.
از طریق config بخش `translate` فعال/غیرفعال و تنظیم می‌شود. اگر ترجمه
ممکن نباشد یا خبر از قبل فارسی باشد، متن اصلی حفظ می‌شود.

نمونه‌ی تنظیمات سازگار:
  Gemini:    base_url: "https://generativelanguage.googleapis.com/v1beta/openai"  model: "gemini-3.5-flash-lite"
  DeepSeek:  base_url: "https://api.deepseek.com/v1"                model: "deepseek-chat"
  Groq:      base_url: "https://api.groq.com/openai/v1"             model: "llama-3.3-70b-versatile"
"""
import requests


def is_persian(text: str) -> bool:
    """اگر حداقل یک حرف از بازۀ فارسی/عربی داشته باشد، فارسی می‌دانیم."""
    return any("\u0600" <= ch <= "\u06FF" for ch in (text or ""))


def _truncate(text: str, limit: int) -> str:
    text = (text or "").strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    # تلاش برای بریدن در مرز کلمه/جمله
    for sep in (". ", "! ", "? ", "؛ ", "، ", " "):
        idx = cut.rfind(sep)
        if idx > limit * 0.6:
            return cut[: idx + 1].strip()
    return cut.rsplit(" ", 1)[0] + "…"


def _call_api(base, key, model, prompt, max_tokens):
    r = requests.post(
        base + "/chat/completions",
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        },
        json={
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.3,
            "max_tokens": max_tokens,
        },
        timeout=45,
    )
    data = r.json()
    return data["choices"][0]["message"]["content"].strip()


def make_article_translator(cfg: dict):
    """تابعی برمی‌گرداند با امضای (title, summary) -> (title_fa, summary_fa)."""
    t = (cfg or {}).get("translate") or {}
    base = (t.get("base_url") or "").rstrip("/")
    key = t.get("api_key") or ""
    model = t.get("model") or ""
    enabled = bool(t.get("enabled"))

    def translate_article(title: str, summary: str):
        title = (title or "").strip()
        summary = (summary or "").strip()

        # اگر ترجمه خاموش است → فقط خلاصه را کوتاه کن
        if not enabled or not (base and key and model):
            return title, _truncate(summary, 400)

        # خبر فارسی (منابع ایرانی) → ترجمه لازم نیست، فقط خلاصه‌سازی
        if is_persian(title):
            return title, _truncate(summary, 400)

        # خبر خارجی → یک فراخوانی برای تیتر + خلاصه‌ی فارسی
        details = summary if summary else "(no extra details; summarize from the headline)"
        prompt = (
            "You translate news into Persian (Farsi). Produce a natural, accurate, "
            "neutral Persian rendering. Return EXACTLY two lines, no labels, no numbering, "
            "no quotes, no extra text:\n"
            "Line 1: the headline translated into Persian.\n"
            "Line 2: a concise 1-2 sentence Persian summary of the news body.\n\n"
            f"HEADLINE: {title}\n"
            f"DETAILS: {details[:1200]}"
        )
        try:
            out = _call_api(base, key, model, prompt, 350)
        except Exception:
            return title, _truncate(summary, 400)

        lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
        if not lines:
            return title, _truncate(summary, 400)
        new_title = lines[0]
        new_summary = _truncate(" ".join(lines[1:]), 450) if len(lines) > 1 else ""
        # اگر مدل تیتر را خراب برگرداند، به تیتر اصلی برگرد
        if not new_title:
            new_title = title
        return new_title, new_summary

    return translate_article
