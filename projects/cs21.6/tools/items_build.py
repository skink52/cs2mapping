"""CS2 models for the Elites, the HE / flash / smoke grenades and the C4 from Counter-Strike: Source, and the default knives from 1.6.

weapons16_build.py fits one gun to a stock weapon_offset skeleton; these items have other skeletons (the Elites: two guns on weapon_r /
weapon_l, 20 u apart in the bind pose; grenades: handle / pin / ring; C4: buttons; knives: weapon_offset only), so each item here is
fitted group by group to the stock model's own bind-pose mesh:

  source     CS:S first-person models (v_*.mdl from the CS:S dedicated server's cstrike_pak, hands left out: the most detailed mesh)
             or a 1.6 GLB from tools/weapons16.py (the knife). Each group (the Elites: right gun, left gun) is first put in its main
             bone's own frame, so the gun's axes are the bone's.
  fit        24 axis-aligned turns x scales 0.8-1.25 x the stock extent ratio; position by FFT overlap of three views (side, top,
             front); scored by the mean silhouette IoU of the three views minus the distance between named parts (CS:S slide_right
             and the stock slide_r, pull_ring and ring, ...), so a round grenade still turns its pin to the stock pin.
  bones      by CS:S bone name where the item names it (MAP), else the bone of the nearest stock vertex, then one bone per connected
             piece (its majority), so the stock animations move the same parts: grenade pins and levers fly off, Elite slides and
             mags move, the C4 keeps the stock planting animation.
  files      the stock vmdl (Source 2 Viewer decompile) with its body meshes replaced; its animations, hull and other meshes copied
             next to ours (the decompiled DMX are not in the game); the Elites also get their own drop mag (magazine_model). The C4's
             CS2 screen mesh is left out (the CS:S C4 has its own display in its texture). One csgo_complex vmat per source texture
             (colour, normal with green flipped, roughness from the CS:S specular mask).

usage: python -I tools/items_build.py <stock dir (S2V decompile, weapons/models/...)> <CS:S extract (models/, materials/)>
                                      <1.6 GLB dir (out/weapons16)> <out dir> [--only elite,hegrenade]
  writes <out>/models/weapons/cs16/<item>/..., <out>/materials/models/weapons/cs16/<item>/..., <out>/<item>_fit.png (side, top and
  front: stock blue, ours by bone), <out>/items_build.json and <out>/items_models.json ({weapon class: vmdl}, merged into
  weapons16_models.json by build_all.sh for tools/weapons_vdata.py --models). The knife entries are weapon_knife, weapon_knife_t and
  weapon_knife_css (the Classic Knife; !knife, which gave it, was removed 7 Dec 2026); other knives from a player's inventory keep their own models.
"""
import os, sys, re, json, shutil, tempfile, argparse
import numpy as np
from PIL import Image, ImageDraw
from scipy.spatial import cKDTree
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'tools', 'weapons'))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'create', 'playermodels'))
import glbmesh, dmx, dmxmodel, fbxmesh                            # noqa: E402
import build_weapon as BW                                        # noqa: E402
from material import make_material                               # noqa: E402
from srcmdl import SrcModel                                      # noqa: E402
import vtf                                                       # noqa: E402
sys.path.insert(0, HERE)
from weapons16_build import best_shift                            # noqa: E402

E = 'weapons/models/elite/weapon_pist_elite'
ITEMS = {
    'elite': dict(src=('css', 'v_pist_elite'), stock=E, classes=['weapon_elite'], mag='magazine_r', groups=[
        dict(bones=r'_right$', frame='v_weapon.elite_right', root='weapon_hand_r',
             map={'elite_right': 'weapon_r', 'slide_right': 'slide_r', 'hammer_right': 'hammer_r', 'magazine_right': 'magazine_r', 'trigger_right': 'trigger_r'}),
        dict(bones=r'_left$', frame='v_weapon.elite_left', root='weapon_hand_l',
             map={'elite_left': 'weapon_l', 'slide_left': 'slide_l', 'hammer_left': 'hammer_l', 'magazine_left': 'magazine_l', 'trigger_left': 'trigger_l'})]),
    'hegrenade': dict(fill_gap=True, src=('css', 'v_eq_fraggrenade'), stock='weapons/models/grenade/hegrenade/weapon_hegrenade', classes=['weapon_hegrenade'],
                      groups=[dict(bones='.', frame='v_weapon.Flashbang_Parent', root='weapon',
                                   map={'Flashbang_Parent': 'weapon_offset', 'pull_ring': 'ring', 'safety_pin': 'pin', 'strike_lever': 'handle'})]),
    'flashbang': dict(fill_gap=True, src=('css', 'v_eq_flashbang'), stock='weapons/models/grenade/flashbang/weapon_flashbang', classes=['weapon_flashbang'],
                      groups=[dict(bones='.', frame='v_weapon.Flashbang_Parent', root='weapon', map={})]),
    'smokegrenade': dict(fill_gap=True, src=('css', 'v_eq_smokegrenade'), stock='weapons/models/grenade/smokegrenade/weapon_smokegrenade',
                         classes=['weapon_smokegrenade'], groups=[dict(bones='.', frame='v_weapon.Flashbang_Parent', root='weapon', map={})]),
    'c4': dict(src=('css', 'v_c4'), stock='weapons/models/c4/weapon_c4', classes=['weapon_c4'], drop_meshes=['c4_screen'],
               groups=[dict(bones='.', frame='v_weapon.c4', root='weapon', map={'c4': 'weapon_offset', 'button': 'weapon_offset'},
                           frames=['faces'], turn=False)]),   # a free turn tilts the narrower CS:S brick ~10 deg to fill CS2's twin brick
    'knife': dict(src=('glb16', 'knife'), stock='weapons/models/knife/knife_default_ct/weapon_knife_default_ct', classes=['weapon_knife'],
                  groups=[dict(bones='.', frame=None, root='weapon', map={})]),
    'knife_t': dict(src=('glb16', 'knife'), stock='weapons/models/knife/knife_default_t/weapon_knife_default_t', classes=['weapon_knife_t'],
                    groups=[dict(bones='.', frame=None, root='weapon', map={})]),
    # !knife gives this class: CS2 swaps a given weapon_knife / weapon_knife_t for the player's inventory knife (skink52, 6 Dec 2026:
    # "just gives me my equipped knife"), so the 1.6 knife also goes on the Classic Knife, which is given as itself
    'knife_classic': dict(src=('glb16', 'knife'), stock='weapons/models/knife/knife_css/weapon_knife_css', classes=['weapon_knife_css'],
                          groups=[dict(bones='.', frame=None, root='weapon', map={})]),
}
HAND_TEX = ('v_hands', 'hands', 'view_glove', 'view_skin', 'view_finger', 'newhand')
ROTS = [R for R in (np.array(p) for p in
        [[[a * (i == 0), a * (i == 1), a * (i == 2)], [b * (j == 0), b * (j == 1), b * (j == 2)], [c * (k == 0), c * (k == 1), c * (k == 2)]]
         for (i, j, k) in ((0, 1, 2), (0, 2, 1), (1, 0, 2), (1, 2, 0), (2, 0, 1), (2, 1, 0))
         for a in (1, -1) for b in (1, -1) for c in (1, -1)]) if np.linalg.det(R) > 0.5]
VIEWS = ((0, 2), (0, 1), (1, 2))          # side (x-z), top (x-y), front (y-z)


# ------------------------------------------------------------------ sources
class Src:
    """V, N, UV (top-left), F, face texture index, vertex bone name, textures [(name, {kind: png path})]"""


def tex_from_vmt(vmt_path, root, outdir, name):
    shader, p = vtf.load_vmt(vmt_path, [root])
    out = {}
    def find(rel):
        rel = rel.replace(chr(92), '/').lower()
        f = os.path.join(root, 'materials', rel if rel.endswith('.vtf') else rel + '.vtf')
        return f if os.path.exists(f) else None
    base = find(p['$basetexture']) if '$basetexture' in p else None
    bump = find(p['$bumpmap']) if '$bumpmap' in p else None
    os.makedirs(outdir, exist_ok=True)
    mask = None
    if base:
        rgba = vtf.load_vtf(base)
        Image.fromarray(rgba[:, :, :3]).save(os.path.join(outdir, name + '_color.png')); out['color'] = os.path.join(outdir, name + '_color.png')
        if any(k in p for k in ('$basealphaenvmapmask', '$basemapalphaphongmask')): mask = rgba[:, :, 3]
    if bump:
        nrm = vtf.load_vtf(bump)
        Image.fromarray(nrm[:, :, :3]).save(os.path.join(outdir, name + '_normal.png')); out['normal'] = os.path.join(outdir, name + '_normal.png')
        if mask is None and '$normalmapalphaenvmapmask' in p: mask = nrm[:, :, 3]
    if mask is None and base and '$phong' in p: mask = np.full((4, 4), 128, np.uint8)
    if mask is not None:
        rough = (235 - mask.astype(float) * 0.55).clip(0, 255).astype(np.uint8)    # shiny where CS:S was specular
        Image.fromarray(rough).save(os.path.join(outdir, name + '_rough.png')); out['rough'] = os.path.join(outdir, name + '_rough.png')
    return out


def load_css(path, root, tmp):
    m = SrcModel(path)
    s = Src(); s.bones = {b['name']: b['world'] for b in m.bones}
    vb = m.B[np.arange(len(m.V)), np.argmax(m.W, 1)]
    s.vbone = np.array([m.bones[b]['name'] for b in vb])
    F, FT, texs, tix = [], [], [], {}
    for me in m.default_meshes():
        t = m.textures[m.skins[0][me['material']]]
        if t.lower().startswith(HAND_TEX) or '/hands/' in t.lower(): continue
        if t not in tix:
            vmt = None
            for cd in m.cdtextures:
                f = os.path.join(root, 'materials', (cd.strip('/') + '/' + t + '.vmt').lower())
                if os.path.exists(f): vmt = f; break
            tix[t] = len(texs); texs.append((re.sub(r'[^a-z0-9]+', '_', t.lower()), tex_from_vmt(vmt, root, tmp, t.lower()) if vmt else {}))
        F.append(np.asarray(me['tris'])); FT.append(np.full(len(me['tris']), tix[t]))
    s.V, s.N, s.UV = m.V.astype(float), m.N.astype(float), m.UV.astype(float)
    s.F, s.FT, s.tex = np.vstack(F), np.concatenate(FT), texs
    return s


def load_glb16(path, tmp):
    g, gb, parts = glbmesh.load(path, 1 / 39.3701, 'xzY', parts=True)
    s = Src(); s.bones = {}
    V, N, T, F, FT, texs = [], [], [], [], [], []; base = 0
    for i, p in enumerate(parts):
        k = p.material if p.material is not None else 0
        mname = re.sub(r'[^a-z0-9]+', '_', (g['materials'][k].get('name') or 'mat%d' % k).lower())
        texs.append((mname, glbmesh.export_textures(g, gb, k, tmp, mname)))
        V.append(p.V); N.append(p.N); T.append(np.c_[p.T[:, 0], 1 - p.T[:, 1]]); F.append(p.F + base); FT.append(np.full(len(p.F), i)); base += len(p.V)
    s.V, s.N, s.UV, s.F, s.FT, s.tex = np.vstack(V), np.vstack(N), np.vstack(T), np.vstack(F), np.concatenate(FT), texs
    s.vbone = np.array([''] * len(s.V))
    return s


def fix_winding(V, N, F):
    """faces wound against their vertex normals (CS:S / GoldSrc wind clockwise) are turned round"""
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    agree = (fn * N[F].mean(1)).sum(1)
    return F[:, ::-1].copy() if (agree < 0).mean() > 0.5 else F


# ------------------------------------------------------------------ stock
def model_space(bones):
    loc = {n: np.array(o, float) for n, o, p in bones}; par = {n: p for n, o, p in bones}; out = {}
    for n in loc:
        q, pos = n, np.zeros(3)
        while q: pos = pos + loc[q]; q = par[q]
        out[n] = pos
    return out


def stock_body(path):
    """positions, triangles and the dominant joint name of each position of a decompiled render mesh DMX"""
    h, els = dmx.read(path)
    mesh = [e for e in els if e.type == 'DmeMesh'][0]
    model = [e for e in els if e.type == 'DmeModel'][0]
    names = [j.name for j in model['jointList'].items]
    cs = mesh['currentState']
    P = np.array(cs['position$0'].items, float); pidx = np.array(cs['position$0Indices'].items)
    jc = cs['jointCount']; jc = int(getattr(jc, 'value', jc) if not hasattr(jc, 'items') else jc.items)
    bi = np.array(cs['blendindices$0'].items).reshape(len(P), jc); bw = np.array(cs['blendweights$0'].items, float).reshape(len(P), jc)
    pj = np.array([names[i] for i in bi[np.arange(len(P)), np.argmax(bw, 1)]])
    tris = []
    for fs in mesh['faceSets'].items:
        poly = []
        for c in fs['faces'].items:
            if c < 0:
                for k in range(1, len(poly) - 1): tris.append([poly[0], poly[k], poly[k + 1]])
                poly = []
            else: poly.append(int(pidx[c]))
    return P, np.array(tris), pj


def descendants(bones, root):
    kids = {}
    for n, o, p in bones: kids.setdefault(p, []).append(n)
    out, st = set(), [root]
    while st:
        q = st.pop(); out.add(q); st += kids.get(q, [])
    return out


# ------------------------------------------------------------------ fit
def sample(V, F, n=8000, seed=3):
    rng = np.random.default_rng(seed)
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1) + 1e-12
    k = rng.choice(len(F), n, p=area / area.sum())
    u, v = rng.random(n), rng.random(n); sw = u + v > 1; u[sw], v[sw] = 1 - u[sw], 1 - v[sw]
    return np.vstack([a[k] + (b[k] - a[k]) * u[:, None] + (c[k] - a[k]) * v[:, None], V[np.unique(F)]])


def grid(P, lo, res, shape, ax):
    m = np.zeros(shape, bool)
    i = ((P[:, ax[1]] - lo[1]) / res).astype(int); j = ((P[:, ax[0]] - lo[0]) / res).astype(int)
    ok = (i >= 0) & (i < shape[0]) & (j >= 0) & (j < shape[1]); m[i[ok], j[ok]] = True
    return m | np.roll(m, 1, 0) | np.roll(m, -1, 0) | np.roll(m, 1, 1) | np.roll(m, -1, 1)


def rot(axis, deg):
    t = np.radians(deg); c, s = np.cos(t), np.sin(t); i, j = [k for k in range(3) if k != axis]
    R = np.eye(3); R[i, i] = c; R[j, j] = c; R[i, j] = -s; R[j, i] = s
    return R


def fit_group(SP, TP, anchors, turn=True):
    """SP, TP: sampled points (source in its frame, stock target). anchors [(source centroid, stock centroid)].
    returns (score, iou, R, s, t): x_target = s * R @ x_src + t"""
    tlo, thi = TP.min(0), TP.max(0); text = thi - tlo; diag = float(np.linalg.norm(text))
    res = max(text.max() / 90, 0.02); pad = text.max() * 0.35
    lo = tlo - pad; shape = np.ceil((thi + pad - lo) / res).astype(int) + 1
    TM = [grid(TP, lo[list(ax)], res, (shape[ax[1]], shape[ax[0]]), ax) for ax in VIEWS]
    def score(R, s):
            Q = (SP @ R.T) * s
            t = (tlo + thi) / 2 - (Q.min(0) + Q.max(0)) / 2
            for _ in range(2):           # position: FFT overlap per view, averaged per axis
                est = [[], [], []]
                for vi, ax in enumerate(VIEWS):
                    qm = grid(Q + t, lo[list(ax)], res, TM[vi].shape, ax)
                    di, dj, _ = best_shift(TM[vi], qm)
                    est[ax[0]].append(dj * res); est[ax[1]].append(di * res)
                t = t + np.array([np.mean(e) if e else 0 for e in est])
            ious = []
            for vi, ax in enumerate(VIEWS):
                qm = grid(Q + t, lo[list(ax)], res, TM[vi].shape, ax)
                ious.append((qm & TM[vi]).sum() / max(1, (qm | TM[vi]).sum()))
            iou = float(np.mean(ious))
            pen = float(np.mean([np.linalg.norm(s * R @ a + t - b) for a, b in anchors]) / diag) if anchors else 0.0
            return (iou - 1.5 * pen, iou, R, s, t, pen)
    best = None
    for R in ROTS:                      # the 24 axis-aligned turns, scales around the extent ratios
        ext = np.ptp(SP @ R.T, 0) + 1e-9
        s0 = float(np.exp(np.mean(np.log(text / ext)))); s1 = float(text.max() / ext.max())
        for s in np.concatenate([s0 * np.linspace(0.85, 1.2, 6), s1 * np.linspace(0.9, 1.1, 5)]):
            r = score(R, s)
            if best is None or r[0] > best[0]: best = r
    for step in (10, 4, 1.5):        # then small turns about each axis (unless the item's frame is trusted) and scale steps
        better = True
        while better:
            better = False
            for cand in [(rot(ax, sg * step) @ best[2], best[3]) for ax in range(3) for sg in (1, -1) if turn] +                         [(best[2], best[3] * (1 + sg * step / 60)) for sg in (1, -1)]:
                r = score(*cand)
                if r[0] > best[0] + 1e-4: best, better = r, True
    return best


def fill_gap(V, N, UV, F, FT, vbone, item):
    """CS:S grenade viewmodels leave out the part of the body the hand covers (flash ~70 deg of the can wall, smoke the same, HE a
    patch), which CS2's grip shows (skink52, 6 Dec 2026: "flashbang still has hole in mesh too"). The body (components centred on
    the grenade's long axis, so not the lever or ring) is unrolled into (angle, height) cells; the widest run of angles with little
    cover is the gap, and the body strip beside it is copied about the axis into it, stretched 6 deg past each edge and set 0.5 %
    inside the radius so the old faces stay in front where they overlap. Repeated while a gap of 8 deg or more is left."""
    comp = fbxmesh.components(V, F); C = V[F].mean(1)
    A = np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1) / 2
    c0 = (C * A[:, None]).sum(0) / A.sum(); _, _, vt = np.linalg.svd((C - c0) * np.sqrt(A)[:, None], full_matrices=False)
    ax, u, w = vt
    # circle centre: Kasa fit with one radius per height band (the egg-shaped HE body changes radius with height)
    Pv = V[np.unique(F)] - c0; x, y, hh = Pv @ u, Pv @ w, Pv @ ax
    band = np.clip(((hh - hh.min()) / (np.ptp(hh) + 1e-9) * 8).astype(int), 0, 7)
    sol = np.linalg.lstsq(np.c_[x, y, np.eye(8)[band]], x * x + y * y, rcond=None)[0]
    ctr = c0 + sol[0] / 2 * u + sol[1] / 2 * w
    def cyl(P): q = P - ctr; return np.hypot(q @ u, q @ w), np.degrees(np.arctan2(q @ w, q @ u)), q @ ax
    def place(r, a, h): t = np.radians(a); return ctr + np.outer(r * np.cos(t), u) + np.outer(r * np.sin(t), w) + np.outer(h, ax)
    R = np.median(cyl(C)[0])
    body = np.zeros(len(F), bool)
    for k in np.unique(comp):
        s = comp == k; cc = (C[s] * A[s, None]).sum(0) / (A[s].sum() + 1e-12)
        if cyl(cc[None])[0][0] < 0.5 * R: body |= s
    # the lever and ring tilt that first axis (r12's strip went in skewed): refine it from the body's wall alone, the direction
    # its normals are square to (least normal scatter), and refit the centre on the wall's vertices
    Nf = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); Nf /= np.linalg.norm(Nf, axis=1)[:, None] + 1e-12
    for _ in range(6):
        wall = body & (np.abs(Nf @ ax) < 0.4)
        ev, evec = np.linalg.eigh((Nf[wall] * A[wall, None]).T @ Nf[wall]); a2 = evec[:, 0]
        ax = a2 if a2 @ ax > 0 else -a2
        u = np.cross(ax, w); u /= np.linalg.norm(u); w = np.cross(u, ax)
        Pv = V[np.unique(F[wall])] - c0; x, y, hh = Pv @ u, Pv @ w, Pv @ ax
        band = np.clip(((hh - hh.min()) / (np.ptp(hh) + 1e-9) * 8).astype(int), 0, 7)
        sol = np.linalg.lstsq(np.c_[x, y, np.eye(8)[band]], x * x + y * y, rcond=None)[0]
        ctr = c0 + sol[0] / 2 * u + sol[1] / 2 * w
    print('  %-8s body axis %s, wall %d faces' % (item, np.round(ax, 3), int(wall.sum())), flush=True)
    hb = cyl(V[F[body]].reshape(-1, 3))[2]; H0, H1 = np.percentile(hb, 1), np.percentile(hb, 99); NH = 60
    def raster(Fs):
        _, a3, h3 = cyl(V[Fs].reshape(-1, 3)); a3 = a3.reshape(-1, 3); h3 = h3.reshape(-1, 3)
        im = Image.new('L', (360, NH), 0); d = ImageDraw.Draw(im)
        for a, h in zip(a3, h3):
            if np.ptp(a) > 180: a = np.where(a < 0, a + 360, a)
            for sh in (0, -360): d.polygon([(a[k] + 180 + sh, (h[k] - H0) / (H1 - H0) * NH) for k in range(3)], fill=255)
        return np.asarray(im) > 0
    cov0 = raster(F[body]); D = 6.0; nb0 = len(F)
    for it in range(4):
        cov = raster(np.vstack([F[:nb0][body], F[nb0:]])); col = cov.mean(0); gapc = col < 0.7
        if gapc.all() or not gapc.any(): break
        best, run = (0, 0), 0
        for i in range(720):
            run = run + 1 if gapc[i % 360] else 0
            if run > best[0]: best = (min(run, 360), i - run + 1)
        gw, g0 = best; g0 = g0 % 360 - 180          # gap: angles [g0, g0 + gw)
        if gw < 8: break
        after = col[[(g0 + 180 + gw + k) % 360 for k in range(gw)]].mean(); before = col[[(g0 + 180 - 1 - k) % 360 for k in range(gw)]].mean()
        s0 = g0 + gw if after >= before else g0 - gw          # source strip [s0, s0 + gw)
        Cb = cyl(C)[1]; dc = (Cb - s0) % 360
        cand = np.zeros(len(F), bool); cand[:len(body)] = body; cand &= dc < gw
        # only the round body: not the narrow fuse / neck (not round, a turned copy sticks out), side faces from 0.6 R, end faces 0.4 R
        Nc = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); Nc /= np.linalg.norm(Nc, axis=1)[:, None] + 1e-12
        rc = cyl(C)[0]; cand &= np.where(np.abs(Nc @ ax) < 0.5, rc > 0.6 * R, rc > 0.4 * R)
        k = (gw + 2 * D) / gw
        ca = ((g0 - D + dc * k + 180) % 360).astype(int) % 360
        hc = np.clip(((cyl(C)[2] - H0) / (H1 - H0) * NH).astype(int), 0, NH - 1)
        cand &= ~cov[hc, ca]
        if not cand.any(): break
        vi = np.unique(F[cand]); r, a, h = cyl(V[vi])
        a2 = g0 - D + (((a - s0 + 180) % 360) - 180) * k
        Vn = place(r * 0.995, a2, h)
        rot = np.radians(a2 - a); cs, sn = np.cos(rot), np.sin(rot); nu, nw, nz = N[vi] @ u, N[vi] @ w, N[vi] @ ax
        Nn = np.outer(nu * cs - nw * sn, u) + np.outer(nu * sn + nw * cs, w) + np.outer(nz, ax)
        remap = np.full(len(V), -1); remap[vi] = len(V) + np.arange(len(vi))
        V = np.vstack([V, Vn]); N = np.vstack([N, Nn]); UV = np.vstack([UV, UV[vi]]); vbone = np.concatenate([vbone, vbone[vi]])
        F = np.vstack([F, remap[F[cand]]]); FT = np.concatenate([FT, FT[cand]]); C = V[F].mean(1)
        print('  %-8s body gap %d deg at %d: %d faces copied in from %d' % (item, gw, g0, int(cand.sum()), s0), flush=True)
    if os.environ.get('CS16_FILLGAP_DEBUG'):   # before (white) / added (blue) cover, unrolled: angle across, height down
        img = np.zeros((NH, 360, 3), np.uint8); img[raster(F[nb0:]) if len(F) > nb0 else cov0 & False] = (90, 90, 200); img[cov0] = (230, 230, 230)
        Image.fromarray(img).resize((720, NH * 5), Image.NEAREST).save(os.path.join(os.environ['CS16_FILLGAP_DEBUG'], item + '_gap.png'))
    return V, N, UV, F, FT, vbone


# ------------------------------------------------------------------ build
def build(item, cfg, stock_dir, css_root, glb_dir, out):
    name = 'cs16_' + item; sub = 'models/weapons/cs16/' + item
    mdir = os.path.join(out, sub); os.makedirs(mdir, exist_ok=True)
    tmp = os.path.join(tempfile.gettempdir(), 'items_' + item)
    kind, srcname = cfg['src']
    src = load_css(os.path.join(css_root, 'models', 'weapons', srcname + '.mdl'), css_root, tmp) if kind == 'css' \
        else load_glb16(os.path.join(glb_dir, srcname + '.glb'), tmp)
    src.F = fix_winding(src.V, src.N, src.F)
    vmdl_path = os.path.join(stock_dir, cfg['stock'] + '.vmdl')
    tmpl = open(vmdl_path).read()
    bones = BW.parse_skeleton(tmpl)
    bones = [b for b in bones if 'cloth' not in b[0].lower()]
    roots, jnames = BW.joint_tree(bones); jidx = {n: i for i, n in enumerate(jnames)}
    ms = model_space(bones)
    meshes = re.findall(r'_class = "RenderMeshFile"\s*name = "([^"]*)"\s*filename = "([^"]*)"', tmpl)
    body = [m for m in meshes if m[0].startswith('body')]
    main = next((m for m in body if 'hd' in m[0]), body[0])
    TPv, TF, TJ = stock_body(os.path.join(stock_dir, main[1]))
    V = src.V.copy(); N = src.N.copy(); vbone = np.full(len(V), -1)
    keep_face = np.zeros(len(src.F), bool); report = {'groups': []}
    for g in cfg['groups']:
        short = np.array([b.split('.')[-1] for b in src.vbone])
        gv = np.array([bool(re.search(g['bones'], b)) for b in short]) if g['bones'] != '.' else np.ones(len(V), bool)
        gf = gv[src.F].all(1); keep_face |= gf
        idx = np.unique(src.F[gf])
        frames = []                         # candidate source frames: the group's main bone, and its principal axes
        if g.get('frame') and g['frame'] in src.bones:
            W = src.bones[g['frame']]; frames.append(('bone', W[:, :3], W[:, 3]))
        c0 = src.V[idx].mean(0); _, _, vt = np.linalg.svd(src.V[idx] - c0, full_matrices=False)
        if np.linalg.det(vt) < 0: vt[2] *= -1
        frames.append(('axes', vt.T, c0))
        fn = np.cross(src.V[src.F[gf]][:, 1] - src.V[src.F[gf]][:, 0], src.V[src.F[gf]][:, 2] - src.V[src.F[gf]][:, 0])
        _, nv = np.linalg.eigh(fn.T @ (fn / (np.linalg.norm(fn, axis=1, keepdims=True) + 1e-12)))   # area-weighted normal scatter:
        if np.linalg.det(nv) < 0: nv[:, 0] *= -1                                                   # a box's own axes (the C4)
        frames.append(('faces', nv, c0))
        if not frames[0][0] == 'bone': frames.append(('source', np.eye(3), np.zeros(3)))
        if g.get('frames'): frames = [f for f in frames if f[0] in g['frames']]
        tset = descendants(bones, g['root'])
        tv = np.isin(TJ, list(tset)); tf = tv[TF].all(1)
        TP = sample(TPv, TF[tf])
        loc = {o: i for i, o in enumerate(idx)}; Fl = np.vectorize(loc.get)(src.F[gf])
        best = None
        for fname, Rb, tb in frames:
            Vf = (src.V[idx] - tb) @ Rb
            anchors = []
            for sb, tbn in g['map'].items():
                sm = np.array([short[o].startswith(sb) for o in idx]); tm = TJ == tbn
                if sm.sum() >= 3 and tm.sum() >= 3 and tbn not in ('weapon_offset', 'weapon_r', 'weapon_l'):
                    anchors.append((Vf[sm].mean(0), TPv[tm].mean(0)))
            r = fit_group(sample(Vf, Fl), TP, anchors, turn=g.get('turn', True))
            print('    frame %-6s IoU %.3f  anchor err %.3f' % (fname, r[1], r[5]), flush=True)
            if best is None or r[0] > best[0]: best = r + (fname, Rb, tb, len(anchors))
            if best[1] > 0.8: break                   # the main bone's frame already fits: the others won't do better
        sc, iou, R, s, t, pen, fname, Rb, tb, nanch = best
        Vl = (src.V[idx] - tb) @ Rb; Nl = src.N[idx] @ Rb
        V[idx] = (Vl @ R.T) * s + t; N[idx] = Nl @ R.T
        # bones: by name, else nearest stock vertex of the group, then one bone per connected piece
        tree = cKDTree(TPv[tv]); _, near = tree.query(V[idx]); nearj = TJ[tv][near]
        for k, o in enumerate(idx):
            nm = next((v for sb, v in g['map'].items() if short[o].startswith(sb)), None)
            vbone[o] = jidx[nm] if nm in jidx else jidx.get(nearj[k], jidx[g['root']])
        comp = fbxmesh.components(V, src.F[gf])
        for c in np.unique(comp):
            vs = np.unique(src.F[gf][comp == c]); vals, cnt = np.unique(vbone[vs], return_counts=True)
            vbone[vs] = vals[np.argmax(cnt)]
        report['groups'].append({'bones': g['bones'], 'iou': round(iou, 3), 'scale': round(float(s), 4), 'anchor_err': round(pen, 3),
                                 'turn': R.astype(int).tolist(), 'frame': fname, 'anchors': nanch})
        print('  %-8s group %-8s IoU %.3f  scale %.3f  frame %s  anchors %d (err %.3f)' % (item, g['bones'], iou, s, fname, nanch, pen), flush=True)
    F = src.F[keep_face]; FT = src.FT[keep_face]
    if cfg.get('fill_gap'): V, N, src.UV, F, FT, vbone = fill_gap(V, N, src.UV, F, FT, vbone, item)
    # one-sided pieces (CS:S grenade levers, rings, spoons: 10-13 % open edges): every face again, reversed, normals flipped
    # (skink52, 6 Dec 2026: "the flashbang has invisible faces too")
    from collections import Counter
    key = {}; wid = np.array([key.setdefault(tuple(np.round(v, 4)), len(key)) for v in V])
    E = Counter(tuple(sorted(e)) for t in wid[F] for e in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])))
    open_share = sum(1 for c in E.values() if c == 1) / max(1, len(E)); report['open_edges'] = round(open_share, 3)
    if open_share > 0.05:
        n0 = len(V); V = np.vstack([V, V]); N = np.vstack([N, -N]); vbone = np.concatenate([vbone, vbone])
        src.UV = np.vstack([src.UV, src.UV]); F = np.vstack([F, F[:, ::-1] + n0]); FT = np.concatenate([FT, FT])
        print('  %-8s %.0f %% open edges: faces doubled' % (item, open_share * 100), flush=True)
    # split vertices used by faces of two bones (pieces are whole, so only seams), weld, tangents
    Vb = np.hstack([V, vbone[:, None].astype(float)])
    Vw, Nw, Tw, Fw = fbxmesh.weld(Vb, N, src.UV, F)
    vbw = Vw[:, 3].astype(np.int32); Vw = Vw[:, :3]
    TAN = fbxmesh.tangents(Vw, Nw, Tw, Fw)
    mats = {}
    for k in np.unique(FT):
        tname, tex = src.tex[k]
        make_material(out, sub, '%s_%s' % (name, tname), tex, size=2048, flip_green=(kind == 'css'))
        mats[k] = 'materials/%s/%s_%s.vmat' % (sub, name, tname)
    mtl = mats[FT[0]] if len(mats) == 1 else [(FT == k, v) for k, v in mats.items()]
    root = dmxmodel.build_model(name + '_body', roots, name + '_body', Vw, Nw, Tw, TAN, Fw, vbw, mtl)
    dmxmodel.write_model(os.path.join(mdir, name + '_body.dmx'), root)
    t = tmpl
    for mn, fn in meshes:
        blk = re.search(r'\{\s*_class = "RenderMeshFile"\s*name = "%s"\s*filename = "%s"\s*\},?\s*' % (re.escape(mn), re.escape(fn)), t)
        if mn in cfg.get('drop_meshes', []): t = t.replace(blk.group(0), ''); continue
        if mn.startswith('body'): t = t.replace('"%s"' % fn, '"%s/%s_body.dmx"' % (sub, name))
    # every other decompiled DMX the vmdl names (animations, hull, holster mesh) is copied next to ours
    for fn in sorted(set(re.findall(r'"(weapons/models/[^"]+\.dmx)"', t))):
        dst = '%s/%s_%s' % (sub, name, os.path.basename(fn))
        shutil.copy(os.path.join(stock_dir, fn), os.path.join(out, dst)); t = t.replace('"%s"' % fn, '"%s"' % dst)
    if cfg.get('mag'):
        mb = cfg['mag']; mf = (Fw[np.isin(vbw[Fw], [jidx[mb]]).all(1)])
        mt = open(os.path.join(stock_dir, cfg['stock'] + '_mag.vmdl')).read()
        if len(mf):
            used = np.unique(mf); remap = np.full(len(Vw), -1); remap[used] = np.arange(len(used))
            Vm = Vw[used] - ms[mb]; magroot = dmxmodel.build_model(name + '_mag', [], name + '_mag', Vm, Nw[used], Tw[used],
                                                                   TAN[used], remap[mf], None, mtl if isinstance(mtl, str) else mats[FT[0]])
            dmxmodel.write_model(os.path.join(mdir, name + '_mag_mesh.dmx'), magroot)
            mt = re.sub(r'"weapons/models/[^"]+_mag_mag\.dmx"', '"%s/%s_mag_mesh.dmx"' % (sub, name), mt)
            for fn in set(re.findall(r'"(weapons/models/[^"]+\.dmx)"', mt)):
                dst = '%s/%s_mag_%s' % (sub, name, os.path.basename(fn)); shutil.copy(os.path.join(stock_dir, fn), os.path.join(out, dst))
                mt = mt.replace('"%s"' % fn, '"%s"' % dst)
            open(os.path.join(mdir, name + '_mag.vmdl'), 'w', newline='\n').write(mt)
            t = t.replace('"%s_mag.vmdl"' % cfg['stock'], '"%s/%s_mag.vmdl"' % (sub, name))
    open(os.path.join(mdir, name + '.vmdl'), 'w', newline='\n').write(t)
    left = re.findall(r'"(weapons/models/[^"]+)"', t)
    if left: print('  note: still names stock files', left)
    # fit picture: stock (blue) and ours coloured by bone, three views
    cols = [(255, 200, 60), (255, 90, 90), (90, 255, 120), (255, 120, 255), (90, 220, 255), (255, 255, 255), (200, 140, 80)]
    tiles = []
    for ax in VIEWS:
        P = np.vstack([TPv, Vw]); lo = P[:, list(ax)].min(0) - 0.5; hi = P[:, list(ax)].max(0) + 0.5
        scl = 520 / max(hi - lo); Wd, Ht = int((hi[0] - lo[0]) * scl) + 1, int((hi[1] - lo[1]) * scl) + 1
        im = Image.new('RGB', (Wd, Ht), (22, 22, 26)); d = ImageDraw.Draw(im, 'RGBA')
        xy = lambda q: [((p[ax[0]] - lo[0]) * scl, Ht - (p[ax[1]] - lo[1]) * scl) for p in q]
        for tr in TF: d.polygon(xy(TPv[tr]), fill=(80, 130, 255, 60))
        for tr in Fw: c = cols[vbw[tr[0]] % len(cols)]; d.polygon(xy(Vw[tr]), outline=c + (150,))
        tiles.append(im)
    Wt = sum(i.size[0] for i in tiles) + 20; Ht = max(i.size[1] for i in tiles) + 24
    sheet = Image.new('RGB', (Wt, Ht), (0, 0, 0)); x = 0
    for i in tiles: sheet.paste(i, (x, 24)); x += i.size[0] + 10
    ImageDraw.Draw(sheet).text((6, 6), '%s on %s   %s' % (item, os.path.basename(cfg['stock']),
                                                         '  '.join('IoU %.2f' % g['iou'] for g in report['groups'])), fill=(255, 255, 255))
    sheet.save(os.path.join(out, item + '_fit.png'))
    report.update(vmdl='%s/%s.vmdl' % (sub, name), tris=int(len(Fw)), bones={jnames[b]: int((vbw == b).sum()) for b in np.unique(vbw)})
    return report


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('stock'); ap.add_argument('css'); ap.add_argument('glb16'); ap.add_argument('out'); ap.add_argument('--only')
    a = ap.parse_args()
    sys.path.insert(0, HERE)
    items = a.only.split(',') if a.only else list(ITEMS)
    os.makedirs(a.out, exist_ok=True)
    rp = os.path.join(a.out, 'items_build.json')
    report = json.load(open(rp)) if a.only and os.path.exists(rp) else {}
    for it in items:
        print('==', it, flush=True)
        report[it] = build(it, ITEMS[it], a.stock, a.css, a.glb16, a.out)
    json.dump(report, open(rp, 'w'), indent=1)
    models = {c: r['vmdl'] for it, r in report.items() for c in ITEMS[it]['classes']}
    json.dump(models, open(os.path.join(a.out, 'items_models.json'), 'w'), indent=1)
    wm = os.path.join(a.out, 'weapons16_models.json')          # the guns' list (weapons16_build.py), read by build_all.sh
    if os.path.exists(wm): json.dump(dict(json.load(open(wm)), **models), open(wm, 'w'), indent=1)


if __name__ == '__main__':
    main()
