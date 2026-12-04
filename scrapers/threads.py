"""Threads: scroll your profile and read the post data the page loads."""

import json
import re

from .common import find_key, make_post

MAX_SCROLLS = 500
GIVE_UP_AFTER = 15  # empty scrolls in a row


def _logged_in(url: str) -> bool:
    return ("threads.com" in url or "threads.net" in url) and not any(
        k in url for k in ("/login", "challenge", "checkpoint", "two_factor", "accounts/")
    )


def _parse(item: dict, handle: str):
    post = item.get("post") or {}
    if not post:
        return None
    user = (post.get("user") or {}).get("username", "")
    if user.lower() != handle.lower():
        return None
    info = post.get("text_post_app_info") or {}
    share = info.get("share_info") or {}
    replies = info.get("direct_reply_count") or 0
    if not replies:
        m = re.match(r"([\d,]+)", item.get("view_replies_cta_string") or "")
        if m:
            replies = int(m.group(1).replace(",", ""))
    code = post.get("code", "")
    return make_post(
        "threads",
        code or post.get("pk", ""),  # the code is also the end of the post URL
        post.get("taken_at", 0),
        (post.get("caption") or {}).get("text", ""),
        f"https://www.threads.com/@{user}/post/{code}" if code else "",
        likes=post.get("like_count", 0),
        replies=replies,
        reposts=(share.get("reposted_post_count") or info.get("repost_count") or 0),
    )


def _collect(data, handle, posts):
    new = 0
    for items in find_key(data, "thread_items"):
        if not isinstance(items, list):
            continue
        for item in items:
            p = _parse(item, handle)
            if p and p["id"] and p["id"] not in posts:
                posts[p["id"]] = p
                new += 1
    return new


def scrape(page, handle: str, since_ts: int = 0) -> list[dict]:
    from .common import wait_for_login

    handle = handle.lstrip("@")
    page.goto("https://www.threads.com/login", wait_until="commit")
    page.wait_for_timeout(4000)
    if not wait_for_login(page, _logged_in, "Threads"):
        return []

    posts: dict[str, dict] = {}
    buffer: list = []

    def on_response(resp):
        try:
            if not any(k in resp.url for k in ("graphql", "api/v1", "text_feed")):
                return
            body = resp.text()
            if "thread_items" in body:
                buffer.append(json.loads(body))
        except Exception:
            pass

    page.on("response", on_response)
    page.goto(f"https://www.threads.com/@{handle}", wait_until="domcontentloaded")
    page.wait_for_timeout(5000)

    # Posts embedded in the first page load
    for raw in page.evaluate("""() => [...document.querySelectorAll('script[type="application/json"][data-sjs]')]
        .map(s => s.textContent || '').filter(t => t.includes('thread_items'))"""):
        try:
            _collect(json.loads(raw), handle, posts)
        except Exception:
            pass
    print(f"First load: {len(posts)} posts")

    empty = 0
    for n in range(1, MAX_SCROLLS + 1):
        new = 0
        while buffer:
            new += _collect(buffer.pop(0), handle, posts)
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
        if empty and empty % 5 == 0:  # nudge lazy loading
            page.evaluate("window.scrollBy(0, -window.innerHeight * 3)")
            page.wait_for_timeout(1500)
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        page.wait_for_timeout(min(2000 + empty * 400, 5000))

    page.remove_listener("response", on_response)
    while buffer:
        _collect(buffer.pop(0), handle, posts)
    return list(posts.values())
