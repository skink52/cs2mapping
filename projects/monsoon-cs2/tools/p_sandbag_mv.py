"""mg_monsoon sandbag walls (playtest 1, finding 14): whole-height wall segments that interlock end to end.

What the old walls did wrong (p3): each prop was 3-4 courses 19 u high, and a wall was 2-4 of them stacked and laid in a row, each
piece standing on the ground at its own centre. Bags were flat pillows (thin edges), courses were loose rows with gaps, the stacks
floated where the ground fell away, and the burlap was a flat tinted cloth.

Here one prop is the full height of the wall over 80 u of its length:
- bags are filled-bag shapes (a superellipsoid: flat contact faces, rounded edges), a choked and tied neck at one end, a folded flap
  at the other, fuller in the middle, a little random in size, lumpy;
- courses alternate headers (across the wall, tied ends turned in) and stretchers (two or three rows along it), English bond: every
  joint is covered by the bag above;
- each bag settles on the bags under it (a height field of the course below: its underside follows the grooves, its top sags with
  them), so nothing floats and nothing has gaps under it;
- the outer face is battered (it leans in: base 30 u thick, top 21), the inner face nearly plumb;
- two buried footing courses below z 0, so the segment can stand on uneven ground;
- bags are laid on a global running bond along the wall: a segment holds exactly the bags whose centres fall in its 80 u, so two
  segments placed end to end interlock (the half-bag teeth of one fill the other) with no straight joint and no gap;
- arcs (gun pits r 232, the quad .50 ring r 118) are bent from the same layout, the inner side toward the arc centre (+y);
- material: the converted GMod sandbag's bag-unwrap textures (2048 px, four bags per sheet: seams, the tie, dirt), tan and green,
  one bag of the sheet per bag (stock mode 'uv'); without the conversions the stock hessian cloth.

Round 6 (V17, 22 Dec 2026; MV_SANDBAG_V17=0 turns all of it off, MV_SANDBAG_<TONES|JITTER|SAG|SPLIT|ENDS>=0 one part):
- TONES: a third tone, weathered dark tan (the tan sheet under a 0.70 tint, a generated vmat), with tan and green;
- JITTER: each bag +-6 % in length, width and height (it was about +-4 %), on its own random stream, so every other draw (position,
  turn, sheet quad, tone) is the one it was;
- SAG: the top course slumps: each bag's dome settles 0.35-0.7 u, and the course dips a little along the wall (a 40 u wave, so two
  segments still meet);
- SPLIT: 1 in 30 top-course bags is split: it sags flat (1.8 u more) and a heap of spilled earth (mud_fine) sits in its split;
- ENDS: header-wise end bags: specs sandbag_w_<h>_e0 / _e1 / _e2 square the -x / +x / both ends of a straight segment (the toothed
  half bags trimmed, the end closed by bags laid across the wall). Built only when named: nothing places them yet (a placement patch
  for mv_places.bag_line is in the round-6 J7 report). An end variant has its own hull (its own bags, V17 ENDS alone): the plain
  wall's hull stood 3-9 u proud of a squared -x end (invisible collision) and left squared +x end bags up to 12 u outside it (cover
  with no collision; J7 review, 22 Dec 2026).
Collision is unchanged for the placed classes: spec()'s hull points come from the round-5 wall (V17 off, cut as LOD0 is), and the
visual changes stay inside the round-5 bounds (props.json, which the placement and check_play read) to within 1 u.

Origin: the middle of the segment's centre line at ground level (z 0). Local +x along the wall, +y inward (the friendly side), the
battered face toward -y. Bounds about x -50..50, y -15..15, z -10..height.
"""
import os, re
import numpy as np
import geo
import stock
from noise import fbm

EXT_TAN = 'materials/models/mv/ext/sandbag_cover/sandbag_tan.vmat'
EXT_GREEN = 'materials/models/mv/ext/sandbag_cover/sandbag_green.vmat'
stock.STOCK.setdefault('sandbag_tan', dict(vmat=EXT_TAN, mode='uv'))
stock.STOCK.setdefault('sandbag_green', dict(vmat=EXT_GREEN, mode='uv'))
SEG = 80.0                       # segment length: a multiple of both pitches
PITCH_H, PITCH_S = 10.0, 20.0    # header / stretcher spacing along the wall (bags 11 / 21 long: they press into each other)
FOOT = -10.0                     # the footing courses start here (buried)
HEIGHTS = {'h1': 27.0, 'h2': 38.0, 'h3': 57.0, 'h4': 76.0}
ARCS = (118.0, 232.0)
V17 = os.environ.get('MV_SANDBAG_V17', '1') != '0'
V17_ON = {k: V17 and os.environ.get('MV_SANDBAG_' + k, '1') != '0' for k in ('TONES', 'JITTER', 'SAG', 'SPLIT', 'ENDS')}
SIZE_J = 0.06                    # V17 jitter: +- this fraction of a bag's length, width and height
SPLIT_RATE = 1.0 / 30.0          # V17: top-course bags that are split
DARK_VMAT = 'materials/models/mv/sandbag/sandbag_dark.vmat'
DARK_TINT = (0.70, 0.64, 0.55)


def _write_dark(outdir):
    """V17 third tone: the converted tan sheet's own textures under a darker, browner tint (old bags, wet and muddy)"""
    src = os.path.join(outdir, EXT_TAN)
    d = os.path.join(outdir, os.path.dirname(DARK_VMAT)); os.makedirs(d, exist_ok=True)
    txt = open(src).read() if os.path.isfile(src) else ''
    lines = ['// sandbag_dark: mg_monsoon round 6 (V17), the converted sandbag_tan sheet darkened', 'Layer0', '{',
             '\tshader "csgo_complex.vfx"', '\tF_SPECULAR 1']
    for k in ('TextureColor', 'TextureNormal', 'TextureRoughness'):
        mm = re.search(r'%s\s+"([^"]+)"' % k, txt)
        if mm: lines.append('\t%s "%s"' % (k, mm.group(1)))
    lines += ['\tg_vColorTint "[%.3f %.3f %.3f 0.000000]"' % DARK_TINT, '\tg_flModelTintAmount "1.000"', '\tg_flMetalness "0.100"', '}']
    open(os.path.join(outdir, DARK_VMAT), 'w', newline='\n').write('\n'.join(lines) + '\n')


stock.STOCK.setdefault('sandbag_dark', dict(vmat=DARK_VMAT, mode='uv'))
stock.GENERATORS.setdefault(DARK_VMAT, _write_dark)


def _sp(t, e):
    return np.sign(t) * np.abs(t) ** e


def bag(L=21.0, Wd=11.2, H=6.0, seed=0, lod=0, quad=0):
    """one filled bag, long axis x (tied end +x), centred; T = its uv on one bag of the 2 x 2 bag-unwrap sheet (image convention)"""
    rng = np.random.RandomState(seed)
    nu, nv = (8, 10) if lod == 0 else (5, 6)
    E, O = np.meshgrid(np.linspace(-np.pi / 2, np.pi / 2, nu + 1), np.linspace(-np.pi, np.pi, nv + 1), indexing='ij')
    e1, e2 = 0.34, 0.55
    a1, a2, a3 = L / 2, Wd / 2, H / 2
    # the poles exactly on the axis: cos(+-pi/2) is ~6e-17, which the 0.34 power spreads into a ring ~1e-5 u wide, so the pole fans
    # had a float area above build_prop's zero-area cut but collapsed when the SMD rounds to 1e-4 (prop_lint: ~860 degenerate tris
    # per wall). At exactly 0 they are dropped as zero-area.
    cE = np.cos(E); cE[np.abs(cE) < 1e-9] = 0.0
    x = a1 * _sp(np.sin(E), e1); y = a2 * _sp(cE, e1) * _sp(np.cos(O), e2); z = a3 * _sp(cE, e1) * _sp(np.sin(O), e2)
    xn = x / a1
    # uv from the undeformed footprint: across the width -> u, along the length -> v with the tie at the top of the bag image
    U = 0.5 + 0.44 * y / a2; V = 0.07 + 0.86 * (0.5 - 0.5 * xn)
    qx, qy = quad % 2, quad // 2
    # tied end: choked into a neck that ends in a short gathered tail; folded end: a thinner flap; fuller in the middle
    t = np.clip((xn - 0.62) / 0.38, 0, 1)
    y *= 1 - 0.62 * t ** 1.4; z *= 1 - 0.66 * t ** 1.4; x += 2.2 * t ** 3
    f = np.clip((-xn - 0.78) / 0.22, 0, 1)
    z *= 1 - 0.22 * f
    z *= 1 - 0.10 * xn ** 4
    z = np.where(z < 0, z * 0.82, z)                 # the underside is flatter than the top
    P = np.stack([x, y, z], -1)
    n = fbm(P[..., 0] * 0.21 + seed * 0.37, P[..., 1] * 0.21, P[..., 2] * 0.21, 3, seed=seed % 89)
    rad = np.stack([x / a1, y / a2, z / a3], -1); rad /= np.linalg.norm(rad, axis=-1, keepdims=True) + 1e-9
    P = P + rad * (n * 0.45 * (1 - t ** 2))[..., None]
    # flip: geo.surface winds du x dv, and on this (latitude E, longitude O) grid du x dv points INTO the bag (at the top, d/dE ~ +x
    # and d/dO ~ -y: x cross -y = -z). Unflipped, every bag was wound inside-out and recompute_normals followed the winding, so the
    # walls drew their back faces (overhaul 2, playtest finding 8: dark, hollow-looking bags). tools/mv_mesh_audit.py catches this.
    m = geo.surface(P, 'burlap', geo.frame(seed=seed, tone=rng.rand()), flip=True)
    m.T = np.stack([(qx + U.ravel()) / 2.0, (qy + V.ravel()) / 2.0], 1)
    return m, (a1, a2, a3)


def _top_profile(xl, yl, a1, a2, a3):
    """half thickness of the bag over its footprint (the superellipsoid's top) at bag-local (xl, yl); 0 outside"""
    e1, e2 = 0.34, 0.55
    r = 1 - np.abs(np.clip(xl / a1, -1, 1)) ** (2 / e1)
    q = np.clip(r, 0, 1) ** (e1 / e2) - np.abs(np.clip(yl / a2, -1, 1)) ** (2 / e2)
    return np.where((r > 0) & (q > 0), a3 * np.clip(q, 0, 1) ** (e2 / 2), 0.0)


VOX = 0.35                       # hidden-face cull: voxel size (u)
DILATE = int(os.environ.get('MV_SANDBAG_DILATE', '3'))   # voxels of outside air grown into the cracks
GROUND_Z = -1.0                  # mv_places puts a segment's base 1 u under the lowest ground it covers: below this nothing looks in


def _signed_volume(m):
    a, b, c = m.V[m.F[:, 0]], m.V[m.F[:, 1]], m.V[m.F[:, 2]]
    return float(np.einsum('ij,ij->i', a, np.cross(b, c)).sum() / 6.0)


def cull_hidden(m, res=VOX):
    """perf track (overhaul 2 point 11, 16 Dec 2026): drop the faces no eye outside the wall can see. Most of a wall's 100+ bags are
    pressed against their neighbours: their undersides, the faces between two bags of a course and the core of the wall are never
    seen. The bag surfaces are rasterised into a voxel grid (res u); every empty voxel joined to the grid's sides above GROUND_Z is
    outside air (scipy.ndimage.label); a face is kept when any of its sample points, pushed 0.6 / 1.1 u along the face normal, lands in
    outside air. Conservative: a crack wider than a voxel counts as outside, so faces seen through it stay; the segment's own open ends
    stay (a wall ends somewhere). Faces are dropped, never moved: what is left is exactly the old surface."""
    from scipy import ndimage
    V, F = m.V, m.F
    lo = V.min(0) - 3.0; hi = V.max(0) + 3.0
    shape = tuple(np.ceil((hi - lo) / res).astype(int) + 1)
    solid = np.zeros(shape, bool)
    A, B, C = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    edge = np.maximum(np.linalg.norm(B - A, axis=1), np.maximum(np.linalg.norm(C - B, axis=1), np.linalg.norm(A - C, axis=1)))
    for n in np.unique(np.clip(np.ceil(edge / (res * 0.5)).astype(int), 1, 64)):
        k = np.nonzero(np.clip(np.ceil(edge / (res * 0.5)).astype(int), 1, 64) == n)[0]
        u, v = np.meshgrid(np.arange(n + 1), np.arange(n + 1), indexing='ij'); ok = (u + v) <= n
        u = u[ok] / n; v = v[ok] / n
        P = A[k, None] + (B[k] - A[k])[:, None] * u[None, :, None] + (C[k] - A[k])[:, None] * v[None, :, None]
        I = np.floor((P.reshape(-1, 3) - lo) / res).astype(int)
        solid[I[:, 0], I[:, 1], I[:, 2]] = True
    gz0 = int(np.floor((GROUND_Z - lo[2]) / res))
    air = ~solid; air[:, :, :max(gz0, 0)] = False                  # under the ground: no eye there
    lab, _ = ndimage.label(air)
    sides = np.unique(np.concatenate([lab[0].ravel(), lab[-1].ravel(), lab[:, 0].ravel(), lab[:, -1].ravel(), lab[:, :, -1].ravel()]))
    outside = np.isin(lab, sides[sides > 0])
    if DILATE: outside = ndimage.binary_dilation(outside, iterations=DILATE)   # faces seen through a crack narrower than a voxel stay
    Nf = np.cross(B - A, C - A); Nf /= np.linalg.norm(Nf, axis=1, keepdims=True) + 1e-12
    keep = np.zeros(len(F), bool)
    for w in ((1 / 3, 1 / 3), (0.8, 0.1), (0.1, 0.8), (0.1, 0.1), (0.45, 0.45), (0.45, 0.1), (0.1, 0.45)):
        P = A + (B - A) * w[0] + (C - A) * w[1]
        for d in (0.4, 0.8, 1.4):
            I = np.floor((P + Nf * d - lo) / res).astype(int)
            I = np.clip(I, 0, np.array(shape) - 1)
            keep |= outside[I[:, 0], I[:, 1], I[:, 2]]
    m.F = m.F[keep]; m.FC = m.FC[keep]; m.FP = m.FP[keep]
    return int((~keep).sum())


def _heap(L=9.0, Wd=7.0, H=2.6, seed=0, lod=0):
    """V17 split bag: the earth spilled into its split, a low lumpy mound (long axis x), centred on its middle (half of it is sunk
    into the bag)"""
    nu, nv = (6, 8) if lod == 0 else (4, 5)
    E, O = np.meshgrid(np.linspace(-np.pi / 2, np.pi / 2, nu + 1), np.linspace(-np.pi, np.pi, nv + 1), indexing='ij')
    e1, e2 = 0.7, 0.8
    cE = np.cos(E); cE[np.abs(cE) < 1e-9] = 0.0
    x = L / 2 * _sp(np.sin(E), e1); y = Wd / 2 * _sp(cE, e1) * _sp(np.cos(O), e2); z = H / 2 * _sp(cE, e1) * _sp(np.sin(O), e2)
    n = fbm(x * 0.45 + seed * 0.31, y * 0.45, z * 0.45, 2, seed=seed % 89)
    z = np.where(z > 0, z * (0.75 + 0.5 * np.clip(n + 0.5, 0, 1)), z)
    x = x * (1 + 0.12 * n); y = y * (1 + 0.12 * n)
    m = geo.surface(np.stack([x, y, z], -1), 'spill', geo.frame(seed=seed + 4409), flip=True)   # the bag's grid: flip winds it outward
    return m


def wall(height=38.0, length=SEG, radius=None, base=30.0, top=21.0, seed=1, lod=0, cull=True, v17=None, ends=()):
    """the segment mesh and its points for the collision hull. v17: None = the module's switches (V17_ON), False = the round-5 wall
    exactly (spec() takes its hull points from it), or a dict like V17_ON. ends (straight segments, V17 ENDS): the sides (-1 = -x,
    +1 = +x) closed by header-wise end bags instead of the half-bag teeth that interlock with the next segment"""
    on = dict.fromkeys(V17_ON, False) if v17 is False else (dict(V17_ON) if v17 is None else dict(v17))
    ends = tuple(ends) if (on.get('ENDS') and not radius) else ()
    rng = np.random.RandomState(seed)
    res = 1.0
    gs = np.arange(-length / 2 - 26.0, length / 2 + 26.0 + res, res); gy = np.arange(-base / 2 - 16.0, base / 2 + 16.0 + res, res)
    Hf = np.full((len(gs), len(gy)), FOOT)
    core = (np.abs(gs)[:, None] < length / 2 - 12) & (np.abs(gy)[None, :] < top / 2 - 3)
    m = geo.Mesh(); k = 0; nbag = 0
    heaps = []; m.v17 = dict(split=0, sag=0, ends=0)
    def support(H, S, Y):
        i = np.clip((S - gs[0]) / res, 0, len(gs) - 1.001); j = np.clip((Y - gy[0]) / res, 0, len(gy) - 1.001)
        i0 = i.astype(int); j0 = j.astype(int); fi = i - i0; fj = j - j0
        return (H[i0, j0] * (1 - fi) * (1 - fj) + H[i0 + 1, j0] * fi * (1 - fj) + H[i0, j0 + 1] * (1 - fi) * fj + H[i0 + 1, j0 + 1] * fi * fj)
    while True:
        zc = float(np.median(Hf[core]))
        if zc >= height - 2.5 or k > 30: break
        frac = float(np.clip((zc - FOOT) / (height - FOOT), 0, 1))
        yf = -base / 2 + (base - top) * 0.8 * frac               # the battered outer face
        yb = base / 2 - (base - top) * 0.2 * frac                # the inner face, nearly plumb
        Hs = Hf.copy()
        for _ in range(1):                                       # the bags below as one soft surface
            Hs[1:-1, 1:-1] = (Hs[1:-1, 1:-1] * 2 + Hs[:-2, 1:-1] + Hs[2:, 1:-1] + Hs[1:-1, :-2] + Hs[1:-1, 2:]) / 6.0
        Hn = Hf.copy()
        rows = []
        squash = 1.0 - 0.10 * (1 - frac)                         # lower bags carry the wall: a little flatter
        if k % 2 == 0:                                           # header course: across the wall, tied ends inward
            rows.append(('h', yf + 10.6, (k // 2) % 2 * PITCH_H / 2))
            if yb - yf - 21.0 > 7.0: rows.append(('s', yb - 5.6, ((k // 2) % 2) * PITCH_S / 2 + PITCH_S / 4))
        else:                                                    # stretcher course: two or three rows along the wall
            nr = max(2, int(round((yb - yf) / 11.0)))
            for r_, yr in enumerate(np.linspace(yf + 5.6, yb - 5.6, nr)):
                rows.append(('s', yr, ((k // 2) % 2) * PITCH_S / 2 + (r_ % 2) * PITCH_S / 4))
        course = []                                              # this course's bags: added once it is known whether it is the top one
        # V17 ENDS: where end bags overlap the rows they close, the course below has no grooves to nest in, so each course would ride
        # about 1 u higher than the core (an end 12 u proud of an h2 wall): the end bags are laid after the rest of the course and no
        # higher than the highest bag of its middle
        zcap = [None]; zmid = []

        def place(kind, yr, s, turn=0.0):
            sd = seed * 7919 + k * 131 + int(round((s + 1000) * 4)) + int(round(yr * 8))
            r2 = np.random.RandomState(sd % (2 ** 31))
            L_, W_, H_ = 21.0 + r2.uniform(-0.8, 1.0), 11.2 + r2.uniform(-0.4, 0.5), 6.0 * squash + r2.uniform(-0.3, 0.3)
            quad = r2.randint(4)
            # V17: its own stream, so the round-5 draws (above and below) stay what they were
            r3 = np.random.RandomState((sd * 2654435761 + 97) % (2 ** 31))
            jit = r3.uniform(-1.0, 1.0, 3); sagv = r3.uniform(0.35, 0.7); split = r3.rand() < SPLIT_RATE; hx = r3.uniform(-0.3, 0.3)
            b, (a1, a2, a3) = bag(L_, W_, H_, seed=sd % 100000, lod=lod, quad=quad)
            ref = b                                              # the bag the stacking (zr, the next course's heights) is worked from
            if on.get('JITTER'):
                # V17: the drawn bag +-6 %; the stacking still uses the round-5 bag, so every course sits where it did (the courses,
                # the wall height and the hull do not move). A top-course bag is not drawn lower than it was (its slump is SAG's).
                L_, W_, H_ = 21.1 * (1 + SIZE_J * jit[0]), 11.25 * (1 + SIZE_J * jit[1]), 6.0 * squash * (1 + SIZE_J * jit[2])
                b, (b1, b2, b3) = bag(L_, W_, H_, seed=sd % 100000, lod=lod, quad=quad)
            ang = (90.0 if kind == 'h' else 0.0) + r2.uniform(-3.0, 3.0)
            if kind == 'h': ang += 180.0 * (r2.rand() < 0.15)                  # most tied ends face in (+y)
            elif r2.rand() < 0.5: ang += 180.0
            ang += turn
            ca, sa = np.cos(np.radians(ang)), np.sin(np.radians(ang))
            ox, oy = r2.uniform(-0.5, 0.5), r2.uniform(-0.4, 0.4)
            xr, yr_ = ref.V[:, 0], ref.V[:, 1]
            Sr = s + ox + ca * xr - sa * yr_; Yr = yr + oy + sa * xr + ca * yr_
            # the bag rests on the highest support under its middle and sags into the grooves by at most 2.5 u (an end that
            # overhangs the course below bridges, it does not hang down)
            inner = (np.abs(xr) < a1 * 0.7) & (np.abs(yr_) < a2 * 0.7)
            zr = float(np.percentile(support(Hs, Sr[inner], Yr[inner]), 90)) if inner.any() else float(support(Hs, np.array([s]), np.array([yr]))[0])
            if zcap[0] is not None: zr = min(zr, zcap[0])
            elif ends and abs(s) <= length / 2 - 16.0: zmid.append(zr)
            if b is not ref: a1d, a3d = b1, b3
            else: a1d, a3d = a1, a3
            xl, yl, zl = b.V[:, 0], b.V[:, 1], b.V[:, 2]
            S = s + ox + ca * xl - sa * yl; Y = yr + oy + sa * xl + ca * yl
            zs = np.clip(support(Hs, S, Y), zr - 2.5, zr)
            w_ = np.clip((zl + a3d) / (2 * a3d), 0, 1)                   # 0 underside .. 1 top
            base_ = zs * (1 - w_) + (zr + 0.3 * (zs - zr)) * w_            # the underside takes the grooves, the top sags 30 % of it
            b.V = np.stack([S, Y, base_ + np.abs(zl) + zl], 1)
            course.append((b, sd, xl / a1d, yl / (b2 if b is not ref else a2), w_, s, ang, sagv, split, hx * a1d, max(0.0, 2 * (a3 - a3d))))
            # its top into the next course's height field
            i0 = max(0, int((s - 14 - gs[0]) / res)); i1 = min(len(gs), int((s + 14 - gs[0]) / res) + 1)
            j0 = max(0, int((yr - 14 - gy[0]) / res)); j1 = min(len(gy), int((yr + 14 - gy[0]) / res) + 1)
            GS, GY = np.meshgrid(gs[i0:i1], gy[j0:j1], indexing='ij')
            dx, dy = GS - s, GY - yr
            xl_, yl_ = ca * dx + sa * dy, -sa * dx + ca * dy
            th = _top_profile(xl_, yl_, a1, a2, a3 * 0.91)
            top_ = zr + 0.3 * (np.clip(support(Hs, GS, GY), zr - 2.5, zr) - zr) + 2.0 * th
            Hn[i0:i1, j0:j1] = np.where(th > 0, np.maximum(Hn[i0:i1, j0:j1], top_), Hn[i0:i1, j0:j1])

        faces = {e: [] for e in ends}; late = []
        for kind, yr, off in rows:
            pitch = PITCH_H if kind == 'h' else PITCH_S
            s0 = -length / 2 + off
            ss = [s for s in np.arange(s0 - pitch * 2, length / 2 + 1e-6, pitch) if -length / 2 <= s < length / 2]
            if ends:                                             # V17 ENDS: the long teeth that belong to the next segment go
                hs = 10.5 if kind == 's' else 5.6
                ss = [s for s in ss if all(e * s + hs <= length / 2 + 7.0 for e in ends)]
                for e in ends: faces[e].append(max([e * s + hs for s in ss], default=length / 2 - 20.0))
                late += [(kind, yr, s) for s in ss if abs(s) > length / 2 - 16.0]
                ss = [s for s in ss if abs(s) <= length / 2 - 16.0]
            for s in ss: place(kind, yr, s)
        if ends:
            zcap[0] = (max(zmid) + 0.2) if zmid else None; zmid.clear()
            for q in late: place(*q)
        for e in ends:                                           # ... and a bag laid across the wall closes the end (one per row of it)
            if min(faces[e]) >= length / 2 + 1.0: continue
            ys = [yf + 10.6] + ([yb - 10.6] if yb - yf > 24.0 else [])
            c = min(min(faces[e]) + 4.6, length / 2 + 1.5)       # its outer face no further out than the plain segment's teeth
            for i_, y_ in enumerate(ys): place('h', y_, e * c, turn=180.0 * i_)   # the inner one's tie turned into the wall
            m.v17['ends'] += len(ys)
        top_course = float(np.median(Hn[core])) >= height - 2.5 or k + 1 > 30
        for b, sd, xn, yn, w_, s, ang, sagv, split, hxa, dh in course:
            pend = None
            if top_course and (on.get('SAG') or on.get('SPLIT')):
                fx = np.clip(1 - xn ** 2, 0, 1); dz = -dh * w_            # a top bag drawn smaller than its slot keeps its slot's top
                if on.get('SAG'):                                # V17: the top course slumps, and dips gently along the wall
                    dz += sagv * w_ ** 1.5 * fx ** 0.7 * (1 - 0.4 * np.clip(yn, -1, 1) ** 2)
                    dz += 0.22 * (0.5 + 0.5 * np.cos(2 * np.pi * s / 40.0)) * w_
                    m.v17['sag'] += 1
                if on.get('SPLIT') and split:                   # V17: a split bag: flatter, with its earth heaped in the split
                    dz += 1.8 * w_ ** 1.2 * fx ** 0.5 * np.clip(1 - yn ** 2, 0, 1) ** 0.3
                    ca, sa = np.cos(np.radians(ang)), np.sin(np.radians(ang))
                    cx = s + ca * hxa; cy_ = float(b.V[:, 1].mean()) + sa * hxa
                    near = np.hypot(b.V[:, 0] - cx, b.V[:, 1] - cy_) < 2.5
                    pend = (_heap(9.0 + (sd % 7) * 0.3, 7.0, 2.6, seed=sd % 100000, lod=lod), ang, cx, cy_, near); m.v17['split'] += 1
                b.V[:, 2] -= dz
            b.recompute_normals(angle=75)
            # the overhaul 2 winding fix, kept true here: a culled wall is open, so mv_mesh_audit can no longer judge it by volume
            assert _signed_volume(b) > 0, 'sandbag bag wound inside-out (seed %d)' % sd
            if pend is not None:                                 # the heap sits in the split: 0.4 u proud of the sunk top
                hm, ang_, cx, cy_, near = pend
                zt = float(b.V[near, 2].max()) if near.any() else float(b.V[:, 2].max())
                ca, sa = np.cos(np.radians(ang_)), np.sin(np.radians(ang_))
                hm.V = np.stack([cx + ca * hm.V[:, 0] - sa * hm.V[:, 1], cy_ + sa * hm.V[:, 0] + ca * hm.V[:, 1], zt - 0.9 + hm.V[:, 2]], 1)
                hm.recompute_normals(angle=80)
                heaps.append(hm)
            m.add(b); nbag += 1
        Hf = Hn; k += 1
    for hm in heaps:                                         # after every bag: the bags' part numbers (their tones) stay
        assert _signed_volume(hm) > 0, 'sandbag spill heap wound inside-out'
        m.add(hm)
    # faces wholly 3 u under the segment's base are never seen (the placement puts the base 1 u under the lowest ground it covers)
    keep = m.V[m.F][:, :, 2].max(1) > -3.0
    m.F = m.F[keep]; m.FC = m.FC[keep]; m.FP = m.FP[keep]
    m.culled = cull_hidden(m) if cull else 0                  # drops faces only: m.V (spec()'s hull points) keeps every bag
    # overhaul 6 W1 fix pass (open faces): the cull above treats everything under GROUND_Z as solid and the clip drops what is wholly
    # under -3 u, so the bottom of a segment is open (the bags' undersides and the cut footing). On flat ground nothing sees it; where a
    # segment sits on a crest edge (the karst gun pits) or the ground falls away beside it, an eye below looked up into the wall (check_world
    # 11: sandbag_a232_h1 x3, sandbag_w_h3/h4 x4). A closed burlap slab under the footprint, top at -2.5 u (inside the footing bags),
    # seals it. Faces only: m.V's first len(V) rows (spec()'s hull points) are unchanged, the slab's vertices come after them, and after
    # the arc bend they are clamped (x, y) into the bags' own drawn extent, so the model's bounds (props.json, which the placement and
    # check_play 6 read) stay what they were: a full-footprint rectangle bent round r 118 stuck its outer corners 4 u past the bags.
    used = np.unique(m.F.ravel()); U = m.V[used]; U = U[U[:, 2] < 0.0]
    nv0 = len(m.V)
    if len(U):
        (sx0, sy0), (sx1, sy1) = U[:, :2].min(0) + 0.5, U[:, :2].max(0) - 0.5
        slab = geo.rbox(sx1 - sx0, sy1 - sy0, 1.5, r=0.1, seg=1, mat='burlap', part=geo.frame(seed=seed + 977), div=(max(2, int((sx1 - sx0) / 10)), 1, 1),
                        center=((sx0 + sx1) / 2, (sy0 + sy1) / 2, -3.25))
        m.add(slab)
    if radius:
        r = float(radius)
        S, Y = m.V[:, 0].copy(), m.V[:, 1].copy(); ph = S / r
        m.V[:, 0] = (r - Y) * np.sin(ph); m.V[:, 1] = r - (r - Y) * np.cos(ph)
        c, s_ = np.cos(ph), np.sin(ph)
        Nx, Ny = m.N[:, 0].copy(), m.N[:, 1].copy()
        m.N[:, 0] = c * Nx - s_ * Ny; m.N[:, 1] = s_ * Nx + c * Ny
    if len(m.V) > nv0:
        ub = np.unique(m.F.ravel()); ub = ub[ub < nv0]; B = m.V[ub]
        m.V[nv0:, :2] = np.clip(m.V[nv0:, :2], B[:, :2].min(0), B[:, :2].max(0))
    return m, nbag, k


def spec(height='h2', radius=None, seed=1, length=SEG, ends=()):
    out = os.environ.get('MV_OUT', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out', 'addon'))
    ht = HEIGHTS[height] if isinstance(height, str) else float(height)
    cull = os.environ.get('MV_SANDBAG_CULL', '1') != '0'          # 0: the uncut wall (before / after renders)
    m0, nb, nc = wall(ht, length, radius, seed=seed, lod=0, cull=cull, ends=ends)
    m1, _, _ = wall(ht, length, radius, seed=seed, lod=1, ends=ends)
    ext = os.path.isfile(os.path.join(out, EXT_TAN)) and os.path.isfile(os.path.join(out, EXT_GREEN))
    tones = ['sandbag_tan', 'sandbag_tan', 'sandbag_green', 'sandbag_dark'] if V17_ON['TONES'] else ['sandbag_tan', 'sandbag_tan', 'sandbag_green']
    smap = {'burlap': tones if ext else stock.HES, 'spill': 'mud_fine'}
    # collision: the convex hull of the bags (a straight segment is a battered prism; an arc fills its few units of sagitta). Round 6
    # (V17): always from the round-5 wall (V17 off, toothed ends, cut as m0 is: the sealing slab is clamped to the drawn faces, so
    # an uncut wall's slab corners differ), so the hull is the one it was for every placed class. An end variant (ends) takes its
    # hull from its own bags (V17 ENDS alone, no jitter, sag or split): the plain hull does not fit a squared end (J7 review)
    if ends and V17_ON['ENDS']: V = wall(ht, length, radius, seed=seed, lod=0, cull=cull, v17=dict(dict.fromkeys(V17_ON, False), ENDS=True), ends=ends)[0].V
    else: V = m0.V if not V17 else wall(ht, length, radius, seed=seed, lod=0, cull=cull, v17=False)[0].V
    pts = V[np.unique(np.concatenate([np.argsort(V[:, k])[:40] for k in range(3)] + [np.argsort(-V[:, k])[:40] for k in range(3)] +
                                     [np.argsort(V[:, 0] * a + V[:, 1] * b + V[:, 2] * c)[:30] for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)] +
                                     [np.argsort(-(V[:, 0] * a + V[:, 1] * b + V[:, 2] * c))[:30] for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)]))]
    print('sandbag wall %s r %s ends %s: %d bags, %d courses, %d tris, V17 %s' % (height, radius, tuple(ends), nb, nc, len(m0.F), m0.v17))
    return dict(lods=[m0, m1], lod_thresholds=[0.0, 25.0], size=1024, ground=0.0, surface='sand', stock=smap, shaders={'burlap': None, 'spill': None},
                hulls=[pts])


def specs():
    """the wall classes mv_places.bag_line / bag_arc use"""
    sp = {}
    for h in HEIGHTS:
        sp['sandbag_w_' + h] = (lambda h=h: spec(h, None, seed=11 + list(HEIGHTS).index(h)))
    for r in ARCS:
        for h in ('h1', 'h2'):
            sp['sandbag_a%d_%s' % (int(r), h)] = (lambda r=r, h=h: spec(h, r, seed=31 + int(r) + list(HEIGHTS).index(h)))
    if V17_ON['ENDS']:           # V17: the wall ends (-x, +x, both); same seed as the plain segment, own hull (squared end)
        for h in HEIGHTS:
            for tag, e in (('e0', (-1,)), ('e1', (1,)), ('e2', (-1, 1))):
                sp['sandbag_w_%s_%s' % (h, tag)] = (lambda h=h, e=e: spec(h, None, seed=11 + list(HEIGHTS).index(h), ends=e))
    return sp
