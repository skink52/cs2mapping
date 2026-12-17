"""mg_monsoon overhaul 5 (track W): Khmer walls, gopuras, breaches, the naga causeway, dressed with the stock hr_aztec kit.

docs/OVERHAUL_5.md 4.2 (layout "LEAD A") and docs/OVERHAUL_5_STOCK.md 3.1-3.3, 3.6, 3.8. Every wall body, gopura body, corner tower,
crumbled breach end and the causeway deck is a WORLD MESH (closed boxes through mv_places.World.shape): only world geometry blocks
vis (cs2-gotchas 212 / 215: prop_static never occludes). The ornament is prop_static from the hr_aztec kit (the props ar_shoots and
de_ancient are built from; all in pak01, nothing downloaded): cornices, copings, pilasters, quoins, arch frames, crowns, crests, relief
tiles, false windows, banyan roots and root curtains, rubble, fallen stones, ferns.

Rules kept here:
  - ornament on a wall or gopura is NOT solid (the world mesh behind it is the collision): nothing on a wall face is a foothold up it;
    ornament fades only where OVERHAUL_5_STOCK 2 says (trims / rails 3000, small dressing 1500, gate ornament and crests never)
  - ground dressing (rocks, rubble piles, ferns) is placed with check=True on the lowest ground under it, so it skips roads, keep-outs
    and anything already there; nothing taller than 40 u stands where a player could climb from it onto a wall
  - breaches: crumbled world-mesh ends 120 u and more high (no jump reaches them) and a player clip over the rubble jambs from 100 u up
  - the ring's two water gates carry a player clip from the river bed to the arch (nobody swims out of the valley)

Wall model frame: a run goes a -> b, t along it, s across it toward the inside (inward normal), z up. Stock model frames (vmdl bounds,
docs/OVERHAUL_5_STOCK.md 2 "Axis note"; the fronts were measured from the S2V exports' face normals, out/scratch_ov5/stock):
trims / frames / crowns / panels face local +y; pilaster_06 faces -y; the 64x64 relief tiles face -x; corner_face_02 faces +x.

Public API (track D builds temple D's C3 / C2 with it):
  wall_run(W, run)                 run = a dict like layout.wall_runs() gives (a, b, H, T, inward, gaps, ext, kind, name)
  gopura(W, run, name, t, kind)    kind 'land' | 'blind' | 'water'
  breach(W, run, t0, t1)
  corner_tower(W, p, u, H, T, kind)
  build(W)                         the ring, the B court, their gates, breaches, corners and the causeway (mv_places.walls())
AI-generated (Claude) for skink52, 18 Dec 2026. Unit tested / generated only (tools/test_walls.py); not compiled, not seen in game.
"""
import math, os, sys
import numpy as np
import vmesh
import layout as L
import mv_terrain as TER

_CREATE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'create'))
if _CREATE not in sys.path: sys.path.append(_CREATE)
import primitives as P

# ---------------------------------------------------------------- materials (shipped de_ancient vmats, OVERHAUL_5_STOCK 2)
WALL = 'materials/de_ancient/hr_ancient_wall_stone_04_grey_wet.vmat'
WALL_MOSS = 'materials/de_ancient/hr_ancient_blend_wall_stone_04_grey-moss-wet-b.vmat'        # blend: vertex paint 1 = moss (layer B)
WALL_RUIN = 'materials/de_ancient/hr_ancient_wall_stone_01_grey_wet.vmat'                      # ring outer face, copings, crumbled ends
WALL_RUIN_MOSS = 'materials/de_ancient/hr_ancient_wall_stone_01_moss_wet.vmat'                 # footings, weirs, breach steps
ROOF = 'materials/de_ancient/hr_ancient_roof_stone_01_grey_color_wet.vmat'
PAVER = 'materials/de_ancient/hr_ancient_ground_paver_01_wet.vmat'
for _m in (WALL, WALL_MOSS, WALL_RUIN, WALL_RUIN_MOSS, ROOF, PAVER): vmesh.TEX_SIZE[_m] = (1024, 1024)     # 256 u a repeat at scale 0.25
SKINS = True             # write material-group names on the stock props (OVERHAUL_5_STOCK 2: names not yet confirmed in game; False = 'default')

# ---------------------------------------------------------------- the stock kit: model -> (lo, hi) vmdl bounds (out/scratch_ov5/stock/ancient/inv_all.json)
AZ = 'models/props/de_aztec/hr_aztec/'
KIT = {
    'cap_256': ('aztec_trims/aztec_wall_04_trims_cap_256', (-128.3, -30.8, -1.1), (128.4, 13.4, 16.6)),
    'cap_128': ('aztec_trims/aztec_wall_04_trims_cap_128', (-64.3, -30.8, -1.1), (64.4, 13.4, 16.6)),
    'style_a_256': ('aztec_trims/aztec_wall_04_trims_style_a_256', (-128.7, -2.9, -1.0), (128.7, 13.9, 96.5)),
    'style_a_128': ('aztec_trims/aztec_wall_04_trims_style_a_128', (-64.7, -2.9, -0.6), (64.7, 13.9, 96.5)),
    'pilaster_06': ('aztec_walls/aztec_wall_02_pilaster_06', (-27.6, -16.6, -132.6), (27.9, 2.9, 1.2)),
    'pilaster_05': ('aztec_walls/aztec_wall_02_pilaster_05', (-26.5, -16.5, -26.9), (27.0, 3.0, 1.6)),
    'quoin_02': ('aztec_walls/aztec_wall_stone_04_corner_180_02', (-2.9, -2.1, 7.3), (26.3, 27.3, 185.1)),
    'quoin_03': ('aztec_walls/aztec_wall_stone_04_corner_180_03', (-2.3, -1.9, 7.9), (25.3, 25.7, 184.8)),
    'crest_eroded': ('aztec_walls/aztec_wall_stone_01_64x256_erroded', (-260.7, -66.3, -2.1), (4.7, 1.6, 77.8)),
    'doorframe': ('aztec_trims/aztec_decotrim_facade_a_doorframe_01', (-128.3, -54.5, -25.8), (128.5, 10.3, 287.3)),
    'crown_02': ('aztec_trims/aztec_decotrim_facade_a_crown_02', (-129.2, -68.6, 306.0), (131.8, 13.8, 331.0)),
    'comb_01': ('aztec_trims/aztec_decotrim_facade_a_comb_01', (-103.9, -70.4, -24.0), (107.1, -8.1, 57.9)),
    'roof_trim': ('aztec_roofs/aztec_roof_trim_01_g_256', (-0.6, -128.6, -0.5), (17.5, 128.4, 16.4)),
    'lintel': ('aztec_walls/aztec_wall_stone_04_doorlintel_128_01', (-82.9, -9.4, -13.4), (82.9, 10.2, 14.2)),
    'panel': ('aztec_trims/aztec_decotrim_set2_deco_panel_01', (-92.1, -10.1, -0.2), (0.1, 3.4, 64.1)),
    'window': ('aztec_trims/aztec_decotrim_set3_frame_angle_02', (-61.6, -6.4, -50.6), (61.6, 6.4, 50.6)),
    'rubble_corner_01': ('aztec_walls/aztec_wall_03_rubble_corner_01', (-57.3, -98.1, -3.7), (69.9, 2.7, 263.0)),
    'rubble_corner_02': ('aztec_walls/aztec_wall_03_rubble_corner_02', (-98.7, -72.4, 1.9), (45.6, 2.4, 262.7)),
    'collapsed_edge': ('aztec_walls/aztec_wall_03_collapsed_edge_01', (-4.7, -68.0, -7.8), (63.8, 67.0, 68.1)),
    'collapsed_pile': ('aztec_walls/aztec_wall_03_collapsed_pile_01', (-26.1, -49.9, -18.5), (24.2, 50.4, 19.3)),
    'rubble_loose': ('aztec_walls/aztec_wall_stone_01_rubble_loose_128', (-56.7, -55.7, -1.2), (56.7, 55.7, 18.3)),
    'loose_rock_11': ('aztec_walls/aztec_wall_stone_04_loose_rock_11', (-9.5, -13.8, -14.1), (9.5, 13.8, 14.1)),
    'rail_256': ('aztec_walls/aztec_wall_02_trim_03_256', (-0.6, -28.1, -0.1), (256.2, 1.7, 27.1)),
    'rail_128': ('aztec_walls/aztec_wall_02_trim_03_128', (-0.6, -28.1, -0.1), (128.4, 1.7, 26.7)),
    'naga_head': ('aztec_sculpture/aztec_sculpture_corner_face_02', (-14.0, -60.5, -49.6), (32.7, 60.7, 16.7)),
    'roots_m02': ('aztec_foliage/hr_aztec_banyan_medium_roots_02', (-87.7, -108.1, -231.1), (114.7, 116.8, 0.4)),
    'roots_m04': ('aztec_foliage/hr_aztec_banyan_medium_roots_04', (-114.2, -105.7, -244.6), (87.2, 99.3, 1.5)),
    'roots_l01': ('aztec_foliage/hr_aztec_banyan_large_roots_01', (-152.8, -185.5, -168.7), (168.0, 161.3, -2.0)),
    'roots_bundle_01': ('aztec_foliage/hr_aztec_roots_bundle_01', (-39.7, -42.5, -100.4), (39.5, 38.2, 0.5)),
    'roots_bundle_02': ('aztec_foliage/hr_aztec_roots_bundle_02', (-20.7, -28.0, -107.9), (18.4, 21.3, 0.9)),
    'dead_tree': ('aztec_foliage/aztec_tree_dead_01', (-78.7, -54.5, -24.0), (90.0, 560.6, 89.4)),
}
for _k, _v in (('roots_edge_%02d' % i, b) for i, b in ((1, ((-39.7, 1.6, -87.7), (32.7, 12.8, 12.8))), (2, ((-22.2, 3.0, -92.6), (12.7, 12.8, 12.8))),
                                                       (3, ((-53.8, 5.7, -27.4), (53.5, 13.1, 12.8))), (4, ((-39.4, 3.5, -69.6), (33.0, 12.8, 12.8))),
                                                       (5, ((-53.8, 7.2, -13.6), (53.5, 12.8, 12.8))))):
    KIT[_k] = ('aztec_foliage/hr_aztec_' + _k.replace('roots_edge_', 'roots_edge_'), _v[0], _v[1])
for _c, _lo, _hi in (('a', (-9.3, -32, -32), (0, 32, 32)), ('c', (-8.7, -32, -32), (0, 32, 32)), ('d', (-9.4, -32, -32), (0, 32, 32)),
                     ('f', (-8.8, -31.7, -32), (0, 32, 32)), ('h', (-9.0, -32, -32), (0, 32, 32)), ('k', (-12.7, -32, -32), (0, 32, 32)),
                     ('l', (-9.9, -32, -32), (0, 32, 32)), ('m', (-10.2, -32, -32), (0, 32, 32))):
    KIT['tile_' + _c] = ('aztec_trims/aztec_wall_04_surface_deco_%s_64x64' % _c, _lo, _hi)
for _n, _lo, _hi in (('fern_b_edge_01', (-21.7, -30.7, -3.2), (2.4, 27.1, 12.9)), ('fern_b_edge_02', (-30.3, -62.5, -1.6), (4.1, 69.3, 18.0)),
                     ('fern_b_edge_03', (-26.9, -32.5, -0.8), (2.7, 51.9, 9.6)), ('fern_c_edge_01', (-27.1, -47.0, 0.0), (2.4, 32.3, 14.2)),
                     ('fern_c_edge_02', (-21.8, -68.2, -0.2), (2.8, 15.8, 8.6)), ('fern_a_edge_02', (-20.5, -44.0, -1.4), (5.0, 43.8, 9.8))):
    KIT[_n] = ('aztec_foliage/aztec_' + _n.replace('fern_', 'fern_style_').replace('_edge_', '_edge_cluster_'), _lo, _hi)
for _r, _lo, _hi in (('01', (-15.9, -11.4, -7.6), (15.9, 11.4, 7.6)), ('03', (-16.2, -12.8, -8.4), (16.2, 12.8, 8.4)),
                     ('05', (-23.6, -12.9, -8.4), (23.6, 12.9, 8.4)), ('07', (-32.8, -13.6, -8.1), (32.8, 13.6, 8.1))):
    KIT['rock_' + _r] = ('aztec_stairs/aztec_stairs_02_rock_' + _r, _lo, _hi)
TILES = [k for k in KIT if k.startswith('tile_')]
FERNS = [k for k in KIT if k.startswith('fern_')]
ROCKS = [k for k in KIT if k.startswith('rock_')]
ROOT_EDGES = [k for k in KIT if k.startswith('roots_edge_')]


def model(key):
    return AZ + KIT[key][0] + '.vmdl'


def bounds_table():
    """placer bounds of every kit model (mv_places.World.B.table is updated with these before anything is placed)"""
    return {model(k): (tuple(v[1]), tuple(v[2])) for k, v in KIT.items()}


# ---------------------------------------------------------------- frames and meshes
class Frame:
    """a wall run's frame: world = a + u t + n s (n points inside), z up"""
    def __init__(self, a, u, n):
        self.a = np.asarray(a, float); self.u = np.asarray(u, float); self.n = np.asarray(n, float)

    def w(self, t, s):
        return self.a + self.u * t + self.n * s

    def yaw_n(self, sign=1.0):
        """degrees of the direction sign * n (the face normal of the face at s = sign * T / 2)"""
        return math.degrees(math.atan2(self.n[1] * sign, self.n[0] * sign))

    def yaw_u(self):
        return math.degrees(math.atan2(self.u[1], self.u[0]))


def run_frame(run):
    a = np.array(run['a'], float); b = np.array(run['b'], float); u = (b - a) / np.linalg.norm(b - a)
    return Frame(a, u, np.array(run['inward'], float)), float(np.linalg.norm(b - a))


def fbox(F, t0, t1, s0, s1, z0, z1, mat=WALL, top=None):
    """a closed box in the frame (top: a smaller top rectangle (dt, ds) inset on each side: a frustum)"""
    it, is_ = top or (0.0, 0.0)
    loc = [(t0, s0, z0), (t1, s0, z0), (t1, s1, z0), (t0, s1, z0),
           (t0 + it, s0 + is_, z1), (t1 - it, s0 + is_, z1), (t1 - it, s1 - is_, z1), (t0 + it, s1 - is_, z1)]
    v = [tuple(F.w(t, s).tolist()) + (float(z),) for (t, s, z) in loc]
    f = [[3, 2, 1, 0], [4, 5, 6, 7], [0, 1, 5, 4], [2, 3, 7, 6], [1, 2, 6, 5], [3, 0, 4, 7]]
    return P._finish(v, f, [mat] * 6)


def face_mats(shape, F, inner, outer, top=WALL_RUIN, ends=WALL, bottom=TER.NODRAW):
    """materials by face normal: the face toward n (inside) `inner`, away `outer`, tops, ends along u, buried bottoms nodraw"""
    def rule(i, nrm):
        if nrm[2] > 0.7: return top
        if nrm[2] < -0.7: return bottom
        d = nrm[0] * F.n[0] + nrm[1] * F.n[1]
        if d > 0.7: return inner
        if d < -0.7: return outer
        return ends
    return P.materials(shape, rule)


def ground(x, y):
    return L.height(np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(y, float)))


def gline(F, t0, t1, s, step=32.0):
    ts = np.linspace(t0, t1, max(2, int(abs(t1 - t0) / step) + 1))
    p = F.a[None] + F.u[None] * ts[:, None] + F.n[None] * s
    return ground(p[:, 0], p[:, 1])


STATS = dict(meshes=0, boxes=0, props=0, tris_lod0=0, skipped=0, clips=0)
_TRIS = {}


def add_mesh(W, shapes, paint=None):
    if not shapes: return None
    sh = P.merge(*shapes) if len(shapes) > 1 else shapes[0]
    STATS['meshes'] += 1; STATS['boxes'] += len(shapes)
    return W.shape(sh, paint=paint)


def add_clip(W, shape):
    STATS['clips'] += 1
    v, f, m = shape
    return W.clip((v, f, [TER.CLIP] * len(f)))


# ov5 fix pass (review 5): every kit piece with a stone material group defaults to grey_wet, the group matching the world-mesh wall stone
# (hr_ancient_wall_stone_04_grey_wet); 'default' is the dry hr_aztec look. Roots, ferns and the dead tree have no such group.
NO_SKIN = ('roots_', 'fern_', 'dead_tree')


def default_skin(key, skin):
    return skin if skin is not None or key.startswith(NO_SKIN) else 'grey_wet'


def put(W, key, p, yaw, scale=1.0, ref=(0.5, 0.5, 0.0), solid='0', fade=None, skin=None, tag='wall', check=False, reg=True, pitch=0.0, roll=0.0):
    """a kit model whose bounds point `ref` (fractions of lo..hi per axis, in its own frame) lands on world point p, turned by yaw"""
    skin = default_skin(key, skin)
    lo, hi = KIT[key][1], KIT[key][2]
    sc = (float(scale),) * 3 if isinstance(scale, (int, float)) else tuple(float(v) for v in scale)
    lp = [(lo[i] + (hi[i] - lo[i]) * ref[i]) * sc[i] for i in range(3)]
    c, s_ = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    ox = p[0] - (c * lp[0] - s_ * lp[1]); oy = p[1] - (s_ * lp[0] + c * lp[1]); oz = p[2] - lp[2]
    kw = {}
    if fade: kw.update(fademindist='%d' % int(fade * 0.8), fademaxdist='%d' % int(fade))
    e = W.prop(None, float(ox), float(oy), float(oz), yaw, pitch=pitch, roll=roll, stock=model(key), scale=sc, solid=solid, tag=tag, check=check, reg=reg, ring_ok=True, **kw)
    if e is None:
        STATS['skipped'] += 1; return None
    if skin and SKINS:
        pr = e.attr('entity_properties')[2]
        if pr.attr('skin') is not None: pr.attr('skin')[2] = skin
    STATS['props'] += 1; _TRIS[key] = _TRIS.get(key, 0) + 1
    return e


def put_ground(W, key, x, y, yaw, scale=1.0, solid='6', fade=None, skin=None, pitch=0.0, roll=0.0, sink=0.0):
    """ground dressing: on the lowest ground under its footprint (never floats), skipped when it touches anything recorded"""
    skin = default_skin(key, skin)
    kw = {}
    if fade: kw.update(fademindist='%d' % int(fade * 0.8), fademaxdist='%d' % int(fade))
    lo = KIT[key][1]
    e = W.prop(None, float(x), float(y), None, yaw, pitch=pitch, roll=roll, stock=model(key), scale=scale, solid=solid, check=True, fit='min',
               dz=-lo[2] * (scale if isinstance(scale, (int, float)) else scale[2]) - sink, pad=2.0, _quiet=True, ring_ok=True, tag=('rock' if key in ROCKS or key.startswith(('loose_rock', 'rubble', 'collapsed')) else 'wallfoot'), **kw)
    # (integration: not 'wall', so check_play 6 still tests it for floating / hanging; stones and rubble set into the ground are 'rock',
    # which the buried test allows, like the boulders elsewhere)
    if e is None:
        STATS['skipped'] += 1; return None
    if skin and SKINS:
        pr = e.attr('entity_properties')[2]
        if pr.attr('skin') is not None: pr.attr('skin')[2] = skin
    STATS['props'] += 1; _TRIS[key] = _TRIS.get(key, 0) + 1
    return e


def reg_box(W, F, t0, t1, s0, s1, z0, z1, name):
    """the placer footprint of a wall piece (so trees and dressing placed later keep off it)"""
    c = F.w((t0 + t1) / 2, (s0 + s1) / 2)
    W.PL.add(dict(c=(float(c[0]), float(c[1])), h=((t1 - t0) / 2, abs(s1 - s0) / 2), a=math.atan2(F.u[1], F.u[0]), z=(z0, z1), model='wall/%s.vmdl' % name))


# ---------------------------------------------------------------- wall runs
def wall_run(W, run, rng):
    """the bays of one run: footing, body (two courses, moss blend on the faces toward the jungle / water), coping, a gallery ridge on
    the ring, buttresses every 256 u on both faces, a string course; dressing along it. -> the bays"""
    F, l_ = run_frame(run); T, H = run['T'], run['H']; h = T / 2; ring = run['kind'] == 'ring'
    bays = L.wall_bays(run['a'], run['b'], H, T, run['gaps'], ext=run['ext'])
    outer = WALL_RUIN if ring else WALL_MOSS
    for (t0, t1, zb, zt) in bays:
        g_lo = zb + L.WALL_FOOT
        zm = zt - H * 0.55                                    # the two courses meet here (the moss fades out by it)
        sh = []
        # footing in 128-u steps that follow the ground (its top 40 u over the lowest ground under each step)
        k = max(1, int(math.ceil((t1 - t0) / 128.0)))
        for j in range(k):
            a_, b_ = t0 + (t1 - t0) * j / k, t0 + (t1 - t0) * (j + 1) / k
            gl = float(min(gline(F, a_, b_, -h - 16).min(), gline(F, a_, b_, h + 16).min()))
            sh.append(fbox(F, a_, b_, -h - 16, h + 16, zb, gl + 40.0, WALL_RUIN_MOSS))
        sh.append(fbox(F, t0, t1, -h, h, zb + 1.0, zm))
        sh.append(fbox(F, t0, t1, -h, h, zm, zt - 24.0))
        sh.append(fbox(F, t0, t1, -h - 12, h + 12, zt - 24.0, zt, WALL_RUIN))            # coping
        if ring: sh.append(fbox(F, t0, t1, -h + 6, h - 6, zt, zt + 40.0, ROOF, top=(0.0, h - 10.0)))   # gallery roof ridge
        zs = g_lo + H * 0.45                                                                # string course
        zs2 = zt - 24.0 - (96.0 if ring else 72.0)                                          # ov5 fix pass: a second, thinner course under the coping
        for sd in (-1, 1):
            sh.append(fbox(F, t0, t1, sd * h, sd * (h + 8), zs, zs + 20.0, WALL_RUIN) if sd > 0 else fbox(F, t0, t1, -h - 8, -h, zs, zs + 20.0, WALL_RUIN))
            if zs2 > zs + 80.0:
                sh.append(fbox(F, t0, t1, sd * h, sd * (h + 6), zs2, zs2 + 14.0, WALL_RUIN) if sd > 0 else fbox(F, t0, t1, -h - 6, -h, zs2, zs2 + 14.0, WALL_RUIN))
        # buttresses every 256 u, both faces, clear of the bay ends
        nb = int((t1 - t0 - 96.0) // 256.0)
        for j in range(nb + 1):
            tc = t0 + 48.0 + (t1 - t0 - 96.0) * (j + 0.5) / (nb + 1)
            for sd in (-1, 1):
                s0, s1 = (h, h + 16.0) if sd > 0 else (-h - 16.0, -h)
                sh.append(fbox(F, tc - 24.0, tc + 24.0, s0, s1, zb + 1.0, zt - 160.0))
        sh = [face_mats(x, F, WALL_MOSS, outer) if x[2][0] in (WALL,) else x for x in sh]
        zt_, zb_, zm_ = zt, zb, zm
        def paint(p, zb_=zb_, zm_=zm_, zt_=zt_):
            z = p[2]
            if z <= zb_ + 2.0: return 1.0
            if z <= zm_ + 1.0: return 0.45
            return 0.0
        add_mesh(W, sh, paint=paint)
        reg_box(W, F, t0, t1, -h - 16, h + 16, zb, zt + 40.0, run['name'])
    dress_run(W, run, F, l_, bays, rng)
    return bays


def _near_gate(run, t, reach):
    for g0, g1, nm in run['gaps']:
        if nm.startswith('karst'): continue
        if g0 - reach <= t <= g1 + reach: return nm
    return None


def dress_run(W, run, F, l_, bays, rng):
    """OVERHAUL_5_STOCK 3.1 / 3.3: cornice + coping near the gates, pilasters, false windows (court), roots over the coping, root
    curtains, an eroded crest here and there (ring), ferns, fallen stones and rubble at the foot"""
    T, H = run['T'], run['H']; h = T / 2; ring = run['kind'] == 'ring'
    faces = (1,) if ring else (1, -1)                      # the ring's outer face is seen only from helicopters and the skybox
    near = 512.0 if ring else 768.0
    skin_face = 'blend_grey_moss_wet'
    for (t0, t1, zb, zt) in bays:
        for sd in faces:
            yaw_front = F.yaw_n(sd) - 90.0                  # +y-front models face out of this face
            # cornice (style_a, x1.25 tall) under the coping and a coping cap on top: 256-u modules near a gate (K3 default); ov5 fix pass
            # (review 5: long bare faces between the gates): the same moulding along the WHOLE coping elsewhere, as 512-u modules (style_a_256
            # stretched x2 along the run: a horizontal profile, the same triangles for twice the length; trims are not carvings, K3 allows them)
            if _near_gate(run, (t0 + t1) / 2, near): ml = 256.0; m = int((t1 - t0 - 16.0) // ml)
            else: m = 1 if t1 - t0 > 160.0 else 0; ml = min(512.0, t1 - t0 - 16.0)        # one module over the bay (bays are 410-510 u)
            for j in range(m):
                tc = t0 + 8.0 + (t1 - t0 - 16.0 - ml * m) / 2 + ml / 2 + ml * j
                p = F.w(tc, sd * h)
                put(W, 'style_a_256', (p[0], p[1], zt - 24.0), yaw_front, scale=(ml / 256.0, 1.0, 1.25), ref=(0.5, 0.17, 1.0), fade=3000, skin=skin_face)
                if not ring and sd == faces[0]:
                    pc = F.w(tc, 0.0)
                    put(W, 'cap_256', (pc[0], pc[1], zt - 1.0), F.yaw_n(1) - 90.0, scale=(ml / 256.0, (T + 26.0) / 44.2, 1.5), ref=(0.5, 0.5, 0.0), fade=3000)
            # pilasters (wall_02_pilaster_06, stretched in z) on the buttress lines: every 2nd buttress (ov5 fix pass; was every 4th on the
            # ring, every 3rd in the court; 369 triangles each)
            nb = int((t1 - t0 - 96.0) // 256.0); every = 2
            for j in range(nb + 1):
                if (j + int(t0 // 256.0)) % every: continue
                tc = t0 + 48.0 + (t1 - t0 - 96.0) * (j + 0.5) / (nb + 1)
                p = F.w(tc, sd * (h + 16.0)); g = float(gline(F, tc - 28, tc + 28, sd * (h + 20.0)).min())
                ztop = zt - 160.0; sz = (ztop - g + 6.0) / 133.8
                if sz > 0.5: put(W, 'pilaster_06', (p[0], p[1], ztop), F.yaw_n(sd) + 90.0, scale=(1.1, 1.0, sz), ref=(0.5, 1.0, 1.0), fade=3000, skin=skin_face)
        if not ring:
            # false windows (set3_frame_angle_02), the Khmer balustered window, 3 a side: placed per bay so they stay on solid wall
            for sd in faces:
                if (t1 - t0) > 300.0 and rng.rand() < 0.75:
                    tc = (t0 + t1) / 2 + rng.uniform(-40, 40); p = F.w(tc, sd * (h + 2.0)); g = float(gline(F, tc - 64, tc + 64, sd * h).max())
                    put(W, 'window', (p[0], p[1], g + 210.0), F.yaw_n(sd) - 90.0, scale=1.25, ref=(0.5, 0.5, 0.5), fade=3000)
    # Ta Prohm: banyan roots over the coping every ~1,500 u (ring) / ~900 (court), with root curtains and bundles on the faces
    step = 700.0 if ring else 450.0                         # ov5 fix pass: about every 2-3 bays (was 1,500 / 900)
    t = step * 0.5 + rng.uniform(0, step * 0.3)
    while t < l_ - 200.0:
        bay = next((b for b in bays if b[0] + 96 <= t <= b[1] - 96), None)
        if bay is None or _near_gate(run, t, 128.0): t += 200.0; continue
        zt = bay[3]; p = F.w(t, 0.0)
        key = ['roots_m02', 'roots_m04', 'roots_l01'][rng.randint(3)]
        sc = (2.2 if key == 'roots_l01' else 2.0) if ring else 1.6
        put(W, key, (p[0], p[1], zt + (40.0 if ring else 4.0)), rng.uniform(0, 360), scale=sc, ref=(0.5, 0.5, 1.0))
        for k in range(rng.randint(3, 6)):
            tt = t + rng.uniform(-260, 260)
            if not (bay[0] + 40 <= tt <= bay[1] - 40): continue
            sd = 1 if (ring or rng.rand() < 0.5) else -1; pe = F.w(tt, sd * (h + 12.0))
            ek = ROOT_EDGES[rng.randint(len(ROOT_EDGES))]
            put(W, ek, (pe[0], pe[1], zt - 4.0), F.yaw_n(sd) - 90.0, scale=rng.uniform(1.6, 2.6), ref=(0.5, 0.0, 1.0))
        sd = 1 if ring else (1 if rng.rand() < 0.5 else -1)
        pb = F.w(t + rng.uniform(-120, 120), sd * (h + 30.0))
        put(W, 'roots_bundle_0%d' % (1 + rng.randint(2)), (pb[0], pb[1], zt - 30.0), rng.uniform(0, 360), scale=rng.uniform(2.0, 3.0), ref=(0.5, 0.5, 1.0))
        t += step * rng.uniform(0.8, 1.2)
    # ov5 fix pass (review 5): collapse at the court's bay tops: a collapsed_edge (5 k tris) broken over the coping on about a third of the
    # bays, clear of the gates; the ring keeps its gallery ridge whole (its broken crests are the eroded pieces below)
    if not ring:
        for (t0, t1, zb, zt) in bays:
            if t1 - t0 < 300.0 or rng.rand() > 0.35: continue
            tc = rng.uniform(t0 + 100.0, t1 - 100.0)
            if _near_gate(run, tc, 200.0): continue
            pc = F.w(tc, 0.0)
            put(W, 'collapsed_edge', (pc[0], pc[1], zt - 6.0), F.yaw_n(1) - 90.0 + (180.0 if rng.rand() < 0.5 else 0.0), scale=(1.4, (T + 30.0) / 135.0, 0.9),
                ref=(0.5, 0.5, 0.0), fade=3000, skin='blend_grey_moss_wet')
    # the eroded crest (64x256_erroded, 18 k tris, 1 LOD: OVERHAUL_5_STOCK 3.1 caps it at 6): on two ring sides, one stretch each
    if ring and run['name'] in ('ring_1', 'ring_4'):
        cand = [b for b in bays if b[1] - b[0] > 300 and not _near_gate(run, (b[0] + b[1]) / 2, 600.0)]
        for b in cand[len(cand) // 3: len(cand) // 3 + 1] + cand[2 * len(cand) // 3: 2 * len(cand) // 3 + 1]:
            p = F.w((b[0] + b[1]) / 2, 0.0)
            put(W, 'crest_eroded', (p[0], p[1], b[3] + 30.0), F.yaw_u(), scale=(1.0, (T - 8.0) / 67.9, 1.0), ref=(0.5, 0.5, 0.0), skin='moss_wet')
    # the foot: fern edge clusters every ~140 u, fallen stones every ~520 u, a rubble pile now and then (inner faces; both in the court)
    for sd in faces:
        t = rng.uniform(20, 140)
        while t < l_:
            if not _near_gate(run, t, 0.0):
                p = F.w(t, sd * (h + 26.0 + rng.uniform(0, 14))); key = FERNS[rng.randint(len(FERNS))]
                put_ground(W, key, p[0], p[1], F.yaw_n(sd) + 180.0 + rng.uniform(-12, 12), scale=rng.uniform(1.0, 1.5), solid='0', fade=1500)
            t += rng.uniform(110, 170)
        t = rng.uniform(100, 400)
        while t < l_:
            if not _near_gate(run, t, 0.0):
                for k in range(rng.randint(2, 5)):
                    p = F.w(t + rng.uniform(-90, 90), sd * (h + 56.0 + rng.uniform(0, 90)))
                    put_ground(W, ROCKS[rng.randint(len(ROCKS))], p[0], p[1], rng.uniform(0, 360), scale=rng.uniform(1.0, 1.8),
                               pitch=rng.uniform(-14, 14), roll=rng.uniform(-14, 14), fade=1500, skin='moss_wet', sink=3.0)
                if rng.rand() < 0.3:
                    p = F.w(t + rng.uniform(-90, 90), sd * (h + 72.0))
                    put_ground(W, 'collapsed_pile', p[0], p[1], F.yaw_u() + rng.uniform(-20, 20), scale=rng.uniform(0.8, 1.0), skin='moss_wet', sink=4.0)
            t += rng.uniform(420, 640)


# ---------------------------------------------------------------- gopuras
def gopura(W, run, name, tg, kind, rng):
    """a gopura on run at tg. 'land': passage GATE_HW x GATE_H on the road (the full front recipe outside, the minor one inside);
    'blind': a sealed gate (the ring: nothing leaves the valley), the full front on the inside face; 'water': an arch over the river,
    solid from WATER_GATE_CLEAR over the water up, two piers in the stream; on the ring it carries a player clip to the arch"""
    F, l_ = run_frame(run); T, H = run['T'], run['H']; h = T / 2; ring = run['kind'] == 'ring'
    D = h + (64.0 if not ring else 64.0)                     # half depth across the wall
    if kind == 'water':
        HL = L.WATER_GATE_HW + 64.0; hw = L.WATER_GATE_HW
    else:
        HL = L.GOPURA_HL['ring' if ring else 'court']; hw = L.GATE_HW
    gl = gline(F, tg - HL, tg + HL, 0.0, 16.0); gc = gline(F, tg - hw, tg + hw, 0.0, 16.0)
    gmax = float(max(gline(F, tg - HL, tg + HL, -D).max(), gline(F, tg - HL, tg + HL, D).max(), gl.max()))
    zb = float(min(gline(F, tg - HL, tg + HL, -D - 30).min(), gline(F, tg - HL, tg + HL, D + 30).min(), gl.min())) - L.WALL_FOOT
    if kind == 'water':
        wz = L.UPPER_WATER_Z if F.w(tg, 0)[0] < L.FALL_X else L.WATER_Z
        g_pass = float(gc.max())
        zl = max(wz + L.WATER_GATE_CLEAR, g_pass + 104.0)    # the arch: 150 over the water, 104 over the highest bank under it
        zb = min(zb, wz - L.CHANNEL_D - 60.0)
    else:
        g_pass = float(gc.max()); zl = g_pass + L.GATE_H
    ztop = gmax + H + 64.0                                   # the body stands a little over the wall
    sh = []
    # footing round the body
    # (integration) a land gate's footing stops at the passage too, as the water gate's does: across the passage it was a slab 32 u over
    # the centre line's lowest ground, and where the road climbs through the gate that left a 40-u step at the inner face (check_play 9:
    # bots could reach flag B but not leave the B court by its north or south gate). The passage floor is the terrain.
    sh.append(fbox(F, tg - HL - 16, tg + HL + 16, -D - 16, D + 16, zb, float(min(gl.min(), gc.min())) + 32.0, WALL_RUIN_MOSS) if kind == 'blind' else
              fbox(F, tg - HL - 16, tg - hw, -D - 16, D + 16, zb, float(gline(F, tg - HL, tg - hw, 0).min()) + 32.0, WALL_RUIN_MOSS))
    if kind != 'blind':
        sh.append(fbox(F, tg + hw, tg + HL + 16, -D - 16, D + 16, zb, float(gline(F, tg + hw, tg + HL, 0).min()) + 32.0, WALL_RUIN_MOSS))
    if kind == 'blind':
        sh.append(fbox(F, tg - HL, tg + HL, -D, D, zb + 1.0, ztop))
    else:
        sh.append(fbox(F, tg - HL, tg - hw, -D, D, zb + 1.0, zl))         # piers
        sh.append(fbox(F, tg + hw, tg + HL, -D, D, zb + 1.0, zl))
        sh.append(fbox(F, tg - HL, tg + HL, -D, D, zl, ztop))             # lintel block and the body over it
        if kind == 'water':                                               # two piers in the stream (three openings, about 150 u each)
            for tp in (tg - hw / 3.0, tg + hw / 3.0):
                sh.append(fbox(F, tp - 24.0, tp + 24.0, -D + 8, D - 8, zb, zl))
    # cornice band, two receding storeys, a stepped cap
    sh.append(fbox(F, tg - HL - 12, tg + HL + 12, -D - 12, D + 12, ztop, ztop + 24.0, WALL_RUIN))
    z2 = ztop + 24.0
    sh.append(fbox(F, tg - HL * 0.72, tg + HL * 0.72, -D * 0.78, D * 0.78, z2, z2 + 112.0))
    sh.append(fbox(F, tg - HL * 0.72 - 8, tg + HL * 0.72 + 8, -D * 0.78 - 8, D * 0.78 + 8, z2 + 112.0, z2 + 128.0, WALL_RUIN))
    z3 = z2 + 128.0
    sh.append(fbox(F, tg - HL * 0.48, tg + HL * 0.48, -D * 0.55, D * 0.55, z3, z3 + 96.0))
    sh.append(fbox(F, tg - HL * 0.48, tg + HL * 0.48, -D * 0.55, D * 0.55, z3 + 96.0, z3 + 150.0, ROOF, top=(HL * 0.30, D * 0.40)))
    sh = [face_mats(x, F, WALL, WALL) if x[2][0] == WALL else x for x in sh]
    add_mesh(W, sh, paint=lambda p, zb=zb: 1.0 if p[2] <= zb + 2.0 else 0.0)
    reg_box(W, F, tg - HL - 16, tg + HL + 16, -D - 16, D + 16, zb, z3 + 150.0, name)
    if kind == 'water' and ring:
        # nobody swims or wades out of the valley: a player clip through every opening from under the bed to the arch
        add_clip(W, fbox(F, tg - hw, tg + hw, -4.0, 4.0, zb, zl + 2.0, TER.CLIP))
    # ---- ornament
    faces = [1] if ring else [1, -1]                          # +1: the inside face
    # ov5 fix pass (review 5): the ring gopuras' comb / doorframe / crown / tiles (single-LOD, 10 k tris each for comb and doorframe)
    # fade past 4,000 u: the ring stands 3,500-5,800 u from the valley centre, so they are drawn from the flags and bases near each gate
    # and dropped from the far side of the valley. The B court gates (flag B) keep the old rule: gate ornament never fades.
    fo = 4000 if ring else None
    for sd in faces:
        full = ring or sd < 0                                 # the court gates show the full front outward, the minor recipe inside
        yf = F.yaw_n(sd) - 90.0
        pc = F.w(tg, sd * D)
        if kind in ('land', 'blind') and full:
            put(W, 'doorframe', (pc[0], pc[1], g_pass), yf, scale=1.15, ref=(0.5, 54.5 / 64.8, 0.0), fade=fo)
            pcr = F.w(tg, sd * D)
            put(W, 'crown_02', (pcr[0], pcr[1], ztop - 26.0), yf, scale=(1.6 if ring else 1.4, 1.0, 1.0), ref=(0.5, 68.6 / 82.4, 0.0), fade=fo)
            if kind == 'blind':                                # the false door: relief tiles in the sealed doorway, 3 x 3
                for i in range(3):
                    for j in range(3):
                        pt = F.w(tg + (i - 1) * 64.0, sd * (D + 0.5))
                        put(W, TILES[(i * 3 + j + rng.randint(3)) % len(TILES)], (pt[0], pt[1], g_pass + 40.0 + 64.0 * j), F.yaw_n(sd) + 180.0,
                            ref=(1.0, 0.5, 0.0), fade=fo)
            for side in (-1, 1):                               # relief tile bands beside the passage, 2 x 3
                for j in range(3):
                    for i in range(2):
                        tt = tg + side * (hw + 48.0 + 64.0 * i)
                        if abs(tt - tg) + 32.0 > HL - 24.0: continue
                        pt = F.w(tt, sd * (D + 0.5))
                        put(W, TILES[rng.randint(len(TILES))], (pt[0], pt[1], g_pass + 56.0 + 64.0 * j), F.yaw_n(sd) + 180.0, ref=(1.0, 0.5, 0.0), fade=fo)
        elif kind == 'land':                                   # the minor recipe: a lintel stone over the passage, two panels
            pl = F.w(tg, sd * (D + 4.0))
            put(W, 'lintel', (pl[0], pl[1], zl + 2.0), F.yaw_u(), scale=(1.3, 1.0, 1.4), ref=(0.5, 0.5, 0.0))
            for side in (-1, 1):
                pp = F.w(tg + side * (hw + 24.0 + 46.0), sd * D)
                put(W, 'panel', (pp[0], pp[1], g_pass + 96.0), yf, ref=(0.5, 0.75, 0.0))
        else:                                                  # water gate: a crown band over the arch
            put(W, 'crown_02', (pc[0], pc[1], zl + 6.0), yf, scale=(min(2.2, (2 * hw) / 261.0), 1.0, 1.0), ref=(0.5, 68.6 / 82.4, 0.0), fade=fo)
        # ridge trims on the second storey's edge (the only stone set with 2 LODs)
        p2 = F.w(tg, sd * D * 0.78)
        put(W, 'roof_trim', (p2[0], p2[1], z2 + 112.0), F.yaw_n(sd), scale=(1.0, min(1.6, 2 * HL * 0.72 / 257.0), 1.0), ref=(0.0, 0.5, 1.0))
    # quoins at the body's four corners, the crest on the top storey
    for ct in (-1, 1):
        for cs in (-1, 1):
            if ring and cs < 0: continue                       # the ring's outer corners: helicopters only
            pq = F.w(tg + ct * HL, cs * D); gq = float(ground(pq[0], pq[1])[0])
            put(W, 'quoin_02', (pq[0], pq[1], gq - 4.0), F.yaw_u(), scale=(1.4, 1.4, max(1.0, (ztop - gq) / 178.0)), ref=(0.5, 0.5, 0.0))
    pt = F.w(tg, 0.0)
    put(W, 'comb_01', (pt[0], pt[1], z3 + 96.0), F.yaw_n(1) - 90.0, scale=1.4 if ring else 1.2, ref=(0.5, 0.5, 0.0), fade=fo)
    return dict(name=name, t=tg, zl=zl, ztop=ztop, kind=kind)


# ---------------------------------------------------------------- breaches
def breach(W, run, name, t0, t1, rng):
    """OVERHAUL_5_STOCK 3.8: a collapsed stretch: crumbled world-mesh ends stepping down (0.55 H, then 120 u: no jump reaches either),
    rubble jambs on them, a player clip over the jambs from 100 u up, loose rubble and fallen stones at the sides of the gap"""
    F, l_ = run_frame(run); T, H = run['T'], run['H']; h = T / 2
    gm = float(gline(F, t0, t1, 0.0).min()); zb = gm - L.WALL_FOOT - 16.0
    sh = []
    for side, te in ((1, t0), (-1, t1)):                   # side: +1 the gap is at larger t from this end
        g = float(gline(F, te, te + side * 96.0, 0.0).max())
        a_, b_ = sorted((te, te + side * 48.0)); sh.append(fbox(F, a_, b_, -h, h, zb, g + H * 0.55, WALL_RUIN))
        a_, b_ = sorted((te + side * 48.0, te + side * 84.0)); sh.append(fbox(F, a_, b_, -h + 4, h - 4, zb, g + 128.0, WALL_RUIN_MOSS))
        pj = F.w(te + side * 16.0, 0.0)
        put(W, 'rubble_corner_01' if side > 0 else 'rubble_corner_02', (pj[0], pj[1], g - 6.0), F.yaw_u() + (0 if side > 0 else 180.0),
            scale=(1.0, T / 100.0 + 0.2, (H * 0.55 + 20.0) / 263.0), ref=(0.5, 0.5, 0.0), solid='6', skin='moss_wet')
        a_, b_ = sorted((te - side * 100.0, te + side * 96.0))
        add_clip(W, fbox(F, a_, b_, -h - 56.0, h + 56.0, g + 100.0, g + H + 80.0, TER.CLIP))
        pe = F.w(te + side * 70.0, rng.choice([-1, 1]) * (h + 60.0))
        put_ground(W, 'collapsed_edge', pe[0], pe[1], F.yaw_u() + rng.uniform(-30, 30), scale=0.9, skin='moss_wet', sink=6.0)
    add_mesh(W, sh)
    reg_box(W, F, t0 - 8, t0 + 84, -h, h, zb, gm + H * 0.6, name + '_a'); reg_box(W, F, t1 - 84, t1 + 8, -h, h, zb, gm + H * 0.6, name + '_b')
    # the gap itself: loose rubble (18 u: walkable) to the sides, fallen blocks and stones; the middle 100 u stays clear
    for sd in (-1, 1):
        p = F.w((t0 + t1) / 2 + rng.uniform(-30, 30), sd * (h + 70.0))
        put_ground(W, 'rubble_loose', p[0], p[1], rng.uniform(0, 360), scale=rng.uniform(0.8, 1.1), skin='moss_wet', sink=3.0)
        for k in range(4):
            p = F.w(rng.uniform(t0 + 40, t1 - 40), sd * (h + rng.uniform(80, 200)))
            put_ground(W, ROCKS[rng.randint(len(ROCKS))], p[0], p[1], rng.uniform(0, 360), scale=rng.uniform(1.2, 2.0),
                       pitch=rng.uniform(-20, 20), roll=rng.uniform(-20, 20), fade=1500, skin='moss_wet', sink=3.0)
        p = F.w(rng.uniform(t0 + 30, t1 - 30), sd * (h + rng.uniform(110, 170)))
        put_ground(W, 'loose_rock_11', p[0], p[1], rng.uniform(0, 360), scale=rng.uniform(1.5, 2.2), pitch=rng.uniform(-25, 25), fade=1500, sink=4.0)


# ---------------------------------------------------------------- corner towers
def corner_tower(W, p, u, H, T, name, rng, inside=None):
    """a square tower over a corner of a run (u: its axis, the bisector of the two walls), half size T / 2 + 96 (ring) or + 64 (court);
    quoins on the corners that can be seen from inside, a crest on top"""
    hs = T / 2 + (96.0 if H > 500 else 64.0)
    u = np.asarray(u, float) / np.linalg.norm(u); n = np.array([-u[1], u[0]])
    F = Frame(np.asarray(p, float), u, n)
    gs = ground(*np.array([F.w(a_, b_) for a_ in np.linspace(-hs, hs, 7) for b_ in np.linspace(-hs, hs, 7)]).T)
    zb = float(gs.min()) - L.WALL_FOOT; zt = float(gs.max()) + H + 96.0
    sh = [fbox(F, -hs - 16, hs + 16, -hs - 16, hs + 16, zb, float(gs.min()) + 40.0, WALL_RUIN_MOSS),
          fbox(F, -hs, hs, -hs, hs, zb + 1.0, zt), fbox(F, -hs - 12, hs + 12, -hs - 12, hs + 12, zt, zt + 24.0, WALL_RUIN),
          fbox(F, -hs * 0.7, hs * 0.7, -hs * 0.7, hs * 0.7, zt + 24.0, zt + 120.0),
          fbox(F, -hs * 0.7, hs * 0.7, -hs * 0.7, hs * 0.7, zt + 120.0, zt + 170.0, ROOF, top=(hs * 0.45, hs * 0.45))]
    sh = [face_mats(x, F, WALL, WALL) if x[2][0] == WALL else x for x in sh]
    add_mesh(W, sh, paint=lambda q, zb=zb: 1.0 if q[2] <= zb + 2.0 else 0.0)
    reg_box(W, F, -hs - 16, hs + 16, -hs - 16, hs + 16, zb, zt + 170.0, name)
    for ct in (-1, 1):
        for cs in (-1, 1):
            pq = F.w(ct * hs, cs * hs)
            if inside is not None and not inside(pq): continue
            gq = float(ground(pq[0], pq[1])[0])
            put(W, 'quoin_03', (pq[0], pq[1], gq - 4.0), F.yaw_u(), scale=(1.5, 1.5, max(1.0, (zt - gq) / 177.0)), ref=(0.5, 0.5, 0.0))
    put(W, 'comb_01', (p[0], p[1], zt + 120.0), F.yaw_u(), scale=1.1, ref=(0.5, 0.5, 0.0), fade=4000 if name.startswith('ring') else None)     # ov5 fix pass


# ---------------------------------------------------------------- the naga causeway (B court east gate -> temple D west gopura)
def causeway(W, rng):
    """OVERHAUL_5_STOCK 3.4 / 3.6: a paved deck CAUSEWAY_H over the road, 2 x CAUSEWAY_HW wide, with 40-u ramps inside both gate
    passages (27 degrees: walkable), round-moulded rails on posts (wall_02_trim_03 on pilaster_05) along both edges between the two
    gopuras, and a naga head (corner_face_02) at each end of each rail, facing out along it"""
    (x0, y0), (x1, y1) = L.CAUSEWAY
    a = np.array([x0, y0]); b = np.array([x1, y1]); u = (b - a) / np.linalg.norm(b - a); n = np.array([-u[1], u[0]])
    F = Frame(a, u, n); Lc = float(np.linalg.norm(b - a)); hw = L.CAUSEWAY_HW; dh = L.CAUSEWAY_H
    # the deck runs from inside the B court gate passage (t -64) to inside temple D's (Lc + 64); 40-u ramps at both ends
    ta, tb = -64.0, Lc + 64.0
    ts = np.linspace(ta + 40.0, tb - 40.0, max(3, int((tb - ta - 80.0) / 32.0) + 1))
    g = np.array([float(max(gline(F, t_ - 8, t_ + 8, -hw).max(), gline(F, t_ - 8, t_ + 8, hw).max(), gline(F, t_ - 8, t_ + 8, 0).max())) for t_ in ts])
    gs = np.maximum(np.convolve(np.pad(g, 2, mode='edge'), np.ones(5) / 5, mode='valid'), g)
    ga = float(max(gline(F, ta - 8, ta + 8, -hw).max(), gline(F, ta - 8, ta + 8, hw).max())); gb = float(max(gline(F, tb - 8, tb + 8, -hw).max(), gline(F, tb - 8, tb + 8, hw).max()))
    ts2 = np.concatenate([[ta], ts, [tb]]); top2 = np.concatenate([[ga + 0.5], gs + dh, [gb + 0.5]])
    top = top2
    # a loft of vertical sections (top on the profile, bottom 40 u under the lowest ground): paver top, stone sides, nodraw bottom
    zbot = float(min(gline(F, ta, tb, -hw).min(), gline(F, ta, tb, hw).min())) - 40.0
    v = []
    for t_, z_ in zip(ts2, top2):
        for s_, zz in ((-hw, zbot), (hw, zbot), (hw, z_), (-hw, z_)):
            p_ = F.w(t_, s_); v.append((float(p_[0]), float(p_[1]), float(zz)))
    n_ = len(ts2); f = []; m = []
    for i in range(n_ - 1):
        a_, b_ = 4 * i, 4 * (i + 1)
        for j, mat in ((0, TER.NODRAW), (1, WALL_RUIN_MOSS), (2, PAVER), (3, WALL_RUIN_MOSS)):
            f.append([a_ + j, b_ + j, b_ + (j + 1) % 4, a_ + (j + 1) % 4]); m.append(mat)
    f.append([0, 1, 2, 3]); m.append(WALL_RUIN_MOSS); f.append([4 * (n_ - 1) + j for j in (3, 2, 1, 0)]); m.append(WALL_RUIN_MOSS)
    deck = P._finish(v, f, m)                              # _finish turns the faces outward
    add_mesh(W, [deck])
    zdeck = float(np.max(top2[1:-1]))
    W.surface(min(x0, x1) - 10, min(y0, y1) - hw, max(x0, x1) + 10, max(y0, y1) + hw, zdeck)
    # rails between the gopura faces (B court gopura outer face at its half depth, temple D's assumed the same)
    D = L.B_COURT_T / 2 + 64.0
    DT = 110.0          # (integration) temple D's west gopura outer face stands 110 u in from (1750, 900) (track D, mv_temple), not D
    # ov5 fix pass (review 5): the open deck between the two gopura faces is only Lc - D - DT = 144 u. The naga balustrade is a low
    # trim_03 rail (27 u) lying ON the deck, PITCHED to the deck's slope in segments (the old level rail on 28-u posts floated 9.6 u over
    # the low post and sank 14 u into the high one), with a naga head (corner_face_02, 0.62) at BOTH ends looking out along the rail, the
    # rail running between the heads. The line stands 38 u in from the deck edge so the heads' hoods (+-37.5 u) stay on the deck.
    tz = lambda t_: float(np.interp(t_, ts2, top2))
    NS = 0.62; nlo, nhi = KIT['naga_head'][1][0] * NS, KIT['naga_head'][2][0] * NS          # -8.7 .. 20.3 along the look direction
    ta_h = D + 2.0 + nhi; tb_h = (Lc - DT) - 2.0 - nhi                                       # head origins (model x 0)
    ra, rb = ta_h - nlo - 2.0, tb_h + nlo + 2.0                                              # the rail runs into each head's back by 2 u
    nseg = max(1, int(math.ceil((rb - ra) / 48.0)))
    hd = lambda t_a, t_b: min(tz(t_) for t_ in np.linspace(t_a, t_b, 7))
    for sd in (-1, 1):
        s = sd * (hw - 38.0)
        for k in range(nseg):
            t0_, t1_ = ra + (rb - ra) * k / nseg, ra + (rb - ra) * (k + 1) / nseg
            z0_, z1_ = tz(t0_) - 1.5, tz(t1_) - 1.5
            ln = math.hypot(t1_ - t0_, z1_ - z0_); pt = -math.degrees(math.atan2(z1_ - z0_, t1_ - t0_))
            pr = F.w(t0_, s)
            put(W, 'rail_128', (pr[0], pr[1], z0_), F.yaw_u(), scale=(ln / 129.0, 1.0, 1.0), ref=(0.0, 0.5, 0.0), pitch=pt, fade=3000, skin='grey_wet')
        rx = -KIT['naga_head'][1][0] / (KIT['naga_head'][2][0] - KIT['naga_head'][1][0])      # ref fraction of model x 0
        for th, face in ((ta_h, 180.0), (tb_h, 0.0)):                                           # B court end looks west, temple end east
            ph = F.w(th, s)
            zh = hd(th - nhi, th + nhi) - 1.0 if face else hd(th - nhi, th + nhi) - 1.0
            put(W, 'naga_head', (ph[0], ph[1], zh), F.yaw_u() + face, scale=NS, ref=(rx, 0.5, 0.0), skin='grey_wet')
    W.sites.setdefault('causeway', []).append(dict(a=[x0, y0], b=[x1, y1], z=zdeck, hw=hw))


# ---------------------------------------------------------------- the whole enclosure
def build(W):
    """the ring (6 sides, 4 blind gopuras, 2 water gates, 6 corner towers), the B court (4 sides, 4 land gopuras, 2 water gates,
    4 breaches, 4 corner towers) and the causeway. Called from mv_places.walls() after the karst keep-outs, before anything else"""
    rng = np.random.RandomState(1181)
    W.B.table.update(bounds_table()); W.B.cache.clear()
    runs = L.wall_runs()
    out = dict(runs=[], gates=[], breaches=[])
    for run in runs:
        bays = wall_run(W, run, rng)
        out['runs'].append(dict(name=run['name'], bays=len(bays), top=[round(min(b[3] for b in bays)), round(max(b[3] for b in bays))]))
    gates = {g[0]: g for g in L.ring_gates() + L.court_gates()}
    for run in runs:
        F, l_ = run_frame(run)
        for g0, g1, nm in run['gaps']:
            if nm in gates:
                kind = gates[nm][3]
                out['gates'].append(gopura(W, run, nm, (g0 + g1) / 2, kind, rng))
            elif nm.startswith('breach'):
                breach(W, run, nm, g0, g1, rng); out['breaches'].append(nm)
    # corner towers: the ring's six vertices (axis on the bisector), the B court's four corners
    E = L.ring_edges()
    for i in range(len(E)):
        u_ = E[i - 1][2] + E[i][2]
        corner_tower(W, E[i][0], u_, L.RING_H, L.RING_T, 'ring_corner_%d' % i, rng, inside=lambda q: L.in_ring(q[0], q[1], 0.0))
    x0, y0, x1, y1 = L.B_COURT
    for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
        corner_tower(W, p, (1.0, 0.0), L.B_COURT_H, L.B_COURT_T, 'court_corner_%d_%d' % (p[0], p[1]), rng)
    causeway(W, rng)
    print('walls (overhaul 5, track W): %d runs, %d gopuras, %d breaches; %d world-mesh nodes (%d boxes), %d clips; %d stock props '
          '(%d skipped on overlap)' % (len(runs), len(out['gates']), len(out['breaches']), STATS['meshes'], STATS['boxes'], STATS['clips'],
                                        STATS['props'], STATS['skipped']))
    W.sites['walls'] = out
    return out
