"""Builds the briefing room's own furniture (p_room.py) as deployable files: models/tw/rk_*, their atlases, the rifles' world materials, all with the fog-free "room" skin. AI-generated (Claude) for skink52.
usage: python tools/build_room.py [--out out/pt24/room/addon] [--only name,name] [--size n] [--stage]
  --only: these atlases or models (whole atlases are built, a model shares its picture); --size: a smaller atlas for a quick look; --meshes: shapes only (no pictures), for the checks; --stage: copy everything to out/addon too and write the deploy list out/step44/deploy_files.txt
Level: files only, nothing compiled."""
import argparse, os, re, shutil, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE); sys.path.insert(0, HERE)
import bake, build_prop, modelio, tw_kit as T, p_room as R, build_step32 as S32      # noqa: E402
LOD_T = [0.0, 1.1, 3.0, 8.0]      # modelio multiplies by 16: about 260, 700 and 1,900 u at 1080p
LIFT = 1.1      # the room is lamplit: a tenth lighter than the same timber and cloth outside
KIT = 'materials/models/tw/kit'; GT = 'materials/models/weapons/ww1/%s/%s'


class Mesh:
    pass


def both(m, uv, x):
    """the kit's mesh with the rifles' put after it: (mesh, uv, is-rifle)"""
    q = Mesh(); q.V, q.N, q.F = np.vstack([m.V, x[0]]), np.vstack([m.N, x[1]]), np.vstack([m.F, x[3] + len(m.V)]); return q, np.vstack([uv, x[2]]), np.r_[np.zeros(len(m.F), bool), np.ones(len(x[3]), bool)]


def room_skin(out, rel):
    p = os.path.join(out, *rel.split('/')); t, mats = S32.room_group(open(p, encoding='utf-8').read(), rel); open(p, 'w', encoding='utf-8', newline='\n').write(t); return mats


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('--out', default=os.path.join(PROJ, 'out', 'pt24', 'room', 'addon')); ap.add_argument('--only', default=''); ap.add_argument('--size', type=int); ap.add_argument('--stage', action='store_true'); ap.add_argument('--meshes', action='store_true'); a = ap.parse_args()
    tab = R.table(); only = set(filter(None, a.only.split(','))); done = []; w = set()
    for at, names in R.MEMBERS.items():
        if only and at not in only and not only & set(names): continue
        sp = [(n, tab[n]()) for n in names]; size = a.size or R.ATLAS[at]; vm = '%s/%s.vmat' % (KIT, at)
        if a.meshes: k = [c for _, q in sp for c in q['lods'][0].charts]; _, r = bake.pack(k, size, .8); i = np.cumsum([0] + [len(q['lods'][0].charts) for _, q in sp]); rects = {n: r[i[j]:i[j + 1]] for j, (n, _) in enumerate(sp)}; tx = {q: '%s/%s_%s.png' % (KIT, at, q) for q in ('color', 'normal', 'rough', 'metal', 'ao')}
        else: b, rects = T.shared(at, sp, size); b = dict(b, color=np.clip(b['color'] * LIFT, 0, 1)); tx = modelio.write_textures(a.out, KIT, at, b, metal=True)
        modelio.write_vmat(a.out, vm, tx, comment='briefing room, %s (procedural, AI-generated)' % at)
        for n, s in sp:
            rel = 'models/tw/%s' % n; os.makedirs(os.path.join(a.out, *rel.split('/')), exist_ok=True); g = s.get('gun'); rm = [(at + '.vmat', vm)] + ([('rifle_%s.vmat' % g, '%s/rifle_%s.vmat' % (KIT, g))] if g else []); ms, tr = [], []
            for i, m in enumerate(s['lods']):
                uv = bake.atlas_uv(m, rects[n], size); ms.append('%s_lod%d' % (n, i)); q, uv, k = both(m, uv, s['extra'][i]) if g else (m, uv, np.zeros(len(m.F), bool)); build_prop.write_multi_smd(os.path.join(a.out, *rel.split('/'), ms[-1] + '.smd'), q, uv, [(at, ~k)] + ([('rifle_' + g, k)] if g else [])); tr.append(len(q.F))
            open(os.path.join(a.out, *rel.split('/'), n + '.vmdl'), 'w', newline='\n').write(modelio.vmdl_text(n, rel, ms, rm, [], surface=s['surface'], lod_thresholds=LOD_T)); lo, hi = s['lods'][0].bounds(); print('%-20s tris %s  box %s %s' % (n, tr, lo.round(1).tolist(), hi.round(1).tolist()), flush=True)
            if g and g not in w:
                w.add(g); u = GT % (R.GUN[g], R.GUN[g]); tx = {k: '%s_%s.png' % (u, k) for k in ('color', 'normal', 'rough', 'metal', 'ao')}; modelio.write_vmat(a.out, '%s/rifle_%s.vmat' % (KIT, g), tx, comment='the %s in the world (racks, tables); its own pictures' % R.GUN[g])
            for v in room_skin(a.out, '%s/%s.vmdl' % (rel, n)): t = open(os.path.join(a.out, *v.split('/')), encoding='utf-8').read(); open(os.path.join(a.out, *(v[:-5] + '_room.vmat').split('/')), 'w', encoding='utf-8', newline='\n').write(S32.room_mat(t, v).replace('build_step32', 'build_room'))
            done.append(n)
    if not only and not a.meshes: import room_board; b = os.path.join(a.out, 'materials', 'tw', 'briefing_banner_color.png'); os.makedirs(os.path.dirname(b), exist_ok=True); room_board.picture().save(b)      # the big board
    if a.stage:
        L = sorted(os.path.relpath(os.path.join(d, f), a.out).replace(os.sep, '/') for d, _, fs in os.walk(a.out) for f in fs); miss = []
        for r in L:
            q = os.path.join(a.out, *r.split('/')); d = os.path.join(PROJ, 'out', 'addon', *r.split('/')); os.makedirs(os.path.dirname(d), exist_ok=True); shutil.copyfile(q, d)
        for r in L:
            if r.endswith(('.vmdl', '.vmat')): miss += ['%s -> %s' % (r, q) for q in re.findall(r'"((?:materials|models)/[^"]+\.(?:vmat|png|smd))"', open(os.path.join(a.out, *r.split('/')), encoding='utf-8').read()) if not os.path.isfile(os.path.join(PROJ, 'out', 'addon', *q.split('/')))]
        e = os.path.relpath(a.out, PROJ).replace(os.sep, '/'); d = os.path.join(PROJ, 'out', 'step44'); os.makedirs(d, exist_ok=True); open(os.path.join(d, 'deploy_files.txt'), 'w', encoding='utf-8', newline='\n').write('# 24 Dec 2026: the briefing room\'s furniture, arms racks and big board; tools/build_room.py\n' + ''.join('%s <- %s/%s\n' % (r, e, r) for r in L)); print('%d files staged; missing references: %s' % (len(L), miss or 'none'))
        if miss: return 1
    print('%d models' % len(done))


if __name__ == '__main__': sys.exit(main())
