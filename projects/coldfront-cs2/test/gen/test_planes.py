"""test_planes.py: two materials in one plane must be found and parted (tools/gen/planes.py); a wall in a vehicle slot must shorten the vehicle (town_cover.room).   python test/gen/test_planes.py
No layout, no map. AI-generated (Claude) for skink52."""
import os, sys, types
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, ROOT + '/tools/gen')
import ctx as X, planes, shapes as S, town_cover as V
bad = []; planes.nodes = lambda d: d


def ok(name, cond):
    if not cond: bad.append(name)


def mesh(key, *shapes):
    v, f, m = S.P.merge(*shapes); return X.vmesh.mesh_node(X.vmesh.polymesh_open(v, f, m, scale=[.25] * len(m)), X.GROUP, key=key)


A, B, HOUSE = 'materials/a/one.vmat', 'materials/a/two.vmat', 'materials/coldfront/houses/cf_house_x.vmat'; box = lambda x0, x1, z1, m, y1=50: S.prism([(x0, 0), (x1, 0), (x1, y1), (x0, y1)], 0, z1, m)
d = [mesh('t/1', box(0, 200, 80, A)), mesh('t/2', box(150, 260, 80, B, 40))]                          # tops at 80 and fronts at y = 0 share a plane
F = planes.fights(d); ok('finds both planes and the floor: %s' % F, len(F) == 3)
ok('faces that look down under the ground do not count', len(planes.fights(d, lambda x, y: 0.0)) == 2)
n, left = planes.part(d, lambda x, y: 0.0); ok('moves the smaller one: %d, %s' % (n, left), n >= 2 and not left and not planes.fights(d, lambda x, y: 0.0))
p = planes.Mesh(d[0]).p; ok('the larger one stays', abs(p[:, 2].max() - 80) < 1e-6 and abs(p[:, 1].min()) < 1e-6); p = planes.Mesh(d[1]).p; ok('half a unit out: %s' % p[:, 2].max(), abs(p[:, 2].max() - 80.5) < 1e-6 and abs(p[:, 1].min() + .5) < 1e-6)
ok('one material alone never fights', not planes.fights([mesh('t/3', box(0, 200, 80, A)), mesh('t/4', box(150, 260, 80, A, 40))]))
ok('back to back is no fight', not planes.fights([mesh('t/5', box(0, 100, 80, A)), mesh('t/6', box(100, 200, 60, B))]))
d = [mesh('t/7', box(0, 60, 80, HOUSE)), mesh('t/8', box(30, 400, 80, B))]; planes.part(d); ok('a house shell never moves', abs(planes.Mesh(d[0]).p[:, 2].max() - 80) < 1e-6 and abs(planes.Mesh(d[1]).p[:, 2].max() - 80.5) < 1e-6)

C = types.SimpleNamespace(d=dict(walls=[dict(id='w', t=8, line=[(-110, -80, 0), (-110, 10, 0)])])); q = V.room(C, (0.0, 0.0), 0.0, 270, 90, 8.0, 's')
ok('a wall through the tail: %s' % (q,), abs(q[0] + 98) < 1.5 and q[1] == 135); ok('no wall, whole slot', V.room(types.SimpleNamespace(d=dict(walls=[])), (0.0, 0.0), 0.0, 270, 90, 8.0) == [-135.0, 135.0, -45.0, 45.0])
print('planes: %s' % ('all right' if not bad else '%d wrong: %s' % (len(bad), '; '.join(bad[:8])))); sys.exit(bool(bad))
