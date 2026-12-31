"""فیلتر کلمات کلیدی.

برای کلمات لاتین از مرز کلمه (word boundary) استفاده می‌کنیم تا
مثلاً "us" داخل "must" مچ نشود، و برای کلمات فارسی شامل‌being ساده کافی است.
"""
import re


def _is_ascii(s: str) -> bool:
    return all(ord(c) < 128 for c in s)


def _compile(keywords):
    patterns = []
    for kw in keywords:
        k = (kw or "").strip().lower()
        if not k:
            continue
        if _is_ascii(k):
            # مرز کلمه با حروف/اعداد؛ نقطه و فاصله مرز محسوب می‌شوند
            pat = r"(?<![a-z0-9])" + re.escape(k) + r"(?![a-z0-9])"
            patterns.append(re.compile(pat))
        else:
            patterns.append(re.compile(re.escape(k)))
    return patterns


def matches(text: str, patterns) -> bool:
    if not text:
        return False
    low = text.lower()
    return any(p.search(low) for p in patterns)
