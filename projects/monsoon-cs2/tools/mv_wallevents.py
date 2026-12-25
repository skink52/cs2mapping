"""mg_monsoon round 7 D (plan item 4): large, unevenly spaced events on the ring and B court walls, so 640 u of the same bay does not repeat
for kilometres. build(W) runs at the very end of mv_places.build(), after every draw of every other stage: it registers no footprint, adds
nothing to the stone mask and uses only its own random streams, so nothing else in the map moves. MV_WALL_R7=0 (mv_moss.R7) turns this and
the weathering of the stone (mv_moss.weather) off.

  banyan    a strangler fig on the crest (one stock banyan prop) with its roots world-meshed over the coping and down the face to the ground,
            forking, spreading and running out over the soil; thin aerial roots hang free
  slump     a patch of the facing has fallen off: rubble core behind a ragged edge of displaced facing blocks, a heap of rubble and
            blocks under it (only in the closed band behind the FOOT line, where nobody walks)
  creeper   two or three creeper_curtain props (tools/p_walls.py) over the crest, lapped, with lianas among them

Everything is non-solid (physicsType none / solid 0), vis-excluded and laid on the real faces (rays on W.view_solids, as the vines).
Wall tops, thickness, collision, clips and nav are untouched. World meshes are merged per event and unfaded: one draw per material.
AI-generated (Claude) for skink52, 22 Dec 2026. Generated and rendered offline; not compiled, not seen in game."""
import math, os, zlib
import numpy as np
import layout as L
import mv_khmer as KH
import mv_moss as MOSS
import vmesh
from noise import fbm

ROOT_MAT = 'materials/models/props/de_ancient/ancient_foliage/hr_ancient_blend_banyan_trunk-moss02-wet-b.vmat'
_AW = 'materials/models/props/de_ancient/ancient_walls/'
CORE_MAT = _AW + 'hr_ancient_blend_wall_01_rubble_grey-moss-wet-b.vmat'
RIM_MAT = 'materials/de_ancient/hr_ancient_blend_wall_stone_04_grey-moss-wet-b.vmat'
BLOCK_MAT = _AW + 'hr_ancient_blend_wall_04_individual_bricks_grey-moss-wet-b.vmat'
for _m in (ROOT_MAT, CORE_MAT, BLOCK_MAT): vmesh.TEX_SIZE[_m] = (1024, 1024)
AZF = 'models/props/de_aztec/hr_aztec/aztec_foliage/'
STATS = {}

# (kind, run, t along the run, side (+1 inside), options). Placed by eye from the review cameras: never two of a kind side by side, no even
# spacing, gates kept clear; under 20 % of the ring's length, the rest stays quiet
EVENTS = [
    ('banyan', 'ring_5', 1745.0, 1, dict(tree='medium_01', scale=1.25, yaw=200.0, n=13, spread=250.0)),       # behind the T camp
    ('slump', 'ring_5', 2215.0, 1, dict(a=170.0, h=390.0)),
    ('creeper', 'ring_5', 2745.0, 1, dict(set='aba')),
    ('creeper', 'ring_4', 6480.0, 1, dict(set='ab')),
    ('slump', 'ring_4', 5600.0, 1, dict(a=150.0, h=350.0)),
    ('banyan', 'ring_4', 1720.0, 1, dict(tree='medium_03', scale=0.95, yaw=40.0, n=10, spread=190.0)),
    ('banyan', 'ring_0', 3230.0, 1, dict(tree='medium_01', scale=1.25, yaw=90.0, n=12, spread=230.0)),          # the SW chamfer
    ('slump', 'ring_0', 1110.0, 1, dict(a=190.0, h=420.0)),
    ('creeper', 'ring_0', 600.0, 1, dict(set='ba')),
    ('banyan', 'ring_1', 7380.0, 1, dict(tree='medium_01', scale=1.25, yaw=20.0, n=13, spread=250.0)),        # behind the CT firebase
    ('creeper', 'ring_1', 1230.0, 1, dict(set='ba')),
    ('creeper', 'ring_2', 900.0, 1, dict(set='ab')),
    ('slump', 'ring_2', 1630.0, 1, dict(a=185.0, h=440.0)),
    ('banyan', 'ring_3', 1080.0, 1, dict(tree='medium_03', scale=1.0, yaw=300.0, n=11, spread=210.0)),        # the NE chamfer
    ('slump', 'ring_3', 2980.0, 1, dict(a=165.0, h=360.0)),
    ('banyan', 'court_s', 1800.0, 1, dict(tree='small_01', scale=1.05, yaw=60.0, n=9, spread=150.0, rmax=13.0)),   # flag B's court
    ('creeper', 'court_s', 2240.0, 1, dict(set='b')),
    ('creeper', 'court_n', 2080.0, 1, dict(set='a')),
]


def gz(x, y): return L.height(np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(y, float)))


def st(k, n=1): STATS[k] = STATS.get(k, 0) + n


# ---------------------------------------------------------------- the wall as a height field
class Face:
    """a stretch of one wall face as offsets out of its plane (s = side * T / 2), sampled by rays every DT x DZ; env = the smoothed outer
    envelope (what a root as thick as a leg can follow), raw = the stone itself"""
    DT, DZ, OUT = 8.0, 10.0, 70.0

    def __init__(self, W, run, tc, sd, half):
        import mv_overlay as OV
        from scipy import ndimage
        self.F, self.len = KH.run_frame(run); self.sd = sd; self.h = run['T'] / 2; self.run = run; self.tc = tc; F = self.F
        fc = getattr(W, '_wallev_faces', None)
        if fc is None: fc = W._wallev_faces = OV.Faces(W.view_solids)
        self.t = np.arange(tc - half, tc + half + 1, self.DT)
        self.g0 = float(gz(*self.xy(self.t, np.full(len(self.t), self.h + 20.0)).T).min())
        self.z = np.arange(self.g0 - 20.0, self.g0 + run['H'] + 160.0, self.DZ)
        raw = np.full((len(self.t), len(self.z)), np.nan); d = np.array([-F.n[0] * sd, -F.n[1] * sd, 0.0])
        for i, t in enumerate(self.t):
            p = self.xy([t], [self.h + self.OUT])[0]
            tt, _ = fc.cast(np.c_[np.full(len(self.z), p[0]), np.full(len(self.z), p[1]), self.z], d, reach=self.OUT + 60.0)
            raw[i] = self.OUT - tt
        ok = np.isfinite(raw) & (raw > -20.0)
        self.top = np.array([self.z[np.nonzero(r)[0].max()] + self.DZ * 0.5 if r.any() else self.g0 for r in ok])
        # the kit hung on the wall (not in view_solids): pilaster shafts, and the cornice under the coping
        for (px, py, pz) in pilasters(W):
            q = np.array([px, py]) - F.a; tq = float(q @ F.u); sq = float(q @ F.n) * sd
            if 0 < sq < self.h + 60.0 and self.t[0] - 40 < tq < self.t[-1] + 40:
                raw[np.ix_(np.abs(self.t - tq) < 34.0, (self.z > pz - 140.0) & (self.z < pz + 2.0))] = 33.0
        raw = np.where(np.isfinite(raw), raw, -40.0); self.raw = raw.copy()
        for i in range(len(self.t)):
            band = (self.z > self.top[i] - 150.0) & (self.z < self.top[i] - 24.0); raw[i, band] = np.maximum(raw[i, band], 19.0)
        fill = np.maximum(raw, -4.0)                                      # past an edge or over the crest: the plane itself
        self.env = np.maximum(ndimage.gaussian_filter(ndimage.maximum_filter(fill, (5, 3)), (2.0, 2.0)), ndimage.gaussian_filter(fill, 0.8))

    def xy(self, t, s):
        return self.F.a[None] + self.F.u[None] * np.asarray(t, float)[:, None] + self.F.n[None] * (np.asarray(s, float) * self.sd)[:, None]

    def at(self, A, t, z):
        i = np.clip((np.asarray(t, float) - self.t[0]) / self.DT, 0, len(self.t) - 1.001); j = np.clip((np.asarray(z, float) - self.z[0]) / self.DZ, 0, len(self.z) - 1.001)
        a, b = i.astype(int), j.astype(int); u, v = i - a, j - b
        return A[a, b] * (1 - u) * (1 - v) + A[a + 1, b] * u * (1 - v) + A[a, b + 1] * (1 - u) * v + A[a + 1, b + 1] * u * v

    def out(self): return np.array([self.F.n[0] * self.sd, self.F.n[1] * self.sd, 0.0])
    def top_at(self, t): return float(np.interp(t, self.t, self.top))

    def ground(self, t, s):
        """the ground under (t, s), read off a 16-u grid (layout.height is slow one point at a time)"""
        t = np.atleast_1d(np.asarray(t, float)); s = np.atleast_1d(np.asarray(s, float))
        if not hasattr(self, 'G'):
            self.gt = np.arange(self.t[0] - 120.0, self.t[-1] + 121.0, 16.0); self.gs = np.arange(0.0, self.h + 420.0, 16.0); A, B = np.meshgrid(self.gt, self.gs, indexing='ij')
            self.G = gz(*self.xy(A.ravel(), B.ravel()).T).reshape(A.shape)
        i = np.clip((t - self.gt[0]) / 16.0, 0, len(self.gt) - 1.001); j = np.clip((s - self.gs[0]) / 16.0, 0, len(self.gs) - 1.001); a, b = i.astype(int), j.astype(int); u, v = i - a, j - b; G = self.G
        return G[a, b] * (1 - u) * (1 - v) + G[a + 1, b] * u * (1 - v) + G[a, b + 1] * (1 - u) * v + G[a + 1, b + 1] * u * v

    def world(self, tsz): p = np.asarray(tsz, float); return np.c_[self.xy(p[:, 0], p[:, 1]), p[:, 2]]


def pilasters(W):
    k = getattr(W, '_wallev_kit', None)
    if k is None:
        import vmaplib
        k = W._wallev_kit = [tuple(float(v) for v in e.get('origin')) for e in vmaplib.new_children
                             if e.type == 'CMapEntity' and 'pilaster_06' in (e.get('entity_properties').get('model') or '')]
    return k


class Mesh:
    """the faces of one event, per material"""
    def __init__(self): self.g = {}

    def add(self, mat, v, f, uv, paint=0.0, tint=1.0):
        q = self.g.setdefault(mat, [[], [], [], [], []]); o = sum(len(a) for a in q[0]); v = np.asarray(v, float); n = len(v)
        q[0].append(v); q[1] += [[int(i) + o for i in fc] for fc in f]; q[2] += [[(float(a), float(b)) for a, b in u] for u in uv]
        q[3].append(np.full(n, paint) if np.ndim(paint) == 0 else np.asarray(paint, float)); q[4].append(np.full(n, tint) if np.ndim(tint) == 0 else np.asarray(tint, float))

    def write(self, W, smooth=None):
        for mat, (V, F, UV, PA, TI) in self.g.items():
            V = np.concatenate(V); pa = np.zeros((len(V), 4)); pa[:, 0] = np.clip(np.concatenate(PA), 0, 1)
            ti = np.ones((len(V), 4)); ti[:, :3] = np.clip(np.concatenate(TI), 0.35, 1)[:, None]; sm = (smooth or {}).get(mat, 40.0)
            vmesh.mesh_node(vmesh.polymesh_open(V.tolist(), F, [mat] * len(F), paint=pa, tint=ti, uvs=UV, smooth=sm), W.group, bake=mat != ROOT_MAT, shadows=True,
                            visexclude=True, physics='none', smoothing=sm)
            st('tris', sum(len(f) - 2 for f in F)); st('meshes')


# ---------------------------------------------------------------- roots
def root_tube(M, P, R, O, rng, flat=0.78, wide=1.22):
    """a root along P with radii R, oval: wide along the wall, flat out of it (O = the surface normal at each point)"""
    P = np.asarray(P, float); R = np.asarray(R, float); n = len(P); sides = 8 if R.max() > 9 else 6 if R.max() > 4 else 4
    D = np.gradient(P, axis=0); D /= np.linalg.norm(D, axis=1, keepdims=True) + 1e-9
    O = np.asarray(O, float); O = O - (O * D).sum(1, keepdims=True) * D; O /= np.linalg.norm(O, axis=1, keepdims=True) + 1e-9; A = np.cross(D, O)
    a = np.linspace(0, 2 * np.pi, sides, endpoint=False); lump = 1.0 + 0.10 * np.sin(np.arange(n)[:, None] * 0.9 + a[None] * 2 + rng.uniform(0, 6)) + rng.normal(0, 0.03, (n, sides))
    V = P[:, None] + (R[:, None] * lump)[..., None] * (np.cos(a)[None, :, None] * A[:, None] * wide + np.sin(a)[None, :, None] * O[:, None] * flat)
    circ = 2 * np.pi * float(R.mean()); u0 = rng.rand(); per = max(1, round(circ * 1.6 / 25.0)) / 4.0; s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]) * per / (1.7 * circ)      # bark drawn 1.7 x along the grain
    f, uv = [], []
    for i in range(n - 1):
        for k in range(sides):
            j = (k + 1) % sides; f.append([i * sides + k, i * sides + j, (i + 1) * sides + j, (i + 1) * sides + k])
            uv.append([(u0 + per * k / sides, s[i]), (u0 + per * (k + 1) / sides, s[i]), (u0 + per * (k + 1) / sides, s[i + 1]), (u0 + per * k / sides, s[i + 1])])
    if np.dot(np.cross(V[0, 1] - V[0, 0], V[1, 1] - V[0, 0]), V[0, 0] - P[0]) < 0: f = [q[::-1] for q in f]; uv = [q[::-1] for q in uv]
    V = V.reshape(-1, 3); nb = fbm(V[:, 0] * 0.012, V[:, 1] * 0.012, V[:, 2] * 0.012, 2, seed=1711) * 0.5 + 0.5
    M.add(ROOT_MAT, V, f, uv, np.clip(1.6 * (nb - 0.42), 0.0, 0.75), 0.80 + 0.20 * np.clip(nb + rng.uniform(-0.2, 0.2), 0, 1)); st('roots')


def grow(M, FC, rng, t0, t1, r0, z0=None, phi=0.0, depth=0, wander=0.11, end=None, out=1.0, fan=0.0, bole=0.0):
    """one root (fan: how far along the wall it has drifted at the foot; bole: how high up the trunk it starts): from the crest (t0 on the ridge, over the coping at t1) or a fork (z0) down the face to the ground and out over it; end: it
    stops at that share of the height instead"""
    P, R, O = [], [], []; h = FC.h; nw = FC.out(); up = np.array([0, 0, 1.0]); r = r0; ring = FC.run['kind'] == 'ring'
    if z0 is None:
        tp = FC.top_at(t1); e = float(FC.at(FC.env, t1, tp - 12.0)); cr = 40.0 if ring else 0.0
        if bole:                                                          # up the trunk: a flare, not a table top
            P += [(t0, 7.0 + r * 0.3, tp + cr + bole), (t0 + (t1 - t0) * 0.08, 10.0 + r * 0.4, tp + cr + bole * 0.55), (t0 + (t1 - t0) * 0.22, h * 0.36, tp + cr * 0.6 + bole * 0.20 + r * 0.4)]
            O += [nw, nw * 0.8 + up * 0.4, nw * 0.4 + up * 0.8]; R += [r * 0.45, r * 0.85, r * 1.15]
        else: P.append((t0, 0.0, tp + cr + r * 0.2)); O.append(up); R.append(r * 1.25)
        P += [(t0 + (t1 - t0) * 0.45, h * 0.66, tp + cr * 0.32 + r * 0.45), (t0 + (t1 - t0) * 0.82, h * 0.95 + 1.0, tp + r * 0.42), (t1, h + e + r * 0.35, tp - 4.0)]
        O += [up, up, nw * 0.7 + up * 0.7]; R += [r * 1.18, r * 1.08, r * 1.02]; t, z = t1, tp - 4.0
    else: t, z = t1, z0; P.append((t, h + float(FC.at(FC.env, t, z)) - r * 0.2, z)); O.append(nw); R.append(r * 0.9)
    H = z - FC.g0; step = 22.0 + r * 0.8; z_ = z; ts = t; a = phi; da = 0.0; kids = []; g = float(FC.ground(t, h + 24.0)[0]); stop = g if end is None else g + end * H
    lo, hi = FC.t[0] + 20.0, FC.t[-1] - 20.0
    while z > stop + 26.0 and len(P) < 70:
        da = 0.70 * da + rng.normal(0, wander); q = (z_ - z) / max(H, 1.0); want = ts + fan * q ** 1.4        # they hang: gravity, a slow spread to the foot, a little wander
        a = float(np.clip(a * 0.80 + da + 0.20 * math.atan2(want - t, 110.0), -0.85, 0.85))
        if t < lo + 40: a = max(a, 0.1)
        if t > hi - 40: a = min(a, -0.1)
        t += math.sin(a) * step; z -= math.cos(a) * step; f = (z_ - z) / max(H, 1.0); rr = r * (1.0 - 0.38 * f) * (1.0 + 0.09 * math.sin(len(P) * 0.7 + t0))
        if end is not None: rr *= max(0.12, 1.0 - ((z_ - z) / max(z_ - stop, 1.0)) ** 2)
        P.append((t, h + float(FC.at(FC.env, t, z)) + rr * 0.30, z)); R.append(rr); O.append(nw)
        if depth < 2 and rr > 5.0 and len(P) > 4 and f < 0.78 and rng.rand() < 0.115:
            s_ = 1 if rng.rand() < 0.5 else -1; kids.append((t, z, rr * rng.uniform(0.55, 0.78), a + s_ * rng.uniform(0.35, 0.75), s_ * rng.uniform(15, 80))); r *= 0.90; a -= s_ * rng.uniform(0.05, 0.2)
    if end is None:                                                       # out over the soil: off the plinth, along the ground, into it
        rr = R[-1]; ln = rng.uniform(60.0, 150.0) * out * (0.6 + rr / 14.0); s0 = P[-1][1]; k = max(3, int(ln / 26.0)); a2 = rng.uniform(-0.5, 0.5) + 0.5 * math.sin(a)
        for i in range(1, k + 1):
            q = i / k; s_ = s0 + ln * q ** 1.1 + 6; t += a2 * ln / k; a2 += rng.normal(0, 0.16); rq = rr * (1.0 - 0.62 * q)
            P.append((t, s_, float(FC.ground(t, s_)[0]) + rq * (0.42 - 1.55 * q ** 3))); R.append(rq); O.append(nw * max(0.0, 0.6 - q) + up)
    if len(P) >= 4: root_tube(M, FC.world(P), R, O, rng)
    for (tk, zk, rk, ak, fk) in kids: grow(M, FC, rng, tk, tk, rk, z0=zk, phi=ak, depth=depth + 1, wander=wander, fan=fk, end=None if rng.rand() < 0.6 else rng.uniform(0.05, 0.4), out=out)


def hang(M, FC, rng, t, l, r=1.6):
    """a thin aerial root hanging free from the crest"""
    tp = FC.top_at(t); e = float(FC.at(FC.env, t, tp - 12.0)); k = max(5, int(l / 34.0)); o = rng.uniform(5, 22); q = np.linspace(0, 1, k); ph = rng.uniform(0, 6)
    P = [(t, FC.h * 0.5, tp + 6.0), (t, FC.h + e + 3.0, tp - 1.0)] + [(t + 5 * math.sin(ph + 4 * v) * v, FC.h + e + 5.0 + o * math.sin(1.5 * v), tp - 6.0 - l * v) for v in q[1:]]
    root_tube(M, FC.world(P), [r * 1.3, r * 1.2] + [r * (1 - 0.7 * v) + 0.25 for v in q[1:]], [np.array([0, 0, 1.0])] * 2 + [FC.out()] * (k - 1), rng, 1.0, 1.0)


def prop(W, model, p, yaw, scale=1.0, rc='255 255 255', tag='wall'):
    """a non-solid, unfaded, unregistered prop_static (merged by the engine with its kind)"""
    e = W.prop(None, float(p[0]), float(p[1]), float(p[2]), float(yaw), stock=model, scale=scale, solid='0', reg=False, check=False, ring_ok=True, on_stone=True, tag=tag)
    if e is None: st('refused'); return None
    pr = e.attr('entity_properties')[2]; pr.attrs[:] = [a for a in pr.attrs if a[0] not in ('fademindist', 'fademaxdist')]
    if pr.attr('rendercolor') is not None: pr.attr('rendercolor')[2] = rc
    st('props'); return e


def banyan(W, FC, rng, tree='medium_01', scale=1.0, yaw=0.0, n=12, spread=230.0, rmax=23.0):
    M = Mesh(); tc = FC.tc; ring = FC.run['kind'] == 'ring'
    q = np.linspace(-1, 1, n) + rng.normal(0, 0.05, n); order = rng.permutation(n)
    for i, u in enumerate(q):                                             # the thick ones in the middle, but not evenly
        r = rmax if order[i] < 2 else rmax * (1.0 - 0.55 * abs(u)) * rng.choice([1.0, 0.72, 0.5], p=[0.4, 0.35, 0.25])
        grow(M, FC, rng, tc + 17.0 * scale * u, tc + spread * (0.30 * u + 0.26 * u * abs(u)), max(r, 3.6), phi=0.45 * u + rng.normal(0, 0.10), wander=0.07 if r > 9 else 0.11, fan=spread * 0.45 * u + rng.normal(0, 25), bole=rng.uniform(55.0, 120.0) * scale if r > 7 else 0.0)
    for i in range(int(n * 0.7)): grow(M, FC, rng, tc + rng.uniform(-30, 30), tc + rng.uniform(-0.7, 0.7) * spread, rng.uniform(1.8, 3.6), phi=rng.normal(0, 0.25), wander=0.13, end=rng.uniform(0.0, 0.55), depth=2, fan=rng.normal(0, 60))
    for i in range(n): hang(M, FC, rng, tc + rng.uniform(-0.8, 0.8) * spread, FC.run['H'] * rng.uniform(0.18, 0.62), rng.uniform(1.1, 2.4))
    M.write(W, {ROOT_MAT: 75.0})
    p = FC.world([(tc, 6.0 if ring else 2.0, FC.top_at(tc) + (26.0 if ring else -4.0))])[0]
    prop(W, AZF + 'hr_aztec_banyan_%s.vmdl' % tree, p, yaw, scale, rc='226 232 220', tag='heap')        # (map join) roots in the wall's stone on purpose: mv_placecheck 13


# ---------------------------------------------------------------- stone blocks
def _block_faces():
    idx = {}; n = 0
    for i in (0, 1):
        for j in (0, 1):
            for k in (0, 1):
                for ax in (0, 1, 2): idx[(i, j, k, ax)] = n; n += 1
    F = []
    for ax in (0, 1, 2):
        b, d = (ax + 1) % 3, (ax + 2) % 3
        for s in (0, 1):
            lp = []
            for (x, y) in ((0, 0), (1, 0), (1, 1), (0, 1)):
                e = [0, 0, 0]; e[ax] = s; e[b] = x; e[d] = y; lp.append(idx[(e[0], e[1], e[2], ax)])
            F.append(lp)
        for x in (0, 1):
            for y in (0, 1):
                e0 = [0, 0, 0]; e0[b] = x; e0[d] = y; e1 = list(e0); e1[ax] = 1
                F.append([idx[(*e0, b)], idx[(*e1, b)], idx[(*e1, d)], idx[(*e0, d)]])
    for i in (0, 1):
        for j in (0, 1):
            for k in (0, 1): F.append([idx[(i, j, k, a)] for a in (0, 1, 2)])
    return F


_BF = _block_faces()


def block(c, size, R, rng, cham=0.10, jit=0.05):
    """a worn block: a box with cut edges, its 8 corners jittered -> (V, F) (24 points, 26 faces, 44 triangles)"""
    hs = np.asarray(size, float) / 2; ch = np.minimum(hs * 0.45, cham * float(np.min(size)) * 2 + 0.8); V = []; J = rng.normal(0, jit, (2, 2, 2, 3)) * hs
    for i in (0, 1):
        for j in (0, 1):
            for k in (0, 1):
                for ax in (0, 1, 2): q = hs - ch; q[ax] = hs[ax]; V.append(np.array([2 * i - 1, 2 * j - 1, 2 * k - 1.0]) * q + J[i, j, k])
    V = np.array(V) @ np.asarray(R).T + np.asarray(c, float); cen = V.mean(0)
    return V, [q if np.cross(V[q[1]] - V[q[0]], V[q[2]] - V[q[0]]) @ (V[q].mean(0) - cen) > 0 else q[::-1] for q in _BF]


def block_uv(V, F, rng, rep=128.0):
    out = []; o = rng.rand(2)
    for q in F:
        P = V[q]; a = int(np.argmax(np.abs(np.cross(P[1] - P[0], P[2] - P[0])))); i, j = [(1, 2), (0, 2), (0, 1)][a]
        out.append([(o[0] + p[i] / rep, o[1] - p[j] / rep) for p in P])
    return out


def rot(ax, a):
    c, s = math.cos(a), math.sin(a); return np.array([[[1, 0, 0], [0, c, -s], [0, s, c]], [[c, 0, s], [0, 1, 0], [-s, 0, c]], [[c, -s, 0], [s, c, 0], [0, 0, 1.0]]][ax])


def sheet(V, nu, nv, keep, n, uvf):
    """quads of an nu x nv grid of points whose four corners are kept, turned toward n -> (used point ids, faces, uvs)"""
    f, uv = [], []
    for i in range(nu - 1):
        for j in range(nv - 1):
            q = [i * nv + j, (i + 1) * nv + j, (i + 1) * nv + j + 1, i * nv + j + 1]
            if not all(keep[k] for k in q): continue
            if np.cross(V[q[1]] - V[q[0]], V[q[2]] - V[q[0]]) @ n < 0: q = q[::-1]
            f.append(q); uv.append([uvf(k) for k in q])
    used = sorted({k for q in f for k in q}); mp = {k: n_ for n_, k in enumerate(used)}
    return used, [[mp[k] for k in q] for q in f], uv


def slump(W, FC, rng, a=170.0, h=390.0):
    """the fallen facing and its heap"""
    from scipy import ndimage
    M = Mesh(); tc = FC.tc; F = FC.F; hw = FC.h; g = float(FC.ground(tc, hw + 24.0)[0]); ph = rng.uniform(0, 6.28, 4); nw = FC.out(); zc = g + h * 0.50
    B = np.c_[np.r_[F.u, 0.0], nw, [0, 0, 1.0]]                            # columns: along, out, up
    def ins(t, z):
        v = (z - zc) / (h * 0.52); w = a * (0.98 - 0.30 * v + 0.10 * np.sin(z * 0.021 + ph[0]) + 0.07 * np.sin(z * 0.05 + ph[1])); x = (t - tc - 34.0 * np.sin(z * 0.008 + ph[2])) / w
        return x * x + np.abs(v) ** 2.6 + 0.16 * np.sin(t * 0.045 + ph[3]) * np.sin(z * 0.04) < 0.93
    # the core: a bumpy rubble sheet over the facing's outer envelope, its edge run back into the stone under the rim blocks
    T = np.arange(tc - a * 1.5, tc + a * 1.5 + 1, 15.0); Z = np.arange(g - 8.0, zc + h * 0.62, 15.0); TT, ZZ = np.meshgrid(T, Z, indexing='ij'); IN = ins(TT, ZZ)
    dist = ndimage.distance_transform_edt(np.pad(IN, 1))[1:-1, 1:-1]; wall = FC.at(FC.env, TT, ZZ)
    nb = fbm(TT.ravel() * 0.03, ZZ.ravel() * 0.03, np.full(TT.size, 3.1), 3, seed=int(ph[0] * 100)).reshape(TT.shape)
    S = hw + np.where(dist > 0, wall + 2.5 + 5.5 * np.clip(nb + 0.5, 0, 1.4), wall - 4.0); V = FC.world(np.c_[TT.ravel(), S.ravel(), ZZ.ravel()])
    used, f, uv = sheet(V, len(T), len(Z), ndimage.binary_dilation(IN, iterations=1).ravel(), nw, lambda k: (TT.ravel()[k] / 150.0, -ZZ.ravel()[k] / 150.0))
    dp = np.clip(dist.ravel()[used] / 3.0, 0, 1); nu = nb.ravel()[used]
    M.add(CORE_MAT, V[used], f, uv, np.clip(0.25 + 0.9 * nu + 0.35 * (1 - (ZZ.ravel()[used] - g) / h), 0, 0.85), (0.76 - 0.20 * dp) * (0.90 + 0.18 * np.clip(nu + 0.5, 0, 1)))
    # the rim: facing blocks left hanging round the hole, some turned or half out; a few still held inside it
    cw, ch = 40.0, 23.0; k = 0; z = g + 40.0
    while z < zc + h * 0.62:
        for t in np.arange(tc - a * 1.5 - (cw * 0.5 if k % 2 else 0.0), tc + a * 1.5, cw):
            i = bool(ins(t, z)); near = any(bool(ins(t + dx, z + dz)) != i for dx, dz in ((cw * 0.8, 0), (-cw * 0.8, 0), (0, ch), (0, -ch)))
            if not ((not i and near and rng.rand() < 0.93) or (i and rng.rand() < (0.42 if near else 0.045))): continue
            pr = rng.uniform(6, 12) + (rng.uniform(2, 10) if rng.rand() < 0.22 else 0); e = float(FC.at(FC.env, t, z)); d = pr + 14.0
            R = B @ rot(2, rng.normal(0, 0.07)) @ rot(0, rng.normal(0, 0.05) - (0.12 if i else 0)) @ rot(1, rng.normal(0, 0.12 if i else 0.035))
            v, fc = block(FC.world([(t + rng.uniform(-3, 3), hw + e + pr - d / 2, z)])[0], (cw * rng.uniform(0.72, 1.05), d, ch * rng.uniform(0.86, 1.02)), R, rng, 0.09)
            M.add(RIM_MAT, v, fc, block_uv(v, fc, rng, 205.0), rng.uniform(0.0, 0.45), rng.uniform(0.74, 0.92)); st('blocks')
        z += ch; k += 1
    # the heap: a rubble cone against the foot, blocks on it and rolled out in front of it
    A, D, HM = a * 1.35, 175.0, min(120.0, h * 0.30); s0 = hw - 6.0; TT, SS = np.meshgrid(np.linspace(tc - A, tc + A, 23), np.linspace(s0, s0 + D, 11), indexing='ij')
    lob = 1.0 + 0.16 * np.sin(TT * 0.021 + ph[1]) + 0.10 * np.sin(TT * 0.05 + ph[2]); nb = fbm(TT.ravel() * 0.02, SS.ravel() * 0.02, np.full(TT.size, 9.0), 3, seed=4711).reshape(TT.shape)
    hp = np.clip(1.0 - np.hypot((TT - tc) / A, (SS - s0) / (D * lob)), 0, 1) ** 1.25
    ZH = FC.ground(TT.ravel(), SS.ravel()).reshape(TT.shape) + HM * hp * (1.0 + 0.35 * nb) + 7.0 * nb * (hp > 0.02) - np.where(hp < 0.03, 7.0, 0.0)
    surf = lambda t, s: float(ndimage.map_coordinates(ZH, [[(t - tc + A) / (2 * A) * 22], [(s - s0) / D * 10]], order=1, mode='nearest')[0])
    V = FC.world(np.c_[TT.ravel(), SS.ravel(), ZH.ravel()])
    used, f, uv = sheet(V, 23, 11, ndimage.binary_dilation(hp > 0.03).ravel(), np.array([0, 0, 1.0]), lambda k: (TT.ravel()[k] / 150.0, SS.ravel()[k] / 130.0))
    M.add(CORE_MAT, V[used], f, uv, np.clip(0.55 + 0.8 * nb.ravel()[used] - 0.25 * hp.ravel()[used], 0, 1), 0.72 + 0.12 * np.clip(hp.ravel()[used] * 2, 0, 1))
    for i in range(48):
        far = rng.rand() ** 0.8; th = rng.uniform(0.0, math.pi); rr = far * rng.uniform(0.9, 1.22); t = tc + A * rr * math.cos(th); s = s0 + 8 + D * rr * math.sin(th)
        q = rng.uniform(26, 50) if rng.rand() < 0.22 + 0.25 * far else rng.uniform(9, 24); sz = np.array([q * rng.uniform(0.9, 1.5), q * rng.uniform(0.7, 1.0), q * rng.uniform(0.5, 0.8)])
        zz = surf(t, s) if rr < 0.98 and s < s0 + D else float(FC.ground(t, s)[0]); R = B @ rot(2, rng.uniform(0, 3.14)) @ rot(0, rng.normal(0, 0.38)) @ rot(1, rng.normal(0, 0.38))
        v, fc = block(FC.world([(t, s, zz + sz[2] * rng.uniform(0.02, 0.30))])[0], sz, R, rng, 0.10, 0.06)
        M.add(BLOCK_MAT, v, fc, block_uv(v, fc, rng), np.clip(rng.uniform(0.15, 0.75) * (0.35 + (v[:, 2] - v[:, 2].min()) / max(float(np.ptp(v[:, 2])), 1.0)), 0, 1), rng.uniform(0.72, 0.96)); st('blocks')
    M.write(W, {CORE_MAT: 60.0, BLOCK_MAT: 30.0, RIM_MAT: 30.0})
    for i in range(5):
        t = tc + rng.uniform(-0.8, 0.8) * A; s = s0 + rng.uniform(0.35, 1.0) * D; k = ('fern_b_edge_02', 'fern_b_edge_01', 'fern_c_edge_01')[rng.randint(3)]; p = FC.world([(t, s, surf(t, s) - 1.0)])[0]
        prop(W, KH.model(k), p, rng.uniform(0, 360), rng.uniform(1.1, 1.7), rc='226 240 206', tag='heap')


def creeper(W, FC, rng, set='ab'):
    """curtains over the crest, lapped, and a few lianas with them"""
    wd = dict(a=250.0, b=150.0); tot = sum(wd[c] for c in set) * 0.80; t = FC.tc - tot / 2; M = Mesh()
    for i, c in enumerate(set):
        w = wd[c] * 0.80; tm = t + w / 2; t += w; sc = rng.uniform(0.95, 1.15); sz = sc * rng.uniform(1.0, 1.15)
        if 'creeper_curtain_' + c not in W.built: st('no_model'); continue
        tp = FC.top_at(tm); e = float(FC.at(FC.env, tm, tp - 14.0)); p = FC.world([(tm, FC.h + e, tp + 3.0)])[0]
        prop(W, 'models/mv/creeper_curtain_%s/creeper_curtain_%s.vmdl' % (c, c), p, FC.F.yaw_n(FC.sd) - 90.0, (sc, sc, sz), rc=('238 244 226', '222 236 214', '246 244 220')[i % 3])
    for i in range(3 * len(set)): hang(M, FC, rng, FC.tc + rng.uniform(-0.5, 0.5) * tot, FC.run['H'] * rng.uniform(0.35, 0.85), rng.uniform(1.0, 2.0))
    for i in (-1, 1): q = FC.tc + i * rng.uniform(0.12, 0.42) * tot; grow(M, FC, rng, q, q, rng.uniform(2.6, 4.4), phi=rng.normal(0, 0.2), wander=0.12, depth=1)
    M.write(W, {ROOT_MAT: 75.0})


KINDS = dict(banyan=(banyan, 330.0), slump=(slump, 310.0), creeper=(creeper, 340.0))


def build(W, only=None):
    """every event -> stats"""
    if not MOSS.R7: return dict(off='MV_WALL_R7=0')
    STATS.clear(); runs = {r['name']: r for r in L.wall_runs()}
    for k in 'ab':                                                       # built before the map (build_all_props.py): its bounds come from props.json
        if 'creeper_curtain_' + k not in W.built: print('  wall events: creeper_curtain_%s is not built, its curtains are left out' % k)
    for kind, rn, t, sd, kw in EVENTS:
        if rn not in runs or (only and kind not in only and rn not in only): continue
        fn, half = KINDS[kind]; rng = np.random.RandomState(zlib.crc32(('%s/%s/%d' % (kind, rn, t)).encode()) % (1 << 31)); half = max(half, kw.get('spread', 0) * 1.25)
        run = runs[rn]
        if any(g[0] - 40 < t < g[1] + 40 for g in run['gaps']): st('in_gap'); continue
        FC = Face(W, run, t, sd, half)
        if kind == 'slump':                                              # the heap stands only where nobody walks
            q = FC.xy(np.linspace(t - 200, t + 200, 9).repeat(2), np.tile([60.0, 230.0], 9))
            if float(L.foot_dist(q[:, 0], q[:, 1]).min()) < 24.0: st('slump_in_play'); continue
        fn(W, FC, rng, **kw); st(kind)
    return dict(STATS)
