"""Builds the aircraft (p_spad7, p_dr1) and their pilots (p_pilot) under the model names the map uses.

They do NOT replace the old models file for file. The propeller hubs have moved (Dr.I to 120.6, 0, 63.0, SPAD to 116.6, 0, 60.0), so every tw_prop_*
entity and every propeller in the hangars must be placed again (make_map.py reads the hubs from out/prop_hubs.json), and make_map.py must not write its own
_dyn files over these. Copy models and hubs together: new hubs with the old models put the propellers in the wrong place, and so does the reverse.

usage: TW_OUT=<staging addon> python build_planes.py [plane_spad7] [plane_dr1] [--tex 2048] [--publish]
       TW_OUT=<staging addon> python build_planes.py --check [--publish]          only the check of what is already there (exit code 1 on a fault)
--publish: after a check without faults, prop_hubs.json and planes.json go into out/ beside the tools folder, where make_map.py reads them. Never without it.
TW_OUT must be the addon folder inside a staging folder of its own, not out/addon: the lists are written beside it.
Writes, per plane, under models/tw/ext/<plane>/ (materials beside them under materials/models/tw/ext/...):
  <plane>.vmdl                parked: static_prop_model, no propeller, nobody in the seat
  <plane>_dyn.vmdl            flown by the script: the same aircraft with its pilot (second material), archetype "" (prop_dynamic)
  <plane>_dyn_split.vmdl      the same without ailerons, elevators and rudder
  <plane>_ail_l, _ail_r, _elev, _rud.vmdl   those four: origin in the middle of the hinge line, axes as the aircraft's
  <plane>_pilot.vmdl          the pilot alone, in the aircraft's coordinates: no offset
  <plane>_prop.vmdl           the propeller at rest, origin on its hub, axis +x (the script adds roll to spin it)
  <plane>_prop_spin.vmdl      the propeller at speed: solid hub in a see-through disc (Dr.I: the blurred cylinders too); same origin and axis
and next to the addon folder: prop_hubs.json (what make_map.py reads from out/) and planes.json, per plane: models (path of every model), spin,
scale, hub, eye, muzzles, hinges (end points), surfaces (offset of the origin, axis, turn: the angle that moves it, max in degrees, plus: what a
positive angle does), parked (pitch, lift), bounds, triangles (per model, LOD0 first). All in units of the finished model. deploy_files.txt, also there:
every file to copy into the addon, as parked_planes.py writes it (written only when the check found no fault).
The two flown models have one hull more than the parked one, <plane>_pilot_hull.smd: a box round the pilot's head, behind the eye. If the first test in the
game shows the cockpit camera or the player touching it, take `+ [ph]` out of build().
The disc's material (<plane>_spin.vmat, F_TRANSLUCENT) needs a first compile and a look on the PC: how it sorts against smoke and other glass, and
that it casts no shadow, cannot be seen from here. Do not run lod_decimate, split_props, parked_planes or fix_backfaces on these models: LODs, propeller and empty
seat are made here. Not compiled or seen in CS2 yet. AI-generated.
"""
import json, os, re, sys, time, importlib
import numpy as np
from PIL import Image
import build_prop as BP, modelio

MODS = {'plane_spad7': 'p_spad7', 'plane_dr1': 'p_dr1'}
SURF = dict(ail_l=('_ail_l', 'pitch', 12.0, 'trailing edge up'), ail_r=('_ail_r', 'pitch', 12.0, 'trailing edge up'), elev=('_elev', 'pitch', 10.0, 'trailing edge up'), rudder=('_rud', 'yaw', 12.0, 'trailing edge to starboard'))          # tag in the mesh: model name, angle that turns it, limit, what a positive angle does
MAPS = 2048                                # largest occlusion and metalness map: they hold no finer detail
REL = 'models/tw/ext/'
HEAD = {'plane_spad7': 92.5, 'plane_dr1': 96.0}          # top of the box round the pilot's head, x 28 to 37.5: the camera at x 40 stays 2.5 u clear of it
PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); PUB = os.path.join(PROJ, 'out')
LINE = '0 %.4f %.4f %.4f %.4f %.4f %.4f %.5f %.5f'


# ---------------------------------------------------------------- mesh files: (material names (n,), corners (n, 3, 8)); SMD space is (y, -x, z)
def read(path):
    L = open(path).read().split('\n'); i = L.index('triangles') + 1; n = (L.index('end', i) - i) // 4; q = L[i:i + 4 * n]; m = q[::4]; del q[::4]; return np.array(m, object), np.fromstring(' '.join(q), sep=' ').reshape(n, 3, -1)[:, :, 1:9]


def write(path, *parts):
    out = ['version 1', 'nodes', '0 "root" -1', 'end', 'skeleton', 'time 0', '0 0 0 0 0 0 0', 'end', 'triangles']
    for m, R in parts:
        for a, t in zip(m, R): out.append(a); out.extend(LINE % tuple(r) for r in t.tolist())
    open(path, 'w', newline='\n').write('\n'.join(out + ['end']) + '\n')


def moved(R, d): R = R.copy(); R[:, :, :3] += (d[1], -d[0], d[2]); return R


def live(m): p = m.V[m.F]; return np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) / 2 >= 1e-6          # the faces build_prop writes


# ---------------------------------------------------------------- the propeller at speed
def annulus(x, r0, r1, mat, lay, n, sides=40):
    """flat ring facing +x; its texels lie in square `lay` of n side by side, the rim of the picture touching the polygon's flats"""
    t = np.arange(sides + 1) * 2 * np.pi / sides; f = 1 / np.cos(np.pi / sides); P = lambda r: np.column_stack([np.full(sides + 1, x), r * f * np.cos(t), r * f * np.sin(t)]); a, b = P(r0), P(r1); q = np.concatenate([np.stack([a[:-1], b[:-1], b[1:]], 1), np.stack([a[:-1], b[1:], a[1:]], 1)])
    uv = lambda p: np.stack([(lay + 0.5 + 0.495 * p[..., 1] / (r1 * f)) / n, 0.5 + 0.495 * p[..., 2] / (r1 * f)], -1); return np.full(len(q), mat, object), np.concatenate([q[..., 1:2], -q[..., :1], q[..., 2:], np.tile([0, -1.0, 0], (len(q), 3, 1)), uv(q)], 2)


def disc_maps(layers, size=512):
    """colour (sRGB) and coverage of the discs, side by side: layers = [(kind, r0, r1)]"""
    C, A = [], []
    for kind, r0, r1 in layers:
        g = ((np.arange(size) + 0.5) / size - 0.5) / 0.495 * r1 / np.cos(np.pi / 40); y, z = np.meshgrid(g, -g); r = np.hypot(y, z); th = np.degrees(np.arctan2(y, z))          # 0 = along the blade
        if kind == 'blades': u = np.abs((th + 90) % 180 - 90); w = np.where(u < 50, np.cos(np.radians(u * 1.8)) ** 2, 0); a = np.interp(r, [6, 15, 25, r1 - 9, r1 - 3.5, r1 - 2, r1], [0.30, 0.12, 0.08, 0.08, 0.115, 0.10, 0]) * (1 + 0.6 * w); c = np.array([0.20, 0.13, 0.085]) * np.ones((size, size, 1))
        else: v = np.clip((r - r0) / (r1 - r0), 0, 1); a = np.interp(v, [0, 1], [0.92, 0.62]) * np.clip((r - r0) / 0.5, 0, 1) * np.clip((r1 - r) / 0.8, 0, 1); c = (np.array([0.10, 0.10, 0.095]) * (0.75 + 0.6 * v[..., None]) + np.array([0.05, 0.022, 0.006]) * np.clip(1 - 4 * v, 0, 1)[..., None]) * (1 + 0.45 * np.cos(np.radians(4.5 * th))[..., None] ** 4)          # nine cylinders cover less of the circle the further out; copper pipes at the root, bright heads, nine faint lobes
        C.append(c); A.append(a)
    return np.concatenate(C, 1), np.concatenate(A, 1)


def spin(n, lods):
    """<plane>_prop_spin_lod*.smd and <plane>_spin.vmat from the finished propeller: what stays sharp when it turns is kept, the rest becomes discs"""
    q = n + '_prop'; mat = n + '_spin'; d = os.path.join(BP.OUT, REL, n); ms = []; layers = None
    for l, m in enumerate(lods):
        M, R = read(os.path.join(BP.OUT, REL, q, '%s_lod%d.smd' % (q, l))); ok = live(m); F, I = m.F[ok], m.ID[ok]; name = np.array([c['mat'] for c in m.charts], object)[m.FC[ok]]; assert len(F) == len(M); wood = name == 'prop'; r = np.hypot(m.V[F][..., 1], m.V[F][..., 2]); keep = np.zeros(len(F), bool)
        for i in np.unique(I[~wood]): s = I == i; p = m.V[F[s]].reshape(-1, 3); keep[s] = r[s].max() < 6 or (r[s].max() < 9 and np.abs(p[:, 1:].min(0) + p[:, 1:].max(0)).max() < 0.8)          # hub plates and bolts; the crankcase, which is round about the axis
        if layers is None:          # sizes from LOD0: far LODs drop the small parts they come from
            rest = ~wood & ~keep; layers = [('blades', 3.6, float(r[wood].max()), 0.0)] + ([('cyl', float(max(r[keep & (m.V[F][..., 0].mean(1) < -6)].max(), 5.0)), float(np.percentile(r[rest], 99)), float(np.median(m.V[F[rest]][..., 0])))] if rest.any() else [])
        # the blades' roots: a wooden drum between the plates, on texels of the wood that was there
        s = wood & (r.max(1) < 5.5); s = s if s.any() else wood; s = s & (I == I[s][0]); h = 3.25; uv = R[s][..., 6:]; lo, hi = np.percentile(uv.reshape(-1, 2), 25, 0), np.percentile(uv.reshape(-1, 2), 75, 0); k = (20, 16, 10, 8)[l]; t = np.arange(k + 1) * 2 * np.pi / k; e = lambda x, rr: np.column_stack([rr * np.cos(t), np.full(k + 1, -x), rr * np.sin(t)]); T = []
        for (x0, r0), (x1, r1) in (((-h, 3.0), (-h, 4.1)), ((-h, 4.1), (h, 4.1)), ((h, 4.1), (h, 3.0))):
            a, b = e(x0, r0), e(x1, r1); N = np.column_stack([np.cos(t), 0 * t, np.sin(t)]) if x0 != x1 else np.tile([0, 1.0 if x0 < 0 else -1.0, 0], (k + 1, 1)); w = lambda p, v: np.column_stack([p, N, lo[0] + (hi[0] - lo[0]) * np.abs(np.linspace(-1, 1, k + 1)), np.full(k + 1, lo[1] + (hi[1] - lo[1]) * v)]); a, b = w(a, 0), w(b, 1); T += [np.stack([a[:-1], a[1:], b[1:]], 1), np.stack([a[:-1], b[1:], b[:-1]], 1)]
        T = np.concatenate(T); f = np.cross(T[:, 1, :3] - T[:, 0, :3], T[:, 2, :3] - T[:, 0, :3]); T[(f * T[:, 0, 3:6]).sum(1) < 0] = T[(f * T[:, 0, 3:6]).sum(1) < 0][:, ::-1]
        ms.append('%s_spin_lod%d' % (q, l)); write(os.path.join(d, ms[-1] + '.smd'), (M[keep], R[keep]), (np.full(len(T), M[0], object), T), *[annulus(x, r0, r1, mat + '_main', i, len(layers)) for i, (_, r0, r1, x) in reversed(list(enumerate(layers)))])
    c, a = disc_maps([y[:3] for y in layers]); rel = 'materials/' + REL + n; flat = lambda *v: np.ones((4, 4, len(v))) * v; tex = {}
    for k, im in dict(color=c, trans=a, normal=flat(0.5, 0.5, 1.0), rough=flat(0.9)[..., 0], ao=flat(1.0)[..., 0]).items(): tex[k] = '%s/%s_%s.png' % (rel, mat, k); Image.fromarray(modelio.to8(im)).save(os.path.join(BP.OUT, tex[k]), optimize=True)
    modelio.write_vmat(BP.OUT, '%s/%s.vmat' % (rel, mat), tex, comment='%s: the airscrew at speed, see-through (procedural, AI-generated)' % mat, backfaces=True, extra=['F_TRANSLUCENT 1', 'TextureTranslucency "%s"' % tex['trans']]); return ms, layers


def muzzles(m, eye):
    """middle of every gun's muzzle: the foremost gun metal at the height of the pilot's face, one group per gun, port first"""
    v = m.V[np.unique(m.F[np.array([c['mat'] == 'gun' for c in m.charts])[m.FC]])]; v = v[(v[:, 2] > eye[2] - 12) & (np.abs(v[:, 1]) < 12)]; x = v[:, 0].max(); v = v[v[:, 0] > x - 1.2]; v = v[np.argsort(v[:, 1])]; g = np.split(v, np.flatnonzero(np.diff(v[:, 1]) > 2.0) + 1)[::-1]; return [[round(float(q[:, 0].max()), 2), *((q[:, 1:].min(0) + q[:, 1:].max(0)) / 2).round(2).tolist()] for q in g]


# ---------------------------------------------------------------- check of the finished files
def check(names, used):
    """reads back what was written, nothing else; prints every fault and returns their number. used: a set that takes every file the models are made of"""
    base = os.path.dirname(os.path.abspath(BP.OUT)); J = json.load(open(os.path.join(base, 'planes.json'))); bad = []; ok = lambda c, t: bad.append(t) if not c else None; at = lambda p: os.path.join(BP.OUT, p); seen = {}
    def key(R): q = np.round(R * np.array([1e4] * 6 + [1e5] * 2)).astype(np.int64).reshape(len(R), -1); return q[np.lexsort(q.T)]
    def mesh(p):
        if p not in seen:
            M, R = seen[p] = read(at(p)); ok(np.isfinite(R).all(), p + ': a number is not finite'); ok(len(M) > 0, p + ': empty'); l = np.linalg.norm(R[:, :, 3:6], axis=2); e = ~(np.abs(l - 1) < 2e-3); ok(not e.any(), '%s: %d normals are not unit length' % (p, e.sum()))
            if '_hull' not in p: u = R[:, :, 6:]; ok(((u >= 0) & (u <= 1)).all(), '%s: UVs from %.4f to %.4f' % (p, u.min(), u.max())); a = np.linalg.norm(np.cross(R[:, 1, :3] - R[:, 0, :3], R[:, 2, :3] - R[:, 0, :3]), axis=1); ok((a > 0).mean() > 0.999, '%s: %d triangles without area' % (p, (a <= 0).sum()))
        return seen[p]
    def model(p):
        """the LOD meshes of one .vmdl, after its file names were followed down to the pictures"""
        if not os.path.exists(at(p)): bad.append(p + ' is missing'); return []
        used.add(p)
        t = open(at(p)).read(); fs = re.findall(r'filename = "([^"]+)"', t); mats = dict(zip(re.findall(r'from = "([^"]+)"', t), re.findall(r'\bto = "([^"]+)"', t))); own = re.findall(r'_class = "RenderMeshFile"\s+name = "([^"]+)"', t); ok(set(re.findall(r'mesh_name = "([^"]+)"', t)) <= set(own), p + ': an LOD names a mesh that is not listed'); out = []
        for f in fs:
            if not os.path.exists(at(f)): bad.append('%s names %s, which is missing' % (p, f)); continue
            used.add(f)
            M, R = mesh(f)
            if '_hull' not in f: out.append((M, R)); ok({q + '.vmat' for q in set(M)} <= set(mats), '%s: %s uses a material the model does not map' % (p, f))
        for v in mats.values():
            if not os.path.exists(at(v)): bad.append('%s names %s, which is missing' % (p, v)); continue
            used.add(v)
            for g in re.findall(r'"([^"]+\.png)"', open(at(v)).read()):
                if not os.path.exists(at(g)): bad.append('%s names %s, which is missing' % (v, g)); continue
                used.add(g); w, h = Image.open(at(g)).size; ok(w & (w - 1) == 0 and h & (h - 1) == 0 and (w <= MAPS or not g.endswith(('_ao.png', '_metal.png'))), '%s is %d x %d' % (g, w, h))
        return out
    for n in names:
        j = J[n]; m = {k: model(p) for k, p in j['models'].items()}; o = {k: j['surfaces'][k]['offset'] for k in SURF}; hub = J[n]['hub']
        for k, p in j['models'].items(): ok(not os.path.exists(at(p)) or ('model_archetype = ""' in open(at(p)).read()) == (k != 'parked'), p + ': wrong archetype'); ok([len(q[0]) for q in m[k]] == j['triangles'][k], '%s: triangles differ from planes.json' % p)
        if len({len(v) for v in m.values()}) != 1 or not m['dyn']: bad.append(n + ': LODs are missing, the comparisons were left out'); continue
        for l in range(len(m['dyn'])):
            w, s, pk = m['dyn'][l][1], m['split'][l][1], m['parked'][l]; ok(not any('pilot' in q for q in set(pk[0])), '%s LOD%d: a pilot sits in the parked aircraft' % (n, l)); ok(len(w) == len(pk[1]) + len(m['pilot'][l][1]), '%s LOD%d: the flown model is not the aircraft plus its pilot' % (n, l))
            t = np.concatenate([s] + [moved(m[k][l][1], o[k]) for k in SURF]); ok(len(t) == len(w), '%s LOD%d: %d triangles split, %d whole' % (n, l, len(t), len(w))); ok(len(t) == len(w) and (key(t) == key(w)).all(), '%s LOD%d: the control surfaces at their offsets do not lie where they were' % (n, l))
        for k in SURF:          # the hinge must run through the surface, along its axis
            v = m[k][0][1][:, :, :3].reshape(-1, 3); a, b = np.array(j['hinges'][k]); i = 1 if SURF[k][1] == 'pitch' else 2; e = v[:, 0 if i == 1 else 2]; half = np.linalg.norm(b - a) / 2; ok(np.linalg.norm(np.delete(b - a, i)) < 0.02 * half, '%s: hinge of %s is not parallel to its axis' % (n, k)); fw, bk = -v[:, 1].min(), v[:, 1].max(); ok(-1.5 < fw < bk * 0.85, '%s: %s reaches %.1f ahead of its hinge and %.1f behind it' % (n, k, fw, bk))          # ahead: the balanced tips of the Fokker's
            ok(e.max() > 0.6 * half and e.min() < -0.6 * half, '%s: %s lies beside its hinge line' % (n, k))
            z = v[:, 2 if i == 1 else 0][np.abs(v[:, 1]) < 1.2]; dz = float(np.median(z)) if len(z) else 0.0; print('-- %s: the hinge of %s lies %.2f u off the middle of the surface' % (n, k, abs(dz))) if abs(dz) > 0.5 else None
        R = lambda k: np.linalg.norm(m[k][0][1][:, :, [0, 2]], axis=2).max(); ok(abs(R('spin') - R('prop')) < 0.5, '%s: the disc is %.1f u in radius, the propeller %.1f' % (n, R('spin'), R('prop'))); v = m['dyn'][0][1][:, :, :3]; ok(np.allclose([-v[..., 1].max(), v[..., 0].min(), v[..., 2].min(), -v[..., 1].min(), v[..., 0].max(), v[..., 2].max()], np.ravel(j['bounds']), atol=0.02), n + ': bounds differ from planes.json'); ok(len(j['muzzles']) in (1, 2) and all(abs(q[0] - hub[0]) < 30 and q[2] > hub[2] for q in j['muzzles']), n + ': muzzles at %s' % j['muzzles'])
        print('%s: %d models, %d mesh files checked, %s' % (n, len(m), len(seen), 'no faults' if not bad else ''))
    f = os.path.join(base, 'deploy_files.txt')
    for q in (open(f).read().split('\n') if os.path.exists(f) else []):
        if ' <- ' in q: ok(os.path.exists(at(q.split(' <- ')[0])), 'deploy_files.txt lists %s, which is missing: build again' % q.split(' <- ')[0])
    for b in bad: print('!!', b)
    return len(bad)


def listing(base, used):
    """deploy_files.txt: one line per file, its place in the addon <- where it lies now (seen from the project's folder, or from the list's own folder when the staging lies elsewhere)"""
    r = os.path.relpath(os.path.abspath(BP.OUT), PROJ).replace(os.sep, '/') if os.path.abspath(BP.OUT).startswith(PROJ + os.sep) else os.path.basename(os.path.abspath(BP.OUT)); L = ['# the rebuilt aircraft: models, materials and pictures, to be copied together with prop_hubs.json; tools/build_planes.py']
    open(os.path.join(base, 'deploy_files.txt'), 'w', newline='\n').write('\n'.join(L + ['%s <- %s/%s' % (p, r, p) for p in sorted(used)]) + '\n'); print('deploy_files.txt: %d files' % len(used))


def publish(base):
    """prop_hubs.json and planes.json for make_map.py; aircraft that were not built this time keep their entries"""
    os.makedirs(PUB, exist_ok=True)
    for p in ('prop_hubs.json', 'planes.json'): f = os.path.join(PUB, p); v = json.load(open(f)) if os.path.exists(f) else {}; v.update(json.load(open(os.path.join(base, p)))); json.dump(v, open(f, 'w'), indent=1)
    print('prop_hubs.json and planes.json copied to out/: the new models must go into the addon with them, and the map must be made again')


# ---------------------------------------------------------------- one aircraft
def build(n, tex, rep):
    t0 = time.time(); import p_pilot
    mod = importlib.import_module(MODS[n]); S = mod.SCALE; q, pi = n + '_prop', n + '_pilot'; sp = {**mod.specs(), **p_pilot.specs([pi])}; d = os.path.join(BP.OUT, REL, n); print('%s: meshes in %.0f s' % (n, time.time() - t0), flush=True)
    if S != 1.0:
        for m in sp[pi]['lods']: m.V = m.V * S
    for m in (n, q, pi):
        if tex: sp[m]['size'] = min(sp[m]['size'], tex)
        BP.build(m, sp[m], preview=False); sys.stdout.flush()
        for k in ('ao', 'metal'):
            f = os.path.join(BP.OUT, 'materials', REL, m, '%s_%s.png' % (m, k)); im = Image.open(f)
            if im.size[0] > MAPS: im.resize((MAPS, MAPS), Image.BOX).save(f, optimize=True)
        if m != n: os.remove(os.path.join(BP.OUT, REL, m, m + '.vmdl'))          # both are written into the aircraft's own folder below
    for f in os.listdir(d):
        if f.startswith(n + '_rig'): os.remove(os.path.join(d, f))          # the boned model of an earlier version: nothing can pose it
    L = range(len(sp[n]['lods'])); piv = {k: ((np.array(v, float)[0] + np.array(v, float)[1]) / 2 * S).round(3) for k, v in mod.PIV.items()}; tri = {k: [] for k in ('parked', 'dyn', 'split', *SURF)}; name = dict(dyn=n + '_dyn', split=n + '_dyn_split', **{k: n + v[0] for k, v in SURF.items()})
    for l, m in enumerate(sp[n]['lods']):
        M, R = read(os.path.join(d, '%s_lod%d.smd' % (n, l))); P = read(os.path.join(BP.OUT, REL, pi, '%s_lod%d.smd' % (pi, l))); ctl = np.array([g.get('ctl') or '' for g in m.parts], object)[m.FP[live(m)]]; assert len(ctl) == len(M), 'the SMD has other triangles than the mesh'; own = ~np.isin(ctl, list(SURF)); part = dict(dyn=[(M, R), P], split=[(M[own], R[own]), P], **{k: [(M[ctl == k], moved(R[ctl == k], -piv[k]))] for k in SURF}); tri['parked'].append(len(M))
        for k, v in part.items(): write(os.path.join(d, '%s_lod%d.smd' % (name[k], l)), *v); tri[k].append(sum(len(a) for a, _ in v))
    ms, layers = spin(n, sp[q]['lods']); hl = ['%s_hull%d' % (n, i) for i in range(len(sp[n]['hulls']))]; ph = n + '_pilot_hull'; modelio.write_hull_smd(os.path.join(d, ph + '.smd'), [np.array([(x, y, z) for x in (28, 37.5) for y in (-5, 5) for z in (82, HEAD[n])]) * S]); mat = lambda *a: [('%s_main.vmat' % x, 'materials/%s%s/%s.vmat' % (REL, x if x != n + '_spin' else n, x)) for x in a]; T = sp[n]['lod_thresholds']; models = {}
    def model(k, f, meshes, mats, hulls=(), folder=n, th=T, surface='metal', archetype='', entity='prop_dynamic'): models[k] = '%s%s/%s.vmdl' % (REL, n, f); open(os.path.join(BP.OUT, models[k]), 'w', newline='\n').write(modelio.vmdl_text(f, REL + folder, ['%s_lod%d' % (meshes, l) for l in range(4)] if isinstance(meshes, str) else meshes, mats, list(hulls), surface=surface, lod_thresholds=th, archetype=archetype, entity=entity))
    sf = sp[n]['surface']; model('parked', n, n, mat(n), hl, surface=sf, archetype='static_prop_model', entity='prop_static')
    for k in ('dyn', 'split'): model(k, name[k], name[k], mat(n, pi), hl + [ph], surface=sf)          # the one line that gives the pilot's head its hull
    for k in SURF: model(k, name[k], name[k], mat(n), surface=sf)
    model('pilot', pi, pi, mat(pi), folder=pi, th=sp[pi]['lod_thresholds'], surface='default'); model('prop', q, q, mat(q), folder=q, th=sp[q]['lod_thresholds'], surface='wood'); model('spin', q + '_spin', ms, mat(q, n + '_spin'), th=sp[q]['lod_thresholds'], surface='wood')
    for k, x in (('pilot', pi), ('prop', q)): tri[k] = [int(live(m).sum()) for m in sp[x]['lods']]
    tri['spin'] = [len(read(os.path.join(d, x + '.smd'))[0]) for x in ms]; W = np.concatenate([sp[x]['lods'][0].V[np.unique(sp[x]['lods'][0].F)] for x in (n, pi)]); r = lambda v, k=3: (np.array(v, float) * S).round(k).tolist(); mz = getattr(mod, 'MUZZLES', None)
    rep['prop_hubs.json'][n] = r(mod.HUB); rep['planes.json'][n] = dict(models=models, spin=models['spin'], scale=S, hub=r(mod.HUB), eye=r(mod.EYE), muzzles=r(mz) if mz is not None else muzzles(sp[n]['lods'][0], np.array(mod.EYE) * S), hinges={k: r(mod.PIV[k]) for k in SURF}, surfaces={k: dict(model=models[k], offset=piv[k].tolist(), axis='y' if v[1] == 'pitch' else 'z', turn=v[1], max=v[2], plus=v[3]) for k, v in SURF.items()}, parked=mod.PARKED(S), bounds=[W.min(0).round(2).tolist(), W.max(0).round(2).tolist()], triangles=tri)
    base = os.path.dirname(os.path.abspath(BP.OUT)); [json.dump(v, open(os.path.join(base, p), 'w'), indent=1) for p, v in rep.items()]; print('%s done in %.0f s; triangles %s; discs %s' % (n, time.time() - t0, {k: v for k, v in tri.items()}, [(a, round(b, 1), round(c, 1), round(e, 1)) for a, b, c, e in layers]), flush=True)


def main(a):
    BP.OUT = os.environ.get('TW_OUT', BP.OUT); BP.ROOT = 'tw/ext'; names = [n for n in a if n in MODS] or list(MODS); base = os.path.dirname(os.path.abspath(BP.OUT)); rep = {}; used = set()
    if '--check' not in a:
        if base == PUB: sys.exit('TW_OUT is out/addon: its hubs would reach make_map.py unasked. Give it a staging folder of its own, e.g. out/planes/addon')
        for p in ('prop_hubs.json', 'planes.json'): f = os.path.join(base, p); rep[p] = json.load(open(f)) if os.path.exists(f) else {}
        for n in names: build(n, int(a[a.index('--tex') + 1]) if '--tex' in a else 0, rep)
        names = [n for n in MODS if n in rep['planes.json']]          # the list and the hubs hold every aircraft in this folder, so all are checked
    if check(names, used): sys.exit(1)
    if '--check' not in a: listing(base, used)
    publish(base) if '--publish' in a else print('prop_hubs.json was not copied to out/, where make_map.py reads it: add --publish when the new models go into the addon')


if __name__ == '__main__': main(sys.argv[1:])
