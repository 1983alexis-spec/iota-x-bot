import hashlib, json, logging, os, re, time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

import feedparser
import requests
import tweepy

DRY_RUN = os.getenv("DRY_RUN", "true").lower() == "true"
POLL_SECONDS = int(os.getenv("POLL_SECONDS", "1200"))
MAX_POSTS_PER_DAY = int(os.getenv("MAX_POSTS_PER_DAY", "4"))
MIN_POST_GAP_MINUTES = int(os.getenv("MIN_POST_GAP_MINUTES", "120"))
POST_ON_FIRST_RUN = os.getenv("POST_ON_FIRST_RUN", "false").lower() == "true"
STATE_FILE = Path(os.getenv("STATE_FILE", "bot_state.json"))

IOTA_RSS = os.getenv("IOTA_RSS", "https://blog.iota.org/rss/")
GITHUB_RELEASES_API = os.getenv(
    "GITHUB_RELEASES_API",
    "https://api.github.com/repos/iotaledger/iota/releases",
)

USER_AGENT = "IOTA-X-Adoption-Bot/2.0"
KEYWORDS = (
    "iota","twin","adoption","mainnet","release","upgrade","validator","staking",
    "tokenization","rwa","digital trade","identity","move","smart contract",
    "stablecoin","ecosystem","partnership","integration","launch",
)
HIGH_SIGNAL = (
    "mainnet","launch","release","upgrade","partnership","integration",
    "adoption","digital trade","twin","tokenization","rwa","stablecoin",
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("iota-x-bot")

@dataclass(frozen=True)
class Item:
    source: str
    title: str
    url: str
    summary: str = ""
    published: str = ""

    @property
    def uid(self):
        return hashlib.sha256(f"{self.source}|{self.url}".encode()).hexdigest()

def now():
    return datetime.now(timezone.utc)

def clean(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", text).strip()

def load_state():
    base = {"seen":[],"posted":[],"last_post_at":None,"day":now().date().isoformat(),
            "posts_today":0,"initialized":False}
    if not STATE_FILE.exists():
        return base
    try:
        base.update(json.loads(STATE_FILE.read_text()))
    except Exception:
        log.exception("Could not load state")
    return base

def save_state(state):
    tmp = STATE_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2), encoding="utf-8")
    tmp.replace(STATE_FILE)

def reset_day(state):
    today = now().date().isoformat()
    if state.get("day") != today:
        state["day"] = today
        state["posts_today"] = 0

def fetch_iota_blog():
    r = requests.get(IOTA_RSS, headers={"User-Agent":USER_AGENT}, timeout=25)
    r.raise_for_status()
    feed = feedparser.parse(r.content)
    out = []
    for e in feed.entries[:30]:
        title, url = clean(e.get("title","")), e.get("link","")
        if title and url:
            out.append(Item("IOTA Blog", title, url, clean(e.get("summary","")), e.get("published","")))
    return out

def fetch_github():
    r = requests.get(
        GITHUB_RELEASES_API,
        headers={"User-Agent":USER_AGENT,"Accept":"application/vnd.github+json"},
        params={"per_page":15}, timeout=25
    )
    r.raise_for_status()
    out = []
    for x in r.json():
        url = x.get("html_url","")
        if url:
            out.append(Item(
                "IOTA GitHub",
                clean(x.get("name") or x.get("tag_name") or "New IOTA release"),
                url,
                clean(x.get("body") or "")[:800],
                x.get("published_at",""),
            ))
    return out

def gather():
    items = []
    for name, fn in (("IOTA Blog", fetch_iota_blog), ("IOTA GitHub", fetch_github)):
        try:
            data = fn()
            log.info("%s: %d items", name, len(data))
            items.extend(data)
        except Exception:
            log.exception("Source failed: %s", name)
    return list({x.uid:x for x in items}.values())

def score(item):
    text = f"{item.title} {item.summary}".lower()
    s = sum(1 for k in KEYWORDS if k in text)
    s += 2 * sum(1 for k in HIGH_SIGNAL if k in text)
    if item.source == "IOTA GitHub":
        s += 2
    return s

def why(item):
    text = f"{item.title} {item.summary}".lower()
    if "twin" in text or "digital trade" in text:
        return "Relevant because it points to real-world digital trade adoption."
    if "mainnet" in text or "upgrade" in text:
        return "Relevant because network upgrades can affect capability and adoption."
    if "release" in text or item.source == "IOTA GitHub":
        return "Relevant because active shipping is a key signal for ecosystem progress."
    if "tokenization" in text or "rwa" in text:
        return "Relevant because tokenization is a major real-world crypto use case."
    if "partnership" in text or "integration" in text:
        return "Relevant because integrations can expand real usage."
    return "Worth watching as a signal of IOTA ecosystem development."

def trim(text, n):
    return text if len(text) <= n else text[:n-1].rstrip(" ,.;:-") + "…"

def make_post(item):
    title = trim(item.title, 110)
    text = (
        f"🟣 IOTA update\n\n{title}\n\n{why(item)}\n\n"
        f"Source: {item.source}\n{item.url}\n\n#IOTA"
    )
    if len(text) > 260:
        title = trim(item.title, 75)
        text = f"🟣 IOTA update\n\n{title}\n\n{why(item)}\n{item.url}\n\n#IOTA"
    return text

def client():
    needed = ["X_API_KEY","X_API_SECRET","X_ACCESS_TOKEN","X_ACCESS_TOKEN_SECRET"]
    missing = [x for x in needed if not os.getenv(x)]
    if missing:
        raise RuntimeError("Missing variables: " + ", ".join(missing))
    return tweepy.Client(
        consumer_key=os.environ["X_API_KEY"],
        consumer_secret=os.environ["X_API_SECRET"],
        access_token=os.environ["X_ACCESS_TOKEN"],
        access_token_secret=os.environ["X_ACCESS_TOKEN_SECRET"],
    )

def can_post(state):
    reset_day(state)
    if state["posts_today"] >= MAX_POSTS_PER_DAY:
        return False
    if state.get("last_post_at"):
        try:
            last = datetime.fromisoformat(state["last_post_at"])
            if now() - last < timedelta(minutes=MIN_POST_GAP_MINUTES):
                return False
        except Exception:
            pass
    return True

def run_once():
    state = load_state()
    items = gather()
    relevant = sorted([x for x in items if score(x) >= 2], key=score, reverse=True)
    seen = set(state.get("seen", []))

    if not state.get("initialized") and not POST_ON_FIRST_RUN:
        state["seen"] = [x.uid for x in items][-1000:]
        state["initialized"] = True
        save_state(state)
        log.info("First run: existing items marked as seen; no old-news flood.")
        return

    unseen = [x for x in relevant if x.uid not in seen]
    if not unseen:
        log.info("No new relevant IOTA items.")
        return
    if not can_post(state):
        log.info("Post limit/gap active; waiting.")
        return

    item = unseen[0]
    text = make_post(item)
    log.info("Candidate post:\n%s", text)

    if DRY_RUN:
        log.info("DRY_RUN=true — nothing posted.")
        return

    r = client().create_tweet(text=text)
    post_id = r.data.get("id") if r.data else None
    log.info("Posted successfully. X post ID: %s", post_id)

    seen.add(item.uid)
    state["seen"] = list(seen)[-1000:]
    state["last_post_at"] = now().isoformat()
    state["posts_today"] = int(state.get("posts_today", 0)) + 1
    state.setdefault("posted", []).append({"uid":item.uid,"post_id":post_id,"at":now().isoformat()})
    state["posted"] = state["posted"][-200:]
    state["initialized"] = True
    save_state(state)

def main():
    log.info("IOTA X Bot v2 started | DRY_RUN=%s", DRY_RUN)
    while True:
        try:
            run_once()
        except Exception:
            log.exception("Bot cycle failed")
        time.sleep(max(300, POLL_SECONDS))

if __name__ == "__main__":
    main()
