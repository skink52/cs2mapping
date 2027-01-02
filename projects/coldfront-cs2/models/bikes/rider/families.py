"""families.py: what the riding poses must know of our soldiers' bodies. Writes <work>/families.json (not for the repo: it holds joints of CS2's skeleton).
Our uniforms are drawn on second joints (gm_*) that turn as CS2's joints do but have the lengths of their own body, so the hand one SEES is up to 2.5 u away from CS2's hand joint. The uniforms fall into a few
bodies ("families"): each gets its own set of riding poses, solved for the hand one sees.   python families.py        AI-generated (Claude) for skink52."""
import glob, json, os, sys
sys.dont_write_bytecode = True; R = 'C:/source1/cs2mapping'; sys.path[:0] = [R + '/create', R + '/create/playermodels']
import numpy as np
import dmx9, cs2view
from gmod2cs2 import mat_quat
WORK = os.environ.get('RIDER_WORK', 'F:/CS2Offload/coldfront_r2_20270101/rider'); STAGE = os.environ.get('RIDER_UNIFORMS', 'D:/work/warfare3/stage/own_addon') + '/models/player/gmod'
SHIP = 'D:/work/warfare3/uniforms/ship/addon/models/player/gmod'; FINGERS = ('index', 'middle', 'ring', 'pinky')
MAIN = dict(E='cf_east_rifle_1', W='cf_west_rifle_1', G='cf_west_gunner', A='cfearmour', N='cfwnbc')          # the uniform each family is measured on


def body(slug): return cs2view.body_path(STAGE[:-len('/models/player/gmod')], slug)
def left(slug):
    for s in (slug, 'cfwcommando'):
        p = '%s/%s/%s_shadow.json' % (SHIP, s, s)
        if os.path.exists(p): return json.load(open(p))['left_shares']


def sizes(slug, B, side):
    """from the mesh in its rest pose: how thick the palm is under the knuckles, how thick each finger, in u"""
    n = len([e for e in dmx9.DMX.load(body(slug)).elements if e.type == 'DmeMesh']); L = ('gmL_' if side == 'L' else 'gm_'); out = {}; J = lambda x: B['gm_%s_%s' % (x, side)][1]
    f = J('finger_middle_0') - J('hand'); f /= np.linalg.norm(f); k = J('finger_pinky_0') - J('finger_index_0'); k -= f * (k @ f); k /= np.linalg.norm(k); p = np.cross(f, k); p = -p if p @ (J('finger_thumb_2') - J('finger_middle_0')) < 0 else p
    acc = {}
    for q in range(n):
        dm, P, N, UV, ids, wt, jl, fs = cs2view.meshes(body(slug), STAGE[:-len('/models/player/gmod')], None, q); jl = [j.replace('gmL_', 'gm_') for j in jl]; w = np.zeros((len(P), len(jl)))
        for c in range(ids.shape[1]): np.add.at(w, (np.arange(len(P)), ids[:, c]), wt[:, c])
        w /= np.maximum(w.sum(1, keepdims=True), 1e-6); top = w.argmax(1)
        for i, j in enumerate(jl):
            if j.endswith('_' + side) and ('finger' in j or 'hand' in j): acc.setdefault(j, []).append(P[(top == i) & (w[:, i] > .55)])
    acc = {j: np.vstack(v) for j, v in acc.items() if sum(len(x) for x in v)}
    m = (J('finger_index_0') + J('finger_pinky_0')) / 2; H = np.vstack([v for j, v in acc.items() if 'meta' in j or '_0_' in j and 'thumb' not in j or j == 'gm_hand_' + side]); a = (H - m) @ f; c = np.abs((H - m) @ k) < 1.4
    near = H[(np.abs(a + .5) < .9) & c]; out['palm'] = float(np.percentile((near - m) @ p, 97)) if len(near) else .6; out['back'] = float(-np.percentile((near - m) @ p, 3)) if len(near) else .5
    def rad(j, j2):
        v = acc.get('gm_%s_%s' % (j, side))
        if v is None or len(v) < 4: return .36
        o = J(j); d = J(j2) - o if j2 else o - J(j[:-1] + '1'); d = d / np.linalg.norm(d); return float(np.percentile(np.linalg.norm((v - o) - np.outer((v - o) @ d, d), axis=1), 60))
    out['fr'] = {q: [rad('finger_%s_0' % q, 'finger_%s_1' % q), rad('finger_%s_1' % q, 'finger_%s_2' % q), rad('finger_%s_2' % q, None)] for q in FINGERS + ('thumb',)}
    def tip(q): v = acc.get('gm_finger_%s_2_%s' % (q, side)); o = J('finger_%s_2' % q); d = o - J('finger_%s_1' % q); d /= np.linalg.norm(d); return float(((v - o) @ d).max()) if v is not None and len(v) else .8
    out['tip'] = {q: tip(q) for q in FINGERS + ('thumb',)}; return out


def main():
    os.makedirs(WORK, exist_ok=True); F, of = {}, {}
    for k, slug in MAIN.items():
        B, par = cs2view._joints(dmx9.DMX.load(body(slug))); J = []
        for j in B:
            if j.startswith('gm_') and j != 'gm_wpn' and par[j] in B: Rp, tp = B[par[j]]; Rb, t = B[j]; J.append(dict(name=j, parent=par[j], p=[float(x) for x in Rp.T @ (t - tp)], q=[float(x) for x in mat_quat(Rb)], w=[float(x) for x in t]))
        F[k] = dict(slug=slug, joints=J, left=left(slug), size={s: sizes(slug, B, s) for s in 'LR'}); print(k, slug, json.dumps(F[k]['size']['R'])[:420], flush=True)
    ref = {k: {j['name']: np.array(j['p']) for j in F[k]['joints'] if 'finger' not in j['name'] and 'TWIST' not in j['name']} for k in F}
    for d in sorted(glob.glob(STAGE + '/cf*')):
        s = os.path.basename(d); B, par = cs2view._joints(dmx9.DMX.load(body(s))); v = {j: B[par[j]][0].T @ (B[j][1] - B[par[j]][1]) for j in B if j.startswith('gm_') and par[j] in B}
        e = {k: max(float(np.abs(v[j] - ref[k][j]).max()) for j in ref[k] if j in v) for k in ref}; b = min(e, key=e.get); of[s] = b; print('  %-16s %s  largest joint offset %.2f u' % (s, b, e[b]), '' if e[b] < .35 else '<-- does not fit well')
    json.dump(dict(families=F, of=of), open(WORK + '/families.json', 'w')); print(WORK + '/families.json')


if __name__ == '__main__': main()
