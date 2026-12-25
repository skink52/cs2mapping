"""mg_monsoon round 5 (R3 + R4): the last detail pass. It changes nothing but three entity keys on prop_static entities that are
already placed (rendercolor, fademindist / fademaxdist, disableshadows): no prop is added, moved, removed or made solid.

R3, per-instance colour (MV_TINT_COLOR=0 off). Techniques: Andersson (Frostbite terrain, Fig. 22) colours grass from the ground under
it so it grows out of the ground; DICE "unify colours by matching averages"; per-cell seeding so it is deterministic.
  trees, palms, bamboo, banyan vines   value 0.94 x (1 +- 8 %) and a small warm / green hue jitter, hashed from the rounded origin
                                       (a banyan and its vines overlay share an origin, so they get the same tint)
  roots, logs, drapes ('wood')         value 0.95 x (1 +- 6 %), warm hue jitter
  grass, ferns, taro, bush, ivy...     toward the terrain colour at the base: mv_terrain.paint at (x, y, ground): mud weight past
                                       ~0.6 browner, grass greener, wetness darker; strength 0.75 for ground cover under 60 u, 0.45
                                       for taller plants (rendercolor tints the whole plant, not only its base); +- 4 % value.
                                       Plants on stone (origin 24 u or more over the terrain) or in the water: value jitter only
  leaf litter                          a light ground match (0.35) and +- 5 %
  stock rocks and ruin blocks          value 0.96 x (1 +- 6 %), a 2 % moss / warm hue jitter, per instance
  wall trims, pilasters, caps          (MV_TINT_ARCH=0 off) a low-frequency field (fBm, ~900 u) +- 4 % around 0.97: neighbours in a
                                       row get nearly the same value (per-instance jitter there would show a seam at every joint)
  Only entities whose rendercolor is still 255 255 255 are tinted (mv_detail_ground's roots keep their own colour). rendercolor can
  only darken, so the clamp keeps every channel at or over 200 (FLOOR_CONCEAL) for anything 40 u tall or more (it can hide a player)
  and over 170 for the rest. Military dressing, buildings, vehicles, effects and the briefing rooms are not tinted.

R4, fade by size and the shadow audit (performance; Widmark GDC 2012: fade distance rises with size, small detail is near-camera
density). Techniques only, numbers from the plan:
  fade (MV_TINT_FADE=0 off): every NON-SOLID detail prop (plants, litter, loose rocks / rubble, roots: not wall trims, pilasters or
    roof pieces, which would pop on the buildings) under 40 u tall (it cannot hide a crouched player, 54 u) with known bounds and an
    existing fade: bounding radius (half the scaled bounds diagonal) under 16 u -> fademaxdist 1,200, under 48 u -> 2,200, under
    128 u -> 3,500, larger unchanged. Only ever lowers a fade that is there: a prop with no fade gets none (perf audit A6: in CS2 a
    faded prop is its own scene object and never merges, so a new fade costs a draw). fademindist becomes min(its own, 0.75 x the
    new end). Anything 40 u or taller keeps its fade (concealment is skink52's call, R11), solid or not.
  shadows (MV_TINT_SHADOW=0 off): disableshadows 1 on every prop_static (solid or not) whose largest scaled extent is under 40 u,
    trees excepted (gen 7a: mv_places' budget already does this, so it is a guard for later modules).
  far shadows (perf audit A1, MV_TINT_SHADOW_FAR=0 off): bamboo, large foliage, small palms, banyan vines, roots and ivy cast no sun
    shadow when they stand more than SHADOW_BAND (1,200 u) from where people walk (mv_places.band_dist: roads, flag zones, bases,
    banks). Banyans already follow mv_places' own BAND_SHADOW (700 u) and are left alone. Removing a shadow only brightens.
  dressing shadows (perf audit A1 b, MV_TINT_SHADOW_DRESS = far (default) | all | 0): pilasters, the 180-degree corners, trims style
    a and the 128 rubble edges cast no sun shadow beyond SHADOW_BAND ('all': everywhere, as the audit listed it; near play they keep
    it, for the wall relief the AAA goal needs). Whether a baked prop with disableshadows 1 still shadows its lightmap: in game.
  Before / after: prop triangles drawn at the 7 check_world eyes with LODs at 1080p and fades, and the sun-shadow casters
  (check_world.render_budget's own helpers; MV_TINT_TRIS=0 skips the count).

Round 7 R7-E (MV_FOLIAGE_R7=0 off): plant colours by species, stand and depth, and the second rubber tree (the one place a model key changes): see SPECIES.
MV_TINT=0 turns the whole pass off. build(W) runs last in mv_places.detail_pass (after mv_dress_temple: it sees every prop).
apply(ents, bounds, canon) is the same pass on any list of CMapEntity elements (the round-5 harness runs it on gen 7a's vmap).
Simulated / not seen in game: rendercolor on these stock materials is to be judged in CS2 (in-game checklist).
AI-generated (Claude) for skink52, 22 Dec 2026.
"""
import os, math, zlib, re
from collections import Counter, defaultdict
import numpy as np
from dmx import T_STRING
import layout as L

# ---------------------------------------------------------------- switches and numbers
def _on(name):
    return os.environ.get(name, '1') != '0'


FLOOR_CONCEAL = 200.0 / 255.0     # plan R3: never below 200 on any channel for what can hide a player
FLOOR_ANY = 170.0 / 255.0
CONCEAL_H = 40.0                  # plan R4: concealing = 40 u tall or more
SHADOW_DIM = 40.0                 # plan R4: no sun shadow under 40 u (largest scaled extent)
SHADOW_BAND = 1200.0              # perf audit A1: far vegetation / dressing shadows off past this distance from where people walk
FAR_SHADOW_K = ('bamboo', 'foliage_large', 'palm_tree_small', 'banyan_medium_0', 'banyan_large_0', 'roots_edge', 'roots_bundle', 'root_tangle',
                'ivy0', 'vine_drape', 'shrub_dogwood', 'dogwood_adult')
DRESS_SHADOW_K = ('pilaster', 'corner_180', 'trims_style_a', 'rubble_128_edge')
DRESS_LINK = 300.0                # (r5 review) dressing within this (chained) shares one shadow decision: no row split at the band line
FADE_FAMS = ('plant', 'litter', 'rock', 'wood')
FADE_STEPS = ((16.0, 1200.0), (48.0, 2200.0), (128.0, 3500.0))      # (bounding radius under, fademaxdist)
FADE_MIN_K = 0.75                 # fademindist = 0.75 x fademaxdist when lowered
ON_STONE = 24.0                   # origin this far over the terrain: on a wall / roof / floor slab, no ground match
GRASS_TONE = np.array([0.90, 1.00, 0.84])
MUD_TONE = np.array([1.00, 0.88, 0.74])
WET_DARK = 0.10                   # wettest ground (0.85) darkens the plant by 10 %
K_LOW, K_TALL, K_LITTER = 0.75, 0.45, 0.35
LUMA = np.array([0.2126, 0.7152, 0.0722])
# round 6 E3 (PLAN_SPAWN 4.2, MV_TINT_RICE=0 off): the paddy rice a deeper green. The clumps stand in the water, so they get no ground
# match: rendercolor toward RICE_TONE (+- 5 % value). Rice is under the 46-u crouch eye (it hides nobody), so it may go under FLOOR_ANY
RICE_TONE = np.array([0.55, 0.72, 0.38])
RICE_FLOOR = 0.34

# families by the model's file name (checked in this order; anything that matches none is not tinted)
LITTER_K = ('ground_leaves', 'debris_leaves', 'ground_patch')
ARCH_K = ('pilaster', 'trims', 'trim_', 'decotrim', 'corner_180', '_top_', 'doorlintel', 'surface_deco', 'sculpture', 'erroded', 'stelle',
          'guardian_statue')
TREE_K = ('banyan', 'rubber_tree', 'dead_tree', 'rs_jungle_tree', 'palm_tree', 'rs_coconut_palm', 'rs_jungle_palm', 'rs_mangrove', 'bamboo',
          'nypa')
WOOD_K = ('roots', 'root_', 'log_fallen', 'vine_drape')
PLANT_K = ('foliage', 'fern', 'grass', 'reeds', 'rice_clump', 'rice_row', 'taro', 'yucca', 'bush', 'weeds', 'plant', 'shrub', 'dogwood', 'ivy', 'lily',
           'flowers', 'vine')
ROCK_K = ('rock', 'rubble', 'collapsed', 'debris', 'paver', 'wall_03_stone')
SKIP_K = ('lightshaft', 'candle', 'puddle', 'zone_stake', 'bamboo_fence', 'bamboo_wall', 'fish_trap', 'drying_rack', 'haystack', 'punji')
# never faded / unshadowed by R4 (trees decide their own budget in mv_places.jungle; effects are mv_atmos')
R4_SKIP_K = ('banyan', 'rubber_tree', 'dead_tree', 'rs_jungle_tree', 'palm_tree_0', 'palm_tree_hr', 'rs_coconut_palm', 'rs_jungle_palm', 'rs_mangrove',
             'lightshaft', 'flag', 'mv_mount', 'candle', 'rice_row')


# round 7 R7-E (MV_FOLIAGE_R7, see p_jungle._r7; 0 or a value without 'c' = the colours above): plants light, dark, warm and cool by species, stand and
# depth instead of +-8 % at random per tree, which averages to one green at 50 m
#   species   (value, hue): bamboo, bananas and taro light and yellow-green; banyans and the jungle trees dark and blue-green
#   stand     a slow field (FIELD_L u, 2 octaves) moves value by +-FIELD_V and the hue, so whole groups differ, not single trees
#   depth     by the distance from where people walk (band_dist): lightest beside the paths and flags, darkest 350-1,100 u behind them,
#             a little lighter and greyer from 2,400 u out
# hue +1 = yellow-green, -1 = blue-green. The floors (200 for what hides a player) stay. Rice: as bright as before, less neon, by paddy
SPECIES = (('bamboo', (0.985, 0.55)), ('foliage_large', (0.985, 0.45)), ('taro', (0.98, 0.40)), ('leaf_plant', (0.97, 0.35)), ('rubber_tree', (0.955, 0.10)), ('palm', (0.94, 0.05)),
           ('mangrove', (0.91, -0.35)), ('jungle_tree', (0.92, -0.40)), ('banyan', (0.915, -0.55)), ('dogwood', (0.91, -0.15)), ('dead_tree', (0.94, 0.10)))
RUBBER_B = 'models/mv/rubber_tree_b/rubber_tree_b.vmdl'
FIELD_L, FIELD_V, FIELD_H = 750.0, 0.075, 0.60
NEAR_V, MID_V, FAR_V = 0.045, -0.075, -0.02
RICE_TONE7 = np.array([0.66, 0.69, 0.60])


def _r7(part):
    v = os.environ.get('MV_FOLIAGE_R7', '1'); return v == '1' or part in v


def _sm(x, a, b):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0.0, 1.0); return t * t * (3 - 2 * t)


def stand_field(X, Y):
    """-> (value, hue, depth value, haze) at each point: the stand's value and hue in -1..1, the depth rule's value step, and 0..1 far haze"""
    from noise import fbm
    X = np.asarray(X, float); Y = np.asarray(Y, float); z = np.zeros_like(X)
    v = np.clip(1.9 * np.asarray(fbm(X / FIELD_L, Y / FIELD_L, z, 2, seed=711), float), -1, 1); h = np.clip(1.9 * np.asarray(fbm(X / FIELD_L * 1.2 + 31.0, Y / FIELD_L * 1.2, z, 2, seed=712), float), -1, 1)
    b = band_dist(X, Y); far = _sm(b, 1500.0, 2600.0)
    return v, h, NEAR_V + (MID_V - NEAR_V) * _sm(b, 90.0, 420.0) + (FAR_V - MID_V) * far, far


def _green(c, h):
    return c * (np.array([1.0, 1.0 - 0.015 * h, 1.0 - 0.17 * h]) if h > 0 else np.array([1.0 + 0.12 * h, 1.0 + 0.02 * h, 1.0 + 0.01 * h]))


def _stand(it, field, u1, u2):
    """round 7: the colour of a tree or a tall plant (rgb, before the floor)"""
    v, h, d, far = field; m = it['model'].split('/')[-1].lower(); sv, sh = next((q for k, q in SPECIES if k in m), (0.94, 0.0))
    c = _green(np.ones(3) * sv * (1 + FIELD_V * v + 0.025 * u1) * (1 + d), float(np.clip(sh + FIELD_H * h + 0.15 * u2, -1, 1)) * (1 - 0.4 * far))
    return c * (1 - far * np.array([0.03, 0.02, 0.0]))


def family(model):
    n = model.split('/')[-1][:-5].lower() if model.endswith('.vmdl') else model.lower()
    if any(k in n for k in SKIP_K) or ('inferno_crate' in n and _r7('c')): return None            # ('fern' is in 'inferno': two crates were tinted as ferns)
    for name, keys in (('litter', LITTER_K), ('arch', ARCH_K), ('tree', TREE_K), ('wood', WOOD_K), ('plant', PLANT_K), ('rock', ROCK_K)):
        if any(k in n for k in keys): return name
    return None


def short(model):
    return re.sub(r'_0\d$', '', model.split('/')[-1][:-5])


def _u(x, y, salt):
    """a deterministic number in [-1, 1] from the origin rounded to 4 u (Andersson's per-cell seed)"""
    v = zlib.crc32(('%d:%d:%s' % (int(round(x / 4.0)), int(round(y / 4.0)), salt)).encode())
    return (v & 0xFFFFFF) / float(0x7FFFFF) - 1.0


# ---------------------------------------------------------------- entity keys
def _props(e):
    return e.get('entity_properties')


def _key(e, k, default=''):
    v = _props(e).get(k)
    return default if v is None else v


def _set(e, k, v):
    p = _props(e)
    for a in p.attrs:
        if a[0] == k:
            a[2] = str(v); return
    p.attrs.append([k, T_STRING, str(v)])


def _f(v, default=0.0):
    try: return float(v)
    except (TypeError, ValueError): return default


# ---------------------------------------------------------------- colour
def _hue(c, h, warm=(0.035, -0.05), green=(-0.04, 0.02, -0.04)):
    if h > 0: return c * np.array([1.0 + warm[0] * h, 1.0, 1.0 + warm[1] * h])
    a = -h; return c * np.array([1.0 + green[0] * a, 1.0 + green[1] * a, 1.0 + green[2] * a])


def _finish(c, floor):
    c = np.asarray(c, float)
    if c.max() > 1.0: c = c / c.max()                     # keep the hue, never brighter than today
    return np.clip(c, floor, 1.0)


def ground_colour(X, Y):
    """-> (n, 3) multiplier toward the terrain colour at each point, and the (grass weight, wetness) used. mv_terrain.paint on the
    terrain height there (falls back to layout.paint_weight when paint's signature changed)"""
    X = np.asarray(X, float).reshape(-1, 1); Y = np.asarray(Y, float).reshape(-1, 1)
    Z = np.asarray(L.height(X, Y), float).reshape(X.shape)
    try:
        import mv_terrain as TER
        # round 6 F1: the slope step is the terrain's own cell there (TER.cell_at), so a plant's ground match is the paint the terrain mesh
        # under it carries (32 u read the 90-u octave on 64-u tiles); MV_TINT_PAINT_CELL=0: 32 u as before
        cell = TER.cell_at(X, Y) if (_on('MV_TINT_PAINT_CELL') and hasattr(TER, 'cell_at')) else 32.0
        pa, ti = TER.paint(X, Y, Z, cell=cell)
        w = np.asarray(pa, float)[..., 0].reshape(-1); wet = np.asarray(pa, float)[..., 2].reshape(-1); tint = np.asarray(ti, float)[..., 0].reshape(-1)
    except Exception as ex:                                  # pragma: no cover (paint is another module's)
        print('  mv_tint: mv_terrain.paint failed (%s): layout.paint_weight instead' % ex)
        w, tint = L.paint_weight(X.ravel(), Y.ravel(), Z.ravel()); w = np.asarray(w, float).ravel(); tint = np.asarray(tint, float).ravel()
        wet = np.zeros_like(w)
    mud = 1.0 - w
    mm = np.clip((mud - 0.35) / 0.40, 0.0, 1.0); mm = mm * mm * (3 - 2 * mm)          # smoothstep 0.35..0.75: past ~0.6 it reads as mud
    col = GRASS_TONE[None] * (1 - mm[:, None]) + MUD_TONE[None] * mm[:, None]
    col = col * (1.0 - WET_DARK * np.clip(wet / 0.85, 0, 1))[:, None] * (0.95 + 0.05 * np.clip(tint, 0.55, 1.0))[:, None]
    return col, w, wet


def water_level(X, Y):
    """(r5 review) the water z over each point: the river (the upper pool's level west of the falls) and the moat's reach level in its
    band (-inf where there is no water). The ground match is for plants on dry ground: gen 7a gave two moat lilies a mud-brown tint"""
    X = np.atleast_1d(np.asarray(X, float)); Y = np.atleast_1d(np.asarray(Y, float))
    wl = np.where(X < getattr(L, 'FALL_X', -1e9), getattr(L, 'UPPER_WATER_Z', L.WATER_Z), L.WATER_Z).astype(float)
    try:
        d0, d1 = L.moat_band(); rd = np.asarray(L.ring_dist(X, Y), float).reshape(X.shape)
        band = (rd > d0 - 40.0) & (rd < d1 + 40.0)
        if band.any():
            lev = np.asarray(L.moat_level(X[band], Y[band])[0], float).ravel()
            wl[band] = np.where(np.isfinite(lev), np.maximum(wl[band], lev), wl[band])
    except Exception:                                        # pragma: no cover (no ring / moat in this layout)
        pass
    return wl


def tint_all(items, macro=None):
    """items: dicts (fam, x, y, z, h, gz, model) -> list of rgb 0..1 (one per item)"""
    out = [None] * len(items)
    pl = [i for i, it in enumerate(items) if it['fam'] in ('plant', 'litter')]
    wl = dict(zip(pl, water_level([items[i]['x'] for i in pl], [items[i]['y'] for i in pl]))) if pl else {}
    gm = [i for i in pl if items[i]['z'] - items[i]['gz'] < ON_STONE and items[i]['gz'] > wl[i] + 1.0 and 'lily' not in items[i]['model'].lower()]
    gcol = {}
    if gm:
        col, w, wet = ground_colour([items[i]['x'] for i in gm], [items[i]['y'] for i in gm])
        for j, i in enumerate(gm): gcol[i] = col[j]
    if macro is None and _on('MV_TINT_ARCH') and any(it['fam'] == 'arch' for it in items):
        from noise import fbm
        ar = [i for i, it in enumerate(items) if it['fam'] == 'arch']
        m = fbm(np.array([items[i]['x'] for i in ar]) / 900.0, np.array([items[i]['y'] for i in ar]) / 900.0,
                np.array([items[i]['z'] for i in ar]) / 900.0, 3, seed=91)
        macro = {i: float(np.clip(1.4 * v, -1, 1)) for i, v in zip(ar, np.asarray(m, float).ravel())}
    fld = None
    if _r7('c') and items:
        q = np.array(stand_field([it['x'] for it in items], [it['y'] for it in items])).T; fld = [tuple(float(v) for v in r) for r in q]
    for i, it in enumerate(items):
        f, x, y = it['fam'], it['x'], it['y']
        floor = FLOOR_CONCEAL if it['h'] >= CONCEAL_H else FLOOR_ANY
        u1, u2 = _u(x, y, 'v'), _u(x, y, 'h')
        one = np.ones(3)
        if f == 'tree' and fld: c = _stand(it, fld[i], u1, u2)
        elif f == 'tree': c = _hue(one * 0.94 * (1 + 0.08 * u1), u2)
        elif f == 'wood': c = _hue(one * 0.95 * (1 + 0.06 * u1), abs(u2), warm=(0.03, -0.045))
        elif f == 'rock': c = _hue(one * 0.96 * (1 + 0.06 * u1), u2, warm=(0.02, -0.02), green=(-0.02, 0.01, -0.02))
        elif f == 'arch':
            if not _on('MV_TINT_ARCH'): continue
            c = one * 0.97 * (1 + 0.04 * (macro or {}).get(i, 0.0))
        elif f == 'plant' and any(k_ in it['model'].lower() for k_ in ('rice_clump', 'rice_row')) and _on('MV_TINT_RICE'):
            if fld: out[i] = np.clip(_green(RICE_TONE7 * (1 + 0.10 * fld[i][0] + 0.03 * u1), 0.6 * fld[i][1]), RICE_FLOOR, 1.0); continue
            out[i] = np.clip(RICE_TONE * (1 + 0.05 * u1), RICE_FLOOR, 1.0); continue
        elif f in ('plant', 'litter'):
            k = K_LITTER if f == 'litter' else (K_LOW if it['h'] < 60.0 else K_TALL)
            g = gcol.get(i)
            c = one if g is None else 1.0 + k * (g - 1.0)
            c = c * (1 + (0.05 if f == 'litter' else 0.04) * u1)
            if fld and f == 'plant': w_ = 1.0 if it['h'] >= 60.0 else 0.5; c = c * (1 - w_ * (1 - _stand(it, fld[i], 0.0, u2)))          # low cover: half of it, over the ground match
        else: continue
        out[i] = _finish(c, floor)
    return out


# ---------------------------------------------------------------- triangles in view (check_world 10's helpers)
def view_tris(ents, label=''):
    """prop_static triangles drawn at the 7 check_world eyes (flags, bases; fog end 9,000 u, fade, LODs at 1080p) and the sun-shadow
    casters (count, LOD0 triangles, and their triangles within 4,000 u of an eye, averaged). None when check_world cannot be used"""
    try:
        import check_world as CW
    except Exception as ex:
        print('  mv_tint: no triangle count (%s)' % ex); return None
    ps = []
    for c in ents:
        p = _props(c)
        if p.get('classname') != 'prop_static': continue
        m = p.get('model') or ''
        o = tuple(c.get('origin'))
        if not m.endswith('.vmdl') or o[2] <= L.LOBBY_Z + 1000: continue
        ps.append((m, o, tuple(c.get('angles') or (0, 0, 0)), tuple(c.get('scales') or (1, 1, 1)), (p.get('disableshadows') or '0') != '1',
                   _f(p.get('fademaxdist'))))
    if not ps: return None
    models = np.array([r[0] for r in ps]); O = np.array([r[1] for r in ps], float); A = np.array([r[2] for r in ps], float)
    Sc = np.array([r[3] for r in ps], float); shadow = np.array([r[4] for r in ps]); fade = np.array([r[5] for r in ps])
    tri = np.array([CW.model_info(m)[0] or 0 for m in models], float)
    eyes = [(c[0], c[1], float(L.gz(c[0], c[1])) + 64.0) for _, _, c in L.FLAGS] + [(L.CT_BASE[0], L.CT_BASE[1], float(L.gz(*L.CT_BASE)) + 64.0),
                                                                                (L.T_BASE[0], L.T_BASE[1], float(L.gz(*L.T_BASE)) + 64.0)]
    drawn, shad_near = [], []
    groups = {m: np.nonzero(models == m)[0] for m in set(models)}
    for e in eyes:
        dd = np.linalg.norm(O - np.array(e), axis=1)
        vis = (dd < 9000.0) & ((fade <= 0) | (dd < fade))
        tl = np.zeros(len(ps))
        for m, k in groups.items():
            ch = CW.model_lods(m)
            if len(ch) < 2: tl[k] = ch[0][1]; continue
            Cw, ms = CW.lod_centres(m, O[k], A[k], Sc[k]); tl[k] = CW.lod_tris(m, np.linalg.norm(Cw - np.array(e), axis=1), CW.LOD_UNIT, ms)
        drawn.append(float(tl[vis].sum())); shad_near.append(float(tri[vis & shadow & (dd < 4000.0)].sum()))
    return dict(props=len(ps), drawn_lod_avg=int(np.mean(drawn)), drawn_lod_max=int(np.max(drawn)), drawn_lod_per_eye=[int(v) for v in drawn],
                shadow_casters=int(shadow.sum()), shadow_tris=int(tri[shadow].sum()), shadow_tris_near_avg=int(np.mean(shad_near)),
                faded=int((fade > 0).sum()))


def band_dist(X, Y):
    """distance from where people walk: mv_places.band_dist (roads, flag zones, bases, banks; negative inside)"""
    import mv_places
    return np.asarray(mv_places.band_dist(np.asarray(X, float), np.asarray(Y, float)), float)


# ---------------------------------------------------------------- the pass
def apply(ents, bounds, canon=None, default_bounds=None, report=None):
    """the R3 / R4 pass on CMapEntity elements. bounds(model) -> (lo, hi); canon: placed model -> the model its bounds are known by
    (mv_places' LOD swaps); default_bounds: the placer's fallback box (props with it are left alone by R4: their size is unknown).
    -> stats dict; report (a dict) also gets the per-family tint table and the changed lists"""
    canon = canon or {}
    st = Counter(); fam_rgb = defaultdict(list); fade_by = Counter(); shad_by = Counter(); fade_saved = Counter()
    items, targets = [], []
    do_c, do_f, do_s = _on('MV_TINT_COLOR'), _on('MV_TINT_FADE'), _on('MV_TINT_SHADOW')
    do_far = _on('MV_TINT_SHADOW_FAR'); dress = os.environ.get('MV_TINT_SHADOW_DRESS', 'far')
    try: two = _r7('v') and _r7('m') and tuple(map(tuple, bounds(RUBBER_B))) == tuple(map(tuple, bounds(RUBBER_B.replace('_b', ''))))       # built, and the same box
    except Exception: two = False
    far_cand = []                      # (entity, short name, kind) for the band test, done in one array call
    for e in ents:
        p = _props(e)
        if p is None or p.get('classname') != 'prop_static': continue
        m0 = p.get('model') or ''
        if not m0.endswith('.vmdl'): continue
        o = tuple(float(v) for v in e.get('origin'))
        if o[2] <= L.LOBBY_Z + 1000: st['lobby'] += 1; continue
        st['props'] += 1
        m = canon.get(m0, m0)
        if two and m.endswith('/rubber_tree/rubber_tree.vmdl') and _u(o[0], o[1], 'variant') > 0.0:       # round 7: every other rubber tree is the second crown
            m = RUBBER_B; _set(e, 'model', m); st['rubber_b'] += 1
        lo, hi = bounds(m)
        known = default_bounds is None or (tuple(lo), tuple(hi)) != (tuple(default_bounds[0]), tuple(default_bounds[1]))
        sc = np.abs(np.array(e.get('scales') or (1, 1, 1), float))
        ext = (np.array(hi, float) - np.array(lo, float)) * sc
        h = float(ext[2]); rad = 0.5 * float(np.linalg.norm(ext)); dim = float(ext.max())
        solid = (p.get('solid') or '6') != '0'
        r4ok = known and not any(k in m.lower() for k in R4_SKIP_K)
        # ---- R4 fade
        if do_f and r4ok and not solid and h < CONCEAL_H and family(m) in FADE_FAMS:
            new = next((f for r, f in FADE_STEPS if rad < r), None)
            cur = _f(p.get('fademaxdist'))
            if new is not None and cur > new:
                cmin = _f(p.get('fademindist'), -1.0)
                nmin = FADE_MIN_K * new if cmin <= 0 else min(cmin, FADE_MIN_K * new)
                _set(e, 'fademaxdist', '%d' % new); _set(e, 'fademindist', '%d' % round(nmin))
                st['fade_lowered'] += 1; fade_by[short(m)] += 1; fade_saved[short(m)] += cur - new
        # ---- R4 shadow
        if do_s and r4ok and dim < SHADOW_DIM and (p.get('disableshadows') or '0') != '1':
            _set(e, 'disableshadows', '1'); st['shadow_off'] += 1; shad_by[short(m)] += 1
        if (p.get('disableshadows') or '0') != '1' and known:
            ml = m.lower()
            if do_far and any(k in ml for k in FAR_SHADOW_K): far_cand.append((e, o, short(m), 'far'))
            elif dress in ('far', 'all') and any(k in ml for k in DRESS_SHADOW_K): far_cand.append((e, o, short(m), 'dress'))
        # ---- R3 colour (collected, then tinted in one go: the ground sample is one array call)
        if do_c:
            f = family(m)
            if f is None: continue
            rc = (p.get('rendercolor') or '255 255 255').split()
            if [int(_f(v, 255)) for v in rc[:3]] != [255, 255, 255]: st['kept_colour'] += 1; continue
            items.append(dict(fam=f, x=o[0], y=o[1], z=o[2], h=h, gz=float(L.gz(o[0], o[1])), model=m)); targets.append(e)
    if far_cand:
        X = np.array([c[1][0] for c in far_cand]); Y = np.array([c[1][1] for c in far_cand])
        bd = band_dist(X, Y)
        # (r5 review) dressing decides per building, not per piece: a piece takes the nearest-to-play distance of the dressing within
        # DRESS_LINK of it (chained), so a wall row is never split into shadowed and unshadowed halves at the 1,200-u line (gen 7a: 17)
        dk = np.array([c[3] == 'dress' for c in far_cand])
        if dk.any():
            idx = np.nonzero(dk)[0]; P = np.stack([X[idx], Y[idx]], 1); b = bd[idx].astype(float).copy()
            near = [np.nonzero(np.hypot(*(P - P[j]).T) < DRESS_LINK)[0] for j in range(len(idx))]
            for _ in range(64):
                nb = np.array([b[n].min() for n in near])
                if np.array_equal(nb, b): break
                b = nb
            bd = np.asarray(bd, float).copy(); bd[idx] = b
        for (e, o, s, kind), b in zip(far_cand, bd):
            if kind == 'dress' and dress == 'all' or b > SHADOW_BAND:
                _set(e, 'disableshadows', '1'); st['shadow_off_' + kind] += 1; shad_by[s] += 1
            else: st['shadow_kept_near_' + kind] += 1
    if items:
        cols = tint_all(items)
        for it, e, c in zip(items, targets, cols):
            if c is None: continue
            _set(e, 'rendercolor', '%d %d %d' % tuple(int(round(v * 255)) for v in c))
            st['tinted'] += 1; st['tinted_' + it['fam']] += 1
            fam_rgb[(it['fam'], short(it['model']))].append(c)
            if it['h'] >= CONCEAL_H and it['fam'] in ('plant', 'tree', 'wood'): st['tinted_conceal'] += 1
    st = dict(st)
    if report is not None:
        tab = []
        for (f, s), cs in sorted(fam_rgb.items(), key=lambda kv: (kv[0][0], -len(kv[1]))):
            C = np.array(cs); y = C @ LUMA
            tab.append(dict(fam=f, model=s, n=len(cs), mean=[round(float(v) * 255) for v in C.mean(0)], min_ch=round(float(C.min()) * 255),
                            luma=[round(float(y.min()), 3), round(float(np.median(y)), 3), round(float(y.max()), 3)],
                            hist=np.histogram(y, bins=(0.78, 0.82, 0.86, 0.90, 0.94, 0.98, 1.001))[0].tolist()))
        report.update(tints=tab, fade_by=dict(fade_by.most_common()), fade_saved_u=dict(fade_saved.most_common()), shadow_by=dict(shad_by.most_common()))
    return st


def build(W):
    """mv_places.detail_pass entry: every prop_static in vmaplib.new_children (all of the generator's entities so far)"""
    if not _on('MV_TINT'):
        return dict(off='MV_TINT=0')
    import vmaplib, placer
    ents = [c for c in vmaplib.new_children if getattr(c, 'type', '') == 'CMapEntity']
    canon = {v: k for k, v in getattr(W, 'lod_swap', {}).items()}
    tris = _on('MV_TINT_TRIS')
    before = view_tris(ents) if tris else None
    rep = {}
    st = apply(ents, W.B, canon, default_bounds=placer.DEFAULT, report=rep)
    if tris and before is not None:
        after = view_tris(ents)
        M_ = lambda v: '%.2f M' % (v / 1e6)
        print('  mv_tint R4: drawn prop triangles at the 7 eyes (LODs 1080p, fades) avg %s -> %s, max %s -> %s; sun-shadow casters %d -> %d '
              '(%s -> %s tris; within 4,000 u of an eye avg %s -> %s)' % (
                  M_(before['drawn_lod_avg']), M_(after['drawn_lod_avg']), M_(before['drawn_lod_max']), M_(after['drawn_lod_max']),
                  before['shadow_casters'], after['shadow_casters'], M_(before['shadow_tris']), M_(after['shadow_tris']),
                  M_(before['shadow_tris_near_avg']), M_(after['shadow_tris_near_avg'])))
        st['tris_before'] = before; st['tris_after'] = after
    if rep.get('fade_by'): print('  mv_tint R4 fades lowered: ' + ', '.join('%s %d' % kv for kv in list(rep['fade_by'].items())[:10]))
    if rep.get('shadow_by'): print('  mv_tint R4 shadows off: ' + ', '.join('%s %d' % kv for kv in list(rep['shadow_by'].items())[:10]))
    W.tint_report = rep
    return {k: v for k, v in st.items() if not k.startswith('tris_')}
