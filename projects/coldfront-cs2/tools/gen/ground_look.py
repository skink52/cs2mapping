"""ground_look.py: which stock material lies where on the ground of mg_coldfront, how large its picture is, and the vertex paint that blends it.

  MATS_G                 the ground materials: key -> (stock vmat, units one picture covers, grey stand-in); all checked with test/gen/ground_mats.py. register(C) adds them to ctx.MATS
  Look(C, roads, ways)      rasters of dirt, wet, wear and tint; choose() gives every free cell its material, uv() the texture direction, paint() blend and tint of each corner

How the blends fit together: wild_grass_1 is layer A of field, dirt, cobble yard; dirt_ground_2 is layer A of mud. A cell changes its material only where both sides show the shared layer,
so open ground has no seams. Roads, plots and yards end on a real edge instead. Paint x = layer B, y = layer C, z = wetness (gotchas: keep it 0 unless meant), tint = colour.
Texture facts are read from the install; how it looks lit in CS2 is not checked. AI-generated (Claude) for skink52."""
import math, os
import numpy as np
from scipy import ndimage as ndi
import noise as N
import ctx as X
import shapes as S
import ground_mesh as M
import ground_own as GO
import ground2 as G2

SNOW = int(os.environ.get('COLDFRONT_SNOW', '1'))
thin = lambda x, y: math.sin(x * .0071 + 1.3) + math.sin(y * .0093 - x * .0031) > .55                      # one stretch in three: earth over the edge of a road, where snow does not hide it      # 1 = winter: snow on the ground, roofs and tops (winter_mats.py, winter.py; needs --own --look full). 0 = the map without, exactly as before

O, IT, TR2, CH = 'materials/de_overpass/', 'materials/cs_italy/', 'materials/de_train/hr_train_s2/', 'materials/de_cache/'
MATS_G = {
    'g_field': (O + 'nature/wild_grass_1_blend_2.vmat', 512, 'floor'),                          # grass / grass 2
    'g_dirt': (O + 'nature/dirt_ground_2_blend_1.vmat', 512, 'floor'),                          # grass / earth
    'g_mud': (O + 'nature/mud_ground_wet_blend_1.vmat', 512, 'road'),                           # earth / wet mud
    'g_yard': (O + 'ground/cobblestone_ground_1_blend_1.vmat', 128, 'road'),                    # grass / worn cobble
    'g_fan': (IT + 'cobblestone/cobblestone_wet_blend_2.vmat', 144, 'road'),                    # large sett in fans, dry / dark
    'g_sett': (IT + 'cobblestone/cobblestone_wet_blend_1.vmat', 176, 'road'),                   # street sett in rows, dry / dark
    'g_asph': (O + 'asphalt/asphalt_road_worn_blend_01.vmat', 384, 'road'),                     # dark asphalt / old cracked asphalt
    'g_slab': (CH + 'concrete/ch2_blend_concrete_panel_gravel_grass_001.vmat', 600, 'road'),    # slabs (2 x 3 a picture) / gravel / grass
    'g_base': (O + 'ground/concrete_slabs_mud_1.vmat', 512, 'road'),                            # muddy slabs
    'g_ballast': (TR2 + 'hrts2_blend_rockballast01_grounddirt01.vmat', 224, 'low'),             # ballast / cinders and dirt
    'g_plough': ('materials/de_inferno/background/inferno_background_dirt_grass_dry_blend_01.vmat', 512, 'floor'),         # dry stubble / ploughed earth
    'g_salt': ('materials/cbble/rocky_ground_1/rocky_ground_1a_snow_blend_1.vmat', 512, 'low'),                          # stony ground / salt crust / salt
    'g_line': ('materials/concrete/hr_c/hr_concrete_wall_painted_001.vmat', 256, 'part'),       # worn white paint
    'g_kerb': ('materials/concrete/hr_c/hr_concrete_floor_05_dirty.vmat', 192, 'part'),         # dressed stone, plain, dirty
    'g_plank': (TR2 + 'wood/hrts2_wood_floor_boards_02.vmat', 96, 'part'),                      # worn boards
    'g_mason': ('materials/de_inferno/stone/stone_wall_church_inferno_01.vmat', 192, 'wall'),   # squared masonry of the bridge
}
# class: (material key, colour of the tint, picture size (along / across) as a factor)
CLS = {'field': ('g_field', (.74, .76, .84)), 'dirt': ('g_dirt', (.86, .84, .86)), 'mud': ('g_mud', (.86, .85, .86)), 'yard': ('g_yard', (.76, .74, .74)),
    'market': ('g_fan', (.80, .78, .74)), 'sett': ('g_sett', (.72, .70, .67)), 'asphalt': ('g_asph', (.95, .95, .95)), 'slab': ('g_slab', (.84, .85, .85)), 'base': ('g_base', (.95, .95, .93)),
    'ballast': ('g_ballast', (.50, .47, .45)), 'lane': ('g_dirt', (.92, .88, .86)), 'plough': ('g_plough', (.60, .60, .60)), 'stubble': ('g_plough', (.86, .82, .74)), 'crop': ('g_field',
            (.70, .86, .74)),
    'course': ('g_sett', (.60, .58, .56)), 'salt': ('g_salt', (.90, .89, .86)), 'line': ('g_line', (.80, .80, .77)), 'ditch': ('g_mud', (.80, .82, .80))}


# lighter or darker than the material's own colour, with our own materials (ground_own.use), whose colour is already right
TONE = {'plough': .94, 'ditch': .94}


def register(C):
    X.MATS.update(MATS_G); GO.use(C); miss = [m[0] for m in MATS_G.values() if m[0] not in C.pak]
    if miss: raise SystemExit('not in the install: ' + ', '.join(miss))


def ss(a, b, x): t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def WM(): import winter_mats; return winter_mats


class Look:
    """rasters are 16 u, arrays [row y, column x]"""
    def __init__(self, C, roads, ways):
        self.C = C; R = C.R; self.k = 2; k = self.k; self.x0, self.y0, self.c = R.x0, R.y0, R.cell * k; self.xs, self.ys = R.xs[::k] + R.cell / 2, R.ys[::k] + R.cell / 2; core = C.core
        Xs, Y = np.meshgrid(self.xs, self.ys); self.X, self.Y = Xs, Y; sh = Xs.shape
        def edt(m): return ndi.distance_transform_edt(~m).astype(np.float32) * self.c
        def pick(m): return m[::k, ::k][:sh[0], :sh[1]]
        def near(lines, far=400.0):
            D = np.full(sh, 1e6, np.float32)
            for ln in lines:
                a = np.array(ln, float)[:, :2]; i0, j0 = [int(max(0, (a[:, q].min() - far - (self.x0, self.y0)[q]) // self.c)) for q in (0, 1)]
                i1, j1 = [int(max(0, (a[:, q].max() + far - (self.x0, self.y0)[q]) // self.c + 1)) for q in (0, 1)]
                s = slice(j0, j1), slice(i0, i1)
                if Xs[s].size: D[s] = np.minimum(D[s], core.line_dist(Xs[s], Y[s], a)[0])
            return D
        self.near = near
        def fbm(L, seed, o=4): return N.fbm(Xs / L, Y / L, np.full(sh, .37), o, seed=seed)
        self.inb = pick(R.inb); self.n1, self.n2, self.n3 = fbm(900, 1), fbm(230, 2), fbm(80, 3, 3); sheet = pick(R.sheet); self.sheet = sheet
        road = np.full(sh, 1e6, np.float32); d = C.d
        for r in roads: road = np.minimum(road, np.maximum(0, near([r['line']]) - r['half']))
        self.road = road; solid = edt(pick(R.foot_block)); foot = near([q['line'] for q in d['foot_routes']]); names = {r['id'] for r in d['roads']}
        self.foot = foot; track = near([q['line'] for q in d['tank_routes'] if not q.get('loop')]); self.track = track; water = pick(R.water); wz = np.where(water > -1e8, water, np.nan)
        rel = np.full(sh, 1e3)                                                                          # height over the nearest water line
        for w in d['water']: D = near([w['line']], 900); rel = np.minimum(rel, np.where(D < 700, sheet - w['z'], 1e3))
        gate = np.minimum.reduce([near([[f['at'], f['at']]], 700) for f in d['flags']]); wear = self.n2 * .5 + self.n3 * .5; self.wear = wear
        # earth: verges, house feet, trodden ways, tank tracks, river banks, flag places
        W = 1 - ss(6, 84, road + 50 * wear); W = np.maximum(W, .85 * (1 - ss(10, 70, solid + 46 * wear))); W = np.maximum(W, .9 * (1 - ss(14, 52, foot + 26 * wear)))
        ruts = np.maximum(1 - ss(0, 34, np.abs(track - 56)), .55 * (1 - ss(60, 140, track + 40 * wear))); W = np.maximum(W, ruts); W = np.maximum(W, 1 - ss(16, 34, rel + 14 * wear))
        W = np.maximum(W, .7 * (1 - ss(280, 560, gate + 300 * self.n2))); steep = np.hypot(*np.gradient(ndi.gaussian_filter(sheet.astype(np.float32), 1.5), self.c))
        W = np.maximum(W, .75 * ss(.38, .62, steep + .12 * wear)); W = np.maximum(W, .55 * ss(.34, .62, self.n1 * .7 + self.n2 * .6))
        for e in d['embankments']: D = near([e['line']]); W = np.maximum(W, (1 - ss(e['crest'] / 2 + 10, e['crest'] / 2 + 60, D + 30 * wear)))
        rims = [edt(q) + edt(~q) for g in d['grounds'] if len(g['poly']) > 2 for q in [core.inside(Xs, Y, np.array(g['poly'], float))]]; rim = np.minimum.reduce(rims); self.rim = rim
        W = np.maximum(W, 1 - ss(8, 76, rim + 44 * wear))
        for h in d['terrain']['hills']:                                                     # earth thrown out of the shell holes
            if h.get('note') == 'shell hole': W = np.maximum(W, 1 - ss(h['r'] * .95, h['r'] * 1.5, np.hypot(Xs - h['at'][0], Y - h['at'][1]) + 40 * wear))
        for ln, kind in ways: D = near([ln]); W = np.maximum(W, 1 - ss(20, 60, np.maximum(0, D - (70 if kind == 'ditch' else 40)) + 40 * wear))
        for v in d['vista']:
            for p in v.get('poly', []) if v['id'] == 'woods' else []: W = np.maximum(W, .9 * core.inside(Xs, Y, np.array(p, float)))
            for q in v.get('at', []) if v['id'] == 'houses' else []: W = np.maximum(W, .8 * (1 - ss(120, 260, np.hypot(Xs - q[0], Y - q[1]) + 60 * wear)))
        self.earth = np.clip(ndi.gaussian_filter(W.astype(np.float32), .6), 0, 1); self.mud = (1 - ss(-4, 14, rel + 10 * wear)) * (rel < 100); self.earth[self.mud > .03] = 1.0
        self.wet = ndi.maximum_filter(self.earth, 9)                                                   # where earth is near, grass 2 gives way: both materials show grass 1
        self.grass2 = np.clip(ss(-.28, .42, self.n2 + .5 * self.n1), 0, 1) * (1 - ss(.0, .10, self.wet)); self.salt = np.zeros(sh)
        for o in d['landmarks']:                                                            # salt washed out round the spoil heap
            if o.get('shape') == 'cone': self.salt = np.maximum(self.salt, 1 - ss(o['r'] - 100, o['r'] + 850, np.hypot(Xs - o['at'][0], Y - o['at'][1]) + 420 * self.n2 + 160 * self.n3))
        self.earth = np.maximum(self.earth, ss(0, .02, self.salt)); self.salt = np.where(road < 70, 0, self.salt)
        self.tone = 1 + .17 * self.n1 + .15 * self.n2 + .05 * self.n3; self.warm = .05 * fbm(1500, 7, 3); self.solid = solid; self.damp = np.clip(1 - rel / 120, 0, 1)
        self.rel = rel; low = sheet.astype(np.float32) - ndi.gaussian_filter(sheet.astype(np.float32), 9)                      # under the mean of the ground round it: water stands here
        self.puddle = ss(.02, .30, self.n2 - .45 * self.n3 - .10 * low) * (1 - ss(.05, .12, steep)); self.quay = (1 - ss(60, 190, rel)) * (rel > 4)
        self.low = low; self.steep = steep; self.snow = None
        if SNOW:
            import winter
            if winter.on(C): self.snow = winter.Cover(self, near)

    def at(self, A, x, y):
        x, y = np.asarray(x, float), np.asarray(y, float); u = np.clip((x - self.x0) / self.c - .5, 0, A.shape[1] - 1.001); v = np.clip((y - self.y0) / self.c - .5, 0, A.shape[0] - 1.001)
        i, j = u.astype(int), v.astype(int); a, b = u - i, v - j; return A[j, i] * (1 - a) * (1 - b) + A[j, i + 1] * a * (1 - b) + A[j + 1, i] * (1 - a) * b + A[j + 1, i + 1] * a * b

    # ------------------------------------------------ material of each piece
    def choose(self, V, Z, keep):
        P = np.array(V); E, U, L_ = self.at(self.earth, P[:, 0], P[:, 1]), self.at(self.mud, P[:, 0], P[:, 1]), self.at(self.salt, P[:, 0], P[:, 1]); self.count = {}
        for q, k in keep:
            c = q.cls
            if c == 'seam': q.cls = q.fr.p.mat; q.z = c; self.count[c] = self.count.get(c, 0) + 1; continue          # a strip of seams.py (ground2.py)
            if c == 'auto': c = 'salt' if min(L_[k]) > .02 else 'mud' if max(U[k]) > .06 and min(E[k]) > .85 else 'dirt' if max(E[k]) > .05 else 'field'
            q.cls = CLS[c][0]; q.z = c; self.count[c] = self.count.get(c, 0) + 1

    def uv(self, q, p):
        """texture place of a corner, in pictures. Free ground: the world's axes; plots: their own direction; roads: along the line"""
        m = q.cls; T = X.MATS[m][1]
        if self.C.look == 'grey': g = X.GREY[X.MATS[m][2]]; T = 40.0 * g[2]
        if G2.IN: return G2.uv(m, q, p, T, isinstance(q.fr, M.Strip))
        if isinstance(q.fr, M.Strip) and (not self.snow or m in ('g_sett', 'g_slab')):                    # with snow only stones and slabs follow the road: in a bend the inner side squeezes the picture
            s, t = q.fr.st(p)
            if self.C.look == 'grey': return s / T, -t / T
            if q.z == 'course': return s / T, -(t + .5 * 13) / T                                           # two rows of stones along the border they lie on (ground_seam.py)
            if m == 'g_sett': return -t / T, -s / T                                                      # rows of stones across the street
            if m == 'g_slab': return t / T, s / (1.5 * T)                                                # slabs of 300 x 300, joints square to the road
            if m == 'g_asph': return s / T, -t / T
            return s / T, -t / T
        a = 0.0 if isinstance(q.fr, M.Strip) else math.radians(q.fr or 0.0); c, s = math.cos(a), math.sin(a); return (p[0] * c + p[1] * s) / T, (p[0] * s - p[1] * c) / T

    # ------------------------------------------------ paint
    def paint(self, pieces, plain=False):
        """[(piece, corners)] -> (blend rows, tint rows) in the same order; self.share = share of snow behind the paint of each corner (nan: a material without snow). keep_() tells winter.py the final rows.
        plain = without the fading beside a strip (ground2.Paint)"""
        n = sum(len(c) for _, c in pieces); XY = np.array([p for _, c in pieces for p in c], float).reshape(-1, 2); x, y = XY[:, 0], XY[:, 1]; B, T = np.zeros((n, 4)), np.ones((n, 4))
        cls = np.array([q.z for q, c in pieces for _ in c]); st = np.array([q.fr.st(p) if isinstance(q.fr, M.Strip) else (0, 0) for q, c in pieces for p in c], float)
        s, t = st[:, 0], np.abs(st[:, 1])
        half = np.array([q.fr.road['half'] if isinstance(q.fr, M.Strip) else 0.0 for q, c in pieces for _ in c]); f = {k: self.at(getattr(self, k), x, y) for k in
            ('earth', 'mud', 'grass2', 'tone', 'warm', 'wear', 'n1', 'n2', 'n3', 'puddle', 'solid', 'salt', 'damp', 'road', 'rim', 'quay', 'foot')}
        self.share = np.full(n, np.nan); one = self.one_ground(x, y) if self.snow else None
        for c in sorted(set(cls)):
            m = cls == c; g = {k: v[m] for k, v in f.items()}; tt, hh = t[m], half[m]; edge = hh - tt; e = np.zeros(m.sum()); col = np.array(CLS[c][1]); tone = g['tone'].copy(); w, w3, wet = e, e, e; pud = g['puddle']; gut = np.exp(-((edge - 20) / 13) ** 2) if hh.any() else e; own = GO.IN; silt = 1 - ss(4, 46, g['solid'] + 26 * g['wear'])
            if c == 'seam':
                k = [(q, p) for q, p in pieces if q.z == c]; B[m, :3], T[m, :3] = G2.rows(k); key = np.array([q.cls for q, p in k for _ in p])
                for n_ in sorted(set(key)) if self.snow else (): i_ = np.nonzero(m)[0][key == n_]; self.snow.seen.append((n_, x[i_], y[i_])); self.snow.tree = None      # their rows go to winter.py with all others (keep_)
                continue
            if c == 'field': w = g['grass2']
            elif c == 'dirt': w = g['earth']; tone = tone * (1 - .10 * w)
            elif c == 'mud': w = g['mud']; wet = .45 * w; w3 = own * .35 * ss(.1, .5, g['n3']) * (1 - w)
            elif c == 'ditch': w = ss(16, 50, edge); wet = .8 * ss(48, 70, edge)
            elif c == 'crop': w = .35 + .5 * g['wear']
            elif c == 'plough': w = 1 - .25 * ss(.2, .6, g['wear'])
            elif c == 'stubble': w = .25 + .5 * ss(-.2, .5, g['wear'])
            elif c == 'yard': w = np.clip(1 - .75 * ss(.05, .5, g['wear']) * ss(0, 160, g['solid']) - .5 * ss(.2, .6, g['n2']), .15, 1) * ss(2, 60, g['rim'] + 40 * g['wear'])
            elif c == 'market': w = np.clip(.18 + .50 * ss(-.1, .6, g['n2']) + .22 * (1 - ss(8, 70, g['solid'])), 0, 1)
            elif c == 'course': w = np.clip(.45 + .4 * g['wear'], 0, 1)
            elif c == 'sett': w = np.where(hh > 0, np.clip(.16 + .5 * (1 - ss(10, 34, edge)) + .34 * np.exp(-((tt - 74) / 40) ** 2) + .30 * g['wear'], 0, 1), np.clip(.3 + .5 * g['wear'], 0, 1))
            elif c == 'asphalt': w = np.clip(.40 + .75 * g['n2'] + .5 * (1 - ss(6, 60, edge)) - .3 * np.exp(-((tt - 74) / 36) ** 2), 0, 1)
            elif c == 'slab': w = np.where(hh > 0, (1 - ss(2, 34, edge)) * (.75 + .5 * g['wear']), .0) + .30 * ss(.3, .7, g['wear']); w3 = np.where(hh > 0,
                    .35 * (1 - ss(0, 14, edge)) * ss(-.1, .3, g['n2']), 0)
            elif c == 'bare': w = .6 * ss(.2, .6, g['n2'])
            elif c == 'gravel': w = np.clip(.25 + .5 * np.exp(-((tt - 60) / 26) ** 2) + .5 * g['wear'], 0, 1)
            elif c == 'lane': w = np.clip(1 - .7 * (1 - ss(12, 38, tt)) * ss(-.35, .1, g['wear'] + .1) - .45 * (1 - ss(0, 40, edge)) * ss(0, .3, g['wear'] + .15), 0, 1)
            elif c == 'ballast': w = np.where(hh > 0, .55 * (1 - ss(0, 26, edge)) + .25 * ss(.1, .5, g['wear']), np.clip(np.maximum(.45 + .9 * g['n2'], 1.1 - g['rim'] / 60), .05,
                    1)); tone = tone * np.where(hh > 0, 1.12, .95 + .2 * w)
            if c in ('market', 'sett'): wet = np.maximum(.55 * pud, .30 * g['quay']); w3 = .30 * silt + .22 * ss(.2, .6, -g['n2'])
            if c in ('sett', 'asphalt') and hh.any(): wet = np.maximum(wet, np.where(hh > 0, .75 * gut * ss(-.15, .25, g['n2'] + .3 * g['wear']) + .35 * pud * np.exp(-((tt - 74) / 30) ** 2), 0)); w3 = np.maximum(w3, np.where(hh > 0, .55 * gut + .25 * np.exp(-((tt - 74) / 22) ** 2) * ss(-.2, .3, g['wear']), 0))
            if c == 'base': wet = .60 * pud; w3 = .25 + .45 * ss(-.1, .5, g['wear']); w = np.maximum(w, .5 * ss(.35, .6, g['n2']))
            if c == 'slab' and own: wet = np.where(hh > 0, .25, .45) * pud
            if c == 'yard': wet = .70 * pud * (1 - .6 * w)
            if c == 'lane' and G2.IN: w = 1 - w                                               # g_lane: earth / grass / trodden snow
            if G2.IN and not plain: w = G2.fade(self.C, w, x[m], y[m])
            if c in ('lane', 'mud', 'yard') and own: tone = tone * .90                     # as earth beside it, or the edge of the lane shows
            if c == 'lane': wet = np.maximum(wet, .85 * pud * np.exp(-((tt - 56) / 20) ** 2)); w3 = own * .45 * np.exp(-((tt - 20) / 26) ** 2) * ss(-.1, .3, g['wear'])
            if c == 'dirt': w3 = own * .5 * np.maximum(1 - ss(4, 30, g['road']), 1 - ss(6, 40, g['foot'])) * ss(-.1, .35, g['wear']) * w; wet = own * .35 * pud * ss(.8, 1, w)
            if c == 'ballast' and own: w3 = np.where(hh > 0, .0, .5 * ss(.1, .5, g['wear']) * (1 - ss(20, 120, g['rim'])))
            if c == 'salt': w = g['salt']; w3 = np.clip(g['salt'] * 1.6 - .8, 0, 1); tone = tone * (.62 + .38 * ss(0, .5, w))
            tint = col[None] * tone[:, None] * (1 + g['warm'][:, None] * np.array([1, 0, -1]))
            if self.snow:
                w3, wet, tint = self.snow.paint(c, x[m], y[m], g, tt, hh, w3, wet, tint)
                if CLS[c][0] in self.snow.GROUND:
                    s = np.array(self.snow.share, float)
                    if c == 'lane': k = np.exp(-((tt - 70) / 27) ** 2) * ss(-.9, -.2, g['n2'] + .8 * g['wear']); s = np.clip(s - .52 * k, 0, 1); wet = np.maximum(wet, .4 * k); w3 = WM().paint_for(CLS[c][0], s)      # wheels keep two lines of earth open on a field lane as they do on a street: it did not read as a road, and the lines of the farm bridge began out of nothing
                    if c in one: s = np.clip(s + (one['all'][m] - one[c]) * np.clip(s / one[c], 0, 1), 0, 1); s = np.where(s < .20, 0, s); w3 = WM().paint_for(CLS[c][0], s)      # field, earth and mud are one ground: one snow, which thins out towards the water and the trodden places
                    self.share[m] = s
            w = np.clip(w, 0, 1); B[m, 0] = w; B[m, 1] = np.clip(w3, 0, 1); B[m, 2] = np.clip(wet, 0, 1)
            T[m, :3] = np.clip(tint, .2, 1)
        return B.round(3), T.round(3)

    def one_ground(self, x, y):
        """winter.py gives field, earth and mud each a share of its own (.88, .78, .46): where cells of two of them met the snow ended in a ruled line along the grid. Here the same numbers as a field without a jump"""
        if not hasattr(self, 'e_'): self.e_ = ndi.gaussian_filter(ss(.0, .8, self.earth), 1.6); self.m_ = ndi.gaussian_filter(self.mud.astype(np.float32), 1.2)
        return dict(field=.88, dirt=.78, mud=.46, all=.88 - .10 * self.at(self.e_, x, y) - .32 * self.at(self.m_, x, y))

    def keep_(self, pieces, B, T):
        """the ground's final paint for winter.py: rims of drifts take it over, so it must be the one that is written"""
        if not self.snow: return
        XY = np.array([p for _, c in pieces for p in c], float).reshape(-1, 2); key = np.array([q.cls for q, c in pieces for _ in c])
        for k in sorted(set(key)):
            if k in self.snow.GROUND: m = key == k; self.snow.keep(k, XY[m, 0], XY[m, 1], B[m], T[m])
