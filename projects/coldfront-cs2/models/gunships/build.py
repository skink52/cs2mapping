"""Builds both gunships from nothing: python build.py [w|e] [--size 2048]
-> out/cf_gunship_<w|e>/ : one SMD per part, body group and LOD, hull SMDs, .vmdl, .vmat, PNG textures; parts.json beside this file.
numpy, scipy, Pillow. Deterministic. Rendered in software only: nothing here has been compiled or seen in CS2."""
import sys, os, json, time, pickle
from concurrent.futures import ProcessPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
import gs_air
import numpy as np
from PIL import Image
import geo, modelio, gs_mat, guns, station, wreck, west, east

AIR = dict(w=west, e=east); OUT = os.path.join(HERE, 'out'); CACHE = os.path.join(HERE, 'cache'); REL = 'models/cf/gunship'; EYE = [20.0, 95.0, -60.0]
PORT_ORDER = ('g25', 'g40', 'g105'); GUNNAME = dict(g25='gun_25', g40='gun_40', g105='gun_105')
GROUPS = {'body': dict(wing_l=dict(intact=['wing_l'], lost=['stub_l'])), 'prop': dict(state=dict(blades=['blades'], disc=['disc'])), 'gunner_station': dict(struts=dict(on=['struts'], off=[]))}
WR = ('wreck_tail', 'wreck_wing', 'wreck_engine')


# ---------------------------------------------------------------- meshes
def lodset(k, *targets, drop=1.0, eye=None):
    """one mesh per target triangle count, LOD0 included: the simplifying tolerance is searched"""
    out = []
    for l, tg in enumerate(targets):
        lo, hi = .02, 40.0
        for _ in range(9):
            t = np.sqrt(lo * hi); n = len(k.mesh_count(l, t, drop)) if eye is None else len(facing(k.mesh(l, t, drop)).F); lo, hi = (t, hi) if n > tg else (lo, t)
        out.append(k.mesh(l, hi, drop) if eye is None else facing(k.mesh(l, hi, drop)))
    return out


def facing(m, tol=.06):
    """keep the faces that can be seen from the origin (the gunner's eye never leaves it)"""
    T = m.V[m.F]; n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); c = T.mean(1); k = -(n * c).sum(1) > -tol * np.linalg.norm(n, axis=1) * np.linalg.norm(c, axis=1); m.F, m.FC, m.FP, m.G, m.I = m.F[k], m.FC[k], m.FP[k], m.G[k], m.I[k]; return m


def models(s, which):
    A = AIR[s]
    if which == 'body': return {'body': (lodset(A.body(), 7150, 4000, 1620), None)}
    if which == 'parts': return dict([('prop', (lodset(A.the_prop(), 660, 360, 220), None))] + [(GUNNAME[g], (lodset(guns.gun(s, g)[0], 800 if g == 'g25' else 430, 280, 120, drop=.45), None)) for g in PORT_ORDER])
    if which == 'station': return {'gunner_station': (lodset(station.build(s), 3480, eye=1), None)}
    r = {}
    for n in WR:
        k, T = wreck.MAKE[n](A, s); l = lodset(k, 4600, 2000, 660)
        for m in l: m.V = m.V * wreck.WRECK_K
        for c in l[0].charts: c['w'] *= wreck.WRECK_K; c['h'] *= wreck.WRECK_K; c['k'] = c.get('k', 1.0) * wreck.WRECK_K
        r[n] = (l, T)
    return r


def undo(T, K):
    R, t = T; return lambda P, N: (((P / K - t) @ R).astype(np.float32), (N @ R).astype(np.float32))


# ---------------------------------------------------------------- one texture set and the meshes on it
def job(a):
    s, which, size = a; t0 = time.time(); A = AIR[s]; pt = gs_mat.Paint(A, s); M = models(s, which); L = [v[0] for v in M.values()]; kw = {}; sh = pt.shaders()
    if which == 'body': kw = dict(res=4.0, scales=(6, 12, 24, 48), skins=[lambda o, c: pt.damage(o, c, 1), lambda o, c: pt.damage(o, c, 2)])
    elif which == 'parts': kw = dict(res=.6, scales=(1.5, 3, 6)); size //= 2
    elif which == 'station': kw = dict(res=1.0, scales=(2, 4, 8, 16), gutter=6)
    else: K = wreck.WRECK_K; kw = dict(res=2.4, scales=(4, 9, 18, 36), undo=[undo(v[1], K) for v in M.values()], grounds=[0.0] * 3); sh = pt.wreck_shaders(K)
    B, uv = gs_mat.bake_set(L, sh, size, **kw); r = dict(models=M, uv=dict(zip(M, uv)), tex={k: (v if k in ('density', 'fill') else v) for k, v in B.items()}, side=s, which=which, size=size)
    if which == 'parts':
        D, du = gs_mat.bake_set([L[0]], sh, size // 2, res=4, atlas='disc'); D['alpha_blend'] = D['metal'].copy(); D['metal'] = np.zeros_like(D['metal']); r['disc'] = D
        for q, m in enumerate(L[0]): f = m.G == 'disc'; v = np.unique(m.F[f]); r['uv']['prop'][q][v] = du[0][q][v]
    write(r); os.makedirs(CACHE, exist_ok=True); pickle.dump(r, open(os.path.join(CACHE, '%s_%s.pkl' % (s, which)), 'wb'), 4)
    return s, which, {n: [len(m.F) for m in v[0]] for n, v in M.items()}, B['density'], float(B['fill']), time.time() - t0


# ---------------------------------------------------------------- files
def sub(m, uv, keep):
    v = np.unique(m.F[keep]); mp = np.full(len(m.V), -1); mp[v] = np.arange(len(v)); q = geo.Mesh(); q.V, q.N, q.T, q.F = m.V[v], m.N[v], m.T[v], mp[m.F[keep]]; return q, uv[v]


def png(d, name, a, normal=False): Image.fromarray((np.clip(a * .5 + .5 if normal else a, 0, 1) * 255 + .5).astype(np.uint8)).save(os.path.join(d, name + '.png'), compress_level=5)


def vmat(path, rel, tex, set_='', alpha=False, com=''):
    f = lambda q: '%s/%s_%s.png' % (rel, tex, q); L = ['// ' + com, '', 'Layer0', '{', '\tshader "csgo_complex.vfx"', '', '\tF_SPECULAR 1']
    if alpha: L += ['\tF_TRANSLUCENT 1', '\tTextureTranslucency "%s"' % f('alpha')]
    else: L += ['\tF_METALNESS_TEXTURE 1', '\tTextureMetalness "%s"' % f('metal' + set_)]
    L += ['\tg_flAmbientOcclusionDirectDiffuse "0.000"', '\tg_flAmbientOcclusionDirectSpecular "0.000"', '\tTextureAmbientOcclusion "%s"' % f('ao'), '\tg_flModelTintAmount "1.000"', '\tg_vColorTint "[1.000000 1.000000 1.000000 0.000000]"', '\tTextureColor "%s"' % f('color' + set_), '\tg_bFogEnabled "1"', '\tTextureNormal "%s"' % f('normal'), '\tTextureRoughness "%s"' % f('rough' + set_), '}']
    open(path, 'w', newline='\n').write('\n'.join(L) + '\n')


def write(r):
    s, which, B = r['side'], r['which'], r['tex']; name = 'cf_gunship_' + s; d = os.path.join(OUT, name); os.makedirs(d, exist_ok=True); rel = REL + '/' + name; tex = '%s_%s' % (name, which)
    sets = [''] + [str(j) for j in (1, 2) if 'color%d' % j in B]
    for x in sets:
        for q in ('color', 'rough', 'metal'): png(d, '%s_%s%s' % (tex, q, x), B[q + x])
        vmat(os.path.join(d, tex + x + '.vmat'), rel, tex, x, com='%s, generated by build.py' % tex)
    png(d, tex + '_normal', B['normal'], True); png(d, tex + '_ao', B['ao'])
    if 'disc' in r:
        D = r['disc']; t2 = name + '_disc'; png(d, t2 + '_color', D['color']); png(d, t2 + '_rough', D['rough']); png(d, t2 + '_ao', D['ao'] * 0 + 1); png(d, t2 + '_normal', D['normal'] * 0 + [0, 0, 1], True); png(d, t2 + '_alpha', D['alpha_blend']); vmat(os.path.join(d, t2 + '.vmat'), rel, t2, alpha=True, com='propeller at speed')
    for n, (lods, T) in r['models'].items():
        hull = [];
        for i, h in enumerate(hulls(n, r)): modelio.write_hull_smd(os.path.join(d, '%s_hull%d.smd' % (n, i)), [h]); hull.append('%s_hull%d' % (n, i))
        vmdl(d, rel, name, n, r, hull, sets, tex)


def vmdl(d, rel, name, n, r, hull, sets, tex):
    lods = r['models'][n][0]; gr = GROUPS.get(n, {}); tagged = sorted({t for g in gr.values() for c in g.values() for t in c}); meshes = []; byL = [[] for _ in lods]; has = {t: [] for t in tagged}
    for l, m in enumerate(lods):
        for t in [None] + tagged:
            keep = ~np.isin(m.G, tagged) if t is None else m.G == t
            if not keep.any(): continue
            q, uv = sub(m, r['uv'][n][l], keep); mn = '%s%s_lod%d' % (n, '_' + t if t else '', l); modelio.write_smd(os.path.join(d, mn + '.smd'), q, uv, 'disc' if t == 'disc' else 'main'); meshes.append(mn); byL[l].append(mn)
            if t: has[t].append(mn)
    A = []; q = lambda x: '"%s"' % x; lst = lambda a: '[ ' + ', '.join(q(x) for x in a) + ' ]'
    rm = lambda x: '[ { from = "main" to = "%s/%s%s.vmat" }, { from = "disc" to = "%s/%s_disc.vmat" } ]' % (rel, tex, x, rel, name)
    A.append('{ _class = "MaterialGroupList" children = [ { _class = "DefaultMaterialGroup" remaps = %s use_global_default = false global_default_material = "" }%s ] }' % (rm(''), ''.join(', { _class = "MaterialGroup" name = "damage%s" remaps = %s }' % (x, rm(x)) for x in sets[1:])))
    A.append('{ _class = "RenderMeshList" children = [ %s ] }' % ', '.join('{ _class = "RenderMeshFile" name = "%s" filename = "%s/%s.smd" import_scale = 1.0 import_filter = { exclude_by_default = false exception_list = [  ] } }' % (m, rel, m) for m in meshes))
    if len(lods) > 1: A.append('{ _class = "LODGroupList" children = [ %s ] }' % ', '.join('{ _class = "LODGroup" mesh_references = [ %s ] switch_threshold = %.1f }' % (', '.join('{ mesh_name = "%s" copy_and_simplify = false }' % m for m in b), LOD_AT[l]) for l, b in enumerate(byL)))
    if gr: A.append('{ _class = "BodyGroupList" children = [ %s ] }' % ', '.join('{ _class = "BodyGroup" name = "%s" hidden_in_tools = false children = [ %s ] }' % (g, ', '.join('{ _class = "BodyGroupChoice" name = "%s" meshes = %s }' % (c, lst([m for t in ts for m in has[t]])) for c, ts in cs.items())) for g, cs in gr.items()))
    if hull: A.append('{ _class = "PhysicsShapeList" children = [ %s ] leave_body_collision_unmodified = false body_order = "default" }' % ', '.join('{ _class = "PhysicsHullFile" name = "%s" parent_bone = "" surface_prop = "metal" collision_prop = "default" tool_material = "" recenter_on_parent_bone = false offset_origin = [ 0.0, 0.0, 0.0 ] offset_angles = [ 0.0, 0.0, 0.0 ] filename = "%s/%s.smd" import_scale = 1.0 faceMergeAngle = 10.0 maxHullVertices = 0 import_mode = "SingleHull" small_element_threshold = 0.0 thin_element_threshold = 0.0 optimization_algorithm = "QEM" disable_region_svm = false import_filter = { exclude_by_default = false exception_list = [  ] } }' % (h, rel, h) for h in hull))
    dyn = not n.startswith('wreck')
    open(os.path.join(d, '%s_%s.vmdl' % (name, n)), 'w', newline='\n').write('<!-- kv3 encoding:text:version{e21c7f3c-8a33-41c5-9977-a76d3a32aa0d} format:modeldoc41:version{12fc9d44-453a-4ae4-b4d9-7e2ac0bbd4e0} -->\n{\n\trootNode = { _class = "RootNode" children = [\n\t\t' + ',\n\t\t'.join(A) + '\n\t] model_archetype = "%s" primary_associated_entity = "%s" document_sub_type = "ModelDocSubType_None" }\n}\n' % (('animated_model', 'prop_dynamic') if dyn else ('static_prop_model', 'prop_dynamic')))


LOD_AT = (0.0, 320.0, 900.0)


# ---------------------------------------------------------------- hulls: convex pieces cut from LOD0 (thinned to their hull corners)
def hulls(n, r):
    from scipy.spatial import ConvexHull
    m = r['models'][n][0][0]; kinds = np.array([p.get('kind', '') for p in m.parts]); fk = kinds[m.FP]; pts = lambda k, f=None: m.V[np.unique(m.F[np.isin(fk, k) & (np.ones(len(m.F), bool) if f is None else f(m.V[m.F].mean(1)))])]
    def cut(P, ax, n_):
        e = np.linspace(P[:, ax].min(), P[:, ax].max(), n_ + 1); o = (e[-1] - e[0]) * .03; return [P[(P[:, ax] >= a - o) & (P[:, ax] <= b + o)] for a, b in zip(e[:-1], e[1:])]
    if n == 'body': raw = cut(pts(['fus'], lambda c: np.hypot(c[:, 1], c[:, 2]) < 90), 0, 4) + [pts(['wing'], lambda c, s=s: c[:, 1] * s > 0) for s in (1, -1)] + [pts(['tail']), pts(['fin'])] + [pts(['nac'], lambda c, a=a: np.abs(c[:, 1] - a[1]) < 30) for a in AIR[r['side']].INFO['props']]
    elif n == 'wreck_tail': raw = cut(pts(['fus', 'in'], lambda c: c[:, 2] < 1e9), 0, 3) + [pts(['fin']), pts(['tail'])]
    elif n == 'wreck_wing': raw = cut(pts(['wing']), 0, 4)
    elif n == 'wreck_engine': raw = cut(pts(['nac', 'in']), 0, 2) + [pts(['chunk'])]
    else: return []
    out = []
    for P in raw:
        if len(P) < 4: continue
        h = P[ConvexHull(P).vertices]
        if len(h) > 32:                                                                          # keep the corners that matter
            D = np.array([[np.cos(a) * np.cos(b), np.sin(a) * np.cos(b), np.sin(b)] for b in np.radians((-90, -50, -15, 15, 50, 90)) for a in np.radians(np.arange(0, 360, 45) + 11)]); h = h[np.unique((h @ D.T).argmax(0))]
        out.append(h)
    return out


# ---------------------------------------------------------------- the contract
def describe(s):
    A = AIR[s]; I = A.INFO; R = {w: pickle.load(open(os.path.join(CACHE, '%s_%s.pkl' % (s, w)), 'rb')) for w in ('body', 'parts', 'station', 'wreck')}; f = lambda v: [round(float(x), 2) for x in v]; name = 'cf_gunship_' + s; P = {}
    for w, r in R.items():
        for n, (l, T) in r['models'].items():
            m = l[0]; gr = GROUPS.get(n, {}); tris = [len(q.F) for q in l]; P[n] = dict(model='%s/%s/%s_%s.vmdl' % (REL, name, name, n), triangles_lod=tris, bounds=[f(m.V.min(0)), f(m.V.max(0))], materials=['%s_%s' % (name, w)] + (['%s_disc' % name] if n == 'prop' else []), hull_pieces=len(hulls(n, r)))
            if gr: P[n]['body_groups'] = {g: list(c) for g, c in gr.items()}; P[n]['triangles_by_group_lod0'] = {t or 'base': int((m.G == t).sum()) for t in sorted(set(m.G.tolist()))}
    E1 = max(I['props'], key=lambda q: q[1]); w = I['ports']; g_ = lambda k: guns.gun(s, k)[1]
    P['body'].update(parent=None, skins=['clean', 'damage1 (half the hit points)', 'damage2 (a quarter left)']); P['prop'].update(parent='body', pivots=[f(q) for q in I['props']], axis='+x', note='4 instances; spin about +x, clockwise seen from behind; group state: blades when slow, disc at speed')
    for k in PORT_ORDER: P[GUNNAME[k]].update(parent='body', pivot=f(I['pivots'][k]), rest_angles=[0, 90, 0], muzzle=f(g_(k)), sweep_deg=dict(guns.SWEEP))
    P['gunner_station'].update(parent='body', pivot=EYE, note='origin = the eye; one-sided, draw it for the gunner only'); P['gunner_station']['muzzles_from_eye'] = station.build(s).muz
    for n in WR: P[n].update(parent=None, scale_over_flying=wreck.WRECK_K, note='origin on the ground; +x = the way it slid')
    T = lambda n, l: P[n]['triangles_lod'][min(l, len(P[n]['triangles_lod']) - 1)]; tot = []
    for l in range(3):
        b = T('body', l) - (P['body']['triangles_by_group_lod0'].get('stub_l', 0) if l == 0 else 0); tot.append(b + 4 * max_state(R['parts'], l) + sum(T(GUNNAME[k], l) for k in PORT_ORDER) + (T('gunner_station', 0) if l == 0 else 0))
    x0 = -10 if s == 'w' else 3
    return dict(span=955.0, units_per_metre=round(I['scale'], 3), parts=P, flying_triangles_lod=tot, wreck_triangles_lod=[sum(T(n, l) for n in WR) for l in range(3)],
                points=dict(gunner_eye=EYE, engine_fire=f((E1[0] - 60, E1[1], E1[2] + 6)), engine_fire_2=f((I['props'][0][0] - 60, I['props'][0][1], I['props'][0][2] + 6)), smoke=f((E1[0] - 172, E1[1], E1[2] - 12)), exhausts=[f((x0 + (q[0] - A.PROP_X), q[1], q[2] - 14)) for q in I['props']], flares=[[x, q * y, z] for x, y, z in (((30.0, 65.0, -40.0), (-6.0, 65.0, -40.0)) if s == 'w' else ((118.0, 59.0, 23.0), (60.0, 59.0, 23.0), (-128.0, 57.0, 23.0))) for q in (1, -1)], wing_break=f((26 if s == 'w' else 40, gs_air.CUT, 53 if s == 'w' else 47)), lamp_left_tip=f((46 if s == 'w' else 60, 477, 60 if s == 'w' else 32)), lamp_right_tip=f((46 if s == 'w' else 60, -477, 60 if s == 'w' else 32))))


def max_state(r, l): m = r['models']['prop'][0][l]; b, d = int((m.G == 'blades').sum()), int((m.G == 'disc').sum()); return len(m.F) - min(b, d)


def main(a):
    t0 = time.time(); S = [x for x in a if x in ('w', 'e')] or ['w', 'e']; W = [x for x in a if x in ('body', 'parts', 'station', 'wreck')] or ['body', 'wreck', 'station', 'parts']; size = int(a[a.index('--size') + 1]) if '--size' in a else 2048
    with ProcessPoolExecutor(int(os.environ.get('GS_JOBS', min(4, os.cpu_count() or 1)))) as ex:
        for r in ex.map(job, [(s, w, size) for w in W for s in S]): print('%s %-8s %s  %.2f px/u, %.0f %% filled, %.0f s' % (r[0], r[1], r[2], r[3], 100 * r[4], r[5]), flush=True)
    if all(os.path.exists(os.path.join(CACHE, '%s_%s.pkl' % (s, w))) for s in 'we' for w in ('body', 'parts', 'station', 'wreck')):
        J = {'cf_gunship_' + s: describe(s) for s in 'we'}; J['_about'] = 'units: game units, +x nose, +y left, +z up; pivots in the parent frame; angles pitch yaw roll. Generated by build.py'; json.dump(J, open(os.path.join(HERE, 'parts.json'), 'w', newline='\n'), indent=1); print({k: (v['flying_triangles_lod'], v['wreck_triangles_lod']) for k, v in J.items() if k[0] == 'c'})
    print('%.0f s' % (time.time() - t0))


if __name__ == '__main__': main(sys.argv[1:])
