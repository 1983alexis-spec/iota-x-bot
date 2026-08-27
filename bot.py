import hashlib, json, logging, os, re, time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
import feedparser, requests, tweepy

DRY_RUN = os.getenv("DRY_RUN","false").lower()=="true"
POLL_SECONDS = int(os.getenv("POLL_SECONDS","1200"))
MAX_POSTS_PER_DAY = int(os.getenv("MAX_POSTS_PER_DAY","4"))
MIN_POST_GAP_MINUTES = int(os.getenv("MIN_POST_GAP_MINUTES","120"))
POST_ON_FIRST_RUN = os.getenv("POST_ON_FIRST_RUN","false").lower()=="true"
STATE_FILE = Path(os.getenv("STATE_FILE","bot_state.json"))
IOTA_RSS = "https://blog.iota.org/rss/"
IOTA_GITHUB_RELEASES_FEED = "https://github.com/iotaledger/iota/releases.atom"
USER_AGENT = "IOTA-X-Adoption-Bot/2.1"

KEYWORDS=("iota","twin","adoption","mainnet","release","upgrade","validator","staking","tokenization","rwa","digital trade","identity","move","smart contract","stablecoin","ecosystem","partnership","integration","launch")
HIGH_SIGNAL=("mainnet","launch","release","upgrade","partnership","integration","adoption","digital trade","twin","tokenization","rwa","stablecoin")

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log=logging.getLogger("iota-x-bot")

@dataclass(frozen=True)
class Item:
    source:str; title:str; url:str; summary:str=""; published:str=""
    @property
    def uid(self):
        return hashlib.sha256(f"{self.source}|{self.url}".encode()).hexdigest()

def now(): return datetime.now(timezone.utc)
def clean(t):
    t=re.sub(r"<[^>]+>"," ",t or "")
    return re.sub(r"\s+"," ",t).strip()

def load_state():
    s={"seen":[],"posted":[],"last_post_at":None,"day":now().date().isoformat(),"posts_today":0,"initialized":False}
    if STATE_FILE.exists():
        try: s.update(json.loads(STATE_FILE.read_text()))
        except Exception: log.exception("Could not load state")
    return s

def save_state(s):
    STATE_FILE.write_text(json.dumps(s,indent=2),encoding="utf-8")

def reset_day(s):
    d=now().date().isoformat()
    if s.get("day")!=d:
        s["day"]=d; s["posts_today"]=0

def fetch_feed(url,source,limit):
    r=requests.get(url,headers={"User-Agent":USER_AGENT},timeout=25)
    r.raise_for_status()
    f=feedparser.parse(r.content)
    out=[]
    for e in f.entries[:limit]:
        title=clean(e.get("title","")); link=e.get("link","")
        summary=clean(e.get("summary",""))
        published=e.get("published","") or e.get("updated","")
        if title and link: out.append(Item(source,title,link,summary,published))
    return out

def gather():
    items=[]
    for name,url,limit in [
        ("IOTA Blog",IOTA_RSS,30),
        ("IOTA GitHub",IOTA_GITHUB_RELEASES_FEED,20)
    ]:
        try:
            data=fetch_feed(url,name,limit)
            log.info("%s: %d items",name,len(data))
            items.extend(data)
        except Exception:
            log.exception("Source failed: %s",name)
    return list({x.uid:x for x in items}.values())

def score(i):
    t=f"{i.title} {i.summary}".lower()
    s=sum(1 for k in KEYWORDS if k in t)+2*sum(1 for k in HIGH_SIGNAL if k in t)
    if i.source=="IOTA GitHub": s+=2
    return s

def why(i):
    t=f"{i.title} {i.summary}".lower()
    if "twin" in t or "digital trade" in t: return "Relevant because it points to real-world digital trade adoption."
    if "mainnet" in t or "upgrade" in t: return "Relevant because network upgrades can affect capability and adoption."
    if "release" in t or i.source=="IOTA GitHub": return "Relevant because active shipping is a key signal for ecosystem progress."
    if "tokenization" in t or "rwa" in t: return "Relevant because tokenization is a major real-world crypto use case."
    if "partnership" in t or "integration" in t: return "Relevant because integrations can expand real usage."
    return "Worth watching as a signal of IOTA ecosystem development."

def make_post(i):
    title=i.title if len(i.title)<=110 else i.title[:109]+"…"
    return f"🟣 IOTA update\n\n{title}\n\n{why(i)}\n\nSource: {i.source}\n{i.url}\n\n#IOTA"

def xclient():
    need=["X_API_KEY","X_API_SECRET","X_ACCESS_TOKEN","X_ACCESS_TOKEN_SECRET"]
    miss=[k for k in need if not os.getenv(k)]
    if miss: raise RuntimeError("Missing variables: "+", ".join(miss))
    return tweepy.Client(
        consumer_key=os.environ["X_API_KEY"],
        consumer_secret=os.environ["X_API_SECRET"],
        access_token=os.environ["X_ACCESS_TOKEN"],
        access_token_secret=os.environ["X_ACCESS_TOKEN_SECRET"],
    )

def can_post(s):
    reset_day(s)
    if s["posts_today"]>=MAX_POSTS_PER_DAY: return False
    if s.get("last_post_at"):
        try:
            if now()-datetime.fromisoformat(s["last_post_at"])<timedelta(minutes=MIN_POST_GAP_MINUTES): return False
        except Exception: pass
    return True

def run_once():
    s=load_state(); items=gather()
    seen=set(s.get("seen",[]))
    if not s.get("initialized") and not POST_ON_FIRST_RUN:
        s["seen"]=[x.uid for x in items][-1000:]; s["initialized"]=True; save_state(s)
        log.info("First run: existing items marked as seen; no old-news flood.")
        return
    unseen=sorted([x for x in items if score(x)>=2 and x.uid not in seen],key=score,reverse=True)
    if not unseen:
        log.info("No new relevant IOTA items."); return
    if not can_post(s):
        log.info("Post limit/gap active; waiting."); return
    i=unseen[0]; text=make_post(i); log.info("Candidate post:\n%s",text)
    if DRY_RUN:
        log.info("DRY_RUN=true — nothing posted."); return
    r=xclient().create_tweet(text=text); pid=r.data.get("id") if r.data else None
    log.info("Posted successfully. X post ID: %s",pid)
    seen.add(i.uid); s["seen"]=list(seen)[-1000:]; s["last_post_at"]=now().isoformat(); s["posts_today"]=int(s.get("posts_today",0))+1; save_state(s)

def main():
    log.info("IOTA X Bot v2.1 started | DRY_RUN=%s",DRY_RUN)
    while True:
        try: run_once()
        except Exception: log.exception("Bot cycle failed")
        time.sleep(max(300,POLL_SECONDS))

if __name__=="__main__":
    main()
