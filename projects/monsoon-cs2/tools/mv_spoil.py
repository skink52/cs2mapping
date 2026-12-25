"""Playtest 9b (lane camps_guns; skink52: "the mortar mounds are still unnaturally geometric - need a more natural / wartime option"): what a
gun crew's digging really leaves, in place of the swept rings of earth (World.berm_arc) round the PAVN launchers, the munition bays and
the anti-air gun.

heap()          one bank of spoil: a crooked ridge that thins out at both ends, shovelled up unevenly (its line, width, height and crest all
                wander), steeper on the side it was thrown from, slumped on the other, clods on it, trodden mud with grass only on the old
                outer side. A closed mesh on the terrain's own blend (mv_vignette.bank_mat). Under H_MAX u high and never steeper than about
                40 deg: it is walked over, so nothing here can trap anyone and nothing needs a player clip
boards(), logs  planks trodden into the mud, a revetment of short logs held by stakes on the inner side of a heap
launcher_pit()  the three Grad-P launchers: two or three heaps, never the same, the gun open at the back and between them (no sandbags: skink52
                wants no more of those here)
bay()           a munition bay: a horseshoe in three uneven dumps with its mouth to the hut, logs and boards inside
aa_stand()      the ZPU-4: shallow spoil on the valley side

Angles are degrees, `rel` ones from the gun's own direction. Each heap draws from a stream seeded by its place: nothing else on the map
moves. W.berms gets an arc per heap (the kit and the walls keep off it). Not seen in game."""
import math
import numpy as np
import layout as L
from noise import fbm

H_MAX = 34.0
STEP = 9.0


def _PL():
    import mv_places as MP
    return MP


def _n(x, y, seed, k):
    """soft noise -1..1 at a wave length of about k u"""
    return np.clip(np.asarray(fbm(np.asarray(x, float) / k, np.asarray(y, float) / k, np.zeros_like(np.asarray(x, float)), 3, seed=seed), float) * 2.2, -1.0, 1.0)


def heap(W, cx, cy, a0, a1, r, h, w_in, w_out, seed, grass=0.5):
    """a heap along the arc a0..a1 (world degrees) at about r from (cx, cy), about h high; w_in / w_out: the foot's reach to the inside / outside"""
    MP = _PL(); import mv_vignette as VIG
    rg = np.random.RandomState(seed); n = max(6, int(math.radians(a1 - a0) * r / STEP)); u = np.linspace(0.0, 1.0, n + 1); th = np.radians(a0 + (a1 - a0) * u)
    ph = rg.uniform(0, 6.28, 6); s = u * math.radians(a1 - a0) * r
    wob = lambda k, l: math.sin(1.0) * 0.0 + np.sin(s / l * 6.283 + ph[k])                    # slow swings along the bank
    rr = r + 9.0 * wob(0, 170.0) + 5.0 * wob(1, 71.0)
    taper = np.clip(np.minimum(u, 1.0 - u) * (a1 - a0) * math.radians(1.0) * r / rg.uniform(58.0, 84.0), 0.0, 1.0); taper = np.sin(taper * math.pi / 2.0) ** 0.8
    top = h * (0.80 + 0.17 * wob(2, 118.0) + 0.10 * wob(3, 47.0)) * taper
    wi = w_in * (0.95 + 0.16 * wob(4, 96.0)) * (0.35 + 0.65 * taper); wo = w_out * (0.95 + 0.20 * wob(5, 133.0)) * (0.35 + 0.65 * taper)
    wi = np.maximum(wi, top * 2.15); wo = np.maximum(wo, top * 2.3)                          # nowhere steeper than a man walks up (45 deg)
    q = np.array([-1.0, -0.74, -0.48, -0.24, 0.0, 0.2, 0.42, 0.64, 0.84, 1.0]); m = len(q)     # across: -1 = inner foot, 1 = outer foot
    prof = np.where(q < 0, 0.5 + 0.5 * np.cos(math.pi * np.abs(q) ** 1.05), 0.5 + 0.5 * np.cos(math.pi * np.abs(q) ** 0.92)); prof[[0, -1]] = 0.0; V = []
    X = np.zeros((n + 1, m)); Y = X.copy(); Hh = X.copy()
    for j in range(m):
        d = rr + np.where(q[j] < 0, q[j] * wi, q[j] * wo); X[:, j] = cx + d * np.cos(th); Y[:, j] = cy + d * np.sin(th); Hh[:, j] = top * prof[j]
    body = np.minimum(1.0, Hh / max(h * 0.45, 1.0)); Hh = Hh + body * (2.6 * _n(X, Y, seed % 97, 46.0) + 1.1 * _n(X, Y, seed % 89 + 7, 21.0)); Hh = np.clip(Hh, 0.0, H_MAX)
    G = np.asarray(L.height(X.ravel(), Y.ravel()), float).reshape(X.shape); Z = G + Hh
    Z[:, 0] = G[:, 0] - 1.5; Z[:, -1] = G[:, -1] - 1.5; Z[0] = np.minimum(Z[0], G[0] - 1.5); Z[-1] = np.minimum(Z[-1], G[-1] - 1.5)
    # a closed solid: the skin, and a flat-ish floor 14 u under the ground
    N = (n + 1) * m; idx = lambda i, j: i * m + j
    v = [(float(X[i, j]), float(Y[i, j]), float(Z[i, j])) for i in range(n + 1) for j in range(m)] + [(float(X[i, j]), float(Y[i, j]), float(G[i, j]) - 14.0) for i in range(n + 1) for j in range(m)]
    f = []
    for i in range(n):
        for j in range(m - 1):
            a, b, c, d = idx(i, j), idx(i + 1, j), idx(i + 1, j + 1), idx(i, j + 1)            # i runs ccw, j outward: seen from above a d c b is ccw
            if (Z[i, j] + Z[i + 1, j + 1] >= Z[i + 1, j] + Z[i, j + 1]): f += [[a, d, c], [a, c, b]]
            else: f += [[a, d, b], [d, c, b]]
            f.append([a + N, b + N, c + N, d + N])
    for i in range(n): f += [[idx(i, 0), idx(i + 1, 0), idx(i + 1, 0) + N, idx(i, 0) + N], [idx(i + 1, m - 1), idx(i, m - 1), idx(i, m - 1) + N, idx(i + 1, m - 1) + N]]
    for j in range(m - 1): f += [[idx(0, j + 1), idx(0, j), idx(0, j) + N, idx(0, j + 1) + N], [idx(n, j), idx(n, j + 1), idx(n, j + 1) + N, idx(n, j) + N]]
    key = {(round(a, 2), round(b, 2)): float(g) for a, b, g in zip(X.ravel(), Y.ravel(), G.ravel())}

    def paint(p):
        out = math.hypot(p[0] - cx, p[1] - cy) - r; z = p[2] - key.get((round(float(p[0]), 2), round(float(p[1]), 2)), p[2]); t = min(max(out / max(w_out, 1.0), -1.0), 1.0)
        nz = 0.24 * math.sin(p[0] * 0.063 + ph[0]) * math.sin(p[1] * 0.071 + ph[1]) + 0.12 * math.sin(p[0] * 0.17 - p[1] * 0.13)
        return min(0.9, max(0.03, 0.10 + grass * max(t, 0.0) * 0.9 + 0.05 * (z < 5.0) + nz * (0.4 + max(t, 0.0))))
    mat = VIG.bank_mat(W, MP.TER)
    e = W.shape((v, f, [mat] * len(f)), smoothing=70.0, uvmap=lambda vv, ff: [[(vv[i][0] / 256.0, -vv[i][1] / 256.0) for i in fc] if abs(MP.P.newell(vv, fc)[2]) > 1e-6 else
                                                                       [((vv[i][0] + vv[i][1]) / 256.0, vv[i][2] / 256.0) for i in fc] for fc in ff], paint=paint)
    W.berms.append((cx, cy, r + (w_out - w_in) / 2.0, (w_in + w_out) / 2.0, a0, a1)); return e


def boards(W, at, yaw, n, seed, length=62.0):
    """n planks laid side by side across a trodden spot, none quite straight, trodden in to 0.6-0.9 u over the mud (a seat stands on two of them:
    the hull test starts 1 u up)"""
    MP = _PL(); import mv_perimeter as MPR
    rg = np.random.RandomState(seed); sh = []
    for k in range(n):
        x, y = MP.local(at[0], at[1], yaw, (k - (n - 1) / 2.0) * 15.0 + rg.uniform(-0.8, 0.8), rg.uniform(-6, 6)); l = length * rg.uniform(0.8, 1.05) / 2.0; g = MP.gz(x, y)
        sh.append(MP.P.rotate_z(MP.P.box((x - 5.2, y - l, g - 1.6), (x + 5.2, y + l, g + 0.55 + rg.uniform(0, 0.35)), mat=MP.TIMBER), yaw + rg.uniform(-3, 3), (x, y, 0.0)))
    W.shape(MP.P.merge(*sh), uvmap=MPR.trim_uvs)


def log_face(W, cx, cy, a, r, span, h, seed):
    """a short revetment on the inner side of a heap: logs one on the other along the chord at bearing a, r out, held by three stakes"""
    MP = _PL(); import mv_perimeter as MPR
    rg = np.random.RandomState(seed); c, s = math.cos(math.radians(a)), math.sin(math.radians(a)); at = lambda t, o: (cx + c * (r + o) - s * t, cy + s * (r + o) + c * t)
    P = MPR.Poles(rg); z = 5.0
    g = min(MP.gz(*at(t, 0.0)) for t in (-span / 2.0, 0.0, span / 2.0))
    while z < h:
        t0, t1 = -span / 2.0 + rg.uniform(-9, 9), span / 2.0 + rg.uniform(-9, 9); P.log([(*at(t0, 0.0), g + z), (*at((t0 + t1) / 2.0, rg.uniform(-0.8, 0.8)), g + z), (*at(t1, 0.0), g + z - rg.uniform(0, 0.8))], 5.4 + rg.uniform(-0.5, 0.9)); z += 10.4
    for t in (-span * 0.36, span * 0.03, span * 0.38): x, y = at(t + rg.uniform(-4, 4), -9.0); P.post(x, y, MP.gz(x, y) - 9.0, g + z - 4.0 + rg.uniform(-4, 6), 3.2, 3.0)
    P.put(W, 'spoil logs')
    x, y = at(0.0, -4.0); W.PL.add(dict(c=(x, y), h=(span / 2.0 + 6.0, 11.0), a=math.radians(a + 90.0), z=(g - 4.0, g + z + 4.0), model='spoil logs.vmdl'))


def _clear(W, cx, cy, a0, a1, r, w_in, w_out):
    """the longest part of the arc whose bank stands in nothing recorded and in no world mesh -> (a0, a1) or None"""
    MP = _PL(); n = max(4, int((a1 - a0) / 4.0)); ok = []
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n); g = 0
        for d in (-w_in * 0.7, 0.0, w_out * 0.7):
            x, y = cx + (r + d) * math.cos(a), cy + (r + d) * math.sin(a); z = MP.gz(x, y)
            if W.free_solid(x, y, 12.0, h=40.0, ignore=('keepout/pit',)) and float(L.slope(x, y)) < 16.0: g += 1
        ok.append(g == 3)
    best = None; i = 0
    while i <= n:
        if not ok[i]: i += 1; continue
        j = i
        while j < n and ok[j + 1]: j += 1
        if best is None or j - i > best[1] - best[0]: best = (i, j)
        i = j + 1
    if best is None or math.radians((best[1] - best[0]) * (a1 - a0) / n) * r < 70.0: return None
    return a0 + (a1 - a0) * best[0] / n, a0 + (a1 - a0) * best[1] / n


# per launcher: heaps (rel0, rel1, r, h, w_in, w_out), the log faces (rel, r, span, h) and the boards (rel, r, turn, planks)
PITS = [
    (((22.0, 118.0, 128.0, 25.0, 34.0, 52.0), (-88.0, -34.0, 121.0, 17.0, 30.0, 40.0), (141.0, 174.0, 150.0, 14.0, 26.0, 30.0)), ((64.0, 93.0, 72.0, 20.0),), ((-168.0, 92.0, 82.0, 4), (112.0, 66.0, 24.0, 3))),
    (((14.0, 86.0, 124.0, 22.0, 32.0, 46.0), (104.0, 138.0, 134.0, 16.0, 28.0, 34.0)), ((48.0, 90.0, 64.0, 18.0),), ((172.0, 88.0, 96.0, 4),)),
    (((-70.0, 4.0, 131.0, 24.0, 34.0, 50.0), (58.0, 96.0, 122.0, 15.0, 27.0, 36.0), (-124.0, -92.0, 142.0, 15.0, 26.0, 34.0)), ((-38.0, 97.0, 66.0, 20.0),), ((-172.0, 90.0, 88.0, 4), (88.0, 62.0, 16.0, 3))),
]


def launcher_pit(W, k, g, yaw, ea):
    """launcher k of layout.camp()['rockets'] at g, laid on yaw; ea: toward the camp's centre (kept open to walk)"""
    MP = _PL(); heaps, logs, brd = PITS[k % len(PITS)]; n = 0
    for i, (a0, a1, r, h, wi, wo) in enumerate(heaps):
        q = _clear(W, g[0], g[1], yaw + a0, yaw + a1, r, wi, wo)
        if q is None: print('  spoil: launcher %d heap %d left out (no room)' % (k + 1, i + 1)); continue
        heap(W, g[0], g[1], q[0], q[1], r, h, wi, wo, 6100 + 17 * k + i, grass=0.55 - 0.12 * i); n += 1
        for (a, rl, span, hl) in logs:
            if q[0] + 14.0 < yaw + a < q[1] - 14.0: log_face(W, g[0], g[1], yaw + a, rl, span, hl, 6400 + k)
    for i, (a, r, t, m) in enumerate(brd): boards(W, L.pol(g, r, yaw + a), yaw + a + t, m, 6500 + 10 * k + i)
    # what stands in the lee of it: an emptied case, cut branches laid on the front bank
    a0 = heaps[0]; x, y = L.pol(g, a0[2] + a0[5] * 0.45, yaw + (a0[0] + a0[1]) / 2.0)
    for j, da in enumerate((-19.0, 6.0, 24.0)):
        x, y = L.pol(g, a0[2] + a0[5] * (0.5 + 0.12 * j), yaw + (a0[0] + a0[1]) / 2.0 + da)
        W.prop(None, x, y, MP.gz(x, y) + 2.0, 70.0 * j + 31.0 * k, stock=(MP.S.FERNS + MP.S.TARO)[(j + k) % len(MP.S.FERNS)], solid='0', reg=False, scale=0.8 + 0.1 * j)
    print('  spoil: launcher %d at (%.0f, %.0f): %d heaps' % (k + 1, g[0], g[1], n))


def bay(W, k, at, r, ea, h):
    """a munition bay: three dumps round the crates, the mouth (toward ea) open"""
    rg = np.random.RandomState(6700 + int(abs(at[0] * 3 + at[1])) % 900); j = lambda s: rg.uniform(-s, s)
    for i, (a0, a1, dr, k_) in enumerate(((44.0, 128.0, 4.0, 0.92), (118.0, 236.0, 10.0, 1.0), (229.0, 309.0, 2.0, 0.78))):
        heap(W, at[0], at[1], ea + a0 + j(9), ea + a1 + j(9), r + dr + j(4), min(h * k_ * rg.uniform(0.88, 1.0), H_MAX), 32.0, 44.0 + j(6), 6700 + int(abs(at[0])) % 500 + i, grass=0.6)
    boards(W, L.pol(at, r - 12.0, ea + j(6)), ea + 90.0 + j(8), 4, 6900 + int(abs(at[1])) % 90)


def aa_stand(W, at, yaw):
    """the ZPU-4's stand: two shallow banks on the valley side (the gun turns and fires over them), boards behind the seat"""
    for i, (a0, a1, r, h) in enumerate(((8.0, 74.0, 158.0, 17.0), (-66.0, -20.0, 150.0, 13.0))):
        q = _clear(W, at[0], at[1], yaw + a0, yaw + a1, r, 30.0, 44.0)
        if q: heap(W, at[0], at[1], q[0], q[1], r, h, 30.0, 44.0, 7100 + i, grass=0.45)
    boards(W, L.pol(at, 150.0, yaw + 180.0), yaw + 90.0, 4, 7150)
