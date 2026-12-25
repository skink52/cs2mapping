"""mg_monsoon round 7 job C (PLAN_R7 item 3): story clusters instead of scattered kit, and the T gun-pit berms' look.

Before: mv_places.clutter() dropped cans, crates, rucksacks, cots, drums and baskets at random spots and random turns in rings round the
bases, the village and the wrecks. Each item stood near something, but nothing said what anybody was doing there.

build(W) runs once, after every wall, hut, tree and ruin stands and before the overlays and the detail layers (mv_places.build). It takes
the kit clutter() placed (W.story_kit, recorded by mv_places._kit) and MOVES it into about twenty small scenes: a gun crew's rounds, the
fired brass, a signals corner, a squad bay under a tent fly, a field kitchen, a card game, a fuel point, a casualty point, a wash bench,
men filling sandbags, a tea break, captured arms, a loaded porter's bicycle, threshing, net mending, a position left in a hurry. Each scene
is a table: one merged set-piece model (tools/p_vignette.py: non-solid, no fade, LODs) and the kit standing exactly where the set needs it
(the crates under the field phone, the cots under the fly). Kit that no scene takes is stowed in rows against a wall, or stays where it
was if it already stands with others; the rest goes. The prop count does not rise.

How a scene is put down: against the face of an anchor (a tent, a bunker, a hut wall, a sandbag wall, a world mesh found by probing), its
frame x = out of the face, y = along it. It slides along the face in 8-u steps until everything holds: flat ground (a plane, 1.5 u),
nothing registered under it, no world mesh through it, off the roads, flags, spawns, seats, portals and rotor discs
(mv_dress_mil's keep-out lists), and 40 u free in front of its solid pieces. What does not fit is left out and its kit stays as it was.
No scene repeats within 1,500 u. No random numbers are drawn from any shared stream (jitter comes from each item's own place in its table).

pit_berm(): World.berm_arc's T pits (rockets, AA, munition bays) in the valley's mud / grass blend with a painted foot and crest. The solid
is unchanged.

MV_VIGNETTE=0 switches all of it off (as before the round). MV_VIGNETTE_SKIP=id,id leaves single scenes out; MV_VIGNETTE_LOG=1 says why
a scene did not fit. AI-generated (Claude) for skink52. Not seen in game."""
import os, math
from collections import Counter
import numpy as np
import layout as L

ON = os.environ.get('MV_VIGNETTE', '1') != '0'
SKIP = set(filter(None, os.environ.get('MV_VIGNETTE_SKIP', '').split(',')))
VERBOSE = os.environ.get('MV_VIGNETTE_LOG', '0') != '0'
VG = 'models/mv/vg_%s/vg_%s.vmdl'
NEAR = 60.0                 # a small prop's neighbours are counted within this (the round 6 V13 radius)
SET_LIFT = 0.6              # u: mats and box bottoms clear of the ground's plane (check_world 15 flags a face within 0.5 u)
FRONT = 40.0                # u kept free in front of a scene's solid pieces
KINDS = {'ammo_can': 'can', 'ammo_crate': 'crate', 'jerry_can': 'jerry', 'rucksack': 'ruck', 'drum_od': 'drum', 'drum_rust': 'drum', 'radio_prc25': 'radio', 'cot': 'cot', 'rice_basket': 'basket',
         'water_jar': 'jar', 'fish_trap': 'trap', 'bamboo_fence': 'fence', 'shell_105': 'shell'}
HGT = dict(can=11.0, crate=14.0, jerry=19.0, ruck=20.0, drum=34.0, radio=46.0, cot=22.0, basket=36.0, jar=50.0, trap=27.0, shell=6.0)
# the wall behind the eaves of a hut: half sizes (local x, local y). A scene with lean=True stands its SET against it (a bicycle, a rifle lean
# there); solid kit always stays outside the model's own box, as everything else on the map does (check_world 3)
WALL = {'hooch_a': (112.0, 82.0), 'hooch_b': (92.0, 72.0), 'hooch_c': (132.0, 92.0), 'camp_hut': (132.0, 92.0)}
T_SIDE = ('t', 'vil')


ROUND = ('drum', 'jar', 'basket')          # turned by quarters only: the overlap audit (check_world 3) reads their square boxes
def K(k, x, y, z=0.0, yaw=0.0, need=False): return (k, float(x), float(y), float(z), round(yaw / 90.0) * 90.0 if k in ROUND else float(yaw), need)


def row(k, x, y0, step, n, z=0.0, yaw=0.0): return [K(k, x, y0 + step * i, z, yaw + (3.0, -4.0, 1.5, -2.0, 5.0)[i % 5]) for i in range(n)]


def pair(x, y, yaw=90.0): return [K('crate', x, y, 0.0, yaw, True), K('crate', x, y, 14.0, yaw + 2.0, True)]


# a scene: id, set model, kit, area, where. at = (model, x, y, r) an anchor among W.PL's footprints, or ('@', x, y) a point a wall is probed
# from. facing: the face's outward direction (deg). u: shift along the face. foot = (x0, y0, x1, y1): the ground it needs where that is not
# the set's own bounds. road: clear of the road's edge by this
SCENES = [
    # ---- CT firebase
    dict(id='C1', set='fuze', area='ct', at=('sandbag_a232_h1', 3293, -2637, 40), facing=90, kit=row('can', 9, -68, -9, 3) + [K('can', 9, -72.5, 11, 4), K('jerry', 9, -97, 0, 4)]),
    dict(id='C2', set='brass', area='ct', at=('sandbag_a232_h1', 3572, -3496, 40), facing=180, kit=[K('can', 9, -64, 0, 6), K('can', 9, -73, 0, -3), K('drum', 14, -94, 0, 30)]),
    dict(id='C3', set='radio', area='ct', at=('comm_station', 3270, -2130, 60), facing=0, kit=pair(11, -25) + pair(11, 25) + [K('can', 32, 0, 0, 80)]),
    dict(id='C4', set='squadbay', area='ct', at=('gp_tent', 3440, -2300, 60), facing=0, foot=(1, -100, 99, 100), kit=[K('cot', 42, y, 0, 0, True) for y in (-66, -34, 34, 66)] + [K('ruck', 10, s * y) for s in (-1, 1) for y in (94, 116)]),
    dict(id='C5', set='kitchen', area='ct', at=('gp_tent', 4000, -2228, 60), facing=81.5, kit=pair(11, -20) + pair(11, 20) + row('jerry', 9, -92, -9, 3) + [K('drum', 14, 108, 0, 60)]),
    dict(id='C6', set='cards', area='ct', at=('gp_tent', 4000, -2228, 60), facing=261.5, u=52, kit=[K('crate', 30, 0, 0, 90, True), K('crate', 30, 0, 14, 92, True), K('ruck', 9, 62), K('ruck', 9, 84), K('can', 54, -14, 0, 20), K('can', 55, 15, 0, 100)]),
    dict(id='C7', set='belts', area='ct', at=('bunker_large', 3544, -1923, 80), facing=290, u=112, slide=64, kit=row('can', 10, -62, -9, 3) + [K('can', 10, -66.5, 11, 3), K('can', 10, -75.5, 11, -5)]),
    dict(id='C8', set='pump', area='ct', at=('fuel_bladder', 4218, -3774, 60), facing=110, soft=('keepout/fuel',), kit=[K('drum', 13, 0, 0, 40, True)] + [K('drum', 13, 26 * i, 0, 70 * i) for i in (1, 2, 3)] + [K('jerry', 33, 22.5, 0.6, 5, True)] + row('jerry', 10, -20, -9, 3)),
    dict(id='C9', set='aid', area='ct', at=('@', 3990, -3093), facing=356, kit=[K('crate', 26, -34, 0, 0, True), K('crate', 26, 34, 0, 0, True), K('radio', 8, 46), K('ruck', 9, 66), K('ruck', 9, 88)]),
    dict(id='C10', set='rations', area='ct', at=('bunker_small', 4009, -3934, 60), facing=96, u=74, slide=40, kit=[K('ruck', 9, -50), K('ruck', 9, 52), K('ruck', 9, 74), K('can', 36, 44, 0, 30)]),
    dict(id='C11', set='wash', area='ct', at=('latrine', 3870, -2450, 60), facing=278.4, kit=[K('crate', 15, -30, 0, 90, True), K('crate', 15, 30, 0, 90, True)] + row('jerry', 9, 56, 9, 4) + [K('ruck', 9, -60)]),
    dict(id='C12', set='sandfill', area='ct', at=('@', 3905, -1985), facing=267, off=16.0, kit=[K('ruck', 9, 70), K('jerry', 9, 86)]),
    # ---- T camp
    dict(id='T1', set='rocket', area='t', at=('@', -3732, 3438), facing=90, open=True, kit=[K('can', 45, -20, 0, 85), K('can', 45, -11, 0, 94), K('crate', 11, -76, 0, 88), K('can', 9, 74, 0, 5)]),
    dict(id='T2', set='tea', lean=True, area='t', at=('hooch_a', -3990, 3500, 60), facing=180, u=48, slide=32, kit=[K('basket', 22, 72), K('basket', 23, -82, 0, 40), K('ruck', 9, -64), K('jerry', 9, -80)]),
    dict(id='T3', set='bicycle', lean=True, area='t', at=('camp_hut', -4264, 3123, 60), facing=60, slide=64, kit=[K('basket', 23, -64, 0, 20), K('ruck', 9, 52), K('ruck', 9, 74), K('basket', 23, 108, 0, 70)]),
    dict(id='T4', set='captured', area='t', at=('hooch_c', -4677, 2382, 60), facing=24.4, u=94, slide=40, kit=[K('ruck', 9, 74, 0, 0), K('ruck', 9, 96, 0, 0), K('crate', 11, -76, 0, 92), K('can', 11, -76, 14, 8), K('radio', 9, 114)]),
    dict(id='T5', set='pump', front=20.0, area='t', at=('camp_hut', -4888, 2622, 120), facing=204.4, slide=64, kit=[K('drum', 13, 0, 0, 40, True)] + [K('drum', 13, 26 * i, 0, 50 * i) for i in (1, 2, 3)] + [K('jerry', 33, 22.5, 0.6, 5, True)] + row('jerry', 10, -20, -9, 2)),
    # ---- village
    dict(id='V1', set='thresh', area='vil', at=('@', -462, 2086), facing=352, open=True, foot=(-2, -56, 104, 66), kit=[K('basket', -24, -44), K('basket', -25, 0, 0, 50), K('basket', -24, 44, 0, 80), K('jar', 24, -92, 0, 0), K('jar', 74, -92, 0, 90)]),
    dict(id='V2', set='fishing', area='vil', at=('@', -78, 2056), facing=0, open=True, kit=[K('trap', 24, 62, 0, 84), K('trap', 26, 88, 0, 97), K('trap', 28, -72, 0, 8), K('basket', 34, -106)]),
    dict(id='V3', set='bicycle', lean=True, area='vil', at=('hooch_a', 117, 2569, 60), facing=289.7, slide=64, kit=[K('basket', 23, -66, 0, 20), K('basket', 23, 62, 0, 70), K('jar', 25, 108, 0, 30)]),
    # ---- crash site and roads
    dict(id='E1', set='abandon', area='crash', at=('sandbag_a118_h2', 431, -2933, 40), facing=284, off=13, slide=32, tol=3.0, soft=('keepout/foxhole',), kit=[K('ruck', 9, -58), K('can', 9, 54, 0, 80)]),
    dict(id='E2', set='rations', area='crash', at=('m35', 1223, -2755, 80), facing=300, alts=(120,), slide=80, tol=2.6, kit=[K('crate', 11, -58, 0, 90), K('can', 9, 50, 0, 4), K('jerry', 9, 62)]),
]
# rows of kit nobody's scene took: (area, anchor, facing, u, most items)
STOWS = [
    ('ct', ('sandbag_w_h2', 4085, -2956, 40), 90, 20, 9), ('ct', ('bunker_large', 3038, -2318, 80), 326, 88, 6), ('ct', ('bunker_large', 4533, -2075, 80), (232.5,), 88, 6), ('ct', ('bunker_small', 3048, -3496, 80), 35, -74, 6),
    ('t', ('hooch_a', -3990, 3500, 60), 0, 0, 5), ('t', ('camp_hut', -4888, 2622, 120), 294, 0, 5), ('t', ('hooch_c', -4677, 2382, 60), 294.4, 0, 6), ('t', ('sandbag_wall_128', -4685, 2774, 50), 24, 0, 5),
    ('vil', ('well', -410, 2510, 60), (110, 200, 20), 0, 4), ('vil', ('market_stall', -605, 2333, 60), (76, 256, 166), 0, 5), ('vil', ('hooch_b', -698, 2046, 60), (351.5, 171.5), 0, 4), ('vil', ('hooch_a', 117, 2569, 60), 109.7, 0, 5), ('vil', ('market_stall', 128, 2117, 60), (73, 253), 0, 4), ('vil', ('hooch_a', -484, 2900, 60), (159, 339), 0, 5), ('vil', ('hooch_a', -785, 2769, 60), (341, 161), 0, 5), ('crash', ('c123_fuselage', 780, -1900, 400), 285, -120, 7), ('crash', ('c123_fuselage', 780, -1900, 400), 105, 60, 6), ('crash', ('sandbag_a118_h2', 514, -2943, 40), 242, 0, 4), ('crash', ('supply_stack', 90, -2646, 60), (114, 24, 204, 294), 0, 5),
    ('crash', ('sandbag_a118_h2', 457, -2716, 40), 242, 0, 4), ('field', ('ural', -1870, 2371, 90), 290, 0, 5), ('field', ('m113', -270, -1168, 90), 10, 0, 5)]


BANK = 'materials/mv/ground/mv_ground_bank.vmat'


def bank_mat(W, TER):
    """the valley's mud / grass blend under a name of its own: check_play takes every mesh with the terrain's material for terrain, whose steep
    faces stop nobody in its grid, and the banks then read as open ground (T to C 264 u shorter). A copy of the .vmat, same textures"""
    src = os.path.join(W.out, TER.BLEND_VALLEY); dst = os.path.join(W.out, BANK)
    if not os.path.exists(src): return TER.BLEND_VALLEY
    t = open(src, encoding='utf-8').read()
    if not os.path.exists(dst) or open(dst, encoding='utf-8').read() != t: open(dst, 'w', encoding='utf-8', newline='\n').write(t)
    import vmesh
    vmesh.TEX_SIZE[BANK] = (1024, 1024); return BANK


def pit_berm(W, cx, cy, r, a0, a1, base, top, h, seg=14.0):
    """World.berm_arc's earth bank, seen from close: the same line, foot, crest and height, but the valley's mud / grass blend painted on it
    (trodden mud on the inner face and at the foot, grass on the outer shoulder and in patches on the crest). The solid is the old one.
    -> the mesh node"""
    import mv_places as PL_
    P = PL_.P; TER = PL_.TER; n = max(3, int((a1 - a0) / seg)); pts = []
    for i in range(n + 1): c, s = PL_.rot(a0 + (a1 - a0) * i / n); pts.append((cx + r * c, cy + r * s))
    q = [pts[0]]
    for a, b in zip(pts[:-1], pts[1:]): q += [((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0), b]      # chord middles: the same solid, vertices close enough to paint
    path = [(x, y, PL_.gz(x, y)) for x, y in q]; hb, ht = base / 2.0, top / 2.0;
    sec = [(-hb, -10.0), (hb, -10.0), (ht, h), (0.0, h), (-ht, h)]
    v, f, m = P.sweep(path, sec, mat=bank_mat(W, TER)); V = np.asarray(v, float).copy(); rr = np.hypot(V[:, 0] - cx, V[:, 1] - cy) - r; g = L.height(V[:, 0], V[:, 1])
    gk = {(round(float(a), 2), round(float(b), 2)): float(c) for (a, b, _), c in zip(V, g)}

    def fan(fc):          # an end cap fans out from the crest's middle: from a foot, the crest's collinear points made a face of no area
        i = max(range(len(fc)), key=lambda j: (round(V[fc[j], 2] - g[fc[j]], 1), -abs(rr[fc[j]]))) if len(fc) > 4 else 0; return list(fc[i:]) + list(fc[:i])
    tri = []; mt = []
    for fc, mm in zip(f, m):          # the end caps as fans, the rest stay quads
        q = fan(fc); new = [(q[0], q[k], q[k + 1]) for k in range(1, len(q) - 1)] if len(q) > 4 else [tuple(q)]; tri += new; mt += [mm] * len(new)

    def paint(p):
        out = math.hypot(p[0] - cx, p[1] - cy) - r; z = (p[2] - gk.get((round(float(p[0]), 2), round(float(p[1]), 2)), p[2])) / h
        nz = 0.20 * math.sin(p[0] * 0.071 + 1.3) * math.sin(p[1] * 0.083) + 0.13 * math.sin(p[0] * 0.031 - p[1] * 0.043)
        return min(0.92, max(0.04, 0.16 + 0.42 * min(max(out / hb + 0.35, 0.0), 1.0) + 0.26 * max(z, 0.0) * (1.0 if out > -ht else 0.35) + nz))
    ns = len(sec); order = [0] + list(range(ns - 1, 0, -1)); cum = np.zeros(ns)          # the texture: along the bank, and up and over its outline
    for i, k in enumerate(order[1:], 1): cum[k] = cum[order[i - 1]] + math.dist(sec[k], sec[order[i - 1]])
    along = np.concatenate([[0.0], np.cumsum([math.dist(p[:2], q[:2]) for p, q in zip(path[:-1], path[1:])])])

    def uvs(vv, ff):
        if len(vv) != len(path) * ns: return None
        return [[((rr[j]) / 256.0, vv[j][2] / 256.0) for j in fc] if len({j // ns for j in fc}) == 1 else [(along[j // ns] / 256.0, cum[j % ns] / 256.0) for j in fc] for fc in ff]
    e = W.shape(([tuple(p) for p in V], tri, mt), smoothing=60.0, uvmap=uvs, paint=paint)
    W.berms.append((cx, cy, r, base / 2.0, a0, a1)); return e


# ================================================================ the placer
def area_of(x, y):
    for n, c, r in (('ct', L.CT_BASE, 1250.0), ('t', L.T_BASE, 1700.0), ('vil', L.VILLAGE, 900.0), ('crash', L.CRASH, 1250.0)):
        if math.hypot(x - c[0], y - c[1]) < r: return n
    return 'field'


class Item:
    """one piece of kit from clutter(): its entity, footprint and first place"""
    def __init__(self, W, e, fp): self.e = e; self.fp = fp; self.p = e.get('entity_properties'); self.name = self.p.get('model').split('/')[-1][:-5]; self.kind = KINDS.get(self.name); o = e.get('origin'); self.o = tuple(float(v) for v in o); self.area = area_of(*self.o[:2]); self.used = False


class Stage:
    def __init__(self, W):
        import mv_dress_mil as D, placer
        self.W = W; self.D = D; self.ov = placer.Placer.overlap; self.st = Counter(); self.log = []; self.placed = []; self.new = []; self.cut = []; self.done = {}
        B = D.Builder.__new__(D.Builder); B.W = W; B._keepouts(); self.B = B
        pts = [s['at'][1:3] for s in SCENES] + [s[1][1:3] for s in STOWS]; tris = []
        for t in getattr(W, 'view_solids', []) or []:
            t = np.asarray(t, float).reshape(-1, 3, 3)
            if not len(t): continue
            lo, hi = t.min((0, 1)), t.max((0, 1))
            if any(lo[0] < x + 420 and hi[0] > x - 420 and lo[1] < y + 420 and hi[1] > y - 420 for x, y in pts): tris.append(t[(np.abs(t[:, :, 0].mean(1)[:, None] - np.array([p[0] for p in pts])) < 460).any(1)])
        # the bunkers' ways in (their back, local -x): nothing in front of them, 80 u deep and 80 wide (check_play 1 and 12)
        self.doors = []
        for f in W.PL.items:
            nm = f.get('model', '').split('/')[-1]
            if nm in ('bunker_large.vmdl', 'bunker_small.vmdl') and f['z'][0] < 1e7: c, s = math.cos(f['a']), math.sin(f['a']); r = f['h'][0] + 20.0; self.doors.append(dict(c=(f['c'][0] - c * r, f['c'][1] - s * r), h=(60.0, 40.0), a=f['a'], z=(-1e6, 1e6), model='door'))
        self.plants = self._plants(); self.geo = D.Geo(np.concatenate(tris) if tris else None, D.terrain_from_W(W)); self.pool = self._pool()

    def _pool(self):
        """the recorded kit with its footprints in W.PL"""
        from mv_village_life import anchor_kit      # (map join) what the village scenes need stays
        by = {}
        for f in self.W.PL.items: by.setdefault((int(f['c'][0] // 16), int(f['c'][1] // 16)), []).append(f)
        out = []; have = set()
        for e in getattr(self.W, 'story_kit', []):
            if e is None or id(e) in have: continue
            have.add(id(e)); o = e.get('origin'); m = e.get('entity_properties').get('model'); fp = None
            near = [f for dx in (-1, 0, 1) for dy in (-1, 0, 1) for f in by.get((int(o[0] // 16) + dx, int(o[1] // 16) + dy), ()) if f.get('model') == m]
            if near: fp = min(near, key=lambda f: math.hypot(f['c'][0] - o[0], f['c'][1] - o[1]))
            it = Item(self.W, e, fp)
            if it.kind and not anchor_kit(it.name, *it.o[:2]): out.append(it)
        return out

    def _plants(self):
        """the small ground plants (not trees, not registered as footprints): a set does not lie through a fern"""
        import vmaplib as VL
        out = []; self.stems = []; self.stakes = []          # (stakes: the zones' marker posts, placed after clutter(), and the camouflage nets' posts: no jar round one)
        for e in VL.new_children:
            if getattr(e, 'type', None) != 'CMapEntity' or e.get('entity_properties').get('classname') != 'prop_static': continue
            m = (e.get('entity_properties').get('model') or '').split('/')[-1]
            if m.startswith('zone_stake') or any(k in m for k in ('foliage', 'fern', 'palm', 'yucca', 'taro', 'dogwood', 'shrub', 'bush', 'plant', 'bamboo', 'tree')) and '_vine' not in m: o = e.get('origin'); self.stems.append((float(o[0]), float(o[1])))
            if m.startswith('zone_stake'): o = e.get('origin'); self.stakes.append((float(o[0]), float(o[1])))
            if m.startswith('camo_net.'):          # its six posts (p_village.camo_net: 560 x 420)
                o = e.get('origin'); a = math.radians(float(e.get('angles')[1])); c, s, k = math.cos(a), math.sin(a), float((e.get('scales') or (1.0,))[0])
                for u, v in ((-280, -210), (280, -210), (-280, 210), (280, 210), (0, -210), (0, 210)): q = (float(o[0]) + k * (c * u - s * v), float(o[1]) + k * (s * u + c * v)); self.stakes.append(q); self.stems.append(q)
            if any(k in m for k in ('fern', 'foliage_small', 'foliage3_small', 'weed', 'grass', 'leaf_plant')) and not any(k in m for k in ('elephant', 'rice', 'vine')): o = e.get('origin'); out.append((float(o[0]), float(o[1]), e))
        return out

    def stem_in(self, fr, b, pad=3.0):
        """does a plant stand inside this rectangle (solid kit is not put over one)"""
        c, s = math.cos(fr[2]), math.sin(fr[2]); S = self._st = getattr(self, '_st', None) if getattr(self, '_st', None) is not None else np.array(self.stems, float).reshape(-1, 2); dx = S[:, 0] - fr[0]; dy = S[:, 1] - fr[1]; u = dx * c + dy * s; v = -dx * s + dy * c
        return bool(((u > b[0] - pad) & (u < b[2] + pad) & (v > b[1] - pad) & (v < b[3] + pad)).any())

    def under(self, fr, foot, pad=12.0):
        """the plants whose stems stand on a set's ground"""
        ox, oy, a, _ = fr; c, s = math.cos(a), math.sin(a); out = []
        for x, y, e in self.plants:
            dx, dy = x - ox, y - oy
            if abs(dx) > 260 or abs(dy) > 260: continue
            u, v = dx * c + dy * s, -dx * s + dy * c
            if foot[0] - pad < u < foot[2] + pad and foot[1] - pad < v < foot[3] + pad: out.append(e)
        return out

    # ---- footprints
    def lift(self, it):
        """take an item's footprint out of the placer (moved out of reach: the grid keeps its index)"""
        if it.fp is not None: it.fp['z'] = (1e8, 1e8 + 1.0); it.fp['model'] = 'keepout/seed.vmdl'

    def hits(self, f, allow=(), soft=(), doors=True):
        PL = self.W.PL; seen = set()
        for d in (self.doors if doors else ()):
            if self.ov(f, d): return d
        for k in PL._keys(f):
            for i in PL.grid.get(k, ()):
                if i in seen: continue
                seen.add(i); g = PL.items[i]; m = g.get('model', '')
                if any(g is a for a in allow) or (soft and m.startswith(tuple(soft))) or m.startswith('keepout/seed') or any(q in m for q in self.D.SOFT): continue
                if self.ov(f, g, PL.skip_degenerate): return g
        return None

    @staticmethod
    def rect(fr, x0, y0, x1, y1, z0, z1, model='probe'):
        ox, oy, a, zb = fr; c, s = math.cos(a), math.sin(a); mx, my = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        return dict(c=(ox + c * mx - s * my, oy + s * mx + c * my), h=((x1 - x0) / 2.0, (y1 - y0) / 2.0), a=a, z=(zb + z0, zb + z1), model=model)

    # ---- where
    def face(self, sc):
        """(face centre x, y, outward angle rad, anchor footprints)"""
        at = sc['at']; a = math.radians(sc['facing']); self.eave = 0.0
        if at[0] == '@':
            x, y = at[1:3]
            if sc.get('open'): return x, y, a, []
            zb = float(L.gz(x, y)); c, s = math.cos(a), math.sin(a)
            for d in np.arange(0.0, 160.0, 2.0):          # walk toward the wall until a 60-u wide slab touches it
                px, py = x - c * d, y - s * d
                if self.geo.box_hits(px - c * 2, py - s * 2, math.degrees(a), 2.0, 30.0, zb + 6.0, zb + 40.0, shrink=0.2): return px + c * 1.0, py + s * 1.0, a, []
            return None
        f = self.B.anchor(*at)
        if f is None: return None
        nm = f['model'].split('/')[-1][:-5]
        if nm in WALL and sc.get('lean'):
            lo, hi = self.W.PL.bounds(f['model']); k = 2.0 * f['h'][0] / max(hi[0] - lo[0], 1e-6); mx, my = (lo[0] + hi[0]) / 2.0 * k, (lo[1] + hi[1]) / 2.0 * k; c, s = math.cos(f['a']), math.sin(f['a'])
            f2 = dict(f, c=(f['c'][0] - c * mx + s * my, f['c'][1] - s * mx - c * my), h=(WALL[nm][0] * k, WALL[nm][1] * k), model='box')
        else: f2 = f
        (x, y), n, _ = self.B.face(f2, sc['facing'])
        if f2 is not f: (x0, y0), _, _ = self.B.face(f, sc['facing']); self.eave = (x0 - x) * math.cos(math.radians(n)) + (y0 - y) * math.sin(math.radians(n))
        return x, y, math.radians(n), [f]

    def plane(self, fr, x0, y0, x1, y1, tol):
        """the ground under a rectangle -> (ga, gb, gc) or None: a plane no sample is over 1 u above / tol below"""
        ox, oy, a, _ = fr; c, s = math.cos(a), math.sin(a); X, Y = np.meshgrid(np.linspace(x0, x1, max(2, int((x1 - x0) / 16) + 1)), np.linspace(y0, y1, max(2, int((y1 - y0) / 16) + 1)), indexing='ij'); X = X.ravel(); Y = Y.ravel()
        wx = ox + c * X - s * Y; wy = oy + s * X + c * Y; ref = float(self.geo.terrain(np.array([wx.mean()]), np.array([wy.mean()]))[0]); z = np.array([q[0] for q in self.geo.support(wx, wy, ref + 24.0)]) if len(self.geo.cand(wx.min(), wy.min(), wx.max(), wy.max())) else np.asarray(self.geo.terrain(wx, wy), float)
        if (z - np.asarray(self.geo.terrain(wx, wy), float) > 1.5).any(): return None          # a world mesh lies there: kit stands on the ground only
        A = np.stack([wx, wy, np.ones(len(wx))], 1); g = np.linalg.lstsq(A, z, rcond=None)[0]; d = z - A @ g
        if math.hypot(g[0], g[1]) > math.tan(math.radians(7.0)) or d.max() - d.min() > tol: return None
        g[2] += float(d.max()); return g

    def free_front(self, fr, solids, allow, soft, room=FRONT):
        """FRONT u of room before the solid pieces, so nobody is stopped between the scene and what faces it"""
        if not solids: return True
        x1 = max(q[2] for q in solids); y0 = min(q[1] for q in solids); y1 = max(q[3] for q in solids)
        return self.hits(self.rect(fr, x1 + 0.5, y0, x1 + room, y1, 4.0, 60.0), allow, tuple(soft) + ('keepout/',), doors=False) is None and not self.geo.box_hits(*self._ctr(fr, x1 + 0.5, y0, x1 + room, y1), fr[3] + 19.0, fr[3] + 60.0)

    def _ctr(self, fr, x0, y0, x1, y1): f = self.rect(fr, x0, y0, x1, y1, 0, 1); return f['c'][0], f['c'][1], math.degrees(f['a']), f['h'][0], f['h'][1]

    def kfp(self, k):
        """a kit item's own box in the scene frame"""
        lo, hi = self.W.B(self.model_of(k[0], 'ct')); a = math.radians(k[4]); c, s = math.cos(a), math.sin(a); mx, my = (lo[0] + hi[0]) / 2.0, (lo[1] + hi[1]) / 2.0
        return dict(c=(k[1] + c * mx - s * my, k[2] + s * mx + c * my), h=((hi[0] - lo[0]) / 2.0 - 0.1, (hi[1] - lo[1]) / 2.0 - 0.1), a=a, z=(0.0, 1.0), model='kit')

    def krect(self, k):
        """a kit item's rectangle in the scene frame"""
        kind, x, y, z, yaw, _ = k; lo, hi = self.W.B(self.model_of(kind, 'ct')); e = self.D._rect_extent(lo, hi, math.radians(yaw)); return (x + e[0], y + e[2], x + e[1], y + e[3])

    def model_of(self, kind, area, name=None):
        if kind == 'ruck': return VG % (('ruck_t',) * 2 if area in T_SIDE else ('ruck',) * 2)
        if kind == 'can': return VG % ('can', 'can')
        inv = dict(crate='ammo_crate', jerry='jerry_can', drum='drum_od', radio='radio_prc25', cot='cot', basket='rice_basket', jar='water_jar', trap='fish_trap', shell='shell_105'); return 'models/mv/%s/%s.vmdl' % ((name or inv[kind],) * 2)

    # ---- one scene
    def scene(self, sc):
        W = self.W; F = self.face(sc)
        if F is None: self.log.append((sc['id'], 'no anchor')); return False
        x, y, a, allow = F; sc = dict(sc, kit=[k[:1] + (k[1] + self.eave,) + k[2:] for k in sc['kit']]) if self.eave else sc; mdl = VG % (sc['set'], sc['set']) if sc.get('set') else None
        if mdl: lo, hi = W.B(mdl); foot = sc.get('foot') or (max(lo[0], 0.5), lo[1], hi[0], hi[1]); hz = min(hi[2], 40.0)
        else: foot = None; hz = 14.0
        need = Counter(k[0] for k in sc['kit'] if k[5]); have = Counter(i.kind for i in self.pool if not i.used and i.area in (sc['area'],) + (('field',) if sc['area'] == 'crash' else ()))
        if any(have[k] < n for k, n in need.items()): self.log.append((sc['id'], 'kit short %s' % dict(need - have))); return False
        soft = sc.get('soft', ()); why = Counter(); best = None
        steps = [0.0] + [s * float(t) for t in range(8, int(sc.get('slide', 48)) + 1, 8) for s in (1, -1)]; outs = (0.0,) if sc.get('lean') or sc.get('open') or not mdl else (0.0, 7.0, 13.0)          # (a wall with an earth foot: the scene stands clear of it)
        for d, oo in [(d, oo) for oo in outs for d in steps]:
            if oo and best is not None: break
            u = sc.get('u', 0.0) + d; o_ = sc.get('off', 1.0) + oo; ox, oy = x - math.sin(a) * u + math.cos(a) * o_, y + math.cos(a) * u + math.sin(a) * o_; fr = (ox, oy, a, float(L.gz(ox, oy))); r = self.try_at(sc, fr, foot, hz, allow, soft)
            if isinstance(r, str): why[r] += 1; continue
            q = (len(r[1]), -len(self.under(fr, foot)) if foot else 0)
            if best is None or q > best[2]: best = (fr, r, q)
            if q == (len(sc['kit']), 0): break
        if best is None: self.log.append((sc['id'], 'no fit: %s' % dict(why.most_common(4)))); return False
        self.commit(sc, best[0], best[1][0], best[1][1], mdl, foot); return True

    def try_at(self, sc, fr, foot, hz, allow, soft):
        """-> a reason, or (plane, kit that fits)"""
        rp = sc.get('road', 24.0); req = [k for k in sc['kit'] if k[5]]; boxes = ([foot] if foot else []) + [self.krect(k) for k in req]
        for b in boxes:
            f = self.rect(fr, b[0] + 1, b[1] + 1, b[2] - 1, b[3] - 1, 1.0, max(hz, 14.0)); g = self.hits(f, allow, soft)
            if g is not None: return 'hits ' + g.get('model', '?').split('/')[-1][:-5]
            if not sc.get('open') and b[0] > -1 and self.geo.box_hits(f['c'][0], f['c'][1], math.degrees(f['a']), f['h'][0], f['h'][1], fr[3] + 3.0, fr[3] + max(hz, 14.0), shrink=1.5): return 'mesh'
            r = self.B._keep_ok(f['c'][0], f['c'][1], math.degrees(f['a']), f['h'][0], f['h'][1], kit_ok=True, h=20.0, road_pad=rp)
            if r: return r
            if any(W_in(self.W, fr, px, py) for px in (b[0], b[2]) for py in (b[1], (b[1] + b[3]) / 2, b[3])): return 'berm'
        if any(self.stem_in(fr, self.krect(k)) for k in req): return 'plant'
        if foot and any(foot[0] - 2 < u < foot[2] + 2 and foot[1] - 2 < v < foot[3] + 2 for u, v in (((x - fr[0]) * math.cos(fr[2]) + (y - fr[1]) * math.sin(fr[2]), (y - fr[1]) * math.cos(fr[2]) - (x - fr[0]) * math.sin(fr[2])) for x, y in self.stakes)): return 'post'
        if not boxes: g = None
        else:
            u0 = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)); g = self.plane(fr, *u0, tol=sc.get('tol', 1.5))
            if g is None: return 'ground'
        ok = list(req)
        for k in sc['kit']:
            if k[5]: continue
            b = self.krect(k)
            if k[3] < 1.0 and any(q[3] < 1.0 and self.ov(self.kfp(k), self.kfp(q)) for q in ok): continue       # another piece stands there
            if k[3] > 5.0:
                if not any(q[3] < k[3] - 5.0 and abs(q[1] - k[1]) < 14.0 and abs(q[2] - k[2]) < 14.0 for q in ok): continue       # nothing under it
                ok.append(k); continue
            if self.stem_in(fr, b): continue
            f = self.rect(fr, *b, 1.0, HGT[k[0]])
            if self.hits(f, allow, soft) is not None or self.geo.box_hits(f['c'][0], f['c'][1], math.degrees(f['a']), f['h'][0], f['h'][1], fr[3] + 3.0, fr[3] + HGT[k[0]], shrink=1.0): continue
            if self.B._keep_ok(f['c'][0], f['c'][1], math.degrees(f['a']), f['h'][0], f['h'][1], kit_ok=True, h=HGT[k[0]] if HGT[k[0]] < 46 else 20.0, road_pad=rp) or any(W_in(self.W, fr, px, py) for px in (b[0], b[2]) for py in (b[1], b[3])): continue
            if self.plane(fr, *b, tol=sc.get('tol', 1.5)) is None: continue
            ok.append(k)
        if req and not self.free_front(fr, [self.krect(k) for k in req if k[3] < 1.0], allow, soft, sc.get('front', FRONT)): return 'front'
        bad = [k for k in ok if not k[5] and k[3] < 1.0 and not self.free_front(fr, [self.krect(k)], allow, soft, sc.get('front', FRONT))]
        ok = [k for k in ok if k not in bad and not (k[3] > 5.0 and any(abs(q[1] - k[1]) < 14.0 and abs(q[2] - k[2]) < 14.0 for q in bad))]
        if not foot and len(ok) < 2: return 'few'
        return (g, ok)

    def take(self, kind, area, x, y, need=True):
        q = [i for i in self.pool if not i.used and i.kind == kind and (i.area == area or (area == 'crash' and i.area == 'field'))]
        if not q or (not need and len(q) <= self.want.get((area, kind), 0)): return None          # the last ones are kept for a later scene that cannot do without them
        i = min(q, key=lambda i: math.hypot(i.o[0] - x, i.o[1] - y)); i.used = True; return i

    def commit(self, sc, fr, g, kit, mdl, foot):
        W = self.W; ox, oy, a, zb = fr; c, s = math.cos(a), math.sin(a); dg = (math.degrees(a) + 180.0) % 360.0 - 180.0; n = 0; ga, gb = (g[0], g[1]) if g is not None else (0.0, 0.0)
        down = []
        for k in kit:
            if k[3] > 5.0 and not any(q[3] < k[3] - 5.0 and abs(q[1] - k[1]) < 14.0 and abs(q[2] - k[2]) < 14.0 for q in down): continue       # what it stands on was not to be had: nothing hangs in the air
            kind, x, y, z, yaw, _ = k; wx, wy = ox + c * x - s * y, oy + s * x + c * y; it = self.take(kind, sc['area'], wx, wy, k[5])
            if it is None: continue
            down.append(k)
            if g is None: pl = self.plane(fr, *self.krect(k), tol=sc.get('tol', 1.5))
            else: pl = g
            zz = pl[0] * wx + pl[1] * wy + pl[2]; pt, rl = self.D._tilt(pl[0], pl[1], dg + yaw); self.move(it, wx, wy, zz + z, dg + yaw, pt, rl, sc['area'], bool(z > 5.0)); n += 1
        if mdl:
            e = W.prop(None, ox, oy, float(ga * ox + gb * oy + g[2] + SET_LIFT), dg, pitch=self.D._tilt(ga, gb, dg)[0], roll=self.D._tilt(ga, gb, dg)[1], stock=mdl, solid='0', reg=False, check=False, tag='slope', fademindist='-1', fademaxdist='0',
                       disableshadows='0' if sc['set'] in ('squadbay', 'kitchen', 'bicycle', 'radio') else '1')
            if e is None: self.log.append((sc['id'], 'World.prop refused')); return
            e.get('entity_properties').attr('bakelighting')[2] = '0' if e.get('entity_properties').attr('bakelighting') else '0'
            f = self.rect(fr, *foot, 0.0, min(W.B(mdl)[1][2], 40.0), model=mdl); W.PL.add(f); self.new.append(e); self.cut += self.under(fr, foot)
        self.done[sc['id']] = dict(set=sc.get('set'), kit=n, of=len(sc['kit']), at=(round(ox), round(oy)), yaw=round(dg, 1)); self.placed.append((sc.get('set'), ox, oy))

    def move(self, it, x, y, z, yaw, pitch, roll, area, stacked):
        """the entity to its new place, with a new footprint"""
        W = self.W; e = it.e; m = self.model_of(it.kind, area, it.name); old = it.p.get('model'); e.attr('origin')[2] = (float(x), float(y), float(z)); e.attr('angles')[2] = (float(pitch), float(yaw), float(roll)); self.swap(it, m)
        W.exc[:] = [q for q in W.exc if not (q[0] == old and abs(q[1] - it.o[0]) < 0.2 and abs(q[2] - it.o[1]) < 0.2)]
        if stacked: W.exc.append([m, round(x, 1), round(y, 1), round(z, 1), 'stack'])
        W.PL.add(W.PL.footprint(m, x, y, z, yaw, (1.0, 1.0, 1.0))); it.now = (x, y, z); self.st['moved'] += 1

    def swap(self, it, m):
        """another model for the same thing (the old rucksack and can)"""
        old = it.p.get('model')
        if m != old: it.p.attr('model')[2] = m; self.W.count[old] = self.W.count.get(old, 1) - 1; self.W.count[m] = self.W.count.get(m, 0) + 1

    # ---- what is left
    def stow(self, area, at, facing, u, most):
        """a tidy row along a wall: crates two high with cans on them, jerry cans, drums, packs"""
        q = [i for i in self.pool if not i.used and i.area == area and i.kind in HGT and i.kind not in ('cot', 'shell') and math.hypot(i.o[0] - at[1], i.o[1] - at[2]) < 760.0]
        if len(q) < 2: return
        q = sorted(q, key=lambda i: math.hypot(i.o[0] - at[1], i.o[1] - at[2]))[:most]; n = Counter(i.kind for i in q); kit = []; y = 0.0
        for k in range((n['crate'] + 1) // 2):
            kit.append(K('crate', 10, y + 18, 0, 89))
            if n['crate'] > 2 * k + 1: kit.append(K('crate', 10, y + 18, 14, 93))
            y += 38.0
        for kind, w, x, yw in (('can', 8.6, 9, 3), ('jerry', 9.0, 9, -3), ('ruck', 22.0, 10, 2), ('drum', 25.5, 14, 90), ('trap', 27.0, 15, 6), ('basket', 43.5, 23, 0), ('jar', 47.0, 25, 90), ('radio', 14.0, 7, 0)):
            m = n[kind]; low = m if kind != 'can' or m < 3 else (m + 1) // 2
            for k in range(low): kit.append(K(kind, x, y + w / 2.0, 0, yw * (1, -1, 0.5)[k % 3])); y += w
            for k in range(m - low): kit.append(K(kind, x, y - w * (low - k) + w * (0.5 if m - low == low else 1.0), 11, 4 - 5 * (k % 2)))
            y += 3.0 if m else 0.0
        kit = [k[:2] + (k[2] - y / 2.0,) + k[3:] for k in kit]; any(self.scene(dict(id='stow %s %d,%d %d' % (area, at[1], at[2], q_), kit=kit, area=area, at=at, facing=q_, u=u, slide=72, road=16.0, tol=2.2)) for q_ in (facing if isinstance(facing, tuple) else (facing,)))

    def rest(self):
        """kit no scene took: it stays when it stands clear of the new scenes and the roads and among others, else it goes"""
        left = [i for i in self.pool if not i.used]; pos = [i.now[:2] for i in self.pool if i.used]; PL = self.W.PL; keep = list(left)
        for i in left:          # the old footprints are out of the placer: does a new scene stand there now
            rd, hw = L.road_dist(np.array([i.o[0]]), np.array([i.o[1]])); f = PL.footprint(i.p.get('model'), *i.o, float(i.e.get('angles')[1]), (1.0, 1.0, 1.0)); i.f2 = f
            q = np.array(self.stakes, float).reshape(-1, 2)
            if i.kind == 'fence' or (np.hypot(q[:, 0] - i.o[0], q[:, 1] - i.o[1]) < max(f['h']) + 2.0).any() or rd[0] < hw[0] + 8.0 or self.hits(dict(f, h=(max(f['h'][0] - 1, 1), max(f['h'][1] - 1, 1))), soft=('keepout/',)) is not None: keep.remove(i)
        others = [f['c'] for f in PL.items if f['z'][0] < 1e7 and not f.get('model', '').startswith('keepout/') and 8.0 < f['z'][1] - f['z'][0] < 64.0 and max(f['h']) < 50.0]
        for _ in range(4):
            q = pos + [i.o[:2] for i in keep] + others; T = np.array(q, float).reshape(-1, 2); k2 = [i for i in keep if (np.hypot(T[:, 0] - i.o[0], T[:, 1] - i.o[1]) < NEAR).sum() - 1 >= 2]
            if len(k2) == len(keep): break
            keep = k2
        gone = set()
        for i in left:
            if i in keep: self.W.PL.add(i.f2); self.swap(i, self.model_of(i.kind, i.area, i.name)); i.now = i.o; self.st['kept'] += 1
            else: gone.add(id(i.e)); self.st['removed'] += 1; m = i.p.get('model'); self.W.count[m] = self.W.count.get(m, 1) - 1; self.W.exc[:] = [q for q in self.W.exc if not (q[0] == m and abs(q[1] - i.o[0]) < 0.2 and abs(q[2] - i.o[1]) < 0.2)]
        for e in {id(e): e for e in self.cut}.values(): gone.add(id(e)); m = e.get('entity_properties').get('model'); self.W.count[m] = self.W.count.get(m, 1) - 1; self.st['plants'] += 1
        import vmaplib as VL
        VL.new_children[:] = [c for c in VL.new_children if id(c) not in gone]; VL.counts['prop_static'] = VL.counts.get('prop_static', len(gone)) - len(gone)

    def run(self):
        for i in self.pool: self.lift(i)
        self.want = Counter((sc['area'], k[0]) for sc in SCENES if sc['id'] not in SKIP for k in sc['kit'] if k[5])          # what the scenes still to come cannot do without
        for sc in SCENES:
            for k in sc['kit'] if sc['id'] not in SKIP else (): self.want[(sc['area'], k[0])] -= bool(k[5])
            if sc['id'] in SKIP or any(st == sc['set'] and math.hypot(x - sc['at'][1], y - sc['at'][2]) < 1500.0 for st, x, y in self.placed): continue
            for fc in (sc['facing'],) + tuple(sc.get('alts', ())):
                if self.scene(dict(sc, facing=fc)): break
        for s in STOWS: self.stow(*s)
        self.rest(); return self


def W_in(W, fr, x, y): c, s = math.cos(fr[2]), math.sin(fr[2]); return W.in_berm(fr[0] + c * x - s * y, fr[1] + s * x + c * y, 2.0)


LAST = None


def build(W):
    """-> stats. MV_VIGNETTE=0: off"""
    global LAST
    if not ON or not getattr(W, 'story_kit', None): return dict(off=True)
    miss = [n for n in sorted({s['set'] for s in SCENES} | {'ruck', 'ruck_t', 'can'}) if not os.path.exists(os.path.join(W.out, VG % (n, n)))]
    if miss: print('vignettes: OFF, models not built: %s (python p_vignette.py)' % ', '.join(miss)); return dict(off=True, missing=miss)
    for old, new in (('ammo_can', 'can'), ('rucksack', 'ruck')):      # the layers after this one (mv_dress_mil, mv_dress_temple) place the same things: the new models for them too
        if hasattr(W, 'lod_swap'): W.lod_swap['models/mv/%s/%s.vmdl' % (old, old)] = VG % (new, new)
    S = LAST = Stage(W).run(); st = dict(pool=len(S.pool), scenes=len(S.new), **S.st); st['net'] = st['scenes'] - st.get('removed', 0) - st.get('plants', 0); W.vignettes = S.done
    print('vignettes (round 7 C): %d pieces of kit: %d moved into %d scenes and %d rows, %d stay, %d gone, %d small plants under the sets gone; net props %+d' % (len(S.pool), st.get('moved', 0), len(S.new), len(S.done) - len(S.new), st.get('kept', 0), st.get('removed', 0), st.get('plants', 0), st['net']))
    for k, v in S.done.items(): print('  %-5s %-9s at %s yaw %.0f, kit %d of %d' % (k, v['set'] or 'row', v['at'], v['yaw'], v['kit'], v['of'])) if VERBOSE or v['set'] else None
    for k, v in S.log: print('  %s left out: %s' % (k, v)) if VERBOSE or not k.startswith('stow') else None
    return st
