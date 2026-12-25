"""mg_monsoon: the pull rope of the checkpoint barrier swings (playtest 10, skink52: "can we make rope at setpos 7.8 1021 respond to player movement/wind").

usage: python mv_rope_anim.py [<addon content out>]        (default: $MV_OUT or ../out/addon); run after p_bridge_tv's checkpoint is built, again at any time
  reads   models/mv/checkpoint/checkpoint_lod*.smd             finds the hanging rope (and its knot) in every LOD and takes it out of the static model
  writes  models/mv/checkpoint_rope/checkpoint_rope.vmdl       the same rope as a prop_dynamic on a chain of six bones, same material, with the sequences
          idle      8-s loop: it sways in the wind
          push_a / push_b   somebody brushed past it toward +x / -x: 4.5 s of damped swinging that ends in idle's first frame; the prop then falls back to idle
Two entities cannot get out of step: mv_entities puts the rope on the checkpoint's own origin and yaw, the script (47_wire.js) plays push_a / push_b when a man passes.
The motion is a chain of six links in air, integrated here (gravity, drag, a breeze). AI-generated (Claude) for skink52. Simulated and rendered offline, not seen in CS2.
"""
import json, math, os, re, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); REL = 'models/mv/checkpoint_rope'
TOP, LEN, N, FPS = np.array([0.0, -6.2, 164.6]), 91.0, 6, 30          # model space: where it is tied, its length, links
A_ = np.array([[0.0, 1.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])      # model space -> the SMD's axes
S0 = 16                                                                  # push sequences start from this frame of idle (the hang's mean)


def chain(T, wind, kick=None, warm=0.0, x0=None):
    """link end points (frames, N + 1, 3) relative to the knot at the boom; kick(z01) -> sideways speed given at t = 0"""
    l = LEN / N; sub = 16; dt = 1.0 / (FPS * sub); X = np.zeros((N + 1, 3)); X[:, 2] = -l * np.arange(N + 1)
    if x0 is not None: X = x0.copy()
    O = X.copy(); out = []; m = np.ones(N + 1); m[-1] = 2.2
    if kick is not None: O = X - np.array([[kick(k / N), 0.0, 0.0] for k in range(N + 1)]) * dt
    for f in range(int((T + warm) * FPS)):
        for s in range(sub):
            t = f / FPS + s * dt - warm; v = (X - O) / dt; a = (wind(t)[None] - v) * (1.15 / m)[:, None]; a[:, 2] -= 386.0
            Nw = X + (X - O) + a * dt * dt; O = X; X = Nw; X[0] = 0.0
            for _ in range(12):
                for k in range(N):
                    d = X[k + 1] - X[k]; L = np.linalg.norm(d); w0, w1 = (0.0 if k == 0 else 1.0 / m[k]), 1.0 / m[k + 1]; q = d * ((L - l) / L / (w0 + w1)); X[k] += q * w0; X[k + 1] -= q * w1
        if f >= warm * FPS: out.append(X.copy())
    return np.array(out)


def motions():
    T = 8.0; w = 2 * math.pi / T
    breeze = lambda t: 0.5 * np.array([34.0 * math.sin(w * t) + 26.0 * math.sin(3 * w * t + 1.0) + 9.0 * math.sin(5 * w * t + 0.4), 20.0 * math.sin(2 * w * t + 2.0) + 16.0 * math.sin(3 * w * t), 0.0])
    I = chain(T, breeze, warm=16.0); calm = lambda t: np.zeros(3); o = dict(idle=I)
    for nm, s in (('push_a', 1.0), ('push_b', -1.0)):
        P = chain(4.5, calm, kick=lambda z, s=s: s * 165.0 * z ** 0.7, x0=I[0]); k = np.linspace(0, 1, len(P)); k = (k * k * (3 - 2 * k))[:, None, None] ** 2; o[nm] = P * (1 - k) + I[0][None] * k
    return o


def bones(P):
    """link end points -> per frame and bone (position, rotation matrix): the bone's -z runs down its link"""
    d = P[:, 1:] - P[:, :-1]; d /= np.linalg.norm(d, axis=-1, keepdims=True); z = -d; x = np.broadcast_to(np.array([1.0, 0, 0]), z.shape); y = np.cross(z, x); y /= np.linalg.norm(y, axis=-1, keepdims=True); x = np.cross(y, z)
    return P[:, :-1], np.stack([x, y, z], -1)


def read(p):
    q = open(p).read().split('\n'); i = q.index('triangles'); h = q[:i + 1]; m, t = [], []; i += 1
    while q[i].strip() != 'end': m.append(q[i].strip()); t.append([q[i + k] for k in (1, 2, 3)]); i += 4
    return h, m, t


def rope_tris(t):
    """the triangles of the hanging rope and of its knot: welded pieces that lie wholly in the rope's own narrow column"""
    P = np.array([[[float(v) for v in c.split()[1:4]] for c in q] for q in t]); H = np.stack([-P[..., 1], P[..., 0], P[..., 2]], -1); key = np.round(H.reshape(-1, 3) * 50).astype(np.int64); _, v = np.unique(key, axis=0, return_inverse=True); v = v.reshape(-1, 3)
    import scipy.sparse as S
    n = v.max() + 1; _, l = S.csgraph.connected_components(S.coo_matrix((np.ones(len(v) * 2), (np.r_[v[:, 0], v[:, 1]], np.r_[v[:, 1], v[:, 2]])), shape=(n, n)), directed=False); c = l[v[:, 0]]; out = np.zeros(len(t), bool)
    for k in np.unique(c):
        q = H[c == k].reshape(-1, 3)
        if q[:, 0].min() > -2.5 and q[:, 0].max() < 6.5 and q[:, 1].min() > -14.0 and q[:, 1].max() < -3.0 and 66.0 < q[:, 2].min() and q[:, 2].max() < 166.0 and (np.ptp(q[:, 2]) > 60.0 or q[:, 2].max() < 80.0): out[c == k] = True
    return out, H


def main(argv):
    import mv_cloth, mv_flag_anim as FA
    out = os.path.abspath(argv[0] if argv else os.environ.get('MV_OUT', os.path.join(HERE, '..', 'out', 'addon'))); d0 = os.path.join(out, 'models', 'mv', 'checkpoint'); d = os.path.join(out, *REL.split('/')); os.makedirs(os.path.join(d, 'anims'), exist_ok=True)
    got = None; vm0 = open(os.path.join(d0, 'checkpoint.vmdl')).read()
    for f in re.findall(r'filename = "models/mv/checkpoint/(checkpoint_lod\d\w*\.smd)"', vm0):
        h, m, t = read(os.path.join(d0, f)); k, H = rope_tris(t)
        if not k.any(): print('%s: no rope in it' % f); continue
        if got is None: got = ([a for a, u in zip(m, k) if u], [a for a, u in zip(t, k) if u], H[k])
        L = list(h)
        for a, q, u in zip(m, t, k):
            if not u: L += [a] + q
        open(os.path.join(d0, f), 'w', newline='\n').write('\n'.join(L + ['end']) + '\n'); print('%s: %d rope triangles out' % (f, k.sum()))
    rig = os.path.join(d, 'checkpoint_rope.smd'); mo = motions(); l = LEN / N
    nodes = ['nodes', '0 "root" -1'] + ['%d "rope_%d" 0' % (k + 1, k) for k in range(N)] + ['end']; flat = [TOP - [0, 0, l * k] for k in range(N)]
    if got is None:
        if not os.path.exists(rig): sys.exit('mv_rope_anim: no rope in the checkpoint and no rope model yet: build the checkpoint first (build_all_props.py checkpoint)')
    else:
        mats, tr, H = got; L = ['version 1'] + nodes + ['skeleton', 'time 0', '0 0 0 0 0 0 0'] + ['%d %.4f %.4f %.4f 0 0 0' % (k + 1, *(A_ @ p)) for k, p in enumerate(flat)] + ['end', 'triangles']
        # the built rope hangs in a slight bow: it is laid straight down from its tie, each vertex by its height
        ax = lambda z: np.array([3 * ((164.3 - z) / 91.0) ** 2, -12.0 + 5.8, 0]); zz = np.array([q[:, 2] for q in H]).ravel(); body = H.reshape(-1, 3); cen = {}
        for r_ in np.unique(np.round(zz, 0)): cen[r_] = body[np.abs(zz - r_) < 3.0][:, :2].mean(0)
        for a, q, h3 in zip(mats, tr, H):
            L.append(a)
            for c, p in zip(q, h3):
                c = c.split(); s = max(0.0, min(LEN + 3.0, TOP[2] - p[2])); xy = p[:2] - cen[min(cen, key=lambda r_: abs(r_ - p[2]))]; g = A_ @ np.array([TOP[0] + xy[0], TOP[1] + xy[1], TOP[2] - s]); e = min(s / l - 0.5, N - 1.0); i = max(0, int(math.floor(e))); w = 0.0 if e < 0 or i >= N - 1 else e - i
                L.append('0 %.4f %.4f %.4f %s %s %s %s %s ' % (*g, *c[4:9]) + ('1 %d 1.0' % (i + 1) if w < 1e-3 else '2 %d %.4f %d %.4f' % (i + 1, 1 - w, i + 2, w)))
        open(rig, 'w', newline='\n').write('\n'.join(L + ['end']) + '\n')
    for nm, P in mo.items():
        X, R = bones(P); L = ['version 1'] + nodes + ['skeleton']
        for f in range(len(P)):
            L += ['time %d' % f, '0 0 0 0 0 0 0'] + ['%d %.3f %.3f %.3f %.5f %.5f %.5f' % (k + 1, *(A_ @ (X[f, k] + TOP)), *mv_cloth.euler(A_ @ R[f, k] @ A_.T)) for k in range(N)]
        open(os.path.join(d, 'anims', nm + '.smd'), 'w', newline='\n').write('\n'.join(L + ['end']) + '\n')
    # the model file: the checkpoint's own material table, one mesh, no hulls, three sequences
    remap = re.search(r'\t\t\t\{\n\t\t\t\t_class = "MaterialGroupList"\n.*?\n\t\t\t\},\n', vm0, re.S).group(0); head = vm0[:vm0.index('\t\t\t{\n\t\t\t\t_class = "MaterialGroupList"')]; mesh = re.search(r'\t\t\t\t\t\{\n\t\t\t\t\t\t_class = "RenderMeshFile"\n.*?\n\t\t\t\t\t\},\n', vm0, re.S).group(0)
    mesh = re.sub(r'name = "[^"]*"', 'name = "checkpoint_rope"', mesh); mesh = re.sub(r'filename = "[^"]*"', 'filename = "%s/checkpoint_rope.smd"' % REL, mesh); an = FA.anim_block(list(mo)).replace(FA.REL, REL)
    for nm in ('push_a', 'push_b'): i = an.index('name = "%s"' % nm); an = an[:i] + an[i:].replace('looping = true', 'looping = false', 1)
    tail = vm0[vm0.rindex('\t\t]\n'):]; tail = re.sub(r'model_archetype = "[^"]*"', 'model_archetype = "animated_model"', tail); tail = re.sub(r'primary_associated_entity = "[^"]*"', 'primary_associated_entity = "prop_dynamic"', tail)
    open(os.path.join(d, 'checkpoint_rope.vmdl'), 'w', newline='\n').write(head + remap + '\t\t\t{\n\t\t\t\t_class = "RenderMeshList"\n\t\t\t\tchildren =\n\t\t\t\t[\n' + mesh + '\t\t\t\t]\n\t\t\t},\n' + an + tail)
    pj = os.path.join(out, '..', 'props.json')
    if os.path.exists(pj):
        q = json.load(open(pj, encoding='utf-8')); t = q if isinstance(q, dict) else None
        if t is not None and 'checkpoint' in t: t['checkpoint_rope'] = dict(model=REL + '/checkpoint_rope.vmdl', tris=[len(got[1])] if got else t.get('checkpoint_rope', {}).get('tris', [84]), mins=[-60, -66, 70], maxs=[60, 54, 166]); json.dump(q, open(pj, 'w', encoding='utf-8'), indent=1)
    I = mo['idle']; A = mo['push_a']; print('checkpoint_rope: idle %d frames, the end swings %.0f u; push %d frames, %.0f u out, ends %.2f u from idle; seam %.2f u' % (len(I), np.ptp(I[:, -1, 0]), len(A), np.abs(A[:, -1, 0]).max(), np.abs(A[-1] - I[0]).max(), np.abs(I[0] - I[-1]).max())); return 0


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
