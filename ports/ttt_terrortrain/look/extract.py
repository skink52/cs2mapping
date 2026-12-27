"""All drawn faces of a vmap: polygons (world), uvs, material, owner; -> pickle"""
import sys, pickle
sys.path.insert(0, 'C:/source1/cs2mapping/tools')
import numpy as np, vmapedit as V
def run(path, out):
    m = V.Map(path); R = []; ents = []
    def rec(i, owner, xf):
        for c in m.children(i):
            t = m.type(c)
            o2 = owner
            if t == b'CMapEntity':
                p = m.props(c); d = {}
                for a in p['attrs']:
                    try: d[a[0].decode()] = a[2].decode('utf-8','replace') if isinstance(a[2], bytes) else a[2]
                    except Exception: pass
                ents.append((c, m.g(c, b'origin'), m.g(c, b'angles'), m.g(c, b'scales'), d)); o2 = len(ents)-1
            if t == b'CMapMesh':
                md = m.g(c, b'meshData')
                mats = [x.decode().lower() for x in m.g(md, b'materials') or []]
                S = {}
                for k in (b'vertexData', b'faceVertexData', b'faceData'):
                    dd = m.g(md, k)
                    for st in m.g(dd, b'streams') or []: S[k.decode()+'/'+m.E[st]['name'].decode().split(':')[0]] = m.g(st, b'data')
                fei, evi, nxt, vdi, fdi, evd = (m.g(md, k) for k in (b'faceEdgeIndices', b'edgeVertexIndices', b'edgeNextIndices', b'vertexDataIndices', b'faceDataIndices', b'edgeVertexDataIndices'))
                pos = S['vertexData/position']; uv = S.get('faceVertexData/texcoord'); mi = S.get('faceData/materialindex')
                nrm = S.get('faceVertexData/normal')
                o = m.g(c, b'origin', [0]*3); a = m.g(c, b'angles', [0]*3); sc = m.g(c, b'scales', [1]*3)
                for f, he in enumerate(fei):
                    fi = fdi[f]; mat = mats[mi[fi]] if mi is not None and 0 <= mi[fi] < len(mats) else ''
                    P, U = [], []; h = he
                    for _ in range(400):
                        p = pos[vdi[evi[h]]]; P.append(V.xform([p[k]*sc[k] for k in range(3)], o, a)); U.append(uv[evd[h]] if uv else (0,0)); h = nxt[h]
                        if h == he: break
                    R.append((c, f, mat, o2, np.array(P, float), np.array(U, float)))
            rec(c, o2, None)
    rec(m.world, -1, None)
    pickle.dump((R, ents), open(out, 'wb')); return R, ents
if __name__ == '__main__':
    R, ents = run(sys.argv[1], sys.argv[2]); print(len(R), 'faces', len(ents), 'ents')
    import collections
    def area(P): 
        q=np.roll(P,-1,0); return np.linalg.norm(np.cross(P-P[0],q-P[0]).sum(0))/2
    A = collections.Counter(); N=collections.Counter()
    for c,f,mat,o,P,U in R: A[mat]+=area(P); N[mat]+=1
    for k,v in A.most_common(80): print('%12.0f %6d %s'%(v,N[k],k))
    C=collections.Counter(e[4].get('classname') for e in ents); print(C)
    M=collections.Counter((e[4].get('model')or'')+' ['+e[4].get('classname')+']' for e in ents if e[4].get('model')); 
    for k,v in M.most_common(150): print(v,k)
