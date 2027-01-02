"""vmats.py: writes the .vmat files and materials.json. Key names and forms are those of projects/monsoon-cs2/tools/mv_ground.py (csgo_environment_blend, three layers, wetness, macro overlay)
and trenchwarfare p_craters.py (csgo_static_overlay), which were made from decompiled files. AI-generated (Claude) for skink52.

  python vmats.py --template <decompiled Valve blend .vmat>     safest on the PC: takes every key from that file (mv_ground.decompile gives it, for example
      materials/de_ancient/hr_ancient_blend_groundmud03-groundgrass_01_wet.vmat) and sets ours over it. Without it the files hold only the keys we know."""
import json, os, re, sys
import table as TB
REL = 'materials/coldfront/ground'
WET = dict(F_WETNESS='1', g_fWetnessStrength='0.90', g_fWetEdgeStrength='0.15', g_fWetEdgeSpread='0.05', g_fPuddleRoughness='0.12', g_fPuddleStrength='0.35', g_fPuddleBlendSoftness='0.15', g_fRainStrength='0.0', g_fRippleStrength='0.0', g_bWetnessUseHeightmapAdjustments='1')
OVER = dict(F_SHARED_COLOR_OVERLAY='1', g_nColorOverlayUVSet='1', g_nColorOverlayMode='0', g_flOverlayBrightnessContrast='1.0', g_flOverlayDarknessContrast='1.0', g_flOverlayTexCoordRotation='23.0', g_vOverlayTexCoordCenter='[0.0 0.0 0.0 0.0]', g_vOverlayTexCoordOffset='[0.0 0.0 0.0 0.0]',
            g_vColorOverlayLayerStrengths='[1.0 1.0 1.0 0.0]', TextureSharedColorOverlay=REL + '/cf_ground_macro.png')
MAPS = (('Color', 'color'), ('Normal', 'normal'), ('Roughness', 'rough'), ('AmbientOcclusion', 'ao'), ('Height', 'height'))
v2 = lambda s: '[%.5f %.5f 0.0 0.0]' % (s, s)


def params(key, M):
    """a blend material as an ordered table. The mesh's UV is 1 repeat = the unit of layer A; layers of another size get a scale"""
    # turned about UV 0, not the middle: then a layer that two materials of different size share lies in the same place in both
    u = TB.LAYER[M['layers'][0]][1]; P = dict(OVER, g_vOverlayTexCoordScale=v2(u / 4096)); P.update(WET, **M.get('wet', {})); L = list(M['layers']); L[1] = L[1] or L[0]                 # an unused layer B repeats A
    P['F_ENABLE_LAYER_3'] = '1' if L[2] else '0'
    for i, n in enumerate(L):
        if not n: continue
        k = str(i + 1); sc, ro = M.get('xf', {}).get(i, (1.0, 0.0)); P.update({'Texture%s%s' % (a, k): '%s/cf_%s_%s.png' % (REL, n, b) for a, b in MAPS})
        P.update({'g_vTexCoordScale' + k: v2(u / TB.LAYER[n][1] * sc), 'g_flTexCoordRotation' + k: '%.1f' % ro, 'g_vTexCoordCenter' + k: '[0.0 0.0 0.0 0.0]', 'g_vTexCoordOffset' + k: '[0.0 0.0 0.0 0.0]', 'g_nUVSet' + k: '1', 'g_bMetalness' + k: '0', 'g_bModelTint' + k: '0', 'TextureMetalness' + k: '[0.0 0.0 0.0 0.0]',
                  'TextureTintMask' + k: '[1.0 1.0 1.0 0.0]', 'g_fTextureColorBrightness' + k: '%.2f' % TB.bright(M, i), 'g_flWetnessDarkeningStrength' + k: '1.0'})
        if i: P['g_flBlendSoftness' + k] = '%.2f' % TB.soft(M, i)
    return P


def has(text, k, v): return len(re.findall(r'(?m)^\s*"?%s"?\s+"%s"\s*$' % (re.escape(k), re.escape(v)), text)) == 1


def blend_text(P, template=None, note='', surface='concrete'):
    head = '// mg_coldfront %s (models/ground/vmats.py, AI-generated)\n' % note
    if template:
        t = template; new = []
        for k, v in P.items():
            if re.search(r'(?m)^\s*"?%s"?\s+"' % k, t): t = re.sub(r'(?m)^(\s*"?%s"?\s+)"[^"]*"' % k, lambda m: m.group(1) + '"%s"' % v, t)
            else: new.append('\t"%s"\t"%s"\n' % (k, v))
        t = re.sub(r'(?m)^(\s*"?shader"?\s+"[^"]*"[^\n]*\n)', lambda m: m.group(1) + ''.join(new), t, count=1); t = re.sub(r'\n\s*"?MaterialLayers"?\s*\n\s*\{[^}]*\}', '', t); t = re.sub(r'\n\s*"?MaterialLayerReferenceShaderId_\d"?\s+"[^"]*"', '', t)
        if 'PhysicsSurfaceProperties' in t: t = re.sub(r'("?PhysicsSurfaceProperties"?\s+)"[^"]*"', lambda m: m.group(1) + '"%s"' % surface, t)
        else: k = t.rindex('}'); t = t[:k] + '\tSystemAttributes\n\t{\n\t\tPhysicsSurfaceProperties "%s"\n\t}\n' % surface + t[k:]
    else: t = 'Layer0\n{\n\tshader "csgo_environment_blend.vfx"\n' + ''.join('\t%s "%s"\n' % q for q in P.items()) + '\tSystemAttributes\n\t{\n\t\tPhysicsSurfaceProperties "%s"\n\t}\n}\n' % surface
    bad = [k for k, v in P.items() if not has(t, k, v)]
    if bad: raise SystemExit('vmats: %s did not get its value from the template: %s' % (note, ', '.join(bad)))
    return head + t


def kept(template):
    """colour keys of the template that would tint our pictures: to be looked at by a person"""
    return [(k, v) for k, v in re.findall(r'(?m)^\s*"?(\w*(?:Tint|Saturation|Contrast|Brightness)\w*)"?\s+"([^"]*)"', template) if k not in params('cf_g_fan', TB.MAT['cf_g_fan']) and set(re.findall(r'-?[\d.]+', v)) - {'0', '1', '0.0', '1.0', '0.000', '1.000', '0.000000', '1.000000'}]


def overlay_text(name, o, note=''):
    return ('// mg_coldfront %s (models/ground/vmats.py, AI-generated)\nLayer0\n{\n\tshader "csgo_static_overlay.vfx"\n\tF_BLEND_MODE 1\n\tg_flModelTintAmount "1.000"\n\tg_fTextureColorBrightness "1.000"\n\tg_fTextureColorContrast "1.000"\n\tg_fTextureColorSaturation "1.000"\n\tg_vColorTint "[1.000000 1.000000 1.000000 0.000000]"\n'
            '\tTextureColor "%s/%s_color.png"\n\tg_bFogEnabled "1"\n\tg_nTextureAddressModeU "%d"\n\tg_nTextureAddressModeV "1"\n\tg_flOpacityScale "1.000"\n\tTextureTranslucency "%s/%s_mask.png"\n}\n') % (note, REL, name, 0 if o.get('tile') else 1, REL, name)


def rows():
    out = {}
    for k, M in TB.MAT.items():
        out[k] = dict(vmat='%s/%s.vmat' % (REL, k), shader='csgo_environment_blend', units=TB.LAYER[M['layers'][0]][1], layers=[n and dict(name=n, maps={b: '%s/cf_%s_%s.png' % (REL, n, b) for _, b in MAPS}, units=TB.LAYER[n][1]) for n in M['layers']], paint=dict(x=M['x'], y=M['y'], z='wetness 0..1'), replaces=M['role'], surface=TB.surface(M))
    for k, o in TB.DECAL.items(): out[k] = dict(vmat='%s/%s.vmat' % (REL, k), shader='csgo_static_overlay', size=o['size'], tiles_along_u=bool(o.get('tile')), what=o['what'])
    return out


def write(out, layers=None, template=None):
    d = os.path.join(out, REL); os.makedirs(d, exist_ok=True); T = {k: blend_text(params(k, M), template, '%s: %s' % (k, ' / '.join(str(n) for n in M['layers'])), TB.surface(M)) for k, M in TB.MAT.items()}; T.update({k: overlay_text(k, o, o['what']) for k, o in TB.DECAL.items()})
    for f in os.listdir(d):
        if f.endswith('.vmat'): os.remove(os.path.join(d, f))
    for k, t in T.items(): open(os.path.join(d, k + '.vmat'), 'w', newline='\n').write(t)
    json.dump(rows(), open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'materials.json'), 'w'), indent=1); print('%d .vmat files' % len(T))
    if template:
        for k, v in kept(template): print('  kept from the template, look at it: %s %s' % (k, v))


if __name__ == '__main__':
    t = open(sys.argv[sys.argv.index('--template') + 1], encoding='utf-8').read() if '--template' in sys.argv else None; write(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out', 'addon'), template=t)
