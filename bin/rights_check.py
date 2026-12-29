#!/usr/bin/env python3
"""Media rights WARNING before publishing (bin/host.sh): bin/rights_check.py RENDERED_media.json [caption.txt [manifest.json]]
Reports the rights of every picture/clip shown in the finished video. Read-only: it never blocks publication and never
changes a status. What is shown, and the licence each stock/Commons source stated, come from "<OUT>_media.json" (written by
make_edition.py after a build). Files: "reuse" in build/sources/manifest.json (source_ingest.py), or, for files not in the
manifest (e.g. AMG's own footage), an optional "reuse" next to "file" in the story. This is a reminder, not legal advice."""
import json, os, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
from rights import permitted, APPROVED, STOCK, ASK, UNKNOWN, shown, category, conditions, needs_attribution, attribution
MISSING = "Missing rights status"
FACTS = (("creator", "Creator"), ("forwarded_from", "Forwarded from"), ("caption", "Caption at the source"), ("article_author", "Article author"),
         ("copyright", "Copyright notice"), ("page_license_url", "Licence link on the article page (may not cover this file)"), ("media_url", "Original file"))  # as stated by the source
IG_LIMIT = 2200  # Instagram refuses longer captions
full = lambda p: os.path.realpath(os.path.join(ROOT, p))  # edition and manifest paths are relative to the repo

def stock_item(r, credit, caption=None):
    """Rights lines and reasons to check for a stock/Commons pick; r = licence facts from the build record. The displayed
    attribution is compared with the complete author, licence (with version) and links, never with shortened ones."""
    cat, lic, author = category(r), r.get("license") or "", r.get("author") or ""; why = []
    if cat == STOCK: why.append("only the provider's own terms apply; commercial reuse of this file is not verified")
    why += conditions(r)
    if cat == UNKNOWN: why.append("licence not recorded" if not lic else "licence not recognised")
    if r.get("uploader_claim"): why.append("licence stated by the uploader, not verified")
    if r.get("restrictions"): why.append("other restrictions: " + r["restrictions"])
    lines = [f"Licence of this file: {lic or 'not stated'}" + (f" ({r['license_url']})" if r.get("license_url") else "")]
    if r.get("provider_terms"): lines.append(f"Provider terms: {r['provider_terms']} ({r.get('provider_terms_url', '')})")
    if needs_attribution(r):
        facts = (("author", author), ("licence", lic), ("licence link", r.get("license_url")), ("source page", r.get("page")), ("author's credit line", r.get("credit_line")))
        gone = [n for n, v in facts[:4] if not v]
        if gone: why.append("not recorded by the source: " + ", ".join(gone))
        for where, text, need in (("on-screen credit", credit, facts[:2]), ("post caption", caption, facts)):
            gone = [n for n, v in need if v and v not in (text or "")]
            if text is not None and gone: why.append(f"{where} lacks the full " + ", ".join(gone))
        if len(credit) > 100: why.append(f"on-screen credit is {len(credit)} characters: check that it is readable")
        lines.append("Attribution required: " + attribution(r))
    elif author: lines.append(f"Author: {author}")
    return cat, lines + [f"On-screen credit: {credit or 'none'}"], why

def check(ed, items, caption=None):
    """-> [{story, title, kind, file, source, status, category, lines, why}] for the media shown; `why` empty = nothing to check"""
    known = {full(i["file"]): i for i in items if i.get("file")}; out = []
    for n, s in enumerate(ed.get("stories") or [], 1):
        for kind in shown(s):
            m = s.get(kind)
            if not m: continue
            credit = str(s.get(kind + "_credit") or m.get("credit") or "")
            if m.get("file"):
                i = known.get(full(m["file"]))
                status = (i if i is not None else m).get("reuse") or MISSING  # the manifest wins over the story
                i = i or {}; reg = permitted(i.get("article_url"), i.get("media_url"), m.get("page"), credit) if status != "allowed" else None
                if reg: status = "allowed"   # outlet on AMG's permission register (permissions.json)
                cat = {"allowed": APPROVED, "needs_permission": ASK}.get(status, UNKNOWN)
                name, src = os.path.basename(m["file"]), (m.get("credit"), i.get("source_id"), i.get("article_url") or i.get("media_url"))
                lines = [f"{label}: {i[k]}" for k, label in FACTS if i.get(k)] + [f"On-screen credit: {credit or 'none'}"]
                if reg: lines.append(f"Permission: {reg['name']} is on AMG's permission register (confirmed by AMG on {reg.get('confirmed_on')}; {reg.get('note')})")
                why = [] if cat == APPROVED else ["no approval recorded"]
                if cat != APPROVED and "//t.me/" in str(i.get("article_url")): why.append("posted on Telegram: the original creator may be someone else")
                who = [i[k] for k in ("creator", "forwarded_from") if i.get(k)]
                if cat == APPROVED and who: why.append("the source is approved: check that this covers " + ", ".join(who))
                if any(x not in credit for x in who): why.append("on-screen credit lacks " + ", ".join(x for x in who if x not in credit))
                if not credit: why.append("no on-screen credit")
            else:
                r = s.get(kind + "_rights") or {}; key = next((k for k in m if k not in ("id", "pick", "start", "credit")), "stock")
                name = f"{key} {r.get('id') or m.get('id') or m[key]}"; src = (r.get("source") or key, r.get("page")); status = None
                cat, lines, why = stock_item(r, credit, caption)
            out.append({"story": n, "title": f"{s.get('l1', '')} {s.get('l2', '')}".strip(), "kind": "Image" if kind == "photo" else "Video", "file": name,
                        "source": " · ".join(dict.fromkeys(str(x) for x in src if x)) or "not recorded", "status": status, "category": cat, "lines": lines, "why": why})
    return out

def show(w):
    print(f"  Story {w['story']}: {w['title']}\n    {w['kind']}: {w['file']}\n    Source: {w['source']}")
    if w["status"]: print(f"    Rights status: {w['status']}")
    print(f"    Category: {w['category']}"); [print("    " + x) for x in w["lines"]]
    if w["why"]: print("    Check: " + "; ".join(w["why"]))

def main(record, caption=None, manifest=os.path.join(ROOT, "build", "sources", "manifest.json")):
    with open(record, encoding="utf-8") as f: ed = json.load(f)
    text = None
    if caption and os.path.exists(caption):
        with open(caption, encoding="utf-8") as f: text = f.read()
        if len(text.strip()) > IG_LIMIT: print(f"WARNING: the caption has {len(text.strip())} characters, Instagram allows {IG_LIMIT}")
    items = []
    if os.path.exists(manifest):
        try:
            with open(manifest, encoding="utf-8") as f: items = json.load(f).get("items", [])
        except ValueError as e: print(f"WARNING: {manifest} is unreadable ({e}); its rights statuses are shown as missing")
    media = check(ed, items, text); warns = [m for m in media if m["why"]]; notes = [m for m in media if not m["why"] and m["category"] != APPROVED]
    if warns:
        print(f"WARNING: MEDIA RIGHTS - {len(warns)} file(s) to check. Publication continues.")
        for w in warns: show(w)
    if notes:
        print(f"Note: {len(notes)} file(s) with a public-domain or Creative Commons licence stated by the source:")
        for w in notes: show(w)

if __name__ == "__main__": main(*sys.argv[1:4])
