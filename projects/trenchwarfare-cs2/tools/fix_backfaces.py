"""Separate the back-to-back shells of the aircraft models (skink52, 11 Dec 2026: "Z-fighting on the fokker engines (black engine shroud
behind the propeller fights with the red wood)").
The plane materials render back faces (F_RENDER_BACKFACES 1: wings and fabric are one sheet). Their cowlings and some panels are
two copies of one surface, back to back at the same depth, one painted on each side (the Dr.I cowling: red outside, dark inside), so
the far side's back face fights the near side's front face. Every triangle that lies on an opposite-facing triangle (normals < -0.97,
planes < 0.1 u apart, overlapping) moves LIFT along its vertex normals, and so does every vertex anywhere with the same position and
normal, so each side stays watertight: from either side the face that faces you is now 2 x LIFT nearer. Dr.I main mesh: 1,826 pairs.
Originals go to out/backup_models/<stamp>/ first (docs/reference/file-safety.md); a second run finds (almost) nothing to move.

usage: python tools/fix_backfaces.py [model dir ...] [--dry] [--lift CAP]   (default: MODELS; every render SMD its vmdls name; FORCE-compile the vmdls after)
  The gap is 0.25 % of the model's size, 0.05 u .. CAP (0.35). Run it once per model: a second run moves the shells apart again.
Level: "simulated" (pair search, smd_view render: the speckled Dr.I cowling is clean); not seen in CS2. AI-generated (Claude) for skink52.
"""
import os, sys, shutil, time
import numpy as np
from scipy.spatial import cKDTree

def inside(q, T, m=0.02):
    a, b, c = T; v0, v1, v2 = b - a, c - a, q - a
    d00, d01, d11, d20, d21 = v0 @ v0, v0 @ v1, v1 @ v1, v2 @ v0, v2 @ v1
    den = d00 * d11 - d01 * d01
    if abs(den) < 1e-12: return False
    v = (d11 * d20 - d01 * d21) / den; w = (d00 * d21 - d01 * d20) / den
    return v > m and w > m and v + w < 1 - m
def overlap(k, r, P, cen):
    return inside(cen[r], P[k]) or inside(cen[k], P[r]) or any(inside(p, P[k], 0.05) for p in (P[r][0] * .6 + cen[r] * .4, P[r][1] * .6 + cen[r] * .4, P[r][2] * .6 + cen[r] * .4))
from PIL import Image


MD = r'C:\source1\links\content_addons\mg_trenchwarfare\models\tw'
# every model whose materials render back faces (F_RENDER_BACKFACES 1), 11 Dec 2026; the planes first (skink52's report)
MODELS = ['ext/plane_dr1', 'ext/plane_spad7', 'ext/field_telephone', 'ext/gun_75mm', 'ext/helmet_brodie_ext', 'ext/helmet_stahl_ext',
          'ext/howitzer_bl8', 'ext/mortar_58mm', 'ext/petrol_can', 'ext/stretcher_ext', 'ext/stump_burnt', 'ext/tank_a7v', 'ext/tank_renault_ft']


def lift_for(d, cap):
    """0.25 % of the model's size, 0.05..cap u: a 400 u aircraft 0.35 (the cap), a 25 u helmet 0.06"""
    import glob, re
    lo, hi = np.full(3, 1e9), np.full(3, -1e9)
    for v in glob.glob(os.path.join(MD, d, '*.vmdl')):
        for f in re.findall(r'filename = "([^"]+\.smd)"', open(v).read()):
            p = os.path.join(MD, d, os.path.basename(f))
            if 'hull' in f or not os.path.exists(p): continue
            for l in open(p):
                q = l.split()
                if len(q) >= 9 and q[0] == '0':
                    try: x = np.array(list(map(float, q[1:4]))); lo = np.minimum(lo, x); hi = np.maximum(hi, x)
                    except ValueError: pass
            return float(np.clip(0.0025 * np.linalg.norm(hi - lo), 0.05, cap))
    return cap


def smds_of(d):
    import glob, re
    out = set()
    for v in glob.glob(os.path.join(MD, d, '*.vmdl')):
        for f in re.findall(r'filename = "([^"]+\.smd)"', open(v).read()):
            if 'hull' not in f and 'phys' not in f and os.path.exists(os.path.join(MD, d, os.path.basename(f))): out.add(os.path.basename(f))
    return sorted(out)


def fix(smd, out, LIFT):
    L = open(smd).read().split('\n'); i0 = L.index('triangles') + 1
    rows = []; i = i0
    while i + 3 < len(L) and L[i] != 'end':
        rows.append((L[i], [L[i + k].split() for k in (1, 2, 3)])); i += 4
    tail = L[i:]
    V = np.array([[list(map(float, v[1:9])) for v in r[1]] for r in rows]); P = V[:, :, 0:3].copy()
    fn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); fn /= np.maximum(1e-9, np.linalg.norm(fn, axis=1))[:, None]; cen = P.mean(1)
    tr = cKDTree(cen); pick = set(); n = 0
    for k in range(len(P)):
        for r in tr.query_ball_point(cen[k], 4.0):
            if r <= k: continue
            if fn[k] @ fn[r] < -0.97 and abs((fn[k] * (cen[r] - cen[k])).sum()) < 0.1 and overlap(k, r, P, cen): pick.add(k); pick.add(r); n += 1
    key = lambda t, j: (tuple(np.round(V[t, j, 0:3], 3)), tuple(np.round(V[t, j, 3:6], 2)))
    keys = {key(t, j) for t in pick for j in range(3)}
    moved = 0
    for t in range(len(V)):
        for j in range(3):
            if key(t, j) in keys:
                nn = V[t, j, 3:6]; nn = nn / max(1e-9, np.linalg.norm(nn))
                if nn @ fn[t] < 0.2: continue          # a normal at odds with its face: leave it
                V[t, j, 0:3] = P[t, j] + nn * LIFT; moved += 1
    print('%s: %d tris, %d back-to-back pairs, %d tris in them, %d vertices moved %.2f u' % (smd.split('/')[-1], len(rows), n, len(pick), moved, LIFT))
    o = L[:i0]
    for t, (mat, vs) in enumerate(rows):
        o.append(mat)
        for k in range(3): o.append(' '.join([vs[k][0]] + ['%.4f' % x for x in V[t, k, 0:6]] + ['%.5f' % x for x in V[t, k, 6:8]] + vs[k][9:]))
    open(out, 'w', newline='\n').write('\n'.join(o + tail))


def main():
    dry = '--dry' in sys.argv; cap = float(sys.argv[sys.argv.index('--lift') + 1]) if '--lift' in sys.argv else 0.35
    names = [a for a in sys.argv[1:] if not a.startswith('--') and a != str(cap)] or MODELS
    bk = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'out', 'backup_models', time.strftime('%Y%m%d_%H%M%S'))
    for m in names:
        lift = lift_for(m, cap); print('%s: lift %.2f u' % (m, lift))
        for n in smds_of(m):
            src = os.path.join(MD, m, n)
            if dry: fix(src, os.devnull, 0.0); continue
            os.makedirs(os.path.join(bk, m), exist_ok=True); shutil.copy2(src, os.path.join(bk, m, n))
            fix(src, src, lift)
    if not dry: print('originals in', bk)


if __name__ == '__main__': main()
