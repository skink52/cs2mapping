"""Stage C of the CS:GO -> CS2 port: prefab merge + post-import fixes, done on the .vmap directly (Hammer closed).

python3 stage_c.py <addon> <local_root>
  <local_root> mirrors the PC:  <local_root>/content/<addon>/...   (content\\csgo_addons\\<addon>)
                                <local_root>/source1/maps/<addon>.vmf
Writes changed files to <local_root>/out/<addon>/... (content), <local_root>/out/<addon>_game/... (game-side files)
and <local_root>/out/<addon>_result.json (log, TO CHECK lines, file list, CS:GO archives still needed).
Step keys, in run order (run_pass.py takes any of them): merge, io, wall, equip, push, cmd, roundcfg, score, speed, gravity,
dead, trigmat, trigsplit, toolpaths, rendermode, renderamt, steam, fire, particles, sounds, soundscapes, soundscripts, doors, overlays, overlayfix, ovlquads, facescale, culled, displaybrush, splitfaces,
sky, skyvis, vis, beams, lights, alpha, waterprobe, probefix, probes, radar, assets, matflags, origindup (report only), droppedio
(+ overlaydepth, physpush, nullparams, propshadows when asked; nullparams always runs with io). daylight is a stage_d.py pass only.
"""
import os, re, sys, json, math, glob, collections, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dmx, vmf as vmfmod, vmapedit as V, gen_script, repair, firefx, particles, splitfaces, waterprobe, probefix, assets, vpk, sky as skymod, beams as beammod, lighting, radar, skyvis, visfit, gravity, texfix, probecover, soundscripts, soundscape, steam, physpush, physlaunch, droppedio, ovlquad, ropes, texlights, postfx, daylight, smokestack, momentum, jsapi, csgocompat

CS2 = os.environ.get('CS2_ROOT') or r'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive'

class Ctx:
    def __init__(s, addon, root):
        s.addon = addon; s.root = root
        s.content = os.path.join(root, 'content', addon)
        s.out = os.path.join(root, 'out', addon)
        s.log = []; s.todo = []; s.files = {}   # rel path (content-relative, / separated) -> bytes
        s.script = addon + '_io_script'
        s.push = {}; s.spawn_equips = []; s.equip_items = {}; s.items_js = {}; s.commands = []; s.scores = set(); s.speeds = set(); s.gravities = set(); s.phys = {}; s.launch = {}; s.soundscript_events = {}; s.src = None; s.cs2v = None; s.need = set(); s.need_paths = set(); s.asset_refs = set(); s.game_files = {}
        lp = os.path.join(root, 'content_files_%s.json' % addon)   # listing of the addon content folder on the PC
        s.pc_files = set(x.lower().replace('\\', '/') for x in json.load(open(lp))) if os.path.exists(lp) else set()
    def exists(s, rel):
        rel = rel.lower().replace('\\', '/')
        return rel in s.pc_files or rel in s.files or os.path.exists(os.path.join(s.content, rel))
    def write(s, rel, data):
        s.files[rel] = data if isinstance(data, bytes) else data.encode('utf-8')

# ------------------------------------------------------------------ prefab merge
def merge_prefabs(m, c):
    merged = []; kept = []
    def prefab_path(n):
        for name, t, v in m.E[n]['attrs']:
            if t == dmx.T_STR and v.lower().endswith(b'.vmap'): return v.decode()
        return None
    rounds = 0
    while True:
        prefabs = [(n, p) for n, p in m.walk() if m.type(n) == b'CMapPrefab' and n not in kept]
        if not prefabs or rounds > 8: break
        rounds += 1
        for n, parent in prefabs:
            rel = prefab_path(n)
            if rel is None: kept.append(n); c.todo.append('prefab node %d has no map path - left as is' % n); continue
            if 'skybox' in rel.lower():
                kept.append(n); c.todo.append('3D skybox prefab %s left as a prefab (it must stay separate)' % rel); continue
            local = os.path.join(c.content, rel.replace('\\', '/'))
            if not os.path.exists(local):
                kept.append(n); c.todo.append('prefab %s not found - left as is' % rel); continue
            pm = V.Map(local)
            for pa in (pm.doc.prefix[0] if pm.doc.prefix else []):
                if pa[0] == b'map_asset_references': c.asset_refs.update(pa[2])
            o = m.g(n, b'origin', [0, 0, 0]); a = m.g(n, b'angles', [0, 0, 0]); sc = m.g(n, b'scales', [1, 1, 1])
            memo = {}; nid = [m.next_node_id()]
            new = [m.import_subtree(pm, ch, memo, nid) for ch in pm.children(pm.world)]
            if any(abs(x) > 1e-4 for x in list(o) + list(a)) or any(abs(x - 1) > 1e-4 for x in sc):
                for j in new:
                    p = m.g(j, b'origin', [0, 0, 0])
                    dmx.set_(m.E[j], b'origin', dmx.T_V3, V.xform([p[0] * sc[0], p[1] * sc[1], p[2] * sc[2]], o, a))
                    if any(a):
                        ja = m.g(j, b'angles', [0, 0, 0])
                        dmx.set_(m.E[j], b'angles', dmx.T_QANG, [ja[0] + a[0], ja[1] + a[1], ja[2] + a[2]])
                if any(a): c.todo.append('prefab %s was rotated (%s) - check its contents line up' % (rel, a))
            ch = dmx.geta(m.E[parent], b'children')
            k = ch[2].index(n); ch[2][k:k + 1] = new
            ents = sum(1 for j in new for x in [j] + [q for q, _ in m.walk(j)] if m.type(x) == b'CMapEntity')
            merged.append('%s (%d nodes, %d entities)' % (os.path.basename(rel), len(new), ents))
    c.log.append('collapsed %d prefabs into the map, world offsets kept: %s' % (len(merged), ', '.join(merged)))
    # prefix asset list: drop the merged prefab maps, add what their contents referenced
    gone = set(os.path.basename(x.split(' (')[0]).lower() for x in merged)
    targets = [m.doc.prefix[0]] if m.doc.prefix else []
    targets += [e['attrs'] for e in m.E if e['type'] == b'$prefix_element$']
    for attrs in targets:
        for pa in attrs:
            if pa[0] == b'map_asset_references':
                keep = [x for x in pa[2] if os.path.basename(x.decode()).lower() not in gone]
                pa[2] = keep + sorted(x for x in c.asset_refs if x not in keep)

# ------------------------------------------------------------------ VMF helpers
def vmf_entities(path):
    root = vmfmod.parse(open(path, encoding='utf-8', errors='replace').read())
    ents = []
    for e in root.ch:
        if e.name != 'entity': continue
        d = {k.lower(): v for k, v in e.kv}
        conns = []
        for cn in e.ch:
            if cn.name == 'connections':
                for k, v in cn.kv:
                    parts = v.split('\x1b') if '\x1b' in v else v.split(',')
                    if len(parts) >= 5:
                        conns.append((k, parts[0], parts[1], ','.join(parts[2:-2]) if '\x1b' not in v else parts[2], round(float(parts[-2] or 0), 3), int(float(parts[-1] or -1))))
        ents.append((d, conns, any(c.name == 'solid' for c in e.ch)))
    return ents

DROPPED = {'point_spotlight': 'spotlight beams', 'func_dustmotes': 'dust motes', 'func_precipitation': 'rain/snow', 'env_lightglow': 'light glows',
           'fog_volume': 'fog volumes', 'color_correction': 'colour correction', 'env_fog_controller': 'fog'}
def dropped_report(m, c, vmfpath):
    src = vmf_entities(vmfpath)
    cnt = collections.Counter(d.get('classname', '').lower() for d, _, _ in src)
    have = collections.Counter(m.cls(e).lower() for e in m.entities())
    rebuilt = {'spotbeam': 'point_spotlight', 'smoke': 'func_dustmotes', 'colorcorrect': 'color_correction'}   # steps that rebuild these
    skip = {cls for step, cls in rebuilt.items() if step in getattr(c, 'steps', ())}
    lost = ['%d %s (%s)' % (cnt[k], k, v) for k, v in DROPPED.items() if cnt[k] and not have[k] and k not in skip]
    if lost: c.todo.append("the importer leaves these out (they're on its exclusion list, mostly cosmetic): " + ', '.join(lost))

def restore_io(m, c, vmfpath):
    """re-add outputs the importer dropped (compares every entity's outputs with the decompiled VMF)"""
    src = vmf_entities(vmfpath)
    def key(cls, name, o): return (cls.lower(), name.lower(), tuple(round(x) for x in o))
    idx = collections.defaultdict(list); byname = collections.defaultdict(list)
    for e in m.entities():
        idx[key(m.cls(e), m.name(e), m.origin(e))].append(e)
        if m.name(e): byname[(m.cls(e).lower(), m.name(e).lower())].append(e)
    added = 0; unmatched = 0; samples = []
    for d, conns, brush in src:
        if not conns: continue
        o = [float(x) for x in d.get('origin', '0 0 0').split()[:3]] if d.get('origin') else [0, 0, 0]
        cands = idx.get(key(d.get('classname', ''), d.get('targetname', ''), o)) or []
        if not cands and d.get('targetname'):
            cands = byname.get((d.get('classname', '').lower(), d['targetname'].lower()), [])
        if len(cands) != 1:
            # brush entities: the importer moves the origin to the mesh centre - fall back to nearest same-class unnamed one
            pool = [e for e in m.entities() if m.cls(e).lower() == d.get('classname', '').lower() and m.name(e).lower() == d.get('targetname', '').lower()]
            if pool and d.get('origin'):
                best = min(pool, key=lambda e: sum((a - b) ** 2 for a, b in zip(m.origin(e), o)))
                if sum((a - b) ** 2 for a, b in zip(m.origin(best), o)) < 64 ** 2: cands = [best]
        if len(cands) != 1: unmatched += 1; continue
        e = cands[0]
        have = collections.Counter(tuple(x.lower() if isinstance(x, str) else x for x in m.conn_tuple(cc)) for cc in m.conns(e))
        for cn in conns:
            k = tuple(x.lower() if isinstance(x, str) else x for x in cn)
            if have[k] > 0: have[k] -= 1; continue
            m.add_conn(e, *cn); added += 1
            if len(samples) < 6: samples.append('%s %s -> %s.%s(%s)' % (d.get('classname'), d.get('targetname', ''), cn[1], cn[2], cn[3]))
    c.log.append('outputs restored that the importer dropped: %d%s' % (added, (' (e.g. ' + '; '.join(samples) + ')') if samples else ''))
    if unmatched: c.todo.append('%d VMF entities with outputs could not be matched 1:1 in the vmap - their outputs were not checked' % unmatched)

# ------------------------------------------------------------------ input retargeting helper
def matches(target, names):
    t = target.lower()
    if t.endswith('*'): return [n for n in names if n.lower().startswith(t[:-1])]
    return [n for n in names if n.lower() == t]

# ------------------------------------------------------------------ entity conversions
FUNC_BRUSH_DEFAULTS = {'renderfx': 'kRenderFxNone', 'rendermode': 'kRenderNormal', 'renderamt': '255', 'rendercolor': '255 255 255',
                       'disablereceiveshadows': '0', 'InputFilter': '0', 'excludednpc': '', 'invert_exclusion': '0', 'solidbsp': '0'}

def wall_toggle(m, c):
    ws = m.by_class('func_wall_toggle')
    if not ws: return
    names = set()
    for e in ws:
        sf = int(m.P(e, 'spawnflags', '0') or 0)
        m.setp(e, 'classname', 'func_brush')
        m.setp(e, 'Solidity', '0'); m.setp(e, 'StartDisabled', '1' if sf & 1 else '0'); m.setp(e, 'spawnflags', '2')
        for k, v in FUNC_BRUSH_DEFAULTS.items():
            if m.P(e, k) is None: m.setp(e, k, v)
        if m.name(e): names.add(m.name(e))
    n = 0
    for e, cc in m.all_conns():
        t = dmx.get(cc, b'targetName').decode(); i = dmx.get(cc, b'inputName').decode()
        if matches(t, names) and i.lower() in ('turnon', 'turnoff'):
            dmx.set_(cc, b'inputName', dmx.T_STR, b'Enable' if i.lower() == 'turnon' else b'Disable'); n += 1
    c.log.append('%d func_wall_toggle -> func_brush (Solidity Toggle, StartDisabled from "Starts Invisible"); %d TurnOn/TurnOff inputs -> Enable/Disable' % (len(ws), n))

WEAPON_RE = re.compile(r'^(weapon_|item_)', re.I)
def player_equip(m, c):
    n = 0
    for e in m.by_class('game_player_equip'):
        pe = m.props(e); old = [a for a in pe['attrs'] if WEAPON_RE.match(a[0].decode())]
        if not old: continue
        slots = [a[0].decode() for a in old]
        pe['attrs'] = [a for a in pe['attrs'] if not WEAPON_RE.match(a[0].decode())]
        free = [k for k in ['weapon%d' % i for i in range(22)] if not m.P(e, k)]
        for w, k in zip(slots, free): m.setp(e, k, w.lower())
        for k in ['weapon%d' % i for i in range(22)]:
            if m.P(e, k) is None: m.setp(e, k, '')
        n += 1; c.log.append('game_player_equip %s: CS:GO keys %s -> CS2 weapon0..weapon21 slots' % (m.name(e) or '(unnamed)', slots))
    # "Use" on an equip -> TriggerForActivatedPlayer (CS2's game_player_equip has no Use input)
    eq = set(m.name(e).lower() for e in m.by_class('game_player_equip') if m.name(e))
    nu = 0
    for e, cc in m.all_conns():
        if dmx.get(cc, b'targetName').decode().lower() in eq and dmx.get(cc, b'inputName').decode().lower() == 'use':
            dmx.set_(cc, b'inputName', dmx.T_STR, b'TriggerForActivatedPlayer'); nu += 1
    if nu: c.log.append('%d Use inputs on game_player_equips -> TriggerForActivatedPlayer' % nu)
    equip_items(m, c)
    # equips without "Use Only" ran on every spawn in CS:GO; CS2 doesn't run them, so the io script does it (OnPlayerReset)
    for e in m.by_class('game_player_equip'):
        sf = int(m.P(e, 'spawnflags', '0') or 0)
        if sf & 1 or m.name(e) == 'port_knife_equip': continue
        items = [m.P(e, 'weapon%d' % i, '') for i in range(22)]; items = [x for x in items if x]
        items += c.equip_items.get(m.name(e) or '__unnamed_%d' % e, [])
        if not items and not sf & 2: continue
        c.spawn_equips.append({'strip': bool(sf & 2), 'items': items})
        c.log.append('game_player_equip %s ran on every spawn in CS:GO (no "Use Only"): the io script now %sgives %s on every spawn' %
                     (m.name(e) or '(unnamed)', 'strips, then ' if sf & 2 else '', ', '.join(items) or 'nothing'))

ITEM_RE = re.compile(r'^item_', re.I)
def equip_items(m, c):
    """item_* (armour, defuser...) in a game_player_equip weapon slot crashes the CS2 server on map load (null vtable in the equip's
    weapon spawn; mg_n64_goldeneye, item_assaultsuit). Take them out of the slots; the io script gives them instead, fired from every
    output that triggers the equip (Item_<equip> for TriggerForActivatedPlayer, ItemAll_<equip> for TriggerForAllPlayers)."""
    moved = []
    for e in m.by_class('game_player_equip'):
        vals = [m.P(e, 'weapon%d' % i, '') for i in range(22)]
        items = [v.lower() for v in vals if v and ITEM_RE.match(v)]
        if not items: continue
        keep = [v for v in vals if v and not ITEM_RE.match(v)]
        for i in range(22): m.setp(e, 'weapon%d' % i, keep[i] if i < len(keep) else '')
        key = m.name(e) or '__unnamed_%d' % e
        c.equip_items[key] = items; moved.append('%s (%s)' % (m.name(e) or 'unnamed', ', '.join(items)))
        if not m.name(e): continue
        for src, cc in list(m.all_conns()):
            if dmx.get(cc, b'targetName').decode().lower() != m.name(e).lower(): continue
            inp = dmx.get(cc, b'inputName').decode().lower()
            if inp in ('triggerforactivatedplayer', 'use'): fn = 'Item_'
            elif inp == 'triggerforallplayers': fn = 'ItemAll_'
            else: continue
            o, _, _, _, dl, tf = m.conn_tuple(cc)
            m.add_conn(src, o, c.script, 'RunScriptInput', fn + m.name(e), dl, tf)
    if moved:
        c.items_js = {k: v for k, v in c.equip_items.items() if not k.startswith('__unnamed_')}
        c.log.append('item_* taken out of game_player_equip weapon slots (CS2 crashes on map load with them there), given by the io script instead: %s' % '; '.join(moved))

def render_alpha(m, c):
    """CS:GO ignored renderamt when rendermode was Normal (0); CS2 applies it, so those props come out see-through
    (ttt_cg_skyscraper_2017's office chairs, renderamt 180). Set renderamt 255 wherever rendermode is normal."""
    n = 0
    for e in m.entities():
        ra = m.P(e, 'renderamt')
        if ra is None: continue
        try: amt = float(ra)
        except ValueError: continue
        if amt < 255 and (m.P(e, 'rendermode', '0') or '0') in ('0', 'kRenderNormal'):
            m.setp(e, 'renderamt', '255'); n += 1
    if n: c.log.append('%d entities had renderamt < 255 with rendermode Normal (ignored in CS:GO, see-through in CS2): renderamt 255' % n)

CS2_RENDERMODES = ('kRenderNormal', 'kRenderTransAlpha', 'kRenderNone')
S1_RENDERMODE_NONE = ('6', '10', 'krenderenvironmental', 'krendernone')
def render_modes(m, c):
    """CS2's RenderMode_t has three values: kRenderNormal, kRenderTransAlpha, kRenderNone (the only kRender* mode names in the 5 Nov 2026
    server.dll / client.dll, in that order; source1import.exe knows only kRenderNormal / kRenderNone). Its FGD still lists Source 1's ten
    (Color, Texture, Glow, Additive ...), and the importer copies CS:GO's numbers (1, 2, 4, 5, 10 in our ports): 5 is out of range (the
    game logs a bad enum value, cs2-slop-porting 2026-11-08g), and by value 2 would be kRenderNone. Every number / old name becomes one
    of the three: 0 Normal; 10 Don't Render and 6 Environmental (never drawn) -> kRenderNone; every translucent / additive / glow mode
    -> kRenderTransAlpha (CS2 has nothing closer)."""
    cnt = collections.Counter()
    for e in m.entities():
        rm = m.P(e, 'rendermode')
        if rm is None: continue
        v = rm.strip()
        if v in CS2_RENDERMODES or v in ('', '0'): continue           # 0 is kRenderNormal in both
        if not (v.isdigit() or v.lower().startswith('krender')): continue
        nv = 'kRenderNormal' if v.lower() in ('0', 'krendernormal') else 'kRenderNone' if v.lower() in S1_RENDERMODE_NONE else 'kRenderTransAlpha'
        m.setp(e, 'rendermode', nv); cnt['%s %s -> %s' % (m.cls(e), v, nv)] += 1
    if cnt: c.log.append('rendermode: %d entities given CS2 render mode names (CS2 has only kRenderNormal / kRenderTransAlpha / kRenderNone): %s'
                         % (sum(cnt.values()), ', '.join('%s x%d' % kv for kv in sorted(cnt.items()))[:600]))
    return sum(cnt.values())

NATIVE_UP_PUSH = 40 / 700.0

def trigger_push(m, c):
    # physics-only pushes (flag 8 without 1) don't move players: the `launch` step handles the cannon pattern, the rest stay trigger_push
    ps = [e for e in m.by_class('trigger_push') if not (int(float(m.P(e, 'spawnflags', '0') or 0)) & 9 == 8)]
    if not ps: return
    def direction(e):
        pd = [float(x) for x in (m.P(e, 'pushdir', '0 0 0') or '0 0 0').split()[:3]]
        ea = m.g(e, b'angles', [0, 0, 0])
        return V.angle_fwd([pd[0] + ea[0], pd[1] + ea[1], pd[2] + ea[2]])
    boxes = {e: m.bounds(e) for e in ps}
    def overlap(a, b): return all(a[0][k] < b[1][k] and b[0][k] < a[1][k] for k in range(3))
    flat = [boxes[e] for e in ps if boxes[e] is not None and abs(direction(e)[2]) < 0.1]
    native = 0
    for e in ps:
        b = boxes[e]
        if b is None: c.todo.append('trigger_push %s has no mesh - skipped' % m.name(e)); continue
        d = direction(e)
        if d[2] > 0.9 and any(overlap(b, f) for f in flat):
            # an up push over a script forward push: stays a real trigger_push, as skink52 settled on for ba_jail_keimusho (CS:GO 700 -> CS2 40)
            m.setp(e, 'speed', '%g' % max(1, round(float(m.P(e, 'speed', '0') or 0) * NATIVE_UP_PUSH))); m.setp(e, 'spawnflags', '4097'); native += 1
            continue
        pid = str(len(c.push) + 1)
        c.push[pid] = dict(dir=[round(x, 4) + 0.0 for x in d], speed=float(m.P(e, 'speed', '0') or 0), mins=[float(x) for x in b[0]], maxs=[float(x) for x in b[1]])
        m.setp(e, 'classname', 'trigger_multiple')
        for k in ('pushdir', 'speed', 'triggeronstarttouch', 'alternateticksfix', 'FallingSpeedThreshold'): m.delp(e, k)
        m.setp(e, 'spawnflags', '4097'); m.setp(e, 'wait', '0')
        m.add_conn(e, 'OnStartTouch', c.script, 'RunScriptInput', 'PushIn_' + pid)
        m.add_conn(e, 'OnEndTouch', c.script, 'RunScriptInput', 'PushOut_' + pid)
    sp = sorted(set(v['speed'] for v in c.push.values()))
    c.log.append('%d trigger_push (speeds %s; CS2 would keep accelerating) -> trigger_multiple + script push zones holding CS:GO speed (clamped to 3500); names/filters/Enable/Disable kept' % (len(ps) - native, sp))
    if native:
        c.log.append('%d up trigger_push over a forward push kept as real trigger_push at %g x the CS:GO speed' % (native, NATIVE_UP_PUSH))
        c.todo.append('%d up pushes over forward pushes are real trigger_push, scaled from the one case tuned by hand (ba_jail_keimusho 700 -> 40): check the jumps work in game' % native)

def servercommand(m, c):
    sc = m.by_class('point_servercommand')
    if not sc: return
    names = set(m.name(e) for e in sc if m.name(e))
    n = 0
    for e, cc in list(m.all_conns()):
        t = dmx.get(cc, b'targetName').decode()
        if matches(t, names) and dmx.get(cc, b'inputName').decode().lower() == 'command':
            cmd = dmx.get(cc, b'overrideParam').decode()
            idx = len(c.commands); c.commands.append(cmd)
            dmx.set_(cc, b'targetName', dmx.T_STR, c.script.encode()); dmx.set_(cc, b'inputName', dmx.T_STR, b'RunScriptInput')
            dmx.set_(cc, b'overrideParam', dmx.T_STR, ('Cmd_%d' % idx).encode()); n += 1
            if re.match(r'\s*say\b.*\bport', cmd, re.I) and 'cs2' not in cmd.lower():
                j = len(c.commands); c.commands.append('say *** Ported to CS2 by skink52 ***')
                m.add_conn(e, dmx.get(cc, b'outputName').decode(), c.script, 'RunScriptInput', 'Cmd_%d' % j, dmx.get(cc, b'delay') + 0.1, dmx.get(cc, b'timesToFire'))
    for e in sc: m.remove_node(e)
    c.log.append('removed %d point_servercommand; %d Command outputs -> script Cmd_n (CS2 servers block point_servercommand)' % (len(sc), n))
    if any(x.lower().startswith('say') for x in c.commands): c.todo.append('chat messages use "say" from cs_script ServerCommand - if a server blocks it the messages just will not show')

def io_fixups(m, c):
    """Source 1 I/O that CS2 reads differently.
    - logic_auto with Global State to Read = is_pc: Source 1's engine set is_pc on every PC, CS2 never does, so the logic_auto never
      fires (ttt_minecraft: the gold block never teleported in, the clouds never moved, the vclips stayed on). The key is cleared.
    - output targets that only match an entity name case-insensitively (Source 1 names ignore case): set to the exact name.
    - vector/angle keys with fewer than 3 numbers (movedir "0 90"): padded with 0, or CS2's compile drops the entity."""
    n = 0
    for e in m.by_class('logic_auto'):
        if (m.P(e, 'globalstate') or '').lower() == 'is_pc': m.setp(e, 'globalstate', ''); n += 1
    if n: c.log.append('logic_auto: Global State "is_pc" cleared on %d (CS2 never sets it, so they never fired)' % n)
    names = {}
    for e in m.entities():
        nm = m.name(e)
        if nm: names.setdefault(nm.lower(), set()).add(nm)
    fixed = []
    for e, cn in m.all_conns():
        t = dmx.get(cn, b'targetName').decode()
        exact = names.get(t.lower())
        if not t or t.startswith('!') or '*' in t or not exact or t in exact: continue
        if len(exact) == 1:
            new = next(iter(exact)); dmx.set_(cn, b'targetName', dmx.T_STR, new.encode()); fixed.append('%s->%s' % (t, new))
    if fixed: c.log.append('output targets fixed to the exact entity name (case): %s' % ', '.join(sorted(set(fixed))))
    # Source 1 read short vectors with sscanf ("0 90" = 0 90 0); CS2's compile drops the whole entity (ba_jail_keimusho's
    # celldoor2 func_movelinears vanished, their parented props logged "unrecognized parent").
    padded = []
    for e in m.entities():
        for k in ('movedir', 'angles', 'pushdir', 'gibdir', 'origin'):
            v = m.P(e, k)
            if v and 0 < len(v.split()) < 3:
                m.setp(e, k, ' '.join(v.split() + ['0'] * (3 - len(v.split())))); padded.append('%s %s "%s"' % (m.cls(e), k, v))
    if padded: c.log.append('short vectors padded to 3 numbers (CS2 drops the entity otherwise): %s' % ', '.join(sorted(set(padded))))


def round_setup(m, c):
    """House rule: a point_servercommand driven by a logic_auto sets mp_freezetime 0 / mp_roundtime 10 (minutes; not on de_ maps) on map spawn.
    Maps with only one spawn type (only CT or only T spawns) also get a game_player_equip handing out a knife, fired OnMapSpawn, and
    mp_limitteams 0, so everyone can join the one team that has spawns; minigame maps (mg_) get mp_solid_teammates 0, defusal maps (de_)
    mp_limitteams 1, and every map sv_airaccelerate 2000 (skink52, 2 Nov 2026).
    A rerun on a map that already has the servercommand only adds the commands it lacks. Runs after the 'cmd' pass so this
    point_servercommand is kept as a real entity."""
    ct = m.by_class('info_player_counterterrorist'); t = m.by_class('info_player_terrorist')
    cmds = ['mp_freezetime 0', 'sv_airaccelerate 2000']   # skink52, 2 Nov 2026: 2000 on every map
    # mp_roundtime is in minutes: 10, not 600 (skink52, 4 Nov 2026); defusal maps keep CS2's own round time
    if not c.addon.lower().startswith('de_'): cmds.insert(1, 'mp_roundtime 10')
    if bool(ct) != bool(t): cmds.append('mp_limitteams 0')
    if c.addon.lower().startswith('mg_'): cmds.append('mp_solid_teammates 0')
    if c.addon.lower().startswith('de_') and bool(ct) == bool(t): cmds.append('mp_limitteams 1')   # defusal maps keep the teams even
    psc = {m.name(e) for e in m.by_class('point_servercommand') if m.name(e)}
    autos = m.by_class('logic_auto')   # ours, or the map's own one that already sends a point_servercommand its commands (mg_metal_course_level_2, de_rats_1337)
    la = next((e for e in autos if m.name(e) == 'port_logic_auto'), None) if 'port_servercommand' in psc else None
    tgt = 'port_servercommand'
    if la is None:
        for e in autos:
            k = next((k for k in m.conns(e) if str(m.conn_tuple(k)[1]) in psc and m.conn_tuple(k)[2] == 'Command'), None)
            if k is not None: la, tgt = e, str(m.conn_tuple(k)[1]); break
    if la is not None:
        # every command any logic_auto sends any point_servercommand, by cvar. The map's own mp_roundtime wins (de_rats_1337 keeps 150,
        # mg_fred_all 720); the other house commands are enforced, so a map's own sv_airaccelerate 150 becomes 2000 (skink52, 2 Nov 2026)
        have = collections.defaultdict(list)
        for e in autos:
            ca = dmx.geta(m.E[e], b'connectionsData')
            for ci in list(ca[2] if ca else []):
                u = m.conn_tuple(m.E[ci])
                if u[1] in psc and u[2] == 'Command' and u[3].split(): have[u[3].split()[0]].append((ca, ci, u))
        new, fixed = [], []
        for x in cmds:
            k = x.split()[0]; hs = have.get(k)
            if not hs: new.append(x)
            elif k == 'mp_roundtime':
                for ca, ci, u in hs:
                    if u[1] == 'port_servercommand' and any(h[2][1] != 'port_servercommand' for h in hs): ca[2].remove(ci); fixed.append('dropped our %s (the map sets its own)' % u[3])
            else:
                for ca, ci, u in hs:
                    if u[3].strip() != x: dmx.set_(m.E[ci], b'overrideParam', dmx.T_STR, x.encode()); fixed.append('%s -> %s' % (u[3].strip(), x))
        for x in new: m.add_conn(la, 'OnMapSpawn', tgt, 'Command', x, 0.0, -1)
        if new: c.log.append('round setup: added %s to %s -> %s' % (', '.join(new), m.name(la) or 'logic_auto', tgt))
        if fixed: c.log.append('round setup: ' + '; '.join(fixed))
        return
    sp = (ct + t + m.entities())[0]; o = m.origin(sp); o = [o[0], o[1], o[2] + 96]
    m.new_entity('point_servercommand', o, {'targetname': 'port_servercommand'})
    la = m.new_entity('logic_auto', [o[0] + 32, o[1], o[2]], {'targetname': 'port_logic_auto', 'spawnflags': '1'})
    for x in cmds: m.add_conn(la, 'OnMapSpawn', 'port_servercommand', 'Command', x, 0.0, -1)
    msg = 'added point_servercommand port_servercommand + logic_auto port_logic_auto: OnMapSpawn -> ' + ', '.join(cmds)
    if bool(ct) != bool(t): msg += ' (only %s spawns)' % ('CT' if ct else 'T')
    have = [e for e in m.by_class('game_player_equip') if not int(m.P(e, 'spawnflags', '0') or 0) & 1 and m.name(e) != 'port_knife_equip'
            and any(m.P(e, 'weapon%d' % i, '') == 'weapon_knife' or m.P(e, 'weapon_knife') is not None for i in range(22))]
    if bool(ct) != bool(t) and have:
        msg += '; only %s spawns, but the map already has a game_player_equip giving weapon_knife on spawn (%s), so no extra knife equip' % ('CT' if ct else 'T', m.name(have[0]) or 'unnamed')
    elif bool(ct) != bool(t):
        props = {'targetname': 'port_knife_equip', 'spawnflags': '0', 'weapon0': 'weapon_knife'}
        for i in range(1, 22): props['weapon%d' % i] = ''
        m.new_entity('game_player_equip', [o[0] + 64, o[1], o[2]], props)
        m.add_conn(la, 'OnMapSpawn', 'port_knife_equip', 'TriggerForAllPlayers', '', 0.1, -1)
        msg += '; only %s spawns (%d), so game_player_equip port_knife_equip gives weapon_knife on spawn and OnMapSpawn (TriggerForAllPlayers)' % ('CT' if ct else 'T', len(ct or t))
    c.log.append(msg)

def game_score(m, c):
    gs = m.by_class('game_score')
    if not gs: return
    pts = {m.name(e): int(m.P(e, 'points', '1') or 1) for e in gs}
    n = 0
    for e, cc in m.all_conns():
        t = dmx.get(cc, b'targetName').decode()
        hit = matches(t, pts.keys())
        if hit and dmx.get(cc, b'inputName').decode().lower() == 'applyscore':
            p = pts[hit[0]]; c.scores.add(p)
            dmx.set_(cc, b'targetName', dmx.T_STR, c.script.encode()); dmx.set_(cc, b'inputName', dmx.T_STR, b'RunScriptInput')
            dmx.set_(cc, b'overrideParam', dmx.T_STR, ('Score_%d' % p).encode()); n += 1
    for e in gs: m.remove_node(e)
    c.log.append('removed %d game_score (not in CS2); %d ApplyScore -> script Score_n' % (len(gs), n))

def speedmod(m, c):
    sm = m.by_class('player_speedmod')
    if not sm: return
    names = set(m.name(e) for e in sm if m.name(e))
    n = 0
    for e, cc in m.all_conns():
        t = dmx.get(cc, b'targetName').decode()
        if matches(t, names) and dmx.get(cc, b'inputName').decode().lower() == 'modifyspeed':
            try: v = float(dmx.get(cc, b'overrideParam').decode() or 1)
            except ValueError: v = 1.0
            c.speeds.add(v)
            dmx.set_(cc, b'targetName', dmx.T_STR, c.script.encode()); dmx.set_(cc, b'inputName', dmx.T_STR, b'RunScriptInput')
            dmx.set_(cc, b'overrideParam', dmx.T_STR, ('Speed_%g' % v).encode()); n += 1
    for e in sm: m.remove_node(e)
    c.log.append('removed %d player_speedmod (dead in CS2); %d ModifySpeed outputs -> script Speed_n (speeds %s)' % (len(sm), n, sorted(c.speeds)))

def dead_entities(m, c):
    for e in m.by_class('sky_camera'):
        c.todo.append('the map had a CS:GO 3D skybox (sky_camera at %s, scale %s): its geometry is now ordinary geometry in the map and CS2 ignores sky_camera - move it to a separate skybox map + skybox_reference, or delete it' % (' '.join('%g' % x for x in m.origin(e)), m.P(e, 'scale', '16')))
    targeted = set(dmx.get(cc, b'targetName').decode().lower() for _, cc in m.all_conns())
    for e in m.by_class('env_sun'):
        m.remove_node(e); c.log.append("removed env_sun '%s' (not in CS2; light_environment draws the sun)" % m.name(e))
    targeted = set(dmx.get(cc, b'targetName').decode().lower() for _, cc in m.all_conns())
    for e in m.by_class('point_viewcontrol'):
        if not m.name(e): m.remove_node(e); c.log.append('removed unnamed point_viewcontrol (nothing could turn it on)')
        elif not any(matches(t, [m.name(e)]) for t in targeted): m.remove_node(e); c.log.append('removed point_viewcontrol %s (no output targets it)' % m.name(e))
        else: c.todo.append('point_viewcontrol %s - check it still works in CS2' % m.name(e))
    hal = m.by_class('prop_hallucination')
    if hal:
        dyn = 0
        for e in hal:
            if m.name(e) and m.name(e).lower() in targeted: m.setp(e, 'classname', 'prop_dynamic'); dyn += 1
            else: m.setp(e, 'classname', 'prop_static')
        c.log.append('%d prop_hallucination (does not spawn in CS2) -> %d prop_dynamic (targeted by I/O) + %d prop_static' % (len(hal), dyn, len(hal) - dyn))
    bs = m.by_class('func_breakable_surf')
    for e in bs:
        m.setp(e, 'classname', 'func_breakable'); m.setp(e, 'material', '0'); m.setp(e, 'health', m.P(e, 'health', '1') or '1')
    if bs: c.log.append('%d func_breakable_surf (gone in CS2) -> func_breakable, material Glass' % len(bs))
    pm = m.by_class('func_physbox_multiplayer')
    for e in pm: m.setp(e, 'classname', 'func_physbox')
    if pm: c.log.append('%d func_physbox_multiplayer (gone in CS2) -> func_physbox' % len(pm))
    st = m.by_class('env_spritetrail')
    if st and 'smoke' not in getattr(c, 'steps', ()): c.todo.append('%d env_spritetrail (gone in CS2, cosmetic trails) - left out; a trail particle would replace them' % len(st))
    for cl in ('env_screenoverlay', 'point_clientcommand', 'game_ui','logic_script', 'env_entity_igniter', 'func_precipitation', 'env_fog_controller'):
        es = m.by_class(cl)
        if es: c.todo.append('%d %s (%s) - not converted automatically, needs a look' % (len(es), cl, ', '.join(sorted(set(m.name(e) or '-' for e in es)))[:200]))
    vs = [e for e in m.entities() if m.P(e, 'vscripts')]
    if vs: c.todo.append('%d entities use VScript (vscripts key) - CS2 has no VScript, port the logic to cs_script: %s' % (len(vs), ', '.join(sorted(set(m.P(e, 'vscripts') for e in vs)))[:300]))
    inputs = collections.Counter(dmx.get(cc, b'inputName').decode() for _, cc in m.all_conns() if dmx.get(cc, b'inputName').decode().lower() in ('runscriptcode', 'runscriptfile', 'callscriptfunction'))
    if inputs: c.todo.append('VScript inputs in I/O: %s - need porting to cs_script' % dict(inputs))

# ------------------------------------------------------------------ sounds
SOUND_EVENT = '''	// %(comment)s
	"%(name)s" =
	{
		base = "%(base)s"
		volume = %(vol).2f
		use_time_volume_mapping_curve = false
		vsnd_files_track_01 = "%(vsnd)s"
		distance_volume_mapping_curve =
		[
			[
				0.0, 1.0, 0.0, 0.0,
				2.0, 3.0,
			],
			[
				%(radius).1f, %(far).1f, 0.0, 0.0,
				2.0, 3.0,
			],
		]
	}
'''
_IMA_STEP = [7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41, 45, 50, 55, 60, 66, 73, 80, 88, 97, 107, 118, 130, 143, 157, 173, 190,
             209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724, 796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272,
             2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132, 7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500,
             20350, 22385, 24623, 27086, 29794, 32767]
_IMA_INDEX = [-1, -1, -1, -1, 2, 4, 6, 8]
_MS_ADAPT = [230, 230, 230, 230, 307, 409, 512, 614, 768, 614, 512, 409, 307, 230, 230, 230]
_MS_COEF = [(256, 0), (512, -256), (0, 0), (192, 64), (240, 0), (460, -208), (392, -232)]

def adpcm_decode(fmt, raw, frames=None):
    """MS ADPCM (format tag 2) or IMA ADPCM (17) wav data -> 16-bit PCM bytes; None if the header makes no sense. frames: the fact chunk's
    sample count, to drop the padding in the last block."""
    import struct
    from array import array
    tag, ch, rate, _, align, bits = struct.unpack('<HHIIHH', fmt[:16])
    if bits != 4 or ch not in (1, 2) or align <= (7 if tag == 2 else 4) * ch: return None
    coef = _MS_COEF
    if tag == 2 and len(fmt) >= 22:
        n = struct.unpack('<H', fmt[20:22])[0]
        if n and len(fmt) >= 22 + 4 * n: coef = [struct.unpack('<hh', fmt[22 + 4 * k:26 + 4 * k]) for k in range(n)]
    clamp = lambda v: -32768 if v < -32768 else 32767 if v > 32767 else v
    out = array('h')
    for at in range(0, len(raw), align):
        b = raw[at:at + align]
        if len(b) < (7 if tag == 2 else 4) * ch: break
        if tag == 2:
            pred = list(b[:ch])
            if max(pred) >= len(coef): return None
            h = struct.unpack('<%dh' % (3 * ch), b[ch:7 * ch])
            delta, s1, s2 = list(h[:ch]), list(h[ch:2 * ch]), list(h[2 * ch:])
            out.extend(s2); out.extend(s1)
            c = 0
            for byte in b[7 * ch:]:
                for nib in (byte >> 4, byte & 15):
                    c1, c2 = coef[pred[c]]
                    v = clamp(((s1[c] * c1 + s2[c] * c2) >> 8) + (nib - 16 if nib & 8 else nib) * delta[c])
                    s2[c], s1[c] = s1[c], v
                    delta[c] = max(16, (_MS_ADAPT[nib] * delta[c]) >> 8)
                    out.append(v); c = (c + 1) % ch
        else:
            chans = [array('h') for _ in range(ch)]
            for c in range(ch):
                v, idx = struct.unpack('<hB', b[4 * c:4 * c + 3])
                idx = min(idx, 88); chans[c].append(v)
                for g in range(4 * ch + 4 * c, len(b) - 3, 4 * ch):
                    for byte in b[g:g + 4]:
                        for nib in (byte & 15, byte >> 4):
                            st = _IMA_STEP[idx]
                            d = (st >> 3) + (st if nib & 4 else 0) + (st >> 1 if nib & 2 else 0) + (st >> 2 if nib & 1 else 0)
                            v = clamp(v - d if nib & 8 else v + d)
                            idx = min(88, max(0, idx + _IMA_INDEX[nib & 7])); chans[c].append(v)
            out.extend(x for f in zip(*chans) for x in f)
    if frames and 0 < frames * ch < len(out): out = out[:frames * ch]
    return out.tobytes()

def wav_to_pcm16(data):
    """-> (new bytes, note) for a wav that isn't plain 16-bit PCM (8/24/32-bit PCM, float and MS / IMA ADPCM are re-encoded, other chunks such as cue/smpl kept),
    (None, None) when it already is, (None, reason) when it can't be converted here (other codecs)."""
    import struct, numpy as np
    if data[:4] != b'RIFF' or data[8:12] != b'WAVE': return None, None
    chunks = []; i = 12
    while i + 8 <= len(data):
        cid = data[i:i + 4]; sz = struct.unpack('<I', data[i + 4:i + 8])[0]
        chunks.append([cid, data[i + 8:i + 8 + sz]]); i += 8 + sz + (sz & 1)
    fmt = next((c for c in chunks if c[0] == b'fmt '), None); dat = next((c for c in chunks if c[0] == b'data'), None)
    if not fmt or not dat: return None, None
    tag, ch, rate, _, _, bits = struct.unpack('<HHIIHH', fmt[1][:16])
    if tag == 0xFFFE and len(fmt[1]) >= 26: tag = struct.unpack('<H', fmt[1][24:26])[0]
    if tag == 1 and bits == 16: return None, None
    raw = dat[1]; x = pcm = None
    if tag in (2, 17):
        fact = next((c[1] for c in chunks if c[0] == b'fact' and len(c[1]) >= 4), None)
        pcm = adpcm_decode(fmt[1], raw, struct.unpack('<I', fact[:4])[0] if fact else None)
        if not pcm: return None, 'format tag %d, %d-bit' % (tag, bits)
    elif tag == 1 and bits == 8: x = (np.frombuffer(raw, np.uint8).astype(np.float32) - 128) / 128
    elif tag == 1 and bits == 24:
        b = np.frombuffer(raw[:len(raw) // 3 * 3], np.uint8).reshape(-1, 3).astype(np.int32)
        x = ((b[:, 0] | (b[:, 1] << 8) | (b[:, 2] << 16)) << 8 >> 8).astype(np.float32) / 8388608
    elif tag == 1 and bits == 32: x = np.frombuffer(raw, '<i4').astype(np.float32) / 2147483648
    elif tag == 3 and bits == 32: x = np.frombuffer(raw, '<f4').astype(np.float32)
    elif tag == 3 and bits == 64: x = np.frombuffer(raw, '<f8').astype(np.float32)
    else: return None, 'format tag %d, %d-bit' % (tag, bits)
    dat[1] = pcm or (np.clip(x, -1, 1) * 32767).astype('<i2').tobytes()
    chunks = [c for c in chunks if c[0] != b'fact']
    fmt[1] = struct.pack('<HHIIHH', 1, ch, rate, rate * ch * 2, ch * 2, 16)
    body = b''.join(c[0] + struct.pack('<I', len(c[1])) + c[1] + (b'\0' if len(c[1]) & 1 else b'') for c in chunks)
    return b'RIFF' + struct.pack('<I', 4 + len(body)) + b'WAVE' + body, '%s %d-bit -> 16-bit PCM' % ({3: 'float', 2: 'MS ADPCM', 17: 'IMA ADPCM'}.get(tag, 'PCM'), bits)

def wav_add_cue(data):
    """a looping .wav without a cue chunk -> same wav with one cue point at the sampler loop start (or 0); None if not a RIFF wav"""
    import struct
    if data[:4] != b'RIFF' or data[8:12] != b'WAVE': return None
    i, start = 12, 0
    while i + 8 <= len(data):
        cid = data[i:i + 4]; sz = struct.unpack('<I', data[i + 4:i + 8])[0]
        if cid == b'smpl' and sz >= 60: start = struct.unpack('<I', data[i + 8 + 44:i + 8 + 48])[0]
        i += 8 + sz + (sz & 1)
    cue = b'cue ' + struct.pack('<II', 28, 1) + struct.pack('<II4sIII', 1, start, b'data', 0, 0, start)
    body = data[12:] + cue
    return b'RIFF' + struct.pack('<I', 4 + len(body)) + b'WAVE' + body

def sounds(m, c):
    ren = {}
    rp = os.path.join(c.content, 'maps', c.addon + '_sound_renames.json')
    if os.path.exists(rp):
        for old, new in json.load(open(rp)).items():
            ren['sounds/' + os.path.splitext(old.lower())[0] + '.vsnd'] = new
    have = set()
    sd = os.path.join(c.content, 'sounds')
    for dp, _, fs in os.walk(sd):
        for f in fs: have.add(os.path.relpath(os.path.join(dp, f), c.content).replace(os.sep, '/').lower())
    evp = os.path.join(c.content, 'soundevents', 'soundevents_addon.vsndevts')
    ev = open(evp, encoding='utf-8').read()
    prefix = re.sub(r'^(mg|de|jb|ba|cs|surf|bhop|kz)_', '', c.addon).replace('_', '')
    added = {}; fixed = 0; missing = set(); extracted = set(); looped = set()
    pcm_done = set(); converted = []
    for e in m.by_class('ambient_generic'):
        msg = m.P(e, 'message', '')
        if not msg or not msg.lower().endswith('.vsnd'): continue
        key = msg.lower().replace('\\', '/')
        src = ren.get(key)
        if src is None:
            base = os.path.splitext(key)[0]
            src = next((h for h in have if os.path.splitext(h)[0] == base), None)
        if src is None and c.cs2v and c.cs2v.has(key + '_c'): continue        # stock CS2 sound file
        if src is None and c.src:
            stem = 'sound/' + os.path.splitext(key[len('sounds/'):])[0]
            for ext in ('.wav', '.mp3'):
                if c.src.has(stem + ext):
                    data = c.src.read(stem + ext)
                    if data is None: break                                   # waiting on a VPK chunk
                    src = 'sounds/' + stem[len('sound/'):] + ext
                    c.write(src, data); extracted.add(src); break
        if src is None: missing.add(msg); continue
        if src.endswith('.wav') and src not in pcm_done:
            pcm_done.add(src)
            wd = c.files.get(src)
            if wd is None and os.path.exists(os.path.join(c.content, src)): wd = open(os.path.join(c.content, src), 'rb').read()
            if wd:
                nw, note = wav_to_pcm16(wd)
                if nw: c.write(src, nw); converted.append('%s (%s)' % (os.path.basename(src), note))
                elif note: c.todo.append('%s is %s, which CS2 can\'t compile (the tools can crash on it when the map loads): re-encode it as 16-bit PCM wav' % (src, note))
        vsnd = os.path.splitext(src)[0] + '.vsnd'
        evname = '%s.%s' % (prefix, re.sub(r'[^a-z0-9_]', '_', os.path.splitext(os.path.basename(src))[0].lower()).strip('_'))
        sf = int(m.P(e, 'spawnflags', '0') or 0)
        try: radius = float(m.P(e, 'radius', '1250') or 1250)
        except ValueError: radius = 1250.0
        everywhere = bool(sf & 1) or radius <= 0        # Source 1: radius 0 plays everywhere (was clamped to a 64 u event)
        if evname not in added:
            added[evname] = SOUND_EVENT % dict(comment='ambient_generic "%s"%s' % (m.name(e), ' (play everywhere)' if everywhere else ''),
                                               name=evname, base='amb.looping.stereo.base' if everywhere else 'amb.base', vol=min(1.0, float(m.P(e, 'health', '10') or 10) / 10),
                                               vsnd=vsnd, radius=100000.0 if everywhere else max(radius, 64), far=1.0 if everywhere else 0.0)
            if not (sf & 32):
                data = c.files.get(src)
                if data is None and os.path.exists(os.path.join(c.content, src)): data = open(os.path.join(c.content, src), 'rb').read()
                if src.endswith('.wav') and data and b'cue ' not in data and wav_add_cue(data):
                    c.write(src, wav_add_cue(data)); looped.add(src)
                elif not (src.endswith('.wav') and data and b'cue ' in data):
                    c.todo.append('ambient_generic %s is set to loop but %s has no loop cue points, so it will play once in CS2' % (m.name(e) or '(unnamed)', src))
        m.setp(e, 'message', evname); fixed += 1
    new = {k: v for k, v in added.items() if '"%s"' % k not in ev}
    if new:
        block = '\n\t///////////////////////////////////////////////////////////\n\t/////////////// MAP SOUNDS - added by the CS2 post-import clean (ambient_generic)\n\n' + '\n'.join(new.values())
        i = ev.rstrip().rfind('}')
        ev = ev[:i] + block + ev[i:]
    # ranged music: CS2 culls an out-of-range voice and a non-looping one never comes back; keep it playing silently (rangedmusic.py)
    import rangedmusic
    def _len(vsnd):
        stem = os.path.splitext(vsnd)[0]
        for x in ('.wav', '.mp3'):
            d = c.files.get(stem + x)
            if d is None and os.path.exists(os.path.join(c.content, stem + x)): d = open(os.path.join(c.content, stem + x), 'rb').read()
            if d: return rangedmusic.length_of_bytes(d)
        return None
    ev, kept = rangedmusic.apply_text(ev, _len)
    if new or kept: c.write('soundevents/soundevents_addon.vsndevts', ev)
    if kept: c.log.append('ranged music kept playing silently out of range, so it resumes when players come back (voice_culling_threshold -1): %s' % '; '.join(kept)[:600])
    if fixed: c.log.append('%d ambient_generics pointed at %d new soundevents (%s) instead of raw .vsnd paths' % (fixed, len(added), ', '.join(sorted(added))))
    if extracted: c.log.append('stock CS:GO sounds extracted from the CS:GO VPK into the addon: %s' % ', '.join(sorted(extracted)))
    if converted: c.log.append('wavs re-encoded to 16-bit PCM: %s' % ', '.join(converted))
    if looped: c.log.append('looping sounds given a cue point (CS2 only loops wavs with markers; start taken from the smpl loop when there is one): %s' % ', '.join(sorted(looped)))
    if missing: c.todo.append('ambient_generic sounds not in the addon (stock CS:GO sounds or not packed in the BSP): %s' % ', '.join(sorted(missing))[:600])

# ------------------------------------------------------------------ door sounds
DOOR_KEYS = (('noise1', ('OnOpen', 'OnClose')), ('noise2', ('OnFullyOpen', 'OnFullyClosed')))
# CS:GO filled an empty (or "0") move sound with these (Source SDK 2013 doors.cpp CBaseDoor::Precache, UTIL_ValidateSoundName); CS:GO's
# scripts/game_sounds_world.txt plays ~doors/default_move.wav at volume 0.2 for both. The arrive defaults are common/null.wav (silent),
# Door Silent (spawnflags 4096) doors play nothing, func_movelinear has no defaults. CS2 has no event of either name (8 Nov 2026).
DOOR_DEFAULT_MOVE = {'func_door': 'DoorSound.DefaultMove', 'func_door_rotating': 'RotDoorSound.DefaultMove'}
def vmf_door_sounds(vmfpath):
    """(classname, targetname, [origin or brush centre], {noise1/noise2: sound}) for every CS:GO door with sounds, the default
    move sound included (DOOR_DEFAULT_MOVE)"""
    root = vmfmod.parse(open(vmfpath, encoding='utf-8', errors='replace').read())
    out = []
    for e in root.ch:
        if e.name != 'entity' or (e.get('classname') or '').lower() not in ('func_door', 'func_door_rotating', 'func_movelinear'): continue
        snd = {k: e.get(k) for k, _ in DOOR_KEYS if e.get(k) and e.get(k) != '0'}
        cl = e.get('classname').lower()
        try: silent = int(float(e.get('spawnflags') or 0)) & 4096
        except ValueError: silent = 0
        if 'noise1' not in snd and cl in DOOR_DEFAULT_MOVE and not silent: snd['noise1'] = DOOR_DEFAULT_MOVE[cl]
        if not snd: continue
        pts = [[float(x) for x in p.split()] for s in e.ch if s.name == 'solid' for f in s.ch if f.name == 'side'
               for p in re.findall(r'\(([^)]+)\)', f.get('plane', ''))]
        cen = [sum(p[i] for p in pts) / len(pts) for i in range(3)] if pts else None
        org = [float(x) for x in e.get('origin').split()[:3]] if e.get('origin') else None
        out.append((e.get('classname').lower(), e.get('targetname') or '', [x for x in (org, cen) if x], snd))
    return out

def door_sounds(m, c, vmfpath):
    """func_door / func_door_rotating noise1 (move) and noise2 (stop): the importer drops them (and CS2 plays nothing for .vsnd
    paths there), so each sound becomes a soundevent and each door gets a point_soundevent per sound (source entity = the door),
    started from the door's own outputs: OnOpen/OnClose for noise1, OnFullyOpen/OnFullyClosed for noise2."""
    if not os.path.exists(vmfpath): return
    evp = os.path.join(c.content, 'soundevents', 'soundevents_addon.vsndevts')
    ev = c.files.get('soundevents/soundevents_addon.vsndevts')
    ev = ev.decode('utf-8') if ev else open(evp, encoding='utf-8').read()
    prefix = re.sub(r'^(mg|de|jb|ba|cs|surf|bhop|kz)_', '', c.addon).replace('_', '')
    added = {}; missing = set(); unmatched = 0; k = 0; named = 0; nse = 0; dflt = 0; used = set(); used_ev = set()
    taken = {m.name(x).lower() for x in m.entities() if m.name(x)}     # rerun-safe: port_door_N never reuses a name, outputs are never doubled
    doors = [e for e in m.by_class('func_door', 'func_door_rotating', 'func_movelinear')]
    def spots(e):
        bb = m.bounds(e)
        return [m.origin(e)] + ([[(a + b) / 2 for a, b in zip(*bb)]] if bb else [])
    for cls, name, where, snd in vmf_door_sounds(vmfpath):
        # an unnamed CS:GO door may already be port_door_N from an earlier run: it stays a candidate, so a rerun can't hand its sound to a neighbour
        pool = [e for e in doors if m.cls(e).lower() == cls and e not in used and
                (m.name(e).lower() == name.lower() or (not name and m.name(e).lower().startswith('port_door_')))]
        best = None
        if len(pool) == 1 and name: best = pool[0]
        elif pool and where:
            d2 = lambda e: min(sum((a - b) ** 2 for a, b in zip(p, q)) for p in spots(e) for q in where)
            cand = min(pool, key=d2)
            if d2(cand) < 64 ** 2: best = cand
        if best is None: unmatched += 1; continue
        used.add(best); e = best
        for key, outs in DOOR_KEYS:
            msg = snd.get(key)
            if not msg: continue
            evname = getattr(c, 'soundscript_events', {}).get(msg.lower())   # a soundscript name, defined by the soundscripts step
            if evname is None and '.' in msg and not os.path.splitext(msg)[1].lower() in ('.wav', '.mp3', '.vsnd'):
                missing.add(msg + ' (soundscript name: run the soundscripts step first)'); continue
            if evname is None:
                rel = msg.lower().replace('\\', '/'); rel = rel[len('sounds/'):] if rel.startswith('sounds/') else rel
                stem = os.path.splitext(rel)[0]
                src = next(('sounds/' + stem + x for x in ('.wav', '.mp3') if c.exists('sounds/' + stem + x)), None)
                if src is None and c.cs2v and c.cs2v.has('sounds/' + stem + '.vsnd_c'): src = 'sounds/' + stem + '.vsnd'
                if src is None and c.src:
                    for x in ('.wav', '.mp3'):
                        if c.src.has('sound/' + stem + x):
                            data = c.src.read('sound/' + stem + x)
                            if data is None: break
                            src = 'sounds/' + stem + x; c.write(src, data); break
                if src is None: missing.add(msg); continue
                evname = '%s.door_%s' % (prefix, re.sub(r'[^a-z0-9_]', '_', os.path.basename(stem)).strip('_'))
                if evname not in added:
                    added[evname] = SOUND_EVENT % dict(comment='func_door %s (%s)' % (key, msg), name=evname, base='amb.base', vol=1.0,
                                                       vsnd=os.path.splitext(src)[0] + '.vsnd', radius=1250.0, far=0.0)
            dn = m.name(e)
            if not dn:
                k += 1
                while 'port_door_%d' % k in taken: k += 1
                dn = 'port_door_%d' % k; taken.add(dn); named += 1; m.setp(e, 'targetname', dn)
            sp = spots(e)[-1]
            sn = '%s_%s_snd' % (dn, key)
            if not any(m.name(x) == sn for x in m.by_class('point_soundevent')):
                used_ev.add(evname)
                m.new_entity('point_soundevent', sp, {'targetname': sn, 'soundName': evname, 'sourceEntityName': dn,
                                                      'startOnSpawn': '0', 'toLocalPlayer': '0', 'stopOnNew': '1'})
                nse += 1
            have = {tuple(x.lower() for x in m.conn_tuple(cc)[:3]) for cc in m.conns(e)}
            for out in outs:
                if (out.lower(), sn.lower(), 'startsound') not in have: m.add_conn(e, out, sn, 'StartSound')
            if key == 'noise1' and msg in DOOR_DEFAULT_MOVE.values(): dflt += 1
    new = {kk: v for kk, v in added.items() if '"%s"' % kk not in ev}
    if new:
        block = '\n\t///////////////////////////////////////////////////////////\n\t/////////////// DOOR SOUNDS - added by the CS2 post-import clean (func_door noise1/noise2)\n\n' + '\n'.join(new.values())
        i = ev.rstrip().rfind('}')
        c.write('soundevents/soundevents_addon.vsndevts', ev[:i] + block + ev[i:])
    if nse: c.log.append('door sounds: %d point_soundevents (%s), started by the doors\' OnOpen/OnClose (noise1) and OnFullyOpen/OnFullyClosed (noise2); %d unnamed doors named port_door_N' % (nse, ', '.join(sorted(set(added) | used_ev)), named))
    if dflt: c.log.append("door sounds: %d CS:GO doors had no move sound and played CS:GO's default (DoorSound.DefaultMove / RotDoorSound.DefaultMove: doors/default_move.wav at volume 0.2); they get it too" % dflt)
    if unmatched: c.todo.append('door sounds: %d CS:GO doors with sounds could not be matched in the vmap' % unmatched)
    if missing: c.todo.append('door sounds not found in the addon, CS2 or CS:GO: %s' % ', '.join(sorted(missing)))

# ------------------------------------------------------------------ static overlays
OVERLAY_VMAT = '''// Static overlay (CS2 post-import clean, alpha taken from the original texture): transparent background via a translucency mask.
// Colour: %(col)s   Mask: %(mask)s

Layer0
{
	shader "csgo_static_overlay.vfx"

	//---- Blend Mode ----
	F_BLEND_MODE 1

	//---- Lighting ----
	F_LIT 1

	//---- Color ----
	g_vColorTint "[1.000000 1.000000 1.000000 0.000000]"
	TextureColor "%(col)s"

	//---- Translucent ----
	g_flOpacityScale "1.000"
	TextureTranslucency "%(mask)s"

	//---- Normal Map ----
	TextureNormal "materials\\default\\default_normal.tga"

	//---- Roughness ----
	TextureRoughness "materials\\default\\default_rough.tga"

	//---- Metalness ----
	TextureMetalness "materials\\default\\default_metal.tga"
}
'''
def overlay_materials(m):
    mats = set()
    for n, _ in m.walk():
        if m.type(n) == b'CMapStaticOverlay':
            md = m.g(n, b'meshData')
            for x in m.g(md, b'materials') or []: mats.add(x.decode().lower())
    return sorted(mats)

def overlays(m, c, only=None):
    """only: retry just these materials (used after the assets pass, which can rebuild overlay vmats from CS:GO).
    Reads the vmat / colour texture from this run's output first, then the addon."""
    from PIL import Image
    import io as _io
    mats = only if only is not None else overlay_materials(m); done = []; skipped = []; stock = []
    cs2v = getattr(c, 'cs2v', None)
    for mat in mats:
        vp = os.path.join(c.content, mat)
        if mat in c.files: txt = c.files[mat].decode('utf-8', 'replace')
        elif os.path.exists(vp): txt = open(vp, encoding='utf-8', errors='replace').read()
        elif cs2v is not None and cs2v.has(mat + '_c'): stock.append(mat); continue   # CS2 ships it: its own compiled material is used
        else: skipped.append(mat + ' (vmat not in addon)'); continue
        if 'csgo_static_overlay' in txt and 'TextureTranslucency' in txt: continue
        mcol = re.search(r'TextureColor"?\s+"([^"]+)"', txt)
        if not mcol: skipped.append(mat + ' (no TextureColor)'); continue
        col = mcol.group(1); colrel = col.replace('\\', '/'); cp = os.path.join(c.content, colrel)
        if colrel in c.files: cp = _io.BytesIO(c.files[colrel])
        elif not os.path.exists(cp): skipped.append(mat + ' (colour texture %s missing)' % col); continue
        im = Image.open(cp)
        a = im.getchannel('A') if 'A' in im.getbands() else None
        if a is None or a.getextrema()[0] == 255:
            # opaque overlay: still needs csgo_static_overlay, or it z-fights the wall it sits on (ttt_minecraft's coal/iron ore
            # patches). The material is usually on brush faces too, so the overlays get their own <name>_overlay.vmat (full mask).
            omat = mat[:-5] + '_overlay.vmat'; mask_rel = os.path.splitext(col)[0] + '_overlaymask.png'
            b = _io.BytesIO(); Image.new('L', (4, 4), 255).save(b, 'PNG'); c.write(mask_rel.replace('\\', '/'), b.getvalue())
            c.write(omat, OVERLAY_VMAT % dict(col=col.replace('/', '\\'), mask=mask_rel.replace('/', '\\')))
            n = 0
            for node, _ in m.walk():
                if m.type(node) != b'CMapStaticOverlay': continue
                md = m.g(node, b'meshData')
                if md is None: continue
                ms = dmx.get(m.E[md], b'materials') or []
                if any(x.lower() == mat.encode() for x in ms):
                    dmx.set_(m.E[md], b'materials', dmx.ARR + dmx.T_STR, [omat.encode() if x.lower() == mat.encode() else x for x in ms]); n += 1
            done.append('%s (opaque, %d overlays -> %s)' % (os.path.basename(mat), n, os.path.basename(omat))); continue
        mask_rel = os.path.splitext(col)[0] + '_mask.png'
        b = _io.BytesIO(); a.convert('L').save(b, 'PNG')
        c.write(mask_rel.replace('\\', '/'), b.getvalue())
        c.write(mat, OVERLAY_VMAT % dict(col=col.replace('/', '\\'), mask=mask_rel.replace('/', '\\')))
        done.append(os.path.basename(mat))
    if done: c.log.append('%d static overlay materials -> csgo_static_overlay with translucency masks from the original alpha: %s' % (len(done), ', '.join(done)))
    c.overlay_skipped = skipped; c.overlay_stock = stock
    if skipped: c.todo.append('overlay materials not converted: %s' % '; '.join(skipped)[:800])
    if stock and only is None:   # listed before 20 Dec 2026 as "vmat not in addon"; Valve's own decals carry F_OVERLAY (most of these, checked on 12 ports)
        c.todo.append('overlays on stock CS2 materials (not in the addon; CS2\'s own is used): `assets.py overlay-decals ... --cs2 <CS2 game/csgo>` '
                      'lists any without F_OVERLAY: %s' % ', '.join(stock)[:600])

# ------------------------------------------------------------------ sky: env_sky material + moondomes for dropped sky brushes
SKY_VMAT = """// CS2 sky rebuilt from the CS:GO %(name)s six-face skybox, stitched into a 2:1 equirectangular panorama
// (same face/orientation convention as the mario_party / yolo / super_tower ports). Used by env_sky.

Layer0
{
    shader "sky.vfx"

    //---- Texture ----
    SkyTexture "materials\\skybox\\%(png)s.png"
}
"""
MOONDOME_VMAT = """// Moondome: mesh material that shows the sky, like legacy CS:GO toolsskybox (csgo_moondome shader:
// unlit, samples the sky cubemap by view direction, casts no shadows). Cube map = the same panorama env_sky uses,
// so it lines up with the real sky. TextureColor is a plain white tile so the cubemap shows through untinted.

Layer0
{
	shader "csgo_moondome.vfx"

	//---- Shadows ----
	F_DO_NOT_CAST_SHADOWS 1

	//---- Color ----
	g_vColorTint "[1.000000 1.000000 1.000000 0.000000]"
	TextureColor "materials\\skybox\\%(png)s_moondome_color.png"

	//---- Cube Parallax ----
	g_flCubeParallax "0.000"

	//---- Fog ----
	g_bFogEnabled "0"

	//---- Texture ----
	TextureCubeMap "materials\\skybox\\%(png)s.png"
}
"""
MOONDOME_SHELLS = False      # True: rebuild dropped sky brushes as csgo_moondome boxes instead of toolsskybox

def vmf_sky_brushes(vmfpath):
    root = vmfmod.parse(open(vmfpath, encoding='utf-8', errors='replace').read())
    boxes = []; odd = 0
    solids = [s for w in root.ch if w.name == 'world' for s in w.ch if s.name == 'solid']
    solids += [s for e in root.ch if e.name == 'entity' and (e.get('classname') or '').lower() == 'func_detail' for s in e.ch if s.name == 'solid']
    for so in solids:
        sides = [sd for sd in so.ch if sd.name == 'side']
        if not sides or not all((sd.get('material') or '').lower() in ('tools/toolsskybox', 'tools/toolsskybox2d') for sd in sides): continue
        pts = []; axis_ok = True
        for sd in sides:
            p = [[float(x) for x in t.split()] for t in re.findall(r'\(([^)]*)\)', sd.get('plane'))]
            pts += p
            n = [(p[1][(k + 1) % 3] - p[0][(k + 1) % 3]) * (p[2][(k + 2) % 3] - p[0][(k + 2) % 3]) - (p[1][(k + 2) % 3] - p[0][(k + 2) % 3]) * (p[2][(k + 1) % 3] - p[0][(k + 1) % 3]) for k in range(3)]
            if sum(1 for x in n if abs(x) > 1e-6) != 1: axis_ok = False
        if not axis_ok or len(sides) != 6: odd += 1; continue
        boxes.append(([min(p[k] for p in pts) for k in range(3)], [max(p[k] for p in pts) for k in range(3)]))
    return boxes, odd

def sky_pass(m, c, vmfpath):
    import io as _io
    from PIL import Image
    skies = m.by_class('env_sky')
    skymat = (m.P(skies[0], 'skyname', '') if skies else '').lower().replace('\\', '/')
    png = os.path.splitext(os.path.basename(skymat))[0] if skymat else ''
    have_sky = bool(skymat) and ((c.cs2v and c.cs2v.has(skymat + '_c')) or c.exists(skymat))
    built = False
    if skymat and not have_sky and c.src:
        name = png
        faces, half = skymod.load_faces(c.src, name)
        if faces is None and half == 'need': return            # rerun after staging the VPK chunk
        if faces is None and name.endswith('_hdr'): faces, half = skymod.load_faces(c.src, name[:-4])
        if faces is None:
            c.todo.append('env_sky %s: could not rebuild (%s) - pick a stock CS2 sky' % (skymat, half))
        else:
            pano = skymod.equirect(faces, half, 2048)
            b = _io.BytesIO(); pano.save(b, 'PNG'); c.write('materials/skybox/%s.png' % png, b.getvalue())
            c.write(skymat, SKY_VMAT % dict(name=name, png=png)); built = have_sky = True
            c.log.append('env_sky %s: rebuilt from the six CS:GO faces%s' % (skymat, ' (HDR, tone mapped)' if 'hdr' in name else ''))
    boxes, odd = vmf_sky_brushes(vmfpath) if os.path.exists(vmfpath) else ([], 0)
    if not boxes:
        if odd: c.todo.append('%d non-box sky brushes in the VMF were not rebuilt as moondomes' % odd)
        return
    if not have_sky:
        c.todo.append('%d sky brushes dropped by the importer were not rebuilt - no usable sky material' % len(boxes)); return
    tm = V.Map(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'box_template.vmap'))
    tnode = tm.children(tm.world)[0]
    # a map with a 3D skybox needs real toolsskybox faces: a moondome is drawn on top of the 3D skybox and hides it
    three_d = 'sky_camera' in open(vmfpath, encoding='utf-8', errors='replace').read().lower() or bool(m.by_class('skybox_reference'))
    # toolsskybox by default: the sun and sky light bake through it, but not through a moondome (ttt_minecraft: open areas under the
    # rebuilt sky brushes baked pitch black, 29 Oct 2026). Moondomes only when asked for (MOONDOME_SHELLS, e.g. several skies in one map).
    use_moondome = MOONDOME_SHELLS and not three_d
    mdome = 'materials/skybox/%s_moondome.vmat' % png if use_moondome else 'materials/tools/toolsskybox.vmat'
    if use_moondome and not c.exists('materials/skybox/%s.png' % png):
        # stock CS2 sky: the moondome still needs the panorama as its cube map, or it compiles as an error material (mg_pirates)
        faces, half = skymod.load_faces(c.src, png) if c.src else (None, 'no CS:GO source')
        if faces is None and png.endswith('_hdr') and c.src: faces, half = skymod.load_faces(c.src, png[:-4])
        if faces is None:
            if half == 'need': return
            mdome = 'materials/tools/toolsskybox.vmat'
            c.todo.append('moondome cube map for %s could not be built (%s): sky brushes rebuilt with toolsskybox' % (skymat, half))
        else:
            b = _io.BytesIO(); skymod.equirect(faces, half, 2048).save(b, 'PNG'); c.write('materials/skybox/%s.png' % png, b.getvalue())
    if mdome.startswith('materials/skybox/') and not c.exists(mdome):
        c.write(mdome, MOONDOME_VMAT % dict(png=png))
        b = _io.BytesIO(); Image.new('RGB', (4, 4), (255, 255, 255)).save(b, 'PNG'); c.write('materials/skybox/%s_moondome_color.png' % png, b.getvalue())
    for mn, mx in boxes:
        memo = {}; nid = [m.next_node_id()]
        j = m.import_subtree(tm, tnode, memo, nid)
        md = m.g(j, b'meshData')
        dmx.set_(m.E[md], b'materials', dmx.ARR + dmx.T_STR, [mdome.encode()])
        dmx.set_(m.E[j], b'origin', dmx.T_V3, [0.0, 0.0, 0.0])
        for st in m.g(m.g(md, b'vertexData'), b'streams'):
            if m.E[st]['name'].startswith(b'position'):
                a = dmx.geta(m.E[st], b'data'); pts = a[2]
                ctr = [sum(p[k] for p in pts) / len(pts) for k in range(3)]
                a[2] = [[mx[k] if p[k] > ctr[k] else mn[k] for k in range(3)] for p in pts]
        dmx.geta(m.E[m.world], b'children')[2].append(j)
    c.log.append('restored %d sky brushes (dropped by the importer) as %s meshes using %s' % (len(boxes), ('toolsskybox (3D skybox map)' if three_d else 'toolsskybox') if 'tools/' in mdome else 'moondome', mdome))
    if odd: c.todo.append('%d non-box sky brushes in the VMF were not rebuilt as moondomes' % odd)

# ------------------------------------------------------------------ visibility hints
def vis_hints(m, c, cell=512):   # unused: the old grid hints, replaced by visfit.run (the `vis` step)
    if m.by_class('visibility_hint'): return
    boxes = []
    for n, _ in m.walk():
        if m.type(n) == b'CMapMesh':
            md = m.g(n, b'meshData'); mats = [x.decode() for x in m.g(md, b'materials') or []]
            if mats and all('moondome' in x or x.startswith('materials/tools/') for x in mats): continue
            pts = m.mesh_points(n)
            if pts: boxes.append(([min(p[k] for p in pts) for k in range(3)], [max(p[k] for p in pts) for k in range(3)], len(pts)))
    if not boxes: return
    lo = [min(b[0][k] for b in boxes) for k in range(3)]; hi = [max(b[1][k] for b in boxes) for k in range(3)]
    def add(mn, mx, t):
        o = [(a + b) / 2 for a, b in zip(mn, mx)]
        m.new_entity('visibility_hint', o, {'box_mins': ' '.join('%g' % (a - b) for a, b in zip(mn, o)),
                                            'box_maxs': ' '.join('%g' % (a - b) for a, b in zip(mx, o)), 'hintType': str(t)})
    add([x - 256 for x in lo], [x + 256 for x in hi], 9)
    import math as _m
    occ = collections.Counter(); dens = collections.Counter()
    for mn, mx, nv in boxes:
        r = [range(int(_m.floor(mn[k] / cell)), int(_m.floor((mx[k] - 1e-3) / cell)) + 1) for k in range(3)]
        cells = [(i, j, kk) for i in r[0] for j in r[1] for kk in r[2]]
        if len(cells) > 4000: continue                                   # giant shells (big outer walls) don't define play space
        for ce in cells: occ[ce] = 1; dens[ce] += nv / len(cells)
    left = set(occ); n3 = 0
    while left:
        i, j, k = min(left)
        x1 = i
        while (x1 + 1, j, k) in left: x1 += 1
        y1 = j
        while all((x, y1 + 1, k) in left for x in range(i, x1 + 1)): y1 += 1
        z1 = k
        while all((x, y, z1 + 1) in left for x in range(i, x1 + 1) for y in range(j, y1 + 1)): z1 += 1
        for x in range(i, x1 + 1):
            for y in range(j, y1 + 1):
                for z in range(k, z1 + 1): left.discard((x, y, z))
        add([i * cell, j * cell, k * cell], [(x1 + 1) * cell, (y1 + 1) * cell, (z1 + 1) * cell], 3); n3 += 1
    dense = [ce for ce, d in dens.items() if d > 1500]
    for i, j, k in dense: add([i * cell, j * cell, k * cell], [(i + 1) * cell, (j + 1) * cell, (k + 1) * cell], 2)
    c.log.append('visibility hints: lowest 1 (whole map incl. void), low %d (cells with geometry), medium %d (densest cells only)' % (n3, len(dense)))

# ------------------------------------------------------------------ step names
# Every key run() below acts on (its name-in-steps tests) plus csgocompat's passes. run_pass.py / run_c.py refuse any other name
# before they run or write anything: a typo used to run nothing, exit 0 and be logged as a pass that ran (20 Dec 2026).
# tools/tests/test_passnames.py checks this set against run()'s body.
KNOWN_STEPS = frozenset((
    'alpha', 'assets', 'beams', 'cmd', 'colorcorrect', 'compat', 'culled', 'dead', 'displaybrush', 'doors', 'droppedio', 'equip',
    'facescale', 'fire', 'fullbright', 'gravity', 'io', 'launch', 'lightbright', 'lightcal', 'lightcal_apply', 'lights', 'matflags',
    'matscroll', 'merge', 'momentum', 'nullparams', 'numnames', 'origindup', 'overlaydepth', 'overlayfix', 'overlays', 'ovlquads',
    'particles', 'pbr', 'physpush', 'probefix', 'probes', 'propshadows', 'push', 'radar', 'relight', 'renderamt', 'rendermode', 'ropes',
    'roundcfg', 'score', 'sky', 'skyvis', 'smoke', 'sounds', 'soundscapes', 'soundscripts', 'spawndropfix', 'spawnlift', 'spawnliftfix',
    'speed', 'splitfaces', 'spotbeam', 'steam', 'texlights', 'thintrig', 'thintrigfix', 'toolpaths', 'trigmat', 'trigsplit',
    'underwaterfog', 'vis', 'wall', 'waterprobe')) | frozenset(csgocompat.PASSES)


def parse_names(text, known, what='pass'):
    """'a,b,c' -> ([names], [error lines]). Empty items are dropped; an unknown name gets difflib's closest known keys."""
    import difflib
    names = [x.strip() for x in (text or '').split(',') if x.strip()]
    errs = []
    for n in names:
        if n in known: continue
        near = difflib.get_close_matches(n, sorted(known), n=3, cutoff=0.6)
        errs.append('unknown %s %r%s' % (what, n, ' (did you mean %s?)' % ', '.join(near) if near else ''))
    if not names: errs.append('no %s names given' % what)
    return names, errs


def names_or_exit(text, known, prog, what='pass', usage=''):
    """parse_names for a CLI: prints the errors to stderr and exits 2 (nothing run, nothing written) when any name is unknown"""
    names, errs = parse_names(text, known, what)
    if errs:
        for e in errs: print('%s: %s' % (prog, e), file=sys.stderr)
        print('%s: nothing run, nothing written. Known %s names: %s%s' % (prog, what, ', '.join(sorted(known)), ('\n' + usage) if usage else ''),
              file=sys.stderr)
        sys.exit(2)
    return names


# ------------------------------------------------------------------ main
def run(addon, root, passes=None):
    c = Ctx(addon, root)
    vp = os.path.join(c.content, 'maps', addon + '.vmap')
    m = V.Map(vp)
    steps = passes or ['merge', 'io', 'wall', 'equip', 'launch', 'push', 'cmd', 'roundcfg', 'score', 'speed', 'gravity', 'momentum', 'dead', 'trigmat', 'toolpaths', 'trigsplit', 'thintrig', 'spawnlift', 'spawndropfix', 'rendermode', 'renderamt', 'steam', 'smoke', 'fire', 'particles', 'sounds', 'soundscapes', 'soundscripts', 'doors', 'overlays', 'overlayfix', 'ovlquads', 'facescale', 'culled', 'displaybrush', 'splitfaces', 'sky', 'skyvis', 'vis', 'beams', 'spotbeam', 'ropes', 'lights', 'alpha', 'waterprobe', 'probefix', 'probes', 'radar', 'assets', 'matflags', 'matscroll', 'pbr', 'compat', 'physboxmass', 'origindup', 'droppedio']
    c.steps = steps
    if 'merge' in steps: merge_prefabs(m, c)
    vmfp = os.path.join(root, 'source1', 'maps', addon + '.vmf')
    if ('numnames' in steps or 'io' in steps) and os.path.exists(vmfp): repair.numeric_names(m, c, vmfp)   # "000" -> "0" undone before io
    if 'io' in steps or 'nullparams' in steps: repair.null_params(m, c)        # before restore_io: a "(null)" output would be re-added as a "" duplicate
    if 'io' in steps and os.path.exists(vmfp): restore_io(m, c, vmfp); dropped_report(m, c, vmfp)
    if 'io' in steps: io_fixups(m, c)
    if 'wall' in steps: wall_toggle(m, c)
    if 'equip' in steps: player_equip(m, c)
    if 'launch' in steps: physlaunch.run(m, c)       # before push: physics-only launchers (cannons) aren't player pushes
    if 'push' in steps: trigger_push(m, c)
    if 'cmd' in steps: servercommand(m, c)
    if 'roundcfg' in steps: round_setup(m, c)
    if 'score' in steps: game_score(m, c)
    if 'speed' in steps: speedmod(m, c)
    if 'gravity' in steps: gravity.run(m, c)
    if 'momentum' in steps: momentum.run(m, c)                # Momentum Mod triggers -> io script
    if 'dead' in steps: dead_entities(m, c)
    if 'trigmat' in steps: repair.trigger_materials(m, c)
    if 'trigsplit' in steps: repair.split_triggers(m, c)
    if 'thintrig' in steps or 'thintrigfix' in steps: repair.thin_triggers(m, c, fix='thintrigfix' in steps)   # report; thintrigfix raises them
    if 'spawnlift' in steps or 'spawnliftfix' in steps: repair.spawn_lift(m, c, fix='spawnliftfix' in steps)   # report; spawnliftfix moves them
    if 'spawnlift' in steps or 'spawndropfix' in steps: repair.spawn_drop(m, c, fix='spawndropfix' in steps)   # floating 16-48 u: new builds move them (default); stage D only by name, never on legacy ports
    if 'rendermode' in steps: render_modes(m, c)                # Source 1 numbers -> CS2's three render mode names
    if 'renderamt' in steps: render_alpha(m, c)
    vd = os.path.join(root, 'vpk')
    if os.path.exists(os.path.join(vd, 'cs2_pak01_dir.vpk')):
        c.cs2v = vpk.VPK(os.path.join(vd, 'cs2_pak01_dir.vpk')); csgov = vpk.VPK(os.path.join(vd, 'csgo_pak01_dir.vpk'))
        arcs = {int(f[11:14]): os.path.join(vd, f) for f in os.listdir(vd) if re.match(r'csgo_pak01_\d{3}\.vpk$', f)}
        c.src = assets.Source(c, csgov, arcs)
    if 'toolpaths' in steps: repair.tool_paths(m, c)
    if 'steam' in steps: steam.run(m, c, vmfp)
    if 'smoke' in steps: smokestack.run(m, c, vmfp)          # smoke / dust / embers / trails -> generated particles
    if 'fire' in steps: firefx.run(m, c)
    if 'particles' in steps: particles.run(m, c)               # CS:GO particle system names -> CS2's particle of that name
    if 'physpush' in steps: physpush.run(m, c)
    if 'sounds' in steps: sounds(m, c)
    if 'soundscapes' in steps: soundscape.run(m, c, vmfp)       # before soundscripts: env_soundscape names -> csgo_mega parent + children
    if 'soundscripts' in steps: soundscripts.run(m, c, vmfp)
    if 'doors' in steps: door_sounds(m, c, vmfp)
    if 'overlays' in steps: overlays(m, c)
    if 'overlayfix' in steps or 'overlaydepth' in steps: texfix.overlay_geometry(m, c, vmfp, depth=8.0 if 'overlaydepth' in steps else None)
    if 'ovlquads' in steps: ovlquad.run(m, c)   # overlays on brush entities -> parented quads
    if 'facescale' in steps: texfix.face_scales(m, c, vmfp)
    if 'culled' in steps and os.path.exists(vmfp): repair.culled_faces(m, c, vmfp)
    if 'displaybrush' in steps: repair.display_brushes(m, c)
    if 'splitfaces' in steps: splitfaces.run(m, c)
    if 'sky' in steps: sky_pass(m, c, vmfp)
    if 'vis' in steps: visfit.run(m, c)                  # hints fitted to the play space + sky shells out of vis
    elif 'skyvis' in steps: skyvis.run(m, c)
    if 'beams' in steps: beammod.run(m, c)
    if 'spotbeam' in steps and os.path.exists(vmfp):            # point_spotlight (dropped) / beam_spotlight (kept, draws nothing) -> cones
        import spotbeam
        spotbeam.run(m, c, spotbeam.from_vmf(vmfp))
    if 'ropes' in steps: ropes.run(m, c, vmfp)   # path_particle_rope needs no vmf
    if ('relight' in steps or 'lights' in steps) and 'lightbright' not in steps and os.path.exists(vmfp): lighting.relight(m, c, vmfp)   # every light rebuilt from the VMF
    elif 'lightbright' in steps and os.path.exists(vmfp): lighting.fix_brightness(m, c, vmfp)   # keep the imported lights, fix values in place
    elif 'lights' in steps: lighting.fix_nan_brightness(m, c)
    if ('relight' in steps or 'lights' in steps or 'lightbright' in steps) and os.path.exists(vmfp): lighting.fifty_percent_note(c, vmfp)
    if 'lightcal' in steps or 'lightcal_apply' in steps:     # opt-in: brightness from the compiled CS:GO light list + BSP line traces
        bsp = texlights.find_bsp(c)
        if bsp: lighting.calibrate(m, c, bsp, apply='lightcal_apply' in steps, vmfpath=vmfp)
        else: c.todo.append('lightcal: no BSP staged at <root>/source1/maps/%s.bsp' % addon)
    if 'lights' in steps and texlights.find_bsp(c): daylight.fullbright(m, c, apply=False)    # report only: a BSP with no baked light
    if 'fullbright' in steps: daylight.fullbright(m, c)              # opt-in: unlit world materials, shadowless sun, probes
    if 'colorcorrect' in steps: postfx.color_correction(m, c, vmfp)  # opt-in until one map is seen in game
    if 'underwaterfog' in steps: postfx.underwater(m, c)            # opt-in, after water: a vpost per CS:GO water fog colour
    if 'lights' in steps: lighting.run(m, c)
    if 'alpha' in steps and c.src: assets.fix_alpha(m, c)
    if 'waterprobe' in steps: waterprobe.run(m, c)
    if 'probefix' in steps: probefix.run(m, c)                       # tiles over the voxel cap, origins into open air (7 Dec 2026)
    if 'probes' in steps: probecover.run(m, c)                        # after probefix: its lighting checks report what is left
    if 'radar' in steps: radar.run(m, c, tex=radar.textures_for(c))
    if 'assets' in steps and c.src:
        assets.fix_materials(m, c, c.cs2v, c.src.vpk, c.src.arcs)
        assets.check_models(m, c, c.cs2v)
        plus = sorted(x for x in assets.mesh_materials(m) if '+' in os.path.basename(x))
        if plus: c.todo.append('material file names with "+" (CS:GO animated-texture frames) never compile in CS2 ("fused delimiter"): copy each vmat/png to a name without the +N prefix and repoint the meshes and map_asset_references: %s' % ', '.join(plus))
        retry = [x.split(' (')[0] for x in getattr(c, 'overlay_skipped', []) if x.endswith('(vmat not in addon)') and x.split(' (')[0] in c.files]
        retry += [x for x in getattr(c, 'overlay_stock', []) if x in c.files and x not in retry]   # stock CS2 stubs the assets pass rebuilt
        if retry and 'overlays' in steps:   # overlay vmats the assets pass just rebuilt from CS:GO
            c.todo = [t for t in c.todo if not t.startswith('overlay materials not converted: ')]
            prev = [x for x in c.overlay_skipped if x.split(' (')[0] not in retry]
            stock_left = [x for x in getattr(c, 'overlay_stock', []) if x not in retry]
            overlays(m, c, retry)
            c.overlay_stock = stock_left
            line = [t for t in c.todo if t.startswith('overlays on stock CS2 materials')]
            if line:                                       # the rebuilt ones come off the stock line
                c.todo = [t for t in c.todo if not t.startswith('overlays on stock CS2 materials')]
                if stock_left: c.todo.append(line[0].split(' lists any without F_OVERLAY: ')[0] + ' lists any without F_OVERLAY: ' + ', '.join(stock_left)[:600])
            c.todo = [t for t in c.todo if not t.startswith('overlay materials not converted: ')]
            c.overlay_skipped = prev + c.overlay_skipped
            if c.overlay_skipped: c.todo.append('overlay materials not converted: %s' % '; '.join(c.overlay_skipped)[:800])
    if 'texlights' in steps: texlights.run(m, c)     # opt-in: lights.rad texture lights -> F_SELF_ILLUM / light_rect (needs the BSP)
    if 'matflags' in steps: texfix.material_flags(m, c)
    if 'matscroll' in steps: texfix.texture_scroll(m, c)   # after matflags: TextureScroll -> unlit scrolling vmat
    if 'pbr' in steps:
        import pbrmatch; pbrmatch.run(m, c)                    # after matflags / matscroll: unlit ones are skipped
    if 'physpush' not in steps and 'dead' in steps and any(m.by_class(*physpush.CLASSES)):
        c.todo.append("the map has %d physics props: if player pushes on them feel wrong in game (too easy or too hard for the prop's size), run the physpush step (run_pass.py ... physpush)" % len(m.by_class(*physpush.CLASSES)))
    jp = os.path.join(c.content, 'maps', 'scripts', addon + '_io.js')
    mom = getattr(c, 'momentum', None)
    only_phys = c.phys and not (c.push or c.commands or c.scores or c.speeds or c.gravities or c.spawn_equips or c.items_js or mom)
    if passes and only_phys and os.path.exists(jp):   # follow-up pass: keep the rest of the existing io script
        c.write('maps/scripts/%s_io.js' % addon, physpush.patch_script(open(jp, encoding='utf-8').read(), c.phys))
    only_mom = mom and not (c.push or c.commands or c.scores or c.speeds or c.gravities or c.spawn_equips or c.items_js or c.phys or c.launch)
    if passes and only_mom and os.path.exists(jp):    # follow-up momentum pass: patch the existing io script, keep the rest
        c.write('maps/scripts/%s_io.js' % addon, jsapi.ensure_imports(momentum.patch_script(open(jp, encoding='utf-8').read(), mom)))
    if not (passes and (only_phys or only_mom) and os.path.exists(jp)) and (c.push or c.commands or c.scores or c.speeds or c.gravities or c.spawn_equips or c.items_js or c.phys or c.launch or mom):
        js = gen_script.build(addon, c.script, c.push, c.commands, c.scores, c.speeds, c.gravities, c.spawn_equips, c.items_js, c.phys)
        if c.launch: js = physlaunch.patch_script(js, c.launch)
        if mom: js = jsapi.ensure_imports(momentum.patch_script(js, mom))
        c.write('maps/scripts/%s_io.js' % addon, js)
        if not any(m.name(e) == c.script for e in m.by_class('point_script')):
            spawn = (m.by_class('info_player_counterterrorist') + m.by_class('info_player_terrorist') + m.entities())[0]
            o = m.origin(spawn)
            m.new_entity('point_script', [o[0], o[1], o[2] + 64], {'targetname': c.script, 'cs_script': 'maps/scripts/%s_io.vjs' % addon})
            c.log.append('added point_script %s (maps/scripts/%s_io.js)' % (c.script, addon))
    if 'compat' in steps or any(p in steps for p in csgocompat.PASSES): csgocompat.run(m, c, steps)   # after lights: lightio needs the rebuilt lights
    if 'propshadows' in steps:     # opt-in until one map is seen in game: VMF No Shadows (1) back where the importer wrote 2
        import propshadows
        if os.path.exists(vmfp): propshadows.run(m, c, vmfp)
        else: c.todo.append('propshadows: no VMF at <root>/source1/maps/%s.vmf' % addon)
    if 'origindup' in steps and os.path.exists(vmfp): repair.origin_duplicates(m, c, vmfp)   # report only; stage D origindup deletes
    if 'droppedio' in steps and os.path.exists(vmfp): droppedio.run(m, c, vmfp)   # last, so it sees what our steps converted
    c.log.append('pruned %d orphaned elements' % m.prune())
    c.write('maps/%s.vmap' % addon, m.dumps())
    import datetime
    c.write('maps/%s_cleanup_log.txt' % addon, 'CS2 post-import clean - %s (%s)\n\n' % (addon, datetime.date.today()) +
            '\n'.join('- ' + l for l in c.log) + '\n' + '\n'.join('- TO CHECK: ' + t for t in c.todo) + '\n')
    return c

if __name__ == '__main__':
    addon, root = sys.argv[1], sys.argv[2]
    c = run(addon, root)
    for rel, data in c.files.items():
        p = os.path.join(c.out, rel); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'wb').write(data)
    for rel, data in c.game_files.items():
        p = os.path.join(root, 'out', addon + '_game', rel); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'wb').write(data)
    print('\n'.join(['- ' + l for l in c.log] + ['TO CHECK: ' + t for t in c.todo]))
    if c.need: print('NEED CS:GO archives:', sorted(c.need), '(or these files from the extracted CS:GO content, copied into <root>/embedded/<addon>/:', ', '.join(sorted(c.need_paths)) + ')')
    json.dump({'log': c.log, 'todo': c.todo, 'files': sorted(c.files), 'need': sorted(c.need), 'need_paths': sorted(c.need_paths),
               # docs/reference/compatibility.md: stage C edits the map and proves nothing about it: not compiled, not seen in Hammer or in game
               'level': 'untested', 'manual_check_required': True}, open(os.path.join(root, 'out', addon + '_result.json'), 'w'), indent=1)
