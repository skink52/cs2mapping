"""The makeshift trench signs as deployable files (24 Dec 2026), staged in out/step41/addon and out/addon, with the deploy list out/step41/deploy_files.txt.
usage: python tools/build_step41.py [--only name,name] [--out <root, default out/>]        about 8 minutes on the processor; nothing written outside out/
  signs_gb / signs_de       one 2048 atlas a side: materials/models/tw/signs/<side>.vmat, and <side>_room.vmat (no fog) for the hung boards tk_sign_*, which had a "room" skin before
  sign_*, tk_sign_*.vmdl    tools/p_signs.py: three levels of detail, two or three collision boxes (boards, post) for the standing ones, none for the hung ones. Every old model path is kept, the new names are p_signs.NEW
Run it after build_step28.py, build_step32.py and add_hulls.py: those stage the first versions of the same models. The old materials/models/tw/sign_* textures are not used any more (tools/clean_stale.py finds them).
Level: files only, nothing compiled. AI-generated (Claude) for skink52."""
import argparse, os, re, shutil, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE); sys.path.insert(0, HERE)
import bake, build_prop, modelio, p_signs as P                  # noqa: E402
from build_step32 import room_group, room_mat                   # noqa: E402
LODS = [0.0, 16.0, 44.0]      # x 16 (modelio.LOD_SCALE)


def bake_side(side, names, size):
    """one atlas: every sign shaded by itself, laid into its own part. Returns (textures, {name: (meshes, uvs, kit)})"""
    M = {n: [P.build(n, q) for q in (0, 1, 2)] for n in names}; charts = []; at = {}
    for n in names: c = M[n][0][0].charts; at[n] = (len(charts), len(charts) + len(c)); charts += c
    d, rects = bake.pack(charts, size, .90); keep = bake.pack; out = None; dil = bake.dilate; res = {}
    try:
        for n in names:
            t = time.time(); a, b = at[n]; bake.pack = lambda ch, sz, fl: (d, rects[a:b]); m, k = M[n][0]; hung = n.startswith('tk_')
            r = bake.bake(m, P.shaders_for(n, P.picture(n), k), size=size, res=.35, ground=None if hung else 0.0, verbose=False)
            if out is None: out = {q: np.zeros_like(r[q]) for q in ('color', 'normal', 'rough', 'metal', 'ao')}; mask = np.zeros((size, size), bool)
            k0 = r['mask']; mask |= k0
            for q in out: out[q][k0] = r[q][k0]
            key = {c['key']: rects[a + i] for i, c in enumerate(m.charts)}; uv = [bake.atlas_uv(q[0], [key[c['key']] for c in q[0].charts], size) for q in M[n]]; res[n] = ([q[0] for q in M[n]], uv, k)
            c = (r['color'][k0] ** 2.2).mean(0) ** (1 / 2.2); print('  %-24s tris %s, mean colour sRGB %d %d %d, %.0f s' % ((n, [len(q[0].F) for q in M[n]]) + tuple((c * 255).round().astype(int)) + (time.time() - t,)), flush=True)
    finally: bake.pack = keep
    v = list(out); out = dict(zip(v, dil(mask, *[out[q] for q in v]))); out['mask'] = mask; print('%s: %d signs, %.1f px a unit on the painted faces, %.0f %% of the atlas used' % (side, len(names), d, 100 * mask.mean()), flush=True); return out, res


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('--only'); ap.add_argument('--size', type=int, default=P.ATLAS); ap.add_argument('--out', default=os.path.join(PROJ, 'out')); a = ap.parse_args()
    S = os.path.join(os.path.abspath(a.out), 'step41'); ADD = os.path.join(S, 'addon'); only = a.only.split(',') if a.only else None
    if os.path.isdir(ADD): shutil.rmtree(ADD)
    os.makedirs(ADD); tot = [0, 0, 0]; n_all = 0
    for side in ('signs_gb', 'signs_de'):
        names = [n for n in P.SIGNS if P.SIDE(n) == side and (not only or n in only)]
        if not names: continue
        tex, R = bake_side(side, names, a.size); mr = 'materials/models/tw/signs'; vm = '%s/%s.vmat' % (mr, side); modelio.write_vmat(ADD, vm, modelio.write_textures(ADD, mr, side, tex, metal=True), comment='mg_trenchwarfare %s, the hand-made trench signs (procedural, AI-generated)' % side)
        t = open(os.path.join(ADD, *vm.split('/')), encoding='utf-8').read(); open(os.path.join(ADD, *(vm[:-5] + '_room.vmat').split('/')), 'w', encoding='utf-8', newline='\n').write(room_mat(t, os.path.basename(vm)).replace('build_step32', 'build_step41'))
        for n, (ms, uv, k) in R.items():
            rel = 'models/tw/%s' % n; os.makedirs(os.path.join(ADD, *rel.split('/')), exist_ok=True); names_ = []; hn = []
            for i, (m, u) in enumerate(zip(ms, uv)): names_.append('%s_lod%d' % (n, i)); build_prop.write_multi_smd(os.path.join(ADD, *rel.split('/'), names_[-1] + '.smd'), m, u, [(side, np.ones(len(m.F), bool))]); tot[i] += len(m.F)
            for i, h in enumerate(P.hulls(n, ms[0], k)): hn.append('%s_hull%d' % (n, i)); modelio.write_hull_smd(os.path.join(ADD, *rel.split('/'), hn[-1] + '.smd'), [h])
            t = modelio.vmdl_text(n, rel, names_, [(side + '.vmat', vm)], hn, surface='wood', lod_thresholds=LODS)
            if n.startswith('tk_'): t, _ = room_group(t, n)
            open(os.path.join(ADD, *rel.split('/'), n + '.vmdl'), 'w', encoding='utf-8', newline='\n').write(t); n_all += 1
    Ls = sorted(os.path.relpath(os.path.join(d, f), ADD).replace(os.sep, '/') for d, _, fs in os.walk(ADD) for f in fs); miss = []
    for r in Ls:
        if r.endswith(('.vmdl', '.vmat')): miss += ['%s -> %s' % (r, q) for q in re.findall(r'"((?:materials|models)/[^"]+\.(?:vmat|png|smd))"', open(os.path.join(ADD, *r.split('/')), encoding='utf-8').read()) if not os.path.isfile(os.path.join(ADD, *q.split('/')))]
        if not only: q = os.path.join(a.out, 'addon', *r.split('/')); os.makedirs(os.path.dirname(q), exist_ok=True); shutil.copyfile(os.path.join(ADD, *r.split('/')), q)
    open(os.path.join(S, 'deploy_files.txt'), 'w', encoding='utf-8', newline='\n').write(''.join('%s <- out/step41/addon/%s\n' % (r, r) for r in Ls))
    print('%d signs, triangles by level %s; %d files -> out/step41/deploy_files.txt; missing references: %s' % (n_all, tot, len(Ls), miss or 'none')); return bool(miss)


if __name__ == '__main__': sys.exit(main())
