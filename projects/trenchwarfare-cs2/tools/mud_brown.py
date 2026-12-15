"""Brown, less glossy mud (15 Dec 2026, skink52: "mud is a bit too reflective / not brown enough").

The battlefield ground was Valve's de_ancient blend hr_ancient_blend_groundmud03-groundgrass_01_wet: a grey-beige mud (mean colour
0.42 0.40 0.37), roughness about 0.49 and full wetness (puddle roughness 0.02), which read as wet grey glass under the night light.
This writes our own copies:
  materials/tw/ground/tw_blend_mud_grass.vmat   the terrain blend (csgo_environment_blend, same layers and UV scale): the mud layer
                                                recoloured brown, rougher, wetness 0.4 (puddles 0.12 roughness), the vertex tint now
                                                reaching the mud too (it had a tint mask of 0, so the generator's darker wet patches
                                                never showed on it); the grass layer is Valve's, unchanged
  materials/models/tw/stock/mud_brown.vmat      the same brown mud for props (csgo_complex): revetment earth lips, the shelter, the
                                                fallen trees' root plates (stock.py key 'mud')
Sources: the game's vmat_c decompiled with Source2Viewer-CLI (textures dumped as PNG), so the layers' normal / roughness / height are
Valve's exactly. Output: <out>/materials/... (default out/step26/addon) and a sheet <out>/../mud_brown_compare.png (old | new).

usage: python tools/mud_brown.py [--out out/step26/addon] [--s2v C:/source2/apps/s2v_cli_21.2/Source2Viewer-CLI.exe]
Level: "simulated" (texture statistics, the compare sheet); not seen in CS2. AI-generated (Claude) for skink52.
"""
import argparse, os, re, shutil, subprocess, sys, tempfile
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
STOCK_VMAT = 'materials/de_ancient/hr_ancient_blend_groundmud03-groundgrass_01_wet.vmat'
PAK = r'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive\game\csgo\pak01_dir.vpk'
S2V = r'C:\source2\apps\s2v_cli_21.2\Source2Viewer-CLI.exe'
REL = 'materials/tw/ground'
BLEND = REL + '/tw_blend_mud_grass.vmat'
MODEL_VMAT = 'materials/models/tw/stock/mud_brown.vmat'

# the look: Flanders clay-mud, dark brown, matt where it is not standing wet
BROWN = np.array([0.345, 0.268, 0.192])      # mean colour of the new mud layer (old: 0.417 0.395 0.367)
KEEP_HUE = 0.22                              # share of the old pixel colour kept (stones, roots stay their own colour)
CONTRAST = 1.18
ROUGH_MEAN, ROUGH_GAIN = 0.70, 0.75          # roughness: old mean 0.49
WET = dict(g_fWetnessStrength='0.4', g_fWetEdgeStrength='0.3', g_fPuddleRoughness='0.12', g_fPuddleStrength='0.8')


def decompile(tmp, s2v):
    r = subprocess.run([s2v, '-i', PAK, '--vpk_filepath', STOCK_VMAT + '_c', '-o', tmp, '-d'], capture_output=True, text=True)
    vm = os.path.join(tmp, STOCK_VMAT.replace('/', os.sep))
    if r.returncode or not os.path.isfile(vm): sys.exit('mud_brown: decompile failed: %s' % (r.stdout[-600:] + r.stderr[-600:]))
    return open(vm, encoding='utf-8').read()


def brown(col):
    lum = col @ np.array([0.3, 0.59, 0.11])
    det = (lum / max(lum.mean(), 1e-3)) ** CONTRAST
    b = BROWN[None, None, :] * det[..., None]
    old = col * (BROWN.mean() / max(col.mean(), 1e-3))
    return (b * (1 - KEEP_HUE) + old * KEEP_HUE).clip(0, 1)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(PROJ, 'out', 'step26', 'addon')); ap.add_argument('--s2v', default=S2V)
    a = ap.parse_args(argv)
    tmp = tempfile.mkdtemp(prefix='mud_brown_')
    try:
        src = decompile(tmp, a.s2v)
        tex = dict(re.findall(r'"(Texture\w+?)"\s+"(materials/[^"]+\.png)"', src))
        d = os.path.join(a.out, REL.replace('/', os.sep)); os.makedirs(d, exist_ok=True)
        new = {}
        for k, p in tex.items():
            layer = k[-1]
            kind = k[len('Texture'):-1].lower()                 # color, ambientocclusion, height, normal, roughness
            name = 'tw_%s_%s.png' % ('mud' if layer == '1' else 'grass', kind)
            im = Image.open(os.path.join(tmp, p.replace('/', os.sep)))
            if layer == '1' and kind == 'color':
                old = np.asarray(im.convert('RGB'), np.float32) / 255.0
                nb = brown(old)
                Image.fromarray((nb * 255 + 0.5).astype(np.uint8)).save(os.path.join(d, name))
                print('  mud colour: mean %s -> %s' % (old.reshape(-1, 3).mean(0).round(3), nb.reshape(-1, 3).mean(0).round(3)))
                cmp_ = np.concatenate([np.asarray(im.convert('RGB').resize((512, 512))), (np.asarray(Image.fromarray((nb * 255).astype(np.uint8)).resize((512, 512))))], 1)
                Image.fromarray(cmp_).save(os.path.join(a.out, '..', 'mud_brown_compare.png'))
            elif layer == '1' and kind == 'roughness':
                r = np.asarray(im.convert('L'), np.float32) / 255.0
                nr = (ROUGH_MEAN + ROUGH_GAIN * (r - r.mean())).clip(0.3, 1.0)
                Image.fromarray((nr * 255 + 0.5).astype(np.uint8)).save(os.path.join(d, name))
                print('  mud roughness: mean %.3f -> %.3f' % (r.mean(), nr.mean()))
            else:
                shutil.copyfile(os.path.join(tmp, p.replace('/', os.sep)), os.path.join(d, name))
            new[k] = REL + '/' + name
        # the blend vmat: Valve's parameters, our textures, less wet, tint on the mud
        out = src
        for k, v in new.items(): out = re.sub(r'("%s"\s+)"[^"]+"' % k, lambda m_: m_.group(1) + '"%s"' % v, out)
        for k, v in WET.items(): out = re.sub(r'("%s"\s+)"[^"]+"' % k, lambda m_: m_.group(1) + '"%s"' % v, out)
        out = re.sub(r'("TextureTintMask1"\s+)"[^"]+"', lambda m_: m_.group(1) + '"[1.0 1.0 1.0 0.0]"', out)
        out = re.sub(r'\n\t"MaterialLayers"\n\t\{[^}]*\}', '', out)                      # editor-only references to Valve's layer vmats
        out = re.sub(r'\n\t"MaterialLayerReferenceShaderId_\d"\t"[^"]*"', '', out)
        hdr = '// mg_trenchwarfare: Valve\'s %s with a brown, rougher, less wet mud layer (tools/mud_brown.py)\n' % STOCK_VMAT
        open(os.path.join(a.out, BLEND.replace('/', os.sep)), 'w', newline='\n').write(hdr + out)
        # the props' mud (csgo_complex), same textures
        md = os.path.join(a.out, os.path.dirname(MODEL_VMAT).replace('/', os.sep)); os.makedirs(md, exist_ok=True)
        lines = ['// brown mud for props: the terrain\'s mud layer (tools/mud_brown.py)', '', 'Layer0', '{', '\tshader "csgo_complex.vfx"', '\tF_SPECULAR 1',
                 '\tTextureColor "%s"' % new['TextureColor1'], '\tTextureNormal "%s"' % new['TextureNormal1'],
                 '\tTextureRoughness "%s"' % new['TextureRoughness1'], '\tTextureAmbientOcclusion "%s"' % new['TextureAmbientOcclusion1'],
                 '\tg_flMetalness "0.000"', '\tg_vColorTint "[1.000000 1.000000 1.000000 0.000000]"', '}']
        open(os.path.join(a.out, MODEL_VMAT.replace('/', os.sep)), 'w', newline='\n').write('\n'.join(lines) + '\n')
        files = sorted([BLEND, MODEL_VMAT] + list(new.values()))
        print('mud_brown: %d files under %s' % (len(files), a.out))
        return files
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == '__main__':
    main()
