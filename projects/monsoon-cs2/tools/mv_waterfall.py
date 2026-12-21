"""mg_monsoon waterfall (overhaul 6 track W5, Playtest 7: "the small waterfall doesn't make a waterfall: the texture scrolls the wrong
way, it is only a few units wide, and it doesn't reach from the top water surface to the bottom one. It needs to look nice.").

usage: python tools/mv_waterfall.py materials [--out out/addon]     the fall's materials and textures (from Valve's de_aztec cascade)
       python tools/mv_waterfall.py check [vmap]                     unit checks of the generator's own geometry, UVs, scroll and
                                                                     materials; with a vmap also that the map's lip and pool match
       python tools/mv_waterfall.py measure <vmap>                   the lip edge and the pool, measured from a generated map
       python tools/mv_waterfall.py render <vmap> [--out out/ov6/renders] [--t 0.0] [--tag after]
                                                                     GPU review renders (moderngl) from three angles + a scroll strip

What it builds (mv_places.waterfall() calls build(W) after it has made the lip slab, the lip water, the curbs and the shelf):
- Three sheets from the lip to under the pool, each the full open width of the lip (the curbs' inner faces, 8 u into each curb):
    back  5 u behind the core, darker and denser, slow scroll (it gives the curtain depth and fills the core's thin streaks);
    core  the main sheet;
    veil  7 u in front, a thin mist veil that splays outward over the lower third and scrolls fastest.
  Their profile is a ballistic arc (the water leaves the lip at 110 u/s, CS2 gravity 800 u/s2: about 48 u out at the pool) that
  first rolls over the slab corner, with a slight bow in plan (the middle of the lip throws further) and a small waviness.
  Each sheet is two meshes (front and back faces): players walk on the shelf behind the fall and must see it from there.
- UVs: U across the lip (24.9 u per repeat in the middle, a 34-u edge strip each side whose material fades out toward the edge,
  so the sheet ends in ragged water, not a cut line), V down the fall. V is proportional to the water's flight time, so with the
  material's constant scroll the streaks speed up as they fall (as real water does), at 0.55 / 0.55 / 0.7 of the physical speed.
- Scroll: each material's g_vTexCoordOffset = frac(float2(0, -r) * time()) (Valve's form). The sampled coordinate is uv + offset, so
  a negative V offset moves the picture toward +V, and V runs down the fall: the water moves DOWN. This is the convention of Valve's
  own de_aztec cascade (its V runs down the slope, measured from the S2V glTF export, and its offset is (0, -1.35) * time); check()
  simulates it on the built sheet.
- Materials (materials()): csgo_unlitgeneric, translucent, from the stock de_aztec hr_aztec water cascade texture (decompiled with
  Source2Viewer-CLI), made horizontally seamless; the translucency is derived from its streaks per layer. The stock material itself
  is a single 256-px strip with faded sides (U 0..1 across one stream) and a second texture fading it over one model's length: on a
  392-u lip it would either stretch 14 x across or show gaps between streams, so we keep Valve's picture and scroll and write our
  own UV contract. Attributes mapbuilder.nonsolid (the sheets are world meshes: no collision, as Valve's water materials).
- A foam ring on the pool round the foot of the fall (its own mesh 1.2 u over the water; dev water foam mask, dense at the fall,
  fading out 120 u downstream, 40 u behind), kept on the water (never over the bank).
- Stock particles along the foot: particles/water_fx/waterfall_base.vpcf (foam, ripples, splash blobs, bubbles) every ~80 u, and
  particles/rain_fx/rain_mist.vpcf (a mist cloud, 110-120 u shell) at two points in front of the fall.
- Sound: a point_soundevent at the foot playing mv.amb.waterfall (tools/sounds.py: Valve's looping sounds/ambient/aztec2/swamp_waterfall
  .vsnd, LoopStart 0 in its vsnd_c, on a 3D distance curve).
- Lip: Valve's wet river rocks (de_aztec hr_aztec aztec_river_rock_01..05, material ancient_river_rock_01_wet, closed meshes)
  half-sunk along the lip edge and at both sides of the foot (they also hide the sheet's side edges at the pool).

Level: writes materials into out/addon and meshes / entities into the generated map (through mv_places); renders offscreen.
Nothing here is compiled or seen in game. AI-generated (Claude) for skink52, 20 Dec 2026.
"""
import os, sys, math, json, glob, subprocess
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
OUT = os.path.join(PROJ, 'out')
sys.path.insert(0, HERE)
import layout as L

# ---------------------------------------------------------------- the lip (mv_places.waterfall builds it from these)
CUR = 112.0                 # the lip water runs CUR out from FALL_X; the rock slab under it 4 u further
LIP_START = 2.0             # (pass 1-2) the lip water started square at FALL_X + 2; it now starts on the upper river's end line (lip_water)
CURB_BACK = 37.0            # the curbs start this far upstream of FALL_X (the slab at 30: their upstream faces were coplanar, check_world 15)
CURB_FRONT = 4.0            # ... and end this far past the slab's front (they ended flush with it: 545 u2 coplanar at x -5484, W5 pass 2)
CURB_DROP = 22.0            # ... and reach this far under the lip water (the slab's bottom is at 18: coplanar bottoms)
CURB_Y, CURB_HW = 206.0, 18.0   # the rock curbs along the lip's sides: centre line |dy| and half width
LIP_SHEET_HW = 216.0        # the lip's water sheet half width (under the curbs)
SLAB_OVER = 4.0             # the rock slab under the lip water sticks out this far past the water edge
SLAB_TOP = -2.0             # its top, relative to UPPER_WATER_Z
SHELF = (22.0, 100.0, 10.0)  # the walkway behind the fall: x from FALL_X + 22 to + 100, top WATER_Z + 10

GRAVITY = 800.0             # CS2 sv_gravity
V0 = 110.0                  # the water's speed leaving the lip
EMBED = 8.0                 # the sheets' top corners go this far into the curbs
EDGE_W = 34.0               # the faded edge strip each side
U_CORE = 13                 # whole texture repeats across the middle of the core / back / veil
BOW = 10.0                  # plan bow at the pool (the middle throws further)
POOL_DIP = 18.0             # the sheets end this far under the pool surface (final fix: 6 -> 18; at 6 the sheets' straight bottom edge
                            # showed through the clear pool water as a hard rim in the falls shot)
FOAM_DZ = 1.2               # foam over the pool water (check_world 15 calls 0.5 u a z-fight)

# per layer: x offset from the core (along the fall's outward direction), extra half width, scroll rate (V units / s), the share of
# the physical speed the picture moves at, extra splay at the bottom
LAYERS = {
    'back': dict(off=-5.0, dhw=-2.0, rate=0.85, speed=0.55, splay=0.0, tint=(0.62, 0.68, 0.64), trans=(0.86, 0.70, 1.00)),
    'core': dict(off=0.0, dhw=0.0, rate=1.20, speed=0.55, splay=0.0, tint=(0.80, 0.86, 0.83), trans=(0.70, 0.48, 0.97)),
    'veil': dict(off=7.0, dhw=10.0, rate=1.70, speed=0.70, splay=16.0, tint=(0.88, 0.92, 0.92), trans=(0.20, 0.05, 0.46)),
}
ORDER = ('back', 'core', 'veil')
MATDIR = 'materials/mv/water'
def mat(layer, part=''): return '%s/mv_fall_%s%s.vmat' % (MATDIR, layer, ('_' + part) if part else '')
FOAM_MAT = MATDIR + '/mv_fall_foam.vmat'
FOAM_TINT = (0.78, 0.80, 0.79)   # additive: kept under 1 so the dense band over the pool reads as foam, not a light

PAK = os.path.join(os.environ.get('CS2_ROOT', r'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive'),
                   'game', 'csgo', 'pak01_dir.vpk')
S2V = (sorted(glob.glob('C:/source2/apps/s2v_cli_*/Source2Viewer-CLI.exe')) or [None])[-1]
SRC_CACHE = os.path.join(OUT, 'ov6', 'w5', 'src')
STOCK_TEX = {
    'cascade': 'materials/models/props/de_aztec/hr_aztec/aztec_water/aztec_water_cascades_02.vmat_c',
    'foam': 'materials/dev/water_foam_normal_psd_9e59106f.vtex_c',
}
PARTICLE_FOOT = 'particles/water_fx/waterfall_base.vpcf'
PARTICLE_MIST = 'particles/rain_fx/rain_mist.vpcf'
SOUND_EVENT = 'mv.amb.waterfall'
SOUND_FILE = 'sounds/ambient/aztec2/swamp_waterfall.vsnd'
RR = 'models/props/de_aztec/hr_aztec/aztec_stairs/aztec_river_rock_0%d.vmdl'
# measured LOD0 bounds (tools/mv_open_edges.model_mesh, 20 Dec 2026): centred on the origin
ROCK_HALF = {1: (16.2, 24.5, 10.0), 2: (17.2, 14.0, 25.8), 3: (23.7, 27.2, 30.7), 4: (20.3, 19.2, 29.4), 5: (26.2, 18.3, 38.1)}


def lip():
    """the lip and pool the generator builds (mv_places.waterfall): numbers every part of the fall is fitted to"""
    x = L.FALL_X; y = float(L.river_y(x))
    return dict(x=x, y=y, x_edge=x + CUR, x_slab=x + CUR + SLAB_OVER, z_top=L.UPPER_WATER_Z, z_slab=L.UPPER_WATER_Z + SLAB_TOP,
                z_pool=L.WATER_Z, open_hw=CURB_Y - CURB_HW, sheet_hw=LIP_SHEET_HW, shelf_x=(x + SHELF[0], x + SHELF[1]),
                shelf_z=L.WATER_Z + SHELF[2])


def lip_shapes(P, ME, mat_):
    """-> (slab, [curb, curb]) shapes (create/primitives + meshedit) of the rock lip mv_places.waterfall builds: the slab under the lip
    water (FALL_X - 30 .. its front SLAB_OVER past the water's edge, 18 .. 2 u under the water) and the two noise-deformed side curbs.
    The curbs start 7 u further upstream, end CURB_FRONT past the slab's front and reach 4 u lower, so no face of a curb is coplanar with
    one of the slab (W5 pass 2: check_world 15 found the curbs' ends flush with the slab, 16 coplanar pairs, 6,908 u2)"""
    lp = lip(); x, y, wz = lp['x'], lp['y'], lp['z_top']
    slab = P.box((x - 30.0, y - 222.0, wz - 18.0), (x + CUR + SLAB_OVER, y + 222.0, wz + SLAB_TOP), mat=mat_)
    curbs = [ME.noise(ME.subdivide(P.box((x - CURB_BACK, y + sg * CURB_Y - CURB_HW, wz - CURB_DROP),
                                         (x + CUR + SLAB_OVER + CURB_FRONT, y + sg * CURB_Y + CURB_HW, wz + 12.0), mat=mat_), 1), 2.5, 40.0, 21 + sg)
             for sg in (-1, 1)]
    return slab, curbs


def lip_water_grid(cell=128.0):
    """-> (X, Y) grid of the lip's water sheet: from the upper river's end line (mv_terrain.upper_river_end: the river strip ends on a
    line slanted across the lip, x -5594 at the south curb to -5614 at the north) to the lip edge, LIP_SHEET_HW either side. W5 passes 1-2
    started it square at FALL_X + 2: a hole in the water up to 14 u wide over the north half and 3-4 u of water over water at the south
    curb (check_world 15); squaring the river's end instead carried the river's fitted width over the steep north bank (check_play 6)"""
    import mv_terrain as TER_
    lp = lip(); p0, nr = TER_.upper_river_end()
    ny = max(1, int(round(2 * LIP_SHEET_HW / cell)))
    ys = np.linspace(lp['y'] - LIP_SHEET_HW, lp['y'] + LIP_SHEET_HW, ny + 1)
    x0 = p0[0] + nr[0] * (ys - p0[1]) / nr[1]                 # the end line at each y
    nx = max(1, int(round((lp['x_edge'] - x0.mean()) / cell)))
    t = np.linspace(0.0, 1.0, nx + 1)
    X = x0[None, :] + (lp['x_edge'] - x0[None, :]) * t[:, None]
    Y = np.repeat(ys[None, :], nx + 1, 0)
    return X, Y


def lip_water(group, mat_):
    """the lip's water volume (mv_terrain.water_volume, as rect_sheet makes it) on lip_water_grid()"""
    import vmesh, mv_terrain as TER_
    X, Y = lip_water_grid(); Z = np.full(X.shape, lip()['z_top'])
    verts, faces, mats = vmesh.grid_sheet(X, Y, Z, lambda i, j: mat_)
    TER_.water_volume(verts, faces, lip()['z_top'] - 8.0, mat_, group, pieces=True)
    return len(faces)


def lip_coplanar():
    """-> (pairs, u2): faces of a curb coplanar with (within 0.5 u, facing the same way) and overlapping a face of the slab by 4 u2 or more,
    as check_world 15 counts them"""
    _c = os.path.normpath(os.path.join(HERE, '..', '..', '..', 'create'))
    if _c not in sys.path: sys.path.append(_c)
    import primitives as P, meshedit as ME, mv_placecheck as PC
    slab, curbs = lip_shapes(P, ME, 'materials/x.vmat')
    def tris(sh):
        v = np.asarray(sh[0], float); return np.array([v[[f[0], f[k], f[k + 1]]] for f in sh[1] for k in range(1, len(f) - 1)])
    S_ = tris(slab); n_ = 0; a_ = 0.0
    for cb in curbs:
        for B in tris(cb):
            nb = np.cross(B[1] - B[0], B[2] - B[0]); l = np.linalg.norm(nb)
            if l < 1e-9: continue
            nb = nb / l
            for A in S_:
                na = np.cross(A[1] - A[0], A[2] - A[0]); na = na / np.linalg.norm(na)
                if na @ nb < 0.999 or np.abs((B - A[0]) @ na).max() > PC.ZF_D: continue
                ar = PC.tri_overlap(A, B, na)
                if ar >= PC.ZF_AREA: n_ += 1; a_ += ar
    return n_, round(a_, 1)


# ---------------------------------------------------------------- the profile and the sheets
def _wave(yn, k):
    """small waviness across the lip, periodic-free sum of sines (yn in -1..1)"""
    return 0.55 * math.sin(3.1 * yn * math.pi + 0.7 + k) + 0.30 * math.sin(7.3 * yn * math.pi + 2.1 + 2 * k) + 0.15 * math.sin(13.7 * yn * math.pi + k)


def profile(n_fall=14):
    """the core's centre-line profile: rows (x, z, t) from the roll over the slab to POOL_DIP under the pool. t = flight time (s; the
    roll rows get negative / small times from their path length at V0)."""
    lp = lip(); xe, zt = lp['x_edge'], lp['z_top']
    # the roll: starts 1.2 u under the lip water 14 u back (its start line is under the water surface), rises 0.3 u over it, crosses
    # the water's edge and clears the slab corner (SLAB_OVER out, 2 u under the water) by 1 u
    # (rows over the lip water stay 0.7 u or more off it: check_world 15 calls faces within 0.5 u a z-fight)
    roll = [(xe - 14.0, zt - 1.0), (xe - 5.0, zt + 0.8), (xe + 1.5, zt + 0.7), (xe + SLAB_OVER + 1.5, lp['z_slab'] + 1.2)]
    rows = []; t = 0.0
    seg = [math.hypot(roll[i + 1][0] - roll[i][0], roll[i + 1][1] - roll[i][1]) for i in range(len(roll) - 1)]
    t0 = -sum(seg) / V0
    acc = t0
    for i, (x, z) in enumerate(roll):
        rows.append((x, z, acc))
        if i < len(seg): acc += seg[i] / V0
    x0, z0 = roll[-1]
    vz0 = -45.0                                    # already heading down after the roll
    z_end = lp['z_pool'] - POOL_DIP
    # t at z_end: z0 + vz0 t - g t^2 / 2 = z_end
    a, b, c = -GRAVITY / 2.0, vz0, z0 - z_end
    T = (-b - math.sqrt(b * b - 4 * a * c)) / (2 * a)
    for k in range(1, n_fall + 1):
        s = (k / n_fall) ** 1.35                    # denser near the top, where the arc bends most
        tk = T * s
        rows.append((x0 + V0 * tk, z0 + vz0 * tk - GRAVITY * tk * tk / 2.0, tk))
    return np.array(rows), T


def sheet(layer, n_cols_core=20, n_cols_edge=3, n_fall=14):
    """-> dict(V (R, C, 3) grid, uv (R, C, 2), mats per column strip, ...) for one layer"""
    lp = lip(); P = LAYERS[layer]
    prof, T = profile(n_fall)
    R = len(prof)
    hw_top = lp['open_hw'] + EMBED + P['dhw']
    hw_bot = hw_top + 8.0
    # columns: [edge strip | core | edge strip], parameter q in [0, 1] across, and U per column
    ce = n_cols_edge; cc = n_cols_core
    q_edge = EDGE_W / (2 * hw_top)
    qs = list(np.linspace(0.0, q_edge, ce + 1)) + list(np.linspace(q_edge, 1 - q_edge, cc + 1))[1:] + list(np.linspace(1 - q_edge, 1.0, ce + 1))[1:]
    us = list(np.linspace(0.0, 1.0, ce + 1)) + list(np.linspace(0.0, U_CORE, cc + 1))[1:] + list(np.linspace(0.0, 1.0, ce + 1))[1:]
    part = ['l'] * ce + [''] * cc + ['r'] * ce            # per column strip (between column j and j + 1)
    C = len(qs)
    V = np.zeros((R, C, 3)); UV = np.zeros((R, C, 2))
    k_v = P['rate'] / P['speed']                            # V per second of flight
    for i, (x, z, t) in enumerate(prof):
        f = max(0.0, t) / T                                  # 0 at the lip, 1 at the pool
        hw = hw_top + (hw_bot - hw_top) * f
        for j, q in enumerate(qs):
            yn = 2.0 * q - 1.0
            y = lp['y'] + yn * hw
            ramp = min(1.0, f / 0.22)                            # the layers part over the first fifth of the fall
            dx = BOW * (1.0 - yn * yn) * f + (2.5 * _wave(yn, 0) + 0.8 * _wave(yn, 1 + ORDER.index(layer))) * f     # shared waviness + a little per layer
            dx += P['off'] * ramp + P['splay'] * max(0.0, (f - 0.6) / 0.4) ** 1.5
            # on the roll the layers lie on each other, parted in height: the back sheet 1.6 u under the core (under the lip water
            # where the core is over it), the veil 0.7 u over it
            zz = z + {'back': -1.6, 'core': 0.0, 'veil': 0.7}[layer] * (1.0 - ramp)
            V[i, j] = (x + dx, y, zz)
            UV[i, j] = (us[j], k_v * t)
    return dict(V=V, UV=UV, part=part, layer=layer, T=T, prof=prof)


def mesh_faces(sh, back=False):
    """-> (verts, faces, mats, uvs) for polymesh_open; front faces face +x (downstream), back=True the reversed twin"""
    V, UV = sh['V'], sh['UV']; R, C = V.shape[:2]
    verts = V.reshape(-1, 3)
    def vi(i, j): return i * C + j
    faces, mats, uvs = [], [], []
    for i in range(R - 1):
        for j in range(C - 1):
            loop = [vi(i, j), vi(i + 1, j), vi(i + 1, j + 1), vi(i, j + 1)]
            uv = [tuple(UV[i, j]), tuple(UV[i + 1, j]), tuple(UV[i + 1, j + 1]), tuple(UV[i, j + 1])]
            if back: loop = loop[::-1]; uv = uv[::-1]
            faces.append(loop); uvs.append(uv); mats.append(mat(sh['layer'], sh['part'][j]))
    return verts, faces, mats, uvs


def face_normals(verts, faces):
    V = np.asarray(verts, float); out = []
    for f in faces:
        p = V[f]; n = np.zeros(3)
        for k in range(len(f)): n += np.cross(p[k], p[(k + 1) % len(f)])
        out.append(n / (np.linalg.norm(n) + 1e-12))
    return np.array(out)


# ---------------------------------------------------------------- the foam ring
def impact_line(n=24):
    """the core's foot on the pool surface: (x, y) where the core crosses the pool level, per column"""
    sh = sheet('core'); V = sh['V']; zp = lip()['z_pool']
    pts = []
    for j in range(V.shape[1]):
        col = V[:, j]
        for i in range(len(col) - 1):
            if col[i, 2] >= zp >= col[i + 1, 2]:
                f = (col[i, 2] - zp) / (col[i, 2] - col[i + 1, 2]); pts.append(col[i, :2] + f * (col[i + 1, :2] - col[i, :2])); break
    return np.array(pts)


def _water_ok(x, y, zp):
    """the pool bed is under the water here (foam never lies on a bank)"""
    return float(L.height(np.array([x]), np.array([y]))[0]) < zp - 2.0


def foam_ring(n_side=18, n_end=8, rhos=(0.0, 0.07, 0.18, 0.36, 0.62, 1.0)):
    """-> (verts, faces, mats, uvs): a stadium-shaped band round the impact line, V = 0 at the fall, 1 at the ragged outer edge"""
    lp = lip(); zp = lp['z_pool']; z = zp + FOAM_DZ
    imp = impact_line()
    ys = imp[:, 1]; order = np.argsort(ys); imp = imp[order]
    # only where the pool is water: the lip is as wide as the river below it, so the fall's two ends land on the banks' edges
    wet = np.array([_water_ok(px + 6.0, py, zp) for px, py in imp])
    imp = imp[np.nonzero(wet)[0].min():np.nonzero(wet)[0].max() + 1]
    ya, yb = imp[0, 1] + 6.0, imp[-1, 1] - 6.0
    def cx(y): return float(np.interp(y, imp[:, 1], imp[:, 0]))
    ring = []          # (base x, y, direction angle phi from +x)
    for y in np.linspace(ya, yb, n_side): ring.append((cx(y), y, 0.0))
    for a in np.linspace(0, math.pi, n_end + 2)[1:-1]: ring.append((cx(yb), yb, a))
    for y in np.linspace(yb, ya, n_side): ring.append((cx(y), y, math.pi))
    for a in np.linspace(math.pi, 2 * math.pi, n_end + 2)[1:-1]: ring.append((cx(ya), ya, a))
    N = len(ring); RN = len(rhos)
    verts = []; per = []
    for k, (bx, by, phi) in enumerate(ring):
        d_in = 3.0
        d_out = 80.0 + 40.0 * math.cos(phi)                       # 120 downstream, 80 at the ends, 40 behind (the shelf is 64 u back)
        d_out *= 1.0 + 0.12 * math.sin(5.0 * 2 * math.pi * k / N + 0.4) + 0.07 * math.sin(11.0 * 2 * math.pi * k / N + 1.3)
        dx, dy = math.cos(phi), math.sin(phi)
        while d_out > d_in + 10.0 and not _water_ok(bx + dx * d_out, by + dy * d_out, zp): d_out -= 6.0
        while d_out > d_in + 2.0 and not _water_ok(bx + dx * d_out, by + dy * d_out, zp): d_out -= 1.0    # W5-R3: finish in 1-u steps
        row = []
        for r in rhos:
            d = d_in + (d_out - d_in) * r
            verts.append((bx + dx * d, by + dy * d, z)); row.append(len(verts) - 1)
        per.append(row)
    # U: arc length along the middle ring / 96 u, wrapped as a closed loop (the last quad repeats the first U + whole number)
    mid = np.array([verts[per[k][2]][:2] for k in range(N)])
    seg = np.linalg.norm(np.roll(mid, -1, 0) - mid, axis=1)
    total = seg.sum(); reps = max(1, int(round(total / 96.0))); scale = reps / total
    U = np.concatenate([[0.0], np.cumsum(seg)]) * scale
    faces, mats, uvs = [], [], []
    for k in range(N):
        k2 = (k + 1) % N; u0, u1 = U[k], U[k + 1]
        for r in range(RN - 1):
            # CCW seen from above: inner k -> inner k2 -> outer k2 -> outer k ... the ring runs clockwise or not depending on phi:
            # fixed by the normal test below
            loop = [per[k][r], per[k][r + 1], per[k2][r + 1], per[k2][r]]
            uv = [(u0, rhos[r]), (u0, rhos[r + 1]), (u1, rhos[r + 1]), (u1, rhos[r])]
            faces.append(loop); uvs.append(uv); mats.append(FOAM_MAT)
    n = face_normals(verts, faces)
    if np.median(n[:, 2]) < 0:
        faces = [f[::-1] for f in faces]; uvs = [u[::-1] for u in uvs]
    return np.array(verts, float), faces, mats, uvs


# ---------------------------------------------------------------- props and entities
def lip_rocks():
    """[(model, x, y, z, yaw, scale, why)]: wet river rocks half-sunk along the lip edge and at the foot's two sides"""
    lp = lip(); rng = np.random.RandomState(5205)
    xe, yc, zt, zp = lp['x_edge'], lp['y'], lp['z_top'], lp['z_pool']
    out = []
    # along the lip edge: small rocks breaking the water as it goes over (tops 3.5-6.5 u over the lip water, straddling the slab corner)
    for dy, k, sc in ((-138.0, 1, 0.85), (-64.0, 4, 0.45), (22.0, 1, 0.7), (101.0, 4, 0.47), (157.0, 1, 0.9)):   # the tall #4s smaller (W5-R5: sunk lower they hung into the shelf's headroom)
        # (W5-R5: 5-11 u read as dark lumps sat on the edge in the renders; 3.5-6.5 u keeps them breaking the water, more of them under it)
        h = ROCK_HALF[k][2] * sc; top = rng.uniform(3.5, 6.5)
        out.append((RR % k, xe + rng.uniform(-3.0, 3.0), yc + dy + rng.uniform(-6, 6), zt + top - h, rng.uniform(0, 360), sc, 'lip'))
    # the lip's corners: bigger stones where the curbs end over the drop
    # (flat stones: anything hanging lower than shelf_z + 76 at the lip would be over the shelf's ends, in a standing player's head)
    for sg, sc in ((-1, 1.4), (1, 1.25)):
        k = 1; h = ROCK_HALF[k][2] * sc
        out.append((RR % k, xe + 2.0, yc + sg * (lp['open_hw'] + 8.0), zt + 10.0 - h, rng.uniform(0, 360), sc, 'corner'))
    # the foot: one large stone each side, in the pool where the sheet's edge strip meets the water, and a smaller one beside it
    imp = impact_line(); ya, yb = imp[:, 1].min(), imp[:, 1].max()
    xa = float(imp[np.argmin(imp[:, 1]), 0]); xb = float(imp[np.argmax(imp[:, 1]), 0])
    for sg, yy, xx in ((-1, ya, xa), (1, yb, xb)):
        k = 5; sc = 1.3; h = ROCK_HALF[k][2] * sc
        out.append((RR % k, xx + 4.0, yy - sg * 6.0, zp + 20.0 - h, rng.uniform(0, 360), sc, 'foot'))
        k = 2; sc = 1.0; h = ROCK_HALF[k][2] * sc
        out.append((RR % k, xx + 42.0, yy + sg * 22.0, zp + 9.0 - h, rng.uniform(0, 360), sc, 'foot'))
    return out


def pool_rocks():
    """(overhaul 6 final fix) [(model, x, y, z, yaw, scale)]: the two rounded river rocks in the plunge pool, 260 / 330 u downstream of
    FALL_X (mv_places.waterfall places them; they replaced the tipped stair rocks that read as flat slabs across the fall's foot)"""
    x = L.FALL_X; y = float(L.river_y(x)); out = []
    for (dx, dy, seed) in ((260.0, -60.0, 5), (330.0, 120.0, 6)):
        rr = np.random.RandomState(7300 + seed); rr.uniform(0, 360); yaw = float(rr.uniform(0, 360))
        out.append((RR % 3, x + dx, y + dy, L.WATER_Z + 26.0 + 4.0 * (seed % 3) - ROCK_HALF[3][2] * 2.3, yaw, 2.3))
    return out


def foot_points():
    """-> (particle points [(x, y, z, effect)], sound point (x, y, z))"""
    lp = lip(); imp = impact_line(); zp = lp['z_pool']
    ys = np.linspace(imp[:, 1].min() + 30.0, imp[:, 1].max() - 30.0, 5)
    fx = [(float(np.interp(y, np.sort(imp[:, 1]), imp[np.argsort(imp[:, 1]), 0])) + 8.0, float(y), zp + 2.0, PARTICLE_FOOT) for y in ys]
    xm = float(imp[:, 0].mean())
    fx += [(xm + 55.0, lp['y'] + dy, zp + 46.0, PARTICLE_MIST) for dy in (-105.0, 105.0)]
    return fx, (xm + 30.0, lp['y'], zp + 40.0)


def build(W):
    """called from mv_places.waterfall(): the sheets, the foam ring, the stock particles, the sound point and the lip rocks"""
    import vmesh
    from vmaplib import ent
    n = 0
    for layer in ORDER:
        sh = sheet(layer)
        for back in (False, True):
            v, f, m, uv = mesh_faces(sh, back)
            vmesh.mesh_node(vmesh.polymesh_open(v, f, m, uvs=uv), W.group, bake=False, shadows=False, visexclude=True)
            n += len(f)
    v, f, m, uv = foam_ring()
    vmesh.mesh_node(vmesh.polymesh_open(v, f, m, uvs=uv), W.group, bake=False, shadows=False, visexclude=True)
    fx, snd = foot_points()
    for (x, y, z, eff) in fx: W.particle(x, y, z, eff)
    ent('point_soundevent', snd, group=W.group, targetname='mv_waterfall_snd', soundName=SOUND_EVENT, startOnSpawn='1', toLocalPlayer='0',
        stopOnNew='0', saveAndRestore='0')
    nr = 0
    for (model, x, y, z, yaw, sc, why) in lip_rocks():
        if W.prop(None, x, y, z, yaw, stock=model, scale=sc, solid='6', reg=False, tag='water', ring_ok=True) is not None: nr += 1
    print('waterfall (W5): 3 sheets x 2 faces = %d quads, foam ring %d quads, %d particles, sound %s, %d lip rocks' % (n, len(f), len(fx), SOUND_EVENT, nr))
    return dict(quads=n, foam=len(f), particles=len(fx), rocks=nr)


# ---------------------------------------------------------------- materials
def _decompile(vpath):
    """stock file -> files under SRC_CACHE (cached)"""
    if not S2V: raise SystemExit('mv_waterfall: Source2Viewer-CLI.exe not found under C:/source2/apps/s2v_cli_*')
    os.makedirs(SRC_CACHE, exist_ok=True)
    stem = os.path.join(SRC_CACHE, os.path.dirname(vpath).replace('/', os.sep))
    have = glob.glob(os.path.join(stem, os.path.basename(vpath).split('.')[0].split('_psd_')[0] + '*.png'))
    if have: return have
    r = subprocess.run([S2V, '-i', PAK, '--vpk_filepath', vpath, '-o', SRC_CACHE, '-d'], capture_output=True, text=True)
    have = glob.glob(os.path.join(stem, os.path.basename(vpath).split('.')[0].split('_psd_')[0] + '*.png'))
    if not have: raise SystemExit('mv_waterfall: decompile of %s gave nothing (%s)' % (vpath, (r.stderr or r.stdout)[-300:]))
    return have


def _seamless_x(a, w=None):
    """make a picture tile across (columns): blend it with itself rolled half a width, by a hat weight that is 1 in the middle and 0 at
    the edges (rows untouched, so a picture that already tiles down keeps tiling down)"""
    W_ = a.shape[1]
    x = np.arange(W_) / (W_ - 1.0)
    hat = 1.0 - np.abs(2.0 * x - 1.0)                 # 0 at the edges, 1 in the middle
    hat = np.clip(hat * 1.6, 0, 1) ** 1.2
    hat = hat.reshape((1, W_) + (1,) * (a.ndim - 2))
    b = np.roll(a, W_ // 2, axis=1)
    return a * hat + b * (1.0 - hat)


def _edge_noise(H, seed):
    """a ragged-edge offset per row that tiles down (integer periods over the height): -1..1"""
    r = np.arange(H) / H; rng = np.random.RandomState(seed); s = np.zeros(H)
    for per, amp in ((2, 0.45), (5, 0.3), (11, 0.17), (23, 0.08)):
        s += amp * np.sin(2 * math.pi * per * r + rng.uniform(0, 6.28))
    return s / 1.0


def textures():
    """-> {name: PIL image} for every texture the fall uses (built from the decompiled stock pictures)"""
    from PIL import Image
    src = _decompile(STOCK_TEX['cascade'])
    col = [p for p in src if p.endswith('_Color.png') and 'back_color' in p and 'fade' not in p]
    if not col: raise SystemExit('mv_waterfall: cascade colour texture not found in %s' % src)
    C = np.asarray(Image.open(col[0]).convert('RGB')).astype(float)       # 1024 rows x 256 columns, tiles down already
    C = _seamless_x(C)
    # Valve made this picture for water running over stairs: it has full-width foam lines where each step's lip is (rows ~210, 340,
    # 460, 840). Tiled 13 times across a free fall they read as stair bands (first review render, 20 Dec). Each row's mean is pulled
    # to the picture's mean (a full-width line is a row-mean bump), after a light vertical smoothing of that mean so the slow
    # top-to-bottom shading of the streaks stays. Streaks (column structure) are untouched.
    from scipy import ndimage
    C = ndimage.median_filter(C, size=(9, 1, 1), mode='wrap')            # thin step lines out (a median down keeps the streaks)
    rm = C.mean(1, keepdims=True)                                         # (rows, 1, 3)
    k = np.exp(-0.5 * (np.arange(-60, 61) / 30.0) ** 2); k /= k.sum()
    slow = np.stack([np.convolve(np.concatenate([rm[-60:, 0, c], rm[:, 0, c], rm[:60, 0, c]]), k, 'same')[60:-60] for c in range(3)], 1)[:, None, :]
    C = C - rm + 0.35 * slow + 0.65 * C.reshape(-1, 3).mean(0)[None, None, :]
    Lm = C.mean(2); mu, sd = Lm.mean(), Lm.std()
    z = (Lm - mu) / (sd + 1e-6)                        # streak strength
    # the core is aerated water: a quarter of the way to white (the back sheet keeps the stock colour, darker by its tint)
    out = {'mv_fall_color': Image.fromarray(np.clip(C, 0, 255).astype(np.uint8)),
           'mv_fall_core_color': Image.fromarray(np.clip(C * 0.74 + 255.0 * 0.26, 0, 255).astype(np.uint8))}
    veil_c = C * 0.55 + 255.0 * 0.45
    out['mv_fall_veil_color'] = Image.fromarray(np.clip(veil_c, 0, 255).astype(np.uint8))
    H, Wd = Lm.shape
    xq = (np.arange(Wd) + 0.5) / Wd
    for layer in ORDER:
        base, lo, hi = LAYERS[layer]['trans']
        a = np.clip(base + 0.16 * z * (1.0 if layer != 'veil' else 0.8), lo, hi)
        out['mv_fall_%s_trans' % layer] = Image.fromarray((a * 255).astype(np.uint8))
        for side, seed in (('l', 11), ('r', 23)):
            # the edge strip: full at the join with the middle, ragged fade toward the outer edge (l: U 0 outer, r: U 1 outer)
            nz = _edge_noise(H, seed + ORDER.index(layer))
            d = xq[None, :] if side == 'l' else (1.0 - xq)[None, :]          # 0 at the outer edge, 1 at the join
            edge = 0.45 + 0.22 * nz[:, None]                                # where the fade reaches full (ragged per row)
            ramp = np.clip(d / edge, 0, 1) ** 1.6
            # streak-shaped holes near the edge: the streaks thin out before the water ends
            ramp = ramp * np.clip(0.75 + 0.5 * z * (1 - np.clip(d / 0.9, 0, 1)), 0, 1)
            out['mv_fall_%s_trans_%s' % (layer, side)] = Image.fromarray((np.clip(a * ramp, 0, 1) * 255).astype(np.uint8))
    # foam: dev water foam mask (tiles), rows -> radial falloff (V 0 at the fall, 1 at the outer edge), columns tile round the ring
    # (the vtex decompiles to one RGBA picture: normal in RGB, the foam mask in alpha; through a material it comes out as _Foam.png)
    fsrc = [p for p in _decompile(STOCK_TEX['foam']) if p.endswith('_Foam.png')] or [p for p in _decompile(STOCK_TEX['foam']) if p.endswith('9e59106f.png')]
    if not fsrc: raise SystemExit('mv_waterfall: foam mask not found')
    fim = Image.open(fsrc[0]); fim = fim.split()[3] if fim.mode == 'RGBA' else fim.convert('L')
    Fm = np.asarray(fim.resize((512, 512), Image.LANCZOS)).astype(float) / 255.0
    Fm = Fm[:256]                                      # half the tile down: the radial direction is short
    m = np.clip((Fm - 0.05) * 2.4, 0, 1)
    v = (np.arange(256) + 0.5) / 256.0
    fall = np.clip(v / 0.06, 0, 1) * (1.0 - v) ** 1.5      # quick fade-in at the fall (the sheet goes in there), long fade out
    dense = np.clip(1.0 - v / 0.35, 0, 1) ** 1.4           # a near-solid white band close to the fall
    a = np.clip(fall[:, None] * (0.55 * dense[:, None] + m * (0.65 + 0.35 * dense[:, None])), 0, 1)
    out['mv_fall_foam_trans'] = Image.fromarray((a * 255).astype(np.uint8))
    fc = 215.0 + 40.0 * m
    out['mv_fall_foam_color'] = Image.fromarray(np.clip(np.stack([fc * 0.96, fc * 0.99, fc * 0.97], 2), 0, 255).astype(np.uint8))
    # W5-R4 (plan item 2: additive foam): the ring is drawn additive (F_BLEND_MODE 4), which adds the colour and has no mask, so the
    # mask is multiplied into the colour here (black = nothing added); _trans is kept for the review renders' old path only
    out['mv_fall_foam_add'] = Image.fromarray(np.clip(np.stack([fc * 0.96, fc * 0.99, fc * 0.97], 2) * a[:, :, None], 0, 255).astype(np.uint8))
    return out


def vmat_text(color, trans, tint, rate, note, blend=1):
    """csgo_unlitgeneric, fog on, scroll down the fall (see the module docstring for the sign), no collision.
    blend 1 = translucent (colour + TextureTranslucency mask), 4 = additive (colour only, mask premultiplied; cs2-gotchas: 0 opaque,
    1 translucent, 2 alpha test, 4 additive)"""
    dyn = ''
    if rate:
        dyn = '\tDynamicParams\n\t{\n\t\tg_vTexCoordOffset "return frac(float2(0.0, %.3f) * time());"\n\t}\n' % (-rate)
    return ('// mg_monsoon waterfall (tools/mv_waterfall.py, AI-generated): %s\n'
            'Layer0\n{\n\tshader "csgo_unlitgeneric.vfx"\n\tF_BLEND_MODE %d\n\tg_bFogEnabled 1\n'
            '\tTextureColor "%s/%s.png"\n%s\tg_vColorTint "[%.3f %.3f %.3f 0.000]"\n'
            '\tg_vTexCoordScale "[1.000 1.000 0.000 0.000]"\n%s'
            '\tAttributes\n\t{\n\t\tmapbuilder.nonsolid "1"\n\t}\n}\n') % (
                note, blend, MATDIR, color, ('\tTextureTranslucency "%s/%s.png"\n' % (MATDIR, trans)) if blend == 1 else '', tint[0], tint[1], tint[2], dyn)


def materials(outdir):
    """write the textures and the 10 vmats into the addon -> files written"""
    d = os.path.join(outdir, MATDIR.replace('/', os.sep)); os.makedirs(d, exist_ok=True)
    files = []
    for name, im in textures().items():
        im.save(os.path.join(d, name + '.png'), optimize=True); files.append('%s/%s.png' % (MATDIR, name))
    for layer in ORDER:
        P = LAYERS[layer]; colr = {'veil': 'mv_fall_veil_color', 'core': 'mv_fall_core_color'}.get(layer, 'mv_fall_color')
        for part in ('', 'l', 'r'):
            tr = 'mv_fall_%s_trans' % layer + (('_' + part) if part else '')
            note = '%s sheet%s; stock texture: de_aztec hr_aztec aztec_water_cascades_02 (decompiled, made to tile across)' % (
                layer, {'': '', 'l': ', left edge strip', 'r': ', right edge strip'}[part])
            p = os.path.join(outdir, mat(layer, part).replace('/', os.sep))
            open(p, 'w', newline='\n').write(vmat_text(colr, tr, P['tint'], P['rate'], note)); files.append(mat(layer, part))
    p = os.path.join(outdir, FOAM_MAT.replace('/', os.sep))
    open(p, 'w', newline='\n').write(vmat_text('mv_fall_foam_add', None, FOAM_TINT, 0.0,
                                               'foam ring on the pool, ADDITIVE (mask premultiplied into the colour); stock picture: '
                                               "the foam mask of CS2's own dev water material materials/dev/water_foam (decompiled, rebuilt as ours)", blend=4))
    files.append(FOAM_MAT)
    return files


# ---------------------------------------------------------------- checks
def scroll_motion(layer, t0=0.0, dt=0.05):
    """simulate the shader: sampled v = V + offset(t), offset = frac(-rate * t). A picture feature at texture coordinate v* is drawn
    where V = v* - offset. -> the world z of one feature at t0 and t0 + dt, followed down the core column (middle of the lip)"""
    sh = sheet(layer); r = LAYERS[layer]['rate']; j = sh['V'].shape[1] // 2
    Vc = sh['UV'][:, j, 1]; Zc = sh['V'][:, j, 2]
    def off(t): return (-r * t) % 1.0 - 1.0 if (-r * t) % 1.0 > 0.5 else (-r * t) % 1.0     # the frac, kept continuous near 0
    vstar = float(Vc[len(Vc) // 3])
    zs = [float(np.interp(vstar - off(t), Vc, Zc)) for t in (t0, t0 + dt)]
    return zs


def measure(vmap):
    """the lip edge and the pool from a generated map (check_play's scene): upper water's downstream edge per y band, its y extent
    there, and the pool level under the fall"""
    import check_play as CP
    sc = CP.load_scene(vmap); lp = lip()
    T = sc['tris']; k = sc['kinds']; c = T.mean(1)
    # (check_play.load_scene lists our sheets and foam in sc['fxmeshes'] and leaves them out of the triangles; an older scene had them as
    # water meshes)
    fall_src = set(-1 - i for i, ms in enumerate(sc['meshes']) if any('mv_fall_' in m_ for m_ in (ms.get('mats') or [ms['mat']])))
    ours = np.isin(sc['srcs'], list(fall_src)) if fall_src else np.zeros(len(T), bool)
    fx = sc.get('fxmeshes', [])
    near = (np.abs(c[:, 0] - lp['x']) < 700) & (np.abs(c[:, 1] - lp['y']) < 700) & (k == CP.K_WATER) & ~ours
    W_ = T[near]; zc = W_[:, :, 2].mean(1)
    up = W_[np.abs(zc - lp['z_top']) < 0.6].reshape(-1, 3)
    edge = up[up[:, 0] > lp['x_edge'] - 30.0]
    pool = W_[(np.abs(zc - lp['z_pool']) < 0.6)].reshape(-1, 3)
    pool = pool[(pool[:, 0] > lp['x_edge'] - 40) & (pool[:, 0] < lp['x_edge'] + 300)]
    fall_tris = list(fall_src) + fx
    fall_mats = sorted(set(m_ for ms in sc['meshes'] + fx for m_ in (ms.get('mats') or [ms['mat']]) if 'mv_fall_' in m_))
    prk = [(r_[1], r_[2]) for r_ in pool_rocks()]           # (final fix) the pool rocks are not lip rocks
    rocks = [p for p in sc['props'] if 'aztec_river_rock' in p['model'] and abs(p['o'][0] - lp['x_edge']) < 400 and
             not any(abs(p['o'][0] - a_) < 2.0 and abs(p['o'][1] - b_) < 2.0 for a_, b_ in prk)]
    ents = [e for e in sc['ents'] if abs(e['o'][0] - lp['x_edge']) < 400 and abs(e['o'][1] - lp['y']) < 400 and e['cls'] in ('info_particle_system', 'point_soundevent')]
    old = [p for p in sc['props'] if 'water_wall' in p['model'] and abs(p['o'][0] - lp['x']) < 400]
    # the seam between the upper river's strip and the lip water: no hole, no water-on-water overlap (check_world 15)
    def _inside(t, P_):
        a_, b_, c_ = t[:, :2]; v0 = c_ - a_; v1 = b_ - a_; v2 = P_ - a_
        d00, d01, d11 = v0 @ v0, v0 @ v1, v1 @ v1; d20, d21 = v2 @ v0, v2 @ v1; den = d00 * d11 - d01 * d01
        if abs(den) < 1e-9: return np.zeros(len(P_), bool)
        u_ = (d11 * d20 - d01 * d21) / den; w_ = (d00 * d21 - d01 * d20) / den
        return (u_ >= -1e-6) & (w_ >= -1e-6) & (u_ + w_ <= 1 + 1e-6)
    upt = (k == CP.K_WATER) & ~ours & (np.abs(T[:, :, 2].mean(1) - lp['z_top']) < 0.3) & (np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])[:, 2] > 0) & (T[:, :, 0].max(1) > lp['x'] - 150)
    lipm = set(int(s_) for s_ in sc['srcs'][upt] if abs(sc['meshes'][-1 - s_]['hi'][0] - lp['x_edge']) < 0.5 and sc['meshes'][-1 - s_]['lo'][0] > lp['x'] - 40.0)
    isl = np.isin(sc['srcs'], list(lipm))
    xs_ = np.arange(lp['x'] - 40.0, lp['x'] + 20.0, 1.0); gaps, over = [], []
    for dy in np.arange(-CURB_Y + CURB_HW + 2.0, CURB_Y - CURB_HW - 1.0, 12.0):
        P_ = np.stack([xs_, np.full(len(xs_), lp['y'] + dy)], 1)
        r_ = np.zeros(len(P_), bool); l_ = np.zeros(len(P_), bool)
        for t in T[upt & ~isl]: r_ |= _inside(t, P_)
        for t in T[upt & isl]: l_ |= _inside(t, P_)
        hole = ~r_ & ~l_ & (xs_ > (xs_[r_].max() if r_.any() else 1e9) - 0.5) & (xs_ < (xs_[l_].min() if l_.any() else -1e9))
        gaps.append(float(hole.sum())); over.append(float((r_ & l_).sum()))
    return dict(seam_hole_max=max(gaps) if gaps else None, seam_overlap_max=max(over) if over else None,
                lip_edge_x=float(edge[:, 0].max()) if len(edge) else None, lip_y=(float(edge[:, 1].min()), float(edge[:, 1].max())) if len(edge) else None,
                upper_z=float(np.median(up[:, 2])) if len(up) else None, pool_z=float(np.median(pool[:, 2])) if len(pool) else None,
                pool_x=(float(pool[:, 0].min()), float(pool[:, 0].max())) if len(pool) else None, fall_meshes=len(fall_tris), fall_faces=int(ours.sum()) + sum(m_['faces'] for m_ in fx),
                fall_materials=len(fall_mats), lip_rocks=len(rocks), fx_and_sound=len(ents), old_curtain_props=len(old))


def check(vmap=None, addon=None):
    """-> list of problems (empty = pass), and prints the numbers"""
    prob = []; lp = lip(); nums = {}
    for layer in ORDER:
        sh = sheet(layer); V = sh['V']; UV = sh['UV']
        top, bot = V[0], V[-1]
        ylo, yhi = V[:, 0, 1].min(), V[:, -1, 1].max()
        # 1 full width: the top row reaches into both curbs (open width +- EMBED) for core and back
        if layer != 'veil':
            if not (top[0, 1] <= lp['y'] - lp['open_hw'] - 4.0 and top[-1, 1] >= lp['y'] + lp['open_hw'] + 4.0):
                prob.append('%s: top row %.0f..%.0f does not reach into both curbs (open %.0f..%.0f)' % (layer, top[0, 1], top[-1, 1], lp['y'] - lp['open_hw'], lp['y'] + lp['open_hw']))
        # 2 from the lip water to the pool
        if not (top[:, 2].min() >= lp['z_top'] - 3.0 and top[:, 2].max() <= lp['z_top'] + 1.0): prob.append('%s: top row z %.1f..%.1f not at the lip water %.0f' % (layer, top[:, 2].min(), top[:, 2].max(), lp['z_top']))
        if not (V[0, :, 0].max() <= lp['x_edge'] - 8.0): prob.append('%s: does not start back over the lip water' % layer)
        if bot[:, 2].max() > lp['z_pool'] - 3.0: prob.append('%s: bottom row %.1f does not reach under the pool %.0f' % (layer, bot[:, 2].max(), lp['z_pool']))
        # 3 order: z falls and V grows down every column; x never steps back after the roll
        dz = np.diff(V[:, :, 2], axis=0); dv = np.diff(UV[:, :, 1], axis=0); dxx = np.diff(V[3:, :, 0], axis=0)
        if (dz[3:] >= 0).any(): prob.append('%s: z does not fall monotonically' % layer)
        if (dv <= 0).any(): prob.append('%s: V does not grow down the fall' % layer)
        if (dxx < -0.01).any(): prob.append('%s: the arc steps back' % layer)
        # 4 clear of the shelf walkway (a standing player 72 u tall, 16 u hull radius)
        sx0, sx1 = lp['shelf_x']; sz = lp['shelf_z']
        inside = (V[:, :, 0] < sx1 + 16.0) & (V[:, :, 0] > sx0) & (V[:, :, 2] < sz + 72.0) & (V[:, :, 2] > sz)
        if inside.any(): prob.append('%s: %d vertices inside the shelf walkway' % (layer, int(inside.sum())))
        # 5 not through the slab corner: rows past the water edge stay over the slab top until past its corner
        past = V[(V[:, :, 0] >= lp['x_edge']) & (V[:, :, 0] <= lp['x_slab'] + 0.01)]
        if len(past) and past[:, 2].min() < lp['z_slab'] + 0.3 and layer != 'back': prob.append('%s: cuts the slab corner (%.1f)' % (layer, past[:, 2].min()))
        # 6 front faces face downstream
        v, f, m, uv = mesh_faces(sh); n = face_normals(v, f)
        lower = np.array([np.asarray(v)[ff][:, 2].mean() < lp['z_slab'] - 4 for ff in f])
        if (n[lower, 0] <= 0.2).any(): prob.append('%s: %d front faces on the fall do not face downstream' % (layer, int((n[lower, 0] <= 0.2).sum())))
        if (n[~lower] @ np.array([0.7, 0, 0.7]) <= 0).any(): prob.append('%s: roll faces upside down' % layer)
        # 7 the water moves down
        z0, z1 = scroll_motion(layer)
        if not z1 < z0: prob.append('%s: the picture moves UP (%.1f -> %.1f)' % (layer, z0, z1))
        nums[layer] = dict(width_top=round(top[-1, 1] - top[0, 1], 1), width_bottom=round(bot[-1, 1] - bot[0, 1], 1), x_out_at_pool=round(float(bot[:, 0].mean() - lp['x_edge']), 1),
                           drop=round(float(top[:, 2].mean() - bot[:, 2].mean()), 1), v_range=round(float(UV[-1, 0, 1] - UV[0, 0, 1]), 3), fall_time=round(sh['T'], 3),
                           picture_speed_top_bottom=(round(LAYERS[layer]['speed'] * V0, 0), round(LAYERS[layer]['speed'] * math.hypot(V0, 45.0 + GRAVITY * sh['T']), 0)),
                           feature_z=(round(z0, 1), round(z1, 1)), quads=2 * len(f))
    # 8 layer order: back behind core behind veil (x along the fall), everywhere below the roll
    shc = sheet('core'); Vb, Vc, Vv = sheet('back')['V'], shc['V'], sheet('veil')['V']
    C = Vc.shape[1]; jj = np.arange(3, C - 3)
    rows = np.nonzero(shc['prof'][:, 2] / shc['T'] >= 0.22)[0]          # where the layers have parted (sheet(): ramp)
    if not (Vb[rows][:, jj, 0] < Vc[rows][:, jj, 0] - 3.0).all(): prob.append('back sheet not behind the core')
    if not (Vv[rows][:, jj, 0] > Vc[rows][:, jj, 0] + 4.0).all(): prob.append('veil not in front of the core')
    # 9 foam on the water, round the foot
    fv, ff, fm, fu = foam_ring()
    dry = [p for p in fv if not _water_ok(p[0], p[1], lp['z_pool']) ]
    if len(dry) > 0.02 * len(fv): prob.append('foam: %d of %d vertices over dry ground' % (len(dry), len(fv)))
    if abs(fv[:, 2].mean() - lp['z_pool'] - FOAM_DZ) > 0.01: prob.append('foam height')
    if (face_normals(fv, ff)[:, 2] < 0.99).any(): prob.append('foam faces not facing up')
    imp = impact_line()
    if len(imp) != Vc.shape[1]: prob.append('impact line: %d of %d columns cross the pool level' % (len(imp), Vc.shape[1]))
    nums['foam'] = dict(quads=len(ff), extent_x=(round(float(fv[:, 0].min() - lp['x_edge']), 0), round(float(fv[:, 0].max() - lp['x_edge']), 0)),
                        extent_y=round(float(np.ptp(fv[:, 1])), 0), dry_vertices=len(dry))
    # 10 rocks: the lip ones straddle the edge and show over the water; none in the walkway
    for (model, x, y, z, yaw, sc, why) in lip_rocks():
        k = int(model[-6]); h = ROCK_HALF[k][2] * sc; r = max(ROCK_HALF[k][:2]) * sc
        if why == 'lip' and not (z + h > lp['z_top'] + 3 and z - h < lp['z_top']): prob.append('lip rock %s not half-sunk (%.1f..%.1f)' % (model, z - h, z + h))
        if (lp['shelf_x'][0] - r < x < lp['shelf_x'][1] + r + 16.0) and z - h < lp['shelf_z'] + 72.0 and z + h > lp['shelf_z']:
            prob.append('rock %s at (%.0f, %.0f) in the shelf walkway' % (why, x, y))
    nums['rocks'] = len(lip_rocks())
    # 12 the lip's rock: no curb face coplanar with a slab face (check_world 15)
    cp_ = lip_coplanar(); nums['lip_coplanar'] = cp_
    if cp_[0]: prob.append('lip: %d curb faces coplanar with the slab (%.0f u2)' % cp_)
    fx, snd = foot_points(); nums['particles'] = len(fx); nums['sound_at'] = [round(v) for v in snd]
    # 11 materials and textures (when written)
    addon = addon or os.path.join(OUT, 'addon')
    mats = [mat(l, p) for l in ORDER for p in ('', 'l', 'r')] + [FOAM_MAT]
    if os.path.exists(os.path.join(addon, mats[0].replace('/', os.sep))):
        import re
        for mm in mats:
            txt = open(os.path.join(addon, mm.replace('/', os.sep))).read()
            for t in re.findall(r'"(materials/[^"]+\.png)"', txt):
                if not os.path.exists(os.path.join(addon, t.replace('/', os.sep))): prob.append('%s names a missing texture %s' % (mm, t))
            if 'mapbuilder.nonsolid "1"' not in txt: prob.append('%s: not nonsolid' % mm)
            if mm != FOAM_MAT and not re.search(r'float2\(0\.0, -\d', txt): prob.append('%s: scroll is not negative V (the picture would move up)' % mm)
            want = 4 if mm == FOAM_MAT else 1
            if not re.search(r'F_BLEND_MODE %d\b' % want, txt): prob.append('%s: blend mode is not %d (%s)' % (mm, want, 'additive' if want == 4 else 'translucent'))
        from PIL import Image
        Cimg = np.asarray(Image.open(os.path.join(addon, MATDIR, 'mv_fall_color.png'))).astype(float)
        lr = np.abs(Cimg[:, 0] - Cimg[:, -1]).mean(); nb = np.abs(Cimg[:, 100] - Cimg[:, 101]).mean(); tb = np.abs(Cimg[0] - Cimg[-1]).mean()
        nums['texture_seams'] = dict(across=round(lr, 2), down=round(tb, 2), neighbour=round(nb, 2))
        if lr > 1.6 * nb or tb > 1.6 * nb: prob.append('colour texture does not tile (across %.1f, down %.1f, neighbour %.1f)' % (lr, tb, nb))
        sev = os.path.join(addon, 'soundevents', 'soundevents_addon.vsndevts')
        if os.path.exists(sev) and SOUND_EVENT not in open(sev, encoding='utf-8').read(): prob.append('%s not in the addon soundevents (run tools/sounds.py)' % SOUND_EVENT)
    else:
        prob.append('materials not written yet (python tools/mv_waterfall.py materials)')
    idx = os.path.join(OUT, 'vpk_index', 'cs2_index.pkl')
    if os.path.exists(idx):
        import pickle
        have = pickle.load(open(idx, 'rb'))
        for p_ in [PARTICLE_FOOT, PARTICLE_MIST, SOUND_FILE] + [RR % k for k in ROCK_HALF]:
            if p_ + '_c' not in have: prob.append('stock file missing from the game: %s' % p_)
    if vmap:
        ms = measure(vmap); nums['map'] = ms
        if ms['lip_edge_x'] is None or abs(ms['lip_edge_x'] - lp['x_edge']) > 2.0: prob.append('map lip edge %s != %.0f' % (ms['lip_edge_x'], lp['x_edge']))
        if ms['pool_z'] is None or abs(ms['pool_z'] - lp['z_pool']) > 1.0: prob.append('map pool %s != %.0f' % (ms['pool_z'], lp['z_pool']))
        if ms['lip_y'] and (ms['lip_y'][0] > lp['y'] - lp['sheet_hw'] + 2 or ms['lip_y'][1] < lp['y'] + lp['sheet_hw'] - 2): prob.append('map lip width %s' % (ms['lip_y'],))
        if (ms['seam_hole_max'] or 0) > 1.0 or (ms['seam_overlap_max'] or 0) > 1.0:
            prob.append('map: the upper river / lip water seam has a hole up to %.0f u or an overlap up to %.0f u (1-u samples)' % (ms['seam_hole_max'], ms['seam_overlap_max']))
        if ms['fall_meshes'] and (ms['fall_meshes'] != 7 or ms['fall_materials'] != 10 or ms['lip_rocks'] != len(lip_rocks()) or ms['fx_and_sound'] < 8 or ms['old_curtain_props']):
            prob.append('map: %d fall meshes (7), %d materials (10), %d lip rocks (%d), %d particles + sound (8+), %d old curtains (0)' % (
                ms['fall_meshes'], ms['fall_materials'], ms['lip_rocks'], len(lip_rocks()), ms['fx_and_sound'], ms['old_curtain_props']))
    print(json.dumps(nums, indent=1))
    return prob


# ---------------------------------------------------------------- GPU review renders
VS_LIT = '''#version 330
uniform mat4 mvp; in vec3 p; in vec3 n; in vec4 c; out vec3 vn; out vec4 vc; out vec3 wp;
void main(){ gl_Position = mvp * vec4(p, 1.0); vn = n; vc = c; wp = p; }'''
FS_LIT = '''#version 330
uniform vec3 sun; uniform vec3 eye; uniform vec3 fogc; uniform float fogd; in vec3 vn; in vec4 vc; in vec3 wp; out vec4 o;
void main(){ vec3 nn = normalize(vn); if (dot(nn, eye - wp) < 0.0) nn = -nn;
  float l = 0.40 + 0.60 * max(dot(nn, normalize(sun)), 0.0) + 0.12 * nn.z;
  vec3 col = vc.rgb * l; float f = clamp(length(eye - wp) / fogd, 0.0, 1.0); f = f * f;
  o = vec4(mix(col, fogc, f * 0.85), vc.a); }'''
VS_TEX = '''#version 330
uniform mat4 mvp; in vec3 p; in vec2 uv; out vec2 vuv; out vec3 wp;
void main(){ gl_Position = mvp * vec4(p, 1.0); vuv = uv; wp = p; }'''
FS_TEX = '''#version 330
uniform sampler2D tc; uniform sampler2D ta; uniform vec2 off; uniform vec3 tint; uniform vec3 eye; uniform vec3 fogc; uniform float fogd;
uniform float addv;
in vec2 vuv; in vec3 wp; out vec4 o;
void main(){ vec2 s = vuv + off; vec3 c = texture(tc, s).rgb * tint; float a = texture(ta, s).r;
  float f = clamp(length(eye - wp) / fogd, 0.0, 1.0); f = f * f;
  if (addv > 0.5) { o = vec4(c * (1.0 - f * 0.85), 1.0); return; }       // additive: fog fades it to nothing
  o = vec4(mix(c, fogc, f * 0.85), a); }'''


def _scene(vmap, centre, rng_):
    """world + terrain (check_play scene, view_world colours) and props as their real LOD0 meshes within rng_ of centre; the old
    curtain props (water_wall02) left out (they are what this replaces)"""
    import check_play as CP, view_world as VW, mv_open_edges as O
    sc = CP.load_scene(vmap)
    sc2 = dict(sc); sc2['props'] = []
    T, Cc = VW.scene_tris(sc2, centre, rng_)
    kinds = np.zeros(len(T), int)
    # water: mark the world water tris (translucent pass) by colour match
    water = np.all(np.abs(Cc - np.array([70, 112, 132])) < 0.5, axis=1)
    Ts = [T[~water]]; Cs = [np.concatenate([Cc[~water], np.ones((int((~water).sum()), 1)) * 255], 1)]
    for p in sc['props']:
        if math.hypot(p['o'][0] - centre[0], p['o'][1] - centre[1]) > rng_ or 'water_wall' in p['model']: continue
        r = O.model_mesh(p['model'])
        if r is None:
            t_, c_ = VW.visual(p)
        else:
            Rm = CP.rot_matrix(tuple(p.get('a', (0.0, p['yaw'], 0.0))))
            t_ = (np.asarray(r[0], float) * np.array(p['s'])) @ Rm.T + np.array(p['o'])
            c_ = np.array([VW.colour(m_, VW.model_colour(p['model'])) for m_ in r[2]], float)
            if 'river_rock' in p['model']: c_[:] = (84, 82, 74)          # wet stone reads dark
        t_ = np.asarray(t_, float); c_ = np.asarray(c_, float)
        if len(t_): Ts.append(t_); Cs.append(np.concatenate([c_, np.ones((len(c_), 1)) * 255], 1))
    return np.concatenate(Ts), np.concatenate(Cs), T[water]


def _rocks_tris():
    """the lip rocks as the generator places them (so a render of a map made before W5 shows them too)"""
    import check_play as CP, mv_open_edges as O
    Ts = []
    for (model, x, y, z, yaw, sc, why) in lip_rocks():
        r = O.model_mesh(model)
        if r is None: continue
        Rm = CP.rot_matrix((0.0, yaw, 0.0)); Ts.append((np.asarray(r[0], float) * sc) @ Rm.T + np.array([x, y, z]))
    T = np.concatenate(Ts)
    return T, np.tile(np.array([[84, 82, 74, 255.0]]), (len(T), 1))


def render(vmap, outdir, t=0.0, tag='', W=1280, H=800, views=None, include_rocks=True):
    import moderngl
    from PIL import Image, ImageDraw
    import mv_open_edges as O
    os.makedirs(outdir, exist_ok=True)
    lp = lip(); xe, yc = lp['x_edge'], lp['y']
    centre = (xe, yc)
    T, Cc, Tw = _scene(vmap, centre, 2600.0)
    if include_rocks and not _map_has_rocks(vmap):
        rT, rC = _rocks_tris(); T = np.concatenate([T, rT]); Cc = np.concatenate([Cc, rC])
    gz = lambda x, y: float(L.height(np.array([x]), np.array([y]))[0])
    if views is None:
        # (eyes kept clear of the pool boulders (mv_places.waterfall: x + 200..330) and the bank canopies)
        views = [
            ('front', (xe + 520.0, yc - 20.0, lp['z_pool'] + 70.0), (xe + 20.0, yc, 25.0), 60.0,
             'from the river downstream, eye 70 u over the water'),
            ('behind', (lp['shelf_x'][0] + 40.0, yc - 150.0, lp['shelf_z'] + 64.0), (xe + 260.0, yc + 70.0, 10.0), 85.0,
             'from the shelf behind the fall, a standing player'),
            ('aerial', (xe + 1000.0, yc + 60.0, 600.0), (xe + 20.0, yc, 0.0), 45.0, 'from a helicopter over the river, 600 u up'),
            ('lip', (xe + 300.0, yc + 230.0, lp['z_top'] - 10.0), (xe + 10.0, yc - 40.0, 30.0), 55.0, 'the lip and the foot, from over the north bank'),
        ]
    c = O.ctx()
    tex = {}
    from PIL import Image as _I
    def load_tex(name):
        if name in tex: return tex[name]
        p = os.path.join(OUT, 'addon', MATDIR, name + '.png')
        im = _I.open(p).convert('RGBA' if False else 'RGB')
        tx = c.texture(im.size, 3, im.tobytes()); tx.build_mipmaps(); tx.repeat_x = tx.repeat_y = True
        tx.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR); tex[name] = tx
        return tx
    def nrm(T_):
        n = np.cross(T_[:, 1] - T_[:, 0], T_[:, 2] - T_[:, 0]); l = np.linalg.norm(n, axis=1, keepdims=True); return n / np.maximum(l, 1e-9)
    prog_l = c.program(vertex_shader=VS_LIT, fragment_shader=FS_LIT)
    prog_t = c.program(vertex_shader=VS_TEX, fragment_shader=FS_TEX)
    def lit_vao(T_, C_):
        n = nrm(T_)
        V = np.concatenate([T_.reshape(-1, 3), np.repeat(n, 3, 0), np.repeat(C_ / 255.0, 3, 0)], 1).astype('f4')
        b = c.buffer(V.tobytes()); return c.vertex_array(prog_l, [(b, '3f 3f 4f', 'p', 'n', 'c')]), b
    opaque = lit_vao(T, Cc)
    water = lit_vao(Tw, np.tile(np.array([[62, 98, 104, 150.0]]), (len(Tw), 1))) if len(Tw) else None
    # the fall: per material, triangles with uvs
    groups = {}
    def add_mesh(v, f, m, uv):
        v = np.asarray(v, float)
        for face, mm, uu in zip(f, m, uv):
            for k in range(1, len(face) - 1):
                tri = [0, k, k + 1]
                groups.setdefault(mm, []).append(np.concatenate([v[[face[i] for i in tri]], np.array([uu[i] for i in tri])], 1))
    for layer in ORDER:
        sh = sheet(layer)
        for back in (False, True): add_mesh(*mesh_faces(sh, back))
    add_mesh(*foam_ring())
    tvaos = {}
    for mm, tris in groups.items():
        A = np.array(tris, float).reshape(-1, 5).astype('f4'); b = c.buffer(A.tobytes())
        tvaos[mm] = (c.vertex_array(prog_t, [(b, '3f 2f', 'p', 'uv')]), b)
    def mat_of(mm):
        base = os.path.basename(mm)[:-5]
        if base == 'mv_fall_foam': return 'mv_fall_foam_add', 'mv_fall_foam_add', FOAM_TINT, 0.0
        parts = base.split('_'); layer = parts[2]; side = parts[3] if len(parts) > 3 else ''
        P = LAYERS[layer]
        return {'veil': 'mv_fall_veil_color', 'core': 'mv_fall_core_color'}.get(layer, 'mv_fall_color'), 'mv_fall_%s_trans%s' % (layer, ('_' + side) if side else ''), P['tint'], P['rate']
    fogc = (0.69, 0.72, 0.71)
    paths = []
    S = 2
    for (name, eye, tgt, fov, what) in views:
        fbo = c.framebuffer(color_attachments=[c.renderbuffer((W * S, H * S), 4)], depth_attachment=c.depth_renderbuffer((W * S, H * S)))
        fbo.use(); c.enable(moderngl.DEPTH_TEST); c.disable(moderngl.CULL_FACE)
        fbo.clear(*fogc, 1.0)
        d = np.linalg.norm(np.asarray(eye) - np.asarray(tgt))
        mvp = (O.persp(fov, W / H, 2.0, 9000.0) @ O.look(eye, tgt)).T.astype('f4').tobytes()
        for pg in (prog_l, prog_t):
            pg['mvp'].write(mvp); pg['eye'].value = tuple(float(v) for v in eye); pg['fogc'].value = fogc; pg['fogd'].value = 5200.0
        prog_l['sun'].value = (-0.45, -0.35, 0.82)
        prog_t['addv'].value = 0.0
        c.disable(moderngl.BLEND); opaque[0].render(moderngl.TRIANGLES)
        c.enable(moderngl.BLEND); c.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
        c.depth_mask = False
        # translucent: the three sheets far to near (seen from the shelf, the veil is the far one), then the pool water, then foam
        front = eye[0] > xe + 20.0
        seq = list(ORDER) if front else list(ORDER)[::-1]
        for layer in seq:
            for mm, (vao, b) in tvaos.items():
                if '/mv_fall_%s' % layer not in mm: continue
                cn, an, tint, rate = mat_of(mm)
                tc, ta = load_tex(cn), load_tex(an); tc.use(0); ta.use(1); prog_t['tc'].value = 0; prog_t['ta'].value = 1
                prog_t['tint'].value = tuple(tint); prog_t['off'].value = (0.0, ((-rate * t) % 1.0))
                vao.render(moderngl.TRIANGLES)
        if water is not None: water[0].render(moderngl.TRIANGLES)
        cn, an, tint, rate = mat_of(FOAM_MAT); vao = tvaos[FOAM_MAT][0]
        c.blend_func = moderngl.ONE, moderngl.ONE; prog_t['addv'].value = 1.0         # the foam is additive (F_BLEND_MODE 4)
        load_tex(cn).use(0); load_tex(an).use(1); prog_t['tint'].value = tint; prog_t['off'].value = (0.0, 0.0); vao.render(moderngl.TRIANGLES)
        prog_t['addv'].value = 0.0
        c.depth_mask = True; c.disable(moderngl.BLEND)
        img = Image.frombytes('RGBA', (W * S, H * S), fbo.read(components=4)).transpose(Image.FLIP_TOP_BOTTOM).resize((W, H), Image.LANCZOS).convert('RGB')
        fbo.release()
        dr = ImageDraw.Draw(img)
        dr.rectangle((0, 0, W, 34), fill=(0, 0, 0))
        dr.text((8, 4), 'mg_monsoon W5 waterfall - %s (%s). GPU (moderngl) review render, t = %.2f s; eye %s -> %s' % (name, what, t, [round(v) for v in eye], [round(v) for v in tgt]), fill=(255, 255, 255))
        dr.text((8, 19), 'Sheets and foam drawn with their own textures, alpha and scroll; world / props flat-shaded; stock particles (foam, splash, mist) and lighting NOT drawn. Not CS2.', fill=(220, 220, 160))
        p = os.path.join(outdir, 'w5_waterfall_%s%s.png' % (name, ('_' + tag) if tag else '')); img.save(p); paths.append(p)
        print('saved', p)
    for vao, b in list(tvaos.values()) + [opaque] + ([water] if water else []): vao.release(); b.release()
    return paths


def _map_has_rocks(vmap):
    import check_play as CP
    sc = CP.load_scene(vmap)
    return any('aztec_river_rock' in p['model'] for p in sc['props'] if abs(p['o'][0] - lip()['x_edge']) < 400)


def scroll_strip(vmap, outdir, tag=''):
    """the front view twice, 0.12 s apart, cropped on the fall, with the simulated feature track: the picture must move down"""
    from PIL import Image, ImageDraw
    lp = lip(); xe, yc = lp['x_edge'], lp['y']
    v = [('scrollA', (xe + 260.0, yc, lp['z_pool'] + 40.0), (xe + 10.0, yc, 25.0), 45.0, 'front, close')]
    a = render(vmap, outdir, 0.0, 'tmp0', 640, 480, v)[0]
    b = render(vmap, outdir, 0.12, 'tmp1', 640, 480, v)[0]
    A = Image.open(a); B = Image.open(b)
    img = Image.new('RGB', (1280, 520), (0, 0, 0)); img.paste(A, (0, 40)); img.paste(B, (640, 40))
    z0, z1 = scroll_motion('core', 0.0, 0.12)
    ImageDraw.Draw(img).text((8, 8), 'scroll check: t = 0.00 s (left) and t = 0.12 s (right). Simulated core feature: z %.1f -> %.1f (moves DOWN %.1f u). '
                             'Offset = frac(float2(0, -rate) * time()), V down the fall.' % (z0, z1, z0 - z1), fill=(255, 255, 255))
    p = os.path.join(outdir, 'w5_waterfall_scroll%s.png' % (('_' + tag) if tag else ''))
    img.save(p); os.remove(a); os.remove(b); print('saved', p)
    return p


if __name__ == '__main__':
    a = sys.argv[1:]
    def opt(k, d=None): return a[a.index(k) + 1] if k in a else d
    pos = [x for i, x in enumerate(a) if not x.startswith('--') and (i == 0 or not a[i - 1].startswith('--'))]
    if not pos: sys.exit(__doc__)
    cmd = pos[0]
    if cmd == 'materials':
        for f in materials(opt('--out', os.path.join(OUT, 'addon'))): print('  ' + f)
    elif cmd == 'check':
        p = check(pos[1] if len(pos) > 1 else None)
        print('\n'.join('W5: ' + x for x in p) if p else 'W5 checks: clean'); sys.exit(1 if p else 0)
    elif cmd == 'measure':
        print(json.dumps(measure(pos[1]), indent=1))
    elif cmd == 'render':
        od = opt('--out', os.path.join(OUT, 'ov6', 'renders'))
        ps = render(pos[1], od, float(opt('--t', '0.0')), opt('--tag', ''))
        ps.append(scroll_strip(pos[1], od, opt('--tag', '')))
        print('\n'.join(ps))
    else:
        sys.exit(__doc__)
