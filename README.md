# AMG 3D satellite explainer (separate from the news code on main)
One-topic explainers, 9:16. Never used by the scheduled news editions.
Engine: doorlessai/explainer-video (MIT, see LICENSE) + AMG scene `styles/amg-sat/demo/index.html`.
Paths inside tools/ assume /home/claude/ev/{repo,out,sat}: put this branch at `repo`, copy tools to `out`/`sat`.
1. `npm install` here (needs Chrome and ffmpeg). Script approved by the editor BEFORE any voice or render.
2. Imagery: edit boxes in tools/fetch.py (L0 wide ... L4 close), then fetch2.py (globe) and prep2.py
   (needs Natural Earth ne_10m_admin_0_countries.geojson at /tmp/c.json). All sources free; keep the EOX/NASA credit on the end card.
3. Voice: editor's recording or ElevenLabs AMG Narrator Native. tools/fa.py = exact word times (torchaudio MMS_FA); align.py = quick estimate.
4. In index.html change: route points, camera keys `C`, pins/labels, `warp.json` (real time -> story time), DUR.
5. Check ONE sheet of stills (tools/sheet.mjs) and show the editor voice + subtitle style before rendering.
6. Render without subtitles in 4.5 s parts, 2 at a time (r.mjs, run.sh); 40 s takes ~25 min on 2 CPUs at full 3D resolution.
   `renderer.setSize(W*.75, H*.75)` renders the 3D at 75% (labels stay sharp) and is faster.
7. Subtitles are a separate pass (subs.py -> .ass, ffmpeg `ass=` with fontsdir=fonts): max 2 words, regular weight, red on a light glass plate, no black stroke.
8. Sound: `python3 core/audio/mix_master.py --bgm docu_drone --events-json ... --voice ...`.
Keep explainers near 40 s, and make sure the hook's question is answered inside the video.
