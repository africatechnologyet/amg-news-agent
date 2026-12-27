# AMG posting rules (read only after the editor says yes)

## 6b. Posting — only after the editor replies yes
All through Composio. Facebook Page Africa Media Group (page_id 301722077326075), Instagram @africamediagroup.et
(ig_user_id 29512221421772586), TikTok @africamediagroup.et. No other platform unless he connects it and asks. If a
toolkit has no active connection, send him the COMPOSIO_MANAGE_CONNECTIONS link and wait.
1. Ask: "Post this to Instagram, TikTok and the Africa Media Group Facebook Page now?"
2. Host the file: push "<OUT> IG.mp4" to the orphan `media` branch (never main) as `editions/AMG_<Morning|Evening>_<date>.mp4`;
   URL `https://raw.githubusercontent.com/africatechnologyet/amg-news-agent/media/editions/<file>`.
3. Post each edition ONCE (one edition went out three times on 15 Dec and every copy did worse): check the Page's last post first.
   Facebook: FACEBOOK_CREATE_VIDEO_POST (page_id, file_url, title, description = caption). Instagram:
   INSTAGRAM_POST_IG_USER_MEDIA (media_type REELS, share_to_feed true, video_url, caption), then
   INSTAGRAM_POST_IG_USER_MEDIA_PUBLISH (max_wait_seconds 240). TikTok: public posting is refused (Composio's app is not
   audited) — TIKTOK_UPLOAD_VIDEO with the file staged by upload_local_file in COMPOSIO_REMOTE_WORKBENCH, publish false;
   it lands in his TikTok inbox to publish (Everyone, comments on). Tell him.
4. Send all post links (FACEBOOK_GET_PAGE_VIDEOS permalink_url, INSTAGRAM_GET_IG_MEDIA permalink).
**Caption:** line 1 = a hook about the top story (short Amharic question or striking fact, e.g. "ቡድን ሰባት ስለ
ኢትዮጵያ–ሱዳን ድንበር ምን አለ? 👇"), never the brand or date; neutral, claims attributed. Line 2 "የአፍሪካ ሚዲያ ግሩፕ ·
<edition> · <date>". Then the story list, sources, image credits, "👉 ፎሎው ያድርጉ · ለወዳጆችዎ ሼር ያድርጉ" and #Ethiopia
#ኢትዮጵያ #AMGNews #AfricaMediaGroup #EthiopianNews #Amharic #ዜና. No AI line anywhere (screen, caption, AI flags). Do not
name the editor on screen unless he asks.
**Story clips:** after the edition is posted, offer the 10–15 s single-story clips as extra posts through the day (4–6
posts/day in all), each with its own caption; post only the ones he picks.
Facebook first (it reaches far more Ethiopians than Instagram). Once AMG has a Telegram channel, post there too.

## One-call posting (25 Dec 2026)
Two packages per edition (27 Dec 2026): run everything below once with E = "<Morning|Evening>-Local" and once with E = "<Morning|Evening>-International".
`bin/host.sh <E> <date>` (phase 2) puts the IG video AND the caption (`bin/caption.py`, from edition.json + its "hook")
on the media branch. After yes, ONE COMPOSIO_REMOTE_WORKBENCH cell:
```python
E, DT = "Evening", "2026-12-25"; import requests; exec(requests.get("https://raw.githubusercontent.com/africatechnologyet/amg-news-agent/main/bin/post_all.py").text)
```
It checks the last FB post (no duplicate), posts FB, creates + publishes the IG reel, stages the TikTok inbox draft and
prints only {facebook, instagram, tiktok} links/status. On a FAILED line, fix that platform alone; never rerun the whole
cell (Facebook and Instagram would post twice). TikTok public direct post is refused for Composio's unaudited app
(`unaudited_client_can_only_post_to_private_accounts`, tested 25 Dec 2026): inbox only, the editor publishes in the app.
