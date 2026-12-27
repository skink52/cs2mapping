"""Remove the overhanging end sandbags of the tw sandbag walls (skink52, 11 Dec 2026: sandbag_wall_128 "one end of the model a sandbag
overhangs on the top row ... it'll prevent floating sandbags all over the map"; sandbag_low "also has a overhanging bag").
All six walls come from one generator and share the fault at their -y end: a bag in the second row 4-5 u past the row under it, and on
the 128 walls a top-row bag 6-10 u past, so wherever a wall ends at a corner or a gap a bag hangs in the air. Pieces above the bottom
row that stick out more than 2.5 u past every row under them are removed, highest first, until none is left (taking one off can
uncover the one under it). LOD0: those connected pieces are dropped. Lower LODs (pieces merged by decimation): every triangle whose
vertices are mostly nearest to a dropped bag's LOD0 vertices is dropped. Hulls: pulled in to the new ends of the render mesh. The originals are kept in out/backup_models/<stamp>/ before anything is written (docs/reference/file-safety.md).

usage: python tools/fix_sandbags.py [model ...] [--dry]   (default: all six)      (edits the content addon's SMDs in place; FORCE-compile the vmdl after)
       python tools/fix_sandbags.py --props [--out out/props/addon]      (26 Dec 2026, what tools/check_props.py found in skink52's test: mended copies of finished models, nothing is baked again)
         tl_tools   spade and pick lean to the same side now, local +x like the rifles (they leaned 99 degrees apart, so no turn could put both on a wall)
         rk_sacks, rk_pack_*, rk_bed_gb   the sacks and the rolled blankets were inside out (p_room_men.sacks and .roll: the winding of surf): triangles and normals turned
         rk_*       beds, tables, benches, boxes, barrel, cases, stretcher get physics hulls (HULLS): they had none, and solid 6 does nothing without one. The briefing room's own are placed with solid 0 and stay open
         Writes the vmdls and SMDs and <out>/../deploy_files.txt; the same change belongs in the builders (p_trenchkit.tools, p_room_men.sacks and .roll, build_room.py), or the next rebuild takes it back
Level: "simulated" (piece analysis, smd_view render); not seen in CS2. AI-generated (Claude) for skink52.
"""
import os, re, sys, shutil, time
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


# ---------------------------------------------------------------- --props: mended copies of finished models
def slabs(top, legs, z0, z1): return [(*top[:2], z0, *top[2:], z1)] + [(*q[:2], 0, *q[2:], z0) for q in legs]
_BUNK = [(-40, -15, 12, 40, 15, 22), (-40, -15, 41, 40, 15, 52), (-40, -15, 0, -36, 15, 70), (36, -15, 0, 40, 15, 70)]; _CASE = [(-20.7, -11.2, 0, 20.7, 11.2, 14.6)]; _SMALL = [(-16.7, -9.6, 0, 16.7, 9.6, 13.1)]
INSIDE = ('rk_sacks', 'rk_pack_gb', 'rk_pack_gb_lie', 'rk_pack_de', 'rk_pack_de_lie', 'rk_bed_gb')
HULLS = {'rk_bunk_gb': _BUNK, 'rk_bunk_de': _BUNK, 'rk_table_m': slabs((-31, -14, 31, 14), [(-27, -13, -23, 13), (23, -13, 27, 13)], 26, 30), 'rk_table_s': slabs((-22, -13, 22, 13), [(-18, -13, -14, 13), (14, -13, 18, 13)], 25, 30),
         'rk_bench_m': slabs((-28.6, -5.4, 28.6, 5.4), [(-23, -5, -20, 5), (20, -5, 23, 5)], 14.5, 18), 'rk_box': [(-7.9, -7.9, 0, 7.9, 7.9, 17)], 'rk_barrel': ['round', 10.4, 0, 31], 'rk_stretcher': [(-46, -12, 0, 46, 12, 5.5)],
         **{'rk_case_%s%s' % (g, v): _CASE for g in ('gb', 'de') for v in ('', '_b')}, **{'rk_case_%s_s' % g: _SMALL for g in ('gb', 'de')}}


def rots():
    """(old place, old turn, new place, new turn) of the spade and the pick in Hammer's model space"""
    import geo
    return ((np.array([-5., 0, 0]), geo.euler(0, 0, -14), np.array([0., -6, 0]), geo.euler(0, 13, 0)), (np.array([6., -1, 0]), geo.euler(80, 0, -12), np.array([1.6, 8, 0]), geo.euler(0, 12, 0) @ geo.euler(90)))


def rewrite(rows, Q, N, flip=None):
    """SMD rows with new places and normals (Hammer's model space, look_lib.unhammer) and, where flip says so, the other winding"""
    out = []
    for t, r in enumerate(rows):
        v = []
        for j in range(3): c = r[j + 1].split(); q, n = Q[t, j], N[t, j]; v.append(' '.join([c[0]] + ['%.4f' % x for x in (q[1], -q[0], q[2], n[1], -n[0], n[2])] + c[7:]))
        out.append([r[0]] + ([v[0], v[2], v[1]] if flip is not None and flip[t] else v))
    return out


def smds(rel):
    """[(served path, head, rows, tail, P, N)] of every level of detail of a model, in Hammer's model space"""
    import look_lib as L
    t = open(L.find(rel), encoding='utf-8').read(); o = []
    for f in re.findall(r'_class = "RenderMeshFile".*?filename = "([^"]+)"', t, re.S):
        h, r, tl, _ = read(L.find(f)); V = np.array([[x.split()[1:7] for x in q[1:]] for q in r], float); o.append((f, h, r, tl, np.stack([-V[..., 1], V[..., 0], V[..., 2]], -1), np.stack([-V[..., 4], V[..., 3], V[..., 5]], -1)))
    return t, o


def props(out):
    import add_hulls, look_lib as L, modelio; done = []
    def put(rel, how):
        p = os.path.join(out, *rel.split('/')); os.makedirs(os.path.dirname(p), exist_ok=True); how(p); done.append(rel)
    text = lambda t: (lambda p: open(p, 'w', encoding='utf-8', newline='\n').write(t))
    # ---- spade and pick
    RT = rots(); base = None; t, lods = smds('models/tw/tl_tools/tl_tools.vmdl')
    for f, h, r, tl, P, N in lods:
        if base is None:
            ends = P[(P[..., 2] > 40).any(1)].reshape(-1, 3)[:, 1].max(); assert ends > 9, 'tl_tools is mended already'
            lab = np.zeros(len(P), int)
            (o0, R0), (o1, R1) = RT[0][:2], RT[1][:2]
            for c in pieces(P): q = P[c].reshape(-1, 3); u, v = (q - o0) @ R0, (q - o1) @ R1; lab[c] = int(np.hypot(*v[:, :2].T).max() < np.hypot(*u[:, :2].T).max() or (np.abs(v[:, 1]).max() < 2.5 and v[:, 2].min() > 30))      # the pick: along its helve, or part of its head
            base = (cKDTree(P.reshape(-1, 3)), np.repeat(lab, 3)); w = lab
        else: w = (base[1][base[0].query(P.reshape(-1, 3))[1]].reshape(-1, 3).sum(1) >= 2).astype(int)
        Q, M = P.copy(), N.copy()
        for k, (o0, R0, o1, R1) in enumerate(RT): A = R1 @ R0.T; Q[w == k] = (P[w == k] - o0) @ A.T + o1; M[w == k] = N[w == k] @ A.T
        put(f, lambda p, a=(h, rewrite(r, Q, M), tl): write(p, *a)); print('tl_tools %s: %d + %d triangles, box %s %s' % (f.split('_')[-1], (w == 0).sum(), (w == 1).sum(), Q.reshape(-1, 3).min(0).round(1).tolist(), Q.reshape(-1, 3).max(0).round(1).tolist()))
    put('models/tw/tl_tools/tl_tools.vmdl', text(t)); put('models/tw/tl_tools/tl_tools_dyn.vmdl', text(open(L.find('models/tw/tl_tools/tl_tools_dyn.vmdl'), encoding='utf-8').read()))
    # ---- pieces that are inside out
    for n in INSIDE:
        t, lods = smds('models/tw/%s/%s.vmdl' % (n, n))
        for f, h, r, tl, P, N in lods:
            flip = np.zeros(len(P), bool)
            for c in pieces(P):
                q = P[c]; d_ = q - q.reshape(-1, 3).mean(0); v = np.einsum('ij,ij->', d_[:, 0], np.cross(d_[:, 1], d_[:, 2])) / 6; size = np.ptp(q.reshape(-1, 3), axis=0)
                flip[c] = v < -.12 * max(size.prod(), 1e-6)                                      # a shell round its own middle, a good part of its box, with the faces inward
            N = np.where(flip[:, None, None], -N, N); put(f, lambda p, a=(h, rewrite(r, P, N, flip), tl): write(p, *a)); print('%s %s: %d of %d triangles turned' % (n, f.split('_')[-1], flip.sum(), len(P)))
        put('models/tw/%s/%s.vmdl' % (n, n), text(t))
    # ---- hulls
    for n, H in HULLS.items():
        rel = 'models/tw/%s/%s.vmdl' % (n, n); t = open(L.find(rel), encoding='utf-8').read(); assert 'PhysicsShapeList' not in t, '%s has a hull already' % n
        pts = [np.array([[H[1] * np.cos(a), H[1] * np.sin(a), z] for a in np.arange(12) * np.pi / 6 for z in H[2:]])] if H[0] == 'round' else [modelio.box_pts(*b) for b in H]; b = ''
        one = (add_hulls.BLOCK % dict(n=n, surf='wood')).split('\t\t\t\t\t{\n', 1); body = '\t\t\t\t\t{\n' + one[1].split('\t\t\t\t]\n\t\t\t},', 1)[0]
        for k, v in enumerate(pts): x = 'models/tw/%s/%s_hull%d.smd' % (n, n, k); put(x, lambda p, v=v: modelio.write_hull_smd(p, [v])); b += body.replace('%s_hull0' % n, '%s_hull%d' % (n, k)).replace('models/tw/%s/%s_lod0.smd' % (n, n), x)
        i = t.index('\t\t\t{\n\t\t\t\t_class = "RenderMeshList"'); t = t[:i] + one[0] + b + '\t\t\t\t]\n\t\t\t},\n' + t[i:]
        put(rel, text(t)); print('%s: %d hulls' % (n, len(pts)))
    lst = os.path.join(out, '..', 'deploy_files.txt'); root = os.path.relpath(out, PROJ).replace(os.sep, '/')
    open(lst, 'w', encoding='utf-8', newline='\n').write('# 26 Dec 2026: mended props (tools/fix_sandbags.py --props); compile the vmdls\n' + '\n'.join('%s <- %s/%s' % (r, root, r) for r in done) + '\n'); print('%d files in %s, list %s' % (len(done), root, os.path.relpath(lst, PROJ))); return 0


def main():
    dry = '--dry' in sys.argv
    if '--props' in sys.argv: sys.path.insert(0, HERE); return props(os.path.abspath(sys.argv[sys.argv.index('--out') + 1]) if '--out' in sys.argv else os.path.join(PROJ, 'out', 'props', 'addon'))
    names = [a for a in sys.argv[1:] if not a.startswith('--')] or MODELS
    for n in names: fix(n, dry)
    if dry: print('dry run: nothing written')
    return 0


if __name__ == '__main__': sys.exit(main())
