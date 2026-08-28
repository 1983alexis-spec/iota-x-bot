import logging
import signal
import time
from datetime import datetime, timezone

from ai_writer import AIWriter
from config import Config
from sources import fetch_all_sources
from store import Store
from x_client import XPoster

LOG = logging.getLogger("iota-x-bot")
STOP = False

def _stop_handler(signum, frame):
    global STOP
    STOP = True
    LOG.info("Stop signal received; shutting down cleanly.")

def setup_logging():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

def bootstrap_seen(store, items):
    if store.has_any_seen_items():
        return False
    for item in items:
        store.mark_seen(item.uid, item.source, item.title, item.link)
    LOG.info("First run: existing items marked as seen; no old-news flood.")
    return True

def process_cycle(cfg, store, writer, poster):
    items = fetch_all_sources(cfg)
    if not items:
        LOG.warning("No source items fetched this cycle.")
        return

    if bootstrap_seen(store, items):
        return

    new_items = [item for item in items if not store.is_seen(item.uid)]
    new_items.sort(key=lambda x: x.published_at or datetime.min.replace(tzinfo=timezone.utc))

    if not new_items:
        LOG.info("No new IOTA items.")
        return

    LOG.info("Found %d new item(s).", len(new_items))

    for item in new_items:
        store.mark_seen(item.uid, item.source, item.title, item.link)

        if store.was_title_posted_recently(item.title, days=30):
            LOG.info("Duplicate-like title skipped: %s", item.title)
            continue

        if store.posts_today() >= cfg.max_posts_per_day:
            LOG.info("Daily post cap reached (%d).", cfg.max_posts_per_day)
            break

        seconds_since_last = store.seconds_since_last_post()
        if seconds_since_last is not None and seconds_since_last < cfg.min_post_gap_seconds:
            LOG.info("Minimum post gap active.")
            break

        draft = writer.create_post(item)
        if not draft.post_worthy:
            LOG.info("AI marked item as not post-worthy: %s", item.title)
            continue

        text = draft.text.strip()
        if not text:
            LOG.warning("Empty draft skipped: %s", item.title)
            continue

        if cfg.dry_run:
            LOG.info("[DRY_RUN] Would post: %s", text)
            store.record_dry_run(item.uid, item.title, text)
            continue

        result = poster.post(text)
        store.record_post(item.uid, item.title, text, result.tweet_id)
        LOG.info("Posted successfully | id=%s | %s", result.tweet_id, item.title)

def main():
    setup_logging()
    signal.signal(signal.SIGTERM, _stop_handler)
    signal.signal(signal.SIGINT, _stop_handler)

    cfg = Config.from_env()
    LOG.info(
        "IOTA X Bot v3.0 started | DRY_RUN=%s | interval=%ss | max/day=%s",
        cfg.dry_run, cfg.check_interval_seconds, cfg.max_posts_per_day
    )

    store = Store(cfg.state_db)
    writer = AIWriter(cfg)
    poster = XPoster(cfg)

    if poster.is_configured:
        poster.verify_credentials()
    elif not cfg.dry_run:
        raise RuntimeError("X credentials are required when DRY_RUN=false.")

    while not STOP:
        try:
            process_cycle(cfg, store, writer, poster)
        except Exception:
            LOG.exception("Cycle failed")
        if STOP:
            break
        LOG.info("Sleeping for %s seconds.", cfg.check_interval_seconds)
        for _ in range(cfg.check_interval_seconds):
            if STOP:
                break
            time.sleep(1)

    store.close()
    LOG.info("IOTA X Bot stopped.")

if __name__ == "__main__":
    main()
