"""mg_monsoon: the broken crown of a karst tower or boulder (playtest 14; mv_karst.finish calls it).  AI-generated (Claude) for skink52.

Real towers (Guilin, Ha Long, Phang Nga) keep fluted walls almost to the top and end in a blunt, broken, off-centre crown. Nobody may stand on ours
(CS2: steeper than 45.6 degrees), so every face is at least MIN degrees steep and the shape is what that leaves room for:
  - the wall's top ring goes on as 3 storeys: slabs of its own shape, a steep riser (60-80) and a short leaning shelf (50-56) each, dipping strata;
  - on them a narrow block with a cliff round it, 20 to 30 % off the axis: the highest peak. On the side it leans to the wall runs almost straight up to it;
  - one or two lower pinnacles on the ridge that leads back over the axis, each a separate stone GAP u in front of the block. A box 32 u wide does not fit in
    that notch. (A wide saddle between two peaks always holds a flat-bottomed box: whatever its slopes, it rests on the two ridges and nothing drains it.)
  - blunt ends: a knob 2 x KNOB u across, on which only a box can balance; mv_karst.tip_pushes puts a trigger_push on each.
Every number is drawn from the rock's own seed: no two alike. crown() draws until a box dropped anywhere on it slides off (rests()): at first as rough as the wall,
then calmer."""
import math
import numpy as np
from noise import fbm, smoothstep

MIN, KNOB, GAP = 52.5, 8.0, 18.0
cot = lambda a: 1.0 / math.tan(math.radians(a))


def _poly(rng, th, m, lo, hi, dirn=0.0, stretch=1.0):
    """radius of an irregular m-sided polygon at angles th, about 1 on average, longer along dirn"""
    a = (np.arange(m) + rng.uniform(-0.28, 0.28, m)) * 2 * np.pi / m + rng.uniform(0, 6.28); d = rng.uniform(lo, hi, m)
    dl = (th[..., None] - a + np.pi) % (2 * np.pi) - np.pi; q = np.where(np.abs(dl) < 1.2, d / np.maximum(np.cos(np.clip(dl, -1.2, 1.2)), 0.36), 9.0).min(-1)
    q = np.minimum(q, 1.35 * hi) * (1 + (stretch - 1) * np.abs(np.cos(th - dirn))); return q


def need(zs_to_top, big, ):
    """how long the longest run from the peak to the wall's edge may be for a crown this high"""
    h1, h2 = (38.0, 120.0) if big else (22.0, 62.0); return 0.66 * (zs_to_top - h1 - h2) + (66.0 if big else 34.0)


def _draw(P0, seed, sub, rough, apex, big, flute):
    """P0: the wall's top ring (n, 3), counter-clockwise. apex: the height it should end at. flute(th, z) -> 0..1, the wall's own grooves carried on
    -> dict(rings=[(m, 3), ...] m = n, n / 2, n / 4: each half as many columns as the one before or the same, rows=[(groove, ledge distance u)], pins=[(V, F)],
    tips=[(x, y, z, yaw to push)], top)"""
    rng = np.random.RandomState(9800 + seed + 7919 * sub); n = len(P0); c0 = P0[:, :2].mean(0); R0 = np.linalg.norm(P0[:, :2] - c0, axis=1).mean()
    lean = rng.uniform(0, 2 * np.pi); off = rng.uniform(0.21, 0.29) * R0; T = c0 + off * np.array([math.cos(lean), math.sin(lean)])
    v = P0[:, :2] - T; D0 = np.linalg.norm(v, axis=1); az = np.unwrap(np.arctan2(v[:, 1], v[:, 0])); U = v / D0[:, None]; zs = P0[:, 2]; z0 = float(zs.max())
    half = lambda st: float(np.cos(np.max(np.abs(np.diff(np.r_[az[::st], az[0] + 2 * np.pi]))) / 2))
    h1, h2 = (rng.uniform(32, 44), rng.uniform(112, 150)) if big else (rng.uniform(18, 25), rng.uniform(52, 72))
    ridge = lean + np.pi + rng.uniform(-0.45, 0.45); g = cot(MIN)
    rt = KNOB + h1 * cot(54.0); shp = _poly(rng, az, 5, 0.80, 1.16, ridge, 1.18); Rt = np.minimum(rt * shp, rt * 1.0); Rb = Rt + h2 * cot(rng.uniform(74, 78)) * shp ** 1.5
    Hs = max(apex - z0 - h1 - h2, float((D0 - Rb).max()) / (0.93 * g)); top = z0 + Hs + h1 + h2
    # ---- levels, from the wall up: 3 storeys of shelf + riser, then the block
    f = rng.dirichlet(np.full(3, 9.0)); lv = [0.0]; kind = []; s = 0.0
    for k in range(3):
        w = rng.uniform(0.38, 0.52); order = (('riser', 1 - w), ('shelf', w)) if k < 2 or rng.rand() < 0.5 else (('shelf', w), ('riser', 1 - w))      # a riser first: it smooths the wall's own flutes away under the first shelf
        for (kd, q) in order: s += f[k] * q; lv.append(s); kind.append(kd)
    lv = np.array(lv); lv[-1] = 1.0
    if big: j = next(i for i in range(6) if kind[i] == 'riser' and i > 1); lv = np.insert(lv, j + 1, (lv[j] + lv[j + 1]) / 2); kind.insert(j, 'riser')
    ph = rng.uniform(0, 6.28); dip = rng.uniform(0.05, 0.10); Z = np.zeros((n, len(lv) + 3)); D = np.zeros_like(Z)
    wob = lambda k: dip * np.cos(az - ph) + 0.16 * fbm(np.cos(az) * 1.8 + 3.1 * k, np.sin(az) * 1.8, np.full(n, float(seed % 997)), 2, seed=944 + k)
    for k, q in enumerate(lv): Z[:, k] = zs * (1 - q) + (z0 + Hs) * q + Hs * wob(k) * 4 * q * (1 - q) * 0.8 if 0 < k else zs
    b0 = len(lv) - 1; Z[:, b0] = z0 + Hs; Z[:, b0 + 1] = z0 + Hs + h2 * (0.5 + 0.10 * np.cos(az - ph)); Z[:, b0 + 2] = z0 + Hs + h2 + 0.22 * h1 * np.cos(az - ph + 0.8); Z[:, b0 + 3] = top - 3.0
    for k in range(1, Z.shape[1]): Z[:, k] = np.maximum(Z[:, k], Z[:, k - 1] + 3.0)
    # ---- radii about the peak: each column has a run (wall edge -> block) and a height; shelves take 50-56 degrees while the run lasts, the risers the rest
    D[:, 0] = D0; hs = np.diff(Z[:, :b0 + 1], axis=1); ish = np.array([kd == 'shelf' for kd in kind]); run = D0 - Rb; gs = cot(54.0)
    hsh, hri = hs[:, ish].sum(1), hs[:, ~ish].sum(1); cs = np.minimum(gs, np.maximum(run, 4.0) / (hsh + 0.12 * hri)); cr = np.maximum((run - cs * hsh) / hri, 0.05)
    for k in range(b0): D[:, k + 1] = D[:, k] - hs[:, k] * np.where(ish[k], cs, cr)
    D[:, b0 + 1] = Rb + (Rt - Rb) * 0.5; D[:, b0 + 2] = Rt; D[:, b0 + 3] = KNOB
    gr = np.zeros_like(D)
    for k in range(1, b0 + 3):
        gk = flute(az, Z[:, k]); gr[:, k] = gk; sl = _poly(rng, az, 7, 0.90, 1.08); a_ = 1.0 if k < b0 else 0.6
        D[:, k] *= 1 + rough * a_ * (0.55 * (sl / sl.mean() - 1) + 0.10 * fbm(np.cos(az) * 3 + 9, np.sin(az) * 3, Z[:, k] / 90.0, 2, seed=962 + seed % 89) - 0.09 * gk)
    # ---- along the outline no jump steeper than KAP: a box spans 32 u of it and would hang between two ribs
    da = np.diff(np.r_[az, az[0] + 2 * np.pi]); kap = 0.55 + 0.45 * rough
    for k in range(1, b0 + 3):
        for _ in range(2):
            for i in list(range(n)) + list(range(n)): D[(i + 1) % n, k] = min(D[(i + 1) % n, k], D[i, k] * (1 + kap * da[i]))
            for i in list(range(n))[::-1] * 2: D[i, k] = min(D[i, k], D[(i + 1) % n, k] * (1 + kap * da[i]))
    # ---- no face flatter than MIN: from the peak's side no row may be out of reach, from the wall's side none may be pulled in too fast
    m_ = [n] * (3 if big else b0) + [n // 2] * ((b0 - 2) if big else 3) + [n // 4] * (2 if big else 0) + [n // 8 if big else n // 4]; m_ = m_[:Z.shape[1]] if len(m_) >= Z.shape[1] else m_ + [m_[-1]] * (Z.shape[1] - len(m_))
    cc = [half(n // q) for q in m_]; K_ = Z.shape[1]
    for k in range(K_ - 2, 0, -1): D[:, k] = np.clip(D[:, k], D[:, k + 1] + 1.5, D[:, k + 1] + (Z[:, k + 1] - Z[:, k]) * g * cc[k + 1])
    for k in range(1, K_ - 1): D[:, k] = np.maximum(D[:, k], D[:, k - 1] - (Z[:, k] - Z[:, k - 1]) * g * cc[k])
    X = np.stack([T[0] + U[:, :1] * D, T[1] + U[:, 1:] * D, Z], 2)
    rings = [X[::n // q, k] for k, q in enumerate(m_)]; led = [np.zeros(n)] * K_
    for k in range(K_ - 2, 0, -1): led[k] = np.where(kind[k] == 'riser' if k < b0 else k == b0, Z[:, k + 1] - Z[:, k] + led[k + 1], 0.0) if k <= b0 else led[k + 1]
    rows = [(gr[::n // q, k], led[k][::n // q]) for k, q in enumerate(m_)]
    # ---- the pinnacles
    def rho(a, z):                                              # the crown's own radius about the peak at bearing a and height z
        d = np.array([np.interp(z, Z[i], D[i]) for i in range(n)]); o = np.argsort(az % (2 * np.pi)); return float(np.interp(a % (2 * np.pi), (az % (2 * np.pi))[o], d[o], period=2 * np.pi))
    pins, tips = [], [(float(T[0]), float(T[1]), top, math.degrees(lean))]
    want = [(ridge, z0 + Hs + h2 * rng.uniform(0.55, 0.85))]
    if big or rng.rand() < 0.55: want.append((ridge + rng.choice([-1, 1]) * rng.uniform(0.75, 1.5), z0 + Hs * rng.uniform(0.66, 0.92)))
    for (a, zt) in want:
        d = max(rho(a + e, zt) for e in (-0.12, 0.0, 0.12)) + GAP + KNOB; p = T + d * np.array([math.cos(a), math.sin(a)]); nc = 10 if big else 6; t_ = np.arange(nc) * 2 * np.pi / nc + rng.uniform(0, 6.28)
        cap = rng.uniform(16, 24) if big else rng.uniform(9, 13); sp = _poly(rng, t_, 5, 0.86, 1.14); r1 = KNOB + (0.92 * cap - 2.5) * cot(55.0) * math.cos(math.pi / nc) * np.minimum(sp, 1.0); wl = cot(rng.uniform(72, 77)); hb = 40.0
        while hb < (apex - z0) and d + r1.max() + hb * wl * 1.15 > rho(a, zt - cap - hb) - 6.0: hb += 6.0                   # down until its foot is in the rock all round
        zb = zt - cap - hb; rr = [(r1 + hb * wl * sp, zb, 0.0), (r1 + 0.45 * hb * wl * sp * rng.uniform(0.9, 1.1, nc), zb + 0.55 * hb, 0.4), (r1, zt - cap, 0.8), (np.full(nc, KNOB), zt - 2.5, 1.0)]; rr = rr if big else rr[:1] + rr[2:]; nr = len(rr)
        V = [(p[0] + r_[i] * math.cos(t_[i]), p[1] + r_[i] * math.sin(t_[i]), z + (0.08 * cap * math.cos(t_[i] - ph) if q == 0.8 else 0.0)) for r_, z, q in rr for i in range(nc)] + [(p[0], p[1], zt)]
        F = [[k * nc + i, k * nc + (i + 1) % nc, (k + 1) * nc + (i + 1) % nc, (k + 1) * nc + i] for k in range(nr - 1) for i in range(nc)] + [[(nr - 1) * nc + i, (nr - 1) * nc + (i + 1) % nc, nr * nc] for i in range(nc)] + [list(range(nc))[::-1]]
        pins.append((np.array(V), F)); tips.append((float(p[0]), float(p[1]), float(zt), math.degrees(a)))
    return dict(rings=rings, rows=rows, pins=pins, tips=tips, top=float(top))


def _tris(c):
    T = []
    for a, b in zip(c['rings'], c['rings'][1:]):
        n, m = len(a), len(b); i = np.arange(m); j = (i + 1) % m
        if n == m: T += [np.stack([a[i], a[j], b[j]], 1), np.stack([a[i], b[j], b[i]], 1)]
        else: p, q, s = a[2 * i], a[2 * i + 1], a[(2 * i + 2) % n]; T += [np.stack([p, q, b[i]], 1), np.stack([q, b[j], b[i]], 1), np.stack([q, s, b[j]], 1)]
    r = c['rings'][-1]; m = len(r); i = np.arange(m); T.append(np.stack([r[i], r[(i + 1) % m], np.broadcast_to(np.array(c['tips'][0][:2] + (c['top'],)), (m, 3))], 1))
    for V, F in c['pins']: T.append(np.array([[V[f[0]], V[f[k]], V[f[k + 1]]] for f in F for k in range(1, len(f) - 1)]))
    return np.concatenate(T)


def rests(c, st=2.0):
    """u2 where a player's 32 x 32 box dropped on the crown finds no way down steeper than 48 degrees; on the knobs: from where their trigger_push does not
    lead down and off (the push's bearing in c['tips'] is turned to the best of 24 first). Plus 10 per face flatter than 50.5, whichever way a quad is split"""
    from scipy import ndimage
    from mv_check_towers import raster
    T = _tris(c); lo = T.min((0, 1))[:2] - 24; hi = T.max((0, 1))[:2] + 24; nx, ny = (int((hi[k] - lo[k]) / st) + 1 for k in (0, 1)); Z = raster(T, lo[0], lo[1], nx, ny, st)
    H = ndimage.maximum_filter(Z, size=17, mode='constant', cval=-1e9); best = np.full(H.shape, -1e9)
    for a in np.arange(16) * math.pi / 8:
        i, j = int(round(4 * math.cos(a))), int(round(4 * math.sin(a))); best = np.maximum(best, (H - np.roll(H, (-i, -j), (0, 1))) / (st * math.hypot(i, j)))
    bad = (H > -1e8) & (best < math.tan(math.radians(48.0))); X = lo[0] + st * np.arange(nx)[:, None]; Y = lo[1] + st * np.arange(ny)[None]
    left = 0; tips = []
    for (x, y, z, yaw) in c['tips']:
        k = bad & (np.abs(X - x) < 25) & (np.abs(Y - y) < 25) & (np.abs(H - z) < 9); bad &= ~k; q = np.argwhere(k); hs = H[k]; best = None
        for a in sorted(range(24), key=lambda a: min(a, 24 - a)):
            u = math.radians(yaw + 15.0 * a); low = hs.copy(); stuck = np.zeros(len(q), bool)
            for d in np.arange(st, 64.0, st):
                w = (q + np.round(d / st * np.array([math.cos(u), math.sin(u)])).astype(int)).clip(0, [nx - 1, ny - 1]); h = H[w[:, 0], w[:, 1]]; stuck |= h > low + 3.0; low = np.minimum(low, h)
            m = int((stuck | (low > hs - 24.0)).sum())
            if best is None or m < best[0]: best = (m, (yaw + 15.0 * a) % 360.0)
            if m == 0: break
        left += best[0]; tips.append((x, y, z, best[1]))
    c['tips'] = tips; Q = [np.stack([np.roll(a, -1, 0), b, a], 1) for a, b in zip(c['rings'], c['rings'][1:]) if len(a) == len(b)] + [np.stack([np.roll(a, -1, 0), np.roll(b, -1, 0), b], 1) for a, b in zip(c['rings'], c['rings'][1:]) if len(a) == len(b)]; T = np.concatenate([T] + Q)
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); l = np.linalg.norm(n, axis=1); m = T.mean(1); flat = (l > 14.0) & (np.abs(n[:, 2]) / np.maximum(l, 1e-9) > math.cos(math.radians(50.5))) & (n[:, 2] > 0)
    for (x, y, z, _) in tips: flat &= ~((np.hypot(m[:, 0] - x, m[:, 1] - y) < KNOB) & (np.abs(m[:, 2] - z) < 5))
    return float((bad.sum() + left) * st * st + 10 * flat.sum())


def crown(P0, kx, ky, seed, apex, big, flute, tries=36):
    best = None
    for k in range(tries):
        c = _draw(P0, seed, k, max(0.35, (1.3 if big else 1.7) - 0.035 * k), apex, big, flute); c['over'] = c['top'] - apex; c['rest'] = rests(c); c['try'] = k
        key = c['rest'] + 20.0 * max(0.0, c['over'] - 20.0)
        if best is None or key < best[0]: best = (key, c)
        if key == 0: break
    return best[1]
