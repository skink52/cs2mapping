"""First-person hands (c_arms) for togmod.py's Garry's Mod player models, cut from the same npz imports.

    python3 -I gmodhands.py <gmod_ports.json> [--only slug,..] [--no-preview] [--no-write]

GMod bonemerges the hands model onto the weapon's view model: every ValveBiped arm bone takes the view model's position and
rotation, so the hands must sit on Valve's c_arms skeleton exactly (the player model's "own proportions" trick can't apply).
The champion's arm mesh (everything skinned to the upper arms and below) is mapped piece by piece from its own joints onto the
c_arms joints: upper arm, forearm, palm and each phalanx are turned onto the target bone and scaled along it to its length; the
girth is one scale for the arm and one for the hand (the hand's own average length ratio, so it keeps its shape), blended along
the forearm. A palm correction carries each knuckle exactly onto its joint. Two-joint fingers (most Riot rigs) are split at the
target's third joint. Forearm skin is spread over Forearm/Ulna/Wrist the way Valve's arms are.

No studiomdl needed: `hands_ref` in the json is a compiled v48 c_arms_citizen recompile (Valve's 43 bone skeleton, its procedural
Ulna/Wrist bones and idle sequence). Its MDL is kept as it is except name, checksum, bounds, textures and body parts, which are
appended and repointed; the VVD and VTX are written new (srcmdl_write.py). Materials are the player model's own.

Per model: addons/<slug>/models/weapons/c_arms_<slug>.mdl (+ .vvd, .dx90.vtx, .dx80.vtx, .sw.vtx), and the AddValidHands line of
lua/autorun/<slug>_pm.lua pointed at it. Picture: preview/<slug>_hands.png.
json options per model: "hands": {"drop_bones": ["regex"], "drop_mats": ["regex"], "finger_map": {"2": 3}, "girth": 1.0}
"""
import argparse, json, os, re, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gmod2cs2 as g
import togmod
from srcmdl import SrcModel
import srcmdl_write

unit, frame, arc = g.unit, g.frame, g.arc
DROP = r'pauldron|shoulder_?pad|collar|cape|neck|weapon|sword|blade|kama|gun|buffbone'    # things hanging off an arm bone that would fill the view


def keys(side):
    l = side.lower()
    return [f'{l}_upperarm', f'{l}_forearm', f'{l}_hand'] + [f'{l}_finger{f}{k}' for f in range(5) for k in ('', '1', '2')]


def lerp(x, xs, ys): return np.interp(x, xs, ys)


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


class Arms:
    """a skeleton + mesh with the arm joints by short name ('l_finger11'), and each finger's tip"""
    def __init__(self, m, R=np.eye(3)):
        self.m = m
        self.names = [b['name'] for b in m.bones]
        self.J = {}
        for i, n in enumerate(self.names):
            s = g.short(n)
            if s and s not in self.J: self.J[s] = R @ m.bones[i]['world'][:, 3]
        self.V = m.V @ R.T; self.N = m.N @ R.T
        self.key = []
        allk = set(keys('L') + keys('R'))
        for i, n in enumerate(self.names):
            p = i
            while p >= 0 and g.short(self.names[p]) not in allk: p = m.bones[p]['parent']
            self.key.append(g.short(self.names[p]) if p >= 0 else None)
        self.keyid = {k: n for n, k in enumerate(sorted(allk))}
        kid = np.array([self.keyid[k] if k else -1 for k in self.key])
        dom = np.take_along_axis(m.B, m.W.argmax(1)[:, None], 1)[:, 0]
        self.dom = kid[dom]

    def finger(self, l, f):
        """joints of a finger (present ones) and its tip"""
        js = [f'{l}_finger{f}{k}' for k in ('', '1', '2')]
        js = [k for k in js if k in self.J]
        if not js: return None
        if len(js) == 3 and (self.dom == self.keyid[js[2]]).sum() < 4: js = js[:2]      # a third joint with no skin (Viego's right hand)
        P = [self.J[k] for k in js]
        v = self.V[self.dom == self.keyid[js[-1]]]
        if len(v) >= 4 and len(P) > 1:                           # only what lies ahead of the last joint
            v = v[(v - P[-1]) @ unit(P[-1] - P[-2]) > 0]
        if len(v) >= 4:
            d = np.linalg.norm(v - P[-1], axis=1)
            tip = v[d >= np.percentile(d, 94)].mean(0)
        else: tip = P[-1] + (P[-1] - P[-2]) * 0.8 if len(P) > 1 else P[-1]
        return js, P, tip


def split_fused(m, log):
    """A rig whose Finger2 carries three fingers (Jinx): give ring and pinky bones of their own, found by clustering sideways"""
    ids = {g.short(b['name']): i for i, b in enumerate(m.bones) if g.short(b['name'])}
    for l in 'lr':
        if f'{l}_finger3' in ids or f'{l}_finger21' not in ids: continue
        J = lambda k: m.bones[ids[k]]['world'][:, 3]
        b0, b1 = ids[f'{l}_finger2'], ids[f'{l}_finger21']
        dom = np.take_along_axis(m.B, m.W.argmax(1)[:, None], 1)[:, 0]
        fwd = unit(J(f'{l}_finger21') - J(f'{l}_finger2')); lat = J(f'{l}_finger2') - J(f'{l}_finger1'); lat = unit(lat - fwd * (lat @ fwd))
        D = m.V[dom == b1]; x = D @ lat
        c = np.percentile(x, [15, 50, 85])
        for _ in range(30):
            a = np.abs(x[:, None] - c).argmin(1); c = np.array([x[a == k].mean() for k in range(3)])
        j1 = []
        for k in range(3):
            q = D[a == k]; al = q @ fwd; j1.append(q[al <= np.percentile(al, 25)].mean(0))
        j1 = np.array(j1); j0 = np.array([J(f'{l}_finger2') + lat * ((p - j1.mean(0)) @ lat) * 0.9 + fwd * ((p - j1.mean(0)) @ fwd) for p in j1])
        new = {}
        for k, f in enumerate((2, 3, 4)):
            for suf, pos, old in (('', j0[k], b0), ('1', j1[k], b1)):
                w = m.bones[old]['world'].copy(); w[:, 3] = pos
                if f == 2: m.bones[old] = dict(m.bones[old], world=w); new[f, suf] = old; continue
                m.bones.append({'name': m.bones[b0]['name'][:-1] + str(f) + suf, 'parent': ids[f'{l}_hand'] if not suf else new[f, ''], 'world': w})
                new[f, suf] = len(m.bones) - 1
        mid = (c[1:] + c[:-1]) / 2; which = np.searchsorted(mid, m.V @ lat)
        for suf, old in (('', b0), ('1', b1)):
            for k, f in enumerate((2, 3, 4)):
                if f != 2: m.B[(m.B == old) & (which == k)[:, None]] = new[f, suf]
        log('   %s: Finger2 split into three (%s)' % (l, ', '.join('%d' % (a == k).sum() for k in range(3))))


def squash(r, r0, rmax):
    """radius kept up to r0, then eased towards rmax (capes, spikes and shoulder plates would fill the view)"""
    return np.where(r <= r0, r, r0 + (rmax - r0) * np.tanh((r - r0) / (rmax - r0)))


def seg_map(a, b, R, ta, tb, girth, girth_b=None, twist=None):
    """points near source segment a-b -> target segment ta-tb. girth may change linearly a->b; twist: extra roll (rad) growing a->b"""
    u, L = unit(b - a), np.linalg.norm(b - a)
    tu, tL = unit(tb - ta), np.linalg.norm(tb - ta)
    gb = girth if girth_b is None else girth_b

    def roll(perp, f):
        if not twist: return perp
        c, s = np.cos(twist * f)[:, None], np.sin(twist * f)[:, None]
        return perp * c + np.cross(tu, perp) * s

    def pos(x):
        d = x - a; al = d @ u
        f = np.clip(al / L, 0, 1)
        perp = roll((d - al[:, None] * u) @ R.T, f)
        # outside the segment the length keeps the local girth (caps stay round)
        along = np.where(al < 0, al * girth, np.where(al > L, tL + (al - L) * gb, al * tL / L))
        return ta + along[:, None] * tu + perp * (girth + (gb - girth) * f)[:, None]

    def nrm(n, x):
        f = np.clip((x - a) @ u / L, 0, 1)
        na = n @ u
        perp = roll((n - na[:, None] * u) @ R.T, f)
        return (na * L / tL)[:, None] * tu + perp / (girth + (gb - girth) * f)[:, None]
    return pos, nrm


def build_maps(S, T, side, opt, log, hand_girth=None, measure=False):
    """{source key: (pos, nrm)} for one arm, plus the finger bookkeeping"""
    l = side.lower()
    J, K = S.J, T.J
    fmap = {f: int(opt.get('finger_map', {}).get(str(f), f)) for f in range(5)}
    up, fo, ha = (f'{l}_{x}' for x in ('upperarm', 'forearm', 'hand'))
    have = [f for f in range(1, 5) if S.finger(l, f)]
    outer = have[-1]
    lat_s = J[f'{l}_finger{have[0]}'] - J[f'{l}_finger{outer}']
    lat_t = K[f'{l}_finger{fmap[have[0]]}'] - K[f'{l}_finger{fmap[outer]}']
    c_s = np.mean([J[f'{l}_finger{f}'] for f in have], 0); c_t = np.mean([K[f'{l}_finger{fmap[f]}'] for f in have], 0)
    ratios, fingers = {}, {}
    for f in range(5):
        fs = S.finger(l, f)
        if not fs: continue
        ft = T.finger(l, fmap[f])
        js, P, tip = fs
        Ls = sum(np.linalg.norm(b - a) for a, b in zip(P, P[1:] + [tip]))
        Pt, tt = ft[1], ft[2]
        Lt = sum(np.linalg.norm(b - a) for a, b in zip(Pt, Pt[1:] + [tt]))
        ratios[f] = Lt / Ls; fingers[f] = (js, P, tip, Pt, tt)
    rp = np.linalg.norm(c_t - K[ha]) / np.linalg.norm(c_s - J[ha])
    g_hand = hand_girth if hand_girth else float(np.median([ratios[f] for f in ratios if f] + [rp])) * opt.get('girth', 1.0)
    if measure: return g_hand
    ku = np.linalg.norm(K[fo] - K[up]) / np.linalg.norm(J[fo] - J[up]); kf = np.linalg.norm(K[ha] - K[fo]) / np.linalg.norm(J[ha] - J[fo])
    g_arm = float(np.sqrt(ku * kf)) * opt.get('arm_girth', 1.0)
    maps = {}
    Ru = arc(unit(J[fo] - J[up]), unit(K[fo] - K[up])); Rf = arc(unit(J[ha] - J[fo]), unit(K[ha] - K[fo]))
    tu = unit(K[ha] - K[fo])
    a1, a2 = Rf @ lat_s, lat_t.copy()
    a1 = unit(a1 - tu * (a1 @ tu)); a2 = unit(a2 - tu * (a2 @ tu))
    tw = float(np.arctan2(np.cross(a1, a2) @ tu, a1 @ a2))
    maps[up] = seg_map(J[up], J[fo], Ru, K[up], K[fo], g_arm)
    maps[fo] = seg_map(J[fo], J[ha], Rf, K[fo], K[ha], g_arm, g_hand, tw)
    # palm: axes (along, lateral, normal) with their own scales, then the knuckle correction
    Fs, Ft = frame(c_s - J[ha], lat_s), frame(c_t - K[ha], lat_t)
    ls, lt = abs(lat_s @ Fs[:, 1]), abs(lat_t @ Ft[:, 1])
    k_lat = float(np.clip(lt / ls, 0.75 * g_hand, 1.35 * g_hand))
    Sc = np.diag([rp, k_lat, g_hand]); A = Ft @ Sc @ Fs.T; An = Ft @ np.diag(1 / np.diag(Sc)) @ Fs.T
    ctr = [(J[f'{l}_finger{f}'], K[f'{l}_finger{fmap[f]}']) for f in fingers]
    res = np.array([tj - (K[ha] + A @ (sj - J[ha])) for sj, tj in ctr]); cs = np.array([sj for sj, _ in ctr])
    rad = 0.45 * np.linalg.norm(c_s - J[ha])
    Phi = np.exp(-((cs[:, None] - cs[None]) ** 2).sum(2) / (2 * rad * rad))
    co = np.linalg.solve(Phi + 1e-2 * np.eye(len(cs)), res)

    def palm(x):
        d = x - J[ha]
        ph = np.exp(-((x[:, None] - cs[None]) ** 2).sum(2) / (2 * rad * rad))
        al = d @ Fs[:, 0]
        along = np.clip(al / np.linalg.norm(c_s - J[ha]) * 2.5, 0, 1)     # nothing at the wrist
        back = np.minimum(al, 0)[:, None] * (kf - rp) * Ft[:, 0]          # behind the wrist: the forearm's length scale, so they stay joined
        return K[ha] + d @ A.T + ph @ co * along[:, None] + back
    maps[ha] = (palm, lambda n, x: n @ An.T)
    pal_s, pal_t = np.cross(c_s - J[ha], lat_s), np.cross(c_t - K[ha], lat_t)
    splits = {}
    for f, (js, P, tip, Pt, tt) in fingers.items():
        ss, st = (pal_s, pal_t) if f == 0 else (lat_s, lat_t)
        Pt2 = Pt + [tt]
        if len(P) == 2:                                          # add the third joint where the target has it
            la, lb = np.linalg.norm(Pt[2] - Pt[1]), np.linalg.norm(tt - Pt[2]); fr = la / (la + lb)
            j2 = P[1] + fr * (tip - P[1]); splits[js[1]] = (P[1], tip, fr, f'{l}_finger{f}2')
            PP = P + [j2, tip]
        else: PP = P + [tip]
        gf = g_hand * opt.get('finger_girth', 1.0)
        for k in range(3):
            R = frame(Pt2[k + 1] - Pt2[k], st) @ frame(PP[k + 1] - PP[k], ss).T
            maps[f'{l}_finger{f}' + ('', '1', '2')[k]] = seg_map(PP[k], PP[k + 1], R, Pt2[k], Pt2[k + 1], gf)
    log('   %s: arm girth %.2f (upper %.2f fore %.2f) hand %.2f (palm %.2f lateral %.2f fingers %s) twist %.0f deg, knuckle residual max %.2f' % (
        side, g_arm, ku, kf, g_hand, rp, lt / ls, ' '.join('%d:%.2f' % x for x in ratios.items()), np.degrees(tw), np.linalg.norm(res, axis=1).max()))
    return maps, splits, fmap


def target_weights(key, t):
    """target bones a source key's weight goes to; t = position along the forearm (0 elbow, 1 wrist)"""
    l = key[0]
    if key.endswith('_forearm'):
        F = lerp(t, [0.12, 0.35, 0.55, 0.75, 0.92], [1, 0.72, 0.5, 0.22, 0.04])
        W = lerp(t, [0.5, 0.65, 0.75, 0.85, 1.0], [0, 0.12, 0.36, 0.72, 0.9])
        return [(f'{l}_forearm', F), (f'{l}_ulna', 1 - F - W), (f'{l}_wrist', W)]
    return [(key, np.ones_like(t))]


def convert(it, cfg, log=print):
    slug, opt = it['slug'], it.get('hands', {})
    m = SrcModel(os.path.join(cfg['work'], 'fbx', slug, slug + '.npz'))
    tm = SrcModel(cfg['hands_ref'])
    T = Arms(tm)
    # turn the source to face -Y like the c_arms (palms/elbows stay consistent)
    names = {g.short(b['name']): b['world'][:, 3] for b in m.bones if g.short(b['name'])}
    f = np.zeros(3)
    for s in 'lr':
        if f'{s}_toe0' in names: f += names[f'{s}_toe0'] - names[f'{s}_foot']
    if np.hypot(f[0], f[1]) < 1e-3: f = np.cross(names['l_thigh'] - names['r_thigh'], [0, 0, 1.])
    R = g.rot_axis(np.array([0, 0, 1.]), -np.pi / 2 - np.arctan2(f[1], f[0]))
    split_fused(m, log)
    S = Arms(m, R)
    drop = re.compile('|'.join([DROP] + opt.get('drop_bones', [])), re.I)
    bone_drop = np.array([bool(S.key[i] and g.short(n) is None and drop.search(n)) for i, n in enumerate(S.names)])
    aux = {}                                                     # helpers that carry skin, for the record
    for i, n in enumerate(S.names):
        if S.key[i] and g.short(n) is None:
            k = int(((m.B == i) & (m.W > 0.3)).any(1).sum())
            if k: aux[n] = (k, S.key[i], bone_drop[i])
    if aux: log('   helpers with skin: ' + ', '.join('%s %d>%s%s' % (n, k, q, ' DROPPED' if d else '') for n, (k, q, d) in aux.items()))
    nv = len(S.V)
    P = np.zeros((nv, 3)); Nn = np.zeros((nv, 3)); acc = np.zeros(nv); armw = np.zeros(nv); badw = np.zeros(nv)
    side_of = np.zeros(nv, int)
    wt = [dict() for _ in range(nv)]
    hg = float(np.mean([build_maps(S, T, side, opt, log, measure=True) for side in 'LR']))      # both hands alike
    for sd, side in enumerate('LR'):
        maps, splits, fmap = build_maps(S, T, side, opt, log, hand_girth=hg)
        l = side.lower(); Jf, Jh = S.J[f'{l}_forearm'], S.J[f'{l}_hand']; uf = Jh - Jf
        for i in range(len(S.names)):
            k = S.key[i]
            if not k or k[0] != l: continue
            for c in range(m.W.shape[1]):
                sel = np.where((m.B[:, c] == i) & (m.W[:, c] > 1e-4))[0]
                if not len(sel): continue
                x, n, w = S.V[sel], S.N[sel], m.W[sel, c]
                parts = [(k, w)]
                if k in splits:
                    a, tip, fr, k2 = splits[k]
                    t = (x - a) @ (tip - a) / ((tip - a) @ (tip - a))
                    h = smooth((t - fr) / 0.3 + 0.5); parts = [(k, w * (1 - h)), (k2, w * h)]
                tt = (x - Jf) @ uf / (uf @ uf)
                for kk, ww in parts:
                    pos, nrm = maps[kk]
                    P[sel] += ww[:, None] * pos(x); Nn[sel] += ww[:, None] * nrm(n, x); acc[sel] += ww
                    mk = re.match(r'(._finger)(\d)(.*)', kk)
                    kt = mk.group(1) + str(fmap[int(mk.group(2))]) + mk.group(3) if mk else kk
                    for tb, fw in target_weights(kt, tt):
                        for v, q in zip(sel, ww * fw):
                            if q > 1e-4: wt[v][tb] = wt[v].get(tb, 0) + q
                armw[sel] += w; side_of[sel] = sd + 1
                if bone_drop[i]: badw[sel] += w
    ok = (armw > 0.5) & (badw < 0.5)                             # whole triangles whose vertices are mostly the arm's
    P[ok] /= acc[ok, None]
    for l in 'lr':                                               # bulk: forearm and upper arm radius eased to the view model's room
        for a, b, r0, rmax in ((f'{l}_upperarm', f'{l}_forearm', *opt.get('upper_r', (2.5, 3.6))), (f'{l}_forearm', f'{l}_hand', *opt.get('fore_r', (2.8, 4.4)))):
            A, u = T.J[a], unit(T.J[b] - T.J[a])
            ks = (a,) if a.endswith('upperarm') else (a, f'{l}_ulna', f'{l}_wrist')
            w = np.array([sum(d.get(k, 0) for k in ks) / (sum(d.values()) or 1) for d in wt])
            q = P - A; al = q @ u; perp = q - al[:, None] * u; r = np.maximum(np.linalg.norm(perp, axis=1), 1e-9)
            P += (w * (squash(r, r0, rmax) / r - 1))[:, None] * perp
    far = np.zeros(nv, bool)                                     # past the shoulder joint: cut
    for l, s_ in (('l', 1), ('r', 2)):
        u = unit(T.J[f'{l}_forearm'] - T.J[f'{l}_upperarm']); far |= (side_of == s_) & ((P - T.J[f'{l}_upperarm']) @ u < -0.3)
    ok &= ~far
    Nn /= np.maximum(np.linalg.norm(Nn, axis=1, keepdims=True), 1e-9)
    ids = {g.short(b['name']): i for i, b in enumerate(tm.bones)}
    dm = re.compile('|'.join(opt['drop_mats']), re.I) if opt.get('drop_mats') else None
    mats = {}
    for me in m.default_meshes(None):
        tex = m.textures[m.skins[0][me['material']]]
        if dm and dm.search(tex.split('/')[-1]): continue
        tri = me['tris']; s = side_of[tri]
        tri = tri[ok[tri].all(1) & (s[:, 0] == s[:, 1]) & (s[:, 0] == s[:, 2])]
        if len(tri): mats.setdefault(tex, []).append(tri)
    meshes = []
    for tex, tl in mats.items():
        tri = np.vstack(tl)
        c = np.cross(P[tri[:, 1]] - P[tri[:, 0]], P[tri[:, 2]] - P[tri[:, 0]])
        tri = tri[np.linalg.norm(c, axis=1) > 1e-7]
        c = np.cross(P[tri[:, 1]] - P[tri[:, 0]], P[tri[:, 2]] - P[tri[:, 0]])
        fl = (c * Nn[tri].sum(1)).sum(1) < 0
        tri[fl] = tri[fl][:, [0, 2, 1]]
        meshes.append({'tex': tex, 'tris': tri, 'flipped': int(fl.sum())})
    weights = []
    for d in wt:
        top = sorted(d.items(), key=lambda x: -x[1])[:3]; s = sum(x for _, x in top) or 1
        weights.append([(ids[b], x / s) for b, x in top])
    return {'P': P, 'N': Nn, 'UV': m.UV, 'weights': weights, 'meshes': meshes, 'ref': tm, 'S': S, 'T': T, 'slug': slug}


# ---------------------------------------------------------------- pictures
def pose(d, rots):
    """skin the hands with extra rotations {bone short: 3x3 in model axes about the joint}"""
    tm = d['ref']; X = []
    for b in tm.bones:
        p = b['parent']; M = np.eye(4); R = rots.get(g.short(b['name']))
        if R is not None:
            t = b['world'][:, 3]; M[:3, :3] = R; M[:3, 3] = t - R @ t
        X.append(X[p] @ M if p >= 0 else M)
    Q = np.zeros_like(d['P']); X = np.array(X); H = np.hstack([d['P'], np.ones((len(Q), 1))])
    for v, w in enumerate(d['weights']):
        for b, x in w: Q[v] += x * (X[b] @ H[v])[:3]
    return Q


def grip(d, deg=45):
    """curl the fingers: each phalanx about the knuckle line, towards the side they already bend to"""
    K = d['T'].J; rots = {}
    for l in 'lr':
        lat = unit(K[f'{l}_finger1'] - K[f'{l}_finger4'])
        a, b = K[f'{l}_finger2'] - K[f'{l}_hand'], K[f'{l}_finger22'] - K[f'{l}_finger2']
        sg = np.sign(np.cross(a, b) @ lat)
        for f in range(1, 5):
            for k in ('', '1', '2'): rots[f'{l}_finger{f}{k}'] = g.rot_axis(lat, sg * np.radians(deg))
        rots[f'{l}_hand'] = g.rot_axis(lat, -sg * np.radians(25))
    return rots


def picture(d, path, root):
    from preview import render
    from PIL import Image
    tiles = []
    used = np.unique(np.vstack([x['tris'] for x in d['meshes']]))
    groups = []
    for x in d['meshes']:
        info = togmod.material_info(root, d['slug'], x['tex'])
        tex = np.asarray(Image.open(info['color']).convert('RGB')) if info['color'] else np.full((4, 4, 3), 160, np.uint8)
        groups.append((x['tris'], tex))
    K = d['T'].J
    for nm, Q in (('bind', d['P']), ('grip', pose(d, grip(d)))):
        for l, sx in (('l', 1), ('r', -1)):
            ax = unit(K[f'{l}_hand'] - K[f'{l}_forearm']); lat = unit(K[f'{l}_finger1'] - K[f'{l}_finger4'])
            F = frame(ax, lat)
            for side in ((1, -1) if l == 'l' else (1,)):
                B = np.stack([F[:, 2] * side, F[:, 1] * side, F[:, 0]], 0)       # viewer along the palm normal, fingers up
                if np.linalg.det(B) < 0: B[1] *= -1
                Z = (Q - K[f'{l}_hand']) @ B.T
                keep = [(gr[((d['P'][gr][:, :, 0] * sx > 0) & (Z[gr][:, :, 2] > -13)).all(1)], tx) for gr, tx in groups]
                tmp = path[:-4] + '_t.png'
                render(Z, d['UV'], keep, tmp, views=('front',), H=560, box=(np.array([-6, -5, -13.]), np.array([6, 5, 9.])),
                       label='%s %s %s%s' % (d['slug'], nm, l, '+' if side > 0 else '-'))
                tiles.append(Image.open(tmp).copy()); os.remove(tmp)
    im = Image.new('RGB', (sum(t.size[0] for t in tiles), 560)); x = 0
    for t in tiles: im.paste(t, (x, 0)); x += t.size[0]
    im.save(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('json'); ap.add_argument('--only'); ap.add_argument('--no-preview', action='store_true'); ap.add_argument('--no-write', action='store_true')
    a = ap.parse_args()
    cfg = json.load(open(a.json, encoding='utf-8'))
    todo = a.only.split(',') if a.only else [m for p in cfg.get('packs', []) for m in p['members']]
    os.makedirs(os.path.join(cfg['out'], 'preview'), exist_ok=True)
    for it in cfg['models']:
        if it['slug'] not in todo: continue
        print('==', it['slug'], flush=True)
        d = convert(it, cfg)
        print('   %d vertices, triangles: %s' % (len(np.unique(np.vstack([x['tris'] for x in d['meshes']]))),
              ', '.join('%s %d (flipped %d)' % (x['tex'].split('/')[-1], len(x['tris']), x['flipped']) for x in d['meshes'])), flush=True)
        if not a.no_preview: picture(d, os.path.join(cfg['out'], 'preview', it['slug'] + '_hands.png'), os.path.join(cfg['work'], 'fbx', it['slug']))
        if not a.no_write: print('  ', srcmdl_write.write_hands(it, cfg, d), flush=True)


if __name__ == '__main__':
    main()
