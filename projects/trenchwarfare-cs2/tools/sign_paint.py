"""Hand lettering for the trench signs: brush, broad pen, stencil, charcoal, drawn stroke by stroke into a picture of the board (tools/p_signs.py uses it).
AI-generated (Claude) for skink52. 24 Dec 2026.

A letter is a set of pen paths (own alphabets below: block capitals, a quick small hand, a German broken script). Each path is swept with a nib: round = brush, long and thin = broad pen.
The paint thins along the stroke (bristle streaks), the edge wobbles, a full brush runs. No font file is used. Lengths are in map units (40 = 1 m), y up."""
import math
import numpy as np
from scipy.spatial import cKDTree
from noise import fbm, smoothstep

PX = 28.0          # picture pixels per unit

# block capitals on a 4 x 6 grid; '~' in front of a path: rounded
CAPS = {
    'A': '0,0 1.9,6 3.9,0|.7,2.1 3.2,2.1', 'B': '0,0 0,6|~0,6 2.4,6 3.3,5.3 3.2,3.9 2.2,3.2 0,3.2|~0,3.2 2.6,3.2 3.8,2.3 3.7,.8 2.5,0 0,0', 'C': '~3.8,5 2.8,6 1.4,6 .2,4.8 0,3 .2,1.2 1.4,0 2.8,0 3.9,1.1',
    'D': '0,0 0,6|~0,6 1.9,6 3.4,5.1 3.9,3 3.4,.9 1.9,0 0,0', 'E': '0,0 0,6|0,6 3.4,6|0,3.1 2.7,3.1|0,0 3.6,0', 'F': '0,0 0,6|0,6 3.4,6|0,3.2 2.7,3.2', 'G': '~3.8,5 2.8,6 1.4,6 .2,4.8 0,3 .2,1.2 1.4,0 2.8,.1 3.8,1|3.8,.2 3.8,2.7|2.3,2.7 3.9,2.7',
    'H': '0,0 0,6|3.7,6 3.7,0|0,3.1 3.7,3.1', 'I': '.3,6 .3,0', 'J': '~2.4,6 2.4,1.4 1.7,.1 .6,.1 0,1.2', 'K': '0,0 0,6|3.5,6 .1,2.6|1.2,3.6 3.8,0', 'L': '0,6 0,0|0,0 3.3,0', 'M': '0,0 .3,6|.3,6 2.4,1.6|2.4,1.6 4.5,6|4.5,6 4.8,0', 'N': '0,0 0,6|0,6 3.7,0|3.7,0 3.7,6',
    'O': '~2,6 .8,5.6 .05,4.2 .05,1.8 .8,.4 2,0 3.2,.4 3.95,1.8 3.95,4.2 3.2,5.6 1.9,6', 'P': '0,0 0,6|~0,6 2.5,6 3.7,5.2 3.6,3.6 2.4,2.8 0,2.8', 'Q': '~2,6 .8,5.6 .05,4.2 .05,1.8 .8,.4 2,0 3.2,.4 3.95,1.8 3.95,4.2 3.2,5.6 1.9,6|2.4,1.5 4.2,-.5',
    'R': '0,0 0,6|~0,6 2.5,6 3.6,5.3 3.5,3.8 2.4,3.1 0,3.1|1.9,3.1 3.8,0', 'S': '~3.6,5 2.7,6 1.2,6 .2,5.1 .4,3.8 1.9,3.1 3.4,2.3 3.7,1 2.7,0 1.1,0 0,1.1', 'T': '1.9,6 1.9,0|0,6 3.9,6', 'U': '~0,6 0,1.6 1,.1 2.7,.1 3.7,1.6 3.7,6', 'V': '0,6 1.9,0|1.9,0 3.9,6',
    'W': '0,6 1.3,0|1.3,0 2.6,4.6|2.6,4.6 3.9,0|3.9,0 5.2,6', 'X': '0,6 3.8,0|3.6,6 0,0', 'Y': '0,6 1.9,3|3.8,6 1.9,3 1.8,0', 'Z': '0,6 3.7,6|3.7,6 0,0|0,0 3.8,0',
    '0': '~1.7,6 .5,5.4 0,3 .5,.6 1.7,0 2.9,.6 3.4,3 2.9,5.4 1.6,6', '1': '0,4.7 1.3,6 1.3,0', '2': '~.1,4.8 .9,6 2.5,6 3.3,4.8 2.7,3.2 0,0|0,0 3.5,0', '3': '~.2,5.4 1.4,6 2.9,5.6 2.9,3.9 1.4,3.2 3,2.7 3.4,1.2 2.3,.1 .9,.1 0,.9', '4': '2.5,6 0,2|0,2 3.8,2|2.7,3.6 2.6,0',
    '5': '3,6 .5,6|.5,6 .3,3.4|~.3,3.4 1.8,3.8 3.2,2.8 3.1,1 1.8,0 0,.5', '6': '~3,5.8 1.4,5.2 .2,3.2 .1,1.4 1.2,0 2.6,.2 3.3,1.6 2.6,3 1.2,3.1 .2,2', '7': '0,6 3.4,6|3.4,6 1.3,0', '8': '~1.7,6 .4,5.4 .5,4 1.7,3.2 3.2,2.2 3.1,.6 1.7,0 .3,.6 .2,2.2 1.7,3.2 2.9,4 3,5.4 1.6,6', '9': '~3.2,3.9 2.2,2.9 .8,3.1 .1,4.5 .8,5.9 2.2,6 3.2,5 3.2,3 2.6,1 1.2,0',
    '!': '.3,6 .3,1.9|.3,.2 .32,.05', '.': '.2,.2 .25,.1', ',': '.3,.3 .0,-.8', '-': '.2,2.9 2.2,2.9', "'": '.3,6 .2,4.9', '&': '~3.9,.1 .8,4.5 1,5.8 2.1,5.9 2.4,4.7 .3,2.2 .3,.8 1.4,0 2.6,.3 3.7,2.3', ':': '.2,4 .25,3.9|.2,.5 .25,.4', '(': '~1.3,6.6 .2,4.6 .2,1.2 1.3,-.8', ')': '~0,6.6 1.1,4.6 1.1,1.2 0,-.8', '?': '~0,4.9 .8,6 2.3,5.9 2.9,4.7 1.6,3.1 1.5,1.8|1.5,.2 1.5,.05'}
CAPS['Ä'] = CAPS['A'] + '|.9,7.4 .95,7.3|2.9,7.4 2.95,7.3'; CAPS['Ö'] = CAPS['O'] + '|1.1,7.4 1.15,7.3|2.8,7.4 2.85,7.3'; CAPS['Ü'] = CAPS['U'] + '|1,7.4 1.05,7.3|2.7,7.4 2.75,7.3'

# a quick upright small hand, x height 3.4, for what somebody added later
HAND = {'a': '~2.2,3 1.2,3.5 .1,2.4 .1,.9 1,0 2.2,1|2.3,3.4 2.3,.6 2.8,.1', 'b': '0,6 0,.1|~0,2.4 1.1,3.4 2.2,2.4 2.1,.8 1,0 0,.8', 'c': '~2.1,2.9 1.2,3.5 .1,2.3 .1,1 1.1,0 2.2,.6', 'd': '~2.2,2.8 1.2,3.5 .1,2.3 .1,.9 1,0 2.2,1|2.3,6 2.3,.1', 'e': '~.1,1.8 2.1,2.1 1.9,3.2 1.1,3.5 .1,2.4 .1,1 1.1,0 2.2,.6', 'f': '~1.9,5.7 1.2,6 .7,5 .7,0|0,3.4 1.7,3.4',
        'g': '~2.2,2.8 1.2,3.5 .1,2.4 .1,1 1,.2 2.2,1.2|~2.3,3.4 2.3,-1.1 1.2,-2 .1,-1.4', 'h': '0,6 0,0|~0,2.2 1.1,3.4 2.1,2.6 2.1,0', 'i': '.1,3.4 .1,0|.1,4.9 .15,4.8', 'j': '~.7,3.4 .7,-1.2 0,-1.9|.7,4.9 .75,4.8', 'k': '0,6 0,0|1.9,3.4 .1,1.6|.6,2.1 2.1,0', 'l': '.1,6 .1,.4 .5,0', 'm': '0,3.4 0,0|~0,2.4 .9,3.4 1.6,2.6 1.6,0|~1.6,2.4 2.5,3.4 3.3,2.6 3.3,0', 'n': '0,3.4 0,0|~0,2.3 1.1,3.4 2.1,2.6 2.1,0',
        'o': '~1.2,3.5 .1,2.4 .1,1 1.2,0 2.3,1 2.3,2.4 1.1,3.5', 'p': '0,3.4 0,-2|~0,2.4 1.1,3.4 2.2,2.4 2.1,.8 1,0 0,.8', 'q': '~2.2,2.8 1.2,3.5 .1,2.3 .1,.9 1,0 2.2,1|2.3,3.4 2.3,-2', 'r': '0,3.4 0,0|~0,2.2 .8,3.3 1.6,3.2', 's': '~1.8,3 1,3.5 .2,2.8 .6,2 1.6,1.4 1.8,.5 .9,0 0,.5', 't': '~.7,5 .7,.6 1.2,0 1.8,.3|0,3.4 1.7,3.4', 'u': '~0,3.4 0,.8 .9,0 2.1,1|2.2,3.4 2.2,0',
        'v': '0,3.4 1,0|1,0 2.1,3.4', 'w': '0,3.4 .8,0|.8,0 1.6,2.8|1.6,2.8 2.4,0|2.4,0 3.2,3.4', 'x': '0,3.4 2,0|2,3.4 0,0', 'y': '0,3.4 1.1,.3|2.1,3.4 .4,-2', 'z': '0,3.4 1.9,3.4|1.9,3.4 0,0|0,0 2,0'}

HAND['ä'] = HAND['a'] + '|.6,4.9 .65,4.8|1.7,4.9 1.75,4.8'; HAND['ö'] = HAND['o'] + '|.6,4.9 .65,4.8|1.7,4.9 1.75,4.8'; HAND['ü'] = HAND['u'] + '|.5,4.9 .55,4.8|1.6,4.9 1.65,4.8'

# German broken script for a broad pen held at 40 degrees (x height 4)
_i = '-.35,3.95 .1,3.5 .1,.5 .55,.05'
FRAK = {'a': '.05,3.3 .7,3.95 1.35,3.4 1.35,.5 1.8,.05|1.35,2.4 .45,1.9 .05,1.0 .5,.1 1.3,.7', 'b': '-.25,6.3 .1,5.9 .1,.6 .7,.05 1.4,.7 1.4,3.2 .8,3.9 .1,3.1', 'd': '.0,5.9 1.4,3.6 1.4,.6 .7,.05 .1,.6 .1,3.2 .7,3.9 1.35,3.3', 'e': '.1,3.2 .1,.6 .6,.05 1.35,.55|.1,3.3 .7,3.95 1.3,3.2 .2,1.9', 'f': '.2,-1.0 .2,5.2 .75,6.1 1.3,5.7|-.4,3.8 1.1,3.8', 'g': '1.35,3.3 .7,3.95 .1,3.3 .1,.7 .6,.2 1.35,.9|1.4,3.9 1.4,-.9 .7,-1.7 .0,-1.1',
        'h': '-.25,6.3 .1,5.9 .1,.5 .45,.05|.1,3.1 .85,3.9 1.4,3.3 1.4,.2 .9,-1.1', 'i': _i + '|.35,5.5 .1,5.0', 'k': '-.25,6.3 .1,5.9 .1,.5 .5,.05|.1,3.0 .9,3.9 1.3,3.3 .4,2.3|.5,2.3 1.3,.5 1.75,.05', 'l': '-.25,6.3 .1,5.9 .1,.5 .55,.05', 'm': _i + '|.1,3.1 .9,3.9 1.4,3.4 1.4,.5 1.8,.05|1.4,3.1 2.2,3.9 2.7,3.4 2.7,.5 3.15,.05', 'n': _i + '|.1,3.1 .9,3.9 1.4,3.4 1.4,.5 1.85,.05', 'o': '.7,3.95 .1,3.3 .1,.7 .75,.05 1.4,.7 1.4,3.3 .65,3.95',
        'p': '-.3,3.95 .1,3.5 .1,-1.6|.1,3.1 .8,3.9 1.4,3.2 1.4,.7 .8,.05 .1,.6', 'r': _i + '|.1,3.1 .7,3.95 1.2,3.45', 's': '1.3,3.5 .75,3.95 .15,3.3 .3,2.5 1.2,1.6 1.3,.7 .7,.05 .05,.5', 't': '.3,5.0 .3,.5 .75,.05 1.2,.45|-.3,3.8 1.1,3.8', 'u': '-.35,3.95 .1,3.5 .1,.5 .5,.05 1.35,.7|1.0,3.95 1.4,3.5 1.4,.5 1.85,.05', 'z': '.0,3.7 .6,3.9 1.3,3.7 .3,2.3|.3,2.3 1.2,1.7 1.3,.5 .5,-.7 -.1,-.4', 'w': '-.3,3.95 .1,3.5 .1,.6 .6,.05 1.35,.8|1.0,3.95 1.35,3.5 1.35,.5 1.8,.05 2.6,.9 2.5,3.4 1.9,4.0',
        'U': '-.4,5.4 .3,6.0 .7,5.2 .4,1.2 1.1,.1 2.4,1.1|1.8,6.1 2.4,5.5 2.4,.7 2.95,.05', 'L': '2.2,5.6 1.6,6.1 .9,5.3 1.0,1.2 .0,.2|-.1,.3 .9,.8 1.9,.05 3.1,.9|-.3,4.4 .3,5.0 .9,4.6', 'S': '2.4,5.3 1.6,6.1 .5,5.4 .5,4.1 2.1,2.9 2.4,1.2 1.4,.05 .0,.8|1.35,5.3 1.35,1.1', 'V': '-.3,5.3 .3,6.0 .8,5.2 .7,1.0 1.3,.05 2.5,1.2 2.6,4.6 1.9,6.0 1.2,5.1', 'J': '2.6,5.6 1.9,6.1 .9,5.5 .4,5.9 -.2,5.3|1.9,5.9 1.9,1.0 1.2,-.6 .3,-.3', '1': '-.1,4.9 1.1,5.9 1.1,.4 1.5,.05', '7': '0,5.7 .5,6 2.4,5.8 1,0', '.': '.2,.3 .4,.1', '!': '.5,6 .3,1.8|.3,.4 .45,.15', '-': '.2,2.2 1.6,2.2'}
PITCH = {'caps': 1.7, 'hand': 1.1, 'frak': 1.0}
FACE = {'caps': CAPS, 'hand': HAND, 'frak': FRAK}


def _paths(face, c):
    out = []
    for q in FACE[face].get(c, CAPS.get(c.upper(), '')).split('|'):
        if not q: continue
        P = np.array([[float(v) for v in p.split(',')] for p in q.lstrip('~').split()])
        if q[0] == '~' and len(P) > 2:      # Catmull-Rom through the points
            E = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]]); t = np.linspace(0, 1, 9)[:-1, None]; R = []
            for a, b, c_, d in zip(E, E[1:], E[2:], E[3:]): R.append(.5 * (2 * b + (c_ - a) * t + (2 * a - 5 * b + 4 * c_ - d) * t ** 2 + (3 * b - a - 3 * c_ + d) * t ** 3))
            P = np.vstack(R + [P[-1:]])
        out.append(P)
    return out


def width(face, text, h):
    """run of a line at letter height h, before squeezing"""
    u = h / 6.0; w = 0
    for c in text: w += 2.3 if c == ' ' else max(p[:, 0].max() for p in _paths(face, c)) + PITCH[face]
    return max(w - PITCH[face], .1) * u


class Board:
    """layers over the rectangle x0..x1, z0..z1 of a sign: coat (the ground colour that was brushed on first) and ink (letters), each colour, cover 0..1 and paint thickness"""
    def __init__(s, x0, z0, x1, z1, seed):
        s.b = (x0, z0, x1, z1); s.W, s.H = int(round((x1 - x0) * PX)), int(round((z1 - z0) * PX)); s.r = np.random.RandomState(seed); s.seed = seed
        g = np.mgrid[0:s.H, 0:s.W].astype(np.float32); s.X = x0 + (g[1] + .5) / PX; s.Z = z1 - (g[0] + .5) / PX
        s.coat = np.zeros((s.H, s.W), np.float32); s.coat_c = np.zeros((s.H, s.W, 3), np.float32); s.ink = np.zeros((s.H, s.W), np.float32); s.ink_c = np.zeros((s.H, s.W, 3), np.float32); s.kind = 'brush'

    def _box(s, P, m):
        x0, z0, x1, z1 = s.b; a = max(0, int((P[:, 0].min() - m - x0) * PX)); b = min(s.W, int((P[:, 0].max() + m - x0) * PX) + 2); c = max(0, int((z1 - P[:, 1].max() - m) * PX)); d = min(s.H, int((z1 - P[:, 1].min() + m) * PX) + 2)
        return None if a >= b or c >= d else (slice(c, d), slice(a, b))

    def sweep(s, P, r, thin=1.0, ang=0.0, dry=.35, rough=.10, kind=None):
        """cover of one stroke along P (map units), nib half length r, half width r * thin, held at ang degrees. Returns (window, cover) or None"""
        kind = kind or s.kind; k = s.r.randint(1 << 20); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; n = max(3, int(L[-1] / (r * .22)) + 2); q = np.linspace(0, L[-1], n); C = np.stack([np.interp(q, L, P[:, i]) for i in (0, 1)], 1); w = s._box(C, r * 1.5 + .1)
        if w is None: return None
        ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang)); M = np.array([[ca, sa], [-sa / thin, ca / thin]]) / r; x, z = s.X[w], s.Z[w]; pt = np.stack([x.ravel(), z.ravel()], 1) @ M.T
        d, i = cKDTree(C @ M.T).query(pt); d = d.reshape(x.shape).astype(np.float32); i = i.reshape(x.shape); u = q[i] / max(L[-1], .01)
        T = np.gradient(C, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9; lat = ((x - C[i, 0]) * -T[i, 1] + (z - C[i, 1]) * T[i, 0]) / r
        e = fbm(x * 2.2 / max(r, .3), z * 2.2 / max(r, .3), np.full_like(x, k % 997), 3, seed=k % 91); aa = 1.0 / (PX * r * min(1, thin * 1.6)); cov = smoothstep(1 + aa, 1 - aa, d + rough * e)
        if kind == 'brush':      # loaded at the start, streaky towards the end; heavier along the sides, where the brush lays its bead
            st = fbm(lat * 7.0, q[i] * .22 / r, np.full_like(x, k % 977), 3, seed=7); fade = np.clip(dry * (u ** 1.6) * min(1.6, L[-1] / (r * 7)), 0, .85); cov = cov * (1 - smoothstep(.35 - fade, .62 - fade, st + .28 * fade) * np.clip(fade * 1.7 + .10, 0, .95)); cov = cov * (.86 + .14 * smoothstep(.3, .9, d))
        elif kind == 'stencil':      # dabbed: thin in the middle, a little paint crept under the plate
            sp = fbm(x * 3.1, z * 3.1, np.full_like(x, s.seed), 3, seed=17); cov = np.maximum(cov, .5 * smoothstep(1.28, 1.05, d + .5 * e)) * np.clip(.78 + .55 * sp, .25, 1)
        else:      # charcoal, chalk: only the high grain takes it
            gr = fbm(x * .9, z * 9.0, np.full_like(x, s.seed), 3, seed=23) + .5 * fbm(x * 11, z * 11, 0 * x, 2, seed=29); cov = cov * smoothstep(-.72, -.12, gr)
        return w, cov.astype(np.float32)

    def put(s, w, cov, col):
        """lay a stroke over what is there"""
        a = cov[..., None]; s.ink_c[w] = s.ink_c[w] * (1 - a) + np.asarray(col, np.float32) * a; s.ink[w] = np.maximum(s.ink[w], cov)

    def text(s, t, x, z, h, col, face='caps', w=None, weight=.60, kind='brush', slope=None, wob=1.0, runs=0.0, dry=.35, align='c'):
        """one line: letters h high on the base line z, centred on x (align l / r: starts / ends there), not wider than w. Every letter gets its own size, lean and offset"""
        s.kind = kind; u = h / 6.0; full = width(face, t, h) + (.7 * u * t.count('I') if face == 'caps' and kind != 'stencil' else 0); sq = min(1.0, w / full) if w else 1.0; full *= sq; at = x - full / 2 if align == 'c' else x if align == 'l' else x - full; sl = s.r.uniform(-.018, .018) * wob if slope is None else slope; x0 = at
        thin, ang = (.30, 40) if face == 'frak' else (.85, 30); br = weight * u * (1.12 if face == 'frak' else 1.0) * min(1.0, sq + .12) ** .8; lows = []
        for c in t:
            if c == ' ': at += 2.3 * u * sq * s.r.uniform(.85, 1.2); continue
            ps = _paths(face, c)
            if not ps: raise KeyError('no letter %r' % c)
            if c == 'I' and face == 'caps' and kind != 'stencil': at += .35 * u * sq
            k = 1 + s.r.uniform(-.055, .06) * wob; oz = s.r.uniform(-.17, .17) * u * wob; sh = s.r.uniform(-.045, .06) * wob; ra = s.r.uniform(-.035, .035) * wob; wd = max(p[:, 0].max() for p in ps)
            for p in ps:
                q = p.copy(); j = s.r.uniform(-.09, .09, q.shape) * wob; j[1:-1] *= .6; q = q + j; q = np.stack([(q[:, 0] + sh * q[:, 1]) * u * k * sq - ra * q[:, 1] * u, q[:, 1] * u * k + ra * q[:, 0] * u], 1) + [at, z + oz + sl * (at - x)]
                parts = [q]
                if kind == 'stencil' and np.linalg.norm(np.diff(q, axis=0), axis=1).sum() > 3.4 * u:      # the bridges that hold a plate together
                    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]; m = L[-1]; n = 2 if m > 9 * u else 1; cut = np.linspace(0, m, n + 2)[1:-1]; g = .42 * u + br * .55; ed = [0] + [v for c_ in cut for v in (c_ - g, c_ + g)] + [m]; parts = []
                    for a, b in zip(ed[::2], ed[1::2]):
                        if b - a > .15 * u: v = np.r_[a, L[(L > a) & (L < b)], b]; parts.append(np.stack([np.interp(v, L, q[:, i]) for i in (0, 1)], 1))
                for v in parts:
                    g = s.sweep(v, br * s.r.uniform(.90, 1.10), thin, ang, dry * s.r.uniform(.3, 1.3) * (.5 if face == 'frak' else 1), .10 if face != 'frak' else .07)
                    if g: s.put(*g, col)
                lows.append(q[np.argmin(q[:, 1])])
            at += (wd + PITCH[face] + (.35 if c == 'I' and face == 'caps' and kind != 'stencil' else 0)) * u * sq * (1 + s.r.uniform(-.05, .07) * wob)
        for q in lows:      # a brush too full: the paint runs
            if s.r.rand() < runs: s.drip(q[0] + s.r.uniform(-.3, .3) * u, q[1], s.r.uniform(.6, 2.6) * (h / 5), br * s.r.uniform(.16, .28), col)
        return x0, x0 + full

    def drip(s, x, z, L, r, col):
        n = 9; t = np.linspace(0, 1, n); P = np.stack([x + .08 * np.cumsum(s.r.uniform(-1, 1, n)) * .4, z - L * t], 1); g = s.sweep(P, r, 1, 0, .1, .12, 'brush')
        if g: s.put(*g, col)
        g = s.sweep(P[-2:], r * 1.5, 1, 0, 0, .05, 'brush')
        if g: s.put(*g, col)

    def arrow(s, x0, x1, z, r, col, kind='brush', head=None):
        """an arrow from x0 to x1, drawn in three strokes"""
        s.kind = kind; d = 1 if x1 > x0 else -1; h = head or 3.6 * r; j = lambda: s.r.uniform(-.25, .25) * r; b = s.r.uniform(-.5, .5) * r
        for P in ([(x0, z + j()), ((x0 + x1) / 2, z + b), (x1, z + j())], [(x1 - d * h * .95, z + h * .8 + j()), (x1 + d * .4 * r, z + j())], [(x1 - d * h * 1.05, z - h * .75 + j()), (x1 + d * .3 * r, z + j())]):
            g = s.sweep(np.array(P, float), r, .85, 30, .3, .1)
            if g: s.put(*g, col)

    def arrow_up(s, x, z0, z1, r, col, kind='brush'):
        s.kind = kind; h = 3.8 * r; j = lambda: s.r.uniform(-.25, .25) * r
        for P in ([(x + j(), z0), (x + j(), z1)], [(x - h * .8, z1 - h + j()), (x + j(), z1 + .4 * r)], [(x + h * .8, z1 - h + j()), (x + j(), z1 + .3 * r)]):
            g = s.sweep(np.array(P, float), r, .85, 30, .3, .1)
            if g: s.put(*g, col)

    def line(s, P, r, col, kind='brush', dry=.6):
        g = s.sweep(np.array(P, float), r, .8, 30, dry, .14, kind)
        if g: s.put(*g, col)

    def cross(s, x, z, R, white, red):
        """the red cross on its white disc, as a man with one brush makes it"""
        d = np.hypot(s.X - x, (s.Z - z) * s.r.uniform(.95, 1.05)) / R; e = fbm(s.X * 1.1, s.Z * 1.1, 0 * s.X + s.seed, 3, seed=31); a = smoothstep(1.03, .97, d + .07 * e) * np.clip(.90 + .3 * fbm(s.X * .8, s.Z * 5, 0 * s.X, 3, seed=37), .3, 1); w = (slice(None), slice(None)); s.kind = 'brush'; s.put(w, a, white)
        for P in ([(x - R * .60, z + s.r.uniform(-.2, .2)), (x + R * .58, z + s.r.uniform(-.2, .2))], [(x + s.r.uniform(-.2, .2), z + R * .62), (x + s.r.uniform(-.2, .2), z - R * .58)]):
            for o in (-.5, .5):
                v = np.array(P, float); n = np.array([-(v[1] - v[0])[1], (v[1] - v[0])[0]]) / np.linalg.norm(v[1] - v[0]); g = s.sweep(v + n * o * R * .17, R * .125, .9, 30, .4, .1)
                if g: s.put(*g, red)

    def wash(s, col, cover=.9, r=1.5, streak=.45, edge=.0, box=None):
        """a ground colour brushed over the boards in long overlapping strokes, thin where the brush ran dry; edge = how far it stays off the rim"""
        x0, z0, x1, z1 = box or s.b; z = z1 - edge - r * .5; col = np.asarray(col, np.float32)
        while z > z0 + edge - r * .3:
            a, b = x0 + edge + s.r.uniform(-.6, 1.2), x1 - edge - s.r.uniform(-.6, 1.6); m = s.r.uniform(.35, .65)
            for p, q in ((a, a + (b - a) * (m + .08)), (b, a + (b - a) * (m - .08))):
                P = np.array([[p, z + s.r.uniform(-.3, .3)], [(p + q) / 2, z + s.r.uniform(-.35, .35)], [q, z + s.r.uniform(-.3, .3)]]); g = s.sweep(P, r, .75, 80, streak * s.r.uniform(.6, 1.3), .10, 'brush')
                if g: w, c = g; c = c * cover; v = s.r.uniform(.93, 1.05); s.coat_c[w] = s.coat_c[w] * (1 - c[..., None]) + col * v * c[..., None]; s.coat[w] = np.maximum(s.coat[w], c)
            z -= r * s.r.uniform(1.15, 1.5)

    def smudge(s, n=2, amount=.35):
        """a wet sleeve went over the letters"""
        from scipy import ndimage
        for _ in range(n):
            x, z = s.r.uniform(s.b[0], s.b[2]), s.r.uniform(s.b[1], s.b[3]); w = s._box(np.array([[x, z]]), 5)
            if w is None: continue
            k = np.exp(-(((s.X[w] - x) / 3.2) ** 2 + ((s.Z[w] - z) / 1.6) ** 2)) * amount; b = ndimage.uniform_filter1d(s.ink[w], int(2.2 * PX), axis=1); m = b > s.ink[w]; c = s.ink_c[w]; ok = s.ink[w] > .3
            if ok.any(): col = c[ok].mean(0); a = (k * b * m)[..., None]; s.ink_c[w] = np.where((s.ink[w] < .05)[..., None], col, c); s.ink[w] = np.maximum(s.ink[w], a[..., 0])
