"""mg_monsoon karst towers, second shape (round 7 A, PLAN_R7 item 1, 22 Dec 2026): limestone instead of striped cobble.

Was (gen 1-10): mv_terrain.karst_mesh put an even sine of ledges round every tower and painted moss from that sine, in a cobble-like rock
material with planar per-face uvs, so the biggest shapes on the skyline read as striped bottles. Here:
  - the wall between the foot and the crown is built from 5 uneven storeys. Each storey is a rounded polygon of about 9 vertical slab faces;
    where two storeys differ there is a broken ledge or an overhang, and none of them runs all the way round. Vertical solution grooves cut
    the faces. 88 columns, rows only where the ledges need them.
  - the material is Valve's natural rock face (groundrock04 / groundmoss02, the falls boulders' blend), uvs wrapped round the tower.
  - moss from the true normal (ledges), as runoff below the crown and the ledges, and at the foot; grooves darker, black water stains and
    ochre patches in the tint.
  - greenery hangs on the ledges (p_karst.py's models: non-solid, no fade so they merge, LODs).
What does not change (gen 10's numbers, bit for bit): the wall's lowest 170 u over the ground, every row from KEEP_TOP up, the crown fan and the rim arrays, so
the terrain hole, the landing discs, the nests, check_spawn's crown cells and the clip cylinders see the same rock. The wall stays inside
WALL_MAX x r (the clip's flat sides stand at 1.108 r). The small boulders of mv_ruins (karst_mesh with 24 columns) keep their shape
whole and take only the paint, the uvs and the material.

MV_KARST_V2=0: everything as before (mv_terrain and make_sky both read it). MV_KARST_GREEN=0: no greenery only.
MV_KARST_SUMMIT=0: the open crowns of before (playtest 14, summit()): every tower nobody lands on and every boulder now ends in a pointed summit.
Own random streams (seeded per tower): nothing else in the map re-rolls. Not compiled or seen in game. AI-generated (Claude) for skink52."""
import os, math
import numpy as np
import mv_crown
from noise import fbm, smoothstep

ON = os.environ.get('MV_KARST_V2', '1') != '0'
GREEN = ON and os.environ.get('MV_KARST_GREEN', '1') != '0'
MAT = 'materials/de_ancient/hr_ancient_blend_groundrock04-groundmoss02-wet-b.vmat'        # = mv_places.BOULDER_MAT
REP = 900.0                 # world u per texture repeat, round and up (420 read as gravel in the K5 prototype)
REP_BOULDER = 640.0         # calmer than the towers' own scale would be: people fight in front of them
KEEP_Z, KEEP_TOP = 170.0, 18 # rows of the 22-row sheet kept: up to this far over the ground at the axis (4-5 rows: what players on the ground look past, so no
                            # sight line changes: check_spawn S1a) and 18..22 (from 81 % up)
WALL_MAX, WALL_MIN = 1.095, 0.62
EDGE = 40.0                 # smoothing angle: slab edges and ledge lips stay crisp
# playtest 14 (26 Dec 2026, skink52: "have the tops be convex, so that it's hard for players to stand on them"): the crowns were open bowls with a
# jagged rim under a flat, invisible clip 160-260 u higher. Now every rock nobody lands on ends in a broken crown (mv_crown.py) too steep to stand on. The
# wall draws in a little on its way up to SUM_T of the height, so that the crown (50 degrees at least) needs no more than SUM_UP over the old mean rim
SUMMIT = os.environ.get('MV_KARST_SUMMIT', '1') != '0'
SUM_T, SUM_T_B, SUM_UP, SUM_UP_B, SUM_MINR = 0.73, 0.70, 190.0, 155.0, 0.44      # _B: the boulders


# ---------------------------------------------------------------- the wall
def storeys(seed, n=5):
    """slab sets: per storey a list of (angle, distance in r) of vertical slab faces. Neighbouring storeys share most of them"""
    rng = np.random.RandomState(9100 + seed); m = 9
    a = (np.arange(m) + rng.uniform(-0.30, 0.30, m)) * 2 * np.pi / m + rng.uniform(0, 6.28); d = rng.uniform(0.81, 1.00, m)
    out = []
    for s in range(n):
        dd = d + rng.normal(0, 0.018, m); aa = a + rng.normal(0, 0.05, m)
        for k in rng.choice(m, 4, replace=False): dd[k] += rng.choice([-0.13, -0.09, 0.07, 0.10])          # a fallen or a standing slab
        out.append((aa, dd))
        if rng.rand() < 0.6: d = d + np.where(rng.rand(m) < 0.3, rng.uniform(-0.05, 0.03, m), 0.0)         # what fell stays fallen further up
    return out


def slab_r(th, st):
    """radius (in r) of the polygon at angles th, corners slightly rounded"""
    a, d = st; dl = (th[..., None] - a + np.pi) % (2 * np.pi) - np.pi
    q = np.where(np.abs(dl) < 1.25, d / np.maximum(np.cos(np.clip(dl, -1.25, 1.25)), 0.3), 9.0)
    k = 38.0
    return -np.log(np.exp(-k * np.minimum(q, 3.0)).sum(-1)) / k + 0.012


def ledge_lines(seed, th, lo, hi, n=4):
    """heights (in t) of the n ledges per column: uneven spacing, one common dip, a slow wobble"""
    rng = np.random.RandomState(9200 + seed); g = rng.dirichlet(np.full(n + 1, 2.6)); g = np.clip(g, 0.11, None); g /= g.sum()
    c = lo + (hi - lo) * np.cumsum(g)[:-1]; ph = rng.uniform(0, 6.28); dip = rng.uniform(0.008, 0.020)
    return [ck + dip * np.cos(th - ph) + 0.022 * fbm(np.cos(th) * 1.7 + k * 5.1, np.sin(th) * 1.7, np.full(th.shape, float(seed)), 2, seed=930 + k) for k, ck in enumerate(c)]


def wall_radius(th, t, sto, seed, prof=None):
    """radius in r of storey polygon `sto` at (th, t): slabs, slow lumps, solution grooves -> (radius, groove depth 0..1)"""
    C, S = np.cos(th), np.sin(th)
    lumps = fbm(C * 1.6 + seed, S * 1.6, t * 1.4, 3, seed=60 + seed)
    gr = np.abs(fbm(C * 4.6 + 3.0, S * 4.6 + seed, t * 0.55, 2, seed=91 + seed)); groove = 1.0 - smoothstep(0.0, 0.17, gr)      # narrow, nearly vertical
    cr = np.abs(fbm(C * 1.9 + 11.0, S * 1.9 + seed, t * 0.35, 2, seed=95 + seed)); crack = 1.0 - smoothstep(0.0, 0.060, cr)          # 3-5 deep joints, top to bottom
    groove = np.maximum(groove, crack)
    chips = fbm(C * 7.0, S * 7.0 + seed, t * 7.0, 2, seed=75 + seed)
    p = (1.0 - 0.13 * smoothstep(0.0, 0.18, t) + 0.05 * np.exp(-((t - 0.5) / 0.22) ** 2) - 0.13 * smoothstep(0.45, 1.0, t)) if prof is None else prof
    return p * (1.07 * slab_r(th, sto) + 0.085 * lumps - 0.050 * groove - 0.055 * crack + 0.030 * chips), groove


def tower_rows(seed, th, lo, hi, step, pad=0.03):
    """row heights per column and the storey each row belongs to, from lo to hi: 3 rows at every ledge, plain rows between"""
    L_ = ledge_lines(seed, th, lo + 0.05, hi - pad); edge = [np.full(th.shape, lo)] + L_ + [np.full(th.shape, hi)]; T, sid = [], []
    for s in range(len(edge) - 1):
        a = edge[s] + (0.011 if s else 0.0); b = edge[s + 1] - (0.004 if s < len(edge) - 2 else 0.0)
        n = max(1, int(round(float((b - a).mean()) / step)))
        for k in range(0 if s else 1, n + (1 if s < len(edge) - 2 else 0)): T.append(a + (b - a) * k / n); sid.append(s)
    return np.stack(T, 1), np.array(sid)


# ---------------------------------------------------------------- mesh helpers
def vnormals(V, F):
    N = np.zeros_like(V)
    for f in F:
        p = V[f]; q = np.roll(p, -1, 0); n = np.cross(p, q).sum(0)          # Newell, area weighted
        N[f] += n
    return N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-9)


def paint(V, N, tt, kx, ky, r, h, seed, groove, ledge_d, boulder=False, cap_t=None):
    """-> (moss 0..1, tint rgb) per vertex. ledge_d: how far under the next ledge or the crown (in t), 9 = none"""
    th = np.arctan2(V[:, 1] - ky, V[:, 0] - kx); C, S = np.cos(th), np.sin(th); up = N[:, 2]; k = 1.0 if not boulder else 0.45
    n1 = fbm(V[:, 0] / (170.0 * k), V[:, 1] / (170.0 * k), V[:, 2] / (230.0 * k), 3, seed=80 + seed)
    streak = fbm(C * 6.0, S * 6.0 + seed, tt * 0.7, 3, seed=99 + seed); wide = fbm(C * 1.5 + 7.0, S * 1.5, tt * 1.1, 2, seed=101 + seed)
    top = smoothstep(0.20, 0.55, up + 0.30 * n1)                                                         # what the rain lies on
    run = smoothstep(-0.02, 0.26, streak + 0.35 * wide) * np.exp(-np.clip(ledge_d, 0, 9) / 0.10)                # runs down from a ledge / the crown
    foot = smoothstep(0.30, 0.03, tt + 0.30 * n1 - 0.22 * streak + 0.02)
    if boulder:                                                                      # low rocks in the jungle: far mossier, in patches with bare faces between
        run = np.maximum(smoothstep(0.02, 0.30, streak + 0.35 * wide) * np.exp(-np.clip(ledge_d, 0, 9) / 0.30), smoothstep(0.04, 0.30, n1 + 0.7 * wide - 0.10))
        foot = smoothstep(0.52, 0.10, tt + 0.55 * n1 - 0.25 * streak)
    moss = np.clip(np.maximum(top, np.maximum(0.88 * run, 0.80 * foot)) * (up > -0.35), 0, 1)
    if cap_t is not None:                                                             # the crown: rock, with moss on its shelves and in its cracks, and running down a little from both
        cq = tt > cap_t + 1e-6; sh = smoothstep(0.50, 0.66, up + 0.34 * n1); ck = 0.85 * smoothstep(0.35, 0.9, groove) * smoothstep(-0.10, 0.18, n1 + 0.5 * wide); rn = 0.75 * smoothstep(0.06, 0.30, streak + 0.35 * wide) * np.exp(-np.clip(ledge_d, 0, 9) / 0.035)
        moss = np.where(cq, np.clip(np.maximum(np.maximum(sh, ck), rn), 0, 1), moss)
    stain = smoothstep(0.05, 0.34, -streak + 0.25 * n1) * (0.55 + 0.45 * np.exp(-np.clip(ledge_d, 0, 9) / 0.20)) * smoothstep(0.55, 0.2, up)      # black water stains
    ochre = smoothstep(0.10, 0.45, wide + 0.4 * n1) * (1 - stain)
    val = np.clip(1.0 - 0.36 * groove - (0.18 if boulder else 0.34) * stain - 0.22 * smoothstep(-0.12, -0.45, up) + 0.06 * n1, 0.42, 1.0)
    rgb = val[:, None] * (1.0 - ochre[:, None] * np.array([0.00, 0.055, 0.15]) - stain[:, None] * np.array([0.04, 0.02, 0.0]))
    rgb = rgb * (1 - 0.30 * moss[:, None]) + 0.30 * moss[:, None] * np.array([0.86, 0.92, 0.80])
    return moss, np.clip(rgb, 0, 1)


def wrap_uvs(U, W, faces, crown, V, kx, ky, rep):
    """per face corner uvs: U = angle x repeats round (integer), W = the row's running length / rep; the crown faces are planar"""
    out = []
    for f, cr in zip(faces, crown):
        if cr == 'c':                                                              # a crown face: straight onto the nearest of 8 upright planes, true to scale (wrapped, the picture would squeeze toward the peak)
            p = V[f]; nx, ny, nz = np.cross(p[1] - p[0], p[2] - p[0])
            if abs(nz) > 5 * math.hypot(nx, ny): out.append([(float(q[0] / rep), float(-q[1] / rep)) for q in p]); continue      # a pinnacle's foot, inside the rock
            a = round(math.atan2(ny, nx) / (math.pi / 4)) * math.pi / 4; k = 1.0 / max(0.5, math.hypot(nx, ny) / (math.sqrt(nx * nx + ny * ny + nz * nz) + 1e-9))
            out.append([(float((-q[0] * math.sin(a) + q[1] * math.cos(a)) / rep), float(-q[2] * k / rep)) for q in p]); continue
        if cr: out.append([(float(V[i, 0] / rep), float(-V[i, 1] / rep)) for i in f]); continue
        us = [float(U[i]) for i in f]; m = max(us)
        P_ = wrap_uvs.period
        out.append([(u + P_ if m - u > 0.5 * P_ else u, float(-W[i])) for u, i in zip(us, f)])
    return out


def finish(wet_z, X, Y, zz, kx, ky, r, h, seed, landable, group, z0):
    """mv_terrain.karst_mesh's second half: X, Y, zz (columns, rows) of gen 10's sheet -> the mesh node and the same dict"""
    import vmesh
    run = []                                                                      # per vertex: how far the wall stands inside r there, smoothed round
    foot_rows = int(math.ceil((KEEP_Z + 70.0) / (h + 70.0) * 22))
    n_th, n_r = X.shape; n_t = n_r - 1; tower = n_th >= 40 and n_t == 22
    cz = zz[:, -1].mean() + (14.0 if landable else -40.0); was = dict(rim=float(zz[:, -1].mean()), rim_r=np.hypot(X[:, -1] - kx, Y[:, -1] - ky), rim_z=zz[:, -1].tolist(), top=float(cz))
    n_t0, js, t_old = n_t, KEEP_TOP, np.linspace(0, 1, n_r); cap = SUMMIT and not landable
    cxy = (kx, ky)
    apex = float(cz) + 40.0 + (SUM_UP if tower else SUM_UP_B); cr_ = None
    if cap: js = 0 if tower else int(round((SUM_T if h > 500 else SUM_T_B) * n_t)); hi_t = SUM_T if tower else t_old[js]
    vmesh.TEX_SIZE.setdefault(MAT, (1024, 1024))
    V, F, crown, tt, gro, led = [], [], [], [], [], []; info = None
    crn = [False]
    def put_crown(P0, prev):
        """the broken crown over the wall's top ring P0 (vertex rows prev): rings, knob and pinnacles -> its dict"""
        flute = lambda th, z: wall_radius(th, (z - z0) / (h + 70.0), storeys(seed)[-1], seed)[1]
        c = mv_crown.crown(P0, kx, ky, seed, apex, tower, flute); crn[0] = 'c'; zl = float(P0[:, 2].min()); ct = hi_t; tz = lambda z: ct + (1 - ct) * np.clip((z - zl) / (c['top'] - zl), 0, 0.999); b0 = np.mean(run[-len(P0):]); q0 = None
        for q, (g, l) in zip(c['rings'][1:], c['rows'][1:]):
            row = ring(q[:, 0], q[:, 1], q[:, 2], tz(q[:, 2]), g, np.where(l > 0, l, 0.0) / (h + 70.0)); quads(prev, row); prev = row
        for (pv, pf) in c['pins']:
            i0 = len(V); V.extend(map(tuple, pv.tolist())); tt.extend(np.maximum(tz(pv[:, 2]), ct + 0.3 * (1 - ct)).tolist()); gro.extend([0.0] * len(pv)); led.extend(((pv[:, 2].max() - pv[:, 2]) / (h + 70.0)).tolist()); run.extend([0.0] * len(pv))
            F.extend([[i0 + k for k in f] for f in pf]); crown.extend(['c'] * len(pf))
        TIPS.extend(t for t in c['tips'] if t[:2] not in [u[:2] for u in TIPS]); return c, prev
    def ring(xs, ys, zs, t, g, l):
        i0 = len(V); n = len(xs)
        V.extend(zip(xs.tolist(), ys.tolist(), zs.tolist())); tt.extend(np.broadcast_to(t, (n,)).tolist()); gro.extend(np.broadcast_to(g, (n,)).tolist()); led.extend(np.broadcast_to(l, (n,)).tolist())
        q = 0.75 * (r - np.hypot(xs - kx, ys - ky)); m_ = max(1, n // 9)
        for _ in range(2): q = sum(np.roll(q, k) for k in range(-m_, m_ + 1)) / (2 * m_ + 1)
        run.extend(q.tolist())
        return np.arange(i0, i0 + n)
    def quads(a, b):
        n = len(a)
        if n == 2 * len(b):                                                       # half as many columns in the upper row
            for i in range(len(b)): j_ = (i + 1) % len(b); p, q, s_ = a[2 * i], a[2 * i + 1], a[(2 * i + 2) % n]; F.extend([[p, q, b[i]], [q, b[j_], b[i]], [q, s_, b[j_]]]); crown.extend([crn[0]] * 3)
            return
        for i in range(n): j = (i + 1) % n; F.append([a[i], a[j], b[j], b[i]]); crown.append(crn[0])
    if not tower:
        R_ = [ring(X[:, j], Y[:, j], zz[:, j], t_old[j], 0.0, 1.0 - t_old[j]) for j in range(js + 1 if cap else n_r)]
        for a, b in zip(R_, R_[1:]): quads(a, b)
        # grooves: where the sheet lies inside its own ring's running mean
        Rr = np.hypot(X - kx, Y - ky); m_ = sum(np.roll(Rr, k, 0) for k in (-2, -1, 0, 1, 2)) / 5.0
        # 11 rows only, so its ledges span whole faces: the rows' mean running length keeps the picture from smearing over them
        nk = len(R_); arc = np.concatenate([np.zeros((n_th, 1)), np.cumsum(np.hypot(np.diff(Rr, axis=1), np.diff(zz, axis=1)), 1)], 1).mean(0); run = np.repeat((arc + zz[:, 0].mean() - zz.mean(0))[:nk], n_th).tolist()
        gro = np.clip((m_ - Rr) / (0.05 * r), 0, 1)[:, :nk].T.ravel().tolist()
        if cap: cr_, last = put_crown(np.array(V)[R_[-1]], R_[-1]); R_ = [None, last]
    else:
        lo_r = [ring(X[:, j], Y[:, j], zz[:, j], t_old[j], 0.0, 9.0) for j in range(foot_rows + 1)]
        for a, b in zip(lo_r, lo_r[1:]): quads(a, b)
        n2 = 2 * n_th; th2 = np.arange(n2) * 2 * np.pi / n2; lo, hi = t_old[foot_rows], hi_t if cap else t_old[js]
        pad = 0.10 if cap else 0.03; T_, sid = tower_rows(seed, th2, lo, hi, 0.052, pad); st = storeys(seed); led_t = ledge_lines(seed, th2, lo + 0.05, hi - pad)      # (the clip closes under a crown: no ledge above that)
        # gen 10's wall at (column, t), for the two ends of the new part
        mid = lambda A: np.stack([A, (A + np.roll(A, -1, 0)) / 2], 1).reshape(n2, -1)
        ro = np.hypot(mid(X) - kx, mid(Y) - ky)
        prev = None; tap = 0.0
        if cap:                                                                   # the wall draws in, mostly at its ledges (the walls between them stay upright): the crown on it needs its edge this near
            q_ = np.clip(wall_radius(th2, np.full(n2, hi), st[sid[-1]], seed)[0], WALL_MIN, WALL_MAX); tap = float(np.clip(1 - mv_crown.need(apex - z0 - (h + 70.0) * hi, True) / 1.42 / (q_.mean() * r), 0.0, 1 - SUM_MINR))
        for k in range(T_.shape[1]):
            t = T_[:, k]; rad, g = wall_radius(th2, t, st[sid[k]], seed)
            w = smoothstep(lo - 0.01, lo + 0.09, t) * (1.0 if cap else 1 - smoothstep(hi - 0.085, hi, t))
            jf = np.clip(t * n_t0, 0, n_t0 - 1e-6); j = jf.astype(int); f = jf - j; c = np.arange(n2)
            old = ro[c, j] * (1 - f) + ro[c, j + 1] * f
            R1 = np.clip(rad * r, WALL_MIN * r, WALL_MAX * r) * (1 - tap * (0.30 * np.clip((t - lo) / (hi - lo), 0, 1) + 0.70 * sid[k] / max(1, sid[-1]))); rr = w * R1 + (1 - w) * old
            z = z0 + (h + 70.0) * t
            dl = np.full(n2, 9.0)
            for ll in led_t + [np.full(n2, 1.0)]: dl = np.where((ll - t > -0.003), np.minimum(dl, ll - t), dl)
            row = ring(kx + rr * np.cos(th2), ky + rr * np.sin(th2), z, t, g * w, dl)
            if prev is None:                                                      # 44 columns below, 88 above
                a = lo_r[-1]
                for i in range(n_th):
                    j_ = (i + 1) % n_th; p, q, s_ = row[2 * i], row[2 * i + 1], row[(2 * i + 2) % n2]
                    F.extend([[a[i], q, p], [a[i], a[j_], q], [a[j_], s_, q]]); crown.extend([False] * 3)
            else: quads(prev, row)
            prev = row
        if cap: cr_, last = put_crown(np.array(V)[prev], prev); R_ = [None, last]
        else:
            hi_r = [ring(X[:, j], Y[:, j], zz[:, j], t_old[j], 0.0, 1.0 - t_old[j]) for j in range(js, n_r)]
            a = hi_r[0]
            for i in range(n_th):                                                     # 88 below, 44 above
                j_ = (i + 1) % n_th; p, q, s_ = prev[2 * i], prev[2 * i + 1], prev[(2 * i + 2) % n2]
                F.extend([[p, q, a[i]], [q, a[j_], a[i]], [q, s_, a[j_]]]); crown.extend([False] * 3)
            for a, b in zip(hi_r, hi_r[1:]): quads(a, b)
            R_ = [None, hi_r[-1]]
    if cr_: cxy, cz = cr_['tips'][0][:2], cr_['top']
    ci = len(V); V.append(cxy + (cz,)); tt.append(1.0); gro.append(0.0); led.append(0.0); run.append(0.0); rim = R_[-1]
    for i in range(len(rim)): F.append([rim[i], rim[(i + 1) % len(rim)], ci]); crown.append('c' if cap else True)
    V = np.asarray(V, float); F = [[int(i) for i in f] for f in F]
    p = V[F[0]]; nrm = np.cross(p[1] - p[0], p[2] - p[0])
    if nrm @ np.array([p[0][0] - kx, p[0][1] - ky, 0.0]) < 0: F = [f[::-1] for f in F]
    N = vnormals(V, F); tt, gro, led = np.asarray(tt), np.asarray(gro), np.asarray(led)
    moss, rgb = paint(V, N, tt, kx, ky, r, h, seed, gro, led, not tower, hi_t if cap else None)
    if not cap: moss[ci] = 0.9 if landable else 0.5; moss[rim] = np.maximum(moss[rim], 0.75 if landable else 0.5)
    pa = np.zeros((len(V), 4)); pa[:, 0] = moss; pa[:, 2] = wet_z(V[:, 0], V[:, 1], V[:, 2]); ti = np.ones((len(V), 4)); ti[:, :3] = rgb
    # uvs: whole repeats round; up: the mean running length of the sheet's rows (ledges included), so a ledge does not smear the rock
    rep = REP if tower else REP_BOULDER; wrap_uvs.period = float(max(1, round(2 * math.pi * r * 0.95 / rep)))
    ang = np.arctan2(V[:, 1] - ky, V[:, 0] - kx) % (2 * np.pi); ang[ang > 2 * np.pi - 1e-4] = 0.0
    run_ = np.asarray(run)
    U = ang / (2 * np.pi) * wrap_uvs.period; W_ = (V[:, 2] + run_) / rep
    uvs = wrap_uvs(U, W_, F, crown, V, kx, ky, rep)
    m = vmesh.polymesh_open(V, F, [MAT] * len(F), scale=0.5, paint=pa, tint=ti, uvs=uvs, smooth=EDGE if tower else 60.0)
    vmesh.mesh_node(m, group, bake=True, shadows=True, smoothing=EDGE if tower else 60.0)
    # rim*: gen 10's rim, also under a summit (nothing that is placed or recorded by it moves); top: the rock's highest point; old_top: the top before the
    # summits; cap_z: where a summit begins (its lowest corner), None = a crown
    kk = dict(x=kx, y=ky, r=r, top=float(cz), rim=was['rim'], z0=z0, rim_r=was['rim_r'].tolist(), rim_z=was['rim_z'], rim_min=float(was['rim_r'].min()),
              z_min=float(zz[:, 0].min()), foot_z=zz[:, 0].tolist(), old_top=was['top'], cap_z=float(V[tt < hi_t + 1e-6][-(2 * n_th if tower else n_th):, 2].min()) if cap else None)
    finish.last = dict(V=V, N=N, F=F, tt=tt, moss=moss, cap_t=float(hi_t) if cap else None, crown=cr_, gro=gro, led=led, rgb=rgb, tris=sum(len(f) - 2 for f in F), rmax=float(np.hypot(V[:, 0] - kx, V[:, 1] - ky)[tt > 0.12].max() / r))
    if tower: _SPOTS[seed] = finish.last
    if cap: CROWNS.append((finish.last, seed, tower))
    return kk


# ---------------------------------------------------------------- the tips
TIPS = []                                                       # (x, y, z, bearing of the push) of every peak and pinnacle made in this run
TIP_HALF, TIP_UP, TIP_SPEED = 10.0, 22.0, 140


def tip_pushes(group):
    """any shape has a highest point, and CS2's flat-bottomed player box can balance on it. So a trigger_push of 20 x 20 x 28 u sits on each knob: it touches only
    who stands exactly there and slides him off to the free side. Nothing solid, no thing in the air; helicopters are moved by the script. -> number"""
    import vmesh
    from vmaplib import ent
    for k, (x, y, z, yaw) in enumerate(TIPS):
        lo, hi = (x - TIP_HALF, y - TIP_HALF, z - 6.0), (x + TIP_HALF, y + TIP_HALF, z + TIP_UP)
        e = ent('trigger_push', (x, y, z + TIP_UP / 2 - 3.0), (0.0, 0.0, 0.0), group=group, targetname='mv_tip_%d' % k, spawnflags='4097', StartDisabled='0', speed='%d' % TIP_SPEED,
                pushdir='0 %g 0' % round(yaw % 360.0, 1), triggeronstarttouch='0')
        e.attr('children')[2].append(vmesh.mesh_node(vmesh.box_mesh(*lo, *hi, 'materials/tools/toolstrigger.vmat'), group, attach=False, bake=False, shadows=False))
    print('summits (playtest 14): %d peaks and pinnacles, a trigger_push on each' % len(TIPS))
    return len(TIPS)


# ---------------------------------------------------------------- greenery
GREEN_N = {1: 14, 2: 13, 3: 10, 4: 13, 6: 10}                      # plants per tower (60 in all: the plan's cap)
PLANTS = ('karst_shrub_a', 'karst_shrub_b', 'karst_tree')
CROWNS = []                                                     # (finish.last, seed, a tower?) of every broken crown made in this run
_SPOTS = {}                                                     # tower seed -> the wall's (V, N, tt) as built


def in_wall(p):
    """(map join) in the ring wall or hidden behind it: the ring runs through two of the towers"""
    import layout as L
    d = float(L.ring_dist(p[0], p[1]))
    if d < -(L.RING_T / 2 + 20.0): return False
    n = max(L._RING_E, key=lambda e: (p[0] - e[0][0]) * e[3][0] + (p[1] - e[0][1]) * e[3][1])[3]; q = np.array(p[:2]) - d * n
    return p[2] < float(L.height(np.array([q[0]]), np.array([q[1]]))[0]) + L.RING_H


def spots(seed, kx, ky, r, landable, rim_z, top, n):
    """where plants hang: ledges first (true normal up), then under the rim, then steep moss runs; apart from each other, more of them on the
    side that faces the valley. -> [(model, position, yaw, scale)]"""
    q = _SPOTS[seed]; V, N, tt, moss = q['V'], q['N'], q['tt'], q['moss']; rng = np.random.RandomState(9500 + seed); up = N[:, 2]
    a = np.arctan2(V[:, 1] - ky, V[:, 0] - kx); face = math.atan2(-ky, -kx); front = np.cos(a - face); rr = np.hypot(V[:, 0] - kx, V[:, 1] - ky); lim = float(min(rim_z))
    side = np.stack([np.cos(a), np.sin(a)], 1); oh = N[:, :2] * 1.0; oh /= np.linalg.norm(oh, axis=1, keepdims=True) + 1e-9
    fits = (oh * side).sum(1) > 0.35                                                         # not inside a groove, looking along the wall
    out = []; used = []
    def take(sel, model, k, gap, sc, dz=0.0, w=None, inset=6.0):
        I = np.nonzero(sel & fits)[0]
        if not len(I): return 0
        key = (up if w is None else w)[I] + 0.45 * front[I] + rng.uniform(0, 0.55, len(I)); m = 0
        for i in I[np.argsort(-key)]:
            if m >= k or len(out) >= n: break
            p = V[i]
            if any(np.linalg.norm(p - u) < gap for u in used) or in_wall((p[0] - inset * oh[i, 0], p[1] - inset * oh[i, 1], p[2] + dz)): continue
            s = float(rng.uniform(*sc)); z = float(p[2] + dz)
            if landable: z = min(z, lim - 16.0 - TOP_H[model] * s)                          # nothing over a landing crown
            yaw = math.degrees(math.atan2(oh[i, 1], oh[i, 0])) + float(rng.uniform(-14, 14))
            out.append((model, (float(p[0] - inset * oh[i, 0]), float(p[1] - inset * oh[i, 1]), z), yaw, s)); used.append(p); m += 1
        return m
    body = (tt > 0.24) & (tt < (0.90 if q.get('cap_t') is None else q['cap_t'] - 0.02))                # (a broken crown has its own: crown_spots)
    take(body & (up > 0.42), 'karst_tree', 2 if landable else 3, 420.0, (0.9, 1.35))
    take(body & (up > 0.34), 'karst_shrub_a', 5, 230.0, (0.9, 1.45))
    take((tt > 0.88) & (tt < 0.999), 'karst_shrub_b', 4 if landable else 2, 230.0, (1.0, 1.5), w=moss)
    if q.get('cap_t') is None and not landable:                                                                # crowns nobody lands on: scrub and trees on the rim
        rim = np.abs(tt - 1.0) < 1e-6; fits = rim & (rr > 1.0); take(rim, 'karst_tree', 3, 170.0, (1.1, 1.6), dz=-16.0, w=0 * up, inset=46.0); fits = rim & (rr > 1.0)
        take(rim, 'karst_shrub_a', 2, 150.0, (1.1, 1.5), dz=-6.0, w=0 * up, inset=26.0); fits = (oh * side).sum(1) > 0.35
    take(body & (tt > 0.42) & (moss > 0.45), 'karst_shrub_b', 4, 230.0, (0.9, 1.4), w=moss)
    take(body & (up > 0.15), 'karst_shrub_a', n, 210.0, (0.8, 1.2))
    return out


def crown_spots(q, seed, big):
    """what hangs on a broken crown, so that its outline is broken too: small trees leaning out just under the knobs, scrub on the shelves, creepers over the
    shelves' edges (tilted with the rock under them). -> [(model, position, (pitch, yaw, roll), scale)]"""
    V, N, tt, gro, led, c = q['V'], q['N'], q['tt'], q['gro'], q['led'], q['crown']; rng = np.random.RandomState(9900 + seed); ct = q['cap_t']; on = tt > ct + 1e-6
    T = np.array(c['tips'][0][:2]); o = N[:, :2] / (np.linalg.norm(N[:, :2], axis=1, keepdims=True) + 1e-9); lean = np.degrees(np.arcsin(np.clip(N[:, 2], 0, 0.9))); out, used = [], []
    def put(I, k, model, sc, inset, dz, gap, tilt=0.0, turn=0.0):
        m = 0
        for i in I:
            if m >= k: break
            p = V[i]; s_ = float(rng.uniform(*sc)); x = (float(p[0] - inset * o[i, 0]), float(p[1] - inset * o[i, 1]), float(p[2] + dz * s_))
            if any(np.linalg.norm(p - u) < gap for u in used) or in_wall(x): continue
            y = math.degrees(math.atan2(o[i, 1], o[i, 0])) + float(rng.uniform(-18, 18)); l = min(float(lean[i]) * tilt, 12.0); used.append(p); m += 1
            out.append((model, x, (0.0, y - 90.0, l) if turn else (-l, y, 0.0), s_))
    f = 1.0 if big else 0.72; shuffle = lambda sel: rng.permutation(np.nonzero(sel & on)[0])
    for k, (x, y, z, b) in enumerate(c['tips']):                                          # trees: on the sides of each peak
        d = z - V[:, 2]; near = (np.hypot(V[:, 0] - x, V[:, 1] - y) < (85 if big else 50)) & (d > 14) & (d < (90 if big else 48)); put(shuffle(near), (2 if k == 0 else 1) if big or k < 2 else 0, 'karst_tree', (0.62 * f, 0.95 * f), 9.0, -8.0, 34.0 * f)
    edge = (led < 1e-6) & (N[:, 2] > 0.30); put(shuffle(edge & (tt < 0.97)), 3 if big else 1, 'creeper_curtain_b', (0.50 * f, 0.72 * f), 5.0, 2.0, 95.0 * f, 0.8, 1)
    put(shuffle((N[:, 2] > 0.42) & (tt < 0.97)), 5 if big else 2, 'karst_shrub_a', (0.70 * f, 1.10 * f), 7.0, -3.0, 70.0 * f)
    put(shuffle((gro > 0.4) | (N[:, 2] > 0.25)), 5 if big else 2, 'karst_shrub_b', (0.75 * f, 1.15 * f), 5.0, 0.0, 62.0 * f, 0.7)
    return out


TOP_H = {'karst_shrub_a': 92.0, 'karst_shrub_b': 56.0, 'karst_tree': 205.0}


def dress(W):
    """make_map calls it after mv_places.build (so no other pass sees these props and nothing re-rolls). Non-solid; no fade, one
    shared material and three LODs, so they merge into one batch. They cast shadows: that is what sets them on the rock. -> number placed"""
    tip_pushes(W.group)
    if not GREEN: return 0
    import layout as L
    from vmaplib import ent
    gone = [m for m in PLANTS if m not in W.built]
    if gone: print('karst greenery (round 7 A): NOT placed, build first: %s' % ', '.join(gone)); return 0
    n = nb = 0
    def hang(name, p, ang, s, rng):
        model = 'models/mv/%s/%s.vmdl' % (name, name); v = rng.uniform(0.80, 0.98); warm = rng.uniform(-0.05, 0.06)
        rc = '%d %d %d' % tuple(int(np.clip(255 * v * c, 60, 255)) for c in (1.0 + warm, 1.0, 0.92 - warm))
        e = ent('prop_static', p, ang, group=W.group, model=model, rendercolor=rc, skin='default', solid='0', bakelighting='0', disableshadows='0', lodlevel='-1',
                baketoworld='0', rendertocubemaps='1')
        e.attr('scales')[2] = (s, s, s)
        W.count[model] = W.count.get(model, 0) + 1; W.exc.append([model, round(p[0], 1), round(p[1], 1), round(p[2], 1), 'wall'])
    for kk, (kx, ky, kr, kh, ks) in zip(W.karst, L.KARST):
        if ks not in _SPOTS: continue
        rng = np.random.RandomState(9600 + ks)
        # tag 'wall' = ornament hung on a world-mesh wall face (check_play 6 then does not ask for ground under it)
        for (name, p, yaw, s) in spots(ks, kx, ky, kr, ks in L.KARST_LANDABLE, kk['rim_z'], kk['top'], GREEN_N.get(ks, 10)):
            hang(name, p, (0.0, yaw, 0.0), s, rng); n += 1
    for (q, sd, big) in CROWNS:                                                          # the broken crowns: towers and boulders
        rng = np.random.RandomState(9950 + sd)
        for (name, p, ang, s) in crown_spots(q, sd, big):
            if name in W.built or name in PLANTS: hang(name, p, ang, s, rng); nb += 1
    print('karst greenery: %d plants on the walls of %d towers, %d on %d broken crowns' % (n, len(_SPOTS), nb, len(CROWNS)))
    return n + nb


# ---------------------------------------------------------------- the skybox towers
REP_SKY = 1300.0


def sky(kx, ky, r, h, seed, z0, n_th, n_t, back_cull, group, K):
    """make_sky.karst's second shape: the same storeyed limestone at 1/K scale with a domed, wooded crown instead of a flat stump. Never outside
    gen 10's profile x 1.10, nor over its peak, so the mist rings, the smoke columns and the trees round it stay where they were -> triangles"""
    import vmesh
    vmesh.TEX_SIZE.setdefault(MAT, (1024, 1024))
    n_th = 52 if n_th > 30 else 40; th = np.arange(n_th) * 2 * np.pi / n_th; rng = np.random.RandomState(9700 + seed)
    body = float(rng.uniform(0.66, 0.80)); T_, sid = tower_rows(seed, th, 0.0, body, 0.115); st = storeys(seed); top = np.array([0.45, 0.72, 0.90, 1.0])
    T = np.concatenate([T_, body + (1 - body) * np.broadcast_to(top, (n_th, 4)) + 0.0], 1); sid = np.concatenate([sid, np.full(4, 4)]); n_r = T.shape[1]
    C, S = np.cos(th), np.sin(th); rad = np.zeros_like(T); gro = np.zeros_like(T); taper = float(rng.uniform(0.16, 0.34)); ph = rng.uniform(0, 6.28); sag = rng.uniform(0.0, 0.16)
    for j in range(n_r):
        t = T[:, j]; q = np.clip((t - body) / (1 - body), 0, 1)
        prof = (1.02 - taper * t + 0.05 * np.exp(-((t - 0.45) / 0.22) ** 2)) * np.sqrt(np.clip(1 - 0.93 * q ** 2.2, 0.02, 1))
        rad[:, j], gro[:, j] = wall_radius(th, t, st[sid[j]], seed, prof)
    old = 1.0 - 0.20 * T + 0.08 * np.exp(-((T - 0.5) / 0.22) ** 2) - 0.22 * np.clip((T - 0.7) / 0.3, 0, 1) ** 2          # gen 10's
    rad = np.clip(rad, 0.10, 1.10 * old) * r
    dome = np.clip((T - body) / (1 - body), 0, 1); zz = z0 + h * (T * 1.05 - sag * dome * (0.5 + 0.5 * np.cos(th - ph))[:, None] * 0.5 * T)      # a leaning summit
    zz += 0.030 * h * dome * fbm(C[:, None] * 2.2 + T * 2, S[:, None] * 2.2, T * 3.0, 2, seed=960 + seed)
    X = kx + rad * C[:, None]; Y = ky + rad * S[:, None]; idx = np.arange(n_th * n_r).reshape(n_th, n_r); V = np.stack([X.ravel(), Y.ravel(), zz.ravel()], 1)
    F = [[int(idx[i, j]), int(idx[(i + 1) % n_th, j]), int(idx[(i + 1) % n_th, j + 1]), int(idx[i, j + 1])] for i in range(n_th) for j in range(n_r - 1)]
    ci = len(V); V = np.vstack([V, [kx, ky, zz[:, -1].mean() + 0.012 * h]]); F += [[int(idx[i, -1]), int(idx[(i + 1) % n_th, -1]), ci] for i in range(n_th)]
    p = V[F[0]]
    if np.cross(p[1] - p[0], p[2] - p[0]) @ np.array([p[0][0] - kx, p[0][1] - ky, 0.0]) < 0: F = [f[::-1] for f in F]
    N = vnormals(V, F); tt = np.append(T.ravel(), 1.0); led = np.full_like(T, 9.0)
    for ll in ledge_lines(seed, th, 0.05, body - 0.03) + [np.full(n_th, body + 0.06)]: led = np.where(ll[:, None] - T > -0.003, np.minimum(led, ll[:, None] - T), led)
    moss, rgb = paint(V, N, tt, kx, ky, r, h, seed, np.append(gro.ravel(), 0.0), np.append(led.ravel(), 0.0))
    moss = np.clip(np.maximum(moss, np.append(smoothstep(0.10, 0.75, dome + 0.55 * fbm(C[:, None] * 2.6, S[:, None] * 2.6 + seed, T * 5.0, 3, seed=970 + seed)).ravel(), 1.0)), 0, 1)                                    # the wooded dome
    q = 0.75 * (r - rad)
    for _ in range(2): q = sum(np.roll(q, k, 0) for k in range(-4, 5)) / 9.0
    rep = REP_SKY; wrap_uvs.period = float(max(1, round(2 * math.pi * r * 0.95 / rep)))
    U = np.append(np.repeat(th / (2 * np.pi) * wrap_uvs.period, n_r), 0.0); W_ = np.append(((zz + q) / rep).ravel(), 0.0); nw = len(F) - n_th
    keep = back_cull(V, F, n_th, n_r - 1); crown = [ci in f for f in keep]
    uvs = wrap_uvs(U, W_, keep, crown, V, kx, ky, rep)
    used = sorted({v for f in keep for v in f}); mp = {v: i for i, v in enumerate(used)}
    pa = np.zeros((len(V), 4)); pa[:, 0] = moss; ti = np.ones((len(V), 4)); ti[:, :3] = rgb * (0.86 - 0.12 * moss[:, None])                  # a little darker than the map's: silhouettes in the haze
    m = vmesh.polymesh_open(V[used] / K, [[mp[v] for v in f] for f in keep], [MAT] * len(keep), scale=0.5 / K, paint=pa[used], tint=ti[used], uvs=uvs, smooth=45.0)
    vmesh.mesh_node(m, group, bake=True, shadows=True, smoothing=45.0)
    return sum(len(f) - 2 for f in keep)
