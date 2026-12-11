"""Trench furniture: revetments (planks, iron, wattle, hurdle), fire-steps, duckboards, ladders, elephant shelters."""
import numpy as np
import geo
from noise import fbm
import shaders as S
W_REV = lambda c: S.wood(c, mud_top=22, wet=0.6)
W_STEP = lambda c: S.wood(c, mud_top=10, wet=0.5)
W_DUCK = lambda c: S.wood(c, mud_top=4.5, wet=0.7, mud=1.0)


def earth_back(x0, x1, z0, z1, y=2.5, nx=16, nz=24, seed=0, amp=1.2):
    xs = np.linspace(x0, x1, nx + 1); zs = np.linspace(z0, z1, nz + 1)
    X, Z = np.meshgrid(xs, zs, indexing='ij')
    Y = y + amp * fbm(X * 0.08 + seed, Z * 0.08, seed * 0.3, 3, seed=5) + 0.5 * fbm(X * 0.3, Z * 0.3, 1, 2, seed=6)
    P = np.stack([X, Y, Z], -1)
    m = geo.surface(P, 'earth', geo.frame(seed=seed))
    # face the trench (-y)
    if (m.face_normals()[:, 1]).mean() > 0: m.F = m.F[:, ::-1]
    m.recompute_normals()
    return m


def post(x, y, z0, z1, r=2.2, seed=0, lean=(0, 0), sides=9, lod=0):
    rng = np.random.RandomState(seed)
    n = 6 if lod == 0 else 2
    zs = np.linspace(z0, z1, n + 1)
    pts = np.stack([x + lean[0] * (zs - z0) / 100, y + lean[1] * (zs - z0) / 100, zs], 1)
    rad = r * (1 + 0.06 * np.sin(zs * 0.07 + seed))
    m = geo.tube(pts, rad, sides=sides if lod == 0 else 5, mat='bark', part=geo.frame(seed=seed, stripped=0.7), caps=True,
                 rnoise=lambda th, s: 1 + 0.05 * np.sin(th * 3 + seed) + 0.03 * np.sin(th * 7 + s * 0.1))
    return m


def revetment_planks(lod=0, seed=0, damaged=False, length=64):
    rng = np.random.RandomState(seed)
    m = geo.Mesh()
    hl = length / 2.0
    m.add(earth_back(-hl - 2, hl + 2, -2, 100, y=3.2, seed=seed, nx=(6 if lod == 0 else 2) * int(length / 32), nz=12 if lod == 0 else 4))
    z = 0.3
    k = 0
    while z < 95:
        w = rng.uniform(7, 9.5)
        if damaged and rng.rand() < 0.18:
            # broken plank: shorter piece hanging at an angle, leaves a gap
            L = rng.uniform(25, 40); x = rng.uniform(-hl + 2 + L / 2, hl - 2 - L / 2)
            p = geo.plank(L, w, 1.2, mat='wood', r=0.4, seg=1, div=(2 if lod == 0 else 1, 1, 1), warp=0.6, seed=seed * 100 + k,
                          R=geo.euler(rng.uniform(-8, 8), 0, 90 + rng.uniform(-3, 3)) @ np.eye(3), t=(x, 1.6, z + w / 2), tone=rng.rand())
        else:
            L = length + 4 + rng.uniform(0, 2)
            p = geo.plank(L, w, 1.2, mat='wood', r=0.4, seg=1, div=(int(length / 16) if lod == 0 else 2, 1, 1), warp=0.5, seed=seed * 100 + k,
                          R=geo.euler(rng.uniform(-0.5, 0.5), 0, 90 + rng.uniform(-2, 2)), t=(rng.uniform(-1, 1), 1.4 + rng.uniform(-0.3, 0.3), z + w / 2), tone=rng.rand())
        m.add(p)
        z += w + rng.uniform(0.0, 0.9)                     # same in every LOD, or the planks jump when the LOD swaps
        k += 1
    pxs = (-21, 23) if length <= 64 else (-44, 0, 46)
    for j, x in enumerate(pxs):
        m.add(post(x + rng.uniform(-3, 3), -1.6, -2, 101 + rng.uniform(-3, 4), r=2.4, seed=seed * 10 + j, lean=(rng.uniform(-2, 2), rng.uniform(-3, 0)), lod=lod))
    return m


def weave(x0, x1, z0, z1, y0, gap, rowh=3.5, amp=0.9, bulge=1.1, lod=0, seed=0, mat='withy', part=None, phase=0.0):
    """woven withies as ONE surface (one chart): rows rowh high, each bulging toward the trench (-y) and passing in front of and behind
    the stakes (every gap u) in turn, the next row the other way. Both the bulge and the weave vanish at the row boundaries, so the
    phase flip between rows is continuous (a groove)."""
    rng = np.random.RandomState(seed)
    nrow = max(1, int(round((z1 - z0) / rowh))); rowh = (z1 - z0) / nrow
    per = 3 if lod == 0 else 2
    nx = int(max(4, (x1 - x0) / ((3.0 if x1 - x0 < 80 else 4.2) if lod == 0 else 8.0)))
    xs = np.linspace(x0, x1, nx + 1)
    zs = np.linspace(z0, z1, nrow * per + 1)
    X, Z = np.meshgrid(xs, zs, indexing='ij')
    row = np.minimum(nrow - 1, np.floor((Z - z0) / rowh)).astype(int)
    t = (Z - z0) / rowh - row
    b = np.sin(np.pi * np.clip(t, 0, 1)) ** 0.6
    jit = rng.uniform(0.75, 1.25, nrow)[row]                     # rods differ in thickness
    w = amp * np.sin(np.pi * (X - x0) / gap + np.pi * row + phase)
    Y = y0 - b * (bulge * jit + w) + 0.25 * fbm(X * 0.05 + seed, Z * 0.05, seed, 2, seed=11)
    P = np.stack([X, Y, Z], -1)
    m = geo.surface(P, mat, part or geo.frame(seed=seed))
    if m.face_normals()[:, 1].mean() > 0: m.F = m.F[:, ::-1]
    m.recompute_normals(angle=89)
    return m


def earth_lip_toe(x0, x1, seed=0, lod=0, back=3.4, top=100.0):
    """the earth a woven revetment holds back, spilling over its top (to y -7, z ~104) and slumped against its foot (to y -7, z ~6): the
    same envelope as the plank revetments (y -6.3..3.8, z -2..103), so it closes the parapet and floor joints the planks used to cover"""
    rng = np.random.RandomState(seed + 900)
    nx = int(max(4, (x1 - x0) / (4.0 if lod == 0 else 12.0)))
    xs = np.linspace(x0, x1, nx + 1)
    out = geo.Mesh()
    for prof in ([(back + 0.5, top - 4.0), (back - 1.0, top + 0.5), (0.0, top + 3.2), (-4.0, top + 4.0), (-6.8, top + 2.4), (-7.4, top - 0.5)],
                 [(-7.2, -2.0), (-6.6, 1.6), (-4.5, 4.6), (-1.5, 6.2), (1.5, 5.4), (back - 0.4, 3.0)]):
        pr = np.array(prof)
        P = np.zeros((len(xs), len(pr), 3))
        for i, x in enumerate(xs):
            w = 1.0 + 0.25 * np.sin(x * 0.11 + seed) + 0.15 * np.sin(x * 0.37 + 2 * seed)
            j = rng.uniform(-0.4, 0.4, len(pr)) if lod == 0 else 0.0
            P[i, :, 0] = x
            P[i, :, 1] = pr[:, 0] + (pr[:, 0] - back) * 0.12 * (w - 1.0) + j
            P[i, :, 2] = pr[:, 1] + 0.8 * (w - 1.0) * np.sign(pr[:, 1] - 50.0)
        m = geo.surface(P, 'earth', geo.frame(seed=seed))
        if m.face_normals()[:, 1].mean() > 0.0: m.F = m.F[:, ::-1]
        m.recompute_normals(angle=70)
        out.add(m)
    return out


def revetment_wattle(lod=0, seed=0, length=64):
    """wattle revetment: withies woven between stakes every ~16 u, earth behind (same footprint as revetment_planks: x +-length/2,
    trench face at y ~0.3, 96 high)"""
    rng = np.random.RandomState(seed)
    m = geo.Mesh()
    hl = length / 2.0
    m.add(earth_back(-hl - 2, hl + 2, -2, 100, y=3.4, seed=seed, nx=(6 if lod == 0 else 2) * int(length / 32), nz=12 if lod == 0 else 4))
    ns = int(round(length / 16.0)); gap = length / ns
    top = 92.0 + rng.uniform(-2, 2)
    m.add(earth_lip_toe(-hl - 2, hl + 2, seed, lod))
    m.add(weave(-hl - 1, hl + 1, 0.0, top, 2.0, gap, lod=lod, seed=seed, part=geo.frame(seed=seed, tone=rng.rand())))
    for j in range(ns + 1):
        x = -hl + j * gap + rng.uniform(-1.2, 1.2)
        m.add(post(x, 1.9, -2, top + rng.uniform(2, 7), r=1.7, seed=seed * 10 + j, lean=(rng.uniform(-1.5, 1.5), rng.uniform(-2, 0)), sides=7, lod=lod))
    return m


def revetment_hurdle(lod=0, seed=0, length=64):
    """hurdle revetment: portable woven panels (one per 64 u) with heavier end sails sharpened at the foot and a twisted binding
    along the top, each leaning back a little against the earth and held by two stakes"""
    rng = np.random.RandomState(seed)
    m = geo.Mesh()
    hl = length / 2.0
    m.add(earth_back(-hl - 2, hl + 2, -2, 100, y=3.6, seed=seed, nx=(6 if lod == 0 else 2) * int(length / 32), nz=12 if lod == 0 else 4))
    npan = max(1, int(round(length / 64.0))); pw = length / npan
    m.add(earth_lip_toe(-hl - 2, hl + 2, seed, lod, back=3.6))
    for k in range(npan):
        xa = -hl + k * pw + 0.6; xb = xa + pw - 1.2
        top = 86.0 + rng.uniform(-3, 3)
        lean = rng.uniform(1.5, 3.0)
        pm = geo.Mesh()
        pm.add(weave(xa + 1.5, xb - 1.5, 2.0, top, 0.0, (xb - xa) / 6.0, rowh=3.0, amp=0.8, bulge=1.3, lod=lod, seed=seed * 7 + k,
                     part=geo.frame(seed=seed + k, tone=0.3 + 0.4 * rng.rand()), phase=rng.rand() * np.pi))
        for x in (xa + 0.8, xb - 0.8):                            # end sails: heavier rods, pointed below the weave
            pts = [(x, -0.4, -6.0), (x, -0.4, 0.0), (x, -0.4, top + 1.5)]
            pm.add(geo.tube(pts, [0.3, 1.5, 1.4], sides=6 if lod == 0 else 4, mat='bark', part=geo.frame(seed=seed * 13 + k, stripped=0.5), caps=True))
        bind = np.array([(x, -0.6 + 0.35 * np.sin(x * 0.9), top + 0.6 + 0.4 * np.cos(x * 0.9)) for x in np.linspace(xa + 1, xb - 1, 24 if lod == 0 else 8)])
        pm.add(geo.tube(bind, 1.0, sides=5 if lod == 0 else 3, mat='withy', part=geo.frame(seed=seed * 17 + k), caps=True))
        pm.transform(geo.rot('x', -lean))                         # top leans back into the earth (+y)
        pm.V[:, 1] -= 2.6                                         # its top stays in front of the earth (and the map's trench wall at ~4)
        m.add(pm)
        for x in (xa + pw * 0.22, xb - pw * 0.22):                # stakes in front holding it
            m.add(post(x + rng.uniform(-2, 2), -4.7, -2, top - rng.uniform(4, 14), r=1.5, seed=seed * 19 + k * 3 + int(x), lean=(0, rng.uniform(-1, 0)), sides=6, lod=lod))
    return m


def corrugated_sheet(w, h, p=2.6, a=0.55, nseg=None, mat='galv', part=None, lod=0, dent=0.0, seed=0):
    nx = int(w / p * (6 if lod == 0 else 2)); nz = 6 if lod == 0 else 2
    xs = np.linspace(-w / 2, w / 2, nx + 1); zs = np.linspace(0, h, nz + 1)
    X, Z = np.meshgrid(xs, zs, indexing='ij')
    Y = a * np.sin(X * 2 * np.pi / p)
    if dent:
        Y += dent * fbm(X * 0.05 + seed, Z * 0.05, seed, 3, seed=8) * 4
    P = np.stack([X, Y, Z], -1)
    f = geo.surface(P, mat, part or geo.frame(seed=seed))
    if f.face_normals()[:, 1].mean() > 0: f.F = f.F[:, ::-1]
    f.recompute_normals(angle=89)
    b = geo.surface(P + np.array([0, 0.12, 0]), mat, part or geo.frame(seed=seed))
    if b.face_normals()[:, 1].mean() < 0: b.F = b.F[:, ::-1]
    b.recompute_normals(angle=89)
    f.add(b)
    return f


def revetment_iron(lod=0, seed=0, length=64):
    rng = np.random.RandomState(seed)
    m = geo.Mesh()
    hl = length / 2.0
    m.add(earth_back(-hl - 2, hl + 2, -2, 100, y=3.4, seed=seed + 5, nx=(6 if lod == 0 else 2) * int(length / 32), nz=12 if lod == 0 else 4))
    x = -hl - 1
    k = 0
    while x < hl + 1:
        sw = 27
        sh = geo.corrugated_sheet if False else corrugated_sheet(sw, 74 + rng.uniform(-2, 3), lod=lod, dent=0.3, seed=seed * 10 + k)
        sh.transform(geo.euler(rng.uniform(-2, 2), 0, rng.uniform(-1.5, 1.5)), (x + sw / 2, 1.2 + (k % 2) * 0.35, rng.uniform(-1, 1)))
        m.add(sh); x += sw - 3; k += 1
    # upper planks above the iron
    z = 74
    while z < 95:
        w = rng.uniform(7.5, 9)
        m.add(geo.plank(length + 4, w, 1.2, mat='wood', seg=1, div=(int(length / 16) if lod == 0 else 2, 1, 1), warp=0.5, seed=seed * 70 + int(z),
                        R=geo.euler(0, 0, 90), t=(0, 1.6, z + w / 2), tone=rng.rand()))
        z += w + 0.5
    pxs = (-22, 22) if length <= 64 else (-44, 0, 44)
    for j, x in enumerate(pxs):
        m.add(post(x + rng.uniform(-2, 2), -1.5, -2, 100 + rng.uniform(-2, 3), r=2.3, seed=seed * 13 + j, lean=(rng.uniform(-2, 2), rng.uniform(-3, 0)), lod=lod))
    return m


def firestep(lod=0, seed=0):
    """two-tier step against the front wall: top tread y in [-16,0] at z=40, lower tread y in [-30,-16] at z=20; length x in [-32,32]"""
    rng = np.random.RandomState(seed)
    m = geo.Mesh()
    sg = 2 if lod == 0 else 1
    def tread(z, y0, y1, k0):
        y = y0 + 0.2; kk = k0
        while y < y1 - 1:
            w = min(rng.uniform(7, 8.5), y1 - y)
            m.add(geo.plank(65, w, 1.5, mat='wood', seg=sg, div=(8 if lod == 0 else 2, 1, 1), warp=0.4, seed=seed * 50 + kk,
                            t=(rng.uniform(-0.5, 0.5), y + w / 2, z - 0.75), tone=rng.rand()))
            y += w + 0.4; kk += 1
    tread(40, -16, 0, 0)
    tread(20, -30, -16, 10)
    # risers
    for z0, z1, y in ((20, 40, -16.6), (0, 20, -30.6)):
        z = z0
        while z < z1 - 0.5:
            w = min(rng.uniform(6.5, 8), z1 - 1.5 - z)
            if w < 2: break
            m.add(geo.plank(64, w, 1.2, mat='wood', seg=sg, div=(8 if lod == 0 else 2, 1, 1), warp=0.3, seed=seed * 90 + int(z),
                            R=geo.euler(0, 0, 90), t=(0, y, z + w / 2), tone=rng.rand()))
            z += w + 0.3
    # stakes holding the risers
    for x in (-28, 0, 28):
        m.add(post(x + rng.uniform(-2, 2), -32.6, -1, 21, r=1.5, seed=seed + int(x) + 40, lod=lod, sides=7))
        m.add(post(x + rng.uniform(-2, 2), -18.4, 18, 41, r=1.5, seed=seed + int(x) + 80, lod=lod, sides=7))
    return m


def duckboard(lod=0, seed=0, length=64):
    rng = np.random.RandomState(seed)
    m = geo.Mesh()
    sg = 2 if lod == 0 else 1
    for y in (-7.5, 7.5):
        m.add(geo.plank(length, 3.5, 3.0, mat='wood', seg=sg, div=(6 if lod == 0 else 2, 1, 1), warp=0.3, seed=seed * 7 + int(y + 20),
                        R=geo.euler(rng.uniform(-0.6, 0.6), 0, 0), t=(0, y, 1.5), tone=rng.rand()))
    x = -length / 2 + 2
    k = 0
    while x < length / 2 - 1:
        w = rng.uniform(3.2, 3.8)
        broken = rng.rand() < 0.06
        if not broken:
            m.add(geo.plank(24 + rng.uniform(-1, 1), w, 1.0, mat='wood', seg=sg, div=(2, 1, 1), warp=0.35, seed=seed * 300 + k,
                            R=geo.euler(90 + rng.uniform(-2, 2), rng.uniform(-1, 1), 0), t=(x + w / 2, rng.uniform(-0.6, 0.6), 3.5 + rng.uniform(0, 0.25)), tone=rng.rand()))
        x += w + rng.uniform(1.2, 1.9); k += 1
    return m


def ladder(lod=0, seed=0, length=110):
    rng = np.random.RandomState(seed)
    m = geo.Mesh()
    sg = 2 if lod == 0 else 1
    for y in (-8, 8):
        m.add(geo.plank(length, 3.2, 2.2, mat='wood', seg=sg, div=(8 if lod == 0 else 2, 1, 1), warp=0.4, seed=seed + int(y) + 30,
                        R=geo.euler(0, -90, 0), t=(0, y, length / 2), tone=rng.rand()))
    z = 10
    while z < length - 4:
        m.add(geo.tube([[0, -9.5, z], [0, 9.5, z + rng.uniform(-0.5, 0.5)]], 0.9, sides=7 if lod == 0 else 4, mat='wood', part=geo.frame(seed=seed + int(z)), caps=True))
        z += 12
    return m


def tunnel_set(lod=0, seed=0, width=80.0, height=92.0):
    """mine-gallery timber set: two round props under a squared cap, a sill, and a few lagging boards over the cap (gallery runs along x)"""
    rng = np.random.RandomState(seed)
    m = geo.Mesh()
    sides = 9 if lod == 0 else 5
    for s in (-1, 1):
        y = s * (width / 2 - 4.5)
        m.add(geo.tube([(rng.uniform(-0.6, 0.6), y, -2), (rng.uniform(-0.6, 0.6), y + s * rng.uniform(-0.8, 0.4), height - 7)], [4.2, 3.9], sides=sides,
                       mat='bark', part=geo.frame(seed=seed + s)))
    m.add(geo.plank(width + 4, 7.5, 7.0, mat='wood', seg=1, div=(4, 1, 1), warp=0.6, seed=seed + 7, R=geo.euler(90, 0, 0), t=(0, 0, height - 3.5), tone=rng.rand()))
    m.add(geo.plank(width - 2, 5.0, 3.0, mat='wood', seg=1, div=(3, 1, 1), warp=0.3, seed=seed + 8, R=geo.euler(90, 0, 0), t=(0, 0, 0.5), tone=rng.rand()))
    if lod == 0:
        for k in range(3):
            m.add(geo.plank(22, 9.0, 1.4, mat='wood', seg=1, div=(2, 1, 1), warp=0.3, seed=seed + 20 + k,
                            t=(rng.uniform(-3, 3), -width / 3 + k * width / 3, height + 0.8), tone=rng.rand()))
    return m


SHELTER_R0, SHELTER_L, SHELTER_X = 46.0, 96.0, (-48.0, 58.0)
# Straight corrugated legs under the arch (13 Nov 2026, docs/REVIEW_WORLD_3.md W2): the plain half-arch was 42 u high inside, so the
# dressing station under it could not be entered even crouched (54 u) and the shelter collided as one solid mound. With 44-u legs the
# inside is 85.8 u at the crown and 83 u across a 32-u player box: room to stand on the stretchers' edges (the aisle between the two
# stretchers is 30 u, so a player steps 7-8 u up onto one) under 72 u. The hull is 11 convex pieces round the free inside.
SHELTER_LEG = 44.0
SHELTER_FOOT = 4.0         # iron, planks and earth run this far under the shelter's floor (the trench floor is not level)


def _shelter_profile(R, leg, nth, nleg):
    """the iron's cross-section from the right leg's foot, over the arch, down the left leg: (y, z, arc length from the right spring)"""
    out = []
    if leg > 0:
        for z in np.linspace(0.0, leg, nleg + 1)[:-1]: out.append((R, z, z - leg))
    th = np.linspace(0, np.pi, nth + 1)
    for t in th: out.append((R * np.cos(t), leg + R * np.sin(t) * 0.92, t * R))
    if leg > 0:
        for z in np.linspace(leg, 0.0, nleg + 1)[1:]: out.append((-R, z, np.pi * R + (leg - z)))
    return np.array(out)


def shelter(lod=0, seed=0, leg=None):
    """elephant-iron shelter: corrugated arch on straight legs, length along x (96), opening at -x, earth/sandbags over"""
    import p_sandbag
    leg = SHELTER_LEG if leg is None else leg
    rng = np.random.RandomState(seed)
    m = geo.Mesh()
    R0 = SHELTER_R0; L = SHELTER_L
    nth = 24 if lod == 0 else 8
    nleg = int(np.ceil(leg / 6.5)) if lod == 0 else max(1, int(np.ceil(leg / 20.0)))
    prof = _shelter_profile(1.0, leg / R0, nth, nleg)          # unit profile: y and z scale with the corrugated radius below
    ccz = leg * 0.5                                             # the arch's own centre height (its inside faces turn toward it)

    def iron(xs, dr):
        """the sheet's inside: a grid over the profile and xs, dr smaller in radius; the feet run FOOT under the floor"""
        S_, X = np.meshgrid(prof[:, 2], xs, indexing='ij')
        # corrugations run around the arch (ridges along the arc), on into the legs
        R = R0 + 0.55 * np.sin(S_ * R0 * 2 * np.pi / 2.6 / 1.0) - dr
        on_leg = np.abs(prof[:, 0])[:, None] >= 0.999999
        Y = np.where(on_leg, np.sign(prof[:, 0])[:, None] * R, R * prof[:, 0][:, None])
        Z = np.where(on_leg, prof[:, 1][:, None] * R0, leg + R * np.sin(np.clip(prof[:, 2], 0, np.pi))[:, None] * 0.92)
        Z[0], Z[-1] = -SHELTER_FOOT, -SHELTER_FOOT
        return np.stack([X, Y, Z], -1)

    # 2 Dec 2026 (skink52: the walls z-fight, a gap round the mouth): three sheets overlapping by 3 u lay in one surface, and an outside
    # sheet 0.5 u off lay through the mouth's earth. Now the middle sheet laps 0.8 u inside the other two, nothing is doubled, the outside
    # (always under the mound) is gone, and the mouth's earth starts on the iron's own edge vertices. The back runs into the planks.
    edge = None
    for k, (x0, x1, dr) in enumerate(((-L / 2, -16.0, 0.0), (-17.5, 17.5, 0.8), (16.0, L / 2 + 2.2, 0.0))):
        P = iron(np.linspace(x0, x1, (14 if lod == 0 else 4) + 1), dr)
        if k == 0: edge = P[:, 0].copy()
        inner = geo.surface(P, 'galv', geo.frame(seed=seed * 7 + k))
        cen_ = inner.V[inner.F].mean(1)
        if (inner.face_normals() * np.stack([np.zeros(len(inner.F)), -cen_[:, 1], -(cen_[:, 2] - ccz)], 1)).sum(1).mean() < 0:
            inner.F = inner.F[:, ::-1]
        inner.recompute_normals(angle=89)
        m.add(inner)
    # the laps' edges (2 Dec 2026, skink52: detached faces seen from low down at the mouth): between the middle sheet (0.8 u in) and the
    # front / back sheet's end there was an open ring, and a ray going up through it saw the inside of the earth mound. One ring each.
    for xe, side in ((-16.0, -1), (16.0, 1)):
        ring = geo.surface(np.stack([iron(np.array([xe]), 0.79)[:, 0], iron(np.array([xe]), -0.05)[:, 0]], 1), 'galv', geo.frame(seed=seed * 7 + 9))
        if ring.face_normals()[:, 0].mean() * side < 0: ring.F = ring.F[:, ::-1]
        ring.recompute_normals(angle=89); m.add(ring)
    # earth mound over the arch, closed at the mouth and the back; its section has one point per point of the iron's edge
    nx = 20 if lod == 0 else 6
    x_front, x_back = -L / 2, L / 2 + 10
    s_ = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(edge, axis=0), axis=1))])
    a = -0.25 + s_ / s_[-1] * (np.pi + 0.5)
    xs = np.linspace(x_front, x_back, nx + 1)
    A, X = np.meshgrid(a, xs, indexing='ij')
    def lift(A):
        """the legs raise the mound over the arch; its flanks still meet the floor at the ends of the section"""
        s = lambda t: np.clip(t, 0, 1) ** 2 * (3 - 2 * np.clip(t, 0, 1))
        return leg * s((A + 0.25) / 0.5) * s((np.pi + 0.25 - A) / 0.5)
    def mound_pt(X, A):
        Rm = R0 + 14 + 6 * fbm(X * 0.05, A * 2, 3, 3, seed=9)
        return np.stack([X, Rm * np.cos(A) * 1.25, np.maximum(Rm * np.sin(A) * 0.9, -SHELTER_FOOT) + lift(A)], -1)
    P = mound_pt(X, A)
    mound = geo.surface(P, 'earth', geo.frame(seed=seed))
    c = mound.V[mound.F].mean(1)
    if (mound.face_normals()[:, 2] * np.sign(c[:, 2] + 1e-3)).mean() < 0: mound.F = mound.F[:, ::-1]
    mound.recompute_normals()
    m.add(mound)
    # mouth: earth face between the iron's edge (legs and arch) and the mound, facing -x, on both edges' own vertices
    outer_e = mound_pt(np.full(a.shape, x_front), a)
    cap = geo.surface(np.stack([edge, outer_e], 1), 'earth', geo.frame(seed=seed + 5))
    if cap.face_normals()[:, 0].mean() > 0: cap.F = cap.F[:, ::-1]
    cap.recompute_normals(angle=89); m.add(cap)
    # back: close the mound end facing +x
    outer_b = mound_pt(np.full(a.shape, x_back), a)
    cen = np.tile([x_back, 0, -SHELTER_FOOT], (len(a), 1)).astype(float)
    capb = geo.surface(np.stack([cen, outer_b], 1), 'earth', geo.frame(seed=seed + 6))
    if capb.face_normals()[:, 0].mean() < 0: capb.F = capb.F[:, ::-1]
    capb.recompute_normals(angle=89); m.add(capb)
    # earth behind the back planks: without it their 0.3-u joints showed the sky (the mound's end faces away)
    eb = iron(np.array([L / 2 + 3.4]), -1.0)[:, 0]
    back = geo.surface(np.stack([np.tile([L / 2 + 3.4, 0, -SHELTER_FOOT], (len(eb), 1)).astype(float), eb], 1), 'earth', geo.frame(seed=seed + 7))
    if back.face_normals()[:, 0].mean() > 0: back.F = back.F[:, ::-1]
    back.recompute_normals(angle=89); m.add(back)
    # back wall of planks (the lowest one starts under the floor)
    z = -SHELTER_FOOT
    while z < leg + 42:
        w = rng.uniform(7, 8.5)
        half = R0 if z < leg else np.sqrt(max(R0 ** 2 - ((z - leg) / 0.92) ** 2, 1))
        m.add(geo.plank(2 * half + 4, w, 1.3, mat='wood', seg=2 if lod == 0 else 1, div=(6 if lod == 0 else 1, 1, 1), seed=seed + int(z + SHELTER_FOOT),
                        R=geo.euler(90, 0, 90), t=(L / 2 + 2, 0, z + w / 2), tone=rng.rand()))
        z += w + 0.3
    # sandbag header over the mouth, bedded into the mound
    w, h = p_sandbag.wall(length=64, courses=2, lod=1 if lod else 0, seed=seed + 40, top=False)
    w.transform(geo.euler(90, 0, 0), (-L / 2 + 23, 0, R0 * 0.92 + 9 + leg))
    m.add(w)
    return m


def shelter_hulls(leg=None, thick=14.0, nseg=8):
    """convex collision pieces that leave the inside free: a slab per leg, nseg arch-shell sectors, the back wall. Each is the convex hull
    of its points (PhysicsHullFile, SingleHull). The shell's inside face is the iron's trough (R0 - 0.6); a sector's chord stands at
    most R0 (1 - cos(pi / 2 nseg)) = 0.9 u inside the arc."""
    leg = SHELTER_LEG if leg is None else leg
    R0 = SHELTER_R0; xf, xb = SHELTER_X; ri, ro = R0 - 0.6, R0 - 0.6 + thick
    out = []
    for s in (-1, 1):
        out.append(np.array([[x, y, z] for x in (xf, xb) for y in (s * ri, s * ro) for z in (-3.0, leg)]))
    th = np.linspace(0, np.pi, nseg + 1)
    for a, b in zip(th[:-1], th[1:]):
        out.append(np.array([[x, r * np.cos(t), leg + r * np.sin(t) * 0.92] for x in (xf, xb) for r in (ri, ro) for t in (a, b)]))
    xw = SHELTER_L / 2 + 2 - 0.65                              # the back planks' front face
    sec = [(ri, -3.0), (ri, leg)] + [(ri * np.cos(t), leg + ri * np.sin(t) * 0.92) for t in np.linspace(0, np.pi, 13)] + [(-ri, leg), (-ri, -3.0)]
    out.append(np.array([[x, y, z] for x in (xw, xb) for (y, z) in sec]))
    return out


def specs():
    out = {}
    for v in range(2):
        out['revet_planks_%s' % 'ab'[v]] = dict(lods=[revetment_planks(0, 3 + v), revetment_planks(1, 3 + v)], size=1024, ground=0.0,
                                               shaders={'wood': W_REV, 'bark': S.bark, 'earth': S.earth}, surface='wood',
                                               hulls=[np.array([[x, y, z] for x in (-32, 32) for y in (0, 6) for z in (0, 96)])])
    out['revet_planks_broken'] = dict(lods=[revetment_planks(0, 7, True), revetment_planks(1, 7, True)], size=1024, ground=0.0,
                                      shaders={'wood': W_REV, 'bark': S.bark, 'earth': S.earth}, surface='wood',
                                      hulls=[np.array([[x, y, z] for x in (-32, 32) for y in (0, 6) for z in (0, 96)])])
    out['revet_iron'] = dict(lods=[revetment_iron(0, 2), revetment_iron(1, 2)], size=1024, ground=0.0, metal=True,
                             shaders={'wood': W_REV, 'bark': S.bark, 'earth': S.earth, 'galv': S.galvanised}, surface='metal',
                             hulls=[np.array([[x, y, z] for x in (-32, 32) for y in (0, 6) for z in (0, 96)])])
    for nm, fn, sd in (('revet_planks_a_128', lambda l: revetment_planks(l, 13, length=128), 0), ('revet_planks_b_128', lambda l: revetment_planks(l, 14, length=128), 0),
                       ('revet_iron_128', lambda l: revetment_iron(l, 12, length=128), 0), ('revet_planks_broken_128', lambda l: revetment_planks(l, 17, True, length=128), 0)):
        out[nm] = dict(lods=[fn(0), fn(1)], size=1024, ground=0.0, metal='iron' in nm,
                       shaders={'wood': W_REV, 'bark': S.bark, 'earth': S.earth, 'galv': S.galvanised}, surface='wood',
                       hulls=[np.array([[x, y, z] for x in (-64, 64) for y in (0, 6) for z in (0, 96)])])
    W_WITHY = lambda c: S.bark(c, char_amount=0.15)
    for nm, fn in (('revet_wattle', lambda l: revetment_wattle(l, 21)), ('revet_wattle_128', lambda l: revetment_wattle(l, 22, length=128)),
                   ('revet_hurdle', lambda l: revetment_hurdle(l, 23)), ('revet_hurdle_128', lambda l: revetment_hurdle(l, 24, length=128))):
        L_ = 128 if nm.endswith('_128') else 64
        out[nm] = dict(lods=[fn(0), fn(1)], size=1024, ground=0.0, shaders={'withy': W_WITHY, 'bark': S.bark, 'earth': S.earth}, surface='wood',
                       hulls=[np.array([[x, y, z] for x in (-L_ / 2, L_ / 2) for y in (-3, 4) for z in (0, 96)])])
    out['duckboard_128'] = dict(lods=[duckboard(0, 5, 128), duckboard(1, 5, 128)], size=1024, ground=0.0, shaders={'wood': W_DUCK}, surface='wood',
                                hulls=[np.array([[x, y, z] for x in (-64, 64) for y in (-11, 11) for z in (0, 4.2)])])
    out['firestep'] = dict(lods=[firestep(0, 1), firestep(1, 1)], size=1024, ground=0.0,
                           shaders={'wood': W_STEP, 'bark': S.bark}, surface='wood',
                           hulls=[np.array([[x, y, z] for x in (-32, 32) for y in (-16, 0) for z in (0, 40)]),
                                  np.array([[x, y, z] for x in (-32, 32) for y in (-30, -16) for z in (0, 20)])])
    out['duckboard'] = dict(lods=[duckboard(0, 1), duckboard(1, 1)], size=512, ground=0.0, shaders={'wood': W_DUCK}, surface='wood',
                            hulls=[np.array([[x, y, z] for x in (-32, 32) for y in (-11, 11) for z in (0, 4.2)])])
    out['ladder'] = dict(lods=[ladder(0, 2)], size=512, ground=0.0, shaders={'wood': S.wood}, surface='wood', hulls=[])
    out['tunnel_set'] = dict(lods=[tunnel_set(0, 3), tunnel_set(1, 3)], size=512, ground=0.0, shaders={'wood': S.wood, 'bark': S.bark}, surface='wood',
                             stock={'wood': ['boards', 'boards_dark'], 'bark': 'bark'},
                             hulls=[np.array([[x, y, z] for x in (-4, 4) for y in (s * 31, s * 40) for z in (0, 88)]) for s in (-1, 1)])
    out['shelter'] = dict(lods=[shelter(0, 4), shelter(1, 4)], size=2048, ground=0.0, metal=True,
                          shaders={'wood': S.wood, 'earth': S.earth, 'galv': S.galvanised, 'burlap': S.burlap}, surface='dirt',
                          hulls=shelter_hulls())      # 11 convex pieces round a walkable inside (was one hull over the mound: the old arch was too low to stand in)
    return out
