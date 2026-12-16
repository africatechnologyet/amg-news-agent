"""News pictures from Wikimedia Commons (free licences only), with the credit line the licence requires.
Never used for photos of identifiable people (public-figure photo rule): files in people/portrait categories are skipped."""
import json, os, re, urllib.parse, urllib.request, html
import numpy as np, cv2

API = "https://commons.wikimedia.org/w/api.php"
UA = {"User-Agent": "AMG-news-agent/1.0 (https://github.com/africatechnologyet/amg-news-agent)"}
OK_LIC = ("cc0", "public domain", "pd", "cc by", "cc-by")
PEOPLE = re.compile(r"people|portrait|politician|men of|women of|births|deaths|presidents|ministers|prime minister|"
                    r"athletes|players|footballers|runners|leaders|selfie|crowd|child|children|faces", re.I)

def _get(url, tries=5):
    import time
    for k in range(tries):
        try:
            data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40).read()
            if b"too-busy" in data[:200] and k < tries - 1: raise RuntimeError("busy")
            return data
        except Exception as e:
            if k == tries - 1: raise
            time.sleep(4 * (k + 1))

def search(query, n=12, titles=None):
    q = {"action": "query", "format": "json", "prop": "imageinfo|categories", "iiprop": "url|extmetadata|size",
         "iiurlwidth": 1280, "cllimit": "max", "clshow": "!hidden"}
    if titles: q["titles"] = titles
    else: q.update({"generator": "search", "gsrsearch": f"{query} filetype:bitmap", "gsrnamespace": 6, "gsrlimit": n})
    d = json.loads(_get(API + "?" + urllib.parse.urlencode(q)))
    out = []
    for p in sorted(d.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 99)):
        ii = (p.get("imageinfo") or [{}])[0]; md = ii.get("extmetadata", {})
        lic = html.unescape(md.get("LicenseShortName", {}).get("value", ""))
        cats = " ".join(c["title"] for c in p.get("categories", []))
        if not lic.lower().startswith(OK_LIC) or PEOPLE.search(cats + " " + p["title"]): continue
        if ii.get("width", 0) < 800 or ii.get("width", 1) < ii.get("height", 1): continue  # landscape, decent size
        artist = re.sub(r"<[^>]+>", "", html.unescape(md.get("Artist", {}).get("value", ""))).strip() or "Wikimedia Commons"
        out.append({"title": p["title"], "url": ii.get("thumburl") or ii["url"], "orig": ii.get("url"), "bytes": ii.get("size", 0), "page": ii.get("descriptionurl", ""),
                    "credit": f"ፎቶ: {artist[:28]} · {lic}", "license": lic})
    return out

def _fetch(photo, dst_dir):
    """photo: {"commons": "search words"} or {"file": "local path"} (+ optional "credit"). Returns (path, credit, page) or None."""
    if photo.get("file"):
        return (photo["file"], photo.get("credit", ""), "") if os.path.exists(photo["file"]) else None
    hits = search(None, titles=photo["commons_file"]) if photo.get("commons_file") else search(photo["commons"])
    for hit in hits:
        try:
            data = _get(hit["url"]); path = os.path.join(dst_dir, "photo_" + re.sub(r"\W+", "_", hit["title"])[:60] + ".jpg")
            open(path, "wb").write(data)
            if cv2.imread(path) is not None: return path, photo.get("credit") or hit["credit"], hit["page"]
        except Exception as e:
            print("photo download failed:", hit["title"], e)
    return None

def to_card(path, w=1152, h=648):
    """Centre-crop to 16:9 and size for the picture card (the card pans across it)."""
    im = cv2.imread(path); ih, iw = im.shape[:2]; r = w / h
    if iw / ih > r: nw = int(ih * r); im = im[:, (iw - nw) // 2:(iw - nw) // 2 + nw]
    else: nh = int(iw / r); im = im[(ih - nh) // 2:(ih - nh) // 2 + nh]
    im = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA)
    return cv2.addWeighted(im, 0.92, np.zeros_like(im), 0, 4)  # slight darken so it sits in the dark design

if __name__ == "__main__":  # review helper: python3 photos.py "search words" OUTDIR  -> downloads candidates to look at
    import sys
    q, d = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "photo_review"); os.makedirs(d, exist_ok=True)
    for i, h in enumerate(search(q)[:6]):
        try:
            path = os.path.join(d, f"{i}.jpg"); open(path, "wb").write(_get(h["url"]))
            print(i, h["title"], "|", h["license"], "|", path)
        except Exception as e: print(i, h["title"], "download failed", e)


MCACHE = os.path.expanduser(os.environ.get("AMG_MEDIA_CACHE", "~/.cache/amg_media"))
def _cached(kind, spec, fn, *args):
    """Reuse a fetched clip/photo for the same spec on rebuilds (avoids rate limits)."""
    import hashlib, shutil
    os.makedirs(MCACHE, exist_ok=True); key = hashlib.md5((kind + json.dumps(spec, sort_keys=True)).encode()).hexdigest()
    meta = os.path.join(MCACHE, key + ".json")
    if os.path.exists(meta):
        m = json.load(open(meta))
        if os.path.exists(m["path"]): return m["path"], m["credit"], m["page"]
    got = fn(spec, *args)
    if got:
        keep = os.path.join(MCACHE, key + os.path.splitext(got[0])[1]); shutil.copy(got[0], keep)
        json.dump({"path": keep, "credit": got[1], "page": got[2]}, open(meta, "w"))
    return got

def _fetch_video(spec, dst_dir, seconds=12):
    """spec: {"commons_file": "File:….webm", "start": 0} or {"file": "path", "credit": "…"}. Returns (clip.mp4 560x315 15 fps, credit, page)."""
    import subprocess
    if spec.get("file"):
        src, credit, page = spec["file"], spec.get("credit", ""), ""
        if not os.path.exists(src): return None
    elif spec.get("pixabay"):  # Pixabay: free for commercial use, credit given anyway
        key = os.environ.get("PIXABAY_API_KEY")
        if not key: print("photos: PIXABAY_API_KEY not set"); return None
        q = urllib.parse.urlencode({"key": key, "q": spec["pixabay"][:100], "per_page": 20, "safesearch": "true"})
        d = json.loads(urllib.request.urlopen(urllib.request.Request("https://pixabay.com/api/videos/?" + q, headers=UA), timeout=40).read())
        hits = [h for h in d.get("hits", []) if h.get("duration", 0) >= 5][spec.get("pick", 0):]
        if not hits: return None
        h = hits[0]; vs = h.get("videos", {})
        fl = next((vs[k] for k in ("medium", "large", "small") if vs.get(k, {}).get("url")), None)
        if not fl: return None
        src = os.path.join(dst_dir, f"pixabay_{h['id']}.mp4")
        open(src, "wb").write(urllib.request.urlopen(urllib.request.Request(fl["url"], headers=UA), timeout=120).read())
        credit, page = spec.get("credit") or f"ምሳሌያዊ ምስል · {h.get('user', 'Pixabay')[:18]} · Pixabay", h.get("pageURL", "")
    elif spec.get("pexels"):  # Pexels: free for commercial use, credit given anyway
        key = os.environ.get("PEXELS_API_KEY")
        if not key: print("photos: PEXELS_API_KEY not set"); return None
        q = urllib.parse.urlencode({"query": spec["pexels"], "orientation": "landscape", "per_page": 10})
        d = json.loads(urllib.request.urlopen(urllib.request.Request("https://api.pexels.com/videos/search?" + q,
                       headers={"Authorization": key, **UA}), timeout=40).read())
        pick = None
        for v in d.get("videos", [])[spec.get("pick", 0):]:
            files = sorted([f for f in v.get("video_files", []) if f.get("file_type") == "video/mp4" and (f.get("width") or 0) >= 960],
                           key=lambda f: f.get("width") or 0)
            if files and v.get("duration", 0) >= 5: pick = (v, files[0]); break
        if not pick: return None
        v, fl = pick; src = os.path.join(dst_dir, f"pexels_{v['id']}.mp4")
        open(src, "wb").write(urllib.request.urlopen(urllib.request.Request(fl["link"], headers=UA), timeout=120).read())
        credit, page = spec.get("credit") or f"ምሳሌያዊ ምስል · {v.get('user', {}).get('name', 'Pexels')[:18]} · Pexels", v.get("url", "")
    else:
        hits = search(None, titles=spec["commons_file"])
        if not hits or hits[0]["bytes"] > 200_000_000: return None
        h = hits[0]; src = os.path.join(dst_dir, "vsrc_" + re.sub(r"\W+", "_", h["title"])[:50] + os.path.splitext(h["orig"])[1])
        open(src, "wb").write(_get(h["orig"])); credit, page = spec.get("credit") or "ቪዲዮ: " + h["credit"].split(": ", 1)[-1], h["page"]
    out = os.path.join(dst_dir, "vclip_" + re.sub(r"\W+", "_", os.path.basename(src))[:50] + ".mp4")
    vf = "scale=672:378:force_original_aspect_ratio=increase,crop=672:378,scale=960:540,fps=15"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", str(spec.get("start", 0)), "-i", src, "-t", str(seconds), "-an", "-vf", vf,
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", out], check=True)
    return out, credit, page

def load_clip(path):
    """All frames of a prepared clip (BGR 560x315), for looping inside the picture card."""
    cap = cv2.VideoCapture(path); fr = []
    while True:
        ok, f = cap.read()
        if not ok: break
        fr.append(f)
    return fr


def fetch(photo, dst_dir): return _cached("photo", photo, _fetch, dst_dir)
def fetch_video(spec, dst_dir, seconds=12): return _cached("video", spec, _fetch_video, dst_dir, seconds)
