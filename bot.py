import os, random, time
from datetime import datetime, timezone
import tweepy

DRY_RUN = os.getenv("DRY_RUN", "true").lower() == "true"
POST_INTERVAL_HOURS = float(os.getenv("POST_INTERVAL_HOURS", "12"))

client = tweepy.Client(
    consumer_key=os.environ["X_API_KEY"],
    consumer_secret=os.environ["X_API_SECRET"],
    access_token=os.environ["X_ACCESS_TOKEN"],
    access_token_secret=os.environ["X_ACCESS_TOKEN_SECRET"],
)

POSTS = [
    "What problem should distributed ledgers solve in the real world? I’m following the IOTA ecosystem and its progress with interest. #IOTA",
    "IOTA is an interesting project to watch where digital infrastructure, tokenization and real-world applications meet. Do your own research. #IOTA",
    "Which real-world use case would make you use distributed-ledger technology without even noticing the technology underneath? #IOTA",
    "Following IOTA development with a focus on useful technology rather than price predictions. What development matters most to you? #IOTA",
]

while True:
    try:
        text = random.choice(POSTS)
        print(datetime.now(timezone.utc).isoformat(), text, flush=True)
        if DRY_RUN:
            print("DRY_RUN=true — nothing posted.", flush=True)
        else:
            r = client.create_tweet(text=text)
            print("Posted:", r.data["id"], flush=True)
    except Exception as e:
        print(type(e).__name__, str(e), flush=True)
    time.sleep(max(1, POST_INTERVAL_HOURS) * 3600)
