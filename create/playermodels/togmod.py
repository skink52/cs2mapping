"""Rigged FBX/GLB imports (the npz files fbx_export.py writes: It Takes Two, League of Legends) -> Garry's Mod player models.

    python3 -I togmod.py <gmod_ports.json> [--only slug,..] [--compile] [--studiomdl path] [--no-preview]

The reverse of gmod2cs2's job, with the same posing code: the target skeleton is a stock-shaped Source 1 ValveBiped (an HL2
citizen recompile, male or female; `ref_male` / `ref_female` in the json) instead of CS2's agent. Each limb's piece of the mesh is
turned so its bone points the way the stock bone points (GMod's animations rotate bones, so a bone's mesh must sit in its frame as
the stock model's does), at the model's own lengths ('ownall': every joint the model's own), one uniform scale fitted to the stock
joints. The skeleton keeps the stock bone orientations at the model's own joint positions, and the QC uses the proportion trick:
`reference` = the stock skeleton, `proportions` = the model's, subtracted and played as an autoplay delta over m_anm/f_anm so the
animations keep the model's own proportions.

Writes, per model, under <out>/src/<slug>/: <slug>.qc, body.smd, phys.smd (one box per ragdoll bone), anims/reference.smd and
anims/proportions.smd, and materials as PNG; under <out>/addons/<slug>/: lua/autorun/<slug>_pm.lua, materials (VMT, and VTF when
VTFCmd is found), addon.json, and with --compile the .mdl set from studiomdl (Garry's Mod's bin/studiomdl.exe).
Hit boxes: one box per main bone around the vertices it carries most (groups head/chest/stomach/arms/legs as Valve's).
Ragdoll: the stock citizen's solids and joint limits ($jointconstrain), boxes sized to the model's own limbs.

Moving parts: "jiggle" in the json names the first source bone of each hair, braid, cape, rope... chain and its kind (see KIND); those bones stay in the model as
jig_<name> with a $jigglebone each, on the body joint above them. Valve's twist bones (Ulna, Wrist, Bicep, Shoulder, Elbow) come from helpers.vrd. Look at the result with
gmodview.py (poses), gmodjiggle.py (swing: stand, run, stop, turn) and gmodtest.py (the game itself).
Options per model (all optional): jiggle {bone: kind or {kind, step, host, hang, drop, fold, pivot, solid, ...}}; full {drop_bones, drop_materials} (use the export with nothing cut);
props (regex: bones left out of hit boxes); rigid [bones]; attach {bone regex: joint}; mantle 0..1; thighs {bone regex: 0..1}; even (units) and even_cloth; bits / bits_size; tuck (units);
move, scale_part, slim (reshape); spread [[bones]]; column {...} (add_column); ragdoll_chains; pelvis (units up/down); scale; head_over; hand_scale; ankle_up; ankle_fix; light; crease; helpers; look.
"""
import argparse, glob, json, os, re, shutil, subprocess, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gmod2cs2 as g
from srcmdl import SrcModel

MAX_VERTS = 60000   # per body part (Source's limit is 65536 vertices per model)
RZ = np.eye(3)      # model space -> SMD space: GMod's studiomdl writes SMD coordinates as they are (checked 8 Nov 2026: a -90 turn here came out -90 in the MDL)
HELPERS = ('ulna', 'wrist', 'elbow', 'shoulder', 'bicep', 'trapezius')   # procedural helpers of the citizen: left out
HITGROUP = {'head1': 1, 'neck1': 1, 'spine2': 2, 'spine4': 2, 'pelvis': 3, 'spine': 3, 'spine1': 3,
            'l_upperarm': 4, 'l_forearm': 4, 'l_hand': 4, 'r_upperarm': 5, 'r_forearm': 5, 'r_hand': 5,
            'l_thigh': 6, 'l_calf': 6, 'l_foot': 6, 'l_toe0': 6, 'r_thigh': 7, 'r_calf': 7, 'r_foot': 7, 'r_toe0': 7}
MAX_SOLIDS = 24      # RAGDOLL_MAX_ELEMENTS
# ragdoll: the citizen's solids; each takes the vertices of the bones listed (its own and the merged ones)
RAGDOLL = {'pelvis': ('pelvis', 'spine', 'spine1'), 'spine2': ('spine2', 'spine4', 'l_clavicle', 'r_clavicle'), 'head1': ('head1', 'neck1'),
           'l_clavicle': (), 'r_clavicle': (), 'l_upperarm': ('l_upperarm',), 'r_upperarm': ('r_upperarm',),
           'l_forearm': ('l_forearm',), 'r_forearm': ('r_forearm',), 'l_hand': ('l_hand', 'l_finger'), 'r_hand': ('r_hand', 'r_finger'),
           'l_thigh': ('l_thigh',), 'r_thigh': ('r_thigh',), 'l_calf': ('l_calf',), 'r_calf': ('r_calf',),
           'l_foot': ('l_foot', 'l_toe0'), 'r_foot': ('r_foot', 'r_toe0')}


FACES = ((0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3))      # a box, corners in x y z order


def short(name):
    s = g.short(name)
    if s: return s
    n = name.lower().replace('valvebiped.', '')
    return {'forward': 'vb_forward', 'anim_attachment_rh': 'vb_att_rh', 'anim_attachment_lh': 'vb_att_lh'}.get(n)


def euler(R):
    """Source RadianEuler (x, y, z) with R = Rz(z) Ry(y) Rx(x)"""
    y = -np.arcsin(np.clip(R[2, 0], -1, 1))
    if abs(R[2, 0]) < 0.99999: x, z = np.arctan2(R[2, 1], R[2, 2]), np.arctan2(R[1, 0], R[0, 0])
    else: x, z = np.arctan2(-R[1, 2], R[1, 1]), 0.0
    return x, y, z


# ---------------------------------------------------------------- the stock ValveBiped skeleton as a gmod2cs2 template
class VBTemplate:
    """A stock GMod player model's skeleton, named like CS2's joints so gmod2cs2.Converter can pose onto it."""
    def __init__(self, mdl):
        m = SrcModel(mdl)
        self.src = m
        self.vb, self.W, self.parent, self.order = {}, {}, {}, []
        kept = {}
        for i, b in enumerate(m.bones):
            s = short(b['name'])
            if s is None or any(s.endswith(h) for h in HELPERS): continue
            cs = g.VB2CS.get(s, s)
            if cs in self.W: continue
            p = b['parent']
            while p >= 0 and p not in kept: p = m.bones[p]['parent']
            kept[i] = cs
            self.vb[cs] = b['name']; self.W[cs] = (b['world'][:, :3].copy(), b['world'][:, 3].copy())
            self.parent[cs] = kept.get(p); self.order.append(cs)
        self.joints = list(self.order)
        self.stock = self
        self.W0 = dict(self.W)          # as stored (the frame the output is written in)
        # the posing code works facing +X (toes ahead); stock MDLs face other ways (the citizen: -Y). Turn about Z.
        f = sum(self.W['ball_' + s][1] - self.W['ankle_' + s][1] for s in 'LR'); f[2] = 0
        a = np.arctan2(f[1], f[0])
        self.Tf = g.rot_axis(np.array([0, 0, 1.]), -a)
        self.W = {c: (self.Tf @ R, self.Tf @ t) for c, (R, t) in self.W.items()}
        # attachments of the citizen (eyes, mouth, chest, hands, head): bone + local 3x4
        self.attachments = m_attachments(mdl, m)

    def J(self, n): return self.W[n][1]


def m_attachments(path, m):
    import struct
    d = open(path, 'rb').read()
    def s(o): e = d.index(b'\0', o); return d[o:e].decode('latin-1')
    na, ai = struct.unpack_from('<ii', d, 240)
    out = []
    for k in range(na):
        o = ai + k * 92
        out.append((s(o + struct.unpack_from('<i', d, o)[0]), m.bones[struct.unpack_from('<i', d, o + 8)[0]]['name'],
                    np.array(struct.unpack_from('<12f', d, o + 12)).reshape(3, 4)))
    return out


def ragdoll_limits(phy):
    """the citizen's ragdoll: {child bone: (parent bone, {axis: (min, max)})} and the pairs that collide, from the .phy's text section"""
    t = open(phy, 'rb').read().decode('latin-1')
    names = dict(re.findall(r'"index" "(\d+)"\s*"name" "([^"]+)"', t))
    out = {}
    for blk in re.findall(r'ragdollconstraint \{(.*?)\}', t, re.S):
        kv = dict(re.findall(r'"(\w+)" "([^"]*)"', blk))
        out[names[kv['child']]] = (names[kv['parent']], {a: (float(kv[a + 'min']), float(kv[a + 'max'])) for a in 'xyz'})
    return out, [tuple(names[x] for x in p.split(',')) for p in re.findall(r'"collisionpair" "(\d+,\d+)"', t)]


# ---------------------------------------------------------------- source model
def clean(n): return re.sub(r'[^A-Za-z0-9_]', '_', n)


def add_column(m, names, c):
    """a pillar of balls between two bones that have nothing between them (Orianna's waist: Riot leaves it open), in the colour of `like`'s skin.
    {"from": bone, "to": bone, "z": [low, high], "r": radius, "balls": 3, "like": bone, "uv": [u, v]}"""
    ix = [names.index(c['from']), names.index(c['to'])]; a, b = (m.bones[i]['world'][:, 3] for i in ix); (z0, z1), r, nb = c['z'], c['r'], c.get('balls', 3); P, S, I = [], [], []; n = 14
    prof = [(z0 + (z1 - z0) * (k + (1 - np.cos(x)) / 2) / nb, max(r * np.sin(x) ** .7 if 0 < x < np.pi else 0., r * .55)) for k in range(nb) for x in np.linspace(0, np.pi, 7)[(1 if k else 0):]]
    for z, rr in prof:
        f = (z - z0) / (z1 - z0); o = a + (b - a) * np.clip((z - a[2]) / (b[2] - a[2]), 0, 1); an = np.arange(n) * 2 * np.pi / n; P.append(np.stack([o[0] + rr * np.cos(an), o[1] + rr * np.sin(an), np.full(n, z)], 1)); S.append(np.full(n, f))
    P, f = np.vstack(P), np.concatenate(S)
    for k in range(len(prof) - 1):
        for j in range(n): p, q = k * n + j, k * n + (j + 1) % n; I += [[p, q, q + n], [p, q + n, p + n]]
    N0 = len(m.V); w = np.zeros((len(P), m.W.shape[1])); bi = np.zeros((len(P), m.W.shape[1]), m.B.dtype); w[:, 0], w[:, 1] = 1 - f, f; bi[:, 0], bi[:, 1] = ix
    m.V = np.vstack([m.V, P]); m.W = np.vstack([m.W, w]); m.B = np.vstack([m.B, bi]); m.UV = np.vstack([m.UV, np.tile(c['uv'], (len(P), 1))])
    if getattr(m, 'N', None) is not None: m.N = np.vstack([m.N, np.tile([0, 0, 1.], (len(P), 1))])
    me = m.parts[0]['models'][0]['meshes'][c.get('mesh', 0)]; me['tris'] = np.vstack([me['tris'], np.array(I) + N0])


def load_source(it, cfg):
    """-> (SrcModel, folder of its materials, per-triangle keep mask per mesh is applied). "full": {"drop_bones": regex, "drop_materials": [..]} takes an export made
    without --drop-weapons from <out>/npz/<slug>/ (the shared one cut Kayn's braid, Rakan's feather cape and Akali's bag as if they were props) and leaves out only what
    is named here; the shared npz's parents are kept."""
    slug = it['slug']; root = os.path.join(cfg['work'], 'fbx', slug); full = it.get('full')
    shared = os.path.join(root, slug + '.npz')
    if full:
        root = os.path.join(cfg['out'], 'npz', slug); npz = os.path.join(root, slug + '.npz')
        if not os.path.exists(npz):
            import fbxprep
            os.makedirs(root, exist_ok=True)
            subprocess.run([fbxprep.blender(), '-b', '--factory-startup', '-P', os.path.join(HERE, 'fbx_export.py'), '--',
                            os.path.join(cfg['work'], 'league of legends', it['source']), npz], check=True, capture_output=True)
    m = SrcModel(npz if full else shared)
    names = [b['name'] for b in m.bones]
    if full and os.path.exists(shared):
        z = np.load(shared)
        if [str(n) for n in z['names']] == names:
            for b, p in zip(m.bones, z['parents']): b['parent'] = int(p)
    # Riot's "<name>_SKN" bones hang off helpers at the root (Rakan's Wing4_SKN, Kayn's C_Hair3_Skn): back onto their own chain
    at = {n.lower(): i for i, n in enumerate(names)}
    for i, n in enumerate(names):
        mm = re.match(r'(?i)(.*?)(\d*)_skn$', n)
        if not mm: continue
        base, k = mm.group(1).lower(), int(mm.group(2) or 1)
        p = next((at[x] for x in ('%s%d' % (base, k), '%s%d_skn' % (base, k - 1), '%s%d' % (base, k - 1)) if x in at and at[x] != i), None)
        if p is not None: m.bones[i]['parent'] = p
    for chain in it.get('spread', []):                       # hair hung on the last bone of its chain (Nilah): shared out over the chain by height, so that it bends
        ix = [names.index(n) for n in chain]; z = np.array([m.bones[i]['world'][2, 3] for i in ix]); q = np.where(np.isin(m.B, ix) & (m.W > 0)); zv = m.V[q[0], 2]; k = np.clip(np.searchsorted(-z, -zv) - 1, 0, len(ix) - 1); lo = np.minimum(k + 1, len(ix) - 1)
        f = np.where(lo > k, np.clip((z[k] - zv) / np.maximum(z[k] - z[lo], 1e-6) - .5, 0, 1), 0); add = np.zeros((len(m.W), 1)); m.W = np.hstack([m.W, np.zeros_like(m.W)]); m.B = np.hstack([m.B, m.B]); n = m.W.shape[1] // 2
        w = m.W[q].copy(); m.B[q] = np.array(ix)[k]; m.W[q] = w * (1 - f); m.B[q[0], q[1] + n] = np.array(ix)[lo]; m.W[q[0], q[1] + n] = w * f
    if it.get('column'): add_column(m, names, it['column'])
    if full:
        rx = re.compile(full.get('drop_bones') or r'$^', re.I); bad = np.array([bool(rx.fullmatch(n)) for n in names])
        share = (m.W * bad[m.B]).sum(1) / np.maximum(m.W.sum(1), 1e-9) > 0.5; dm = {x.lower() for x in full.get('drop_materials', [])}
        for me in m.parts[0]['models'][0]['meshes']:
            me['tris'] = me['tris'][~share[me['tris']].any(1)] if m.textures[me['material']].split('/')[-1] not in dm else np.zeros((0, 3), int)
    return m, root


# ---------------------------------------------------------------- the model's own bones that swing
# Per kind of part. k: spring and gravity together (1/s2: how fast it swings), z: damping ratio, run: how far the whole chain trails at 250 u/s (degrees), lim: how far it can
# bend in all, inw: how far a joint may swing towards the body (pitch_constraint), fall: the same for the links below the hips, in all: they hang down when the chest leans over
# them, sag: gravity as a share of the spring (1 = a link that is off its rest direction hangs half way to straight down), hang: how far the rest pose is let down before the
# compile (Riot's bind poses hold capes and braids out). First set from the medians of real GMod models (521 cloth, 702 hair bones: stiffness 50, damping 4-8); the gravity is
# ours: without it a cape keeps the direction of a leaning chest like a board (seen in the game, 31 Dec 2026). length is worked out from run: a long $jigglebone length keeps a
# chain calm when the player runs and stops (theirs are about 13 x the bone).
KIND = {'braid': dict(k=80., z=.60, run=50., lim=110., inw=4., fall=30., sag=.8, hang=.80), 'pony': dict(k=80., z=.60, run=34., lim=90., inw=25., fall=0., sag=.9, hang=.50),
        'hair': dict(k=120., z=.55, run=18., lim=34., inw=3., fall=0., sag=.15, hang=0.), 'cape': dict(k=70., z=.80, run=45., lim=110., inw=2., fall=50., sag=1.2, hang=.45),
        'cloth': dict(k=90., z=.75, run=26., lim=80., inw=1.5, fall=45., sag=1.0, hang=.15), 'rope': dict(k=80., z=.60, run=28., lim=70., inw=1.5, fall=20., sag=1.0, hang=.3),
        'tail': dict(k=60., z=.70, run=30., lim=60., inw=6., fall=0., sag=.1, hang=0.), 'charm': dict(k=110., z=.50, run=10., lim=22., inw=.5, fall=0., sag=.5, hang=0.)}
RUN = 250.0


def down_turn(u, ang, axis=None):
    """rotation turning direction u towards straight down by ang (never past it)"""
    k = np.cross(u, [0, 0, -1.]); s = np.linalg.norm(k)
    if s < 1e-6: return np.eye(3)
    full = np.arctan2(s, -u[2]); return g.rot_axis(k / s, min(ang, full))


def smoothstep(x): x = np.clip(x, 0, 1); return x * x * (3 - 2 * x)


def blur(P, N, F, sigma, pts, power=2, legs=None):
    """values F at the points `pts` averaged over their neighbours that face the same way (a gauss of `sigma` units): layers of cloth mix, an arm and the chest beside it do not.
    legs: (left, right) leg weight of each vertex: the two legs nearly touch in the compile pose and must not mix, or a web of stretched mesh hangs between the knees (K'Sante, 31 Dec 2026)"""
    from scipy.sparse import csr_matrix
    from scipy.spatial import cKDTree
    t = cKDTree(P[pts]); e = t.query_pairs(2.5 * sigma, output_type='ndarray'); i = np.r_[e[:, 0], e[:, 1], np.arange(len(pts))]; j = np.r_[e[:, 1], e[:, 0], np.arange(len(pts))]
    w = np.exp(-((P[pts[i]] - P[pts[j]]) ** 2).sum(1) / (2 * sigma * sigma)) * np.where(i == j, 1., np.clip((N[pts[i]] * N[pts[j]]).sum(1), 0, 1) ** power)
    if legs is not None: l, r = legs[0][pts], legs[1][pts]; w = w * np.where(i == j, 1., np.clip(1 - 3 * (l[i] * r[j] + r[i] * l[j]), 0, 1))
    G = csr_matrix((w, (i, j)), (len(pts), len(pts))); return (G @ F[pts]) / np.asarray(G.sum(1))


def islands(V, T):
    """connected pieces of the mesh (joined where vertices share a place) -> piece number of each vertex"""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    inv = np.unique(np.round(V / .01).astype(np.int64), axis=0, return_inverse=True)[1].ravel(); t = inv[T]; e = np.vstack([t[:, [0, 1]], t[:, [1, 2]]])
    n = inv.max() + 1; return connected_components(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)), False)[1][inv]


def adjust(weights, V, N, T, it, ot, ch, dom_name, note):
    """per-model repairs of the weights, before they are cut to three a vertex: attach, mantle, thighs, even, loose metal bits (see the options in the module's text)"""
    keys = sorted({k for w in weights for k, _ in w} | {('b', c) for c in ('spine_1', 'spine_2', 'spine_3', 'leg_upper_L', 'leg_upper_R', 'pelvis') if c in ot.W}); at = {k: i for i, k in enumerate(keys)}; D = np.zeros((len(V), len(keys)))
    for i, w in enumerate(weights):
        for k, x in w: D[i, at[k]] += x
    J = ot.J; jig = [i for i, k in enumerate(keys) if k[0] == 'j']; soft = [i for i in jig if ch.list[keys[i][1]]['cfg']['kind'] == 'cloth']; loose = D[:, jig].sum(1) if jig else np.zeros(len(V))
    for rx, c in it.get('attach', {}).items():               # a part carried by another joint (Jinx's launcher: the lower back, not the bent chest)
        q = np.array([bool(re.fullmatch(rx, n, re.I)) for n in dom_name]); D[q] = 0; D[q, at['b', g.VB2CS.get(c, c)]] = 1
    if it.get('mantle'):                                      # stiff collars and shawls: what stands off the upper arm follows the chest more than the arm
        for s in 'LR':
            a, u = J('arm_upper_' + s), J('arm_lower_' + s) - J('arm_upper_' + s); x = V - a; f = np.clip(x @ u / (u @ u), 0, 1); d = np.linalg.norm(x - f[:, None] * u, axis=1); m = it['mantle'] * smoothstep((d - 2.4) / 1.8)
            for k, i in at.items():
                if k[0] == 'b' and (k[1].endswith('_' + s) and k[1].split('_')[0] in ('arm', 'shoulder', 'bicep', 'clavicle', 'elbow') and 'lower' not in k[1]): mv = D[:, i] * m; D[:, i] -= mv; D[:, at['b', 'spine_3']] += mv
    for rx, b in it.get('thighs', {}).items():               # skirt panels that ride partly on the legs under them
        q = np.where([bool(re.fullmatch(rx, n, re.I)) for n in dom_name])[0]; z = smoothstep((J('leg_upper_L')[2] - V[q, 2]) / 12.) * b; y = smoothstep(V[q, 1] / 5. + .5); D[q] *= (1 - z)[:, None]; D[q, at['b', 'leg_upper_L']] += z * y; D[q, at['b', 'leg_upper_R']] += z * (1 - y)
    if it.get('even'):                                        # layers of cloth over each other carry one weight field, or the inner one comes through when the body bends
        sg = float(it['even']); lim = [i for i, k in enumerate(keys) if k[0] == 'b' and k[1].split('_')[0] in ('spine', 'pelvis', 'leg', 'clavicle', 'arm', 'shoulder', 'bicep') and k[1] != 'arm_lower']; use = lim + (soft if it.get('even_cloth') else [])
        pts = np.where(D[:, use].sum(1) > .98)[0]; old = D.copy(); leg = [D[:, [i for i, k in enumerate(keys) if k[0] == 'b' and re.match('(leg|ankle|ball|foot).*_%s$' % s, k[1])]].sum(1) for s in 'LR']; D[pts] = blur(V, N, D, sg, pts, legs=leg)
        seam = np.unique(np.c_[np.round(V / .01), np.round(old * 50)].astype(np.int64), axis=0, return_inverse=True)[1].ravel(); c = np.bincount(seam)      # a seam's vertices share a place but not a normal: one weight for all, or the seam opens
        D = np.stack([np.bincount(seam, D[:, i]) / c for i in range(D.shape[1])], 1)[seam]
    if it.get('bits', True):                                  # buckles, rings, horns, medals: a small piece of its own keeps its shape
        isl = islands(V, T); trunk = [i for i, k in enumerate(keys) if k[0] == 'b' and k[1].split('_')[0] in ('spine', 'pelvis', 'clavicle') or k in (('b', 'leg_upper_L'), ('b', 'leg_upper_R'))]; own = D[:, trunk].sum(1); used = np.zeros(len(V), bool); used[T] = True; o = np.argsort(isl, kind='stable'); st = np.r_[0, np.flatnonzero(np.diff(isl[o])) + 1, len(o)]; n = 0
        for a, b in zip(st[:-1], st[1:]):
            q = o[a:b]; q = q[used[q]]
            if len(q) < 4 or np.ptp(V[q], axis=0).max() > it.get('bits_size', 7.) or own[q].mean() < .9 or loose[q].max() > .05: continue
            D[q] = D[q].mean(0); n += 1
        note['rigid_bits'] = n
    out = []
    for w in D:
        k = np.argsort(-w, kind='stable')[:3]; k = [x for x in k if w[x] > .02 * w[k[0]]]; tot = w[k].sum(); out.append([(keys[x], w[x] / tot) for x in k])
    return out


def reshape(V, N, own_arm, dom_name, it, ot, W, B, names):
    """small changes of the shape itself, facing +X (x ahead, y left, z up): "move" {bone: [x, y, z]}, "scale" {bone: factor about the bone's middle, sideways and ahead}, "slim" [z low, z high, y0, y1]:
    what reaches further out than y0 at this height is eased to y1 (skirts and holsters where the hands hang in GMod's idle)"""
    V = V.copy()
    share = lambda rx: (W * np.array([bool(re.fullmatch(rx, n, re.I)) for n in names])[B]).sum(1)
    for rx, d in it.get('move', {}).items(): V += share(rx)[:, None] * np.asarray(d, float)
    for rx, k in it.get('scale_part', {}).items(): s = share(rx); c = V[s > .5].mean(0); V[:, :2] += (s * (k - 1))[:, None] * (V[:, :2] - c[:2])
    if it.get('slim'):
        lo, hi, y0, y1 = it['slim']; z = smoothstep((V[:, 2] - lo + 3) / 3) * smoothstep((hi + 6 - V[:, 2]) / 6) * (1 - own_arm); y = np.abs(V[:, 1]); t = np.where(y > y0, y0 + (y1 - y0) * np.tanh((y - y0) / (y1 - y0)), y); V[:, 1] += z * (np.sign(V[:, 1]) * t - V[:, 1])
    return V


def tuck(V, N, T, WJ, ch, depth, reach=2.2):
    """skin under a cape, shawl or coat that swings: pushed in by up to `depth`, so that it does not come through the cloth when the body bends"""
    cl = [i for i, J in enumerate(ch.list) if J['cfg']['kind'] in ('cloth', 'cape')]
    if not cl: return V
    c = WJ[:, cl].sum(1); t = T[(c[T] > .5).all(1)]; at = np.where(WJ.sum(1) < .02)[0]
    if not len(t): return V
    from scipy.spatial import cKDTree
    at = at[cKDTree(V[t].reshape(-1, 3)).query(V[at])[0] < 6.]
    a, e1, e2 = V[t[:, 0]], V[t[:, 1]] - V[t[:, 0]], V[t[:, 2]] - V[t[:, 0]]; hit = np.zeros(len(V))
    for i in at:
        d = N[i]; h = np.cross(d, e2); det = (e1 * h).sum(1); ok = np.abs(det) > 1e-9; f = 1 / np.where(ok, det, 1); q = V[i] - a; u = f * (q * h).sum(1); g_ = np.cross(q, e1); v = f * (g_ @ d); r = f * (e2 * g_).sum(1); r = r[ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (r > 0) & (r < reach)]
        if len(r): hit[i] = 1 - .5 * r.min() / reach
    M = np.zeros((len(V), 3)); near = np.where(WJ.sum(1) < .02)[0]; M[near] = -blur(V, N, N * hit[:, None], .8, near, 1)
    return V + M * depth


class Chains:
    """the swinging bones: which source bones, on which body joint, where, and how they swing"""
    def __init__(self, conv, m, spec, t, log):
        self.conv, self.m = conv, m; names = conv.names; par = [b['parent'] for b in m.bones]
        self.list, self.of, self.split = [], {}, {}         # joints; source bone -> joint; source bone -> [(joint, share)]
        w = np.zeros(len(names)); used = np.unique(np.concatenate([x['tris'].ravel() for x in m.default_meshes(None) if len(x['tris'])]))
        for k in range(m.B.shape[1]): np.add.at(w, m.B[used, k], m.W[used, k])
        kids = {}
        for i, p in enumerate(par): kids.setdefault(p, []).append(i)
        def skin(i): return w[i] + sum(skin(c) for c in kids.get(i, []))
        low = {n.lower(): i for i, n in enumerate(names)}; roots = {}
        for r, s in spec.items():
            if r.lower() not in low: log('   ! jiggle: no bone %s' % r); continue
            roots[low[r.lower()]] = dict(KIND[s if isinstance(s, str) else s['kind']], **(s if isinstance(s, dict) else {'kind': s}))
        for r, s in roots.items():
            a = par[r]
            while a >= 0 and conv.cs_by_bone[a] not in t.W: a = par[a]
            host = s.get('host') or (conv.cs_by_bone[a] if a >= 0 else 'pelvis')
            if 'host' in s: host = g.VB2CS.get(s['host'], s['host'])
            elif host.startswith('spine') or a < 0 or par[r] < 0:      # a skirt or coat tail hung off the chest: the part of the spine at its own height
                z = conv.move(conv.T[r][None], conv.tr_by_bone[r], conv.girth)[0][2]
                host = max((j for j in ('pelvis', 'spine_0', 'spine_1', 'spine_2', 'spine_3') if j in t.W and t.J(j)[2] <= z + 1.5), key=lambda j: t.J(j)[2], default='pelvis')
            step = int(s.get('step', 1)); stop = re.compile(s.get('stop', r'$^'), re.I); todo = [(r, None, 0)]
            while todo:
                i, up, d = todo.pop(0)
                if skin(i) < s.get('min_skin', 6) or (i in roots and i != r) or stop.fullmatch(names[i]): continue
                if d % step and up is not None:                        # a joint left out (long braids): its skin halfway between its neighbours
                    self.split[i] = up; todo += [(c, up, d + 1) for c in kids.get(i, [])]; continue
                if up is not None and np.linalg.norm(m.bones[i]['world'][:, 3] - m.bones[self.list[up]['src']]['world'][:, 3]) < .3:      # two bones in one place are one joint
                    self.of[i] = up; todo += [(c, up, d) for c in kids.get(i, [])]; continue
                self.of[i] = len(self.list)
                self.list.append(dict(src=i, name='jig_' + clean(names[i]), up=up, host=host, cfg=s, root=r, depth=d // step, w=w[i],
                                      pos=conv.move(conv.T[i][None], conv.tr_by_bone[i], conv.girth)[0]))
                todo += [(c, self.of[i], d + 1) for c in kids.get(i, [])]
        n = len(self.list); self.kids = [[c for c in range(n) if self.list[c]['up'] == i] for i in range(n)]
        for i, up in list(self.split.items()):
            nxt = [c for c in self.kids[up]]; self.split[i] = [(up, 1.0)] if not nxt else [(up, .5), (nxt[0], .5)]
        def deep(i): return 1 + max([deep(c) for c in self.kids[i]], default=0)
        for i, J in enumerate(self.list): J['n'] = J['depth'] + deep(i)

    def mask(self): return np.array([i in self.of or i in self.split for i in range(len(self.conv.names))])

    def shares(self, B, W):
        """[(joint, weight)] of a vertex's swinging part"""
        out = {}
        for b, w in zip(B, W):
            if w <= 0: continue
            for j, f in ([(self.of[b], 1.0)] if b in self.of else self.split.get(b, [])): out[j] = out.get(j, 0) + w * f
        return out

    def settle(self, V, N, WJ, hip_z):
        """directions of the bones, then the rest pose let down by "hang" as far as it stays outside the body. WJ: (vertices, joints) weights. -> V, moved in place"""
        from scipy.spatial import cKDTree
        self.hip_z = hip_z; L = self.list
        if not L: return V
        body = WJ.sum(1) < .05; tree = cKDTree(V[body]); Vb, Nb = V[body], N[body]
        def out(P):                                         # signed distance to the body: negative inside
            d, i = tree.query(P); s = np.einsum('ij,ij->i', P - Vb[i], Nb[i]); return np.where(s < 0, -d, d)
        for i, J in enumerate(L):
            w = WJ[:, i]; q = w > .3; P = V[q]
            if J['cfg'].get('pivot') == 'body' and J['up'] is None and len(P): dd = tree.query(P)[0]; J['pos'] = P[dd <= np.percentile(dd, 8)].mean(0)      # it swings about the place where it is tied on
            c = np.average(P, axis=0, weights=w[q]) if q.sum() else None; k = self.kids[i]
            if k: d = np.average([L[x]['pos'] for x in k], axis=0, weights=[L[x]['w'] + 1 for x in k]) - J['pos']
            else: d = (c - J['pos']) if c is not None else np.zeros(3)
            if np.linalg.norm(d) < .4: d = (J['pos'] - L[J['up']]['pos']) if J['up'] is not None else np.array([0, 0, -1.])
            J['len'] = float(np.linalg.norm(d)); J['dir'] = d / max(J['len'], 1e-6)
            if not k and q.sum(): J['len'] = float(max(.5, np.percentile((P - J['pos']) @ J['dir'], 95)))
            J['rad'] = float(np.percentile(np.linalg.norm((P - J['pos']) - ((P - J['pos']) @ J['dir'])[:, None] * J['dir'], axis=1), 60)) if q.sum() > 5 else 1.
        A = [None] * len(L)                                 # rotation and new place of each joint
        for i, J in enumerate(L):
            c = J['cfg']; up = J['up']; Rp, pn = (np.eye(3), J['pos']) if up is None else (A[up][0], A[up][1] + A[up][0] @ (J['pos'] - L[up]['pos']))
            u = Rp @ J['dir']; full = np.arccos(np.clip(-u[2], -1, 1)); want = min(full * c.get('hang', 0), np.radians(c.get('hang_max', 60)))
            f = np.linspace(.25, 1, 5)[:, None] * J['len']; rest = out(J['pos'] + f * J['dir']); room = np.minimum(np.minimum(J['rad'] + .3, 2.5), np.maximum(rest, -1.))
            for share in (1., .85, .7, .55, .4, .28, .15, 0.):
                R = down_turn(u, want * share)
                if share == 0. or (out(pn + f * (R @ u)) >= room - .15).all(): break
            if c.get('fold'):                                # "fold": [degrees per joint] about the model's forward axis (Rakan's cape, held out to the side in the bind pose)
                fo = c['fold']; R = g.rot_axis(np.array([1., 0, 0]), np.radians(fo[min(J['depth'], len(fo) - 1)] if J['depth'] < len(fo) else 0.))
            if c.get('drop'):                                # "drop": [degrees per joint] let down whatever it touches (Yasuo's tail of hair: its root sits in the head)
                dr = c['drop']; R = down_turn(u, np.radians(dr[min(J['depth'], len(dr) - 1)]))
            J['let_down'] = round(float(np.degrees(np.arccos(np.clip((np.trace(R) - 1) / 2, -1, 1)))), 1); A[i] = (R @ Rp, pn)
        X = np.zeros_like(V); rest = 1 - WJ.sum(1); X += rest[:, None] * V
        for i, (J, (R, p)) in enumerate(zip(L, A)):
            q = WJ[:, i] > 0; X[q] += WJ[q, i][:, None] * ((V[q] - J['pos']) @ R.T + p)
            J['dir'] = R @ J['dir']; J['pos'] = p
        # a coat or feather cape that would drag on the floor: all its chains squeezed in height together (Locke's coat is longer than his legs once it hangs)
        self.short = {}; groups = {}
        for i, J in enumerate(L): groups.setdefault((J['host'], J['cfg']['kind']), []).append(i)
        for (h, kind), ix in groups.items():
            w = WJ[:, ix].sum(1); q = w > .3
            if not q.any(): continue
            low, top = X[q, 2].min(), max(L[i]['pos'][2] for i in ix); need = 6. if h != 'pelvis' else 4.
            if low >= need or top <= need + 5: continue
            k = (top - need) / (top - low); self.short[kind] = round(float(k), 3); f = lambda z: np.where(z < top, top + (z - top) * k, z)
            X[:, 2] += w * (f(X[:, 2]) - X[:, 2])
            for i in ix: L[i]['pos'] = L[i]['pos'].copy(); L[i]['pos'][2] = float(f(L[i]['pos'][2])); d = L[i]['dir'] * [1, 1, k]; L[i]['len'] *= np.linalg.norm(d); L[i]['dir'] = d / np.linalg.norm(d)
        self.moved = float(np.linalg.norm(X - V, axis=1).max()) if len(L) else 0.
        # frames: Z along the bone ($jigglebone), Y away from the body
        for J in L:
            mid = J['pos'] + J['dir'] * J['len'] * .5; _, ix = tree.query(mid, k=min(40, len(Vb))); o = Nb[ix].mean(0) if J['cfg'].get('out') is None else np.asarray(J['cfg']['out'], float)
            r = (mid - Vb[ix].mean(0)); o = o + .3 * r / max(np.linalg.norm(r), 1e-6)
            z = J['dir']; o = o - z * (o @ z)
            if np.linalg.norm(o) < .05: o = np.cross(z, [0, 1., 0])
            y = o / np.linalg.norm(o); J['R'] = np.stack([np.cross(y, z), y, z], 1)
        return self.against_gravity(X, WJ)

    def against_gravity(self, X, WJ):
        """Gravity (sag) would pull a flared skirt or a ponytail out of the pose they are meant to stand in. So the compiled rest pose is turned up against it by just as much:
        standing, spring and gravity then meet in the settled pose, and only a lean or a run moves the chain. The bind pose of the .mdl looks blown up; the game never shows it."""
        L = self.list; D = [J['R'].copy() for J in L]; P0 = [J['pos'].copy() for J in L]; Y = (1 - WJ.sum(1))[:, None] * X; down = np.array([0, 0, -1.])
        for i, J in enumerate(L):
            z = D[i][:, 2]; J['stand'] = (P0[i], z.copy()); c = float(z @ down); sn = np.sqrt(max(0., 1 - c * c)); sag = J['sag'] = min(J['cfg']['sag'], .55 / max(sn, 1e-3)) if J['cfg']['sag'] else 0.
            u = (sag * c + np.sqrt(1 - (sag * sn) ** 2)) * z - sag * down; u /= np.linalg.norm(u); J['lift'] = float(np.degrees(np.arccos(np.clip(u @ z, -1, 1)))); U = g.arc(z, u) @ D[i]
            if J['up'] is None: Bp = Q = np.eye(3); p = P0[i]
            else: k = J['up']; Q = L[k]['R'] @ D[k].T; p = L[k]['pos'] + Q @ (P0[i] - P0[k])
            J['up_in'] = float(np.degrees(np.arcsin(np.clip(u @ D[i][:, 1], -1, 1)))); J['R'], J['pos'] = Q @ U, p
            q = WJ[:, i] > 0; Y[q] += WJ[q, i][:, None] * ((X[q] - P0[i]) @ (J['R'] @ D[i].T).T + p)
        return Y

    def qc(self):
        out = []; hip = getattr(self, 'hip_z', 0.); chain = {}
        for J in self.list: J['low'] = J['stand'][0][2] + J['stand'][1][2] * J['len'] * .5 < hip and J['host'] != 'pelvis'; chain.setdefault(J['root'], []).append(J)
        below = {r: max(1, len({J['depth'] for J in js if J['low']})) for r, js in chain.items()}
        for J in self.list:
            c, n = J['cfg'], J['n']; first = J['up'] is None; run = np.radians(min(40., c['run'] / n)); lim = max(3., min(60., c['lim'] / n * (1. if n == 1 else .8 if first else 1.15)))
            K = c['k'] * c.get('stiff', 1.); sag = J['sag']; k = K / (1 + sag); d = 2 * c['z'] * np.sqrt(K); inw = min(40., max(c['inw'], c['fall'] / below[J['root']])) if J['low'] else c['inw']; inw += max(0., J['up_in']); lim = max(lim + J['lift'], inw)
            length = float(np.clip(d * RUN / (K * np.tan(run)), 10, 900)); tip = sag * k * length; f = lambda x: ('%.2f' % x)
            J['set'] = dict(sag=sag, length=length, tip_mass=tip, stiffness=k, damping=d, angle=lim, inward=inw)
            out += ['$jigglebone "%s"' % J['name'], '{', '\tis_flexible', '\t{', '\t\tlength ' + f(length), '\t\ttip_mass ' + f(tip), '\t\tyaw_stiffness ' + f(k), '\t\tyaw_damping ' + f(d),
                    '\t\tpitch_stiffness ' + f(k), '\t\tpitch_damping ' + f(d), '\t\tpitch_constraint %s %s' % (f(-inw), f(lim)), '\t\tpitch_friction 0', '\t\tpitch_bounce 0',
                    '\t\tangle_constraint ' + f(lim), '\t}', '}']
        return out

    def solids(self, X, WJ, room):
        """ragdoll solids for the long chains, `room` at most (Source's ragdoll takes 24): links from the root down, so that a dead body's braid or cape is a body of its own that
        lies on the floor; a $jigglebone alone falls through it. -> [(joint, corners in model space)]"""
        L = self.list; todo = []
        for i, J in enumerate(L):
            c = J['cfg']; ext = sum(L[x]['len'] for x in range(len(L)) if L[x]['root'] == J['root'])
            if c.get('solid', c['kind'] in ('braid', 'cape', 'cloth', 'pony', 'rope')) and ext >= 9: todo.append((J['depth'], -ext, i))
        out = {}
        for _, _, i in sorted(todo):
            J = L[i]; q = WJ[:, i] > .4
            if len(out) >= room or (J['up'] is not None and J['up'] not in out) or q.sum() < 4: continue
            P = (X[q] - J['pos']) @ J['R']; lo, hi = np.percentile(P, 6, 0), np.percentile(P, 94, 0); lo[2], hi[2] = max(lo[2], -.5), max(min(hi[2], J['len'] * 1.02), 1.5); mid = (lo + hi) / 2; half = np.maximum((hi - lo) / 2 * .9, .7)
            cn = np.array([[x, y, z] for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]) * half + mid; out[i] = cn @ J['R'].T + J['pos']
        return [(L[i], P) for i, P in out.items()]


# ---------------------------------------------------------------- Valve's helper bones (twist)
HELP = ('Ulna', 'Wrist', 'Bicep', 'Shoulder', 'Elbow')
STIFF = re.compile(r'(?i)pauldron|armou?r|gauntlet|shoulder_?pad|medal|_key$|^key$')     # plates on a limb: they ride one bone


def helpers(ref):
    """the citizen's procedural bones: {name: (parent, control parent, control, bind local position, [(tolerance, trigger quat, helper quat)])}"""
    import struct, srcanim as sa
    f = sa.open_anim(ref); d = f.d; out = {}
    for i, n in enumerate(f.names):
        if f.proc[i][0] != 2 or not n.endswith(HELP): continue
        o = f.proc[i][1]; ctl, nt, ti = struct.unpack_from('<iii', d, o)
        tr = [struct.unpack_from('<f4f3f4f', d, o + ti + 48 * k) for k in range(nt)]
        out[n] = (f.names[f.parent[i]], f.names[f.parent[ctl]], f.names[ctl], np.array(f.pos[i], float), [(np.degrees(1 / x[0]), x[1:5], x[8:12]) for x in tr])
    return out


def quat_deg(q):
    """quaternion x y z w -> roll, pitch, yaw in degrees (AngleQuaternion's order)"""
    import srcanim as sa
    return [np.degrees(x) for x in euler(sa.qmat(np.asarray(q, float)))]


def write_vrd(path, H, pos):
    s = lambda n: n.replace('ValveBiped.', ''); L = []
    for n, (par, cp, ctl, _, tr) in H.items():
        L += ['<helper> %s %s %s %s' % (s(n), s(par), s(cp), s(ctl)), '<basepos> %.4f %.4f %.4f' % tuple(pos[n])]
        L += ['<trigger> %.2f %s %s 0 0 0' % (tol, ' '.join('%.3f' % x for x in quat_deg(a)), ' '.join('%.3f' % x for x in quat_deg(b))) for tol, a, b in tr] + ['']
    open(path, 'w', newline='\n').write('\n'.join(L))


def lerp(t, xs, ys): return float(np.interp(t, xs, ys))


def split_limb(acc, x, J):
    """an arm's weight over Valve's twist bones, by place along the bone as on the citizens (Shoulder undoes the arm's twist at the joint, Bicep half of it; Ulna and Wrist
    follow half and all of the hand's roll, so a forearm turns like a screw instead of a wrung cloth)"""
    out = dict(acc)
    for s in 'LR':
        up, lo, ha = J('arm_upper_' + s), J('arm_lower_' + s), J('hand_' + s)
        w = out.get('arm_lower_' + s, 0.)
        if w > 0:
            u = ha - lo; t = float((x - lo) @ u / (u @ u)); F = lerp(t, [.12, .35, .55, .75, .92], [1, .72, .5, .22, .06]); W = lerp(t, [.5, .65, .75, .85, 1.], [0, .12, .36, .7, .88]); W = min(W, 1 - F)
            out['arm_lower_' + s] = w * F; out['ulna_' + s] = w * (1 - F - W); out['wrist_' + s] = w * W
        w = out.get('arm_upper_' + s, 0.)
        if w > 0:
            u = lo - up; t = float((x - up) @ u / (u @ u)); S = lerp(t, [-.25, -.05, .2, .45, .6], [0, .4, .4, .15, 0]); B = lerp(t, [.05, .3, .5, .65, .85], [0, .15, .4, .4, .0])
            out['arm_upper_' + s] = w * (1 - S - B); out['shoulder_' + s] = w * S; out['bicep_' + s] = w * B
        a, b = out.get('arm_upper_' + s, 0.), out.get('arm_lower_' + s, 0.)
        if a > .02 and b > .02: e = min(a, b) * .8; out['arm_upper_' + s] -= e / 2; out['arm_lower_' + s] -= e / 2; out['elbow_' + s] = e
    return {k: v for k, v in out.items() if v > 0}


# ---------------------------------------------------------------- one model
def material_info(root, slug, tex):
    b = tex.split('/')[-1]; d = os.path.join(root, 'materials', 'fbx', slug)
    vmt = os.path.join(d, b + '.vmt'); txt = open(vmt).read() if os.path.exists(vmt) else ''
    first = lambda *p: next((x for x in p if os.path.exists(x)), None)
    return {'name': b, 'color': first(os.path.join(d, b + '_c.png'), os.path.join(root, b + '_color.png')), 'normal': first(os.path.join(d, b + '_n.png'), os.path.join(root, b + '_normal.png')),
            'alphatest': '$alphatest' in txt}


def smd_skeleton(f, names, parents, local):
    f.write('version 1\nnodes\n')
    for i, (n, p) in enumerate(zip(names, parents)): f.write('%d "%s" %d\n' % (i, n, p))
    f.write('end\nskeleton\ntime 0\n')
    for i, (t, R) in enumerate(local):
        x, y, z = euler(R)
        f.write('%d %.6f %.6f %.6f %.6f %.6f %.6f\n' % (i, t[0], t[1], t[2], x, y, z))
    f.write('end\n')


def local_frames(names, parents, world):
    """world [(R, t)] in model space -> SMD local (t, R); root bones go into SMD space"""
    out = []
    for i, p in enumerate(parents):
        R, t = world[i]
        if p < 0: out.append((RZ @ t, RZ @ R))
        else:
            Rp, tp = world[p]; out.append((Rp.T @ (t - tp), Rp.T @ R))
    return out


HEAD_OVER = 3.5      # the head joint at most this far above the citizen's (standing): taller models are made smaller
GRIP = (0.8, 1.5)    # hands whose knuckles sit further than this from the citizen's in the hand's frame are brought down to its size (none .. all of it)


def pose_source(conv, m, it, t, ref, log):
    """the converter's 'ownall' pose, then: the size held by the head's height, big hands brought to the citizen's grip, the ankle joint at the citizen's height over the
    sole (the foot lock puts our ankle where the citizen's goes, so a high ankle sinks the shoe). -> own joints, notes"""
    note = {}
    conv.fixed_scale = it.get('scale'); conv.transforms('ownall')
    if not it.get('scale'):
        over = conv.tr['head1']['pcs'][2] - t.J('head_0')[2]; cap = it.get('head_over', HEAD_OVER)
        if over > cap:
            conv.fixed_scale = conv.girth * (t.J('head_0')[2] + cap) / conv.tr['head1']['pcs'][2]; note['smaller'] = round(conv.fixed_scale / conv.girth, 3); conv.transforms('ownall')
    note['hands'] = {}
    for s in 'LR':
        l = s.lower(); h = conv.tr.get(l + '_hand'); f = conv.tr.get(l + '_finger2') or conv.tr.get(l + '_finger1')
        if h is None or f is None: continue
        c = 'finger_middle_0_' if l + '_finger2' in conv.tr else 'finger_index_0_'; stock = np.linalg.norm(t.J(c + s) - t.J('hand_' + s)); own = np.linalg.norm(f['pcs'] - h['pcs'])
        ks = [n for n in range(1, 5) if '%s_finger%d' % (l, n) in conv.tr]
        off = max(np.linalg.norm((conv.tr['%s_finger%d' % (l, n)]['pcs'] - h['pcs']) - (t.J(g.VB2CS['%s_finger%d' % (l, n)]) - t.J('hand_' + s))) for n in ks)
        k = 1 + (np.clip(stock / own, .7, 1.) - 1) * np.clip((off - GRIP[0]) / (GRIP[1] - GRIP[0]), 0, 1); k = it.get('hand_scale', k)
        if abs(k - 1) < .01: continue
        hp = h['pcs'].copy(); note['hands'][s] = round(float(k), 3)
        for n, x in conv.tr.items():
            if n == l + '_hand' or n.startswith(l + '_finger'): x['pcs'] = hp + (x['pcs'] - hp) * k; x['along'] = x['along'] * k
    own = {}
    for n in conv.tr:
        cs = g.VB2CS.get(n)
        if cs and cs not in own: own[cs] = conv.tr[n]['pcs'].copy()
    if 'spine_1' not in own and 'spine_0' in own and 'spine_2' in own:    # Riot rigs: no Spine1, put it half way
        own['spine_1'] = (np.asarray(own['spine_0']) + np.asarray(own['spine_2'])) / 2
    return own, note


def pose_mesh(conv, used):
    m = conv.m; V0 = m.V[used] @ conv.G.T; V0[:, 2] -= conv.floor; W, B = m.W[used], m.B[used]; V = np.zeros_like(V0)
    for k in range(B.shape[1]):
        for bi in np.unique(B[:, k]):
            q = (B[:, k] == bi) & (W[:, k] > 0)
            if q.any(): V[q] += W[q, k:k + 1] * conv.move(V0[q], conv.tr_by_bone[bi], conv.girth)
    return V, W, B


def fix_ankles(own, V, footv, ref, it):
    """the foot joints moved along the shin to the citizen's height over the sole"""
    s_ = SrcModel(ref); nm = [g.short(b['name']) or '' for b in s_.bones]; dom = np.take_along_axis(s_.B, s_.W.argmax(1)[:, None], 1)[:, 0]; note = {}
    for s in 'LR':
        l = s.lower(); q = np.isin(dom, [nm.index(l + '_foot'), nm.index(l + '_toe0')]); want = s_.bones[nm.index(l + '_foot')]['world'][2, 3] - s_.V[q, 2].min() + it.get('ankle_up', 0.)
        A, K = own['ankle_' + s], own['leg_lower_' + s]; sole = V[footv[s], 2].min() if len(footv[s]) else 0.
        u = (A - K) / np.linalg.norm(A - K); move = (sole + want - A[2]) / u[2] if u[2] < -.3 else 0.; move = float(np.clip(move, -4, 7)) * it.get('ankle_fix', 1.)
        own['ankle_' + s] = A + u * move; note[s] = round(move, 2)
        b = own.get('ball_' + s)
        if b is not None and b[2] > own['ankle_' + s][2] - .5: b[2] = own['ankle_' + s][2] - .5
    return note


def anim_pose(sex, ref_root):
    """the skeleton Valve's own animations are written against (m_anm / f_anm): bone -> (position, rotation) in its parent"""
    import srcanim as sa
    f = sa.open_anim(os.path.join(ref_root, 'models', 'f_anm.mdl' if sex == 'female' else 'm_anm.mdl')); return {n: (np.array(f.pos[i], float), sa.qmat(f.quat[i]), f.names[f.parent[i]] if f.parent[i] >= 0 else None) for i, n in enumerate(f.names)}


def weld(P, N, UV, keys):
    """corners -> vertices"""
    k = np.hstack([np.round(P / .002), np.round(N * 60), np.round(UV * 8192), keys[:, None]]).astype(np.int64)
    _, first, inv = np.unique(k, axis=0, return_index=True, return_inverse=True); return first, inv.ravel()


def convert(it, cfg, out, log=print):
    from gmodview import smooth_normals
    slug, sex = it['slug'], it.get('sex', 'male')
    ref = cfg['ref_' + sex]
    t = VBTemplate(ref)
    m, root = load_source(it, cfg)
    conv = g.Converter(m, t, log)
    own, note = pose_source(conv, m, it, t, ref, log)
    meshes = [x for x in m.default_meshes(None) if len(x['tris'])]
    used = np.unique(np.concatenate([x['tris'].ravel() for x in meshes])); remap = -np.ones(len(m.V), int); remap[used] = np.arange(len(used))
    V, W, B = pose_mesh(conv, used); sc = conv.girth
    dom_src = np.take_along_axis(B, W.argmax(1)[:, None], 1)[:, 0]; cs_src = np.array(conv.cs_by_bone, dtype=object)
    own_arm = (W * np.array([str(c).startswith(('arm_', 'hand_', 'finger_')) for c in cs_src])[B]).sum(1); dom_name = [conv.names[b] for b in dom_src]; V = reshape(V, None, own_arm, dom_name, it, t, W, B, conv.names)
    foot = {s: np.where(np.isin(cs_src[dom_src], ['ankle_' + s, 'ball_' + s]))[0] for s in 'LR'}
    note['ankle_moved'] = fix_ankles(own, V, foot, ref, it)
    ot = g.own_template(t, own); conv.t = ot
    T = np.vstack([remap[x['tris']] for x in meshes])
    fn = smooth_normals(V, T); Nv = np.zeros_like(V); np.add.at(Nv, T.ravel(), fn.reshape(-1, 3)); Nv /= np.maximum(np.linalg.norm(Nv, axis=1, keepdims=True), 1e-9)
    ch = Chains(conv, m, it.get('jiggle', {}), ot, log); swing = ch.mask(); WJ = np.zeros((len(V), len(ch.list)))
    stiff = np.array([bool(STIFF.search(n)) or n in it.get('rigid', []) for n in conv.names]); props = re.compile(it.get('props', r'$^'), re.I); known = np.array([bool(g.short(n)) for n in conv.names])
    # weights: the swinging part on its own bones, the rest as on the citizen (at most 3 in all)
    weights = []
    for i in range(len(V)):
        ws = ch.shares(B[i], W[i]) if len(ch.list) else {}
        for j, x in ws.items(): WJ[i, j] = x
        acc = {}
        for b, w in zip(B[i], W[i]):
            if w > 0 and not swing[b]: acc[cs_src[b]] = acc.get(cs_src[b], 0) + w
        if acc and not stiff[dom_src[i]]:
            conv.wrist_blend(acc, V[i]); conv.soften_joint(acc, V[i]); conv.spine_spread(acc, V[i]); conv.back_off_clavicle(acc, V[i])
            if it.get('helpers', True): acc = split_limb(acc, V[i], ot.J)
        acc = {('b', k): x for k, x in acc.items()}; acc.update({('j', k): x for k, x in ws.items()})
        q = sorted(acc.items(), key=lambda x: -x[1])[:3]; q = [x for x in q if x[1] > .02 * q[0][1]] or q[:1]; tot = sum(x for _, x in q); weights.append([(k, x / tot) for k, x in q])
    weights = adjust(weights, V, Nv, T, it, ot, ch, dom_name, note); WJ[:] = 0
    for i, w in enumerate(weights):
        for (a, k), x in w:
            if a == 'j': WJ[i, k] = x
    if ch.list and it.get('tuck', .45): V = tuck(V, Nv, T, WJ, ch, it.get('tuck', .45))
    Vbind = V; V = ch.settle(V, Nv, WJ, ot.J('pelvis')[2]) if ch.list else V
    if ch.list and ch.short: note['off_the_floor'] = ch.short
    # skeleton: stock orientations at the model's own joints, Valve's twist bones, then the swinging bones
    Tb = t.Tf.T                                       # back into the stock model's own frame
    order = list(t.order); bones = [(t.vb[c], t.parent[c], (Tb @ ot.W[c][0], Tb @ ot.W[c][1])) for c in order]; key = {c: i for i, c in enumerate(order)}; bidx = {n: i for i, (n, _, _) in enumerate(bones)}
    parents = [key[p] if p is not None else -1 for _, p, _ in bones]; names = [b[0] for b in bones]; world = [b[2] for b in bones]
    H = helpers(ref) if it.get('helpers', True) else {}; hpos = {}; stockW = {t.vb[c]: t.W0[c] for c in order}
    child = {'Forearm': 'Hand', 'UpperArm': 'Forearm'}
    for n in list(H):
        par = H[n][0]; kid = par.replace(*next((k, v) for k, v in child.items() if par.endswith(k))) if par.endswith(tuple(child)) else None
        if kid is None or par not in bidx or kid not in bidx: del H[n]; continue
        L = lambda w: np.linalg.norm(w[kid][1] - w[par][1]); mine = {x: world[bidx[x]] for x in (par, kid)}; hpos[n] = np.array([H[n][3][0] * L(mine) / L(stockW), 0, 0])
        c = {'Ulna': 'ulna_', 'Wrist': 'wrist_', 'Bicep': 'bicep_', 'Shoulder': 'shoulder_', 'Elbow': 'elbow_'}[n.split('_')[-1]] + n.split('_')[-2]
        R, p = world[bidx[par]]; key[c] = len(names); names.append(n); parents.append(bidx[par]); world.append((R, p + R @ hpos[n]))
    nbody = len(names)
    for J in ch.list:
        J['index'] = len(names); names.append(J['name']); parents.append(ch.list[J['up']]['index'] if J['up'] is not None else key[J['host']]); world.append((Tb @ J['R'], Tb @ J['pos']))
    if len(names) > 127: raise ValueError('%d bones: Source takes 128' % len(names))
    if len(set(names)) != len(names): raise ValueError('two bones with one name')
    # animations. The delta "proportions - reference" must only move joints: reference = the skeleton m_anm / f_anm are written against, proportions = the same turns at our places
    local = local_frames(names, parents, world); ap = anim_pose(sex, ref.replace('\\', '/').split('/models/')[0])
    refl, prop = [], []
    for i, n in enumerate(names):
        pt, pR = local[i]; a = ap.get(n) if i < len(order) else None
        if a is not None and a[2] != (names[parents[i]] if parents[i] >= 0 else None): log('   ! %s hangs off %s in the animations' % (n, a[2])); a = None
        refl.append((a[0], a[1]) if a else (local_frames(*zip(*[(names[i], -1, t.W0[order[i]])]))[0] if (i < len(order) and parents[i] < 0) else
                                            ((t.W0[t.parent[order[i]]][0].T @ (t.W0[order[i]][1] - t.W0[t.parent[order[i]]][1]), t.W0[t.parent[order[i]]][0].T @ t.W0[order[i]][0]) if i < len(order) else (pt, pR))))
        prop.append((pt, refl[-1][1]))
    if it.get('pelvis'): prop[0] = (prop[0][0] + np.array([0, 0, float(it['pelvis'])]), prop[0][1])      # hips up (+) or down in every animation, the foot locks keep the soles: for legs whose standing pose misses the floor
    note['turn_error'] = round(max(float(np.degrees(np.arccos(np.clip((np.trace(refl[i][1].T @ local[i][1]) - 1) / 2, -1, 1)))) for i in range(len(order)) if 'Finger' not in names[i]), 2)
    src = os.path.join(out, 'src', slug); os.makedirs(os.path.join(src, 'anims'), exist_ok=True)
    for fn, l in (('anims/reference.smd', refl), ('anims/proportions.smd', prop), ('anims/bind.smd', local)):
        with open(os.path.join(src, fn), 'w', newline='\n') as f: smd_skeleton(f, names, parents, l)
    if H: write_vrd(os.path.join(src, 'helpers.vrd'), H, hpos)
    # mesh: smooth normals over the posed skin, corners welded back into vertices
    links = [tuple(sorted(((key[k] if a == 'b' else ch.list[k]['index']), round(x, 3)) for (a, k), x in w)) for w in weights]; ids = {}; lk = np.array([ids.setdefault(x, len(ids)) for x in links])
    N = smooth_normals(V, T, it.get('crease', 80.0)).reshape(-1, 3); f_ = T.ravel(); UV = m.UV[used]
    first, inv = weld(V[f_], N, UV[f_], lk[f_]); Tw = inv.reshape(-1, 3); mat_of = np.concatenate([np.full(len(x['tris']), x['material']) for x in meshes])
    Vs, Ns = V[f_][first] @ Tb.T @ RZ.T, N[first] @ Tb.T @ RZ.T; UVw = UV[f_][first]; lw = [links[i] for i in f_[first]]
    keep = (Tw[:, 0] != Tw[:, 1]) & (Tw[:, 1] != Tw[:, 2]) & (Tw[:, 0] != Tw[:, 2]); Tw, mat_of = Tw[keep], mat_of[keep]
    a, b, c_ = Vs[Tw[:, 0]], Vs[Tw[:, 1]], Vs[Tw[:, 2]]; back = (np.cross(b - a, c_ - a) * Ns[Tw].sum(1)).sum(1) < 0; Tw[back] = Tw[back][:, [0, 2, 1]]; flipped = int(back.sum())
    mats = {}
    for k in np.unique(mat_of): mats.setdefault(m.textures[m.skins[0][k]], []).append(Tw[mat_of == k])
    infos = {}
    # Source allows 65536 vertices per model: a bigger mesh is split by material into several body parts (all always on)
    parts, cur, n = [], [], 0
    for tex, tl in sorted(mats.items(), key=lambda kv: -len(np.unique(np.vstack(kv[1])))):
        k = len(np.unique(np.vstack(tl)))
        if cur and n + k > MAX_VERTS: parts.append(cur); cur, n = [], 0
        cur.append(tex); n += k
    if cur: parts.append(cur)
    smds = ['body.smd'] + ['body%d.smd' % (i + 1) for i in range(1, len(parts))]
    for f_o in glob.glob(os.path.join(src, 'body*.smd')): os.remove(f_o)
    line = ['%d %.5f %.5f %.5f %.5f %.5f %.5f %.5f %.5f %d %s\n' % (max(l, key=lambda x: x[1])[0], *Vs[i], *Ns[i], UVw[i, 0], 1 - UVw[i, 1], len(l), ' '.join('%d %.4f' % x for x in l)) for i, l in enumerate(lw)]
    for smd, part in zip(smds, parts):
        with open(os.path.join(src, smd), 'w', newline='\n') as f:
            smd_skeleton(f, names, parents, local); f.write('triangles\n')
            for tex in part:
                info = infos[tex] = material_info(root, slug, tex)
                for tri in np.vstack(mats[tex]): f.write(info['name'] + '\n' + line[tri[0]] + line[tri[1]] + line[tri[2]])
            f.write('end\n')
    # hit boxes and ragdoll: the body's own skin only (no launcher, cape or braid)
    LOOSE = re.compile(r'(?i)hair|braid|bun$|crown|goggle|glasses|hat$|ear\d|collar|bag|orb|gourd|bottle|pocket|holster|belt|skirt|dress|cloth|cape|wing')
    solid = np.array([(known[i] or (cs_src[i] == 'head_0' and not LOOSE.search(n))) and not swing[i] and not props.search(n) for i, n in enumerate(conv.names)])
    bodyv = solid[dom_src] & (WJ.sum(1) < .3)
    dom = np.array([g.short(t.vb[c]) or '' if c in t.vb else '' for c in cs_src[dom_src]], dtype=object)
    dom = np.where(bodyv, dom, '')
    def bone_box(c, verts, shrink=0.0, pct=(1, 99)):
        R, p = ot.W[c]
        L = (Vbind[verts] - p) @ R            # bone-local coordinates
        lo, hi = np.percentile(L, pct[0], 0), np.percentile(L, pct[1], 0)
        mid, half = (lo + hi) / 2, (hi - lo) / 2 * (1 - shrink)
        return mid - half, mid + half
    hb = []
    for c in order:
        s = g.short(t.vb[c])
        if s not in HITGROUP: continue
        sel = np.where(dom == s)[0]
        if len(sel) < 12: continue
        lo, hi = bone_box(c, sel)
        hb.append('$hbox %d "%s" %s %s' % (HITGROUP[s], t.vb[c], ' '.join('%.2f' % x for x in lo), ' '.join('%.2f' % x for x in hi)))
    # ragdoll: one box per solid (in SMD space, rigid to its bone)
    limits, limits_pairs = ragdoll_limits(os.path.splitext(ref)[0] + '.phy')
    solids = []
    with open(os.path.join(src, 'phys.smd'), 'w', newline='\n') as f:
        smd_skeleton(f, names, parents, local)
        f.write('triangles\n')
        for s, carry in RAGDOLL.items():
            c = g.VB2CS[s]
            if c not in ot.W: continue
            sel = np.where(np.array([any(d == k or (k.endswith('_finger') and d.startswith(k)) for k in carry) for d in dom]))[0] if carry else []
            if len(sel) < 12:
                if carry: log('   ragdoll: %s has no mesh, left out' % s)
                continue
            lo, hi = bone_box(c, sel, shrink=0.12, pct=(3, 97))
            R, p = ot.W[c]
            corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
            P = (corners @ R.T + p) @ Tb.T @ RZ.T
            bi = key[c]
            for q in FACES:
                f.write('phy\n')
                for k in q: f.write('%d %.4f %.4f %.4f 0 0 1 0 0 1 %d 1\n' % (bi, P[k][0], P[k][1], P[k][2], bi))
            solids.append(t.vb[c])
        loose = ch.solids(V, WJ, MAX_SOLIDS - len(solids)) if ch.list and it.get('ragdoll_chains', True) else []
        for J, P in loose:
            P = P @ Tb.T @ RZ.T
            for q in FACES:
                f.write('phy\n')
                for k in q: f.write('%d %.4f %.4f %.4f 0 0 1 0 0 1 %d 1\n' % (J['index'], P[k][0], P[k][1], P[k][2], J['index']))
        f.write('end\n')
    # QC
    mdlname = it['mdl']
    anm = 'f_anm.mdl' if sex == 'female' else 'm_anm.mdl'
    cd = it.get('cdmaterials', 'models/gmport/%s/' % slug)
    q = ['// %s: %s, made by create/playermodels/togmod.py from %s (private testing: %s)' % (slug, it['name'], os.path.basename(it['source']), it.get('note', '')),
         '$modelname "%s"' % mdlname.replace('models/', '', 1)] + ['$model "%s" "%s"' % (x[:-4], x) for x in smds] + [ '$cdmaterials "%s"' % cd,
         '$surfaceprop "flesh"', '$contents "solid"', '$illumposition 0 0 36', '$cbox 0 0 0 0 0 0',
         '$includemodel "%s"' % anm, '']
    for n in names[:nbody]:
        if n.startswith('ValveBiped.Bip01_'): q.append('$bonemerge "%s"' % n)      # not the swinging bones: a hat or hands merged by name must not find them
    q.append('')
    if H: q += ['$proceduralbones "helpers.vrd"', '']
    q += ch.qc() + ['']
    for nm, bone, M in t.attachments:
        bc = next(c for c in order if t.vb[c] == bone) if bone in t.vb.values() else None
        if bc is None: continue
        off = M[:, 3] * sc if bone.endswith(('Head1', 'Spine2', 'Spine4')) else M[:, 3]   # eyes, mouth, chest: sized with the body
        x, y, z = euler(M[:, :3])
        q.append('$attachment "%s" "%s" %.3f %.3f %.3f rotate %.2f %.2f %.2f' % (nm, bone, off[0], off[1], off[2],
                                                                               np.degrees(y), np.degrees(z), np.degrees(x)))
    q += ['', '$ikchain "rhand" "ValveBiped.Bip01_R_Hand" knee 0.707 0.707 0', '$ikchain "lhand" "ValveBiped.Bip01_L_Hand" knee 0.707 0.707 0',
          '$ikchain "rfoot" "ValveBiped.Bip01_R_Foot" knee 0.707 -0.707 0', '$ikchain "lfoot" "ValveBiped.Bip01_L_Foot" knee 0.707 -0.707 0',
          '$ikautoplaylock "rfoot" 1.0 0.1', '$ikautoplaylock "lfoot" 1.0 0.1', '',
          '$hboxset "default"'] + hb + ['',
          '$sequence "reference" "anims/reference.smd" fps 1',
          '$animation "a_proportions" "anims/proportions.smd" subtract "reference" 0',
          '$sequence "proportions" "a_proportions" predelta autoplay',
          '$sequence "ragdoll" "anims/bind.smd" activity "ACT_DIERAGDOLL" 1 fps 30', '',
          '$collisionjoints "phys.smd" {', '\t$mass 90', '\t$inertia 10', '\t$damping 0.01', '\t$rotdamping 1.5',
          '\t$rootbone "ValveBiped.Bip01_Pelvis"']
    for child_, (par, lim) in limits.items():
        if child_ not in solids: continue
        for a in 'xyz': q.append('\t$jointconstrain "%s" %s limit %.0f %.0f 0' % (child_, a, lim[a][0], lim[a][1]))
    for J, _ in loose:                                     # hair, capes, coat tails: they bend, hardly twist, weigh next to nothing
        q += ['\t$jointmassbias "%s" 0.4' % J['name'], '\t$jointrotdamping "%s" 4' % J['name']] + ['\t$jointconstrain "%s" %s limit %d %d 0.3' % (J['name'], a, -x, x) for a, x in (('x', 40), ('y', 30), ('z', 10))]
    q += ['\t$jointcollide "%s" "%s"' % (a, b) for a, b in limits_pairs if a in solids and b in solids]      # only these pairs touch each other, as on the citizen: a braid in the back would push the body about
    q.append('}')
    open(os.path.join(src, slug + '.qc'), 'w', newline='\n').write('\n'.join(q) + '\n')
    lum = write_materials(it, infos, mats, UVw, Vs, src, os.path.join(out, 'addons', slug), cd)
    add = os.path.join(out, 'addons', slug)
    # lua + addon.json
    ld = os.path.join(add, 'lua', 'autorun'); os.makedirs(ld, exist_ok=True)
    hands = 'models/weapons/c_arms_chell.mdl' if sex == 'female' else 'models/weapons/c_arms_citizen.mdl'
    own_hands = 'models/weapons/c_arms_%s.mdl' % slug                # made by gmodhands.py
    if os.path.exists(os.path.join(add, own_hands)): hands = own_hands
    open(os.path.join(ld, slug + '_pm.lua'), 'w', newline='\n').write(
        '-- %s (%s): made by togmod.py for private testing\n' % (it['name'], it.get('franchise', '')) +
        'player_manager.AddValidModel("%s", "%s")\n' % (it['name'], mdlname) +
        'player_manager.AddValidHands("%s", "%s", 0, "00000000")\n' % (it['name'], hands) +
        'list.Set("PlayerOptionsModel", "%s", "%s")\n' % (it['name'], mdlname))
    json.dump({'title': it['name'], 'type': 'model', 'tags': ['fun', 'cartoon'], 'ignore': ['*.psd', '*.png', '*.txt']},
              open(os.path.join(add, 'addon.json'), 'w'), indent='\t')
    groups = {}
    for J in ch.list: groups.setdefault(J['root'], []).append(J)
    rep = {'slug': slug, 'name': it['name'], 'mdl': mdlname, 'sex': sex, 'scale': round(sc, 3), 'vertices': int(len(Vs)),
           'triangles': int(len(Tw)), 'materials': [i['name'] for i in infos.values()], 'bones': len(names), 'jiggle_bones': len(ch.list),
           'jiggle': {conv.names[r]: '%s x%d on %s, let down %s' % (js[0]['cfg']['kind'], len(js), js[0]['host'], '/'.join('%g' % j['let_down'] for j in js)) for r, js in groups.items()},
           'hitboxes': len(hb), 'body_parts': len(smds), 'ragdoll_solids': len(solids) + len(loose), 'ragdoll_chain_solids': [J['name'] for J, _ in loose], 'winding_flipped': flipped, 'notes': note, 'texture_light': lum,
           'height': round(float(V[:, 2].max()), 1), 'bones_following_parent': [n for n in conv.unknown if n not in {conv.names[i] for i in list(ch.of) + list(ch.split)}]}
    return rep, (V, UV, {k: v for k, v in mats.items()}, infos, weights, ot, order, t, Vs @ RZ @ Tb, UVw)


# ---------------------------------------------------------------- materials
def write_materials(it, infos, mats, UV, V, src, add, cd):
    """VMT + PNG (VTF by VTFCmd). Riot paints light and shadow into the texture and shows it nearly unlit; lit again in GMod it goes dark, so a dark sheet is lifted by a curve
    on its lightness (hue kept, black and white stay). Half-lambert and a soft highlight; both sides drawn (single-sheet capes, skirts, hair)."""
    from PIL import Image
    md = os.path.join(add, 'materials', cd); os.makedirs(md, exist_ok=True); sm = os.path.join(src, 'materials'); os.makedirs(sm, exist_ok=True)
    seen, L, A = {}, [], []
    for tex, info in infos.items():
        if not info['color']: continue
        im = np.asarray(Image.open(info['color']).convert('RGBA')).astype(np.float32) / 255; seen[tex] = im; T = np.vstack(mats[tex]); h, w = im.shape[:2]
        a = np.linalg.norm(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]), axis=1); uv = UV[T].mean(1)
        c = im[(uv[:, 1] * h).astype(int) % h, (uv[:, 0] * w).astype(int) % w, :3] @ [.299, .587, .114]; L.append(c); A.append(a)
    light = float(np.average(np.concatenate(L), weights=np.concatenate(A))) if L else .3; goal = light + .75 * max(0., it.get('light', .30) - light)
    lo, hi = .55, 1.                                      # the curve's power that brings the visible skin to the goal
    for _ in range(20):
        g_ = (lo + hi) / 2; x = float(np.average(np.concatenate(L) ** g_, weights=np.concatenate(A))) if L else goal
        if x > goal: lo = g_
        else: hi = g_
    p = max(.68, (lo + hi) / 2) if goal > light + .005 else 1.
    if it.get('look', True) and not any(i['normal'] for i in infos.values()):       # a flat normal map: $phong needs one; its alpha is the highlight's strength
        Image.fromarray(np.full((8, 8, 4), (128, 128, 255, 90), np.uint8)).save(os.path.join(sm, 'flat_n.png'))
    for tex, info in infos.items():
        n = info['name']; bump = n + '_n' if info['normal'] else 'flat_n'; q = ['"VertexLitGeneric"', '{', '\t"$basetexture" "%s%s"' % (cd, n)]
        if info['normal'] or it.get('look', True): q.append('\t"$bumpmap" "%s%s"' % (cd, bump))
        if info['alphatest']: q += ['\t"$alphatest" "1"', '\t"$alphatestreference" "0.5"']
        q += ['\t"$nocull" "1"', '\t"$halflambert" "1"']
        if it.get('look', True) and not info['normal']:
            q += ['\t"$phong" "1"', '\t"$phongboost" "0.6"', '\t"$phongexponent" "9"', '\t"$phongfresnelranges" "[0.15 0.3 0.5]"']      # no $rimlight: with $nocull a face seen from behind counts as all rim and goes white (Yasuo's trousers, 31 Dec 2026)
        open(os.path.join(md, n + '.vmt'), 'w', newline='\n').write('\n'.join(q + ['}']) + '\n')
        if info['normal']: shutil.copy(info['normal'], os.path.join(sm, n + '_n.png'))
        if tex not in seen: continue
        im = seen[tex]
        if p < 1.:
            l = np.maximum(im[..., :3] @ [.299, .587, .114], 1e-4)[..., None]; f = l ** p / l; f = np.minimum(f, 2.2); im = np.concatenate([np.clip(.8 * im[..., :3] * f + .2 * im[..., :3] ** p, 0, 1), im[..., 3:]], 2).astype(np.float32)
        o = Image.fromarray((im * 255 + .5).astype(np.uint8), 'RGBA')
        if not info['alphatest']: o.putalpha(255)
        if max(o.size) <= 1024 and o.size[0] * o.size[1] <= 1024 * 512: o = o.resize((o.size[0] * 2, o.size[1] * 2), Image.LANCZOS)      # small sheets: twice the size, so DXT blocks don't show
        o.save(os.path.join(sm, n + '.png'))
    for f in glob.glob(os.path.join(sm, '*.png')):         # left over from an older run
        if os.path.basename(f)[:-4] not in {i['name'] for i in infos.values()} | {i['name'] + '_n' for i in infos.values()} | {'flat_n'}: os.remove(f)
    return {'mean': round(light, 3), 'power': round(p, 2)}


# ---------------------------------------------------------------- textures and compile
def vtfcmd(cfg):
    for c in (cfg.get('vtfcmd'), r'C:\VTF\VTFEdit\VTFCmd.exe'):
        if c and os.path.exists(c): return c


def make_vtfs(cfg, out, slug, log=print):
    exe = vtfcmd(cfg)
    if not exe: log('   (no VTFCmd: textures left as PNG in src/%s/materials)' % slug); return
    src = os.path.join(out, 'src', slug, 'materials')
    vmts = glob.glob(os.path.join(out, 'addons', slug, 'materials', '**', '*.vmt'), recursive=True)
    if not vmts: return
    dst = os.path.dirname(vmts[0])
    for png in glob.glob(os.path.join(src, '*.png')):
        name = os.path.splitext(os.path.basename(png))[0]
        alpha = not name.endswith('_n') and any('"$alphatest"' in open(v).read() for v in vmts if os.path.basename(v)[:-4] == name)
        if name == 'flat_n': alpha = True          # its alpha is the highlight's strength
        fmt = 'DXT5' if alpha else 'DXT1'          # (the PNGs all carry alpha, so -alphaformat decides: DXT1 unless alpha-tested)
        cap = '1024' if name.endswith('_n') else '2048'   # normal maps at 1024: May's 17 textures were 95 MB at 2048 DXT5
        r = subprocess.run([exe, '-file', png, '-output', dst, '-format', fmt, '-alphaformat', fmt, '-resize', '-rclampwidth', cap,
                            '-rclampheight', cap] + (['-flag', 'NORMAL'] if name.endswith('_n') else []), capture_output=True, text=True)
        if r.returncode or not os.path.exists(os.path.join(dst, name + '.vtf')): log('   ! VTFCmd failed on %s: %s' % (png, (r.stdout + r.stderr)[-300:]))


def find_studiomdl(cfg):
    c = [cfg.get('studiomdl')] + [os.path.join(lib, 'steamapps', 'common', 'GarrysMod', 'bin', x, 'studiomdl.exe') for lib in
                                   (r'C:\Program Files (x86)\Steam', r'D:\SteamLibrary', r'E:\SteamLibrary') for x in ('win64', '.')]
    return next((x for x in c if x and os.path.exists(x)), None)


def compile_model(cfg, out, slug, log=print):
    exe = find_studiomdl(cfg)
    if not exe: return 'no studiomdl (install Garry\'s Mod or set "studiomdl")'
    gm = os.path.dirname(os.path.dirname(exe)) if os.path.basename(os.path.dirname(exe)) == 'bin' else os.path.dirname(os.path.dirname(os.path.dirname(exe)))
    game = os.path.join(gm, 'garrysmod')
    src = os.path.join(out, 'src', slug)
    r = subprocess.run([exe, '-game', game, '-nop4', '-verbose', os.path.join(src, slug + '.qc')], capture_output=True, text=True,
                       encoding='latin-1', cwd=src)
    open(os.path.join(src, 'compile.log'), 'w').write(r.stdout + r.stderr)
    # studiomdl writes into <game>/models/...: move the set into the addon
    it_mdl = re.search(r'\$modelname "([^"]+)"', open(os.path.join(src, slug + '.qc')).read()).group(1)
    base = os.path.join(game, 'models', os.path.splitext(it_mdl)[0])
    files = [base + e for e in ('.mdl', '.vvd', '.phy', '.dx90.vtx', '.dx80.vtx', '.sw.vtx', '.vtx') if os.path.exists(base + e)]
    if not any(f.endswith('.mdl') for f in files):
        err = [l for l in (r.stdout + r.stderr).splitlines() if 'ERROR' in l.upper()]
        return 'FAILED: ' + ('; '.join(err[-3:]) or 'see compile.log')
    dst = os.path.join(out, 'addons', slug, 'models', os.path.dirname(it_mdl)); os.makedirs(dst, exist_ok=True)
    for f in files: shutil.move(f, os.path.join(dst, os.path.basename(f)))
    warn = sum(1 for l in r.stdout.splitlines() if l.startswith('WARNING'))
    return 'OK' + (' (%d warnings)' % warn if warn else '')


def preview(out, slug, data):
    from preview import render
    import poses
    _, _, mats, infos, weights, ot, order, t, V, UV = data
    from PIL import Image
    groups = []
    for tex, tl in mats.items():
        c = infos[tex]['color']
        groups.append((np.vstack(tl), np.asarray(Image.open(c).convert('RGB')) if c else None))
    pv = os.path.join(out, 'preview'); os.makedirs(pv, exist_ok=True)
    marks = np.array([ot.J(c) for c in order if 'finger' not in c])
    render(V, UV, groups, os.path.join(pv, slug + '_bind.png'), views=('front', 'side', 'back'), H=700, marks=marks,
           label='%s  on the ValveBiped skeleton (dots = its own joints, stock orientations)' % slug)
    render(V, UV, groups, os.path.join(pv, slug + '_front.png'), views=('three',), H=1024)     # clean picture for the Workshop


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('json'); ap.add_argument('--only'); ap.add_argument('--compile', action='store_true')
    ap.add_argument('--studiomdl'); ap.add_argument('--no-preview', action='store_true')
    a = ap.parse_args()
    cfg = json.load(open(a.json, encoding='utf-8'))
    if a.studiomdl: cfg['studiomdl'] = a.studiomdl
    out = cfg['out']; os.makedirs(out, exist_ok=True)
    reps = []
    for it in cfg['models']:
        if a.only and it['slug'] not in a.only.split(','): continue
        print('==', it['slug'], it['name'], flush=True)
        try:
            rep, data = convert(it, cfg, out)
            make_vtfs(cfg, out, it['slug'])
            if not a.no_preview:
                try: preview(out, it['slug'], data)
                except Exception as e: print('   preview failed:', e)
            rep['compile'] = compile_model(cfg, out, it['slug']) if a.compile else 'not compiled'
        except Exception as e:
            import traceback; traceback.print_exc()
            rep = {'slug': it['slug'], 'name': it['name'], 'compile': 'ERROR %s' % e}
        print('  ', json.dumps(rep), flush=True)
        reps.append(rep)
        os.makedirs(os.path.join(out, 'reports'), exist_ok=True)
        json.dump(rep, open(os.path.join(out, 'reports', it['slug'] + '.json'), 'w'), indent=1)
    print('\n%d models: %s' % (len(reps), ', '.join('%s %s' % (r['slug'], r.get('compile')) for r in reps)))


if __name__ == '__main__':
    main()
