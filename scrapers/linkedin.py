"""LinkedIn: scroll your activity feed and read each post card.

LinkedIn's activity feed stops loading after roughly 200-250 posts. For a
longer history, request your data export (Settings > Data privacy > Get a
copy of your data) and load Shares.csv with `python yip.py import linkedin`.
"""

import time

from .common import make_post, wait_for_login

GIVE_UP_AFTER = 10  # rounds with nothing new

EXTRACT_JS = r"""() => {
  const num = s => {
    if (!s) return 0;
    const m = s.replace(/,/g, '').match(/(\d[\d.]*)\s*([KkMm]?)/);
    if (!m) return 0;
    let n = parseFloat(m[1]);
    if (/k/i.test(m[2])) n *= 1e3;
    if (/m/i.test(m[2])) n *= 1e6;
    return Math.round(n);
  };
  const out = [];
  const seen = new Set();
  const push = (id, text, reactions, comments, reposts) => {
    if (!/^\d+$/.test(id) || seen.has(id)) return;
    seen.add(id);
    out.push({
      id,
      ts: Number(BigInt(id) >> 22n) / 1000,  // LinkedIn IDs carry their own timestamp
      url: 'https://www.linkedin.com/feed/update/urn:li:activity:' + id + '/',
      text, reactions, comments, reposts,
    });
  };
  // Layout since late 2026: cards carry a componentkey "expanded...FeedType_...",
  // and only your own posts link to analytics/post-summary/urn:li:activity:<id>.
  for (const card of document.querySelectorAll('[componentkey^="expanded"][componentkey*="FeedType_"]')) {
    const a = card.querySelector('a[href*="/analytics/post-summary/urn:li:activity:"]');
    if (!a) continue;  // reposts and other people's posts have no analytics link
    const id = (a.getAttribute('href').match(/activity:(\d+)/) || [])[1] || '';
    const box = card.querySelector('[data-testid="expandable-text-box"]');
    const text = box ? box.innerText.replace(/\n?…\s*more\s*$/, '').trim() : '';
    const all = card.innerText.replace(/,/g, '');
    const count = re => { const m = all.match(re); return m ? num(m[1]) : 0; };
    push(id, text,
      count(/([\d.]+[KkMm]?)\s*reactions?\b/i),
      count(/([\d.]+[KkMm]?)\s*comments?\b/i),
      count(/([\d.]+[KkMm]?)\s*reposts?\b/i));
  }
  // Older layout: div[data-urn*="activity:"]
  for (const card of document.querySelectorAll('div[data-urn*="activity:"]')) {
    const urn = card.getAttribute('data-urn') || '';
    const id = urn.split(':').pop();
    const head = card.querySelector('[class*="update-components-header"]');
    if (head && /reposted this/i.test(head.textContent)) continue;
    let text = '';
    for (const sel of ['.update-components-text', '.feed-shared-update-v2__description', '.feed-shared-text']) {
      const el = card.querySelector(sel);
      if (el && el.innerText.trim()) { text = el.innerText.trim(); break; }
    }
    const reactEl = card.querySelector('.social-details-social-counts__reactions-count')
      || card.querySelector('[aria-label*="reaction" i]');
    const reactions = num(reactEl ? (reactEl.innerText || reactEl.getAttribute('aria-label')) : '');
    let comments = 0, reposts = 0;
    for (const b of card.querySelectorAll('button[aria-label], li.social-details-social-counts__item')) {
      const t = (b.getAttribute('aria-label') || b.innerText || '').toLowerCase();
      if (/comment/.test(t)) comments = Math.max(comments, num(t));
      else if (/repost/.test(t)) reposts = Math.max(reposts, num(t));
    }
    push(id, text, reactions, comments, reposts);
  }
  return out;
}"""

EXPAND_JS = """() => document.querySelectorAll(
  'button.feed-shared-inline-show-more-text__see-more-less-toggle, button[aria-label*="see more" i], [data-testid="expandable-text-button"]'
).forEach(b => {
  const t = (b.innerText || b.getAttribute('aria-label') || '').toLowerCase();
  if (/less/.test(t) && !/more/.test(t)) return;  // already expanded: don't collapse it
  try { b.click(); } catch (e) {}
})"""


def _logged_in(url: str) -> bool:
    return "linkedin.com" in url and not any(
        k in url for k in ("/login", "/authwall", "/checkpoint", "/uas/", "signup")
    ) and "/feed" in url


def scrape(page, handle: str, since_ts: int = 0) -> list[dict]:
    page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded")
    page.wait_for_timeout(3000)
    if not wait_for_login(page, _logged_in, "LinkedIn"):
        return []

    slug = handle.strip("/").split("/")[-1]
    posts: dict[str, dict] = {}
    for feed in ("shares", "all"):
        print(f"\nScrolling your {feed} feed...")
        try:
            page.goto(f"https://www.linkedin.com/in/{slug}/recent-activity/{feed}/",
                      wait_until="domcontentloaded")
        except Exception as e:  # LinkedIn sometimes redirects mid-load (ERR_ABORTED)
            print(f"  page load interrupted ({e.__class__.__name__}); carrying on")
        page.wait_for_timeout(4000)
        empty, rnd = 0, 0
        while empty < GIVE_UP_AFTER:
            rnd += 1
            try:
                page.evaluate(EXPAND_JS)
                cards = page.evaluate(EXTRACT_JS)
            except Exception as e:
                print(f"  browser closed ({e.__class__.__name__}); keeping what we have")
                return list(posts.values())
            new, old = 0, 0
            for c in cards:
                if since_ts and c["ts"] < since_ts:
                    old += 1
                    continue
                if c["id"] not in posts:
                    new += 1
                posts[c["id"]] = make_post("linkedin", c["id"], c["ts"], c["text"], c["url"],
                                           c["reactions"], c["comments"], c["reposts"])
            print(f"  round {rnd}: +{new} (total {len(posts)})")
            empty = 0 if new else empty + 1
            if old >= 5:
                print("  reached the start date")
                break
            if rnd % 2:
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            else:
                page.keyboard.press("End")
            time.sleep(3.5)
    return list(posts.values())
