"""جلوگیری از ارسال تکراری خبر با یک دیتابیس SQLite."""
import os
import sqlite3
import time


class Dedupe:
    def __init__(self, db_path: str):
        self.conn = sqlite3.connect(db_path)
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS seen (key TEXT PRIMARY KEY, ts REAL)"
        )
        self.conn.commit()

    def is_seen(self, key: str) -> bool:
        cur = self.conn.execute("SELECT 1 FROM seen WHERE key=?", (key,))
        return cur.fetchone() is not None

    def mark(self, keys):
        now = time.time()
        self.conn.executemany(
            "INSERT OR IGNORE INTO seen (key, ts) VALUES (?, ?)",
            [(k, now) for k in keys],
        )
        self.conn.commit()

    def prune(self, keep_days: int = 14):
        """قدیمی‌ترها را پاک می‌کند تا دیتابیس کوچک بماند."""
        cutoff = time.time() - keep_days * 86400
        self.conn.execute("DELETE FROM seen WHERE ts < ?", (cutoff,))
        self.conn.commit()
