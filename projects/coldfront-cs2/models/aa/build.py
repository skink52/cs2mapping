"""Builds every model of the job from nothing into out/<model>/ (an addon-shaped tree: models/cf/<model>/, materials/models/cf/<model>/) and
writes parts.json. usage: python build.py [models ...] [--parts-only]. numpy, scipy, Pillow. AI-generated (Claude) for skink52."""
import os, sys, json, time
import numpy as np
from PIL import Image
import core, modelio
import aa_e, aa_w, tubes
from models import MODELS

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, 'out')
SWITCH = {4: [0, 45 / 16, 110 / 16, 240 / 16], 3: [0, 22 / 16, 62 / 16], 2: [0, 28 / 16]}          # modelio multiplies by 16: guns switch near 650 / 1,580 / 3,460 u at 1080p
r2 = lambda a: np.round(np.asarray(a, float), 2).tolist()


# ---------------------------------------------------------------- hulls: convex pieces round what is drawn in a region of the part
def kdop(P):
    """a convex piece of at most 26 corners round the points"""
    from scipy.spatial import ConvexHull
    d = np.array([(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if (x, y, z) != (0, 0, 0)], float); d /= np.linalg.norm(d, axis=1)[:, None]; Q = P[np.unique((P @ d.T).argmax(0))]; return Q[np.unique(ConvexHull(Q, qhull_options='QJ').vertices)]


def region(m, lo, hi): V = m.V[np.unique(m.F)]; return kdop(V[((V >= lo) & (V <= hi)).all(1)])


def sector(m, a0, a1, r0, z1=99):
    V = m.V[np.unique(m.F)]; a = np.degrees(np.arctan2(V[:, 1], V[:, 0])) % 360; r = np.hypot(V[:, 0], V[:, 1]); return kdop(V[(r > r0) & (V[:, 2] < z1) & (((a - a0) % 360) < (a1 - a0) % 360)])


B = 999
HULLS = {
    ('cf_aa_e', 'base'): lambda m: [region(m, (-18, -18, -B), (18, 18, B)), sector(m, 350, 10, 15), sector(m, 128, 148, 17), sector(m, 212, 232, 17), region(m, (-17, 26, 0), (13, B, B)), region(m, (-17, -B, 0), (13, -26, B))],
    ('cf_aa_e', 'mount'): lambda m: [region(m, (-22, -14, 0), (22, 14, 27)), region(m, (-18, 9.9, 21), (14.2, 14, 50)), region(m, (-18, -14, 21), (14.2, -9.9, 50)), region(m, (-B, 9, 18), (-28, 26, B)), region(m, (-B, -26, 18), (-28, -9, B)), region(m, (-32, 15.7, 20), (-19, B, B)), region(m, (-28, -B, 20), (-19, -14, B))],
    ('cf_aa_e', 'guns'): lambda m: [region(m, (-32, -8.3, -9), (20, 8.3, 6)), region(m, (19, -8.3, -8), (B, 8.3, 4)), region(m, (-14, 8.5, -14), (14, 13.5, 14)), region(m, (-14, -13.5, -14), (14, -8.5, 14)), region(m, (-8, -6, 5), (8, 6, 18))],
    ('cf_aa_e', 'belt'): lambda m: [region(m, (-B, 14, -B), (B, B, B)), region(m, (-B, -B, -B), (B, -14, B))],
    ('cf_aa_w', 'base'): lambda m: [region(m, (-18, -18, -B), (18, 18, B)), sector(m, 350, 10, 15), sector(m, 115, 135, 17), sector(m, 225, 245, 17), region(m, (-6, 17, 0), (6, B, B)), region(m, (-6, -B, 0), (6, -17, B))],
    ('cf_aa_w', 'mount'): lambda m: [region(m, (-22, -19, 0), (28, 19, 40)), region(m, (-12, 14, 26), (12, 20.1, 66)), region(m, (-12, -20.1, 26), (12, -14, 66)), region(m, (-30.5, 20.8, 27), (13, B, 47)), region(m, (-30.5, -B, 27), (13, -20.8, 47)), region(m, (-B, -9, 0), (-30, 9, B)), region(m, (-23.2, 12, 43), (-19.9, 21.2, B)), region(m, (-23.2, -21.2, 43), (-19.9, -12, B))],
    ('cf_aa_w', 'guns'): lambda m: [region(m, (-31, -14, -8), (23, 14, 9)), region(m, (22, -9, -3), (B, 9, 3)), region(m, (-8, -4, 7), (16, 4, 15))],
    ('cf_aa_w', 'belt'): lambda m: [region(m, (-B, 0, -B), (B, B, B)), region(m, (-B, -B, -B), (B, 0, B))],
    ('cf_aa_e', 'wreck'): lambda m: [region(m, (-22, -22, -B), (22, 22, 24)), sector(m, 350, 10, 15, 24), sector(m, 128, 148, 17, 24), sector(m, 212, 232, 17, 24), region(m, (-30, -30, 24), (30, 30, 80)), region(m, (-B, 36, 0), (B, B, 26)), region(m, (-17, -B, 0), (13, -26, 24))],
    ('cf_aa_w', 'wreck'): lambda m: [region(m, (-22, -22, -B), (22, 22, 24)), sector(m, 350, 10, 15, 24), sector(m, 115, 135, 17, 24), sector(m, 225, 245, 17, 24), region(m, (-42, -42, 24), (42, 42, 80)), region(m, (-60, 10, 14), (-20, 45, 50))],
    ('cf_rack', 'rack'): lambda m: [region(m, (-14, -27, 0), (14, 27, 9)), region(m, (-14, -27, 0), (2, 27, B))],
}


def hulls(name, part):
    m = core.lods(MODELS[name]['parts'][part])[0]
    if (name, part) in HULLS: return HULLS[name, part](m)
    if part in ('rocket', 'missile'): return [kdop(m.V)]
    z = tubes.BORE[MODELS[name]['key']]; return [region(m, (-B, -3.4, z - 2.4), (B, 3.4, B)), region(m, (-12.5, -1.6, -B), (16.5, 1.6, z - 1.0))]


# ---------------------------------------------------------------- parts.json
def points(name):
    if name in ('cf_aa_w', 'cf_aa_e'):
        a = {'cf_aa_w': aa_w, 'cf_aa_e': aa_e}[name]; w = name == 'cf_aa_w'; st = -74.0 if w else -68.0
        return dict(trunnion=[0, 0, a.TZ], elevation=[-5, 85], traverse=360, muzzle=[a.MUZZLE, 0, 0], muzzles=[[a.MUZZLE, a.GY, 0], [a.MUZZLE, -a.GY, 0]], sight_eye=list(a.EYE), sight_centre=[4.2 if w else 0.4, 0, 24], case_ejection=[[-12.2 if w else -13.2, s * a.GY, -6.6 if w else -6.4] for s in (1, -1)],
                    seat=[st, 0, 0], seat_cushions=[[-40.5, 0, 26]] if w else [[-35, 17, 33.8], [-35, -17, 33.8]], handwheels=[[-14.6, 18.2, 40], [-14.6, -18.2, 40]] if w else [[-23.2, 21.3, 43.6], [-26.4, 26.6, 39.4], [-23.2, -23.4, 41]],
                    exhaust=[[25.4, 6.4, 38.8]] if w else [], frames='muzzle, sight and case points: the guns part (origin on the trunnions); seat (where the script stands the gunner), cushions, handwheels, exhaust: the mount part at yaw 0',
                    script_layout_models=dict(trunnion=[0, 0, a.TZ], muzzle=[a.MUZZLE], seat=[st, 0]))
    if name == 'cf_rack':
        o = {}
        for n, D in MODELS.items():
            if 'key' in D:
                o[n] = []
                for i in range(4):
                    t, R_ = tubes.slot_pose(D['key'], i); f, l, u = R_.T; o[n].append(dict(origin=r2(t), angles=r2([-np.degrees(np.arcsin(f[2])), np.degrees(np.arctan2(f[1], f[0])), np.degrees(np.arctan2(l[2], u[2]))])))
        return dict(slots=o, frames='origin and QAngle (pitch, yaw, roll) of the racked model in the rack frame', front=[1, 0, 0])
    k = MODELS[name]['key']; z = tubes.BORE[k]; f, b = tubes.FRONT[k], tubes.REAR[k]; at = k.startswith('at')
    eye = dict(at_w=[-2.6, 1.5, 8.35], at_e=[-13.0, 2.25, 7.45], msl_w=[-6.6, 1.78, 8.75], msl_e=[-3.0, 1.65, 8.8])[k]
    return dict(grip=[0, 0, 0], muzzle=[f, 0, z], exhaust=[b, 0, z], sight_eye=eye, round_in_tube=[tubes.SEAT[k], 0, z] if at else [r2(f - 1.5 - (27.0 if k == 'msl_w' else 28.0)), 0, z], round_exhaust=[dict(at_w=-10.3, at_e=-12.8, msl_w=-27.0, msl_e=-28.0)[k], 0, 0], frames='launcher points: tube part (origin in the fist on the grip); round_exhaust: the rocket / missile part')


def describe(names):
    J = dict(units='Source units, z up, forward +x, left +y', normal_maps='OpenGL (+Y up), as modelio.py writes them', models={})
    for n in names:
        D = MODELS[n]; P = {}
        for p, q in D['parts'].items():
            L = core.lods(q); lo, hi = L[0].bounds()
            P[p] = dict(model='models/cf/%s/%s_%s.vmdl' % (n, n, p), parent=dict(base=None, mount='base', guns='mount', belt='guns').get(p), pivot=list(q['pivot']), moves=dict(mount='yaw about z', guns='pitch about y, after the mount\'s yaw', belt='with guns').get(p, 'fixed' if p in ('base', 'wreck', 'rack') else 'free'),
                        triangles=[len(m.F) for m in L], bounds=[r2(lo), r2(hi)], material='%s_%s' % (n, q['tex']), texture=D['tex'][q['tex']], hulls=[dict(points=len(h), bounds=[r2(h.min(0)), r2(h.max(0))]) for h in hulls(n, p)])
        J['models'][n] = dict(units_per_metre=D['u_per_m'], points=points(n), parts=P)
    return J


# ---------------------------------------------------------------- writing
def write_maps(job):
    """one atlas: bake (or take from the cache), write its PNGs and .vmat"""
    n, t = job; a = core.atlas(MODELS[n], t); out = os.path.join(OUT, n); rel = 'materials/models/cf/%s' % n; d = os.path.join(out, rel); os.makedirs(d, exist_ok=True); b = a['maps']; tex = {}
    for key, v in (('color', b['color']), ('normal', b['normal'] * 0.5 + 0.5), ('rough', b['rough']), ('metal', b['metal']), ('ao', b['ao'])):
        im = Image.fromarray(modelio.to8(v))
        if key == 'ao': im = im.resize((im.size[0] // 2,) * 2, Image.LANCZOS)
        im.save(os.path.join(d, '%s_%s_%s.png' % (n, t, key)), compress_level=5); tex[key] = '%s/%s_%s_%s.png' % (rel, n, t, key)
    modelio.write_vmat(out, '%s/%s_%s.vmat' % (rel, n, t), tex, comment='mg_coldfront %s %s (made in code, AI-generated)' % (n, t)); return n, t, a['uv'], round(float(a['density']), 1)


def write_model(n, uv):
    D = MODELS[n]; rel = 'models/cf/%s' % n; d = os.path.join(OUT, n, rel); os.makedirs(d, exist_ok=True)
    for p, q in D['parts'].items():
        L = core.lods(q); mat = '%s_%s' % (n, q['tex']); names = []
        for l, m in enumerate(L): nm = '%s_%s_lod%d' % (n, p, l); write_smd(os.path.join(d, nm + '.smd'), m, uv[q['tex']][p][l], mat); names.append(nm)
        hn = []
        for i, h in enumerate(hulls(n, p)): nm = '%s_%s_hull%d' % (n, p, i); modelio.write_hull_smd(os.path.join(d, nm + '.smd'), [h]); hn.append(nm)
        static = p in ('base', 'wreck', 'rack')
        txt = modelio.vmdl_text('%s_%s' % (n, p), rel, names, [(mat + '.vmat', 'materials/models/cf/%s/%s.vmat' % (n, mat))], hn, surface='wood' if n == 'cf_rack' else 'metal', lod_thresholds=SWITCH[len(L)], archetype='static_prop_model' if static else '', entity='prop_static' if static else 'prop_dynamic')
        open(os.path.join(d, '%s_%s.vmdl' % (n, p)), 'w', newline='\n').write(txt)


def write_smd(path, m, uv, mat):
    """modelio.write_smd, vectorised (same axes: x, y, z is written as y, -x, z)"""
    i = m.F.ravel(); V, N, T = m.V[i], m.N[i], uv[i]; A = np.column_stack([V[:, 1], -V[:, 0], V[:, 2], N[:, 1], -N[:, 0], N[:, 2], T[:, 0], 1 - T[:, 1]]); f = '0 %.4f %.4f %.4f %.4f %.4f %.4f %.5f %.5f'; L = [f % tuple(r) for r in A.tolist()]
    open(path, 'w', newline='\n').write('version 1\nnodes\n0 "root" -1\nend\nskeleton\ntime 0\n0 0 0 0 0 0 0\nend\ntriangles\n' + ''.join('%s\n%s\n%s\n%s\n' % (mat, L[k], L[k + 1], L[k + 2]) for k in range(0, len(L), 3)) + 'end\n')


def main(a):
    t0 = time.time(); names = [n for n in a if n in MODELS] or list(MODELS); J = describe(list(MODELS))
    if '--parts-only' not in a:
        import multiprocessing as mp
        jobs = sorted(((n, t) for n in names for t in MODELS[n]['tex']), key=lambda j: -MODELS[j[0]]['tex'][j[1]]); uv = {n: {} for n in names}; dens = {}
        with mp.get_context('spawn').Pool(min(4, os.cpu_count() or 1)) as p:
            for n, t, u, d in p.imap_unordered(write_maps, jobs): uv[n][t] = u; dens['%s_%s' % (n, t)] = d; print('%-22s %5.1f px/u  %4.0f s' % (n + ' ' + t, d, time.time() - t0), flush=True)
        for n in names: write_model(n, uv[n])
        J['texels_per_unit'] = dict(sorted(dens.items()))
    elif os.path.exists(os.path.join(HERE, 'parts.json')): J['texels_per_unit'] = json.load(open(os.path.join(HERE, 'parts.json'))).get('texels_per_unit', {})
    open(os.path.join(HERE, 'parts.json'), 'w', newline='\n').write(json.dumps(J, indent=1) + '\n'); print('done in %.0f s' % (time.time() - t0))


if __name__ == '__main__': main(sys.argv[1:])
