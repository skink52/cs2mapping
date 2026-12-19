"""Geometric face check for a vmap's meshes (check_mesh.py checks the half-edge topology, this checks the shapes):
  twisted   a face's corners far off its best-fit plane (relative to its size): a fold that shades and collides badly
  sliver    a face whose area is tiny for its longest edge (a needle): renders as a streak or a crack
  spike     a vertex whose edges are far longer than its mesh's typical edge: a stray vertex dragged away
usage: python mesh_geomcheck.py <map.vmap> [--top 60] [--group <vis group>] [--fail-above sliver|twisted|spike]
Prints the worst faces with their position and material, most severe first. Severity of the kinds, lowest first: sliver, twisted,
spike. Exit 0 by default whatever it finds (a report to read); --fail-above K exits 1 when any finding is of kind K or more severe
(sliver: any finding; spike: spikes only). Exit 2 on a usage error or a missing map. AI-generated (Claude) for skink52."""
import sys, os, json, argparse
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dmx, vmapgen as G


def faces_of(md):
    ev = np.asarray(md.get('edgeVertexIndices')); en = np.asarray(md.get('edgeNextIndices'))
    fe = np.asarray(md.get('faceEdgeIndices'))
    out = []
    for e0 in fe:
        loop = []; e = int(e0); k = 0
        while True:
            loop.append(int(ev[e])); e = int(en[e]); k += 1
            if e == e0 or k > 64: break
        out.append(loop)
    return out


def positions(md):
    for st in md.get('vertexData').get('streams'):
        if st.get('semanticName') == 'position': return np.asarray(st.get('data'), float)
    return None


def scan(path, group=None):
    d = dmx.DMX.load(path)
    found = []
    def visit(c, off):
        o = np.asarray(c.get('origin') or (0, 0, 0), float) + off
        if c.type == 'CMapMesh' and (group is None or c.get('customVisGroup', '') == group):
            md = c.get('meshData'); P = positions(md)
            if P is not None and len(P):
                mats = list(md.get('materials') or [])
                fm = list(md.get('faceData').get('streams')[0].get('data')) if md.get('faceData') and md.get('faceData').get('streams') else []
                F = faces_of(md)
                edges = []
                for f in F:
                    for a, b in zip(f, f[1:] + f[:1]): edges.append(np.linalg.norm(P[a] - P[b]))
                med = float(np.median(edges)) if edges else 1.0
                for i, f in enumerate(F):
                    Q = P[f]; size = max(1e-6, float(np.max(np.linalg.norm(Q - Q.mean(0), axis=1))))
                    mat = mats[fm[i]] if i < len(fm) and isinstance(fm[i], (int, np.integer)) and fm[i] < len(mats) else (mats[0] if mats else '?')
                    at = (Q.mean(0) + o).tolist()
                    if len(f) >= 4:
                        c_ = Q - Q.mean(0); _, s, vt = np.linalg.svd(c_, full_matrices=False)
                        dev = float(np.max(np.abs(c_ @ vt[-1])))
                        if dev > 2.0 and dev / size > 0.12: found.append(('twisted', dev / size, dev, at, mat, len(f)))
                    # area against the longest edge
                    area = 0.0
                    for k in range(1, len(f) - 1): area += 0.5 * np.linalg.norm(np.cross(Q[k] - Q[0], Q[k + 1] - Q[0]))
                    le = max(np.linalg.norm(Q[k] - Q[(k + 1) % len(f)]) for k in range(len(f)))
                    if le > 40 and area / (le * le) < 0.004: found.append(('sliver', 1.0 - area / (le * le) / 0.004, le, at, mat, len(f)))
                    if med > 0 and le > 60 * med and le > 3000 and len(F) > 20: found.append(('spike', le / med / 60, le, at, mat, len(f)))
        for k in c.get('children') or []: visit(k, o if c.type != 'CMapWorld' else np.zeros(3))
    for c in G.world_of(d).get('children'): visit(c, np.zeros(3))
    return found


SEVERITY = ('sliver', 'twisted', 'spike')       # lowest first


def failing(found, fail_above):
    """the findings at or above the severity kind fail_above"""
    lo = SEVERITY.index(fail_above)
    return [x for x in found if SEVERITY.index(x[0]) >= lo]


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('vmap'); ap.add_argument('--top', type=int, default=60); ap.add_argument('--group')
    ap.add_argument('--fail-above', choices=SEVERITY, help='exit 1 when any finding is of this kind or a more severe one')
    a = ap.parse_args()
    if not os.path.isfile(a.vmap): ap.error('no such map: %s' % a.vmap)     # exit 2
    f = scan(a.vmap, a.group)
    from collections import Counter
    print('found:', dict(Counter(x[0] for x in f)))
    for kind in ('spike', 'twisted', 'sliver'):
        rows = sorted([x for x in f if x[0] == kind], key=lambda x: -x[1])[:a.top]
        for r in rows:
            print('%-8s %.2f  %7.0f u  at %s  %s (%d sides)' % (r[0], r[1], r[2], ' '.join('%.0f' % v for v in r[3]), r[4].split('/')[-1], r[5]))
    if a.fail_above:
        bad = failing(f, a.fail_above)
        if bad:
            print('FAIL: %d findings at or above %s' % (len(bad), a.fail_above)); sys.exit(1)
