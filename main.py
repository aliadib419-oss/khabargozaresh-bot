"""ربات خبرگزاری — جمع‌آوری، فیلتر و ارسال خبر به کانال تلگرام.

اجرا:
    python main.py --once     یک دور اجرا و ارسال (پیش‌فرض)
    python main.py --loop     اجرای مداوم هر interval_minutes دقیقه
    python main.py --dry      فقط نشان بده چه خبرهایی مچ می‌شوند (بدون ارسال)
"""
import argparse
import os
import sys
import time

import yaml

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from collectors.rss import fetch_source  # noqa: E402
from dedupe import Dedupe  # noqa: E402
from filter import _compile, matches  # noqa: E402
from poster import send_news  # noqa: E402
from prices import build_price_message, fetch_prices, send_prices  # noqa: E402
from translate import make_article_translator  # noqa: E402

BASE = os.path.dirname(os.path.abspath(__file__))


class _Tee:
    """چاپ هم‌زمان روی کنسول و فایل لاگ (خط‌به‌خط flush)."""

    def __init__(self, stream, fh):
        self.stream = stream
        self.fh = fh

    def write(self, data):
        try:
            self.stream.write(data)
        except Exception:
            pass
        try:
            self.fh.write(data)
            self.fh.flush()
        except Exception:
            pass

    def flush(self):
        for s in (self.stream, self.fh):
            try:
                s.flush()
            except Exception:
                pass


def _start_logging():
    try:
        fh = open(os.path.join(BASE, "bot.log"), "a", encoding="utf-8", buffering=1)
        sys.stdout = _Tee(sys.__stdout__, fh)
    except Exception:
        pass



def load_config():
    with open(os.path.join(BASE, "config.yaml"), "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    # متغیرهای محیطی بر config اولویت دارند (برای اجرا روی GitHub Actions)
    env_token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if env_token:
        cfg["bot_token"] = env_token
    env_key = os.environ.get("GEMINI_API_KEY")
    if env_key and isinstance(cfg.get("translate"), dict):
        cfg["translate"]["api_key"] = env_key
    env_ch = os.environ.get("CHANNEL_ID")
    if env_ch:
        cfg["channel_id"] = env_ch
    env_url = os.environ.get("CHANNEL_INVITE_URL")
    if env_url:
        cfg["channel_url"] = env_url
    return cfg


def key_of(item):
    return item.get("link") or f"{item.get('source')}::{item.get('title')}"


def collect(cfg):
    all_items = []
    for src in cfg["sources"]:
        got = fetch_source(src)
        print(f"  - {src.get('name')}: {len(got)} خبر")
        all_items.extend(got)
    return all_items


def run_cycle(cfg, pol_patterns, econ_patterns, dd, dry=False, translate=None):
    if translate is None:
        translate = lambda t, s: (t, s)
    print(f"\n=== دور اجرا {time.strftime('%Y-%m-%d %H:%M:%S')} ===")
    items = collect(cfg)

    # فیلتر آگاه‌به‌دسته + حذف تکراری
    fresh = []
    for it in items:
        cat = it.get("category") or "political"
        if cat == "economic":
            if not (it.get("keep_all") or matches(it["title"], econ_patterns)):
                continue
        else:
            if not matches(it["title"], pol_patterns):
                continue
        if not dry and dd.is_seen(key_of(it)):
            continue
        fresh.append(it)

    # جدیدترین‌ها اول
    fresh.sort(key=lambda x: x.get("ts") or 0, reverse=True)

    print(f"  {len(fresh)} خبر جدیدِ مطابق کلمات کلیدی")

    if dry:
        for it in fresh[:20]:
            img = "🖼️" if it.get("image") else "   "
            print(f"  {img} [{it['source']}] {it['title'][:80]}")
        return

    limit = int(cfg.get("max_posts_per_cycle", 8))
    to_post = fresh[:limit]
    rest_keys = [key_of(x) for x in fresh[limit:]]

    ok = 0
    for it in to_post:
        new_title, new_summary = translate(it["title"], it.get("summary", ""))
        it["title"] = new_title
        it["summary"] = new_summary
        success, info = send_news(
            cfg["bot_token"],
            cfg["channel_id"],
            it,
            channel_url=cfg.get("channel_url", ""),
            channel_link_text=cfg.get("channel_link_text", "عضویت در کانال"),
        )
        status = "✅" if success else "❌"
        print(f"  {status} [{it['source']}] {it['title'][:60]} ({info})")
        if success:
            ok += 1

    # همه‌ی خبرهای امشب this دور (ارسال‌شده + باقی‌مانده) seen می‌شوند
    dd.mark([key_of(x) for x in to_post] + rest_keys)
    dd.prune()
    print(f"  ارسال شد: {ok} | علامت‌گذاری‌شده به‌عنوان دیده: {len(fresh)}")


def run_prices(cfg):
    p = fetch_prices()
    ok, info = send_prices(
        cfg["bot_token"],
        cfg["channel_id"],
        p,
        channel_url=cfg.get("channel_url", ""),
        channel_link_text=cfg.get("channel_link_text", "عضویت در کانال"),
    )
    print(f"{'✅' if ok else '❌'} پست قیمت ({info})")
    print(build_price_message(p, channel_url=cfg.get("channel_url", ""),
                              channel_link_text=cfg.get("channel_link_text", "")))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--prices", action="store_true")
    args = ap.parse_args()

    if not args.dry:
        _start_logging()

    cfg = load_config()
    pol_patterns = _compile(cfg.get("keywords", []))
    econ_patterns = _compile(cfg.get("economic_keywords", []))
    dd = Dedupe(os.path.join(BASE, cfg.get("db_path", "seen.sqlite")))
    translate = make_article_translator(cfg)

    if args.prices:
        run_prices(cfg)
        return

    if args.dry:
        run_cycle(cfg, pol_patterns, econ_patterns, dd, dry=True)
        return

    if args.loop:
        interval = int(cfg.get("interval_minutes", 5)) * 60
        print(f"حالت مداوم — هر {cfg.get('interval_minutes')} دقیقه.")
        while True:
            try:
                run_cycle(cfg, pol_patterns, econ_patterns, dd, translate=translate)
            except Exception as e:
                print(f"[error] خطای دور: {e}")
            time.sleep(interval)
    else:
        run_cycle(cfg, pol_patterns, econ_patterns, dd, translate=translate)


if __name__ == "__main__":
    main()
