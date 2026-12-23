"""October grass and weeds (23 Dec 2026): the stock tufts stood fresh green, the tall weeds almost white, beside brown October trees (seen in CS2). Own copies in straw and brown with a little
faded green left. usage: python tools/bare_grass.py          writes out/step28/addon (tools/build_step28.py calls build() and stages it)
SAME FILE NAMES as the stock models, in models/tw/bare/foliage/, so look_lib.Owner and user_edits.py still know a tuft by its name, and the checks that know plants by the word "foliage" in the path
(check_play.py: a sunk weed cluster is no buried prop) still do. patch_look.py keys (stage 9t_tint) swaps the generated ones, patch_extend_sky.py those of the 3D skybox (none today). What skink52 placed stays stock.
The model is the game's own, decompiled: same mesh, hull, tangents and the vertex paint that drives the wind; only the material's name in it changes. The material is the game's own text
with its own textures: same shader and features (wind, light through the blade, cut-out). These stock models have ONE level of detail.
The colour (measured 23 Dec 2026). The night light on open ground has red / green .60-.85 and blue / green 1.6-2.1: brown trees, a plank, sandbags and trunks beside the tufts agree. So a texture needs red / green of
about 1.8 (linear) to look brown at night; the near beech has 1.6, the maple 2.0, the far poplar card 2.0. With 1.4 the grass would still be olive.
Why a rendercolor broke the stock grass: csgo_foliage (its decompiled pixel shader) puts texture x rendercolor through g_mTextureColorAdjust: a tint, then contrast and saturation around the texture's own AVERAGE
colour. weeds_01a has contrast 2.165: a darker rendercolor falls under that average and clips, green and blue first, then red: yellow, red, black tufts. Here every value of that matrix is the shader's default, which
changes nothing. The meshes and textures come from the game's files on this PC and stay out of git. AI-generated (Claude) for skink52."""
import os, re, shutil, subprocess, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ND
HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE); sys.path.insert(0, HERE)
OUT = os.path.join(PROJ, 'out', 'step28', 'addon'); SRC = os.path.join(PROJ, 'out', 'step28', 'src', 'grass'); MD = 'models/tw/bare/foliage/'; MT = 'materials/models/tw/bare/'
S2V = r'C:\source2\apps\s2v_cli_21.2\Source2Viewer-CLI.exe'      # as in mud_brown.py
NU = 'models/props/de_nuke/hr_nuke/foliage/'; WE = 'models/foliage/weeds/'
STOCK = [NU + 'weed_cluster_01', NU + 'weed_cluster_03', NU + 'tall_weeds_01', WE + 'ground_tall_grass_01a', WE + 'ground_mid_grass_01a']      # every model of look_lib.GRASS in the map
SWAP = {p + '.vmdl': MD + p.split('/')[-1] + '.vmdl' for p in STOCK}
STRAW, BROWN, GREEN = (.504, .389, .248), (.366, .260, .163), (.374, .322, .200)      # sRGB; linear red / green 1.75, 2.0, 1.35, blue / green .40 (near beech 1.6, .53). Counted without gloss: one near black tuft measured 0, a second one did not quite. With gloss the grass turns greyer: gloss_risk in grass_REPORT.md
# material: (seed, share of straw, brown, green, brightness, share of the stock's light and shade kept)
MATS = {'materials/foliage/weeds/weeds_01a': (11, .54, .28, .18, 1.0, .75), 'materials/models/props/de_nuke/hr_nuke/foliage/weeds_01': (13, .36, .46, .18, .95, .80), 'materials/models/props/de_nuke/hr_nuke/foliage/weeds_flowers_01': (17, .30, .62, .08, .95, .85)}
DEFAULTS = {'default_ao': 'materials/default/default_ao.tga', 'default_normal': 'materials/default/default_normal.tga', 'default_mask': 'materials/default/default_mask.tga', 'default_metal': 'materials/default/default_metal.tga',
            'default_color': 'materials/default/default_color.tga', 'perlin_a_z000': 'materials/default/effects/noise/perlin_a_z000.tga'}
NEUTRAL = {'g_fTextureColorBrightness': '1.0', 'g_fTextureColorContrast': '1.0', 'g_fTextureColorSaturation': '1.0', 'g_vTextureColorCorrectionTint': '[1.0 1.0 1.0 0.0]', 'g_vColorTint': '[1.0 1.0 1.0 0.0]'}
LUM = np.array([.30, .59, .11])


def decompile(rel):
    """a stock model or material as source, once per PC (out/step28/src/grass)"""
    import vtexread as X
    p = os.path.join(SRC, *rel.split('/'))
    if not os.path.isfile(p):
        r = subprocess.run([S2V, '-i', os.path.join(X.VPK_DIR, 'pak01_dir.vpk'), '--vpk_filepath', rel + '_c', '-o', SRC, '-d'], capture_output=True, text=True); shutil.rmtree(os.path.join(SRC, 'materials', 'default', 'effects'), ignore_errors=True)      # 256 noise slices the game ships
        if not os.path.isfile(p): sys.exit('bare_grass: decompile of %s failed\n%s' % (rel, (r.stdout + r.stderr)[-500:]))
    return p


def noise(R, shape, s):
    n = ND.gaussian_filter(R.rand(*shape), s, mode='wrap'); return (n - n.mean()) / n.std()


def around(c, a):
    """the nearest drawn colour beside the cut-out, further off the mean of what is drawn: the small mips are made of that part (the stock one is green there)"""
    d, i = ND.distance_transform_edt(a < .5, return_indices=True); w = np.exp(-d / 5)[..., None]; return c[i[0], i[1]] * w + c[a > .4].mean(0) * (1 - w)


def stock_colour(c, t):
    """the stock texture (sRGB) about as its shader shows it: tints, then contrast and saturation around .8 of its average colour (the share that gives the yellow, red and black of the tinted tufts seen in CS2).
    Needed for its light and shade only"""
    v = lambda k, d: [float(x) for x in (re.search(r'"%s"\s+"\[?([^"\]]+)' % k, t) or [0, d])[1].split()][:3]; lin = lambda x: np.where(x <= .04045, x / 12.92, ((x + .055) / 1.055) ** 2.4)
    if 'g_fTextureColorContrast' not in t: return c
    w = np.array([.2126, .7152, .0722]); q = lin(np.array(v('g_vTextureColorCorrectionTint', '1 1 1'))); x = lin(c); p = x.reshape(-1, 3).mean(0) * .8; o = (x * lin(np.array(v('g_vColorTint', '1 1 1'))) * q / (q @ w) - p) * v('g_fTextureColorContrast', '1')[0] + p
    l = (o @ w)[..., None]; o = np.clip(l + (o - l) * v('g_fTextureColorSaturation', '1')[0], 0, 1); return np.where(o <= .0031308, o * 12.92, 1.055 * o ** (1 / 2.4) - .055)


def withered(c, a, seed, straw, brown, green, bright, keep):
    """stock colour (h,w,3) and cut-out -> October: every blade its own share of straw, brown and faded green; brown at the foot, straw at the tip, red stalks stay brown; light and shade from the stock"""
    h, w = a.shape; k = h / 2048; on = a > .4; R = np.random.RandomState(seed); lum = c @ LUM; lab, n = ND.label(ND.binary_dilation(on, iterations=max(1, int(4 * k)))); ix = np.arange(1, n + 1)
    m = np.r_[1, ND.mean(lum, np.where(on, lab, 0), ix)]; m = np.where(np.isfinite(m) & (m > .02), m, lum[on].mean()); d = np.clip(lum / (m[lab] * .7 + lum[on].mean() * .3), .32, 1.8) ** keep
    up = np.zeros((h, w)); stone = np.zeros(n + 1, bool); sat = ND.mean(c.max(-1) - c.min(-1), np.where(on, lab, 0), ix)
    for i, s in enumerate(ND.find_objects(lab)):
        q = lab[s] == i + 1; up[s] = np.where(q, np.linspace(1, 0, s[0].stop - s[0].start)[:, None], up[s]); stone[i + 1] = (on[s] & q).sum() > 25000 * k * k and sat[i] < .06      # a patch of gravel, not a plant
    wide = ND.gaussian_filter(ND.binary_erosion(on, iterations=max(1, int(9 * k))).astype(float), 10 * k) * 4; wide = np.clip(wide, 0, 1)      # broad leaves: no grass grain on them
    grain = lambda: noise(R, (h, w), (max(3, 34 * k), max(.7, 2.6 * k))) * (1 - wide) + noise(R, (h, w), 16 * k) * wide * .7
    blade, b2, patch = grain(), grain(), noise(R, (h, w), 45 * k); red = np.clip((c[..., 0] - c[..., 1]) * 6, 0, 1)
    s_ = np.log(straw) + .55 * blade + .9 * (up - .4); b_ = np.log(brown) - .45 * blade + .45 * patch - .7 * (up - .4) + 1.6 * red; g_ = np.log(green) + .75 * b2 - .55 * patch - .5 * (up - .4) - 1.5 * red
    e = np.exp(1.7 * np.stack([s_, b_, g_], -1)); e /= e.sum(-1, keepdims=True); o = np.clip((e @ np.array([STRAW, BROWN, GREEN])) * (d * bright * (1 + .06 * patch))[..., None], .02, .62)
    o = np.where(stone[lab][..., None], np.clip(lum, .05, .7)[..., None] * .62 * np.array([1.10, .97, .80]), o); return around(o, a)


def materials():
    done = {}
    for v, a_ in MATS.items():
        n = v.split('/')[-1]; t = open(decompile(v + '.vmat'), encoding='utf-8').read(); T = dict(re.findall(r'"((?:Texture|Noise)\w+)"\s+"([^"\[]+)"', t)); im = lambda k: Image.open(os.path.join(SRC, *T[k].split('/')))
        al = np.asarray(im('TextureTranslucency').convert('L'), float) / 255; own = {}
        # the tall weeds let their whole colour through once more from behind (glow = colour in the stock): almost white at night. Dry stalks pass a third of it
        for k, suf in (('TextureColor', 'color'), ('TextureTransmissiveColor', 'glow')):
            if k in T and 'default_' not in T[k]:
                c = np.asarray(im(k).convert('RGB'), float) / 255; own[k] = withered(stock_colour(c, t) if suf == 'color' else c, al, *a_) * (.6 if suf == 'glow' else 1); done[n] = own['TextureColor'], al, c if suf == 'color' else done[n][2]
        os.makedirs(os.path.join(OUT, *MT.split('/')[:-1]), exist_ok=True)
        for k, p in T.items():
            b = os.path.basename(p); d = next((u for q, u in DEFAULTS.items() if b.startswith(q)), None); new = '[0.960000 0.960000 0.960000 0.000000]' if d and k == 'TextureRoughness' else d      # the stock's default: 245 of 255; the source file of that default would read as .5, shiny
            if not d:
                new = MT + n + '_' + dict(TextureColor='color', TextureTranslucency='trans', TextureTransmissiveColor='glow', TextureNormal='normal', TextureRoughness='rough', TextureAmbientOcclusion='ao')[k] + '.png'; q = os.path.join(OUT, *new.split('/'))
                if k in own: Image.fromarray((own[k] * 255).round().astype('u1')).save(q)
                else: shutil.copyfile(os.path.join(SRC, *p.split('/')), q)
            assert t.count('"%s"' % p) >= 1; t = re.sub(r'("%s"\s+)"[^"]+"' % k, lambda m: m[1] + '"%s"' % new, t)
        for k, x in NEUTRAL.items(): t = re.sub(r'("%s"\s+)"[^"]+"' % k, lambda m: m[1] + '"%s"' % x, t)
        open(os.path.join(OUT, *(MT + n + '.vmat').split('/')), 'w', encoding='utf-8', newline='\n').write('// October grass: tools/bare_grass.py, from the stock material of the same name\n' + t)
    return done


def models():
    """the decompiled model with its files under the new name; the one material path in the mesh is a string of its table, so it can change its length"""
    r = {}
    for p in STOCK:
        n = p.split('/')[-1]; f = decompile(p + '.vmdl'); t = open(f, encoding='utf-8').read(); fs = re.findall(r'filename = "([^"]+)"', t); k = 0
        for x in fs:
            b = open(os.path.join(SRC, *x.split('/')), 'rb').read(); y = MD + os.path.basename(x)
            for v in MATS: k += b.count(v.encode() + b'.vmat\0'); b = b.replace(v.encode() + b'.vmat\0', (MT + v.split('/')[-1] + '.vmat').encode() + b'\0')
            q = os.path.join(OUT, *y.split('/')); os.makedirs(os.path.dirname(q), exist_ok=True); open(q, 'wb').write(b); t = t.replace('"%s"' % x, '"%s"' % y)
        if k != 1 or len(re.findall('"RenderMeshFile"', t)) != 1: sys.exit('bare_grass: %s is not the model this was written for (%d materials)' % (p, k))
        open(os.path.join(OUT, *(MD + n + '.vmdl').split('/')), 'w', encoding='utf-8', newline='\n').write(t); r[n] = len(fs)
    return r


def build(): return materials(), models()


if __name__ == '__main__':
    a, b = build()
    for n, (c, al, old) in a.items(): k = al > .4; print('%-18s mean colour %s -> %s' % (n, old[k].mean(0).round(2), c[k].mean(0).round(2)))
    print('models:', b)
