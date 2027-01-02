"""g2_vmats.py: the .vmat files of the winter ground set and ground2.json. Shader, keys and forms are exactly those of tools/gen/ground_own.blend + winter_mats.ground (csgo_environment_blend, F_USE_NEW_BLENDING, three layers with
height, wetness by paint z, macro picture, snow glint), which the PC has compiled for v23; only the pictures, sizes and turns are others. Overlays: ground_own.overlay (csgo_static_overlay, lit). AI-generated for skink52."""
import json, os
import numpy as np
import g2_table as TB
REL = 'materials/coldfront/ground2'; MAPS = (('Color', 'color'), ('Normal', 'normal'), ('Roughness', 'rough'), ('AmbientOcclusion', 'ao'), ('Height', 'height'))
WET = ('sett', 'cobble', 'asphalt', 'slab', 'edge', 'ice')
v2 = lambda s: '[%.5f %.5f 0.0 0.0]' % (s, s)


def params(key):
    M = TB.MAT[key]; u = TB.unit(key); L = M['L']; wet = L[0].split('_')[0] in WET
    P = {'F_USE_NEW_BLENDING': '1', 'F_WETNESS': '1', 'F_ENABLE_LAYER_3': '1', 'F_SHARED_COLOR_OVERLAY': '1', 'g_bFogEnabled': '1', 'g_flModelTintAmount': '1.0', 'g_vColorTint': '[1.0 1.0 1.0 0.0]', 'g_nTextureAddressModeU': '0', 'g_nTextureAddressModeV': '0'}
    P.update(g_fWetnessStrength='0.85', g_fWetEdgeStrength='0.20', g_fWetEdgeSpread='0.08', g_fPuddleRoughness='0.10' if wet else '0.16', g_fPuddleStrength='0.60', g_fPuddleBlendSoftness='0.15', g_fRainStrength='0.0', g_fRippleStrength='0.0', g_bWetnessUseHeightmapAdjustments='1',
        g_nColorOverlayUVSet='1', g_nColorOverlayMode='0', g_flOverlayBrightnessContrast='1.0', g_flOverlayDarknessContrast='1.0', g_flOverlayTexCoordRotation='23.0', g_vOverlayTexCoordScale=v2(u / 4096), g_vOverlayTexCoordCenter='[0.0 0.0 0.0 0.0]', g_vOverlayTexCoordOffset='[0.0 0.0 0.0 0.0]',
        g_vColorOverlayLayerStrengths='[1.0 1.0 1.0 0.0]', TextureSharedColorOverlay=REL + '/cf_g2_macro.png')
    for i, n in enumerate(L):
        k = str(i + 1); P.update({'Texture%s%s' % (a, k): '%s/cf_g2_%s_%s.png' % (REL, n, b) for a, b in MAPS})
        P.update({'g_vTexCoordScale' + k: v2(u / TB.LAYER[n][1]), 'g_flTexCoordRotation' + k: '%.1f' % TB.turn(key, i), 'g_vTexCoordCenter' + k: '[0.0 0.0 0.0 0.0]', 'g_vTexCoordOffset' + k: '[0.0 0.0 0.0 0.0]', 'g_nUVSet' + k: '1', 'TextureMetalness' + k: '[0.0 0.0 0.0 0.0]', 'TextureTintMask' + k: '[1.0 1.0 1.0 0.0]', 'g_flWetnessDarkeningStrength' + k: '1.0'})
        if i: P.update({'g_flBlendSoftness' + k: '%.3f' % TB.soft(key)[i - 1], 'g_flUnderlyingHeightMapInfluence' + k: '%.1f' % TB.infl(key)[i - 1], 'g_flHeightMapScale' + k: '1.00', 'g_flHeightMapZeroPoint' + k: '0.50'})
        if n in ('snow', 'trod', 'slush'): P['g_bSnowLayer' + k] = '1'
    P.update(g_flBlendSoftnessDistanceModifierStrength='1.0', g_vPuddleSedimentColor='[0.666667 0.698039 0.721569 0.0]', g_fPuddleSedimentOpacity='0.0' if wet else '0.2', g_flSnowGlintIntensity='0.5', g_flSnowGlintSparkle='1.0', g_flSnowGlintTwinkleAmount='0.02', g_flSnowGlintTwinkleSpeed='5.0')
    return P


def text(shader, P, snd, what):
    return '// mg_coldfront %s (models/ground/g2_vmats.py, AI-generated)\n"Layer0"\n{\n\t"shader"\t"%s.vfx"\n%s\t"SystemAttributes"\n\t{\n%s\t}\n}\n' % (what, shader, ''.join('\t"%s"\t"%s"\n' % q for q in P.items()), ''.join('\t\t"PhysicsSurfaceProperties%s"\t"%s"\n' % (k or '', v) for k, v in enumerate(snd)))


def overlay(name, tile_v=False):
    """name: cf_g2_<name>_{color,mask,normal,rough}.png. u repeats always, v only when asked"""
    return ('// mg_coldfront %s (models/ground/g2_vmats.py, AI-generated)\nLayer0\n{\n\tshader "csgo_static_overlay.vfx"\n\tF_BLEND_MODE 1\n\tF_LIT 1\n\tg_flModelTintAmount "1.000"\n\tg_fTextureColorBrightness "1.000"\n\tg_fTextureColorContrast "1.000"\n\tg_fTextureColorSaturation "1.000"\n'
        '\tg_vColorTint "[1.000000 1.000000 1.000000 0.000000]"\n\tTextureColor "%s/cf_g2_%s_color.png"\n\tg_bFogEnabled "1"\n\tg_nTextureAddressModeU "0"\n\tg_nTextureAddressModeV "%d"\n\tg_flOpacityScale "1.000"\n\tTextureTranslucency "%s/cf_g2_%s_mask.png"\n'
        '\tTextureNormal "%s/cf_g2_%s_normal.png"\n\tTextureRoughness "%s/cf_g2_%s_rough.png"\n\tTextureMetalness "materials/default/default_metal.tga"\n}\n') % (name, REL, name, 0 if tile_v else 1, REL, name, REL, name, REL, name)


# ---------------------------------------------------------------- what the shader does with the paint (winter_mats.weight3, from the decompiled shader)
def weight(p, h, under, soft, infl, scale=1.0, zero=.5):
    """share of a layer for its paint p, its height h and the height below it (under = height - .5)"""
    sat = lambda v: np.clip(v, 0, 1); p = sat(1.1 * np.asarray(p, float) - .05); d = (h - zero) * scale + 2 * p - 1 - infl * under; s = np.clip(soft, 1e-4, 1); a = s * .25; b = .02 + a
    w = sat(.5 + d / (2 * s)); hi = sat((sat(p + d * .1 + .2) - (.98 - a)) / b); w = w + (1 - w) * hi; lo = sat((b - sat(p + d * .05 - .05)) / b); return sat(w * (1 - lo))


def table(key, folder, which=2):
    """mean share of layer C (which = 2) or B (1) for 41 paint values, over the real height pictures; C over a half and half mixture of A and B as winter_mats.table"""
    from PIL import Image
    r = np.random.default_rng(3); q = r.uniform(0, 4096, (24000, 2)); L = TB.MAT[key]['L']; g = []
    for i in range(3):
        a = np.radians(TB.turn(key, i)); P = np.asarray(Image.open('%s/cf_g2_%s_height.png' % (folder, L[i])), float) / 255; n = len(P); x, y = (q / TB.LAYER[L[i]][1]).T; X, Y = x * np.cos(a) - y * np.sin(a), x * np.sin(a) + y * np.cos(a); g.append(P[(Y * n).astype(int) % n, (X * n).astype(int) % n])
    under = g[0] if which == 1 else np.where(r.random(len(q)) < .5, g[0], g[1]); return [round(float(weight(p, g[which], under - .5, TB.soft(key)[which - 1], TB.infl(key)[which - 1]).mean()), 4) for p in np.linspace(0, 1, 41)]


def write(out, overlays=()):
    """all .vmat files whose pictures are there, and ground2.json in the form of winter.json: g[key] = [path, units, pixels], table[key] = share of snow for 41 paint values, share_b[key] = the same for layer B"""
    d = '%s/%s' % (out, REL); own = dict(g={}, table={}, share_b={}, m={}); miss = []
    for k in TB.MAT:
        if any(not os.path.exists('%s/cf_g2_%s_height.png' % (d, n)) for n in TB.MAT[k]['L']): miss.append(k); continue
        p = 'cf_g2_%s.vmat' % k
        with open('%s/%s' % (d, p), 'w', newline='\n') as f: f.write(text('csgo_environment_blend', params(k), TB.sound(k), k + ': ' + ' / '.join(TB.MAT[k]['L'])))
        own['g'][k] = ['%s/%s' % (REL, p), TB.unit(k), 2048]; own['table'][k] = table(k, d); own['share_b'][k] = table(k, d, 1)
    for n, size, px in overlays:
        with open('%s/cf_g2_%s.vmat' % (d, n), 'w', newline='\n') as f: f.write(overlay(n))
        own['m'][n] = ['%s/cf_g2_%s.vmat' % (REL, n), size, px]
    with open(out + '/ground2.json', 'w') as f: json.dump(own, f, indent=1)
    return own, miss
