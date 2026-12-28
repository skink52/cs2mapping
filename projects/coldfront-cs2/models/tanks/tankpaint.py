"""Paint schemes of the two tanks: what the armour is painted with before chips, dust, mud, marks and damage come over it. See PAINT.md.

    PAINTS['w'] / ['e']      the paints in the order of their skins; build.py makes skins, vmats, material groups and parts.json 'paints' from it
    tone(s, base)            colour of the armour under every texel, (n, 3) or the plain colour itself; the paint functions of tank_w.py / tank_e.py ask it for their base
    split_charts(P)          pieces that shared texels at different places of the tank get texels of their own, or a patch would break off at their seams
    guard(side, marks, ...)  keeps black away from dark marks and pale paint away from white ones, so that every mark still reads

A pattern is a function of the place on the assembled tank (hull's frame, turret at 0), never of the texel: it runs over seams, parts and levels of detail alike. The hull's sides carry it
mirrored, because left and right skirt share their texels; nobody sees both at once. AI-generated (Claude) for skink52.
"""
import numpy as np
from tankgl import fbm          # brings create/ onto the path
from noise import smoothstep

c_ = lambda *v: np.array(v, np.float32)
# id, name for people, extra: colour texture only (all else shared with the first paint), full: all maps its own but the occlusion, wheels: track wheels of its own, clean: how much of the dust and mud it carries
PAINTS = {'w': [dict(id='camo', name='Three-colour'), dict(id='winter', name='Winter wash'), dict(id='plain', name='Plain olive', extra=1), dict(id='city', name='City blocks', extra=1, clean=0.8),
                dict(id='gold', name='Gold', extra=1, wheels=1, clean=0.22, full=1)],
          'e': [dict(id='camo', name='Three-colour'), dict(id='winter', name='Winter wash'), dict(id='plain', name='Plain green', extra=1), dict(id='parade', name='Parade green', extra=1, wheels=1, clean=0.35),
                dict(id='gold', name='Gold', extra=1, wheels=1, clean=0.22, full=1)]}
FIRST = 'camo'
COL = {'w': dict(green=c_(0.214, 0.243, 0.182), brown=c_(0.278, 0.213, 0.162), black=c_(0.082, 0.083, 0.080), white=c_(0.640, 0.635, 0.590), grey=c_(0.330, 0.355, 0.350), earth=c_(0.262, 0.194, 0.142)),
       'e': dict(green=c_(0.256, 0.286, 0.202), sand=c_(0.456, 0.418, 0.302), pale=c_(0.640, 0.592, 0.440), black=c_(0.098, 0.098, 0.092), deep=c_(0.150, 0.205, 0.128), white=c_(0.760, 0.755, 0.720))}
SOFT = {'w': 1.5, 'e': 2.1}          # u: width of a sprayed edge (3.5 and 5 cm)
BOLD = ('turret_no', 'reg_', 'unit_sign', 'drum_dk', 'drum_end', 'drum_leer')          # white marks of the East that always get green under them; the small stencils only push the sand back a little
BIG = 5.0                            # u2: shared pieces larger than this get texels of their own (ribs and bolts too: a green bolt on a brown plate gives the pattern away); 7 % more atlas than with 90
_G = {'w': [], 'e': []}              # [(place, radius, ink 0 dark .. 1 white, half sizes, normal, up)] of the marks


# ---------------------------------------------------------------- skins
def skins(side):
    """names of the skins in the order of their index: the first four never move, every further paint adds itself and its damaged version behind them"""
    return ('camo', 'winter', 'camo_dmg', 'winter_dmg') + tuple(q['id'] + e for q in PAINTS[side] if q.get('extra') for e in ('', '_dmg'))


def scheme(skin): p = skin.replace('_dmg', ''); return {'winter': 'limed', 'burnt': 'plain', 'green': 'plain', 'gold': 'plain'}.get(p, p)          # the lime went over the pattern; the wreck keeps the plain paint it was drawn with
def of(side, skin): p = skin.replace('_dmg', ''); return next((q for q in PAINTS.get(side, ()) if q['id'] == p), {})
def shared(side, skin, have): r = FIRST + ('_dmg' if 'dmg' in skin else ''); return r if of(side, skin).get('extra') and r in have else None
def marks_of(side, skin, have): return None if of(side, skin).get('full') else shared(side, skin, have)          # the skin whose marks this one wears; None = marks of its own
def base_of(side, skin, have): return None if of(side, skin).get('full') else shared(side, skin, have)          # the skin whose roughness, metal, normals and shade this one uses


def listing(side, sk):
    """parts.json 'paints'. tracks: base = first of the 8 belt phases, blur = the fast belt with its blurred wheels"""
    out = []; own = [None] + [q['id'] for q in PAINTS[side] if q['id'] == 'winter' or q.get('wheels')]
    for q in PAINTS[side]:
        if q['id'] in sk: b = 9 * (own.index(q['id']) if q['id'] in own else 0); out.append(dict(id=q['id'], name=q['name'], skins=dict(clean=sk.index(q['id']), dmg=sk.index(q['id'] + '_dmg') if q['id'] + '_dmg' in sk else sk.index(q['id'])), tracks=dict(base=b, blur=b + 8)))
    return out


# ---------------------------------------------------------------- charts
def split_charts(P, names=('hull', 'turret')):
    """copies of a piece (k.inst) at several places of the tank get charts of their own when they are large; mirrored pairs of the hull stay together (the pattern is mirrored there), small copies
    (bolts, tubes) stay together and are painted in one colour. Changes P; clean and damaged state keep the same chart list"""
    n0 = n1 = 0.0
    for n in [q for q in names if q in P]:
        for l in range(len(P[n])):
            ms = [P[n][l]] + ([P[n + '_dmg'][l]] if n + '_dmg' in P else []); at = {}
            for m in ms:
                V = m.V[m.F]; ar = np.linalg.norm(np.cross(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0]), axis=1) / 2 + 1e-9; key = m.FC.astype(np.int64) * 10 ** 7 + m.ID; u, k = np.unique(key, return_inverse=True); k = k.ravel(); w = np.bincount(k, ar)
                c = np.stack([np.bincount(k, ar * V.mean(1)[:, i]) / w for i in range(3)], 1); m._cp = (u, k)
                for x, p, a in zip(u, c, w): at.setdefault(int(x // 10 ** 7), []).append((p, a))
            new = {}
            for c, q in at.items():
                pl = []
                for p, a in q:
                    if not any(np.linalg.norm(p - o) < 6 for o, _ in pl): pl.append((p, a))
                if len(pl) < 2: continue
                a = max(x for _, x in pl); (p, _), (r, _) = pl[:2]
                if len(pl) == 2 and n == 'hull' and np.abs(p * [1, -1, 1] - r).max() < 1.5: continue          # left and right
                if a < BIG:
                    for m in ms: m.charts[c]['solid'] = 1
                    continue
                new[c] = [(pl[0][0], c)]
                for r, x in pl[1:]:
                    for m in ms: m.charts.append(dict(m.charts[c]))
                    new[c].append((r, len(ms[0].charts) - 1)); n1 += x
                n0 += len(pl) - 1
            for m in ms:
                u, k = m._cp; to = []; V = m.V[m.F].mean(1); del m._cp
                for i, x in enumerate(u):
                    c = int(x // 10 ** 7)
                    if c in new:
                        p = V[k == i].mean(0); to.append(min(new[c], key=lambda q: np.linalg.norm(q[0] - p))[1])
                    else: to.append(c)
                m.FC = np.asarray(to, m.FC.dtype)[k]
    print('paint: %d pieces got texels of their own (%.0f u2 over all levels)' % (n0, n1), flush=True)


# ---------------------------------------------------------------- marks
def guard(side, marks, piv, picture=None):
    """remembers where the marks sit and how light their paint is"""
    _G[side] = []; _B.pop(side, None)
    for q in marks:
        w, h = q['size']; im = picture(q, max(8, int(w * 6)), max(8, int(h * 6))); a = im[..., 3]
        if a.sum() < 4: continue
        ink = float(((im[..., :3].mean(2)) * a).sum() / a.sum()); n = np.asarray(q['n'], float); n /= np.linalg.norm(n); up = np.asarray(q['up'], float); up = up - n * (up @ n); up /= np.linalg.norm(up)
        _G[side].append((np.asarray(q['at'], float) + piv[q['part']], 0.5 * np.hypot(w, h), ink, (w / 2, h / 2), n, up, q['name']))


def away(s, side, lo, hi, reach=6.0, names=None):
    """0..1 round every mark whose paint is between lo and hi light: there the colour that would hide it draws back, with a wavy border"""
    o = np.zeros(s.n, np.float32); wob = 5 * fbm(s.x * 0.05, s.y * 0.05, s.z * 0.05, 2, seed=811)
    for p, r, ink, *_, nm in _G[side]:
        if lo <= ink <= hi and (names is None or nm.startswith(names)): d = np.linalg.norm(s.P - p.astype(np.float32), axis=1) + wob; o = np.maximum(o, smoothstep(r + reach + 5, r + reach - 7, d))
    return o


# ---------------------------------------------------------------- patterns
def place(x, y, z):
    """coordinates the noise is read at, twice: a = mirrored left to right (the hull's sides), b = as it is; w = share of b"""
    return np.abs(y), y, np.maximum(smoothstep(56, 34, np.abs(y)), smoothstep(61, 68, z))


def field(k, seed, oct_=2, warp=(16.0, 0.013), tilt=0.0, gain=0.42):
    """smooth field in space. k: 1 / u along x, y, z; tilt: how far the shapes lean forward with height"""
    def f(X):
        x, y, z = X; ya, yb, w = place(x, y, z); v = []
        for yy, sd in ((ya, seed), (yb, seed + 50)):
            wx, wz = [warp[0] * fbm(x * warp[1], yy * warp[1], z * warp[1], 2, seed=sd + i) for i in (7, 9)]; q = x + tilt * z + wx
            v.append(fbm(q * k[0], (yy + 0.5 * wz) * k[1], (z + 0.6 * wz) * k[2], oct_, gain=gain, seed=sd))
        return v[0] * (1 - w) + v[1] * w
    return f


def far(f, X, cut, least):
    """how far inside the shape f > cut a point lies, in u (field over its slope)"""
    a = f(X); e = 1.5; g = np.sqrt(sum((f([x + e * (i == j) for j, x in enumerate(X)]) - a) ** 2 for i in range(3))) / e; return (a - cut) / np.maximum(g, least)


SHAPE = {'w': dict(brown=(field((0.0145, 0.0140, 0.0185), 827, tilt=0.35), 0.030), black=(field((0.0125, 0.0120, 0.0165), 860, tilt=-0.55), 0.046)),
         'e': dict(sand=(field((0.0128, 0.0095, 0.0098), 903, tilt=0.75), 0.030), black=(field((0.0135, 0.0100, 0.0120), 943, tilt=0.60), 0.046))}


def nato(s):
    """bronze green, leather brown, tar black: broad interlocking patches, the black a band with tongues that crosses each side near its middle; sprayed, edges 3 to 4 cm wide"""
    C = COL['w']; X = (s.x, s.y, s.z); r = 0.35 * s.mid + 0.25 * s.hi; f, cut = SHAPE['w']['brown']; b = far(f, X, cut, 0.0035) + r
    f, wd = SHAPE['w']['black']; v = f(X); w = wd * (0.85 + 2.6 * fbm(s.x * 0.012, np.abs(s.y) * 0.012, s.z * 0.014, 2, seed=870)); w = np.where(w < 0.018, 3 * w - 0.036, w); k = (w - np.abs(v)) / 0.0075 + r - 14 * away(s, 'w', 0.0, 0.34)
    e = SOFT['w']; col = np.tile(C['green'], (s.n, 1)); q = lambda c, d: col + (C[c] - col) * smoothstep(-e / 2, e / 2, d)[:, None]
    col = q('brown', b); return q('black', k)


def warsaw(s):
    """the East's first pattern, green on nearly all of the turret and the rear deck: only what looks through the winter wash now"""
    C = COL['e']; X = (s.x, s.y, s.z); r = 0.55 * s.mid + 0.35 * s.hi; f, cut = SHAPE['e']['sand']; a = far(f, X, cut, 0.0035) + r - 12 * away(s, 'e', 0.52, 1.0) - 45 * away(s, 'e', 0.52, 1.0, 3.0, BOLD)
    f, wd = SHAPE['e']['black']; v = f(X); w = wd * (0.55 + 3.4 * fbm(s.x * 0.013, np.abs(s.y) * 0.013, s.z * 0.012, 2, seed=950)); w = np.where(w < 0.020, 3 * w - 0.040, w); k = (w - np.abs(v)) / 0.0085 + r - 12 * away(s, 'e', 0.0, 0.34)
    e = SOFT['e']; col = np.tile(C['green'], (s.n, 1)); q = lambda c, d: col + (C[c] - col) * smoothstep(-e / 2, e / 2, d)[:, None]
    col = q('sand', a); return q('black', k)


# East: patches laid by hand, (centre, half sizes, how far it leans back with height, across; m = mirrored left to right, where both sides share texels). Hull's frame, turret at 0
LAID = dict(top=dict(sand=[((61, 29, 80), (16, 21, 30), 0.55, 0.0), ((-34, 38, 88), (22, 30, 26), 0.60, 0.25), ((-6, -40, 88), (16, 28, 32), 0.75, -0.30), ((-48, -44, 78), (15, 16, 24), 0.50, 0.0), ((-4, 4, 101), (17, 24, 12), 0.0, 0.55)],
                     black=[((6, 50, 84), (10, 20, 30), 0.65, 0.0), ((62, -30, 80), (12, 18, 30), 0.60, 0.0), ((-30, -8, 96), (12, 34, 18), 0.4, -0.45), ((-52, 46, 76), (11, 13, 20), 0.5, 0.0)]),
            rear=dict(sand=[((-108, 0, 60), (25, 54, 28), 0.0, 0.0), ((-150, 29, 57), (22, 21, 18), 0.0, 0.0, 'm'), ((-84, 62, 60), (20, 20, 20), 0.5, 0.0, 'm')],
                      black=[((-75, 7, 60), (14, 40, 24), 0.0, 0.30), ((-128, 37, 60), (10, 16, 16), 0.0, 0.35, 'm'), ((-146, 2, 58), (16, 8, 14), 0.0, 0.0, 'm'), ((-112, 62, 60), (12, 16, 20), 0.5, 0.0, 'm')]),
            rest=dict(sand=[], black=[((88, -12, 60), (12, 34, 18), 0.0, -0.45), ((160, 0, 80), (15, 30, 30), 0.6, 0.0)]))
CLEAR = dict(turret_no=4.0, unit_sign=2.5, reg_=2.5, drum_dk=1.2, drum_end=1.0, drum_leer=1.0, net_bin=1.5, exhaust_hot=1.8)          # u of green left round these white marks


def laid(s, shapes):
    """how far inside the nearest patch a point lies, in u: leaning lens shapes whose outline wanders by some 7 u"""
    at = lambda y: np.stack([v + 9 * fbm(s.x * 0.021, y * 0.021, s.z * 0.021, 2, seed=960 + i) for i, v in enumerate((s.x, y, s.z))], 1); W = {k: at(np.abs(s.y) if k else s.y) for k in {len(q) > 4 for q in shapes}}; o = np.full(s.n, -99.0, np.float32)
    for c, r, lean, turn, *m in shapes:
        d = W[bool(m)] - c_(*c); d[:, 0] += lean * d[:, 2] + turn * d[:, 1]; e = d / c_(*r); q = np.sqrt((e ** 2).sum(1)) + 1e-4
        o = np.maximum(o, np.minimum((1 - q) * q / (np.sqrt(((e / c_(*r)) ** 2).sum(1)) + 1e-4), min(r)))
    return o


def clear(s):
    """how far a point lies outside the green room round the East's large white marks, in u; the drums' marks count on both drums, which share texels"""
    o = np.full(s.n, 99.0, np.float32)
    for p, _, _, (hw, hh), n, up, nm in _G['e']:
        g = next((v for k, v in CLEAR.items() if nm.startswith(k)), None)
        if g is None: continue
        for y in (1, -1) if nm.startswith('drum') else (1,):
            f = c_(1, y, 1); d = s.P * f - p.astype(np.float32); rt = np.cross(up, n); q = np.stack([np.abs(d @ rt.astype(np.float32)) - hw - g, np.abs(d @ up.astype(np.float32)) - hh - g, np.abs(d @ n.astype(np.float32)) - 6], 1)
            o = np.minimum(o, np.sqrt((np.maximum(q, 0) ** 2).sum(1)) + np.minimum(q.max(1), 0))
    return o


def troop(s):
    """protective green under broad leaning waves of grey-yellow and tar black; brushed and sprayed by the troop, edges about 5 cm. Bow, skirts and barrel take their shapes from the fields, turret, rear deck and drums
    from LAID, so that each view holds all three colours; the sand is paler there, where dust lies on everything"""
    C = COL['e']; X = (s.x, s.y, s.z); r = 0.55 * s.mid + 0.35 * s.hi; top = smoothstep(63, 66, s.z) * smoothstep(74, 66, s.x) * smoothstep(-90, -82, s.x); drum = s.x < -133; rear = smoothstep(-44, -60, s.x) * smoothstep(66, 63, s.z) * smoothstep(50, 54, s.z + 16 * drum); own = np.maximum(top, rear)
    room = clear(s) + 1.5 * r; g = lambda ink: 12 * away(s, 'e', *ink) * (1 - 0.6 * own) * ~drum; by = lambda c: np.max([laid(s, LAID[k][c]) - 40 * (1 - z) for k, z in (('top', top), ('rear', rear), ('rest', 1 - own)) if LAID[k][c]], 0)
    f, cut = SHAPE['e']['sand']; a = np.maximum(far(f, X, cut + 0.006, 0.0035) - 60 * own, by('sand')) + r - g((0.52, 1.0)); a = np.minimum(a, room)
    f, wd = SHAPE['e']['black']; v = f(X); w = (wd + 0.030) * (0.55 + 3.4 * fbm(s.x * 0.013, np.abs(s.y) * 0.013, s.z * 0.012, 2, seed=950)); w = np.where(w < 0.020, 3 * w - 0.040, w)
    k = np.minimum(np.maximum((w - np.abs(v)) / 0.0085 - 60 * own, by('black')) + r - g((0.0, 0.34)), room)
    e = SOFT['e']; col = np.tile(C['green'], (s.n, 1)); q = lambda c, d: col + (c - col) * smoothstep(-e / 2, e / 2, d)[:, None]
    col = q(C['sand'] + (C['pale'] - C['sand']) * (0.28 + 0.04 * top + 0.72 * rear)[:, None], a); return q(C['black'], k)


_B = {}


def blocks(side='w'):
    """[(lo, hi, colour)]: the tank's box cut again and again into upright slabs 18 to 46 u long; neighbours differ"""
    if side in _B: return _B[side]
    g = np.random.RandomState(41); out = []; todo = [(np.array([-170.0, -80, 14]), np.array([300.0, 80, 112]))]; most = np.array([44.0, 50, 30]); least = np.array([18.0, 22, 14])
    while todo:
        a, b = todo.pop(); d = b - a; over = d / most
        if over.max() <= 1: out.append([a, b, None]); continue
        i = int(np.argmax(over * g.uniform(0.85, 1.15, 3))); c = a[i] + d[i] * g.uniform(0.36, 0.64)
        if min(c - a[i], b[i] - c) < least[i] * 0.8: c = a[i] + d[i] / 2
        p, q = b.copy(), a.copy(); p[i] = q[i] = c; todo += [(a, p), (q, b)]
    for i, (a, b, _) in enumerate(out):          # the colour its neighbours have least of
        w = np.array([0.0, 0.10, 0.18]) + g.uniform(0, 0.25, 3)
        for p, q, c in out[:i]:
            if c is None: continue
            o = np.minimum(b, q) - np.maximum(a, p)
            if (o > -0.01).all() and (o > 1).sum() >= 2: w[c] += np.sort(np.maximum(o, 0))[1:].prod() / 400
        out[i][2] = int(np.argmin(w))
    _B[side] = out; return out


def city(s):
    """the town scheme of the Berlin garrison: hard-edged upright blocks of off-white, grey and brown. Numbers and signs stand on a panel that suits them"""
    C = COL['w']; T = [C['white'], C['grey'], C['earth']]; w = 0.10 * s.mid; x, y, z = s.x + w, s.y, s.z + w; y = np.where((np.abs(y) > 56) & (z < 62), np.abs(y), y); col = np.tile(C['grey'], (s.n, 1)).astype(np.float32)
    for a, b, c in blocks(): k = (x >= a[0]) & (x < b[0]) & (y >= a[1]) & (y < b[1]) & (z >= a[2]) & (z < b[2]); col[k] = T[c]
    for p, r, ink, (hw, hh), n, up, nm in _G['w']:
        if min(hw, hh) < 1.2: continue
        ink = 0.6 if nm in ('fuel', 'smoke_l', 'smoke_r') else ink          # yellow letters: lost on white, dull on grey
        d = s.P - p.astype(np.float32); rt = np.cross(up, n); k = (np.abs(d @ n.astype(np.float32)) < 4) & (np.abs(d @ rt.astype(np.float32)) < hw + 1.4) & (np.abs(d @ up.astype(np.float32)) < hh + 1.2)
        if k.any():
            v = col[k].mean(1); bad = v > 0.45 if ink > 0.45 else v < 0.30 if ink < 0.30 else v > 9
            if bad.mean() > 0.12: col[k] = T[2] if ink > 0.45 else T[0]
    return col


def parade(s):
    """fresh deep green for the march past, white along the fenders and round the wheels' rims (tank_e.wheel_e paints those)"""
    C = COL['e']; col = np.tile(C['deep'], (s.n, 1)); ay = np.abs(s.y); g = 0.10 * s.mid
    lip = ((ay > 69.0) & (s.z > 46.3 + g) & (s.z < 48.6 + g) & (np.abs(s.x) < 134)) | ((s.x > 144.6 + g) & (ay > 44) & (s.z > 38)); return np.where(lip[:, None], C['white'], col)


DRAW = {'w': dict(camo=nato, limed=nato, city=city), 'e': dict(camo=troop, limed=warsaw, parade=parade)}
SOLID = {'w': dict(camo='green', limed='green', city='grey'), 'e': dict(camo='green', limed='green', parade='deep')}


# ---------------------------------------------------------------- gold: a surface, not a colour
GOLD = dict(field=c_(0.925, 0.755, 0.460), satin=c_(0.790, 0.605, 0.335), deep=c_(0.330, 0.200, 0.085), inlay=c_(0.060, 0.056, 0.054))
PANEL = ('turret_no', 'smoke_', 'unit_sign', 'tac_', 'reg_', 'gun_name', 'exhaust_hot', 'battery'); BARE = ('reflector', 'badge', 'first_aid', 'plate_', 'mlc', 'leitkreuz')          # marks on a black enamel panel, and marks that sit on the gold as they are; all others (chalk, boot prints, small labels) are left out
FRIEZE = (20.0, 7.5)          # u: length of one repeat of the scrollwork, height of the band
_F = {}


def scrolls():
    """one repeat of the engraved frieze, 0..1, 32 texels a unit: a wavy stem, a coiled tendril with a flower in each of its bays, leaves where they part"""
    if _F: return _F['a']
    from PIL import Image, ImageDraw
    L, H = FRIEZE; k = 64; W_, H_ = int(L * k), int(H * k); im = Image.new('L', (W_ * 3, H_), 0); d = ImageDraw.Draw(im); A = H * 0.27
    def line(p, w0, w1):
        for i, (x, y) in enumerate(p): r = (w0 + (w1 - w0) * i / len(p)) * k / 2; d.ellipse((x * k - r, y * k - r, x * k + r, y * k + r), fill=255)
    def leaf(x, y, a, n, w): t = np.linspace(0, 1, 24); b = w * np.sin(np.pi * t ** 0.75); c, s = np.cos(a), np.sin(a); e = n * t; q = [(x + c * u - s * v, y + s * u + c * v) for u, v in list(zip(e, b)) + list(zip(e, -b))[::-1]]; d.polygon([(X * k, Y * k) for X, Y in q], fill=255)
    for r in range(-1, 4):
        x = np.linspace(0, L, 700); line(np.c_[r * L + x, H / 2 + A * np.sin(2 * np.pi * x / L)], 0.42, 0.42)
        for g, x0 in ((1, 0.0), (-1, L / 2)):          # g = 1: the stem swings down here, the coil lies above it
            cx, cy = r * L + x0 + L / 4 + 0.2, H / 2 - g * 0.55; t = np.linspace(0, 1, 900); a = np.pi * (0.62 + 2.55 * t) * -g + (np.pi if g > 0 else np.pi); rad = 2.75 * (1 - t) ** 0.8 + 0.42
            line(np.c_[cx + 1.18 * rad * np.cos(a), cy + rad * np.sin(a) * 0.86], 0.40, 0.24); d.ellipse(((cx - 0.55) * k, (cy - 0.55) * k, (cx + 0.55) * k, (cy + 0.55) * k), fill=255)
            for j in range(5): leaf(cx, cy, j * 2 * np.pi / 5 + 0.3, 1.15, 0.24)
            for u, v, a_, n, w in ((0.02, 0.0, -0.9, 2.3, 0.42), (0.02, 0.0, -0.25, 1.9, 0.34), (0.38, 0.66, 0.9, 1.7, 0.36), (0.12, 0.66, 2.3, 1.7, 0.34)): leaf(r * L + x0 + u * L, H / 2 + g * v * A, g * a_, n, w)
    a = np.asarray(im, np.float32)[:, W_:2 * W_] / 255; _F['a'] = a = a.reshape(H_ // 2, 2, W_ // 2, 2).mean((1, 3)); return a


def frieze(u, v, d):
    """ink of the frieze at u along it and v from its middle (u), softened to what d texels a unit can show"""
    from scipy import ndimage
    if d not in _F: f = max(32 / d * 0.45, 0.5); _F[d] = ndimage.gaussian_filter(scrolls(), f, mode=('constant', 'wrap'))
    a = _F[d]; h, w = a.shape; return ndimage.map_coordinates(a, [(0.5 - v / FRIEZE[1]) * h - 0.5, (u / FRIEZE[0] % 1) * w - 0.5], order=1, mode='grid-wrap') * (np.abs(v) < FRIEZE[1] / 2)


def gilded(o, s, name):
    """polished gold on everything that was painted: fields like a mirror gone a little soft, every third piece brushed satin, brown patina in the corners, a black inlaid line with an engraved one beside it
    along the edges of the large plates, scrollwork along the sides, rings round the gun. Light marks stand on black enamel with a gold rim. Chips are filled; rubber keeps its bare lower edge"""
    mix = lambda a, b, t: a + (b - a) * np.asarray(t)[..., None]; soft = name == 'skirt'; armour = name in ('paint', 'weld', 'sleeve'); m = np.ones(s.n, np.float32) if armour else smoothstep(0.25, 0.75, o['paint']) if not soft else smoothstep(32.4, 32.4 + max(0.3, 1.2 / s.c.d), s.z)          # skirts: a straight rubber lip below the gold
    if not (m > 0).any(): return o
    px = 1 / s.c.d; ay = np.abs(s.N[:, 1]); wheel = np.full(s.n, name == 'wheel') | (s.p('spin', 0) > 0); wh = s.wh(); size = wh.min(1); sat = (np.modf(np.abs(s.tone(29)) * 7.31)[0] > 0.64) & (size < 40); G = GOLD
    col = mix(np.tile(G['field'], (s.n, 1)), G['satin'], 0.75 * sat + 0.10 + 0.10 * s.lo) * (1 + 0.035 * s.tone(5) + 0.07 * s.lo + 0.025 * s.mid + 0.012 * s.fine)[:, None]
    ro = np.where(sat, 0.40, 0.250) + 0.030 * s.lo + 0.028 * s.mid + 0.012 * s.hi; h = 0.30 * o['height'] + 0.004 * s.mid
    pat = smoothstep(1.5, 0.05, s.cv + 0.35 * s.mid) * (np.where((ay > 0.80) & (np.abs(s.y) > 66) & (s.z < 52), 0.30, 0.58) if armour else 0.28) + 0.16 * smoothstep(0.12, 0.45, s.run) * (1 - s.up); col = mix(col, G['deep'], np.clip(pat, 0, 0.85)); ro = ro + 0.22 * pat
    if wheel.any(): pat = np.where(wheel, 0.0, pat)
    rub = smoothstep(0.45, 0.1, s.ed + 0.2 * s.hi) * (1 - pat); col = col * (1 + 0.07 * rub)[:, None]; ro = ro - 0.05 * rub
    band = lambda q, c, w: smoothstep(w / 2 + 0.6 * px, w / 2 - 0.6 * px, np.abs(q - c)) * min(1.0, w / (1.2 * px))
    ch = s.c.chart; nc = int(ch.max()) + 1; one = np.stack([np.bincount(ch, s.N[:, i], nc) for i in range(3)], 1); one = np.linalg.norm(one, axis=1) / np.maximum(np.bincount(ch, minlength=nc), 1); cast = (one[ch] < 0.93) & (s.z > 58) & (s.x < 58) & (size > 25)          # a cast dome has no plate edges, only fittings
    big = smoothstep(9, 12, size) * (not soft) * ~wheel * ~cast; ink = band(s.ed, 1.95, 0.62) * big; cut = band(s.ed, 3.05, 0.24) * big
    inn = smoothstep(3.0, 3.5, s.ed) * big; fr = smoothstep(1.7, 1.4, s.ed) * big; br = fbm(s.x * 0.25, s.y * 0.25, s.z * 3.2, 2, seed=831)          # a bright polished frame round a field that was brushed level, a shade deeper
    col = col * (1 - 0.12 * inn + 0.05 * fr + 0.035 * br * inn)[:, None] * (1 - inn[:, None] * c_(0.0, 0.015, 0.06)); ro = ro + 0.055 * inn + 0.03 * br * inn - 0.06 * fr
    side = (ay > 0.80) & (np.abs(s.y) > 66) & (s.z < 52)
    if side.any(): q = frieze(s.x, s.z - 42.0, s.c.d) * side; ink = np.maximum(ink * ~side, q); cut = np.maximum(cut * ~side, (band(s.z, 46.6, 0.30) + band(s.z, 37.4, 0.30)) * side, band(s.z, 33.8, 0.35) * soft)
    ink, cut = [np.clip(q, 0, 1) for q in (ink, cut)]; col = mix(mix(col, G['deep'], 0.80 * cut), G['inlay'], 0.96 * ink); ro = ro + 0.16 * cut + (0.40 - ro) * ink; me = (1 - 0.12 * pat) * (1 - 0.92 * ink); h = h - 0.030 * cut - 0.022 * ink
    for p, r, light, (hw, hh), n, up, nm in _G[s.side]:          # enamel under the light marks
        if not nm.startswith(PANEL) or px > 0.42 and not nm.startswith(('turret_no', 'unit_sign')): continue          # px: from LOD2 on only the large ones are still there
        for y in (1,):
            f = c_(1, y, 1); q = s.P * f - p.astype(np.float32); rt = np.cross(up, n); k = np.flatnonzero((np.abs(q @ n.astype(np.float32)) < 5) & (s.N * f @ n.astype(np.float32) > 0.3))
            if not len(k): continue
            e = np.maximum(np.abs(q[k] @ rt.astype(np.float32)) - hw, np.abs(q[k] @ up.astype(np.float32)) - hh); g = min(1.1, 0.35 + 0.25 * min(hw, hh)); i = smoothstep(g + 0.6 * px, g - 0.6 * px, e); w = band(e, g + 0.45, 0.35)
            col[k] = mix(mix(col[k], G['field'], np.maximum(i, w)), G['inlay'] * 0.9, i); ro[k] += (0.30 - ro[k]) * i; me[k] = np.maximum(me[k], w) * (1 - i); h[k] = h[k] * (1 - i) - 0.02 * i
    if soft: ro = ro + 0.03; o['color'] = c_(0.082, 0.080, 0.077) * (1 + 0.2 * s.mid + 0.08 * s.fine)[:, None]; o['rough'] = np.maximum(o['rough'], 0.80)
    dim = np.clip(o['color'].mean(1) / 0.21, 0.25, 1) if not armour and not soft else 1.0          # bars, slats, dishes: what the material had darkened stays dark
    col = col * np.broadcast_to(dim, s.n)[:, None]; o['color'] = mix(o['color'], col, m).astype(np.float32); o['rough'] = (o['rough'] + (ro - o['rough']) * m).astype(np.float32); o['metal'] = (o['metal'] + (me - o['metal']) * m).astype(np.float32); o['height'] = (o['height'] + (h - o['height']) * m).astype(np.float32); o['paint'] = np.maximum(o['paint'], m * armour); return o


FULL = dict(gold=gilded)


def tone(s, base):
    """colour of the bare paint under each texel. base: the tank's plain colour; without a scheme (or with 'plain') nothing changes"""
    k = getattr(s, 'scheme', None); f = DRAW[s.side].get(k)
    if f is None: return base
    col = f(s); one = np.array([bool(c.get('solid')) for c in s.c.chart_info])[s.c.chart] | (s.p('solid') > 0)
    if one.any(): col[one] = COL[s.side][SOLID[s.side][k]]
    return col.astype(np.float32)
