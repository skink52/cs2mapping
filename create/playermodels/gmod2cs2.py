"""Garry's Mod / Source 1 player model (ValveBiped skeleton) -> CS2 player model on the stock agent skeleton, so CS2's own
animation graph, hit boxes, ragdoll and weapon attachments work with it.

usage: python3 -I gmod2cs2.py <model.mdl> <slug> --roots <folder>[,<folder>...] --template <dir> --out <content addon>
                              [--skin N] [--bodygroup part=index ...] [--maxtex 2048] [--preview <dir>] [--report <json>]

  roots     folders holding models/ and materials/ (the extracted workshop item, plus any it depends on)
  template  a CS2 agent decompiled to ModelDoc with Source 2 Viewer and given ragdoll joints (docs/creation/models.md):
            <name>.vmdl, <name>_thirdperson_body.dmx, _firstperson_arms.dmx, _firstperson_sleeves.dmx, _tools_preview.dmx
  out       content addon root; writes models/player/gmod/<slug>/<slug>.vmdl + <slug>_body.dmx,
            models/player/gmod/shared/ (the template's first-person arms, sleeves, preview pose) and
            materials/models/player/gmod/<slug>/ (vmat + png)

How the mesh is moved: every ValveBiped bone is matched to a CS2 bone. The model keeps its own proportions (one uniform
scale, nothing stretched): each bone's piece of the mesh is only turned so the bone points the way the CS2 bone points
(GMod's reference pose -> CS2's A-pose) and stays joined to its parent at its own length. The uniform scale and offset are
fitted so the joints land as near CS2's as they can, feet on the floor; the report gives each joint's remaining offset.
A vertex weighted to several bones blends their turns. The forearm rolls gradually from elbow to wrist so the palm ends up
where CS2's palm is. Feet keep their soles flat. --fit is the older method (projects/cs21.6/tools/models.py's): pieces
stretched onto CS2's bone lengths and placed on CS2's joints.
Weights go to the matching CS2 bones (helper and jiggle bones follow their nearest mapped parent) and are spread over the
CS2 twist bones along the upper arms, forearms and thighs. Face flexes, jiggle bones, LODs and the GMod c_arms are dropped:
the first-person arms are the template's.
"""
import argparse, copy, json, os, re, shutil, sys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import dmx9
from dmx9 import Element
from srcmdl import SrcModel
import vtf

MODEL_DIR = 'models/player/gmod'
MAT_DIR = 'materials/models/player/gmod'


def quat_mat(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def rot_axis(u, a):
    u = u / np.linalg.norm(u); K = np.array([[0, -u[2], u[1]], [u[2], 0, -u[0]], [-u[1], u[0], 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K


def arc(a, b):
    """rotation taking unit vector a onto unit vector b by the shortest arc"""
    v = np.cross(a, b); c = float(np.dot(a, b))
    if c < -0.9999:
        ax = np.cross(a, [1, 0, 0]) if abs(a[0]) < 0.9 else np.cross(a, [0, 1, 0])
        ax /= np.linalg.norm(ax)
        return 2 * np.outer(ax, ax) - np.eye(3)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / (1 + c)


WRIST_BLEND = (3.0, 0.6)  # (u before the wrist where the blend starts, share of the forearm weight given to the hand at the wrist)
TORSO_RECENTRE = True     # move the upper torso back so the chest is centred on CS2's spine like a stock agent's
CHEST_WARN = 4.0          # warn when the chest front is this much (u) further forward than a stock agent's
HAND_WARN = 3.0           # warn when, in CS2's preview pose, the chest surface is this far (u) in front of a wrist (fine models: 0-1.6)
LIMB_WARN = 5.0           # warn when an arm/leg joint ends up this far (u) from CS2's: CS2 bends there, not at the model's joint (6 Nov: Leva at 5.4-6.0 u read as stretched thighs; was 6.0)
OWN_PARTS = ('leg_', 'ankle_', 'ball_')                     # own-joints mode: only the legs take the model's own joints
                                                             # (in game 6 Nov: own arms broke weapon poses, own neck stretched)
ARM_KEEP_HEIGHT = True   # own mode: arms keep the model's shoulder height (CS2's arm joints raised/lowered to it)
SHOULDER_BLEND = 7.0     # u: torso vertices this close to a snapped shoulder follow the arm's snap (fading out); 0 = off
# warp mode: how strongly each joint wants its full move onto CS2's joint (prefix match, first wins) and how stiff a bone is per unit length
WARP_PIVOT = {'finger': 40.0, 'hand': 40.0, 'arm_lower': 30.0, 'arm_upper': 20.0, 'ankle': 4.0, 'ball': 4.0, 'leg_lower': 30.0, 'leg_upper': 20.0,
              'pelvis': 20.0, 'spine_0': 3.0, 'spine_1': 1.0, 'spine_2': 1.0, 'spine_3': 2.0, 'clavicle': 1.0, 'neck_0': 0.3, 'head_0': 0.6, 'default': 1.0}
WARP_STIFF = 8.0
BACK_CLAVICLE = (0.0, 1.0)      # off: tried 0.8 on Robotnik (15 Dec 2026), no visible change. back_off_clavicle(): reach as a fraction of the shoulder half-width; how far above neck_0 (u)
WARP_FLOOR = 200.0      # CS2's ankles sit lower than most GMod models' (thick soles): following them down would sink the soles into the floor
TRANSLUCENT_TO_TEST = True   # translucent hair/lashes and near-binary alpha -> alpha test (CS2 draws translucent hair see-through)
HEAD_SNAP = False         # True: the head moves onto CS2's head joint (no sideways neck drag, ~4 u longer neck). Off: skink52 keeps the model's own head (6 Nov)
GMOD_PLAYER_COLOR = (0.24, 0.34, 0.41)   # GMod's default player colour (PlayerColor proxy), baked into tint-masked textures
HEAD_HITBOX_MIN = 1.0      # a head this close to a stock agent's keeps the stock head/neck hit boxes exactly (skink52, 6 Nov)
HEAD_HITBOX_MAX_NOHEAD = 12.0  # no head mesh (B2 droid): the head hit box may move this far onto the top of the body
HEAD_TOP_BAND = 8.0          # ... taken as the top 8 u of the mesh within 8 u of the centre line
HEAD_HITBOX_MAX = 5.0     # the head (and half of the neck) hit box moves at most this far (u) onto the model's head
FINGER_WARN = 1.8         # warn when finger segments' skin centres sit this far (median, u) off their CS2 bones (fine 0.4-1.7, old pivot bug ~2)
JOINT_SOFTEN = (2.5, 0.5)  # hard-skinned elbows/knees: within 2.5 u of the joint, up to half the weight goes to the other side
TWIST_STEP = 0.34         # split limb triangles whose twist changes more than this (0..1 of the chain) along an edge; 0 = off
SPINE_BEND = 0.5        # share of the spine/neck bones' turn onto CS2's spine that is applied


def partial(R, f):
    """the rotation R scaled to the fraction f of its angle"""
    ang = np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1))
    if ang < 1e-6: return np.eye(3)
    ax = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]]) / (2 * np.sin(ang))
    return rot_axis(ax, ang * f)


def frame(p, s):
    x = p / np.linalg.norm(p); z = np.cross(x, s); z /= np.linalg.norm(z); y = np.cross(z, x)
    return np.stack([x, y, z], 1)


def unit(v): return v / (np.linalg.norm(v) or 1.0)


# ---------------------------------------------------------------- the template (CS2 skeleton in its bind pose)
class Template:
    def __init__(self, d):
        files = os.listdir(d)
        self.dir = d
        self.file = lambda sfx: os.path.join(d, next(f for f in files if f.endswith(sfx)))
        self.vmdl, self.body = self.file('.vmdl'), self.file('_thirdperson_body.dmx')
        dm = dmx9.DMX.load(self.body)
        self.joints = [j.name for j in dm.root['skeleton']['jointList'] if j.type == 'DmeJoint']
        self.W = self.joint_world(dm)
        self.parent, self.order = {}, []
        def walk(j, p):
            self.parent[j.name] = p; self.order.append(j.name)
            for c in j['children'] or []:
                if c.type == 'DmeJoint': walk(c, j.name)
        for c in dm.root['skeleton']['children']:
            if c.type == 'DmeJoint': walk(c, None)

    @staticmethod
    def joint_world(dm, pose=None):
        W = {}
        def walk(j, R, t):
            tr = j['transform']; p = (pose or {}).get(j.name, {})
            R2 = R @ quat_mat(p.get('orientation', tr['orientation'])); t2 = R @ np.array(p.get('position', tr['position'])) + t
            W[j.name] = (R2, t2)
            for c in j['children'] or []:
                if c.type == 'DmeJoint': walk(c, R2, t2)
        for c in dm.root['skeleton']['children']:
            if c.type == 'DmeJoint': walk(c, np.eye(3), np.zeros(3))
        return W

    def J(self, n): return self.W[n][1]

    def mesh(self):
        """the template's own body mesh (a stock-agent-shaped body): positions and per-vertex [(joint, weight)]"""
        if not hasattr(self, '_mesh'):
            dm = dmx9.DMX.load(self.body)
            vd = [e for e in dm.elements if e.type == 'DmeMesh'][0]['currentState']
            names = [j.name for j in dm.root['skeleton']['jointList']]
            P = np.array(vd['position$0']); jc = vd['jointCount']
            w = np.array(vd['blendweights$0']).reshape(-1, jc); ix = np.array(vd['blendindices$0']).reshape(-1, jc)
            pi = np.array(vd['position$0Indices'])        # weights are per position in this DMX
            Wt = [[(names[ix[i, k]], float(w[i, k])) for k in range(jc) if w[i, k] > 0] for i in range(len(P))]
            self._mesh = (P, Wt)
        return self._mesh

    def chest(self, V=None):
        """(front, back, centre) x of the chest relative to spine_2, measured between spine_2 and spine_3 + 2 u, |y| < 5"""
        if V is None: V = self.mesh()[0]
        z0, z1 = self.J('spine_2')[2], self.J('spine_3')[2] + 2
        sel = (V[:, 2] > z0) & (V[:, 2] < z1) & (np.abs(V[:, 1]) < 5)
        x = V[sel, 0] - self.J('spine_2')[0]
        if not len(x): return None                      # no mesh at chest height near the centre line (FragTrap, Hollow Knight's vessel)
        return float(x.max()), float(x.min()), float((x.max() + x.min()) / 2) + float(self.J('spine_2')[0])

    def hands_in_torso(self, V, W):
        """in the template's preview pose: how far the torso's front surface lies ahead of each hand joint at the hand's height
        (u; the stock agent body gives the baseline). Larger = the hand sits deeper in the chest."""
        Wp = self.preview_pose()
        Q = np.zeros_like(V); torso = np.zeros(len(V), bool)
        for i, w in enumerate(W):
            tot = sum(x for _, x in w) or 1
            for j, x in w:
                Rb, tb = self.W[j]; Rp, tp = Wp[j]
                Q[i] += x / tot * (Rp @ (Rb.T @ (V[i] - tb)) + tp)
            torso[i] = sum(x for j, x in w if j.startswith(('spine', 'pelvis', 'neck'))) / tot > 0.7
        out = {}
        for s in 'LR':
            h = Wp['hand_' + s][1]
            near = torso & (np.abs(Q[:, 2] - h[2]) < 2) & (np.abs(Q[:, 1] - h[1]) < 2)
            out[s] = round(float((Q[near, 0] - h[0]).max()), 2) if near.any() else None
        return out

    def preview_pose(self):
        """world transforms in the template's tools_preview pose (first frame)"""
        tp = dmx9.DMX.load(self.file('_tools_preview.dmx'))
        pose = {}
        for ch in (e for e in tp.elements if e.type == 'DmeChannel'):
            el, at, log = ch['toElement'], ch['toAttribute'], ch['log']
            if el is None or log is None or at not in ('position', 'orientation'): continue
            lay = log['layers'][0]
            if lay['values']: pose.setdefault(el.name, {})[at] = lay['values'][0]
        return self.joint_world(dmx9.DMX.load(self.body), pose)


def own_template(t, own):
    """a copy of the template whose joints sit at the model's own joints (own: {CS2 joint: position}), CS2's bind orientations
    kept (CS2's animations rotate bones: in game on 6 Nov 2026 a model kept its own bone lengths). Twist bones are spread along
    their limb; other unmapped joints (eyes, weapon, jiggle) move with their parent."""
    ot = copy.copy(t); ot.stock = t; W = {}
    seg = {}
    for base, chain in TWIST.items():
        for x in chain[1:]: seg[x] = (base, TWIST_END[base])
    for j in t.order:
        Rt, tt = t.W[j]
        if j in own: pos = np.asarray(own[j], float)
        elif j in seg and seg[j][0] in W and seg[j][1] in own:
            a, b = seg[j]
            f = np.linalg.norm(tt - t.J(a)) / max(1e-6, np.linalg.norm(t.J(b) - t.J(a)))
            pos = W[a][1] + f * (np.asarray(own[b]) - W[a][1])
        elif t.parent[j] is not None: pos = W[t.parent[j]][1] + (tt - t.J(t.parent[j]))
        else: pos = tt
        W[j] = (Rt, pos)
    ot.W = W
    def preview_pose():
        Wt = t.preview_pose(); P = {}
        for j in t.order:
            Rp, tp = Wt[j]; Rb, tb = W[j]; p = t.parent[j]
            if p is None: P[j] = (Rp, tp + Rp @ (t.W[j][0].T @ (tb - t.W[j][1])))
            else: P[j] = (Rp, P[p][0] @ (W[p][0].T @ (tb - W[p][1])) + P[p][1])
        return P
    ot.preview_pose = preview_pose
    return ot


# ---------------------------------------------------------------- ValveBiped -> CS2
FINGERS = {0: 'thumb', 1: 'index', 2: 'middle', 3: 'ring', 4: 'pinky'}


def bone_map():
    """ValveBiped short name (after 'bip01_', lower case) -> CS2 bone"""
    m = {'pelvis': 'pelvis', 'spine': 'spine_0', 'spine1': 'spine_1', 'spine2': 'spine_2', 'spine3': 'spine_2', 'spine4': 'spine_3',
         'neck1': 'neck_0', 'neck': 'neck_0', 'head1': 'head_0', 'head': 'head_0'}
    for s in 'LR':
        l = s.lower()
        m.update({f'{l}_clavicle': f'clavicle_{s}', f'{l}_upperarm': f'arm_upper_{s}', f'{l}_forearm': f'arm_lower_{s}',
                  f'{l}_hand': f'hand_{s}', f'{l}_thigh': f'leg_upper_{s}', f'{l}_calf': f'leg_lower_{s}',
                  f'{l}_foot': f'ankle_{s}', f'{l}_toe0': f'ball_{s}'})
        for f, fn in FINGERS.items():
            for k, suf in enumerate(('', '1', '2')):
                m[f'{l}_finger{f}{suf}'] = f'finger_{fn}_{k}_{s}'
    return m


VB2CS = bone_map()
# CS:GO-rigged ports (eminem/css, bms) skin hands and fingers to CS:GO's own bone names next to a ValveBiped skeleton: those
# ride the matching ValveBiped piece (t_phoenix_orange: "hands not on arms, floating next to hips", skink52 16 Dec 2026)
CSGO2VB = {}
for _k, _v in VB2CS.items(): CSGO2VB.setdefault(_v, _k)
CSGO2VB.update({'spine_2': 'spine2', 'neck_0': 'neck1', 'head_0': 'head1', 'head_0_twist': 'head1'})
for _s in 'LR':
    _l = _s.lower()
    CSGO2VB.update({f'arm_upper_{_s}_twist': f'{_l}_upperarm', f'arm_upper_{_s}_twist1': f'{_l}_upperarm', f'arm_lower_{_s}_twist': f'{_l}_forearm',
                    f'arm_lower_{_s}_twist1': f'{_l}_forearm', f'leg_upper_{_s}_twist': f'{_l}_thigh', f'leg_upper_{_s}_twist1': f'{_l}_thigh',
                    f'weapon_hand_{_s}': f'{_l}_hand', f'{_l}foot_lock': f'{_l}_foot'})
    for _f in ('thumb', 'index', 'middle', 'ring', 'pinky'): CSGO2VB[f'finger_{_f}_meta_{_s}'] = f'{_l}_hand'; CSGO2VB[f'finger_{_f}_{_s}_end'] = f'{_l}_hand'
CSGO2VB = {k.lower(): v for k, v in CSGO2VB.items()}
VB_UP = {f'{l}_{a}': f'{l}_{b}' for l in 'lr' for a, b in (('hand', 'forearm'), ('forearm', 'upperarm'), ('upperarm', 'clavicle'), ('foot', 'calf'), ('toe0', 'foot'))}
VB_UP.update({f'{l}_finger{f}{x}': f'{l}_hand' for l in 'lr' for f in range(5) for x in ('', '1', '2')})
# helper bones some GMod models carry: which main bone's piece they move with
HELPERS = [(r'_(l|r)_(bicep|shoulder|deltoid)', '{s}_upperarm'), (r'_(l|r)_(elbow|ulna|wrist|forearm_twist)', '{s}_forearm'),
           (r'_(l|r)_trapezius', '{s}_clavicle'), (r'_(l|r)_(knee|quad)', '{s}_thigh')]
TWIST = {f'{b}_{s}': [f'{b}_{s}', f'{b}_{s}_TWIST', f'{b}_{s}_TWIST1'] for s in 'LR' for b in ('arm_upper', 'arm_lower', 'leg_upper')}
TWIST_END = {f'arm_upper_{s}': f'arm_lower_{s}' for s in 'LR'}
TWIST_END.update({f'arm_lower_{s}': f'hand_{s}' for s in 'LR'}); TWIST_END.update({f'leg_upper_{s}': f'leg_lower_{s}' for s in 'LR'})


def helper_cs(s):
    """the CS2 joint of a helper bone's main bone (l_ulna -> arm_lower_L), or None"""
    for pat, main in HELPERS:
        mm = re.search(pat, '_' + (s or ''))
        if mm: return VB2CS.get(main.format(s=mm.group(1)))
    return None


def short(name):
    n = name.lower()
    i = n.find('bip01_')
    return n[i + 6:] if i >= 0 else None


class Converter:
    def __init__(self, mdl, tpl, log=print):
        self.m, self.t, self.log = mdl, tpl, log
        self.names = [b['name'] for b in mdl.bones]
        low = [short(n) for n in self.names]
        # a helper bone named for the wrong side (Jean Grey X2: her right ulna is "L_Ulna", the left one "L_Ulna.001"; skink52:
        # "right arm near elbow stretches back super far", 16 Dec 2026): helpers take the side they sit on
        if 'l_upperarm' in low and 'r_upperarm' in low:
            pos = lambda i: np.asarray(mdl.bones[i]['world'])[:3, 3]
            pl, pr = pos(low.index('l_upperarm')), pos(low.index('r_upperarm')); ax = pl - pr; mid = (pl + pr) / 2
            for i, sh in enumerate(low):
                mm = re.match(r'([lr])_(.*)', sh or '')
                if not mm or sh in VB2CS: continue
                d = float((pos(i) - mid) @ ax) / max(float(ax @ ax) ** 0.5, 1e-6)
                if (mm.group(1) == 'l' and d < -2) or (mm.group(1) == 'r' and d > 2):
                    o = 'r' if mm.group(1) == 'l' else 'l'; n = self.names[i]; k = n.lower().find('bip01_') + 6
                    self.names[i] = n[:k] + (o.upper() if n[k].isupper() else o) + n[k + 1:]
                    low[i] = short(self.names[i])
        for l in 'lr':        # CS:GO-rigged ports with no ValveBiped hand (t_phoenix_orange's left): the wrist helper is the hand
            if f'{l}_hand' not in low and f'{l}_wrist' in low:
                i = low.index(f'{l}_wrist'); self.names[i] = self.names[i][:-len('wrist')] + 'Hand'
        self.idx = {}
        for i, n in enumerate(self.names):
            s = short(n)
            if s and s not in self.idx: self.idx[s] = i
        missing = [k for k in ('pelvis', 'l_thigh', 'r_thigh', 'l_upperarm', 'r_upperarm', 'head1') if k not in self.idx and not (k == 'head1' and 'head' in self.idx)]
        if missing: raise ValueError('not a ValveBiped player model (missing %s)' % ', '.join(missing))
        if 'head1' not in self.idx: self.idx['head1'] = self.idx['head']
        if 'neck1' not in self.idx and 'neck' in self.idx: self.idx['neck1'] = self.idx['neck']
        self.orient()

    # -------------------------------------------------- source skeleton, turned to face +X with the floor at z = 0
    def orient(self):
        m = self.m
        T = np.array([b['world'][:, 3] for b in m.bones])
        f = np.zeros(3)
        for s in 'lr':
            if f'{s}_toe0' in self.idx and f'{s}_foot' in self.idx: f += T[self.idx[f'{s}_toe0']] - T[self.idx[f'{s}_foot']]
        if np.hypot(f[0], f[1]) < 1e-3:      # no toes: thighs left-right, forward is up x left
            lr = T[self.idx['l_thigh']] - T[self.idx['r_thigh']]; f = np.cross(lr, [0, 0, 1.])
        a = np.arctan2(f[1], f[0])
        self.G = rot_axis(np.array([0, 0, 1.]), -a)
        self.yaw_deg = float(np.degrees(a))
        self.T = T @ self.G.T
        self.Rb = [self.G @ b['world'][:, :3] for b in m.bones]
        self.floor = float((m.V @ self.G.T)[:, 2].min())
        self.T[:, 2] -= self.floor
        self.height_head = float(self.T[self.idx['head1'], 2])
        self.height = float((m.V @ self.G.T)[:, 2].max() - self.floor)

    def S(self, n): return self.T[self.idx[n]]
    def has(self, n): return n in self.idx

    # -------------------------------------------------- per source bone: how its piece moves
    def transforms(self, mode='rigid'):
        """rigid (default): pieces keep their own lengths and shape; fit: pieces stretched onto CS2's bone lengths (old method)"""
        self.mode = mode
        if mode == 'own': return self.transforms_rigid(own=True)
        if mode in ('ownall', 'ownarms', 'gmod', 'warp'):
            self.own_all = True; self.cs2_arms = mode == 'ownarms'
            self.keep_clavicle = mode in ('gmod', 'warp')     # shoulders as modelled (the clavicle isn't turned to CS2's)
            self.warp = mode == 'warp'
            return self.transforms_rigid(own=True)
        return self.transforms_rigid() if mode == 'rigid' else self.transforms_fit()

    def rotations(self, spine=False):
        """per mapped source bone: the rotation that turns its piece from GMod's reference pose into CS2's bind pose.
        spine=False keeps pelvis, spine, neck and head upright as modelled."""
        J = self.t.J
        R = {'pelvis': np.eye(3)}
        tw = {}
        self.unaligned_hands = []
        def d(a, b): return unit(self.S(b) - self.S(a))
        chain = [n for n in ('spine', 'spine1', 'spine2', 'spine3', 'spine4', 'neck1', 'head1') if self.has(n)]
        for n in chain: R[n] = np.eye(3)
        if spine:
            for a, b in zip(chain, chain[1:]): R[a] = partial(arc(d(a, b), unit(J(VB2CS[b]) - J(VB2CS[a]))), SPINE_BEND)
        for s in 'LR':
            l = s.lower()
            for a, b, ca, cb in ((f'{l}_clavicle', f'{l}_upperarm', f'clavicle_{s}', f'arm_upper_{s}'),
                                 (f'{l}_upperarm', f'{l}_forearm', f'arm_upper_{s}', f'arm_lower_{s}'),
                                 (f'{l}_forearm', f'{l}_hand', f'arm_lower_{s}', f'hand_{s}'),
                                 (f'{l}_thigh', f'{l}_calf', f'leg_upper_{s}', f'leg_lower_{s}'),
                                 (f'{l}_calf', f'{l}_foot', f'leg_lower_{s}', f'ankle_{s}')):
                if self.has(a) and self.has(b):
                    # gmod mode: the clavicle stays as modelled. Turning it onto CS2's clavicle direction raised or dropped the
                    # shoulders (Lara's sloped, Agent Smith's hunched: skink52 in game, 15 Dec 2026); CS2's animations turn it
                    # about its own joint either way.
                    R[a] = np.eye(3) if (a.endswith('_clavicle') and getattr(self, 'keep_clavicle', False)) else arc(d(a, b), unit(J(cb) - J(ca)))
            outer = next((k for k in (4, 3, 2) if self.has(f'{l}_finger{k}')), None)   # 3-finger rigs have no ring/pinky
            have_f = self.has(f'{l}_finger1') and outer is not None
            latcs = J(f'finger_index_0_{s}') - J('finger_%s_0_%s' % (FINGERS.get(outer, 'pinky'), s))
            if not have_f: self.unaligned_hands.append(s)
            if have_f:
                lat16 = self.S(f'{l}_finger1') - self.S(f'{l}_finger{outer}')
                mid = f'{l}_finger2' if self.has(f'{l}_finger2') else f'{l}_finger1'
                mcs = 'finger_middle_0_' + s if mid.endswith('2') else 'finger_index_0_' + s
                if self.has(f'{l}_hand'):
                    R[f'{l}_hand'] = frame(J(mcs) - J('hand_' + s), latcs) @ frame(self.S(mid) - self.S(f'{l}_hand'), lat16).T
                if f'{l}_forearm' in R:      # forearm roll spread from elbow (none) to wrist (the hand's)
                    ucs = unit(J(f'hand_{s}') - J(f'arm_lower_{s}'))
                    a1 = R[f'{l}_forearm'] @ lat16; a1 -= ucs * (a1 @ ucs); a2 = latcs - ucs * (latcs @ ucs)
                    if np.linalg.norm(a1) > 1e-6 and np.linalg.norm(a2) > 1e-6:
                        a1, a2 = unit(a1), unit(a2)
                        tw[f'{l}_forearm'] = (ucs, float(np.arctan2(np.cross(a1, a2) @ ucs, a1 @ a2)), d(f'{l}_forearm', f'{l}_hand'),
                                              float(np.linalg.norm(self.S(f'{l}_hand') - self.S(f'{l}_forearm'))))
                palm16 = np.cross(self.S(mid) - self.S(f'{l}_hand'), lat16)
                palmcs = np.cross(J('finger_middle_0_' + s) - J('hand_' + s), latcs)
                for f, fn in FINGERS.items():
                    sec16, seccs = (palm16, palmcs) if f == 0 else (lat16, latcs)
                    bones = [f'{l}_finger{f}', f'{l}_finger{f}1', f'{l}_finger{f}2']
                    cs = [f'finger_{fn}_{k}_{s}' for k in range(3)]
                    for k in range(2):
                        if self.has(bones[k]) and self.has(bones[k + 1]):
                            R[bones[k]] = frame(J(cs[k + 1]) - J(cs[k]), seccs) @ frame(self.S(bones[k + 1]) - self.S(bones[k]), sec16).T
                    for k in (1, 2):
                        if self.has(bones[k]) and bones[k] not in R and bones[k - 1] in R: R[bones[k]] = R[bones[k - 1]]
            elif self.has(f'{l}_hand') and f'{l}_forearm' in R:
                R[f'{l}_hand'] = R[f'{l}_forearm']
            if self.has(f'{l}_foot'):        # feet only turn about Z, so soles stay flat
                toe = self.S(f'{l}_toe0') if self.has(f'{l}_toe0') else self.S(f'{l}_foot') + np.array([4., 0, 0])
                h16 = toe - self.S(f'{l}_foot'); hcs = J(f'ball_{s}') - J(f'ankle_{s}'); h16[2] = hcs[2] = 0
                R[f'{l}_foot'] = arc(unit(h16), unit(hcs))
                if self.has(f'{l}_toe0'): R[f'{l}_toe0'] = R[f'{l}_foot']
        return R, tw

    def transforms_rigid(self, own=False):
        """Each piece only turns; it stays joined to its parent at its own length (forward kinematics down the model's own
        skeleton). One uniform scale (least squares over the main joints) and a horizontal offset are fitted so the joints land as
        near CS2's as they can; the feet stay on the floor. self.joint_offsets: distance from each CS2 joint after the fit."""
        J = self.t.J
        R, tw = self.rotations()
        order = [i for i, n in enumerate(self.names) if short(n) in R]
        def fk(sc):
            tr = {}
            for i in order:
                n = short(self.names[i])
                if n in tr: continue
                p = self.m.bones[i]['parent']
                while p >= 0 and short(self.names[p]) not in tr: p = self.m.bones[p]['parent']
                if p < 0: pcs = self.S(n) * sc
                else:
                    pt = tr[short(self.names[p])]
                    pcs = ((self.S(n) - pt['p16']) * sc) @ pt['R'].T + pt['pcs']
                tr[n] = dict(p16=self.S(n), pcs=pcs, R=R[n], axis=None, along=sc)
                if n in tw:
                    ax, ang, u16, L = tw[n]; tr[n].update(twist=(ax, ang), tw_u16=u16, len16=L)
            return tr
        fit = [n for n in R if n in VB2CS and 'finger' not in n and 'toe' not in n and n in self.idx]
        Q = np.array([fk(1.0)[n]['pcs'] for n in fit]); P = np.array([J(VB2CS[n]) for n in fit])
        Qc, Pc = Q - Q.mean(0), P - P.mean(0)
        sc = float((Qc * Pc).sum() / (Qc * Qc).sum())           # least-squares uniform scale
        if getattr(self, 'warp', False):     # warp: the feet stay on the floor, so heights are fitted from the floor (z not centred)
            Qf, Pf = Qc.copy(), Pc.copy(); Qf[:, 2], Pf[:, 2] = Q[:, 2], P[:, 2]
            sc = float((Qf * Pf).sum() / (Qf * Qf).sum())
        if getattr(self, 'fixed_scale', None): sc = float(self.fixed_scale)       # catalog "scale": the model's own size kept
        own_all = getattr(self, 'own_all', False)
        tr = fk(sc)
        Qs = np.array([tr[n]['pcs'] for n in fit]); off = (P - Qs).mean(0)
        off[2] = 0.0                                             # feet stay on the floor
        for t in tr.values(): t['pcs'] = t['pcs'] + off
        # Arms and hands must sit on CS2's own pivots: finger bones are ~1.5 u long, so a hand 2-3 u off its CS2 bones is
        # wrung apart as soon as CS2 curls the fingers. Each arm moves as one rigid piece so the shoulder sits on CS2's;
        # then the hand (with its fingers) goes onto CS2's wrist, uniformly sized to CS2's palm. The forearm takes the
        # small difference (its wrist end follows the hand by the skin weights).
        parent = {}
        for i in order:
            n = short(self.names[i]); p = self.m.bones[i]['parent']
            while p >= 0 and short(self.names[p]) not in tr: p = self.m.bones[p]['parent']
            parent[n] = short(self.names[p]) if p >= 0 else None
        def subtree(root):
            out = []
            for n in tr:
                q = n
                while q is not None and q != root: q = parent.get(q)
                if q == root: out.append(n)
            return out
        # Torso depth: GMod chests sit 2-3.5 u further forward on the spine than a stock agent's, which puts CS2's hand poses
        # inside them. The upper torso moves back as one piece until its chest is centred on CS2's spine like the agent's
        # (spine1 half way, so the waist shears gradually); legs stay put, arms are re-seated on the shoulders below.
        self.chest_shift = 0.0
        top = next((n for n in ('spine2', 'spine3', 'spine4') if n in tr), None)
        if top and TORSO_RECENTRE and not own_all:
            lo, hi = sorted((self.S(top)[2], self.S('spine4' if 'spine4' in tr else top)[2] + 2 / sc))
            V0 = self.m.V @ self.G.T; V0[:, 2] -= self.floor
            sel = (V0[:, 2] > lo) & (V0[:, 2] < hi) & (np.abs(V0[:, 1] - self.S(top)[1]) < 5 / sc)
            if sel.sum() > 10:
                x = self.move(V0[sel], tr[top], sc)[:, 0]
                self.chest_shift = float(self.t.chest()[2] - (x.max() + x.min()) / 2)
                dx = np.array([self.chest_shift, 0, 0])
                for n in subtree(top): tr[n]['pcs'] = tr[n]['pcs'] + dx
                if 'spine1' in tr and top != 'spine1': tr['spine1']['pcs'] = tr['spine1']['pcs'] + dx / 2
        self.hand_scale = {}; self.arm_snap = {}; self.arm_lift = {}
        for s in 'LR':                           # arms and hands on CS2's pivots in every mode (own joints too: CS2's weapon
                                                 # poses are built for an agent's shoulders; own arm joints put the hands off the gun)
            l = s.lower()
            root = f'{l}_clavicle' if f'{l}_clavicle' in tr else f'{l}_upperarm'
            if f'{l}_upperarm' not in tr or (own_all and not self.cs2_arms): continue      # ownall: arms stay on the model's own joints
            d = J(f'arm_upper_{s}') - tr[f'{l}_upperarm']['pcs']
            lift = np.array([0.0, 0.0, -d[2]]) if (own and ARM_KEEP_HEIGHT) else np.zeros(3)   # own: keep the model's shoulder height
            d = d + lift; self.arm_lift[s] = lift
            for n in subtree(root): tr[n]['pcs'] = tr[n]['pcs'] + d; tr[n]['arm'] = s
            self.arm_snap[s] = (J(f'arm_upper_{s}') + lift, d.copy())
            h = f'{l}_hand'
            if h not in tr: continue
            k = 1.0
            mid = next((f for f in (f'{l}_finger2', f'{l}_finger1') if f in tr), None)
            if mid:
                mcs = 'finger_middle_0_' + s if mid.endswith('2') else 'finger_index_0_' + s
                k = float(np.clip(np.linalg.norm(J(mcs) - J('hand_' + s)) / max(1e-6, np.linalg.norm(tr[mid]['pcs'] - tr[h]['pcs'])), 0.8, 1.25))
            hp = tr[h]['pcs'].copy()
            for n in subtree(h):
                tr[n]['pcs'] = J('hand_' + s) + lift + (tr[n]['pcs'] - hp) * k
                tr[n]['along'] = sc * k
            self.hand_scale[s] = round(k, 3)
        # Head on CS2's head joint (6 Nov): GMod heads pivot ~4 u below CS2's head_0 (shorter HL2 necks). CS2's poses turn and
        # tilt the head about head_0, so a head left low swings sideways about a pivot above it and drags the neck. The head
        # moves rigidly onto head_0 (the neck joint half as far: the neck lengthens evenly); the stock head hit box then fits.
        self.head_snap = 0.0
        if HEAD_SNAP and 'head1' in tr and not own:
            d = J('head_0') - tr['head1']['pcs']
            self.head_snap = round(float(np.linalg.norm(d)), 2)
            for n in subtree('head1'): tr[n]['pcs'] = tr[n]['pcs'] + d
            if 'neck1' in tr: tr['neck1']['pcs'] = tr['neck1']['pcs'] + d / 2
        self.girth = sc
        self.joint_offsets = {VB2CS[n]: round(float(np.linalg.norm(tr[n]['pcs'] - J(VB2CS[n]))), 2) for n in fit}
        if own:
            self.own_joints = {}
            for n in tr:
                cs = VB2CS.get(n)
                if cs and cs not in self.own_joints and (own_all or cs.startswith(OWN_PARTS)): self.own_joints[cs] = tr[n]['pcs'].copy()
            for s, lift in self.arm_lift.items():       # the arm chain: CS2's joints, at the model's shoulder height
                if not lift.any() and not getattr(self, 'cs2_arms', False): continue
                for j in self.t.joints:
                    if j.endswith('_' + s) and j.startswith(('clavicle', 'arm_upper', 'arm_lower', 'hand', 'finger', 'weapon_hand')):
                        self.own_joints[j] = J(j) + lift
        return self._assign(tr)

    def transforms_fit(self):
        J = self.t.J
        g = J('head_0')[2] / self.height_head            # across-the-bone scale (height ratio)
        self.girth = g
        tr = {}
        hip16 = (self.S('l_thigh') + self.S('r_thigh')) / 2; hipcs = (J('leg_upper_L') + J('leg_upper_R')) / 2
        tr['pelvis'] = dict(p16=hip16, pcs=hipcs, R=np.eye(3), axis=None, along=g)

        def seg(a, b, ca, cb, R=None):
            if not (self.has(a) and self.has(b)): return False
            d16 = self.S(b) - self.S(a); dcs = J(cb) - J(ca)
            L16, Lcs = np.linalg.norm(d16), np.linalg.norm(dcs)
            if L16 < 1e-4: return False
            u16, ucs = d16 / L16, dcs / Lcs
            tr[a] = dict(p16=self.S(a), pcs=J(ca), R=arc(u16, ucs) if R is None else R(u16, ucs), axis=u16,
                         along=float(np.clip(Lcs / L16, 0.6, 1.8)), len16=L16)
            return True

        def inherit(n, parent, cs):
            if self.has(n) and parent in tr:
                p = tr[parent]; tr[n] = dict(p16=self.S(n), pcs=J(cs), R=p['R'], axis=None, along=g)

        # spine and neck: chain through whichever spine bones the model has
        chain = [n for n in ('spine', 'spine1', 'spine2', 'spine3', 'spine4', 'neck1', 'head1') if self.has(n)]
        if 'spine3' in chain and 'spine4' in chain: chain.remove('spine3')
        # (only part of each spine/neck bend is applied: the full turn hunches the back and tips the face up; the pieces
        #  still hang from the CS2 joints, so the weights line up)
        for a, b in zip(chain, chain[1:]):
            seg(a, b, VB2CS[a], VB2CS[b], R=lambda u16, ucs: partial(arc(u16, ucs), SPINE_BEND))
        # the head stays level, facing forward, on CS2's head joint
        if self.has('head1'): tr['head1'] = dict(p16=self.S('head1'), pcs=J('head_0'), R=np.eye(3), axis=None, along=g)
        for s in 'LR':
            l = s.lower()
            seg(f'{l}_clavicle', f'{l}_upperarm', f'clavicle_{s}', f'arm_upper_{s}')
            seg(f'{l}_upperarm', f'{l}_forearm', f'arm_upper_{s}', f'arm_lower_{s}')
            seg(f'{l}_thigh', f'{l}_calf', f'leg_upper_{s}', f'leg_lower_{s}')
            seg(f'{l}_calf', f'{l}_foot', f'leg_lower_{s}', f'ankle_{s}')
            # hand: the palm turned so index and pinky knuckles sit where CS2's do
            outer = next((k for k in (4, 3, 2) if self.has(f'{l}_finger{k}')), None)
            have_f = self.has(f'{l}_finger1') and outer is not None
            lat16 = self.S(f'{l}_finger1') - self.S(f'{l}_finger{outer}') if have_f else None
            latcs = J(f'finger_index_0_{s}') - J('finger_%s_0_%s' % (FINGERS.get(outer, 'pinky'), s))
            mid = f'{l}_finger2' if self.has(f'{l}_finger2') else (f'{l}_finger1' if self.has(f'{l}_finger1') else None)
            if mid and have_f and self.has(f'{l}_hand'):
                seg(f'{l}_hand', mid, f'hand_{s}', 'finger_middle_0_' + s if mid.endswith('2') else 'finger_index_0_' + s,
                    R=lambda u16, ucs: frame(ucs, latcs) @ frame(u16, lat16).T)
            elif self.has(f'{l}_hand') and f'{l}_forearm' in tr:
                inherit(f'{l}_hand', f'{l}_forearm', f'hand_{s}')
            # forearm: straight onto CS2's forearm, then twisted from elbow (0) to wrist (full) to meet the hand's roll
            if seg(f'{l}_forearm', f'{l}_hand', f'arm_lower_{s}', f'hand_{s}') and have_f:
                t = tr[f'{l}_forearm']; ucs = unit(J(f'hand_{s}') - J(f'arm_lower_{s}'))
                a1 = t['R'] @ lat16; a1 -= ucs * (a1 @ ucs); a2 = latcs - ucs * (latcs @ ucs)
                if np.linalg.norm(a1) > 1e-6 and np.linalg.norm(a2) > 1e-6:
                    a1, a2 = unit(a1), unit(a2)
                    t['twist'] = (ucs, float(np.arctan2(np.cross(a1, a2) @ ucs, a1 @ a2)))
            # fingers: each piece along its CS2 bone, rolled with the palm (the thumb with the palm's normal)
            if have_f:
                palm16 = np.cross(self.S(mid) - self.S(f'{l}_hand'), lat16) if mid else lat16
                palmcs = np.cross(J('finger_middle_0_' + s) - J('hand_' + s), latcs)
                for f, fn in FINGERS.items():
                    sec16, seccs = (palm16, palmcs) if f == 0 else (lat16, latcs)
                    bones = [f'{l}_finger{f}', f'{l}_finger{f}1', f'{l}_finger{f}2']
                    cs = [f'finger_{fn}_{k}_{s}' for k in range(3)]
                    for k in range(2):
                        seg(bones[k], bones[k + 1], cs[k], cs[k + 1], R=lambda u16, ucs: frame(ucs, seccs) @ frame(u16, sec16).T)
                    if bones[1] in tr: inherit(bones[2], bones[1], cs[2])
                    elif bones[0] in tr: inherit(bones[1], bones[0], cs[1])
            # feet: the sole stays flat on the floor; the foot only turns to point where CS2's foot points
            if self.has(f'{l}_foot'):
                toe = self.S(f'{l}_toe0') if self.has(f'{l}_toe0') else self.S(f'{l}_foot') + np.array([4., 0, 0])
                h16 = toe - self.S(f'{l}_foot'); hcs = J(f'ball_{s}') - J(f'ankle_{s}')
                h16[2] = hcs[2] = 0
                pcs = J(f'ankle_{s}').copy(); pcs[2] = self.S(f'{l}_foot')[2] * g
                tr[f'{l}_foot'] = dict(p16=self.S(f'{l}_foot'), pcs=pcs, R=arc(unit(h16), unit(hcs)), axis=None, along=g)
                if self.has(f'{l}_toe0'): tr[f'{l}_toe0'] = tr[f'{l}_foot']
        return self._assign(tr)

    def _assign(self, tr):
        """every source bone: its own piece, a helper's main bone, or the nearest parent that has one"""
        self.tr_by_bone, self.cs_by_bone, self.unknown = [], [], []
        for i, n in enumerate(self.names):
            s = short(n)
            key = s if s in tr else None
            cs = VB2CS.get(s)
            if key is None and s is not None:
                for pat, main in HELPERS:
                    mm = re.search(pat, '_' + s)
                    if mm and main.format(s=mm.group(1)) in tr:
                        key = main.format(s=mm.group(1)); cs = VB2CS[key]; break
            if key is None and helper_cs(s):                  # a helper whose main bone has no piece (t_phoenix: no L_Hand / L_Forearm piece)
                for pat, main in HELPERS:
                    mm = re.search(pat, '_' + s)
                    if mm:
                        k = main.format(s=mm.group(1))
                        while k not in tr and k in VB_UP: k = VB_UP[k]
                        if k in tr: key = k; cs = helper_cs(s)
                        break
            if key is None and s is None and n.lower() in CSGO2VB:
                k = CSGO2VB[n.lower()]
                while k not in tr and k in VB_UP: k = VB_UP[k]       # no ValveBiped L_Hand (t_phoenix): ride the forearm piece
                if k in tr: key = k; cs = n if n in self.t.W else VB2CS[CSGO2VB[n.lower()]]
            if key is None or cs is None:
                p = i
                while p >= 0 and (short(self.names[p]) not in tr): p = self.m.bones[p]['parent']
                pk = short(self.names[p]) if p >= 0 else 'pelvis'
                key = key or pk; cs = cs or VB2CS.get(pk) or helper_cs(pk) or 'pelvis'    # a helper piece (l_ulna): its main bone's joint
                if s not in VB2CS: self.unknown.append(n)
            self.tr_by_bone.append(tr[key]); self.cs_by_bone.append(cs)
        self.tr = tr
        return tr

    @staticmethod
    def move(x, t, g):
        """points x (k,3) by one piece transform"""
        d = x - t['p16']
        if t['axis'] is not None:
            a_ = d @ t['axis']
            y = (a_[:, None] * t['axis'] * t['along'] + (d - a_[:, None] * t['axis']) * g) @ t['R'].T
        else:
            y = (d * t['along']) @ t['R'].T
        if 'twist' in t:
            ax, ang = t['twist']
            f = np.clip((d @ t.get('tw_u16', t['axis'])) / t['len16'], 0, 1)
            c, s_ = np.cos(ang * f)[:, None], np.sin(ang * f)[:, None]
            y = y * c + np.cross(ax, y) * s_ + ax * (y @ ax)[:, None] * (1 - c)
        return y + t['pcs']

    # -------------------------------------------------- the mesh
    def convert_mesh(self, meshes):
        m = self.m
        used = np.unique(np.concatenate([x['tris'].ravel() for x in meshes]))
        remap = -np.ones(len(m.V), int); remap[used] = np.arange(len(used))
        V0 = m.V[used] @ self.G.T; V0[:, 2] -= self.floor
        N0 = m.N[used] @ self.G.T
        W, B = m.W[used], m.B[used]
        g = self.girth
        V = np.zeros_like(V0); N = np.zeros_like(N0)
        for k in range(3):
            for bi in np.unique(B[:, k]):
                sel = (B[:, k] == bi) & (W[:, k] > 0)
                if not sel.any(): continue
                t = self.tr_by_bone[bi]
                V[sel] += W[sel, k:k + 1] * self.move(V0[sel], t, g)
                N[sel] += W[sel, k:k + 1] * (N0[sel] @ t['R'].T)
        N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
        if getattr(self, 'warp', False):
            V = V + self.warp_displacement(V, W, B)
        # Shoulder blend: the arm moved onto CS2's shoulder as one piece, but chest, trap and armpit vertices skinned to the torso
        # stayed put, so the skin between stretched or caved in (skink52, in game: the NCR ranger's traps, Rogue's armpit). Torso
        # vertices near the shoulder follow the arm's move, fading to nothing SHOULDER_BLEND u away; joints and weapon poses as before.
        if SHOULDER_BLEND > 0 and getattr(self, 'arm_snap', None):
            for side, (sh, d) in self.arm_snap.items():
                armw = np.zeros(len(V))
                for k in range(3):
                    armw += W[:, k] * np.array([self.tr_by_bone[b].get('arm') == side for b in B[:, k]])
                f = np.clip(1 - np.linalg.norm(V - sh, axis=1) / SHOULDER_BLEND, 0, 1) * np.clip(1 - armw, 0, 1)
                V += f[:, None] * d
        # CS2 weights: by bone, then spread along the twist chains
        J = self.t.J
        weights = []
        for i in range(len(V)):
            acc = {}
            for k in range(3):
                if W[i, k] <= 0: continue
                cs = self.cs_by_bone[B[i, k]]
                for j, w in self.spread(cs, V[i]): acc[j] = acc.get(j, 0) + W[i, k] * w
            self.wrist_blend(acc, V[i])
            self.soften_joint(acc, V[i])
            self.spine_spread(acc, V[i])
            self.back_off_clavicle(acc, V[i])
            weights.append(sorted(acc.items(), key=lambda x: -x[1])[:3])
        hairy = lambda n: re.search(r'(?i)pony|hair|twin|pig_?tail|braid', n)   # "tailhair", "twintail": hair on the head, not a tail on the pelvis (Miku, jiggle review 16 Dec 2026)
        on_head = np.array([str(self.cs_by_bone[i]).startswith(('head', 'neck')) for i in range(len(self.names))])   # White Rock Shooter's "LtailB" is her twin tails, under the head
        tail_b = np.array([bool(re.search(r'(?i)tail', n)) and not hairy(n) and not on_head[i] for i, n in enumerate(self.names)])   # a tail's skin
        pony_b = np.array([bool(re.search(r'(?i)pony', n) or (re.search(r'(?i)tail', n) and (hairy(n) or on_head[i]))) for i, n in enumerate(self.names)])     # a ponytail's (Baiken, Samus, Miku's twin tails)
        self.tail_share = (W * tail_b[B]).sum(1); self.pony_share = (W * pony_b[B]).sum(1)
        self.chain_W, self.chain_B, self.chain_kind = W, B, np.where(tail_b, 'T', np.where(pony_b, 'P', '')).astype(object)
        return used, remap, V, N, weights

    # -------------------------------------------------- warp mode: CS2's joints, the mesh reshaped smoothly onto them
    # CS2's animations set every joint's position as well as its turn (skink52 in game, 15 Dec 2026: with the model's own joints in
    # the bind pose, Agent Smith's and Robotnik's necks were pulled up to an agent's neck length and Robotnik's upper back caved in).
    # So the bind pose keeps CS2's joints and the mesh is moved so its joints sit on them. Each joint's move is solved together
    # (least squares): a joint wants its full move onto CS2's (WARP_PIVOT: limbs strongly, neck and head weakly), each bone wants
    # its two ends to move alike (WARP_STIFF / bone length: short bones like the neck resist stretching hardest). The length
    # differences spread along the long bones (spine, limbs) instead of piling into the neck or a shoulder; what's left is a pivot
    # a little off the model's crease. Every vertex moves with its bones, interpolated along each bone.
    MAIN_CHILD = {'pelvis': 'spine', 'spine': 'spine1', 'spine1': 'spine2', 'spine2': ('spine3', 'spine4', 'neck1'), 'spine3': ('spine4', 'neck1'),
                  'spine4': 'neck1', 'neck1': 'head1'}

    def warp_targets(self):
        J = self.t.J
        keys, seen = [], set()
        for n, t in self.tr.items():
            cs = VB2CS.get(n)
            if cs and cs not in seen and cs in self.t.W: keys.append(n); seen.add(cs)
        idx = {n: i for i, n in enumerate(keys)}
        P = np.array([self.tr[n]['pcs'] for n in keys]); D = np.array([J(VB2CS[n]) for n in keys]) - P
        child = {}
        for n in keys:
            c = self.MAIN_CHILD.get(n)
            if c is None:
                l = n[:2]
                c = {'clavicle': 'upperarm', 'upperarm': 'forearm', 'forearm': 'hand', 'hand': 'finger2', 'thigh': 'calf', 'calf': 'foot',
                     'foot': 'toe0'}.get(n[2:])
                c = l + c if c else None
                if c is None and 'finger' in n and len(n) == len(l) + 7: c = n + '1'
                elif c is None and 'finger' in n and n[-1] == '1' and len(n) == len(l) + 8: c = n[:-1] + '2'
                if n.endswith('_hand') and l + 'finger2' not in idx: c = l + 'finger1'
            for cc in (c if isinstance(c, tuple) else (c,)):
                if cc in idx: child[n] = cc; break
        k = len(keys); A = np.zeros((k, k)); b = np.zeros((k, 3))
        for n, i in idx.items():
            a = WARP_PIVOT.get(VB2CS[n], WARP_PIVOT['default'])
            for pre, v in WARP_PIVOT.items():
                if VB2CS[n].startswith(pre) and pre != 'default': a = v; break
            A[i, i] += a; b[i] += a * D[i]
        segs = [(idx[n], idx[c]) for n, c in child.items()]
        for n in ('l_clavicle', 'r_clavicle', 'l_thigh', 'r_thigh'):       # side chains hang off the spine / pelvis
            par = {'l_clavicle': 'spine4', 'r_clavicle': 'spine4', 'l_thigh': 'pelvis', 'r_thigh': 'pelvis'}[n]
            par = par if par in idx else next((x for x in ('spine3', 'spine2') if x in idx), None) if n.endswith('clavicle') else par
            if n in idx and par in idx: segs.append((idx[par], idx[n]))
        for i, j in segs:
            w = WARP_STIFF / max(1.0, float(np.linalg.norm(P[j] - P[i])))
            A[i, i] += w; A[j, j] += w; A[i, j] -= w; A[j, i] -= w
        E = np.zeros((k, 3))
        for ax in range(3):            # the soles stay on the floor: ankles and balls of the feet hold their height (WARP_FLOOR)
            Aa, ba = A.copy(), b[:, ax].copy()
            if ax == 2:
                for n, i in idx.items():
                    if VB2CS[n].startswith(('ankle', 'ball')): Aa[i, i] += WARP_FLOOR
            E[:, ax] = np.linalg.solve(Aa, ba)
        self.warp_info = dict(keys=keys, idx=idx, P=P, E=E, child=child)
        self.warp_residual = {VB2CS[n]: round(float(np.linalg.norm(D[i] - E[i])), 2) for n, i in idx.items()}
        self.warp_move = {VB2CS[n]: round(float(np.linalg.norm(E[i])), 2) for n, i in idx.items()}
        return self.warp_info

    def warp_displacement(self, V, W, B):
        wi = self.warp_targets(); idx, P, E, child = wi['idx'], wi['P'], wi['E'], wi['child']
        name_of = {id(t): n for n, t in self.tr.items()}
        out = np.zeros_like(V)
        for k in range(3):
            for bi in np.unique(B[:, k]):
                sel = (B[:, k] == bi) & (W[:, k] > 0)
                if not sel.any(): continue
                n = name_of.get(id(self.tr_by_bone[bi]))
                if n not in idx:          # helper bones ride their main bone; anything unmapped its nearest mapped parent
                    n = next((x for x in idx if VB2CS.get(x) == self.cs_by_bone[bi]), None)
                if n is None: continue
                i = idx[n]
                if n in child:
                    j = idx[child[n]]; ax = P[j] - P[i]; L2 = max(1e-9, float(ax @ ax))
                    tt = np.clip((V[sel] - P[i]) @ ax / L2, 0, 1)[:, None]
                    d = E[i] * (1 - tt) + E[j] * tt
                else:
                    d = np.broadcast_to(E[i], (int(sel.sum()), 3))
                out[sel] += W[sel, k:k + 1] * d
        return out

    def spine_spread(self, acc, x):
        """A rig with fewer spine bones than CS2's four (Riot: Spine1/Spine2) leaves spine_1/spine_2 unskinned: CS2's poses turn the
        body there, so the whole twist lands at one crease (Neeko's waist folded in the shooting pose). Such a rig's spine skin is
        spread over spine_0..spine_3 by height (linear between the two joints either side). Rigs with all four are left alone."""
        if getattr(self, '_spine_full', None) is None:
            # by the skin the mesh actually carries, not the bones the rig has: Robotnik's rig has all four but his mesh is weighted to
            # Spine and Spine2 only, so CS2's spine_3 turned nothing and his upper back caved in (skink52, in game, 15 Dec 2026)
            m, carried = self.m, {}
            for k in range(m.B.shape[1]):
                for bi in np.unique(m.B[:, k]):
                    cs = self.cs_by_bone.get(bi) if isinstance(self.cs_by_bone, dict) else self.cs_by_bone[bi]
                    if cs: carried[cs] = carried.get(cs, 0) + float(m.W[m.B[:, k] == bi, k].sum())
            tot = sum(carried.get(j, 0) for j in ('spine_0', 'spine_1', 'spine_2', 'spine_3')) or 1.0
            self._spine_full = all(carried.get(j, 0) / tot > 0.04 for j in ('spine_0', 'spine_1', 'spine_2', 'spine_3'))
        if self._spine_full: return
        js = ['spine_0', 'spine_1', 'spine_2', 'spine_3']
        w = sum(acc.pop(j) for j in js if j in acc)
        if w <= 0: return
        z = [self.t.J(j)[2] for j in js]
        if x[2] <= z[0]: acc['spine_0'] = acc.get('spine_0', 0) + w; return
        if x[2] >= z[3]: acc['spine_3'] = acc.get('spine_3', 0) + w; return
        for k in range(3):
            if z[k] <= x[2] <= z[k + 1]:
                f = (x[2] - z[k]) / max(1e-6, z[k + 1] - z[k])
                acc[js[k]] = acc.get(js[k], 0) + w * (1 - f); acc[js[k + 1]] = acc.get(js[k + 1], 0) + w * f
                return

    def back_off_clavicle(self, acc, x):
        """The upper back between the shoulder blades follows the spine, not the collarbones. GMod rigs often skin it to the clavicles;
        CS2's weapon poses swing the clavicles forward (the stock agent's back is on spine_2/spine_3, its scapula helpers are driven by
        constraints, not the clips), so that skin is dragged forward and the upper back caves in (Robotnik: 38% on the clavicles,
        skink52's review, 15 Dec 2026). Behind the spine, clavicle weight moves to spine_3: all of it on the centre line, none at
        BACK_CLAVICLE[0] x the shoulder's half-width, over the height from spine_2 to the neck. Fades out over 2 u toward the chest."""
        reach, top_pad = BACK_CLAVICLE
        if reach <= 0 or not any(k.startswith('clavicle_') for k in acc): return
        J = self.t.J
        s2, s3, nk = J('spine_2'), J('spine_3'), J('neck_0')
        behind = np.clip((s3[0] - x[0]) / 2.0, 0, 1)                         # model faces +X
        if behind <= 0 or x[2] < s2[2] or x[2] > nk[2] + top_pad: return
        half = reach * abs(J('arm_upper_L')[1] - s3[1])
        f = behind * np.clip(1 - abs(x[1] - s3[1]) / max(half, 1e-6), 0, 1)
        for c in ('clavicle_L', 'clavicle_R'):
            if c in acc and f > 0:
                m = acc[c] * f; acc[c] -= m; acc['spine_3'] = acc.get('spine_3', 0) + m

    def soften_joint(self, acc, x):
        """Hard-skinned rigs (every vertex 100% one bone, HL1/low-poly style) fold into a thin wedge when CS2 bends an elbow or knee.
        A vertex that is >= 95% one side's chain and within JOINT_SOFTEN[0] u of the joint (along the limb) gives up to JOINT_SOFTEN[1]
        of its weight to the other side, fading to nothing at that distance. Blended (properly skinned) vertices are left alone."""
        R, mx = JOINT_SOFTEN
        if mx <= 0: return
        tot = sum(acc.values()) or 1.0
        J = self.t.J
        for s in 'LR':
            for up, lo, top in ((f'arm_upper_{s}', f'arm_lower_{s}', f'hand_{s}'), (f'leg_upper_{s}', f'leg_lower_{s}', f'ankle_{s}')):
                upc = [j for j in acc if j.startswith(up)]
                loc = [j for j in acc if j.startswith(lo)]
                wu = sum(acc[j] for j in upc) / tot; wl = sum(acc[j] for j in loc) / tot
                if max(wu, wl) < 0.95: continue
                a = J(up); k = J(lo)
                u1 = unit(k - a); u2 = unit(J(top) - k)
                d = float((x - k) @ u1) if wu >= 0.95 else float((x - k) @ u2)      # signed distance past (upper) / below (lower) the joint
                dist = abs(min(d, 0.0)) if wu >= 0.95 else abs(max(d, 0.0))
                if wu >= 0.95 and d > 0: dist = 0.0                                   # upper-arm vertices already past the joint
                if wl >= 0.95 and d < 0: dist = 0.0
                f = mx * max(0.0, 1.0 - dist / R)
                if f <= 0: continue
                src, dst = (upc, lo) if wu >= 0.95 else (loc, up + ('_TWIST1' if up + '_TWIST1' in self.t.W else ''))
                moved = 0.0
                for j in src: moved += acc[j] * f; acc[j] *= 1 - f
                acc[dst] = acc.get(dst, 0) + moved
                return

    def wrist_blend(self, acc, x):
        """The last WRIST_BLEND[0] u of the forearm (sleeve cuff included) follow the hand by up to WRIST_BLEND[1], so a hand bent
        back (holding a barrel) lifts the cuff instead of pushing through it. GMod cuffs are weighted to the forearm only."""
        R, mx = WRIST_BLEND
        if mx <= 0: return
        J = self.t.J
        for s in 'LR':
            chain = [f'arm_lower_{s}', f'arm_lower_{s}_TWIST', f'arm_lower_{s}_TWIST1']
            fw = sum(acc.get(j, 0) for j in chain)
            if fw <= 0: continue
            h = J(f'hand_{s}'); u = unit(h - J(f'arm_lower_{s}'))
            f = float(np.clip(((x - h) @ u + R) / R, 0, 1)) * mx
            if f <= 0: continue
            for j in chain:
                if j in acc: acc[j] *= 1 - f
            acc[f'hand_{s}'] = acc.get(f'hand_{s}', 0) + fw * f

    def spread(self, cs, x):
        if cs not in TWIST: return [(cs, 1.0)]
        J = self.t.J
        a = J(cs); u = J(TWIST_END[cs]) - a; L = np.linalg.norm(u); u /= L
        pts = sorted(((float((J(j) - a) @ u / L), j) for j in TWIST[cs] if j in self.t.W), key=lambda p: p[0])
        t = float((x - a) @ u / L)
        if t <= pts[0][0]: return [(pts[0][1], 1.0)]
        for (t0, j0), (t1, j1) in zip(pts, pts[1:]):
            if t <= t1:
                w = (t - t0) / max(1e-6, t1 - t0); return [(j0, 1 - w), (j1, w)]
        return [(pts[-1][1], 1.0)]


# ---------------------------------------------------------------- materials
def is_shared_eye(name): return name.startswith('eyeball') or name in ('eye_l', 'eye_r', 'eyes', 'eye')
def is_shared_mouth(name): return name in ('mouth', 'teeth', 'tongue') or name.startswith(('mouth_', 'teeth_'))


def eye_standin(n=256, iris=(84, 66, 48)):
    """an eye texture laid out like Source's iris projection (the image spans the iris diameter, the clamped edge is sclera):
    off-white sclera, a brown iris with a darker rim, black pupil, a small highlight"""
    y, x = (np.mgrid[0:n, 0:n] + 0.5) / n - 0.5
    r = np.hypot(x, y) * 2                                   # 1 = edge of the image
    img = np.zeros((n, n, 4), np.float32); img[..., 3] = 255
    img[..., :3] = (232, 226, 218)
    ir = r < 0.9
    shade = 1.0 - 0.35 * np.clip((r - 0.6) / 0.3, 0, 1)
    for k in range(3): img[..., k] = np.where(ir, iris[k] * shade * (0.9 + 0.2 * np.cos(np.arctan2(y, x) * 18) * 0.5), img[..., k])
    img[r < 0.36, :3] = (12, 10, 10)
    img[np.hypot(x + 0.12, y + 0.12) * 2 < 0.12, :3] = (250, 250, 250)
    return img.clip(0, 255).astype(np.uint8)


def save_png(arr, path, maxtex):
    im = Image.fromarray(arr)
    if max(im.size) > maxtex:
        s = maxtex / max(im.size); im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.LANCZOS)
    # 84% of a conversion was writing these (profile, 16 Dec 2026): an unchanged texture isn't rewritten (hash of its pixels in
    # <png>.sha1), and PNGs are written at zlib level 1 (resourcecompiler re-encodes them anyway)
    import hashlib
    h = hashlib.sha1(im.tobytes() + repr((im.mode, im.size)).encode()).hexdigest(); hp = path + '.sha1'
    if os.path.exists(path) and os.path.exists(hp) and open(hp).read() == h: return im
    if os.path.exists(path) and not os.path.exists(hp):        # written before the hashes: same pixels -> only the hash is written
        try:
            with Image.open(path) as old:
                if old.mode == im.mode and old.size == im.size and old.tobytes() == im.tobytes():
                    open(hp, 'w').write(h); return im
        except Exception: pass
    im.save(path, compress_level=1)
    open(hp, 'w').write(h)
    return im


def write_material(tex, cd, roots, out, slug, maxtex, log):
    """one Source material -> vmat + png; returns (vmat path, preview texture rgb, info)"""
    rel = None
    for c in cd + ['']:
        p = vtf.find_file('materials/%s%s.vmt' % (c, tex), roots)
        if not p and '.' in os.path.basename(tex):               # Source drops everything from the dot ("5_+Head.1_1" is 5_+head.vmt)
            p = vtf.find_file('materials/%s%s.vmt' % (c, os.path.join(os.path.dirname(tex), os.path.basename(tex).split('.')[0]).replace(os.sep, '/')), roots)
        if p: rel = p; break
    base = re.sub(r'[^a-z0-9_]', '_', os.path.basename(tex).lower())
    d = os.path.join(out, MAT_DIR, slug); os.makedirs(d, exist_ok=True)
    mat_rel = '%s/%s/%s' % (MAT_DIR, slug, base)
    info = {'source': tex, 'vmt': bool(rel)}
    shader, prm = ('missing', {}) if rel is None else vtf.load_vmt(rel, roots)
    info['shader'] = shader
    if prm.get('$additive', '0').strip('"') == '1':          # glows, sparks, tesla arcs: light added on top in Source; CS2's
        info['additive'] = True                              # character shader would draw them as solid sheets: left out
    def tex_of(key):
        v = prm.get(key)
        if not v: return None
        p = vtf.find_file('materials/%s.vtf' % v.replace('.vtf', ''), roots) or vtf.find_file('materials/%s.png' % v.replace('.vtf', ''), roots)
        if not p: info.setdefault('missing', []).append(v); return None
        try: return vtf.load_vtf(p)
        except Exception as e: info.setdefault('missing', []).append('%s (%s)' % (v, e)); return None
    eye = shader in ('eyerefract', 'eyes', 'teeth') and shader != 'teeth'
    col = tex_of('$iris') if shader == 'eyerefract' else None
    if col is None: col = tex_of('$basetexture')
    glass = False
    if col is None and (prm.get('$envmap') or 'glass' in tex.lower()):
        col = np.full((8, 8, 4), (40, 45, 52, 70), np.uint8); glass = True       # envmap-only lens: dark see-through glass
        info['glass'] = True
    if col is not None and col.shape[-1] == 4 and prm.get('$blendtintbybasealpha', '0').strip('"') == '1':
        # GMod's PlayerColor / TF2 team tint: the texture's alpha masks the parts tinted by a colour the game supplies at run time
        # (greyscale in the texture). CS2 has no such proxy: bake in the VMT's own tint, else GMod's default player colour.
        tint = None
        for key in ('$colortint_base', '$color2'):
            nums = re.findall(r'[-\d.]+', prm.get(key, '') or '')
            if len(nums) >= 3: tint = np.array([float(x) for x in nums[:3]]); break
        if tint is None: tint = np.array(GMOD_PLAYER_COLOR)
        if tint.max() > 1.5: tint = tint / 255.0
        a = col[..., 3:4].astype(float) / 255.0
        rgb = col[..., :3].astype(float)
        col = col.copy(); col[..., :3] = np.clip(rgb * (1 - a) + rgb * tint * a, 0, 255).astype(np.uint8); col[..., 3] = 255
        info['tinted'] = [round(float(x), 2) for x in tint]
    base_name = os.path.basename(tex).lower()
    if col is None and is_shared_eye(base_name):          # HL2's shared eyeball_l/r: models rely on the game's copy
        col = eye_standin(); eye = True; info['standin'] = 'eye'
        log('   . %s: HL2 shared eye texture not in the item, generated stand-in' % tex)
    elif col is None and is_shared_mouth(base_name):      # HL2's shared mouth/teeth/tongue
        col = np.full((8, 8, 4), (88, 38, 40, 255), np.uint8); info['standin'] = 'mouth'
        log('   . %s: HL2 shared mouth texture not in the item, dark stand-in' % tex)
    if col is None:
        col = np.full((8, 8, 4), (150, 150, 150, 255), np.uint8); info['flat'] = True
        log('   ! %s: no base texture found (%s), flat grey' % (tex, 'no vmt' if rel is None else shader))
    alphatest = prm.get('$alphatest', '0').strip('"') == '1'
    translucent = glass or prm.get('$translucent', '0').strip('"') == '1'
    if translucent and not glass and not alphatest and TRANSLUCENT_TO_TEST:
        # CS2 doesn't sort a translucent mesh's own triangles (Source mostly got away with it), so translucent hair with back faces
        # showed the scalp and the far side through the near side (Faith's hair, skink52 in game 15 Dec 2026). Hair, lashes, fur and
        # any texture whose alpha is nearly all on/off become alpha-tested (solid, no sorting); soft see-through layers stay translucent.
        a8 = col[..., 3]
        onoff = float(((a8 < 16) | (a8 > 239)).mean())
        if re.search(r'hair|lash|brow|fur|beard|bang|fringe|feather|ponytail|braid', base_name) or onoff >= 0.85:
            alphatest, translucent = True, False
            prm = dict(prm); prm.setdefault('$alphatestreference', '0.5')
            info['translucent_to_test'] = round(onoff, 2)
    nocull = prm.get('$nocull', '0').strip('"') == '1'
    lines = ['// GMod material %s (%s)' % (tex, shader), 'Layer0', '{']
    cutout = alphatest or translucent
    # csgo_character for everything: on a player model CS2 doesn't draw csgo_complex at all (in game, 6 Nov 2026: the grim reaper's
    # alpha-tested robe and Rogue were invisible); csgo_character takes F_ALPHA_TEST with TextureTranslucency
    lines.append('\tshader "csgo_character.vfx"')
    save_png(col[..., :3], os.path.join(d, base + '_color.png'), maxtex)
    lines.append('\tTextureColor "%s_color.png"' % mat_rel)
    if cutout:
        save_png(np.repeat(col[..., 3:], 3, 2), os.path.join(d, base + '_trans.png'), maxtex)
        if alphatest:
            lines += ['\tF_ALPHA_TEST 1', '\tg_flAlphaTestReference "%s"' % prm.get('$alphatestreference', '0.5').strip('"')]
        else:
            lines.append('\tF_TRANSLUCENT 1')
        lines.append('\tTextureTranslucency "%s_trans.png"' % mat_rel)
    if nocull: lines.append('\tF_RENDER_BACKFACES 1')
    nrm = tex_of('$bumpmap')
    if nrm is None and prm.get('$normalmap'): nrm = tex_of('$normalmap')
    if nrm is not None and not eye:
        n = nrm[..., :3].copy(); n[..., 1] = 255 - n[..., 1]          # Source 1 normal maps are Y- ; Source 2 wants Y+
        save_png(n, os.path.join(d, base + '_normal.png'), maxtex)
        lines.append('\tTextureNormal "%s_normal.png"' % mat_rel)
        if prm.get('$phong', '0').strip('"') == '1' and nrm[..., 3].min() < 250:
            r = (225 - nrm[..., 3].astype(np.float32) * 0.55).clip(60, 235).astype(np.uint8)      # phong mask -> roughness
            save_png(np.repeat(r[..., None], 3, 2), os.path.join(d, base + '_rough.png'), maxtex)
            lines.append('\tTextureRoughness "%s_rough.png"' % mat_rel)
        else:
            lines.append('\tTextureRoughness "[0.780000 0.780000 0.780000 0.000000]"')
    else:
        lines.append('\tTextureNormal "materials/default/default_normal.tga"')
        lines.append('\tTextureRoughness "[%s]"' % ('0.300000 0.300000 0.300000 0.000000' if eye else '0.780000 0.780000 0.780000 0.000000'))
    lines += ['\tTextureMetalness "materials/default/default_metal.tga"', '}']
    open(os.path.join(d, base + '.vmat'), 'w', newline='\n').write('\n'.join(lines) + '\n')
    info.update(alphatest=alphatest, translucent=translucent, eye=eye)
    return mat_rel + '.vmat', col[..., :3], info


# ---------------------------------------------------------------- writing the mesh into a copy of the template DMX
def mat_quat(R):
    """rotation matrix -> (x, y, z, w)"""
    w = np.sqrt(max(0.0, 1 + R[0, 0] + R[1, 1] + R[2, 2])) / 2
    x = np.sqrt(max(0.0, 1 + R[0, 0] - R[1, 1] - R[2, 2])) / 2
    y = np.sqrt(max(0.0, 1 - R[0, 0] + R[1, 1] - R[2, 2])) / 2
    z = np.sqrt(max(0.0, 1 - R[0, 0] - R[1, 1] + R[2, 2])) / 2
    x = np.copysign(x, R[2, 1] - R[1, 2]); y = np.copysign(y, R[0, 2] - R[2, 0]); z = np.copysign(z, R[1, 0] - R[0, 1])
    return (float(x), float(y), float(z), float(w))


def mat_angles(R):
    """rotation matrix -> Source angles (pitch, yaw, roll) in degrees, as ModelDoc writes them"""
    f, l, u = R[:, 0], R[:, 1], R[:, 2]
    xy = np.hypot(f[0], f[1])
    if xy > 1e-6: return (float(np.degrees(np.arctan2(-f[2], xy))), float(np.degrees(np.arctan2(f[1], f[0]))), float(np.degrees(np.arctan2(l[2], u[2]))))
    return (float(np.degrees(np.arctan2(-f[2], xy))), float(np.degrees(np.arctan2(-l[0], l[1]))), 0.0)


# ---------------------------------------------------------------- shadow skeleton (mode "shadow")
# CS2's player clips set every joint's position, so a model skinned to CS2's joints is pulled to an agent's bone lengths. In shadow
# mode the mesh is skinned to a second chain, gm_<joint>, laid out at the model's own joint positions (GMod proportions) with CS2's
# bind orientations. The clips don't know these joints; each one copies only the turn of its CS2 joint (an orient constraint in the
# vmdl), and its position follows from its own parent and bone length, as GMod animates. gm_pelvis hangs off CS2's pelvis.
SHADOW = 'gm_'


def shadow_joints(t, weights):
    """the joints the mesh uses, and their parents up to the pelvis, parents first"""
    need = set(j for w in weights for j, _ in w)
    for j in list(need):
        p = t.parent.get(j)
        while p is not None and p not in need and p != 'root_motion':
            need.add(p); p = t.parent.get(p)
    need.discard('root_motion')
    return [j for j in t.order if j in need]


# The left hand on the gun (16 Dec 2026). The gun rides the visible right hand (gm_wpn), but the visible left arm keeps its own length,
# so its hand misses the fore grip: Faith's longer arms (24.5 u to CS2's 22.9) put it 4.8 u past the grip, through the far side of the
# gun (skink52 in game); Peter Griffin's short arms and wide shoulders leave it 8.8 u short. The miss is
#     m = (hand_L + gm_hand_R - hand_R) - gm_hand_L      (where CS2's left hand is, carried with the gun, minus the visible one)
# Below the shoulder the left arm's skin rides leaf joints gmL_<joint>, each at its gm_ twin moved by share x m (Point constraint,
# inputs gm_<j> 1, hand_L s, gm_hand_R s, hand_R -s, gm_hand_L -s) and turned as its CS2 joint (Orient). share: the elbow
# LEFT_ELBOW_SHARE, rising to 1 at the wrist (hand and fingers 1), the upper arm's twist joints from 0 at the shoulder. Leaves, so
# nothing depends on whether CS2 carries a constrained joint's children along. Written to <slug>_shadow.json for the previews.
LEFT_ELBOW_SHARE = 0.4
LEFT_PREFIX = 'gmL_'


def left_shares(t, order):
    """{joint: share of the left hand's miss} for the left arm below the shoulder"""
    J = lambda n: t.W[n][1]
    if not all(n in t.W for n in ('arm_upper_L', 'arm_lower_L', 'hand_L')): return {}
    if not all(n in order for n in ('hand_L', 'hand_R')): return {}     # no left hand to pin (Miami Korin's arm ends above the elbow)
    up, lo = np.linalg.norm(J('arm_lower_L') - J('arm_upper_L')), np.linalg.norm(J('hand_L') - J('arm_lower_L'))
    out = {}
    for j in order:
        if j.startswith('arm_upper_L_TWIST'): out[j] = LEFT_ELBOW_SHARE * float(np.clip(np.linalg.norm(J(j) - J('arm_upper_L')) / max(up, 1e-6), 0, 1))
        elif j.startswith('arm_lower_L'):
            out[j] = LEFT_ELBOW_SHARE + (1 - LEFT_ELBOW_SHARE) * float(np.clip(np.linalg.norm(J(j) - J('arm_lower_L')) / max(lo, 1e-6), 0, 1))
        elif j == 'hand_L' or (j.startswith('finger_') and j.endswith('_L')): out[j] = 1.0
    return out


def add_left(dm, t, shares):
    """the gmL_ leaf joints (under root_motion, bind = their gm_ twin's); returns {CS2 joint: index}"""
    sk = dm.root['skeleton']
    joints = {j.name: j for j in sk['jointList'] if j.type == 'DmeJoint'}
    proto, host = joints['pelvis'], joints.get('root_motion', joints['pelvis'])
    Rp, tp = t.stock.W[host.name]
    out = {}
    for j in shares:
        R, pos = t.W[j]
        e = Element('DmeJoint', LEFT_PREFIX + j)
        for k, (ty, v) in proto.attrs.items(): e.attrs[k] = [ty, copy.copy(v)]
        tr = Element('DmeTransform', LEFT_PREFIX + j)
        for k, (ty, v) in proto['transform'].attrs.items(): tr.attrs[k] = [ty, v]
        lp, lq = Rp.T @ (pos - tp), mat_quat(Rp.T @ R)
        try: tr['position'] = type(proto['transform']['position'])(tuple(map(float, lp)))
        except Exception: tr['position'] = tuple(map(float, lp))
        try: tr['orientation'] = type(proto['transform']['orientation'])(lq)
        except Exception: tr['orientation'] = lq
        e['transform'] = tr; e['children'] = []
        host['children'] = list(host['children'] or []) + [e]
        sk['jointList'] = list(sk['jointList']) + [e]
        out[j] = len(sk['jointList']) - 1
    return out


def left_constraints(t, shares):
    """vmdl text: Point + Orient per gmL_ joint (see LEFT_ELBOW_SHARE)"""
    out = []
    inp = lambda b, w: '''							{
								_class = "AnimConstraintBoneInput"
								parent_bone = "%s"
								weight = %.4f
								relative_origin = [ 0.0, 0.0, 0.0 ]
								relative_angles = [ 0.0, 0.0, 0.0 ]
							},
''' % (b, w)
    for j, sh in shares.items():
        R, pos = t.W[j]; a = mat_angles(R)
        slave = '''							{
								_class = "AnimConstraintSlave"
								parent_bone = "%s"
								weight = 1.0
								relative_origin = [ %.6f, %.6f, %.6f ]
								relative_angles = [ %.6f, %.6f, %.6f ]
							},
''' % ((LEFT_PREFIX + j,) + tuple(map(float, pos)) + a)
        pt = inp(SHADOW + j, 1) + (inp('hand_L', sh) + inp(SHADOW + 'hand_R', sh) + inp('hand_R', -sh) + inp(SHADOW + 'hand_L', -sh) if sh > 0 else '')
        for cls, ins in (('AnimConstraintPoint', pt), ('AnimConstraintOrient', inp(j, 1))):
            out.append('''					{
						_class = "%s"
						children = 
						[
%s%s						]
						up_vector = [ 0.0, 0.0, 0.0 ]
					},
''' % (cls, slave, ins))
    return ''.join(out)


HAIR_R = np.array([[0.0, 0.0, 1.0], [0.0, 1.0, 0.0], [-1.0, 0.0, 0.0]])    # a gmH_ joint's world bind turn: its x axis points straight down


def new_joint(proto, name, host, lp, lq, sk):
    e = Element('DmeJoint', name)
    for k, (ty, v) in proto.attrs.items(): e.attrs[k] = [ty, copy.copy(v)]
    tr = Element('DmeTransform', name)
    for k, (ty, v) in proto['transform'].attrs.items(): tr.attrs[k] = [ty, v]
    try: tr['position'] = type(proto['transform']['position'])(tuple(map(float, lp)))
    except Exception: tr['position'] = tuple(map(float, lp))
    try: tr['orientation'] = type(proto['transform']['orientation'])(lq)
    except Exception: tr['orientation'] = lq
    e['transform'] = tr; e['children'] = []
    host['children'] = list(host['children'] or []) + [e]
    sk['jointList'] = list(sk['jointList']) + [e]
    return len(sk['jointList']) - 1


def add_hair(dm, t, hair):
    """per hair hank: gmT_<c> on root_motion HAIR_DROP u below the hank's top, then gmH_<c> on gm_head_0 at the top (x down);
    returns {'hair_<c>': index of gmH_<c>}"""
    sk = dm.root['skeleton']
    joints = {j.name: j for j in sk['jointList'] if j.type == 'DmeJoint'}
    proto = joints['pelvis']; rm = joints.get('root_motion', joints['pelvis'])
    Rr, tr_ = t.stock.W[rm.name]
    out = {}
    for c, h in hair.items():
        piv = np.asarray(h['piv'], float); host = joints[SHADOW + h['on']]; Rh, th = t.W[h['on']]
        new_joint(proto, HAIR_TARGET + c, rm, Rr.T @ (piv + HAIR_DROP * np.asarray(h['aim']) - tr_), mat_quat(Rr.T), sk)
        out['hair_' + c] = new_joint(proto, HAIR_PREFIX + c, host, Rh.T @ (piv - th), mat_quat(Rh.T @ hank_R(h['dir'])), sk)
    return out


def hank_R(d):
    """a world turn whose x axis is d (a hank's bind direction)"""
    x = np.asarray(d, float); x = x / np.linalg.norm(x)
    u = np.array([0.0, 1.0, 0.0]) if abs(x[1]) < 0.9 else np.array([1.0, 0.0, 0.0])
    z = np.cross(x, u); z /= np.linalg.norm(z); y = np.cross(z, x)
    return np.stack([x, y, z], 1)


JIGGLE = os.environ.get('PM_JIGGLE', '1') != '0'      # tails on jiggle chains: on since 16 Dec 2026 (skink52: "roll it out")
HAIR_AIM = os.environ.get('PM_HAIR_AIM', '0') != '0'   # long-hair aim joints: off (pointed the wrong way in game, 16 Dec 2026)
JIG_PREFIX = 'gmJ_'


def jig_name(n):
    return re.sub(r'[^A-Za-z0-9_]', '_', n)


def add_jiggle(dm, t, jig):
    """gmJ_<bone> joints for each kept chain, parents first; the chain root hangs off gm_<host>. returns {'jig_<bone>': index}"""
    sk = dm.root['skeleton']
    joints = {j.name: j for j in sk['jointList'] if j.type == 'DmeJoint'}
    proto = joints['pelvis']; out = {}
    for c, J in jig.items():
        made = {}; left = list(J['chain'])
        while left:
            for e in list(left):
                bi, nm, pb, pos = e
                if pb is not None and pb not in made: continue
                if pb is None: host = joints[SHADOW + J['host']]; Rh, th = t.W[J['host']]
                else: host, (Rh, th) = made[pb]
                kids = [x for x in J['chain'] if x[2] == bi]
                d = (np.mean([x[3] for x in kids], 0) - np.asarray(pos)) if kids else (np.asarray(pos) - (th if pb is None else made[pb][1][1]))
                Rw = hank_R(d if np.linalg.norm(d) > 1e-6 else [0, 0, -1])
                idx = new_joint(proto, JIG_PREFIX + nm, host, Rh.T @ (np.asarray(pos) - th), mat_quat(Rh.T @ Rw), sk)
                made[bi] = (sk['jointList'][idx], (Rw, np.asarray(pos)))
                out['jig_' + nm] = idx; left.remove(e)
            if left and not any(e[2] is None or e[2] in made for e in left): break
    return out


def jig_root(chain, r):
    """a jiggle bone starts at a chain's root and at each branch (Ahri's nine tails under Tail_Master)"""
    # every joint of the chain: with one on the root only, the whole tail swung as one straight stick (skink52 16 Dec 2026)
    return sum(1 for x in chain if x[2] == r[0]) <= 1               # but not a hub (Tail_Master): its branches carry it


# Long chains held in (skink52 17 Dec 2026, the gallery's run-stop-turn GIFs: "For models with multi-bone jiggle, they tend to go completely
# crazy when pausing ... the arcane jinx hair is a good example"): on a run of LONG_JIG_MIN or more swinging joints each joint's swing
# limit (angle, yaw, pitch) becomes LONG_JIG_BUDGET / joints, never more than it had. Jinx's braids (7 joints at GMod's 10 degrees,
# 70 in all) whipped out flat on the turn; at 30 in all they hang and trail. Tried in cs2view's simulation on Miku, Sona, Cardigan, the
# tiger and Jinx: keeping 40% of each joint's own limit, or a 12 degree ceiling with damping raised to half critical, still let 10-13 joint
# hair fly out flat on the turn and stay out; 30 in all holds every one. The cap is round the modelled pose, so a chain modelled sticking
# out (Baiken's ponytail) stayed out: such a chain is first posed hanging under gravity (bake_hang; not Jinx's, set by hand with rest_back).
# LONG_JIG_FRAC > 0 keeps that share of the old limit. PM_JIG_LONG="budget,min joints,frac" overrides; budget 0 turns it off.
# OFF by default (skink52 17 Dec 2026, after review fix9 with the preview's snapping fixed: "as shipped is fine"); PM_JIG_LONG=30 turns it on.
LONG_JIG_BUDGET, LONG_JIG_MIN, LONG_JIG_FRAC = [float(x) for x in (os.environ.get('PM_JIG_LONG', '0') + ',4,0').split(',')[:3]]


def long_run(chain, r, J=None):
    """how many swinging joints in a row the run through joint r has (branches and rigid joints end a run)"""
    flex = lambda x: x is not None and jig_root(chain, x) and _tuned_settings(chain, x, J).get('jiggle_type', '1') != '0'
    if not flex(r): return 0
    by = {x[0]: x for x in chain}; kids = lambda x: [y for y in chain if y[2] == x[0]]
    a = r
    while flex(by.get(a[2])) and len(kids(by[a[2]])) == 1: a = by[a[2]]
    n, b = 0, a
    while flex(b):
        n += 1; k = [y for y in kids(b) if flex(y)]
        if len(k) != 1: break
        b = k[0]
    return n


def jig_settings(chain, r, J=None):
    """_tuned_settings, then long swinging runs held in (LONG_JIG_*)"""
    out = _tuned_settings(chain, r, J)
    if not LONG_JIG_BUDGET or out.get('jiggle_type', '1') == '0' or (J or {}).get('_nocap'): return out
    n = long_run(chain, r, J)
    if n < LONG_JIG_MIN: return out
    lim = lambda v: max(LONG_JIG_BUDGET / n, LONG_JIG_FRAC * v)
    wide = float(out['angle_limit']) if 'angle_limit' in out else max([abs(float(out[k])) for k in ('min_yaw', 'max_yaw', 'min_pitch', 'max_pitch') if k in out] or [90.0])
    out['has_angle_constraint'] = 'true'; out['angle_limit'] = '%.2f' % min(wide, lim(wide))
    for ax in ('yaw', 'pitch'):
        if out.get('has_%s_constraint' % ax) == 'true':
            for s in ('min_', 'max_'):
                v = float(out[s + ax]); out[s + ax] = '%.2f' % (np.sign(v) * min(abs(v), lim(abs(v))))
    return out


def jig_hang_pose(J, scale=1.0):
    """{bone: (R, old position, new position)}: the chain settled under gravity from the model's own pose with its own (uncapped) limits
    x scale, each joint where its spring balances the tip's weight. A long chain is baked into this pose before its swing is capped (bake_hang), so the cap holds it
    round where it hangs, not round how it was modelled (Baiken's ponytail, modelled sticking up and back, stuck out flat under the bare
    cap: skink52 17 Dec 2026, review fix7 check)."""
    chain = J['chain']; by = {e[0]: e for e in chain}; kids = {}
    for e in chain: kids.setdefault(e[2], []).append(e)
    out, todo = {}, list(kids.get(None, []))
    g = np.array([0.0, 0.0, -1.0]); J0 = dict(J, scale=1.0, _nocap=True)
    while todo:
        e = todo.pop(0); bi, nm, pb, pos = e; pos = np.asarray(pos, float)
        if pb is None: P, R = pos, np.eye(3)
        else: Rp, Pp0, Pp = out[pb]; P = Pp + Rp @ (pos - Pp0); R = Rp
        ks = kids.get(bi, [])
        d = (np.mean([x[3] for x in ks], 0) - pos) if ks else (pos - np.asarray(by[pb][3], float) if pb is not None else np.array([0, 0, -1.0]))
        u = R @ (d / max(np.linalg.norm(d), 1e-9))
        st = _tuned_settings(chain, e, J0) if jig_root(chain, e) else {'jiggle_type': '0'}
        if st.get('jiggle_type', '1') != '0':
            lim = np.radians(float(st.get('angle_limit', max([abs(float(st[k])) for k in ('min_yaw', 'max_yaw', 'min_pitch', 'max_pitch') if k in st] or [90])))) * scale
            k = np.cross(u, g); sn = np.linalg.norm(k); phi = np.arctan2(sn, float(u @ g))
            # the jiggle bone's rest: its spring (stiffness x tip offset, the offset L sin th) against gravity on the tip (tip_mass,
            # the part across the joint, sin(phi - th)); stiff GMod hair stays up as its author made it (DJ Sona), soft hair hangs
            ks_ = 0.5 * (float(st.get('yaw_stiffness', 100.0)) + float(st.get('pitch_stiffness', 100.0))) * max(float(st.get('length', 10.0)), 0.5)
            m_ = float(st.get('tip_mass', 0.0)); lo, hi = 0.0, min(lim, phi)
            for _ in range(30):
                mid = 0.5 * (lo + hi)
                if ks_ * np.sin(mid) < m_ * np.sin(phi - mid): lo = mid
                else: hi = mid
            th = lo
            if sn > 1e-9 and th > 0:
                k = k / sn; K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
                R = (np.eye(3) + np.sin(th) * K + (1 - np.cos(th)) * K @ K) @ R
        out[bi] = (R, pos, P); todo += ks
    return out


def bake_hang(J, V, N, conv, c, scale=1.0):
    """the chain's joints and skin moved into jig_hang_pose (linear blend by the chain's skin weights); returns (chain, V, N, degrees
    the tip moved)"""
    pose = jig_hang_pose(J, scale)
    chain = [(bi, nm, pb, [float(x) for x in pose[bi][2]]) for bi, nm, pb, pos in J['chain']]
    V, N = np.array(V, float), np.array(N, float); kind = conv.chain_kind
    for i in np.nonzero((conv.chain_W > 0).any(1))[0]:
        dv, R_ = np.zeros(3), np.zeros((3, 3)); wsum = 0.0
        for k in range(conv.chain_W.shape[1]):
            bi = int(conv.chain_B[i, k]); w = float(conv.chain_W[i, k])
            if w <= 0 or kind[bi] != c or bi not in pose: continue
            R, P0, P1 = pose[bi]; dv += w * (R @ (V[i] - P0) + P1 - V[i]); R_ += w * R; wsum += w
        if wsum <= 0: continue
        V[i] = V[i] + dv; R_ += (1.0 - min(1.0, wsum)) * np.eye(3); n_ = R_ @ N[i]; N[i] = n_ / max(np.linalg.norm(n_), 1e-9)
    moved = max((float(np.degrees(np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1)))) for R, _, _ in pose.values()), default=0.0)
    return chain, V, N, moved


def _tuned_settings(chain, r, J=None):
    """_jig_settings, then the catalog's per-model "jiggle_tune" for this chain (jiggle review 16 Dec 2026): {"<regex on the chain's root bone, or *>":
    {"stiff": x, "tip": x, "damp": x, "angle": x}} multiplies the stiffnesses, tip mass, damping and every swing limit"""
    out = _jig_settings(chain, r, J)
    for k, t in ((J or {}).get('tune') or {}).items():
        if k != '*' and not re.search(k, (J or {}).get('root_name', '')): continue
        f = lambda keys, m: [out.__setitem__(x, '%.2f' % (float(out[x]) * m)) for x in keys if x in out]
        f(('yaw_stiffness', 'pitch_stiffness', 'along_stiffness'), t.get('stiff', 1.0)); f(('tip_mass',), t.get('tip', 1.0))
        f(('yaw_damping', 'pitch_damping', 'along_damping'), t.get('damp', 1.0)); f(('angle_limit', 'min_yaw', 'max_yaw', 'min_pitch', 'max_pitch'), t.get('angle', 1.0))
        if t.get('rigid_frac'):        # the first part of the chain held as modelled ("first 30% of length should be at a 35 degree angle or so backwards", Jinx)
            up = lambda x: next((y for y in chain if y[0] == x[2]), None) if x[2] is not None else None
            k_, x = 0, r
            while up(x) is not None: k_ += 1; x = up(x)
            n_, y = 0, x
            while True:
                y = next((z for z in chain if z[2] == y[0]), None)
                if y is None: break
                n_ += 1
            if k_ < t['rigid_frac'] * (n_ + 1): out = {'jiggle_type': '0', 'length': out.get('length', '10.0'), 'tip_mass': '0.0'}
    return out


def _jig_settings(chain, r, J=None):
    """a joint's jiggle settings: JIGGLE_ROOT on the first joint of a tail (or of a branch off a hub); the per-joint angle limit shrinks on
    long tails so a whole tail curls at most JIGGLE_CURL degrees, and their damping rises (Ahri's nine-joint tails curled round to her toes
    and were "a bit dramatic when running", skink52 16 Dec 2026; Pur's six-joint tail was "great")"""
    kids = lambda b: [x for x in chain if x[2] == b]
    hub = lambda b: len(kids(b)) > 1
    def depth(b): return 1 + max((depth(x[0]) for x in kids(b)), default=0)
    first = r[2] is None or hub(r[2])
    start = r
    while start[2] is not None and not hub(start[2]): start = next(x for x in chain if x[0] == start[2])
    n = depth(start[0])
    J = J or {}
    if r[0] in J.get('gmod', {}): return gmod_jiggle(J['gmod'][r[0]], J.get('size', 1.0))
    seg = seg_len(chain, r)
    if J.get('preset'):
        P = JIG_PRESET[J['preset']]
        out = {k: '%.1f' % v if isinstance(v, float) else v for k, v in P.items() if k != 'sag'}
        out['tip_mass'] = '%.1f' % (P['sag'] * P['pitch_stiffness'] * seg); out['length'] = '%.2f' % seg
        if first: out.update(J.get('root', {}))
    else: out = dict(JIGGLE_SET, **(dict(JIGGLE_ROOT, **J.get('root', {})) if first else {}))
    out.setdefault('jiggle_type', str(JIGGLE_TYPE))
    curl = J.get('curl') or (JIGGLE_CURL if n <= 6 else JIGGLE_CURL_LONG)       # Ahri's tails tucked under her legs on jumps at 190 (16 Dec 2026)
    a0 = float(out['angle_limit']) if J.get('preset') else float(JIGGLE_SET['angle_limit'])
    r0 = float((J.get('root') or {}).get('angle_limit', a0 if J.get('preset') else JIGGLE_ROOT['angle_limit']))
    if not first and n > 1: out['angle_limit'] = '%.1f' % min(a0, (curl - r0) / (n - 1))
    # long tails whip out sideways when running (Ahri, in game 16 Dec 2026: resting good, "still wild when running"): past six joints
    # damping rises with the square of the length, stiffness with the 1.5 power, and the root's swing shrinks
    k = max(1.0, n / 6.0)
    for d in ('yaw_damping', 'pitch_damping'): out[d] = '%.1f' % (float(out[d]) * k * k)
    for d in ('yaw_stiffness', 'pitch_stiffness'): out[d] = '%.1f' % (float(out[d]) * k ** 1.5)
    if first: out['angle_limit'] = '%.1f' % (float(out['angle_limit']) / k)
    if n > 6 and not J.get('preset'):       # long tails still tucked under the legs on jumps: they hold their fan up (pitch) more than they swing aside (yaw),
                    # with a light tip ("would prefer if they splay out a little more than they tuck behind her", skink52 16 Dec 2026)
        out['pitch_stiffness'] = '%.1f' % (float(out['pitch_stiffness']) * JIGGLE_LONG_PITCH)
        out['yaw_stiffness'] = out['pitch_stiffness']        # ... and keep their spacing sideways too
        out['tip_mass'] = JIGGLE_LONG_TIP
    if J.get('scale', 1.0) < 1.0: out['angle_limit'] = '%.1f' % max(2.0, float(out['angle_limit']) * J['scale'])
    if first and r[2] is not None and hub(r[2]):     # a branch off a hub swings at most half the gap to its nearest sibling (Ahri's
        def way(b):                                  # nine tails crossed over each other: "get the tails to not overlap as much")
            e = next(x for x in chain if x[0] == b); k_ = kids(b)
            d = (np.asarray(k_[0][3]) - np.asarray(e[3])) if k_ else np.asarray(e[3]) - np.asarray(next(x for x in chain if x[0] == e[2])[3])
            return d / max(np.linalg.norm(d), 1e-9)
        sib = [x for x in kids(r[2]) if x[0] != r[0]]
        if sib:
            gap = min(np.degrees(np.arccos(np.clip(way(r[0]) @ way(x[0]), -1, 1))) for x in sib)
            out['angle_limit'] = '%.1f' % max(4.0, min(float(out['angle_limit']), gap / 2))
    return out


JIGGLE_CURL = 190.0


def jig_settle(J, scale, g=(0.0, 0.0, -1.0)):
    """[(posed point, is the chain's attachment)] of a chain settled under gravity in the bind pose: each joint turns from where its parent
    carries it towards straight down by JIG_SAG of the gap, at most its angle_limit x scale (cs2view's preview does the same)"""
    chain = J['chain']; by = {e[0]: e for e in chain}; kids = {}
    for e in chain: kids.setdefault(e[2], []).append(e)
    pts, done, todo = [], {}, list(kids.get(None, []))
    g = np.asarray(g, float); g = g / np.linalg.norm(g)
    while todo:
        e = todo.pop(0); bi, nm, pb, pos = e; pos = np.asarray(pos, float)
        if pb is None: P, R = pos, np.eye(3)
        else:
            Pp, Rp = done[pb]; P = Pp + Rp @ (pos - np.asarray(by[pb][3], float)); R = Rp
        ks = kids.get(bi, [])
        d = (np.mean([x[3] for x in ks], 0) - pos) if ks else (pos - np.asarray(by[pb][3], float) if pb is not None else np.array([0, 0, -1.0]))
        L = np.linalg.norm(d); u = R @ (d / max(L, 1e-9))
        st = jig_settings(chain, e, dict(J, scale=1.0))   # GMod bones without an angle constraint: use the widest yaw/pitch limit, else 90
        lim = np.radians(float(st.get('angle_limit', max([abs(float(st[k])) for k in ('min_yaw', 'max_yaw', 'min_pitch', 'max_pitch') if k in st] or [90]))) * scale)
        k = np.cross(u, g); sn = np.linalg.norm(k); ang = np.arctan2(sn, float(u @ g)); th = min(lim, ang * 0.85)
        if sn > 1e-9 and th > 0:
            k = k / sn; K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
            R = (np.eye(3) + np.sin(th) * K + (1 - np.cos(th)) * K @ K) @ R
        done[bi] = (P, R)
        seg = R @ (d / max(L, 1e-9)) * L
        pts += [(P + f * seg, pb is None and f < 0.5) for f in (0.33, 0.66, 1.0)]
        todo += ks
    return pts


JIG_CLEAR_MIN = 0.3

# GMod's own jiggle (skink52 16 Dec 2026: "copy the properties and scale them to cs2 so that the jiggle bones will behave as they did in
# gmod"; Pur's GMod tail - tip mass 250, stiffness 35/55, damping 7, 40 degrees, +-80 yaw/pitch - "was actually accurate"): a source
# bone with a $jigglebone (mdljiggle.py reads it from the .mdl) gets the author's settings as they are, lengths and tip mass scaled with
# the model. Kinds the converter can't place (boing) swing as flexible.
def gmod_jiggle(d, size=1.0):
    k = d['kind']; f = lambda v: '%.2f' % v
    out = {'jiggle_type': '0' if 'rigid' in k and 'flexible' not in k else '1', 'length': f(d['length'] * size), 'tip_mass': f(d['tip_mass'] * size)}
    if 'rigid' in k and 'flexible' not in k: return out
    for a in ('yaw_stiffness', 'yaw_damping', 'pitch_stiffness', 'pitch_damping', 'along_stiffness', 'along_damping'): out[a] = f(d[a])
    out['allow_flex_length'] = 'false' if 'length_constraint' in k else 'true'
    out['has_angle_constraint'] = 'true' if 'angle_constraint' in k else 'false'
    if 'angle_constraint' in k: out['angle_limit'] = f(d['angle_limit'])
    for ax in ('yaw', 'pitch'):
        on = ax + '_constraint' in k; out['has_%s_constraint' % ax] = 'true' if on else 'false'
        if on:
            for a in ('min_' + ax, 'max_' + ax, ax + '_friction', ax + '_bounce'): out[a] = f(d[a])
    if 'base_spring' in k:
        out['has_base_spring'] = 'true'
        for a, b in (('base_mass', 'base_mass'), ('base_stiffness', 'base_stiffness'), ('base_damping', 'base_damping'),
                     ('base_left_min', 'base_min_left'), ('base_left_max', 'base_max_left'), ('base_left_friction', 'base_left_friction'),
                     ('base_up_min', 'base_min_up'), ('base_up_max', 'base_max_up'), ('base_up_friction', 'base_up_friction'),
                     ('base_forward_min', 'base_min_forward'), ('base_forward_max', 'base_max_forward'), ('base_forward_friction', 'base_forward_friction')):
            out[a] = f(d[b] * size if b in ('base_min_left', 'base_max_left', 'base_min_up', 'base_max_up', 'base_min_forward', 'base_max_forward') else d[b])
    return out


# Chains GMod gave no $jigglebone: GMod's typical settings for the kind of part (medians over the library's 9,582 GMod jiggle bones: hair
# stiffness 50 / damping 8 / 25 degrees, cloth 100 / 7 / 15), tails Pur's. The tip mass is set so a joint rests `sag` radians below
# where its parent carries it (static sag = tip mass / (stiffness x length)): Pur's tail 0.76 (her GMod values), hair 0.26, cloth 0.17.
JIG_PRESET = {
    'tail': {'sag': 0.76, 'yaw_stiffness': 35.0, 'yaw_damping': 7.0, 'pitch_stiffness': 55.0, 'pitch_damping': 7.0, 'along_stiffness': 100.0,
             'along_damping': 0.0, 'allow_flex_length': 'false', 'has_angle_constraint': 'true', 'angle_limit': 40.0, 'has_yaw_constraint': 'true',
             'min_yaw': -80.0, 'max_yaw': 80.0, 'has_pitch_constraint': 'true', 'min_pitch': -80.0, 'max_pitch': 80.0},
    'hair': {'sag': 0.26, 'yaw_stiffness': 50.0, 'yaw_damping': 8.0, 'pitch_stiffness': 50.0, 'pitch_damping': 8.0, 'along_stiffness': 100.0,
             'along_damping': 0.0, 'allow_flex_length': 'false', 'has_angle_constraint': 'true', 'angle_limit': 25.0},
    'cloth': {'sag': 0.17, 'yaw_stiffness': 100.0, 'yaw_damping': 7.0, 'pitch_stiffness': 100.0, 'pitch_damping': 7.0, 'along_stiffness': 100.0,
              'along_damping': 0.0, 'allow_flex_length': 'false', 'has_angle_constraint': 'true', 'angle_limit': 15.0}}


def seg_len(chain, r):
    """a chain joint's length: to the middle of its children, or for a tip the same as from its parent"""
    kids = [x for x in chain if x[2] == r[0]]; p = np.asarray(r[3], float)
    if kids: return max(0.5, float(np.linalg.norm(np.mean([x[3] for x in kids], 0) - p)))
    par = next((x for x in chain if x[0] == r[2]), None)
    return max(0.5, float(np.linalg.norm(p - np.asarray(par[3], float)))) if par else 4.0


def jig_clear_scale(J, V, N, conv):
    """the largest share (1 .. 0.1) of a chain's swing limits at which, hanging under gravity, it stays outside the body (skin that isn't
    on any swinging chain): a point is inside when it sits more than 1.5 u behind its nearest body vertex's surface, and at least 1 u
    deeper than at rest"""
    from scipy.spatial import cKDTree
    kind = conv.chain_kind; sw = (conv.chain_W * (kind[conv.chain_B] != '')).sum(1)
    body = sw < 0.05
    if body.sum() < 50: return 1.0
    Vb, Nb = V[body], N[body]; tree = cKDTree(Vb)
    def depth(scale, g):
        P = np.array([p for p, root in jig_settle(J, scale, g) if not root])
        if not len(P): return np.zeros(0)
        _, ix = tree.query(P)
        return np.einsum('ij,ij->i', P - Vb[ix], Nb[ix])
    rest = depth(0.0, (0, 0, -1))     # hair lying on the back in the model's own pose is not a fault: only points the swing pushes in
    # gravity straight down and tilted 35 degrees each way: a crouching or leaning body is gravity tilted against the bind pose (Jinx's
    # braids were clear standing and went through her thigh crouched)
    t = np.tan(np.radians(35)); G = [(0, 0, -1), (t, 0, -1), (-t, 0, -1), (0, t, -1), (0, -t, -1)]
    def inside(scale):
        for g in G:
            d = depth(scale, g)
            if len(d) and ((d < -1.5) & (d < rest - 1.0)).any(): return True
        return False
    if not inside(1.0): return 1.0
    for sc in (0.8, 0.6, 0.45):
        if not inside(sc): return sc
    return JIG_CLEAR_MIN               # still swings a little: a rigid braid reads as broken (Miku's twin tails clip even at x0.1)
# Swinging parts other than tails (skink52's review, 16 Dec 2026: Miku's hair, capes on Batman/Superman/The Foundation, DJ Sona's streaks,
# Naruto's headband straps, Kazan's strings, tails rigged with plain names): a chain of two or more bones the converter has no CS2 joint for,
# named like hair/cape/strap or plainly numbered (bone.004, joint83, head_0.010), hung from the CS2 joint its parent follows. They bend
# less than a tail (SWING_CURL over the whole chain, SWING_ROOT at the root) so hair stays off the face and capes off the legs.
JIGGLE_SWING = os.environ.get('PM_JIGGLE_SWING', '1') != '0'
SWING_MIN = 8                    # skinned vertices (Naruto's headband straps are small)
SWING_KEY = re.compile(r'(?i)hair|pony|bang|fringe|braid|cape|cloak|cloth|skirt|scarf|strap|string|ribbon|streak|tassel|antenna|tail')
SWING_DUP = re.compile(r'^[A-Za-z_]+\d?\.\d{3}$')       # spine_1.001 ... (antimage's tails), pelvis.001 ...
SWING_CURL = 80.0
SWING_ROOT = {'angle_limit': '20.0'}
# long hair and ponytails held out straight back still ("hair ... mostly just needs to go down more - sticking straight back", Syndra;
# DJ Sona's streaks, Miss Fortune, skink52's re-review 16 Dec 2026): they may bend further to hang
HAIR_CURL = 150.0
HAIR_ROOT = {'angle_limit': '35.0'}
SWING_NAME = re.compile(r'(?i)hair|pony|bang|fringe|braid|cape|cloak|cloth|coat|skirt|scarf|strap|string|ribbon|band|antenna|streak|sash|tassel|'
                        r'chain|belt_?hang|robe|dress|tail|ear_?(tip|end)|^(bone|joint|head|head1)[ ._]?\d+([._]\d+)?$|^bone$')
SWING_NOT = re.compile(r'(?i)breast|butt|boob|chest|weapon|ik_|driver|jnt|lean_root|cam_|forward|twist|buffbone|_loc$|knee|elbow|ankle|clav|'
                       r'pelvis|scapula|trapez|dorsi|mouth|nose|face|eye|jaw|lid|brow|lip|cheek|teeth|tongue|finger|toe|thumb|root|armor|pouch|holster')


def swing_groups(conv, t):
    """[(c, share, host, droop)] for each chain of swinging bones that has no CS2 joint (see SWING_NAME); marks conv.chain_kind with c"""
    names = conv.names; par = [b['parent'] for b in conv.m.bones]; unk = set(conv.unknown)
    kind = conv.chain_kind
    cand = {i for i, n in enumerate(names) if n in unk and kind[i] == '' and (SWING_NAME.search(n) or SWING_DUP.search(n))
            and not (SWING_NOT.search(n) and not SWING_DUP.search(n))}
    cand |= {i for i, n in enumerate(names) if kind[i] == 'P'}                 # ponytails swing again with these softer settings
    gj = getattr(conv, 'gjig', {})
    cand |= {i for i, n in enumerate(names) if n in gj and n in unk and kind[i] == ''}   # whatever the author gave a $jigglebone
    kids = {}
    for i in cand:
        if par[i] in cand: kids.setdefault(par[i], []).append(i)
    roots = [i for i in cand if par[i] not in cand]
    if os.environ.get('PM_SWING_DEBUG'):
        for i, n in enumerate(names):
            if n in unk: sys.stderr.write('SWING %s <- %s cand=%s\n' % (n, names[par[i]] if par[i] >= 0 else '-', i in cand))
    out, B, W = [], conv.chain_B, conv.chain_W
    for k, r in enumerate(sorted(roots)):
        grp, todo = [], [r]
        while todo: x = todo.pop(); grp.append(x); todo += kids.get(x, [])
        n0 = names[r]                                 # how long a chain must be to count: a named one (hair, string) can be one bone
        need = 3 if SWING_DUP.search(n0) and not SWING_KEY.search(n0) else 1 if SWING_KEY.search(n0) else 2   # (Kazan's hair, strings);
        if any(names[x] in gj for x in grp): need = 1
        if len(grp) < need: continue                  # a numbered one two; a Blender copy of a body bone's name (spine_1.001) three
        a = par[r]
        while a >= 0 and conv.cs_by_bone[a] not in t.W: a = par[a]
        host = conv.cs_by_bone[a] if a >= 0 else 'pelvis'
        if host not in t.W: continue
        c = 'G%d' % k
        for x in grp: kind[x] = c
        m = np.zeros(len(names), bool); m[grp] = True
        sh_ = (W * m[B]).sum(1)
        if os.environ.get("PM_SWING_DEBUG"): sys.stderr.write("SWINGGRP %s %d bones, %d verts >0.5, %d >0\n" % (n0, len(grp), (sh_ > 0.5).sum(), (sh_ > 0).sum()))
        out.append((c, sh_, host, 0))
    return out


JIGGLE_CURL_LONG = 120.0    # tails of more than six joints
JIGGLE_LONG_PITCH, JIGGLE_LONG_TIP = 3.0, '15.0'


# Every JiggleBone compiles to a Cloth-flagged bone, and two or more of them crash other players' clients on mass model changes
# (docs/reference/cs2-gotchas.md, reproduced 18 Dec 2026). PM_JIGGLE_MAX=N (trial, 0 = no cap): at most N jiggle bones, each on the
# root of one chain (a tail first, then the longest chains); the rest of each chain follows its root rigidly (one stiff swing).
JIGGLE_MAX = int(os.environ.get('PM_JIGGLE_MAX', '0'))


def cap_jiggle(jig, n):
    """{chain key: J} -> the n chains that keep a jiggle bone (add_jiggle_list then writes their root joint only)"""
    keys = sorted(jig, key=lambda c: (c != 'T', -len(jig[c]['chain'])))[:n]
    return {c: jig[c] for c in keys}


def add_jiggle_list(txt, jig):
    """a JiggleBoneList (cloth jiggle bones) before the AnimConstraintList: one per chain root"""
    if JIGGLE_MAX: jig = cap_jiggle(jig, JIGGLE_MAX)
    items = ''.join('''					{
						_class = "JiggleBone"
						name = "jiggle_%s_%s"
						jiggle_root_bone = "%s"
%s					},
''' % (c, r[1], JIG_PREFIX + r[1], ''.join('\t\t\t\t\t\t%s = %s\n' % kv for kv in jig_settings(J['chain'], r, J).items())) for c, J in jig.items() for r in J['chain'] if jig_root(J['chain'], r) and (not JIGGLE_MAX or r is J['chain'][0]))
    block = '''			{
				_class = "JiggleBoneList"
				children = 
				[
%s				]
			},
''' % items
    i = txt.index('_class = "AnimConstraintList"'); ls = txt.rfind('{', 0, i); ls = txt.rfind('\n', 0, ls) + 1
    return txt[:ls] + block + txt[ls:]


JIGGLE_TYPE = int(os.environ.get('PM_JIGGLE_TYPE', '1'))
# a soft, heavy-tipped chain that sags under gravity (the compiler's defaults were "super stiff and reactive, and don't naturally fall
# back towards where gravity would logically move them", skink52 in game 16 Dec 2026). PM_JIGGLE_SET="key=value,..." overrides.
# Per joint (16 Dec pm): a lighter tip and a 30 degree limit per joint (35 at the root) so a resting tail curves down behind instead of
# falling into the buttocks.
JIGGLE_SET = {'tip_mass': '40.0', 'yaw_stiffness': '25.0', 'yaw_damping': '8.0', 'pitch_stiffness': '25.0', 'pitch_damping': '8.0',
              'along_stiffness': '100.0', 'along_damping': '10.0', 'allow_flex_length': 'false', 'has_angle_constraint': 'true', 'angle_limit': '30.0'}
JIGGLE_ROOT = {'angle_limit': '35.0', 'yaw_stiffness': '40.0', 'pitch_stiffness': '40.0'}
JIGGLE_SET.update(dict(kv.split('=', 1) for kv in os.environ.get('PM_JIGGLE_SET', '').split(',') if '=' in kv))     # 0 rigid, 1 flexible, 2 neither (the compiler's list order)


def hair_constraints(hair):
    """vmdl text: an aim constraint per hair hank (gmH_<c> at gmT_<c>, x axis)"""
    out = []
    for c, h in hair.items():
        a = mat_angles(hank_R(h['dir'])); piv = h['piv']
        out.append('''					{
						_class = "AnimConstraintAim"
						children = 
						[
							{
								_class = "AnimConstraintSlave"
								parent_bone = "%s"
								weight = 1.0
								relative_origin = [ %.6f, %.6f, %.6f ]
								relative_angles = [ %.6f, %.6f, %.6f ]
							},
							{
								_class = "AnimConstraintBoneInput"
								parent_bone = "%s"
								weight = 1.0
								relative_origin = [ 0.0, 0.0, 0.0 ]
								relative_angles = [ 0.0, 0.0, 0.0 ]
							},
							{
								_class = "AnimConstraintBoneInput"
								parent_bone = "root_motion"
								weight = 0.0
								relative_origin = [ 0.0, 0.0, 0.0 ]
								relative_angles = [ 0.0, 0.0, 0.0 ]
							},
						]
						aim_offset = [ 0.0, 0.0, 0.0 ]
						up_vector = [ 0.0, 0.0, 1.0 ]
						up_type = 2
					},
''' % ((HAIR_PREFIX + c,) + tuple(map(float, piv)) + a + (HAIR_TARGET + c,)))
    return ''.join(out)


def add_shadow(dm, t, order, jidx):
    """add the gm_ joints to the DMX skeleton; returns {CS2 joint: index of its gm_ joint}"""
    sk = dm.root['skeleton']
    joints = {j.name: j for j in sk['jointList'] if j.type == 'DmeJoint'}
    proto = joints['pelvis']
    made, out = {}, {}
    for j in order:
        p = t.parent.get(j)
        if j == 'pelvis' or p not in made:              # gm_pelvis (or an orphan) hangs off CS2's pelvis, so it moves with the body
            host, (Rp, tp) = joints['pelvis'], t.stock.W['pelvis']
        else:
            host, (Rp, tp) = made[p], t.W[p]
        R, pos = t.W[j]
        e = Element('DmeJoint', SHADOW + j)
        for k, (ty, v) in proto.attrs.items(): e.attrs[k] = [ty, copy.copy(v)]
        tr = Element('DmeTransform', SHADOW + j)
        for k, (ty, v) in proto['transform'].attrs.items(): tr.attrs[k] = [ty, v]
        lp, lq = Rp.T @ (pos - tp), mat_quat(Rp.T @ R)
        old = proto['transform']['position']
        try: tr['position'] = type(old)(tuple(map(float, lp)))
        except Exception: tr['position'] = tuple(map(float, lp))
        oq = proto['transform']['orientation']
        try: tr['orientation'] = type(oq)(lq)
        except Exception: tr['orientation'] = lq
        e['transform'] = tr; e['children'] = []
        host['children'] = list(host['children'] or []) + [e]
        sk['jointList'] = list(sk['jointList']) + [e]
        made[j] = e; out[j] = len(sk['jointList']) - 1
    if 'wpn' in joints and 'hand_R' in made:       # gm_wpn: the weapon's bone, moved with the visible hand (shadow_constraints)
        R, pos = t.stock.W['wpn']; Rp, tp = t.stock.W['root_motion'] if 'root_motion' in joints else (np.eye(3), np.zeros(3))
        host = joints['root_motion'] if 'root_motion' in joints else joints['pelvis']
        e = Element('DmeJoint', SHADOW + 'wpn')
        for k, (ty, v) in proto.attrs.items(): e.attrs[k] = [ty, copy.copy(v)]
        tr = Element('DmeTransform', SHADOW + 'wpn')
        for k, (ty, v) in proto['transform'].attrs.items(): tr.attrs[k] = [ty, v]
        lp, lq = Rp.T @ (pos - tp), mat_quat(Rp.T @ R)
        try: tr['position'] = type(proto['transform']['position'])(tuple(map(float, lp)))
        except Exception: tr['position'] = tuple(map(float, lp))
        try: tr['orientation'] = type(proto['transform']['orientation'])(lq)
        except Exception: tr['orientation'] = lq
        e['transform'] = tr; e['children'] = []
        host['children'] = list(host['children'] or []) + [e]
        sk['jointList'] = list(sk['jointList']) + [e]
    return out


def shadow_constraints(t, order):
    """vmdl text: one orient constraint per gm_ joint (copies its CS2 joint's turn)"""
    out = []
    for j in order:
        R, pos = t.W[j]; a = mat_angles(R)
        out.append('''					{
						_class = "AnimConstraintOrient"
						children = 
						[
							{
								_class = "AnimConstraintSlave"
								parent_bone = "%s"
								weight = 1.0
								relative_origin = [ %.6f, %.6f, %.6f ]
								relative_angles = [ %.6f, %.6f, %.6f ]
							},
							{
								_class = "AnimConstraintBoneInput"
								parent_bone = "%s"
								weight = 1.0
								relative_origin = [ 0.0, 0.0, 0.0 ]
								relative_angles = [ 0.0, 0.0, 0.0 ]
							},
						]
						up_vector = [ 0.0, 0.0, 0.0 ]
					},
''' % ((SHADOW + j,) + tuple(map(float, pos)) + a + (j,)))
    if 'hand_R' in order and 'wpn' in t.stock.W:
        # the gun follows the visible right hand: gm_wpn = wpn + (gm_hand_R - hand_R) (weights 1, 1, -1), turned as wpn
        R, pos = t.stock.W['wpn']; a = mat_angles(R)
        inp = lambda b, w: '''							{
								_class = "AnimConstraintBoneInput"
								parent_bone = "%s"
								weight = %.1f
								relative_origin = [ 0.0, 0.0, 0.0 ]
								relative_angles = [ 0.0, 0.0, 0.0 ]
							},
''' % (b, w)
        slave = '''							{
								_class = "AnimConstraintSlave"
								parent_bone = "%s"
								weight = 1.0
								relative_origin = [ %.6f, %.6f, %.6f ]
								relative_angles = [ %.6f, %.6f, %.6f ]
							},
''' % ((SHADOW + 'wpn',) + tuple(map(float, pos)) + a)
        for cls, ins in (('AnimConstraintPoint', inp('wpn', 1) + inp(SHADOW + 'hand_R', 1) + inp('hand_R', -1)), ('AnimConstraintOrient', inp('wpn', 1))):
            out.append('''					{
						_class = "%s"
						children = 
						[
%s%s						]
						up_vector = [ 0.0, 0.0, 0.0 ]
					},
''' % (cls, slave, ins))
    return ''.join(out)


def append_constraints(txt, block):
    """put block at the end of the vmdl's AnimConstraintList (after the template's twist constraints, which it reads)"""
    i = txt.index('_class = "AnimConstraintList"'); i = txt.index('[', i)
    depth, k = 0, i
    while True:
        c = txt[k]
        if c == '[': depth += 1
        elif c == ']':
            depth -= 1
            if depth == 0: break
        k += 1
    ls = txt.rfind('\n', 0, k) + 1
    return txt[:ls] + block + txt[ls:]


def write_dmx(tpl, path, name, V, N, cuv, mats, sets, weights, joints=None, shadow=None):
    """the template's first mesh gets this geometry (one DMX vertex per input vertex), its other meshes go.
    weights: per vertex [(joint, w), ...]. Faces are re-wound counter-clockwise from the normals' side if needed."""
    agree = 0
    for faces in sets:
        f = np.asarray(faces)
        if not len(f): continue
        p = V[f]; n = N[f].sum(1)
        agree += int(np.sign((np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]) * n).sum(1)).sum())
    flipped = agree < 0
    if flipped: sets = [np.asarray(f)[:, [0, 2, 1]] for f in sets]
    # then triangle by triangle: one wound against its own corners' normals faces inward. GMod lights by the normals (and $nocull
    # draws it anyway); CS2 culls it, or with F_RENDER_BACKFACES lights it as a back face (Robotnik's boots: 47% of them, 15 Dec 2026)
    out = []
    for faces in sets:
        f = np.asarray(faces)
        if len(f):
            p = V[f]; n = N[f].sum(1)
            bad = (np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]) * n).sum(1) < 0
            if bad.any(): f = f.copy(); f[bad] = f[bad][:, [0, 2, 1]]
        out.append(f)
    sets = out
    UV = np.asarray(cuv, float)
    tan = np.zeros((len(V), 3))
    for faces in sets:
        f = np.asarray(faces)
        if not len(f): continue
        p0, p1, p2 = V[f[:, 0]], V[f[:, 1]], V[f[:, 2]]; t0, t1, t2 = UV[f[:, 0]], UV[f[:, 1]], UV[f[:, 2]]
        e1, e2, d1, d2 = p1 - p0, p2 - p0, t1 - t0, t2 - t0
        r = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]; ok = np.abs(r) > 1e-12
        tv = np.zeros_like(e1); tv[ok] = (e1[ok] * d2[ok, 1:2] - e2[ok] * d1[ok, 1:2]) / r[ok, None]
        for k in range(3): np.add.at(tan, f[:, k], tv)
    tan -= N * (tan * N).sum(1, keepdims=True)
    ln = np.linalg.norm(tan, axis=1); bad = ln < 1e-9
    tan[bad] = np.cross(N[bad], [0, 0, 1]) + 1e-6; tan /= np.linalg.norm(tan, axis=1, keepdims=True)
    dm = dmx9.DMX.load(tpl)
    meshes = [e for e in dm.elements if e.type == 'DmeMesh']
    mesh = meshes[0]
    vd = mesh['currentState'] or next(e for e in dm.elements if e.type == 'DmeVertexData')
    model = dm.root['model']
    gone = [c for c in model['children'] if c is not None and c.type == 'DmeDag' and any(c.get('shape') is x for x in meshes[1:])]
    if gone:
        model['children'] = [c for c in model['children'] if not any(c is g for g in gone)]
        model['jointList'] = [j for j in model['jointList'] if not any(j is g for g in gone)]
        model['baseStates'] = model['baseStates'][:len(model['baseStates']) - len(gone)]
    jidx = {j.name: i for i, j in enumerate(dm.root['skeleton']['jointList']) if j.type == 'DmeJoint'}
    if joints:            # own joints: {joint: (R world, position world)}; local position in the parent's frame, orientation kept
        def place(j, pw):
            if j.name in joints:
                pos = joints[j.name][1] if pw is None else pw[0].T @ (joints[j.name][1] - pw[1])
                old = j['transform']['position']
                try: j['transform']['position'] = type(old)(tuple(map(float, pos)))
                except Exception: j['transform']['position'] = tuple(map(float, pos))
            for c in j['children'] or []:
                if c.type == 'DmeJoint': place(c, joints.get(j.name))
        for c in dm.root['skeleton']['children']:
            if c.type == 'DmeJoint': place(c, None)
    if shadow is not None:            # (template with own joints, joint order): mesh on the gm_ chain, CS2's joints left where they are
        jidx = dict(jidx); jidx.update({j: i for j, i in add_shadow(dm, shadow[0], shadow[1], jidx).items()})
        if len(shadow) > 2 and shadow[2]: jidx.update(add_left(dm, shadow[0], shadow[2]))     # the left arm's skin on its gmL_ leaves
        if len(shadow) > 3 and shadow[3]: jidx.update(add_hair(dm, shadow[0], shadow[3]))     # long hair on its gmH_ aim joints
        if len(shadow) > 4 and shadow[4]: jidx.update(add_jiggle(dm, shadow[0], shadow[4]))   # tail / ponytail chains (gmJ_)
    fs0 = mesh['faceSets'][0]
    n = len(V); jc = vd['jointCount']
    vd['position$0'] = [tuple(map(float, x)) for x in V]
    vd['normal$0'] = [tuple(map(float, x)) for x in N]
    vd['texcoord$0'] = [(float(u), float(1 - v) if vd.get('flipVCoordinates') else float(v)) for u, v in UV]
    vd['tangent$0'] = [tuple(map(float, x)) + (1.0,) for x in tan]
    wts, ids = [], []
    for w in weights:
        w = w[:jc]; tot = sum(x for _, x in w) or 1.0
        wts += [x / tot for _, x in w] + [0.0] * (jc - len(w)); ids += [jidx[j] for j, _ in w] + [0] * (jc - len(w))
    vd['blendweights$0'] = wts; vd['blendindices$0'] = ids
    seq = list(range(n))
    for k in ('position$0Indices', 'normal$0Indices', 'texcoord$0Indices', 'tangent$0Indices'): vd[k] = seq
    new_sets = []
    for mat, faces in zip(mats, sets):
        fs = Element('DmeFaceSet', 'faceSet')
        for k, (t, v) in fs0.attrs.items(): fs.attrs[k] = [t, copy.copy(v)]
        me = Element('DmeMaterial', 'material')
        for k, (t, v) in fs0['material'].attrs.items(): me.attrs[k] = [t, v]
        me['mtlName'] = mat.replace('/', '\\')
        fs['material'] = me
        fl = []
        for f in np.asarray(faces).tolist(): fl += f + [-1]
        fs['faces'] = fl
        new_sets.append(fs)
    mesh['faceSets'] = new_sets
    mesh.name = name
    for e in dm.elements:
        if e.type == 'DmeDag' and e.get('shape') is mesh: e.name = name
    dm.save(path)
    return sets, flipped


# ---------------------------------------------------------------- one model
def eye_uvs(conv, eyeball, V):
    """Source projects the iris onto the eyeball: u, v = (point - eye centre) . (right, up) * iris_scale + 0.5"""
    m = conv.m
    Bw = m.bones[eyeball['bone']]['world']
    org = conv.tr_by_bone[eyeball['bone']]
    o16 = conv.G @ (Bw[:, :3] @ eyeball['org'] + Bw[:, 3]); o16[2] -= conv.floor
    o = Converter.move(o16[None], org, conv.girth)[0]
    R = org['R'] @ conv.G @ Bw[:, :3]
    fwd = unit(R @ eyeball['forward']); up = unit(R @ eyeball['up'])
    right = unit(np.cross(fwd, up)); up = unit(np.cross(right, fwd))
    s = eyeball['iris_scale'] / max(conv.girth, 1e-6)
    d = V - o
    return np.stack([0.5 + (d @ right) * s, 0.5 - (d @ up) * s], 1).clip(0.002, 0.998)


LIMB_PARAM = {}
for _s in 'LR':
    for _j, _v in ((f'arm_upper_{_s}', 0.0), (f'arm_upper_{_s}_TWIST', 0.5), (f'arm_upper_{_s}_TWIST1', 1.0), (f'arm_lower_{_s}', 1.0),
                   (f'arm_lower_{_s}_TWIST', 1.5), (f'arm_lower_{_s}_TWIST1', 2.0), (f'hand_{_s}', 2.0)):
        LIMB_PARAM[_j] = ('arm_' + _s, _v)
    for _j, _v in ((f'leg_upper_{_s}', 0.0), (f'leg_upper_{_s}_TWIST', 0.5), (f'leg_upper_{_s}_TWIST1', 1.0), (f'leg_lower_{_s}', 1.0)):
        LIMB_PARAM[_j] = ('leg_' + _s, _v)


def twist_param(w):
    """per limb: how far down its twist chain the vertex is (arm: upper arm 0..1, forearm 1..2), for vertices mostly on that limb"""
    tot = sum(x for _, x in w) or 1.0
    acc = {}
    for j, x in w:
        if j in LIMB_PARAM:
            limb, v = LIMB_PARAM[j]; a = acc.setdefault(limb, [0.0, 0.0]); a[0] += x; a[1] += x * v
    return {limb: a[1] / a[0] for limb, a in acc.items() if a[0] / tot > 0.5}


def subdivide_twist(V, N, UV, W, sets, max_step=TWIST_STEP if 'TWIST_STEP' in globals() else 0.34, passes=3):
    """Low-poly limbs with a vertex ring only at each end (e.g. a forearm: elbow ring on arm_lower, wrist ring on its TWIST1) fold into a
    flat twisted ribbon when CS2 rolls the limb. Triangles where the twist changes by more than max_step along an edge are split in four
    (shared midpoints, so no cracks; midpoint weights = the average of the ends, so the roll is spread over the new rings).
    Returns V, N, UV, W, sets and the number of triangles added."""
    V = [v for v in V]; N = [n for n in N]; UV = [u for u in UV]; W = [list(w) for w in W]
    added = 0
    for _ in range(passes):
        tp = [twist_param(w) for w in W]
        def steep(a, b):
            for k, ta in tp[a].items():
                tb = tp[b].get(k)
                if tb is not None and abs(ta - tb) > max_step: return True
            return False
        mid = {}
        def midpoint(a, b):
            key = (min(a, b), max(a, b))
            if key not in mid:
                V.append((V[a] + V[b]) / 2); n = N[a] + N[b]; N.append(n / (np.linalg.norm(n) or 1)); UV.append((np.asarray(UV[a]) + np.asarray(UV[b])) / 2)
                acc = {}
                for j, x in W[a] + W[b]: acc[j] = acc.get(j, 0.0) + x / 2
                W.append(sorted(acc.items(), key=lambda x: -x[1])[:3]); mid[key] = len(V) - 1
            return mid[key]
        new_sets, split_any = [], False
        for faces in sets:
            out = []
            for f in np.asarray(faces).tolist():
                # split only the steep edges (a neighbour sharing the edge splits it the same way: no T-junctions, no cracks)
                e = [steep(f[k], f[(k + 1) % 3]) for k in range(3)]
                n = sum(e)
                if n == 0: out.append(f); continue
                split_any = True
                if n == 3:
                    a_, b_, c_ = f; ab, bc, ca = midpoint(a_, b_), midpoint(b_, c_), midpoint(c_, a_)
                    out += [[a_, ab, ca], [ab, b_, bc], [ca, bc, c_], [ab, bc, ca]]; added += 3; continue
                k = e.index(True) if n == 1 else e.index(False)      # rotate so the special edge comes first
                a_, b_, c_ = f[k], f[(k + 1) % 3], f[(k + 2) % 3]
                if n == 1:                                            # a-b steep: two triangles
                    m = midpoint(a_, b_); out += [[a_, m, c_], [m, b_, c_]]; added += 1
                else:                                                 # b-c and c-a steep (a-b not): three triangles
                    m1, m2 = midpoint(b_, c_), midpoint(c_, a_); out += [[a_, b_, m1], [a_, m1, m2], [m2, m1, c_]]; added += 2
            new_sets.append(np.array(out, int))
        sets = new_sets
        if not split_any: break
    return np.array(V), np.array(N), np.array(UV), W, sets, added


def finger_fit(t, V, W):
    """per hand: median over finger segments of the distance (u) between the segment's skin centre and its CS2 finger bone (bone to
    next joint). Skin centred off the bone it bends about gets thrown when CS2 curls the fingers (the "wrung fingers" bug)."""
    groups = {}
    for i, w in enumerate(W):
        if not w: continue
        j = max(w, key=lambda x: x[1])[0]
        if j.startswith('finger') and '_meta_' not in j: groups.setdefault(j, []).append(i)
    out = {}
    for s_ in 'LR':
        d = []
        for j, idx in groups.items():
            if not j.endswith('_' + s_) or len(idx) < 4: continue
            k = int(j.split('_')[2]); nxt = j.replace('_%d_' % k, '_%d_' % (k + 1))
            a = t.J(j); b = t.J(nxt) if nxt in t.W else a
            c = V[idx].mean(0); ab = b - a; u = np.clip(((c - a) @ ab) / max(ab @ ab, 1e-9), 0, 1)
            d.append(np.linalg.norm(c - (a + u * ab)))
        out[s_] = round(float(np.median(d)), 2) if d else None
    return out


def eye_centre(conv):
    """mid point of the model's eyeballs on the CS2 skeleton (None if it has none)"""
    m = conv.m
    if not m.eyeballs: return None
    pts = []
    for e in m.eyeballs:
        Bw = m.bones[e['bone']]['world']
        o16 = conv.G @ (Bw[:, :3] @ e['org'] + Bw[:, 3]); o16[2] -= conv.floor
        pts.append(Converter.move(o16[None], conv.tr_by_bone[e['bone']], conv.girth)[0])
    return np.mean(pts, 0)


def head_hitbox_shift(conv, t, V, weights):
    """How far the head hit box must move to sit on this model's head (world, bind pose). The model keeps its own neck length, so its
    head isn't where a stock agent's is. From the eyes (vs CS2's eyeball joints) when the model has eyeballs, else from the centre of
    the head-weighted mesh below its top fifth (hats and hair left out) vs the stock body's."""
    e = eye_centre(conv)
    if e is not None:
        d = e - (t.J('eyeball_l') + t.J('eyeball_r')) / 2; how = 'eyes'
    else:
        def centre(P, W):
            hs = np.array([bool(w) and max(w, key=lambda x: x[1])[0].startswith('head') for w in W])
            H = P[hs]
            if len(H) < 4: return None                     # no head of its own (the B2 droid's sits in its chest)
            top = H[:, 2].max() - 0.2 * (H[:, 2].max() - H[:, 2].min())
            H = H[H[:, 2] < top]
            return (H.min(0) + H.max(0)) / 2 if len(H) else None
        c = centre(V, weights)
        if c is None:
            # no mesh on the head bone (the B2 droid: its "head" is the top block of its chest, the head bone floats in the air
            # above it): the head hit box goes on the top HEAD_TOP_BAND u of the body near the centre line, up to HEAD_HITBOX_MAX_NOHEAD
            top = V[:, 2].max()
            B = V[(V[:, 2] > top - HEAD_TOP_BAND) & (np.abs(V[:, 0]) < HEAD_TOP_BAND)]
            if len(B) < 4: return np.zeros(3), 'none (no head mesh found: stock head hit box)'
            d = (B.min(0) + B.max(0)) / 2 - centre(*t.mesh()); d[1] = 0.0
            n = np.linalg.norm(d)
            if n > HEAD_HITBOX_MAX_NOHEAD: d *= HEAD_HITBOX_MAX_NOHEAD / n
            return d, 'top of the body (no head mesh)'
        d = c - centre(*t.mesh()); how = 'head mesh'
        if hasattr(t, 'stock'): d = d - (t.J('head_0') - t.stock.J('head_0'))   # own joints: the capsule already moved with the head bone
    d[1] = 0.0                                              # stay on the centre line
    n = np.linalg.norm(d)
    if n < HEAD_HITBOX_MIN: return np.zeros(3), how + ' (within %.0f u: stock hit boxes kept)' % HEAD_HITBOX_MIN
    if n > HEAD_HITBOX_MAX: d *= HEAD_HITBOX_MAX / n
    return d, how


def shift_capsules(txt, t, bone, d):
    """move the HitboxCapsule entries on bone by world vector d (converted to the bone's bind-pose space)"""
    dl = t.W[bone][0].T @ d
    def fix(mo):
        blk = mo.group(0)
        if not re.search(r'parent_bone\s*=\s*"%s"' % re.escape(bone), blk, re.I): return blk
        def pt(m2):
            v = np.array([float(x) for x in m2.group(2).split(',')]) + dl
            return '%s[ %s ]' % (m2.group(1), ', '.join('%.3f' % x for x in v))
        return re.sub(r'(point[01]\s*=\s*)\[\s*([^\]]+)\]', pt, blk)
    return re.sub(r'_class = "HitboxCapsule".*?\}', fix, txt, flags=re.S)


LIMB_SEGMENTS = {f'{b}_{s}': f'{c}_{s}' for s in 'LR' for b, c in (('arm_upper', 'arm_lower'), ('arm_lower', 'hand'),
                                                                   ('leg_upper', 'leg_lower'), ('leg_lower', 'ankle'))}


def scale_all_capsules(txt, k):
    """every HitboxCapsule scaled by k about its bone (points and radius): a body much smaller or larger than an agent"""
    def fix(mo):
        blk = mo.group(0)
        def pt(m2):
            v = np.array([float(x) for x in m2.group(2).split(',')]) * k
            return '%s[ %s ]' % (m2.group(1), ', '.join('%.3f' % x for x in v))
        blk = re.sub(r'(point[01]\s*=\s*)\[\s*([^\]]+)\]', pt, blk)
        return re.sub(r'(radius\s*=\s*)([-\d.]+)', lambda m2: '%s%.3f' % (m2.group(1), float(m2.group(2)) * k), blk)
    return re.sub(r'_class = "HitboxCapsule".*?\}', fix, txt, flags=re.S)


def scale_capsules(txt, bone, k):
    """stretch the HitboxCapsule entries on a limb bone along the bone (its local x) by k: own joints with a longer or shorter limb"""
    def fix(mo):
        blk = mo.group(0)
        if not re.search(r'parent_bone\s*=\s*"%s"' % re.escape(bone), blk, re.I): return blk
        def pt(m2):
            v = np.array([float(x) for x in m2.group(2).split(',')]); v[0] *= k
            return '%s[ %s ]' % (m2.group(1), ', '.join('%.3f' % x for x in v))
        return re.sub(r'(point[01]\s*=\s*)\[\s*([^\]]+)\]', pt, blk)
    return re.sub(r'_class = "HitboxCapsule".*?\}', fix, txt, flags=re.S)


FLOOR_DROP = -1.0           # u: triangles with every corner below this are left out
FEET_DROP = 4.0             # u: ... or below this and carried by the torso
ISLAND_MAX, ISLAND_OUT = 64, 24.0   # ... or a loose piece of up to 64 vertices on the torso this far (u) out from the hips
HAIR_HANG = (2.0, 10.0)    # head-weighted hair this far below the neck joint (u) moves onto its hank's aim joint: from none to all
HAIR_SIDE, HAIR_MIN, HAIR_LONG = 2.5, 30, 12.0   # hank sides split at +-2.5 u; a hank needs 30 vertices reaching 12 u below the neck
HAIR_PREFIX, HAIR_TARGET, HAIR_DROP = 'gmH_', 'gmT_', 48.0
TAIL_DROOP = 55              # degrees below the horizontal a tail on its aim joint hangs
PONY_DROOP = 70              # ... and a ponytail
HEAD_FIT_MAX = 1.8          # a shadow model's head capsule grows with its head up to this; never shrinks (fair: a small head is no shield)
HIT_FLOOR = 0.85            # a shadow model's capsules together never under this share of an agent's volume (radii grown to meet it)
# Torso and head cover (skink52 17 Dec 2026: "expand hitboxes in the torso and head to minimum 80% of skin volume ... Tails and hair and
# cloaks dont need hitboxes, just around the hips to shoulders"). The head and spine/pelvis capsules grow until at least TORSO_HIT_COVER of
# the model's own head / chest / stomach volume lies inside the capsules of a fitting hit group (torso_cover; hitboxes.COVERED_BY): a slide
# onto the body first (HIT_COVER_SHIFT), then radius (one factor per group, by bisection, at most HIT_COVER_CAP x), then length (at most
# HIT_COVER_LEN_CAP x) only if the radius cap can't reach it; never shrunk. Groups follow CS2's hit groups (vmdl group_id): head = head_0,
# chest = spine_1..3, stomach = pelvis + spine_0; neck_0 (its own neck group) is never grown. Only core body counts: skin whose source bones
# are the ValveBiped pelvis / spine / neck / head (or face and body helpers: breasts, jaw ...), not hair, tails, capes, coats' tails,
# ears, wings, props (their own bones, or hair / cape materials), torso body no further out than HIT_COVER_REACH of a radius from its
# capsules and none below the crotch. Every step is checked against what a shot from the front or side hits first in CS2's rifle idle
# and crouch walk (hitboxes.hit_areas): growth stops where it would hide more than HIT_COVER_HEAD_LOSS of the head's area or take more
# than HIT_COVER_LIMB_LOSS of the arms' or legs'. PM_HIT_COVER=0 (or off / no / false) switches it all off (the conversion is then as
# before 17 Dec 2026); any other value is the target share.
def _env_share(name, default):
    v = os.environ.get(name, default).strip().lower()
    if v in ('', '0', 'off', 'no', 'false', 'none'): return 0.0
    try: return float(v)
    except ValueError: raise SystemExit('%s=%r: a share (0.8) or 0 / off' % (name, v))
TORSO_HIT_COVER = _env_share('PM_HIT_COVER', '0.80')
HIT_COVER_CAP = 2.5         # (1.6 until skink52 17 Dec 2026: "always reach 80%") a capsule's radius grows at most this much over the fitted set (a big prop or coat left on the spine can't blow the box up)
HIT_COVER_LEN_CAP = 1.8     # (1.4 until 17 Dec 2026) ... and then its length (torso capsules lie sideways: longer = wider shoulders / hips)
HIT_COVER_SHIFT = {'head': 6.0, 'chest': 4.0, 'stomach': 4.0}   # u: a group's capsules may slide this far (front / back and up / down) onto
                            # its body, to reach the cover with less growth (Peter Griffin's belly)
HIT_COVER_SHIFT_STEP = 1.0  # u: the slide grid
HIT_COVER_AIM = _env_share('PM_HIT_AIM', '0.95')   # skink52 17 Dec 2026: aim for 95% inside the air bound, TORSO_HIT_COVER (80%) is the floor
HIT_COVER_AIR_STEPS = (1.5, 2.0, 3.0)   # under the floor: the air bound loosens by these factors, in turn, until the floor is reached
HIT_COVER_AIR = 1.5         # u (scaled with the head height): a grown capsule may reach this far out of the body (or as far as the fitted one
                            # did); skink52 17 Dec 2026 in game: Scott's chest box stood out of his back, Baymax's rose over his shoulders
HIT_COVER_HEAD_TAKE = 0.05  # the torso capsules may take at most this much more of the head's volume than the fitted set did
HIT_COVER_REACH = 1.0       # torso body further out than this many radii beyond the fitted torso capsules is clothing or a prop
                            # (a ball gown, a coat's flare, a pack): left out of the measure (the caps could never reach it anyway)
HIT_COVER_GIVE_UP = 0.5     # a group still this far under the target with both caps (under 30%) is mostly not body: not grown (the
                            # crotch cut and HIT_COVER_REACH already take a dress or a coat out; this is the last stop for a prop on a spine bone)
HIT_COVER_HEAD_LOSS = 0.10  # growth may hide at most this share of the head's first-hit area (front / side, rifle idle / crouch walk)
HIT_COVER_LIMB_LOSS = 0.20  # ... and take at most this share of the arms' or the legs' first-hit area (a fat pelvis box over the thighs)
# The guard is OFF by default (skink52 17 Dec 2026: "always reach 80%"): the cover wins, and the head / limb first-hit losses are only
# measured and reported (hit_cover.first_hit_loss); losses over HIT_COVER_FLAG_HEAD / HIT_COVER_FLAG_LIMB are warned as egregious
# so they can be checked by hand. PM_HIT_GUARD=1 puts the guard back.
HIT_COVER_GUARD = os.environ.get('PM_HIT_GUARD', '0') == '1'
HIT_COVER_FLAG_HEAD, HIT_COVER_FLAG_LIMB = 0.25, 0.40
HIT_COVER_MIN = 50          # a cover group with fewer interior cells (0.75 u) than this is missing: warned, no hit_cover mark
HIT_COVER_MARK = 'hit_cover:'    # vmdl header line: the cover was applied, with per capsule the move / factors (fit_hitboxes.py --cover
                            # leaves such a model alone; --force undoes them first, so the caps stay relative to the fitted set)
CORE_CS = ('pelvis', 'spine_0', 'spine_1', 'spine_2', 'spine_3', 'neck_0', 'head_0')
# names are matched by whole words (split on _ - . digits spaces and camelCase): 'detail' is no tail, 'm_med_clash' no lash
CORE_HELPER = ('breast', 'boob', 'pec', 'pectoral', 'belly', 'butt', 'buttock', 'glute', 'chest', 'stomach', 'abdomen', 'abs', 'jaw', 'lip',
               'eye', 'eyelid', 'brow', 'eyebrow', 'cheek', 'nose', 'tongue', 'teeth', 'tooth', 'mouth', 'face', 'chin')
NOT_CORE = ('hair', 'pony', 'ponytail', 'pigtail', 'twintail', 'braid', 'tail', 'cape', 'cloak', 'coat', 'skirt', 'scarf', 'wing',
            'weapon', 'sword', 'gun', 'strap', 'band', 'lash', 'eyelash', 'ear', 'veil', 'mantle')
NOT_CORE_MAT = ('hair', 'bang', 'fringe', 'pony', 'ponytail', 'pigtail', 'twintail', 'braid', 'wig', 'cape', 'cloak', 'scarf', 'skirt',
                'tail', 'lash', 'eyelash', 'veil')
BODY_MAT = ('body', 'head', 'face', 'torso', 'skin', 'base', 'chest')   # a material named for the body too ('uproar_braids_body') stays


def name_words(s):
    """lower-case words of a bone / material name: split on non-letters and camelCase ('Bip01_L_Ear' -> bip l ear, 'BaseAndHairborder' ->
    base and hairborder)"""
    s = re.sub(r'([a-z])([A-Z])', r'\1 \2', os.path.basename(str(s)))
    return [w for w in re.split(r'[^a-z]+', s.lower()) if w]


def has_word(s, words):
    """a word of s is one of `words`, its plural, or one of them with an l / r side letter in front ('lbreast'); hair compounds too
    ('longhair', 'hairband', not 'chair')"""
    ws = set(words)
    for w in name_words(s):
        for x in (w, w[:-1] if w.endswith('s') else w, w[:-2] if w.endswith('es') else w):
            if x in ws or (len(x) > 3 and x[0] in 'lr' and x[1:] in ws): return True
        if 'hair' in ws and ('hair' in w) and not w.endswith('chair'): return True
        if 'tail' in ws and w.endswith(('ponytail', 'pigtail', 'twintail')): return True
        if 'lash' in ws and w.startswith('eyelash'): return True
    return False


def head_verts(P, W):
    """the head-weighted vertices below the head's top fifth (hats and hair left out), or None"""
    hs = np.array([bool(w) and max(w, key=lambda x: x[1])[0].lower().startswith('head') for w in W])
    H = P[hs]
    if len(H) < 4: return None
    H = H[H[:, 2] < H[:, 2].max() - 0.2 * (H[:, 2].max() - H[:, 2].min())]
    return H if len(H) >= 4 else None


def fit_head_capsule(txt, t, V, weights, keep=None):
    """shadow hitboxes: the head_0 capsule centred on this model's head and scaled with it (k in 1..HEAD_FIT_MAX against the stock
    agent's head mesh), keeping the capsule's offset and axis relative to the head as on an agent. keep: the vertices that may count
    (head_keep: without long hair hanging below the neck, which put Fox Miku's head box 20 u low, between her twin tails). Returns
    (txt, k or None)."""
    V = np.asarray(V, float)
    H = head_verts(V[keep], [weights[i] for i in np.flatnonzero(keep)]) if keep is not None and np.sum(keep) >= 4 else None
    if H is None: H = head_verts(V, weights)
    Hs = head_verts(*t.mesh())
    if H is None or Hs is None: return txt, None
    Wst = t.stock.W if hasattr(t, 'stock') else t.W
    size = lambda X: float(np.mean(X.max(0) - X.min(0)))
    k = float(np.clip(size(H) / max(size(Hs), 1e-6), 1.0, HEAD_FIT_MAX))
    (R, o), (Rs, os_) = t.W['head_0'], Wst['head_0']
    c = R.T @ ((H.min(0) + H.max(0)) / 2 - o); cs = Rs.T @ ((Hs.min(0) + Hs.max(0)) / 2 - os_)
    def fix(mo):
        blk = mo.group(0)
        if not re.search(r'name\s*=\s*"head_0"', blk) or not re.search(r'parent_bone\s*=\s*"head_0"', blk, re.I): return blk
        p0, p1 = [np.array([float(x) for x in re.search(r'%s\s*=\s*\[\s*([^\]]+)\]' % n, blk).group(1).split(',')]) for n in ('point0', 'point1')]
        r = float(re.search(r'radius\s*=\s*([\d.]+)', blk).group(1))
        m = c + k * ((p0 + p1) / 2 - cs); h = k * (p1 - p0) / 2
        for n, v in (('point0', m - h), ('point1', m + h)):
            blk = re.sub(r'(%s\s*=\s*)\[[^\]]+\]' % n, lambda m2: '%s[ %s ]' % (m2.group(1), ', '.join('%.3f' % x for x in v)), blk)
        return re.sub(r'(radius\s*=\s*)[\d.]+', lambda m2: '%s%.3f' % (m2.group(1), r * k), blk)
    txt2 = re.sub(r'_class = "HitboxCapsule".*?\}', fix, txt, flags=re.S)
    return txt2, (round(k, 2) if txt2 != txt else None)


def capsule_volume(txt):
    import hitboxes
    return sum(np.pi * r * r * np.linalg.norm(p1 - p0) + 4 / 3 * np.pi * r ** 3 for _, _, p0, p1, r in hitboxes.capsules(txt))


def hit_floor(txt, stock_txt):
    """grow every capsule's radius until the set's volume is HIT_FLOOR of the stock agent's (a small model is no smaller a target).
    Returns (txt, radius factor or None)."""
    v, vs = capsule_volume(txt), capsule_volume(stock_txt)
    if v >= HIT_FLOOR * vs: return txt, None
    lo, hi = 1.0, 3.0
    def grown(f):
        return re.sub(r'(_class = "HitboxCapsule".*?radius\s*=\s*)([\d.]+)', lambda m2: '%s%.3f' % (m2.group(1), float(m2.group(2)) * f), txt, flags=re.S)
    for _ in range(30):
        mid = (lo + hi) / 2
        if capsule_volume(grown(mid)) < HIT_FLOOR * vs: lo = mid
        else: hi = mid
    return grown(hi), round(hi, 3)


def core_source_bones(conv):
    """per source bone: True when its skin is core body for the torso / head cover (CS2 joint in CORE_CS and a ValveBiped / CS:GO
    pelvis-spine-neck-head bone or a face / body helper), False for everything else (capes, tails, hair, ears, props, limbs)"""
    out = []
    for i, n in enumerate(conv.names):
        cs = str(conv.cs_by_bone[i]); s = short(n)
        main = (s is not None and VB2CS.get(s) in CORE_CS) or (s is None and n.lower() in CSGO2VB and CSGO2VB[n.lower()] in VB2CS
                                                             and VB2CS[CSGO2VB[n.lower()]] in CORE_CS)
        helper = has_word(n, CORE_HELPER) and not has_word(n, NOT_CORE)
        out.append(cs in CORE_CS and (main or helper))
    return np.array(out, bool)


def core_groups(conv, t, V, weights, tri_sets, tex_names):
    """per vertex: 'head' / 'chest' / 'stomach' (hitboxes.COVER_GROUPS, by its heaviest CS2 joint) when it is core body, else None.
    Core: at least half its source weight on core_source_bones, its heaviest joint a CS2 head/spine/pelvis joint (so tails and capes
    moved onto gmJ_ jiggle joints and hair on gmH_ are out; neck skin is no group), not on a hair / cape material (by whole words, and
    not when the name says body too), and head skin not hanging below the neck joint (long hair skinned to the head)."""
    import hitboxes
    V = np.asarray(V, float); n0 = len(conv.chain_B)
    core_b = core_source_bones(conv)
    share = np.zeros(len(V)); share[:n0] = (conv.chain_W * core_b[conv.chain_B]).sum(1) / np.maximum(conv.chain_W.sum(1), 1e-9)
    grp = np.array([None] * len(V), object)
    for i, w in enumerate(weights):
        if i >= n0 or not w or share[i] < 0.5: continue
        grp[i] = hitboxes.cover_group(max(w, key=lambda x: x[1])[0])
    ncore = max(1, int((grp != None).sum()))
    for f, tex in zip(tri_sets, tex_names):     # a hair / cape material, unless it carries much of the body too (Robotnik's "BaseAndHairborder")
        vs = np.unique(np.asarray(f))
        if has_word(tex, NOT_CORE_MAT) and not has_word(tex, BODY_MAT) and (grp[vs] != None).sum() < 0.4 * ncore: grp[vs] = None
    if 'neck_0' in t.W:
        grp[(grp == 'head') & (V[:, 2] < t.W['neck_0'][1][2])] = None
    return grp


def head_keep(t, V, weights):
    """the vertices the head fit may measure: head-weighted skin above the neck joint, whatever its material (scalp hair and hats on the
    skull count, head_verts drops the top fifth); long hair hanging below the neck is out (Fox Miku's head box sat 20 u low)"""
    V = np.asarray(V, float)
    hs = np.array([bool(w) and max(w, key=lambda x: x[1])[0].lower().startswith('head') for w in weights] + [False] * (len(V) - len(weights)))
    return hs & (V[:, 2] >= t.W['neck_0'][1][2]) if 'neck_0' in t.W else hs


def _cap_points(blk):
    return [np.array([float(x) for x in re.search(r'%s\s*=\s*\[\s*([^\]]+)\]' % k, blk).group(1).split(',')]) for k in ('point0', 'point1')]


def _set_capsule(blk, p0, p1, rk):
    for k, v in (('point0', p0), ('point1', p1)):
        blk = re.sub(r'(%s\s*=\s*)\[[^\]]+\]' % k, lambda m2: '%s[ %s ]' % (m2.group(1), ', '.join('%.3f' % x for x in v)), blk)
    return re.sub(r'(radius\s*=\s*)([\d.]+)', lambda m2: '%s%.3f' % (m2.group(1), float(m2.group(2)) * rk), blk)


def apply_cover_ops(txt, ops, undo=False):
    """ops {capsule name: [dx, dy, dz, radius factor, length factor]} (bone space): each capsule moved by d, its points scaled about their
    middle by the length factor, its radius by the radius factor; undo=True reverses it (fit_hitboxes --force)"""
    def fix(mo):
        blk = mo.group(0); nm = re.search(r'name\s*=\s*"([^"]+)"', blk)
        if not nm or nm.group(1) not in ops: return blk
        dx, dy, dz, f, l = ops[nm.group(1)]; dl = np.array([dx, dy, dz]); p0, p1 = _cap_points(blk); m = (p0 + p1) / 2
        if undo: m0 = m - dl; return _set_capsule(blk, m0 + (p0 - m) / l, m0 + (p1 - m) / l, 1.0 / f)
        return _set_capsule(blk, m + dl + l * (p0 - m), m + dl + l * (p1 - m), f)
    return re.sub(r'_class = "HitboxCapsule".*?\}', fix, txt, flags=re.S) if ops else txt


HOME_MARK = 'hitbox_home:'      # vmdl header line: the shadow capsules were moved from the gm_ / gmL_ joints onto CS2's (rehome_hitboxes)


def rehome_hitboxes(txt, t, back=None, poses=None):
    """shadow models: move every capsule hung off a gm_ / gmL_ joint onto a CS2 joint, which the server animates. In game (skink52
    17 Dec 2026, sv_showhitregistration) the server's hitboxes on the gm_ joints sat off the visible body (leaning back, leg shots missed)
    while a stock agent's were exact: the server doesn't pose the constraint-driven gm_ joints as the client does.
    A box carried rigidly by its own CS2 joint drifts off a body with other proportions as the joint turns (Gru's and Oogie Boogie's limb
    boxes swung out in front: the shoulder's offset from a stock agent's turned with the arm), so each capsule takes the joint (its own,
    its parent or grandparent) and the offset that keep its ends nearest the visible body (hitboxes.pose_world) over CS2's poses
    (hitboxes.all_poses) and the bind pose, least squares (the joint with the least RMS miss). Radius unchanged.
    Returns (txt, {capsule: [gm_ parent, point0, point1, RMS miss, worst miss]}).
    back: that map, to put the capsules back on their gm_ joints exactly."""
    import hitboxes
    if poses is None: poses = hitboxes.all_poses()
    def visible(P):
        """{joint: (R, position)} of the gm_ chain in pose P (CS2 joints' world turns and positions): as the shadow rig builds it,
        gm_pelvis hangs off CS2's pelvis at its bind offset, every gm_ joint copies its CS2 joint's turn (orient constraint) and sits
        at the model's own offset from its gm_ parent"""
        out = {}
        for j in t.order:
            Rb, tb = t.W[j]; p = t.parent.get(j)
            if j not in t.stock.W: continue
            turn = (P[j][0] @ t.stock.W[j][0].T) if j in P else None
            if p in out:
                Rp, Pp = out[p]; Rbp, tbp = t.W[p]
                R = (turn @ Rb) if turn is not None else Rp @ Rbp.T @ Rb
                out[j] = (R, Pp + Rp @ Rbp.T @ (tb - tbp))
            elif j == 'pelvis' and j in P:
                Rs, ts = t.stock.W[j]; Rc, pc = P[j]
                out[j] = (turn @ Rb, pc + Rc @ Rs.T @ (tb - ts))
        return out
    S = [visible(P) for _, P in poses] if back is None else []
    out = {}
    def one(mo):
        blk = mo.group(0)
        n = re.search(r'name\s*=\s*"([^"]+)"', blk).group(1)
        pb = re.search(r'parent_bone\s*=\s*"([^"]+)"', blk).group(1)
        pts = [np.array([float(x) for x in v.split(',')]) for v in re.findall(r'point[01]\s*=\s*\[([^\]]+)\]', blk)]
        if back is not None:
            if n not in back: return blk
            if isinstance(back[n], str):        # the first rehome (17 Dec 2026 test models): the box kept its own joint, bind-exact
                new = back[n]; (R0, o0), (R1, o1) = t.stock.W[pb], t.W[pb]
                q = [R1.T @ (R0 @ v + o0 - o1) for v in pts]
            else: new, q = back[n][0], [np.array(back[n][1]), np.array(back[n][2])]
        else:
            pre = next((x for x in (LEFT_PREFIX, SHADOW) if pb.startswith(x)), None)
            if pre is None: return blk
            j = pb[len(pre):]
            if j not in t.W or j not in t.stock.W: return blk
            R0, o0 = t.W[j]; X = [R0 @ v + o0 for v in pts]          # bind world
            cands = [j]
            while len(cands) < 3 and t.parent.get(cands[-1]) in t.stock.W: cands.append(t.parent[cands[-1]])
            best = None
            for k in cands:
                Rs, os_ = t.stock.W[k]
                frames = [(Rs, os_, X)]
                for (_, P), Sv in zip(poses, S):
                    if k not in P or j not in Sv: continue
                    Rv, pv = Sv[j]; frames.append((P[k][0], P[k][1], [Rv @ R0.T @ (x - o0) + pv for x in X]))
                q = [np.mean([R.T @ (xs[e] - o) for R, o, xs in frames], axis=0) for e in (0, 1)]
                d = np.array([float(np.linalg.norm(R @ q[e] + o - xs[e])) for R, o, xs in frames for e in (0, 1)])
                rms = float(np.sqrt((d * d).mean()))
                if best is None or rms < best[0] - 0.25: best = (rms, k, q, float(d.max()))
            _, new, q, worst = best
            out[n] = [pb, [round(float(x), 4) for x in pts[0]], [round(float(x), 4) for x in pts[1]], round(best[0], 2), round(worst, 2)]
        it = iter(q)
        blk = re.sub(r'(point[01]\s*=\s*)\[\s*([^\]]+)\]', lambda m2: '%s[ %.3f, %.3f, %.3f ]' % ((m2.group(1),) + tuple(next(it))), blk)
        return re.sub(r'(parent_bone\s*=\s*")[^"]+(")', lambda m2: m2.group(1) + new + m2.group(2), blk)
    txt2 = re.sub(r'_class = "HitboxCapsule".*?\}', one, txt, flags=re.S)
    return txt2, out


def home_mark(txt):
    """the {capsule: [gm_ parent, point0, point1, fit error]} map of a rehomed vmdl's header line, or None"""
    for l in txt.split('\n')[:6]:
        if l.startswith('// ' + HOME_MARK): return json.loads(l[len('// ' + HOME_MARK):])
    return None


def cover_mark(txt):
    """the hit_cover header line's json of a vmdl, or None"""
    mo = re.search(r'^// %s (.*)$' % re.escape(HIT_COVER_MARK), txt, re.M)
    if not mo: return None
    try: return json.loads(mo.group(1))
    except ValueError: return {}


def torso_cover(txt, t, V, tris, vgroup, target=None):
    """grow the head / chest / stomach capsules (hitboxes.COVER_GROUPS) until `target` of each group's body volume is inside capsules of a
    fitting hit group (hitboxes.COVERED_BY). Body: hitboxes.body_samples (solid cells inside the mesh nearest to the group's core skin),
    torso cells no further than HIT_COVER_REACH radii out from the fitted torso capsules and none below the crotch. Per group: first a
    slide onto the body (HIT_COVER_SHIFT, kept only if it raises the cover by 2 points), then one radius factor in 1..HIT_COVER_CAP
    (bisection), then one length factor in 1..HIT_COVER_LEN_CAP if the radius alone falls short; a group still HIT_COVER_GIVE_UP under the
    target at both caps is left as it is (mostly clothing). Every step must keep the head's and limbs' first-hit areas (hitboxes.hit_areas,
    HIT_COVER_HEAD_LOSS / HIT_COVER_LIMB_LOSS). Never shrinks. Returns (txt, report); report['ops'] holds the per-capsule changes."""
    import hitboxes
    target = TORSO_HIT_COVER if target is None else target
    caps = hitboxes.capsules(txt); gid = hitboxes.group_ids(txt)
    wc = hitboxes.world_caps(caps, t.W)
    V = np.asarray(V, float); vg = np.asarray(vgroup, object)
    s = t.J('head_0')[2] / max(1e-6, (t.stock if hasattr(t, 'stock') else t).J('head_0')[2])
    hips = [t.W[j][1][2] for j in ('leg_upper_L', 'leg_upper_R') if j in t.W]
    crotch = (np.mean(hips) - 2.0 * s) if hips else -np.inf
    fitted = {g: [c for c in wc if hitboxes.cover_group(c[1]) == g] for g in hitboxes.COVER_GROUPS}
    near = lambda P, cs: np.any([hitboxes.seg_dist(P, a, b) <= (1 + HIT_COVER_REACH) * r for _, _, a, b, r in cs], axis=0) if cs else np.ones(len(P), bool)
    def keep(g, P):
        if g == 'head': return near(P, fitted['head'])
        return near(P, fitted['chest'] + fitted['stomach']) & (P[:, 2] >= crotch if g == 'stomach' else True)
    S = hitboxes.body_samples(V, tris, vg, keep=keep)
    core = np.flatnonzero(vg != None)
    field = hitboxes.BodyField(V, tris, V[core].min(0) - 12.0 * s, V[core].max(0) + 12.0 * s) if len(core) else None
    rep = {'target': target, 'aim': HIT_COVER_AIM, 'before': {}, 'after': {}, 'shift': {}, 'radius': {}, 'length': {}, 'volume_u3': {}, 'short': {},
           'core_vertices': {g: int((vg == g).sum()) for g in hitboxes.COVER_GROUPS}, 'missing': []}
    def grow(c, d, f, l):
        name, bone, a, b, r = c; m = (a + b) / 2
        return (name, bone, m + d + l * (a - m), m + d + l * (b - m), r * f)
    cur = list(wc)
    cov = lambda g, cs: float(hitboxes.inside(S[g], hitboxes.covering(cs, g)).mean())
    A0 = hitboxes.hit_areas(wc, gid, t.W, t.parent, t.order)
    def losses(cs):
        """{hit group: the largest share of its first-hit area (over the views) this capsule set takes away}"""
        A = hitboxes.hit_areas(cs, gid, t.W, t.parent, t.order); out = {}
        for v, a0 in A0.items():
            for g in ('head', 'arms', 'legs'):
                if a0.get(g, 0) > 4: out[g] = max(out.get(g, 0.0), 1 - A[v].get(g, 0) / a0[g])
        return out
    def guard(cs):
        """None, or the hit group whose first-hit area this capsule set cuts too far (only with HIT_COVER_GUARD)"""
        if not HIT_COVER_GUARD: return None
        A = hitboxes.hit_areas(cs, gid, t.W, t.parent, t.order)
        for v, a0 in A0.items():
            for g, loss in (('head', HIT_COVER_HEAD_LOSS), ('arms', HIT_COVER_LIMB_LOSS), ('legs', HIT_COVER_LIMB_LOSS)):
                if a0.get(g, 0) > 4 and A[v].get(g, 0) < (1 - loss) * a0[g]: return g
        return None
    def largest(ok, lo, hi):
        """the largest x in lo..hi with ok(x) (ok(lo) true, ok monotone)"""
        for _ in range(12):
            mid = (lo + hi) / 2
            if ok(mid): lo = mid
            else: hi = mid
        return lo
    def bisect(ok, lo, hi):
        """the smallest x in lo..hi with ok(x) (ok(hi) true, ok monotone)"""
        for _ in range(12):
            mid = (lo + hi) / 2
            if ok(mid): hi = mid
            else: lo = mid
        return hi
    ops = {}
    for g in hitboxes.COVER_GROUPS:
        if g not in S or len(S[g]) < HIT_COVER_MIN: rep['missing'].append(g); continue
        rep['volume_u3'][g] = round(len(S[g]) * 0.75 ** 3, 1)
        rep['before'][g] = round(cov(g, cur), 3)
        mine = [k for k, c in enumerate(cur) if hitboxes.cover_group(c[1]) == g]
        if rep['before'][g] >= HIT_COVER_AIM or not mine or field is None: continue
        trial = lambda d, f, l: [grow(c, d, f, l) if k in mine else c for k, c in enumerate(cur)]
        # the air bound (skink52 17 Dec 2026, in game: boxes "extend out from the back quite a ways ... up higher than the shoulders"):
        # the group's grown capsules may reach no further out of the body than the fitted ones did, or HIT_COVER_AIR (scaled), and the
        # torso's may take at most HIT_COVER_HEAD_TAKE more of the head's volume than before
        air0 = max(field.overshoot([c for k, c in enumerate(cur) if k in mine]), HIT_COVER_AIR * s)
        H = S.get('head') if g != 'head' else None
        take0 = float(hitboxes.inside(H, [c for c in hitboxes.covering(cur, 'chest') if hitboxes.cover_group(c[1]) != 'head']).mean()) if H is not None and len(H) else 0.0
        def fits(cs, air):
            if field.overshoot([c for k, c in enumerate(cs) if k in mine]) > air + 1e-6: return False
            if H is not None and len(H) and float(hitboxes.inside(H, [c for c in hitboxes.covering(cs, 'chest') if hitboxes.cover_group(c[1]) != 'head']).mean()) > take0 + HIT_COVER_HEAD_TAKE: return False
            return guard(cs) is None
        others = {h: min(cov(h, cur), target) - 0.005 for h in S if h != g and len(S[h]) >= HIT_COVER_MIN}
        lim = HIT_COVER_SHIFT.get(g, 0.0); st = HIT_COVER_SHIFT_STEP
        grid = [np.array([x, 0.0, z]) for x in np.arange(-lim, lim + 1e-6, st) for z in np.arange(-lim, lim + 1e-6, st) if x * x + z * z <= lim * lim + 1e-6] or [np.zeros(3)]
        def search(aim, air):
            best = None                 # (cover reached (capped at the target), -capsule growth, -slide, d, f, l)
            for dd in sorted(grid, key=lambda v: float(np.hypot(v[0], v[2]))):
                t0 = trial(dd, 1.0, 1.0)
                if dd.any() and (not fits(t0, air) or any(cov(h, t0) < fl for h, fl in others.items())): continue
                if dd.any() and best and cov(g, trial(dd, HIT_COVER_CAP, HIT_COVER_LEN_CAP)) <= best[0] - 1e-9 and best[0] < aim: continue
                fm = largest(lambda x: fits(trial(dd, x, 1.0), air), 1.0, HIT_COVER_CAP) if fits(t0, air) else 1.0
                if cov(g, trial(dd, fm, 1.0)) >= aim:
                    f_ = bisect(lambda x: cov(g, trial(dd, x, 1.0)) >= aim, 1.0, fm) if cov(g, t0) < aim else 1.0; l_ = 1.0
                else:
                    lm = largest(lambda x: fits(trial(dd, fm, x), air), 1.0, HIT_COVER_LEN_CAP) if fits(trial(dd, fm, 1.0), air) else 1.0
                    f_ = fm
                    l_ = bisect(lambda x: cov(g, trial(dd, fm, x)) >= aim, 1.0, lm) if cov(g, trial(dd, fm, lm)) >= aim else lm
                c_ = min(cov(g, trial(dd, f_, l_)), aim)
                key = (round(c_, 3), -round(f_ * f_ * l_, 3), -float(np.hypot(dd[0], dd[2])))
                if best is None or key > best[:3]: best = key + (dd, f_, l_)
            return best[3], best[4], best[5]
        # aim for HIT_COVER_AIM inside the air bound; under the target (the floor) the bound loosens in steps until the floor is reached
        d, f, l = search(HIT_COVER_AIM, air0); used = air0
        if cov(g, trial(d, f, l)) < target:
            for k in HIT_COVER_AIR_STEPS:
                d, f, l = search(target, air0 * k); used = air0 * k
                if cov(g, trial(d, f, l)) >= target: break
        if used > air0: rep.setdefault('air_loosened', {})[g] = round(used / air0, 2)
        why = None
        if cov(g, trial(d, f, l)) < target:
            why = 'air' if cov(g, trial(d, HIT_COVER_CAP, HIT_COVER_LEN_CAP)) >= target else 'caps'
            if cov(g, trial(d, HIT_COVER_CAP, HIT_COVER_LEN_CAP)) < target - HIT_COVER_GIVE_UP: why = 'not body'; d, f, l = np.zeros(3), 1.0, 1.0
        cur = trial(d, f, l)
        if d.any(): rep['shift'][g] = [round(float(x), 2) for x in d]
        if f > 1.0: rep['radius'][g] = round(f, 3)
        if l > 1.0: rep['length'][g] = round(l, 3)
        if why: rep['short'][g] = why
        if d.any() or f > 1.0 or l > 1.0:
            J = {n.lower(): v for n, v in t.W.items()}
            for c in caps:
                if hitboxes.cover_group(c[1]) == g:
                    dl = J[hitboxes.plain(c[1]).lower()][0].T @ d
                    ops[c[0]] = [round(float(x), 3) for x in dl] + [round(f, 4), round(l, 4)]
    for g in rep['before']: rep['after'][g] = round(cov(g, cur), 3)
    for g in rep['after']:              # under the target: say why (a later group's growth may have closed the gap)
        if rep['after'][g] >= target: rep['short'].pop(g, None)
        elif g not in rep['short']: rep['short'][g] = 'caps'
    # surface proxy (core vertices, 0.5 u grace as hitboxes.fit): kept beside the volume figures to show how far apart the two read
    pad = lambda cs: [(n, b, a, c, r + 0.5) for n, b, a, c, r in cs]
    sv = lambda g, cs: round(float(hitboxes.inside(V[vg == g], pad(hitboxes.covering(cs, g))).mean()), 3) if (vg == g).any() else None
    rep['surface_before'] = {g: sv(g, wc) for g in rep['before']}
    rep['surface_after'] = {g: sv(g, cur) for g in rep['after']}
    L_ = losses(cur); rep['first_hit_loss'] = {g: round(float(x), 3) for g, x in L_.items() if x > 0.005}
    rep['egregious'] = [g for g, x in L_.items() if x > (HIT_COVER_FLAG_HEAD if g == 'head' else HIT_COVER_FLAG_LIMB)]
    # what a shot from the front / side hits first, CS2's rifle idle and crouch walk: area (u^2) per hit group, before -> after
    A1 = hitboxes.hit_areas(cur, gid, t.W, t.parent, t.order) if ops else A0
    rep['hit_area'] = {v: {g: [round(A0[v].get(g, 0.0)), round(A1[v].get(g, 0.0))] for g in sorted(set(A0[v]) | set(A1[v]))} for v in A0}
    rep['ops'] = ops
    return apply_cover_ops(txt, ops), rep


# Every mode but 'shadow' is deprecated (18 Dec 2026): rigid, own, ownall, ownarms, warp, fit and gmod are the pre-shadow history, kept
# only to reproduce old builds. New conversions are shadow; docs/creation/gmod-playermodels.md, "Current process".
DEPRECATED_MODES = ('rigid', 'own', 'ownall', 'ownarms', 'warp', 'fit', 'gmod')


def check_mode(mode):
    """stop a conversion in a deprecated mode unless PM_ALLOW_DEPRECATED=1 says it is on purpose"""
    if mode == 'shadow': return
    if mode not in DEPRECATED_MODES: raise SystemExit('unknown mode %r (the current process is mode shadow)' % mode)
    if os.environ.get('PM_ALLOW_DEPRECATED') != '1':
        raise SystemExit("mode %r is deprecated: convert in mode 'shadow' (the default). Set PM_ALLOW_DEPRECATED=1 only to reproduce an "
                         "old build on purpose; see docs/creation/gmod-playermodels.md, Current process." % mode)
    print('WARNING: deprecated mode %r (PM_ALLOW_DEPRECATED=1); new conversions use shadow' % mode, file=sys.stderr)


def convert(mdl_path, slug, roots, template, out, skin=0, choices=None, maxtex=2048, preview=None, log=print, mode='shadow', scale=None, drop=(), head_yaw=0.0, swing_ok=True, jiggle_ok=True, jiggle_tune=None, trim_ok=True, head_pitch=0.0):
    check_mode(mode)
    m = SrcModel(mdl_path)
    t = Template(template) if isinstance(template, str) else template
    conv = Converter(m, t, log)
    conv.fixed_scale = scale
    try:
        import mdljiggle; conv.gjig = mdljiggle.read(mdl_path)       # the author's $jigglebone settings
    except Exception as e: conv.gjig = {}; log('   ! GMod jiggle settings not read: %r' % e)
    shadow = mode == 'shadow'
    if shadow: mode = 'gmod'                # the mesh as in gmod mode (own joints); only the skeleton it's written onto differs
    conv.transforms(mode)
    if mode in ('own', 'ownall', 'ownarms', 'gmod'):        # CS2's joints move to the model's own (skin weights, checks, previews, the DMX)
        t = own_template(t, conv.own_joints); conv.t = t
    meshes = m.default_meshes(choices)
    if drop:                                        # catalog "drop_materials": whole layers left out (A.B.A's second full-body mesh for faint lines)
        low = {d.lower() for d in drop}
        meshes = [me for me in meshes if m.textures[m.skins[0][me['material']] if me['material'] < len(m.skins[0]) else me['material']].lower() not in low]
    used, remap, V, N, weights = conv.convert_mesh(meshes)
    # skin lying at the feet but carried by the hips or above (Ekko's sword flat on the floor on the pelvis: "something on the ground",
    # skink52 16 Dec 2026): it would drag along the ground. Under the floor, anything goes.
    torso = ('pelvis', 'spine', 'neck', 'head', 'clavicle')
    swing = getattr(conv, 'tail_share', 0) + getattr(conv, 'pony_share', 0)          # a tail resting on the floor is still the tail (Pur)
    under = np.array([z < FLOOR_DROP or (z < FEET_DROP and w and w[0][0].startswith(torso)) for z, w in zip(np.asarray(V)[:, 2], weights)]) & ~(np.asarray(swing) > 0)
    # ... and a small loose piece carried by the torso far out to the side (Graves: "strange black square on right side of model",
    # 30 u out on the pelvis)
    if 'pelvis' in t.W:
        VV = np.asarray(V); allt = np.concatenate([remap[me['tris']] for me in meshes])
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        _, key = np.unique(np.round(VV, 2), axis=0, return_inverse=True); key = key.ravel(); nk = int(key.max()) + 1
        e = np.concatenate([allt[:, [0, 1]], allt[:, [1, 2]]])
        _, lab = connected_components(coo_matrix((np.ones(len(e)), (key[e[:, 0]], key[e[:, 1]])), shape=(nk, nk)))
        lab = lab[key]; size = np.bincount(lab)
        hd = np.linalg.norm(VV[:, :2] - t.W['pelvis'][1][:2], axis=1)
        for L in np.nonzero(size <= ISLAND_MAX)[0]:
            v = np.nonzero(lab == L)[0]
            if hd[v].mean() > ISLAND_OUT and all(weights[i] and weights[i][0][0].startswith(torso) for i in v): under[v] = True
        under &= ~(np.asarray(swing) > 0)          # Pur's tail segments are loose pieces far out: still the tail
    if not trim_ok: under[:] = False      # catalog "trim": false (Warwick's paws were left out as under the floor; jiggle review 16 Dec 2026)
    if under.any():
        kept, gone = [], 0
        for me in meshes:
            tri = me['tris']; bad = under[remap[tri]].all(1)
            gone += int(bad.sum()); me = dict(me); me['tris'] = tri[~bad]
            if len(me['tris']): kept.append(me)
        if gone:
            log('   %d triangles left out (under the floor, lying at the feet or loose far out on the torso)' % gone)
            meshes = kept; used, remap, V, N, weights = conv.convert_mesh(meshes)
    if mode == 'warp': conv.joint_offsets = conv.warp_residual       # what's left after the reshape: pivots off the model's creases
    # fit checks against a stock agent body: chest depth and hands in CS2's preview pose
    chest_t = t.chest(); chest_m = t.chest(V) or chest_t      # no chest mesh: no chest check
    hands = t.hands_in_torso(V, weights)
    warnings = []
    extra = chest_m[0] - chest_t[0] if chest_m and chest_t else 0.0     # ownall: a tiny body has no stock-agent chest band
    if extra > CHEST_WARN:
        warnings.append('bulky torso: chest %.1f u further forward than a stock agent; CS2 hand poses (two-handed weapons) will clip into it' % extra)
    for side in 'LR':
        if hands[side] is not None and hands[side] > HAND_WARN:
            warnings.append('hand_%s inside the torso in the CS2 preview pose (chest surface %.1f u in front of the wrist)' % (side, hands[side]))
    far = {j: d for j, d in (getattr(conv, 'joint_offsets', None) or {}).items() if j.startswith(('arm_', 'leg_', 'hand_', 'ankle_')) and d > LIMB_WARN and mode not in ('own', 'ownall', 'ownarms', 'gmod')}
    if far: warnings.append('skeleton does not match CS2 (limb joints more than %.0f u off: %s): CS2 will bend the limbs away from the joints of the model'
                            % (LIMB_WARN, ', '.join('%s %.1f' % kv for kv in sorted(far.items()))))
    fingers = finger_fit(t, V, weights)
    for side, v in fingers.items():
        if v is not None and v > FINGER_WARN:
            warnings.append('hand_%s fingers sit %.1f u from their CS2 finger bones: CS2 finger curls will distort them' % (side, v))
    for side in getattr(conv, 'unaligned_hands', []):
        warnings.append('hand_%s not aligned to CS2 (the rig has no index finger plus an outer finger): fingers will bend about the wrong points' % side)
    for w_ in warnings: log('   WARNING: ' + w_)
    # a hand whose rig doesn't line up with CS2's fingers (a mitten: Kasane Teto's HL1 hand on two index bones) is held rigid on the
    # hand bone: CS2's grip curls bent it about the wrong points ("L hand weird", skink52 16 Dec 2026). Shadow mode.
    rigid_hands = sorted(getattr(conv, 'unaligned_hands', [])) if shadow else []
    for side in rigid_hands:
        hj = 'hand_' + side
        for i, ws in enumerate(weights):
            if any(j.startswith('finger_') and j.endswith('_' + side) for j, _ in ws):
                acc = {}
                for j, w in ws:
                    k = hj if j.startswith('finger_') and j.endswith('_' + side) else j
                    acc[k] = acc.get(k, 0.0) + w
                weights[i] = sorted(acc.items(), key=lambda x: -x[1])
    # long hair skinned to the head (no hair bones: Sailor Moon's pigtails) swung straight out when CS2 tilted the head and bent the body
    # to look down ("redo", skink52 16 Dec 2026). Head-weighted skin hanging below the neck joint is a hair hank (left / right / back);
    # its head share goes to a gmH_ joint at the hank's top that an aim constraint keeps pointing at a gmT_ target below it on
    # root_motion (upright): the hank hangs down whatever the body does. From HAIR_HANG[0] u below the neck (none) to [1] (all).
    hair = {}
    if shadow and HAIR_AIM and 'neck_0' in t.W and 'head_0' in t.W:
        nz = t.W['neck_0'][1][2]; a0, a1 = HAIR_HANG; VV = np.asarray(V, float)
        pony = getattr(conv, 'pony_share', np.zeros(len(VV)))      # a ponytail with bones gets its own joint below
        hang = [i for i in np.nonzero(VV[:, 2] < nz - a0)[0] if pony[i] == 0 and any(j.startswith('head') for j, _ in weights[i])]
        side = lambda y: 'L' if y > HAIR_SIDE else 'R' if y < -HAIR_SIDE else 'B'
        groups = {}
        for i in hang: groups.setdefault(side(VV[i, 1] - t.W['head_0'][1][1]), []).append(i)
        for c, idx in groups.items():
            P = VV[idx]
            if len(idx) < HAIR_MIN or nz - P[:, 2].min() < HAIR_LONG: continue      # a little hair at the nape stays on the head
            top = P[P[:, 2] > nz - a0 - 3.0]
            piv = np.array([*(top if len(top) else P)[:, :2].mean(0), nz - a0])
            hair[c] = {'piv': piv, 'dir': [0.0, 0.0, -1.0], 'aim': [0.0, 0.0, -1.0], 'on': 'head_0'}
            for i in idx:
                f = float(np.clip((nz - VV[i, 2] - a0) / (a1 - a0), 0, 1))
                acc = {}
                for j_, w in weights[i]:
                    if j_.startswith('head'): acc[j_] = acc.get(j_, 0.0) + w * (1 - f); acc['hair_' + c] = acc.get('hair_' + c, 0.0) + w * f
                    else: acc[j_] = acc.get(j_, 0.0) + w
                weights[i] = sorted(((j_, w) for j_, w in acc.items() if w > 1e-6), key=lambda x: -x[1])[:3]
        if hair: log('   hair hanks on aim joints: %s' % ', '.join('%s (%d u)' % (c, round(nz - VV[groups[c], 2].min())) for c in sorted(hair)))
    # a tail held straight out behind (Pur: "tail is stiff and points straight back", skink52 16 Dec 2026): its skin goes to an aim
    # joint at the tail's root on the pelvis, aimed TAIL_DROOP degrees below the horizontal behind the body (root_motion: upright)
    # ... and a ponytail held straight out behind the head ("hair needs to be dynamic, sticks back in a straight line", Baiken): from
    # the head, PONY_DROOP degrees below the horizontal
    jig = {}
    # ponytails stay as modelled, stiff on the head: the aim joint and the jiggle bone both looked wrong (skink52 in game 16 Dec 2026:
    # "the hair ponytail is no good, i think just keep it stiff as it was at first"). Tails: a jiggle chain (PM_JIGGLE) or the aim joint.
    groups = [('T', getattr(conv, 'tail_share', None), 'pelvis', TAIL_DROOP)]
    if shadow and JIGGLE and jiggle_ok and JIGGLE_SWING:     # catalog "swing": false keeps hair and capes as modelled, but not twin tails named "tail" (they swung as tails before; Miku)
        groups += [g for g in swing_groups(conv, t) if swing_ok or any(re.search(r'(?i)tail', conv.names[i]) for i in np.nonzero(conv.chain_kind == g[0])[0])]
    for c, ts, host, droop in groups:
        if not (shadow and ts is not None and ((ts > 0.5).sum() >= HAIR_MIN if c == 'T' else (ts > 0.2).sum() >= SWING_MIN) and host in t.W): continue
        VV = np.asarray(V, float); tv = VV[ts > (0.5 if c == 'T' else 0.2)]; hp = t.W[host][1]
        dist = np.linalg.norm(tv - hp, axis=1); root = tv[dist <= dist.min() + 2.0].mean(0)
        d0 = tv.mean(0) - root; d0 = d0 / max(np.linalg.norm(d0), 1e-9)
        back = np.array([d0[0], d0[1], 0.0]); back = back / max(np.linalg.norm(back), 1e-9)
        dr = np.radians(droop); aim = back * np.cos(dr) + np.array([0, 0, -np.sin(dr)])
        if JIGGLE and jiggle_ok:      # catalog "jiggle": false (review fix2 "better without jiggle"); the source chain kept as gmJ_ joints with a cloth jiggle bone on its root (PM_JIGGLE=1, on trial 16 Dec 2026)
            kind = conv.chain_kind; bones = sorted({int(x) for x in np.unique(conv.chain_B[conv.chain_W > 0]) if kind[x] == c})
            chain = []
            for bi in bones:
                pb = conv.m.bones[bi]['parent']
                while pb >= 0 and kind[pb] != c: pb = conv.m.bones[pb]['parent']
                pos = conv.move(conv.T[bi][None], conv.tr_by_bone[bi], conv.girth)[0]
                chain.append((bi, jig_name(conv.names[bi]), pb if pb >= 0 else None, [float(x) for x in pos]))
            have = {x[0] for x in chain}
            for k_, (bi, nm, pb, pos) in enumerate(chain):         # parents that carry no skin still join the chain
                while pb is not None and pb not in have:
                    q = conv.m.bones[pb]['parent']
                    while q >= 0 and kind[q] != c: q = conv.m.bones[q]['parent']
                    chain.append((pb, jig_name(conv.names[pb]), q if q >= 0 else None, [float(x) for x in conv.move(conv.T[pb][None], conv.tr_by_bone[pb], conv.girth)[0]]))
                    have.add(pb); pb = q
            gj = getattr(conv, 'gjig', {})
            jig[c] = {'host': host, 'chain': chain, 'size': float(getattr(conv, 'girth', 1.0)),
                      'gmod': {x[0]: gj[conv.names[x[0]]] for x in chain if conv.names[x[0]] in gj}, 'tune': jiggle_tune or {}, 'root_name': conv.names[chain[0][0]]}
            rb = next((t_.get('rest_back') for k_, t_ in (jiggle_tune or {}).items() if t_.get('rest_back') and (k_ == '*' or re.search(k_, conv.names[chain[0][0]]))), None)
            if rb:      # catalog jiggle_tune "rest_back": degrees the whole chain is tipped back (up) about its root, joints and skin (Jinx's braids
                        # hung through her back: "it needs to fall at rest behind her shoulderblades", jiggle review 16 Dec 2026)
                o = np.asarray(next(x[3] for x in chain if x[2] is None), float); a_ = np.radians(rb)
                Ry = lambda f_: np.array([[np.cos(a_ * f_), 0, np.sin(a_ * f_)], [0, 1, 0], [-np.sin(a_ * f_), 0, np.cos(a_ * f_)]])
                chain = [(bi, nm, pb, [float(x) for x in Ry(1.0) @ (np.asarray(pos) - o) + o]) for bi, nm, pb, pos in chain]
                jig[c]['chain'] = chain
                V, N = np.array(V, float), np.array(N, float)
                for i in np.nonzero(ts > 0)[0]:
                    R_ = Ry(min(1.0, float(ts[i]))); V[i] = R_ @ (V[i] - o) + o; N[i] = R_ @ N[i]
                log('   . %s: tipped back %g deg' % (conv.names[chain[0][0]], rb))
            pb_ = next((t_.get('rest_push') for k_, t_ in (jiggle_tune or {}).items() if t_.get('rest_push') and (k_ == '*' or re.search(k_, conv.names[chain[0][0]]))), None)
            if pb_:     # catalog jiggle_tune "rest_push": units the chain is moved back (-x), from nothing at its root to all of it 6 u lower, so it stays on
                        # the head (Jinx: "pin each one back another 5 units", jiggle review fix5 16 Dec 2026)
                o = np.asarray(next(x[3] for x in chain if x[2] is None), float)
                sh = lambda P_: np.array([-float(pb_) * min(1.0, max(0.0, (o[2] - P_[2]) / 6.0)), 0.0, 0.0])
                chain = [(bi, nm, pb, [float(x) for x in np.asarray(pos) + sh(pos)]) for bi, nm, pb, pos in chain]
                jig[c]['chain'] = chain
                V = np.array(V, float)
                for i in np.nonzero(ts > 0)[0]: V[i] = V[i] + min(1.0, float(ts[i])) * sh(V[i])
                log('   . %s: moved back %g u' % (conv.names[chain[0][0]], pb_))
            pe_ = next((t_.get('push_bones') for k_, t_ in (jiggle_tune or {}).items() if t_.get('push_bones') and (k_ == '*' or re.search(k_, conv.names[chain[0][0]]))), None)
            if pe_:     # catalog jiggle_tune "push_bones": {"<regex on bone name>": units} more back for some joints of the chain (Jinx's right braid
                        # still in her right shoulder: "bring right braid maybe 4 more units back", 16 Dec 2026); same ramp from the root
                o = np.asarray(next(x[3] for x in chain if x[2] is None), float)
                for rx_, u_ in pe_.items():
                    sh = lambda P_: np.array([-float(u_) * min(1.0, max(0.0, (o[2] - P_[2]) / 6.0)), 0.0, 0.0])
                    hit = np.array([bool(re.search(rx_, n)) for n in conv.names])
                    chain = [(bi, nm, pb, [float(x) for x in (np.asarray(pos) + sh(pos) if hit[bi] else pos)]) for bi, nm, pb, pos in chain]
                    share = (conv.chain_W * hit[conv.chain_B]).sum(1)
                    V = np.array(V, float)
                    for i in np.nonzero(share > 0)[0]: V[i] = V[i] + min(1.0, float(share[i])) * sh(V[i])
                    log('   . %s: joints matching %s moved back %g u more' % (conv.names[chain[0][0]], rx_, u_))
                jig[c]['chain'] = chain
            hairy = bool(re.search(r'(?i)hair|pony|braid|bang|fringe|streak|twin', conv.names[chain[0][0]]))
            jig[c]['preset'] = 'tail' if c == 'T' or re.search(r'(?i)tail', conv.names[chain[0][0]]) else 'hair' if hairy else 'cloth'
            if c != 'T':
                jig[c].update(curl=HAIR_CURL if hairy else SWING_CURL, root=HAIR_ROOT if hairy else SWING_ROOT)
            if LONG_JIG_BUDGET and not (rb or pb_) and max((long_run(chain, r_, jig[c]) for r_ in chain), default=0) >= LONG_JIG_MIN:
                # a long chain is posed hanging under gravity before its swing is capped (LONG_JIG_*), as far as it stays outside the body
                sc_ = jig_clear_scale(dict(jig[c], _nocap=True), np.asarray(V, float), np.asarray(N, float), conv)
                chain, V, N, mv_ = bake_hang(jig[c], V, N, conv, c, sc_)
                jig[c]['chain'] = chain
                if mv_ > 0.5: log('   . %s: posed hanging (up to %.0f deg a joint%s) before its swing is capped' % (conv.names[chain[0][0]], mv_, ', x%.2f to stay outside the body' % sc_ if sc_ < 1.0 else ''))
            if jig[c]['gmod']: log('   . %s: GMod jiggle settings on %d of %d joints' % (conv.names[chain[0][0]], len(jig[c]['gmod']), len(chain)))
            if len(chain) >= 2 and c != 'T' and len(jig[c]['gmod']) < len(chain):          # (tails were tuned in game: Pur, Ahri) hanging under gravity must not pass through the body (skink52 16 Dec 2026: Jinx's braids
                sc = jig_clear_scale(jig[c], np.asarray(V, float), np.asarray(N, float), conv)   # "go straight down and through her body")
                if sc < 1.0:
                    jig[c]['scale'] = sc; log('   . %s: swing limits x%.2f so it rests outside the body' % (conv.names[chain[0][0]], sc))
            for i in np.nonzero(ts > 0)[0]:
                acc = {}
                for j_, w in weights[i]: acc[j_] = acc.get(j_, 0.0) + w * (1 - ts[i])
                for k in range(3):
                    bi = int(conv.chain_B[i, k]); w = float(conv.chain_W[i, k])
                    if w > 0 and kind[bi] == c: acc['jig_' + jig_name(conv.names[bi])] = acc.get('jig_' + jig_name(conv.names[bi]), 0.0) + w
                weights[i] = sorted(((j_, w) for j_, w in acc.items() if w > 1e-6), key=lambda x: -x[1])[:3]
            log('   %s kept as %d jiggle joints on %s' % ('tail' if c == 'T' else 'swinging part (%s)' % conv.names[chain[0][0]], len(chain), host))
            continue
        hair[c] = {'piv': root, 'dir': [float(x) for x in d0], 'aim': [float(x) for x in aim], 'on': host}
        for i in np.nonzero(ts > 0)[0]:
            acc = {}
            for j_, w in weights[i]: acc[j_] = acc.get(j_, 0.0) + w * (1 - ts[i])
            acc['hair_' + c] = acc.get('hair_' + c, 0.0) + float(ts[i])
            weights[i] = sorted(((j_, w) for j_, w in acc.items() if w > 1e-6), key=lambda x: -x[1])[:3]
        log('   %s on an aim joint: %d vertices, drooped %d deg' % ('tail' if c == 'T' else 'ponytail', int((ts > 0.5).sum()), droop))
    UV = m.UV[used].copy()
    fam = m.skins[skin] if skin < len(m.skins) else m.skins[0]
    by_mat, texs, infos = {}, {}, []
    for me in meshes:
        if not len(me['tris']): continue
        ti = fam[me['material']] if me['material'] < len(fam) else me['material']
        tex = m.textures[ti]
        if tex not in by_mat:
            mat, rgb, info = write_material(tex, m.cdtextures, roots, out, slug, maxtex, log)
            by_mat[tex] = (mat, []); texs[tex] = rgb; infos.append(info)
        if infos[[i['source'] for i in infos].index(tex)].get('additive'):
            continue                                         # additive effect material (glow, arcs): not drawn, see write_material
        tri = remap[me['tris']]
        by_mat[tex][1].append(tri)
        if me['eyeball'] >= 0 and infos[[i['source'] for i in infos].index(tex)].get('eye'):
            vs = np.unique(tri.ravel())
            UV[vs] = eye_uvs(conv, m.eyeballs[me['eyeball']], V[vs])
    for k in [k for k in by_mat if not by_mat[k][1]]:
        log('   . %s: additive effect material, left out' % k); del by_mat[k]
    names = list(by_mat)
    mats = [by_mat[k][0] for k in names]; sets = [np.vstack(by_mat[k][1]) for k in names]
    sets_src = sets                      # the source mesh's own triangles (for the GMod-pose preview)
    if TWIST_STEP > 0:
        V, N, UV, weights, sets, n_sub = subdivide_twist(V, N, UV, weights, sets, TWIST_STEP)
        if n_sub: log('   . %d triangles added along low-poly limbs (twist spread)' % n_sub)
    else: n_sub = 0
    d = os.path.join(out, MODEL_DIR, slug); os.makedirs(d, exist_ok=True)
    if head_yaw:          # catalog "head_yaw": the source's head is turned (Ashe, 30 deg): the head's skin turned back about the head joint
        V, N = np.array(V, float), np.array(N, float)
        hw = np.array([sum(w for j, w in ws if j.lower().startswith('head')) for ws in weights])
        o = t.W['head_0'][1]
        for i in np.nonzero(hw > 0)[0]:
            a_ = np.radians(head_yaw) * hw[i]; c_, s_ = np.cos(a_), np.sin(a_); Rz = np.array([[c_, -s_, 0], [s_, c_, 0], [0, 0, 1]])
            V[i] = Rz @ (V[i] - o) + o; N[i] = Rz @ N[i]
    if head_pitch:        # catalog "head_pitch": degrees the head's skin is tipped forward (down) about the head joint (Volibear: "tilt the head down slightly", 16 Dec 2026)
        V, N = np.array(V, float), np.array(N, float)
        hw = np.array([sum(w for j, w in ws if j.lower().startswith('head')) for ws in weights])
        o = t.W['head_0'][1]
        for i in np.nonzero(hw > 0)[0]:
            a_ = np.radians(head_pitch) * hw[i]; c_, s_ = np.cos(a_), np.sin(a_); Ry = np.array([[c_, 0, s_], [0, 1, 0], [-s_, 0, c_]])
            V[i] = Ry @ (V[i] - o) + o; N[i] = Ry @ N[i]
    sh_order = shadow_joints(t, weights) if shadow else None
    sets, flipped = write_dmx(t.body, os.path.join(d, slug + '_body.dmx'), 'gmod_%s_body' % slug, V, N, UV, mats, sets, weights,
                              joints=t.W if mode in ('own', 'ownall', 'ownarms', 'gmod') and not shadow else None,
                              shadow=(t, sh_order, left_shares(t, sh_order) if 'hand_R' in sh_order else {}, hair, jig) if shadow else None)
    if shadow:
        json.dump({'left_shares': left_shares(t, sh_order) if 'hand_R' in sh_order else {}, 'left_prefix': LEFT_PREFIX, 'hair': {c: {k: [float(x) for x in v_] if k != 'on' else v_ for k, v_ in v.items()} for c, v in hair.items()}},
                  open(os.path.join(d, slug + '_shadow.json'), 'w'), indent=1)
    if os.environ.get('GMOD_STATIC_DUMP'):   # the skinned mesh and its skeleton as a pickle: a posed static prop is made from it (IRONFRAME tools/hangar_crew.py)
        import pickle
        pickle.dump(dict(slug=slug, V=V, N=N, UV=np.asarray(UV, float), mats=mats, sets=[np.asarray(f) for f in sets], weights=weights, texs=[texs[k] for k in names],
                         W={j: t.W[j] for j in t.order}, parent={j: t.parent[j] for j in t.order}, order=list(t.order)), open(os.environ['GMOD_STATIC_DUMP'], 'wb'))
    # shared first-person arms, sleeves and preview pose: the template's
    sh = os.path.join(out, MODEL_DIR, 'shared'); os.makedirs(sh, exist_ok=True)
    for sfx, dst in (('_firstperson_arms.dmx', 'firstperson_arms.dmx'), ('_firstperson_sleeves.dmx', 'firstperson_sleeves.dmx'), ('_tools_preview.dmx', 'tools_preview.dmx')):
        if not os.path.exists(os.path.join(sh, dst)): shutil.copy(t.file(sfx), os.path.join(sh, dst))
    txt = open(t.vmdl, encoding='utf-8').read()
    hd, hhow = head_hitbox_shift(conv, t, V, weights)
    if mode in ('ownall', 'ownarms', 'gmod'): hd = np.zeros(3); hhow = 'ownall: the head capsule rides head_0 (the model\'s own head joint)'
    if mode == 'ownall':                 # every joint the model's own (yordles, odd shapes): capsules ride their bones, sized to the body
        k_all = float(np.clip(t.J('head_0')[2] / max(1e-6, t.stock.J('head_0')[2]), 0.25, 1.5))
        txt = scale_all_capsules(txt, k_all)
    if shadow:
        txt = append_constraints(txt, shadow_constraints(t, sh_order) + (left_constraints(t, left_shares(t, sh_order)) if 'hand_R' in sh_order else '') + hair_constraints(hair))
        if jig: txt = add_jiggle_list(txt, jig)
        if 'hand_R' in sh_order:                      # weapons ride gm_wpn (the visible hand), not CS2's wpn
            txt2 = re.sub(r'(name = "weapon"\s*\n\s*ignore_rotation = \w+\s*\n\s*parent_bone = ")wpn(")', r'\g<1>%swpn\g<2>' % SHADOW, txt)
            assert txt2 != txt, 'template vmdl: no "weapon" attachment on wpn'
            txt = txt2
    # shadow hitboxes follow the visible body (default from 16 Dec 2026; SHADOW_HITBOXES=0 keeps the stock skeleton's): capsules fitted
    # to the model's own limbs (as in gmod mode) and hung off the gm_ joints; the server evaluates the constraints, so its hitboxes sit
    # on the visible body (sv_showplayerhitboxes, Peter Griffin and Faith in game, skink52 16 Dec 2026)
    shadow_hits = shadow and os.environ.get('SHADOW_HITBOXES', '1') != '0'
    stock_txt = txt
    if mode in ('own', 'ownarms', 'gmod') and (not shadow or shadow_hits):   # limb capsules stretched to the model's own limb lengths
        for b, c in LIMB_SEGMENTS.items():
            k = np.linalg.norm(t.J(c) - t.J(b)) / max(1e-6, np.linalg.norm(t.stock.J(c) - t.stock.J(b)))
            if abs(k - 1) > 0.02: txt = scale_capsules(txt, b, float(np.clip(k, 0.6, 1.6)))
    txt = shift_capsules(txt, t, 'head_0', hd)
    txt = shift_capsules(txt, t, 'neck_0', hd * 0.5)
    head_k = floor_k = None; homed = None
    if shadow_hits:
        # head fit on the head-weighted skin above the neck (long hair hanging below it is out); PM_HIT_COVER=0: as before 17 Dec 2026
        txt, head_k = fit_head_capsule(txt, t, V, weights, head_keep(t, V, weights) if TORSO_HIT_COVER > 0 else None)
        txt, floor_k = hit_floor(txt, stock_txt)
    cover = None
    if TORSO_HIT_COVER > 0 and (shadow_hits or not shadow):   # head and torso capsules grown to hold TORSO_HIT_COVER of the body's volume
        vgrp = core_groups(conv, t, V, weights, sets, names)     # core body per vertex: head / chest / stomach (no hair, tails, capes, limbs)
        txt, cover = torso_cover(txt, t, V, np.vstack(sets), vgrp)
        log('   hit box cover (volume inside, %s): %s -> %s; radius x %s%s' % (
            ' / '.join(cover['before']), ' '.join('%.0f%%' % (100 * v) for v in cover['before'].values()),
            ' '.join('%.0f%%' % (100 * v) for v in cover['after'].values()),
            cover['radius'] or '-', (', length x %s' % cover['length'] if cover['length'] else '') + (', moved %s' % cover['shift'] if cover['shift'] else '')))
        for g in cover['missing']:
            log('   WARNING: no %s body found for the hit box cover' % g)
            warnings.append('hit box cover: no %s body found (core vertices %d): that region was not measured or grown' % (g, cover['core_vertices'].get(g, 0)))
        for g, why in cover['short'].items():
            msg = {'caps': 'at their caps (radius x%.1f, length x%.1f)' % (HIT_COVER_CAP, HIT_COVER_LEN_CAP),
                   'not body': 'not grown: even at the caps far under the target, so mostly clothing',
                   'head': 'stopped where they would hide the head', 'arms': 'stopped where they would take the arms\' hit area',
                   'legs': 'stopped where they would take the legs\' hit area'}.get(why, why)
            log('   WARNING: %s hit boxes hold %.0f%% of the %s volume (target %.0f%%): %s' % (g, 100 * cover['after'][g], g, 100 * TORSO_HIT_COVER, msg))
            warnings.append('%s hit boxes hold %.0f%% of the %s volume (target %.0f%%): %s' % (g, 100 * cover['after'][g], g, 100 * TORSO_HIT_COVER, msg))
        if cover.get('egregious'):        # the cover won over the first-hit guard (HIT_COVER_GUARD off): flagged for a hand check
            msg_ = 'EGREGIOUS hit cover: the grown torso takes %s of the first-hit area (check by hand)' % ', '.join('%s %.0f%%' % (g, 100 * cover['first_hit_loss'][g]) for g in cover['egregious'])
            log('   WARNING: ' + msg_); warnings.append(msg_)
    import hitboxes
    hit = hitboxes.fit(t, V, weights, hitboxes.capsules(txt))
    if shadow_hits:
        low = {j.lower(): SHADOW + j for j in sh_order}            # the template's hitboxes name some bones in lower case
        if 'hand_R' in sh_order:                                    # the left forearm and hand are drawn on the gmL_ leaves (pinned to the gun)
            low.update({j.lower(): LEFT_PREFIX + j for j, k in left_shares(t, sh_order).items() if k > 0})
        def onto_gm(mo):
            blk = mo.group(0)
            return re.sub(r'(parent_bone\s*=\s*")([^"]+)(")', lambda m2: m2.group(1) + (low[m2.group(2).lower()] if m2.group(2).lower() in low else m2.group(2)) + m2.group(3), blk)
        txt2 = re.sub(r'_class = "HitboxCapsule".*?\}', onto_gm, txt, flags=re.S)
        assert txt2 != txt, 'no hitbox capsule moved onto a gm_ joint'
        txt = txt2
        if os.environ.get('PM_HIT_HOME', 'cs2') != 'gm':           # then onto CS2's own joints, which the server animates (rehome_hitboxes)
            txt, homed = rehome_hitboxes(txt, t)
    def swap(name, path):
        nonlocal txt
        t2 = re.sub(r'(name = "%s"\s*\n\s*filename = ")[^"]+(")' % re.escape(name), r'\g<1>%s\g<2>' % path, txt)
        assert t2 != txt, 'template vmdl has no render mesh named ' + name
        txt = t2
    swap('thirdperson_body', '%s/%s/%s_body.dmx' % (MODEL_DIR, slug, slug))
    swap('firstperson_default_gloves_arms', MODEL_DIR + '/shared/firstperson_arms.dmx')
    swap('firstperson_sleeves', MODEL_DIR + '/shared/firstperson_sleeves.dmx')
    txt = re.sub(r'(source_filename = ")[^"]*_tools_preview\.dmx(")', r'\g<1>%s/shared/tools_preview.dmx\g<2>' % MODEL_DIR, txt)
    stray = sorted(set(re.findall(r'"([^"]*\.(?:dmx|vmat|fbx|smd))"', txt)) - {
        '%s/%s/%s_body.dmx' % (MODEL_DIR, slug, slug), MODEL_DIR + '/shared/firstperson_arms.dmx',
        MODEL_DIR + '/shared/firstperson_sleeves.dmx', MODEL_DIR + '/shared/tools_preview.dmx'})
    assert not stray, 'template vmdl still points at %s' % stray
    head = '// %s: converted from the GMod model %s by create/playermodels/gmod2cs2.py\n' % (slug, m.name)
    if cover:       # the per-capsule changes (fit_hitboxes --force undoes them); 'missing': a region had no body, the cover isn't complete
        head += '// %s %s\n' % (HIT_COVER_MARK, json.dumps({'caps': cover['ops'], 'missing': cover['missing']}))
    if homed: head += '// %s %s\n' % (HOME_MARK, json.dumps(homed))
    vm = txt.split('\n', 1)
    open(os.path.join(d, slug + '.vmdl'), 'w', encoding='utf-8', newline='\n').write(vm[0] + '\n' + head + vm[1])
    rep = {'slug': slug, 'source_mdl': m.name, 'mdl_version': m.version, 'vertices': int(len(V)),
           'triangles': int(sum(len(s) for s in sets)), 'materials': infos, 'source_height': round(conv.height, 1),
           'source_eye_height': round(conv.height_head, 1), 'scale': round(conv.girth, 3), 'yaw_turned_deg': round(-conv.yaw_deg, 1),
           'mode': 'shadow' if shadow else mode, 'shadow_joints': len(sh_order) if shadow else 0, 'warnings': warnings, 'twist_subdivided_tris': n_sub, 'finger_fit': fingers, 'head_hitbox_shift': [round(float(x), 2) for x in hd], 'head_hitbox_from': hhow, 'hitbox_fit': hit, 'shadow_hitboxes': {'on': bool(shadow_hits), 'head_scale': head_k, 'radius_floor': floor_k} if shadow else None, 'hit_cover': cover, 'chest_front_vs_stock': round(extra, 2), 'chest_shift': round(getattr(conv, 'chest_shift', 0.0), 2), 'hands_in_torso': hands, 'joint_offsets': getattr(conv, 'joint_offsets', None), 'warp_move': getattr(conv, 'warp_move', None), 'hand_scale': getattr(conv, 'hand_scale', None), 'bones_following_parent': conv.unknown, 'winding_flipped': bool(flipped),
           'vmdl': '%s/%s/%s.vmdl' % (MODEL_DIR, slug, slug)}
    if preview:
        from preview import render
        os.makedirs(preview, exist_ok=True)
        groups = [(np.asarray(f), texs[k]) for f, k in zip(sets, names)]
        marks = np.array([t.J(n) for n in t.joints if not any(x in n for x in ('TWIST', 'finger', 'eye', 'wpn', 'root', 'jiggle', 'scap'))])
        lo = np.minimum(V.min(0), [-20, -40, 0]); hi = np.maximum(V.max(0), [20, 40, 76])
        render(V, UV, groups, os.path.join(preview, slug + '_bind.png'), views=('front', 'side', 'back'), H=700, marks=marks,
               label='%s  bind pose on the CS2 skeleton (dots = CS2 joints)' % slug, box=(lo, hi))
        Wp = t.preview_pose()
        Q = np.zeros_like(V)
        for i, w in enumerate(weights):
            w = [(j, x) for j, x in w if j in t.W and j in Wp]       # the model's own extra joints (its jig_ bones): not in the preview pose
            tot = sum(x for _, x in w)
            if not tot: Q[i] = V[i]; continue
            for j, x in w:
                Rb, tb = t.W[j]; Rp, tp_ = Wp[j]
                Q[i] += x / tot * (Rp @ (Rb.T @ (V[i] - tb)) + tp_)
        render(Q, UV, groups, os.path.join(preview, slug + '_posed.png'), views=('front', 'three', 'side'), H=700,
               label='%s  skinned to the template preview pose' % slug)
        import poses                     # every pose on one sheet: shooting (CS2's), run, crouch, arms up, twist; textured
        poses.pose_sheet(t, V, UV, groups, weights, os.path.join(preview, slug + '_poses.png'), slug)
        # the source model as it was (turned to face +X), for comparison
        V0 = m.V[used] @ conv.G.T; V0[:, 2] -= conv.floor
        render(V0, m.UV[used], [(np.asarray(f), texs[k]) for f, k in zip(sets_src, names)], os.path.join(preview, slug + '_source.png'), views=('front', 'side'), H=700,
               label='%s  GMod reference pose (%.1f u tall)' % (slug, conv.height))
    return rep


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('mdl'); ap.add_argument('slug')
    ap.add_argument('--roots', required=True); ap.add_argument('--template', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--skin', type=int, default=0); ap.add_argument('--bodygroup', action='append', default=[])
    ap.add_argument('--mode', default='shadow', help="shadow (default, the current process); the others are deprecated and need PM_ALLOW_DEPRECATED=1")
    ap.add_argument('--fit', action='store_true', help='DEPRECATED: --mode fit'); ap.add_argument('--own', action='store_true', help='DEPRECATED: --mode own'); ap.add_argument('--maxtex', type=int, default=2048); ap.add_argument('--preview'); ap.add_argument('--report')
    a = ap.parse_args()
    ch = {k: int(v) for k, v in (b.split('=') for b in a.bodygroup)}
    rep = convert(a.mdl, a.slug, a.roots.split(','), a.template, a.out, a.skin, ch, a.maxtex, a.preview, mode='fit' if a.fit else 'own' if a.own else a.mode)
    js = json.dumps(rep, indent=1)
    if a.report: open(a.report, 'w').write(js)
    print(js)
