"""mg_monsoon: the civilian side, lived in and just abandoned. Roadside shrines, wells, and small scenes with one idea each in the village
(flag C), at the farm and the paddies and beside the paths. The table of scenes (place, idea, props, why there): design/monsoon_village/SCENES.md

build(W) -> stats dict. Called last in mv_places.build() (after drop_gopura), so every pass before it draws and places as without it.
MV_VILLAGE_LIFE=0: off. MV_VILLAGE_LIFE_SKIP=meal,kite: those scenes off. Own random stream (SEED), used for small yaw jitter only.

Rules
  whole scenes: every piece of a scene is tested before the first is placed; one refusal drops the scene (the reason is in the stats)
  taken: a scene is skipped when its anchor is gone, when another prop stands in a piece's place, or when a group that already reads as a
    scene (GROUP_N or more loose props linked by LINK u) comes within GAP (250 u) of it. A scene that dresses such a group names it (joins)
  keep-outs: mv_dress_mil's own (roads, flag poles and cloth, spawns, aid stations, tunnel mouths, gun seats) plus hut doorsteps
  solid: the wells, the shrines and their bases, the garden beds, and a jar that was solid where it stood before. Everything else is solid 0
  existing dressing is moved before new is added: jars to the wells, fish traps from the yard to the boat
  no per-prop fades. Low plants (under 45 u) that stood in a scene's core are taken out: people sit and work there
Ropes, stakes, the mat and the kite are non-solid world meshes (polymesh_open sorts a mesh's materials and check_play tells a non-solid one by the
first: it must be the rope's, the mat's or the silk's, never the bamboo's alone); worn earth is mv_overlay's border strip, draped on the terrain.
Simulated: nothing here has been seen in game. AI-generated (Claude) for skink52, 22 Dec 2026.
"""
import math, os
import numpy as np
import layout as L

SEED = 7401
GAP, LINK, GROUP_N = 250.0, 75.0, 4
ROPE_MAT = 'materials/models/props/de_nuke/crane_wires.vmat'          # stock, dark
BAMBOO_MAT = 'materials/wood/hr_w/hr_bamboo_01.vmat'
MAT_MAT = 'materials/models/props/de_dust/hr_dust/dust_grain_basket/dust_grain_basket_color.vmat'
SILK_MAT = 'materials/models/mv/parachute_silk/parachute_silk.vmat'   # ours (p_wreck.parachute_silk): the kite is cut from drop-zone silk
STONE_MAT = 'materials/de_ancient/hr_ancient_wall_stone_01_grey_wet.vmat'
AZ = 'models/props/de_aztec/hr_aztec/'
DU = 'models/props/de_dust/hr_dust/'
M = dict(well='models/mv/well/well.vmdl', shrine='models/mv/shrine/shrine.vmdl', slabs='models/mv/paving_slabs/paving_slabs.vmdl',
         seedling='models/mv/rice_clump_a/rice_clump_a.vmdl', taro='models/mv/ext/rs_taro/rs_taro.vmdl', wbucket='models/cs_italy/props/bucket/wood_bucket_1.vmdl',
         carry=AZ + 'aztec_archaeology/aztec_archaeology_tools_leather_basket_01_empty.vmdl', hoe=AZ + 'aztec_archaeology/aztec_archaeology_tools_hoe_01.vmdl',
         bowl=AZ + 'aztec_pottery/aztec_pottery_bowl_02.vmdl', cup=AZ + 'aztec_pottery/aztec_pottery_cup_01.vmdl', vase=AZ + 'aztec_pottery/aztec_pottery_vase_03.vmdl',
         pot=DU + 'dust_pottery/terracotta_pot_01.vmdl', kettle='models/props/gg_tibet/dishteakettle.vmdl', flowers='models/foliage/weeds/ground_tall_plant_flowers_01b.vmdl',
         candles='models/props/de_ancient/ancient_lighting/ancient_lighting_candle_cluster_01_lit.vmdl')
# loose dressing: what makes a group read as a scene (not flora, stone kit, buildings, stakes)
LOOSE = ('crate', 'ammo', 'sack', 'basket', 'jar', 'pottery', 'bucket', 'rucksack', 'tarp', 'drum', 'jerry', 'toolbox', 'cable_spool', 'bowl', 'cup_', 'vase',
         'kettle', 'lantern', 'radio', 'cot', 'mattress', 'sleeping', 'cart', 'fish_trap', 'cook_fire', 'chair', 'pallet', 'tools_')
SOFT = ('foliage', 'fern', 'grass', 'plant', 'leaves', 'weeds', 'rice_row', 'rice_clump', 'zone_stake', 'puddle', 'taro', 'yucca', 'bush', 'nypa', 'flowers', 'lily')
LOW = ('fern', 'grass', 'weeds/', 'leaves', 'generic_leaf', 'taro', 'foliage3_small', 'foliage_small', 'foliage2_ground')


class Skip(Exception): pass


# loose kit the scenes below stand on or move themselves: (model, x, y, within). mv_vignette leaves it where it is (map join: it had gathered it all, and
# the fishing scene and both wells were left out)
ANCHOR_KIT = [('water_jar', -792, 2225, 40), ('rice_basket', -340, 2529, 30), ('water_jar', -2653, -2147, 40),
              ('fish_trap', -150, 2102, 40), ('fish_trap', 23, 2722, 40), ('fish_trap', -657, 2683, 40), ('fish_trap', -606, 2738, 40)]


def anchor_kit(name, x, y): return os.environ.get('MV_VILLAGE_LIFE', '1') != '0' and any(name == n and math.hypot(x - a, y - b) < r for n, a, b, r in ANCHOR_KIT)


def loc(x, y, yaw, lx, ly):
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    return x + c * lx - s * ly, y + s * lx + c * ly


class Life:
    def __init__(self, W):
        import mv_dress_mil as MIL, mv_overlay as OV, vmaplib as VL
        self.W, self.MIL, self.OV, self.VL = W, MIL, OV, VL
        self.rng = np.random.RandomState(SEED)
        k = object.__new__(MIL.Builder); k.W = W; k._keepouts(); self.K = k         # its keep-out discs and _keep_ok only
        self.rows = []                                                             # (element, model, x, y, z, yaw, scale) of every prop_static
        for e in VL.new_children:
            if getattr(e, 'type', None) != 'CMapEntity': continue
            r = self._row(e)
            if r: self.rows.append(r)
        self.mine = []; self.done = {}; self.skipped = {}; self.parts = []; self.stone = []
        self.st = dict(props=0, moved=0, cleared=0)
        self.C = OV.Collector(); self.occ = None; self.marks = []; self.done_marks = []

    @staticmethod
    def _row(e):
        ep = e.get('entity_properties')
        if ep.get('classname') != 'prop_static': return None
        o, a, s = e.get('origin'), e.get('angles') or (0, 0, 0), e.get('scales') or (1, 1, 1)
        return (e, ep.get('model') or '', float(o[0]), float(o[1]), float(o[2]), float(a[1]), float(s[0]))

    # ---- reading the map
    def z(self, x, y): return self.OV.mesh_z(np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(y, float)))

    def find(self, name, x, y, r):
        """the prop called `name` nearest (x, y) within r -> its row; Skip when it is not there (the scene's anchor is gone)"""
        b = min((q for q in self.rows if q[1].endswith('/%s.vmdl' % name)), key=lambda q: math.hypot(q[2] - x, q[3] - y), default=None)
        if b is None or math.hypot(b[2] - x, b[3] - y) > r: raise Skip('no %s at (%.0f, %.0f)' % (name, x, y))
        return b

    def groups_ok(self, x, y, joins, own):
        """no group of loose props within GAP of (x, y), unless it holds one of `joins` or only the scene's own pieces"""
        P = [q for q in self.rows if any(k in q[1] for k in LOOSE) and math.hypot(q[2] - x, q[3] - y) < GAP + 300.0 and id(q[0]) not in own]
        left = set(range(len(P)))
        while left:
            g = [left.pop()]; i = 0
            while i < len(g):
                a = P[g[i]]; near = [j for j in left if math.hypot(P[j][2] - a[2], P[j][3] - a[3]) < LINK]
                left -= set(near); g += near; i += 1
            if len(g) < GROUP_N: continue
            d = min(math.hypot(P[j][2] - x, P[j][3] - y) for j in g)
            if d < GAP and not any(k in P[j][1] for j in g for k in joins):
                raise Skip('a group of %d (%s) stands %.0f u away' % (len(g), P[g[0]][1].split('/')[-1][:-5], d))

    # ---- one scene
    def scene(self, name, x, y, items, r_clear=0.0, joins=(), extra=None, moves=(), gone=()):
        """items: dicts m (key of M), x, y, yaw, and s scale, solid, pitch, roll, dz, flat (no overlap test: slabs, puddles), up (stays plumb),
        on (z given by the caller), road (may lie over a road's edge). moves: (row, x, y, yaw, solid). extra(): meshes, once all is placed"""
        if name in self.off: self.skipped[name] = 'switched off'; return False
        try:
            own = {id(m[0][0]) for m in moves} | {id(g[0]) for g in gone}
            self.groups_ok(x, y, joins, own)
            todo = []
            for it in items: todo.append(self.fit(it, own, todo))
            for (row, mx, my, myaw, solid) in moves:
                todo.append(self.fit(dict(path=row[1], x=mx, y=my, yaw=myaw, s=row[6], solid=solid, row=row), own, todo))
        except Skip as e:
            self.skipped[name] = str(e); return False
        n = 0; self.drop(gone)
        if r_clear: self.clear(x, y, r_clear)
        for p in todo:
            if p.get('row') is not None: self.move(p)
            else: self.put(p); n += 1
        if extra is not None: extra()
        self.done[name] = dict(at=(round(x), round(y)), new=n, moved=len(moves)); self.st['props'] += n; self.st['moved'] += len(moves)
        self.mine.append((name, x, y)); return True

    def fit(self, it, own, todo):
        """the item's z and tilt from the terrain mesh under it, and every test -> a placement; Skip with the reason"""
        p = dict(it); path = p.get('path') or M[p['m']]; p['path'] = path; nm = path.split('/')[-1][:-5]
        s = p.setdefault('s', 1.0); yaw = p['yaw']; lo, hi = self.W.B(path); x, y = p['x'], p['y']
        cx, cy = loc(x, y, yaw, (lo[0] + hi[0]) / 2 * s, (lo[1] + hi[1]) / 2 * s); hx, hy = (hi[0] - lo[0]) / 2 * s, (hi[1] - lo[1]) / 2 * s
        p.setdefault('pitch', 0.0); p.setdefault('roll', 0.0); p.setdefault('solid', '0')
        pts = [loc(cx, cy, yaw, u * hx * (1.0 if p.get('flat') else 0.8), v * hy * (1.0 if p.get('flat') else 0.8)) for u in (-1, 0, 1) for v in (-1, 0, 1)]
        X = np.array([(q[0], q[1], 1.0) for q in pts]); Z = self.z(X[:, 0], X[:, 1])
        if p.get('on') is None:
            if p.get('up') or p['pitch'] or p['roll']:                       # stands plumb: on the lowest ground under it, never floating
                base = float(Z.min()); span = float(Z.max() - Z.min())
                if span > p.get('span', 4.0): raise Skip('%s: %.1f u of fall under it' % (nm, span))
                p['z'] = base + p.get('dz', 0.0)
            else:                                                             # lies on the ground: tilted with it
                (ga, gb, gc), *_ = np.linalg.lstsq(X, Z, rcond=None)
                pl = X @ np.array([ga, gb, gc]); gc += float((Z - pl).max()); gap = float((X @ np.array([ga, gb, gc]) - Z).max())
                if gap > p.get('gap', 3.0): raise Skip('%s: the ground bends %.1f u under it' % (nm, gap))
                tp, tr = self.MIL._tilt(ga, gb, yaw); p['pitch'], p['roll'] = tp, tr
                p['z'] = float(ga * x + gb * y + gc) + p.get('dz', 0.0) - gap * 0.5
        else: p['z'] = p['on']
        if p['z'] < L.WATER_Z + 6.0: raise Skip('%s: under water' % nm)
        why = None if p.get('road') else self.K._keep_ok(cx, cy, yaw, hx, hy, h=hi[2] * s, kit_ok=True, road_pad=6.0)
        if why and not (why == 'disc' and p.get('beside')): raise Skip('%s: keep-out %s' % (nm, why))      # (a small piece that hugs a standing solid narrows nothing)
        if p.get('base'):                                                      # a shrine: its stone base is what must stand clear, of tall plants' stems too
            cx, cy, hx, hy = p['base']
            for q in self.rows:
                if any(k in q[1] for k in SOFT) and self.W.B(q[1])[1][2] * q[6] >= 45.0 and self.MIL._rect_dist(q[2], q[3], cx, cy, yaw, hx, hy) < 24.0: raise Skip('%s: a %s grows there' % (nm, q[1].split('/')[-1][:-5]))
        f = dict(c=(cx, cy), h=(max(hx - 0.5, 0.5), max(hy - 0.5, 0.5)), a=math.radians(yaw), z=(p['z'] + 0.5, p['z'] + max(hi[2] * s, 2.0)), model=path); p['f'] = f
        if not p.get('flat') and (p.get('on') is None or p.get('base')):
            PL = self.W.PL; seen = set()
            for k in PL._keys(f):
                for idx in PL.grid.get(k, ()):
                    if idx in seen: continue
                    seen.add(idx); g = PL.items[idx]; gm = g.get('model', '')
                    if gm.startswith('keepout/') and gm != 'keepout/doorstep.vmdl' or gm == 'probe' or any(q in gm for q in SOFT): continue
                    if p.get('eaves') and '/hooch_' in gm: continue
                    if not PL.overlap(f, g, PL.skip_degenerate) or any(self._same(g, r) for r in self.rows if id(r[0]) in own): continue
                    if p.get('beside') and p['beside'] in gm: continue
                    raise Skip('%s: %s in the way' % (nm, gm.split('/')[-1][:-5]))
            for q in todo:
                if not q.get('flat') and q.get('on') is None and not p.get('touch') and PL.overlap(f, q['f'], False): raise Skip('%s: through its own %s' % (nm, q['path'].split('/')[-1][:-5]))
        return p

    @staticmethod
    def _same(g, r): return g.get('model') == r[1] and math.hypot(g['c'][0] - r[2], g['c'][1] - r[3]) < 30.0

    def put(self, p):
        e = self.W.prop(None, p['x'], p['y'], p['z'], p['yaw'], pitch=p['pitch'], roll=p['roll'], scale=p['s'], stock=p['path'], solid=p['solid'],
                        reg=not p.get('flat'), tag='rock' if p.get('flat') else 'village', fademindist='-1', fademaxdist='0')
        if e is None: raise RuntimeError('mv_village_life: World.prop refused %s at (%.0f, %.0f) after every test passed' % (p['path'], p['x'], p['y']))
        kv = e.get('entity_properties'); kv.attrs[:] = [a for a in kv.attrs if a[0] not in ('fademindist', 'fademaxdist')]      # no per-prop fades
        self.rows.append(self._row(e))

    def move(self, p):
        """an existing prop to its new place: the entity, its footprint and its line in the exception list"""
        e, m, x, y, z, yaw, s = p['row']; PL = self.W.PL
        for idx, g in enumerate(PL.items):
            if self._same(g, p['row']): PL.items[idx] = dict(g, h=(0.0, 0.0), z=(-1e6, -1e6), model='keepout/moved.vmdl')
        e.attr('origin')[2] = tuple(float(v) for v in (p['x'], p['y'], p['z'])); e.attr('angles')[2] = tuple(float(v) for v in (p['pitch'], p['yaw'], p['roll']))
        for a in e.get('entity_properties').attrs:
            if a[0] == 'solid' and p['solid'] is not None: a[2] = p['solid']
        PL.add(p['f']); self.W.exc.append([m, round(p['x'], 1), round(p['y'], 1), round(p['z'], 1), 'village'])
        self.rows = [r for r in self.rows if r[0] is not e] + [self._row(e)]

    def clear(self, x, y, r):
        """low plants whose origin is in the scene's core go (trodden down); nothing 45 u or taller: that is concealment"""
        out = []
        for q in self.rows:
            if math.hypot(q[2] - x, q[3] - y) < r and any(k in q[1] for k in LOW) and 'rock' not in q[1] and self.W.B(q[1])[1][2] * q[6] < 45.0: out.append(q)
        self.drop(out); self.st['cleared'] += len(out)

    def drop(self, rows):
        if not rows: return
        gone = {id(q[0]) for q in rows}; PL = self.W.PL
        for q in rows:
            self.W.count[q[1]] = self.W.count.get(q[1], 1) - 1
            for idx, g in enumerate(PL.items):
                if self._same(g, q): PL.items[idx] = dict(g, h=(0.0, 0.0), z=(-1e6, -1e6), model='keepout/moved.vmdl')
        self.VL.new_children[:] = [c for c in self.VL.new_children if id(c) not in gone]; self.rows = [q for q in self.rows if id(q[0]) not in gone]
        self.VL.counts['prop_static'] = self.VL.counts.get('prop_static', len(gone)) - len(gone); self.st['removed'] = self.st.get('removed', 0) + len(gone)

    # ---- meshes
    def tube(self, pts, r, mat, sides=6):
        V, F, UV = self.MIL.tube(np.asarray(pts, float), r, sides); self.parts.append((mat, V, F, UV))

    def slab(self, c, ax, ay, n, hx, hy, t, mat, uv, taper=None):
        """a closed thin box: centre c, unit axes ax ay n, half sizes hx hy, thickness t; uv = (u0, v0, u1, v1) over its broad faces. taper: a diamond
        with its cross spar at this fraction of the length"""
        c, ax, ay, n = (np.asarray(v, float) for v in (c, ax, ay, n))
        P2 = [(-1, -1), (1, -1), (1, 1), (-1, 1)] if taper is None else [(-1.0, 0.0), (taper, -1.0), (1.0, 0.0), (taper, 1.0)]
        lo = [tuple(c + ax * hx * a + ay * hy * b - n * t / 2) for a, b in P2]; hi = [tuple(c + ax * hx * a + ay * hy * b + n * t / 2) for a, b in P2]
        q = [(uv[0] + (uv[2] - uv[0]) * (a + 1) / 2, uv[1] + (uv[3] - uv[1]) * (b + 1) / 2) for a, b in P2]
        F = [[4, 5, 6, 7], [3, 2, 1, 0]]; UV = [q, q[::-1]]
        for i in range(4):
            j = (i + 1) % 4; F.append([i, j, j + 4, i + 4]); UV.append([q[i], q[j], q[j], q[i]])
        self.parts.append((mat, lo + hi, F, UV))

    def plinth(self, x, y, yaw, hx, hy, top):
        """the levelled stone base a shrine stands on where the ground falls: from 4 u under the lowest ground to `top`"""
        pts = [loc(x, y, yaw, u * hx, v * hy) for u in (-1, 1) for v in (-1, 1)]; z0 = float(self.z([p[0] for p in pts], [p[1] for p in pts]).min()) - 4.0
        a = math.radians(yaw); ax = (math.cos(a), math.sin(a), 0.0); ay = (-math.sin(a), math.cos(a), 0.0); H = top - z0; R = 128.0
        c = np.array([x, y, z0]); C8 = [tuple(c + np.array(ax) * u * hx + np.array(ay) * v * hy + np.array((0, 0, w))) for w in (0.0, H) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        F = [[4, 5, 6, 7], [3, 2, 1, 0]]; q = [(0, 0), (2 * hx / R, 0), (2 * hx / R, 2 * hy / R), (0, 2 * hy / R)]; UV = [q, q[::-1]]
        for i in range(4):
            j = (i + 1) % 4; w = 2 * (hx if i % 2 == 0 else hy) / R; F.append([i, j, j + 4, i + 4]); UV.append([(0, H / R), (w, H / R), (w, 0), (0, 0)])
        self.stone.append((C8, F, UV, STONE_MAT))

    def bed(self, pts):
        """a raised garden bed of wet earth along pts: 6 u high, sloped sides, following the ground"""
        import mv_terrain as TER
        V, F, UV = [], [], []; sec = ((-15.0, -4.0), (-9.0, 5.0), (9.0, 5.0), (15.0, -4.0)); n = len(pts); s = 0.0
        for i, (x, y) in enumerate(pts):
            for (o, h) in sec: V.append((x, y + o, float(self.z(x, y + o)[0]) + h))
        for i in range(n - 1):
            for k in range(4):
                a, b = i * 4 + k, i * 4 + (k + 1) % 4; F.append([a, a + 4, b + 4, b][::-1]); UV.append([(V[q][0] / 128.0, (V[q][1] + (30.0 if k == 3 else 0.0)) / 128.0) for q in F[-1]])
        for c in ([0, 1, 2, 3], [(n - 1) * 4 + k for k in (3, 2, 1, 0)]): F.append(c[::-1]); UV.append([(V[q][1] / 128.0, V[q][2] / 128.0) for q in F[-1]])
        self.stone.append((V, F, UV, TER.ground_mat('materials/de_ancient/hr_ancient_ground_mud_03_wet.vmat')))

    def write(self):
        import vmesh
        for m_, wh in ((MAT_MAT, (1024, 1024)), (SILK_MAT, (1024, 1024))): vmesh.TEX_SIZE.setdefault(m_, wh)
        near = {}
        for q in self.parts:                                    # one mesh per place (1,024-u cells), so none spans the valley
            v = np.asarray(q[1], float); near.setdefault((int(v[:, 0].mean() // 1024), int(v[:, 1].mean() // 1024)), []).append(q)
        for key in sorted(near):
            V, F, UV, mats = [], [], [], []
            for mat, v, f, uv in near[key]:
                o = len(V); V += [tuple(p) for p in v]; F += [[i + o for i in fc] for fc in f]; UV += uv; mats += [mat] * len(f)
            vmesh.mesh_node(vmesh.polymesh_open(V, F, mats, uvs=UV, smooth=50.0), self.W.group, bake=False, shadows=True, visexclude=True, physics='none', smoothing=50.0)
        for V, F, UV, mat in self.stone:                        # the shrines' bases and the garden beds: one can stand on them
            vmesh.mesh_node(vmesh.polymesh_open(V, F, [mat] * len(F), uvs=UV), self.W.group, visexclude=True)
        self.st['meshes'] = len(near) + len(self.stone); self.st['mesh_tris'] = sum(len(f) - 2 for q in self.parts for f in q[2])
        self.st['ground'] = self.draw_marks()

    # ---- worn earth
    def draw_marks(self):
        """paths, wet aprons, run-off: mv_overlay's border strip (dense edge v 1, fading to v 0), draped, clear of every earlier ground mark"""
        OV = self.OV; self.occ = OV._Occ(self.W); n = {}
        # fix round 23 Dec: the raster above knows nothing of mv_overlay's own marks (road ruts, the grass crown between them, scorches ...), so a
        # worn path across the road lay in the same plane as its crown strip (check_world 15: 1,621 u2 z-fighting at (-424, 2454))
        mk = getattr(OV, 'MARKS_OCC', [None])[0]
        if mk is not None: self.occ.R |= mk.R
        for (name, pts, w, tint, a0, a1) in self.marks:
            ring = pts[0] == pts[-1] or math.dist(pts[0], pts[-1]) < 0.01
            P, s = OV._line(pts, step=12.0, sigma=0.0 if ring else 2.0)
            if len(P) < 4: continue
            if ring: P[-1] = P[0]
            wd = w * (1.0 + (0.12 if ring else 0.25) * OV.fbm1(2 * math.pi * s / s[-1] if ring else s, SEED + len(n), 1.0 if ring else 55.0))
            if ring: wd[-1] = wd[0]
            t = np.gradient(P, axis=0)
            if ring: t[0] = t[-1] = P[1] - P[-2]
            t /= np.maximum(np.linalg.norm(t, axis=1), 1e-9)[:, None]; nr = np.stack([-t[:, 1], t[:, 0]], 1); k = np.array([-1.0, -0.5, 0.0, 0.5, 1.0])
            Pg = P[:, None, :] + nr[:, None, :] * (wd[:, None] * k[None, :])[:, :, None]
            ok = OV._vok(Pg[..., 0].ravel(), Pg[..., 1].ravel(), self.occ, slope=48.0 if name.startswith('ditch') else 35.0).reshape(len(P), 5).all(1)          # whole stations only: no stepped edge
            fade = np.zeros(len(P)); i = 0
            while i < len(P):
                if not ok[i]: i += 1; continue
                e = i
                while e + 1 < len(P) and ok[e + 1]: e += 1
                if e - i >= 5:
                    d0 = s[i:e + 1] - s[i]; d1 = s[e] - s[i:e + 1]
                    whole = ring and i == 0 and e == len(P) - 1
                    fade[i:e + 1] = 1.0 if whole else np.minimum(np.clip(d0 / 36.0 + (a0 if i == 0 else 0.0), 0, 1), np.clip(d1 / 36.0 + (a1 if e == len(P) - 1 else 0.0), 0, 1))
                else: ok[i:e + 1] = False
                i = e + 1
            for half in ((0, 1, 2), (2, 3, 4)):                 # two halves, the dense edges meeting on the line
                V2, QA, ij = OV._quads_of(Pg[:, half], np.repeat(ok[:, None], 3, 1))
                if not len(QA): continue
                T = np.ones((len(V2), 4)); T[:, :3] = tint; T[:, 3] = np.repeat(fade, 3)
                uv = OV._grid_uv(QA, lambda vi: (float(s[vi // 3] / (4.0 * w)), float(0.98 - 0.96 * abs(k[half[vi % 3]]))))
                OV._ground_piece(self.C, self.occ, V2, QA, uv, OV.GROUND_DIRT, tint=T, kind='village', claim=False); n[name] = n.get(name, 0) + len(QA)
                self.done_marks.append(np.c_[V2, np.zeros(len(V2))][np.r_[QA[:, [0, 1, 2]], QA[:, [0, 2, 3]]]])
            for q in self.done_marks: self.occ.claim(q.reshape(-1, 3), np.arange(len(q) * 3).reshape(-1, 3))
            self.done_marks = []
        self.st['ground_meshes'] = self.C.write(self.W.group); return n

    def path(self, name, pts, w=17.0, tint=(0.86, 0.84, 0.8), ends=(0.15, 0.15)): self.marks.append((name, pts, w, tint, *ends))

    def apron(self, name, x, y, r=74.0, w=22.0):
        """wet earth trodden round a well: a ring of the same strip, darker"""
        self.marks.append((name, [(x + r * math.cos(math.radians(a)), y + r * math.sin(math.radians(a))) for a in np.arange(0.0, 361.0, 15.0)], w, (0.55, 0.52, 0.48), 1.0, 1.0))


# ---------------------------------------------------------------- the scenes
OFFER = dict(candles=(25.0, 0.0, 0.7), bowl=(25.0, 11.0, 0.27), cup=(26.0, 17.0, 0.3), vase=(23.5, -13.0, 0.5), flowers=(23.5, -13.0, 0.3))


def offerings(x, y, yaw, z, what):
    """on the stone step at the shrine's open side, under its roof: a few of OFFER, not the same at every shrine"""
    out = []
    for m in what:
        lx, ly, s = OFFER[m]; px, py = loc(x, y, yaw, lx, ly); out.append(dict(m=m, x=px, y=py, yaw=yaw + 35.0 * len(out), s=s, up=True, touch=True, beside='shrine', on=z))
    return out


def shrine_new(A, name, x, y, yaw, what, by_hand=False):
    """a new spirit house on a levelled stone base; the offerings stand on the base's front step"""
    hx, hy = 38.5, 32.0; cx, cy = loc(x, y, yaw, 1.5, 0.0)      # the whole roof's drip line
    Z = A.z(*zip(*[loc(cx, cy, yaw, u * hx, v * hy) for u in (-1, 0, 1) for v in (-1, 0, 1)])); top = float(Z.max()) + 2.0
    if float(Z.max() - Z.min()) > 16.0: A.skipped[name] = 'the ground falls %.1f u under its base' % (Z.max() - Z.min()); return
    its = [dict(m='shrine', x=x, y=y, yaw=yaw, solid='6', up=True, on=top, base=(cx, cy, hx, hy), road=by_hand)] + [dict(o, road=True) if by_hand else o for o in offerings(x, y, yaw, top, what)]
    A.scene(name, x, y, its, r_clear=60.0, extra=lambda: A.plinth(cx, cy, yaw, hx, hy, top))


def build(W):
    if os.environ.get('MV_VILLAGE_LIFE', '1') == '0': return dict(off=True)
    A = Life(W); A.off = set(filter(None, os.environ.get('MV_VILLAGE_LIFE_SKIP', '').split(','))); rng = A.rng
    j = lambda a=8.0: float(rng.uniform(-a, a))

    # ---- shrines
    def village_shrine():
        s = A.find('shrine', -414, 2692, 60); x, y, a = s[2], s[3], s[5]; top = s[4] + 3.0; c = loc(x, y, a, 6.0, 0.0)
        A.scene('shrine_village', x, y, offerings(x, y, a, top, ('candles', 'bowl', 'vase', 'flowers')), extra=lambda: A.plinth(*c, a, 27.0, 24.0, top))
    # skink52, 25 Dec: it stood in the middle of the path at (-1636, -1542). Now on the grass at the crossroads south of the paddies, facing both paths; by hand, so without
    # the keep-out test (the paddies' zone reaches 100 u past their edge); the first place that is free
    for sx, sy in ((-1742.0, -1836.0), (-1730.0, -1830.0), (-1716.0, -1836.0), (-1702.0, -1840.0), (-1752.0, -1826.0), (-1760.0, -1836.0)):
        shrine_new(A, 'shrine_paddies', sx, sy, -60.0, ('candles', 'bowl', 'vase', 'flowers'), by_hand=True)
        if 'shrine_paddies' in A.done: A.skipped.pop('shrine_paddies', None); break
    shrine_new(A, 'shrine_banyan', -488.0, -1998.0, -104.0, ('candles', 'cup'))

    # ---- wells
    def village_well():
        w = A.find('well', -410, 2510, 60); x, y = w[2], w[3]
        jar = A.find('water_jar', -792, 2225, 40); b = A.find('rice_basket', -340, 2529, 30)      # the heaped rice basket stood out in the rain: the jar takes its place
        A.scene('well_village', x, y, [dict(m='slabs', x=x, y=y, yaw=20.0, s=0.5, flat=True, dz=1.4, road=True), dict(m='wbucket', x=x - 21, y=y + 58, yaw=30.0 + j(), s=0.55, up=True, beside='well')],
                moves=[(jar, b[2] - 4, b[3] + 8, 40.0, None)], gone=[b], extra=lambda: A.apron('well_village', x, y), joins=('well', 'supply_crate', 'cook_fire'))

    def farm_well():
        x, y = -2642.0, -2130.0; jar = A.find('water_jar', -2653, -2147, 40)
        def more():
            A.apron('well_farm', x, y, r=66.0, w=17.0)
            A.marks.append(('ditch_farm', [(-2690, -2066), (-2702, -2046), (-2716, -2020), (-2722, -1992), (-2716, -1966)], 13.0, (0.42, 0.4, 0.38), 0.6, 0.4))
        A.scene('well_farm', x, y, [dict(m='well', x=x, y=y, yaw=-12.0, solid='6', up=True), dict(m='slabs', x=x, y=y, yaw=-12.0, s=0.5, flat=True, dz=1.4),
                dict(m='wbucket', x=x - 60, y=y + 13, yaw=-12.0 + j(), s=0.55, up=True)],
                moves=[(jar, -2573.0, -2112.0, -12.0, None)], extra=more, joins=('flour_sack', 'detruis_sack', 'water_jar', 'rice_basket'))

    # ---- the village
    def meal():
        x, y, yaw = -818.0, 2208.0, 6.0; A.find('cook_fire', -737, 2254, 60); g = float(A.z(x, y)[0]); its = []
        for (m, lx, ly, s, r) in (('pot', 0, 2, 0.6, 0), ('bowl', -15, -9, 0.27, 0), ('bowl', 17, 8, 0.27, 118), ('cup', 10, -13, 0.3, 0)):
            px, py = loc(x, y, yaw, lx, ly); its.append(dict(m=m, x=px, y=py, yaw=j(180), s=s, up=True, touch=True, roll=float(r), on=g + 1.5 + (3.9 if r else 0.0)))
        px, py = loc(x, y, yaw, 44, 6); its.append(dict(m='kettle', x=px, y=py, yaw=200.0, s=0.75, up=True))
        def mat():
            for (l0, l1) in (((-22, -13), (-20, -4)), ((-20.8, -13.5), (-19, -4.5)), ((8, 15), (17, 17)), ((9, 17), (17.5, 13.5))):        # chopsticks, put down
                A.tube([(*loc(x, y, yaw, *l0), g + 1.75), (*loc(x, y, yaw, *l1), g + 1.75)], 0.22, ROPE_MAT, 4)
            A.slab((x, y, g + 1.2), (math.cos(math.radians(yaw)), math.sin(math.radians(yaw)), 0),
                (-math.sin(math.radians(yaw)), math.cos(math.radians(yaw)), 0), (0, 0, 1), 34.0, 23.0, 0.5, MAT_MAT, (0.60, 0.30, 0.97, 0.96))
        A.scene('meal', x, y, its, r_clear=60.0, joins=('cook_fire', 'market_stall', 'dust_pottery'), extra=mat)

    def kite():
        t = A.find('dead_tree', -805, 3135, 60); s, a = t[6], t[5]                 # the dead snag over the village's north side: a branch tip of ours
        bx, by = loc(t[2], t[3], a, 131.0 * s, -4.5 * s); bz = t[4] + 199.0 * s; c = np.array((bx, by, bz - 13.0))
        n = np.array((-0.25, -0.93, 0.27)); n /= np.linalg.norm(n); ax = np.cross(n, (0.45, 0.1, 0.9)); ax /= np.linalg.norm(ax); ax = np.cross(ax, n); ay = np.cross(n, ax)
        def more():
            A.slab(c, ax, ay, n, 23.0, 17.0, 0.4, SILK_MAT, (0.30, 0.30, 0.55, 0.60), taper=0.35)
            A.tube([c - ax * 23 + n * 0.8, c + n * 0.8, c + ax * 23 + n * 0.8], 0.45, BAMBOO_MAT); A.tube([c + ax * 8 - ay * 17 + n * 0.8, c + ax * 8 + n * 1.6, c + ax * 8 + ay * 17 + n * 0.8], 0.4, BAMBOO_MAT)
            tail = [c - ax * 23 + np.array((0.8 * k * (-1) ** k, 0.5 * k, -11.0 * k)) for k in range(6)]; A.tube(tail, 0.35, ROPE_MAT, 4)
            for k in (2, 3, 4): A.slab(tail[k], (0.9, 0.3, 0.3), (0.1, 0.3, -0.95), (-0.35, 0.9, 0.2), 4.0, 1.6, 0.3, SILK_MAT, (0.30, 0.30, 0.36, 0.34))
            A.tube([np.array((bx, by, bz)), c + n * 3.0, c + n * 9 + np.array((6, -4, -30.0)), c + n * 12 + np.array((14, -10, -78.0))], 0.3, ROPE_MAT, 4)
        A.scene('kite', bx, by, [], extra=more, joins=LOOSE)

    # ---- the farm and the paddies
    def garden():
        x0, y0 = -2046.0, -2086.0; its = []
        for dy in (17.0, -17.0): its.append(dict(m='taro', x=x0, y=y0 + dy, yaw=90.0 + j(1.5), s=0.66, gap=5.0, touch=True, dz=4.0))
        hx, hy = x0 - 34, y0 + 39; its.append(dict(m='hoe', x=hx, y=hy, yaw=4.0, pitch=90.0, on=float(A.z(hx + 30, hy)[0]) + 4.0, touch=True))       # dropped along the front bed
        def more():
            for dy in (17.0, -17.0): A.bed([(x0 + u, y0 + dy) for u in np.linspace(-78, 78, 11)])
            P = [(x0 - 62 + 25 * k, y0 - 36) for k in range(6)]; g = [float(A.z(*q)[0]) for q in P]                                          # bean poles in pairs, tied to one straight ridge pole
            za, zb = max(g[0], g[-1] - 4) + 57, max(g[-1], g[0] - 4) + 57; top = [np.array((q[0], q[1], za + (zb - za) * k / 5.0)) for k, q in enumerate(P)]
            for t in top:
                for sd in (-9, 9): q = np.array((t[0] + sd * 0.3, t[1] + sd, float(A.z(t[0], t[1] + sd)[0]) - 3)); A.tube([q, t + (t - q) * 0.08], 0.8, BAMBOO_MAT, 5)
                A.tube([t + (0, -1.6, -1.5), t + (0, 1.6, 1.0)], 1.3, ROPE_MAT, 5)
            A.tube([top[0] - (10, 0, 0), top[-1] + (10, 0, 0)], 0.8, BAMBOO_MAT, 5)
        A.scene('garden', x0, y0, its, r_clear=95.0, extra=more)

    def seedlings():
        x, y, a = -1704.0, -1384.0, 74.0; b = [loc(x, y, a, sd * 34.0, 0.0) for sd in (-1, 1)]
        its = [dict(m='carry', x=q[0], y=q[1], yaw=a + j(20), s=1.5) for q in b]
        for q in b: its.append(dict(m='seedling', x=q[0], y=q[1], yaw=j(180), s=0.6, on=float(A.z(*q)[0]) + 4.0))                          # a bundle in each basket, roots down
        q = loc(x, y, a, 4, 24); its.append(dict(m='seedling', x=q[0], y=q[1], yaw=a, s=0.52, pitch=84.0, on=float(A.z(*q)[0]) + 7.0))      # one laid down
        def more():                                                                # the shoulder pole across both, its slings on the rims
            u = np.array((math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0)); w = np.array((-u[1], u[0], 0.0)); c = [np.array((*q, float(A.z(*q)[0]) + 16.0)) + w * 7.0 for q in b]
            A.tube([c[0] - u * 14, c[1] + u * 14], 1.2, BAMBOO_MAT)
            for k in c: A.tube([k - w * 17 - (0, 0, 1.5), k - w * 7 + (0, 0, 0.5), k + (0, 0, 1.4), k + w * 4 - (0, 0, 1.0)], 0.45, ROPE_MAT, 5)
        A.scene('seedlings', x, y, its, r_clear=60.0, extra=more)

    def fishing():
        A.find('sampan', -2410, -556, 60); x, y = -2398.0, -722.0
        T = [A.find('fish_trap', *q, 40) for q in ((-150, 2102), (23, 2722), (-657, 2683), (-606, 2738))]
        mv = [(t, x + dx, y + dy, ya, '0') for t, (dx, dy, ya) in zip(T, ((-62, 4, 88), (-33, 8, 91), (-5, 3, 89), (30, 6, 62)))]
        def more():
            p = (-2318.0, -668.0); g = float(A.z(*p)[0]); A.tube([(p[0], p[1], g - 8), (p[0] + 3, p[1] - 2, g + 30)], 1.7, BAMBOO_MAT)
            q0 = np.array((p[0] + 2.5, p[1] - 1.5, g + 22)); q1 = np.array((-2292.0, -548.0, L.WATER_Z + 26.0)); A.tube(A.MIL._cat(q0, q1, 14.0, 9), 0.6, ROPE_MAT, 5)
        A.scene('fishing', x, y, [dict(m='wbucket', x=x + 78, y=y + 20, yaw=j(90), s=0.55, up=True)], moves=mv, r_clear=60.0, extra=more)

    for f in (fishing, village_shrine, village_well, farm_well, meal, kite, garden, seedlings):
        try: f()
        except Skip as e: A.skipped[f.__name__] = str(e)                       # its anchor (a tree, a boat) is gone: the scene is left out, not the map
    A.path('path_hut_yard', [(152, 1846), (80, 1862), (-20, 1890), (-120, 1922), (-185, 1938)])          # door to road
    A.path('path_hut_road', [(-672, 2186), (-620, 2180), (-550, 2162), (-480, 2146), (-400, 2128), (-335, 2118)], w=15.0)
    A.write()
    return dict(A.st, scenes=A.done, skipped=A.skipped)


def free_stakes(W):
    """(map join) a flag stake is a plant to the passes that place kit, so a jar or a pack could be put round one: such a stake steps along its ring, 14 u at a
    time, to the first free spot. -> how many moved"""
    import vmaplib as VL, mv_places as PL
    R = [r for r in map(Life._row, (e for e in VL.new_children if getattr(e, 'type', None) == 'CMapEntity')) if r]; n = 0
    kit = [r for r in R if any(k in r[1] for k in LOOSE + ('/vg_',))]
    def inside(x, y, z):
        for r in kit:
            if abs(r[2] - x) + abs(r[3] - y) > 200.0: continue
            lo, hi = W.B(r[1]); s = r[6]; a = math.radians(r[5]); dx, dy = x - r[2], y - r[3]; u, v = math.cos(a) * dx + math.sin(a) * dy, -math.sin(a) * dx + math.cos(a) * dy
            if lo[0] * s - 3 < u < hi[0] * s + 3 and lo[1] * s - 3 < v < hi[1] * s + 3 and r[4] + lo[2] * s < z + 60 and r[4] + hi[2] * s > z: return True
        return False
    for e, m, x, y, z, _, _ in [r for r in R if r[1].endswith('/zone_stake.vmdl')]:
        if not inside(x, y, z): continue
        fx, fy = min(((p[0], p[1]) for p in W.sites['flagpole'].values()), key=lambda p: math.hypot(p[0] - x, p[1] - y)); r = math.hypot(x - fx, y - fy); a = math.atan2(y - fy, x - fx)
        for k in (1, -1, 2, -2, 3, -3, 4, -4):
            nx, ny = fx + r * math.cos(a + 14.0 * k / r), fy + r * math.sin(a + 14.0 * k / r); g = PL.gz(nx, ny)
            if inside(nx, ny, g) or abs(PL.surf_z(nx, ny) - g) > 2.0 or g < L.WATER_Z + 4.0: continue
            e.attr('origin')[2] = (float(nx), float(ny), float(g - 6.0)); n += 1
            for q in W.exc:
                if q[0] == m and abs(q[1] - x) < 0.2 and abs(q[2] - y) < 0.2: q[1:4] = [round(nx, 1), round(ny, 1), round(g - 6.0, 1)]
            break
    return n
