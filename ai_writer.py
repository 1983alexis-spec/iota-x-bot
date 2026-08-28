import json
import re
from dataclasses import dataclass
from openai import OpenAI

@dataclass(frozen=True)
class Draft:
    post_worthy: bool
    text: str
    reason: str = ""

SYSTEM_INSTRUCTIONS = '''
Write factual, original X posts for an IOTA-focused account.
Use ONLY facts supplied in the source item.
Never invent dates, numbers, partnerships, price claims, quotes, or roadmap claims.
No investment advice, hype, guaranteed outcomes, engagement bait, or impersonation.
At most 1 emoji and at most 2 hashtags.
Include the supplied source URL exactly once at the end.
Aim for a concise post.
Return strict JSON only:
{"post_worthy": true|false, "text": "...", "reason": "..."}
'''

class AIWriter:
    def __init__(self, cfg):
        self.client = OpenAI(api_key=cfg.openai_api_key)
        self.model = cfg.openai_model

    def create_post(self, item):
        payload = {
            "source": item.source,
            "title": item.title,
            "summary": item.summary,
            "url": item.link
        }
        response = self.client.responses.create(
            model=self.model,
            instructions=SYSTEM_INSTRUCTIONS,
            input=json.dumps(payload, ensure_ascii=False),
        )
        raw = (response.output_text or "").strip()
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            m = re.search(r"\{.*\}", raw, flags=re.S)
            if not m:
                raise
            data = json.loads(m.group(0))

        worthy = bool(data.get("post_worthy", False))
        text = str(data.get("text", "") or "").strip()
        reason = str(data.get("reason", "") or "").strip()

        if worthy:
            text = text.replace(item.link, "").strip()
            text = re.sub(r"\s+", " ", text)
            if len(text) > 245:
                text = text[:242].rstrip(" ,.;:-") + "…"
            text = f"{text}\n{item.link}"

        return Draft(worthy, text, reason)
