"""Writes houses for the PC into out/: <id>.json (world mesh: closed shell + dormer roofs as polygons with UVs and materials, ready for vmesh.polymesh_open),
<id>_trim_lod{0,1,2}.smd, hull SMDs, <id>_trim.vmdl, and one .vmat per colour used. Nothing here was compiled. AI-generated (Claude) for skink52."""
import os, json, shutil
import numpy as np
from atlas import STRIPS, CELLS, PAINTED, surface_at
import modelio

REL = 'models/coldfront/houses'; MREL = 'materials/coldfront/houses'
SWITCH = (0.0, 62.0, 180.0)      # switch_threshold: about 900 and 2,600 u at 1080p, FOV 90; a zoom moves them out by itself (100 x distance / (height x cot(vfov/2)))


def hexc(t): return '%02x%02x%02x' % tuple(int(round(min(max(v, 0), 1) * 255)) for v in t)


def smd(path, *meshes):
    L = ['version 1', 'nodes', '0 "root" -1', 'end', 'skeleton', 'time 0', '0 0 0 0 0 0 0', 'end', 'triangles']
    for m in meshes:
        if not m.P: continue
        V, T, N, idx = m.triangles()
        for k in range(len(V)):
            L.append('cf_house_glass' if m.layer[idx[k]] == 'glass' else 'cf_house_trim')
            for j in range(3): (x, y, z), (a, b, c), (u, v) = V[k, j], N[k, j], T[k, j]; L.append('0 %.3f %.3f %.3f %.4f %.4f %.4f %.5f %.5f' % (y, -x, z, b, -a, c, u, 1 - v))
    open(path, 'w', newline='\n').write('\n'.join(L + ['end']) + '\n')


def world(m, used):
    """polygons with shared corners; uvs are texture repeats with v down the picture (0..1), as polymesh_open wants them"""
    ids, verts, faces, uvs, mats = {}, [], [], [], []
    for i, p in enumerate(m.P):
        f = []
        for v in p:
            k = tuple(np.round(v, 3).tolist())
            if k not in ids: ids[k] = len(verts); verts.append(k)
            f.append(ids[k])
        sf, k = surface_at(m.mat[i], m.UV[i]); glow = k == 'winlit'; mt = 'cf_house_%s_%s_%s%s' % (m.mat[i], sf, hexc(m.tint[i]), '_glow' if glow else ''); used[mt] = (m.mat[i], m.tint[i], sf, glow); faces.append(f); uvs.append(np.round(m.UV[i], 6).tolist()); mats.append('%s/%s.vmat' % (MREL, mt))
    E = {}
    for f in faces:
        for a, b in zip(f, f[1:] + f[:1]):
            if (a, b) in E: raise ValueError('edge used twice near %s' % (verts[a],))
            E[a, b] = 1
    return dict(verts=verts, faces=faces, uvs=uvs, mats=mats)


def vmat(out, name, at, tint=(1, 1, 1), mask='mask', glow=False, surface='default', two=False):
    t = '%s/cf_house_%s_' % (MREL, at); L = ['// AI-generated (Claude) for skink52', 'Layer0', '{', '\tshader "csgo_complex.vfx"', '', '\tF_SPECULAR 1', '\tF_METALNESS_TEXTURE 1', '\tF_TINT_MASK 1']
    if two: L += ['\tF_RENDER_BACKFACES 1']                      # gutters, aerials, open door frames are one face thick
    if glow: L += ['\tF_SELF_ILLUM 1', '\tTextureSelfIllumMask "%sglowmask.png"' % t, '\tg_flSelfIllumScale "1.000"', '\tg_flSelfIllumBrightness "2.000"', '\tg_flSelfIllumAlbedoFactor "1.000"', '\tg_vSelfIllumTint "[1.000000 1.000000 1.000000 0.000000]"']
    L += ['\tTextureColor "%scolor.png"' % t, '\tTextureNormal "%snormal.png"' % t, '\tTextureRoughness "%srough.png"' % t, '\tTextureMetalness "%smetal.png"' % t, '\tTextureAmbientOcclusion "%sao.png"' % t, '\tTextureTintMask "%s%s.png"' % (t, mask), '\tg_vColorTint "[%.4f %.4f %.4f 0.000000]"' % tuple(min(v, 1) for v in tint), '\tg_flModelTintAmount "1.000"', '\tg_bFogEnabled "1"', '\tSystemAttributes', '\t{', '\t\tPhysicsSurfaceProperties "%s"' % surface, '\t}', '}']
    p = os.path.join(out, MREL, name + '.vmat'); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'w', newline='\n').write('\n'.join(L) + '\n')


def write_model(out, rel, name, trims, glass, hulls):
    """SMDs of the LODs, hulls, vmdl. -> path of the model, or None when there is nothing to draw"""
    d = os.path.join(out, rel); os.makedirs(d, exist_ok=True); trims = [m for m in trims if m.P or glass.P]
    if not trims: return None
    meshes, hs = [], []
    for i, m in enumerate(trims): n = '%s_lod%d' % (name, i); smd(os.path.join(d, n + '.smd'), m, glass); meshes.append(n)
    for i, q in enumerate(hulls): n = '%s_hull%d' % (name, i); modelio.write_hull_smd(os.path.join(d, n + '.smd'), [q['pts']]); hs.append(n)
    remap = [('cf_house_trim.vmat', MREL + '/cf_house_trim.vmat')] * any(m.P for m in trims) + [('cf_house_glass.vmat', MREL + '/cf_house_glass.vmat')] * bool(glass.P)
    open(os.path.join(d, name + '.vmdl'), 'w', newline='\n').write(modelio.vmdl_text(name, rel, meshes, remap, hs, surface='wood', lod_thresholds=[t / modelio.LOD_SCALE for t in SWITCH[:len(meshes)]])); return '%s/%s.vmdl' % (rel, name)


def solids(h, used):
    """the shell as closed solids: one for a house, one for each wall, floor and chimney of a ruin"""
    b = h['body']; ts = sorted({t for t in b.tag if t.startswith('solid')}, key=lambda t: int(t[5:])); return [world(b.select(tag=t), used) for t in ts] if ts else [world(b, used)]


def house_files(out, name, h, used):
    d = os.path.join(out, REL); os.makedirs(d, exist_ok=True); mdl = write_model(out, REL, name + '_trim', h['trim'], h['glass'], h['hulls']); paint = next((t for t, m in zip(h['trim'][0].tint, h['trim'][0].mat) if t != (1, 1, 1)), (1, 1, 1)); ex = [h['extra'].select(tag=t) for t in sorted(set(h['extra'].tag))]
    j = dict(shell=solids(h, used), extra=[world(m, used) for m in ex], trim=dict(model=mdl, rendercolor=[int(round(v * 255)) for v in paint], bakelighting=0) if mdl else None, parts=h['parts'], hulls=h['hulls'], info=h['info'], bounds=[b.round(1).tolist() for b in (h['trim'][0] if h['trim'][0].P else h['body']).bounds()])
    json.dump(j, open(os.path.join(d, name + '.json'), 'w'), separators=(',', ':'), default=float); return j


def materials(out, used):
    """the shared .vmat files and the two extra masks they need"""
    from PIL import Image
    src = os.path.join(out, 'textures'); d = os.path.join(out, MREL); os.makedirs(d, exist_ok=True)
    new = [f for f in os.listdir(src) if not os.path.exists(os.path.join(d, f)) or os.path.getmtime(os.path.join(src, f)) > os.path.getmtime(os.path.join(d, f)) + 2]; [shutil.copy2(os.path.join(src, f), os.path.join(d, f)) for f in new]
    m = np.array(Image.open(os.path.join(src, 'cf_house_b_mask.png'))); k = np.zeros_like(m)
    for n in PAINTED:
        if n in STRIPS: _, y, h, _, _ = STRIPS[n]; k[y:y + h] = m[y:y + h]
        else: _, x, y, w, h = CELLS[n]; k[y:y + h, x:x + w] = m[y:y + h, x:x + w]
    Image.fromarray(k).save(os.path.join(d, 'cf_house_b_maskpaint.png')); g = np.array(Image.open(os.path.join(src, 'cf_house_b_glow.png'))).max(2); Image.fromarray(g).save(os.path.join(d, 'cf_house_b_glowmask.png'))
    for f in [f for f in os.listdir(d) if f.endswith('.vmat')]: os.remove(os.path.join(d, f))
    for n, (at, t, sf, gl) in used.items(): vmat(out, n, at, t, glow=gl, surface=sf)
    vmat(out, 'cf_house_trim', 'b', mask='maskpaint', glow=True, surface='wood', two=True)
    for n, v in (('color', (205, 214, 212)), ('dust', (30, 30, 30)), ('normal', (128, 128, 255)), ('rough', (26, 26, 26))): Image.new('RGB', (8, 8), v).save(os.path.join(d, 'cf_house_glass_%s.png' % n))
    g = MREL + '/cf_house_glass_'; L = ['// AI-generated (Claude) for skink52. If the project has a better pane glass, use that', 'Layer0', '{', '\tshader "csgo_glass.vfx"', '\tF_RENDER_BACKFACES 1', '\tF_DO_NOT_CAST_SHADOWS 1', '\tGlassMaskTranslucency "[0.25 0.25 0.25 0]"', '\tGlassMaskTransmission "[1.000000 1.000000 1.000000 0.000000]"', '\tGlassTintColor "%scolor.png"' % g, '\tGlassMaskColor "%sdust.png"' % g, '\tTextureNormal "%snormal.png"' % g, '\tTextureRoughness "%srough.png"' % g, '\tSystemAttributes', '\t{', '\t\tPhysicsSurfaceProperties "glass"', '\t}', '}']
    open(os.path.join(d, 'cf_house_glass.vmat'), 'w', newline='\n').write('\n'.join(L) + '\n')
