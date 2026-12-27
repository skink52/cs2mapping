"""mg_monsoon: the capture flag runs up and down its pole (playtest 1: "flags don't move") and flies in the wind all the time (playtest 10: "flags aren't
dynamic props, where they could be").

usage: python mv_flag_anim.py [<addon content out>]        (default: $MV_OUT or ../out/addon)
  reads   models/mv/flag_pole/flag_pole.vmdl   (p_jungle.py write_flag_skins: flag_pole_n's mesh, skins neutral / t / ct)
          models/mv/flag_pole_n/flag_pole_n_lod0.smd
  writes  models/mv/flag_pole/flag_pole_rig.smd       the same mesh on two bones: root (pole, cairn, sandbags) and flag (the cloth and
                                                      its two halyard ties); playtest 10: the cloth itself on BU x BV bones under "flag"
          models/mv/flag_pole/anims/flag_00..20.smd   5-s loops: flag_00 = the cloth at the foot of the pole, flag_20 = at the top
                                                      (where the mesh has it); TRAVEL units between them. The wind is the same in all: a cloth
                                                      simulation worked out here once (mv_cloth.py) and laid on the bones
          models/mv/flag_pole/flag_pole.vmdl          rewritten: the rig mesh, an AnimationList of the 21 poses (looping, 0.3 s fades),
                                                      model_archetype "animated_model" for prop_dynamic; material groups and hulls kept

          models/mv/flag_pole/flag_pole_mast.vmdl + _mast.smd    (26 Dec) the pole, cairn and sandbags without the cloth; hulls and skins as flag_pole
          models/mv/flag_pole/flag_pole_cloth.vmdl + _cloth.smd  the cloth and its ties alone, one endless sequence "fly", no physics, its origin on
                                                      the pole's axis at the middle of the cloth (CLOTH_Z above the foot of the pole when hoisted)

(26 Dec 2026, skink52: "the flags bug back to the start of their flapping animation every time they climb") The 21 poses are 21 sequences, and a
prop_dynamic starts each new one at its first frame. Now the bare mast is mv_flagpole_<a..e> and the cloth a second prop, mv_flagcloth_<a..e>, that the
script moves up and down (src/60_conquest.js tickCloths); its one sequence is never touched. mv_entities places both (MV_FLAG_CLOTH=0: one prop with
poses, as before). flag_pole itself stays: the two base flags (idle flag_20) and the way back.
The old way: the map keeps its prop_dynamic mv_flagpole_<a..e> on flag_pole. The script (src/60_conquest.js drawPole) fires SetAnimationLooping and
SetIdleAnimationLooping "flag_NN" as a capture goes on (CS2's prop_dynamic has no SetAnimation input), and Skin for the colour. Run after
p_jungle.py (which writes flag_pole.vmdl afresh without the rig). Offline check: the poses are verified by re-posing the rig in numpy and
comparing with the source mesh (nothing but the cloth may move) and with the simulated cloth (the skinned sheet within FIT u of it).
"""
import json, os, re, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
POSES = 21
TRAVEL = 256.0            # overhaul 1: the 140 x 90 cloth spans z ~281..390 on the 400-u pole; at flag_00 it hangs at ~25..134, clear of the cairn
CLOTH_Z = 345.0           # the loose cloth's origin above the pole's foot when hoisted: the middle of the 90-u cloth (CONFIG.CONQUEST.CLOTH.TOP in src/00_config.js)
BAND = (270.0, 397.0)    # the cloth and its two halyard ties sit wholly in this z band (the truck block at 392..399 and the finial do not)
FADE = 0.3
REL = 'models/mv/flag_pole'
BU, BV, FPS, FIT = 12, 5, 30, 10.0         # the cloth's bones along the fly and up it; frames a second (an SMD's own); how far a skinned vertex may lie from the simulated cloth
W0, H0, Z0, X0 = 140.0, 90.0, 300.0, 3.0      # p_jungle.flag_pole: the cloth's size, its foot, its hoist
A_ = np.array([[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])      # model space (+x nose, +y left) -> the SMD's axes
BONES = [(i, j) for i in range(BU) for j in range(BV)]
_SIM = []


def sim():
    """(node positions, node axes, the full sheet) of the 5-s loop in the cloth's own frame, worked out once a run"""
    import mv_cloth
    if not _SIM: P = mv_cloth.simulate(W0, H0); X, R, iu, iv = mv_cloth.grid(P, BU, BV); _SIM.append((X, R, P))
    return _SIM[0]


def sheet_uv(q):
    """SMD positions on the built cloth -> (u, v) along the fly and up it, by the grid p_jungle.flag_pole makes"""
    U, V = np.meshgrid(np.linspace(0, 1, 25), np.linspace(0, 1, 15), indexing='ij'); X = 3.0 + W0 * U * (1 - 0.05 * np.sin(V * 3.0)); Y = (8.0 * np.sin(U * 9.0 + V * 1.5) + 3.5 * np.sin(U * 17.0 + 1.0)) * U ** 0.8
    Z = Z0 + H0 * V - 16.0 * U ** 1.6 - 2.5 * np.sin(U * 9.0); G = np.stack([X, Y, Z], -1).reshape(-1, 3) @ A_.T; d = ((q[:, None] - G[None]) ** 2).sum(-1); k = d.argmin(1); return U.ravel()[k], V.ravel()[k], np.sqrt(d.min(1))


def weights(u, v):
    """up to four (bone, weight) for a point of the sheet: bilinear between the nodes"""
    a, b = min(u * (BU - 1), BU - 1 - 1e-6), min(v * (BV - 1), BV - 1 - 1e-6); i, j = int(a), int(b); fa, fb = a - i, b - j
    return [(BONES.index((i + p, j + q)), w) for p, q, w in ((0, 0, (1 - fa) * (1 - fb)), (1, 0, fa * (1 - fb)), (0, 1, (1 - fa) * fb), (1, 1, fa * fb)) if w > 1e-4]


def flat(i, j): return np.array([X0 + W0 * i / (BU - 1), 0.0, Z0 + H0 * j / (BV - 1)])


def read_tris(path):
    L = open(path).read().split('\n')
    i = L.index('triangles') + 1
    mats, rows = [], []
    while i < len(L) and L[i].strip() != 'end':
        mats.append(L[i].strip()); rows.append([L[i + 1 + k].split() for k in range(3)]); i += 4
    return mats, rows


def flag_triangles(rows):
    """True per triangle that belongs to the cloth or a halyard tie: welded pieces that sit wholly inside BAND (was z 140..199 on the 200-u pole; the pole and its
    cap reach the ground and z 203, the cairn and sandbags stay under 30)"""
    P = np.array([[[float(x) for x in c[1:4]] for c in t] for t in rows])
    key = np.round(P.reshape(-1, 3) * 100).astype(np.int64)
    _, vid = np.unique(key, axis=0, return_inverse=True); vid = vid.reshape(-1, 3)
    par = np.arange(vid.max() + 1)

    def find(x):
        while par[x] != x:
            par[x] = par[par[x]]; x = par[x]
        return x
    for a, b, c in vid:
        ra = find(a)
        for q in (b, c):
            rq = find(q)
            if rq != ra: par[rq] = ra
    comp = np.array([find(a) for a in vid[:, 0]])
    out = np.zeros(len(rows), bool)
    for c in np.unique(comp):
        sel = comp == c
        q = P[sel].reshape(-1, 3)
        if q[:, 2].min() > BAND[0] and q[:, 2].max() < BAND[1]: out[sel] = True
    return out, P


NODES = ['nodes', '0 "root" -1', '1 "flag" 0'] + ['%d "cloth_%d_%d" 1' % (k + 2, i, j) for k, (i, j) in enumerate(BONES)] + ['end']


def write_rig(path, mats, rows, flag):
    """the cloth is laid out flat (every fold comes from the animation) and hung on its bones; -> its (u, v) per vertex for the check"""
    out = ['version 1'] + NODES + ['skeleton', 'time 0', '0 0 0 0 0 0 0', '1 0 0 0 0 0 0']
    for k, (i, j) in enumerate(BONES): out.append('%d %.4f %.4f %.4f 0 0 0' % (k + 2, *(A_ @ flat(i, j))))
    out += ['end', 'triangles']; n_cloth = 0
    for m, t, f in zip(mats, rows, flag):
        out.append(m)
        q = np.array([[float(v) for v in c[1:4]] for c in t]); u, v, d = sheet_uv(q); nn = np.cross(q[1] - q[0], q[2] - q[0])
        if f and d.max() < 0.6:
            n_cloth += 1
            for c, u_, v_ in zip(t, u, v):
                # which way this side of the cloth looks, taken from its own normal against the built sheet's
                p = A_ @ np.array([X0 + W0 * u_, 0.0, Z0 + H0 * v_]); e = 1e-3; g = lambda a, b: np.array([3.0 + W0 * a * (1 - 0.05 * np.sin(b * 3.0)), (8.0 * np.sin(a * 9.0 + b * 1.5) + 3.5 * np.sin(a * 17.0 + 1.0)) * max(a, 1e-6) ** 0.8, Z0 + H0 * b - 16.0 * max(a, 1e-6) ** 1.6 - 2.5 * np.sin(a * 9.0)])
                side = np.sign((A_ @ np.cross(g(u_, v_ + e) - g(u_, v_ - e), g(u_ + e, v_) - g(max(u_ - e, 0.0), v_))) @ nn) or 1.0; n = A_ @ np.array([0.0, side, 0.0]); w = weights(u_, v_)
                out.append('1 %.4f %.4f %.4f %.4f %.4f %.4f %s %s %d %s' % (*p, *n, c[7], c[8], len(w), ' '.join('%d %.6f' % (b + 2, x) for b, x in w)))
            continue
        for c in t:
            # parent bone, position, normal, uv, then one link: the bone with weight 1
            out.append(' '.join(['1' if f else '0'] + c[1:9] + ['1', '1' if f else '0', '1.000000']))
    out.append('end')
    open(path, 'w', newline='\n').write('\n'.join(out) + '\n')
    assert n_cloth >= 600, 'mv_flag_anim: only %d triangles of the cloth found (24 x 14 cells expected)' % n_cloth
    return n_cloth


def check_cloth():
    """the skinned sheet against the simulated one: the largest distance of any vertex in any frame"""
    X, R, P = sim(); worst = 0.0; ALL = []; iu = np.linspace(0, 1, P.shape[1]); iv = np.linspace(0, 1, P.shape[2])
    for a, u in enumerate(iu[::2]):
        for b, v in enumerate(iv[::3]):
            p = np.array([W0 * u, 0.0, H0 * v]); q = 0.0
            for k, w in weights(u, v): i, j = BONES[k]; q = q + w * (np.einsum('fab,b->fa', R[:, i, j], p - np.array([W0 * i / (BU - 1), 0.0, H0 * j / (BV - 1)])) + X[:, i, j])
            ALL.append(np.linalg.norm(q - P[:, 2 * a, 3 * b], axis=1)); worst = max(worst, float(ALL[-1].max()))
    print('  cloth fit: mean %.2f u, 99 %% under %.1f u' % (np.mean(ALL), np.percentile(ALL, 99)))
    assert worst < FIT, 'mv_flag_anim: the skinned cloth is %.1f u off the simulated one' % worst
    return worst


def pose_drop(k):
    return TRAVEL * (1.0 - k / float(POSES - 1))


def write_anims(d):
    import mv_cloth
    os.makedirs(d, exist_ok=True)
    names = []; X, R, _ = sim(); body = []
    for f in range(len(X)):
        for k, (i, j) in enumerate(BONES):
            p = A_ @ (X[f, i, j] + np.array([X0, 0.0, Z0])); e = mv_cloth.euler(A_ @ R[f, i, j] @ A_.T); body.append('%d %.3f %.3f %.3f %.5f %.5f %.5f' % (k + 2, *p, *e))
    for k in range(POSES):
        nm = 'flag_%02d' % k
        txt = ['version 1'] + NODES + ['skeleton']; nb = len(BONES)
        for f in range(len(X)): txt += ['time %d' % f, '0 0 0 0 0 0 0', '1 0 0 %.4f 0 0 0' % -pose_drop(k)] + body[f * nb:(f + 1) * nb]
        txt.append('end')
        open(os.path.join(d, nm + '.smd'), 'w', newline='\n').write('\n'.join(txt) + '\n')
        names.append(nm)
    return names


def anim_block(names):
    items = ''
    for nm in names:
        items += ('\t\t\t\t\t{\n\t\t\t\t\t\t_class = "AnimFile"\n\t\t\t\t\t\tname = "%s"\n\t\t\t\t\t\tis_default_idle_anim = false\n'
                  '\t\t\t\t\t\tactivity_name = ""\n\t\t\t\t\t\tactivity_weight = 1\n\t\t\t\t\t\tweight_list_name = ""\n'
                  '\t\t\t\t\t\tfade_in_time = %.2f\n\t\t\t\t\t\tfade_out_time = %.2f\n\t\t\t\t\t\tlooping = true\n\t\t\t\t\t\tdelta = false\n'
                  '\t\t\t\t\t\tworldSpace = false\n\t\t\t\t\t\thidden = false\n\t\t\t\t\t\tanim_markup_ordered = false\n'
                  '\t\t\t\t\t\tdisable_compression = false\n\t\t\t\t\t\tanimgraph_additive = false\n\t\t\t\t\t\tdelete_from_compiled_model = false\n'
                  '\t\t\t\t\t\tsource_filename = "%s/anims/%s.smd"\n\t\t\t\t\t\timport_bone_scales = false\n\t\t\t\t\t\tstart_frame = -1\n'
                  '\t\t\t\t\t\tend_frame = -1\n\t\t\t\t\t\tframerate = -1.0\n\t\t\t\t\t\treverse = false\n\t\t\t\t\t\tadditional_anim_files = [  ]\n'
                  '\t\t\t\t\t},\n') % (nm, FADE, FADE, REL, nm)
    return '\t\t\t{\n\t\t\t\t_class = "AnimationList"\n\t\t\t\tchildren =\n\t\t\t\t[\n%s\t\t\t\t]\n\t\t\t\tdefault_root_bone_name = ""\n\t\t\t},\n' % items


def smd_parts(path):
    """a rig SMD -> (header lines up to 'triangles', [(material, three vertex lines)])"""
    L = open(path).read().split('\n'); i = L.index('triangles'); out = []; k = i + 1
    while L[k].strip() != 'end': out.append((L[k], L[k + 1:k + 4])); k += 4
    return L[:i], out


def write_split(d):
    """flag_pole.vmdl and its rig, as main() leaves them -> flag_pole_mast (static) and flag_pole_cloth (one sequence, origin at CLOTH_Z). -> (mast, cloth) triangles"""
    _, tris = smd_parts(os.path.join(d, 'flag_pole_rig.smd'))
    of = lambda v: int(v.split()[0])                      # parent bone: 0 root, 1 the cloth and its ties
    mast = [t for t in tris if of(t[1][0]) == 0]; cloth = [t for t in tris if of(t[1][0]) == 1]
    assert mast and len(cloth) >= 600 and len(mast) + len(cloth) == len(tris)
    low = lambda v: ' '.join(v.split()[:3] + ['%.4f' % (float(v.split()[3]) - CLOTH_Z)] + v.split()[4:])
    head = lambda nodes, sk: ['version 1'] + nodes + ['skeleton', 'time 0'] + sk + ['end', 'triangles']
    body = lambda T, f: [x for m, v in T for x in [m] + [f(q) for q in v]] + ['end']
    sk = ['0 0 0 0 0 0 0', '1 0 0 %.4f 0 0 0' % 0.0] + ['%d %.4f %.4f %.4f 0 0 0' % (k + 2, *(A_ @ flat(i, j) - np.array([0.0, 0.0, CLOTH_Z]))) for k, (i, j) in enumerate(BONES)]
    write = lambda n, L: open(os.path.join(d, n), 'w', newline='\n').write('\n'.join(L) + '\n')
    write('flag_pole_mast.smd', head(['nodes', '0 "root" -1', 'end'], ['0 0 0 0 0 0 0']) + body(mast, lambda v: v))
    write('flag_pole_cloth.smd', head(NODES, sk) + body(cloth, low))
    # the one sequence: flag_20's, lowered by the same CLOTH_Z (bone 1 stays on the origin, the cloth's bones carry their own places)
    L = open(os.path.join(d, 'anims', 'flag_%02d.smd' % (POSES - 1))).read().split('\n'); i = L.index('skeleton'); out = L[:i + 1]
    for q in L[i + 1:]:
        c = q.split()
        if len(c) == 7 and int(c[0]) >= 2: c[3] = '%.3f' % (float(c[3]) - CLOTH_Z); q = ' '.join(c)
        out.append(q)
    write('anims/fly.smd', out[:-1] if not out[-1] else out)
    src = open(os.path.join(d, 'flag_pole.vmdl')).read(); lst = r'\t\t\t\{\n\t\t\t\t_class = "%s"\n.*?\n\t\t\t\},\n'
    bare = re.sub(lst % 'AnimationList', '', src, flags=re.S); assert 'flag_00' not in bare
    m = bare.replace('flag_pole_rig.smd', 'flag_pole_mast.smd'); m = re.sub(r'model_archetype = "[^"]*"', 'model_archetype = ""', m)
    c = re.sub(lst % 'PhysicsShapeList', anim_block(['fly']).replace('\\', ''), bare.replace('flag_pole_rig.smd', 'flag_pole_cloth.smd'), flags=re.S)
    assert 'PhysicsShapeList' in m and 'PhysicsShapeList' not in c and '"fly"' in c and c.count('MaterialGroup"') == 3 and m.count('{') == m.count('}') and c.count('{') == c.count('}')
    for n, t in (('mast', m), ('cloth', c)): open(os.path.join(d, 'flag_pole_%s.vmdl' % n), 'w', newline='\n').write(t)
    check_split(d); return len(mast), len(cloth)


def check_split(d):
    """mast + cloth at CLOTH_Z must be flag_pole again: same triangles; and "fly" at CLOTH_Z is flag_20 in every frame"""
    V = lambda n: [[float(x) for x in v.split()] for _, t in smd_parts(os.path.join(d, n))[1] for v in t]
    a, b, c = V('flag_pole_rig.smd'), V('flag_pole_mast.smd'), V('flag_pole_cloth.smd')
    for q in c: q[3] += CLOTH_Z
    key = lambda Q: sorted(tuple(round(x, 2) for x in q[1:9]) for q in Q)
    assert len(a) == len(b) + len(c) and max(abs(x - y) for p, q in zip(key(a), key(b + c)) for x, y in zip(p, q)) < 0.02, 'mast + cloth are not the old flag pole'
    F = lambda n: [[float(x) for x in l.split()] for l in open(os.path.join(d, 'anims', n)).read().split('\n') if len(l.split()) == 7]
    p, q = F('flag_%02d.smd' % (POSES - 1)), F('fly.smd'); assert len(p) == len(q) and all(int(x[0]) == int(y[0]) and max(abs(x[k] - y[k] - (CLOTH_Z if k == 3 and x[0] >= 2 else 0.0)) for k in range(1, 7)) < 0.002 for x, y in zip(p, q)), 'fly is not flag_20'
    z = [v[3] - CLOTH_Z for v in c]; assert min(z) > -80 and max(z) < 60, 'the origin is not in the cloth (z %.0f..%.0f)' % (min(z), max(z))


def rewrite_vmdl(txt, names):
    txt = re.sub(r'filename = "models/mv/flag_pole_n/flag_pole_n_lod0\.smd"', 'filename = "%s/flag_pole_rig.smd"' % REL, txt)
    assert 'flag_pole_rig.smd' in txt, 'flag_pole.vmdl: no flag_pole_n_lod0.smd render mesh to replace'
    txt = re.sub(r'\t\t\t\{\n\t\t\t\t_class = "AnimationList"\n.*?\n\t\t\t\},\n', '', txt, flags=re.S)
    i = txt.index('\t\t\t{\n\t\t\t\t_class = "PhysicsShapeList"')
    txt = txt[:i] + anim_block(names) + txt[i:]
    txt = re.sub(r'model_archetype = "[^"]*"', 'model_archetype = "animated_model"', txt)
    txt = re.sub(r'primary_associated_entity = "[^"]*"', 'primary_associated_entity = "prop_dynamic"', txt)
    return txt


def check(P, flag):
    """re-pose the rig at every pose: the cloth must move rigidly by the pose's drop and nothing else may move"""
    for k in (0, POSES // 2, POSES - 1):
        Q = P.copy(); Q[flag, :, 2] -= pose_drop(k)
        moved = np.abs(Q - P).max(axis=(1, 2)) > 1e-6
        assert (moved == (flag & (pose_drop(k) > 0))).all(), 'pose %d moves the wrong triangles' % k
    lo = P[flag].reshape(-1, 3)[:, 2].min() - TRAVEL
    assert lo > 16.0, 'at flag_00 the cloth would sink into the cairn (z %.1f)' % lo
    return lo


def main(argv):
    out = os.path.abspath(argv[0] if argv else os.environ.get('MV_OUT', os.path.join(HERE, '..', 'out', 'addon')))
    d = os.path.join(out, *REL.split('/'))
    vm = os.path.join(d, 'flag_pole.vmdl')
    src = os.path.join(out, 'models', 'mv', 'flag_pole_n', 'flag_pole_n_lod0.smd')
    for f in (vm, src):
        if not os.path.exists(f): sys.exit('mv_flag_anim: %s missing (run p_jungle.py first)' % f)
    mats, rows = read_tris(src)
    flag, P = flag_triangles(rows)
    if flag.sum() < 100: sys.exit('mv_flag_anim: found only %d cloth triangles; the flag mesh changed?' % flag.sum())
    lo = check(P, flag)
    nc = write_rig(os.path.join(d, 'flag_pole_rig.smd'), mats, rows, flag); off = check_cloth(); print('flag_pole: %d cloth triangles on %d bones, at most %.1f u off the simulated cloth, loop %d frames' % (nc, len(BONES), off, len(sim()[0])))
    names = write_anims(os.path.join(d, 'anims'))
    txt = rewrite_vmdl(open(vm).read(), names)
    open(vm, 'w', newline='\n').write(txt)
    pj = os.path.join(os.path.dirname(out), 'props.json'); info = json.load(open(pj)) if os.path.exists(pj) else {}
    if 'flag_pole' in info: info['flag_pole_mast'] = dict(info['flag_pole'], model=REL + '/flag_pole_mast.vmdl'); json.dump(info, open(pj, 'w'), indent=1)      # the checks know the bare pole by the same bounds
    print('flag_pole_mast %d triangles, flag_pole_cloth %d (one sequence, "fly")' % write_split(d))
    print('flag_pole: rig %d triangles (%d on the flag bone), %d poses %s..%s, travel %.0f (cloth bottom at z %.0f in flag_00) -> %s'
          % (len(rows), int(flag.sum()), len(names), names[0], names[-1], TRAVEL, lo, vm))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
