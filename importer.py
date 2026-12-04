"""Load posts from a CSV or Excel file you already have.

Works with this tool's own CSVs, LinkedIn's data export (Shares.csv), and
most spreadsheets with a date column and a text column.
"""

import csv
import hashlib
import re
from datetime import datetime, timezone
from pathlib import Path

from scrapers.common import make_post

ALIASES = {
    "date": ["date", "posted", "posted_at", "created_at", "timestamp"],
    "text": ["text", "post text", "post_text", "text snippet", "sharecommentary", "content", "caption", "full_text"],
    "url": ["url", "post_url", "sharelink", "link", "permalink"],
    "likes": ["likes", "reactions", "favorite_count", "like_count"],
    "replies": ["replies", "comments", "reply_count"],
    "reposts": ["reposts", "shares", "retweets", "retweet_count"],
}


def _rows(path: Path):
    if path.suffix.lower() in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook
        ws = load_workbook(path, read_only=True).worksheets[0]
        rows = list(ws.iter_rows(values_only=True))
        head = [str(h or "").strip() for h in rows[0]]
        for r in rows[1:]:
            yield dict(zip(head, r))
    else:
        with open(path, newline="", encoding="utf-8-sig") as f:
            yield from csv.DictReader(f)


def _pick(row, field):
    lower = {str(k).strip().lower(): v for k, v in row.items() if k}
    for a in ALIASES[field]:
        if a in lower and lower[a] not in (None, ""):
            return lower[a]
    return None


def _ts(value):
    if isinstance(value, datetime):
        dt = value
    else:
        s = re.sub(r"\s*UTC$", "", str(value).strip())
        dt = None
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d", "%Y-%m-%dT%H:%M:%S%z",
                    "%Y-%m-%dT%H:%M:%S.%f%z", "%a %b %d %H:%M:%S %z %Y", "%d/%m/%Y", "%m/%d/%Y"):
            try:
                dt = datetime.strptime(s, fmt)
                break
            except ValueError:
                continue
        if dt is None:
            return 0
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def _int(v):
    try:
        return int(float(str(v).replace(",", "")))
    except (TypeError, ValueError):
        return 0


def import_file(platform: str, path: str) -> list[dict]:
    path = Path(path).expanduser()
    posts, skipped = [], 0
    for row in _rows(path):
        ts = _ts(_pick(row, "date") or "")
        text = str(_pick(row, "text") or "")
        url = str(_pick(row, "url") or "")
        if not ts or not (text or url):
            skipped += 1
            continue
        pid = re.split(r"%3A|:", url.rstrip("/").split("/")[-1])[-1] if url else hashlib.sha1(f"{ts}{text}".encode()).hexdigest()[:16]
        posts.append(make_post(platform, pid, ts, text, url,
                               _int(_pick(row, "likes")), _int(_pick(row, "replies")), _int(_pick(row, "reposts"))))
    print(f"Read {len(posts)} posts from {path.name}" + (f" (skipped {skipped} rows without a date)" if skipped else ""))
    return posts
