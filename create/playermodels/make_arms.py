"""First-person arms for a converted player model, cut from its own body mesh (so you see its own sleeves and hands).

    python make_arms.py <content addon dir> --models a,b [--upper 7] [--dry-run] [--undo]

<content addon dir>: <CS2>/content/csgo_addons/<addon>, holding models/player/gmod/<id>/<id>.vmdl and <id>_body.dmx (the source).
Without this every converted model shows the same stock gloves in first person (models/player/gmod/shared). This writes, next to
the body,
    <id>_fp_hands.dmx    hands and fingers (the game hides these when the player wears gloves)
    <id>_fp_sleeves.dmx  forearm, and the upper arm up to --upper units above the elbow
and points the .vmdl's firstperson_default_gloves_arms / firstperson_sleeves at them. The original .vmdl is kept as <id>.vmdl.bak;
--undo puts it back. Both meshes keep the body's skeleton, bind pose, materials and weights: nothing is re-posed.
Then compile the .vmdl (README.md). Needs numpy, and dmx9.py (here or projects/trenchwarfare-cs2/tools).
"""
import argparse, copy, os, re, shutil, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', '..', 'projects', 'trenchwarfare-cs2', 'tools')]
import dmx9
from dmx9 import Element

MODELS = 'models/player/gmod'
# fp_scale.txt: "<slug> <factor>" a model's first-person hands scaled about the wrist (claws, giant hands)
_fs = os.path.join(HERE, 'fp_scale.txt')
FP_SCALE = {l.split('#')[0].split()[0]: [float(x) for x in l.split('#')[0].split()[1:3]] for l in (open(_fs, encoding='utf-8') if os.path.exists(_fs) else []) if l.split('#')[0].strip()}
ARRAYS = ('position$0', 'normal$0', 'texcoord$0', 'tangent$0')


def quat_mat(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def joint_positions(dm):
    W = {}

    def walk(j, R, t):
        tr = j['transform']
        R2, t2 = R @ quat_mat(tr['orientation']), R @ np.array(tr['position']) + t
        W[j.name] = t2
        for c in j['children'] or []:
            if c.type == 'DmeJoint': walk(c, R2, t2)

    for c in dm.root['skeleton']['children']:
        if c.type == 'DmeJoint': walk(c, np.eye(3), np.zeros(3))
    return W


def is_hand(n): return n.startswith(('hand_', 'finger_'))


def is_arm(n): return is_hand(n) or n.startswith(('arm_lower', 'arm_upper'))


def load(body):
    dm = dmx9.DMX.load(body)
    mesh = next(e for e in dm.elements if e.type == 'DmeMesh')
    vd = mesh['currentState']
    jc, n = vd['jointCount'], len(vd['position$0'])
    jl = [j.name for j in dm.root['skeleton']['jointList']]
    ids = np.array(vd['blendindices$0']).reshape(n, jc)
    w = np.array(vd['blendweights$0']).reshape(n, jc)
    # shadow-mode bodies (gmod2cs2 mode "shadow") are skinned to gm_<joint>: first person runs on CS2's own joint names
    base = lambda j: j[4:] if j.startswith('gmL_') else j[3:] if j.startswith('gm_') else None     # gmL_: the left arm's leaves
    to_cs = np.array([jl.index(base(j)) if base(j) in jl else i for i, j in enumerate(jl)])
    ids = to_cs[ids]
    return dm, mesh, vd, jc, jl, ids, w


def shadow_to_own(dm):
    """shadow-mode body: each CS2 joint moves onto its gm_ twin (same turn, the model's own position), so the weights moved to CS2's
    names (load()) keep the mesh where it is"""
    W = {}

    def walk(j, R, t):
        tr = j['transform']
        W[j.name] = (R @ quat_mat(tr['orientation']), R @ np.array(tr['position']) + t)
        for c in j['children'] or []:
            if c.type == 'DmeJoint': walk(c, *W[j.name])
    for c in dm.root['skeleton']['children']:
        if c.type == 'DmeJoint': walk(c, np.eye(3), np.zeros(3))
    if not any(k.startswith('gm_') for k in W): return
    new = {k: (W['gm_' + k][1] if 'gm_' + k in W else W[k][1]) for k in W}

    def fix(j, parent):
        if parent is not None and j.name in new:          # gm_ joints too: they keep their world place under a moved parent
            Rp = W[parent][0]
            pos = Rp.T @ (new[j.name] - new[parent])
            old = j['transform']['position']
            try: j['transform']['position'] = type(old)(tuple(map(float, pos)))
            except Exception: j['transform']['position'] = tuple(map(float, pos))
        for c in j['children'] or []:
            if c.type == 'DmeJoint': fix(c, j.name)
    for c in dm.root['skeleton']['children']:
        if c.type == 'DmeJoint': fix(c, None)


def cut(body, out, name, hands, upper):
    """writes the arm faces (the hand ones, or the rest) as a DMX on the body's own skeleton; returns (faces, vertices)"""
    dm, mesh, vd, jc, jl, ids, w = load(body)
    shadow_to_own(dm)
    W = joint_positions(dm)
    P = np.array(vd['position$0'])
    arm_j = np.array([is_arm(j) for j in jl], float)
    hand_j = np.array([is_hand(j) for j in jl], float)
    arm, hand = (arm_j[ids] * w).sum(1), (hand_j[ids] * w).sum(1)
    ks = FP_SCALE.get(os.path.basename(body)[:-len('_body.dmx')])
    if ks:                             # fp_scale.txt: hands shrunk about the wrist (William's claws), the forearm about the elbow (Fleshpound)
        for k, at, part in ((ks[0], 'hand_', hand), (ks[1] if len(ks) > 1 else 1.0, 'arm_lower_', arm - hand)):
            wr = {s: W.get('gm_' + at + s, W.get(at + s)) for s in 'LR'}
            if k == 1.0 or any(v is None for v in wr.values()): continue
            side = np.where(P[:, 1] * wr['L'][1] > 0, 0, 1)
            C = np.array([wr['L'], wr['R']])[side]
            if at == 'arm_lower_':      # the hands ride the shrunk forearm: they move with its wrist
                part = np.clip(part, 0, 1) + hand
            P = P + (np.clip(part, 0, 1) * (k - 1))[:, None] * (P - C)
        vd['position$0'] = [tuple(map(float, x)) for x in P]
    for s in 'LR':                     # the upper arm is cut this far above the elbow: past it the shoulder would fill the view
        e, sh = W.get('gm_arm_lower_' + s, W.get('arm_lower_' + s)), W.get('gm_arm_upper_' + s, W.get('arm_upper_' + s))   # shadow: the mesh's own joints
        if e is None or sh is None: raise SystemExit('%s: no arm_lower_%s / arm_upper_%s joint' % (body, s, s))
        ax = (sh - e) / np.linalg.norm(sh - e)
        arm[(P[:, 1] * e[1] > 0) & ((P - e) @ ax > upper)] = 0
    pi = np.array(vd['position$0Indices'])
    sets, used = [], np.zeros(len(P), bool)
    for fs in mesh['faceSets']:
        faces, cur = [], []
        for i in fs['faces']:
            if i < 0:
                faces += [(cur[0], cur[k], cur[k + 1]) for k in range(1, len(cur) - 1)]
                cur = []
            else:
                cur.append(i)
        faces = pi[np.array(faces, int).reshape(-1, 3)]
        is_h = hand[faces].mean(1) > 0.5        # by face, so every arm face lands in exactly one of the two meshes
        faces = faces[(arm[faces] > 0.5).all(1) & (is_h == hands)]
        if len(faces):
            sets.append((fs, faces))
            used[faces.ravel()] = True
    if not sets: return 0, 0
    new, sel = np.cumsum(used) - 1, np.where(used)[0]
    for a in ARRAYS:
        idx = np.array(vd[a + 'Indices'])        # the writer uses one DMX vertex per index: map through it anyway
        src = vd[a]
        at = np.empty(len(P), int); at[pi] = idx
        vd[a] = [src[at[i]] for i in sel]
        vd[a + 'Indices'] = list(range(len(sel)))
    vd['blendweights$0'] = [float(x) for x in w[sel].ravel()]
    vd['blendindices$0'] = [int(x) for x in ids[sel].ravel()]
    out_sets = []
    for fs, faces in sets:
        e = Element('DmeFaceSet', 'faceSet')
        for k, (t, v) in fs.attrs.items(): e.attrs[k] = [t, copy.copy(v)]
        fl = []
        for f in new[faces].tolist(): fl += f + [-1]
        e['faces'] = fl
        out_sets.append(e)
    mesh['faceSets'] = out_sets
    mesh.name = name
    for e in dm.elements:
        if e.type == 'DmeDag' and e.get('shape') is mesh: e.name = name
    dm.save(out)
    return sum(len(f) for _, f in sets), len(sel)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('addon')
    ap.add_argument('--models', required=True)
    ap.add_argument('--upper', type=float, default=7.0)
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--undo', action='store_true')
    a = ap.parse_args()
    fails = 0
    for slug in [x for x in a.models.split(',') if x]:
        if not re.fullmatch(r'[A-Za-z0-9_-]+', slug): sys.exit('bad id ' + slug)
        d = os.path.join(a.addon, *MODELS.split('/'), slug)
        vm, body = os.path.join(d, slug + '.vmdl'), os.path.join(d, slug + '_body.dmx')
        if a.undo:
            done = os.path.exists(vm + '.bak')
            if done: shutil.copy(vm + '.bak', vm)
            print(slug + (': .vmdl restored, compile it again' if done else ': nothing to undo'))
            continue
        if not (os.path.exists(vm) and os.path.exists(body)):
            print('%s: FAILED, no source (.vmdl and _body.dmx) in %s' % (slug, d)); fails += 1; continue
        files = {h: os.path.join(d, slug + ('_fp_hands.dmx' if h else '_fp_sleeves.dmx')) for h in (True, False)}
        n = {h: cut(body, p + '.tmp', os.path.basename(p)[:-4], h, a.upper)[0] for h, p in files.items()}
        msg = '%s: hands %d faces, sleeves %d faces' % (slug, n[True], n[False])
        bad = not n[True] or not n[False]
        if bad or a.dry_run:
            for p in files.values():
                if os.path.exists(p + '.tmp'): os.remove(p + '.tmp')
            print(msg + ('  FAILED: no %s in its mesh (left on the stock arms)' % ('hands' if not n[True] else 'forearm') if bad else '  (dry run)'))
            fails += bad
            continue
        for p in files.values(): os.replace(p + '.tmp', p)
        with open(vm, encoding='utf-8') as f: txt = f.read()
        if not os.path.exists(vm + '.bak'): shutil.copy(vm, vm + '.bak')
        for mesh, p in (('firstperson_default_gloves_arms', files[True]), ('firstperson_sleeves', files[False])):
            txt, k = re.subn(r'(name = "%s"\s*\n\s*filename = ")[^"]+(")' % mesh,
                             r'\g<1>%s/%s/%s\g<2>' % (MODELS, slug, os.path.basename(p)), txt)
            if k != 1: sys.exit('%s: %d meshes named %s in the .vmdl (nothing changed in it)' % (slug, k, mesh))
        with open(vm, 'w', encoding='utf-8', newline='\n') as f: f.write(txt)
        print(msg + '  written')
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
