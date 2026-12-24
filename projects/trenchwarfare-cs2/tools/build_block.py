"""Models of the closed trench end (24 Dec 2026): a tangle of broken timber per side, for tools/patch_block.py. AI-generated (Claude) for skink52.
usage: python tools/build_block.py [--out out/step37/addon] [--stage]          --stage: also into out/addon, where the checks look. A few seconds; nothing compiled, nothing written outside --out / out/addon
  tw/block_timber_gb, block_timber_de   split pit props, a broken cap beam, revetment boards: about 110 wide, no hull (the player clip stands in front), one LOD of some 500 triangles
The notices beside it (tw/sign_blocked_gb, sign_blocked_de) are made with the other hand-made signs: tools/p_signs.py, build_step41.py.
Each writes deploy_files.txt beside the addon folder."""
import argparse, json, math, os, re, shutil, sys
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE); sys.path.insert(0, HERE)
import look_lib as L                                  # noqa: E402
import build_step28 as B28                            # noqa: E402  board()
STOCK = 'materials/models/tw/stock/'; WOOD, BARK = STOCK + 'boards_trench.vmat', STOCK + 'bark_maple.vmat'


def pole(a, b, r0, r1, seed, n=8, split=0.0):
    """round pit prop from a to b with a splintered end at b (split = length of the splinters)"""
    R = np.random.RandomState(seed); a, b = np.array(a, float), np.array(b, float); d = b - a; ln = np.linalg.norm(d); d /= ln; u = np.cross(d, (0, 1, .1)); u /= np.linalg.norm(u); v = np.cross(d, u); T = []
    ring = lambda t, r, k: [a + d * (ln * t) + (u * math.cos(2 * math.pi * i / n) + v * math.sin(2 * math.pi * i / n)) * r * (1 + k * (R.rand() - .5)) for i in range(n)]
    A = [ring(0, r0, .1), ring(.35, r0 * .55 + r1 * .45, .16), ring(.72, r0 * .25 + r1 * .75, .14), ring(1, r1, .1)]
    def tri(p, q, w, uv, m, c):
        nn = np.cross(q - p, w - p)
        if np.dot(nn, (p + q + w) / 3 - c) < 0: q, w = w, q; uv = (uv[0], uv[2], uv[1])
        T.append(([p, q, w], [(x - c) / max(np.linalg.norm(x - c), 1e-6) if m == BARK else nn / (np.linalg.norm(nn) + 1e-9) * (1 if np.dot(nn, (p + q + w) / 3 - c) > 0 else -1) for x in (p, q, w)], list(uv), m))
    for k in range(3):
        c = a + d * ln * (.17, .53, .86)[k]
        for i in range(n):
            j = (i + 1) % n; U = lambda ii, kk: (ii / n * .5, kk * ln / 3 / 110); tri(A[k][i], A[k][j], A[k + 1][j], (U(i, k), U(i + 1, k), U(i + 1, k + 1)), BARK, c); tri(A[k][i], A[k + 1][j], A[k + 1][i], (U(i, k), U(i + 1, k + 1), U(i, k + 1)), BARK, c)
    for e, c0, sg in ((A[0], a, -1), (A[3], b, 1)):
        for i in range(n):
            j = (i + 1) % n; tip = c0 + d * sg * (split * R.uniform(.15, 1.0) if sg > 0 and split else .2) + (e[i] - c0) * (.45 if sg > 0 and split else 0); tri(e[i], e[j], tip, ((0, 0), (.06, 0), (.03, .12)), WOOD, c0 - d * sg * 4)
            if sg > 0 and split: tri(e[j], c0 - d * 2, tip, ((0, 0), (.06, 0), (.03, .12)), WOOD, c0 - d * 30)
    return T


def plank(a, b, w, t, up, seed):
    """a board with a slanted, splintered far end"""
    T = B28.board(a, b, w, t, WOOD, up=up); R = np.random.RandomState(seed); a, b = np.array(a, float), np.array(b, float); d = (b - a) / np.linalg.norm(b - a)
    for k in range(3): q = R.uniform(-.35, .35) * w; s = np.cross(d, up); s /= np.linalg.norm(s); T += B28.board(b - d * 3 + s * q, b + d * R.uniform(4, 13) + s * q * .9, w * .2, t * .8, WOOD, up=up)
    return T


def tangle(side):
    """local x across the trench, y into the block (0 = the face of the bags), z over the trench floor (the bags' top at 98)"""
    F = (0, 1, 0)                                      # board normal: flat against the face
    if side == 'gb':
        T = pole((-50, -5, -6), (-46, -1, 121), 5.2, 4.6, 1, split=9) + pole((51, -5, -6), (45, 1, 84), 5.0, 4.4, 2, split=14)                          # the two standing props, the right one snapped
        T += pole((-57, -4.5, 101), (38, -6.5, 47), 5.2, 4.8, 3, split=15)                                                                                # the cap beam: one end still up, the other down
        T += pole((20, 34, 84), (57, -2, 128), 4.4, 3.8, 4, split=10) + pole((-8, 40, 82), (-31, 4, 136), 4.0, 3.4, 5, split=12)                         # props of the bay behind, thrown up through the bags
        for k, (a, b, w) in enumerate((((-54, -10.4, 25), (22, -8, 3.5), 8.0), ((55, -10.6, 43), (2, -8.4, 4), 7.5), ((14, 10, 98), (55, 4, 113), 9.0), ((-52, 12, 100), (6, 9, 111), 9.0), ((-20, 20, 98), (34, 26, 122), 8.0))): T += plank(a, b, w, 1.5, F if k < 2 else (.2, .5, 1), 10 + k)
    else:
        T = pole((52, -5, -6), (49, -2, 124), 5.4, 4.6, 21, split=8) + pole((-52, -5, -6), (-47, -4, 30), 5.0, 4.6, 22, split=12)
        T += pole((57, -5, 88), (-26, -7, 26), 5.2, 4.6, 23, split=13)
        T += pole((-30, 30, 74), (-57, 0, 116), 4.6, 3.8, 24, split=11) + pole((12, 42, 84), (22, 2, 139), 4.0, 3.2, 25, split=12)
        for k, (a, b, w) in enumerate((((55, -10.4, 34), (-14, -9, 45), 8.0), ((54, -11.4, 21), (-22, -10, 3.5), 8.0), ((54, 8, 100), (4, 12, 112), 9.0), ((-6, 24, 92), (-52, 14, 101), 9.0))): T += plank(a, b, w, 1.5, F if k < 2 else (-.2, .5, 1), 30 + k)
    return T


VMDL = B28.VMDL
def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0]); ap.add_argument('--out', default=os.path.join(PROJ, 'out', 'step37', 'addon')); ap.add_argument('--stage', action='store_true'); a = ap.parse_args(); F, bd = {}, {}
    for side in ('gb', 'de'):
        n = 'block_timber_' + side; T = tangle(side); nm = {WOOD: 'stock_boards', BARK: 'stock_bark'}; Ls = ['version 1', 'nodes', '0 "root" -1', 'end', 'skeleton', 'time 0', '0 0 0 0 0 0 0', 'end', 'triangles']
        for P, N, U, m in T: Ls.append(nm[m]); Ls += ['0 %.4f %.4f %.4f %.4f %.4f %.4f %.5f %.5f' % (*L.unhammer(p), *L.unhammer(q), *u) for p, q, u in zip(P, N, U)]
        F['models/tw/%s/%s_lod0.smd' % (n, n)] = '\n'.join(Ls + ['end', '']); F['models/tw/%s/%s.vmdl' % (n, n)] = VMDL.replace('ammo_niche', n) % '\n'.join('{ from = "%s.vmat" to = "%s" },' % (nm[k], k) for k in (BARK, WOOD))
        V = np.array([p for t in T for p in t[0]]); bd['models/tw/%s/%s.vmdl' % (n, n)] = [[round(float(v), 1) for v in V.min(0)], [round(float(v), 1) for v in V.max(0)]]; print(n, len(T), 'triangles', bd['models/tw/%s/%s.vmdl' % (n, n)])
    for root in [os.path.abspath(a.out)] + ([os.path.join(PROJ, 'out', 'addon')] if a.stage else []):
        for r, v in F.items():
            p = os.path.join(root, *r.split('/')); os.makedirs(os.path.dirname(p), exist_ok=True)
            if isinstance(v, bytes): open(p, 'wb').write(v)
            elif isinstance(v, str): open(p, 'w', encoding='utf-8', newline='\n').write(v)
            else: v.save(p)
    open(os.path.join(os.path.dirname(os.path.abspath(a.out)), 'deploy_files.txt'), 'w', encoding='utf-8', newline='\n').write('# 24 Dec 2026: the closed trench end (tools/build_block.py); 2 models to compile\n' + '\n'.join('%s <- out/%s/addon/%s' % (r, os.path.basename(os.path.dirname(os.path.abspath(a.out))), r) for r in sorted(F)) + '\n'); json.dump(bd, open(os.path.join(os.path.dirname(os.path.abspath(a.out)), 'bounds.json'), 'w'), indent=1); print(len(F), 'files')


if __name__ == '__main__': main()
