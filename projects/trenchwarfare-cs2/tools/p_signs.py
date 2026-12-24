"""The trench signs: boards that soldiers nailed together from ammunition boxes, duckboards and scrap, and lettered by hand (October 1917). AI-generated (Claude) for skink52. 24 Dec 2026.
usage: imported by tools/build_step41.py (builds and stages them); python tools/p_signs.py --list prints the texts.

What real ones look like (Australian War Memorial, the boards collected in 1917-1919): two to four planks held by battens nailed across the back; black paint on raw timber, brushed or stencilled, some on a whitewashed ground;
an arrow; nails through the front bent over behind; a crooked rough post; splinter holes, a corner shot away. "PEG TRENCH <- to front", "TO RUNNER POST ->", "WALKING WOUNDED ->", German "Verband Stelle" beside a red cross on a white
disc, "Feldweg Flers <- Longueval!", "Achtung! Gasbereitschaft!". The jokes are ours in that manner, not copies of recorded boards.

Frame: x to the reader's right, the painted face looks to -y, z up from the ground at the post (hung boards, tk_*: turned so that the back lies on x = 0 and the face looks to +x, lower edge at the origin).
40 u = 1 m. One 2048 atlas a side (signs_gb, signs_de), three levels of detail that share it. Everything is seeded."""
import math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import geo, bake, shaders as S                  # noqa: E402
from noise import fbm, cells, ridged, smoothstep         # noqa: E402
from sign_paint import Board                    # noqa: E402

K = (.050, .046, .042); W = (.60, .565, .48); W2 = (.53, .50, .43); RED = (.38, .065, .045); COAL = (.075, .07, .065); GREY = (.225, .24, .205); KHAKI = (.235, .215, .145); TAR = (.115, .10, .085)
ATLAS = 2048


class Kit:
    """collects the pieces of one sign at one level of detail. Every chart has a key, the same at every level, so the levels share one texture"""
    def __init__(s, q, seed): s.q, s.seed, s.m, s.n, s.A, s.ns = q, seed, geo.Mesh(), 0, [], 1.0; s.nails = []; s.holes = []
    def put(s, m, weight=1.0, upto=2):
        key = s.n; s.n += 1
        if s.q > upto: return
        for i, c in enumerate(m.charts): c['w'] *= weight; c['h'] *= weight; c['key'] = (key, i)
        for p in m.parts: p['wt'] = weight
        s.m.add(m)

    def plank(s, x0, x1, z0, z1, yf, th=.85, tilt=0.0, seed=0, tone=.5, dark=.72, jag=.18, split=1, broken=0.0, waney=0.0, ends=None, mat='', bow=.12, front=True, vert=False):
        """a board: front face at yf (towards -y), th thick. split: open cracks at its ends; broken: share of the width that is shot away at one end; waney: bark edge; ends: (left, right) functions of z that cut both ends
        (an arrow point); vert: grain upwards"""
        r = np.random.RandomState(seed * 7 + 3); L, H = x1 - x0, z1 - z0; cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
        along, across = (H, L) if vert else (L, H); sp = [(e, r.uniform(.18, .82), r.uniform(1.2, 6.0), min(.075, r.uniform(.10, .26) / across)) for e in (0, 1) for _ in range(split) if r.rand() < .5]
        bk = (r.randint(2), r.randint(2), broken, r.uniform(3, 7)); sl = r.uniform(-.35, .35, 2); ph = r.uniform(0, 99)
        V = {0, 1}
        if s.q == 0: V |= {.12, .3, .5, .7, .88} | {v + d * w for e, v, _, w in sp for d in (-1, 0, 1)} | ({1 - broken, 1 - broken * .55} if broken and bk[1] else {broken, broken * .55} if broken else set())
        elif s.q == 1: V |= {.5} | ({1 - broken} if broken and bk[1] else {broken} if broken else set())
        V = np.array(sorted(min(1, max(0, v)) for v in V)); V = V[np.r_[True, np.diff(V) > .012]]; nu = {0: max(5, int(along / 4.5)), 1: 3, 2: 1}[s.q]; U = np.linspace(0, 1, nu + 1)
        def end(e, v):
            d = sl[e] * (v - .5) + jag * fbm(v * 5.0 + ph, np.full_like(v, e * 3.3), 0 * v, 3, seed=61) * 1.6
            for e_, v0, dep, w in sp:
                if e_ == e: d = d + dep * np.clip(1 - np.abs(v - v0) / w, 0, 1)
            if broken and bk[0] == e: t = np.clip((v - (1 - broken)) / broken if bk[1] else (broken - v) / broken, 0, 1); d = d + bk[3] * t ** .7 * (1 + .5 * fbm(v * 14 + ph, 0 * v, 0 * v, 2, seed=62))
            return d
        a, b = end(0, V), 0 - end(1, V); uu, vv = np.meshgrid(U, V, indexing='ij'); X = (a[None] + (along + b - a)[None] * uu) - along / 2
        wv = lambda e: (.10 + (waney if e == 1 or waney > 1 else 0)) * fbm(uu * along * .09 + ph, np.full_like(uu, e * 5.1), 0 * uu, 3, seed=63); Z = (vv - .5) * across + wv(0) * (1 - vv) + (wv(1) - .5 * waney) * vv
        if ends:      # cut to a shape of the whole sign, in sign coordinates
            for e, f in enumerate(ends):
                if f: k = -1 if e == 0 else 1; lim = f(cz + Z[0 if e == 0 else -1]) - cx + k * .22 * fbm(V * 6 + ph, 0 * V, 0 * V, 3, seed=64); g = uu if e else 1 - uu; X = X + g * (lim - (X[-1] if e else X[0]))[None]
        bw = r.uniform(-bow, bow); cup = r.uniform(-.09, .09); tw = r.uniform(-.12, .12); Y = bw * (2 * uu - 1) ** 2 + cup * (2 * vv - 1) ** 2 + tw * (2 * uu - 1) * (2 * vv - 1); Y = Y - Y.min()
        loop = [(i, 0) for i in range(nu)] + [(nu, j) for j in range(len(V) - 1)] + [(i, len(V) - 1) for i in range(nu, 0, -1)] + [(0, j) for j in range(len(V) - 1, 0, -1)]; I = np.array([p[0] for p in loop]); J = np.array([p[1] for p in loop])
        O = np.stack([X[I, J], Z[I, J]], 1); d = np.roll(O, -1, 0) - np.roll(O, 1, 0); nr = np.stack([d[:, 1], -d[:, 0]], 1); nr /= np.linalg.norm(nr, axis=1, keepdims=True) + 1e-9; bv = min(.11, th * .3) if s.q == 0 else 0
        Xi, Zi = X.copy(), Z.copy(); Xi[I, J] -= nr[:, 0] * bv; Zi[I, J] -= nr[:, 1] * bv
        if vert: g3 = lambda x, y, z: np.stack([-z if False else z, y, x], -1)
        else: g3 = lambda x, y, z: np.stack([x, y, z], -1)
        Rt = geo.rot('y', -tilt); c = np.array([cx, 0, cz]); part = lambda: geo.frame(R=Rt @ (geo.rot('y', -90) if vert else np.eye(3)), o=c, seed=seed, tone=tone, dark=dark, half=(along / 2, across / 2), kind=mat)
        def mesh(P, tri, T, w, h, mt):
            m = geo.Mesh(); m.V = P.reshape(-1, 3) @ Rt.T + c + [0, yf, 0]; m.F = tri; m.T = T.reshape(-1, 2); m.FC = np.zeros(len(tri), np.int64); m.FP = np.zeros(len(tri), np.int64); m.charts = [dict(w=w, h=h, mat=mt)]; m.parts = [part()]; m.N = np.zeros_like(m.V)
            A_, B_, C_ = m.V[tri[:, 0]], m.V[tri[:, 1]], m.V[tri[:, 2]]; k = np.linalg.norm(np.cross(B_ - A_, C_ - A_), axis=1) > 1e-7; m.F, m.FC, m.FP = tri[k], m.FC[k], m.FP[k]; return m.recompute_normals(angle=38)
        nv = len(V); id_ = np.arange((nu + 1) * nv).reshape(nu + 1, nv); q = [id_[:-1, :-1].ravel(), id_[1:, :-1].ravel(), id_[1:, 1:].ravel(), id_[:-1, 1:].ravel()]; tri = np.concatenate([np.stack([q[0], q[1], q[2]], 1), np.stack([q[0], q[2], q[3]], 1)])
        if vert: tri = tri[:, ::-1]
        ex, ez = along / 2 + 1.0, across / 2 + .9; T = np.stack([(Xi + ex) / (2 * ex), 1 - (Zi + ez) / (2 * ez)], -1)
        s.put(mesh(g3(Xi, Y, Zi), tri, T, 2 * ex, 2 * ez, ('front' if front else 'back')), 1.0 if front else .4)
        bt = np.array([0, nv - 1]); idb = np.array([[id_[0, 0], id_[0, -1]], [id_[-1, 0], id_[-1, -1]]]) if s.q == 2 else id_; q = [idb[:-1, :-1].ravel(), idb[1:, :-1].ravel(), idb[1:, 1:].ravel(), idb[:-1, 1:].ravel()]; tb = np.concatenate([np.stack([q[0], q[2], q[1]], 1), np.stack([q[0], q[3], q[2]], 1)])
        if vert: tb = tb[:, ::-1]
        s.put(mesh(g3(Xi, Y + th, Zi), tb, T, 2 * ex, 2 * ez, 'back'), .3)
        rows = [(Xi, Y), (X, Y + bv), (X, Y + th - bv), (Xi, Y + th)] if bv else [(X, Y), (X, Y + th)]; ZZ = [Zi, Z, Z, Zi] if bv else [Z, Z]; n = len(loop); P = np.stack([g3(xx[I, J], yy[I, J], zz[I, J]) for (xx, yy), zz in zip(rows, ZZ)], 1); P = np.concatenate([P, P[:1]])
        al = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P[:, 1], axis=0), axis=1))]; ac = np.array([0, .12, .88, 1.0]) if bv else np.array([0., 1.]); T2 = np.stack(np.meshgrid(al / al[-1], ac, indexing='ij'), -1); k = np.arange((n + 1) * len(ac)).reshape(n + 1, -1)
        q = [k[:-1, :-1].ravel(), k[1:, :-1].ravel(), k[1:, 1:].ravel(), k[:-1, 1:].ravel()]; t2 = np.concatenate([np.stack([q[0], q[2], q[1]], 1), np.stack([q[0], q[3], q[2]], 1)])
        if vert: t2 = t2[:, ::-1]
        m = mesh(P, t2, T2, 2 * (along + across), th + .3, 'rim'); s.put(m, .5)
        return cx, cz

    def nail(s, x, z, y, bent=False, seed=0):
        """a round wire nail: its head, or the whole shank where the hammer missed"""
        s.nails.append((x, z)); r = np.random.RandomState(seed + int(x * 13 + z * 7) % 9973); part = geo.frame(o=(x, y, z), seed=seed)
        if bent:
            a = r.uniform(0, 6.28); d = np.array([math.cos(a), 0, math.sin(a)]); p = np.array([x, y, z]); m = geo.tube([p + [0, .3, 0], p + [0, -.35, 0], p + [0, -.6, 0] + d * .35, p + [0, -.62, 0] + d * 1.1], [.10, .10, .10, .13], sides=5, mat='iron', part=part)
        else:
            R = geo.rot('x', 90) @ geo.rot('z', r.uniform(0, 60)) ; m = geo.lathe([(.27 * s.ns, -.02), (.28 * s.ns, .05), (.18 * s.ns, .09), (.01, .11)], 6, 'iron', part); m.transform(R @ geo.rot('x', r.uniform(-9, 9)), (x, y, z)); m.parts = [part]
        s.put(m, .8, 0)

    def pole(s, x, y, z0, z1, r0, kind='round', crook=.6, seed=0, top=None):
        """the post. round: a rough pole; rail: squared duckboard timber; iron: an angle iron picket"""
        r = np.random.RandomState(seed + 5); n = {0: 9, 1: 4, 2: 2}[s.q]; full = np.linspace(0, 1, 9); wx = np.cumsum(r.uniform(-1, 1, 9)); wx = (wx - np.interp(full, [0, 1], [wx[0], wx[-1]])) * crook; wy = np.cumsum(r.uniform(-1, 1, 9)); wy = (wy - np.interp(full, [0, 1], [wy[0], wy[-1]])) * crook * .25; t = np.linspace(0, 1, n)
        P = np.stack([x + np.interp(t, full, wx), y + np.interp(t, full, wy), z0 + (z1 - z0) * t], 1); part = geo.frame(R=geo.rot('y', -90), o=(x, y, (z0 + z1) / 2), seed=seed, tone=.35, dark=.66, half=((z1 - z0) / 2, r0), kind=kind)
        if kind == 'iron':
            a, th = r0, .28; O = np.array([(-a, 0), (a, 0), (a, th), (th / 2, th), (th / 2, a * 1.9), (-th / 2, a * 1.9), (-th / 2, th), (-a, th), (-a, 0)]); G = np.stack([np.stack([P[:, 0] + o[0], P[:, 1] - 1.4 + o[1], P[:, 2]], 1) for o in O]); m = geo.surface(G, 'iron', part, h=z1 - z0); s.put(m, .35)
            c = geo.surface(np.stack([np.stack([P[-1, 0] + np.array([-a, a]), P[-1, 1] - 1.4 + np.array([v, v]), P[-1, 2] + 0 * np.array([v, v])], 1) for v in (0, th)]), 'iron', part, flip=True); s.put(c, .35); return
        sides = {0: 8, 1: 5 if kind == 'round' else 4, 2: 4}[s.q]; sq = kind == 'rail'; ph = r.uniform(0, 9)
        def rn(th, z):
            if sq: return (1 / np.maximum(np.abs(np.cos(th)), np.abs(np.sin(th))) * np.where(np.abs(np.sin(2 * th)) > .9, .95, 1) if s.q == 0 else np.full_like(th, 1.33)) * (1 + .03 * np.sin(z * .4 + ph))
            return 1 + .13 * np.sin(th * 2 + ph) + .08 * np.sin(th * 3 + z * .13 + ph)
        rad = np.interp(t, [0, .85, 1], [r0 * 1.08, r0, r0 * (.86 if kind == 'round' else .97)]); m = geo.tube(P, rad, sides=sides, mat='post', part=part, rnoise=rn, phase=math.pi / 4 if sq and s.q else 0.0)
        for i, c in enumerate(m.charts):      # equal chart sizes at every level
            c['w'], c['h'] = (2 * math.pi * r0, z1 - z0) if i == 0 else (2 * r0, 2 * r0)
        s.put(m, .42)

    def wire(s, x, z, y0, y1, w, turns=2, seed=0):
        """plain wire round board and post, the ends twisted together in front"""
        r = np.random.RandomState(seed); pts = []; n = 10
        for k in range(turns * n + 1):
            a = 2 * math.pi * k / n; c, sn = math.cos(a), math.sin(a); e = 4.0; q = (abs(c) ** e + abs(sn) ** e) ** (-1 / e); pts.append([x + w * c * q, (y0 + y1) / 2 + (y1 - y0) / 2 * sn * q, z + .28 * k / n - .28 * turns / 2 + .12 * math.sin(a * 2 + 1) + r.uniform(-.04, .04)])
        m = geo.tube(pts, .085, sides=4, mat='wire', part=geo.frame(seed=seed), caps=False); m.charts[0]['w'] = .55; s.put(m, .7, 1)
        p = np.array([x + r.uniform(-.6, .6) * w, y0 - .1, z]); m = geo.tube([p + [math.sin(i * 1.9) * .13, -.05 - .06 * i + math.cos(i * 1.9) * .1, .15 - .27 * i] for i in range(6)], .12, sides=4, mat='wire', part=geo.frame(seed=seed), caps=False); m.charts[0]['w'] = .75; s.put(m, .7, 0)

    def rope(s, x0, x1, z, y, sag, seed=0):
        """the rope handle that the box still has"""
        t = np.linspace(0, 1, 9); P = np.stack([x0 + (x1 - x0) * t, y - .55 * np.sin(np.pi * t) - .1, z - sag * np.sin(np.pi * t) ** .8], 1); s.put(geo.tube(P, .34, sides=6, mat='rope', part=geo.frame(seed=seed)), .6, 1)


# ---------------------------------------------------------------- the boards
def build(name, q):
    """(mesh, kit) of one sign at one level"""
    d = SIGNS[name]; seed = d['seed']; k = Kit(q, seed); r = np.random.RandomState(seed); hung = name.startswith('tk_'); yf = -.15 - .85 if hung else -.95; th = d.get('th', .85); C = []
    ys = yf - (.75 if hung else 0); k.ns = .62 if hung else 1.0
    for i, b in enumerate(d['rows']):
        o = dict(b[4]) if len(b) > 4 else {}; front = ys - o.pop('lift', 0); o.setdefault('tilt', r.uniform(-.7, .7)); o.setdefault('tone', r.uniform(.15, .95)); o.setdefault('dark', r.uniform(.84, 1.08) * d.get('wood', 1.0)); C.append((b, front, o)); k.plank(b[0], b[1], b[2], b[3], front, o.pop('th', th), seed=seed + i, **o)
    lo, hi = min(b[2] for b in d['rows'][:d.get('main', 9)]), max(b[3] for b in d['rows'][:d.get('main', 9)]); P = d.get('post', None); xb = d.get('battens', ())
    for j, x in enumerate(xb):      # battens across the back
        k.plank(x - 1.3, x + 1.3, lo + r.uniform(.2, 1.2), hi - r.uniform(.2, 1.2) + (0 if not hung else .6), ys + th + .02, .72, seed=seed + 40 + j, vert=True, front=False, dark=.6, split=0, tilt=r.uniform(-2, 2))
    if P:
        for j, (x, kind, rad, top) in enumerate(P):
            y = {'round': rad * .92, 'rail': rad, 'iron': 1.35}[kind] + (.72 if xb and any(abs(x - v) < 2.5 for v in xb) else 0); k.pole(x, y - .05, -8, top, rad, kind, d.get('crook', .55), seed + 60 + j)
            for z in d.get('wire', ()): k.wire(x, z, ys - .12, y + (rad * 1.1 if kind != 'iron' else rad * .7), max(rad * 1.25, 1.2), 2, seed + int(z))
    nx = list(xb) + ([p[0] for p in P if p[1] != 'iron'] if P else [])
    if hung and not nx: nx = [d['rows'][0][0] * .82, d['rows'][0][1] * .8]
    for i, (b, y, o) in enumerate(C):      # two nails a board and fixing, one of them now and then bent or gone
        at = o.get('at', nx); H = b[3] - b[2]; own = d['nails'].get(i) if 'nails' in d else None
        for x, z in (own if own is not None else [(x + r.uniform(-.7, .7), b[2] + H * f + r.uniform(-.3, .3)) for x in at for f in ((.25, .75) if H > 3 else (.5,))]):
            if own is None and r.rand() < .13: k.holes_n = getattr(k, 'holes_n', []) + [(x, z)]; continue
            k.nail(x, z, y - .01, r.rand() < .16, seed + i)
    for f in d.get('extra', ()): f(k, ys)
    m = k.m; m.A = m.V.copy(); lean = d.get('lean', (r.uniform(-3.2, 3.2), r.uniform(-1.6, 1.2)))
    if hung: m.transform(geo.rot('z', 90) @ geo.rot('y', d.get('lean', (r.uniform(-2.5, 2.5),))[0]), (0, 0, 0)); m.V[:, 0] -= m.V[:, 0].min()
    else: m.transform(geo.euler(0, lean[0], lean[1]))
    return m, k


def picture(name):
    """the paint of a sign"""
    d = SIGNS[name]; R = d['rows']; b = Board(min(q[0] for q in R) - 1, min(q[2] for q in R) - 1, max(q[1] for q in R) + 1, max(q[3] for q in R) + 1, d['seed']); d['paint'](b); return b


# ---------------------------------------------------------------- the materials
def sample(b, x, z):
    from scipy import ndimage
    p = [(b.b[3] - z) * PXD(b) - .5, (x - b.b[0]) * PXD(b) - .5]; g = lambda a: ndimage.map_coordinates(a, p, order=1, mode='nearest'); return g(b.coat), np.stack([g(b.coat_c[..., i]) for i in range(3)], 1), g(b.ink), np.stack([g(b.ink_c[..., i]) for i in range(3)], 1)
def PXD(b): return b.W / (b.b[2] - b.b[0])


def shaders_for(name, pic, kit):
    d = SIGNS[name]; sd = d['seed']; hung = name.startswith('tk_'); MUDA, MUDB = np.float32((.30, .245, .175)), np.float32((.165, .125, .085)); zlo = min(q[2] for q in d['rows']); tin = [i for i, q in enumerate(d['rows']) if len(q) > 4 and q[4].get('mat') == 'tin']
    pv = lambda c, key, df=0.0: np.array([p.get(key, df) if not isinstance(p.get(key, df), (tuple, str)) else 0 for p in c.parts], np.float32)[c.part]
    def timber(c, wet=.35):
        o = S.wood(c, weather=.72, mud_top=-99, mud=0.0, wet=wet); L = c.L; s = pv(c, 'seed'); half = np.array([p.get('half', (9, 9)) for p in c.parts], np.float32)[c.part]
        col = o['color'] * pv(c, 'dark', .7)[:, None]; h = o['height'].copy(); lx, lz = L[:, 0], L[:, 2]
        # saw marks, a knot or two, dark wet ends
        saw = np.sin(lx * 5.2 + 1.3 * np.sin(lz * .5 + s)) * smoothstep(.1, .5, fbm(lx * .08, lz * .2, s, 2, seed=81)); h = h + .012 * saw; col = col * (1 + .035 * saw[:, None])
        for i in range(2):
            kx = (np.sin(s * 12.99 + i * 4.1) * 43758.5 % 1 - .5) * half[:, 0] * 1.7; kz = (np.sin(s * 78.2 + i * 9.7) * 12543.3 % 1 - .5) * half[:, 1] * 1.3; dd = np.hypot((lx - kx) * .62, lz - kz); a = smoothstep(.62, .40, dd); ring = smoothstep(1.7, .55, dd) * (.5 + .5 * np.sin(dd * 11)); col = col * (1 - .30 * ring[:, None]); col = S.mix(col, np.float32((.10, .068, .042)), a * .9); h = h - .05 * a
        en = smoothstep(2.6, .2, half[:, 0] - np.abs(lx) + .8 * fbm(lz * .9, s, lx * .2, 2, seed=82)); col = col * (1 - .32 * en[:, None])
        return col, o['rough'], h, half
    def dirt(c, col, rough, h, amount=1.0, foot=0.0):
        """rain runs, thrown mud, mud from hands and sleeves; foot: height over the ground up to which it is caked"""
        A = c.A; x, z = A[:, 0], A[:, 2]; run = fbm(x * .9, z * .045, np.full(c.n, sd), 4, seed=83); col = col * (1 - .20 * smoothstep(-.05, .5, run))[:, None]
        big = fbm(x * .13, z * .16, np.full(c.n, sd * 1.7), 4, seed=84); fine = fbm(x * 1.6, z * 1.6, np.full(c.n, sd * 1.3) + A[:, 1], 4, seed=85); low = np.clip(1 - (z - zlo) / 9.0, 0, 1); cl, _ = cells(x * .75, z * .75, np.full(c.n, sd * .1), seed=8)[:2]
        m = smoothstep(.16, .52, big + .45 * fine + .34 * low - .20) * .85; m = np.maximum(m, smoothstep(.30, .16, cl + .5 * fine + .22 - .20 * low) * .9)
        if foot: m = np.maximum(m, smoothstep(foot + 5, foot - 4, z + 5 * fine + 3 * big))
        m = np.clip(m * amount, 0, 1); wet = smoothstep(-.1, .5, big + .5 * fbm(x * .3, z * .3, 0 * x + sd, 2, seed=86)); mc = S.mix(MUDA, MUDB, .35 + .6 * wet) * (.9 + .25 * fine[:, None]); return S.mix(col, mc, m), rough * (1 - m) + m * (.86 - .42 * wet), h * (1 - .7 * m) + m * (.10 + .10 * fine), m
    def fin(c, col, rough, h, metal=None):
        wt = pv(c, 'wt', 1.0); col = col * (.50 + .50 * c.ao[:, None]); return dict(color=np.clip(col, 0, 1).astype(np.float32), rough=np.clip(rough, .22, 1), height=h * wt, metal=metal if metal is not None else np.zeros(c.n, np.float32))
    def front(c):
        kind = np.array([p.get('kind') == 'tin' for p in c.parts])[c.part]; col, rough, h, half = timber(c); A = c.A; x, z = A[:, 0], A[:, 2]; metal = np.zeros(c.n, np.float32)
        if kind.any(): r2 = S.rust_steel(c, mud_top=-99); g = np.clip(.5 + fbm(x * .4, z * .4, 0 * x + sd, 4, seed=87), 0, 1); tc = S.mix(r2['color'] * .8, np.float32((.27, .265, .25)), smoothstep(.45, .7, g)); col = np.where(kind[:, None], tc, col); rough = np.where(kind, .62, rough); h = np.where(kind, .05 * fbm(x * .25, z * .25, 0 * x, 3, seed=88), h); metal = np.where(kind, .35 * smoothstep(.45, .7, g), metal)
        ca, cc, ia, ic = sample(pic, x, z); lx, lz = c.L[:, 0], c.L[:, 2]; rim = np.minimum(half[:, 0] - np.abs(lx), half[:, 1] - np.abs(lz)); age = d.get('age', .5)
        pe = fbm(lx * .16 + sd, lz * 1.5, np.full(c.n, sd * .7), 4, seed=89) + .45 * fbm(x * .22, z * .22, np.full(c.n, sd * 2.1), 3, seed=90) + .5 * smoothstep(.9, 0, rim) + 1.6 * np.clip(-h, 0, .3) + .35 * c.edge
        near = np.zeros(c.n); run = np.zeros(c.n)
        for nx, nz in kit.nails + getattr(kit, 'holes_n', []): q = np.hypot(x - nx, z - nz); near = np.maximum(near, smoothstep(1.3, .3, q)); run = np.maximum(run, np.exp(-((x - nx - .12 * np.sin(z * 1.7 + nx)) / .28) ** 2) * smoothstep(.15, -.1, z - nz) * np.exp(-np.clip(nz - z, 0, 99) / 2.4))
        pe = pe + .3 * near; thr = .62 - .55 * age; coat = ca * (1 - smoothstep(thr - .10, thr + .10, pe)); ink = ia * (1 - smoothstep(thr + .26, thr + .52, pe) * .92) * (1 - .22 * smoothstep(-.1, .5, fbm(lx * .5, lz * 4.5, np.full(c.n, sd), 3, seed=91)))
        tone = .80 + .22 * fbm(x * .5, z * .1, np.full(c.n, sd * 3.0), 3, seed=92) - .16 * smoothstep(.0, .6, fbm(x * .11, z * .11, 0 * x + sd, 3, seed=93)); cc = cc * tone[:, None]; cc = S.mix(cc, cc * np.float32((.86, .76, .58)), smoothstep(.1, .5, fbm(x * .3, z * .5, 0 * x + sd * 5, 3, seed=94)) * .8)
        col = S.mix(col, cc, coat * .94); h = h * (1 - .45 * coat) + .035 * coat; col = S.mix(col, ic * (.92 + .16 * fbm(x * .8, z * .8, 0 * x, 2, seed=95))[:, None], ink * .95); h = h + .035 * ink; rough = rough * (1 - .6 * np.maximum(coat, ink)) + .6 * np.maximum(coat, ink) * .66
        col = S.mix(col, np.float32((.155, .085, .048)), np.clip(run * .52 + near * .26, 0, .7))
        for nx, nz in getattr(kit, 'holes_n', []): a = smoothstep(.22, .13, np.hypot(x - nx, z - nz)); col = S.mix(col, np.float32((.02, .017, .014)), a); h = h - .3 * a
        for hx, hz, hr in d.get('holes', ()):      # shot from behind or before: dark hole, torn pale fibres along the grain
            q = np.hypot((x - hx), z - hz) / hr; e = fbm(x * 2.6, z * 5.5, np.full(c.n, hx), 3, seed=96); t = np.hypot((x - hx) * .42, z - hz) / hr + .55 * e; a = smoothstep(1.55, 1.15, t); col = S.mix(col, np.float32((.36, .285, .19)) * (.86 + .26 * e[:, None]), a * .85); h = h - .22 * a * (1 + e); rough = np.where(a > .5, .9, rough); a = smoothstep(.62, .50, q + .22 * e); col = S.mix(col, np.float32((.012, .010, .008)), a); h = h - .6 * a
        col, rough, h, _ = dirt(c, col, rough, h, d.get('mud', .62)); return fin(c, col, rough, h, metal * (1 - np.maximum(ink, coat)))
    def back(c): col, rough, h, _ = timber(c); col, rough, h, _ = dirt(c, col * .9, rough, h, .8); return fin(c, col, rough, h)
    def rim(c):
        col, rough, h, _ = timber(c); ca, cc, _, _ = sample(pic, c.A[:, 0], c.A[:, 2]); a = ca * smoothstep(.1, -.35, fbm(c.A[:, 0] * .8, c.A[:, 2] * .8, 0 * ca, 3, seed=97)) * .7; col, rough, h, _ = dirt(c, S.mix(col, cc * .8, a), rough, h, .8); return fin(c, col, rough, h)
    def post(c):
        s = pv(c, 'seed'); round_ = np.array([p.get('kind') == 'round' for p in c.parts])[c.part]; col, rough, h, _ = timber(c, .5)
        if round_.any(): bk = S.bark(c, .15); a = round_ * smoothstep(-.15, .2, fbm(c.P[:, 0] * .3 + s, c.P[:, 1] * .3, c.P[:, 2] * .07, 3, seed=98)); col = S.mix(col, bk['color'] * .66, a); h = h * (1 - a) + bk['height'] * .5 * a
        col, rough, h, _ = dirt(c, col, rough, h, .9, foot=13.0); return fin(c, col, rough, h)
    def iron(c): o = S.rust_steel(c, mud_top=-99); col, rough, h, m = dirt(c, o['color'] * .72, o['rough'] * .9, o['height'] * .3, .6, foot=11.0 if not hung else 0); return fin(c, col, rough, h, o['metal'] * (1 - m) * .8)
    def wire(c): o = S.rust_steel(c, mud_top=-99); return fin(c, o['color'] * .62, np.full(c.n, .6), 0 * c.ao, np.full(c.n, .4, np.float32))
    def rope(c): o = S.canvas(c, base=S._c(.36, .30, .20), mud_top=0); tw = np.sin(c.A[:, 0] * 7 + c.P[:, 2] * 6); return fin(c, o['color'] * (.8 + .2 * tw[:, None]), np.full(c.n, .9), .05 * tw)
    return dict(front=front, back=back, rim=rim, post=post, iron=iron, wire=wire, rope=rope)


# ---------------------------------------------------------------- what they say
def _white(b, cover=.92, **k): b.wash(W, cover, **k)
def dressing_gb(b): _white(b); b.cross(-14.2, 52.2, 5.3, W, RED); b.text('DRESSING', 6.6, 54.2, 5.2, K, w=25, runs=.12); b.text('STATION', 6.0, 46.4, 5.2, K, w=22, runs=.12); b.smudge(2)
def dressing_gb_b(b): b.cross(-14.0, 54.4, 4.9, W, RED); b.text('R.A.P.', 6, 51.2, 6.6, K, w=24, weight=.72, runs=.1); b.text('WALKING WOUNDED', 0, 42.7, 3.4, K, w=33, runs=.05)
def mortars_gb(b): b.wash(KHAKI, .95, streak=.3); b.text('TRENCH', 0, 54.4, 5.0, W, w=26, runs=.1); b.text('MORTARS', 0, 48.0, 4.8, W, w=30, runs=.15); b.text('stand clear and hold your ears', 0, 44.6, 2.2, W, 'hand', w=33, kind='chalk')
def fire_gb(b): b.text('TO THE FRONT', -1.5, 53.6, 5.1, K, w=36, runs=.12); b.arrow(-15, 14.5, 49.2, .62, K)
def fire_gb_l(b): b.wash(TAR, .9, streak=.4); b.text('FRONT LINE', 2, 52.0, 5.4, W, w=33, kind='stencil', wob=.45); b.arrow(17, -15, 47.6, .55, W, kind='stencil'); b.text('mind your hat', 11, 44.2, 2.3, W, 'hand', w=13, kind='chalk')
def rear_gb(b): b.text('SUPPORT LINE', -1, 53.8, 4.8, K, w=36, runs=.1); b.text('& MORTARS', -7, 47.0, 4.4, K, w=22, runs=.1); b.arrow(7, 18, 49.0, .6, K)
def rear_gb_l(b): _white(b, .85, streak=.6); b.text('TO SUPPORT', 1.5, 55.0, 4.1, K, w=31, kind='stencil', wob=.45); b.arrow(16, -16.5, 50.9, .6, K); b.text('stretcher bearers have the way', 1.5, 45.0, 1.9, K, 'hand', w=33)
def piccadilly(b):
    b.wash(W, .95, streak=.35, box=(-23, 51, 23, 61)); b.text('PICCADILLY CIRCUS', 0, 53.9, 4.2, K, w=38, wob=.7, runs=.05)
    for P in ([(-20.4, 59.5), (20.1, 59.3)], [(-20.3, 52.0), (20.2, 52.2)], [(-20.5, 59.6), (-20.3, 52.0)], [(20.2, 59.5), (20.3, 52.1)]): b.line(P, .16, K)
    b.text('change here for Berlin', -1.2, 45.7, 2.5, K, 'hand', w=26)
def danger(b): b.text('DANGER', 0, 53.2, 5.8, W, w=30, weight=.75, runs=.22); b.text('SNIPER AT WORK', 0, 48.0, 3.5, W, w=31)
def blocked_gb(b): b.text('TRENCH', -1.5, 53.6, 5.4, W, w=29, weight=.72, runs=.2); b.text('BLOCKED', 1.0, 47.9, 3.9, W, w=30, runs=.1); b.text('try the next one along', .5, 44.4, 2.0, W, 'hand', w=27, kind='chalk')
def airfield_gb(b): b.wash(W, .96, streak=.3); b.text('ROYAL FLYING CORPS', 0, 57.7, 3.8, K, w=38, wob=.45); b.text('No. 19 SQUADRON', 0, 51.6, 4.0, K, w=34, wob=.45); b.line([(-13, 50.2), (13, 50.3)], .14, K); b.text('KEEP OFF THE AERODROME', 0, 45.6, 3.1, RED, w=38, wob=.6); b.text('this means you', 10.5, 42.5, 2.0, COAL, 'hand', w=14, kind='charcoal')
def wood_gb(b): b.text('TO THE WOOD', -4, 53.4, 5.0, K, w=29, runs=.15); b.text("what is left of it", -4, 48.9, 2.5, COAL, 'hand', w=24, kind='charcoal'); b.arrow_up(16, 48.6, 57.6, .62, K)
def sap_gb(b): b.wash(W2, .7, streak=.8, box=(-20, 51.5, 20, 61)); b.text('SAP 7', 0, 53.4, 6.2, K, w=26, kind='stencil', weight=.72, wob=.3); b.text('NO  NAKED  LIGHTS', .5, 45.6, 3.0, W, w=26, runs=.1)
def dressing_de(b): b.wash(W2, .94); b.cross(-14.6, 52.4, 5.0, W, RED); b.text('VERBAND-', 6.4, 54.0, 5.0, K, w=25, runs=.08); b.text('PLATZ', 5.4, 46.6, 5.2, K, w=18, runs=.12)
def dressing_de_b(b): b.cross(-15.2, 53.6, 3.9, W, RED); b.text('Verbandplatz', 4.6, 51.8, 4.6, K, 'frak', w=29); b.text('Leichtverwundete warten', 2.5, 46.3, 2.4, K, 'hand', w=31)
def mortars_de(b): b.wash(GREY, .95, streak=.35); b.text('MINENWERFER', 0, 52.8, 5.4, W, w=37, runs=.12); b.text('NICHT VOR DIE ROHRE TRETEN!', 0, 48.3, 2.4, W, w=36)
def fire_de(b): b.text('ZUM', -13.5, 55.4, 3.7, K, w=10); b.text('KAMPFGRABEN', -1, 49.8, 3.8, K, w=35, runs=.12); b.arrow(-6, 15.5, 57.3, .55, K)
def fire_de_l(b): b.wash(W2, .85, streak=.6); b.text('1. LINIE', 4, 52.2, 5.6, K, w=27, kind='stencil', wob=.4); b.arrow(17, -16.5, 49.4, .55, K); b.text('Kopf einziehen!', 4, 45.4, 2.4, K, 'hand', w=22)
def rear_de(b): b.wash(TAR, .85, streak=.5); b.text('ZUR 2. LINIE', -1, 53.6, 4.9, W, w=35, runs=.1); b.text('u. MINENWERFER', -6.5, 47.9, 3.2, W, w=23); b.arrow(8, 18, 49.4, .55, W)
def rear_de_l(b): b.text('NACH  HINTEN', 1, 53.0, 4.9, K, w=34, runs=.15); b.arrow(16, -16.5, 49.2, .6, K); b.text('2. Linie und Verbandplatz', 2, 45.0, 2.2, K, 'hand', w=31)
def linden(b): b.wash(W2, .93, box=(-23, 51, 23, 61)); b.text('Unter den Linden', .5, 53.6, 5.0, K, 'frak', w=38); b.text('Strassenbahn fällt heute aus', 1, 45.8, 2.5, K, 'hand', w=29)
def achtung(b): b.text('ACHTUNG!', 0, 53.8, 5.6, K, w=31, weight=.75, runs=.2); b.text('FEIND SIEHT EIN', 0, 48.4, 3.6, K, w=33)
def blocked_de(b): b.wash(W2, .6, streak=.9); b.text('GRABEN', -2, 53.8, 5.2, K, w=28, weight=.7, runs=.18); b.text('GESPERRT!', .5, 47.4, 4.0, K, w=32, kind='stencil', wob=.45)
def airfield_de(b): b.wash(W2, .95, streak=.35); b.text('Jagdstaffel 11', 0, 56.4, 5.2, K, 'frak', w=36); b.text('FLUGPLATZ', 0, 50.6, 3.6, K, w=26, wob=.5); b.text('BETRETEN VERBOTEN!', 0, 45.2, 3.4, RED, w=37, wob=.6)
def wood_de(b): b.wash(W2, .55, streak=1.0); b.text('ZUM WALD', 5, 53.4, 5.2, K, w=28, runs=.12); b.text('Pilze sammeln verboten', 4.5, 48.8, 2.6, COAL, 'hand', w=28, kind='charcoal'); b.arrow_up(-15.5, 48.8, 57.8, .62, K)
def sap_de(b): b.text('Stollen 7', 0, 53.2, 5.6, K, 'frak', w=30); b.text('RUHE! FEIND HÖRT MIT', 0, 47.6, 3.0, K, w=35, runs=.05)
def gas(b): _white(b, .95, streak=.25); b.text('WIND', 0, 9.0, 3.2, K, w=12, kind='stencil', wob=.4); b.text('DANGEROUS', 0, 4.9, 3.2, K, w=19, kind='stencil', wob=.4); b.text('GAS ALERT ON', 0, 1.1, 2.3, RED, w=18)
def gas_b(b): b.text('GAS ALERT', 0, 7.6, 4.0, K, w=20, runs=.1); b.text('box respirators at the alert', 0, 4.1, 1.9, K, 'hand', w=20.5, dry=.1); b.text('WIND DANGEROUS', 0, 1.0, 1.9, K, w=19)
def gas_c(b): b.wash(TAR, .85); b.text('WIND', 0, 9.0, 3.4, W, w=13, runs=.2); b.text('DANGEROUS', 0, 3.4, 2.8, W, w=19, runs=.1); b.text('mask on, then ring', 0, .9, 2.0, W, 'hand', w=18, kind='chalk')
def low(b): _white(b, .8, streak=.7); b.text('KEEP LOW', 0, 3.6, 3.7, K, w=18, weight=.7, runs=.12); b.text('sniper about', 0, .9, 2.1, K, 'hand', w=15)
def low_b(b): b.text('HEAD DOWN', 0, 3.6, 3.4, K, w=18.5, runs=.1); b.text('Fritz is awake', 0, .8, 2.1, COAL, 'hand', w=15, kind='charcoal')
def low_c(b): b.wash(TAR, .8, streak=.6); b.text("DON'T STAND", 0, 6.4, 2.8, W, w=19); b.text('ABOUT HERE', 0, 2.5, 2.7, W, w=18, runs=.1); b.text('bring your own stretcher', 0, .6, 1.7, W, 'hand', w=20, kind='chalk')
def head(b): b.text('KOPF RUNTER!', 0, 4.5, 3.2, K, w=20, weight=.58, runs=.12); b.text('FEIND SIEHT EIN', 0, 1.0, 2.2, K, w=19)
def head_b(b): b.wash(W2, .85, streak=.7); b.text('KOPF WEG!', 0, 3.8, 3.5, K, w=18.5, weight=.7, runs=.1); b.text('der Engländer schläft nicht', 0, 1.1, 1.9, K, 'hand', w=20)
def head_c(b): b.text('ACHTUNG!', 0, 5.0, 3.2, K, w=17, kind='stencil', wob=.3); b.text('GASBEREITSCHAFT!', 0, 1.3, 2.5, K, w=21, kind='stencil', wob=.3)
def dugout(b): b.wash(W2, .7, streak=.7); b.text('UNTERSTAND 4', 0, 9.6, 2.7, K, w=20); b.text('12 MANN', 0, 6.1, 1.9, K, w=10); b.text('GASVORHANG', 0, 3.0, 2.0, K, w=17); b.text('SCHLIESSEN!', .5, .6, 1.9, K, w=16)


def point(x0, x1, zm, k, side):
    """cut to an arrow head: function of z for the right (1) or left (-1) end"""
    return (lambda z: x1 - k * np.abs(z - zm)) if side > 0 else (lambda z: x0 + k * np.abs(z - zm))


BOX = dict(jag=.05, split=0)
_pt = lambda s, x, zm, k: (None, point(0, x, zm, k, 1)) if s > 0 else (point(x, 0, zm, k, -1), None)
# rows: planks (x0, x1, z0, z1, options); wood: brightness of the timber (white letters need dark boards); post: (x, kind, half thickness, top); holes: (x, z, radius); battens: x of the strips behind
SIGNS = {
    'sign_dressing_gb': dict(seed=101, paint=dressing_gb, rows=[(-20.6, 20.2, 55.6, 60.9), (-19.6, 21.0, 49.7, 55.3, dict(tilt=-.5)), (-21.2, 18.6, 44.3, 49.2, dict(tilt=.6, broken=.35))], battens=(-15.5, 14.5), post=[(.5, 'rail', 1.45, 62.6)], holes=[(15.6, 58.4, .62)], age=.45),
    'sign_dressing_gb_b': dict(seed=102, paint=dressing_gb_b, rows=[(-20.2, 19.8, 49.4, 59.8, dict(split=2)), (-17.8, 18.6, 41.4, 46.9, dict(tilt=-1.8))], post=[(-1.0, 'round', 1.55, 61.5)], crook=.9, age=.35),
    'sign_mortars_gb': dict(seed=103, wood=.55, paint=mortars_gb, rows=[(-18.2, 18.2, 53.4, 60.2, dict(tilt=.15, **BOX)), (-18.2, 18.0, 43.6, 53.2, dict(tilt=-.1, **BOX))], battens=(-15.6, 15.6), post=[(0, 'rail', 1.5, 61.2)], extra=(lambda k, y: k.rope(-4.2, 4.2, 53.3, y, 2.0, 7),), age=.42, holes=[(-13.2, 46.6, .7)]),
    'sign_firetrench_gb': dict(seed=104, paint=fire_gb, rows=[(-20.4, 20.8, 52.6, 60.0, dict(ends=_pt(1, 21.2, 53.0, .62))), (-19.4, 20.8, 46.0, 52.2, dict(ends=_pt(1, 21.2, 53.0, .62), tilt=.4))], battens=(-11, 11.5), post=[(0, 'round', 1.6, 61.0)], age=.3, holes=[(-17.2, 49.0, .55)]),
    'sign_firetrench_gb_l': dict(seed=105, wood=.55, paint=fire_gb_l, rows=[(-20.6, 19.6, 50.8, 59.4, dict(broken=.3)), (-19.8, 20.8, 43.2, 50.4, dict(tilt=-1.0))], battens=(-9, 13), post=[(2.0, 'iron', 1.5, 62.5)], wire=(55.0, 47.4), age=.5),
    'sign_rear_gb': dict(seed=106, paint=rear_gb, rows=[(-20.0, 20.4, 52.9, 59.7), (-19.2, 19.2, 46.0, 52.5, dict(tilt=.9, split=2))], battens=(-12.5, 12.0), post=[(-.6, 'rail', 1.4, 61.6)], age=.35),
    'sign_rear_gb_l': dict(seed=107, paint=rear_gb_l, rows=[(-21.0, 20.2, 54.4, 59.6), (-20.6, 19.4, 47.8, 54.1, dict(tilt=-.5)), (-19.4, 20.6, 43.6, 47.4)], battens=(-13, 13.5), post=[(1.0, 'round', 1.5, 62.0)], age=.55),
    'sign_piccadilly': dict(seed=108, paint=piccadilly, main=1, rows=[(-21.6, 21.6, 51.2, 60.4, dict(split=1)), (-15.8, 13.8, 44.4, 49.6, dict(tilt=-3.4))], post=[(0, 'round', 1.6, 61.4)], age=.42, holes=[(-10.2, 57.6, .6), (12.6, 53.6, .5)]),
    'sign_danger': dict(seed=109, wood=.55, paint=danger, rows=[(-17.6, 18.0, 52.6, 60.0), (-18.4, 17.2, 46.8, 52.3, dict(tilt=1.2, broken=.4))], battens=(-10.5, 11), post=[(.4, 'round', 1.55, 61.0)], age=.4, holes=[(14.4, 56.0, .6), (-15.2, 50.4, .7), (4.4, 47.5, .5)]),
    'sign_blocked_gb': dict(seed=115, wood=.5, paint=blocked_gb, rows=[(-18.6, 17.4, 52.8, 59.8, dict(broken=.3)), (-17.4, 18.8, 47.2, 52.4, dict(tilt=-1.4)), (-16.0, 15.2, 43.6, 46.8, dict(tilt=.9))], battens=(-11, 10), post=[(-.6, 'round', 1.55, 60.8)], crook=.8, age=.5, holes=[(12.6, 57.4, .6), (-13.4, 49.0, .55)]),
    'sign_airfield_gb': dict(seed=110, paint=airfield_gb, rows=[(-21.4, 21.2, 56.6, 62.4, BOX), (-21.2, 21.6, 50.6, 56.4, BOX), (-21.6, 21.0, 44.8, 50.3, dict(jag=.08, split=1)), (-21.0, 21.4, 41.6, 44.6, BOX)], battens=(0,), post=[(-17.2, 'rail', 1.5, 63.4), (17.4, 'rail', 1.5, 63.0)], age=.30, mud=.5, lean=(.8, -.5), crook=.2),
    'sign_wood_gb': dict(seed=111, paint=wood_gb, rows=[(-20.0, 20.8, 47.2, 59.8, dict(waney=1.5, split=2, th=1.1, jag=.35))], post=[(.8, 'round', 1.7, 61.2)], crook=1.0, age=.3),
    'sign_sap_gb': dict(seed=112, paint=sap_gb, main=1, rows=[(-17.6, 17.2, 51.8, 60.4), (-14.2, 15.2, 43.8, 49.8, dict(mat='tin', th=.07, tilt=1.6, split=0, jag=.1, bow=.4))], post=[(0, 'rail', 1.5, 61.6)], age=.5),
    'sign_dressing_de': dict(seed=121, paint=dressing_de, rows=[(-21.0, 20.4, 53.2, 60.6), (-20.4, 20.8, 45.4, 52.8, dict(tilt=.4))], battens=(-10, 12), post=[(0, 'round', 1.6, 62.0)], age=.45, holes=[(17.4, 48.4, .6)]),
    'sign_dressing_de_b': dict(seed=122, paint=dressing_de_b, rows=[(-20.8, 20.6, 49.6, 58.0, dict(split=2, jag=.3)), (-15.0, 19.8, 44.6, 49.2, dict(tilt=-.9))], battens=(9,), post=[(-3.0, 'rail', 1.45, 60.6)], age=.35),
    'sign_mortars_de': dict(seed=123, wood=.55, paint=mortars_de, rows=[(-20.4, 20.4, 52.0, 59.8, BOX), (-20.4, 20.2, 46.8, 51.8, dict(tilt=.2, broken=.4))], battens=(-16.5, 16), post=[(.6, 'rail', 1.5, 61.0)], age=.4),
    'sign_firetrench_de': dict(seed=124, paint=fire_de, rows=[(-19.6, 20.4, 54.6, 60.0, dict(ends=_pt(1, 21.0, 54.3, .8))), (-20.4, 20.4, 49.0, 54.2, dict(ends=_pt(1, 21.0, 54.3, .8), tilt=-.3))], battens=(-12, 10), post=[(0, 'round', 1.6, 61.8)], age=.3, holes=[(10.8, 51.2, .5)]),
    'sign_firetrench_de_l': dict(seed=125, paint=fire_de_l, rows=[(-20.4, 20.0, 51.4, 59.4), (-19.2, 20.6, 44.2, 51.0, dict(tilt=.8, split=2))], battens=(-13, 12), post=[(1.2, 'rail', 1.45, 61.4)], age=.5),
    'sign_rear_de': dict(seed=126, wood=.55, paint=rear_de, rows=[(-20.4, 20.6, 52.6, 59.8), (-19.8, 19.8, 46.4, 52.3, dict(tilt=-.7))], battens=(-11.5, 13), post=[(0, 'round', 1.65, 61.4)], crook=.8, age=.4, holes=[(16.6, 57.2, .6)]),
    'sign_rear_de_l': dict(seed=127, paint=rear_de_l, rows=[(-20.6, 19.4, 51.6, 59.4, dict(split=2)), (-19.4, 20.2, 43.8, 51.2, dict(tilt=.6))], battens=(-14, 12.5), post=[(-.8, 'rail', 1.45, 62.2)], age=.35),
    'sign_unter_den_linden': dict(seed=128, paint=linden, main=1, rows=[(-21.4, 21.4, 51.0, 60.2, dict(split=1)), (-15.4, 17.0, 44.4, 48.8, dict(tilt=2.8))], post=[(0, 'round', 1.6, 61.8)], age=.42, holes=[(-17.4, 54.0, .55)]),
    'sign_achtung': dict(seed=129, paint=achtung, rows=[(-18.4, 18.0, 53.0, 60.2), (-17.6, 18.8, 47.0, 52.6, dict(tilt=-1.0))], battens=(-10, 11), post=[(0, 'rail', 1.45, 61.4)], age=.35, holes=[(15.2, 58.0, .6), (-14.6, 49.2, .6)]),
    'sign_blocked_de': dict(seed=134, paint=blocked_de, rows=[(-18.0, 18.6, 53.0, 60.0, dict(split=1)), (-19.0, 17.4, 46.4, 52.6, dict(tilt=1.6, broken=.35))], battens=(-9.5, 11.5), post=[(.8, 'rail', 1.45, 61.2)], age=.55, holes=[(-14.8, 56.8, .6), (13.8, 50.0, .7)]),
    'sign_airfield_de': dict(seed=130, paint=airfield_de, rows=[(-21.0, 21.4, 55.2, 62.2, BOX), (-21.4, 21.0, 49.4, 55.0, BOX), (-21.0, 21.2, 43.8, 49.1, dict(jag=.08, split=1))], battens=(0,), post=[(-17.0, 'round', 1.5, 63.6), (17.2, 'round', 1.5, 62.8)], age=.32, mud=.5, lean=(-.7, .4), crook=.3),
    'sign_wood_de': dict(seed=131, paint=wood_de, rows=[(-20.4, 20.2, 52.8, 59.8), (-19.6, 20.6, 47.4, 52.4, dict(tilt=.7, waney=.8))], battens=(-9.5, 11), post=[(-1.0, 'round', 1.65, 61.6)], crook=.9, age=.5),
    'sign_sap_de': dict(seed=132, paint=sap_de, rows=[(-19.8, 19.6, 51.8, 60.2, dict(split=2)), (-20.4, 19.2, 46.2, 51.4, dict(tilt=-.4))], battens=(-12, 12), post=[(0, 'rail', 1.5, 61.2)], age=.3),
    'tk_sign_gb_gas': dict(seed=141, paint=gas, th=.5, rows=[(-11.2, 10.8, 8.4, 13.2), (-10.6, 11.2, 4.3, 8.2), (-11.0, 10.6, .2, 4.1)], battens=(-7.6, 7.8), age=.45, lean=(1.2,)),
    'tk_sign_gb_gas_b': dict(seed=114, paint=gas_b, th=.5, rows=[(-11.0, 11.4, 6.6, 12.8, dict(split=2)), (-11.4, 10.6, .2, 6.3, dict(tilt=.9))], battens=(-7.2, 8.0), age=.3, lean=(-1.6,)),
    'tk_sign_gb_gas_c': dict(seed=143, wood=.55, paint=gas_c, th=.5, rows=[(-10.8, 11.0, 7.0, 13.2, dict(broken=.35)), (-11.2, 10.8, .2, 6.7)], battens=(-7.8, 7.2), age=.45, lean=(2.0,)),
    'tk_sign_gb_low': dict(seed=144, paint=low, th=.5, rows=[(-10.4, 10.0, .2, 8.0, dict(split=2))], battens=(-6.8, 6.6), age=.5, lean=(-1.4,)),
    'tk_sign_gb_low_b': dict(seed=145, paint=low_b, th=.5, rows=[(-10.2, 10.6, 3.2, 8.0), (-9.6, 10.0, .2, 2.9, dict(tilt=-1.2))], battens=(-6.4, 7.0), age=.3, lean=(1.8,)),
    'tk_sign_gb_low_c': dict(seed=113, wood=.55, paint=low_c, th=.5, rows=[(-10.6, 10.6, 5.7, 10.2), (-10.0, 10.8, .1, 5.4, dict(tilt=.8))], battens=(-7.0, 6.8), age=.42, lean=(-.8,)),
    'tk_sign_de_head': dict(seed=151, paint=head, th=.5, rows=[(-10.8, 10.4, 3.9, 8.6), (-10.2, 10.8, .2, 3.6, dict(tilt=.8))], battens=(-7.0, 7.2), age=.3, lean=(1.5,)),
    'tk_sign_de_head_b': dict(seed=152, paint=head_b, th=.5, rows=[(-10.6, 10.8, .2, 8.2, dict(split=2))], battens=(-6.6, 7.0), age=.48, lean=(-1.8,)),
    'tk_sign_de_head_c': dict(seed=153, paint=head_c, th=.5, rows=[(-11.4, 11.0, 4.5, 9.2, dict(jag=.25)), (-11.0, 11.6, .2, 4.2)], battens=(-7.6, 7.4), age=.3, lean=(.9,)),
    'tk_sign_de_dugout': dict(seed=154, paint=dugout, th=.5, rows=[(-10.6, 10.2, 8.9, 13.0), (-10.0, 10.8, 5.6, 8.6), (-10.8, 10.4, .2, 5.3, dict(broken=.3))], battens=(-7.0, 7.2), age=.48, lean=(-1.0,)),
}
SIDE = lambda n: 'signs_de' if int(SIGNS[n]['seed']) in range(121, 141) or SIGNS[n]['seed'] >= 151 else 'signs_gb'
NEW = [n for n in SIGNS if n.endswith(('_b', '_c')) or n.endswith('_l') or n.startswith('sign_rear')]      # names that the map did not have before 24 Dec 2026


def hulls(name, m, k):
    """two simple boxes: the boards and the post (hung boards have none, as before: solid 0)"""
    if name.startswith('tk_'): return []
    d = SIGNS[name]; zb = min(q[2] for q in d['rows']); V, A = m.V, m.A; out = [V[A[:, 2] > zb - .5]]
    for x, kind, rad, top in d['post']: q = V[(A[:, 2] < zb - 2) & (np.abs(A[:, 0] - x) < 4)] if False else V[(np.abs(A[:, 0] - x) < rad * 2.2) & ((A[:, 2] < zb) | (A[:, 1] > .5))]; out.append(q)
    return [np.array([[x, y, z] for x in (q[:, 0].min(), q[:, 0].max()) for y in (q[:, 1].min(), q[:, 1].max()) for z in (q[:, 2].min(), q[:, 2].max())]) for q in out]


if __name__ == '__main__':
    print(__doc__.split('\n')[0]); print('\n'.join('%-22s %s %s' % (n, SIDE(n), SIGNS[n]['paint'].__name__) for n in SIGNS))
