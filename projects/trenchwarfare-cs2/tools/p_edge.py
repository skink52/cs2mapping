"""Props for the land past the edge of play (24 Dec 2026): telegraph wires as a model of their own, a broken pole, cheap merged heaps and wire belts, a broken limber, the airfields' wind socks and strip markers.
AI-generated (Claude) for skink52.
Spec module like p_trenchlife.py; tools/build_step43.py builds and stages it. Every level of detail keeps the first one's charts (the atlas is shared), so parts are left out by keeping their charts and
dropping their faces. Triangles are few on purpose: these stand 1,000 to 10,000 u from the player and in the 3D skybox.
  te_wires        six wires over one span (256 u along +x), origin at the pole's insulators (146 u up): patch_dress pitches and stretches it between two upright poles
  te_wires_end    the same six wires shot through: they hang from the insulators to the ground
  te_pole_down    a pole snapped near the ground, its top lying beside it with the wires over it
  te_belt         a wire belt, 256 u long, two rows of stakes; te_belt_b the same shot about
  te_litter_a..c  planks and stakes, iron and a crate, splintered timber: heaps 60 to 130 u across
  te_limber       an ammunition limber on its side, a wheel off
  te_sock_gb/_de, te_mark_gb/_de, te_flare, te_roller"""
import math
import numpy as np
import geo
import shaders as S
from p_trenchlife import SPAN, WIRE_Z, telepole
from p_wreck import box
from noise import fbm

TOP = WIRE_Z[0]; INS = [(-21.0, 0.2), (-10.0, 0.2), (10.0, 0.2), (21.0, 0.2), (-15.0, WIRE_Z[1] - TOP + .2), (15.0, WIRE_Z[1] - TOP + .2)]


class Build:
    """collects parts; a part whose last level is lower than this one leaves only its charts"""
    def __init__(s, lod): s.lod = lod; s.m = geo.Mesh()
    def __call__(s, p, last=9, R=None, t=(0, 0, 0), k=1.0):
        if R is not None or any(t) or k != 1.0: p.transform(R, t, k)
        if s.lod <= last: s.m.add(p)
        else:
            s.m.charts += [dict(c) for c in p.charts]; s.m.parts += [dict(q, R=q['R'].copy(), o=q['o'].copy()) for q in p.parts]
        return p


def tb(pts, r, sides, mat, seed=0, caps=False, **kw): return geo.tube(np.asarray(pts, float), r, sides=sides, mat=mat, part=geo.frame(seed=seed, **kw), caps=caps)


def wires(lod=0, seed=41):
    r = np.random.RandomState(seed); b = Build(lod); n = (12, 6, 4)[lod]
    for k, (y, z) in enumerate(INS):
        sag = 9.0 + r.uniform(-1.5, 2.5); x = np.linspace(0, SPAN, n + 1); b(tb(np.stack([x, np.full_like(x, y), z - sag * 4 * x / SPAN * (1 - x / SPAN)], 1), .24 + .03 * lod, 3, 'wire', seed + k))
    return b.m


def wires_end(lod=0, seed=43):
    """each wire falls from its insulator in a slack curve; two reach the ground and curl there, the others hang short"""
    r = np.random.RandomState(seed); b = Build(lod); n = (10, 6, 4)[lod]
    for k, (y, z) in enumerate(INS):
        long_ = k in (0, 2, 5); L = r.uniform(70, 120) if long_ else r.uniform(16, 40); drop = 147. + z if long_ else r.uniform(60, 125); t = np.linspace(0, 1, n + 1); x = L * (1 - (1 - t) ** 2.2); zz = z - drop * t ** 1.7; yy = y + r.uniform(-14, 14) * t ** 1.5
        P = np.stack([x, yy, zz], 1)
        if long_: P = np.concatenate([P, P[-1] + np.array([[14 + 10 * a, 9 * math.sin(a * 2.1 + k), .6 + 2.2 * math.sin(a * 1.6)] for a in (.6, 1.4, 2.3)])])
        b(tb(P, .24 + .03 * lod, 3, 'wire', seed + k))
    return b.m


def pole_down(lod=0, seed=47):
    b = Build(lod); r = np.random.RandomState(seed)
    b(tb([(0, 0, -8), (.2, .1, 10), (.8, .3, 24)], [3.4, 3.2, 2.9], (9, 6, 4)[lod], 'wood', seed, caps=True, tone=.35))
    for k in range(5): a = k * 1.26 + .3; b(tb([(.7 + 1.7 * math.cos(a), .3 + 1.7 * math.sin(a), 22), (1.0 + 2.2 * math.cos(a), .4 + 2.2 * math.sin(a), 24 + r.uniform(4, 13))], [1.0, .12], 3, 'wood', seed + k, tone=.7), 1)
    top = telepole(0 if lod == 0 else 1, 41, False); keep = Build(0); keep.m = top
    # the upper 128 u: cut the pole itself off below 24 u by pressing what is under it onto the break
    top.V[:, 2] = np.maximum(top.V[:, 2], 24 + .9 * np.sin(top.V[:, 0] * 2.1) + .7 * np.cos(top.V[:, 1] * 2.7)); R = geo.rot('z', 11) @ geo.rot('y', 86) @ geo.rot('z', 24)
    top.recompute_normals(); top.transform(R, (0, 0, 0)); lo = top.V[:, 2].min(); top.transform(None, (6 - 24 * R[0, 2], 3 - 24 * R[1, 2], -lo - 2.2)); b(top)
    for k, y in enumerate((-20., -8., 9., 19.)):
        x0 = 118 - 24 + 4 * k; P = [(x0 + 18 * t + 7 * math.sin(3 * t + k), y * (1 - .3 * t) + 16 * math.sin(1.7 * t + 2 * k), 3 + 9 * abs(math.sin(2.3 * t + k)) * (1 - t / 3.2)) for t in np.linspace(0, 3, (10, 6, 4)[lod])]; b(tb(P, .26, 3, 'wire', seed + 20 + k))
    return b.m


def belt(lod=0, seed=5, shot=False):
    """two rows of stakes 256 u long, wires from row to row, loose loops on top; shot: gaps, leaning stakes, wires on the ground"""
    r = np.random.RandomState(seed); b = Build(lod); L = 256.0; N = 7; A = []
    for row, y0 in enumerate((-17., 17.)):
        for k in range(N):
            x = -L / 2 + L * (k + .5 * row) / N + r.uniform(-6, 6) + 8; y = y0 + r.uniform(-5, 5); h = r.uniform(34, 46); lean = r.uniform(-.12, .12, 2); down = shot and r.rand() < .42
            if down: lean = r.uniform(.6, 1.1) * np.array([math.cos(k * 2.4), math.sin(k * 2.4)]); h *= .6
            iron = r.rand() < .35; p = np.array([x + lean[0] * h, y + lean[1] * h, h]); b(tb([(x, y, -6), p], [1.5, 1.2] if not iron else [.8, .7], (5, 3, 3)[lod], 'iron' if iron else 'wood', seed + k + 10 * row, tone=.4)); A.append((x, y, p, row, k, down))
    f = lambda q, t: np.array([q[0], q[1], 0]) * (1 - t) + q[2] * t
    def strand(p, q, sag, s, last):
        n = (4, 2, 2)[lod]; t = np.linspace(0, 1, n + 1)[:, None]; P = p * (1 - t) + q * t; P[:, 2] = np.maximum(P[:, 2] - sag * 4 * (t * (1 - t))[:, 0], .6); b(tb(P, .3 + .08 * lod, 3, 'wire', s), last)
    for row in (0, 1):
        Q = [a for a in A if a[3] == row]
        for i, (p, q) in enumerate(zip(Q, Q[1:])):
            for j, h in enumerate((.95, .55, .25)):
                if shot and r.rand() < .45: continue
                strand(f(p, h), f(q, h), r.uniform(1, 5), seed + i * 3 + j, 9 if j == 0 else 1 if j == 1 else 0)
    Q0, Q1 = [a for a in A if a[3] == 0], [a for a in A if a[3] == 1]
    for i, (p, q) in enumerate(zip(Q0, Q1)):
        if not (shot and r.rand() < .5): strand(f(p, .95), f(q, .3), 3, seed + 60 + i, 9 if i % 2 == 0 else 1); strand(f(p, .3), f(q, .95), 3, seed + 70 + i, 1)
        if i + 1 < N and not (shot and r.rand() < .5): strand(f(q, .95), f(Q0[i + 1], .4), 3, seed + 80 + i, 1)
    for k in range(2 if shot else 3):              # a concertina lying in it
        x0 = -L / 2 + 30 + k * 82 + r.uniform(-10, 10); t = np.linspace(0, 1, (34, 18, 12)[lod]); a = t * 2 * math.pi * 3.5; R = 15 + 2 * np.sin(a * .7 + k); b(tb(np.stack([x0 + 64 * t + 4 * np.sin(a), R * np.cos(a) + r.uniform(-4, 4), np.maximum(R + R * np.sin(a) * .95 - 1, .5)], 1), .28 + .08 * lod, 3, 'wire', seed + 90 + k))
    return b.m


def wheel(lod, r=26., seed=0, broken=0):
    """an artillery wheel in few triangles: iron tyre over a wooden rim, twelve spokes, hub; lies in the x-z plane, centre at the origin"""
    b = Build(lod); g = np.random.RandomState(seed); n = (22, 14, 9)[lod]; a = np.linspace(0, 2 * math.pi, n + 1); miss = set(g.choice(12, broken, replace=False).tolist())
    for y0, y1, r0, r1, mat, last in ((-1.7, 1.7, r, r - .8, 'iron', 9), (-1.5, 1.5, r - .8, r - 3.6, 'wood', 1)):
        sec = [(r0, y0), (r0, y1), (r1, y1), (r1, y0), (r0, y0)]; P = np.array([[(q[0] * math.cos(t), q[1], q[0] * math.sin(t)) for q in sec] for t in a]); m = geo.surface(P, mat, geo.frame(seed=seed)); c = m.V[m.F].mean(1); d = c - np.stack([np.cos(np.arctan2(c[:, 2], c[:, 0])), 0 * c[:, 0], np.sin(np.arctan2(c[:, 2], c[:, 0]))], 1) * (r0 + r1) / 2
        if (m.face_normals() * d).sum(1).mean() < 0: m.F = m.F[:, ::-1]
        m.recompute_normals(angle=40); b(m, last)
    for k in range(12):
        t = 2 * math.pi * k / 12; q = np.array([math.cos(t), 0, math.sin(t)]); R = r - 3 if k not in miss else g.uniform(8, 13); b(tb([q * 4, q * R], [1.35, 1.0], (4, 3, 3)[lod], 'wood', seed + k), 9 if k % 2 == 0 else 1)
    h = geo.lathe([(.01, -6), (4.4, -6), (4.8, 0), (3.4, 6), (.01, 6)], (9, 6, 4)[lod], 'iron', geo.frame(seed=seed + 20)); b(h, 1, geo.rot('x', -90)); return b.m


def slab(L, W, T, mat, seed, R, t, bend=0.):
    """a board or sheet lying about: a box with two cuts along its length"""
    m = geo.surface(np.array([[(x, -W / 2, T / 2 + bend * math.sin(math.pi * (x / L + .5))), (x, W / 2, T / 2 + bend * math.sin(math.pi * (x / L + .5)))] for x in np.linspace(-L / 2, L / 2, 4)]), mat, geo.frame(seed=seed)); q = box(-L / 2, -W / 2, -T / 2, L / 2, W / 2, T / 2, mat, geo.frame(seed=seed)) if not bend else None
    if q is None: d = m.copy(); d.F = d.F[:, ::-1]; d.V[:, 2] -= max(T, .3); d.recompute_normals(); m.add(d)
    else: m = q
    if m.F.size and bend and m.face_normals()[:len(m.F) // 2, 2].mean() < 0: m.F = m.F[:, ::-1]; m.recompute_normals()
    return m.transform(R, t)


def bag(seed, t, yaw, k=1.0):
    r = np.random.RandomState(seed); m = geo.lathe([(.01, -9.5), (4.2, -9), (5.6, -5), (5.9, 0), (5.5, 5), (3.8, 8.6), (.01, 9.4)], 7, 'burlap', geo.frame(seed=seed)); m.transform(geo.rot('x', 90)); m.V[:, 2] = np.where(m.V[:, 2] < 0, m.V[:, 2] * .35, m.V[:, 2] * .7) + 2.0; m.V += .5 * np.sin(m.V[:, ::-1] * .7 + seed); m.recompute_normals(angle=80); return m.transform(geo.rot('z', yaw), t, k)


def litter(kind, lod=0, seed=0):
    r = np.random.RandomState(seed + 7 * ord(kind)); b = Build(lod); rz = lambda a: geo.rot('z', a); E = geo.euler; u = r.uniform
    if kind == 'a':
        for k in range(7): L = u(34, 72); b(slab(L, u(5, 8), 1.4, 'wood', seed + k, E(u(0, 360), u(-9, 9), u(-8, 8)), (u(-34, 34), u(-26, 26), .9 + .9 * k * (k < 4))), 9 if k < 4 else 1)
        for k in range(6): a = u(0, 6.28); x, y = 44 * math.cos(k * 1.05), 34 * math.sin(k * 1.05); h = u(18, 40); b(tb([(x, y, -5), (x + h * .5 * math.cos(a), y + h * .5 * math.sin(a), h)], [1.7, 1.2], (5, 3, 3)[lod], 'wood', seed + 20 + k, caps=True, tone=.4), 9 if k < 3 else 1)
        for k in range(6): b(bag(seed + k, (u(-46, 46), u(-36, 36), 0), u(0, 360), u(.9, 1.15)), 9 if k < 2 else 1 if k < 4 else 0)
    if kind == 'b':
        for k in range(3): b(slab(u(52, 70), u(26, 32), .3, 'rust', seed + k, E(u(0, 360), (4, -7, 11)[k], (3, 9, -5)[k]), ((-26, 8, 24)[k], (14, -20, 2)[k], (1.2, 3.0, 5.5)[k]), bend=(3.5, -1.5, 2.5)[k]))
        q = Build(lod); q(box(-20, -11, 0, 20, 11, 15, 'crate', geo.frame(seed=seed + 5)))
        b(q.m, R=E(38, -14, 9), t=(38, 30, -3)); w = wheel(lod, 24, seed + 3, broken=6); b(w, 9, geo.rot('z', 40) @ geo.rot('x', 74), (-34, -20, 5))
        for k in range(4): x, y = u(-52, 52), u(-40, 40); a = u(0, 6.28); h = u(20, 34); b(tb([(x, y, -4), (x + .3 * h * math.cos(a), y + .3 * h * math.sin(a), h)], .8, 3, 'iron', seed + 30 + k), 9 if k < 2 else 1)
        for k in range(4): b(slab(u(24, 48), 5, 1.4, 'wood', seed + 40 + k, E(u(0, 360), u(-12, 12), 0), (u(-44, 44), u(-36, 36), 1.2)), 1)
    if kind == 'c':
        for k in range(4): a = u(0, 360); L = u(50, 105); b(tb([(-L / 2, 0, 0), (0, u(-3, 3), 1.2), (L / 2, u(-5, 5), 0)], [5.6 - k, 4.6 - k, 3.0 - .6 * k], (8, 5, 4)[lod], 'bark', seed + k, caps=True), R=E(a, u(-5, 5)), t=(u(-22, 22), u(-22, 22), 3.8 - .5 * k), last=9 if k < 3 else 1)
        for k in range(9): a = u(0, 6.28); x, y = u(-46, 46), u(-40, 40); L = u(18, 44); b(tb([(x, y, 0), (x + .5 * L * math.cos(a), y + .5 * L * math.sin(a), u(5, 16)), (x + L * math.cos(a + .3), y + L * math.sin(a + .3), u(2, 24))], [1.6, 1.0, .25], (4, 3, 3)[lod], 'bark', seed + 20 + k), 9 if k < 3 else 1 if k < 6 else 0)
    return b.m


def limber(lod=0, seed=9):
    """a field gun limber: ammunition box between two wheels with a pole, tipped on its left side, the left wheel lying apart"""
    b = Build(lod); q = Build(lod); q(box(-17, -24, 24, 17, 24, 50, 'khaki', geo.frame(seed=seed, panel_u=16.))); q(slab(36, 50, 1.6, 'khaki', seed + 1, geo.rot('y', -62), (-21, 0, 66)), 1)
    for y in (-15, 15): q(tb([(-26, y, 24), (30, y, 24)], 2.0, 4, 'khaki', seed + 2), 1)
    q(tb([(0, -34, 26), (0, 34, 26)], 2.2, (6, 4, 4)[lod], 'iron', seed + 3)); q(tb([(16, 0, 24), (70, 2, 20), (128, 0, 14)], [2.6, 2.2, 1.6], (6, 4, 3)[lod], 'wood', seed + 4, caps=True)); q(tb([(116, -26, 15), (116, 26, 15)], 1.3, 4, 'wood', seed + 5), 1)
    for k, x in enumerate((-9, 0, 9)):
        for j, z in enumerate((31, 42)): q(geo.lathe([(.01, 0), (3.0, 0), (3.0, 1.2), (.01, 1.2)], 7, 'brass', geo.frame(seed=seed + 6 + k)), 0, geo.rot('y', -90), (-17.2, -14 + 9 * k + 4 * j, z))
    w = wheel(lod, 26, seed + 20, broken=2); q(w, t=(0, 32, 26)); b(q.m, R=geo.rot('z', 8) @ geo.rot('x', 58), t=(0, 14, 6)); lo = b.m.V[:, 2].min(); b.m.V[:, 2] -= lo + 5
    b(wheel(lod, 26, seed + 30, broken=4), R=geo.rot('z', 60) @ geo.rot('x', 82), t=(-40, -46, 3.5)); b(slab(44, 7, 1.4, 'wood', seed + 40, geo.euler(140, 6), (38, -36, 1)), 1); b(slab(30, 7, 1.4, 'wood', seed + 41, geo.euler(20, -8), (-58, 8, 1.5)), 1)
    return b.m


def sock(side, lod=0):
    """a mast 190 u high with guy ropes and a wind sock, half filled, blowing along +x"""
    s = 60 + (side == 'de'); b = Build(lod); H = 186.; de = side == 'de'; b(tb([(0, 0, -8), (0, 0, 90), (.4, 0, H + 4)], [2.6, 2.2, 1.5], (9, 5)[lod], 'wood' if not de else 'tar', s, caps=True, tone=.6))
    for k in range(3): a = 2.1 * k + .5; b(tb([(0, 0, 118), (74 * math.cos(a), 74 * math.sin(a), 0)], .3, 3, 'rope', s + k)); b(tb([(70 * math.cos(a), 70 * math.sin(a), 7), (78 * math.cos(a), 78 * math.sin(a), -5)], 1.2, 4, 'wood', s + 5 + k, tone=.4), 0)
    n = 6 if de else 7; L = 74. if de else 62.; sides = (12, 7)[lod]; t = np.linspace(0, 1, n + 1); cx = 4 + L * t * (1 - .12 * t); cz = H - 8 - (17 if de else 24) * t ** 1.7; rad = 9.5 * (1 - .52 * t) * (1 + .05 * np.sin(9 * t)); cy = 2.0 * np.sin(4 * t); th = np.linspace(0, 2 * math.pi, sides + 1)
    for i in range(n):
        P = np.array([[(cx[j], cy[j] + rad[j] * math.cos(a), cz[j] + rad[j] * math.sin(a) * (1 - .25 * t[j])) for j in (i, i + 1)] for a in th]); mat = ('red' if i % 2 == 0 else 'white') if de else 'white' if i < 5 else 'blue'; q = geo.surface(P, mat, geo.frame(seed=s))
        if (np.einsum('ij,ij->i', q.face_normals(), q.V[q.F].mean(1) - [cx[i:i + 2].mean(), 0, cz[i:i + 2].mean()])).mean() < 0: q.F = q.F[:, ::-1]
        q.recompute_normals(angle=60); b(q); r_ = q.copy(); r_.F = r_.F[:, ::-1]; r_.N = -r_.N; b(r_)
    ring = [(cx[0], 9.7 * math.cos(a), cz[0] + 9.7 * math.sin(a)) for a in th]; b(tb(ring, .5, (4, 3)[lod], 'iron', s)); b(tb([(0, 0, H - 8), (4, 9, H - 8)], .5, 3, 'iron', s), 0); b(tb([(0, 0, H - 8), (4, -9, H - 8)], .5, 3, 'iron', s), 0)
    return b.m


def mark(side, lod=0):
    """a strip marker: British a low whitewashed board tent, German a stake with a red and white pennant"""
    b = Build(lod)
    if side == 'gb':
        for k, a in enumerate((52, -52)): b(slab(40, 15, 1.2, 'lime', 70 + k, geo.rot('z', 0) @ geo.rot('x', a), (0, -4.4 if a > 0 else 4.4, 5.4)))
        for x in (-16, 16): b(tb([(x, -9, -2), (x, 0, 11.5)], .9, 3, 'wood', 72), 0)
    else:
        b(tb([(0, 0, -7), (.6, 0, 44)], [1.3, 1.0], (6, 3)[lod], 'wood', 75, caps=True, tone=.6))
        v = lambda x: (.8 * math.sin(x * .3), 38.5 - .10 * x, 5.4 - .20 * x)          # sideways, middle, half height
        for k, (x0, x1) in enumerate(((.6, 8.5), (8.5, 16.5), (16.5, 25.5))):
            P = np.array([[(x, v(x)[0], v(x)[1] + v(x)[2]), (x, v(x)[0], v(x)[1] - v(x)[2])] for x in (x0, x1)]); q = geo.surface(P, 'red' if k % 2 == 0 else 'white', geo.frame(seed=76)); b(q); r_ = q.copy(); r_.F = r_.F[:, ::-1]; r_.N = -r_.N; b(r_)
    return b.m


def flare(lod=0):
    """a landing flare: a cut-down petrol tin with sand and a charred wad, black round the rim"""
    b = Build(lod); b(box(-5.5, -4, -1, 5.5, 4, 8.5, 'tin', geo.frame(seed=81))); b(geo.lathe([(.01, 8.5), (3.2, 8.5), (2.6, 10.2), (.01, 10.8)], 6, 'char', geo.frame(seed=82)), 0); b(tb([(-5, 0, 8.5), (-3, 0, 14), (3, 0, 14), (5, 0, 8.5)], .3, 3, 'iron', 83), 0); return b.m


def roller(lod=0, seed=88):
    """a hand-drawn field roller for the strip: iron drum, wooden frame and shafts"""
    b = Build(lod); d = geo.lathe([(.01, -26), (14, -26), (14.4, -24), (14.4, 24), (14, 26), (.01, 26)], (18, 10)[lod], 'rust', geo.frame(seed=seed)); d.transform(geo.rot('x', 90), (0, 0, 13.6)); b(d)
    for y in (-29.5, 29.5): b(box(-18, y - 1.6, 11.8, 20, y + 1.6, 15.6, 'wood', geo.frame(seed=seed + 1)))
    b(box(17, -31, 11.4, 21, 31, 15.8, 'wood', geo.frame(seed=seed + 2)))
    for y in (-10, 10): b(tb([(20, y, 14), (64, y, 9), (96, y * .8, 2)], [1.7, 1.6, 1.4], (6, 4)[lod], 'wood', seed + 3, caps=True))
    b(tb([(88, -14, 4.6), (88, 14, 4.6)], 1.2, (6, 4)[lod], 'wood', seed + 5, caps=True)); return b.m


def specs():
    C = S._c; flat = lambda c, rgb, rough=.9: dict(color=np.tile(C(*rgb), (c.n, 1)) * (.85 + .3 * fbm(c.P[:, 0] * .3, c.P[:, 1] * .3, c.P[:, 2] * .3, 3, seed=9)[:, None]).astype(np.float32), rough=np.full(c.n, rough, np.float32), metal=np.zeros(c.n, np.float32), height=np.zeros(c.n, np.float32))
    from p_trenchlife import specs as TL; tl = TL()['tl_telepole']['shaders']; cloth = lambda *rgb: lambda c: S.canvas(c, base=C(*rgb), mud_top=0, stains=.8)
    sh = dict(tl, wire=S.wire, iron=lambda c: S.rust_steel(c, mud_top=6), rust=lambda c: S.rust_steel(c, mud_top=4, burnt=.3), wood=lambda c: S.wood(c, mud_top=10, wet=.4), crate=lambda c: S.wood(c, base=C(.36, .31, .20), mud_top=8, wet=.4), bark=S.bark, burlap=S.burlap,
              khaki=lambda c: S.painted_steel(c, C(.30, .29, .18), chip=.35, mud_top=26), brass=S.brass, tar=lambda c: S.wood(c, base=C(.20, .17, .14), mud_top=8), rope=lambda c: S.canvas(c, base=C(.50, .43, .30), mud_top=0), white=cloth(.72, .69, .60), red=cloth(.46, .11, .08), blue=cloth(.13, .17, .28),
              lime=lambda c: S.wood(c, base=C(.70, .68, .62), mud_top=7, wet=.2), tin=lambda c: S.painted_steel(c, C(.24, .23, .17), chip=.5, mud_top=2), char=lambda c: flat(c, (.03, .027, .025)))
    T = dict(two=[0., 5.], three=[0., 3.75, 10.])      # x 16 (modelio.LOD_SCALE): the switches lie about 900 and 2,300 u away at 1080p
    def sp(fn, size, n, surf='wood', metal=True, th=None, **kw): return dict(lods=[fn(k) for k in range(n)], lod_thresholds=th or (T['three'] if n == 3 else T['two']), size=size, ground=0.0, metal=metal, shaders=sh, surface=surf, hulls=[], res=.5, **kw)
    return dict(te_wires=sp(wires, 256, 3, 'metal', th=[0., 3.75, 12.5]), te_wires_end=sp(wires_end, 256, 3, 'metal', th=[0., 3.75, 12.5]), te_pole_down=sp(pole_down, 512, 2), te_belt=sp(lambda k: belt(k, 5), 512, 3), te_belt_b=sp(lambda k: belt(k, 6, True), 512, 3), te_litter_a=sp(lambda k: litter('a', k), 512, 3), te_litter_b=sp(lambda k: litter('b', k), 512, 3),
                te_litter_c=sp(lambda k: litter('c', k), 512, 3), te_limber=sp(limber, 1024, 3), te_sock_gb=sp(lambda k: sock('gb', k), 1024, 2), te_sock_de=sp(lambda k: sock('de', k), 1024, 2), te_mark_gb=sp(lambda k: mark('gb', k), 256, 2), te_mark_de=sp(lambda k: mark('de', k), 256, 2), te_flare=sp(flare, 256, 2, 'metal'), te_roller=sp(roller, 512, 2))


if __name__ == '__main__':
    for n, s in specs().items(): print('%-14s %s  %s %s' % (n, [m.tri_count() for m in s['lods']], *(v.round(0).tolist() for v in s['lods'][0].bounds())), len({len(m.charts) for m in s['lods']}) == 1)
