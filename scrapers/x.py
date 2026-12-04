"""X (Twitter): scroll your profile and read the tweet data the page loads.

X's profile timeline shows your most recent ~800-3,200 posts. For anything
older, download your archive (Settings > Your account > Download an archive).
"""

import json
from datetime import datetime

from .common import make_post, wait_for_login

MAX_SCROLLS = 600
GIVE_UP_AFTER = 15


def _logged_in(url: str) -> bool:
    return ("x.com" in url or "twitter.com" in url) and "/home" in url


def _tweets(obj):
    """Yield every Tweet object nested anywhere in a GraphQL response."""
    if isinstance(obj, dict):
        if obj.get("__typename") == "TweetWithVisibilityResults" and "tweet" in obj:
            yield obj["tweet"]
        elif obj.get("__typename") == "Tweet" and "legacy" in obj:
            yield obj
        for v in obj.values():
            yield from _tweets(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _tweets(v)


def _author(t) -> str:
    u = ((t.get("core") or {}).get("user_results") or {}).get("result") or {}
    return ((u.get("core") or {}).get("screen_name")
            or (u.get("legacy") or {}).get("screen_name") or "")


def _parse(t, handle):
    leg = t.get("legacy") or {}
    if _author(t).lower() != handle.lower():
        return None
    if leg.get("retweeted_status_result") or leg.get("full_text", "").startswith("RT @"):
        return None  # plain retweets aren't your words
    if leg.get("in_reply_to_screen_name") and leg["in_reply_to_screen_name"].lower() != handle.lower():
        return None  # replies to other people
    note = (((t.get("note_tweet") or {}).get("note_tweet_results") or {}).get("result") or {})
    text = note.get("text") or leg.get("full_text", "")
    try:
        ts = datetime.strptime(leg["created_at"], "%a %b %d %H:%M:%S %z %Y").timestamp()
    except Exception:
        return None
    pid = t.get("rest_id") or leg.get("id_str")
    return make_post("x", pid, ts, text, f"https://x.com/{handle}/status/{pid}",
                     likes=leg.get("favorite_count", 0), replies=leg.get("reply_count", 0),
                     reposts=(leg.get("retweet_count", 0) + leg.get("quote_count", 0)))


def scrape(page, handle: str, since_ts: int = 0) -> list[dict]:
    handle = handle.lstrip("@")
    page.goto("https://x.com/home", wait_until="domcontentloaded")
    page.wait_for_timeout(4000)
    if not wait_for_login(page, _logged_in, "X"):
        return []

    posts: dict[str, dict] = {}
    buffer: list = []

    def on_response(resp):
        try:
            if "/graphql/" in resp.url and "UserTweets" in resp.url:
                buffer.append(json.loads(resp.text()))
        except Exception:
            pass

    page.on("response", on_response)
    page.goto(f"https://x.com/{handle}", wait_until="domcontentloaded")
    page.wait_for_timeout(5000)

    empty = 0
    for n in range(1, MAX_SCROLLS + 1):
        new = 0
        while buffer:
            for t in _tweets(buffer.pop(0)):
                p = _parse(t, handle)
                if p and p["id"] not in posts:
                    posts[p["id"]] = p
                    new += 1
        if new:
            empty = 0
            print(f"  scroll {n}: +{new} (total {len(posts)})")
        else:
            empty += 1
        if empty >= GIVE_UP_AFTER:
            break
        if since_ts and posts and min(p["ts"] for p in posts.values()) < since_ts:
            print("  reached the start date")
            break
        page.evaluate("window.scrollBy(0, window.innerHeight * 2)")
        page.wait_for_timeout(min(2000 + empty * 400, 5000))

    page.remove_listener("response", on_response)
    return list(posts.values())
