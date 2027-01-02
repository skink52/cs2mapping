"""shots.py: the review pictures. python shots.py <picture> [draft]. AI-generated (Claude) for skink52."""
import math, os, sys
import numpy as np
import scene as S, edges as E
from gtex import *
R = os.path.join(S.HERE, 'renders'); DRAFT = 'draft' in sys.argv; KW = dict(res=(960, 540), spp=20) if DRAFT else dict(res=(1440, 810), spp=44)


def field(seed_, n, lo, hi, size):
    """paint noise as the map would hold it: one value every 32 u, mean 0, spread 1"""
    t = T(size, n, 'paint%d' % seed_); return t.noise('p', lo, hi, 1.1)[::-1]


def strip(st, mats): V, F, U, K = st; return S.mesh(V, F, [[(u * 128, -v * 128) for u, v in f] for f in U], [mats])           # the engine counts v downwards, Blender upwards


def market_paint(wet, size=1024, n=32, x0=-512, y0=-200):
    """x salt, y silt, z wet: dirt and water gather at the gutter (y = 0) and in low places"""
    x = np.linspace(x0, x0 + size, n)[None].repeat(n, 0); y = np.linspace(y0, y0 + size, n)[:, None].repeat(n, 1); a, b = field(1, n, 60, 400, size), field(2, n, 60, 300, size); edge = np.exp(-np.maximum(y - 24, 0) / 60)
    return np.stack([sat(.15 + .25 * a), np.minimum(sat(.08 + .20 * b + .37 * edge), .45), sat(wet * (.62 + .34 * field(3, n, 60, 500, size) + .5 * edge))], -1), (x0, y0, size)


def market(light='overcast', wet=0.0, yaw=235):
    S.reset(light, yaw); P, ar = market_paint(wet); S.plane(-512, 24, 512, 824, S.ground_mat('cf_g_fan', P, ar)); ln = [(-512, 0), (512, 0)]
    strip(E.gutter(ln, row=1), S.ground_mat('cf_g_gutter', P, ar)); strip(E.kerb(ln, row=0), S.ground_mat('cf_g_kerb', P * np.array([0, 0, .5]), ar)); S.plane(-512, -70, 512, -11.5, S.ground_mat('cf_g_alley', P * np.array([0, .8, .8]), ar), z=7.76)
    S.box(-512, -90, -4, 512, -60, 26, S.flat('#6f6a60')); S.box(-512, -96, 26, 512, -64, 300, S.flat('#c9c1b2')); S.box(-520, 810, 0, 520, 830, 260, S.flat('#b9b2a3')); S.man(-60, 330); S.man(70, 250, '#86765a', yaw=.6)


def sheet(key, b, m):
    import place
    if 'slab' in key or 'base' in key: V, F, U, B = place.slab_sheet(*b, cut=2); S.mesh(V, F, [[(u * 300, -v * 300) for u, v in f] for f in U], [m], broken=B)
    else: S.plane(*b, m)


def tile(name, light='overcast', n=8, wet=0.0, **k): S.reset(light, 235); sheet(name, (-2048, -2048, 2048, 2048), S.ground_mat(name, k.get('paint'), k.get('area'), wet, xattr=name.startswith('cf_g_slab'))); return S


def paint4k(f, n=128):
    """paint over 4,096 u from a function of x, y (one value every 32 u)"""
    q = (np.arange(n) + .5) * 4096 / n - 2048; x, y = np.meshgrid(q, q); return np.stack([np.broadcast_to(sat(v), x.shape) for v in f(x, y)], -1).astype(np.float32), (-2048, -2048, 4096)


AIR = dict(eye=(0, -700, 3200), at=(0, 0, 0), fov=40)
def ov_mat(part):
    import bpy
    n = 'ov_' + part
    if n in bpy.data.materials: return bpy.data.materials[n]
    m = bpy.data.materials.new(n); g = S.G(m); t = g.n('UVMap'); t.uv_map = 'uv'; g.nt.links.new(g.tex('%s/%s_color.png' % (S.TEX, part), t.outputs[0], False), g.b.inputs['Base Color']); g.nt.links.new(g.tex('%s/%s_mask.png' % (S.TEX, part), t.outputs[0]), g.b.inputs['Alpha']); g.b.inputs['Roughness'].default_value = .8 if 'puddle' not in part else .06; g.b.inputs['Specular IOR Level'].default_value = .3; return m


def overlay(part, line, width, side='middle', repeat=128, lift=.75, z=None):
    """an overlay along a line, as the generator would lay it"""
    import place as PL; line = [tuple(p[:2]) for p in line]; s = PL._cum(line); a, b = dict(middle=(-width / 2, width / 2), left=(0, width), right=(0, -width))[side]; A, B = PL._off(line, a), PL._off(line, b); h = z or (lambda x, y: 0.0); V = [(x, y, h(x, y) + lift) for x, y in A + B]; n = len(line)
    S.mesh(V, [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)], [[(s[i] / repeat, 0), (s[i + 1] / repeat, 0), (s[i + 1] / repeat, 1), (s[i] / repeat, 1)] for i in range(n - 1)], [ov_mat(part)])


def single(o, z=None):
    import place as PL; q = PL._rect(o['pos'], [v * o['scale'] for v in o['size']], o['yaw']); h = z or (lambda x, y: 0.0); S.mesh([(x, y, h(x, y) + o['lift']) for x, y in q], [(0, 1, 2, 3)], [[(0, 0), (1, 0), (1, 1), (0, 1)]], [ov_mat(o['part'])])


SHOTS = {}
def shot(f): SHOTS[f.__name__] = f; return f
EYE = dict(eye=(-150, 40, 64), at=(-20, 190, 14))
@shot
def fan_dry(): market('overcast', 0); S.shot(R + '/fan_eye_dry.jpg', **EYE, **KW)
@shot
def fan_wet(): market('overcast', 1); S.shot(R + '/fan_eye_wet.jpg', **EYE, **KW)
@shot
def fan_low(): market('low', .35, 25); S.shot(R + '/fan_eye_low_sun.jpg', (-150, 60, 64), (20, 190, 10), **KW)
@shot
def fan_gutter(): market('overcast', .7); S.shot(R + '/fan_gutter.jpg', (-60, 62, 54), (10, 4, 0), 62, **KW)

@shot
def fan_air():
    a, b, c = (field(i, 128, *w, 4096) for i, w in ((1, (80, 700)), (2, (80, 500)), (3, (150, 900)))); P, ar = paint4k(lambda x, y: (.15 + .25 * a, .08 + .20 * b, .30 + .3 * c)); tile('cf_g_fan', paint=P, area=ar); [S.man(x, y) for x, y in ((-300, 0), (-260, 40), (200, -200))]; S.shot(R + '/fan_air.jpg', **AIR, **KW)


def road(key, paint, light, wet=0, half=170, uvf=None, step=64, men=((-40, 420), (70, 300)), yaw=235):
    """a straight road along y, 340 u wide, meadow or silt beside it"""
    S.reset(light, yaw); P, ar = paint4k(paint); m = S.ground_mat(key, P, ar, xattr=key.startswith('cf_g_slab')); import place
    if key.startswith('cf_g_slab'): V, F, U, B = place.slab_sheet(-450, -300, 450, 2100); S.mesh(V, F, [[(u * 300, -v * 300) for u, v in f] for f in U], [m], broken=B)
    else: S.plane(-half, -300, half, 2100, m, uv=uvf or (lambda x, y: (x, y)))
    S.box(-900, 2100, 0, 900, 2140, 200, S.flat('#8f8a7c')); [S.man(x, y, c) for (x, y), c in zip(men, ('#6a6b4c', '#86765a'))]


WHEEL = lambda x, w=20: np.exp(-((np.abs(x) - 56) / w) ** 2)
def _p(i, lo, hi): return field(i, 128, lo, hi, 4096)
SLAB = lambda wet: lambda x, y: (0 * x, .05 + .20 * _p(5, 80, 500) + .45 * WHEEL(x, 24), wet * (.85 + .3 * _p(6, 100, 600)))
ASPH = lambda wet: lambda x, y: (.34 + .45 * _p(7, 90, 700) + .25 * WHEEL(x), np.minimum(.02 + .12 * _p(8, 80, 400) + .35 * WHEEL(x) + .45 * ss(110, 180, np.abs(x)), .45), wet * (.62 + .45 * _p(9, 100, 500) + .3 * WHEEL(x)))
@shot
def slab_dry(): road('cf_g_slab', SLAB(0), 'overcast'); S.shot(R + '/slab_eye_dry.jpg', (-70, -20, 64), (0, 160, 10), **KW)
@shot
def slab_wet(): road('cf_g_slab', SLAB(1), 'overcast'); S.shot(R + '/slab_eye_wet.jpg', (-70, -20, 64), (0, 160, 10), **KW)
@shot
def slab_low(): road('cf_g_slab', SLAB(.3), 'low', yaw=60); S.shot(R + '/slab_eye_low_sun.jpg', (-70, -20, 64), (0, 160, 10), **KW)
@shot
def asph_dry(): road('cf_g_asphalt', ASPH(0), 'overcast'); S.shot(R + '/asphalt_eye_dry.jpg', (-70, -20, 64), (0, 160, 10), **KW)
@shot
def asph_wet(): road('cf_g_asphalt', ASPH(1), 'overcast'); S.shot(R + '/asphalt_eye_wet.jpg', (-70, -20, 64), (0, 160, 10), **KW)
@shot
def asph_low(): road('cf_g_asphalt', ASPH(.3), 'low', yaw=60); S.shot(R + '/asphalt_eye_low_sun.jpg', (-70, -20, 64), (0, 160, 10), **KW)


def dress(key):
    """what place.py lays on such ground"""
    if key == 'cf_g_sett_patch': single(dict(part='cf_d_patch_a', pos=(48, 176, 0), yaw=0, scale=1, size=(128, 128), lift=.75))
    if key in ('cf_g_dirt', 'cf_g_slab', 'cf_g_asphalt', 'cf_g_sett'):
        for sd in (-1, 1): overlay(('cf_d_track' if sd > 0 else 'cf_d_track_old') if key == 'cf_g_dirt' else ('cf_d_track_hard' if sd > 0 else 'cf_d_track_old'), [(sd * 56, y) for y in range(-240 if sd > 0 else 40, 1500, 48)], 32, repeat=256, lift=1.35)


def land(key, paint, light, wet=0, yaw=235, extra=None):
    S.reset(light, yaw); P, ar = paint4k(paint); sheet(key, (-2000, -400, 2000, 3600), S.ground_mat(key, P, ar, xattr=key.startswith('cf_g_slab'))); S.box(-2000, 3600, 0, 2000, 3650, 260, S.flat('#4a5040')); [S.man(x, y, c) for x, y, c in ((-46, 150, '#6a6b4c'), (60, 260, '#86765a'))]
    dress(key)


LAND = dict(
    field=('cf_g_field', lambda w: lambda x, y: (.45 + .5 * _p(11, 120, 800), .0 + .3 * _p(12, 90, 500), w * (.55 + .5 * _p(13, 100, 600)))),
    dirt=('cf_g_dirt', lambda w: lambda x, y: (1.15 - np.abs(x) / 130 + .3 * _p(14, 60, 300) - .75 * np.exp(-(x / 22) ** 2), .9 * WHEEL(x, 24) + .2 * _p(15, 60, 300), np.maximum(.55 * WHEEL(x, 24), w * (.4 + .6 * WHEEL(x, 26))))),
    mud=('cf_g_mud', lambda w: lambda x, y: (.70 + .35 * _p(16, 80, 500), .0 + .25 * _p(17, 80, 300), w * (.7 + .4 * _p(18, 80, 400)))),
    plough=('cf_g_plough', lambda w: lambda x, y: (ss(-130, -70, x + 14 * _p(47, 60, 200)), 0 * x, w * (.4 + .3 * _p(19, 100, 600)))),
    yard=('cf_g_yard', lambda w: lambda x, y: (.98 - .35 * ss(.6, 1.6, _p(20, 90, 500)), .02 + .30 * _p(21, 70, 400), w * (.5 + .5 * _p(22, 90, 500)))),
    ballast=('cf_g_ballast', lambda w: lambda x, y: (.35 + .45 * _p(23, 70, 400), .12 + .45 * _p(24, 100, 600), w * (.4 + .4 * _p(25, 90, 500)))),
    gravel=('cf_g_gravel', lambda w: lambda x, y: (.16 + .16 * _p(26, 80, 400) + .35 * WHEEL(x % 600 - 300, 24), .9 * ss(.15, .50, .42 * ss(110, 190, np.abs(x % 600 - 300)) + .40 * np.exp(-((x % 600 - 300) / 22) ** 2) + .14 * _p(27, 80, 500)), w * (.5 + .4 * _p(28, 90, 500)))),
    salt=('cf_g_salt', lambda w: lambda x, y: (.42 + .25 * _p(29, 90, 600), .1 + .3 * _p(30, 80, 400), w * (.4 + .4 * _p(31, 90, 500)))),
    bed=('cf_g_bed', lambda w: lambda x, y: (.2 + .4 * _p(32, 80, 400), .05 + .25 * _p(33, 80, 400), w * .9 + 0 * x)),
    slab_e=('cf_g_slab_e', lambda w: lambda x, y: (0 * x, .16 + .34 * _p(35, 60, 400), w * (.8 + .3 * _p(36, 90, 500)))),
    patch=('cf_g_sett_patch', lambda w: lambda x, y: (np.where((np.abs(x - 48) < 40) & (np.abs(y - 176) < 40), 1, 0), .02 + .14 * _p(37, 60, 300), w * (.5 + .4 * _p(38, 90, 500)))),
    base=('cf_g_base', lambda w: lambda x, y: (.45 + .28 * _p(39, 90, 600), .1 + .3 * _p(40, 60, 400), w * (.8 + .3 * _p(41, 90, 500)))),
    sett=('cf_g_sett', lambda w: lambda x, y: (.10 + .85 * WHEEL(x, 26) + .2 * _p(42, 80, 400), np.minimum(.02 + .12 * _p(43, 60, 400) + .38 * WHEEL(x, 24) + .45 * ss(110, 170, np.abs(x)), .45), w * (.5 + .45 * _p(44, 90, 500) + .2 * WHEEL(x, 26)))),
)
LAND.update(slab=('cf_g_slab', SLAB), asphalt=('cf_g_asphalt', lambda w: lambda x, y: (.34 + .45 * _p(7, 90, 700) + .25 * WHEEL(x), np.minimum(.12 * _p(8, 80, 400) + .35 * WHEEL(x), .45), w * (.62 + .45 * _p(9, 100, 500) + .3 * WHEEL(x)))), fan=('cf_g_fan', lambda w: lambda x, y: (.15 + .25 * _p(1, 80, 700), np.minimum(.08 + .20 * _p(2, 80, 500), .45), w * (.62 + .34 * _p(3, 100, 600)))), alley=('cf_g_alley', lambda w: lambda x, y: (0 * x, .15 + .3 * _p(45, 60, 300), w * (.6 + .4 * _p(46, 80, 400)))))
def view(name, mode, w=None):
    k, f = LAND[name]
    if mode == 'air': P, ar = paint4k(f(.35)); tile(k, paint=P, area=ar); dress(k); [S.man(x, y, c) for x, y, c in ((-300, 0, '#6a6b4c'), (-260, 40, '#6a6b4c'), (200, -200, '#86765a'))]; S.shot('%s/%s_air.jpg' % (R, name), **AIR, **KW); return
    land(k, f(dict(dry=0, wet=1, low=.3)[mode]), 'low' if mode == 'low' else 'overcast', yaw=50 if mode == 'low' else 235); S.shot('%s/%s_eye_%s.jpg' % (R, name, dict(low='low_sun').get(mode, mode)), (-40, -10, 64), (4, 130, 12), **KW)


@shot
def street():
    """the ring road: sett worn by tracks, kerbs, gutter, tracks, puddles, leaves"""
    import place as PL; k, f = LAND['sett']; S.reset('overcast', 235); P, ar = paint4k(f(.75)); PD = [dict(part='cf_d_puddle_b', pos=(-56, 250, 0), yaw=90, scale=1.0, size=(128, 64), lift=1.95), dict(part='cf_d_puddle_b', pos=(56, 620, 0), yaw=90, scale=1.2, size=(128, 64), lift=1.95)]; q = (np.arange(128) + .5) * 32 - 2048
    for o in PD: single(o)
    for iy, yy in enumerate(q):
        for ix, xx in enumerate(q):
            if abs(xx) < 200 and 0 < yy < 900: P[iy, ix, 2] = max(P[iy, ix, 2], PL.wet_at(xx, yy, PD))
    S.plane(-146, -300, 146, 2600, S.ground_mat(k, P, ar), uv=lambda x, y: (x, y)); gm, km, am = S.ground_mat('cf_g_gutter', P, ar), S.ground_mat('cf_g_kerb', P * np.array([0, 0, .6]), ar), S.ground_mat('cf_g_alley', P * np.array([0, .5, .8]), ar)
    for sd in (-1, 1):
        ln = [(170 * sd, y) for y in ((-300, 2600) if sd > 0 else (2600, -300))]; strip(E.gutter(ln, row=1 + sd), gm); strip(E.kerb(ln, row=(sd + 1) // 2), km); S.plane(*sorted((sd * 182, sd * 260))[:1], -300, sorted((sd * 182, sd * 260))[1], 2600, am, z=7.8)
        for i, (y0, y1, c, h) in enumerate(((-300, 260, '#c9c1b2', 280), (264, 640, '#a8a08f', 330), (644, 1100, '#cfc6b4', 260), (1104, 1700, '#b3a999', 310), (1704, 2600, '#c4bba9', 290))): S.box(*(sorted((sd * 260, sd * 420))[0], y0, 0), sorted((sd * 260, sd * 420))[1], y1, h, S.flat(c)); S.box(sorted((sd * 257, sd * 262))[0], y0, 0, sorted((sd * 257, sd * 262))[1], y1, 26, S.flat('#5f5a52'))
        overlay('cf_d_track_hard' if sd > 0 else 'cf_d_track_old', [(sd * 56, y) for y in range(-200, 1400, 48)], 32, repeat=256, lift=1.35); overlay('cf_d_gutter', [(169 * sd, y) for y in (range(-300, 2600, 64) if sd > 0 else range(2600, -300, -64))], 32, 'left', 256, 1.35); overlay('cf_d_kerbstain', [(256 * sd, y) for y in (range(-300, 2600, 64) if sd > 0 else range(2600, -300, -64))], 16, 'left', 256, 8.5)
    overlay('cf_d_scrape', [(20 + 60 * math.sin(a), 120 + 90 * a) for a in np.linspace(-1.2, 1.6, 12)], 32, lift=1.4); single(dict(part='cf_d_oil_a', pos=(-12, 90, 0), yaw=30, scale=1, size=(64, 64), lift=1.4)); S.man(-110, 230); S.man(90, 420, '#86765a'); S.shot(R + '/street_worn.jpg', (-60, -60, 64), (10, 130, 6), **KW)


def board(name):
    """four pictures of one material: dry, wet, low sun, from the gunship's height"""
    import cv2; global KW, R
    KW = dict(res=(960, 540), spp=28); keep, R = R, os.path.join(S.HERE, 'out', 'boards'); q = []
    for mode, f in (('dry', 'eye_dry'), ('wet', 'eye_wet'), ('low', 'eye_low_sun'), ('air', 'air')):
        view(name, mode); a = cv2.imread('%s/%s_%s.jpg' % (R, name, f)); a[510:, :] = (a[510:, :] * .35).astype(np.uint8); cv2.putText(a, dict(dry='dry, eye height 64 u', wet='wet', low='low sun, damp', air='from 3,200 u, field of view 40')[mode], (12, 528), cv2.FONT_HERSHEY_SIMPLEX, .55, (255, 255, 255), 1, cv2.LINE_AA); q.append(a)
    R = keep; cv2.imwrite('%s/board_%s.jpg' % (R, name), cv2.vconcat([cv2.hconcat(q[:2]), cv2.hconcat(q[2:])]), [cv2.IMWRITE_JPEG_QUALITY, 85])


if __name__ == '__main__':
    for k in sys.argv[1:]:
        if k in SHOTS: SHOTS[k]()
        elif k.startswith('board:'): board(k[6:])
        elif ':' in k: view(*k.split(':'))
