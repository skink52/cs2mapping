"""The bushes' far steps (lod_foliage.SOLO) held against create/lod_gate.py: leaves of a step that cover more, or less, than LOD0 does by that tool's
picture are scaled about their own middles until the step passes, and the switch moves out where that is not enough.

usage: python lod_bushtrim.py <addon with models/mv/foliage_lod> <foliage_lods.json> [names...]   (--gate <folder of lod_gate.py>, --src <decompiled materials>)
Run after lod_foliage.py on the dogwoods. It rewrites <name>_folN_lod3d.dmx (positions only), the switch_thresholds in the vmdl and the report.
AI-generated (Claude) for skink52, 24 Dec 2026. Judged in pictures, not seen in CS2."""
import json, os, re, sys
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import lod_foliage as LF, lod_banyan as LB, fol_view as FV
GRID = (70., 85., 105., 130., 155., 185., 220., 260., 310.)


def main(a):
    def opt(k, d):
        if k in a: i = a.index(k); v = a[i + 1]; del a[i:i + 2]; return v
        return d
    sys.path.append(opt('--gate', 'C:/source1/cs2mapping/create')); src = opt('--src', os.path.join(LB.OUT, 'foliage_src')); import lod_gate as LG
    addon, rp = a[:2]; rep = json.load(open(rp))
    for n in a[2:] or [x for x in LF.SOLO if x in rep]:
        d = os.path.join(addon, LF.PREFIX, n); vp = os.path.join(d, n + '.vmdl'); vm = open(vp, encoding='utf-8').read(); fl = LF.files(vm); me = []
        for t, m in LF.chain(vm): f = os.path.join(addon, fl[m]); D, vd, V, S = LB.read_mesh(f); me.append([t, m, f, D, vd, V, S])
        names = sorted({s['mat'] for x in me for s in x[6]}); mats = []; leafy = {}
        for m in names:
            r = os.path.join(src, '_mat')
            if not os.path.exists(os.path.join(r, m)): LF.cli(m + '_c', r + '/')
            ms, ref = FV.material(os.path.join(r, m), [r], m); mats.append(LG.Material([np.asarray(x, 'f4') for x in ms], ref, bool(ref))); leafy[m] = ref is not None
        mi = {m: i for i, m in enumerate(names)}
        def rows(V, S, P=None):
            P = V['position$0'] if P is None else P; X = [np.concatenate([P[s['F']][:, :, :3], V['normal$0'][s['F']][:, :, :3], V['texcoord$0'][s['F']][:, :, :2]], 2) for s in S]; return np.concatenate(X), np.concatenate([np.full(len(s['F']), mi[s['mat']]) for s in S])
        def scaled(V, S, k):
            P = V['position$0'].copy(); F = np.concatenate([s['F'] for s in S if leafy[s['mat']]]); w = np.unique(np.round(P[:, :3], 3), axis=0, return_inverse=True)[1].ravel(); q = w[F]
            c = connected_components(coo_matrix((np.ones(2 * len(q)), (np.r_[q[:, 0], q[:, 1]], np.r_[q[:, 1], q[:, 2]])), shape=(w.max() + 1,) * 2), directed=False)[1][w]; u = np.unique(F); sm = np.zeros((c.max() + 1, 3)); cn = np.zeros(c.max() + 1)
            np.add.at(sm, c[u], P[u, :3]); np.add.at(cn, c[u], 1); mid = sm / np.maximum(cn, 1)[:, None]; P[u, :3] = mid[c[u]] + k * (P[u, :3] - mid[c[u]]); return P
        G = LG.Gate(mats, rows(me[0][5], me[0][6])); before = G.first; last = 0.0; new = {}
        for i, x in enumerate(me[1:], 1):
            t0 = max(x[0], last * 1.25); best = None
            for t in [t0] + [g for g in GRID if g > t0 * 1.05]:
                k = 1.0; P = x[5]['position$0']
                for _ in range(4):                                     # the covered area as LOD0's, about 0.5 % over (thin leaves are missed first)
                    c = G.cover_mean(rows(x[5], x[6], P), G.distance(t)) - .5
                    if abs(c) < .4: break
                    k *= (1 + c / 100) ** -.75; P = scaled(x[5], x[6], k)
                v = G.judge(before, rows(x[5], x[6], P), t)
                if best is None or v['score'] < best[0]: best = (v['score'], t, k, P, v)
                if v['ok']: break
            s, t, k, P, v = best; print('%-26s step %d (%d): switch %g, leaves x %.3f, %s' % (n, i, sum(len(q['F']) for q in x[6]), t, k, LG.tell(v)), flush=True)
            if s > 1.25: print('   left out'); new[x[1]] = None; continue
            x[5]['position$0'] = P; LB.write_mesh(x[3], x[4], x[5], x[6], x[2]); before = rows(x[5], x[6]); last = t; new[x[1]] = round(t, 1)
        gone = [m for m, t in new.items() if t is None]
        for m in gone: vm = re.sub(r'\t+\{\n\t+_class = "(?:LODGroup"\n\t+mesh_references =\n\t+\[\n\t+\{\n\t+mesh_name = "%s"(?:.*\n)*?\t+switch_threshold = [\d.]+|RenderMeshFile"\n\t+name = "%s"\n\t+filename = "[^"]+"\n\t+import_scale = 1\.0)\n\t+\},\n' % (m, m), '', vm)
        vm = LF.retime(vm, {m: t for m, t in new.items() if t}); open(vp, 'w', newline='\n', encoding='utf-8').write(vm)
        r = rep[n]; r['new'] = [[new.get(q[2], q[0]), q[1], q[2]] for q in r['new'] if q[2] not in gone]; r['files'] = [f for f in r.get('files', []) if not any(m + '.' in f for m in gone)]; r.pop('built', None); r['trimmed'] = 'lod_bushtrim.py'
        for m in gone: os.remove(os.path.join(addon, fl[m]))
        json.dump(rep, open(rp + '.tmp', 'w'), indent=1); os.replace(rp + '.tmp', rp); print('%-26s %s' % (n, ' '.join('%d@%g' % (q[1], q[0]) for q in r['new'])), flush=True)
    return 0


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
