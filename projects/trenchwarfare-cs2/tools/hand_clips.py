"""CS2's first-person clips of the four rifles with the right hand on the straight neck (hand_pose.py finds the grip). Where the hand holds the grip it sits firmly in the new one (only the trigger finger keeps a third of its own movement); where it leaves
for the bolt or a magazine it goes over into CS2's own way. The arm follows the hand (shoulder and lengths stay); the gun, the left hand, times and events are CS2's.
usage: python tools/hand_clips.py check [gun ..]    how deep the hand is in the gun, before and after, over all frames of all clips
       python tools/hand_clips.py look  [gun ..]    <work>/look_<gun>.jpg: before | after at several moments (PRIVATE: Valve's hand model)
       python tools/hand_clips.py write [gun ..] --out <folder>   the clips, compiled form (.vnmclip_c), animation/anims/viewmodel/...
PC only. These are Valve's clips, changed: for this map's own folder on the PC and server, never in a repository. Level: computed. AI-generated (Claude) for skink52."""
import json, os, sys
import numpy as np
from scipy.spatial.transform import Rotation as Ro
from hand_pose import *
import rig as RG


def clips(n):
    d = 'animation/anims/viewmodel/' + RG.GUNS[RG.KEY[n]][1]; return sorted(p[len(d):-len('.vnmclip_c')] for p in RG.ents() if p.startswith(d) and p.endswith('.vnmclip_c') and '_lgcy' not in p)


st = lambda t: (lambda u: u * u * (3 - 2 * u))(np.clip(t, 0, 1))


def retarget(h, x, c, S=None):
    R, T, W = _retarget(h, x, c, None)
    if S is None: return R, T, W
    # on the way to the bolt and back the hand is led round the wood: the smallest shift that frees it, smooth in time
    o = np.zeros((c.n, 3))
    for f in range(c.n):
        P = h.skin(np.einsum('ba,ibc->iac', c.OR[f], R[f]), (T[f] - c.OT[f]) @ c.OR[f])
        if W[f] < .98 and look(S, P).min() < -.12: o[f] = least_squares(lambda q: np.r_[np.minimum(look(S, P + q) + .04, 0) * 1.2, q * .12], np.zeros(3), bounds=(-1.6, 1.6), diff_step=1e-2, x_scale=.3).x
    if c.n > 1:
        k = np.exp(-np.linspace(-2, 2, 9) ** 2); k /= k.sum(); z = nd.maximum_filter1d(np.linalg.norm(o, axis=1), 5); u = nd.convolve1d(o, k, axis=0, mode='nearest'); u /= np.linalg.norm(u, axis=1, keepdims=True) + 1e-6; o = nd.convolve1d(u * z[:, None], k, axis=0, mode='nearest')
    return _retarget(h, x, c, o * st((1 - W) / .15)[:, None])


def _retarget(h, x, c, o):
    """-> R, T of all bones in the view model's space, and how much of the new grip each frame has"""
    Rn, Tn = h.pose(np.asarray(x)[:-1]); b = h.b; el = x[-1]; hR, hT = c.hR.copy(), c.hT.copy(); H = h.h; par = h.par; F = c.n; W = np.zeros(F); up = [b.index(k) for k in ('armUpperStraighten_0_R', 'arm_upper_R')]; at = b.index('attachHand_R')
    part = lambda M, w: Ro.from_rotvec(Ro.from_matrix(M).as_rotvec() * w).as_matrix(); loc = {i: Rn[par[i]].T @ Rn[i] for i in h.hand if i != H}; pull = {b.index('finger_index_%d_R' % i) for i in range(3)}
    # how far the fingers' tips and the palm are from where the grip has them
    far = np.array([max(np.linalg.norm(c.hT[f, H] - h.T0[H]), 0) + 2.2 * np.linalg.norm(Ro.from_matrix(h.R0[H].T @ c.hR[f, H]).as_rotvec()) for f in range(F)]); W = 1 - st((far - 1.4) / 3.0)
    j = b.index; op = {j('finger_%s_%d_R' % (q, i)): -h.R0[j('finger_%s_%d_R' % (q, i))].T @ h.ax[q][0] * (([.9, .6, .3] if q == 'thumb' else [.35, .5, .2])[i]) for q in ('middle', 'ring', 'pinky', 'thumb') for i in range(3)}      # letting go and taking hold: the hand opens
    for f in range(F):
        w = W[f]; o4 = 4 * w * (1 - w)
        if w <= 0 and (o is None or not o[f].any()): continue
        R, T = c.hR[f], c.hT[f]; hR[f, H] = R[H] @ part(R[H].T @ Rn[H], w); hT[f, H] = T[H] + (Tn[H] - T[H]) * w + (0 if o is None else o[f])
        for i in h.hand + [at]:
            if i == H: continue
            p = par[i]; L = R[p].T @ R[i]; hR[f, i] = hR[f, p] @ (L @ part(L.T @ loc[i], w) if i in loc else L) @ (part((h.R0[p].T @ h.R0[i]).T @ L, .35 * w) if i in pull else np.eye(3)) @ (Ro.from_rotvec(op[i] * o4).as_matrix() if i in op and o4 > 0 else np.eye(3)); hT[f, i] = hT[f, p] + hR[f, p] @ R[p].T @ (T[i] - T[p])
        S, E = T[h.sh], T[h.e]; a, q = np.linalg.norm(E - S), np.linalg.norm(T[H] - E); d = hT[f, H] - S; l = np.linalg.norm(d); u = d / l; far_ = a + q
        if l > far_ * .9995: S = S + u * (l - far_ * .9995); l = far_ * .9995      # the arm is stretched: the shoulder gives (out of sight)
        k = (a * a - q * q + l * l) / (2 * l); r = np.sqrt(max(a * a - k * k, 0)); v = E - S; v = v - u * (v @ u); v /= np.linalg.norm(v); v = Ro.from_rotvec(u * el * w).apply(v); E2 = S + u * k + v * r; U, B = turn2(E - T[h.sh], E2 - S), turn2(T[H] - E, hT[f, H] - E2)
        tw = Ro.from_matrix(hR[f, H] @ R[H].T @ B.T).as_rotvec() @ ((hT[f, H] - E2) / q); B = Ro.from_rotvec((hT[f, H] - E2) / q * tw * .5).as_matrix() @ B      # half of the hand's roll is made in the forearm
        hR[f, h.sh] = U @ R[h.sh]; hT[f, h.sh] = S; hR[f, h.e] = B @ R[h.e]; hT[f, h.e] = E2
        for i in up: hR[f, i] = U @ R[i]; hT[f, i] = E2 + U @ (T[i] - E)
    return np.einsum('fab,fibc->fiac', c.OR, hR), np.einsum('fab,fib->fia', c.OR, hT) + c.OT[:, None], W


class New:
    """a clip with other hand bones, for rig.pose_arms"""
    def __init__(s, c, R, T): s.__dict__.update(c.__dict__); s.R, s.T = R, T


def depth_of(h, S, c, R, T, f):
    hR = np.einsum('ba,ibc->iac', c.OR[f], R[f]); hT = (T[f] - c.OT[f]) @ c.OR[f]; return look(S, h.skin(hR, hT))


def check(n):
    S, h, x = field(n, True), Hand(n), json.load(open('%s/%s.json' % (WORK, n)))['x']
    for k in clips(n):
        c = RG.Clip(RG.KEY[n], k); R, T, W = retarget(h, x, c, S); fs = range(0, c.n, 2); a = np.array([-depth_of(h, S, c, c.R, c.T, f).min() for f in fs]); b = np.array([-depth_of(h, S, c, R, T, f).min() for f in fs]); st_ = np.linalg.norm(np.diff(T[:, h.h], axis=0), axis=1).max() if c.n > 1 else 0; s0 = np.linalg.norm(np.diff(c.T[:, h.h], axis=0), axis=1).max() if c.n > 1 else 0
        print('  %-26s %3d frames, new grip in %3.0f %%; deepest %.2f -> %.2f (at %.2f s), mean %.2f -> %.2f; fastest step %.2f -> %.2f' % (k, c.n, 100 * (W > .99).mean(), a.max(), b.max(), c.t[fs[int(b.argmax())]], a.mean(), b.mean(), s0, st_), flush=True)


def look_(n, src=SRC):
    import gun_skins as GS, hands as HD
    from PIL import Image, ImageDraw
    h, x, SB = Hand(n), json.load(open('%s/%s.json' % (WORK, n)))['x'], field(n, True); p = '%s/models/weapons/ww1/%s/%s_body.dmx' % (src, n, n); g = RG.Gun(p); uv = HD.fpview.meshes(p, '', HD.FLAT, 0)[3]; col = np.asarray(Image.open('%s/out/step33/addon/materials/models/weapons/ww1/%s/%s_color.png' % (PROJ, n, n)).convert('RGB')) / 255.; A = RG.arms(); w, H = 640, 400; ss = 2; L = np.array([.35, -.45, .82]); L /= np.linalg.norm(L)
    def shot(c, f, view):
        P, N = g.pose(c, f); it = [(P, N, g.p.F, uv, None)] + [(q, m, F, None, np.array(k) / 255.) for q, m, F, k, _ in RG.pose_arms(A, c, f)]; M = HD.eye(c, f, w, H, zoom=1.35, cx=-.25, cy=.35) if view == 'eye' else HD.ortho(-3.5, -2, 12, w / H, view); X, Y, Z, I = [], [], [], []
        for k, (P, N, F, _, _) in enumerate(it):
            q = np.c_[P, np.ones(len(P))] @ np.asarray(M).T; ok = (q[F][:, :, 3] > .05).all(1); q3 = q[:, :3] / np.maximum(q[:, 3:], 1e-6); X.append((q3[F[ok], 0] * .5 + .5) * w * ss); Y.append((.5 - q3[F[ok], 1] * .5) * H * ss); Z.append(q3[F[ok], 2]); I += [(k, j) for j in np.where(ok)[0]]
        I = np.array(I); idx, ba = GS.raster(np.concatenate(X), np.concatenate(Y), np.concatenate(Z).astype(float), w * ss, H * ss); im = np.full((H * ss, w * ss, 3), .62)
        for k, (P, N, F, t, cl) in enumerate(it):
            m = idx >= 0; m[m] = I[idx[m], 0] == k; T = F[I[idx[m], 1]]; b = ba[m][:, :, None]; nn = (N[T] * b).sum(1); nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-9
            if cl is None: u = (t[T] * b).sum(1); s = col.shape[0]; cc = col[np.clip((u[:, 1] % 1 * s).astype(int), 0, s - 1), np.clip((u[:, 0] % 1 * s).astype(int), 0, s - 1)] * 1.7 + .03
            else: cc = cl[None]
            im[m] = cc * (.42 + .62 * np.clip(nn @ L, 0, 1))[:, None]
        return Image.fromarray((np.clip(im, 0, 1) * 255).astype(np.uint8)).resize((w, H), Image.LANCZOS)
    ks = clips(n); pick = lambda s: [k for k in ks if k.startswith(s)][0]; i, s, r = pick('idle'), pick('shoot1'), pick('reload_' + ks[0].split('_', 1)[1]); rows = [(i, 0, 'eye'), (i, 0, 'left'), (i, 0, 'right'), (s, .35, 'eye'), (s, .6, 'eye'), (r, .85, 'eye'), (pick('lookat'), .4, 'eye')]
    S = Image.new('RGB', (w * 4, H * ((len(rows) + 1) // 2))); d = ImageDraw.Draw(S)
    for j, (k, q, v) in enumerate(rows):
        c = RG.Clip(RG.KEY[n], k); f = int(q * (c.n - 1)); R, T, W = retarget(h, x, c, SB); X, Y = j % 2 * 2 * w, j // 2 * H; S.paste(shot(c, f, v), (X, Y)); S.paste(shot(New(c, R, T), f, v), (X + w, Y)); d.text((X + 8, Y + 6), '%s %.2f s  CS2 hand' % (k, c.t[f]), fill=(255, 255, 120)); d.text((X + w + 8, Y + 6), 'new, %.0f %%' % (100 * W[f]), fill=(255, 255, 120))
    S.save('%s/look_%s.jpg' % (WORK, n), quality=90)


# ---------------------------------------------------------------- the compiled file
def raw(p):
    a, o, n, pre = RG.ents()[p]
    with open(RG.BASE + '/pak01_%03d.vpk' % a, 'rb') as f: f.seek(o); return pre + f.read(n)


def kv3_v0(root, fmt):
    """binary KV3, the plain first version (nothing compressed); flags of strings are kept"""
    import kv3bin as K, struct, uuid
    words, at = [], {}; out = bytearray(); up = struct.pack
    def word(x):
        if x == '': return -1
        if x not in at: at[x] = len(words); words.append(str(x))
        return at[x]
    def put(v):
        fl = {0: 0, 1: 1, 2: 2, 3: 8, 4: 16, 5: 32}[getattr(v, 'flag', 0) or 0]
        def t(n): out.extend(bytes([n | 0x80, fl]) if fl else bytes([n]))
        if v is None: t(1)
        elif isinstance(v, (bool, np.bool_)): t(13 if v else 14)
        elif isinstance(v, (int, np.integer)):
            if v >= 2 ** 63: t(4); out.extend(up('<Q', v))
            else: t(3); out.extend(up('<q', int(v)))
        elif isinstance(v, (float, np.floating)): t(5); out.extend(up('<d', float(v)))
        elif isinstance(v, str): t(6); out.extend(up('<i', word(v)))
        elif isinstance(v, (bytes, bytearray)): t(7); out.extend(up('<i', len(v))); out.extend(v)
        elif isinstance(v, (list, tuple)): t(8); out.extend(up('<i', len(v))); [put(q) for q in v]
        elif isinstance(v, dict):
            t(9); out.extend(up('<i', len(v)))
            for k, q in v.items(): out.extend(up('<i', word(k))); put(q)
        else: raise SystemExit('kv3_v0: %r' % type(v))
    put(root); return b'VKV\x03' + uuid.UUID('1b860500-f7d8-40c1-ad82-75a48267e714').bytes_le + fmt.bytes_le + up('<I', len(words)) + b''.join(w.encode() + b'\0' for w in words) + bytes(out) + b'\xff\xff\xff\xff'


def quat16(q):
    """(n, 4) x y z w -> (n, 3) uint16, the way back from fpview.quat48"""
    q = q / np.linalg.norm(q, axis=1, keepdims=True); k = np.abs(q).argmax(1); q = q * np.sign(q[np.arange(len(q)), k])[:, None]; v = np.array([np.delete(a, b) for a, b in zip(q, k)]); d = np.clip(np.round((v + np.sqrt(.5)) / np.sqrt(2) * 0x7FFF), 0, 0x7FFF).astype(np.uint16)
    d[:, 0] |= ((k >> 1) << 15).astype(np.uint16); d[:, 1] |= ((k & 1) << 15).astype(np.uint16); return d


def encode(c, par, R, T, bones):
    """the clip's KV3 with the tracks of the given bones written anew from R, T (view model space)"""
    F = len(R); ts = c['m_trackCompressionSettings']; data = np.frombuffer(c['m_compressedPoseData'], '<u2'); off = c['m_compressedPoseOffsets']; cols, new, at, pos = [], [], 0, [int(o) for o in off]
    if len(off) != F or (F > 1 and len(set(np.diff(off))) != 1): raise SystemExit('frames of unequal size')
    base = np.array(pos)
    for i, t in enumerate(ts):
        t = dict(t); n = 3 * (not t['m_bIsRotationStatic']) + 3 * (not t['m_bIsTranslationStatic']) + (not t['m_bIsScaleStatic'])
        if t['m_nTrackReadOffset'] != at and n: raise SystemExit('track %d: read offset %d, counted %d' % (i, t['m_nTrackReadOffset'], at))
        old = data[base[:, None] + at + np.arange(n)] if n else np.zeros((F, 0), np.uint16); at += n
        if i in bones:
            p = par[i]; lR = np.einsum('fba,fbc->fac', R[:, p], R[:, i]); lT = np.einsum('fba,fb->fa', R[:, p], T[:, i] - T[:, p]); q = Ro.from_matrix(lR).as_quat(); q = q * np.sign((q * q[:1]).sum(1, keepdims=True) + 1e-12); part = []
            if not t['m_bIsScaleStatic']: raise SystemExit('a scaled hand bone')
            t['m_bIsRotationStatic'] = bool(np.abs(q - q[0]).max() < 1e-5); t['m_constantRotation'] = [float(v) for v in q[0]] if t['m_bIsRotationStatic'] else [0., 0., 0., 1.]
            if not t['m_bIsRotationStatic']: part.append(quat16(q))
            lo, hi = lT.min(0), lT.max(0); t['m_bIsTranslationStatic'] = bool((hi - lo).max() < 2e-4)
            for a, k in enumerate('XYZ'): t['m_translationRange' + k] = dict(m_flRangeStart=float(lT[0, a] if t['m_bIsTranslationStatic'] else lo[a]), m_flRangeLength=float(.1 if t['m_bIsTranslationStatic'] else max(hi[a] - lo[a], 1e-3)))
            if not t['m_bIsTranslationStatic']: part.append(np.clip(np.round((lT - lo) / np.maximum(hi - lo, 1e-3) * 65535), 0, 65535).astype(np.uint16))
            old = np.concatenate(part, 1) if part else np.zeros((F, 0), np.uint16)
        t['m_nTrackReadOffset'] = sum(x.shape[1] for x in cols); cols.append(old); new.append(t)
    M = np.concatenate(cols, 1).astype('<u2'); return {**c, 'm_compressedPoseData': M.tobytes(), 'm_trackCompressionSettings': new, 'm_compressedPoseOffsets': [int(f * M.shape[1]) for f in range(F)]}


def pack(old, data):
    """the resource with another DATA block; the list of references stays, the note on Valve's sources goes"""
    import struct, kv3bin as K
    B = [('RERL', K.read_block(old, 'RERL')), ('DATA', data)]; head = 16 + 12 * len(B); pos, table, body = head, b'', b''
    for name, d in B:
        pad = -(head + len(body)) % 16; body += bytes(pad); at = head + len(body); body += d; e = 16 + 12 * (len(table) // 12); table += name.encode() + struct.pack('<II', at - (e + 4), len(d))
    return struct.pack('<IHHII', head + len(body), 12, struct.unpack_from('<H', old, 6)[0], 8, len(B)) + table + body


def write(n, out):
    import kv3bin as K
    S, h, x = field(n, True), Hand(n), json.load(open('%s/%s.json' % (WORK, n)))['x']; own = set(h.hand) | {h.sh, h.e, h.b.index('attachHand_R'), h.b.index('armUpperStraighten_0_R'), h.b.index('arm_upper_R')}; fps = RG.fpview
    for k in clips(n):
        p = 'animation/anims/viewmodel/%s%s.vnmclip_c' % (RG.GUNS[RG.KEY[n]][1], k); old = raw(p); c = RG.Clip(RG.KEY[n], k); R, T, W = retarget(h, x, c, S); fmt = K.decode_kv3(K.read_block(old, 'DATA'))[0]; kv = encode(K.decode_resource(old, keep_flags=True), h.par, R, T, own); b = pack(old, kv3_v0(kv, fmt))
        # read it back the way the game's file was read
        sk = RG.get(fps.SKEL); back = K.decode_resource(b); r2, t2 = RG.decode(sk, back); keep = [i for i in range(len(h.b)) if i not in own]; e1, e2, e3 = np.abs(t2 - T).max(), np.abs(r2 - R).max(), max(np.abs(t2[:, keep] - c.T[:, keep]).max(), np.abs(r2[:, keep] - c.R[:, keep]).max()); same = K.decode_resource(old); rest = [q for q in same if q not in ('m_compressedPoseData', 'm_trackCompressionSettings', 'm_compressedPoseOffsets') and same[q] != back[q]]
        if max(e1, e2) > .02 or e3 > 1e-6 or rest: raise SystemExit('%s: read back differs: place %.4f turn %.4f others %.6f %s' % (k, e1, e2, e3, rest))
        q = os.path.join(out, *p.split('/')); os.makedirs(os.path.dirname(q), exist_ok=True); open(q, 'wb').write(b); print('  %-26s %6d -> %6d bytes, read back within %.4f' % (k, len(old), len(b), max(e1, e2)), flush=True)


if __name__ == '__main__':
    a = sys.argv[1:]
    if not a or a[0] not in ('check', 'look', 'write') or (a[0] == 'write') != ('--out' in a): raise SystemExit(__doc__)
    for n in [k for k in a[1:] if k in GUNS] or GUNS:
        print(n, flush=True)
        if a[0] == 'write': write(n, a[a.index('--out') + 1])
        else: dict(check=check, look=look_)[a[0]](n)
