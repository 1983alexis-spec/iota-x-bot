from dataclasses import dataclass
import tweepy

@dataclass(frozen=True)
class PostResult:
    tweet_id: str

class XPoster:
    def __init__(self, cfg):
        self.is_configured = all([
            cfg.x_api_key, cfg.x_api_secret, cfg.x_access_token, cfg.x_access_token_secret
        ])
        self.client = None
        if self.is_configured:
            self.client = tweepy.Client(
                consumer_key=cfg.x_api_key,
                consumer_secret=cfg.x_api_secret,
                access_token=cfg.x_access_token,
                access_token_secret=cfg.x_access_token_secret,
                wait_on_rate_limit=True,
            )

    def verify_credentials(self):
        if not self.client:
            raise RuntimeError("X client is not configured.")
        me = self.client.get_me(user_auth=True)
        if not me or not me.data:
            raise RuntimeError("X credential verification returned no user.")
        return me.data

    def post(self, text):
        if not self.client:
            raise RuntimeError("X client is not configured.")
        result = self.client.create_tweet(text=text, user_auth=True)
        if not result or not result.data or "id" not in result.data:
            raise RuntimeError(f"Unexpected X response: {result}")
        return PostResult(str(result.data["id"]))
