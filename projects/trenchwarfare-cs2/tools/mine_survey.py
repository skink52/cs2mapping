"""Reads the map once: every mesh and entity near the mines into build/region.pkl (numpy). AI-generated (Claude) for skink52.
usage: python mine_survey.py <map.vmap> <out.pkl>"""
import sys, os, pickle, collections
sys.path.insert(0, os.environ.get('TW_TOOLS') or 'D:/work/trench_pt24/mines/snap/repo/projects/trenchwarfare-cs2/tools')
import numpy as np, vmap_np
X, Y0, Y1 = 2700., -3300., -560.
def main(src, out):
    v = vmap_np.Vmap(src); M, E = [], []; ent_of = {}
    for e in v.of(b'CMapEntity'):
        r = v.attrs(e); p = v.props(e); o = v.val(r, b'origin', [0, 0, 0]); kids = [int(c) for c in v.val(r, b'children', [])]
        E.append(dict(e=int(e), id=v.val(r, b'nodeID'), cls=p.get('classname', ''), o=list(o), a=list(v.val(r, b'angles', [0, 0, 0])), s=list(v.val(r, b'scales', [1, 1, 1])), vg=(v.val(r, b'customVisGroup', b'') or b'').decode(), kv=p, kids=kids))
        for c in kids: ent_of[c] = len(E) - 1
    for n in v.of(b'CMapMesh'):
        q = v.mesh(n)
        if q is None or not len(q['P']): continue
        lo, hi = q['P'].min(0), q['P'].max(0)
        big = (hi - lo).max() > 12000
        if hi[0] < -X or lo[0] > X or hi[1] < Y0 or lo[1] > Y1 or lo[2] > 900 or hi[2] < -1200: continue
        T, D, F = v.tris(q); mi = q['fd'].get('materialindex:0'); mi = np.asarray(mi).ravel()[np.asarray(q['fdi'])[F]] if mi is not None else np.zeros(len(F), int)
        fv = q['fv']; g = lambda s: next((np.array(x) for k, x in fv.items() if k.startswith(s)), None)
        tc, ti, bp, nr = g('texcoord:0'), g('VertexPaintTintColor'), g('VertexPaintBlendParams'), g('normal')
        r = v.attrs(n)
        d = dict(n=int(n), id=v.val(r, b'nodeID'), vg=q['vg'], mats=q['mats'], lo=lo, hi=hi, phys=q['phys'], ent=ent_of.get(n), P=q['P'].astype('f4') if not big else None, T=T.astype('i4'), M=mi.astype('i2'), loops=len(q['fe']))
        if not big and tc is not None: d.update(uv=tc[D].astype('f4'), tint=None if ti is None else ti[D].astype('f4'), bl=None if bp is None else bp[D].astype('f4'), nr=None if nr is None else nr[D].astype('f4'))
        M.append(d)
    pickle.dump(dict(src=src, mesh=M, ent=E), open(out, 'wb'), 4); print(len(M), 'meshes', len(E), 'entities', os.path.getsize(out) >> 20, 'MB')
main(*sys.argv[1:3])
