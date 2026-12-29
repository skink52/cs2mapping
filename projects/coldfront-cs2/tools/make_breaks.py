"""make_breaks.py: what breaks on mg_coldfront: cracked wall sections that a shell, a rocket or a tank opens (their chunks, the foot that stays, the rubble), breakable twins of crates, bottles, fence, sledge,
snowman, pallets and notice board, which fly apart into their own boards, and own slatted boxes for the market stalls.

  python tools/make_breaks.py                sheet, materials, models, check   -> F:/CS2Offload/coldfront_extras_20261229/breaks/{addon,breaks.json}
  python tools/make_breaks.py models [name ...] | sheet | check | look [picture ...]          a concrete wall of another height: models wall_c_<height>
Brick walls (BRICK) are made for one place each: their pictures lie as the generator lays the wall beside them (world position, 96 u a picture red, 192 u white), so courses and bricks run on through the joint.
wall_s_*, stump_s, heap_s (field stone) are no longer in the map: the code is kept (bake s; models wall_s_128), they are not written by a full run.
Wall frame: x along the wall -88..88, faces at y = +-9, z = 0 the ground, the foot 20 u in it. Cracks and holes are cut into the faces; on brick they step along the joints; on the stone walls they follow the joints of the neighbours' own stone picture
(ground_own.py, cf_m_rubble). The foot that stays is under 10 u high over the middle 156 u, so a tank and men pass. Pieces: at most 8 a wall, 3 to 5 a prop, one material each, collision group debris; a prop's fade after some seconds, a wall's stay for the round.
Placed by tools/gen/breaks.py. Not seen in CS2. AI-generated (Claude) for skink52."""
import json, math, os, re, sys
os.environ.setdefault('OMP_NUM_THREADS', '2'); os.environ.setdefault('OPENBLAS_NUM_THREADS', '2'); sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); REPO = os.path.dirname(os.path.dirname(ROOT)); sys.path[:0] = [HERE, REPO + '/create', REPO + '/tools']
import numpy as np, shapely, cv2
from shapely.geometry import Polygon, LineString, MultiPoint, box as rect
from shapely.geometry.polygon import orient
from shapely.ops import unary_union
from scipy import ndimage as nd
from PIL import Image, ImageDraw
import make_props as MP
BASE = os.environ.get('COLDFRONT_EXTRAS', 'F:/CS2Offload/coldfront_extras_20261229'); OUT = BASE + '/breaks'; ADD = OUT + '/addon'; REL = 'models/coldfront/breaks'; S = 1024; HW = 88.0; noise, step, mix, rgb, rot, unit = MP.noise, MP.step, MP.mix, MP.rgb, MP.rot, MP.unit
GR = MP.GROUND + 'materials/coldfront/ground/'; GM = 'materials/coldfront/ground/cf_m_%s.vmat'; TILE = dict(rubble=192.0, sill=160.0, plinth=192.0, dust=72.0, dustb=72.0, r_brown=150.0, brick_r=111.8, brick_w=203.6)
# walls of brick: place and turn in the map (data/layout_blockout.json "breach", tools/gen/breaks.py), kind, coping as town_walls.py draws it for the pieces on both sides, the gap in the coping, the hole (from the top down)
BRICK = {'b_150': dict(at=(-1470.0, 642.0, 0.0), yaw=59.639, h=150, cope='sill', gap=(12, 60), hole=(-25, -50)), 'b_128': dict(at=(-847.0, 1239.0, 0.0), yaw=31.298, h=128, cope='r_brown', gap=(-62, -16), hole=(20, -47)),
         'w_110': dict(at=(590.0, -1358.0, 0.0), yaw=-160.532, h=110, cope='sill', gap=(16, 62), hole=(-20, -47))}
LAY = {'b': dict(mat='brick_r', color='cf_brick_70493a_color', pic='cf_brick', rep=96.0, size=(9.0, 4.2, 2.7), step=2, dust='dustb', pale='c08a70', inner='1f1512', halo='6a5348'),
       'w': dict(mat='brick_w', color='cf_brickw_b9b4aa_color', pic='cf_brickw', rep=192.0, size=(10.5, 6.0, 5.0), step=1, dust='dust', pale='d6cfbd', inner='332d25', halo='8a7a66')}
MAT = dict(br=REL + '/cf_br_sheet.vmat', face_c=REL + '/cf_br_face_c.vmat', face_s=REL + '/cf_br_face_s.vmat', dust=REL + '/cf_br_dust.vmat', dustb=REL + '/cf_br_dustb.vmat', bk=REL + '/cf_br_brick.vmat', **{'face_' + k: REL + '/cf_br_face_%s.vmat' % k for k in BRICK}, **{s: GM % s for s in ('rubble', 'sill', 'plinth', 'brick_r', 'brick_w', 'r_brown')}, **{s: 'models/coldfront/out/cf_out_%s.vmat' % s for s in ('hard', 'wood', 'soft', 'snow')}, lit='models/coldfront/litter/cf_lit_sheet.vmat', yard='models/coldfront/yard/cf_yard.vmat', feet='models/coldfront/feet/cf_feet.vmat')
FLYING = ('br', 'bk', 'wood', 'hard', 'soft', 'snow', 'lit', 'yard', 'feet'); FLY = {s: REL + '/cf_br_fly_%s.vmat' % s for s in FLYING}          # the same materials without a shadow, for the pieces
STAGED = [ADD, MP.ADD, MP.GROUND.rstrip('/'), *('%s/%s/addon' % (BASE, k) for k in ('litter', 'yard', 'feet')), os.environ.get('COLDFRONT_WINTER', 'F:/CS2Offload/coldfront_partb_20261228/winter/addon')]          # folders that are staged together
# the own sheet, pixels of 1024
OWN = {'pl0': (0, 0, 1024, 240), 'pl1': (0, 240, 1024, 240), 'pl2': (0, 480, 1024, 240), 'agg': (0, 720, 512, 152), 'core': (512, 720, 512, 152), 'stn': (0, 872, 192, 152), 'stf': (192, 872, 192, 152), 'dark': (384, 872, 64, 152), 'bar': (704, 872, 64, 152), 'spud': (768, 872, 128, 152), 'kale': (896, 872, 128, 152)}

# the sheet of broken brick, red above, white below: a bit of the wall's face, the inner leaf seen in a hole, broken edge, faces of a loose brick
OWN2 = {'%s_%s' % (n, k): (x, y + 512 * i, w, h) for i, k in enumerate('bw') for n, x, y, w, h in (('bf', 0, 0, 640, 256), ('bi', 0, 256, 640, 160), ('be', 640, 0, 384, 256), ('bl', 640, 256, 256, 160))}


def charts():
    if MP.Mesh.CH is None or 'pl0' not in MP.Mesh.CH: MP.Mesh.CH = {**json.load(open(MP.OUT + '/charts.json')), **{k: ['br', *(2 * v for v in q)] for k, q in OWN.items()}, **{k: ['bk', *(2 * v for v in q)] for k, q in OWN2.items()}, **{k: [k, 0, 0, MP.N, MP.N] for k in ('dust', 'dustb')}}          # kept as if the sheet had 2048 pixels, like the others


# ================================================================ picture
def dots(h, w, seed, n, r0, r1, cols, base, shade=.35, gap=.34):
    """pebbles or splinters of stone in a mortar; repeats along the width. -> colour, height"""
    r = np.random.default_rng(seed); C = np.broadcast_to(rgb(base), (h, w, 3)).astype('f4').copy(); C *= (.86 + .28 * noise(h, w, 20, seed, 4, .6))[..., None]; H = noise(h, w, 14, seed + 1, 3) * .35
    for k in range(n):
        cx, cy, a, t = r.uniform(0, w), r.uniform(0, h), r0 + (r1 - r0) * r.random() ** 2, r.uniform(0, 3.14); e = r.uniform(.55, 1); X = np.arange(int(cx - a * 1.4 - 3), int(cx + a * 1.4 + 4)); ys = np.arange(max(0, int(cy - a * 1.4 - 3)), min(h, int(cy + a * 1.4 + 4))); xs = X % w
        if not len(ys) or len(X) > w: continue
        dx, dy = np.meshgrid(X - cx, ys - cy); u, v = (dx * math.cos(t) + dy * math.sin(t)) / a, (dy * math.cos(t) - dx * math.sin(t)) / (a * e); q = np.max([(u * math.cos(j) + v * math.sin(j)) / r.uniform(.74, 1.0) for j in np.arange(6) * 1.047 + r.uniform(-.4, .4, 6)], 0) * .7 + .3 * np.hypot(u, v); m = step(1.0, .88, q); dark = step(1.35, 1.0, q) * gap
        ix = np.ix_(ys, xs); c = rgb(cols[r.integers(len(cols))]) * r.uniform(.82, 1.12); C[ix] = mix(C[ix] * (1 - dark)[..., None], c * (1 + shade * (.5 - np.clip(q, 0, 1)) * .8 - .10 * np.clip(v, -1, 1))[..., None], m); H[ix] = np.maximum(H[ix] * (1 - dark), m * (1.1 - .7 * np.clip(q, 0, 1) ** 2))
    g = noise(h, w, 2.2, seed + 4, 2) - .5; return C * (.86 + .28 * noise(h, w, 6, seed + 3, 3) + .22 * g)[..., None], np.clip(H + .18 * g, 0, None)


def plank(h, w, seed, rust=0):
    """face of a cast slab 128 x 30 u: water marks, pores, a dark rim at the joints; rust = streaks running down from its upper edge round the middle"""
    r = np.random.default_rng(seed); v = np.linspace(0, 1, h)[:, None]; big, mid = noise(h, w, 170, seed, 4, .55), noise(h, w, 38, seed + 1, 4, .6)

    def lines(s, k): q = nd.gaussian_filter1d(np.random.default_rng(s).random((1, w)).astype('f4'), k, 1, mode='wrap'); return (q - q.min()) / np.ptp(q)
    drip = lines(seed + 2, 2.2) * (.5 + .5 * noise(h, w, 90, seed + 5, 3)); C = np.broadcast_to(rgb('b3afa4'), (h, w, 3)) * (.86 + .20 * big + .10 * mid)[..., None]; fade = np.exp(-v * 2.4)
    C = mix(C, rgb('716c61') * np.ones_like(C), np.clip(step(.42, .80, drip) * fade * .75 + step(.55, .9, big) * .10, 0, .8)); C = mix(C, rgb('c9c6bd') * np.ones_like(C), step(.62, .95, noise(h, w, 60, seed + 7, 4)) * .35); C = mix(C, rgb('6c6f57') * np.ones_like(C), step(.72, 1.0, v + mid * .35 - .12) * step(.45, .7, big) * .45)
    rim = np.minimum(v, 1 - v) * h + (mid - .5) * 9; e = step(5, 0, rim); C = C * (1 - .30 * e)[..., None]; H = mid * .5 + noise(h, w, 6, seed + 8, 2) * .30 - e * 1.2

    def spot(x, y, n, m, d): ix = np.ix_(np.clip(np.arange(y - n, y + n + 1), 0, h - 1), np.arange(x - n, x + n + 1) % w); C[ix] = C[ix] * (1 - d * m)[..., None]; H[ix] = H[ix] - m
    for _ in range(max(20, w * h // 9000)): yy, xx = np.mgrid[-4:5, -4:5]; a = r.uniform(.4, 1.9); spot(int(r.integers(w)), int(r.integers(5, h - 5)), 4, step(a + .7, a - .5, np.hypot(xx, yy)) * .7, .34)
    for x in range(int(r.integers(40, 160)), w, 256): yy, xx = np.mgrid[-9:10, -9:10]; spot(x, h // 2, 9, step(7, 5.5, np.hypot(xx, yy)), .30)          # plugs of the lifting eyes
    if rust: x = np.arange(w)[None]; near = step(190, 60, np.abs(x - w / 2)); s = lines(seed + 9, 6) * .6 + lines(seed + 10, 2.5) * .4; m = step(.30, .85, s) * near * np.clip(1 - v / (.25 + .85 * s), 0, 1) ** .8 * (.45 + .55 * mid); C = mix(C, mix(rgb('80502f') * np.ones_like(C), rgb('5c3a26') * np.ones_like(C), mid), np.clip(m * 1.1, 0, .72))
    return C, H


def vmat_text(s): return next(open(a + '/' + MAT[s], encoding='utf8').read() for a in STAGED if os.path.exists(a + '/' + MAT[s]))


def sheet():
    from modelio import write_vmat
    C, H, R, O = np.full((S, S, 3), .5, 'f4'), np.zeros((S, S), 'f4'), np.full((S, S), .88, 'f4'), np.ones((S, S), 'f4'); one = lambda c, h, w: rgb(c) * np.ones((h, w, 3), 'f4')

    def put(k, c, h, b=1.0, o=1.0): x, y, w, t = OWN[k]; C[y:y + t, x:x + w] = c; H[y:y + t, x:x + w] = h * b; O[y:y + t, x:x + w] = o
    for k in range(3): _, _, w, h = OWN['pl%d' % k]; put('pl%d' % k, *plank(h, w, 11 + 20 * k, k == 2), 1.5)
    c, h = dots(152, 512, 3, 620, 2.0, 11, ('98948b', '838079', 'a39a88', '8d7d6b', '74716c', 'b5afa2'), 'a8a499', .5, .16); put('agg', c, h, 3.2, np.clip(.55 + h * .6, 0, 1))
    c, h = dots(152, 512, 5, 420, 2.5, 21, ('9a917c', 'a89f89', '877f6e', '7c7463', 'b1a78f'), '948b76', .55, .20); put('core', c * .95, h, 4.5, np.clip(.45 + h * .7, 0, 1))
    a, b = noise(152, 192, 46, 31, 5, .6), noise(152, 192, 7, 32, 3, .6); c = one('a8a18f', 152, 192) * (.68 + .42 * a + .18 * b)[..., None]; c = mix(c, one('b49a6c', 152, 192), step(.6, .9, noise(152, 192, 60, 33)) * .35); c = mix(c, one('5d5a4e', 152, 192), step(.62, .85, noise(152, 192, 26, 34, 4)) * .5); put('stn', c, a * 1.2 + b * .8, 2.4)
    im = [Image.open(GR + 'cf_rubble_%s.png' % k).convert(m) for k, m in (('a8a294_color', 'RGB'), ('height', 'L'))]; n = im[0].size[0]; w = round(n * 34 / 192); c, h = (np.asarray(i.resize((n, n), Image.LANCZOS).crop((n // 5, n // 4, n // 5 + w, n // 4 + round(w * 152 / 192))).resize((192, 152), Image.LANCZOS), 'f4') / 255 for i in im); put('stf', c, h * 5)          # a bit of the neighbours' own stonework
    v = np.linspace(0, 1, 152)[:, None]; g = np.clip(.34 * (1 - v) ** 1.4 + .085, 0, 1) * (.75 + .5 * noise(152, 64, 14, 41)); put('dark', g[..., None] * np.array((1.0, .89, .77)), g * 0)
    n = noise(152, 64, 18, 47, 4); rib = (np.mgrid[:152, :64][1] % 6 < 2) * .5; put('bar', mix(one('6a3a20', 152, 64), one('3d241a', 152, 64), n) * (.85 + .3 * rib)[..., None], rib + n * .4)
    c, h = dots(152, 128, 9, 18, .8, 2.0, ('75603f', '5d4a33'), '9c8763', .1); c = mix(c, one('6f5b42', 152, 128), step(.4, .8, noise(152, 128, 34, 44, 4)) * .55); put('spud', c, noise(152, 128, 30, 45) + h * .2, 1.0)
    Y, X = np.mgrid[:152, :128]; u = np.abs(((X / 128 * 4) % 1) - .5) * 2; n = noise(152, 128, 30, 46, 4); w1, w2 = noise(152, 128, 60, 48, 3) - .5, noise(152, 128, 50, 49, 3) - .5; u = np.abs(((X / 128 * 2 + w1 * .5) % 1) - .5) * 2; vein = np.maximum(step(.10, .01, u), step(.09, .01, np.abs(((Y / 152 * 3.5 + u * .9 + w2 * .7) % 1) - .5)) * .7); c = mix(mix(one('71895a', 152, 128), one('a9b98a', 152, 128), n), one('dfe6c4', 152, 128), vein * .42); put('kale', c, n + vein * .8, 1.6)
    nm = unit(np.stack([-np.gradient(H, axis=1), np.gradient(H, axis=0), np.ones_like(H)], -1)) * .5 + .5; R -= np.clip(H, 0, 3) * .03; d = ADD + '/' + REL + '/tex'; os.makedirs(d, exist_ok=True)
    for k, v in dict(color=C, normal=nm, rough=R, ao=O).items(): Image.fromarray((np.clip(v, 0, 1) * 255 + .5).astype('u1')).save('%s/cf_br_sheet_%s.png' % (d, k))
    h = w = 512; c, k = dots(640, w, 7, 1700, 1.0, 9, ('a5a095', '86827a', 'b9b4a8', '706c65', '97907f'), 'a19c91', .25); f = np.clip(np.linspace(1, 0, 128), 0, 1)[:, None]; big, hh = c[128:].copy(), k[128:].copy(); big[-128:] = mix(big[-128:], c[:128], 1 - f); hh[-128:] = hh[-128:] * f + k[:128] * (1 - f)          # broken small, dust and snow between; repeats both ways
    n = noise(h, w, 120, 43, 5, .6); m = step(.40, .66, n); big = mix(big, one('d3d8dc', h, w), (m * .8)); nm = unit(np.stack([-np.gradient(hh * (1 - m * .7) * 2.4, axis=1), np.gradient(hh * (1 - m * .7) * 2.4, axis=0), np.ones((h, w))], -1)) * .5 + .5
    for q, v in dict(color=big, normal=nm, rough=np.full((h, w), .92), ao=np.clip(.72 + hh * .35 + m * .3, 0, 1)).items(): Image.fromarray((np.clip(v, 0, 1) * 255 + .5).astype('u1')).save('%s/cf_br_dust_%s.png' % (d, q))
    write_vmat(ADD, MAT['dust'], {k: REL + '/tex/cf_br_dust_%s.png' % k for k in ('color', 'normal', 'rough', 'ao')}, 'mg_coldfront: small rubble, dust and snow (tools/make_breaks.py, AI-generated)', extra=['SystemAttributes', '{', '\tPhysicsSurfaceProperties "concrete"', '}'])
    write_vmat(ADD, MAT['br'], {k: REL + '/tex/cf_br_sheet_%s.png' % k for k in ('color', 'normal', 'rough', 'ao')}, 'mg_coldfront: cast slabs, broken concrete and stone (tools/make_breaks.py, AI-generated)', extra=['SystemAttributes', '{', '\tPhysicsSurfaceProperties "concrete"', '}'])
    brick_sheet()
    for s in FLYING:                                                         # copies for the pieces: the same pictures, no shadow
        t, n = re.subn(r'(\n[ \t]*"?shader"?[ \t]+"[^"]+"[^\n]*\n)', lambda m: m.group(1) + '\tF_DO_NOT_CAST_SHADOWS 1\n', vmat_text(s), count=1); assert n == 1, s; open(ADD + '/' + FLY[s], 'w', encoding='utf8', newline='\n').write(t)



def rubblework(h, w, seed, L, T, cols, base):
    """a break through brickwork: rows of broken brick ends of about L x T pixels, uneven depth, crumbled joints; repeats along the width"""
    r = np.random.default_rng(seed); X, Y = np.meshgrid(np.arange(w, dtype='f4'), np.arange(h, dtype='f4')); X = X + (noise(h, w, 13, seed, 4) - .5) * L * .22 + (noise(h, w, 4, seed + 1, 3) - .5) * 5; Y = Y + (noise(h, w, 15, seed + 2, 4) - .5) * T * .55 + (noise(h, w, 4, seed + 3, 3) - .5) * 5
    C = rgb(base) * (.62 + .5 * noise(h, w, 9, seed + 4, 4))[..., None]; H = noise(h, w, 8, seed + 5, 3) * .35; n = round(h / T); T = h / n
    for i in range(-1, n + 1):
        m = max(2, round(w / L)); x = np.sort((np.arange(m) + r.uniform(-.24, .24, m) + (i % 2) * .5) * w / m) % w; x = np.sort(x)
        for a, b in zip(x, np.append(x[1:], x[0] + w)):
            if r.random() < .09: continue                                    # fallen out
            q = np.minimum(np.minimum((X - a) % w, (b - a) - (X - a) % w), np.minimum(Y - i * T, (i + 1) * T - Y)); d = r.uniform(.45, 1.15); k = step(1.2, 3.4, q); tilt = r.uniform(-.3, .3) * (Y / T - i - .5) + r.uniform(-.2, .2) * (((X - a) % w) / (b - a) - .5); c = rgb(cols[r.integers(len(cols))]) * r.uniform(.8, 1.1)
            C = mix(C, c * (.80 + .22 * d + tilt)[..., None] if isinstance(tilt, np.ndarray) else c, k); H = np.where(k > 0, H * (1 - k) + k * (d + tilt + .12 * np.clip(q / 6, 0, 1)), H); C *= (1 - .35 * step(-3.0, 0.5, q) * step(2.6, .8, q))[..., None]
    g = noise(h, w, 3, seed + 6, 3); return np.clip(C * (.80 + .4 * g)[..., None], 0, 1).astype('f4'), np.clip(H + .22 * g, 0, None).astype('f4')


def brick_sheet():
    from modelio import write_vmat
    C, H, O = np.full((S, S, 3), .4, 'f4'), np.zeros((S, S), 'f4'), np.ones((S, S), 'f4'); one = lambda c, h, w: rgb(c) * np.ones((h, w, 3), 'f4')

    def put(k, c, h, b=1.0, o=1.0): x, y, w, t = OWN2[k]; C[y:y + t, x:x + w] = c; H[y:y + t, x:x + w] = h * b; O[y:y + t, x:x + w] = o
    for i, (k, L) in enumerate(LAY.items()):
        n = round(L['rep'] * 8); c, h, o = (np.asarray(Image.open(GR + '%s.png' % q).convert(m).resize((n, n), Image.LANCZOS), 'f4') / 255 for q, m in ((L['color'], 'RGB'), (L['pic'] + '_height', 'L'), (L['pic'] + '_ao', 'L')))
        cut = lambda a, x, y, w, t: a[np.ix_(np.arange(y, y + t) % n, np.arange(x, x + w) % n)]; put('bf_' + k, cut(c, 40, 24, 640, 256), cut(h, 40, 24, 640, 256), 3.4, cut(o, 40, 24, 640, 256))
        a, b = cut(c, 90, 24 * 14 if k == 'b' else 700, 640, 160), cut(h, 90, 24 * 14 if k == 'b' else 700, 640, 160); m = step((.52, .46)[i], .74, noise(160, 640, 42, 60 + i, 5, .6)); g = noise(160, 640, 5, 62 + i, 3)          # never meant to be seen: mortar squeezed out of the joints, dust
        mort = one(('9c8a78', 'aaa596')[i], 160, 640); top = np.clip(np.linspace(1.0, 0, 160) * 2.2 - 1.0, 0, 1)[:, None]; c_ = mix(a * .74, mort * .80, m * .55) * (.76 + .42 * g)[..., None] * (1 - .30 * top)[..., None]; put('bi_' + k, c_, b * (1 - .5 * m) + g * .5 + m * .5, 4.6, np.clip(.5 + .5 * b, 0, 1))
        cols, base = ((('8d5140', '7a4534', '9d6049', '64392c', 'a86c53', '4f2f27'), 'a58d7a'), (('aaa392', '9c9585', 'bbb5a6', '8d8778', 'b0a896', '7f7a6d'), 'b5b0a5'))[i]; c_, h_ = rubblework(256, 384, 64 + i, (74, 104)[i], (42, 64)[i], cols, base); put('be_' + k, c_, h_, 5.0, np.clip(.45 + h_ * .7, 0, 1))
        a, b, e = noise(160, 256, 34, 70 + i, 5, .6), noise(160, 256, 4, 72 + i, 3, .6), noise(160, 256, 13, 76 + i, 4); c_ = mix(one(('7e4c3b', 'a69f8f')[i], 160, 256), one(('5e392d', '8a8475')[i], 160, 256), step(.3, .8, a)) * (.70 + .34 * b + .28 * e)[..., None]; q = step(.60, .78, noise(160, 256, 40, 74 + i, 5, .6)); c_ = mix(c_, one(('9d8472', 'c2beb2')[i], 160, 256) * (.75 + .35 * b)[..., None], q * .55); put('bl_' + k, c_, e * .8 + b * .9 + q * .25, 2.2)
    nm = unit(np.stack([-np.gradient(H, axis=1), np.gradient(H, axis=0), np.ones_like(H)], -1)) * .5 + .5; d = ADD + '/' + REL + '/tex'
    for k, v in dict(color=C, normal=nm, rough=.90 - np.clip(H, 0, 3) * .03, ao=O).items(): Image.fromarray((np.clip(v, 0, 1) * 255 + .5).astype('u1')).save('%s/cf_br_brick_%s.png' % (d, k))
    write_vmat(ADD, MAT['bk'], {k: REL + '/tex/cf_br_brick_%s.png' % k for k in ('color', 'normal', 'rough', 'ao')}, 'mg_coldfront: broken brick (tools/make_breaks.py, AI-generated)', extra=['SystemAttributes', '{', '\tPhysicsSurfaceProperties "brick"', '}'])
    a = np.asarray(Image.open(d + '/cf_br_dust_color.png').convert('RGB'), 'f4') / 255; red = np.maximum(step(.12, .03, a[..., 2] - a[..., 0] + .05) * step(.80, .66, a.mean(-1)) * (.55 + .45 * step(.3, .6, noise(512, 512, 24, 77, 4))), .10 + .42 * step(.35, .7, noise(512, 512, 40, 78, 5, .6))); Image.fromarray((np.clip(mix(a, a * np.array((1.02, .66, .53), 'f4'), red), 0, 1) * 255 + .5).astype('u1')).save(d + '/cf_br_dustb_color.png')
    write_vmat(ADD, MAT['dustb'], {k: REL + '/tex/cf_br_dust%s_%s.png' % ('b' if k == 'color' else '', k) for k in ('color', 'normal', 'rough', 'ao')}, 'mg_coldfront: small brick rubble, dust and snow (tools/make_breaks.py, AI-generated)', extra=['SystemAttributes', '{', '\tPhysicsSurfaceProperties "brick"', '}'])


# ================================================================ parts
def polys(g): return [p for p in getattr(g, 'geoms', [g]) if p.geom_type == 'Polygon' and p.area > .04]


QUAD = [[0, 1, 2], [0, 2, 3]]


class Mesh(MP.Mesh):
    def fit(self, ch, x0, x1, z0, z1, k=16.0, s=-1, u=None, v=None):
        """((x, z) -> place in chart ch, material) for a plane patch of that size; outside pictures go by the unit. s = +1: seen from +y, so the picture is not mirrored"""
        if ch in TILE or ch == 'snow': t = TILE.get(ch, 256.0); o = (self.r.random(), self.r.random()) if u is None else (u, v); return (lambda x, z: np.stack([-s * np.asarray(x) / t + o[0], o[1] - np.asarray(z) / t], -1)), ch
        if ch == 'face_c': a, b = self.r.random() * (1 - (x1 - x0) / 176), (self.r.integers(2) + self.r.uniform(.04, .9 - (z1 - z0) / DEEP)) / 2; return (lambda x, z: np.stack([a + (np.asarray(x) - x0 if s < 0 else x1 - np.asarray(x)) / 176, b + (z1 - np.asarray(z)) / DEEP / 2], -1)), ch
        q, x, y, W, H = self.CH[ch]; k = min(k, .96 * H / max(z1 - z0, .1), (9e9 if W == MP.N else .96 * W / max(x1 - x0, .1))); du, dv = (x1 - x0) * k / W, (z1 - z0) * k / H; u0 = u if u is not None else self.r.random() * (1 if W == MP.N else 1 - du); v0 = (.02 + self.r.random() * (.96 - dv)) if v is None else v
        return (lambda a, b: self.uv(ch, u0 + (np.asarray(a) - x0 if s < 0 else x1 - np.asarray(a)) * k / W, v0 + (z1 - np.asarray(b)) * k / H)), q

    def spot(self, ch, v): return (lambda a, b: self.uv(ch, np.full(np.shape(a), .5), np.full(np.shape(a), v))), self.CH[ch][0]

    def quad(self, Q, U, slot, n):
        """four corners, turned so that they look along n"""
        Q, U = np.asarray(Q, float), np.asarray(U, float); m = np.cross(Q[1] - Q[0], Q[2] - Q[0]); m = m if np.linalg.norm(m) > 1e-6 else np.cross(Q[2] - Q[0], Q[3] - Q[0]); Q, U = (Q, U) if m @ np.asarray(n, float) > 0 else (Q[::-1], U[::-1]); self.add(Q[QUAD], U[QUAD], slot)

    def fill(self, g, y, s, uv, R=None, c=(0, 0, 0)):
        """polygon in (x, z) at depth y, looking to s * y"""
        for p in polys(g):
            A = shapely.get_coordinates(shapely.constrained_delaunay_triangles(p)).reshape(-1, 4, 2)[:, :3]; e, f = A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]; a = e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]; ok = np.abs(a) > 1e-3; A, a = A[ok].copy(), a[ok]; f = (a > 0) == (s > 0); A[f] = A[f][:, ::-1]
            if not len(A): continue
            P = np.stack([A[..., 0], np.full(A.shape[:2], float(y)), A[..., 1]], -1); n = np.array((0, s, 0.0)); U = uv[0](A[..., 0], A[..., 1])
            if R is not None: P, n = P @ R.T + c, R @ n
            self.add(P, U, uv[1], np.broadcast_to(n, P.shape))

    def shaft(self, g, y0, y1, ch, v=(.03, .5), rim=None):
        """the walls of a groove with the outline g from the face y0 in to y1; none along rim, where the groove runs out of the wall"""
        q, _, _, W, H = self.CH[ch]
        for r in (r for p in map(orient, polys(g)) for r in (p.exterior, *p.interiors)):
            X = np.asarray(r.coords)
            for a, b in zip(X, X[1:]):
                l = math.dist(a, b); du = min(.9, l * 16 / W); u0 = self.r.random() * (1 - du)
                if rim is not None and max(rim.distance(shapely.Point(*p)) for p in (a, b, (a + b) / 2)) < .02: continue
                if l > 1e-3: self.quad([(a[0], y0, a[1]), (b[0], y0, b[1]), (b[0], y1, b[1]), (a[0], y1, a[1])], self.uv(ch, np.array((u0, u0 + du, u0 + du, u0)), np.array((v[0], v[0], v[1], v[1]))), q, (-(b - a)[1], 0, (b - a)[0]))

    def loft(self, X, sec, ch, c=(0, 0, 0), R=None, ang=60, caps=True):
        """sections [(y, z)] at the places X along x, their points from +y over the top to -y"""
        uv = self.fit(ch, 0, 1, 0, 1); G = np.array([[(x, y, z) for y, z in s] for x, s in zip(X, sec)], float); l = np.concatenate([np.zeros((len(X), 1)), np.cumsum(np.linalg.norm(np.diff(G, axis=1), axis=2), 1)], 1); U = uv[0](G[..., 0], l); R = np.eye(3) if R is None else R; H = G @ R.T + c
        a, b = H.shape[:2]; i = np.arange(a * b).reshape(a, b); q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4); t = np.concatenate([q[:, [0, 2, 1]], q[:, [0, 3, 2]]]); P, V = H.reshape(-1, 3)[t], U.reshape(-1, 2)[t]; ok = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) > 1e-3; self.add(P[ok], V[ok], uv[1], None, ang)
        if caps:
            for e in (0, -1):
                for k in range(1, b - 1): T = H[e][[0, k, k + 1]]; V = uv[0](G[e][:, 1], G[e][:, 2])[[0, k, k + 1]]; f = np.cross(T[1] - T[0], T[2] - T[0]) @ (R @ ((1.0 if e else -1.0), 0, 0)) > 0; self.add(T if f else T[::-1], V if f else V[::-1], uv[1])

    def lump(self, c, size, seed, ch='agg', sub=1, R=None, cuts=11, ang=38, rough=1.0, low=-99.0):
        """broken stone: a ball cut by planes, box projection into a chart. low: faces that lie wholly under that height are left out (they are in the ground)"""
        sub = max(0, sub - self.q); r = np.random.default_rng(seed); g = (1 + 5 ** .5) / 2; V = unit(np.array([(-1, g, 0), (1, g, 0), (-1, -g, 0), (1, -g, 0), (0, -1, g), (0, 1, g), (0, -1, -g), (0, 1, -g), (g, 0, -1), (g, 0, 1), (-g, 0, -1), (-g, 0, 1)])) @ rot(*r.uniform(0, 360, 3)).T
        F = np.array([(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]); P = V[F]
        for _ in range(sub): a, b, d = P[:, 0], P[:, 1], P[:, 2]; ab, bd, da = unit(a + b), unit(b + d), unit(d + a); P = np.concatenate([np.stack(q, 1) for q in ((a, ab, da), (ab, b, bd), (da, bd, d), (ab, bd, da))])
        D = P.reshape(-1, 3); rad = np.ones(len(D))
        for k in range(cuts): n = unit(r.normal(size=3)); d = r.uniform(.55, .9); q = D @ n; rad = np.minimum(rad, np.where(q > .05, d / np.maximum(q, .05), 9))
        W = np.random.default_rng(seed + 5); rad = rad * (1 + rough * sum(a * np.sin(D @ (W.normal(size=3) * f) + W.uniform(0, 6)) for a, f in ((.07, 2.2), (.04, 5)))); q = D * rad[:, None]; lo, hi = q.min(0), q.max(0); q = (q - (lo + hi) / 2) / (hi - lo) * np.array(size, float); P = q.reshape(-1, 3, 3); N_ = MP.smooth(P, ang); keep = P[..., 2].max(1) > low; P, N_ = P[keep], N_[keep]
        ax = np.abs(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])).argmax(1); ij = np.array([(1, 2), (0, 2), (0, 1)])[ax]; A = [np.take_along_axis(P, ij[:, None, i:i + 1], 2)[..., 0] for i in (0, 1)]; m = max(size) * .51; f, slot = self.fit(ch, -m, m, -m, m); R = np.eye(3) if R is None else R; self.add(P @ R.T + c, f(*A), slot, N_ @ R.T); return q @ R.T + c

    def slab(self, pts, t, face, edge, R=None, c=(0, 0, 0), mid=1.0, u=None):
        """broken piece of a slab: outline [(x, z)], thickness t along y; faces from one chart, the broken rim from another, with a rough line round its middle"""
        g = orient(Polygon(pts).buffer(0)); g = g if self.q == 0 else orient(g.simplify((0, 1.8, 3.5)[self.q])); R = np.eye(3) if R is None else R; x0, z0, x1, z1 = g.bounds; X = np.asarray(g.exterior.coords)[:-1]; n = len(X)
        for s in (-1, 1): self.fill(g, s * t / 2, s, self.fit(face, x0, x1, z0, z1, s=s, u=u), R, c)
        e = np.array([X[(i + 1) % n] - X[i - 1] for i in range(n)]); o = unit(np.stack([e[:, 1], -e[:, 0]], -1)); G = [np.stack([X[:, 0], np.full(n, y), X[:, 1]], -1) for y in (-t / 2, t / 2)]
        if not self.q and mid: k = self.r.uniform(-.4, 1, n)[:, None] * mid * 1.6; Y = X + o * k; G.insert(1, np.stack([Y[:, 0], self.r.uniform(-.22, .22, n) * t, Y[:, 1]], -1))
        G = np.array(G); G = np.concatenate([G, G[:, :1]], 1); l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.concatenate([X, X[:1]]), axis=0), axis=1))]); q, _, _, W, H = self.CH[edge]; k = min(16.0, .92 * H / t); U = np.stack(np.broadcast_arrays(MP.there_back(l, W / k * .9)[None], (.04 + np.linspace(0, 1, len(G)) * min(.9, t * k / H))[:, None]), -1); self.quads(G @ R.T + np.array(c, float), U, edge, 28, flip=False); return G.reshape(-1, 3) @ R.T + c

    def box(self, c, size, side='board0', end='plankend', R=None, bev=0.0, **k):
        """the eight small corners between worn edges, which the box of make_props leaves open"""
        super().box(c, size, side, end, R, bev, **k); h = np.array(size, float) / 2; b = min(bev, h.min() * .45) if self.q == 0 else 0.0; R = np.eye(3) if R is None else R
        for g in np.stack(np.meshgrid((-1, 1), (-1, 1), (-1, 1)), -1).reshape(-1, 3) if b else ():
            T = g * (h - b + np.eye(3) * b); T = T if g.prod() > 0 else T[::-1]; self.add((T @ R.T + np.array(c, float))[None], self.uv(side, np.array((.40, .41, .41)), np.array((.03, .03, .06)))[None], self.CH[side][0], np.broadcast_to(R @ unit(g.astype(float)), (1, 3, 3)))

    def brick(self, c, k, R=None, l=1.0, sink=1.0):
        """a loose brick of kind k, l = how much of its length is left"""
        z = np.array(LAY[k]['size']) * self.r.uniform(.94, 1.04, 3) * (l, 1, 1); e, v = int(self.r.integers(1 << 30)), self.r.random(); self.box(c, z, 'bl_' + k, 'bl_' + k, R, .32 if sink else 0, ppu=13) if k == 'b' or v < .34 else self.lump(c, z, e, 'bl_' + k, 0, R)

    def rod(self, pts, r=.55, n=5):
        """a bent reinforcing bar"""
        P = np.array([np.array(p, float) for p in pts]); d = unit(np.diff(P, axis=0)); t = np.linspace(0, 2 * math.pi, n + 1); a = np.cross(d[0], (0, 0, 1.0) if abs(d[0][2]) < .9 else (1.0, 0, 0)); G = []
        for k, p in enumerate(P):                                            # rings stand halfway between the two directions at a bend, so it is closed
            m = unit(d[max(k - 1, 0)] + d[min(k, len(d) - 1)]); a = unit(a - m * (a @ m)); b = np.cross(a, m); G.append(p + r * (np.cos(t)[:, None] * a + np.sin(t)[:, None] * b))
        G = np.array(G); l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); q, _, _, W, H = self.CH['bar']; self.quads(G, np.stack(np.broadcast_arrays((.02 + .96 * l / max(l[-1], 1))[:, None], np.linspace(.05, .95, n + 1)[None]), -1), 'bar', 75)
        for e, o in ((0, -d[0]), (-1, d[-1])):
            for k in range(1, n - 1): T = G[e][[0, k, k + 1]]; T = T if np.cross(T[1] - T[0], T[2] - T[0]) @ o > 0 else T[::-1]; self.add(T[None], self.uv('bar', np.array((.4, .5, .6)), np.array((.3, .6, .3)))[None], q, np.broadcast_to(o, (1, 3, 3)))

    def snowline(self, X, sec, seed=0):
        """snow lying along the wall: section [(y, z)] over each place of X, running out at both ends"""
        r = np.random.default_rng(int(abs(seed))); X = np.asarray(X, float); q = np.array(sec, float); m = q[:, 1].min(); K = 1 + .5 * (r.random(len(X)) - .5); J = r.random(len(X)); i = np.arange(len(X)) if self.q == 0 else np.array(sorted({0, len(X) - 1, *range(0, len(X), 2 * self.q)})); q = q if self.q < 2 else q[[0, len(q) // 2, -2 if (q[0] == q[-1]).all() else -1]]; T = []
        for k in i: e = .15 if k in (0, len(X) - 1) else 1.0; T.append([(y * (1 - .05 * J[k]), m + (z - m) * e * (K[k] if 0 < j < len(q) - 1 else 1)) for j, (y, z) in enumerate(q)])
        self.loft(X[i], T, 'snow', ang=80)


# ================================================================ damage: drawn once per kind of wall, measured from the top edge down, so it serves every height
KX, DEEP = 2048 / (2 * HW), 138.0          # one face = 2048 x 1024 px of its picture: 176 x 138 u


class Joints:
    """ways along the joints between the stones of the neighbours' picture as it lies on one face of a wall, z from the top down"""
    pic = None

    def __init__(self, s, o, g=.8):
        if Joints.pic is None: p = np.asarray(Image.open(GR + 'cf_rubble_height.png').convert('L').resize((512, 512), Image.LANCZOS), 'f4') / 255; Joints.pic = nd.gaussian_filter(p, 1.2, mode='wrap') - nd.gaussian_filter(p, 16, mode='wrap')
        self.g = g; self.x = np.arange(-HW, HW + .01, g); self.z = np.arange(-137, -.2, g); X, Z = np.meshgrid(self.x, self.z, indexing='ij'); u, v = (-s * X / 192 + o[0]) % 1 * 512 - .5, (o[1] - Z / 192) % 1 * 512 - .5; self.h = nd.map_coordinates(self.pic, [v, u], order=1, mode='grid-wrap'); c = .16 + 1 / (1 + np.exp(-(self.h + .02) * 34)); self.shape = c.shape
        from scipy.sparse import coo_matrix
        i = np.arange(c.size).reshape(c.shape); I, J, W = [], [], []
        for a, b in ((1, 0), (0, 1), (1, 1), (1, -1)): p = np.s_[:c.shape[0] - a, max(0, -b):c.shape[1] - max(0, b)]; q = np.s_[a:, max(0, b):c.shape[1] + min(0, b)]; I.append(i[p].ravel()); J.append(i[q].ravel()); W.append(((c[p] + c[q]) / 2 * math.hypot(a, b)).ravel())
        self.G = coo_matrix((np.concatenate(W), (np.concatenate(I), np.concatenate(J))), (c.size,) * 2).tocsr()

    def way(self, *pts, closed=False):
        from scipy.sparse.csgraph import dijkstra
        at = lambda p: int(np.clip(round((p[0] + HW) / self.g), 0, self.shape[0] - 1)) * self.shape[1] + int(np.clip(round((p[1] - self.z[0]) / self.g), 0, self.shape[1] - 1)); out = []
        for a, b in zip(pts, pts[1:]):
            a, b = at(a), at(b); pre = dijkstra(self.G, directed=False, indices=a, return_predecessors=True)[1]; w = [b]
            while w[-1] != a: w.append(int(pre[w[-1]]))
            out += [(self.x[k // self.shape[1]], self.z[k % self.shape[1]]) for k in w[::-1]][1 if out else 0:]
        if closed: return out
        P = np.array(out); i, keep = 0, []                                   # no spurs: where the way comes back to itself the loop is left out
        while i < len(P): keep.append(i); d = np.nonzero(np.hypot(*(P[i + 7:] - P[i]).T) < 3.2)[0]; i = i + 7 + d[-1] if len(d) else i + 1
        return P[keep]

    def ring(self, x, z, w, t, r, n):
        p = [(x + w * math.cos(k) * r.uniform(.85, 1.2), z + t * math.sin(k) * r.uniform(.85, 1.2)) for k in np.linspace(0, 6.283, n, endpoint=False)]; g = Polygon(np.asarray(LineString(self.way(*p, p[0], closed=True)).simplify(.8).coords)).buffer(-1.6, join_style=2).buffer(2.3, join_style=2).simplify(.5); return Polygon(max(polys(g), key=lambda q: q.area).exterior)

    def stones(self, free, n):
        """outlines of whole stones in the picture that lie in the polygon free, the clearest first"""
        L, k = nd.label(nd.gaussian_filter(self.h, .6) > .015); out = []
        for i, sl in enumerate(nd.find_objects(L), 1):
            a = np.pad((L[sl] == i).astype('u1'), 1); ar = a.sum() * self.g ** 2
            if not 34 < ar < 330: continue
            c = max(cv2.findContours(a, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0], key=len); c = cv2.approxPolyDP(c, 1.3, True)[:, 0]
            if len(c) < 4: continue
            p = Polygon([(self.x[0] + (sl[0].start + b - 1) * self.g, self.z[0] + (sl[1].start + a_ - 1) * self.g) for a_, b in c]).buffer(.5, join_style=2)
            if p.geom_type == 'Polygon' and p.is_valid and p.area / p.convex_hull.area > .80 and free.contains(p): out.append((ar * (p.area / p.convex_hull.area) ** 2, p))
        return [p for _, p in sorted(out, key=lambda q: -q[0])[:n]]



class Courses:
    """the bricks of one wall as the map's own planar projection lays them: x -> picture, joints between the courses (from the top of the wall down), joints within a course"""
    def __init__(self, W, k):
        L = LAY[k]; a = math.radians(W['yaw']); t = self.rep = L['rep']; c, s = math.cos(a), math.sin(a); self.ku, self.cu = (s / t, W['at'][1] / t) if abs(s) > abs(c) else (c / t, W['at'][0] / t); self.top = W['at'][2] + W['h']; self.k = k; self.r = np.random.default_rng(W['h'])
        p = np.asarray(Image.open(GR + L['pic'] + '_height.png').convert('L').resize((1024, 1024)), 'f4') / 255; self.p = nd.gaussian_filter(p, 2, mode='wrap')
        if k == 'b': J = np.arange(32) / 32
        else: q = nd.gaussian_filter1d(p.mean(1), 11, mode='wrap'); J = np.array([i for i in range(1024) if q[i] == q[np.arange(i - 26, i + 27) % 1024].max()]) / 1024          # the white wall's joints are the light lines
        lo = int((self.top - W['h'] - 24) // t) - 1; hi = int(self.top // t) + 2; self.z = np.array(sorted({round(float(t * (n - j) - self.top), 4) for n in range(lo, hi + 1) for j in J}, reverse=True)); self.z = self.z[(self.z < 3 * t) & (self.z > -W['h'] - 22)]; self.mem = {}

    def uv(self, h=0.0): return lambda x, z: np.stack([np.asarray(x) * self.ku + self.cu, -(np.asarray(z) + self.top - h) / self.rep], -1)          # z over the ground when h = the wall's height, else from the top

    def heads(self, i):
        """x of the upright joints in the course between self.z[i + 1] and self.z[i]"""
        if i not in self.mem:
            if self.k == 'b':
                m = (self.z[i] + self.z[i + 1]) / 2 + self.top; y = int(round(-m / self.rep * 1024)); q = self.p[np.arange(y - 9, y + 10) % 1024].mean(0); q = nd.gaussian_filter1d(q, 1.5, mode='wrap') - nd.gaussian_filter1d(q, 26, mode='wrap'); U = [j for j in range(1024) if q[j] == q[np.arange(j - 17, j + 18) % 1024].min() and q[j] < -.035]
                n = np.arange(-9, 10); X = np.sort(((np.array(U)[:, None] / 1024 + n + np.floor(self.cu)).ravel() - self.cu) / self.ku); X = X[np.abs(X) < HW + 14]
                out = [X[0]]
                for x in X[1:]:
                    while x - out[-1] > 13.5: out.append(out[-1] + 9.0)
                    if x - out[-1] > 2.5: out.append(x)
                X = np.array(out)
            else: X = np.arange(-HW - 20 + (i % 2) * 9 + self.r.uniform(-3, 3), HW + 20, 18.0); X = X + self.r.uniform(-2.5, 2.5, len(X))
            self.mem[i] = X
        return self.mem[i]

    def at(self, z): return int(np.clip(np.searchsorted(-self.z, -z, 'right') - 1, 0, len(self.z) - 2))          # course that holds the height z

    def cells(self, g):
        """whole bricks whose middle lies in the polygon g"""
        x0, z0, x1, z1 = g.bounds; out = []
        for i in range(self.at(z1), self.at(z0) + 1): X = self.heads(i); z = (self.z[i] + self.z[i + 1]) / 2; out += [rect(a, self.z[i + 1], b, self.z[i]) for a, b in zip(X, X[1:]) if g.contains(shapely.Point((a + b) / 2, z))]
        return out

    def hole(self, r, g):
        P = max(polys(unary_union([c.buffer(.02) for c in self.cells(g)])), key=lambda p: p.area); X = np.asarray(Polygon(P.exterior).simplify(.3).exterior.coords)[:-1]; return Polygon(X + r.uniform(-.28, .28, X.shape)).buffer(0)

    def stair(self, r, *pts):
        """a crack that steps down (or up) along the joints: level along a course, upright at the joint next to where it wants to go"""
        out = []; hold = (1, 4) if self.k == 'b' else (1, 2)
        for a, b in zip(pts, pts[1:]):
            i, j = self.at(a[1]), self.at(b[1]); d = 1 if j >= i else -1; C = list(range(i, j + d, d)); n = len(C); k, tx = 0, a[0]
            for m, c in enumerate(C):
                if k <= 0 and m: k = int(r.integers(*hold)); f = min(1, (m + k * .5) / max(n - 1, 1)); tx = a[0] + (b[0] - a[0]) * f + r.uniform(-1, 1) * 2.0
                k -= 1; X = self.heads(c); x = X[np.abs(X - tx).argmin()]; x = x if abs(x - tx) < 3.4 else tx; x = a[0] if m == 0 and not out else x; up, dn = (self.z[c], self.z[c + 1])[::d]
                if out and abs(x - out[-1][0]) > 15:                          # a long level run goes through a brick or two
                    p, q = out[-1][0], x; h = self.z[np.clip(c + (0 if d > 0 else 1) + int(r.choice((-1, 1))), 0, len(self.z) - 1)]; u, v = sorted((p + (q - p) * r.uniform(.25, .4), p + (q - p) * r.uniform(.6, .8)), key=lambda e: abs(e - p)); out += [(u, up), (u, h), (v, h), (v, up)]
                out += [(x, up), (x, dn)]
            out.append((b[0], self.z[j + 1] if d > 0 else self.z[j]))
        P = np.array(out); return P[np.concatenate([[True], np.hypot(*np.diff(P, axis=0).T) > .3])]



def worn(r, P):
    """a stepped crack where plaster lies over the joints: the corners cut, the way uneven"""
    for f in (.30, .25): P = np.concatenate([P[:1], np.stack([P[:-1] * (1 - f) + P[1:] * f, P[:-1] * f + P[1:] * (1 - f)], 1).reshape(-1, 2), P[-1:]])
    l = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))]); t = np.linspace(0, l[-1], max(3, int(l[-1] / 2.6))); P = np.stack([np.interp(t, l, P[:, i]) for i in (0, 1)], -1); Q = nd.gaussian_filter1d(P, 6.0, axis=0, mode='nearest'); k = np.clip(np.minimum(np.arange(len(P)), np.arange(len(P))[::-1]) / 8, 0, 1)[:, None]; L_ = P[0] + (P[-1] - P[0]) * np.linspace(0, 1, len(P))[:, None]; Q = P * (.22 + .2 * (1 - k)) + Q * (.43 * k) + L_ * (1 - .22 - .2 * (1 - k) - .43 * k); Q[1:-1] += r.normal(0, .85, (len(Q) - 2, 2)); return Q


def jag(r, *pts, every=8.0, amp=.40):
    """a broken line through the points"""
    out = [np.array(pts[0], float)]
    for a, b in zip(pts, pts[1:]): a, b = np.array(a, float), np.array(b, float); n = max(2, round(math.dist(a, b) / every)); d = (b - a) / n; o = np.array((-d[1], d[0])); out += [a + d * (k + r.uniform(-.28, .28)) + o * r.uniform(-1, 1) * amp for k in range(1, n)] + [b]
    return np.array(out)


def along(Q): d = np.gradient(Q, axis=0); d = d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6); return np.stack([-d[:, 1], d[:, 0]], -1)


def ragged(r, P, w0, w1, end=0.0, fine=1.5, amp=.55):
    """many short kinks and an uneven width along a line: w0 at its root to w1 at its tip (end: wider again there). -> points, widths"""
    P = np.asarray(LineString(P).simplify(.45).coords); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); n = max(3, int(s[-1] / fine)); t = np.sort(np.clip((np.arange(n) + r.uniform(-.35, .35, n)) / (n - 1), 0, 1)) * s[-1]; t[0], t[-1] = 0, s[-1]; Q = np.stack([np.interp(t, s, P[:, i]) for i in (0, 1)], -1); Q = Q + along(Q) * r.uniform(-amp, amp, n)[:, None]; l = t / s[-1]
    j = np.arange(0, n + 5, 5); k = np.interp(np.arange(n), j, r.uniform(.45, 1.45, len(j))); return Q, np.maximum((w1 + (w0 - w1) * (1 - l) ** 1.5 + end * l ** 4) * k * r.uniform(.78, 1.22, n), w1 * .6)


def band(Q, w):
    """polygon of a line with a width at every point"""
    n = along(Q) * np.asarray(w)[:, None] / 2; q = [MultiPoint([Q[i] + n[i], Q[i] - n[i], Q[i + 1] + n[i + 1], Q[i + 1] - n[i + 1]]).convex_hull for i in range(len(Q) - 1)]; return unary_union([p for p in q if p.geom_type == 'Polygon'])


def blotch(r, x, z, a, b, n=26, rough=.11):
    """irregular outline of a place where the cover has fallen off"""
    t = np.sort((np.arange(n) + r.uniform(-.38, .38, n)) / n * 6.2832); f = r.uniform(0, 6.28, 4); k = 1 + .20 * np.sin(2 * t + f[0]) + .15 * np.sin(3 * t + f[1]) + .10 * np.sin(5 * t + f[2]) + r.uniform(-rough, rough, n); return Polygon(np.stack([x + a * k * np.cos(t), z + b * k * np.sin(t)], -1)).buffer(0)


def rough(st, r, every=4.5, amp=.9):
    """the broken top edge: more corners between the given ones"""
    out = [st[0]]
    for (x0, z0), (x1, z1) in zip(st, st[1:]): k = np.sort(r.uniform(.12, .88, max(1, round(math.hypot(x1 - x0, z1 - z0) / every)) - 1)); out += [(x0 + (x1 - x0) * q, z0 + (z1 - z0) * q + r.uniform(-amp, amp)) for q in k] + [(x1, z1)]
    return out


def lifted(g, h): return shapely.transform(g, lambda p: p + (0, h))



def deep(kind): return 112.0 if kind in BRICK else DEEP          # how far down from the top a wall's own picture reaches


class Damage:
    """everything that is broken on one kind of wall; x along the wall, z from the top (0) down"""
    mem = {}

    def __new__(cls, kind):
        if kind not in cls.mem: D = cls.mem[kind] = object.__new__(cls); D.kind, D.face, D.o, D.J, D.deep = kind, {}, {}, {}, deep(kind); D.set_brick() if kind in BRICK else getattr(D, 'set_' + kind)()
        return cls.mem[kind]

    def side(D, s, r, hole, C, chips, more=(), nhair=26):
        """C = cracks [(points, widths)]; adds the hair cracks, flakes and scars round them"""
        H, flakes, scars = [], [], []; ray = lambda a: np.array((math.cos(a), math.sin(a)))
        for k in range(nhair):
            if k % 4: Q = C[int(r.integers(len(C)))][0]; i = int(r.integers(2, len(Q) - 2)); p, d = Q[i], Q[i + 2] - Q[i - 2]
            else: q = hole.exterior.interpolate(r.random(), normalized=True); p, d = np.array((q.x, q.y)), ray(r.uniform(0, 6.28))
            a = math.atan2(d[1], d[0]) + r.choice((-1, 1)) * r.uniform(.6, 1.4); l = 4 + 15 * r.random() ** 1.6; H.append(ragged(r, jag(r, p, p + l * ray(a), every=3.5), r.uniform(.28, .5), .08, fine=1.1, amp=.4))
            if l > 9: Q = H[-1][0]; m = Q[len(Q) // 2]; H.append(ragged(r, jag(r, m, m + l * .4 * ray(a + r.choice((-1, 1)) * r.uniform(.5, 1.0)), every=3), .25, .08, fine=1.1, amp=.35))
        for k in range(46): Q, w = C[int(r.integers(len(C)))]; i = int(len(Q) * r.random() ** 1.4 * .95); q = .5 + 1.7 * r.random() ** 2; flakes.append(blotch(r, *(Q[i] + (w[i] / 2 + q * .4) * ray(r.uniform(0, 6.28))), q * r.uniform(.8, 1.5), q * r.uniform(.5, .9), 9, .2))
        c = np.array(hole.centroid.coords[0])
        for m, n, spread in ((c + (r.uniform(18, 30) * s, 16), 11, 9), (c + (-26 * s, -14), 8, 7), (c + (r.uniform(-10, 10), 27), 6, 10), ((r.uniform(-70, 70), r.uniform(-60, -30)), 5, 5)): scars += [(*(np.array(m) + r.normal(size=2) * spread * (1, .7)), .35 + 1.2 * r.random() ** 2.2) for _ in range(n)]
        D.face[s] = dict(hole=hole, more=list(more), cracks=C, chips=chips, hairs=H, flakes=flakes, scars=scars, groove=unary_union([band(q, w * .8) for q, w in (D.wide(c, 1.85 if D.kind[:2] == 'b_' else 1.25) for c in C) if len(q) > 1]).buffer(0))

    @staticmethod
    def wide(c, lim=1.25):
        """the wide part of a crack, which is cut into the mesh; the rest is only in the picture"""
        P, w = c; q = nd.uniform_filter1d(w, 7); n = next((i for i in range(len(q)) if q[i] < lim), len(q)); L = np.asarray(LineString(P[:n]).simplify(.75).coords) if n > 4 else P[:1]; return L, q[[int(np.argmin(np.hypot(*(P - p).T))) for p in L]]

    def set_c(D):
        r = np.random.default_rng(907); t = -2.0; a = 20.0; E = HW - 9.5; e0 = E + 1; D.t, D.a, D.E = t, a, E; nx = a + 17
        D.prof = [(-E, t), *rough([(a, t), (a + 4, t - 4.5), (a + 11, t - 6), (a + 16, t - 12), (a + 28, t - 14.5), (a + 33, t - 20.5), (a + 44, t - 22), (a + 48, t - 17.5), (E, t - 19)], r)]
        for s in (1, -1):
            r = np.random.default_rng(911 + s); hx, hz = (-17.0, -53.0) if s > 0 else (5.0, -58.0); H = blotch(r, hx, hz, 22, 14.5); W = lambda w0, w1, *p, end=0: ragged(r, jag(r, *p), w0, w1, end)
            C = [W(2.9, 1.1, (hx + 12, hz + 7), (nx, t - 8), end=2.2), W(3.0, .35, (hx - 12, hz - 7), (-45, -88), (-66, -124)), W(2.6, .3, (hx - 17, hz + 1), (-52, -40), (-e0, -27)), W(2.8, .3, (hx + 14, hz - 5), (46, -78), (e0, -84)), W(1.7, .25, (46, -78), (56, -98), (49, -124)), W(1.6, .22, (-44, -87), (-25, -99), (-14, -122)), W(1.5, .22, (-52, -40), (-49, -16)), W(1.9, .25, (nx + 12, t - 17), (62, -42), (e0, -48))]
            D.side(s, r, H, C, [blotch(r, *c[0][int(len(c[0]) * q)], b, b * r.uniform(.55, .8), 7, .15) for c, q, b in ((C[0], .55, 4.6), (C[1], .32, 5.2), (C[3], .38, 4.4), (C[2], .45, 3.6))])

    def set_s(D):
        r = np.random.default_rng(941); a, b = 9.0, 57.0; D.t, D.a, D.b = 0.0, a, b; nx = a + 21; D.prof = rough([(a, 0), (a + 2, -5.5), (a + 12, -6.5), (a + 15, -12), (a + 28, -13.5), (a + 31, -7), (b - 6, -5.5), (b - 2, -1), (b, 0)], r, 5.5)
        for s in (1, -1):
            r = np.random.default_rng(951 + s); D.o[s] = o = (r.random(), r.random()); J = D.J[s] = Joints(s, o); hx, hz = (-28.0, -50.0) if s > 0 else (3.0, -56.0); H = J.ring(hx, hz, 20, 13, r, 7); Z = []

            def W(w0, w1, *p, end=0):
                if w0 < 2: q = np.concatenate(Z); p = (tuple(q[np.hypot(*(q - p[0]).T).argmin()]), *p[1:])          # a side crack begins on a crack
                P = J.way(*p); Z.append(P); return ragged(r, P, w0, w1, end, fine=1.4, amp=.45)
            C = [W(2.9, 1.2, (hx + 10, hz + 8), (nx, -11), end=2.0), W(3.0, .5, (hx - 6, hz - 9), (-46, -92), (-42, -136)), W(2.6, .35, (hx - 15, hz + 1), (-62, -38), (1 - HW, -44)), W(2.8, .4, (hx + 16, hz - 4), (44, -72), (72, -92)), W(1.7, .3, (44, -88), (62, -110)), W(1.6, .3, (-45, -90), (-20, -110), (-14, -136)), W(1.8, .3, (nx + 8, -13), (64, -34), (80, -30))]
            D.side(s, r, H, C, [], [J.ring(50, -76 if s > 0 else -70, 11, 8, r, 5)], 15)

    def set_brick(D):
        W = BRICK[D.kind]; k = D.kind[0]; L = D.C = Courses(W, k); r = np.random.default_rng(W['h'] * 7 + 3); a, b = map(float, W['gap']); D.t, D.a, D.b = 0.0, a, b; w = b - a; snap = lambda z: float(L.z[np.abs(L.z - z).argmin()]); D.prot = {}
        S_ = ((0, -3), (.07, -6), (.20, -9), (.30, -15), (.42, -18), (.60, -15), (.70, -9), (.84, -6), (.94, -3)) if k == 'b' else ((0, -5), (.10, -13), (.34, -22), (.66, -13), (.90, -5)); Q = [(a, 0.0)]; z = 0.0
        for u, v in S_: x = a + w * u + r.uniform(-1, 1) * (u > 0); n = snap(v) if k == 'b' or v < -9 else v; Q += [(x + .05, z), (x + .45, n)]; z = n
        if k == 'w': Q = [(a, 0.0), *[(a + w * u + r.uniform(-1, 1), v + r.uniform(-1.4, 1.4)) for u, v in ((.05, -4), (.12, -5), (.17, -11), (.27, -12.5), (.33, -20), (.44, -23), (.55, -21.5), (.62, -14), (.74, -12.5), (.80, -6), (.92, -4.5))]]; z = -3.0
        D.prof = [Q[0], *[q for q in Q[1:] if q[0] > a + .01], (b - .4, z), (b, 0.0)]; D.low = min(z for _, z in D.prof); nx = a + w * .5; e = 1 if W['hole'][0] < nx else -1          # e: the side of the hole on which the coping is broken
        for s in (1, -1):
            r = np.random.default_rng(W['h'] * 11 + s); hx, hz = W['hole']; hx, hz = (hx, hz) if s > 0 else (hx + e * 9, hz - 5); g = blotch(r, hx, hz, 19, 13, 22, .08); H = L.hole(r, g) if k == 'b' else g; Z = []; lim = 1.0 - D.deep + 2

            def K(w0, w1, *p, end=0):
                if w0 < 2 and Z: q = np.concatenate(Z); p = (tuple(q[np.hypot(*(q - p[0]).T).argmin()]), *p[1:])          # a side crack begins on a crack
                p = [(x, max(z, lim)) for x, z in p]; P = L.stair(r, *p); P = P if k == 'b' else worn(r, P); Z.append(P); return ragged(r, P, w0, w1, end, fine=1.3, amp=.24)
            C = [K(3.0, 1.5, (hx + e * 9, hz + 7), (nx, D.low - .5), end=2.0), K(3.1, .5, (hx - e * 5, hz - 9), (hx - e * 22, hz - 34), (hx - e * 40, hz - 62)), K(2.7, .4, (hx - e * 14, hz + 2), (hx - e * 36, hz + 17), (-e * (HW - 1), hz + 27)), K(3.0, .4, (hx + e * 15, hz - 4), (hx + e * 40, hz - 26), (e * (HW - 3), hz - 45)),
                 K(1.8, .3, (hx + e * 42, hz - 28), (hx + e * 52, hz - 60)), K(1.7, .3, (hx - e * 20, hz - 32), (hx - e * 2, hz - 58)), K(1.9, .3, (nx + e * 6, D.low - 3), (e * (HW - 6), hz + 12))]
            cr = unary_union([band(q, w_) for q, w_ in C]); near = cr.buffer(7).difference(H.buffer(1.2)); B = [c for c in L.cells(near.intersection(rect(3 - HW, 6 - D.deep, HW - 3, D.low - 4))) if 9 < c.area]; B = [B[i] for i in r.permutation(len(B))]; m = hx + e * 33, hz - 24; single = blotch(r, *m, 11, 7, 18, .12); single = L.hole(r, blotch(r, *m, 9.5, 6.5, 14, .1)) if k == 'b' else single; take, room = [], unary_union([H.buffer(1.5), single.buffer(1.5)])
            for c in B:
                if len(take) >= (13, 7)[k == 'w']: break
                if not c.buffer(.5).intersects(room): take.append(c); room = room.union(c)
            n = (6, 3)[k == 'w']
            if k == 'w': take = [blotch(r, c.centroid.x, c.centroid.y, 6.5, 3.6, 14, .14) for c in take[:n]]
            D.side(s, r, H, C, [Polygon(np.asarray(c.buffer(-.15, join_style=2).exterior.coords)[:-1] + r.uniform(-.2, .2, (4, 2))) if k == 'b' else c for c in take[:n]], [single], 14); D.prot[s] = [c.buffer(-.1, join_style=2) for c in take[n:]]

    # ---------------------------------------------------------------- its picture
    def bake(D):
        """both faces under each other, 2048 x 2048: the plain wall with cracks, their pale chipped edges and damp halo, hair cracks, flakes and bullet scars painted in"""
        from modelio import write_vmat
        h0, w0 = round(D.deep * KX), 2048; LK = LAY.get(D.kind[0]) if D.kind in BRICK else None; col = lambda c: rgb(c) * np.ones((h0, w0, 3), 'f4'); out = {k: [] for k in ('color', 'normal', 'rough', 'ao')}; Y, X = np.mgrid[:h0, :w0].astype('f4'); z = -Y / KX; g = lambda a, u: cv2.GaussianBlur(a, (0, 0), u * KX)
        for s in (1, -1):
            f = D.face[s]; r = np.random.default_rng(971 + s + len(D.kind)); px = lambda q: np.stack([((HW - q[..., 0]) if s > 0 else (HW + q[..., 0])) * KX, -q[..., 1] * KX], -1); x = (HW - X / KX) if s > 0 else (X / KX - HW)

            def cover(G):
                m = np.zeros((h0 * 2, w0 * 2), 'u1')
                for p in (p for g_ in G for p in polys(g_)): cv2.fillPoly(m, [np.round(px(np.asarray(e.coords)) * 32).astype('i4') for e in (p.exterior, *p.interiors)], 255, cv2.LINE_AA, 4)
                return cv2.resize(m, (w0, h0), interpolation=cv2.INTER_AREA).astype('f4') / 255
            n1, n2, n3 = noise(h0, w0, 150, 980 + s, 5, .6), noise(h0, w0, 26, 984 + s, 4, .65), noise(h0, w0, 7, 988 + s, 2); H = np.zeros((h0, w0), 'f4')
            if D.kind == 'c':
                C = np.zeros((h0, w0, 3), 'f4'); k = round(30 * KX); t = round(-D.t * KX); N_, Q, R, pale, inner = None, np.ones((h0, w0), 'f4'), np.full((h0, w0), .88, 'f4'), 'cdc8bc', '3b342c'
                for i in range(5): y0 = t + k * i; e = min(h0, y0 + k); c, h = plank(k, w0, 1000 + 10 * i + s); C[y0:e], H[y0:e] = c[:e - y0], h[:e - y0]
                C[:t] = C[t]
            else:
                o = D.o.get(s); u, v = np.moveaxis(D.C.uv()(x, z) % 1, -1, 0) if LK else ((-s * x / 192 + o[0]) % 1, (o[1] - z / 192) % 1); src = LK['pic'] if LK else 'cf_rubble'; get = lambda k, m: (lambda a: cv2.remap(a, (u * a.shape[1] - .5).astype('f4'), (v * a.shape[0] - .5).astype('f4'), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP))(np.asarray(Image.open(GR + (LK['color'] if LK and k == 'color' else '%s_%s' % (src, 'a8a294_color' if k == 'color' else k)) + '.png').convert(m), 'f4') / 255)
                C, N_, Q, R, pale, inner = get('color', 'RGB'), get('normal', 'RGB') * 2 - 1, get('ao', 'L'), get('rough', 'L'), LK['pale'] if LK else 'c9bfa4', LK['inner'] if LK else '39322a'
            m = cover([band(*c) for c in f['cracks']]); hair = cover([band(q, w) for q, w in f['hairs']]); big = cover([f['hole'], *f['more'], *f['chips']]); P = np.array(D.prof); edge = np.abs(z - np.interp(x, P[:, 0], P[:, 1])) + 99 * ((x < D.a) | (x > P[-1, 0])); K = np.maximum(np.maximum(m, big), step(.4, .0, edge))
            halo = np.clip((g(K, 1.6) * .9 + g(K, 5.0) * 1.5 + g(hair, 1.2) * .8) * (.55 + .75 * n2) * (.75 + .5 * n1), 0, 1); C = mix(C, C * rgb(LK['halo'] if LK else '8a7a66') * .92, halo * .85); wide = np.maximum(step(.35, .75, g(m, .35)), big); d = np.minimum(cv2.distanceTransform((wide < .5).astype('u1'), cv2.DIST_L2, 5) / KX, edge)
            e = step(1.5, .25, d + (n2 - .5) * 2.0 + (n3 - .5) * .7) * step(.30, .55, n2 + .15 * n1); C = mix(C, col(pale) * (.80 + .3 * n3)[..., None], e * .78); H -= e * 1.2          # the edge has chipped off, fresh stone shows
            if LK: q = step(3.4, .6, d + (n2 - .5) * 3.4 + (n3 - .5)) * (1 - wide) * step(.35, .7, n1 * .5 + n2 * .6); C = mix(C, col(LK['pale']) * (.62 + .5 * n3)[..., None], q * .42)          # dust of brick and lime blown over the edge: what one sees from afar on a dark wall
            fl = cover(f['flakes']); rim = np.clip(np.roll(fl, (-3, -2), (0, 1)) - fl, 0, 1); C = mix(C, col(pale) * (.72 + .35 * n3)[..., None], fl * .8) * (1 - .5 * rim)[..., None]; H -= fl * 2.2
            for a, b, q in f['scars']:                                       # bullet scars: a pale crater with a dark middle
                a, b = px(np.array((a, b))); w = int(q * KX * 2.6) + 3; ys, xs = np.arange(max(0, int(b) - w), min(h0, int(b) + w)), np.arange(max(0, int(a) - w), min(w0, int(a) + w))
                if not len(ys) or not len(xs): continue
                i = np.ix_(ys, xs); v, u = np.meshgrid(ys - b, xs - a, indexing='ij'); t = np.arctan2(v, u); l = np.hypot(u, v) / (q * KX) / (1 + .22 * np.sin(3 * t + a) + .15 * np.sin(5 * t + b)) + (n3[i] - .5) * .3; c = np.ones((*v.shape, 3)); C[i] = mix(mix(C[i], rgb(pale) * .97 * c, step(1.6, 1.0, l) * .7), rgb('5b3227' if D.kind[:2] == 'b_' else '6b6255') * c, step(.75, .30, l) * .8); H[i] -= step(1.3, .1, l) * min(5, 3 * q)
            if D.kind == 'c':                                                # rust runs out of the hole and out of the chips, no two streaks alike
                Z = np.zeros((h0, w0), 'f4')
                for k in range(19):
                    G = f['hole'] if k < 14 else f['chips'][k % 3]; b = G.bounds; a = r.uniform(b[0] + 1, b[2] - 1); L = G.intersection(LineString([(a, b[1] - 1), (a, b[3] + 1)]))
                    if L.is_empty: continue
                    y1 = L.bounds[1] + .6; l, w, q = 5 + 34 * r.random() ** 2.0, .25 + 2.0 * r.random() ** 2.4, r.uniform(.2, .85); t = (y1 - z) / l; j = np.arange(0, h0 + 60, 60); c = np.interp(np.arange(h0), j, np.cumsum(r.normal(size=len(j))) * .22); c = (a + c - c[int(np.clip(-y1 * KX, 0, h0 - 1))])[:, None]; Z = 1 - (1 - Z) * (1 - q * np.exp(-((x - c) / (w * (.6 + .7 * np.clip(t, 0, 1)))) ** 2) * step(-.02, .05, t) * np.clip(1 - t, 0, 1) ** 1.3)
                Z = np.clip(Z * (.55 + .7 * n2), 0, 1); C = mix(C, mix(col('91592f'), col('5f3a24'), n1), Z * .92)
            if f['more']:                                                    # the smaller holes also as a picture, for the meshes that do not cut them
                q = cover(f['more']); a, b, w, t = OWN2['bi_' + D.kind[0]] if LK else OWN['core']; p = np.asarray(Image.open(ADD + '/' + REL + '/tex/cf_br_%s_color.png' % ('brick' if LK else 'sheet')).convert('RGB'), 'f4')[b:b + t, a:a + w] / 255; v = np.abs((-z * 16 / t) % 2 - 1) * (t - 1); c = cv2.remap(p, ((x * 16) % w).astype('f4'), v.astype('f4'), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP); up = np.clip(q - np.roll(q, round(2.2 * KX), 0), 0, 1); C = mix(C, c * (.95 - .45 * g(up, .5))[..., None], q); H -= g(q, .2) * 7; hair, m = hair * (1 - q), m * (1 - q)
            C = mix(C, col('4a4239'), hair * .72); C = mix(C, col(inner) * (.8 + .5 * n3)[..., None], m * .93); H = H - hair * 1.4 - g(m, .10) * 6; Q = Q * (1 - .55 * m) * (1 - .25 * halo); R = np.clip(R - .10 * halo, 0, 1); gy, gx = np.gradient(H)
            N_ = unit(np.stack([-gx, gy, np.ones_like(gx)], -1) if N_ is None else np.stack([N_[..., 0] - gx * .8, N_[..., 1] + gy * .8, N_[..., 2]], -1)) * .5 + .5
            for k, v in dict(color=C, normal=N_, rough=R, ao=Q).items(): out[k].append(cv2.resize(np.clip(v, 0, 1).astype('f4'), (2048, 1024), interpolation=cv2.INTER_AREA))
        d = ADD + '/' + REL + '/tex'; os.makedirs(d, exist_ok=True); n = 'cf_br_face_' + D.kind
        for k, v in out.items(): a = np.concatenate(v); a = a if k in ('color', 'normal') else cv2.resize(a, (1024, 1024), interpolation=cv2.INTER_AREA); Image.fromarray((a * 255 + .5).astype('u1')).save('%s/%s_%s.png' % (d, n, k))
        write_vmat(ADD, MAT['face_' + D.kind], {k: REL + '/tex/%s_%s.png' % (n, k) for k in out}, 'mg_coldfront: both faces of the breakable %s wall (tools/make_breaks.py, AI-generated)' % dict(c='concrete', s='stone').get(D.kind, 'brick (%s)' % D.kind), extra=['SystemAttributes', '{', '\tPhysicsSurfaceProperties "%s"' % ('brick' if LK else 'concrete'), '}'])


def face_uv(kind, s, h): return (lambda x, z: np.stack([((HW - np.asarray(x)) if s > 0 else (HW + np.asarray(x))) / (2 * HW), np.clip((h - np.asarray(z)) / deep(kind), .0005, .9995) / 2 + (0 if s > 0 else .5)], -1)), 'face_' + kind


def sunk(M, g, y, s, depth, edge, inner, r, lean=(.25, .75)):
    """a place broken out of the face: slanting broken edge with some thickness, then the rough inside"""
    X = np.asarray(orient(g).exterior.coords)[:-1]; n = len(X); e = np.roll(X, -1, 0) - np.roll(X, 1, 0); o = unit(np.stack([-e[:, 1], e[:, 0]], -1)) * r.uniform(*lean, n)[:, None] * depth; k = next((k for k in (1, .7, .5, .3, .15) if Polygon(X + o * k).is_valid), 0); I = X + o * k; q, _, _, W, H = M.CH[edge]; l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.concatenate([X, X[:1]]), axis=0), axis=1))]); u = MP.there_back(l, W / 16 * .9); v = min(.9, (depth + 2) * 16 / H)
    for i in range(n): j = (i + 1) % n; a, b, e, f = X[i], X[j], I[j], I[i]; m = np.array((-(b - a)[1], (b - a)[0])) / max(math.dist(a, b), 1e-6); M.quad([(a[0], s * y, a[1]), (b[0], s * y, b[1]), (e[0], s * (y - depth), e[1]), (f[0], s * (y - depth), f[1])], M.uv(edge, np.array((u[i], u[i + 1], u[i + 1], u[i])), np.array((.04, .04, .04 + v, .04 + v))), q, (m[0], s * .2, m[1]))
    I = Polygon(I).buffer(0); x0, z0, x1, z1 = I.bounds; M.fill(I, s * (y - depth), s, M.fit(inner, x0, x1, z0, z1, s=s))


def cut_face(M, D, F, h, y, s, edge, inner, depth, r):
    """one face of a wall: the painted face with the hole, the chips and the wide cracks cut into it. -> holes, everything cut"""
    f = D.face[s]; tol = (.35, 1.3, 3.0)[M.q]; low = F.bounds[1]; fits = lambda g: F.buffer(-.3).contains(g) and g.bounds[1] > low + 30; big = lambda g: Polygon(max(polys(g), key=lambda p: p.area).exterior)
    B = [g for g in (big(lifted(g, h).simplify(tol)) for g in [f['hole'], *f['more']][:2 if M.q < 2 else 1]) if fits(g)]; c = [g for g in (lifted(g, h) for g in f['chips']) if fits(g) and not any(g.intersects(b) for b in B)] if M.q == 0 else []; A = unary_union(B + c); K = lifted(f['groove'], h).simplify(.5 if D.kind in BRICK else 0).buffer(0).intersection(F).difference(A.buffer(.02)) if M.q == 0 else Polygon(); K = unary_union([p for p in polys(K) if p.area > 1.5 and p.bounds[1] > low + 32])
    uv = face_uv(D.kind, s, h); G = F.difference(unary_union([A, K])); lo = h - (122.0 if D.kind == 'c' else D.deep - .1)          # below that the plain material goes on; on concrete from a joint between two boards
    if lo > low + 21:
        M.fill(G.intersection(rect(-HW, lo, HW, h)), s * y, s, uv); rest = G.intersection(rect(-HW, low, HW, lo))
        if D.kind == 'c':
            for i in range(math.ceil((lo - low) / 30)): g = rest.intersection(rect(-HW, lo - 30 * (i + 1), HW, lo - 30 * i)); M.fill(g, s * y, s, M.fit('pl%d' % ((i + (s > 0)) % 2), -HW, HW, lo - 30 * (i + 1), lo - 30 * i, 15.3, s, v=.012))
        else: M.fill(rest, s * y, s, (D.C.uv(h), LAY[D.kind[0]]['mat']) if D.kind in BRICK else M.fit('rubble', 0, 1, 0, 1, s=s, u=D.o[s][0], v=D.o[s][1] + h / 192))
    else: M.fill(G, s * y, s, uv)
    [sunk(M, g, y, s, depth, edge, inner, r, (.06, .26) if D.kind in BRICK else (.25, .75)) for g in B]; [sunk(M, g, y, s, 1.3, edge, edge, r, (.6, 1.3)) for g in c]
    if not K.is_empty: M.fill(K, s * (y - 2.2), s, M.spot('dark', .93)); M.shaft(K, s * y, s * (y - 2.2), 'dark', (.03, .8), F.exterior)
    return B, unary_union([A, K])


def broken_top(M, prof, y, ch, r, lift=1.6, rows=(-1, -.35, .4, 1), steps=False):
    """the rough surface between the two faces along the profile [(x, z)]"""
    P = np.array(prof, float); rows = (rows, (-1, .1, 1), (-1, 1))[M.q] if len(rows) > 2 else rows; G = np.array([[(x, y * v, z + (0 if abs(v) == 1 else r.uniform(-.5, 1) * lift * (0 < i < len(P) - 1))) for v in rows] for i, (x, z) in enumerate(P)]); l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); q, _, _, W, H = M.CH[ch]; k = min(16.0, .9 * H / (2 * y))
    M.quads(G, np.stack(np.broadcast_arrays(MP.there_back(l, W / k * .9)[:, None], (.05 + (np.array(rows) + 1) * y * k / H)[None]), -1), ch, 40, flip=False)
    if M.q == 0: n = unit(np.gradient(P, axis=0)); n = np.stack([n[:, 1], -n[:, 0]], -1) * np.sign(P[-1, 0] - P[0, 0]); d = lambda v: .2 if abs(v) == 1 else .2 + .62 * lift; B = np.array([[(x + (m[0] * d(v) if steps else 0), y * v, z + (m[1] if steps else -1) * d(v)) for v in (1, .3, -.3, -1)] for (x, z), m in zip(P, n)]); M.quads(B, M.uv('dark', np.broadcast_to(np.linspace(.1, .9, 4), B.shape[:2]), np.broadcast_to((.3 + .3 * (np.arange(len(P)) % 2))[:, None], B.shape[:2])), 'dark', 40, flip=False)


def foot(M, r, n, ch, y=9.0, x0=-66, x1=66, reach=7.5):
    """what has crumbled off lies at the foot of both faces"""
    for s in (-1, 1):
        c = r.uniform(x0 * .5, x1 * .5)
        for k in range(n):
            a = r.uniform(3, 9.5) * (1.0 if k % 3 else 1.15); d = np.array((a * r.uniform(1, 1.5), min(a, 7.0), a * .62)); x = np.clip(c + r.normal() * 28, x0, x1); e = int(r.integers(1 << 30)); at = s * min(y + d[1] * .45 + r.uniform(0, reach - 3), y + reach - d[1] * .62); t = r.uniform(-20, 20)
            if M.q == 0 or M.q == 1 and a > 5.5: M.lump((x, at, d[2] * .28), d, e, ch, 1 if a > 8 else 0, rot(t), low=-d[2] * .4)


def plinth(M, r, seed, g0, g1, q=11.5):
    for s in (-1, 1):                                                    # plinth, broken away where the crack comes down; snow on it
        for u, v in ((-HW, g0), (g1, HW)):
            e0, e1 = (0, r.uniform(1, 3)) if u < 1 - HW else (r.uniform(1, 3), 0); X = [(u, -20), (v, -20), (v - e1 * 2, 4), (v - e1 * 3.2, 12), (u + e0 * 3.2, 12), (u + e0 * 2, 4)]; uv = M.fit('plinth', 0, 1, 0, 1, s=s); M.fill(Polygon(X), s * q, s, uv)
            for (x0, z0), (x1, z1) in zip(X[1:], X[2:] + X[:1]): M.quad([(x0, s * 8.9, z0), (x1, s * 8.9, z1), (x1, s * q, z1), (x0, s * q, z0)], [((x0 + z0) / 192, .3), ((x1 + z1) / 192, .3), ((x1 + z1) / 192, .3135), ((x0 + z0) / 192, .3135)], 'plinth', (z1 - z0, 0, x0 - x1))
            if M.q < 2: M.snowline(np.linspace(X[4][0] + .4, X[3][0] - .4, max(4, int((v - u) / 11))), [(s * 11.7, 11.4), (s * 11.2, 13.4), (s * 8.8, 14.4)][::s], seed + 9 + s)


# ================================================================ the walls
def wall_m(n):
    """brick with coping and plinth, made for its place in the map: a gap in the coping, bricks knocked out of both faces down to the inner leaf, cracks that step along the joints, bricks pushed out"""
    W = BRICK[n]; h, k, L = W['h'], n[0], LAY[n[0]]; seed = h % 97 + 13

    def f(M):
        D = Damage(n); G = lambda i: np.random.default_rng(seed * 100 + i); a, b = D.a, D.b; P = np.asarray(LineString(D.prof).simplify((.02, 1.4, 3.0)[M.q]).coords) + (0, h); F = Polygon([(-HW, -20), (HW, -20), (HW, h), *P[::-1], (-HW, h)]); top = lambda x: float(np.interp(x, P[:, 0], P[:, 1])); tile = (D.C.uv(h), L['mat']); br = L['size']; ed, inn, bl = ('%s_%s' % (q, k) for q in ('be', 'bi', 'bl'))
        for s in (1, -1):
            r = G(4 + s); holes, cut = cut_face(M, D, F, h, 9.0, s, ed, inn, 4.6, r); uv = face_uv(n, s, h)
            if M.q < 2:
                for c in D.prot[s][:(9, 4)[M.q]]:                                 # bricks pushed out of the bond
                    c = lifted(c, h)
                    if not F.buffer(-2).contains(c) or c.intersects(cut): continue
                    X = np.asarray(orient(c).exterior.coords)[:-1]; e = r.uniform(.8, 1.9); t = r.uniform(-.5, .5, 2); m = X.mean(0); Y = X + (X - m) * -.03; A = [(x, s * 9.0, z) for x, z in X]; B = [(x, s * (9.0 + max(.3, e + t @ np.sign((x, z) - m))), z) for x, z in Y]
                    for i in range(len(X)): j = (i + 1) % len(X); d = X[j] - X[i]; M.quad([A[i], A[j], B[j], B[i]], M.uv(bl, np.array((.1, .1 + min(.7, np.hypot(*d) / 14), .1 + min(.7, np.hypot(*d) / 14), .1)), np.array((.1, .1, .3, .3))), 'bk', (d[1], 0, -d[0]))
                    T = np.array(B); M.quad(T, uv[0](X[:, 0], X[:, 1]), uv[1], (0, s, 0))
                for g in holes:                                                   # half bricks still sticking in it
                    x0, z0, x1, z1 = g.bounds; i = 0
                    for _ in range(40):
                        v = np.array((r.uniform(x0 + 3, x1 - 3), r.uniform(z0 + 2, z1 - 2))); R = rot(r.uniform(-14, 14), r.uniform(-9, 9), 0) @ rot(90 * (r.random() < .6)); q = r.uniform(.5, .8); y = s * (4.4 + r.uniform(-.4, 1.6))
                        if i < (7, 3)[M.q] * min(1, g.area / 600) * (1, .6)[k == 'w'] and g.buffer(-br[0] * .28).contains(shapely.Point(*v)): i += 1; M.brick((v[0], y, v[1]), k, R, q, 0)
        broken_top(M, P, 9.0, ed, G(20), (.8, 1.6)[k == 'w'], steps=True); r = G(21)
        for x in (-HW, HW): M.quad([(x, -9, -20), (x, 9, -20), (x, 9, h), (x, -9, h)], [(y / L['rep'], -z / L['rep']) for y, z in ((-9, -20), (9, -20), (9, h), (-9, h))], L['mat'], (x, 0, 0))
        for u, v in ((-HW, a), (b, HW)): M.quad([(u, -9, h), (v, -9, h), (v, 9, h), (u, 9, h)], [(u / L['rep'], 0), (v / L['rep'], 0), (v / L['rep'], 18 / L['rep']), (u / L['rep'], 18 / L['rep'])], L['mat'], (0, 0, 1))
        sill = W['cope'] == 'sill'

        def cope(x0, x1, c=(0, 0, 0), R=None): sec = lambda e: [(y * e, 1 + (z - 1) * e) for y, z in ((12, -1), (12, 3), (0, 7), (-12, 3), (-12, -1), (12, -1))]; m = (x1 - x0) / 2; X, E = ([-m, .7 - m, m - .7, m], (.93, 1, 1, .93)) if M.q == 0 else ([-m, m], (1, 1)); M.loft(X, [sec(e) for e in E], W['cope'], np.array(((x0 + x1) / 2, 0, h)) + c, R, 30)
        for u, v in ((-HW, a), (b, HW)):
            c = max(1, round((v - u) / (24 if sill else 11))) if sill or M.q == 0 else 1; X = np.linspace(u, v, c + 1); X[1:-1] += r.uniform(-1, 1, c - 1) * (2.5 if sill else .5); end = HW - .1; g_ = (.35 if sill else .22) * (M.q == 0)
            for p, q in zip(X, X[1:]): e = abs(p) > end or abs(q) > end; loose = not e and (abs(q - a) < .1 or abs(p - b) < .1); t = r.uniform(-1, 1, 4); cope(p + g_ * (abs(p) < end), q - g_ * (abs(q) < end), (0, 0 if e else t[0] * .5, 0 if e else .15 + t[1] * .3), None if e or M.q > 1 else rot(t[2] * (5 if loose else 1.2), t[3] * (.4 if not sill else 1)))
            X = np.linspace(u + (.2 if u < -end else 2), v - (.2 if v > end else 2), max(4, int((v - u) / 8))); z_ = (1.0, .45)[not sill]; M.snowline(X, [(11.4, h + 2.2), (10.2, h + 3.6 + 1.8 * z_), (4, h + 5.8 + 3.4 * z_), (-4, h + 5.8 + 3.6 * z_), (-10.2, h + 3.6 + 2.0 * z_), (-11.4, h + 2.2), (11.4, h + 2.2)], seed + int(u) + 199)
        if M.q < 2:                                                          # what still lies loose in the gap
            for i in range((7, 4)[M.q] if k == 'b' else (4, 2)[M.q]):
                x = a + 4 + (b - a - 8) * (i + r.uniform(.2, .8)) / (9 if k == 'b' else 5); l = r.choice((1, 1, .55)); w = br[0] * l / 2; z = max(top(x + e * w * .3) for e in (-1, 0, 1)); M.brick((x, r.uniform(-4.5, 4.5), z + br[2] * .5 - .15), k, rot(r.uniform(0, 180), r.uniform(-5, 5)), l, 0)
            m = (a + b) / 2; z = h + D.low; M.snowline(np.linspace(a + (b - a) * .34, a + (b - a) * .72, 5), [(6, z - .6), (3, z + 2.2), (-3, z + 2.4), (-7, z - .6), (6, z - .6)], seed + 3)
        x = float(np.clip(W['hole'][0] - 10 * np.sign((a + b) / 2 - W['hole'][0]), -52, 52)); g0, g1 = x - 17, x + 17; plinth(M, G(23), seed, g0, g1); r = G(25); foot(M, G(24), 4, bl, 9.6, g0 - 6, g1 + 6)
        for s in (-1, 1):
            for i in range((6, 3, 0)[M.q] if k == 'b' else (4, 2, 0)[M.q]): c = float(np.clip(x + r.normal() * 17, g0 - 4, g1 + 4)); M.brick((c, s * r.uniform(11.4, 13.2) * (1 if k == 'b' else .97), br[2] * r.uniform(.30, .48)), k, rot(r.uniform(-24, 24), r.uniform(-9, 9), r.uniform(-10, 10)), r.choice((1, .55, .7)) * (1 if k == 'b' else .8), 0)
        M.hulls = []; M.hbox(-HW, HW, -9, 9, -20, h)
    return f


def wall_s(h, seed):
    """field stone with coping and plinth like the walls beside it (town_walls.wall_run), a gap in the coping, stones out of both faces, cracks along the joints"""
    def f(M):
        D = Damage('s'); G = lambda k: np.random.default_rng(seed * 100 + k); a, b = D.a, D.b; P = np.asarray(LineString(D.prof).simplify((.3, 1.4, 3.0)[M.q]).coords) + (0, h); F = Polygon([(-HW, -20), (HW, -20), (HW, h), *P[::-1], (-HW, h)])
        for s in (1, -1):
            r = G(4 + s); holes, cut = cut_face(M, D, F, h, 9.0, s, 'core', 'core', 5.4, r); uv = face_uv('s', s, h)
            if M.q < 2:
                free = F.intersection(rect(1.5 - HW, max(14.0, h - DEEP + 1), HW - 1.5, h - 2)).difference(unary_union([cut, *(lifted(band(*c), h) for c in D.face[s]['cracks'])]).buffer(.7))
                for p in D.J[s].stones(lifted(free, -h), (13, 5)[M.q]):                          # whole stones of the picture stand out of the face
                    X = np.asarray(orient(p.simplify((.4, 1.2)[M.q])).exterior.coords)[:-1] + (0, h); c = X.mean(0); n = len(X); e = r.uniform(1.0, 2.1); i = np.arange(n); j = (i + 1) % n; A, B = (np.array([(x, s * y, z) for x, z in Q]) for Q, y in ((X, 9.0), (c + (X - c) * .80, 9.0 + e))); T = np.concatenate([np.stack([A[i], A[j], B[j]], 1), np.stack([A[i], B[j], B[i]], 1), np.stack([np.broadcast_to((c[0], s * (9.0 + e * 1.15), c[1]), (n, 3)), B[i], B[j]], 1)]); T = T if s < 0 else T[:, ::-1]; M.add(T, uv[0](T[..., 0], T[..., 2]), uv[1], None, 62)
                for g in holes:
                    x0, z0, x1, z1 = g.bounds; k = 0
                    for _ in range(40):
                        v = np.array((r.uniform(x0 + 3, x1 - 3), r.uniform(z0 + 2, z1 - 2))); d = (r.uniform(7, 12), 5.0, r.uniform(5, 8)); e = int(r.integers(1 << 30)); t = r.uniform(-12, 12)
                        if k < (6, 3)[M.q] * g.area / 760 and g.buffer(-3).contains(shapely.Point(*v)): k += 1; M.lump((v[0], s * 3.6, v[1]), d, e, 'stn', 0, rot(0, t))
        broken_top(M, P, 9.0, 'core', G(20), 2.2); r = G(21)
        for x in (-HW, HW): M.quad([(x, -9, -20), (x, 9, -20), (x, 9, h), (x, -9, h)], [(y / 192, -z / 192) for y, z in ((-9, -20), (9, -20), (9, h), (-9, h))], 'rubble', (x, 0, 0))
        for u, v in ((-HW, a), (b, HW)): M.quad([(u, -9, h), (v, -9, h), (v, 9, h), (u, 9, h)], [(u / 192, 0), (v / 192, 0), (v / 192, 18 / 192), (u / 192, 18 / 192)], 'rubble', (0, 0, 1))          # under the coping: its joints are open

        def cope(x0, x1, c=(0, 0, 0), R=None): sec = lambda e: [(y * e, 1 + (z - 1) * e) for y, z in ((12, -1), (12, 3), (0, 7), (-12, 3), (-12, -1), (12, -1))]; m = (x1 - x0) / 2; X, E = ([-m, .7 - m, m - .7, m], (.93, 1, 1, .93)) if M.q == 0 else ([-m, m], (1, 1)); M.loft(X, [sec(e) for e in E], 'sill', np.array(((x0 + x1) / 2, 0, h)) + c, R, 30)
        for u, v in ((-HW, a), (b, HW)):                                     # coping of single stones, the outer ones on the line of the neighbours'
            n = max(1, round((v - u) / 24)); X = np.linspace(u, v, n + 1); X[1:-1] += r.uniform(-2.5, 2.5, n - 1); end = HW - .1
            for p, q in zip(X, X[1:]): e = abs(p) > end or abs(q) > end; loose = not e and (abs(q - a) < .1 or abs(p - b) < .1); t = r.uniform(-1, 1, 4); cope(p + (.35, 0, 0)[M.q] * (abs(p) < end), q - (.35, 0, 0)[M.q] * (abs(q) < end), (0, 0 if e else t[0] * .5, 0 if e else .15 + t[1] * .3), None if e else rot(t[2] * (5 if loose else 1.5), t[3]))
            X = np.linspace(u + (.2 if u < -end else 2), v - (.2 if v > end else 2), max(4, int((v - u) / 8))); M.snowline(X, [(11.4, h + 2.2), (10.2, h + 5.4), (4, h + 9.2), (-4, h + 9.4), (-10.2, h + 5.6), (-11.4, h + 2.2)], seed + int(u) + 199)
        if M.q < 2:                                                          # the loose top row: stones still lying in the gap
            for k, (x, y, z, s_) in enumerate(((a + 8, -3, h - 3.6, (14, 11, 7)), (a + 21, 3, h - 8.8, (15, 10, 7)), (b - 10, -2, h - 3.2, (13, 12, 7)), (a + 8, 5.5, h - 4.2, (10, 7, 6)), (a + 23, -5, h - 9.6, (11, 8, 6)), (b - 13, 6, h - 4.0, (10, 6, 6)))[:6 if M.q == 0 else 3]): M.lump((x, y, z), s_, seed * 7 + k, 'stn', 1, rot(13 * k % 40 - 20, 7 * k % 16 - 8))
            M.snowline(np.linspace(a + 15, b - 6, 5), [(6, h - 10.5), (3, h - 6.2), (-3, h - 6.0), (-7, h - 10.5), (6, h - 10.5)], seed + 3)
        g0, g1 = -60.0, -24.0; plinth(M, G(23), seed, g0, g1)
        foot(M, G(24), 8, 'stn', 9.6, g0 - 6, g1 + 6); M.hulls = []; M.hbox(-HW, HW, -9, 9, -20, h)
    return f


def wall_c(h, seed):
    """cast slabs set between two posts: one upper corner gone, the cover fallen off the reinforcement, rust below it, a crack across everything"""
    def f(M):
        D = Damage('c'); G = lambda k: np.random.default_rng(seed * 100 + k); t = h + D.t; a, E = D.a, D.E; y = 7.7; dh = 4.0; P = np.asarray(LineString(D.prof).simplify((.3, 1.4, 3.0)[M.q]).coords) + (0, h); F = Polygon([(-E, -20), (E, -20), *P[::-1]])
        for x in (5 - HW, HW - 5): M.box((x, 0, (h - 20) / 2), (h + 20, 18, 10), 'pl1', 'pl0', rot(0, 90), .9, ppu=16)
        for s in (1, -1):
            holes, _ = cut_face(M, D, F, h, y, s, 'agg', 'agg', dh, G(4 + s))
            if M.q < 2:
                q = holes[0]; x0, z0, x1, z1 = q.bounds; yy = s * (y - dh + 1.1); longest = lambda *p: max((lambda g: getattr(g, 'geoms', [g]))(q.intersection(LineString(p))), key=lambda g: g.length).bounds
                for k in range(3):
                    z = z0 + (z1 - z0) * (.26 + .25 * k); L = longest((x0, z), (x1, z)); m = (L[0] + L[2]) / 2
                    if k == 1 and s > 0: M.rod([(L[0] + .5, yy, z), (m - 4, yy, z + .3), (m + 6, s * (y + 1.5), z - 5)]); M.rod([(L[2] - .5, yy, z), (m + 13, yy + s * .6, z + .5)])
                    else: M.rod([(L[0] + .5, yy, z), (m, yy + s * .5, z + (.7, -.6, .3)[k]), (L[2] - .5, yy, z)])
                for k in range(3): x = x0 + (x1 - x0) * (.24 + .26 * k); L = longest((x, z0), (x, z1)); M.rod([(x, yy - s, L[1] + .5), (x + (.5, -.6, .2)[k], yy - s, L[3] - .5)], .5, 5)
        broken_top(M, P[1:], y, 'agg', G(20), 1.8); broken_top(M, P[:2], y, 'pl0', G(21), 0, (-1, 1))
        if M.q < 2: [M.rod(p) for p in ([(a + 8, 2.5, t - 9), (a + 15, 3, t - 4), (a + 22, 4.5, t - 2.5), (a + 28, 7, t - 5)], [(a + 19, -3, t - 15), (a + 26, -3, t - 7), (a + 29, -4.5, t + 1)], [(a + 34, 3.5, t - 23), (a + 37, 3, t - 11), (a + 43, 1.5, t - 5)], [(E, -2, t - 8), (E - 12, -2.4, t - 8.5), (E - 20, -4, t - 13)])[:4 if M.q == 0 else 2]]
        M.snowline(np.linspace(.5 - E, a - 1, 13), [(7.6, t - .1), (7.0, t + 2.4), (2.5, t + 4.0), (-2.5, t + 4.1), (-7.0, t + 2.5), (-7.6, t - .1)], seed)
        for x in (5 - HW, HW - 5): M.snowline(np.linspace(x - 4.0, x + 4.0, 5), [(8.0, h - .2), (7.0, h + 2.4), (2, h + 4.2), (-3, h + 4.1), (-7.0, h + 2.4), (-8.0, h - .2)], seed + x + 199)
        if M.q < 2: M.snowline(np.linspace(a + 30, a + 49, 5), [(6, t - 22), (3, t - 17.8), (-3, t - 17.6), (-6.5, t - 22), (6, t - 22)], seed + 4)
        foot(M, G(24), 9, 'agg', 8.0, -68, 70, 8.6); M.hulls = []; M.hbox(-HW, HW, -9, 9, -20, h)
    return f


def stump(kind):
    """the foot that stays, hidden inside the whole wall until it breaks: under 10 u over the middle 156 u, a jagged rest of the wall in the outer 10 u at both ends"""
    def f(M):
        r = np.random.default_rng(71 if kind == 'c' else 72); N0 = 40; j = (1, 2, 5)[M.q]; E = HW - 1.2; X = np.linspace(-E, E, N0 + 1); X[1:-1] += r.uniform(-1.4, 1.4, N0 - 1); g = np.clip(4.0 + 2.0 * np.sin(X * .09 + 1) + 3.5 * np.abs(X / E) ** 4, 1.5, 8.0); A, B = (np.clip(g + r.uniform(-2.4, 2.0, N0 + 1), .8, 9.2) for _ in (0, 1)); L = r.uniform(-1.2, 2.0, (N0 + 1, 2)); L[[0, -1]] = 0; i = np.array(sorted({*range(0, N0, j), N0})); X, A, B, L = X[i], A[i], B[i], L[i]; ch, ed = ('pl1', 'agg') if kind == 'c' else ('rubble', 'core')
        for s, Z in ((1, A), (-1, B)): M.fill(Polygon([(-E, -20), (E, -20), *zip(X[::-1], Z[::-1])]), s * 7.6, s, M.fit(ch, -E, E, -19, 11, 16.0, s, v=.0 if kind == 'c' else .4, u=.3))
        rows = ((-1, -.4, .3, 1), (-1, .3, 1), (-1, 1))[M.q]; T = np.array([[(x, 7.6 * v, (b * (1 - v) + a * (1 + v)) / 2 + (0 if abs(v) == 1 else l[int(v > 0)])) for v in rows] for x, a, b, l in zip(X, A, B, L)]); T[..., 2] = np.minimum(T[..., 2], 9.4); q, _, _, W, H = M.CH[ed]; M.quads(T, np.stack(np.broadcast_arrays(MP.there_back(X + HW, W / 16 * .9)[:, None], (.04 + (np.array(rows) + 1) * 7.6 * 16 / H)[None]), -1), ed, 32)
        for x, k in ((-E, 0), (E, -1)): Q = np.array([(x, -7.6, -20), (x, 7.6, -20), (x, 7.6, A[k]), (x, -7.6, B[k])]); M.quad(Q, M.uv('agg', (Q[:, 1] + 8) / 40, .05 + (Q[:, 2] + 20) / 36), 'br', (x, 0, 0))
        for k in range(16):
            x = r.uniform(-72, 72); a = r.uniform(4, 8); d = (a * 1.3, min(a, 7), a * .7); y = r.uniform(-3, 3); e = int(r.integers(1 << 30))
            if k < (16, 7, 0)[M.q]: M.lump((x, y, min(float(np.interp(x, X, (A + B) / 2)) + .4, 9.6 - d[2] * .5)), d, e, 'agg' if kind == 'c' else 'stn', 1 if a > 6 else 0, low=-d[2] * .3)
        for s in (-1, 1):                                                    # what is left of the post or of the wall's end
            P = [(78.4, -2), (86.4, -2), (86.4, 25), (84.6, 29.5), (82.6, 26), (80.6, 24.5), (79.6, 17), (78.4, 15)] if kind == 'c' else [(78.5, -2), (86.4, -2), (86.4, 27), (84.4, 28.5), (83.2, 21.5), (81.2, 20), (80.4, 13.5), (78.5, 12.5)]; P = [(s * x, z * (1 if s > 0 else .82)) for x, z in P]; M.slab(P, 11.6 if kind == 'c' else 11, ('pl1', 'rubble')[kind == 's'], ed, mid=.2)
            if kind == 'c': [M.rod([(s * 82.6, y, 18), (s * (82.8 + y * .3), y * 1.1, 28 + z), (s * (81.6 - y), y * .6, 36 + z)][:3 - (M.q > 1)]) for y, z in ((-2.4, 0), (2.2, 3))]
            elif M.q < 2: [M.lump((s * x, y, z * (1 if s > 0 else .82)), d, 75 + int(z), 'stn', 1, low=-3) for x, y, z, d in ((84.0, 1.5, 28, (5, 8, 5)), (81.6, -2, 20.5, (6, 6.5, 5)), (80.6, 2, 13.5, (4.6, 7, 4.4)))]
        if kind == 'c':
            for k, x in enumerate((-66, -49, -30, -12, 8, 27, 46, 64)):
                y = (-1.4, 1.4)[k % 2]; l, u, v = r.choice((-1, 1)) * r.uniform(5, 7), r.uniform(-.6, 1), r.uniform(5, 8)
                if M.q < 2 or k % 2: M.rod([(x, y, 1), (x + l * .3, y, 7), (x + l * 1.2, y * u, 9.0), (x + l * 2, y, v)] if M.q < 2 else [(x, y, 1), (x + l * 1.4, y, 8.8)])          # bent down flat by what drove over it
        M.hulls = []; M.hbox(-E, E, -7.6, 7.6, -20, 8)
    return f



def stump_m(k):
    """the same foot in brick: two leaves, broken off brick by brick; under 10 u over the middle 156 u"""
    def f(M):
        r = np.random.default_rng(74 if k == 'b' else 76); L = LAY[k]; br = L['size']; E = HW - 1.2; ed, bl = 'be_' + k, 'bl_' + k; X = [-E]
        while X[-1] < E - 9: X.append(X[-1] + (4.5, 9.0)[int(r.random() < .45)] * (1, 1.35)[k == 'w'] + r.uniform(-.3, .3))
        X[-1] = E; X = np.array(X); n = len(X) - 1; base = lambda x: 4.6 + 1.7 * math.sin(x * .09 + 1) + 2.4 * abs(x / E) ** 4; lv = lambda v: float(np.clip(round(v / 3) * 3, 3, 9) if k == 'b' else np.clip(v, 2, 9)); Z = np.array([[lv(base((p + q) / 2) + r.uniform(-2.6, 2.8)) + r.uniform(-.15, .15) for _ in (0, 1)] for p, q in zip(X, X[1:])])
        if M.q: j = (1, 2, 5)[M.q]; i = [*range(0, n, j)]; Z = np.array([Z[c:c + j].mean(0) for c in i]); X = np.array([*X[i], E]); n = len(i)
        Z = np.minimum(Z, 9.4); u = lambda a, b, c, d: M.uv(ed, np.array((a, b, b, a)) % 1 if b % 1 > a % 1 else np.array((.1, .1 + (b - a), .1 + (b - a), .1)), np.array((c, c, d, d)))
        for y0, i, s in ((7.6, 0, 1), (-7.6, 1, -1)):
            M.fill(Polygon([(-E, -20), (E, -20), *[p for c in range(n - 1, -1, -1) for p in ((X[c + 1], Z[c, i]), (X[c], Z[c, i]))]]).buffer(0), y0, s, M.fit(L['mat'], -E, E, -20, 9, s=s, u=.3, v=.0))
            for c in range(n):
                p, q, z = X[c], X[c + 1], Z[c, i]; o = r.random() * .5; M.quad([(p, y0, z), (q, y0, z), (q, 0, z), (p, 0, z)], u(o, o + (q - p) / 48, .05, .29), 'bk', (0, 0, 1))
                if c and abs(z - Z[c - 1, i]) > .05: t, d = sorted((z, Z[c - 1, i])); M.quad([(p, y0, t), (p, 0, t), (p, 0, d), (p, y0, d)], u(o, o + .16, .3, .3 + (d - t) / 32), 'bk', (-1 if z > Z[c - 1, i] else 1, 0, 0))
        for c in range(n):
            t, d = sorted(Z[c])
            if d - t > .05: o = r.random() * .5; M.quad([(X[c], 0, t), (X[c + 1], 0, t), (X[c + 1], 0, d), (X[c], 0, d)], u(o, o + (X[c + 1] - X[c]) / 48, .5, .5 + (d - t) / 32), 'bk', (0, -1 if Z[c, 0] > Z[c, 1] else 1, 0))
        for x, c in ((-E, 0), (E, -1)): M.quad([(x, -7.6, -20), (x, 0, -20), (x, 0, Z[c, 1]), (x, -7.6, Z[c, 1])], u(.1, .26, .05, .9), 'bk', (x, 0, 0)); M.quad([(x, 0, -20), (x, 7.6, -20), (x, 7.6, Z[c, 0]), (x, 0, Z[c, 0])], u(.3, .46, .05, .9), 'bk', (x, 0, 0))
        for i in range(22 if k == 'b' else 12):
            x = r.uniform(-73, 73); y = r.uniform(-3.4, 3.4); a, b, l, e = r.uniform(0, 180), r.uniform(-7, 7), r.choice((1, .55, .75)), int(r.integers(1 << 30)); z = float(Z[int(np.clip(np.searchsorted(X, x) - 1, 0, n - 1))].max()); t = br[2] * (1, .62)[k == 'w']; z = min(z + t * .42, 9.55 - t / 2 - br[0] * l * .5 * abs(math.sin(math.radians(b))))
            if i >= (99, 9, 0)[M.q]: continue
            if i % 3 == 2: M.lump((x, y, z - .3), (6.5, 5, min(4.0, 2 * (9.6 - z))), e, bl, 0, rot(a))
            elif k == 'b': M.brick((x, y, z), k, rot(a, b), l)
            else: M.box((x, y, z), (br[0] * l * .8, br[1] * .8, t), bl, bl, rot(a, b), .3, ppu=13)
        for s in (-1, 1):                                                    # what is left at the wall's ends
            P = [(78.3, -2), (86.4, -2), (86.4, 27), (83.6, 27), (83.6, 21), (81.0, 21), (81.0, 15), (78.3, 15)] if k == 'b' else [(78.4, -2), (86.4, -2), (86.4, 25), (82.6, 23.5), (82.0, 14), (78.4, 12.5)]; f_ = 1 if s > 0 else 7 / 9; P = [(s * x, z * f_ if z > 0 else z) for x, z in P]; M.slab(P, 13.6, 'bf_' + k, ed, mid=.12)
            if M.q < 2: M.brick((s * 82.6, 1.5, ((21 if k == 'b' else 13.4) * f_) + br[2] * .45), k, rot(12 * s, 4), .55)
        M.hulls = []; M.hbox(-E, E, -7.6, 7.6, -20, 8)
    return f


def teeth(r, l, w, n):
    """outline of a piece of brickwork, toothed: n rows, each ending at another joint"""
    z = np.linspace(-w / 2, w / 2, n + 1); a, b = (l / 2 * np.where(np.arange(n) % 2 == j, 1.0, .80) * r.uniform(.80, 1.0, n) * (1 - .22 * np.abs(np.linspace(-1, 1, n)) ** 3) for j in (0, 1)); R = [p for i in range(n) for p in ((b[i], z[i]), (b[i], z[i + 1]))]; Q = [p for i in range(n - 1, -1, -1) for p in ((-a[i], z[i + 1]), (-a[i], z[i]))]; return np.array(R + Q) + r.uniform(-.25, .25, (4 * n, 2))


def outline(r, l, w, n=9, amp=.20):
    """a broken piece's outline about l x w"""
    g = rect(-l / 2, -w / 2, l / 2, w / 2); m = l + w
    for k in range(4):                                                       # corners broken off
        a = math.radians(45 + 90 * k + r.uniform(-28, 28)); d = np.array((math.cos(a), math.sin(a))); s = abs(d[0]) * l / 2 + abs(d[1]) * w / 2; g = g.intersection(Polygon([(d * s * r.uniform(.55, 1.0)) + p for p in ((-d[1] * m, d[0] * m), (d[1] * m, -d[0] * m), (d[1] * m - d[0] * m, -d[0] * m - d[1] * m), (-d[1] * m - d[0] * m, d[0] * m - d[1] * m))]))
    X = np.asarray(orient(g).exterior.coords); e = np.diff(X, axis=0); q = np.hypot(*e.T); out = []
    for i in range(len(e)):                                                  # the long edges are not straight
        out.append(X[i])
        if q[i] >= np.sort(q)[-max(1, n - len(e))]: out.append(X[i] + e[i] * r.uniform(.35, .65) + np.array((e[i][1], -e[i][0])) / q[i] * r.uniform(-1, .8) * amp * w * .6)
    X = np.array(out); return (X - (X.max(0) + X.min(0)) / 2) / np.ptp(X, axis=0) * (l, w)


def mound(M, kind):
    """on top of a heap: the wall's free end (x = +88) fell over too. Knee-high round the foot's last bit, which looks out of it, and thinning out over the open ground beyond"""
    bk = kind in LAY; r = np.random.default_rng(91 if bk else 92); cx = 88.0; nx, ny = ((26, 14), (14, 8), (7, 5))[M.q]; T, D = np.meshgrid(np.linspace(2 * math.pi, 0, 2 * nx + 1)[:-1], np.linspace(0, 1, ny + 1), indexing='ij'); reach = lambda t: (np.where(np.cos(t) > 0, 52.0, 40.0) * np.cos(t) ** 2 + 41.0 * np.sin(t) ** 2) * (.90 + .07 * np.sin(3 * t + .6) + .05 * np.sin(7 * t + 2))
    high = lambda a, b: 21.0 * np.clip(1 - np.hypot(a - cx, b) / reach(np.arctan2(b, a - cx)), 0, 1) ** 1.15
    x, y = cx + np.cos(T) * D * reach(T), np.sin(T) * D * reach(T); Z = high(x, y) + .8 * np.sin(x / 4.3) * np.sin(y / 3.7) * (1 - D) + np.random.default_rng(6).uniform(-.7, .8, D.shape) * (D > 0) * (1 - D) - 1.5 * step(.86, 1.0, D); Z[:, 0] = Z[0, 0]; P = np.stack([x, y, Z], -1); P = np.concatenate([P, P[:1]]); M.quads(P, P[..., :2] / 72, LAY[kind]['dust'] if bk else 'dust', 75)
    ed, st = ('be_' + kind, 'bl_' + kind) if bk else ('agg', 'agg'); fc = 'bf_' + kind if bk else 'face_c'
    for i, (a, b, l) in enumerate(((72, -15, 25), (101, 13, 24), (84, 19, 21), (112, -14, 19), (64, 14, 19), (95, -23, 17)) if bk else ((70, -15, 32), (103, 13, 30), (85, 21, 27), (113, -15, 24), (62, 16, 23), (94, -25, 21))):          # pieces of the wall that lie against it
        t = r.uniform(7, 9) if bk else r.uniform(5, 7); w = l * r.uniform(.58, .75); out = math.degrees(math.atan2(b, a - cx)); R = rot(out) @ rot(0, -r.uniform(18, 28), 90 + r.uniform(-10, 10)); o = teeth(r, l, w, max(2, round(w / 6))) if bk else outline(r, l, w, 9)
        if i < (9, 5, 3)[M.q]: M.slab(o, t, fc if i % 3 or bk else 'pl2', ed, R, (a, b, float(high(a, b)) + t * .30), .2 if bk else 1.0)
    for i in range(46 if bk else 74):
        t, d = r.uniform(0, 6.283), r.random() ** .7; q = float(reach(t)) * d * 1.06; a, b = cx + q * math.cos(t), q * math.sin(t); s = r.uniform(3.4, 9.0) * (1.15 - .55 * d); G = np.array((s * r.uniform(1, 1.5), s, s * r.uniform(.55, .8))) * (1.4 if M.q == 2 else 1); e, u = int(r.integers(1 << 30)), r.uniform(0, 360)
        if (not bk or i % 3 == 0) and i % (1, 2, 5)[M.q] == 0: M.lump((a, b, float(high(a, b)) + G[2] * .22), G, e, st, 1 if s > 7 else 0, rot(u), low=-G[2] * .35)
    for i in range(78 if bk else 0):
        t, d = r.uniform(0, 6.283), r.random() ** .62; q = float(reach(t)) * d * 1.10; a, b = cx + q * math.cos(t), q * math.sin(t); z = LAY[kind]['size']; w = r.uniform(-1, 1, 2) * (30 * (1 - d) + 8); turn = r.uniform(0, 180); l = r.choice((1, 1, .55, .75))
        if i % (1, 2, 4)[M.q] == 0: M.brick((a, b, float(high(a, b)) + z[2] * (.28 + .8 * (r.integers(2) if d < .6 else 0))), kind, rot(turn, w[0], w[1]), l, d < .7)
    for k in range(0 if bk else 6):
        t = (.5, 2.6, 4.1, 5.5, 1.5, 3.4)[k]; d = np.array((math.cos(t), math.sin(t), 0)); a, b = cx + d[0] * 14, d[1] * 14; p = np.array((a, b, float(high(a, b)) - 1))
        if k < (6, 3, 0)[M.q]: M.rod([p, p + d * 8 + (0, 0, 5), p + d * 15 + (d[1] * 4, -d[0] * 4, 6 + k % 3), p + d * 20 + (d[1] * 9, -d[0] * 9, 3)])


def heap(kind, end=False):
    """rubble after the break: about 176 x 90 round the wall's middle, thinning out to single pieces, dust between them. end = with a mound over the foot's end at x = +88, where the wall stops in the open"""
    def f(M):
        bk = kind in LAY; r = np.random.default_rng(dict(c=81, s=83, b=85, w=87)[kind]); nx, ny = ((28, 15), (14, 8), (7, 5))[M.q]; X, Y = np.meshgrid(np.linspace(-1, 1, nx + 1), np.linspace(-1, 1, ny + 1), indexing='ij'); e = np.maximum(np.abs(X), np.abs(Y)); rr = np.maximum(np.hypot(X, Y), 1e-6); x, y = X * e / rr, Y * e / rr; th = np.arctan2(y, x); k = .83 + .10 * np.sin(3 * th + 1) + .07 * np.sin(7 * th + 2.2); xx, yy = x * k * 86, y * k * 43; q = np.hypot(x, y)
        Z = 5.2 * np.clip(1 - q ** 1.5, 0, 1) + .9 * np.sin(xx / 6.1) * np.sin(yy / 5.3) * np.clip(1.15 - q, 0, 1) + np.random.default_rng(5).uniform(-.5, .7, q.shape) * np.clip(1.05 - q, 0, 1) - 1.3 * step(.88, 1.0, q); surf = lambda a, b: 5.2 * max(0, 1 - (math.hypot(a / 78, b / 37)) ** 1.5); M.quads(np.stack([xx, yy, Z], -1), np.stack([xx / 72, yy / 72], -1), LAY[kind]['dust'] if bk else 'dust', 70)
        fc, ed, st = ('face_c', 'agg', 'agg') if kind == 'c' else ('bf_' + kind, 'be_' + kind, 'bl_' + kind) if bk else ('rubble', 'core', 'stn'); big = ((0, 6, 38), (-40, -12, 34), (37, -13, 32), (-24, 21, 27), (28, 20, 31), (-62, 10, 25), (62, 8, 23), (4, -25, 26)) if kind == 'c' else ((-6, 8, 28), (-40, -11, 23), (36, -12, 25), (28, 18, 20), (-26, 22, 18), (62, 5, 16))
        for i, (a, b, l) in enumerate(big):
            t = r.uniform(5, 7) if kind == 'c' else r.uniform(7, 9); w = l * r.uniform(.55, .75); R = rot(r.uniform(0, 360)) @ rot(0, r.uniform(-14, 14), 90 + r.uniform(-14, 14)); o = teeth(r, l, w, max(2, round(w / (6 if kind == 'b' else 9)))) if bk else outline(r, l, w, 9); z = min(surf(a, b) + t * .22, 13.2 - t / 2 - l * .13)
            if i < (9, 6, 4)[M.q]: M.slab(o, t, fc if i % 3 or kind != 'c' else 'pl2', ed, R, (a, b, z), .2 if bk else 1.0)
        for i in range(54):
            t, d = r.uniform(0, 6.283), r.random() ** .75; a, b = 86 * d * math.cos(t), 43 * d * math.sin(t); s = r.uniform(3.2, 9.5) * (1.15 - .62 * d); D = np.array((s * r.uniform(1, 1.5), s, s * r.uniform(.55, .8))) * (1.4 if M.q == 2 else 1); m = D.max() * .55; a, b = np.clip(a, -87.5 + m, 87.5 - m), np.clip(b, -45 + m, 45 - m); e, u = int(r.integers(1 << 30)), r.uniform(0, 360)
            if bk and i % 3: continue                                        # of brick fewer lumps, more bricks
            if i % (1, 2, 5)[M.q] == 0: M.lump((a, b, min(surf(a, b) + D[2] * .20, 13.6 - D[2] / 2)), D, e, st, 1 if s > 7 else 0, rot(u), low=-D[2] * .35)
        for i in range(dict(b=64, w=30)[kind] if bk else 0):
            t, d = r.uniform(0, 6.283), r.random() ** .62; a, b = 82 * d * math.cos(t), 40 * d * math.sin(t); z = LAY[kind]['size']; l = r.choice((1, 1, .55, .75)); w = r.uniform(-1, 1, 2) * (26 * (1 - d) + 7); turn = r.uniform(0, 180); on = r.integers(3) if d < .55 else 0; m = z[0] * l * .5 * math.sin(math.radians(abs(w[0]))) + z[1] * .5 * math.sin(math.radians(abs(w[1]))) + z[2] / 2; q = z[0] * .62; a, b = np.clip(a, q - 87.5, 87.5 - q), np.clip(b, q - 45, 45 - q)
            if i % (1, 2, 4)[M.q] == 0: M.brick((a, b, min(surf(a, b) + z[2] * (.22 + .9 * on), 13.7 - m)), kind, rot(turn, w[0], w[1]), l, d < .7)
        for k in range(5):
            a, b, t = r.uniform(-54, 54), r.uniform(-20, 20), r.uniform(0, 6.28); d = np.array((math.cos(t), math.sin(t), 0)); p = np.array((a, b, surf(a, b) + 1))
            if kind == 'c' and k < (5, 3, 0)[M.q]: M.rod([p, p + d * 9 + (0, 0, 3), p + d * 17 + (d[1] * 4, -d[0] * 4, 6), p + d * 23 + (d[1] * 9, -d[0] * 9, 4.0)])
        if end: mound(M, kind)
        M.hulls = []; M.hbox(-70, 70, -32, 32, -2, 3)
    return f


# ================================================================ loose pieces: one material each, under 150 triangles
def chunk_c(k):
    def f(M):
        r = np.random.default_rng(100 + k); l, w, t = ((58, 40, 15), (52, 35, 14), (44, 33, 15), (34, 25, 14), (22, 16, 12))[k - 1]; P = M.slab(outline(r, l, w, (12, 11, 11, 10, 9)[k - 1]), t, ('pl0', 'pl2', 'pl1', 'pl0', 'pl1')[k - 1], 'agg', u=.42 if k == 2 else None)
        if k in (1, 3): [M.rod([(l * .3, y, z), (l * .52, y, z + .5), (l * .52 + 6, y * .3, z + 4 * s), (l * .52 + 9, y * -.4, z + 10 * s)][:4 - M.q], .8, 5) for y, z, s in ((2.5, w * .16, 1), (-2.5, -w * .2, -.6))]
        M.hulls = []; M.hull(P)
    return f


def chunk_s(k):
    def f(M):
        r = np.random.default_rng(120 + k)
        if k < 3:
            l, w, t = ((52, 36, 16), (42, 30, 15))[k - 1]; Q = [M.slab(outline(r, l, w, 11), t, 'stf', 'core', mid=1.6)]
            if M.q == 0: Q.append(M.lump(((l * .34, 1, w * .3), (-l * .36, -1, -w * .2))[k - 1], (18, 17, 13), 130 + 9 * k, 'stn', 1))
        else: Q = [M.lump((0, 0, 0), ((26, 20, 16), (16, 13, 10))[k - 3], 140 + k, 'stn', 1, cuts=13)]
        M.hulls = []; M.hull(*Q)
    return f



def chunk_m(k, i):
    """pieces of the brick walls: two bits of wall, some bricks still in their mortar, two half bricks, a lump"""
    def f(M):
        r = np.random.default_rng(140 + i + 20 * (k == 'w')); br = LAY[k]['size']; bl = 'bl_' + k; b = lambda c, R=None, l=1.0: M.box(c, np.array(br) * (l, 1, 1), bl, bl, R, .3, ppu=13)
        if i < 3: l, w, t = ((46, 34, 16), (38, 27, 13))[i - 1]; Q = [M.slab(teeth(r, l, w, (5, 4)[i - 1] if k == 'b' else 3), t, 'bf_' + k, 'be_' + k, mid=.25)]
        elif i == 3:                                                         # a few bricks still in their mortar
            g = br[2] + .3; n = 0; Q = [np.array([(x, y, z) for x in (-br[0], br[0]) for y in (-br[1], br[1]) for z in (-g * 1.5, g * 1.5)], float)]
            for z, X in ((-1, (-.95, .05, .85)), (0, (-.45, .5)), (1, (-.2,))) if M.q == 0 else ():
                for x in X: n += 1; M.box((x * br[0], r.uniform(-.5, .5), z * g), np.array(br) * ((.96, .8)[n % 3 == 0], (1.9, 1.0)[n % 2], 1), bl, bl, rot(r.uniform(-4, 4)), 0, ppu=13)
            for z, x, l in ((-.5, 0, 2.4), (1, -.2, .96)) if M.q else (): M.box((x * br[0], 0, z * g), np.array(br) * (l, 1.5, 2 if z < 0 else 1), bl, bl, None, 0, ppu=13)
        elif i == 4: b((0, 0, 0), rot(0, 0, 0), .8); b((br[0] * .30, br[1] * .15, br[2] * .95), rot(38, 5), .55); Q = [np.array([(x, y, z) for x in (-br[0] * .45, br[0] * .55) for y in (-br[1] * .5, br[1] * .6) for z in (-br[2] * .5, br[2] * 1.4)], float)]
        else: Q = [M.lump((0, 0, 0), ((15, 12, 9.5), (17, 13, 11))[k == 'w'], 150 + i, bl, 1, cuts=13)]
        M.hulls = []; M.hull(*Q)
    return f


def ball(size, seed, ch, sub, rough=1.3, cuts=7, ang=75):
    def f(M): q = M.lump((0, 0, 0), size, seed, ch, sub, cuts=cuts, ang=ang, rough=rough); M.hulls = []; M.hull(q)
    return f


def wood(k):
    """a piece of a broken board: its ends torn into splinters along the grain"""
    def f(M):
        r = np.random.default_rng(150 + k); l, w, t = ((34, 5.6, 1.4), (27, 6.4, 1.3), (20, 4.2, 1.5), (14, 5.0, 1.2))[k - 1]; X = []; e = min(9, l * .3)
        for s in (1, -1):
            n = (5, 3, 3)[M.q] if k < 4 else (4, 3, 3)[M.q]; v = np.linspace(-1, 1, n + 1) * w / 2 * s
            for i in range(n): X += [(s * (l / 2 - r.uniform(.45, 1.0) * e), v[i]), (s * (l / 2 - (0 if i == n // 2 else r.uniform(0, .5) * e)), v[i] + (v[i + 1] - v[i]) * r.uniform(.35, .75))]
            X.append((s * (l / 2 - .7 * e), v[-1]))
        g = orient(max(polys(Polygon(X).buffer(0)), key=lambda p: p.area)); ch = 'board%d' % (k % 4); x0, z0, x1, z1 = g.bounds
        for s in (-1, 1): M.fill(g, s * t / 2, s, M.fit(ch, x0, x1, z0, z1, 14.0, s))
        E = np.asarray(g.exterior.coords); sp = 'split%d' % (k % 4); q, _, _, W, H = M.CH[sp]
        for a, b in zip(E, E[1:]): du = min(.9, math.dist(a, b) * 15 / W); u0, v0 = r.random() * (1 - du), r.random() * .8; M.quad([(a[0], -t / 2, a[1]), (b[0], -t / 2, b[1]), (b[0], t / 2, b[1]), (a[0], t / 2, a[1])], M.uv(sp, np.array((u0, u0 + du, u0 + du, u0)), np.array((v0, v0, v0 + .1, v0 + .1))), q, ((b - a)[1], 0, -(b - a)[0]))
        M.hulls = []; M.hull([(x, y, z) for x in (-l * .46, l * .46) for y in (-t / 2, t / 2) for z in (-w / 2, w / 2)])
    return f


def stall(kind):
    """slatted crate of the market stalls, the size and frame of the stock one it replaces: x -10.1..10.1, y -18.4..18.1, z -.5..16.4"""
    def f(M):
        r = np.random.default_rng(190 + ord(kind)); A = rot(90); up = rot(0, 0, 90); bev = .18 if kind == 'a' else 0; b = lambda c, s, R, k, v=0.0: M.box(c, s, 'board%d' % k, 'plankend', R, v)
        for x in (-8.3, 8.3):
            for y in (-16.5, 16.2): b((x, y, 7.9), (16.6, 1.9, 1.9), rot(0, 90), 2)
        for s in (-1, 1):
            for z in (2.4, 8.0, 13.6): t, k = r.uniform(-1, 1, 5), r.integers(0, 4, 2); b((s * 9.62, -.15 + t[0] * .1, z + t[1] * .25), (36.3, 4.3, .92), A @ rot(0, t[2] * .4) @ up, int(k[0]), bev); b((t[3] * .1, -.15 + s * 17.75, z + t[4] * .25), (18.2, 4.3, .92), up, int(k[1]), bev)
        if kind == 'a' and M.q < 2 or M.q == 0: [b((x, -.15, .0), (35, 3.9, .9), A, k) for k, x in enumerate((-6.6, -2.2, 2.2, 6.6))]
        else: b((0, -.15, .0), (35, 17.4, .9), A, 1)
        if kind == 'a' and M.q < 2: M.lump((-1.5, 3, .5), (15.5, 27, 6.5), 7, 'snow', 2, cuts=0, ang=80, rough=1.6, low=.0)
        z0 = 10.6; n = (5, 4, 2)[M.q]
        if kind != 'a': X, Y = np.meshgrid(np.linspace(-9.1, 9.1, n), np.linspace(-17.2, 16.9, n + 2), indexing='ij'); M.quads(np.stack([X, Y, np.full(X.shape, z0 - .8 + 1.6 * (M.q == 2))], -1), np.stack([(X + 9.2) / 19, (Y + 17.3) / 35], -1), 'dark' if M.q < 2 else {'b': 'spud', 'c': 'kale'}[kind], 60)
        if kind == 'b' and M.q < 2:
            for i in range((4, 3)[M.q]):
                for j in range((7, 5)[M.q]): s = r.uniform(4.6, 6.0) * (1, 1.3)[M.q]; o = r.uniform(-.2, 1.2) + 1.4 * math.cos(i - 1.5); M.lump(((-6.3, -5.2)[M.q] + i * (4.2, 5.2)[M.q] + r.uniform(-.5, .5), (-14.6, -13.4)[M.q] + j * (4.7, 6.5)[M.q] + r.uniform(-.5, .5) + (i % 2) * .8, z0 + o), (s * 1.25, s, s * .9), int(r.integers(1 << 30)), 'spud', 0, rot(r.uniform(0, 180)), 0, 80, .6, low=-.9 - o)
        if kind == 'c' and M.q < 2:
            for i, (x, y) in enumerate(((-4.5, -12.3), (4.6, -11.4), (-4.7, -2.9), (4.5, -1.6), (-4.3, 6.6), (4.7, 7.6), (0, 12.9), (0, -6.8))[:8 - M.q]): s = r.uniform(8.6, 9.8); M.lump((x, y, z0 + (.8 if i < 6 else 2.6)), (s, s, s * .86), 60 + i, 'kale', 1 + M.q * (i < 4), rot(r.uniform(0, 360)), 0, 80, .9, low=-1.7 if i < 6 else -3.5)
        M.hulls = []; M.hbox(-10.1, 10.1, -18.4, 18.1, -.5, 16.0)
    return f


# ================================================================ twins: the prop itself, broken along its own boards
def read_smd(f, names):
    """triangles, normals, places in the picture and material of an own .smd, in the model's frame"""
    L = open(f).read().split('\n'); i = L.index('triangles') + 1; A, m = [], []
    while L[i] != 'end': m.append(names[L[i]]); A.append([L[i + k].split()[1:9] for k in (1, 2, 3)]); i += 4
    A = np.array(A, float); t = lambda q: np.stack([-q[..., 1], q[..., 0], q[..., 2]], -1); return t(A[..., :3]), t(A[..., 3:6]), np.stack([A[..., 6], 1 - A[..., 7]], -1), np.array(m)


def twin_src(n): a = TWINS[n][0]; r = 'models/coldfront/%s/cf_%s.vmdl' % (a, n); return '%s/%s/addon/%s' % (BASE, a, r), r


def twin_box(n): a = TWINS[n][0]; J = json.load(open('%s/%s/%s.json' % (BASE, a, a))); J = J.get('models', J); return J[next(k for k in (n.split('_', 1)[1], n, 'cf_' + n) if k in J)]


class Own:
    """an original taken apart into its closed parts (boards, posts, balls)"""
    mem = {}

    def __new__(cls, n):
        if n not in cls.mem:
            from scipy.sparse import coo_matrix
            from scipy.sparse.csgraph import connected_components
            o = cls.mem[n] = object.__new__(cls); f, _ = twin_src(n); back = {v: k for k, v in MAT.items()}; o.d = read_smd(f[:-5] + '_lod0.smd', {a[:-5]: back.get(b, '?') for a, b in re.findall(r'from = "([^"]+)"\s+to = "([^"]+)"', open(f, encoding='utf8').read())}); k = np.unique(np.round(o.d[0].reshape(-1, 3) / .02).astype(int), axis=0, return_inverse=True)[1].reshape(-1, 3)
            o.c = connected_components(coo_matrix((np.ones(len(k) * 2), (np.r_[k[:, 0], k[:, 0]], np.r_[k[:, 1], k[:, 2]])), (k.max() + 1,) * 2), False)[1][k[:, 0]]
        return cls.mem[n]

    def part(o, i):
        """i = number of a part, (number, side, seed) = one half of a long board broken in two, or a box ((lo), (hi)): every part with its middle in it"""
        if isinstance(i, int): k = o.c == i; return [q[k] for q in o.d]
        if len(i) == 2: lo, hi = map(np.array, i); k = np.isin(o.c, [p for p in range(o.c.max() + 1) if (lambda P: (lambda q: ((q >= lo) & (q <= hi)).all())((P.min((0, 1)) + P.max((0, 1))) / 2))(o.d[0][o.c == p])]); return [q[k] for q in o.d]
        P, NN, U, S_ = o.part(i[0]); X = P.reshape(-1, 3); c = X.mean(0); d = np.linalg.svd(X - c, full_matrices=False)[2][0]; d = d if d[np.abs(d).argmax()] > 0 else -d; t = (P - c) @ d; ph = np.random.default_rng(i[2]).uniform(0, 6); cut = i[1] * t.max() * .06 + 2.4 * np.sin((P * (1.3, .9, 1.7)).sum(-1) + ph); far = t * i[1] < 0; Q, V = P.copy(), U.copy()
        for j in range(len(P)):                                             # the far corners come back to the break; the picture is cut there, not squeezed
            if far[j].any(): Q[j] = P[j] + np.where(far[j], cut[j] - t[j], 0)[:, None] * d; m = P[j].mean(0); V[j] = U[j].mean(0) + (Q[j] - m) @ np.linalg.lstsq(P[j] - m, U[j] - U[j].mean(0), rcond=1e-3)[0]
        return [Q, NN, V, S_]


def gib(n, g):
    """one piece of a twin, lying where it is in the whole prop: the model's zero stays the prop's, no offset is needed (as in the stock chairs)"""
    def f(M):
        D = [Own(n).part(i) for i in g]; [M.add(P[S_ == s], U[S_ == s], s, NN[S_ == s]) for P, NN, U, S_ in D for s in sorted(set(S_.tolist()))]; Q = np.concatenate([d[0].reshape(-1, 3) for d in D]); c = Q.mean(0); w = np.linalg.svd(Q - c, full_matrices=False)[2][2]; t = np.ptp((Q - c) @ w); Q = Q if t > 1 else np.concatenate([Q + w * (1 - t) / 2, Q - w * (1 - t) / 2]); M.hulls = []; M.hull(Q)
    return f


WB = 'models/generic/winebottle_kit_01/wine_bottle_02_a_breakable/piece_%d'
# twins: (addon, triangles the original must have, health, base, groups of its own parts, further pieces)
TWINS = {
    'lit_crate_a': ('litter', 1022, 35, 'Wooden.Medium', ([5, 6, 7, 10], [3, 4], [18], [28, 43], [45]), ()),
    'lit_crate_b': ('litter', 492, 35, 'Wooden.Medium', ([1, 3], [(2, 1, 1)], [(2, -1, 2)], [4], [5, 7]), ()),
    'lit_crate_c': ('litter', 556, 35, 'Wooden.Medium', ([1, 2, 3, 4, 10], [12, 13, 14, 33], [5, 6, 7, 8, 11], [15, 17, 18, 19, 32], [36, 37, 38, 40, 41, 42, 44, 45, 46]), ()),
    'lit_bottles_a': ('litter', 1632, 5, 'Glass.Small', (), (WB % 3, WB % 5, WB % 8, WB % 9, WB % 5)),
    'yard_fence': ('yard', 1104, 45, 'Wooden.Medium', ([0, 9], [35, 38], [(10, -1, 2), (11, -1, 4), 3, 6, 13], [16, 18, 19, 21, 22, 23], [(10, 1, 1), (11, 1, 3), 25, 28, 29]), ()),
    'yard_sledge_up': ('yard', 512, 30, 'Wooden.Medium', ([0, 2, 3, 4], [18, 15, 16, 17], [5, 6, 9, 11], [7, 13, 14], [12]), ()),
    'yard_snowman': ('yard', 1744, 60, 'Item.Medium', ([0, 1, 2], [6], [12]), ('snow1', 'snow2')),
    'f_pallets': ('feet', 939, 70, 'Wooden.Medium', ([0, 1, 2, 5, 13], [3, 4, 15], [7, 8, 9, 12], [10, 11, 14, 16], [17, 18, 20, 22, 23, 24]), ()),
    'f_board': ('feet', 502, 40, 'Wooden.Medium', ([3, 6], [0], [1], [4, 9], [5]), ())}
GIBS = {'g_%s_%d' % (n, k + 1): (n, g) for n, v in TWINS.items() for k, g in enumerate(v[4])}; SOUND = {'g_yard_snowman_2': 'metal', 'g_f_board_5': 'paper'}

# name: (function, surface, meshes, distances)
wall = lambda n: (wall_m(n[5:]) if n[5:] in BRICK else dict(c=wall_c, s=wall_s)[n[5]](int(n[7:]), int(n[7:]) % 97 + (4 if n[5] == 'c' else 0)), dict(c='concrete', s='rock').get(n[5], 'brick'), 3, (0, 26, 80))
WALLS = ['wall_c_124', 'wall_c_150', *('wall_' + k for k in BRICK)]
STONE = {**{'%s_s' % n: (g('s'), 'rock', 3, (0, 22, 65)) for n, g in (('stump', stump), ('heap', heap))}, **{'chunk_s%d' % k: (chunk_s(k), 'rock', 2, (0, 24)) for k in range(1, 5)}}          # not in the map any more; only when asked for by name
MODELS = {**{k: wall(k) for k in WALLS}, **{'%s_%s' % (n, k): (g(k), s, 3, (0, 22, 65)) for n, g in (('stump', stump), ('heap', heap)) for k, s in (('c', 'concrete'),)}, **{'stump_' + k: (stump_m(k), 'brick', 3, (0, 22, 65)) for k in LAY}, **{'heap_' + k: (heap(k), 'brick', 3, (0, 22, 65)) for k in LAY}, 'heap_be': (heap('b', True), 'brick', 3, (0, 22, 65)), 'heap_ce': (heap('c', True), 'concrete', 3, (0, 22, 65)), **{'chunk_c%d' % k: (chunk_c(k), 'concrete', 2, (0, 24)) for k in range(1, 6)}, **{'chunk_%s%d' % (k, i): (chunk_m(k, i), 'brick', 2, (0, 24)) for k in LAY for i in range(1, 6)},
          **{'wood%d' % k: (wood(k), 'wood', 2, (0, 18)) for k in range(1, 5)}, **{'snow%d' % k: (ball(((25, 21, 17), (18, 15, 13), (10, 9, 8))[k - 1], 170 + k, 'snow', 1), 'snow', 2, (0, 18)) for k in range(1, 4)},
          'spud': (ball((6.4, 5.0, 4.5), 181, 'spud', 1, .6, 0, 80), 'dirt', 2, (0, 10)), 'kale': (ball((9.2, 9.2, 8.0), 182, 'kale', 1, .9, 0, 80), 'foliage', 2, (0, 12)), **{'box_%s' % k: (stall(k), 'wood', 3, (0, 13, 34)) for k in 'abc'}, **{k: (gib(*v), SOUND.get(k, 'wood'), 1, (0,)) for k, v in GIBS.items()}}
LOOSE = ('chunk', 'wood', 'snow', 'spud', 'kale', 'g_')
STEP1 = ['wall_c_124', 'stump_c', 'heap_c', *('chunk_c%d' % k for k in range(1, 6))]


# ================================================================ writing
def prop_data(base, health=None, still=True, dmg=-1.0):
    """the keys of the stock breakables (stone_statue_01_breakable, wood_chair_1), written as in models/glass/build.py"""
    k = ['base = "%s"' % base, 'allowstatic = %s' % ('true' if still else 'false'), 'damage_table = ""', *('"dmg.%s" = %.1f' % (q, dmg) for q in ('bullets', 'club', 'explosive', 'fire')), 'health = %.1f' % (-1 if health is None else health), 'spawn_motion_disabled = false']
    return '\t\t\t{\n\t\t\t\t_class = "GameDataList"\n\t\t\t\tchildren =\n\t\t\t\t[\n\t\t\t\t\t{\n\t\t\t\t\t\t_class = "GenericGameData"\n\t\t\t\t\t\tgame_class = "prop_data"\n\t\t\t\t\t\tgame_keys =\n\t\t\t\t\t\t{\n' + ''.join('\t\t\t\t\t\t\t%s\n' % q for q in k) + '\t\t\t\t\t\t}\n\t\t\t\t\t},\n\t\t\t\t]\n\t\t\t},\n'


def pieces(P):
    """P = [(model, offset, turn, fade time)]"""
    from gibfix import PIECE
    out = ''
    for m, o, a, t in P:
        p = PIECE % (m if '/' in m else '%s/cf_br_%s' % (REL, m)); assert 'collision_group = "debris"' in p
        for x, y in (('offset = [ 0.0, 0.0, 0.0 ]', 'offset = [ %.1f, %.1f, %.1f ]' % tuple(o)), ('offset_rotation = [ 0.0, 0.0, 0.0 ]', 'offset_rotation = [ %.1f, %.1f, %.1f ]' % tuple(a)), ('fadetime = 10.0', 'fadetime = %.1f' % t), ('health_override = 10\n', 'health_override = %d\n' % (10 if '/' in m else 1000))): assert p.count(x) == 1, x; p = p.replace(x, y)
        out += p
    return '\t\t\t{\n\t\t\t\t_class = "BreakPieceList"\n\t\t\t\tchildren =\n\t\t\t\t[\n' + out + '\t\t\t\t]\n\t\t\t},\n'


def told(P, **k): return dict(k, pieces=[(m if '/' in m else 'cf_br_' + m) for m, *_ in P], fade=[p[3] for p in P], collision='debris')


STAY = 7200.0          # skink52, 29 Dec: the wall's chunks lie there for the rest of the round (longer than any round; the next one clears them)


def wall_pieces(n):
    k, h = n.split('_')[1:]; h = int(h); r = np.random.default_rng(h + ord(k)); C = (1, 2, 3, 4, 1, 2, 5, 3) if k == 'c' else (1, 2, 3, 2, 1, 3, 4, 2) if k == 's' else (1, 2, 3, 1, 2, 5, 3, 4); at = ((-56, .82), (2, .80), (58, .78), (-60, .46), (-4, .48), (55, .44), (-28, .17), (30, .18))
    return [('chunk_%s%d' % (k, i), (x + r.uniform(-3, 3), r.uniform(-1, 1), h * z + r.uniform(-2, 2)), (int(r.integers(-10, 11)) * (i > 2), 0, 0), (r.uniform(7.5, 8.5), STAY)[1]) for i, (x, z) in zip(C, at)]


def spread(names, lo, hi, seed):
    """pieces inside a prop's box"""
    r = np.random.default_rng(seed); lo, hi = np.array(lo, float), np.array(hi, float); lo[2] = max(lo[2], 1.0); L = int(np.argmax((hi - lo)[:2])); n = len(names); out = []
    for i in range(n): u = np.full(3, .5) + r.uniform(-.15, .15, 3); u[L] = (i + .5) / n; u[2] = (.35, .65, .5)[i % 3] + r.uniform(-.1, .1); out.append((names[i], lo + (hi - lo) * u, (int(r.integers(-20, 21)), 90 * L + int(r.integers(-15, 16)), int(r.integers(-30, 31))), round(r.uniform(4, 6), 1)))
    return out


def twin_pieces(m):
    v = TWINS[m]; b = twin_box(m); lo, hi = b.get('solid') or (b['min'], b['max']); r = np.random.default_rng(len(m)); P = [('g_%s_%d' % (m, k + 1), (0, 0, 0), (0, 0, 0), round(r.uniform(4.5, 6), 1)) for k in range(len(v[4]))]
    if m == 'lit_bottles_a': return [(n, (x, y, 1.0), (0, 0, 0), 5.0) for n, (x, y) in zip(v[5], ((-12, 4), (-5, 12), (1, 4), (8, 9), (14, 5)))]
    if m == 'yard_snowman': return P + [(n, o, (0, 40 * i, 0), 5.0) for i, (n, o) in enumerate(zip(v[5], ((0, 0, 10), (1, 1, 30))))]
    return P + spread(v[5], lo, hi, sum(map(ord, m)))


def into(t, *blocks): i = t.index('\t\t]\n\t\tmodel_archetype'); return t[:i] + ''.join(blocks) + t[i:]


def plain(t): return re.sub(r'(model_archetype|primary_associated_entity) = "[^"]*"', r'\1 = ""', t)          # as in the stock glass example: neither static nor physics by itself


def smd(path, P, NN, U, S_):
    L = ['version 1', 'nodes', '0 "root" -1', 'end', 'skeleton', 'time 0', '0 0 0 0 0 0 0', 'end', 'triangles']
    for m in MAT:
        for p, n, u in zip(P[S_ == m], NN[S_ == m], U[S_ == m]): L.append('cf_br_' + m); L += ['0 %.3f %.3f %.3f %.4f %.4f %.4f %.5f %.5f' % (p[j][1], -p[j][0], p[j][2], n[j][1], -n[j][0], n[j][2], u[j][0], 1 - u[j][1]) for j in (0, 1, 2)]
    open(path, 'w', newline='\n').write('\n'.join(L + ['end']) + '\n')


TURN = {'wall_s_128': (-1, 1), 'wall_s_150': (-1, -1), 'wall_c_150': (-1, 1)}          # the same picture mirrored, or turned by half a circle: walls that share a picture do not look the same


def mesh(name, q):
    charts(); M = Mesh(q, sum(map(ord, name)) * 3 + 1); (MODELS.get(name) or STONE.get(name) or BESIDE.get(name) or wall(name))[0](M); P, NN, U, S_ = M.done(); ok = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) > 2e-3; P, NN, U, S_ = P[ok], NN[ok], U[ok], S_[ok]; k = np.array((*TURN.get(name, (1, 1)), 1.0)); P, NN = P * k, NN * k; P, NN, U = (P[:, ::-1], NN[:, ::-1], U[:, ::-1]) if k.prod() < 0 else (P, NN, U); assert np.isfinite(P).all() and np.isfinite(NN).all() and np.isfinite(U).all() and set(S_.tolist()) <= set(MAT), name; return P, NN, U, S_, M.hulls


def models(names=()):
    import modelio; d = ADD + '/' + REL; os.makedirs(d, exist_ok=True); j = OUT + '/breaks.json'; J = json.load(open(j)) if os.path.exists(j) and names else {}
    if not names: [os.remove(p + f) for p in (d + '/', d + '/tex/') for f in os.listdir(p) if f.endswith(('.smd', '.vmdl')) or f.startswith('cf_br_face_s')]          # field stone: its picture too
    for m in names or [*MODELS, *TWINS]:
        n = 'cf_br_' + m
        if m in TWINS:
            a, want, hp, base, _, _ = TWINS[m]; t = open(twin_src(m)[0], encoding='utf8').read(); b = twin_box(m); assert b['tris'][0] == want, '%s: the original changed (%s triangles), look at the numbers of its parts again' % (m, b['tris']); P_ = twin_pieces(m)
            open('%s/%s.vmdl' % (d, n), 'w', encoding='utf8', newline='\n').write(into(plain(t), prop_data(base, hp), pieces(P_))); J[n] = dict(tris=b['tris'], min=b['min'], max=b['max'], **told(P_, health=hp, base=base)); print('%-26s twin of %s' % (n, twin_src(m)[1]), b['tris'], len(P_), 'pieces', flush=True); continue
        _, surf, nq, far = MODELS.get(m) or STONE.get(m) or wall(m); tri, ms, used = [], [], set()
        for q in range(nq):
            P, NN, U, S_, H_ = mesh(m, q); tri.append(len(P)); used |= set(S_.tolist()); ms.append('%s_lod%d' % (n, q)); smd('%s/%s.smd' % (d, ms[-1]), P, NN, U, S_)
            if not q: H = [MP.thin(h) for h in H_]; lo, hi = P.min((0, 1)), P.max((0, 1))
        assert len(H) == 1, m; modelio.write_hull_smd('%s/%s_hull0.smd' % (d, n), H); loose = m.startswith(LOOSE); isw = m.startswith('wall'); box = m.startswith('box'); mats = {**MAT, **FLY} if loose else MAT
        t = modelio.vmdl_text(n, REL, ms, [('cf_br_%s.vmat' % s, mats[s]) for s in MAT if s in used], [n + '_hull0'], surface=surf, lod_thresholds=[v / modelio.LOD_SCALE for v in far], **(dict(archetype='physics_prop_model', entity='prop_physics') if loose else dict(archetype='', entity='') if isw or box else {})); J[n] = dict(tris=tri, min=lo.round(1).tolist(), max=hi.round(1).tolist())
        if loose: t = into(t, prop_data('Item.Medium', None, still=False))
        if isw: P_ = wall_pieces(m); t = into(t, prop_data('Stone.Medium', 100000, dmg=0.0), pieces(P_)); J[n].update(told(P_, health=100000, base='Stone.Medium'))
        if box: P_ = spread(['wood2', 'wood3', 'wood4', 'wood3'][:4 if m == 'box_a' else 3], (-7, -12, 3), (7, 12, 13), 5) + [(('spud', 'kale')[m == 'box_c'], o, (0, 50, 0), 5.0) for o in ((-3, -6, 12), (3, 6, 13))[:2 if m != 'box_a' else 0]]; t = into(t, prop_data('Wooden.Medium', 20), pieces(P_)); J[n].update(told(P_, health=20, base='Wooden.Medium'))
        open('%s/%s.vmdl' % (d, n), 'w', encoding='utf8', newline='\n').write(t); print('%-26s %-18s x %6.1f..%-6.1f y %6.1f..%-6.1f z %6.1f..%-6.1f %s' % (n, tri, lo[0], hi[0], lo[1], hi[1], lo[2], hi[2], sorted(used)), flush=True)
        json.dump(J, open(j, 'w'), indent=1)
    json.dump(J, open(j, 'w'), indent=1)


def check():
    J = json.load(open(OUT + '/breaks.json')); d = ADD + '/' + REL; want = ['cf_br_' + k for k in (*MODELS, *TWINS)]; bad = ['%s missing' % k for k in want if k not in J] + ['%s unknown' % k for k in J if k not in want and 'wall' not in k]; seen, stock, size = {}, None, {k: np.sort(np.subtract(v['max'], v['min'])) for k, v in J.items()}

    def at(p):
        nonlocal stock
        if p not in seen:
            seen[p] = next((a for a in STAGED if os.path.exists(a + '/' + p)), None)
            if seen[p] is None:
                import vtexread; stock = stock or vtexread.index(); seen[p] = 'stock' if p + '_c' in stock else None
        return seen[p]
    say = lambda c, s: bad.append(s) if c else None
    for n, v in J.items():
        m = n[6:]; t = v['tris']; x = open('%s/%s.vmdl' % (d, n), encoding='utf8').read(); lo, hi = v['min'], v['max']; say(any(a <= b for a, b in zip(t, t[1:])), '%s: distance meshes not lighter %s' % (n, t)); say(x.count('[') != x.count(']') or x.count('{') != x.count('}'), n + ': brackets'); k = x.count('BreakPieceExternal'); loose = m.startswith(LOOSE); isw = m.startswith('wall')
        for p in set(re.findall(r'"((?:models|materials)/[^"]+\.(?:smd|vmat|vmdl|png))"', x)): say(at(p) is None, '%s: no file %s' % (n, p))
        for p in re.findall(r'filename = "([^"]+_lod\d\.smd)"', x):
            if at(p) not in (None, 'stock'): T = open(at(p) + '/' + p).read(); s = {q for q in T.split('\n')[9:] if q[:1] not in '0123456789-' and q not in ('end', '')}; say(any('from = "%s.vmat"' % q not in x for q in s) or not s, '%s: mesh without material %s' % (p, s)); say('nan' in T, p + ': nan'); say(loose and len(s) > 1, '%s: %d materials' % (p, len(s)))
        for p in set(re.findall(r'"models/coldfront/breaks/(cf_br_\w+)\.vmdl"', x)): say(p not in size or size[p][2] > size[n][2] + .1, '%s: its piece %s is bigger than it or missing' % (n, p))
        say(('"dmg.bullets"' in x) != (loose or bool(k)), n + ': prop data'); say(loose and ('allowstatic = false' not in x or k), n + ': loose piece'); say(bool(k) and 'allowstatic = true' not in x, n + ': allowstatic'); say(x.count('collision_group = "debris"') != k, n + ': collision')
        if isw: h = int(m[7:]); say(max(abs(lo[0]), hi[0]) > HW + .05 or max(-lo[1], hi[1]) > 17.6 or abs(lo[2] + 20) > .3 or not h <= hi[2] <= h + 12, '%s: bounds %s %s' % (n, lo, hi)); say(k != 8, n + ': pieces'); say(x.count('" = 0.0') != 4, n + ': prop data'); say(not 600 <= t[0] <= 3700, '%s: %d triangles' % (n, t[0]))
        if m.startswith('stump'): P = np.array([q.split()[1:4] for q in open('%s/%s_lod0.smd' % (d, n)).read().split('\n') if q.startswith('0 ') and len(q.split()) > 8], float); top = P[np.abs(P[:, 1]) < 78][:, 2].max(); say(top >= 10, '%s: %.1f high in the middle' % (n, top)); say(lo[0] < 1 - HW or hi[0] > HW - 1 or lo[1] < -8 or hi[1] > 8 or hi[2] > 40, '%s: bounds %s %s' % (n, lo, hi))
        e = m in ('heap_be', 'heap_ce')
        if m.startswith('heap'): say(hi[2] > (36 if e else 14.05) or lo[0] < -HW or hi[0] > (152 if e else HW) or lo[1] < -46 or hi[1] > 46, '%s: bounds %s %s' % (n, lo, hi))
        if m.startswith('box'): say(np.abs(np.subtract(lo + hi, (-10.1, -18.4, -.5, 10.1, 18.1, 16.4))).max() > 1.3, '%s: bounds %s %s' % (n, lo, hi)); say(not 400 <= t[0] <= 900, '%s: %d triangles' % (n, t[0]))
        say(loose and t[0] > 150, '%s: %d triangles' % (n, t[0])); say((m in TWINS or m.startswith('box')) and not 3 <= k <= 5, n + ': pieces')
        if m in TWINS: s = open(twin_src(m)[0], encoding='utf8').read(); say(re.findall('filename = .*', s) != re.findall('filename = .*', x), n + ': not the twin of its original')
    for f in os.listdir(d + '/tex'): say(any(s & (s - 1) or s > 2048 for s in Image.open(d + '/tex/' + f).size), f + ': size')
    print('make_breaks check: %d models, %d files named, %d of them stock' % (len(J), len(seen), list(seen.values()).count('stock'))); [print('  ' + b) for b in bad]; print('ok' if not bad else 'NOT ok'); return bool(bad)


# ================================================================ pictures (GPU)
VS = '#version 330\nin vec3 p, n; in vec2 t; uniform mat4 m, o; out vec3 N, W; out vec2 T; void main(){ N = mat3(o) * n; vec4 w = o * vec4(p, 1.); W = w.xyz; T = t; gl_Position = m * w; }'
FS = '''#version 330
in vec3 N, W; in vec2 T; out vec4 o; uniform sampler2D c, b, d, a; uniform int k; uniform mat4 L; void main(){ vec3 n = normalize(N); if(k == 4 && texture(a, T).r < .5) discard; if(k < 3 && !gl_FrontFacing){ o = vec4(1, 0, 1, 1); return; } vec3 q = pow(texture(c, T).rgb, vec3(2.2)); vec3 A = dFdx(W), e = dFdy(W); vec2 u = dFdx(T), v = dFdy(T); float s = u.x * v.y - u.y * v.x;
 if(abs(s) > 1e-12){ vec3 t = normalize((A * v.y - e * u.y) / s), r = normalize((e * u.x - A * v.x) / s); vec3 m = texture(b, T).rgb * 2. - 1.; n = normalize(t * m.x - r * m.y + n * max(m.z, .2)); }
 if(k == 2) q = mix(q, vec3(.65, .69, .73), .92 * clamp((normalize(N).z - .66) / .2, 0., 1.)); vec3 h = (L * vec4(W + normalize(N) * .6, 1.)).xyz * .5 + .5; float g = 0.; for(int i = -1; i < 2; i++) for(int j = -1; j < 2; j++) g += step(h.z - .0008, texture(d, h.xy + vec2(i, j) / 2048.).r) / 9.;
 vec3 l = vec3(1., .95, .88) * .85 * g * max(dot(n, normalize(vec3(.45, .6, .65))), 0.) + mix(vec3(.25, .24, .23), vec3(.60, .64, .70), n.z * .5 + .5); q *= l; o = vec4(pow(q * 1.15 / (1. + .3 * q), vec3(1. / 2.2)), 1.); }'''


class Scene:
    def __init__(self):
        import moderngl; self.gl = moderngl; g = self.g = moderngl.create_standalone_context(require=330); self.pr = g.program(vertex_shader=VS, fragment_shader=FS); self.dp = g.program(vertex_shader='#version 330\nin vec3 p; uniform mat4 m, o; void main(){ gl_Position = m * o * vec4(p, 1.); }', fragment_shader='#version 330\nvoid main(){}'); self.tex, self.mem = {}, {}

    def load(self, s):
        """pictures of a material, by its .vmat text"""
        if s not in self.tex:
            x = vmat_text(s); T = []
            for k, col in (('Color', (128,) * 3), ('Normal', (128, 128, 255)), ('Translucency', (255,) * 3)):
                f = re.search(r'"?Texture%s1?"?\s+"([^"\[]+)"' % k, x); f = f and next((a + '/' + f.group(1) for a in STAGED if os.path.exists(a + '/' + f.group(1))), None); im = Image.open(f).convert('RGB') if f else Image.new('RGB', (4, 4), col); t = self.g.texture(im.size, 3, im.tobytes()); t.build_mipmaps(); t.anisotropy = 8; T.append(t)
            self.tex[s] = T
        return self.tex[s]

    def parts(self, m, q):
        if (m, q) not in self.mem:
            P, NN, U, S_ = Own(m[1:]).d if m[0] == '=' else mesh(m, q)[:4]; self.mem[m, q] = [(s, self.g.buffer(np.concatenate([P[S_ == s].reshape(-1, 3), NN[S_ == s].reshape(-1, 3), U[S_ == s].reshape(-1, 2)], 1).astype('f4').tobytes())) for s in sorted(set(S_.tolist()))]
        return self.mem[m, q]

    def draw(self, items, eye, at, size=(1200, 700), fov=40.0, text=''):
        """items = [(model or =twin, mesh, (x, y, z), yaw)] on snow"""
        g, gl = self.g, self.gl; W, H = size[0] * 2, size[1] * 2; e, c = np.array(eye, float), np.array(at, float)

        def view(e, c): d = unit(c - e); s = unit(np.cross(d, (0, 0, 1.0))); V = np.eye(4); V[0, :3], V[1, :3], V[2, :3] = s, np.cross(s, d), -d; V[:3, 3] = -V[:3, :3] @ e; return V
        a = 1 / math.tan(math.radians(fov) / 2); K = np.zeros((4, 4)); K[0, 0], K[1, 1], K[2, 2], K[2, 3], K[3, 2] = a * H / W, a, -9002 / 8998, -36000 / 8998, -1; O = np.diag((1 / 220, 1 / 220, -1 / 600, 1.0)); O[2, 3] = -1; LM = O @ view(c + unit(np.array((.45, .6, .65))) * 600, c); P = [(s, vb, np.block([[rot(y), np.array(p, float)[:, None]], [np.zeros((1, 3)), np.ones((1, 1))]])) for m, q, p, y in items for s, vb in self.parts(m, q)]
        sh = g.depth_texture((2048, 2048)); sh.compare_func = ''; sf = g.framebuffer(depth_attachment=sh); g.enable(gl.DEPTH_TEST); sf.use(); sf.clear(depth=1.0); self.dp['m'].write(LM.T.astype('f4').tobytes())
        for s, vb, o in P: self.dp['o'].write(o.T.astype('f4').tobytes()); g.vertex_array(self.dp, [(vb, '3f 5x4', 'p')]).render()
        fb = g.framebuffer([g.renderbuffer((W, H), samples=4)], g.depth_renderbuffer((W, H), samples=4)); fin = g.framebuffer([g.renderbuffer((W, H))]); fb.use(); fb.clear(.62, .66, .70, 1., 1.); pr = self.pr; pr['m'].write((K @ view(e, c)).T.astype('f4').tobytes()); pr['L'].write(LM.T.astype('f4').tobytes()); pr['c'], pr['b'], pr['d'], pr['a'] = 0, 1, 2, 3; sh.use(2)
        F = np.array([(x * 2000, y * 2000, 0, 0, 0, 1, x * 8, y * 8) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, -1), (1, 1), (-1, 1))], 'f4')
        for s, vb, o in P + [('snow', g.buffer(F.tobytes()), np.eye(4))]: t = self.load(s); t[0].use(0); t[1].use(1); t[2].use(3); pr['k'] = 2 if s in ('hard', 'wood', 'soft') else 4 if s == 'feet' else 1; pr['o'].write(o.T.astype('f4').tobytes()); g.vertex_array(pr, [(vb, '3f 3f 2f', 'p', 'n', 't')]).render()
        g.copy_framebuffer(fin, fb); im = Image.frombytes('RGB', (W, H), fin.read(components=3)).transpose(Image.FLIP_TOP_BOTTOM).resize(size, Image.LANCZOS); ImageDraw.Draw(im).text((6, 4), text, fill=(150, 10, 10)); [x.release() for x in (fb, fin, sf, sh)]; return im



def neighbour(n):
    """only for the pictures: the wall of the map on both sides of a brick section as town_walls.wall_run builds it (core, coping, foot, pier at the end)"""
    W = BRICK[n]; h, L = W['h'], LAY[n[0]]

    def f(M):
        C = Courses(W, n[0]); uv = (C.uv(h), L['mat']); c = M.fit(W['cope'], 0, 1, 0, 1, u=0, v=0); p = M.fit('plinth', 0, 1, 0, 1, u=0, v=0)
        for e in (-1, 1):
            for x0, x1, y, z, u in ((88, 260, 9, h, uv), (87.6, 260, 11.5, 12, p), (87, 107, 13, h + 27, uv)):
                for s in (1, -1): M.fill(rect(*sorted((e * x0, e * x1))[:1], -20, sorted((e * x0, e * x1))[1], z), s * y, s, u)
                for x, o in ((x0, -1), (x1, 1)): M.quad([(e * x, -y, -20), (e * x, y, -20), (e * x, y, z), (e * x, -y, z)], [(v / L['rep'], -w / L['rep']) for v, w in ((-y, -20), (y, -20), (y, z), (-y, z))], u[1], (e * o, 0, 0))
                M.quad([(e * x0, -y, z), (e * x1, -y, z), (e * x1, y, z), (e * x0, y, z)], [(0, 0), (1, 0), (1, .1), (0, .1)], u[1], (0, 0, 1))
            S_ = [(12, h - 1), (12, h + 3), (0, h + 7), (-12, h + 3), (-12, h - 1), (12, h - 1)]; M.loft(sorted((e * 107, e * 262)), [S_] * 2, W['cope']); M.loft(sorted((e * 107, e * 262)), [[(11.6, h + 2.6), (9, h + 5.4), (0, h + 8.6), (-9, h + 5.4), (-11.6, h + 2.6)]] * 2, 'snow')
    return f


BESIDE = {'beside_' + n: (neighbour(n), 'brick', 1, (0,)) for n in BRICK}


def look(names=()):
    V = Scene(); d = OUT + '/look'; os.makedirs(d, exist_ok=True)

    def grid(f, ims, n=2): w, h = ims[0].size; o = Image.new('RGB', (w * n, h * math.ceil(len(ims) / n))); [o.paste(im, (k % n * w, k // n * h)) for k, im in enumerate(ims)]; o.save('%s/%s.jpg' % (d, f), quality=90); print('%s/%s.jpg' % (d, f), flush=True)
    one = lambda n, q=0, s=1, dist=290: V.draw([(n, q, (0, 0, 0), 0)], (80 * s, dist * s, 78), (0, 0, 62), (1000, 720), text='%s mesh %d from %s y' % (n, q, '+' if s > 0 else '-')); st = ['wall_s_110', 'wall_s_128', 'wall_s_150']; bw = ['wall_' + k for k in BRICK]

    def apart(n):
        """the twin, and its own pieces blown away from its middle"""
        b = twin_box(n); lo, hi = np.array(b['min'], float), np.array(b['max'], float); c = (lo + hi) / 2; r = np.linalg.norm(hi - lo); I = []
        for m, o, a, _ in twin_pieces(n):
            if '/' not in m: P = mesh(m, 0)[0]; v = (P.min((0, 1)) + P.max((0, 1))) / 2 + o - c; I.append((m, 0, np.array(o) + v * 1.1 + (0, 0, 6 + max(0, -lo[2])), 0))
        e = lambda k: c + np.array((.45, 1.0 if TWINS[n][0] != 'yard' else -1.0, .55)) * r * k; return [V.draw([('=' + n, 0, (0, 0, 0), 0)], e(1.25), c, (800, 560), text=n), V.draw(I, e(2.1), c + (0, 0, 8), (800, 560), text='%s: its %d pieces' % (n, len(I)))]
    in_wall = lambda n, eye, at, fov, size=(1200, 640), q=0: V.draw([(n, q, (0, 0, 0), 0), ('beside_' + n[5:], 0, (0, 0, 0), 0)], eye, at, size, fov, '%s between its neighbours, from %s y' % (n, '+' if eye[1] > 0 else '-'))
    P = {'walls_b': lambda: [in_wall(n, (60 * s, 330 * s, 78), (0, 0, 66), 44) for n in bw for s in (1, -1)], 'walls_b_near': lambda: [V.draw([(n, 0, (0, 0, 0), 0), ('beside_' + n[5:], 0, (0, 0, 0), 0)], (18 * s, 118 * s, 64), (0, 0, BRICK[n[5:]]['h'] - 52), (1100, 800), 62, n) for n in bw for s in (1, -1)],
         'walls_b_far': lambda: [one(n, q, 1, 330) for n in bw for q in (1, 2)], 'walls_b_800': lambda: [in_wall(n, (150 * s, 790 * s, 64), (0, 0, 60), 26, (900, 480), 1) for n in bw for s in (1, -1)], 'joint': lambda: [in_wall(n, (e * 60, 105, 64), (e * 92, 0, 66), 50, (900, 800)) for n in bw for e in (1, -1)],
         'wall_c': lambda: [one('wall_c_124', 0, 1), one('wall_c_124', 0, -1), one('wall_c_124', 1, 1), one('wall_c_124', 2, 1), one('wall_c_150', 0, 1, 330), one('wall_c_150', 0, -1, 330)], 'walls_s': lambda: [one(n, 0, s, 330) for n in st for s in (1, -1)], 'walls_s_far': lambda: [one(n, q, 1, 330) for n in ('wall_s_128', 'wall_s_150') for q in (1, 2)],
         'far800': lambda: [V.draw([(n, 1, (0, 0, 0), 0)], (150 * s, 790 * s, 64), (0, 0, 60), (900, 520), 22, '%s from 800 u' % n) for n in ('wall_c_124', 'wall_c_150') for s in (1, -1)], 'near': lambda: [V.draw([(n, 0, (0, 0, 0), 0)], (20 * s, 115 * s, 64), (-14, 0, 66 if s > 0 else 50), (900, 720), 60, n) for n in ('wall_c_124',) for s in (1, -1)],
         **{'broken_' + k: (lambda k: lambda: [V.draw([('stump_' + k, q, (0, 0, 0), 0), ('heap_' + k, q, (0, 0, 0), 0)], e, (0, 0, 4), (1000, 640), 45, 'stump + heap %s mesh %d' % (k, q)) for q, e in ((0, (70, 170, 90)), (0, (-170, -70, 50)), (1, (70, 170, 90)), (2, (70, 170, 90)))])(k) for k in 'cbws'}, **{'end_' + k: (lambda k: lambda: [V.draw([('stump_' + k, q, (0, 0, 0), 0), ('heap_' + k + 'e', q, (0, 0, 0), 0)], e, (70, 0, 6), (1000, 640), 45, 'free end %s mesh %d' % (k, q)) for q, e in ((0, (150, 190, 70)), (0, (230, -90, 60)), (0, (-40, -170, 64)), (1, (150, 190, 70)))])(k) for k in 'cb'},
         **{'chunks_' + c: (lambda c, n: lambda: [V.draw([('chunk_%s%d' % (c, i), q, ((i - (n + 1) / 2) * 58, 0, 20), 25) for i in range(1, n + 1)], (0, 230, 110), (0, 0, 14), (1300, 520), 42, 'chunks mesh %d' % q) for q in (0, 1)])(c, n) for c, n in (('c', 5), ('b', 5), ('w', 5), ('s', 4))},
         'wood_snow': lambda: [V.draw([*(('wood%d' % i, q, ((i - 2.5) * 26, -10, 6), 20) for i in range(1, 5)), *(('snow%d' % i, q, ((i - 2) * 24, 16, 6), 0) for i in range(1, 4)), ('spud', q, (44, 16, 3), 0), ('kale', q, (-46, 16, 4), 0)], (0, 80, 50), (0, 0, 4), (1200, 640), 46, 'wood, snow, potato, cabbage, mesh %d' % q) for q in (0, 1)],
         'boxes': lambda: [V.draw([('box_' + k, q, ((i - 1) * 30, 0, .5), 0) for i, k in enumerate('abc')], (30, 66, 52), (0, 0, 6), (1200, 640), 46, 'boxes mesh %d' % q) for q in (0, 1, 2)], 'twins': lambda: [im for n in TWINS if TWINS[n][4] for im in apart(n)]}
    for k in names or [k for k in P if not k.endswith('_s') and '_s_' not in k]: grid(k, P[k]())


def main():
    a = sys.argv[1:] or ['all']; n = [x.replace('cf_br_', '') for x in a[1:]]; n = STEP1 if n == ['step1'] else n
    if a[0] in ('all', 'sheet'): sheet()
    if a[0] in ('all', 'sheet', 'bake'): [Damage(k).bake() for k in (n if a[0] == 'bake' and n else ['c', *BRICK])]
    if a[0] in ('all', 'models'): models(n)
    if a[0] == 'look': look(n)
    if a[0] in ('all', 'check') or a == ['models']: return check()


if __name__ == '__main__': sys.exit(main())
