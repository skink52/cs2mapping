"""parts.py: the other way to move a driver's arms: his uniform cut into a body without arms, upper arms, forearms and hands closed round the grips, each a prop of its own that the script moves (arms.mjs).
  python parts.py            -> <work>/addon/models/coldfront/rider/cf_rider_<w|e>_<part>.vmdl and rider_parts.json (pivots, lengths, axes); --look: contact sheets of 9 steer angles beside the posed uniform
The cut goes through the zone where the skin follows both bones; both sides keep that zone, so the parts overlap.       AI-generated (Claude) for skink52."""
import json, os, subprocess, sys
sys.dont_write_bytecode = True; H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [H]
import numpy as np
import look as L, families, cs2view, dmx9, shots
sys.path.insert(0, 'C:/source1/cs2mapping/create'); import modelio
WORK = families.WORK; OUT = WORK + '/addon'; DIR = 'models/coldfront/rider'; WHO = dict(w='W', e='E'); GROUPS = ('body', 'uarm_l', 'farm_l', 'hand_l', 'uarm_r', 'farm_r', 'hand_r'); PM = json.load(open(H + '/../parts.json'))['models']
unit = lambda v: v / np.linalg.norm(v)
def group(j):
    s = '_l' if j.endswith('_L') or '_L_' in j else '_r'
    return 'uarm' + s if 'arm_upper' in j else 'farm' + s if 'arm_lower' in j else 'hand' + s if 'hand' in j or 'finger' in j else 'body'


def cut(slug, P):
    """{part: [(V, N, UV, F, material name)]} in the bike's space"""
    f = cs2view.body_path(L.ROOT, slug); dm = dmx9.DMX.load(f); n = len([e for e in dm.elements if e.type == 'DmeMesh']); cs2view._G['left'] = families.left(slug); names = [[s.attrs['material'][1].attrs['mtlName'][1] for s in e.attrs['faceSets'][1]] for e in dm.elements if e.type == 'DmeMesh']; out = {g: [] for g in GROUPS}
    for i in range(n):
        p = cs2view.meshes(f, L.ROOT, None, i); Q, N, UV, fs = cs2view.posed(p, P); ids, wt, jl = p[4], p[5], p[6]; w = np.zeros((len(Q), len(GROUPS))); g = np.array([GROUPS.index(group(j)) for j in jl])
        for c in range(ids.shape[1]): np.add.at(w, (np.arange(len(Q)), g[ids[:, c]]), wt[:, c])
        w /= np.maximum(w.sum(1, keepdims=True), 1e-6)
        for k, (F, _) in enumerate(fs):
            F = np.asarray(F).reshape(-1, 3)
            if not len(F): continue
            for q, part in enumerate(GROUPS):
                m = w[F, q]; keep = (m.max(1) > .5) | (m.min(1) > .04)      # what is mostly his, and the zone both share
                if keep.any(): out[part].append((Q, N, UV, F[keep], names[i][k]))
    return out


def joints(slug, P):
    B, par = cs2view._joints(dmx9.DMX.load(cs2view.body_path(L.ROOT, slug))); cs2view._G['left'] = families.left(slug); S = cs2view.skin_transforms(B, par, P); at = lambda j: S[j][0] @ B[j][1] + S[j][1]
    return {s: dict(shoulder=at('gm_arm_upper_' + s), elbow=at(('gmL_' if s == 'L' else 'gm_') + 'arm_lower_' + s), wrist=at(('gmL_' if s == 'L' else 'gm_') + 'hand_' + s)) for s in 'LR'}


def frames(b, J):
    M = PM['cf_bike_' + b]; out = dict(body=(np.eye(3), np.zeros(3))); R = dict(pivot=M['steer_pivot'], axis=M['steer_axis']['dir'])
    for s in 'LR':
        q = J[s]; sh, el, wr = q['shoulder'], q['elbow'], q['wrist']; d = unit(wr - sh); pole = el - sh; pole = unit(pole - d * (pole @ d)); y = np.cross(pole, d); y = unit(y); k = '_' + s.lower(); y0 = 1 if s == 'L' else -1
        for n, a, c in (('uarm', sh, el), ('farm', el, wr)): f = unit(c - a); out[n + k] = (np.stack([f, y, np.cross(f, y)], 1), a)
        g = np.array([M['grip_l'][0] + .27 - .62 * 3.3 / 6.83, y0 * (11.5 + 6.8 * 3.3 / 6.83), M['grip_l'][2]]); out['hand' + k] = (np.eye(3), g)
        R[s] = dict(shoulder=sh.round(3).tolist(), wrist=wr.round(3).tolist(), grip=g.round(3).tolist(), pole=(sh + d * ((el - sh) @ d) + pole * 24).round(2).tolist(), a=round(float(np.linalg.norm(el - sh)), 3), b=round(float(np.linalg.norm(wr - el)), 3))
    return out, R


def write(name, chunks, X):
    from types import SimpleNamespace as NS
    R, t = X; mats = []; txt = ['version 1', 'nodes', '0 "root" -1', 'end', 'skeleton', 'time 0', '0 0 0 0 0 0 0', 'end', 'triangles']; f = '0 %.4f %.4f %.4f %.4f %.4f %.4f %.5f %.5f'
    for V, N, UV, F, m in chunks:
        v, n = (V - t) @ R, N @ R; m = m.replace('\\', '/'); s = os.path.basename(m)[:-5]; mats.append((s + '.vmat', m))
        for q in F:
            txt.append(s)
            for i in q: txt.append(f % (v[i, 1], -v[i, 0], v[i, 2], n[i, 1], -n[i, 0], n[i, 2], UV[i, 0], 1 - UV[i, 1]))
    os.makedirs(OUT + '/' + DIR, exist_ok=True); open('%s/%s/%s.smd' % (OUT, DIR, name), 'w', newline='\n').write('\n'.join(txt + ['end']) + '\n')
    open('%s/%s/%s.vmdl' % (OUT, DIR, name), 'w', newline='\n').write(modelio.vmdl_text(name, DIR, [name], sorted(set(mats)), [], archetype='', entity='prop_dynamic', single_lod=True)); return sum(len(c[3]) for c in chunks)


def build():
    out = {}
    for b, fam in WHO.items():
        slug = families.MAIN[fam]; J = json.load(open('%s/poses_%s_%s.json' % (WORK, fam, b))); P = L.pose(J['s0']); C = cut(slug, P); X, R = frames(b, joints(slug, P)); R['models'] = {}; R['triangles'] = {}
        for g in GROUPS: n = 'cf_rider_%s_%s' % (b, g); R['triangles'][g] = write(n, C[g], X[g]); R['models'][g] = '%s/%s.vmdl' % (DIR, n)
        Q = cut(slug, L.pose(J['p0'])); R['triangles']['pass'] = write('cf_rider_%s_pass' % b, sum(Q.values(), []), (np.eye(3), np.zeros(3))); R['models']['pass'] = '%s/cf_rider_%s_pass.vmdl' % (DIR, b); out[b] = R
    json.dump(out, open(WORK + '/rider_parts.json', 'w'), indent=1); print(json.dumps(out, indent=None)); return out


def items(b, steer, R, C, X):
    """the parts as arms.mjs sets them"""
    A = json.loads(subprocess.run(['node', '--input-type=module', '-e', 'import {driverArms} from "file:///%s/arms.mjs"; console.log(JSON.stringify(driverArms(%s, %g)))' % (H.replace('\\', '/'), json.dumps(R), steer)], capture_output=True, text=True, check=True).stdout); T = {'body': (np.eye(3), np.zeros(3))}
    for s in 'LR':
        for n in ('uarm', 'farm', 'hand'): q = A[s][n]; T[n + '_' + s.lower()] = (np.stack([q['B'][k] for k in 'flu'], 1), np.array(q['p']))
    return T, {s: A[s]['gap'] for s in 'LR'}


if __name__ == '__main__': build()
