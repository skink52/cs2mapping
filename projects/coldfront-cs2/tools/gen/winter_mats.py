"""winter_mats.py: the snow, slush, ice and frost materials of mg_coldfront, painted by code, and the falling snow.

  python tools/gen/winter_mats.py [--only ground|roofs|tops|panes|marks|ice|far|fx]     writes W_OUT (addon form: vmat + png + vpcf) and winter.json, which use() reads
  use(C)      with ground_look.SNOW = 1 and --own: swaps the ground's materials for the ones with a snow layer, adds the rest to ctx.MATS
  weight3(...)    how much snow csgo_environment_blend shows for a paint value (F_USE_NEW_BLENDING 1), read from the shader of the install; paint_for(key, share) turns it round
Today's materials (ground_own.py) stay as they are: with SNOW = 0 nothing of this file is used. Numbers of the snow layer: Valve's rocky_mossy_ground_1a_snow_blend_1 and
cobblestone_ground_1a_snow_blend_2 (materials/cbble), softer (.12) because our corners lie 32 to 64 u apart. Sounds for each layer as in the same two.
Falling snow: form of trenchwarfare's p_rain.py (player's control point, trace from above: none under roofs), drawn as Valve's rain_fx/snow.vpcf.
Pictures are generated here and never go into the repo. Not compiled, not seen in CS2. AI-generated (Claude) for skink52."""
import json, os, re, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import ground_own as GO

W_OUT = os.environ.get('COLDFRONT_WINTER', 'F:/CS2Offload/coldfront_partb_20261228/winter/addon'); REL = 'materials/coldfront/winter'
D, GD, HD = W_OUT + '/' + REL, GO.OUT + '/' + GO.REL, os.environ.get('COLDFRONT_WORK', 'D:/work/warfare3') + '/own/houses/out/materials/coldfront/houses'
SNOW, UNITS, TURN = 'D5D5E2', 256, 19                                      # ground snow: darker than Valve's E6EEF3 (glare, salt mountain) and less green: the grey sky's light is turquoise (lab, 28 Dec)
SOFT, SCALE3, ZERO3, INFL = .12, 1.0, .5, 2.0
# two kinds of snow, both from Valve's winter set of de_cbble (rocky_ground_1a_snow_blend_1): blown snow (snow_windy_2 with the grain of snow_rough_2) and trodden snow (snow_footsteps_1), a little greyer
KIND = {'snow': ('salt', SNOW, 256), 'trod': ('crust', 'C6C6D1', 200)}
GROUND = ('g_field', 'g_dirt', 'g_mud', 'g_yard', 'g_fan', 'g_sett', 'g_asph', 'g_slab', 'g_base', 'g_ballast', 'g_plough'); WET = ('g_fan', 'g_sett', 'g_asph', 'g_slab', 'g_base'); TROD = WET + ('g_yard', 'g_mud')
# surfaces whose upper side gets snow by paint (roofs, wall tops, boxes): names of ground_own.PLAIN
TOPS = 'tile r_red r_brown r_slate r_scale r_eternit r_felt roof_flat r_tin corrugated planks boards cover concrete stone ashlar rubble plinth g_kerb g_mason sack sack2 canvas iron timber brick debris log sill slab slabs straw'.split()
FAR = {'field': .55, 'meadow': .55, 'far': .55, 'stubble': .60, 'furrow': .55, 'spruce': .38, 'hedge': .30, 'crown': .10}      # share of snow worked into the pictures of what is only seen from afar
GLINT = {'g_flSnowGlintIntensity': '0.5', 'g_flSnowGlintSparkle': '1.0', 'g_flSnowGlintTwinkleAmount': '0.02', 'g_flSnowGlintTwinkleSpeed': '5.0'}
HOUSE = {'tile': (0, 1024, 8, 6.0), 'slate': (1024, 400, 8, 7.0)}            # strip in the kit's roof picture: top row, rows, border, pixels a unit
CELLS = {'win0': (0, 464), 'win1': (472, 464), 'win2': (944, 464), 'win3': (1416, 464), 'winlit': (1888, 464), 'win60': (3568, 520)}; CY, CH = 2704, 648       # its window cells
KINDS = ('heavy', 'heavy2', 'corner', 'wiped')


# ---------------------------------------------------------------- what the shader does with the paint
def weight3(p, h3, under, soft=SOFT, scale=SCALE3, zero=ZERO3, infl=INFL):
    """share of layer 3 where layer 2 is not painted; under = (height of the ground - .5). From the decompiled shader: the layer wins where its height and paint stand over the ground's height"""
    sat = lambda v: np.clip(v, 0, 1); p = sat(1.1 * np.asarray(p, float) - .05); d = (h3 - zero) * scale + 2 * p - 1 - infl * under; s = np.clip(soft, 1e-4, 1); a = s * .25; b = .02 + a
    w = sat(.5 + d / (2 * s)); hi = sat((sat(p + d * .1 + .2) - (.98 - a)) / b); w = w + (1 - w) * hi; lo = sat((b - sat(p + d * .05 - .05)) / b); return sat(w * (1 - lo))


def table2(f, soft, infl, scale):
    """the same for snow as second layer over the picture f"""
    a = np.asarray(get(f, 'L').resize((512, 256)), float).ravel() / 255; s = np.asarray(get('%s/cf_w_snow_height.png' % D, 'L').resize((512, 512)), float).ravel()[np.random.default_rng(4).integers(0, 512 * 512, len(a))] / 255
    return [round(float(weight3(p, s, a - .5, soft, scale, .5, infl).mean()), 4) for p in np.linspace(0, 1, 41)]


def table(name, u, name2=None, u2=None, kind='snow'):
    """mean share of snow for 41 paint values over the real height pictures"""
    r = np.random.default_rng(3); h = lambda n: np.asarray(get('%s/cf_%s_height.png' % (GD, n), 'L'), float) / 255; A, S = h(name), np.asarray(get('%s/cf_w_%s_height.png' % (D, kind), 'L'), float) / 255; q = r.uniform(0, 4096, (24000, 2))
    def at(P, U, t=0.0): a = np.radians(t); x, y = q[:, 0] / U, q[:, 1] / U; X, Y = x * np.cos(a) - y * np.sin(a), x * np.sin(a) + y * np.cos(a); return P[(Y * len(P)).astype(int) % len(P), (X * len(P)).astype(int) % len(P)]
    g = at(A, u) - .5
    if name2: g = np.where(r.random(len(g)) < .5, g, at(h(name2), u2) - .5)
    s = at(S, KIND[kind][2], TURN); return [round(float(weight3(p, s, g).mean()), 4) for p in np.linspace(0, 1, 41)]


TAB = {}; BROWN = set()


def paint_for(key, share):
    """paint value that shows this share of snow on a ground material"""
    if not TAB: TAB.update(json.load(open(W_OUT + '/winter.json'))['table'])
    t = np.maximum.accumulate(np.array(TAB[key])) + np.arange(41) * 1e-6; return np.interp(np.clip(share, 0, 1), t, np.linspace(0, 1, 41)) * (np.asarray(share) > .004)


# ---------------------------------------------------------------- helpers
def img(a, f, size=None):
    from PIL import Image
    im = Image.fromarray(np.clip(np.asarray(a), 0, 255).astype(np.uint8)); im = im.resize(size, Image.LANCZOS) if size else im; im.save('%s/%s.png' % (D, f))


def get(f, mode='RGB'):
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None; return Image.open(f).convert(mode)


def noise(h, w, s, seed):
    from scipy import ndimage as ndi
    a = ndi.gaussian_filter(np.random.default_rng(seed).standard_normal((h, w)), s, mode='wrap'); return a / a.std()


def lines(P): return ''.join('\t"%s"\t"%s"\n' % q for q in P.items())
def sound(*s): return '\t"SystemAttributes"\n\t{\n' + ''.join('\t\t"PhysicsSurfaceProperties%s"\t"%s"\n' % (k or '', v) for k, v in enumerate(s)) + '\t}\n'
def text(shader, P, snd, what): return '// mg_coldfront %s (tools/gen/winter_mats.py, AI-generated)\n"Layer0"\n{\n\t"shader"\t"%s.vfx"\n%s%s}\n' % (what, shader, lines(P), sound(*snd))


def write(name, t):
    with open('%s/cf_w_%s.vmat' % (D, name), 'w', newline='\n') as f: f.write(t)
    return '%s/cf_w_%s.vmat' % (REL, name)


def snowlayer(P, k, u=UNITS, g='', turn=0.0, kind='snow'):
    """layer k of P = snow; u = units that the mesh's picture covers"""
    src, _, own = KIND[kind]; GO.layer(P, k, src, 'cf_' + src, u / own, turn); P['g_bSnowLayer%d' % k] = '1'; P.update({'Texture%s%d' % (a, k): '%s/cf_w_%s%s_%s.png' % (REL, kind, g if b == 'color' else '', b) for a, b in (('Color', 'color'), ('Normal', 'normal'), ('Height', 'height'))})


# ---------------------------------------------------------------- pictures and materials
def snow():
    """the two kinds, each twice: as it is, and lighter for the ground, whose vertex tint swings round .85. No waves of our own in the normal: ripples in one direction read as streaks (seen in the lab map)"""
    n = 2048; nrm_ = lambda a: np.asarray(a.resize((n, n)), np.float32) / 127.5 - 1; q = GO.stock('materials/cbble/snow/snow_rough_2.vmat'); half = GO.picture(q, ['TextureNormal1'], n // 4, 'RGB'); grain = np.tile(np.asarray(half, np.float32) / 127.5 - 1, (4, 4, 1))        # 8 pixels a unit, the grain four times across: near the eye it stays sharp
    gh = np.tile(np.asarray(GO.picture(q, ['TextureHeight1'], n // 4, 'L'), np.float32) / 255, (4, 4)); gh = (gh - gh.mean()) / gh.std(); sp = np.random.default_rng(8).random((n, n), np.float32); fine = noise(n, n, .7, 9).astype('f4')
    for k, (src, colour, _) in KIND.items():
        a = GO.source(src); b = nrm_(get('%s/cf_%s_normal.png' % (GD, src))); f = .85 if k == 'snow' else .55; m = np.stack([b[..., 0] + f * grain[..., 0], b[..., 1] + f * grain[..., 1], np.clip(b[..., 2], .3, 1)], -1); m /= np.linalg.norm(m, axis=-1, keepdims=True); img(m * 127.5 + 127.5, 'cf_w_%s_normal' % k)
        h = np.asarray(get('%s/cf_%s_height.png' % (GD, src), 'L').resize((n, n)), np.float32); h = np.clip(h * .80 + 25 + 15 * gh + 13 * fine, 0, 255); img(h, 'cf_w_%s_height' % k, (1024, 1024)); c = GO.recolour(a, colour, .35, .8 if k == 'snow' else 1.1); c = np.repeat(np.repeat(c, n // len(c), 0), n // len(c), 1) if len(c) < n else c
        low = np.clip((np.percentile(h, 38) - h) / 50, 0, 1); c = c * (1 - low[..., None] * np.array((.30, .26, .21))) * (1 + .035 * fine[..., None]); c = np.where(sp[..., None] > .9965, np.minimum(c * 1.16, .9), c)                # hollows of the snow: wet and a little darker, they are what stands round a bare spot; many faint specks
        GO.save(np.clip(c, 0, .9), D + '/cf_w_%s_color.png' % k); GO.save(np.clip(c / GO.GREY, 0, .9), D + '/cf_w_%s_g_color.png' % k)


def ground(own):
    T = {}
    for k in GROUND:
        L, s = GO.BLEND[k]; kind = 'trod' if k in TROD else 'snow'; t = GO.blend(k, L[:2] + (('salt', SNOW.lower(), UNITS, TURN),), s); P = dict(re.findall(r'\t"(\w+)"\t"([^"]*)"', t)); P.pop('PhysicsSurfaceProperties'); P.pop('shader')
        u = L[0][2]; P = {'F_USE_NEW_BLENDING': '1', **P}; snowlayer(P, 3, u, '_g', TURN, kind); P.update(GLINT)
        P.update(g_flBlendSoftness3='%.3f' % SOFT, g_flUnderlyingHeightMapInfluence3='%.1f' % INFL, g_flHeightMapScale3='%.2f' % SCALE3, g_flHeightMapZeroPoint3='%.2f' % ZERO3, g_flBlendSoftnessDistanceModifierStrength='1.0',
            g_fPuddleRoughness='0.10' if k in WET else '0.16', g_vPuddleSedimentColor='[0.666667 0.698039 0.721569 0.0]', g_fPuddleSedimentOpacity='0.0' if k in WET else '0.2')
        for q in (1, 2):                                                               # December grass: the green one, dead and brown
            f = P['TextureColor%d' % q]; b = os.path.basename(f); o = '%s/cf_w_%s' % (D, b[3:])
            if not b.startswith('cf_grass'): continue
            if o not in BROWN: c = GO.lin(np.asarray(get('%s/%s' % (GD, b)), np.float32) / 255); m = c.mean(-1, keepdims=True); GO.save(np.clip((.45 * c + .55 * m) * np.array((1.34, 1.02, .74)), 0, .9), o); BROWN.add(o)
            P['TextureColor%d' % q] = '%s/cf_w_%s' % (REL, b[3:])
        own['g'][k] = [write(k[2:], text('csgo_environment_blend', P, (s, s, s, 'snow'), k + ' with snow')), u, 2048 if L[0][0] in GO.PAINTED else GO.SRC[L[0][0]][2]]
        T[k] = table(L[0][0], L[0][2], L[1][0], L[1][2], kind); print(k, 'share at paint .3 .4 .5 .6 .7:', [T[k][i] for i in (12, 16, 20, 24, 28)], flush=True)
    own.setdefault('table', {}).update(T)


def cover(P, scale, turn, soft, infl, hs):
    """layer 2 of P = snow, by paint x; the vertex tint is not used"""
    snowlayer(P, 2, turn=turn); P['g_vTexCoordScale2'] = '[%.5f %.5f 0.0 0.0]' % scale
    P.update(GLINT, g_bModelTint1='1', g_bModelTint2='0', g_nVertexColorMode1='2', g_nVertexColorMode2='2', g_flBlendSoftness2='%.3f' % soft, g_flUnderlyingHeightMapInfluence2='%.1f' % infl, g_flHeightMapScale2='%.1f' % hs, g_flHeightMapZeroPoint2='0.5')


def roofs(own):
    """the kit's tiles and slates cut out of its roof picture (a strip of its own, so that a second layer can lie on it) with snow above; one material for each tint in use"""
    from scipy import ndimage as ndi
    for n, (y0, h, pad, px) in HOUSE.items():
        size = (2048, 512 if n == 'tile' else 256)
        for w, m in (('color', 'RGB'), ('normal', 'RGB'), ('rough', 'L'), ('ao', 'L'), ('mask', 'L')): img(get('%s/cf_house_b_%s.png' % (HD, w), m).crop((0, y0 + pad, 4096, y0 + h - pad)), 'cf_w_%s_%s' % (n, w), size)
        c = np.asarray(get('%s/cf_w_%s_ao.png' % (D, n), 'L'), float) + .35 * np.asarray(get('%s/cf_w_%s_color.png' % (D, n), 'L'), float); c = c - ndi.gaussian_filter(c, 40, mode='wrap'); lo, hi = np.percentile(c, [2, 98]); img(255 * (c - lo) / (hi - lo), 'cf_w_%s_height' % n); own.setdefault('table', {})['roof_' + n] = table2('%s/cf_w_%s_height.png' % (D, n), .15, 1.2, .8)
        for f in sorted(os.listdir(HD)):
            m = re.fullmatch(r'cf_house_b_tile_(\w{6})\.vmat', f)
            if not m: continue
            with open(HD + '/' + f) as fh: tint = re.search(r'g_vColorTint "([^"]+)"', fh.read())[1]
            P = dict(GO.BASIC, F_USE_NEW_BLENDING='1', g_vColorTint=tint); P.update({'Texture%s1' % a: '%s/cf_w_%s_%s.png' % (REL, n, b) for a, b in GO.MAPS})
            P.update({'TextureTintMask1': '%s/cf_w_%s_mask.png' % (REL, n), 'TextureMetalness1': '[0.0 0.0 0.0 0.0]', 'g_vTexCoordScale1': '[1.0 1.0 0.0 0.0]', 'g_flTexCoordRotation1': '0.0', 'g_vTexCoordCenter1': '[0.5 0.5 0.0 0.0]', 'g_vTexCoordOffset1': '[0.0 0.0 0.0 0.0]', 'g_nUVSet1': '1'})
            cover(P, (4096 / px / UNITS, (h - 2 * pad) / px / UNITS), 0.0, .15, 1.2, .8); own['roof']['%s_%s' % (n, m[1])] = write('roof_%s_%s' % (n, m[1]), text('csgo_environment_blend', P, ('tile', 'tile', 'snow'), 'kit roof ' + n))


def tops(own):
    with open(GO.BASE + '/own.json') as f: j = json.load(f)
    for k in TOPS:
        if k not in GO.PLAIN: continue
        q = GO.PLAIN[k]; P = dict(GO.BASIC, F_USE_NEW_BLENDING='1'); GO.layer(P, 1, q[0], 'cf_' + q[0] if q[1] is None else 'cf_%s_%s' % (q[0], q[1].lower()), 1.0, 0.0); cover(P, (q[2] / 192.0,) * 2, 11.0, .12, 1.0, 1.0)
        own['top'][k] = [write('m_' + k, text('csgo_environment_blend', P, (q[3], q[3], 'snow'), k + ' and snow')), q[2], j[k][2]]; own.setdefault('table', {})['top_' + k] = table2('%s/cf_%s_height.png' % (GD, q[0]), .12, 1.0, 1.0)
    P = dict(GO.BASIC); snowlayer(P, 1, 192); P.update(GLINT); own['m']['w_snow'] = [write('snow', text('csgo_environment', P, ('snow',), 'snow cap')), 192, 1024]


def nrm(h, name, k): gy, gx = np.gradient(h); n = np.stack([-gx * k, gy * k, np.ones_like(gx)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True); img(n * 127.5 + 127.5, name)


def ice(own):
    """one picture for the rim of ice on still water and one for icicles"""
    n = 512; a = noise(n, n, 40, 1); b = noise(n, n, 9, 2); c = np.abs(noise(n, n, 26, 3)); crack = np.clip(1 - c * 14, 0, 1) * .8; col = GO.hexlin('74808A')[None, None] * np.exp(.20 * a + .07 * b)[..., None]; w = GO.hexlin('C2CBD0')[None, None]
    m = np.clip(crack * .5 + np.clip(a - .9, 0, 1) * .8, 0, 1)[..., None]; GO.save(col * (1 - m) + w * m, D + '/cf_w_ice_color.png'); img(255 * np.clip(.18 + .5 * m[..., 0] + .03 * b, .1, 1), 'cf_w_ice_rough'); nrm(.6 * b + 1.5 * crack, 'cf_w_ice_normal', .35)
    y = np.linspace(0, 1, n)[:, None]; col = GO.hexlin('A9B6BF')[None, None] * (np.exp(.16 * noise(n, n, 30, 4) + .06 * noise(n, n, 3, 5)) * (1 + .5 * y))[..., None]; GO.save(np.clip(col, 0, .8), D + '/cf_w_icicle_color.png')
    for k, u in (('ice', 128), ('icicle', 16)):
        P = dict(GO.BASIC, TextureColor1='%s/cf_w_%s_color.png' % (REL, k), TextureNormal1='%s/cf_w_ice_normal.png' % REL, TextureRoughness1='%s/cf_w_ice_rough.png' % REL, TextureAmbientOcclusion1='[1.0 1.0 1.0 0.0]', TextureHeight1='[0.5 0.5 0.5 0.0]', TextureTintMask1='[1.0 1.0 1.0 0.0]',
            TextureMetalness1='[0.0 0.0 0.0 0.0]', g_nUVSet1='1', g_vTexCoordScale1='[1.0 1.0 0.0 0.0]', g_vTexCoordCenter1='[0.5 0.5 0.0 0.0]', g_vTexCoordOffset1='[0.0 0.0 0.0 0.0]', g_flTexCoordRotation1='0.0')
        own['m']['w_' + k] = [write(k, text('csgo_environment', P, ('glass',), k)), u, n]


def dent(d, name, px):
    """normal of a mark pressed d units deep; px = pixels a unit across and down"""
    from scipy import ndimage as ndi
    gy, gx = np.gradient(-ndi.gaussian_filter(d, 1.2, mode='wrap')); m = np.stack([-gx * px[0], gy * px[1], np.full_like(gx, 1.4)], -1); m /= np.linalg.norm(m, axis=-1, keepdims=True); img(m * 127.5 + 127.5, 'cf_w_%s_normal' % name)


def marks(own):
    """boot prints and the wet dark tread of a tank: colour and mask as ground_own.overlays, shader csgo_static_overlay lit"""
    from scipy import ndimage as ndi
    n = 512; x, y = np.meshgrid((np.arange(n) + .5) / n, (np.arange(n) + .5) / n); w = noise(n, n, 14, 1); f = noise(n, n, 1.2, 2); X, Y = x * 96, y * 32; M = np.zeros((n, n))                      # one picture = 96 x 32 u: four prints, left and right
    for i in range(4):
        cx, cy, t = 12 + 24 * i, 16 + (5.5 if i % 2 else -5.5), np.radians(7 if i % 2 else -7); a, b = (X - cx) * np.cos(t) + (Y - cy) * np.sin(t), -(X - cx) * np.sin(t) + (Y - cy) * np.cos(t)
        sole = np.maximum(1 - ((a - 2.0) / 4.4) ** 2 - (b / 2.0) ** 2, 0) ** .5; heel = np.maximum(1 - ((a + 3.9) / 1.9) ** 2 - (b / 1.65) ** 2, 0) ** .5; M = np.maximum(M, np.clip(np.maximum(sole, heel) * 3, 0, 1) * (.78 + .22 * np.cos(a * 4.2)))
    M = ndi.gaussian_filter(M, 1.5, mode='wrap') * np.clip(.85 + .22 * w, .2, 1); GO.save(np.clip(GO.hexlin('8D92A2')[None, None] * np.exp(.12 * w + .1 * f)[..., None], .002, .8), D + '/cf_w_steps_color.png'); img(255 * np.clip(M * .82, 0, 1), 'cf_w_steps_mask')
    dent(M * 5, 'steps', (512 / 96, 512 / 32)); side = lambda a, b, s: np.clip((y - a) / s, 0, 1) * np.clip((b - y) / s, 0, 1); 
    # a tank's track in snow: 256 u along, 128 u across. Pressed flat, so the colour is the snow's own, a little darker and bluer; a thin groove every 7.1 u (one link), broken in the middle by the guide teeth; fresh snow lies over it in places
    W_, H_ = 2048, 1024; x, y = np.meshgrid((np.arange(W_) + .5) / W_, (np.arange(H_) + .5) / H_); side = lambda a, b, s: np.clip((y - a) / s, 0, 1) * np.clip((b - y) / s, 0, 1); r = np.random.default_rng(12); lk = x * 36; i = lk.astype(int) % 36
    wn = noise(H_, W_, 7, 3); wb = noise(H_, W_, 46, 4); wf = noise(H_, W_, 1.3, 5); half_ = np.clip((np.abs(np.where(y < .33, y - .17, y - .5)) + .004 * wn - .008) / .016, 0, 1) * (.55 + .45 * r.random((2, 36))[(np.where(y < .33, y - .17, y - .5) > 0).astype(int), i]); g_ = np.exp(-((lk % 1 - .5 + .035 * wn) / .115) ** 2) * half_
    edge_ = .020 + .010 * np.clip(wn, -1, 1); row = np.clip((y - .355 - edge_ + .02) / .03, 0, 1) * np.clip((.645 + edge_ - .02 - y) / .03, 0, 1) + np.clip((y - .025 - edge_ + .02) / .03, 0, 1) * np.clip((.315 + edge_ - .02 - y) / .03, 0, 1) * np.where(x > .9, 1, np.clip(1.12 - x / .34 + .40 * wb + .15 * wn, 0, 1) * (x < .5))          # row 2 (v .335 to .665) = the track, row 1 (.005 to .335) = its end over 96 u
    fresh = np.clip(.62 + .85 * wb + .35 * wn, 0, 1); col = GO.hexlin('B1B6C7')[None, None] * (1 - g_[..., None] * np.array((.40, .35, .29))) * np.exp(.05 * wn + .05 * wf)[..., None]; k = 'cf_w_tracks'
    GO.save(np.clip(col, .002, .85), D + '/cf_w_tracks_color.png'); img(255 * row * fresh * (.66 + .20 * g_), 'cf_w_tracks_mask'); dent(row * (1.7 + 1.5 * g_), 'tracks', (8, 8))
    for k, u in (('steps', 96), ('tracks', 256)): own['m']['w_' + k] = [write(k, GO.overlay('w_' + k).replace('TextureNormal "materials/default/default_normal.tga"', 'TextureNormal "%s/cf_w_%s_normal.png"' % (GO.REL, k)).replace(GO.REL, REL).replace('ground_own', 'winter_mats')), u, n if k == 'steps' else W_]
    own['m']['w_tyres'] = ['materials/cbble/snow/snow_tire_tracks_1.vmat', 512, 2048]
    c = np.asarray(get(GD + '/cf_d_leaves_color.png'), float) / 255; h = np.asarray(get(GD + '/cf_d_leaves_mask.png', 'L'), float); m = len(h); v = np.clip(c.mean(-1, keepdims=True) / .33, .5, 1.3)          # what the wind left at the walls: few, brown, wet
    GO.save(np.clip(GO.hexlin('55402E')[None, None] * v, 0, .5), D + '/cf_w_leaves_color.png'); lab, k = ndi.label(h > 90); keep = np.random.default_rng(3).random(k + 1) < .45; keep[0] = False; img(h * ndi.binary_dilation(keep[lab], iterations=2), 'cf_w_leaves_mask')
    own['m']['w_leaves'] = [write('leaves', GO.overlay('w_leaves').replace(GO.REL, REL).replace('ground_own', 'winter_mats')), 256, m]


def far(own):
    """what is only seen from afar: the snow is in the picture (one layer)"""
    s = GO.lin(np.asarray(get(D + '/cf_w_snow_color.png').resize((1024, 1024)), np.float32) / 255)
    for k, share in FAR.items():
        q = GO.PLAIN[k]; c = GO.lin(np.asarray(get('%s/cf_%s_%s_color.png' % (GD, q[0], q[1].lower())).resize((1024, 1024)), np.float32) / 255); h = np.asarray(get('%s/cf_%s_height.png' % (GD, q[0]), 'L').resize((1024, 1024)), float) / 255
        if k == 'crown': c = c.mean(-1, keepdims=True) / c.mean() * GO.hexlin('5C544E')[None, None]                                 # bare twigs, no gold
        d = -1.2 * (h - .5) + .22 * noise(1024, 1024, 60, 7) + .08 * noise(1024, 1024, 14, 8); a = np.clip(.5 + (d - np.quantile(d, 1 - share)) / .16, 0, 1)[..., None]; GO.save(c * (1 - a) + s * a, '%s/cf_w_far_%s_color.png' % (D, k))
        P = dict(GO.BASIC); GO.layer(P, 1, q[0], 'x', 1.0, 0.0); P['TextureColor1'] = '%s/cf_w_far_%s_color.png' % (REL, k); own['m'][k] = [write('far_' + k, text('csgo_environment', P, (q[3],), k)), q[2], 1024]


# ---------------------------------------------------------------- frost on the closed houses' windows
def ferns(h, w, r, n, low):
    """needles that grow from the rim inwards and branch at 60 degrees (form: look2/frost.py)"""
    im = np.zeros((h, w)); st = []
    for _ in range(n):
        e = r.random()
        if e < low: x, y, d = r.uniform(0, w), h - 1, -90
        elif e < low + (1 - low) * .42: x, y, d = 0, h * r.uniform(.3, 1), 0
        elif e < low + (1 - low) * .84: x, y, d = w - 1, h * r.uniform(.3, 1), 180
        else: x, y, d = r.uniform(0, w), 0, 90
        st.append((x, y, d + r.uniform(-45, 45), r.uniform(.12, .5) * min(h, w), 1.0, 0))
    while st:
        x, y, d, L, v, lv = st.pop(); m = int(L); c = r.uniform(-.3, .3)
        for i in range(m):
            a = np.radians(d); x += np.cos(a); y += np.sin(a); d += c
            if not (0 <= x < w and 0 <= y < h): break
            f = v * (1 - i / m) ** .6; im[int(y), int(x)] = max(im[int(y), int(x)], f)
            if lv < 2 and i % 5 == 0 and i > 2:
                for s in (-1, 1):
                    if r.random() < .8: st.append((x, y, d + s * 58, (L - i) * (.42 if lv == 0 else .3), f * .8, lv + 1))
    return im


def frost(h, w, kind, r):
    """how white a pane of h x w pixels is: heavy = an unheated house, corner = lived in, wiped = somebody looked out"""
    from scipy import ndimage as ndi
    def nz(s): a = ndi.gaussian_filter(r.standard_normal((h, w)), s); return (a - a.mean()) / (a.std() + 1e-9)
    yy, xx = np.mgrid[0:h, 0:w].astype(float); u, v = xx / w, 1 - yy / h; big, mid_ = nz(w * .22), nz(w * .07); side = np.minimum(u, 1 - u)
    if kind.startswith('heavy'): top = (.95 if kind == 'heavy' else .62) + .20 * big + .10 * mid_; base = np.clip((top - v) / .35, 0, 1); base = np.maximum(base, np.clip(1 - (side + .05 * mid_) / .13, 0, 1)); F = ferns(h, w, r, 34, .5); lvl = .62
    else: top = .14 + .30 * np.clip(1 - side / .22, 0, 1) + .06 * mid_; base = np.clip((top - v) / .16, 0, 1); F = ferns(h, w, r, 12, .7) * np.clip(1.15 - v * 2.2, 0, 1); lvl = .60
    if kind == 'wiped':
        base = np.maximum(base, np.clip((.9 + .2 * big - v) / .3, 0, 1) * .75); F = np.maximum(F, ferns(h, w, r, 16, .5)); k = np.clip((((u - .5 - .06 * r.uniform(-1, 1)) / .33) ** 2 + ((v - .52) / .27) ** 2 + .16 * mid_ - .8) / .35, 0, 1); base *= k; F *= k
    f = np.clip(ndi.gaussian_filter(F, .6) * 1.8 + ndi.gaussian_filter(F, 2.2) * 1.4, 0, 1); return np.clip(base * (lvl + .16 * f + .05 * nz(1.2)) + f * (.55 if kind != 'corner' else .45) * np.clip(base * 2 + .25, 0, 1), 0, .93)


def panes(own):
    """the kit's window cells again, four times each, with frost on the glass: a picture of its own, 4096 x 2048, for the closed houses' shells"""
    from scipy import ndimage as ndi
    cut = lambda i: np.asarray(i.crop((0, CY, 4096, CY + CH)), np.float32); src = {w: cut(get('%s/cf_house_b_%s.png' % (HD, w), m)) for w, m in (('color', 'RGB'), ('rough', 'L'), ('normal', 'RGB'), ('mask', 'L'))}; g = cut(get(HD + '/cf_house_b_glowmask.png', 'L').resize((4096, 4096)))
    S = (2048, 4096); O = {'color': np.zeros(S + (3,), 'f4'), 'rough': np.full(S, 128, 'f4'), 'normal': np.zeros(S + (3,), 'f4') + np.array((128, 128, 255), 'f4'), 'mask': np.zeros(S, 'f4'), 'glow': np.zeros(S, 'f4')}; x, y = 0, 0; own['panes'] = {}; r = np.random.default_rng(11); white = np.array([201, 211, 218.0])
    for c, (x0, w) in CELLS.items():
        A = {k: v[:, x0:x0 + w] for k, v in src.items()}; G = g[:, x0:x0 + w]; lo, hi = np.percentile(A['rough'], [3, 97]); glass = ndi.binary_opening(A['rough'] < (lo + hi) / 2, iterations=3); lab, n = ndi.label(glass); box = [b for b in ndi.find_objects(lab) if (b[0].stop - b[0].start) > 60 and (b[1].stop - b[1].start) > 60]
        own['panes'][c] = {'x': x0, 'w': w, 'to': []}; soft = np.clip(ndi.gaussian_filter(glass.astype(float), .8) * 1.6 - .3, 0, 1)
        for kind in KINDS:
            if x + w > 4096: x, y = 0, y + 660
            a = np.zeros((CH, w))
            for b in box:
                h_, w_ = b[0].stop - b[0].start, b[1].stop - b[1].start; a[b] = np.maximum(a[b], frost(h_, w_, kind, r))
                if kind.startswith('heavy'): t = ndi.gaussian_filter1d(r.standard_normal(w_), 9, mode='wrap'); t = 7 + 3 * t / t.std(); a[b] = np.maximum(a[b], np.clip(t[None] - np.arange(h_)[::-1, None], 0, 1))                 # a line of snow on the glazing bar
            a *= soft; s = np.s_[y:y + CH, x:x + w]; e = a[..., None]; O['color'][s] = A['color'] * (1 - e) + white * (1 + .05 * ndi.gaussian_filter(r.standard_normal((CH, w)), 1)[..., None]) * e
            O['rough'][s] = A['rough'] * (1 - a) + 190 * a; gy, gx = np.gradient(ndi.gaussian_filter(a, .8)); O['normal'][s] = A['normal'] + np.stack([-gx, gy, 0 * gx], -1) * 150; O['mask'][s] = A['mask'] * (1 - a); O['glow'][s] = G * (1 - .45 * a); own['panes'][c]['to'].append([x, y]); x += w + 8
        print(c, len(box), 'panes', flush=True)
    for k, s in (('color', None), ('normal', (2048, 1024)), ('rough', (2048, 1024)), ('mask', (2048, 1024)), ('glow', (1024, 512))): img(O[k], 'cf_w_panes_' + k, s)
    own['paneset'] = {}
    for f in sorted(os.listdir(HD)):
        m = re.fullmatch(r'cf_house_b_glass_(\w+)\.vmat', f)
        if not m: continue
        with open(HD + '/' + f) as fh: t = fh.read()
        for a, b in (('color', 'color'), ('normal', 'normal'), ('rough', 'rough'), ('mask', 'mask'), ('glowmask', 'glow')): t = t.replace('materials/coldfront/houses/cf_house_b_%s.png' % a, '%s/cf_w_panes_%s.png' % (REL, b))
        own['paneset'][m[1]] = write('panes_' + m[1], t.replace('materials/coldfront/houses/cf_house_b_ao.png', 'materials/default/default_ao.tga').replace('materials/coldfront/houses/cf_house_b_metal.png', 'materials/default/default_metal.tga'))


# ---------------------------------------------------------------- falling snow
def fx():
    sys.path.insert(0, os.path.join(HERE, '..', '..', '..', '..', 'tools')); from kv3text import KV3, Flagged, dumps
    HDR = '<!-- kv3 encoding:text:version{e21c7f3c-8a33-41c5-9977-a76d3a32aa0d} format:vpcf54:version{326b1595-45e8-4004-aa5a-3e08655ff51f} -->'
    lit = lambda v: dict(m_nType='PF_TYPE_LITERAL', m_flLiteralValue=float(v)); rnd = lambda a, b: dict(m_nType='PF_TYPE_RANDOM_UNIFORM', m_flRandomMin=float(a), m_flRandomMax=float(b), m_nRandomMode='PF_RANDOM_MODE_CONSTANT')
    def init(field, v): d = {'_class': 'C_INIT_InitFloat', 'm_InputValue': v}; return d if field == 3 else dict(d, m_nOutputField=field)
    def fall(rmin, rmax, rate, most, z, width, alpha, planes, children):
        """position noise, height and trace write again what an earlier one wrote: m_nFirstMultipleOverride_BackwardCompat = number of the first of them (p_rain.py)"""
        cp = dict(m_nControlPoint=1); return {'_class': 'CParticleSystemDefinition', 'm_nBehaviorVersion': 5, 'm_nFirstMultipleOverride_BackwardCompat': 4, 'm_nMaxParticles': most, 'm_bShouldSort': False, 'm_BoundingBoxMin': [-64.0] * 3, 'm_BoundingBoxMax': [64.0] * 3, 'm_ConstantColor': [226, 232, 238, 255],
            'm_PreEmissionOperators': [{'_class': 'C_OP_SetControlPointToPlayer', 'm_nCP1': 1}], 'm_Emitters': [{'_class': 'C_OP_ContinuousEmitter', 'm_flEmitRate': lit(rate)}],
            'm_Initializers': [init(7, rnd(*alpha)), init(3, rnd(*width)), init(1, lit(7.0)),
                {'_class': 'C_INIT_CreateWithinSphereTransform', 'm_fRadiusMin': float(rmin), 'm_fRadiusMax': float(rmax), 'm_vecDistanceBias': [1.0, 1.0, 0.0], 'm_LocalCoordinateSystemSpeedMin': [14.0, -9.0, -64.0], 'm_LocalCoordinateSystemSpeedMax': [34.0, 9.0, -46.0], 'm_TransformInput': cp},
                {'_class': 'C_INIT_PositionOffset', 'm_OffsetMin': [0.0, 0.0, float(z[0])], 'm_OffsetMax': [0.0, 0.0, float(z[1])]},
                {'_class': 'C_INIT_LifespanFromVelocity', 'm_CollisionGroupName': 'DEBRIS', 'm_flMaxTraceLength': 900.0, 'm_flTraceOffset': -400.0, 'm_flTraceTolerance': 24.0, 'm_nMaxPlanes': planes, 'm_vecComponentScale': [.98, .98, .98]}],
            'm_Operators': [{'_class': 'C_OP_Decay'}, {'_class': 'C_OP_BasicMovement'}, {'_class': 'C_OP_FadeOut', 'm_flFadeOutTimeMin': .25, 'm_flFadeOutTimeMax': .25}, {'_class': 'C_OP_FadeIn', 'm_flFadeInTimeMax': .125},
                {'_class': 'C_OP_OscillateVector', 'm_RateMin': [-6.0, -6.0, 0.0], 'm_RateMax': [6.0, 6.0, 0.0], 'm_FrequencyMin': [.25, .25, 0.0], 'm_FrequencyMax': [.6, .6, 0.0], 'm_bProportional': False}],
            'm_Renderers': [{'_class': 'C_OP_RenderSprites', 'm_flMaxSize': .004, 'm_vecTexturesInput': [{'m_hTexture': Flagged('resource', 'materials/particle/smoke1/smoke1.vtex')}], 'm_nOutputBlendMode': 'PARTICLE_OUTPUT_BLEND_MODE_ADD'}],
            'm_Children': [{'m_ChildRef': Flagged('resource', c)} for c in children]}
    p = W_OUT + '/particles/coldfront'; os.makedirs(p, exist_ok=True)
    for n, d in {'cf_snowfall': fall(70, 340, 80, 480, (40, 260), (.30, .52), (.6, .9), 48, ['particles/coldfront/cf_snowfall_far.vpcf']), 'cf_snowfall_far': fall(320, 900, 110, 700, (40, 380), (.55, .95), (.5, .75), 64, [])}.items():
        with open('%s/%s.vpcf' % (p, n), 'w', encoding='utf-8', newline='\n') as f: f.write(dumps(KV3(HDR, d)))


def main(argv):
    os.makedirs(D, exist_ok=True); j = W_OUT + '/winter.json'; only = argv[argv.index('--only') + 1] if '--only' in argv else None; own = json.load(open(j)) if os.path.exists(j) else {}
    for k in ('g', 'roof', 'top', 'm'): own.setdefault(k, {})
    if not only or not os.path.exists(D + '/cf_w_snow_color.png'): snow()
    for k, q in (('ground', ground), ('roofs', roofs), ('tops', tops), ('marks', marks), ('ice', ice), ('far', far), ('panes', panes)):
        if only in (None, k): q(own); print(k, flush=True)
    if only in (None, 'fx'): fx()
    with open(j, 'w') as f: json.dump(own, f, indent=1)
    T = {t for q in os.listdir(D) if q.endswith('.vmat') for t in re.findall(r'materials/coldfront/[\w/]+\.png', open(D + '/' + q).read())}; roots = (W_OUT, GO.OUT, HD.split('/materials/')[0]); miss = sorted(t for t in T if not any(os.path.exists(b + '/' + t) for b in roots))
    print(len(os.listdir(D)), 'files, %.0f MB; missing: %s' % (sum(os.path.getsize(D + '/' + q) for q in os.listdir(D)) / 1e6, miss or 'none')); return 1 if miss else 0


# ---------------------------------------------------------------- used by the generator
DATA = {}


def use(C=None):
    """ground materials with a snow layer in place of today's, and the winter pieces, into ctx.MATS. Only with ground_look.SNOW, --own and the full look"""
    import ctx as X, ground_look as LK
    DATA.clear()
    if not LK.SNOW or not GO.IN: return False
    if not os.path.exists(W_OUT + '/winter.json'):
        if C is not None: C.note('snow: the winter materials are not built (tools/gen/winter_mats.py), the map stays without')
        return False
    with open(W_OUT + '/winter.json') as f: DATA.update(json.load(f))
    TAB.clear(); TAB.update(DATA['table']); size = X.vmesh.TEX_SIZE
    for k, (p, u, px) in list(DATA['g'].items()) + list(DATA['m'].items()): size[p] = (px, 256 if k == 'w_tyres' else px); X.MATS[k] = (p, u, X.MATS[k][2] if k in X.MATS else 'floor')
    for k, (p, u, px) in DATA['top'].items(): size[p] = (px, px); X.MATS['w_m_' + k] = (p, u, 'part')
    for k, p in DATA['roof'].items(): size[p] = (2048, 512 if k[:4] == 'tile' else 256)
    for p in DATA['paneset'].values(): size[p] = (4096, 2048)
    if C is not None: import winter; winter.record()
    return True


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
