"""Shared helpers: the browser, login waits, and the post store."""

import csv
import json
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
PROFILE_DIR = ROOT / ".browser"

FIELDS = ["platform", "id", "date", "ts", "text", "url", "likes", "replies", "reposts"]


# ── browser ──────────────────────────────────────────────────────────────────

def open_browser(pw, platform: str):
    """A visible Chromium with a saved profile per platform.

    You log in by hand the first time; the profile in .browser/<platform>
    keeps you logged in on later runs. Your password is never stored here.
    """
    ctx = pw.chromium.launch_persistent_context(
        user_data_dir=str(PROFILE_DIR / platform),
        headless=False,
        viewport={"width": 1280, "height": 900},
        args=["--disable-blink-features=AutomationControlled"],
    )
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    return ctx, page


def wait_for_login(page, is_logged_in, site: str, timeout_s: int = 300) -> bool:
    """Poll until is_logged_in(url) is true, giving the person time to log in."""
    if is_logged_in(page.url):
        return True
    print(f"\n>> Log in to {site} in the browser window that just opened.")
    print(f">> Waiting up to {timeout_s // 60} minutes (CAPTCHA / 2FA are fine)...\n")
    waited = 0
    while waited < timeout_s:
        time.sleep(3)
        waited += 3
        try:
            if is_logged_in(page.url):
                print("Logged in.")
                return True
        except Exception:
            pass
    print(f"Timed out waiting for {site} login.")
    return False


# ── store ────────────────────────────────────────────────────────────────────

def _n(v):
    try:
        f = float(v or 0)
        return int(f) if f == f else 0  # NaN -> 0
    except (TypeError, ValueError):
        return 0


def make_post(platform, pid, ts, text, url, likes=0, replies=0, reposts=0) -> dict:
    dt = datetime.fromtimestamp(ts, tz=timezone.utc) if ts else None
    return {
        "platform": platform,
        "id": str(pid),
        "date": dt.strftime("%Y-%m-%d %H:%M") if dt else "",
        "ts": _n(ts),
        "text": (text or "").strip(),
        "url": url or "",
        "likes": _n(likes),
        "replies": _n(replies),
        "reposts": _n(reposts),
    }


def store_path(platform: str) -> Path:
    return DATA_DIR / f"{platform}.json"


def load_posts(platform: str) -> list[dict]:
    p = store_path(platform)
    return json.loads(p.read_text()) if p.exists() else []


def save_posts(platform: str, new_posts: list[dict]) -> Path:
    """Merge new posts into data/<platform>.json, with .csv and .xlsx copies.

    Posts from earlier runs are kept even if this run missed them (feeds
    don't always load everything); numbers are refreshed for posts seen again.
    """
    DATA_DIR.mkdir(exist_ok=True)
    merged = {p["id"]: p for p in load_posts(platform)}
    before = len(merged)
    for p in new_posts:
        old = merged.get(p["id"])
        if old and not p["text"]:
            p["text"] = old["text"]
        merged[p["id"]] = p
    posts = sorted(merged.values(), key=lambda p: p["ts"], reverse=True)

    path = store_path(platform)
    path.write_text(json.dumps(posts, ensure_ascii=False, indent=1))
    with open(path.with_suffix(".csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(posts)

    _write_xlsx(path.with_suffix(".xlsx"), posts)

    added = len(posts) - before
    print(f"\nSaved {len(posts)} {platform} posts ({added} new) -> {path}")
    if posts:
        print(f"Range: {posts[-1]['date']} -> {posts[0]['date']}")
    return path


def _write_xlsx(path: Path, posts: list[dict]):
    """A spreadsheet copy: newest first, post text wrapped and readable."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "Posts"
    cols = [("Date (UTC)", "date", 18), ("Post", "text", 90), ("Likes", "likes", 8),
            ("Replies", "replies", 9), ("Reposts", "reposts", 9), ("URL", "url", 55)]
    for i, (title, _, width) in enumerate(cols, 1):
        c = ws.cell(1, i, title)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="000000")
        ws.column_dimensions[c.column_letter].width = width
    for r, p in enumerate(posts, 2):
        for i, (_, key, _) in enumerate(cols, 1):
            c = ws.cell(r, i, p[key])
            c.alignment = Alignment(vertical="top", wrap_text=(key == "text"))
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    wb.save(path)


def find_key(obj, key):
    """Every value stored under `key` anywhere in nested dicts/lists."""
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == key:
                out.append(v)
            out.extend(find_key(v, key))
    elif isinstance(obj, list):
        for v in obj:
            out.extend(find_key(v, key))
    return out
