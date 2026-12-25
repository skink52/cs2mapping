"""mg_monsoon base perimeter props (PLAN_SPAWN SP2, 22 Dec 2026): the T camp's earth berm, bamboo palisade, gate bastion, fire step
and log traverses; the CT firebase's drum-and-PSP revetment, PSP revetment, sandbag-and-timber blast wall and triple concertina.
New props only: tools/mv_perimeter.py (SP3) places them along the polylines of tools/layout_perim.py.

Conventions (all props): origin on the ground at the middle of the wall's line, local +x ALONG the wall, -y = OUTSIDE (the enemy side),
+y = INSIDE (the friendly side), the same as p_sandbag_mv. Every wall piece reaches below z 0 (buried footing: posts, culms, logs and
earth go down to -16..-32) so it can stand on uneven ground and be sunk to put its top at an exact height.

T camp (PAVN, 1968: earth, logs, lashed bamboo; nothing sawn or steel):
- berm_t / berm_t_64: earth berm, crest z 40, base 164 u (outer face -y at 30 deg, walkable to the palisade foot; the inner face +y a
  vertical revetment of logs held by walings and stakes). The earth runs 8 u past each end, shrunk, with closed ends, so segments set
  end to end at up to ~20 deg bend overlap without a gap. Palisade line: y 0 on the crest.
- palisade_t / _64 / _130 / _130_64 / _170: lashed bamboo palisade bay 128 (or 64) long, H = 90 / 130 / 170 u above its origin
  (tops jagged +-5 u, cut to points), culms in two staggered rows (no gap to see through), two or three bamboo rails and log posts
  every 32 u on the inside, rattan lashings. Culms and posts go down to -32: set the origin z = wall top - H; on the berm crest
  (plateau) palisade_t's top is crest + 90 = T_Z + 130.
- palisade_t_bastion: log-crib gate tower 64 x 64, top 128 (earth on top), sharpened anti-climb stakes on its outer (-y) face;
  stands on the ground at each side of a gate (the berm and palisade end against it). Symmetric: no left / right versions.
- fire_step_t: log fire step behind the palisade: a 128 x 40 deck at z 72 (y 0..40, +y = toward the camp) with an earth-and-log
  stair of three 18-u steps at its -x end (x -64..-16, y 40..88). Eye on the deck 136 clears a top at 130.
- log_traverse / _64 / _96: log-and-earth traverse (dog-leg screens, spawn ring screens, the CP covered way): two faces of
  horizontal logs held by post pairs wired across the top, earth between and on top. 128 (64) long, 44 thick, top 130 (96).

CT firebase (US Army, 1968):
- drum_revet / drum_revet_tall: dirt-filled 55-gal drums (two staggered rows; _tall two tiers) on an earth footing, faced on the
  outside (-y) with M8A1 PSP planks on angle-iron pickets, capped with sandbags (p_sandbag_mv's bags, squared ends). 128 long,
  top 100 / 128.
- psp_revet / psp_revet_tall: PSP planks both faces on pickets, earth fill, sandbag cap. 128 long, top 100 / 128.
- blast_wall / blast_wall_tall: sandbag-and-timber blast wall: 6x6 timber posts, 2x12 plank crib on both faces, earth fill,
  sandbag cap. 128 long, top 100 / 128.
- concertina_coil: one barbed-wire concertina coil 128 long (dia 36) with two short pickets.
  concertina_triple: triple standard concertina, 128 long, 80 wide: two base coils side by side, one on top, long screw pickets on
  both sides with two barbed strands. Both have NO hulls (wire: placed non-solid, so bullets and grenades pass it as they pass
  real wire; tools/mv_perimeter.ct_wire adds the player clip: gen 10 (H4 settled) a 6-u wall 140 u over the ground with a
  knife-edge top, over a crouch-jump (66 u) and a crouch-jump off a 40-u box (106 u); the coils' top is 63 u).
  Thin wire: keep the generated LOD1 in lod_decimate (--keep-lod1 concertina_coil,concertina_triple); built 22 Dec 2026 (gen 10):
  concertina_triple LOD0 23,898 tris (to 432 u), LOD1 3,300; placed with a 3,000-4,200 u fade.

Collision: hand-built convex boxes that follow each wall's drawn faces (see HULLS / each spec); no prop has an invisible ledge more
than ~5 u off its drawn surface. Materials: bamboo on the generated tiling mv_bamboo, logs on the stock bark, timbers and planks on
the stock boards, sandbags as p_sandbag_mv (the converted bag sheets when they are in the output, else the stock hessian), PSP on
the generated mv_psp tile (uv laid per plank), earth on pr_earth (a vmat on the terrain's own mv_mud textures, so earthworks read as
the valley ground; copied in from out/addon on a staged build), most culms on pr_bamboo_old (mv_bamboo's colour weathered), log end
grain, drums, wire and iron baked.

Ported: strand(), picket() and coil() from projects/trenchwarfare-cs2/tools/p_wire.py (MIT), resized for the 1968 concertina.
AI-generated (Claude) for skink52, 22 Dec 2026. Built and checked offline only (staged build, GPU renders): nothing seen in game.
"""
import os
import numpy as np
import geo
import mv_geo as MG
import mv_shaders as M
import mv_tiles  # noqa: F401  (registers the generated tiling materials: mv_psp, mv_bamboo)
import shaders as S
import stock
from noise import fbm

L_BAY = 128.0          # standard bay / segment length
BERM_H = 40.0          # berm crest height over its origin
BERM_IN = 20.0         # the berm's inner (revetted) face, y
PAL_FOOT = -32.0       # palisade culms and posts reach down to here
FIRE_STEP_Z = 72.0
TRAV_T = 22.0          # half thickness of a log traverse (log centres at +-(TRAV_T - 5))


# ---------------------------------------------------------------- helpers
def _rng(seed):
    return np.random.RandomState(int(abs(seed)) % (2 ** 31))


def _vol(m):
    a, b, c = m.V[m.F[:, 0]], m.V[m.F[:, 1]], m.V[m.F[:, 2]]
    return float(np.einsum('ij,ij->i', a, np.cross(b, c)).sum() / 6.0)


def _cap(loop_yz, x, sgn, mat, part):
    """flat cap of a closed (y, z) loop at x, facing sgn * x (ear clipping: the berm's profile is not convex)"""
    loop = np.asarray(loop_yz, float)
    if geo.poly_area(loop) < 0: loop = loop[::-1]
    tris = np.array(geo.ear_clip(loop), np.int64)
    c = geo.Mesh()
    c.V = np.stack([np.full(len(loop), x), loop[:, 0], loop[:, 1]], 1)
    lo, hi = loop.min(0), loop.max(0); ext = np.maximum(hi - lo, 1e-3)
    c.T = (loop - lo) / ext
    fn = np.cross(c.V[tris[:, 1]] - c.V[tris[:, 0]], c.V[tris[:, 2]] - c.V[tris[:, 0]])
    if (fn[:, 0] * sgn).mean() < 0: tris = tris[:, ::-1]
    c.F = tris; c.N = np.tile([float(sgn), 0.0, 0.0], (len(loop), 1))
    c.charts = [dict(w=float(ext[0]), h=float(ext[1]), mat=mat)]; c.FC = np.zeros(len(tris), np.int64)
    c.parts = [part]; c.FP = np.zeros(len(tris), np.int64)
    return c


def extrude(xs, loops, mat, part):
    """closed solid swept along x: loops[i] (n, 2) of (y, z), all the same n, at xs[i]; flat caps at both ends; outward winding"""
    xs = np.asarray(xs, float); n = len(loops[0])
    P = np.zeros((len(xs), n + 1, 3))
    for i, (x, lp) in enumerate(zip(xs, loops)):
        lp = np.asarray(lp, float)
        P[i, :n, 0] = x; P[i, :n, 1] = lp[:, 0]; P[i, :n, 2] = lp[:, 1]
        P[i, n] = P[i, 0]
    skin = geo.surface(P, mat, part)
    caps = [_cap(loops[0], xs[0], -1, mat, part), _cap(loops[-1], xs[-1], 1, mat, part)]
    m = geo.Mesh(); m.add(skin)
    for c in caps: m.add(c)
    if _vol(m) < 0:                    # the caps are oriented by their normals: a negative volume means the skin is inside out
        nf = len(skin.F); m.F[:nf] = m.F[:nf, ::-1]
    m.recompute_normals(angle=45)
    return m


def _log(p0, p1, r, seed, lod, mat='bark', sides=None, wob=0.8, taper=0.06, sharp=0.0, sharp_dir=None):
    """a round log (bark) from p0 to p1, a little crooked and tapered; sharp > 0: the last `sharp` u cut to a point (offset to
    sharp_dir, a one-sided axe cut)"""
    rng = _rng(seed)
    p0 = np.asarray(p0, float); p1 = np.asarray(p1, float); d = p1 - p0; Ln = float(np.linalg.norm(d))
    if Ln < 1e-3: return geo.Mesh()
    ax = d / Ln
    side = np.cross(ax, [0, 0, 1.0]) if abs(ax[2]) < 0.9 else np.cross(ax, [1.0, 0, 0])
    side /= np.linalg.norm(side); up = np.cross(side, ax)
    k = 4 if lod == 0 else 2
    ts = np.linspace(0, 1, k + 1)
    bend = rng.uniform(-1, 1) * wob; bend2 = rng.uniform(-1, 1) * wob
    pts = [p0 + d * t + side * bend * np.sin(np.pi * t) + up * bend2 * np.sin(np.pi * t) for t in ts]
    rad = [r * (1 + taper / 2 - taper * t) * rng.uniform(0.97, 1.03) for t in ts]
    if sharp > 0:
        tip = p1.copy()
        pts[-1] = p1 - ax * sharp
        off = np.asarray(sharp_dir if sharp_dir is not None else up, float); off = off / (np.linalg.norm(off) + 1e-9)
        pts.append(tip + off * rad[-1] * 0.55); rad.append(0.3)
    sd = sides or (8 if lod == 0 else 5)
    m = geo.tube(pts, rad, sides=sd, mat=mat, part=geo.frame(seed=int(seed) % 100000, tone=rng.rand()), caps=False,
                 phase=rng.uniform(0, 6.28))
    return _endcaps(m, pts, sd, sharp > 0, seed)


def _endcaps(m, pts, sides, tip, seed):
    """close a tube's ends with end-grain disks (sawn / axe-cut wood: rings, checks), each its own part centred on the cut so the
    end-grain shader draws rings round it; a sharpened tip keeps its tiny bark cap"""
    npt = len(pts)
    for j, sgn in ((0, -1), (npt - 1, 1)):
        ring = m.V[j::npt][:sides]
        c = np.asarray(pts[j], float)
        nrm = (np.asarray(pts[min(j + 1, npt - 1)], float) - np.asarray(pts[max(j - 1, 0)], float)) * sgn
        nrm = nrm / (np.linalg.norm(nrm) + 1e-9)
        mat = 'endgrain' if not (tip and j == npt - 1) else m.charts[0]['mat']
        m.add(geo.disk(c, ring, nrm, mat, geo.frame(o=c, seed=int(seed) % 100000 + j)))
    return m


def _culm(p0, p1, r, seed, lod, sharp=7.0, sharp_dir=(0, -1, 0)):
    """a bamboo culm from p0 to p1, its end cut to a point (offset toward sharp_dir, the one-sided cut facing the outside; None =
    a centred point)"""
    rng = _rng(seed)
    p0 = np.asarray(p0, float); p1 = np.asarray(p1, float)
    ax = (p1 - p0) / (np.linalg.norm(p1 - p0) + 1e-9)
    mid = (p0 + p1) / 2 + np.array([rng.uniform(-0.6, 0.6), rng.uniform(-0.4, 0.4), 0]) * (1.0 if ax[2] > 0.9 else 0.2)   # stakes stay straight
    top = p1 - ax * sharp
    off = np.zeros(3) if sharp_dir is None else np.asarray(sharp_dir, float) * r * 0.6
    pts = [p0, mid, top, p1 + off]
    rad = [r, r * 0.98, r * 0.95, 0.25]
    sd = 7 if lod == 0 else 4
    m = geo.tube(pts, rad, sides=sd, mat='bamboo', part=geo.frame(seed=int(seed) % 100000, tone=rng.uniform(0.2, 0.9)), caps=False,
                 phase=rng.uniform(0, 6.28))
    return _endcaps(m, pts, sd, True, seed)


def _ring(c, ea, eb, a, b, rr, mat, part, n=10):
    """closed ellipse tube (a lashing turn): centre c, semi-axes a along ea and b along eb"""
    c = np.asarray(c, float); ea = np.asarray(ea, float); eb = np.asarray(eb, float)
    ea = ea / np.linalg.norm(ea); eb = eb / np.linalg.norm(eb)
    t = np.linspace(0, 2 * np.pi, n + 1)
    pts = c[None] + np.cos(t)[:, None] * ea[None] * a + np.sin(t)[:, None] * eb[None] * b
    return geo.tube(pts, rr, sides=4, mat=mat, part=part, caps=False)


def _lash(c, ey, ex_, a, b, part):
    """a cross lashing at a crossing: two turns on the diagonals"""
    m = geo.Mesh()
    ex_ = np.asarray(ex_, float)
    for s in (-1, 1):
        d = ex_ + s * np.array([0, 0, 1.0]); d /= np.linalg.norm(d)
        m.add(_ring(c, ey, d, a, b, 0.45, 'rope', part))
    return m


def _psp_uv(m, x0=-200.0, z0=-50.0, PSP_S=228.0, axis='y'):
    """mv_psp tile uv on the PSP charts of m: U across the planks (world x), V along them (world z); a plank 38 u wide covers one
    plank of the tile when its left edge sits on a multiple of 38"""
    fp = np.array([m.charts[c]['mat'] == 'psp' for c in m.FC]) if len(m.FC) else np.zeros(0, bool)
    vs = np.unique(m.F[fp].ravel())
    if len(vs):
        m.T[vs] = np.stack([(m.V[vs, 0] - x0) / PSP_S, (m.V[vs, 2] - z0) / PSP_S], 1)
    return m


def _earth_noise(V, amp, seed, mask=None):
    n = fbm(V[:, 0] * 0.045, V[:, 1] * 0.045, V[:, 2] * 0.045, 4, seed=seed) * amp + \
        fbm(V[:, 0] * 0.22, V[:, 1] * 0.22, V[:, 2] * 0.22, 2, seed=seed + 1) * amp * 0.25
    return n if mask is None else n * mask


def _stone(c, size, rng, part, sink=0.4):
    s = geo.rbox(size * rng.uniform(0.9, 1.3), size * rng.uniform(0.7, 1.0), size * rng.uniform(0.45, 0.7), r=size * 0.22, seg=1,
                 mat='stone', part=part, center=(0, 0, 0))
    n = fbm(s.V[:, 0] * 0.3 + rng.rand() * 9, s.V[:, 1] * 0.3, s.V[:, 2] * 0.3, 2, seed=5)
    s.V *= (1 + 0.18 * n)[:, None]
    s.transform(geo.euler(rng.uniform(0, 360), rng.uniform(-15, 15), rng.uniform(-15, 15)),
                (c[0], c[1], c[2] - size * sink * 0.5))
    s.recompute_normals(angle=50)
    return s


# ---------------------------------------------------------------- T: berm
def berm_profile():
    """the berm's closed (y, z) loop, from the inner foot up the revetted face, over the crest, down the outer face, back along the
    buried bottom. Outer face 30 deg from y -26 to -70, easing into the ground by y -144"""
    top = [(BERM_IN, -16.0), (BERM_IN, 34.0), (BERM_IN - 0.8, 38.0), (BERM_IN - 3.5, 40.2), (12.0, 41.0), (2.0, 41.3), (-8.0, 41.0),
           (-16.0, 40.4), (-21.5, 39.0), (-26.0, 37.0)]
    for y in np.arange(-34.0, -71.0, -8.0):              # 30 deg
        top.append((y, 37.0 - (-26.0 - y) * np.tan(np.radians(30))))
    for (y, z) in ((-80.0, 7.6), (-92.0, 3.6), (-106.0, 1.0), (-120.0, -0.6), (-133.0, -2.0), (-144.0, -4.5), (-147.0, -10.0),
                   (-147.0, -16.0)):
        top.append((y, z))
    return np.array(top, float)


def berm(lod=0, seed=301, length=L_BAY):
    rng = _rng(seed)
    p = geo.frame(seed=seed)
    prof = berm_profile()
    n = len(prof)
    half = length / 2.0; ext = 8.0
    step = 4.0 if lod == 0 else 16.0
    xs = np.concatenate([[-half - ext], np.arange(-half, half + 1e-6, step), [half + ext]])
    # vertex-wise displacement along the profile's 2D normal: none on the revetted face and the buried bottom, tapered to 0 at the
    # segment ends (so neighbours meet on the same profile), erosion rills down the outer face
    seg = np.diff(np.vstack([prof, prof[:1]]), axis=0)
    tn = (seg + np.roll(seg, 1, axis=0)); nrm2 = np.stack([tn[:, 1], -tn[:, 0]], 1)
    nrm2 /= np.linalg.norm(nrm2, axis=1, keepdims=True) + 1e-9
    cen = prof.mean(0)
    if (np.einsum('ij,ij->i', nrm2, prof - cen) < 0).sum() > n / 2: nrm2 = -nrm2
    live = np.array([(y < BERM_IN - 0.5) for (y, z) in prof], float) * np.clip((prof[:, 1] - 1.0) / 8.0, 0, 1)
    slope = np.array([1.0 if (-110.0 < y < -24.0) else 0.0 for (y, z) in prof])
    loops = []
    for x in xs:
        endk = np.clip((half - abs(x)) / 20.0, 0.0, 1.0)
        V = np.stack([np.full(n, x), prof[:, 0], prof[:, 1]], 1)
        d = _earth_noise(V, 2.6, seed) * live * (0.25 + 0.75 * endk)
        d = d + slope * live * endk * 1.1 * np.sin(x * 0.31 + 2.0 * fbm(x * 0.05, prof[:, 0] * 0.02, 0.0, 2, seed=seed + 7)) \
            * np.clip((-prof[:, 0] - 30.0) / 30.0, 0, 1)
        lp = prof + nrm2 * d[:, None]
        if abs(x) > half + 1e-6:             # the overlap past the end: shrunk 4 % toward the section's centre, 1 u lower
            lp = cen + (lp - cen) * 0.96; lp[:, 1] -= 1.0
        loops.append(lp)
    m = extrude(xs, loops, 'earth', p)
    # revetment of the inner face: split logs on end, two walings, stakes, lashings
    xr = np.arange(-half + 4.5, half - 4.0, 8.6)
    for k, x in enumerate(xr):
        top = BERM_H + rng.uniform(1.0, 5.0)
        m.add(_log((x + rng.uniform(-0.5, 0.5), BERM_IN + 1.2, -16.0), (x + rng.uniform(-1.0, 1.0), BERM_IN + 1.6, top),
                   rng.uniform(4.1, 4.7), seed * 10 + k, lod, wob=0.4, sides=7 if lod == 0 else 5))
    yw = BERM_IN + 5.8 + 3.4
    for j, zw in enumerate((9.0, 31.0)):
        m.add(_log((-half + 1.0, yw, zw + rng.uniform(-1, 1)), (half - 1.0, yw, zw + rng.uniform(-1, 1)), 3.4, seed * 20 + j, lod, wob=0.6))
    ys = yw + 3.4 + 2.6
    for k, x in enumerate(np.arange(-half + 20.0, half - 10.0, 42.0)):
        m.add(_log((x, ys, -16.0), (x + rng.uniform(-1, 1), ys + rng.uniform(-0.5, 0.5), BERM_H + 6.0), 2.6, seed * 30 + k, lod,
                   wob=0.3, sharp=5.0, sharp_dir=(0, 1, 0)))
        if lod == 0:
            for zw in (9.0, 31.0):
                m.add(_lash((x, (yw + ys) / 2, zw), (0, 1, 0), (1, 0, 0), 6.4, 3.6, p))
    # a few laterite clods half sunk in the outer face
    if lod == 0:
        for k in range(4):
            y = rng.uniform(-110, -36); x = rng.uniform(-half + 14, half - 14)
            j = np.argmin(np.abs(prof[:, 0] - y)); z = prof[j, 1]
            m.add(_stone((x, y, z), rng.uniform(5, 8), rng, geo.frame(seed=seed + 40 + k)))
    m.recompute_normals(angle=50)
    return m


def berm_hulls(length=L_BAY):
    """the berm as three convex prisms (core under the crest, the 30-deg face, the easing toe) + the revetment logs' slab"""
    half = length / 2.0 + 4.0
    prof = berm_profile()
    def prism(poly):
        poly = np.asarray(poly, float)
        return np.array([[x, y, z] for x in (-half, half) for (y, z) in poly])
    core = [(BERM_IN, -16), (BERM_IN, 40), (-26, 40), (-26, -16)]
    face = [(-26, -16), (-26, 37.5), (-70, 12.1), (-80, 7.4), (-80, -16)]
    toe = [(-80, -16), (-80, 7.4), (-106, 0.8), (-144, -4.6), (-144, -16)]
    revet = [(BERM_IN, -16), (BERM_IN, 42), (BERM_IN + 15.0, 42), (BERM_IN + 15.0, -16)]
    return [prism(core), prism(face), prism(toe), np.array([[x, y, z] for x in (-length / 2, length / 2) for (y, z) in revet])]


# ---------------------------------------------------------------- T: bamboo palisade
PAL_Y = dict(a=-1.8, b=3.0, rail=7.0, post=12.8)
PAL_POST_R, PAL_RAIL_R = 4.5, 2.2


def pal_rails(H):
    return [H * 0.28, H * 0.78] if H <= 100 else [H * 0.2, H * 0.5, H * 0.8]


def palisade(lod=0, seed=311, length=L_BAY, H=90.0):
    """lashed bamboo palisade bay along x: row A culms (outer, -y) r 2.5-3.1 at a 5.6 pitch, row B (inner) offset half a pitch,
    a little shorter; bamboo rails on the inside, log posts every 32 behind them, cross lashings"""
    rng = _rng(seed)
    p = geo.frame(seed=seed)
    m = geo.Mesh()
    half = length / 2.0
    pitch = 5.6
    for row, (y0, rlo, rhi, dh) in enumerate(((PAL_Y['a'], 2.5, 3.1, 0.0), (PAL_Y['b'], 2.2, 2.8, -9.0))):
        x = -half + pitch / 2 + (pitch / 2 if row else 0.0)
        k = 0
        while x < half - 1.0:
            r = rng.uniform(rlo, rhi)
            top = H + dh + rng.uniform(-5.0, 3.0)
            xx = x + rng.uniform(-0.4, 0.4)
            m.add(_culm((xx, y0 + rng.uniform(-0.5, 0.5), PAL_FOOT), (xx + rng.uniform(-0.8, 0.8), y0 + rng.uniform(-0.6, 0.6), top),
                        r, seed * 1000 + row * 300 + k, lod, sharp=rng.uniform(5.0, 9.0)))
            x += pitch; k += 1
    rails = pal_rails(H)
    for j, zr in enumerate(rails):
        a = (-half + 0.6, PAL_Y['rail'], zr + rng.uniform(-1, 1)); b = (half - 0.6, PAL_Y['rail'], zr + rng.uniform(-1, 1))
        m.add(geo.tube([a, ((a[0] + b[0]) / 2, PAL_Y['rail'] + 0.4, (a[2] + b[2]) / 2 - 0.6), b], PAL_RAIL_R, sides=7 if lod == 0 else 4,
                       mat='bamboo', part=geo.frame(seed=seed + 50 + j, tone=rng.rand())))
    posts = [x for x in np.arange(-half + 16.0, half - 8.0, 32.0)]
    for k, x in enumerate(posts):
        m.add(_log((x, PAL_Y['post'], PAL_FOOT), (x + rng.uniform(-0.8, 0.8), PAL_Y['post'] + rng.uniform(-0.5, 0.5), H - 12.0 + rng.uniform(-2, 2)),
                   PAL_POST_R, seed * 40 + k, lod, wob=0.4))
        if lod == 0:
            for zr in rails:
                m.add(_lash((x, (PAL_Y['rail'] + PAL_Y['post']) / 2, zr), (0, 1, 0), (1, 0, 0), 6.9, 4.4, p))
    if lod == 0:                     # rattan ties: rail to every third culm of the inner row
        xb = np.arange(-half + pitch, half - 1.0, pitch)[::3]
        for x in xb:
            for zr in rails:
                m.add(_ring((x, (PAL_Y['b'] + PAL_Y['rail']) / 2, zr), (0, 1, 0), (0.35, 0, 1.0), 4.4, 2.8, 0.4, 'rope', p, n=8))
    m.recompute_normals(angle=50)
    return m


def palisade_hulls(length=L_BAY, H=90.0):
    """review fix (22 Dec 2026): the culm wall is one convex prism with a ridged top (edges H-12, ridge H-3, faces ~52 deg: steeper
    than CS2's ~45.6 deg walkable limit), so nobody stands or walks on the wall top (it was a flat 14-u ledge at H-7, reachable from a
    fire step at 72); 1.5 u past each bay end so bends leave no slit. Posts: box + pyramid tip (53 deg), no flat top to stand on."""
    half = length / 2.0 + 1.5
    y0, y1 = PAL_Y['a'] - 3.1, PAL_Y['rail'] + PAL_RAIL_R
    yc = (y0 + y1) / 2.0
    wall = [[x, y, z] for x in (-half, half) for y in (y0, y1) for z in (PAL_FOOT, H - 12.0)] + [[x, yc, H - 3.0] for x in (-half, half)]
    out = [np.array(wall, float)]
    for x in np.arange(-length / 2.0 + 16.0, length / 2.0 - 8.0, 32.0):
        p = MG.pts_box(x - PAL_POST_R, PAL_Y['rail'] + PAL_RAIL_R - 0.9, PAL_FOOT, x + PAL_POST_R, PAL_Y['post'] + PAL_POST_R, H - 17.0)
        out.append(np.vstack([p, [[x, PAL_Y['post'], H - 11.0]]]))
    return out


# ---------------------------------------------------------------- T: gate bastion (log crib)
BAS_HALF, BAS_TOP = 27.0, 128.0


def bastion(lod=0, seed=321):
    """log-cabin crib 64 x 64 (log centres at +-27, ends crossing 6 u proud), earth-filled, sod on top; sharpened bamboo stakes
    jutting out of the outer (-y) face as an anti-climb apron; four short corner stakes on the top"""
    rng = _rng(seed)
    p = geo.frame(seed=seed)
    m = geo.Mesh()
    r = 5.0; h0 = -20.0; e = BAS_HALF + 11.0
    z = h0 + r; k = 0
    while z < BAS_TOP - r + 0.5:
        along_x = (k % 2 == 0)
        for s in (-1, 1):
            if along_x:
                a = (-e + rng.uniform(-2, 1), s * BAS_HALF, z); b = (e + rng.uniform(-1, 2), s * BAS_HALF, z)
            else:
                a = (s * BAS_HALF, -e + rng.uniform(-2, 1), z + 0.0); b = (s * BAS_HALF, e + rng.uniform(-1, 2), z)
            m.add(_log(a, b, r * rng.uniform(0.94, 1.06), seed * 100 + k * 2 + (s > 0), lod, wob=0.5))
        z += r * 1.0; k += 1               # alternate courses half a log apart: each face is closed log to log
    # earth fill on top (a low mound inside the crib) with a sod skin
    n = 20
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    xs = np.linspace(-BAS_HALF + 1, BAS_HALF - 1, 9)
    loops = []
    for x in xs:
        w = BAS_HALF - 1.0
        yz = np.stack([np.sign(np.cos(t)) * np.abs(np.cos(t)) ** 0.4 * w, BAS_TOP - 8.0 + (np.sin(t) * 0.5 + 0.5) * 6.0 * (1 - (x / BAS_HALF) ** 4)], 1)
        loops.append(yz)
    m.add(extrude(xs, loops, 'earth', p))
    # anti-climb stakes out of the outer face, two rows, pointing out and up
    for row, zc in enumerate((62.0, 98.0)):
        for j, x in enumerate(np.linspace(-BAS_HALF + 4, BAS_HALF - 4, 6)):
            x += rng.uniform(-2, 2)
            a = np.array([x, -BAS_HALF + 2.0, zc + rng.uniform(-3, 3)])
            ang = np.radians(rng.uniform(30, 45)); L_ = rng.uniform(34, 44)
            b = a + np.array([rng.uniform(-6, 6), -np.cos(ang) * L_, np.sin(ang) * L_])
            m.add(_culm(a, b, rng.uniform(1.5, 2.0), seed * 7 + row * 20 + j, lod, sharp=6.0, sharp_dir=None))
    for (sx, sy) in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        m.add(_culm((sx * (BAS_HALF - 3), sy * (BAS_HALF - 3), BAS_TOP - 14.0), (sx * (BAS_HALF - 2), sy * (BAS_HALF - 1), BAS_TOP + 18.0),
                    2.6, seed + 900 + sx * 3 + sy, lod, sharp=7.0, sharp_dir=(sx * 0.7, sy * 0.7, 0)))
    m.recompute_normals(angle=50)
    return m


def bastion_hulls():
    b = BAS_HALF + 5.0
    return [MG.pts_box(-b, -b, -20.0, b, b, BAS_TOP)]


# ---------------------------------------------------------------- T: fire step
FS_DEPTH, FS_STAIR = 40.0, (-64.0, -16.0)


def fire_step(lod=0, seed=331, length=L_BAY):
    """log crib platform behind the palisade (y 0..40, deck top at 72) with a stair of three 18-u steps (earth core, log risers
    and treads) going down toward the camp (+y) at its -x end"""
    rng = _rng(seed)
    p = geo.frame(seed=seed)
    m = geo.Mesh()
    half = length / 2.0; r = 4.5; zt = FIRE_STEP_Z
    # crib faces: front (+y, the camp side) and back (the wall side), and both ends
    for face, yc in enumerate((FS_DEPTH - r, r)):
        z = -6.0 + r; k = 0
        while z < zt - 2 * r - 0.5:
            m.add(_log((-half - 2 + rng.uniform(-1, 1), yc, z), (half + 2 + rng.uniform(-1, 1), yc, z), r * rng.uniform(0.95, 1.05),
                       seed * 50 + face * 20 + k, lod, wob=0.5))
            z += 2 * r * 0.95; k += 1
    for sx in (-1, 1):
        z = -6.0 + r; k = 0
        while z < zt - 2 * r - 0.5:
            m.add(_log((sx * (half - r), -1.0, z), (sx * (half - r), FS_DEPTH + 1.0, z), r, seed * 60 + (sx > 0) * 20 + k, lod, wob=0.3))
            z += 2 * r * 0.95; k += 1
    # deck: logs across (along y), tops at 72
    for k, x in enumerate(np.arange(-half + 4.0, half - 3.0, 8.2)):
        m.add(_log((x + rng.uniform(-0.4, 0.4), -1.5, zt - 4.0), (x + rng.uniform(-0.6, 0.6), FS_DEPTH + 1.5, zt - 4.0), 4.0, seed * 70 + k, lod, wob=0.3))
    # stair: earth core + log risers and treads
    x0, x1 = FS_STAIR
    for k, (y0, ztop) in enumerate(((FS_DEPTH, 54.0), (FS_DEPTH + 16.0, 36.0), (FS_DEPTH + 32.0, 18.0))):
        poly = [(y0 - 2.0, -8.0), (y0 + 16.0, -8.0), (y0 + 16.0, ztop - 4.0), (y0 - 2.0, ztop - 4.0)]
        core = extrude([x0 + 1.0, x1 - 1.0], [poly, poly], 'earth', p)
        V = core.V; core.V = V + np.stack([np.zeros(len(V)), np.zeros(len(V)), np.zeros(len(V))], 1)
        m.add(core)
        # the riser: logs along x stacked up the step's front (+y) face; the tread: two logs along x on top
        z = -4.0 + r; j = 0
        while z < ztop - r - 0.5:
            m.add(_log((x0, y0 + 16.0 + 0.5, z), (x1, y0 + 16.0 + 0.5, z), r * 0.95, seed * 80 + k * 10 + j, lod, wob=0.3, sides=7 if lod == 0 else 5))
            z += 2 * r * 0.95; j += 1
        for j, yy in enumerate((y0 + 4.0, y0 + 12.0)):
            m.add(_log((x0 + rng.uniform(-1, 1), yy, ztop - 4.0), (x1 + rng.uniform(-1, 1), yy, ztop - 4.0), 4.0, seed * 90 + k * 10 + j, lod, wob=0.2))
    m.recompute_normals(angle=50)
    return m


def fire_step_hulls(length=L_BAY):
    half = length / 2.0; x0, x1 = FS_STAIR
    return [MG.pts_box(-half - 2, 0.0, -8.0, half + 2, FS_DEPTH, FIRE_STEP_Z),
            MG.pts_box(x0, FS_DEPTH, -8.0, x1, FS_DEPTH + 16.0, 54.0),
            MG.pts_box(x0, FS_DEPTH + 16.0, -8.0, x1, FS_DEPTH + 32.0, 36.0),
            MG.pts_box(x0, FS_DEPTH + 32.0, -8.0, x1, FS_DEPTH + 48.0, 18.0)]


# ---------------------------------------------------------------- T: log traverse
def log_traverse(lod=0, seed=341, length=L_BAY, H=130.0):
    """two faces of horizontal logs (y = +-(TRAV_T - 5)) between post pairs wired across the top, earth fill between and mounded on
    top, the ends closed by logs on end"""
    rng = _rng(seed)
    p = geo.frame(seed=seed)
    m = geo.Mesh()
    half = length / 2.0; r = 5.0; yf = TRAV_T - r
    for face, s in enumerate((-1, 1)):
        z = -14.0 + r; k = 0
        while z < H - r - 0.5:
            m.add(_log((-half - 3 + rng.uniform(-1, 1), s * yf, z), (half + 3 + rng.uniform(-1, 1), s * yf + rng.uniform(-0.6, 0.6), z + rng.uniform(-0.6, 0.6)),
                       r * rng.uniform(0.94, 1.06), seed * 50 + face * 40 + k, lod, wob=0.7))
            z += 2 * r * 0.93; k += 1
    yp = TRAV_T + 3.6
    nposts = 3 if length > 100 else 2
    xp = np.linspace(-half + 16.0, half - 16.0, nposts)
    for k, x in enumerate(xp):
        for s in (-1, 1):
            m.add(_log((x, s * yp, -24.0), (x + rng.uniform(-1, 1), s * yp, H + 8.0 + rng.uniform(-2, 2)), 3.6, seed * 60 + k * 2 + (s > 0), lod,
                       wob=0.3, sharp=5.0, sharp_dir=(0, s, 0)))
        if lod == 0:                  # the tie wire across the top (wrapped round both posts)
            pts = [(x - 0.3, -yp, H + 2.0), (x + 0.5, -yp * 0.3, H + 5.0), (x - 0.4, yp * 0.3, H + 5.2), (x + 0.3, yp, H + 2.0)]
            m.add(geo.tube(pts, 0.35, sides=4, mat='iron', part=p, caps=True))
            for s in (-1, 1):
                m.add(_ring((x, s * yp, H + 2.0), (1, 0, 0), (0, 1, 0), 4.2, 4.2, 0.35, 'iron', p, n=8))
    # ends: logs on end, closing the gap between the faces
    for sx in (-1, 1):
        for j, y in enumerate(np.linspace(-yf + 6.5, yf - 6.5, 3)):
            m.add(_log((sx * (half - 1.0), y, -14.0), (sx * (half - 1.0), y + rng.uniform(-0.5, 0.5), H - 2.0 + rng.uniform(-3, 2)), 4.6,
                       seed * 70 + (sx > 0) * 10 + j, lod, wob=0.3))
    # earth: the fill showing between the top logs and mounded over them
    n = 18; t = np.linspace(0, np.pi, n)
    xs = np.linspace(-half, half, 17 if lod == 0 else 5)
    loops = []
    for x in xs:
        w = yf + 2.0
        top = np.stack([-np.cos(t) * w, H - 6.0 + np.sin(t) ** 0.7 * 9.0], 1)
        V = np.stack([np.full(n, x), top[:, 0], top[:, 1]], 1)
        top[:, 1] += _earth_noise(V, 2.0, seed) * np.sin(t) * (1.0 - 0.6 * (abs(x) / half) ** 6)
        lp = np.vstack([top, [(w, H - 16.0), (-w, H - 16.0)]])
        loops.append(lp)
    m.add(extrude(xs, loops, 'earth', p))
    m.recompute_normals(angle=50)
    return m


def traverse_hulls(length=L_BAY, H=130.0):
    half = length / 2.0
    return [MG.pts_box(-half - 2.0, -TRAV_T, -24.0, half + 2.0, TRAV_T, H + 1.0)]


# ---------------------------------------------------------------- CT: drum and PSP revetment
DR_FOOT = 12.0


def _drum(lod, seed, mat):
    import p_base
    return p_base.drum(lod=lod, seed=seed, mat=mat)


def _bag_cap(lod, seed, z0, height, length=L_BAY, base=50.0, top=40.0, y=0.0):
    """p_sandbag_mv's bags as a cap, squared ends (V17 ENDS), moved up to z0"""
    import p_sandbag_mv as SB
    w, _, _ = SB.wall(height=height, length=length, base=base, top=top, seed=seed, lod=lod, ends=(-1, 1))
    # the wall's buried footing courses (z < 0) would sit inside the drums / the crib: drop every bag (part) that lies wholly
    # under z 1 (bags that straddle it stay, so nothing opens), and the sealing slab under the footprint with them
    if len(w.F):
        vz = np.full(len(w.parts), -1e9)
        np.maximum.at(vz, np.repeat(w.FP, 3), w.V[w.F.ravel(), 2])
        keep = vz[w.FP] >= 1.0
        w.F, w.FC, w.FP = w.F[keep], w.FC[keep], w.FP[keep]
    w.transform(None, (0.0, y, z0))
    return w


def _footing(xs_half, y0, y1, z1, seed, lod, mat='earth', batter=True):
    """a packed-earth sill along x: trapezoid y0..y1 (batter: the foot 6 u wider each side; False: a plain fill between two faces),
    top z1, buried to -10"""
    p = geo.frame(seed=seed)
    xs = np.linspace(-xs_half, xs_half, 17 if lod == 0 else 5)
    loops = []
    for x in xs:
        b6, b4 = (6.0, 4.0) if batter else (0.0, 0.0)
        poly = np.array([(y0 - b6, -10.0), (y1 + b6, -10.0), (y1 + b4, z1 * 0.5), (y1, z1), (y0, z1), (y0 - b4, z1 * 0.5)], float)
        V = np.stack([np.full(len(poly), x), poly[:, 0], poly[:, 1]], 1)
        msk = (poly[:, 1] > z1 - 1.0 if not batter else poly[:, 1] > -5).astype(float) * (1 - 0.7 * (abs(x) / xs_half) ** 6)
        poly[:, 1] += _earth_noise(V, 1.6, seed) * msk
        loops.append(poly)
    return extrude(xs, loops, mat, p)


def _psp_face(m, y, z0, z1, xs_c, seed, rng, lean=-1.5, out=-1):
    """vertical PSP planks (38 x 1.6) at y on the face, centres xs_c, z0..z1 (+-3), leaning back `lean` deg; angle-iron pickets in
    front of the joints. out = -1: the face looks to -y"""
    p = geo.frame(seed=seed)
    for k, xc in enumerate(xs_c):
        zt = z1 + rng.uniform(-3, 3)
        pl = MG.box(xc - 19.0, -0.8, z0, xc + 19.0, 0.8, zt, 'psp', p, r=0.2)
        pl.transform(geo.rot('x', lean * out), (0.0, y, 0.0)); m.add(pl)
    pk = sorted({round((a + b) / 2, 1) for a, b in zip(xs_c[:-1], xs_c[1:])}) or [xs_c[0]]
    for k, xp in enumerate(pk):
        yp = y + out * 2.4
        zt = z1 + 4.0
        L1 = MG.box(xp - 2.2, yp - 0.3, z0 - 8.0, xp + 2.2, yp + 0.3, zt, 'iron', p, r=0.1)          # angle iron: two flanges
        L2 = MG.box(xp - 0.3, yp, z0 - 8.0, xp + 0.3, yp + out * 4.0, zt, 'iron', p, r=0.1)
        m.add(L1); m.add(L2)
        for zw in (z0 + 14.0, zt - 10.0):                                                           # the wire tie through the planks
            m.add(_ring((xp, y + out * 1.2, zw), (0, 1, 0), (0, 0, 1), 2.4, 1.2, 0.25, 'iron', p, n=8))
    return m


def drum_revet(lod=0, seed=351, tiers=1, length=L_BAY):
    """dirt-filled 55-gal drums in two staggered rows (y -9 outer, +13 inner; tiers 1 or 2) on an earth sill (top 12), PSP planks on
    angle-iron pickets on the outer face, a sandbag cap to 100 (one tier) / 128 (two tiers)"""
    rng = _rng(seed)
    m = geo.Mesh()
    half = length / 2.0
    m.add(_footing(half + 2.0, -22.0, 26.0, DR_FOOT, seed, lod))
    mats = ['od', 'od', 'rust', 'khaki', 'od', 'rust', 'od_dark']
    z = DR_FOOT
    for t in range(tiers):
        for row, (yy, xs) in enumerate(((-9.0, np.arange(-51.2, 52.0, 25.6)), (13.0, np.arange(-38.4, 39.0, 25.6)))):
            for k, x in enumerate(xs):
                d = _drum(lod, seed * 10 + t * 50 + row * 20 + k, mats[rng.randint(len(mats))])
                d.transform(geo.euler(rng.uniform(0, 360), rng.uniform(-1.5, 1.5), rng.uniform(-1.5, 1.5)),
                            (x + rng.uniform(-0.8, 0.8), yy + rng.uniform(-0.8, 0.8), z - 0.6 + rng.uniform(-0.4, 0.4)))
                m.add(d)
        z += 34.0
    zcap = z - 1.0
    top_h = (100.0 if tiers == 1 else 128.0) - zcap
    m.add(_bag_cap(lod, seed + 7, zcap, top_h, length=length, base=52.0, top=42.0, y=2.0))
    zpsp = (82.0 if tiers == 1 else 110.0)
    _psp_face(m, -23.4, -8.0, zpsp, [-44.0, 0.0, 44.0], seed + 3, rng)
    _psp_uv(m)
    # earth spilled along the inner foot
    m.add(_footing(half - 2.0, 26.0, 34.0, 5.0, seed + 11, lod))
    m.recompute_normals(angle=50)
    return m


def psp_revet(lod=0, seed=361, H=100.0, length=L_BAY):
    """PSP planks on pickets on both faces (y -18 / +18), earth fill, a sandbag cap: to 100 or 128"""
    rng = _rng(seed)
    p = geo.frame(seed=seed)
    m = geo.Mesh()
    half = length / 2.0
    zpsp = 66.0 if H <= 100 else 90.0
    m.add(_footing(half - 1.0, -15.6, 15.6, zpsp - 3.0, seed, lod, batter=False))       # the fill between the faces
    _psp_face(m, -18.0, -8.0, zpsp, [-44.0, 0.0, 44.0], seed + 3, rng, out=-1)
    _psp_face(m, 18.0, -8.0, zpsp, [-38.0, 6.0, 50.0], seed + 4, rng, lean=1.5, out=1)
    _psp_uv(m)
    m.add(_bag_cap(lod, seed + 7, zpsp - 6.0, H - (zpsp - 6.0), length=length, base=46.0, top=38.0))
    m.recompute_normals(angle=50)
    return m


def blast_wall(lod=0, seed=371, H=100.0, length=L_BAY):
    """sandbag-and-timber blast wall: 6x6 posts (y +-21) at four stations, 2x12 planks laid flat-face out on the inside of the posts
    (a crib, both faces), earth fill, a sandbag cap: to 100 or 128"""
    rng = _rng(seed)
    p = geo.frame(seed=seed)
    m = geo.Mesh()
    half = length / 2.0
    zc = 62.0 if H <= 100 else 88.0
    yp = 21.0; yb = yp - 3.6 - 0.95
    m.add(_footing(half - 1.0, -yb + 1.2, yb - 1.2, zc - 2.0, seed, lod, batter=False))
    for s in (-1, 1):
        z = 0.0; k = 0
        while z < zc - 1.0:
            w = 12.0 if z + 12.0 <= zc + 0.5 else zc - z
            L_ = length + rng.uniform(2, 6)
            pl = geo.plank(L_, w - 0.4, 1.9, mat='wood', r=0.3, seg=1, div=(8, 1, 1), warp=0.6, seed=seed * 100 + (s > 0) * 40 + k,
                           R=geo.rot('x', 90), t=(rng.uniform(-2, 2), s * yb, z + w / 2))
            m.add(pl)
            z += w; k += 1
    for k, x in enumerate(np.linspace(-half + 8.0, half - 8.0, 4)):
        for s in (-1, 1):
            m.add(MG.box(x - 3.6, s * yp - 3.6, -20.0, x + 3.6, s * yp + 3.6, zc + 4.0 + rng.uniform(-1, 1), 'timber',
                         geo.frame(seed=seed + 300 + k * 2 + (s > 0)), r=0.5))
        if lod == 0:                     # a wire tie round each post pair under the cap
            m.add(_ring((x, 0.0, zc - 3.0), (0, 1, 0), (0, 0, 1), yp + 4.0, 1.2, 0.3, 'iron', p, n=12))
    m.add(_bag_cap(lod, seed + 7, zc - 2.0, H - (zc - 2.0), length=length, base=50.0, top=40.0))
    m.recompute_normals(angle=50)
    return m


def revet_hulls(length=L_BAY, H=100.0, y0=-25.0, y1=26.0):
    half = length / 2.0
    return [MG.pts_box(-half, y0, -8.0, half, y1, H - 2.0)]


# ---------------------------------------------------------------- CT: concertina (from trenchwarfare-cs2 p_wire.py, MIT)
def picket(x, y, h=54, seed=0, lod=0, lean=(0, 0)):
    """US screw picket (corkscrew foot, eyes up the shank)"""
    rng = _rng(seed)
    m = geo.Mesh()
    n = 8 if lod == 0 else 2
    zs = np.linspace(-4, h, n + 1)
    bend = rng.uniform(-1.5, 1.5)
    pts = np.stack([x + lean[0] * zs / 60 + bend * (zs / h) ** 2, y + lean[1] * zs / 60, zs], 1)
    m.add(geo.tube(pts, 0.55, sides=6 if lod == 0 else 4, mat='iron', part=geo.frame(seed=seed)))
    if lod == 0:
        for zh in (14, 30, 46, h - 1):
            if zh > h: continue
            th = np.linspace(0, 2 * np.pi, 13)
            c = np.array([x + lean[0] * zh / 60 + bend * (zh / h) ** 2, y + lean[1] * zh / 60 + 1.6, zh])
            ring = c + np.stack([np.cos(th) * 0.2, np.sin(th) * 1.4 - 0.2, np.cos(th) * 1.0], 1)
            m.add(geo.tube(ring, 0.3, sides=4, mat='iron', part=geo.frame(seed=seed + 1), caps=False))
        th = np.linspace(0, 4 * np.pi, 24)                            # the screw at the foot
        m.add(geo.tube(np.stack([x + np.cos(th) * 1.6, y + np.sin(th) * 1.6, np.linspace(-1.5, 4.0, 24)], 1), 0.35, sides=4, mat='iron',
                       part=geo.frame(seed=seed + 2), caps=True))
    return m


def strand(a, b, sag=2.0, seed=0, lod=0, barbs=True, wob=0.8):
    rng = _rng(seed)
    a = np.asarray(a, float); b = np.asarray(b, float)
    L = np.linalg.norm(b - a)
    n = max(4, int(L / (2.0 if lod == 0 else 8.0)))
    t = np.linspace(0, 1, n + 1)
    pts = a[None] + (b - a)[None] * t[:, None]
    pts[:, 2] -= sag * 4 * t * (1 - t)
    w = fbm(t * 3 + seed % 1000, seed % 1000, 0.3, 2, seed=seed % 50)[:, None] * wob
    side = np.cross(b - a, [0, 0, 1.0]); side /= np.linalg.norm(side) + 1e-9
    pts += side[None] * w * np.sin(t * np.pi)[:, None] + np.array([0, 0, 1.0]) * 0.4 * w * np.sin(t * np.pi)[:, None]
    m = geo.Mesh()
    if lod == 0:
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
        fine = np.linspace(0, s[-1], max(8, int(s[-1] / 0.85)) + 1)
        P = np.stack([np.interp(fine, s, pts[:, k]) for k in range(3)], 1)
        T, N, B = geo.path_frames(P)
        for ph in (0, np.pi):                                          # two twisted wires
            ang = fine * 2 * np.pi / 1.6 + ph
            q = P + (np.cos(ang)[:, None] * N + np.sin(ang)[:, None] * B) * 0.11
            m.add(geo.tube(q, 0.085, sides=3, mat='wire', part=geo.frame(seed=seed), caps=False))
        if barbs:
            k = 2.0
            while k < s[-1] - 1:
                i = min(np.searchsorted(fine, k), len(P) - 1); c = P[i]; tt = T[i]
                r1 = np.cross(tt, [0, 0, 1.0]); r1 /= np.linalg.norm(r1) + 1e-9; r2 = np.cross(tt, r1)
                rot = rng.uniform(0, np.pi)
                for d in ((np.cos(rot) * r1 + np.sin(rot) * r2), (-np.sin(rot) * r1 + np.cos(rot) * r2)):
                    m.add(geo.tube([c - d * 0.75 + tt * 0.15, c + d * 0.75 - tt * 0.15], [0.06, 0.03], sides=3, mat='wire', part=geo.frame(seed=seed), caps=False))
                k += 5.5 + rng.uniform(-0.5, 0.5)
    else:
        m.add(geo.tube(pts, 0.2, sides=3, mat='wire', part=geo.frame(seed=seed), caps=False))
    return m


def coil(lod=0, seed=0, length=L_BAY, R=18.0, pickets=True, y=0.0, z=0.0):
    """one concertina coil along x (loops every ~6.5 u, slightly irregular), resting on z, centred on y"""
    rng = _rng(seed)
    loops = int(length / 6.5)
    nper = 28 if lod == 0 else 8
    n = loops * nper
    t = np.linspace(0, 1, n + 1)
    ang = t * loops * 2 * np.pi
    x = -length / 2 + t * length + 2.0 * np.sin(ang)
    rr = R * (1 + 0.08 * fbm(t * 9 + seed % 100, 0, 0, 2, seed=3)) * (1 + 0.1 * np.sin(ang * 0.5 + seed))
    yy = y + rr * np.cos(ang); zz = z + R + rr * np.sin(ang) * 0.92 - 1
    pts = np.stack([x, yy, zz], 1)
    m = geo.Mesh()
    segs = np.array_split(np.arange(len(pts)), max(1, loops // 3))
    for k, idx in enumerate(segs):
        idx = np.arange(max(idx[0] - 1, 0), idx[-1] + 1)
        m.add(geo.tube(pts[idx], 0.13 if lod == 0 else 0.22, sides=3, mat='wire', part=geo.frame(seed=seed + k), caps=False))
    if lod == 0:
        T, N, B = geo.path_frames(pts)
        for i in range(3, len(pts), 9):
            c = pts[i]; tt = T[i]
            r1 = np.cross(tt, [0, 0, 1.0]); r1 /= np.linalg.norm(r1) + 1e-9
            m.add(geo.tube([c - r1 * 0.7, c + r1 * 0.7], [0.06, 0.03], sides=3, mat='wire', part=geo.frame(seed=seed), caps=False))
        # the coil's binding wires (clips joining neighbouring loops), every ~4 loops along the top and the bottom
        for xs in np.arange(-length / 2 + 10, length / 2 - 6, 26.0):
            for zc in (z + 2.0, z + 2 * R - 3.0):
                m.add(geo.tube([(xs - 3.0, y + rng.uniform(-2, 2), zc), (xs + 3.0, y + rng.uniform(-2, 2), zc + rng.uniform(-0.5, 0.5))], 0.12,
                               sides=3, mat='wire', part=geo.frame(seed=seed + 77), caps=True))
    if pickets:
        for k, xx in enumerate((-length / 3, length / 3)):
            m.add(picket(xx + rng.uniform(-4, 4), y - R - 2, 2 * R + 6, seed=seed + 50 + k, lod=lod))
    return m


def concertina_triple(lod=0, seed=381, length=L_BAY):
    """triple standard concertina: two base coils (y -19 / +19), the third on top (z 30), long screw pickets at y -40 / +40 every
    64 u with a top (z 50) and a low (z 20) barbed strand along each picket line, ties from the pickets to the top coil"""
    rng = _rng(seed)
    m = geo.Mesh()
    R = 18.0
    m.add(coil(lod, seed + 1, length, R, pickets=False, y=-19.0))
    m.add(coil(lod, seed + 2, length, R, pickets=False, y=19.0))
    m.add(coil(lod, seed + 3, length, R * 0.96, pickets=False, y=0.0, z=29.0))
    for s in (-1, 1):
        xs = [-length / 4 + rng.uniform(-4, 4) + (8.0 if s > 0 else 0.0), length / 4 + rng.uniform(-4, 4) + (8.0 if s > 0 else 0.0)]
        hs = [60 + rng.uniform(-3, 3), 60 + rng.uniform(-3, 3)]
        for k, (x, h) in enumerate(zip(xs, hs)):
            m.add(picket(x, s * 40.0, h, seed=seed * 10 + (s > 0) * 5 + k, lod=lod, lean=(rng.uniform(-3, 3), s * rng.uniform(0, 4))))
        for j, z in enumerate((20.0, 50.0)):
            pts = [(-length / 2, s * 40.0, z), (xs[0], s * 40.0 + 1.4, z + rng.uniform(-1, 1)), (xs[1], s * 40.0 + 1.4, z + rng.uniform(-1, 1)), (length / 2, s * 40.0, z)]
            for a, b in zip(pts[:-1], pts[1:]):
                m.add(strand(a, b, sag=rng.uniform(1.0, 2.5), seed=seed * 100 + j * 7 + int(a[0] + 200) + (s > 0) * 1000, lod=lod))
        for k, x in enumerate(xs):                                   # tie: picket top to the top coil
            m.add(strand((x, s * 40.0, hs[k] - 6), (x + rng.uniform(-6, 6), s * 8.0, 62.0), sag=1.0, seed=seed * 300 + k + (s > 0) * 50, lod=lod, barbs=False))
    return m


# ---------------------------------------------------------------- specs
def _sh():
    import p_base
    sh = dict(p_base._sh())
    sh.update({'bark': M.jungle_bark, 'bamboo': M.bamboo, 'rope': M.rope, 'earth': M.earth, 'iron': M.rust,
               'wire': S.wire, 'stone': lambda c: M.concrete(c, tone=S._c(0.46, 0.33, 0.25), damage=0.8),
               'timber': M.wood_dark, 'od_dark': lambda c: S.painted_steel(c, S._c(0.20, 0.22, 0.15), chip=0.5, mud_top=12.0),
               'burlap': S.burlap, 'spill': M.earth, 'endgrain': _endgrain})
    return sh


def _bags_stock():
    """the cap's bag materials, as p_sandbag_mv.spec() picks them (the converted sheets when they are in the output)"""
    import p_sandbag_mv as SB
    out = os.environ.get('MV_OUT', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out', 'addon'))
    ext = os.path.isfile(os.path.join(out, SB.EXT_TAN)) and os.path.isfile(os.path.join(out, SB.EXT_GREEN))
    tones = ['sandbag_tan', 'sandbag_tan', 'sandbag_green', 'sandbag_dark'] if SB.V17_ON['TONES'] else ['sandbag_tan', 'sandbag_tan', 'sandbag_green']
    return {'burlap': tones if ext else stock.HES, 'spill': 'mud_fine'}


# ---------------------------------------------------------------- tiling materials of our own (stock keys + generators)
HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT_ADDON = os.path.normpath(os.path.join(HERE, '..', 'out', 'addon'))
EARTH_VMAT = 'materials/models/%s/tile/pr_earth.vmat' % stock.PREFIX
EARTH_TEX = {'color': 'materials/mv/ground/mv_mud_color.png', 'normal': 'materials/mv/ground/mv_mud_normal.png',
             'rough': 'materials/mv/ground/mv_mud_roughness.png', 'ao': 'materials/mv/ground/mv_mud_ambientocclusion.png'}
BAMBOO_OLD_VMAT = 'materials/models/%s/tile/pr_bamboo_old.vmat' % stock.PREFIX


def _need(outdir, rels):
    """the textures a generated vmat names: there already, or copied from the project's addon (a staged build into another folder)"""
    import shutil
    for r in rels:
        d = os.path.join(outdir, r)
        if not os.path.isfile(d) and os.path.isfile(os.path.join(PROJECT_ADDON, r)):
            os.makedirs(os.path.dirname(d), exist_ok=True); shutil.copy2(os.path.join(PROJECT_ADDON, r), d)


def _gen_earth(outdir):
    """the berms, fills and mounds on the terrain's own mud (tools/mv_ground.py's mv_mud textures, the base layer of the valley's
    mud-grass blend), so an earthwork reads as the ground it was dug from. csgo_complex, box-projected 128 u per tile"""
    _need(outdir, EARTH_TEX.values())
    import modelio
    modelio.write_vmat(outdir, EARTH_VMAT, dict(EARTH_TEX), comment='mg_monsoon pr_earth: the terrain mud on earthworks (p_perim, AI-generated)')


def _gen_bamboo_old(outdir):
    """mv_bamboo aged for a palisade that has stood a monsoon: the colour desaturated 45 %, darkened toward grey-brown; the normal,
    roughness and AO are mv_bamboo's own"""
    from PIL import Image
    import modelio
    mv = stock.STOCK['mv_bamboo']['vmat']
    if not os.path.isfile(os.path.join(outdir, mv)) and mv in stock.GENERATORS: stock.GENERATORS[mv](outdir)
    rel = os.path.dirname(mv)
    src = os.path.join(outdir, rel, 'mv_bamboo_color.png')
    a = np.asarray(Image.open(src).convert('RGB'), np.float32) / 255.0
    g = a.mean(-1, keepdims=True)
    a = (a * 0.55 + g * 0.45) * np.array([0.86, 0.84, 0.80], np.float32) + np.array([0.02, 0.018, 0.012], np.float32)
    dst = os.path.join(outdir, rel, 'pr_bamboo_old_color.png')
    Image.fromarray(modelio.to8(a)).save(dst, optimize=True)
    tex = {'color': rel + '/pr_bamboo_old_color.png', 'normal': rel + '/mv_bamboo_normal.png', 'rough': rel + '/mv_bamboo_rough.png',
           'ao': rel + '/mv_bamboo_ao.png'}
    modelio.write_vmat(outdir, BAMBOO_OLD_VMAT, tex, comment='mg_monsoon pr_bamboo_old: weathered mv_bamboo (p_perim, AI-generated)')


stock.STOCK.setdefault('pr_earth', dict(vmat=EARTH_VMAT, mode='box', S=256.0))   # review fix: the terrain's GROUND_UV (mv_terrain: 256 u a repeat), was 128 (2x denser than the ground it meets)
stock.GENERATORS.setdefault(EARTH_VMAT, _gen_earth)
stock.STOCK.setdefault('pr_bamboo_old', dict(vmat=BAMBOO_OLD_VMAT, mode='cyl', S=32.0))
stock.GENERATORS.setdefault(BAMBOO_OLD_VMAT, _gen_bamboo_old)


def _endgrain(ctx):
    """axe- or saw-cut log end: growth rings round the cut's centre (the part origin), radial checks, grey weathering toward the rim,
    a dark bark rim"""
    from noise import smoothstep
    L = ctx.L
    r = np.linalg.norm(L, axis=1)
    ang = np.arctan2(L[:, 1], L[:, 0])
    n = fbm(L[:, 0] * 0.4, L[:, 1] * 0.4, L[:, 2] * 0.4, 3, seed=611)
    rings = np.sin(r * 2.4 + 1.6 * n) * 0.5 + 0.5
    check = smoothstep(0.86, 0.97, np.abs(np.sin(ang * 3.0 + 2.0 * n)))  * smoothstep(0.6, 2.5, r)
    sap = S._c(0.66, 0.55, 0.38); heart = S._c(0.50, 0.37, 0.24); grey = S._c(0.48, 0.46, 0.41)
    rr = np.clip(r / 5.0, 0, 1)
    col = S.mix(heart, sap, smoothstep(0.3, 0.8, rr)[:, None])
    col = col * (0.88 + 0.14 * rings[:, None])
    col = S.mix(col, grey, (0.35 + 0.25 * n.clip(-1, 1))[:, None] * 0.6)
    col = col * (1 - 0.6 * check[:, None])
    h = 0.15 * rings - 0.5 * check
    return dict(color=np.clip(col, 0, 1), rough=np.clip(0.82 + 0.1 * check, 0, 1), height=h)


T_STOCK = {'bamboo': ['pr_bamboo_old', 'pr_bamboo_old', 'mv_bamboo'], 'bark': 'bark', 'rope': 'rope', 'earth': 'pr_earth'}   # stone, end grain: baked
CT_STOCK = {'psp': 'mv_psp', 'wood': ['boards_warm', 'boards_dark', 'boards_dark'], 'timber': 'boards_dark_box', 'earth': 'pr_earth'}


def _two(fn, size=1024, hulls=None, thr=30.0, surface='default', metal=False, stock_map=None, bags=False, **kw):
    a = fn(lod=0, **kw); b = fn(lod=1, **kw)
    smap = dict(stock_map or {})
    if bags: smap.update(_bags_stock())
    lo, hi = a.bounds()
    return dict(lods=[a, b], lod_thresholds=[0.0, thr], size=size, decal_size=512, ground=0.0, surface=surface, metal=metal, shaders=_sh(),
                decal_imgs={}, stock=smap, hulls=hulls if hulls is not None else [MG.pts_box(lo[0], lo[1], lo[2], hi[0], hi[1], hi[2])])


def specs():
    T, C = T_STOCK, CT_STOCK
    return {
        # T camp
        'berm_t': lambda: _two(berm, 2048, hulls=berm_hulls(), surface='dirt', stock_map=T),
        'berm_t_64': lambda: _two(berm, 1024, hulls=berm_hulls(64.0), surface='dirt', stock_map=T, seed=302, length=64.0),
        'palisade_t': lambda: _two(palisade, 1024, hulls=palisade_hulls(L_BAY, 90.0), surface='wood', stock_map=T),
        'palisade_t_64': lambda: _two(palisade, 1024, hulls=palisade_hulls(64.0, 90.0), surface='wood', stock_map=T, seed=312, length=64.0),
        'palisade_t_130': lambda: _two(palisade, 1024, hulls=palisade_hulls(L_BAY, 130.0), surface='wood', stock_map=T, seed=313, H=130.0),
        'palisade_t_130_64': lambda: _two(palisade, 1024, hulls=palisade_hulls(64.0, 130.0), surface='wood', stock_map=T, seed=314, length=64.0, H=130.0),
        'palisade_t_170': lambda: _two(palisade, 1024, hulls=palisade_hulls(L_BAY, 170.0), surface='wood', stock_map=T, seed=315, H=170.0),
        'palisade_t_bastion': lambda: _two(bastion, 1024, hulls=bastion_hulls(), surface='wood', stock_map=T),
        'fire_step_t': lambda: _two(fire_step, 1024, hulls=fire_step_hulls(), surface='wood', stock_map=T),
        'log_traverse': lambda: _two(log_traverse, 1024, hulls=traverse_hulls(L_BAY, 130.0), surface='wood', stock_map=T),
        'log_traverse_64': lambda: _two(log_traverse, 1024, hulls=traverse_hulls(64.0, 130.0), surface='wood', stock_map=T, seed=342, length=64.0),
        'log_traverse_96': lambda: _two(log_traverse, 1024, hulls=traverse_hulls(L_BAY, 96.0), surface='wood', stock_map=T, seed=343, H=96.0),
        # CT firebase
        'drum_revet': lambda: _two(drum_revet, 1024, hulls=revet_hulls(L_BAY, 100.0, -26.0, 30.0), surface='metal', metal=True, stock_map=C, bags=True),
        'drum_revet_tall': lambda: _two(drum_revet, 1024, hulls=revet_hulls(L_BAY, 128.0, -26.0, 30.0), surface='metal', metal=True, stock_map=C, bags=True, seed=352, tiers=2),
        'psp_revet': lambda: _two(psp_revet, 1024, hulls=revet_hulls(L_BAY, 100.0, -23.0, 23.0), surface='metal', metal=True, stock_map=C, bags=True),
        'psp_revet_tall': lambda: _two(psp_revet, 1024, hulls=revet_hulls(L_BAY, 128.0, -23.0, 23.0), surface='metal', metal=True, stock_map=C, bags=True, seed=362, H=128.0),
        'blast_wall': lambda: _two(blast_wall, 1024, hulls=revet_hulls(L_BAY, 100.0, -25.0, 25.0), surface='sand', metal=True, stock_map=C, bags=True),
        'blast_wall_tall': lambda: _two(blast_wall, 1024, hulls=revet_hulls(L_BAY, 128.0, -25.0, 25.0), surface='sand', metal=True, stock_map=C, bags=True, seed=372, H=128.0),
        'concertina_coil': lambda: _two(lambda lod=0: coil(lod, 391), 512, hulls=[], surface='metal', metal=True),
        'concertina_triple': lambda: _two(concertina_triple, 1024, hulls=[], surface='metal', metal=True),
    }
