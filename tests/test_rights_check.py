"""python3 -m unittest tests/test_rights_check.py
Runs the real bin/host.sh in a temporary copy whose "origin" is a local folder and with a fake curl: nothing leaves this computer.
The pipeline test also runs the real make_edition.py, validate.py and photos.py (only voice, rendering and mixing are faked);
it needs numpy, opencv and ffmpeg and is skipped without them. Stock searches use canned replies, no network."""
import ast, asyncio, collections, importlib.util, io, json, os, pickle, re, shutil, subprocess, sys, tempfile, types, unittest
from contextlib import redirect_stdout
from unittest import mock
REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PIPELINE = all(importlib.util.find_spec(m) for m in ("numpy", "cv2")) and shutil.which("ffmpeg")
INGEST = all(importlib.util.find_spec(m) for m in ("requests", "bs4"))
SRC = "build/sources/test_src/"
sys.path[:0] = [REPO, os.path.join(REPO, "bin")]
import release, rights, rights_check as rc, stock
BUILD = '''
import os, sys, types
sys.path.insert(0, os.getcwd())
import voice, make_edition
voice.make_voice = lambda lines, work: "fake voice"
voice.length = lambda path: 3.0
def run(cmd, **k):  # stands in for render.py, music, sfx and ffmpeg mixing
    if cmd[-1].endswith(".mp4") and os.path.isabs(os.path.join(k.get("cwd") or os.getcwd(), cmd[-1])):
        open(os.path.join(k.get("cwd") or os.getcwd(), cmd[-1]), "wb").write(b"video")
make_edition.subprocess = types.SimpleNamespace(run=run)
make_edition.main("local.json", "AMG T 2026-12-29.mp4")
'''

class HostRightsWarning(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.tmp, True)
        self.repo, self.origin, fake = (os.path.join(self.tmp, x) for x in ("repo", "origin.git", "fakebin"))
        for f in ("bin/host.sh", "bin/caption.py", "bin/build.sh", "bin/rights_check.py", "rights.py", "release.py", "validate.py", "ethdate.py", "make_edition.py", "photos.py", "stock.py", "source_ingest.py", "tg.py", "voice.py", "say_am.json"):
            os.makedirs(os.path.dirname(os.path.join(self.repo, f)), exist_ok=True); shutil.copy(os.path.join(REPO, f), os.path.join(self.repo, f))
        os.makedirs(os.path.join(self.repo, "assets")); pkl = os.path.join(self.repo, "assets", "countries50.pkl")
        if PIPELINE: shutil.copy(os.path.join(REPO, "assets", "countries50.pkl"), pkl)
        else:  # validate.py only needs the ids; the real file needs numpy to load
            with open(pkl, "wb") as f: pickle.dump({"231": None}, f)
        os.makedirs(fake)
        with open(os.path.join(fake, "curl"), "w") as f: f.write("#!/bin/sh\necho 'HTTP/2 200 '\n")
        os.chmod(os.path.join(fake, "curl"), 0o755)
        with open(os.path.join(fake, "timeout"), "w") as f: f.write('#!/bin/sh\nshift; exec "$@"\n')  # not on every Mac
        os.chmod(os.path.join(fake, "timeout"), 0o755)
        os.symlink(sys.executable, os.path.join(fake, "python3")) if sys.prefix == sys.base_prefix else self.wrap(os.path.join(fake, "python3"))
        self.env = {**os.environ, "PATH": fake + os.pathsep + os.environ["PATH"], "GIT_CONFIG_GLOBAL": os.devnull, "PYTHONDONTWRITEBYTECODE": "1",
                    "AMG_WORK": os.path.join(self.tmp, "work"), "AMG_MEDIA_CACHE": os.path.join(self.tmp, "cache")}
        self.git("init", "-q", "--bare", self.origin); self.git("init", "-q", self.repo)
        r = ("-C", self.repo, "-c", "user.name=t", "-c", "user.email=t@example.com")
        self.git(*r, "commit", "-q", "--allow-empty", "-m", "seed"); self.git(*r, "remote", "add", "origin", self.origin)
        self.git(*r, "push", "-q", "origin", "HEAD:refs/heads/media")
        with open(os.path.join(REPO, "edition_example.json"), encoding="utf-8") as f: self.ed = json.load(f)
        self.ed.update(hook="hook", date_iso="2026-12-29")

    def wrap(self, path):  # a virtual environment's python must be started by its own path
        with open(path, "w") as f: f.write(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n')
        os.chmod(path, 0o755)
    def git(self, *a): return subprocess.run(["git", *a], check=True, capture_output=True, env=self.env, timeout=30).stdout
    def path(self, *p): return os.path.join(self.repo, *p)
    def dump(self, name, data):
        os.makedirs(os.path.dirname(self.path(name)), exist_ok=True)
        with open(self.path(name), "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False)

    def story(self, title, **k):
        s = {x: v for x, v in self.ed["stories"][0].items() if x not in ("video", "photo")}
        return {**s, "l1": title, "l2": "x።", "pic": "map", **k}

    def finished(self, video=b"video"):
        """What a finished build leaves behind: local.json as built, the video and the build record. Returns the build id."""
        self.dump("local.json", {**self.ed, "stories": [{k: v for k, v in s.items() if not k.endswith(("_path", "_rights", "_credit"))} for s in self.ed["stories"]]})
        with open(self.path("AMG T 2026-12-29 IG.mp4"), "wb") as f: f.write(video)
        b = release.new_id(); src = release.source_hash(release.load(self.path("local.json")))
        release.finish(self.path("AMG T 2026-12-29_media.json"), self.ed, b, src, self.path("AMG T 2026-12-29 IG.mp4")); return b
    def sh(self, *a): return subprocess.run(["bash", *a], cwd=self.repo, env=self.env, capture_output=True, text=True, timeout=60)

    def publish(self, video=b"video"):
        """Run host.sh against the local origin, check that it published and changed no input file; returns its stderr."""
        names = [x for x in ("local.json", "build/sources/manifest.json", "AMG T 2026-12-29_media.json") if os.path.exists(self.path(x))]
        def read():
            out = []
            for n in names:
                with open(self.path(n), "rb") as f: out.append(f.read())
            return out
        before = read()
        r = subprocess.run(["bash", "bin/host.sh", "T", "2026-12-29", "local.json"], cwd=self.repo, env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(before, read(), "edition/build record/manifest must not be changed")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue(r.stdout.startswith("https://"), r.stdout + r.stderr)  # stdout still starts with the URL
        got = subprocess.run(["git", "-C", self.origin, "show", "media:editions/AMG_T_2026-12-29.mp4"], capture_output=True, env=self.env)
        self.assertEqual(got.stdout, video, "not published: " + r.stderr)
        self.build = re.search(r"^BUILD=(\S+)$", r.stdout, re.M)[1]
        return r.stderr

    def one(self, item, story=None, manifest=True):
        """Publish one story whose build record says the photo pic.jpg was shown (unless `story` says otherwise)."""
        s = self.story("Title one", **{"photo": {"file": SRC + "images/pic.jpg", "credit": "Test Publisher"}, "photo_path": "/cache/abc.jpg", **(story or {})})
        self.ed["stories"] = [s]; self.finished()
        if manifest: self.dump("build/sources/manifest.json", {"items": [{"source_id": "test_src", "file": SRC + "images/pic.jpg", "article_url": "https://example.com/a", **item}]})
        return self.publish()

    def assertWarns(self, err, status):
        for x in ("WARNING: MEDIA RIGHTS - 1 file", "Title one", "pic.jpg", "Test Publisher", "https://example.com/a", "Rights status: " + status): self.assertIn(x, err)

    def test_approved_no_warning(self): self.assertNotIn("WARNING", self.one({"reuse": "allowed"}))
    def test_needs_permission_warns_and_publishes(self): self.assertWarns(self.one({"reuse": "needs_permission"}), "needs_permission")
    def test_unknown_warns_and_publishes(self): self.assertWarns(self.one({"reuse": "unknown"}), "unknown")
    def test_missing_warns_and_publishes(self): self.assertWarns(self.one({}), "Missing rights status")
    def test_no_manifest_warns_and_publishes(self): self.assertIn("Missing rights status", self.one({}, manifest=False))
    def test_story_cannot_override_manifest(self):
        self.assertWarns(self.one({"reuse": "needs_permission"}, {"photo": {"file": SRC + "images/pic.jpg", "credit": "Test Publisher", "reuse": "allowed"}}), "needs_permission")
    def test_unused_backup_photo_no_warning(self):
        self.assertNotIn("WARNING", self.one({"reuse": "needs_permission"}, {"video": {"file": "own.mp4", "credit": "AMG", "reuse": "allowed"}, "video_path": "/cache/v.mp4", "photo_path": None}))
    def test_replaced_by_map_no_warning(self): self.assertNotIn("WARNING", self.one({"reuse": "needs_permission"}, {"photo_path": None}))
    def test_checker_failure_does_not_block(self):
        with open(self.path("bin/rights_check.py"), "w") as f: f.write("raise SystemExit('broken')")
        self.assertIn("rights check failed", self.one({"reuse": "allowed"}))

    # --- publication and used-media list stay consistent
    def media(self, f):
        return subprocess.run(["git", "-C", self.origin, "show", "media:" + f], capture_output=True, env=self.env).stdout
    def head(self): return self.git("-C", self.origin, "rev-parse", "media")
    def refused(self, why):
        """host.sh must fail, say why, print no link and leave the published branch exactly as it was."""
        before = self.head()
        r = subprocess.run(["bash", "bin/host.sh", "T", "2026-12-29", "local.json"], cwd=self.repo, env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn("NOT PUBLISHED: " + why, r.stderr)
        self.assertEqual(r.stdout, ""); self.assertEqual(before, self.head()); self.assertEqual(self.media("editions/used_media.txt"), b"")
        self.assertEqual(self.git("-C", self.repo, "worktree", "list").count(b"\n"), 1)  # temporary checkout removed

    def ready(self, **k):
        self.ed["stories"] = [self.story("Title one", photo={"file": SRC + "images/pic.jpg", "credit": "c"}, photo_path="/cache/a.jpg")]; self.ed.update(k)
        return self.finished()

    def test_caption_failure_publishes_nothing_then_recovers(self):
        self.ready(); hook = self.ed.pop("hook"); self.finished(); self.refused("caption failed")
        self.ready(hook=" "); self.refused("caption has no first line")
        self.ready(hook=hook); self.publish(); self.assertIn(b"pic.jpg", self.media("editions/used_media.txt"))
        self.assertTrue(self.media("editions/AMG_T_2026-12-29.txt").decode().startswith(hook))
        self.assertEqual(self.git("-C", self.origin, "rev-list", "--count", "media").strip(), b"2")  # video, caption and list in one commit
        head = self.head(); self.publish(); self.assertEqual(head, self.head())  # same edition again: nothing new

    def test_missing_video_publishes_nothing(self):
        self.ready(); os.remove(self.path("AMG T 2026-12-29 IG.mp4")); self.refused("video 'AMG T 2026-12-29 IG.mp4' is missing")

    def test_failed_push_leaves_nothing_behind(self):
        self.ready(); hook = os.path.join(self.origin, "hooks", "pre-receive"); os.makedirs(os.path.dirname(hook), exist_ok=True)
        with open(hook, "w") as f: f.write("#!/bin/sh\nexit 1\n")
        os.chmod(hook, 0o755); self.refused("push to the media branch failed"); os.remove(hook)
        self.publish(); self.assertEqual(self.git("-C", self.origin, "rev-list", "--count", "media").strip(), b"2")

    def test_used_media_follows_the_build(self):
        w = os.path.join(self.tmp, "w"); self.git("clone", "-q", "-b", "media", self.origin, w); os.makedirs(os.path.join(w, "editions"))
        with open(os.path.join(w, "editions", "used_media.txt"), "w") as f: f.write("photo earlier:1\n")
        c = ("-C", w, "-c", "user.name=t", "-c", "user.email=t@example.com"); self.git(*c, "add", "-A"); self.git(*c, "commit", "-qm", "earlier"); self.git(*c, "push", "-q")
        self.ready(); self.publish(); self.assertIn(b"pic.jpg", self.media("editions/used_media.txt")); self.ed["stories"][0]["photo"]["file"] = SRC + "images/other.jpg"
        self.finished(); self.publish()
        used = self.media("editions/used_media.txt"); self.assertNotIn(b"pic.jpg", used); self.assertIn(b"other.jpg", used); self.assertIn(b"photo earlier:1", used)  # only the rebuilt edition's own entries change

    def test_stock_rights_warn_and_publish(self):
        err = self.one({}, {"photo": {"pixabay_photo": "addis", "id": 5}, "photo_credit": "Ann · Pixabay",
                            "photo_rights": {"source": "Pixabay", "id": 5, "page": "https://pixabay.com/5", "author": "Ann", "license": "", "provider_terms": "Pixabay Content License"}})
        for x in ("MEDIA RIGHTS - 1 file", "Image: pixabay_photo 5", "https://pixabay.com/5", "Category: Licensed stock", "Licence of this file: not stated", "Provider terms: Pixabay Content License", "not verified"): self.assertIn(x, err)
        self.assertNotIn("Rights status", err)

    CC_PICK = {"source": "Wikimedia Commons", "id": "File:Addis view.jpg", "title": "Addis view.jpg", "author": "Bisrat Example-Photographer of the Addis Ababa Heritage Society",
               "license": "CC BY-SA 3.0", "license_url": "https://creativecommons.org/licenses/by-sa/3.0", "page": "https://commons.wikimedia.org/wiki/File:Addis_view.jpg"}
    def cc_story(self, credit, r=None):
        return self.one({}, {"photo": {"commons_file": "File:Addis view.jpg"}, "photo_credit": credit, "photo_rights": r or self.CC_PICK})

    def test_complete_cc_attribution_is_published(self):
        r = {**self.CC_PICK, "license": "CC BY 4.0", "license_url": "https://creativecommons.org/licenses/by/4.0"}; err = self.cc_story(f"ፎቶ: {r['author']} · {r['license']}", r)
        self.assertNotIn("WARNING", err); self.assertIn("Category: Creative Commons", err)
        cap = self.media("editions/AMG_T_2026-12-29.txt").decode()
        for k in ("title", "author", "license", "license_url", "page"): self.assertIn(r[k], cap)
        self.assertIn("cropped/edited", cap)

    def test_sharealike_and_restricted_licences_warn_and_publish(self):
        for lic, words in (("CC BY-SA 3.0", ["ShareAlike: the credit alone is not enough", "Editor to decide"]), ("CC BY-NC 4.0", ["NonCommercial", "Category: Permission required"]),
                           ("CC BY-ND 4.0", ["NoDerivatives", "Category: Permission required"])):
            err = self.cc_story(f"ፎቶ: {self.CC_PICK['author']} · {lic}", {**self.CC_PICK, "license": lic})
            for x in ["WARNING: MEDIA RIGHTS - 1 file", *words]: self.assertIn(x, err)
            self.assertNotIn("lacks", err); self.assertIn(lic + " (https://", self.media("editions/AMG_T_2026-12-29.txt").decode())

    def test_shortened_cc_credit_warns_and_publishes(self):
        r = self.CC_PICK
        self.assertIn("on-screen credit lacks the full author, licence", self.cc_story("ፎቶ: Bisrat Example-Ph · CC BY-S"))
        self.assertIn("on-screen credit lacks the full licence", self.cc_story(f"{r['author']} · CC BY-SA"))  # version missing
        self.assertIn("not recorded by the source: licence link", self.cc_story(f"{r['author']} · {r['license']}", {**r, "license_url": ""}))

    def test_backup_photo_is_not_credited(self):
        self.one({}, {"photo": {"commons_file": "File:Addis view.jpg"}, "photo_rights": self.CC_PICK, "photo_path": None})
        cap = self.media("editions/AMG_T_2026-12-29.txt").decode(); self.assertNotIn("Bisrat", cap); self.assertNotIn("Commons", cap)

    @unittest.skipUnless(PIPELINE, "needs numpy, opencv and ffmpeg")
    def test_commons_licence_reaches_build_record(self):
        """Commons page facts -> photos.fetch (and its cache) unchanged."""
        import cv2, numpy as np, photos
        val = lambda **k: {a: {"value": b} for a, b in k.items()}
        page = {"title": "File:A.jpg", "imageinfo": [{"url": "u", "width": 1600, "height": 900, "descriptionurl": "https://commons/A", "extmetadata":
                val(LicenseShortName="CC BY-SA 4.0", LicenseUrl="https://cc/by-sa", Artist="<a>A photographer with a very long name indeed</a>", AttributionRequired="true", Restrictions="trademarked")}]}
        api = json.dumps({"query": {"pages": {"1": page}}}).encode(); jpg = cv2.imencode(".jpg", np.zeros((90, 160, 3), np.uint8))[1].tobytes()
        with mock.patch.object(photos, "_get", lambda u, tries=5: jpg if u == "u" else api), mock.patch.object(photos, "MCACHE", os.path.join(self.tmp, "c")):
            got = [photos.fetch({"commons_file": "File:A.jpg"}, self.tmp) for _ in range(2)]  # second one comes from the cache
        for path, credit, _, r in got:
            self.assertEqual((r["license"], r["license_url"], r["author"], r["restrictions"]), ("CC BY-SA 4.0", "https://cc/by-sa", "A photographer with a very long name indeed", "trademarked"))
            cat, _, why = rc.stock_item(r, credit); self.assertEqual(cat, rights.CC)
            self.assertEqual(credit, "ፎቶ: A photographer with a very long name indeed · CC BY-SA 4.0"); self.assertNotIn("lacks", " ".join(why)); self.assertIn("trademarked", " ".join(why)); self.assertIn("ShareAlike", " ".join(why))

    @unittest.skipUnless(PIPELINE, "needs numpy, opencv and ffmpeg")
    def test_pipeline_only_media_really_used(self):
        """Real selection: edition.json -> validate -> photos.fetch -> make_edition's build record -> host.sh."""
        import cv2, numpy as np
        items, status = [], {"clip.mp4": "needs_permission", "backup.jpg": "needs_permission", "gone.mp4": "needs_permission", "used.jpg": "unknown",
                             "conflict.jpg": "needs_permission", "quoted.jpg": "unknown", "people.jpg": "unknown", "ok.jpg": "allowed", "nostatus.jpg": None}
        os.makedirs(self.path(SRC))
        for n, (name, st) in enumerate(status.items()):
            f = SRC + name
            if name.endswith(".jpg"): cv2.imwrite(self.path(f), np.full((360, 640, 3), 20 * n, np.uint8))
            elif name != "gone.mp4": subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=640x360:d=1", "-pix_fmt", "yuv420p", self.path(f)], check=True, timeout=30)
            items.append({"source_id": "test_src", "file": f, "article_url": "https://example.com/" + name, **({"reuse": st} if st else {})})
        self.dump("build/sources/manifest.json", {"items": items})
        m = lambda name: {"file": SRC + name, "credit": "Publisher of " + name}
        self.ed["stories"] = [self.story("Clip used", video=m("clip.mp4"), photo=m("backup.jpg")), self.story("Clip gone", video=m("gone.mp4"), photo=m("used.jpg")),
                              self.story("Conflict photo", photo=m("conflict.jpg"), conflict=True), self.story("Conflict stock", photo={"pixabay_photo": "tank", "id": 1}, conflict=True), self.story("Quote", photo=m("quoted.jpg"), quote={"name": "n", "text": "t"}),
                              self.story("People", photo=m("people.jpg"), people=[{"name": "n", "role": "r"}]), self.story("Approved", photo=m("ok.jpg")), self.story("No status", photo=m("nostatus.jpg"))]
        self.dump("local.json", self.ed)
        b = subprocess.run([sys.executable, "-c", BUILD], cwd=self.repo, env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(b.returncode, 0, b.stdout + b.stderr)
        err = self.publish()
        self.assertIn("MEDIA RIGHTS - 4 file(s)", err); self.assertNotIn("pixabay", err)
        used = self.media("editions/used_media.txt").decode()
        for name in status: self.assertEqual(name in used, name in ("clip.mp4", "used.jpg", "ok.jpg", "nostatus.jpg", "conflict.jpg"), name)
        for name, st in (("clip.mp4", "needs_permission"), ("used.jpg", "unknown"), ("conflict.jpg", "needs_permission"), ("nostatus.jpg", "Missing rights status")):
            self.assertIn(f"{name}\n    Source: Publisher of {name} · test_src · https://example.com/{name}\n    Rights status: {st}\n", err)
        for name in ("backup.jpg", "gone.mp4", "quoted.jpg", "people.jpg", "ok.jpg"): self.assertNotIn(name, err)

    # --- any news outlet, agency or Telegram may be a source (editor, 29 Dec 2026)
    @unittest.skipUnless(PIPELINE and INGEST, "needs numpy, opencv, ffmpeg, requests and beautifulsoup4")
    def test_outlet_and_telegram_media_pass_the_whole_workflow(self):
        """Canned outlet pages and a Telegram channel -> source_ingest -> validate/photos/make_edition -> host.sh -> both posting scripts."""
        import cv2, numpy as np
        spec = importlib.util.spec_from_file_location("ingest_copy", self.path("source_ingest.py")); si = importlib.util.module_from_spec(spec); spec.loader.exec_module(si)
        pic = lambda n: cv2.imencode(".jpg", np.random.RandomState(n).randint(0, 255, (360, 640, 3), np.uint8))[1].tobytes()
        outlets = {"reuters": "www.reuters.com", "afp": "www.afp.com", "ap": "apnews.com", "bbc": "www.bbc.com", "aljazeera": "www.aljazeera.com", "addis_standard": "addisstandard.com", "fana": "www.fanamc.com", "ebc": "www.ebc.et"}
        web, srcs = {}, []
        for n, (sid, host) in enumerate(outlets.items()):
            srcs.append({"id": sid, "pages": [f"https://{host}/story"]}); web[f"https://{host}/lead.jpg"] = pic(n)
            web[f"https://{host}/story"] = (f'<html><head><meta property="og:title" content="Story {sid}"><meta name="author" content="Writer {n}"><meta name="copyright" content="(c) {sid}"></head><body><article><figure>'
                                            f'<img src="/lead.jpg" width="640"><figcaption>A street [File: Photographer {n}/{sid}]</figcaption></figure></article></body></html>').encode()
        post = lambda k, body: (f'<div class="tgme_widget_message_wrap x"><div data-post="tikvahethiopia/{k}">{body}<div class="tgme_widget_message_text x">News {k}</div><time datetime="2026-12-29T0{k}:00:00+00:00"></time></div></div>')
        web["https://t.me/s/tikvahethiopia"] = "".join([post(1, "text only"),
            post(2, "<a class=\"tgme_widget_message_photo_wrap 1\" href=\"x\" style=\"width:800px;background-image:url('https://cdn4.telesco.pe/file/a?t=1&amp;u=2')\"></a>"),
            post(3, '<span class="tgme_widget_message_forwarded_from_name">Eyewitness &amp; Co</span><video src="https://cdn4.telesco.pe/file/v.mp4?token=1" class="x"></video>')]).encode()
        web["https://t.me/s/tikvahethiopia?before=3"] = web["https://t.me/s/tikvahethiopia"]; web["https://cdn4.telesco.pe/file/a?t=1&u=2"] = pic(99)
        srcs.append({"id": "tikvah", "url": "https://t.me/tikvahethiopia"}); self.dump("sources.json", srcs)
        def video(url, folder, deadline, referer, name=None):
            f = os.path.join(folder, si.hashlib.sha1((name or url).encode()).hexdigest()[:16] + ".mp4")
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=640x360:d=1", "-pix_fmt", "yuv420p", f], check=True, timeout=30); return f, {}
        with mock.patch.object(si, "get", lambda u, limit, tries=3: (web[u], u)), mock.patch.object(si, "save_video", video), mock.patch.object(si.time, "sleep"), \
             mock.patch.object(sys, "argv", ["source_ingest.py"]), redirect_stdout(io.StringIO()) as said:
            self.assertEqual(si.main(), 0); si.main()  # a rerun adds nothing
            self.assertEqual([p["url"] for p in si.telegram_posts("https://t.me/tikvahethiopia/2")], ["https://t.me/tikvahethiopia/2"])
        self.assertNotIn("WARNING", said.getvalue()); items = release.load(self.path("build/sources/manifest.json"))["items"]
        self.assertEqual(len(items), len(outlets) + 2); self.assertEqual({i["reuse"] for i in items}, {"needs_permission"})  # never cleared by itself
        by = {i["source_id"] + i["type"]: i for i in items}
        self.assertEqual({k: by["reutersimage"][k] for k in ("creator", "article_author", "copyright", "article_url", "media_url")},
                         {"creator": "Photographer 0/reuters", "article_author": "Writer 0", "copyright": "(c) reuters", "article_url": "https://www.reuters.com/story", "media_url": "https://www.reuters.com/lead.jpg"})
        self.assertEqual(by["tikvahvideo"]["edition"]["video"]["credit"], "Eyewitness & Co · Telegram @tikvahethiopia")
        del by["bbcimage"]["reuse"]; by["ebcimage"]["reuse"] = "unknown"; self.dump("build/sources/manifest.json", {"items": items})
        self.ed["stories"] = [self.story(i["source_id"][:14], conflict=n % 2 == 0, **i["edition"]) for n, i in enumerate(items)]  # half are conflict stories
        self.dump("local.json", self.ed)
        b = subprocess.run([sys.executable, "-c", BUILD], cwd=self.repo, env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(b.returncode, 0, b.stdout + b.stderr); rec = release.load(self.path("AMG T 2026-12-29_media.json"))
        for s, i in zip(rec["stories"], items):
            k = "photo" if i["type"] == "image" else "video"
            self.assertTrue(s.get(k + "_path"), i["source_id"]); self.assertEqual(s[k + "_credit"], i["edition"][k]["credit"]); self.assertNotIn("ፋይል ፎቶ", s[k + "_credit"])
            self.assertEqual(s[k + "_rights"]["media_url"], i["media_url"]); self.assertIn(i["article_url"], rec["source_urls"])
        err = self.publish(); self.assertIn(f"MEDIA RIGHTS - {len(items)} file(s) to check. Publication continues.", err)
        for x in ("Rights status: needs_permission", "Rights status: unknown", "Rights status: Missing rights status", "Creator: Photographer 0/reuters", "Original file: https://www.reuters.com/lead.jpg",
                  "Forwarded from: Eyewitness & Co", "the original creator may be someone else"): self.assertIn(x, err)
        self.assertNotIn("Category: Approved", err); cap = self.media("editions/AMG_T_2026-12-29.txt").decode()
        for i in items: self.assertIn((i["edition"].get("photo") or i["edition"].get("video"))["credit"], cap)
        self.assertPosted(self.build)

    @unittest.skipUnless(INGEST, "needs requests and beautifulsoup4")
    def test_ingest_accepts_every_source_and_still_only_web_links(self):
        import source_ingest as si
        for u in ("https://www.reuters.com/a", "https://t.me/tikvahethiopia", "https://t.me/s/fanatelevision/12", "https://cdn4.telesco.pe/file/x.jpg"): self.assertEqual(si.web_url(u), u)
        for u in ("file:///etc/passwd", "data:image/png;base64,x", "ftp://x/y", "javascript:x"): self.assertIsNone(si.web_url(u))
        for text, who in (("A [File: Ann Bee/AFP]", "Ann Bee/AFP"), ("B (Photo: ENA)", "ENA"), ("Photo by Jane Doe", "Jane Doe"), ("ፎቶ፦ ኢዜአ", "ኢዜአ"), ("Season (2024/25)", ""), ("Voters (he/she)", ""), ("He painted a picture by the lake", ""), ("Protesters (and/or police)", ""), ("Crowd. Photo: Al Ain/Facebook", "Al Ain/Facebook"), ("No credit", "")): self.assertEqual(si.creator_in(text), who, text)

    @unittest.skipUnless(INGEST, "needs requests and beautifulsoup4")
    def test_ingest_never_invents_rights_or_creators(self):
        import source_ingest as si
        img = lambda n: b"\xff\xd8\xff" + bytes([n]) * 9000
        fig = lambda src, cap: f'<figure><img src="{src}"><figcaption>{cap}</figcaption></figure>'
        web = {"https://o.com/feed": b'<rss xmlns:media="http://search.yahoo.com/mrss/"><channel><item><title>T</title><link>https://o.com/a</link><media:content url="https://o.com/f.jpg" type="image/jpeg"/><media:credit>Feed Person</media:credit></item></channel></rss>',
               "https://o.com/a": ('<article><a rel="license" href="/terms">x</a>' + fig("/1/p.jpg", "One [Ann/AFP]") + fig("/2/p.jpg", "Two [Bob/AP]") + fig("/c.jpg", "Three [File: Cy/Reuters]") + '<img src="/plain.jpg"></article>').encode(),
               "https://o.com/f.jpg": img(1), "https://o.com/1/p.jpg": img(2), "https://o.com/2/p.jpg": img(3), "https://o.com/c.jpg": img(4), "https://o.com/plain.jpg": img(5)}
        for status in (None, "unknown", "needs_permission", "allowed"):
            src = {"id": "o", "url": "https://o.com/feed", **({"reuse": status} if status else {})}; f = os.path.join(self.tmp, "s.json")
            with open(f, "w") as h: json.dump([src], h)
            si.load_sources(f, [])
            with mock.patch.object(si, "get", lambda u, limit, tries=3: (web[u], u)), mock.patch.object(si, "cv2", None), mock.patch.object(si.time, "sleep"):
                rep, items = si.ingest(src, os.path.join(self.tmp, "out"), types.SimpleNamespace(no_videos=True), si.time.monotonic() + 60)
            self.assertEqual(rep["errors"], []); by = {i["media_url"].split("o.com/")[1]: i for i in items}
            self.assertEqual({k: i.get("creator") for k, i in by.items()}, {"f.jpg": "Feed Person", "1/p.jpg": None, "2/p.jpg": None, "c.jpg": "Cy/Reuters", "plain.jpg": None})
            self.assertEqual({i["reuse"] for i in items}, {status or "needs_permission"}); self.assertEqual({i["page_license_url"] for i in items}, {"https://o.com/terms"})
        self.assertIn("check that this covers Cy/Reuters", self.one({"reuse": "allowed", "creator": "Cy/Reuters"}))

    @unittest.skipUnless(INGEST, "needs requests and beautifulsoup4")
    def test_configured_sources_and_the_six_hour_job(self):
        import source_ingest as si, tg
        srcs, ids = si.load_sources(os.path.join(REPO, "sources.json"), []); urls = [s["url"] for s in srcs]
        self.assertTrue({"aljazeera", "addis_standard"} <= ids)
        self.assertEqual({si.TELEGRAM.match(u)[1] for u in urls if "t.me/" in u}, set(tg.CHANNELS))  # exactly the channels verified in tg.py
        self.assertFalse([s["id"] for s in srcs if s.get("reuse")])  # nothing is cleared in advance: every item gets needs_permission
        with open(os.path.join(REPO, ".github", "workflows", "ingest.yml"), encoding="utf-8") as f: job = f.read()
        self.assertEqual(re.findall(r"^\s+path:\s*(.*)$", job, re.M), ["build/sources/manifest.json"]); self.assertEqual(job.count("upload-artifact@"), 1); self.assertIn("contents: read", job)

    def test_every_unresolved_status_only_warns(self):
        for st in ({"reuse": "needs_permission"}, {"reuse": "unknown"}, {"reuse": ""}, {"reuse": None}, {"reuse": "anything else"}, {}):
            err = self.one({**st, "article_url": "https://t.me/tikvahethiopia/1"}); self.assertIn("Publication continues", err); self.assertNotIn("Category: Approved", err); self.assertPosted(self.build)

    def test_policy_documents_have_no_source_ban(self):
        with open(os.path.join(REPO, "AGENT.md"), encoding="utf-8") as f: a = f.read()
        with open(os.path.join(REPO, "docs", "POSTING.md"), encoding="utf-8") as f: d = f.read()
        for x in ("are NOT reused", "Never Telegram post media", "Never download or embed posts", "agency photos"): self.assertNotIn(x, a)
        self.assertIn("All news outlets and media agencies are allowed as media sources", a); self.assertIn("all public Telegram channels", a); self.assertIn("agency or public Telegram channel may be in an edition", d); self.assertIn("they never stop bin/host.sh", d)

    # --- a previous edition can never be posted after a failed rebuild
    def web(self, url, **k):
        """Stand-in for requests.get: GitHub's branch list and raw files, answered from the local origin."""
        self.asked.append(url)
        if url.endswith("info/refs?service=git-upload-pack"): out, ok = b"003e" + self.head().strip() + b" refs/heads/media\n", True
        else:
            sha, f = re.search(r"/amg-news-agent/([0-9a-f]{40})/(.*)", url).groups()  # one exact commit, never the cached branch link
            p = subprocess.run(["git", "-C", self.origin, "show", f"{sha}:{f}"], capture_output=True, env=self.env); out, ok = p.stdout, p.returncode == 0
        def check():
            if not ok: raise OSError("404")
        return types.SimpleNamespace(content=out, text=out.decode("utf-8", "replace"), status_code=200 if ok else 404, ok=ok, raise_for_status=check, json=lambda: json.loads(out))

    def post(self, build):
        """Run both real posting scripts with fake web, Composio and browser. -> (post_all error or "", tiktok answer, platform calls)"""
        self.asked, calls, opened = [], [], []; err = ""; fake = types.SimpleNamespace(get=self.web)
        class Browser:
            async def __aenter__(self): opened.append(1); raise OSError("browser reached")
            async def __aexit__(self, *a): pass
        pw = types.ModuleType("playwright.async_api"); pw.async_playwright = Browser
        code = []
        for f in ("post_all.py", "tiktok_web.py"):
            with open(os.path.join(REPO, "bin", f), encoding="utf-8") as h: code.append(h.read())
        def tool(name, args): calls.append((name, args)); return {"data": {"id": "1", "permalink": "p"}}, None
        with mock.patch.dict(sys.modules, {"requests": fake, "playwright": types.ModuleType("playwright"), "playwright.async_api": pw}), redirect_stdout(io.StringIO()):
            try: exec(code[0], {"E": "T", "DT": "2026-12-29", "run_composio_tool": tool, **({"BUILD": build} if build else {})})
            except RuntimeError as e: err = str(e)
            ns = {"run_composio_tool": tool}; exec(code[1], ns); ns.update(_open=lambda p: None)
            try: tt = asyncio.run(ns["tiktok_web"]("T", "2026-12-29", "x", build))["tiktok"]
            except OSError as e: tt = str(e)
        return err, tt, calls
    def assertNotPosted(self, build, why):
        err, tt, calls = self.post(build); self.assertIn(why, err); self.assertIn("FAILED, nothing posted", tt); self.assertIn(why, tt); self.assertEqual(calls, [])
    def assertPosted(self, build):
        err, tt, calls = self.post(build); self.assertEqual(err, ""); self.assertEqual(tt, "browser reached")
        urls = [a.get("file_url") or a.get("video_url") for _, a in calls if a.get("file_url") or a.get("video_url")]
        self.assertEqual(len(urls), 2); self.assertTrue(all(self.head().strip().decode() in u for u in urls), urls)

    def failed_rebuild(self):
        self.dump("local.json", {"edition": "broken"}); r = self.sh("bin/build.sh", "T", "2026-12-29", "local.json")  # the real build script and make_edition.py
        self.assertIn("rc=1", r.stdout + r.stderr); return r

    def test_successful_build_can_be_posted(self):
        self.ready(); self.publish(); self.assertPosted(self.build)
        for wrong in (None, "", "20200101T000000Z-00000000"): self.assertNotPosted(wrong, "hosted build is " + self.build)

    def test_previous_edition_cannot_be_posted_after_failed_rebuild(self):
        self.ready(); self.publish(); old = self.build; self.assertPosted(old)
        self.assertIn("withdrawn", self.failed_rebuild().stdout)
        self.assertNotPosted(old, "no finished build"); self.assertNotPosted(None, "no finished build")
        for f in (".mp4", ".txt", ".json"): self.assertEqual(self.media("editions/AMG_T_2026-12-29" + f), b"")
        self.assertNotIn(b"pic.jpg", self.media("editions/used_media.txt"))
        self.assertTrue(os.path.exists(self.path("AMG T 2026-12-29 IG.mp4")))  # the old video file is still here ...
        self.refused("no finished build")                                      # ... but cannot be hosted
        self.ready(); self.publish(); self.assertPosted(self.build); self.assertNotPosted(old, "asked for " + old)

    def test_failed_caption_or_upload_after_rebuild_cannot_post_the_old_one(self):
        self.ready(); self.publish(); old = self.build
        for x in ("caption", "upload"):
            self.assertEqual(self.sh("bin/host.sh", "--withdraw", "T", "2026-12-29").returncode, 0)  # what build.sh does first
            hook = os.path.join(self.origin, "hooks", "pre-receive"); os.makedirs(os.path.dirname(hook), exist_ok=True)
            new = self.ready(hook=" " if x == "caption" else "hook")
            if x == "upload":
                with open(hook, "w") as f: f.write("#!/bin/sh\nexit 1\n")
                os.chmod(hook, 0o755)
            self.refused("caption has no first line" if x == "caption" else "push to the media branch failed")
            for b in (old, new): self.assertNotPosted(b, "no finished build")
            if x == "upload": os.remove(hook)
        self.publish(); self.assertEqual(self.build, new); self.assertPosted(new)

    def test_rebuild_does_not_start_if_the_old_one_cannot_be_withdrawn(self):
        self.ready(); self.publish(); os.rename(self.origin, self.origin + "x"); r = self.failed_rebuild(); os.rename(self.origin + "x", self.origin)
        self.assertIn("BUILD NOT STARTED", r.stdout); self.assertEqual(r.returncode, 1); self.assertPosted(self.build)  # still the latest finished build

    def test_mismatched_parts_are_refused(self):
        self.ready()
        with open(self.path("AMG T 2026-12-29 IG.mp4"), "wb") as f: f.write(b"other video")
        self.refused("the video is not the one this build made")
        self.ready(); ed = release.load(self.path("local.json")); ed["stories"][0]["l1"] = "changed"; self.dump("local.json", ed); self.refused("the edition file changed")
        self.ready(date_iso="2026-12-28"); self.refused("the edition is dated 2026-12-28")
        self.ready(date_iso="2026-12-29"); self.dump("AMG T 2026-12-29_media.json", self.ed); self.refused("the build record has no build id")
        self.ready(); ed = release.load(self.path("local.json")); ed["hook"] = "better hook"; self.dump("local.json", ed); self.publish()  # allowed without a rebuild
        self.assertTrue(self.media("editions/AMG_T_2026-12-29.txt").startswith(b"better hook"))

    def test_tampered_or_old_style_hosting_is_refused(self):
        self.ready(); self.publish(); w = os.path.join(self.tmp, "w"); self.git("clone", "-q", "-b", "media", self.origin, w); f = os.path.join(w, "editions", "AMG_T_2026-12-29")
        c = ("-C", w, "-c", "user.name=t", "-c", "user.email=t@example.com")
        with open(f + ".mp4", "wb") as h: h.write(b"swapped")
        self.git(*c, "commit", "-qam", "x"); self.git(*c, "push", "-q"); self.assertNotPosted(self.build, "does not belong to build")
        os.remove(f + ".json"); self.git(*c, "commit", "-qam", "x"); self.git(*c, "push", "-q"); self.assertNotPosted(self.build, "no finished build")

    def test_both_scripts_use_the_same_check(self):
        got = []
        for f in ("post_all.py", "tiktok_web.py"):
            with open(os.path.join(REPO, "bin", f), encoding="utf-8") as h: s = h.read()
            i = s.index("def _hosted("); got.append(s[i:s.index("return base + \".mp4\"", i)])
        self.assertEqual(*got)

class CodeHygiene(unittest.TestCase):
    def test_no_duplicate_keys_assignments_or_unreachable_code(self):
        bad = []
        for f in ("stock.py", "photos.py", "make_edition.py", "rights.py", "release.py", "bin/caption.py", "bin/rights_check.py"):
            with open(os.path.join(REPO, f), encoding="utf-8") as h: tree = ast.parse(h.read())
            for n in ast.walk(tree):
                if isinstance(n, ast.Dict): bad += [(f, n.lineno, k) for k, c in collections.Counter(ast.dump(k) for k in n.keys if k).items() if c > 1]
                body = getattr(n, "body", None)
                for x, y in zip(body, body[1:]) if isinstance(body, list) else ():
                    if isinstance(x, (ast.Return, ast.Raise)) or isinstance(x, ast.Assign) and ast.dump(x) == ast.dump(y): bad.append((f, y.lineno))
            bad += [(f, k) for k, c in collections.Counter(n.name for n in tree.body if isinstance(n, ast.FunctionDef)).items() if c > 1]
        self.assertEqual(bad, []); self.assertEqual(len(stock.TERMS), 6)

class Licences(unittest.TestCase):
    def test_eu_clips_of_third_parties_are_kept_with_a_warning(self):
        it = lambda n, who: {"reference": n, "copyright": {"holders": [{"language": "DE", "content": "x"}, {"language": "EN", "content": who}] if who else []}, "embargo": " ", "solrVideoFiles": [{"type": "HDMP4", "url": "https://x/a.mp4"}]}
        with mock.patch.object(stock, "_json", return_value={"items": [it("1", None), it("2", "European Union"), it("3", "Reuters"), {**it("4", None), "embargo": "2027"}]}): c = stock.search("eu_av", "x")
        self.assertEqual([stock.credit_for(x) for x in c], ["ፋይል ቪዲዮ · © European Union"] * 2 + ["ፋይል ቪዲዮ · © Reuters · EU AV Service"])
        self.assertIn("third-party rights: Reuters", " ".join(rc.stock_item(c[2]["rights"], stock.credit_for(c[2]))[2]))

    def test_long_on_screen_credit_is_whole_and_readable(self):
        with open(os.path.join(REPO, "render.py"), encoding="utf-8") as f: s = f.read()
        ns = {}; i = s.index("def credit_fit("); exec(s[i:s.index("def spaced(", i)], ns); fit = ns["credit_fit"]
        width = lambda t, size: len(t) * size * 0.55
        self.assertEqual(fit(width, "Ann Example · CC BY 4.0", 734), (23, ["Ann Example · CC BY 4.0"]))
        for n in (3, 6, 9):
            credit = "ፎቶ: " + "Long Author Name " * n + "· CC BY-SA 4.0"; size, lines = fit(width, credit, 734)
            self.assertEqual(" ".join(lines), credit); self.assertLessEqual(len(lines), 2); self.assertTrue(all(width(x, size) <= 734 for x in lines))
            if len(credit) <= 140: self.assertGreaterEqual(size, 17, credit)

    def test_creative_commons_conditions(self):
        base = {"title": "T", "author": "Ann Example", "page": "https://x/1", "license_url": "https://cc/x"}
        for lic, cat, words in (("CC BY 4.0", rights.CC, []), ("CC BY-SA 3.0", rights.CC, ["ShareAlike"]), ("CC BY-NC 4.0", rights.ASK, ["NonCommercial"]), ("CC BY-ND 2.0", rights.ASK, ["NoDerivatives"]),
                                ("CC BY-NC-SA 4.0", rights.ASK, ["NonCommercial", "ShareAlike"]), ("CC BY-NC-ND 3.0 IGO", rights.ASK, ["NonCommercial", "NoDerivatives"]), ("CC BY-NonCommercial-ShareAlike 4.0", rights.ASK, ["NonCommercial", "ShareAlike"])):
            r = {**base, "license": lic}; got, lines, why = rc.stock_item(r, f"Ann Example · {lic}", rights.attribution(r)); self.assertEqual(got, cat, lic)
            self.assertEqual([w.split(":")[0] for w in why], words, lic); self.assertIn(f"Ann Example · {lic} (https://cc/x) · https://x/1", " ".join(lines))
        r = {**base, "license": "CC BY 4.0"}
        for k, name in (("author", "author"), ("license_url", "licence link"), ("page", "source page")):
            m = {**r, k: ""}; self.assertIn("not recorded by the source: " + name, " ".join(rc.stock_item(m, f"{m['author']} · CC BY 4.0", rights.attribution(m))[2]))
        long = {**r, "author": "The Photographers' Association of " + "Very Long Name " * 8 + "End"}; credit = f"{long['author']} · CC BY 4.0"
        why = rc.stock_item(long, credit, rights.attribution(long))[2]; self.assertEqual(len(why), 1); self.assertIn("check that it is readable", why[0])
        self.assertIn(long["author"], rights.attribution(long)); self.assertIn("lacks the full author", " ".join(rc.stock_item(long, credit[:60] + " · CC BY 4.0", credit[:60])[2]))

    def test_categories(self):
        for lic, want in (("CC0", rights.PD), ("Public domain", rights.PD), ("PD", rights.PD), ("CC PDM 1.0", rights.PD), ("CC BY 4.0", rights.CC), ("CC BY-SA 3.0", rights.CC), ("CC-BY-2.0", rights.CC),
                          ("CC BY-NC 4.0", rights.ASK), ("CC BY-ND 2.0", rights.ASK), ("CC BY-NC-SA 4.0", rights.ASK), ("", rights.UNKNOWN), (None, rights.UNKNOWN),
                          ("No known restrictions", rights.UNKNOWN), ("Some Licence", rights.UNKNOWN)):
            self.assertEqual(rights.category({"license": lic}), want, lic)

    def test_attribution(self):
        r = {"title": "T", "license": "CC BY 4.0", "license_url": "https://cc/4", "author": "Ann Example", "page": "https://x/1"}; cap = "x\n• " + rights.attribution(r)
        why = lambda credit, caption=cap, **k: " ".join(rc.stock_item({**r, **k}, credit, caption)[2])
        self.assertEqual(why("Ann Example · CC BY 4.0"), "")
        for credit, gone in (("Ann Ex · CC BY 4.0", "author"), ("Ann Example · CC BY", "licence"), ("", "author, licence")): self.assertEqual(why(credit), "on-screen credit lacks the full " + gone)
        self.assertIn("post caption lacks the full author, licence, licence link, source page", why("Ann Example · CC BY 4.0", "no credits"))
        self.assertIn("not recorded by the source: author", why("CC BY 4.0", author=""))
        self.assertIn("credit line", why("Ann Example · CC BY 4.0", credit_line="Photo by Ann / Heritage"))
        self.assertIn("Photo by Ann / Heritage", rights.attribution({**r, "credit_line": "Photo by Ann / Heritage"}))
        self.assertEqual(rc.stock_item({"license": "CC0", "author": "Ann"}, "", "")[2], [])
        self.assertTrue(rc.stock_item({"license": "CC0", "uploader_claim": True}, "")[2])

    def test_provider_terms_are_not_a_file_licence(self):
        terms = {"provider_terms": "Some License", "provider_terms_url": "u"}
        self.assertEqual(rights.category(terms), rights.STOCK); self.assertEqual(rights.category({**terms, "license": "CC0"}), rights.PD); self.assertEqual(rights.category({**terms, "license": "CC BY-NC 4.0"}), rights.ASK)
        c = {"src": "mixkit", "id": 1, "page": "p", "user": "Mixkit"}; c["rights"] = stock.rights_for(c); self.assertEqual(c["rights"]["license"], "")
        for kind in ("Free", "Restricted"):
            with mock.patch.object(stock, "_text", lambda *a, **k: f'"license":"https://mixkit.co/license/#video{kind}"'): r = stock.asset_rights(c)
            self.assertEqual((r["license"], rights.category(r)), (f"Mixkit Stock Video {kind} License", rights.STOCK)); why = " ".join(rc.stock_item(r, "")[2])
            self.assertIn("not verified", why); self.assertEqual("Restricted" in why, kind == "Restricted")
        with mock.patch.object(stock, "_text", side_effect=OSError("offline")), redirect_stdout(io.StringIO()): self.assertEqual(stock.asset_rights(c)["license"], "")


    def test_public_domain_is_a_note_not_a_warning(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "r.json")
            with open(p, "w") as f: json.dump({"stories": [{"l1": "A", "l2": "B", "photo": {"flickr": "q"}, "photo_path": "x", "photo_rights": {"license": "CC0", "source": "Flickr", "id": 1}}]}, f)
            out = io.StringIO()
            with redirect_stdout(out): rc.main(p, None, os.path.join(d, "none.json"))
        self.assertNotIn("WARNING", out.getvalue()); self.assertIn("Category: Public domain", out.getvalue())

    def test_no_licence_facts_is_unknown(self):  # e.g. a clip cached before licences were kept
        m = rc.check({"stories": [{"video": {"pexels": "q", "id": 3}, "video_path": "x", "video_rights": None}]}, [])[0]
        self.assertEqual(m["category"], rights.UNKNOWN); self.assertTrue(m["why"])

    def test_every_source_keeps_its_licence_facts(self):
        keys = {k: "k" for k in ("PIXABAY_API_KEY", "PEXELS_API_KEY", "COVERR_API_KEY", "UNSPLASH_ACCESS_KEY", "FLICKR_API_KEY")}
        px = {"medium": {"url": "u", "thumbnail": "t"}}
        canned = {"pixabay": {"hits": [{"id": 1, "user": "Ann", "pageURL": "p", "duration": 9, "videos": px}]}, "pixabay_photo": {"hits": [{"id": 1, "user": "Ann", "pageURL": "p", "largeImageURL": "u", "previewURL": "t"}]},
                  "pexels": {"videos": [{"id": 1, "url": "p", "duration": 9, "user": {"name": "Ann"}, "video_files": [{"file_type": "video/mp4", "width": 1280, "link": "u"}]}]},
                  "coverr": {"hits": [{"id": 1, "urls": {"mp4": "u"}}]}, "nasa": {"collection": {"items": [{"data": [{"nasa_id": "1"}], "href": "u"}]}},
                  "archive": {"response": {"docs": [{"identifier": "1", "title": "t", "creator": "A long creator name here", "licenseurl": "https://creativecommons.org/licenses/by/4.0/", "collection": ["opensource"]}]}},
                  "eu_av": {"items": [{"reference": "1", "solrVideoFiles": [{"type": "H264_720", "url": "u.mp4"}]}]},
                  "unsplash": {"results": [{"id": "1", "urls": {"small": "s", "regular": "u"}, "links": {"html": "p"}, "user": {"name": "Ann"}}]},
                  "flickr": {"photos": {"photo": [{"id": "1", "owner": "o", "ownername": "A long owner name here", "url_l": "u", "license": "4"}]}},
                  "openverse": {"results": [{"id": "1", "url": "u", "creator": "A long creator name here", "foreign_landing_url": "p", "license": "by-sa", "license_version": "2.0", "license_url": "https://cc/2", "attribution": "full text"}]}}
        want = {"nasa": rights.UNKNOWN, "archive": rights.CC, "flickr": rights.CC, "openverse": rights.CC}
        for src, reply in canned.items():
            with mock.patch.dict(os.environ, keys), mock.patch.object(stock, "_json", lambda *a, **k: reply): got = stock.search(src, "q")
            self.assertEqual(len(got), 1, src); r = got[0]["rights"]
            self.assertEqual(rights.category(r), want.get(src, rights.STOCK), src); self.assertTrue(r["source"] and r["id"] and r["author"], src)
            self.assertEqual("provider_terms" in r, src not in want); self.assertEqual(r["license"] == "", src in ("nasa", *(set(canned) - set(want))))  # terms never pass as a licence
            if rights.needs_attribution(r):  # complete name, licence with version, links, and all of it in the on-screen credit
                self.assertTrue(r["license_url"] and r["page"], src); credit = stock.credit_for(got[0], True); self.assertIn(r["author"], credit); self.assertIn(r["license"], credit)
            if src in ("archive", "flickr"): self.assertIn("name here", r["author"])
        with mock.patch.object(stock, "_text", lambda *a, **k: '<a href="/free-stock-video/a-clip-12/">'): r = stock.search("mixkit", "q")[0]["rights"]
        self.assertEqual(rights.category(r), rights.STOCK)

if __name__ == "__main__": unittest.main()
