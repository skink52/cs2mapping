"""mg_kohztec_course: second round of fixes after reapply_edits.py (AI-generated).

  python final_fixes.py <vmap in> <vmap out>

- player clip boxes 1 unit inside every func_button room box the compiler gave no physics hull (nodes 195..293): the button still
  touches players first where it has collision, and the clip stops them where it doesn't
- env_screenoverlay (gold button) -> env_fade: gold tint, triggering player only, about 3 s
- point_clientcommand clcmd removed with its outputs (the sounds are from other maps and not in this BSP: silent in CS:GO too)
- ambient_generic output OnHitMax removed (no such output)
- the two physics-only trigger_push removed (DartLaunch throws the darts)
"""
import os, sys
TOOLS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools'))
sys.path.insert(0, TOOLS)
import vmapedit as V, dmx, watervol

m = V.Map(sys.argv[1])
done = {}
def count(k, n=1): done[k] = done.get(k, 0) + int(n)
def drop_conns(e, keep):
    a = dmx.geta(m.E[e], b'connectionsData')
    n = len(a[2]); a[2][:] = [c for c in a[2] if keep(m.conn_tuple(m.E[c]))]
    return n - len(a[2])

# ---- clip boxes
BAD = {195, 196, 202, 204, 213, 219, 238, 239, 269, 275, 276, 277, 278, 279, 281, 293}
tm = V.Map(os.path.join(TOOLS, 'box_template.vmap'))
tnode = next(i for i in range(len(tm.E)) if tm.type(i) in ('CMapMesh', b'CMapMesh'))
kids = dmx.geta(m.E[m.world], b'children')[2]
pm = m.parent_of()
for i in [i for i in range(len(m.E)) if m.type(i) in ('CMapMesh', b'CMapMesh') and i in pm and dmx.get(m.E[i], b'nodeID') in BAD]:
    p = m.mesh_points(i)
    lo = [min(q[k] for q in p) for k in range(3)]; hi = [max(q[k] for q in p) for k in range(3)]
    assert len(p) == 8 and all(hi[k] - lo[k] > 4 for k in range(3)), (i, lo, hi)
    kids.append(watervol.box(m, tm, tnode, [x + 1 for x in lo], [x - 1 for x in hi], b'materials/tools/toolsplayerclip.vmat'))
    count('clip boxes')
assert done['clip boxes'] == len(BAD)

# ---- gold button tint
ov = [e for e in m.by_class('env_screenoverlay') if m.name(e) == 'mg_kohztec_course_overlay_2']
assert len(ov) == 1
o = m.origin(ov[0]); m.remove_node(ov[0])
m.new_entity('env_fade', o, {'targetname': 'port_gold_fade', 'spawnflags': '4', 'duration': '0.5', 'holdtime': '2.5', 'renderamt': '70', 'rendercolor': '255 190 60'})
for e in m.entities():
    if any(m.conn_tuple(c)[1] == 'mg_kohztec_course_overlay_2' for c in m.conns(e)):
        times = [u[4] for u in (m.conn_tuple(c) for c in m.conns(e)) if u[1] == 'mg_kohztec_course_overlay_2' and u[2] == 'StartOverlays']
        count('overlay outputs', drop_conns(e, lambda u: u[1] != 'mg_kohztec_course_overlay_2'))
        for d in times: m.add_conn(e, 'OnPressed', 'port_gold_fade', 'Fade', '', d)

# ---- dead outputs and entities
for e in list(m.entities()):
    count('clcmd outputs', drop_conns(e, lambda u: u[1] != 'clcmd'))
    count('OnHitMax', drop_conns(e, lambda u: not (u[0] == 'OnHitMax' and m.cls(e) == 'ambient_generic')))
for e in list(m.by_class('point_clientcommand')): count('clientcommand', m.remove_node(e))
for e in list(m.by_class('trigger_push')): count('trigger_push', m.remove_node(e))
m.save(sys.argv[2])
print(done)
