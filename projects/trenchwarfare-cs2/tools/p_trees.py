"""Shell-blasted trees: shattered trunks with splintered crowns, branch stubs and root flare; stumps; fallen trunk."""
import numpy as np
import geo
from noise import fbm, perlin
import shaders as S


def trunk_path(H, seed, lean=8.0, n=None):
    rng = np.random.RandomState(seed)
    n = n or max(8, int(H / 12))
    z = np.linspace(-10, H, n + 1)
    lx = rng.uniform(-1, 1) * lean; ly = rng.uniform(-1, 1) * lean
    x = lx * np.clip(z / H, 0, None) ** 1.6 + 3 * perlin(z * 0.01 + seed, 0.3, 0.1)
    y = ly * np.clip(z / H, 0, None) ** 1.6 + 3 * perlin(z * 0.01 + seed, 5.3, 0.7)
    return np.stack([x, y, z], 1)


def splinter_shard(base, direction, length, width, seed, lod=0):
    d = np.asarray(direction, float); d /= np.linalg.norm(d)
    pts = np.array([base + d * length * t for t in np.linspace(0, 1, 4 if lod == 0 else 2)])
    rad = width * np.linspace(1, 0.08, len(pts))
    return geo.tube(pts, rad, sides=4, mat='splinter', part=geo.frame(seed=seed), caps=False,
                    rnoise=lambda th, s: 1 + 0.4 * np.cos(th * 2))


def _orient(m, inside_fn):
    """flip the whole surface so its faces point away from inside_fn(face centres) -> (n, 3) points"""
    if not len(m.F): return m
    cen = m.V[m.F].mean(1)
    if np.einsum('ij,ij->i', m.face_normals(), cen - inside_fn(cen)).mean() < 0: m.F = m.F[:, ::-1]
    m.recompute_normals(angle=60)
    return m


def blade(base, up, out, length, width, thick, seed, lod=0, bend=0.0, droop=0.0, mat='splinter'):
    """a flat wood sliver: a thin board section tapering to a ragged point, rising along up and curling toward out by bend
    (15 Dec 2026, skink52: the old shards were 4-sided cones pointing every way)"""
    rng = np.random.RandomState(seed)
    up = np.asarray(up, float); up /= np.linalg.norm(up)
    out = np.asarray(out, float); out = out - up * (out @ up); out /= max(np.linalg.norm(out), 1e-9)
    side = np.cross(up, out)
    n = 5 if lod == 0 else 2
    s = np.linspace(0, 1, n + 1)
    path = (np.asarray(base, float) + np.outer(s * length, up) + np.outer(bend * length * s ** 2, out)
            - np.outer(droop * length * s ** 2, [0, 0, 1]))
    tipoff = rng.uniform(-0.45, 0.45)                       # the point is off centre: torn, not whittled
    w = width * (1 - s ** 1.4) ** 0.8 + 0.04; t = thick * (1 - 0.6 * s) + 0.03
    cx = tipoff * width * s ** 1.5
    loop = [(-1, -1), (1, -1), (1, 1), (-1, 1), (-1, -1)]
    P = np.stack([path + side * (cx + a * w / 2)[:, None] + out * (b * t / 2)[:, None] for a, b in loop])
    m = geo.surface(P, mat, geo.frame(seed=seed), closed_u=True)
    return _orient(m, lambda c: path[np.clip(np.searchsorted(s * length, (c - base) @ up), 0, n)])


def stave(c, r_out, thick, th0, th1, z0, L, peel, seed, lod=0, part=None):
    """one torn piece of the trunk wall above the break: an annular sector (bark outside, raw wood inside and on its torn edges)
    narrowing to a point, leaning out by peel"""
    rng = np.random.RandomState(seed)
    n = 6 if lod == 0 else 2; k = 3 if lod == 0 else 2
    s = np.linspace(0, 1, n + 1)
    tt = rng.uniform(0.2, 0.8); tip = th0 + (th1 - th0) * tt
    ta = th0 + (tip - th0) * s ** 1.25; tb = th1 + (tip - th1) * s ** 1.25
    r = r_out + peel * L * s ** 2
    th_ = thick * (1 - 0.55 * s)
    z = z0 + L * s + 2.0 * perlin(s * 3 + seed, 0.3, 0.7)
    A = np.stack([ta + (tb - ta) * q for q in np.linspace(0, 1, k + 1)])             # (k+1, n+1) angles, th0 -> th1
    def pt(a, rr): return np.stack([c[0] + np.cos(a) * rr, c[1] + np.sin(a) * rr, np.broadcast_to(z, a.shape)], -1)
    outer = pt(A, r[None, :])
    inner = pt(A[::-1], (r - th_)[None, :])
    bark = geo.surface(outer, 'bark', part or geo.frame(o=c))
    raw = geo.surface(np.concatenate([outer[-1:], inner, outer[:1]]), 'splinter', geo.frame(seed=seed))
    mid = lambda q: np.stack([c[0] + np.cos(np.arctan2(q[:, 1] - c[1], q[:, 0] - c[0])) * np.interp(q[:, 2], z, r - th_ / 2),
                              c[1] + np.sin(np.arctan2(q[:, 1] - c[1], q[:, 0] - c[0])) * np.interp(q[:, 2], z, r - th_ / 2), q[:, 2]], -1)
    m = geo.Mesh()
    m.add(_orient(bark, lambda q: np.stack([np.full(len(q), c[0]), np.full(len(q), c[1]), q[:, 2]], -1)))
    m.add(_orient(raw, mid))
    return m


def flat_tube(P, w, h, mat, part, lod=0, rough=0.0, seed=0):
    """a root of oval section along P: w half-width across (horizontal), h half-height (vertical), so it lies on the ground as a hump
    instead of standing up as a round horn"""
    P = np.asarray(P, float); n = len(P)
    w = np.broadcast_to(np.asarray(w, float), (n,)); h = np.broadcast_to(np.asarray(h, float), (n,))
    T = np.gradient(P, axis=0); T /= np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)
    side = np.cross(T, [0, 0, 1.0]); side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-9)
    up = np.cross(side, T)
    k = 10 if lod == 0 else 5
    th = np.linspace(0, 2 * np.pi, k + 1)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    bump = 1 + rough * perlin(np.cos(th)[:, None] * 1.3 + seed, np.sin(th)[:, None] * 1.3, s[None, :] * 0.15)
    Q = (P[None] + side[None] * (np.cos(th)[:, None] * w[None, :] * bump)[..., None]
         + up[None] * (np.sin(th)[:, None] * h[None, :] * bump)[..., None])
    Q[-1] = Q[0]
    m = geo.surface(Q, mat, part, closed_u=True)
    return _orient(m, lambda c: P[np.clip(np.argmin(np.linalg.norm(c[:, None, :] - P[None], axis=2), axis=1), 0, n - 1)])


def root(m, R, a, L, z0, seed, lod, part, fork=True):
    """a buttress root: a flat, wide flare out of the trunk foot that runs out as a low hump and sinks under the ground before it
    thins (16 Dec 2026, skink52: the round roots read as horns / spikes standing out of the stumps)"""
    rng = np.random.RandomState(seed)
    n = 10 if lod == 0 else 4
    t = np.linspace(0, 1, n + 1)
    d = R * 0.5 + L * t
    ang = a + 0.16 * np.sin(t * 3.1 + seed) + rng.uniform(-0.12, 0.12) * t
    w = R * rng.uniform(0.42, 0.55) * (1 - t) ** 0.9 + 1.2                 # wide where it leaves the trunk
    h = R * rng.uniform(0.34, 0.44) * (1 - t) ** 1.3 + 0.9                 # low: the crest drops faster than the width
    crest = z0 * (1 - t) ** 2 + 3.2 * (1 - t) - 3.4 * t ** 3      # top of the root: a hump of ~3 u half way, under ground by the end
    P = np.stack([np.cos(ang) * d, np.sin(ang) * d, crest - h], 1)
    m.add(flat_tube(P, w, h, 'bark', part, lod, rough=0.12, seed=seed))
    if fork and lod == 0:
        i = int(n * rng.uniform(0.3, 0.5)); sg = rng.choice([-1, 1])
        t2 = np.linspace(0, 1, 7)
        a2 = ang[i] + sg * 0.6 * t2 ** 0.7                                    # leaves the parent from its axis, then turns away
        d2 = d[i] + L * 0.45 * t2
        w2 = w[i] * 0.6 * (1 - t2) ** 0.9 + 0.8; h2 = h[i] * 0.6 * (1 - t2) ** 1.2 + 0.6
        c2 = (P[i, 2] + h[i]) * 0.8 * (1 - t2) ** 1.5 - 2.2 * t2 ** 2
        m.add(flat_tube(np.stack([np.cos(a2) * d2, np.sin(a2) * d2, c2 - h2], 1), w2, h2, 'bark', part, lod, rough=0.1, seed=seed + 1))


def shattered_tree(H=360, R=12.0, seed=0, lod=0, branches=4, roots=5, crown=True, stripped=0.3):
    """15 Dec 2026 (skink52: "a bunch of cones going random directions on top", "the uprooted base is boring"): the break is now the
    trunk wall torn into staves of bark and raw wood (a few long, one or two peeled back), round a ragged break face with flat
    heartwood slivers; broken branches end in a torn face and slivers along the branch; roots hump over the ground and dive under."""
    rng = np.random.RandomState(seed)
    m = geo.Mesh()
    pts = trunk_path(H, seed, n=max(6, int(H / (12 if lod == 0 else 40))))
    z = pts[:, 2]
    rad = R * (1 - 0.35 * np.clip(z / max(H, 1), 0, 1)) * (1 + 0.3 * np.exp(-np.clip(z, 0, None) / 12.0))
    sides = 20 if lod == 0 else 7                       # 20: the root lobes at the foot need the resolution
    part = geo.frame(seed=seed, stripped=stripped)
    root_rng = np.random.RandomState(seed * 13 + 5)        # own stream: the crown keeps the 15 Dec draws
    r_ang = np.array([2 * np.pi * k / roots + root_rng.uniform(-0.3, 0.3) + seed for k in range(roots)]) if roots else np.zeros(0)
    def rn(th, s):
        # fluted trunk; near the ground it swells into a lobe over each root (s runs from z -10 up the trunk)
        base = 1 + 0.06 * np.sin(th * 5 + seed) + 0.04 * np.sin(th * 11 + seed * 2)
        if len(r_ang):
            dth = np.angle(np.exp(1j * (th[:, None] - r_ang[None, :])))
            base = base + 0.3 * np.exp(-(dth / 0.36) ** 2).sum(1) * np.exp(-np.clip(s - 10.0, 0, None) / 10.0)
        return base
    tr = geo.tube(pts, rad, sides=sides, mat='bark', part=part, caps=False, rnoise=rn)
    m.add(tr)
    big = H > 100
    sc = 1.0 if big else 0.45
    c = pts[-1].copy(); top_z = c[2]; rtop = rad[-1]
    # ---- the break face: the top ring of the trunk, filled with a ragged, mostly level face of raw wood
    T_end = pts[-1] - pts[-2]; T_end /= np.linalg.norm(T_end)
    rel = tr.V - c
    ring = tr.V[(np.abs(rel @ T_end) < 0.5) & (np.linalg.norm(rel, axis=1) < rtop * 1.6)]
    ang = np.arctan2(ring[:, 1] - c[1], ring[:, 0] - c[0])
    ring = ring[np.argsort(ang)]
    ring = np.unique(np.round(ring, 4), axis=0); ring = ring[np.argsort(np.arctan2(ring[:, 1] - c[1], ring[:, 0] - c[0]))]
    ring = np.vstack([ring, ring[:1]])
    rho = np.linspace(1, 0, 5 if lod == 0 else 2)
    TH = np.arctan2(ring[:, 1] - c[1], ring[:, 0] - c[0])
    P = ring[:, None, :] * rho[None, :, None] + c[None, None, :] * (1 - rho[None, :, None])
    jag = np.abs(perlin(np.cos(TH)[:, None] * 2.1 + seed, np.sin(TH)[:, None] * 2.1, rho[None, :] * 1.7)) * 9 * sc
    P[..., 2] += (1 - rho[None, :] ** 3) * (jag - 2.0 * sc)
    face = geo.surface(P, 'splinter', geo.frame(seed=seed + 1))
    m.add(_orient(face, lambda q: q - np.array([0, 0, 1.0])))
    # ---- staves: the trunk wall torn upward
    if crown:
        nst = (rng.randint(7, 11) if big else rng.randint(5, 8)) if lod == 0 else 4
        cuts = np.sort(rng.uniform(0, 2 * np.pi, nst)); cuts = np.append(cuts, cuts[0] + 2 * np.pi)
        longest = rng.randint(nst)
        for k in range(nst):
            if lod == 0 and k != longest and rng.rand() < 0.22: continue          # a gap: that piece was blown away
            th0, th1 = cuts[k] + 0.03, cuts[k + 1] - 0.03
            if th1 - th0 < 0.15: continue
            if k == longest: L = min(rng.uniform(0.12, 0.22) * H, 85.0) if big else rng.uniform(14, 22)
            else: L = rng.uniform(10, 46) * sc + rng.uniform(0, 1) ** 3 * 40 * sc
            peel = rng.choice([rng.uniform(0.0, 0.06), rng.uniform(0.06, 0.16), rng.uniform(0.22, 0.4)], p=[0.55, 0.33, 0.12])
            if k == longest: peel = rng.uniform(0.0, 0.06)
            m.add(stave(c, rtop * 1.002, rtop * rng.uniform(0.18, 0.3), th0, th1, top_z - 5, L, peel, seed * 53 + k, lod, part))
        if lod == 0:                                                            # heartwood slivers standing out of the break
            for k in range(rng.randint(2, 5) if big else rng.randint(1, 3)):
                a = rng.uniform(0, 2 * np.pi); rr_ = rtop * rng.uniform(0.1, 0.6)
                b = c + np.array([np.cos(a) * rr_, np.sin(a) * rr_, rng.uniform(-3, 3) * sc])
                up = np.array([rng.normal(0, 0.12), rng.normal(0, 0.12), 1])
                m.add(blade(b, up, [np.cos(a), np.sin(a), 0], rng.uniform(10, 34) * sc, rng.uniform(2.0, 4.5), rng.uniform(0.7, 1.4),
                            seed * 37 + k, lod, bend=rng.uniform(0.0, 0.25)))
    # ---- broken branches: torn end, slivers along the branch
    for k in range(branches):
        zb = rng.uniform(0.35, 0.92) * H
        i = np.searchsorted(z, zb); i = min(i, len(pts) - 1)
        a = rng.uniform(0, 2 * np.pi)
        rb = rng.uniform(1.8, 4.2) * (R / 12)
        L = rng.uniform(18, 70)
        d = np.array([np.cos(a), np.sin(a), rng.uniform(0.2, 0.9)]); d /= np.linalg.norm(d)
        p0 = pts[i] + np.array([np.cos(a), np.sin(a), 0]) * rad[i] * 0.6
        bp = np.array([p0 + d * L * t + np.array([0, 0, -L * 0.1 * t * t]) for t in np.linspace(0, 1, 5 if lod == 0 else 2)])
        rads = rb * np.linspace(1, 0.55, len(bp))
        m.add(geo.tube(bp, rads, sides=7 if lod == 0 else 4, mat='bark', part=geo.frame(seed=seed * 7 + k, stripped=stripped), caps=True))
        if lod == 0:
            dt = bp[-1] - bp[-2]; dt /= np.linalg.norm(dt)
            sd = np.cross(dt, [0, 0, 1.0]); sd /= max(np.linalg.norm(sd), 1e-9)
            for j in range(rng.randint(1, 3)):
                o = sd * rng.uniform(-0.5, 0.5) * rads[-1] + np.cross(sd, dt) * rng.uniform(-0.4, 0.4) * rads[-1]
                m.add(blade(bp[-1] - dt * 2 + o, dt + rng.normal(0, 0.06, 3), o if np.linalg.norm(o) > 1e-3 else sd,
                            rng.uniform(3, 10), rads[-1] * rng.uniform(0.5, 0.9), rads[-1] * 0.35, seed * 91 + k * 5 + j, lod))
    # ---- roots
    rpart = geo.frame(seed=seed * 13)
    for k in range(roots):
        root(m, R, r_ang[k], rng.uniform(1.3, 2.3) * R, rng.uniform(7, 12), seed * 13 + k, lod, rpart, fork=rng.rand() < 0.6)
    hull = [np.vstack([pts[0] + np.array([np.cos(t) * R * 1.1, np.sin(t) * R * 1.1, 10]) for t in np.linspace(0, 2 * np.pi, 9)]
                      + [pts[-1] + np.array([np.cos(t) * rad[-1], np.sin(t) * rad[-1], 0]) for t in np.linspace(0, 2 * np.pi, 9)])]
    return m, hull


def root_plate(end, R, seed, lod=0):
    """the torn-up root plate of a fallen tree at the trunk's -x end: a lumpy disc of earth standing on edge (its lower part still in
    the pit), thick at the middle and ragged at the rim, roots radiating over its face and through its rim (snapped there, or
    running on thin), fine roots hanging off it"""
    rng = np.random.RandomState(seed)
    m = geo.Mesh()
    nth = 24 if lod == 0 else 10; nph = 10 if lod == 0 else 4
    th = np.linspace(0, 2 * np.pi, nth + 1)
    ph = np.linspace(0, np.pi, nph + 1)                 # 0: the face (away from the trunk) .. pi: the back, round the trunk
    TH, PH = np.meshgrid(th, ph, indexing='ij')
    RP = R * 3.1
    def rim(a): return RP * (1 + 0.2 * perlin(np.cos(a) * 1.6 + seed, np.sin(a) * 1.6, 0.4) + 0.1 * perlin(np.cos(a) * 5 + seed, np.sin(a) * 5, 2.1))
    lump = 1 + 0.22 * perlin(np.cos(TH) * 3 + seed, np.sin(TH) * 3, PH * 1.8) + 0.1 * perlin(np.cos(TH) * 8, np.sin(TH) * 8 + seed, PH * 4)
    front, back = R * 1.0, R * 0.45
    sx = np.where(PH < np.pi / 2, front, back)
    x = end[0] - 3 - sx * np.sign(np.cos(PH)) * np.abs(np.cos(PH)) ** 0.75 * lump
    rr = rim(TH) * np.sin(PH) ** 0.45 * (1 + 0.5 * (lump - 1))
    P = np.stack([x, end[1] + rr * np.cos(TH), end[2] + rr * np.sin(TH)], -1)
    ball = geo.surface(P, 'earth', geo.frame(seed=seed + 99))
    ctr = np.array([end[0] - 3 - front * 0.2, end[1], end[2]])
    m.add(_orient(ball, lambda q: np.broadcast_to(ctr, q.shape)))
    from scipy.interpolate import griddata
    Fr = P[:, PH[0] <= np.pi / 2 + 1e-6].reshape(-1, 3)
    def face_x(rr_, a):                                 # x of the plate's face (the old underside) at radius rr_ along angle a
        q = np.stack([end[1] + np.cos(a) * rr_, end[2] + np.sin(a) * rr_], -1)
        xv = griddata(Fr[:, 1:], Fr[:, 0], q, method='linear')
        return np.where(np.isfinite(xv), xv, end[0] - 3)
    rpart = geo.frame(seed=seed + 7)
    # the taproot, snapped off a hand's length out of the middle of the face (it hides the face's pole too)
    x0 = float(face_x(0.5, 0.0))
    tp = np.array([[x0 + 4, end[1], end[2]], [x0 - 3, end[1] + 0.6, end[2] - 0.8], [x0 - 9, end[1] + 1.4, end[2] - 2.6]])
    m.add(geo.tube(tp, [R * 0.5, R * 0.42, R * 0.34], sides=10 if lod == 0 else 5, mat='bark', part=rpart, caps=False))
    m.add(geo.disk(tp[-1] + np.array([-1.2, 0, 0]), tp[-1] + np.stack([np.zeros(12), np.cos(np.linspace(0, 2 * np.pi, 13)[:-1]),
                   np.sin(np.linspace(0, 2 * np.pi, 13)[:-1])], 1) * R * 0.34 * np.array([0, 1, 1]), [-1, 0, 0], 'splinter'))
    # main roots: out from the trunk over the face (half sunk in it), past the rim
    nr = 11 if lod == 0 else 5
    clods = []
    for k in range(nr):
        a = 2 * np.pi * k / nr + rng.uniform(-0.2, 0.2)
        Lr = rim(a) * rng.uniform(1.05, 1.5)
        n = 7 if lod == 0 else 2
        t = np.linspace(0, 1, n + 1)
        d = R * 1.1 + (Lr - R * 1.1) * t
        aa = a + 0.2 * np.sin(t * 2.7 + k + seed)
        r0 = R * rng.uniform(0.17, 0.3)
        rad_ = r0 * (1 - 0.75 * t) + 0.4
        xx = np.minimum(face_x(d, aa) - rad_ * 0.15 + rad_ * 0.8 * (1 - t) ** 3, end[0] - 1) - np.where(d > rim(aa), (d - rim(aa)) * rng.uniform(0.1, 0.5), 0)
        P = np.stack([xx, end[1] + np.cos(aa) * d, end[2] + np.sin(aa) * d], 1)
        P[:, 2] -= 0.035 * np.clip(d - rim(aa), 0, None) ** 2                 # past the rim it sags under its own weight
        snapped = rng.rand() < 0.6
        if lod == 0 and rng.rand() < 0.4:                                     # earth torn out with the root where it leaves the rim
            j = int(np.clip(np.searchsorted(d, rim(aa[-1]) * 0.95), 1, n))
            clods.append((P[j], max(rad_[j] * rng.uniform(2.4, 3.2), 3.0), 0.5))
        m.add(geo.tube(P, rad_, sides=6 if lod == 0 else 4, mat='bark', part=rpart, caps=snapped))
        if lod == 0 and not snapped:                                          # runs on thin past the rim, drooping
            t2 = np.linspace(0, 1, 5); dv = P[-1] - P[-2]; dv /= np.linalg.norm(dv)
            L2 = rng.uniform(10, 24)
            P2 = P[-1] + np.outer(t2 * L2, dv) - np.outer(t2 ** 2 * L2 * 0.4, [0, 0, 1])
            m.add(geo.tube(P2, rad_[-1] * (1 - 0.85 * t2) + 0.12, sides=4, mat='bark', part=rpart, caps=False))
        if lod == 0 and rng.rand() < 0.6:                                      # a side root off it, over the face
            i = rng.randint(2, n); sg = rng.choice([-1, 1])
            t2 = np.linspace(0, 1, 6)
            # 16 Dec 2026 (skink52: floating bits of root seen from the trench): it started 0.25 rad to the side of its parent, which
            # past the rim is open air; now it leaves from the parent's axis and turns away, and only then follows the face
            a2 = aa[i] + sg * 0.6 * t2 ** 0.7; d2 = d[i] + Lr * 0.35 * t2
            r2 = rad_[i] * 0.55 * (1 - 0.7 * t2) + 0.3
            w2 = np.clip(t2 / 0.4, 0, 1)
            x2 = (1 - w2) * P[i, 0] + w2 * np.minimum(face_x(d2, a2) - r2 * 0.1, end[0] - 1)
            x2 = x2 - np.where(d2 > rim(a2), (d2 - rim(a2)) * 0.3, 0) * w2
            m.add(geo.tube(np.stack([x2, end[1] + np.cos(a2) * d2, end[2] + np.sin(a2) * d2], 1), r2, sides=4, mat='bark', part=rpart, caps=False))
    if lod == 0:                                                             # fine roots hanging off the face, curling down
        for k in range(rng.randint(10, 15)):
            a = rng.uniform(0, 2 * np.pi); rr_ = rim(a) * rng.uniform(0.25, 0.9)
            b = np.array([float(face_x(rr_, a)) + 0.5, end[1] + np.cos(a) * rr_, end[2] + np.sin(a) * rr_])
            L = rng.uniform(7, 20)
            t = np.linspace(0, 1, 7)
            sw = rng.uniform(-1, 1, 2)
            P = b + np.stack([-L * 0.3 * np.sin(t * 1.4), sw[0] * L * 0.25 * np.sin(t * 2.5), -L * t ** 1.5 + sw[1] * 1.5 * np.sin(t * 6)], 1)
            m.add(geo.tube(P, rng.uniform(0.45, 1.0) * (1 - 0.8 * t) + 0.12, sides=4, mat='bark', part=rpart, caps=False))
        for k in range(rng.randint(6, 10)):                                     # flat lumps of earth sunk in the face
            a = rng.uniform(0, 2 * np.pi); rr_ = rim(a) * np.sqrt(rng.uniform(0.02, 0.6))
            r_ = rng.uniform(3.5, 6.5)
            clods.append((np.array([float(face_x(rr_, a)) + r_ * 0.6, end[1] + np.cos(a) * rr_, end[2] + np.sin(a) * rr_]), r_, 0.45))
        for k, (cc, r_, fl) in enumerate(clods):
            m.add(clod(cc, r_, seed * 17 + k, lod, flat=fl))
    return m


def clod(c, r, seed, lod=0, flat=0.8):
    """a lump of earth: a ball squashed along x (across the plate's face) by flat, its surface broken by noise"""
    nu, nv = (9, 6) if lod == 0 else (5, 3)
    u = np.linspace(0, 2 * np.pi, nu + 1); v = np.linspace(-np.pi / 2, np.pi / 2, nv + 1)
    U, Vv = np.meshgrid(u, v, indexing='ij')
    d = np.stack([np.cos(Vv) * np.cos(U), np.cos(Vv) * np.sin(U), np.sin(Vv)], -1)
    k = 1 + 0.28 * perlin(d[..., 0] * 1.7 + seed, d[..., 1] * 1.7, d[..., 2] * 1.7) + 0.12 * perlin(d[..., 0] * 4 + seed, d[..., 1] * 4, d[..., 2] * 4)
    P = np.asarray(c, float) + d * (r * k)[..., None] * np.array([flat, 1.0, 0.85])
    P[-1] = P[0]
    m = geo.surface(P, 'earth', geo.frame(seed=seed))
    return _orient(m, lambda q: np.broadcast_to(np.asarray(c, float), q.shape))


def fallen_log(L=260, R=10, seed=0, lod=0):
    rng = np.random.RandomState(seed)
    m = geo.Mesh()
    n = int(L / (14 if lod == 0 else 50))
    x = np.linspace(-L / 2, L / 2, n + 1)
    pts = np.stack([x, 4 * np.sin(x * 0.01 + seed), R * 0.75 + 2 * np.sin(x * 0.02)], 1)
    rad = R * (1 - 0.3 * (x + L / 2) / L) * (1 + 0.35 * np.exp(-(x + L / 2) / 16.0))      # the butt flares into the root plate
    tr = geo.tube(pts, rad, sides=12 if lod == 0 else 6, mat='bark', part=geo.frame(seed=seed, stripped=0.5), caps=False,
                  rnoise=lambda th, s: 1 + 0.05 * np.sin(th * 5) + 0.04 * np.sin(th * 9 + s * 0.05))
    m.add(tr)
    # splintered break at +x: a torn end face and slivers along the trunk
    end = pts[-1]
    th = np.linspace(0, 2 * np.pi, 13)
    ring = end + np.stack([np.zeros_like(th), np.cos(th), np.sin(th)], 1)[:-1] * rad[-1]
    m.add(geo.disk(end + np.array([5, 0, 0]), ring, [1, 0, 0], 'splinter'))
    # torn staves round the break, built along z and turned onto the trunk (+x)
    Rx = np.array([[0, 0, 1.0], [1.0, 0, 0], [0, 1.0, 0]])                    # local z -> x, x -> y, y -> z
    nst = 9 if lod == 0 else 3
    cuts = np.sort(rng.uniform(0, 2 * np.pi, nst)); cuts = np.append(cuts, cuts[0] + 2 * np.pi)
    for k in range(nst):
        if lod == 0 and rng.rand() < 0.25: continue
        th0, th1 = cuts[k] + 0.03, cuts[k + 1] - 0.03
        if th1 - th0 < 0.2: continue
        st = stave(np.zeros(3), rad[-1] * 1.002, rad[-1] * rng.uniform(0.2, 0.32), th0, th1, -3.0, rng.uniform(8, 24) + rng.uniform(0, 1) ** 3 * 22,
                   rng.choice([rng.uniform(0, 0.08), rng.uniform(0.15, 0.32)], p=[0.8, 0.2]), seed * 59 + k, lod)
        m.add(st.transform(Rx, end))
    if lod == 0:
        for k in range(3):
            a = rng.uniform(0, 2 * np.pi); o = np.array([0, np.cos(a), np.sin(a)])
            b = end + o * rad[-1] * rng.uniform(0.1, 0.5)
            m.add(blade(b, [1, rng.normal(0, 0.08), rng.normal(0, 0.08)], o, rng.uniform(5, 13), rng.uniform(2.0, 3.5), rng.uniform(0.6, 1.0),
                        seed * 7 + k, lod, bend=rng.uniform(0.0, 0.2)))
    m.add(root_plate(pts[0], R, seed + 40, lod))
    hull = [np.array([[xx, yy, zz] for xx in (-L / 2, L / 2) for yy in (-R, R) for zz in (0, R * 1.6)])]
    return m, hull


def specs():
    sh = {'bark': S.bark, 'splinter': S.splinter, 'earth': S.earth}
    out = {}
    defs = [('tree_shattered_a', dict(H=380, R=13, seed=21, branches=5)), ('tree_shattered_b', dict(H=270, R=11, seed=22, branches=3, stripped=0.6)),
            ('tree_shattered_c', dict(H=170, R=14, seed=23, branches=2, roots=6)), ('tree_shattered_d', dict(H=460, R=12, seed=24, branches=6, stripped=0.15)),
            ('stump_a', dict(H=46, R=13, seed=25, branches=0, roots=6)), ('stump_b', dict(H=26, R=10, seed=26, branches=0, roots=5, stripped=0.5))]
    for name, kw in defs:
        m0, hull = shattered_tree(lod=0, **kw); m1, _ = shattered_tree(lod=1, **kw)
        out[name] = dict(lods=[m0, m1], lod_thresholds=[0.0, 30.0], size=2048 if kw['H'] > 300 else 1024, ground=0.0, shaders=sh, surface='wood', hulls=hull, res=1.5)
    m0, hull = fallen_log(seed=27); m1, _ = fallen_log(seed=27, lod=1)
    out['log_fallen'] = dict(lods=[m0, m1], lod_thresholds=[0.0, 30.0], size=1024, ground=0.0, shaders=sh, surface='wood', hulls=hull, res=1.5)
    return out
