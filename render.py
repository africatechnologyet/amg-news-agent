import sys, os, math, pickle, subprocess, json
import numpy as np, cv2, cairocffi as cairo, json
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

def comp(dst, el, x, y, op=1.0, scale=1.0):
    if op <= 0.003: return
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
def render_map(lon0, lat0, span, hi, dim=False):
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
    bc.set_source_rgba(1, 1, 1, 0.16); bc.set_line_width(1.8); bc.stroke()
    bl = to_np(bs).astype(np.float32); ba = bl[..., 3:4] / 255
    out = out * (1 - ba) + bl[..., :3]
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
    lg = cairo.LinearGradient(0, MAPT - 900, 0, MAPT + 700)
    lg.add_color_stop_rgb(0, 0.86, 0.14, 0.17); lg.add_color_stop_rgb(1, 0.55, 0.06, 0.09)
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
    out = out * (1 - ta) + tl[..., :3]
    out = np.clip(out, 0, 255).astype(np.uint8)
    if dim: out = (out.astype(np.float32) * 0.8).astype(np.uint8)
    return np.ascontiguousarray(out), P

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

def pin(frame, x, y, t, strength=1.0):
    x, y = int(x), int(y)
    ov = frame.copy()
    for k in range(3):
        ph = ((t * 0.7 + k / 3) % 1.0)
        r = int(18 + ph * 95); a = (1 - ph)
        cv2.circle(ov, (x, y), r, (90, 90, 255), 2, cv2.LINE_AA)
        cv2.addWeighted(ov, 0.55 * a * strength, frame, 1 - 0.55 * a * strength, 0, frame); ov = frame.copy()
    cv2.circle(frame, (x, y), 15, (255, 255, 255), 3, cv2.LINE_AA)
    cv2.circle(frame, (x, y), 9, (45, 35, 225), -1, cv2.LINE_AA)

# ---------------- elements ----------------
def el_topbar(idx, label, nxt=False):
    s, c = surf(W, 70)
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

def el_picframe(cap):
    w, h = 560, 315 + 46
    s, c = surf(w + 12, h + 12)
    rrect(c, 4, 4, w + 4, h + 4, 14); c.set_source_rgb(0.10, 0.088, 0.088); c.fill_preserve()
    c.set_source_rgba(1, 1, 1, 0.16); c.set_line_width(2); c.stroke()
    font(c, FM, 18); c.set_source_rgba(1, 1, 1, 0.8); spaced(c, 22, h - 8, cap, 2)
    c.set_source_rgb(*RED); c.rectangle(w - 70, h - 22, 56, 6); c.fill()
    return to_np(s)

def pic_frame(big, t, dur):
    z = 1.0 + 0.08 * min(1, t / dur); cw, ch = int(672 / z), int(378 / z)
    x0 = int((672 - cw) * 0.5 + 10 * math.sin(t * 0.3)); y0 = (378 - ch) // 2
    crop = big[y0:y0 + ch, x0:x0 + cw]
    img = cv2.resize(crop, (560, 315), interpolation=cv2.INTER_AREA)
    return np.dstack([img, np.full((315, 560), 255, np.uint8)])

def el_iconcard(kind, cap):
    w, h = 330, 300
    s, c = surf(w + 20, h + 20)
    rrect(c, 4, 4, w, h, 14); c.set_source_rgb(0.10, 0.088, 0.088); c.fill_preserve()
    c.set_source_rgba(1, 1, 1, 0.12); c.set_line_width(2); c.stroke()
    draw_icon(c, kind, 4 + w / 2, 4 + 125)
    c.set_source_rgba(1, 1, 1, 0.08); c.rectangle(4, h - 44, w, 1.5); c.fill()
    font(c, FM, 18); c.set_source_rgba(1, 1, 1, 0.75); spaced(c, 22, h - 14, cap, 2)
    return to_np(s)

def el_number(txt, size=170):
    return el_text(txt, size, FB, padx=4, h=int(size * 1.05))

def el_caption(txt):
    s, c = surf(560, 40); font(c, FM, 22)
    c.set_source_rgb(*RED); c.rectangle(0, 12, 22, 14); c.fill()
    c.set_source_rgba(1, 1, 1, 0.7); spaced(c, 34, 28, txt, 3)
    return to_np(s)

def el_source(st):
    w = 820; pad = 30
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
    rrect(c, 4, 4, w, h, 14); c.set_source_rgb(0.085, 0.075, 0.075); c.fill_preserve()
    c.set_source_rgba(1, 1, 1, 0.12); c.set_line_width(2); c.stroke()
    c.save(); rrect(c, 4, 4, w, 66, 14); c.clip(); c.set_source_rgb(0.03, 0.025, 0.025); c.rectangle(4, 4, w, 66); c.fill(); c.restore()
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
    w = int(max(w1, w2) + 36); h = 78
    s, c = surf(w + 6, h + 6)
    rrect(c, 3, 3, w, h, 6); c.set_source_rgba(0.06, 0.05, 0.05, 0.92); c.fill_preserve()
    c.set_source_rgba(1, 1, 1, 0.2); c.set_line_width(1.5); c.stroke()
    font(c, FM, 26); c.set_source_rgb(1, 1, 1); spaced(c, 21, 37, title, 4)
    font(c, FM, 17); c.set_source_rgba(1, 1, 1, 0.6); spaced(c, 21, 64, sub, 3)
    return to_np(s)

# ---------------- scenes ----------------
PINX, PINY = 540, 1470

def scene_story(i, frames=None):
    st = STORIES[i]; dur = DURS[str(i)]; n = int(dur * FPS)
    mapimg, P = render_map(st['lon'], st['lat'], st['span'], st['hi'])
    tx, ty = P(st['lon'], st['lat'])
    nxt = STORIES[i + 1]['tag'] if i + 1 < len(STORIES) else "WRAP"
    E = dict(top=el_topbar(i, st['tag']), topn=el_topbar(i, nxt, True))
    s1 = fit_size(st['l1'], 78, 960); s2 = fit_size(st['l2'], 78, 960); sz = min(s1, s2)
    E['l1'] = el_text(st['l1'], sz); E['l2'] = el_text(st['l2'], sz, box=True)
    E['pframe'] = el_picframe(st['cap']); PIC = pics.render_pic(st.get('pic', 'debt')); QC = el_quote(st['quote']) if st.get('quote') else None; E['src'] = el_source(st); E['loc'] = el_loc(*st['loc'])
    NSZ = 170
    if st['num']:
        E['cap'] = el_caption(st['num'][3]); v = st['num'][1]
        ft = f"{st['num'][0]}{v:.1f}{st['num'][2]}" if isinstance(v, float) else f"{st['num'][0]}{v:,}{st['num'][2]}"
        NSZ = fit_size(ft, 150, 400)
    def frame(k):
        t = k / FPS
        zp = prog(t, 0, 1.3); s = 0.5 + 0.5 * zp + 0.05 * (t / dur)
        f = camera(mapimg, tx, ty, s, PINX, PINY)
        # top bar
        sw = prog(t, dur - 1.4, 0.3)
        comp(f, E['top'], 0, 110, 1 - sw); comp(f, E['topn'], 0, 110, sw)
        p = prog(t, 0.15, 0.4); comp(f, E['l1'], 48, 200 + 30 * (1 - p), p)
        p = prog(t, 0.45, 0.4)
        if p > 0:
            el = E['l2']; wv = max(1, int(el.shape[1] * p)); comp(f, el[:, :wv], 48, 300)
        p = prog(t, 0.9, 0.45)
        if p > 0:
            sc = 0.88 + 0.12 * p
            if QC is not None: comp(f, QC, 50, 432, p, sc)
            else:
                comp(f, E['pframe'], 50, 432, p, sc)
                pf = pic_frame(PIC, t, dur); comp(f, pf, 56 + (1 - sc) * 280, 438 + (1 - sc) * 180, p, sc)
        if st['num']:
            pre, val, suf, _ = st['num']; p = prog(t, 1.2, 1.0)
            if t > 1.2:
                txt = f"{pre}{val * p:.1f}{suf}" if isinstance(val, float) else f"{pre}{int(round(val * p)):,}{suf}"
                comp(f, el_number(txt, NSZ), 640, 470, min(1, (t - 1.2) / 0.3)); comp(f, E['cap'], 646, 640, prog(t, 1.5, 0.4))
        p = prog(t, 1.25, 0.5)
        if p > 0:
            pin(f, PINX, PINY, t, p)
            lh = E['loc'].shape[0]; ly = PINY - 115 - lh
            ov = f.copy(); cv2.line(ov, (PINX, ly + lh), (PINX, PINY - 16), (255, 255, 255), 3, cv2.LINE_AA)
            cv2.addWeighted(ov, 0.8 * p, f, 1 - 0.8 * p, 0, f)
            comp(f, E['loc'], PINX - 40, ly + 20 * (1 - p), p)
        p = prog(t, 2.0, 0.5); comp(f, E['src'], 56, 836 + 50 * (1 - p), p)
        # fade in/out
        a = min(1, t / 0.2, (dur - t) / 0.15)
        if a < 1: f = (f.astype(np.float32) * max(a, 0)).astype(np.uint8)
        return f
    return frame, n

def scene_intro():
    dur = DURS['intro']; n = int(dur * FPS)
    IM = ED.get('intro_map', [38.5, 9.5, 34, ['231']])
    mapimg, P = render_map(*IM)
    tx, ty = P(IM[0], IM[1])
    E = dict(date=None)
    s, c = surf(W, 50); font(c, FM, 28); c.set_source_rgba(1, 1, 1, 0.7)
    txt = ED["date_long"]; spaced(c, (W - spaced_w(c, txt, 5)) / 2, 36, txt, 5); E['date'] = to_np(s)
    E['l1'] = el_text(ED["intro_l1"], 150)
    s, c = surf(W, 60); font(c, FM, 26); c.set_source_rgb(*RED); bt = "AFRICA MEDIA GROUP"; spaced(c, (W - spaced_w(c, bt, 6)) / 2, 40, bt, 6); E['brand'] = to_np(s); E['l2'] = el_text(ED["intro_l2"], 150, box=True, padx=20)
    s, c = surf(W, 50); font(c, FM, 24); c.set_source_rgba(1, 1, 1, 0.6)
    txt = f"{len(STORIES)} ዜናዎች · {ED.get('region_label', 'ከኢትዮጵያ')}"; spaced(c, (W - spaced_w(c, txt, 5)) / 2, 34, txt, 5); E['sub'] = to_np(s)
    pts = [P(*q) for q in sorted({(st['lon'], st['lat']) for st in STORIES})]
    def frame(k):
        t = k / FPS; s = 0.92 + 0.08 * (t / dur); px, py = 540, 1250
        f = camera(mapimg, tx, ty, s, px, py)
        for j, (x, y) in enumerate(pts):
            p = prog(t, 0.6 + j * 0.22, 0.3)
            if p > 0: pin(f, *proj(x, y), t + j * 0.3, p)
        p = prog(t, 0.05, 0.4); comp(f, E['brand'], 0, 180 + 20 * (1 - p), p)
        p = prog(t, 0.1, 0.4); comp(f, E['date'], 0, 250 + 20 * (1 - p), p)
        p = prog(t, 0.3, 0.45); el = E['l1']; comp(f, el, (W - el.shape[1]) / 2, 320 + 30 * (1 - p), p)
        p = prog(t, 0.6, 0.45); el = E['l2']
        if p > 0: wv = max(1, int(el.shape[1] * p)); comp(f, el[:, :wv], (W - el.shape[1]) / 2, 520)
        p = prog(t, 1.0, 0.4); comp(f, E['sub'], 0, 740, p)
        a = min(1, t / 0.25, (dur - t) / 0.15)
        if a < 1: f = (f.astype(np.float32) * max(a, 0)).astype(np.uint8)
        return f
    return frame, n

def scene_outro():
    dur = DURS['outro']; n = int(dur * FPS)
    IM = ED.get('intro_map', [38.5, 9.5, 34, ['231']])
    mapimg, P = render_map(*IM, dim=True); tx, ty = P(IM[0], IM[1])
    E = {}
    E['l1'] = el_text("ለዛሬ ይኸው ነው።", 96)
    s, c = surf(W, 60); font(c, FB, 44); c.set_source_rgb(1, 1, 1); bt = "Africa Media Group"; c.move_to((W - tw(c, bt)) / 2, 44); show(c, bt); E['brand'] = to_np(s); E['l2'] = el_text("ነገ እንገናኝ።", 96, box=True, padx=18)
    s, c = surf(W, 280); font(c, FM, 26)
    rows = ["ምንጮች"] + ED["source_rows"] + [ED["date_long"]]
    for j, r in enumerate(rows):
        c.set_source_rgba(1, 1, 1, 0.45 if j in (0, len(rows) - 1) else 0.85); spaced(c, (W - spaced_w(c, r, 4)) / 2, 38 + j * 52, r, 4)
    E['src'] = to_np(s)
    def frame(k):
        t = k / FPS; s = 1.0 + 0.05 * (t / dur)
        f = camera(mapimg, tx, ty, s, 540, 1250)
        f = (f.astype(np.float32) * 0.42).astype(np.uint8)
        p = prog(t, 0.15, 0.45); el = E['l1']; comp(f, el, (W - el.shape[1]) / 2, 620 + 30 * (1 - p), p)
        p = prog(t, 0.5, 0.45); el = E['l2']
        if p > 0: wv = max(1, int(el.shape[1] * p)); comp(f, el[:, :wv], (W - el.shape[1]) / 2, 750)
        p = prog(t, 0.8, 0.5); comp(f, E['brand'], 0, 500 + 20 * (1 - p), p)
        p = prog(t, 1.0, 0.5); comp(f, E['src'], 0, 960 + 20 * (1 - p), p)
        a = min(1, t / 0.2, (dur - t) / 0.6)
        if a < 1: f = (f.astype(np.float32) * max(a, 0)).astype(np.uint8)
        return f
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
