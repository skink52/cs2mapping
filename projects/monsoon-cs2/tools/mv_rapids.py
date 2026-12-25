"""mg_monsoon: the rapid above the waterfall (fix round after skink52's live test of 23 Dec 2026: "the waterfall looks great from the
moment it starts falling, but theres no real rapid/whitewater/anything BEFORE it falls off the edge, so it looks odd").

usage: python tools/mv_rapids.py check              unit checks of the geometry, the scroll and the masks (and the materials when written)
       python tools/mv_rapids.py materials <addon>  only this module's materials (mv_waterfall.py materials writes them too)

Second live test, 24 Dec 2026 ("the scrolling texture is placed once on a large section, but there is a further west section where it appears
to have been placed again"; "the blend between the scrolling waterfall texture and the creek body is still quite dramatic"; "the two splashing
bits at the top ... too violent"): the rapid now grows out of the still river over 1,400 u instead of starting at the gate. What lay west of the rapid
and could read as a second copy (found in the generator, not seen in CS2), all gone now:
  - the river's own foam (mv_waterfall.river_fx) laid two more scrolling streaks on the reach x -7100 .. -5660: it leaves the upper river alone now;
  - the quick water was one material against another (four times the speed, another ripple size) on a straight line by the gate, and its foam paint
    began at 10 % on a second line, the lip's first. It comes in WATER_STEPS now: one speed and one ripple size all the way (the ripples run on across the joins), their
    height, sharpness, colour and foam growing a little from piece to piece;
  - the feed's mask tiled end to end (still water beside the brink), so filtering could mix the two at the west end: an empty repeat lies between now;
  - the two foam systems (mv_falls_fx 'rapid') are gone; the wakes are in the froth's own picture.

What it adds between the upper river (x -6900) and the lip (x -5484), all non-solid, unlit, without shadows or lightmap:
- feed    six ribbons, one behind each tongue of the fall (mv_waterfall.TONGUES), in the tongue's own picture. Each ends on the tongue's
          first row over the brink with the same vertices and the same V, and scrolls at the same rate, so one streak runs down the river,
          over the edge and down the fall without a break. V is stretched toward the lip: the water speeds up from FEED_V0 u/s in the
          still reach to the tongue's 207 u/s at the brink, most of it in the last 400 u, and its streaks grow longer, whiter and denser as it does.
- froth   one sheet of broken foam over the whole channel (additive): packed at the foot of the gate's piers and round the rocks, drawn out
          in wakes behind them, a line along both banks, and white over the brink itself.
- both follow the same standing waves (a bump in front of each obstacle, haystacks behind it, 0-6 u high).
- rocks   wet river rocks where a river leaves them: at the noses of the gate's piers and against the banks (rapid_rocks); the lip's teeth are
          part of the bedrock (tools/mv_falls_rock.TEETH).
- water   the lip's water and the reach under the gate in mv_river_rapid.vmat: our river water with quicker, sharper ripples running
          downstream, and Valve's own lit foam (g_flFoamMax 1), painted per vertex (blend paint, green) on the lip.

How the fade works: csgo_unlitgeneric with F_TWOTEXTURE. Read from Valve's compiled shader (Source 2 Viewer, 23 Dec 2026): the pixel is
texture 1 x texture 2 x tint, colour and alpha both; both textures use the mesh's one UV set, texture 1 through g_vTexCoord* (the scroll),
texture 2 through g_vTex2Coord* (it stands still). So texture 2 is a map of where the white water is, drawn over the whole sheet, and texture
1 runs through it. (Valve's de_aztec cascade is built the same way.) That is why each ribbon has its own whole-number U offset and starts
at V 0..1: every point of the rapid has its own place in the mask.

MV_RAPIDS=0: the lip as before. Nothing here is compiled or seen in CS2. AI-generated (Claude) for skink52, 23 Dec 2026.
"""
import os, sys, math
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import layout as L

ON = os.environ.get('MV_RAPIDS', '1') != '0'
MATDIR = 'materials/mv/water'
FEED_MAT = MATDIR + '/mv_fall_feed.vmat'
FROTH_MAT = MATDIR + '/mv_fall_froth.vmat'
WATER_MAT = MATDIR + '/mv_river_rapid.vmat'
X0 = -6900.0                 # the first station (the masks are 0 there)
WATER_STEPS = 7              # the river's water turns into the rapid's in this many steps between X0 and WATER_X1 (mv_terrain.build_water)
WATER_X1 = -5640.0
WATER_PIECE_U = 160.0        # ... in pieces about this long
DZ = dict(feed=2.4, froth=4.2)      # over the water: clear of the river's own foam (shore 1.2, streaks 1.8); every 2nd ribbon FEED_ALT higher, so two
FEED_ALT = 0.6                      # that overlap at their edges are never in one plane (check_world 15)
HW = 206.0                   # half width of the froth sheet upstream of the curbs (inside them: the lip's own half width)
STEP = 20.0                  # row spacing
FEED_V0 = 40.0               # u/s at X0 (at the brink: the tongue's own speed)
FROTH_V = (22.0, 125.0)      # u/s at X0 and at the brink
SPEED_POW = 2.4              # how late the water speeds up: the share of the way to the power of this
FROTH_RATE = 0.62            # V / s
FROTH_REP = 176.0            # u across a repeat
FEED_TINT, FROTH_TINT = (0.80, 0.85, 0.83), (0.62, 0.65, 0.64)
FEED_DARK = (0.34, 0.43, 0.40)      # the streaks' colour in the still reach (the river's own), x the tint; white from the lip on
# the ribbons' edges (dy from the lip's centre) at stations upstream of the brink; at the brink itself they are the tongue's
ST_X = (-6900.0, -6500.0, -6200.0, -6010.0, -5904.0, -5800.0, -5696.0, -5620.0, -5550.0)
ST_Y = (
    ((-206, -112), (-198, -130), (-206, -122), (-206, -140), (-202, -156), (-202, -160), (-204, -160), (-204, -156), (-198, -150)),
    ((-150, -50), (-164, -78), (-150, -62), (-164, -88), (-160, -124), (-160, -124), (-162, -122), (-154, -104), (-140, -80)),
    ((-92, 14), (-108, -4), (-86, 14), (-100, 4), (-74, -2), (-74, -2), (-74, -2), (-76, 4), (-66, 14)),
    ((-22, 92), (-36, 66), (-14, 88), (-12, 80), (-8, 58), (-8, 58), (-8, 60), (0, 76), (20, 88)),
    ((52, 158), (40, 146), (62, 160), (66, 154), (106, 152), (106, 152), (106, 154), (98, 150), (102, 144)),
    ((122, 206), (114, 204), (136, 206), (138, 206), (148, 202), (148, 204), (148, 206), (148, 204), (146, 198)),
)
N_COLS = 6                   # as mv_waterfall.tongue_grid
# rocks in the rapid: (x, dy, k of aztec_river_rock_0k, scale, top over the water). x <= -5640 stands upstream of the player clip at the
# lip (x -5660..-5634); the last three lie on the rock slab where a player can walk, low enough to step on (under 18 u over it)
# (24 Dec) in groups, a big one with smaller ones in its lee: what the flood piled against the piers' noses, and two ledges off the banks
ROCKS = (
    (-5944.0, -112.0, 3, 1.9, 22.0), (-5936.0, -70.0, 4, 1.15, 9.0), (-5976.0, -92.0, 1, 1.5, 5.0),
    (-5940.0, 92.0, 5, 1.35, 14.0), (-5962.0, 66.0, 1, 1.4, 5.5),
    (-6120.0, -186.0, 5, 1.7, 21.0), (-6078.0, -166.0, 3, 1.05, 9.0), (-6040.0, -188.0, 1, 1.4, 7.0),
    (-5668.0, 184.0, 3, 1.35, 15.0), (-5664.0, -188.0, 5, 1.1, 12.0),
)


def _wf():
    import mv_waterfall as WF
    return WF


def cy(x):
    """the middle of the water at x: the river's line, the lip's own middle from FALL_X on. Every dy here is measured from it"""
    return L.river_y(np.minimum(np.asarray(x, float), L.FALL_X))


def _ss(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t)


def piers():
    """-> [(x0, x1, dy centre, half width)]: the west water gate's two piers in the stream (mv_khmer.gopura 'water': +-hw/3 from the
    gate's middle, 24 u half width, 8 u inside the body)"""
    lp = _wf().lip(); g = [q for q in L.ring_gates() if q[0] == 'ring_w'][0]; gx, gy = g[1]
    hd = L.RING_T / 2.0 + 64.0 - 8.0
    return [(gx - hd, gx + hd, gy + s * L.WATER_GATE_HW / 3.0 - float(cy(gx)), 24.0) for s in (-1.0, 1.0)]


def rapid_rocks():
    """-> [(model, x, y, z, yaw, scale, 'rapid')] for mv_waterfall.lip_rocks()"""
    if not ON: return []
    WF = _wf(); lp = WF.lip(); rng = np.random.RandomState(2312)
    return [(WF.RR % k, x, float(cy(x)) + dy, lp['z_top'] + top - WF.ROCK_HALF[k][2] * sc, float(rng.uniform(0, 360)), sc, 'rapid') for (x, dy, k, sc, top) in ROCKS]


def obstacles():
    """-> [(x of the downstream end, x of the upstream end, dy, half width, strength)] everything the water breaks on"""
    WF = _wf(); lp = WF.lip(); out = [(x1, x0, dy, hw, 1.0) for (x0, x1, dy, hw) in piers()]
    for (x, dy, k, sc, top) in ROCKS:
        r = 0.80 * max(WF.ROCK_HALF[k][:2]) * sc; out.append((x + r, x - r, dy, r, 0.55 + 0.02 * top))
    import mv_falls_rock as FR
    if FR.ON: out += [(lp['x_edge'] + dx + hl, lp['x_edge'] + dx - hl, dy, hw, 0.45 + 0.02 * th) for (dy, dx, hl, hw, th) in FR.TEETH]
    for (model, x, y, z, yaw, sc, why) in WF.lip_rocks(rapid=False):
        if why != 'lip': continue
        k = int(model[-6]); r = 0.80 * max(WF.ROCK_HALF[k][:2]) * sc; out.append((x + r, x - r, y - lp['y'], r, 0.6))
    return out


def _low():
    """-> [(x, dy, r)] the rocks whose tops are near the sheets' height"""
    WF = _wf(); lp = WF.lip()
    return [(x, y - float(cy(x)), 0.80 * max(WF.ROCK_HALF[int(m[-6])][:2]) * sc) for (m, x, y, z, yaw, sc, why) in WF.lip_rocks()
            if why == 'lip' or (why == 'rapid' and z + WF.ROCK_HALF[int(m[-6])][2] * sc < lp['z_top'] + 9.0)]


def lift_at(yr):
    """the crown of the fall's tongues at dy yr (mv_waterfall.tongue_grid's 'up'): the sheets over the brink rise with it"""
    out = np.zeros(np.shape(yr))
    for t in _wf().TONGUES:
        q = (np.asarray(yr, float) - t[0]) / (t[1] - t[0]); out = np.where((q > 0) & (q < 1), np.maximum(out, t[3] * (1.0 - (2.0 * q - 1.0) ** 2)), out)
    return out


def waves(x, yr):
    """the water's relief (u over the flat surface, never under it)"""
    x = np.asarray(x, float); yr = np.asarray(yr, float); h = np.zeros(np.broadcast(x, yr).shape); xe = _wf().lip()['x_edge']
    for (xd, xu, dy, hw, st) in obstacles():
        lat = np.exp(-((yr - dy) / (0.95 * hw + 6.0)) ** 2)
        h = h + 4.0 * st * np.exp(-((x - (xu - 7.0)) / 11.0) ** 2) * lat                                  # the bow wave
        s = x - xd; wl = 44.0 + 0.10 * np.clip(s, 0, 200)
        h = h + np.where(s > 0, 5.0 * st * np.exp(-np.clip(s, 0, None) / 95.0) * np.clip(np.sin(2 * math.pi * s / wl - 0.6), 0, 1) *
                         np.exp(-((yr - dy) / (0.8 * hw + 10.0 + 0.10 * np.clip(s, 0, None))) ** 2), 0.0)  # haystacks behind it
    h = h * (0.25 + 0.75 * _ss(-6050.0, -5650.0, x)) + 0.9 * _ss(-6500.0, -5650.0, x) * (1.0 + np.sin(x * 0.121 + 1.7 * np.sin(yr * 0.043)) * np.sin(yr * 0.071 + 0.6))
    for (x_, dy, r) in _low():                                       # the sheets lie down round a low rock, or they would drape over it
        h = h * (1.0 - np.exp(-(np.hypot(x - x_, yr - dy) / (1.05 * r)) ** 4))
    return np.clip(h, 0.0, 6.0) * _ss(X0, X0 + 60.0, x) * (1.0 - _ss(xe - 40.0, xe - 16.0, x))


def _rows():
    xe = _wf().lip()['x_edge']; xm = -6150.0; n = int(round((xe - 26.0 - xm) / STEP)); return list(np.linspace(X0, xm, 16)[:-1]) + list(np.linspace(xm, xe - 26.0, n + 1))


def feed_grid(k):
    """-> dict(V (R, C, 3), q, v (R,), u0, u1): ribbon k; its last row is row 1 of the fall's tongue k"""
    WF = _wf(); lp = WF.lip(); g = WF.tongue_grid(k, n_cols=N_COLS); T = g['V'][1]; q = g['q']; xe = lp['x_edge']
    xs = _rows() + [xe - 14.0, xe - 5.0]; R = len(xs)
    sx = np.array(ST_X + (xe - 5.0,)); a = np.array([p[0] for p in ST_Y[k]] + [T[0, 1] - lp['y']], float); b = np.array([p[1] for p in ST_Y[k]] + [T[-1, 1] - lp['y']], float)
    from scipy.interpolate import PchipInterpolator as PI
    A, B = PI(sx, a)(xs), PI(sx, b)(xs)
    V = np.zeros((R, len(q), 3))
    for i, x in enumerate(xs):
        yr = A[i] + (B[i] - A[i]) * q
        V[i, :, 0] = x; V[i, :, 1] = float(cy(x)) + yr
        V[i, :, 2] = lp['z_top'] + DZ['feed'] + FEED_ALT * (k % 2) + waves(x, yr) + lift_at(yr) * float(_ss(xe - 40.0, xe - 14.0, x))
    V[-1] = T                                                       # the tongue's own vertices
    # V runs so that the picture moves at `speed` u/s with the tongues' scroll: dV/ds = rate / speed
    x = np.array(xs); sp = FEED_V0 + (WF.TONGUE_RATE * WF.VLEN - FEED_V0) * np.clip((x - X0) / (xe - X0), 0, 1) ** SPEED_POW
    d = np.diff(x) * WF.TONGUE_RATE * 0.5 * (1.0 / sp[1:] + 1.0 / sp[:-1]); v = np.concatenate([[0.0], np.cumsum(d)])
    end = g['v'][1] + g['vo']; v = v - v[-1] + end; v = v - math.floor(v[0]) + 1.0        # whole repeats: the tongue's picture goes on across the join; the mask's first repeat stays empty
    u0, u1 = WF.atlas_u('tongue', g['pic'])
    # 25 Dec, seen in CS2 (no streaks at all): the map compile moves every uv island by whole numbers until its middle is nearest to 0. The scrolling picture
    # does not mind, the still mask (1/22 a repeat) was then half a river off. So the islands are put there here, and the masks are drawn for that place
    v = v - math.floor((v[0] + v[-1]) / 2.0 + 0.5); n = math.floor((u0 + u1) / 2.0 + 0.5)
    return dict(V=V, q=q, v=v, u0=u0 - n, u1=u1 - n, x=x, a=A, b=B, speed=sp)


def feed_span():
    """how many V repeats the mask covers (all ribbons), an empty one at each end: a texture wraps, and its small mip levels mix its ends"""
    G = [feed_grid(k)['v'] for k in range(len(ST_Y))]; return float(math.ceil(max(g[-1] for g in G) - min(g[0] for g in G) + 1e-6)) + 2.0


def feed_mesh():
    WF = _wf(); out = []
    for k in range(len(ST_Y)):
        g = feed_grid(k); out.append((g['V'], g['u0'] + (g['u1'] - g['u0']) * g['q'], g['v'], FEED_MAT))
    return WF._ribbon_faces(out)


def froth_grid(cols=16):
    """-> dict(V, U, v, x): the foam sheet from X0 over the brink to the slab's corner"""
    WF = _wf(); lp = WF.lip(); xe = lp['x_edge']; prof, T = WF.profile(9)
    xs = _rows() + [xe - 14.0, xe - 5.0, prof[2, 0], prof[3, 0], prof[4, 0]]; q = np.linspace(-1.0, 1.0, cols + 1)
    V = np.zeros((len(xs), cols + 1, 3)); hw_l = lp['open_hw'] + 3.0
    for i, x in enumerate(xs):
        hw = HW + (hw_l - HW) * float(_ss(-5660.0, -5630.0, x)); yr = hw * q
        up = lift_at(yr)
        if x < xe - 10.0: z = lp['z_top'] + DZ['froth'] + waves(x, yr) + up * float(_ss(xe - 40.0, xe - 14.0, x))
        else:                                                        # over the brink: 0.8 u over the strands, which lie highest there
            j = {xe - 5.0: 1}.get(x, None) or int(np.argmin(np.abs(prof[:, 0] - x)))
            z = prof[j, 1] + WF.ROLL_V2['strand'] + 0.8 + (up if j in (1, 2) else 0.0)
        V[i, :, 0] = x + (4.0 if i == len(xs) - 1 else 0.0); V[i, :, 1] = float(cy(x)) + yr; V[i, :, 2] = z
    x = np.array(xs); s = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(x), np.diff(V[:, cols // 2, 2])))])
    sp = FROTH_V[0] + (FROTH_V[1] - FROTH_V[0]) * np.clip((x - X0) / (xe - X0), 0, 1) ** SPEED_POW
    v = np.concatenate([[0.0], np.cumsum(np.diff(s) * FROTH_RATE * 0.5 * (1.0 / sp[1:] + 1.0 / sp[:-1]))])
    U = (V[:, :, 1] - cy(x)[:, None] + HW) / FROTH_REP; nu = math.floor((U.min() + U.max()) / 2.0 + 0.5); nv = math.floor((v[0] + v[-1]) / 2.0 + 0.5)      # (25 Dec) as feed_grid
    return dict(V=V, U=U - nu, v=v - nv, x=x, speed=sp, nu=nu, nv=nv)


def froth_mesh():
    g = froth_grid(); V = g['V']; R, C = V.shape[:2]; faces, uvs = [], []
    for i in range(R - 1):
        for j in range(C - 1):
            faces.append([i * C + j, (i + 1) * C + j, (i + 1) * C + j + 1, i * C + j + 1])
            uvs.append([(g['U'][i, j], g['v'][i]), (g['U'][i + 1, j], g['v'][i + 1]), (g['U'][i + 1, j + 1], g['v'][i + 1]), (g['U'][i, j + 1], g['v'][i])])
    return V.reshape(-1, 3).copy(), faces, [FROTH_MAT] * len(faces), uvs


# ---------------------------------------------------------------- where the white water is
def _noise(x, yr, seed, sx, sy):
    """smooth noise over the plan (-1..1), longer along the flow"""
    rng = np.random.RandomState(seed); s = np.zeros(np.broadcast(x, yr).shape); w = 0.0
    for o in range(4):
        for _ in range(3):
            a = rng.uniform(-0.7, 0.7); f = 2.0 ** o
            s = s + 0.6 ** o * np.sin(2 * math.pi * f * (x * math.cos(a) / sx + yr * math.sin(a) / sx) + rng.uniform(0, 6.3)) * np.sin(2 * math.pi * f * (yr * math.cos(a) / sy - x * math.sin(a) / sy) + rng.uniform(0, 6.3))
        w += 0.6 ** o
    return s / (1.2 * w)


def white(x, yr):
    """how much foam lies at (x, dy): 0..1. Used by the froth's mask and the lip water's own foam paint"""
    x = np.asarray(x, float); yr = np.asarray(yr, float); WF = _wf(); lp = WF.lip(); xe = lp['x_edge']; m = np.zeros(np.broadcast(x, yr).shape)
    n1 = _noise(x, yr, 5, 170.0, 62.0); n2 = _noise(x, yr, 6, 70.0, 30.0)
    q = np.clip((x - X0) / (xe - X0), 0, 1); run = 0.014 * _ss(0.10, 0.60, q) + 0.95 * q ** 6.5      # the water gets rougher toward the lip: flecks far up, more and more of them
    m = np.maximum(m, run * np.clip(0.10 + 0.20 * run + 0.62 * n1 + 0.30 * n2, 0, 1)); st_ = 0.18 + 0.82 * _ss(0.58, 0.97, q)      # (slow water breaks softly on what stands in it)
    for (xd, xu, dy, hw, st) in obstacles():
        d = np.hypot(np.maximum(np.maximum(xu + hw - x, x - (xd - hw)), 0.0), np.maximum(np.abs(yr - dy) - (0.0 if xd - xu <= 2 * hw + 1 else hw), 0.0)) - (hw if xd - xu <= 2 * hw + 1 else 0.0)
        ring = np.exp(-(np.clip(d + 3.0, 0, None) / (10.0 + 5.0 * st)) ** 1.6) * (1.0 + 0.30 * n2) * (0.65 + 0.35 * (x < xu + hw))       # packed round its foot, most on the side the water hits
        s = np.clip(x - (xd - 0.4 * hw), 0, None); ln = 90.0 + 95.0 * st; w = 0.85 * hw + 3.0 + 0.13 * s
        arms = np.exp(-((np.abs(yr - dy) - w * 0.72) / (4.0 + 0.055 * s)) ** 2)                          # two shear lines ...
        core = np.exp(-((yr - dy) / (0.72 * w)) ** 2) * np.clip(1.0 - s / (0.62 * ln), 0, 1)             # ... and the boil between them
        wake = (x > xd - 0.4 * hw) * np.clip(1.0 - s / ln, 0, 1) ** 0.8 * np.maximum(arms * (0.85 + 0.35 * n2), core * (0.80 + 0.55 * n2))
        m = np.maximum(m, np.clip(st * 1.15, 0, 1) * st_ * np.maximum(ring, wake))
    edge = HW + (lp['open_hw'] - HW) * _ss(-5660.0, -5630.0, x) - np.abs(yr)
    m = np.maximum(m, (0.10 * _ss(-6850.0, -6400.0, x) + 0.90 * _ss(-6200.0, -5660.0, x)) * np.exp(-np.clip(edge, 0, None) / (7.0 + 3.0 * np.clip(n1, -1, 1))) * (0.70 + 0.4 * n2))           # along the banks and the curbs
    m = np.maximum(m, np.clip(1.0 + 0.55 * n2 + 0.35 * n1, 0, 1.2) * 0.74 * _ss(xe - 210.0 - 60.0 * n1, xe - 8.0, x) ** 1.6)      # the last metres before the brink, coming on slowly
    for (x_, dy, r) in _low(): m = m * _ss(0.45 * r, 0.85 * r, np.hypot(x - x_, yr - dy))              # none on top of a low rock
    return np.clip(m, 0, 1)


def _enc(m): return np.clip(m, 0, 1) ** (1.0 / 2.2)       # a colour picture is read as sRGB: what the shader multiplies by is the mask itself


def textures():
    """-> {name: PIL image}: the froth's picture and the two masks"""
    from PIL import Image
    WF = _wf(); out = {}
    # froth: clots and strings of foam drawn out along the flow, breaking up into bubbles at their edges, dark water between; tiles both ways
    H = 1024; T = WF.tile_noise
    big = 0.62 * T(H, H, 62.0, 17.0, 61) + 0.50 * T(H, H, 24.0, 8.5, 62)                            # where the foam is
    fine = 0.50 * T(H, H, 6.5, 2.6, 63) + 0.55 * T(H, H, 2.4, 1.5, 64) + 0.40 * T(H, H, 0.9, 0.8, 67)      # ... and how it breaks
    lace = 1.0 - np.abs(np.clip(0.55 * T(H, H, 26.0, 9.0, 65) + 0.45 * T(H, H, 9.0, 4.0, 66), -2, 2)) / 0.30       # a thin net between the clots
    f = _ss(0.10, 0.95, 0.75 * big + 0.62 * fine + 0.10) * (0.72 + 0.13 * fine) + 0.34 * np.clip(lace, 0, 1) * _ss(-1.1, 0.4, big) * _ss(-1.0, 0.9, fine)
    f = np.clip(f, 0, 1)
    k = _enc(f); out['mv_fall_froth_add'] = Image.fromarray(np.clip(np.stack([k * 243.0, k * 252.0, k * 249.0], 2), 0, 255).astype(np.uint8))
    # the froth's mask over the whole sheet: rows = V, columns = U
    g = froth_grid(); lp = WF.lip(); n = 1024; sp_ = g['v'][-1] - g['v'][0]
    vv = ((np.arange(n) + 0.5) / n + g['nv'] / sp_) % 1.0 * sp_ - g['nv']; x = np.interp(vv, g['v'], g['x'])[:, None]        # (25 Dec) the picture wraps: row 0 is V 0, wherever that is on the river
    yr = (((np.arange(n) + 0.5) / n + g['nu'] * FROTH_REP / (2.0 * HW)) % 1.0 * (2.0 * HW) - HW)[None, :]
    m = white(x, yr); hw = HW + (lp['open_hw'] + 3.0 - HW) * _ss(-5660.0, -5630.0, x)
    m = m * np.clip((hw - np.abs(yr)) / 3.0, 0, 1) * _ss(X0, X0 + 300.0, x) * (1.0 - _ss(lp['x_edge'] - 2.0, g['x'][-1] - 1.0, x))
    out['mv_fall_froth_mask'] = Image.fromarray((_enc(m) * 255).astype(np.uint8)).convert('RGB')
    # the feed's mask, for uv islands lying round 0 (feed_grid): a column is a place across the atlas (U wraps), a row a place along the river (V wraps); ribbons with
    # the same picture share their columns and get the mean of their masks
    n = 2048; N = feed_span(); W_, K = 1024, len(ST_Y); M = np.zeros((n, W_)); CR = np.zeros((n, W_)); cnt = np.zeros(W_); vv = (((np.arange(n) + 0.5) / n + 0.5) % 1.0 - 0.5) * N; ss_ = (np.arange(W_) + 0.5) / W_
    for j in range(K):
        g = feed_grid(j); md = (g['u0'] + g['u1']) / 2.0; uu = ss_ - np.floor(ss_ - md + 0.5); c_ = np.nonzero(np.abs(uu - md) <= (g['u1'] - g['u0']) / 2.0 + 1e-9)[0]; q = np.clip((uu[c_] - g['u0']) / (g['u1'] - g['u0']), 0, 1); cnt[c_] += 1
        x = np.interp(vv, g['v'], g['x'])[:, None]; A = np.interp(vv, g['v'], g['a'])[:, None]; B = np.interp(vv, g['v'], g['b'])[:, None]
        yr = A + (B - A) * q[None, :]; xe = lp['x_edge']
        f = np.clip((x - X0) / (xe - 6.0 - X0), 0, 1); s = 0.012 * _ss(0.25, 0.78, f) + 0.94 * f ** 8.5        # next to nothing over the still reach, 0.12 under the gate, 0.35 at its near side, 0.6 60 u before the brink, all of it there
        nz = _noise(x, yr, 40 + j, 260.0, 52.0) * (1.0 - _ss(-5590.0, xe - 12.0, x)); s = np.clip(s * (1.0 + 1.25 * nz), 0, 1)
        CR[:, c_] += np.where(vv[:, None] > g['v'][-1], 1.0, _ss(0.25, 0.985, f) ** 1.5)
        for (xd, xu, dy, hw_, st) in obstacles():                     # no streaks through a rock or straight behind it
            if xd > xe - 30.0: continue
            t = np.clip((x - xu) / max(xd - xu, 1.0), 0, None); s = s * (1.0 - (x > xu - 6.0) * np.exp(-((yr - dy) / (0.9 * hw_ + 2.0)) ** 4) * np.clip(1.6 - 0.5 * t, 0, 1) * (1.0 - _ss(xd + 1.2 * hw_, xd + 3.0 * hw_ + 20.0, x)))
        s = np.where(vv[:, None] < g['v'][0], 0.0, np.where(vv[:, None] > g['v'][-1], 1.0, s)); s = np.where(vv[:, None] > g['v'][-1] + 0.4, 0.0, s); M[:, c_] += s
    M /= np.maximum(cnt, 1); CR /= np.maximum(cnt, 1)
    out['mv_fall_feed_mask'] = Image.fromarray((np.clip(M, 0, 1) * 255).astype(np.uint8))
    dk = np.array(FEED_DARK)[None, None]; out['mv_fall_feed_col'] = Image.fromarray((_enc(dk + (1.0 - dk) * CR[:, :, None]) * 255).astype(np.uint8))
    return out


def _vmat(blend, color, trans, mask_col, mask_tr, tint, rate, su, sv, note):
    return ('// mg_monsoon waterfall (tools/mv_rapids.py, AI-generated): %s\n'
            '// two textures (as Valve\'s de_aztec cascade): the first scrolls, the second stands still and says where the white water is\n'
            'Layer0\n{\n\tshader "csgo_unlitgeneric.vfx"\n\tF_BLEND_MODE %d\n\tF_TWOTEXTURE 1\n\tg_bFogEnabled 1\n'
            '\tTextureColor "%s/%s.png"\n%s\tTexture2Color %s\n%s\tg_vColorTint "[%.3f %.3f %.3f 0.000]"\n'
            '\tg_vTexCoordScale "[1.000 1.000 0.000 0.000]"\n'
            '\tg_vTex2CoordCenter "[0.000 0.000 0.000 0.000]"\n\tg_vTex2CoordOffset "[0.000 0.000 0.000 0.000]"\n\tg_vTex2CoordScale "[%.6f %.6f 0.000 0.000]"\n'
            '\tDynamicParams\n\t{\n\t\tg_vTexCoordOffset "return frac(float2(0.0, %.3f) * time());"\n\t}\n'
            '\tAttributes\n\t{\n\t\tmapbuilder.nonsolid "1"\n\t}\n}\n') % (
                note, blend, MATDIR, color, '\tTextureTranslucency "%s/%s.png"\n' % (MATDIR, trans) if trans else '',
                '"%s/%s.png"' % (MATDIR, mask_col) if mask_col else '"[1.000 1.000 1.000 0.000]"', '\tTexture2Translucency "%s/%s.png"\n' % (MATDIR, mask_tr) if mask_tr else '',
                tint[0], tint[1], tint[2], su, sv, -rate)


def water_step_mat(k): return WATER_MAT if k >= WATER_STEPS else WATER_MAT.replace('.vmat', '_%d.vmat' % k)


def water_vmat(flow, t=1.0):
    """our flowing river water (mv_waterfall.river_vmats' text) -> the rapid's: three wave octaves, sharper and quicker, stretched along
    the flow; Valve's lit foam where the mesh is painted (g_flFoamMin 0, g_flFoamMax 1, as de_aztec's shallow and de_overpass' water)"""
    t_ = os.path.normpath(os.path.join(HERE, '..', '..', '..', 'tools'))
    if t_ not in sys.path: sys.path.append(t_)
    import vmatc
    # the first octave's crests move at 15 x g_flWavesSpeed x sqrt(g_vWaveScale.x) u/s along (-sin d, -cos d) (Valve's shader): 95 u/s here.
    # t: how far along the river this piece is (0 the still reach .. 1 the lip). Speed, scale and octaves are the same in every step: the
    # shader puts a wave at position / scale + speed x time, so only then do the ripples run on over the join between two pieces
    import re
    mix = lambda a, b: a + (b - a) * t
    for k_, v_ in dict(g_flWavesSpeed=2.0, g_flLowFreqWeight=mix(0.17, 0.30), g_flMedFreqWeight=mix(0.17, 0.32), g_flHighFreqWeight=mix(0.0, 0.10), g_flWavesSharpness=mix(0.28, 0.55),
                       g_flWavesNormalStrength=mix(1.1, 2.6), g_flFoamMin=0.0, g_flFoamMax=1.0, g_flFoamScale=150.0, g_flFoamWobble=2.0, g_flWaterFogStrength=mix(4.0, 5.0)).items():
        flow = vmatc.set_param(flow, k_, '"%.6f"' % v_)
    m_ = re.search(r'g_vWaterFogColor "\[([^\]]+)\]"', flow)      # the water turns paler as it takes in air
    if m_:
        c_ = [float(v) for v in m_.group(1).split()]; g_ = max(c_[:3]); flow = vmatc.set_param(flow, 'g_vWaterFogColor', '"[%.6f %.6f %.6f %.6f]"' % (*(min(1.0, mix(v, 0.55 * v + 0.62 * g_)) for v in c_[:3]), c_[3]))
    flow = vmatc.set_param(flow, 'g_nWaveIterations', '3'); flow = vmatc.set_param(flow, 'g_vWaveScale', '"[10.000000 5.000000 0.000000 0.000000]"')
    return '// mg_monsoon (tools/mv_rapids.py, AI-generated): the river turning into the rapid above the fall, step %.2f of 1: the flowing river (below) with quicker, sharper waves and painted foam\n' % t + flow


def materials(outdir, flow_text=None):
    """-> files written. flow_text: mv_river_flow.vmat's text (else read from outdir)"""
    WF = _wf(); d = os.path.join(outdir, MATDIR.replace('/', os.sep)); os.makedirs(d, exist_ok=True); files = []
    for name, im in textures().items(): im.save(os.path.join(d, name + '.png'), optimize=True); files.append('%s/%s.png' % (MATDIR, name))
    g = froth_grid()
    txt = {FEED_MAT: _vmat(1, 'mv_fall_tongue_color', 'mv_fall_tongue_trans', 'mv_fall_feed_col', 'mv_fall_feed_mask', FEED_TINT, WF.TONGUE_RATE, 1.0, 1.0 / feed_span(),
                           'the streaks of the rapid, running into the fall\'s tongues (their picture, their scroll)'),
           FROTH_MAT: _vmat(4, 'mv_fall_froth_add', None, 'mv_fall_froth_mask', None, FROTH_TINT, FROTH_RATE, FROTH_REP / (2.0 * HW), 1.0 / (g['v'][-1] - g['v'][0]),
                            'the foam of the rapid, ADDITIVE')}
    if flow_text is None:
        p = os.path.join(outdir, WF.RIVER_FLOW_MAT.replace('/', os.sep)); flow_text = open(p).read() if os.path.exists(p) else None
    if flow_text: txt.update({water_step_mat(k): water_vmat(flow_text, k / float(WATER_STEPS)) for k in range(WATER_STEPS + 1)})
    for m, t in txt.items(): open(os.path.join(outdir, m.replace('/', os.sep)), 'w', newline='\n').write(t); files.append(m)
    return files


def water_mat(mat_):
    """the lip's water material: ours when it is written (tools/mv_waterfall.py materials) and the river runs in our flowing water"""
    WF = _wf(); return WATER_MAT if ON and mat_ == WF.RIVER_FLOW_MAT and all(os.path.exists(os.path.join(WF.OUT, 'addon', water_step_mat(k).replace('/', os.sep))) for k in range(WATER_STEPS + 1)) else mat_


def water_at(mat_, x):
    """the upper river's water for a piece whose middle lies at x"""
    return mat_ if water_mat(mat_) == mat_ else water_step_mat(int(round(WATER_STEPS * min(1.0, max(0.0, (x - X0) / (WATER_X1 - X0))))))


def _foam_ramp(x): return 0.16 * np.clip((np.asarray(x, float) - (X0 + 250.0)) / (WATER_X1 - X0 - 250.0), 0, 1) ** 2


def river_paint(verts):
    """the same paint on the upper river's own pieces: the foam's slow start, which the lip's water goes on from"""
    v = np.asarray(verts, float); p = np.zeros((len(v), 4)); p[:, 1] = _foam_ramp(v[:, 0]); return p


def water_paint(verts):
    """the lip water's vertex paint: g_flFoamMin..Max go by the second blend channel (roughness by the first, debris by the third)"""
    v = np.asarray(verts, float); lp = _wf().lip(); p = np.zeros((len(v), 4)); w = _ss(L.FALL_X, L.FALL_X + 90.0, v[:, 0])
    p[:, 1] = _foam_ramp(v[:, 0]) * (1.0 - w) + w * np.clip(0.10 + 0.62 * white(v[:, 0], v[:, 1] - cy(v[:, 0])), 0, 0.75); return p


# ---------------------------------------------------------------- build and check
def build(W):
    """called from mv_waterfall.build(): the two meshes -> quads"""
    if not ON: return 0
    import vmesh
    n = 0
    for (v, f, m, uv) in (feed_mesh(), froth_mesh()):
        vmesh.mesh_node(vmesh.polymesh_open(v, f, m, uvs=uv), W.group, bake=False, shadows=False, visexclude=True, physics='none'); n += len(f)
    print('rapid above the fall: %d quads, %d rocks, %.0f u long' % (n, len(ROCKS), _wf().lip()['x_edge'] - X0))
    return n


def check(addon=None):
    """-> (problems, numbers)"""
    if not ON: return [], {}
    WF = _wf(); lp = WF.lip(); prob = []; zt = lp['z_top']
    for nm, (v, f, m, uv) in (('feed', feed_mesh()), ('froth', froth_mesh())):
        n = WF.face_normals(v, f)
        flat = np.array([v[q][:, 0].max() < lp['x_edge'] for q in f])
        if (n[flat, 2] <= 0.7).any(): prob.append('rapid %s: %d faces do not face up' % (nm, int((n[flat, 2] <= 0.7).sum())))
        if (n[~flat, 0] + n[~flat, 2] <= 0.1).any(): prob.append('rapid %s: faces at the brink turned away' % nm)
        up = v[:, 0] < lp['x_edge'] - 10.0; dz = v[up, 2] - zt
        if dz.min() < DZ[nm] - 1e-6 or dz.max() > DZ[nm] + 12.0: prob.append('rapid %s: %.1f..%.1f over the water' % (nm, dz.min(), dz.max()))
        if any(q[1][1] <= q[0][1] for q in uv): prob.append('rapid %s: V does not grow downstream (the water would run upstream)' % nm)
    gap = 0.0; sp = []
    for k in range(len(ST_Y)):
        g = feed_grid(k); t = WF.tongue_grid(k); gap = max(gap, float(np.abs(g['V'][-1] - t['V'][1]).max()), abs((g['v'][-1] - t['v'][1] - t['vo'] + 0.5) % 1.0 - 0.5))
        if abs(g['v'][0] + g['v'][-1]) > 1.0 or abs(g['u0'] + g['u1']) > 1.0: prob.append('feed %d: its uv island is not round 0 (V %.2f..%.2f): the map compile would move it off its mask' % (k, g['v'][0], g['v'][-1]))
        if (g['b'] - g['a'] < 20.0).any(): prob.append('feed %d: narrower than 20 u' % k)
        sp += [(g['speed'][0], g['speed'][-1])]
        if (np.diff(g['speed']) < -1e-6).any(): prob.append('feed %d: slows down toward the lip' % k)
    if gap > 1e-6: prob.append('feed: its last row is not the tongue\'s (%.4f)' % gap)
    # froth over feed over water, and both over the tongues' crowns
    fg = froth_grid(); fz = fg['V']; from scipy.interpolate import RegularGridInterpolator as RG
    def fz_at(x, yr, tab=RG((fg['x'], np.linspace(-1, 1, fz.shape[1])), fz[:, :, 2], bounds_error=False, fill_value=None)):
        hw = HW + (lp['open_hw'] + 3.0 - HW) * float(_ss(-5660.0, -5630.0, x)); return float(tab((x, yr / hw)))
    low = min(fz_at(p[0], p[1] - float(cy(p[0]))) - p[2] for k in range(len(ST_Y)) for p in feed_grid(k)['V'][1:].reshape(-1, 3) if abs(p[1] - float(cy(p[0]))) < 186.0)
    if low < 0.02: prob.append('froth: %.2f u over the feed at its closest' % low)
    out = [float(p[2] - L.height(np.array([p[0]]), np.array([p[1]]))[0]) for p in fz[:, 1:-1].reshape(-1, 3) if p[0] < lp['x_edge'] - 30.0]
    if min(out) < 0.5: prob.append('froth: %d inner vertices in the ground' % sum(1 for q in out if q < 0.5))
    for (model, x, y, z, yaw, sc, why) in rapid_rocks():
        k = int(model[-6]); h = WF.ROCK_HALF[k][2] * sc; r = max(WF.ROCK_HALF[k][:2]) * sc
        for (x0, x1, dy, hw) in piers():
            if x0 - 0.6 * r < x < x1 + 0.6 * r and abs(y - float(cy(x)) - dy) < hw + 0.6 * r: prob.append('rapid rock at (%.0f, %.0f) in a gate pier' % (x, y))
        if x + r > -5634.0 and z + h > lp['z_slab'] + 18.0: prob.append('rapid rock at (%.0f, %.0f): %.0f u over the slab where players walk' % (x, y, z + h - lp['z_slab']))
    nums = dict(quads=(len(feed_mesh()[1]), len(froth_mesh()[1])), speed=tuple(round(v) for v in sp[0]), froth_speed=tuple(round(float(v)) for v in (fg['speed'][0], fg['speed'][-1])),
                feed_repeats=feed_span(), froth_over_feed=round(low, 2), join=round(gap, 6), white_mean_lip=round(float(white(np.linspace(-5600, -5490, 40)[:, None], np.linspace(-185, 185, 60)[None]).mean()), 2))
    addon = addon or os.path.join(WF.OUT, 'addon')
    import re
    WM = [water_step_mat(k) for k in range(WATER_STEPS + 1)]
    for m in [FEED_MAT, FROTH_MAT] + WM:
        p = os.path.join(addon, m.replace('/', os.sep))
        if not os.path.exists(p): prob.append('%s not written yet (python tools/mv_waterfall.py materials)' % m); continue
        t = open(p).read()
        for q in re.findall(r'"(materials/[^"]+\.png)"', t):
            if not os.path.exists(os.path.join(addon, q.replace('/', os.sep))): prob.append('%s names a missing texture %s' % (m, q))
        for k_ in (('F_TWOTEXTURE 1', 'mapbuilder.nonsolid "1"') if m not in WM else ('csgo_water_fancy', 'mapbuilder.water "1"', 'g_flFoamMax "1.000000"', 'g_flWavesSpeed "2.0')):
            if k_ not in t: prob.append('%s: lacks %s' % (m, k_))
        if m not in WM and not re.search(r'float2\(0\.0, -\d', t): prob.append('%s: scroll is not negative V' % m)
    return prob, nums


if __name__ == '__main__':
    a = sys.argv[1:] or ['check']
    if a[0] == 'materials': print('\n'.join(materials(a[1]))); sys.exit(0)
    if a[0] == 'check':
        p, n = check(a[1] if len(a) > 1 else None); print(n); print('\n'.join(p) or 'rapid: OK'); sys.exit(1 if p else 0)
    raise SystemExit(__doc__)
