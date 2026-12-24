"""The blowtorch of the SUPPORT class: a brazing torch of the 1950s to 1980s kind with a small upright gas bottle, one look for both sides. Shapes, paints and the flame picture.
Built straight in the frame of the stock Zeus's bone weapon_offset: +x forward, +y left, +z up, 1 u = 2.54 cm. The hands decide the sizes: the grip is the stock grip's, nothing wide stands
between x -4.2 and 0.7, bottle and gauge stand ahead of the hands (measured: they end at x 0.69; only while drawing, frames 17 to 22, the left hand comes in past the bottle). Kit, baker and most paints are models/aa's. AI-generated (Claude) for skink52."""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); AA = os.path.join(os.path.dirname(HERE), 'aa')
if AA not in sys.path: sys.path.insert(0, AA)
import geo
import gunkit as G
import gunmat as M
from gunmat import c_, mix, smoothstep
from bake import Ctx as M_Ctx

BEND = 20.0                                             # degrees the burner is bent up: a straight flame would point away from the holder's eye
TIP = np.array([7.84, 0.0, 1.95]); DIR = np.array([np.cos(np.radians(BEND)), 0.0, np.sin(np.radians(BEND))]); RB = geo.look_frame(DIR)      # nozzle mouth, way of the flame, its frame
FLAME, FLAME_R = 4.0, 0.50                              # length and half width of the flame's blades
BX = 3.6                                                # middle line of the bottle
GAUGE = np.array([2.05, -0.92, 0.72]); GDIR = np.array([-0.955, 0.225, 0.19]); GDIR = GDIR / np.linalg.norm(GDIR)          # the gauge looks at the holder's eye
OLIVE = (0.262, 0.270, 0.178)
X0, RAKE = -2.28, 0.24; GX = lambda z: X0 + RAKE * z    # middle line of the grip


def hexnut(k, x0, x1, r, mat='wbrass', bev=0.05, ph=0.0): k.ext(G.ring(r, 6, ph), x0, x1, mat, 'x', bev=bev)


def lobes(n, r, d, m=6):
    """outline of a fluted knob"""
    a = np.arange(n * m) * 2 * np.pi / (n * m); q = r - d * (0.5 + 0.5 * np.cos(a * n)) ** 1.6; return np.column_stack([q * np.cos(a), q * np.sin(a)])


def build(k):
    # ---- grip: a steel tang between two chequered bakelite scales
    zs = np.linspace(-1.25, -5.95, 9); sw = np.array([0.99, 1.0, 0.965, 1.01, 0.965, 1.005, 0.965, 1.0, 1.035]); d = 1.08; sec = G.rounded(G.rect(-d, -0.53, d, 0.53), 0.34, 3)
    with k.use(hand=0.6, wear=0.8, dust=0.5, td=0.9): k.pipe([(GX(z), 0, z) for z in zs], 0, 'bake', steps=1, sec=sec, up=(0, 1, 0), scale=sw)
    e = 0.105; tang = [(GX(z) + d * s + e, z) for z, s in zip(zs, sw)] + [(GX(z) - d * s - e, max(z, -5.62)) for z, s in list(zip(zs, sw))[::-1]]          # the foot plate stands square to the raked grip: its rear edge is higher
    with k.use(wear=1.4, hand=0.6, oil=0.3, rust=0.15, td=0.7): k.ext(tang, -0.12, 0.12, 'park', 'y', 0.0, caps=(2, 2))
    with k.use(wear=1.5, rust=0.2, td=0.5): k.pipe([(GX(-5.93), 0, -5.93), (GX(-6.08), 0, -6.08)], 0, 'park', steps=1, sec=G.rounded(G.rect(-d - .12, -0.56, d + .12, 0.56), 0.36, 3), up=(0, 1, 0), scale=[1.035, 1.0])
    for s in (1, -1):
        P = [(GX(-1.75) - .55, -1.75), (GX(-1.75) + .5, -1.75), (GX(-3.0) + .78, -3.0), (GX(-5.3) + .75, -5.3), (GX(-5.3) - .75, -5.3), (GX(-3.0) - .78, -3.0)]
        with k.use(hand=0.5, wear=0.9, dust=0.9): k.ext(G.rounded(P, 0.16, 2), s * 0.50, s * 0.575, 'chequer', 'y', 0.035, caps=(0, 1) if s > 0 else (1, 0))
        with k.use(wear=1.3, rust=0.1):
            for z in (-2.12, -4.95): k.bolt((GX(z), s * 0.565, z), (0, s, 0), 0.19, 0.05, 'steel', 'screw')
    # ---- frame over the trigger, trigger lever, guard
    F = [(-4.12, -1.30), (-4.18, -0.72), (-3.95, -0.42), (0.55, -0.42), (0.92, -0.62), (0.92, -1.22), (0.35, -1.34), (-1.18, -1.34), (-1.40, -1.62), (-3.62, -1.62)]
    with k.use(wear=1.0, hand=0.25, oil=0.35, rust=0.10): k.ext(G.rounded(F, [.18, .2, .15, .15, .2, .12, .1, .12, .1, .2], 2), -0.565, 0.565, 'park', 'y', 0.09)
    with k.use(wear=1.2, rust=0.1):
        for s in (1, -1):
            for x, z in ((-3.55, -0.98), (0.45, -0.95)): k.bolt((x, s * 0.555, z), (0, s, 0), 0.17, 0.06, 'steel', 'screw')
            k.bolt((-0.72, s * 0.555, -1.12), (0, s, 0), 0.13, 0.05, 'steel', 'rivet')
        k.pipe([(-0.70, 0, -1.15), (-0.86, 0, -1.55), (-0.90, 0, -1.95), (-0.72, 0, -2.30), (-0.50, 0, -2.47)], 0, 'steel', steps=3, sec=G.rounded(G.rect(-0.12, -0.21, 0.12, 0.21), 0.06, 2), up=(0, 1, 0), scale=[1.15, 1, 1, .95, .8])
    with k.use(wear=1.3, rust=0.15, oil=0.2):
        k.pipe([(0.72, 0, -1.25), (0.80, 0, -1.75), (0.58, 0, -2.32), (0.05, 0, -2.60), (-0.8, 0, -2.66), (GX(-2.66) + 1.12, 0, -2.66)], 0, 'park', steps=3, sec=G.rect(-0.055, -0.27, 0.055, 0.27), up=(0, 1, 0))
        # ---- strap from the frame to a clamp round the bottle
        k.pipe([(0.80, 0, -1.02), (1.45, 0, -1.30), (2.02, 0, -2.45), (2.44, 0, -2.86)], 0, 'park', steps=3, sec=G.rect(-0.06, -0.30, 0.06, 0.30), up=(0, 1, 0))
        k.turn([(-3.16, 1.14), (-3.14, 1.215), (-2.68, 1.215), (-2.66, 1.14)], 'park', 26, axis='z', c=(BX, 0, 0))
        for x in (3.35, 3.72): k.box(x, 1.12, -3.12, x + 0.13, 1.52, -2.70, 'park', 0.03, 0.03, axis='x')
        k.rod((3.20, 1.36, -2.91), (4.02, 1.36, -2.91), 0.075, 'steel', n=8)
        with k.at((3.85, 1.36, -2.91)): k.ext(G.ring(0.155, 6), 0.0, 0.12, 'steel', 'x', 0.02)
        with k.at((3.23, 1.36, -2.91)): k.ext(G.ring(0.155, 6), 0.0, 0.12, 'steel', 'x', 0.02)
    # ---- valve body along the top, its red hand wheel at the rear
    with k.at((0, 0, -0.10)):
        with k.use(hand=0.4):
            k.turn([(-3.30, 0.40), (-3.30, 0.55), (-3.24, 0.60), (-1.62, 0.60), (-1.56, 0.65), (-1.38, 0.65), (-1.32, 0.60), (0.62, 0.60), (0.68, 0.655), (0.92, 0.655), (0.98, 0.56), (1.12, 0.50), (1.40, 0.50)], 'wbrass', 26)
            hexnut(k, -3.72, -3.28, 0.665, ph=30); k.turn([(-4.08, 0), (-4.08, 0.30), (-4.02, 0.36), (-3.70, 0.36)], 'wbrass', 18)
            hexnut(k, 1.36, 1.84, 0.66, ph=30); k.turn([(1.80, 0.52), (2.75, 0.52)], 'wbrass', 20)
        k.turn([(-4.40, 0.13), (-4.05, 0.13)], 'steel', 10)
        with k.use(hand=0.3, wear=1.0, dust=0.6):
            k.ext(lobes(9, 0.585, 0.085), -4.86, -4.36, 'redbake', 'x', 0.075); k.turn([(-4.30, 0.33), (-4.37, 0.36)][::-1], 'redbake', 18)
        with k.at((-4.86, 0, 0), geo.look_frame((-1, 0, 0))): k.turn([(-0.02, 0.27), (0.03, 0.25), (0.05, 0.18), (0.05, 0)], 'steel', 16, fx=('slot',))
    # ---- pressure regulator over the bottle
    with k.at((BX, 0, 0)):
        k.turn([(-1.02, 0.50), (-0.80, 0.50), (-0.74, 0.70), (-0.52, 0.86), (-0.10, 0.90), (0.06, 0.98), (0.10, 1.03), (0.26, 1.03), (0.27, 0.99), (0.29, 0.99), (0.30, 1.03), (0.44, 1.03), (0.49, 0.98)], 'wbrass', 30, axis='z')
        k.turn([(0.47, 1.0), (0.50, 0.80), (0.72, 0.62), (0.80, 0.44), (0.98, 0.42)], 'wbrass', 28, axis='z')
        with k.at((0, 0, 0.96)): k.ext(G.ring(0.44, 6, 12), 0.0, 0.20, 'wbrass', 'z', 0.04)
        k.turn([(1.14, 0.20), (1.28, 0.20), (1.31, 0.16), (1.31, 0)], 'steel', 12, axis='z', fx=('slot',))
        with k.use(wear=1.2, rust=0.1):
            for a in range(6):
                q = np.radians(30 + 60 * a)
                with k.at((0.90 * np.cos(q), 0.90 * np.sin(q), 0.47), geo.look_frame((0, 0, 1))): k.ext(G.ring(0.105, 6, 20 * a), 0.0, 0.09, 'steel', 'x', 0.0, caps=(0, 1), share=('rb',))
        with k.at((0, 0, -1.22)): k.ext(G.ring(0.70, 6, 0), 0.0, 0.34, 'wbrass', 'z', 0.05)          # union nut
        k.turn([(-1.42, 0.46), (-1.18, 0.46)], 'wbrass', 18, axis='z')
        # ---- the bottle: rolled foot, drawn shoulder in the red of burnable gas
        with k.use(wear=1.05, rust=0.35, dust=0.6, hand=0.0): k.turn([(-6.62, 1.02), (-6.60, 1.12), (-6.50, 1.15), (-2.46, 1.15)], 'olive', 30, axis='z')
        with k.use(wear=1.6, rust=0.5): k.turn([(-6.55, 0.62), (-6.58, 0.90), (-6.80, 0.98), (-6.80, 1.07), (-6.72, 1.12), (-6.60, 1.10)], 'olive', 30, axis='z')
        with k.use(td=0.5): k.turn([(-6.50, 0), (-6.55, 0.62)], 'olive', 20, axis='z')
        with k.use(wear=1.2, rust=0.3, dust=0.5): k.turn([(-2.47, 1.15), (-2.44, 1.185), (-2.34, 1.185), (-2.31, 1.15), (-2.12, 1.13), (-1.86, 1.02), (-1.62, 0.82), (-1.48, 0.62), (-1.40, 0.44)], 'gasred', 30, axis='z')
    # ---- gauge on a short elbow, turned to the holder's eye
    b = GAUGE - GDIR * 0.30
    k.pipe([(2.25, -0.30, 0.05), (2.27, -0.62, 0.28), (b[0] + .02, b[1], b[2] - .20), tuple(b)], 0.13, 'wbrass', 10, steps=3); k.turn([(-0.80, 0.0), (-0.80, 0.20), (-0.50, 0.22)], 'wbrass', 12, axis='y', c=(2.26, 0, 0.14))
    with k.at(GAUGE, geo.look_frame(GDIR)):
        with k.use(wear=0.8, rust=0.0): k.turn([(-0.34, 0), (-0.34, 0.40), (-0.29, 0.47), (0.02, 0.47), (0.03, 0.51), (0.11, 0.51), (0.14, 0.47), (0.14, 0.42), (0.06, 0.41)], 'nickel', 26)
        k.turn([(0.06, 0.42), (0.06, 0)], 'gface', 26)
    # ---- neck: steel tube, knurled brass nut at its foot, blued by the heat near the burner
    neck = [(4.30, 0, -0.06), (4.75, 0, 0.16), (5.25, 0, 0.66), tuple(TIP - DIR * 1.95 - np.array([0.33, 0, 0.19])), tuple(TIP - DIR * 1.80)]
    k.turn([(4.35, 0.40), (4.62, 0.40)], 'wbrass', 18, c=(0, 0, -0.02))
    with k.at((4.52, 0, 0.02), geo.look_frame((0.93, 0, 0.36))): k.turn([(-0.02, 0.38), (0.02, 0.44), (0.30, 0.44), (0.34, 0.38), (0.34, 0.25)], 'knurl', 22)
    k.pipe(neck, 0.265, 'heat', 16, steps=5)
    # thin pilot pipe beside it
    k.turn([(0.86, 0.17), (1.04, 0.17), (1.05, 0.10)], 'wbrass', 10, axis='y', c=(3.95, 0, -0.22))
    k.pipe([(3.95, 0.98, -0.22), (3.96, 1.16, -0.22), (4.06, 1.27, -0.15), (4.26, 1.20, 0.0), (4.75, 0.74, 0.40), (5.35, 0.42, 0.92), (6.05, 0.40, 1.36), (6.42, 0.36, 1.50)], 0.075, 'copper', 8, steps=4)
    with k.at((5.62, 0.0, 1.04), geo.look_frame((0.88, 0, 0.47))):
        with k.use(wear=1.0): k.turn([(-0.09, 0.28), (-0.08, 0.31), (0.08, 0.31), (0.09, 0.28)], 'steel', 16); k.box(-0.08, 0.24, -0.05, 0.08, 0.50, 0.13, 'steel', 0.02, 0.0, axis='y')
    # ---- burner: air holes, then a slim copper bell with its flame holder
    with k.at(TIP, RB):
        with k.at((-1.92, 0, 0)): k.ext(G.ring(0.42, 6, 0), 0.0, 0.26, 'wbrass', 'x', 0.04)
        with k.use(wear=0.9, heat=0.5, oil=0.1): k.turn([(-1.67, 0.30), (-1.66, 0.36), (-1.55, 0.36)], 'heat', 20); k.jacket(-1.55, -1.15, 0.36, 0.07, 6, 1, 0.115, 'heat'); k.turn([(-1.15, 0.36), (-1.06, 0.36), (-1.04, 0.33)], 'heat', 20)
        k.turn([(-1.10, 0.32), (-0.98, 0.33), (-0.80, 0.355), (-0.55, 0.405), (-0.30, 0.425), (-0.10, 0.43), (-0.07, 0.45), (-0.01, 0.45), (0.0, 0.435), (0.0, 0.375)], 'bell', 26)
        k.turn([(0.0, 0.375), (-0.10, 0.36), (-0.55, 0.33)], 'bell', 26); k.turn([(-0.50, 0.335), (-0.50, 0.14)], 'soot', 20); k.turn([(-0.50, 0.15), (-0.36, 0.13), (-0.36, 0.07), (-0.6, 0.06)], 'bell', 12)


# ---------------------------------------------------------------- lettering: stencils on paint, sunk letters in the brass
def words():
    o = []; q = lambda n: np.array(n, float) / np.linalg.norm(n)
    for a in (105.0, 285.0):          # left and right of the bottle, reading upwards
        n = np.array([np.cos(np.radians(a)), np.sin(np.radians(a)), 0]); u = np.array([0, 0, 1.0]); v = np.cross(n, u); c = np.array([BX, 0, 0]) + n * 1.15
        o.append(dict(o=c + u * -6.05 - v * 0.62, u=u * 2.65, v=v * 1.24, lines=['PROPAN', '425 g   BRENNER 2'], hs=(0.52, 0.17), color=(0.80, 0.78, 0.68), px=90, t=0.6, bridge=True))
    n = q((0, 0.62, 0.78)); u = np.array([-1.0, 0, 0]); v = np.cross(n, u)
    o.append(dict(o=np.array([-1.72, 0, -0.10]) + n * 0.60 - v * 0.15, u=u * 1.42, v=v * 0.30, lines=['PROPAN  2 BAR'], hs=(0.2,), color=(0.10, 0.075, 0.04), eng=1, alpha=0.9))
    return o


# ---------------------------------------------------------------- paints
def mats(m, sh, st):
    from scipy.spatial import cKDTree
    pts = G.edge_points(m, 0.018); tr = [cKDTree(p) if len(p) else None for p in pts]; S, c = M.S, c_; K = 2.0; big = [cKDTree(p * K) if len(p) else None for p in pts]
    def small(fn):
        """a paint of models/aa at 1/K of its grain and wear: it was made for things ten times as long"""
        def f(ctx): q = dict(ctx.__dict__); q.update(P=ctx.P * K, lo=ctx.lo * K, hi=ctx.hi * K); o = fn(M_Ctx(**q)); o['height'] = o['height'] / K; return o
        return f
    def sharp(q):          # M.stencil softens its letters by 0.045 u: ask for them five times as large
        n = 5.0; return M.stencil(dict(q, u=np.asarray(q['u'], float) * n, v=np.asarray(q['v'], float) * n, hs=[h * n for h in q['hs']]), True, 160 / n)
    wd = [dict(q, o=np.asarray(q['o'], float) * K, u=np.asarray(q['u'], float) * K, v=np.asarray(q['v'], float) * K, t=0.6 * K, img=sharp(q)) for q in st if not q.get('eng')]

    def brass(ctx):
        """worn brass: brown skin, bright where hands and spanners go, green in the corners"""
        s = S(ctx, tr); hand = s.p('hand'); t = smoothstep(-0.45, 0.35, s.lo + 0.45 * s.mid + 0.2 * s.hi - 0.35 * hand); base = c(0.80, 0.615, 0.335); col = mix(base * (1 + 0.08 * s.hi)[:, None], c(0.44, 0.315, 0.165), t * 0.85)
        col = mix(col, c(0.30, 0.20, 0.115), smoothstep(0.12, 0.5, s.f(0.9, 4, 361) + 0.25 * s.hi) * 0.6); rough = 0.30 + 0.24 * t + 0.05 * s.fine; e = smoothstep(0.085, 0.012, s.ed + 0.05 * s.hi + 0.03 * s.mid); col = mix(col, c(0.93, 0.76, 0.46), e * 0.85); rough = rough - 0.10 * e
        g = smoothstep(0.16, 0.0, s.cv + 0.07 * s.hi); col = mix(col, c(0.13, 0.095, 0.06), g * 0.75); v = g * smoothstep(0.05, 0.35, s.f(1.6, 3, 362)); col = mix(col, c(0.26, 0.40, 0.31), v * 0.55)
        sc = smoothstep(0.955, 0.985, M.ridged(s.x * 0.9 + s.z * 0.4, s.y * 1.6, s.z * 1.8 - s.x * 0.3, 2, seed=363)) * smoothstep(-0.1, 0.25, s.lo); col = mix(col, c(0.95, 0.80, 0.52), sc * 0.6)
        return M.finish(s, col, rough + 0.25 * v, np.full(s.n, 0.95, np.float32) - 0.25 * t * 0.5 - 0.6 * v, 0.004 * s.hi - 0.006 * sc, 0.18)

    def heat(ctx):
        """steel tube: straw, purple and blue bands toward the flame, brown scale at the end"""
        s = S(ctx, tr); q = (ctx.P - TIP) @ DIR + 0.16 * s.mid + 0.08 * s.hi; col = c(0.40, 0.395, 0.385) * (1 + 0.08 * s.hi + 0.06 * s.lo)[:, None]
        for x, w, a in ((-3.05, 0.55, c(0.56, 0.42, 0.22)), (-2.55, 0.45, c(0.42, 0.22, 0.24)), (-2.05, 0.50, c(0.20, 0.21, 0.42)), (-1.45, 0.60, c(0.24, 0.30, 0.38)), (-0.9, 0.5, c(0.20, 0.155, 0.13))): col = mix(col, a * (1 + 0.12 * s.hi)[:, None], np.exp(-((q - x) / w) ** 2) * 0.88)
        e = smoothstep(0.07, 0.01, s.ed + 0.04 * s.hi); col = mix(col, c(0.62, 0.61, 0.59), e * 0.6); r = smoothstep(0.22, 0.5, s.f(1.1, 4, 364) + 0.2 * s.hi) * 0.5; col = mix(col, M.RUST_D, r); return M.finish(s, col, 0.34 + 0.08 * s.mid + 0.45 * r, 0.95 - 0.7 * r, 0.003 * s.fine, 0.12)

    def bell(ctx):
        """copper: pink metal at the back, dark red and black oxide and soot at the mouth"""
        s = S(ctx, tr); q = (ctx.P - TIP) @ DIR + 0.10 * s.mid + 0.06 * s.hi; col = mix(np.tile(c(0.74, 0.445, 0.315), (s.n, 1)) * (1 + 0.10 * s.hi)[:, None], c(0.42, 0.235, 0.17), smoothstep(-0.3, 0.4, s.lo + 0.5 * s.mid) * 0.7)
        col = mix(col, c(0.335, 0.165, 0.14), smoothstep(-0.95, -0.45, q) * 0.7); k = smoothstep(-0.50, -0.06, q + 0.12 * s.f(1.3, 3, 365)); inn = ((ctx.P - TIP) @ DIR < 0.01) & (((ctx.P - TIP - np.outer((ctx.P - TIP) @ DIR, DIR)) * ctx.N).sum(1) < 0); k = np.where(inn, 0.9, k)
        col = mix(col, c(0.045, 0.038, 0.036), k * 0.88); e = smoothstep(0.05, 0.01, s.ed + 0.03 * s.hi) * (1 - 0.6 * k); col = mix(col, c(0.80, 0.50, 0.36), e * 0.7); return M.finish(s, col, 0.33 + 0.12 * s.mid + 0.42 * k, 0.94 - 0.65 * k, 0.003 * s.hi, 0.05)

    def chequer(ctx):
        """the pressed diamonds of a grip scale, plain border, crumbs of dirt in the cuts"""
        s = S(ctx, tr); o = M.plain(tr, c(0.088, 0.049, 0.036), 0.44, 0.003)(ctx); f = np.abs(ctx.N[:, 1]) > 0.9; a = (ctx.P[:, 0] * 1.0 + ctx.P[:, 2] * 0.55) * 2 * np.pi / 0.26; b = (ctx.P[:, 0] * 1.0 - ctx.P[:, 2] * 0.55) * 2 * np.pi / 0.26
        w = smoothstep(0.10, 0.15, s.ed) * f; h = np.minimum(0.5 + 0.5 * np.cos(a), 0.5 + 0.5 * np.cos(b)); g = smoothstep(0.30, 0.05, h) * w; o['height'] = o['height'] + 0.020 * np.minimum(h, 0.72) * w
        o['color'] = mix(o['color'], o['color'] * 0.38, g * 0.8); t = smoothstep(0.62, 0.95, h) * w * smoothstep(-0.2, 0.3, s.lo + 0.4 * s.mid); o['color'] = mix(o['color'], c(0.20, 0.12, 0.085), t * 0.5); o['rough'] = o['rough'] - 0.10 * t + 0.25 * g; return o

    def knurl(ctx):
        o = brass(ctx); u, v = ctx.S[:, 0], ctx.S[:, 1]; w = np.array([[q['w'], q['h']] for q in ctx.chart_info], np.float32)[ctx.chart]; f = np.abs(ctx.N @ geo.look_frame((0.93, 0, 0.36))[:, 0]) < 0.5; h = np.minimum(np.abs(np.sin((u + v) * 30)), np.abs(np.sin((u - v) * 30))) * f
        o['height'] = o['height'] + 0.016 * h; o['color'] = mix(o['color'], o['color'] * 0.42, (1 - smoothstep(0.05, 0.4, h)) * f * 0.75); return o

    def gface(ctx):
        """0 to 4 bar: white face, black ticks over 270 degrees, red last quarter, the needle at 2"""
        w = np.array([[q['w'], q['h']] for q in ctx.chart_info], np.float32)[ctx.chart]; d = (ctx.P - GAUGE) @ geo.look_frame(GDIR); x, y = d[:, 1] / 0.41, d[:, 2] / 0.41; r = np.hypot(x, y); a = (225 - np.degrees(np.arctan2(y, x))) % 360; s = S(ctx, tr); on = a < 270.5
        col = np.tile(c(0.80, 0.785, 0.71), (s.n, 1)) * (0.94 + 0.10 * s.mid)[:, None]; ink = c(0.03, 0.03, 0.03); aa = lambda q, t: smoothstep(t + 0.02, t - 0.02, q)
        big = aa(np.abs((a + 33.75) % 67.5 - 33.75) * np.pi / 180 * r, 0.035) * (r > 0.55) * (r < 0.86) * ((a < 272) | (a > 358)); sm = aa(np.abs((a + 6.75) % 13.5 - 6.75) * np.pi / 180 * r, 0.016) * (r > 0.70) * (r < 0.86) * on; red = (a > 202.5) & on & (r > 0.86) & (r < 0.96)
        col = np.where(red[:, None], c(0.62, 0.07, 0.05), col); col = mix(col, ink, np.maximum(big, sm)); n = np.radians(225 - 141.0); f = x * np.cos(n) + y * np.sin(n); g = np.abs(-x * np.sin(n) + y * np.cos(n)); col = mix(col, ink, aa(g, 0.045 * (1 - 0.6 * np.clip(f, 0, 1))) * (f > -0.25) * (f < 0.80)); col = mix(col, ink, aa(r, 0.10))
        import mv_geo as MG                                                                                          # the figure 'bar' under the axle
        im = MG.text_img(['bar'], 96, 48, fonts=['DejaVuSansCondensed-Bold.ttf', 'arialbd.ttf'], rough=False)[..., 3]; H, W = im.shape; iu, iv = (x + 0.24) / 0.48, (y + 0.62) / 0.26; k = (iu > 0) & (iu < 1) & (iv > 0) & (iv < 1); col[k] = mix(col[k], ink, im[((1 - iv[k]) * (H - 1)).astype(int), (iu[k] * (W - 1)).astype(int)])
        dirt = smoothstep(0.75, 1.0, r + 0.12 * s.hi) * 0.45; col = mix(col, c(0.30, 0.26, 0.19), dirt); return dict(color=col.astype(np.float32), rough=0.13 + 0.25 * dirt + 0.05 * np.clip(s.mid, 0, 1), metal=np.zeros(s.n, np.float32), height=np.zeros(s.n, np.float32))
    return {'wbrass': M.marks(brass, st, 1.0), 'heat': heat, 'bell': bell, 'chequer': chequer, 'knurl': knurl, 'gface': gface, 'bake': M.plain(tr, c(0.088, 0.049, 0.036), 0.38, 0.003, 4.0, 0.5, c(0.21, 0.125, 0.085)), 'redbake': M.plain(tr, c(0.33, 0.043, 0.032), 0.36, 0.003, 4.0, 0.9, c(0.50, 0.17, 0.12)),
            'olive': small(M.paint(big, c(*OLIVE), st=wd)), 'gasred': small(M.paint(big, c(0.43, 0.066, 0.048))), 'park': small(M.park(big)), 'steel': small(M.bare(big)), 'nickel': M.alloy(tr, c(0.66, 0.645, 0.60), c(0.40, 0.37, 0.31), 0.24), 'soot': M.plain(tr, c(0.05, 0.045, 0.042), 0.85, 0.01)}


MODEL = dict(od=OLIVE, tex=dict(a=2048), mats=mats, parts={'torch': dict(fn=build, pivot=(0, 0, 0), tex='a', drop=(0.0, 0.3, 1.0, 3.0), n=1, st=words(), res=0.055, scales=(0.10, 0.2, 0.4, 0.8, 1.6), aok=0.75, par=dict(carried=1.0))})


# ---------------------------------------------------------------- the flame: crossed blades and a halo across the mouth, one picture, additive (black = nothing)
def flame_mesh():
    """V, N, T, F in the gun frame. Picture: the left 3/4 = the flame from the side (u along it), the right 1/4 = the halo seen from the front"""
    V, N, T, F = [], [], [], []
    def quad(P, n, uv): i = len(V); V.extend(P); N.extend([n] * 4); T.extend(uv); F.extend([(i, i + 1, i + 2), (i, i + 2, i + 3)])
    for a in (0, 60, 120):
        y, z = np.cos(np.radians(a)), np.sin(np.radians(a)); w = np.array([0, y, z]) * FLAME_R; n = np.array([0, -z, y]); quad([np.array([-0.30, 0, 0]) - w, np.array([FLAME, 0, 0]) - w, np.array([FLAME, 0, 0]) + w, np.array([-0.30, 0, 0]) + w], n, [(0, 1), (.75, 1), (.75, 0), (0, 0)])
    for x, r in ((0.12, 0.80), (0.75, 0.46)): quad([np.array([x, -r, -r]), np.array([x, r, -r]), np.array([x, r, r]), np.array([x, -r, r])], np.array([1.0, 0, 0]), [(.75, 1), (1, 1), (1, 0), (.75, 0)])
    return np.array(V) @ RB.T + TIP, np.array(N) @ RB.T, np.array(T, float), np.array(F)


def flame_picture(w=512, h=128):
    """display colours 0..1: small white-blue cone, pale blue body, thin violet edge, a trace of orange at the end"""
    a, b = int(w * .75), w - int(w * .75); x = (np.arange(a) + .5) / a * (FLAME + .30) - .30; y = ((np.arange(h) + .5) / h * 2 - 1) * FLAME_R; X, Y = np.meshgrid(x, y); im = np.zeros((h, w, 3)); wob = 0.02 * np.sin(X * 5.1) + 0.012 * np.sin(X * 11.3 + 1)
    R = np.interp(X, [-.30, 0, .35, 1.1, 2.2, 3.2, 4.0], [.30, .36, .42, .40, .28, .13, .0]); q = np.abs(Y + wob * (X > 0)) / np.maximum(R, 1e-3); L = np.interp(X, [-.3, -.02, .05, .9, 2.0, 3.0, 3.9], [0, .55, .85, .62, .36, .16, 0]); body = np.clip(1 - q ** 2.4, 0, 1) * L; rim = np.exp(-((q - .80) / .16) ** 2) * L * .7
    Rc = np.interp(X, [0, .10, 1.15, 1.35], [.27, .27, .05, .0]); qc = np.abs(Y) / np.maximum(Rc, 1e-3); cone = smoothstep(1.12, .80, qc) * (X > -.02) * (X < 1.35); tail = np.exp(-((X - 2.9) / .65) ** 2) * np.clip(1 - q ** 2, 0, 1) * .16
    side = body[..., None] * c_(.10, .30, .88) + rim[..., None] * c_(.16, .22, .72) + cone[..., None] * c_(.62, .85, 1.0) + tail[..., None] * c_(.95, .42, .12); edge = smoothstep(0, .04, (1 - np.abs(Y) / FLAME_R)); im[:, :a] = side * edge[..., None]
    u, v = np.meshgrid((np.arange(b) + .5) / b * 2 - 1, (np.arange(h) + .5) / h * 2 - 1); r = np.hypot(u, v); g = np.clip(1 - r, 0, 1); im[:, a:] = (g ** 2.2)[..., None] * c_(.16, .34, .85) + (np.clip(1 - r / .42, 0, 1) ** 1.2)[..., None] * c_(.45, .62, .75); return np.clip(im, 0, 1)
