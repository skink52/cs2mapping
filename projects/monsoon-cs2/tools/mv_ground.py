"""mg_monsoon ground: less lustrous dirt (overhaul 2, playtest finding 12: "dirt shines too much from wetness, especially raised bits
around paddies (dikes)").
Overhaul 6 W6 (20 Dec 2026) changed the numbers below: see RECIPES / WET / OVERLAY (dry 0.85-0.95, wetness only where the vertex
paint's z is painted, a third layer and a macro colour overlay against the visible repeat). The overhaul 2 text is kept as history.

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
  materials/mv/ground/mv_ground_{paver_01,dirt_02,mud_03}.vmat   (W6 fix pass) Valve's single-layer de_ancient _wet ground on our world
                                                meshes, dry roughness 0.85 / 0.88 / 0.88; paver and dirt F_WETNESS 0, mud wetness 0.5 -> 0.30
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

# W6 fix pass: Valve single-layer ground -> our drier copy (see RECIPES 'mv_ground_*'); the places / temple / khmer tools take these
SINGLE = {
    'materials/de_ancient/hr_ancient_ground_paver_01_wet.vmat': REL + '/mv_ground_paver_01.vmat',
    'materials/de_ancient/hr_ancient_ground_dirt_02_wet.vmat': REL + '/mv_ground_dirt_02.vmat',
    'materials/de_ancient/hr_ancient_ground_mud_03_wet.vmat': REL + '/mv_ground_mud_03.vmat',
}


def ground_mat(valve):
    """the drier mv copy of a Valve ground vmat when mv_ground has written it (MV_VALVE_GROUND=1 forces Valve's), else Valve's"""
    v = SINGLE.get(valve)
    if v and not os.environ.get('MV_VALVE_GROUND') and os.path.isfile(os.path.join(PROJ, 'out', 'addon', v.replace('/', os.sep))): return v
    return valve


# per blend: what to do to layer 1 / layer 2 and the wetness block.
# Overhaul 6 W6 (skink52, Playtest 7: "ground textures shine more than expected, and the grid squares show in textures all over the map"):
#  - read from the decompiled shader (csgo_environment_blend vulkan PS, 20 Dec 2026): VertexPaintBlendParams .x = layer 2, .y = layer 3,
#    .z = the WETNESS amount (wetness and puddles only where z > 0), .w = blend softness; roughness = mix(texture, g_fPuddleRoughness,
#    wet), wet ~= g_fWetnessStrength where z is ~0.5+. mv_terrain wrote z = 0.35 on every vertex: the whole map was 35 % wet.
#    Now z is painted only on wet ground (mv_terrain.wet_z), so dry ground is the texture's own roughness.
#  - dry roughness: mud 0.88, grass 0.90, rock 0.86, moss 0.91 (the plan: dry 0.85-0.95). Wet: strength 0.5 toward puddle roughness
#    0.30 gives mud about 0.88 - 0.5 x 0.58 = 0.59 (the plan: wet mud about 0.6).
#  - repeats: layer 2 (grass) at 1.21 x scale and 31 deg, layer 3 = the mud again at 0.57 x scale and -37 deg (mv_blend_mud_grass),
#    painted by a noise mask in .y (two scales of mud mixed), and a macro colour overlay (TextureSharedColorOverlay, our periodic noise,
#    1 / 16 scale = one repeat per 4096 u, 23 deg) over every layer, 0.5 grey = no change.
WET = dict(g_fWetnessStrength='0.5', g_fWetEdgeStrength='0.15', g_fWetEdgeSpread='0.05', g_fPuddleRoughness='0.30',
           g_fPuddleStrength='0.35', g_fPuddleBlendSoftness='0.15', g_fRainStrength='0.3', g_fRippleStrength='0.3',
           g_bWetnessUseHeightmapAdjustments='1')
MACRO = REL + '/mv_ground_macro.png'
OVERLAY = dict(F_SHARED_COLOR_OVERLAY='1', g_nColorOverlayUVSet='1', g_nColorOverlayMode='0', g_flOverlayBrightnessContrast='1.0',
               g_flOverlayDarknessContrast='1.0', g_flOverlayTexCoordRotation='23.0', g_vOverlayTexCoordScale='[0.0625 0.0625 0.0 0.0]',
               g_vOverlayTexCoordCenter='[0.5 0.5 0.0 0.0]', g_vOverlayTexCoordOffset='[0.0 0.0 0.0 0.0]',
               g_vColorOverlayLayerStrengths='[1.0 1.0 1.0 0.0]', TextureSharedColorOverlay=MACRO)
RECIPES = {
    'mv_blend_mud_grass': dict(
        src='materials/de_ancient/hr_ancient_blend_groundmud03-groundgrass_01_wet.vmat', l1='mud', l2='grass',
        rough=dict(mean=0.88, gain=0.8, lo=0.70, hi=1.0), rough2=dict(mean=0.90, gain=0.8, lo=0.72, hi=1.0),
        tone=np.array([0.405, 0.335, 0.255]), keep_hue=0.55,           # warm laterite brown, half of Valve's own colour kept
        wet=WET,
        extra=dict(OVERLAY, F_ENABLE_LAYER_3='1', g_bMetalness3='0', g_bModelTint3='0', g_nUVSet3='1',
                   g_flTexCoordRotation2='31.0', g_vTexCoordScale2='[1.21 1.21 0.0 0.0]',
                   g_flTexCoordRotation3='-37.0', g_vTexCoordScale3='[0.57 0.57 0.0 0.0]', g_vTexCoordCenter3='[0.5 0.5 0.0 0.0]',
                   g_vTexCoordOffset3='[0.0 0.0 0.0 0.0]', g_flBlendSoftness3='0.3', g_fTextureColorBrightness3='0.93',
                   g_flWetnessDarkeningStrength3='1.0', TextureMetalness3='[0.0 0.0 0.0 0.0]', TextureTintMask3='[0.0 0.0 0.0 0.0]'),
        layer3='l1',                                                    # layer 3 = layer 1's own (written) textures
        model=True),
    # W6 fix pass (review W6-R1): the three single-layer Valve '_wet' ground materials on walkable world meshes (csgo_environment,
    # F_WETNESS 1, wetness 1.0 toward puddle roughness 0.02, dry roughness means paver 0.49 / mud_03 0.49 / dirt_02 0.81). Our copies:
    # dry roughness 0.85-0.90; the paver (temple courts, causeway decks) and the dirt (berms, wedge decks, gallery spoil) with F_WETNESS 0
    # (no wet branch at all: they are not painted, so they would be evenly wet); the gallery floors' mud keeps WET (0.5 toward 0.30:
    # at most about 0.6, the plan's wet mud). Names in SINGLE; mv_places / mv_temple / mv_khmer use them when the files exist.
    'mv_ground_paver_01': dict(
        src='materials/de_ancient/hr_ancient_ground_paver_01_wet.vmat', l1='paver', single=True,
        rough=dict(mean=0.85, gain=0.8, lo=0.66, hi=1.0), wet={}, extra=dict(F_WETNESS='0'), model=False),
    'mv_ground_dirt_02': dict(
        src='materials/de_ancient/hr_ancient_ground_dirt_02_wet.vmat', l1='dirt02', single=True,
        rough=dict(mean=0.88, gain=0.8, lo=0.70, hi=1.0), wet={}, extra=dict(F_WETNESS='0'), model=False),
    'mv_ground_mud_03': dict(
        src='materials/de_ancient/hr_ancient_ground_mud_03_wet.vmat', l1='mud03', single=True,
        rough=dict(mean=0.88, gain=0.8, lo=0.70, hi=1.0), wet=WET, model=False, share='mud'),   # = the blend's mud layer but Valve's colour
    'mv_blend_rock_moss': dict(
        src='materials/de_ancient/hr_ancient_blend_groundrock01-groundmoss02-wet-b.vmat', l1='rock', l2='moss',
        rough=dict(add=0.28, lo=0.6, hi=1.0), rough2=dict(mean=0.91, gain=1.0, lo=0.72, hi=1.0), tone=None,
        wet=WET, extra=dict(OVERLAY, g_flTexCoordRotation2='29.0'),
        model=False),
}


def macro_texture(path, res=1024, seed=23):
    """the macro colour overlay: periodic (FFT) noise, 0.5 grey = no change; low frequencies only (one picture per 4096 u in the map,
    features 300-2000 u), a slight warm / cool drift between the channels; std 0.045 = about +-9 % brightness at 2 sigma"""
    rng = np.random.RandomState(seed)
    fy = np.fft.fftfreq(res)[:, None] * res; fx = np.fft.fftfreq(res)[None, :] * res
    f = np.hypot(fx, fy); amp = np.where((f >= 2) & (f <= 14), 1.0 / np.maximum(f, 1) ** 1.2, 0.0)
    def field(s):
        r = np.random.RandomState(s)
        n = np.real(np.fft.ifft2(amp * np.exp(2j * np.pi * r.rand(res, res))))
        return (n - n.mean()) / (n.std() + 1e-9)
    lum = field(seed); hue = field(seed + 1)
    img = np.stack([lum + 0.25 * hue, lum, lum - 0.25 * hue], -1) * 0.045 + 0.5
    Image.fromarray((img.clip(0, 1) * 255 + 0.5).astype(np.uint8)).save(path)
    return float(img.std())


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
        if kind == 'roughness' and (layer == '1' or rc.get('rough2')):
            r = np.asarray(im.convert('L'), np.float32) / 255.0; R = rc['rough'] if layer == '1' else rc['rough2']
            nr = (R['mean'] + R['gain'] * (r - r.mean())) if 'mean' in R else (r + R['add'])
            nr = nr.clip(R['lo'], R['hi'])
            Image.fromarray((nr * 255 + 0.5).astype(np.uint8)).save(os.path.join(d, fn))
            stats.append('%s %s roughness: mean %.3f -> %.3f (5-95 %% %.2f-%.2f -> %.2f-%.2f)' % (name, rc['l1'] if layer == '1' else rc['l2'], r.mean(), nr.mean(),
                         *np.percentile(r, [5, 95]), *np.percentile(nr, [5, 95])))
        elif layer == '1' and kind == 'color' and rc.get('tone') is not None:
            old = np.asarray(im.convert('RGB'), np.float32) / 255.0
            nb = retone(old, rc['tone'], rc['keep_hue'])
            Image.fromarray((nb * 255 + 0.5).astype(np.uint8)).save(os.path.join(d, fn))
            stats.append('%s %s colour: mean %s -> %s' % (name, rc['l1'], old.reshape(-1, 3).mean(0).round(3), nb.reshape(-1, 3).mean(0).round(3)))
        else:
            shutil.copyfile(os.path.join(tmp, p.replace('/', os.sep)), os.path.join(d, fn))
        new[k] = REL + '/' + fn
        sh = os.path.join(d, 'mv_%s_%s.png' % (rc.get('share'), kind)) if rc.get('share') else None
        if sh and os.path.isfile(sh) and open(sh, 'rb').read() == open(os.path.join(d, fn), 'rb').read():   # the same texture: one copy
            os.remove(os.path.join(d, fn)); new[k] = REL + '/' + os.path.basename(sh)
    txt = src
    for k, v in new.items(): txt = re.sub(r'("%s"\s+)"[^"]+"' % k, lambda m_: m_.group(1) + '"%s"' % v, txt)
    for k, v in rc['wet'].items(): txt = set_kv(txt, k, v)
    extra = dict(rc.get('extra', {}))
    if rc.get('layer3') == 'l1':                                                    # layer 3: layer 1's textures again
        for k in [k_ for k_ in new if k_.endswith('1')]: extra[k[:-1] + '3'] = new[k]
    for k, v in extra.items(): txt = set_kv(txt, k, v)
    if 'TextureSharedColorOverlay' in extra:
        stats.append('%s macro overlay %s std %.3f' % (name, MACRO, macro_texture(os.path.join(out, MACRO.replace('/', os.sep)))))
        new['TextureSharedColorOverlay'] = MACRO
    txt = re.sub(r'\n\t"MaterialLayers"\n\t\{[^}]*\}', '', txt)                 # editor-only references to Valve's layer vmats
    txt = re.sub(r'\n\t"MaterialLayerReferenceShaderId_\d"\t"[^"]*"', '', txt)
    hdr = ("// mg_monsoon: Valve's %s, dry roughness 0.85-0.95, wetness only where the vertex paint's z says wet, repeats broken by rotated scales and a macro overlay (tools/mv_ground.py, overhaul 6 W6, AI-generated)\n" % rc['src']
           if not rc.get('single') else "// mg_monsoon: Valve's %s, dry roughness %.2f, wetness %s (tools/mv_ground.py, overhaul 6 W6 fix pass, AI-generated)\n"
           % (rc['src'], rc['rough']['mean'], 'off' if rc.get('extra', {}).get('F_WETNESS') == '0' else 'strength %s toward %s' % (WET['g_fWetnessStrength'], WET['g_fPuddleRoughness'])))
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
