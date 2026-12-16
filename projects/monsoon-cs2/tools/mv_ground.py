"""mg_monsoon ground: less lustrous dirt (overhaul 2, playtest finding 12: "dirt shines too much from wetness, especially raised bits
around paddies (dikes)").

The valley terrain is Valve's de_ancient blend hr_ancient_blend_groundmud03-groundgrass_01_wet (A mud, B grass) and the slopes /
karst feet hr_ancient_blend_groundrock01-groundmoss02-wet-b (A rock, B moss). Both run F_WETNESS at full strength: wetness 1.0,
puddle roughness 0.02 (a mirror), wet edges 0.5, and g_bWetnessUseHeightmapAdjustments 0, so the wet sheen lies evenly over every
texel, raised or not. The mud layer's own roughness map has a mean of 0.49 (5-95 %: 0.38-0.58): even dry it reads as wet clay.
mv_terrain paints mud (layer A) on the dikes and banks, so the paddy dikes were the shiniest ground in the map.

This writes our own copies (the same layers, UV scale and grass / moss; Valve's textures decompiled with Source2Viewer-CLI):
  materials/mv/ground/mv_blend_mud_grass.vmat   mud layer: roughness raised to a mean of 0.80 (detail kept at 0.8 x contrast),
                                                slightly warmer laterite-brown tone; wetness 0.30, wet edges 0.15, puddles only
                                                in the height map's hollows (g_bWetnessUseHeightmapAdjustments 1, puddle roughness
                                                0.14, strength 0.45), rain ripples halved. Raised texels (the dike crowns, clods,
                                                tyre ridges) stay dry: the heightmap adjustment takes the wetness off the high ones.
  materials/mv/ground/mv_blend_rock_moss.vmat   rock layer roughness +0.15 (mean 0.59 -> 0.74), wetness 0.35, puddles 0.3 / 0.18,
                                                heightmap adjustment on; the moss is Valve's
  materials/models/mv/stock/mv_mud.vmat         the same mud for props (csgo_complex), for any prop that wants the terrain's mud
The paddy water (WATER_PADDY, hr_aztec_water_shallow) and the river are separate materials and stay as they are: still wet.

The map uses these when tools/mv_terrain.py BLEND_VALLEY / BLEND_ROCK name them (world-geo track; see GROUND below). Until then the
files are written and nothing in the map changes.

usage: python tools/mv_ground.py [--out out/addon] [--s2v C:/source2/apps/s2v_cli_21.2/Source2Viewer-CLI.exe] [--sheet out/review/ground.png]
Level: simulated (texture statistics, a compare sheet); not compiled, not seen in CS2. Pattern from trenchwarfare-cs2/tools/mud_brown.py.
AI-generated (Claude) for skink52.
"""
import argparse, os, re, shutil, subprocess, sys, tempfile
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
PAK = os.path.join(os.environ.get('CS2_ROOT', r'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive'),
                   'game', 'csgo', 'pak01_dir.vpk')
S2V = r'C:\source2\apps\s2v_cli_21.2\Source2Viewer-CLI.exe'
REL = 'materials/mv/ground'
MODEL_VMAT = 'materials/models/mv/stock/mv_mud.vmat'

# what mv_terrain should reference (exported for the world-geo track)
GROUND = {
    'materials/de_ancient/hr_ancient_blend_groundmud03-groundgrass_01_wet.vmat': REL + '/mv_blend_mud_grass.vmat',
    'materials/de_ancient/hr_ancient_blend_groundrock01-groundmoss02-wet-b.vmat': REL + '/mv_blend_rock_moss.vmat',
}

# per blend: what to do to layer 1 (layer 2, grass / moss, is Valve's) and the wetness block
RECIPES = {
    'mv_blend_mud_grass': dict(
        src='materials/de_ancient/hr_ancient_blend_groundmud03-groundgrass_01_wet.vmat', l1='mud', l2='grass',
        rough=dict(mean=0.80, gain=0.8, lo=0.55, hi=1.0),
        tone=np.array([0.405, 0.335, 0.255]), keep_hue=0.55,           # warm laterite brown, half of Valve's own colour kept
        wet=dict(g_fWetnessStrength='0.30', g_fWetEdgeStrength='0.15', g_fWetEdgeSpread='0.05', g_fPuddleRoughness='0.14',
                 g_fPuddleStrength='0.45', g_fPuddleBlendSoftness='0.15', g_fRainStrength='0.5', g_fRippleStrength='0.5',
                 g_bWetnessUseHeightmapAdjustments='1'),
        model=True),
    'mv_blend_rock_moss': dict(
        src='materials/de_ancient/hr_ancient_blend_groundrock01-groundmoss02-wet-b.vmat', l1='rock', l2='moss',
        rough=dict(add=0.15, lo=0.35, hi=1.0), tone=None,
        wet=dict(g_fWetnessStrength='0.35', g_fWetEdgeStrength='0.2', g_fPuddleRoughness='0.18', g_fPuddleStrength='0.3',
                 g_fRainStrength='0.5', g_fRippleStrength='0.5', g_bWetnessUseHeightmapAdjustments='1'),
        model=False),
}


def decompile(tmp, s2v, vmat):
    r = subprocess.run([s2v, '-i', PAK, '--vpk_filepath', vmat + '_c', '-o', tmp, '-d'], capture_output=True, text=True)
    vm = os.path.join(tmp, vmat.replace('/', os.sep))
    if r.returncode or not os.path.isfile(vm): sys.exit('mv_ground: decompile of %s failed: %s' % (vmat, (r.stdout + r.stderr)[-600:]))
    return open(vm, encoding='utf-8').read()


def retone(col, tone, keep):
    lum = col @ np.array([0.3, 0.59, 0.11])
    det = lum / max(lum.mean(), 1e-3)
    b = tone[None, None, :] * det[..., None]
    old = col * (tone.mean() / max(col.mean(), 1e-3))
    return (b * (1 - keep) + old * keep).clip(0, 1)


def set_kv(text, k, v):
    if re.search(r'"%s"\s+"' % k, text):
        return re.sub(r'("%s"\s+)"[^"]*"' % k, lambda m_: m_.group(1) + '"%s"' % v, text)
    return text.replace('"F_WETNESS"\t"1"', '"F_WETNESS"\t"1"\n\t"%s"\t"%s"' % (k, v), 1)


def build(name, rc, out, s2v, tmp, stats):
    src = decompile(tmp, s2v, rc['src'])
    tex = dict(re.findall(r'"(Texture\w+?)"\s+"(materials/[^"]+\.png)"', src))
    d = os.path.join(out, REL.replace('/', os.sep)); os.makedirs(d, exist_ok=True)
    new = {}
    for k, p in tex.items():
        layer = k[-1]; kind = k[len('Texture'):-1].lower()
        fn = 'mv_%s_%s.png' % (rc['l1'] if layer == '1' else rc['l2'], kind)
        im = Image.open(os.path.join(tmp, p.replace('/', os.sep)))
        if layer == '1' and kind == 'roughness':
            r = np.asarray(im.convert('L'), np.float32) / 255.0; R = rc['rough']
            nr = (R['mean'] + R['gain'] * (r - r.mean())) if 'mean' in R else (r + R['add'])
            nr = nr.clip(R['lo'], R['hi'])
            Image.fromarray((nr * 255 + 0.5).astype(np.uint8)).save(os.path.join(d, fn))
            stats.append('%s %s roughness: mean %.3f -> %.3f (5-95 %% %.2f-%.2f -> %.2f-%.2f)' % (name, rc['l1'], r.mean(), nr.mean(),
                         *np.percentile(r, [5, 95]), *np.percentile(nr, [5, 95])))
        elif layer == '1' and kind == 'color' and rc.get('tone') is not None:
            old = np.asarray(im.convert('RGB'), np.float32) / 255.0
            nb = retone(old, rc['tone'], rc['keep_hue'])
            Image.fromarray((nb * 255 + 0.5).astype(np.uint8)).save(os.path.join(d, fn))
            stats.append('%s %s colour: mean %s -> %s' % (name, rc['l1'], old.reshape(-1, 3).mean(0).round(3), nb.reshape(-1, 3).mean(0).round(3)))
        else:
            shutil.copyfile(os.path.join(tmp, p.replace('/', os.sep)), os.path.join(d, fn))
        new[k] = REL + '/' + fn
    txt = src
    for k, v in new.items(): txt = re.sub(r'("%s"\s+)"[^"]+"' % k, lambda m_: m_.group(1) + '"%s"' % v, txt)
    for k, v in rc['wet'].items(): txt = set_kv(txt, k, v)
    txt = re.sub(r'\n\t"MaterialLayers"\n\t\{[^}]*\}', '', txt)                 # editor-only references to Valve's layer vmats
    txt = re.sub(r'\n\t"MaterialLayerReferenceShaderId_\d"\t"[^"]*"', '', txt)
    hdr = "// mg_monsoon: Valve's %s, layer 1 rougher, wetness only in the height map's hollows (tools/mv_ground.py, AI-generated)\n" % rc['src']
    vm = '%s/%s.vmat' % (REL, name)
    open(os.path.join(out, vm.replace('/', os.sep)), 'w', newline='\n').write(hdr + txt)
    files = [vm] + list(new.values())
    if rc.get('model'):
        md = os.path.join(out, os.path.dirname(MODEL_VMAT).replace('/', os.sep)); os.makedirs(md, exist_ok=True)
        lines = ['// mg_monsoon mud for props: the terrain\'s mud layer (tools/mv_ground.py)', '', 'Layer0', '{', '\tshader "csgo_complex.vfx"',
                 '\tF_SPECULAR 1', '\tTextureColor "%s"' % new['TextureColor1'], '\tTextureNormal "%s"' % new['TextureNormal1'],
                 '\tTextureRoughness "%s"' % new['TextureRoughness1'], '\tTextureAmbientOcclusion "%s"' % new['TextureAmbientOcclusion1'],
                 '\tg_flMetalness "0.000"', '\tg_vColorTint "[1.000000 1.000000 1.000000 0.000000]"', '}']
        open(os.path.join(out, MODEL_VMAT.replace('/', os.sep)), 'w', newline='\n').write('\n'.join(lines) + '\n')
        files.append(MODEL_VMAT)
    return files, new, tmp


def sheet(out, path):
    """old | new for each changed layer-1 texture (colour, roughness)"""
    tiles = []
    for name, rc in RECIPES.items():
        for kind in ('color', 'roughness'):
            f = os.path.join(out, REL, 'mv_%s_%s.png' % (rc['l1'], kind))
            if os.path.isfile(f): tiles.append(Image.open(f).convert('RGB').resize((384, 384)))
    if not tiles: return
    W = Image.new('RGB', (384 * len(tiles), 384)); [W.paste(t, (384 * i, 0)) for i, t in enumerate(tiles)]
    os.makedirs(os.path.dirname(path), exist_ok=True); W.save(path)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(PROJ, 'out', 'addon')); ap.add_argument('--s2v', default=S2V)
    ap.add_argument('--sheet', default=os.path.join(PROJ, 'out', 'review', 'ground_ov2.png'))
    a = ap.parse_args(argv)
    files, stats = [], []
    for name, rc in RECIPES.items():
        tmp = tempfile.mkdtemp(prefix='mv_ground_')
        try:
            f, _, _ = build(name, rc, a.out, a.s2v, tmp, stats); files += f
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    sheet(a.out, a.sheet)
    for s in stats: print('  ' + s)
    print('mv_ground: %d files under %s' % (len(files), a.out))
    for f in sorted(files): print('   ', f)
    return files


if __name__ == '__main__':
    main()
