import os
from dataclasses import dataclass

def _bool(name, default):
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}

def _int(name, default, minimum=1):
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    value = int(raw)
    if value < minimum:
        raise ValueError(f"{name} must be >= {minimum}")
    return value

@dataclass(frozen=True)
class Config:
    x_api_key: str
    x_api_secret: str
    x_access_token: str
    x_access_token_secret: str
    openai_api_key: str
    openai_model: str
    dry_run: bool
    check_interval_seconds: int
    max_posts_per_day: int
    min_post_gap_seconds: int
    state_db: str
    iota_blog_feed: str
    iota_github_feed: str

    @classmethod
    def from_env(cls):
        cfg = cls(
            x_api_key=os.getenv("X_API_KEY", "").strip(),
            x_api_secret=os.getenv("X_API_SECRET", "").strip(),
            x_access_token=os.getenv("X_ACCESS_TOKEN", "").strip(),
            x_access_token_secret=os.getenv("X_ACCESS_TOKEN_SECRET", "").strip(),
            openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
            openai_model=os.getenv("OPENAI_MODEL", "gpt-5.6-luna").strip(),
            dry_run=_bool("DRY_RUN", True),
            check_interval_seconds=_int("CHECK_INTERVAL_SECONDS", 900, 60),
            max_posts_per_day=_int("MAX_POSTS_PER_DAY", 5, 1),
            min_post_gap_seconds=_int("MIN_POST_GAP_SECONDS", 1800, 0),
            state_db=os.getenv("STATE_DB", "/data/iota_bot.db").strip(),
            iota_blog_feed=os.getenv("IOTA_BLOG_FEED", "https://blog.iota.org/rss/").strip(),
            iota_github_feed=os.getenv("IOTA_GITHUB_FEED", "https://github.com/iotaledger/iota/releases.atom").strip(),
        )
        if not cfg.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY is missing.")
        if not cfg.dry_run and not all([
            cfg.x_api_key, cfg.x_api_secret, cfg.x_access_token, cfg.x_access_token_secret
        ]):
            raise RuntimeError("All four X OAuth1 credentials are required when DRY_RUN=false.")
        return cfg
