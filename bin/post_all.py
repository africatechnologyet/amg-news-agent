# Runs INSIDE COMPOSIO_REMOTE_WORKBENCH (uses its helpers). One cell posts everything and prints only the links:
#   E, DT = "Evening", "2026-12-25"; import requests; exec(requests.get("https://raw.githubusercontent.com/africatechnologyet/amg-news-agent/main/bin/post_all.py").text)
# Reads video + caption that bin/host.sh put on the media branch. Posts each platform ONCE (skips if the last post starts with the hook).
import requests, json
BASE = "https://raw.githubusercontent.com/africatechnologyet/amg-news-agent/media/editions/AMG_%s_%s" % (E, DT)
URL, CAP = BASE + ".mp4", requests.get(BASE + ".txt", timeout=60).text.strip()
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
p = "/home/user/v.mp4"; open(p, "wb").write(requests.get(URL, timeout=120).content); up, err = upload_local_file(p)
if err: res["tiktok"] = "FAILED staging: %s" % err
else:
    r, e = run_composio_tool("TIKTOK_UPLOAD_VIDEO", {"file_to_upload": {"name": "AMG_%s_%s.mp4" % (E, DT), "mimetype": "video/mp4", "s3key": up["s3key"]}, "publish": False})
    res["tiktok"] = "inbox draft " + str(d(r).get("publish_id")) if not e else "FAILED: %s" % e
print(json.dumps(res, ensure_ascii=False))
