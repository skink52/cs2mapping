"""mg_monsoon overhaul 7 V5: vines (skink52 on the overhaul 6 renders: "vines are a great touch for the temple areas but are few and far
between, this kind of detail is wanted. You could try and implement things like the ropes but with a vine texture too.").

The map had 9 vine_drape props. build(W) runs after every stone mesh is in (mv_places.build, after sweep_stone) and reads the stone
mask (mv_placecheck.StoneMask: per 8-u cell the highest / lowest stone z) to find wall faces: a cell whose stone stands 150 u or more
over the ground, with open ground 24 u away in one of the four directions (the face's outward normal).
  - IVY (Valve's de_anubis wall ivy, card clumps made to lie on a wall; their leaf sheet is the model's y-z plane, the leaves face local +x, the wall is on their -x side):
      drapes ivy02a / b / c hung from the wall top (x 1.3-2.0, 110-170 u of hang), a second one under the first on tall faces;
      climbers ivy02_pillar from the foot (x 1.0-1.7) where the stone runs down into the ground (no opening under the top).
  - LIANAS: sagging 'rope' vines as world meshes (6-sided tubes along a catenary, 1.4-2.8 u thick, Valve's banyan trunk / moss blend
    painted half moss), physicsType none (cs2-gotchas: nothing ever touches such a mesh) and vis-excluded, so they never block a
    player, a bullet or vis:
      along a wall: between two points of the same wall top 150-320 u apart, 5 u off the face, sagging 35-95 u, with 1-3 strands
      hanging from it;
      across: between two wall tops of temple D 250-650 u apart whose span clears the stone and stays 130 u or more over the ground.
    Ivy clumps (ivy02b / c) hang from every liana every ~70 u, so a rope reads as a vine, not a cable.
Density: temple D (within its foot + 300 u) dense (140-u spacing), the other walls (ring, B court, gopuras, ruins) sparser (300 u).
MV_VINES=0 turns it off. AI-generated (Claude) for skink52, 21 Dec 2026. Generated and checked offline only; not compiled.
"""
import math, os
import numpy as np
import layout as L
import mv_stock as S
import mv_placecheck as PCK
import vmesh
from noise import fbm

LIANA_MAT = 'materials/models/props/de_ancient/ancient_foliage/hr_ancient_blend_banyan_trunk-moss02-wet-b.vmat'
vmesh.TEX_SIZE[LIANA_MAT] = (1024, 1024)
LIANA_V2 = os.environ.get('MV_LIANA_V2', '1') != '0'      # overhaul 7 world pass: 8-sided, smoothed, bark uvs along the stem
LIANA_SIDES = 8 if LIANA_V2 else 6
# overhaul 7 round 2: variety. Real lianas twine: TWIN_P of the ropes (wall and across, not the hanging strands) are two thinner stems
# wound round each other (a helix of 34-60 u pitch), and every stem gets its own moss pattern (fBm) instead of one sine field.
# MV_LIANA_TWIN=0: single stems as before
TWIN_P = 0.45 if os.environ.get('MV_LIANA_TWIN', '1') != '0' else 0.0
STATS = dict(drapes=0, drapes2=0, climbers=0, lianas_wall=0, lianas_across=0, strands=0, leaf_clumps=0, edge_cells=0, twined=0,
             fit_no_face=0, fit_corner=0, fit_recess=0, fit_sunk=0, clump_on_face=0, clump_in_stone=0, strand_dup=0)
# overhaul 7 round 3 (placement fix; gen 5: check_play 6 called 189 ivy "floating", check_world 13 180 "in stone"). Measured on the gen-5
# map with Valve's own card geometry (the Source2Viewer glb exports, out/cache/shots/glb/models/de_anubis/foliage): the drapes stood a
# median 13-17 u off the stone (the face was guessed from the 8-u stone mask, +-4 u, and walls step: plinths, mouldings, bevels), the
# upper third of ivy02b / c stood in the air over the wall top (their origin is mid-clump, not the top: z up to +30 / +32), and every
# ivy02_pillar climber stood 20-40 u off its wall: that model is a half shell round a column whose axis is its origin (leaves at local
# y -15..-54), not a sheet for a flat face. Now (MV_VINE_FIT=0: as gen 5):
#   - every wall ivy is fitted to the real face: horizontal rays (mv_overlay.Faces on W.view_solids, the solid world meshes) at 6
#     heights x 4 points across the card from 28 u out; it needs a face behind 80 % of them (no drape over an opening, past a wall's
#     end or beside a karst flank), a face square to the edge cell's normal within 25 deg (no corner) and no deep recess (median gap
#     <= 6 u, 80 % <= 16 u); it turns square to the face found and stands with its card sheet (IVY_BACK: -local x, the depth 90 % of the
#     card area lies in front of, from the glb) IVY_GAP off the main face (the median ray; a coping, cornice or plinth band proud of
#     it, at most 20 % of the rays and 20 u, takes that strip of the card, hidden in its stone), and at most 3 of 25 points of the
#     card's middle plane may be in a solid (in_solid). It tries the card centred and moved 1/4 and 0.4 of its width either way, at
#     its scale and at 0.75 of it, then the narrowest drape (ivy02b). Misses are dropped, not forced;
#   - its TOP sits 3 u over the wall top (the drapes hung from their origin before);
#   - climbers are ivy02a / b sheets from the ground up (bottom 3 u under the lowest ground across the card), not ivy02_pillar;
#   - wall ivy is tagged 'wall' (check_play 6: ornament hung on a world-mesh wall face, like mv_temple.put's trims); the clumps on the
#     lianas are tagged 'liana' (they hang from a rope: see the round-3 report for the check_play patch that exempts them), the ones a
#     wall liana holds against a face are fitted like the drapes (pushed out to IVY_GAP) and tagged 'wall'; a clump whose core is in
#     stone (the stone mask) is dropped.
FIT = os.environ.get('MV_VINE_FIT', '1') != '0'
# (round 5, mesh review of gen 7a: check_world 15's one self-overlap left, banyan-material mesh 3703, 30 coplanar pairs, 63 u2 here and
# 47-302 u2 as the check sums them) two of a wall liana's hanging strands drawn at the same rope point (rng.randint picks k twice) are
# the same tube twice, the longer one tapering more slowly: coincident faces. A strand whose rope point is taken already is dropped
# (the build's rng still makes the draw Lianas.add would have made, so every later vine stays where it was). MV_STRAND_UNIQ=0: as gen 7a
STRAND_UNIQ = os.environ.get('MV_STRAND_UNIQ', '1') != '0'
IVY_BACK = {S.IVY_DRAPE[0]: 0.6, S.IVY_DRAPE[1]: 6.0, S.IVY_DRAPE[2]: 11.1}
IVY_GAP = 1.5
# review of playtest 9 (24 Dec 2026; coordinator: "a flowering ivy hangs in the air beside the edge of the river stair"): with IVY_BACK the leaf mass of
# ivy02b / c stood 15-30 u off the stone (only the rearmost tenth of the leaves touched it), and a sheet with stone behind 80 % of it could stick out
# past a stair's slope or a wall's end. snug() sets the finished sheet again: the leaves' own depth (a quarter of them go into the stone, hidden) and
# stone behind all of it (SNUG_NEED), moved along the wall or made smaller for it, else left out. fit() above still decides and draws the random
# numbers, so no liana and no other vine moves. MV_VINE_SNUG=0: as before
SNUG = os.environ.get('MV_VINE_SNUG', '1') != '0'
IVY_SNUG = {S.IVY_DRAPE[0]: 0.0, S.IVY_DRAPE[1]: 2.5, S.IVY_DRAPE[2]: 1.5}
SNUG_NEED = 0.95
FIT_START = 28.0           # the rays start this far out from the edge cell's face (open: vines.edges wants 8 and 24 u out open)


def gz(x, y): return float(L.height(np.array([float(x)]), np.array([float(y)]))[0])


def yaw_out(n):
    """yaw (deg) that turns the model's local +x (the ivy's leaf side) onto the outward normal n: its sheet (local y-z) on the face.
    (round 3e: it turned local -y out, read from the raw load_glb frame, which is the model turned -90 deg about z; in the game every
    card stood square to its wall, a fin half in the stone. Checked on the compiled meshes: see the r3e ivy report)"""
    return math.degrees(math.atan2(n[1], n[0]))


def edges(st):
    """-> list of (x, y, top z, ground z, (nx, ny), temple?) for wall-face cells"""
    zt, zb = st.zt, st.zb
    I, J = np.nonzero(zt > -1e8)
    X = PCK.GX0 + (I + 0.5) * PCK.CELL; Y = PCK.GY0 + (J + 0.5) * PCK.CELL
    G = L.height(X, Y)
    tall = (zt[I, J] - G) > 150.0
    I, J, X, Y, G = I[tall], J[tall], X[tall], Y[tall], G[tall]
    out = []
    for di, dj in ((3, 0), (-3, 0), (0, 3), (0, -3)):
        i2 = np.clip(I + di, 0, PCK.GNX - 1); j2 = np.clip(J + dj, 0, PCK.GNY - 1)
        g2 = L.height(PCK.GX0 + (i2 + 0.5) * PCK.CELL, PCK.GY0 + (j2 + 0.5) * PCK.CELL)
        open_ = zt[i2, j2] < g2 + 12.0
        # the face cell itself: the stone runs from (near) the ground to its top: the cell 1 step out must be open too (a real face)
        i1 = np.clip(I + di // 3, 0, PCK.GNX - 1); j1 = np.clip(J + dj // 3, 0, PCK.GNY - 1)
        open1 = zt[i1, j1] < L.height(PCK.GX0 + (i1 + 0.5) * PCK.CELL, PCK.GY0 + (j1 + 0.5) * PCK.CELL) + 12.0
        k = np.nonzero(open_ & open1)[0]
        for q in k:
            out.append((float(X[q]) + di / 3 * PCK.CELL * 0.5, float(Y[q]) + dj / 3 * PCK.CELL * 0.5, float(zt[I[q], J[q]]), float(G[q]),
                        (di / 3.0, dj / 3.0), float(zb[I[q], J[q]])))
    return out


def thin(pts, spacing_fn, rng):
    """greedy Poisson thinning in a random order: -> kept list"""
    order = rng.permutation(len(pts)); kept = []; grid = {}
    for k in order:
        p = pts[k]; sp = spacing_fn(p)
        cx, cy = int(p[0] // 256), int(p[1] // 256); ok = True
        nk = p[4]                                    # per facing: the two faces of one wall do not crowd each other out
        for a in range(cx - 2, cx + 3):
            for b in range(cy - 2, cy + 3):
                for q in grid.get((nk, a, b), ()):
                    if math.hypot(p[0] - q[0], p[1] - q[1]) < max(sp, spacing_fn(q)): ok = False; break
                if not ok: break
            if not ok: break
        if ok: kept.append(p); grid.setdefault((nk, cx, cy), []).append(p)
    return kept


def in_temple(x, y): return math.hypot(x - L.TEMPLE[0], y - L.TEMPLE[1]) < L.TEMPLE_FOOT + 300.0


def tube(pts, radii, sides=6):
    """closed tube along pts (N, 3): -> (verts, faces)"""
    pts = np.asarray(pts, float); n = len(pts)
    V = []; F = []
    up = np.array([0.0, 0.0, 1.0])
    for i in range(n):
        d = pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]; d /= max(np.linalg.norm(d), 1e-6)
        a = np.cross(d, up)
        if np.linalg.norm(a) < 1e-3: a = np.array([1.0, 0.0, 0.0])
        a /= np.linalg.norm(a); b = np.cross(d, a)
        for k in range(sides):
            t = 2 * math.pi * k / sides
            V.append(tuple(pts[i] + radii[i] * (math.cos(t) * a + math.sin(t) * b)))
    for i in range(n - 1):
        for k in range(sides):
            a0 = i * sides + k; a1 = i * sides + (k + 1) % sides
            F.append([a0, a0 + sides, a1 + sides, a1][::-1])
    F.append([k for k in range(sides)][::-1])                           # start cap (wound against the side quads' edges)
    F.append([(n - 1) * sides + k for k in range(sides)])               # end cap
    return V, F


def tube_uvs(pts, radii, sides=6, rep=256.0):
    """(overhaul 7 world pass) uvs for tube()'s faces, in texture repeats: u round the stem (its circumference, so the bark is not
    stretched), v along it (arc length): the planar default seamed and smeared the bark every few units along a curving liana"""
    pts = np.asarray(pts, float); n = len(pts)
    s = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]) / rep
    circ = 2 * math.pi * float(np.mean(radii)) / rep
    out = []
    for i in range(n - 1):
        for k in range(sides):
            u0, u1 = circ * k / sides, circ * (k + 1) / sides
            out.append([(u1, s[i]), (u1, s[i + 1]), (u0, s[i + 1]), (u0, s[i])])         # [a1, a1 + s, a0 + s, a0]
    for i, rev in ((0, True), (n - 1, False)):
        cap = [(math.cos(2 * math.pi * k / sides) * radii[i] / rep, math.sin(2 * math.pi * k / sides) * radii[i] / rep) for k in range(sides)]
        out.append(cap[::-1] if rev else cap)
    return out


def frames(P):
    """(N, 3) path -> two unit vectors square to it at every point (the same frame tube() builds)"""
    A = np.zeros_like(P); B = np.zeros_like(P); up = np.array([0.0, 0.0, 1.0]); n = len(P)
    for i in range(n):
        d = P[min(i + 1, n - 1)] - P[max(i - 1, 0)]; d /= max(np.linalg.norm(d), 1e-6)
        a = np.cross(d, up)
        if np.linalg.norm(a) < 1e-3: a = np.array([1.0, 0.0, 0.0])
        a /= np.linalg.norm(a); A[i] = a; B[i] = np.cross(d, a)
    return A, B


def densify(P, step):
    """a path resampled every ~step u (straight between its points)"""
    out = [P[0]]
    for a, b in zip(P[:-1], P[1:]):
        k = max(1, int(math.ceil(np.linalg.norm(b - a) / step)))
        out += [a + (b - a) * (j / k) for j in range(1, k + 1)]
    return np.array(out)


def catenary(p0, p1, sag, n=14, wob=0.0, rng=None):
    p0 = np.asarray(p0, float); p1 = np.asarray(p1, float)
    t = np.linspace(0, 1, n)
    P = p0 + t[:, None] * (p1 - p0)
    P[:, 2] -= sag * 4.0 * t * (1 - t)                                   # parabola ~ catenary at these sags
    if wob and rng is not None:
        off = rng.normal(0, wob, (n, 2)) * np.sin(np.pi * t)[:, None]
        P[:, :2] += off
    return P


class Lianas:
    """collects tube meshes per 1024-u cell and writes one non-solid world mesh per cell"""
    def __init__(self): self.cells = {}

    def add(self, pts, r0, r1, rng, twin=False):
        pts = np.asarray(pts, float)
        # (round 2) its own RandomState from the rope's start: the build's rng sequence (where every vine goes) stays as it was
        rng2 = np.random.RandomState(int(abs(pts[0][0] * 7.31 + pts[0][1] * 3.17 + pts[0][2])) % (1 << 30))
        ph = rng.uniform(0, 6)                           # the one draw from the build's rng, as before
        if twin and TWIN_P > 0 and rng2.uniform() < TWIN_P:
            STATS['twined'] += 1
            pitch = float(rng2.uniform(34.0, 60.0)); ph0 = rng2.uniform(0, 2 * math.pi); R = 0.55 * r0
            # a helix needs ~8 points a turn (review fix: a flat 10 u gave 3.4 a turn at a 34-u pitch, a jagged zigzag; the rope's own
            # points are 20-40 u apart). ~27 ropes a map: the extra triangles are a few tens of thousands at most
            P = densify(pts, min(10.0, pitch / 8.0))
            s = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
            A, B = frames(P)
            for side in (0.0, math.pi):
                w = 2 * math.pi * s / pitch + ph0 + side
                Q = P + R * (np.cos(w)[:, None] * A + np.sin(w)[:, None] * B)
                self._add(Q, r0 * 0.6, r1 * 0.6, ph + side, rng2)
            return
        self._add(pts, r0, r1, ph, rng2)

    def _add(self, pts, r0, r1, ph, rng2):
        n = len(pts); t = np.linspace(0, 1, n)
        radii = r0 + (r1 - r0) * t + 0.25 * r0 * np.sin(t * 9.0 + ph)
        sd = LIANA_SIDES
        v, f = tube(pts, radii, sides=sd)
        c = (int(pts[0][0] // 1024), int(pts[0][1] // 1024))
        self.cells.setdefault(c, []).append((v, f, tube_uvs(pts, radii, sides=sd) if LIANA_V2 else None, int(rng2.randint(1 << 16))))

    def write(self, group):
        nm = 0
        for c, parts in self.cells.items():
            V, F, UV, MO = [], [], [], []
            for v, f, uv, sd_ in parts:
                o = len(V); V += v; F += [[i + o for i in fc] for fc in f]
                if uv is not None: UV += uv
                q = np.asarray(v, float)               # per stem: its own moss (patches along it, more on its upper side)
                nb = fbm(q[:, 0] * 0.02, q[:, 1] * 0.02, q[:, 2] * 0.02, 3, seed=1400 + sd_ % 97) * 0.5 + 0.5
                MO.append(np.clip(0.25 + 1.1 * (nb - 0.5) + 0.45 * (sd_ % 7) / 6.0, 0.15, 0.95))
            Va = np.asarray(V, float)
            pa = np.zeros((len(V), 4)); pa[:, 0] = np.concatenate(MO)
            ti = np.ones((len(V), 4))
            kw = dict(smooth=80.0, uvs=UV) if LIANA_V2 and len(UV) == len(F) else {}      # stored normals: smoothingAngle alone does nothing
            vmesh.mesh_node(vmesh.polymesh_open(V, F, [LIANA_MAT] * len(F), paint=pa, tint=ti, **kw), group, bake=False, shadows=True,
                            visexclude=True, physics='none', smoothing=80.0)
            nm += 1
        return nm


def clear_span(st, P, g_min=130.0):
    """True when a curve (N, 3) passes over no stone cell and stays g_min over the ground (ends excluded)"""
    for p in P[2:-2]:
        i = int((p[0] - PCK.GX0) / PCK.CELL); j = int((p[1] - PCK.GY0) / PCK.CELL)
        if not (0 <= i < PCK.GNX and 0 <= j < PCK.GNY): return False
        if st.zt[i, j] > p[2] - 8.0 and st.zb[i, j] < p[2] + 8.0: return False
        if p[2] < gz(p[0], p[1]) + g_min: return False
    return True


def faces(W):
    """(round 3) the near-vertical faces of the solid world meshes for the fitting rays, built once a build"""
    fc = getattr(W, '_vine_faces', None)
    if fc is None or fc[1] != len(getattr(W, 'view_solids', None) or []):
        import mv_overlay as OV
        vs = getattr(W, 'view_solids', None) or []
        fc = (OV.Faces(vs), len(vs)); W._vine_faces = fc
    return fc[0]


def fit(FC, m, x, y, n, z, sc, z_cap=None, need=0.8, shifts=(0.0,), back=None):
    """(round 3) fit wall ivy m (origin z, scale sc) to the face behind (x, y) along -n: -> (px, py, yaw, (nx, ny), median gap, z) or
    a reason string ('no_face', 'corner', 'recess'). z_cap: the wall top (the card above it is not on the face). shifts: offsets
    along the face (shares of the card's width) tried in turn (a wall's end, a buttress beside the spot)"""
    lo, hi = S.STOCK[m]; back = IVY_BACK[m] if back is None else back
    n0 = np.array([n[0], n[1], 0.0], float); n0 /= max(np.linalg.norm(n0), 1e-9)
    z0 = z + lo[2] * sc + 6.0; z1 = z + hi[2] * sc - 4.0
    if z_cap is not None: z1 = min(z1, z_cap - 4.0)
    if z1 < z0: z1 = z0
    zs = np.linspace(z0, z1, 6)
    why = 'no_face'
    for sh in shifts:
        n = n0.copy(); bx = x - n[1] * sh * (hi[1] - lo[1]) * sc; by = y + n[0] * sh * (hi[1] - lo[1]) * sc
        ok = True
        for it in range(2):
            t = np.array([-n[1], n[0], 0.0])
            ss = np.linspace(lo[1] * sc * 0.85, hi[1] * sc * 0.85, 4)      # across the card: local y
            O = np.array([(bx + n[0] * FIT_START + t[0] * s_, by + n[1] * FIT_START + t[1] * s_, z_) for z_ in zs for s_ in ss])
            tt, NN = FC.cast(O, -n, reach=FIT_START + 40.0)
            hit = np.isfinite(tt)
            if hit.mean() < need: ok = False; break
            nf = NN[hit][:, :2].mean(0); nf = np.array([nf[0], nf[1], 0.0]) / max(float(np.hypot(*nf)), 1e-9)
            if float(nf @ n0) < 0.906: ok = False; why = 'corner'; break
            if it == 0 and float(nf @ n) > 0.9994: break           # square already (2 deg)
            if it == 0: n = nf
        if not ok: continue
        off = np.where(hit, FIT_START - tt, np.nan).reshape(len(zs), -1)     # the face's offset along n per ray (rows: bottom to top)
        oh = off[np.isfinite(off)]
        # the main face = the median offset. Stone proud of it (gen 5: a coping / cornice band 12-16 u proud over the top rows, a plinth
        # course at the foot, a boss) takes the card's part into it, hidden: at most 35 % of the rays and 20 u proud. A card whose top
        # row is in a band goes up under it, its top 1 u under the wall top
        face = float(np.median(oh)); prot = np.isfinite(off) & (off > face + 2.0)
        zz = z
        if prot.sum() > 0.2 * len(oh) or float(oh.max()) > face + 20.0:
            face = float(oh.max()); prot[:] = False
        if prot[-1].any() and z_cap is not None and z + hi[2] * sc > z_cap - 1.0: zz = z - 4.0
        gaps = face - oh[oh <= face + 2.0]
        if not len(gaps) or float(np.median(gaps)) > 6.0 or float(np.percentile(gaps, 80)) > 16.0: why = 'recess'; continue
        o = face + IVY_GAP + back * sc
        px, py = bx + n[0] * o, by + n[1] * o
        # the card's middle plane (3 u in front of its back) on a 5 x 5 grid: at most 3 points in a solid (a band's part)
        zc_ = min(zz + hi[2] * sc, z_cap) if z_cap is not None else zz + hi[2] * sc
        ly = back - 3.0
        Q = [(px + t[0] * lx * sc - n[0] * ly * sc, py + t[1] * lx * sc - n[1] * ly * sc, z_) for lx in np.linspace(lo[1] * 0.8, hi[1] * 0.8, 5)
             for z_ in np.linspace(zz + lo[2] * sc + 4.0, zc_ - 2.0, 5)]
        if int(in_solid(FC, Q).sum()) > 3: why = 'sunk'; continue
        return (px, py, yaw_out(n), (float(n[0]), float(n[1])), float(np.median(gaps)) + IVY_GAP, zz)
    return why


def fit_any(FC, m, x, y, n, zf, sc, z_cap=None, scales=(1.0, 0.75)):
    """(round 3) fit() at the full scale, then smaller (a narrow face), each with the card centred and moved a quarter of its width
    either way: -> (fit result, scale) or (reason, None). zf(scale) -> the origin z"""
    why = 'no_face'
    for k in scales:
        s_ = sc * k
        if s_ < 0.8: break
        r = fit(FC, m, x, y, n, zf(s_), s_, z_cap=z_cap, shifts=(0.0, 0.25, -0.25, 0.4, -0.4))
        if not isinstance(r, str): return r, s_
        why = r
    return why, None


def snug(FC, m, f_, z, sc, z_cap, top=True):
    """the finished wall sheet set close to the stone, with stone behind the whole of it (see SNUG): f_ = fit()'s answer, z its origin -> (x, y, z, yaw,
    scale) or None. top: the sheet hangs (its top stays when it gets smaller), else it climbs (its foot stays)"""
    if not SNUG: return f_[0], f_[1], z, f_[2], sc
    lo, hi = S.STOCK[m]; n = f_[3]; o = IVY_GAP + IVY_BACK[m] * sc; x, y = f_[0] - n[0] * o, f_[1] - n[1] * o; e = hi[2] if top else lo[2]
    for k in (1.0, 0.85, 0.7, 0.55):
        s_ = sc * k
        if k < 1.0 and s_ < 0.8: break
        r = fit(FC, m, x, y, n, z + e * (sc - s_), s_, z_cap=z_cap, need=SNUG_NEED, shifts=(0.0, 0.2, -0.2, 0.4, -0.4, 0.7, -0.7), back=IVY_SNUG[m])
        if not isinstance(r, str): STATS['snug'] = STATS.get('snug', 0) + 1; return r[0], r[1], r[5], r[2], s_
    STATS['snug_out'] = STATS.get('snug_out', 0) + 1; return None


def lay_ivy(W, FC, m, f_, z, sc, n, z_cap, top=True):
    """one wall sheet into the map (True also when it is left out: the caller's random draws go on as if it stood)"""
    q = None if over_window(W, m, f_[0], f_[1], z, sc, n) else snug(FC, m, f_, z, sc, z_cap, top)
    if q is None or over_window(W, m, q[0], q[1], q[2], q[4], n): return True
    return W.prop(None, q[0], q[1], q[2], q[3], stock=m, solid='0', reg=False, scale=q[4], tag='wall', ring_ok=True, on_stone=True) is not None


def in_solid(FC, P, reach=80.0):
    """(round 3) which points (n, 3) are inside a solid world mesh: the first near-vertical face met along +x and along -x (and along
    +y and -y) is met from behind, or not met within reach (a thick mass), and at least two are met from behind"""
    P = np.asarray(P, float); res = np.ones(len(P), bool); nb = np.zeros(len(P), int)
    if not len(FC.T): return ~res
    # (review) samples every reach / 4 (20 u): Faces bins on 64 u, and samples 80 u apart skipped the bin between them (a face 30-50 u
    # off the point, lying in that bin only, was not tested: a missed exit face read as "thick mass")
    c = FC.near([p + d * s for p in P for d in (np.array([1.0, 0, 0]), np.array([0, 1.0, 0])) for s in np.linspace(-reach, reach, 9)])
    if not len(c): return ~res
    T = FC.T[c]; N = FC.N[c]; e1 = T[:, 1] - T[:, 0]; e2 = T[:, 2] - T[:, 0]
    for d in (np.array([1.0, 0, 0]), np.array([-1.0, 0, 0]), np.array([0, 1.0, 0]), np.array([0, -1.0, 0])):
        pv = np.cross(np.broadcast_to(d, e2.shape), e2); det = (e1 * pv).sum(1)
        inv = 1.0 / np.where(np.abs(det) < 1e-9, np.nan, det)
        S_ = P[:, None, :] - T[None, :, 0]
        u = (S_ * pv[None]).sum(2) * inv[None]; q = np.cross(S_, e1[None]); v = (q * d[None, None]).sum(2) * inv[None]; t = (q * e2[None]).sum(2) * inv[None]
        ok = (u >= -1e-4) & (v >= -1e-4) & (u + v <= 1 + 1e-4) & (t > 0.0) & (t < reach)
        t = np.where(ok, t, np.inf); j = np.argmin(t, 1); tm = t[np.arange(len(P)), j]
        hb = np.isfinite(tm) & ((N[j] @ d) > 0.0)
        res &= ~np.isfinite(tm) | hb; nb += hb
    return res & (nb >= 2)


def top_z(m, zt, sc):
    """(round 3) the origin z that puts model m's top 3 u over the wall top zt"""
    return zt + 3.0 - S.STOCK[m][1][2] * sc


def leaves_on(W, P, rng, step=70.0, outward=None):
    s = 0.0; n = 0
    FC = faces(W) if FIT else None
    for k in range(1, len(P)):
        s += float(np.linalg.norm(P[k] - P[k - 1]))
        if s < step: continue
        s = 0.0
        m = S.IVY_DRAPE[1 + rng.randint(2)]
        yaw = yaw_out(outward) + rng.uniform(-25, 25) if outward is not None else rng.uniform(0, 360)
        sc = rng.uniform(0.7, 1.1)
        px, py, pz = float(P[k][0]), float(P[k][1]), float(P[k][2]) - 22.0 * sc
        tag = 'hanging'
        if FIT:
            tag = 'liana'
            if outward is not None:                  # a wall liana: the clump is held against the face (out to IVY_GAP), square to it
                r = fit(FC, m, px, py, outward, pz, sc, need=0.5)
                if not isinstance(r, str):
                    o_ = (r[0] - px) * r[3][0] + (r[1] - py) * r[3][1]
                    if o_ > 0.0: px, py = r[0], r[1]
                    if o_ > -4.0: yaw = r[2]; tag = 'wall'; STATS['clump_on_face'] += 1
            lo_, hi_ = S.STOCK[m]
            if tag == 'liana':                       # a clump in a solid (a rope's end in a gopura's mass): dropped
                a_ = math.radians(yaw); ca_, sa_ = math.cos(a_), math.sin(a_)
                Q = [(px + ca_ * lx - sa_ * ly, py + sa_ * lx + ca_ * ly, pz + lz) for (lx, ly, lz) in
                     ((0.0, 0.0, 0.0), (0.0, lo_[1] * sc * 0.6, lo_[2] * sc * 0.4), (0.0, hi_[1] * sc * 0.6, lo_[2] * sc * 0.4),
                      (0.0, 0.0, lo_[2] * sc * 0.8), (0.0, 0.0, hi_[2] * sc * 0.6))]
                if W.stone.hit(px, py, 10.0, pz + lo_[2] * sc * 0.5, pz + hi_[2] * sc * 0.5) or int(in_solid(FC, Q).sum()) >= 2:
                    STATS['clump_in_stone'] += 1; continue
        if W.prop(None, px, py, pz, yaw, stock=m, solid='0', reg=False, scale=sc,
                  tag=tag, ring_ok=True, on_stone=True) is not None: n += 1
    STATS['leaf_clumps'] += n


def over_window(W, m, x, y, z, sc, n):
    """playtest 9: an ivy sheet m at (x, y, z), scale sc, on the face n hangs over one of the temple gallery's open windows (W.windows: x, y,
    nx, ny, half width, z0, z1): left out, its random draws kept, so nothing else moves"""
    lo_, hi_ = S.STOCK[m]
    for (wx, wy, nx, ny, hw, z0, z1) in getattr(W, 'windows', ()):
        if nx * n[0] + ny * n[1] < 0.9 or abs((x - wx) * nx + (y - wy) * ny) > 40.0: continue
        s_ = (x - wx) * -ny + (y - wy) * nx; r_ = 0.8 * max(-lo_[1], hi_[1]) * sc                  # 0.8: the outline's thin leaves may touch the frame
        if abs(s_) < r_ + hw and z + lo_[2] * sc < z1 - 8.0 and z + hi_[2] * sc > z0: STATS['off_window'] = STATS.get('off_window', 0) + 1; return True
    return False


def build(W):
    if os.environ.get('MV_VINES', '1') == '0': return STATS
    rng = np.random.RandomState(7707)
    E = edges(W.stone); STATS['edge_cells'] = len(E)
    if not E: return STATS
    sp = lambda p: 140.0 if in_temple(p[0], p[1]) else 300.0
    keep = thin(E, sp, rng)
    LI = Lianas()
    FC = faces(W) if FIT else None
    KA = np.array([(p[0], p[1], p[2], p[4][0], p[4][1]) for p in keep], float)
    for (x, y, zt, g, n, zb) in keep:
        tmp = in_temple(x, y)
        if not tmp and rng.uniform() < 0.35: continue
        H = zt - g
        if zb > g + 20.0:           # an opening (door, gate passage) under this top: no drape or climber over it
            continue
        r = rng.uniform()
        if r < 0.62 and FIT:
            # (round 3) fitted to the face, its top 3 u over the wall top (see FIT)
            m = S.IVY_DRAPE[rng.randint(3)]; sc = float(rng.uniform(1.3, 2.0))
            lo_, hi_ = S.STOCK[m]; hh = hi_[2] - lo_[2]
            sc = min(sc, (H - 30.0) / hh)
            jit = rng.uniform(-6, 6)                                  # (the old yaw jitter's draw: the face sets the yaw now)
            sc0 = sc
            f_, sc = fit_any(FC, m, x, y, n, lambda s_: top_z(m, zt, s_), sc0, z_cap=zt) if sc0 > 0.9 else ('no_face', None)
            if isinstance(f_, str) and m != S.IVY_DRAPE[1] and sc0 > 0.9:     # the narrowest drape (62 u a scale) on a narrow face
                m = S.IVY_DRAPE[1]; lo_, hi_ = S.STOCK[m]; hh = hi_[2] - lo_[2]; sc0 = min(sc0, (H - 30.0) / hh)
                f_, sc = fit_any(FC, m, x, y, n, lambda s_: top_z(m, zt, s_), sc0, z_cap=zt)
            if isinstance(f_, str): STATS['fit_' + f_] += 1
            elif lay_ivy(W, FC, m, f_, f_[5], sc, n, zt):
                STATS['drapes'] += 1
                if H > 260.0 and rng.uniform() < 0.6:
                    m2 = S.IVY_DRAPE[rng.randint(3)]; s2 = float(rng.uniform(1.2, 1.7))
                    sh_ = rng.uniform(-30, 30)
                    z2 = zt + 3.0 - 0.8 * hh * sc - S.STOCK[m2][1][2] * s2       # its top 80 % of the first one's height down
                    f2 = fit(FC, m2, x + sh_ * n[1], y + sh_ * n[0], n, z2, s2, z_cap=zt, shifts=(0.0, 0.25, -0.25))
                    if isinstance(f2, str): STATS['fit_' + f2] += 1
                    elif z2 + S.STOCK[m2][0][2] * s2 > g + 10.0 and lay_ivy(W, FC, m2, f2, f2[5], s2, n, zt): STATS['drapes2'] += 1
        elif r < 0.62:
            m = S.IVY_DRAPE[rng.randint(3)]; sc = float(rng.uniform(1.3, 2.0))
            hang = {0: 85.2, 1: 77.6, 2: 69.7}[S.IVY_DRAPE.index(m)] * sc
            sc = min(sc, (H - 30.0) / (hang / sc)) if hang > H - 30.0 else sc
            off = {0: -1.0, 1: 4.0, 2: 4.0}[S.IVY_DRAPE.index(m)]
            px, py = x + n[0] * (4.0 + off), y + n[1] * (4.0 + off)
            if W.prop(None, px, py, zt - 2.0, yaw_out(n) + rng.uniform(-6, 6), stock=m, solid='0', reg=False, scale=sc, tag='hanging', ring_ok=True, on_stone=True) is not None:
                STATS['drapes'] += 1
                if H > 260.0 and rng.uniform() < 0.6:
                    m2 = S.IVY_DRAPE[rng.randint(3)]; s2 = float(rng.uniform(1.2, 1.7))
                    if W.prop(None, px + rng.uniform(-30, 30) * n[1], py + rng.uniform(-30, 30) * n[0], zt - 2.0 - hang * 0.8, yaw_out(n), stock=m2,
                              solid='0', reg=False, scale=s2, tag='hanging', ring_ok=True, on_stone=True) is not None: STATS['drapes2'] += 1
        elif FIT:
            # (round 3) a sheet climbing from the ground (ivy02a / b; ivy02_pillar is a shell round a column, 20-40 u off a flat face)
            m = S.IVY_DRAPE[rng.randint(2)]; lo_, hi_ = S.STOCK[m]; hh = hi_[2] - lo_[2]
            sc = float(rng.uniform(1.2, 1.9)); sc = min(sc, (H - 20.0) / hh)
            jit = rng.uniform(-8, 8)
            if sc > 0.9:
                sc0 = sc
                f_, sc = fit_any(FC, m, x, y, n, lambda s_: g - 3.0 - lo_[2] * s_, sc0, z_cap=zt)
                if isinstance(f_, str) and m != S.IVY_DRAPE[1]:
                    m = S.IVY_DRAPE[1]; lo_, hi_ = S.STOCK[m]; hh = hi_[2] - lo_[2]; sc0 = min(sc0, (H - 20.0) / hh)
                    f_, sc = fit_any(FC, m, x, y, n, lambda s_: g - 3.0 - lo_[2] * s_, sc0, z_cap=zt)
                if isinstance(f_, str): STATS['fit_' + f_] += 1
                else:
                    t_ = (-f_[3][1], f_[3][0])
                    gl_ = min(gz(f_[0] + t_[0] * s_, f_[1] + t_[1] * s_) for s_ in (lo_[1] * sc * 0.8, 0.0, hi_[1] * sc * 0.8))
                    zb_ = min(gl_, g) - 3.0 - lo_[2] * sc
                    if zb_ + hi_[2] * sc < zt + 4.0 and lay_ivy(W, FC, m, f_, zb_, sc, n, zt, top=False): STATS['climbers'] += 1
        else:
            sc = float(rng.uniform(1.0, 1.7)); sc = min(sc, (H - 20.0) / 141.0)
            if sc > 0.7:
                px, py = x + n[0] * 2.0, y + n[1] * 2.0
                if W.prop(None, px, py, g - 3.0, yaw_out(n) + rng.uniform(-8, 8), stock=S.IVY_CLIMB, solid='0', reg=False, scale=sc,
                          tag='hanging', ring_ok=True, on_stone=True) is not None: STATS['climbers'] += 1
        # a liana along this wall top: find another kept point on the same face line (same normal, 150-320 u along it, tops within 40 u)
        if rng.uniform() < (0.55 if tmp else 0.25):
            t_ = np.array([-n[1], n[0]])
            best = None
            dx_, dy_ = KA[:, 0] - x, KA[:, 1] - y
            along = dx_ * t_[0] + dy_ * t_[1]; across = np.abs(dx_ * n[0] + dy_ * n[1])
            ok_ = (KA[:, 3] == n[0]) & (KA[:, 4] == n[1]) & (np.abs(KA[:, 2] - zt) <= 40.0) & (along > 150.0) & (along < 320.0) & (across < 10.0)
            if ok_.any():
                q_ = int(np.nonzero(ok_)[0][0]); best = (float(KA[q_, 0]), float(KA[q_, 1]), float(KA[q_, 2]))
            if best:
                sag = float(rng.uniform(35.0, 95.0))
                p0 = (x + n[0] * 5.0, y + n[1] * 5.0, zt - 4.0); p1 = (best[0] + n[0] * 5.0, best[1] + n[1] * 5.0, best[2] - 4.0)
                P = catenary(p0, p1, sag, wob=1.5, rng=rng)
                P[:, 0] += n[0] * 3.0 * np.sin(np.linspace(0, math.pi, len(P))); P[:, 1] += n[1] * 3.0 * np.sin(np.linspace(0, math.pi, len(P)))
                if (P[:, 2] - L.height(P[:, 0], P[:, 1])).min() > 60.0:
                    LI.add(P, rng.uniform(1.6, 2.8), rng.uniform(1.4, 2.2), rng, twin=True); STATS['lianas_wall'] += 1
                    leaves_on(W, P, rng, outward=n)
                    ks_ = set()
                    for _ in range(rng.randint(1, 4)):        # strands hanging from it
                        k = rng.randint(3, len(P) - 3); top = P[k]; L_ = float(rng.uniform(40.0, 120.0))
                        L_ = min(L_, top[2] - gz(top[0], top[1]) - 40.0)
                        if L_ < 30.0: continue
                        if STRAND_UNIQ and k in ks_:          # (round 5) the same rope point twice: one tube inside the other (see STRAND_UNIQ)
                            rng.uniform(0, 6); STATS['strand_dup'] += 1; continue
                        ks_.add(k)
                        S_ = np.array([top + np.array([n[0] * 1.5 * math.sin(q * 2.0), n[1] * 1.5 * math.sin(q * 2.0), -L_ * q]) for q in np.linspace(0, 1, 6)])
                        LI.add(S_, 1.2, 0.6, rng); STATS['strands'] += 1
    # lianas across temple D: between wall tops 250-650 apart, over clear space
    T = [p for p in keep if in_temple(p[0], p[1])]
    order = rng.permutation(len(T))
    used = set()
    for a in order:
        if STATS['lianas_across'] >= 40: break
        if a in used: continue
        x, y, zt, g, n, zb = T[a]
        for b in rng.permutation(len(T))[:60]:
            if b == a or b in used: continue
            x2, y2, zt2, g2, n2, zb2 = T[b]
            d = math.hypot(x2 - x, y2 - y)
            if not (250.0 < d < 650.0) or abs(zt2 - zt) > 120.0: continue
            # each end must leave its wall outward, toward the other end
            if (x2 - x) * n[0] + (y2 - y) * n[1] < 0.5 * d or (x - x2) * n2[0] + (y - y2) * n2[1] < 0.5 * d: continue
            sag = d * float(rng.uniform(0.10, 0.20))
            P = catenary((x + n[0] * 4, y + n[1] * 4, zt - 6.0), (x2 + n2[0] * 4, y2 + n2[1] * 4, zt2 - 6.0), sag, n=18, wob=2.0, rng=rng)
            if not clear_span(W.stone, P): continue
            LI.add(P, rng.uniform(1.8, 3.0), rng.uniform(1.6, 2.6), rng, twin=True); STATS['lianas_across'] += 1
            leaves_on(W, P, rng, step=85.0)
            used.add(a); used.add(b)
            break
    STATS['liana_meshes'] = LI.write(W.group)
    print('  vines (overhaul 7 V5): %s' % STATS)
    return STATS
