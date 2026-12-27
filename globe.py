"""3D Earth for the "flight" look: day or night, stars, blue atmosphere. bind(ns) first, then view(lon, lat, R, cx, cy, t)."""
import os, math, urllib.request
import numpy as np, cv2, cairocffi as cairo
NS = None; _T = {}; _S = {}
def bind(ns): global NS; NS = ns
def _tex(night):
    if night in _T: return _T[night]
    def get(layer):
        fn = os.path.join(NS.WORK, f"globe_{layer}.jpg")
        for _ in range(3):
            if os.path.exists(fn): break
            try:
                u = ("https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi?SERVICE=WMS&REQUEST=GetMap&VERSION=1.1.1&LAYERS=" + layer +
                     "&STYLES=&SRS=EPSG:4326&BBOX=-180,-90,180,90&WIDTH=4096&HEIGHT=2048&FORMAT=image/jpeg")
                d = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "AMG-news-agent/1.0"}), timeout=60).read()
                if d[:2] == b"\xff\xd8": tmp = f"{fn}.{os.getpid()}"; open(tmp, "wb").write(d); os.replace(tmp, fn)
            except Exception as e: print("WARNING: globe map:", e)
        return cv2.imread(fn) if os.path.exists(fn) else None
    im = get("BlueMarble_ShadedRelief_Bathymetry")
    if im is None: im = np.full((2048, 4096, 3), (80, 45, 20), np.uint8)
    im = grade(im, night, get("VIIRS_Black_Marble") if night else None)
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 4096, 2048); c = cairo.Context(s); k = 4096 / 360
    for v in NS.COUNTRIES.values():
        for poly in v["polys"]:
            for r in poly:
                c.move_to((r[0, 0] + 180) * k, (90 - r[0, 1]) * k)
                for a, b in r[1:]: c.line_to((a + 180) * k, (90 - b) * k)
                c.close_path()
    c.set_source_rgba(1, 1, 1, 0.34); c.set_line_width(1.1); c.stroke(); s.flush()
    a = np.frombuffer(s.get_data(), np.uint8).reshape(2048, 4096, 4); ia = 255 - a[..., 3]
    _T[night] = cv2.add(cv2.multiply(im, cv2.merge([ia] * 3), scale=1 / 255), a[..., :3].copy()); return _T[night]
def grade(im, night, lights):
    """Punchy satellite colours: stronger relief and saturation; at night a deep blue Earth with warm city lights."""
    lab = cv2.cvtColor(im, cv2.COLOR_BGR2LAB); lab[..., 0] = cv2.createCLAHE(1.6, (8, 8)).apply(lab[..., 0]); im = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
    hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV); hsv[..., 1] = cv2.convertScaleAbs(hsv[..., 1], alpha=1.22); im = cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)
    im = cv2.addWeighted(im, 1.45, cv2.GaussianBlur(im, (0, 0), 2.2), -0.45, 2)
    if night:
        im = cv2.add(cv2.multiply(im, (0.62, 0.40, 0.32, 0)), (24, 10, 5, 0))
        if lights is not None:
            l = cv2.convertScaleAbs(cv2.subtract(cv2.cvtColor(lights, cv2.COLOR_BGR2GRAY), 75), alpha=1.9)
            im = cv2.add(im, cv2.merge([cv2.convertScaleAbs(l, alpha=0.62), cv2.convertScaleAbs(l, alpha=0.86), l]))
    return im
def stars():
    if "s" not in _S:
        r = np.random.default_rng(5); f = np.empty((NS.H, NS.W, 3), np.uint8); f[:] = (16, 5, 3)
        for _ in range(420):
            b = int(r.integers(60, 215)); cv2.circle(f, (int(r.integers(0, NS.W)), int(r.integers(0, NS.H))), 1 if r.random() < 0.88 else 2, (b, b, b), -1, cv2.LINE_AA)
        _S["s"] = f
    return _S["s"]
def view(lon0, lat0, R, cx, cy, night=False):
    """Orthographic Earth of radius R px centred at (cx, cy), full frame."""
    W, H, q = NS.W, NS.H, 4; tex = _tex(night); f = stars().copy()
    yy, xx = np.mgrid[0:H // q, 0:W // q].astype(np.float32); x, y = (xx * q + q / 2 - cx) / R, -(yy * q + q / 2 - cy) / R; d2 = x * x + y * y; d = np.sqrt(d2)
    glow = np.exp(-np.maximum(d - 1, 0) * 9.0) * (d >= 0.985) + 0.0
    g = cv2.resize(glow.astype(np.float32), (W, H)); f = cv2.add(f, cv2.merge([cv2.convertScaleAbs(g, alpha=235), cv2.convertScaleAbs(g, alpha=112), cv2.convertScaleAbs(g, alpha=28)]))
    x0, x1, y0, y1 = max(int(cx - R) - 2, 0), min(int(cx + R) + 3, W), max(int(cy - R) - 2, 0), min(int(cy + R) + 3, H)
    if x1 <= x0 or y1 <= y0: return f
    X, Y = np.meshgrid((np.arange(x0, x1, dtype=np.float32) - cx) / R, -(np.arange(y0, y1, dtype=np.float32) - cy) / R); D2 = X * X + Y * Y
    Z = np.sqrt(np.maximum(1 - D2, 0)); l0 = math.radians(lat0); sy = Y * math.cos(l0) + Z * math.sin(l0); cz = Z * math.cos(l0) - Y * math.sin(l0)
    la = np.arcsin(np.clip(sy, -1, 1)); lo = np.arctan2(X, cz) + math.radians(lon0); w = tex.shape[1]
    mx = (np.degrees(lo) + 180) * (w / 360) % w; my = (90 - np.degrees(la)) * (w / 360)
    e = cv2.remap(tex, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
    lit = np.clip(0.52 + 0.62 * (Z * 0.82 - X * 0.34 + Y * 0.36), 0.22, 1.12); rim = np.clip(1 - Z, 0, 1) ** 3
    e = cv2.multiply(e, cv2.merge([lit * 1.0] * 3).astype(np.float32), dtype=cv2.CV_8U); e = cv2.add(e, cv2.merge([cv2.convertScaleAbs(rim, alpha=190), cv2.convertScaleAbs(rim, alpha=95), cv2.convertScaleAbs(rim, alpha=25)]))
    a = np.clip((1 - np.sqrt(D2)) * R + 0.5, 0, 1); a8 = (a * 255).astype(np.uint8); a3 = cv2.merge([a8] * 3); roi = f[y0:y1, x0:x1]
    roi[:] = cv2.add(cv2.multiply(e, a3, scale=1 / 255), cv2.multiply(roi, 255 - a3, scale=1 / 255)); return f
def radius(span, lat): return NS.W / span * 57.2958 / max(math.cos(math.radians(lat)), 0.35)
