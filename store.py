import os
import re
import sqlite3
from datetime import datetime, timedelta, timezone

def now():
    return datetime.now(timezone.utc)

def normalize_title(title):
    title = title.lower()
    title = re.sub(r"https?://\S+", "", title)
    title = re.sub(r"[^a-z0-9äöüß]+", " ", title)
    return re.sub(r"\s+", " ", title).strip()

class Store:
    def __init__(self, path):
        directory = os.path.dirname(path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        self.conn = sqlite3.connect(path)
        self.conn.executescript('''
        CREATE TABLE IF NOT EXISTS seen_items(
            uid TEXT PRIMARY KEY, source TEXT, title TEXT, link TEXT, seen_at TEXT
        );
        CREATE TABLE IF NOT EXISTS posts(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            uid TEXT, title TEXT, normalized_title TEXT, text TEXT,
            tweet_id TEXT, mode TEXT, created_at TEXT
        );
        ''')
        self.conn.commit()

    def close(self):
        self.conn.close()

    def has_any_seen_items(self):
        return self.conn.execute("SELECT 1 FROM seen_items LIMIT 1").fetchone() is not None

    def is_seen(self, uid):
        return self.conn.execute("SELECT 1 FROM seen_items WHERE uid=?", (uid,)).fetchone() is not None

    def mark_seen(self, uid, source, title, link):
        self.conn.execute(
            "INSERT OR IGNORE INTO seen_items VALUES (?, ?, ?, ?, ?)",
            (uid, source, title, link, now().isoformat())
        )
        self.conn.commit()

    def _record(self, uid, title, text, tweet_id, mode):
        self.conn.execute(
            "INSERT INTO posts(uid,title,normalized_title,text,tweet_id,mode,created_at) VALUES (?,?,?,?,?,?,?)",
            (uid, title, normalize_title(title), text, tweet_id, mode, now().isoformat())
        )
        self.conn.commit()

    def record_post(self, uid, title, text, tweet_id):
        self._record(uid, title, text, tweet_id, "live")

    def record_dry_run(self, uid, title, text):
        self._record(uid, title, text, None, "dry_run")

    def posts_today(self):
        start = now().replace(hour=0, minute=0, second=0, microsecond=0)
        return self.conn.execute(
            "SELECT COUNT(*) FROM posts WHERE mode='live' AND created_at>=?",
            (start.isoformat(),)
        ).fetchone()[0]

    def seconds_since_last_post(self):
        row = self.conn.execute(
            "SELECT created_at FROM posts WHERE mode='live' ORDER BY created_at DESC LIMIT 1"
        ).fetchone()
        if not row:
            return None
        return (now() - datetime.fromisoformat(row[0])).total_seconds()

    def was_title_posted_recently(self, title, days=30):
        cutoff = (now() - timedelta(days=days)).isoformat()
        row = self.conn.execute(
            "SELECT 1 FROM posts WHERE mode='live' AND normalized_title=? AND created_at>=? LIMIT 1",
            (normalize_title(title), cutoff)
        ).fetchone()
        return row is not None
