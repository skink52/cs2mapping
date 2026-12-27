"""stain.py: water, dirt, salt, rust and cracks on the walls of mg_coldfront: one see-through sheet cf_stain (1024 x 1024: colour, alpha, roughness) and its material. All computed, no picture used.
Material as models/tanks/decalkit.py writes it (F_TRANSLUCENT with F_DEPTH_BIAS, the form of Valve's own truck and number signs). stain.py [OUT]. AI-generated (Claude) for skink52. Not compiled when written."""
import os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
N = 1024; REL = 'materials/coldfront/front'
# splash and rust stay below 60 % strength (skink52's lead, 28 Dec 2026)
# x, y, w, h in the picture; splash tiles along x (its cell is the whole width), 96 u to the width and 28 u high
CELLS = {'splash': (0, 0, 1024, 224), 'sill0': (0, 232, 248, 360), 'sill1': (256, 232, 248, 360), 'pipe': (512, 232, 160, 784), 'hair': (688, 232, 48, 784), 'shade': (752, 232, 48, 96), 'rust': (0, 600, 120, 416), 'wet': (128, 600, 376, 416)}


def uv(name, u, v, pad=3): x, y, w, h = CELLS[name]; pad = 1 if name in ('hair', 'shade') else pad; return ((x + (0 if name == 'splash' else pad) + u * (w - (0 if name == 'splash' else 2 * pad))) / N, (y + h - pad - v * (h - 2 * pad)) / N)


def noise(h, w, sx, sy, seed, wrap=False):
    g = np.random.default_rng(seed).standard_normal((h, w)); q = ndi.gaussian_filter(g, (sy, sx), mode=('nearest', 'wrap') if wrap else 'nearest'); return q / (np.abs(q).max() + 1e-9)


def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def cell(name):
    """(colour 0..1, alpha 0..1, roughness 0..1)"""
    x, y, w, h = CELLS[name]; V, U = np.mgrid[0:h, 0:w].astype('f4'); u, v = U / w, 1 - V / h; C = lambda *q: np.array(q, 'f4'); col = np.ones((h, w, 3), 'f4') * C(.085, .078, .066); r = np.full((h, w), .62, 'f4')
    if name == 'splash':                                         # thrown up by carts and boots: dark below, ragged above, the salt stays as a pale line where the wet ended
        e = .58 + .20 * noise(h, w, 60, 400, 1, True) + .13 * noise(h, w, 14, 300, 2, True); fine = noise(h, w, 3, 3, 3, True); a = (1 - ss(e - .22, e + .02, v)) * (.93 + .3 * noise(h, w, 9, 16, 4, True)); dots = ndi.gaussian_filter((np.random.default_rng(5).random((h, w)) > .9972).astype('f4'), (2.4, 2.0), mode=('nearest', 'wrap')); a = np.maximum(a, np.clip(dots * 24, 0, .7) * (1 - ss(e, .97, v)))
        s = np.exp(-((v - e) / .055) ** 2) * (.80 + .5 * noise(h, w, 22, 8, 6, True) + .3 * fine); s = np.clip(s * np.clip(.62 + 1.5 * noise(h, w, 40, 400, 7, True), .12, 1), 0, 1); col = col * (1 + .35 * fine[..., None]) * (1 - s[..., None]) + C(.68, .68, .65) * s[..., None]; a = np.maximum(a * .57, s * .24); r = .62 - .28 * (1 - ss(0, .3, v)) + .25 * s; a *= ss(1.0, .93, v)
    elif name in ('sill0', 'sill1'):                             # runs below a sill: strongest at its two ends, where the drip edge stops
        k = 10 if name == 'sill0' else 20; q = noise(h, w, 2.6, 170, k); q2 = noise(h, w, 9, 260, k + 1); q3 = noise(h, w, 24, 400, k + 5); ends = np.exp(-((u - .09) / .055) ** 2) + np.exp(-((u - .91) / .06) ** 2); l = np.clip(.46 + .26 * ends * (1 + q3) + .55 * q2 + .34 * q, .06, 1.0); a = (1 - ss(l * .35, l, 1 - v)) * np.clip(.50 + .26 * ends + .85 * q + .3 * q3, 0, .92); a *= ss(0, .05, u) * ss(1, .95, u) * ss(0, .04 + .16 * q3, 1 - v); col = col * (1.15 + .3 * noise(h, w, 6, 30, k + 2)[..., None])
    elif name == 'pipe':                                         # a leaking joint: wet dark, a green edge, lime
        m = .5 + .09 * noise(h, w, 400, 60, 30); d = np.abs(u - m) / (.15 + .30 * (1 - v) + .10 * noise(h, w, 400, 34, 31)); a = (1 - ss(.45, 1.0, d)) * (.62 + .35 * noise(h, w, 4, 120, 32)); g = np.exp(-((d - .72) / .22) ** 2) * np.clip(.5 + .8 * noise(h, w, 14, 40, 33), 0, 1); col = col * (1 - g[..., None]) + C(.105, .135, .062) * g[..., None]; s = np.clip(noise(h, w, 2.4, 60, 34) - .42, 0, 1) * 1.7 * (d < .5); col = col * (1 - s[..., None]) + C(.56, .55, .50) * s[..., None]; a *= ss(1, .95, v) * ss(0, .06, v); r = .62 - .30 * (d < .6)
    elif name == 'rust': q = noise(h, w, 3.0, 150, 40); m = np.exp(-((u - .5 - .04 * noise(h, w, 300, 50, 41)) / .17) ** 2); a = np.minimum(.56, m * np.clip(.62 + .5 * q, 0, 1)) * (1 - ss(.35, 1.0, 1 - v)); col[:] = C(.235, .105, .042); col *= (1 + .3 * q)[..., None]; a *= ss(1, .97, v)
    elif name == 'wet': q = noise(h, w, 40, 44, 50) + .4 * noise(h, w, 11, 11, 51); d = np.hypot((u - .5) / .5, (v - .42) / .5) + .30 * q; a = (1 - ss(.55, .92, d)) * .5; e = np.exp(-((d - .86) / .05) ** 2) * .5; col = col * 1.6 * (1 - e[..., None]) + C(.66, .65, .60) * e[..., None]; a = np.maximum(a, e * .55); a *= ss(0, .06, u) * ss(1, .94, u) * ss(0, .06, v) * ss(1, .94, v)
    elif name == 'hair':                                         # a hairline: 16 px to the unit across, so .3 to .8 u of dark line that wanders in its strip, breaks off for a moment here and there; wraps along its length
        ax = lambda s, k: ndi.gaussian_filter1d(np.random.default_rng(k).standard_normal(h), s, mode='wrap'); n1 = lambda q: q / np.abs(q).max(); m = .5 + .13 * n1(ax(16, 71)) + .05 * n1(ax(4, 72)); th = (.105 + .055 * n1(ax(20, 73)))[:, None]; d = np.abs(u - m[:, None])
        a = (1 - ss(th * .55, th, d)) * np.clip(1.05 + .5 * n1(ax(26, 74)), .45, 1)[:, None] * .86; a = np.maximum(a, .10 * (1 - ss(.10, .42, d))); a *= ss(0, .08, u) * ss(1, .92, u); col[:] = C(.036, .031, .026); r[:] = .9
    elif name == 'shade': a = .62 * v ** 1.5; col[:] = C(.03, .026, .022); r[:] = .9      # the shadow under a broken edge: dark at the top of the cell
    return np.clip(col, 0, 1), np.clip(a, 0, 1), np.clip(r * np.ones((h, w)), 0, 1)


def build(out):
    d = os.path.join(out, REL); os.makedirs(d, exist_ok=True); col, al, ro = np.ones((N, N, 3), 'f4') * .1, np.zeros((N, N), 'f4'), np.full((N, N), .7, 'f4')
    for n, (x, y, w, h) in CELLS.items(): c, a, r = cell(n); s = np.s_[y:y + h, x:x + w]; col[s], al[s], ro[s] = c, a, r
    E = lambda c: np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-6) ** (1 / 2.4) - .055); U8 = lambda q: (np.clip(q, 0, 1) * 255 + .5).astype('uint8')
    Image.fromarray(U8(E(col))).save(d + '/cf_stain_color.png'); Image.fromarray(U8(al)).save(d + '/cf_stain_trans.png'); Image.fromarray(U8(ro)).save(d + '/cf_stain_rough.png')
    L = ['shader "csgo_complex.vfx"', '', 'F_TRANSLUCENT 1', 'F_DEPTH_BIAS 1', 'F_SPECULAR 1', 'g_bFogEnabled "1"', 'g_flMetalness "0.000"', 'g_flModelTintAmount "0.000"', 'TextureColor "%s/cf_stain_color.png"' % REL, 'TextureTranslucency "%s/cf_stain_trans.png"' % REL, 'TextureRoughness "%s/cf_stain_rough.png"' % REL, 'TextureAmbientOcclusion "materials/default/default_ao.tga"', 'TextureNormal "materials/default/default_normal.tga"']
    open(d + '/cf_stain.vmat', 'w', newline='\n').write('// AI-generated (Claude) for skink52\nLayer0\n{\n\t%s\n}\n' % '\n\t'.join(L)); lamps(out); return d


# ---------------------------------------------------------------- lit windows: not every lamp the same yellow. The pane is the one of the house kit (its atlas b, the cell winlit), only what glows differs
TONES = {'bulb': ((1.0, .84, .60), 1.5, 1.0), 'lamp': ((1.0, .56, .22), 1.05, 1.0), 'blue': ((.50, .66, 1.0), .55, .12), 'candle': ((1.0, .44, .13), .42, .9)}      # a bulb behind a curtain, a kerosene lamp turned low, a television, the one candle


def lamps(out):
    t = 'materials/coldfront/houses/cf_house_b_'
    for n, (c, b, k) in TONES.items():
        L = ['shader "csgo_complex.vfx"', '', 'F_SPECULAR 1', 'F_METALNESS_TEXTURE 1', 'F_SELF_ILLUM 1', 'TextureSelfIllumMask "%sglowmask.png"' % t, 'g_flSelfIllumScale "1.000"', 'g_flSelfIllumBrightness "%.3f"' % b, 'g_flSelfIllumAlbedoFactor "%.3f"' % k, 'g_vSelfIllumTint "[%.6f %.6f %.6f 0.000000]"' % c, 'TextureColor "%scolor.png"' % t, 'TextureNormal "%snormal.png"' % t, 'TextureRoughness "%srough.png"' % t, 'TextureMetalness "%smetal.png"' % t, 'TextureAmbientOcclusion "%sao.png"' % t]
        open('%s/%s/cf_lit_%s_glow.vmat' % (out, REL, n), 'w', newline='\n').write('// AI-generated (Claude) for skink52\nLayer0\n{\n\t%s\n}\n' % '\n\t'.join(L))


if __name__ == '__main__': print(build(sys.argv[1] if len(sys.argv) > 1 else os.environ.get('COLDFRONT_FRONT', 'F:/CS2Offload/coldfront_work_20261228/front') + '/addon'))
