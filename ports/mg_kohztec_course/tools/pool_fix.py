"""mg_kohztec_course: the pool under the pit drop at (-400, -1688) becomes a func_water (AI-generated). Entity compile is enough.

  python pool_fix.py <vmap in> <vmap out>

It is 81 u deep and its only way out is a ledge 97 u over the floor: CS:GO players swam out. The other CS:GO water left as world meshes is
scenery, shallow, or under a kill trigger (skink52: no need to convert those). The mesh sits 1 u lower so it doesn't fight with the sheet baked
into the world until the next full compile.
"""
import os, sys
sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools')))
import vmapedit as V, dmx

m = V.Map(sys.argv[1]); pm = m.parent_of()
hit = []
for i in range(len(m.E)):
    if m.type(i) in ('CMapMesh', b'CMapMesh') and i in pm and m.type(pm[i]) not in ('CMapEntity', b'CMapEntity'):
        q = m.mesh_points(i)
        if len(q) and [round(min(a[k] for a in q)) for k in range(3)] == [-672, -1936, 31] and [round(max(a[k] for a in q)) for k in range(3)] == [-128, -1440, 112]: hit.append(i)
assert len(hit) == 1, hit
n = hit[0]
e = m.new_entity('func_water', [-400, -1688, 71], {})
src = dmx.geta(m.E[pm[n]], b'children'); src[2] = [x for x in src[2] if x != n]
dmx.geta(m.E[e], b'children')[2].append(n)
a = dmx.geta(m.E[n], b'origin'); print('origin was', a[2])
a[2] = type(a[2])([a[2][0], a[2][1], a[2][2] - 1])
q = m.mesh_points(n); print('now z', min(x[2] for x in q), max(x[2] for x in q))
assert abs(max(x[2] for x in q) - 111) < 0.2
m.save(sys.argv[2])
