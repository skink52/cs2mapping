"""Marks of the West's tank cf_tank_w (mg_coldfront): numbers, signs, stencils, chalk. Each mark is a function that draws it at any resolution, MARKS says where it
sits, in the frame of its part (hull: ground, middle of the box; turret: ring centre; barrel: trunnion; x forward, y left). Colours are sRGB like the atlases.

    from marks_w import MARKS; rgba = MARKS[0]['art'](256, 128)          # float RGBA 0..1, row 0 = top

Everything on it is invented: number, plate, battalion, names. Letters: Bahnschrift, the PC's own DIN 1451 face, else Arial. Needs numpy and Pillow only.
The list at the end says where each mark sits, how large it is and what winter and damage do to it. AI-generated (Claude) for skink52.
"""
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

WHITE, CHALK, YELLOW, RED = (0.79, 0.775, 0.70), (0.80, 0.80, 0.765), (0.76, 0.575, 0.145), (0.545, 0.095, 0.070)
BLACK, GREEN, ALU, OLIVE2, DUST = (0.060, 0.060, 0.056), (0.050, 0.300, 0.185), (0.56, 0.56, 0.54), (0.196, 0.212, 0.148), (0.47, 0.42, 0.335)
_FD = [r'C:\Windows\Fonts', '/usr/share/fonts/truetype/dejavu']
_FONTS = dict(din=['bahnschrift.ttf', 'arialbd.ttf', 'DejaVuSansCondensed-Bold.ttf'], hand=['segoeprb.ttf', 'comicbd.ttf', 'DejaVuSans-Bold.ttf'], chalk=['Inkfree.ttf', 'segoepr.ttf', 'comic.ttf', 'DejaVuSans.ttf'])


def _font(kind, size, weight=700, width=100):
    for n in _FONTS[kind]:
        for d in _FD:
            p = os.path.join(d, n)
            if not os.path.exists(p): continue
            f = ImageFont.truetype(p, size)
            if 'bahn' in n:
                try: f.set_variation_by_axes([weight, width])
                except Exception: pass
            return f
    return ImageFont.load_default()


def _ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


class Sheet:
    """a mark while it is drawn: w x h units at px pixels a unit, supersampled; every layer is a coverage mask with a colour"""
    def __init__(q, w, h, pw, ph, seed=0):
        q.w, q.h, q.pw, q.ph, q.seed = w, h, pw, ph, seed; q.cap = 9.0; q.k = max(2, int(np.ceil(28.0 * w / pw))) if pw / w < 28 else 2; q.W, q.H = pw * q.k, ph * q.k; q.sx, q.sy = q.W / w, q.H / h
        q.rgb = np.zeros((q.H, q.W, 3), np.float32); q.a = np.zeros((q.H, q.W), np.float32); y, x = np.mgrid[0:q.H, 0:q.W]; q.x, q.y = ((x + 0.5) / q.sx).astype(np.float32), ((y + 0.5) / q.sy).astype(np.float32)

    # noise in units, so that the same chips stand in the same places at every resolution
    def n(q, fx, fy=None, oct=3, seed=0):
        fy = fx if fy is None else fy; o = np.zeros((q.H, q.W), np.float32); amp = 1.0; tot = 0
        for i in range(oct):
            nx, ny = int(q.w * fx) + 3, int(q.h * fy) + 3; g = np.random.RandomState(q.seed * 101 + seed * 13 + i).rand(ny, nx).astype(np.float32) * 2 - 1
            X, Y = q.x[0] * fx, q.y[:, 0] * fy; xi, yi = X.astype(int), Y.astype(int); u, v = X - xi, Y - yi; u, v = u * u * (3 - 2 * u), (v * v * (3 - 2 * v))[:, None]
            a, b = g[yi][:, xi] * (1 - u) + g[yi][:, xi + 1] * u, g[yi + 1][:, xi] * (1 - u) + g[yi + 1][:, xi + 1] * u; o += amp * (a * (1 - v) + b * v); tot += amp; amp *= 0.55; fx *= 2.1; fy *= 2.1
        return o / tot

    def new(q): im = Image.new('L', (q.W, q.H), 0); return im, ImageDraw.Draw(im)
    def p(q, *xy): return [(x * q.sx, y * q.sy) for x, y in xy]
    def arr(q, im): return np.asarray(im, np.float32) / 255
    def blur(q, m, r): return np.asarray(Image.fromarray((np.clip(m, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r * q.sx)), np.float32) / 255
    def rect(q, x0, y0, x1, y1, r=0.0): im, d = q.new(); d.rounded_rectangle((x0 * q.sx, y0 * q.sy, x1 * q.sx, y1 * q.sy), r * q.sx, fill=255); return q.arr(im)
    def frame(q, x0, y0, x1, y1, t, r=0.0): return q.rect(x0, y0, x1, y1, r) * (1 - q.rect(x0 + t, y0 + t, x1 - t, y1 - t, max(r - t, 0)))
    def disc(q, x, y, r): return _ss(r + 0.02, r - 0.02, np.hypot(q.x - x, q.y - y))
    def poly(q, *xy): im, d = q.new(); d.polygon(q.p(*xy), fill=255); return q.arr(im)
    def line(q, xy, t, closed=False): im, d = q.new(); v = q.p(*(list(xy) + ([xy[0]] if closed else []))); d.line(v, fill=255, width=max(1, int(round(t * q.sx))), joint='curve'); [d.ellipse((a - t * q.sx / 2, b - t * q.sx / 2, a + t * q.sx / 2, b + t * q.sx / 2), fill=255) for a, b in v]; return q.arr(im)

    def text(q, s, x, y, h, kind='din', bridge=False, align='c', weight=600, width=100, track=0.10, turn=0.0, jit=0.0, fit=None):
        """letters with caps h units high, middle of the line at (x, y). bridge: cut like a stencil. jit: each letter shifted and turned, as by hand. fit: greatest width"""
        q.cap = min(q.cap, h); f = _font(kind, 200, weight, width); b = f.getbbox('H'); z = 200.0 * h * q.sy / (b[3] - b[1]); f = _font(kind, max(6, int(round(z))), weight, width); b = f.getbbox('H'); hp = b[3] - b[1]; asp = (q.sx / q.sy)
        g = np.random.RandomState(q.seed * 7 + len(s) + int(10 * y)); tr = track * hp; adv = [f.getlength(c) + tr for c in s]; pad = int(hp * 0.8); im = Image.new('L', (int(sum(adv) - tr) + 2 * pad, int(hp * 1.9)), 0); X = float(pad); top = hp * 0.45 - b[1]
        for c, a in zip(s, adv):
            m = Image.new('L', im.size, 0); ImageDraw.Draw(m).text((X, top + (g.uniform(-1, 1) * jit * hp if jit else 0)), c, fill=255, font=f)
            if bridge and c in '04689ABDOPQRÄÖ': b_ = m.getbbox(); m.paste(_bridge(m.crop(b_), hp, 0.050 if h > 2.8 else 0.024), b_[:2])
            if jit: m = m.rotate(g.uniform(-1, 1) * jit * 40, Image.BICUBIC, center=(X + a / 2, hp))
            im = Image.fromarray(np.maximum(np.asarray(im), np.asarray(m))); X += a
        lim = (fit or 1e9) * q.sx + 2 * pad; w_ = int(im.width * asp)
        if w_ > lim: w_ = int(lim)
        if w_ != im.width: im = im.resize((max(4, w_), im.height), Image.LANCZOS)
        if turn: im = im.rotate(turn, Image.BICUBIC, expand=True)
        px = x * q.sx - (im.width / 2 if align == 'c' else pad if align == 'l' else im.width - pad); py = y * q.sy - (im.height / 2 if turn else hp * 0.95); o = Image.new('L', (q.W, q.H), 0); o.paste(im, (int(round(px)), int(round(py)))); return q.arr(o)

    def lay(q, m, c, a=1.0):
        """paint over what is there"""
        m = np.clip(m * a, 0, 1); c = np.asarray(c, np.float32); A = m + q.a * (1 - m); q.rgb = np.where(A[..., None] > 1e-5, (c * m[..., None] + q.rgb * (q.a * (1 - m))[..., None]) / np.maximum(A, 1e-5)[..., None], q.rgb); q.a = A

    def small(q, lost):
        """chips wider than a quarter of the letters' height only thin the paint: wear, not another word. Large numbers keep theirs"""
        return lost if q.cap > 2.8 else lost * (1 - 0.80 * _ss(0.36, 0.62, q.blur(lost, 0.13 * q.cap)))

    # -------- how the paint got on and what became of it
    def spray(q, m, c, over=0.10, soft=0.035, seed=0):
        """through a stencil: soft edge, thin and thick places, a breath of paint beside the letters where the sheet stood off"""
        t = 0.88 + 0.22 * q.n(0.55, seed=seed + 1); lift = _ss(-0.1, 0.6, q.n(0.25, oct=2, seed=seed + 2)); s = q.blur(m, soft); s = s + (q.blur(m, soft * 3.2) - s) * lift * 0.35
        q.lay(np.clip(q.blur(m, 0.42) * over * (0.4 + lift), 0, 1) * (1 - m), c); q.lay(np.clip(s * t, 0, 0.97), np.asarray(c) * (1 + 0.05 * q.n(1.3, seed=seed + 3))[..., None])

    def brush(q, m, c, seed=0, dirx=1, runs=0):
        """by hand with a small brush: wobbling edge, hairs along the stroke, thin where it ran dry, sometimes a run"""
        w = q.blur(m, 0.10); e = _ss(0.40, 0.60, w + 0.17 * q.n(1.6, seed=seed + 4) + 0.10 * q.n(4.5, oct=2, seed=seed + 5)); hair = q.n(0.5, 9.0, 2, seed + 6) if dirx else q.n(9.0, 0.5, 2, seed + 6)
        if runs:
            g = np.random.RandomState(q.seed + 5); ys, xs = np.nonzero((e > 0.8) & (np.roll(e, -int(0.4 * q.sy), 0) < 0.2))
            for i in g.choice(len(xs), min(runs, len(xs)), replace=False) if len(xs) else (): x, y, l = xs[i] / q.sx, ys[i] / q.sy, g.uniform(0.6, 1.7) * q.h * 0.14; e = np.maximum(e, 0.9 * np.maximum(q.line([(x, y - 0.2), (x, y + l)], 0.13), q.disc(x, y + l, 0.12)))
        q.lay(e * np.clip(0.90 + 0.26 * hair - 0.30 * _ss(0.15, 0.6, q.n(0.35, seed=seed + 7)), 0, 1), np.asarray(c) * (1 + 0.06 * hair)[..., None])

    def chalk(q, m, c=CHALK, seed=0, rain=0.35):
        """chalk or grease pencil: catches on the grain of the paint only; rain has taken part of it"""
        gr = q.n(6.5, oct=2, seed=seed + 8); s = q.blur(m, 0.05); d = q.n(0.22, 0.05, 2, seed + 9) + 0.5 * q.n(0.7, seed=seed + 10)
        q.lay(np.clip(s * _ss(-0.34, 0.28, gr + 0.34) * (0.95 - rain * _ss(-0.10, 0.50, d)), 0, 0.92), c); q.lay(q.blur(m, 0.35) * 0.09, c)

    def wear(q, chips=0.5, streak=0.4, dust=0.3, rub=0.0, scratches=0, fade=0.0, hold=0.0, seed=0):
        """years: chips that start at the edges, scratches, boots, rain streaks, dust in the lower half. hold keeps that much of the paint in any case"""
        k = float(np.clip(2.6 / q.cap, 1.0, 2.4)); e = q.blur(q.a, 0.22 / k); edge = (1 - _ss(0.55, 0.98, e)) * 0.14; c = q.n(1.15 * k, oct=4, seed=seed + 20) + 0.55 * q.n(0.22, oct=2, seed=seed + 21); t = 0.66 - 0.38 * chips / k ** 0.35; lost = _ss(t, t + 0.05 * k, c + edge)          # small letters lose small chips
        lost = np.maximum(lost, 0.85 * _ss(0.52 - 0.12 * chips, 0.58 - 0.12 * chips, q.n(3.6 * k ** 0.5, oct=2, seed=seed + 22) + 0.25 * q.n(0.3, oct=2, seed=seed + 23)) * min(1.0, chips * 1.5))
        if rub: lost = np.maximum(lost, rub * _ss(-0.05, 0.40, q.n(0.35, 1.4, 3, seed + 23) + 0.5 * q.n(5.0, oct=2, seed=seed + 24)))
        if scratches:
            g = np.random.RandomState(q.seed * 3 + seed); im, d = q.new()
            for _ in range(scratches):
                x, y, a, l = g.uniform(0, q.w), g.uniform(0, q.h), g.uniform(-0.7, 0.7) + (np.pi / 2 if g.rand() < 0.3 else 0), g.uniform(0.1, 0.4) * q.w; v = [(x + l * u * np.cos(a), y + l * u * np.sin(a) + 0.12 * g.uniform(-1, 1)) for u in np.linspace(0, 1, 5)]; d.line(q.p(*v), fill=int(g.uniform(110, 240)), width=max(1, int(g.uniform(0.05, 0.12) * q.sx)))
            lost = np.maximum(lost, q.arr(im) * _ss(-0.4, 0.2, q.n(2.0, seed=seed + 25)))
        q.a = q.a * (1 - q.small(np.clip(lost, 0, 1)) * (1 - hold)) * (1 - fade * (0.7 + 0.6 * q.n(0.3, oct=2, seed=seed + 26)))
        s = _ss(0.05, 0.55, q.n(1.7, 0.10, 3, seed + 27)) * streak; q.rgb = q.rgb * (1 - 0.42 * s)[..., None]; q.rgb = q.rgb * (1 + 0.05 * q.n(0.6, seed=seed + 28))[..., None]
        d = np.clip(dust * (0.35 + 0.45 * q.y / q.h + 0.55 * q.n(0.5, seed=seed + 29)), 0, 0.85)[..., None]; q.rgb = q.rgb * (1 - d) + np.asarray(DUST, np.float32) * d

    def grime(q, m, k=0.5): q.rgb = q.rgb * (1 - k * np.clip(m, 0, 1))[..., None]

    def done(q):
        """down to the size asked for, colour weighted by coverage; clear texels carry the colour of the paint beside them, so that no mipmap grows a dark rim"""
        k = q.k; f = lambda a: a.reshape(q.ph, k, q.pw, k, -1).mean((1, 3)); a = f(q.a[..., None]); c = f(q.rgb * q.a[..., None]) / np.maximum(a, 1e-4); mean = (q.rgb * q.a[..., None]).sum((0, 1)) / max(q.a.sum(), 1e-6)
        w = np.clip(a * 40, 0, 1); return np.clip(np.concatenate([c * w + mean * (1 - w), a], 2), 0, 1).astype(np.float32)


def _bridge(m, hp, thin=0.050):
    """stencil bridges of one letter: a bar through every closed counter, up and down until it has cut one stroke"""
    a = np.asarray(m); k = max(1, int(np.ceil(a.shape[0] / 90))); s = (a[::k, ::k] > 100).astype(np.uint8) * 255; s = np.pad(s, 1); im = Image.fromarray(s).copy(); ImageDraw.floodfill(im, (0, 0), 128); d = ImageDraw.Draw(m); w = max(1.0, hp * thin); mids = []
    while True:
        h = np.argwhere(np.asarray(im) == 0)
        if not len(h): break
        ImageDraw.floodfill(im, (int(h[0][1]), int(h[0][0])), 90); q = np.argwhere(np.asarray(im) == 90)
        if len(q) > 6: mids.append((q[:, 1].mean() - 1, q[:, 0].mean() - 1, q[:, 0].min() - 1, q[:, 0].max() - 1))
        ImageDraw.floodfill(im, (int(h[0][1]), int(h[0][0])), 128)
    if len(mids) > 1: x = np.mean([c[0] for c in mids]); mids = [(x, *c[1:]) for c in mids]
    for x, y, y0, y1 in mids:
        for st, y in ((-1, y0), (1, y1)):
            i, j = int(y), int(np.clip(x, 0, s.shape[1] - 3)); n = 0
            while 0 <= i < s.shape[0] - 2 and s[i + 1, j + 1] == 0 and n < 6: i += st; n += 1
            while 0 <= i < s.shape[0] - 2 and s[i + 1, j + 1] > 0 and abs(i - y) * k < 0.32 * hp: i += st
            if abs(i - y) * k < 0.32 * hp: d.rectangle(((x + 0.5) * k - w, min(y, i) * k - 1, (x + 0.5) * k + w, (max(y, i) + 1) * k + 1), fill=0)
    return m


# ---------------------------------------------------------------- the drawings: f(q) on a Sheet of the mark's own size
def _number(q, s='214', patch=False, age=0.45):
    """turret number: 2nd company, 1st platoon, 4th tank. Cut stencil, white. patch: the crew painted an older number out with a roller first"""
    w, h = q.w, q.h
    if patch:
        m = _ss(0.42, 0.58, q.blur(q.rect(0.9, 0.7, w - 0.8, h - 0.8, 0.5), 0.5) + 0.16 * q.n(0.8, seed=1) + 0.10 * q.n(0.35, 5.0, 2, 2)); q.lay(m * np.clip(0.60 + 0.3 * q.n(0.3, 3.0, 3, 3), 0, 0.85), OLIVE2)
        q.lay(q.blur(q.text('223', w / 2 + 0.9, h / 2 + 0.35, h * 0.83, weight=650, bridge=True, track=0.17), 0.10) * 0.12, WHITE)          # its ghost
    a0, c0 = q.a.copy(), q.rgb.copy(); q.a[:] = 0; q.spray(q.text(s, w / 2, h / 2, h * 0.85, weight=650, bridge=True, track=0.17), WHITE, over=0.12, soft=0.06); q.wear(chips=age, streak=0.45, dust=0.22, scratches=5)
    a1, c1 = q.a.copy(), q.rgb.copy(); q.a, q.rgb = a0, c0; q.lay(a1, np.zeros(3)); m = np.where(q.a > 1e-5, a1 / np.maximum(q.a, 1e-5), 0)[..., None]; q.rgb = np.where(a0[..., None] > 1e-5, c0, c1) * (1 - m) + c1 * m


def _number_rear(q):
    """on the sheet that hangs on the basket: brushed through a cut stencil, thicker paint than on the armour, a run or two"""
    q.brush(q.text('214', q.w / 2, q.h / 2, q.h * 0.83, weight=680, bridge=True, track=0.15), (0.80, 0.785, 0.715), runs=2); q.wear(0.36, 0.45, 0.24, scratches=6)


def _plate(q, two=False):
    """number plate painted on sheet: white field, black rim and letters (DIN), the state colours at its left end dabbed over with olive by the crew"""
    w, h = q.w, q.h; q.lay(q.rect(0.14, 0.14, w - 0.14, h - 0.14, 0.35), (0.80, 0.79, 0.735)); q.lay(q.frame(0.14, 0.14, w - 0.14, h - 0.14, 0.20, 0.35), BLACK)
    if two: q.lay(q.text('Y', w * 0.305, h * 0.285, h * 0.32, weight=480), BLACK); q.lay(q.rect(w * 0.445, h * 0.27, w * 0.515, h * 0.27 + 0.40), BLACK); q.lay(q.text('718', w * 0.72, h * 0.285, h * 0.32, weight=480, track=0.06, fit=w * 0.32), BLACK); q.lay(q.text('362', w * 0.50, h * 0.725, h * 0.35, weight=480, track=0.20), BLACK); b = (0.62, 1.45, 1.75, 2.62)
    else: q.lay(q.text('Y', w * 0.215, h / 2, h * 0.64, weight=480), BLACK); q.lay(q.rect(w * 0.282, h * 0.46, w * 0.318, h * 0.55), BLACK); q.lay(q.text('718', w * 0.475, h / 2, h * 0.64, weight=480, track=0.10, fit=w * 0.27), BLACK); q.lay(q.text('362', w * 0.812, h / 2, h * 0.64, weight=480, track=0.10, fit=w * 0.27), BLACK); b = (0.6, 0.7, 2.9, h - 0.7)
    for x, y in ((0.75, h / 2), (w - 0.75, h / 2)) if not two else ((w / 2 - 3.6, h - 0.75), (w / 2 + 3.6, h - 0.75)): q.lay(q.disc(x, y, 0.27), (0.33, 0.31, 0.27))
    q.cap = 9.0; q.wear(0.24 if two else 0.30, 0.55, 0.38 if two else 0.45, scratches=9, hold=0.35 if two else 0.25); e = _ss(0.42, 0.60, q.blur(q.rect(*b, 0.3), 0.22) + 0.20 * q.n(1.3, seed=5) + 0.10 * q.n(0.5, 6, 2, 6)); q.lay(e * (0.80 if two else 0.94), np.array(OLIVE2) * (1 + 0.14 * q.n(0.6, 7, 2, 7))[..., None])
    sp = _ss(0.36, 0.50, q.n(2.2, seed=8) + 0.34 * (q.y / h) - 0.14); q.lay(sp * 0.42 * np.clip(q.a * 1.2, 0, 1), (0.29, 0.245, 0.185))          # mud thrown up


def _tactical(q, age=0.45, dust=0.3):
    """sign of a tank company in the way of the 1976 regulation: frame, track oval, one bar = company; left the company, right the battalion (invented)"""
    w, h = q.w, q.h; t = h * 0.062; fw = h * 0.80; fh = fw / 1.5; x0 = w * 0.445 - fw / 2; x1 = x0 + fw; y1 = h * 0.95; y0 = y1 - fh; m = q.frame(x0, y0, x1, y1, t)
    ox, oy, r = fw * 0.17, fh * 0.21, fh * 0.21; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; m = np.maximum(m, q.frame(cx - ox - r, cy - r, cx + ox + r, cy + r, t * 0.92, r)); m = np.maximum(m, q.rect(cx - t * 0.62, y0 - h * 0.235, cx + t * 0.62, y0 - h * 0.05))
    for x, y in ((x0, cy), (x1, cy), (cx, y1 - t / 2)): m = m * (1 - q.rect(x - 0.13 * h / 7 if x == cx else x - t * 1.1, y - t * 0.8 if x == cx else y - 0.13 * h / 7, x + 0.13 * h / 7 if x == cx else x + t * 1.1, y + t * 0.8 if x == cx else y + 0.13 * h / 7))
    for s in (-1, 1): m = m * (1 - q.rect(cx + s * ox - 0.10 * h / 7, cy - r - t, cx + s * ox + 0.10 * h / 7, cy + r + t))
    m = np.maximum(m, q.text('2', x0 - h * 0.075, y1 - h * 0.14, h * 0.28, weight=620, bridge=True, align='r')); m = np.maximum(m, q.text('478', x1 + h * 0.075, y1 - h * 0.14, h * 0.28, weight=620, bridge=True, align='l', width=80, track=0.10, fit=w - x1 - h * 0.10)); q.spray(m, WHITE, over=0.13); q.wear(age, 0.45, dust, scratches=5)


def _mlc(q):
    """bridge class: yellow disc, black figures"""
    c = q.w / 2; e = 0.10 * q.n(0.6, seed=1); q.lay(_ss(c - 0.12, c - 0.2, np.hypot(q.x - c, q.y - q.h / 2) + e) * np.clip(0.93 + 0.16 * q.n(0.4, 3.0, 2, 2), 0, 0.98), YELLOW); q.wear(0.42, 0.45, 0.30, scratches=7); a = q.a.copy()
    q.spray(q.text('43', c, q.h / 2, q.h * 0.42, weight=650, bridge=True, track=0.12), BLACK, over=0.10); q.a *= np.where(a < 0.3, 0.25 + 0.75 * a / 0.3, 1)


def _convoy(q):
    """convoy cross: white cross on a black-green field, the lamp's little housing in the middle"""
    w, h = q.w, q.h; q.lay(q.rect(0.08, 0.08, w - 0.08, h - 0.08, 0.5), (0.075, 0.088, 0.072)); b = w * 0.095; m = np.maximum(q.rect(w / 2 - b, 0.55, w / 2 + b, h - 0.55), q.rect(0.55, h / 2 - b, w - 0.55, h / 2 + b)); q.lay(m, (0.82, 0.815, 0.76)); q.wear(0.30, 0.6, 0.45, scratches=5, hold=0.45)
    q.lay(q.rect(w / 2 - 1.0, h / 2 - 1.0, w / 2 + 1.0, h / 2 + 1.0, 0.2), (0.10, 0.11, 0.09)); q.lay(q.rect(w / 2 - 0.8, h / 2 - 0.8, w / 2 + 0.8, h / 2 - 0.35, 0.1), (0.20, 0.21, 0.17))
    for x in (0.65, w - 0.65):
        for y in (0.65, h - 0.65): q.lay(q.disc(x, y, 0.25), (0.26, 0.26, 0.22))


def _lines(q, L, c=WHITE, bridge=True, x=None, align='c', top=0.0, bottom=None, width=90, weight=620, over=0.10, track=0.10, paint='spray', fit=0.95):
    """lines of text [(words, height in u)], spread evenly over the height of the sheet"""
    bottom = q.h if bottom is None else bottom; gap = (bottom - top - sum(b for _, b in L)) / (len(L) + 1); y = top + gap; m = 0
    for s, b in L: m = np.maximum(m, q.text(s, q.w / 2 if x is None else x, y + b / 2, b, bridge=bridge, align=align, width=width, weight=weight, track=track, fit=q.w * fit if x is None else q.w * 0.97 - x)); y += b + gap
    q.spray(m, c, over=over) if paint == 'spray' else q.lay(m, c) if paint == 'print' else q.brush(m, c)


def _stencil(L, wear=0.45, dust=0.3, c=WHITE, streak=0.4, frame=0.0, hold=0.25, **kw):
    def f(q):
        _lines(q, L, c, **kw)
        if frame: q.spray(q.frame(0.12, 0.12, q.w - 0.12, q.h - 0.12, frame), c, over=0.05, seed=3)
        q.wear(wear, streak, dust, scratches=3, hold=hold)
    return f


def _label(L, field, ink=WHITE, wear=0.3, dust=0.25, rim=0.14, hold=0.2, **kw):
    """painted sheet label: a coloured field with a thin rim, printed letters"""
    def f(q): q.lay(q.rect(0.14, 0.14, q.w - 0.14, q.h - 0.14, 0.3), field); q.lay(q.frame(0.3, 0.3, q.w - 0.3, q.h - 0.3, rim, 0.2), ink); _lines(q, L, ink, bridge=False, top=0.35, bottom=q.h - 0.35, paint='print', **kw); q.wear(wear, 0.4, dust, scratches=5, hold=hold)
    return f


def _first_aid(q):
    w, h = q.w, q.h; s = h * 0.60; x0 = 0.55; y0 = 0.35; q.lay(q.rect(x0, y0, x0 + s, y0 + s, 0.3), GREEN); c = x0 + s / 2; y = y0 + s / 2; a, b = s * 0.36, s * 0.115; q.lay(np.maximum(q.rect(c - a, y - b, c + a, y + b), q.rect(c - b, y - a, c + b, y + a)), (0.83, 0.82, 0.76)); q.lay(q.frame(x0 + 0.15, y0 + 0.15, x0 + s - 0.15, y0 + s - 0.15, 0.14, 0.2), (0.83, 0.82, 0.76)); q.wear(0.34, 0.45, 0.22, scratches=5, hold=0.15)
    ax = x0 + s + 0.9; m = np.maximum(q.rect(ax, y - 0.32, w - 1.9, y + 0.32), q.poly((w - 2.3, y - 1.05), (w - 0.5, y), (w - 2.3, y + 1.05))); m = m * (1 - q.rect(ax + 1.1, 0, ax + 1.35, h)); q.spray(np.maximum(m, q.text('VERBANDKASTEN', w / 2, h - 1.25, 1.3, bridge=True, width=86, track=0.06, fit=w - 1.7)), WHITE); q.wear(0.12, 0.2, 0.12, seed=40)


def _fire(q):
    w, h = q.w, q.h; q.lay(q.rect(0.14, 0.14, w - 0.14, h - 0.14, 0.3), RED); W_ = (0.82, 0.80, 0.73); q.lay(q.frame(0.31, 0.31, w - 0.31, h - 0.31, 0.15, 0.2), W_)
    x, y = 1.75, h * 0.55; q.lay(np.maximum(np.maximum(q.rect(x - 0.55, y - 0.75, x + 0.55, h - 0.65, 0.3), q.rect(x - 0.2, y - 1.25, x + 0.2, y - 0.6)), np.maximum(q.line([(x, y - 1.15), (x + 0.75, y - 1.2)], 0.2), q.line([(x - 0.1, y - 1.05), (x - 0.85, y - 0.7), (x - 0.9, y + 0.5)], 0.17))), W_)
    q.lay(q.text('FEUERLÖSCHER', 3.2, h / 2, 1.5, weight=600, width=85, align='l', fit=w - 4.0), W_); q.wear(0.34, 0.4, 0.28, scratches=6, hold=0.15)


def _rail(q):
    """from the railway yard: wagon, tank's place in the train, date, ticked off by the loading party"""
    m = q.text('Wg 7', q.w * 0.24, q.h * 0.30, q.h * 0.36, kind='chalk', jit=0.05, turn=2.5, weight=400); m = np.maximum(m, q.text('KALBRODE', q.w * 0.49, q.h * 0.76, q.h * 0.24, kind='chalk', jit=0.05, turn=1.5, track=0.12)); m = np.maximum(m, q.text('16.10.', q.w * 0.70, q.h * 0.30, q.h * 0.23, kind='chalk', jit=0.05, turn=-2.0))
    m = np.maximum(m, q.line([(q.w * 0.05, q.h * 0.56), (q.w * 0.40, q.h * 0.50), (q.w * 0.43, q.h * 0.52)], 0.30)); m = np.maximum(m, q.line([(q.w * 0.885, q.h * 0.70), (q.w * 0.915, q.h * 0.86), (q.w * 0.98, q.h * 0.52)], 0.32)); m = q.blur(np.maximum(m, np.roll(m, int(0.10 * q.sx), 1)), 0.05); q.chalk(np.clip(m * 1.25, 0, 1), rain=0.45); q.wear(0.15, 0.3, 0.1)


def _column(q):
    """chalked on the skirt before the march: second column, fourth vehicle"""
    w, h = q.w, q.h; m = q.text('Kol. 2', w * 0.33, h * 0.30, h * 0.30, kind='chalk', jit=0.05, turn=2.0); m = np.maximum(m, q.text('4', w * 0.80, h * 0.46, h * 0.46, kind='chalk', jit=0.05)); m = np.maximum(m, q.line([(w * 0.80 + 2.9 * np.cos(a), h * 0.47 + 3.7 * np.sin(a) * (1 + 0.03 * a)) for a in np.linspace(-1.9, 4.6, 26)], 0.26))
    m = np.maximum(m, q.text('0530', w * 0.33, h * 0.74, h * 0.25, kind='chalk', jit=0.05, turn=1.0)); m = np.maximum(m, q.line([(w * 0.06, h * 0.54), (w * 0.58, h * 0.50)], 0.24)); q.chalk(np.clip(q.blur(np.maximum(m, np.roll(m, int(0.09 * q.sx), 1)), 0.05) * 1.25, 0, 1), rain=0.40); q.wear(0.15, 0.3, 0.15)


def _brushed(s, h, c=WHITE, runs=1, turn=1.5, kind='hand', wear=0.3, line=False, **kw):
    def f(q):
        m = q.text(s, q.w / 2, q.h * (0.46 if line else 0.5), h, kind=kind, jit=0.05, turn=turn, fit=q.w * 0.9, **kw)
        if line: m = np.maximum(m, q.line([(q.w * 0.12, q.h * 0.85), (q.w * 0.5, q.h * 0.82), (q.w * 0.88, q.h * 0.80)], 0.24))
        q.brush(m, c, runs=runs); q.wear(wear, 0.35, 0.25)
    return f


def _hot(q):
    """beside the exhaust louvre: baked, sooted red"""
    q.spray(np.maximum(q.text('HEISS', 0.5, q.h / 2, q.h * 0.58, weight=680, width=90, track=0.10, align='l', fit=q.w * 0.31), q.text('NICHT ABDECKEN', q.w - 0.5, q.h / 2, q.h * 0.40, bridge=True, width=88, track=0.10, align='r', fit=q.w * 0.56)), (0.70, 0.19, 0.115), over=0.08); q.wear(0.42, 0.3, 0.22, scratches=4, rub=0.2); q.grime(_ss(-0.1, 0.5, q.n(0.16, seed=50) + 0.4 * (0.6 - q.x / q.w)), 0.30)


def _engine(q):
    _lines(q, [('TRIEBWERK', 2.3), ('VOR DEM ÖFFNEN ROHR AUF 9 UHR', 1.05), ('BATTERIEHAUPTSCHALTER AUS', 1.05)], bottom=q.h - 0.4); q.spray(np.maximum(q.rect(1.2, q.h - 0.55, q.w * 0.47, q.h - 0.3), q.rect(q.w * 0.53, q.h - 0.55, q.w - 1.2, q.h - 0.3)), WHITE); q.wear(0.55, 0.3, 0.34, rub=0.55, scratches=8)


def _oil(q):
    m = q.text('Öl  18.10.  + 6 l', q.w * 0.47, q.h * 0.36, q.h * 0.32, kind='chalk', jit=0.05, turn=2.0, fit=q.w * 0.86); m = np.maximum(m, q.text('Filter neu', q.w * 0.36, q.h * 0.78, q.h * 0.25, kind='chalk', jit=0.05, turn=1.0)); m = np.maximum(m, q.line([(q.w * 0.66, q.h * 0.74), (q.w * 0.70, q.h * 0.90), (q.w * 0.79, q.h * 0.56)], 0.24)); q.chalk(np.clip(q.blur(np.maximum(m, np.roll(m, int(0.07 * q.sx), 1)), 0.05) * 1.3, 0, 1), c=(0.80, 0.76, 0.42), rain=0.4); q.wear(0.12, 0.1, 0.1, rub=0.3)


def _fuel(q):
    """filler beside it: the kind of fuel with its NATO number, what goes in; dark where it was spilt"""
    q.lay(_ss(0.05, 0.40, q.n(0.13, 0.10, 3, 60) + 0.35 * _ss(0.9, 0.1, np.hypot(q.x / q.w - 0.80, q.y / q.h - 0.5))) * 0.42 * _ss(0.2, 2.6, np.minimum(np.minimum(q.x, q.w - q.x), np.minimum(q.y, q.h - q.y)) + 0.8 * q.n(0.5, seed=61)), (0.075, 0.068, 0.050)); a, c = q.a.copy(), q.rgb.copy(); q.a[:] = 0
    _lines(q, [('DIESEL', 2.7), ('F-54', 1.75), ('950 LITER', 1.05)], YELLOW, track=0.12); q.wear(0.42, 0.15, 0.22, scratches=4); a1, c1 = q.a.copy(), q.rgb * 0.94; q.a, q.rgb = a, c; m = a1 + a * (1 - a1); q.rgb = np.where(m[..., None] > 1e-5, (c1 * a1[..., None] + c * (a * (1 - a1))[..., None]) / np.maximum(m, 1e-5)[..., None], c1); q.a = m


def _coolant(q):
    _lines(q, [('KÜHLWASSER', 1.7), ('FROSTSCHUTZ', 1.35), ('BIS –30° C', 1.35)], (0.72, 0.755, 0.755), bottom=q.h * 0.76); q.wear(0.42, 0.3, 0.28, scratches=3); q.brush(q.text('10.87', q.w * 0.52, q.h * 0.865, 1.45, kind='hand', jit=0.06, turn=2), (0.78, 0.77, 0.70), seed=9)


def _phone(q):
    w, h = q.w, q.h; q.lay(q.rect(0.12, 0.12, w - 0.12, h - 0.12, 0.2), (0.105, 0.108, 0.092)); q.lay(q.frame(0.22, 0.22, w - 0.22, h - 0.22, 0.09, 0.15), WHITE); y = h * 0.32; x = w / 2
    q.lay(np.maximum(np.maximum(q.line([(x - 1.05, y + 0.25), (x - 0.75, y - 0.35), (x, y - 0.55), (x + 0.75, y - 0.35), (x + 1.05, y + 0.25)], 0.30), q.rect(x - 1.4, y + 0.05, x - 0.72, y + 0.65, 0.15)), q.rect(x + 0.72, y + 0.05, x + 1.4, y + 0.65, 0.15)), WHITE)
    for i, s in enumerate(('AUSSEN-', 'SPRECH-', 'STELLE')): q.lay(q.text(s, x, h * 0.565 + i * 1.02, 0.66, weight=600, width=85, fit=w - 0.7), WHITE)
    q.wear(0.24, 0.5, 0.42, scratches=6, hold=0.3)


def _hedgehog(q):
    """badge of the company, invented: a hedgehog over a bar, one-piece stencil"""
    w, h = q.w, q.h; cx, by = w * 0.44, h * 0.76; rx, ry = w * 0.30, h * 0.54; P = []
    for i in range(23):          # the coat: a ragged half round
        a = np.pi * (1.02 - 0.86 * i / 22); r = 1.0 if i % 2 else 0.80; P.append((cx + rx * r * np.cos(a) * 1.04, by - ry * r * np.sin(a)))
    P += [(cx + rx * 0.86, by - ry * 0.10), (cx + rx * 0.62, by), (cx - rx * 0.95, by)]; m = q.poly(*P); face = q.poly((cx + rx * 0.76, by - ry * 0.52), (cx + rx * 1.16, by - ry * 0.36), (cx + rx * 1.62, by - ry * 0.09), (cx + rx * 1.60, by), (cx + rx * 0.80, by)); m = m * (1 - q.line([(cx + rx * 0.84, by - ry * 0.62), (cx + rx * 0.68, by - ry * 0.30), (cx + rx * 0.76, by + 0.1)], 0.20)); m = np.maximum(m, face * (1 - q.line([(cx + rx * 0.84, by - ry * 0.62), (cx + rx * 0.68, by - ry * 0.30), (cx + rx * 0.76, by + 0.1)], 0.20)))
    m = m * (1 - q.disc(cx + rx * 1.10, by - ry * 0.24, 0.17)); m = np.maximum(m, q.disc(cx + rx * 1.62, by - ry * 0.07, 0.20))
    for a in (0.86, 0.66, 0.46, 0.28): t = np.pi * a; m = m * (1 - q.line([(cx + rx * 0.44 * np.cos(t), by - ry * 0.40 * np.sin(t) - 0.2), (cx + rx * 0.68 * np.cos(t + 0.05), by - ry * 0.64 * np.sin(t + 0.05) - 0.2)], 0.15))
    for x in (-0.62, -0.30, 0.46, 0.92): m = np.maximum(m, q.rect(cx + rx * x - 0.28, by - 0.05, cx + rx * x + 0.30, by + 0.42, 0.12))
    m = np.maximum(m, q.rect(w * 0.10, h * 0.90, w * 0.485, h * 0.955)); m = np.maximum(m, q.rect(w * 0.515, h * 0.90, w * 0.90, h * 0.955)); q.spray(m, WHITE, over=0.09); q.wear(0.45, 0.4, 0.20, scratches=4)


def _smoke(q):
    _lines(q, [('VORSICHT', 1.55), ('NEBELMITTEL GELADEN', 1.15)], YELLOW, bottom=q.h); q.wear(0.42, 0.45, 0.28, scratches=4)


def _ammo_chalk(q):
    """what is left in the racks, kept by the loader: kinetic and multi-purpose rounds, tallied, wiped and written anew"""
    w, h = q.w, q.h; m = q.text('KE', w * 0.12, h * 0.27, h * 0.27, kind='chalk', jit=0.05); m = np.maximum(m, q.text('MZ', w * 0.12, h * 0.73, h * 0.27, kind='chalk', jit=0.05)); g = np.random.RandomState(4)
    for r, n in ((0, 13), (1, 8)):
        x = w * 0.29; y = h * (0.27 + 0.46 * r)
        for i in range(n):
            if i % 5 == 4: m = np.maximum(m, q.line([(x - 2.55 + g.uniform(-0.1, 0.1), y + 0.95), (x + 0.05, y - 0.9)], 0.20)); x += 0.75; continue
            m = np.maximum(m, q.line([(x + g.uniform(-0.1, 0.1), y - 1.15 + g.uniform(-0.15, 0.15)), (x + g.uniform(-0.12, 0.12), y + 1.15 + g.uniform(-0.15, 0.15))], 0.20)); x += 0.62
    q.lay(_ss(-0.2, 0.5, q.n(0.16, seed=70)) * 0.10 * q.blur(q.rect(1.5, 1.2, w - 1.5, h - 1.2), 0.8), CHALK); q.chalk(np.clip(q.blur(m, 0.05) * 1.3, 0, 1), rain=0.25); q.wear(0.10, 0.2, 0.08)


def _gun_name(q):
    m = q.text('ELSTER', q.w * 0.5, q.h * 0.44, q.h * 0.56, kind='din', weight=520, width=100, track=0.30, jit=0.018, fit=q.w * 0.92); m = np.maximum(m, q.line([(q.w * 0.07, q.h * 0.88), (q.w * 0.93, q.h * 0.865)], 0.24)); q.brush(m, WHITE, runs=2); q.wear(0.34, 0.4, 0.22, scratches=3)


def _range_card(q):
    """the gunner's range card in chalk on the roof in front of him: his arc, what stands where, how far"""
    w, h = q.w, q.h; c = (w * 0.5, h * 0.94); L = lambda a, r: (c[0] + r * np.sin(np.radians(a)), c[1] - r * np.cos(np.radians(a))); m = q.line([L(-46, 0.8), L(-46, h * 0.80)], 0.15); m = np.maximum(m, q.line([L(45, 0.8), L(45, h * 0.80)], 0.15))
    for r in (0.40, 0.72): m = np.maximum(m, q.line([L(a, h * r + 0.06 * np.sin(a * 0.3)) for a in range(-46, 47, 7)], 0.13))
    x, y = L(-22, h * 0.80); m = np.maximum(m, q.line([(x - 0.45, y + 0.5), (x - 0.45, y - 0.25), (x, y - 1.0), (x + 0.45, y - 0.25), (x + 0.45, y + 0.5)], 0.13, True)); m = np.maximum(m, q.line([(x, y - 1.0), (x, y - 1.5)], 0.12)); x, y = L(20, h * 0.56); m = np.maximum(m, q.line([(x - 0.9, y + 0.2), (x - 0.4, y - 0.3), (x + 0.4, y - 0.3), (x + 0.9, y + 0.2)], 0.14)); m = np.maximum(m, q.line([(x - 1.0, y - 0.55), (x + 1.0, y - 0.55)], 0.12))
    for s, a, r, z in (('780', -28, 0.62, 1.05), ('420', 6, 0.50, 1.0), ('1150', 28, 0.84, 1.0), ('300', -14, 0.27, 0.95)): x, y = L(a, h * r); m = np.maximum(m, q.text(s, x, y, z, kind='chalk', jit=0.05, turn=-a * 0.35))
    q.chalk(np.clip(q.blur(m, 0.04) * 1.35, 0, 1), rain=0.28); q.wear(0.10, 0.0, 0.05, rub=0.25)


def _aerial(q):
    w, h = q.w, q.h; Y = (0.76, 0.575, 0.145); x, y, s = 2.35, h * 0.52, h * 0.44; q.lay(q.poly((x, y - s), (x + s * 1.08, y + s * 0.80), (x - s * 1.08, y + s * 0.80)), BLACK); q.lay(q.poly((x, y - s * 0.70), (x + s * 0.80, y + s * 0.65), (x - s * 0.80, y + s * 0.65)), Y); q.lay(q.poly((x + 0.18, y - s * 0.38), (x - 0.34, y + 0.24), (x - 0.02, y + 0.20), (x - 0.22, y + s * 0.58), (x + 0.36, y + 0.02), (x + 0.04, y + 0.04)), BLACK)
    m = 0
    for i, t in enumerate(('ANTENNE', 'NICHT BERÜHREN', 'BEI FUNKBETRIEB')): m = np.maximum(m, q.text(t, w * 0.41, h * (0.24 + 0.27 * i), (0.95, 0.72, 0.72)[i], align='l', bridge=False, width=86, fit=w * 0.55))
    q.spray(m, WHITE, over=0.05, soft=0.02); q.wear(0.35, 0.3, 0.25, rub=0.2, scratches=4)


def _step(q):
    """no step: a boot sole struck through, for the lid of the sight"""
    w, h = q.w, q.h; x, y = 2.35, h / 2; m = np.maximum(q.rect(x - 0.52, y - 1.45, x + 0.52, y + 0.15, 0.5), q.rect(x - 0.42, y + 0.45, x + 0.42, y + 1.3, 0.35)); 
    for i in range(3): m = m * (1 - q.rect(x - 0.6, y - 1.0 + 0.42 * i, x + 0.6, y - 0.87 + 0.42 * i))
    d = q.line([(x - 1.45, y + 1.45), (x + 1.45, y - 1.45)], 0.34); m = np.maximum(m * (1 - q.line([(x - 1.45, y + 1.45), (x + 1.45, y - 1.45)], 0.75)), d); m = np.maximum(m, _ss(0.20, 0.13, np.abs(np.hypot(q.x - x, q.y - y) - 2.0)))
    for i, t in enumerate(('NICHT', 'BETRETEN')): m = np.maximum(m, q.text(t, w * 0.40, h * (0.335 + 0.33 * i), 1.12, bridge=True, align='l', width=92, fit=w * 0.57))
    q.spray(m, YELLOW, over=0.07); q.wear(0.40, 0.2, 0.25, rub=0.35, scratches=6)


def _data(q):
    """maker's plate of the sight: etched aluminium, five fields, four rivets"""
    w, h = q.w, q.h; q.lay(q.rect(0.10, 0.10, w - 0.10, h - 0.10, 0.18), np.array(ALU) * 0.72 * (1 + 0.05 * q.n(0.4, 9, 2, 1))[..., None]); q.lay(q.rect(0.55, 0.28, w - 0.55, h * 0.33, 0.05), (0.075, 0.078, 0.070)); q.lay(q.text('ZIELGERÄT 105', w / 2, h * 0.195, 0.52, weight=600, width=88, fit=w * 0.72), (0.70, 0.70, 0.67)); m = 0
    for i, (a, b) in enumerate((('GERÄT-NR.', '04471'), ('BAUJAHR', '1986'), ('GEWICHT', '212 kg'))):
        y = h * (0.46 + 0.185 * i); m = np.maximum(m, q.text(a, 0.75, y, 0.36, align='l', weight=500, width=85)); m = np.maximum(m, q.text(b, w * 0.55, y, 0.42, align='l', weight=600)); m = np.maximum(m, q.rect(0.6, y + 0.32, w - 0.6, y + 0.37))
    q.lay(m, (0.10, 0.10, 0.09)); [q.lay(q.disc(x, y, 0.15), (0.34, 0.34, 0.31)) for x in (0.32, w - 0.32) for y in (0.30, h - 0.30)]; q.wear(0.10, 0.4, 0.28, scratches=7, hold=0.75)


def _rescue(q):
    """for whoever has to get the driver out: which way the lid goes"""
    w, h = q.w, q.h; m = np.maximum(q.rect(3.0, h * 0.175 - 0.3, w - 1.0, h * 0.175 + 0.3), q.poly((3.2, h * 0.175 - 0.95), (1.2, h * 0.175), (3.2, h * 0.175 + 0.95))) * (1 - q.rect(5.6, 0, 5.85, h * 0.4)); q.spray(m, (0.62, 0.145, 0.09)); m = q.text('FAHRERLUKE', w / 2, h * 0.52, 1.35, bridge=True, width=90, fit=w * 0.93); m = np.maximum(m, q.text('AUSSEN ÖFFNEN', w / 2, h * 0.82, 1.05, bridge=True, width=88, fit=w * 0.93)); q.spray(m, WHITE); q.wear(0.40, 0.3, 0.30, rub=0.25, scratches=4)


def _boots(q, n=2, st=0.09):
    """prints of muddy combat boots, 29 cm long, one after the other: cleats of the sole, the heel, less mud with every step"""
    w, h = q.w, q.h
    for i in range(n):
        x, y, a = w * (0.29 + 0.42 * (i % 2)), h * (0.51 + st - 2 * st * i) if n > 1 else h / 2, np.radians((5, -7, 3)[i % 3]); u = (q.x - x) * np.cos(a) + (q.y - y) * np.sin(a); v = -(q.x - x) * np.sin(a) + (q.y - y) * np.cos(a); u = u * (1 if i % 2 else -1)
        half = np.interp(v, [-6.2, -5.4, -3.6, -1.6, 0.8, 2.6, 5.0, 6.0, 6.4], [0.3, 1.5, 2.15, 2.05, 1.45, 1.35, 1.6, 1.2, 0.2]); m = _ss(0.12, -0.12, np.abs(u - 0.25 * np.clip(-v, 0, 6) / 6) - half) * _ss(-6.5, -6.2, v) * _ss(6.4, 6.1, v); m = m * (1 - _ss(1.9, 2.1, v) * _ss(3.0, 2.8, v))
        cl = _ss(0.20, 0.34, np.abs(((v + 0.35 * np.abs(u)) / 1.05) % 1 - 0.5)); edge = _ss(0.42, 0.18, half - np.abs(u)); m = m * np.maximum(cl, edge * 0.9) * _ss(-0.45, 0.25, q.n(0.45, seed=90 + i) + 0.70 * q.n(2.2, seed=95 + i) + 0.02 - 0.18 * i); q.lay(q.blur(m, 0.07) * (0.62 - 0.14 * i), np.array((0.50, 0.44, 0.335)) * (1 + 0.12 * q.n(1.0, seed=99))[..., None])


def _reflector(q):
    """round red reflector of the traffic code, dull with dust"""
    c = q.w / 2; r = np.hypot(q.x - c, q.y - c); q.lay(_ss(c - 0.10, c - 0.18, r), (0.09, 0.09, 0.085)); g = 0.75 + 0.25 * (np.sin(q.x * 9) * np.sin(q.y * 9) > 0); q.lay(_ss(c - 0.42, c - 0.50, r), np.array((0.47, 0.045, 0.035)) * g[..., None]); q.wear(0.10, 0.3, 0.30, scratches=2, hold=0.6)


# ---------------------------------------------------------------- the list
# name: part, at, n, up, (w, h); fitted to the mesh of tank_w.py by place.py, held to it by check_marks.py
PLACES = dict(
    turret_no_l=('turret', (-16.147, 55.930, 12.650), (-0.02947, 0.99817, -0.05273), (-0.00156, 0.05270, 0.99861), (26, 11.6)),
    turret_no_r=('turret', (-16.147, -55.930, 12.650), (-0.02947, -0.99817, -0.05273), (-0.00156, -0.05270, 0.99861), (26, 11.6)),
    turret_no_rear=('turret', (-90.400, -15.200, 21.200), (-1.00000, 0.00000, 0.00000), (0.00000, -0.02094, 0.99978), (22, 10.6)),
    plate_front=('hull', (139.793, -0.000, 42.524), (0.43921, -0.00000, 0.89838), (-0.89838, 0.00000, 0.43921), (22.6, 4.8)),
    plate_rear=('hull', (-143.366, 0.000, 45.348), (-0.99083, 0.00000, -0.13511), (-0.13511, 0.00000, 0.99083), (10.6, 7.4)),
    tac_front=('hull', (105.267, 43.400, 59.334), (0.45158, -0.00000, 0.89223), (-0.89223, -0.00000, 0.45158), (20, 12.6)),
    tac_rear=('hull', (-149.000, 16.900, 39.700), (-1.00000, 0.00000, 0.00000), (0.00000, 0.00000, 1.00000), (14.6, 8.6)),
    mlc_front=('hull', (107.230, -45.200, 58.341), (0.45158, 0.00000, 0.89223), (-0.89223, 0.00000, 0.45158), (11.4, 11.4)),
    leitkreuz=('hull', (-149.000, 30.400, 39.400), (-1.00000, 0.00000, 0.00000), (0.00000, 0.00000, 1.00000), (7.6, 7.6)),
    glacis_brake=('hull', (126.088, -0.000, 49.776), (0.44464, 0.00000, 0.89571), (-0.89571, 0.00000, 0.44464), (11, 5.4)),
    lash_front_l=('hull', (116.331, 38.600, 53.735), (0.45158, -0.00000, 0.89223), (-0.89223, -0.00000, 0.45158), (7.4, 1.8)),
    lash_front_r=('hull', (116.331, -38.600, 53.735), (0.45158, 0.00000, 0.89223), (-0.89223, 0.00000, 0.45158), (7.4, 1.8)),
    rail_chalk=('hull', (69.000, -61.730, 56.257), (-0.00662, -0.75830, 0.65187), (0.00569, 0.65185, 0.75833), (25, 11)),
    loading_data=('hull', (93.500, -62.111, 56.065), (-0.00675, -0.75853, 0.65161), (0.00580, 0.65158, 0.75856), (14.5, 8.6)),
    first_aid=('hull', (46.400, 62.053, 56.284), (-0.00118, 0.74684, 0.66500), (0.00105, -0.66500, 0.74684), (10.5, 9.4)),
    bin_l0=('hull', (-74.900, 65.857, 58.422), (-0.00000, 0.65910, 0.75205), (0.00000, -0.75205, 0.65910), (12.4, 3.6)),
    bin_l1=('hull', (-13.600, 65.857, 58.422), (0.00000, 0.65910, 0.75205), (-0.00000, -0.75205, 0.65910), (14, 3.6)),
    bin_l2=('hull', (27.400, 65.857, 58.422), (0.00000, 0.65910, 0.75205), (-0.00000, -0.75205, 0.65910), (12, 3.6)),
    bin_r0=('hull', (-54.600, -65.857, 58.422), (0.00000, -0.65910, 0.75205), (-0.00000, 0.75205, 0.65910), (12.5, 3.6)),
    bin_r1=('hull', (41.400, -65.857, 58.422), (-0.00000, -0.65910, 0.75205), (0.00000, 0.75205, 0.65910), (13.6, 4.2)),
    skirt_l=('hull', (99.000, 72.711, 43.200), (0.00000, 0.99984, 0.01768), (-0.00000, -0.01768, 0.99984), (17, 5.6)),
    skirt_r=('hull', (99.000, -72.711, 43.200), (0.00000, -0.99984, 0.01768), (-0.00000, 0.01768, 0.99984), (17, 5.6)),
    skirt_chalk=('hull', (-15.000, 72.684, 39.600), (-0.00000, 0.99983, 0.01863), (0.00000, -0.01863, 0.99983), (17, 10)),
    hot_l=('hull', (-113.989, 54.300, 59.789), (-0.01033, 0.00000, 0.99995), (-0.00000, -1.00000, 0.00000), (21, 3.1)),
    hot_r=('hull', (-113.989, -54.300, 59.789), (-0.01033, -0.00000, 0.99995), (-0.00000, 1.00000, 0.00000), (21, 3.1)),
    engine_cover=('hull', (-104.496, 27.000, 60.587), (-0.01033, -0.00000, 0.99995), (0.99995, -0.00000, 0.01033), (22, 11)),
    oil_chalk=('hull', (-100.497, -27.000, 60.628), (-0.01033, 0.00000, 0.99995), (0.99995, 0.00000, 0.01033), (19, 6.5)),
    fuel=('hull', (-128.495, 28.500, 60.339), (-0.01033, 0.00000, 0.99995), (0.99995, 0.00000, 0.01033), (14.4, 9.6)),
    coolant=('hull', (-128.495, -28.500, 60.339), (-0.01033, -0.00000, 0.99995), (0.99995, -0.00000, 0.01033), (14.4, 9.6)),
    phone=('hull', (-148.600, 41.000, 43.500), (-1.00000, 0.00000, 0.00000), (0.00000, 0.00000, 1.00000), (4.2, 7.4)),
    towing=('hull', (-142.950, 21.000, 57.150), (-0.92690, -0.00000, 0.37530), (0.37530, 0.00000, 0.92690), (19, 2.6)),
    badge_l=('turret', (-22.151, 52.537, 24.600), (-0.02585, 0.84530, 0.53367), (0.01631, -0.53342, 0.84570), (10.5, 7)),
    badge_r=('turret', (-22.151, -52.537, 24.600), (-0.02585, -0.84530, 0.53367), (0.01631, 0.53342, 0.84570), (10.5, 7)),
    smoke_l=('turret', (21.056, 51.883, 10.000), (0.27030, 0.96122, -0.05466), (0.01480, 0.05262, 0.99850), (18, 5.2)),
    smoke_r=('turret', (21.056, -51.883, 10.000), (0.27030, -0.96122, -0.05466), (0.01480, -0.05262, 0.99850), (18, 5.2)),
    ammo_lid=('turret', (-52.690, 49.417, 11.203), (-0.39682, 0.91573, -0.06300), (-0.02505, 0.05781, 0.99801), (12.6, 4.8)),
    ammo_chalk=('turret', (-50.491, 45.950, 24.812), (-0.33368, 0.76875, 0.54560), (0.21724, -0.50049, 0.83805), (17.6, 9)),
    gun_name=('barrel', (27.517, 14.875, -4.100), (0.45840, 0.88874, -0.00000), (0.00000, 0.00000, 1.00000), (15, 4.6)),
    range_card=('turret', (17.000, 3.000, 41.500), (0.00000, 0.00000, 1.00000), (1.00000, 0.00000, 0.00000), (13, 10.6)),
    aerial=('turret', (-49.600, -23.600, 41.500), (0.00000, 0.00000, 1.00000), (-0.80000, -0.60000, 0.00000), (11, 4.4)),
    sight_step=('turret', (14.404, -20.500, 49.726), (0.03553, 0.00000, 0.99937), (0.99937, -0.00000, -0.03553), (12.5, 5)),
    sight_plate=('turret', (23.700, -11.460, 46.344), (0.00388, 0.99442, 0.10545), (-0.00041, -0.10545, 0.99442), (8, 4.2)),
    nbc_cover=('hull', (87.593, 25.000, 62.572), (-0.01033, -0.00000, 0.99995), (-0.99995, 0.00000, -0.01033), (20, 6.4)),
    hydraulics=('hull', (82.401, 47.000, 61.818), (-0.01033, 0.00000, 0.99995), (-0.99995, -0.00000, -0.01033), (10.5, 3.6)),
    driver_rescue=('hull', (83.001, -5.600, 61.824), (-0.01033, 0.00000, 0.99995), (-0.99995, -0.00000, -0.01033), (11, 6.4)),
    boots_deck=('hull', (-104.300, 8.150, 60.600), (-0.01033, 0.00000, 0.99995), (0.99900, 0.03000, 0.00000), (7.9, 18.6)),
    boots_roof=('turret', (-35.500, -27.300, 41.500), (0.00000, 0.00000, 1.00000), (0.25900, 0.96600, 0.00000), (9.4, 14.4)),
    boots_bow=('hull', (61.000, 45.000, 61.600), (-0.01033, 0.00000, 0.99995), (-0.25900, -0.96600, 0.00000), (10, 15)),
    reflector_l=('hull', (-147.000, 66.500, 44.500), (-1.00000, 0.00000, 0.00000), (0.00000, 0.00000, 1.00000), (3.6, 3.6)),
    reflector_r=('hull', (-147.000, -66.500, 44.500), (-1.00000, 0.00000, 0.00000), (0.00000, 0.00000, 1.00000), (3.6, 3.6)),
    ruck=('turret', (-96.300, 25.680, 17.600), (-0.99000, 0.00000, 0.10000), (0.10000, 0.00000, 0.99000), (4.2, 1.7)),
)

_K, _G = ('keep', 'keep', 0.12), ('faint', 'keep', 0.10)          # winter, dmg, gloss
# name: drawing, px a unit, last LOD, winter, dmg, gloss
_WHAT = dict(
    turret_no_l=(lambda q: _number(q, patch=True), 12, 3, 'repaint', 'keep', 0.12), turret_no_r=(lambda q: _number(q, age=0.52), 12, 3, 'repaint', 'keep', 0.12), turret_no_rear=(_number_rear, 14, 2, 'repaint', 'keep', 0.12),
    plate_front=(_plate, 14, 2, 'keep', 'keep', 0.35), plate_rear=(lambda q: _plate(q, True), 14, 2, 'keep', 'burnt', 0.35), tac_front=(lambda q: _tactical(q, 0.30, 0.30), 12, 3, 'repaint', 'keep', 0.12), tac_rear=(lambda q: _tactical(q, 0.40, 0.40), 14, 2, 'repaint', 'burnt', 0.12),
    mlc_front=(_mlc, 12, 3, 'keep', 'keep', 0.18), leitkreuz=(_convoy, 12, 2, 'keep', 'burnt', 0.20),
    glacis_brake=(_stencil([('LENKBREMSE', 1.35), ('NACHSTELLEN', 1.35)], 0.5, 0.32), 14, 1, *_G), lash_front_l=(_stencil([('ZURRÖSE', 1.1)], 0.45, 0.32), 14, 1, *_G), lash_front_r=(_stencil([('ZURRÖSE', 1.1)], 0.62, 0.32), 14, 1, *_G),
    rail_chalk=(_rail, 12, 2, 'gone', 'keep', 0.0), loading_data=(_stencil([('KAMPFPANZER 105 MM', 1.25), ('GEFECHTSGEWICHT  42,4 t', 0.98), ('L 9,54   B 3,37   H 2,64 m', 0.98), ('BRÜCKENKLASSE 43', 0.98)], 0.33, 0.24, frame=0.15, fit=0.89), 15, 1, *_G), first_aid=(_first_aid, 13, 2, 'keep', 'gone', 0.18),
    bin_l0=(_brushed('Kocher', 1.70, wear=0.35, line=True, runs=0), 13, 1, *_G), bin_l1=(_stencil([('KETTENWERKZEUG', 1.55)], 0.55, 0.32, width=85), 13, 1, 'faint', 'gone', 0.1), bin_l2=(_stencil([('BORDWERKZEUG', 1.45)], 0.42, 0.30, width=88), 13, 1, *_G), bin_r0=(_stencil([('TARNNETZ', 1.7)], 0.45, 0.32), 13, 1, 'faint', 'burnt', 0.1), bin_r1=(_fire, 13, 1, 'keep', 'keep', 0.25),
    skirt_l=(_stencil([('KETTENSPANNUNG PRÜFEN', 1.3), ('DURCHHANG 3 BIS 4 CM', 1.3)], 0.55, 0.46), 14, 1, *_G), skirt_r=(_stencil([('KETTENSPANNUNG PRÜFEN', 1.3), ('DURCHHANG 3 BIS 4 CM', 1.3)], 0.70, 0.50), 14, 1, 'faint', 'gone', 0.1),
    skirt_chalk=(_column, 12, 1, 'gone', 'keep', 0.0),
    hot_l=(_hot, 13, 1, 'keep', 'keep', 0.05), hot_r=(_hot, 13, 1, 'keep', 'gone', 0.05), engine_cover=(_engine, 13, 1, *_G), oil_chalk=(_oil, 12, 1, 'gone', 'gone', 0.0), fuel=(_fuel, 13, 2, 'keep', 'keep', 0.15), coolant=(_coolant, 13, 1, 'faint', 'burnt', 0.12),
    phone=(_phone, 18, 1, 'keep', 'burnt', 0.25), towing=(_stencil([('ABSCHLEPPEN NUR MIT GETRIEBE', 0.98), ('IN STELLUNG  „N“', 0.98)], 0.42, 0.36), 15, 1, 'faint', 'burnt', 0.1),
    badge_l=(_hedgehog, 13, 2, 'faint', 'keep', 0.12), badge_r=(_hedgehog, 13, 2, 'faint', 'keep', 0.12), smoke_l=(_smoke, 13, 1, 'keep', 'burnt', 0.12), smoke_r=(_smoke, 13, 1, 'keep', 'keep', 0.12),
    ammo_lid=(_stencil([('MUNITIONSLUKE', 1.3), ('VERRIEGELN', 1.0)], 0.45, 0.28), 14, 1, *_G), ammo_chalk=(_ammo_chalk, 12, 1, 'gone', 'gone', 0.0), gun_name=(_gun_name, 12, 2, 'faint', 'keep', 0.12),
    range_card=(_range_card, 20, 1, 'gone', 'keep', 0.0), aerial=(_aerial, 26, 0, 'faint', 'keep', 0.15), sight_step=(_step, 22, 1, 'faint', 'keep', 0.12), sight_plate=(_data, 36, 0, 'keep', 'keep', 0.45),
    nbc_cover=(_stencil([('ABC-SCHUTZANLAGE', 1.55), ('FILTERWECHSEL  10.87', 1.1)], 0.45, 0.32), 13, 1, *_G), hydraulics=(_stencil([('HYDRAULIKÖL', 1.15), ('H-515', 0.95)], 0.42, 0.30), 14, 1, *_G), driver_rescue=(_rescue, 14, 1, 'faint', 'keep', 0.12),
    boots_deck=(lambda q: _boots(q, st=0.145), 11, 1, 'gone', 'keep', 0.0), boots_roof=(_boots, 14, 1, 'gone', 'keep', 0.0), boots_bow=(_boots, 11, 1, 'gone', 'keep', 0.0), reflector_l=(_reflector, 20, 1, 'keep', 'keep', 0.8), reflector_r=(_reflector, 20, 1, 'keep', 'gone', 0.8),
    ruck=(_stencil([('214/3', 1.08)], 0.25, 0.2, width=78), 24, 0, 'keep', 'keep', 0.0))


_DRAWN = dict(tac_front=(17, 10), tac_rear=(12, 7.1))          # drawn at this size in the middle of a larger sheet
_SEED = dict(tac_front=402, hydraulics=77, nbc_cover=31, glacis_brake=64, bin_r0=58, bin_l1=83)


def _art(fn, w, h, seed):
    def art(px_w, px_h): q = Sheet(w, h, int(px_w), int(px_h), seed); fn(q); return q.done()
    return art


def _inset(fn, w, h, seed, W, H):
    """a drawing of w x h in the middle of a clear sheet of W x H: room for the olive field the winter wash leaves round it"""
    top = _art(fn, w, h, seed)

    def art(px_w, px_h):
        a, b = int(round(px_w * w / W)), int(round(px_h * h / H)); q = top(a, b); o = np.zeros((int(px_h), int(px_w), 4), np.float32); m = q[..., 3:]; o[..., :3] = (q[..., :3] * m).sum((0, 1)) / max(m.sum(), 1e-6); y, x = (int(px_h) - b) // 2, (int(px_w) - a) // 2; o[y:y + b, x:x + a] = q; return o
    return art


def _winter_art(top, w, h, seed, m0=0.55):
    """the same mark on a field of olive with a brushed edge: the crew washed round it, or a white sign would be lost on the lime (winter='repaint'). top: its clean drawing"""

    def art(px_w, px_h):
        q = Sheet(w, h, int(px_w), int(px_h), seed + 1); m = _ss(0.42, 0.58, q.blur(q.rect(m0, m0, w - m0, h - m0, 0.4), 0.35 + 0.25 * (m0 > 0.6)) + 0.20 * q.n(0.5, 3.0, 3, 80) + 0.10 * q.n(1.1, seed=81) + (0.22 * q.n(0.22, 0.45, 2, 84) if m0 > 0.6 else 0)); m = m * _ss(0.0, 0.35, np.minimum(np.minimum(q.x, w - q.x), np.minimum(q.y, h - q.y)))
        q.lay(m * 0.97, np.array([0.225, 0.235, 0.170]) * (1 + 0.10 * q.n(0.5, 5.0, 2, 82))[..., None]); q.lay(_ss(0.16, 0.48, q.blur(0.5 + 0.5 * q.n(0.14, 1.5, 2, 83), 0.10) * 2 - 1) * 0.30 * m, (0.60, 0.60, 0.55))
        f, t = q.done(), top(px_w, px_h); a = t[..., 3:] + f[..., 3:] * (1 - t[..., 3:]); return np.clip(np.concatenate([(t[..., :3] * t[..., 3:] + f[..., :3] * f[..., 3:] * (1 - t[..., 3:])) / np.maximum(a, 1e-4), a], 2), 0, 1)
    return art


# beside the contract's keys: art_winter, only where winter is 'repaint': what to draw over the lime wash in place of art
MARKS = [dict(name=n, part=p, at=at, n=nn, up=up, size=(w, h), art=_inset(_WHAT[n][0], *_DRAWN[n], _SEED.get(n, 11 + 7 * i), w, h) if n in _DRAWN else _art(_WHAT[n][0], w, h, _SEED.get(n, 11 + 7 * i)), px=round(_WHAT[n][1] * (1.3 if _WHAT[n][1] < 16 else 1.0), 1), wear=_WHAT[n][6] if len(_WHAT[n]) > 6 else 0.0 if min(w, h) < 11 else 0.05, upto=_WHAT[n][2], winter=_WHAT[n][3], dmg=_WHAT[n][4], gloss=_WHAT[n][5])
         for i, (n, (p, at, nn, up, (w, h))) in enumerate(PLACES.items())]
for _i, _m in enumerate(MARKS):
    if _m['name'] in ('mlc_front', 'first_aid', 'hot_l', 'hot_r'): _m['hug'] = 1
    if _m['name'] == 'turret_no_l': _m['art_gold'] = _art(_number, *_m['size'], _SEED.get(_m['name'], 11 + 7 * _i))          # no olive patch on gold
    if _m['winter'] == 'repaint': _m['art_winter'] = _winter_art(_m['art'], *_m['size'], _SEED.get(_m['name'], 11 + 7 * _i), 0.7 if _m['name'] in _DRAWN else 0.55)


def sheet(path, px=11, W=1500):
    """contact sheet on the tank's paint, all marks at one scale"""
    yy, xx = np.mgrid[0:1, 0:W]; row = [[]]; x = 10
    for m in MARKS:
        w = int(m['size'][0] * px)
        if x + w > W - 10: row.append([]); x = 10
        row[-1].append((x, m)); x += max(w, 95) + 16
    H = sum(int(max(m['size'][1] for _, m in r) * px) + 26 for r in row) + 10; g = np.random.RandomState(1); im = np.tile(np.array([0.232, 0.241, 0.176], np.float32), (H, W, 1)); 
    for s, a in ((90, 0.035), (22, 0.025), (3, 0.03)): im += (np.asarray(Image.fromarray(g.uniform(-1, 1, (H // s + 2, W // s + 2)).astype(np.float32)).resize((W, H), Image.BICUBIC)) * a)[..., None] * 0.5
    im += 0.045; y = 8; lab = []
    for r in row:
        rh = int(max(m['size'][1] for _, m in r) * px)
        for x, m in r: a = m['art'](int(m['size'][0] * px), int(m['size'][1] * px)); h, w = a.shape[:2]; s = im[y:y + h, x:x + w]; im[y:y + h, x:x + w] = s * (1 - a[..., 3:]) + a[..., :3] * a[..., 3:]; lab.append((x, y + rh + 2, '%s %gx%g' % (m['name'], *m['size'])))
        y += rh + 26
    o = Image.fromarray((np.clip(im, 0, 1) * 255).astype(np.uint8)); d = ImageDraw.Draw(o); f = ImageFont.truetype(os.path.join(_FD[0], 'arial.ttf'), 11); [d.text((x, y), t, fill=(150, 165, 140), font=f) for x, y, t in lab]; o.save(path); return o.size


if __name__ == '__main__':
    import sys
    print(sheet(sys.argv[1] if len(sys.argv) > 1 else 'marks_w_sheet.png', float(sys.argv[2]) if len(sys.argv) > 2 else 11))
