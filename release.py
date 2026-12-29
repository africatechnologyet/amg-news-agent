"""One build = one edition: keeps the video, caption and used-media list of the same finished build together (standard library only).
make_edition.py deletes "<OUT>_media.json" when a build starts and writes it, with a new build id, as its very last step: without
that record there is no finished build. bin/host.sh publishes only a verified build, with a marker "AMG_<E>_<date>.json" beside the
video; bin/build.sh withdraws the marker, video and caption before a rebuild; the posting scripts accept only the marker's build.
  release.py verify RECORD IG_VIDEO EDITION DATE          prints the build id, or says why not (exit 1)
  release.py stage WORKTREE E DATE RECORD IG_VIDEO CAPTION
  release.py withdraw WORKTREE E DATE"""
import hashlib, json, os, secrets, shutil, sys, time
from rights import shown

def new_id(): return time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()) + "-" + secrets.token_hex(4)
def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for part in iter(lambda: f.read(1 << 20), b""): h.update(part)
    return h.hexdigest()
def source_hash(ed):
    """Fingerprint of edition.json; "hook" (caption line 1, not in the video) may be corrected without a rebuild."""
    return hashlib.sha256(json.dumps({k: v for k, v in ed.items() if k != "hook"}, sort_keys=True).encode()).hexdigest()
def load(path):
    with open(path, encoding="utf-8") as f: return json.load(f)
def save(path, data):
    with open(path + ".tmp", "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False)
    os.replace(path + ".tmp", path)  # complete or not there at all

def finish(record, ed, build, source, ig): save(record, {**ed, "build": {"id": build, "source": source, "video_sha256": sha(ig)}})

def verify(record, ig, edition, date):
    if not os.path.exists(record): sys.exit("no finished build (it failed, is still running, or was made before build ids): build again")
    rec = load(record); b = rec.get("build") or {}
    if not (b.get("id") and b.get("source") and b.get("video_sha256")): sys.exit("the build record has no build id: build again")
    if not os.path.exists(ig) or sha(ig) != b["video_sha256"]: sys.exit("the video is not the one this build made: build again")
    if source_hash(load(edition)) != b["source"]: sys.exit("the edition file changed after the build (only \"hook\" may change): build again")
    if rec.get("date_iso") != date: sys.exit(f"the edition is dated {rec.get('date_iso')}, not {date}")
    return b["id"]

def withdraw(wt, e, date):
    """Take an edition off the media branch, with the used-media entries its build added. Editions hosted before markers stay: they cannot be posted."""
    d = os.path.join(wt, "editions"); base = os.path.join(d, f"AMG_{e}_{date}"); used = os.path.join(d, "used_media.txt"); lines = set()
    if os.path.exists(used):
        with open(used, encoding="utf-8") as f: lines = {x for x in f.read().split("\n") if x}
    if os.path.exists(base + ".json"):
        lines -= set(load(base + ".json").get("used", []))
        for x in (".json", ".mp4", ".txt"):
            if os.path.exists(base + x): os.remove(base + x)
        with open(used, "w", encoding="utf-8") as f: f.writelines(x + "\n" for x in sorted(lines))
    return base, used, lines

def stage(wt, e, date, record, ig, caption):
    from validate import media_key
    os.makedirs(os.path.join(wt, "editions"), exist_ok=True); rec = load(record)
    base, used, lines = withdraw(wt, e, date)  # an earlier build of the same edition
    new = {k + " " + media_key(s[k]) for s in rec["stories"] for k in shown(s) if s.get(k)} - lines
    shutil.copy(ig, base + ".mp4"); shutil.copy(caption, base + ".txt")
    with open(used, "w", encoding="utf-8") as f: f.writelines(x + "\n" for x in sorted(lines | new))
    save(base + ".json", {"ready": True, "edition": e, "date": date, "build": rec["build"]["id"], "video_sha256": sha(base + ".mp4"),
                          "caption_sha256": sha(base + ".txt"), "used": sorted(new)})

if __name__ == "__main__":
    out = {"verify": verify, "stage": stage, "withdraw": withdraw}[sys.argv[1]](*sys.argv[2:])
    if sys.argv[1] == "verify": print(out)
