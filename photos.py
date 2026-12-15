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
        out.append({"title": p["title"], "url": ii.get("thumburl") or ii["url"], "page": ii.get("descriptionurl", ""),
                    "credit": f"ፎቶ: {artist[:28]} · {lic}", "license": lic})
    return out

def fetch(photo, dst_dir):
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

def to_card(path, w=672, h=378):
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
