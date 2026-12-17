import sys, os, math, pickle, subprocess, json
import numpy as np, cv2, cairocffi as cairo
import pics
WORK = os.environ.get('AMG_WORK', '/tmp/amg_work')
ED = json.load(open(os.path.join(WORK, 'edition.json')))
DURS = json.load(open(os.path.join(WORK, 'durs.json')))

W, H, FPS = 1080, 1920, 30
HERE = os.path.dirname(os.path.abspath(__file__))
COUNTRIES = pickle.load(open(os.path.join(HERE, 'assets', 'countries50.pkl'), 'rb'))
for v in COUNTRIES.values():
    for poly in v['polys']:
        for i, r in enumerate(poly):
            r[:, 0] = np.degrees(np.unwrap(np.radians(r[:, 0])))

RED = (0.88, 0.12, 0.15)
OCEAN = (12, 10, 10)  # BGR
FB = "Inter Display ExtraBold"; FS = "Inter Display SemiBold"; FM = "DejaVu Sans Mono"

# ---------------- stories ----------------
STORIES = ED['stories']
DATE = ED['date_short']

# ---------------- helpers ----------------
def surf(w, h):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(w), int(h)); return s, cairo.Context(s)

def to_np(s):
    s.flush()
    a = np.frombuffer(s.get_data(), np.uint8).reshape(s.get_height(), s.get_stride() // 4, 4)
    return a[:, :s.get_width()].copy()

ETHF = {FB: ("Noto Sans Ethiopic ExtraBold", 0), FS: ("Noto Sans Ethiopic SemiBold", 0), FM: ("Noto Sans Ethiopic", 1)}
CUR = {}
def _sel(c, face, size, eth):
    if eth: f, b = ETHF[face]
    else: f, b = face, (1 if face == FM else 0)
    c.select_font_face(f, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if b else cairo.FONT_WEIGHT_NORMAL)
    c.set_font_size(size * ((1.25 if face == FM else 0.92) if eth else 1.0))
def font(c, face, size):
    CUR[id(c)] = (face, size); _sel(c, face, size, False)
def iseth(ch): o = ord(ch); return 0x1200 <= o <= 0x139F or 0x2D80 <= o <= 0x2DDF or 0xAB00 <= o <= 0xAB2F
def runs(t):
    out = []
    for ch in t:
        e = iseth(ch) if ch != ' ' else (out[-1][1] if out else False)
        if out and out[-1][1] == e: out[-1][0] += ch
        else: out.append([ch, e])
    return out
def tw(c, t):
    face, size = CUR[id(c)]; w = 0
    for r, e in runs(t): _sel(c, face, size, e); w += c.text_extents(r)[4]
    _sel(c, face, size, False); return w
def show(c, t):
    face, size = CUR[id(c)]
    for r, e in runs(t): _sel(c, face, size, e); c.show_text(r)
    _sel(c, face, size, False)

def spaced(c, x, y, t, sp):
    for ch in t:
        c.move_to(x, y); show(c, ch); x += tw(c, ch) + (sp * 0.3 if iseth(ch) else sp)
    return x

def spaced_w(c, t, sp): return sum(tw(c, ch) + (sp * 0.3 if iseth(ch) else sp) for ch in t) - sp

def rrect(c, x, y, w, h, r):
    c.new_sub_path(); c.arc(x+w-r, y+r, r, -math.pi/2, 0); c.arc(x+w-r, y+h-r, r, 0, math.pi/2)
    c.arc(x+r, y+h-r, r, math.pi/2, math.pi); c.arc(x+r, y+r, r, math.pi, 1.5*math.pi); c.close_path()

def ease(p): p = min(max(p, 0), 1); return 1 - (1 - p) ** 3
def prog(t, t0, d): return ease((t - t0) / d)
def ease_io(p):
    p = min(max(p, 0), 1); return 4 * p ** 3 if p < 0.5 else 1 - (-2 * p + 2) ** 3 / 2
def back(p):
    """overshoot ease: 0 -> ~1.08 -> 1 (bouncy pop)"""
    p = min(max(p, 0), 1); c1 = 1.9; c3 = c1 + 1; return 1 + c3 * (p - 1) ** 3 + c1 * (p - 1) ** 2
def pop_in(t, t0, d=0.45):
    """(opacity, scale) for a card that pops in with a small bounce"""
    lin = (t - t0) / d
    if lin <= 0: return 0.0, 0.8
    return ease(lin * 1.6), 0.8 + 0.2 * back(lin)

# ---------------- flags (drawn, waving) ----------------
def _star(c, cx, cy, r, rot=-math.pi / 2):
    for k in range(10):
        rr = r if k % 2 == 0 else r * 0.4; a = rot + k * math.pi / 5
        (c.move_to if k == 0 else c.line_to)(cx + rr * math.cos(a), cy + rr * math.sin(a))
    c.close_path()

FLAG_IDS = {"231", "232", "262", "706", "404", "729", "887", "818", "728", "682", "784", "800"}
def draw_flag(code, w=120, h=80):
    s, c = surf(w, h)
    def hb(cols):
        n = len(cols)
        for i, col in enumerate(cols): c.set_source_rgb(*col); c.rectangle(0, i * h / n, w, h / n + 1); c.fill()
    Y, R_, K, Wt = (0.99, 0.83, 0.0), (0.85, 0.1, 0.12), (0.05, 0.05, 0.05), (1, 1, 1)
    if code == "231":
        hb([(0.03, 0.6, 0.25), Y, R_]); c.arc(w / 2, h / 2, h * 0.27, 0, 2 * math.pi); c.set_source_rgb(0.06, 0.28, 0.66); c.fill()
        c.set_source_rgb(*Y); c.set_line_width(2.2); _star(c, w / 2, h / 2 + 1, h * 0.2); c.stroke()
    elif code == "232":
        c.set_source_rgb(0.2, 0.62, 0.3); c.move_to(0, 0); c.line_to(w, 0); c.line_to(w, h / 2); c.line_to(0, 0); c.fill()
        c.set_source_rgb(0.25, 0.55, 0.85); c.move_to(0, h); c.line_to(w, h); c.line_to(w, h / 2); c.close_path(); c.fill()
        c.set_source_rgb(*R_); c.move_to(0, 0); c.line_to(w, h / 2); c.line_to(0, h); c.close_path(); c.fill()
        c.set_source_rgb(*Y); c.set_line_width(3); c.arc(w * 0.27, h / 2, h * 0.2, 0, 2 * math.pi); c.stroke()
    elif code == "262":
        hb([(0.42, 0.7, 0.9), (0.08, 0.65, 0.3)]); c.set_source_rgb(*Wt); c.move_to(0, 0); c.line_to(w * 0.48, h / 2); c.line_to(0, h); c.close_path(); c.fill()
        c.set_source_rgb(*R_); _star(c, w * 0.16, h / 2, h * 0.12); c.fill()
    elif code == "706":
        hb([(0.25, 0.55, 0.9)]); c.set_source_rgb(*Wt); _star(c, w / 2, h / 2 + 2, h * 0.3); c.fill()
    elif code == "404":
        hb([K, Wt, R_, Wt, (0.0, 0.42, 0.2)])
        c.set_source_rgb(*K); c.rectangle(0, 0, w, h * 0.3); c.fill(); c.set_source_rgb(*R_); c.rectangle(0, h * 0.37, w, h * 0.26); c.fill()
        c.set_source_rgb(0.0, 0.42, 0.2); c.rectangle(0, h * 0.7, w, h * 0.3); c.fill()
        c.save(); c.translate(w / 2, h / 2); c.scale(0.45, 1); c.arc(0, 0, h * 0.4, 0, 2 * math.pi); c.restore(); c.set_source_rgb(*R_); c.fill()
    elif code in ("729", "887", "818"):
        hb([R_, Wt, K])
        if code == "729": c.set_source_rgb(0.0, 0.45, 0.2); c.move_to(0, 0); c.line_to(w * 0.4, h / 2); c.line_to(0, h); c.close_path(); c.fill()
        if code == "818": c.set_source_rgb(0.75, 0.6, 0.2); c.arc(w / 2, h / 2, h * 0.11, 0, 2 * math.pi); c.fill()
    elif code == "728":
        hb([K, R_, (0.0, 0.45, 0.2)]); c.set_source_rgb(*Wt); c.rectangle(0, h * 0.31, w, 3); c.rectangle(0, h * 0.66, w, 3); c.fill()
        c.set_source_rgb(0.0, 0.45, 0.75); c.move_to(0, 0); c.line_to(w * 0.42, h / 2); c.line_to(0, h); c.close_path(); c.fill()
        c.set_source_rgb(*Y); _star(c, w * 0.14, h / 2, h * 0.12); c.fill()
    elif code == "682":
        hb([(0.0, 0.43, 0.22)]); c.set_source_rgb(*Wt); c.rectangle(w * 0.22, h * 0.62, w * 0.56, 3); c.fill()
        c.rectangle(w * 0.25, h * 0.3, w * 0.5, h * 0.18); c.set_source_rgba(1, 1, 1, 0.8); c.fill()
    elif code == "784":
        hb([(0.0, 0.45, 0.23), Wt, K]); c.set_source_rgb(*R_); c.rectangle(0, 0, w * 0.27, h); c.fill()
    elif code == "800":
        hb([K, Y, R_, K, Y, R_]); c.arc(w / 2, h / 2, h * 0.22, 0, 2 * math.pi); c.set_source_rgb(*Wt); c.fill()
    else:
        return None
    c.set_source_rgba(1, 1, 1, 0.12)
    for k in range(6):  # soft fold shading
        c.rectangle(k * w / 6, 0, w / 12, h)
    c.fill()
    return to_np(s)

_FGX, _FGY = np.meshgrid(np.arange(120, dtype=np.float32), np.arange(80 + 16, dtype=np.float32))
def wave_flag(fl, t):
    """waving cloth: vertical sine offset growing away from the pole"""
    pad = np.zeros((80 + 16, 120, 4), np.uint8); pad[8:88] = fl
    k = _FGX / 120.0
    dy = 6.0 * k * np.sin(_FGX * 0.075 - t * 6.0)
    shade = (1 + 0.18 * np.cos(_FGX * 0.075 - t * 6.0) * k)
    out = cv2.remap(pad, _FGX, _FGY - dy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    out[..., :3] = np.clip(out[..., :3].astype(np.float32) * shade[..., None], 0, 255).astype(np.uint8)
    return out

def glass_fill(c, alpha=0.42):
    """Frosted glass on the current path: lighter at the top, darker at the bottom, with a thin specular sheen; keeps the path for the rim."""
    x0, y0, x1, y1 = c.fill_extents(); path = c.copy_path()
    g = cairo.LinearGradient(0, y0, 0, y1)
    g.add_color_stop_rgba(0, 0.21, 0.21, 0.25, min(1, alpha + 0.14)); g.add_color_stop_rgba(0.45, 0.13, 0.13, 0.16, alpha)
    g.add_color_stop_rgba(1, 0.08, 0.08, 0.10, max(0.25, alpha - 0.08))
    c.set_source(g); c.fill_preserve()
    c.save(); c.clip()
    hg = cairo.LinearGradient(0, y0, 0, y0 + 26); hg.add_color_stop_rgba(0, 1, 1, 1, 0.22); hg.add_color_stop_rgba(1, 1, 1, 1, 0)
    c.set_source(hg); c.rectangle(x0, y0, x1 - x0, 26); c.fill(); c.restore()
    c.new_path(); c.append_path(path)

def _rr_points(x, y, w, h, r, n=360):
    """Evenly spaced points around a rounded rectangle (clockwise from the top-left)."""
    L = 2 * (w + h - 4 * r) + 2 * math.pi * r; pts = []
    for k in range(n):
        d = L * k / n
        for seg in range(8):
            if seg % 2 == 0:  # straight edges
                ln = (w - 2 * r) if seg in (0, 4) else (h - 2 * r)
            else: ln = math.pi * r / 2
            if d <= ln: break
            d -= ln
        if seg == 0: p = (x + r + d, y)
        elif seg == 2: p = (x + w, y + r + d)
        elif seg == 4: p = (x + w - r - d, y + h)
        elif seg == 6: p = (x, y + h - r - d)
        else:
            cx_, cy_, a0 = {1: (x + w - r, y + r, -90), 3: (x + w - r, y + h - r, 0), 5: (x + r, y + h - r, 90), 7: (x + r, y + r, 180)}[seg]
            a = math.radians(a0 + 90 * d / (math.pi * r / 2)); p = (cx_ + r * math.cos(a), cy_ + r * math.sin(a))
        pts.append(p)
    return np.array(pts, np.float32)
_RRC = {}
def shimmer(f, x, y, w, h, r, t, op=1.0):
    """Glassy motion on a card border: a bright light streak travelling around the rim."""
    if op <= 0.05: return
    key = (int(x), int(y), int(w), int(h), int(r))
    if key not in _RRC: _RRC[key] = _rr_points(*key)
    P = _RRC[key]; n = len(P); head = int((t * 0.35 % 1.0) * n); seg = 70
    x0, y0 = max(int(x) - 6, 0), max(int(y) - 6, 0); x1, y1 = min(int(x + w) + 7, W), min(int(y + h) + 7, H)
    roi = f[y0:y1, x0:x1]; ov = roi.copy()
    for j in range(seg):
        a = (j / seg) ** 2; i0, i1 = (head - seg + j) % n, (head - seg + j + 1) % n
        p0 = (int(P[i0][0] - x0), int(P[i0][1] - y0)); p1 = (int(P[i1][0] - x0), int(P[i1][1] - y0))
        col = (int(200 + 55 * a), int(200 + 55 * a), 255)
        cv2.line(ov, p0, p1, col, 2 + int(2 * a), cv2.LINE_AA)
    glow = cv2.GaussianBlur(cv2.subtract(ov, roi), (0, 0), 3)
    roi[:] = cv2.add(cv2.addWeighted(ov, 0.75 * op, roi, 1 - 0.75 * op, 0), cv2.convertScaleAbs(glow, alpha=0.8 * op))

def comp(dst, el, x, y, op=1.0, scale=1.0, blur=False):
    if op <= 0.003: return
    if blur:  # frosted glass: blur what is behind the card's shape
        h0, w0 = el.shape[:2]; sw, sh = int(w0 * scale), int(h0 * scale)
        bx, by = int(round(x + (w0 - sw) / 2)), int(round(y + (h0 - sh) / 2))
        x0, y0, x1, y1 = max(bx, 0), max(by, 0), min(bx + sw, W), min(by + sh, H)
        if x1 - x0 > 8 and y1 - y0 > 8:
            roi = dst[y0:y1, x0:x1]
            small = cv2.resize(roi, ((x1 - x0) // 4 + 1, (y1 - y0) // 4 + 1), interpolation=cv2.INTER_AREA)
            bl = cv2.resize(cv2.GaussianBlur(small, (0, 0), 5), (x1 - x0, y1 - y0), interpolation=cv2.INTER_LINEAR)
            a = el[..., 3] if abs(scale - 1) < 1e-3 else cv2.resize(el[..., 3], (sw, sh))
            m = (a[y0 - by:y1 - by, x0 - bx:x1 - bx] > 0).astype(np.float32)[..., None] * op
            dst[y0:y1, x0:x1] = (roi * (1 - m) + bl * m).astype(np.uint8)
    img = el
    if abs(scale - 1) > 1e-3:
        h0, w0 = el.shape[:2]
        img = cv2.resize(el, (max(1, int(w0*scale)), max(1, int(h0*scale))), interpolation=cv2.INTER_LINEAR)
        x += (w0 - img.shape[1]) / 2; y += (h0 - img.shape[0]) / 2
    x, y = int(round(x)), int(round(y)); h, w = img.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x+w, W), min(y+h, H)
    if x1 <= x0 or y1 <= y0: return
    src = img[y0-y:y1-y, x0-x:x1-x].astype(np.float32)
    roi = dst[y0:y1, x0:x1].astype(np.float32)
    a = src[..., 3:4] / 255.0 * op
    dst[y0:y1, x0:x1] = np.clip(src[..., :3] * op + roi * (1 - a), 0, 255).astype(np.uint8)

# ---------------- map ----------------
def merc(lat): lat = np.clip(lat, -85, 85); return np.degrees(np.log(np.tan(np.pi/4 + np.radians(lat)/2)))

MAPL, MAPT, MAPW, MAPH = 1300, 3000, 2600, 4300
CITIES = [(38.75,9.02,"አዲስ አበባ",1),(37.39,11.59,"ባህር ዳር",0),(37.47,12.6,"ጎንደር",0),(39.47,13.5,"መቀሌ",0),(39.63,11.13,"ደሴ",0),
 (41.87,9.6,"ድሬዳዋ",0),(38.48,7.06,"ሐዋሳ",0),(36.83,7.67,"ጅማ",0),(32.53,15.5,"ካርቱም",1),(34.36,11.79,"ዳማዚን",0),(38.93,15.32,"አስመራ",1),
 (43.15,11.59,"ጅቡቲ",1),(45.32,2.04,"ሞቃዲሾ",1),(36.82,-1.29,"ናይሮቢ",1),(31.58,4.86,"ጁባ",1),(44.2,15.35,"ሰንዓ",1),(44.06,9.56,"ሐርጌሳ",0)]
CLABELS = [(30.0,14.0,"ሱዳን"),(30.0,7.8,"ደቡብ ሱዳን"),(37.9,0.8,"ኬንያ"),(46.5,5.5,"ሶማሊያ"),(38.2,16.0,"ኤርትራ"),(47.5,15.9,"የመን"),
 (40.6,7.2,"ኢትዮጵያ"),(38.8,19.5,"ቀይ ባሕር"),(52.0,3.0,"ሕንድ ውቅያኖስ"),(48.0,12.6,"የኤደን ባሕረ ሰላጤ")]
_tile = np.zeros((9, 9), np.float32); cv2.circle(_tile, (4, 4), 2, 1.0, -1, cv2.LINE_AA)
DOTS = np.tile(_tile, (MAPH // 9 + 1, MAPW // 9 + 1))[:MAPH, :MAPW][..., None]
SAT = ED.get("basemap", "satellite") == "satellite" and os.environ.get("AMG_FLAT_MAP") != "1"
def sat_base(lon0, lat0, ppd):
    """NASA GIBS VIIRS Black Marble for exactly this map's Mercator extent, graded to a dark slate look with warm city lights."""
    import hashlib, urllib.request
    k = math.pi / 180 * 6378137.0
    lonL, lonR = lon0 - MAPL / ppd, lon0 + (MAPW - MAPL) / ppd
    yT, yB = merc(lat0) + MAPT / ppd, merc(lat0) - (MAPH - MAPT) / ppd
    bbox = f"{lonL * k:.0f},{yB * k:.0f},{lonR * k:.0f},{yT * k:.0f}"
    fn = os.path.join(MAPCACHE, "sat_" + hashlib.md5(bbox.encode()).hexdigest()[:12] + ".jpg")
    if not os.path.exists(fn):
        url = ("https://gibs.earthdata.nasa.gov/wms/epsg3857/best/wms.cgi?SERVICE=WMS&REQUEST=GetMap&VERSION=1.3.0&LAYERS=VIIRS_Black_Marble"
               f"&STYLES=&CRS=EPSG:3857&BBOX={bbox}&WIDTH={MAPW // 2}&HEIGHT={MAPH // 2}&FORMAT=image/jpeg")
        try:
            data = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "AMG-news-agent/1.0"}), timeout=60).read()
            open(fn, "wb").write(data)
        except Exception as e:
            print("satellite map unavailable, using flat map:", e); return None
    img = cv2.imread(fn)
    if img is None: return None
    img = cv2.resize(img, (MAPW, MAPH), interpolation=cv2.INTER_CUBIC).astype(np.float32)
    lum = img.mean(axis=2, keepdims=True)
    lights = np.clip((lum - 70) / 120, 0, 1)  # city lights stay warm and bright
    base = (0.45 * img + 0.55 * lum) * 1.9 + np.float32([14, 12, 11])  # desaturated slate land / near-black sea
    warm = np.float32([120, 200, 255])
    return np.clip(base * (1 - lights) + (img * 0.6 + warm * 0.6) * lights, 0, 255)

MAPCACHE = os.path.expanduser(os.environ.get("AMG_MAP_CACHE", "~/.cache/amg_maps")); os.makedirs(MAPCACHE, exist_ok=True)
def render_map(lon0, lat0, span, hi, dim=False, with_plain=False):
    """Disk-cached map render: shared by all scene processes and later builds; refreshes when the map code changes."""
    import hashlib, inspect
    key = hashlib.md5(repr((round(lon0, 4), round(lat0, 4), round(span, 4), sorted(map(str, hi)), dim, with_plain, SAT,
                            inspect.getsource(_render_map), inspect.getsource(sat_base))).encode()).hexdigest()
    fn = os.path.join(MAPCACHE, key + ".npz"); ppd = W / span; y0 = merc(lat0)
    def P(lon, lat): return MAPL + (lon - lon0) * ppd, MAPT - (merc(lat) - y0) * ppd
    try:
        z = np.load(fn); return (z["a"], P, z["b"]) if with_plain else (z["a"], P)
    except Exception: pass
    res = _render_map(lon0, lat0, span, hi, dim, with_plain)
    try:
        tmp = fn + f".{os.getpid()}.npz"; np.savez(tmp, a=res[0], b=res[2] if with_plain else np.zeros(1)); os.replace(tmp, fn)
    except Exception: pass
    return res

def _render_map(lon0, lat0, span, hi, dim=False, with_plain=False):
    ppd = W / span; y0 = merc(lat0)
    def P(lon, lat): return MAPL + (lon - lon0) * ppd, MAPT - (merc(lat) - y0) * ppd
    vis_lo = (MAPW / ppd) / 2 + 30
    offs = [o for o in (-360, 0, 360) if abs(lon0 - o) < 180 + vis_lo]
    def path(c, poly, off, dy=0):
        for r in poly:
            xs, ys = P(r[:, 0] + off, r[:, 1])
            c.move_to(xs[0], ys[0] + dy)
            for xx, yy2 in zip(xs[1:], ys[1:]): c.line_to(xx, yy2 + dy)
            c.close_path()
    if SAT:  # NASA Black Marble night lights (public domain) under the map
        out = sat_base(lon0, lat0, ppd)
        if out is None: SAT_OK = False
        else: SAT_OK = True
    else: SAT_OK = False
    if not SAT_OK:
        # ocean
        s, c = surf(MAPW, MAPH)
        g = cairo.LinearGradient(0, 0, 0, MAPH); g.add_color_stop_rgb(0, 0.03, 0.035, 0.05); g.add_color_stop_rgb(1, 0.05, 0.04, 0.05)
        c.set_source(g); c.paint()
        g = cairo.RadialGradient(MAPL, MAPT, 0, MAPL, MAPT, 1700)
        g.add_color_stop_rgba(0, 0.5, 0.06, 0.08, 0.25); g.add_color_stop_rgba(1, 0.5, 0.06, 0.08, 0); c.set_source(g); c.paint()
        c.set_line_width(1.2); c.set_source_rgba(1, 1, 1, 0.045)
        for lo in range(-360, 361, 5):
            x, _ = P(lo, 0); c.move_to(x, 0); c.line_to(x, MAPH)
        for la in range(-80, 81, 5):
            _, y = P(0, la); c.move_to(0, y); c.line_to(MAPW, y)
        c.stroke()
        ocean = to_np(s)[..., :3].astype(np.float32)
        # land mask
        ls, lc = surf(MAPW, MAPH); lc.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        for cid, v in COUNTRIES.items():
            for poly in v['polys']:
                for off in offs: path(lc, poly, off)
        lc.set_source_rgb(1, 1, 1); lc.fill()
        land = to_np(ls)[..., 3:4].astype(np.float32) / 255
        # coast glow
        sm = cv2.resize(land, (MAPW // 4, MAPH // 4)); edge = cv2.GaussianBlur(sm, (0, 0), 6) - cv2.GaussianBlur(sm, (0, 0), 1.5)
        edge = cv2.resize(np.clip(-edge * 3, 0, 1), (MAPW, MAPH))[..., None]
        landcol = np.array([26, 24, 26], np.float32) + DOTS * np.array([38, 36, 42], np.float32)
        out = ocean * (1 - land) + landcol * land + edge * np.array([60, 60, 150], np.float32) * 0.6
    # borders
    bs, bc = surf(MAPW, MAPH)
    for cid, v in COUNTRIES.items():
        for poly in v['polys']:
            for off in offs: path(bc, poly, off)
    (bc.set_source_rgba(0.95, 0.35, 0.38, 0.45) if SAT_OK else bc.set_source_rgba(1, 1, 1, 0.16)); bc.set_line_width(2.2 if SAT_OK else 1.8); bc.stroke()
    bl = to_np(bs).astype(np.float32); ba = bl[..., 3:4] / 255
    out = out * (1 - ba) + bl[..., :3]
    plain_base = out.copy() if with_plain else None
    if SAT_OK:  # glowing red outline with a faint red veil (satellite style)
        hs, hc = surf(MAPW, MAPH); hc.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        for cid in hi:
            for poly in COUNTRIES[cid]['polys']:
                for off in offs: path(hc, poly, off)
        hc.set_source_rgba(0.85, 0.1, 0.14, 0.12); hc.fill_preserve(); hc.set_source_rgba(1, 0.35, 0.38, 1); hc.set_line_width(5); hc.stroke()
        hl = to_np(hs).astype(np.float32)
        small = cv2.resize(hl, (MAPW // 4, MAPH // 4), interpolation=cv2.INTER_AREA)
        glow = cv2.resize(cv2.GaussianBlur(small, (0, 0), 6), (MAPW, MAPH))
        ga = glow[..., 3:4] / 255 * 0.9
        out = out * (1 - ga) + np.array([40, 30, 230], np.float32) * ga
        a = hl[..., 3:4] / 255; out = out * (1 - a) + hl[..., :3] * 1.0
    else:
        # highlight: extruded
        hs, hc = surf(MAPW, MAPH); hc.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        for k in range(16, 0, -2):
            for cid in hi:
                for poly in COUNTRIES[cid]['polys']:
                    for off in offs: path(hc, poly, off, k * 1.6)
            sh = 0.18 + 0.12 * (1 - k / 16); hc.set_source_rgb(sh, 0.02, 0.04); hc.fill()
        for cid in hi:
            for poly in COUNTRIES[cid]['polys']:
                for off in offs: path(hc, poly, off)
        ys_ = [P(0, la)[1] for cid in hi for poly in COUNTRIES[cid]['polys'] for rr in poly for la in (rr[:, 1].min(), rr[:, 1].max())] or [MAPT - 900, MAPT + 700]
        lg = cairo.LinearGradient(0, min(ys_), 0, max(ys_))
        lg.add_color_stop_rgb(0, 0.16, 0.03, 0.05); lg.add_color_stop_rgb(0.3, 0.86, 0.12, 0.16)
        lg.add_color_stop_rgb(0.7, 0.80, 0.10, 0.14); lg.add_color_stop_rgb(1, 0.16, 0.03, 0.05)
        hc.set_source(lg); hc.fill_preserve(); hc.set_source_rgba(1, 0.6, 0.6, 0.9); hc.set_line_width(3); hc.stroke()
        hl = to_np(hs).astype(np.float32)
        small = cv2.resize(hl, (MAPW // 4, MAPH // 4), interpolation=cv2.INTER_AREA)
        glow = cv2.resize(cv2.GaussianBlur(small, (0, 0), 18), (MAPW, MAPH))
        ga = glow[..., 3:4] / 255 * 0.6
        out = out * (1 - ga) + np.array([35, 25, 210], np.float32) * ga
        a = hl[..., 3:4] / 255
        out = out * (1 - a) + hl[..., :3] * (0.9 + 0.25 * DOTS)
    # labels
    ts, tc = surf(MAPW, MAPH)
    for lo, la, name in CLABELS:
        x, y = P(lo, la)
        if 0 < x < MAPW and 0 < y < MAPH:
            font(tc, FM, 30); tc.set_source_rgba(1, 1, 1, 0.42 if name != "ኢትዮጵያ" else 0.75)
            spaced(tc, x - spaced_w(tc, name, 10) / 2, y, name, 10)
    tx0, ty0 = P(lon0, lat0)
    for lo, la, name, big in CITIES:
        x, y = P(lo, la)
        if not (0 < x < MAPW and 0 < y < MAPH) or math.hypot(x - tx0, y - ty0) < 70 or (span > 25 and not big): continue
        r = 8 if big else 5
        tc.arc(x, y, r + 6, 0, 2 * math.pi); tc.set_source_rgba(1, 1, 1, 0.15); tc.fill()
        tc.arc(x, y, r, 0, 2 * math.pi); tc.set_source_rgb(1, 1, 1); tc.fill()
        font(tc, FM, 26 if big else 21); tc.set_source_rgba(1, 1, 1, 0.9 if big else 0.7)
        tc.move_to(x + r + 10, y + 8); show(tc, name)
    tl = to_np(ts).astype(np.float32); ta = tl[..., 3:4] / 255
    def fin(o):
        o = np.clip(o * (1 - ta) + tl[..., :3], 0, 255).astype(np.uint8)
        if dim: o = (o.astype(np.float32) * 0.8).astype(np.uint8)
        return np.ascontiguousarray(o)
    if with_plain: return fin(out), P, fin(plain_base)
    return fin(out), P

# ---------------- 3D globe ----------------
_GR = [(cid, np.radians(rr.astype(np.float64))) for cid, v in COUNTRIES.items() for poly in v['polys'] for rr in poly]
_gyy, _gxx = np.mgrid[0:H, 0:W].astype(np.float32)
def globe_xy(lon, lat, lon0, lat0, R, cx, cy):
    lo, la = np.radians(np.asarray(lon, np.float64)) - math.radians(lon0), np.radians(np.asarray(lat, np.float64)); l0 = math.radians(lat0)
    x = np.cos(la) * np.sin(lo); y = math.cos(l0) * np.sin(la) - math.sin(l0) * np.cos(la) * np.cos(lo)
    vis = math.sin(l0) * np.sin(la) + math.cos(l0) * np.cos(la) * np.cos(lo)
    n = np.maximum(np.hypot(x, y), 1e-9); x = np.where(vis < 0, x / n, x); y = np.where(vis < 0, y / n, y)
    return cx + R * x, cy - R * y, vis
def globe_frame(lon0, lat0, R, cx, cy, hi=(), hi_a=1.0):
    f = np.empty((H, W, 3), np.uint8); f[:] = (10, 9, 9)
    m = int(R * 1.15) + 2; bx0, by0, bx1, by1 = max(int(cx) - m, 0), max(int(cy) - m, 0), min(int(cx) + m, W), min(int(cy) + m, H)
    gx, gy = _gxx[by0:by1, bx0:bx1], _gyy[by0:by1, bx0:bx1]
    d = np.sqrt((gx - cx) ** 2 + (gy - cy) ** 2) / R
    halo = np.clip(1 - np.abs(d - 1.0) / 0.12, 0, 1) ** 2 * (d > 0.97)
    bg = np.float32([10, 9, 9]) + halo[..., None] * np.float32([40, 30, 150])  # red atmosphere rim
    sph = (d <= 1)[..., None]
    shade = np.clip(1.15 - 0.55 * d, 0.45, 1)[..., None]
    f[by0:by1, bx0:bx1] = np.where(sph, np.float32([22, 18, 18]) * shade, bg).astype(np.uint8)
    land, hil, edges = [], [], []
    for cid, rr in _GR:
        x, y, vis = globe_xy(np.degrees(rr[:, 0]), np.degrees(rr[:, 1]), lon0, lat0, R, cx, cy)
        if vis.max() < 0: continue
        pts = np.stack([x, y], 1).astype(np.int32); (hil if cid in hi else land).append(pts); edges.append(pts)
    cv2.fillPoly(f, land, (40, 38, 42), cv2.LINE_AA)
    if hil:
        ov = f.copy(); cv2.fillPoly(ov, hil, (40, 28, 205), cv2.LINE_AA); cv2.addWeighted(ov, hi_a, f, 1 - hi_a, 0, f)
    cv2.polylines(f, edges, True, (95, 95, 100), 1, cv2.LINE_AA)
    sub = f[by0:by1, bx0:bx1]
    spec = np.clip(1 - np.sqrt((gx - cx + 0.35 * R) ** 2 + (gy - cy + 0.4 * R) ** 2) / (0.9 * R), 0, 1) ** 2 * (d <= 1)
    f[by0:by1, bx0:bx1] = np.clip(sub * np.where(sph, shade, 1) + spec[..., None] * np.float32([18, 18, 22]), 0, 255).astype(np.uint8)
    return f

_FXC = {}
FX = {'grid': 1.0, 'sweep': 1.0, 'rings': 1.0, 'particles': 0.45, **ED.get('fx', {})}  # optional "fx" in edition.json: 0 = off
def map_fx(f, t, px, py):
    """Modern motion layer over the map (editor, 17 Dec 2026): drifting tech grid, radar sweep and pulse rings
    from the story pin, floating light particles and a vignette. Computed at half resolution for speed."""
    h2, w2 = H // 2, W // 2; cx, cy = px / 2, py / 2
    key = (int(px), int(py))
    if key not in _FXC:
        yy, xx = np.mgrid[0:h2, 0:w2].astype(np.float32)
        ang = np.arctan2(yy - cy, xx - cx); rad = np.hypot(xx - cx, yy - cy)
        X, Y = np.meshgrid(np.linspace(-1, 1, W, dtype=np.float32), np.linspace(-1, 1, H, dtype=np.float32))
        vig = np.clip(1.18 - 0.5 * (X ** 2 + (Y - 0.2) ** 2), 0.5, 1.0)
        vig8 = cv2.merge([(vig * 255).astype(np.uint8)] * 3)
        yv = np.linspace(0, 1, H, dtype=np.float32)[:, None] * H
        scrim = (0.55 + 0.45 * np.clip(yv / 470, 0, 1) ** 1.5) * (1 - 0.28 * np.exp(-((yv - SUBY - 55) / 120) ** 2))  # headline + subtitle contrast
        vig8 = cv2.multiply(vig8, cv2.merge([(np.repeat(scrim, W, 1) * 255).astype(np.uint8)] * 3), scale=1 / 255)
        fall = np.clip(1.25 - rad / 550, 0.15, 1)
        _FXC[key] = (ang, rad, vig8, fall, np.random.default_rng(7).random((int(60 * FX['particles']), 4)))
    ang, rad, vig8, fall, parts = _FXC[key]
    d = np.mod(ang - ((t * 1.1) % (2 * np.pi) - np.pi), 2 * np.pi)
    lum = np.exp(-d / 0.45) * np.clip(1 - rad / 450, 0, 1) * 36 * FX['sweep']  # radar sweep wedge
    for k in range(3):  # expanding pulse rings
        q = (t * 0.55 + k / 3) % 1.0
        lum += np.clip(1 - np.abs(rad - (20 + 260 * q)) / 2.5, 0, 1) * (1 - q) * 110 * FX['rings']
    g = 36; off = (t * 9) % g  # drifting tech grid
    grid = ((np.mod(np.arange(w2) + off, g) < 1)[None, :] | (np.mod(np.arange(h2) + off * 0.6, g) < 1)[:, None]) * fall * 16 * FX['grid']
    add = cv2.merge([lum * 0.3 + grid * 0.5, lum * 0.3 + grid * 0.45, lum + grid])
    f = cv2.add(f, cv2.resize(np.clip(add, 0, 255).astype(np.uint8), (W, H), interpolation=cv2.INTER_LINEAR))
    f = cv2.multiply(f, vig8, scale=1 / 255)
    for x0, y0, s0, b0 in parts:  # floating light particles
        if True:
            x = int((x0 * W + 25 * math.sin(t * 0.6 + s0 * 9)) % W); y = int((y0 * H - t * (14 + 30 * s0)) % H)
            cv2.circle(f, (x, y), 1 + int(2 * s0), (200, 200, 255), -1, cv2.LINE_AA)
    return f

def link_arc(f, x1, y1, x2, y2, p, col=(255, 255, 255)):
    if p <= 0: return
    L_ = max(math.hypot(x2 - x1, y2 - y1), 1); nx_, ny_ = (y2 - y1) / L_, -(x2 - x1) / L_  # bend sideways (perpendicular)
    if ny_ > 0 or (ny_ == 0 and nx_ < 0): nx_, ny_ = -nx_, -ny_
    mx, my = (x1 + x2) / 2 + nx_ * 0.3 * L_, (y1 + y2) / 2 + ny_ * 0.3 * L_
    ts = np.linspace(0, p, 60)[:, None]
    pts = ((1 - ts) ** 2 * [x1, y1] + 2 * (1 - ts) * ts * [mx, my] + ts ** 2 * [x2, y2]).astype(np.int32)
    bx0, by0 = np.maximum(pts.min(0) - 10, 0); bx1, by1 = np.minimum(pts.max(0) + 10, [W, H])
    if bx1 <= bx0 or by1 <= by0: return
    roi = f[by0:by1, bx0:bx1]; ov = roi.copy(); q = pts - [bx0, by0]
    cv2.polylines(ov, [q], False, (60, 50, 230), 7, cv2.LINE_AA); cv2.polylines(ov, [q], False, col, 3, cv2.LINE_AA)
    cv2.addWeighted(ov, 0.9, roi, 0.1, 0, roi)

yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]
top = np.clip((yy * H) / 1150, 0, 1); top = 0.22 + 0.78 * (top * top * (3 - 2 * top))
bot = np.clip((yy * H - 1600) / 320, 0, 1); bot = 1 - 0.5 * bot
SHADE = np.repeat(np.repeat((top * bot * 255).astype(np.uint8), W, 1)[..., None], 3, 2)

LASTH = [None]
def camera(mapimg, tx, ty, s, px, py, th=math.radians(32), fl=2600.0):
    M = np.array([[s, 0, px - s * tx], [0, s, py - s * ty], [0, 0, 1]], np.float64)
    T1 = np.array([[1, 0, -px], [0, 1, -py], [0, 0, 1]], np.float64); T2 = np.array([[1, 0, px], [0, 1, py], [0, 0, 1]], np.float64)
    H0 = np.array([[fl, 0, 0], [0, fl * math.cos(th), 0], [0, -math.sin(th), fl]], np.float64)
    Hf = T2 @ H0 @ T1 @ M; LASTH[0] = Hf
    f = cv2.warpPerspective(mapimg, Hf, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(8, 8, 12))
    return cv2.multiply(f, SHADE, scale=1 / 255)

def proj(x, y):
    v = LASTH[0] @ np.array([x, y, 1.0]); return v[0] / v[2], v[1] / v[2]

def pin(frame_full, x, y, t, strength=1.0):
    x, y = int(x), int(y); R_ = 125
    x0, y0, x1, y1 = max(x - R_, 0), max(y - R_, 0), min(x + R_, W), min(y + R_, H)
    if x1 <= x0 or y1 <= y0: return
    frame = frame_full[y0:y1, x0:x1]; x, y = x - x0, y - y0  # view: edits land in the full frame
    ov = frame.copy()
    for k in range(3):
        ph = ((t * 0.7 + k / 3) % 1.0)
        r = int(18 + ph * 95); a = (1 - ph)
        cv2.circle(ov, (x, y), r, (90, 90, 255), 2, cv2.LINE_AA)
        cv2.addWeighted(ov, 0.55 * a * strength, frame, 1 - 0.55 * a * strength, 0, frame); ov = frame.copy()
    if strength <= 0.01: return
    ov = frame.copy()
    cv2.circle(ov, (x, y), 15, (255, 255, 255), 3, cv2.LINE_AA)
    cv2.circle(ov, (x, y), 9, (45, 35, 225), -1, cv2.LINE_AA)
    if strength >= 0.99: frame[:] = ov
    else: cv2.addWeighted(ov, strength, frame, 1 - strength, 0, frame)

# ---------------- elements ----------------
def el_topbar(idx, label, nxt=False):
    s, c = surf(W, 70)
    rrect(c, 36, 2, W - 72, 66, 33); glass_fill(c)
    c.set_source_rgba(1, 1, 1, 0.3); c.set_line_width(2); c.stroke()
    # logo mark
    c.set_source_rgb(*RED)
    c.move_to(60, 50); c.line_to(80, 18); c.line_to(92, 36); c.line_to(100, 26); c.line_to(116, 50); c.line_to(104, 50)
    c.line_to(100, 44); c.line_to(92, 50); c.close_path(); c.fill()
    font(c, FB, 27); c.set_source_rgb(1, 1, 1); c.move_to(124, 46); show(c, "Africa Media Group")
    x0, x1, n = 410, 790, len(STORIES); gap = 8; dw = (x1 - x0 - gap * (n - 1)) / n
    for i in range(n):
        if i <= idx: c.set_source_rgb(*RED)
        else: c.set_source_rgba(1, 1, 1, 0.18)
        c.rectangle(x0 + i * (dw + gap), 33, dw, 4); c.fill()
    font(c, FM, 22)
    lw = spaced_w(c, label, 3); x = 1020 - lw
    if nxt:
        pre = "ቀጣይ › "; pw = spaced_w(c, pre, 3) + 3; x -= pw
        c.set_source_rgba(1, 1, 1, 0.5); x = spaced(c, x, 43, pre, 3)
    c.set_source_rgb(1, 1, 1); spaced(c, x, 43, label, 3)
    return to_np(s)

def el_text(text, size, face=FB, color=(1, 1, 1), box=False, padx=12, h=None):
    s0, c0 = surf(10, 10); font(c0, face, size); w = tw(c0, text)
    hh = h or int(size * 1.25)
    s, c = surf(w + 2 * padx + 6, hh)
    font(c, face, size)
    if box:
        c.set_source_rgb(*RED); c.rectangle(0, 0, w + 2 * padx, hh); c.fill()
    c.set_source_rgb(*color); c.move_to(padx, hh * 0.5 + size * 0.36); show(c, text)
    return to_np(s)

def el_line(text, size, box=False, padx=12):
    """headline line split for word-by-word typing: (text_img, box_img|None, [(x0,x1) per word])"""
    s0, c0 = surf(10, 10); font(c0, FB, size); words = text.split(' '); w = tw(c0, text)
    hh = int(size * 1.25); Wd = int(w + 2 * padx + 6)
    s, c = surf(Wd, hh); font(c, FB, size); c.set_source_rgb(1, 1, 1); c.move_to(padx, hh * 0.5 + size * 0.36); show(c, text)
    bounds, x = [], padx
    for i, wd in enumerate(words):
        x1 = padx + tw(c0, " ".join(words[:i + 1]))
        bounds.append((int(x if i == 0 else x - 4), int(x1 + (padx if i == len(words) - 1 else 2)))); x = x1
    bx = None
    if box:
        sb, cb = surf(Wd, hh); cb.set_source_rgb(*RED); cb.rectangle(0, 0, w + 2 * padx, hh); cb.fill(); bx = to_np(sb)
    return to_np(s), bx, bounds

def type_line(f, L, x, y, t, t0, op=1.0, step=0.09):
    """draw a headline line: red box sweeps in first (if any), then words pop in one by one. Returns end time."""
    img, bx, bounds = L
    if bx is not None:
        p = prog(t, t0, 0.25)
        if p > 0: wv = max(1, int(bx.shape[1] * p)); comp(f, bx[:, :wv], x, y, op)
        t0 += 0.15
    for j, (a, b) in enumerate(bounds):
        p = prog(t, t0 + j * step, 0.16)
        if p > 0: comp(f, img[:, a:b], x + a, y + 12 * (1 - p), op * p)
    return t0 + len(bounds) * step

def fit_size(text, size, maxw, face=FB):
    s0, c0 = surf(10, 10)
    while size > 40:
        font(c0, face, size)
        if tw(c0, text) + 24 <= maxw: return size
        size -= 2
    return size

def draw_icon(c, kind, cx, cy):
    L = (0.86, 0.85, 0.85); D = (0.55, 0.53, 0.53); R = RED
    def fill(col, a=1): c.set_source_rgba(*col, a); c.fill()
    c.save(); c.translate(cx, cy)
    if kind == 'ship':
        c.move_to(-120, 10); c.line_to(120, 10); c.line_to(100, 50); c.line_to(-110, 50); c.close_path(); fill(R)
        c.rectangle(-110, -5, 230, 15); fill(L)
        for i in range(4): c.arc(-60 + i * 42, -10, 17, math.pi, 0); fill(L)
        c.rectangle(80, -55, 32, 50); fill(L); c.rectangle(86, -48, 20, 8); fill(D)
        c.rectangle(96, -72, 8, 18); fill(D)
        c.set_source_rgba(1, 1, 1, 0.25); c.set_line_width(3)
        for k in range(3): c.move_to(-130 + k * 90, 64); c.curve_to(-110 + k * 90, 56, -90 + k * 90, 72, -70 + k * 90, 64)
        c.stroke()
    elif kind == 'video':
        rrect(c, -105, -70, 210, 130, 12); fill(L); rrect(c, -95, -60, 190, 110, 6); fill((0.15, 0.13, 0.13))
        c.move_to(-18, -28); c.line_to(28, -5); c.line_to(-18, 18); c.close_path(); fill(R)
        c.rectangle(-8, 60, 16, 20); fill(D); rrect(c, -50, 78, 100, 10, 4); fill(D)
        c.arc(78, -48, 7, 0, 2 * math.pi); fill(R)
    elif kind == 'flag':
        c.rectangle(-70, -80, 9, 165); fill(D)
        c.move_to(-61, -78); c.curve_to(-10, -98, 20, -50, 85, -70); c.line_to(85, -5)
        c.curve_to(20, 15, -10, -33, -61, -13); c.close_path(); fill((0.97, 0.97, 0.97))
        rrect(c, -95, 82, 60, 10, 4); fill(D)
    elif kind == 'trade':
        c.set_line_width(14); c.set_line_cap(cairo.LINE_CAP_ROUND)
        c.set_source_rgb(*L); c.move_to(-85, -30); c.line_to(60, -30); c.stroke()
        c.move_to(60, -55); c.line_to(95, -30); c.line_to(60, -5); c.close_path(); fill(L)
        c.set_source_rgb(*R); c.set_line_width(14); c.move_to(85, 35); c.line_to(-60, 35); c.stroke()
        c.move_to(-60, 10); c.line_to(-95, 35); c.line_to(-60, 60); c.close_path(); fill(R)
    elif kind == 'helmet':
        c.arc(0, 20, 85, math.pi, 0); c.close_path(); fill((0.95, 0.73, 0.15))
        rrect(c, -110, 15, 220, 22, 8); fill((0.85, 0.62, 0.1))
        rrect(c, -10, -62, 20, 80, 6); fill((0.85, 0.62, 0.1))
        c.arc(0, -15, 22, 0, 2 * math.pi); fill(L); c.arc(0, -15, 13, 0, 2 * math.pi); fill((1, 1, 0.85))
        c.move_to(0, -15); c.line_to(-110, -80); c.line_to(-110, 40); c.close_path(); c.set_source_rgba(1, 1, 0.8, 0.12); c.fill()
    elif kind == 'cart':
        c.set_line_width(10); c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_source_rgb(*L)
        c.move_to(-110, -60); c.line_to(-80, -60); c.line_to(-55, 30); c.line_to(70, 30); c.line_to(90, -35); c.line_to(-72, -35); c.stroke()
        c.arc(-40, 58, 13, 0, 2 * math.pi); fill(L); c.arc(55, 58, 13, 0, 2 * math.pi); fill(L)
        c.move_to(85, -95); c.line_to(125, -25); c.line_to(45, -25); c.close_path(); fill(R)
        c.set_source_rgb(1, 1, 1); c.rectangle(81, -78, 8, 30); c.fill(); c.rectangle(81, -42, 8, 8); c.fill()
    elif kind == 'car':
        c.move_to(-115, 30); c.line_to(-110, -5); c.line_to(-60, -15); c.line_to(-30, -50); c.line_to(45, -50); c.line_to(80, -15)
        c.line_to(115, -5); c.line_to(118, 30); c.close_path(); fill(L)
        c.move_to(-48, -16); c.line_to(-25, -42); c.line_to(5, -42); c.line_to(5, -16); c.close_path(); fill((0.2, 0.18, 0.18))
        c.move_to(15, -16); c.line_to(15, -42); c.line_to(40, -42); c.line_to(65, -16); c.close_path(); fill((0.2, 0.18, 0.18))
        for xw in (-65, 70): c.arc(xw, 32, 24, 0, 2 * math.pi); fill((0.12, 0.11, 0.11)); c.arc(xw, 32, 10, 0, 2 * math.pi); fill(D)
        rrect(c, -2, -66, 16, 16, 4); fill(R)
        c.set_line_width(5); c.set_source_rgba(*R, 0.9)
        for r in (30, 50): c.arc(6, -60, r, -2.4, -0.75); c.stroke()
    elif kind == 'rain':
        c.arc(-45, -15, 45, math.pi * 0.5, math.pi * 1.5); c.arc(5, -45, 55, math.pi, 0); c.arc(65, -10, 38, math.pi * 1.5, math.pi * 0.5)
        c.close_path(); fill(L)
        c.set_line_width(7); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_source_rgb(0.35, 0.6, 1.0)
        for i in range(5): x = -70 + i * 33; c.move_to(x, 45); c.line_to(x - 12, 80); c.stroke()
    elif kind == 'doc':
        rrect(c, -70, -85, 140, 175, 10); fill(L)
        for i in range(5): c.rectangle(-48, -58 + i * 22, 96 if i % 2 == 0 else 70, 8); fill(D)
        c.arc(55, 65, 38, 0, 2 * math.pi); fill(R)
        c.set_line_width(9); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_source_rgb(1, 1, 1)
        c.move_to(38, 65); c.line_to(51, 78); c.line_to(73, 52); c.stroke()
    elif kind == 'alert':
        c.move_to(0, -90); c.line_to(100, 80); c.line_to(-100, 80); c.close_path(); fill(R)
        rrect(c, -9, -35, 18, 70, 6); c.set_source_rgb(1, 1, 1); c.fill(); c.arc(0, 57, 10, 0, 2 * math.pi); c.fill()
    elif kind == 'health':
        c.rectangle(-95, -30, 190, 110); fill(L); c.move_to(-110, -30); c.line_to(0, -90); c.line_to(110, -30); c.close_path(); fill(D)
        c.rectangle(-30, 20, 60, 60); fill((0.2, 0.18, 0.18))
        c.rectangle(-12, -70 + 20, 24, 50); fill(R); c.rectangle(-25, -37, 50, 24); fill(R)
        for xw in (-75, 50): c.rectangle(xw, 0, 25, 25); fill((0.35, 0.5, 0.7))
    elif kind == 'passport':
        rrect(c, -65, -90, 130, 180, 10); fill((0.55, 0.12, 0.14))
        c.set_line_width(5); c.set_source_rgba(1, 0.85, 0.4, 0.9); c.arc(0, -15, 34, 0, 2 * math.pi); c.stroke()
        c.move_to(-34, -15); c.line_to(34, -15); c.stroke(); c.save(); c.scale(0.45, 1); c.arc(0, -15, 34, 0, 2 * math.pi); c.restore(); c.stroke()
        c.rectangle(-40, 45, 80, 7); c.fill()
        c.move_to(55, 30); c.line_to(95, 50); c.line_to(55, 70); c.close_path(); fill(R)
    elif kind == 'shield':
        c.move_to(0, -90); c.curve_to(40, -70, 70, -70, 85, -70); c.curve_to(85, 10, 60, 60, 0, 90)
        c.curve_to(-60, 60, -85, 10, -85, -70); c.curve_to(-70, -70, -40, -70, 0, -90); c.close_path(); fill(L)
        c.rectangle(-14, -45, 28, 90); fill(R); c.rectangle(-45, -14, 90, 28); fill(R)
    elif kind == 'grad':
        c.move_to(0, -70); c.line_to(120, -25); c.line_to(0, 20); c.line_to(-120, -25); c.close_path(); fill(L)
        c.move_to(-70, -5); c.line_to(-70, 45); c.curve_to(-30, 75, 30, 75, 70, 45); c.line_to(70, -5); c.line_to(0, 20); c.close_path(); fill(D)
        c.set_line_width(5); c.set_source_rgb(*R); c.move_to(0, -25); c.line_to(95, -10); c.line_to(95, 50); c.stroke()
        c.arc(95, 58, 10, 0, 2 * math.pi); fill(R)
    elif kind == 'bolt':
        c.move_to(20, -95); c.line_to(-60, 15); c.line_to(-5, 15); c.line_to(-25, 95); c.line_to(60, -20); c.line_to(5, -20); c.line_to(25, -95); c.close_path(); fill((1, 0.8, 0.2))
        c.set_line_width(4); c.set_source_rgba(1, 1, 1, 0.3)
        for r in (95, 115): c.arc(0, 0, r, -0.6, 0.6); c.stroke(); c.arc(0, 0, r, math.pi - 0.6, math.pi + 0.6); c.stroke()
    elif kind == 'note':
        for k, col in enumerate([(0.3, 0.45, 0.35), (0.42, 0.62, 0.45)]):
            rrect(c, -110 + k * 20, -55 + k * 25, 190, 95, 10); fill(col)
        c.arc(-5, 17, 26, 0, 2 * math.pi); c.set_source_rgba(1, 1, 1, 0.5); c.set_line_width(4); c.stroke()
        c.arc(75, -45, 26, 0, 2 * math.pi); fill(R)
        c.set_source_rgb(1, 1, 1); c.set_line_width(5); c.move_to(63, -38); c.line_to(75, -54); c.line_to(87, -38); c.stroke()
    c.restore()

def el_quote(q):
    """Source card for an official's post or statement: text recreated in AMG style (no screenshots, no profile photos)."""
    w, h = 560, 361
    s, c = surf(w + 12, h + 12)
    rrect(c, 4, 4, w + 4, h + 4, 14); c.set_source_rgb(0.97, 0.97, 0.97); c.fill_preserve()
    c.set_source_rgba(0, 0, 0, 0.2); c.set_line_width(2); c.stroke()
    name = q.get("name", ""); ini = "".join(p[0] for p in name.split()[:2]).upper() or "?"
    c.arc(52, 58, 30, 0, 2 * math.pi); c.set_source_rgb(0.75, 0.12, 0.15); c.fill()
    font(c, FB, 24); c.set_source_rgb(1, 1, 1); c.move_to(52 - tw(c, ini) / 2, 67); show(c, ini)
    font(c, FB, 26); c.set_source_rgb(0.08, 0.08, 0.08); c.move_to(96, 52); show(c, name)
    font(c, FS, 20); c.set_source_rgb(0.4, 0.4, 0.42); c.move_to(96, 80); show(c, q.get("handle", q.get("role", "")))
    font(c, FB, 30); c.set_source_rgb(0.1, 0.1, 0.1); plat = q.get("platform", "X"); c.move_to(w - 20 - tw(c, plat), 56); show(c, plat)
    font(c, FS, 30); words = q["text"].split(" "); lines, cur = [], ""
    for wd in words:
        t2 = (cur + " " + wd).strip()
        if tw(c, t2) > w - 60 and cur: lines.append(cur); cur = wd
        else: cur = t2
    lines.append(cur)
    y = 140
    for ln in lines[:5]:
        c.set_source_rgb(0.08, 0.08, 0.08); c.move_to(28, y); show(c, ln); y += 44
    c.set_source_rgba(0, 0, 0, 0.1); c.rectangle(4, h - 46, w + 4, 1.5); c.fill()
    font(c, FM, 17); c.set_source_rgb(0.35, 0.35, 0.38); spaced(c, 22, h - 16, q.get("footer", "ይፋዊ መግለጫ · " + DATE), 2)
    return to_np(s)

def sweep(f, p):
    x0 = int(-500 + p * (W + 1000))
    band = np.clip(1 - np.abs(_gx_s - x0 - 0.35 * _gy_s) / 260, 0, 1) ** 2 * (1 - p)
    out = f.astype(np.float32) + band[..., None] * np.array([30, 25, 170], np.float32)
    return np.clip(out, 0, 255).astype(np.uint8)
_gy_s, _gx_s = np.mgrid[0:H, 0:W].astype(np.float32)

def el_person(pp):
    """Square name card: initials (no photos of real people), name tag and status badge."""
    name, role, status = pp.get('name', ''), pp.get('role', ''), pp.get('status', '')
    w, h = 230, 290; s, c = surf(w + 8, h + 8)
    rrect(c, 4, 4, w, h, 16); glass_fill(c); c.set_source_rgba(1, 1, 1, 0.18); c.set_line_width(2); c.stroke()
    rrect(c, 18, 18, w - 28, 170, 8); g = cairo.LinearGradient(0, 18, 0, 188); g.add_color_stop_rgb(0, 0.35, 0.05, 0.07); g.add_color_stop_rgb(1, 0.12, 0.03, 0.04); c.set_source(g); c.fill()
    ini = "".join(wd[0] for wd in name.split()[:2]); font(c, FB, 70); c.set_source_rgb(1, 1, 1); c.move_to(4 + (w - tw(c, ini)) / 2, 128); show(c, ini)
    font(c, FB, 22); c.set_source_rgb(1, 1, 1); c.move_to(18, 222); show(c, name[:18])
    font(c, FM, 15); c.set_source_rgba(1, 1, 1, 0.6); c.move_to(18, 250); show(c, role[:22])
    col = {'attending': (0.1, 0.65, 0.3), 'video': (0.15, 0.4, 0.85), 'down': (0.85, 0.12, 0.15), 'denied': (0.85, 0.12, 0.15)}.get(status)
    if col:
        rrect(c, w - 104, 26, 92, 32, 6); c.set_source_rgb(*col); c.fill(); c.set_source_rgb(1, 1, 1)
        if status == 'video': font(c, FM, 17); c.move_to(w - 90, 48); show(c, "VIDEO")
        elif status == 'attending':
            c.set_line_width(4); c.move_to(w - 70, 42); c.line_to(w - 62, 50); c.line_to(w - 46, 32); c.stroke()
        else:
            c.set_line_width(4); c.move_to(w - 68, 33); c.line_to(w - 50, 51); c.move_to(w - 50, 33); c.line_to(w - 68, 51); c.stroke()
    return to_np(s)

def el_picframe(cap):
    w, h = CW, CH + 46
    s, c = surf(w + 12, h + 12)
    rrect(c, 4, 4, w + 4, h + 4, 18); glass_fill(c)
    c.set_source_rgba(1, 1, 1, 0.32); c.set_line_width(2); c.stroke()
    fs_ = 18
    while fs_ > 12:
        font(c, FM, fs_)
        if spaced_w(c, cap, 2) <= w - 110: break
        fs_ -= 1
    c.set_source_rgba(1, 1, 1, 0.8); spaced(c, 22, h - 8, cap, 2)
    c.set_source_rgb(*RED); c.rectangle(w - 70, h - 22, 56, 6); c.fill()
    return to_np(s)

CW, CH = 960, 540  # picture / video card: centred, about a third of the screen
CX, CY = (W - CW - 12) // 2, 400
def pic_frame(big, t, dur):
    bh, bw = big.shape[:2]; z = 1.0 + 0.08 * min(1, t / dur); cw, ch = int(bw / z), int(bh / z)
    x0 = int((bw - cw) * 0.5 + 10 * math.sin(t * 0.3)); y0 = (bh - ch) // 2
    crop = big[y0:y0 + ch, x0:x0 + cw]
    img = cv2.resize(crop, (CW, CH), interpolation=cv2.INTER_CUBIC)
    return np.dstack([img, np.full((CH, CW), 255, np.uint8)])

def el_iconcard(kind, cap):
    w, h = 330, 300
    s, c = surf(w + 20, h + 20)
    rrect(c, 4, 4, w, h, 18); glass_fill(c)
    c.set_source_rgba(1, 1, 1, 0.30); c.set_line_width(2); c.stroke()
    draw_icon(c, kind, 4 + w / 2, 4 + 125)
    c.set_source_rgba(1, 1, 1, 0.08); c.rectangle(4, h - 44, w, 1.5); c.fill()
    font(c, FM, 18); c.set_source_rgba(1, 1, 1, 0.75); spaced(c, 22, h - 14, cap, 2)
    return to_np(s)

def el_number(txt, size=170):
    return el_text(txt, size, FB, padx=4, h=int(size * 1.05))

def el_caption(txt):
    s, c = surf(330, 40); font(c, FM, 19)
    c.set_source_rgb(*RED); c.rectangle(0, 12, 22, 14); c.fill()
    c.set_source_rgba(1, 1, 1, 0.7); spaced(c, 34, 28, txt, 3)
    return to_np(s)

def el_source(st):
    w = CW; pad = 30
    s0, c0 = surf(10, 10); font(c0, FS, 40)
    # wrap
    words = []
    for txt, hl in st['body']:
        for i, wd in enumerate(txt.split(' ')):
            if wd == '': continue
            words.append([wd, hl])
    lines, cur, cw = [], [], 0
    sp = tw(c0, ' ')
    for wd, hl in words:
        ww = tw(c0, wd)
        if cur and cw + sp + ww > w - 2 * pad - 20: lines.append(cur); cur, cw = [], 0
        cw += (sp if cur else 0) + ww; cur.append((wd, hl, ww))
    lines.append(cur)
    lh = 54; h = 90 + len(lines) * lh + 85
    s, c = surf(w + 10, h + 10)
    rrect(c, 4, 4, w, h, 18); glass_fill(c)
    c.set_source_rgba(1, 1, 1, 0.30); c.set_line_width(2); c.stroke()
    c.save(); rrect(c, 4, 4, w, 66, 18); c.clip(); c.set_source_rgba(1, 1, 1, 0.07); c.rectangle(4, 4, w, 66); c.fill(); c.restore()
    font(c, FB, 28); c.set_source_rgb(1, 1, 1); c.move_to(4 + pad, 48); show(c, st['src'])
    font(c, FM, 20); c.set_source_rgba(1, 1, 1, 0.75); D = st.get('date', DATE); dw = spaced_w(c, D, 2); spaced(c, 4 + w - pad - dw, 46, D, 2)
    font(c, FS, 40); y = 70 + 20
    for ln in lines:
        x = 4 + pad
        # highlight runs
        xx = x; runs = []
        for i, (wd, hl, ww) in enumerate(ln):
            if hl: runs.append((xx, xx + ww))
            xx += ww + sp
        # merge runs
        merged = []
        for a, b in runs:
            if merged and a - merged[-1][1] <= sp + 1: merged[-1][1] = b
            else: merged.append([a, b])
        c.set_source_rgb(*RED)
        for a, b in merged: c.rectangle(a - 6, y + 2, b - a + 12, lh - 4); c.fill()
        c.set_source_rgb(1, 1, 1)
        for wd, hl, ww in ln: c.move_to(x, y + 41); show(c, wd); x += ww + sp
        y += lh
    y += 22
    font(c, FM, 19); pw = spaced_w(c, st['pill'], 2)
    rrect(c, 4 + pad, y, pw + 24, 34, 5); c.set_source_rgb(1, 1, 1); c.fill()
    c.set_source_rgb(0.05, 0.05, 0.05); spaced(c, 4 + pad + 12, y + 24, st['pill'], 2)
    c.set_source_rgba(1, 1, 1, 0.7); spaced(c, 4 + pad + pw + 44, y + 24, st['detail'], 2)
    return to_np(s)

def el_loc(title, sub):
    s0, c0 = surf(10, 10); font(c0, FM, 26); w1 = spaced_w(c0, title, 4); font(c0, FM, 17); w2 = spaced_w(c0, sub, 3)
    w = int(max(w1, w2) + 36 + 44); h = 78
    s, c = surf(w + 6, h + 6)
    rrect(c, 3, 3, w, h, 16); glass_fill(c)
    c.set_source_rgba(1, 1, 1, 0.32); c.set_line_width(1.5); c.stroke()
    cx, cy = 30, 36  # map-pin icon
    c.arc(cx, cy - 4, 13, math.pi * 0.85, math.pi * 2.15); c.line_to(cx, cy + 18); c.close_path(); c.set_source_rgb(*RED); c.fill()
    c.arc(cx, cy - 4, 5, 0, 2 * math.pi); c.set_source_rgb(1, 1, 1); c.fill()
    font(c, FM, 26); c.set_source_rgb(1, 1, 1); spaced(c, 21 + 44, 37, title, 4)
    font(c, FM, 17); c.set_source_rgba(1, 1, 1, 0.65); spaced(c, 21 + 44, 64, sub, 3)
    return to_np(s)

# ---------------- subtitles ----------------
VOFF = 0.5  # narration starts 0.5 s into every scene (make_edition.py)
SUBY = int(os.environ.get('AMG_SUBY', 1400))  # caption box top: kept above TikTok/Instagram bottom UI (editor, 16 Dec 2026)
SUB_MAXW = int(os.environ.get('AMG_SUB_WORDS', 2))  # at most this many words on screen at once (editor's rule)
try: VLEN = json.load(open(os.path.join(WORK, 'vlen.json')))
except Exception: VLEN = {}
SUBS_ON = ED.get('subtitles', True) and os.environ.get('AMG_SUBS', '1') != '0'

def sub_chunks(text, maxc=34):
    """split narration at ። and ፣, then into pieces of at most ~maxc characters (whole words)"""
    parts, cur = [], ''
    for ch in text:
        cur += ch
        if ch in '።፣!?': parts.append(cur.strip()); cur = ''
    if cur.strip(): parts.append(cur.strip())
    merged = []  # a lone short piece (e.g. a name before ፣) joins the next one
    for p in parts:
        if merged and (len(merged[-1]) < 14 or len(p) < 14): merged[-1] += " " + p
        else: merged.append(p)
    parts = merged
    out = []
    for p in parts:
        words, line = p.split(), []
        for w_ in words:
            if line and (len(line) >= SUB_MAXW or len(' '.join(line)) + 1 + len(w_) > maxc): out.append(' '.join(line)); line = [w_]
            else: line.append(w_)
        if line: out.append(' '.join(line))
    return out

def el_sub_states(text):
    """Large two-line glass caption box: one image per spoken word; the current word sits in a red pill."""
    words = text.split(); s0, c0 = surf(10, 10); size = 60; BW = 980; maxw = BW - 90
    def layout(sz):
        font(c0, FB, sz); sp = tw(c0, " "); lines, cur, cw = [], [], 0
        for i, w_ in enumerate(words):
            ww = tw(c0, w_)
            if cur and cw + sp + ww > maxw: lines.append(cur); cur, cw = [], 0
            cur.append((i, w_, ww)); cw += (sp if len(cur) > 1 else 0) + ww
        if cur: lines.append(cur)
        return sp, lines
    sp, lines = layout(size)
    while len(lines) > 2 and size > 40: size -= 4; sp, lines = layout(size)
    if len(lines) == 1:  # short caption (two words): box hugs the text
        lw0 = sum(ww for _, _, ww in lines[0]) + sp * (len(lines[0]) - 1); BW = int(min(980, max(460, lw0 + 150)))
    lh = int(size * 1.45); h = lh * len(lines) + 70
    out = []
    for k in range(len(words)):
        s, c = surf(BW + 8, h + 8)
        rrect(c, 4, 4, BW, h, 30); glass_fill(c, 0.5); c.set_source_rgba(1, 1, 1, 0.3); c.set_line_width(2); c.stroke()
        for li, line in enumerate(lines):
            lw = sum(ww for _, _, ww in line) + sp * (len(line) - 1); x = 4 + (BW - lw) / 2; base = 4 + 22 + li * lh + lh * 0.5 + size * 0.36
            for i, w_, ww in line:
                font(c, FB, size)
                if i == k:
                    rrect(c, x - 14, base - size * 0.95, ww + 28, size * 1.32, size * 0.5)
                    g = cairo.LinearGradient(0, base - size, 0, base + size * 0.4); g.add_color_stop_rgb(0, 0.96, 0.18, 0.22); g.add_color_stop_rgb(1, 0.70, 0.06, 0.10)
                    c.set_source(g); c.fill(); c.set_source_rgb(1, 1, 1)
                elif i < k: c.set_source_rgb(1, 1, 1)
                else: c.set_source_rgba(1, 1, 1, 0.55)
                c.move_to(x, base); show(c, w_); x += ww + sp
        out.append(to_np(s))
    return out

class SubList(list): env = None

def _wt(w_):  # Ge'ez letters are syllables: speech time follows letter count, plus a breath at ፣ and ።
    return len(w_.strip("፣።!?,.")) + 1.0 + 4.0 * sum(w_.count(p) for p in "።፣")

def make_subs(name, text):
    """[(t0, t1, [(tw0, tw1, img), …])]: each line split into words timed by syllable count across the voice length."""
    L = VLEN.get(name)
    if not SUBS_ON or not L or not text: return []
    ch = sub_chunks(text, 44); allw = [w_ for c in ch for w_ in c.split()]
    tot = sum(_wt(w_) for w_ in allw); t, out = VOFF, []
    try: AL = json.load(open(os.path.join(WORK, f"voice_{name}.align.json")))
    except Exception: AL = None
    if not AL or len(AL) != len(allw): AL = None  # words do not line up: keep proportional timing
    k = 0
    for c in ch:
        imgs, words, line = el_sub_states(c), c.split(), []
        for w_, img in zip(words, imgs):
            if AL:  # measured word timing from the narration itself
                t0_ = VOFF + AL[k][0]; t1_ = VOFF + (AL[k + 1][0] if k + 1 < len(AL) else AL[k][1]); line.append((t0_, max(t1_, t0_ + 0.08), img))
            else:
                d = L * _wt(w_) / tot; line.append((t, t + d, img)); t += d
            k += 1
        out.append((line[0][0], line[-1][1], line))
    res = SubList(out)
    try:  # loudness envelope of the narration (30 per second) for the live waveform
        import wave as _wave
        wv = _wave.open(os.path.join(WORK, f"voice_{name}.wav")); sr = wv.getframerate()
        x = np.frombuffer(wv.readframes(wv.getnframes()), np.int16).astype(np.float32) / 32768
        hop = sr // 30; n = len(x) // hop
        env = np.sqrt((x[:n * hop].reshape(n, hop) ** 2).mean(1)); res.env = np.clip(env / (np.percentile(env, 95) + 1e-6), 0, 1.2)
    except Exception: pass
    return res

def draw_subs(f, subs, t):
    for t0, t1, line in subs:
        if t0 - 0.05 <= t < t1 + 0.12:
            img, wp = line[-1][2], 1.0
            for tw0, tw1, im in line:
                if t < tw1: img = im; wp = (t - tw0) / max(0.05, tw1 - tw0); break
            a = min(1.0, (t - t0 + 0.05) / 0.12, (t1 + 0.12 - t) / 0.12)
            pop = (1 + 0.05 * max(0, 1 - (t - t0 + 0.05) / 0.15)) * (1 + 0.012 * math.sin(min(1.0, max(0.0, wp)) * math.pi))
            x = (W - img.shape[1]) / 2; y = SUBY + img.shape[0] * 0 + 10 * (1 - min(1, (t - t0 + 0.05) / 0.12))
            y = min(y, H - 90 - img.shape[0])
            comp(f, img, x, y, max(0, a), pop, blur=True)
            if a > 0.95: shimmer(f, x + 4, y + 4, img.shape[1] - 8, img.shape[0] - 8, 30, t + 0.6, a)
            env = getattr(subs, "env", None)
            if env is not None and a > 0.3:  # live waveform from the narrator's actual loudness
                bx, by = int(x + 46), int(y + img.shape[0] - 26)
                for j in range(22):
                    idx = int((t - VOFF) * 30) - 11 + j
                    v = float(env[idx]) if 0 <= idx < len(env) else 0.0
                    hh = int(4 + 34 * v * (1 - abs(j - 10.5) / 13)); edge = 1 - abs(j - 10.5) / 11.5
                    col = (int(80 + 120 * edge), int(70 + 100 * edge), 255) if abs(j - 10.5) < 2 else (90, 90, int(170 + 80 * edge))
                    cv2.line(f, (bx + j * 9, by - hh // 2), (bx + j * 9, by + hh // 2), col, 4, cv2.LINE_AA)
            break

# ---------------- scenes ----------------
PINX, PINY = 540, 1545
FLY, INK0, INK1 = 0.9, 0.55, 1.55   # camera fly-in, red ink spread window (s)
_rng = np.random.default_rng(3)
_n = cv2.resize(_rng.random((H // 24, W // 24)).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
_n = cv2.GaussianBlur(_n, (0, 0), 30); _n = (_n - _n.min()) / (_n.max() - _n.min())
_gy, _gx = np.mgrid[0:H, 0:W].astype(np.float32)
INKFIELD = 0.72 * np.sqrt((_gx - PINX) ** 2 + (_gy - PINY) ** 2) / 1500.0 + 0.38 * _n  # spreads from the pin, ragged edge

HOOK_OPEN = not ED.get('intro', False)
def el_hook(text):
    """Big on-screen hook for the first seconds (editor 16 Dec 2026): wrapped, centred, glass box with red edge."""
    size, maxw = 62, 900; s0, c0 = surf(10, 10); font(c0, FB, size); words, lines, cur = text.split(), [], ''
    for w_ in words:
        t_ = (cur + ' ' + w_).strip()
        if cur and tw(c0, t_) > maxw: lines.append(cur); cur = w_
        else: cur = t_
    if cur: lines.append(cur)
    lh = int(size * 1.4); bw = int(max(tw(c0, l) for l in lines)) + 90; bh = lh * len(lines) + 60
    s, c = surf(bw + 8, bh + 8)
    rrect(c, 4, 4, bw, bh, 28); glass_fill(c, 0.82); c.set_source_rgb(*RED); c.set_line_width(5); c.stroke()
    font(c, FB, size); c.set_source_rgb(1, 1, 1)
    for k, l in enumerate(lines):
        c.move_to(4 + (bw - tw(c, l)) / 2, 4 + 30 + k * lh + lh * 0.5 + size * 0.36); show(c, l)
    return to_np(s)
HOOK_IMG = el_hook(ED['hook']) if (ED.get('hook') and HOOK_OPEN) else None  # editor 16 Dec 2026 (research report): no intro scene - open on story 1

def journey(a, b):
    """Camera hand-off a -> b, computed identically by both scenes so the cut is invisible.
    Returns (start zoom of b, end zoom of a, far). Zoom is kept high enough that the tilted view never leaves the drawn map;
    moves the flat map cannot hold (far) travel over the globe instead."""
    if a is None or b is None or a.get('global') or b.get('global'): return 0.68, None, False
    ppd = W / b['span']; ax = abs(a['lon'] - b['lon']) * ppd; ay = abs(merc(a['lat']) - merc(b['lat'])) * ppd
    far = ax > 1000 or ay > 1150
    s0 = max(0.68, 560.0 / max(1200.0 - ax, 200.0), 0.68 * b['span'] / a['span'])
    return min(s0, 1.6), s0 * a['span'] / b['span'], far

def far_jump(a, b): return journey(a, b)[2]

def locator_card(st):
    """Close-up locator map for the picture card ("pic": "map"): used when no related clip or photo exists."""
    mm, PP = render_map(st['lon'], st['lat'], max(4.0, st['span'] * 0.75), st['hi'])
    x, y = PP(st['lon'], st['lat']); cw, ch = 1152, 648
    x0 = int(min(max(x - cw / 2, 0), mm.shape[1] - cw)); y0 = int(min(max(y - ch / 2, 0), mm.shape[0] - ch))
    im = mm[y0:y0 + ch, x0:x0 + cw].copy(); px, py = int(x - x0), int(y - y0)
    for r_, a_ in ((90, 0.25), (55, 0.45)):
        ov = im.copy(); cv2.circle(ov, (px, py), r_, (60, 50, 230), 3, cv2.LINE_AA); cv2.addWeighted(ov, a_, im, 1 - a_, 0, im)
    cv2.circle(im, (px, py), 17, (255, 255, 255), 4, cv2.LINE_AA); cv2.circle(im, (px, py), 11, (45, 35, 225), -1, cv2.LINE_AA)
    return im

def scene_story(i, frames=None):
    st = STORIES[i]; n = int(DURS[str(i)] * FPS)
    T0 = 2.3 if (i == 0 and HOOK_OPEN) else 0.0  # first story starts with headline, card and pin already on screen
    dur = DURS[str(i)] + T0
    mapimg, P, plain = render_map(st['lon'], st['lat'], st['span'], st['hi'], with_plain=True)
    tx, ty = P(st['lon'], st['lat'])
    prev = STORIES[i - 1] if i > 0 else None
    plon, plat = (prev['lon'], prev['lat']) if prev else tuple(ED.get('intro_map', [38.5, 9.5])[:2])
    px_, py_ = P(plon, plat); dx, dy = px_ - tx, py_ - ty; dist = math.hypot(dx, dy)
    if dist < 160:  # same place as last story: still make a short camera move
        dx, dy = -260.0, 220.0; dist = math.hypot(dx, dy)
    S0 = journey(prev if prev else {'lon': plon, 'lat': plat, 'span': ED.get('intro_map', [0, 0, 34])[2]}, st)[0]  # start zoom (matches the previous end)
    FAR = far_jump(prev, st)  # long jump: travel over the globe (same rule on both sides of the cut)
    NXT = STORIES[i + 1] if i + 1 < len(STORIES) else None
    NFAR = far_jump(st, NXT)  # next story is far: zoom out onto the globe before the cut
    SEND = None if (NXT is None or NFAR or NXT.get('global') or st.get('global')) else journey(st, NXT)[1]  # end framing = next scene's first framing
    RG = lambda span: (W / span) * (180 / math.pi) * 0.68  # globe radius showing the same scale as the map at zoom 0.68
    if FAR: dx, dy = 0.0, 0.0
    # (no clamp: journey() keeps the zoom high enough for the whole move, far moves use the globe)
    nxt = STORIES[i + 1]['tag'] if i + 1 < len(STORIES) else "ማጠቃለያ"
    E = dict(top=el_topbar(i, st['tag']), topn=el_topbar(i, nxt, True))
    s1 = fit_size(st['l1'], 78, 960); s2 = fit_size(st['l2'], 78, 960); sz = min(s1, s2)
    L1 = el_line(st['l1'], sz); L2 = el_line(st['l2'], sz, box=True)
    CLIP = None
    if st.get('video_path'):  # news video clip (free licence or editor's own), plays muted in the card
        import photos; CLIP = photos.load_clip(st['video_path'])
        E['pframe'] = el_picframe(st.get('video_credit', st['cap'])); PIC = None
    elif st.get('photo_path'):  # real news picture (free licence, credited on the card)
        import photos; PIC = photos.to_card(st['photo_path']); E['pframe'] = el_picframe(st.get('photo_credit', st['cap']))
    elif st.get('pic') == 'map': E['pframe'] = el_picframe(st['cap']); PIC = locator_card(st)
    else: E['pframe'] = el_picframe(st['cap']); PIC = pics.render_pic(st.get('pic', 'debt'))
    QC = el_quote(st['quote']) if st.get('quote') else None
    CO = f"{abs(st['lat']):.2f}°{'N' if st['lat'] >= 0 else 'S'} {abs(st['lon']):.2f}°{'E' if st['lon'] >= 0 else 'W'}"
    E['src'] = el_source(st); E['loc'] = el_loc(st['loc'][0], (st['loc'][1] + " · " if len(st['loc']) > 1 and st['loc'][1] else "") + CO)

    FL = draw_flag(str(st.get('flag', (st.get('hi') or [''])[0])))
    NSZ = 170
    if st['num']:
        E['cap'] = el_caption(st['num'][3]); v = st['num'][1]
        s_, c_ = surf(348, 208); rrect(c_, 4, 4, 340, 200, 26); glass_fill(c_, 0.5); c_.set_source_rgba(1, 1, 1, 0.3); c_.set_line_width(2); c_.stroke(); E['nbox'] = to_np(s_)
        ft = f"{st['num'][0]}{v:.1f}{st['num'][2]}" if isinstance(v, float) else f"{st['num'][0]}{v:,}{st['num'][2]}"
        NSZ = fit_size(ft, 110, 290)
    T_HEAD, T_PIN, T_CARD, T_NUM, T_SRC = 0.55, 1.0, 1.15, 1.45, 2.1
    SUBS = make_subs(str(i), st.get('narration', ''))
    LINK = st.get('link'); P2 = P(LINK[0], LINK[1]) if LINK else None
    if LINK and len(LINK) > 2: E['loc2'] = el_loc(str(LINK[2]), str(LINK[3]) if len(LINK) > 3 else "")
    PEOPLE = [el_person(pp) for pp in st.get('people', [])[:4]]

    GLOBAL = bool(st.get('global'))
    def base(t):
        if GLOBAL:
            gp = ease_io(t / FLY); R = 380 + 120 * gp + 12 * t / dur
            return globe_frame(st['lon'] - 40 * (1 - gp) + 2.5 * t / dur, st['lat'], R, PINX, PINY - 260, st['hi'], prog(t, INK0, INK1 - INK0))
        fp = ease_io(max(0.0, t - FLY + 0.2) / 0.9) if FAR else ease_io(t / FLY)
        if FAR and t < FLY + 0.3:
            gp = ease_io(min(t / FLY, 1)); Rg = (RG(prev['span']) * (1 - gp) + RG(st['span']) * gp) * (0.5 + 0.5 * gp) * (1 - 0.5 * math.sin(math.pi * gp))
            g = globe_frame(plon + (st['lon'] - plon) * gp, plat + (st['lat'] - plat) * gp, Rg, PINX, PINY, st['hi'], gp)
            if t < FLY - 0.2: return g
        cx, cy = tx + dx * (1 - fp) + 14 * math.sin(t * 0.35), ty + dy * (1 - fp) + 9 * math.sin(t * 0.27 + 1)  # never fully still
        sc = S0 + (1.0 - S0) * fp + 0.07 * (t / dur)
        if SEND is not None:  # last 0.6 s: pull back to the framing the next story starts from (no cut to black)
            e2 = ease_io(min(max((t - (dur - 0.6)) / 0.6, 0), 1)); sc = sc * (1 - e2) + SEND * e2
        if NFAR and t > dur - 0.7:  # leave on the globe, where the next story's journey starts
            gq = ease_io((t - (dur - 0.7)) / 0.7)
            g2 = globe_frame(st['lon'], st['lat'], RG(st['span']) * 1.57 * (1 - 0.68 * gq), PINX, PINY, st['hi'], 1 - gq)
            return cv2.addWeighted(base_map(t, cx, cy, sc), 1 - gq, g2, gq, 0)
        if FAR and t < FLY + 0.3:
            m_ = base_map(t, cx, cy, sc); a_ = min(max((t - FLY + 0.2) / 0.5, 0), 1)
            return cv2.addWeighted(g, 1 - a_, m_, a_, 0)
        return base_map(t, cx, cy, sc)
    def base_map(t, cx, cy, sc):
        e3 = ease_io(min(max((t - (dur - 0.6)) / 0.5, 0), 1))
        if e3 > 0 and t >= INK1:  # red highlight fades during the pull-back: the next map starts plain, so the cut is invisible
            return cv2.addWeighted(camera(mapimg, cx, cy, sc, PINX, PINY), 1 - e3, camera(plain, cx, cy, sc, PINX, PINY), e3, 0)
        if t >= INK1: return camera(mapimg, cx, cy, sc, PINX, PINY)
        a = camera(plain, cx, cy, sc, PINX, PINY)
        if t <= INK0: return a
        b = camera(mapimg, cx, cy, sc, PINX, PINY)
        thr = ease_io((t - INK0) / (INK1 - INK0)) * 1.15
        m = np.clip((thr - INKFIELD) / 0.05, 0, 1)
        diff = cv2.absdiff(a, b).max(axis=2) > 12  # rim only where the country is
        edge = np.clip(1 - np.abs(thr - INKFIELD) / 0.035, 0, 1) * diff
        m3 = cv2.merge([m, m, m])
        out = a.astype(np.float32) * (1 - m3) + b.astype(np.float32) * m3
        out[..., 2] += edge * 70; out[..., :2] *= (1 - 0.25 * edge[..., None])  # glowing red rim on the ink front
        return np.clip(out, 0, 255).astype(np.uint8)

    def frame(k):
        t = k / FPS + T0
        if t < FLY:  # motion blur while the camera flies
            sp = 1.0 - abs(2 * t / FLY - 1)  # fastest mid-flight
            if sp > 0.15:
                d = 0.022 * sp
                f = cv2.addWeighted(cv2.addWeighted(base(t - d), 0.5, base(t + d), 0.5, 0), 0.6, base(t), 0.4, 0)
            else: f = base(t)
        else: f = base(t)
        if not GLOBAL: f = map_fx(f, t, PINX, PINY)
        ex = prog(t, dur - 0.5, 0.5); K = 1 - ex  # exit: everything fades, map dims, next story flies in
        # top bar
        sw = prog(t, dur - 1.4, 0.3)
        comp(f, E['top'], 0, 110, 1 - sw, blur=True); comp(f, E['topn'], 0, 110, sw)
        tend = type_line(f, L1, (W - L1[0].shape[1]) / 2, 200, t, T_HEAD, K)  # headline centred over the picture
        type_line(f, L2, (W - L2[0].shape[1]) / 2, 300, t, tend + 0.05, K)
        op, sc = pop_in(t, T_CARD)
        if op > 0:
            if PEOPLE:  # people replace the picture: square name cards with status badges
                for j, el in enumerate(PEOPLE[:2 if st['num'] else 4]):
                    po, ps = pop_in(t, T_CARD + 0.15 * j, 0.4); comp(f, el, 50 + j * 250, CY + 40 + 5 * math.sin(t * 2 + j), po * K, ps)
            elif QC is not None:  # post card fills the picture slot (left of the number box when there is one)
                qh, qw = QC.shape[:2]; qs = min(1.55, (CW if not st['num'] else CW - 360) / qw); qcx = W / 2 if not st['num'] else CX + (CW - 350) / 2
                comp(f, QC, qcx - qw / 2, CY + (CH + 46 - qh) / 2, op * K, sc * qs)
            else:
                yo = 240 * (1 - op) ** 2  # rises up out of the map
                comp(f, E['pframe'], CX, CY + yo, op * K, sc, blur=True)
                REAL = CLIP is not None or bool(st.get('photo_path'))
                if sc > 0.98 and not REAL: shimmer(f, CX + 4, CY + 4, CW + 4, CH + 50, 18, t, op * K)
                bob = 0.0 if REAL else 6 * math.sin(t * 2.1)  # real footage stays still: it is the news
                if CLIP: pf = np.dstack([cv2.resize(CLIP[int((t - T_CARD) * 15) % len(CLIP)], (CW, CH), interpolation=cv2.INTER_LINEAR), np.full((CH, CW), 255, np.uint8)])
                else: pf = pic_frame(PIC, t, dur)
                comp(f, pf, CX + 6 + (1 - sc) * CW / 2, CY + 6 + yo + bob + (1 - sc) * (CH + 46) / 2, op * K, sc)
        if st['num'] and t > T_NUM:
            pre, val, suf, _ = st['num']; p = prog(t, T_NUM, 1.0)
            txt = f"{pre}{val * p:.1f}{suf}" if isinstance(val, float) else f"{pre}{int(round(val * p)):,}{suf}"
            o2, s2_ = pop_in(t, T_NUM, 0.4)
            comp(f, E['nbox'], W - 56 - 340, CY - 10, o2 * K, s2_, blur=True); comp(f, el_number(txt, NSZ), W - 56 - 322, CY + 4, o2 * K, s2_); comp(f, E['cap'], W - 56 - 316, CY + 140, prog(t, T_NUM + 0.3, 0.4) * K)
        p = prog(t, T_PIN, 0.5)
        if GLOBAL:  # many pins dropping across continents
            gp_ = ease_io(min(t, FLY) / FLY); R_ = 380 + 120 * gp_ + 12 * t / dur; glon_ = st['lon'] - 40 * (1 - gp_) + 2.5 * t / dur
            for j, q in enumerate(st.get('pins', [])):
                x, y, vis = globe_xy(q[0], q[1], glon_, st['lat'], R_, PINX, PINY - 260); pj = prog(t, T_PIN + 0.12 * j, 0.35)
                if pj > 0 and vis > 0.05: pin(f, float(x), float(y) - 40 * (1 - pj), t + j * 0.4, pj * K)
        if LINK and p > 0 and not GLOBAL:
            x2, y2 = proj(*P2); lp_ = prog(t, T_PIN + 0.2, 0.8)
            link_arc(f, PINX, PINY, x2, y2, lp_ * K); pin(f, x2, y2, t + 0.5, prog(t, T_PIN + 0.9, 0.4) * K)
            if E.get('loc2') is not None and lp_ >= 1: comp(f, E['loc2'], x2 + 28, y2 - 40, prog(t, T_PIN + 1.0, 0.3) * K)
        if p > 0 and GLOBAL: pin(f, PINX, PINY - 260, t, p * K)
        elif p > 0:
            pin(f, PINX, PINY, t, p * K)
            lh, lw = E['loc'].shape[:2]; ly = SUBY - 22 - lh; lx = int(min(max((W - lw) / 2 + 70, 24 + 140), W - 24 - lw))  # free band above the subtitles
            ov = f.copy(); cv2.line(ov, (PINX, ly + lh), (PINX, PINY - 16), (255, 255, 255), 2, cv2.LINE_AA)  # leader to the pin (behind the subtitles)
            cv2.addWeighted(ov, 0.6 * p * K, f, 1 - 0.6 * p * K, 0, f)
            if FL is not None:
                fo, fs = pop_in(t, T_PIN + 0.15, 0.4); comp(f, wave_flag(FL, t), lx - 140, ly + (lh - 96) // 2, fo * K, fs)
            lo, ls = pop_in(t, T_PIN, 0.4); comp(f, E['loc'], lx, ly, lo * K, ls, blur=True)
        so, ss = pop_in(t, T_SRC, 0.45); SRCY = CY + CH + 46 + 26; comp(f, E['src'], CX + 2, SRCY, so * K, ss, blur=True)
        if so > 0.9: shimmer(f, CX + 6, SRCY + 4, CW, E['src'].shape[0] - 10, 18, t + 1.3, so * K)
        if not GLOBAL and QC is None and not PEOPLE:  # thin red connector: picture card -> place label -> pin
            y1 = SRCY + E['src'].shape[0] - 4; y2 = SUBY - 22 - E['loc'].shape[0]; lp2 = prog(t, T_SRC + 0.2, 0.5)
            if y2 > y1 and lp2 > 0:
                ov = f.copy(); cv2.line(ov, (W // 2, y1), (W // 2, int(y1 + (y2 - y1) * lp2)), (60, 50, 225), 2, cv2.LINE_AA)
                cv2.addWeighted(ov, 0.75 * K, f, 1 - 0.75 * K, 0, f)

        # editor 17 Dec 2026: continuous map journey - no dip/sweep between stories; the camera itself carries the cut
        if i == 0 and HOOK_IMG is not None and t - T0 < 3.0:  # hook line over the first 3 seconds
            a = min(1.0, (3.0 - (t - T0)) / 0.4)
            comp(f, HOOK_IMG, (W - HOOK_IMG.shape[1]) / 2, 1290, a)
        else:
            draw_subs(f, SUBS, t - T0)
        return f
    return frame, n

def scene_intro():
    dur = DURS['intro']; n = int(dur * FPS); SUBS = make_subs('intro', ED['narration']['intro'])
    IM = ED.get('intro_map', [38.5, 9.5, 34, ['231']])
    E = dict(date=None)
    s, c = surf(W, 50); font(c, FM, 28); c.set_source_rgba(1, 1, 1, 0.7)
    txt = ED["date_long"]; spaced(c, (W - spaced_w(c, txt, 5)) / 2, 36, txt, 5); E['date'] = to_np(s)
    E['l1'] = el_text(ED["intro_l1"], 150)
    s, c = surf(W, 60); font(c, FM, 26); c.set_source_rgb(*RED); bt = "AFRICA MEDIA GROUP"; spaced(c, (W - spaced_w(c, bt, 6)) / 2, 40, bt, 6); E['brand'] = to_np(s); E['l2'] = el_text(ED["intro_l2"], 150, box=True, padx=20)
    s, c = surf(W, 50); font(c, FM, 24); c.set_source_rgba(1, 1, 1, 0.6)
    txt = f"{len(STORIES)} ዜናዎች · {ED.get('region_label', 'ከኢትዮጵያ')}"; spaced(c, (W - spaced_w(c, txt, 5)) / 2, 34, txt, 5); E['sub'] = to_np(s)
    HAND = None
    s0_ = STORIES[0]
    if not s0_.get('global'):  # story 1's first frame, for a seamless hand-off
        mi, Pm, pl = render_map(s0_['lon'], s0_['lat'], s0_['span'], s0_['hi'], with_plain=True); tx0, ty0 = Pm(s0_['lon'], s0_['lat'])
        ix, iy = Pm(IM[0], IM[1]); dx0, dy0 = ix - tx0, iy - ty0
        if math.hypot(dx0, dy0) < 160: dx0, dy0 = -260.0, 220.0
        sc0 = journey({'lon': IM[0], 'lat': IM[1], 'span': IM[2]}, s0_)[0]
        HAND = map_fx(camera(pl, tx0 + dx0 + 14 * math.sin(0), ty0 + dy0 + 9 * math.sin(1), sc0, PINX, PINY), 0.0, PINX, PINY)
    GPTS = sorted({(st['lon'], st['lat']) for st in STORIES} | {tuple(q[:2]) for st in STORIES for q in st.get('pins', [])})
    def frame(k):
        t = k / FPS; K = 1 - prog(t, dur - 0.55, 0.3); e = ease_io(t / dur)
        ta = t + 1.5  # editor 16 Dec 2026: no black opening - title card is complete from the first frame (also the cover)
        glon = IM[0] - 75 * (1 - e); R = 430 + 140 * e; glat = IM[1] + 4; gcy = 1260
        q = ease_io(min(max((t - (dur - 0.9)) / 0.9, 0), 1))  # last 0.9 s: dive into Ethiopia, where story 1's camera starts
        if q > 0:
            R = R * (1 - q) + (W / STORIES[0]['span']) * (180 / math.pi) * 0.68 * q; glon = glon * (1 - q) + IM[0] * q
            glat = glat * (1 - q) + IM[1] * q; gcy = gcy * (1 - q) + PINY * q
        f = globe_frame(glon, glat, R, 540, gcy, ['231'], 0.9)
        hx = (t - (dur - 0.45)) / 0.45
        if HAND is not None and hx > 0: f = cv2.addWeighted(f, 1 - ease_io(min(hx, 1)), HAND, ease_io(min(hx, 1)), 0)
        for j, (lo, la) in enumerate(GPTS):
            x, y, vis = globe_xy(lo, la, glon, glat, R, 540, gcy)
            p = prog(t, 0.6 + j * 0.22, 0.3)
            if p > 0 and vis > 0.05: pin(f, float(x), float(y), t + j * 0.3, p * K * min(1, float(vis) * 3))
        p = prog(ta, 0.05, 0.4); comp(f, E['brand'], 0, 180 + 20 * (1 - p), p * K)
        p = prog(ta, 0.1, 0.4); comp(f, E['date'], 0, 250 + 20 * (1 - p), p * K)
        p = prog(ta, 0.3, 0.45); el = E['l1']; comp(f, el, (W - el.shape[1]) / 2, 320 + 30 * (1 - p), p * K)
        p = prog(ta, 0.6, 0.45); el = E['l2']
        if p > 0: wv = max(1, int(el.shape[1] * p)); comp(f, el[:, :wv], (W - el.shape[1]) / 2, 520, K)
        p = prog(ta, 1.0, 0.4); comp(f, E['sub'], 0, 740, p * K)
        draw_subs(f, SUBS, t)
        return f
    return frame, n

def el_follow(done):
    w, h = 760, 140
    s, c = surf(w + 8, h + 8)
    rrect(c, 4, 4, w, h, 24); c.set_source_rgba(0.09, 0.08, 0.08, 0.95); c.fill_preserve(); c.set_source_rgba(1, 1, 1, 0.14); c.set_line_width(2); c.stroke()
    c.arc(78, 74, 44, 0, 2 * math.pi); c.set_source_rgb(*RED); c.fill()
    c.set_source_rgb(1, 1, 1); c.move_to(54, 92); c.line_to(72, 56); c.line_to(82, 72); c.line_to(89, 64); c.line_to(103, 92); c.close_path(); c.fill()
    font(c, FB, 34); c.set_source_rgb(1, 1, 1); c.move_to(140, 66); show(c, "Africa Media Group")
    font(c, FS, 26); c.set_source_rgba(1, 1, 1, 0.6); c.move_to(140, 106); show(c, "ዜና በየቀኑ · ጠዋትና ምሽት")
    bw, bh, bx, by = 200, 64, w - 214, 42
    rrect(c, bx, by, bw, bh, 12)
    if done: c.set_source_rgba(1, 1, 1, 0.16)
    else: c.set_source_rgb(0.99, 0.17, 0.33)
    c.fill()
    lab = "Following" if done else "Follow"; font(c, FB, 28); c.set_source_rgb(1, 1, 1)
    c.move_to(bx + (bw - tw(c, lab)) / 2, by + 43); show(c, lab)
    return to_np(s)

def scene_outro():
    dur = DURS['outro']; n = int(dur * FPS); SUBS = make_subs('outro', ED['narration']['outro'])
    IM = ED.get('intro_map', [38.5, 9.5, 34, ['231']])
    mapimg, P = render_map(*IM, dim=True); tx, ty = P(IM[0], IM[1])
    E = {}
    op = [x.strip() for x in ED['narration']['outro'].split('።') if x.strip()]  # e.g. "ከአፍሪካ ሚዲያ ግሩፕ። መልካም ግዜ።"
    OL1, OL2 = (op[0] + '።', ' '.join(op[1:]) + '።') if len(op) > 1 else ('', (op[0] + '።') if op else '')
    E['l1'] = el_text(OL1, 96) if OL1 else None
    s, c = surf(W, 60); font(c, FB, 44); c.set_source_rgb(1, 1, 1); bt = "Africa Media Group"; c.move_to((W - tw(c, bt)) / 2, 44); show(c, bt); E['brand'] = to_np(s); E['l2'] = el_text(OL2, 96, box=True, padx=18)
    s, c = surf(W, 280); font(c, FM, 26)
    rows = ["ምንጮች"] + ED["source_rows"] + [ED["date_long"]]
    for j, r in enumerate(rows):
        c.set_source_rgba(1, 1, 1, 0.45 if j in (0, len(rows) - 1) else 0.85); spaced(c, (W - spaced_w(c, r, 4)) / 2, 38 + j * 52, r, 4)
    E['src'] = to_np(s)
    E['follow'] = el_follow(False); E['following'] = el_follow(True)
    s, c = surf(W, 50); font(c, FM, 24); c.set_source_rgba(1, 1, 1, 0.7)
    dtxt = ED.get('disclosure', "ትረካው በኤአይ ድምፅ የተነበበ · በአርታኢ የተረጋገጠ")
    spaced(c, (W - spaced_w(c, dtxt, 3)) / 2, 34, dtxt, 3); E['disc'] = to_np(s)
    def frame(k):
        t = k / FPS; s = 0.8 + 0.3 * ease_io(t / dur)
        f = camera(mapimg, tx, ty, s, 540, 1250)
        f = (f.astype(np.float32) * 0.42).astype(np.uint8); f = map_fx(f, t, 540, 1250)
        p = prog(t, 0.15, 0.45); el = E['l1']
        if el is not None: comp(f, el, (W - el.shape[1]) / 2, 620 + 30 * (1 - p), p)
        p = prog(t, 0.5, 0.45); el = E['l2']
        if p > 0: wv = max(1, int(el.shape[1] * p)); comp(f, el[:, :wv], (W - el.shape[1]) / 2, 750)
        p = prog(t, 0.8, 0.5); comp(f, E['brand'], 0, 500 + 20 * (1 - p), p)
        p = prog(t, 1.0, 0.5); comp(f, E['src'], 0, 960 + 20 * (1 - p), p)
        p = prog(t, 1.2, 0.5); comp(f, E['disc'], 0, 1250 + 10 * (1 - p), p)
        fo, fs = pop_in(t, 1.5, 0.45); TAP = 2.5
        if fo > 0:
            el = E['follow'] if t < TAP else E['following']
            comp(f, el, (W - el.shape[1]) / 2, 1330, fo, fs if t < TAP else 1 + 0.06 * (1 - prog(t, TAP, 0.25)))
            if TAP - 0.1 < t < TAP + 0.5:  # tap ripple on the button
                q = (t - TAP + 0.1) / 0.6; ov = f.copy()
                cv2.circle(ov, (W // 2 + 255, 1330 + 70), int(20 + 70 * q), (255, 255, 255), -1, cv2.LINE_AA)
                cv2.addWeighted(ov, 0.35 * (1 - q), f, 1 - 0.35 * (1 - q), 0, f)
        a = min(1, t / 0.2)  # no fade-out: the video ends on the outro card, not black (editor, 17 Dec 2026)
        if a < 1: f = (f.astype(np.float32) * max(a, 0)).astype(np.uint8)
        return f  # no subtitles after the news (editor, 16 Dec 2026)
    return frame, n

def get_scene(name):
    if name == 'intro': return scene_intro()
    if name == 'outro': return scene_outro()
    return scene_story(int(name))

if __name__ == '__main__':
    mode, name = sys.argv[1], sys.argv[2]
    fr, n = get_scene(name)
    if mode == 'still':
        for ts in sys.argv[3:]:
            k = int(float(ts) * FPS); cv2.imwrite(os.path.join(WORK, f'still_{name}_{ts}.jpg'), fr(k), [cv2.IMWRITE_JPEG_QUALITY, 90])
    else:
        os.makedirs(os.path.join(WORK, 'scenes'), exist_ok=True); out = os.path.join(WORK, 'scenes', f'{name}.mp4'); tmp = out + '.tmp.mp4'
        p = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                              '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-pix_fmt', 'yuv420p', '-g', '60', tmp], stdin=subprocess.PIPE)
        for k in range(n): p.stdin.write(fr(k).tobytes())
        p.stdin.close()
        if p.wait() == 0: os.replace(tmp, out)
