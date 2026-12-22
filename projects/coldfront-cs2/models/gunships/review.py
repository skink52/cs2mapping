"""Review sheets (needs numba): python review.py [w|e|both] [sheet ...] [--draft]. Reads cache/ written by build.py, writes renders/."""
import sys, os, pickle, copy
import gs_air, numpy as np, geo, gs_view as V
from build import CACHE, HERE, AIR, EYE, GUNNAME, PORT_ORDER, WR
R = os.path.join(HERE, 'renders'); _c = {}; SUN = (.35, .55, .60)


def load(s, w):
    if (s, w) not in _c: _c[s, w] = pickle.load(open(os.path.join(CACHE, '%s_%s.pkl' % (s, w)), 'rb'))
    return _c[s, w]


def tex(r, j=0, key='tex'):
    k = '_view%s%d' % (key, j)
    if k not in r:
        B = r[key]; r[k] = {q: B[q] for q in ('color', 'rough', 'metal', 'normal', 'ao', 'alpha_blend') if q in B}
        if j: r[k].update({q: B[q + str(j)] for q in ('color', 'rough', 'metal')})
    return r[k]


def piece(r, n, l=0, tags=(), only=None, skin=0, Rm=None, t=(0, 0, 0), key='tex'):
    m = copy.copy(r['models'][n][0][l]); keep = ~np.isin(m.G, tags) if only is None else np.isin(m.G, only); m.F = m.F[keep]
    if Rm is not None: m.V = m.V @ np.asarray(Rm).T; m.N = m.N @ np.asarray(Rm).T
    m.V = m.V + np.asarray(t, float); return m, r['uv'][n][l], tex(r, skin, key)


def craft(s, l=0, skin=0, spin=True, lost=False, station=False, gun=(0, 0)):
    b, p = load(s, 'body'), load(s, 'parts'); A = AIR[s]; out = [piece(b, 'body', l, ('wing_l',) if lost else ('stub_l',), skin=skin)]; disc = []
    for i, c in enumerate(A.INFO['props']):
        q = geo.rot('x', 20 + 31 * i); out.append(piece(p, 'prop', l, ('disc', 'blades') if spin else ('disc',), Rm=q, t=c))
        if spin: disc.append(piece(p, 'prop', l, only=('disc',), Rm=q, t=c, key='disc'))
    for k in PORT_ORDER: out.append(piece(p, GUNNAME[k], l, Rm=geo.rot('z', 90 + gun[0]) @ geo.rot('y', gun[1]), t=A.INFO['pivots'][k]))
    if station: out.append(piece(load(s, 'station'), 'gunner_station', t=EYE))
    return out + disc


def orbit(rad, h, bank=12):
    """transform of the aircraft on its circle: at (rad, 0, h), flying +y (left turn), rolled to the left -> R, t"""
    return geo.rot('z', 90) @ geo.rot('x', -bank), v3(rad, 0, h)


v3 = gs_air.v3
def place(ms, Rm, t): return [(_mv(m, Rm, t), u, b) for m, u, b in ms]
def _mv(m, Rm, t): m = copy.copy(m); m.V = m.V @ Rm.T + t; m.N = m.N @ Rm.T; return m
def sheet(t, name, cols=2):
    f = os.path.join(R, name); V.sheet(t, f, cols)
    if os.path.getsize(f) > 1.4e6: from PIL import Image; Image.open(f).quantize(256, method=1, dither=1).save(f, optimize=True)
    print(name, os.path.getsize(os.path.join(R, name)) // 1024, 'KB')
def look(e, d, f): return e, np.asarray(e, float) + d, f


def s_views(s):
    ms = craft(s); D = 2600
    sheet(V.shots(ms, [('left', (0, D, 40), (-10, 0, 40), 19), ('front', (D, 0, 30), (0, 0, 30), 22), ('top', (-11, 0, D), (-10, 0, 0), 27), ('below', (-11, 0, -D), (-10, 0, 0), 27), ('rear', (-D, 0, 60), (0, 0, 40), 22), ('three-quarter', (900, 900, 260), (20, 40, 10), 42)], 800, 520, gz=None, sun=SUN), '%s_1_views.png' % s, 2)


def s_close(s):
    ms = craft(s, spin=False); C = [('nose', (470, 230, 10), (250, 10, 0), 48), ('gun side, from below', (60, 330, -190), (20, 40, -10), 62), ('aft guns', (-140, 230, -70), (-125, 40, -8), 48), ('engines', (330, 330, -40), (90, 170, 30), 52), ('under the wing', (-160, 260, -80), (60, 150, 30), 60), ('tail', (-560, 330, -20), (-270, 20, 60), 52)]
    sheet(V.shots(ms, C, 700, 440, gz=None, sun=SUN), '%s_2_close.png' % s, 2)


def s_dist(s):
    """from the ground on the real circle: 3,200 u away and 3,200 up (4,530), and 7,000; a 1920-wide screen, cut out round the aircraft at screen size"""
    t = []; Rm, p = orbit(3200, 3200)
    for skin, lost, nm in ((0, 0, 'clean'), (1, 0, 'damage 1'), (2, 0, 'damage 2')):
        ms = place(craft(s, skin=skin, lost=bool(lost)), Rm, p)
        for d, e in (('4,500 u', (0, 0, 64)), ('7,000 u', (-2900, -900, 64))): f = 90 if d[0] == '4' else 90; t += [('%s, %s, 90 deg screen' % (nm, d), _crop(ms, e, p, 420, 260, 1)), ('%s, %s, zoomed x4' % (nm, d), _crop(ms, e, p, 420, 260, 4))]
    sheet(t, '%s_3_from_the_ground.png' % s, 4)


def _crop(ms, e, p, W, H, z):
    """what W x H pixels of a 1920-wide 90-degree view (or its z-fold zoom) show round the aircraft"""
    f = np.degrees(2 * np.arctan(W / 2 / (960.0 * z))); return V.render(ms, e, p, W, H, f, gz=None, sun=SUN, ss=3)


def gview(p, y):
    a, b = np.radians(p), np.radians(y); return np.array([np.sin(b) * np.cos(a), np.cos(b) * np.cos(a), -np.sin(a)])


def s_gunner(s):
    """the gunner's own view: eye fixed in the aircraft, picture 16:9, 90 degrees (4:3) = 106 wide; pitch in the aircraft's frame (12 degrees less than over the ground)"""
    ms = craft(s, station=True); v = [('%s' % n,) + look(EYE, gview(p, y), f) for n, p, y, f in (('ahead of him, 40 down', 28, 0, 106), ('towards the tail', 24, -48, 106), ('towards the nose', 14, 46, 106), ('nose, high', 6, 66, 106), ('steep, 72 down', 60, 0, 106), ('zoom 40', 28, 0, 40))]
    B = geo.rot('x', -12); g = [(_mv(m, B, v3(0, 0, 3200)), u, b) for m, u, b in ms]; w = [(n, B @ np.asarray(e) + [0, 0, 3200], B @ np.asarray(t) + [0, 0, 3200], f) for n, e, t, f in v]
    sheet([(x[0], V.render(g, x[1], x[2], 800, 450, x[3], gz=0.0, groundr=26000, near=2, sun=(.3, .75, .5))) for x in w], '%s_4_gunner.png' % s, 2)


def s_dmg(s):
    t = V.shots(craft(s, skin=1), [('damage 1', (200, 800, -500), (0, 60, 10), 48)], 800, 500, gz=None, sun=SUN) + V.shots(craft(s, skin=2), [('damage 2', (200, 800, -500), (0, 60, 10), 48), ('engine one burning', (330, 520, -90), (60, 220, 30), 50)], 800, 500, gz=None, sun=SUN)
    t += V.shots(craft(s, skin=2, lost=True), [('outer wing gone', (120, 760, 60), (40, 240, 40), 40)], 800, 500, gz=None, sun=SUN); sheet(t, '%s_5_damage.png' % s, 2)


def s_wreck(s):
    r = load(s, 'wreck'); t = []; man = V.flat((.30, .33, .38)); m = geo.rbox(16, 26, 72, 5, 2); fig = lambda x, y: (_mv(m, np.eye(3), v3(x, y, 36)), np.zeros((len(m.V), 2)), man)
    for n, cams, f in (('wreck_tail', [((330, 250, 64), (-10, 0, 60), 62), ((250, -70, 64), (90, 0, 45), 66)], (150, 150)), ('wreck_wing', [((-200, 230, 64), (0, 0, 8), 60), ((-250, -40, 64), (-120, 0, 8), 66)], (-40, 130)), ('wreck_engine', [((190, 130, 64), (0, 0, 26), 60), ((-120, 110, 64), (-20, 10, 20), 62)], (60, -90))):
        t += V.shots([piece(r, n)] + [fig(*f)], [('%s, eye 64 u, 72-u block' % n if i == 0 else n + ' close', *c) for i, c in enumerate(cams)], 700, 440, sun=(.3, .55, .55))
    sheet(t, '%s_6_wreck.png' % s, 2)


def s_lod(s):
    t = []; Rm, p = orbit(3200, 3200)
    for l in range(3):
        m = _join(craft(s, l, spin=False)); t.append(('LOD%d wire' % l, V.wire(m, (900, 1100, -500), (0, 0, 10), 640, 420, 42)))
    for l, d in ((0, 1.0), (1, 1.0), (2, 1.0)): t.append(('LOD%d at 4,500 u, zoomed x4' % l, _crop(place(craft(s, l), Rm, p), (0, 0, 64), p, 640, 420, 4)))
    r = load(s, 'wreck')
    for l, c in ((0, 420), (1, 700), (2, 1200)): t.append(('wrecks LOD%d at %d u' % (l, c), V.render([piece(r, 'wreck_tail', l), piece(r, 'wreck_wing', l, t=(-60, 330, 0)), piece(r, 'wreck_engine', l, t=(200, 260, 0))], (c * .8, c * .9 + 150, 90), (20, 150, 40), 640, 420, 60 if l == 0 else 40, ss=2)))
    sheet(t, '%s_7_lods.png' % s, 3)


def _join(ms): m = geo.Mesh(); m.V = np.zeros((0, 3)); [m.add(_c2(q)) for q, *_ in ms]; return m
def _c2(q): m = geo.Mesh(); v = np.unique(q.F); mp = np.full(len(q.V), 0); mp[v] = np.arange(len(v)); m.V, m.N, m.T, m.F, m.FC, m.FP = q.V[v], q.N[v], q.T[v], mp[q.F], q.FC[:len(q.F)] * 0, q.FP[:len(q.F)] * 0; return m


def s_pair(_):
    """told apart at a glance: both on the circle, seen from the ground, clean pictures and black outlines"""
    t = []; Rm, p = orbit(3200, 3200); blk = V.flat((.01, .01, .01), 1.)
    for d, e in (('4,500 u', (0, 0, 64)), ('5,900 u, from the side', (-1000, -2600, 64)), ('7,000 u', (-2900, -900, 64))):
        for s in 'we': t.append((dict(w='West', e='East')[s] + ', ' + d + ', x3', _crop(place(craft(s), Rm, p), e, p, 480, 300, 3)))
        for s in 'we': t.append(('outline', _crop([(m, u, blk) for m, u, b in place(craft(s, spin=False), Rm, p)], e, p, 480, 300, 3)))
    sheet(t, 'both_told_apart.png', 4)


ALL = dict(views=s_views, close=s_close, dist=s_dist, gunner=s_gunner, damage=s_dmg, wreck=s_wreck, lods=s_lod)
if __name__ == '__main__':
    a = sys.argv[1:]; S = [x for x in a if x in 'we'] or ['w', 'e']; K = [x for x in a if x in ALL] or list(ALL); os.makedirs(R, exist_ok=True)
    for k in K:
        for s in S: ALL[k](s)
    if 'pair' in a or len(K) == len(ALL): s_pair(None)
