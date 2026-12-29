#!/usr/bin/env python3
"""Post caption from edition.json (AGENT.md 6b): bin/caption.py [edition.json [RENDERED_media.json]] > caption.txt. Needs "hook" in edition.json.
With the build record (bin/host.sh passes it) picture credits cover exactly the media shown, with full Creative Commons attributions."""
import json, sys, os, datetime
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import ethdate, rights, validate
ed = validate.check(json.load(open(sys.argv[1] if len(sys.argv) > 1 else "edition.json")))[0]  # same picks as the build
d = ethdate.labels(datetime.date.fromisoformat(ed["date_iso"]))["date_short"]
PKG = {"local": " · የሀገር ውስጥ", "international": " · ዓለም አቀፍ"}
NUM = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
CRED = {"pixabay": "Pixabay", "pixabay_photo": "Pixabay", "pexels": "Pexels", "pexels_photo": "Pexels", "coverr": "Coverr",
        "mixkit": "Mixkit", "unsplash": "Unsplash", "commons": "Wikimedia Commons", "commons_file": "Wikimedia Commons",
        "commons_video": "Wikimedia Commons", "nasa": "NASA", "archive": "Internet Archive", "eu_av": "© European Union",
        "flickr": "Flickr", "openverse": "Openverse"}
rec = json.load(open(sys.argv[2], encoding="utf-8")) if len(sys.argv) > 2 and os.path.exists(sys.argv[2]) else None
srcs, creds, full = [], [], []
for s in ed["stories"]:
    for x in s["src"].split(" · "):
        x = x.split(" (")[0]
        if x not in srcs: srcs.append(x)
for s in (rec or ed)["stories"]:
    for k in rights.shown(s) if rec else ("video", "photo"):
        r = s.get(k + "_rights") or {}
        if rights.needs_attribution(r) and rights.attribution(r) not in full: full.append(rights.attribution(r))
        for key, v in (s.get(k) or {}).items():
            c = v and ((s[k].get("credit") or s.get(k + "_credit")) if key == "file" else CRED.get(key))
            if c and c not in creds: creds.append(c)
out = [ed["hook"], f"የአፍሪካ ሚዲያ ግሩፕ · {'አመሻሽ' if ed['edition'] == 'evening' else 'ማለዳ'}{PKG.get(ed.get('package'), '')} · {d}", ""]
out += [f"{NUM[i]} {s['l1']} {s['l2'].rstrip('።')}" for i, s in enumerate(ed["stories"])]
out += ["", "ምንጮች፦ " + " · ".join(srcs)] + (["ምስሎች፦ " + " · ".join(creds)] if creds else []) + ["• " + x for x in full]
out += ["", "👉 ፎሎው ያድርጉ · ለወዳጆችዎ ሼር ያድርጉ", "#Ethiopia #ኢትዮጵያ #AMGNews #AfricaMediaGroup #EthiopianNews #Amharic #ዜና"]
print("\n".join(out))
