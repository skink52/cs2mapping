"""mg_damons_headshot, skink52's first in-game review (13 Dec 2026). Runs on the vmap skink52 saved at 21:57 and keeps their edits.

usage: python dh_review1.py <vmap> <source1 vmf> <addon content folder> [--dry]

1. Shadows. skink52 set Disable Shadows on every mesh that uses toolsnodraw (993 meshes) so the nodraw hulls round the arenas stop
   blocking the sun. Imported brushes carry nodraw on their hidden sides, so that also took the shadows off 922 meshes with drawn faces
   (walls, floors, crates): nothing shadowed the weapons any more. Meshes with any drawn (non-tool) face cast shadows again; meshes made
   only of tool faces (the nodraw hulls, skink52's two nodraw-only rooftop pieces) keep Disable Shadows.
2. Fog: the CT func_dustmotes is two solids (the archway like T's, plus a floor slab 760 u away over the shaft); smokestack.py filled
   the union of both boxes. Rebuilt per solid (the fixed smokestack.vmf_effects): the CT archway particle is now the T one.
3. Vents: CS:GO's nuke_vent_bombsite_breakable_a takes its orientation from its @ref sequence (root quaternion .5 .5 .5 .5); CS2's stock
   model of the same name is turned by that rotation again, so the four rooftop vents stood across their duct openings.
   New angles = CS:GO angles x R^-1.
4. Round setup moves from the logic_auto (OnMapSpawn -> logic_case PickRandom, fade, teleporters, TeleOn) to the io script
   (RunScriptInput RoundSetup from the logic_auto, and the script's own round start): skink52 saw players not teleported, worse on CT,
   and the same arena every time.
5. Arena shells (tools/arenashell.py) and vis hints refitted (tools/visfit.py, sight corridors kept inside one arena)."""
import math, os, sys
sys.path.insert(0, r'C:/source1/cs2port/tools')
from vmapedit import Map, rot_matrix
import dmx, smokestack, arenashell, visfit

vmap, vmf, content = sys.argv[1], sys.argv[2], sys.argv[3]
dry = '--dry' in sys.argv
m = Map(vmap)
SCRIPT = 'mg_damons_headshot_io_script'


class Ctx:
    def __init__(s): s.log, s.todo, s.files = [], [], {}
    def write(s, rel, data):
        s.files[rel] = data
        if dry: return
        p = os.path.join(content, rel.replace('/', os.sep)); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as f: f.write(data.encode('utf-8') if isinstance(data, str) else data)


c = Ctx()

# 1. shadows -------------------------------------------------------------------------------------------------------
on = kept = 0
for n, _ in m.walk():
    if m.type(n) != b'CMapMesh': continue
    a = dmx.geta(m.E[n], b'disableShadows')
    if not a or not a[2]: continue
    mats = [x.decode().lower() for x in (m.g(m.g(n, b'meshData'), b'materials') or [])]
    if any(not x.startswith('materials/tools/') for x in mats): a[2] = 0; on += 1
    else: kept += 1
c.log.append('shadows: %d meshes with drawn faces cast shadows again; %d tool-only meshes (nodraw hulls) keep Disable Shadows' % (on, kept))

# 2. fog -------------------------------------------------------------------------------------------------------------
dust = [e for e in m.by_class('info_particle_system') if m.P(e, 'effect_name', '').startswith('particles/port_smoke/dustmotes_')]
for e in dust: m.remove_node(e)
for cls, kv, org, ang, size in smokestack.vmf_effects(vmf):
    if cls != 'func_dustmotes': continue
    rel, text = smokestack.particle(cls, kv, size)
    if rel not in c.files: c.write(rel, text)
    m.new_entity('info_particle_system', org, {'effect_name': rel, 'start_active': '1' if smokestack.start_active(cls, kv) else '0'})
    c.log.append('fog: func_dustmotes solid at %s (%s) -> %s' % ([round(x) for x in org], [round(x) for x in size], rel))

# 3. vents -----------------------------------------------------------------------------------------------------------
def to_angles(R):
    """rotation matrix (forward/left/up columns) -> Source pitch, yaw, roll"""
    fx, fy, fz = R[0][0], R[1][0], R[2][0]
    pitch = math.degrees(math.atan2(-fz, math.hypot(fx, fy)))
    if math.hypot(fx, fy) > 1e-6:
        yaw = math.degrees(math.atan2(fy, fx)); roll = math.degrees(math.atan2(R[2][1], R[2][2]))
    else:                                   # looking straight up/down: put it all in yaw
        yaw = math.degrees(math.atan2(-R[0][1], R[1][1])); roll = 0.0
    return [round(pitch, 3) + 0.0, round(yaw % 360, 3) + 0.0, round(roll, 3) + 0.0]


RT = [[0, 1, 0], [0, 0, 1], [1, 0, 0]]      # R^-1, R = the @ref root rotation (x->y, y->z, z->x)
for e in m.by_class('prop_physics', 'prop_dynamic', 'prop_static', 'prop_physics_multiplayer'):
    if not m.P(e, 'model', '').endswith('nuke_vent_bombsite/nuke_vent_bombsite_breakable_a.vmdl'): continue
    old = list(m.g(e, b'angles', [0, 0, 0]))
    E = rot_matrix(old)
    N = [[sum(E[i][k] * RT[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    new = to_angles(N)
    chk = rot_matrix(new)
    assert max(abs(chk[i][j] - N[i][j]) for i in range(3) for j in range(3)) < 1e-6, (old, new)
    dmx.set_(m.E[e], b'angles', dmx.T_QANG, new)
    c.log.append('vent at %s: angles %s -> %s' % ([round(x) for x in m.origin(e)], old, new))

# 4. round setup -> script ---------------------------------------------------------------------------------------------
MOVED = {('logic_case_weapon', 'PickRandom'), ('random_arena_case', 'PickRandom'), ('random_music_case', 'PickRandom'),
         ('teleporter_for_ct', 'Enable'), ('teleporter_for_t', 'Enable'), ('fade_1', 'Fade'), ('fade_sound', 'PlaySound')}
for e in m.by_class('logic_auto'):
    a = dmx.geta(m.E[e], b'connectionsData')
    if not a or not a[2]: continue
    keep = []; hit = 0
    for ci in a[2]:
        out, tgt, inp, par, delay, times = m.conn_tuple(m.E[ci])
        if out == 'OnMapSpawn' and ((tgt, inp) in MOVED or (tgt == SCRIPT and par in ('TeleOn', 'RoundSetup'))): hit += 1; continue
        keep.append(ci)
    if hit:
        a[2][:] = keep
        m.add_conn(e, 'OnMapSpawn', SCRIPT, 'RunScriptInput', 'RoundSetup', 0.0, -1)
        c.log.append('logic_auto: %d round-setup outputs (weapon / arena / music picks, fade, teleporters) -> RunScriptInput RoundSetup' % hit)

# 5. arena shells, vis hints -----------------------------------------------------------------------------------------
arenashell.run(m, c)
visfit.run(m, c)

print('\n'.join(c.log)); print('TODO:\n  ' + '\n  '.join(c.todo))
if not dry:
    print('pruned', m.prune()); print('saved', m.save(vmap))
