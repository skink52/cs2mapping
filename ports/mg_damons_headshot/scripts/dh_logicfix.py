"""mg_damons_headshot 13 Dec 2026: CS:GO logic that CS2 drops, moved to the io script.
- logic_case_weapon AddOutput "weapon_x 1" on weapon_equip -> RunScriptInput Weapon_weapon_x
- weapontrigger -> weapon_equip TriggerForActivatedPlayer -> RunScriptInput Equip (strip, knife + the round's weapon)
- random_arena_case AddOutput "target X" on teleporter_for_t/ct -> RunScriptInput DestT_X / DestCT_X
- logic_auto teleporter Enable at 8.05 s -> also RunScriptInput TeleOn (script sweeps players inside: CS2 doesn't
  teleport players already inside a trigger when it is enabled); case 7 teleporter Disable -> also TeleOff
- case 7 spawn battle: the spawn-room weapontrigger is enabled with everyone inside -> RunScriptInput SweepEquip; it is
  renamed weapontrigger_spawn so the script can reset per round (it starts disabled, the arena ones enabled)
- !activator SetDamageFilter falldmgoff -> also RunScriptInput NoFall
- drop the bogus "Falldmg Disabled" command (Cmd_6) and the pipeline's sv_airaccelerate 2000 (the map sets 150)
- prop_dynamic_glow -> prop_dynamic glowstate 3 (no CS2 class)
- overlays with mat_comon_006 removed (not packed in CS:GO either, so they never drew)"""
import sys
sys.path.insert(0, r'C:/source1/cs2mapping/tools')
from vmapedit import Map
import dmx
path, dry = sys.argv[1], '--dry' in sys.argv
m = Map(path)
SCRIPT = 'mg_damons_headshot_io_script'
log = []
ents = m.entities()

def rewrite(e, fn):
    a = dmx.geta(m.E[e], b'connectionsData')
    if not a or not a[2]: return
    orig = list(a[2]); a[2][:] = []
    for ci in orig:
        t = m.conn_tuple(m.E[ci])
        r = fn(t)
        if r is None: a[2].append(ci); continue
        for nt in r:
            if nt == 'keep': a[2].append(ci)
            else: m.add_conn(e, *nt)

# rename the start-disabled (spawn room) weapontrigger pieces
for e in m.by_class('trigger_multiple'):
    if m.name(e) == 'weapontrigger' and m.P(e, 'StartDisabled', '0') == '1':
        m.setp(e, 'targetname', 'weapontrigger_spawn'); log.append('weapontrigger at %s -> weapontrigger_spawn' % m.origin(e))

for e in ents:
    name, cls = m.name(e), m.cls(e)
    def fn(t):
        out, tgt, inp, par, delay, times = t
        if tgt == 'weapon_equip' and inp == 'AddOutput':
            w = par.split()[0]; log.append('%s %s: Weapon_%s' % (name, out, w))
            return [(out, SCRIPT, 'RunScriptInput', 'Weapon_' + w, delay, times)]
        if tgt == 'weapon_equip' and inp in ('TriggerForActivatedPlayer', 'Use'):
            return [(out, SCRIPT, 'RunScriptInput', 'Equip', delay, times)]
        if tgt in ('teleporter_for_t', 'teleporter_for_ct') and inp == 'AddOutput' and par.startswith('target '):
            side = 'T' if tgt.endswith('_t') else 'CT'
            log.append('%s %s: Dest%s_%s' % (name, out, side, par.split()[1]))
            return [(out, SCRIPT, 'RunScriptInput', 'Dest%s_%s' % (side, par.split()[1]), delay, times)]
        if tgt == 'teleporter_for_t' and inp == 'Enable' and cls == 'logic_auto':
            return ['keep', (out, SCRIPT, 'RunScriptInput', 'TeleOn', delay, times)]
        if tgt == 'teleporter_for_t' and inp == 'Disable' and name == 'random_arena_case':
            return ['keep', (out, SCRIPT, 'RunScriptInput', 'TeleOff', delay, times)]
        if tgt == 'weapontrigger' and inp == 'Enable' and name == 'random_arena_case':
            return ['keep', (out, 'weapontrigger_spawn', 'Enable', '', delay, times),
                    (out, SCRIPT, 'RunScriptInput', 'SweepEquip', delay + 0.05, times)]
        if tgt == 'weapontrigger' and inp == 'Disable' and name == 'weapontrigger_spawn':
            return ['keep', (out, 'weapontrigger_spawn', 'Disable', '', delay, times)]
        if inp == 'SetDamageFilter' and par == 'falldmgoff':
            return ['keep', (out, SCRIPT, 'RunScriptInput', 'NoFall', delay, times)]
        if tgt == SCRIPT and par == 'Cmd_6':
            log.append('removed Cmd_6 (Falldmg Disabled)'); return []
        if inp == 'Command' and par == 'sv_airaccelerate 2000':
            log.append('removed port sv_airaccelerate 2000'); return []
        return None
    rewrite(e, fn)

# the spawn battle: CS:GO's touches disabled every weapontrigger 1 s after the first touch; the sweep stands in for those touches
for e in ents:
    if m.name(e) == 'random_arena_case':
        for o in ('weapontrigger', 'weapontrigger_spawn'):
            m.add_conn(e, 'OnCase07', o, 'Disable', '', 2.05, -1)

for e in m.by_class('prop_dynamic_glow'):
    m.setp(e, 'classname', 'prop_dynamic')
    for k, v in (('glowstate', '3'), ('glowcolor', '255 255 255'), ('glowrange', '1024'), ('glowteam', '-1')): m.setp(e, k, v)
    log.append('prop_dynamic_glow -> prop_dynamic at %s' % m.origin(e))

# overlays using the never-packed mat_comon_006: CMapMesh nodes whose meshData has only that material
MAT = b'materials/zackchange/sonicgenerations/mat_comon_006.vmat'
md = {i for i, el in enumerate(m.E) if el['type'] == b'CDmePolygonMesh' and (dmx.get(el, b'materials') or []) == [MAT]}
nodes = [n for n, p in m.walk() if m.E[n]['type'] in (b'CMapMesh', b'CMapStaticOverlay') and m.g(n, b'meshData') in md]
for nd in nodes:
    log.append('removed overlay mesh at %s' % m.origin(nd))
    if not dry: m.remove_node(nd)
ar = dmx.geta(m.E[1], b'map_asset_references')
if ar and not dry: ar[2] = [x for x in ar[2] if x != MAT]

print('\n'.join(log))
if not dry:
    print('pruned', m.prune()); print('saved', m.save(path))
