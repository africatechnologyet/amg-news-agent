"""Free stock footage and photos from every free source the agent can reach (editor, 20 Dec 2026).

Video sources (all free for commercial use; a credit is shown anyway, labelled "ምስል"):
  pixabay        Pixabay videos              needs PIXABAY_API_KEY (free)
  pexels         Pexels videos               needs PEXELS_API_KEY (free)
  coverr         Coverr videos               needs COVERR_API_KEY (free)
  mixkit         Mixkit free stock videos    no key (Mixkit free licence)
  commons_video  Wikimedia Commons videos    no key (CC0 / PD / CC BY / CC BY-SA only)
  nasa           NASA Image & Video Library  no key (public domain; Earth, space, climate)
  archive        Internet Archive films      no key (public domain / CC BY / CC BY-SA only; prefer "[trusted]")
  eu_av          EU Audiovisual Service      no key (free for news use, credit "© European Union")
Photo sources:
  pixabay_photo  Pixabay photos              needs PIXABAY_API_KEY
  pexels_photo   Pexels photos               needs PEXELS_API_KEY
  commons        Wikimedia Commons photos    no key (see photos.py)
  unsplash       Unsplash photos             needs UNSPLASH_ACCESS_KEY (free)
  flickr         Flickr photos (CC BY/BY-SA/CC0/PD only)  needs FLICKR_API_KEY (free)
  openverse      Openverse CC images (Flickr, museums …)  no key (rate-limited); OPENVERSE_TOKEN lifts the limit

In edition.json a story picks a candidate with  "video": {"<source>": "search words", "pick": n}
(or "id": <exact id> instead of pick — safer, the id printed by the preview).  Photos:
"photo": {"pixabay_photo": "search words", "pick": n} or {"commons_file": "File:…"}.

Preview before choosing (contact sheet of thumbnails, label = source:pick id):
  python3 stock.py "factory workers" OUTDIR                 # all video sources
  python3 stock.py "addis ababa skyline" OUTDIR --photo     # all photo sources
  python3 stock.py "rocket" OUTDIR --src nasa,mixkit        # chosen sources
LOOK at the sheet: the clip must fit the story and must not mislead (no foreign soldiers/flags for an Ethiopian
story, no identifiable people up close, nothing graphic). Conflict stories use no stock video at all."""
import json, os, re, sys, html, urllib.parse, urllib.request

UA = {"User-Agent": "AMG-news-agent/1.0 (https://github.com/africatechnologyet/amg-news-agent)"}
VIDEO_SOURCES = ("pixabay", "pexels", "coverr", "mixkit", "commons_video", "nasa", "archive", "eu_av")
PHOTO_SOURCES = ("pixabay_photo", "pexels_photo", "commons", "unsplash", "flickr", "openverse")
NAMES = {"unsplash": "Unsplash", "flickr": "Flickr", "openverse": "Openverse", "archive": "Internet Archive", "eu_av": "European Union", "pixabay": "Pixabay", "pexels": "Pexels", "coverr": "Coverr", "mixkit": "Mixkit", "commons_video": "Wikimedia Commons",
         "nasa": "NASA", "pixabay_photo": "Pixabay", "pexels_photo": "Pexels", "commons": "Wikimedia Commons"}

# General site terms of providers that state no licence per file: recorded as "provider_terms", never as the file's licence (rights.py)
TERMS = {"pixabay": ("Pixabay Content License", "https://pixabay.com/service/license-summary/"), "pexels": ("Pexels License", "https://www.pexels.com/license/"),
         "unsplash": ("Unsplash License", "https://unsplash.com/license"), "coverr": ("Coverr License", "https://coverr.co/license"),
         "mixkit": ("Mixkit License (Free or Restricted, per clip)", "https://mixkit.co/license/"),
         "eu_av": ("EU Audiovisual Service terms, credit © European Union", "https://audiovisual.ec.europa.eu/en/copyrights")}
def rights_for(c):
    name, url = TERMS.get(c["src"].replace("_photo", ""), ("", ""))
    return {"source": NAMES[c["src"]], "id": c["id"], "title": c.get("title", ""), "page": c.get("page", ""), "author": c.get("user", ""), "license": "", "license_url": "",
            **({"provider_terms": name, "provider_terms_url": url} if name else {}), **(c.get("rights") or {})}

def asset_rights(c):
    """The pick's licence facts; for Mixkit also the licence its own page states (read once, when the clip is used)."""
    r = c["rights"]
    if c["src"] == "mixkit":
        try: m = re.search(r'"license"\s*:\s*"(https://mixkit\.co/license/#video(\w+))"', _text(c["page"]))
        except Exception as e: print(f"stock: mixkit licence not read ({e})"); m = None
        if m: r = {**r, "license": f"Mixkit Stock Video {m[2]} License", "license_url": m[1], **({} if m[2] == "Free" else {"restrictions": f"Mixkit {m[2]} licence"})}
    return r

def _open(url, headers=None, timeout=40, tries=4):
    """GET with retry on rate limits / busy servers (editor, 27 Dec 2026: a Pixabay 429 forced a whole rebuild)."""
    import time, urllib.error
    for k in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={**UA, **(headers or {})}), timeout=timeout).read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or k == tries - 1: raise
            wait = int(e.headers.get("Retry-After") or 0) or 8 * (k + 1)
        except (urllib.error.URLError, TimeoutError):
            if k == tries - 1: raise
            wait = 5 * (k + 1)
        print(f"stock: retry in {min(wait, 40)}s ({url[:60]})"); time.sleep(min(wait, 40))

def _json(url, headers=None, timeout=40):
    return json.loads(_open(url, headers, timeout))

def _text(url, timeout=40):
    return _open(url, None, timeout).decode("utf-8", "replace")

def download(url, path, timeout=180):
    open(path, "wb").write(_open(url, None, timeout))
    return path

def used_media():
    """Keys ("video pixabay:123", "photo commons:…") already used in earlier editions (media branch, bin/host.sh)."""
    try:
        return set(_text("https://raw.githubusercontent.com/africatechnologyet/amg-news-agent/media/editions/used_media.txt", 30).split("\n"))
    except Exception: return set()

# Each searcher returns candidates: {src, id, title, thumb, url, page, user, dur}
def _pixabay(q, photo=False):
    key = os.environ.get("PIXABAY_API_KEY")
    if not key: return []
    p = urllib.parse.urlencode({"key": key, "q": q[:100], "per_page": 20, "safesearch": "true",
                                **({"image_type": "photo", "orientation": "horizontal"} if photo else {})})
    d = _json(("https://pixabay.com/api/?" if photo else "https://pixabay.com/api/videos/?") + p)
    out = []
    for h in d.get("hits", []):
        if photo:
            out.append({"id": h["id"], "title": h.get("tags", ""), "thumb": h.get("previewURL") or h.get("webformatURL"),
                        "url": h.get("largeImageURL") or h.get("webformatURL"), "page": h.get("pageURL", ""), "user": h.get("user", ""), "dur": 0})
        else:
            if h.get("duration", 0) < 5: continue
            vs = h.get("videos", {}); fl = next((vs[k] for k in ("medium", "large", "small") if vs.get(k, {}).get("url")), None)
            if not fl: continue
            th = next((vs[k].get("thumbnail") for k in ("medium", "small", "large") if vs.get(k, {}).get("thumbnail")), "")
            out.append({"id": h["id"], "title": h.get("tags", ""), "thumb": th, "url": fl["url"], "page": h.get("pageURL", ""),
                        "user": h.get("user", ""), "dur": h.get("duration", 0)})
    return out

def _pexels(q, photo=False):
    key = os.environ.get("PEXELS_API_KEY")
    if not key: return []
    p = urllib.parse.urlencode({"query": q, "orientation": "landscape", "per_page": 15})
    d = _json(("https://api.pexels.com/v1/search?" if photo else "https://api.pexels.com/videos/search?") + p, {"Authorization": key})
    out = []
    if photo:
        for ph in d.get("photos", []):
            out.append({"id": ph["id"], "title": ph.get("alt", ""), "thumb": ph["src"]["medium"], "url": ph["src"]["large2x"],
                        "page": ph.get("url", ""), "user": ph.get("photographer", ""), "dur": 0})
        return out
    for v in d.get("videos", []):
        files = sorted([f for f in v.get("video_files", []) if f.get("file_type") == "video/mp4" and (f.get("width") or 0) >= 960],
                       key=lambda f: f.get("width") or 0)
        if files and v.get("duration", 0) >= 5:
            out.append({"id": v["id"], "title": re.sub(r"[-/]", " ", v.get("url", "").rstrip("/").split("/")[-1]), "thumb": v.get("image", ""),
                        "url": files[0]["link"], "page": v.get("url", ""), "user": v.get("user", {}).get("name", ""), "dur": v.get("duration", 0)})
    return out

def _coverr(q):
    key = os.environ.get("COVERR_API_KEY")
    if not key: return []
    d = _json("https://api.coverr.co/videos?" + urllib.parse.urlencode({"query": q, "page_size": 15, "urls": "true"}),
              {"Authorization": "Bearer " + key})
    out = []
    for v in d.get("hits", []):
        if v.get("is_premium") or v.get("is_ai_generated") or v.get("is_vertical"): continue  # free, real, landscape only
        u = v.get("urls", {}); url = u.get("mp4") or u.get("mp4_download") or u.get("mp4_preview")
        if url: out.append({"id": v["id"], "title": v.get("title", ""), "thumb": v.get("thumbnail", ""), "url": url,
                            "page": "https://coverr.co/videos/" + str(v.get("slug", v["id"])), "user": "Coverr",
                            "dur": float(v.get("duration") or 0)})
    return out

def _mixkit(q):
    slug = re.sub(r"[^a-z0-9]+", "-", q.lower()).strip("-")
    page = _text(f"https://mixkit.co/free-stock-video/{slug}/")
    out, seen = [], set()
    for s, vid in re.findall(r'href="/free-stock-video/([a-z0-9-]+)-(\d+)/"', page):
        if vid in seen: continue
        seen.add(vid)
        out.append({"id": int(vid), "title": s.replace("-", " "), "thumb": f"https://assets.mixkit.co/videos/{vid}/{vid}-thumb-360-0.jpg",
                    "url": f"https://assets.mixkit.co/videos/{vid}/{vid}-720.mp4", "page": f"https://mixkit.co/free-stock-video/{s}-{vid}/",
                    "user": "Mixkit", "dur": 0})
    return out

OK_LIC = ("cc0", "public domain", "pd", "cc by", "cc-by")
def _commons_video(q):
    p = {"action": "query", "format": "json", "prop": "imageinfo", "iiprop": "url|extmetadata|size|mediatype", "iiurlwidth": 480,
         "generator": "search", "gsrsearch": f"{q} filetype:video", "gsrnamespace": 6, "gsrlimit": 20}
    import photos  # its _get retries when Commons is busy (HTTP 429)
    d = json.loads(photos._get("https://commons.wikimedia.org/w/api.php?" + urllib.parse.urlencode(p)))
    out = []
    for pg in sorted(d.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 99)):
        ii = (pg.get("imageinfo") or [{}])[0]; md = ii.get("extmetadata", {})
        lic = html.unescape(md.get("LicenseShortName", {}).get("value", ""))
        if not lic.lower().startswith(OK_LIC) or ii.get("size", 0) > 200_000_000: continue
        artist = photos.commons_rights(md)["author"] or "Wikimedia Commons"
        out.append({"id": pg["title"], "title": pg["title"][5:], "thumb": ii.get("thumburl", ""), "url": ii.get("url"),
                    "page": ii.get("descriptionurl", ""), "user": f"{artist} · {lic}", "rights": photos.commons_rights(md), "dur": float(md.get("Duration", {}).get("value", 0) or 0)})
    return out

def _nasa(q):
    d = _json("https://images-api.nasa.gov/search?" + urllib.parse.urlencode({"q": q, "media_type": "video"}))
    out = []
    for it in d.get("collection", {}).get("items", [])[:15]:
        dt = it["data"][0]; nid = dt["nasa_id"]
        thumb = next((l["href"] for l in it.get("links", []) if l.get("render") == "image"), "")
        out.append({"id": nid, "title": dt.get("title", ""), "thumb": thumb, "url": it["href"],  # collection.json, resolved on fetch
                    "page": f"https://images.nasa.gov/details/{urllib.parse.quote(nid)}", "user": "NASA", "dur": 0})
    return out

def _commons_photo(q):
    import photos
    return [{"id": h["title"], "title": h["title"][5:], "thumb": h["url"], "url": h["url"], "page": h["page"],
             "user": h["credit"].replace("ፎቶ: ", ""), "rights": h["rights"], "dur": 0} for h in photos.search(q)]


ARCHIVE_OK = re.compile(r"publicdomain|/licenses/by/|/licenses/by-sa/")  # no NC (non-commercial) or ND (no-derivatives)
ARCHIVE_TRUSTED = {"prelinger", "fedflix", "usgovfilms", "nasa"}       # collections whose licence is reliable
def _archive(q):
    """Internet Archive films under public-domain / CC BY / CC BY-SA. Uploaders sometimes mislabel TV news as free:
    the trusted collections come first, and the rights check warns that any other licence is only the uploader's claim."""
    p = urllib.parse.urlencode({"q": f"({q}) AND mediatype:movies AND licenseurl:*", "rows": 60, "output": "json",
                                "fl[]": ["identifier", "title", "licenseurl", "creator", "collection"]}, doseq=True)
    docs = _json("https://archive.org/advancedsearch.php?" + p).get("response", {}).get("docs", [])
    docs = [d for d in docs if ARCHIVE_OK.search(str(d.get("licenseurl", "")))]
    trusted = lambda d: bool(ARCHIVE_TRUSTED & {c.lower() for c in (d.get("collection") or [])})
    docs.sort(key=lambda d: not trusted(d))
    out = []
    for d in docs[:20]:
        ident = d["identifier"]; who = d.get("creator") or "Internet Archive"
        who = (who[0] if isinstance(who, list) else str(who)).strip()
        m = re.search(r"/licenses/(by(?:-sa)?)/([\d.]+)(?:/([a-z]{2})\b)?", d["licenseurl"])  # full name: version and country
        lic = " ".join(x for x in ("CC", m[1].upper(), m[2], (m[3] or "").upper()) if x) if m else "CC0 1.0" if "/zero/" in d["licenseurl"] else "Public domain"
        out.append({"id": ident, "title": str(d.get("title", ""))[:80] + (" [trusted]" if trusted(d) else ""),
                    "thumb": f"https://archive.org/services/img/{ident}", "url": f"https://archive.org/metadata/{ident}",
                    "page": f"https://archive.org/details/{ident}", "user": f"{who} · {lic}", "dur": 0,
                    "rights": {"title": str(d.get("title", "")), "author": who, "license": lic, "license_url": d["licenseurl"], "uploader_claim": not trusted(d)}})
    return out

EU_API = "https://8hwk2cyeyb.execute-api.eu-west-1.amazonaws.com/parrotfish-prod/media/search?"
def _eu_av(q):
    """EU Audiovisual Service shots (free for news use, credit "© European Union"). Mostly meetings with EU officials:
    pick shots of places, aid work or venues - never a close shot of an identifiable person."""
    d = _json(EU_API + urllib.parse.urlencode({"keywords": q, "mediaType": "VIDEOSHOT"}))
    out = []
    for it in d.get("items", []):
        if (it.get("embargo") or "").strip(): continue  # not released yet
        own = (it.get("copyright") or {}).get("holders") or []  # third parties, e.g. a news agency: credited, and the rights check warns
        own = ", ".join(dict.fromkeys(h["content"] for h in own if h.get("language") == "EN" and h.get("content") != "European Union")) if any(h.get("language") == "EN" for h in own) \
            else ", ".join(dict.fromkeys(h.get("content") or "?" for h in own))
        files = {f["type"]: f["url"] for f in it.get("solrVideoFiles", [])}
        url = next((files[k] for k in ("H264_720", "HDMP4", "H264_1080", "H264_480", "LR") if files.get(k, "").split("?")[0].lower().endswith(".mp4")), None)
        if not url: continue
        title = re.sub(r"<[^>]+>", "", (it.get("titles") or [{}])[0].get("content", ""))
        summ = (it.get("summaries") or [{}])[0].get("content", "")
        out.append({"id": it["reference"], "title": f"{title} ({summ})"[:90], "thumb": files.get("THUMB", ""), "url": url,
                    "page": f"https://audiovisual.ec.europa.eu/en/video/{it.get('videoReference', '')}",
                    "user": own or "European Union", **({"rights": {"restrictions": "third-party rights: " + own}} if own else {}), "dur": it.get("duration") or 0, "start": it.get("shotStart") or 0})
    return out


def _unsplash(q):
    """Unsplash photos (free for commercial use). Needs UNSPLASH_ACCESS_KEY (free at unsplash.com/developers)."""
    key = os.environ.get("UNSPLASH_ACCESS_KEY")
    if not key: return []
    d = _json("https://api.unsplash.com/search/photos?" + urllib.parse.urlencode({"query": q, "per_page": 20, "orientation": "landscape"}),
              {"Authorization": "Client-ID " + key, "Accept-Version": "v1"})
    return [{"id": r["id"], "title": r.get("alt_description") or r.get("description") or "", "thumb": r["urls"]["small"],
             "url": r["urls"]["regular"], "page": r["links"]["html"], "user": r.get("user", {}).get("name", "Unsplash"), "dur": 0,
             "track": r["links"].get("download_location")} for r in d.get("results", [])]

FLICKR_OK = {"4": "CC BY 2.0", "5": "CC BY-SA 2.0", "7": "No known restrictions", "9": "CC0 1.0", "10": "Public Domain Mark 1.0"}
FLICKR_URL = {"4": "https://creativecommons.org/licenses/by/2.0/", "5": "https://creativecommons.org/licenses/by-sa/2.0/", "7": "https://www.flickr.com/commons/usage/",
              "9": "https://creativecommons.org/publicdomain/zero/1.0/", "10": "https://creativecommons.org/publicdomain/mark/1.0/"}
def _flickr(q):
    """Flickr photos under licences that allow news use with credit. Needs FLICKR_API_KEY (free at flickr.com/services/apps/create)."""
    key = os.environ.get("FLICKR_API_KEY")
    if not key: return []
    d = _json("https://www.flickr.com/services/rest/?" + urllib.parse.urlencode({"method": "flickr.photos.search", "api_key": key, "text": q,
              "license": ",".join(FLICKR_OK), "sort": "relevance", "content_type": 1, "media": "photos", "per_page": 20,
              "extras": "license,owner_name,url_m,url_l,url_c", "format": "json", "nojsoncallback": 1}))
    out = []
    for ph in d.get("photos", {}).get("photo", []):
        url = ph.get("url_l") or ph.get("url_c") or ph.get("url_m")
        if url: out.append({"id": ph["id"], "title": ph.get("title", ""), "thumb": ph.get("url_m", url), "url": url,
                            "page": f"https://www.flickr.com/photos/{ph['owner']}/{ph['id']}",
                            "user": f"{ph.get('ownername', 'Flickr')} · {FLICKR_OK.get(str(ph.get('license')), '')}", "dur": 0,
                            "rights": {"author": ph.get("ownername", ""), "license": FLICKR_OK.get(str(ph.get("license")), ""), "license_url": FLICKR_URL.get(str(ph.get("license")), "")}})
    return out

def _ov_licence(r):
    k, v = str(r.get("license") or "").lower(), str(r.get("license_version") or "")
    return f"{'CC0' if k == 'cc0' else 'Public Domain Mark' if k == 'pdm' else 'CC ' + k.upper()} {v}".strip() if k else ""
def _openverse(q):
    """Openverse: Creative Commons images from Flickr, museums and others, commercial use + modification allowed.
    Works without a key but is rate-limited; OPENVERSE_TOKEN (free registration at api.openverse.org) lifts the limit."""
    tok = os.environ.get("OPENVERSE_TOKEN")
    d = _json("https://api.openverse.org/v1/images/?" + urllib.parse.urlencode({"q": q, "license_type": "commercial,modification",
              "page_size": 20, "aspect_ratio": "wide", "mature": "false"}), {"Authorization": "Bearer " + tok} if tok else None)
    return [{"id": r["id"], "title": r.get("title") or "", "thumb": r.get("thumbnail") or r["url"], "url": r["url"],
             "page": r.get("foreign_landing_url", ""), "user": f"{r.get('creator') or r.get('source') or 'Openverse'} · {_ov_licence(r)}", "dur": 0,
             "rights": {"author": r.get("creator") or "", "license": _ov_licence(r),
                        "license_url": r.get("license_url") or "", "attribution": r.get("attribution") or ""}} for r in d.get("results", [])]

SEARCH = {"unsplash": _unsplash, "flickr": _flickr, "openverse": _openverse, "archive": _archive, "eu_av": _eu_av, "pixabay": _pixabay, "pexels": _pexels, "coverr": _coverr, "mixkit": _mixkit, "commons_video": _commons_video, "nasa": _nasa,
          "pixabay_photo": lambda q: _pixabay(q, True), "pexels_photo": lambda q: _pexels(q, True), "commons": _commons_photo}

def search(src, q):
    try:
        res = SEARCH[src](q)
    except Exception as e:
        print(f"stock: {src} search failed ({e})"); return []
    for r in res: r["src"] = src; r["rights"] = rights_for(r)
    return res

def choose(spec, sources):
    """spec {"<src>": "query", "pick": n} or {"<src>": "query", "id": X} -> candidate or None."""
    src = next((s for s in sources if spec.get(s)), None)
    if not src: return None
    res = search(src, spec[src])
    if "id" in spec:
        return next((r for r in res if str(r["id"]) == str(spec["id"])), None)
    k = spec.get("pick", 0)
    return res[k] if k < len(res) else None

def resolve_url(c):
    """NASA items point at a collection.json: take its best MP4 (prefer ~720p 'medium'/'small')."""
    if c["src"] == "archive":
        md = _json(c["url"]); ident = md.get("metadata", {}).get("identifier", c["id"])
        vids = [f for f in md.get("files", []) if f.get("name", "").lower().endswith(".mp4")]
        vids.sort(key=lambda f: int(f.get("size") or 0))  # smallest MP4 first (a derivative is enough for a 12 s card)
        return f"https://archive.org/download/{ident}/{urllib.parse.quote(vids[0]['name'])}" if vids else None
    if c["src"] != "nasa": return c["url"]
    files = _json(c["url"])
    mp4 = [f for f in files if f.lower().endswith(".mp4")]
    for tag in ("~medium.mp4", "~small.mp4", "~orig.mp4", "~large.mp4"):
        hit = next((f for f in mp4 if f.endswith(tag)), None)
        if hit: return hit.replace("http://", "https://")
    return mp4[0].replace("http://", "https://") if mp4 else None

def credit_for(c, photo=False):
    if c["src"] == "unsplash": return f"ፎቶ: {c['user']} · Unsplash"
    if c["src"] in ("commons_video",): return "ቪዲዮ: " + c["user"]
    if c["src"] == "eu_av": return "ፋይል ቪዲዮ · " + ("© European Union" if c["user"] == "European Union" else f"© {c['user']} · EU AV Service")
    if c["src"] == "archive": return "ፋይል ቪዲዮ · " + c["user"] + " · Internet Archive"
    who = c.get("user") or NAMES[c["src"]]
    who = who if who == NAMES[c["src"]] else f"{who} · {NAMES[c['src']]}"
    return ("ፎቶ: " if photo else "ምስል · ") + who

def contact_sheet(cands, out_png):
    import numpy as np, cv2
    tiles = []
    for c in cands:
        im = None
        try:
            if c.get("thumb"):
                data = urllib.request.urlopen(urllib.request.Request(c["thumb"], headers=UA), timeout=30).read()
                im = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        except Exception: pass
        if im is None: im = np.zeros((180, 320, 3), np.uint8)
        im = cv2.resize(im, (320, 180)); im = cv2.copyMakeBorder(im, 0, 34, 0, 0, cv2.BORDER_CONSTANT, value=(20, 20, 20))
        cv2.putText(im, f"{c['src']}:{c['_pick']} id={str(c['id'])[:14]}", (4, 196), cv2.FONT_HERSHEY_SIMPLEX, 0.42, (255, 255, 255), 1)
        cv2.putText(im, c["title"][:44], (4, 210), cv2.FONT_HERSHEY_SIMPLEX, 0.36, (170, 220, 255), 1)
        tiles.append(im)
    if not tiles: return None
    cols = 4; blank = np.zeros_like(tiles[0])
    while len(tiles) % cols: tiles.append(blank)
    cv2.imwrite(out_png, np.vstack([np.hstack(tiles[i:i + cols]) for i in range(0, len(tiles), cols)]))
    return out_png

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Preview free stock footage/photos from all sources")
    ap.add_argument("query"); ap.add_argument("outdir", nargs="?", default="stock_review")
    ap.add_argument("--photo", action="store_true"); ap.add_argument("--src", default=""); ap.add_argument("-n", type=int, default=6)
    ap.add_argument("--show-used", action="store_true", help="also show media used in earlier editions")
    a = ap.parse_args(); os.makedirs(a.outdir, exist_ok=True)
    srcs = a.src.split(",") if a.src else (PHOTO_SOURCES if a.photo else VIDEO_SOURCES)
    allc = []; used = set() if a.show_used else used_media(); kind = "photo" if a.photo else "video"
    from concurrent.futures import ThreadPoolExecutor  # all sources at once (editor, 27 Dec 2026: faster runs)
    with ThreadPoolExecutor(8) as ex: found = list(ex.map(lambda s: search(s, a.query), srcs))
    for s, res in zip(srcs, found):
        # hide clips/photos used in an earlier edition, so the first build passes validate.py (pick index stays valid)
        fresh = [(k, c) for k, c in enumerate(res) if f"{kind} {s}:{c['id']}" not in used]
        print(f"== {s}: {len(res)} result(s)" + (f", {len(res) - len(fresh)} already used (hidden)" if len(fresh) < len(res) else ""))
        for k, c in fresh[:a.n]:
            c["_pick"] = k; allc.append(c)
            print(f"  {s}:{k}  id={c['id']}  {c['title'][:60]}  {('%ds' % float(c['dur'])) if c['dur'] else ''}  {c['page']}")
    sheet = contact_sheet(allc, os.path.join(a.outdir, re.sub(r"\W+", "_", a.query)[:40] + ("_photo" if a.photo else "") + ".jpg"))
    print("contact sheet:", sheet)
