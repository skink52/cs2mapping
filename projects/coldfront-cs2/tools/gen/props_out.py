"""props_out.py: real models in the outside slots of mg_coldfront instead of pieces built from blocks: ours from tools/make_props.py (models/coldfront/out/cf_out_*) and stock ones.

  put(C, note, f, L, W, h, key)      a cover slot: True when models fill it (the caller adds the clip box), False = town_cover's own function builds it
  net / post / kerb / bank / papers     world meshes: winter nets, roof posts, kerb stones, the earth under the guns' sandbags, notices;  details / details2      small things at their places
  panels / bagline / loglines / barbs / tubs / engine / booth / hog / bollard      walls, rail cars, passport booths, posts; each says whether it did it
What a man stands behind is where the picture is: a model is fitted to its slot (length, width, height) and never past it; long slots take two or three side by side, high ones two tiers.
Without --own, or before the models are built (props.json missing), every call says False and the old pieces stay. AI-generated (Claude) for skink52. Checked offline."""
import json, math, os, re
import numpy as np

BASE = os.environ.get('COLDFRONT_PROPS', 'F:/CS2Offload/coldfront_partb_20261228/outside'); REL = 'models/coldfront/out/cf_out_'; _J = {}
# stock: (path, low corner, high corner, triangles), from data/stock_prop_facts.jsonl; each has all its pictures and a collision shape of its own size
STOCK = {
    'pallets': ('props/de_vertigo/pallet_stack01', (-34.5, -32.1, 0), (36.2, 31.7, 64), 3240),
    'pallet': ('de_overpass/construction/wood_pallet/wood_pallet', (-26.3, -31.2, 0), (28.1, 31.1, 7.1), 752),
    'reel': ('generic/cable_drum_kit_01/cable_drum_01', (-26, -34, 0), (26, 34.1, 68.1), 889),
    'barrel': ('generic/metal_barrel_001/metal_barrel_001', (-15.5, -15.5, 0.1), (15.5, 15.5, 46), 808),
    'barrel2': ('props/de_dust/dust_rusty_barrel', (-14.8, -14.8, 0), (14.8, 14.8, 45), 892),
    'bollard': ('generic/bollard_kit_01/bollard_02_base', (-6.1, -6.1, 0), (6.1, 6.1, 49.3), 670),
    'slalom': ('rush/concrete_fence_160_01b', (0, -6.8, 0), (160, 6.8, 129.9), 2400),
    'fence64': ('de_cache_s2/concrete_fence/ch2_concrete_fence_modular_64', (-64, -8, 0), (0, 0, 128), 174),
    'fence128': ('de_cache_s2/concrete_fence/ch2_concrete_fence_modular_128', (-128, -8, 0), (0, 0, 128), 314),
    'fence256': ('de_cache_s2/concrete_fence/ch2_concrete_fence_modular_256', (-256, -8, 0), (0, 0, 128), 610),
    'loader_b': ('props/dust_massive/front_loader/front_loader_back', (-61.5, -150.5, 0), (61.5, 21.5, 138.9), 6732),
    'loader_f': ('props/dust_massive/front_loader/front_loader_front', (-61.7, -29.4, 0.1), (61.7, 185.6, 171.1), 6434),
    'loader_g': ('props/dust_massive/front_loader/front_loader_glass', (-32.3, -41.8, 96.5), (32.3, 16, 131.7), 38),
    'loco': ('props/de_train/hr_train_s2/train_railcars/train_locomotive_shunter_01', (-197.5, -68.4, -0.4), (204.3, 68.4, 182), 31581),
    'wagon': ('props/de_inferno/wagon', (-46, -37.6, -0.5), (157.3, 37.6, 76), 3456),
    'cart': ('props/de_dust/wagon', (-22.8, -26.3, -0.1), (94.1, 26.3, 48.4), 1612),
    'grit': ('props/de_dust/hr_dust/dust_garbage_container/dust_garbage_container', (-37, -26.2, 0), (37, 26.5, 61.8), 2872),
    'barb': ('props/de_nuke/hr_nuke/chainlink_fence_001/chainlink_fence_barbwire_001_128', (-2, -0.3, 0), (2, 128.1, 32), 600),
    'block': ('props/de_nuke/hr_nuke/nuke_concrete_barrier/nuke_concrete_block128', (-20, -64, 0), (20, 64, 46), 1320),
    'crate': ('generic/crate_wooden_01/crate_wooden_01_a', (-22.3, -22.2, 0), (21.7, 21.8, 44), 770),
    'crate_l': ('generic/crate_wooden_01/crate_wooden_01_d', (-22.1, -35.9, 0), (21.9, 36.1, 43.9), 848),
    'crate_f': ('generic/crate_wooden_01/crate_wooden_01_e', (-22.1, -35.9, 0), (21.9, 36.1, 22), 756),
    'empties': ('de_inferno/inferno_winebar_interior_01/inferno_winebar_crate_01_a', (-9, -5, 0), (9, 5, 6.3), 132),
    'broom': ('cs_italy/props/broom/italy_broom_1', (-3.5, -11.6, 0.2), (3.5, 6.8, 68.2), 394),
    'shovel': ('generic/gardening_tools_kit_01/gardening_tools_shovel', (-0.8, -4.7, 0), (1.9, 4.7, 76.2), 300),
    'pail': ('props_junk/metalbucket01a_static', (-8.8, -8.3, -8), (8.8, 8.3, 8), 220),
    'case': ('de_overpass/luggage/suitcase/suitcase_003', (-13.3, -3.2, -0.1), (13.4, 5.1, 17), 2628),
    'line': ('cs_italy/props/clothing/italy_hanging_clothes_line_1', (-171.3, -0.8, -3.7), (0, 0.8, 0.6), 104),
    'wash_a': ('cs_italy/props/clothing/italy_hanging_clothes_1', (-1.4, -9.8, -41.3), (1.4, 8.5, 1.4), 1170),
    'wash_b': ('cs_italy/props/clothing/italy_hanging_clothes_2', (-2.4, -6.2, -35.5), (2.2, 5.6, 2.4), 819),
    'box2': ('cs_italy/italy_crates/italy_wooden_crate_02', (-10.1, -18.4, -0.5), (10.1, 18.1, 16.4), 300),
    'elec': ('generic/electrical_boxes_kit_01/electrical_box_01_large_01', (-28.4, -25, 11.8), (28.4, -0.2, 104.3), 428),
    'elec_d': ('generic/electrical_boxes_kit_01/electrical_box_01_large_door_01', (-46.3, -1.9, -40.1), (0.5, 1.9, 40.1), 202),
    'elec_b': ('generic/electrical_boxes_kit_01/electrical_box_01_large_01_standing_bottom', (-28.5, -25, 0), (28.5, 0, 14), 174),
}
OLIVE, SLATE, SAND = '112 118 86', '112 122 126', '140 126 96'             # sheets and painted boards: West farm and army, East border troops


def ready(C):
    """our models are wanted and built"""
    if not C.own: return False
    if not _J and os.path.exists(BASE + '/props.json'): _J.update(json.load(open(BASE + '/props.json')))
    if not _J and not getattr(C, '_no_out', 0): C._no_out = 1; C.note('outside props are not built (tools/make_props.py): the pieces made of blocks stay')
    return bool(_J)


def ext(n):
    """(path, low corner, high corner, triangles) of a model; ours without the loose snow at its foot, the top with the snow on it"""
    if n in STOCK: q = STOCK[n]; return 'models/' + q[0] + '.vmdl', q[1], q[2], q[3]
    j = _J[n]; return REL + n + '.vmdl', (j['min'][0], j['min'][1], 0.0), (j['max'][0], j['max'][1], j['top']), j['tris'][0]


def lie(C, f, L, W, tilt=True, most=.16):
    """how a thing L x W lies on sloping ground: (rise along s, rise along d, how much its origin moves up). It follows the slope up to 9 degrees (most = .16; vehicles .27, 15 degrees); what the slope leaves open under a corner is taken by sinking it, 5 u at most.
    tilt=False: it stands upright and only sinks to its lowest corner (8 u at most)"""
    q = [(s, d) for s in (-.46 * L, 0, .46 * L) for d in (-.46 * W, 0, .46 * W)]; z = np.array([C.surf(*f.at(*p)) for p in q]) - f.z; s, d = np.array(q).T
    if z.max() - z.min() < 2.5: return None
    if not tilt: return (0.0, 0.0, -float(np.clip(-z.min() - .5, 0, 8)))
    a, b = (float(np.clip((z * v).sum() / (v * v).sum(), -most, most)) for v in (s, d)); m = float(z.mean()); gap = float((m + a * s + b * d - z)[[0, 2, 6, 8]].max()); return a, b, m - min(5.0, max(0.0, gap - .8))


def off_kerb(C, o, p, z, h):
    """a piece of cover that would stand across a kerb stone moves off it, 26 u at most, to the side that asks for less; it stays when something is in the way there. The layout's entry moves with it, so everybody who reads it later agrees. -> moved by"""
    import shapes as S
    R = [r for r in getattr(C, 'kerb_runs', []) if min(math.dist(q, S.centre(p)) for q in r) < 220]; c = S.centre(p); best = None
    if not R or 'at' not in o: return 0.0
    def cross(q): return any(S.inside(*S.at_s(r, s), S.grow(q, 5.0)) for r in R for s in np.arange(4, S.cum(r)[-1] - 3, 6.0))
    if not cross(p): return 0.0
    old = {C.keep[k][1] for k in C._near(C._khash, S.bounds(p)) if S.touch(p, C.keep[k][0])}
    for d in (6, 10, 14, 18, 22, 26):
        for a in range(16):
            x, y = d * math.cos(a * math.pi / 8), d * math.sin(a * math.pi / 8); q = [(u + x, v + y) for u, v in p]
            if cross(q) or C.hits(q, z + 2, z + h) or {C.keep[k][1] for k in C._near(C._khash, S.bounds(q)) if S.touch(q, C.keep[k][0])} - old: continue
            best = (x, y); break
        if best: break
    if not best: C.note('cover %s stands across a kerb, no room beside it' % o['id']); return 0.0
    o['at'] = [o['at'][0] + best[0], o['at'][1] + best[1]]; C.note('cover %s: %.0f u off the kerb' % (o['id'], math.hypot(*best))); return math.hypot(*best)


UPRIGHT = re.compile(r'telephone|wayside|transformer|splinter|gravestones|fallen|trunk|spruce|pollard|boulder|well|stall|column')           # masonry, posts and what is dug in: level whatever the ground does


class Slot:
    """models in a slot: s along, d across (to the right), z over the ground, as in town_cover.Fr"""
    def __init__(self, C, f, key): self.C, self.f, self.key, self.n, self.lean = C, f, key, 0, None

    def raw(self, n, s, d, z, k=1.0, turn=0.0, tilt=(0.0, 0.0), solid='6', **kv):
        """by the model's own origin; k = one scale or three"""
        if self.lean:                                      # the whole slot lies on the slope: every piece turns and moves with it
            a, b, up = self.lean; t = math.radians(turn); s, d, z = s - a * z, d - b * z, z + a * s + b * d + up; tilt = (tilt[0] - math.degrees(math.atan(a * math.cos(t) - b * math.sin(t))), tilt[1] - math.degrees(math.atan(a * math.sin(t) + b * math.cos(t))))
        x, y = self.f.at(s, d); k = tuple(round(v, 3) for v in k) if not isinstance(k, (int, float)) else round(k, 3); self.C.prop(ext(n)[0], (x, y, self.f.z + z), (self.f.yaw + turn) % 360, k, '%s/p%d' % (self.key, self.n), solid, tilt=tilt, **kv)
        self.n += 1; self.C._count('town/outside models'); self.C._count('town/outside triangles', ext(n)[3])

    def fit(self, n, s, d, z, l, w, h, turn=0, **kv):
        """into the box l x w x h standing on z round (s, d); turn in quarters: 0, 90, 180, 270"""
        _, a, b, _ = ext(n); q = turn % 180 == 90; X, Y = (w, l) if q else (l, w); k = [X / (b[0] - a[0]), Y / (b[1] - a[1]), h / (b[2] - max(a[2], 0) if a[2] >= 0 else b[2] - a[2])]
        if max(k) / min(k) < 1.05: k = [min(k)] * 3                          # one scale for all three: such models can be drawn together
        c = [-(a[i] + b[i]) / 2 * k[i] for i in (0, 1)]; t = math.radians(turn); e, g = math.cos(t), math.sin(t); same = k[0] == k[1] == k[2]
        self.raw(n, s + e * c[0] - g * c[1], d - g * c[0] - e * c[1], z - min(a[2], 0) * k[2], k[0] if same else k, turn, **kv)

    def tile(self, n, L, W, h, z=0.0, turn=0, most=3, tiers=2, sink=.985, **kv):
        """as many as keep the model near its own shape: side by side along the slot, in tiers; every second one turned round. sink = where the next tier starts in the one below (round wood lies in the hollows: no gap to look through)"""
        _, a, b, _ = ext(n); X, Z = b[0] - a[0], b[2]; best = min(((abs(math.log(L / i / X)) + 1.3 * abs(math.log(h / j / Z)) + .16 * (i * j - 1), i, j) for i in range(1, most + 1) for j in range(1, tiers + 1)))
        _, i, j = best; e = h / (1 + sink * (j - 1))
        for q in range(j):
            for p in range(i): self.fit(n, (p - (i - 1) / 2) * L / i, 0, z + q * e * sink, L / i - (1.0 if i > 1 else 0), W * (.97 if q else 1), e, turn + (180 if (p + q) % 2 else 0), **kv)


BELONGINGS = {'cover/cf24'}                               # milk churns in the middle of the border road, next to the suitcases and the handcart of people who fled


def put(C, note, f, L, W, h, key):
    if not ready(C): return False
    west = f.a[0] < 0; o = Slot(C, f, key); v = f.var; flip = 180 * (v % 2); tarp = OLIVE if west else SLATE; has = lambda *w: any(q in note for q in w); tall = h >= 100
    r = C.rng('town/out/' + key); o.lean = None if 'concrete block' in note else lie(C, f, L, W, not UPRIGHT.search(note))          # the block stacks are levelled and sunk by feet.py
    # ---- sandbags, sacks, loads under sheets
    if has('under sheet', 'cement'): o.fit('saltsacks', 0, 0, 0, L, W, h, flip, rendercolor=(tarp, SAND)[v % 2])
    elif has('sandbag', 'sacks', 'ballast bags'): o.tile('bags_a' if L < 118 else 'bags_b', L, W, h, turn=flip)
    elif has('nets', 'tank tracks'): o.fit('saltsacks' if has('nets') else 'tarpload', 0, 0, 0, L, W, h, flip, rendercolor=tarp)
    elif has('coal bunker'): return False
    elif has('straw', 'hay bales', 'milk ramp') and not has('trailer') and not (has('milk ramp') and not tall): o.tile('bales', L, W, h, turn=flip)
    elif has('hay wagon', 'cold frames') and (tall or has('wagon')): o.fit('haywagon', 0, 0, 0, L, W, h, flip)
    elif has('hay rack'): o.fit('haywagon', 0, 0, 0, L, W, h, 180 - flip)          # the other way round than the wagon down the lane
    elif has('crate') and not has('stall'):
        if has('tarp', 'sheet') or L < 100: o.fit('saltsacks' if has('sheet') or v % 3 == 2 and h < 80 else 'tarpload', 0, 0, 0, L, W, h, flip, rendercolor=(tarp, SAND)[v % 2])
        else:                                                               # open ones: two long cases with a flat one on top, a cube beside them
            n = max(2, round(L / 74)); l = L / n
            for i in range(n):
                s = (i - (n - 1) / 2) * l; a = h * (.66 if (i + v) % 2 else .6)
                o.fit('crate_l', s, 0, 0, l - 1.5, W, a, 90 + 180 * (i % 2)); o.fit('crate_f' if (i + v) % 2 else 'crate', s + (l * .03 if i % 2 else 0), 0, a, l * (.92 if (i + v) % 2 else .6), W * .9, h - a, 90 if (i + v) % 2 else 0)
    # ---- timber, panels, stones for building
    elif has('firewood', 'woodpile', 'pollard') and tall or has('stacked kerbs') and west and tall and v % 2 == 0: o.fit('woodshed', 0, 0, 0, L, W, h, flip)
    elif has('firewood', 'woodpile'): o.fit('firewood', 0, 0, 0, L, W, h, flip)
    elif has('pipe'): o.tile('panels' if tall else 'pipes', L, W, h, turn=flip)           # pipes in two tiers leave gaps at head height
    elif has('post stack', 'border posts'): o.tile('logs', L, W, h, turn=flip, tiers=3, sink=.80)
    elif has('log stack'): o.tile('logs', L, W, h, turn=flip, sink=.80)
    elif has('rail stack', 'track parts', 'sleeper', 'timber'): o.tile('sleepers', L, W, h, turn=flip)          # Valve's rail stack has air between its rows
    elif has('panel'): o.tile('panels', L, W, h, turn=flip)
    elif has('paving', 'stacked kerbs'): o.fit('tarpload', 0, 0, 0, L, W, h, flip, rendercolor=(tarp, SAND)[v % 2]) if tall else None
    elif has('pallets') and tall: o.fit('tarpload', 0, 0, 0, L, W, h, flip, rendercolor=tarp)
    elif has('pallets'): n = max(1, round(L / 68)); [o.fit('pallets', (i - (n - 1) / 2) * L / n, 0, 0, L / n - 2, W, h * (1, .82)[i % 2] if n > 1 else h, 90 * 2 * (i % 2)) for i in range(n)]
    elif has('concrete block'):
        n = max(1, round(h / 42)); e = h / (1 + .91 * (n - 1)); [o.fit('block', (0, 1.5, -1)[i % 3], 0, i * e * .91, L - 3 * (i > 0), W, e, 90 + 180 * (i % 2)) for i in range(n)]
    # ---- wheels
    elif has('beet trailer') and tall: o.fit('trailer', 0, 0, 0, L, W, 52, flip, rendercolor='92 112 84'); o.fit('bales', 0, 0, 33, L * .94, W * .86, h - 33, flip)
    elif has('farm trailer', 'coal cart') and tall: o.fit('trailer', 0, 0, 0, L, W, 52, flip, rendercolor='120 78 60' if west else '96 108 112'); o.fit('tarpload', 0, 0, 33, L * .93, W * .84, h - 33, flip, rendercolor=tarp)
    elif has('army trailer'): o.fit('trailer', 0, 0, 0, L, W, 52, flip, rendercolor=tarp); o.fit('tarpload', 0, 0, 33, L * .93, W * .84, h - 33, flip, rendercolor=tarp)
    elif has('milk float'): o.fit('trailer', 0, 0, 0, L, W, 52, flip, rendercolor='196 200 196'); [o.fit('churns', s * L * .235, 0, 31, L * .45, W * .8, h - 31, 90 + 90 * s) for s in (-1, 1)]
    elif has('hand cart', 'handcart') and tall: o.fit('tarpload', 0, 0, 0, L, W, h, flip, rendercolor='150 134 100')
    elif has('ladder cart', 'field cart') or note.startswith('cart') and L > 140: o.fit('trailer', 0, 0, 0, L, W, 52, flip, rendercolor='132 112 84'); o.fit('tarpload', 0, 0, 33, L * .93, W * .84, h - 33, flip, rendercolor='150 134 100')          # Valve's ladder wagon is empty: one sees through it
    elif has('cart'): o.fit('cart', 0, 0, 0, L, W, h, flip)
    elif has('tractor and trailer'): e = 1 if v % 2 else -1; t = 1.24; a = 122 * t; o.fit('tractor', e * (L - a) / 2, 0, 0, a, 60 * t, 76 * t, 0 if e > 0 else 180, rendercolor=('152 60 44', '74 96 128')[v % 2]); o.fit('tarpload', -e * (a + 3) / 2, 0, 0, L - a - 3, W * .84, h, 0, rendercolor=tarp)
    elif has('tractor'): o.fit('tractor', 0, 0, 0, L, W, h * 1.32, flip, rendercolor='74 96 128')
    elif has('eastern wheel loader') and 'loader_e' in _J: o.fit('loader_e', 0, 0, 0, L, W, ext('loader_e')[2][2] * L / 222, flip, rendercolor='158 104 58')          # East's yard: not the American machine
    elif has('combine', 'excavator', 'loader'):
        k = min(L / 336.1, W / 123.4, h / 171.1 * 1.05); t = 270 - flip; e = 1 if t == 90 else -1; [o.raw(q, e * 17.5 * k, 0, 0, k, t, solid='6' if q != 'loader_g' else '0', **({} if q == 'loader_g' else dict(rendercolor='172 166 162'))) for q in ('loader_b', 'loader_f', 'loader_g')]
        if 'loadsnow' in _J: o.raw('loadsnow', e * 17.5 * k, 0, 0, k, t, solid='0')          # dull, a few winters old, and snowed in like all round it
    # ---- drums, churns, reels
    elif key in BELONGINGS:                                                             # out on the road beside the handcart: what they could not carry on
        l = min(L, 92.0); e = 1 if v % 2 else -1; o.fit('crate_l', 0, 0, 0, l, W, h * .56, 90); o.fit('crate_f', -e * l * .22, 0, h * .56, l * .5, W * .88, h * .44, 0); o.raw('case', e * l * .26, 0, h * .56, 1.0, 8, solid='0')
    elif has('churn'): o.fit('churns', 0, 0, 0, L, W, h, flip)
    elif has('milk ramp') and L > 100: o.fit('churns', -17, 0, 0, L - 34, W * .86, h, flip); o.fit('crate_f', L / 2 - 16.5, 0, 0, 32, W * .86, h * .62, 0)
    elif has('milk ramp'): o.fit('churns', 0, 0, 0, L, W, h, flip)
    elif has('wire drums', 'coils', 'cable drum'):
        if tall: o.fit('tarpload', 0, 0, 0, L, W, h, 0, rendercolor=tarp)          # a drum on its side leaves gaps a man is seen through
        else: k = min(h, L / max(1, round(L / h))) / 68.1; n = max(1, int(L / (68.1 * k) + .05)); [o.raw('reel', (i - (n - 1) / 2) * L / n, 0, 0, (min(W * .96 / 52, k * 1.25), k, k), 90) for i in range(n)]
    elif has('oil drums', 'fuel drums'):
        n = max(1, int(L / 34)); p = max(1, round(L / 60)); m = 2 if W > 57 else 1; [o.fit('pallet', (i - (p - 1) / 2) * L / p, 0, 0, L / p - 1.5, W, 7) for i in range(p)]; g = max(0.0, W / 2 - 16.5)
        for i in range(n):
            for q in range(m): b = 'barrel2' if (i * 2 + q * 3 + v) % 5 == 2 else 'barrel'; o.raw(b, (i - (n - 1) / 2) * L / n, g * (1 if (i + v + q) % 2 else -1), 7, (1.0, 1.0, min(1.1, (h - 7) / 46)), r.uniform(0, 360), **(dict(rendercolor=r.choice(('112 122 98', '150 92 66', '104 120 138', '150 142 124'))) if b == 'barrel' else {}))
    # ---- stones, trees, graves
    elif has('boulder'):
        if L < 60: o.fit('rock', 0, 0, -4, L, W, h + 4, flip)
        elif L < 130: o.fit('rock', 0, 0, -4, L, W, h + 4, flip)
        else: e = 1 if v % 2 else -1; o.fit('rock', e * L * .17, 0, -4, L * .66, W, h + 4, 180 * (v // 2 % 2)); o.fit('rock', -e * L * .27, 0, -4, L * .44, W * .9, h * .72 + 4, 90)
    elif has('trunk', 'spruce', 'pollard'): o.fit('trunk', 0, 0, 0, L, W, h, flip)
    elif has('gravestones'): o.fit('graves', 0, 0, 0, L, W, h, 0 if v % 2 else 180)
    elif has('wayside'): o.fit('cross', 0, 0, 0, L * .92, W, h + 4, 0)
    # ---- the rest
    elif has('splinter wall'): o.fit('splinter', 0, 0, 0, L, W, h, flip)
    elif has('sleeper wall'): o.tile('sleepers', L, W, h, turn=flip)
    elif has('telephone'): o.fit('phone', 0, 0, 0, L + 2, W + 2, h + 4, 90 * (v % 4), rendercolor='196 160 52' if west else '150 158 160')
    elif has('grit box'): o.fit('grit', 0, 0, 0, L, W, h, flip, rendercolor='158 164 160') if not tall else o.fit('tarpload', 0, 0, 0, L, W, h, 0, rendercolor=tarp)
    elif has('transformer'):
        for e in (-1, 1): k = (L / 57, W / 2 / 25, h / 104.3); t = 0 if e < 0 else 180; [o.raw(q, 0, 0, 0, k, t, rendercolor='150 156 138') for q in ('elec', 'elec_b')]; o.raw('elec_d', -e * 22.9 * k[0], -e * 23.6 * k[1], 58 * k[2], k, t, rendercolor='150 156 138')          # the door hangs on its right edge
    elif has('hedgehog pile'): [o.fit('hedgehog', e * L * .12, 0, 0, L * .76, W * .94, h, a) for e, a in ((-1, 0), (1, 180))]
    elif has('well') and tall: o.fit('tarpload', 0, 0, 0, L, W, h, 0, rendercolor=SAND)
    elif has('stall'):
        n = max(1, round(L / 66)); [o.fit('crate_l', (i - (n - 1) / 2) * L / n, 0, 0, L / n - 1, W * .94, 38, 90 + 180 * (i % 2)) for i in range(n)]; m = max(1, int(L / 39))  # goods on long cases, crates at their own size: gen/breaks.py puts ones there that break
        [o.fit('box2', (i - (m - 1) / 2) * L / m, e * max(10.6, W * .24), 38, 36.5, 20.2, 16.9, 90 + 180 * r.randrange(2)) for i in range(m) for e in (-1, 1)]
    else: return False
    return o.n > 0


# ================================================================ walls
def frames(C, line, a, b, step):
    """pieces of about `step` along a wall: (frame at the middle on the lowest ground of the piece, length, highest ground - lowest)"""
    import shapes as S
    from town_cover import Fr
    n = max(1, round((b - a) / step)); out = []
    for i in range(n):
        u, v = S.at_s(line, a + (b - a) * i / n), S.at_s(line, a + (b - a) * (i + 1) / n); m = ((u[0] + v[0]) / 2, (u[1] + v[1]) / 2); g = [C.surf(*q) for q in (u, m, v)]; out.append((Fr(m, math.degrees(math.atan2(v[1] - u[1], v[0] - u[0])), min(g)), math.dist(u, v), g[1] - min(g), max(g) - min(g)))
    return out


def panels(C, K, key, line, a, b, h, t, slalom=False):
    """prefabricated panels, each one upright and level, stepped where the ground slopes. -> how far the wall's core must stay under the top, or None"""
    if not ready(C) or b - a < 24: return None
    drop = 0.0; F = []
    import shapes as S
    cuts = [a] + [s for s in S.cum(line) if a + 8 < s < b - 8] + [b]                      # a panel never crosses a corner of the wall
    for u, v in zip(cuts, cuts[1:]): F += frames(C, line, u, v, 160.0 if slalom else 128.0 if h < 200 else 200.0)
    for i, (f, l, up, d) in enumerate(F): o = Slot(C, f, '%s/panel%d_%d' % (key, int(a), i)); n = 'slalom' if slalom else 'fence64' if l < 90 else 'fence128' if l < 180 else 'fence256'; o.fit(n, 0, 0, -6, l, t, h + up + 6, 180 * (i % 2 if slalom else 0), **(dict(rendercolor='190 185 174') if slalom else {})); drop = max(drop, d)
    return drop + 9.0


def bagline(C, key, line, a, b, h, t):
    """sandbags on a line: one or two courses of the short piece; bank = height of the earth under them"""
    if not ready(C): return False
    bank = max(0.0, h - 36.0) if t > 34 else 0.0; H = h - bank; n = max(1, round(H / 32))
    for i, (f, l, up, d) in enumerate(frames(C, line, a, b, 62.0)):
        o = Slot(C, f, '%s/bags%d_%d' % (key, int(a), i)); [o.fit('bagrow', 0, 0, bank + up + q * H / n - (4 if q == 0 else 0), l * 1.03, min(t * (.94 if bank else 1.0), 40), H / n + (4 if q == 0 else 0), 180 * ((i + q) % 2)) for q in range(n)]
    return True


def loglines(C, key, line, a, b, h, t):
    if not ready(C): return False
    for i, (f, l, up, d) in enumerate(frames(C, line, a, b, 150.0)): f.var = i; Slot(C, f, '%s/logs%d_%d' % (key, int(a), i)).tile('logs', l - 1, t, h + up, turn=180 * (i % 2), most=1, sink=.80)
    return True


def barbs(C, key, line, a, b, h):
    if not ready(C): return False
    for i, (f, l, up, d) in enumerate(frames(C, line, a, b, 192.0)): o = Slot(C, f, '%s/barb%d_%d' % (key, int(a), i)); o.fit('barb', 0, 0, h + up - 1, l, 4, 32, 90, solid='0')
    return True


# ================================================================ rail cars, booths, posts
def tubs(C, f, L, W, h, key):
    if not ready(C): return False
    n = max(1, round(L / 112)); o = Slot(C, f, key); [o.fit('tub', (i - (n - 1) / 2) * L / n, 0, 0, L / n - 3, W, h, 180 * (i % 2), rendercolor=('120 104 92', '96 106 110', '132 116 92')[i % 3]) for i in range(n)]; return True


def engine(C, f, L, W, h, key):
    if not ready(C): return False
    o = Slot(C, f, key); k = min(L / 401.8, W / 136.8, h / 182.0 * 1.02); o.raw('loco', -3.4 * k, 0, .4 * k, k, 0); 'snow_loco' in _J and o.raw('snow_loco', -3.4 * k, 0, .4 * k, k, 0, solid='0'); return True


def booth(C, f, L, W, h, key):
    if not ready(C): return False
    Slot(C, f, key).fit('booth', 0, 0, 0, L + 8, W + 10, h + 7, 0 if f.a[1] < 1245 else 180, rendercolor='128 142 140'); return True


def hog(C, q, z, yaw, key):
    if not ready(C): return False
    from town_cover import Fr
    Slot(C, Fr(q, yaw, z), key).raw('hedgehog', 0, 0, -1.5, .96); return True


def bollard(C, q, z, key):
    if not ready(C): return False
    from town_cover import Fr
    Slot(C, Fr(q, C.rng('town/post/' + key).uniform(0, 360), z), key).raw('post', 0, 0, 0); return True


def details(C):
    """small things from D:/work/warfare3/look2/front/details.json (28 Dec 2026) that need no model of their own: stock pieces against walls, out of the way"""
    if not ready(C): return
    import shapes as S, town_cover as O
    def at(tag, x, y, yaw): return Slot(C, O.Fr((x, y), yaw, C.surf(x, y)), 'detail/' + tag)
    def shut(tag, o, L, W, h):                                                       # men and hulls slide along a plain box
        q = S.rect((o.f.a[0], o.f.a[1]), (L, W), o.f.yaw); C.mesh(S.prism(q, o.f.z - 8, o.f.z + h, 'clip'), 'clip', 'detail/%s/0' % tag); C.solid(q, o.f.z - 8, o.f.z + h, tag, 'detail')
    r = C.rng('town/outside/details')
    # empties of the inn, waiting for the brewer's cart: NW2, wall to the alley
    o = at('inn_yard', -538.0, 805.3, 39.1); [o.raw('empties', s + r.uniform(-.6, .6), r.uniform(-.6, .6), k * 6.2, 1.0, r.uniform(-4, 4), solid='0') for s, n in ((-30, 7), (-10, 5), (10, 7), (31, 4)) for k in range(n)]; shut('inn_yard', o, 84, 14, 48)
    # washing frozen on the line: lowest edge over a man's head
    for tag, x, y, tint in () if C.own else (('laundry_w', -1760, 507, '196 198 200'), ('laundry_e', 2343, 1667, '176 180 184')):      # own houses: town_front.py washing() hangs it on frames
        o = at(tag, x, y, 0.0); o.raw('line', 60, 0, 130, (.7, 1, 1), 0, solid='0'); [o.raw(n, s, 0, 129, 1.0, 90 + r.uniform(-3, 3), solid='0', rendercolor=tint) for n, s in (('wash_a', -14), ('wash_b', 22))]
    # what travellers left at the pass office
    o = at('customs', 2270, 1467, 0.0); o.fit('crate_l', 0, 0, 0, 72, 24, 34, 90); o.raw('case', -14, 2, 34, 1.0, 6, solid='0'); o.raw('case', 54, 1, 0, 1.0, 3, solid='0'); shut('customs', o, 138, 24, 70)
    # tools of the pointsman and the stokers on the signal box, a pail at the washing stair
    import leaning                                                                   # 29 Dec 2026: they lean on the plain wall (x 1715) right of the door of the box; the bank falls there, so each foot asks for its own ground
    for n, y, a, b in (('broom', -1364, 9.0, 2.0), ('shovel', -1375, 8.0, -2.0)):
        q = leaning.pose(n, a, b); o = at('points_' + n, 1715 - q['out'], y, 90.0); o.raw(n, 0, 0, q['up'], 1.0, 90 + q['yaw'], tilt=q['tilt'], solid='0')
    o = at('washing', -925, 1287, 128.9); o.raw('pail', 0, 0, 4, 1.0, 20, tilt=(9, 0), solid='0')


# ---------------------------------------------------------------- second round, 28 Dec 2026: nets, posts, kerbs, earth banks (world meshes), and the small models of make_props.SECOND
NET, LINEN, PAPER = ('materials/coldfront/out/cf_out_net.vmat', 'materials/coldfront/out/cf_out_sheet.vmat', 'materials/coldfront/props/cf_notices.vmat')


def patch(C, key, P, mat, uv, layer='detail', paint=None):
    """a sheet of quads from points P[i][j] with its own picture places uv(i, j); looks up"""
    import ground_mesh as GM
    n, m = len(P), len(P[0]); v = [tuple(map(float, q)) for r in P for q in r]; f = [[i * m + j, (i + 1) * m + j, (i + 1) * m + j + 1, i * m + j + 1] for i in range(n - 1) for j in range(m - 1)]
    a, b, c = (np.array(v[k]) for k in f[len(f) // 2][:3])
    if np.cross(b - a, c - b)[2] < 0: f = [q[::-1] for q in f]
    GM.write(C, v, f, [mat] * len(f), [[uv(k // m, k % m) for k in q] for q in f], paint and ([paint(k // m, k % m)[0] for q in f for k in q], [paint(k // m, k % m)[1] for q in f for k in q]), key, layer=layer, smooth=70)


def net(C, K, o, p, z, t):
    """winter net over a group: limed scrim sagging between its poles, ragged hem, bed sheets woven in, snow in the middle. Size, height and body as before"""
    if not ready(C) or not os.path.exists(BASE + '/addon/' + NET): return False
    import shapes as S
    a, b, _, d = (np.array(q[:2], float) for q in p); L, W = np.linalg.norm(b - a), np.linalg.norm(d - a); n, m = max(6, round(L / 26)), max(6, round(W / 26)); r = C.rng('town/net/' + o['id']); k1, k2 = max(1, round(L / 190)), max(1, round(W / 190)); f = [r.uniform(0, 6.28) for _ in range(4)]
    def h(u, v):
        e = 1 - min(u, 1 - u, v, 1 - v) * 2; pole = (.5 + .5 * math.cos(2 * math.pi * k1 * u)) * (abs(v - .5) * 2) ** 3 + (.5 + .5 * math.cos(2 * math.pi * k2 * v)) * (abs(u - .5) * 2) ** 3; return z + t * min(1.0, .12 + .45 * e * e + .43 * min(1, pole)) + .5 * math.sin(u * 17 + f[0]) * math.sin(v * 13 + f[1]) * (1 - e ** 6)
    at = lambda u, v, up=0.0: (*(a + (b - a) * u + (d - a) * v), h(u, v) + up)
    P = [[at(i / n, j / m) for j in range(m + 1)] for i in range(n + 1)]; patch(C, 'canopy/' + o['id'], P, NET, lambda i, j: (P[i][j][0] / 128, -P[i][j][1] / 128))
    rim = [(i / n, 0.0) for i in range(n)] + [(1.0, j / m) for j in range(m)] + [(i / n, 1.0) for i in range(n, 0, -1)] + [(0.0, j / m) for j in range(m, 0, -1)]; rim.append(rim[0]); low = [r.uniform(4, 9) for _ in rim]; low[-1] = low[0]; c = (a + b + d - a) / 2 + (d - a) * 0; c = (a + b) / 2 + (d - a) / 2
    H = [[at(u, v), tuple(np.array(at(u, v)) + (*((np.array(at(u, v)[:2]) - c) / max(1, np.linalg.norm(np.array(at(u, v)[:2]) - c)) * 1.5), -q))] for (u, v), q in zip(rim, low)]; s = np.cumsum([0] + [math.dist(x[0], y[0]) for x, y in zip(H, H[1:])]); patch(C, 'canopy/%s/hem' % o['id'], H, NET, lambda i, j: (s[i] / 128, j * low[i] / 128), 'deco')
    for k in range(5):                                                               # sheets from the houses
        u0, v0 = (k + .5) / 5 + r.uniform(-.05, .05), r.uniform(.16, .5); y = r.choice((-1, 1)) * r.uniform(.05, .22); l = min(.9 - v0, r.uniform(70, 120) / W); w = r.uniform(8, 11) / L; q = 7
        if v0 + l > .92: v0 = .92 - l
        S_ = [[at(min(.97, max(.03, u0 + y * i / q + e * w)), v0 + l * i / q, 1.0 + (1.6 if i % 2 else 0)) for e in (-1, 1)] for i in range(q + 1)]; patch(C, 'canopy/%s/sheet%d' % (o['id'], k), S_, LINEN, lambda i, j, l=l: (.02 + .96 * j, i * l * W / q / 64), 'deco')
    snow = 'w_snow' if 'w_snow' in __import__('ctx').MATS else None
    if snow:
        g = 8; R = [[(.5 + .25 * (x / g * 2 - 1) * (1 + .16 * math.sin(y * 1.9 + f[2])), .5 + .25 * (y / g * 2 - 1) * (1 + .16 * math.sin(x * 1.7 + f[3]))) for y in range(g + 1)] for x in range(g + 1)]
        G = [[at(*R[x][y], -.8 + 4.2 * (max(0, 1 - max(abs(x / g * 2 - 1), abs(y / g * 2 - 1)) ** 2)) ** .8) for y in range(g + 1)] for x in range(g + 1)]; patch(C, 'canopy/%s/snow' % o['id'], G, snow, lambda i, j: (G[i][j][0] / 192, -G[i][j][1] / 192), 'deco')
    return True


def post(C, K, f, w, h, mat, n=0):
    """post of a net or a wooden roof: a peeled pole with rope at its head, or a chamfered post on a cut stone with two braces. h = up to what it carries"""
    if not ready(C): return False
    import town_parts as T, shapes as S
    ring = lambda r, z, k=8, x=0.0, y=0.0: [f.P(x + r * math.cos(2 * math.pi * (i + .5) / k), y + r * math.sin(2 * math.pi * (i + .5) / k), z) for i in range(k)]
    if mat == 'planks':
        K.add('detail', T.loft([ring(2.9, -14), ring(2.7, h * .5, 8, .5), ring(2.2, h + 2.5)], ['log'] * 8, ('planks', 'planks'))); K.add('trim', *[T.loft([ring(3.3, h - q - 2.2), ring(3.3, h - q)], ['sack'] * 8, ('sack', 'sack')) for q in (3.5, 7.5)], *[f.bx(3.4 * math.cos(a), 3.4 * math.sin(a), -4, 4.4, 3.2, 8 + 2 * i, 'planks') for i, a in enumerate((.4 + n, 2.5 + n, 4.6 + n))])
    else:
        e = w / 2; c = 1.4; sq = lambda q, z, c=c: [f.P(x, y, z) for x, y in ((-q + c, -q), (q - c, -q), (q, -q + c), (q, q - c), (q - c, q), (-q + c, q), (-q, q - c), (-q, -q + c))]
        K.add('detail', T.loft([sq(e, 5), sq(e, h)], [mat] * 8, (mat, mat))); K.add('trim', T.loft([sq(e + 4.6, -14, 1), sq(e + 4.2, 4, 1), sq(e + 2.2, 7, 1)], ['ashlar'] * 8, ('ashlar', 'ashlar')), T.loft([sq(e + .5, 8), sq(e + .5, 11)], ['iron'] * 8, ('iron', 'iron')))
        K.add('trim', *[f.bar(s * (e - 1), h - 24, s * (e + 19), h - 2, 4.6, 2.3, mat, -2.3, '') for s in (-1, 1)])
    return True


def kerb(C, run, z, key, H, W):
    """a run of single kerb stones, 40 to 52 long, bevelled, some chipped, a few sunk or leaning. Drawn only: the smooth body men and hulls touch lies inside them, 1 u lower"""
    C.kerb_runs = getattr(C, 'kerb_runs', []) + [list(run)]
    if not ready(C): return False
    import shapes as S
    r = C.rng('town/kerbs/' + key); q = S.cum(run); L = q[-1]; s = 0.0; n = [0, 0]; V, F = [], []; hz = lambda x: float(np.interp(x, q, z)); e = W / 2
    C.mesh(S.ribbon(run, W - 1.6, [c - 10 for c in z], [z[0] - 5.0] + [c + H - 1.0 for c in z[1:-1]] + [z[-1] - 5.0], 'g_kerb'), 'detail', key)
    while s < L - 6:
        l = r.uniform(40, 52); l = L - s if L - s - l < 22 else l; a, b = s + .45, s + l - .45; s += l; u, v = S.at_s(run, a, q), S.at_s(run, b, q); d = math.dist(u, v)
        if d < 4: continue
        t = ((v[0] - u[0]) / d, (v[1] - u[1]) / d); o = (-t[1], t[0]); x = r.random(); sink = [r.uniform(0, .5)] * 2; lean = r.uniform(-.25, .25); side = r.uniform(-.35, .35)
        if x < .09: sink = [r.uniform(1.6, 2.8)] * 2
        elif x < .17: sink = [0.2, r.uniform(1.4, 2.6)]; lean = r.uniform(-.9, .9)
        if a < 1: sink[0] = H + 2.2                                                                         # the first and the last run into the ground
        if b > L - 1: sink[1] = H + 2.2
        rows = []
        for k, (p, w, g) in enumerate(((u, hz(a), sink[0]), (v, hz(b), sink[1]))):
            c = 1.5; chip = (r.uniform(1.5, 3.6), r.uniform(1.4, 3.2)) if r.random() < .22 else (0, 0); j = r.choice((-1, 1)); at = lambda y, h: (p[0] + o[0] * (y + side), p[1] + o[1] * (y + side), w + h)
            top = H - g; rows.append([at(-e, -8), at(-e, top - c - lean - (chip[1] if j < 0 else 0)), at(-e + c + (chip[0] if j < 0 else 0), top - lean), at(e - c - (chip[0] if j > 0 else 0), top + lean), at(e, top - c + lean - (chip[1] if j > 0 else 0)), at(e, -8)])
        i = len(V); V += rows[0] + rows[1]; F += [[i + k, i + k + 1, i + k + 7, i + k + 6] for k in range(5)] + [[i + k for k in (5, 4, 3, 2, 1, 0)], [i + 6 + k for k in range(6)]]; n[0] += 1
    a, b, c = (np.array(V[k]) for k in F[2][:3])
    if np.cross(b - a, c - b)[2] < 0: F = [f[::-1] for f in F]
    C.mesh((V, F, ['g_kerb'] * len(F)), 'deco', key + '/stones', closed=False); C._count('town/kerb stones', n[0]); return True


def bank(C, key, pts, w, h):
    """the earth under a gun's sandbags: a rounded, uneven bank in the ground's own material, snow on what looks up and in its east lee. pts = middle line, w = half width of the wall, h = where the bags begin"""
    import shapes as S, winter as WI, winter_mats as WM
    r = C.rng('town/bank/' + key); q = S.cum(pts); L = q[-1]; n = max(4, round(L / 16)); on = WI.on(C); f1, f2, f3 = WI.wob(r, 5, 40, 160), WI.wob(r, 5, 30, 110), WI.wob(r, 4, 50, 200)
    half = [(w + 12, -.16), (w + 8, .03), (w + 3, .17), (w - 1, .38), (w - 4.5, .66), (w - 8.5, .90), (w * .42, 1.03)]; sec = [(-x, y) for x, y in half] + [(x, y) for x, y in half[::-1]]; P = []
    for i in range(-1, n + 2):
        s = L * min(max(i / n, 0), 1); p = S.at_s(pts, s, q); a, b = S.at_s(pts, max(0, s - 3), q), S.at_s(pts, min(L, s + 3), q); d = math.dist(a, b); t = ((b[0] - a[0]) / d, (b[1] - a[1]) / d); o = (-t[1], t[0]); end = i in (-1, n + 1); p = (p[0] + t[0] * 10 * ((i > n) - (i < 0)), p[1] + t[1] * 10 * ((i > n) - (i < 0))); row = []
        for k, (x, y) in enumerate(sec):
            m = x * (.8 if end else 1) + 1.4 * f1(s + k * 23) * (0 < k < 13 and k not in (6, 7)); X, Y = p[0] + o[0] * m, p[1] + o[1] * m; row.append((X, Y, C.surf(X, Y) + (-6 if end else y * h + (1.1 * f2(s - k * 17) if .1 < y < .85 else 0))))
        P.append(row)
    A = np.array(P); e1 = np.gradient(A, axis=0); e2 = np.gradient(A, axis=1); N = np.cross(e1, e2); N *= np.where(N[..., 2:] < 0, -1, 1); N /= np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-9)
    B = WI.Bag(C, 'bank/' + key.replace('/', '_'), 'detail')
    def paint(i, j): share = min(1, max(0, (N[i, j, 2] - .45) * 1.5 + .35 * max(0, N[i, j, 0]) + .22 * f3(i * 16 + j * 9))); return (.95, float(WM.paint_for('g_dirt', share)) if on else 0.0, 0)
    B.grid('g_dirt', P, paint=paint, tint=lambda i, j: tuple(c * (.86 + .1 * f2(i * 21 + j * 11)) for c in WI.WHITE), smooth=80); B.write(); return True


def papers(C, tag, at, yaw, names, r0=14.4, z0=44.0):
    """notices pasted round a stone column (eight sides, r0 = to the middle of a side): yaw = where they look. Older sheets under the new one"""
    import ground_mesh as GM, notices as NO
    if not os.path.exists(NO.OUT + '/' + PAPER): return
    side = 2 * r0 * math.tan(math.pi / 8); r = C.rng('town/papers/' + tag)
    def wrap(s, up):
        k = round(s / side); x = s - k * side; a = math.radians(yaw) + k * math.pi / 4; e = r0 + up; return at[0] + math.cos(a) * e - math.sin(a) * x, at[1] + math.sin(a) * e + math.cos(a) * x
    for i, (name, s0, dz, torn) in enumerate(names):
        w, h = NO.CELL[name][2:]; u0, v0, u1, v1 = NO.uv(name); cut = sorted({0.0, w} | {c - s0 for c in [side * (k + .5) for k in range(-3, 3)] if 0 < c - s0 < w}); z = C.surf(*at) + z0 + dz; V, F, U = [], [], []
        for c in cut: x, y = wrap(s0 + c, .25 + .3 * i); low = h * torn * r.uniform(.5, 1.0) if torn else r.uniform(0, .4); V += [(x, y, z + low), (x, y, z + h)]; U += [(u0 + (u1 - u0) * c / w, v1 - (v1 - v0) * low / h), (u0 + (u1 - u0) * c / w, v0)]
        F = [[2 * k, 2 * k + 2, 2 * k + 3, 2 * k + 1] for k in range(len(cut) - 1)]; GM.write(C, V, F, [PAPER] * len(F), [[U[k] for k in f] for f in F], None, 'detail/papers/%s%d' % (tag, i), layer='deco')


SPOTS = {'drum': ((-1036, 92, 200), (1036, -92, 20)), 'crane': ((2215, -1774, 180),), 'pump': ((-2390, -730, 0), (2550, -170, 270))}          # x, y, yaw: free of ways, doors and tanks by town_marks.may_stand, both drums with 80 u of walk beside them


def details2(C):
    """the models of make_props.SECOND at their places"""
    if not ready(C) or 'crane' not in _J: return
    import town_cover as O, shapes as S
    d = C.d; near = dict(solid='0')          # no fades: a prop with one becomes an entity (DESIGN 13)
    def at(tag, x, y, yaw, z=None): return Slot(C, O.Fr((x, y), yaw, C.surf(x, y) if z is None else z), 'detail/' + tag)
    hall = next((o for o in d['canopies'] if o['id'] == 'rathaus'), None); cols = {o['id']: o for o in d['cover'] if o['id'].startswith('col')}
    if hall and len(cols) == 8:
        y = hall['yaw']; z = C.ground(*hall['at'][:2]) + hall['clear'] - 21
        for k, x in enumerate((-190, -64, 64, 190)): a, b = cols['col%d_-100' % x]['at'], cols['col%d_100' % x]['at']; at('hall/rod%d' % k, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, y + 90 + 180 * (k % 2), z).raw('hallrod', 0, 0, 0, **near)
        for k, o in enumerate(cols.values()): at('hall/foot%d' % k, *o['at'], o['yaw']).raw('colguard', 0, 0, 0, **near)
        papers(C, 'hall_a', cols['col-64_-100']['at'], y + 90, (('trains', -17, 3, .45), ('bread', -5, -2, .6), ('evacuate', -9, 0, 0))); papers(C, 'hall_b', cols['col64_100']['at'], y - 90, (('mill', -20, 12, .3), ('roster', 2, 1, .5), ('border', -13, -3, 0)))
    for f in d['flags']:
        n = dict(A='basehub', B='basemill', D='baserail', E='basecross').get(f['id']); q = f.get('pole') or f['at']; k = max(.55, min(1.0, (f.get('pole_h') or 525.0) / 525.0))          # C: its mast begins inside the clock turret, nobody sees the foot
        if n: at('flag/' + f['id'], *q[:2], dict(A=20, B=70, D=8, E=17)[f['id']], q[2] if len(q) > 2 else None).raw(n, 0, 0, 0, k, **near)
    for o in d['walls']:                                                              # broken edges of the border wall
        for g in o.get('gaps') or ():
            if not (o['id'].startswith('grenz') and g[2] == 170): continue
            ln = [q[:2] for q in o['line']]; s = S.arc(ln, g)[0]; west = g[0] < 0
            for e in (-1, 1): p = S.at_s(ln, s + e * g[2] / 2); q = S.at_s(ln, s); at('breach/%s%d' % ('w' if west else 'e', e), *p, math.degrees(math.atan2(q[1] - p[1], q[0] - p[0]))).raw(('rebar_w' if west else 'rebar_e') if e < 0 else 'rebar', 0, 0, 0, **near)
    for n, L in SPOTS.items():
        for k, (x, y, yaw) in enumerate(L):
            o = at('%s%d' % (n, k), x, y, yaw); o.raw(n, 0, 0, 0, **near); q, h = {'drum': ([(-9.5, -9.5), (9.5, 9.5)], 60), 'crane': ([(-8, -8), (8, 8)], 126), 'pump': ([(-14, -8), (23.5, 8)], 54)}[n]; b = S.ccw([o.f.at(s, t) for s, t in ((q[0][0], q[0][1]), (q[1][0], q[0][1]), (q[1][0], q[1][1]), (q[0][0], q[1][1]))])
            C.mesh(S.prism(b, o.f.z - 8, o.f.z + h, 'clip'), 'clip', 'detail/%s%d/0' % (n, k)); C.solid(b, o.f.z - 8, o.f.z + h, n, 'detail')
            if n == 'drum': o.raw('pail', 20, -6, 8, .8, 40, solid='0')

