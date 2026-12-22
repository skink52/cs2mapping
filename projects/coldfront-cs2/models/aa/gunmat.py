"""Copy of mg_monsoon's mv_gunmat.py with small additions, for mg_coldfront.

Materials for the hard-surface weapons built with mv_gunkit: parkerised and bare steel, chipped olive and Soviet green paint, brass,
copper, lacquered steel, wood, bakelite, rubber, canvas, fibre, stencils and unreadable data plates. All computed per texel from noise and
from the real distance to LOD0's convex edges (wear, chips) and concave edges (oil, dust); no image files.

shaders(mesh, stencils=()) -> the dict build_prop.build / bake.bake wants. Colours are sRGB 0..1, heights in units.
Part parameters (Kit.use): wear (edge polish, 1 = normal), rust, oil, dust, mud (height in u up to which mud reaches, from the model's lowest point),
hand (0..1: polished by hands), knurl (0..1), cast (0..1 rough casting), heat (0..1 blued by firing), grain ('x'..: wood grain axis as gx, gy, gz).
stencils: dicts (o, u, v, n, img, color, alpha): an image laid on whatever faces n within 1 u of the plane.
AI-generated (Claude) for skink52, 22 Dec 2026.
"""
import numpy as np
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree
import gunkit as G
from noise import fbm, ridged, cells, hash01, smoothstep


def c_(*v): return np.array(v, np.float32)


def mix(a, b, t):
    t = np.asarray(t, np.float32)
    return a + (b - a) * (t[:, None] if t.ndim == 1 else t)


STEEL = c_(0.52, 0.515, 0.50); RUST_D = c_(0.22, 0.135, 0.085); RUST_L = c_(0.42, 0.265, 0.15); DUST = c_(0.43, 0.395, 0.33); MUD = c_(0.335, 0.295, 0.235); MUD_W = c_(0.19, 0.165, 0.13)


class S:
    """texel fields shared by every material"""
    def __init__(s, ctx, tr):
        P = ctx.P.astype(np.float32); s.P, s.c, s.n = P, ctx, ctx.n; s.x, s.y, s.z = P.T
        s.ed = tr[0].query(ctx.P, distance_upper_bound=2.5)[0].astype(np.float32) if tr[0] else np.full(ctx.n, 9, np.float32)
        s.cv = tr[1].query(ctx.P, distance_upper_bound=2.5)[0].astype(np.float32) if tr[1] else np.full(ctx.n, 9, np.float32)
        s.ed, s.cv = np.minimum(s.ed, 9), np.minimum(s.cv, 9)
        s.lo = s.f(0.10, 4, 301); s.mid = s.f(0.55, 4, 302); s.hi = s.f(2.6, 3, 303); s.fine = s.f(9.0, 2, 304)

    def f(s, k, o, seed): return fbm(s.x * k, s.y * k, s.z * k, o, seed=seed)

    def p(s, key, d=0.0): return np.array([q.get(key, d) for q in s.c.parts], np.float32)[s.c.part]

    def fx(s, name): return np.array([(c.get('fx') or (None,))[0] == name for c in s.c.chart_info])[s.c.chart]

    def wh(s): return np.array([[c['w'], c['h']] for c in s.c.chart_info], np.float32)[s.c.chart]


def finish(s, col, rough, metal, h, dust=0.5):
    """what lies on top of every material: dust in corners and on upward faces, rain-washed grime, mud from below, AO tint"""
    ao = np.clip(s.c.ao, 0, 1); up = np.clip(s.c.N[:, 2], 0, 1); fl = s.fx('floor')
    if fl.any():         # the floor of a cooling hole: deep shade
        I = np.flatnonzero(fl); fx = [c['fx'][1:] if (c.get('fx') or (0,))[0] == 'floor' else (1, 1, 1, 1, 1) for c in s.c.chart_info]; na, nx, ho, ln, ci = np.array(fx, np.float32)[s.c.chart[I]].T; w = s.wh()[I]
        u = s.c.S[I, 0] / w[:, 0] * (1 + 0.5 / na); v = s.c.S[I, 1] / w[:, 1]; ix = np.clip(np.floor(v * nx), 0, nx - 1); of = 0.5 + 0.5 * (ix % 2); du = u * na - of; du = (du - np.round(du)) / na
        q = 1 - smoothstep(0.80, 0.98, np.hypot(du * ci, (v - (ix + 0.5) / nx) * ln) / ho); col[I] *= (1 - 0.86 * q)[:, None]; metal[I] *= 1 - 0.7 * q; rough[I] += (0.85 - rough[I]) * q; ao[I] *= 1 - 0.65 * q
    k = s.p('dust', 1.0) * dust
    d = k * (smoothstep(0.55, 0.05, s.cv + 0.16 * s.mid) * 0.6 + up * smoothstep(-0.1, 0.55, s.lo + 0.4 * s.hi) * 0.45)
    d = np.clip(d, 0, 0.8); col = mix(col, DUST * (0.8 + 0.25 * s.hi[:, None]), d); rough = rough + (0.9 - rough) * d; metal = metal * (1 - d)
    g = smoothstep(0.75, 0.35, ao) * 0.5; col = mix(col, col * 0.45, g)
    top = s.p('mud'); m = np.zeros(s.n, np.float32)
    if (top > 0).any():
        z = s.z - s.c.lo[2]; sp = s.f(1.5, 3, 311)
        m = smoothstep(1.15, 0.55, z / np.maximum(top, 1e-3) + 0.55 * s.lo + 0.35 * s.mid) + smoothstep(0.30, 0.42, sp) * smoothstep(3.2, 0.8, z / np.maximum(top, 1e-3)) * 0.9
        m = np.clip(m, 0, 1) * (top > 0) * (0.72 + 0.28 * smoothstep(-0.4, 0.3, s.hi))
        wet = smoothstep(0.7, 0.0, z / np.maximum(top, 1e-3) + 0.4 * s.lo)
        col = mix(col, mix(MUD * (0.9 + 0.22 * s.hi[:, None]), MUD_W, wet), m); rough = rough * (1 - m) + m * (0.92 - 0.45 * wet); metal = metal * (1 - m)
        h = h * (1 - 0.7 * m) + m * (0.05 + 0.05 * s.mid + 0.02 * s.hi)
    return dict(ao=ao, color=np.clip(col * (0.72 + 0.28 * ao[:, None]), 0.01, 1), rough=np.clip(rough, 0.12, 1), metal=np.clip(metal, 0, 1), height=h)


def _slotcut(s, col, h):
    f = s.fx('slot')
    if f.any():
        w = s.wh(); u, v = s.c.S[:, 0] - w[:, 0] / 2, s.c.S[:, 1] - w[:, 1] / 2; sq = np.abs(w[:, 0] - w[:, 1]) < 1e-4
        k = f & sq & (np.abs(v) < w[:, 1] * 0.09); h = h - 0.08 * k; col = np.where(k[:, None], col * 0.3, col)
    return col, h


def park(tr, base=c_(0.225, 0.228, 0.218), sheen=0.0, metal0=0.55):
    """manganese phosphate / blued steel: dark matte grey-green, polished on edges and where hands go, oil-dark near joints"""
    def sh(ctx):
        s = S(ctx, tr); w = s.p('wear', 1.0); hand = s.p('hand'); oil = s.p('oil', 0.4); ru = s.p('rust', 0.25); heat = s.p('heat')
        col = base * (1 + 0.16 * s.lo + 0.14 * s.mid + 0.10 * s.fine)[:, None]
        col = mix(col, col * c_(1.12, 1.02, 0.88), smoothstep(-0.1, 0.5, s.f(0.23, 3, 305)) * 0.6)
        rough = 0.56 - sheen + 0.07 * s.mid + 0.05 * s.fine; metal = np.full(s.n, metal0, np.float32)
        h = 0.006 * s.fine + 0.05 * s.p('cast') * (s.f(3.2, 3, 306) - 0.2)
        k = s.p('knurl')
        if k.any():
            u, v = ctx.S[:, 0] * 7, ctx.S[:, 1] * 7; h = h + k * 0.05 * (np.abs(np.sin(u + v)) + np.abs(np.sin(u - v)))
        ht = heat * smoothstep(-0.3, 0.4, s.lo + 0.3); col = mix(col, c_(0.16, 0.14, 0.15), ht * 0.7)
        o = oil * smoothstep(0.9, 0.1, s.cv + 0.35 * s.lo) + oil * smoothstep(0.12, 0.5, s.lo) * 0.7; o = np.clip(o, 0, 1); col = mix(col, col * 0.62, o * 0.75); rough = rough - 0.22 * o
        # handling: broad soft polish, then the bright line on the arris, broken by noise
        b = np.clip(hand * (0.5 + 0.8 * s.mid) + w * 0.18 * smoothstep(0.30, 0.0, s.ed + 0.30 * s.mid + 0.05), 0, 0.85); col = mix(col, c_(0.33, 0.33, 0.325), b); rough = rough - 0.16 * b; metal = metal + 0.35 * b
        e = np.clip(w, 0, 2) * smoothstep(0.115, 0.02, s.ed + 0.12 * s.hi + 0.05 * s.mid - 0.03 * w) * (0.06 + 0.94 * smoothstep(-0.08, 0.36, s.f(0.30, 3, 309) + 0.45 * s.mid + 0.15 * s.hi)) * smoothstep(0.35, 0.75, ctx.ao); e = np.clip(e, 0, 0.72)
        col = mix(col, STEEL, e); rough = rough + (0.33 - rough) * e; metal = metal + (0.97 - metal) * e
        sc = smoothstep(0.965, 0.99, ridged(s.x * 0.35 + s.z * 0.12, s.y * 0.8, s.z * 0.9 - s.x * 0.1, 2, seed=307)) * smoothstep(0.0, 0.3, s.lo) * w * 0.5; col = mix(col, STEEL * 0.8, sc); metal = metal + 0.2 * sc
        r = np.clip(ru * (smoothstep(0.30, 0.62, s.f(0.34, 4, 308) + 0.25 * s.hi) + 0.8 * smoothstep(0.35, 0.02, s.cv + 0.2 * s.hi) * smoothstep(-0.1, 0.4, s.mid)), 0, 0.8) * (1 - 0.8 * o)
        col = mix(col, mix(RUST_D, RUST_L, np.clip(0.5 + 0.8 * s.hi, 0, 1)), r); rough = rough + (0.9 - rough) * r; metal = metal * (1 - r); h = h + 0.012 * r * s.hi
        col, h = _slotcut(s, col, h); col, h = _head(s, col, h)
        return finish(s, col, rough, metal, h, 0.40)
    return sh


def bare(tr):
    """machined steel left bright: bolts, slides, breech faces, recoil rods"""
    def sh(ctx):
        s = S(ctx, tr); ru = s.p('rust', 0.25); col = c_(0.37, 0.365, 0.355) * (1 + 0.10 * s.lo + 0.10 * s.hi)[:, None]; rough = 0.36 + 0.10 * s.mid + 0.05 * s.fine; metal = np.full(s.n, 0.92, np.float32)
        o = smoothstep(0.7, 0.05, s.cv + 0.3 * s.mid); col = mix(col, c_(0.13, 0.12, 0.105), o * 0.65); rough = rough - 0.08 * o
        e = smoothstep(0.16, 0.03, s.ed + 0.1 * s.hi); col = mix(col, c_(0.68, 0.67, 0.65), e * 0.7)
        r = np.clip(ru * (smoothstep(0.15, 0.55, s.f(0.5, 4, 312) + 0.3 * s.hi) + smoothstep(0.3, 0.0, s.cv + 0.2 * s.hi) * 0.7), 0, 0.85); col = mix(col, mix(RUST_D, RUST_L, np.clip(0.5 + s.hi, 0, 1)), r); rough = rough + (0.88 - rough) * r; metal = metal * (1 - r)
        h = 0.004 * s.fine + 0.01 * r * s.hi; col, h = _slotcut(s, col, h); return finish(s, col, rough, metal, h, 0.35)
    return sh


def paint(tr, base, primer=c_(0.265, 0.20, 0.15), st=()):
    """brush / spray painted steel or aluminium: faded tone, primer ring round every chip, bare metal inside it, rust weeping from it"""
    def sh(ctx):
        s = S(ctx, tr); w = s.p('wear', 1.0); ru = s.p('rust', 0.5); up = np.clip(ctx.N[:, 2], 0, 1); hand = s.p('hand')
        fade = smoothstep(-0.4, 0.5, s.lo) * 0.55 + 0.5 * up; col = base * (1 + (0.10 * s.lo + 0.07 * s.mid) * (1 - 0.5 * s.p('carried')) + 0.05 * s.fine)[:, None]; col = mix(col, col * 1.10 + c_(0.045, 0.043, 0.03), np.clip(fade, 0, 1) * 0.8)
        run = s.f(1.0, 2, 313); st_ = fbm(s.x * 0.8, s.y * 0.8, s.z * 0.07, 3, seed=314) * (1 - s.p('carried')); col = mix(col, col * 0.70, smoothstep(0.12, 0.5, st_) * (1 - up) * 0.55)
        rough = 0.66 + 0.10 * s.lo + 0.05 * s.fine; metal = np.zeros(s.n, np.float32); h = 0.006 * s.f(5.0, 2, 315) * (1 - 0.6 * s.p('carried')) + 0.05 * s.p('cast') * (s.f(3.2, 3, 306) - 0.2)
        for q in st:
            d = ctx.P - q['o']; n = np.cross(q['u'], q['v']); n = n / np.linalg.norm(n); lu, lv = np.linalg.norm(q['u']), np.linalg.norm(q['v'])
            a, b = d @ q['u'] / lu ** 2, d @ q['v'] / lv ** 2; k = (np.abs(d @ n) < q.get('t', 0.8)) & (ctx.N @ n > 0.6) & (a > 0) & (a < 1) & (b > 0) & (b < 1)
            if k.any():
                H, W = q['img'].shape; v = q['img'][((1 - b[k]) * (H - 1)).astype(int), (a[k] * (W - 1)).astype(int)] * np.clip(0.95 + 0.7 * s.mid[k] + 0.4 * s.hi[k], 0, 1) * 0.92
                col[k] = mix(col[k], np.asarray(q['color'], np.float32), v)
        # chips: along edges, more on worn parts, plus scattered knocks
        q = s.ed + 0.42 * s.mid + 0.20 * s.hi; c0 = np.clip(w, 0, 2.5) * smoothstep(0.24, 0.12, q - 0.07 * w + 0.12) * smoothstep(-0.12, 0.26, s.f(0.21, 3, 316) + 0.3 * s.mid + 0.22 * w - 0.16) * smoothstep(0.35, 0.75, ctx.ao)
        kn = smoothstep(0.36, 0.42, s.f(0.95, 3, 317) + 0.16 * s.hi + 0.05 * w - 0.05) * smoothstep(0.18, 0.42, s.f(0.13, 3, 319)) * np.clip(w, 0, 1.5) * 0.9          # knocks come in patches where things get hit + hand * smoothstep(-0.05, 0.12, s.mid)
        chip = np.clip(np.maximum(c0, kn), 0, 1); core = np.clip(smoothstep(0.55, 0.95, chip), 0, 1)
        col = mix(col, primer * (1 + 0.2 * s.hi[:, None]), smoothstep(0.15, 0.5, chip) * 0.9)
        rs = smoothstep(-0.25, 0.35, s.mid + 0.5 * s.hi + (ru - 0.5)); mt = mix(c_(0.45, 0.44, 0.42) * (1 + 0.15 * s.hi[:, None]), mix(RUST_D, RUST_L, np.clip(0.5 + s.hi, 0, 1)), np.clip(rs * ru * 1.5, 0, 1))
        col = mix(col, mt, core); metal = core * (0.85 - 0.8 * np.clip(rs * ru * 1.5, 0, 1)); rough = rough + (0.45 + 0.4 * rs * ru - rough) * core; h = h - 0.018 * smoothstep(0.2, 0.6, chip)
        weep = ru * smoothstep(0.55, 0.05, s.cv + 0.25 * s.mid) * smoothstep(-0.1, 0.4, s.lo + 0.3 * s.hi) * 0.7 + ru * smoothstep(0.30, 0.6, st_) * smoothstep(1.6, 0.2, s.ed) * (1 - up) * 0.4; col = mix(col, RUST_L * 0.75, np.clip(weep, 0, 0.7))
        sc = smoothstep(0.96, 0.985, ridged(s.x * 0.22 + s.z * 0.2, s.y * 0.5, s.z * 0.55 - s.x * 0.1, 2, seed=318)) * smoothstep(0.05, 0.3, s.lo) * w * 0.7; col = mix(col, col * 1.3 + 0.07, sc)
        col, h = _slotcut(s, col, h); return finish(s, col, rough, metal, h, 0.75)
    return sh


def _head(s, col, h):
    """a cartridge's base: primer in its pocket, rim shadow"""
    f = s.fx('head')
    if f.any():
        w = s.wh(); f = f & (np.abs(w[:, 0] - w[:, 1]) < 1e-4); r = np.hypot(s.c.S[:, 0] - w[:, 0] / 2, s.c.S[:, 1] - w[:, 1] / 2) / (w[:, 0] / 2)
        g = f * (smoothstep(0.05, 0.02, np.abs(r - 0.42)) + 0.7 * smoothstep(0.06, 0.02, np.abs(r - 0.86))); p = f & (r < 0.40); col = np.where(p[:, None], col * c_(1.06, 0.86, 0.72), col) * (1 - 0.75 * np.clip(g, 0, 1))[:, None]; h = h - 0.03 * g
    return col, h


def alloy(tr, base, tarn, rough0=0.34):
    """brass, copper, gilding metal"""
    def sh(ctx):
        s = S(ctx, tr); t = smoothstep(-0.35, 0.45, s.lo + 0.5 * s.mid); col = mix(base * (1 + 0.1 * s.hi[:, None]), tarn, t * 0.75); rough = rough0 + 0.22 * t + 0.05 * s.fine; e = smoothstep(0.15, 0.03, s.ed + 0.1 * s.hi)
        col = mix(col, base * 1.12, e * 0.6); g = smoothstep(0.35, 0.0, s.cv + 0.15 * s.hi); col = mix(col, tarn * 0.45, g * 0.7); col, h = _head(s, col, 0.003 * s.hi); return finish(s, col, rough, np.full(s.n, 0.93, np.float32) - 0.2 * t, h, 0.25)
    return sh


def wood(tr, fresh=c_(0.52, 0.38, 0.23), dark=c_(0.26, 0.17, 0.10), grey=c_(0.43, 0.39, 0.33), weather=0.35, gloss=0.0, st=(), coat=None):
    """grain along part axis gx, gy, gz (default x)"""
    def sh(ctx):
        s = S(ctx, tr); g = np.stack([s.p('gx', 1.0), s.p('gy'), s.p('gz')], 1); a = (ctx.P * g).sum(1); q = ctx.P - g * a[:, None]; sd = s.p('seed'); o = q + np.stack([sd * 3.1 % 17 + 9, sd * 5.7 % 13 + 7, sd * 7.3 % 11 + 11], 1)
        wv = fbm(a * 0.03 + sd, o[:, 1] * 0.2, o[:, 2] * 0.2, 3, seed=321) * 1.6; r = np.sqrt((o * o).sum(1)) * 1.35 + wv; rg = r % 1.0; late = smoothstep(0.45, 0.92, rg) * (1 - smoothstep(0.92, 1.0, rg))
        fib = fbm(a * 0.10 + sd, o[:, 1] * 3.5 + o[:, 0] * 3.5, o[:, 2] * 3.5, 3, seed=322); fi2 = fbm(a * 0.4, o[:, 1] * 12 + o[:, 0] * 12, o[:, 2] * 12, 2, seed=323)
        w = np.clip(weather + 0.35 * s.lo + 0.25 * s.p('tone'), 0, 1); col = mix(fresh * (1 + 0.12 * fib[:, None]), dark, late * 0.26 + 0.14 * (fi2 + 0.5) + 0.10 * np.clip(fib, 0, 1)); col = mix(col, grey * (1 + 0.22 * fib[:, None] - 0.10 * late[:, None]), w)
        cr = smoothstep(0.95, 0.99, ridged(a * 0.02 + sd, o[:, 1] * 1.1 + o[:, 0] * 1.1, o[:, 2] * 1.1, 3, seed=324)) * (1 - gloss); col = mix(col, dark * 0.35, cr * 0.85)
        po = s.p('pore'); pr = smoothstep(0.86, 0.95, ridged(a * 0.10 + sd, o[:, 1] * 5.0 + o[:, 0] * 5.0, o[:, 2] * 5.0, 2, seed=327)) * po; col = mix(col, dark * 0.55, pr * 0.7)
        endg = smoothstep(0.7, 0.9, np.abs((ctx.N * g).sum(1))); col = mix(col, dark * (1.25 - 0.4 * late[:, None]), endg * 0.6)
        h = (-0.012 * late - 0.06 * cr + 0.008 * fi2) * (1 - gloss * 0.7); rough = 0.80 - 0.35 * gloss + 0.08 * fib; e = smoothstep(0.35, 0.05, s.ed + 0.25 * s.mid); col = mix(col, fresh * 1.12, e * 0.45 * (1 - 0.5 * w))
        if coat is not None:         # thin military paint soaked into the boards: grain ghosts through, corners and cracks are rubbed to wood
            cv = np.clip(1 - 0.80 * smoothstep(0.36, 0.06, s.ed + 0.40 * s.mid + 0.15 * s.hi) * smoothstep(-0.35, 0.30, s.f(0.16, 3, 326) + 0.3 * s.mid) - 0.8 * smoothstep(0.30, 0.52, s.f(0.45, 4, 325) + 0.35 * fib) - cr, 0.06, 1) * 0.93
            col = mix(col, coat * (1 + 0.14 * s.lo + 0.10 * s.mid + 0.16 * fib - 0.10 * late)[:, None] + 0.02 * np.clip(ctx.N[:, 2], 0, 1)[:, None], cv)
        hd = s.p('hand'); col = mix(col, dark * 0.8, hd * smoothstep(-0.2, 0.4, s.lo + 0.3 * s.mid) * 0.6); rough = rough - 0.15 * hd
        for q_ in st:
            d = ctx.P - q_['o']; n = np.cross(q_['u'], q_['v']); n = n / np.linalg.norm(n); lu, lv = np.linalg.norm(q_['u']), np.linalg.norm(q_['v']); u_, v_ = d @ q_['u'] / lu ** 2, d @ q_['v'] / lv ** 2
            k = (np.abs(d @ n) < q_.get('t', 0.8)) & (ctx.N @ n > 0.6) & (u_ > 0) & (u_ < 1) & (v_ > 0) & (v_ < 1)
            if k.any(): H, W = q_['img'].shape; v = q_['img'][((1 - v_[k]) * (H - 1)).astype(int), (u_[k] * (W - 1)).astype(int)] * np.clip(0.8 + 0.8 * fib[k] + 0.4 * s.mid[k], 0, 1) * 0.88; col[k] = mix(col[k], np.asarray(q_['color'], np.float32), v)
        return finish(s, col, rough, np.zeros(s.n, np.float32), h, 0.5)
    return sh


def plain(tr, base, rough0=0.7, grain=0.02, freq=4.0, dust=0.6, worn=None):
    """bakelite, nylon, rubber, canvas-like plain dielectrics"""
    def sh(ctx):
        s = S(ctx, tr); n = s.f(freq, 3, 331); col = base * (1 + 0.12 * s.lo + 0.10 * s.mid + 0.10 * n)[:, None]; e = smoothstep(0.30, 0.03, s.ed + 0.2 * s.mid); col = mix(col, base * 1.9 + 0.03 if worn is None else worn, e * 0.5 * s.p('wear', 1.0)); h = grain * n
        rough = rough0 + 0.08 * s.mid - 0.12 * e; ty = s.fx('tyre')
        if ty.any():         # sidewall: raised ribs at fixed radii are modelled; add faint moulding lines and scuffs
            v = ctx.S[:, 1]; h = h + np.where(ty, 0.03 * np.maximum(0, np.sin(v * 5.5)) ** 8, 0); col = np.where(ty[:, None], mix(col, base * 1.7, smoothstep(0.25, 0.55, s.f(0.9, 3, 332)) * 0.5), col)
        return finish(s, col, rough, np.zeros(s.n, np.float32), h, dust)
    return sh


def canvas(tr, base, freq=9.0):
    def sh(ctx):
        s = S(ctx, tr); col = base * (1 + 0.14 * s.lo + 0.10 * s.mid + 0.05 * s.f(5.0, 2, 342))[:, None]; st = smoothstep(0.1, 0.5, s.f(0.18, 4, 341)); col = mix(col, base * 0.55, st * 0.5)
        return finish(s, mix(col, base * 1.35, smoothstep(0.35, 0.05, s.ed + 0.2 * s.mid) * 0.4), 0.92 + 0 * s.lo, np.zeros(s.n, np.float32), 0.010 * s.f(5.0, 2, 342) + 0.03 * s.mid, 0.7)
    return sh


def void(tr):
    return lambda ctx: dict(color=np.full((ctx.n, 3), 0.022, np.float32), rough=np.full(ctx.n, 0.95, np.float32), metal=np.zeros(ctx.n, np.float32), height=np.zeros(ctx.n, np.float32))


def glass(tr):
    def sh(ctx):
        s = S(ctx, tr); d = smoothstep(0.1, 0.5, s.lo + 0.4 * s.hi) * 0.4; return dict(color=mix(np.tile(c_(0.03, 0.045, 0.05), (s.n, 1)), DUST, d * 0.5), rough=0.10 + 0.5 * d, metal=np.full(s.n, 0.25, np.float32), height=np.zeros(s.n, np.float32))
    return sh


def plate(tr, blank=False, ground=c_(0.09, 0.09, 0.085), metal=c_(0.58, 0.56, 0.50)):
    """a stamped data plate: border, a title bar and rows of marks that only look like lettering (blank: the border only, for a plate with real stamped text)"""
    def sh(ctx):
        s = S(ctx, tr); w = s.wh(); u, v = ctx.S[:, 0] / w[:, 0], ctx.S[:, 1] / w[:, 1]; asp = w[:, 0] / w[:, 1]; bd = np.minimum(np.minimum(u * asp, (1 - u) * asp), np.minimum(v, 1 - v)); line = (bd > 0.05) & (bd < 0.08)
        row = np.floor((v - 0.12) / 0.095); fr = ((v - 0.12) / 0.095) % 1; cx = u * asp / 0.040; ch = np.floor(cx); k = hash01((row * 131 + ch).astype(int), 5); L = hash01(row.astype(int), 9)
        gl = (k > 0.22) & (((cx % 1) > 0.18) & ((cx % 1) < 0.80)) & (np.abs(((cx % 1) - 0.5) * (1 if True else 0) + (fr - 0.5) * (k - 0.6)) < 0.33) & (hash01((row * 17 + ch * 3 + np.floor(fr * 4) * 7).astype(int), 3) > 0.25)
        ink = line | (gl & (not blank) & (fr > 0.28) & (fr < 0.78) & (bd > 0.12) & (u < 0.35 + 0.6 * L)); big = w[:, 0] * w[:, 1] > 1.0; ink = ink & big; col = mix(np.tile(ground, (s.n, 1)), metal, ink * 0.9)
        e = np.clip(smoothstep(0.22, 0.03, s.ed + 0.15 * s.hi) + smoothstep(0.35, 0.5, s.mid), 0, 1); col = mix(col, metal * 0.85, e * 0.8)
        return finish(s, col, 0.48 + 0.1 * s.mid, np.clip(ink * 0.7 + e * 0.6, 0, 0.9).astype(np.float32), 0.02 * ink, 0.5)
    return sh


def dial(tr):
    """instrument face on a disk chart: black ground, light rim, ticks over 270 degrees, open at the bottom, one needle (part parameter ang turns it on)"""
    def sh(ctx):
        s = S(ctx, tr); w = s.wh(); x, y = [(ctx.S[:, i] / w[:, i] - 0.5) * 2 for i in (0, 1)]; r = np.hypot(x, y); a = np.degrees(np.arctan2(y, x)); q = (a + 45) % 360
        ink = (r > 0.88) | ((r > 0.62) & (r < 0.82) & (q < 272) & (np.abs((q + 13.5) % 27 - 13.5) < 2.6)); nd = np.radians(40.0 + s.p('ang')); need = (np.abs(x * np.sin(nd) - y * np.cos(nd)) < 0.05) & (x * np.cos(nd) + y * np.sin(nd) > -0.1) & (r < 0.74)
        return dict(color=np.where((ink | need)[:, None], c_(0.72, 0.70, 0.62), c_(0.035, 0.035, 0.035)).astype(np.float32), rough=np.full(s.n, 0.32, np.float32), metal=np.zeros(s.n, np.float32), height=np.zeros(s.n, np.float32))
    return sh


def burnt(inner):
    """what a fire leaves: paint gone to grey primer ash and fresh orange rust, soot where flames licked upward, paint surviving low down"""
    def sh(ctx):
        o = inner(ctx); P = ctx.P.astype(np.float32); f = lambda k, n, s: fbm(P[:, 0] * k, P[:, 1] * k, P[:, 2] * k, n, seed=s); a, b, c = f(0.045, 4, 401), f(0.30, 4, 402), f(2.2, 3, 403); z = P[:, 2] - ctx.lo[2]
        left = smoothstep(-0.02, 0.36, a + 0.35 * b - 0.012 * np.clip(z - 14, 0, 40)) * 0.8                   # share of old surface that survives
        rust = mix(np.tile(c_(0.235, 0.150, 0.105), (len(z), 1)), c_(0.385, 0.255, 0.165), np.clip(0.5 + 0.9 * b + 0.4 * c, 0, 1)); ash = c_(0.40, 0.385, 0.36) * (1 + 0.2 * c)[:, None]
        col = mix(rust, ash, smoothstep(-0.12, 0.30, f(0.11, 4, 404) + 0.3 * c) * 0.80); soot = np.clip(smoothstep(-0.22, 0.28, f(0.07, 3, 405) + 0.25 * b) * (0.45 + 0.012 * z), 0, 0.93); col = mix(col, c_(0.045, 0.042, 0.040), soot)
        k = 1 - left; o['color'] = np.clip(mix(o['color'] * 0.72, col * (0.6 + 0.4 * np.clip(ctx.ao, 0, 1))[:, None], k), 0.01, 1).astype(np.float32); o['rough'] = o['rough'] * left + 0.92 * k; o['metal'] = o['metal'] * left; o['height'] = o['height'] + 0.03 * k * (b + 0.6 * c); return o
    return sh


def _uv(ctx, i):
    c = ctx.chart_info[i]; k = np.flatnonzero(ctx.chart == i); return k, ctx.S[k, 0] / c['w'], ctx.S[k, 1] / c['h'], c


def marks(inner, st=(), grain=1.0):
    """another material with what the door guns need on top: stamped lettering (stencils with eng=1: sunk, with worn paint left in it), the deep
    shade of milled slots (chart fx ('gap', [(u0, v0, u1, v1), ..])) and a moulding seam along y 0 (part parameter seam). grain scales the inner
    material's own bumps"""
    def sh(ctx):
        o = inner(ctx); col, h = o['color'], o['height'] * grain
        for q in st:
            if not q.get('eng'): continue
            d = ctx.P - q['o']; lu, lv = np.linalg.norm(q['u']), np.linalg.norm(q['v']); n = np.cross(q['u'], q['v']); n = n / np.linalg.norm(n); a, b = d @ q['u'] / lu ** 2, d @ q['v'] / lv ** 2
            k = np.flatnonzero((np.abs(d @ n) < 0.6) & (ctx.N @ n > 0.6) & (a > 0) & (a < 1) & (b > 0) & (b < 1))
            if not len(k): continue
            import mv_geo as MG
            from scipy import ndimage
            W = max(int(lu * ctx.d * 1.6), 8); H = max(int(lv * ctx.d * 1.6), 4); im = Image.fromarray((MG.text_img(q['lines'], W * 6, H * 6, fonts=['DejaVuSansCondensed-Bold.ttf', 'arialbd.ttf', 'DejaVuSans-Bold.ttf'], rough=False)[..., 3] * 255).astype(np.uint8)).resize((W, H), Image.BOX)
            v = np.clip(ndimage.map_coordinates(np.asarray(im, np.float32) / 255, [(1 - b[k]) * H - 0.5, a[k] * W - 0.5], order=1) * 1.25, 0, 1); f = np.clip(0.72 + 0.9 * fbm(ctx.P[k, 0] * 1.4, ctx.P[k, 1] * 1.4, ctx.P[k, 2] * 1.4, 3, seed=351), 0.25, 1)
            col[k] = mix(col[k], np.asarray(q['color'], np.float32), v * f * q.get('alpha', 0.8)); h[k] -= 0.03 * v; o['metal'][k] *= 1 - 0.8 * v * f; o['rough'][k] += (0.7 - o['rough'][k]) * v * f
        for i in np.unique(ctx.chart):
            fx = ctx.chart_info[i].get('fx') or (None,)
            if fx[0] != 'gap': continue
            k, u, v, c = _uv(ctx, i); g = np.zeros(len(k), np.float32)
            for u0, v0, u1, v1 in fx[1]: g = np.maximum(g, smoothstep(-0.02, 0.07, np.minimum(np.minimum(u - u0, u1 - u) * c['w'], np.minimum(v - v0, v1 - v) * c['h'])))
            col[k] *= (1 - 0.88 * g)[:, None]; o['metal'][k] *= 1 - 0.8 * g; o['rough'][k] += (0.9 - o['rough'][k]) * g; o['ao'][k] *= 1 - 0.6 * g
        se = np.array([q.get('seam', 0.0) for q in ctx.parts], np.float32)[ctx.part]
        if se.any(): g = se * smoothstep(0.075, 0.02, np.abs(ctx.P[:, 1])) * (np.abs(ctx.N[:, 1]) < 0.7); col *= (1 - 0.45 * g)[:, None]; h -= 0.03 * g
        o['height'] = h; return o
    return sh


def polym(tr, base=c_(0.066, 0.066, 0.064)):
    """moulded glass-filled nylon furniture: uneven sheen, greasy polish where hands and cheek rub (hand), fine moulded grain (grain), pale scuffs"""
    def sh(ctx):
        s = S(ctx, tr); w = s.p('wear', 1.0); hand = s.p('hand'); gr = s.p('grain'); up = np.clip(ctx.N[:, 2], 0, 1); sh_ = s.f(0.45, 3, 352)
        col = base * (1 + 0.16 * s.lo + 0.14 * s.mid + 0.08 * s.fine)[:, None]; rough = 0.56 + 0.16 * sh_ + 0.05 * s.hi + 0.04 * s.fine; h = 0.004 * s.fine + gr * 0.007 * smoothstep(-0.2, 0.4, s.f(8.0, 2, 353))
        b = np.clip(hand * (0.45 + 0.9 * s.mid + 0.45 * smoothstep(0.7, 0.0, s.ed)), 0, 0.8); rough = rough - 0.20 * b; col = mix(col, base * 1.7, b * 0.45)
        e = w * smoothstep(0.13, 0.02, s.ed + 0.14 * s.hi + 0.06 * s.mid) * smoothstep(-0.1, 0.35, s.f(0.30, 3, 309) + 0.4 * s.mid); e = np.clip(e, 0, 0.8); col = mix(col, c_(0.21, 0.21, 0.20), e * 0.75); rough = rough + (0.62 - rough) * e * 0.5
        sc = smoothstep(0.955, 0.985, ridged(s.x * 0.45 + s.z * 0.2, s.y * 0.9, s.z * 1.1 - s.x * 0.15, 2, seed=354)) * smoothstep(0.0, 0.3, s.lo + 0.2 * s.mid) * w; col = mix(col, c_(0.24, 0.24, 0.23), sc * 0.5); h -= 0.006 * sc
        return finish(s, col, rough, np.zeros(s.n, np.float32), h, 0.55)
    return sh


def bag(tr, base, st=()):
    """washed cotton webbing: woven grain, stitched hems (chart fx ('stitch', inset, sides)), sun-faded top, oil and dirt where it is handled, stencils"""
    def sh(ctx):
        s = S(ctx, tr); up = np.clip(ctx.N[:, 2], 0, 1); u, v = ctx.S[:, 0], ctx.S[:, 1]; p = 2 * np.pi / 0.16; a, b = np.sin(u * p), np.sin(v * p); wv = np.where(np.sin(u * p / 2) * np.sin(v * p / 2) > 0, np.abs(a), np.abs(b)).astype(np.float32)
        col = base * (0.96 + 0.07 * wv + 0.16 * s.lo + 0.13 * s.mid + 0.05 * s.fine)[:, None]; col = mix(col, col * 1.16 + 0.025, np.clip(up * 0.8 + smoothstep(-0.2, 0.5, s.lo) * 0.4, 0, 1) * 0.7); h = 0.012 * wv + 0.035 * s.mid * (1 - up * 0.5) + 0.010 * s.hi
        for q in st:
            if q.get('eng'): continue
            d = ctx.P - q['o']; n = np.cross(q['u'], q['v']); n = n / np.linalg.norm(n); lu, lv = np.linalg.norm(q['u']), np.linalg.norm(q['v']); x, y = d @ q['u'] / lu ** 2, d @ q['v'] / lv ** 2; k = (np.abs(d @ n) < q.get('t', 0.8)) & (ctx.N @ n > 0.6) & (x > 0) & (x < 1) & (y > 0) & (y < 1)
            if k.any(): H, W = q['img'].shape; t = q['img'][((1 - y[k]) * (H - 1)).astype(int), (x[k] * (W - 1)).astype(int)] * np.clip(0.80 + 0.6 * s.mid[k] + 0.5 * s.hi[k], 0, 1) * (0.72 + 0.2 * wv[k]); col[k] = mix(col[k], np.asarray(q['color'], np.float32), t)
        col = mix(col, base * 0.42, smoothstep(0.12, 0.55, s.f(0.22, 4, 341) + 0.2 * s.hi) * 0.55); col = mix(col, base * 1.4 + 0.02, smoothstep(0.16, 0.02, s.ed + 0.14 * s.hi) * 0.55)
        for i in np.unique(ctx.chart):
            fx = ctx.chart_info[i].get('fx') or (None,)
            if fx[0] != 'stitch': continue
            k, x, y, c = _uv(ctx, i); x, y = x * c['w'], y * c['h']; D = {'l': (x, y), 'r': (c['w'] - x, y), 'b': (y, x), 't': (c['h'] - y, x)}
            for sd in fx[2]:
                e, t = D[sd]; ln = smoothstep(0.045, 0.015, np.abs(e - fx[1])); da = ln * (((t / 0.24) % 1) < 0.66); col[k] = mix(col[k], base * 1.4 + 0.03, da * 0.6); col[k] *= (1 - 0.35 * ln * (1 - da))[:, None]; h[k] += 0.012 * da - 0.022 * smoothstep(0.16, 0.0, np.abs(e - fx[1])) * (1 - da)
        return finish(s, np.clip(col, 0, 1), 0.93 + 0.03 * s.mid, np.zeros(s.n, np.float32), h, 0.7)
    return sh


def thread(tr):
    """a machined screw: bare steel with a square thread cut into it along the chart's height, grease in the grooves"""
    base = bare(tr)
    def sh(ctx):
        o = base(ctx); q = np.abs((ctx.S[:, 1] / 1.3 + ctx.S[:, 0] / np.array([c['w'] for c in ctx.chart_info], np.float32)[ctx.chart]) % 1 - 0.5) * 2; g = smoothstep(0.42, 0.62, q)
        o['color'] = mix(o['color'], c_(0.055, 0.050, 0.042), g * 0.9); o['rough'] = o['rough'] * (1 - 0.3 * g); o['metal'] = o['metal'] * (1 - 0.6 * g); o['height'] = o['height'] - 0.05 * g; return o
    return sh


def pit(tr):
    """dug recoil pit under a firing platform: trodden earth at its rim, damp and darker towards the middle"""
    def sh(ctx):
        s = S(ctx, tr); w = s.wh(); u, v = ctx.S[:, 0], ctx.S[:, 1]; d = np.minimum(np.minimum(u, w[:, 0] - u), np.minimum(v, w[:, 1] - v)); q = smoothstep(1.0, 8.0, d + 1.5 * s.mid + 0.7 * s.hi); g = (1 + 0.30 * s.hi + 0.15 * s.fine)[:, None]
        col = mix(mix(MUD, MUD_W, smoothstep(-0.3, 0.6, s.mid) * smoothstep(0.0, 3.0, d)) * g, MUD_W * 0.5 * g, q); return dict(color=col.astype(np.float32), rough=np.full(s.n, 0.95, np.float32), metal=np.zeros(s.n, np.float32), height=(0.30 * s.hi + 0.10 * s.fine) * (1 - 0.3 * q), ao=1 - 0.5 * q)
    return sh


def scale_(tr):
    """graduated arc (light lacquer, dark ticks every `step` degrees, 2 by default, every fifth long) round the y axis through part parameters cx, cz"""
    def sh(ctx):
        s = S(ctx, tr); x, z = s.x - s.p('cx'), s.z - s.p('cz'); r = np.hypot(x, z); a = np.degrees(np.arctan2(z, x)) % 360; hi = r.max(); q = hi / 7.0; st = s.p('step', 2.0); t2 = np.abs((a + st / 2) % st - st / 2); t10 = np.abs((a + st * 2.5) % (st * 5) - st * 2.5); w = np.degrees(0.035 * max(q, 0.6) / np.maximum(r, 1e-3))
        ink = (r > hi - 1.1 * q * 1.6 ** (q < 0.5)) & (((t2 < w) & (r > hi - 0.65 * q * 1.8 ** (q < 0.5))) | (t10 < w * 1.5)) & (r < hi - 0.12 * q) | (np.abs(r - hi + 1.15 * q * 1.7 ** (q < 0.5)) < 0.035); cut = smoothstep(-0.1, 0.35, s.mid + 0.4 * s.hi)
        col = mix(np.tile(c_(0.56, 0.54, 0.47), (s.n, 1)) * (1 + 0.08 * s.lo[:, None]), c_(0.04, 0.04, 0.038), ink * (0.95 - 0.35 * cut)); e = smoothstep(0.16, 0.03, s.ed + 0.12 * s.hi); col = mix(col, STEEL * 0.8, e * 0.8)
        return finish(s, col, 0.42 + 0.1 * s.mid, 0.25 + 0.6 * e, -0.015 * ink, 0.5)
    return sh


def lens(tr):
    """ocular of a telescope on a disk chart: the pale exit pupil with the reticle in it, dark towards the rim"""
    def sh(ctx):
        s = S(ctx, tr); w = s.wh(); x, y = [(ctx.S[:, i] / w[:, i] - 0.5) * 2 for i in (0, 1)]; r = np.hypot(x, y); g = smoothstep(0.93, 0.80, r); up = s.z - np.float32(np.mean(s.z)); q = np.max(np.abs(s.y - np.mean(s.y))) + 1e-6; h, v = (s.y - np.mean(s.y)) / q, up / q
        ink = (((np.abs(h) < 0.018) & (np.abs(v) > 0.07)) | ((np.abs(v) < 0.018) & (np.abs(h) > 0.07)) | ((np.abs(h) < 0.10) & (np.abs((v + 0.6) % 0.2 - 0.1) < 0.014) & (v < 0))) & (r < 0.80)
        col = mix(np.tile(c_(0.02, 0.022, 0.024), (s.n, 1)), c_(0.40, 0.46, 0.47) * (0.88 + 0.18 * v)[:, None], g); return dict(color=np.where(ink[:, None], c_(0.02, 0.02, 0.02), col).astype(np.float32), rough=np.full(s.n, 0.12, np.float32), metal=np.zeros(s.n, np.float32), height=np.zeros(s.n, np.float32))
    return sh


def vial(tr):
    """spirit level: yellow-green liquid with a pale bubble in the middle of its length"""
    def sh(ctx):
        s = S(ctx, tr); w = s.wh(); v = (ctx.S[:, 1] - w[:, 1] / 2); b = np.abs(v) < 0.22; line = np.abs(np.abs(v) - 0.32) < 0.03
        return dict(color=np.where(line[:, None], c_(0.03, 0.03, 0.03), np.where(b[:, None], c_(0.78, 0.82, 0.55), c_(0.42, 0.50, 0.12))).astype(np.float32), rough=np.full(s.n, 0.10, np.float32), metal=np.zeros(s.n, np.float32), height=np.zeros(s.n, np.float32))
    return sh


def laid(tr, base=c_(0.50, 0.42, 0.29), pitch=1.1):
    """three-strand rope on a pipe chart (u round it, v along it): strands, their yarns, greasy grip"""
    def sh(ctx):
        s = S(ctx, tr); w = s.wh(); q = 3 * ctx.S[:, 0] / w[:, 0] + ctx.S[:, 1] / pitch; h = np.abs(np.sin(np.pi * q)); y = np.sin(2 * np.pi * (6 * ctx.S[:, 0] / w[:, 0] - 3 * ctx.S[:, 1] / pitch)); t = ctx.S[:, 1] / w[:, 1]; grip = np.clip(1 - ((t - 0.5) / 0.24) ** 2, 0, 1) * (w[:, 1] > 6)
        col = base * (0.94 + 0.16 * s.lo + 0.12 * s.mid + 0.07 * y)[:, None] * (0.42 + 0.62 * h ** 0.6)[:, None]; col = mix(col, col * c_(0.62, 0.56, 0.50), grip * (0.7 + 0.3 * s.hi))
        return finish(s, col, 0.95 - 0.10 * grip, np.zeros(s.n, np.float32), 0.10 * h ** 0.5 + 0.012 * y, 0.5)
    return sh


def shellcase(tr, base=c_(0.74, 0.60, 0.35), tarn=c_(0.43, 0.34, 0.20)):
    """drawn brass gun case: like alloy, with the stamp ring in the base of an fx 'stamp' part"""
    al = alloy(tr, base, tarn, 0.30); im = [None]
    def sh(ctx):
        o = al(ctx); w = np.array([[c['w'], c['h']] for c in ctx.chart_info], np.float32)[ctx.chart]; f = np.array([(c.get('fx') or (None,))[0] == 'stamp' for c in ctx.chart_info])[ctx.chart] & (np.abs(w[:, 0] - w[:, 1]) < 1e-4)
        if f.any():
            x, y = [(ctx.S[f, i] / w[f, i] - 0.5) * w[f, i] for i in (0, 1)]; r = np.hypot(x, y); a = (np.degrees(np.arctan2(y, x)) + 90) % 360 / 360
            if im[0] is None: im[0] = stencil(dict(u=(9.8, 0, 0), v=(0, 0.5, 0), hs=(0.34,), lines=['105MM M14   LOT AMC 68-12   105MM HOW']), bridge=False)
            H, W = im[0].shape; b = (r - 1.30) / 0.5; k = (b > 0) & (b < 1); v = np.zeros(len(r), np.float32); v[k] = im[0][((1 - b[k]) * (H - 1)).astype(int), (a[k] * (W - 1)).astype(int)]
            v = np.maximum(v, smoothstep(0.05, 0.02, np.abs(r - 0.62)) * 0.7); o['color'][f] *= (1 - 0.62 * v)[:, None]; o['height'][f] -= 0.03 * v; o['rough'][f] += 0.2 * v
        return o
    return sh


def marked(base, st):
    """any material with this model's stencils on top"""
    def sh(ctx):
        o = base(ctx)
        for q in st:
            u, v = np.asarray(q['u'], float), np.asarray(q['v'], float); d = ctx.P - q['o']; n = np.cross(u, v); n /= np.linalg.norm(n); a, b = d @ u / (u @ u), d @ v / (v @ v)
            k = (np.abs(d @ n) < q.get('t', 0.8)) & (ctx.N @ n > 0.6) & (a > 0) & (a < 1) & (b > 0) & (b < 1)
            if k.any(): H, W = q['img'].shape; o['color'][k] = mix(o['color'][k], np.asarray(q['color'], np.float32), 0.85 * q['img'][((1 - b[k]) * (H - 1)).astype(int), (a[k] * (W - 1)).astype(int)])
        return o
    return sh


def stencil(q, bridge=True, px=40):
    """stencil mask of a dict with u, v (box in units), lines and hs (letter heights in units): true proportions, centred lines, squeezed only when a line is
    too wide, each closed letter cut by its bridge, edge soft over about 0.05 u"""
    import mv_geo as MG
    from PIL import ImageFilter
    ln = lambda a: float(np.linalg.norm(np.asarray(a, float))); W, H = int(ln(q['u']) * px), int(ln(q['v']) * px); out = np.zeros((H, W), np.float32); hs = list(q['hs']); gap = (H - sum(hs) * px) / (len(hs) + 1); y = gap; F = ['DejaVuSansCondensed-Bold.ttf', 'arialbd.ttf', 'DejaVuSans-Bold.ttf']
    for t, h in zip(q['lines'], hs):
        f = MG.font(F, 200); bb = f.getbbox('H'); f = MG.font(F, max(8, int(200 * h * px / (bb[3] - bb[1])))); bb = f.getbbox('H'); hp = bb[3] - bb[1]; tr_ = int(hp * 0.09); adv = [f.getlength(c) + tr_ for c in t]; im = Image.new('L', (int(sum(adv)) + 4, int(hp * 1.5)), 0); d = ImageDraw.Draw(im); x = 0
        for c, a in zip(t, adv):
            d.text((x, hp * 0.12 - bb[1]), c, fill=255, font=f)
            if bridge and c in '04689ABDOPQR\u0410\u0411\u0412\u0414\u041e\u0420\u0424': m = x + (a - tr_) * (0.5 if c in '0689OQ8A\u0410\u041e\u0424\u0414' else 0.60 if c == '4' else 0.45); w = max(1, hp * 0.05); d.rectangle((m - w, 0, m + w, im.size[1]), fill=0)
            x += a
        if im.size[0] > W * 0.98: im = im.resize((int(W * 0.98), im.size[1]), Image.LANCZOS)
        a = np.asarray(im, np.float32) / 255; x0 = (W - a.shape[1]) // 2; y0 = int(y - hp * 0.12); r0 = max(0, -y0); r1 = min(a.shape[0], H - y0); out[y0 + r0:y0 + r1, x0:x0 + a.shape[1]] = np.maximum(out[y0 + r0:y0 + r1, x0:x0 + a.shape[1]], a[r0:r1]); y += h * px + gap
    return np.asarray(Image.fromarray((out * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(px * 0.045)), np.float32) / 255


def text(lines, w=256, h=64, size=None):
    """stencil image (0..1 alpha) of our own generic markings"""
    import mv_geo as MG
    im = MG.text_img(lines, w * 2, h * 2, fonts=['DejaVuSansCondensed-Bold.ttf', 'arialbd.ttf', 'DejaVuSans-Bold.ttf'], rough=False, size=size and size * 2)[..., 3]
    for x in range(0, w * 2, 26): im[:, x:x + 2] *= 0.15          # stencil bridges
    return im


OD = c_(0.300, 0.292, 0.200); SOV = c_(0.255, 0.300, 0.215)


def shaders(m, stencils=(), od=None, od2=None):
    OD_ = OD if od is None else np.asarray(od, np.float32); SOV_ = SOV if od2 is None else np.asarray(od2, np.float32)
    pts = G.edge_points(m); tr = [cKDTree(p) if len(p) else None for p in pts]
    st = [dict(q, **{k: np.asarray(q[k], float) for k in 'ouv'}) for q in stencils]
    return {'park': park(tr), 'blue': park(tr, c_(0.165, 0.17, 0.18), 0.12, 0.7), 'steel': bare(tr), 'od': paint(tr, OD_, st=st), 'sov': paint(tr, SOV_, c_(0.27, 0.195, 0.145), st=st), 'brass': alloy(tr, c_(0.78, 0.64, 0.38), c_(0.43, 0.34, 0.20)),
            'copper': alloy(tr, c_(0.63, 0.45, 0.34), c_(0.36, 0.245, 0.185)), 'lacq': park(tr, c_(0.26, 0.255, 0.16), 0.12, 0.35), 'black': plain(tr, c_(0.060, 0.060, 0.058), 0.58, 0.006, 6.0), 'bakelite': plain(tr, c_(0.155, 0.072, 0.045), 0.42, 0.004),
            'rubber': plain(tr, c_(0.070, 0.068, 0.064), 0.86, 0.012, 3.0, 0.9), 'grip': wood(tr, c_(0.35, 0.235, 0.15), c_(0.20, 0.125, 0.08), c_(0.27, 0.20, 0.14), weather=0.25, gloss=0.5), 'pine': wood(tr, c_(0.47, 0.375, 0.26), c_(0.27, 0.20, 0.135), c_(0.42, 0.385, 0.33), weather=0.55, st=st), 'crate': wood(tr, c_(0.47, 0.375, 0.26), c_(0.25, 0.19, 0.13), c_(0.42, 0.385, 0.33), 0.5, st=st, coat=c_(0.275, 0.275, 0.185)),
            'canvas': canvas(tr, c_(0.34, 0.34, 0.235)), 'rope': canvas(tr, c_(0.50, 0.42, 0.29), 5.0), 'fibre': plain(tr, c_(0.135, 0.115, 0.085), 0.72, 0.008, 5.0, 0.6, c_(0.33, 0.26, 0.17)), 'tape': plain(tr, c_(0.62, 0.53, 0.26), 0.6, 0.004), 'yellow': plain(tr, c_(0.70, 0.55, 0.12), 0.55, 0.003),
            'red': paint(tr, c_(0.52, 0.10, 0.075), st=st), 'white': paint(tr, c_(0.72, 0.71, 0.66), st=st), 'round': paint(tr, c_(0.315, 0.345, 0.275), c_(0.27, 0.195, 0.145), st=st), 'dial': dial(tr),
            'jacket': alloy(tr, c_(0.40, 0.315, 0.235), c_(0.25, 0.19, 0.145), 0.42),
            'parkm': marks(park(tr), st, 0.5), 'bluem': marks(park(tr, c_(0.165, 0.17, 0.18), 0.12, 0.7), st, 0.35), 'polym': marks(polym(tr), st), 'bag': bag(tr, c_(0.335, 0.335, 0.225), st),
            'void': void(tr), 'glass': glass(tr), 'plate': marks(plate(tr, blank=any(q.get('eng') for q in st)), st),
            'alu': paint(tr, OD_, c_(0.355, 0.365, 0.215), st=st), 'pit': pit(tr), 'thread': thread(tr),          # alu: olive over yellow-green zinc chromate on aluminium (no rust: use rust=0)
            'scale': scale_(tr), 'vial': vial(tr), 'rope3': laid(tr), 'case': shellcase(tr), 'band': alloy(tr, c_(0.70, 0.49, 0.34), c_(0.47, 0.32, 0.22), 0.30), 'cap': paint(tr, OD_ * 0.92, st=()),
            'lens': lens(tr), 'seal': plain(tr, c_(0.30, 0.31, 0.27), 0.38, 0.002), 'mgrey': paint(tr, c_(0.44, 0.49, 0.50), st=st), 'guard': polym(tr, OD_ * 0.80 + 0.012), 'redwood': wood(tr, c_(0.345, 0.222, 0.138), c_(0.155, 0.092, 0.058), c_(0.31, 0.225, 0.155), weather=0.16, gloss=0.42), 'sling': canvas(tr, c_(0.36, 0.345, 0.235), 5.0),
            'tube': marked(plain(tr, c_(0.135, 0.115, 0.085), 0.72, 0.008, 5.0, 0.6, c_(0.33, 0.26, 0.17)), st)}
