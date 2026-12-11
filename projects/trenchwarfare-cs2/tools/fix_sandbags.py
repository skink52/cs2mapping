"""Remove the overhanging end sandbags of the tw sandbag walls (skink52, 11 Dec 2026: sandbag_wall_128 "one end of the model a sandbag
overhangs on the top row ... it'll prevent floating sandbags all over the map"; sandbag_low "also has a overhanging bag").
All six walls come from one generator and share the fault at their -y end: a bag in the second row 4-5 u past the row under it, and on
the 128 walls a top-row bag 6-10 u past, so wherever a wall ends at a corner or a gap a bag hangs in the air. Pieces above the bottom
row that stick out more than 2.5 u past every row under them are removed, highest first, until none is left (taking one off can
uncover the one under it). LOD0: those connected pieces are dropped. Lower LODs (pieces merged by decimation): every triangle whose
vertices are mostly nearest to a dropped bag's LOD0 vertices is dropped. Hulls: pulled in to the new ends of the render mesh. The originals are kept in out/backup_models/<stamp>/ before anything is written (docs/reference/file-safety.md).

usage: python tools/fix_sandbags.py [model ...] [--dry]   (default: all six)      (edits the content addon's SMDs in place; FORCE-compile the vmdl after)
Level: "simulated" (piece analysis, smd_view render); not seen in CS2. AI-generated (Claude) for skink52.
"""
import os, sys, shutil, time
import numpy as np
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE)
MD = r'C:\source1\links\content_addons\mg_trenchwarfare\models\tw'
MODELS = ['sandbag_wall_128', 'sandbag_low', 'sandbag_low_128', 'sandbag_wall_a', 'sandbag_wall_b', 'sandbag_wall_c']   # one generator, one fault
STAMP = time.strftime('%Y%m%d_%H%M%S')


def read(p):
    L = open(p).read().split('\n'); i0 = L.index('triangles') + 1; rows = []; i = i0
    while i + 3 < len(L) and L[i] != 'end':
        rows.append([L[i], L[i + 1], L[i + 2], L[i + 3]]); i += 4
    P = np.array([[list(map(float, v.split()[1:4])) for v in r[1:]] for r in rows]) if rows else np.zeros((0, 3, 3))
    return L[:i0], rows, L[i:], P


def write(p, head, rows, tail):
    open(p, 'w', newline='\n').write('\n'.join(head + [x for r in rows for x in r] + tail))


def pieces(P):
    par = list(range(len(P)))
    def f(a):
        while par[a] != a: par[a] = par[par[a]]; a = par[a]
        return a
    seen = {}
    for t in range(len(P)):
        for p in P[t]:
            k = tuple(np.round(p, 2))
            if k in seen: par[f(t)] = f(seen[k])
            else: seen[k] = t
    comp = {}
    for t in range(len(P)): comp.setdefault(f(t), []).append(t)
    return list(comp.values())


def overhangs(P, keep, cs, limit=2.5):
    """pieces above the bottom row that stick out more than limit past every row under them, at either end"""
    box = {k: (P[cs[k]][:, :, 1].min(), P[cs[k]][:, :, 1].max(), P[cs[k]][:, :, 2].min(), P[cs[k]][:, :, 2].max()) for k in keep}
    bad = []
    for k, (y0, y1, z0, z1) in box.items():
        if z0 < 2: continue
        below = [b for b in box.values() if b[3] <= z0 + 1.5 and b[2] < z0 - 2]
        if not below: continue
        ov = max(min(b[0] for b in below) - y0, y1 - max(b[1] for b in below))
        if ov > limit: bad.append((ov, k))
    return sorted(bad, reverse=True)


def fix(name, dry):
    d = os.path.join(MD, name)
    head, rows, tail, P = read(os.path.join(d, name + '_lod0.smd'))
    cs = pieces(P); keep = set(range(len(cs))); gone = []
    while True:                                   # the highest worst first: taking a bag off can uncover the one under it
        bad = overhangs(P, keep, cs)
        if not bad: break
        k = max(bad, key=lambda b: (P[cs[b[1]]][:, :, 2].min(), b[0]))[1]
        q = P[cs[k]].reshape(-1, 3); gone.append(k); keep.discard(k)
        print('%s: end bag y %.1f..%.1f z %.1f..%.1f removed (%d tris)' % (name, q[:, 1].min(), q[:, 1].max(), q[:, 2].min(), q[:, 2].max(), len(cs[k])))
    if not gone: print('%s: no overhanging bag' % name); return 0
    drop = {t for k in gone for t in cs[k]}; kt = [t for t in range(len(P)) if t not in drop]
    y0m, y1m = P[kt][:, :, 1].min(), P[kt][:, :, 1].max()
    print('%s: render mesh y %.1f..%.1f (was %.1f..%.1f)' % (name, y0m, y1m, P[:, :, 1].min(), P[:, :, 1].max()))
    lab = np.zeros(len(P) * 3, bool); lab[[3 * t + j for t in drop for j in range(3)]] = True
    tree = cKDTree(P.reshape(-1, 3))
    out = {name + '_lod0.smd': (head, [rows[t] for t in kt], tail)}
    for lod in ('lod1', 'lod2d', 'lod3d', 'lod4d'):
        f = os.path.join(d, '%s_%s.smd' % (name, lod))
        if not os.path.exists(f): continue
        h, r, tl, Q = read(f)
        _, idx = tree.query(Q.reshape(-1, 3)); hit = lab[idx].reshape(-1, 3).sum(1) >= 2
        print('  %s: %d of %d tris dropped' % (lod, hit.sum(), len(Q))); out['%s_%s.smd' % (name, lod)] = (h, [r[t] for t in range(len(Q)) if not hit[t]], tl)
    for hf in sorted(f for f in os.listdir(d) if f.startswith(name + '_hull') and f.endswith('.smd')):
        h, r, tl, Q = read(os.path.join(d, hf)); n = 0
        for t in range(len(r)):
            for j in range(3):
                parts = r[t][j + 1].split(); y = float(parts[2])
                ny = min(max(y, y0m), y1m)
                if abs(ny - y) > 0.01: parts[2] = '%.4f' % ny; r[t][j + 1] = ' '.join(parts); n += 1
        print('  %s: %d vertices pulled in to y %.1f..%.1f' % (hf, n, y0m, y1m)); out[hf] = (h, r, tl)
    if dry: return 0
    bk = os.path.join(PROJ, 'out', 'backup_models', STAMP, name); os.makedirs(bk, exist_ok=True)
    for f in out: shutil.copy2(os.path.join(d, f), os.path.join(bk, f))
    for f, (h, r, tl) in out.items(): write(os.path.join(d, f), h, r, tl)
    print('  written %d files; originals in %s' % (len(out), bk)); return 0


def main():
    dry = '--dry' in sys.argv
    names = [a for a in sys.argv[1:] if not a.startswith('--')] or MODELS
    for n in names: fix(n, dry)
    if dry: print('dry run: nothing written')
    return 0


if __name__ == '__main__': sys.exit(main())
