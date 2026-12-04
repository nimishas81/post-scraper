# Post Scraper

Save your own posts from Threads, LinkedIn or X to a spreadsheet: date, full text,
likes, replies, reposts and a link to each post.

It runs on your own computer, in a browser window you log in to yourself. Your
posts and your login stay on your machine.

![A run in the terminal](docs/run.png)

![The saved spreadsheet](docs/spreadsheet.png)

The screenshots use a made-up account.

---

## How it works

1. `scrape.py` opens a browser window. Log in as you normally would (CAPTCHA and
   2FA are fine). You only do this the first time; the browser profile in
   `.browser/` keeps you signed in. Your password is never stored.
2. It goes to your profile and scrolls, reading each post as the page loads it.
3. Everything is saved to `data/<platform>.xlsx`, `.csv` and `.json`, newest first.
4. Run it again later and new posts are added. Posts saved earlier are kept even
   if a later scroll misses them, and their numbers are refreshed when seen again.

---

## Setup

You need Python 3.10+.

```bash
git clone https://github.com/nimishas81/post-scraper
cd post-scraper
pip install -r requirements.txt
python3 -m playwright install chromium
```

---

## Use

Run the line for the site you want. Each one works on its own, so you don't need
accounts on the others.

```bash
python3 scrape.py threads  --handle yourname
python3 scrape.py linkedin --handle your-profile-slug    # from linkedin.com/in/<slug>
python3 scrape.py x        --handle yourname
```

Add `--since 2026` to stop once it reaches posts older than 2026. It's faster
when you only want recent posts.

Already have your posts in a spreadsheet, or a platform's own data export? Load
it the same way, so everything ends up in one place:

```bash
python3 scrape.py import linkedin ~/Downloads/Shares.csv
python3 scrape.py import threads  my_posts.xlsx
```

It looks for a date column and a text column (plus URL, likes, replies and reposts
if they're there), so LinkedIn's data export and most spreadsheets work as they are.

---

## Limits

- **Threads** loads your full history. A long scroll sometimes skips a few posts;
  running it again fills them in.
- **LinkedIn** stops loading your activity feed after about 200–250 posts. For a
  longer history, request your data (Settings → Data privacy → Get a copy of your
  data) and `import` the `Shares.csv` file. Like and comment counts are read from
  the page and may be missing.
- **X** shows roughly your latest 800–3,200 posts on your profile. Retweets and
  replies to other people are left out; your own threads are kept. For older
  posts, download your archive. X support is the newest part of this tool, so
  please open an issue if it misses posts.
- Sites change their pages. If a scraper suddenly finds nothing, that's usually why.
- Use it on your own account. It reads only what you can already see when logged
  in, at a human pace, but scraping is against these sites' terms in general.

---

## Files

```
scrape.py             the command line
scrapers/threads.py   Threads: reads the post data the page loads as you scroll
scrapers/linkedin.py  LinkedIn: reads each post card on your activity feed
scrapers/x.py         X: reads the tweet data the page loads as you scroll
scrapers/common.py    browser, login wait, saving and merging posts
importer.py           CSV / Excel → posts
```

`data/` and `.browser/` are git-ignored.

---

## Licence

MIT. See [LICENSE](LICENSE).
