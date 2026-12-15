"""Small trench-life props: staved bucket, water barrel (standing / on its side), brazier, trench bench, tin pile, box periscope,
gas-alarm gong, entrenching tools (shovel, pick) leaning, spare-plank stack, hurricane lantern, loose sandbag pile, wire reel, field
telegraph pole with its wires to the next pole (tl_telepole) or without (tl_telepole_end)."""
import numpy as np
import geo
import shaders as S
from noise import fbm

IRON = lambda c: S.rust_steel(c, mud_top=2, edge_k=0.6)
TIN = lambda c: S.painted_steel(c, S._c(0.42, 0.40, 0.30), chip=0.45, mud_top=1, edge_k=0.7)
W = lambda c: S.wood(c, mud_top=3, wet=0.35)
ROPE = lambda c: S.canvas(c, base=S._c(0.55, 0.47, 0.33), mud_top=0)


def glass(c):
    n = c.n
    soot = np.clip(0.5 + 0.5 * fbm(c.P[:, 0] * 0.5, c.P[:, 1] * 0.5, c.P[:, 2] * 0.3, 3, seed=89), 0, 1)
    return dict(color=S.mix(S._c(0.42, 0.40, 0.33), S._c(0.10, 0.09, 0.08), soot * 0.8 + 0.2 * (c.P[:, 2] > 5.5)), rough=np.full(n, 0.15, np.float32), metal=np.zeros(n, np.float32), height=np.zeros(n, np.float32))


def label(c):
    """faded paper label: red, cream or slate by the part's tone, sun-bleached and stained, torn at the edges"""
    P = c.P; n = c.n
    tone = S.part_param(c, 'tone', 0.5)[:, None]
    base = np.where(tone < 0.34, S._c(0.52, 0.16, 0.10), np.where(tone < 0.67, S._c(0.78, 0.71, 0.55), S._c(0.30, 0.36, 0.42)))
    f = fbm(P[:, 0] * 0.9, P[:, 1] * 0.9, P[:, 2] * 0.9, 3, seed=91)
    band = (np.abs(np.sin(P[:, 2] * 2.4)) > 0.9).astype(np.float32)[:, None] * 0.25        # printed bands
    col = S.mix(base, S._c(0.80, 0.74, 0.60), np.clip(0.35 + 0.5 * f, 0, 1)[:, None] * 0.6) * (1 - band)
    col = S.mix(col, S._c(0.22, 0.16, 0.10), np.clip(f - 0.35, 0, 1)[:, None] * 1.4)
    return dict(color=col.astype(np.float32), rough=np.full(n, 0.88, np.float32), metal=np.zeros(n, np.float32), height=(0.02 * f).astype(np.float32))


def mirror(c):
    n = c.n
    g = fbm(c.P[:, 0] * 1.5, c.P[:, 1] * 1.5, c.P[:, 2] * 1.5, 2, seed=77)
    return dict(color=np.tile(S._c(0.10, 0.12, 0.14), (n, 1)) * (0.8 + 0.4 * g[:, None]).astype(np.float32), rough=np.full(n, 0.08, np.float32),
                metal=np.full(n, 0.6, np.float32), height=np.zeros(n, np.float32))


def coals(c):
    P = c.P
    g = fbm(P[:, 0] * 0.6, P[:, 1] * 0.6, P[:, 2] * 0.6, 3, seed=88)
    col = S.mix(S._c(0.05, 0.04, 0.04), S._c(0.55, 0.16, 0.04), np.clip(g * 1.4, 0, 1) ** 2)
    return dict(color=col, rough=np.full(c.n, 0.95, np.float32), metal=np.zeros(c.n, np.float32), height=0.3 * g)


def staved(r_of_z, z0, z1, n=14, gap=0.035, mat='wood', seed=0, lod=0, nz=8):
    """barrel/bucket wall of separate staves (seams visible)"""
    m = geo.Mesh()
    zs = np.linspace(z0, z1, nz + 1 if lod == 0 else 3)
    for k in range(n):
        a0 = 2 * np.pi * k / n + gap / 2; a1 = 2 * np.pi * (k + 1) / n - gap / 2
        th = np.linspace(a0, a1, 3 if lod == 0 else 2)
        TH, Z = np.meshgrid(th, zs, indexing='ij')
        R = r_of_z(Z) * (1 + 0.012 * np.sin(k * 2.3 + seed))
        P = np.stack([R * np.cos(TH), R * np.sin(TH), Z], -1)
        am = (a0 + a1) / 2
        fr = geo.frame(R=geo.rot('z', np.degrees(am)) @ geo.rot('y', -90), o=(0, 0, 0), seed=seed * 31 + k, tone=(k * 0.37) % 1)
        s = geo.surface(P, mat, fr)
        c = s.V[s.F].mean(1); c[:, 2] = 0
        if np.einsum('ij,ij->i', s.face_normals(), c).mean() < 0: s.F = s.F[:, ::-1]
        s.recompute_normals(angle=50); m.add(s)
        inner = geo.surface(P * np.array([0.93, 0.93, 1.0]), mat, dict(fr, R=fr['R'].copy(), o=fr['o'].copy()))
        ci = inner.V[inner.F].mean(1); ci[:, 2] = 0
        if np.einsum('ij,ij->i', inner.face_normals(), ci).mean() > 0: inner.F = inner.F[:, ::-1]
        inner.recompute_normals(angle=50); m.add(inner)
    return m


def hoop(r, z, w=0.9, t=0.25, mat='iron', seed=0, sides=24):
    return geo.lathe([(r, z - w / 2), (r + t, z - w / 2), (r + t, z + w / 2), (r, z + w / 2)], sides, mat, geo.frame(seed=seed))


def disk(r, z, mat, seed=0, sides=20, up=True):
    ring = [(np.cos(a) * r, np.sin(a) * r, z) for a in np.linspace(0, 2 * np.pi, sides, endpoint=False)]
    d = geo.disk(np.array([0, 0, z]), np.array(ring), np.array([0, 0, 1.0 if up else -1.0]), mat, geo.frame(seed=seed))
    return d


def bucket(lod=0, seed=0):
    rb, rt, H = 5.0, 6.2, 11.0
    rz = lambda z: rb + (rt - rb) * z / H
    m = staved(rz, 0, H, n=12, seed=seed, lod=lod)
    for z in (1.5, H - 1.6):
        m.add(hoop(rz(z) + 0.05, z, mat='iron', seed=seed + int(z)))
    m.add(disk(rb * 0.95, 0.6, 'wood', seed))
    m.add(disk(rb * 0.98, 6.0, 'water', seed + 3))            # muddy water inside
    th = np.linspace(0, np.pi, 12)
    pts = np.stack([np.cos(th) * (rt + 0.3), np.zeros(12), H + np.sin(th) * 5.5], 1)
    m.add(geo.tube(pts, 0.3, sides=6, mat='rope', part=geo.frame(seed=seed)))
    return m


def barrel(lod=0, seed=0):
    H, r0, r1 = 30.0, 9.0, 10.6
    rz = lambda z: r0 + (r1 - r0) * np.sin(np.pi * z / H)
    m = staved(rz, 0, H, n=16, seed=seed, lod=lod, nz=10)
    for z in (2.5, 8.0, H - 8.0, H - 2.5):
        m.add(hoop(rz(z) + 0.05, z, w=1.2, mat='iron', seed=seed + int(z)))
    m.add(disk(r0 * 0.93, H - 1.2, 'wood', seed + 1))          # head, slightly sunk
    m.add(disk(r0 * 0.93, 1.0, 'wood', seed + 2, up=False))
    # tin cup hanging on the rim
    cup = geo.lathe([(0.01, 0), (1.4, 0), (1.5, 2.6), (1.3, 2.6), (0.01, 0.3)], 12, 'tin', geo.frame(seed=seed))
    cup.transform(geo.rot('x', 90), (0, -r0 - 1.0, H - 3.0)); m.add(cup)
    return m


def brazier(lod=0, seed=0):
    m = geo.Mesh()
    body = geo.lathe([(6.5, 8), (7.2, 8), (7.6, 24), (6.9, 24), (6.2, 9)], 18, 'iron', geo.frame(seed=seed))
    m.add(body)
    for k in range(3):
        a = 2 * np.pi * k / 3
        m.add(geo.tube([(np.cos(a) * 6.8, np.sin(a) * 6.8, 9), (np.cos(a) * 9.5, np.sin(a) * 9.5, 0)], 0.5, sides=6, mat='iron', part=geo.frame(seed=seed + k)))
    m.add(disk(7.0, 21.5, 'coals', seed))
    # punched air holes in three rows
    for row, z in enumerate((12.5, 16.0, 19.5)):
        for k in range(10):
            a = 2 * np.pi * (k + 0.5 * row) / 10
            r = 6.4 + (7.4 - 6.4) * (z - 8) / 16 + 0.08
            h = geo.rbox(0.25, 1.3, 1.3, r=0.1, seg=1, mat='hole', part=geo.frame(seed=seed), center=(0, 0, 0))
            h.transform(geo.rot('z', np.degrees(a)), (np.cos(a) * r, np.sin(a) * r, z))
            m.add(h)
    rng = np.random.RandomState(seed)
    for k in range(9):
        a = rng.uniform(0, 2 * np.pi); r = rng.uniform(0, 4.5)
        c = geo.rbox(rng.uniform(1.5, 2.6), rng.uniform(1.2, 2.2), rng.uniform(1.0, 1.8), r=0.4, seg=1, mat='coals', part=geo.frame(seed=seed + k),
                     center=(np.cos(a) * r, np.sin(a) * r, 22.2))
        m.add(c)
    return m


def bench(lod=0, seed=0, L=56):
    m = geo.Mesh()
    m.add(geo.plank(L, 9.5, 1.6, mat='wood', seg=2, div=(4, 1, 1), warp=0.3, seed=seed, t=(0, 0, 16.2), tone=0.4))
    for x in (-L / 2 + 6, L / 2 - 6):
        for sy in (-1, 1):
            m.add(geo.plank(17.5, 3.0, 1.6, mat='wood', seg=1, div=(2, 1, 1), seed=seed + int(x) + sy,
                            R=geo.euler(0, -90 + sy * 12, 90), t=(x, sy * 2.2, 8.0), tone=0.6))
        m.add(geo.plank(9, 2.5, 1.2, mat='wood', seg=1, div=(1, 1, 1), seed=seed + 7 + int(x), R=geo.euler(90, 0, 0), t=(x, 0, 5.0), tone=0.3))
    return m


def tins(lod=0, seed=0):
    """ration tins (16 Dec 2026, skink52: some models still lacklustre): tapered bully-beef tins with their key strip, round jam tins
    with rolled rims and faded paper labels, one opened with its lid bent back, one dented, one on its side; same footprint as before"""
    rng = np.random.RandomState(seed)
    m = geo.Mesh()
    sides = 14 if lod == 0 else 8
    def jam(x, y, k, opened=False, dent=0.0, lying=False, z=0.0):
        h = rng.uniform(4.2, 5.2); r = rng.uniform(1.9, 2.2)
        prof = [(0.01, 0.05), (r - 0.15, 0.05), (r + 0.12, 0.2), (r + 0.12, 0.42), (r, 0.55), (r, h - 0.55), (r + 0.12, h - 0.42),
                (r + 0.12, h - 0.2), (r - 0.15, h - 0.05)]
        prof += [(r - 0.2, h - 0.25), (0.01, h - 0.3)] if not opened else [(r - 0.18, h - 0.4)]
        t = geo.lathe(prof, sides, 'tin', geo.frame(seed=seed + k))
        lab = geo.lathe([(r + 0.04, 0.75), (r + 0.04, h - 0.75)], sides, 'label', geo.frame(seed=seed + k, tone=rng.uniform(0, 1)))
        if lod == 0:
            seam = np.abs(np.angle(np.exp(1j * (np.arctan2(lab.V[:, 1], lab.V[:, 0]) - rng.uniform(0, 6.28))))) < 0.5   # torn label
            lab.V[seam] *= np.array([0.985, 0.985, 1.0])
        t.add(lab)
        if opened:                                  # dark inside, the lid cut most of the way round and bent up on its hinge
            t.add(disk(r - 0.2, h - 1.6, 'hole', seed + k, sides))
            lid = disk(r - 0.25, 0.0, 'tin', seed + k + 1, sides); lid.add(disk(r - 0.25, -0.02, 'tin', seed + k + 2, sides, up=False))
            lid.transform(geo.rot('y', -118), (r - 0.25, 0, h - 0.1)); t.add(lid)
        if dent:
            V = t.V; a = np.arctan2(V[:, 1], V[:, 0]); zz = V[:, 2] / h
            f = np.exp(-((np.angle(np.exp(1j * (a - 0.6))) / 0.55) ** 2) - ((zz - 0.55) / 0.22) ** 2) * dent
            V[:, :2] *= (1 - f)[:, None]; t.recompute_normals(angle=60)
        if lying: t.transform(geo.rot('x', 90) @ geo.rot('z', rng.uniform(0, 360)), (x, y, r + 0.12))
        else: t.transform(geo.rot('z', rng.uniform(0, 360)), (x, y, z))
        m.add(t)
        return h
    def bully(x, y, z, yaw, k, tilt=0.0):
        L, Wd, H = 4.4, 3.0, 2.7
        b = geo.rbox(L, Wd, H, r=0.45, seg=2 if lod == 0 else 1, mat='tin', part=geo.frame(seed=seed + 20 + k), center=(0, 0, H / 2))
        b.V[:, :2] *= (1 - 0.16 * b.V[:, 2:3] / H)                        # tapered so they nest
        lab = geo.rbox(L + 0.1, Wd + 0.1, H * 0.62, r=0.5, seg=1, mat='label', part=geo.frame(seed=seed + 20 + k, tone=0.1 + 0.15 * rng.rand()),
                       center=(0, 0, H * 0.48))
        lab.V[:, :2] *= (1 - 0.16 * lab.V[:, 2:3] / H)
        b.add(lab)
        if lod == 0:                                                         # the key strip round the top and the key on the end
            b.add(geo.tube(np.array([[np.cos(a) * (L / 2 - 0.25) * 0.86, np.sin(a) * (Wd / 2 - 0.2) * 0.86, H - 0.55] for a in np.linspace(0, 2 * np.pi, 17)]),
                           0.09, sides=4, mat='tin', part=geo.frame(seed=seed), caps=False))
            b.add(geo.tube(np.array([[L / 2 * 0.85 + 0.3, 0, H - 0.55], [L / 2 * 0.85 + 0.9, 0, H - 0.4]]), 0.14, sides=4, mat='iron', part=geo.frame(seed=seed)))
        b.transform(geo.euler(yaw, tilt, 0), (x, y, z)); m.add(b)
    h0 = jam(0.0, 0.0, 0); jam(4.4, 0.6, 1, dent=0.12); jam(-4.2, 1.0, 2, opened=True); jam(5.5, -4.5, 3, lying=True)
    bully(1.0, 4.4, 0, 20, 0); bully(-1.6, -4.0, 0, -35, 1); bully(1.2, 4.2, 2.7, 34, 2, tilt=4)
    jam(0.3, 0.1, 5, z=h0 - 0.02)                                                # one stood on the first
    return m

def periscope(lod=0, seed=0):
    """box periscope leaning on the parapet (16 Dec 2026 rebuild): a long wooden box with a slant-topped head and its window to the
    front, the eyepiece window low on the back under a hood, tin corner straps, a strip of hessian wrapped round the middle for
    camouflage, a cord for carrying"""
    m = geo.Mesh()
    L, bx, by = 42.0, 3.2, 4.0
    m.add(geo.rbox(bx, by, L - 4.5, r=0.3, seg=1, mat='wood', part=geo.frame(seed=seed, tone=0.6), center=(0, 0, (L - 4.5) / 2), div=(1, 1, 4)))
    head = geo.rbox(bx, by, 5.0, r=0.3, seg=1, mat='wood', part=geo.frame(seed=seed + 1, tone=0.55), center=(0, 0, L - 2.5))
    zt = head.V[:, 2] > L - 2.6
    head.V[zt, 2] = L - 2.6 + (head.V[zt, 2] - (L - 2.6)) + (head.V[zt, 0] + bx / 2) * 0.55         # slanted top, high at the back
    head.recompute_normals(angle=40); m.add(head)
    m.add(geo.rbox(0.3, by * 0.72, 3.2, r=0.08, seg=1, mat='mirror', part=geo.frame(seed=seed), center=(-bx / 2 - 0.02, 0, L - 2.4)))     # top window
    m.add(geo.rbox(0.3, by * 0.72, 3.0, r=0.08, seg=1, mat='mirror', part=geo.frame(seed=seed), center=(bx / 2 + 0.02, 0, 4.0)))          # eyepiece
    if lod == 0:
        hood = geo.rbox(1.4, by + 0.3, 0.35, r=0.1, seg=1, mat='tin', part=geo.frame(seed=seed + 2), center=(bx / 2 + 0.6, 0, 5.8))
        m.add(hood)
        for z in (0.6, 9.0, L - 13.0, L - 5.2, L - 0.6):                                                                          # tin straps
            m.add(geo.rbox(bx + 0.3, by + 0.3, 0.7, r=0.12, seg=1, mat='tin', part=geo.frame(seed=seed + int(z)), center=(0, 0, z)))
        wrap = geo.rbox(bx + 0.5, by + 0.5, 10.0, r=0.4, seg=1, mat='burlap', part=geo.frame(seed=seed + 3), center=(0, 0, 21.0), div=(1, 1, 3))
        wrap.V[:, :2] *= (1 + 0.05 * np.sin(wrap.V[:, 2:3] * 1.7 + seed)); wrap.recompute_normals(angle=50); m.add(wrap)
        cord = np.array([[bx / 2 - 0.1, by / 2 - 0.1, 8.0], [bx / 2 + 1.6, by / 2 + 0.3, 14.0], [bx / 2 + 1.8, by / 2 + 0.3, 22.0],
                         [bx / 2 + 0.9, by / 2 + 0.2, 30.0], [bx / 2 - 0.1, by / 2 - 0.1, L - 10.0]])
        m.add(geo.tube(cord, 0.18, sides=4, mat='rope', part=geo.frame(seed=seed + 4)))
    m.transform(geo.rot('y', -16))
    return m

def gong(lod=0, seed=0):
    """gas alarm: an empty shell case hanging from a post, a striker on a cord"""
    m = geo.Mesh()
    m.add(geo.tube([(0, 0, 0), (0, 0, 64)], 1.8, sides=8, mat='bark', part=geo.frame(seed=seed)))
    m.add(geo.tube([(0, 0, 60), (11, 0, 60)], 1.0, sides=6, mat='wood', part=geo.frame(seed=seed + 1)))
    m.add(geo.tube([(9.5, 0, 60), (9.5, 0, 52)], 0.15, sides=4, mat='iron', part=geo.frame(seed=seed)))
    case = geo.lathe([(0.01, 0), (3.6, 0), (3.6, 0.6), (3.3, 0.8), (3.3, 13.5), (3.0, 14), (2.9, 14)], 18, 'brass', geo.frame(seed=seed))
    case.transform(geo.rot('x', 180), (9.5, 0, 52)); m.add(case)
    m.add(geo.tube([(1.5, 0, 45), (6, 2, 38)], 0.12, sides=4, mat='rope', part=geo.frame(seed=seed)))
    m.add(geo.rbox(1.0, 1.0, 9, r=0.2, seg=1, mat='iron', part=geo.frame(seed=seed + 2), center=(6.3, 2.2, 33)))
    return m


def shovel(lod=0, seed=0):
    m = geo.Mesh()
    m.add(geo.tube([(0, 0, 9), (0, 0, 44)], 0.75, sides=7, mat='wood', part=geo.frame(seed=seed)))
    m.add(geo.tube([(-2.3, 0, 44), (2.3, 0, 44)], 0.55, sides=6, mat='wood', part=geo.frame(seed=seed + 1)))
    blade = geo.prism([(-4.2, 0), (4.2, 0), (4.6, 9), (0, 11.5), (-4.6, 9)], -0.18, 0.18, 'iron', geo.frame(seed=seed))
    blade.transform(geo.rot('z', 90)); m.add(blade)
    return m


def pick(lod=0, seed=0):
    m = geo.Mesh()
    m.add(geo.tube([(0, 0, 0), (0, 0, 34)], [0.9, 1.1], sides=7, mat='wood', part=geo.frame(seed=seed)))
    m.add(geo.tube([(-12, 0, 32.5), (-6, 0, 34.5), (0, 0, 35), (6, 0, 34.5), (12, 0, 32.0)], [0.15, 0.8, 1.2, 0.8, 0.3], sides=6, mat='iron', part=geo.frame(seed=seed)))
    return m


def tools_lean(lod=0, seed=0):
    m = geo.Mesh()
    a = shovel(lod, seed); a.transform(geo.euler(0, 0, -14), (-5, 0, 0)); m.add(a)
    b = pick(lod, seed + 1); b.transform(geo.euler(80, 0, -12), (6, -1, 0)); m.add(b)
    return m


def planks_stack(lod=0, seed=0):
    rng = np.random.RandomState(seed)
    m = geo.Mesh()
    z = 0.6
    for k in range(5):
        w = rng.uniform(6.5, 8.5)
        m.add(geo.plank(rng.uniform(52, 62), w, 1.2, mat='wood', seg=1, div=(3, 1, 1), warp=0.4, seed=seed + k,
                        R=geo.euler(rng.uniform(-6, 6), 0, 0), t=(rng.uniform(-2, 2), rng.uniform(-3, 3), z), tone=rng.rand()))
        z += 1.25
    for x in (-18, 18):
        m.add(geo.rbox(4, 12, 2.5, r=0.4, seg=1, mat='wood', part=geo.frame(seed=seed + 40 + x, tone=0.8), center=(x, 0, -0.6)))
    m.transform(t=(0, 0, 1.9))
    return m


def lantern(lod=0, seed=0):
    """hurricane lantern (16 Dec 2026 rebuild): fount with filler cap and wick knob, the two air tubes up the sides into the top
    plenum, a bulged globe inside a wire guard, chimney cap with its vent ring, wire bail"""
    m = geo.Mesh()
    sd = 18 if lod == 0 else 8
    F = lambda k: geo.frame(seed=seed + k)
    m.add(geo.lathe([(0.01, 0), (2.5, 0), (2.75, 0.25), (2.85, 0.9), (2.7, 1.6), (2.2, 1.95), (1.5, 2.1)], sd, 'tin', F(0)))       # fount
    m.add(geo.lathe([(1.45, 2.0), (1.65, 2.35), (1.65, 2.55), (1.35, 2.6)], sd, 'tin', F(1)))                                   # burner collar
    m.add(geo.lathe([(1.35, 2.5), (1.85, 3.2), (2.15, 4.6), (2.1, 5.9), (1.7, 7.0), (1.35, 7.5)], sd, 'glass', F(2)))           # globe
    m.add(geo.lathe([(1.35, 7.3), (2.45, 7.75), (2.5, 8.5), (2.1, 8.9), (1.1, 9.2)], sd, 'tin', F(3)))                         # plenum
    m.add(geo.lathe([(1.15, 9.1), (1.2, 9.9), (1.7, 10.2), (1.6, 10.6), (0.7, 11.0), (0.01, 11.05)], sd, 'tin', F(4)))          # chimney cap
    for sg in (-1, 1):                                                                                                            # air tubes
        m.add(geo.tube(np.array([[sg * 2.55, 0, 1.4], [sg * 2.95, 0, 2.6], [sg * 3.05, 0, 6.2], [sg * 2.55, 0, 7.9]]), 0.32,
                       sides=8 if lod == 0 else 4, mat='tin', part=F(5), caps=True))
    if lod == 0:
        m.add(geo.tube(np.array([[0.0, 2.6, 1.2], [0.0, 3.2, 1.2]]), 0.3, sides=8, mat='tin', part=F(6)))                   # wick knob
        m.add(geo.lathe([(0.01, 1.9), (0.55, 1.9), (0.55, 2.25), (0.01, 2.25)], 8, 'tin', F(7)).transform(t=(-1.2, -1.2, 0)))  # filler cap
        for a in np.radians([45, 135, 225, 315]):                                                                                  # guard wires
            m.add(geo.tube(np.array([[np.cos(a) * 2.0, np.sin(a) * 2.0, 2.4], [np.cos(a) * 2.45, np.sin(a) * 2.45, 4.6],
                                     [np.cos(a) * 2.4, np.sin(a) * 2.4, 6.2], [np.cos(a) * 2.2, np.sin(a) * 2.2, 7.7]]), 0.09, sides=4, mat='iron', part=F(8)))
        th = np.linspace(0, 2 * np.pi, 25)
        m.add(geo.tube(np.stack([np.cos(th) * 2.45, np.sin(th) * 2.45, np.full(25, 4.9)], 1), 0.09, sides=4, mat='iron', part=F(9), caps=False))
    th = np.linspace(0, np.pi, 12)                                                                                                # bail
    m.add(geo.tube(np.stack([np.cos(th) * 3.05, np.zeros(12), 7.9 + np.sin(th) * 4.2], 1), 0.13, sides=5 if lod == 0 else 3, mat='iron', part=F(10)))
    return m

def bag_pile(lod=0, seed=0):
    """loose sandbags: five filled bags dumped in a heap; since 16 Dec 2026 two empty sacks draped over them and earth spilled from a
    split bag"""
    import p_sandbag
    rng = np.random.RandomState(seed)
    m = geo.Mesh()
    # the five bags exactly as before (same draws): the pile at the CT support-trench dog-leg covers a slit in the bank (check_seams)
    spots = [(0, 0, 0, 10), (-11, 4, 0, -14), (10, -3, 0, 22), (-3, 1, 5.2, 4), (6, 2, 5.0, -18)]
    for k, (x, y, z, yaw) in enumerate(spots):
        b = p_sandbag.bag(seed=seed + k, squash=0.25 + 0.1 * rng.rand(), lod=1 if lod else 0)
        b.transform(geo.euler(yaw, rng.uniform(-4, 4), rng.uniform(-6, 6)), (x, y, z)); m.add(b)
    if lod == 0:
        # inside the old outline (x +-21.3, y +-11): patch_terrain freezes the bank under the pile by its model, and at the CT dog-leg a
        # wider pile opened a slit in the bank (check_seams, 16 Dec 2026)
        for k, (x, y, z, yaw) in enumerate([(-5, -2, 5.4, 20), (11, 2, 5.2, -35)]):       # empty sacks draped over the heap
            nu, nv = 9, 6
            u = np.linspace(-7, 7, nu + 1); v = np.linspace(-4.5, 4.5, nv + 1)
            U, Vv = np.meshgrid(u, v, indexing='ij')
            Z = (-0.016 * U ** 2 - 0.04 * Vv ** 2 + 0.8 * fbm(U * 0.2 + k * 7, Vv * 0.2, 0.3, 2, seed=seed + k)
                 + 0.7 * np.sin(U * 0.9 + k) * np.exp(-(Vv / 3.0) ** 2))
            P = np.stack([U, Vv, Z], -1)
            top = geo.surface(P, 'burlap', geo.frame(seed=seed + 40 + k, tone=0.7))
            if top.face_normals()[:, 2].mean() < 0: top.F = top.F[:, ::-1]
            bot = geo.surface(P - np.array([0, 0, 0.12]), 'burlap', geo.frame(seed=seed + 40 + k, tone=0.7))
            if bot.face_normals()[:, 2].mean() > 0: bot.F = bot.F[:, ::-1]
            sk = geo.Mesh(); sk.add(top); sk.add(bot); sk.recompute_normals(angle=60)
            sk.transform(geo.rot('z', yaw), (x, y, z)); m.add(sk)
        th = np.linspace(0, 2 * np.pi, 13)                                                 # spilled earth from the split bag
        for k, (x, y, r) in enumerate([(14.0, -5.5, 3.5), (16.5, -2.5, 2.4)]):
            rr = r * (1 + 0.25 * np.sin(th * 3 + k))
            P = np.stack([np.stack([x + np.cos(th) * rr * f, y + np.sin(th) * rr * f, np.full(13, (1 - f ** 2) * r * 0.32 - 0.1)], -1)
                          for f in (1.0, 0.6, 0.25, 0.01)], 1)
            sp = geo.surface(P, 'earth', geo.frame(seed=seed + 60 + k))
            if sp.face_normals()[:, 2].mean() < 0: sp.F = sp.F[:, ::-1]
            sp.recompute_normals(angle=60); m.add(sp)
    return m

def wire_reel(lod=0, seed=0):
    m = geo.Mesh()
    for y in (-6, 6):
        d = geo.lathe([(0.01, -0.7), (11, -0.7), (11, 0.7), (0.01, 0.7)], 20, 'wood', geo.frame(seed=seed + y, tone=0.7))
        d.transform(geo.rot('x', 90), (0, y, 11)); m.add(d)
    core = geo.lathe([(6.5, -5.3), (6.5, 5.3)], 20, 'wire', geo.frame(seed=seed))
    core.transform(geo.rot('x', 90), (0, 0, 11)); m.add(core)
    m.add(geo.tube([(0, -7.5, 11), (0, 7.5, 11)], 1.0, sides=8, mat='wood', part=geo.frame(seed=seed + 3)))
    pts = [(0, 3, 4.6), (-8, 6, 1.0), (-18, 4, 0.5), (-26, 9, 0.6)]
    m.add(geo.tube(pts, 0.25, sides=4, mat='wire', part=geo.frame(seed=seed)))
    return m


SPAN = 256.0        # the line's span: tools/patch_dress.py stretches a pole along x (scales) to the next pole and pitches it to meet it
WIRE_Z = (146.0, 139.0)


def telepole(lod=0, seed=0, wires=True):
    """field telegraph pole: a rough trimmed pole, crossarm with four glass insulators on iron pins, a lower arm with two, and (wires)
    six wires sagging to the next pole SPAN u along +x, where its insulators stand"""
    rng = np.random.RandomState(seed)
    m = geo.Mesh()
    H = 152.0
    pts = np.array([(0.0, 0.0, -8.0), (0.3, 0.2, 60.0), (0.0, 0.0, H)])
    m.add(geo.tube(pts, [3.4, 3.0, 2.5], sides=10 if lod == 0 else 6, mat='wood', part=geo.frame(seed=seed, tone=0.35), caps=True,
                   rnoise=lambda th, sl: 1 + 0.06 * np.sin(th * 3 + seed) + 0.03 * np.sin(sl * 0.2)))
    ins = []
    for z, ys in ((WIRE_Z[0], (-21.0, -10.0, 10.0, 21.0)), (WIRE_Z[1], (-15.0, 15.0))):
        hw = max(abs(y) for y in ys) + 4.0
        m.add(geo.rbox(3.0, hw * 2, 3.4, r=0.4, seg=1, mat='wood', part=geo.frame(seed=seed + int(z), tone=0.5), center=(0.0, 0.0, z - 4.2), div=(1, 4, 1)))
        for y in ys:
            m.add(geo.tube([(0.0, y, z - 6.0), (0.0, y, z - 1.0)], 0.35, sides=5 if lod == 0 else 3, mat='iron', part=geo.frame(seed=seed), caps=False))
            prof = [(0.0, -1.2), (1.1, -1.2), (1.3, -0.4), (0.8, 0.0), (1.0, 0.6), (0.6, 1.2), (0.0, 1.3)]
            g_ = geo.lathe(prof, sides=8 if lod == 0 else 5, mat='glass', part=geo.frame(seed=seed))
            g_.V = g_.V + np.array([0.0, y, z]); m.add(g_)
            ins.append((y, z + 0.2))
    # brace under the top arm
    m.add(geo.tube([(0.0, -16.0, WIRE_Z[0] - 6.0), (0.0, -2.0, WIRE_Z[0] - 22.0)], 0.5, sides=4, mat='iron', part=geo.frame(seed=seed), caps=False))
    m.add(geo.tube([(0.0, 16.0, WIRE_Z[0] - 6.0), (0.0, 2.0, WIRE_Z[0] - 22.0)], 0.5, sides=4, mat='iron', part=geo.frame(seed=seed), caps=False))
    if wires:
        n = 16 if lod == 0 else 6
        for k, (y, z) in enumerate(ins):
            sag = 9.0 + rng.uniform(-1.5, 2.5)
            xs = np.linspace(0.0, SPAN, n + 1)
            wp = np.stack([xs, np.full_like(xs, y), z - sag * 4 * (xs / SPAN) * (1 - xs / SPAN)], 1)
            m.add(geo.tube(wp, 0.22, sides=3, mat='wire', part=geo.frame(seed=seed + k), caps=False))
    return m


def _hull(m, pad=0.0):
    lo, hi = m.bounds()
    return [np.array([[x, y, z] for x in (lo[0] - pad, hi[0] + pad) for y in (lo[1] - pad, hi[1] + pad) for z in (lo[2], hi[2])])]


def specs():
    sh = dict(hole=lambda c: dict(color=np.tile(S._c(0.03, 0.02, 0.02), (c.n, 1)), rough=np.full(c.n, 0.9, np.float32), metal=np.zeros(c.n, np.float32), height=np.zeros(c.n, np.float32)),
              wood=W, iron=IRON, tin=TIN, rope=ROPE, brass=S.brass, glass=glass, coals=coals, bark=S.bark, wire=S.wire, burlap=S.burlap,
              label=label, mirror=mirror, earth=S.earth,
              water=lambda c: dict(color=np.tile(S._c(0.16, 0.13, 0.09), (c.n, 1)), rough=np.full(c.n, 0.08, np.float32), metal=np.zeros(c.n, np.float32), height=np.zeros(c.n, np.float32)))
    out = {}
    table = [('tl_bucket', bucket, 512, 'wood'), ('tl_barrel', barrel, 1024, 'wood'), ('tl_brazier', brazier, 512, 'metal'),
             ('tl_bench', bench, 512, 'wood'), ('tl_tins', tins, 512, 'metal'), ('tl_periscope', periscope, 512, 'wood'),
             ('tl_gong', gong, 512, 'wood'), ('tl_tools', tools_lean, 512, 'wood'), ('tl_planks', planks_stack, 512, 'wood'),
             ('tl_lantern', lantern, 512, 'metal'), ('tl_bagpile', bag_pile, 512, 'dirt'), ('tl_wirereel', wire_reel, 512, 'wood')]
    for name, w in (('tl_telepole', True), ('tl_telepole_end', False)):
        m0 = telepole(0, 41, w); m1 = telepole(1, 41, w)
        out[name] = dict(lods=[m0, m1], lod_thresholds=[0.0, 16.0], size=512, ground=0.0, metal=False, shaders=sh, surface='wood',
                         hulls=[np.array([[x, y, z] for x in (-3.4, 3.4) for y in (-3.4, 3.4) for z in (0, 150)])], res=0.25)
    for k, (name, fn, size, surf) in enumerate(table):
        m0 = fn(0, 11 + k); m1 = fn(1, 11 + k)
        solid = name not in ('tl_tins', 'tl_lantern', 'tl_tools', 'tl_gong')
        out[name] = dict(lods=[m0, m1], lod_thresholds=[0.0, 12.0], size=size, ground=0.0, metal=surf == 'metal', shaders=sh, surface=surf,
                         hulls=_hull(m0) if solid else [], res=0.25)
    return out
