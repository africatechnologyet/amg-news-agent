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
   INSTAGRAM_POST_IG_USER_MEDIA_PUBLISH (max_wait_seconds 240). TikTok (editor, 29 Dec 2026): PUBLIC post through the
   TikTok website with bin/tiktok_web.py (see below). Never the TikTok API inbox any more (it doubled posts).
4. Send all post links (FACEBOOK_GET_PAGE_VIDEOS permalink_url, INSTAGRAM_GET_IG_MEDIA permalink, TikTok video link).
**Caption:** line 1 = a hook about the top story (short Amharic question or striking fact, e.g. "ቡድን ሰባት ስለ
ኢትዮጵያ–ሱዳን ድንበር ምን አለ? 👇"), never the brand or date; neutral, claims attributed. Line 2 "የአፍሪካ ሚዲያ ግሩፕ ·
<edition> · <date>". Then the story list, sources, image credits, "👉 ፎሎው ያድርጉ · ለወዳጆችዎ ሼር ያድርጉ" and #Ethiopia
#ኢትዮጵያ #AMGNews #AfricaMediaGroup #EthiopianNews #Amharic #ዜና. No AI line anywhere (screen, caption, AI flags). Do not
name the editor on screen unless he asks.
**Story clips:** after the edition is posted, offer the 10–15 s single-story clips as extra posts through the day (4–6
posts/day in all), each with its own caption; post only the ones he picks.
Facebook first (it reaches far more Ethiopians than Instagram). Once AMG has a Telegram channel, post there too.

## Media rights before posting (editor, 29 Dec 2026)
Photos and videos from any news outlet, agency or public Telegram channel may be in an edition (AGENT.md, Media sources and rights). Missing, unknown
or `needs_permission` rights are warnings (outlets on the permission register, permissions.json, are cleared): they never stop bin/host.sh or the posting cells. When you ask the editor to post, include
the MEDIA RIGHTS warnings bin/host.sh printed. A warning is not a permission, and a post going out does not make a file cleared.
The build checks below (BUILD id, hashes, one post per edition) are separate and still stop a wrong or unfinished edition.

## One-call posting (25 Dec 2026)
Two packages per edition (27 Dec 2026): run everything below once with E = "<Morning|Evening>-Local" and once with E = "<Morning|Evening>-International".
`bin/host.sh <E> <date>` (phase 2) puts the IG video AND the caption (`bin/caption.py`, from edition.json + its "hook")
on the media branch. After yes, ONE COMPOSIO_REMOTE_WORKBENCH cell:
```python
E, DT, BUILD = "Evening", "2026-12-25", "<BUILD= line of bin/host.sh>"; import requests; exec(requests.get("https://raw.githubusercontent.com/africatechnologyet/amg-news-agent/main/bin/post_all.py").text)
```
BUILD is the id printed by the last successful `bin/host.sh` of this edition. "NOT POSTED: …" means that build is not the one hosted: a
rebuild takes the earlier build back, so after a failed build or host.sh nothing can be posted until both succeed again. Never look for
a way around it. Only "hook" may be edited after a build; any other change to the edition file needs a rebuild.
It checks the last FB post (no duplicate), posts FB, creates + publishes the IG reel and prints only {facebook,
instagram} links/status. On a FAILED line, fix that platform alone; never rerun the whole cell (Facebook and Instagram
would post twice).

## TikTok through the website (editor, 29 Dec 2026)
The TikTok API refuses public posts from Composio's unaudited app (`unaudited_client_can_only_post_to_private_accounts`,
tested 25 and 29 Dec 2026). So TikTok is posted on tiktok.com/tiktokstudio/upload from a Browser Use cloud browser
(Composio instant account, free) whose saved profile holds the editor's TikTok login. The profile id is in the scheduled
task's prompt as TT_PROFILE — never write it into this public repo. Then, in its OWN workbench cell (it uses await):
```python
E, DT, BUILD = "Morning-Local", "2026-12-29", "<BUILD= line of bin/host.sh>"; TT_PROFILE = "<from the task prompt>"; import requests
exec(requests.get("https://raw.githubusercontent.com/africatechnologyet/amg-news-agent/main/bin/tiktok_web.py").text)
print(await tiktok_web(E, DT, TT_PROFILE, BUILD))
```
- `{"tiktok": "<link>"}` = posted, Everyone, comments on, full caption. It skips a package whose hook is already in
  TikTok Studio's post list. TikTok shows "Content under review" for a few minutes; that is normal.
- `{"login": "<live link>"}` = the profile is signed out. Send the editor the link (it stays open 30 min): he signs in
  himself, QR code easiest (app → Profile → ☰ → My QR code → scan icon, then Confirm on the phone). Never ask for or
  accept his password. After he replies "done", run the same cell again (it reuses that browser).
- On any FAILED line, do not post again blindly: open TikTok Studio's post list first (a post may have gone through).
- `dry_run=True` only checks the login and posts nothing.
