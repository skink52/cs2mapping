"""CS 1.6 player models -> CS2 player models in the current GMod converter's mode `shadow` (create/playermodels gmod2cs2.py):
the 1.6 model keeps its own proportions (one uniform scale), skinned to gm_ joints that follow CS2's skeleton through
constraints; hit boxes on CS2's own joints with the 95% / 80% cover; the stock agent's ragdoll masses (ragdoll_fix.py).
Replaces models.py's third-person bodies (the old stretch onto CS2's bind pose). The first-person arms stay models.py's
1.6 view-model hands (models/player/cs16/shared/firstperson_arms.dmx + sleeves), so the vmdls point at those.

usage: python -I shadow16.py <Half-Life cstrike dir> <template dir> <work dir> <out content addon> [class,class...]

  work    scratch: <work>/npz/<slug>/ (the bridge files) and <work>/gmod_out/ (the converter's own output), previews in <work>/preview
  out     writes models/player/cs16/<cls>/<cls>[_pack].vmdl + _body.dmx, materials/models/player/cs16/<cls>/ (vmat + png):
          the paths the map script already uses (src/cs2/00_config.js)

The bridge: the GoldSrc .mdl (tools/goldsrc/mdl.py) in its reference pose is written as a .npz the converter reads like a
Source model (srcmdl.py _load_npz): bones renamed to ValveBiped (Spine3 -> Spine4: 1.6's top spine bone carries the neck,
Neck/Head -> Neck1/Head1), the "--" helper bones' vertices moved to the main bone they follow, one bone per vertex.
"""
import json, os, re, shutil, sys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
PM = os.path.normpath(os.path.join(HERE, '..', '..', '..', 'create', 'playermodels'))
sys.path.insert(0, HERE); sys.path.insert(0, PM)
from goldsrc.mdl import MDL

CLASSES = ['terror', 'leet', 'arctic', 'guerilla', 'urban', 'gsg9', 'sas', 'gign']
MODEL_DIR = 'models/player/cs16'
MAT_DIR = 'materials/models/player/cs16'

# helper bone -> the main bone whose piece it moves with (models.py MAP's second column)
HELP = {'Bip01': 'Bip01 Pelvis', '-- Neck smooth': 'Bip01 Neck', 'Bone01': 'Bip01 Head', 'Bomb': 'Bip01 Spine2'}
for S in 'LR':
    HELP.update({f'-- {S} shoulder outside': f'Bip01 {S} UpperArm', f'-- {S} Shoulder inside': f'Bip01 {S} UpperArm',
                 f'-- {S} bicep twist': f'Bip01 {S} UpperArm', f'-- {S} Elbow': f'Bip01 {S} Forearm',
                 f'-- {S} Forearm twist': f'Bip01 {S} Forearm', f'-- {S} forearm twist': f'Bip01 {S} Forearm',
                 f'-- {S} wrist': f'Bip01 {S} Hand', f'-- {S} knuckle': f'Bip01 {S} Finger1', f'-- {S} Knee': f'Bip01 {S} Calf',
                 f'-- {S} ankle': f'Bip01 {S} Foot', f'-- {S} Ankle': f'Bip01 {S} Foot', f'-- {S} butt': 'Bip01 Pelvis',
                 f'-- {S} Butt': 'Bip01 Pelvis'})
VB_RENAME = {'Bip01 Spine3': 'Spine4', 'Bip01 Neck': 'Neck1', 'Bip01 Head': 'Head1'}


def vb_name(n):
    if n in VB_RENAME: return 'ValveBiped.Bip01_' + VB_RENAME[n]
    if n.startswith('Bip01 '): return 'ValveBiped.Bip01_' + n[6:].replace(' ', '_')
    return 'cs16_' + re.sub(r'[^A-Za-z0-9]+', '_', n).strip('_')


def safe(n): return re.sub(r'[^a-z0-9_]', '_', os.path.splitext(n)[0].lower())


def export(cs, cls, pack, work):
    """the 1.6 model (+ the bomb pack / defuse kit part with pack=True) -> <work>/npz/<slug>/<slug>.npz and its materials"""
    slug = 'cs16_%s%s' % (cls, '_pack' if pack else '')
    m = MDL(os.path.join(cs, 'models/player/%s/%s.mdl' % (cls, cls)))
    names = [b['name'] for b in m.bones]
    idx = {n: i for i, n in enumerate(names)}
    unknown = sorted({n for n in names if not n.startswith('Bip01 ') and n not in HELP})
    if unknown: print('   %s: helper bones with no main bone, kept on their own: %s' % (slug, ', '.join(unknown)))
    home = [idx[HELP[n]] if n in HELP and HELP[n] in idx else i for i, n in enumerate(names)]
    models = [m.bodyparts[0]['models'][0]]
    if pack and len(m.bodyparts) > 1 and len(m.bodyparts[1]['models']) > 1: models.append(m.bodyparts[1]['models'][1])
    key, V, N, UV, B, tris, tmat = {}, [], [], [], [], [], []
    mats = []                                   # texture index per material
    for model in models:
        Vw, Nw = m.world(model)
        for me in model['meshes']:
            tex = m.skinref[me['skin']] if me['skin'] < len(m.skinref) else me['skin']
            if tex not in mats: mats.append(tex)
            mi = mats.index(tex); w, h = m.textures[tex]['w'], m.textures[tex]['h']
            for tri in me['tris']:
                ids = []
                for vi, ni, s_, t_ in tri:
                    k = (id(model), vi, ni, s_, t_)
                    if k not in key:
                        key[k] = len(V); V.append(Vw[vi]); n = Nw[ni]; N.append(n / (np.linalg.norm(n) or 1))
                        UV.append((s_ / w, t_ / h)); B.append(home[model['vbone'][vi]])
                    ids.append(key[k])
                tris.append(ids); tmat.append(mi)
    root = os.path.join(work, 'npz', slug); md = os.path.join(root, 'materials', 'fbx', slug)
    os.makedirs(md, exist_ok=True)
    mat_names = []
    for tex in mats:
        t = m.textures[tex]; b = safe(t['name']); mat_names.append(b)
        im = Image.fromarray(m.texture_rgba(tex), 'RGBA')
        im = im.resize((im.width * 2, im.height * 2), Image.BICUBIC if not t['flags'] & 0x40 else Image.NEAREST)
        im.save(os.path.join(md, b + '_c.png'))
        lines = ['"VertexLitGeneric"', '{', '\t"$basetexture" "fbx/%s/%s_c"' % (slug, b)] + (['\t"$alphatest" "1"'] if t['flags'] & 0x40 else []) + ['}']
        open(os.path.join(md, b + '.vmt'), 'w', newline='\n').write('\n'.join(lines) + '\n')
    world = [np.hstack([m.R[i], m.T[i][:, None]]) for i in range(len(names))]
    nb = len(V)
    np.savez_compressed(os.path.join(root, slug + '.npz'), names=np.array([vb_name(n) for n in names]),
                        parents=np.array([b['parent'] for b in m.bones]), world=np.array(world), V=np.array(V), N=np.array(N),
                        UV=np.array(UV), W=np.tile([1.0, 0.0, 0.0], (nb, 1)), B=np.stack([B, B, B], 1).astype(np.int32),
                        tris=np.array(tris, np.int64), tri_mat=np.array(tmat), materials=np.array(mat_names))
    return slug, root


def relocate(gout, slug, cls, pack, out):
    """the converter's models/player/gmod/<slug>/ + materials -> models/player/cs16/<cls>/ with cs16's first-person arms"""
    sfx = '_pack' if pack else ''
    src_m = os.path.join(gout, 'models', 'player', 'gmod', slug)
    src_t = os.path.join(gout, 'materials', 'models', 'player', 'gmod', slug)
    dm = os.path.join(out, *MODEL_DIR.split('/'), cls); dt = os.path.join(out, *MAT_DIR.split('/'), cls)
    os.makedirs(dm, exist_ok=True); os.makedirs(dt, exist_ok=True)
    old_m, new_m = 'models/player/gmod/%s/%s' % (slug, slug), '%s/%s/%s%s' % (MODEL_DIR, cls, cls, sfx)
    old_t, new_t = 'materials/models/player/gmod/%s/' % slug, '%s/%s/' % (MAT_DIR, cls)
    def fix(txt):
        txt = txt.replace(old_m, new_m).replace(old_t, new_t).replace('models/player/gmod/%s/' % slug, '%s/%s/' % (MODEL_DIR, cls))
        txt = txt.replace('materials/models/player/gmod/' + slug, MAT_DIR + '/' + cls)
        return txt
    written = []
    for f in os.listdir(src_t):
        p = os.path.join(src_t, f); q = os.path.join(dt, f)
        if f.endswith('.vmat'): open(q, 'w', encoding='utf-8', newline='\n').write(fix(open(p, encoding='utf-8').read()))
        else: shutil.copy2(p, q)
        written.append(q)
    for f in os.listdir(src_m):
        p = os.path.join(src_m, f)
        nf = f.replace(slug, cls + sfx)
        q = os.path.join(dm, nf)
        if f.endswith('.vmdl'):
            t = fix(open(p, encoding='utf-8').read())
            # the first-person arms and sleeves: cs16's 1.6 view-model hands (models.py), not the template's
            n = 0
            for name, path in (('firstperson_default_gloves_arms', MODEL_DIR + '/shared/firstperson_arms.dmx'),
                               ('firstperson_sleeves', MODEL_DIR + '/shared/firstperson_sleeves.dmx')):
                t, k = re.subn(r'(name = "%s"\s*\n\s*filename = ")[^"]+(")' % re.escape(name), r'\g<1>%s\g<2>' % path, t); n += k
            assert n == 2, '%s: first-person arm meshes not found in the vmdl' % slug
            # the tools preview pose of the shadow template, beside cs16's own (models.py's) one
            t = t.replace('models/player/gmod/shared/tools_preview.dmx', MODEL_DIR + '/shared/tools_preview_shadow.dmx')
            assert 'models/player/gmod/' not in t, '%s: a models/player/gmod path is left in the vmdl' % slug
            sh = os.path.join(out, *MODEL_DIR.split('/'), 'shared'); os.makedirs(sh, exist_ok=True)
            tp = os.path.join(sh, 'tools_preview_shadow.dmx')
            shutil.copy2(os.path.join(gout, 'models', 'player', 'gmod', 'shared', 'tools_preview.dmx'), tp)
            if tp not in written: written.append(tp)
            open(q, 'w', encoding='utf-8', newline='\n').write(t)
        elif f.endswith('.dmx'):
            # the mesh names its materials (materials/models/player/gmod/<slug>/...): moved to cs16's folder like the vmdl
            import dmx9
            dm_ = dmx9.DMX.load(p); n = 0
            for e in dm_.elements:
                for k, (t_, v) in list(e.attrs.items()):
                    if isinstance(v, str) and 'player/gmod/' in v.replace('\\', '/'): e.attrs[k] = [t_, fix(v.replace('\\', '/'))]; n += 1
            assert n, '%s: no material paths found in %s' % (slug, f)
            dm_.save(q)
            left = [v for e in dm_.elements for _, v in e.attrs.values() if isinstance(v, str) and 'player/gmod/' in v.replace('\\', '/')]
            assert not left, '%s: gmod paths left in %s: %s' % (slug, f, left[:3])
        else: continue
        written.append(q)
    return written


def main():
    cs, tpl_dir, work, out = sys.argv[1:5]
    only = sys.argv[5].split(',') if len(sys.argv) > 5 else CLASSES
    import gmod2cs2, ragdoll_fix
    tpl = gmod2cs2.Template(tpl_dir)
    rag = ragdoll_fix.stock_values(ragdoll_fix.DEF_VPK, 'agents/models/tm_phoenix/tm_phoenix.vmdl_c')
    gout = os.path.join(work, 'gmod_out'); prev = os.path.join(work, 'preview'); os.makedirs(prev, exist_ok=True)
    reports = {}
    for cls in only:
        for pack in (False, True):
            slug, root = export(cs, cls, pack, work)
            print('[%s] converting (shadow)' % slug, flush=True)
            r = gmod2cs2.convert(os.path.join(root, slug + '.npz'), slug, [root], tpl, gout, preview=prev, log=lambda s: print(s, flush=True),
                                 mode='shadow')
            vm = os.path.join(gout, *r['vmdl'].split('/'))
            txt = open(vm, encoding='utf-8').read()
            res, msg = ragdoll_fix.patch(txt, *rag)
            if res is None: raise RuntimeError('%s: ragdoll fix not applied: %s' % (slug, msg))
            open(vm, 'w', encoding='utf-8', newline='').write(res)
            print('   ragdoll: %s' % msg, flush=True)
            files = relocate(gout, slug, cls, pack, out)
            reports[slug] = {k: r.get(k) for k in ('scale', 'vertices', 'triangles', 'warnings', 'hit_cover', 'shadow_hitboxes')}
            reports[slug]['files'] = len(files)
    open(os.path.join(work, 'shadow16_report.json'), 'w').write(json.dumps(reports, indent=1, default=str))
    print('report: %s' % os.path.join(work, 'shadow16_report.json'))


if __name__ == '__main__':
    main()
