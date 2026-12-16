#!/usr/bin/env python3
"""Free news-post reader: public Telegram channels of Ethiopian outlets (they mirror their Facebook pages).

usage: python3 tg.py START_ISO [END_ISO]      e.g. python3 tg.py 2026-12-16T03:00:00Z
Prints every post inside the window (UTC), newest first: channel, time (EAT), link, text.
No API key, no cost: reads https://t.me/s/<channel> pages and pages back with ?before=<id>.
"""
import sys, re, html, datetime as dt, urllib.request

# verified 16 Dec 2026 (title, subscribers, posting daily). Add a channel only after the same check.
CHANNELS = {
    "AddisstandardEng": "Addis Standard",
    "fanatelevision": "Fana Media Corporation (FMC) (lowest priority: use only for very critical news)",
    "thereporterethiopia": "The Reporter",
    "capitalethiopia": "Capital",
    "addisfortune": "Addis Fortune",
    "meseretmedia": "Meseret Media (meseretmedia.org)",
    "tikvahethiopia": "Tikvah-Ethiopia (editor: most trusted source)",
}
UA = {"User-Agent": "Mozilla/5.0 (AMG news desk)"}
EAT = dt.timezone(dt.timedelta(hours=3))

def parse(page):
    out = []
    for blk in page.split('class="tgme_widget_message_wrap')[1:]:
        m = re.search(r'data-post="([^"]+)"', blk); t = re.search(r'datetime="([^"]+)"', blk)
        if not (m and t): continue
        tx = re.search(r'class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', blk, re.S)
        text = html.unescape(re.sub(r"<br\s*/?>", "\n", tx.group(1)) if tx else "")
        text = re.sub(r"<[^>]+>", "", text).strip()
        links = [html.unescape(u) for u in re.findall(r'href="(https?://(?!t\.me)[^"]+)"', tx.group(1) if tx else "")]
        out.append({"post": m.group(1), "time": dt.datetime.fromisoformat(t.group(1)), "text": text, "links": links})
    return out

def channel_posts(ch, start, end, max_pages=6):
    url, got = f"https://t.me/s/{ch}", []
    for _ in range(max_pages):
        posts = parse(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30).read().decode("utf-8", "replace"))
        if not posts: break
        got += [p for p in posts if start <= p["time"] <= end]
        oldest = min(posts, key=lambda p: p["time"])
        if oldest["time"] < start: break
        url = f"https://t.me/s/{ch}?before={oldest['post'].split('/')[-1]}"
    return got

if __name__ == "__main__":
    z = lambda s: dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    start = z(sys.argv[1]); end = z(sys.argv[2]) if len(sys.argv) > 2 else dt.datetime.now(dt.timezone.utc)
    for ch, name in CHANNELS.items():
        try: posts = channel_posts(ch, start, end)
        except Exception as e: print(f"### {name} (@{ch}): FAILED {e}\n"); continue
        print(f"### {name} (@{ch}): {len(posts)} posts")
        for p in sorted(posts, key=lambda p: p["time"], reverse=True):
            first = p["text"].replace("\n", " ")[:300]
            print(f"- {p['time'].astimezone(EAT):%H:%M} EAT | https://t.me/{p['post']} | {first}" + (f" | {p['links'][0]}" if p["links"] else ""))
        print()
