"""crude_list.py: what on a finished mg_coldfront stands for an object and is made too coarsely: world mesh blocks (tank, bin, machine, crate, pipe, post) and crude props; how much of it one sees; what takes its place.

  python tools/crude_list.py scan  <map.vmap> --audit <folder of solid_audit.py> --vpk <mg_coldfront.vpk> [--record <pickle of gen_record.py>]    -> <out>/scan.json, <out>/shots.json (one camera for each of the worst)
  python tools/crude_list.py list  [--kits D:/work/warfare-cloud]           -> reports/crude_list.json: the scan with the replacement of every row. The cloud kits' names are read from their branches (git show), so run it again when they have pushed
  python tools/crude_list.py sheet --pictures <folder>                      -> reports/crude_sheet_N.jpg
Coarse = the mean of its four largest faces and the mean length of an edge. Seen = from the places the nav mesh knows within 1,500 u with nothing over eye height between: the share of the view it fills, summed.
AI-generated (Claude) for skink52."""
import argparse, collections, fnmatch, glob, json, math, os, pickle, re, subprocess, sys
sys.dont_write_bytecode = True; os.environ.setdefault('OMP_NUM_THREADS', '2')
HERE = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/'); ROOT = os.path.dirname(HERE); REPO = os.path.dirname(os.path.dirname(ROOT)); sys.path[:0] = [HERE, HERE + '/gen', REPO + '/create', REPO + '/tools']
import numpy as np
OUT = os.environ.get('CRUDE_OUT', 'F:/CS2Offload/coldfront_r2_20270101/solid/crude'); REP = 'D:/work/warfare4/reports'
# CS:GO's old props that CS2 still ships: few triangles, small pictures
OLD = re.compile(r'^models/(props_(c17|junk|urban|vehicles|interiors|wasteland|debris)/|props/(cs_office|cs_militia|cs_assault|de_nuke/[a-z_0-9]+\.vmdl|de_dust/[a-z_0-9]+\.vmdl|de_inferno/[a-z_0-9]+\.vmdl|de_vertigo/|de_cbble/[a-z_0-9]+\.vmdl))')
NOTOBJ = re.compile(r'houses/|front/|glass/|foliage|_g_|cf_b_|spruce|tree|player/|cf_tank|gunship|cf_aa|bikes|rider|wallart|_win_|_name_|cf_shop_b_|_ad_|hours|cf_f_(p_|bills|drift)|snow|rug|curtain|cloth|notices|weapons/|cf_flag|_lit_|papers|track_straight|concrete_fence_modular|cf_br_(heap|stump|wall|g_)|cf_rock|chainlink|radiator|painting|cf_in_')
SKIPMAT = re.compile(r'^(cf_w_|cf_notices|cf_d_|toolsblack)')


def layout(): return json.load(open(ROOT + '/data/layout_blockout.json', encoding='utf8'))


def scan(a):
    import navradar as NR, shapes as S
    from shapely.geometry import LineString, Polygon; from shapely.strtree import STRtree
    E, W = pickle.load(open(max(glob.glob(a.audit + '/scene_*.pkl'), key=os.path.getmtime), 'rb')); I = json.load(open(a.audit + '/phys/index.json')); d = layout(); rows = []; M = []
    for k, w in enumerate(W):
        m = [q.split('/')[-1][:-5] for q in w['mats']]
        if len(w['tri']) and not w['owner'] and not all(q.startswith('tools') for q in m): M.append((k, w['tri'].min((0, 1)), w['tri'].max((0, 1)), m, w['tri']))
    area = lambda t: np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1) / 2
    def row(id_, kind, what, t, at, yaw, size, **k):
        ar = np.sort(area(t))[::-1]; ar = ar[ar > .5]
        if len(ar): rows.append(dict(id=id_, kind=kind, what=what, at=[round(float(v), 1) for v in at], yaw=round(float(yaw or 0) % 360, 1), size=[round(float(v)) for v in size], triangles=int(len(ar)), largest=round(float(ar[:4].mean())), edge=round(float(math.sqrt(ar.sum() / len(ar))), 1), **k))
    used = set()
    for o in d['cover'] + d['props'] + [dict(l, size=l.get('size') or [2 * l.get('r', 40)] * 2, kind=l.get('name')) for l in d['landmarks'] if 'at' in l and abs(l['at'][0]) < 5000 and l['id'] not in ('white_mountain', 'radome')]:
        (x0, y0), (L, B), y = o['at'], o['size'], math.radians(o.get('yaw') or 0); c, s = math.cos(y), math.sin(y); T, ms = [], collections.Counter()
        for k, lo, hi, m, t in M:
            x, v = (lo[0] + hi[0]) / 2 - x0, (lo[1] + hi[1]) / 2 - y0
            if abs(x * c + v * s) < L / 2 + 10 and abs(-x * s + v * c) < B / 2 + 10 and max(hi[:2] - lo[:2]) < 1.35 * max(L, B) + 30 and hi[2] - lo[2] < o['h'] * 2 + 120 and k not in used:
                f = np.array([not SKIPMAT.match(m[i]) or m[i].startswith('cf_w_m_') for i in W[k]['fm']])
                if f.any(): T.append(t[f]); used.add(k); ms.update(m)
        if T: T = np.concatenate(T); row(o['id'], o.get('kind') or o['id'], 'mesh', T, (x0, y0, float(T[:, :, 2].min())), o.get('yaw'), (L, B, float(np.ptp(T[:, :, 2]))), materials=[q for q in ms if not SKIPMAT.match(q) or q.startswith('cf_w_m_')][:6], list='cover')
    if a.record and os.path.exists(a.record):                          # everything else with a name of its own
        R = pickle.load(open(a.record, 'rb'))['rec']; G = collections.defaultdict(list); known = {r['id'] for r in rows}
        for r in R:
            if r['t'] != 'node' or all('tools' in m for m in r['mats']) or r.get('phys') == 'none' and not re.search('rail|mill|mast', r['key']): continue
            p = re.sub(r'#\d+$', '', r['key']).split('/')
            if p[0] in ('ground', 'town', 'wall', 'cover', 'vista', 'edge', 'vault', 'cellar', 'lobby', 'store', 'bridge', 'break', 'lmres', 'visblock', 'front', 'sky', 'kerb', 'plant', 'litter', 'green') or len(p) < 2: continue
            G[p[0] + '/' + p[1]].append(r)
        for k, L in G.items():
            if k.split('/')[1] in known: continue
            T = np.concatenate([r['v'][[[f[0], f[i], f[i + 1]] for f in r['f'] for i in range(1, len(f) - 1)]] for r in L]); lo, hi = T.min((0, 1)), T.max((0, 1))
            if max(hi[:2] - lo[:2]) < 900: row(k, k.split('/')[0] + ' ' + k.split('/')[1], 'mesh', T, (*((lo + hi) / 2)[:2], lo[2]), 0, hi - lo, materials=sorted({m.split('/')[-1][:-5] for r in L for m in r['mats']})[:6], list='record', made_by=L[0]['who'][:2])
    C = {c['id']: c for c in d['cover']}
    for q, o, an, sc in E:
        m = (q.get('model') or '').lower()
        if not m or NOTOBJ.search(m) or o[2] < -400 or not S.inside(o[0], o[1], d['boundary']) or 'error' in I.get(m, {'error': 1}) or not I[m]['tris']: continue
        if m not in scan.T: scan.T[m] = np.array(json.load(open('%s/phys/%s' % (a.audit, I[m]['file'])))['T'], float).reshape(-1, 3, 3)
        k = float(max(sc)); s = [(h - l) * k for l, h in zip(I[m]['lo'], I[m]['hi'])]
        if max(s) < 30: continue
        row(next((c for c in C if math.dist(C[c]['at'], o[:2]) < max(C[c]['size']) / 2), ''), m.split('/')[-1][:-5], 'prop', scan.T[m] * k, o, an[1], s, model=m, scale=[round(float(v), 3) for v in sc], old=bool(OLD.match(m)), skin=q.get('skin'))
    # how much one sees of it
    N = np.array([np.asarray(c['corners'], float).mean(0) for c in NR.read_nav(NR.load(a.vpk)[1])['areas']]); N = N[np.random.default_rng(1).permutation(len(N))[:5000]]; box = json.load(open(a.world))['boxes']; B = []
    for b in box:
        h = b['z1'] - b['z0']; y = math.radians(b['yaw'])
        if b['tag'] in ('floor',) or h < 50: continue
        c, s, (L, V) = math.cos(y), math.sin(y), b['size']; B.append((Polygon([(b['at'][0] + c * u - s * v, b['at'][1] + s * u + c * v) for u, v in ((-L / 2, -V / 2), (L / 2, -V / 2), (L / 2, V / 2), (-L / 2, V / 2))]), b['z0'], b['z1']))
    tree = STRtree([b[0] for b in B])
    for r in rows:
        p = np.array(r['at'], float); wh = max(r['size'][:2]) * max(r['size'][2], 8); D = np.linalg.norm(N[:, :2] - p[:2], axis=1); k = np.nonzero((D < 1500) & (D > 40) & (np.abs(N[:, 2] - p[2]) < 260))[0][:260]; v = 0.0; cam = []
        for i in k:
            e = N[i] + (0, 0, 64); t = (p[0], p[1], p[2] + r['size'][2] * .6); l = LineString([e[:2], t[:2]]); free = True
            for j in tree.query(l):
                g, z0, z1 = B[j]
                if g.contains(l.interpolate(1, normalized=True)) or g.contains(l.interpolate(0)): continue
                x = l.intersection(g)
                if x.is_empty: continue
                u = l.project(x.centroid) / max(l.length, 1); z = e[2] + (t[2] - e[2]) * u
                if z0 < z < z1: free = False; break
            if free: v += min(1.0, wh / D[i] ** 2); cam.append((D[i], i))
        r['seen'] = round(v * len(D[(D < 1500) & (D > 40)]) / max(len(k), 1), 2); want = 1.15 * max(r['size']) + 60
        if cam: i = min(cam, key=lambda c: abs(c[0] - want))[1]; e = N[i] + (0, 0, 64); t = p + (0, 0, r['size'][2] * .5); r['eye'] = [round(float(x), 1) for x in e] + [round(-math.degrees(math.atan2(t[2] - e[2], math.dist(t[:2], e[:2]))), 1), round(math.degrees(math.atan2(t[1] - e[1], t[0] - e[0])), 1)]
        crude = max(0, math.log2(max(r['largest'], 1) / 160)) + max(0, (r['edge'] - 4) / 6) + (1.5 if r.get('old') else 0) + (1.0 if r['what'] == 'mesh' else 0); r['coarse'] = round(crude, 2); r['score'] = round(crude * math.sqrt(r['seen'] + .02), 2)
    rows.sort(key=lambda r: -r['score']); os.makedirs(OUT, exist_ok=True); json.dump(rows, open(OUT + '/scan.json', 'w'), indent=0); W_ = worst(rows); json.dump([dict(name='w%02d' % i, eye=r['eye'][:3], ang=r['eye'][3:]) for i, r in enumerate(W_) if 'eye' in r], open(OUT + '/shots.json', 'w'))
    print(len(rows), 'things'); [print('%5.2f %-22s %-28s %s n%d big %d edge %.0f seen %.1f x%d %s' % (r['score'], r['id'][:22], r['kind'][:28], r['what'], r['triangles'], r['largest'], r['edge'], r['seen'], r.get('times', 1), r['at'][:2])) for r in W_]


scan.T = {}


def worst(rows, n=72):
    """one row for each kind of thing that looks the same: the best seen one stands for all"""
    out = {}
    for r in rows:
        k = r.get('model') or re.sub(r'\d+', '#', r['kind'])
        if k in out: out[k]['times'] += 1; out[k]['also'].append(r['id'] or r['at'][:2])
        else: out[k] = dict(r, times=1, also=[])
    return sorted(out.values(), key=lambda r: -r['score'] * r['times'] ** .25)[:n]


# ---------------------------------------------------------------- what takes its place
# the kits of 23 December (main branch of warfare-cloud, built by their own build.py with today's layout): they stand on the layout's ids, same box, ready. place.json / placed.json gives the place
DEC = {'border': 'out/place.json', 'rail': 'placed.json', 'market': 'out/place.json'}
# by layout id or by words of the kind / model name; first match. now = (kit, part) of December or ('stock' | 'ours', model, [pieces in the thing's own frame: (along, across, up, turn, scale)]); later = (round-2 kit, words its name must hold, expected name)
ST = 'models/'
WITH = {'canopy/rathaus': (('market', 'hall_body'), ('market', 'hall_roof')), 'pit/2010,-1520': (('rail', 'cf_tt_bridge'),)}        # what goes in together with a December part
RULES = (
    (r'^canopy/rathaus|^col', ('market', 'hall_arcade'), ('houses', 'hall|rathaus|arcade', ''), 'The whole town hall: hall_arcade (the eight columns as arches), hall_body, hall_roof. They go in together; the generator leaves out canopy rathaus and cover col*'),
    (r'^canopy/E_canopy', ('border', 'e_canopy'), ('street', 'canopy', ''), 'steel roof with lamps over the crossing'), (r'^canopy/E_porch2', ('border', 'e_porch_hall'), None, ''), (r'^canopy/E_porch', ('border', 'e_porch_garage'), None, ''),
    (r'^canopy/B_hall', ('border', 'b_road_roof'), None, 'put a player clip over it'), (r'^canopy/B_loading', ('border', 'b_loading_roof'), None, 'flag B pole went through this roof in December: see the kit README, line 138'), (r'^canopy/B_drying', ('border', 'b_drying_roof'), None, 'leaves 101 u over the bridge deck, a tank is 105 u high: see the kit README, line 138'),
    (r'^canopy/D_ashpit', ('rail', 'cf_d_ashpit'), ('rail', 'ashpit', 'cf_d_ashpit'), ''), (r'^canopy/D_ash$', ('rail', 'cf_d_ash'), ('rail', 'd_ash$', 'cf_d_ash'), ''), (r'^canopy/D_hood', ('rail', 'cf_d_hood'), ('rail', 'hood', 'cf_d_hood'), ''), (r'^canopy/D_carriage', ('rail', 'cf_d_carriage'), ('rail', 'carriage', 'cf_d_carriage'), 'round 2 wants it 20 u higher (rail_plan.json)'),
    (r'^canopy/D_plat1', ('rail', 'cf_d_plat1'), ('rail', 'plat', 'cf_d_plat1'), ''), (r'^canopy/D_coal', ('rail', 'cf_d_coal'), ('rail', 'd_coal', 'cf_d_coal'), ''), (r'^pit/', ('rail', 'cf_tt_pit'), ('rail', 'tt_|turntable', 'cf_tt_pit'), 'with cf_tt_bridge at the same place, yaw 35 after the new track plan (25 today). Keep the pit steps of the generator'),
    (r'^canopy/C_stalls', ('market', 'sq_awning'), None, ''), (r'^canopy/(A_|depot|forge)', None, ('farm', 'cartshed|porch|shed_roof', ''), 'No kit makes it. Smaller mesh: posts 7 x 7 with chamfer and stone foot, braces, rafters every 30 u, battens, tiles as the house kit lays them (town_parts.Kit has the joinery); no face over 64 u'),
    (r'^canopy/net', None, None, 'Camouflage net on poles: the cloth may stay a sheet; poles 3 u round with guy ropes, edge in waves of 24 u, leaves as in cf_out nets'),
    (r'D_watertower', ('rail', 'cf_water_tower'), ('rail', 'water_tower', 'cf_water_tower'), 'shell = world mesh, model = its trim'), (r'E_tower', ('border', 'e_tower'), ('street', 'watchtower', ''), 'watchtower of the border troops'), (r'mill_chimney', ('border', 'b_chimney'), None, ''), (r'pump_chimney', None, None, 'The kit chimney b_chimney begins at 372 u over the ground (it stands on a roof): not for this one. Smaller mesh: 16 sides, iron bands, cap'),
    (r'potash_mill', None, None, 'Outside the play line, behind the wall at 3400 u: windows, pipes and a conveyor as one far model of 3,000 triangles; last in the order'),
    (r'train_railcar_passenger', ('rail', 'cf_coach_1'), ('rail', 'coach', 'cf_coach_1'), 'second coach: cf_coach_2. Takes out cf_rail_coach and the stock doors and bogies too. Lead the rails under it as the kit README says'), (r'train_car_d', ('rail', 'cf_wagon_covered'), ('rail', 'wagon_covered', 'cf_wagon_covered'), 'takes out train_car_d_details'), (r'train_car_a', ('rail', 'cf_wagon_open'), ('rail', 'wagon_open', 'cf_wagon_open'), 'or cf_wagon_tank'),
    (r'shunter', ('rail', 'cf_loco'), ('rail', 'koef|loco', 'cf_loco'), 'the works engine on the turntable'), (r'hopper', ('rail', 'cf_wagon_hopper'), ('rail', 'hopper', 'cf_wagon_hopper'), 'The stock hopper (19,606 triangles) is good: change it only together with the other wagons'),
    (r'\bc20$|search counter', ('border', 'e_counter'), None, 'suitcase on it, drawers behind'), (r'\bc8$|war memorial', ('market', 'sq_memorial'), None, ''), (r'\bc2$', ('market', 'van'), None, 'the overturned removal van as one model: takes out van and cf_out_snow_van'), (r'\b(c18|c120)$', ('border', 'e_van'), None, 'takes out van and cf_out_snow_van'),
    (r'\bc9$', ('market', 'sq_flowercart'), ('farm', 'cart', ''), ''), (r'\bc34$', ('border', 'b_cart'), ('farm', 'cart', ''), 'flour cart'), (r'^c\d+ wagon|cf\d+ wagon|^wagon| wagon$', ('market', 'sq_handcart'), ('farm', 'cart', 'cf_farm_cart'), 'hand cart; for the broken ones (cf5, cf23, cf29) tilt roll 14 and one wheel beside it'),
    (r'coal heap', ('market', 'sq_coal'), ('rail', 'coal_(heap|pile|sacks)', ''), 'coal sacks and loose coal; 75 x 132: scale 1.1'), (r'ash heap', ('rail', 'cf_rail_ash_heap'), ('rail', 'ash_heap', 'cf_rail_ash_heap'), ''), (r'ballast heap', ('rail', 'cf_rail_ash_heap'), ('rail', 'heap', ''), 'rendercolor 150 146 138'), (r'spoil heap', None, ('bridge', 'rubble|heap', ''), 'Smaller mesh: a heap of 24 u cells with noise and clods, its foot run out over 40 u into the ground with blend paint; three cf_out_rock at scale .3 on it'),
    (r'buffer stop', ('rail', 'cf_rail_buffer_stop'), None, 'round 2 takes it away with its own placement (rail/depot/place.py): two skips on the rails stand at 1949 -1772 (rail_plan.json, moved c38). This is the place skink52 showed in [14]'), (r'wheel sets', ('rail', 'cf_rail_wheel_sets'), ('rail', 'wheel_sets|elevator', 'cf_rail_wheel_sets'), 'c36 becomes the foot of the bucket elevator in round 2'),
    (r'crossing hut', ('rail', 'cf_rail_crossing_hut'), ('rail', 'crossing_hut', 'cf_rail_crossing_hut'), 'round 2 moves it: see rail_plan.json, moved c226'), (r'relay box', ('rail', 'cf_rail_relay_box'), ('rail', 'relay', 'cf_rail_relay_box'), 'round 2 moves it: see rail_plan.json, moved c228'),
    (r'dung heap', None, ('farm', 'muckheap', 'cf_farm_muckheap'), 'until then: the heap in cells of 24 u with straw sheets'), (r'trough', None, ('farm', 'trough', 'cf_farm_trough'), ''), (r'beet clamp', None, ('farm', 'clamp', 'cf_farm_clamp'), ''),
    (r'mill stones', ('border', 'b_millstones'), None, 'two stones on a wooden cradle'), (r'well head|\bwell$', ('stock', ST + 'props/de_inferno/hr_i/well/well_base.vmdl', [(0, 0, 0, 0, (.50, .50, 1.15))], ST + 'props/de_inferno/hr_i/well/well_wood.vmdl', [(0, 0, 8, 0, (.50, .44, .80))]), ('farm', 'well|pump', ''), 'stone ring and the wooden frame with the winch; the clip stays'),
    (r'barge', ('stock', ST + 'props/de_venice/venice_boat_2/venice_boat_2.vmdl', [(0, 0, -14, 90, .70)]), ('bridge', 'barge|punt|boat', ''), 'roll 12, half under water'), (r'punt', ('stock', ST + 'props/de_venice/venice_boat_2/venice_boat_2.vmdl', [(0, 0, 0, 90, .66)]), ('bridge', 'punt|boat', ''), ''), (r'boat rack', ('stock', ST + 'props/de_venice/venice_boat_2/venice_boat_2.vmdl', [(0, -6, 62, 90, .80)]), None, 'keel up (roll 180) on trestles of 4 u timber; second boat under it at up 30, scale .74'),
    (r'notice board', ('ours', ST + 'coldfront/shops/cf_shop_townboard.vmdl', [(0, 0, 0, 90, 1.0)]), ('street', 'notice|board', 'cf_st_noticeboard'), 'our town board has frame, roof and papers (936 triangles)'), (r'slogan board', None, ('street', 'slogan|hoarding|billboard|board', ''), 'Smaller mesh: boards 9 u wide with gaps, frame of 4 x 6 timber, two braces to the ground, lettering as a picture of its own; snow on the top edge'),
    (r'waiting shelter', ('ours', ST + 'coldfront/yard/cf_yard_shelter.vmdl', [(0, 0, 0, 0, .93)]), ('street', 'shelter|busstop|bus_stop', 'cf_st_busstop'), 'for the concrete ones (c200, c207) rather the round-2 one'),
    (r'coal bunker', ('border', 'e_coal'), ('rail', 'bunker', 'cf_rail_coal_bunker'), ''), (r'observation bunker', ('border', 's_bunker'), None, 'piece s_bunker of the border kit'), (r'grave chapel', None, ('houses', 'chapel|shrine', ''), 'Smaller mesh: the walls as the house kit builds them (quoins, door with frame, slate roof with verge), no face over 64 u'),
    (r'dog kennels', ('ours', ST + 'coldfront/yard/cf_yard_kennel.vmdl', [(-155 + 62 * k, 18, 0, 0, 1.0) for k in range(6)], ST + 'props/de_nuke/hr_nuke/chainlink_fence_001/chainlink_fence_001_128.vmdl', [(-128, -42, 0, 90, (1, 1, .8)), (0, -42, 0, 90, (1, 1, .8)), (128, -42, 0, 90, (1, 1, .8))]), None, 'six kennels behind mesh; keep the tin roof, its sheet in waves of 8 u'),
    (r'tin roof', None, None, 'Smaller mesh: corrugated sheet (waves of 8 u, 1 u thick), posts 6 u round, rails; roof of cf_yard_shelter is the pattern'), (r'garden hut, burnt', None, ('houses', 'hut|shed|burnt', ''), 'Smaller mesh: charred boards 8 u wide and 1.2 thick, single ones missing or leaning, frame 4 x 4, the tin sheet bent on the floor; or cf_yard_hut with the burnt tint for two of the four'),
    (r'concrete rubble', ('stock', ST + 'props/de_aztec/hr_aztec/aztec_walls/aztec_wall_stone_01_rubble_low_128.vmdl', [(-67, -24, -4, 90, (.72, 1.05, 1.2))]), ('bridge', 'rubble', ''), 'with two cf_out_rebar'), (r'mill race', None, ('bridge', 'quay|bank|race', ''), 'belongs to the bank pieces of the bridge job'), (r'mill landing', None, ('bridge', 'landing|plank', ''), ''),
    (r'^lamp/lamp_E$', ('border', 'e_siren'), ('street', 'siren_mast_210', 'cf_st_siren_mast_210'), 'siren mast, lamp 210 over the ground. The red and amber lights keep their place'), (r'^lamp/lamp_[A-D]$', None, ('street', 'siren_mast_118', 'cf_st_siren_mast_118'), 'loudspeaker mast, lamp 118 over the ground. The red and amber lights keep their place'),
    (r'^lamp/cf_aa', None, ('street', 'nest_lamp', 'cf_st_nest_lamp'), 'warning lamp of the anti-aircraft nests'), (r'^lamp/', None, None, 'Only foot, cage and cap on top of a tower: no kit makes it. Small in the view'), (r'^post/', None, ('street', 'post|sign', ''), ''),
    (r'file_cabinet1_group', ('stock', ST + 'generic/file_cabinet_01/file_cabinet_01.vmdl', [(0, -21, 0, 0, 1), (0, 0, 0, 0, 1), (0, 21, 0, 0, 1)]), ('interiors', 'filing', 'cf_int_filing_two'), 'three single ones side by side'), (r'file_cabinet', ('stock', ST + 'generic/file_cabinet_01/file_cabinet_01.vmdl', [(0, 0, 0, 0, 1)]), ('interiors', 'filing', 'cf_int_filing'), ''),
    (r'bookshelf', ('stock', ST + 'props/de_inferno/hr_i/book_shelf_a/book_shelf_a.vmdl', [(0, 0, 0, 0, .93)]), ('interiors', 'bookshelf|shelf_binders', 'cf_int_shelf_binders'), ''), (r'dresser_short', ('stock', ST + 'de_inferno/generic/wood_dresser_01.vmdl', [(0, 0, 0, 90, 1)]), ('interiors', 'sideboard|chest_drawers', 'cf_int_sideboard'), ''), (r'lockers001a|lockers_long', ('stock', ST + 'props/de_nuke/hr_nuke/nuke_locker/nuke_lockers_row.vmdl', [(0, 0, 0, 0, (.8, .75, .78))]), ('interiors', 'locker', 'cf_int_lockers'), ''),
    (r'shelves_metal|winebar_shelve', ('stock', ST + 'generic/interior_shelving/interior_shelving_001_b.vmdl', [(0, 0, 0, 90, 1)]), ('interiors', 'shelf_(cellar|tins|shop)', 'cf_int_shelf_tins'), ''), (r'furniturestove', None, ('interiors', 'stove', 'cf_int_stove_enamel'), ''), (r'wine_barrel', ('stock', ST + 'props/de_inferno/hr_i/barrel_b/barrel_b.vmdl', [(0, 0, 0, 0, 1)]), None, ''), (r'dust_rusty_barrel', ('stock', ST + 'props/de_dust/hr_dust/dust_rusty_barrel_hr/dust_rusty_barrel_hr.vmdl', [(0, 0, 0, 0, 1)]), None, 'same size, new picture'),
    (r'hatchback', ('border', 'e_car_a'), None, 'The stock car (6,123 triangles, right years) is better than the kit car: keep it'), (r'electrical_box', None, ('street', 'transformer|switch', ''), 'fine from 100 u; one box of the street kit instead of the two halves'), (r'pallet_stack01', ('stock', ST + 'props/de_dust/hr_dust/dust_wood_pallet/dust_wood_pallet_stack_01.vmdl', [(0, 0, 0, 90, .92), (0, 0, 23, 93, .92), (0, 0, 46, 88, .92)]), None, 'same boards, new picture'),
    (r'garbage_container', None, ('street', 'grit|bin_salt|box', 'cf_st_grit_box'), 'grit box'), (r'front_loader', None, None, 'Good enough: stock wheel loader'),
    (r'concrete_fence_160', ('border', 'e_slalom_*'), None, 'each slalom wall has its own part, two thirds wall mesh'), (r'truck_large|bus_01|cable_drum|crate_wooden|milk', None, None, 'Good enough: new CS2 model'), (r'tower crane', None, None, 'Seen from afar. Mesh of angle bars 5 u instead of boxes, hook block and cable'), (r'aerial mast|tithe|ridge turret', None, None, 'small in the view, last in the order'), (r'sleeper stack on the bank', None, ('rail', 'sleeper', 'cf_rail_sleepers'), ''), (r'river boulders|wayside', None, None, 'foot of the prop: fine'),
)
KEEP = re.compile(r'hopper|front_loader|hatchback|truck_large|bus_01|cable_drum|crate_wooden|farm trailer, load|burnt-out tank|wheel loader|river boulders|wayside|electrical_box|aerial mast|ridge turret|oil drums|sandbags$')


# our own small things that the scan does not weigh (snow, bikes, posts): (old models, kit, words the new names must hold in this order of use, note). Same axes in both: x along, front to -y, foot at the origin
YARD = 'models/coldfront/yard/cf_yard_%s.vmdl'; BRK = 'models/coldfront/breaks/cf_br_yard_%s.vmdl'
MORE = (
    (('snowman',), 'street', ('snowman_a$', 'snowman_b$', 'snowman_c$'), '[17] three kinds by turns, solid, break with their own pieces'), (('bench',), 'street', ('st_bench$', 'bench_cheek$'), ''), (('bin',), 'street', ('bin_basket$', 'bin_concrete$', 'bin_tipped$'), ''),
    (('bins',), 'street', ('dustbins?(_row|_group|_three|_set|_a)?$', 'bins?_(row|group|house)'), 'row of dustbins'), (('bike_a',), 'street', ('bike_a$',), ''), (('bike_b',), 'street', ('bike_b$',), ''), (('bike_down',), 'street', ('bike_down$',), ''), (('bikestand',), 'street', ('bike_stand$',), 'the bicycles in it stay things of their own'),
    (('sledge',), 'street', ('st_sledge$', 'sledge_child$', 'sledge_plastic$'), ''), (('sledge_up',), 'street', ('sledge_up$',), ''), (('heap_a',), 'street', ('heap_shovel$',), ''), (('heap_b',), 'street', ('heap_(small|door|low|b)$',), ''), (('shelter',), 'street', ('(bus_)?shelter$', 'busstop$'), ''), (('stop',), 'street', ('bus_?stop(_sign|_post)?$', 'stop_(sign|post)$'), ''),
    (('playsign',), 'street', ('sign_play', 'sign_danger_children$'), ''), (('fence',), 'street', ('fence_jaeger(_96)?$', 'fence_picket(_96)?$'), ''), (('gate',), 'street', ('fence_\\w*gate$',), ''), *(((w,), 'street', (w + '$',), 'arrow post, same place names') for w in ('way_e', 'way_w', 'way_n', 'way_s', 'way_c')),
    (('models/coldfront/out/cf_out_pump.vmdl',), 'street', ('st_pump$',), 'village pump'))


def kits(repo):
    """{kit: {name: {model, size, tris}}} of round 2 as pushed, and the farm's plan {cover id: (model, yaw in the map or None)}"""
    subprocess.run(['git', 'fetch', '-q', '--all'], cwd=repo); out = {}; plan = {}
    def show(b, p): r = subprocess.run(['git', 'show', 'origin/cloud/cf2-%s:projects/coldfront-cs2/%s' % (b, p)], cwd=repo, capture_output=True); return r.stdout.decode('utf8', 'replace') if r.returncode == 0 else None
    for b in ('farm', 'street', 'rail', 'interiors', 'bridge', 'houses'):
        t = show(b, 'models/%s/parts.json' % b); j = json.loads(t) if t else {}; m = j.get('models') or j.get('parts') or j; m = m if isinstance(m, dict) else {v.get('name'): v for v in m if isinstance(v, dict)}
        out[b] = {k: dict(model=v.get('model') or 'models/coldfront/%s/%s.vmdl' % (b, k), size=v.get('size') if isinstance(v.get('size'), list) else None, tris=(v.get('tris') or [0])[0] if isinstance(v.get('tris'), list) else v.get('tris')) for k, v in m.items() if k and isinstance(v, dict) and k.startswith(('cf_', 'e_', 'b_', 's_')) and not v.get('gib')}
    t = show('farm', 'models/farm/farm_plan.json'); j = json.loads(t) if t else {}
    for q in j.get('yard', []) + j.get('elsewhere', []):
        for c in q['cover'] if isinstance(q.get('cover'), list) else [q.get('cover')]:
            if c: plan.setdefault(c, (q['model'], q.get('yaw'), q.get('at')))
    return out, plan


PATHS = {'interiors': 'int'}


def path_of(K, kit, name): return K.get(kit, {}).get(name, {}).get('model') or 'models/coldfront/%s/%s.vmdl' % (PATHS.get(kit, kit), name)


def take(r):
    """what tools/gen/swap2.py takes out of the map for a row: keys = names of nodes in the generator, with all that hangs under them (player clips stay); model = this prop at this place"""
    i = r['id']
    if i == 'canopy/rathaus': return dict(keys=[i, 'cover/col*'])
    if i.startswith('pit/'): return dict(keys=[i + q for q in ('/coping', '/ringrail', '/bridge', '/rail-1', '/rail1')])
    if r['kind'].startswith('concrete_fence_160'): return dict(model=r['model'], near=r['at'], whole=True)
    if r['what'] == 'prop': return dict(model=r['model'], near=r['at'], **({'whole': True} if re.search(r'/van\.|wagon|train_|shunter|hopper|hatchback', r['model']) else {}))          # whole: with everything else of that car
    return dict(keys=[i if '/' in i else ('cover/' if re.match(r'(c|cf|v|col)-?\d', i) else 'landmarks/') + i])


def listed(a):
    rows = json.load(open(OUT + '/scan.json')); K, farm = kits(a.kits); dec = a.dec + '/projects/coldfront-cs2/models'; P = {}; L = layout(); C = {c['id']: c for k in ('cover', 'canopies', 'railcars') for c in L[k]}
    for k, f in DEC.items():
        p = '%s/%s/%s' % (dec, k, f)
        if os.path.exists(p): j = json.load(open(p)); P[k] = j['places'] if isinstance(j, dict) else j
    def december(kit, part, r):
        q = [p for p in P.get(kit, ()) if fnmatch.fnmatch(p['part'], part)]; i = r['id'].split('/')[-1]; own = [p for p in q if (p.get('item') or p.get('id')) == i] or sorted(q, key=lambda p: math.dist(p['pos'][:2], r['at'][:2]))
        p = own[0] if own and math.dist(own[0]['pos'][:2], r['at'][:2]) < 320 else None; at, yaw = (p['pos'], p['yaw']) if p else (r['at'], r['yaw'])
        if p: part = p['part']
        return [dict(model='models/coldfront/%s/%s.vmdl' % (kit, part), at=[round(float(v), 1) for v in at], yaw=round(float(yaw), 1), scale=p['scale'] if p else 1.0)], 'kit of 23 December: %s' % kit + ('' if p else ' (made for another place: taken to this one)')
    def stock(s, r):
        y = math.radians(r['yaw']); c, n = math.cos(y), math.sin(y); o = []
        for m, pieces in zip(s[1::2], s[2::2]): o += [dict(model=m, at=[round(r['at'][0] + u * c - v * n, 1), round(r['at'][1] + u * n + v * c, 1), round(r['at'][2] + w, 1)], yaw=round((r['yaw'] + t) % 360, 1), scale=k) for u, v, w, t, k in pieces]
        return o, 'our own model' if s[0] == 'ours' else 'stock CS2 model'
    W = worst(rows, 10 ** 6); rank = {}
    for i, g in enumerate(W): rank[g.get('model') or re.sub(r'\d+', '#', g['kind'])] = i + 1
    done = []
    for r in rows:
        if r['score'] < 3: continue
        words = '%s %s' % (r['id'], r['kind']); u = next((q for q in RULES if re.search(q[0], r['id']) or re.search(q[0], words) or re.search(q[0], r['kind'])), None); e = dict({k: v for k, v in r.items() if k not in ('eye', 'made_by', 'list', 'coarse')}, group=rank[r.get('model') or re.sub(r'\d+', '#', r['kind'])]); c = C.get(r['id'].split('/')[-1])
        if c: e['box'] = dict(at=c.get('at'), size=c.get('size'), yaw=c.get('yaw'), h=c.get('h'), note='the layout keeps this box: clip and C.solid stay')
        if u:
            now, later, note = u[1:]
            if now: e['replace'], e['from'] = december(*now, r) if now[0] in DEC else stock(now, r)
            if now and now[0] in DEC: e['drawn'] = 'another place' not in e['from']          # drawn for this very place: its height counts; else it stands on the ground here
            for more in WITH.get(r['id'], ()): e['replace'] += december(*more, r)[0]
            if later:
                hit = sorted(k for k in K.get(later[0], {}) if re.search(later[1], k)); q = farm.get(r['id']) if later[0] == 'farm' else None; name = (q[0] if q else None) or (later[2] if later[2] in hit else None) or (hit[0] if hit else later[2])
                e['round2'] = dict(kit='cf2-' + later[0], model=path_of(K, later[0], name) if name else 'not named yet', pushed=bool(name) and name in K.get(later[0], {}), others=[k for k in hit if k != name][:6], scale=1.0)
                if later[0] == 'interiors': e['round2'].update(anchor='back', turn=-90)          # the old cabinets look along +x with the origin in the middle or at a corner; the new ones stand with the middle of their back edge on y = 0 and look along +y
            e['note'] = note
        else: e['note'] = 'no rule: look at it'
        e['take'] = take(e); e['do'] = 'keep' if KEEP.search(words) else 'with canopy/rathaus' if r['id'].startswith('col') else 'replace' if 'replace' in e or e.get('round2', {}).get('pushed') else 'wait for round 2' if 'round2' in e else 'smaller mesh'; done.append(e)
    g = max([e['group'] for e in done] + [0]); have = {e['id'] for e in done}
    for old, kit, words, note in MORE:
        g += 1; names = [next((k for k in sorted(K.get(kit, {})) if re.search(w, k)), None) for w in words]; names = [q for q in names if q]; old_ = [q for o in old for q in ((o,) if o.startswith('models/') else (YARD % o, BRK % o))]
        done.append(dict(id='', kind=old_[0].split('/')[-1][:-5], what='prop', group=g, score=0, take=dict(models=old_), round2=dict(kit='cf2-' + kit, model=path_of(K, kit, names[0]) if names else 'not named yet', models=[path_of(K, kit, q) for q in names], words=list(words), pushed=bool(names), scale=1.0), note=note, do='replace' if names else 'wait for round 2'))
    for i, (m, yaw, at) in sorted(farm.items()):
        c = C.get(i)
        if i in have or not c: continue
        g += 1; done.append(dict(id=i, kind=c.get('kind') or i, what='cover', group=g, score=0, at=c['at'], yaw=c.get('yaw'), size=[*c['size'], c['h']], take=dict(keys=['cover/' + i]), box=dict(at=c['at'], size=c['size'], yaw=c.get('yaw'), h=c['h']), round2=dict(kit='cf2-farm', model=path_of(K, 'farm', m), pushed=m in K['farm'], scale=1.0, **({'yaw': yaw} if yaw is not None else {})), note='from models/farm/farm_plan.json', do='replace' if m in K['farm'] else 'wait for round 2'))
    k = 'cf_st_nest_lamp'; done.append(dict(id='lamp/cf_aa', kind='warning lamps of the anti-aircraft nests', what='mesh', group=g + 1, score=0, take=dict(keys=['lamp/cf_aa_*']), round2=dict(kit='cf2-street', model=path_of(K, 'street', k), pushed=k in K['street'], scale=1.0, anchor='nest'), note='the red light keeps its place', do='replace' if k in K['street'] else 'wait for round 2'))
    done.sort(key=lambda e: (e['group'], -e['score'])); os.makedirs(REP, exist_ok=True)
    json.dump(dict(about='mg_coldfront: what stands for an object and is made too coarsely (v23, 1 Jan 2027). Made by tools/crude_list.py: run `list` again when the cloud kits have pushed. group = place in the order of the worst; replace = put this now (every prop with model, place, yaw, scale); round2 = the piece of the cloud kit that should win in the end (pushed: its name is in parts.json already); do = replace | wait for round 2 | smaller mesh | keep. Units; at z is the ground.',
        kits=dict(december='D:/work/warfare-cloud main, projects/coldfront-cs2/models/{border,rail,market}; built with the layout of today in %s' % dec, round2={k: len(v) for k, v in K.items()}), rows=done), open(REP + '/crude_list.json', 'w', encoding='utf8'), indent=1, ensure_ascii=False)
    n = collections.Counter(e['do'] for e in done); print(len(done), 'rows in', len({e['group'] for e in done}), 'groups:', dict(n)); print('without a rule:', sorted({e['kind'] for e in done if e['note'].startswith('no rule')}))


def sheet(a):
    """contact sheet of the worst: picture from CS2, rank, name, what takes its place"""
    from PIL import Image, ImageDraw, ImageFont
    L = json.load(open(REP + '/crude_list.json', encoding='utf8'))['rows']; W = worst(json.load(open(OUT + '/scan.json'))); first = {}; [first.setdefault(e['group'], e) for e in L]; F = lambda s: ImageFont.truetype('C:/Windows/Fonts/bahnschrift.ttf', s); w, h, t = 620, 349, 92; n = 0; page = []
    for i, r in enumerate(W):
        p = next(iter(glob.glob('%s/w%02d.*' % (a.pictures, i))), None); e = first.get(i + 1)
        if not p or not e or e['do'] == 'keep': continue
        c = Image.new('RGB', (w, h + t), (24, 26, 30)); c.paste(Image.open(p).convert('RGB').resize((w, h), Image.LANCZOS)); g = ImageDraw.Draw(c); n += 1; g.rectangle((0, 0, 62, 42), fill=(24, 26, 30)); g.text((31, 21), str(n), font=F(28), fill=(255, 214, 90), anchor='mm')
        g.text((8, h + 4), '%s  %s  (%d %d)  %d tris, largest face %d u2%s' % (r['id'], r['kind'][:30], *r['at'][:2], r['triangles'], r['largest'], ', %d of them' % r['times'] if r['times'] > 1 else ''), font=F(17), fill=(236, 236, 232)); m = lambda q: q['model'].split('/')[-1][:-5]
        g.text((8, h + 28), 'now: ' + (', '.join(sorted({m(q) for q in e['replace']})) + '  (' + e['from'][:44] + ')' if 'replace' in e else e['note'][:78]), font=F(17), fill=(150, 214, 150) if 'replace' in e else (240, 180, 120)); g.text((8, h + 52), 'round 2: %s, %s%s' % (e['round2']['kit'], e['round2']['model'].split('/')[-1].replace('.vmdl', ''), '' if e['round2']['pushed'] else ' (not pushed yet)') if 'round2' in e else '', font=F(17), fill=(150, 190, 240)); page.append(c)
        if n == 60: break
    for k in range(0, len(page), 20):
        S_ = Image.new('RGB', (w * 4 + 15, (h + t + 5) * -(-len(page[k:k + 20]) // 4)), (8, 9, 10)); [S_.paste(c, (j % 4 * (w + 5), j // 4 * (h + t + 5))) for j, c in enumerate(page[k:k + 20])]; S_.save('%s/crude_sheet_%d.jpg' % (REP, k // 20 + 1), quality=86)
    print(len(page), 'pictures')


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('do', choices=('scan', 'list', 'sheet')); p.add_argument('vmap', nargs='?'); p.add_argument('--audit', default='F:/CS2Offload/coldfront_r2_20270101/solid/audit'); p.add_argument('--vpk', default='C:/source1/links/game_addons/mg_coldfront/maps/mg_coldfront.vpk')
    p.add_argument('--world', default='F:/CS2Offload/coldfront_work_20261228/full20/world.json'); p.add_argument('--record', default=''); p.add_argument('--kits', default='D:/work/warfare-cloud'); p.add_argument('--pictures'); p.add_argument('--dec', default='F:/CS2Offload/coldfront_r2_20270101/solid/deckits'); a = p.parse_args(); dict(scan=scan, list=listed, sheet=sheet)[a.do](a)


if __name__ == '__main__': main()
