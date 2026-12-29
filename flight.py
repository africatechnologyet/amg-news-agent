"""The "flight" look (edition.json: "look": "flight"): one non-stop camera flight over a satellite Earth.
Countries are filled with their waving flag, a hot border glows red, and cards take turns under the map (beats.py).
render.py calls bind(globals()) and then uses scene(i) for every story. Nothing here changes the classic look."""
import os, math, hashlib, urllib.request
import numpy as np, cv2, cairocffi as cairo
import beats, globe
R = None                                   # render.py's namespace
PX, PY, TILT = 540, 660, math.radians(20)  # where the story's place sits on screen
TW, TH, AX, AY = 2600, 3600, 1300, 1400    # map texture size, and the place's position in it
CLOSE = 3.0      # spans below this (degrees across the screen) are "aerial": Landsat imagery, exact 1:10m borders, no flag fill (editor, 29 Dec 2026)
try:
    import pickle as _pk; B10 = _pk.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "borders10.pkl"), "rb"))  # Natural Earth 1:10m land borders (public domain)
except Exception: B10 = []
SLOT = 1385                                # bottom edge of the card zone (subtitles start at 1400)
NAMES = {"231": "ኢትዮጵያ", "232": "ኤርትራ", "729": "ሱዳን", "728": "ደቡብ ሱዳን", "706": "ሶማሊያ", "262": "ጅቡቲ", "404": "ኬንያ", "818": "ግብፅ",
         "887": "የመን", "682": "ሳዑዲ ዓረቢያ", "784": "ኤምሬቶች", "800": "ኡጋንዳ", "180": "ዲ.አር. ኮንጎ", "422": "ሊባኖስ", "376": "እስራኤል", "804": "ዩክሬን", "368": "ኢራቅ", "566": "ናይጄሪያ", "192": "ኩባ", "688": "ሰርቢያ", "826": "ብሪታንያ", "840": "አሜሪካ", "156": "ቻይና", "643": "ሩሲያ", "792": "ቱርክ"}
YEL, WHT, REDC = (1, 0.82, 0.2), (1, 1, 1), (1, 0.27, 0.25)

def bind(g):
    global R
    R = type("NS", (), {"__getattr__": lambda s, k: g[k]})(); globe.bind(R)

# ---------------- map textures ----------------
def _gibs(layer, lon0, my0, ppd):
    k = math.pi / 180 * 6378137.0
    bb = f"{(lon0 - AX / ppd) * k:.0f},{(my0 - (TH - AY) / ppd) * k:.0f},{(lon0 + (TW - AX) / ppd) * k:.0f},{(my0 + AY / ppd) * k:.0f}"
    fn = os.path.join(R.WORK, "gibs_" + hashlib.md5((layer + bb).encode()).hexdigest()[:12] + ".jpg")
    if not os.path.exists(fn):
        url = ("https://gibs.earthdata.nasa.gov/wms/epsg3857/best/wms.cgi?SERVICE=WMS&REQUEST=GetMap&VERSION=1.3.0&LAYERS=" + layer +
               f"&STYLES=&CRS=EPSG:3857&BBOX={bb}&WIDTH={TW * 3 // 4}&HEIGHT={TH * 3 // 4}&FORMAT=image/jpeg")
        for k_ in range(3):
            try:
                d = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "AMG-news-agent/1.0"}), timeout=60).read()
                if d[:2] == b"\xff\xd8":
                    tmp = f"{fn}.{os.getpid()}"; open(tmp, "wb").write(d); os.replace(tmp, fn); break
            except Exception as e: print("WARNING: satellite map try", k_ + 1, "failed:", e)
    im = cv2.imread(fn) if os.path.exists(fn) else None
    return None if im is None else cv2.resize(im, (TW, TH), interpolation=cv2.INTER_CUBIC)

def _lines(c, P, lines):
    for l in lines:
        xs, ys = P(l[:, 0], l[:, 1])
        if xs.max() < -200 or xs.min() > TW + 200 or ys.max() < -200 or ys.min() > TH + 200: continue
        c.move_to(xs[0], ys[0])
        for a, b in zip(xs[1:], ys[1:]): c.line_to(a, b)

def _paths(c, P, polys, lon0):
    off = 360 * round((lon0 - np.mean(polys[0][0][:, 0])) / 360)
    for poly in polys:
        for r in poly:
            xs, ys = P(r[:, 0] + off, r[:, 1]); c.move_to(xs[0], ys[0])
            for a, b in zip(xs[1:], ys[1:]): c.line_to(a, b)
            c.close_path()

def _mask(P, polys, lon0):
    s = cairo.ImageSurface(cairo.FORMAT_A8, TW, TH); c = cairo.Context(s); c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    _paths(c, P, polys, lon0); c.fill(); s.flush()
    return np.frombuffer(s.get_data(), np.uint8).reshape(TH, s.get_stride())[:, :TW].copy()

class Tex:
    """A flat Mercator texture around one place; .plain has no flags, .img has them, .wave is the flag area."""
    def __init__(s, lon, lat, span, hi=(), night=False, fa=0.92):
        s.lon, s.my, s.span, s.ppd = lon, float(R.merc(lat)), span, R.W / span
        P = lambda lo, la: (AX + (lo - s.lon) * s.ppd, AY - (R.merc(la) - s.my) * s.ppd)
        close = span < CLOSE
        im = _gibs("Landsat_WELD_CorrectedReflectance_TrueColor_Global_Annual", lon, s.my, s.ppd) if close else None   # NASA Landsat 30 m: towns and roads show
        if im is None: im = _gibs("BlueMarble_ShadedRelief_Bathymetry", lon, s.my, s.ppd)
        if im is None:
            im = np.empty((TH, TW, 3), np.uint8); im[:] = (70, 38, 16)
            for v in R.COUNTRIES.values(): im[_mask(P, v["polys"], lon) > 127] = (70, 105, 112)
        im = globe.grade(im, night, _gibs("VIIRS_Black_Marble", lon, s.my, s.ppd) if night else None)
        sf, c = R.surf(TW, TH)
        if close and B10:
            names = {R.COUNTRIES[h]["name"] for h in hi if h in R.COUNTRIES}
            _lines(c, P, [l for a, b, ls in B10 for l in ls]); c.set_source_rgba(1, 1, 1, 0.5); c.set_line_width(2.2); c.stroke()
            _lines(c, P, [l for a, b, ls in B10 if a in names or b in names for l in ls])
            c.set_source_rgba(0, 0, 0, 0.35); c.set_line_width(12); c.stroke_preserve(); c.set_source_rgba(1, 1, 1, 0.95); c.set_line_width(4.5); c.stroke()
            _over(im, R.to_np(sf)); s.plain = im; s.img = im; s.wave = None; s.P = P
            return   # aerial view: the real ground, no flag painted over it
        for v in R.COUNTRIES.values(): _paths(c, P, v["polys"], lon)
        c.set_source_rgba(1, 1, 1, 0.42); c.set_line_width(1.8); c.stroke(); _over(im, R.to_np(sf))
        s.plain = im; s.img = im; s.wave = None; s.P = P
        if not hi: return
        im = im.copy(); s.wave = np.zeros((TH, TW), np.uint8)
        lum = cv2.cvtColor(s.plain, cv2.COLOR_BGR2GRAY)
        relief = cv2.convertScaleAbs(cv2.addWeighted(lum, 1.0, cv2.resize(cv2.GaussianBlur(cv2.resize(lum, (TW // 8, TH // 8)), (0, 0), 12), (TW, TH)), -1.0, 118))
        for cid in hi:
            polys = R.COUNTRIES[cid]["polys"]; m = _mask(P, polys, lon)
            big = max(polys, key=lambda p: np.ptp(p[0][:, 0]) * np.ptp(p[0][:, 1]))[0]
            off = 360 * round((lon - big[:, 0].mean()) / 360); xs, ys = P(big[:, 0] + off, big[:, 1])
            x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max(); fl = cv2.imread(os.path.join(R.HERE, "assets", "flags", f"{cid}.webp"))
            if fl is None: fl = np.full((540, 720, 3), (40, 30, 200), np.uint8)
            fh, fw = fl.shape[:2]; vx0, vy0, vx1, vy1 = max(int(x0), 0), max(int(y0), 0), min(int(x1) + 1, TW), min(int(y1) + 1, TH)
            if vx1 <= vx0 or vy1 <= vy0: continue
            gx, gy = np.meshgrid(np.arange(vx0, vx1, dtype=np.float32), np.arange(vy0, vy1, dtype=np.float32))
            u, v = (gx - x0) / (x1 - x0), (gy - y0) / (y1 - y0)
            v = 0.5 + (v - 0.5) * 0.97 + 0.022 * np.sin(u * 9.5 + 0.8)       # cloth folds baked into the stripes
            cl = cv2.remap(fl, (u * (fw - 1)).astype(np.float32), (v * (fh - 1)).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            roi = im[vy0:vy1, vx0:vx1]; rl = relief[vy0:vy1, vx0:vx1]
            cl = cv2.multiply(cl, cv2.merge([rl] * 3), scale=1 / (138 if night else 122))
            a = cv2.convertScaleAbs(m[vy0:vy1, vx0:vx1], alpha=fa); a3 = cv2.merge([a] * 3)
            roi[:] = cv2.add(cv2.multiply(cl, a3, scale=1 / 255), cv2.multiply(roi, 255 - a3, scale=1 / 255)); s.wave = cv2.max(s.wave, cv2.convertScaleAbs(m, alpha=min(1.0, fa * 1.1)))
        sf, c = R.surf(TW, TH); c.set_line_join(cairo.LINE_JOIN_ROUND)
        for cid in hi: _paths(c, P, R.COUNTRIES[cid]["polys"], lon)
        c.set_source_rgba(0, 0, 0, 0.35); c.set_line_width(12); c.stroke_preserve(); c.set_source_rgba(1, 1, 1, 0.95); c.set_line_width(4.5); c.stroke()
        _over(im, R.to_np(sf)); s.img = im

def _over(im, el):
    a = el[..., 3]; ys, xs = np.where(a.any(1))[0], np.where(a.any(0))[0]
    if not len(ys): return
    sl = np.s_[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1]; ia = 255 - el[sl][..., 3]
    im[sl] = cv2.add(cv2.multiply(im[sl], cv2.merge([ia] * 3), scale=1 / 255), el[sl][..., :3].copy())

def front_line(hi):
    """The border shared by the first two highlighted countries, as lon/lat runs."""
    if len(hi) < 2: return []
    na, nb = (R.COUNTRIES[h]["name"] if h in R.COUNTRIES else "" for h in hi[:2])
    exact = [l for a, b, ls in B10 if {a, b} == {na, nb} for l in ls]
    if exact: return exact
    key = lambda p: (round(float(p[0]), 4), round(float(p[1]), 4))
    B = {key(p) for poly in R.COUNTRIES[hi[1]]["polys"] for r in poly for p in r}; out = []
    for poly in R.COUNTRIES[hi[0]]["polys"]:
        for r in poly:
            run = []
            for p in list(r):
                if key(p) in B: run.append(p)
                else:
                    if len(run) > 1: out.append(np.array(run))
                    run = []
            if len(run) > 1: out.append(np.array(run))
    return out

# ---------------- camera ----------------
class Cam:
    """lon, Mercator y and span (degrees across the screen) at the story's place."""
    def __init__(s, lon, my, span): s.lon, s.my, s.span = lon, my, span
    def H(s, tex):
        k = tex.span / s.span; tx, ty = AX + (s.lon - tex.lon) * tex.ppd, AY - (s.my - tex.my) * tex.ppd; fl = 2600.0
        M = np.array([[k, 0, -k * tx], [0, k, -k * ty], [0, 0, 1]], np.float64)
        T = np.array([[fl, 0, 0], [0, fl * math.cos(TILT), 0], [0, -math.sin(TILT), fl]], np.float64)
        return np.array([[1, 0, PX], [0, 1, PY], [0, 0, 1]], np.float64) @ T @ M
    def shot(s, tex, img): return cv2.warpPerspective(img, s.H(tex), (R.W, R.H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    def xy(s, tex, lon, lat):
        x, y = tex.P(lon, lat); v = s.H(tex) @ np.array([x, y, 1.0]); return v[0] / v[2], v[1] / v[2]
    def ok(s, tex):
        """How far this texture may be trusted for this view (0..1): sharp enough and not off its edge."""
        k = tex.span / s.span; d = max(abs(s.lon - tex.lon), abs(s.my - tex.my)) * tex.ppd
        return min(1, max(0, (k - 0.62) / 0.3)) * min(1, max(0, (700 - d) / 300))

def raw_span(st): return min(max(float(st["span"]), 0.08), 100.0)
def is_close(st):
    """City/town story (span <= 8, or "close": true): the dive ends on the place itself, not on the whole country (editor, 29 Dec 2026)."""
    c = st.get("close"); return bool(c) if c is not None else raw_span(st) <= 8
def story_span(st):
    """Close view: never so close that one flag fills the whole screen, except city/town stories (is_close), whose flag is faded."""
    o = opening(st); s = raw_span(st)
    if is_close(st): return s
    return max(s, 0.62 * o[2]) if o and o[2] < 60 else s
def flag_alpha(st):
    if is_close(st): return 0.45 if st.get("conflict") else 0.16   # zoomed in on a city: the place shows through the flag
    return 0.92 if (st.get("conflict") or not opening(st)) else 0.42
def opening(st):
    """Wide first view: (lon, Mercator y, span) that shows the story's countries whole, or None if the place view already does."""
    X, Y = [], []
    for cid in st["hi"][:3]:
        if cid not in R.COUNTRIES: continue
        big = max(R.COUNTRIES[cid]["polys"], key=lambda p: np.ptp(p[0][:, 0]) * np.ptp(p[0][:, 1]))[0]; X += [big[:, 0].min(), big[:, 0].max()]; Y += [R.merc(big[:, 1].min()), R.merc(big[:, 1].max())]
    s = raw_span(st)
    if st.get("link"): X.append(float(st["link"][0])); Y.append(float(R.merc(st["link"][1])))
    if not X or st.get("dive") is False: return None
    w = max(max(X) - min(X), (max(Y) - min(Y)) * 1.75) * 1.12
    if w > 60: return (st["lon"], float(R.merc(st["lat"])), 60.0) if s < 40 else None   # very large country: start wide over the place
    my, cy = float(R.merc(st["lat"])), float((max(Y) + min(Y)) / 2); cy = max(cy, my - 150 * w / R.W)   # the place itself stays below the headline
    return ((max(X) + min(X)) / 2, cy, w) if w > s * 1.35 else None
def hold(i, t):
    """While a story is told: whole countries first, then a dive to the place, then a slow push-in."""
    st = R.STORIES[i]; d = R.DURS[str(i)]; s = story_span(st); lon, my = st["lon"], float(R.merc(st["lat"])); sp = s / (1 + 0.16 * t / max(d, 1)); o = opening(st)
    if o:
        q = 0.0 if st.get("link") else _smooth((t - beats.dive_at(i == 0)) / (beats.DIVE * (1.8 if s < CLOSE else 1)));   # a link needs both ends in view
        w = o[2] / (1 + 0.012 * t); sp = math.exp(math.log(w) * (1 - q) + math.log(sp) * q)
        k = q if abs(o[2] - s) < 1e-6 else min(1, max(0, (w - sp) / (w - s))) if w > s else q; lon, my = o[0] * (1 - k) + lon * k, o[1] * (1 - k) + my * k
    return Cam(lon + s * 0.006 * math.sin(t * 0.35), my + s * 0.004 * math.sin(t * 0.27), sp)

def _smooth(p): p = min(max(p, 0), 1); return p * p * p * (p * (6 * p - 15) + 10)

def shade_tex():
    y = np.arange(1920, dtype=np.float32)[:, None]
    t = np.clip((y - 230) / 330, 0, 1); t = 0.42 + 0.58 * (t * t * (3 - 2 * t)); b = np.clip((y - 1050) / 800, 0, 1); b = 1 - 0.42 * (b * b * (3 - 2 * b))
    return cv2.merge([np.repeat((t * b * 255).astype(np.uint8), 1080, 1)] * 3)

# ---------------- elements ----------------
def sheen(c, x, y, w, h, r, rim=0.6):
    """Glass finish for a plate: soft light from the top, a diagonal gleam and a bright rim."""
    c.save(); R.rrect(c, x, y, w, h, r); c.clip()
    g = cairo.LinearGradient(0, y, 0, y + h); g.add_color_stop_rgba(0, 1, 1, 1, 0.26); g.add_color_stop_rgba(0.42, 1, 1, 1, 0.05); g.add_color_stop_rgba(1, 1, 1, 1, 0.0); c.set_source(g); c.paint()
    k = min(w, 900) * 0.22; c.move_to(x + w * 0.08, y); c.line_to(x + w * 0.08 + k, y); c.line_to(x + w * 0.08 + k - h * 0.7, y + h); c.line_to(x + w * 0.08 - h * 0.7, y + h); c.close_path(); c.set_source_rgba(1, 1, 1, 0.07); c.fill(); c.restore()
    R.rrect(c, x + 1, y + 1, w - 2, h - 2, r); g = cairo.LinearGradient(x, y, x + w, y + h); g.add_color_stop_rgba(0, 1, 1, 1, min(1, rim + 0.3)); g.add_color_stop_rgba(0.5, 1, 1, 1, rim * 0.45); g.add_color_stop_rgba(1, 1, 1, 1, rim)
    c.set_source(g); c.set_line_width(2.4); c.stroke()
def gcomp(f, el, x, y, op=1.0, scale=1.0):
    """Lay a glass plate on the picture: what lies behind the plate itself is blurred (its soft shadow is not)."""
    if op <= 0.003: return
    h0, w0 = el.shape[:2]; w, h = max(1, int(w0 * scale)), max(1, int(h0 * scale)); bx, by = int(round(x + (w0 - w) / 2)), int(round(y + (h0 - h) / 2))
    x0, y0, x1, y1 = max(bx, 0), max(by, 0), min(bx + w, R.W), min(by + h, R.H)
    if x1 - x0 > 8 and y1 - y0 > 8:
        a = cv2.resize(el[..., 3], (w, h))[y0 - by:y1 - by, x0 - bx:x1 - bx]; m = cv2.convertScaleAbs(cv2.threshold(a, 84, 255, cv2.THRESH_BINARY)[1], alpha=min(op, 1)); m3 = cv2.merge([cv2.blur(m, (3, 3))] * 3)
        roi = f[y0:y1, x0:x1]; sm = cv2.GaussianBlur(cv2.resize(roi, (max(2, (x1 - x0) // 6), max(2, (y1 - y0) // 6)), interpolation=cv2.INTER_AREA), (0, 0), 4.5); bl = cv2.convertScaleAbs(cv2.resize(sm, (x1 - x0, y1 - y0)), alpha=1.12, beta=6)
        roi[:] = cv2.add(cv2.multiply(bl, m3, scale=1 / 255), cv2.multiply(roi, 255 - m3, scale=1 / 255))
    R.comp(f, el, x, y, op, scale)
def letters(c, t, face, size, x, y, col):
    for r, e in R.runs(t): R._sel(c, face, size, e); c.set_source_rgb(*col); c.move_to(x, y); c.show_text(r); x += c.text_extents(r)[4]
def plate(text, size, color=WHT, sub="", center=False):
    """Place name on a small frosted-glass plate."""
    s0, c0 = R.surf(8, 8); R.font(c0, R.FB, size); w = R.tw(c0, text); ss = int(size * 0.60); R.font(c0, R.FS, ss); w2 = R.tw(c0, sub) if sub else 0
    W_ = int(max(w, w2)) + 44; H_ = int(size * 1.36 + (ss * 1.32 if sub else 0)) + 14; s, c = R.surf(W_ + 4, H_ + 4)
    R.rrect(c, 2, 2, W_, H_, 18); c.set_source_rgba(0.05, 0.08, 0.16, 0.40); c.fill(); sheen(c, 2, 2, W_, H_, 18, 0.5)
    letters(c, text, R.FB, size, 2 + ((W_ - w) / 2 if center else 22), 8 + size * 1.0, color)
    if sub: letters(c, sub, R.FS, ss, 24, 8 + size * 1.30 + ss * 0.84, (0.93, 0.95, 1))
    return R.to_np(s)

def _shadow(c, x, y, w, h, r):
    for k in range(7, 0, -1): R.rrect(c, x - k * 2, y - k * 2 + 8, w + 4 * k, h + 4 * k, r + 2 * k); c.set_source_rgba(0, 0, 0, 0.035); c.fill()
    c.save(); c.set_operator(cairo.OPERATOR_CLEAR); R.rrect(c, x, y, w, h, r); c.fill(); c.restore()   # nothing dark behind the glass

def el_news(st):
    """White news card: outlet on a dark bar, key phrase waiting for its marker. Returns (dark layer, marker boxes)."""
    w, pad = 960, 34; s0, c0 = R.surf(8, 8); size = 46; words = [[wd, h] for t, h in st["body"] for wd in t.split(" ") if wd]
    while True:
        R.font(c0, R.FB, size); sp = R.tw(c0, " "); lines, cur, cw = [], [], 0
        for wd, h in words:
            ww = R.tw(c0, wd)
            if cur and cw + sp + ww > w - 2 * pad: lines.append(cur); cur, cw = [], 0
            cw += (sp if cur else 0) + ww; cur.append((wd, h, ww))
        lines.append(cur)
        if len(lines) <= 3 or size <= 34: break
        size -= 4
    lh = int(size * 1.42); h = 70 + 24 + lh * len(lines) + 66; m = 20; s, c = R.surf(w + 2 * m, h + 2 * m + 8); marks = []
    _shadow(c, m, m, w, h, 14); c.save(); R.rrect(c, m, m, w, h, 14); c.clip()
    c.set_source_rgba(0.98, 0.985, 1, 0.76); c.rectangle(m, m + 70, w, h); c.fill(); c.set_source_rgba(0.045, 0.06, 0.14, 0.62); c.rectangle(m, m, w, 70); c.fill()
    c.set_source_rgb(*R.RED); c.rectangle(m, m, 12, 70); c.fill(); c.restore(); sheen(c, m, m, w, h, 14, 0.75)
    R.font(c, R.FB, 32); c.set_source_rgb(1, 1, 1); c.move_to(m + pad, m + 47); R.show(c, st["src"])
    D = st.get("date", R.DATE); R.font(c, R.FS, 24); c.set_source_rgba(1, 1, 1, 0.8); c.move_to(m + w - pad - R.tw(c, D), m + 45); R.show(c, D)
    y = m + 70 + 24; R.font(c, R.FB, size)
    for ln in lines:
        x = m + pad; run = None
        for wd, hl, ww in ln:
            if hl: run = [run[0] if run else x - 8, x + ww + 8]
            elif run: marks.append((run[0], y, run[1], y + lh - 6)); run = None
            c.set_source_rgb(0.05, 0.06, 0.1); c.move_to(x, y + lh * 0.5 + size * 0.34); R.show(c, wd); x += ww + sp
        if run: marks.append((run[0], y, run[1], y + lh - 6))
        y += lh
    y += 8; R.font(c, R.FB, 23); pw = R.tw(c, st["pill"]); R.rrect(c, m + pad, y, pw + 28, 38, 6); c.set_source_rgb(*R.RED); c.fill()
    c.set_source_rgb(1, 1, 1); c.move_to(m + pad + 14, y + 28); R.show(c, st["pill"])
    R.font(c, R.FS, 25); c.set_source_rgba(0.1, 0.12, 0.2, 0.75); c.move_to(m + pad + pw + 46, y + 28); R.show(c, st["detail"])
    return R.to_np(s), marks

def draw_news(f, card, marks, x, y, op, sc, t):
    """Red marker sweeps over the key phrase, one line after the other."""
    el = card
    if t > 0:
        el = card.copy(); tt = t
        for a, y0, b, y1 in marks:
            p = R.ease(tt / 0.45); tt -= 0.4
            if p <= 0: break
            r = el[int(y0):int(y1), int(a):int(a + (b - a) * p)]; r[..., :3] = cv2.multiply(r[..., :3].copy(), (0.66, 0.66, 1.0, 0)) if r.size else r[..., :3]
    gcomp(f, el, x, y, op, sc)

def el_box(cap, h=0):
    w, m = 860, 20; h = h or 240; s, c = R.surf(w + 2 * m, h + 2 * m + 8); _shadow(c, m, m, w, h, 18)
    R.rrect(c, m, m, w, h, 18); c.set_source_rgba(0.04, 0.06, 0.14, 0.50); c.fill(); sheen(c, m, m, w, h, 18, 0.75)
    R.font(c, R.FS, 34); c.set_source_rgba(1, 1, 1, 0.8); c.move_to(m + 36, m + 58); R.show(c, cap)
    return R.to_np(s)

ICONS = ("person", "house", "soldier", "truck", "tree")
def el_icon(kind, col, z=52):
    s, c = R.surf(z, z); c.scale(z / 24, z / 24); c.set_source_rgb(*col)
    if kind == "house": c.move_to(12, 2); c.line_to(23, 12); c.line_to(20, 12); c.line_to(20, 22); c.line_to(14.5, 22); c.line_to(14.5, 15); c.line_to(9.5, 15); c.line_to(9.5, 22); c.line_to(4, 22); c.line_to(4, 12); c.line_to(1, 12); c.close_path(); c.fill()
    elif kind == "soldier": c.arc(12, 11, 9, math.pi, 0); c.close_path(); c.fill(); R.rrect(c, 1.5, 11, 21, 3, 1.5); c.fill(); c.arc(12, 14, 5.5, 0, math.pi); c.fill()
    elif kind == "truck": R.rrect(c, 1, 6, 13, 10, 1); c.fill(); R.rrect(c, 15, 9, 8, 7, 1); c.fill(); c.arc(6, 18, 2.6, 0, 7); c.fill(); c.arc(18, 18, 2.6, 0, 7); c.fill()
    elif kind == "tree": c.arc(12, 9, 7.5, 0, 7); c.fill(); c.rectangle(10.7, 14, 2.6, 8); c.fill()
    else: c.arc(12, 7, 4.6, 0, 7); c.fill(); R.rrect(c, 3.5, 13, 17, 10, 5); c.fill(); c.rectangle(3.5, 18, 17, 5); c.fill()
    return R.to_np(s)

def lay_icons(ic):
    """Rows of small figures: {"kind","n","hot","note"}; hot ones are orange."""
    n = min(int(ic.get("n", 0)), 80); per = 20 if n > 60 else 15 if n > 24 else 10 if n > 10 else max(n, 1); z = {20: 46, 15: 54}.get(per, 74); k = ic.get("kind", "person")
    A, B = el_icon(k, WHT, z - 8), el_icon(k, (1, 0.55, 0.25), z - 8); rows = (n + per - 1) // per
    return [((R.W - per * z) / 2 + (j % per) * z, (j // per) * z, B if j < int(ic.get("hot", 0)) else A) for j in range(n)], rows * z

# ---------------- subtitles: big words on frosted glass, the spoken one in yellow ----------------
def make_subs(name, text):
    L = R.VLEN.get(name)
    if not R.SUBS_ON or not L or not text: return []
    ch = R.sub_chunks(text, 44); tot = sum(R._wt(w) for c in ch for w in c.split()); t, out = R.VOFF, []
    for q in ch:
        ws = q.split(); size = 68; s0, c0 = R.surf(8, 8)
        while size > 42:
            R.font(c0, R.FB, size)
            if R.tw(c0, q) < 880: break
            size -= 4
        R.font(c0, R.FB, size); sp = R.tw(c0, " "); wd = [R.tw(c0, w) for w in ws]; W_ = int(sum(wd) + sp * (len(ws) - 1)) + 76; H_ = int(size * 1.36) + 26; t0 = t; line = []
        for k, w in enumerate(ws):
            s, c = R.surf(W_ + 4, H_ + 4); R.rrect(c, 2, 2, W_, H_, 30); c.set_source_rgba(0.05, 0.08, 0.16, 0.42); c.fill(); sheen(c, 2, 2, W_, H_, 30, 0.55); x = 40
            for m, (v, n) in enumerate(zip(ws, wd)): letters(c, v, R.FB, size, x, 2 + H_ / 2 + size * 0.36, YEL if m == k else WHT); x += n + sp
            d = L * R._wt(w) / tot; line.append((t, t + d, R.to_np(s))); t += d
        out.append((t0, t, line))
    return out
def draw_subs(f, subs, t):
    for t0, t1, line in subs:
        if t0 - 0.03 <= t < t1:
            for a, b, el in line:
                if t < b or b == t1: gcomp(f, el, (R.W - el.shape[1]) / 2, 1412, min(1, (t - t0 + 0.06) / 0.1), 0.95 + 0.05 * R.back((t - t0 + 0.03) / 0.2)); return

# ---------------- badges and effects ----------------
BADGES = ("tank", "drone", "missile", "virus", "money", "ban_money", "bank", "ball", "house", "factory", "phone", "doc", "alarm", "people", "plane", "power", "shield", "vote", "water", "food")
def icon(c, k):
    """White glyph on a 24 x 24 grid."""
    c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_line_width(2)
    def P(*p, fill=True):
        c.move_to(*p[0]); [c.line_to(*q) for q in p[1:]]
        if fill: c.close_path(); c.fill()
        else: c.stroke()
    def O(x, y, r, fill=True): c.new_sub_path(); c.arc(x, y, r, 0, 2 * math.pi); (c.fill if fill else c.stroke)()
    def B(x, y, w, h, r=1.0, fill=True): R.rrect(c, x, y, w, h, r); (c.fill if fill else c.stroke)()
    if k == "tank": B(2, 13, 20, 7, 3.4); B(7, 8, 9, 4.4, 1.6); P((15, 9.6), (23, 7.4), fill=False)
    elif k == "drone": B(9, 10, 6, 4, 1.5); P((9, 11), (4, 8), fill=False); P((15, 11), (20, 8), fill=False); P((1.5, 7), (7, 7), fill=False); P((17, 7), (22.5, 7), fill=False); P((9, 15), (7, 18), fill=False); P((15, 15), (17, 18), fill=False)
    elif k == "missile": P((3, 21), (14, 10), (17, 5), (21, 3), (19, 7), (14, 10), fill=False); P((14.5, 6.5), (21.5, 2.5), (17.5, 9.5), (8, 19), (5, 16)); P((4, 14), (8, 14), (10, 20), (10, 23))
    elif k == "virus":
        O(12, 12, 5.4)
        for q in range(8): a = q * math.pi / 4; P((12 + 5 * math.cos(a), 12 + 5 * math.sin(a)), (12 + 9 * math.cos(a), 12 + 9 * math.sin(a)), fill=False); O(12 + 9.6 * math.cos(a), 12 + 9.6 * math.sin(a), 1.3)
    elif k in ("money", "ban_money"):
        B(2, 6, 20, 12, 1.5, False); O(12, 12, 3); O(5.4, 12, 0.9); O(18.6, 12, 0.9)
        if k == "ban_money": c.set_line_width(2.8); P((3, 21), (21, 3), fill=False)
    elif k == "bank": P((2, 9), (12, 3), (22, 9)); [B(x, 10.5, 2.4, 7, 0.4) for x in (4.2, 8.6, 13, 17.4)]; B(2, 19, 20, 2.4, 0.5)
    elif k == "ball":
        O(12, 12, 9.4, False); P(*[(12 + 3.7 * math.sin(q * 2 * math.pi / 5), 12 - 3.7 * math.cos(q * 2 * math.pi / 5)) for q in range(5)])
        for q in range(5): a = q * 2 * math.pi / 5; P((12 + 3.7 * math.sin(a), 12 - 3.7 * math.cos(a)), (12 + 9 * math.sin(a), 12 - 9 * math.cos(a)), fill=False)
    elif k == "house": P((12, 2.5), (22.5, 12), (19.5, 12), (19.5, 21), (14.4, 21), (14.4, 15), (9.6, 15), (9.6, 21), (4.5, 21), (4.5, 12), (1.5, 12))
    elif k == "factory": P((2, 21), (2, 11), (8, 14.5), (8, 11), (14, 14.5), (14, 11), (16, 12), (16.8, 3), (20, 3), (21.5, 21))
    elif k == "phone": B(6.5, 2, 11, 20, 2.2, False); P((10.5, 18.8), (13.5, 18.8), fill=False); P((10, 8), (15, 11), (10, 14))
    elif k == "doc": P((5, 2.5), (14.5, 2.5), (19.5, 7.5), (19.5, 21.5), (5, 21.5), (5, 2.5), fill=False); [P((8.3, y), (16.2, y), fill=False) for y in (10.5, 14, 17.5)]
    elif k == "alarm": O(12, 13, 8, False); P((12, 8.5), (12, 13), (15.2, 14.8), fill=False); P((3, 6), (6, 3.4), fill=False); P((21, 6), (18, 3.4), fill=False)
    elif k == "people":
        for x, r in ((6, 2.4), (18, 2.4), (12, 3.2)): O(x, 8, r); R.rrect(c, x - r * 1.6, 12.4, r * 3.2, 7.4, 2.4); c.fill()
    elif k == "plane": P((11, 2.5), (13, 2.5), (13.8, 9), (22, 14), (22, 16), (13.8, 13.8), (13.2, 18.8), (16, 21), (16, 22), (12, 21), (8, 22), (8, 21), (10.8, 18.8), (10.2, 13.8), (2, 16), (2, 14), (10.2, 9))
    elif k == "power": P((13.5, 2), (5, 13.5), (11, 13.5), (9.5, 22), (19, 9.5), (13, 9.5))
    elif k == "shield": P((12, 2), (20.5, 5), (20.5, 11), (18.5, 16.5), (12, 22), (5.5, 16.5), (3.5, 11), (3.5, 5)); c.set_source_rgb(*REDC); c.set_line_width(2.4); P((8, 12), (11, 15), (16.2, 8.8), fill=False)
    elif k == "vote": B(3, 12, 18, 9.5, 1.2); P((8, 10), (8, 3), (16, 3), (16, 10)); c.set_source_rgb(*REDC); c.set_line_width(1.8); P((10, 6.4), (11.6, 8), (14.2, 4.8), fill=False)
    elif k == "water": c.move_to(12, 2.5); c.curve_to(17, 9, 19, 12, 19, 15); c.curve_to(19, 19, 16, 21.8, 12, 21.8); c.curve_to(8, 21.8, 5, 19, 5, 15); c.curve_to(5, 12, 7, 9, 12, 2.5); c.fill()
    elif k == "food": P((12, 22), (12, 8), fill=False); [(O(12 - 3.4, y, 2.3), O(12 + 3.4, y, 2.3)) for y in (8, 12.4, 16.8)]; O(12, 4.2, 2.5)
def el_badge(k):
    z = 128; s, c = R.surf(z, z); m = z / 2
    for q in range(8, 0, -1): c.arc(m, m, 44 + q * 2.4, 0, 7); c.set_source_rgba(1, 0.15, 0.12, 0.05); c.fill()
    c.arc(m, m, 44, 0, 7); g = cairo.LinearGradient(0, m - 44, 0, m + 44); g.add_color_stop_rgb(0, 1, 0.33, 0.28); g.add_color_stop_rgb(1, 0.86, 0.10, 0.12); c.set_source(g); c.fill_preserve(); c.set_source_rgb(1, 1, 1); c.set_line_width(4.5); c.stroke()
    c.save(); c.arc(m, m, 41, 0, 7); c.clip(); c.save(); c.translate(m, m - 25); c.scale(1, 0.62); c.arc(0, 0, 38, 0, 7); c.restore(); c.set_source_rgba(1, 1, 1, 0.24); c.fill(); c.restore(); c.translate(m - 26, m - 26); c.scale(52 / 24, 52 / 24); c.set_source_rgb(1, 1, 1); icon(c, k); return R.to_np(s)

_SM = {}
def _smoke():
    if "s" not in _SM:
        r = np.random.default_rng(9); n = cv2.GaussianBlur(cv2.resize(r.random((14, 14)).astype(np.float32), (240, 240), interpolation=cv2.INTER_CUBIC), (0, 0), 6)
        y, x = np.mgrid[-1:1:240j, -1:1:240j]; a = np.clip(1 - np.sqrt(x * x + y * y), 0, 1) ** 0.8 * np.clip(n * 1.5 - 0.15, 0, 1); im = np.zeros((240, 240, 4), np.uint8)
        im[..., 3] = (a * 225).astype(np.uint8); g = (np.clip(n, 0, 1) * 70 + 25); [im.__setitem__((..., q), (g * a).astype(np.uint8)) for q in range(3)]; _SM["s"] = im
        d = np.sqrt(x * x + y * y); fl = np.zeros((240, 240, 3), np.float32); core = np.exp(-(d * 3.6) ** 2); hal = np.exp(-(d * 1.9) ** 2) * np.clip(1.3 - d * 1.3, 0, 1); fl[..., 0] = 170 * core + 20 * hal; fl[..., 1] = 240 * core + 120 * hal; fl[..., 2] = 255 * core + 235 * hal; _SM["f"] = np.clip(fl, 0, 255).astype(np.uint8)
    return _SM
def blast(f, x, y, t, K, size=1.0, seed=0):
    """Flash, shock ring, sparks, then rising smoke."""
    if t < 0 or t > 2.6 or K <= 0.02: return
    S = _smoke(); p = t / 2.6; R.comp(f, S["s"], x - 120, y - 120 - 60 * p, min(1, t / 0.15) * (1 - p) ** 0.8 * K, size * (0.55 + 1.1 * R.ease(p * 1.4)))
    if t < 0.75:
        z = max(8, int(240 * size * (0.5 + 0.9 * R.ease(t / 0.25)))); g = cv2.convertScaleAbs(cv2.resize(S["f"], (z, z)), alpha=max(0, 1 - t / 0.75) * K); x0, y0 = int(x - z / 2), int(y - z / 2)
        a0, b0, a1, b1 = max(x0, 0), max(y0, 0), min(x0 + z, R.W), min(y0 + z, R.H)
        if a1 > a0 and b1 > b0: f[b0:b1, a0:a1] = cv2.add(f[b0:b1, a0:a1], g[b0 - y0:b1 - y0, a0 - x0:a1 - x0])
    if t < 0.9:
        q = t / 0.9; ov = f.copy(); cv2.circle(ov, (int(x), int(y)), int(size * (20 + 130 * R.ease(q))), (235, 245, 255), 4, cv2.LINE_AA); r = np.random.default_rng(seed)
        for _ in range(16): a = r.random() * 6.28; v = (50 + 120 * r.random()) * size * R.ease(q); px, py = x + v * math.cos(a), y + v * math.sin(a) + 50 * q * q; cv2.line(ov, (int(px), int(py)), (int(px - 9 * math.cos(a)), int(py - 9 * math.sin(a))), (90, 200, 255), 3, cv2.LINE_AA)
        f[:] = cv2.addWeighted(ov, (1 - q) * K, f, 1 - (1 - q) * K, 0)
def effects(f, fx, x, y, t, K, dur):
    """fx: "blast" (explosions at the place) or "strike" (drones fly in and hit). Only for events the sources report as fact."""
    if t < 0: return
    n = 3; per = max(2.7, (dur - 1.5) / n)
    for j in range(n):
        r = np.random.default_rng(j + 3); ox, oy = (0, 0) if j == 0 else (r.integers(-120, 120), r.integers(-70, 90)); t0 = j * per + (0.9 if fx == "strike" else 0.0)
        if fx == "strike":
            q = (t - j * per) / 0.9
            if 0 <= q < 1:   # three streaks from the right-hand side
                for m in range(3):
                    u = min(1, max(0, q * 1.15 - m * 0.05)); sx, sy = x + 620 - m * 60, y - 330 + m * 70; px, py = sx + (x + ox - sx) * u, sy + (y + oy - sy) * u - 90 * math.sin(math.pi * u)
                    u2 = max(0, u - 0.14); qx, qy = sx + (x + ox - sx) * u2, sy + (y + oy - sy) * u2 - 90 * math.sin(math.pi * u2); cv2.line(f, (int(qx), int(qy)), (int(px), int(py)), (60, 90, 255), 5, cv2.LINE_AA); cv2.circle(f, (int(px), int(py)), 7, (240, 250, 255), -1, cv2.LINE_AA)
        blast(f, x + ox, y + oy, t - t0, K, 1.15 if j == 0 else 0.85, j)

def outro(dur, n):
    """Closing shot: the night Earth turning slowly with every story glowing on it."""
    ED = R.ED; op = [q.strip() for q in ED["narration"]["outro"].split("።") if q.strip()]; l1 = R.el_text(op[0] + "።", 84); l2 = R.el_text(" ".join(op[1:]) + "።", 84, box=True, padx=20) if len(op) > 1 else None
    fo = [R.el_follow(False), R.el_follow(True)]; lon = float(np.mean([s["lon"] for s in R.STORIES])); lat = float(np.clip(np.mean([s["lat"] for s in R.STORIES]), -10, 35)); br = R.el_text("Africa Media Group", 50)
    rows = R.surf(R.W, 230); c = rows[1]
    for j, r in enumerate(["ምንጮች"] + ED["source_rows"][:3]): R.font(c, R.FS, 27); c.set_source_rgba(1, 1, 1, 0.6 if j == 0 else 0.92); c.move_to((R.W - R.tw(c, r)) / 2, 40 + j * 46); R.show(c, r)
    rows = R.to_np(rows[0]); pts = sorted({(s["lon"], s["lat"]) for s in R.STORIES})
    def frame(k):
        t = k / R.FPS; Rr = 455 + 22 * R.ease(t / dur); lo = lon - 16 + 26 * t / dur; f = globe.view(lo, lat, Rr, 540, 960, True)
        for j, (a, b) in enumerate(pts):
            x, y, v = R.globe_xy(a, b, lo, lat, Rr, 540, 960)
            if v > 0.12: R.pin(f, float(x), float(y), t + j * 0.4, R.prog(t, 0.1 + 0.08 * j, 0.3))
        p = R.prog(t, 0.05, 0.35); R.comp(f, br, (R.W - br.shape[1]) / 2, 170, p); p = R.prog(t, 0.2, 0.4); R.comp(f, l1, (R.W - l1.shape[1]) / 2, 250 + 24 * (1 - p), p)
        if l2 is not None: p = R.prog(t, 0.5, 0.35); (R.comp(f, l2[:, :max(1, int(l2.shape[1] * p))], (R.W - l2.shape[1]) / 2, 365) if p > 0 else None)
        R.comp(f, rows, 0, 1465, R.prog(t, 0.8, 0.4)); o, z = R.pop_in(t, 1.1, 0.4); el = fo[0] if t < 2.3 else fo[1]; R.comp(f, el, (R.W - el.shape[1]) / 2, 1290, o, z)
        e = min(1, (dur - t) / 0.4); return f if e >= 1 else cv2.convertScaleAbs(f, alpha=max(e, 0))
    return frame, n

# ---------------- the scene ----------------
def scene(i):
    st = R.STORIES[i]; dur = R.DURS[str(i)]; n = int(dur * R.FPS); first = i == 0; FLY = beats.FLY; night = bool(st.get("night")); hi = [h for h in st["hi"] if h in R.COUNTRIES]
    cur = Tex(st["lon"], st["lat"], story_span(st), hi, night, flag_alpha(st)); SH = shade_tex(); op_ = opening(st)
    lat_ = lambda my: float(np.degrees(2 * np.arctan(np.exp(np.radians(my))) - np.pi / 2)); country = Tex(op_[0], lat_(op_[1]), op_[2], hi, night) if op_ else None
    MIDS = []   # in-between textures so a long dive (country -> town) stays sharp all the way down
    top = country.span if country else cur.span; sp_ = top / 3.5
    while sp_ > cur.span * 1.4: MIDS.append(Tex(st["lon"], st["lat"], sp_, hi, night, flag_alpha(st))); sp_ /= 3.5
    prev = R.STORIES[i - 1] if i else None; ptex = wide = None
    if prev:
        phi = [h for h in prev["hi"] if h in R.COUNTRIES]; po = opening(prev) if prev.get("link") else None   # link stories end on the wide view
        ptex = Tex(po[0], lat_(po[1]), po[2], phi, bool(prev.get("night"))) if po else Tex(prev["lon"], prev["lat"], story_span(prev), phi, bool(prev.get("night")), flag_alpha(prev))
        c0, c1 = hold(i - 1, R.DURS[str(i - 1)]), hold(i, FLY); far = max(abs(c0.lon - c1.lon), abs(c0.my - c1.my) * 0.7)
        peak = min(max(far * 1.5, c0.span * 1.6, c1.span * 1.6), 150.0)
        wide = Tex((c0.lon + c1.lon) / 2, lat_((c0.my + c1.my) / 2), min(peak * 1.05, 90.0), (), night)
    def cam(t):
        if first and t < beats.SPACE:   # out of space, turning towards the story
            h = hold(i, t); q = _smooth((t - 0.25) / (beats.SPACE - 0.25)); sp = math.exp(math.log(150.0) * (1 - q) + math.log(h.span) * q)
            return Cam(h.lon - 34 * (1 - q), h.my, sp)
        if not prev or t >= FLY: return hold(i, t)
        p = min(max(t / FLY, 0), 1); q = _smooth(p); lg = math.log(c0.span) * (1 - q) + math.log(c1.span) * q
        bump = max(0.0, math.log(peak) - (math.log(c0.span) + math.log(c1.span)) / 2) * math.sin(math.pi * q) ** 1.0
        return Cam(c0.lon * (1 - q) + c1.lon * q, c0.my * (1 - q) + c1.my * q, math.exp(lg + bump))
    def wave(f, cm, tex, t, a):
        """Light and dark folds running along the flag."""
        m = cv2.warpPerspective(tex._w2, cm.H(tex) @ np.diag([2.0, 2.0, 1.0]), (R.W, R.H)) if tex.wave is not None else None
        if m is None: return f
        sh = 38 * np.sin((_XX + 0.45 * _YY) * 0.0165 - t * 3.4) + 13 * np.sin((_XX - 0.3 * _YY) * 0.034 - t * 4.7)
        s1 = cv2.multiply(cv2.resize(np.clip(sh, 0, 255).astype(np.uint8), (R.W, R.H)), m, scale=a / 255); s2 = cv2.multiply(cv2.resize(np.clip(-sh, 0, 255).astype(np.uint8), (R.W, R.H)), m, scale=a / 255)
        return cv2.subtract(cv2.add(f, cv2.merge([s1] * 3)), cv2.merge([s2] * 3))
    q = 8; _YY, _XX = np.mgrid[0:R.H:q, 0:R.W:q].astype(np.float32)
    for tx in (cur, ptex, country, *MIDS):
        if tx is not None and tx.wave is not None: tx._w2 = cv2.resize(tx.wave, (TW // 2, TH // 2))
    def place(cm, t, flags=True):
        """The story's own ground: country texture when wide, place texture when close, cross-faded in between."""
        def one(tx): return wave(cm.shot(tx, tx.img), cm, tx, t, 1.0) if flags else cm.shot(tx, tx.plain)
        chain = [x for x in (country, *MIDS, cur) if x is not None]; oks = [cm.ok(x) for x in chain]
        k = max([j for j, o in enumerate(oks) if o >= 1] or [0]); f = one(chain[k])   # finest texture that covers the view
        for j in range(k + 1, len(chain)):   # a finer one still fading in
            if oks[j] > 0: f = cv2.addWeighted(one(chain[j]), oks[j], f, 1 - oks[j], 0)
        return f
    def ground(t):
        cm = cam(t); gw = _smooth((cm.span - 48) / 26)   # far out: the 3D Earth takes over from the flat map
        if gw <= 0: return flat(t, cm), cm
        la = lat_(cm.my); g = globe.view(cm.lon, la, globe.radius(cm.span, la), PX, PY, night)
        return (g if gw >= 1 else cv2.addWeighted(g, gw, flat(t, cm), 1 - gw, 0)), cm
    def flat(t, cm):
        if not prev or t >= FLY + 0.35: return place(cm, t)
        f = None; a_p = cm.ok(ptex) * (1 - _smooth((t / FLY - 0.15) / 0.4)); a_c = cm.ok(country or cur) * _smooth((t / FLY - 0.3) / 0.4); fa = _smooth((t - 0.62) / 0.55)
        if a_p < 1 and a_c < 1: f = cm.shot(wide, wide.plain)
        if a_p > 0:
            g = wave(cm.shot(ptex, ptex.img), cm, ptex, R.DURS[str(i - 1)] + t, 1.0); f = g if f is None else cv2.addWeighted(g, a_p, f, 1 - a_p, 0)
        if a_c > 0:
            g = place(cm, t, False)
            if fa > 0: g = cv2.addWeighted(place(cm, t), fa, g, 1 - fa, 0)
            f = g if f is None else cv2.addWeighted(g, a_c, f, 1 - a_c, 0)
        return f if f is not None else cm.shot(wide, wide.plain)

    label = R.STORIES[i + 1]["tag"] if i + 1 < len(R.STORIES) else "ማጠቃለያ"; top, topn = R.el_topbar(i, st["tag"]), R.el_topbar(i, label, True)
    sz = min(R.fit_size(st["l1"], 78, 960), R.fit_size(st["l2"], 78, 960)); L1, L2 = R.el_line(st["l1"], sz), R.el_line(st["l2"], sz, box=True)
    PLAN = beats.plan(st, dur, first); news, marks = el_news(st); num = st.get("num"); SUBTXT = make_subs(str(i), st.get("narration", ""))
    CLIP = PIC = QC = None; PEOPLE = []; PW, PH = 800, 450
    if st.get("quote"): QC = R.el_quote(st["quote"])
    elif st.get("people"): PEOPLE = [R.el_person(p) for p in st["people"][:4]]
    elif st.get("video_path"): import photos; CLIP = photos.load_clip(st["video_path"]); credit = st.get("video_credit", st["cap"])
    elif st.get("photo_path"): import photos; PIC = photos.to_card(st["photo_path"]); credit = st.get("photo_credit", st["cap"])
    if CLIP or PIC is not None:
        m = 20; s, c = R.surf(PW + 2 * m, PH + 52 + 2 * m + 8); _shadow(c, m, m, PW, PH + 52, 14); R.rrect(c, m, m, PW, PH + 52, 14); c.set_source_rgba(0.045, 0.06, 0.14, 0.52); c.fill(); sheen(c, m, m, PW, PH + 52, 14, 0.75); c.arc(m + 26, m + 26, 7, 0, 7); c.set_source_rgb(*R.RED); c.fill()
        def width(t, size): R.font(c, R.FS, size); return R.tw(c, t)
        fs, lines = R.credit_fit(width, credit, PW - 66); R.font(c, R.FS, fs); c.set_source_rgb(1, 1, 1)
        for y, t in zip((35,) if len(lines) == 1 else (22, 43), lines): c.move_to(m + 46, m + y); R.show(c, t)
        pframe = R.to_np(s)
    box = el_box(num[3] + (" · " + st["icons"]["note"] if st.get("icons", {}).get("note") else "")) if num else None; icons, ih = lay_icons(st["icons"]) if (num and st.get("icons")) else ([], 0)
    ncol = {"red": REDC, "yellow": YEL, "white": WHT, "green": (0.25, 0.85, 0.45), "blue": (0.45, 0.72, 1)}.get(st.get("num_color"), REDC if st.get("conflict") else YEL)
    def num_txt(p):
        v = num[1]; return f"{num[0]}{v * p:.1f}{num[2]}" if isinstance(v, float) else f"{num[0]}{int(round(v * p)):,}{num[2]}"
    nsz = R.fit_size(num_txt(1), 130, 780) if num else 0
    FC = st.get("fact"); fact = (el_box(FC[0]), R.el_text(FC[1], R.fit_size(FC[1], 78, 780), color=YEL)) if FC else None
    LINE = front_line(hi) if (st.get("conflict") or st.get("front")) else []; tag = plate(st["loc"][0], 46, sub=st["loc"][1] if len(st["loc"]) > 1 else "")
    BADGE = el_badge(st["badge"]) if st.get("badge") else None
    LINK = st.get("link"); tag2 = plate(str(LINK[2]), 36, sub=str(LINK[3]) if len(LINK) > 3 else "") if LINK and len(LINK) > 2 else None
    ctag = []
    for cid in hi[:3]:
        if cid in NAMES and NAMES[cid] != st["loc"][0]:
            big = max(R.COUNTRIES[cid]["polys"], key=lambda p: np.ptp(p[0][:, 0]) * np.ptp(p[0][:, 1]))[0]
            ctag.append(((big[:, 0].min() + big[:, 0].max()) / 2, (big[:, 1].min() + big[:, 1].max()) / 2, plate(NAMES[cid], 40, center=True)))
    TP = beats.SPACE - 0.15 if first else FLY - 0.1

    def card(f, kind, t, t0, t1, K):
        op, sc = R.pop_in(t, t0) if not (first and t0 == 0) else (1.0, 1.0); out = R.ease((t - (t1 - 0.18)) / 0.18); op *= (1 - out) * K
        if op <= 0: return
        W = R.W
        def gleam(w, h): R.shimmer(f, (W - w) / 2 + 20, SLOT - h + 44, w - 40, h - 48, 16, t, op) if op > 0.95 and sc > 0.98 else None
        if kind == "src": h, w = news.shape[:2]; draw_news(f, news, marks, (W - w) / 2, SLOT - h + 24 + 30 * out, op, sc, t - t0 - 0.5); gleam(w, h)
        elif kind in ("num", "fact"):
            b = box if kind == "num" else fact[0]; h, w = b.shape[:2]; y = SLOT - h + 24; x = (W - w) / 2; gcomp(f, b, x, y + 30 * out, op, sc)
            p = R.ease((t - t0 - (0 if first and t0 == 0 else 0.15)) / 1.0) if not (first and t0 == 0) else 1.0
            el = R.el_text(num_txt(p), nsz, color=ncol) if kind == "num" else fact[1]
            R.comp(f, el, x + 44, y + 92 + (118 - el.shape[0]) / 2 + 4 + 30 * out, op, sc)
            bw = int(780 * p); cv2.rectangle(f, (int(x + 56), int(y + 234)), (int(x + 56 + bw), int(y + 239)), tuple(int(255 * v) for v in (ncol if kind == "num" else YEL)[::-1]), -1) if op > 0.9 and sc > 0.98 else None
            if kind == "num":
                for j, (ix, iy, el) in enumerate(icons):  # figures appear one after the other above the number
                    o, s_ = R.pop_in(t, t0 + 0.1 + j * min(0.05, 1.2 / max(len(icons), 1)), 0.3) if not (first and t0 == 0) else (1, 1); R.comp(f, el, ix, y - ih - 6 + iy, o * op, s_)
        elif QC is not None: h, w = QC.shape[:2]; s_ = min(900 / w, 470 / h, 1.5); R.comp(f, QC, (W - w) / 2, SLOT - h * (1 + s_) / 2, op, sc * s_)
        elif PEOPLE:
            tot = len(PEOPLE) * 246
            for j, el in enumerate(PEOPLE): o, s_ = R.pop_in(t, t0 + 0.15 * j, 0.4); R.comp(f, el, (W - tot) / 2 + j * 246, SLOT - 300, o * op, s_)
        else:
            h, w = pframe.shape[:2]; x, y = (W - w) / 2, SLOT - h + 24; gcomp(f, pframe, x, y, op, sc)
            im = cv2.resize(CLIP[int(max(t - t0, 0) * 15) % len(CLIP)], (PW - 6, PH - 4), interpolation=cv2.INTER_AREA) if CLIP else cv2.resize(PIC[int(PIC.shape[0] * 0.03 * (t - t0) / (t1 - t0)):, :], (PW - 6, PH - 4), interpolation=cv2.INTER_AREA)
            R.comp(f, np.dstack([im[..., :3], np.full(im.shape[:2], 255, np.uint8)]), x + 23, y + 20 + 52, op, sc)

    def frame(k):
        t = k / R.FPS
        if (prev and 0.12 < t < FLY - 0.12) or (first and 0.4 < t < beats.SPACE - 0.2): f, _ = ground(t - 0.011); g, cm = ground(t + 0.011); f = cv2.addWeighted(f, 0.5, g, 0.5, 0); cm = cam(t)   # motion blur in flight
        else: f, cm = ground(t)
        f = cv2.multiply(f, SH, scale=1 / 255); K = 1 - R.ease((t - (dur - 0.35)) / 0.3); pin = R.prog(t, TP, 0.35)
        if LINE and t > TP - 0.1:   # burning border
            g = np.zeros((R.H // 2, R.W // 2, 3), np.uint8); pls = [np.array([cm.xy(cur, a, b) for a, b in r]) for r in LINE]; pu = 0.75 + 0.25 * math.sin(t * 5)
            for p in pls: cv2.polylines(g, [(p / 2).astype(np.int32)], False, (30, 40, 255), 9, cv2.LINE_AA)
            g = cv2.resize(cv2.GaussianBlur(g, (0, 0), 7), (R.W, R.H)); f = cv2.add(f, cv2.convertScaleAbs(g, alpha=1.5 * pu * pin * K))
            ov = f.copy()
            for p in pls: cv2.polylines(ov, [p.astype(np.int32)], False, (70, 80, 255), 7, cv2.LINE_AA); cv2.polylines(ov, [p.astype(np.int32)], False, (215, 220, 255), 2, cv2.LINE_AA)
            f = cv2.addWeighted(ov, pin * K, f, 1 - pin * K, 0)
        x, y = cm.xy(cur, st["lon"], st["lat"]); taken = [(x - 60, y - 60, x + 60, y + 60)]; hh, ww = tag.shape[:2]
        side = 1 if x + 90 + ww < R.W - 20 else -1; lx = x + 92 if side > 0 else x - 92 - ww; ly = y - 92 - hh / 2; taken.append((lx, ly, lx + ww, ly + hh))
        if LINK:
            x2, y2 = cm.xy(cur, LINK[0], LINK[1]); lp = R.prog(t, TP + 0.3, 0.9); R.link_arc(f, x, y, x2, y2, lp * K); R.pin(f, x2, y2, t + 0.5, R.prog(t, TP + 1.1, 0.3) * K)
            if tag2 is not None:
                h2, w2 = tag2.shape[:2]; bx = min(max(x2 + 34, 10), R.W - w2 - 10); by = max(y2 - h2 / 2, 405); taken.append((bx, by, bx + w2, by + h2)); gcomp(f, tag2, bx, by, R.prog(t, TP + 1.1, 0.3) * K)
        for q_ in st.get("pins", []): a, b = cm.xy(cur, q_[0], q_[1]); R.pin(f, a, b, t + q_[0], pin * K)
        for lo, la, el in ctag:
            a, b = cm.xy(cur, lo, la); h2, w2 = el.shape[:2]; a, b = a - w2 / 2, b - h2 / 2
            if a < 8 or a + w2 > R.W - 8 or b < 405 or b + h2 > 860 or any(a < r[2] and r[0] < a + w2 and b < r[3] and r[1] < b + h2 for r in taken): continue
            taken.append((a, b, a + w2, b + h2)); gcomp(f, el, a, b, pin * K)
        if first and t < beats.SPACE + 0.2:   # every story of the edition glows on the globe
            la = lat_(cm.my); rr = globe.radius(cm.span, la); ga = _smooth((cm.span - 60) / 30)
            for j, s_ in enumerate(R.STORIES):
                a, b, v = R.globe_xy(s_["lon"], s_["lat"], cm.lon, la, rr, PX, PY)
                if v > 0.15 and ga > 0.02: R.pin(f, float(a), float(b), t + j * 0.31, ga)
        if st.get("fx"): effects(f, st["fx"], x, y, t - TP - 0.4, K, dur - TP)
        if BADGE is not None:
            po, ps = R.pop_in(t, TP, 0.4)
            if po > 0:
                for q_ in range(2):
                    ph = (t * 0.6 + q_ / 2) % 1.0; ov = f.copy(); cv2.circle(ov, (int(x), int(y)), int(50 + 46 * ph), (70, 70, 255), 4, cv2.LINE_AA); a_ = 0.6 * (1 - ph) * po * K; f[:] = cv2.addWeighted(ov, a_, f, 1 - a_, 0)
                R.comp(f, BADGE, x - BADGE.shape[1] / 2, y - BADGE.shape[0] / 2, po * K, ps * (1 + 0.03 * math.sin(t * 4)))
        else: R.pin(f, x, y, t, pin * K)
        if pin * K > 0.05:
            e = (int(lx if side > 0 else lx + ww), int(ly + hh / 2)); cv2.polylines(f, [np.array([(int(x + (40 if BADGE is not None else 14) * side), int(y - (34 if BADGE is not None else 14))), (int(x + 62 * side), e[1]), e])], False, (255, 255, 255), 3, cv2.LINE_AA); gcomp(f, tag, lx, ly, pin * K)
        sw = R.prog(t, dur - 1.4, 0.3); R.comp(f, top, 0, 110, 1 - sw, blur=True); R.comp(f, topn, 0, 110, sw)
        te = R.type_line(f, L1, (R.W - L1[0].shape[1]) / 2, 200, t + (3 if first else 0), 0.55, K); R.type_line(f, L2, (R.W - L2[0].shape[1]) / 2, 300, t + (3 if first else 0), te + 0.05, K)
        for kind, a, b in PLAN:
            if a <= t < b + 0.02: card(f, kind, t, a, b, K)
        if first and R.HOOK_IMG is not None and t < 3.0: R.comp(f, R.HOOK_IMG, (R.W - R.HOOK_IMG.shape[1]) / 2, 1408, min(1.0, (3.0 - t) / 0.4))
        else: draw_subs(f, SUBTXT, t)
        return f
    return frame, n
