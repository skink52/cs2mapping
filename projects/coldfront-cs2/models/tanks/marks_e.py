"""Painted marks of cf_tank_e, the East's tank of mg_coldfront: turret number, unit sign, registration, notes on tanks, boxes, caps and hatches, what
the crew brushed and chalked on it. Every number, sign and plate is invented. German of the East side's army. Why and where: marks_e.md.

    from marks_e import MARKS          a list of dicts; q["art"](px_w, px_h) -> float32 RGBA 0..1, row 0 = top, straight (not premultiplied) alpha
    python marks_e.py sheet.png        all marks at one scale on the tank's green

at, n, up in the part's own frame (KIT.md "A part"), text runs along up x n. Places were taken from the mesh of LOD0 (test_places.py checks them).
Extra keys, may be ignored: bend = how far the plate leaves the box's plane (u): lay these on the mesh, a flat quad would float or sink;
round = True: only a disc is painted; repaint = colour of the number painted anew over the winter wash. numpy, PIL and fonts of this PC only.
AI-generated (Claude) for skink52. Rendered with our own renderer only.
"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

WHITE, CHALK, BLACK = (0.85, 0.84, 0.77), (0.87, 0.87, 0.84), (0.055, 0.055, 0.050)
YELLOW, RED, DUST = (0.74, 0.56, 0.085), (0.43, 0.075, 0.050), (0.47, 0.42, 0.335)
LIME, WRED = (0.745, 0.745, 0.715), (0.27, 0.030, 0.026)          # the wash of the winter skin; the number's red over it
FIELD = (0.302, 0.320, 0.238)          # the tank's green, tank_e.py
SS = 3
FDIR = [r'C:\Windows\Fonts', '/usr/share/fonts/truetype/dejavu']
# DIN 1451 (Bahnschrift) is the lettering German stencil sets, plates and type plates were cut to
FACES = {'din': ('bahnschrift.ttf', (700, 87)), 'dinc': ('bahnschrift.ttf', (700, 75)), 'dinl': ('bahnschrift.ttf', (500, 75)), 'num': ('bahnschrift.ttf', (700, 90)),
         'hand': ('segoepr.ttf', None), 'handb': ('segoeprb.ttf', None)}


# ---------------------------------------------------------------- tools
def step(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def font(face, size):
    f, ax = FACES[face]
    for n in (f, 'arialbd.ttf', 'DejaVuSansCondensed-Bold.ttf'):
        for d in FDIR:
            if os.path.exists(os.path.join(d, n)):
                t = ImageFont.truetype(os.path.join(d, n), max(4, int(round(size))))
                if n == f and ax:
                    try: t.set_variation_by_axes(list(ax))
                    except Exception: pass
                return t
    return ImageFont.load_default()


class Board:
    """drawing board in units: origin in the middle, y up; masks are drawn SS times finer than asked for"""
    def __init__(s, size, px_w, px_h, seed=0):
        s.w, s.h = size; s.pw, s.ph = int(px_w), int(px_h); s.k = s.pw / s.w; s.ky = s.ph / s.h; s.seed = seed; s.K = s.k * SS; s.rng = np.random.RandomState(seed + 7); s.im = s.new(); s.whole = s.new(); s.solid = None          # whole: the letters without their ties; solid: the same after take()

    def new(s): return Image.new('L', (s.pw * SS, s.ph * SS), 0)

    def xy(s, x, y): return (x + s.w / 2) * s.k * SS, (s.h / 2 - y) * s.ky * SS

    def noise(s, f, oc=3, seed=0, fy=None):
        """fractal noise, about -1..1, f = cells a unit along the width, fy along the height"""
        r = np.zeros((s.ph, s.pw), np.float32); fy = fy or f; g = np.random.RandomState(s.seed * 97 + seed); a, t = 1.0, 0.0
        for _ in range(oc):
            nx, ny = s.w * f, s.h * fy; G = g.uniform(-1, 1, (int(ny) + 5, int(nx) + 5)).astype(np.float32); ox, oy = g.uniform(1, 2, 2)
            r += a * np.asarray(Image.fromarray(G).resize((s.pw, s.ph), Image.BICUBIC, box=(ox, oy, min(ox + nx, G.shape[1]), min(oy + ny, G.shape[0]))), np.float32)
            t += a * a; a *= 0.55; f *= 2.1; fy *= 2.1
        return r / np.sqrt(t) * 1.25

    # shapes, all into the current mask
    def poly(s, P, v=255): ImageDraw.Draw(s.im).polygon([s.xy(*p) for p in P], fill=v)

    def box(s, x0, y0, x1, y1, v=255): s.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], v)

    def disc(s, x, y, r, v=255): a, b = s.xy(x - r, y + r); c, d = s.xy(x + r, y - r); ImageDraw.Draw(s.im).ellipse((a, b, c, d), fill=v)

    def line(s, P, w, v=255):
        d = ImageDraw.Draw(s.im); Q = [s.xy(*p) for p in P]; r = w * s.K / 2; d.line(Q, fill=v, width=max(1, int(round(w * s.K))), joint='curve')
        for x, y in (Q[0], Q[-1]): d.ellipse((x - r, y - r, x + r, y + r), fill=v)

    def width(s, t, h, face='din', track=0.10):
        f = font(face, 200); c = f.getbbox('H'); c = (c[3] - c[1]) / 200; return sum(f.getlength(q) for q in t) / 200 * h / c + track * h * (len(t) - 1)

    def text(s, t, x, y, h, face='din', stencil=True, track=0.10, fit=None, jit=0.0, bridge=0.115, v=255):
        """a line of text, middle at (x, y), capitals h units high. stencil: ties left across the closed letters, as the sheet needs them: narrow in small letters and in those a wide tie would turn into another one (B D O 0 8). jit: a letter's stagger (single stencils set by hand, handwriting)"""
        W = s.width(t, h, face, track)
        if fit and W > fit: h *= fit / W; W = fit
        r = font(face, 400).getbbox('H'); f = font(face, h * s.K / ((r[3] - r[1]) / 400)); b = f.getbbox('H'); d = track * h * s.K; bridge = min(bridge, 0.060) if h < 2 else bridge; X, Y = s.xy(x - W / 2, y - h / 2); g = s.rng; H = h * s.K
        for q in t:
            bw = max(1.0, (min(bridge, 0.060) if q in 'BDO08ÖQ' else bridge) * H); L = f.getlength(q); y_, x_ = Y - b[3] + g.uniform(-1, 1) * jit * H, X + g.uniform(-0.4, 0.4) * jit * H; m = s.new() if stencil or jit else None; D = ImageDraw.Draw(m if m is not None else s.im); D.text((x_, y_), q, fill=255 if m is not None else v, font=f)
            if m is not None and v: s.whole.paste(255, (0, 0), m)
            if stencil and q != ' ':
                e = D.textbbox((x_, y_), q, font=f); mx, my = (e[0] + e[2]) / 2, (e[1] + e[3]) / 2; far = H * 0.3; cut = lambda *a: D.rectangle(a, fill=0); vert = lambda c, y0, y1: cut(c - bw / 2, y0, c + bw / 2, y1); lx = e[0] + 0.40 * (e[2] - e[0])
                if q in '0OQÖ': vert(mx, e[1] - far, e[3] + far)
                elif q == '8': vert(mx, e[1] - far, my - 0.14 * H); vert(mx, my + 0.14 * H, e[3] + far)
                elif q == 'D': vert(e[0] + 0.55 * (e[2] - e[0]), e[1] - far, e[3] + far)
                elif q == 'B': c = e[0] + 0.52 * (e[2] - e[0]); vert(c, e[1] - far, e[1] + 0.25 * H); vert(c, e[3] - 0.25 * H, e[3] + far)          # its middle bar stays whole
                elif q in 'PR': vert(lx, e[1] - far, my + 0.16 * H)
                elif q == 'A': vert(mx, e[1] - far, e[1] + 0.50 * H)
                elif q in '6b': vert(mx, my, e[3] + far)
                elif q in '9': vert(mx, e[1] - far, my)
                elif q in '4': vert(e[0] + 0.36 * (e[2] - e[0]), e[3] - 0.38 * H, e[3] - 0.08 * H)
            if m is not None:
                if jit: m = m.rotate(g.uniform(-1, 1) * jit * 16, Image.BICUBIC, center=(X + L / 2, Y - H / 2))
                s.im.paste(v, (0, 0), m)
            X += L + d
        return W

    def take(s, soft=0.0, rot=0.0, warp=0.0, wf=1.2):
        """the mask so far as floats at the asked size, and a clean board. soft: blur of the edge, warp: how far the edge wanders (u), rot: degrees the stencil was held askew"""
        if warp: y, x = np.mgrid[0:s.ph, 0:s.pw].astype(np.float32); x, y = x + warp * s.k * s.noise(wf, 3, 901), y + warp * s.ky * s.noise(wf, 3, 902)
        def f(im):
            im = im.rotate(rot, Image.BICUBIC) if rot else im; im = im.filter(ImageFilter.GaussianBlur(soft * s.K)) if soft else im; a = np.asarray(im.resize((s.pw, s.ph), Image.BOX), np.float32) / 255; return (sample(a, x, y) if warp else a).astype(np.float32)
        a = f(s.im); s.solid = np.maximum(f(s.whole), a) if s.whole.getbbox() else None; s.im = s.new(); s.whole = s.new(); return a


def sample(a, x, y):
    h, w = a.shape; x, y = np.clip(x, 0, w - 1.001), np.clip(y, 0, h - 1.001); i, j = x.astype(int), y.astype(int); u, v = x - i, y - j; i1, j1 = np.minimum(i + 1, w - 1), np.minimum(j + 1, h - 1)
    return (a[j, i] * (1 - u) + a[j, i1] * u) * (1 - v) + (a[j1, i] * (1 - u) + a[j1, i1] * u) * v


def blur(a, r): return np.asarray(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(max(r, 0.01))), np.float32) / 255


def out(b, col, al): return np.dstack([np.broadcast_to(np.clip(col, 0, 1), (b.ph, b.pw, 3)), np.clip(al, 0, 1)]).astype(np.float32)


def drips(b, a, runs, seed):
    """paint that ran down from the letters' lower edges"""
    g = np.random.RandomState(b.seed + 31 + seed); m = a.copy(); core = a > 0.6; ys, xs = np.nonzero(core[:-1] & ~core[1:]); Y, X = np.arange(b.ph)[:, None], np.arange(b.pw)[None]
    for i in g.permutation(len(ys))[:runs]:
        L, w = min(g.uniform(0.6, 2.1) * b.ky, max(1.0, b.ph - ys[i] - 0.30 * b.ky)), g.uniform(0.05, 0.09) * b.k; yy = Y - ys[i]; t = np.clip(yy / L, 0, 1); c = xs[i] + w * 0.6 * np.sin(yy / b.ky * 5 + i)
        m = np.maximum(m, (yy >= 0) * (t < 1) * np.clip(w * (1 - 0.35 * t) + 0.7 - np.abs(X - c), 0, 1) * (0.75 - 0.35 * t)); m = np.maximum(m, 0.7 * np.clip(w * 1.35 + 0.6 - np.hypot(yy - L, X - c), 0, 1))
    return m.astype(np.float32)


def paint(b, a, color=WHITE, worn=0.4, chips=0.4, dust=0.25, spray=0.0, dab=0.0, brush=None, runs=0, low=0.0, dens=0.93, seed=0, sz=4.0):
    """thin paint over the mask a. sz: height of the letters (u): small ones wear in smaller spots and stay readable, or the crew would have painted them anew. worn: rubbed through to the green in clouds; chips: flaked spots, hard-edged and most along the letters' edges; dust: film of road dust; spray: mist
    outside the stencil; dab: stiff-brush stipple; brush: bristle streaks along the width; runs: drips under the letters; low: more wear towards the lower edge"""
    q_ = float(np.clip((2.4 / sz) ** 0.6, 0.75, 1.7)); w_ = float(np.clip(0.42 + 0.16 * sz, 0.45, 1.0)); worn, chips = worn * w_, chips * w_ * float(np.clip(0.25 + 0.27 * sz, 0.5, 1.0))
    n = lambda f, o, q, **k: b.noise(f * q_, o, seed + q, **k); y = np.linspace(1, 0, b.ph, dtype=np.float32)[:, None]; m = drips(b, a, runs, seed) if runs else a
    edge = np.clip(1 - blur(m if b.solid is None else np.maximum(b.solid, m), 0.16 * b.k / q_), 0, 1);          # paint does not wear faster along the ties
    al = m * dens * (1 + 0.10 * n(0.45, 2, 1))
    if dab: al *= 1 - dab * step(0.0, 0.9, n(4.2, 3, 2)) * 0.75
    if brush: al *= 1 - 0.55 * step(0.15, 0.95, 0.75 * n(0.45, 3, 3, fy=2.6) + 0.40 * n(0.3, 2, 17, fy=6.0) + 0.45 * n(0.4, 2, 4))
    c = 0.62 * n(0.42, 3, 5) + 0.28 * n(1.9, 2, 6) + low * (1 - y) * 0.9; al *= 1 - 0.85 * step(0.62 - 0.75 * worn, 1.35 - 0.6 * worn, c)          # rubbed thin
    c = 0.55 * n(1.5, 3, 7) + 0.40 * n(4.5, 2, 8) + 0.30 * n(0.35, 2, 9) + 0.42 * edge + low * (1 - y) * 0.5; t = 1.02 - 0.62 * chips; al *= 1 - 0.96 * step(t, t + 0.10, c)          # flaked off
    al *= 1 - 0.5 * chips * step(0.98, 1.12, 0.8 * n(0.45, 2, 10, fy=6.0) + 0.55 * n(0.35, 2, 11))          # scratches
    if spray: al = np.maximum(al, spray * blur(a, 0.30 * b.k) * (0.7 + 0.3 * n(6, 2, 12)))
    d = np.clip(dust * (0.75 + 0.7 * n(0.3, 3, 13) + 0.25 * n(3, 2, 14)) + 0.25 * low * (1 - y), 0, 0.85)[..., None]; col = np.asarray(color, np.float32) * (1 + 0.05 * n(0.8, 3, 15) + 0.03 * n(7, 1, 16))[..., None]
    return out(b, col * (1 - d) + np.asarray(DUST, np.float32) * d, al)


def chalk(b, a, color=CHALK, dens=0.72, wipe=0.3, seed=0):
    """chalk drawn over rough paint: it only takes on the high spots, and a sleeve has gone over it"""
    n = lambda f, o, q: b.noise(f, o, seed + q); g = 0.55 * n(7.5, 2, 21) + 0.45 * n(3.2, 2, 22); al = a * step(-0.75, 0.15, g) * dens * (1 - 0.7 * step(0.80 - wipe, 1.45 - wipe, n(0.25, 3, 23) + 0.15 * n(2, 2, 24)))
    return out(b, np.asarray(color, np.float32), np.maximum(al, 0.10 * wipe * blur(a, 0.35 * b.k)))


def over(*L):
    """layers, lowest first"""
    r = L[0].copy()
    for q in L[1:]:
        a, A = q[..., 3:], r[..., 3:]; o = a + A * (1 - a); r[..., :3] = np.where(o > 1e-4, (q[..., :3] * a + r[..., :3] * A * (1 - a)) / np.maximum(o, 1e-4), q[..., :3]); r[..., 3:] = o
    return np.clip(r, 0, 1)


# ---------------------------------------------------------------- the marks
def number(size, seed, h=10.4, color=WHITE, field=0, worn=0.30, chips=0.42, runs=2, low=0.0):
    """turret number: single stencils set by eye, sprayed on, gone over once with the brush"""
    def f(pw, ph):
        b = Board(size, pw, ph, seed); b.text('537', 0, 0, h, 'num', track=0.13, jit=0.012, bridge=0.085); q = paint(b, b.take(0.05, [0.5, -0.4, 0.3][seed % 3], 0.05, 0.9), color, worn, chips, 0.13, 0.10, 0.12, None, runs, low, sz=h)
        if not field: return q
        w, y = b.width('537', h, 'num', 0.13) / 2 + field, min(h / 2 + field, size[1] / 2 - 0.15); w = min(w, size[0] / 2 - 0.15); b.box(-w, -y, w, y); return over(paint(b, b.take(0.12, -0.6, 0.12, 0.5), LIME, 0.10, 0.10, 0.05, brush='x', dens=0.97, seed=60, sz=6), q)          # winter: lime laid on thick under it, broom strokes at its ends
    return f


def lines(size, L, seed=0, color=WHITE, face='din', rot=0.0, warp=0.018, soft=0.02, stencil=True, track=0.12, ink=None, **kw):
    """stencilled lines [(text, height, y)]; ink: the longest line, where the piece is larger than that (room for the winter's green field)"""
    def f(pw, ph):
        b = Board(size, pw, ph, seed)
        for t, h, y in L: b.text(t, 0, y, h, face, stencil, track, fit=ink or size[0] - 0.4)
        return paint(b, b.take(soft, rot, warp, 1.5), color, **{**dict(sz=float(np.mean([q[1] for q in L])), worn=0.30, chips=0.35, dust=0.17, spray=0.06, dab=0.16), **kw})
    return f


def sign(size, seed, r, **kw):
    """the unit's sign, invented: an open hexagon, in it a roof and a figure"""
    def f(pw, ph):
        b = Board(size, pw, ph, seed); P = lambda q: [(q * np.cos(np.radians(60 * i)), q * np.sin(np.radians(60 * i))) for i in range(6)]; b.poly(P(r)); b.poly(P(r * 0.80), 0)
        w = 0.05 * r; b.box(-w, r * 0.6, w, r, 0); b.box(-w, -r, w, -r * 0.6, 0)          # ties of the stencil
        x, y, t = 0.46 * r, 0.09 * r, 0.24 * r; b.poly([(-x, y), (0, y + 0.40 * r), (x, y), (x, y + t), (0, y + 0.40 * r + t), (-x, y + t)]); b.text('5', 0, -0.35 * r, 0.58 * r, 'num')
        return paint(b, b.take(0.03, 0.6, 0.03), WHITE, **{**dict(sz=2.6, worn=0.26, chips=0.36, dust=0.14, spray=0.08, dab=0.12), **kw})
    return f


def reg_plate(size, seed):
    """registration at the stern: a white field brushed on the mudguard, black figures through a stencil"""
    def f(pw, ph):
        b = Board(size, pw, ph, seed); w, h = size; b.box(-w / 2 + 0.3, -h / 2 + 0.3, w / 2 - 0.3, h / 2 - 0.3); g = paint(b, b.take(0.06, 0.4, 0.012, 0.6), WHITE, 0.16, 0.24, 0.26, brush='x', low=0.10, seed=8)          # a field masked with tape: straight edges, the wear inside
        b.text('VA-61', 0, 1.34, 2.05, 'dinc', track=0.13, fit=w - 1.3); b.text('2840', 0, -1.34, 2.05, 'dinc', track=0.13, fit=w - 1.3); return over(g, paint(b, b.take(0.02, 0.5, 0.015), BLACK, 0.10, 0.20, 0.12, dab=0.12, low=0.06, seed=46, sz=2.0))
    return f


def bar(size, seed, m=0.3, brush='x', warp=0.012, **kw):
    """a white patch laid on with a flat brush between two strips of tape: its edges are straight, it wears from inside"""
    def f(pw, ph):
        b = Board(size, pw, ph, seed); w, h = size[0] / 2 - m, size[1] / 2 - m; b.box(-w, -h, w, h); return paint(b, b.take(0.07, 0, warp, 0.5), WHITE, brush=brush, **{**dict(worn=0.28, chips=0.42, dust=0.24, sz=4), **kw})
    return f


def roof_bar(size, seed):
    """air recognition bar across the turret roof: straight, thick white, chipped where the crew steps on it"""
    return bar(size, seed, 0.35, worn=0.16, chips=0.55, dust=0.20, dens=0.96, sz=5)


def log_end(size, seed, r):
    """end of the unditching log, dabbed white for the driver behind: the whole cut face up to the bark, its twelve sides; the year rings show through"""
    def f(pw, ph):
        b = Board(size, pw, ph, seed); b.poly([(r * np.cos(np.radians(30 * i)), r * np.sin(np.radians(30 * i))) for i in range(12)]); q = paint(b, b.take(0.07, 0, 0.05, 0.6), WHITE, 0.24, 0.26, 0.42, dab=0.22, low=0.15, sz=3); d = np.hypot(*np.meshgrid(np.linspace(-size[0] / 2, size[0] / 2, pw), np.linspace(-size[1] / 2, size[1] / 2, ph)))
        q[..., 3] *= 1 - 0.28 * step(0.35, 0.95, np.sin(d * 9.5 + 1.9 * b.noise(0.22, 2, 77))); return q
    return f


def warn(size, seed):
    """yellow board of the laser rangefinder"""
    def f(pw, ph):
        b = Board((10.4, 4.4), pw, ph, seed); w, h = 5.0, 2.0; b.box(-w, -h, w, h); g = paint(b, b.take(0.01, 0, 0.02), YELLOW, 0.22, 0.45, 0.22, seed=3); t = 0.16; b.box(-w + t, -h + t, w - t, h - t); b.box(-w + 2 * t, -h + 2 * t, w - 2 * t, h - 2 * t, 0)
        x, y, r = -w + 2.0, -0.35, 1.5; T = [(x + r * np.cos(np.radians(a)), y + r * np.sin(np.radians(a))) for a in (90, 210, 330)]; b.line(T + T[:1], 0.17); cx, cy = x - 0.12, y - 0.10
        for i in range(12): a = np.radians(30 * i); L = 0.50 if i % 2 else 0.36; b.line([(cx, cy), (cx + L * np.cos(a), cy + L * np.sin(a))], 0.045)
        b.disc(cx, cy, 0.15); b.line([(cx, cy), (cx + 0.78, cy)], 0.06)
        for t_, h_, y_ in (('ACHTUNG LASER', 0.86, 1.02), ('NICHT IN DEN', 0.70, -0.22), ('STRAHL BLICKEN', 0.70, -1.22)): b.text(t_, 1.62, y_, h_, 'dinc', False, 0.10, fit=6.0)
        return over(g, paint(b, b.take(0.01, 0, 0.01), BLACK, 0.12, 0.20, 0.14, seed=53, sz=1.2))
    return f


def plate(size, seed, head, rows):
    """riveted type plate of the works: bright aluminium with a black ground; the fields were filled in with punches"""
    def f(pw, ph):
        b = Board(size, pw, ph, seed); w, h = size[0] / 2 - 0.12, size[1] / 2 - 0.12; al = np.array([0.50, 0.50, 0.475], np.float32); b.box(-w, -h, w, h); G = [out(b, al * (1 + 0.10 * b.noise(0.7, 3, 1) + 0.05 * b.noise(1.2, 2, 2, fy=16))[..., None], b.take())]
        n = len(rows) + 1; H = (2 * h - 0.5) / n; e = 0.60 * H; Y = [h - 0.25 - H * (i + 0.5) for i in range(n)]; lab = lambda t, y, v: b.text(t, -w + 0.45 + b.width(t, e * 0.78, 'dinl', 0.07) / 2, y, e * 0.78, 'dinl', False, 0.07, v=v)
        b.box(-w + 0.16, -h + 0.16, w - 0.16, h - 0.16); b.text(head, 0, Y[0], e * 1.05, 'dinc', False, 0.12, fit=2 * w - 1.4, v=0)
        for (t, _), y in zip(rows, Y[1:]): lab(t, y, 0); b.box(-0.2, y - e * 0.68, w - 0.42, y + e * 0.68, 0)
        G.append(paint(b, b.take(), (0.075, 0.080, 0.075), 0.2, 0.40, 0.16, seed=9, sz=1.0))
        for (_, t), y in zip(rows, Y[1:]): b.text(t, (w - 0.62) / 2, y, e * 0.88, 'dinc', False, 0.16, jit=0.05, fit=w - 0.6)
        G.append(out(b, np.full(3, 0.07, np.float32), b.take() * 0.88))
        for x in (-1, 1):
            for y in (-1, 1): b.disc(x * (w - 0.27), y * (h - 0.27), 0.16)
        G.append(out(b, np.full(3, 0.56, np.float32), b.take())); q = over(*G); d = np.clip(0.10 + 0.30 * step(0.1, 0.9, b.noise(0.5, 3, 80)), 0, 1)[..., None]; q[..., :3] = q[..., :3] * (1 - d) + np.asarray(DUST, np.float32) * d; return q
    return f


def hand(size, L, seed, face='hand', dens=0.72, wipe=0.3, extra=None, color=CHALK):
    """chalk writing [(text, height, x, y)]; extra(board) draws strokes"""
    def f(pw, ph):
        b = Board(size, pw, ph, seed)
        for t, h, x, y in L: b.text(t, x, y, h, face, False, 0.02, jit=0.045)
        if extra: extra(b)
        return chalk(b, b.take(0.02, b.rng.uniform(-1.5, 1.5), 0.04, 1.1), color, dens, wipe)
    return f


def ammo(size, seed):
    """box of 50 for the roof gun: calibre, count, kind; two dabs in the colour of the bullets' tips"""
    def f(pw, ph):
        b = Board(size, pw, ph, seed); b.text('12,7 x 108', 0, 1.55, 1.15, 'din', track=0.12); b.text('50 SCHUSS', 0, 0.05, 1.15, 'din', track=0.12); b.text('B-32', -2.55, -1.50, 1.0, 'din', track=0.12); G = [paint(b, b.take(0.02, -0.7, 0.02), WHITE, 0.35, 0.42, 0.22, 0.07, 0.25, low=0.1, sz=1.2)]
        for i, c in enumerate((BLACK, RED)): b.box(0.4 + 1.9 * i, -2.0, 2.3 + 1.9 * i, -1.0); G.append(paint(b, b.take(0.02, -0.7, 0.04), c, 0.25, 0.4, 0.2, seed=20 + i))
        return over(*G)
    return f


def lid_note(size, seed):
    """inside of the loader's lid, which lies open on its back: how to secure it; under that the radio channels of the day in chalk"""
    def f(pw, ph):
        b = Board(size, pw, ph, seed); b.text('LUKE SICHERN', 0, 2.35, 1.55, 'dinc', track=0.10, fit=11.0); b.text('VOR DEM ANFAHREN', 0, 0.55, 0.98, 'dinc', track=0.12, fit=11.0); a = paint(b, b.take(0.02, 0.4, 0.02), WHITE, 0.42, 0.42, 0.20, 0.06, 0.22, sz=1.4)
        b.text('Kanal 14 / 9', -0.3, -1.65, 1.35, 'hand', False, 0.0, jit=0.05); b.line([(-5.4, -2.75), (4.9, -2.55)], 0.13); return over(a, chalk(b, b.take(0.02, -1.0, 0.03), dens=0.62, wipe=0.42, seed=70))
    return f


def ring(size, seed, R=16.35):
    """clamp of the gun ring: which way it is loose; the line follows the ring"""
    def f(pw, ph):
        b = Board(size, pw, ph, seed); b.text('LOS', -3.05, 0, 0.92, 'dinc', track=0.12); b.text('FEST', 2.85, 0, 0.92, 'dinc', track=0.12); b.line([(-1.2, 0), (0.7, 0)], 0.15)
        for s, e in ((-1, -1.05), (1, 0.55)): b.poly([(e + s * 0.72, 0), (e, 0.36), (e, -0.36)])
        a = b.take(0.015); y, x = np.mgrid[0:ph, 0:pw].astype(np.float32); X = (x + 0.5) / pw * size[0] - size[0] / 2; return paint(b, sample(a, x, y - (X * X / (2 * R) - 0.25) * ph / size[1]), WHITE, 0.25, 0.42, 0.14, dab=0.15, sz=1.0)
    return f


def lift(size, seed):
    def f(pw, ph):
        b = Board(size, pw, ph, seed); b.poly([(-1.4, 0.75), (1.4, 0.75), (0, 2.75)]); b.box(-0.45, -0.25, 0.45, 0.80); b.text('ANSCHLAGEN', 0, -1.70, 1.5, 'dinc', track=0.12, fit=size[0] - 0.5); return paint(b, b.take(0.02, 0.6, 0.02), WHITE, 0.32, 0.45, 0.2, 0.07, 0.22, runs=1, sz=1.6)
    return f


def wagon(b): b.line([(4.8 * np.cos(t), 4.1 * np.sin(t) + 0.014 * i) for i, t in enumerate(np.radians(np.linspace(70, 415, 30)))], 0.36)          # the railwayman's ring round the wagon's number, not closed


def tick(b): b.line([(3.6, 0.1), (4.2, -0.95), (5.5, 1.5)], 0.24)

def spill(size, seed, color=(0.030, 0.026, 0.020), dens=0.92, run=0.5):
    """what was spilt at a filler and wiped with a boot: a dark wet ground, thin at its edge, drawn out towards the lower side"""
    def f(pw, ph):
        b = Board(size, pw, ph, seed); x, y = np.meshgrid(np.linspace(-1, 1, pw), np.linspace(1, -1, ph)); q = np.hypot(x * 1.15, np.where(y < 0, y * (1.05 - 0.25 * run), y * 1.6)); n = 0.55 * b.noise(0.12, 3, 1) + 0.30 * b.noise(0.55, 3, 2)
        a = step(0.98, 0.30, q + 0.34 * n) * (0.62 + 0.38 * step(0.75, 0.2, q + 0.5 * b.noise(0.2, 3, 3))) + 0.35 * step(0.75, 1.0, b.noise(0.9, 2, 4)) * step(1.0, 0.65, q); return out(b, np.asarray(color, np.float32) * (1 + 0.2 * b.noise(0.6, 2, 5))[..., None], a * dens * step(1.0, 0.86, np.maximum(np.abs(x), np.abs(y))))
    return f


def prints(size, seed, P, rub=None, color=(0.600, 0.550, 0.455), dens=0.80):
    """what dusty boots leave on a plate [(x, y, degrees, left -1 or right 1, 'ball' or 'heel', how much)]: only the part of the sole that carried the weight, dragged a little the way the man climbed (up);
    rub = (x, y, half width, half height): where knees and soles slid the dust into a pale patch"""
    def f(pw, ph):
        b = Board(size, pw, ph, seed); al = np.zeros((ph, pw), np.float32); X, Y = np.meshgrid(np.linspace(-size[0] / 2, size[0] / 2, pw), np.linspace(size[1] / 2, -size[1] / 2, ph))
        for i, (x, y, d, side, part, k) in enumerate(P):
            c, s_ = np.cos(np.radians(d)), np.sin(np.radians(d)); T = lambda Q: [(x + side * u * c - v * s_, y + side * u * s_ + v * c) for u, v in Q]; v0, v1 = (-6.6, -2.9) if part == 'heel' else (0.2, 6.2)
            b.poly(T([(-1.6, -6.1), (-0.7, -6.6), (0.8, -6.6), (1.6, -6.1), (1.6, -2.9), (-1.6, -2.9)] if part == 'heel' else [(-1.75, 0.2), (1.95, 0.2), (2.15, 1.4), (2.25, 3.2), (1.6, 5.2), (0.2, 6.2), (-1.3, 5.6), (-2.05, 3.6)]))
            for v in np.arange(v0 + 0.7, v1, 1.02): b.poly(T([(-2.4, v), (0, v + 0.42), (2.4, v), (2.4, v + 0.30), (0, v + 0.72), (-2.4, v + 0.30)]), 70)
            m = b.take(0.10, 0, 0.16, 0.9); n = int(1.6 * b.ky); drag = np.maximum.reduce([np.roll(m, -int(n * t), 0) * (1 - t) ** 1.5 * 0.7 for t in (0.15, 0.3, 0.45, 0.6, 0.8)]); m = np.maximum(m * 0.9, blur(drag, 0.12 * b.k))
            al = np.maximum(al, m * k * step(-0.75, 0.45, b.noise(0.20, 3, 10 + i) + 0.45 * b.noise(1.3, 3, 30 + i)))
        if rub: q = np.hypot((X - rub[0]) / rub[2], (Y - rub[1]) / rub[3]) + 0.35 * b.noise(0.16, 3, 60); al = np.maximum(al, 0.42 * step(1.0, 0.25, q) * (0.55 + 0.45 * step(-0.3, 0.6, b.noise(0.9, 3, 61, fy=0.12))))
        e = np.minimum(size[0] / 2 - np.abs(X), size[1] / 2 - np.abs(Y)); return out(b, np.asarray(color, np.float32) * (1 + 0.10 * b.noise(1.2, 3, 50))[..., None], al * dens * step(0.0, 0.8, e))
    return f


def scrape(size, seed):
    """along a house corner: the paint rubbed off the rubber sheet in long shallow scores, brick dust and lime left in them"""
    def f(pw, ph):
        b = Board(size, pw, ph, seed); g = b.rng; w, h = size[0] / 2, size[1] / 2
        for i in range(17): y = g.uniform(-0.85, 0.85) * h; x = g.uniform(-0.95, 0.1) * w; L = g.uniform(0.3, 1.1) * w; b.line([(x, y), (min(x + L, 0.97 * w), y + g.uniform(-0.5, 0.1))], g.uniform(0.08, 0.34), int(g.uniform(110, 255)))
        a = b.take(0.05, 0, 0.10, 0.5); a = np.maximum(a, 0.35 * blur(a, 0.5 * b.k)) * step(-0.7, 0.2, b.noise(0.5, 3, 1, fy=2.2)); k = step(-0.1, 0.5, b.noise(0.18, 2, 2))[..., None]; return out(b, np.array((0.56, 0.52, 0.46), np.float32) * (1 - k) + np.array((0.40, 0.235, 0.165), np.float32) * k, a * 0.62)
    return f


# name: (part, at, n, up, (w, h)); written by place.py from the mesh of LOD0
PLACES = {
    'turret_no_l': ('turret', (28.501, 48.376, 18.409), (0.383, 0.787, 0.484), (-0.266, -0.408, 0.873), (27, 13)),
    'turret_no_r': ('turret', (28.501, -48.376, 18.409), (0.383, -0.787, 0.484), (-0.266, 0.408, 0.873), (27, 13)),
    'turret_no_rear': ('turret', (-64, 0, 13.35), (-1, 0, 0), (0, 0, 1), (20, 8.2)),
    'unit_sign_rear': ('turret', (-55.977, 26.959, 13.5), (-0.883, 0.469, 0), (0, 0, 1), (7.2, 7.2)),
    'net_bin': ('turret', (-55.977, -26.959, 11.75), (-0.883, -0.469, 0), (0, 0, 1), (19, 4.5)),
    'unit_sign_bow': ('hull', (135.752, 24, 47.042), (0.468, 0, 0.884), (-0.884, 0, 0.468), (10, 10)),
    'reg_bow': ('hull', (137.002, -23.6, 46.381), (0.468, 0, 0.884), (-0.884, 0, 0.468), (19, 4.8)),
    'reg_stern': ('hull', (-133.2, -57.35, 46.4), (-0.434, 0, 0.901), (0.901, 0, 0.434), (9.0, 6.2)),
    'edge_front_l': ('hull', (146.141, 58.5, 40.874), (0.716, 0, 0.698), (-0.698, 0, 0.716), (27.6, 2.5)),
    'edge_front_r': ('hull', (146.141, -58.5, 40.874), (0.716, 0, 0.698), (-0.698, 0, 0.716), (27.6, 2.5)),
    'edge_rear_l': ('hull', (-134.115, 69.3, 46.034), (-0.468, 0, 0.884), (0.884, 0, 0.468), (5.8, 4.6)),
    'edge_rear_r': ('hull', (-134.115, -69.3, 46.034), (-0.468, 0, 0.884), (0.884, 0, 0.468), (5.8, 4.6)),
    'log_end_l': ('hull', (-139.2, 58.1, 33.6), (0, 1, 0), (0, 0, 1), (7.7, 7.7)),
    'log_end_r': ('hull', (-139.2, -58.1, 33.6), (0, -1, 0), (0, 0, 1), (7.7, 7.7)),
    'fuel_r1': ('hull', (79.2, -57.8, 57.4), (0, 0, 1), (0, 1, 0), (12, 6.1)),
    'fuel_r2_chalk': ('hull', (39.2, -57.6, 57.4), (0, 0, 1), (0, 1, 0), (12, 4.6)),
    'oil_l': ('hull', (-4.1, 57.8, 57.4), (0, 0, 1), (0, -1, 0), (11, 6.1)),
    'drum_dk': ('hull', (-148.37, 21.5, 52.415), (-0.96, 0, 0.279), (0.279, 0, 0.96), (8.6, 6)),
    'drum_end_dk': ('hull', (-138.9, -40.1, 45.7), (0, -1, 0), (0, 0, 1), (8.8, 5)),
    'tools_bin': ('hull', (74, 69, 54.15), (0, 1, 0), (0, 0, 1), (9.4, 1.8)),
    'spares_bin': ('hull', (35.5, 66.1, 56.6), (0, 0, 1), (0, -1, 0), (20, 3.2)),
    'wading_bin': ('hull', (-39, -66.4, 57.2), (0, 0, 1), (0, 1, 0), (17.4, 2.9)),
    'exhaust_hot': ('hull', (-88, 58.6, 56.4), (0, 0, 1), (0, -1, 0), (24, 8)),
    'coolant': ('hull', (-83.3, 0, 58.361), (-0.032, -0, 0.999), (0.999, -0, 0.032), (12.6, 4.3)),
    'oil_filler': ('hull', (-107.4, 32, 56.495), (-0.032, 0, 0.999), (0.999, 0, 0.032), (8.6, 1.9)),
    'fuel_filler': ('hull', (-107.4, -32, 56.495), (-0.032, 0, 0.999), (0.999, 0, 0.032), (8.6, 1.9)),
    'grille_nostep': ('hull', (-98, 39, 56.794), (-0.032, 0, 0.999), (0, -1, 0), (10.5, 3.8)),
    'wading_note': ('hull', (-55.6, -22, 58), (0, 0, 1), (1, 0, 0), (24, 4.7)),
    'battery': ('hull', (83.6, -18, 58.6), (0, 0, 1), (-1, 0, 0), (17, 6)),
    'driver_warn': ('hull', (86, 20.6, 60.97), (0, 0, 1), (-1, 0, 0), (13.8, 4.1)),
    'hull_plate': ('hull', (68.5, 4, 58), (0, 0, 1), (-1, 0, 0), (5.6, 3.6)),
    'laser_warn': ('barrel', (18, 8.2, 15), (0, 1, 0), (0, 0, 1), (13, 5.5)),
    'sleeve_chalk': ('barrel', (46.2, 4.31, 1.075), (0, 0.97, 0.243), (0, -0.243, 0.97), (22, 3.9)),
    'lift_note': ('turret', (52.901, 23.107, 20.892), (0.769, 0.407, 0.493), (-0.457, -0.188, 0.869), (11, 6.6)),
    'ammo_box': ('turret', (-17.058, -59.126, 13.1), (-0.139, -0.99, 0), (0, 0, 1), (11, 5)),
    'mg_box': ('roof_mg', (-3, 8, -1.45), (-1, 0, 0), (0, 0, 1), (6.2, 2.9)),
    'roof_bar': ('turret', (12.4, 1.2, 40), (0, 0, 1), (1, 0, 0), (20, 4.4)),
    'sight_nostep': ('turret', (24, 19.5, 42.821), (-0.084, 0, 0.996), (0.996, 0, 0.084), (6, 3.4)),
    'wind_label': ('turret', (-42.0, -1.0, 34.15), (-0.683, 0, 0.730), (0.730, 0, 0.683), (13, 4.2)),
    'ring_note': ('turret', (-3.934, -5.116, 42.9), (0, 0, 1), (0.616, 0.788, 0), (9, 1.9)),
    'lid_note': ('turret', (-44, -18, 42.401), (-0.105, 0, 0.995), (-0.995, 0, -0.105), (15, 8)),
    'skirt_chalk_l': ('hull', (34, 71.732, 40.3), (0.006, 1, 0.017), (-0, -0.017, 1), (27, 8.8)),
    'skirt_chalk_r': ('hull', (-37.5, -71.667, 39.4), (-0.005, -1, 0.006), (0, 0.006, 1), (12, 10.3)),
    'skirt_no_l': ('hull', (-26.5, 71.635, 42.9), (0.003, 1, 0.01), (-0, -0.01, 1), (4.6, 2.2)),
    'skirt_no_r': ('hull', (-26.5, -71.635, 42.9), (0.003, -1, 0.01), (-0, 0.01, 1), (4.6, 2.2)),
    'skirt_scrape_r': ('hull', (68, -71.7, 39.5), (0, -1, 0.01), (0, 0.01, 1), (27, 6.0)),
    'jack_block': ('hull', (-100, -58, 54), (0, 0, 1), (1, 0, 0), (7.4, 3.4)),
    # what is not written: spilt oil and fuel, the crew's boots
    'spill_oil': ('hull', (-114.0, 31.5, 56.3), (-0.032, 0, 0.999), (0.999, 0, 0.032), (17, 15)),
    'spill_fuel': ('hull', (-114.0, -31, 56.3), (-0.032, 0, 0.999), (0.999, 0, 0.032), (19, 15)),
    'drum_leer': ('hull', (-148.37, -21.5, 52.415), (-0.96, 0, 0.279), (0.279, 0, 0.96), (17, 5)),
    'boots_deck': ('hull', (-49.5, 17, 58), (0, 0, 1), (1, 0, 0), (26, 22)),
    'boots_bow_l': ('hull', (128.6, 5.2, 50.8), (0.468, 0, 0.884), (-0.884, 0, 0.468), (9.4, 19)),
    'boots_bow_r': ('hull', (128.6, -5.2, 50.8), (0.468, 0, 0.884), (-0.884, 0, 0.468), (9.4, 19)),
}


def S(n): return PLACES[n][4]


def T(n, L, seed, **k): return lines(S(n), L, seed, **k)


# name: (art, px a unit, last LOD, winter, damaged, gloss)
ART = {
    # what carries at 400 u
    'turret_no_l': (number(S('turret_no_l'), 1), 14, 3, 'repaint', 'keep', 0.34),
    'turret_no_r': (number(S('turret_no_r'), 2, worn=0.36, chips=0.50, runs=1), 14, 3, 'repaint', 'keep', 0.34),
    'turret_no_rear': (number(S('turret_no_rear'), 3, 6.4, worn=0.34, chips=0.45, runs=3), 14, 3, 'repaint', 'keep', 0.34),
    'unit_sign_bow': (sign(S('unit_sign_bow'), 4, 4.2, low=0.10), 16, 2, 'keep', 'burnt', 0.34),
    'unit_sign_rear': (sign(S('unit_sign_rear'), 5, 3.4, chips=0.28), 16, 2, 'keep', 'keep', 0.34),
    'reg_bow': (T('reg_bow', [('VA 61-2840', 2.4, 0)], 706, face='dinc', rot=-0.25, worn=0.20, chips=0.22, low=0.04, track=0.14, ink=16.6), 22, 2, 'keep', 'gone', 0.32),
    'reg_stern': (reg_plate(S('reg_stern'), 706), 24, 2, 'keep', 'keep', 0.36),
    # white edges for the march without lamps, brushed on by the crew
    'edge_front_l': (bar(S('edge_front_l'), 8, low=0.22), 10, 2, 'gone', 'gone', 0.30),
    'edge_front_r': (bar(S('edge_front_r'), 9, worn=0.36, low=0.30), 10, 2, 'gone', 'burnt', 0.30),
    'edge_rear_l': (bar(S('edge_rear_l'), 10, 0.3, worn=0.36, low=0.25), 12, 2, 'gone', 'keep', 0.30),
    'edge_rear_r': (bar(S('edge_rear_r'), 11, 0.3, worn=0.38, low=0.22), 12, 2, 'gone', 'keep', 0.30),
    'log_end_l': (log_end(S('log_end_l'), 12, 3.65), 12, 2, 'keep', 'keep', 0.22),
    'log_end_r': (log_end(S('log_end_r'), 13, 3.65), 12, 2, 'keep', 'keep', 0.22),
    # fuel and oil
    'fuel_r1': (T('fuel_r1', [('DK', 3.0, 0.95), ('95 l', 1.5, -1.8)], 14, rot=0.8), 18, 1, 'gone', 'keep', 0.32),
    'fuel_r2_chalk': (hand(S('fuel_r2_chalk'), [('voll', 1.75, -1.6, 0.7), ('3.10.', 1.15, -0.6, -1.35)], 15, extra=tick, wipe=0.22, dens=0.82), 16, 0, 'gone', 'gone', 0.15),
    'oil_l': (T('oil_l', [('ÖL', 2.6, 0.55), ('MT-16P', 1.35, -1.95)], 16, rot=-0.6, chips=0.5), 18, 1, 'gone', 'burnt', 0.34),
    'drum_dk': (T('drum_dk', [('DK', 3.3, 0.95), ('200 l', 1.45, -2.1)], 606, rot=-1.0, worn=0.22, chips=0.27), 18, 1, 'keep', 'keep', 0.32),
    'drum_end_dk': (T('drum_end_dk', [('DK', 3.7, 0)], 18, rot=1.4, worn=0.36, chips=0.45), 14, 1, 'keep', 'keep', 0.30),
    # boxes
    'tools_bin': (T('tools_bin', [('WERKZEUG', 1.30, 0)], 19, chips=0.45), 26, 1, 'keep', 'keep', 0.32),
    'spares_bin': (T('spares_bin', [('E-TEILE MG', 2.3, 0)], 20, rot=0.35, worn=0.5), 18, 1, 'gone', 'burnt', 0.32),
    'wading_bin': (T('wading_bin', [('UF-AUSRÜSTUNG', 1.85, -0.2)], 21, rot=-0.4, face='dinc'), 20, 1, 'gone', 'burnt', 0.32),
    'net_bin': (T('net_bin', [('TARNNETZ', 2.45, -0.15)], 22, rot=0.3, chips=0.32, worn=0.22, low=0.06, ink=16.6), 20, 1, 'keep', 'gone', 0.32),
    'ammo_box': (ammo(S('ammo_box'), 23), 24, 1, 'keep', 'keep', 0.34),
    'mg_box': (T('mg_box', [('12,7', 1.35, 0.55), ('50 SCHUSS', 0.72, -0.85)], 24, dust=0.12, chips=0.40), 34, 0, 'keep', 'keep', 0.34),
    # engine deck: grouped round the caps the crew opens every day
    'exhaust_hot': (T('exhaust_hot', [('HEISS', 3.3, 1.45), ('NICHT BETRETEN', 1.8, -2.1)], 25, worn=0.38, chips=0.42, rot=0.3, dust=0.15), 16, 1, 'keep', 'burnt', 0.22),
    'coolant': (T('coolant', [('KÜHLMITTEL', 1.5, 0.6), ('BIS -35 °C', 1.05, -1.3)], 26, face='dinc', rot=-0.5), 24, 1, 'gone', 'keep', 0.36),
    'oil_filler': (T('oil_filler', [('MOTORÖL', 1.15, -0.12)], 27, chips=0.45), 26, 0, 'gone', 'gone', 0.42),
    'fuel_filler': (T('fuel_filler', [('DK INNEN', 1.18, 0)], 128, rot=0.6), 26, 0, 'gone', 'keep', 0.42),
    'grille_nostep': (T('grille_nostep', [('NICHT', 1.18, 0.88), ('BETRETEN', 1.18, -0.88)], 129, worn=0.5, chips=0.5), 24, 1, 'gone', 'burnt', 0.34),
    'wading_note': (T('wading_note', [('VOR UNTERWASSERFAHRT', 1.45, 1.08), ('KLAPPEN SCHLIESSEN', 1.45, -1.08)], 30, face='dinc', worn=0.42), 22, 1, 'gone', 'keep', 0.34),
    # driver
    'battery': (T('battery', [('BATTERIE 24 V', 1.7, 1.15), ('MASSESCHALTER AUS', 1.15, -1.35)], 31, face='dinc', rot=0.4), 22, 1, 'gone', 'keep', 0.34),
    'driver_warn': (T('driver_warn', [('VOR TURMSCHWENK', 1.25, 0.94), ('LUKE SCHLIESSEN', 1.25, -0.94)], 32, face='dinc', worn=0.55, chips=0.52, rot=-0.7), 22, 1, 'gone', 'burnt', 0.34),
    'hull_plate': (plate(S('hull_plate'), 33, 'KAMPFPANZER', [('Fahrz.-Nr.', '0537 K 26'), ('Baujahr', '1968'), ('Masse t', '40,9'), ('Instands.', '6/86')]), 44, 0, 'faint', 'keep', 0.52),
    # gun
    'laser_warn': (warn(S('laser_warn'), 34), 30, 1, 'keep', 'keep', 0.40),
    'sleeve_chalk': (hand(S('sleeve_chalk'), [('Rohr ger. 2.10.', 2.05, 0, 0)], 35, wipe=0.34, dens=0.80), 16, 0, 'gone', 'gone', 0.15),
    # turret, and what the gunner looks down on
    'lift_note': (lift(S('lift_note'), 36), 20, 1, 'keep', 'burnt', 0.34),
    'roof_bar': (roof_bar(S('roof_bar'), 37), 12, 3, 'gone', 'keep', 0.30),
    'sight_nostep': (T('sight_nostep', [('NICHT', 0.88, 0.70), ('BETRETEN', 0.88, -0.70)], 38, face='dinc', chips=0.45, dust=0.15), 34, 0, 'gone', 'keep', 0.36),
    'wind_label': (T('wind_label', [('WINDGEBER', 1.45, 0.95), ('NICHT ANFASSEN', 1.2, -1.12)], 239, face='dinc', dust=0.15), 26, 1, 'gone', 'keep', 0.36),
    'ring_note': (ring(S('ring_note'), 40), 34, 0, 'keep', 'keep', 0.40),
    'lid_note': (lid_note(S('lid_note'), 41), 22, 1, 'keep', 'keep', 0.38),
    # chalk of the rail loading and small leftovers
    'skirt_chalk_l': (hand(S('skirt_chalk_l'), [('Zug 4', 2.75, -2.9, 2.1), ('Wg. 12', 2.75, 1.7, -1.6)], 42, wipe=0.40, dens=0.78), 12, 1, 'faint', 'gone', 0.12),
    'skirt_chalk_r': (hand(S('skirt_chalk_r'), [('12', 4.0, -0.1, 0.0)], 43, 'handb', extra=wagon, wipe=0.36, dens=0.78), 12, 1, 'faint', 'gone', 0.12),
    'skirt_no_l': (T('skirt_no_l', [('L 5', 1.45, 0)], 44, worn=0.5, chips=0.5), 20, 0, 'faint', 'gone', 0.25),
    'skirt_no_r': (T('skirt_no_r', [('R 5', 1.45, 0)], 46, worn=0.4, chips=0.42, rot=0.8), 20, 0, 'faint', 'gone', 0.25),
    'skirt_scrape_r': (scrape(S('skirt_scrape_r'), 47), 12, 1, 'faint', 'keep', 0.05),
    'jack_block': (hand(S('jack_block'), [('537', 2.0, 0, 0)], 45, 'handb', dens=0.88, wipe=0.18, color=WHITE), 16, 1, 'gone', 'keep', 0.20),
    # dirt with a story: winter = faint, it lay there before the wash
    'spill_oil': (spill(S('spill_oil'), 51), 10, 1, 'faint', 'keep', 0.95),
    'spill_fuel': (spill(S('spill_fuel'), 52, (0.050, 0.044, 0.032), 0.80, 0.8), 10, 1, 'faint', 'keep', 0.90),
    'drum_leer': (hand(S('drum_leer'), [('leer 5.10.', 2.2, 0, 0)], 53, wipe=0.25, dens=0.80), 16, 1, 'gone', 'gone', 0.15),
    'boots_deck': (prints(S('boots_deck'), 54, [(-7.5, -2.5, 8, -1, 'ball', 0.95), (-1.0, -5.0, -4, 1, 'heel', 0.8), (8.0, 2.4, 14, 1, 'ball', 0.65)], (3.5, 1.5, 8, 7)), 12, 1, 'faint', 'keep', 0.0),
    'boots_bow_l': (prints(S('boots_bow_l'), 55, [(0.4, -2.0, 6, -1, 'ball', 0.95)], (-3.6, 1.5, 4.6, 8.0)), 14, 1, 'faint', 'burnt', 0.0),
    'boots_bow_r': (prints(S('boots_bow_r'), 56, [(-0.6, 3.6, -8, 1, 'heel', 0.75), (0.8, 2.0, -6, 1, 'ball', 0.45)], (3.6, -1.0, 4.4, 8.5)), 14, 1, 'faint', 'burnt', 0.0),
}
# decalkit's own wear on top of what is drawn: little, the art brings its own; more where hands and boots go
WEAR = dict(exhaust_hot=0.22, driver_warn=0.25, grille_nostep=0.22, spares_bin=0.18, sight_nostep=0.2, turret_no_r=0.15, edge_front_r=0.25, edge_front_l=0.2, lid_note=0.2, reg_bow=0.07, turret_no_l=0.15)
GREEN_ROOM = ('unit_sign_bow', 'reg_bow', 'net_bin', 'exhaust_hot', 'unit_sign_rear')          # white marks the crew painted round when the lime went on
SOOT = dict(turret_no_l=(-1.0, 0.1, 0.18), turret_no_r=(1.0, 0.15, 0.42), turret_no_rear=(1.0, -0.4, 0.30))          # from the hits on the brow, tank_e.HOLES
OVER = ('oil_filler', 'fuel_filler')          # lie on the spills
BEND = dict(turret_no_l=1.7, turret_no_r=1.7, turret_no_rear=0.45, unit_sign_rear=0.45, sleeve_chalk=0.6, drum_dk=0.55, lift_note=0.36, edge_front_l=0.31, edge_front_r=0.31, edge_rear_l=0.27, edge_rear_r=0.27, reg_stern=0.24)
MARKS = []
for k_, (p_, a_, n_, u_, s_) in PLACES.items():
    f_, px_, l_, w_, d_, g_ = ART[k_]; q_ = dict(name=k_, part=p_, at=a_, n=n_, up=u_, size=s_, art=f_, px=px_, upto=l_, winter=w_, dmg=d_, gloss=g_)
    q_['wear'] = WEAR.get(k_, 0.07)
    if k_ in OVER: q_['over'] = 1
    if k_ in BEND: q_['bend'] = BEND[k_]
    if k_.startswith('log_end'): q_['round'] = True
    if w_ == 'repaint': q_['repaint'] = WRED
    if k_ == 'turret_no_rear': q_['art_winter'] = number(s_, 3, 6.4, WRED, 1.6, worn=0.18, chips=0.24, runs=2)          # on this bin the brooms left more green than white: it gets a lime field of its own
    if k_ in SOOT: q_['soot'] = SOOT[k_]
    if w_ == 'keep' and k_ in GREEN_ROOM: q_['brush'] = 0.55; q_['fresh'] = 0.76; q_['field'] = tuple(0.8 * x for x in FIELD)
    MARKS.append(q_)


def sheet(path, px=14, W=1900, green=(0.326, 0.358, 0.250), only=None):
    """all marks at one scale on the tank's green"""
    L = [q for q in MARKS if not only or q['name'] in only]; f = ImageFont.truetype('arial.ttf', 13); x, y, row, P = 14, 34 + 6, 0, []
    for q in L:
        w, h = [int(round(v * px)) for v in q['size']]; w_ = max(w, int(f.getlength(q['name'])))
        if x + w_ > W - 10: x, y, row = 14, y + row + 34, 0
        P.append((q, x, y, w, h)); x += w_ + 22; row = max(row, h)
    H = y + row + 20; g = np.random.RandomState(3); C = np.ones((H, W, 3), np.float32) * np.asarray(green, np.float32)
    for s_, a in ((90, 0.045), (24, 0.03), (5, 0.03), (1, 0.03)): C *= (1 + a * np.asarray(Image.fromarray(g.uniform(-1, 1, (H // s_ + 2, W // s_ + 2)).astype(np.float32)).resize((W, H), Image.BICUBIC)))[..., None]
    for q, x, y, w, h in P:
        w2, h2 = [int(round(v * max(px, q['px']))) for v in q['size']]; a = q['art'](w2, h2); assert a.shape == (h2, w2, 4) and a.dtype == np.float32 and 0 <= a.min() and a.max() <= 1, q['name']
        a = np.dstack([a[..., :3] * a[..., 3:], a[..., 3]]); r = np.dstack([np.asarray(Image.fromarray(a[..., i]).resize((w, h), Image.BOX)) for i in range(4)]); C[y:y + h, x:x + w] = C[y:y + h, x:x + w] * (1 - r[..., 3:]) + r[..., :3]
    im = Image.fromarray((np.clip(C, 0, 1) * 255 + 0.5).astype(np.uint8)); d = ImageDraw.Draw(im)
    for q, x, y, w, h in P: d.text((x, y - 17), q['name'], fill=(20, 22, 14), font=f)
    d.text((14, 2), 'marks of cf_tank_e, one scale, %d px a unit  -  drawn by marks_e.py' % px, fill=(235, 235, 220), font=f); im.save(path); return im


if __name__ == '__main__': sheet(sys.argv[1] if len(sys.argv) > 1 else 'marks_e_sheet.png', *(int(v) for v in sys.argv[2:3]))
