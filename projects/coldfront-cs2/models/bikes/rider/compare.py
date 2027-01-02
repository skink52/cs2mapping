"""compare.py: way A (six arm props, arms.mjs) above way B (one figure, clips of ride.mjs): 9 steer angles, from the driver's camera, the front and the side.   python compare.py [w|e] <out folder>      AI-generated (Claude)."""
import json, os, sys
import numpy as np
import look as L, parts as PA, shots, families
import tankgl as G
from PIL import Image
S9 = (-40, -30, -20, -10, 0, 10, 20, 30, 40); VIEW = dict(camera=((-130, 0, 74), (0, 0, 50), 34), front=((118, 0, 60), (4, 0, 44), 32), side=((2, 160, 46), (0, 0, 42), 28), armL=((20, 62, 62), (0, 10, 48), 32), armR=((20, -62, 62), (0, -10, 48), 32))


def props(slug, P0, b, R, steer, cache={}):
    k = (slug, b)
    if k not in cache: cache[k] = (PA.cut(slug, P0), PA.frames(b, PA.joints(slug, P0))[0], L.man(slug, P0))
    C, X, whole = cache[k]; T, gap = PA.items(b, steer, R, C, X); out = []
    tex = {len(i['F']): i['tex'] for i in whole}
    M = tex_by_name(slug, whole)
    for g, chunks in C.items():
        R0, t0 = X[g]; R1, t1 = T[g]
        for V, N, UV, F, m in chunks: out.append(dict(V=((V - t0) @ R0).astype(float), N=(N @ R0).astype(float), F=F, UV=UV.astype(float), tex=M[m], R=R1, t=t1))
    return out, gap


def tex_by_name(slug, whole, memo={}):
    if slug not in memo:
        import dmx9, cs2view
        d = dmx9.DMX.load(cs2view.body_path(L.ROOT, slug)); n = [s.attrs['material'][1].attrs['mtlName'][1] for e in d.elements if e.type == 'DmeMesh' for s in e.attrs['faceSets'][1]]; keys = [k for k in L._T if k[0] == slug]
        memo[slug] = {m: L._T[k] for m, k in zip(n, sorted(keys, key=lambda q: (q[1], q[2])))}
    return memo[slug]


def main():
    b = sys.argv[1]; out = sys.argv[2]; os.makedirs(out, exist_ok=True); fam = PA.WHO[b]; slug = families.MAIN[fam]; J = json.load(open('%s/poses_%s_%s.json' % (L.WORK, fam, b))); R = json.load(open(L.WORK + '/rider_parts.json'))[b]; B = shots.Bike(b); P0 = L.pose(J['s0'])
    A = {s: props(slug, P0, b, R, s) for s in S9}; print('arm too short by', {s: {k: round(v, 2) for k, v in A[s][1].items() if v} for s in S9})
    for v, (e, at, fov) in VIEW.items():
        rows = [[], []]
        for s in S9: bike = B.items(steer=s); rows[0].append(shots.shot(bike + A[s][0], e, at, 'A props  %+d' % s, 420, 400, fov=fov)); rows[1].append(shots.shot(bike + L.man(slug, L.pose(J['s%d' % s])), e, at, 'B clips  %+d' % s, 420, 400, fov=fov))
        half = lambda r: [np.hstack(r[:5]), np.hstack(r[4:])]; Image.fromarray(np.vstack([half(rows[0])[0], half(rows[1])[0], half(rows[0])[1], half(rows[1])[1]])).save('%s/AB_%s_%s.jpg' % (out, b, v), quality=88); print(v, flush=True)


if __name__ == '__main__': main()
