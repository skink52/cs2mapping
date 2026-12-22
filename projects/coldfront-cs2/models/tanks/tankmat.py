"""Materials and texture bake of the two tanks: paint (West bronze green, East Soviet-type green) with chips, streaks, dust and mud from the ground up,
oil at the grilles, winter wash, battle damage and burnt metal as skins of one bake; rubber, track steel, canvas, wood, glass; the one-link belt
texture with its 8 phases and the blur. Everything is computed per texel from noise, real distances to edges and hollows, and sky visibility.

    maps = bake_atlas(mesh, side, size=2048, skins=('green', 'winter'), ao_tris=..., stencils=..., hits=...)    -> {skin: {color, rough, metal, normal, ao}}
    belt_maps('w')   -> maps of one link;   phases(maps) -> 8 rolled sets and the blur

Atlas plan (MODEL_SPEC: 2 x 2048 + tracks, 3 materials a tank): atlas a = hull with the running gear (wheels are part of the track models but use a),
atlas b = turret, barrel and roof gun, belt = 1024 x 256, one link. The wreck has its own 2048.
Part parameters (`with k.use(...)`): wear 0..3 edge polish and chips, rust, dust, mud = height in u to which mud reaches (0 none), oil 0..1, cast 0..1 rough
casting, heat 0..1, polish 0..1 bare metal on edges (sprocket teeth), scuff 0..1 boots and hands, td = texel share.
Colours sRGB 0..1, heights in units, normals OpenGL (+Y up the image). numpy + scipy, noise and occlusion on the GPU (tankgl). AI-generated (Claude) for skink52.
"""
import time
import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree
import tankkit as K
import hardkit as H
import tankgl as GL
from tankgl import fbm, ridged
import bake as B
from noise import hash01, smoothstep


def c_(*v): return np.array(v, np.float32)


def mix(a, b, t):
    t = np.asarray(t, np.float32); return a + (b - a) * (t[:, None] if t.ndim == 1 else t)


GREEN = {'w': c_(0.252, 0.282, 0.212), 'e': c_(0.326, 0.358, 0.250)}          # bronze green (RAL 6031 class, estimate by eye) and the lighter, yellower Soviet protective green
PRIMER = {'w': c_(0.36, 0.30, 0.24), 'e': c_(0.33, 0.185, 0.13)}
STEEL = c_(0.56, 0.55, 0.53); RUST_D = c_(0.205, 0.125, 0.080); RUST_L = c_(0.42, 0.255, 0.135)
DUST = c_(0.47, 0.42, 0.335); MUD = c_(0.345, 0.290, 0.215); MUD_W = c_(0.185, 0.150, 0.110); WASH = c_(0.80, 0.80, 0.77); SOOT = c_(0.045, 0.042, 0.040)


class TS:
    """what every material may ask of its texels"""
    def __init__(s, ctx, tr, side):
        s.c, s.side, s.n = ctx, side, ctx.n; s.P, s.N, s.S = ctx.P.astype(np.float32), ctx.N.astype(np.float32), ctx.S.astype(np.float32); s.x, s.y, s.z = s.P.T
        s.ao = ctx.ao; s.up = np.clip(s.N[:, 2], 0, 1)
        q = lambda t: np.minimum(t.query(ctx.P, distance_upper_bound=4.0, workers=2)[0], 9).astype(np.float32) if t is not None else np.full(ctx.n, 9, np.float32)
        s.ed, s.cv = q(tr[0]), q(tr[1]); s.lo, s.mid, s.hi, s.fine = s.f(0.022, 3, 401), s.f(0.11, 3, 402), s.f(0.55, 2, 403), s.f(2.1, 1, 404)
        s.run = fbm(s.x * 0.55, s.y * 0.55, s.z * 0.035, 3, seed=405)             # tall narrow streaks

    def f(s, k, o, seed): return fbm(s.x * k, s.y * k, s.z * k, o, seed=seed)
    def p(s, key, d=0.0): return np.array([q.get(key, d) for q in s.c.parts], np.float32)[s.c.part]
    def wh(s): return np.array([[c['w'], c['h']] for c in s.c.chart_info], np.float32)[s.c.chart]
    def tone(s, seed=1): return (hash01(s.c.chart, seed) - 0.5).astype(np.float32) * 2          # one number per chart, -1..1


# ---------------------------------------------------------------- materials: raw surfaces before the weather. paint = share of the texel that still is paint
def raw(col, rough, metal, h=None, paint=0.0, **kw):
    n = len(col); a = lambda v: np.broadcast_to(np.asarray(v, np.float32), (n,)).copy()
    return dict(color=np.asarray(col, np.float32).copy(), rough=a(rough), metal=a(metal), height=a(0.0 if h is None else h), paint=a(paint), **kw)


def rusty(s, amount): return mix(RUST_D * (1 + 0.25 * s.hi)[:, None], RUST_L, np.clip(0.42 + 0.9 * s.hi + 0.3 * s.mid, 0, 1)), np.clip(amount, 0, 1)


def paint(s, base=None, ripple=False, gloss=0.0):
    base = GREEN[s.side] if base is None else base; w = s.p('wear', 1.0); ru = s.p('rust', 0.5); cast = s.p('cast'); scuff = s.p('scuff')
    col = base * (1 + 0.035 * s.tone() + 0.10 * s.lo + 0.07 * s.mid + 0.035 * s.hi + 0.02 * s.fine)[:, None]
    fade = np.clip(0.55 * s.up + 0.8 * smoothstep(-0.15, 0.45, s.lo), 0, 1); col = mix(col, col * 1.10 + c_(0.030, 0.030, 0.022), fade * 0.7)
    rough = 0.60 - gloss + 0.08 * s.lo + 0.06 * s.mid + 0.03 * s.fine; h = 0.010 * s.f(1.6, 2, 410) + 0.10 * cast * (s.f(1.05, 3, 411) + 0.5 * s.f(0.30, 2, 412))
    if ripple:
        v = s.S[:, 1] / 0.62; u = np.abs(s.S[:, 0] / s.wh()[:, 0] - 0.5) * 2; r = np.abs(np.sin(np.pi * (v + 0.35 * u * u + 0.25 * s.mid)))
        h = h + 0.14 * r * (1 - 0.6 * u); col = col * (0.80 + 0.22 * r)[:, None]
    # chips: along edges where things rub, in patches, primer ring round bare steel
    pat = smoothstep(-0.10, 0.30, s.f(0.075, 3, 413) + 0.25 * s.mid + 0.18 * (w - 1)); q = s.ed + 0.55 * s.hi + 0.40 * s.mid
    edge = np.clip(w, 0, 3) * smoothstep(0.62, 0.22, q + 0.22 - 0.10 * w) * pat
    kn = smoothstep(0.40, 0.47, s.f(0.42, 3, 414) + 0.12 * s.fine + 0.04 * w) * smoothstep(0.16, 0.40, s.f(0.05, 3, 415)) * np.clip(w, 0, 2) * 0.8
    sc = scuff * smoothstep(0.05, 0.5, s.f(0.30, 3, 416) + 0.35 * s.hi) * 0.55
    chip = np.clip(np.maximum(np.maximum(edge, kn), sc) * smoothstep(0.25, 0.6, s.ao), 0, 1); core = smoothstep(0.50, 0.92, chip); pol = np.clip(s.p('polish'), 0, 1)
    col = mix(col, PRIMER[s.side] * (1 + 0.15 * s.hi)[:, None], smoothstep(0.12, 0.45, chip) * 0.75)
    rc, ra = rusty(s, ru * 1.2 * smoothstep(-0.3, 0.3, s.mid + 0.6 * s.hi) * (1 - pol)); col = mix(col, mix(np.tile(STEEL * 0.80, (s.n, 1)), rc, ra), core)
    rough += (0.42 + 0.4 * ra - rough) * core; metal = core * (0.9 - 0.8 * ra); h -= 0.03 * smoothstep(0.2, 0.6, chip)
    scr = smoothstep(0.945, 0.975, ridged(s.x * 0.10 + s.z * 0.06, s.y * 0.22, s.z * 0.25 - s.x * 0.04, 2, seed=417)) * smoothstep(0.05, 0.3, s.lo) * np.clip(w, 0,
        2) * 0.55
    col = mix(col, col * 1.28 + 0.05, scr)
    we = ru * (smoothstep(0.9, 0.1, s.cv + 0.4 * s.mid) * smoothstep(0.0, 0.45, s.f(0.09, 3, 418) + 0.3 * s.hi) * 0.45 + smoothstep(0.22, 0.55, s.run) * smoothstep(3.5,
        0.4, s.ed) * (1 - s.up) * 0.30)
    col = mix(col, RUST_L * 0.62, np.clip(we, 0, 0.55) * (1 - core))
    return raw(col, rough, metal, h, 1 - core)


def dark(s, base=c_(0.150, 0.150, 0.146), metal0=0.55):
    """parkerised steel: gun, tools, brackets"""
    w = s.p('wear', 1.0); col = base * (1 + 0.15 * s.lo + 0.12 * s.mid + 0.06 * s.fine)[:, None]; rough = 0.50 + 0.08 * s.mid; metal = np.full(s.n, metal0, np.float32)
    e = np.clip(w * smoothstep(0.42, 0.08, s.ed + 0.3 * s.hi + 0.2 * s.mid) * smoothstep(-0.2, 0.3, s.mid + 0.3 * s.hi), 0, 0.85)
    col = mix(col, STEEL * 0.85, e); rough += (0.34 - rough) * e; metal += (0.95 - metal) * e
    rc, ra = rusty(s, s.p('rust', 0.35) * smoothstep(0.10, 0.5, s.f(0.22, 3, 420) + 0.3 * s.hi) * 0.9)
    return raw(mix(col, rc, ra), rough + (0.88 - rough) * ra, metal * (1 - ra), 0.010 * s.fine, 0)


def steel(s):
    # most bolts were painted over
    rc, ra = rusty(s, s.p('rust', 0.4) * smoothstep(0.0, 0.5, s.f(0.3, 3, 421) + 0.4 * s.hi))
    col = mix(np.tile(STEEL * 0.72, (s.n, 1)) * (1 + 0.1 * s.lo[:, None]), GREEN[s.side] * 0.9, smoothstep(-0.3, 0.1, s.tone(3)) * 0.8)
    pt = smoothstep(-0.3, 0.1, s.tone(3)); return raw(mix(col, rc, ra), 0.45 + 0.4 * ra, (0.9 - 0.85 * pt) * (1 - ra), 0.006 * s.fine, pt)


def track(s):
    """manganese steel: brown-black, polished where it runs"""
    col = c_(0.185, 0.158, 0.132) * (1 + 0.18 * s.lo + 0.2 * s.mid + 0.1 * s.fine)[:, None]; rc, ra = rusty(s, 0.55 * smoothstep(-0.1, 0.4, s.mid + 0.4 * s.hi))
    col = mix(col, rc, ra); e = np.clip((0.5 + s.p('polish')) * smoothstep(0.9, 0.15, s.ed + 0.35 * s.hi), 0, 0.92)
    return raw(mix(col, STEEL * 0.92, e), 0.70 + (0.30 - 0.70) * e, 0.35 + 0.6 * e, 0.03 * s.hi + 0.015 * s.fine, 0)


def rubber(s):
    col = c_(0.082, 0.080, 0.076) * (1 + 0.2 * s.lo + 0.2 * s.mid)[:, None]; cr = smoothstep(0.93, 0.97, ridged(s.x * 0.35, s.y * 0.35, s.z * 0.35, 2, seed=430))
    chunk = smoothstep(0.32, 0.40, s.f(0.30, 3, 431)) * smoothstep(1.6, 0.4, s.ed)
    return raw(mix(col, col * 0.4, cr * 0.7), 0.88 + 0.05 * s.mid, 0, -0.05 * cr - 0.12 * chunk + 0.01 * s.fine, 0)


def skirt(s):
    """rubber sheet with a coat of paint that flakes off where it flexes"""
    o = paint(s); q = np.clip(smoothstep(0.12, 0.42, s.f(0.10, 3, 432) + 0.35 * s.hi + 0.25 * smoothstep(3.0, 0.4, s.ed)), 0, 1) * 0.55; r = c_(0.105, 0.102, 0.096) * (1 + 0.2 * s.mid)[:, None]
    o['color'] = mix(o['color'], r, q); o['rough'] += (0.85 - o['rough']) * q; o['metal'] *= 0.12; o['height'] += 0.05 * s.f(0.12, 2, 433) - 0.012 * q; o['paint'] *= 1 - q; return o


def canvas(s, base=None):
    base = base if base is not None else (c_(0.300, 0.300, 0.205) if s.side == 'w' else c_(0.350, 0.320, 0.225)); f = s.f(0.16, 4, 440)
    wv = 0.5 + 0.5 * np.sin(s.S[:, 0] * 9) * np.sin(s.S[:, 1] * 9)
    col = base * (1 + 0.12 * s.lo + 0.16 * f + 0.05 * wv)[:, None]
    return raw(mix(mix(col, base * 0.5, smoothstep(0.05, 0.5, s.f(0.07, 3, 441)) * 0.6), base * 1.35, smoothstep(0.8, 0.1, s.ed + 0.4 * s.hi) * 0.45), 0.93, 0,
        0.22 * f + 0.02 * wv, 0)


def strap(s): return raw(c_(0.20, 0.14, 0.09) * (1 + 0.2 * s.mid + 0.1 * s.fine)[:, None], 0.72, 0, 0.02 * s.fine, 0)


def wood(s, base=c_(0.43, 0.335, 0.225)):
    """grain along the longer side of its chart"""
    w = s.wh(); along = w[:, 1] >= w[:, 0]; a = np.where(along, s.S[:, 1], s.S[:, 0]); b = np.where(along, s.S[:, 0], s.S[:, 1])
    g = fbm(a * 0.06, b * 1.5, s.tone(5) * 9, 4, seed=450); col = base * (1 + 0.32 * g + 0.10 * s.lo)[:, None]
    return raw(mix(mix(col, c_(0.40, 0.375, 0.33), 0.35 + 0.3 * s.lo), base * 0.35, smoothstep(0.90, 0.97, ridged(a * 0.02, b * 0.7, s.tone(5) * 7, 2, seed=451)) * 0.8), 0.85, 0, 0.05 * g, 0)


def bark(s): g = ridged(s.x * 0.16, s.y * 0.06, s.z * 0.16, 3, seed=452); return raw(c_(0.235, 0.185, 0.14) * (0.55 + 0.75 * g)[:, None], 0.95, 0, 0.45 * g, 0)          # unditching log


def cable(s):
    w = s.wh(); q = 6 * s.S[:, 0] / w[:, 0] + s.S[:, 1] / 2.6; h = np.abs(np.sin(np.pi * q)); rc, ra = rusty(s, 0.5 + 0.5 * s.mid)
    return raw(mix(c_(0.33, 0.32, 0.30) * (0.35 + 0.7 * h)[:, None], rc * (0.4 + 0.6 * h)[:, None], ra * 0.7), 0.5, 0.75 * (1 - ra), 0.13 * h, 0)


def pit(s): return raw(np.tile(c_(0.020, 0.019, 0.018), (s.n, 1)), 0.95, 0, None, 0, keep=1)
def void(s): return pit(s)


def inner(s):
    """inside of a turret or hull: off-white paint, dirty"""
    o = paint(s, c_(0.62, 0.62, 0.55)); o['paint'][:] = 0; o['color'] *= (0.35 + 0.65 * s.ao)[:, None]; return o


def glass(s): d = smoothstep(0.0, 0.5, s.mid + 0.4 * s.hi) * 0.35; return raw(mix(np.tile(c_(0.035, 0.050, 0.055), (s.n, 1)), DUST, d * 0.4), 0.08 + 0.4 * d, 0.0, None, 0, keep=1)


def lens(s):
    w = s.wh(); u = np.abs((s.S[:, 0] / w[:, 0] * 7) % 1 - 0.5) * 2; return raw(c_(0.50, 0.52, 0.52) * (0.55 + 0.45 * u)[:, None], 0.12 + 0.1 * u, 0.55, 0.05 * u, 0, keep=1)


def red(s): return raw(np.tile(c_(0.34, 0.035, 0.03), (s.n, 1)), 0.20, 0, 0.03 * np.sin(s.S[:, 1] * 12), 0, keep=1)
def amber(s): return raw(np.tile(c_(0.55, 0.26, 0.04), (s.n, 1)), 0.20, 0, 0.03 * np.sin(s.S[:, 1] * 12), 0, keep=1)


def sleeve(s):
    """thermal sleeve: thin sheet, a shade off the hull's green, softly buckled"""
    o = paint(s, GREEN[s.side] * c_(0.90, 0.92, 0.93)); o['height'] += 0.10 * s.f(0.16, 2, 460); return o


def exhaust(s):
    """burnt-out sheet steel round an exhaust: rust, heat colours, soot towards the opening (part parameter heat)"""
    rc, ra = rusty(s, 0.9 * np.ones(s.n, np.float32)); col = mix(rc, c_(0.23, 0.20, 0.20), smoothstep(-0.2, 0.4, s.lo + 0.4 * s.mid) * 0.7)
    return raw(mix(col, SOOT, np.clip(s.p('heat', 0.6) * smoothstep(0.75, 0.2, s.ao + 0.2 * s.mid), 0, 0.95)), 0.82, 0.25, 0.03 * s.hi, 0)


MATS = dict(paint=paint, weld=lambda s: paint(s, ripple=True), dark=dark, steel=steel, track=track, rubber=rubber,
            skirt=skirt, canvas=canvas, strap=strap, wood=wood, bark=bark, cable=cable, pit=pit, void=void, inner=inner, glass=glass, lens=lens,
            red=red, amber=amber, sleeve=sleeve, exhaust=exhaust)


# ---------------------------------------------------------------- skins and weather
def winter(o, s):
    """lime wash slapped on with brooms: thick in the middle of plates, rubbed through on edges, hatches and climbing points, washed off by rain"""
    st = fbm(s.x * 0.16, s.y * 0.16 + s.x * 0.02, s.z * 0.05, 3, seed=470); br = fbm(s.x * 1.1, s.y * 0.14, s.z * 0.18, 2, seed=471)
    cov = smoothstep(-0.34, 0.06, s.f(0.05, 4, 472) + 0.30 * st + 0.20 * br + 0.10 * s.hi - 0.55 * smoothstep(1.7, 0.1, s.ed + 0.5 * s.mid) * np.clip(s.p('wear', 1.0), 0,
        1.6) - 0.35 * s.p('scuff') - 0.25 * smoothstep(0.7, 0.3, s.ao) - 0.10 * smoothstep(0.15, 0.5, s.run) * (1 - s.up))
    cov = np.clip(cov * (0.80 + 0.18 * br), 0, 0.95) * o['paint']; o['color'] = mix(o['color'], WASH * (1 + 0.03 * s.lo + 0.03 * br)[:, None], cov)
    o['rough'] += (0.86 - o['rough']) * cov; o['height'] += 0.018 * cov * (1 + br); return o


def damaged(o, s, hits):
    """hits = [(point, radius)]: bright gouge, torn paint, soot fan; everywhere: more scratches and a film of soot"""
    so = 0.34 * smoothstep(0.0, 0.5, s.lo + 0.3 * s.mid) * np.ones(s.n, np.float32)
    for p, r in hits:
        d = s.P - np.asarray(p, np.float32); q = np.linalg.norm(d, axis=1) / r; near = q < 5
        if not near.any(): continue
        a = np.arctan2(d[:, 2], d[:, 0] + 0.7 * d[:, 1]); ray = fbm(np.cos(a) * 3.5, np.sin(a) * 3.5, q * 0.4, 3, seed=480)
        g = smoothstep(1.0, 0.7, q + 0.25 * s.mid + 0.15 * s.hi); t = smoothstep(1.9, 1.0, q + 0.5 * ray + 0.3 * s.hi)
        so = np.maximum(so, 0.92 * smoothstep(4.2, 0.8, q + 1.5 * ray + 0.4 * s.mid)); o['color'] = mix(o['color'], RUST_D * 1.1, t * 0.8)
        o['color'] = mix(o['color'], STEEL * 0.82, g); o['metal'] = np.maximum(o['metal'] * (1 - t * 0.5), g * 0.9); o['rough'] += (0.40 - o['rough']) * g
        o['height'] -= 0.9 * r * 0.12 * np.exp(-(q * 1.5) ** 2) * (1 + 0.4 * s.mid); o['paint'] *= 1 - np.maximum(t, g); so = so * (1 - 0.7 * g)
    if 'keep' not in o: o['color'] = mix(o['color'], SOOT * 1.4, np.clip(so, 0, 0.93)); o['rough'] += (0.90 - o['rough']) * so; o['metal'] *= 1 - 0.8 * so
    return o


def burnt(o, s):
    """burnt out: paint gone to grey ash and rust, black above openings, blue-brown heat tints, bare dull steel"""
    a = s.f(0.045, 4, 490); b = s.f(0.17, 3, 491); rc, _ = rusty(s, np.ones(s.n, np.float32))
    col = mix(mix(c_(0.30, 0.27, 0.25) * (1 + 0.2 * b)[:, None], rc, smoothstep(-0.30, 0.20, a + 0.4 * b)), c_(0.46, 0.44, 0.41), smoothstep(0.12, 0.45,
        s.f(0.07, 3, 492) + 0.3 * s.hi) * 0.55)
    left = smoothstep(0.18, 0.40, s.f(0.03, 3, 493) - 0.004 * (s.z - 30) + 0.2 * s.hi) * o['paint']; col = mix(col, o['color'] * 0.75, left)
    so = smoothstep(-0.12, 0.30, s.f(0.035, 3, 494) + 0.25 * s.mid + 0.5 * smoothstep(0.75, 0.35, s.ao) + 0.10 * s.up)
    o['color'] = mix(col, SOOT, so * 0.88); o['rough'] = 0.86 + 0.06 * b; o['metal'] = np.clip(0.25 * (1 - so) * (1 - left), 0, 1)
    o['height'] = o['height'] + 0.05 * b + 0.03 * s.fine; o['paint'] = left; o['burnt'] = 1; return o


def dots(o, s):
    """printed bolt heads (tankkit.printed): dome, dirt ring, worn top"""
    for i, q in enumerate(s.c.parts):
        if not q.get('dots'): continue
        I = np.flatnonzero(s.c.part == i)
        if not len(I): continue
        r = q.get('dot_r', 0.6); d = cKDTree(np.array(q['dots'])).query(s.c.P[I], distance_upper_bound=r * 3, workers=2)[0]; d = np.minimum(d / r, 9).astype(np.float32)
        top = smoothstep(1.05, 0.80, d); rg = smoothstep(1.7, 1.15, d) * (1 - top)
        o['height'][I] += 0.40 * r * top
        o['color'][I] = mix(o['color'][I] * (1 - 0.45 * rg)[:, None], STEEL * 0.72, top * smoothstep(0.0, 0.35, s.mid[I] + 0.5 * s.hi[I]) * 0.7)
        s.ed[I] = np.minimum(s.ed[I], np.abs(d - 0.9) * r + 0.2); s.cv[I] = np.minimum(s.cv[I], np.abs(d - 1.2) * r + 0.1)
    return o


def weather(o, s, lo_z=0.0):
    """dust, oil, mud, grime in this order, on top of every skin"""
    ao = np.clip(s.ao, 0, 1); col, rough, metal, h = o['color'], o['rough'], o['metal'], o['height']
    k = s.p('dust', 1.0) * (0.35 if 'keep' in o else 1.0) * (0.5 if 'burnt' in o else 1.0); z = np.maximum(s.z - lo_z, 0)
    oil = s.p('oil')
    if (oil > 0).any():
        q = np.clip(oil * (smoothstep(2.4, 0.2, s.cv + 0.9 * s.mid) * 0.8 + smoothstep(0.05, 0.4, s.f(0.10, 3, 500) + 0.2 * s.hi) * 0.8), 0, 0.9)
        col = mix(col, col * 0.30 + c_(0.008, 0.006, 0.004), q); rough += (0.30 - rough) * q
    else: q = 0
    low = smoothstep(75, 12, z + 14 * s.lo + 8 * s.mid)
    d = np.clip(k * (smoothstep(1.5, 0.1, s.cv + 0.5 * s.mid) * 0.38 + s.up * smoothstep(-0.25, 0.5, s.lo + 0.4 * s.mid) * 0.42 + low * (0.20 + 0.45 * smoothstep(-0.2, 0.4,
        s.mid + 0.3 * s.hi))) * (1 - 0.8 * np.asarray(q)), 0, 0.78)
    col = mix(col, DUST * (0.92 + 0.12 * s.mid + 0.10 * s.hi)[:, None], d); rough += (0.92 - rough) * d; metal *= 1 - d; g = smoothstep(0.70, 0.25, ao) * 0.55; col = col * (1 - g * 0.5)[:, None]
    top = s.p('mud')
    if (top > 0).any():
        t = np.maximum(top, 1e-3); sp = s.f(0.75, 3, 501)
        m = smoothstep(1.15, 0.45, z / t + 0.55 * s.f(0.045, 3, 502) + 0.40 * s.mid) + smoothstep(0.32, 0.42, sp) * smoothstep(2.4, 0.7, z / t + 0.3 * s.lo) * 0.85
        m = np.clip(m, 0, 1) * (top > 0) * (0.70 + 0.30 * smoothstep(-0.4, 0.3, s.hi)); wet = smoothstep(0.55, 0.0, z / t + 0.5 * s.mid) * 0.8
        col = mix(col, mix(MUD * (1 + 0.16 * s.hi + 0.12 * s.mid)[:, None], MUD_W, wet), m); rough = rough * (1 - m) + m * (0.94 - 0.42 * wet); metal *= 1 - m
        h = h * (1 - 0.6 * m) + m * (0.10 + 0.10 * s.mid + 0.05 * s.hi)
    return dict(color=np.clip(col * (0.70 + 0.30 * ao)[:, None], 0.008, 0.90), rough=np.clip(rough, 0.08, 1), metal=np.clip(metal, 0, 1), height=h)


def lay_stencils(o, s, st):
    for q in st:
        u, v, d = np.asarray(q['u'], float), np.asarray(q['v'], float), s.P - np.asarray(q['o'], float); n = np.cross(u, v); n /= np.linalg.norm(n)
        a, b = d @ u / (u @ u), d @ v / (v @ v); k = (np.abs(d @ n) < q.get('t', 1.5)) & (s.N @ n > 0.5) & (a > 0) & (a < 1) & (b > 0) & (b < 1)
        if not k.any(): continue
        im = q['img']; y, x = (1 - b[k]) * im.shape[0] - 0.5, a[k] * im.shape[1] - 0.5
        t = ndimage.map_coordinates(im, [y, x], order=1, mode='constant') * np.clip(0.98 + 0.55 * s.mid[k] + 0.35 * s.hi[k], 0, 1) * q.get('alpha', 0.92) * o['paint'][k]
        o['color'][k] = mix(o['color'][k], np.asarray(q['color'], np.float32), t)
    return o


def number(text, o, u, v, color=(0.85, 0.84, 0.78), bridge=True, **kw):
    """tactical number: box with its lower left corner at o, u along the line, v up (units); letters fill 0.8 of the height"""
    import hardmat
    h = float(np.linalg.norm(v)) * 0.8; return dict(o=o, u=u, v=v, img=hardmat.stencil(dict(u=u, v=v, lines=[text], hs=[h]), bridge=bridge, px=16), color=color, **kw)


# ---------------------------------------------------------------- atlas
def pack(charts, size, gut=3):
    """skyline packing with charts laid on their long side: (density px/u, rects [x, y, w, h, turned])"""
    area = sum(c['w'] * c['h'] for c in charts); d = np.sqrt(0.93 * size * size / max(area, 1e-6))
    while d > 0.05:
        dims = [(max(3, int(np.ceil(c['w'] * d))), max(3, int(np.ceil(c['h'] * d)))) for c in charts]; turn = [h > w for w, h in dims]
        q = [(max(a) + 2 * gut, min(a) + 2 * gut) for a in dims]; sky = [[0, 0, size]]; out = [None] * len(charts); ok = True
        for i in sorted(range(len(q)), key=lambda i: (-q[i][1], -q[i][0])):
            w, h = q[i]; best = None
            for j in range(len(sky)):
                x = sky[j][0]
                if x + w > size: break
                y, m, waste = 0, j, 0
                while m < len(sky) and sky[m][0] < x + w: y = max(y, sky[m][1]); m += 1
                if y + h <= size and (best is None or (y + h, x) < best[:2]): best = (y + h, x, j, m, y)
            if best is None: ok = False; break
            top, x, j, m, y = best; out[i] = (x + gut, y + gut, w - 2 * gut, h - 2 * gut, turn[i]); last = sky[m - 1]; new = [[x, top, w]]
            if last[0] + last[2] > x + w: new.append([x + w, last[1], last[0] + last[2] - x - w])
            sky[j:m] = new; k = 0
            while k + 1 < len(sky):
                if sky[k][1] == sky[k + 1][1]: sky[k][2] += sky[k + 1][2]; sky.pop(k + 1)
                else: k += 1
        if ok: return float(d), out
        d *= 0.985
    raise RuntimeError('pack failed')


def atlas_uv(m, rects, size):
    """per-vertex uv (v from the top of the image)"""
    vc = np.zeros(len(m.V), int); vc[m.F.ravel()] = np.repeat(m.FC, 3); r = np.array([q[:4] for q in rects], float)[vc]; t = np.array([q[4] for q in rects])[vc]
    a = np.where(t, m.T[:, 1], m.T[:, 0]); b = np.where(t, 1 - m.T[:, 0], m.T[:, 1]); return np.column_stack([r[:, 0] + a * r[:, 2], r[:, 1] + b * r[:, 3]]) / size


def join(meshes):
    """several LOD0 part meshes (already in the assembled frame) as one mesh with one chart list; ids stay apart"""
    m = K.geo.Mesh(); ids = []; rw = []; n = 0
    for q in meshes: m.add(q); ids.append(q.ID + n); rw.append(q.RW); n += int(q.ID.max()) + 1 if len(q.ID) else 0
    m.ID = np.concatenate(ids); m.RW = np.concatenate(rw); return m


def bake_atlas(m, side, size=2048, skins=('green',), ao_tris=None, ground=0.0, stencils=(), hits=(), verbose=True, normal_strength=1.0, rects=None, mud_z=0.0):
    """textures of a joined LOD0 mesh. ao_tris: (n, 3, 3) triangles that throw shade (default the mesh itself). Returns {skin: maps}, and maps['density'], maps['rects']"""
    t0 = time.time(); d, rects = rects or pack(m.charts, size); uv = atlas_uv(m, rects, size); face, bary = B.rasterise(m, uv, size); mask = face >= 0; fi = face[mask]
    b = bary[mask][..., None]; Fv = m.F[fi]; del face, bary
    P = (m.V[Fv] * b).sum(1).astype(np.float32); N = (m.N[Fv] * b).sum(1); N = (N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-9)).astype(np.float32)
    W = np.array([[c['w'], c['h']] for c in m.charts]); ch, pt = m.FC[fi], m.FP[fi]; Sx = ((m.T[Fv] * b).sum(1) * W[ch]).astype(np.float32); del b, Fv
    t1 = time.time(); ao = GL.ao(P, N, m.V[m.F] if ao_tris is None else ao_tris, ground) ** 0.75; pts = H.edge_points(m, 0.25)
    tr = [cKDTree(p) if len(p) else None for p in pts]; mats = np.array([c['mat'] for c in m.charts]); n = len(P)
    buf = {k: dict(color=np.zeros((n, 3), np.float32), rough=np.zeros(n, np.float32), metal=np.zeros(n, np.float32), height=np.zeros(n, np.float32)) for k in skins}; mt = mats[ch]
    for name in np.unique(mats):
        I = np.flatnonzero(mt == name); fn = MATS[name]
        for a in range(0, len(I), 700000):
            q = I[a:a + 700000]; s = TS(B.Ctx(P=P[q], N=N[q], S=Sx[q], part=pt[q], chart=ch[q], ao=ao[q], parts=m.parts, n=len(q), d=d, chart_info=m.charts), tr, side)
            base = lay_stencils(dots(fn(s), s), s, stencils) if name in ('paint', 'skirt', 'sleeve') else fn(s)
            for k in skins:
                o = {x: v.copy() if hasattr(v, 'copy') else v for x, v in base.items()}
                if 'winter' in k: o = winter(o, s)
                if 'dmg' in k or k == 'burnt': o = damaged(o, s, hits)
                if k == 'burnt': o = burnt(o, s)
                o = weather(o, s, mud_z)
                for x in buf[k]: buf[k][x][q] = o[x]
    _, (iy, ix) = ndimage.distance_transform_edt(~mask, return_indices=True); out = {}
    def img(v): im = np.zeros((size, size) + v.shape[1:], np.float32); im[mask] = v; return im[iy, ix]
    A = B_(img(ao));
    for k in skins:
        q = buf.pop(k); nm = B.height_to_normal(ndimage.gaussian_filter(img(q['height']), 0.55), d, normal_strength)
        out[k] = dict(color=B_(img(q['color'])), rough=B_(img(q['rough'])), metal=B_(img(q['metal'])), normal=B_(nm * 0.5 + 0.5), ao=A, density=d, rects=rects)
    if verbose:
        print('  atlas %d: %d charts, %.2f px/u, %.0f %% used, %d k texels; %.0f s (raster %.0f)' % (size, len(m.charts), d, 100 * mask.mean(), n // 1000, time.time() - t0,
            t1 - t0), flush=True)
    return out


def B_(a): return (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)


# ---------------------------------------------------------------- the belt: one link
def belt_maps(style='w', w=24.0, pitch=6.8, W=1024, Hh=256, thick=4.1):
    """maps of one link for tankkit.belt_mesh (columns tankkit.BELT). style w: double-pin link, two rubber pads, end connectors, one guide horn; e: single-pin
    cast steel link with two grousers across and open pin loops"""
    v = (np.arange(Hh) + 0.5) / Hh; col = np.zeros((Hh, W, 3), np.float32); rough = np.full((Hh, W), 0.8, np.float32); metal = np.zeros((Hh, W), np.float32)
    h = np.zeros((Hh, W), np.float32); alpha = np.ones((Hh, W), np.float32); ao = np.ones((Hh, W), np.float32)
    # > 0 inside, u
    def box(y, z, y0, z0, y1, z1, r=0.25):
        dx = np.maximum(np.maximum(y0 + r - y, y - y1 + r), 0); dz = np.maximum(np.maximum(z0 + r - z, z - z1 + r), 0)
        return r - np.hypot(dx, dz) + np.minimum(np.maximum(np.maximum(y0 + r - y, y - y1 + r), np.maximum(z0 + r - z, z - z1 + r)), 0) * -1
    s = lambda d, k=0.16: smoothstep(-k * 0.2, k, d)
    # noise that closes round the link
    def per(a, z, seed, o=3, k=1.0): t = 2 * np.pi * z / pitch; R_ = pitch / (2 * np.pi); return fbm(a * k, np.cos(t) * R_ * k, np.sin(t) * R_ * k, o, seed=seed)
    ST = c_(0.200, 0.172, 0.145); RB = c_(0.105, 0.102, 0.098); DK = c_(0.030, 0.026, 0.022); EARTH = MUD * 0.80; hw = w / 2
    for name, (u0, u1) in K.BELT.items():
        x0, x1 = int(round(u0 * W)), int(round(u1 * W)); g0, g1 = max(0, x0 - 4), min(W, x1 + 4); t = np.clip((np.arange(g0, g1) + 0.5 - x0) / (x1 - x0), 0, 1)
        span = w if name in ('outer', 'pad', 'inner') else thick if name == 'side' else 3.6; a, z = np.meshgrid(t * span - (hw if span == w else 0), v * pitch)
        n1, n2 = per(a, z, 510), per(a, z, 511, 3, 2.6); y = np.abs(a); L = pitch
        C = np.tile(DK, a.shape + (1,)); Hx = np.full(a.shape, -0.9, np.float32); M = np.zeros(a.shape, np.float32); Ro = np.full(a.shape, 0.9, np.float32)
        Al = np.ones(a.shape, np.float32)
        wrap = lambda y0, z0, y1, z1, r=0.25: np.maximum(np.maximum(box(y, z, y0, z0, y1, z1, r), box(y, z - L, y0, z0, y1, z1, r)), box(y, z + L, y0, z0, y1, z1, r))
        def lay(d, c, top, ro, me):
            m = s(d); C[:] = C + (np.asarray(c, np.float32) * (1 + 0.22 * n1 + 0.16 * n2)[..., None] - C) * m[..., None]
            Hx[:] = np.maximum(Hx, -0.9 + (0.9 + top) * s(d, 0.35)); M[:] += (me - M) * m; Ro[:] += (ro - Ro) * m
        if name in ('outer', 'inner'):
            if style == 'w':
                lay(wrap(0.6, 0.42, hw * 0.88, L * 0.5 - 0.14), ST, 0.0, 0.7, 0.35); lay(wrap(0.6, L * 0.5 + 0.14, hw * 0.88, L - 0.42), ST, 0.0, 0.7, 0.35)
                lay(wrap(hw * 0.86, L * 0.62, hw, L * 1.38, 0.8), ST * 1.15, 0.45, 0.55, 0.55); lay(wrap(-1.6, L * 0.60, 1.6, L * 1.40, 0.6), ST, 0.3, 0.6, 0.45)
            else:
                lay(wrap(-1, 0.55, hw * 0.86, L - 0.55), ST, 0.0, 0.7, 0.35)
                for i in range(6):
                    e = -hw * 0.95 + i * hw * 0.38; q = box(a, z - (L if i % 2 else 0) * (z > L / 2), e, -0.9 if i % 2 == 0 else -0.9, e + hw * 0.30, 0.9, 0.3)
                    q = np.maximum(q, box(a, z - L * (z > L / 2), e, -0.9, e + hw * 0.30, 0.9, 0.3)); lay(q, ST * (1.1 if i % 2 else 0.95), 0.25, 0.6, 0.5)
            if name == 'inner':
                p = s(np.minimum(y - hw * 0.12, hw * 0.60 - y), 1.2) * smoothstep(-0.35, 0.2, n1 + 0.5 * n2) * (Hx > -0.4)
                C[:] = C + (STEEL * 0.70 - C) * (p * 0.7)[..., None]; M[:] = np.maximum(M, p * 0.9); Ro[:] -= 0.28 * p
            dirt = smoothstep(-0.2, 0.4, n1 + 0.3 * n2) * (0.80 if name == 'outer' else 0.40) * smoothstep(0.3, -0.7, Hx) + 0.28 * smoothstep(0.0, 0.5, n1)
        elif name == 'pad':
            if style == 'w':
                d = wrap(hw * 0.14, L * 0.13, hw * 0.80, L * 0.87, 0.5); C[:] = RB * (1 + 0.25 * n1 + 0.2 * n2)[..., None]; Ro[:] = 0.90
                Hx[:] = 0.30 * s(d, 0.6) + 0.05 * n2; dirt = 0.35 * smoothstep(-0.2, 0.5, n1 + 0.4 * n2) + 0.25
            else:
                d = np.maximum(np.maximum(wrap(-1, L * 0.16, hw * 0.98, L * 0.31, 0.2), wrap(-1, L * 0.66, hw * 0.98, L * 0.81, 0.2)),
                    np.maximum(wrap(hw * 0.44, L * 0.16, hw * 0.52, L * 0.81, 0.2), wrap(hw * 0.90, L * 0.16, hw * 0.98, L * 0.81, 0.2)))
                e = smoothstep(-0.4, 0.2, n1 + 0.4 * n2); C[:] = ST * (1 + 0.2 * n1)[..., None]; C[:] = C + (STEEL * 0.72 - C) * (e * 0.7)[..., None]; M[:] = 0.4 + 0.5 * e
                Ro[:] = 0.62 - 0.25 * e; Hx[:] = 0.2 * s(d, 0.4); dirt = 0.25 * smoothstep(-0.1, 0.5, n1)
            Al[:] = smoothstep(-0.22, 0.22, d)
        elif name == 'horn':
            q = a / 3.6; c0 = L * 0.5 if style == 'e' else 0.0; dz = np.abs((z - c0 + L / 2) % L - L / 2); wd = (0.9 + 0.9 * q) if style == 'w' else (0.7 + 1.1 * q)
            d = np.minimum(wd - dz, a - 0.05); Al[:] = smoothstep(-0.22, 0.22, d); e = smoothstep(1.6, 0.1, d) * 0.8 + 0.2; C[:] = ST * (1 + 0.2 * n1)[..., None]
            C[:] = C + (STEEL * 0.8 - C) * (e * 0.6)[..., None]; M[:] = 0.4 + 0.5 * e; Ro[:] = 0.6 - 0.25 * e; Hx[:] = 0.3 * s(d, 0.7); dirt = 0.2 * smoothstep(0, 0.5, n1)
        else:
            inn = 1.5; zz = lambda k: (z - L * k + L / 2) % L - L / 2
            if style == 'w':
                body = box(a, z, 0.15, L * 0.10, inn + 0.95, L * 0.90, 0.4); con = 1.25 - np.hypot(a - inn, np.maximum(np.abs(zz(0)) - L * 0.21, 0))
                pd = box(a, z, inn + 0.7, L * 0.14, thick, L * 0.86, 0.3); pins = np.minimum(np.hypot(a - inn, zz(0.21)), np.hypot(a - inn, zz(-0.21)))
            else:
                body = box(a, z, 0.05, L * 0.06, inn + 0.8, L * 0.94, 0.4); con = 1.25 - np.hypot(a - inn, zz(0))
                pd = np.maximum(box(a, z, inn + 0.5, L * 0.15, thick, L * 0.32, 0.25), box(a, z, inn + 0.5, L * 0.65, thick, L * 0.82, 0.25))
                pins = np.hypot(a - inn, zz(0))
            lay(body, ST, -0.2, 0.7, 0.35); lay(pd, RB if style == 'w' else ST, -0.05, 0.88 if style == 'w' else 0.6, 0.0 if style == 'w' else 0.5)
            lay(con, ST * 1.2, 0.35, 0.5, 0.6); lay(0.55 - pins, STEEL * 0.62, 0.5, 0.42, 0.85); Al[:] = smoothstep(-0.22, 0.22, np.maximum(np.maximum(body, con), pd))
            dirt = 0.45 * smoothstep(-0.2, 0.4, n1) + 0.15
        dirt = np.clip(dirt, 0, 0.9); C[:] = C + (EARTH * (1 + 0.15 * n2)[..., None] - C) * dirt[..., None]; M *= 1 - dirt; Ro[:] = Ro + (0.93 - Ro) * dirt
        O = 1 - 0.55 * smoothstep(0.1, -0.8, Hx)
        sl = np.s_[:, g0:g1]; col[sl] = C * (0.65 + 0.35 * O)[..., None]; rough[sl] = np.clip(Ro, 0.2, 1); metal[sl] = np.clip(M, 0, 1); h[sl] = Hx + 0.04 * n2; alpha[sl] = Al; ao[sl] = O
    dv, du = Hh / pitch, (K.BELT['outer'][1] - K.BELT['outer'][0]) * W / w; hh = ndimage.gaussian_filter(h, 0.8, mode=('wrap', 'nearest'))
    gx = np.gradient(hh, axis=1) * du; gy = (np.roll(hh, -1, 0) - np.roll(hh, 1, 0)) * 0.5 * dv; n = np.stack([-gx, gy, np.ones_like(hh)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return dict(color=B_(col), rough=B_(rough), metal=B_(metal), normal=B_(n * 0.5 + 0.5), ao=B_(ao), alpha=B_(alpha), density=dv)


def phases(m):
    """phase k shows the belt k / 8 link further on when the tank drives forward (the upper run moves to the front); last: the blur of a fast belt"""
    n = m['color'].shape[0]; out = [{k: (np.roll(v, -(i * n // 8), 0) if hasattr(v, 'shape') else v) for k, v in m.items()} for i in range(8)]; bl = {}
    for k, v in m.items():
        if not hasattr(v, 'shape'): bl[k] = v; continue
        a = v.astype(np.float32); wt = m['alpha'][..., None].astype(np.float32) + 1 if a.ndim == 3 else m['alpha'].astype(np.float32) + 1
        q = (a * wt).sum(0, keepdims=True) / wt.sum(0, keepdims=True) if k != 'alpha' else a.mean(0, keepdims=True); q = np.repeat(q, n, 0)
        bl[k] = np.where(q > 115, 255, 0).astype(np.uint8) if k == 'alpha' else (q + 0.16 * (a - q)).astype(np.uint8) if k == 'color' else q.astype(np.uint8)
    return out + [bl]
