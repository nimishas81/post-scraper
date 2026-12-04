#!/usr/bin/env python3
"""post-scraper: save your own posts from Threads, LinkedIn or X.

  python3 scrape.py threads  --handle yourname
  python3 scrape.py linkedin --handle your-profile-slug
  python3 scrape.py x        --handle yourname
  python3 scrape.py import linkedin ~/Downloads/Shares.csv
"""

import argparse
import sys
from datetime import datetime, timezone

PLATFORMS = ["threads", "linkedin", "x"]


def scrape(platform, handle, since_year):
    from playwright.sync_api import sync_playwright

    from scrapers import linkedin, threads, x
    from scrapers.common import open_browser, save_posts

    mod = {"threads": threads, "linkedin": linkedin, "x": x}[platform]
    since = int(datetime(since_year, 1, 1, tzinfo=timezone.utc).timestamp()) if since_year else 0
    with sync_playwright() as pw:
        ctx, page = open_browser(pw, platform)
        try:
            posts = mod.scrape(page, handle, since_ts=since)
        finally:
            ctx.close()
    if not posts:
        sys.exit("No posts collected. Check the handle, and that you finished logging in.")
    save_posts(platform, posts)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "import":
        ap = argparse.ArgumentParser(prog="scrape.py import",
                                     description="Load posts from a CSV or Excel file you already have.")
        ap.add_argument("platform", choices=PLATFORMS)
        ap.add_argument("file")
        a = ap.parse_args(sys.argv[2:])
        from importer import import_file
        from scrapers.common import save_posts
        save_posts(a.platform, import_file(a.platform, a.file))
        return

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("platform", choices=PLATFORMS)
    ap.add_argument("--handle", required=True,
                    help="your username (Threads/X) or profile slug from linkedin.com/in/<slug>")
    ap.add_argument("--since", type=int, metavar="YEAR", help="stop once posts are older than this year")
    a = ap.parse_args()
    scrape(a.platform, a.handle, a.since)


if __name__ == "__main__":
    main()
