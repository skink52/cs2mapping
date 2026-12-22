"""LOD meshes and texture bakes of the models in models.py: several moving parts share one atlas. AI-generated (Claude) for skink52."""
import os, pickle, hashlib
import numpy as np
import geo, bake
import gunkit as G
import gunmat as M

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.environ.get('AA_CACHE', os.path.join(HERE, 'out', '_cache'))
_L = {}


def lods(p):
    k = id(p)
    if k not in _L: _L[k] = G.lods(p['fn'], p['n'], p['drop'], p.get('fine', 1.0), p.get('tol', 1.0), p.get('minbev', 0.0), p.get('shift', 0), p.get('par'))
    return _L[k]


def merged(ps):
    """LOD0 of several parts in the gun's frame, with chart / part / piece numbers offset; returns mesh and part number per face"""
    o = geo.Mesh(); V, N, T, F, FC, FP, ID, RW, A = [[] for _ in range(9)]; nv = nc = np_ = ni = 0
    for i, p in enumerate(ps):
        m = lods(p)[0] if 'bake' not in p else lods(p.setdefault('_b', dict(p, fn=p['bake'], n=1)))[0]; V.append(m.V + np.asarray(p['pivot'], float)); N.append(m.N); T.append(m.T); F.append(m.F + nv); FC.append(m.FC + nc); FP.append(m.FP + np_); ID.append(m.ID + ni); RW.append(m.RW); A.append(np.full(len(m.F), i))
        o.charts += m.charts; o.parts += m.parts; nv += len(m.V); nc += len(m.charts); np_ += len(m.parts); ni += int(m.ID.max()) + 1
    o.V, o.N, o.T, o.F, o.FC, o.FP = np.vstack(V), np.vstack(N), np.vstack(T), np.vstack(F), np.concatenate(FC), np.concatenate(FP); o.ID, o.RW = np.concatenate(ID), np.concatenate(RW); return o, np.concatenate(A)


def atlas(model, tex, size=None, verbose=False):
    """bake one atlas of a model; {maps, size, uv: {part: [uv per LOD]}, density}"""
    D = model; ps = {n: p for n, p in D['parts'].items() if p['tex'] == tex and 'like' not in p}; size = size or D['tex'][tex]; m, fg = merged(list(ps.values()))
    st = []
    for p in ps.values():
        for q in p.get('st', ()): st.append(dict(q, o=np.asarray(q['o'], float) + p['pivot'], img=M.stencil(q, q.get('bridge', True), q.get('px', 40)) if 'hs' in q else M.text(q['lines'])))
    src = b''.join(np.ascontiguousarray(np.round(a, 4)).tobytes() for a in (m.V, m.T, m.F, m.FC, m.FP)) + repr([sorted((k, str(v)) for k, v in c.items()) for c in m.charts]).encode() + repr([sorted((k, str(v)) for k, v in q.items()) for q in m.parts]).encode() + repr((size, D['od'], [(q['lines'], q['o'], q['color'], q.get('px')) for q in st])).encode() + b''.join(open(os.path.join(HERE, f), 'rb').read() for f in ('gunmat.py', 'bake.py', 'core.py'))
    f = os.path.join(CACHE, hashlib.md5(src).hexdigest()[:16] + '.pkl'); os.makedirs(CACHE, exist_ok=True); fill = 0.86
    if os.path.exists(f): b = pickle.load(open(f, 'rb'))
    else:
        gr = {i: dict(ground=None if p.get('ground') is None else p['ground'] + p['pivot'][2], res=p.get('res', 0.3), scales=p.get('scales', (1.5, 3, 6, 12, 24)), k=p.get('aok', 1.0)) for i, p in enumerate(ps.values())}
        sh = M.shaders(m, st, D['od'], D['od']); sh.update(D.get('mats', lambda *_: {})(m, sh, st))
        if tex == 'wreck': sh = {n: M.burnt(f_) for n, f_ in sh.items()}
        b = bake.bake(m, sh, size=size, fill=fill, verbose=verbose, ao_of=dict(face=fg, groups=gr)); b = {k: (b[k].astype(np.float16) if k != 'density' else b[k]) for k in ('color', 'normal', 'rough', 'ao', 'metal', 'density')}; pickle.dump(b, open(f, 'wb'))
    maps = {k: np.asarray(v, np.float32) for k, v in b.items() if k != 'density'}
    d, rects = bake.pack(m.charts, size, fill); uv = {}; c0 = 0
    for n, p in ps.items():
        L = lods(p); k = len(L[0].charts); uv[n] = [bake.atlas_uv(q, rects[c0:c0 + k], size) for q in L]; c0 += k
    for n, p in D['parts'].items():          # a second state of a part (empty tube) on the same texels
        if p['tex'] == tex and 'like' in p: c0 = sum(len(lods(ps[q])[0].charts) for q in list(ps)[:list(ps).index(p['like'])]); L = lods(p); uv[n] = [bake.atlas_uv(q, rects[c0:c0 + len(L[0].charts)], size) for q in L]
    return dict(maps=maps, size=size, uv=uv, density=b['density'], rects=rects, mesh=m)


def tris(model): return {n: [len(m.F) for m in lods(p)] for n, p in model['parts'].items()}
