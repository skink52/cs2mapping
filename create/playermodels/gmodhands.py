"""First-person hands (c_arms) for togmod.py's Garry's Mod player models, cut from the same npz imports.

    python3 -I gmodhands.py <gmod_ports.json> [--only slug,..] [--no-preview] [--no-write]

GMod bonemerges the hands model onto the weapon's view model: every ValveBiped arm bone takes the view model's position and
rotation, so the hands must sit on Valve's c_arms skeleton exactly (the player model's "own proportions" trick can't apply).
The champion's arm mesh (everything skinned to the upper arms and below) is mapped piece by piece from its own joints onto the
c_arms joints: upper arm, forearm, palm and each phalanx are turned onto the target bone and scaled along it to its length; the
girth is one scale for the arm and one for the hand (the hand's own average length ratio, so it keeps its shape), blended along
the forearm. A palm correction carries each knuckle exactly onto its joint. Two-joint fingers (most Riot rigs) are split at the
target's third joint. Forearm skin is spread over Forearm/Ulna/Wrist the way Valve's arms are.

The surface: where the champion's palm lies inside Valve's hand it is moved out to it (the guns are modelled round Valve's hand), the
sleeve is cut by a plane behind the shoulder, normals are smoothed over UV seams and the mesh gets one round of curved (PN) subdivision,
because a hand in the view is many times larger than the model it was made for.

Compiled by GMod's own studiomdl (srcmdl_write.compile_hands) on the bones of `hands_ref` in the json (a c_arms_citizen: Valve's 43 bone
skeleton, its procedural Ulna/Wrist bones, idle pose), then compared with it field by field (srcmdl_write.check); a difference ends in
exit code 1. Materials are the player model's own.

Per model: addons/<slug>/models/weapons/c_arms_<slug>.mdl (+ .vvd, .dx90.vtx, .dx80.vtx), its source in src/<slug>/hands/, and the
AddValidHands line of lua/autorun/<slug>_pm.lua. Picture of the compiled files on Valve's view models: preview/<slug>_hands.png
(--view-only draws it without building; --shade normals|clay|unlit|holes).
json options per model, "hands": {...}
  drop_bones, keep_bones, drop_mats   regex lists: what to leave out / keep although its name is on the DROP list
  finger_map {"2": 3}                 source finger for a target finger
  girth, arm_girth, finger_girth      thickness factors; upper_r / fore_r [soft, max] radius limits of upper arm and forearm
  knuckles [fingers, thumb]           for rigs whose first finger joint is the middle hinge: where the knuckle goes, share of wrist to hinge
  claws 1.2                           last phalanx longer than Valve's finger tip
  fill 0.9                            share of the gap to Valve's palm that is filled (0 = off)
  finger_fill 1                       the same for the fingers (0 = they keep their own thickness; default for claws)
  wraps 0.4                           one smooth weight field over palm and thumb root, for layered cloth
  cut -1.5, extend 4                  the plane behind the shoulder joint; open shoulder edges carried further back
  crease 80, subdivide 1
"""
import argparse, json, os, re, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gmod2cs2 as g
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


def add_knuckles(m, at, thumb, log):
    """A rig whose first finger joint is the middle hinge (Orianna: the brown ball joints; the palm bone carries skin up to there): the hinge becomes the second joint, and a
    knuckle is put `at` of the way from the wrist to it (`thumb` for the thumb), with the palm's skin past it. Else the palm would be squeezed into the space before the knuckles."""
    ids = {g.short(b['name']): i for i, b in enumerate(m.bones) if g.short(b['name'])}
    for l in 'lr':
        J = lambda k: m.bones[ids[k]]['world'][:, 3].copy()
        h = ids[f'{l}_hand']; H = J(f'{l}_hand'); F = [f for f in range(5) if f'{l}_finger{f}1' in ids and f'{l}_finger{f}2' not in ids]; new = {}; hinge = {f: J(f'{l}_finger{f}') for f in F}
        ax = unit(np.mean([hinge[f] for f in F if f], 0) - H)
        for f in F:
            b = m.bones[ids[f'{l}_finger{f}']]; w = b['world'].copy(); d = hinge[f] - H
            w[:, 3] = H + d * thumb if f == 0 else hinge[f] - ax * (d @ ax) * (1 - at); nm = b['name']
            m.bones[ids[f'{l}_finger{f}1']]['name'] = nm + '2'; b['name'] = nm + '1'; m.bones.append({'name': nm, 'parent': h, 'world': w}); new[f] = len(m.bones) - 1; b['parent'] = new[f]
        K = {f: m.bones[new[f]]['world'][:, 3] for f in F}; lat = K[1] - K[4]; lat = unit(lat - ax * (lat @ ax)); fs = [f for f in F if f]
        c = np.where(m.B == h, m.W, 0).sum(1); sel = np.where(c > 1e-4)[0]; x = m.V[sel]; share = np.zeros((len(sel), 5))
        L = {f: np.linalg.norm(hinge[f] - K[f]) for f in F}
        D = np.stack([np.abs((x - K[f]) @ lat) for f in fs], 1); near = D.argmin(1)
        for k, f in enumerate(fs): share[:, f] = np.where(near == k, smooth(((x - K[f]) @ ax) / (0.5 * L[f]) + 0.5), 0)
        if 0 in F:                                               # the thumb's mound: what lies round its own line
            u = unit(hinge[0] - K[0]); q = x - K[0]; t = q @ u; r = np.linalg.norm(q - t[:, None] * u, axis=1)
            a = smooth(t / (0.6 * L[0]) + 0.3) * smooth(2.0 - r / (0.33 * L[0])); share[:, 1:] *= (1 - a)[:, None]; share[:, 0] = a
        W, B = [m.W], [m.B]
        for f in F:
            w = np.zeros((len(m.W), 1)); w[sel, 0] = c[sel] * share[:, f]; W.append(w); B.append(np.full((len(m.W), 1), new[f]))
        left = np.ones(len(m.W)); left[sel] = 1 - share.sum(1); W[0] = np.where(m.B == h, m.W * left[:, None], m.W)
        m.W, m.B = np.hstack(W), np.hstack(B)
        log('   %s: knuckles added before the hinges of fingers %s' % (l, F))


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
        if opt.get('claws') and len(P) == 3: tt = Pt[2] + (tt - Pt[2]) * opt['claws']      # talons stay longer than Valve's finger tips
        Lt = sum(np.linalg.norm(b - a) for a, b in zip(Pt, Pt[1:] + [tt]))
        if opt.get('claws'): Ls, Lt = Ls - np.linalg.norm(tip - P[-1]), Lt - np.linalg.norm(tt - Pt[-1])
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


def fill_grip(P, TW, tris, ids, path, amount, log, fingers=0.):
    """The guns are modelled round Valve's hand: where the champion's palm or thumb root lies inside it there is air between hand and grip. Those places are moved out
    along the surface towards Valve's skin (`amount` of the way, at most 0.7 u), as one smooth field so that plates and the glove under them move together. `fingers`: the same for the fingers, whose
    joints Valve's animations bend for fingers as thick as theirs: thin ones close to a ring you can look through instead of a fist."""
    rm = SrcModel(path); rt = np.vstack([x['tris'] for x in rm.default_meshes(None)]); a, b, c = (rm.V[rt[:, k]] for k in range(3)); rn = np.cross(b - a, c - a); k = np.linalg.norm(rn, axis=1) > 1e-9
    a, e1, e2, rn = a[k], (b - a)[k], (c - a)[k], rn[k]; rn /= np.linalg.norm(rn, axis=1, keepdims=True)
    share = sum(TW[:, ids[f'{l}_{n}']] * f for l in 'lr' for n, f in (('hand', 1), ('finger0', .9), ('finger01', .4), ('finger1', .2), ('finger2', .1), ('finger3', .1), ('finger4', .1)))
    FS = sum(TW[:, ids[f'{l}_finger{f}{k}']] for l in 'lr' for f in range(5) for k in ('', '1', '2')); share = np.maximum(share, FS * fingers)
    use = np.zeros(len(P), bool); use[tris] = True; u, inv = np.unique(np.round(P / 0.004).astype(np.int64), axis=0, return_inverse=True); inv = inv.ravel(); n = len(u)
    fn = np.cross(P[tris[:, 1]] - P[tris[:, 0]], P[tris[:, 2]] - P[tris[:, 0]]); N = np.zeros((n, 3))
    for q in range(3): np.add.at(N, inv[tris[:, q]], fn)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12); X = np.zeros((n, 3)); X[inv] = P; S = np.zeros(n); S[inv] = np.where(use, share, 0); F = np.zeros(n); F[inv] = FS; at = np.where(S > 0.05)[0]; t = np.zeros(n)
    for i in at:
        d = N[i]; h = np.cross(d, e2); det = (e1 * h).sum(1); ok = (rn @ d > 0.2) & (np.abs(det) > 1e-12); f = 1 / np.where(np.abs(det) > 1e-12, det, 1); q = X[i] - a; v = f * (q * h).sum(1); g_ = np.cross(q, e1); w = f * (g_ @ d); r = f * (e2 * g_).sum(1)
        hit = np.abs(det) > 1e-12; hit &= (v >= 0) & (w >= 0) & (v + w <= 1) & (r > 1e-4) & (r < 1.0); k = np.where(hit)[0]
        if len(k): k = k[r[k].argmin()]; t[i] = min(r[k], 0.7 - 0.25 * min(1, F[i])) if ok[k] else 0.      # the nearest face must be the inside of Valve's hand: beyond a neighbour finger's skin nothing is filled
    D = N[at] * t[at, None]; out = np.zeros((n, 3))
    for k0 in range(0, len(at), 512):
        G = np.exp(-((X[at[k0:k0 + 512], None] - X[at][None]) ** 2).sum(2) / (2 * 0.22 ** 2)); out[at[k0:k0 + 512]] = G @ D / G.sum(1, keepdims=True)
    out *= (S * amount)[:, None]; log('   grip: %d of %d places inside Valve\'s hand, moved out by up to %.2f u (mean %.2f)' % ((t[at] > 0.02).sum(), len(at), np.linalg.norm(out, axis=1).max(), np.linalg.norm(out[at], axis=1).mean()))
    return P + out[inv]


def even_weights(P, TW, tris, ids, sigma):
    """Layers of cloth over the palm (Lee Sin's wraps) carry other weights than the hand under them, so a turned thumb pushes one through the other: one smooth weight field for both."""
    use = np.zeros(len(P), bool); use[tris] = True; out = TW.copy()
    for l in 'lr':
        c = [ids[f'{l}_{q}'] for q in ('hand', 'finger0', 'finger01', 'forearm', 'ulna', 'wrist')]; at = np.where(use & (TW[:, c].sum(1) > 0.9))[0]
        for k in range(0, len(at), 512):
            G = np.exp(-((P[at[k:k + 512], None] - P[at][None]) ** 2).sum(2) / (2 * sigma ** 2)); out[at[k:k + 512]] = G @ TW[at] / G.sum(1, keepdims=True)
    return out


def extend(P, UV, TW, tris, mat, T, ids, by, log):
    """Open edges round the shoulder carried back along the upper arm by `by` u, where the camera can't look into them (Draven's arm ends under his chest armour)."""
    _, inv = np.unique(np.round(P / 0.004).astype(np.int64), axis=0, return_inverse=True); inv = inv.ravel(); E = {}
    for t, (a, b, c) in enumerate(tris):
        for x, y in ((a, b), (b, c), (c, a)): E.setdefault((min(inv[x], inv[y]), max(inv[x], inv[y])), []).append((x, y, t))
    nP, nU, nW, nT, nM = [P], [UV], [TW], [tris], [mat]; n = len(P); k = 0
    for l in 'lr':
        A = T.J[f'{l}_upperarm']; u = unit(T.J[f'{l}_forearm'] - A); i = ids[f'{l}_upperarm']
        for e in E.values():
            if len(e) != 1: continue
            x, y, t = e[0]; ax, ay = (P[x] - A) @ u, (P[y] - A) @ u
            if max(ax, ay) > 3.0 or min(TW[x, i], TW[y, i]) < 0.3: continue
            nP.append(np.array([P[x], P[y], P[y] - u * by, P[x] - u * by])); z = [v for v in tris[t] if v != x and v != y][0]; nU.append(np.repeat(UV[z][None], 4, 0) + np.array([[0, 0], [.002, 0], [.002, .002], [0, .002]])); nW.append(TW[[x, y, y, x]])
            nT.append(np.array([[n, n + 2, n + 1], [n, n + 3, n + 2]])); nM.append(np.array([mat[t]] * 2, mat.dtype)); n += 4; k += 1
    log('   shoulder: %d open edges carried back %.1f u' % (k, by))
    return np.vstack(nP), np.vstack(nU), np.vstack(nW), np.vstack(nT), np.concatenate(nM)


def surface(P, UV, W, tris, mat, crease, levels):
    """triangle soup with smooth normals and `levels` rounds of PN-triangle splitting (first person sees Riot's low-poly silhouettes from a hand's length away).
    P, UV, W per vertex, tris, mat per triangle -> per corner arrays P, N, UV, W (k,3,..) and mat. The bulge of an edge is one value for all faces that share its two places: no cracks."""
    from gmodview import smooth_normals
    c = np.linalg.norm(np.cross(P[tris[:, 1]] - P[tris[:, 0]], P[tris[:, 2]] - P[tris[:, 0]]), axis=1) > 1e-6
    tris, mat = tris[c], mat[c]
    N = smooth_normals(P, tris, crease, tol=0.004); P, UV, W = P[tris], UV[tris], W[tris]
    for _ in range(levels):
        k = len(P); a, b = np.arange(3), np.array([1, 2, 0])
        inv = np.unique(np.round(P.reshape(-1, 3) / 0.004).astype(np.int64), axis=0, return_inverse=True)[1].reshape(k, 3)
        e = P[:, b] - P[:, a]; L = np.linalg.norm(e, axis=2)
        cor = -((e * N[:, a]).sum(2)[..., None] * N[:, a] - (e * N[:, b]).sum(2)[..., None] * N[:, b]) / 8
        ln = np.linalg.norm(cor, axis=2); cor *= np.minimum(1, 0.12 * L / np.maximum(ln, 1e-9))[..., None]
        ek = np.sort(np.stack([inv[:, a], inv[:, b]], -1), -1).reshape(-1, 2); eid = np.unique(ek, axis=0, return_inverse=True)[1].ravel()
        s = np.zeros((eid.max() + 1, 3)); np.add.at(s, eid, cor.reshape(-1, 3)); n = np.bincount(eid)
        mP = (P[:, a] + P[:, b]) / 2 + (s / n[:, None])[eid].reshape(k, 3, 3); mU = (UV[:, a] + UV[:, b]) / 2; mW = (W[:, a] + W[:, b]) / 2
        mN = N[:, a] + N[:, b]; mN /= np.maximum(np.linalg.norm(mN, axis=2, keepdims=True), 1e-9)
        four = lambda X, m: np.concatenate([np.stack([X[:, 0], m[:, 0], m[:, 2]], 1), np.stack([m[:, 0], X[:, 1], m[:, 1]], 1), np.stack([m[:, 2], m[:, 1], X[:, 2]], 1), m])
        P, N, UV, W, mat = four(P, mP), four(N, mN), four(UV, mU), four(W, mW), np.tile(mat, 4)
    return P, N, UV, W, mat


def clip(P, UV, W, tris, mat, along, at):
    """cut triangles at along = at (per vertex value), keeping the larger side: a clean edge instead of a saw"""
    d = along - at; k = (d[tris] >= 0).sum(1); keep = [tris[k == 3]]; km = [mat[k == 3]]; nP, nU, nW = [], [], []; n = len(P)
    for t, m, c in zip(tris[(k == 1) | (k == 2)], mat[(k == 1) | (k == 2)], k[(k == 1) | (k == 2)]):
        i = next(i for i in range(3) if (d[t[i]] >= 0) == (c == 1)); a, b, e = t[i], t[(i + 1) % 3], t[(i + 2) % 3]; q = []       # a: the vertex alone on its side
        for o in (b, e):
            f = d[a] / (d[a] - d[o]); nP.append(P[a] + f * (P[o] - P[a])); nU.append(UV[a] + f * (UV[o] - UV[a])); nW.append(W[a] + f * (W[o] - W[a])); q.append(n); n += 1
        keep.append(np.array([[a, q[0], q[1]]] if c == 1 else [[q[0], b, e], [q[0], e, q[1]]])); km.append(np.full(len(keep[-1]), m))
    if nP: P, UV, W = np.vstack([P, nP]), np.vstack([UV, nU]), np.vstack([W, nW])
    return P, UV, W, np.vstack(keep), np.concatenate(km)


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
    if opt.get('knuckles'): add_knuckles(m, *opt['knuckles'], log)
    S = Arms(m, R)
    drop = re.compile('|'.join([DROP] + opt.get('drop_bones', [])), re.I); keep = re.compile('|'.join(opt['keep_bones']), re.I) if opt.get('keep_bones') else None
    clav = []                                                    # bones hanging on the collar bone: skin of the shoulder's round, carried by the upper arm up to the cut
    for i in range(len(S.names)):
        p = i
        while p >= 0 and g.short(S.names[p]) is None: p = m.bones[p]['parent']
        s = g.short(S.names[p]) if p >= 0 else None
        clav.append(s[0] if s in ('l_clavicle', 'r_clavicle') else None)
    bone_drop = np.array([bool((S.key[i] or clav[i]) and g.short(n) is None and drop.search(n) and not (keep and keep.search(n))) for i, n in enumerate(S.names)])
    aux = {}                                                     # helpers that carry skin, for the record
    for i, n in enumerate(S.names):
        if (S.key[i] or clav[i]) and g.short(n) is None:
            k = int(((m.B == i) & (m.W > 0.3)).any(1).sum())
            if k: aux[n] = (k, S.key[i] or clav[i] + '_clavicle', bone_drop[i])
    if aux: log('   helpers with skin: ' + ', '.join('%s %d>%s%s' % (n, k, q, ' DROPPED' if d else '') for n, (k, q, d) in aux.items()))
    nv = len(S.V)
    P = np.zeros((nv, 3)); acc = np.zeros(nv); armw = np.zeros(nv); badw = np.zeros(nv)
    side_of = np.zeros(nv, int)
    ids = {g.short(b['name']): i for i, b in enumerate(tm.bones)}
    TW = np.zeros((nv, len(tm.bones)))
    hg = float(np.mean([build_maps(S, T, side, opt, log, measure=True) for side in 'LR']))      # both hands alike
    for sd, side in enumerate('LR'):
        maps, splits, fmap = build_maps(S, T, side, opt, log, hand_girth=hg)
        l = side.lower(); Jf, Jh = S.J[f'{l}_forearm'], S.J[f'{l}_hand']; uf = Jh - Jf
        for i in range(len(S.names)):
            k = S.key[i] or (f'{l}_upperarm' if clav[i] == l else None)
            if not k or k[0] != l: continue
            for c in range(m.W.shape[1]):
                sel = np.where((m.B[:, c] == i) & (m.W[:, c] > 1e-4))[0]
                if not len(sel): continue
                x, w = S.V[sel], m.W[sel, c]
                parts = [(k, w)]
                if k in splits:
                    a, tip, fr, k2 = splits[k]
                    t = (x - a) @ (tip - a) / ((tip - a) @ (tip - a))
                    h = smooth((t - fr) / 0.3 + 0.5); parts = [(k, w * (1 - h)), (k2, w * h)]
                tt = (x - Jf) @ uf / (uf @ uf)
                for kk, ww in parts:
                    P[sel] += ww[:, None] * maps[kk][0](x); acc[sel] += ww
                    mk = re.match(r'(._finger)(\d)(.*)', kk)
                    kt = mk.group(1) + str(fmap[int(mk.group(2))]) + mk.group(3) if mk else kk
                    for tb, fw in target_weights(kt, tt): TW[sel, ids[tb]] += ww * fw
                if S.key[i]: armw[sel] += w
                side_of[sel] = sd + 1
                if bone_drop[i]: badw[sel] += w
    ok = (acc > 0.35) & (badw < 0.5)
    P[ok] /= acc[ok, None]; TW[ok] /= TW[ok].sum(1, keepdims=True); P[~ok] = 0
    along = np.full(nv, 1e3)                                     # along the upper arm from the shoulder joint
    for l, s_ in (('l', 1), ('r', 2)):                           # bulk: forearm and upper arm radius eased to the view model's room
        for a, b, r0, rmax in ((f'{l}_upperarm', f'{l}_forearm', *opt.get('upper_r', (2.5, 3.6))), (f'{l}_forearm', f'{l}_hand', *opt.get('fore_r', (2.8, 4.4)))):
            A, u = T.J[a], unit(T.J[b] - T.J[a])
            ks = (a,) if a.endswith('upperarm') else (a, f'{l}_ulna', f'{l}_wrist')
            w = TW[:, [ids[k] for k in ks]].sum(1)
            q = P - A; al = q @ u; perp = q - al[:, None] * u; r = np.maximum(np.linalg.norm(perp, axis=1), 1e-9)
            P += (w * (squash(r, r0, rmax) / r - 1))[:, None] * perp
            if a.endswith('upperarm'): sel = (side_of == s_) & (w > 0.02); along[sel] = al[sel]
    dm = re.compile('|'.join(opt['drop_mats']), re.I) if opt.get('drop_mats') else None
    tex_, tl, ml = [], [], []
    for me in m.default_meshes(None):
        tex = m.textures[m.skins[0][me['material']]]
        if dm and dm.search(tex.split('/')[-1]): continue
        tri = me['tris']; s = side_of[tri]
        tri = tri[ok[tri].all(1) & (armw[tri].max(1) > 0.35) & (s[:, 0] == s[:, 1]) & (s[:, 0] == s[:, 2])]
        if len(tri):
            if tex not in tex_: tex_.append(tex)
            tl.append(tri); ml.append(np.full(len(tri), tex_.index(tex)))
    ff = opt.get('finger_fill', 0. if opt.get('claws') else 1.)
    for _ in range((2 if ff else 1) if opt.get('fill', 0.9) else 0): P = fill_grip(P, TW, np.vstack(tl), ids, os.path.join(os.path.dirname(cfg['hands_ref']), 'c_arms_%s.mdl' % ('chell' if it.get('sex') == 'female' else 'citizen')), opt.get('fill', 0.9), log, ff)      # twice: the smoothing takes some of the first pass away again
    if opt.get('wraps'): TW = even_weights(P, TW, np.vstack(tl), ids, opt['wraps'])
    P, UV, TW, tri, mat = clip(P, m.UV, TW, np.vstack(tl), np.concatenate(ml), along, opt.get('cut', -1.5))
    if opt.get('extend'): P, UV, TW, tri, mat = extend(P, UV, TW, tri, mat, T, ids, opt['extend'], log)
    # winding: the source's own, checked against its normals; the maps never mirror
    n0 = len(tri); lv = opt.get('subdivide', 1)
    P, N, UV, TW, mat = surface(P, UV, TW, tri, mat, opt.get('crease', 80.0), lv)
    log('   %d triangles, %d after %d split(s)' % (n0, len(P), lv))
    return {'P': P, 'N': N, 'UV': UV, 'W': TW, 'mat': mat, 'tex': tex_, 'ref': tm, 'S': S, 'T': T, 'slug': slug}


def corner_weights(w):
    """the three strongest bones of one corner, summing to 1"""
    top = [b for b in np.argsort(-w, kind='stable')[:3] if w[b] > 0.004]; s = w[top].sum()
    return [(int(b), float(w[b] / s)) for b in top]


# ---------------------------------------------------------------- pictures: the compiled model on Valve's view models
SHOTS = [('c_pistol:idle01', (.5, .5, 1, 1)), ('c_357:idle01', (.5, .5, 1, 1)), ('c_smg1:idle01', (.5, .5, 1, 1)), ('c_shotgun:idle01', (.5, .5, 1, 1)), ('c_grenade:idle01', (.5, .5, 1, 1)), ('c_superphyscannon:idle', (.4, .5, 1, 1)),
         ('c_arms:fists_idle_01', (0, .4, .5, 1)), ('c_arms:fists_right@0.25', (.6, .3, 1, 1)), ('c_arms:fists_left@0.3', (.1, .4, .6, 1)), ('c_arms:fists_uppercut@0.35', (.3, .1, .8, 1)), ('c_arms:seq_admire@0.5', (.05, .45, .45, 1)), ('c_arms:seq_admire@0.5', (.5, .45, 1, 1)),
         ('c_medkit:anim_idle', (.35, .4, 1, 1)), ('c_357:reload@0.4', (.35, .5, .9, 1)), ('c_crowbar:hitcenter1@0.25', (.55, .45, 1, 1)), ('c_toolgun:idle01', (.5, .4, 1, 1)), ('c_slam:throw_idle', (.2, .6, .9, 1))]


def view(name, mdl, root, path, mode=0, th=300, per_row=6, shots=SHOTS):
    """a sheet of the compiled hands in first person (gmodview's camera and light), cropped to where the hands are"""
    import gmodview as v
    from PIL import Image
    H = v.Model(mdl, [root]); w, h = 1440, 810; G = v.gpu(w * 2, h * 2); VP = v.eye(54.0, w, h); ts = []
    for sp, c in shots:
        X, W, lab = v.view_model(sp); A, _ = v.merge(H, W, X.a.low); it = [H.draw_item(A)] + ([X.draw_item(W)] if len(X.V) else [])
        im = G.draw(it, VP, np.array([-.5, .45, .75]), np.array([-.4, -.8, .1]), mode).resize((w, h), Image.LANCZOS).crop((int(c[0] * w), int(c[1] * h), int(c[2] * w), int(c[3] * h)))
        ts.append(v.label(im.resize((round(im.size[0] * th / im.size[1]), th), Image.LANCZOS), '%s  %s' % (name, lab)))
    rows = [ts[i:i + per_row] for i in range(0, len(ts), per_row)]; s = Image.new('RGB', (max(sum(t.size[0] + 3 for t in r) for r in rows), len(rows) * (th + 3)))
    for j, r in enumerate(rows):
        x = 0
        for t in r: s.paste(t, (x, j * (th + 3))); x += t.size[0] + 3
    s.save(path); return path


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('json'); ap.add_argument('--only'); ap.add_argument('--no-preview', action='store_true'); ap.add_argument('--no-write', action='store_true')
    ap.add_argument('--view-only', action='store_true', help='only draw the compiled hands again'); ap.add_argument('--shade', choices=['normals', 'clay', 'unlit', 'holes'])
    a = ap.parse_args()
    cfg = json.load(open(a.json, encoding='utf-8'))
    todo = a.only.split(',') if a.only else [m for p in cfg.get('packs', []) for m in p['members']]
    os.makedirs(os.path.join(cfg['out'], 'preview'), exist_ok=True); bad = 0
    for it in cfg['models']:
        if it['slug'] not in todo: continue
        slug = it['slug']; add = os.path.join(cfg['out'], 'addons', slug); mdl = os.path.join(add, 'models', 'weapons', 'c_arms_%s.mdl' % slug)
        print('==', slug, flush=True)
        if not a.view_only:
            d = convert(it, cfg)
            print('   triangles: ' + ', '.join('%s %d' % (t.split('/')[-1], (d['mat'] == k).sum()) for k, t in enumerate(d['tex'])), flush=True)
            if not a.no_write:
                print('  ', srcmdl_write.compile_hands(it, cfg, d), flush=True)
                p = srcmdl_write.check(mdl, cfg['hands_ref'], add); bad += len(p); print('   check: ' + ('; '.join(p) or 'ok'), flush=True)
        if not a.no_preview: print('  ', view(slug, mdl, add, os.path.join(cfg['out'], 'preview', slug + '_hands%s.png' % ('_' + a.shade if a.shade else '')), {'normals': 1, 'clay': 2, 'unlit': 3, 'holes': 4}.get(a.shade, 0)), flush=True)
    if bad: sys.exit('%d fault(s) found by the check' % bad)


if __name__ == '__main__':
    main()
