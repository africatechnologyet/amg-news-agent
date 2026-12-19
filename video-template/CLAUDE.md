# AMG video template — quick rules (read this, skip the rest unless needed)

- Make an edition: copy `stories/2026-12-19-evening.json`, edit scenes, run `python3 render.py stories/<file>.json`.
- Check first: `--stills t1,t2,...` → one contact sheet; then render once.
- Narration audio: put files in `media/`, set scene `"audio"`; length follows audio.
- Rules: contested area = Tigray (default); photo card above map (map cy auto 1390); subtitles 2 words, y 1560, none in outro; each story a different photo/clip with credit; no media outlet named in narration.
- Fields: see README.md table. Free photos: Wikimedia via thumb.wikimedia.org (upload.wikimedia.org is rate-limited here).
- Renderer needs Chrome + playwright + ffmpeg (~0.2 s/frame; 90 s video ≈ 8 min → run in background).
