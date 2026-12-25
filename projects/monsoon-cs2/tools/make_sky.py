"""3D skybox map for mg_monsoon: the valley sides carried on past the terrain edge into jungle hills and a far ridge (make_skybox.py,
"plain" mode), a front row of Aztec banyans on the near slopes, then jungle made of Valve's Aztec skybox tree cards with a few
small banyans and palms, and limestone towers on the horizon (the same karst as inside the map), all at 1/16 scale around the
sky_camera.

Triangle budget (docs/SKYBOX_PERF.md; measure with `python sky_review.py budget <vmap>`): about 2 M. The stock banyans have one LOD
of 4.5-25 k triangles each and a baked (bakelighting 1) prop becomes unique world geometry, so 1,650 of them were 16.1 M triangles
and 417 MB of vertex data. Full 3D banyans now stand only in the front band (shell distance < FRONT_E, seen from 500-2000 units),
small ones in the middle band only where a ground player can see their crown; everything else is 8-triangle tree cards.

Overhaul 5 (walled valley, docs/SKYBOX_PERF.md "Overhaul 5"): the banyans are written as our LOD'd copies (tools/lod_banyan.py) where
the addon has them; no large banyans in the front band; ground sight now looks over the ring wall (layout RING / RING_H, or the
approved LEAD A polygon) from eyes inside the ring and the landable karst crowns; the karst towers outside the ring (KARST_SKY: K5,
K7, K8) are built here, moved out past the shell along their bearing, with stock rock-wall scree; stock temple silhouettes
(aztec_skybox_bldg_*) stand on the plain to the north and east. Budget: 1.66 M triangles at LOD0, about 1.09 M drawn with the copies'
LODs at the nearest helicopter (sky_review.py budget), against 1.93 M before.

usage: make_sky.py [<template skybox .vmap> [<out .vmap>]] [--no-check]
  template  default ../out/sky_template.vmap; if it is missing it is copied from the user's mg_trenchwarfare skybox map
            (C:/source1/links/content_addons/mg_trenchwarfare/maps/mg_trenchwarfare_3dskybox.vmap): that map already has
            mapUsageType skybox, the sky_camera (scale 16), a light_environment and an env_sky. Its generated ring (vis group
            tw_sky: terrain + poplars) is dropped; anything else in it is kept.
  out       default ../out/addon/maps/mg_monsoon_3dskybox.vmap  (the main map's skybox_reference points at this name)
Re-runs replace only the vis group mv_sky (toolkit.json "skybox"). Then runs check_mesh.py on the result and writes ../out/sky.json
(for the default out; <out>.sky.json beside any other out).

The ring starts under the main terrain's edge (layout TERRAIN_X / TERRAIN_Y, not the play space) so there is no gap between
the terrain mesh and the sky shell; trees and towers only stand beyond the sky shell (nothing a helicopter can reach is in
the skybox: skybox geometry draws behind everything).
"""
import os, sys, json, math, shutil, subprocess
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dmx, vmaplib, vmesh
from vmaplib import ent
from dmx import T_STRING
import layout as LY
import make_skybox as MS
import mv_vista as VI                                      # the composed big views (MV_VISTA=0: off)
from noise import fbm

CONF = json.load(open(os.path.join(HERE, 'toolkit.json'))).get('skybox', {})
GROUP = CONF.get('group', 'mv_sky')
SEED = CONF.get('seed', 1968)
NS = CONF.get('noise_seed', 0) if CONF.get('noise_seed') is not None else SEED
K = MS.K
TRENCH_SKY = 'C:/source1/links/content_addons/mg_trenchwarfare/maps/mg_trenchwarfare_3dskybox.vmap'
OLD_GROUPS = ('tw_sky',)                                   # generated content of the template's own project
GROUND = 'materials/de_ancient/hr_ancient_blend_groundgrass01-groundgrass02-wet.vmat'      # all green: the far hills are jungle
ROCK = 'materials/de_ancient/hr_ancient_blend_groundrock01-groundmoss02-wet-b.vmat'        # the karst blend of the main map
AZ = 'models/props/de_aztec/hr_aztec/aztec_foliage/'
NEAR = [AZ + 'hr_aztec_banyan_medium_01.vmdl', AZ + 'hr_aztec_banyan_medium_02.vmdl', AZ + 'hr_aztec_banyan_medium_03.vmdl',
        AZ + 'hr_aztec_banyan_large_01.vmdl', AZ + 'hr_aztec_banyan_small_01.vmdl', AZ + 'hr_aztec_banyan_small_02.vmdl']
# front band: mostly medium, some small. Overhaul 5: no large (24.8 k at LOD0, its copy's LOD1 only from 1,440 u) and fewer
# medium_03 (its copy has one LOD): was [3, 3, 3, 1.5, 2, 2]
NEAR_W = [3, 3, 1.5, 0, 2.5, 2.5]
SMALL = [AZ + 'hr_aztec_banyan_small_01.vmdl', AZ + 'hr_aztec_banyan_small_02.vmdl']
SB = 'models/props/de_aztec/hr_aztec/aztec_skybox/'
# Aztec skybox tree cards: one alpha-tested plane each (8 triangles, world size 450-1200 tall, two-sided material), turned to face the play space
CARDS = [SB + 'aztec_skybox_tree_card_cluster_01.vmdl', SB + 'aztec_skybox_tree_card_cluster_02.vmdl', SB + 'aztec_skybox_tree_card_large_01.vmdl',
         SB + 'aztec_skybox_tree_card_med_01.vmdl', SB + 'aztec_skybox_tree_card_med_02.vmdl', SB + 'aztec_skybox_tree_card_med_03.vmdl',
         SB + 'aztec_skybox_tree_card_small_01.vmdl', SB + 'aztec_skybox_tree_card_small_02.vmdl']
CARDS_W = [2, 2, 2, 2, 1.5, 1.5, 1, 1]
CARD_H = [959.0, 976.0, 1212.0, 972.0, 687.0, 694.0, 454.0, 666.0]   # their heights: a card is scaled to a drawn height, not by a factor
# drawn tree heights (world units) the cards and small banyans keep to, so the tree line stays where the banyans had it and the karst
# bases stay in view: medium banyans (590-1075 x 0.9-1.35) up to MID_E, small ones (400-610 x 0.9-1.35) further out
CARD_HT_MID, CARD_HT_FAR = (600.0, 950.0), (380.0, 700.0)
CARD_TINT = '210 214 200'      # the cards' texture is lighter than the banyans' (mean 77 85 48 against 63 72 41) and their trunks pale
# Not used: Aztec's underbrush card clusters (aztec_skybox_underbrush_combined_*). They are scattered undergrowth draped over Aztec's own
# slopes (tilted lines and sheets, out/review/sky/underbrush_models.png); set on these hills, parts float, and seen edge-on they showed as
# a dark hedge line in mid-air (candidates v3-v5, CT view).
# skybox palms are modelled at skybox scale already (31 units = 500 world units): placed at scale ~0.7, not / 16 (they were 30 units tall before)
PALMS = ['models/props/de_dust/hr_dust/foliage/palm_tree_skybox_01.vmdl', 'models/props/de_dust/hr_dust/foliage/palm_tree_skybox_02.vmdl']
# bands by distance past the sky shell (world units)
FRONT_E, FRONT_STEP = 900.0, 560.0         # full banyans: seen from 500-2000 units, where their 10-25 k triangles are 5-40 px^2 each
MID_E = 2600.0                             # small banyans (crown visible from the ground) among the cards up to here
CARD_E0, CARD_E1, CARD_STEP = 450.0, 9000.0, 360.0   # the old tree grid and densities (CARD_DENS), from between the front banyans out
CARD_DENS = ((2200.0, 0.85), (5000.0, 0.42), (1e9, 0.16))
SMALL_SHARE = 0.10                         # share of middle-band card spots that get a small banyan instead (if seen from the ground)
FRONT_CROWN = 650.0                        # the part of a front banyan that must show over the ring wall (medium: 590-1075 u x 0.9-1.35)
HALF = (float(LY.TERRAIN_X), float(LY.TERRAIN_Y))          # the ring meets the terrain mesh, which runs past the play space
# nothing of the skybox stands inside the sky shell, nor over the main terrain mesh (it would draw over a skybox tree's foot: the main
# map draws over the skybox whatever the depth), with 256 u for a crown's overhang
SHELL = (max(float(LY.SKY_X), HALF[0] + 256.0), max(float(LY.SKY_Y), HALF[1] + 256.0))
# ---- overhaul 5 (track K): the walled valley. The ring wall (layout RING / RING_H / MOAT_W once track W publishes them; until then the
# approved LEAD A polygon of docs/OVERHAUL_5.md 4.2) hides most of the outside from the ground. Skybox content still stands only
# beyond the sky shell: the helicopter box (layout AIR_*, a rectangle) reaches past the moat everywhere, 3.4 k u past it at the
# chamfered corners, and anything a helicopter can fly past must not be skybox (it would draw behind the walls it stands in front of).
RING = [tuple(float(v) for v in p) for p in getattr(LY, 'RING', [(-5800, -1500), (-3000, -4600), (5600, -4600), (5600, 1500), (3000, 4600), (-5800, 4600)])]
RING_H = float(getattr(LY, 'RING_H', 640.0))               # wall top over the highest ground of its run (mv_khmer.wall_run)
MOAT_W = float(getattr(LY, 'MOAT_W', 600.0))
# karst towers outside the ring: built in the skybox instead of the main map (OVERHAUL_5 4.4), moved out along their bearing past the
# shell (all three stand inside the helicopter box today)
KARST_SKY = tuple(getattr(LY, 'KARST_SKY', (5, 7, 8)))
# Angkor plain beyond the jungle: stock Aztec / Ancient skybox temple silhouettes (front side measured from their meshes: bldg_a -y,
# bldg_b and bldg_c +x), to the north and east as OVERHAUL_5_STOCK.md 3.11; (model, front, bearing deg, distance past the shell, drawn height)
BLDG = SB + 'aztec_skybox_bldg_%s_01.vmdl'
TEMPLES = [(BLDG % 'a', '-y', 62.0, 2600.0, 1000.0), (BLDG % 'b', '+x', 34.0, 3300.0, 1150.0), (BLDG % 'a', '-y', 104.0, 3900.0, 1250.0),
           (BLDG % 'b', '+x', 12.0, 4600.0, 1350.0), (BLDG % 'c', '+x', 47.0, 6800.0, 1600.0)]
BLDG_H = {'a': 658.0, 'b': 694.0, 'c': 1215.0}              # model heights (sky_cache meshes, z range)
ROCKWALL = SB + 'aztec_skybox_rockwall_01.vmdl'            # 675 x 217 x 194, front +y: a scree band round the moved karst feet
# the main map's sun and sky (make_map.py stage 2), so the horizon is lit like the valley. Round 6 J2 (V3 + V19): both read
# tools/mv_env.py (MV_SKY / MV_SUN presets, MV_ENV_V3 colour family), so they cannot drift apart; the defaults are the round-5 sun and
# sky: pitch 28 / yaw 205, brightness 1.9, sky_overcast_01 tinted 226 206 180 x 1.05 (the ambient colour is V3's)
import mv_env
ENV = mv_env.env()
SUN = dict(angles=tuple(float(v) for v in ENV['sun']['angles']), color=ENV['sun']['color'], brightness=ENV['sun']['brightness'],
           skycolor=ENV['sun']['skycolor'], skyintensity=ENV['sun']['skyintensity'])
SKY = dict(ENV['sky'])
# perf A10 (PERF_REPORT 21 Dec 2026): the skybox world is all static (every prop baked, disableshadows 1; terrain and karst meshes baked),
# so its sun needs no runtime light. MV_SKY_SUN picks how the template's Stationary sun (directlight 3: dynamic direct light, baked
# shadows) is written:
#   static   (default) directlight 1, Static: direct light and shadows both baked into the skybox lightmap, no runtime sun light or shadow
#            map in the skybox at all. castshadows stays 1, so the karst towers and the hills still bake their shadows onto the far
#            terrain (castshadows 0 would drop those from the bake too). Lost: the sun's dynamic specular glint, at 1/16 scale behind haze.
#   noshadow castshadows 0, directlight 3 as before (the report's literal A10: no runtime shadow, and no baked cast shadows either)
#   keep     the template's sun as it is (directlight 3, castshadows 1: before 22 Dec 2026)
SKY_SUN = os.environ.get('MV_SKY_SUN', 'static')
SUN_MODE = {'static': dict(directlight='1', castshadows='1'), 'noshadow': dict(castshadows='0'), 'keep': {}}[SKY_SUN]


def set_key(ep, k, v):
    a = ep.attr(k)
    if a is not None: a[2] = str(v)
    else: ep.attrs.append([k, T_STRING, str(v)])


def retune_lights(d):
    n = 0
    for c in d.root.get('world').get('children'):
        if c.type != 'CMapEntity': continue
        ep = c.get('entity_properties'); cls = ep.get('classname')
        if cls == 'light_environment':
            c.attr('angles')[2] = SUN['angles']
            for k in ('color', 'brightness', 'skycolor', 'skyintensity'): set_key(ep, k, SUN[k])
            for k, v in SUN_MODE.items(): set_key(ep, k, v)              # perf A10 (MV_SKY_SUN)
            n += 1
        elif cls == 'env_sky':
            for k, v in SKY.items(): set_key(ep, k, v)
            n += 1
    return n


def karst(kx, ky, r, h, seed, z0, n_th=28, n_t=10):
    """a far limestone tower at 1/16 scale: fluted polar sheet with a domed, mossy crown (mv_terrain.karst_mesh, simplified)"""
    if os.environ.get('MV_KARST_V2', '1') != '0':           # round 7 A: the main map's storeyed limestone (tools/mv_karst.py); 0 = the plain bullet below
        import mv_karst
        return mv_karst.sky(kx, ky, r, h, seed, z0, n_th, n_t, back_cull, GROUP, K)
    th = np.linspace(0, 2 * np.pi, n_th, endpoint=False); t = np.linspace(0, 1, n_t + 1)
    TH, Tt = np.meshgrid(th, t, indexing='ij')
    prof = 1.0 - 0.20 * Tt + 0.08 * np.exp(-((Tt - 0.5) / 0.22) ** 2) - 0.22 * np.clip((Tt - 0.7) / 0.3, 0, 1) ** 2
    lumps = fbm(np.cos(TH) * 1.6 + seed, np.sin(TH) * 1.6, Tt * 1.4, 3, seed=60 + seed)
    flutes = fbm(np.cos(TH) * 6.5, np.sin(TH) * 6.5 + seed, Tt * 1.2, 3, seed=65 + seed)
    rad = np.maximum(r * prof * (1.0 + 0.13 * lumps + 0.10 * flutes), r * 0.3)
    zz = z0 + h * Tt
    zz[:, -1] += 0.10 * h * (0.5 + 0.5 * np.sin(th * 3 + seed)) * (0.6 + 0.4 * lumps[:, -1])
    X = kx + rad * np.cos(TH); Y = ky + rad * np.sin(TH)
    idx = np.arange(n_th * (n_t + 1)).reshape(n_th, n_t + 1)
    verts = np.stack([X.ravel(), Y.ravel(), zz.ravel()], 1)
    faces = []
    for i in range(n_th):
        i2 = (i + 1) % n_th
        for j in range(n_t):
            faces.append([idx[i, j], idx[i2, j], idx[i2, j + 1], idx[i, j + 1]])
    ci = len(verts); verts = np.vstack([verts, [kx, ky, zz[:, -1].mean() + 0.04 * h]])
    for i in range(n_th):
        faces.append([idx[i, n_t], idx[(i + 1) % n_th, n_t], ci])
    a, b, c = verts[faces[0][0]], verts[faces[0][1]], verts[faces[0][2]]
    if np.cross(b - a, c - a) @ np.array([a[0] - kx, a[1] - ky, 0.0]) < 0: faces = [f[::-1] for f in faces]
    moss = np.clip(0.35 + 0.5 * (1 - Tt.ravel()) + 0.3 * lumps.ravel(), 0, 1)
    moss[idx[:, -1]] = 0.95
    moss = np.concatenate([moss, [1.0]])
    faces = back_cull(verts, faces, n_th, n_t)
    used = sorted(set(v for f in faces for v in f)); remap = {v: i for i, v in enumerate(used)}
    verts = verts[used]; moss = moss[used]; faces = [[remap[v] for v in f] for f in faces]
    pa = np.zeros((len(verts), 4)); pa[:, 0] = moss; pa[:, 2] = 0.0      # overhaul 6 W6: z is the WETNESS amount (the sky karst is dry rock)
    ti = np.ones((len(verts), 4)); ti[:, :3] = (0.62 + 0.20 * moss)[:, None]              # hazy and dark: silhouettes
    m = vmesh.polymesh_open(verts / K, faces, [ROCK] * len(faces), scale=0.5 / K, paint=pa, tint=ti)
    vmesh.mesh_node(m, GROUP, bake=True, shadows=True, smoothing=70.0)
    return sum(len(f) - 2 for f in faces)


# where anyone can be: helicopters up to their hard wall (layout AIR_* + AIR_HARD; 600 before overhaul 5), players on the ground below
HARD = float(getattr(LY, 'AIR_HARD', 600))
VIEW_BOX = np.array([[x, y, z] for x in (-(LY.AIR_X + HARD), LY.AIR_X + HARD) for y in (-(LY.AIR_Y + HARD), LY.AIR_Y + HARD) for z in (-200.0, LY.AIR_Z + HARD)])


def back_cull(verts, faces, n_th, n_t):
    """drop the tower's back: the longest run of theta columns whose side quads all face away from every corner of VIEW_BOX (a convex
    box: a face no corner sees is seen from nowhere in it). The crown (seen from helicopters above) stays whole; one contiguous run keeps
    the mesh a single open sheet with no pinch vertex."""
    def seen(f):
        p = verts[f]; c = p.mean(0); n = np.cross(p[1] - p[0], p[2] - p[0])
        return bool(((VIEW_BOX - c) @ n > 0).any())
    hidden = [not any(seen(faces[i * n_t + j]) for j in range(n_t)) for i in range(n_th)]
    if all(hidden) or not any(hidden): return faces
    best, start = (0, 0), None
    for k in range(2 * n_th):                       # longest circular run of hidden columns
        if hidden[k % n_th]:
            if start is None: start = k
            if n_th > k - start + 1 > best[0]: best = (k - start + 1, start)
        else: start = None
    drop = set((best[1] + k) % n_th for k in range(best[0]))
    return [f for i in range(n_th) if i not in drop for f in faces[i * n_t:(i + 1) * n_t]] + faces[n_th * n_t:]


MS_RING = 30720.0


def in_ring(x, y, poly=None):
    """bool array: (x, y) inside the ring polygon (even-odd rule)"""
    poly = RING if poly is None else poly
    x = np.asarray(x, float); y = np.asarray(y, float); c = np.zeros(np.broadcast(x, y).shape, bool)
    for (xi, yi), (xj, yj) in zip(poly, poly[-1:] + poly[:-1]):
        c ^= ((yi > y) != (yj > y)) & (x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi)
    return c


def ring_dist(x, y, poly=None):
    """signed distance to the ring wall's centre line: > 0 outside the ring, < 0 inside"""
    poly = RING if poly is None else poly
    x = np.asarray(x, float); y = np.asarray(y, float); best = np.full(np.broadcast(x, y).shape, 1e18)
    for a, b in zip(poly, poly[1:] + poly[:1]):
        abx, aby = b[0] - a[0], b[1] - a[1]
        t = np.clip(((x - a[0]) * abx + (y - a[1]) * aby) / (abx * abx + aby * aby), 0, 1)
        best = np.minimum(best, np.hypot(x - a[0] - t * abx, y - a[1] - t * aby))
    return np.where(in_ring(x, y, poly), -best, best)


def wall_tops(step=64.0):
    """the ring wall as pieces (a, b, top z, open below z): a sight line crossing a piece passes over its top or under `open below`.
    With layout's walls (track W: wall_runs / wall_bays) each bay has its own top; a blind gopura or a karst tower in the line is taken as
    wall of the neighbouring height (the real gopura is taller, the rock much taller); a water gate is open under its arch, up to
    WATER_GATE_CLEAR over the water. Without them: each side RING_H over its highest ground."""
    out = []
    if hasattr(LY, 'wall_runs') and hasattr(LY, 'wall_bays'):
        for run in LY.wall_runs():
            if run['kind'] != 'ring': continue
            a = np.array(run['a'], float); b = np.array(run['b'], float); u = (b - a) / np.linalg.norm(b - a)
            bays = LY.wall_bays(run['a'], run['b'], run['H'], run['T'], run['gaps'], ext=run.get('ext', 0.0))
            for t0, t1, zb, zt in bays: out.append((tuple(a + u * t0), tuple(a + u * t1), zt, -1e9))
            for g0, g1, nm in run['gaps']:
                ts = np.linspace(g0, g1, 9); gx, gy = a[0] + u[0] * ts, a[1] + u[1] * ts
                top = float(LY.height(gx, gy).max()) + RING_H
                wz = LY.UPPER_WATER_Z if gx.mean() < LY.FALL_X else LY.WATER_Z
                low = wz + float(getattr(LY, 'WATER_GATE_CLEAR', 150.0)) if 'ring_w' == nm or 'ring_e' == nm else -1e9
                out.append((tuple(a + u * g0), tuple(a + u * g1), top, low))
        return out
    for a, b in zip(RING, RING[1:] + RING[:1]):
        n = max(2, int(math.hypot(b[0] - a[0], b[1] - a[1]) / step) + 1); t = np.linspace(0, 1, n)
        out.append((a, b, float(LY.height(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t).max()) + RING_H, -1e9))
    return out


def eye_points():
    """ground eyes 64 u over the ground: every 400 u along a line 300 u inside the ring wall, a 1,600-u grid inside the ring, and the
    landable karst crowns (layout KARST_LANDABLE: a player standing on one sees furthest over the wall)"""
    pts = []
    for a, b in zip(RING, RING[1:] + RING[:1]):
        L_ = math.hypot(b[0] - a[0], b[1] - a[1])
        for t in np.arange(0.0, 1.0, 400.0 / L_):
            pts.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    P = np.array(pts, float)
    for _ in range(3):                                        # push each point 300 u inward (along the distance gradient)
        d0 = ring_dist(P[:, 0], P[:, 1]); gx = (ring_dist(P[:, 0] + 8, P[:, 1]) - d0) / 8; gy = (ring_dist(P[:, 0], P[:, 1] + 8) - d0) / 8
        n = np.hypot(gx, gy) + 1e-9; P = P - np.column_stack([gx / n, gy / n]) * (d0 + 300.0)[:, None]
    gx = np.arange(-LY.MAP_X + 800, LY.MAP_X, 1600.0); gy = np.arange(-LY.MAP_Y + 800, LY.MAP_Y, 1600.0)
    grid = np.array([(a, b) for a in gx for b in gy], float); grid = grid[in_ring(grid[:, 0], grid[:, 1])]
    P = np.vstack([P, grid]); P = P[ring_dist(P[:, 0], P[:, 1]) < -100.0]
    V = np.column_stack([P, LY.height(P[:, 0], P[:, 1]) + 64.0])
    crowns = [(kx, ky, float(LY.height(np.array([kx]), np.array([ky]))[0]) + kh + 64.0) for (kx, ky, kr, kh, ks) in getattr(LY, 'KARST_ALL', LY.KARST)
              if ks in getattr(LY, 'KARST_LANDABLE', ()) and ks not in KARST_SKY]
    return np.vstack([V, np.array(crowns, float).reshape(-1, 3)])


def ground_sight(height, step=128.0, walls=True):
    """visible(x, y, z) -> bool array: is the point seen from any ground eye (eye_points) over the terrain (the main map's ground inside
    the terrain edge, the skybox ring outside) and, with walls, over the ring wall (its top on the side the sight line crosses)?
    Gates are taken as closed (their towers and lintels are solid; the water gates are open only to about 150 u over the water)."""
    from scipy.ndimage import map_coordinates
    R = MS_RING + 512
    xs = np.arange(-R, R + 1, step); X, Y = np.meshgrid(xs, xs, indexing='ij')
    inside = (np.abs(X) <= HALF[0]) & (np.abs(Y) <= HALF[1])
    G = np.where(inside, LY.ground_low(np.clip(X, -HALF[0], HALF[0]), np.clip(Y, -HALF[1], HALF[1])), height(X, Y))
    V = eye_points()
    tops = wall_tops() if walls else []
    def g(px, py): return map_coordinates(G, [(px + R) / step, (py + R) / step], order=1, mode='nearest')
    def visible(x, y, z):
        x = np.atleast_1d(x); y = np.atleast_1d(y); z = np.atleast_1d(z)
        out = np.zeros(len(x), bool)
        t = np.linspace(0.04, 0.98, 48)[None, :]
        for i in range(len(x)):
            px = V[:, 0:1] + (x[i] - V[:, 0:1]) * t; py = V[:, 1:2] + (y[i] - V[:, 1:2]) * t; pz = V[:, 2:3] + (z[i] - V[:, 2:3]) * t
            ok = (pz > g(px.ravel(), py.ravel()).reshape(px.shape) + 8).all(1)
            dx, dy, dz = x[i] - V[:, 0], y[i] - V[:, 1], z[i] - V[:, 2]
            for a, b, top, low in tops:                         # the sight line's crossing with each wall piece, if any
                ex, ey = b[0] - a[0], b[1] - a[1]; den = dx * ey - dy * ex
                with np.errstate(divide='ignore', invalid='ignore'):
                    tt = ((a[0] - V[:, 0]) * ey - (a[1] - V[:, 1]) * ex) / den
                    ss = ((a[0] - V[:, 0]) * dy - (a[1] - V[:, 1]) * dx) / den
                cross = (np.abs(den) > 1e-9) & (tt > 0) & (tt < 1) & (ss >= 0) & (ss <= 1)
                zc = V[:, 2] + dz * tt
                ok &= ~cross | (zc > top) | (zc < low)
            out[i] = ok.any()
        return out
    return visible


def face_play(x, y):
    """yaw (deg) that turns a card's face (local +y; the card is the model's x-z plane) towards the nearest point of the play space"""
    qx = np.clip(x, -LY.MAP_X, LY.MAP_X); qy = np.clip(y, -LY.MAP_Y, LY.MAP_Y)
    return math.degrees(math.atan2(-(qx - x), qy - y))


def prop(model, x, y, z, yaw, sc, color='255 255 255'):
    t = ent('prop_static', (x / K, y / K, z / K), (0, yaw, 0), group=GROUP, model=model, rendercolor=color,
            skin='default', solid='0', bakelighting='1', disableshadows='1', lodlevel='-1', baketoworld='0', rendertocubemaps='1')
    t.attr('scales')[2] = (sc, sc, sc)


# ---------------------------------------------------------------- round 6 J2 (V4): horizon life
# A battle valley with nothing alive on its horizon (VIS_HUNT_B V6 / V7a, hunt A V3). Skybox only, all non-solid:
#   smoke     SMOKE: 5 stock smoke columns on the plain and the far ridge, all on the side away from the sun (mv_env sun bearing +- 70
#             deg: backlit smoke against the bright sky washes out), two of them dark (burning) over a stock fire at their foot. At the
#             skybox's 16x a smokestack becomes a column a kilometre or two high, fogged by distance (VIS_HUNT_B V7a).
#   mist      rings of soft cards round the karst towers at 45-65 % of their height, the Ha Long look (cloud wrapped round the middle
#             of the limestone, tops showing above): 3-5 arcs a tower, only on the side the map sees, nearest towers first
#   clouds    one low band of soft cards along the far hills (the ground there + 700 to 1,500 u), with gaps
#   cap       MIST_CAP + CLOUD_CAP = 120 cards (an arc of 6 quads is one card); translucent overdraw is bounded by it
# Material: materials/mv/sky/mv_sky_mist.vmat and mv_sky_cloud.vmat, csgo_unlitgeneric translucent (F_BLEND_MODE 1), fog on, no
# collision (the waterfall sheets' form, seen in game), coloured by mv_env's mist colour (the fog's hue, lighter), textures
# generated here (fBm wisps in a soft band) into the addon the skybox map is written to (<addon>/maps/<out>).
# Switches: MV_SKY_V4=0 (all), MV_SKY_SMOKE=0, MV_SKY_MIST=0, MV_SKY_CLOUDS=0. Not seen in game: the particles' fill cost at both
# bases (cl_showfps) and whether stock smoke reads at 16x are in-game checks.
SKY_MAT = {'mist': 'materials/mv/sky/mv_sky_mist.vmat', 'cloud': 'materials/mv/sky/mv_sky_cloud.vmat'}
SMOKE_FX = {'grey': 'particles/ambient_fx/ambient_smokestack.vpcf', 'italy': 'particles/maps/cs_italy/italy_smokestack.vpcf',
            'dark': 'particles/burning_fx/barrel_burning_engine_smoke_dark.vpcf', 'fire': 'particles/burning_fx/env_fire_large.vpcf'}
# (bearing offset from the anti-sun direction, distance past the shell, smoke kind, fire at its foot)
SMOKE = ((-62.0, 2600.0, 'dark', True), (-30.0, 7200.0, 'grey', False), (4.0, 3400.0, 'dark', True), (33.0, 9800.0, 'italy', False),
         (66.0, 5400.0, 'grey', False))
MIST_CAP, CLOUD_CAP, MIST_MIN_H = 84, 36, 1600.0


def _on(name):
    return os.environ.get(name, '1') != '0'


def sky_materials(addon):
    """write the mist and cloud textures and vmats into addon -> files written"""
    from PIL import Image
    d = os.path.join(addon, 'materials', 'mv', 'sky'); os.makedirs(d, exist_ok=True)
    W_, H_ = 512, 128
    u = np.linspace(0, 1, W_)[None, :]; v = np.linspace(0, 1, H_)[:, None]
    files = []
    for kind, (amax, lump, seed) in (('mist', (0.75, 0.45, 71)), ('cloud', (0.80, 0.60, 73))):
        n = fbm(np.cos(u * 2 * np.pi) * 2.0 + v * 0.0, np.sin(u * 2 * np.pi) * 2.0, v * 2.5, 4, seed=seed)       # tiles across u
        band = np.sin(np.pi * np.clip(v + 0.18 * lump * n, 0, 1)) ** 1.6                    # soft top and bottom, wavy edges
        if kind == 'cloud': band = band * (0.6 + 0.4 * np.clip(1.0 - v * 1.2, 0, 1))         # denser at the top: a cloud deck's flat base below
        a = np.clip(band * (0.55 + lump * n) * amax / 0.8, 0, 1)
        a = a * (np.sin(np.pi * u) ** 0.6)                                                   # each arc fades out at its ends
        Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8), 'L').save(os.path.join(d, 'mv_sky_%s_trans.png' % kind))
        c = np.clip(0.92 + 0.08 * n, 0, 1)[..., None] * np.ones(3)
        Image.fromarray((c * 255).astype(np.uint8), 'RGB').save(os.path.join(d, 'mv_sky_%s_color.png' % kind))
        t = ENV['mist']
        txt = ('// mg_monsoon 3D skybox %s cards (tools/make_sky.py V4, AI-generated): unlit, translucent, fog on, no collision; tint = '
               'mv_env mist (sky %s)\nLayer0\n{\n\tshader "csgo_unlitgeneric.vfx"\n\tF_BLEND_MODE 1\n\tg_bFogEnabled 1\n'
               '\tTextureColor "materials/mv/sky/mv_sky_%s_color.png"\n\tTextureTranslucency "materials/mv/sky/mv_sky_%s_trans.png"\n'
               '\tg_vColorTint "[%.3f %.3f %.3f 0.000]"\n\tAttributes\n\t{\n\t\tmapbuilder.nonsolid "1"\n\t}\n}\n') % (
                   kind, ENV['sky_key'], kind, kind, t[0], t[1], t[2])
        open(os.path.join(addon, SKY_MAT[kind].replace('/', os.sep)), 'w', newline='\n').write(txt)
        files += [SKY_MAT[kind], 'materials/mv/sky/mv_sky_%s_color.png' % kind, 'materials/mv/sky/mv_sky_%s_trans.png' % kind]
        vmesh.TEX_SIZE[SKY_MAT[kind]] = (W_, H_)
    return files


def _arc(cx, cy, R, a0, a1, z0, z1, mat, nseg=6, inward=False):
    """an open arc strip round (cx, cy), radius R (world), angles a0..a1 (rad), z0..z1, faces outward (inward: toward the centre); 1/16 scale mesh, non-solid,
    vis-excluded, unbaked, no shadows; u across the arc 0..1, v 0 at the top -> quads"""
    th = np.linspace(a0, a1, nseg + 1)
    V_ = [(cx + R * math.cos(t), cy + R * math.sin(t), z) for z in (z0, z1) for t in th]
    n = nseg + 1; F_ = []; UV = []
    for i in range(nseg):
        F_.append([i, i + 1, n + i + 1, n + i]); UV.append([(i / nseg, 1.0), ((i + 1) / nseg, 1.0), ((i + 1) / nseg, 0.0), (i / nseg, 0.0)])
    P = np.array(V_, float)
    a, b, c = P[F_[0][0]], P[F_[0][1]], P[F_[0][2]]
    if (np.cross(b - a, c - a) @ np.array([a[0] - cx, a[1] - cy, 0.0]) < 0) != inward:
        F_ = [f[::-1] for f in F_]; UV = [u_[::-1] for u_ in UV]
    m = vmesh.polymesh_open(P / K, F_, [mat] * len(F_), uvs=UV)
    vmesh.mesh_node(m, GROUP, bake=False, shadows=False, visexclude=True, physics='none')
    return len(F_)


def _rock_hit(towers, cx, cy, R, a0, a1, z0, z1, own=None, n=25):
    """review of round 6 J2: True if the arc (cx, cy, R, a0..a1, z0..z1) passes inside any karst tower's rock (but `own`): the tower's
    radius at that height is karst()'s profile x 1.12 (its lumps and flutes add at most 1.108, sampled over seeds 100-140 / 200-240) +
    24 u. A translucent card through opaque rock shows a hard seam where it enters the rock (gen-8 review: 32 of 90 mist arcs crossed a
    neighbouring tower of their group, 12 of 30 cloud cards a tower in the band). MV_SKY_CARD_CLEAR=0: no test (the builder's cards)"""
    th = np.linspace(a0, a1, n); X = cx + R * np.cos(th); Y = cy + R * np.sin(th)
    for (x, y, r, h, tz0) in towers:
        if own is not None and (x, y) == own: continue
        if z1 < tz0 or z0 > tz0 + 1.1 * h: continue
        d = np.hypot(X - x, Y - y)
        if d.min() > r * 1.12 + 24.0: continue
        tt = np.clip((np.array([z0, (z0 + z1) / 2, z1]) - tz0) / h, 0.0, 1.0)
        prof = 1.0 - 0.20 * tt + 0.08 * np.exp(-((tt - 0.5) / 0.22) ** 2) - 0.22 * np.clip((tt - 0.7) / 0.3, 0, 1) ** 2
        if d.min() < r * float(prof.max()) * 1.12 + 24.0: return True
    return False


def horizon_life(towers, height, shell_dist, blocked, gz, addon):
    """V4 (see above) -> stats dict"""
    st = dict(smoke=[], fires=0, mist_cards=0, mist_towers=0, cloud_cards=0, quads=0, materials=[], rock_skipped=0)
    if not _on('MV_SKY_V4'): return dict(off=True)
    clear_on = _on('MV_SKY_CARD_CLEAR')
    if (_on('MV_SKY_MIST') or _on('MV_SKY_CLOUDS')) and not VI.on('MIST'): st['materials'] = sky_materials(addon)
    anti = math.radians(ENV['sun_bearing'] + 180.0)
    if _on('MV_SKY_SMOKE'):
        for off, dist, kind, fire in [q for q in SMOKE if q[2] != 'grey' or not VI.on('THIN')]:
            b = anti + math.radians(off); ux, uy = math.cos(b), math.sin(b); s_ = 1000.0
            while shell_dist(ux * s_, uy * s_) < dist: s_ += 50.0
            for _ in range(20):                                   # off the karst feet and the temple silhouettes
                if not blocked(ux * s_, uy * s_): break
                s_ += 250.0
            x, y = ux * s_, uy * s_; z = gz(x, y)
            ent('info_particle_system', (x / K, y / K, z / K), group=GROUP, targetname='mv_sky_smoke_%d' % len(st['smoke']), effect_name=SMOKE_FX[kind],
                start_active='1')
            if fire:
                ent('info_particle_system', (x / K, y / K, (z + 8.0) / K), group=GROUP, targetname='mv_sky_fire_%d' % st['fires'], effect_name=SMOKE_FX['fire'],
                    start_active='1')
                st['fires'] += 1
            st['smoke'].append(dict(kind=kind, x=round(x), y=round(y), z=round(z), bearing=round(math.degrees(b) % 360), past_shell=round(shell_dist(x, y)), fire=fire))
    rng = np.random.RandomState(SEED + 61)
    if _on('MV_SKY_CLOUDS') and not VI.on('MIST'):
        R = math.hypot(*SHELL) + 6500.0; nb = CLOUD_CAP
        for i in range(nb):
            if rng.rand() < 0.22: continue                       # gaps in the deck
            a0 = 2 * math.pi * i / nb; a1 = a0 + 2 * math.pi / nb * rng.uniform(0.9, 1.25)
            am = (a0 + a1) / 2; rr = R * rng.uniform(0.92, 1.1)
            g = float(height(np.array([rr * math.cos(am)]), np.array([rr * math.sin(am)]))[0])
            zb = g + 700.0 + 300.0 * math.sin(3 * am + 1.1) + rng.uniform(0, 200); hb = rng.uniform(450.0, 800.0)
            if clear_on:                                         # review: off any tower's rock (nudge the ring in or out, else a gap)
                for f_ in (1.0, 0.96, 1.04, 0.92, 1.08):
                    if not _rock_hit(towers, 0.0, 0.0, rr * f_, a0, a1, zb, zb + hb): rr = rr * f_; break
                else:
                    st['rock_skipped'] += 1; continue
            st['quads'] += _arc(0.0, 0.0, rr, a0, a1, zb, zb + hb, SKY_MAT['cloud'], nseg=3, inward=True)     # faces the map
            st['cloud_cards'] += 1
    if _on('MV_SKY_MIST') and not VI.on('MIST'):
        tall = sorted([t for t in towers if t[3] >= MIST_MIN_H], key=lambda t: shell_dist(t[0], t[1]))
        cap = MIST_CAP + (CLOUD_CAP - st['cloud_cards'])
        for (x, y, r, h, z0) in tall:
            if st['mist_cards'] >= cap: break
            face = math.atan2(-y, -x)                              # toward the map
            k_ = min(rng.randint(3, 6), cap - st['mist_cards'])
            for j in range(k_):
                t = rng.uniform(0.45, 0.65)
                prof = 1.0 - 0.20 * t + 0.08 * math.exp(-((t - 0.5) / 0.22) ** 2)
                R = r * prof * 1.3 + 40.0
                c = face + math.radians(-80.0 + 160.0 * (j + rng.uniform(0.2, 0.8)) / k_); span = math.radians(rng.uniform(45.0, 70.0))
                zc = z0 + t * h; hb = h * rng.uniform(0.10, 0.16)
                if clear_on and _rock_hit(towers, x, y, R, c - span / 2, c + span / 2, zc - hb / 2, zc + hb / 2, own=(x, y)):
                    st['rock_skipped'] += 1; continue           # review: the arc would run through a neighbouring tower
                st['quads'] += _arc(x, y, R, c - span / 2, c + span / 2, zc - hb / 2, zc + hb / 2, SKY_MAT['mist'])
                st['mist_cards'] += 1
            st['mist_towers'] += 1
    print('horizon life (V4): %d smoke columns (%s), %d fires, %d mist cards on %d towers, %d cloud cards (%d quads, cap %d); %d cards left out off the rock' % (
        len(st['smoke']), ', '.join('%s %d deg' % (s['kind'], s['bearing']) for s in st['smoke']), st['fires'], st['mist_cards'], st['mist_towers'],
        st['cloud_cards'], st['quads'], MIST_CAP + CLOUD_CAP, st['rock_skipped']))
    return st


def main(argv):
    args = [a for a in argv if not a.startswith('--')]
    src = args[0] if len(args) > 0 else os.path.join(HERE, '..', 'out', 'sky_template.vmap')
    out = args[1] if len(args) > 1 else os.path.join(HERE, '..', 'out', 'addon', 'maps', 'mg_monsoon_3dskybox.vmap')
    if not os.path.exists(src):
        if not os.path.exists(TRENCH_SKY): sys.exit('no sky template: %s (and %s is not there to copy)' % (src, TRENCH_SKY))
        shutil.copyfile(TRENCH_SKY, src); print('sky: template copied from', TRENCH_SKY)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    d = dmx.DMX.load(src)
    vmaplib.init(d, os.path.dirname(out))
    kids = d.root.get('world').attr('children')
    before = len(kids[2])
    kids[2] = [c for c in kids[2] if c.get('customVisGroup', '') not in OLD_GROUPS]
    kept = [c for c in kids[2] if c.get('customVisGroup', '') != GROUP]
    print('sky: template had %d nodes, %d dropped (%s), %d kept: %s' % (before, before - len(kids[2]), ', '.join(OLD_GROUPS), len(kept),
          ', '.join(sorted(set((c.get('entity_properties').get('classname') if c.type == 'CMapEntity' else c.type) for c in kept)))))
    nl = retune_lights(d)
    w = d.root.get('world').attr('mapUsageType')
    assert w is not None and w[2] == 'skybox', 'the template is not a skybox map (mapUsageType %s)' % (w and w[2])
    assert any(c.type == 'CMapEntity' and c.get('entity_properties').get('classname') == 'sky_camera' for c in kept), 'no sky_camera in the template'

    nm, _, _ = MS.build(d, HALF, LY.ground_low, ring=CONF.get('ring', 30720.0), material=GROUND, trees=[], near_trees=[], seed=SEED,
                        group=GROUP, noise_seed=NS, plain=True)
    height, edge_dist = MS.make_height(HALF, LY.ground_low, seed=41 + NS, lerp=True)

    def shell_dist(x, y): return max(abs(x) - SHELL[0], abs(y) - SHELL[1])
    def gz(x, y): return float(height(np.array([x]), np.array([y]))[0])

    # ---- overhaul 5: the karst towers outside the ring (KARST_SKY) as skybox towers, each moved out along its bearing from the map
    # centre until its whole foot (r x 1.3, the flutes and lumps) is 300 u past the shell; a little larger than in the map, since they
    # now stand 1,700-2,600 u further out, and with a scree band of stock rock walls round the foot
    ksky = []
    for (kx, ky, kr, kh, ks) in getattr(LY, 'KARST_ALL', LY.KARST):
        if ks not in KARST_SKY: continue
        r_, h_ = kr * 1.25, max(kh * 1.35, 1200.0); ux, uy = kx / math.hypot(kx, ky), ky / math.hypot(kx, ky); s_ = math.hypot(kx, ky)
        while shell_dist(ux * s_, uy * s_) < r_ * 1.3 + 300.0: s_ += 50.0
        ksky.append((ux * s_, uy * s_, r_, h_, ks))

    vtw = []                                                  # mv_vista: its massifs take the place of these three and of the horizon groups below
    if VI.on('KARST'): ksky = []
    # ---- trees. Front band: full banyans on a 560 grid. Behind and between them: tree cards facing the play space,
    # small banyans where a ground player sees their crown, palms; nothing past CARD_E1. Clearings: the same fbm mask for all.
    global MS_RING
    ring = MS_RING = CONF.get('ring', 30720.0)
    def clearing(x, y): return fbm(x / 3000.0, y / 3000.0, 9.1, 2, seed=45 + NS) < -0.38
    def blocked(x, y):                                    # the moved karst feet and the temple silhouettes keep their ground clear
        return any(math.hypot(x - a, y - b) < r_ * 1.3 + 150.0 for a, b, r_, _, _ in ksky) or \
               any(math.hypot(x - a, y - b) < rr for a, b, rr in temple_feet) or \
               any(math.hypot(x - t[0], y - t[1]) < t[2] * 1.3 + 100.0 for t in vtw)
    temple_feet = []
    for model, front, bear, dist, ht in TEMPLES:
        ux, uy = math.cos(math.radians(bear)), math.sin(math.radians(bear)); s_ = 1000.0
        while shell_dist(ux * s_, uy * s_) < dist: s_ += 50.0
        temple_feet.append((ux * s_, uy * s_, 0.6 * ht * 1512.0 / 658.0))          # 0.6 x the drawn width (about 2.3 x the height)
    if VI.on('KARST'): vtw = VI.towers(shell_dist, temple_feet)
    def spots(step, e0, e1, rs, jit):
        for gx in np.arange(-ring + 300, ring - 300, step):
            for gy in np.arange(-ring + 300, ring - 300, step):
                x = gx + rs.uniform(-jit, jit); y = gy + rs.uniform(-jit, jit); r = rs.rand(4)
                e = shell_dist(x, y)
                if e0 <= e < e1 and not clearing(x, y) and not blocked(x, y): yield x, y, e, r
    used = set(); count = {}
    # overhaul 5: the stock banyans are written as our LOD'd copies (tools/lod_banyan.py, models/mv/foliage_banyan/*: LOD0 the stock mesh,
    # LOD1 at threshold 32 = 461 u at 1080p, so every skybox banyan draws LOD1 or LOD2: the nearest viewer is a helicopter at its hard
    # wall, 700+ u away) where the copy is in the addon; MV_SKY_BANYAN_LODS=0 keeps the stock ones. Placement and every draw are unchanged.
    import lod_banyan as LB
    swap = LB.swap_table() if os.environ.get('MV_SKY_BANYAN_LODS', '1') != '0' else {}
    # round 6 J2 (V16, the "skybox seam"): round 5's mv_tint (R3) gives every in-map tree value 0.94 x (1 +- 8 %) and a small warm /
    # green hue jitter, hashed from its origin, so the near canopy came out darker and greener than its skybox copies just past the
    # shell. The skybox banyans and palms now take the same function (mv_tint.tint_all, family 'tree', read-only), and the cards'
    # CARD_TINT is multiplied by it too (its mean 0.94: about 197 201 188, jittered). MV_SKY_TINT=0: the round-5 colours.
    tint_on = os.environ.get('MV_SKY_TINT', '1') != '0'
    TREE_KINDS = ('banyan front', 'banyan front (heli only)', 'banyan small', 'palm')
    card_rgb = tuple(float(v) for v in CARD_TINT.split())
    tinted = {}
    def tree_tint(x, y, base=(255.0, 255.0, 255.0)):
        import mv_tint as MT
        c = MT.tint_all([dict(fam='tree', x=float(x), y=float(y), z=0.0, h=1000.0, gz=0.0, model='banyan')])[0]
        return '%d %d %d' % tuple(int(round(b * v)) for b, v in zip(base, c))
    def put(kind, model, x, y, z, yaw, sc, color='255 255 255'):
        if tint_on and kind in TREE_KINDS: color = tree_tint(x, y); tinted[kind] = tinted.get(kind, 0) + 1
        elif tint_on and kind == 'card': color = tree_tint(x, y, card_rgb); tinted[kind] = tinted.get(kind, 0) + 1
        model = swap.get(model, model)
        prop(model, x, y, z, yaw, sc, color); used.add(model); count[kind] = count.get(kind, 0) + 1
    wn = np.cumsum(NEAR_W) / sum(NEAR_W); wc = np.cumsum(CARDS_W) / sum(CARDS_W)
    sight = ground_sight(height)
    # overhaul 5: the ring wall hides most of the front band from the ground. A front spot whose crown (ground + FRONT_CROWN) no ground
    # eye sees over the wall gets a small banyan (4.6-5 k triangles, seen only from helicopters, 700+ u away) instead of the medium /
    # large mix (10-25 k); the draws are the same, so the spots do not move
    front = [(x, y, e, r) for x, y, e, r in spots(FRONT_STEP, 90.0, FRONT_E, np.random.RandomState(SEED), 200) if r[0] <= 0.92]
    fvis = sight(np.array([f[0] for f in front]), np.array([f[1] for f in front]), np.array([gz(f[0], f[1]) + FRONT_CROWN for f in front])) if front else []
    for (x, y, e, r), v in zip(front, fvis):
        if v: put('banyan front', NEAR[int(np.searchsorted(wn, r[1] * 0.9999))], x, y, gz(x, y) - 10, r[2] * 360, (0.9 + 0.45 * r[3]) / K)
        else: put('banyan front (heli only)', SMALL[int(r[1] * 2) % 2], x, y, gz(x, y) - 10, r[2] * 360, (1.0 + 0.35 * r[3]) / K)
    cand = []
    for x, y, e, r in spots(CARD_STEP, CARD_E0, CARD_E1, np.random.RandomState(SEED + 11), 120):
        if r[0] <= next(dn for e1, dn in CARD_DENS if e < e1): cand.append((x, y, e, r))
    # small banyans: a share of the middle band's spots, kept only where the crown (ground + 400) shows over the hills and the ring
    # wall from the ground
    mid = [i for i, (x, y, e, r) in enumerate(cand) if FRONT_E <= e < MID_E and r[1] < SMALL_SHARE]
    small = set()
    if mid:
        vis = sight(np.array([cand[i][0] for i in mid]), np.array([cand[i][1] for i in mid]), np.array([gz(cand[i][0], cand[i][1]) + 400.0 for i in mid]))
        small = {i for i, v in zip(mid, vis) if v}
    hidden = len(mid) - len(small)
    if VI.on('THIN'): small = set()                           # 65 small banyans, 900-2,600 u past the shell: cards like their neighbours
    for i, (x, y, e, r) in enumerate(cand):
        z = gz(x, y) - 12
        if i in small:
            put('banyan small', SMALL[int(r[2] * 2) % 2], x, y, z, r[3] * 360, (0.95 + 0.4 * r[2]) / K)
        elif e >= 2200 and r[1] > 0.88:
            put('palm', PALMS[int(r[2] * 2) % 2], x, y, z + 4, r[3] * 360, 0.62 + 0.25 * r[2])
        else:
            k = int(np.searchsorted(wc, r[2] * 0.9999)); lo, hi = CARD_HT_MID if e < MID_E else CARD_HT_FAR
            u = (r[1] * 7.31 + r[3] * 3.7) % 1.0                  # decorrelated from the share / palm draws on r[1]
            put('card', CARDS[k], x, y, z, face_play(x, y) + (r[3] - 0.5) * 40, (lo + (hi - lo) * u) / CARD_H[k] / K, CARD_TINT)
    nt = sum(count.values())
    print('sky trees: %s; %d small-banyan spots hidden from the ground got a card' % (', '.join('%s %d' % kv for kv in count.items()), hidden))

    # ---- karst on the horizon: groups of towers in the hills, taller with distance (they read as silhouettes in the haze)
    nk = 0; ktris = 0; krng = np.random.RandomState(SEED + 7)
    towers = []                                           # (x, y, r, h, z0) of every tower built: the V4 mist rings
    for g in range(0 if VI.on('KARST') else 11):
        ang = 2 * math.pi * (g + krng.uniform(-0.3, 0.3)) / 11
        dist = krng.uniform(1800, 11000)
        cx = (SHELL[0] + dist) * math.cos(ang) * 1.05; cy = (SHELL[1] + dist) * math.sin(ang) * 1.05
        for k in range(krng.randint(2, 5)):
            x = cx + krng.uniform(-1500, 1500); y = cy + krng.uniform(-1500, 1500)
            if shell_dist(x, y) < 900: continue
            r = krng.uniform(380, 760) * (1 + dist / 16000.0); h = krng.uniform(1100, 2300) * (1 + dist / 14000.0)
            z0 = float(height(np.array([x]), np.array([y]))[0]) - 160.0
            ktris += karst(x, y, r, h, 100 + nk, z0); nk += 1; towers.append((x, y, r, h, z0))

    # ---- overhaul 5: the main map's outside towers (KARST_SKY), denser columns than the horizon groups (they are the nearest), with
    # 5-7 stock rock walls (scree, front +y) leaning on the foot, each turned to face out from the tower
    moved = []
    for i, (x, y, r_, h_, ks) in enumerate(ksky):
        # the foot is sunk to the lowest ground under it (r x 1.35) less 60, so no side of the foot shows a gap on the slope
        th = np.linspace(0, 2 * np.pi, 24, endpoint=False)
        z0 = float(height(x + 1.35 * r_ * np.cos(th), y + 1.35 * r_ * np.sin(th)).min()) - 60.0
        ktris += karst(x, y, r_, h_ + (gz(x, y) - z0), 200 + ks, z0, n_th=36, n_t=12); nk += 1
        towers.append((x, y, r_, h_ + (gz(x, y) - z0), z0))
        rs = np.random.RandomState(SEED + 300 + ks)
        for a in np.sort(rs.uniform(0, 360, rs.randint(5, 8))):
            ca, sa = math.cos(math.radians(a)), math.sin(math.radians(a)); px, py = x + ca * r_ * 1.02, y + sa * r_ * 1.02
            sc = rs.uniform(0.9, 1.4)
            put('karst scree', ROCKWALL, px, py, gz(px, py) - 30.0 * sc, math.degrees(math.atan2(-ca, sa)), sc / K, '200 200 190')
        moved.append(dict(seed=ks, x=round(x), y=round(y), r=round(r_), h=round(h_), past_shell=round(shell_dist(x, y))))
    if VI.on('KARST'):
        nk, ktris, towers = VI.build_karst(vtw, height, GROUP, back_cull, lambda x, y, z, ht: put('card', CARDS[0], x, y, z, face_play(x, y), ht / CARD_H[0] / K, CARD_TINT))
    # ---- overhaul 5: Angkor plain. Temple silhouettes beyond the jungle front to the north and east, facing the map, on the lowest
    # ground under their footprint (so no corner hangs over a slope), slightly darkened like the far trees
    temples = []
    for (model, front, bear, dist, ht), (x, y, rr) in zip(TEMPLES, temple_feet):
        k_ = model.split('_bldg_')[1][0]; sc = ht / BLDG_H[k_]
        ux, uy = -x / math.hypot(x, y), -y / math.hypot(x, y)            # towards the map centre
        yaw = math.degrees(math.atan2(ux, -uy)) if front == '-y' else math.degrees(math.atan2(uy, ux))
        th = np.linspace(0, 2 * np.pi, 16, endpoint=False)
        z = float(height(x + 0.55 * rr * np.cos(th), y + 0.55 * rr * np.sin(th)).min()) - 20.0
        put('temple', model, x, y, z, yaw, sc / K, '196 192 180')
        temples.append(dict(model=model.split('/')[-1], x=round(x), y=round(y), height=ht, past_shell=round(shell_dist(x, y))))
    nt = sum(count.values())
    # ---- round 6 J2 (V4): horizon life (smoke columns, base fires, karst mist rings, a low cloud band); MV_SKY_V4=0 leaves it out
    life = horizon_life(towers, height, shell_dist, blocked, gz, os.path.dirname(os.path.dirname(os.path.abspath(out))))
    if VI.ON: life['vista'] = VI.air(towers, height, shell_dist, os.path.dirname(os.path.dirname(os.path.abspath(out))), ENV['mist'], ENV['horizon_far'] if os.environ.get('MV_VISTA_DRAWN', '1') != '0' else ENV['horizon_lin'], GROUP)      # (23 Dec) the sky as it is drawn
    if tint_on: print('sky tint (V16): %s' % ', '.join('%s %d' % kv for kv in tinted.items()))

    nmesh = MS.plain_save(d, out, GROUP, used)
    info = dict(out=os.path.abspath(out), terrain_meshes=nm, karst_towers=nk, karst_triangles=ktris, trees=nt, tree_counts=count,
                small_banyan_spots_hidden=hidden, models=sorted(used), group=GROUP,
                half=HALF, shell=SHELL, lights_retuned=nl, sun_mode=SKY_SUN, mb=round(os.path.getsize(out) / 1e6, 1),
                ring=RING, ring_h=RING_H, karst_moved=moved, temples=temples, front_seen_from_ground=int(sum(1 for v in fvis if v)),
                front_heli_only=int(sum(1 for v in fvis if not v)),
                env=dict(sky=ENV['sky_key'], sun=ENV['sun_key'], v3=ENV['v3'], skycolor=SUN['skycolor'], fog=ENV['fog']),
                tinted=tinted, horizon_life=life)
    print('skybox: %d terrain sheets, %d karst towers (%d triangles), %d trees, %d meshes in the map -> %s (%.1f MB)' % (nm, nk, ktris, nt, nmesh, out, info['mb']))
    # the record: ../out/sky.json for the map's own skybox, <out>.sky.json beside any other output (scratch runs leave the record alone)
    default_out = os.path.abspath(os.path.join(HERE, '..', 'out', 'addon', 'maps', 'mg_monsoon_3dskybox.vmap'))
    sj = os.path.join(HERE, '..', 'out', 'sky.json') if os.path.abspath(out) == default_out else os.path.splitext(out)[0] + '.sky.json'
    if '--no-check' not in argv:
        r = subprocess.run([sys.executable, os.path.join(HERE, 'check_mesh.py'), out], capture_output=True, text=True)
        print(r.stdout.strip() or r.stderr.strip())
        info['check_mesh'] = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr.strip()[-300:]
        if ' 0 bad' not in info['check_mesh']:
            json.dump(info, open(sj, 'w'), indent=1); sys.exit('skybox: check_mesh failed')
    json.dump(info, open(sj, 'w'), indent=1)


if __name__ == '__main__':
    main(sys.argv[1:])
