# Runs INSIDE COMPOSIO_REMOTE_WORKBENCH (uses its helpers). One cell posts everything and prints only the links:
#   E, DT, BUILD = "Evening", "2026-12-25", "<BUILD= line of bin/host.sh>"; import requests; exec(requests.get("https://raw.githubusercontent.com/africatechnologyet/amg-news-agent/main/bin/post_all.py").text)
# Reads video + caption that bin/host.sh put on the media branch, only if they are exactly build BUILD. Posts each platform ONCE (skips if the last post starts with the hook).
import hashlib, json, re, requests
def _hosted(E, DT, BUILD):
    """(video URL, caption, video) of exactly this finished build, all from one commit of the media branch, or an error."""
    repo = "africatechnologyet/amg-news-agent"; name = "AMG_%s_%s" % (E, DT)
    def get(u): r = requests.get(u, timeout=180); r.raise_for_status(); return r
    refs = get("https://github.com/%s.git/info/refs?service=git-upload-pack" % repo).text  # never cached, unlike raw links to a branch
    base = "https://raw.githubusercontent.com/%s/%s/editions/%s" % (repo, re.search(r"([0-9a-f]{40}) refs/heads/media\b", refs)[1], name)
    m = requests.get(base + ".json", timeout=60)
    if m.status_code == 404: raise RuntimeError("NOT POSTED: no finished build of %s is hosted (never published, or withdrawn by a rebuild)" % name)
    m.raise_for_status(); m = m.json()
    if not BUILD or m.get("ready") is not True or (m.get("edition"), m.get("date"), m.get("build")) != (E, DT, BUILD):
        raise RuntimeError("NOT POSTED: hosted build is %s, asked for %s: use the BUILD= line of the last bin/host.sh run" % (m.get("build"), BUILD))
    cap, video = get(base + ".txt").content, get(base + ".mp4").content
    if (hashlib.sha256(cap).hexdigest(), hashlib.sha256(video).hexdigest()) != (m.get("caption_sha256"), m.get("video_sha256")):
        raise RuntimeError("NOT POSTED: the hosted video or caption does not belong to build %s" % BUILD)
    return base + ".mp4", cap.decode("utf-8").strip(), video
URL, CAP, _ = _hosted(E, DT, globals().get("BUILD"))  # raises before anything is posted
HOOK = CAP.split("\n")[0]; PAGE, IG = "301722077326075", "29512221421772586"; res = {}
def d(r): return (r or {}).get("data", r) or {}
r, e = run_composio_tool("FACEBOOK_GET_PAGE_POSTS", {"page_id": PAGE, "limit": 1, "fields": "id,message,permalink_url"})
last = (d(r).get("data") or [{}])[0]
if (last.get("message") or "").startswith(HOOK): res["facebook"] = "already posted: " + str(last.get("permalink_url"))
else:
    r, e = run_composio_tool("FACEBOOK_CREATE_VIDEO_POST", {"page_id": PAGE, "file_url": URL, "title": HOOK, "description": CAP})
    vid = d(r).get("id"); res["facebook"] = ("https://www.facebook.com/reel/%s/" % vid) if vid else "FAILED: %s" % e
r, e = run_composio_tool("INSTAGRAM_POST_IG_USER_MEDIA", {"ig_user_id": IG, "media_type": "REELS", "share_to_feed": True, "video_url": URL, "caption": CAP})
cid = d(r).get("id")
if cid:
    r, e = run_composio_tool("INSTAGRAM_POST_IG_USER_MEDIA_PUBLISH", {"ig_user_id": IG, "creation_id": cid, "max_wait_seconds": 150})
    mid = d(r).get("id")
    if mid:
        r, e2 = run_composio_tool("INSTAGRAM_GET_IG_MEDIA", {"ig_media_id": mid, "fields": "permalink"}); res["instagram"] = d(r).get("permalink", mid)
    else: res["instagram"] = "FAILED publish: %s (container %s — do not recreate before checking the profile)" % (e, cid)
else: res["instagram"] = "FAILED container: %s" % e
res["tiktok"] = "next cell: bin/tiktok_web.py (TikTok website, public)"
print(json.dumps(res, ensure_ascii=False))
