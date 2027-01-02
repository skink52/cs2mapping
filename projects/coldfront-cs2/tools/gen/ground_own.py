"""ground_own.py: our own materials for the ground and the town, with the colours of DESIGN section 12: Valve's pictures recoloured, and the setts painted by models/ground.

  python tools/gen/ground_own.py [--no-paint | --marks | --no-pictures]     writes D:/work/warfare3/own/ground/out (addon form: vmat + png) and own.json, which use() reads
  use(C)      with --own, when own.json is there: puts them into ctx.MATS and takes the colour out of the ground's vertex paint. Without them the stock table stays
Why own ones: most stock materials here take no tint from the mesh (csgo_simple, csgo_complex, lightmappedgeneric; the wild_grass_2 and mud layers have an empty tint mask).
Colour is worked into the picture, so it does not matter how a shader reads a tint. Normal, roughness, height and occlusion are shared by all materials of one source picture.
Blends: three layers, wetness only where the paint's z says so, large soft patches over 4,096 u (macro picture) against the repeat: the form of monsoon's mv_ground.py.
Pictures are generated here and never go into the repo. Not compiled, not seen in CS2. AI-generated (Claude) for skink52."""
import json, os, re, subprocess, sys, types
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); BASE = os.environ.get('COLDFRONT_WORK', 'D:/work/warfare3') + '/own/ground'
OUT, STOCK = BASE + '/out', BASE + '/src/stock'; REL = 'materials/coldfront/ground'
KIT = next((k for k in (ROOT + '/models/ground', BASE + '/src/projects/coldfront-cs2/models/ground') if os.path.exists(k + '/setts.py')), '')
PAK = os.environ.get('CS2_ROOT', 'C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive') + '/game/csgo/pak01_dir.vpk'
S2V = os.environ.get('S2V', 'C:/source2/apps/s2v_cli_21.2/Source2Viewer-CLI.exe')
O, TR, CB, WD, INF, CH, HC = ('materials/' + q for q in ('de_overpass/', 'de_train/hr_train_s2/', 'cbble/', 'hr_massive/', 'de_inferno/', 'de_cache/', 'concrete/hr_c/hr_concrete_'))
GREY = .85                                          # the ground's vertex tint swings round this value (it cannot go over 1), so ground colours are written that much lighter
MAPS = (('Color', 'color'), ('Normal', 'normal'), ('Roughness', 'rough'), ('AmbientOcclusion', 'ao'), ('Height', 'height'))

# source picture: name -> (stock vmat, its layer, pixels, dry roughness)
SRC = {
    'grass1': (O + 'nature/wild_grass_1_blend_2.vmat', 1, 1024, .92), 'grass2': (O + 'nature/wild_grass_1_blend_2.vmat', 2, 1024, .92), 'earth': (O + 'nature/dirt_ground_2_blend_1.vmat', 2, 1024, .92),
    'mud': (O + 'nature/mud_ground_wet_blend_1.vmat', 2, 1024, .86), 'asph_a': (O + 'asphalt/asphalt_road_worn_blend_01.vmat', 1, 1024, .88), 'asph_b': (O + 'asphalt/asphalt_road_worn_blend_01.vmat', 2, 1024, .88),
    'slab': (CH + 'concrete/ch2_blend_concrete_panel_gravel_grass_001.vmat', 1, 2048, .86), 'gravel': (CH + 'concrete/ch2_blend_concrete_panel_gravel_grass_001.vmat', 2, 1024, .90),
    'base': (O + 'ground/concrete_slabs_mud_1.vmat', 1, 1024, .88), 'ballast': (TR + 'hrts2_blend_rockballast01_grounddirt01.vmat', 1, 1024, .90), 'cinder': (TR + 'hrts2_blend_rockballast01_grounddirt01.vmat', 2, 1024, .92),
    'stubble': (INF + 'background/inferno_background_dirt_grass_dry_blend_01.vmat', 1, 1024, .94), 'plough': (INF + 'background/inferno_background_dirt_grass_dry_blend_01.vmat', 2, 1024, .92),
    'crust': (CB + 'rocky_ground_1/rocky_ground_1a_snow_blend_1.vmat', 2, 1024, .80), 'salt': (CB + 'rocky_ground_1/rocky_ground_1a_snow_blend_1.vmat', 3, 1024, .78),
    'plaster': (CB + 'plaster/cbble_painted_plaster_1.vmat', 1, 1024, .86), 'render': (CB + 'plaster/cbble_plaster_04.vmat', 1, 1024, .88), 'brick': (TR + 'brick/hrts2_brick_01.vmat', 1, 1024, .86),
    'brickw': (O + 'brick/plaster_brick_2.vmat', 1, 1024, .86), 'rubble': (INF + 'stone/inferno_stone_wall_07.vmat', 1, 1024, .86), 'ashlar': (INF + 'stone/stone_wall_church_inferno_01.vmat', 1, 1024, .84),
    'plinth': (O + 'construction/stone_wall_1.vmat', 1, 1024, .84), 'panel': (HC + 'wall_001.vmat', 1, 1024, .82), 'boardform': (HC + 'wall_005.vmat', 1, 1024, .82),
    'tile': ('materials/de_cbble/rooftile02.vmat', 1, 1024, .84), 'slate': (CB + 'roof_tile_1/roof_tile_1a.vmat', 1, 1024, .72), 'felt': (HC + 'roof_001.vmat', 1, 512, .92),
    'eternit': ('materials/shared_base/roofing/shifer_corrugated_roof_tile_001.vmat', 1, 1024, .88), 'sheet': ('materials/metal/hr_metal/hr_metal_corrugated_001_grey.vmat', 1, 1024, .60),
    'rust': (O + 'metal/rusty_metal_1.vmat', 1, 512, .72), 'wood1': (WD + 'wood_planks_1.vmat', 1, 1024, .84), 'wood2': (WD + 'wood_planks_2.vmat', 1, 1024, .82), 'wood4': (WD + 'wood_planks_4.vmat', 1, 1024, .82),
    'kerbst': (HC + 'floor_05_dirty.vmat', 1, 1024, .84), 'straw': (INF + 'ground/inferno_straw_filling_01.vmat', 1, 256, .92), 'debris': (TR + 'asphalt/hrts2_asphalt_01_rubble.vmat', 1, 1024, .90),
    'stone_b': ('materials/models/props/de_inferno/hr_i/rock_collection/rock_b.vmat', 1, 1024, .88), 'bark': ('materials/foliage/trees/bark/foliage_bark_pine_01.vmat', 1, 512, .90)}
PAINTED = ('fan', 'fan_salt', 'sett', 'sett_worn', 'silt')                  # from models/ground, already in their colour: setts #565149, silt #4C4032

# blend: key -> ((picture, colour, units, turn) x 3, surface). The units of the first one are the mesh's; paint x = second layer, y = third
G1, G2, EA, GR, SI = ('grass1', '434733', 512, 0), ('grass2', '3B422C', 420, 31), ('earth', '4C4032', 512, 0), ('gravel', '625C50', 300, 23), ('silt', None, 128, 0)
BLEND = {
    'g_field': ((G1, G2, ('earth', '504636', 420, -37)), 'grass'), 'g_dirt': ((G1, EA, GR), 'dirt'), 'g_mud': ((EA, ('mud', '3E352A', 420, 17), GR), 'mud'),
    'g_yard': ((('earth', '4A4133', 256, 0), ('sett_worn', None, 256, 0), ('grass1', '434733', 420, 31)), 'concrete'), 'g_fan': ((('fan', None, 256, 0), ('fan_salt', None, 256, 0), SI), 'concrete'),
    'g_sett': ((('sett', None, 256, 0), ('sett_worn', None, 256, 0), SI), 'concrete'), 'g_asph': ((('asph_a', '535353', 384, 0), ('asph_b', '5D5C59', 420, 11), SI), 'concrete'),
    'g_slab': ((('slab', '8E8C86', 600, 0), ('gravel', '6E695F', 300, 0), ('grass1', '434733', 420, 31)), 'concrete'), 'g_base': ((('base', '7C7A74', 512, 0), GR, SI), 'concrete'),
    'g_ballast': ((('ballast', '2F2A27', 224, 0), ('cinder', '3A322A', 300, 27), ('earth', '453B2F', 420, -37)), 'gravel'),
    'g_plough': ((('stubble', '6E5F40', 512, 0), ('plough', '453A2D', 512, 0), G2), 'dirt'), 'g_salt': ((('gravel', '6A6357', 300, 0), ('crust', 'C9C7BF', 394, 0), ('salt', 'DDDBD3', 512, 19)), 'dirt')}
# plain: key -> (picture, colour, units, surface, share of the picture's own hues that stays, contrast)
PLAIN = {
    'g_line': ('plaster', 'CBCBC4', 256, 'concrete'), 'g_kerb': ('kerbst', '7D7A72', 192, 'concrete', .7, .5), 'g_plank': ('wood1', '6E655A', 128, 'wood'), 'g_mason': ('ashlar', 'A8A294', 192, 'concrete'),
    'field': ('grass1', '3F4430', 420, 'grass'), 'meadow': ('grass2', '3F4430', 420, 'grass'), 'far': ('grass1', '3F4430', 512, 'grass'), 'crown': ('grass2', '7E4F24', 128, 'grass', .2),
    'hedge': ('grass2', '4A4530', 128, 'grass', .4), 'spruce': ('grass2', '28301F', 200, 'grass', .4), 'stubble': ('stubble', '7A6A48', 512, 'grass'), 'furrow': ('plough', '453A2D', 512, 'dirt'),
    'dirt': ('earth', '4C4032', 256, 'dirt'), 'earth': ('earth', '4C4032', 256, 'dirt'), 'heap': ('earth', '4C4032', 192, 'dirt'), 'rock': ('stone_b', '77756C', 144, 'concrete', .8), 'steel': ('plaster', '5F6B5E', 128, 'metal'), 'cobble': ('sett', None, 256, 'concrete'), 'sett': ('sett', None, 256, 'concrete'),
    'asphalt': ('asph_a', '565656', 384, 'concrete'), 'soot': ('asph_b', '2A2826', 256, 'concrete'), 'slab': ('base', '8E8C86', 256, 'concrete'), 'ballast': ('ballast', '2F2A27', 192, 'gravel'),
    'debris': ('debris', '6A625A', 128, 'gravel', .5), 'salt': ('salt', 'E4E2DA', 512, 'dirt'), 'saltw': ('salt', 'E4E2DA', 256, 'dirt'), 'gully': ('panel', 'A4ABAD', 512, 'concrete'),
    'plaster': ('plaster', 'DDD6C8', 256, 'plaster'), 'plaster_b': ('render', 'C2BAA8', 256, 'plaster', .6, .8), 'w_white': ('plaster', 'DDD6C8', 256, 'plaster'), 'w_cream': ('plaster', 'D9CDAE', 256, 'plaster'),
    'w_warm': ('plaster', 'CFC6B4', 256, 'plaster'), 'w_tan': ('plaster', 'BFB196', 256, 'plaster'), 'w_green': ('plaster', 'B9BFA0', 256, 'plaster'), 'w_ochre': ('plaster', 'B8935A', 256, 'plaster'),
    'e_render': ('render', 'C2BAA8', 256, 'plaster', .6, .8), 'e_grey': ('render', 'B4B0A6', 256, 'plaster', .6, .8), 'e_pale': ('plaster', 'C2BAA8', 256, 'plaster'),
    'e_olive': ('render', '9A9D82', 256, 'plaster', .5, .8), 'e_blue': ('render', '8E9AA2', 256, 'plaster', .4, .8), 'inside': ('plaster', 'C8C2B2', 256, 'plaster'), 'inside_g': ('plaster', '9BA096', 256, 'plaster'),
    'brick': ('brick', '7A483B', 96, 'brick'), 'brick_r': ('brick', '70493A', 96, 'brick'), 'brick_w': ('brickw', 'B9B4AA', 192, 'brick'), 'rubble': ('rubble', 'A8A294', 192, 'concrete'),
    'ashlar': ('ashlar', 'A8A294', 192, 'concrete'), 'stone': ('rubble', 'A8A294', 192, 'concrete'), 'plinth': ('plinth', '7F7A70', 192, 'concrete'), 'cellar': ('rubble', '8A8478', 160, 'concrete'),
    'panel': ('panel', 'B4B0A6', 256, 'concrete'), 'slabs': ('boardform', 'B4B0A6', 256, 'concrete'), 'siding': ('panel', 'A9A79C', 256, 'concrete'), 'concrete': ('panel', 'B4B0A6', 320, 'concrete'),
    'sill': ('kerbst', 'A8A294', 160, 'concrete', .7, .45), 'tile': ('tile', '7E4435', 150, 'tile'), 'r_red': ('tile', '7E4435', 150, 'tile'), 'r_brown': ('tile', '6A4034', 150, 'tile'), 'r_slate': ('slate', '54575B', 88, 'tile'),
    'r_scale': ('slate', '4E5256', 88, 'tile'), 'r_eternit': ('eternit', '8D8D88', 192, 'tile'), 'r_felt': ('felt', '4A4A48', 256, 'concrete'), 'roof_flat': ('felt', '6E6D69', 256, 'concrete'),
    'r_tin': ('sheet', '8C8F90', 160, 'metal'), 'corrugated': ('sheet', '858989', 160, 'metal'), 'shutter_m': ('sheet', '8C8F90', 128, 'metal'), 'gutter': ('kerbst', '7D8080', 160, 'metal', .3, .3),
    'iron': ('rust', '4A3A30', 128, 'metal'), 'timber': ('wood2', '3A2C24', 96, 'wood', .25), 'timber_r': ('wood2', '6B2E24', 96, 'wood', .1), 'fascia': ('wood2', '4A3A2E', 96, 'wood', .3), 'barge': ('wood4', '5A4838', 96, 'wood', .5),
    'frame_d': ('wood2', '3A2C24', 96, 'wood', .25), 'planks': ('wood1', '665C52', 128, 'wood'), 'planks_d': ('wood2', '54463A', 128, 'wood', .4), 'boards': ('wood1', '6E5E4E', 128, 'wood'), 'cover': ('wood1', '665C52', 128, 'wood'),
    'floor_w': ('wood1', '66503E', 128, 'wood'), 'floor_in': ('wood1', '8A6A4E', 128, 'wood'), 'bark': ('bark', '5A4E42', 64, 'wood', .5), 'log': ('bark', '5E5346', 64, 'wood', .5), 'sh_green': ('wood4', '46604E', 96, 'wood', .1),
    'sh_red': ('wood4', '6B2E24', 96, 'wood', .1), 'sh_brown': ('wood4', '5A4230', 96, 'wood', .4), 'sh_blue': ('wood4', '4E6A7C', 96, 'wood', .1), 'straw': ('straw', 'A8915E', 96, 'grass'),
    'sack': ('render', '8A8A74', 64, 'dirt', .4), 'sack2': ('render', '94937E', 64, 'dirt', .4), 'canvas': ('render', '5C6248', 96, 'dirt', .2), 'red': ('plaster', 'A03A2C', 192, 'metal'), 'yellow': ('plaster', 'D0A632', 192, 'metal'),
    'white': ('plaster', 'E2E0D8', 256, 'metal'), 'frame': ('plaster', 'DAD8D0', 256, 'wood'), 'paint': ('plaster', 'BDBDB6', 256, 'concrete')}
# overlays on the ground: name -> (picture painted below, size of the mesh's picture along / across)
OVER = {'d_tracks': (128.0, 128.0), 'd_tyres': (128.0, 128.0), 'd_leaves': (256.0, 256.0), 'd_oil': (128.0, 128.0), 'd_edge': (192.0, 96.0)}


def lin(a): a = np.asarray(a, np.float32); return np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)
def srgb(a): a = np.clip(a, 0, 1); return np.where(a <= .0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - .055)
def hexlin(h): return lin([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])
def v2(s): return '[%.5f %.5f 0.0 0.0]' % (s, s)


# ---------------------------------------------------------------- pictures
def stock(path):
    """the parameters of a stock vmat, its pictures beside it (Source2Viewer, once)"""
    f = '%s/%s' % (STOCK, path)
    if not os.path.exists(f):
        r = subprocess.run([S2V, '-i', PAK, '--vpk_filepath', path + '_c', '-o', STOCK, '-d'], capture_output=True, text=True)
        if not os.path.exists(f): raise SystemExit('ground_own: cannot read %s: %s' % (path, (r.stdout + r.stderr)[-300:]))
    return dict(re.findall(r'"(\w+)"\s+"([^"]*)"', open(f, encoding='utf8').read()))


def picture(q, names, n, mode):
    from PIL import Image
    p = next((q[k] for k in names if str(q.get(k, '')).endswith('.png')), None)
    return None if p is None else Image.open(STOCK + '/' + p).convert(mode).resize((n, n), Image.LANCZOS)


def source(name):
    """writes the shared pictures of a source once; gives back its colour in linear light"""
    from PIL import Image
    path, k, n, dry = SRC[name]; q = stock(path); f = lambda w: '%s/%s/cf_%s_%s.png' % (OUT, REL, name, w); T = {}
    for a, _ in MAPS: T[a] = ['Texture%s%d' % (a, k), 'Texture%s%s' % (a, 'ABC'[k - 1]), 'TextureLayer%d%s' % (k, a)] + (['Texture' + a] if k == 1 else [])
    c = picture(q, T['Color'] + (['TextureBaseColor'] if k == 1 else []), n, 'RGB')
    if c is None: raise SystemExit('ground_own: no colour picture of layer %d in %s: %s' % (k, path, [(a, q[a]) for a in q if a.startswith('Texture')]))
    if not os.path.exists(f('height')):
        (picture(q, T['Normal'], n, 'RGB') or Image.new('RGB', (n, n), (128, 128, 255))).save(f('normal')); r = picture(q, T['Roughness'], n, 'L'); a = np.full((n, n), dry) if r is None else np.asarray(r, float) / 255
        Image.fromarray((np.clip(dry + .8 * (a - a.mean()), .3, 1) * 255).astype(np.uint8)).save(f('rough')); (picture(q, T['AmbientOcclusion'], n, 'L') or Image.new('L', (n, n), 255)).save(f('ao'))
        h = picture(q, T['Height'], n, 'L'); h = h if h is not None and np.asarray(h).std() > 3 else c.convert('L'); a = np.asarray(h, float); lo, hi = np.percentile(a, [.5, 99.5])
        Image.fromarray((np.clip((a - lo) / max(hi - lo, 1), 0, 1) * 255).astype(np.uint8)).save(f('height'))
    return lin(np.asarray(c, np.float32) / 255)


def recolour(a, h, keep=.7, contrast=1.0, flat=.7):
    """the picture with exactly that mean: large patches flattened (they show as a repeat), its own hues kept in part, the grain kept"""
    from scipy import ndimage as ndi
    t = hexlin(h); Y = np.maximum(a @ np.array([.2126, .7152, .0722], np.float32), 1e-4); lo = ndi.gaussian_filter(Y, len(a) / 7, mode='wrap'); g = (lo / Y.mean()) ** -flat
    hue = a / Y[..., None]; hue = hue / np.maximum(hue.reshape(-1, 3).mean(0), 1e-4); q = t * (Y * g / Y.mean())[..., None] ** contrast * (1 + keep * (hue - 1))
    for _ in range(6): q = np.clip(q * (t / np.maximum(q.reshape(-1, 3).mean(0), 1e-5)), .0015, .86)
    return q


def save(a, f):
    from PIL import Image
    Image.fromarray((srgb(a) * 255 + .5).astype(np.uint8)).save(f)


def overlays(d):
    """tread of a tank, tyres, fallen leaves, oil: colour and mask, painted here; the first two repeat along u"""
    from PIL import Image, ImageDraw, ImageFilter
    from scipy import ndimage as ndi
    def noise(n, s, seed, m=('wrap', 'wrap')): a = ndi.gaussian_filter(np.random.default_rng(seed).standard_normal((n, n)), s, mode=m); return a / a.std()
    n = 512; x, y = np.meshgrid((np.arange(n) + .5) / n, (np.arange(n) + .5) / n); w = noise(n, 14, 1); f = noise(n, 1.2, 2); dirt = hexlin('4A4032')[None, None] * np.exp(.16 * w + .12 * f)[..., None]
    def put(name, col, mask): save(np.clip(col, .002, .8), '%s/cf_%s_color.png' % (d, name)); Image.fromarray((np.clip(mask, 0, 1) * 255).astype(np.uint8)).save('%s/cf_%s_mask.png' % (d, name))
    side = lambda a, b, s: np.clip((y - a) / s, 0, 1) * np.clip((b - y) / s, 0, 1); bar = lambda k: np.clip(.5 + 3 * np.cos(2 * np.pi * k * x), 0, 1)                 # one tread: 30 u wide in the middle of 128, 16 bars
    put('d_tracks', dirt, side(.34, .66, .02) * (.35 + .5 * bar(16)) * np.clip(.75 + .35 * w, .1, 1)); lug = lambda c: np.clip(.5 + 1.6 * np.cos(2 * np.pi * (28 * x + 16 * np.abs(y - c))), 0, 1); t = sum(side(c - .06, c + .06, .02) * (.42 + .38 * lug(c) * ndi.gaussian_filter((np.abs(y - c) > .014).astype(float), 1.2)) for c in (.24, .76))
    put('d_tyres', dirt * .9, t * np.clip(.62 + .42 * w, .04, 1)); m = 1024; col = Image.new('RGB', (m, m), (112, 74, 34)); msk = Image.new('L', (m, m), 0); g, h = ImageDraw.Draw(col), ImageDraw.Draw(msk); r = np.random.default_rng(5)
    dens = .75 * noise(m, 70, 6) + 1.5 - 3.4 * (np.hypot(*np.meshgrid(np.linspace(-1, 1, m), np.linspace(-1, 1, m))) / .95) ** 2                                      # thins out before the border: no cut edge
                                                                                       # leaves of 3 to 5 u in drifts
    for _ in range(5200):
        px, py = r.integers(0, m, 2)
        if dens[py, px] < r.normal(.35, .6) or min(px, py, m - px, m - py) < 16: continue
        c = [(192, 138, 30), (138, 75, 34), (156, 98, 40), (110, 66, 34), (176, 120, 44), (92, 62, 38)][r.integers(6)]; s, a = r.uniform(5.5, 10), r.uniform(0, 6.28); k = r.uniform(.45, .8); e = r.uniform(.75, 1.1)
        q = [(s * u, s * k * v) for u, v in ((-1.25, 0), (-.8, .12), (-.35, .62), (.15, .72), (.7, .4), (1.1, 0), (.7, -.4), (.15, -.72), (-.35, -.62), (-.8, -.12))]; ca, sa = np.cos(a), np.sin(a)
        for ox in (-m, 0, m):
            for oy in (-m, 0, m):
                if not (-14 < px + ox < m + 14 and -14 < py + oy < m + 14): continue
                p = [(px + ox + u * ca - v * sa, py + oy + u * sa + v * ca) for u, v in q]; g.polygon(p, fill=tuple(int(v * e) for v in c)); h.polygon(p, fill=255); g.line([p[0], p[5]], fill=tuple(int(v * e * .72) for v in c), width=1)
    col.save('%s/cf_d_leaves_color.png' % d); msk.filter(ImageFilter.GaussianBlur(.6)).save('%s/cf_d_leaves_mask.png' % d); rr = np.hypot(x - .5, y - .5) * 2 + .16 * w * np.clip(1.4 - np.hypot(x - .5, y - .5) * 2, 0, 1)
    put('d_oil', np.broadcast_to(hexlin('1C1A19'), (n, n, 3)) * np.exp(.1 * f)[..., None], np.clip((.78 - rr) / .3, 0, 1) * .8)
    a = noise(n, 16, 11); b = noise(n, 5, 12); put('d_edge', recolour(source('earth')[::2, ::2], '4C4032'), np.clip(1.25 - np.abs(y - .5) * 2.9 + .34 * a + .16 * b, 0, 1) * np.clip(.86 + .1 * b, 0, 1))                    # earth trodden over an edge: thick in the middle, torn on both sides


# ---------------------------------------------------------------- the painted setts
def stones(polys, cnt, r, wob, warp, N, S, ncol):
    """gtex._stones without numba: the same sums, stone by stone"""
    D = np.full((N, N), -1e9, np.float32); I = np.full((N, N), -1, np.int32); LX = np.zeros((N, N), np.float32); LY = np.zeros((N, N), np.float32)
    for k in range(len(polys)):
        P = polys[k][:cnt[k]]; x = np.arange(int(P[:, 0].min() - 3), int(P[:, 0].max() + 3) + 1); y = np.arange(int(P[:, 1].min() - 3), int(P[:, 1].max() + 3) + 1); ix = np.ix_(y % N, x % N); w = warp[ix] * wob[k]
        px, py = x[None] + w[..., 0], y[:, None] + w[..., 1]; E = np.roll(P, -1, 0) - P; L = np.hypot(E[:, 0], E[:, 1]) + 1e-6; c = P.mean(0)
        d = (E[:, 0, None, None] * (py - P[:, 1, None, None]) - E[:, 1, None, None] * (px - P[:, 0, None, None])) / L[:, None, None]; dm = d.min(0)
        q = np.where(dm < -6 * r[k], dm, dm - r[k] * np.log(np.exp(-(d - dm) / r[k]).sum(0))); m = q > D[ix]
        for A, v in ((D, q), (I, np.full(q.shape, k)), (LX, px - c[0]), (LY, py - c[1])): t = A[ix]; t[m] = v[m]; A[ix] = t
    return D / S, I, LX / S, LY / S


def pebbles(X, Y, A, B, AN, Z, H, SQ, N, S, ncol):
    """gtex._pebbles without numba"""
    D = np.full((N, N), -1e9, np.float32); I = np.full((N, N), -1, np.int32); E = np.zeros((N, N), np.float32)
    for k in range(len(X)):
        R = max(A[k], B[k]) * S; c, s = np.cos(AN[k]), np.sin(AN[k]); x = np.arange(int(X[k] - R) - 1, int(X[k] + R) + 2); y = np.arange(int(Y[k] - R) - 1, int(Y[k] + R) + 2)
        dx, dy = (x[None] - X[k]) / S, (y[:, None] - Y[k]) / S; q = (np.abs((dx * c + dy * s) / A[k]) ** SQ[k] + np.abs((-dx * s + dy * c) / B[k]) ** SQ[k]) ** (1 / SQ[k])
        h = np.where(q < 1, Z[k] + H[k] * np.sqrt(np.maximum(1 - q ** 2.4, 0)), -1e9); ix = np.ix_(y % N, x % N); m = h > D[ix]
        for G, v in ((D, h), (I, np.full(q.shape, k)), (E, q)): t = G[ix]; t[m] = v[m]; G[ix] = t
    return D, I, E


def paint(d):
    """runs models/ground: setts, silt and the macro picture. This PC has no numba, so its two inner loops are replaced by those above"""
    if not KIT: raise SystemExit('ground_own: models/ground is not there')
    fake = False
    try: import numba
    except ImportError: m = types.ModuleType('numba'); m.njit = lambda *a, **k: (lambda f: f); m.prange = range; sys.modules['numba'] = m; fake = True
    sys.path.insert(0, KIT); import gtex, setts, soils, build
    if fake: gtex._stones, gtex._pebbles = stones, pebbles
    build.TEX = d; T = {}
    for j in ('soils.silt', 'setts.sett', 'setts.fan'): T.update(build.paint(j))
    build.macro(); json.dump(T, open(BASE + '/painted.json', 'w'), indent=1)


# ---------------------------------------------------------------- materials
def layer(P, k, name, colour, scale, turn):
    P.update({'Texture%s%d' % (a, k): '%s/%s_%s.png' % (REL, colour if b == 'color' else 'cf_' + name, b) for a, b in MAPS})
    P.update({'g_vTexCoordScale%d' % k: v2(scale), 'g_flTexCoordRotation%d' % k: '%.1f' % turn, 'g_vTexCoordCenter%d' % k: '[0.5 0.5 0.0 0.0]', 'g_vTexCoordOffset%d' % k: '[0.0 0.0 0.0 0.0]', 'g_nUVSet%d' % k: '1',
        'TextureMetalness%d' % k: '[0.0 0.0 0.0 0.0]', 'TextureTintMask%d' % k: '[1.0 1.0 1.0 0.0]', 'g_flWetnessDarkeningStrength%d' % k: '1.0'})


def vmat(shader, P, sound, what):
    return '// mg_coldfront %s (tools/gen/ground_own.py, AI-generated)\n"Layer0"\n{\n\t"shader"\t"%s.vfx"\n%s\t"SystemAttributes"\n\t{\n\t\t"PhysicsSurfaceProperties"\t"%s"\n\t}\n}\n' % (what, shader, ''.join('\t"%s"\t"%s"\n' % q for q in P.items()), sound)


BASIC = {'g_bFogEnabled': '1', 'g_flModelTintAmount': '1.0', 'g_vColorTint': '[1.0 1.0 1.0 0.0]', 'g_nTextureAddressModeU': '0', 'g_nTextureAddressModeV': '0'}


def blend(key, L, sound):
    u = L[0][2]; P = dict({'F_WETNESS': '1', 'F_ENABLE_LAYER_3': '1', 'F_SHARED_COLOR_OVERLAY': '1'}, **BASIC)
    P.update(g_fWetnessStrength='0.85', g_fWetEdgeStrength='0.20', g_fWetEdgeSpread='0.08', g_fPuddleRoughness='0.10', g_fPuddleStrength='0.60', g_fPuddleBlendSoftness='0.15', g_fRainStrength='0.0', g_fRippleStrength='0.0',
        g_bWetnessUseHeightmapAdjustments='1', g_nColorOverlayUVSet='1', g_nColorOverlayMode='0', g_flOverlayBrightnessContrast='1.0', g_flOverlayDarknessContrast='1.0', g_flOverlayTexCoordRotation='23.0', g_vOverlayTexCoordScale=v2(u / 4096),
        g_vOverlayTexCoordCenter='[0.5 0.5 0.0 0.0]', g_vOverlayTexCoordOffset='[0.0 0.0 0.0 0.0]', g_vColorOverlayLayerStrengths='[1.0 1.0 1.0 0.0]', TextureSharedColorOverlay=REL + '/cf_ground_macro.png')
    for k, (name, col, units, turn) in enumerate(L, 1):
        layer(P, k, name, 'cf_' + name if col is None else 'cf_%s_%s_g' % (name, col.lower()), u / units, turn)
        if k > 1: P['g_flBlendSoftness%d' % k] = '0.30'
    return vmat('csgo_environment_blend', P, sound, key + ': ' + ' / '.join(q[0] for q in L))


def overlay(name):
    """form of trenchwarfare's p_craters.py, lit as tools/stage_c.py OVERLAY_VMAT does it: without F_LIT a mark is drawn at full brightness, also in shadow"""
    return ('// mg_coldfront %s (tools/gen/ground_own.py, AI-generated)\nLayer0\n{\n\tshader "csgo_static_overlay.vfx"\n\tF_BLEND_MODE 1\n\tF_LIT 1\n\tg_flModelTintAmount "1.000"\n\tg_fTextureColorBrightness "1.000"\n\tg_fTextureColorContrast "1.000"\n'
        '\tg_fTextureColorSaturation "1.000"\n\tg_vColorTint "[1.000000 1.000000 1.000000 0.000000]"\n\tTextureColor "%s/cf_%s_color.png"\n\tg_bFogEnabled "1"\n\tg_nTextureAddressModeU "0"\n\tg_nTextureAddressModeV "0"\n\tg_flOpacityScale "1.000"\n'
        '\tTextureTranslucency "%s/cf_%s_mask.png"\n\tTextureNormal "materials/default/default_normal.tga"\n\tTextureRoughness "materials/default/default_rough.tga"\n\tTextureMetalness "materials/default/default_metal.tga"\n}\n') % (name, REL, name, REL, name)


def main(argv):
    d = OUT + '/' + REL; os.makedirs(d, exist_ok=True); w = lambda k, t: open('%s/%s.vmat' % (d, k), 'w', newline='\n').write(t); own = {}
    if '--marks' in argv: overlays(d); return 0
    if '--no-paint' not in argv and not all(os.path.exists('%s/cf_%s_color.png' % (d, n)) for n in PAINTED + ('sett',)): paint(d)
    jobs = {(n, c, '_g', .7, 1.0) for L, _ in BLEND.values() for n, c, *_ in L if c} | {(q[0], q[1], '', *(q[4:5] or (.7,)), *(q[5:6] or (1.0,))) for q in PLAIN.values() if q[1]}; have = {}
    for n, c, g, keep, con in sorted(jobs) if '--no-pictures' not in argv else ():
        if n not in have: have = {n: source(n)}; print('picture', n, flush=True)
        f = '%s/cf_%s_%s%s_color.png' % (d, n, c.lower(), g); q = recolour(have[n], c, keep, con); save(np.clip(q / GREY if g else q, 0, .9), f)
    if '--no-pictures' not in argv: overlays(d)
    px = lambda n: 2048 if n in PAINTED else SRC[n][2]
    for k, (L, s) in BLEND.items(): w('cf_' + k, blend(k, L, s)); own[k] = ['%s/cf_%s.vmat' % (REL, k), L[0][2], px(L[0][0])]
    for k, q in PLAIN.items():
        P = dict(BASIC); layer(P, 1, q[0], 'cf_' + q[0] if q[1] is None else 'cf_%s_%s' % (q[0], q[1].lower()), 1.0, 0.0); w('cf_m_' + k, vmat('csgo_environment', P, q[3], k)); own[k] = ['%s/cf_m_%s.vmat' % (REL, k), q[2], px(q[0])]
    for k, (u, _) in OVER.items(): w('cf_' + k, overlay(k)); own[k] = ['%s/cf_%s.vmat' % (REL, k), u, 1024 if k == 'd_leaves' else 512]
    keep = set(re.findall(r'cf_\w+\.png', ''.join(open(d + '/' + f, encoding='utf8').read() for f in os.listdir(d) if f.endswith('.vmat')))); gone = [f for f in os.listdir(d) if f.endswith('.png') and f not in keep]
    for f in gone: os.remove(d + '/' + f)
    miss = [f for f in keep if not os.path.exists(d + '/' + f)]; json.dump(own, open(BASE + '/own.json', 'w'), indent=1)
    print(len(own), 'materials,', len(keep), 'pictures, %.0f MB;' % (sum(os.path.getsize(d + '/' + f) for f in os.listdir(d)) / 1e6), 'missing:', miss or 'none'); return 1 if miss else 0


# ---------------------------------------------------------------- used by the generator
IN = 0                                              # 1 when our materials are in: some have a third layer or wetness the stock ones lack


def use(C=None):
    """our materials into ctx.MATS when they are built and wanted (run_gen --own --look full)"""
    global IN
    import ctx as X, ground_look as LK
    IN = 0
    if C is not None and (not C.own or C.look != 'full'): return False
    if not os.path.exists(BASE + '/own.json'):
        if C is not None: C.note('own ground and town materials are not built (tools/gen/ground_own.py): the stock ones stay')
        return False
    own = json.load(open(BASE + '/own.json'))
    for k, (p, u, px) in own.items(): X.vmesh.TEX_SIZE[p] = (px, px); X.MATS[k] = (p, u, X.MATS[k][2] if k in X.MATS else 'floor')
    LK.CLS.update({c: (v[0], (LK.TONE.get(c, 1.0) * GREY,) * 3) for c, v in LK.CLS.items() if v[0] in own}); IN = 1
    if LK.SNOW: import winter_mats; winter_mats.use(C)                                                        # the same with a layer of snow
    if LK.SNOW: import ground2; ground2.use(C)                                                                # COLDFRONT_GROUND2=1: the set of 1 Jan 2027 (models/ground/g2_*.py)
    return True


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
