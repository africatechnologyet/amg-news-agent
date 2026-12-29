"""Checks and repairs edition.json before a build. Returns (fixed_edition, warnings); raises ValueError on fatal problems."""
import re, os, pickle
HERE = os.path.dirname(os.path.abspath(__file__))
def media_key(d):  # same clip/photo whatever the search words: "<source>:<id>"
    if "id" in d: return next(x for x in d if x not in ("id", "credit", "start")) + ":" + str(d["id"])
    return __import__("json").dumps(d, sort_keys=True)

PIC_KINDS = {"map", "debt", "border", "clinic", "airport", "health", "grads", "power", "money"}
COUNTRY_IDS = set(pickle.load(open(os.path.join(HERE, "assets", "countries50.pkl"), "rb")).keys())
BADGES = ("tank", "drone", "missile", "virus", "money", "ban_money", "bank", "ball", "house", "factory", "phone", "doc", "alarm", "people", "plane", "power", "shield", "vote", "water", "food")
FLAG_IDS = {"231", "232", "262", "706", "404", "729", "887", "818", "728", "682", "784", "800"}
REQ = ["tag", "l1", "l2", "lon", "lat", "span", "hi", "src", "body", "pill", "detail", "loc", "narration"]

def check(ed):
    w = []
    if ed.get("edition") not in ("morning", "evening"): raise ValueError("edition must be 'morning' or 'evening'")
    ed.setdefault("narration", {}).setdefault("outro", "ከአፍሪካ ሚዲያ ግሩፕ። መልካም ግዜ።")  # defaults keep edition.json short
    ed.setdefault("intro_map", [38.5, 9.5, 34, ["231"]]); ed.setdefault("subtitles", True)
    if ed.setdefault("look", "flight") not in ("classic", "flight"): w.append(f"look '{ed['look']}' unknown, using flight"); ed["look"] = "flight"
    flight = ed["look"] == "flight"
    if ed.get("package") not in (None, "local", "international"): raise ValueError("package must be 'local' or 'international'")
    for k in (("intro", "outro") if ed.get("intro") else ("outro",)):
        if not ed.get("narration", {}).get(k): raise ValueError(f"narration.{k} missing")
    st = ed.get("stories") or []
    if not 1 <= len(st) <= 10: raise ValueError(f"need 1-10 stories, got {len(st)}")
    if len(st) < 4: w.append(f"only {len(st)} stories (target 5-6)")
    if len(st) > 7: w.append(f"{len(st)} stories (target 5-6, editions ~60-75 s: viewers leave fast)")
    ed.setdefault("source_rows", []); ed.setdefault("region_label", "ከኢትዮጵያ")
    if len(ed["source_rows"]) > 4: w.append("more than 4 source_rows: extra rows cut"); ed["source_rows"] = ed["source_rows"][:4]
    for i, s in enumerate(st, 1):
        s.setdefault("pill", "ሪፖርት"); s.setdefault("detail", " "); s.setdefault("num", None)
        miss = [k for k in REQ if k not in s or s[k] in ("", None, [])]
        if miss: raise ValueError(f"story {i}: missing {miss}")
        s["hi"] = [str(h).zfill(3) for h in s["hi"]]
        bad = [h for h in s["hi"] if h not in COUNTRY_IDS]
        if bad: w.append(f"story {i}: unknown country ids {bad} removed"); s["hi"] = [h for h in s["hi"] if h in COUNTRY_IDS]
        if not s["hi"]: s["hi"] = ["231"]
        if s.get("flag") not in (None, ""):
            raw = str(s["flag"]); s["flag"] = raw.zfill(3) if raw.isdigit() else raw
            if s["flag"] not in FLAG_IDS: w.append(f"story {i}: flag '{raw}' is not a drawn flag id, pin shown without a flag"); s["flag"] = ""
        elif s["hi"][0] not in FLAG_IDS and not flight: w.append(f"story {i}: no flag drawing for {s['hi'][0]}, pin shown without a flag")
        if not (-180 <= float(s["lon"]) <= 180 and -70 <= float(s["lat"]) <= 75): raise ValueError(f"story {i}: bad lon/lat")
        s["span"] = min(max(float(s["span"]), 0.08), 120)
        if s.get("pic") not in PIC_KINDS:
            w.append(f"story {i}: pic '{s.get('pic')}' unknown, using 'debt'"); s["pic"] = "debt"
        s.setdefault("cap", s["tag"])
        for k, lim in (("l1", 24), ("l2", 24)):
            if len(s[k]) > lim: w.append(f"story {i}: {k} is {len(s[k])} chars (>{lim}), font will shrink")
        if isinstance(s["loc"], str): s["loc"] = [s["loc"], ""]
        if len(s["loc"]) < 2: s["loc"] = list(s["loc"]) + [""]
        if isinstance(s["body"], str):  # short form: "text *key phrase* text"
            s["body"] = [[x, i_ % 2] for i_, x in enumerate(s["body"].split("*")) if x]
        if sum(len(t) for t, _ in s["body"]) > 80: w.append(f"story {i}: card body long (>80 chars)")
        n = s.get("num")
        if n:
            if not (isinstance(n, list) and len(n) == 4 and isinstance(n[1], (int, float))): raise ValueError(f"story {i}: num must be [prefix, number, suffix, caption]")
        else: s["num"] = None
        if s.get("badge") and s["badge"] not in BADGES: w.append(f"story {i}: badge '{s['badge']}' unknown, plain pin used"); s.pop("badge")
        if s.get("fx") and s["fx"] not in ("blast", "strike"): w.append(f"story {i}: fx '{s['fx']}' unknown, ignored"); s.pop("fx")
        if s.get("fact") and not (isinstance(s["fact"], list) and len(s["fact"]) == 2 and all(isinstance(x, str) and x for x in s["fact"])): w.append(f"story {i}: fact must be [caption, text], ignored"); s.pop("fact")
        ic = s.get("icons")
        if ic is not None:
            if not isinstance(ic, dict) or not n or not isinstance(ic.get("n"), int) or not 1 <= ic["n"] <= 80: w.append(f"story {i}: icons need a num and n from 1 to 80, ignored"); s.pop("icons")
            else:
                if ic.setdefault("kind", "person") not in ("person", "house", "soldier", "truck", "tree"): w.append(f"story {i}: icons kind '{ic['kind']}' unknown, using person"); ic["kind"] = "person"
                if ic["n"] != n[1] and not ic.get("note"): w.append(f"story {i}: {ic['n']} icons for {n[1]} - add a note saying what one icon stands for")
        if s.get("link") and len(s["link"]) < 2: raise ValueError(f"story {i}: link must be [lon, lat, label, sub]")
        for p_ in s.get("people", []):
            if p_.get("status") not in (None, "", "attending", "video", "down", "denied"): w.append(f"story {i}: people status '{p_.get('status')}' unknown")
        q = s.get("quote")
        if q:
            if not q.get("text") or not q.get("name"): raise ValueError(f"story {i}: quote needs name and text")
            if len(q["text"].split()) > 30: w.append(f"story {i}: quote over 30 words, card shows ~5 lines")
        if s.get("say"):
            import voice
            if voice.collapse(s["say"]).replace("፣", "").split() != voice.collapse(s["narration"]).replace("፣", "").split():
                w.append(f"story {i}: 'say' differs from narration beyond gemination marks - say ignored"); s.pop("say")
        if re.search(r"\d", s["narration"]): w.append(f"story {i}: narration has digits - write numbers as Amharic words")
        nw = len(s["narration"].split())
        if nw > 40: w.append(f"story {i}: narration {nw} words (target 15-25), scene gets long")
    # conflict stories: no stock b-roll (TikTok bans old/unrelated footage shown as the current event)
    for i, s in enumerate(st, 1):
        if s.get("conflict") and not s.get("quote") and not s.get("people") and not (s.get("video") or {}).get("file"):
            # editor (25 Dec 2026): stock never stands in for a conflict; a real news photo/clip ("file", any outlet or Telegram) is shown
            real = (s.get("photo") or {}).get("file")
            if s.get("video") or (s.get("photo") and not real): w.append(f"story {i}: conflict story - stock video/photo dropped, {'news photo' if real else 'map'} shown")
            s.pop("video", None)
            if not real: s.pop("photo", None); s["pic"] = "map"
    # editor's rule (16 Dec 2026): every story shows a different picture - no repeated clip, photo or illustration
    import json as _j
    seen = {}
    for i, s in enumerate(st, 1):
        if s.get("quote") or s.get("people"): continue  # cards with their own content are unique
        if s.get("video"): key = "video " + _j.dumps(s["video"], sort_keys=True)
        elif s.get("photo"): key = "photo " + _j.dumps(s["photo"], sort_keys=True)
        elif s["pic"] == "map": continue  # each story's map is its own location
        else: key = "illustration '" + s["pic"] + "'"
        if key in seen: w.append(f"story {i}: same picture as story {seen[key]} ({key}) - give each story a different video/photo/pic")
        else: seen[key] = i
    # editor (25 Dec 2026): no picture used in an earlier edition (list kept on the media branch by bin/host.sh)
    try:
        import subprocess as _sp, os as _os
        _r = _os.path.dirname(_os.path.abspath(__file__))
        _sp.run(["git", "-C", _r, "fetch", "-q", "--depth", "1", "origin", "media"], timeout=60, capture_output=True)
        used = set(_sp.run(["git", "-C", _r, "show", "FETCH_HEAD:editions/used_media.txt"], capture_output=True, text=True, timeout=30).stdout.split("\n"))
    except Exception: used = set()
    for i, s in enumerate(st, 1):
        for k in ("video", "photo"):
            if s.get(k) and (k + " " + media_key(s[k])) in used:
                w.append(f"story {i}: this {k} was used in an earlier edition - pick another or use \"pic\": \"map\"")
    return ed, w
