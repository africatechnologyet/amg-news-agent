#!/usr/bin/env python3
"""AMG video renderer.

  python3 render.py stories/sample.json                 -> out/sample.mp4
  python3 render.py stories/sample.json --stills 1,6,10 -> out/still_*.jpg

Scene "audio" (narration file) sets the scene length automatically
(audio length + 0.35 s). Story "music" is laid under everything at low volume.
"""
import argparse, base64, functools, http.server, json, os, subprocess, sys, threading
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.abspath(__file__))
FPS = 30


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", path], capture_output=True, text=True).stdout
    return float(out.strip())


def resolve_story(src):
    story = json.load(open(src, encoding="utf-8"))
    for s in story["scenes"]:
        if s.get("audio"):
            s["duration"] = round(probe(os.path.join(ROOT, s["audio"])) + 0.35, 2)
    tmp = os.path.join(ROOT, "out", "_resolved.json")
    json.dump(story, open(tmp, "w", encoding="utf-8"), ensure_ascii=False)
    return story, tmp


def serve():
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    h = functools.partial(Quiet, directory=ROOT)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv.server_address[1]


def grab(page):
    data = page.evaluate("document.getElementById('c').toDataURL('image/jpeg',0.9)")
    return base64.b64decode(data.split(",", 1)[1])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("story")
    ap.add_argument("--stills", help="comma-separated seconds to save as JPG instead of a video")
    ap.add_argument("--out")
    a = ap.parse_args()
    os.makedirs(os.path.join(ROOT, "out"), exist_ok=True)
    story, resolved = resolve_story(a.story)
    name = os.path.splitext(os.path.basename(a.story))[0]
    port = serve()
    url = f"http://127.0.0.1:{port}/template/engine.html?render&story=../out/_resolved.json"

    with sync_playwright() as p:
        b = p.chromium.launch(executable_path="/usr/bin/google-chrome",
                              args=["--autoplay-policy=no-user-gesture-required"])
        page = b.new_page(viewport={"width": 1080, "height": 1920})
        page.goto(url)
        total = page.evaluate("window.READY")
        if a.stills:
            for t in a.stills.split(","):
                page.evaluate(f"renderAt({float(t)})")
                open(os.path.join(ROOT, "out", f"still_{t}.jpg"), "wb").write(grab(page))
            print("stills done"); return
        silent = os.path.join(ROOT, "out", f"_{name}_silent.mp4")
        ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "image2pipe", "-framerate", str(FPS),
                               "-c:v", "mjpeg", "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                               "-crf", "20", "-pix_fmt", "yuv420p", silent], stdin=subprocess.PIPE)
        n = int(round(total * FPS))
        for f in range(n):
            page.evaluate(f"renderAt({f / FPS})")
            ff.stdin.write(grab(page))
            if f % 150 == 0:
                print(f"frame {f}/{n}", flush=True)
        ff.stdin.close(); ff.wait(); b.close()

    # ---- audio: narration per scene + optional music bed ----
    out = a.out or os.path.join(ROOT, "out", f"{name}.mp4")
    inputs, filters, labels, t = [], [], [], 0.0
    for s in story["scenes"]:
        if s.get("audio"):
            k = len(inputs) + 1
            inputs += ["-i", os.path.join(ROOT, s["audio"])]
            ms = int(t * 1000)
            filters.append(f"[{k}:a]adelay={ms}|{ms}[a{k}]"); labels.append(f"[a{k}]")
        t += s.get("duration", 4)
    if story.get("music"):
        k = len(inputs) + 1
        inputs += ["-stream_loop", "-1", "-i", os.path.join(ROOT, story["music"])]
        filters.append(f"[{k}:a]volume=0.18,atrim=0:{total}[m]"); labels.append("[m]")
    if labels:
        filters.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0[aout]")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", silent, *inputs, "-filter_complex",
                        ";".join(filters), "-map", "0:v", "-map", "[aout]", "-c:v", "copy",
                        "-c:a", "aac", "-b:a", "192k", "-shortest", out], check=True)
        os.remove(silent)
    else:
        os.replace(silent, out)
    print("done:", out)


if __name__ == "__main__":
    main()
