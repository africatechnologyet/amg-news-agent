"""Fetch images and videos from the RSS feeds / article pages in sources.json, for the editor to review.

  python3 source_ingest.py                      # every source in sources.json
  python3 source_ingest.py --source africa_feed --no-videos --max-seconds 120

Writes build/sources/<id>/images, build/sources/<id>/videos and build/sources/manifest.json. Reruns keep files already there.
sources.json: a list of {"id", "url" (RSS/Atom feed, or one article page) and/or "pages": [article URLs]}, optional
  max_articles (10), max_images_per_page (6), max_videos_per_page (2),
  "credit" (default: the site's name), "reuse": "allowed" only if AMG owns the footage, has written permission, or the licence permits reuse.
Any news outlet, agency or public Telegram channel can be a source. Telegram: "url": "https://t.me/<channel>" (newest posts) or a post
  "https://t.me/<channel>/<number>" under "pages".
Every manifest item has an "edition" object that can be pasted into a story: {"photo": {"file": …, "credit": …}} or {"video": …}.
RIGHTS (AGENT.md, Media sources and rights): being fetched is not a permission. Items are marked "needs_permission" unless the source
says "reuse": "allowed" or it is an outlet on AMG's permission register (permissions.json, editor 30 Dec 2026); that is a warning before publishing (bin/rights_check.py), never a block. The original URLs and the creator,
caption, copyright and licence link the page states are kept as found. Nothing here is added to an edition automatically."""
import argparse, datetime, hashlib, json, os, re, shutil, subprocess, sys, time, warnings
from rights import permitted  # AMG's outlet permission register (permissions.json)
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlparse
warnings.filterwarnings("ignore", message=".*OpenSSL.*")  # macOS system Python is built with LibreSSL
try:
    import requests
    from bs4 import BeautifulSoup
except ImportError as e:
    sys.exit(f"source_ingest: {e}. Run: python3 -m pip install --user requests beautifulsoup4 yt-dlp")
try: import cv2  # installed by setup.sh; without it image sizes are not checked
except ImportError: cv2 = None

import tg

HERE = os.path.dirname(os.path.abspath(__file__))
UA = {"User-Agent": "Mozilla/5.0 (compatible; rss-media-fetcher/1.0)"}
MAX_PAGE, MAX_IMAGE, MIN_IMAGE, MIN_WIDTH = 10_000_000, 20_000_000, 8_000, 400
JUNK = re.compile(r"(?<![a-z])(logos?|icons?|avatar|sprite|pixel|badge|banner|placeholder|gravatar|emoji)(?![a-z])|\.svg|\.gif", re.I)
VIDEO_EXT = re.compile(r"\.(mp4|webm|mov|m4v|m3u8)$", re.I)
EMBED = re.compile(r"(youtube(-nocookie)?\.com/embed/|player\.vimeo\.com/video/|dailymotion\.com/embed/|geo\.dailymotion\.com/player|"
                   r"facebook\.com/plugins/video)", re.I)
TELEGRAM = re.compile(r"https?://(?:www\.)?(?:t|telegram)\.me/(?:s/)?([A-Za-z]\w{3,})(?:/(\d+))?/?(?:[?#].*)?$")  # a public channel, or one post
CREATOR = re.compile(r"\[\s*(?:(?:file(?: photo)?|photo|image|video|source)\s*:)?\s*([^\[\]]*?/[^\[\]]+?)\s*\]\s*$|"  # "… [File: Name/AFP]"
                     r"(?:^|[.!?|\[(–—-]\s*)(?:photo(?:graph)?|image|picture|video|credit|source|ፎቶ|ምስል)\s*(?:credit)?\s*(?::|፡|፦|\bby\s)\s*([^\[\]()|]{2,80}?)\s*[\])]?\s*$", re.I)

def web_url(u, base=""):
    """Absolute http(s) URL, or None for anything else (data:, file: …)."""
    try:
        u = urljoin(base, (u or "").strip()); p = urlparse(u)
        return u if p.scheme in ("http", "https") and p.hostname else None
    except ValueError: return None

def get(url, limit, tries=3):
    """GET with a size limit and retry on busy servers. Returns (bytes, final URL)."""
    for k in range(tries):
        try:
            with requests.get(url, headers=UA, timeout=(10, 30), stream=True) as r:
                if r.status_code in (429, 500, 502, 503, 504) and k < tries - 1:
                    time.sleep(3 * (k + 1)); continue
                r.raise_for_status(); buf = bytearray()
                for part in r.iter_content(65536):
                    buf += part
                    if len(buf) > limit: raise ValueError(f"larger than {limit // 1_000_000} MB")
                return bytes(buf), r.url
        except (requests.ConnectionError, requests.Timeout):
            if k == tries - 1: raise
            time.sleep(2 * (k + 1))

def parse_feed(data, base):
    """RSS/Atom -> [{url, title, published, images, videos}]; None if the data is not a feed."""
    if b"<!ENTITY" in data: return None  # no entity expansion from outside files
    try: root = ET.fromstring(data.strip())
    except ET.ParseError: return None
    name = lambda e: e.tag.rsplit("}", 1)[-1].lower() if isinstance(e.tag, str) else ""
    if name(root) not in ("rss", "feed", "rdf"): return None
    out = []
    for it in (e for e in root.iter() if name(e) in ("item", "entry")):
        a = {"url": None, "title": "", "published": "", "images": [], "videos": []}
        for e in it.iter():
            n, txt = name(e), (e.text or "").strip()
            media = "search.yahoo.com/mrss" in str(e.tag)
            if n == "link" and not media:
                href, rel = e.get("href"), e.get("rel", "alternate")
                if rel == "alternate" and not a["url"]: a["url"] = web_url(href or txt, base)
            elif n == "title" and not media: a["title"] = a["title"] or txt
            elif media and n == "credit": a["creator"] = a.get("creator") or txt
            elif n == "copyright" or (n == "rights" and txt): a["copyright"] = a.get("copyright") or txt
            elif n == "creator": a["article_author"] = a.get("article_author") or txt  # dc:creator = who wrote the article
            elif n in ("pubdate", "published", "updated", "date"): a["published"] = a["published"] or txt
            if n == "enclosure" or (media and n in ("content", "thumbnail")) or (n == "link" and e.get("rel") == "enclosure"):
                u = web_url(e.get("url") or e.get("href"), base); kind = (e.get("type") or e.get("medium") or "").lower()
                if not u: continue
                if kind.startswith("video") or VIDEO_EXT.search(urlparse(u).path): a["videos"].append(u)
                elif not kind.startswith(("audio", "application")): a["images"].append(u)
            elif n in ("description", "encoded", "content", "summary") and "<" in txt:
                im, vi, _ = parse_page(txt, a["url"] or base); a["images"] += im; a["videos"] += vi
        if a["url"] or a["images"] or a["videos"]: out.append(a)
    return out

def parse_page(markup, base):
    """Article HTML -> (image URLs, video URLs, title), the page's lead picture first."""
    s = BeautifulSoup(markup, "html.parser"); images, videos = [], []
    meta = lambda *names: [m.get("content") for m in s.find_all("meta") if (m.get("property") or m.get("name") or "").lower() in names]
    images += meta("og:image", "og:image:url", "og:image:secure_url", "twitter:image")
    videos += [u for u in meta("og:video", "og:video:url", "og:video:secure_url")
               if u and (EMBED.search(u) or VIDEO_EXT.search(urlparse(u).path))]
    title = (meta("og:title") or [s.title.get_text(strip=True) if s.title else ""])[0] or ""
    body = s.find("article") or s.find("main") or s
    for im in body.find_all("img"):
        try:
            if 0 < int(im.get("width") or 0) < MIN_WIDTH and not im.get("srcset"): continue
        except ValueError: pass
        sets = re.findall(r"(\S+)\s+(\d+(?:\.\d+)?)[wx](?:\s*,|\s*$)", im.get("srcset") or im.get("data-srcset") or "")
        images.append(max(sets, key=lambda x: float(x[1]))[0] if sets else im.get("data-src") or im.get("data-lazy-src") or im.get("src"))
    for v in body.find_all("video"):  # first playable file of each player
        videos.append(next((x.get("src") for x in [v] + v.find_all("source") if x.get("src")), None))
    for f in body.find_all("iframe"):
        u = f.get("src") or f.get("data-src") or ""
        if EMBED.search(u): videos.append(u)
    clean = lambda us: list(dict.fromkeys(u for u in (web_url(x, base) for x in us if x) if u))
    return [u for u in clean(images) if not JUNK.search(urlparse(u).path)], clean(videos), title

file_name = lambda u: urlparse(u or "").path.rsplit("/", 1)[-1]
def page_facts(markup, base=""):
    """What an article page itself states: ({article_author, copyright, page_license_url}, {picture file name: its caption})."""
    s = BeautifulSoup(markup, "html.parser")
    meta = lambda *names: next((m["content"].strip() for m in s.find_all("meta") if (m.get("name") or m.get("property") or "").lower() in names and m.get("content")), "")
    lic = s.find(["a", "link"], rel="license"); caps = {}
    for f in s.find_all("figure"):
        c = f.find("figcaption"); text = c.get_text(" ", strip=True) if c else ""
        for im in f.find_all("img") if text else []:
            for u in [im.get("src"), im.get("data-src")] + (im.get("srcset") or "").replace(",", " ").split():
                if file_name(u): caps[file_name(u)] = text if caps.get(file_name(u), text) == text else ""  # one name, two captions: unclear, so none
    return {"article_author": meta("author", "article:author"), "copyright": meta("copyright", "dc.rights", "dcterms.rights"), "page_license_url": web_url(lic.get("href"), base) or "" if lic and lic.get("href") else ""}, caps

def creator_in(caption):
    """The photographer/agency named at the end of a caption, e.g. "… [File: Name/AFP]" or "… Photo: Name"; "" if none is stated."""
    m = CREATOR.search(caption or ""); who = (m[1] or m[2]).strip() if m else ""
    return who if re.search(r"[A-Z]|[^\W\d_a-z]", who) else ""  # a name, not "he/she" or "2024/25"

def telegram_posts(url):
    """Posts with pictures or clips of a public channel (newest first), or the one post the link names, in parse_feed's form."""
    ch, pid = TELEGRAM.match(url).groups()
    data, _ = get(f"https://t.me/s/{ch}" + (f"?before={int(pid) + 1}" if pid else ""), MAX_PAGE)
    posts = [p for p in tg.parse(data.decode("utf-8", "replace")) if (p["images"] or p["videos"]) and (not pid or p["post"].split("/")[-1] == pid)]
    if b"tgme_widget_message" not in data: raise ValueError("no public Telegram posts at this address")
    if pid and not posts: raise ValueError("Telegram post not found, or it has no photo or video")
    # Telegram's file links change on every visit: files are named after the post, so a rerun finds them again
    return [{"url": "https://t.me/" + p["post"], "title": tg.headline(p["text"]), "published": p["time"].isoformat(), "images": p["images"], "videos": p["videos"],
             "names": {u: f"{p['post']} {k} {n}" for k in ("images", "videos") for n, u in enumerate(p[k])}, "telegram": f"@{ch}",
             **({"forwarded_from": p["forwarded_from"]} if p["forwarded_from"] else {})} for p in reversed(posts)]

def image_ext(d):
    """Extension from the file's own first bytes; only types photos.py / OpenCV can open."""
    return ".jpg" if d[:3] == b"\xff\xd8\xff" else ".png" if d[:8] == b"\x89PNG\r\n\x1a\n" else ".webp" if d[:4] == b"RIFF" and d[8:12] == b"WEBP" else None

def existing(folder, key):
    return next((os.path.join(folder, f) for f in sorted(os.listdir(folder)) if re.fullmatch(key + r"\.(jpg|png|webp|mp4|webm|mov|m4v|mkv)", f)), None)

def save_image(url, folder, name=None):
    key = hashlib.sha1((name or url).encode()).hexdigest()[:16]; path = existing(folder, key)
    if not path:
        data, _ = get(url, MAX_IMAGE); ext = image_ext(data)
        if not ext or len(data) < MIN_IMAGE: raise ValueError("not a usable JPEG/PNG/WebP picture")
        path = os.path.join(folder, key + ext)
        with open(path, "wb") as f: f.write(data)
    size = {}
    if cv2 is not None:
        im = cv2.imread(path)
        if im is None or im.shape[1] < MIN_WIDTH: os.remove(path); raise ValueError("unreadable or too small")
        size = {"width": im.shape[1], "height": im.shape[0]}
    return path, size

def ytdlp():
    """yt-dlp commands to try in order: the pip module (starts fast), then the standalone app (slow to start on macOS, often newer)."""
    import importlib.util
    exe = shutil.which("yt-dlp")
    return ([[sys.executable, "-W", "ignore", "-m", "yt_dlp"]] if importlib.util.find_spec("yt_dlp") else []) + ([[exe]] if exe else [])

def save_video(url, folder, deadline, referer, name=None):
    key = hashlib.sha1((name or url).encode()).hexdigest()[:16]; path = existing(folder, key)
    if path: return path, {}
    args = ["--ignore-config", "--no-playlist", "--no-progress", "--no-warnings", "--max-filesize", "200M", "--socket-timeout", "20",
            "--retries", "2", "--match-filters", "!is_live", "-f", "bv*[height<=?720]+ba/b[height<=?720]/b", "--merge-output-format", "mp4",
            "-o", os.path.join(folder, key + ".%(ext)s")] + (["--referer", referer] if referer else []) + ["--", url]
    why = "yt-dlp is not installed"
    for tool in ytdlp():
        left = min(180, deadline - time.monotonic())
        if left < 5: break
        try: r = subprocess.run(tool + args, capture_output=True, text=True, timeout=left)
        except subprocess.TimeoutExpired: why = f"yt-dlp stopped after {int(left)} s"; continue
        path = existing(folder, key)
        if path and not r.returncode: return path, {}
        why = ((r.stderr.strip() or r.stdout.strip()).splitlines() or ["yt-dlp saved no file"])[-1][:300]
    raise RuntimeError(why)

def ingest(src, out, opts, deadline):
    sid = src["id"]; base = os.path.join(out, sid); items, errors, seen = [], [], set()
    dirs = {"image": os.path.join(base, "images"), "video": os.path.join(base, "videos")}
    for d in dirs.values(): os.makedirs(d, exist_ok=True)
    late = lambda: time.monotonic() > deadline
    def fail(url, e): errors.append({"url": url, "error": str(e)[:300]})
    articles, n_read = [], 0
    if src.get("url"):
        try:
            if TELEGRAM.match(src["url"]): feed = telegram_posts(src["url"])
            else: data, final = get(src["url"], MAX_PAGE); feed = parse_feed(data, final)
            if feed is None:
                if re.search(rb"<(html|!doctype html)", data[:2000], re.I): feed = [{"url": src["url"]}]
                else: raise ValueError("neither an RSS/Atom feed nor an HTML page")
            articles += feed[:src.get("max_articles", 10)]
        except Exception as e: fail(src["url"], e)
    for u in src.get("pages", []):
        try: articles += telegram_posts(u) if TELEGRAM.match(u) else [{"url": u}]
        except Exception as e: fail(u, e)
    for a in articles:
        if late(): fail(a.get("url"), "time limit reached, article skipped"); break
        images, videos, title, url = list(a.get("images", [])), list(a.get("videos", [])), a.get("title", ""), a.get("url"); page, caps = {}, {}
        if url and not a.get("telegram"):
            try:
                data, final = get(url, MAX_PAGE); im, vi, t = parse_page(data, final)
                images, videos, title = im + images, vi + videos, title or t; n_read += 1; page, caps = page_facts(data, final)
            except Exception as e: fail(url, e)
        else: n_read += 1
        for kind, urls, cap in (("image", images, src.get("max_images_per_page", 6)), ("video", videos, src.get("max_videos_per_page", 2))):
            if kind == "video" and opts.no_videos: continue
            done = 0
            for u in list(dict.fromkeys(urls))[:cap * 3]:  # a few spares for broken links
                if done >= cap or late(): break
                if u in seen: continue
                seen.add(u)
                try:
                    if kind == "image": path, extra = save_image(u, dirs[kind], a.get("names", {}).get(u))
                    else: path, extra = save_video(u, dirs[kind], deadline, url, a.get("names", {}).get(u))
                except Exception as e: fail(u, e); continue
                with open(path, "rb") as f: digest = hashlib.sha256(f.read()).hexdigest()
                done += 1
                rel = os.path.relpath(path, HERE) if os.path.abspath(path).startswith(HERE + os.sep) else os.path.abspath(path)
                caption = caps.get(file_name(u), "") if kind == "image" else ""
                facts = {"creator": creator_in(caption) or (a.get("creator", "") if u in a.get("images", []) + a.get("videos", []) else ""), "caption": caption, "article_author": a.get("article_author") or page.get("article_author"),
                         "copyright": a.get("copyright") or page.get("copyright"), "page_license_url": page.get("page_license_url"), "forwarded_from": a.get("forwarded_from")}
                facts = {k: v for k, v in facts.items() if v}  # only what the source states
                same = next((x for x in items if x["sha256"] == digest), None)
                if same:  # same picture under another address: keep what this one adds
                    for k, v in facts.items(): same.setdefault(k, v)
                    continue
                credit = src.get("credit") or (f"Telegram {a['telegram']}" if a.get("telegram") else urlparse(url or u).hostname)
                who = facts.get("creator") or facts.get("forwarded_from")
                if who and who not in credit: credit = f"{who} · {credit}"
                items.append({"source_id": sid, "type": kind, "file": rel, "media_url": u, "article_url": url, "article_title": title,
                              "published": a.get("published", ""), "bytes": os.path.getsize(path), "sha256": digest, **extra, **facts,
                              "reuse": src.get("reuse") or ("allowed" if permitted(url, u, src.get("url"), credit) else "needs_permission"),
                              **({"permission": permitted(url, u, src.get("url"), credit)["id"]} if not src.get("reuse") and permitted(url, u, src.get("url"), credit) else {}),
                              "edition": {"photo" if kind == "image" else "video": {"file": rel, "credit": credit}}})
        time.sleep(0.3)  # be polite to the site
    return {"id": sid, "url": src.get("url"), "articles_read": n_read, "errors": errors}, items

def load_sources(path, only):
    with open(path, encoding="utf-8") as f: srcs = json.load(f)
    if not isinstance(srcs, list) or not srcs: raise ValueError("must be a non-empty list of sources")
    ids = set()
    for s in srcs:
        sid = s.get("id") if isinstance(s, dict) else None
        if not isinstance(sid, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", sid): raise ValueError(f"bad source id {sid!r} (letters, digits, _ and -)")
        if sid in ids: raise ValueError(f"source id {sid!r} is used twice")
        ids.add(sid); urls = ([s["url"]] if s.get("url") else []) + s.get("pages", [])
        if not urls or not all(web_url(u) for u in urls): raise ValueError(f"{sid}: needs http(s) 'url' and/or 'pages'")
        for k in ("max_articles", "max_images_per_page", "max_videos_per_page"):
            if not isinstance(s.get(k, 0), int) or s.get(k, 0) < 0: raise ValueError(f"{sid}: {k} must be a whole number, 0 or more")
        if s.get("reuse") not in (None, "allowed", "needs_permission", "unknown"): raise ValueError(f"{sid}: reuse must be 'allowed', 'needs_permission' or 'unknown'")
    if set(only) - ids: raise ValueError(f"unknown source {sorted(set(only) - ids)}")
    return [s for s in srcs if not only or s["id"] in only], ids

def main():
    ap = argparse.ArgumentParser(description="Fetch source images/videos into build/sources/")
    ap.add_argument("--config", default=os.path.join(HERE, "sources.json")); ap.add_argument("--out", default=os.path.join(HERE, "build", "sources"))
    ap.add_argument("--source", action="append", default=[], metavar="ID", help="only this source (repeatable)")
    ap.add_argument("--no-videos", action="store_true"); ap.add_argument("--max-seconds", type=int, default=540, help="stop starting downloads after this")
    o = ap.parse_args()
    try: srcs, known = load_sources(o.config, o.source)
    except (OSError, ValueError) as e: sys.exit(f"source_ingest: {o.config}: {e}")
    os.makedirs(o.out, exist_ok=True); deadline = time.monotonic() + o.max_seconds
    with ThreadPoolExecutor(4) as ex: results = list(ex.map(lambda s: ingest(s, o.out, o, deadline), srcs))
    man = os.path.join(o.out, "manifest.json"); old = {"sources": [], "items": []}
    try:
        with open(man, encoding="utf-8") as f: old = json.load(f)
    except (OSError, ValueError): pass
    reports = [r for r, _ in results]; items = [i for _, its in results for i in its]
    ran, have = {r["id"] for r in reports}, {i["file"] for i in items}
    reuse = {s["id"]: s.get("reuse") for s in srcs}   # None: the outlet register (permissions.json) or needs_permission decides
    # keep what earlier runs fetched while its file is still there, with the source's current rights setting
    for i in old["items"]:
        if i["source_id"] in known and i["file"] not in have and os.path.exists(os.path.join(HERE, i["file"])):
            ok = permitted(i.get("article_url"), i.get("media_url"), (i.get("edition", {}).get("photo") or i.get("edition", {}).get("video") or {}).get("credit"))
            i["reuse"] = reuse.get(i["source_id"]) or ("allowed" if ok else i.get("reuse", "needs_permission")); items.append(i)
    reports += [r for r in old["sources"] if r["id"] in known - ran]
    with open(man + ".tmp", "w", encoding="utf-8") as f:
        json.dump({"generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "sources": reports, "items": items},
                  f, ensure_ascii=False, indent=1)
    os.replace(man + ".tmp", man)
    for r, its in results:
        n = sum(i["type"] == "image" for i in its)
        print(f"{r['id']}: {r['articles_read']} articles, {n} images, {len(its) - n} videos, {len(r['errors'])} errors")
        for e in r["errors"][:5]: print(f"  WARNING: {e['url']}: {e['error']}")
    print("manifest:", man)
    return 0 if any(r["articles_read"] for r, _ in results) else 1

if __name__ == "__main__": sys.exit(main())
