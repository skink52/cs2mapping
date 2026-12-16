"""Third-person preview of a compiled player model the way CS2 animates it: CS2's own world-model animation clips, read from the installed
game, set every joint's turn AND position (as the game does: a model's own joint positions don't survive, 15 Dec 2026), and the
model's body DMX (exactly what was compiled) is skinned to them. What this shows is what players see, short of the engine's IK,
aim layers and constraints (twist bones are taken from the clip as they are).

usage: python cs2view.py <content addon> <out dir> (--models a,b | --list file) [--jobs 8] [--force] [--views front,side,neck,neck_back] [--cpu] [--anim]
       python cs2view.py <content addon> <out dir> --stock        the template agent itself: the check that decoding and posing are right
           --anim also writes <slug>_anim.jpg: the run loop and a turntable of its paused pose (anim()), and <slug>_hands.jpg
           --cpu draws on the CPU and steps the jiggle bones on the CPU too; CS2VIEW_JIG_CPU=1 keeps only the jiggle on the CPU (JiggleSim)
           (by default the jiggle runs on the GPU, gpujiggle.py: OpenGL 4.3 compute, falling back to the CPU with one line on stderr)
           <out dir>/<slug>_cs2.png: one column per pose (POSES), one row per view; 'neck' / 'neck_back' are close-ups of neck and
           shoulders in profile and from behind: a neck hump or stretch shows in the outline

Poses: frames of CS2's full-body clips (rifle idle, crouch walk, in air) and the aim layer approximated (look up, look down + left).
Clips and the world skeleton are decoded at run time from game/csgo/pak01 (KV3: projects/cs21.6/tools/kv3bin.py); nothing from the game
is stored in the repo.
"""
import json, os, re, sys, time
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..'), os.path.join(HERE, '..', '..', 'projects', 'cs21.6', 'tools')]
import dmx9, make_arms, vpk
from fpview import CS2, quat48, qmat, joints, meshes, material, _tex  # noqa: F401  (material cache shared)

SKEL = 'animation/skeletons/characters/worldmodel.vnmskel_c'
A = 'animation/anims/world/'
POSES = (('rifle idle', A + 'rifle/_default_rifle/idle_rifle.vnmclip_c', 0.0),
         ('crouch walk', A + 'rifle/_default_rifle/crouch_n_rifle.vnmclip_c', 0.25),
         ('in air', A + 'rifle/_default_rifle/inair_n_rifle.vnmclip_c', 0.5))      # + look up / look down (aim(), below)
RUN = A + 'knife/_default_knife/run_n_knife.vnmclip_c'     # --anim: RUN_FRAMES of the run loop + TURN_ANGLES of its paused pose
RUN_FRAMES, TURN_ANGLES, ANIM_W, ANIM_H = 8, 12, 280, 400
RUN_GIF_YAW, GIF_H = 45.0, 170     # the gallery's running GIF
SITE = bool(os.environ.get('CS2VIEW_SITE'))      # --site (set before the workers start): the review site's smaller set
if SITE: RUN_FRAMES, TURN_ANGLES = 6, 8
STRIP = (('crouch walk', 'side'), ('look up', 'side'), ('look down + left', 'side'), ('rifle idle', 'neck'), ('rifle idle', 'neck_back'))
NECK_ZOOM = 2.6      # the neck rows ('neck' = true profile, 'neck_back' = from behind, three-quarter): this much closer, centred on neck_0
VIEWS = {'front': 200.0, 'side': 110.0, 'back': 20.0, 'profile': 90.0}     # camera yaw in degrees (model faces +X)
TW, TH, SS = 230, 330, 2
BG = (46, 50, 58)


# ------------------------------------------------------------------ CS2's clips
def decode(sk, c, frac):
    """{bone: (R, t)} in model space for the frame at fraction frac of clip c: each bone's local turn and position from the clip"""
    n = len(c['m_compressedPoseOffsets'])
    f = min(n - 1, int(round(frac * (n - 1))))
    data = np.frombuffer(c['m_compressedPoseData'], '<u2')
    at = c['m_compressedPoseOffsets'][f]
    P = []
    for i, par in enumerate(sk['m_parentIndices']):
        t = c['m_trackCompressionSettings'][i]
        rng = [t['m_translationRange' + a] for a in 'XYZ']
        if t['m_bIsRotationStatic']: q = np.array(t['m_constantRotation'], float)
        else: q = quat48([int(x) for x in data[at:at + 3]]); at += 3
        pos = np.array([r['m_flRangeStart'] for r in rng])
        if not t['m_bIsTranslationStatic']:
            pos = pos + data[at:at + 3] / 65535.0 * np.array([r['m_flRangeLength'] for r in rng]); at += 3
        if not t['m_bIsScaleStatic']: at += 1
        R, T = qmat(q), pos
        if par >= 0: R, T = P[par][0] @ R, P[par][0] @ T + P[par][1]
        P.append((R, T))
    return dict(zip(sk['m_boneIDs'], P))


def aim(sk, pose, pitch, yaw=0.0):
    """the aim layer, approximated: CS2 turns the upper body toward where the player looks, spread over spine_1..spine_3 and the neck
    (the clips don't hold it). pitch > 0 looks down. A body whose upper back isn't skinned to every spine bone creases here."""
    kids = {}
    for i, par in enumerate(sk['m_parentIndices']):
        if par >= 0: kids.setdefault(sk['m_boneIDs'][par], []).append(sk['m_boneIDs'][i])
    out = dict(pose)
    share = {'spine_1': .25, 'spine_2': .25, 'spine_3': .3, 'neck_0': .2}
    for j, f in share.items():
        if j not in out: continue
        p, y = np.radians(pitch * f), np.radians(yaw * f)
        Rl = np.array([[np.cos(p), 0, np.sin(p)], [0, 1, 0], [-np.sin(p), 0, np.cos(p)]]) @ \
             np.array([[np.cos(y), -np.sin(y), 0], [np.sin(y), np.cos(y), 0], [0, 0, 1]])
        c = out[j][1]; stack = [j] + (['wpnPivot'] if 'wpnPivot' in out else [])   # the gun turns with the upper body (it hangs off root_motion)
        while stack:
            k = stack.pop(); R, t = out[k]; out[k] = (Rl @ R, Rl @ (t - c) + c); stack += kids.get(k, [])
    return out


def load_poses(poses=POSES, run=False):
    import kv3bin
    base = os.path.join(CS2, 'game', 'csgo')
    want, raw = {SKEL, RUN} | {c for _, c, _ in poses}, {}
    for p, a, off, n, pre in vpk.entries(os.path.join(base, 'pak01_dir.vpk')):
        if p in want:
            with open(os.path.join(base, 'pak01_%03d.vpk' % a), 'rb') as f: f.seek(off); raw[p] = kv3bin.decode_resource(pre + f.read(n))
    missing = want - set(raw)
    if missing: sys.exit('not in pak01: %s' % sorted(missing))
    sk = raw[SKEL]
    out = []
    for name, path, frac in poses:
        if raw[path].get('m_bIsAdditive'): sys.exit('%s is additive (pick its +non_additive clip)' % path)
        out.append((name, decode(sk, raw[path], frac)))
    idle = out[0][1]
    out += [('look up', aim(sk, idle, -70, 0)), ('look down + left', aim(sk, idle, 70, 50))]
    if run: return out, [decode(sk, raw[RUN], k / RUN_FRAMES) for k in range(RUN_FRAMES)]
    return out


# ------------------------------------------------------------------ skinning: the game's way
_JC = {}


def _joints(dm):
    """joints(dm), read once per DMX (posed() and the jiggle steps asked for it on every call)"""
    k = id(dm)
    if k not in _JC:
        if len(_JC) > 8: _JC.clear()                         # one() clears it per model; other callers (hitview) stay bounded
        _JC[k] = (dm,) + tuple(joints(dm))                    # dm kept so its id stays unique
    return _JC[k][1], _JC[k][2]


def skin_transforms(B, par, pose, only=None):
    """{joint: (A, b)}: skinned = A @ v + b, with the joint where the clip puts it (turn and position). Joints the clip lacks ride their parent.
    only: walk just these joints (in B's order, closed under what each one reads; _jig_model's root-parent skeleton)"""
    S = {}
    for j in (B if only is None else only):      # joints() lists parents first
        if j in pose:
            Rp, tp = pose[j]; Rb, tb = B[j]
            M = Rp @ Rb.T; S[j] = (M, tp - M @ tb)
        elif j.startswith('gm_') and j[3:] in S and par[j] in S:
            # shadow joint (gmod2cs2 mode "shadow"): the orient constraint gives it its CS2 joint's turn; its position rides its parent
            Rb, tb = B[j]; Rx, tx = B[j[3:]]
            Rw = S[j[3:]][0] @ Rx @ (Rx.T @ Rb)                       # world turn = the CS2 joint's posed turn x bind offset
            A, b = S[par[j]]; pos = A @ tb + b
            M = Rw @ Rb.T; S[j] = (M, pos - M @ tb)
        elif j.startswith('gmL_') and j[4:] in _G.get('left', {}) and all(x in S for x in ('gm_' + j[4:], 'gm_hand_R', 'gm_hand_L')):
            # left-arm leaf (gmod2cs2 LEFT_ELBOW_SHARE): its gm_ twin moved by share x the left hand's miss of the gun's grip
            at = lambda x: S[x][0] @ B[x][1] + S[x][1]
            sh = _G['left'][j[4:]]; Rb, tb = B[j]
            pos = at('gm_' + j[4:]) + sh * (pose['hand_L'][1] + at('gm_hand_R') - pose['hand_R'][1] - at('gm_hand_L'))
            M = S['gm_' + j[4:]][0]; S[j] = (M, pos - M @ tb)
        elif j.startswith('gmH_') and par[j] in S and 'gmT_' + j[4:] in B and par.get('gmT_' + j[4:]) in S:
            # hair hank (gmod2cs2 hair_constraints): rides gm_head_0, its x axis aimed at gmT_<c> below it on root_motion
            Rb, tb = B[j]; A, b = S[par[j]]; pos = A @ tb + b
            T = S[par['gmT_' + j[4:]]]; tgt = T[0] @ B['gmT_' + j[4:]][1] + T[1]
            u = Rb[:, 0]; v = tgt - pos; v = v / max(np.linalg.norm(v), 1e-9)
            k = np.cross(u, v); sn, cs = np.linalg.norm(k), float(u @ v)
            if sn < 1e-9: M = np.eye(3)
            else:
                k = k / sn; K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
                M = np.eye(3) + sn * K + (1 - cs) * K @ K
            S[j] = (M, pos - M @ tb)
        elif j.startswith('gmJ_') and par[j] in S and _G.get('sim') is not None and _G['sim'].step and j in _G['sim'].P:
            Rb, tb = B[j]; A, b = S[par[j]]; pos = A @ tb + b
            M = _G['sim'].joint(j, A, Rb, pos) @ A; S[j] = (M, pos - M @ tb)
        elif j.startswith('gmJ_') and par[j] in S and j in (_G.get('jigM') or {}):
            Rb, tb = B[j]; A, b = S[par[j]]; pos = A @ tb + b
            M = _G['jigM'][j] @ A; S[j] = (M, pos - M @ tb)
        elif j.startswith('gmJ_') and par[j] in S:
            # jiggle joint (gmod2cs2 add_jiggle): CS2 swings it as cloth in game. Here it settles the way gravity pulls it, each joint
            # turning from where its parent carries it towards straight down by JIG_SAG of the gap, at most its vmdl angle_limit;
            # while running (_G['move']) "down" leans back, as the chain trails (skink52 16 Dec 2026: "the jiggle bones don't move
            # in the preview, so we need a way to simulate that for review")
            Rb, tb = B[j]; A, b = S[par[j]]; pos = A @ tb + b
            u = A @ Rb[:, 0]; g = np.array([-JIG_LAG if _G.get('move') else 0.0, 0.0, -1.0]); g /= np.linalg.norm(g)
            k = np.cross(u, g); sn = np.linalg.norm(k)
            ang = np.arctan2(sn, float(u @ g)); th = min(np.radians(_G.get('jig', {}).get(j, 30.0)), ang * JIG_SAG)
            if sn < 1e-9 or th <= 0: M = A
            else:
                k = k / sn; K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
                M = (np.eye(3) + np.sin(th) * K + (1 - np.cos(th)) * K @ K) @ A
            S[j] = (M, pos - M @ tb)
        elif par[j] in S: S[j] = S[par[j]]
        else: S[j] = (np.eye(3), np.zeros(3))
    return S


JIG_SAG, JIG_LAG = 0.85, 0.8      # share of the gap to "down" a jiggle joint gives up (within its limit); backward lean of "down" when running
JIG_SUBSTEPS = 2                  # JiggleSim substeps per 60 Hz step (dt = 1/120); the GPU path is given these same constants


def _rot(u, v):
    """the rotation turning unit vector u onto unit vector v"""
    k = np.cross(u, v); sn = np.linalg.norm(k); cs = float(u @ v)
    if sn < 1e-9: return np.eye(3)
    k = k / sn; K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + sn * K + (1 - cs) * K @ K


def jiggle_params(vmdl):
    """{gmJ_ joint: {setting: value}} from the model's JiggleBoneList (numbers as floats, true/false as bools)"""
    if not os.path.exists(vmdl): return {}
    t = open(vmdl, encoding='utf-8', errors='replace').read(); out = {}
    for blk in re.findall(r'_class = "JiggleBone"(.*?)\}', t, re.S):
        d = {}
        for k, v in re.findall(r'(\w+) = ("[^"]*"|[-0-9.e]+|true|false)', blk):
            d[k] = v.strip('"') if v.startswith('"') else v == 'true' if v in ('true', 'false') else float(v)
        if 'jiggle_root_bone' in d: out[d['jiggle_root_bone']] = d
    return out


class JiggleSim:
    """the Source jiggle bone, as CS2 runs a vmdl JiggleBone (Valve's Source 1 jigglebone code: a tip `length` along the joint's x axis
    pulled back to where its parent carries it by yaw/pitch/along springs with damping, gravity pulling it down by tip_mass, then held
    inside the angle / yaw / pitch limits). The preview steps it through time so a review shows the swing, not only the rest pose
    (skink52 16 Dec 2026: "the preview didnt show any real physics movement, just resting position")."""
    def __init__(self, params, dt=1.0 / 120):
        self.P = params; self.dt = dt; self.st = {}; self.W = (np.eye(3), np.zeros(3)); self.M = {}; self.step = False

    def joint(self, j, A, Rb, pos):
        p = self.P[j]; Rw, Tw = self.W
        G = Rw @ A @ Rb; f = G[:, 0]; base = Rw @ pos + Tw
        if p.get('jiggle_type', 1.0) == 0.0: self.M[j] = np.eye(3); return np.eye(3)
        L = max(float(p.get('length', 10.0)), 0.5)
        goal = base + L * f
        tip, vel = self.st.get(j, (goal.copy(), np.zeros(3)))
        if self.step:
            e = G.T @ (goal - tip); v = G.T @ vel
            a = np.array([p.get('along_stiffness', 100.0) * e[0] - p.get('along_damping', 0.0) * v[0] if p.get('allow_flex_length') else 0.0,
                          p.get('yaw_stiffness', 100.0) * e[1] - p.get('yaw_damping', 0.0) * v[1],
                          p.get('pitch_stiffness', 100.0) * e[2] - p.get('pitch_damping', 0.0) * v[2]])
            acc = G @ a - np.array([0.0, 0.0, p.get('tip_mass', 0.0)])
            vel = vel + acc * self.dt; t0 = tip + vel * self.dt
            d = t0 - base; n = np.linalg.norm(d); d = d / max(n, 1e-9)
            if p.get('has_angle_constraint') and 'angle_limit' in p:
                lim = np.radians(p['angle_limit']); ang = np.arccos(np.clip(d @ f, -1, 1))
                if ang > lim: d = self._toward(f, t0 - base, lim)
            dl = G.T @ d
            for ax, i in (('yaw', 1), ('pitch', 2)):
                if p.get('has_%s_constraint' % ax):
                    a_ = np.degrees(np.arctan2(dl[i], dl[0])); c = np.clip(a_, p.get('min_' + ax, -180), p.get('max_' + ax, 180))
                    if c != a_: dl[i] = np.tan(np.radians(c)) * dl[0]; dl /= np.linalg.norm(dl)
            d = G @ dl
            tip = base + d * (n if p.get('allow_flex_length') else L)
            off = (t0 - tip); on = np.linalg.norm(off)
            if on > 1e-9: k = off / on; vel = vel - max(0.0, float(vel @ k)) * k      # the limits stop the tip's speed into them
        self.st[j] = (tip, vel)
        R = _rot(f, (tip - base) / max(np.linalg.norm(tip - base), 1e-9))
        Rm = Rw.T @ R @ Rw; self.M[j] = Rm
        return Rm

    @staticmethod
    def _toward(f, d, lim):
        d = d / max(np.linalg.norm(d), 1e-9); k = np.cross(f, d); sn = np.linalg.norm(k)
        if sn < 1e-9: return f
        k = k / sn; return f * np.cos(lim) + np.cross(k, f) * np.sin(lim)


def jig_run(part, steps, record_every=0):
    """steps: [(pose, yaw degrees, (x, y))] at 60 Hz; returns the jiggle turns ({joint: R}) after each recorded step (or the last).
    On the GPU (gpujiggle) when it can, else JiggleSim on the CPU; either way it carries on from the sim's state (sim.st)."""
    m = _jig_model(part)
    if m is not None: return _jig_gpu_run(part, m, steps, ('every', record_every))
    return _jig_run_cpu(part, steps, record_every)


def _jig_run_cpu(part, steps, record_every=0):
    sim = _G['sim']; B, par = _joints(part[0]); out = []
    for k, (pose, yaw, xy) in enumerate(steps):
        a = np.radians(yaw); sim.W = (np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1.0]]), np.array([xy[0], xy[1], 0.0]))
        for _ in range(JIG_SUBSTEPS):
            sim.step = True; skin_transforms(B, par, pose)
        if record_every and k % record_every == 0: out.append((pose, dict(sim.M)))
    sim.step = False
    return out or [(steps[-1][0], dict(sim.M))]


# ------------------------------------------------------------------ the jiggle on the GPU (gpujiggle.py: one compute dispatch per batch)
# Per 60 Hz step the CPU only works out the transforms of the jiggle roots' parents (the skeleton they hang from, walked once per step,
# not per substep, and without the jiggle joints); every substep of every jiggle joint runs in the shader. _G['jig_cpu'] (or
# CS2VIEW_JIG_CPU=1, or --cpu) keeps JiggleSim on the CPU; a GPU or structure failure falls back to it with one line on stderr (per
# worker process). gpujiggle checks what it reads back (a GPU reset returns stale memory without an error) and raises; that falls back too.
def _warn(msg):
    if msg not in _G.setdefault('warned', set()): _G['warned'].add(msg); print(msg, file=sys.stderr, flush=True)


def _jig_gpu():
    if _G.get('sim') is None or _G.get('jig_cpu') or os.environ.get('CS2VIEW_JIG_CPU') or not _G.get('use_gpu', True): return None
    if _G.get('jgpu') is None:
        try:
            import gpujiggle
            _G['jgpu'] = gpujiggle.JiggleGPU(precision=os.environ.get('CS2VIEW_JIG_PRECISION', 'auto'))
        except Exception as e:
            _G['jig_cpu'] = True; _warn('jiggle physics on the CPU: GPU compute unavailable (%s)' % repr(e)[:200]); return None
    return _G['jgpu']


class _JigModel:
    pass


def _jig_model(part):
    """the model's jiggle forest for gpujiggle, or None (CPU). The check: every gmJ_ joint's subtree is gmJ_ only, each jiggle root
    hangs from an ordinary joint, and the skeleton those parents need (what skin_transforms reads for them) holds no gmJ_ joint, so
    the jiggle joints depend on the clip pose and the sim only."""
    if _jig_gpu() is None: return None
    dm = part[0]
    hit = _G.setdefault('jigmodel', {}).get(id(dm))
    if hit is not None: return hit[1]
    import gpujiggle
    B, par = _joints(dm); P = _G['sim'].P
    J = [j for j in B if j.startswith('gmJ_')]
    why = None
    jig = lambda j: j is not None and j.startswith('gmJ_')
    if not J: why = 'no gmJ_ joints'
    elif any(jig(par[j]) for j in B if not jig(j)): why = 'an ordinary joint hangs under a gmJ_ joint'
    elif any(par[j] is None or par[j] not in B for j in J if not jig(par[j])): why = 'a gmJ_ root has no parent joint'
    else:
        at = {j: i for i, j in enumerate(B)}
        if any(at[par[j]] > at[j] for j in J):
            # a joint name used twice (marauder, miku_tactical): B keeps the first place and the last parent, so a child can come
            # before its parent, and skin_transforms gives it the identity (no parent yet); the CPU path keeps that behaviour
            why = 'gmJ_ joints out of parents-first order (a joint name used twice?)'
    m = None
    if why is None:
        def deps(j):
            d = [par[j]]
            if j.startswith('gm_'): d.append(j[3:])
            if j.startswith('gmL_'): d += ['gm_' + j[4:], 'gm_hand_R', 'gm_hand_L']
            if j.startswith('gmH_'): d += ['gmT_' + j[4:], par.get('gmT_' + j[4:])]
            return [x for x in d if x is not None and x in B]
        idx = {j: i for i, j in enumerate(J)}
        rp = sorted({par[j] for j in J if not jig(par[j])}, key=list(B).index)
        need, stack = set(), list(rp)
        while stack:
            j = stack.pop()
            if j in need: continue
            need.add(j); stack += deps(j)
        if any(jig(j) for j in need): why = 'the jiggle roots\' parents depend on a gmJ_ joint'
        else:
            m = _JigModel()
            m.B, m.par, m.J = B, par, J
            m.only = [j for j in B if j in need]
            m.forest = gpujiggle.Forest([idx[par[j]] if jig(par[j]) else -1 for j in J], [B[j][0] for j in J], [B[j][1] for j in J],
                                        [P.get(j) for j in J], [_G.get('jig', {}).get(j, 30.0) for j in J])
            m.rp = [par[J[r]] for r in m.forest.roots]
            m.simj = [j for j in J if j in P]                               # the joints JiggleSim.M holds, in its order
            m.live = [i for i, j in enumerate(J) if j in P and P[j].get('jiggle_type', 1.0) != 0.0]   # the joints with a tip
    if why: _warn('%s: jiggle physics on the CPU: %s' % (_G.get('slug', '?'), why))
    _G['jigmodel'][id(dm)] = (dm, m)
    return m


def _jig_mask(key, n):
    if key[0] == 'every': return np.arange(n) % key[1] == 0 if key[1] else np.arange(n) == n - 1
    h, e = key[1], key[2]; k = np.arange(n)                 # ('after', h, e): every e-th step from step h
    return (k >= h) & ((k - h) % e == 0)


def _jig_timeline(m, steps, key, state):
    import gpujiggle
    S, R = len(steps), len(m.rp)
    A, b, seen = np.empty((S, R, 3, 3)), np.empty((S, R, 3)), {}
    for k, (pose, _, _) in enumerate(steps):
        t = seen.get(id(pose))
        if t is None:
            T = skin_transforms(m.B, m.par, pose, only=m.only)
            t = seen[id(pose)] = (np.array([T[j][0] for j in m.rp]), np.array([T[j][1] for j in m.rp]))
        A[k], b[k] = t
    return gpujiggle.Timeline(A, b, [s[1] for s in steps], [s[2] for s in steps], move=bool(_G.get('move')),
                              record=_jig_gpu_mask(key, S), state=state)


def _jig_state(m):
    st = _G['sim'].st
    if not st: return None
    tip, vel, live = np.zeros((len(m.J), 3)), np.zeros((len(m.J), 3)), np.zeros(len(m.J), bool)
    for i, j in enumerate(m.J):
        if j in st: tip[i], vel[i] = st[j]; live[i] = True
    return tip, vel, live


def _jig_gpu_mask(key, n):
    """the steps the GPU records: the run's own, and the last (JiggleSim.M holds the last step's turns when a run ends)"""
    r = _jig_mask(key, n).copy(); r[-1] = True
    return r


def _jig_unpack(m, steps, key, res):
    """gpujiggle's result as jig_run's [(pose, {joint: R})], and the sim's state and M set as JiggleSim leaves them"""
    sim = _G['sim']; want = _jig_mask(key, len(steps)); rec = np.nonzero(_jig_gpu_mask(key, len(steps)))[0]
    idx = {j: i for i, j in enumerate(m.J)}; cols = [idx[j] for j in m.simj]
    rot = res.rot
    allr = [(steps[k][0], {j: rot[n, c] for j, c in zip(m.simj, cols)}) for n, k in enumerate(rec)]
    out = [r for r, k in zip(allr, rec) if want[k]]
    tip, vel, live = res.state
    sim.st.clear(); sim.st.update({m.J[i]: (tip[i].copy(), vel[i].copy()) for i in m.live if live[i]})
    sim.M.clear(); sim.M.update(allr[-1][1]); sim.step = False
    return out


def _jig_args():
    """cs2view's own constants for gpujiggle.run, so retuning them here moves both paths"""
    return dict(substeps=JIG_SUBSTEPS, dt=_G['sim'].dt, sag=JIG_SAG, lag=JIG_LAG)


def _jig_gpu_run(part, m, steps, key):
    c = _G.setdefault('jigcache', {}); k = (id(m), id(steps), key, bool(_G.get('move')))
    if not _G['sim'].st and k in c: res = c[k][1]                  # batched ahead by jig_prefetch (from a cleared state, as here)
    else:
        try: res = _G['jgpu'].run([(m.forest, _jig_timeline(m, steps, key, _jig_state(m)))], **_jig_args())[0]
        except Exception as e:                                       # the GPU failed mid-run: this and every later run on the CPU
            _G['jig_cpu'] = True; _warn('jiggle physics on the CPU: GPU run failed (%s)' % repr(e)[:200])
            if key[0] == 'every': return _jig_run_cpu(part, steps, key[1])
            _jig_run_cpu(part, steps[:key[1]]); return _jig_run_cpu(part, steps[key[1]:], key[2])
    return _jig_unpack(m, steps, key, res)


def jig_prefetch(part, runs):
    """runs: [(steps, key, move)], each from a cleared state: all of them in one GPU dispatch, kept for jig_run / jig_settle / jig_demo
    to pick up (the same model, and the call's steps object, record key and move flag must match). Does nothing on the CPU path."""
    m = _jig_model(part)
    if m is None or not runs: return
    c = _G.setdefault('jigcache', {}); mv = _G.get('move'); jobs = []
    for steps, key, move in runs:
        _G['move'] = move; jobs.append((m.forest, _jig_timeline(m, steps, key, None)))
    _G['move'] = mv
    try: res = _G['jgpu'].run(jobs, **_jig_args())
    except Exception as e:                                           # the GPU failed: this and every later run on the CPU
        _G['jig_cpu'] = True; _warn('jiggle physics on the CPU: GPU batch failed (%s)' % repr(e)[:200]); return
    for (steps, key, move), r in zip(runs, res): c[(id(m), id(steps), key, bool(move))] = (steps, r)


def settle_steps(pose, secs=2.0):
    """jig_settle's steps for a pose (one list per pose and length, so a prefetched run is found again)"""
    c = _G.setdefault('stepcache', {}); k = ('settle', id(pose), secs)
    if k not in c: c[k] = (pose, [(pose, 0.0, (0.0, 0.0))] * int(secs * 60))
    return c[k][1]


def jig_settle(part, pose, secs=2.0):
    """the jiggle turns of a still pose after it has hung for `secs`"""
    if _G.get('sim') is None: return None
    _G['sim'].st.clear()
    r = jig_run(part, settle_steps(pose, secs))[-1][1]
    return r


def pose_mix(a, b, w):
    """the pose w of the way from a to b: each joint's turn slerped, its position lerped (joints in one only: as there).
    One batched scipy call per pose pair (it was one per joint)."""
    if w <= 0.0: return a
    if w >= 1.0: return b
    from scipy.spatial.transform import Rotation
    out, mixed = dict(a), {}
    com = [j for j in b if j in a]
    if com:
        Ra = np.array([a[j][0] for j in com]); Rb_ = np.array([b[j][0] for j in com])
        Rm = Ra @ Rotation.from_rotvec(w * Rotation.from_matrix(np.swapaxes(Ra, 1, 2) @ Rb_).as_rotvec()).as_matrix()
        tm = (1 - w) * np.array([np.asarray(a[j][1], float) for j in com]) + w * np.array([np.asarray(b[j][1], float) for j in com])
        mixed = dict(zip(com, zip(Rm, tm)))
    for j in b: out[j] = mixed[j] if j in a else b[j]
    return out


def run_at(run, t):
    """the run loop at t seconds, between its RUN_FRAMES samples: the game plays the clip continuously; stepping the 8 samples jolted
    the jiggle every 5.6 steps (skink52 17 Dec 2026: "when stopping jumping etc the jiggle bones all behave strange and jerky")"""
    x = (t / RUN_LOOP % 1.0) * len(run); i = int(x)
    return pose_mix(run[i % len(run)], run[(i + 1) % len(run)], x - i)


_STEPS = {}       # demo_steps / runloop_steps per worker: the poses are global (init), so the steps are the same for every model


def demo_steps(idle, run, turn=None):
    """the demonstration's 60 Hz steps [(pose, yaw, (x, y))]: stand, run (speeding up), stop dead, turn `turn` degrees on the spot (DEMO_TURN), settle"""
    turn = DEMO_TURN if turn is None else turn
    key = ('demo', id(idle), id(run), turn, DEMO_SECS, DEMO_SPEED, RUN_LOOP)
    if key in _STEPS: return _STEPS[key][1]
    steps = []; px = py = 0.0; v = 0.0; yaw = 0.0; T = DEMO_SECS
    for k in range(int(T * 60)):
        t = k / 60.0
        if 0.4 <= t < 1.8: v = min(DEMO_SPEED, v + DEMO_SPEED / 0.25 / 60)
        else: v = max(0.0, v - DEMO_SPEED / 0.12 / 60)
        pose = pose_mix(idle, run_at(run, max(0.0, t - 0.4)), v / DEMO_SPEED) if v > 0 else idle
        if 2.3 <= t < 2.55: yaw += turn / (0.25 * 60)
        # the turn is on the spot: the position was (distance run) x (heading), so turning swung the model round the start point,
        # ~60 u a frame after a 350 u run, and every jiggle tip was left far behind (skink52 17 Dec 2026: the snapping on scp_5)
        a = np.radians(yaw); px += v / 60.0 * np.cos(a); py += v / 60.0 * np.sin(a)
        steps.append((pose, yaw, (px, py)))
    _STEPS[key] = ((idle, run), steps)          # the poses kept so their ids stay unique
    return steps


def demo_hang_steps(idle, run):
    """jig_demo's whole timeline: DEMO_HANG steps hanging still, then demo_steps (recorded from DEMO_HANG on, every 60 // DEMO_FPS)"""
    key = ('demohang', id(idle), id(run), DEMO_TURN, DEMO_SECS, DEMO_SPEED, RUN_LOOP)
    if key not in _STEPS: _STEPS[key] = ((idle, run), [(idle, 0.0, (0.0, 0.0))] * DEMO_HANG + demo_steps(idle, run))
    return _STEPS[key][1]


def runloop_steps(run):
    """anim()'s run loop with the jiggle swinging: two loops at speed, played between the samples; (steps, record every `per`)"""
    key = ('runloop', id(run), RUN_LOOP, DEMO_SPEED)
    if key not in _STEPS:
        per = max(1, round(RUN_LOOP * 60 / len(run)))
        _STEPS[key] = (run, ([(run_at(run, k * RUN_LOOP / (per * len(run))), 0.0, (DEMO_SPEED * k / 60.0, 0.0)) for k in range(2 * per * len(run))], per))
    return _STEPS[key][1]


def jig_demo(part, idle, run):
    """the review's jiggle demonstration at 60 Hz: stand, run (speeding up), stop dead, (turn DEMO_TURN degrees,) settle; DEMO_FPS frames.
    The pose blends from standing to running by speed, as CS2's locomotion does (a cut from the run pose to standing at the stop was a
    jolt the game doesn't have), and the run clip plays between its samples (run_at). On the GPU the hang and the demo are one timeline."""
    _G['sim'].st.clear()
    m = _jig_model(part)
    if m is not None: return _jig_gpu_run(part, m, demo_hang_steps(idle, run), ('after', DEMO_HANG, 60 // DEMO_FPS))
    steps = demo_steps(idle, run)
    jig_run(part, [(idle, 0.0, (0.0, 0.0))] * DEMO_HANG)                  # hang first
    return jig_run(part, steps, 60 // DEMO_FPS)


DEMO_SECS, DEMO_SPEED, RUN_LOOP, DEMO_HANG = 3.6, 250.0, 0.75, 90
DEMO_FPS = int(os.environ.get('CS2VIEW_DEMO_FPS', '30'))     # 15 before 17 Dec 2026; the gallery now uses the review page's 30 fps GIFs (skink52)
# the sharp turn after the stop, on the spot since 17 Dec 2026. The picture keeps facing the camera, so the jiggle swings round as if the body
# had turned. CS2VIEW_DEMO_TURN=0 leaves it out.
DEMO_TURN = float(os.environ.get('CS2VIEW_DEMO_TURN', '150'))


def jiggle_limits(vmdl):
    """{gmJ_ joint: angle_limit} from the model's JiggleBoneList"""
    if not os.path.exists(vmdl): return {}
    t = open(vmdl, encoding='utf-8', errors='replace').read(); out = {}
    for blk in re.findall(r'_class = "JiggleBone"(.*?)\}', t, re.S):
        n = re.search(r'jiggle_root_bone = "([^"]+)"', blk); a = re.search(r'angle_limit = ([0-9.]+)', blk)
        if n: out[n.group(1)] = float(a.group(1)) if a else 30.0
    return out


def posed(part, pose):
    dm, P, N, UV, ids, wt, jl, fs = part
    B, par = _joints(dm)
    S = skin_transforms(B, par, pose)
    I = (np.eye(3), np.zeros(3))                  # jointList can hold the mesh's own transform too: it doesn't move
    Am = np.array([S.get(j, I)[0] for j in jl]); bm = np.array([S.get(j, I)[1] for j in jl])
    wt = wt / np.maximum(wt.sum(1, keepdims=True), 1e-6)
    M = np.einsum('vj,vjab->vab', wt, Am[ids]); c = np.einsum('vj,vja->va', wt, bm[ids])
    Q = np.einsum('vab,vb->va', M, P) + c
    Nw = np.einsum('vab,vb->va', M, N); Nw /= np.maximum(np.linalg.norm(Nw, axis=1, keepdims=True), 1e-6)
    return Q, Nw, UV, fs


# ------------------------------------------------------------------ stand-in gun
# Boxes in the wpn bone's frame (x along the barrel, z up), sized like CS2's rifle bones: wpnEnd 17.2 u behind wpn, wpnTip 30.5 u ahead,
# the right hand 7 u behind and 4.5 u below. Orange so the hands read against it. Shadow models (gm_ joints) carry the gun with
# their visible right hand, as their vmdl does (gm_wpn = wpn + gm_hand_R - hand_R).
GUN_BOXES = (((-4, -0.9, -1.2), (10, 0.9, 2.4)), ((10, -0.5, -0.2), (30.5, 0.5, 1.0)), ((-17.2, -0.8, -2.4), (-4, 0.8, 1.6)),
             ((-8.5, -0.7, -5.5), (-5.5, 0.7, -1.2)), ((2, -0.7, -6.5), (5, 0.7, -1.2)))
GUN_TEX = (np.array([[[235, 125, 30, 255]]], np.uint8), None, True)


def gun(parts, pose):
    if 'wpn' not in pose: return None
    R, t = pose['wpn']
    B, par = _joints(parts[0][0])
    if 'gm_hand_R' in B and 'hand_R' in pose:
        A, b = skin_transforms(B, par, pose)['gm_hand_R']
        t = t + (A @ B['gm_hand_R'][1] + b - pose['hand_R'][1])
    V, F = [], []
    for lo, hi in GUN_BOXES:
        c = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], float)
        k = len(V) * 8
        for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
            F += [(k + q[0], k + q[1], k + q[2]), (k + q[0], k + q[2], k + q[3])]
        V.append(c)
    V = np.concatenate(V) @ R.T + t
    F = np.array(F)
    N = np.zeros_like(V)
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    for k in range(3): np.add.at(N, F[:, k], fn)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    return V, N, np.zeros((len(V), 2)), [(F, GUN_TEX)]


def posed_all(parts, pose):
    """every part posed, plus the stand-in gun"""
    out = [posed(p, pose) for p in parts]
    g = gun(parts, pose)
    return out + [g] if g is not None else out


# ------------------------------------------------------------------ picture
def draw(parts_posed, yaw, centre, scale, size=None):
    """orthographic tile, camera turned yaw degrees about Z, looking at centre; z-buffer, textures, alpha test"""
    w, h = TW * SS, TH * SS
    img, zb = np.full((h, w, 3), BG, np.float32), np.full((h, w), -1e9)
    a = np.radians(yaw); fwd = np.array([np.cos(a), np.sin(a), 0.0]); right = np.cross(fwd, [0.0, 0.0, 1.0])   # forward x up (was up x forward: a mirror image, 15 Dec 2026)
    light = -fwd * .6 + np.array([0, 0, .8]) + right * .3; light /= np.linalg.norm(light)
    for Q, Nw, UV, fs in parts_posed:
        rel = Q - centre
        sx = w / 2 + (rel @ right) * scale * SS
        sy = h * .52 - rel[:, 2] * scale * SS
        dep = -(rel @ fwd)                          # larger = nearer the camera
        sh = .45 + .55 * np.clip(Nw @ light, 0, 1)
        for faces, (tex, cut, both) in fs:
            th, tw = tex.shape[:2]
            faces = np.asarray(faces)
            if not len(faces): continue
            # a face is seen from its front when its winding (counter-clockwise from the front, as the engine culls) faces the camera
            front = (np.cross(Q[faces[:, 1]] - Q[faces[:, 0]], Q[faces[:, 2]] - Q[faces[:, 0]]) @ -fwd) > 0
            for t, fr in zip(faces, front):
                X, Y = sx[t], sy[t]
                d = (Y[1] - Y[2]) * (X[0] - X[2]) + (X[2] - X[1]) * (Y[0] - Y[2])
                if abs(d) < 1e-9: continue
                if not fr and not both: continue
                x0, x1 = max(0, int(X.min())), min(w - 1, int(X.max()) + 1)
                y0, y1 = max(0, int(Y.min())), min(h - 1, int(Y.max()) + 1)
                if x1 < x0 or y1 < y0: continue
                gx, gy = np.arange(x0, x1 + 1) + .5, (np.arange(y0, y1 + 1) + .5)[:, None]
                l0 = ((Y[1] - Y[2]) * (gx - X[2]) + (X[2] - X[1]) * (gy - Y[2])) / d
                l1 = ((Y[2] - Y[0]) * (gx - X[2]) + (X[0] - X[2]) * (gy - Y[2])) / d
                l2 = 1 - l0 - l1
                z = l0 * dep[t[0]] + l1 * dep[t[1]] + l2 * dep[t[2]]
                sub = zb[y0:y1 + 1, x0:x1 + 1]
                m = (l0 >= -1e-4) & (l1 >= -1e-4) & (l2 >= -1e-4) & (z > sub)
                if not m.any(): continue
                k = np.stack([l0[m], l1[m], l2[m]], 1)
                uv = (k @ UV[t]) % 1.0
                col = tex[np.clip((uv[:, 1] * th).astype(int), 0, th - 1), np.clip((uv[:, 0] * tw).astype(int), 0, tw - 1)]
                s = k @ (sh[t] if fr else sh[t] * .7)
                if cut is not None:
                    on = col[:, 3] >= cut
                    if not on.any(): continue
                    idx = np.argwhere(m); m = np.zeros_like(m); m[tuple(idx[on].T)] = True
                    col, s = col[on], s[on]
                sub[m] = z[m]
                img[y0:y1 + 1, x0:x1 + 1][m] = col[:, :3] * s[:, None]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).resize(size or (TW, TH), Image.LANCZOS)


# ------------------------------------------------------------------ the same picture on the GPU (moderngl, OpenGL 3.3): ~100x faster
VS = """#version 330
in vec3 pos; in vec3 nrm; in vec2 uv; uniform vec3 C, R, F; uniform float sc, w, h;
out vec3 vn; out vec2 vuv;
void main(){ vec3 r = pos - C; float px = w*.5 + dot(r, R)*sc, py = h*.52 - r.z*sc;
  gl_Position = vec4(px/w*2.-1., 1.-py/h*2., dot(r, F)/400., 1.); vn = nrm; vuv = uv; }"""
FS = """#version 330
in vec3 vn; in vec2 vuv; uniform sampler2D tex; uniform vec3 L; uniform float cut; out vec4 o;
void main(){ vec4 c = texture(tex, vuv); if (cut >= 0. && c.a*255. < cut) discard;
  float s = .45 + .55*clamp(dot(normalize(vn), L), 0., 1.); if (!gl_FrontFacing) s *= .7; o = vec4(c.rgb*s, 1.); }"""


class GPU:
    def __init__(self):
        import moderngl
        self.mgl = moderngl
        self.ctx = moderngl.create_standalone_context()
        self.prog = self.ctx.program(vertex_shader=VS, fragment_shader=FS)
        w, h = TW * SS, TH * SS
        self.fbo = self.ctx.framebuffer(self.ctx.renderbuffer((w, h)), self.ctx.depth_renderbuffer((w, h)))
        self.tex = {}

    def release_textures(self):
        with self.ctx:
            for t, _ in self.tex.values(): t.release()
        self.tex.clear()

    def texture(self, img):
        k = id(img)
        if k not in self.tex:
            t = self.ctx.texture((img.shape[1], img.shape[0]), 4, np.ascontiguousarray(img[..., :4] if img.shape[2] >= 4 else
                                 np.dstack([img, np.full(img.shape[:2], 255, np.uint8)])).astype(np.uint8).tobytes())
            t.repeat_x = t.repeat_y = True; t.build_mipmaps(); t.filter = (self.mgl.LINEAR_MIPMAP_LINEAR, self.mgl.LINEAR)
            self.tex[k] = (t, img)              # keep img alive so its id stays unique
        return self.tex[k][0]

    def draw(self, parts_posed, yaw, centre, scale, size=None):
        # entered every time: gpujiggle's compute context (created later in the same process) is current otherwise, and drawing
        # went to it: black tiles (17 Dec 2026)
        with self.ctx: return self._draw(parts_posed, yaw, centre, scale, size)

    def _draw(self, parts_posed, yaw, centre, scale, size=None):
        ctx, pr = self.ctx, self.prog
        w, h = TW * SS, TH * SS
        a = np.radians(yaw); fwd = np.array([np.cos(a), np.sin(a), 0.0]); right = np.cross(fwd, [0.0, 0.0, 1.0])
        light = -fwd * .6 + np.array([0, 0, .8]) + right * .3; light /= np.linalg.norm(light)
        self.fbo.use(); ctx.viewport = (0, 0, w, h); ctx.clear(*(np.array(BG) / 255.0), 1.0, depth=1.0)
        ctx.enable(self.mgl.DEPTH_TEST); ctx.front_face = 'ccw'
        pr['C'].value = tuple(centre); pr['R'].value = tuple(right); pr['F'].value = tuple(fwd)   # depth: farther = larger
        pr['sc'].value = scale * SS; pr['w'].value = w; pr['h'].value = h; pr['L'].value = tuple(light)
        for Q, Nw, UV, fs in parts_posed:
            vb = ctx.buffer(np.hstack([Q, Nw, UV]).astype('f4').tobytes())
            for faces, (tex, cut, both) in fs:
                faces = np.asarray(faces, 'i4')
                if not len(faces): continue
                ib = ctx.buffer(faces.tobytes())
                va = ctx.vertex_array(pr, [(vb, '3f 3f 2f', 'pos', 'nrm', 'uv')], ib)
                if both: ctx.disable(self.mgl.CULL_FACE)
                else: ctx.enable(self.mgl.CULL_FACE); ctx.cull_face = 'back'
                self.texture(tex).use(0); pr['tex'].value = 0; pr['cut'].value = -1.0 if cut is None else float(cut)
                va.render(self.mgl.TRIANGLES); va.release(); ib.release()
            vb.release()
        im = np.frombuffer(self.fbo.read(components=3), np.uint8).reshape(h, w, 3)[::-1]
        e = ctx.error
        if e != 'GL_NO_ERROR': raise RuntimeError('OpenGL error while drawing: %s' % e)
        return Image.fromarray(im).resize(size or (TW, TH), Image.LANCZOS)


def tile(pp, yaw, centre, scale, size=None):
    g = _G.get('gpu')
    if g is None and _G.get('use_gpu', True):
        try: g = _G['gpu'] = GPU()
        except Exception as e: _G['use_gpu'] = False; print('GPU unavailable, drawing (and the jiggle) on the CPU:', repr(e)[:200], flush=True)
    if g:
        try:
            im = g.draw(pp, yaw, centre, scale, size)
            if np.asarray(im).std() > 0.0: return im
            # nothing drawn: what a lost context (a GPU reset, from any process) gives back without an error. Checked on the CPU:
            # only if that draws something is the GPU taken to have failed
            c = draw(pp, yaw, centre, scale, size)
            if np.asarray(c).std() == 0.0: return c
            raise RuntimeError('the GPU drew an empty tile where the CPU draws the model (a GPU reset?)')
        except Exception as e:
            _G['use_gpu'] = False; _G['gpu'] = None
            print('GPU drawing failed, drawing (and the jiggle) on the CPU from here:', repr(e)[:200], flush=True)
    return draw(pp, yaw, centre, scale, size)


def sheet(parts, poses, out, label, views=('front', 'side')):
    cols = []
    for name, pose in poses:
        pp = posed_all(parts, pose)
        allq = np.concatenate([q for q, *_ in pp])
        root = pose.get('pelvis', (None, allq.mean(0)))[1]
        centre = np.array([root[0], root[1], _G.get('cz', 36.0)])
        def view(v):
            if v.startswith('neck'):   # close-up of neck and shoulders from the side: a hump or stretch shows in the outline
                n = pose.get('neck_0', (None, centre + [0, 0, 22]))[1]
                return tile(pp, VIEWS['profile' if v == 'neck' else v[5:]], np.array([n[0], n[1], n[2] - 1.0]), TH / 92.0 * _G.get('fit', 1.0) * NECK_ZOOM)
            return tile(pp, VIEWS[v], centre, TH / 92.0 * _G.get('fit', 1.0))
        cols.append((name, [view(v) for v in views]))
    im = Image.new('RGB', (TW * len(cols) + 4 * (len(cols) - 1), 16 + TH * len(views) + 4 * (len(views) - 1)), BG)
    dr = ImageDraw.Draw(im)
    dr.text((4, 2), label, fill=(220, 220, 220))
    for k, (name, tiles) in enumerate(cols):
        for r, t in enumerate(tiles): im.paste(t, (k * (TW + 4), 16 + r * (TH + 4)))
        dr.text((k * (TW + 4) + 4, 18), name, fill=(200, 200, 200))
    im.save(out + '.tmp', 'PNG'); os.replace(out + '.tmp', out)


HAND_ZOOM, HAND_POSES = 3.4, 3      # hands(): the first HAND_POSES still poses, each hand close up from its own front quarter


def hands(parts, poses, out):
    """<slug>_hands.jpg: right hand (top row) and left hand (bottom row), close up, in the weapon poses"""
    cols = []
    for name, pose in poses[:HAND_POSES]:
        pp = posed_all(parts, pose)
        row = []
        for j, yaw in (('hand_R', 135.0), ('hand_L', 225.0)):
            c = pose.get(j, (None, np.zeros(3)))[1]
            row.append(tile(pp, yaw, np.array([c[0], c[1], c[2] - 2.0]), TH / 92.0 * _G.get('fit', 1.0) * HAND_ZOOM))
        cols.append((name, row))
    im = Image.new('RGB', (TW * len(cols) + 4 * (len(cols) - 1), 16 + TH * 2 + 4), BG)
    dr = ImageDraw.Draw(im)
    for k, (name, tiles) in enumerate(cols):
        for r, t in enumerate(tiles): im.paste(t, (k * (TW + 4), 16 + r * (TH + 4)))
        dr.text((k * (TW + 4) + 4, 2), name + ' - right hand above, left below', fill=(200, 200, 200))
    im.save(out + '.tmp', 'JPEG', quality=80); os.replace(out + '.tmp', out)


def strip(parts, poses, out):
    """<slug>_strip.jpg (--site): one row, STRIP's poses and views, the neck close-ups centred on the neck the mesh follows"""
    by = dict(poses); tiles = []
    for name, v in STRIP:
        pose = by[name]
        _G['jigM'] = jig_settle(parts[0], pose)
        pp = [posed(p, pose) for p in parts] if v.startswith('neck') else posed_all(parts, pose)     # no gun in front of the neck
        s = TH / 92.0 * _G.get('fit', 1.0)
        if v.startswith('neck'):
            B, par = _joints(parts[0][0])
            if 'gm_neck_0' in B:
                A, b = skin_transforms(B, par, pose)['gm_neck_0']; n = A @ B['gm_neck_0'][1] + b
            else: n = pose['neck_0'][1]
            tiles.append(tile(pp, VIEWS['profile' if v == 'neck' else 'back'], np.array([n[0], n[1], n[2] - 1.0]), s * NECK_ZOOM))
        else:
            root = pose.get('pelvis', (None, np.zeros(3)))[1]
            tiles.append(tile(pp, VIEWS[v], np.array([root[0], root[1], _G.get('cz', 36.0)]), s))
    _G['jigM'] = None
    im = Image.new('RGB', (TW * len(tiles), TH))
    for k, t in enumerate(tiles): im.paste(t, (k * TW, 0))
    im.save(out + '.tmp', 'JPEG', quality=74); os.replace(out + '.tmp', out)


def hand_gap(parts, poses):
    """shadow builds: how far (u) the visible left hand is from the gun's fore grip in the rifle idle, the gun riding the visible
    right hand (gm_wpn). None for other builds (their hands are CS2's)."""
    pose = dict(poses)['rifle idle']
    B, par = _joints(parts[0][0])
    if 'gm_hand_L' not in B or 'gm_hand_R' not in B: return None
    S = skin_transforms(B, par, pose)
    at = lambda j: S[j][0] @ B[j][1] + S[j][1]
    shift = at('gm_hand_R') - pose['hand_R'][1]
    return round(float(np.linalg.norm(at('gm_hand_L') - (pose['hand_L'][1] + shift))), 1)


def fit(parts, poses, views, run=None):
    """how much to shrink a model so it stays inside every frame (1.0 = the usual scale; only ever smaller): its outline in each still
    pose as drawn from each full-body view, each run frame from the run's view, and the turntable pose from any direction"""
    s0, f = TH / 92.0, 1.0

    def rel(pose):
        Q = np.concatenate([posed(p, pose)[0] for p in parts])
        root = pose.get('pelvis', (None, Q.mean(0)))[1]
        return Q - [root[0], root[1], _G.get('cz', 36.0)]

    def lim(R, half):                                    # half-width needed (u) -> largest allowed factor
        return min(.49 * TW / (half * s0 + 1e-6), .50 * TH / (max(R[:, 2].max(), 1.0) * s0), .47 * TH / (max(-R[:, 2].min(), 1.0) * s0))

    def across(R, yaw):
        a = np.radians(yaw); return np.abs(R @ np.cross([np.cos(a), np.sin(a), 0.0], [0.0, 0.0, 1.0])).max()
    for pose in poses:
        R = rel(pose)
        for v in views:
            if v in VIEWS: f = min(f, lim(R, across(R, VIEWS[v])))
    for k, pose in enumerate(run or []):
        R = rel(pose)
        f = min(f, lim(R, np.hypot(R[:, 0], R[:, 1]).max() if k == 0 else across(R, VIEWS['side'])))
    return f


def anim(parts, run, out):
    """<slug>_anim.jpg: one row of ANIM_W x ANIM_H tiles, RUN_FRAMES of the run loop (front three-quarter) then TURN_ANGLES views
    of its first frame all the way round (from the front, turning left): the review page plays the one and spins the other"""
    root = run[0].get('pelvis', (None, np.zeros(3)))[1]; centre = np.array([root[0], root[1], _G.get('cz', 36.0)])
    _G['move'] = True; s_ = TH / 92.0 * _G.get('fit', 1.0)
    if _G.get('sim') is not None:          # the run loop with the jiggle swinging: two loops at speed, the second drawn
        _G['sim'].st.clear(); steps, per = runloop_steps(run)     # played between the samples, recorded on them
        rec = jig_run(parts[0], steps, per)[len(run):]
        tiles = []
        for f, M in rec: _G['jigM'] = M; tiles.append(tile(posed_all(parts, f), VIEWS['side'], centre, s_, (ANIM_W, ANIM_H)))
        _G['jigM'] = jig_settle(parts[0], run[0])
    else: tiles = [tile(posed_all(parts, f), VIEWS['side'], centre, s_, (ANIM_W, ANIM_H)) for f in run]
    pp = posed_all(parts, run[0])
    tiles += [tile(pp, VIEWS['front'] + 360.0 * k / TURN_ANGLES, centre, TH / 92.0 * _G.get('fit', 1.0), (ANIM_W, ANIM_H)) for k in range(TURN_ANGLES)]
    im = Image.new('RGB', (ANIM_W * len(tiles), ANIM_H))
    for k, t in enumerate(tiles): im.paste(t, (k * ANIM_W, 0))
    im.save(out + ".tmp", "JPEG", quality=76); os.replace(out + '.tmp', out)
    _G['jigM'] = None
    run_gif(parts, run, centre, out.replace('_anim.jpg', '_run.gif'))
    _G['move'] = False


def run_gif(parts, run, centre, out):
    """<slug>_run.gif: the run loop turned RUN_GIF_YAW from the run view towards the face (skink52: "rotated right so face is visible"),
    cropped to the model and GIF_H tall: the gallery grid's picture"""
    from PIL import ImageChops
    s_ = TH / 92.0 * _G.get('fit', 1.0); ms = 90
    if _G.get('sim') is not None:          # models with jiggle bones: the physics demonstration (stand, run, stop, turn, settle)
        tiles = []; ms = 1000 // DEMO_FPS
        for f, M in jig_demo(parts[0], _G['poses'][0][1], run):
            _G['jigM'] = M; tiles.append(tile(posed_all(parts, f), VIEWS['side'] + RUN_GIF_YAW, centre, s_, (ANIM_W, ANIM_H)))
        _G['jigM'] = None
    else:      # no jiggle: the same stand, run, stop and settle, without the turn (nothing swings, so it shows nothing; skink52 17 Dec 2026)
        tiles = []; ms = 1000 // DEMO_FPS
        for k, (f, _, _) in enumerate(demo_steps(_G['poses'][0][1], run, turn=0.0)):
            if k % (60 // DEMO_FPS) == 0 and k / 60.0 < 2.7: tiles.append(tile(posed_all(parts, f), VIEWS['side'] + RUN_GIF_YAW, centre, s_, (ANIM_W, ANIM_H)))
    bg = tiles[0].getpixel((1, 1)); box = None
    for t in tiles:
        b = ImageChops.difference(t, Image.new('RGB', t.size, bg)).convert('L').point(lambda v: 255 if v > 10 else 0).getbbox()
        if b: box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
    box = box or (0, 0, ANIM_W, ANIM_H)
    box = (max(0, box[0] - 4), max(0, box[1] - 4), min(ANIM_W, box[2] + 4), min(ANIM_H, box[3] + 4))
    w = max(1, round((box[2] - box[0]) * GIF_H / (box[3] - box[1])))
    fr = [t.crop(box).resize((w, GIF_H), Image.LANCZOS) for t in tiles]
    pal = fr[0].quantize(colors=96, method=Image.MEDIANCUT)
    q = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in fr]
    q[0].save(out + '.tmp', 'GIF', save_all=True, append_images=q[1:], duration=ms, loop=0, optimize=True, disposal=1)
    os.replace(out + '.tmp', out)


# ------------------------------------------------------------------ run
_G = {}


def init(poses, views, use_gpu=True, run=None): _G['poses'] = poses; _G['views'] = views; _G['use_gpu'] = use_gpu; _G['run'] = run


def jig_batch(parts):
    """every jiggle run one() will ask for (strip's settles, anim's run loop and settle, run_gif's demo), as one GPU dispatch"""
    run = _G.get('run')
    if _G.get('sim') is None or not (SITE or run): return
    runs = []
    if SITE:
        by = dict(_G['poses'])
        for name in dict.fromkeys(n for n, _ in STRIP): runs.append((settle_steps(by[name]), ('every', 0), False))
    if run:
        steps, per = runloop_steps(run)
        runs += [(steps, ('every', per), True), (settle_steps(run[0]), ('every', 0), True),
                 (demo_hang_steps(_G['poses'][0][1], run), ('after', DEMO_HANG, 60 // DEMO_FPS), True)]
    jig_prefetch(parts[0], runs)


def body_path(addon, slug): return os.path.join(addon, *make_arms.MODELS.split('/'), slug, slug + '_body.dmx')


def one(job):
    slug, addon, out = job
    try:
        _tex.clear(); _JC.clear(); _G['slug'] = slug
        for k in ('jigmodel', 'jigcache'): _G.pop(k, None)
        g = _G.get('gpu')
        if g: g.release_textures()
        dm = dmx9.DMX.load(body_path(addon, slug))
        nparts = len([e for e in dm.elements if e.type == 'DmeMesh'])
        parts = [meshes(body_path(addon, slug), addon, None, k) for k in range(nparts)]
        sj = body_path(addon, slug).replace('_body.dmx', '_shadow.json')
        _G['left'] = json.load(open(sj)).get('left_shares', {}) if os.path.exists(sj) else {}
        _G['jig'] = jiggle_limits(body_path(addon, slug).replace('_body.dmx', '.vmdl')); _G['move'] = False
        jp = jiggle_params(body_path(addon, slug).replace('_body.dmx', '.vmdl'))
        _G['sim'] = JiggleSim(jp) if jp and 'length' in next(iter(jp.values())) else None; _G['jigM'] = None
        if _G['sim'] is not None: _G['sim'].step = False
        top = max(float(posed(p, _G['poses'][0][1])[0][:, 2].max()) for p in parts)
        _G['cz'] = min(36.0, 0.5 * top)          # short models (Ziggs, 40 u): frame round their middle, not above their heads
        _G['fit'] = fit(parts, [p for _, p in _G['poses']], _G['views'], _G.get('run'))
        if _G['fit'] < 1.0: print('%s: drawn at %.0f%% to fit the frames' % (slug, _G['fit'] * 100), flush=True)
        jig_batch(parts)
        if SITE:
            strip(parts, _G['poses'], os.path.join(out, slug + '_strip.jpg'))
            anim(parts, _G['run'], os.path.join(out, slug + '_anim.jpg'))
            json.dump({'fit': round(_G['fit'], 3), 'left_hand_gap': hand_gap(parts, _G['poses'])}, open(os.path.join(out, slug + '_info.json'), 'w'))
            return slug, ''
        sheet(parts, _G['poses'], os.path.join(out, slug + '_cs2.png'), '%s - posed by CS2\'s own clips (joint positions from the clip)' % slug, _G['views'])
        if _G.get('run'):
            anim(parts, _G['run'], os.path.join(out, slug + '_anim.jpg'))
            hands(parts, _G['poses'], os.path.join(out, slug + '_hands.jpg'))
        return slug, ''
    except Exception as e: return slug, repr(e)[:300]


def main():
    a = sys.argv[1:]
    if len(a) < 2: print(__doc__); sys.exit(2)
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    addon, out = a[0], a[1]
    os.makedirs(out, exist_ok=True)
    views = tuple(opt('--views', 'front,side,neck,neck_back').split(','))
    poses, run = load_poses(run=True)
    run = run if ('--anim' in a or SITE) else None
    if '--stock' in a:
        tpl = os.environ.get('PM_TEMPLATE', r'C:\source1\playermodels\template')
        f = next(os.path.join(tpl, x) for x in os.listdir(tpl) if x.endswith('_thirdperson_body.dmx'))
        dm = dmx9.DMX.load(f)
        grey = (np.array([[[150, 150, 150, 255]]], np.uint8), None, False)
        parts = [meshes(f, addon, grey, k) for k in range(len([e for e in dm.elements if e.type == 'DmeMesh']))]
        init(poses, views, '--cpu' not in a); sheet(parts, poses, os.path.join(out, 'stock_cs2.png'), 'stock agent (template) - posed by CS2\'s own clips', views)
        print(os.path.join(out, 'stock_cs2.png')); return
    ids = (opt('--models') or open(opt('--list')).read().replace('\n', ',')).split(',')
    ids = [i.strip() for i in ids if i.strip()]
    mark = '_strip.jpg' if SITE else '_cs2.png'
    fresh = lambda s: os.path.exists(os.path.join(out, s + mark)) and os.path.getmtime(os.path.join(out, s + mark)) > os.path.getmtime(body_path(addon, s))
    todo = [i for i in ids if os.path.exists(body_path(addon, i)) and ('--force' in a or not fresh(i))]
    print('%d models, %d to draw' % (len(ids), len(todo)), flush=True)
    from concurrent.futures import ProcessPoolExecutor, as_completed
    t, bad = time.time(), 0
    with ProcessPoolExecutor(int(opt('--jobs', 8)), initializer=init, initargs=(poses, views, '--cpu' not in a, run)) as ex:
        for n, f in enumerate(as_completed([ex.submit(one, (s, addon, out)) for s in todo]), 1):
            slug, why = f.result()
            if why: bad += 1; print('FAILED %s: %s' % (slug, why), flush=True)
            elif n % 25 == 0 or n == len(todo): print('%d/%d drawn (%.0f s)' % (n, len(todo), time.time() - t), flush=True)
    print('done: %d drawn, %d failed' % (len(todo) - bad, bad))


if __name__ == '__main__':
    main()
