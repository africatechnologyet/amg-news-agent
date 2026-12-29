# Posts one AMG package publicly to TikTok @africamediagroup.et through the TikTok website (editor, 29 Dec 2026).
# TikTok refuses public posts from Composio's unaudited API app, so this drives a Browser Use cloud browser (Composio
# instant account, free) whose saved profile holds the editor's TikTok login. Runs INSIDE COMPOSIO_REMOTE_WORKBENCH,
# in its OWN cell (it uses await), after bin/post_all.py has posted Facebook + Instagram:
#   E, DT = "Morning-Local", "2026-12-29"; import requests
#   exec(requests.get("https://raw.githubusercontent.com/africatechnologyet/amg-news-agent/main/bin/tiktok_web.py").text)
#   print(await tiktok_web(E, DT, TT_PROFILE))          # TT_PROFILE comes from the scheduled task's prompt, never from this repo
# Returns {"tiktok": "<video link>"} when posted. If the profile is signed out it returns {"login": "<live link>"} and keeps
# the browser open 30 min: send the editor the link (sign in himself, QR code easiest, never send passwords to the agent),
# and after he replies "done" run the same cell again; it reuses that browser. dry_run=True only checks the login.
import base64, json, requests, asyncio
try:
    from playwright.async_api import async_playwright
except ImportError:
    import subprocess, sys; subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"]); from playwright.async_api import async_playwright
_TT = globals().get("_TT", {})

def _d(r): return (r or {}).get("data", r) or {}

def _open(profile):
    if _TT.get("id"):
        r, e = run_composio_tool("BROWSER_USE_GET_BROWSER_SESSION", {"session_id": _TT["id"]})
        if _d(r).get("status") == "active": return None
    r, e = run_composio_tool("BROWSER_USE_CREATE_BROWSER_SESSION", {"use_profile": True, "profile_id": profile, "timeout_minutes": 30, "metadata": {"purpose": "amg-tiktok"}})
    s = _d(r)
    if e or not s.get("cdp_url"): return "FAILED browser: %s" % e
    _TT.update(id=s["id"], cdp=s["cdp_url"].replace("https://", "wss://"), live=s["live_url"]); return None

def _close():
    if _TT.get("id"): run_composio_tool("BROWSER_USE_STOP_BROWSER_SESSION", {"session_id": _TT["id"]})
    _TT.clear()

async def tiktok_web(E, DT, profile, dry_run=False):
    err = _open(profile)
    if err: return {"tiktok": err}
    base = "https://raw.githubusercontent.com/africatechnologyet/amg-news-agent/media/editions/AMG_%s_%s" % (E, DT)
    cap = requests.get(base + ".txt", timeout=60).text.strip()[:4000]
    async with async_playwright() as p:
        b = await p.chromium.connect_over_cdp(_TT["cdp"]); c = b.contexts[0]; pg = c.pages[-1] if c.pages else await c.new_page()
        await pg.goto("https://www.tiktok.com/tiktokstudio/upload?from=webapp", timeout=90000); await pg.wait_for_timeout(8000)
        if "/login" in pg.url or not await pg.locator("input[type=file]").count():
            await pg.goto("https://www.tiktok.com/login/qrcode", timeout=60000)
            return {"login": _TT["live"], "note": "signed out: editor signs in at this link (30 min), then rerun this cell"}
        if dry_run:
            _close(); return {"tiktok": "signed in (dry run, nothing posted)"}
        hook = cap.split("\n")[0][:60]
        await pg.goto("https://www.tiktok.com/tiktokstudio/content", timeout=90000); await pg.wait_for_timeout(6000)
        if hook in (await pg.inner_text("body")).replace("\n", " "):
            _close(); return {"tiktok": "already posted (hook found in TikTok Studio posts)"}
        await pg.goto("https://www.tiktok.com/tiktokstudio/upload?from=webapp", timeout=90000); await pg.wait_for_timeout(8000)
        data = requests.get(base + ".mp4", timeout=180).content          # sent in chunks: one big CDP message closes the page
        await pg.evaluate("()=>{window.__amg=[]}")
        for i in range(0, len(data), 1500000):
            await pg.evaluate("(s)=>{const b=atob(s),a=new Uint8Array(b.length);for(let i=0;i<b.length;i++)a[i]=b.charCodeAt(i);window.__amg.push(a)}",
                              base64.b64encode(data[i:i + 1500000]).decode())
        await pg.evaluate("(n)=>{const f=new File(window.__amg,n,{type:'video/mp4'}),i=document.querySelector('input[type=file]'),t=new DataTransfer();t.items.add(f);i.files=t.files;i.dispatchEvent(new Event('change',{bubbles:true}))}",
                          "AMG_%s_%s.mp4" % (E, DT))
        for _ in range(30):                                                # wait for "Uploaded"
            await pg.wait_for_timeout(4000)
            if "Uploaded" in await pg.inner_text("body"): break
        else: return {"tiktok": "FAILED: upload did not finish; check the live view %s" % _TT["live"]}
        try: await pg.get_by_text("Got it").click(timeout=3000)
        except Exception: pass
        ed = pg.locator("div[contenteditable=true]").first
        await ed.click(); await pg.keyboard.press("Control+A"); await pg.keyboard.press("Backspace"); await pg.keyboard.insert_text(cap)
        await pg.wait_for_timeout(2000); await pg.keyboard.press("Escape")
        body = await pg.inner_text("body")
        if "Everyone" not in body: return {"tiktok": "FAILED: 'Who can see' is not Everyone; check %s" % _TT["live"]}
        await pg.locator("button:has-text('Post')").filter(has_not_text="draft").last.click(timeout=15000); await pg.wait_for_timeout(8000)
        try: await pg.get_by_role("button", name="Post now").click(timeout=4000); await pg.wait_for_timeout(6000)
        except Exception: pass
        await pg.goto("https://www.tiktok.com/tiktokstudio/content", timeout=90000); await pg.wait_for_timeout(8000)
        links = await pg.eval_on_selector_all("a[href*='/video/']", "els=>[...new Set(els.map(e=>e.href))]")
        posted = hook in (await pg.inner_text("body")).replace("\n", " ")
    _close()
    return {"tiktok": (links[0] if links else "posted") if posted else "FAILED: post not found in TikTok Studio"}
