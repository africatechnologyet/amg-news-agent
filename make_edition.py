"""AMG edition builder: python3 make_edition.py edition.json OUTPUT.mp4
Builds narration (ElevenLabs or fallback), renders scenes, mixes music+sfx+voice."""
import sys, os, json, subprocess, shutil, datetime
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import voice, ethdate, validate, release
PKG_OPENERS = {"local": "የሀገር ውስጥ ዜናዎች", "international": "ዓለም አቀፍ ዜናዎች"}  # editor, 27 Dec 2026: two separate videos
OPENERS = {"morning": "የኢትዮጵያ ማለዳ ዜናዎች", "evening": "የኢትዮጵያ አመሻሽ ዜናዎች"}  # editor, 19 Dec 2026

def main(src, out):
    record = os.path.splitext(out)[0] + "_media.json"  # the "finished build" record (release.py): gone until this build has succeeded
    if os.path.exists(record): os.remove(record)
    work = os.environ.setdefault("AMG_WORK", "/tmp/amg_work")
    if os.path.exists(work): shutil.rmtree(work)
    os.makedirs(work)
    ed = json.load(open(src)); build, source = release.new_id(), release.source_hash(ed)
    ed, warns = validate.check(ed)
    for wmsg in warns: print('WARNING:', wmsg)
    if "date_short" not in ed:
        ed.update(ethdate.labels(datetime.date.fromisoformat(ed.get("date_iso", str(datetime.date.today())))))
    ed.setdefault("intro_l1", "የጠዋት" if ed.get("edition") == "morning" else "የምሽት"); ed.setdefault("intro_l2", "ዜና")
    # editor, 19 Dec 2026: every edition opens with "የኢትዮጵያ ማለዳ ዜናዎች" (morning) / "የኢትዮጵያ አመሻሽ ዜናዎች" (evening):
    # spoken as the first words of story 1 and shown as the on-screen hook (or as the intro scene if "intro" is true)
    opener = ed.get("opener") or PKG_OPENERS.get(ed.get("package")) or OPENERS.get(ed.get("edition"), "")
    if opener:
        if ed.get("intro"):
            ed["narration"].setdefault("intro", opener + "።"); ed["intro_l1"], ed["intro_l2"] = opener.rsplit(" ", 1)
        else:
            # editor, 20 Dec 2026 (Facebook retention data): the opener is shown on screen only; the voice starts on the
            # first headline. Set "speak_opener": true in edition.json to say it aloud again.
            if ed.get("speak_opener"):
                s0 = ed["stories"][0]
                if not s0["narration"].startswith(opener): s0["narration"] = opener + "። " + s0["narration"]
                if s0.get("say") and not s0["say"].startswith(opener): s0["say"] = opener + "። " + s0["say"]
            ed["hook"] = opener
    for st in ed["stories"]: st.setdefault("date", ed["date_short"])
    import photos
    for i, st in enumerate(ed["stories"]):
        if st.get("video") and not st.get("quote"):
            try:
                got = photos.fetch_video(st["video"], work)
                if got:
                    st["video_path"], st["video_credit"], page, st["video_rights"] = got
                    if any(st["video"].get(k) for k in ("pixabay", "pexels", "coverr", "mixkit", "nasa")) and not st["video_credit"].startswith("ምስል"):
                        st["video_credit"] = "ምስል · " + st["video_credit"].replace("ቪዲዮ: ", "")  # stock clip label (editor, 20 Dec 2026: "ምስል")
                    if page: ed.setdefault("source_urls", []).append(page)
                    continue
                print(f"WARNING: story {i+1}: video not usable, trying the photo")
            except Exception as e: print(f"WARNING: story {i+1}: video failed ({e}), trying the photo")
        if st.get("photo") and not st.get("quote"):
            try:
                got = photos.fetch(st["photo"], work)
                if got:
                    st["photo_path"], st["photo_credit"], page, st["photo_rights"] = got
                    if st.get("conflict") and not st["photo"].get("file"): st["photo_credit"] = "ፋይል ፎቶ · " + st["photo_credit"]  # place photo, not the event
                    if page: ed.setdefault("source_urls", []).append(page)
                else: print(f"WARNING: story {i+1}: no usable photo found, using the illustration")
            except Exception as e: print(f"WARNING: story {i+1}: photo failed ({e}), using the illustration")
    json.dump(ed, open(os.path.join(work, "edition.json"), "w"), ensure_ascii=False)
    use_intro = bool(ed.get("intro", False))  # default: no intro scene, the video opens on story 1 (3-second hook)
    names = (["intro"] if use_intro else []) + [str(i) for i in range(len(ed["stories"]))] + ["outro"]
    nr = ed["narration"]
    lines = {"intro": (nr.get("intro", ""), nr.get("intro_say")), "outro": (nr["outro"], nr.get("outro_say"))}
    for i, st in enumerate(ed["stories"]): lines[str(i)] = (st["narration"], st.get("say"))
    vsrc = voice.make_voice({n: lines[n] for n in names}, work); print("voice:", vsrc)
    durs, vlen = {}, {}
    for n in names:
        L = voice.length(os.path.join(work, f"voice_{n}.wav")); vlen[n] = L
        base, pad = (4.0, 0.8) if n == "intro" else (4.0, 1.6) if n == "outro" else (6.5, 1.2)
        durs[n] = round(max(base, L + pad) * 30) / 30
    json.dump(durs, open(os.path.join(work, "durs.json"), "w"))
    json.dump(vlen, open(os.path.join(work, "vlen.json"), "w"))  # for subtitle timing
    env = dict(os.environ)
    def rend(n): subprocess.run([sys.executable, os.path.join(HERE, "render.py"), "video", n], check=True, env=env)
    with ThreadPoolExecutor(int(os.environ.get("AMG_JOBS", str(max(2, os.cpu_count() or 2))))) as ex: list(ex.map(rend, names))
    with open(os.path.join(work, "list.txt"), "w") as f:
        for n in names: f.write(f"file 'scenes/{n}.mp4'\n")
    run = lambda *a: subprocess.run(list(a), check=True, cwd=work)
    run("ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", "list.txt", "-c", "copy", "video.mp4")
    run(sys.executable, os.path.join(HERE, "music.py")); run(sys.executable, os.path.join(HERE, "sfx.py"))
    inputs, filt, acc = [], [], 0
    for k, n in enumerate(names):
        off = acc + 0.5; acc += durs[n]  # voice starts with the typed headline
        inputs += ["-i", f"voice_{n}.wav"]; filt.append(f"[{k}:a]adelay={int(off*1000)}|{int(off*1000)},apad[v{k}]")
    filt.append("".join(f"[v{k}]" for k in range(len(names))) + f"amix=inputs={len(names)}:normalize=0,atrim=0:{acc}[voice]")
    run("ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", ";".join(filt), "-map", "[voice]", "-ac", "2", "voice.wav")
    vg = "2.6" if vsrc.startswith("espeak") else "1.3"
    run("ffmpeg", "-y", "-v", "error", "-i", "video.mp4", "-i", "voice.wav", "-i", "music_bed.wav", "-i", "sfx.wav", "-filter_complex",
        f"[1:a]asplit[v1][v2];[2:a][v1]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=400[duck];[duck]volume=0.30[mm];[v2]volume={vg}[vv];[3:a]volume=0.32,lowpass=f=9000[fx];[vv][mm][fx]amix=inputs=3:normalize=0,volume=1.7,alimiter=limit=0.93[a]",
        "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", os.path.abspath(out))
    with open(os.path.splitext(out)[0] + "_script.txt", "w") as f:
        f.write(f"Africa Media Group — {ed['date_long']} ({ed.get('edition')})\nVoice: {vsrc}\n")
        f.write("".join(f"WARNING: {x}\n" for x in warns) + "\n")
        for n in names: f.write(f"[{n}] {lines[n]}\n")
        f.write("\nSources:\n" + "\n".join(ed.get("source_urls", [])) + "\n")
        import datetime as _dt  # source dossier for takedown appeals: per-story sources + build time
        f.write("\nDossier (built " + _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC") + "):\n")
        for i, st in enumerate(ed["stories"], 1):
            f.write(f"  {i}. {st['l1']} {st['l2']} | src: {st['src']} | {st.get('pill','')} | {st.get('detail','')}\n")
        if ed.get("approval"): f.write("Editor approval: " + str(ed["approval"]) + "\n")
    print("DONE", out, round(acc, 1), "s", vsrc)
    ig = os.path.splitext(out)[0] + " IG.mp4"  # Instagram copy: under its 100 MB limit, fast start
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", out, "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-maxrate", "5M",
                    "-bufsize", "10M", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", ig], check=True)
    print("INSTAGRAM", ig, os.path.getsize(ig) // 1_000_000, "MB")
    if ed.get("clips", True):  # research report: also post each story as its own short clip (4-6 posts a day)
        t = 0.0
        for n in names:
            d = durs[n]
            if n not in ("intro", "outro"):
                k = int(n) + 1; cp = os.path.splitext(out)[0] + f" clip {k}.mp4"
                subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.2f}", "-i", out, "-t", f"{d:.2f}", "-c:v", "libx264",
                                "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
                                "-movflags", "+faststart", cp], check=True)
                print("CLIP", k, cp, round(d, 1), "s")
            t += d
    release.finish(record, ed, build, source, ig)  # last step: what was really rendered + build id; bin/host.sh publishes nothing without it

if __name__ == "__main__": main(sys.argv[1], sys.argv[2])
