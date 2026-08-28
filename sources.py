import hashlib
import logging
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from html import unescape

import feedparser

LOG = logging.getLogger("iota-x-bot")

@dataclass(frozen=True)
class SourceItem:
    uid: str
    source: str
    title: str
    link: str
    summary: str
    published_at: object

def _dt(entry):
    parsed = getattr(entry, "published_parsed", None) or getattr(entry, "updated_parsed", None)
    return datetime(*parsed[:6], tzinfo=timezone.utc) if parsed else None

def _clean(text):
    text = unescape(text or "")
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()[:5000]

def _uid(source, entry):
    raw = str(getattr(entry, "id", "") or getattr(entry, "link", "") or getattr(entry, "title", ""))
    return hashlib.sha256(f"{source}|{raw}".encode()).hexdigest()

def _parse(url, source):
    feed = feedparser.parse(url)
    if getattr(feed, "bozo", False) and not getattr(feed, "entries", None):
        LOG.error("%s feed error: %s", source, getattr(feed, "bozo_exception", "unknown"))
        return []
    out = []
    for e in feed.entries:
        title = str(getattr(e, "title", "") or "").strip()
        link = str(getattr(e, "link", "") or "").strip()
        if not title or not link:
            continue
        out.append(SourceItem(
            uid=_uid(source, e),
            source=source,
            title=title,
            link=link,
            summary=_clean(str(getattr(e, "summary", "") or getattr(e, "description", "") or "")),
            published_at=_dt(e),
        ))
    LOG.info("%s: %d items", source, len(out))
    return out

def fetch_all_sources(cfg):
    items = _parse(cfg.iota_blog_feed, "IOTA Blog") + _parse(cfg.iota_github_feed, "IOTA GitHub")
    return list({i.uid: i for i in items}.values())
