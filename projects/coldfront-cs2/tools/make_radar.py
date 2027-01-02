"""make_radar.py: radar picture, overview file, loading slides and map icon of mg_coldfront.

  python tools/make_radar.py [--out D:/work/warfare3/own/ui] [--layout data/layout_blockout.json] [--slides a.jpg b.jpg ...] [--fresh] [--size 2048] [--icon-only]
writes  <out>/addon/panorama/images/overheadmaps/mg_coldfront_radar_psd.png + .vtex        content side; 2048 pictures, 5 u a pixel, lossless (tools/radarvtex.py), transparent off the play area
        <out>/game/resource/overviews/mg_coldfront.txt                                     GAME side (gotchas "Radar overview file": the copy in content is not read). `scale` = world units a pixel of the picture in its real size
        <out>/addon/panorama/images/map_icons/screenshots/1080p/mg_coldfront[_N].png       with --slides, two or more (create/loading.py; then cf_hud.py --slides N, or nothing compiles them)
        <out>/addon/panorama/images/map_icons/map_icon_mg_coldfront.svg
        <out>/preview.png                                                                  the picture on CS2's dark ground; preview_minimap.png = what the HUD shows at 1080p, six places
        <out>/radar.json                                                                   where each flag and name lies in the picture, for the test
A town map for soldiers, in winter: snow with hill shade and contour lines, streets with their names, the river with its bridges, rails, woods, houses with their roofs (red = one can go in, slate = closed, hatched = burnt out),
walls and cover, the border, both bases in their side's colour, the five flags with circle and letter. Everything comes from the generator: the ground from the layout's height grid, what stands on it from every solid body it
registers (C.solid) and from the roofs it builds, so a wall on the radar is a wall in the map. Seen in CS2: see D:/work/warfare4/reports/solid.md. AI-generated (Claude) for skink52."""
import argparse, hashlib, importlib, json, math, os, pickle, re, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); REPO = os.path.dirname(os.path.dirname(ROOT)); sys.path[:0] = [HERE + '/gen', REPO + '/create', REPO + '/tools']
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage as ndi

MAP, EXT, N, SS = 'mg_coldfront', 5120.0, 2048, 2; PX = N * SS / (2 * EXT)
# colours of the sheet
SNOW_LO, SNOW_HI, CONTOUR = (128, 137, 143), (190, 197, 199), (104, 92, 80)
WATER, DEEP, BANK, ICE = (74, 118, 142), (44, 82, 108), (30, 46, 58), (176, 200, 210)
ROADS = {'asphalt': ((222, 217, 203), (38, 38, 38), 5), 'cobble': ((226, 211, 180), (38, 38, 38), 5), 'slab': ((206, 206, 200), (52, 52, 52), 4), 'dirt': ((190, 178, 156), (74, 64, 52), 3), 'gravel': ((196, 188, 170), (74, 64, 52), 3)}
IN, SHUT, RUIN, DOOR, LINE = (176, 84, 58), (84, 93, 104), (126, 112, 98), (255, 224, 140), (20, 22, 25)
WALL, COVER, BRIDGE, TREE, FIR = (26, 27, 29), (82, 72, 60), (236, 228, 206), (88, 104, 78), (50, 80, 62)
WEST, EAST, GOLD, INK = (70, 138, 218), (226, 168, 52), (255, 214, 90), (24, 26, 28)
# street names, German as on the signs in the map; (road, where along it 0..1, name). The signposts (tools/gen/yard.py WAYS) point the same ways
NAMES = (('ring', .25, 'RINGSTRASSE'), ('ring', .76, 'RINGSTRASSE'), ('west_road', .58, 'TARNWITZER STR.'), ('east_road', .58, 'BRACKMUNDER STR.'), ('field_lane', .40, 'FELDWEG'), ('patrol_road', .40, 'KOLONNENWEG'),
    ('south_road', .46, 'SCHACHTSTRASSE'), ('north_road', .46, 'OBERAUER STRASSE'), ('mill_lane', .5, 'M\u00dcHLGASSE'), ('chapel_lane', .5, 'KAPELLENG.'), ('border_road', .61, 'GRENZSTR.'), ('old_road_w', .5, 'NEUE STR.'))
PLACES = (('church', 'Kirche'), ('O4e', 'Neubau'), ('B1', 'Vogtei'), ('N1', 'Gasthof'), ('D_goods', 'Bahnhof'))
FONTS = ('C:/Windows/Fonts/bahnschrift.ttf', 'C:/Windows/Fonts/arialbd.ttf', '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf')
SIDE = {'west': WEST, 'east': EAST}
# walls and cover by the layout's own words: (words, colour). First match wins
KINDS = (('hay|straw|bale|clamp', (168, 138, 66)), ('earth|berm|thorn|hedge|bank|terrace', (92, 102, 66)), ('log|timber|wood|post stack|fence|sleeper|stake|plank|crate|hoarding|pallet|barrel|boat|punt|trunk|fallen|willow|pollard|table|stall|cart|hut|palisade', (122, 88, 56)),
    ('sandbag|sack', (150, 132, 96)), ('tractor|lorry|bus|van|car\\b|truck|trailer|loader|excavator|combine|tank|wagon|machine|boiler|drum|fuel|barge|float', (70, 86, 100)), ('heap|rubble|spoil|boulder|stone|rock|grave', (112, 112, 110)), ('panel|concrete|brick|wall|parapet|bunker|chapel|column|pit', (58, 61, 66)))


def px(x, y): return (x + EXT) * PX, (EXT - y) * PX


def font(size, style='Bold SemiCondensed'):
    for p in FONTS:
        if os.path.exists(p):
            f = ImageFont.truetype(p, int(round(size)))
            try: f.set_variation_by_name(style)
            except Exception: pass
            return f
    return ImageFont.load_default()


def world(layout, cache, fresh):
    """height grid, solids, road lines, roofs and trees of the generator, cached by layout and generator files"""
    src = [layout] + sorted(os.path.join(HERE, 'gen', f) for f in os.listdir(HERE + '/gen') if f.endswith('.py')); h = hashlib.sha1(b'4' + b''.join(open(f, 'rb').read() for f in src)).hexdigest()[:12]
    f = '%s/world_%s.pkl' % (cache, h)
    if os.path.exists(f) and not fresh: return pickle.load(open(f, 'rb'))
    import ctx as X
    C = X.Ctx(layout, cache + '/gen', 'full'); X.polite(); C.quick = True; M = {q: importlib.import_module(q) for q in ('ground', 'town', 'play', 'light')}; roofs, trees = [], []; mesh, prop = C.mesh, C.prop; import shapes as S
    def spy(shape, layer='world', key=None, *a, **k):
        if key and shape and re.search(r'^canopy/|^railcars/', key): roofs.append((key, np.array(shape[0], np.float32), [tuple(map(int, q)) for q in shape[1]]))
        return mesh(shape, layer, key, *a, **k)
    def see(model, at, yaw=0.0, scale=1.0, key=None, *a, **k):
        m = C.model(model) if model in X.MODELS else model
        if re.search(r'tree_|trees/|poplar|spruce|cf_w_tree|cf_g_fruit', m) and not re.search(r'branch|stump', m): trees.append((float(at[0]), float(at[1]), float(np.max(scale)), m.split('/')[-1][:-5]))
        return prop(model, at, yaw, scale, key, *a, **k)
    C.mesh, C.prop = spy, see
    for q in ('town', 'play', 'light', 'ground'): M[q].plan(C)
    for q in ('ground', 'town'): M[q].build(C)
    R = C.R; trees += [(float(q['at'][0]), float(q['at'][1]), float(q['r']) / 90, 'broad_' + str(q['o'].get('id', ''))) for q in R.items if q['kind'] == 'tree']; words = {o['id']: str(o.get('kind') or '') + ' ' + str(o.get('note') or '') for k in ('walls', 'cover', 'props', 'railcars') for o in C.d[k]}
    for i, b in enumerate(C.d['buildings']):                                  # the roofs, from the same numbers as the houses'
        p = S.ccw(M['town'].H.house(C, i)[1]); q = np.array(p)
        if b.get('state') == 'ruin' or b.get('roof') in ('none', 'flat'): continue
        if len(p) == 4: s = S.roof(p, 0.0, b['roof'], float(C.core.roof_ridge(b, q)), 'tile'); roofs.append(('town/%s/roof' % b['id'], np.array(s[0], np.float32), [tuple(f) for f in s[1][1:]])); continue
        c, hl, hw, ax = C.core.obb(q); ax = np.array(ax, float); n = np.array((-ax[1], ax[0])); rise = .8 * float(hw)          # a house with more corners: one ridge along its length, each half cut out of its plan
        for e in (1, -1):
            h = S.clip([tuple(v) for v in p], tuple(c), tuple(np.array(c) + ax * 100 * e), 1)
            if h and len(h) > 2: h = S.ccw(h); roofs.append(('town/%s/roof' % b['id'], np.array([(*v, rise * (1 - abs(float((np.array(v) - c) @ n)) / float(hw))) for v in h], np.float32), [tuple(range(len(h)))]))
    W = dict(words=words, x0=R.x0, y0=R.y0, cell=R.cell, sheet=np.array(R.sheet, np.float32), water=np.array(R.water, np.float32), bz=[float(z) for z in R.bz], roofs=roofs, trees=trees,
        solids=[([tuple(map(float, q)) for q in s[0]], float(s[1]), float(s[2]), str(s[3]), str(s[4])) for s in C.solids], roads=[dict(id=r['id'], line=r['line'], half=r['half'], kind=r['kind']) for r in M['ground'].road_lines(C)],
        houses=[[tuple(map(float, q)) for q in M['town'].H.house(C, i)[1]] for i in range(len(C.d['buildings']))])
    os.makedirs(cache, exist_ok=True); pickle.dump(W, open(f, 'wb')); return W


def surf(W, x, y): return float(W['sheet'][min(max(int((y - W['y0']) / W['cell']), 0), W['sheet'].shape[0] - 1), min(max(int((x - W['x0']) / W['cell']), 0), W['sheet'].shape[1] - 1)])


def poly_of(o):
    if 'poly' in o: return [tuple(q) for q in o['poly']]
    import shapes as S
    return S.rect(tuple(o['at']), tuple(o.get('size') or (2 * o.get('r', 60),) * 2), o.get('yaw', 0.0))


def mix(a, b, t): return tuple(int(round(x + (y - x) * t)) for x, y in zip(a, b))


class Sheet:
    """the picture in the making: an RGB image of N * SS and its pens, all in world units"""
    def __init__(self, im): self.im = im; self.g = ImageDraw.Draw(im)
    def poly(self, p, fill, line=None, w=1.0):
        q = [px(*c[:2]) for c in p]; self.g.polygon(q, fill=fill)
        if line: self.g.line(q + q[:2], fill=line, width=max(1, round(w * SS)), joint='curve')
    def lane(self, ln, half, col):
        q = [px(*c[:2]) for c in ln]; r = half * PX; self.g.line(q, fill=col, width=max(1, round(2 * r)), joint='curve')
        if r > 2: [self.g.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=col) for c in q[1:-1]]
    def line(self, ln, w, col): self.g.line([px(*c[:2]) for c in ln], fill=col, width=max(1, round(w * SS)), joint='curve')
    def dash(self, ln, on, off, w, col, start=0.0):
        import shapes as S
        ln = [tuple(c[:2]) for c in ln]; L = S.cum(ln); s = start
        while s < L[-1]: e = min(s + on, L[-1]); self.line([S.at_s(ln, v, L) for v in np.linspace(s, e, max(2, int((e - s) / 24) + 2))], w, col); s += on + off
    def over(self, mask, col, a):
        """col over the picture where the L mask says so, a = 0..1"""
        self.im.paste(Image.new('RGB', self.im.size, col), mask=mask.point(lambda v: int(v * a)) if a < 1 else mask)
    def mask(self): return Image.new('L', self.im.size, 0)
    def text(self, at, s, size, col, halo=INK, hw=2.2, turn=0.0, space=0.0, style='Bold SemiCondensed'):
        """words round a place, letter by letter when they are spaced; halo all round"""
        f = font(size * SS, style); w = [f.getlength(c) + space * size * SS for c in s]; W_ = sum(w) - space * size * SS; h = size * SS * 1.5; b = round(hw * SS); t = Image.new('L', (int(W_ + 6 * b), int(h + 4 * b)), 0); k = Image.new('L', t.size, 0); x = 3 * b
        for c, v in zip(s, w): ImageDraw.Draw(k).text((x, t.size[1] / 2), c, fill=255, font=f, anchor='lm', stroke_width=b, stroke_fill=255); ImageDraw.Draw(t).text((x, t.size[1] / 2), c, fill=255, font=f, anchor='lm'); x += v
        if turn: t, k = (q.rotate(turn, Image.BICUBIC, True) for q in (t, k))
        o = (int(at[0] - t.size[0] / 2), int(at[1] - t.size[1] / 2)); self.im.paste(halo, o, k.point(lambda v: int(v * .86))); self.im.paste(col, o, t); return o + (o[0] + t.size[0], o[1] + t.size[1])
    def along(self, ln, mid, s, size, col, space=.10, halo=INK, hw=2.0, style='Bold SemiCondensed'):
        """a name that follows a line, mid = 0..1 along it; reads from left to right"""
        import shapes as S
        q = [px(*c[:2]) for c in ln]; L = S.cum(q); m = mid * L[-1]; a, b = S.at_s(q, max(0, m - 40), L), S.at_s(q, min(L[-1], m + 40), L)
        if b[0] < a[0]: q = q[::-1]; L = S.cum(q); m = L[-1] - m
        f = font(size * SS, style); w = [f.getlength(c) + space * size * SS for c in s]; x = m - sum(w) / 2; J = []
        for c, v in zip(s, w):
            p = S.at_s(q, min(max(x + v / 2, 0), L[-1]), L); a, b = S.at_s(q, max(0, x + v / 2 - 34 * SS), L), S.at_s(q, min(L[-1], x + v / 2 + 34 * SS), L); J.append((c, p, -math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])))); x += v
        for d in (1, 0):                                      # first every halo, then every letter
            for c, p, t in J:
                if c == ' ': continue
                k = int(size * SS * 2.2); i = Image.new('L', (k, k), 0); ImageDraw.Draw(i).text((k / 2, k / 2), c, fill=255, font=f, anchor='mm', stroke_width=round(hw * SS) * d, stroke_fill=255); i = i.rotate(t, Image.BICUBIC); self.im.paste(halo if d else col, (int(p[0] - k / 2), int(p[1] - k / 2)), i.point(lambda v: int(v * .84)) if d else i)


def ground(d, W):
    """snow with hill shade and contour lines; the kinds of ground; the river"""
    n = N * SS; ax = (np.arange(n) + .5) / PX - EXT; gx, gy = np.meshgrid(ax.astype('f4'), (-ax).astype('f4')); ij = [((gy - W['y0']) / W['cell'] - .5).ravel(), ((gx - W['x0']) / W['cell'] - .5).ravel()]; del gx, gy
    def grid(a, o=1): return ndi.map_coordinates(a, ij, order=o, mode='nearest', output=np.float32).reshape(n, n)
    Z = grid(ndi.gaussian_filter(W['sheet'], 1.2)); m = Image.new('L', (n, n), 0); ImageDraw.Draw(m).polygon([px(*q) for q in d['boundary']], fill=255); play = np.asarray(m) > 0
    lo, hi = np.percentile(Z[play], [1, 99]); t = np.clip((Z - lo) / (hi - lo), 0, 1); s0, s1 = np.gradient(ndi.gaussian_filter(Z, 3 * SS)); shade = np.clip((s0 - s1 * .75) * PX * -62, -34, 26); del s0, s1       # light from the north-west, as on every map
    r = np.random.default_rng(7); grain = ndi.zoom(r.random((n // 16, n // 16), 'f4'), 16, order=1)[:n, :n] * 7 - 3.5
    im = np.empty((n, n, 3), np.float32)
    for k in range(3): im[..., k] = SNOW_LO[k] + (SNOW_HI[k] - SNOW_LO[k]) * (.35 + .65 * t) + shade + grain
    del shade, grain, t; c = ndi.gaussian_filter(Z, 2 * SS); q = np.floor(c / 32); e = (q != ndi.minimum_filter(q, 2)); main = ndi.binary_dilation(e & (np.round(c / 32) % 4 == 0), iterations=SS // 2); slope = np.hypot(*np.gradient(c)) * PX; flat = slope < .012      # a level field has no lines, only noise
    for k in range(3): im[..., k][e & ~flat] += (CONTOUR[k] - im[..., k][e & ~flat]) * .40; im[..., k][main & ~flat] += (CONTOUR[k] - im[..., k][main & ~flat]) * .30
    del c, q, e, main, flat; wz = np.where(W['water'] > -1e8, W['water'], np.nan); wet = grid((np.nan_to_num(wz, nan=-1e4) > W['sheet'] - 2).astype(np.float32)) > .5; dep = grid(np.clip(np.nan_to_num(wz, nan=-1e4) - W['sheet'], 0, 200))
    return im, Z, play, wet, dep


def draw(d, W):
    import shapes as S
    im, Z, play, wet, dep = ground(d, W); n = N * SS; A = Sheet(Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))); del im
    # --- what the ground is made of
    for q in d['grounds']:
        if len(q['poly']) < 3: continue
        c, a = {'market': ((214, 200, 172), .34), 'mill_quay': ((214, 200, 172), .30), 'rail_yard': ((74, 70, 66), .38), 'crossing': ((214, 212, 204), .40), 'farm_yard': ((178, 154, 122), .40), 'base_w': (WEST, .20), 'base_e': (EAST, .20), 'gate_street_w': ((214, 200, 172), .5), 'gate_street_e': ((214, 200, 172), .5)}.get(q['id'], (None, 0))
        if c: m = A.mask(); ImageDraw.Draw(m).polygon([px(*v) for v in q['poly']], fill=255); m = m.filter(ImageFilter.GaussianBlur(7 * SS)) if q['id'] in ('rail_yard', 'farm_yard') else m; A.over(m, c, a)
    # --- woods: a green ground tone under the trees
    m = A.mask(); g = ImageDraw.Draw(m); [g.polygon([px(*v) for v in w['poly']], fill=255) for w in d['woods'] if len(w.get('poly') or ()) > 2]; A.over(m.filter(ImageFilter.GaussianBlur(9 * SS)), (96, 116, 92), .50)
    # --- roads: dark casing, light body; tracks with broken edges
    R = [r for r in W['roads'] if r['kind'] != 'ballast']; surface = {r['id']: r['surface'] for r in d['roads']}; order = {'gravel': 0, 'dirt': 1, 'slab': 2, 'asphalt': 3, 'cobble': 4}; R.sort(key=lambda r: order.get(surface.get(r['id']), 3)); st = lambda r: ROADS[surface.get(r['id'], 'asphalt')]
    LANE = .80                                               # the carriageway is drawn a little narrower than the strip: kerb and snow bank take the rest
    for r in R:
        if r.get('loop') or math.dist(r['line'][0][:2], r['line'][-1][:2]) < 4: r['line'] = list(r['line']) + [r['line'][1]]
    for r in R: A.lane(r['line'], r['half'] * LANE + st(r)[2] / SS / PX * .9, st(r)[1])
    for r in R: A.lane(r['line'], r['half'] * LANE, st(r)[0])
    for r in R:
        if surface.get(r['id']) in ('dirt', 'gravel'): A.dash(r['line'], 90, 60, 1.6, mix(st(r)[0], INK, .45))
        elif surface.get(r['id']) == 'slab':                   # joints of the slab road, straight across it
            ln = [tuple(c[:2]) for c in r['line']]; L = S.cum(ln); O, Q = S.offsets(ln, r['half'] * LANE); a, b = S.cum(O), S.cum(Q); [A.line([S.at_s(O, v * a[-1], a), S.at_s(Q, v * b[-1], b)], 1.0, mix(st(r)[0], INK, .34)) for v in np.arange(0, 1, 92 / L[-1])]
    # --- the river, bank line, a rim of ice
    a = np.asarray(A.im, np.float32).copy(); k = np.clip(dep / 80, 0, 1); inn = ndi.distance_transform_edt(wet) / SS; rim = ndi.binary_dilation(wet, iterations=2 * SS) & ~wet; ice = wet & (inn < 3.2)
    for c in range(3): a[..., c] = np.where(wet, WATER[c] * (1 - k) + DEEP[c] * k, a[..., c]); a[..., c][ice] = ICE[c]; a[..., c][rim] = BANK[c]
    for f in (13, 24): w = wet & (np.abs(inn - f) < .8); a[w] = a[w] * .55 + np.array(ICE) * .45       # water lines along the banks
    A = Sheet(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))); del a, inn, rim, ice, k
    # --- rails: a dark bed, sleepers, two rails
    for r in W['roads']:
        if r['kind'] == 'ballast': A.lane(r['line'], 52, (92, 86, 80)); A.dash(r['line'], 9, 31, 62 * 2 * PX / SS / 2, (48, 42, 38)); [A.line(o, 1.7, (16, 17, 19)) for o in S.offsets([tuple(c[:2]) for c in r['line']], 17)]
    # --- bridges
    for b in d['bridges']:
        ln = [tuple(q[:2]) for q in b['line']]; L, Q = S.offsets(ln, b['w'] / 2); blown = b['id'].startswith('blown'); A.poly(L + Q[::-1], mix(BRIDGE, RUIN, .55) if blown else BRIDGE); [A.line(e, 2.6, LINE) for e in (L, Q)]
        if b['w'] < 200:
            s = S.cum(ln)[-1]; [A.line([S.at_s(L, v * S.cum(L)[-1] / s), S.at_s(Q, v * S.cum(Q)[-1] / s)], .8, mix(BRIDGE, INK, .45)) for v in np.arange(20, s, 26)]
    # --- the border: red and white, over ground and road, under the houses
    b = d['border']['line']; A.line(b, 5.2, (70, 20, 18)); A.line(b, 3.6, (240, 236, 228)); A.dash(b, 60, 60, 3.6, (196, 40, 36))
    # --- trees
    T = [(x, y, k, m) for x, y, k, m in W['trees'] if S.inside(x, y, d['boundary'])]; g = A.g; r = np.random.default_rng(3)
    for w in d['woods']:                                       # a wood is full of them, whatever single trunks the generator sets
        b = S.bounds(w['poly']); ok = 'orchard' not in w['id']
        for x in np.arange(b[0] + 40, b[2], 118) if ok else ():
            for y in np.arange(b[1] + 40, b[3], 118):
                q = (float(x + r.uniform(-34, 34)), float(y + r.uniform(-34, 34)))
                if S.inside(*q, w['poly']) and S.inside(*q, d['boundary']) and all(math.dist(q, v[:2]) > 74 for v in T) and not any(S.dist(*q, s[0]) < 40 for s in W['solids'] if s[3] != 'tree' and s[4] != 'clip' and abs(s[0][0][0] - q[0]) < 400 and abs(s[0][0][1] - q[1]) < 400): T.append((*q, float(r.uniform(.8, 1.1)), 'spruce'))
    low = {'maple': 120, 'broad': 120, 'poplar': 60, 'fruit': 56}
    for x, y, k, m in sorted(T, key=lambda q: -q[1]):
        u, v = px(x, y); fir = 'spruce' in m or 'fir' in m or 'cedar' in m; r = (78 if fir else next((z for q, z in low.items() if q in m), 90) * min(1.3, max(.7, k))) * PX; r = min(max(r, 5 * SS), 15 * SS); e = r * .28
        g.ellipse([u - r + e, v - r + e, u + r + e, v + r + e], fill=(70, 78, 80))
        if fir:
            P = [(u + math.cos(i * math.pi / 8) * r * (1.12 if i % 2 == 0 else .62), v + math.sin(i * math.pi / 8) * r * (1.12 if i % 2 == 0 else .62)) for i in range(16)]; g.polygon(P, fill=FIR, outline=INK); g.ellipse([u - r * .5, v - r * .55, u + r * .1, v + r * .05], fill=mix(FIR, (230, 236, 238), .55))
        else: g.ellipse([u - r, v - r, u + r, v + r], fill=TREE, outline=INK, width=SS // 2 + 1); g.ellipse([u - r * .62, v - r * .66, u + r * .12, v + r * .06], fill=mix(TREE, (230, 236, 238), .5)); g.ellipse([u - SS, v - SS, u + SS, v + SS], fill=INK)
    # --- walls and cover: dark = over a man's head, brown = to the chest. A shadow makes them stand
    enter = [bool(b.get('doors')) for b in d['buildings']]; J = []
    for (p, z0, z1, tag, kind) in sorted(W['solids'], key=lambda s: s[2]):
        c = S.centre(p); z = surf(W, *c)
        if tag == 'edge' or kind == 'clip' or not S.inside(*c, d['boundary']) or tag in ('floor', 'stair', 'cellar') or re.search(' (deck|rail|post|roof)$', tag) or z1 < z + 40 or (z0 > z + 60 and 'parapet' not in tag): continue
        i = next((i for i, q in enumerate(W['houses']) if S.inside(*c, q)), None)
        if i is not None: continue
        if tag == 'tree': continue
        k = W['words'].get(tag.split(' ')[0], '') + ' ' + tag; J.append((p, next((c_ for w_, c_ in KINDS if re.search(w_, k)), COVER), z1 - z >= 72))
    m = A.mask(); g = ImageDraw.Draw(m); o = 2.2 * SS; [g.polygon([(u + o, v + o) for u, v in (px(*c) for c in p)], fill=255) for p, _, h in J if h]; A.over(m, (30, 36, 42), .55); [A.poly(p, mix(c, (236, 240, 242), .10 if h else .30), INK if h else mix(c, INK, .6), 1.5 if h else .9) for p, c, h in sorted(J, key=lambda q: q[2])]
    # --- roofs over places (loading bays, sheds, nets): one sees the ground through them
    m = A.mask(); g = ImageDraw.Draw(m); Q = [poly_of(c) for c in d['canopies'] if 'poly' in c or 'at' in c]; [g.polygon([px(*v) for v in q], fill=255) for q in Q]; A.over(m, (150, 128, 96), .62); [A.line(q + q[:1], 1.5, INK) for q in Q]
    houses(A, d, W, enter)
    frame(A, d, W)
    return finish(A, d, play)


def houses(A, d, W, enter):
    import shapes as S
    R = {}; L = np.array((-.55, .55, .63))                     # light from the north-west, rather low
    for k, v, f in W['roofs']:
        if k.startswith('town/'): R.setdefault(k.split('/')[1], []).append((k, v, f))
    m = A.mask(); g = ImageDraw.Draw(m)                        # shadows first, longer for a higher house
    for b, p in zip(d['buildings'], W['houses']):
        o = (3.0 if b.get('state') == 'ruin' else 3.4 + min(b['h'], 760) / 110) * SS; q = [px(*c) for c in p]; g.polygon(q, fill=255); [g.polygon([q[i - 1], q[i], (q[i][0] + o, q[i][1] + o), (q[i - 1][0] + o, q[i - 1][1] + o)], fill=255) for i in range(len(q))]; g.polygon([(u + o, v + o) for u, v in q], fill=255)
    A.over(m, (22, 28, 36), .55)
    for b, p, e in zip(d['buildings'], W['houses'], enter):
        if b.get('state') == 'ruin':                           # walls that still stand, rubble between them
            A.poly(p, RUIN); m = A.mask(); g = ImageDraw.Draw(m); x0, y0, x1, y1 = (lambda q: (min(c[0] for c in q), min(c[1] for c in q), max(c[0] for c in q), max(c[1] for c in q)))([px(*c) for c in p]); [g.line([(x, y1), (x + (y1 - y0), y0)], fill=255, width=round(1.5 * SS)) for x in np.arange(x0 - (y1 - y0), x1, 7 * SS)]
            k = A.mask(); ImageDraw.Draw(k).polygon([px(*c) for c in p], fill=255); A.over(ImageChops.multiply(m, k), (56, 48, 42), 1); [A.line([tuple(c[:2]) for c in w['line']], 3.6, LINE) for w in b['ruin']['walls']]; continue
        c = IN if e else SHUT; A.poly(p, mix(c, (214, 220, 224), .34), LINE, 2.2); F = []          # a flat roof lies under snow
        if not R.get(b['id']): q = S.grow(p, -14) if len(p) == 4 else None; A.line(q + q[:1], 1.2, mix(c, INK, .35)) if q else None
        for k, v, f in R.get(b['id'], ()):
            for q in f:
                P = v[list(q)]; nn = np.cross(P - P[0], np.roll(P, -1, 0) - P[0]).sum(0); a = np.linalg.norm(nn)
                if a > 1 and nn[2] / a > .12: F.append((float(P[:, 2].mean()), P, nn / a))
        for z, P, nn in sorted(F, key=lambda q: q[0]):
            s = float(nn @ L); flat = nn[2] > .97; t = .5 if flat else s; A.poly(P, mix(mix(c, (18, 20, 26), .48), mix(c, (236, 240, 242), .52), min(max((t - .02) / .92, 0), 1)))          # the side towards the light carries the snow
        seen = set()                                           # ridges and hips: an edge that two faces of different lean share
        for z, P, nn in F:
            for i in range(len(P)):
                a, b_ = tuple(np.round(P[i - 1], 0)), tuple(np.round(P[i], 0)); key = (min(a, b_), max(a, b_))
                if key in seen: A.line([a[:2], b_[:2]], 1.1, mix(c, (250, 250, 250), .62))
                seen.add(key)
        q = [tuple(c_) for c_ in p]; A.line(q + q[:2], 2.2, LINE)
        for o in (b.get('doors') or []):                      # where one goes in
            x, y = o[:2]; k = min(range(len(p)), key=lambda k: S.arc([p[k - 1], p[k]], (x, y))[1]); u = np.subtract(p[k], p[k - 1]); u = u / np.hypot(*u); w = max(o[2], 52) / 2 if len(o) > 2 else 32; A.line([(x - u[0] * w, y - u[1] * w), (x + u[0] * w, y + u[1] * w)], 3.8, DOOR)
    for l in d['landmarks']:                                   # towers one steers by
        if l['id'] in ('E_tower', 'D_watertower', 'mill_chimney', 'pump_chimney', 'crane'):
            u, v = px(*l['at']); r = 7.5 * SS; A.g.ellipse([u - r, v - r, u + r, v + r], fill=(232, 228, 216), outline=LINE, width=round(1.6 * SS)); A.g.ellipse([u - r * .42, v - r * .42, u + r * .42, v + r * .42], fill=LINE)
    t = next((i for i, b in enumerate(d['buildings']) if b['id'] == 'church_tower'), None)
    if t is not None: u, v = px(*S.centre(W['houses'][t])); r = 11 * SS; w = round(2.6 * SS); [A.g.line(q, fill=c, width=k) for c, k in ((LINE, w + 3 * SS), ((250, 246, 236), w)) for q in ([(u, v - r), (u, v + r)], [(u - r * .66, v - r * .28), (u + r * .66, v - r * .28)])]


def frame(A, d, W):
    """grid, names, bases, flags: what a printer lays over the map last"""
    import shapes as S
    R = {r['id']: r['line'] for r in W['roads']}
    m = A.mask(); g = ImageDraw.Draw(m); [(g.line([px(k * 1024, -EXT), px(k * 1024, EXT)], fill=255, width=SS), g.line([px(-EXT, k * 1024), px(EXT, k * 1024)], fill=255, width=SS)) for k in range(-4, 5)]; A.over(m, (30, 50, 78), .26)
    for k, t, s in NAMES:
        if k in R: A.along(R[k], t, s, 21, (30, 28, 26), halo=(238, 232, 218), hw=1.6)
    w = d['water'][0]['line']; A.along([tuple(q[:2]) for q in w], .135, 'HOLDER', 22, (222, 238, 244), .30, halo=DEEP, hw=1.6)
    B = {b['id']: p for b, p in zip(d['buildings'], W['houses'])}
    for k, s in PLACES:
        if k in B: c = S.centre(B[k]); A.text(px(c[0], c[1] - (150 if k == 'church' else 0)), s, 18, (252, 246, 232), hw=1.9)
    for s, t in (('west', 'WEST'), ('east', 'EAST')):
        b = d['bases'][s]; p = [tuple(q) for q in b['poly']]; A.line(p + p[:2], 3.4, SIDE[s]); c = S.centre(p); u, v = px(c[0] - 60, c[1] - 120) if s == 'west' else px(c[0] + 120, c[1] + 40); A.text((u, v), t, 58, mix(SIDE[s], (255, 255, 255), .25), hw=3.6, space=.06)
    for a in d['aa']: sign(A, a['at'], 'aa')
    for f in d['flags']:
        u, v = px(*f['at']); r = f['r'] * PX; m = A.mask(); g = ImageDraw.Draw(m); g.ellipse([u - r, v - r, u + r, v + r], fill=255); A.over(m, GOLD, .16)
        for c, w_ in ((INK, 6.4), (GOLD, 3.4)): e = w_ * SS / 2; A.g.ellipse([u - r - e, v - r - e, u + r + e, v + r + e], outline=c, width=round(w_ * SS))
    for f in d['flags']:
        u, v = px(*f['at']); r = 38 * SS; A.g.ellipse([u - r, v - r, u + r, v + r], fill=INK, outline=GOLD, width=round(5 * SS)); k = font(60 * SS, 'Bold'); A.g.text((u, v), f['id'], fill=(255, 250, 236), font=k, anchor='mm'); A.text((u, v + (38 + 17) * SS), f['name'], 22, (255, 246, 220), hw=2.4)


def sign(A, at, kind):
    """an anti-air gun: the mark armies use, a dome over a barrel"""
    u, v = px(*at); r = 12 * SS; A.g.rounded_rectangle([u - r, v - r * .8, u + r, v + r * .8], 2 * SS, fill=(236, 232, 220), outline=INK, width=round(1.8 * SS)); w = round(2 * SS); A.g.arc([u - r * .62, v - r * .30, u + r * .62, v + r * 1.0], 180, 360, fill=INK, width=w); A.g.line([(u, v + r * .36), (u, v - r * .56)], fill=INK, width=w)


def finish(A, d, play):
    a = np.asarray(A.im, np.float32).copy(); D = ndi.distance_transform_edt(~play) / PX; inn = ndi.distance_transform_edt(play) / SS; al = np.where(play, 255, 0).astype(np.float32); al = np.maximum(al, 150 * np.clip(1 - D / 420, 0, 1) ** 1.6); a[~play] *= .42; a[play & (inn < 2.6)] = (240, 234, 218); a[(~play) & (D * PX / SS < 2)] = INK
    q = np.empty((N, N, 4), np.float32); q[..., 3] = al.reshape(N, SS, N, SS).mean((1, 3))
    for k in range(3): q[..., k] = (a[..., k] * al / 255).reshape(N, SS, N, SS).mean((1, 3)) / np.maximum(q[..., 3], 1) * 255
    return Image.fromarray(np.clip(q + .5, 0, 255).astype(np.uint8), 'RGBA')


def overview(d):
    s = {k: np.mean(d['bases'][k]['spawns'], 0) for k in d['bases']}; f = lambda q: ((q[0] + EXT) / (2 * EXT), (EXT - q[1]) / (2 * EXT)); w, e = f(s['west']), f(s['east'])
    return ('// mg_coldfront radar, made by tools/make_radar.py (AI-generated). Goes into the GAME folder of the addon.\n"%s"\n{\n\t"material"\t"overviews/%s_radar"\n\t"pos_x"\t\t"%d"\n\t"pos_y"\t\t"%d"\n\t"scale"\t\t"%.4f"\n'
        '\t"rotate"\t"0"\n\t"zoom"\t\t"1.0"\n\n\t"CTSpawn_x"\t"%.3f"\n\t"CTSpawn_y"\t"%.3f"\n\t"TSpawn_x"\t"%.3f"\n\t"TSpawn_y"\t"%.3f"\n}\n') % (MAP, MAP, -EXT, EXT, 2 * EXT / N, *w, *e)          # world units a pixel of the picture as it is (2048: 5.0). Seen in CS2 on 2 January 2027: with the 10.0 of a 1024 picture every man stands at half his way from the upper left corner


def vtex():
    sys.path.append(REPO + '/tools'); import radarvtex; t = radarvtex.text('panorama/images/overheadmaps/%s_radar_psd.png' % MAP, N); assert '"m_nOutputMaxDimension" "int" "%d"' % N in t; return t      # lossless (repo rule), never under the picture's size


ICON = ('<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64"><path fill="#ffffff" fill-rule="evenodd" d="M32 2 60 12v20c0 15-12 25-28 30C16 57 4 47 4 32V12zM32 7 9 15v17c0 12 9 20 23 25 14-5 23-13 23-25V15z"/>'
    '<path fill="#ffffff" d="M14 22h11v5h4v-5h6v5h4v-5h11v8H14zM14 33h8v13l-8-7zM25 33h6l-3 4 4 4-4 5 3 6-6-3zM39 33h11v6l-11 9-3-5 4-4-4-4z"/></svg>\n')                     # shield with a broken wall


def minimap(im, at, wide=247, span=5800.0, turn=0.0):
    """what the round minimap shows at 1080p (measured in a CS2 picture of v23, cl_radar_scale 0.7): `wide` screen pixels for `span` units, bilinear, without mips, as the game draws it"""
    k = span / (2 * EXT) * N / wide; u, v = (at[0] + EXT) / (2 * EXT) * N, (EXT - at[1]) / (2 * EXT) * N; c, s = math.cos(math.radians(turn)) * k, math.sin(math.radians(turn)) * k; h = wide / 2
    b = Image.new('RGBA', im.size, (18, 20, 22, 255)); b.alpha_composite(im); q = b.convert('RGB').transform((wide, wide), Image.AFFINE, (c, s, u - c * h - s * h, -s, c, v + s * h - c * h), Image.BILINEAR); m = Image.new('L', (wide * 4,) * 2, 0); ImageDraw.Draw(m).ellipse([4, 4, wide * 4 - 4] * 1 + [wide * 4 - 4], fill=255); o = Image.new('RGB', (wide, wide), (52, 54, 58)); o.paste(q, mask=m.resize((wide, wide), Image.LANCZOS)); return o


def main():
    global N, PX
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); p.add_argument('--out', default=os.environ.get('COLDFRONT_WORK', 'D:/work/warfare3') + '/own/ui'); p.add_argument('--size', type=int, default=N)
    p.add_argument('--layout', default=ROOT + '/data/layout_blockout.json'); p.add_argument('--slides', nargs='*', default=[]); p.add_argument('--fresh', action='store_true'); a = p.parse_args(); N = a.size; PX = N * SS / (2 * EXT)
    d = json.load(open(a.layout, encoding='utf8')); W = world(a.layout, a.out + '/work', a.fresh); im = draw(d, W); w = lambda f: (os.makedirs(os.path.dirname(a.out + '/' + f), exist_ok=True), a.out + '/' + f)[1]
    im.save(w('addon/panorama/images/overheadmaps/%s_radar_psd.png' % MAP)); open(w('addon/panorama/images/overheadmaps/%s_radar_psd.vtex' % MAP), 'w', newline='\n').write(vtex())
    open(w('game/resource/overviews/%s.txt' % MAP), 'w', newline='\n').write(overview(d)); open(w('addon/panorama/images/map_icons/map_icon_%s.svg' % MAP), 'w', newline='\n').write(ICON)
    v = Image.new('RGBA', im.size, (18, 20, 22, 255)); v.alpha_composite(im); v.convert('RGB').save(w('preview.png')); P = [f['at'] for f in d['flags']] + [d['bases']['west']['at']]; s = Image.new('RGB', (300 * 6 + 10, 620), (52, 54, 58))
    for i, q in enumerate(P): s.paste(minimap(im, q), (10 + 300 * i, 10)); s.paste(minimap(im, q, turn=35), (10 + 300 * i, 320))
    s.save(w('preview_minimap.png')); json.dump(dict(size=N, units=2 * EXT / N, flags={f['id']: [(f['at'][0] + EXT) / (2 * EXT) * N, (EXT - f['at'][1]) / (2 * EXT) * N] for f in d['flags']}), open(w('radar.json'), 'w'))
    if a.slides:
        sys.path.append(REPO + '/create'); import loading; print('slides:', loading.write_slides(a.out + '/addon', MAP, a.slides), '-> tools/cf_hud.py --slides %d' % len(a.slides))
    print(overview(d)); print('written to', a.out)


if __name__ == '__main__': main()
