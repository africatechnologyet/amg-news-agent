"""When each card is on screen in the "flight" look (used by flight.py for the picture and sfx.py for the sounds)."""
FLY = 1.15       # camera flight from the previous story's place (s)
SPACE = 1.7      # story 1: the fall from space to the country (s)
DIVE = 1.3       # length of the dive from the whole country down to the place (s)
def dive_at(first): return SPACE + 1.7 if first else FLY + 1.5
def plan(st, dur, first):
    """[(kind, t0, t1)] in scene seconds. kinds: num, src, pic (clip/photo/quote/people). Several cards share the story's time."""
    pic = bool(st.get("video_path") or st.get("photo_path") or st.get("quote") or st.get("people"))
    kinds = ["src"] + (["pic"] if pic else []) + (["num"] if st.get("num") else [])
    if first and "num" in kinds: kinds = ["num"] + kinds[:-1]      # story 1: the key fact is there from the first frame
    if st.get("fact"): kinds.append("fact")                        # optional ["caption", "2-4 words"] in big type
    t0 = 0.0 if first else 0.95; end = dur - 0.35
    wt = {"src": 1.15, "pic": 1.25, "num": 1.0, "fact": 1.0}; tot = sum(wt[k] for k in kinds); out = []
    for k in kinds:
        d = (end - (0.0 if first else 0.95)) * wt[k] / tot
        out.append((k, t0, t0 + d)); t0 += d
    return out
