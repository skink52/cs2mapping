"""test_ground.py: is the terrain sheet of a written map tight? Every open edge of the ground must lie on the sky box wall, the rim of a hole, a house floor nobody sees or a bridge end.

  python test/gen/test_ground.py [map.vmap]     prints: faces, triangles, open edges by reason, unexplained ones (red), area against the plan, steepest tank slope
Reads the written file, not the generator's memory. Checked offline. AI-generated (Claude) for skink52."""
import collections, math, os, sys
os.environ.setdefault('OMP_NUM_THREADS', '2'); sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)) + '/tools/gen')
import ctx as X
import numpy as np
import shapes as S, ground_look as LK


def main(path):
    C = X.Ctx(out='D:/work/warfare3/gen/ground/tmp', log=lambda s: None); X.polite(); g = {m[0] for m in LK.MATS_G.values()}; d = X.dmx.DMX.load(path); E = collections.Counter(); n = t = 0
    A = 0.0; tri = []
    for c in X.G.walk_nodes(X.G.world_of(d)):
        if c.type != 'CMapMesh': continue
        md = c.get('meshData'); mats = list(md.get('materials') or []); fe = md.get('edgeFaceIndices')
        if not set(mats) <= g or -1 not in list(fe): continue                                     # the sheet is the only open mesh with ground materials
        p = np.array(next(s for s in md.get('vertexData').get('streams') if s.get('semanticName') == 'position').get('data'), float) + np.array(c.get('origin') or (0, 0, 0), float)
        vi, nx = md.get('edgeVertexIndices'), md.get('edgeNextIndices')
        for e0 in md.get('faceEdgeIndices'):
            q, e = [vi[e0]], nx[e0]
            while e != e0: q.append(vi[e]); e = nx[e]
            v = [tuple(p[i].round(3)) for i in q]
            if max(c[2] for c in v) < -150: continue                                              # floors of the Vault
            n += 1; t += len(v) - 2; A += S.area(v); tri.append(v)
            for a, b in zip(v, v[1:] + v[:1]): E[(a, b)] += 1
    if not tri: print('no ground materials: a grey map; test the full look, the shapes are the same'); return False
    twice = [e for e, k in E.items() if k > 1]; open_ = [e for e in E if (e[1], e[0]) not in E]; x0, y0, _, x1, y1, _ = C.shell; H = [S.ccw(C.core.poly_of(b)) for b in C.d['buildings']]
    why, bad = collections.Counter(), []
    pits = [S.ngon(p['at'], p['r'], 24) for p in C.R.sharp]; import town; town.plan(C); pits += C.holes
    for a, b in open_:
        m = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        if min(abs(m[0] - x0), abs(m[0] - x1), abs(m[1] - y0), abs(m[1] - y1)) < .05: why['sky box'] += 1
        elif any(S.edge_dist(*m, p) < .3 for p in pits): why['hole'] += 1
        elif any(S.inside(*m, p) for p in H): why['house'] += 1
        else: bad.append((round(m[0]), round(m[1]), float(round(a[2], 1)), float(round(b[2], 1)), round(math.dist(a, b), 1)))
    print('%d faces, %d triangles, area %.4f of the box' % (n, t, A / ((x1 - x0) * (y1 - y0))))
    print('open edges:', dict(why), '| unexplained: %d' % len(bad), sorted(bad, key=lambda b: -b[-1])[:16]); print('edges used twice in one direction: %d %s' % (len(twice), twice[:3]))
    P = np.array([[c for c in v[:3]] for v in tri]); lo = min(0, 0); worst = []; import ground_far                # slope of each face under a tank lane
    c = np.array([np.mean(v, 0) for v in tri]); N = np.array([np.cross(np.subtract(v, v[0]), np.subtract(v[1:] + v[:1], v[0])).sum(0) for v in tri])
    ang = np.degrees(np.arctan2(np.hypot(N[:, 0], N[:, 1]), N[:, 2])); near = np.full(len(c), 1e6)
    for r in C.d['tank_routes']: near = np.minimum(near, C.core.line_dist(c[:, 0], c[:, 1], np.array([q[:2] for q in r['line']], float))[0])
    k = np.where((near < 90) & (np.array([len(v) for v in tri]) > 0))[0]; k = k[np.argsort(-ang[k])]
    print('steepest ground in a tank lane (90 u each side): %.1f degrees at %s; faces over 22.8: %d' % (ang[k[0]], c[k[0]].round(), (ang[k] > 22.8).sum())); return bool(bad or twice)


if __name__ == '__main__': sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else 'D:/work/warfare3/gen/ground/mg_coldfront.vmap'))
