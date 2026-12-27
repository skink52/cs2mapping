"""Checks docs/CONTRACT.md's promises: every entity name the script looks up exists in the map with the expected class and count,
every model the script sets (and every model on a script-driven entity) is in the addon, every sound event the script triggers is
defined, every HUD id / class the script sends is in the HUD xml / css, and the script / HUD / point_script files are where the map
says. Fails (exit 1) on any MISSING row that docs/CONTRACT.md does not list under "## Known missing", on a script lookup no row
covers (UNLISTED), and on a row whose name no longer appears in the script (STALE). Reads only.

The script is the shipped build src/mg_trenchwarfare.js (src/modules/NN_*.js joined by create/build_script.mjs, config src/build.json);
a build older than its modules is a failure (STALE build), so the names checked are the modules' names.

usage: python tools/check_contract.py [--digest out/digest.json | --vmap V] [--stage DIR] [--addon A] [--game G] [--script JS] [--markdown]
  --digest   the map digest (tools/restage_out.py writes out/digest.json); default: that file, else a fresh digest of --vmap
  --vmap     check this map instead (a fresh digest), e.g. out/mg_trenchwarfare_patched.vmap (step 5) or out/nav_patched_step5.vmap
  --stage    a staging folder (e.g. out/addon): a model on a map entity that is only there counts as OK, "staged, not compiled yet".
             Never for a model the script SetModels on a pawn: that one must be compiled in the game addon (or be the pawn's own
             stock model), because a pawn set to a model the game cannot load is what gave the giant first-person weapons
  --markdown print the tables for docs/CONTRACT.md instead of the plain report (same rows, same statuses)
Defaults: --addon C:/source1/links/content_addons/mg_trenchwarfare, --game C:/source1/links/game_addons/mg_trenchwarfare,
          out/digest.json (the deployed map as restaged), no stage. Level: a read of the files ("untested" in game).
Every SetModel call in the script is checked: there is one (50_roles setModelSafe), and it only gets a model that a tw_uniform_N prop of the
map shows. So a uniform of CONFIG (UNIFORMS, UNIFORMS_OLD) that no map prop shows is NOT YET: the script never sets it, and the old four are
worn instead. A uniform that a prop shows but that is not compiled in the game addon is MISSING. The script holds no list of shop uniforms:
a prop whose model CONFIG does not name is one the server plugin may announce, and gets a row of its own.
"""
import argparse, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
SCRIPT = os.path.join(PROJ, 'src', 'mg_trenchwarfare.js')
CONTRACT = os.path.join(PROJ, 'docs', 'CONTRACT.md')
MAPDIGEST = os.path.normpath(os.path.join(PROJ, '..', '..', 'tools', 'mapdigest.py'))
BUILD = os.path.normpath(os.path.join(PROJ, '..', '..', 'create', 'build_script.mjs'))
TEAMS = ('t', 'ct')


def load_digest(a):
    p = a.digest or os.path.join(PROJ, 'out', 'digest.json')
    if os.path.exists(p) and not a.vmap:
        return json.load(open(p, encoding='utf-8'))
    vmap = a.vmap or os.path.join(a.addon, 'maps', 'mg_trenchwarfare.vmap')
    r = subprocess.run([sys.executable, MAPDIGEST, vmap], capture_output=True, text=True)
    if r.returncode: raise SystemExit('check_contract: mapdigest failed: ' + r.stderr[-400:])
    return json.loads(r.stdout)


def cfg_num(js, key):
    m = re.search(r'\b%s:\s*([0-9.]+)' % key, js)
    if not m: raise SystemExit('check_contract: CONFIG.%s not found in the script' % key)
    return int(float(m.group(1)))


def main():
    ap = argparse.ArgumentParser(description='mg_trenchwarfare contract check (read-only)')
    ap.add_argument('--digest'); ap.add_argument('--vmap')
    ap.add_argument('--addon', default='C:/source1/links/content_addons/mg_trenchwarfare')
    ap.add_argument('--game', default='C:/source1/links/game_addons/mg_trenchwarfare')
    ap.add_argument('--stage', help='staging folder searched for map-entity models not yet deployed (never for SetModel models)')
    ap.add_argument('--markdown', action='store_true')
    ap.add_argument('--script', default=SCRIPT, help='the script to check (default src/mg_trenchwarfare.js)')
    a = ap.parse_args()
    js = open(a.script, encoding='utf-8').read()
    d = load_digest(a)
    ents = d['entities']
    by_name = {}
    for e in ents:
        if e.get('name'): by_name.setdefault(e['name'], []).append(e)
    CREWS, POOL, STEPS = cfg_num(js, 'CREWS'), cfg_num(js, 'POOL'), cfg_num(js, 'TARGET_STEPS')
    rows = {'entity': [], 'model': [], 'sound': [], 'hud': [], 'file': [], 'console': []}
    problems = []

    def row(kind, key, status, cls='', count='', who='', note=''):
        rows[kind].append(dict(key=key, status=status, cls=cls, count=count, who=who, note=note))

    # ---------------------------------------------------------------- entities
    def fam(prefix_re, lo=1, hi=None):           # open-ended numbered family per team: <prefix><tg>_N
        out = {}
        for tg in TEAMS:
            rx = re.compile(prefix_re.replace('<tg>', tg) + r'(\d+)$')
            out[tg] = sorted((n for n in by_name if rx.match(n)), key=lambda n: int(rx.match(n).group(1)))
        return out

    def ent_row(key, tokens, cls, names, who, note='', expect=None):
        """names: the exact names expected (list), or {tg: [found names]} for an open family with expect=(lo, hi) per team"""
        for t in tokens:
            if t not in js: problems.append('STALE row %s: %r is not in the script' % (key, t))
        if isinstance(names, dict):
            got = {tg: [n for n in names[tg] if any(e['class'] == cls for e in by_name[n])] for tg in TEAMS}
            lo, hi = expect
            ok = all(lo <= len(got[tg]) <= hi for tg in TEAMS) and all(len(got[tg]) == len(names[tg]) for tg in TEAMS)
            count = ' / '.join('%d' % len(got[tg]) for tg in TEAMS) + ' (t / ct; script reads 1..%d)' % hi
        else:
            have = [n for n in names if n in by_name and any(e['class'] == cls for e in by_name[n])]
            wrong = [n for n in names if n in by_name and n not in have]
            dup = sum(len(by_name[n]) for n in have)
            ok = len(have) == len(names)
            count = '%d of %d' % (len(have), len(names)) + (' (%d entities)' % dup if dup != len(have) else '')
            if wrong: note = (note + '; ' if note else '') + 'wrong class: ' + ', '.join('%s=%s' % (n, by_name[n][0]['class']) for n in wrong[:3])
        row('entity', key, 'OK' if ok else 'MISSING', cls, count, who, note)

    per_team = lambda f: [f(tg) for tg in TEAMS]
    flat = lambda xs: [y for x in xs for y in x]
    crew = lambda fmt: flat(per_team(lambda tg: [fmt % (tg, k) for k in range(1, CREWS + 1)]))
    pool = lambda p: ['%s%d' % (p, i) for i in range(1, POOL + 1)]
    planes = fam(r'tw_plane_<tg>_')
    tags = flat([[n[len('tw_plane_'):] for n in planes[tg]] for tg in TEAMS])
    per_plane = lambda fmt: [fmt % t for t in tags]

    ent_row('trench_<tg>_N', ['"trench_"'], 'info_teleport_destination', fam(r'trench_<tg>_'), 'make_map.py',
            'infantry posts (deploy, and the bot leash: a post 400+ u from a closed blocker)', expect=(1, 64))
    ent_row('heal_<tg>_N', ['"heal_"'], 'info_target', fam(r'heal_<tg>_'), 'make_map.py', 'dressing stations', expect=(1, 16))
    ent_row('plane_<tg>_N', ['"plane_"'], 'info_teleport_destination', fam(r'plane_<tg>_'), 'make_map.py', 'air-spawn points', expect=(1, 16))
    ent_row('tw_plane_<tg>_N', ['"tw_plane_"'], 'prop_dynamic', planes, 'make_map.py', 'the aircraft (CT SPAD VII, T Dr.I)', expect=(1, 16))
    ent_row('tw_prop_<tg>_N', ['"tw_prop_"'], 'prop_dynamic', per_plane('tw_prop_%s'), 'patch_vmap.py (make_map.py since)', 'propeller, one per aircraft')
    if any(n.startswith('tw_prop_spin_') for n in by_name):      # 23 Dec 2026, tools/patch_planes.py (chain stage 9v_planes); a map without them keeps the solid airscrew
        ent_row('tw_prop_spin_<tg>', ['"tw_prop_spin_"'], 'prop_dynamic', ['tw_prop_spin_%s' % tg for tg in TEAMS], 'patch_planes.py', '20_points propModels: the blurred airscrew each hidden prop shows = loaded; set on tw_prop_<tg>_N in flight')
    ent_row('tw_bomb_<tg>_N_1..2', ['"tw_bomb_"'], 'prop_dynamic', flat([per_plane('tw_bomb_%%s_%d' % k) for k in (1, 2)]), 'make_map.py', '2 per aircraft')
    ent_row('tw_tracer_<tg>_N_1..6', ['"tw_tracer_"'], 'prop_dynamic', flat([per_plane('tw_tracer_%%s_%d' % k) for k in range(1, 7)]), 'make_map.py', '6 per aircraft')
    ent_row('tw_bombsight_<tg>_N', ['"tw_bombsight_"'], 'prop_dynamic', per_plane('tw_bombsight_%s'), 'make_map.py', '')
    ent_row('tw_gunsight_<tg>_N', ['"tw_gunsight_"'], 'prop_dynamic', per_plane('tw_gunsight_%s'), 'make_map.py', '')
    for k in ('eng', 'gun', 'gun2', 'gun3'):
        ent_row('tw_plane_%s_<tg>_N' % k, ['"%s"' % k, '"tw_plane_"'], 'point_soundevent', per_plane('tw_plane_' + k + '_%s'), 'make_map.py',
                'SetSourceEntity to the aircraft; ' + ('StartSound/StopSound (engine loop)' if k == 'eng' else 'StartSound per burst'))
    ent_row('tw_plane_smoke_<tg>_N', ['"tw_plane_smoke_"'], 'info_particle_system', per_plane('tw_plane_smoke_%s'), 'make_map.py', 'damage smoke Start/Stop')
    ent_row('mortarpit_<tg>_K', ['"mortarpit_"'], 'info_target', crew('mortarpit_%s_%d'), 'make_map.py', 'tube position, K = 1..CREWS (%d)' % CREWS)
    ent_row('mortarcrew_<tg>_K_a', ['"mortarcrew_"'], 'info_teleport_destination', crew('mortarcrew_%s_%d_a'), 'make_map.py', 'seat a: plotting table')
    ent_row('mortarcrew_<tg>_K_b', ['"mortarcrew_"'], 'info_teleport_destination', crew('mortarcrew_%s_%d_b'), 'make_map.py', 'seat b: ammunition box')
    ent_row('tw_launch_snd_<tg>_K', ['"tw_launch_snd_"'], 'point_soundevent', crew('tw_launch_snd_%s_%d'), 'make_map.py', 'StartSound on firing')
    ent_row('tw_launch_fx_<tg>_K', ['"tw_launch_fx_"'], 'info_particle_system', crew('tw_launch_fx_%s_%d'), 'make_map.py', 'Stop/Start on firing')
    ent_row('mortar_<tg>_K', ['"mortar_"'], 'prop_dynamic', crew('mortar_%s_%d'), 'patch_world_1.py (step 5; prop_static in the deployed map)',
            'looked up per round; SetAnimation fire by ent.FireInput when present (fireMortar), and the fallback for a missing mortarpit_')
    for p, cls, inp in (('tw_boom_fx_', 'info_particle_system', 'Stop/Start'), ('tw_dirt_fx_', 'info_particle_system', 'Stop/Start'),
                        ('tw_boom_snd_', 'point_soundevent', 'StartSound'), ('tw_whistle_snd_', 'point_soundevent', 'StartSound'),
                        ('tw_shake_', 'env_shake', 'StartShake')):
        ent_row(p + '1..%d' % POOL, ['"%s"' % p], cls, pool(p), 'make_map.py', 'effect pool (POOL %d), Teleport + %s' % (POOL, inp))
    ent_row('tw_hud', ['"tw_hud"'], 'custom_hud_layout', ['tw_hud'], 'make_map.py', 'CONFIG.HUD')
    nh = cfg_num(js, 'HUD_COPIES')
    if nh and nh > 1:
        ent_row('tw_hud2..%d' % nh, ['HUD_COPIES'], 'custom_hud_layout', ['tw_hud%d' % k for k in range(2, nh + 1)], 'patch_hud.py (chain 8h_hud)',
                'layout copies: every slot has its own (40_hud hudOf); CS2 packs each layout into ~16 KB')
    # the sounds wired on 12 Nov 2026 (tools/patch_sounds.py; not in the deployed map: Known missing until that map is deployed)
    ent_row('tw_whistle_attack', ['"tw_whistle_attack"'], 'point_soundevent', ['tw_whistle_attack'], 'patch_sounds.py',
            'StartSound LOBBY_RESPAWN after each round start (75_front tickWhistle); fired only when it exists')
    nd = cfg_num(js, 'EMITTERS')
    ent_row('tw_plane_dive_1..%d' % nd, ['"tw_plane_dive_"'], 'point_soundevent', ['tw_plane_dive_%d' % i for i in range(1, nd + 1)], 'patch_sounds.py',
            'pool of CONFIG.AIR.DIVE.EMITTERS (%d): SetSourceEntity to a diving aircraft, StartSound; StopSound when its flight ends (60_air diveSound / diveStop)' % nd)
    tins = ['tw_rain_tin_%s_%d' % (tg, k) for tg in TEAMS for k in (1, 2, 3)]
    rconn = {(c[0], c[1], c[2]) for e in by_name.get('tw_rain', []) for c in (e.get('out') or [])}
    unwired = [n for n in tins if n in by_name and not {('OnUser1', n, 'StartSound'), ('OnUser2', n, 'StopSound')} <= rconn]
    ent_row('tw_rain_tin_<tg>_1..3', [], 'point_soundevent', tins, 'patch_sounds.py',
            'not looked up by the script: the rain relay tw_rain (patch_terrain) OnUser1 StartSound / OnUser2 StopSound, one per dressing-station shelter'
            + ('; NOT WIRED from tw_rain: ' + ', '.join(unwired) if unwired else ''))
    if unwired: rows['entity'][-1]['status'] = 'MISSING'
    beds = ['tw_rain_bed_%d' % k for k in range(1, 13)]
    bunwired = [n for n in beds if n in by_name and not {('OnUser1', n, 'StartSound'), ('OnUser2', n, 'StopSound')} <= rconn]
    ent_row('tw_rain_bed_1..12', [], 'point_soundevent', beds, 'patch_sounds.py',
            'not looked up by the script: tw.amb.rain over the field, the rain relay OnUser1 StartSound / OnUser2 StopSound'
            + ('; NOT WIRED from tw_rain: ' + ', '.join(bunwired) if bunwired else ''))
    if bunwired: rows['entity'][-1]['status'] = 'MISSING'
    ent_row('tw_rain', ['"tw_rain"'], 'logic_relay', ['tw_rain'], 'patch_terrain.py',
            '75_front planRain / tickRain (CONFIG.RAIN): FireUser1 starts the rain (tw_rain_0_0, tools/p_rain.py), the tins and the beds, FireUser2 stops them')
    # star shells (10 Dec 2026, tools/patch_flares.py, chain stage 8f_flares): Known missing until that map is deployed
    ent_row('tw_flare_1..4', ['"tw_flare_"'], 'info_particle_system', ['tw_flare_%d' % k for k in range(1, 5)], 'patch_flares.py',
            '77_flares: Teleport each tick of a flight, Start / Stop; a rig needs both its particle and its light; none = no star shells')
    ent_row('tw_flare_light_1..4', ['"tw_flare_light_"'], 'light_omni2', ['tw_flare_light_%d' % k for k in range(1, 5)], 'patch_flares.py',
            '77_flares: Teleport with the particle, Enable / Disable, SetBrightnessScale (ignite, flicker, fade); dynamic, shadowed')
    ent_row('tw_flare_pop_1..4', ['"tw_flare_pop_"'], 'point_soundevent', ['tw_flare_pop_%d' % k for k in range(1, 5)], 'patch_flares.py',
            '77_flares flareLaunch: Teleport to the trench, StartSound (tw.flare_pop); optional: none = a silent launch')
    ent_row('tw_flare_burn_1..4', ['"tw_flare_burn_"'], 'point_soundevent', ['tw_flare_burn_%d' % k for k in range(1, 5)], 'patch_flares.py',
            '77_flares flareFly: SetSourceEntity tw_flare_N + StartSound at ignition, StopSound at the end (tw.flare_burn); optional')
    for u in ('woodsopen', 'undergroundopen'):
        ent_row(u, ['"%s"' % u], 'prop_dynamic', [u], 'the user (blockers), made prop_dynamic by patch_unlocks.py',
                'Entities.FindByName (both); Remove + effects when the area opens (CONFIG.UNLOCKS); positions: the bot leash and the bots\' sap-head / ladder posts')
    ent_row('tw_script', [], 'point_script', ['tw_script'], 'make_map.py', 'runs the script (not looked up by it)')
    # the player models of CONFIG: soldierModel(slug) = models/tw/players/<slug>/<slug>.vmdl
    def slugs(key):
        m = re.search(r'\b%s:\s*\{(.*?)\n?\s*\},?\n' % key, js, re.S)
        return re.findall(r'"([a-z][a-z0-9]*(?:_[a-z0-9]+)+)"', m.group(1)) if m else []
    soldiers = {'CONFIG.UNIFORMS': slugs('UNIFORMS'), 'CONFIG.UNIFORMS_OLD': slugs('UNIFORMS_OLD')}
    look_props = sorted((n for n in by_name if re.match(r'tw_uniform_\d+$', n)), key=lambda n: int(n[11:]))
    nu = len(look_props)
    # gas shells (10 Dec 2026, tools/patch_gas.py, chain stage 8g_gas)
    ent_row('tw_gas_1..4', ['"tw_gas_"'], 'info_particle_system', ['tw_gas_%d' % k for k in range(1, 5)], 'patch_gas.py',
            '79_gas: Teleport with the cloud, Start / Stop (particles/tw/tw_gas.vpcf); none = the clouds still hurt, unseen')
    ent_row('tw_gas_snd_1..4', ['"tw_gas_snd_"'], 'point_soundevent', ['tw_gas_snd_%d' % k for k in range(1, 5)], 'patch_gas.py',
            '79_gas gasStart: Teleport to the burst, StartSound (tw.gas_alarm); optional')
    ent_row('tw_mist', ['"tw_mist"', '"tw_mist_low"'], 'env_gradient_fog', ['tw_mist_low' if 'tw_mist_low' in by_name else 'tw_mist'], 'patch_fog_2.py',
            '74_weather tickWeather: SetFogColor / MaxOpacity / Start / EndDistance (dawn mist, dusk); none = every round keeps the night fog')
    # distant gun flashes (11 Dec 2026, tools/patch_dress.py, chain stage 8d_dress)
    ent_row('tw_gunflash_<ct|t>_1..6', ['"tw_gunflash_"'], 'info_particle_system', ['tw_gunflash_%s_%d' % (tg, k) for tg in ('ct', 't') for k in range(1, 7)],
            'patch_dress.py', '74_weather tickGuns: Start / delayed Stop in the dark (particles/tw/tw_gunflash.vpcf); none = no flashes')
    ent_row('tw_gunflash_snd_<ct|t>', ['"tw_gunflash_snd_"'], 'point_soundevent', ['tw_gunflash_snd_ct', 'tw_gunflash_snd_t'], 'patch_dress.py',
            '74_weather tickGuns: StartSound (tw.gunflash_boom) a second after a ripple; optional')
    nmax = int((re.search(r'UNIFORM_PROPS = (\d+)', js) or [0, 0])[1])
    ent_row('tw_uniform_1..%d' % max(nu, 1), ['"tw_uniform_"'], 'prop_dynamic', ['tw_uniform_%d' % i for i in range(1, max(nu, 1) + 1)], 'patch_uniforms.py',
            '20_points readUniforms: the model each hidden prop shows = the player models this map has loaded; no other is ever set on a pawn')
    if nu > nmax: problems.append('%d tw_uniform_N props, but the script reads only %d (UNIFORM_PROPS)' % (nu, nmax))
    lob = {c: d['summary']['by_class'].get(c, 0) for c in ('info_player_terrorist', 'info_player_counterterrorist')}
    row('entity', 'info_player_terrorist / _counterterrorist', 'OK' if all(lob.values()) else 'MISSING', 'spawns',
        '%d / %d' % tuple(lob.values()), 'make_map.py', 'lobby spawns (the script teleports from there; not looked up)')

    # every literal a lookup starts with must be some row's token
    tokens = set()
    known_tok = set(re.findall(r'"([A-Za-z_0-9]+)"', ' '.join(
        ['"trench_" "heal_" "plane_" "tw_plane_" "tw_prop_" "tw_prop_spin_" "tw_bomb_" "tw_tracer_" "tw_bombsight_" "tw_gunsight_" "tw_plane_eng_" "tw_plane_gun_"',
         '"tw_plane_smoke_" "mortarpit_" "mortar_" "mortarcrew_" "tw_launch_snd_" "tw_launch_fx_" "tw_boom_fx_" "tw_dirt_fx_"',
         '"tw_boom_snd_" "tw_whistle_snd_" "tw_shake_" "tw_hud" "tw_whistle_attack" "tw_plane_dive_" "tw_rain" "tw_flare_" "tw_flare_light_" "tw_flare_pop_" "tw_flare_burn_" "tw_gas_" "tw_gas_snd_" "tw_gunflash_" "tw_gunflash_snd_" "tw_mist" "tw_mist_low" "tw_uniform_"'])))
    for m in re.finditer(r'(?:FindEntityByName|FindEntitiesByName|FindByName|\bbyName|findList|\bent|\bfire)\(\s*"([^"]+)"', js):
        tokens.add(m.group(1))
    for t in sorted(tokens - known_tok):
        problems.append('UNLISTED script lookup "%s..." (add a row for it)' % t)
    if 'byName(nm + i)' in js or 'FindEntityByName(nm + i)' in js:
        arr = re.search(r'for \(const nm of \[([^\]]+)\]\)', js)
        for t in re.findall(r'"([^"]+)"', arr.group(1) if arr else ''):
            if t not in known_tok: problems.append('UNLISTED pool lookup "%s"' % t)

    # ---------------------------------------------------------------- models
    def mdl_status(m):
        c = os.path.exists(os.path.join(a.addon, m)); g = os.path.exists(os.path.join(a.game, m + '_c'))
        return c, g
    def staged(m): return bool(a.stage) and os.path.exists(os.path.join(a.stage, m))
    # SetModel on a pawn: one call, in setModelSafe, and what reaches it went through modelLoaded (a map prop shows it) or is a pack model
    # the server plugin loads itself (36_shop shopWhy)
    calls = re.findall(r'\.SetModel\(([^)]*)\)', js)
    blur = 'on ? ac.blurModel : ac.restModel'      # an airscrew's own two models, both shown by a prop of the map (20_points propModels), never a pawn's
    if [c for c in calls if c != blur] != ['m'] or calls.count(blur) > 1 or 'function setModelSafe(pawn, m)' not in js: problems.append('UNCHECKED SetModel(%s): only setModelSafe may set a model' % ', '.join(calls))
    if '.filter(modelLoaded)' not in js: problems.append('STALE: normalUniforms() no longer filters by modelLoaded')
    if '!modelLoaded(it.model)' not in js: problems.append('STALE: shopWhy() no longer asks modelLoaded for an announced uniform of this map')
    if re.search(r'\bITEMS\s*[:=]', js): problems.append('a list of shop items in the script: the server plugin has the only one')
    for key in soldiers:
        if not soldiers[key]: problems.append('STALE: %s not found / no models in it' % key)
    for m, key in sorted(('models/tw/players/%s/%s.vmdl' % (g, g), k) for k in soldiers for g in set(soldiers[k])):
        c, g = mdl_status(m)
        pre = [n for n in look_props if any((e.get('keys') or {}).get('model') == m for e in by_name[n])]
        stale = c and g and os.path.getmtime(os.path.join(a.addon, m)) > os.path.getmtime(os.path.join(a.game, m + '_c'))
        old = key == 'CONFIG.UNIFORMS_OLD' and not any('/%s.vmdl' % x in str((e.get('keys') or {}).get('model')) for x in soldiers['CONFIG.UNIFORMS'] for n in look_props for e in by_name[n])
        row('model', m, ('OK' if c and g else 'MISSING') if pre else 'MISSING' if old else 'NOT YET', 'SetModel (%s)' % key, '',
            'tools/soldiers.py (+ arms tools)' if key == 'CONFIG.UNIFORMS_OLD' else 'separate work', 'content %s, game vmdl_c %s%s, precache %s' % (
                'yes' if c else 'NO', 'yes' if g else 'NO', ' (older than the .vmdl: recompile)' if stale else '', ', '.join(pre) or 'none: never set'))
    known = {'models/tw/players/%s/%s.vmdl' % (g, g) for k in soldiers for g in soldiers[k]}
    for n in look_props:                                     # models only the server plugin names
        for m in sorted({str((e.get('keys') or {}).get('model')) for e in by_name[n]} - known):
            c, g = mdl_status(m); path = m.startswith(('models/player/tw/', 'models/tw/players/')); new = staged(m) and not (c and g)      # staged: the deploy brings it, the forced compile after it makes it; --check afterwards has no stage
            row('model', m, 'OK' if (c and g or new) and path else 'MISSING', 'SetModel when the server plugin announces it', '', 'separate work', 'content %s, game vmdl_c %s, precache %s%s' % (
                'yes' if c else 'staged' if new else 'NO', 'yes' if g else 'compile after the deploy' if new else 'NO', n, '' if path else ': not under models/player/tw/, so the plugin never announces it'))
    for m in sorted(set(re.findall(r'"(models/[^"]+\.vmdl)"', js))):
        c, g = mdl_status(m)
        pre = [e.get('name', '#%d' % e['i']) for e in ents if (e.get('keys') or {}).get('model') == m]
        stale = c and g and os.path.getmtime(os.path.join(a.addon, m)) > os.path.getmtime(os.path.join(a.game, m + '_c'))
        ok = c and g and pre
        row('model', m, 'OK' if ok else 'MISSING', 'script literal', '', '',
            'content %s, game vmdl_c %s%s, precache %s' % ('yes' if c else 'NO', 'yes' if g else 'NO', ' (older than the .vmdl: recompile)' if stale else '',
                                                         ', '.join(pre) or 'NONE'))
    driven = {}
    rx = re.compile(r'^(tw_plane_(t|ct)_\d+|tw_prop_.*|tw_bomb_.*|tw_tracer_.*|tw_bombsight_.*|tw_gunsight_.*|woodsopen|undergroundopen|mortar_(t|ct)_\d+)$')
    for e in ents:
        m = (e.get('keys') or {}).get('model')
        if m and e.get('name') and rx.match(e['name']): driven.setdefault(m, set()).add(re.sub(r'_(t|ct)_\d+(_\d+)?$', '_<tg>_N', e['name']))
    for m in sorted(driven):
        c, g = mdl_status(m)
        st = not (c and g) and staged(m)
        row('model', m, 'OK' if (c and g) or st else 'MISSING', 'on ' + ', '.join(sorted(driven[m])), '', 'map (prop_dynamic model key)',
            ('staged in %s, not compiled yet' % a.stage) if st else 'content %s, game vmdl_c %s' % ('yes' if c else 'NO', 'yes' if g else 'NO'))

    # ---------------------------------------------------------------- sounds
    vs = os.path.join(a.addon, 'soundevents', 'soundevents_addon.vsndevts')
    vtext = open(vs, encoding='utf-8', errors='replace').read() if os.path.exists(vs) else ''
    svs = os.path.join(a.stage, 'soundevents', 'soundevents_addon.vsndevts') if a.stage else ''
    stext = open(svs, encoding='utf-8', errors='replace').read() if svs and os.path.exists(svs) else ''
    snd_ents = {}
    srx = re.compile(r'^(tw_plane_(eng|gun|gun2|gun3)_(t|ct)_\d+|tw_launch_snd_.*|tw_boom_snd_\d+|tw_whistle_snd_\d+|tw_whistle_attack|tw_plane_dive_\d+|tw_rain_tin_(t|ct)_\d+|tw_rain_bed_\d+)$')
    for e in ents:
        sn = (e.get('keys') or {}).get('soundName')
        if sn and e.get('name') and srx.match(e['name']): snd_ents.setdefault(sn, set()).add(re.sub(r'_(t|ct)_\d+$|_\d+$', '_N', e['name']))
    for sn in sorted(snd_ents):
        evrx = r'^\s*"?%s"?\s*=\s*\n?\s*\{(.*?)\n\t\}' % re.escape(sn)
        m = re.search(evrx, vtext, re.S | re.M)
        sm = None if m else re.search(evrx, stext, re.S | re.M)      # --stage: an event only staged (not deployed yet)
        if not m and not sm:
            row('sound', sn, 'MISSING', '', '', 'tools/sounds.py', 'not defined in soundevents_addon.vsndevts%s; on %s' % (
                ' (nor in the staged one)' if a.stage else '', ', '.join(sorted(snd_ents[sn]))))
            continue
        files = re.findall(r'"(sounds/[^"]+\.vsnd)"', (m or sm).group(1))
        own = [f for f in files if f.startswith('sounds/tw/')]
        if m:
            lost = [f for f in own if not any(os.path.exists(os.path.join(a.addon, f[:-5] + x)) for x in ('.wav', '.mp3'))
                    or not os.path.exists(os.path.join(a.game, f + '_c'))]
        else:
            lost = [f for f in own if not any(os.path.exists(os.path.join(a.stage, f[:-5] + x)) for x in ('.wav', '.mp3'))]
        stock = [f for f in files if f not in own]
        row('sound', sn, 'MISSING' if lost else 'OK', '', '', 'tools/sounds.py', '%son %s; own files %s%s%s' % (
            '' if m else 'staged in %s, not compiled yet; ' % a.stage, ', '.join(sorted(snd_ents[sn])), ', '.join(os.path.basename(f) for f in own) or 'none',
            ('; MISSING ' + ', '.join(lost)) if lost else '', ('; %d stock vsnd (not checked offline)' % len(stock)) if stock else ''))
    g_vs = os.path.exists(os.path.join(a.game, 'soundevents', 'soundevents_addon.vsndevts_c'))
    row('file', 'soundevents/soundevents_addon.vsndevts', 'OK' if vtext and g_vs else 'MISSING', '', '', 'tools/sounds.py',
        'content %s, game vsndevts_c %s' % ('yes' if vtext else 'NO', 'yes' if g_vs else 'NO'))

    # ---------------------------------------------------------------- HUD
    hud_root = a.stage if a.stage and os.path.isfile(os.path.join(a.stage, 'panorama', 'layout', 'custom_game', 'mg_trenchwarfare.xml')) else a.addon
    xmlp = os.path.join(hud_root, 'panorama', 'layout', 'custom_game', 'mg_trenchwarfare.xml')   # --stage: the HUD that will be deployed
    cssp = os.path.join(hud_root, 'panorama', 'styles', 'custom_game', 'mg_trenchwarfare.css')
    xml = open(xmlp, encoding='utf-8').read() if os.path.exists(xmlp) else ''
    css = open(cssp, encoding='utf-8').read() if os.path.exists(cssp) else ''
    xids = set(re.findall(r'\bid="([^"]+)"', xml))
    ids = {i for m in re.finditer(r'(tw_\w+): \["(tw_\w+)", "(tw_\w+)", new Set', js) for i in m.groups()}      # the title pictures (hudTitle)
    for m in re.finditer(r'\b(hText|hClass|hSwap|placeMarker)\(p, ("[^"]+")(\s*\+\s*[^,]+)?,', js):
        base = m.group(2).strip('"')
        if not m.group(3): names = [base]
        elif base == 'tw_info_l': names = ['tw_info_l%d' % k for k in range(1, 6)]
        elif base == 'tw_imp': names = ['tw_imp%d' % k for k in range(3)]
        elif base == 'tw_spot':                                  # 76_spot drawSpots: CONFIG.SPOT.MARKS markers
            mk = re.search(r'\bSPOT:\s*\{[^}]*\bMARKS:\s*(\d+)', js)
            if not mk: problems.append('STALE: CONFIG.SPOT.MARKS not found for tw_spot0..'); continue
            names = ['tw_spot%d' % k for k in range(int(mk.group(1)))]
        else: problems.append('UNLISTED dynamic HUD id %s%s' % (m.group(2), m.group(3))); continue
        if m.group(1) == 'placeMarker': names = names + [n + 'y' for n in names]
        ids.update(names)
    if 'hStep(p, id + "y"' not in js: problems.append('STALE: placeMarker no longer adds the "<id>y" panel')
    if 'placeMarker(p, "tw_imp" + i' in js and 'for (let i = 0; i < 3; i++)' not in js: problems.append('STALE: tw_imp0..2 range changed')
    # 40_hud HUD_KIDS: the texts of each panel group, cleared while the group is hidden; a text missing from it would stay packed (and the
    # group's texts sent while hidden would never show)
    kids_js = re.search(r'const HUD_KIDS = \{(.*?)\n\};', js, re.S)
    if xml and kids_js:
        want_k = {}
        for gm in re.finditer(r'(tw_\w+):\s*\[([^\]]*)\]', kids_js.group(1)): want_k[gm.group(1)] = re.findall(r'"([^"]+)"', gm.group(2))
        import xml.etree.ElementTree as ET
        try:
            scr = ET.fromstring(xml).find('.//Panel[@class="Screen"]')
            have_k = {g.get('id'): [e.get('id') for e in g.iter() if e.get('text') == '{s:v}'] for g in scr if g.get('id')}
            have_k = {k: v for k, v in have_k.items() if v}
            bad = sorted(set(have_k) ^ set(want_k)) + sorted(k for k in have_k if k in want_k and sorted(have_k[k]) != sorted(want_k[k]))
            row('hud', 'HUD_KIDS (texts per panel group)', 'MISSING' if bad else 'OK', '', '%d groups' % len(have_k), '40_hud.js', ('differs from the xml: ' + ', '.join(bad)) if bad else 'matches the xml')
            if bad: problems.append('HUD_KIDS in 40_hud.js differs from the layout: ' + ', '.join(bad))
        except ET.ParseError as e:
            problems.append('layout xml does not parse: %s' % e)
    miss = sorted(ids - xids)
    row('hud', 'panel ids the script sends (%d)' % len(ids), 'MISSING' if miss else 'OK', '', '%d of %d in the xml' % (len(ids) - len(miss), len(ids)),
        'tools/tw_hud.py + tw_cockpit.py', ('missing: ' + ', '.join(miss)) if miss else ', '.join(sorted(ids)))
    has_cls = lambda c: re.search(r'\.%s(?![\w-])' % re.escape(c), css) is not None
    classes = set(re.findall(r'hClass\(p, [^,]+, "([^"]+)"', js)) | set(re.findall(r'"(mc?t)"', js))   # literal classes + the sight map picture
    fams = []
    # 27 Dec 2026: a step is a pair of classes, <ax>h<coarse> and <ax>l<fine> (40_hud hStep, HSTEP), and one css rule reads both
    hs = re.search(r'const HSTEP = \{([^}]*)\}', js); hs = dict((k, int(v)) for k, v in re.findall(r'(\w+): (\d+)', hs.group(1))) if hs else {}
    grid = re.search(r'SIGHT_HUD: \{[^}]*?NX: (\d+), NY: (\d+)', js)
    for ax, n, what in (('a', 72, 'needle turned in 5-degree steps'), ('x', STEPS, 'marker x (TARGET_STEPS)'), ('y', STEPS, 'marker y (TARGET_STEPS)'),
                        ('gx', 2 * int(grid.group(1)) + 1 if grid else 0, 'sight x (SIGHT_HUD)'), ('gy', 2 * int(grid.group(2)) + 1 if grid else 0, 'sight y (SIGHT_HUD)')):
        if ax not in hs or not n or not re.search(r'hStep\(p, [^,]+, "%s", ' % ax, js): problems.append('STALE: step class family %s changed' % ax); continue
        lack = [i for i in range(n) if not re.search(r'\.%sh%d\.%sl%d(?![\w-])' % (ax, i // hs[ax], ax, i % hs[ax]), css)]
        row('hud', 'steps %s 0 .. %d (.%sh .%sl)' % (ax, n - 1, ax, ax), 'MISSING' if lack else 'OK', '', '%d of %d' % (n - len(lack), n), 'tools/tw_hud.py', what + (('; missing ' + str(lack[:6])) if lack else ''))
    for c in sorted(classes):
        row('hud', 'class .%s' % c, 'OK' if has_cls(c) else 'MISSING', '', '', 'tools/tw_hud.py', 'in the css' if has_cls(c) else 'not in the css')
    for p, n, what in fams:
        lack = [p + str(i) for i in range(n) if not has_cls(p + str(i))]
        row('hud', 'classes .%s0 .. .%s%d' % (p, p, n - 1), 'MISSING' if lack else 'OK', '', '%d of %d' % (n - len(lack), n), 'tools/tw_hud.py',
            what + (('; missing ' + ', '.join(lack[:6])) if lack else ''))
    hudents = by_name.get('tw_hud', [])
    lay = (hudents[0].get('keys') or {}).get('layout', '') if hudents else ''
    want = 'panorama/layout/custom_game/mg_trenchwarfare.vxml'
    g_x = os.path.exists(os.path.join(a.game, want + '_c')); g_c = os.path.exists(os.path.join(a.game, 'panorama/styles/custom_game/mg_trenchwarfare.vcss_c'))
    row('file', want, 'OK' if lay == want and xml and css and g_x and g_c else 'MISSING', '', '', 'tools/tw_hud.py',
        'tw_hud layout key %s; content xml %s, css %s; game vxml_c %s, vcss_c %s' % (lay or 'NONE', 'yes' if xml else 'NO', 'yes' if css else 'NO',
                                                                               'yes' if g_x else 'NO', 'yes' if g_c else 'NO'))
    sc = by_name.get('tw_script', [])
    cs = (sc[0].get('keys') or {}).get('cs_script', '') if sc else ''
    src_ok = cs.endswith('.vjs') and os.path.exists(os.path.join(a.addon, cs[:-4] + '.js'))
    same = src_ok and open(os.path.join(a.addon, cs[:-4] + '.js'), encoding='utf-8').read().replace('\r\n', '\n') == js.replace('\r\n', '\n')
    g_s = cs and os.path.exists(os.path.join(a.game, cs + '_c'))
    row('file', cs or 'maps/scripts/mg_trenchwarfare.vjs', 'OK' if src_ok and g_s else 'MISSING', '', '', 'src/mg_trenchwarfare.js (build of src/modules)',
        'tw_script cs_script key; content .js %s (%s src/), game vjs_c %s' % ('yes' if src_ok else 'NO', 'same as' if same else 'DIFFERS from', 'yes' if g_s else 'NO'))

    # ---------------------------------------------------------------- console
    cv = re.search(r'CVARS:\s*\[(.*?)\]', js, re.S)
    for c in re.findall(r'"([^"]+)"', cv.group(1) if cv else ''):
        row('console', c, 'OK', '', '', 'script OnActivate', 'CONFIG.CVARS')
    # no bots by default and none kicked or filled by the map (skink52, 23 Dec 2026)
    i = js.find('function botsAtStart('); act = js[i:js.find('\n}', i)] if i >= 0 else ''; bc = re.search(r'\n  BOTS:.*?CVARS:\s*\[(.*?)\]', js, re.S)
    if '"bot_quota_mode normal"' in act and '"bot_quota 0"' in act and js.count('botsAtStart(') == 2 and 'bot_kick' not in re.sub(r'//.*', '', js):
        for c in ('bot_quota_mode normal', 'bot_quota 0'): row('console', c, 'OK', '', '', 'script OnActivate', "takes back the bots of CS2's game modes; a number the server set with bot_quota_mode normal stays (not 10)")
    else: problems.append('STALE: the map start no longer takes back CS2\'s own bots (botsAtStart), or the script kicks bots')
    for c in re.findall(r'"([^"]+)"', bc.group(1) if bc else ''):
        row('console', c, 'OK', '', '', 'script, once the first bot is there', "works in the unpacked addon; not on Valve's workshop_cvar_whitelist.txt: refused in an uploaded map, a server plugin must set it there")
    if '"echo "' in js: row('console', 'echo tw_evt <slot> <op> [args]', 'OK', '', '', 'script srvSend()', '35_server: lines for the server plugin WarfareMode (docs/SERVER_SHOP.md); without it 3 hellos per map start and round')
    if '"say "' in js: row('console', 'say <text>', 'OK', '', '', 'script say()', 'chat announcements (unlocks, roles)')

    # ---------------------------------------------------------------- the build must be current (only for the default script)
    if os.path.abspath(a.script) == os.path.abspath(SCRIPT):
        try:
            r = subprocess.run(['node', BUILD, os.path.join(PROJ, 'src', 'build.json'), '--check'], capture_output=True, text=True)
            if r.returncode: problems.append('STALE build: %s' % (r.stdout.strip() or r.stderr.strip())[:200])
        except OSError as e:
            print('note: node not found, build freshness not checked (%s)' % e)

    # ---------------------------------------------------------------- verdict
    known = set()
    if os.path.exists(CONTRACT):
        t = open(CONTRACT, encoding='utf-8').read()
        sec = re.search(r'^## Known missing\n(.*?)(?=^## |\Z)', t, re.S | re.M)
        if sec: known = set(re.findall(r'^- `([^`]+)`', sec.group(1), re.M))
    allrows = [(k, r) for k in rows for r in rows[k]]
    for k, r in allrows:
        if r['status'] == 'MISSING' and r['key'] not in known: problems.append('MISSING %s %s (%s)' % (k, r['key'], r['note'] or r['count']))
        if r['status'] == 'MISSING' and r['key'] in known: r['status'] = 'MISSING (known)'
    for kk in sorted(known - {r['key'] for _, r in allrows if r['status'].startswith('MISSING')}):
        print('note: %s is listed under Known missing but is not missing (or no longer a row): drop it from CONTRACT.md' % kk)
    n_ok = sum(1 for _, r in allrows if r['status'] == 'OK'); n_yet = sum(1 for _, r in allrows if r['status'] == 'NOT YET'); n_miss = len(allrows) - n_ok - n_yet

    if a.markdown:
        heads = {'entity': ('Name', 'Class', 'Count in the vmap', 'Made by', 'Status', 'Notes'),
                 'model': ('Model', 'Use', 'Made by', 'Status', 'Notes'), 'sound': ('Sound event', 'Made by', 'Status', 'Notes'),
                 'hud': ('HUD item', 'Count', 'Made by', 'Status', 'Notes'), 'file': ('File', 'Made by', 'Status', 'Notes'),
                 'console': ('Command', 'Sent by', 'Status', 'Notes')}
        cols = {'entity': ('key', 'cls', 'count', 'who', 'status', 'note'), 'model': ('key', 'cls', 'who', 'status', 'note'),
                'sound': ('key', 'who', 'status', 'note'), 'hud': ('key', 'count', 'who', 'status', 'note'), 'file': ('key', 'who', 'status', 'note'),
                'console': ('key', 'who', 'status', 'note')}
        for k in rows:
            print('### %s\n' % k)
            print('| ' + ' | '.join(heads[k]) + ' |'); print('|' + '---|' * len(heads[k]))
            for r in rows[k]:
                print('| ' + ' | '.join(('`%s`' % r[c]) if c == 'key' else str(r[c]).replace('|', '/') for c in cols[k]) + ' |')
            print()
    else:
        for k in rows:
            for r in rows[k]:
                print('%-16s %-8s %-46s %s %s' % (r['status'], k, r['key'], r['count'], r['note'][:150]))
    print('contract: %d rows, %d OK, %d MISSING (%d known), %d NOT YET (uniforms this map does not hold: never set)' % (
        len(allrows), n_ok, n_miss, sum(1 for _, r in allrows if r['status'] == 'MISSING (known)'), n_yet))
    for p in problems: print('FAIL ' + p)
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
