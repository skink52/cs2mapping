"""mg_monsoon world checks on the generated vmap.

usage: check_world.py <map.vmap> [--plot out.png [x0,y0,x1,y1]] [--budget] [--feet] [--no-open] [--no-support] [--no-place]

1 every name in docs/CONTRACT.md is present with the right class and count
2k world-mesh feet (overhaul 5 Q1): every karst tower's open bottom edge at least 16 u under the terrain mesh, no terrain hole rim
  outside a tower's wall (`--feet` runs only this check)
2 no prop origin more than 8 u below or 6 u above a surface under it (terrain, a platform top, the bridge deck, a tunnel floor,
  a karst crown), except the props mv_places listed as deliberately off the ground (out/world_sites.json "exceptions")
3 placer overlap audit of the solid props -> out/overlaps.json (top model pairs printed)
4 spawn / seat points: 80 u of clear headroom, standing on a surface, not inside a prop footprint
4b briefing rooms (overhaul 6 W7, tools/mv_lobby.py check -> out/lobby_check.json): one sealed room a side, every info_player_* in
  its side's room, no T spawn in sight of a CT spawn (every pair, 4 x 4 heights), spawn hulls clear, the separator block present
5 every flag reachable in principle: slope along the straight line from the nearest road stays under 40 degrees
6 counts per class
7 every entity model exists: models/mv, models/vehicles, models/player as a .vmdl under out/addon; stock models as <path>_c in
  out/vpk_index/cs2_index.pkl; 7b every prop_dynamic of ours names a .vmdl whose model_archetype is "" or animated_model (a
  static_prop_model on a prop_dynamic is deleted by the map compile)
10 render budget (overhaul 1, informational, never fails): prop_static triangles (LOD0; ours from the SMDs, stock from the game's
  pak01 through sky_meshes.mjs, cached in out/sky_cache), how many have LODs / fade / cast sun shadows / are unique geometry (baked or
  non-uniformly scaled: neither is instanced), triangles a player would draw at 7 eye points (5 flags, 2 bases: inside the fog end
  and each prop's fademaxdist) and the shadow casters within 4,000 u of them; always-on particle systems; func_water render pieces.
  Since 16 Dec (perf track) also LOD-aware: each instance counts the LOD it would draw at that distance (stock LOD chains through
  lod_stock.mjs, cached in out/sky_cache/*.lods.json). Overhaul 5 (18 Dec 2026): CS2 switches by screen size, so the switch distance
  is threshold x K x the instance's max scale, measured to the model's bounds centre; K = 14.4 u at 1920x1080 (main line), 19.2 at
  2560x1440, and 7.2 if CS2 uses half the screen height (the calibration walk decides); also with fade ignored. The LOD0 numbers stay for comparison with earlier passes.
  -> out/render_budget.json. `--budget` runs only this check.
11 open faces (overhaul 6 W1): no placed prop shows the open inside of a single-sided shell (its back faces) to an eye on the walkable
  area: tools/mv_open_edges.py placement() (GPU, moderngl; about 2 min) -> out/open_faces_placed.json. `--no-open` skips it.
12 floating parts (overhaul 6 W3, Playtest 7 "spire fences float where they don't fit"): every placed piece of stone ornament rests on
  something over at least 80 % of the side it rests on (its bottom; its back for the pieces hung on a face): tools/mv_support.py
  (samples on the model's own triangles, ray-tested against world meshes, terrain and the collision hulls of solid props; about 30 s)
  -> out/support_placed.json. `--no-support` skips it.
13-16 placement (overhaul 6 W4, Playtest 7 placement bugs; tools/mv_placecheck.py -> out/placecheck.json; `--no-place` skips them):
  13 no scatter instance's core in a stone world mesh; 14 every lion paired (mirrored) with 512 u of clear view; 15 no coplanar
  overlaps (z-fight) between faces facing the same way, nor faces hugging the terrain mesh; 16 no visible nodraw underside.
--plot draws a top-down picture (terrain shade, roads, prop footprints, spawns) of the whole map or a box, to look at.
Exit code 1 when a check fails.
"""
import os, sys, json, math, re
from collections import Counter
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cloud_data, dmx, vmapgen as G, placer; dmx.COMPACT = True       # big maps as packed arrays: a tenth of the memory
import layout as L
import mv_stock as S
import mv_models as M

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out')
# model pairs that touch by design (stacked rows, things standing on / inside another prop)
OK_PAIR = [('sandbag', 'sandbag'), ('truss_span', ''), ('psp_pad', ''), ('camo_net', ''), ('fdc_bunker', 'plot_table'), ('camp_hut', 'plot_table_t'),
           ('m3_tripod', 'sandbag'), ('dshk_mount', 'sandbag'), ('quad50_mount', 'sandbag'), ('zpu4_mount', 'sandbag'), ('rocket_crate', 'rocket_crate'), ('ammo_crate', 'ammo_crate'),
           ('roots', ''), ('bridge_pier', ''), ('m2_gun', ''), ('dshk_gun', ''), ('quad50_gun', ''), ('zpu4_gun', ''), ('howitzer_m102', 'howitzer_m102_gun'),
           ('rocket_tripod', 'rocket_rail'), ('rocket_122', ''), ('rotor_hip', 'rotor_hip'), ('hip_rotor', ''), ('hip_tail', ''), ('hip_doorgun', ''), ('apache_chingun', ''), ('m101', 'm101_gun'),
           ('m2_tripod', 'sandbag'), ('m63_mount', 'sandbag'), ('dshk_tripod', 'sandbag'), ('nva_ammo_case', 'nva_ammo_case'), ('camo_net', ''), ('heli_hip', 'rotor_hip'), ('heli_hip', 'tailrotor_hip'), ('heli_hip_gun', 'rotor_hip'),
           ('heli_hip_gun', 'tailrotor_hip'), ('flag_pole', 'sandbag'), ('khmer_tower', 'stone_stairs'),
           ('ammo_crate', 'quad50_mount'),      # playtest 10: two crates of belts beside the trailer; 0 of its drawn or hull points lie in either crate (measured)
           ('dust_flour_sack', ''), ('dust_detruis_sack', ''),      # 25 Dec: the rice sacks are solid now, against each other, the baskets and the hut wall behind them, under its eaves (this audit's box is the whole roof)
           ('checkpoint', 'checkpoint_rope'),                   # playtest 10: the barrier's own pull rope, a model of its own since it swings
           ('c123_wing', 'aztec_wall_03_rubble_corner_01'),     # playtest 9: the wing leans (pitch 33, roll 30), this audit's box is flat; real meshes measured: their bounds do not meet
           ('guard_tower', 'sandbag_a'),     # playtest 1: gun pit 3's ring and the tower's bounds box (its platform bag rows): hulls measured 24 u apart
           ('camp_hut', 'water_jar'),        # playtest 1: a jar under the T FDC hut's eaves, 36 u from its hull
           ('facade_a_crown_02', 'facade_a_crown_02'),      # playtest 10: temple D's crown bands are solid now; two meet round each roof corner by design
           ('aztec_wall_02_pilaster_05', 'aztec_wall_02_pilaster_05'),   # overhaul 6 W1: temple rail posts back to back, 2 u into each other
           ('helipad_t', '')]                # PT9 issue 5: the T pad marking (flat stones + the H, placed non-solid) lies under the parked Mi-8 and its pad clutter


def expected(n_mounts):
    T = 'info_teleport_destination'; D = 'prop_dynamic'; I = 'info_target'; Sn = 'point_soundevent'; Fx = 'info_particle_system'
    e = {'mv_script': 'point_script', 'mv_hud': 'custom_hud_layout', 'mv_params': 'info_map_parameters', 'mv_ambience': Sn}
    for k in range(2, 9): e['mv_hud_%d' % k] = 'custom_hud_layout'      # (PT9 / perf B2) HUD layout copies
    # (overhaul 4: the battery counts come from the layout: 2 CT howitzers, 3 T launchers since the pit rework)
    for tg, K in (('ct', len(L.firebase()['guns'])), ('t', len(L.camp()['rockets']))):
        for i in range(1, 17): e['mv_spawn_%s_%d' % (tg, i)] = T
        e['mv_kit_' + tg] = I; e['mv_board_' + tg] = I
        npad = len((L.firebase() if tg == 'ct' else L.camp())['pads'])    # PT9: 2 a side with MV_PT9_PADS=1 (layout.PT9_PADS), else 3
        for i in range(1, npad + 1):
            e['mv_heli_%s_%d' % (tg, i)] = D; e['mv_pad_%s_%d' % (tg, i)] = I; e['mv_wreck_%s_%d' % (tg, i)] = D
            e['mv_dgun_%s_%d' % (tg, i)] = D                        # playtest 9: the door / chin gun as a part of its own (heli_guns.py)
            for nm in ('eng', 'gun', 'gun2', 'rkt'): e['mv_heli_%s_%s_%d' % (nm, tg, i)] = Sn
            e['mv_heli_smoke_%s_%d' % (tg, i)] = Fx; e['mv_heli_dust_%s_%d' % (tg, i)] = Fx
        for i in range(1, K + 1):
            e['mv_gun_%s_%d' % (tg, i)] = D; e['mv_tube_%s_%d' % (tg, i)] = D; e['mv_rack_%s_%d' % (tg, i)] = I
            e['mv_boardseat_%s_%d' % (tg, i)] = T; e['mv_gun_snd_%s_%d' % (tg, i)] = Sn; e['mv_gun_fx_%s_%d' % (tg, i)] = Fx
            e['mv_gunseat_%s_%d' % (tg, i)] = T                     # overhaul 4: the sight seat at each gun
    for i in range(1, len(L.camp()['pads']) + 1): e['mv_rotor_t_%d' % i] = D; e['mv_tail_t_%d' % i] = D
    for i in range(1, len(L.TUNNEL_PORTALS) + 1): e['mv_tunnel_%d' % i] = T            # overhaul 2: 6 (the village gallery, the CT sap)
    import mv_entities as _EN
    for tg in ('ct', 't'):                                         # overhaul 2: the helicopter sound emitters, one set a side (mv_entities.HELI_SND)
        for role in _EN.HELI_SND: e['mv_heli_%s_snd_%s' % (tg, role)] = Sn
        if getattr(L, 'PT9_PADS', False):                          # PT9 issue 7: the second helicopter's own set on the side's pad 2 (CONFIG.HELI.SECOND)
            for role in _EN.HELI_SND: e['mv_heli_%s_2_snd_%s' % (tg, role)] = Sn
    for l in 'abcde': e['mv_aid_' + l] = D; e['mv_aid_%s_use' % l] = I     # overhaul 2: aid stations
    for i in range(1, len(L.camp()['rockets']) + 1): e['mv_round_t_%d' % i] = D
    for l in 'abcde':
        e['mv_flag_' + l] = I; e['mv_flagpole_' + l] = D; e['mv_kit_' + l] = I; e['mv_flag_snd_' + l] = Sn
        for i in range(1, 9): e['mv_flagspawn_%s_%d' % (l, i)] = T
        if os.environ.get('MV_FLAG_CLOTH', '1') != '0' and os.path.exists(os.path.join(OUT, 'addon', 'models/mv/flag_pole/flag_pole_cloth.vmdl')): e['mv_flagcloth_' + l] = D      # (26 Dec) the cloth is a prop of its own
    for i in range(1, n_mounts + 1):
        e['mv_mount_%d' % i] = D; e['mv_mountseat_%d' % i] = T; e['mv_mount_snd_%d' % i] = Sn; e['mv_mountinfo_%d' % i] = I
    for i in range(1, 17):
        e['mv_boom_fx_%d' % i] = Fx; e['mv_dirt_fx_%d' % i] = Fx; e['mv_boom_snd_%d' % i] = Sn; e['mv_whistle_snd_%d' % i] = Sn
        e['mv_shake_%d' % i] = 'env_shake'; e['mv_rocket_%d' % i] = D
    for i in range(1, 25): e['mv_tracer_%d' % i] = D
    for i in range(1, 11): e['mv_marker_%d' % i] = D
    for i in range(1, 7): e['mv_smoke_fx_%d' % i] = Fx
    for i in range(1, 13): e['mv_pip_%d' % i] = D; e['mv_shell_%d' % i] = D
    for i in range(1, 11): e['mv_chute_%d' % i] = D; e['mv_chute_snd_%d' % i] = Sn      # (23 Dec) the helicopter passengers' parachutes
    for i in range(1, 41): e['mv_radar_%d' % i] = 'radar_element'      # (24 Dec) the recon run's marks, aircraft; the health box's holder
    for i in (1, 2): e['mv_recon_%d' % i] = D; e['mv_recon_snd_%d' % i] = Sn
    e['mv_medbox_model'] = D
    for ev_ in ('cap_us', 'cap_pavn', 'round_prep', 'round_go_us', 'round_go_pavn', 'last_tickets', 'win_us', 'win_pavn', 'flag_lost'):
        e['mv_snd_' + ev_] = Sn                                   # overhaul 1: team calls (mv_entities.SND_CALLS)
    return e


def main(path, plot=None, box=None, budget_only=False):
    d = dmx.DMX.load(path)
    ents = G.entities(d)
    if budget_only:
        render_budget(d, ents); return 0
    sites = json.load(open(os.path.join(OUT, 'world_sites.json'))) if os.path.exists(os.path.join(OUT, 'world_sites.json')) else {}
    fails = []
    rows = []
    for c in ents:
        ep = c.get('entity_properties')
        rows.append(dict(cls=ep.get('classname'), name=ep.get('targetname') or '', model=ep.get('model') or '', o=tuple(c.get('origin')), a=tuple(c.get('angles')),
                         s=tuple(c.get('scales') or (1, 1, 1)), solid=ep.get('solid') or '', msg=ep.get('message') or '', bake=ep.get('bakelighting') or '',
                         bmin=ep.get('box_mins') or '', bmax=ep.get('box_maxs') or ''))
    # overhaul 3 integration: lod_banyan's LOD'd copies stand exactly where the stock banyans were placed (mv_places swaps the model
    # name only), so checks 2-4 judge them as the stock tree (trunk disc, world_sites exceptions keyed on the stock path); check 7 still
    # looks for the copy's own vmdl (r['real'])
    import lod_banyan
    canon = {lod_banyan.our_model(m): m for m in lod_banyan.stock_models()}
    canon.update(__import__('mv_foliage_lod').canon())      # round 8: the wrappers of the ground foliage, palms and vines, judged as the stock plant
    for r in rows: r['real'] = r['model']; r['model'] = canon.get(r['model'], r['model'])
    # ---- 1 contract names
    names = Counter(r['name'] for r in rows if r['name'])
    cls_of = {r['name']: r['cls'].replace('prop_dynamic_override', 'prop_dynamic') for r in rows if r['name']}      # (weapon models: mv_entities.dyn)
    nm = len([n for n in names if re.fullmatch(r'mv_mount_\d+', n)])
    exp = expected(nm)
    bad = [(n, c, names.get(n, 0), cls_of.get(n)) for n, c in exp.items() if names.get(n, 0) != 1 or cls_of.get(n) != c]
    for b in bad[:20]: print('CONTRACT  %s: want 1 x %s, have %d x %s' % b)
    if nm < 2 or nm != sites.get('mounts', nm): bad.append(('mv_mount count', nm))
    for r in rows:
        if r['name'].startswith('mv_mountinfo_') and not re.fullmatch(r'(m2|dshk|quad50|zpu4):(t|ct|any)', r['msg']): bad.append((r['name'], r['msg']))
    ncache = len([n for n in names if n.startswith('mv_cache_')]); nnav = len([n for n in names if n.startswith('mv_nav_')])
    if ncache < 1: bad.append(('mv_cache_*', 0))
    if nnav < 8: bad.append(('mv_nav_*', nnav))
    # overhaul 2 (skink52 9): no bomb site / hostage entity may come back (the template's func_bomb_target pair survived every build before)
    bomb = [(r['cls'], [round(v) for v in r['o']]) for r in rows if r['cls'] in ('func_bomb_target', 'info_bomb_target', 'func_hostage_rescue', 'info_hostage_spawn', 'hostage_entity')]
    for b_ in bomb: print('CONTRACT  bomb site / hostage entity left in the map: %s at %s' % b_)
    bad += [('bomb site', b_) for b_ in bomb]
    print('1 contract: %d names expected, %d wrong; mounts %d, mv_cache_ %d, mv_nav_ %d, bomb sites %d' % (len(exp), len(bad), nm, ncache, nnav, len(bomb)))
    if bad: fails.append('contract')
    # ---- 2 props on a surface
    # round 6B (F3; MV_CW_GROUND_BOUNDS=0: origin only, as gen 8): a prop whose origin misses the band is still on the surface when its
    # drawn bottom (the bounds box's lowest corner after its angles and scales) is in it: an origin-centred model (metal_ammo_box_1 lo z
    # -7.1, it_lantern1 / _off -10.9) stands with its origin half its height up. The origin still passes on its own, so this can only
    # clear props whose geometry really meets the surface; a real floater's bottom is over the band too and stays listed
    table, built = S.bounds_table(os.path.join(OUT, 'props.json'))
    PLc = placer.Placer(bounds=placer.Bounds(props_json=os.path.join(OUT, 'props.json'), out=os.path.join(OUT, 'addon'), prefix='mv', table=table))
    gb_on = os.environ.get('MV_CW_GROUND_BOUNDS', '1') != '0'
    # (review) only where the bounds bottom is a foot: the drawn bottom at most GB_DEPTH under the origin (the origin-centred kit: 7-11 u)
    # and the prop near upright (a tilted box's corner dips under its real mesh). Roots, ivy, vines, hanging foliage and pilasters reach
    # 40-320 u under their origins: one root tip or vine end on the ground would have cleared a body floating up to that high
    GB_DEPTH, GB_TILT = 16.0, 10.0
    def z_bottom(r):
        lo_, hi_ = PLc.bounds(r['model'])
        if any(abs((r['a'][j] + 180.0) % 360.0 - 180.0) > GB_TILT for j in (0, 2)) or -lo_[2] * r['s'][2] > GB_DEPTH: return None
        p_, r_ = math.radians(r['a'][0]), math.radians(r['a'][2]); sx_, sy_, sz_ = r['s']
        # Source angles (pitch, yaw, roll): world z of a model-space point = -sin p x + cos p sin r y + cos p cos r z (yaw turns about z)
        return r['o'][2] + min(-math.sin(p_) * x_ * sx_ + math.cos(p_) * math.sin(r_) * y_ * sy_ + math.cos(p_) * math.cos(r_) * z_ * sz_
                               for x_ in (lo_[0], hi_[0]) for y_ in (lo_[1], hi_[1]) for z_ in (lo_[2], hi_[2]))
    by_bottom = []
    exc = set()
    for e in sites.get('exceptions', []):          # float32 in the vmap: match on a 2-u grid, both neighbours
        for dx in (0, 1):
            for dy in (0, 1):
                for dz_ in (0, 1): exc.add((e[0], int(e[1] // 2) + dx, int(e[2] // 2) + dy, int(e[3] // 2) + dz_))
    surf = sites.get('surfaces', [])
    tun = sites.get('tunnel'); tp = np.array(tun['samples']) if tun else np.zeros((0, 2)); tf = np.array(tun['floor']) if tun else np.zeros(0)
    P = [r for r in rows if r['cls'] == 'prop_static' or (r['cls'] == 'prop_dynamic' and re.match(r'mv_(gun|heli|flagpole)_', r['name']) and 'heli_' not in r['name'][3:7] or
                                                         (r['cls'] == 'prop_dynamic' and re.fullmatch(r'mv_heli_(t|ct)_\d', r['name'])))]
    P = [r for r in P if r['o'][2] > L.LOBBY_Z + 1000]          # overhaul 6 W7: the briefing rooms' dressing stands on their floors (check 4b)
    X = np.array([r['o'][0] for r in P]); Y = np.array([r['o'][1] for r in P]); Zp = np.array([r['o'][2] for r in P])
    Zg = L.height(X, Y)
    off = []
    for k, r in enumerate(P):
        dz = Zp[k] - Zg[k]
        if -8.0 <= dz <= 6.0: continue
        if (r['model'], int((r['o'][0] + 1) // 2), int((r['o'][1] + 1) // 2), int((r['o'][2] + 1) // 2)) in exc: continue
        cands = [zt for (x0, y0, x1, y1, zt) in surf if x0 - 1 <= r['o'][0] <= x1 + 1 and y0 - 1 <= r['o'][1] <= y1 + 1]
        if len(tp):
            dd = np.hypot(tp[:, 0] - r['o'][0], tp[:, 1] - r['o'][1]); i = int(dd.argmin())
            if dd[i] < 70: cands.append(tf[i])
        if any(-8.0 <= Zp[k] - zc <= 6.0 for zc in cands): continue
        if gb_on:
            zb_ = z_bottom(r)
            if zb_ is not None and any(-8.0 <= zb_ - zc <= 6.0 for zc in [float(Zg[k])] + cands):
                by_bottom.append((round(float(dz), 1), round(zb_ - float(Zg[k]), 1), r['model'].split('/')[-1], [round(v) for v in r['o']])); continue
        off.append((round(float(dz), 1), r['model'].split('/')[-1], [round(v) for v in r['o']], r['name']))
    off.sort(key=lambda t: -abs(t[0]))
    print('2 ground: %d props checked, %d off the ground without being listed' % (len(P), len(off)) +
          (' (%d more on it by their drawn bottom, not their origin)' % len(by_bottom) if by_bottom else ''))
    for o in off[:15]: print('   ', o)
    for o in by_bottom[:8]: print('    (bottom on the surface: origin %+.1f, bottom %+.1f) %s at %s' % o)
    if off: fails.append('ground')
    # ---- 2k world-mesh feet (overhaul 5 Q1): the karst towers' open bottoms under the terrain, the terrain holes inside the walls
    if karst_feet(d)[1]: fails.append('karst feet')
    # ---- 3 overlap audit (table and PLc from check 2)
    for r in rows:
        if not r['model'].endswith('.vmdl') or r['cls'] not in ('prop_static', 'prop_dynamic') or r['o'][2] < L.LOBBY_Z + 1000: continue
        if r['solid'] == '0' and r['cls'] == 'prop_static': continue
        # overhaul 2: the aid stations' medi-shots (non-solid prop_dynamic, a stock weapon model with no bounds in the table: the 24-u
        # default box) lie on their crate by design
        if r['solid'] == '0' and r['model'].startswith('weapons/'): continue
        m = r['model']; nm_ = m.split('/')[-1][:-5]
        tr = S.TRUNK.get(m, S.TRUNK_MV.get(nm_, M.TRUNK.get(m, 344.0 if nm_ == 'rotor_hip' else 418.0 if nm_ == 'hip_rotor' else None)))   # trunks and the rotor disc are round
        if nm_ == 'apache':
            # two boxes, not one: the tail boom runs 80 u and more over the ground (apache.json: tail rotor hub z 146, radius 55), so a
            # 57-u sandbag wall under the tail is no overlap (12 Nov review: the one-box test flagged every wall behind a pad)
            yw = math.radians(r['a'][1]); cy_, sy_ = math.cos(yw), math.sin(yw)
            for (lo_, hi_) in (((-107.0, -200.0, 7.0), (107.0, 195.0, 172.0)), ((-30.0, -397.0, 80.0), (30.0, -200.0, 174.0))):
                mx, my = (lo_[0] + hi_[0]) / 2, (lo_[1] + hi_[1]) / 2
                PLc.add(dict(c=(r['o'][0] + cy_ * mx - sy_ * my, r['o'][1] + sy_ * mx + cy_ * my), h=((hi_[0] - lo_[0]) / 2, (hi_[1] - lo_[1]) / 2), a=yw,
                             z=(r['o'][2] + lo_[2] + 1.0, r['o'][2] + hi_[2] - 1.0), model=m, name=r['name']))
            continue
        if tr is not None:
            lo, hi = PLc.bounds(m)
            f = dict(c=(r['o'][0], r['o'][1]), h=(tr * r['s'][0], tr * r['s'][0]), a=0.0, z=(r['o'][2], r['o'][2] + hi[2] * r['s'][2]), model=m)
        else:
            f = PLc.footprint(m, r['o'][0], r['o'][1], r['o'][2], r['a'][1], r['s'])
            f['z'] = (f['z'][0] + 1.0, f['z'][1] - 1.0)
            if nm_.startswith('flag_pole'):                     # overhaul 1: the 400-u pole is audited by its physics (pole + cairn, +-20); the
                f['c'] = (r['o'][0], r['o'][1]); f['h'] = (20.0, 20.0)   # 140-u cloth flies at z 280-400, non-solid (mv_places keeps trees out of it)
            if nm_.startswith(('sandbag_w_', 'sandbag_a')):       # playtest 1: a wall segment's core (80 u x 34, the toothed end bags belong to the
                f['c'] = (r['o'][0], r['o'][1]); f['h'] = (40.0 * r['s'][0], 17.0)      # joint with the next one); its full bounds box a curved one
        f['name'] = r['name']
        PLc.add(f)
    short = lambda m: m.split('/')[-1][:-5]
    def allowed(a, b):
        for p, q in OK_PAIR:
            if (p in a and q in b) or (p in b and q in a): return True
        return False
    same = lambda i, j: PLc.items[i].get('name') and PLc.items[i].get('name') == PLc.items[j].get('name')      # two boxes of one entity
    pairs = [(i, j) for i, j in PLc.audit() if not allowed(short(PLc.items[i]['model']), short(PLc.items[j]['model'])) and not same(i, j)]
    cnt = Counter(tuple(sorted((short(PLc.items[i]['model']), short(PLc.items[j]['model'])))) for i, j in pairs)
    json.dump([dict(a=PLc.items[i]['model'], b=PLc.items[j]['model'], ca=[round(v) for v in PLc.items[i]['c']], cb=[round(v) for v in PLc.items[j]['c']]) for i, j in pairs],
              open(os.path.join(OUT, 'overlaps.json'), 'w'), indent=0)
    print('3 overlaps: %d solid props, %d interpenetrating pairs -> out/overlaps.json' % (len(PLc.items), len(pairs)))
    for (a, b), c_ in cnt.most_common(12): print('    %3d  %s + %s' % (c_, a, b))
    if pairs: fails.append('overlaps')
    # ---- 4 spawn / seat points
    sp = [r for r in rows if r['cls'] == 'info_teleport_destination' and r['name'].startswith('mv_')]
    bad_sp = []
    for r in sp:
        x, y, z = r['o']; feet = z - 8.0
        probe = dict(c=(x, y), h=(16.0, 16.0), a=0.0, z=(feet + 2.0, feet + 80.0), model='probe')
        hit = PLc.hits(probe)
        zs = [float(L.height(np.array([x]), np.array([y]))[0])] + [zt for (x0, y0, x1, y1, zt) in surf if x0 <= x <= x1 and y0 <= y <= y1]
        if len(tp) and r['name'].startswith('mv_tunnel'):       # on the entrance shaft (39 deg): any floor within 24 u is under the hull
            zs += [float(v) for v in tf[np.hypot(tp[:, 0] - x, tp[:, 1] - y) < 24.0]] or [float(tf[int(np.hypot(tp[:, 0] - x, tp[:, 1] - y).argmin())])]
        on = any(-3.0 <= feet - zc <= 14.0 for zc in zs)
        if hit is not None and short(hit['model']) == 'camo_net':
            # (gen 9 check) the T net stands over the spawn ring by design (mv_perimeter.t_net); its collision is its 4 corner posts
            # (p_village camo_net hulls), not the bounds box: a point clear of the posts is tested against everything else
            ca_, sa_ = math.cos(hit['a']), math.sin(hit['a'])
            dx_, dy_ = x - hit['c'][0], y - hit['c'][1]; u_ = dx_ * ca_ + dy_ * sa_; v_ = -dx_ * sa_ + dy_ * ca_
            if abs(u_) < hit['h'][0] - 24.0 or abs(v_) < hit['h'][1] - 24.0:
                net = hit; hit = None
                for it in PLc.items:
                    if it is not net and PLc.overlap(probe, it, PLc.skip_degenerate): hit = it; break
        # (overhaul 4 integration) the T sight seat stands inside the launcher's bounds box (x +-60.4, y -37..69), which is larger than
        # its collision, and the pit leaves no room outside the box (a hull at gun-local (-88, 4) touches the berm, so mv_entities.stand
        # moves the seat in to about (-70, 19)). Its real collision is tested with a player hull by check_play 10 (gun seats included
        # since, 0 touching): listed, not failed
        if hit is not None and r['name'].startswith('mv_gunseat_t_') and short(hit['model']) == 'rocket_tripod':
            print('    (listed) %s in the rocket_tripod bounds box: hull clearance is check_play 10' % r['name']); hit = None
            if not any(-3.0 <= feet - zc <= 14.0 for zc in zs): bad_sp.append((r['name'], 'feet %.0f, surfaces %s' % (feet, [round(v) for v in zs])))
            continue
        if hit is not None: bad_sp.append((r['name'], 'inside ' + short(hit['model'])))
        elif not on: bad_sp.append((r['name'], 'feet %.0f, surfaces %s' % (feet, [round(v) for v in zs])))
    print('4 spawns: %d points, %d bad' % (len(sp), len(bad_sp)))
    for b in bad_sp: print('   ', b)          # (gen 9 check) every bad point, not the first 15
    if bad_sp: fails.append('spawns')
    # ---- 4b briefing rooms (overhaul 6 W7): one sealed room a side, every info_player_* in its own, no T spawn sees a CT spawn
    import mv_lobby
    lr = mv_lobby.check(path, os.path.join(OUT, 'lobby_check.json'), verbose=False)
    print('4b lobby: T %d / CT %d spawns in their rooms, %d T x CT segments clear (want 0), rays escaping %s, hull faults %d, separator %d -> %s'
          % (lr['1_spawns']['t'], lr['1_spawns']['ct'], lr['2_sight']['clear_segments'], '/'.join(str(v['escaped']) for v in lr['3_sealed'].values()),
             len(lr['4_hulls']['bad']) + len(lr['4_hulls']['props_bad']), lr['5_separation']['separator_meshes'], 'CLEAN' if not lr['fails'] else 'FAILED ' + ', '.join(lr['fails'])))
    if lr['fails']: fails.append('lobby')
    # ---- 5 flags reachable from a road
    worst = {}
    for l, name, c in L.FLAGS:
        if l == 'b':
            g = L.gz(c[0], c[1] - L.BRIDGE_LEN / 2 - L.BRIDGE_RAMP); worst[l] = math.degrees(math.atan((L.BRIDGE_DECK_Z - g) / L.BRIDGE_RAMP)); continue
        best = None
        for hw, pts in L.ROADS:
            Pp = np.array(pts, float)
            for a, b in zip(Pp[:-1], Pp[1:]):
                t = np.clip(((c[0] - a[0]) * (b[0] - a[0]) + (c[1] - a[1]) * (b[1] - a[1])) / max(float((b - a) @ (b - a)), 1e-9), 0, 1)
                q = a + (b - a) * t; dq = math.hypot(q[0] - c[0], q[1] - c[1])
                if best is None or dq < best[0]: best = (dq, q)
        n = max(2, int(best[0] / 16)); xs = np.linspace(best[1][0], c[0], n + 1); ys = np.linspace(best[1][1], c[1], n + 1)
        z = L.height(xs, ys); step = max(best[0] / n, 1e-6)
        zz = np.convolve(np.pad(z, 1, mode='edge'), np.ones(3) / 3, mode='valid')
        worst[l] = float(np.degrees(np.arctan(np.abs(np.diff(zz)) / step)).max()) if n > 1 else 0.0
    print('5 flags: steepest slope from the nearest road: ' + ', '.join('%s %.0f deg' % (l.upper(), v) for l, v in worst.items()))
    if max(worst.values()) >= 40.0: fails.append('flags')
    # ---- 7 every model an entity names exists: ours as a .vmdl under out/addon, stock ones as <path>_c in the pak01 index
    idx_p = os.path.join(OUT, 'vpk_index', 'cs2_index.pkl'); stock_idx = None
    if os.path.exists(idx_p):
        import pickle
        stock_idx = pickle.load(open(idx_p, 'rb'))
    OWN = ('models/mv/', 'models/vehicles/', 'models/player/')
    missing = Counter(); n_own = n_stock = 0; seen_m = set()
    for r in rows:
        m = r['real']
        if not m or not m.endswith('.vmdl'): continue
        if m.startswith(OWN):
            ok_ = os.path.isfile(os.path.join(OUT, 'addon', m.replace('/', os.sep)))
            n_own += m not in seen_m
        elif stock_idx is not None:
            ok_ = (m + '_c') in stock_idx
            n_stock += m not in seen_m
        else: ok_ = True
        seen_m.add(m)
        if not ok_: missing[m] += 1
    print('7 models: %d of ours (.vmdl under out/addon), %d stock (%s); %d missing' % (n_own, n_stock, 'pak01 index' if stock_idx is not None else 'NO INDEX: not checked', len(missing)))
    for m, c_ in missing.most_common(20): print('    %4d x %s' % (c_, m))
    if missing: fails.append('models')
    # 7b archetypes: a prop_dynamic whose own .vmdl says model_archetype "static_prop_model" is DELETED by the map compile (docs/BUILD.md);
    # it must be "" or "animated_model". A prop_static on a dynamic-only model is reported too (it would not be baked as static)
    arch_bad = Counter()
    arch_of = {}
    for r in rows:
        m = r['model']
        if r['cls'] not in ('prop_dynamic', 'prop_static') or not m.startswith(OWN) or not m.endswith('.vmdl'): continue
        if m not in arch_of:
            p_ = os.path.join(OUT, 'addon', m.replace('/', os.sep)); a_ = None
            if os.path.isfile(p_):
                mm = re.search(r'model_archetype\s*=\s*"([^"]*)"', open(p_, encoding='utf-8', errors='ignore').read())
                a_ = mm.group(1) if mm else ''
            arch_of[m] = a_
        a_ = arch_of[m]
        if a_ is None: continue
        if r['cls'] == 'prop_dynamic' and a_ not in ('', 'animated_model'): arch_bad['prop_dynamic on %s (%s)' % (m, a_)] += 1
    print('7b archetypes: %d prop_dynamic models checked, %d wrong' % (len({r['model'] for r in rows if r['cls'] == 'prop_dynamic' and r['model'] in arch_of}), len(arch_bad)))
    for k_, c_ in arch_bad.most_common(20): print('    %4d x %s' % (c_, k_))
    if arch_bad: fails.append('archetypes')
    unused = M.unused_ext(seen_m, os.path.join(OUT, 'addon'))
    if unused: print('  converted models not used by the map: ' + ', '.join(f for f, _ in unused))
    # ---- 8 probe-lit props inside a light probe volume. Playtest 1 (12 Nov 2026, p2 / p5): the valley volume stopped at z 100, so the
    # lower part of every probe-lit plant and trunk near the river was lit by the fallback (a pale band on trunks, a hard horizontal line
    # across the grass). Every corner of the bounds of a bakelighting 0 prop must lie in some env_combined_light_probe_volume.
    vols = []
    for r in rows:
        if r['cls'] != 'env_combined_light_probe_volume' or not r['bmin']: continue
        lo_ = np.array([float(v) for v in r['bmin'].split()]); hi_ = np.array([float(v) for v in r['bmax'].split()])
        vols.append((np.array(r['o']) + lo_, np.array(r['o']) + hi_))
    VL = np.array([v[0] for v in vols]); VH = np.array([v[1] for v in vols])
    outside = Counter(); worst_out = []; n_probed = 0
    for r in rows:
        if r['cls'] != 'prop_static' or r['bake'] != '0' or not r['model'].endswith('.vmdl') or r['o'][2] < L.LOBBY_Z + 1000: continue
        n_probed += 1
        lo, hi = PLc.bounds(r['model']); sc = np.array(r['s'], float)
        yw = math.radians(r['a'][1]); cy_, sy_ = math.cos(yw), math.sin(yw)
        C = np.array([(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], float) * sc
        C = np.stack([C[:, 0] * cy_ - C[:, 1] * sy_, C[:, 0] * sy_ + C[:, 1] * cy_, C[:, 2]], 1) + np.array(r['o'])
        ins = ((C[:, None, :] >= VL[None, :, :] - 0.5) & (C[:, None, :] <= VH[None, :, :] + 0.5)).all(2).any(1)
        if not ins.all():
            outside[short(r['model'])] += 1
            if len(worst_out) < 8: worst_out.append((short(r['model']), [round(v) for v in r['o']], round(float(C[~ins][:, 2].min()))))
    print('8 probes: %d volumes, %d probe-lit props, %d with a corner outside every volume' % (len(vols), n_probed, sum(outside.values())))
    for m_, c_ in outside.most_common(10): print('    %4d x %s' % (c_, m_))
    for w_ in worst_out: print('    e.g. %s at %s (corner z %d)' % w_)
    if outside: fails.append('probe coverage')
    # ---- 9 lighting checks of the repo's tools/mapsanity.py --light (7 Dec 2026): probe volumes under the voxel cap, origins in open air,
    # the sky on toolsskybox faces. make_map runs tools/probefix.py; this fails if a volume still needs it.
    import subprocess
    ms = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools', 'mapsanity.py'))
    r_ = subprocess.run([sys.executable, '-I', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'with_dmx.py'), ms, path, '--light'], capture_output=True, text=True)
    print('9 lighting: ' + (r_.stdout.strip().splitlines() or ['no output'])[-1])
    for l_ in r_.stdout.splitlines()[:-1]: print('    ' + l_)
    if r_.returncode: fails.append('lighting (python tools/probefix.py)')
    # ---- 6 counts
    cc = Counter(r['cls'] for r in rows)
    print('6 classes: ' + ', '.join('%s %d' % kv for kv in cc.most_common()))
    ps = cc.get('prop_static', 0)
    print('  prop_static %d (target < 9000)%s' % (ps, '' if ps < 9000 else '  TOO MANY'))
    if ps >= 9000: fails.append('prop count')
    render_budget(d, ents)
    # ---- 11 open faces (overhaul 6 W1, Playtest 7 "invisible faces"): no placed prop shows the open inside of a single-sided shell to
    # a walkable eye (tools/mv_open_edges.py placement(): each instance of a model that shows back faces from some side, drawn on the
    # GPU from up to 32 walkable eyes within 1,500 u, the world, terrain and touching props as occluders) -> out/open_faces_placed.json
    if '--no-open' not in sys.argv:
        import mv_open_edges as OE
        res11 = OE.placement(path, verbose=False)
        OE.report(res11, n=15)
        json.dump(res11, open(os.path.join(OUT, 'open_faces_placed.json'), 'w'), indent=1)
        if res11['visible']: fails.append('open faces (python -I tools/mv_open_edges.py place --shots <dir>)')
    # ---- 12 floating parts (overhaul 6 W3): ornament resting on less than 80 % of its resting side
    if '--no-support' not in sys.argv:
        import mv_support as MSU
        res12 = MSU.check(path, verbose=False)
        MSU.report(res12, n=15)
        json.dump(res12, open(os.path.join(OUT, 'support_placed.json'), 'w'), indent=1)
        if res12['failed']: fails.append('floating parts (python tools/mv_support.py <vmap>)')
    # ---- 13-16 placement (overhaul 6 W4): scatter in stone, lions, z-fight, undersides (tools/mv_placecheck.py) -> out/placecheck.json
    if '--no-place' not in sys.argv:
        import mv_placecheck as PCK
        _, f_ = PCK.run(path)
        fails += f_
    if plot: draw(rows, PLc, plot, box)
    print('RESULT: ' + ('clean' if not fails else 'FAILED: ' + ', '.join(fails)))
    return 1 if fails else 0


# ================================================================ 10 render budget
_TRIS = {}
short = lambda m: m.split('/')[-1][:-5]


# ---------------------------------------------------------------- 2k world-mesh feet (overhaul 5 Q1)
KFEET_BURY = 16.0        # every point of a karst tower's open bottom edge at least this far under the terrain mesh over it


def _mesh_tris(m, origin):
    """(positions, triangles as vertex-data index triples, boundary half-edges as (from, to) data index pairs) of a CDmePolygonMesh"""
    pos = None
    for st in m.get('vertexData').get('streams'):
        if st.name.startswith('position'): pos = np.asarray(st.get('data'), float) + np.asarray(origin, float)
    ev = np.asarray(m.get('edgeVertexIndices')); eo = np.asarray(m.get('edgeOppositeIndices')); en = np.asarray(m.get('edgeNextIndices'))
    ef = np.asarray(m.get('edgeFaceIndices')); fe = m.get('faceEdgeIndices'); vdi = np.asarray(m.get('vertexDataIndices'))
    tris = []
    for he in fe:
        loop = []; h = he
        for _ in range(64):
            loop.append(int(vdi[ev[h]])); h = int(en[h])
            if h == he: break
        tris += [(loop[0], loop[k], loop[k + 1]) for k in range(1, len(loop) - 1)]
    bh = np.nonzero(ef < 0)[0]
    bnd = [(int(vdi[ev[eo[h]]]), int(vdi[ev[h]])) for h in bh]
    return pos, np.asarray(tris, np.int64).reshape(-1, 3), bnd


def _z_under(T, x, y):
    """per point: the highest triangle of T (N, 3, 3) right over or under (x, y); nan where none"""
    out = np.full(len(x), np.nan)
    x0, x1 = T[:, :, 0].min(1), T[:, :, 0].max(1); y0, y1 = T[:, :, 1].min(1), T[:, :, 1].max(1)
    for n in range(len(x)):
        k = np.nonzero((x0 <= x[n]) & (x[n] <= x1) & (y0 <= y[n]) & (y[n] <= y1))[0]
        if not len(k): continue
        a, b, c = T[k, 0], T[k, 1], T[k, 2]
        det = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
        ok = np.abs(det) > 1e-9; det = np.where(ok, det, 1.0)
        l1 = ((b[:, 1] - c[:, 1]) * (x[n] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (y[n] - c[:, 1])) / det
        l2 = ((c[:, 1] - a[:, 1]) * (x[n] - c[:, 0]) + (a[:, 0] - c[:, 0]) * (y[n] - c[:, 1])) / det
        l3 = 1.0 - l1 - l2; ins = ok & (l1 >= -1e-6) & (l2 >= -1e-6) & (l3 >= -1e-6)
        if ins.any(): out[n] = float((l1 * a[:, 2] + l2 * b[:, 2] + l3 * c[:, 2])[ins].max())
    return out


def _seg_hits(T, p0, p1):
    """does the segment p0 -> p1 cross any triangle of T (Moller-Trumbore)"""
    d = np.asarray(p1, float) - np.asarray(p0, float)
    e1 = T[:, 1] - T[:, 0]; e2 = T[:, 2] - T[:, 0]
    h = np.cross(d[None], e2); a = (e1 * h).sum(1); ok = np.abs(a) > 1e-9; f = np.where(ok, 1.0 / np.where(ok, a, 1.0), 0.0)
    s = np.asarray(p0, float)[None] - T[:, 0]; u = f * (s * h).sum(1)
    q = np.cross(s, e1); v = f * (q * d[None]).sum(1); t = f * (q * e2).sum(1)
    return bool((ok & (u >= 0) & (u <= 1) & (v >= 0) & (u + v <= 1) & (t >= 0) & (t <= 1)).any())


def karst_feet(d, verbose=True):
    """2k (overhaul 5 Q1, skink52 mv-1.0.1: "large stone pillars near T spawn do not meet the ground and have see-through bases"): each
    karst tower (mv_terrain.karst_mesh: an open-bottomed world mesh over a hole karst_cut leaves in the terrain) is read back from the
    vmap with the terrain tiles round it. FAILS when (a) a point of the tower's open bottom edge (sampled every <= 8 u) is less than
    KFEET_BURY under the terrain mesh over it, or has no terrain over or under it, or (b) a point of the terrain hole's rim (every
    <= 8 u; tile seams left out) stands outside the tower wall: the straight line from the tower's axis to it, 2 u over it, crosses
    the wall. -> (rows, fails)"""
    import mv_terrain as TER
    terr_m = {TER.BLEND_VALLEY.lower(), 'materials/de_ancient/hr_ancient_blend_groundmud03-groundgrass_01_wet.vmat'}
    rock_m = {TER.BLEND_ROCK.lower(), 'materials/de_ancient/hr_ancient_blend_groundrock01-groundmoss02-wet-b.vmat',
              'materials/de_ancient/hr_ancient_blend_groundrock04-groundmoss02-wet-b.vmat'}      # round 7 A: the towers' natural rock (mv_karst.MAT)
    terr = []; rock = []
    for e in d.elements:
        if e.type != 'CMapMesh' or e.get('meshData') is None: continue
        m = e.get('meshData'); mats = [x.lower() for x in (m.get('materials') or [])]
        if any(x in terr_m for x in mats) or any(x in rock_m for x in mats):
            pos, tri, bnd = _mesh_tris(m, e.get('origin') or (0, 0, 0))
            (terr if any(x in terr_m for x in mats) else rock).append((pos, tri, bnd, pos[:, :2].min(0), pos[:, :2].max(0)))
    rows = []; fails = []
    for (kx, ky, kr, kh, ks) in L.KARST:
        km = [r for r in rock if abs((r[3][0] + r[4][0]) / 2 - kx) < kr * 0.4 and abs((r[3][1] + r[4][1]) / 2 - ky) < kr * 0.4]
        if not km: fails.append('karst %d: no tower mesh in the map' % ks); continue
        pos, tri, bnd = km[0][0], km[0][1], km[0][2]
        KT = pos[tri]
        lo = pos[:, :2].min(0) - 96.0; hi = pos[:, :2].max(0) + 96.0
        near = [r for r in terr if (r[3] <= hi).all() and (r[4] >= lo).all()]
        TT = np.concatenate([r[0][r[1]] for r in near]) if near else np.zeros((0, 3, 3))
        # (a) the open bottom edge
        pts = []
        for (a, b) in bnd:
            A, B = pos[a], pos[b]; n = max(1, int(math.ceil(np.linalg.norm(B[:2] - A[:2]) / 8.0)))
            pts += [A + (B - A) * t for t in np.arange(n) / n]
        pts = np.asarray(pts, float).reshape(-1, 3)
        zg = _z_under(TT, pts[:, 0], pts[:, 1]) if len(TT) else np.full(len(pts), np.nan)
        bury = zg - pts[:, 2]
        n_open = int(np.isnan(bury).sum()); n_high = int((bury[~np.isnan(bury)] < KFEET_BURY).sum())
        worst = float(np.nanmin(bury)) if (~np.isnan(bury)).any() else float('nan')
        # (b) the hole's rim outside the wall
        rim = []
        for r in near:
            P_, _, B_ = r[0], r[1], r[2]
            for (a, b) in B_:
                A, B = P_[a], P_[b]
                if math.hypot((A[0] + B[0]) / 2 - kx, (A[1] + B[1]) / 2 - ky) > kr * 1.4: continue
                n = max(1, int(math.ceil(np.linalg.norm(B[:2] - A[:2]) / 8.0)))
                rim += [A + (B - A) * t for t in (np.arange(n) + 0.5) / n]
        rim = np.asarray(rim, float).reshape(-1, 3)
        n_out = 0
        if len(rim):
            dv = rim[:, :2] - np.array([kx, ky]); dl = np.maximum(np.hypot(dv[:, 0], dv[:, 1]), 1e-6)
            nx_, ny_ = dv[:, 0] / dl, dv[:, 1] / dl
            # a tile seam has terrain on both sides of the edge: 2 u in toward the axis and 2 u out
            zin = _z_under(TT, rim[:, 0] - nx_ * 2.0, rim[:, 1] - ny_ * 2.0)
            hole = np.isnan(zin)
            for q in rim[hole]:
                if _seg_hits(KT, (kx, ky, q[2] + 2.0), (q[0], q[1], q[2] + 2.0)): n_out += 1
        row = dict(karst=ks, at=(kx, ky), foot_points=len(pts), foot_least_buried=round(worst, 1), foot_under_bury=n_high, foot_no_terrain=n_open,
                   hole_rim_points=int(len(rim) and (np.isnan(zin)).sum()), hole_rim_outside_wall=n_out)
        rows.append(row)
        bad = n_high or n_open or n_out
        if bad: fails.append('karst %d (%g, %g): %d foot points less than %g u under the ground (least %.1f), %d with no terrain, %d hole-rim points outside the wall'
                             % (ks, kx, ky, n_high, KFEET_BURY, worst, n_open, n_out))
        if verbose: print('   karst %d (%5g, %5g): foot %4d points, least buried %6.1f u, %d under %g u, %d no terrain | hole rim %4d points, %d outside the wall%s'
                          % (ks, kx, ky, len(pts), worst, n_high, KFEET_BURY, n_open, row['hole_rim_points'], n_out, '  FAIL' if bad else ''))
    print('2k world-mesh feet: %d karst towers, %d failing' % (len(rows), len(fails)))
    for f in fails: print('   ' + f)
    return rows, fails


def _smd_tris(path):
    if path.lower().endswith('.dmx'):            # lod_banyan's copies are binary DMX (overhaul 3 integration: an SMD read failed on them)
        import lod_banyan
        return sum(len(s['F']) for s in lod_banyan.read_mesh(path)[3])
    n = 0; on = False
    with open(path) as f:
        for l in f:
            t = l.strip()
            if t == 'triangles': on = True; continue
            if on:
                if t == 'end': break
                n += 1
    return n // 4


def model_info(model):
    """-> (LOD0 triangles, number of LODs) of a model, or (None, 0) when it cannot be read"""
    if model in _TRIS: return _TRIS[model]
    r = (None, 0); cl = cloud_data.lods(model)          # MV_CLOUD_DATA: the counts from the PC's table (the files here are boxes); else None
    if cl: _TRIS[model] = (cl[0][1], len(cl)); return _TRIS[model]
    if model.startswith('models/') and os.path.exists(os.path.join(OUT, 'addon', model.replace('/', os.sep))):
        txt = open(os.path.join(OUT, 'addon', model.replace('/', os.sep)), encoding='utf-8', errors='replace').read()
        meshes = dict(re.findall(r'_class = "RenderMeshFile"\s*name = "([^"]+)"\s*filename = "([^"]+)"', txt))
        groups = re.findall(r'_class = "LODGroup"\s*mesh_references =\s*\[(.*?)\]', txt, re.S)
        lod0 = re.findall(r'mesh_name = "([^"]+)"', groups[0]) if groups else list(meshes)
        n = 0
        for nm in lod0:
            fn = os.path.join(OUT, 'addon', meshes.get(nm, '').replace('/', os.sep))
            if meshes.get(nm) and os.path.exists(fn): n += _smd_tris(fn)
        r = (n, max(1, len(groups)))
    else:
        f = os.path.join(OUT, 'sky_cache', model.replace('/', '__') + '.json')
        if os.path.exists(f):
            j = json.load(open(f)); r = (sum(len(dw['I']) // 3 for dw in j['draws']), int(j.get('lods', 1) or 1))
    _TRIS[model] = r
    return r


# LOD-aware drawn triangles (perf track 16 Dec 2026; overhaul 5, 18 Dec 2026: docs/OVERHAUL_5_LODS.md). A ModelDoc switch_threshold (ours
# from the vmdl LODGroups, stock from the compiled m_lodGroupSwitchDistances, through lod_stock.mjs) is a screen-size number: CS2 (VRF
# ModelSceneNode.ComputeLodMetric) draws LOD k once 100 x d / (H x cot(vfov/2) x instance max scale) passes threshold k, d measured to the
# model's bounds centre. CS2's fov 90 across 4:3 gives cot = 4/3, so K = H x 4/3 / 100 world units per threshold unit: 14.4 at 1920x1080
# (skink52's screen, the main line), 19.2 at 2560x1440. The model's size does not enter it (the old x2 and size-scaled cases went the wrong
# way). Still to calibrate in game (TESTING_MONSOON.md, the bamboo walk): if CS2 uses half the screen height, K is 7.2 at 1080p, printed too.
LOD_UNIT = 14.4                 # K at 1080p
LOD_UNIT_1440 = 19.2
LOD_UNIT_HALF = 7.2             # half-height variant at 1080p (calibration pending)
_LODS = {}
_RAD = {}


def model_centre(model):
    """the model's bounds centre in its own space (stock table, props.json, else the placer's default rules); 0 when unknown"""
    if model in _RAD: return _RAD[model]
    global _BND
    try: _BND
    except NameError:
        table, _ = S.bounds_table(os.path.join(OUT, 'props.json'))
        _BND = placer.Bounds(props_json=os.path.join(OUT, 'props.json'), out=os.path.join(OUT, 'addon'), prefix='mv', table=table)
    try: lo, hi = _BND(model); c = (np.array(hi, float) + np.array(lo, float)) / 2.0
    except Exception: c = np.zeros(3)
    _RAD[model] = c
    return c


def lod_centres(model, O, A, Sc):
    """world bounds centres of instances (origins O, angles A as pitch yaw roll, scales Sc) -> [n, 3]; and each one's max scale"""
    c = model_centre(model)
    p, y, r = [np.radians(np.asarray(A, float)[:, i]) for i in range(3)]
    cp, sp, cy, sy, cr, sr = np.cos(p), np.sin(p), np.cos(y), np.sin(y), np.cos(r), np.sin(r)
    v = np.asarray(Sc, float) * c                                   # Source angles: R = Rz(yaw) Ry(pitch) Rx(roll)
    x = v[:, 0] * cp * cy + v[:, 1] * (sr * sp * cy - cr * sy) + v[:, 2] * (cr * sp * cy + sr * sy)
    y_ = v[:, 0] * cp * sy + v[:, 1] * (sr * sp * sy + cr * cy) + v[:, 2] * (cr * sp * sy - sr * cy)
    z = -v[:, 0] * sp + v[:, 1] * sr * cp + v[:, 2] * cr * cp
    return np.asarray(O, float) + np.stack([x, y_, z], 1), np.abs(np.asarray(Sc, float)).max(1)


def model_lods(model):
    """-> [(switch_threshold, triangles), ...] from LOD0 on; [(0, LOD0)] when the model has one LOD or cannot be read"""
    if model in _LODS: return _LODS[model]
    cl = cloud_data.lods(model)
    if cl: _LODS[model] = sorted(cl); return _LODS[model]
    t0 = model_info(model)[0] or 0
    r = [(0.0, t0)]
    fn = os.path.join(OUT, 'addon', model.replace('/', os.sep))
    if model.startswith('models/') and os.path.exists(fn):
        txt = open(fn, encoding='utf-8', errors='replace').read()
        meshes = dict(re.findall(r'_class = "RenderMeshFile"\s*name = "([^"]+)"\s*filename = "([^"]+)"', txt))
        groups = re.findall(r'_class = "LODGroup"\s*mesh_references =\s*\[(.*?)\]\s*switch_threshold = ([\d.]+)', txt, re.S)
        if len(groups) > 1:
            r = []
            for refs, th in groups:
                n = 0
                for nm in re.findall(r'mesh_name = "([^"]+)"', refs):
                    f2 = os.path.join(OUT, 'addon', meshes.get(nm, '').replace('/', os.sep))
                    if meshes.get(nm) and os.path.exists(f2): n += _smd_tris(f2)
                r.append((float(th), n))
    else:
        f = os.path.join(OUT, 'sky_cache', model.replace('/', '__') + '.lods.json')
        if os.path.exists(f):
            j = json.load(open(f))
            if len(j.get('tris') or []) > 1: r = list(zip([float(v) for v in j['switch']], [int(v) for v in j['tris']]))
    r.sort()
    _LODS[model] = r
    return r


def lod_tris(model, dist, unit=LOD_UNIT, scale=1.0):
    """triangles drawn of instances at these distances to their bounds centres (array) with the switch at threshold x unit x scale"""
    ch = model_lods(model)
    out = np.full(np.shape(dist), float(ch[0][1]))
    for th, n in ch[1:]: out = np.where(np.asarray(dist) >= th * unit * np.asarray(scale), float(n), out)
    return out


def sky_total():
    """the 3D skybox's triangles (sky_review.py budget on the generated skybox vmap; seconds)"""
    sky = os.path.join(OUT, 'addon', 'maps', 'mg_monsoon_3dskybox.vmap'); js = os.path.join(OUT, 'sky_budget.json')
    if not os.path.exists(sky): return 0
    import subprocess
    r_ = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sky_review.py'), 'budget', sky, '--json', js], capture_output=True, text=True)
    m_ = re.search(r'TOTAL triangles (\d+)', r_.stdout)
    return int(m_.group(1)) if m_ else 0


def render_budget(d, ents):
    rows = []
    for c in ents:
        ep = c.get('entity_properties')
        rows.append(dict(cls=ep.get('classname'), name=ep.get('targetname') or '', model=ep.get('model') or '', o=tuple(c.get('origin')),
                         a=tuple(c.get('angles') or (0, 0, 0)), s=tuple(c.get('scales') or (1, 1, 1)), bake=ep.get('bakelighting') or '', shad=ep.get('disableshadows') or '0',
                         fmax=float(ep.get('fademaxdist') or 0) if (ep.get('fademaxdist') or '').lstrip('-').replace('.', '').isdigit() else 0.0,
                         fx=ep.get('effect_name') or '', act=ep.get('start_active') or ''))
    ps = [r for r in rows if r['cls'] == 'prop_static' and r['model'].endswith('.vmdl') and r['o'][2] > L.LOBBY_Z + 1000]
    stock = sorted({r['model'] for r in ps if not os.path.exists(os.path.join(OUT, 'addon', r['model'].replace('/', os.sep)))})
    miss = [m for m in stock if not os.path.exists(os.path.join(OUT, 'sky_cache', m.replace('/', '__') + '.json'))]
    if miss:
        import subprocess
        r_ = subprocess.run(['node', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sky_meshes.mjs'), os.path.join(OUT, 'sky_cache')] + miss,
                            capture_output=True, text=True)
        if r_.returncode: print('  10 budget: sky_meshes.mjs failed (%s); stock models it could not read count 0' % r_.stderr.strip()[-200:])
    miss = [m for m in stock if not os.path.exists(os.path.join(OUT, 'sky_cache', m.replace('/', '__') + '.lods.json'))]
    if miss:
        import subprocess
        r_ = subprocess.run(['node', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lod_stock.mjs'), os.path.join(OUT, 'sky_cache')] + miss,
                            capture_output=True, text=True)
        if r_.returncode: print('  10 budget: lod_stock.mjs failed (%s); those stock models count at LOD0' % r_.stderr.strip()[-200:])
    tri = np.array([model_info(r['model'])[0] or 0 for r in ps], float)
    lods = np.array([model_info(r['model'])[1] for r in ps])
    unknown = sorted({r['model'] for r in ps if model_info(r['model'])[0] is None})
    shadow = np.array([r['shad'] != '1' for r in ps]); fade = np.array([r['fmax'] for r in ps])
    sc = np.array([r['s'] for r in ps], float)
    nonuni = (np.abs(sc - sc[:, :1]) > 1e-3).any(1)
    baked = np.array([r['bake'] == '1' for r in ps])
    O = np.array([r['o'] for r in ps], float); AN = np.array([r['a'] for r in ps], float)
    eyes = [(c[0], c[1], float(L.gz(c[0], c[1])) + 64.0) for _, _, c in L.FLAGS] + [(L.CT_BASE[0], L.CT_BASE[1], float(L.gz(*L.CT_BASE)) + 64.0),
                                                                                (L.T_BASE[0], L.T_BASE[1], float(L.gz(*L.T_BASE)) + 64.0)]
    drawn = []; shad_near = []; drawn_lod = []; drawn_lod_half = []; drawn_lod_nofade = []; drawn_lod_dbl = []; fam_lod = Counter()
    models_ = np.array([r['model'] for r in ps])
    for e in eyes:
        dd = np.linalg.norm(O - np.array(e), axis=1)
        vis = (dd < 9000.0) & ((fade <= 0) | (dd < fade))
        drawn.append(float(tri[vis].sum())); shad_near.append(float(tri[vis & shadow & (dd < 4000.0)].sum()))
        tl = np.zeros(len(ps)); th_ = np.zeros(len(ps)); t2_ = np.zeros(len(ps))
        for m in set(models_):
            k = models_ == m
            if len(model_lods(m)) < 2: tl[k] = th_[k] = t2_[k] = model_lods(m)[0][1]; continue
            Cw, ms = lod_centres(m, O[k], AN[k], sc[k]); dc = np.linalg.norm(Cw - np.array(e), axis=1)
            tl[k] = lod_tris(m, dc, LOD_UNIT, ms); th_[k] = lod_tris(m, dc, LOD_UNIT_HALF, ms); t2_[k] = lod_tris(m, dc, LOD_UNIT_1440, ms)
        drawn_lod.append(float(tl[vis].sum())); drawn_lod_half.append(float(th_[vis].sum())); drawn_lod_nofade.append(float(tl[dd < 9000.0].sum()))
        drawn_lod_dbl.append(float(t2_[vis].sum()))
        for r, t in zip(np.array(ps)[vis], tl[vis]): fam_lod[re.sub(r'_0\d$', '', short(r['model']))] += t / len(eyes)
    # ov5 fix pass (review 5): helicopters see over every wall: 9 eyes on a 4,000 x 3,000 grid at z 1,500 (the occlude.py heli grid), LODs at
    # 1080p, no occlusion (the ground eyes above have none either)
    heli_eyes = [(x, y, 1500.0) for x in (-4000.0, 0.0, 4000.0) for y in (-3000.0, 0.0, 3000.0)]
    drawn_heli = []
    for e in heli_eyes:
        dd = np.linalg.norm(O - np.array(e), axis=1)
        vis = (dd < 9000.0) & ((fade <= 0) | (dd < fade))
        tl = np.zeros(len(ps))
        for m in set(models_):
            k = models_ == m
            if len(model_lods(m)) < 2: tl[k] = model_lods(m)[0][1]; continue
            Cw, ms = lod_centres(m, O[k], AN[k], sc[k]); tl[k] = lod_tris(m, np.linalg.norm(Cw - np.array(e), axis=1), LOD_UNIT, ms)
        drawn_heli.append(float(tl[vis].sum()))
    fam = Counter(); famn = Counter()
    for r, t in zip(ps, tri):
        k = short(r['model']); k = re.sub(r'_0\d$', '', k); fam[k] += t; famn[k] += 1
    parts = Counter(r['fx'].split('/')[-1] for r in rows if r['cls'] == 'info_particle_system' and r['act'] == '1' and r['o'][2] > L.LOBBY_Z + 1000)
    nwater = sum(1 for c in ents if (c.get('entity_properties').get('classname') == 'func_water'))
    def _meshes(e):
        k = 0
        for ch in (e.get('children') or []):
            if getattr(ch, 'type', '') == 'CMapMesh': k += 1
        return k
    water_pieces = sum(_meshes(c) for c in ents if c.get('entity_properties').get('classname') == 'func_water')
    res = dict(props=len(ps), tris_lod0=int(tri.sum()), tris_single_lod=int(tri[lods <= 1].sum()), shadow_casters=int(shadow.sum()),
               shadow_tris=int(tri[shadow].sum()), faded=int((fade > 0).sum()), faded_tris=int(tri[fade > 0].sum()),
               baked=int(baked.sum()), baked_tris=int(tri[baked].sum()), nonuniform=int(nonuni.sum()), nonuniform_tris=int(tri[nonuni].sum()),
               drawn_tris_avg=int(np.mean(drawn)), drawn_tris_max=int(np.max(drawn)), shadow_tris_near_avg=int(np.mean(shad_near)),
               drawn_lod_avg=int(np.mean(drawn_lod)), drawn_lod_max=int(np.max(drawn_lod)), drawn_lod_per_eye=[int(v) for v in drawn_lod],
               drawn_lod_half_avg=int(np.mean(drawn_lod_half)), drawn_lod_half_max=int(np.max(drawn_lod_half)),
               drawn_lod_nofade_avg=int(np.mean(drawn_lod_nofade)), drawn_lod_nofade_max=int(np.max(drawn_lod_nofade)), lod_unit=LOD_UNIT,
               drawn_lod_1440_avg=int(np.mean(drawn_lod_dbl)), drawn_lod_1440_max=int(np.max(drawn_lod_dbl)), drawn_lod_1440_per_eye=[int(v) for v in drawn_lod_dbl],
               lod_unit_1440=LOD_UNIT_1440, lod_unit_half=LOD_UNIT_HALF, sky_tris=sky_total(),
               top_drawn_lod=[(k, int(v)) for k, v in fam_lod.most_common(12)],
               particles_on=dict(parts), particles_on_total=int(sum(parts.values())), func_water=nwater, water_pieces=water_pieces,
               top=[(k, famn[k], int(v)) for k, v in fam.most_common(12)], unknown_models=unknown,
               drawn_lod_heli_avg=int(np.mean(drawn_heli)), drawn_lod_heli_max=int(np.max(drawn_heli)), drawn_lod_heli_per_eye=[int(v) for v in drawn_heli])
    json.dump(res, open(os.path.join(OUT, 'render_budget.json'), 'w'), indent=1)
    M_ = lambda v: '%.2f M' % (v / 1e6)
    print('10 render budget: %d prop_static, %s triangles at LOD0 (%s in single-LOD models); %d cast sun shadows (%s tris); %d fade (%s); '
          '%d baked (unique, %s); %d non-uniform scale (%s)' % (len(ps), M_(tri.sum()), M_(res['tris_single_lod']), res['shadow_casters'], M_(res['shadow_tris']),
                                                               res['faded'], M_(res['faded_tris']), res['baked'], M_(res['baked_tris']), res['nonuniform'], M_(res['nonuniform_tris'])))
    print('    drawn from 7 eye points (flags, bases; fog end 9,000, fade): avg %s, max %s; shadow casters within 4,000 u: avg %s' % (
        M_(res['drawn_tris_avg']), M_(res['drawn_tris_max']), M_(res['shadow_tris_near_avg'])))
    print('    prop_static triangles in view (no occlusion, no terrain / world meshes, no 3D skybox) with LODs at 1920x1080 (K %g u per threshold '
          'unit x instance scale, to the bounds centre): avg %s, max %s; if fade were ignored: avg %s, max %s' % (
        LOD_UNIT, M_(res['drawn_lod_avg']), M_(res['drawn_lod_max']), M_(res['drawn_lod_nofade_avg']), M_(res['drawn_lod_nofade_max'])))
    print('    at 2560x1440 (K %g): avg %s, max %s; half-height variant (K %g, until the in-game calibration): avg %s, max %s' % (
        LOD_UNIT_1440, M_(res['drawn_lod_1440_avg']), M_(res['drawn_lod_1440_max']), LOD_UNIT_HALF, M_(res['drawn_lod_half_avg']), M_(res['drawn_lod_half_max'])))
    print('    helicopter eyes (9, z 1500, 4000 x 3000 grid; LODs at 1080p, no occlusion): avg %s, max %s' % (M_(res['drawn_lod_heli_avg']), M_(res['drawn_lod_heli_max'])))
    print('    3D skybox (drawn when the sky is in view, one LOD, not in the figures above): %s' % (M_(res['sky_tris']) if res['sky_tris'] else 'not measured (sky_review.py budget failed)'))
    print('    heaviest drawn with LODs (avg per eye): ' + ', '.join('%s %s' % (k, M_(v)) for k, v in res['top_drawn_lod'][:8]))
    print('    always-on particles: %d (%s); func_water %d, render pieces %d (each func_water is its own water pass: not in any triangle figure; '
          'judge it in game, Playtest 7)' % (res['particles_on_total'], ', '.join('%s %d' % kv for kv in parts.most_common()), nwater, water_pieces))
    print('    heaviest: ' + ', '.join('%s %d x = %s' % (k, n, M_(v)) for k, n, v in res['top'][:8]))
    print('    drawn as their own scene object, never merged (round 7 K3; Valve maps 21-244 in all): %d faded props + %d water pieces' % (res['faded'], water_pieces))
    if unknown: print('    not counted (unreadable): ' + ', '.join(short(m) for m in unknown[:10]))
    return res


def draw(rows, PLc, dst, box=None):
    from PIL import Image, ImageDraw
    x0, y0, x1, y1 = box or (-L.MAP_X - 300, -L.MAP_Y - 300, L.MAP_X + 300, L.MAP_Y + 300)
    Wd = 1500; sc = Wd / (x1 - x0); Hd = int((y1 - y0) * sc)
    xs = np.linspace(x0, x1, Wd // 2); ys = np.linspace(y1, y0, Hd // 2)
    X, Y = np.meshgrid(xs, ys)
    Z = L.height(X, Y)
    gy_, gx_ = np.gradient(Z, (y1 - y0) / (Hd // 2), (x1 - x0) / (Wd // 2))
    shade = np.clip(0.75 + 0.9 * (gx_ * 0.5 + gy_ * 0.5), 0.35, 1.2)
    lo, hi = np.percentile(Z, 2), np.percentile(Z, 98)
    t = np.clip((Z - lo) / max(hi - lo, 1), 0, 1)
    rgb = np.stack([70 + 90 * t, 96 + 70 * t, 56 + 50 * t], -1) * shade[..., None]
    rgb[Z < L.WATER_Z] = (60, 96, 130)
    rd, hw = L.road_dist(X, Y); rgb[rd < hw] = rgb[rd < hw] * 0.5 + np.array([150, 120, 80]) * 0.5
    img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8)).resize((Wd, Hd))
    dr = ImageDraw.Draw(img)
    px = lambda x, y: ((x - x0) * sc, (y1 - y) * sc)
    for (sx0, sy0, sx1, sy1, zt) in json.load(open(os.path.join(OUT, 'world_sites.json'))).get('surfaces', []):
        dr.rectangle([px(sx0, sy1), px(sx1, sy0)], outline=(200, 200, 200), fill=(128, 128, 120))
    big = box is not None
    for f in PLc.items:
        m = f['model'].split('/')[-1][:-5]
        if not (x0 <= f['c'][0] <= x1 and y0 <= f['c'][1] <= y1): continue
        c, s = math.cos(f['a']), math.sin(f['a']); hx, hy = f['h']
        poly = [px(f['c'][0] + c * a * hx - s * b * hy, f['c'][1] + s * a * hx + c * b * hy) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        tree = any(k in m for k in ('banyan', 'palm', 'rubber', 'dead_tree', 'bamboo_clump'))
        col = (30, 90, 30) if tree else (230, 200, 120) if 'sandbag' in m else (255, 90, 60) if f.get('name') else (240, 240, 240)
        dr.polygon(poly, outline=col)
        if big and not tree and 'sandbag' not in m and max(hx, hy) * sc > 9: dr.text(poly[0], m[:14], fill=(255, 255, 0))
    for r in rows:
        if r['cls'] == 'info_teleport_destination' and x0 <= r['o'][0] <= x1 and y0 <= r['o'][1] <= y1:
            p = px(r['o'][0], r['o'][1]); dr.ellipse((p[0] - 2, p[1] - 2, p[0] + 2, p[1] + 2), fill=(80, 220, 255))
        if r['cls'] == 'prop_static' and r['solid'] == '0' and big and x0 <= r['o'][0] <= x1 and y0 <= r['o'][1] <= y1:
            p = px(r['o'][0], r['o'][1]); dr.point(p, fill=(120, 230, 120))
    for l, name, c in L.FLAGS:
        p = px(*c); dr.text((p[0] + 6, p[1] - 6), l.upper(), fill=(255, 255, 255))
    img.save(dst); print('plot ->', dst)


if __name__ == '__main__':
    if len(sys.argv) < 2: print(__doc__); sys.exit(2)
    plot = box = None
    if '--plot' in sys.argv:
        i = sys.argv.index('--plot'); plot = sys.argv[i + 1]
        if len(sys.argv) > i + 2 and not sys.argv[i + 2].startswith('--'): box = [float(v) for v in sys.argv[i + 2].split(',')]
    if '--feet' in sys.argv:          # check 2k alone (seconds)
        sys.exit(1 if karst_feet(dmx.DMX.load(sys.argv[1]))[1] else 0)
    sys.exit(main(sys.argv[1], plot, box, '--budget' in sys.argv))
