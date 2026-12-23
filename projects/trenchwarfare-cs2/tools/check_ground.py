"""The wet October ground, proved on the finished map (gate of deploy_tw.py). Exit 1 on a fault; reads only, under 1 GB, about a minute.
usage: python tools/check_ground.py <final map> <the same chain's map before stage 9g_ground> [<3D skybox map>]        (9t_tint.vmap 9s_signs.vmap)
 1 every mesh of the map: same node, place, vertices, faces, uv, normals, physics, group and materials as before the stage; only paint and the two material names may differ, and only in tw_gen / tw_mud
 2 wetness: none on high ground, none on the outermost ground; the share of puddle in no man's land between 2 and 9 % (skink52: sheen only in low places)
 3 the 3D skybox: its ground has the same materials and is dry; along the border the colour differs by less than a quarter (95 of 100 corners; it was .42 before)
 4 the materials exist (out/addon or the addon), name only files that exist, and the ground's dry roughness is .85 or more
AI-generated (Claude) for skink52."""
import hashlib, os, re, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from vmap_np import Vmap                                     # noqa: E402
import look_lib as L, patch_ground as PG                     # noqa: E402
SWAP = {PG.NFOREST: PG.FOREST, PG.NWATER: PG.WATER}; PAINT = (PG.TINT, PG.BLEND); lin = lambda c: np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def scan(path, ground):
    m = Vmap(path); R, V = {}, []
    for n in m.of(b'CMapMesh'):
        q = m.mesh(n)
        if q is None: continue
        h = hashlib.sha1(); ms = [SWAP.get(x, x) for x in q['mats']]; pr = {k: hashlib.sha1(q['fv'][k].tobytes()).hexdigest() for k in PAINT if k in q['fv']}
        for a in (q['P'], q['ev'], q['nx'], q['ef'], q['evd'], q['v'], q['fe'], q['fdi']): h.update(np.ascontiguousarray(a).tobytes())
        for g in ('vs', 'fv', 'fd'):
            for k in sorted(q[g]):
                if k not in PAINT: h.update(k.encode()); h.update(q[g][k].tobytes())
        for k in (b'physicsType', b'disableShadows', b'bakelighting', b'renderToCubemaps', b'smoothingAngle', b'tintColor'): h.update(repr(m.val(q['r'], k)).encode())
        h.update(repr((ms, q['vg'])).encode()); R[m.val(q['r'], b'nodeID')] = (h.hexdigest(), pr, tuple(q['mats']), q['vg'])
        if ground and q['vg'] in ('tw_gen', 'tw_sky') and set(q['mats']) <= {PG.BATTLE, PG.NFOREST}: T, D, _ = m.tris(q); V.append(np.concatenate([q['P'][T], q['fv'][PG.TINT][D][..., :3], q['fv'][PG.BLEND][D][..., [0, 2]], np.full(T.shape + (1,), PG.NFOREST in q['mats'])], 2).astype('f4'))
    return R, np.concatenate(V) if V else None


def mean(p):
    from PIL import Image
    return lin(np.asarray(Image.open(p).convert('RGB').resize((256, 256), Image.BOX), float) / 255).reshape(-1, 3).mean(0)


def main():
    if len(sys.argv) < 3: sys.exit(__doc__)
    A, V = scan(sys.argv[1], True); B, _ = scan(sys.argv[2], False); F = []; n = dict(meshes=len(A), painted=0, renamed=0)
    if set(A) != set(B): F.append('%d meshes appeared or went' % len(set(A) ^ set(B)))
    for i in set(A) & set(B):
        a, b = A[i], B[i]
        if a[0] != b[0]: F.append('mesh %s: more than paint changed' % i)
        ch = a[1] != b[1] or a[2] != b[2]; n['painted'] += a[1] != b[1]; n['renamed'] += a[2] != b[2]
        pond = a[1] == b[1] and a[2] != b[2] and a[2] == tuple(PG.NWATER if x == PG.WATER else x for x in b[2])          # skink52's two ponds: only the water's name
        n['ponds of skink52'] = n.get('ponds of skink52', 0) + (pond and a[3] in ('tw_user', ''))
        if ch and a[3] not in ('tw_gen', 'tw_mud') and not (pond and a[3] in ('tw_user', '')): F.append('mesh %s of group %r changed' % (i, a[3]))
    if n.get('ponds of skink52') != 2: F.append("skink52's two ponds have the new water: %s found" % n.get('ponds of skink52'))
    if V is None: sys.exit('check_ground: no ground with our materials: stage 9g_ground did not run')
    from scipy import ndimage as nd
    P = V[..., :3]; top = P[..., 2].min(1) > -190; c = P.mean(1); wet = V[..., 7].mean(1); e, f = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]; ar = np.abs(e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]) / 2; nm = top & (np.abs(c[:, 0]) < 1450) & (np.abs(c[:, 1]) < 1500)
    W, H = 240, 248; ix = ((c[:, 0] + 7680) / 64).astype(int); iy = ((c[:, 1] + 9216) / 64).astype(int); g = np.zeros((H, W)); w_ = np.zeros((H, W)); np.add.at(g, (iy[top], ix[top]), c[top, 2] * ar[top]); np.add.at(w_, (iy[top], ix[top]), ar[top]); k = w_ > 0; s = nd.gaussian_filter(np.where(k, g, 0), 2.4) / np.maximum(nd.gaussian_filter(w_, 2.4), 1e-6); hi = nm & (c[:, 2] > s[iy, ix] + 14)
    p = ar[nm & (wet > .8)].sum() / ar[nm].sum(); n['puddle share, no man\'s land'] = round(float(p), 3); n['wettest tenth of the high ground'] = round(float(np.percentile(wet[hi], 90)), 3); n['high triangles'] = int(hi.sum())
    if not .02 <= p <= .09: F.append('puddles on %.1f %% of no man\'s land (2 to 9 wanted)' % (100 * p))
    if np.percentile(wet[hi], 90) > .12: F.append('high ground is wet: %.2f' % np.percentile(wet[hi], 90))
    Q = V.reshape(-1, V.shape[2]); b = (np.abs(np.abs(Q[:, 0]) - 7168) < 1) | (np.abs(np.abs(Q[:, 1]) - 6144) < 1)
    if Q[b, 7].max() > 0: F.append('the outermost ground is wet')
    if len(sys.argv) > 3:
        S, K = scan(sys.argv[3], True)
        if K is None: F.append('the 3D skybox does not have the new ground')
        else:
            K = K.reshape(-1, K.shape[2]); K[:, :3] *= 16; n['skybox wet'] = float(K[:, 7].max())
            if K[:, 7].max() > 0: F.append('the 3D skybox ground is wet')
            from scipy.spatial import cKDTree
            g_ = PG.G + 'tw_%s_color.png'; mu, gr, di = (mean(L.find(g_ % q)) for q in ('mud', 'grass', 'dirt')); col = lambda X: np.where(X[:, 8:9] > 0, (1 - X[:, 6:7]) * gr + X[:, 6:7] * di, (1 - X[:, 6:7]) * mu + X[:, 6:7] * gr) * lin(X[:, 3:6]); E = Q[b & (Q[:, 2] > -190)]; d, j = cKDTree(K[:, :2]).query(E[:, :2]); E, j = E[d < 300], j[d < 300]; x, y = col(E), col(K[j]); r = np.abs(x - y).sum(1) / x.sum(1); n['border colour difference, 95 of 100 corners'] = round(float(np.percentile(r, 95)), 3)
            if np.percentile(r, 95) > .25: F.append('the skybox ground does not match at the border: %.2f' % np.percentile(r, 95))
    for v in (PG.BATTLE, PG.BANK, PG.NFOREST, PG.NWATER):
        f_ = L.find(v); t = open(f_, encoding='utf-8').read() if f_ else ''
        if not t: F.append('no %s' % v); continue
        miss = [x for x in re.findall(r'"(materials/[^"]+\.(?:png|exr|tga))"', t) if not L.find(x)]; F += ['%s: no %s' % (v, x) for x in miss]
        for x in re.findall(r'"TextureRoughness\d"\s+"([^"]+)"', t):
            q = L.find(x)
            if q:
                from PIL import Image
                o = np.asarray(Image.open(q).convert('L').resize((256, 256)), float).mean() / 255
                if o < .85: F.append('%s: dry roughness %.2f in %s' % (v, o, x))
    print(n); print(*F[:30], sep='\n'); print('RESULT:', 'FAILED %d' % len(F) if F else 'clean'); return bool(F)


if __name__ == '__main__': sys.exit(main())
