"""mg_kohztec_course: third round of fixes, trapdoor drop, moving buttons, dead parents (AI-generated). Entities only: no mesh changes, so an entity compile is enough.

  python boulder_fix.py <vmap in> <vmap out> <io.js>

- the trapdoor's trigger_teleport aimed at a trigger_multiple (mg_kohztec_course_boulder_tele): now at an info_teleport_destination of its own
  (port_boulder_dest) at the same spot. The old trigger stays; nothing uses it.
- no fall damage on the landing under the shaft (a 1040 u drop; CS:GO had a sheet of real water there, CS2's func_brush is only a picture)
- 4 func_rot_button (distance 0) riding func_tanktrains -> func_button Don't Move + Use + Non-solid: CS2 gives func_rot_button a static body that
  its train can't move ("non-moveable func_rot_button ... is pushed")
- parentname mg_shift_bhop_r30 cleared on 2 func_breakable (no such entity, in CS:GO either)
"""
import os, re, sys
TOOLS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools'))
sys.path.insert(0, TOOLS)
import vmapedit as V

src, out, js_p = sys.argv[1:4]
m = V.Map(src)
DEST = 'port_boulder_dest'
assert not any(m.name(e) == DEST for e in m.entities())
old = [e for e in m.entities() if m.name(e) == 'mg_kohztec_course_boulder_tele']
tele = [e for e in m.by_class('trigger_teleport') if m.P(e, 'target') == 'mg_kohztec_course_boulder_tele']
assert len(old) == len(tele) == 1
o = m.origin(old[0])
m.new_entity('info_teleport_destination', o, {'targetname': DEST})
m.setp(tele[0], 'target', DEST)
n = 0
for e in list(m.by_class('func_rot_button')):
    assert m.P(e, 'distance') == '0' and m.P(e, 'spawnflags') == '1025', m.name(e)
    m.setp(e, 'classname', 'func_button'); m.setp(e, 'spawnflags', str(1 | 1024 | 16384))
    m.setp(e, 'movedir', '0 0 0'); m.setp(e, 'lip', '0'); m.delp(e, 'distance'); n += 1
k = 0
for e in m.entities():
    if m.P(e, 'parentname') == 'mg_shift_bhop_r30': m.setp(e, 'parentname', ''); k += 1
assert (n, k) == (4, 2), (n, k)
m.save(out)

js = open(js_p, encoding='utf-8').read()
assert 'BOULDER_LANDING' not in js
mm = re.match(r'import \{([^}]*)\} from', js)
imp = [x.strip() for x in mm.group(1).split(',')]
if 'CSDamageTypes' not in imp: imp.append('CSDamageTypes')
js = 'import { %s } from' % ', '.join(imp) + js[mm.end():]
js = js.rstrip('\n') + '''

// ---------------------------------------------------------------- no fall damage under the boulder shaft
// The trapdoor teleports players to the top of a shaft over the boulder tunnel, a 1040 u drop. CS:GO had a sheet of real water on the tunnel floor.
const BOULDER_LANDING = { mins: [-1600, -4288, -1520], maxs: [-384, -3968, -860] };
Instance.OnModifyPlayerDamage(({ player, damageTypes }) => {
    if (!(damageTypes & CSDamageTypes.FALL)) return;
    const o = player.GetAbsOrigin(), { mins, maxs } = BOULDER_LANDING;
    if ([o.x, o.y, o.z].every((v, k) => v >= mins[k] && v <= maxs[k])) return { abort: true };
});
'''
open(js_p, 'w', encoding='utf-8', newline='\n').write(js)
print('destination', o)
