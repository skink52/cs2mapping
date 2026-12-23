"""Checks for the props built with tw_gunkit. usage: python tw_guncheck.py [prop ..]      python tw_guncheck.py count <prop>
Per prop: triangles and bounds per LOD, barrel share, back faces visible from 26 directions, or 17 from above when it stands on the ground (an inside-out part), zero-area faces, texel density.
'count' lists triangles per source line. AI-generated (Claude) for skink52."""
import sys, collections
import numpy as np
import tw_gunview as T, tw_gunkit as G


def count(name):
    c = collections.Counter(); o = G.Kit.emit
    def e(k, pc, *a, **b):
        n = sum(map(len, k.F)); f = sys._getframe(1)
        while f.f_code.co_filename.endswith('tw_gunkit.py'): f = f.f_back
        o(k, pc, *a, **b)
        if k.lod == 0: c['%s:%d' % (f.f_code.co_name, f.f_lineno)] += sum(map(len, k.F)) - n
    G.Kit.emit = e; T.spec_of(name); print(c.most_common(36))


def check(name):
    s = T.spec_of(name); ok = True
    for l, m in enumerate(s['lods']):
        P = m.V[m.F]; fn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); lo, hi = m.V.min(0), m.V.max(0); c = (lo + hi) / 2; r = np.linalg.norm(hi - lo); bad = collections.Counter(); area = 0
        if l == 0:
            for d in np.array([(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in ((-1, 0, 1) if s.get('ground') is None else (0, 1)) if (x, y, z) != (0, 0, 0)], float):
                d = d / np.linalg.norm(d) + [0.013, 0.007, 0]; e = c + d * r * 1.6; fid, _, _ = T.draw(P, 1100, 1100, e, c, 40); q = fid[fid >= 0]; b = ((e - P[q, 0]) * fn[q]).sum(1) < -1e-9; area += len(q)
                for a in m.FP[q[b]]: bad[int(a)] += 1
        n = sum(bad.values()); bar = sum(1 for a in np.array([p.get('bar', 0) for p in m.parts])[m.FP] if a); dg = int((np.linalg.norm(fn, axis=1) < 1e-6).sum())
        print('%s LOD%d: %6d triangles, bounds %s .. %s, barrel %d%s%s' % (name, l, len(m.F), lo.round(1).tolist(), hi.round(1).tolist(), bar, ', %d zero-area' % dg if dg else '', '' if l else ', back faces seen %.3f %%' % (100 * n / area)))
        if n > area * 2e-4:
            ok = False; F = np.flatnonzero(np.isin(m.FP, [a for a, _ in bad.most_common(3)]))
            print('   back faces: worst parts', [({k: v for k, v in m.parts[a].items() if k not in 'Ro'}, v) for a, v in bad.most_common(4)])
    A = sum(c['w'] * c['h'] for c in s['lods'][0].charts); print('   %d charts, about %.1f px/unit at %d' % (len(s['lods'][0].charts), (0.8 * s['size'] ** 2 / A) ** 0.5, s['size'])); return ok


if __name__ == '__main__':
    a = sys.argv[1:]
    if a and a[0] == 'count': count(a[1])
    else: sys.exit(0 if all([check(n) for n in a]) else 1)
