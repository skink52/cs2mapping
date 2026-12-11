"""Pull apart faces stacked on faces (same-facing z-fighting) in the tw models (11 Dec 2026, after skink52's z-fighting report on the
Fokker; a sweep of all 99 model folders found these on top of the back-to-back shells tools/fix_backfaces.py fixes).
A pair: two triangles facing the same way (normals > 0.97), planes < 0.05 u apart, overlapping, with different UVs. In each pair the
overlay moves: the one already in front where there is a gap (a decal over boards: the intended order is kept and widened), else the
later one in the file (exact duplicates, e.g. the A7V roof: four 544 sq u triangles twice). Overlay vertices move out along the mean
normal of their overlay faces until the gap is GAP (0.25 % of the model's size, 0.05..0.35 u); every corner with the same position and UV
moves with them (the overlay's own piece stays whole) unless it belongs to a base face (then it stays: no crack in the base). Originals to out/backup_models/<stamp>/ first.
Run once per model: a second run finds almost all pairs gone (the gap is above 0.05); the few left share corners with their base.

usage: python tools/fix_stacked.py [model dir ...] [--dry]      (default: MODELS; every render SMD its vmdls name; FORCE-compile after)
Level: "simulated" (pair search, smd_view render); not seen in CS2. AI-generated (Claude) for skink52.
"""
import os, sys, shutil, time
import numpy as np
from scipy.spatial import cKDTree
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from fix_backfaces import overlap, lift_for, smds_of, MD     # noqa: E402

# the sweep's hits over ~10 sq u (wire_fence_a/b and cheval left out: their "pairs" are twisted wire strands, not panels)
MODELS = ['ext/tank_a7v', 'sign_airfield_gb', 'ext/plane_dr1', 'ext/plane_spad7', 'ext/tank_renault_ft', 'ext/stretcher_ext',
          'revet_iron_128', 'revet_iron', 'tree_shattered_a', 'tree_shattered_b', 'ext/gm_canon75', 'ext/gun_75mm', 'ext/field_telephone',
          'stump_a', 'ammo_box_mortar', 'ext/helmet_stahl_ext', 'crate_german', 'crate_long', 'crate_medical', 'crate_shells', 'wreck_tank',
          'ext/helmet_brodie_ext', 'tl_brazier']


def fix(smd, out, GAP):
    L = open(smd).read().split('\n'); i0 = L.index('triangles') + 1; rows = []; i = i0
    while i + 3 < len(L) and L[i] != 'end':
        rows.append((L[i], [L[i + k].split() for k in (1, 2, 3)])); i += 4
    tail = L[i:]
    V = np.array([[list(map(float, v[1:9])) for v in r[1]] for r in rows]); P = V[:, :, 0:3].copy(); UV = V[:, :, 6:8].mean(1)
    fn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); ar = np.linalg.norm(fn, axis=1) / 2; fn /= np.maximum(1e-9, 2 * ar)[:, None]
    cen = P.mean(1); tr = cKDTree(cen)
    over, base, need = set(), set(), {}
    for k in range(len(P)):
        if ar[k] < 0.01: continue
        for r in tr.query_ball_point(cen[k], 3.0):
            if r <= k or ar[r] < 0.01: continue
            if fn[k] @ fn[r] > 0.97 and np.abs(UV[k] - UV[r]).sum() > 0.002:
                g = fn[k] @ (cen[r] - cen[k])
                if abs(g) < 0.05 and overlap(k, r, P, cen):
                    top, bot = (r, k) if g > 0.001 else (k, r) if g < -0.001 else (r, k)    # in front, else the later one
                    over.add(top); base.add(bot); need[top] = max(need.get(top, 0), GAP - abs(g))
    key = lambda t, j: (tuple(np.round(P[t, j], 3)), tuple(np.round(V[t, j, 6:8], 4)))     # position + UV: a duplicate's own corners
    basekeys = {key(t, j) for t in base - over for j in range(3)}
    push = {}
    for t in over:
        for j in range(3):
            k = key(t, j)
            if k in basekeys: continue
            a = push.setdefault(k, [np.zeros(3), 0.0]); a[0] += fn[t]; a[1] = max(a[1], need[t])
    moved = 0
    for t in range(len(V)):
        for j in range(3):
            a = push.get(key(t, j))
            if a is None: continue
            n = a[0] / max(1e-9, np.linalg.norm(a[0])); V[t, j, 0:3] = P[t, j] + n * a[1]; moved += 1
    print('%s: %d tris, %d stacked overlays, %d vertices moved (gap %.2f u)' % (os.path.basename(smd), len(rows), len(over), moved, GAP))
    o = L[:i0]
    for t, (mat, vs) in enumerate(rows):
        o.append(mat)
        for k in range(3): o.append(' '.join([vs[k][0]] + ['%.4f' % x for x in V[t, k, 0:6]] + ['%.5f' % x for x in V[t, k, 6:8]] + vs[k][9:]))
    if out: open(out, 'w', newline='\n').write('\n'.join(o + tail))
    return len(over)


def main():
    dry = '--dry' in sys.argv
    names = [a for a in sys.argv[1:] if not a.startswith('--')] or MODELS
    bk = os.path.join(os.path.dirname(HERE), 'out', 'backup_models', time.strftime('%Y%m%d_%H%M%S'))
    for m in names:
        gap = lift_for(m, 0.35)
        for n in smds_of(m):
            src = os.path.join(MD, m, n)
            if dry: fix(src, None, gap); continue
            os.makedirs(os.path.join(bk, m), exist_ok=True); shutil.copy2(src, os.path.join(bk, m, n))
            fix(src, src, gap)
    if not dry: print('originals in', bk)


if __name__ == '__main__': sys.exit(main())
