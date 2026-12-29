"""Licence rules shared by stock.py, bin/caption.py, bin/rights_check.py and bin/host.sh (standard library only).
Licence facts of a pick ("video_rights"/"photo_rights" in the build record), always as the source states them, never shortened:
  license, license_url       the licence of this very file ("" = not stated)
  provider_terms, ..._url    the provider's general site terms: NOT a verified licence of the file
  title, author, credit_line (wording the author asks for), page, source, id, restrictions, uploader_claim"""
import json, os, re
MANIFEST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "build", "sources", "manifest.json")
APPROVED, PD, CC, STOCK, ASK, UNKNOWN = "Approved", "Public domain", "Creative Commons", "Licensed stock", "Permission required", "Unknown"

def shown(s):
    """The one picture a rendered story shows, by the same order as render.py and flight.py: quote/people cards replace any
    picture, then the clip, then the photo; otherwise the map or an illustration (no media file)."""
    if s.get("quote") or s.get("people"): return []
    return ["video"] if s.get("video_path") else ["photo"] if s.get("photo_path") else []

SPELLED = {"noncommercial": "nc", "noderivatives": "nd", "noderivs": "nd", "sharealike": "sa"}
def manifest_item(path):
    """What source_ingest.py recorded about a fetched file (original URLs, creator, copyright, "reuse" status …), or None."""
    root = os.path.dirname(os.path.abspath(__file__)); full = lambda p: os.path.realpath(os.path.join(root, p))
    try:
        with open(MANIFEST, encoding="utf-8") as f: items = json.load(f).get("items", [])
    except (OSError, ValueError): return None
    return next((i for i in items if i.get("file") and full(i["file"]) == full(path)), None)

PERMISSIONS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "permissions.json")
def _register():
    try:
        with open(PERMISSIONS, encoding="utf-8") as f: return json.load(f).get("outlets", [])
    except (OSError, ValueError): return []
def permitted(*refs):
    """The permissions.json record of the outlet these URLs or credit texts point to, or None. AMG's register of outlets whose
    content it may use (editor, 30 Dec 2026): a URL on one of its domains or Telegram channels, or a credit naming it."""
    from urllib.parse import urlparse
    for o in _register():
        doms = [d.lower() for d in o.get("domains") or []]; chans = [c.lower() for c in o.get("telegram") or []]
        names = [x for x in (o.get("name"), o.get("name_am")) if x]
        for r in refs:
            r = str(r or "")
            if not r: continue
            try: host = (urlparse(r).hostname or "").lower()
            except ValueError: host = ""
            if host and any(host == d or host.endswith("." + d) for d in doms): return o
            m = re.match(r"https?://(?:www\.)?(?:t|telegram)\.me/(?:s/)?([A-Za-z]\w+)", r)
            if m and m.group(1).lower() in chans: return o
            if r.lower().startswith("telegram @") and r[10:].split()[0].lower() in chans: return o
            if not host and any(n in r for n in names): return o
    return None

def _words(r): return [SPELLED.get(w, w) for w in re.sub(r"[-_\s]+", " ", str(r.get("license") or "").lower()).split()]
def is_cc(r): return _words(r)[:2] == ["cc", "by"]

def category(r):
    """From the file's own licence; without a recognised one: the provider's terms, else Unknown. Never "Approved"."""
    words = _words(r)
    if {"nc", "nd"} & set(words): return ASK  # AMG is commercial and crops/edits media
    if {"cc0", "pdm", "pd"} & set(words) or words[:2] == ["public", "domain"]: return PD
    if is_cc(r): return CC
    return STOCK if r.get("provider_terms") else UNKNOWN

def needs_attribution(r): return is_cc(r) or bool(r.get("attribution_required"))

def conditions(r):
    """What the licence asks for besides the credit; each one is a question for the editor, never settled here."""
    words = _words(r) if is_cc(r) else []; out = []
    if "nc" in words: out.append("NonCommercial: commercial reuse is not allowed; AMG needs the author's permission")
    if "nd" in words: out.append("NoDerivatives: edited versions are not allowed, and AMG crops and edits pictures; the author's permission is needed")
    if "sa" in words: out.append("ShareAlike: the credit alone is not enough; the edited picture, and possibly the whole video, must be offered "
                                 "under the same licence. Editor to decide, or choose another picture")
    return out

def attribution(r):
    """Full line for the post caption: title, author, licence + link, source page, and that the picture was edited."""
    who = r.get("author") or ""; line = r.get("credit_line") or ""
    who = line if line and who in line else " / ".join(x for x in (who, line) if x)
    lic = (r.get("license") or "") + (f" ({r['license_url']})" if r.get("license_url") else "")
    return " · ".join(x for x in (f'"{r["title"]}"' if r.get("title") else "", who, lic, r.get("page") or "", "የተስተካከለ (cropped/edited)") if x)
