#!/usr/bin/env python3
"""Free news-post reader: public Telegram channels of Ethiopian outlets (they mirror their Facebook pages).

usage: python3 tg.py START_ISO [END_ISO]      e.g. python3 tg.py 2026-12-16T03:00:00Z
       python3 tg.py --post tikvahethiopia/110453 [more/ids …]    full text of chosen posts
Default output is compact to save tokens: one line per post (time EAT, link, headline ≤120 chars, article link);
promos/ads are skipped. Open the full text only of posts that may become stories (--post).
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
        fwd = re.search(r'class="tgme_widget_message_forwarded_from_name[^>]*>(.*?)</(?:a|span)>', blk, re.S)
        out.append({"post": m.group(1), "time": dt.datetime.fromisoformat(t.group(1)), "text": text, "links": links,
                    "images": [html.unescape(u) for u in re.findall(r"class=\"tgme_widget_message_photo_wrap[^>]*?background-image:url\('([^']+)'\)", blk)],
                    "videos": [html.unescape(u) for u in re.findall(r'<video[^>]*?\ssrc="([^"]+)"', blk)],
                    "forwarded_from": html.unescape(re.sub(r"<[^>]+>", "", fwd.group(1))).strip() if fwd else ""})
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

AD = re.compile(r"subscribe|download for|ow\.ly|early access|today's paper|money market platform|በገበያ ላይ", re.I)
def headline(text):
    """First line / sentence of a post (Fana-style posts put the headline before 'አዲስ አበባ፣ <date> (ኤፍ ኤም ሲ)')."""
    parts = [x.strip(" #") for x in re.split(r"\n|\s{2,}|አዲስ አበባ፣", text.strip(), maxsplit=3) if x.strip(" #")]
    h = parts[0] if parts else ""
    if len(h) < 40 and len(parts) > 1: h += " — " + parts[1]  # short tag-style first lines ("Mekelle 📍") need the next line
    return h[:140] + ("…" if len(h) > 140 else "")

def full_post(ref):
    ch, pid = ref.split("/")[-2:]
    page = urllib.request.urlopen(urllib.request.Request(f"https://t.me/s/{ch}?before={int(pid) + 1}", headers=UA), timeout=30).read().decode("utf-8", "replace")
    for p in parse(page):
        if p["post"].split("/")[-1] == pid: return p
    return None

if __name__ == "__main__":
    if sys.argv[1] == "--post":
        for ref in sys.argv[2:]:
            p = full_post(ref)
            print(f"### https://t.me/{ref}\n" + (f"{p['time'].astimezone(EAT):%d %b %H:%M} EAT\n{p['text']}\n" + "\n".join(p["links"] + [f"media: {len(p['images'])} photos, {len(p['videos'])} videos (fetch with source_ingest.py)"] * bool(p["images"] or p["videos"])) if p else "not found") + "\n")
        sys.exit()
    z = lambda s: dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    start = z(sys.argv[1]); end = z(sys.argv[2]) if len(sys.argv) > 2 else dt.datetime.now(dt.timezone.utc)
    for ch, name in CHANNELS.items():
        try: posts = channel_posts(ch, start, end)
        except Exception as e: print(f"## {name}: FAILED {e}"); continue
        posts = [p for p in posts if not AD.search(p["text"])]
        print(f"## {name} (@{ch}): {len(posts)}")
        for p in sorted(posts, key=lambda p: p["time"], reverse=True):
            print(f"{p['time'].astimezone(EAT):%H:%M} t.me/{p['post']} | {headline(p['text'])}" + (f" | {p['links'][0]}" if p["links"] else ""))
