"""ground2_map.py: the generator's own ground pass without CS2, for a look at the real layout with the set of 1 January 2027.

  python test/gen/ground2_map.py GEN OUT [--old]     GEN = projects/coldfront-cs2 of a cs2mapping checkout with patches/ground.patch, OUT = a folder for ground.npz (every face corner of the sheet) and the report
The install is replaced by a set that has every name; materials come from models/ground/out/addon/ground2.json. AI-generated for skink52."""
import json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); GEN, OUT = [os.path.abspath(p) for p in sys.argv[1:3]]; A2 = os.path.abspath(os.environ.get('COLDFRONT_GROUND2_OUT', HERE + '/../../models/ground/out/addon'))
os.environ.update(COLDFRONT_GEN=OUT, COLDFRONT_WORK=OUT + '/work', COLDFRONT_WINTER=OUT + '/work/winter', CF_RASTERS=OUT + '/none', COLDFRONT_GROUND2='0' if '--old' in sys.argv else '1', COLDFRONT_GROUND2_OUT=A2)
sys.dont_write_bytecode = True; sys.path.insert(0, GEN + '/tools/gen')
import numpy as np


class All(set):
    def __contains__(s, k): return True


def stubs():
    """own.json and winter.json as the PC has them, with the new set's sizes and tables for the old keys: only names and numbers, no picture"""
    j = json.load(open(A2 + '/ground2.json')); g = dict(j['g']); t = dict(j['table']); f = 'g_field' if 'g_field' in g else next(iter(g)); keys = 'g_field g_dirt g_mud g_yard g_fan g_sett g_asph g_slab g_base g_ballast g_plough'.split()
    g = {k: ['materials/coldfront/winter/cf_%s.vmat' % k, (g.get(k) or g[f])[1], 2048] for k in keys}; t = {k: t.get(k) or t[f] for k in keys}
    for d, n, o in (('work/own/ground', 'own.json', g), ('work/winter', 'winter.json', dict(g=g, table=t, m={}, top={}, roof={}, paneset={}))):
        os.makedirs('%s/%s' % (OUT, d), exist_ok=True)
        with open('%s/%s/%s' % (OUT, d, n), 'w') as h: json.dump(o, h)


def main():
    t0 = time.time(); stubs(); import ctx as X; X.pak_listing = lambda: All(); X.TEMPLATE = X.REPO + '/tools/box_template.vmap'; X.vmesh.tex_size = lambda m: X.vmesh.TEX_SIZE.get(m, (1024, 1024))
    C = X.Ctx(X.LAYOUT, OUT, 'full', True, log=lambda s: None); import ground as GR, ground_mesh as M, town, play, light
    for q in (town, play, light, GR): q.plan(C)
    R = dict(v=[], uv=[], paint=[], tint=[], n=[], m=[]); old = M.write; names = {}
    def write(C, v, f, cls, uv, paint, key, *a, **k):
        for i, (q, m) in enumerate(zip(f, cls)):
            R['n'].append(len(q)); R['m'].append(names.setdefault(m, len(names))); R['v'].extend(v[c] for c in q); R['uv'].extend(uv[i])
        if paint is not None: R['paint'].extend(np.asarray(paint[0])[:, :3].tolist()); R['tint'].extend(np.asarray(paint[1])[:, :3].tolist())
        else: n = sum(map(len, f)); R['paint'].extend([(0, 0, 0)] * n); R['tint'].extend([(.85,) * 3] * n)
        return old(C, v, f, cls, uv, paint, key, *a, **k)
    M.write = write; GR.LK.register(C); H = GR.FA.extra(C); C.sheet = M.Sheet(C, H); roads = GR.road_lines(C); GR.terrain(C, roads, H)
    houses = [np.array(C.core.poly_of(b), float) for b in C.d['buildings']]
    np.savez(OUT + '/ground.npz', names=np.array(list(names)), houses=np.array([np.vstack([q[:1] * 0 + len(q), q]) for q in houses], object), **{k: np.array(v) for k, v in R.items()})
    print('\n'.join(C.notes + C.bad)); print('%.0f s, %d faces' % (time.time() - t0, len(R['n'])))


if __name__ == '__main__': main()
