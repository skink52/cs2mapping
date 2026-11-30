"""mg_kohztec_course: name-filtered triggers as in CS:GO, and the exit behind the waterfall (AI-generated). Entities only (entity compile).

  python names_fix.py <vmap in> <vmap out> <io.js>      (after boulder_fix.py)

- CS:GO checks a trigger's filter on every touch, so a player named while standing in the trigger goes at once. CS2 checks on entry only.
  The io script now re-checks the filtered triggers a player is inside when Name_<x> names them: the two shift rooms (eLeftM3, eRightM3),
  the 6 bhop pad hurts and the 2 water strip teleports (active).
- The shift rooms and the left/right drop used filter_activator_name entities as landmark and target (any entity with a position works in
  CS:GO): info_teleport_destinations at the same spots take their place. The drop is a landmark teleport again (offset and speed kept). Its name filter
  stays off: the trigger that names the player 'right' covers the whole pit 8 u above it, so everyone who gets there passes it.
- Trap room exit: 3 never-solid func_brush waterfall sheets had toolsinvisible sides, which CS2 keeps solid ("func_brush with solids and clip
  brush contents ... not well supported"): nodraw instead.
- No fall damage in the pool under the drop (real water in CS:GO).
"""
import json, os, re, sys
TOOLS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools'))
sys.path.insert(0, TOOLS)
import vmapedit as V, dmx

src, out, js_p = sys.argv[1:4]
m = V.Map(src)
pm = m.parent_of()
MESH = ('CMapMesh', b'CMapMesh')
kids = {}
for i in range(len(m.E)):
    if m.type(i) in MESH and i in pm: kids.setdefault(pm[i], []).append(i)
def box(e):
    p = [q for i in kids[e] for q in m.mesh_points(i)]
    return [[min(q[k] for q in p) for k in range(3)], [max(q[k] for q in p) for k in range(3)]]

# ---- landmark / target entities
DEST = {'filterLeft': 'port_left', 'filterRight': 'port_right', 'filterMedL3': 'port_shift_l', 'filterMedR3': 'port_shift_r'}
for f, d in DEST.items():
    e = [e for e in m.by_class('filter_activator_name') if m.name(e) == f]
    assert len(e) == 1 and not any(m.name(x) == d for x in m.entities()), f
    m.new_entity('info_teleport_destination', m.origin(e[0]), {'targetname': d})
tele = [e for e in m.by_class('trigger_teleport') if m.P(e, 'target') in DEST]
assert len(tele) == 4
for e in tele:
    tgt = m.P(e, 'target')
    lm = m.P(e, 'landmark') or ('filterRight' if tgt == 'filterLeft' else '')
    assert lm in DEST, (tgt, lm)
    m.setp(e, 'target', DEST[tgt]); m.setp(e, 'landmark', DEST[lm])

# ---- filtered triggers whose name is given inside them
REQ = {m.name(e): m.P(e, 'filtername') for e in m.by_class('filter_activator_name')}
rows = []
orig = {m.name(e): m.origin(e) for e in m.entities() if m.name(e)}
for c in ('trigger_teleport', 'trigger_hurt'):
    for e in m.by_class(c):
        need = REQ.get(m.P(e, 'filtername') or '')
        if need not in ('active', 'eLeftM3', 'eRightM3'): continue
        lo, hi = box(e)
        r = {'name': need, 'mins': [round(v, 2) for v in lo], 'maxs': [round(v, 2) for v in hi]}
        if c == 'trigger_hurt': r['damage'] = float(m.P(e, 'damage'))
        else:
            r['dest'] = m.P(e, 'target')
            if m.P(e, 'landmark'): r['offset'] = [round(a - b, 2) for a, b in zip(orig[r['dest']], orig[m.P(e, 'landmark')])]
        rows.append(r)
print(len(rows), 'filtered triggers', json.dumps(rows))
assert len(rows) == 10

# ---- waterfall sheets
n = 0
for e in m.by_class('func_brush'):
    if m.P(e, 'Solidity') != '1': continue
    for i in kids.get(e, []):
        a = dmx.geta(m.E[dmx.geta(m.E[i], b'meshData')[2]], b'materials')
        if any(b'toolsinvisible.vmat' in x for x in a[2]):
            a[2] = [b'materials/tools/toolsnodraw.vmat' if b'toolsinvisible.vmat' in x else x for x in a[2]]; n += 1
assert n == 3, n
m.save(out)

# ---- script
js = open(js_p, encoding='utf-8').read()
assert 'FILTERED' not in js
a = '        if (activator instanceof CSPlayerPawn && activator.IsValid()) activator.SetEntityName(n);\n'
assert js.count(a) == 1
js = js.replace(a, '        if (activator instanceof CSPlayerPawn && activator.IsValid()) { activator.SetEntityName(n); recheckFilters(activator, n); }\n')
a = re.search(r'const BOULDER_LANDING = .*?\n\}\);\n', js, re.S)
assert a
js = js[:a.start()] + '''const SOFT_LANDINGS = [
    { mins: [-1600, -4288, -1520], maxs: [-384, -3968, -860] },     // boulder tunnel under the shaft
    { mins: [-672, -1936, 20], maxs: [-128, -1440, 200] },          // pool under the left / right drop
];
Instance.OnModifyPlayerDamage(({ player, damageTypes }) => {
    if (!(damageTypes & CSDamageTypes.FALL)) return;
    const o = player.GetAbsOrigin(), p = [o.x, o.y, o.z];
    if (SOFT_LANDINGS.some(b => p.every((v, k) => v >= b.mins[k] && v <= b.maxs[k]))) return { abort: true };
});
''' + js[a.end():]
js = js.rstrip('\n') + '''

// ---------------------------------------------------------------- filtered triggers the player is already inside
// CS:GO checked a trigger's filter on every touch; CS2 checks it on entry. When Name_<x> names a player, the triggers wanting that name are checked here.
// offset: landmark teleport (position shifted, speed and view kept); dest alone: speed 0, the destination's view.
/** @type {{ name: string, mins: number[], maxs: number[], damage?: number, dest?: string, offset?: number[] }[]} */
const FILTERED = [
''' + ''.join('    %s,\n' % json.dumps(r) for r in rows) + '''];
/** @param {CSPlayerPawn} pawn @param {string} name */
function recheckFilters(pawn, name) {
    if (!pawn.IsAlive()) return;
    const o = pawn.GetAbsOrigin(), lo = [o.x - 16, o.y - 16, o.z], hi = [o.x + 16, o.y + 16, o.z + 72];
    for (const t of FILTERED) {
        if (t.name !== name || !t.mins.every((v, k) => hi[k] > v && lo[k] < t.maxs[k])) continue;
        if (t.damage !== undefined) pawn.TakeDamage({ damage: t.damage });
        else if (t.offset) pawn.Teleport({ position: { x: o.x + t.offset[0], y: o.y + t.offset[1], z: o.z + t.offset[2] } });
        else {
            const d = Entities.FindByName(t.dest ?? "")[0];
            if (d) pawn.Teleport({ position: d.GetAbsOrigin(), angles: d.GetAbsAngles(), velocity: { x: 0, y: 0, z: 0 } });
        }
        return;
    }
}
'''
open(js_p, 'w', encoding='utf-8', newline='\n').write(js)
