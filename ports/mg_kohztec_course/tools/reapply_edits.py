"""mg_kohztec_course: put the mapper's Oct 2026 Hammer edits back after a fresh port, and fix what the pipeline leaves (AI-generated).

  python reapply_edits.py <old vmap> <fresh vmap in> <vmap out> <io.js>

From the old vmap: west pit (rock walls, water, invisible ramp), wooden spikes + spike prop + hurts and ropes under the plank,
underwater / bhop-room post processing, the moved "right" trigger and its unfiltered teleport, the longer invisible ladder.
New: bhop pads per player (BhopIn/BhopOut), player names for filter_activator_name (SetEntityName; AddOutput targetname is dead in
CS2), dart-trap launch (CS2's trigger_push doesn't throw physics objects), dart names undone from compat's sharedparent, respawn window.
"""
import os, re, sys
TOOLS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools'))
sys.path.insert(0, TOOLS)
import vmapedit as V, dmx, respawnwindow

old_p, new_p, out_p, js_p = sys.argv[1:5]
old, m = V.Map(old_p), V.Map(new_p)
S = 'mg_kohztec_course_io_script'
assert any(m.name(e) == S for e in m.by_class('point_script'))
nid, memo = [m.next_node_id()], {}
kids = dmx.geta(m.E[m.world], b'children')[2]
done = {}


def count(k, n=1): done[k] = done.get(k, 0) + int(n)
def bring(i):
    kids.append(m.import_subtree(old, i, memo, nid)); return kids[-1]
def near(a, b, t=3.0): return all(abs(x - y) < t for x, y in zip(a, b))
def find(mp, cls, o, name=None):
    r = [e for e in mp.by_class(cls) if near(mp.origin(e), o) and (name is None or mp.name(e) == name)]
    assert len(r) == 1, (cls, o, name, len(r))
    return r[0]
def box(mp, i):
    p = mp.mesh_points(i)
    return [min(q[k] for q in p) for k in range(3)], [max(q[k] for q in p) for k in range(3)]
def meshes(mp):
    return [i for i in range(len(mp.E)) if mp.type(i) in ('CMapMesh', b'CMapMesh') and len(mp.mesh_points(i))]


# ---- entities from the old map
for e in old.by_class('prop_static'):
    mod = str(old.P(e, 'model', '')); o = old.origin(e)
    if mod.endswith(('cliff_wall004.vmdl', 'barricade_spike.vmdl')) or (mod.endswith('dock_rope_1.vmdl') and near(o, (-3071, 891, 390), 5)):
        bring(e); count(mod.rsplit('/', 1)[1])
for cls, o in (('func_water', (-6046.5, 1065, 204)), ('func_brush', (-5320, 1176, 336)), ('trigger_hurt', (-2997, 897, 355.5)),
               ('trigger_hurt', (-2997, 897, 421)), ('trigger_multiple', (-2832, 896, -370)),
               ('post_processing_volume', (-432, -1536, 22)), ('post_processing_volume', (-295, -1255, 129))):
    bring(find(old, cls, o)); count(cls)

# ---- world meshes from the old map: the wooden spikes and the longer ladder
for i in meshes(old):
    lo, hi = box(old, i); n = len(old.mesh_points(i))
    if n == 14 and abs(lo[0] + 3099.6) < 1 and abs(lo[2] - 354.9) < 1:
        bring(i); count('spikes')
    elif n == 8 and near(lo, (-3810, 748, 600)) and abs(hi[0] + 3800) < 2:
        bring(i); count('ladder')
for i in meshes(m):
    if any(i == j for j in kids): continue
    lo, hi = box(m, i)
    if len(m.mesh_points(i)) == 8 and near(lo, (-3810, 748, 644)) and abs(hi[0] + 3800) < 2:
        count('ladder replaced', m.remove_node(i))

# ---- removed or replaced
for e in list(m.by_class('prop_static')):
    if str(m.P(e, 'model', '')).endswith('rockgranite01a.vmdl') and near(m.origin(e), (-6337, 1186, 324), 45):
        count('rock removed', m.remove_node(e))
m.remove_node(find(m, 'trigger_multiple', (-2824, 897, -370)))
t = find(m, 'trigger_teleport', (-2848, 890.5, -6))
for k in ('filtername', 'landmark'): m.delp(t, k)

# ---- bhop pads: 0.2 s on a pad sends that player back to room_1
pads = [e for e in old.by_class('trigger_multiple') if old.name(e).startswith('bhopsensor')]
assert len(pads) == 8
find(m, 'info_teleport_destination', (-416, -1136, 129), 'room_1')
for cls, z in (('trigger_teleport', 132.8), ('trigger_multiple', 134.9)):
    for e in list(m.by_class(cls)):
        o = m.origin(e)
        if abs(o[2] - z) < 1 and -620 < o[0] < -200 and -850 < o[1] < 320:
            count('CS:GO bhop ' + cls, m.remove_node(e))
for k, e in enumerate(pads, 1):
    j = bring(e)
    m.setp(j, 'targetname', 'bhopsensor_%d' % k); m.setp(j, 'spawnflags', '4097')
    dmx.geta(m.E[j], b'connectionsData')[2][:] = []
    m.add_conn(j, 'OnStartTouch', S, 'RunScriptInput', 'BhopIn_%d' % k)
    m.add_conn(j, 'OnEndTouch', S, 'RunScriptInput', 'BhopOut_%d' % k)

# ---- !activator AddOutput "targetname x" -> script
names = set()
for e, c in list(m.all_conns()):
    u = m.conn_tuple(c)
    mm = re.fullmatch(r'targetname[ >]+(\S+)', u[3] or '')
    if u[1] == '!activator' and u[2] == 'AddOutput' and mm:
        for a in c['attrs']:
            if a[0] == b'targetName': a[2] = S.encode()
            elif a[0] == b'inputName': a[2] = b'RunScriptInput'
            elif a[0] == b'overrideParam': a[2] = ('Name_' + mm.group(1)).encode()
        assert m.conn_tuple(c)[1:4] == (S, 'RunScriptInput', 'Name_' + mm.group(1))
        names.add(mm.group(1)); count('names')

# ---- dart trap: undo sharedparent, give the north darts their own names, launch from script
DART = 'mg_kohztec_course_dart_trap_'
for n in '456':
    base = DART + n
    for e in m.by_class('func_physbox'):
        if m.name(e) == base + '__parent': m.setp(e, 'targetname', base)
    for e in list(m.by_class('func_physbox')) + list(m.by_class('trigger_hurt')):
        nm = m.name(e)
        if nm in (base, base + '_trig'):
            suf = '_n' if m.origin(e)[1] > 0 else ''
            trig = nm.endswith('_trig')
            m.setp(e, 'targetname', base + suf + ('_trig' if trig else ''))
            if trig: m.setp(e, 'parentname', base + suf)
            count('darts')
    tp = [e for e in m.by_class('point_template') if m.name(e) == base + '_spawn']
    assert len(tp) == 1
    m.setp(tp[0], 'Template03', base + '_n_trig'); m.setp(tp[0], 'Template04', base + '_n')
for e, c in list(m.all_conns()):
    if '__parent' in m.conn_tuple(c)[1]: raise SystemExit('output still names a __parent entity: %s' % (m.conn_tuple(c),))
tm = [e for e in m.by_class('logic_timer') if m.name(e) == DART + 'timer']
assert len(tm) == 1
for d in (0.55, 0.8, 1.05): m.add_conn(tm[0], 'OnTimer', S, 'RunScriptInput', 'DartLaunch', d)

# ---- respawn window (autoport's own search found no AFK killer over the spawns)
print(respawnwindow.run(m, ['mg_kohztec_course_afk_trigger']))
m.save(out_p)

# ---- script
JS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'io_extra.js'), encoding='utf-8').read()
JS = JS.replace('__NAMES__', '[' + ', '.join('"%s"' % n for n in sorted(names)) + ']')
js = open(js_p, encoding='utf-8').read()
assert 'DartLaunch' not in js
mm = re.match(r'import \{([^}]*)\} from', js)
imp = [x.strip() for x in mm.group(1).split(',')]
if 'Entities' not in imp: imp.append('Entities')
js = js[:mm.start()] + 'import { %s } from' % ', '.join(imp) + js[mm.end():]
lines = js.split('\n')
k = max(i for i, l in enumerate(lines[:30]) if l.startswith('//   '))
lines[k + 1:k + 1] = ['//   Name_<x> replaces !activator AddOutput "targetname x"; BhopIn_<k> / BhopOut_<k> the bhop pads; DartLaunch the dart trap']
open(js_p, 'w', encoding='utf-8', newline='\n').write('\n'.join(lines).rstrip('\n') + '\n\n' + JS)
print(done, sorted(names))
