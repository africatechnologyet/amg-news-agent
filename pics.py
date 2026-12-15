import math, numpy as np, cv2, cairocffi as cairo
PW, PH = 672, 378

def _grad(c, y0, y1, stops):
    g = cairo.LinearGradient(0, y0, 0, y1)
    for o, col in stops: g.add_color_stop_rgb(o, *col)
    c.set_source(g)

def _rad(c, x, y, r, col, a):
    g = cairo.RadialGradient(x, y, 0, x, y, r); g.add_color_stop_rgba(0, *col, a); g.add_color_stop_rgba(1, *col, 0)
    c.set_source(g); c.paint()

def _hills(c, base, amp, freq, phase, col, a=1.0):
    c.move_to(0, PH)
    for x in range(0, PW + 9, 8):
        y = base - amp * (0.6 * math.sin(x * freq + phase) + 0.4 * math.sin(x * freq * 2.3 + phase * 1.7))
        c.line_to(x, y)
    c.line_to(PW, PH); c.close_path(); c.set_source_rgba(*col, a); c.fill()

def _rect(c, x, y, w, h, col, a=1.0): c.rectangle(x, y, w, h); c.set_source_rgba(*col, a); c.fill()

def _windows(c, x, y, w, h, nx, ny, lit=(1, 0.85, 0.5), p=0.6, seed=0):
    rng = np.random.default_rng(seed); gw = w / nx; gh = h / ny
    for i in range(nx):
        for j in range(ny):
            if rng.random() < p: _rect(c, x + i * gw + gw * 0.25, y + j * gh + gh * 0.25, gw * 0.5, gh * 0.45, lit, 0.55 + 0.4 * rng.random())

def _tower(c, x, base, h, w, col=(0.05, 0.05, 0.08)):
    c.set_source_rgb(*col); c.set_line_width(2.2)
    c.move_to(x - w / 2, base); c.line_to(x - w * 0.12, base - h); c.line_to(x + w * 0.12, base - h); c.line_to(x + w / 2, base); c.stroke()
    n = 7
    for k in range(n):
        y1 = base - h * k / n; y2 = base - h * (k + 1) / n
        w1 = w / 2 - (w / 2 - w * 0.12) * k / n; w2 = w / 2 - (w / 2 - w * 0.12) * (k + 1) / n
        c.move_to(x - w1, y1); c.line_to(x + w2, y2); c.move_to(x + w1, y1); c.line_to(x - w2, y2)
    c.stroke()
    for arm, aw in ((0.82, 0.9), (0.66, 0.75)):
        c.move_to(x - w * aw, base - h * arm); c.line_to(x + w * aw, base - h * arm); c.stroke()
    return [(x - w * 0.9, base - h * 0.82), (x + w * 0.9, base - h * 0.82), (x - w * 0.75, base - h * 0.66), (x + w * 0.75, base - h * 0.66)]

def _person(c, x, base, s, col):
    c.set_source_rgb(*col); c.arc(x, base - 62 * s, 11 * s, 0, 2 * math.pi); c.fill()
    c.move_to(x - 17 * s, base); c.curve_to(x - 18 * s, base - 40 * s, x - 12 * s, base - 48 * s, x, base - 49 * s)
    c.curve_to(x + 12 * s, base - 48 * s, x + 18 * s, base - 40 * s, x + 17 * s, base); c.close_path(); c.fill()

def _flag_eth(c, x, y, w, h, wave=0):
    for i, col in enumerate([(0.05, 0.6, 0.25), (0.98, 0.84, 0.1), (0.85, 0.12, 0.14)]):
        c.move_to(x, y + i * h / 3)
        c.curve_to(x + w / 3, y + i * h / 3 - 6, x + 2 * w / 3, y + i * h / 3 + 6, x + w, y + i * h / 3)
        c.line_to(x + w, y + (i + 1) * h / 3)
        c.curve_to(x + 2 * w / 3, y + (i + 1) * h / 3 + 6, x + w / 3, y + (i + 1) * h / 3 - 6, x, y + (i + 1) * h / 3)
        c.close_path(); c.set_source_rgb(*col); c.fill()
    c.arc(x + w / 2, y + h / 2, h * 0.22, 0, 2 * math.pi); c.set_source_rgb(0.1, 0.3, 0.75); c.fill()
    c.set_source_rgb(0.98, 0.84, 0.1); c.set_line_width(1.5)
    for k in range(5):
        a = -math.pi / 2 + k * 4 * math.pi / 5; r = h * 0.15
        px, py = x + w / 2 + r * math.cos(a), y + h / 2 + r * math.sin(a)
        (c.move_to if k == 0 else c.line_to)(px, py)
    c.close_path(); c.stroke()

def pic_debt(c):
    _grad(c, 0, PH, [(0, (0.06, 0.08, 0.2)), (0.7, (0.35, 0.2, 0.35)), (1, (0.75, 0.42, 0.3))]); c.paint()
    _rad(c, 520, 250, 260, (1, 0.7, 0.4), 0.35)
    _hills(c, 330, 14, 0.01, 1, (0.08, 0.07, 0.1))
    # ministry building
    bx, by, bw = 150, 175, 380
    c.move_to(bx - 20, by); c.line_to(bx + bw / 2, by - 70); c.line_to(bx + bw + 20, by); c.close_path(); c.set_source_rgb(0.82, 0.8, 0.78); c.fill()
    _rect(c, bx - 25, by, bw + 50, 18, (0.75, 0.73, 0.7))
    _rect(c, bx, by + 18, bw, 140, (0.62, 0.6, 0.58))
    for i in range(8): _rect(c, bx + 14 + i * 47, by + 22, 20, 132, (0.88, 0.86, 0.84))
    for i in range(3): _rect(c, bx - 40 + i * 6, by + 158 + i * 10, bw + 80 - i * 12, 10, (0.7 - i * 0.05, 0.68 - i * 0.05, 0.66 - i * 0.05))
    c.set_source_rgb(0.3, 0.3, 0.3); c.rectangle(bx + bw / 2 - 1.5, by - 150, 3, 80); c.fill()
    _flag_eth(c, bx + bw / 2 + 1.5, by - 150, 70, 44)
    # bond certificate
    c.save(); c.translate(500, 95); c.rotate(0.12)
    _rect(c, 0, 0, 140, 95, (0.96, 0.93, 0.82)); c.set_source_rgb(0.6, 0.45, 0.15); c.set_line_width(3); c.rectangle(6, 6, 128, 83); c.stroke()
    for k in range(4): _rect(c, 20, 26 + k * 14, 100 - k * 15, 5, (0.55, 0.5, 0.4))
    c.arc(110, 72, 14, 0, 2 * math.pi); c.set_source_rgb(0.85, 0.15, 0.15); c.fill()
    c.restore()

def pic_border(c):
    _grad(c, 0, PH, [(0, (0.25, 0.12, 0.1)), (0.55, (0.85, 0.45, 0.2)), (1, (0.95, 0.7, 0.4))]); c.paint()
    _rad(c, 470, 200, 200, (1, 0.85, 0.5), 0.6)
    for k, (x, a) in enumerate([(120, 0.55), (180, 0.45), (560, 0.4)]):
        for j in range(7):
            c.arc(x + j * 9 + k * 3, 215 - j * 24, 18 + j * 6, 0, 2 * math.pi); c.set_source_rgba(0.25, 0.22, 0.22, a * (1 - j / 9)); c.fill()
    _hills(c, 250, 18, 0.008, 0.5, (0.55, 0.32, 0.18))
    _hills(c, 290, 14, 0.012, 2.5, (0.62, 0.38, 0.2))
    c.move_to(-10, 330); c.curve_to(200, 270, 380, 360, 690, 290); c.line_to(690, 315); c.curve_to(380, 385, 200, 300, -10, 360); c.close_path()
    c.set_source_rgb(0.2, 0.45, 0.7); c.fill()
    c.set_source_rgb(0.18, 0.12, 0.1); c.set_line_width(4)
    for i in range(14):
        x = 20 + i * 48; c.move_to(x, 300 - i * 2); c.line_to(x, 255 - i * 2); c.stroke()
    c.set_line_width(1.5)
    for k in range(3):
        c.move_to(20, 262 + k * 12); c.line_to(20 + 13 * 48, 262 - 26 + k * 12); c.stroke()

def pic_clinic(c):
    _grad(c, 0, PH, [(0, (0.42, 0.45, 0.5)), (1, (0.72, 0.72, 0.7))]); c.paint()
    _hills(c, 200, 40, 0.009, 0.3, (0.28, 0.4, 0.3))
    _hills(c, 250, 25, 0.013, 2, (0.22, 0.36, 0.22))
    _hills(c, 310, 12, 0.02, 4, (0.18, 0.3, 0.18))
    bx, by = 230, 210
    c.move_to(bx - 15, by); c.line_to(bx + 110, by - 55); c.line_to(bx + 235, by); c.close_path(); c.set_source_rgb(0.45, 0.2, 0.18); c.fill()
    _rect(c, bx, by, 220, 100, (0.92, 0.9, 0.86)); _rect(c, bx + 90, by + 45, 40, 55, (0.3, 0.25, 0.22))
    for xw in (bx + 20, bx + 160): _rect(c, xw, by + 30, 38, 30, (0.4, 0.55, 0.7))
    _rect(c, bx + 100, by + 6, 20, 32, (0.85, 0.12, 0.14)); _rect(c, bx + 94, by + 12, 32, 20, (0.85, 0.12, 0.14))
    c.save(); c.translate(500, 70); c.set_source_rgba(0.08, 0.08, 0.1, 0.85)
    _rect(c, -26, -5, 52, 10, (0.1, 0.1, 0.12), 0.85)
    for sx in (-34, 34):
        c.set_line_width(3); c.move_to(0, 0); c.line_to(sx, -6); c.stroke()
        c.save(); c.scale(1, 0.25); c.arc(sx, -6 / 0.25, 16, 0, 2 * math.pi); c.restore(); c.set_source_rgba(0.1, 0.1, 0.12, 0.6); c.fill()
    c.restore()

def pic_airport(c):
    _grad(c, 0, PH, [(0, (0.15, 0.4, 0.75)), (0.7, (0.6, 0.78, 0.95)), (1, (0.85, 0.9, 0.95))]); c.paint()
    for cx, cy, r in ((120, 70, 30), (160, 64, 38), (205, 74, 26), (480, 110, 24), (515, 102, 32)):
        c.arc(cx, cy, r, 0, 2 * math.pi); c.set_source_rgba(1, 1, 1, 0.85); c.fill()
    _rect(c, 0, 270, PW, 108, (0.35, 0.38, 0.36))
    c.move_to(240, 270); c.line_to(430, 270); c.line_to(640, 378); c.line_to(30, 378); c.close_path(); c.set_source_rgb(0.2, 0.2, 0.22); c.fill()
    c.set_source_rgb(1, 1, 1)
    for k in range(5):
        y = 278 + k * 21; w = 4 + k * 3; c.rectangle(335 - w / 2, y, w, 10 + k * 3); c.fill()
    _rect(c, 20, 222, 200, 48, (0.55, 0.6, 0.65)); _rect(c, 20, 222, 200, 14, (0.3, 0.45, 0.6))
    _rect(c, 160, 170, 18, 52, (0.5, 0.55, 0.6)); _rect(c, 148, 158, 42, 18, (0.3, 0.45, 0.6))
    c.save(); c.translate(430, 175); c.rotate(-0.28)
    c.move_to(-120, 0); c.curve_to(-120, -14, -100, -16, -80, -16); c.line_to(95, -16); c.curve_to(125, -14, 130, 0, 110, 6)
    c.line_to(-100, 12); c.close_path(); c.set_source_rgb(0.97, 0.97, 0.97); c.fill()
    c.move_to(-10, -2); c.line_to(-60, 60); c.line_to(-35, 60); c.line_to(35, -2); c.close_path(); c.set_source_rgb(0.85, 0.86, 0.88); c.fill()
    c.move_to(-95, -14); c.line_to(-125, -60); c.line_to(-100, -60); c.line_to(-70, -14); c.close_path()
    _grad(c, -60, -14, [(0, (0.05, 0.55, 0.25)), (0.5, (0.98, 0.84, 0.1)), (1, (0.85, 0.12, 0.14))]); c.fill()
    for k in range(9): c.arc(-50 + k * 16, -7, 2.5, 0, 2 * math.pi); c.set_source_rgb(0.2, 0.3, 0.45); c.fill()
    c.restore()

def pic_health(c):
    _grad(c, 0, PH, [(0, (0.05, 0.35, 0.4)), (1, (0.1, 0.6, 0.6))]); c.paint()
    _rad(c, 336, 170, 260, (0.6, 1, 0.95), 0.35)
    c.set_line_width(4); c.set_source_rgba(1, 1, 1, 0.5); c.move_to(0, 120)
    pts = [(150, 120), (175, 120), (190, 80), (210, 165), (228, 100), (240, 120), (672, 120)]
    for x, y in pts: c.line_to(x, y)
    c.stroke()
    sx, sy = 470, 60
    c.move_to(sx, sy); c.curve_to(sx + 40, sy + 16, sx + 70, sy + 16, sx + 85, sy + 16); c.curve_to(sx + 85, sy + 110, sx + 60, sy + 160, sx, sy + 190)
    c.curve_to(sx - 60, sy + 160, sx - 85, sy + 110, sx - 85, sy + 16); c.curve_to(sx - 70, sy + 16, sx - 40, sy + 16, sx, sy); c.close_path()
    c.set_source_rgb(0.96, 0.97, 0.97); c.fill()
    _rect(c, sx - 14, sy + 45, 28, 90, (0.85, 0.12, 0.14)); _rect(c, sx - 45, sy + 76, 90, 28, (0.85, 0.12, 0.14))
    for x, s, col in ((90, 1.5, (0.95, 0.95, 0.95)), (150, 1.25, (0.9, 0.92, 0.92)), (205, 0.95, (0.85, 0.88, 0.88)), (250, 0.8, (0.8, 0.84, 0.84))):
        _person(c, x, 378, s * 1.6, col)

def pic_grads(c):
    _grad(c, 0, PH, [(0, (0.2, 0.15, 0.35)), (0.55, (0.85, 0.4, 0.3)), (1, (1, 0.75, 0.45))]); c.paint()
    _rad(c, 336, 300, 240, (1, 0.9, 0.6), 0.5)
    rng = np.random.default_rng(4); x = 0
    while x < PW:
        w = rng.integers(26, 58); h = rng.integers(60, 190)
        if 290 < x < 330: h = 245
        _rect(c, x, 300 - h, w - 3, h, (0.16, 0.1, 0.18)); _windows(c, x, 300 - h, w - 3, h, 3, max(3, h // 22), seed=int(x)); x += w
    _rect(c, 0, 300, PW, 78, (0.1, 0.07, 0.1))
    for i in range(16): _person(c, 15 + i * 43, 378, 0.9 + 0.2 * ((i * 7) % 3), (0.05, 0.04, 0.06))
    for k, (cx, cy, rot) in enumerate([(150, 90, 0.3), (260, 55, -0.4), (400, 80, 0.2), (520, 50, -0.2), (590, 115, 0.5)]):
        c.save(); c.translate(cx, cy); c.rotate(rot)
        c.move_to(0, -12); c.line_to(32, 0); c.line_to(0, 12); c.line_to(-32, 0); c.close_path(); c.set_source_rgb(0.05, 0.05, 0.07); c.fill()
        c.set_source_rgb(0.95, 0.8, 0.2); c.set_line_width(2); c.move_to(0, 0); c.line_to(22, 14); c.stroke(); c.restore()

def pic_power(c):
    _grad(c, 0, PH, [(0, (0.08, 0.05, 0.2)), (0.6, (0.45, 0.2, 0.45)), (1, (0.95, 0.55, 0.35))]); c.paint()
    _rad(c, 520, 330, 220, (1, 0.7, 0.4), 0.5)
    rng = np.random.default_rng(9); x = 300
    while x < PW:
        w = rng.integers(20, 40); h = rng.integers(30, 110)
        _rect(c, x, 330 - h, w - 2, h, (0.1, 0.07, 0.14)); _windows(c, x, 330 - h, w - 2, h, 2, max(2, h // 16), p=0.7, seed=int(x)); x += w
    _rect(c, 0, 330, PW, 48, (0.06, 0.04, 0.08))
    arms = [_tower(c, x, 335, h, w) for x, h, w in ((70, 250, 70), (250, 190, 54), (400, 140, 40))]
    c.set_source_rgba(0.05, 0.05, 0.08, 0.9); c.set_line_width(1.6)
    for a, b in zip(arms[:-1], arms[1:]):
        for p, q in zip(a, b):
            c.move_to(*p); c.curve_to(p[0] + 60, p[1] + 25, q[0] - 60, q[1] + 25, *q); c.stroke()
    _rect(c, 470, 250, 150, 85, (0.75, 0.75, 0.78)); _windows(c, 470, 255, 150, 70, 6, 3, lit=(0.6, 0.9, 1), p=0.9, seed=3)
    c.move_to(555, 205); c.line_to(530, 245); c.line_to(548, 245); c.line_to(538, 275); c.line_to(570, 230); c.line_to(552, 230); c.line_to(565, 205); c.close_path()
    c.set_source_rgb(1, 0.85, 0.2); c.fill()

def pic_money(c):
    _grad(c, 0, PH, [(0, (0.12, 0.1, 0.1)), (1, (0.28, 0.22, 0.18))]); c.paint()
    _rad(c, 336, 200, 300, (1, 0.8, 0.5), 0.18)
    c.set_line_width(1); c.set_source_rgba(1, 1, 1, 0.06)
    for y in range(40, PH, 40): c.move_to(0, y); c.line_to(PW, y)
    c.stroke()
    for k in range(6):
        c.save(); c.translate(190 + k * 9, 230 - k * 4); c.rotate(-0.35 + k * 0.12)
        col = (0.55, 0.48, 0.3) if k % 2 == 0 else (0.35, 0.5, 0.38)
        _rect(c, -120, -55, 240, 110, col); c.set_source_rgba(1, 1, 1, 0.25); c.set_line_width(2); c.rectangle(-112, -47, 224, 94); c.stroke()
        c.arc(55, 0, 30, 0, 2 * math.pi); c.set_source_rgba(1, 1, 1, 0.18); c.fill()
        c.restore()
    c.set_line_width(7); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_line_join(cairo.LINE_JOIN_ROUND); c.set_source_rgb(0.9, 0.15, 0.18)
    pts = [(360, 300), (410, 260), (450, 275), (500, 200), (540, 215), (610, 110)]
    c.move_to(*pts[0])
    for p in pts[1:]: c.line_to(*p)
    c.stroke()
    c.move_to(625, 85); c.line_to(625, 130); c.line_to(585, 100); c.close_path(); c.fill()

PICS = dict(debt=pic_debt, border=pic_border, clinic=pic_clinic, airport=pic_airport, health=pic_health, grads=pic_grads, power=pic_power, money=pic_money)

def render_pic(kind):
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, PW, PH); c = cairo.Context(s)
    PICS.get(kind, pic_debt)(c); s.flush()
    a = np.frombuffer(s.get_data(), np.uint8).reshape(PH, s.get_stride() // 4, 4)[:, :PW, :3].astype(np.float32)
    a = cv2.GaussianBlur(a, (0, 0), 0.6)
    yy, xx = np.mgrid[0:PH, 0:PW].astype(np.float32)
    v = 1 - 0.45 * (((xx - PW / 2) / (PW / 2)) ** 2 + ((yy - PH / 2) / (PH / 2)) ** 2) / 2
    a = a * v[..., None] + np.random.default_rng(1).normal(0, 5, a.shape)
    return np.clip(a, 0, 255).astype(np.uint8)
