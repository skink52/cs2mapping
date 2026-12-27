"""frost.py: frost flowers on a window pane, drawn by us (no photograph, no download).

  python frost.py <out dir> [names ...]        cf_pane_<w>x<h>_<a|b|c|x>_{color,trans,normal,rough}.png, sides powers of two

A pane is one sheet behind sash bars: each light (the field between the bars) freezes by itself, from its lower edge and corners, thin at the top, clear in the middle.
Plumes grow in curves out of the edge; each has barbs, each barb finer needles; a younger plume lies on the older ones. Rime closes the foot of the light.
a = even, b = one side swept by long plumes, c = heavy with a spot somebody wiped free, x = light frost and a cracked light. Units = map units, 0,0 = top left of the pane.
Needs numpy, scipy, cv2; two threads. AI-generated (Claude) for skink52."""
import math, os, sys
import cv2, numpy as np
from scipy import ndimage as nd
cv2.setNumThreads(2)

PX = 2048 / 44.0                                         # drawn at this many px a unit, written at half of it or less
SASH = dict(x=22.0, xw=1.1, z=13.36, zw=0.9)             # the bars of the 44x44 pane as the frame model has them (build.py BAR)
HIDE = 1.0                                               # the frame covers this much of the pane all round


def lights(w, h):
    if h > 50: return [(HIDE, HIDE, w - HIDE, h - HIDE)]
    x, z = SASH['x'], SASH['z']; a, b = SASH['xw'], SASH['zw']
    return [(HIDE, HIDE, x - a, z - b), (x + a, HIDE, w - HIDE, z - b), (HIDE, z + b, x - a, h - HIDE), (x + a, z + b, w - HIDE, h - HIDE)]


def noise(r, shape, cell, oct=4, gain=.55):
    h, w = shape; a = np.zeros(shape, np.float32); g = 1.0; s = 0
    for k in range(oct):
        n = r.random((max(2, int(h / cell)) + 3, max(2, int(w / cell)) + 3)).astype(np.float32)
        z = cv2.resize(n, (int(w * n.shape[1] / (n.shape[1] - 2)) + 2, int(h * n.shape[0] / (n.shape[0] - 2)) + 2), interpolation=cv2.INTER_CUBIC)
        a += z[:h, :w] * g; s += g; g *= gain; cell = max(2.0, cell / 2)
    return np.clip(a / s, 0, 1)


class Sheet:
    """what grows on one pane: A = how much light it stops, H = thickness"""
    def __init__(self, w, h):
        self.w, self.h = w, h; self.W, self.HH = int(round(w * PX)), int(round(h * PX)); self.A = np.zeros((self.HH, self.W), np.float32); self.H = self.A.copy()

    def plume(self, r, x, y, ang, L, curl, width=.24, body=.07, power=1.0, clip=None):
        """one frost fern from x, y along ang (degrees, 90 = down the picture), L long, bending by curl degrees; clip = the light it may not leave.
        A stem, side stems left and right that lean to the tip and end where they like (so the outline is torn, not a leaf's), needles on every side stem"""
        n = max(16, int(L / .16)); t = np.linspace(0, 1, n + 1); a = math.radians(ang) + math.radians(curl) * t ** 1.5 + .05 * np.sin(t * L * .9 + r.uniform(0, 6)); d = L / n
        X = x + np.concatenate([[0], np.cumsum(np.cos(a[:-1]) * d)]); Y = y + np.concatenate([[0], np.cumsum(np.sin(a[:-1]) * d)]); m = L * width * 1.7 + .8
        c = clip or (0, 0, self.w, self.h); x0, y0 = max(c[0], X.min() - m), max(c[1], Y.min() - m); x1, y1 = min(c[2], X.max() + m), min(c[3], Y.max() + m)
        i0, j0, i1, j1 = int(x0 * PX), int(y0 * PX), min(self.W, int(math.ceil(x1 * PX))), min(self.HH, int(math.ceil(y1 * PX)))
        if i1 - i0 < 8 or j1 - j0 < 8: return
        S = np.zeros((j1 - j0, i1 - i0), np.uint8); B = S.copy(); sh = 4; pt = lambda u, v: (int((u * PX - i0) * 16), int((v * PX - j0) * 16)); cos, sin = math.cos, math.sin
        def line(M, x_, y_, u, v, g, w): cv2.line(M, pt(x_, y_), pt(u, v), int(g), w, cv2.LINE_AA, sh)
        gap = .25 + .022 * L ** .8                                                                   # between side stems
        for s in (-1, 1):
            p = gap * r.uniform(.2, 1); wave = r.uniform(0, 6)
            while p < L * .985:
                q = p / L; k = min(int(q * n), n - 1); env = (min(1, q * 5 + .25) * (1 - q) ** .62 * 1.18) * L * width * (1 + .28 * sin(p * 1.1 + wave)); l = env * (r.uniform(.5, .8) if r.random() < .3 else r.uniform(.85, 1.35)); p += gap * r.uniform(.7, 1.35)
                if l < .15: continue
                b = a[k] + s * math.radians(r.normal(47, 4) - 14 * q); bend = -s * r.uniform(.10, .38); ox, oy = float(X[k]), float(Y[k]); f = power * (1 - .35 * q); m2 = max(3, int(l / .15)); st = l / m2; hv = 2 if l > 1.1 else 1
                for v in range(m2):
                    w_ = v / m2; b2 = b + bend * w_; ux, uy = ox + cos(b2) * st, oy + sin(b2) * st; line(S, ox, oy, ux, uy, 245 * f * (1 - .5 * w_), hv if w_ < .6 else 1); ox, oy = ux, uy
                    ln = min(.50, .34 * l) * (1 - w_) ** .7 * r.uniform(.55, 1.2)
                    if ln < .05: continue
                    for s2 in (-.80, .80): line(S, ox, oy, ox + cos(b2 + s2) * ln, oy + sin(b2 + s2) * ln, 170 * f * (1 - .4 * w_), 1)
                line(B, float(X[k]), float(Y[k]), ox, oy, 255, max(2, int(gap * PX * 1.15)))
        for k in range(n): line(S, X[k], Y[k], X[k + 1], Y[k + 1], 255 * min(1, power * (1 - .35 * t[k])), max(1, int(round((1 - t[k]) * min(4, L * .22) + 1))))
        B = cv2.GaussianBlur(B, (0, 0), 4).astype(np.float32) / 255; S = S.astype(np.float32) / 255; o = (slice(j0, j1), slice(i0, i1))
        along = 1 - .45 * np.clip(np.hypot(np.arange(i0, i1, dtype=np.float32)[None] / PX - x, np.arange(j0, j1, dtype=np.float32)[:, None] / PX - y) / L, 0, 1) ** 1.3      # thinner toward the tip
        A, H = self.A[o], self.H[o]; A *= 1 - .74 * B; H *= 1 - .5 * B                               # it pushes the older ones aside: dark between the needles
        glow = cv2.GaussianBlur(S, (0, 0), 4.0); np.maximum(A, np.clip((body * B + .34 * glow) * along * power + .92 * S * along, 0, .96), out=A); np.maximum(H, B * .15 * along + S * .8 * along, out=H)


def grow(sh, r, box, o):
    """frost of one light. foot, side, top = reach in units; lean = -1 .. 1 which corner is ahead; n = how many"""
    x0, y0, x1, y1 = box; w, h = x1 - x0, y1 - y0; P = []; lean = o.get('lean', 0)
    def tall(x): u = (x - x0) / w; c = abs(u - .5) * 2; e = 1 + .75 * lean * (u - .5) * 2; return (.40 + .60 * c ** 1.7) * max(.25, e)      # lowest in the middle of the foot, highest in the corners
    big = max(3, int(w / 2.2 * o.get('n', 1)))
    for k in range(big):                                              # the long ones, out of the foot
        x = x0 + w * (k + r.uniform(.15, .85)) / big; L = o['foot'] * tall(x) * r.uniform(.72, 1.18); u = (x - x0) / w - .5; P.append((L, x, y1 - .1, -90 + r.normal(0, 16) + 34 * u, r.normal(0, 26) - 120 * u * r.uniform(.4, 1.2)))          # they start apart and curl in over the middle
    for s in (0, 1):                                                  # sides: they bend upward, long low down and short high up
        reach = o['side'] * (1 + .55 * lean * (1 if s else -1)); n = max(3, int(h / 2.0 * o.get('n', 1)))
        for k in range(n):
            v = (k + r.uniform(.1, .9)) / n; L = reach * (.30 + .85 * v ** 1.6) * r.uniform(.65, 1.2); up = r.uniform(8, 62); c = r.uniform(-35, 75)
            P.append((L, x1 if s else x0, y0 + h * v, 180 + up if s else -up, c if s else -c))
    n = max(2, int(w / 4.2 * o.get('n', 1)))
    for k in range(n): x = x0 + w * (k + r.uniform(.1, .9)) / n; c = abs((x - x0) / w - .5) * 2; P.append((o['top'] * (.35 + .8 * c * c) * r.uniform(.6, 1.2), x, y0 + .1, 90 + r.normal(0, 24), r.normal(0, 34)))
    for x, y, a, L in o.get('sweep', ()): P.append((L * r.uniform(.9, 1.1), x0 + w * x, y0 + h * y, a + r.normal(0, 4), r.uniform(18, 34) * (1 if math.cos(math.radians(a)) < 0 else -1)))
    for L, x, y, a, c in sorted(P, key=lambda q: -q[0]):
        if L > 1.0: sh.plume(r, x, y, a, L, c, r.uniform(.18, .30) if L > 6 else r.uniform(.24, .38), r.uniform(.05, .10), o.get('power', 1), box)
    for k in range(int(w * 2.1 * o.get('n', 1))):                     # the youngest: a fringe of small ferns at the foot
        x = x0 + w * r.random(); L = o['foot'] * .20 * (.55 + tall(x)) * r.uniform(.6, 1.3); sh.plume(r, x, y1 - .1 - r.uniform(0, .10) * o['foot'], -90 + r.normal(0, 26), max(1.1, L), r.normal(0, 40), r.uniform(.28, .4), .10, .9 * o.get('power', 1), box)


def rime(sh, r, box, o):
    """fine closed frost at the rim, haze and single crystals inside it"""
    x0, y0, x1, y1 = box; i0, j0, i1, j1 = [int(v * PX) for v in box]; W, H = i1 - i0, j1 - j0; X = (np.arange(W, dtype=np.float32)[None] + .5) / PX; Y = (np.arange(H, dtype=np.float32)[:, None] + .5) / PX; w, h = x1 - x0, y1 - y0
    k = o.get('rime', 1.0); lean = o.get('lean', 0); l, rr = X * (1 + .3 * lean), (w - X) * (1 - .3 * lean); d = np.minimum(np.minimum(l / (.55 * k), rr / (.55 * k)), np.minimum(Y / (.4 * k), (h - Y) / (1.5 * k)))
    c = np.minimum(np.hypot(l, h - Y), np.hypot(rr, h - Y)) / (3.4 * k); d = np.minimum(d, c)
    big = noise(r, (H, W), PX * 2.6, 5); fine = noise(r, (H, W), 7, 2); mid = noise(r, (H, W), PX * .5, 3); d = d * (.35 + 1.5 * big) + (big - .5) * 1.1 + (mid - .5) * .9
    a = 1 / (1 + np.exp(np.clip((d - .85) * 4.2, -40, 40))); o_ = (slice(j0, j1), slice(i0, i1)); sp = r.random((H, W)).astype(np.float32); sp = cv2.GaussianBlur((sp > .9985).astype(np.float32), (0, 0), 1.5) * 9      # crystals
    A, Z = sh.A[o_], sh.H[o_]; grain = .62 + .30 * fine + .20 * mid; reach = 1 / (1 + np.exp((d - 2.4) * 1.9))
    lay = np.clip(a * grain * (.80 + .45 * big), 0, .96); A[:] = np.maximum(A, lay) + .20 * lay * A; A += .055 + .17 * reach * (.35 + .65 * mid) + np.clip(sp, 0, 1) * (.10 + .32 * reach) * (1 - A)
    Z[:] = np.maximum(Z * (1 - .4 * a), a * (.35 + .55 * fine + .35 * mid)); np.clip(A, 0, .965, out=A)


def wipe(sh, r, cx, cy, rx, ry, ang):
    """a hand has rubbed a hole into it: strokes, an edge of pushed-up frost, runs of water below"""
    H, W = sh.A.shape; X = np.arange(W, dtype=np.float32)[None] / PX - cx; Y = np.arange(H, dtype=np.float32)[:, None] / PX - cy; c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang)); u, v = (X * c + Y * s), (-X * s + Y * c)
    n = noise(r, (H, W), PX * 3.2, 4); line = np.interp(v.ravel(), np.linspace(-ry * 1.6, ry * 1.6, 60), nd.gaussian_filter1d(r.normal(0, 1, 60), .8)).reshape(v.shape).astype(np.float32)      # each finger ends somewhere else
    d = np.sqrt((u / (rx * (1 + .13 * line))) ** 2 + (v / ry) ** 2) + (n - .5) * .22; m = 1 / (1 + np.exp(np.clip((d - 1) * 17, -40, 40))); patch = noise(r, (H, W), PX * 2.2, 3); ridge = np.exp(-((d - 1.06) / .07) ** 2) * noise(r, (H, W), PX * .35, 2) * np.clip((patch - .42) * 3.2 + .45 * np.clip(v / ry, 0, 1), 0, 1)
    breath = np.exp(-np.clip(d - 1, 0, 9) ** 2 / .55) * (.20 + .34 * noise(r, (H, W), PX * 1.4, 5)); np.maximum(sh.A, breath, out=sh.A)          # breath had frozen there before it was wiped
    smear = np.clip(.5 + .5 * line, 0, 1) * np.clip(1.25 - np.abs(d), 0, 1); sh.A[:] = sh.A * (1 - .965 * m) + m * (.035 + .085 * smear * noise(r, (H, W), 9, 2)); sh.A[:] = np.clip(np.maximum(sh.A, ridge * .7), 0, .965); sh.H[:] = sh.H * (1 - m) + ridge * .55
    for k in range(3):                                                # melt water that ran down and cleared a thin line
        x = cx + r.uniform(-.65, .65) * rx; y = cy + ry * .75; L = r.uniform(3, 8); P = []
        for i in range(24): P.append((x + math.sin(i * .5 + k) * .08, y + L * i / 23)); x += r.normal(0, .03)
        T = np.zeros((H, W), np.uint8); cv2.polylines(T, [np.round(np.array(P) * PX).astype(np.int32)], False, 255, int(.22 * PX), cv2.LINE_AA); T = cv2.GaussianBlur(T, (0, 0), 2).astype(np.float32) / 255
        sh.A[:] = sh.A * (1 - .72 * T); sh.H[:] = sh.H * (1 - T) + T * .22


def cracks(sh, r, box, at, n):
    """a blow that did not go through: a crushed spot, long cracks out of it, a few that join them"""
    x0, y0, x1, y1 = box; H, W = sh.A.shape; T = np.zeros((H, W), np.uint8); F = np.zeros((H, W), np.float32); R = []; q = lambda P: np.round(np.asarray(P) * PX * 16).astype(np.int32)
    for k in range(n):
        a = 2 * math.pi * (k + r.uniform(-.3, .3)) / n; x, y = at; P = [(x, y)]; a0 = a
        while x0 < x < x1 and y0 < y < y1 and len(P) < 90:
            a += r.normal(0, .07) - (a - a0) * .1; a0 += r.normal(0, .012); d = r.uniform(.5, 1.3); x, y = x + math.cos(a) * d, y + math.sin(a) * d; P.append((min(max(x, x0), x1), min(max(y, y0), y1)))
        if r.random() < .22: P = P[:max(4, int(len(P) * r.uniform(.35, .7)))]
        R.append(P); cv2.polylines(T, [q(P)], False, 235, 2, cv2.LINE_AA, 4); cv2.polylines(T, [q(P[:max(2, len(P) // 3)])], False, 255, 3, cv2.LINE_AA, 4)
    for k in range(n):                                                # rings, broken, only between neighbours
        A_, B_ = R[k], R[(k + 1) % n]
        for m, chance in ((3, .6), (5, .3), (9, .14)):
            if m < min(len(A_), len(B_)) and r.random() < chance: j = min(len(B_) - 1, m + int(r.integers(-1, 2))); c = np.mean([A_[m], B_[j]], 0) + r.normal(0, .15, 2); cv2.polylines(T, [q([A_[m], c, B_[j]])], False, 200, 2, cv2.LINE_AA, 4)
        M = np.zeros((H, W), np.uint8); cv2.fillPoly(M, [q(np.array([at] + A_ + B_[::-1]))], 255, cv2.LINE_AA, 4); F += M.astype(np.float32) / 255 * r.uniform(0, .07)
    for k in range(60):
        a, d = r.uniform(0, 6.28), abs(r.normal(0, .5)); p = (at[0] + math.cos(a) * d, at[1] + math.sin(a) * d); s = r.uniform(.1, .32); cv2.fillPoly(T, [q([(p[0] + math.cos(v) * s, p[1] + math.sin(v) * s) for v in sorted(r.uniform(0, 6.28, 3))])], int(r.uniform(120, 255)), cv2.LINE_AA, 4)
    T = T.astype(np.float32) / 255; sh.A[:] = np.clip(np.maximum(sh.A + F, T * .9 + cv2.GaussianBlur(T, (0, 0), 5) * .28), 0, .965); sh.H[:] = np.maximum(sh.H, T * .9)


def make(name):
    """-> (sheet, random numbers) of one pane, drawn large"""
    size, v = name.split('_'); w, h = [float(q) for q in size.split('x')]; r = np.random.default_rng({'a': 11, 'b': 23, 'c': 37, 'x': 53}[v] + (100 if h > 50 else 0)); sh = Sheet(w, h); L = lights(w, h); one = len(L) == 1
    for k, b in enumerate(L):
        low = one or k > 1; hh = b[3] - b[1]; side = 1 if one else (-1 if k % 2 == 0 else 1); K = 1.0 if one else .62 if low else .42      # upper lights are small and stay clearer
        o = dict(a=dict(foot=25 * K, side=14 * K, top=7 * K, lean=.18 * side, rime=1.35 * K + .25),
                 b=dict(foot=(27 if side > 0 else 16) * K, side=(17 if side > 0 else 8) * K, top=8 * K, lean=(.75 if one else .5) * side, rime=1.3 * K + .2, sweep=[(1.0, .86, 206, 27 * K), (1.0, .62, 214, 22 * K), (.93, 1.0, 232, 25 * K)] if side > 0 else ()),
                 c=dict(foot=33 * K, side=21 * K, top=14 * K, lean=.1 * side, rime=1.9 * K + .3, n=1.15),
                 x=dict(foot=18 * K, side=10 * K, top=6 * K, lean=-.25 * side, rime=1.0 * K + .25))[v]; o['foot'] = min(o['foot'], hh * .62); grow(sh, r, b, o); rime(sh, r, b, o)
    if v == 'c': wipe(sh, r, *((21.5, 24.5, 9.5, 6.6, -14) if one else (33.0, 26.5, 7.4, 5.4, -12)))
    if v == 'x': cracks(sh, r, L[0] if one else L[2], (16.5, 25.0) if one else (12.0, 27.5), 13 if one else 11)
    return sh, r


def pictures(sh, r):
    """colour, trans, normal, rough as 0..1 arrays at the drawn size. Trans high = dust that hides what is behind (stock: the lead of cbble's window 255, clear glass 5)"""
    A = sh.A; f = noise(r, A.shape, 5, 2); b = noise(r, A.shape, PX * 5, 3); s = np.clip(A, 0, 1); t = np.clip(.80 + .16 * s + .05 * (f - .5) + .04 * (b - .5), 0, 1)
    col = np.stack([t * (.925 + .05 * s), t * (.965 + .02 * s), t], -1); hgt = cv2.GaussianBlur(sh.H, (0, 0), 1.4) + .35 * cv2.GaussianBlur(sh.H, (0, 0), 5)
    gx, gy = cv2.Sobel(hgt, cv2.CV_32F, 1, 0, ksize=3) / 8, cv2.Sobel(hgt, cv2.CV_32F, 0, 1, ksize=3) / 8; k = 7.0; n = np.stack([-gx * k, gy * k, np.ones_like(gx)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return col, A, n * .5 + .5, np.clip(.06 + .78 * cv2.GaussianBlur(A, (0, 0), 2), 0, 1)


SIZES = dict(color=1024, trans=1024, normal=1024, rough=512)
NAMES = ['%s_%s' % (s, v) for s in ('44x44', '44x56') for v in 'abcx']


def write(out, names=NAMES):
    from PIL import Image
    os.makedirs(out, exist_ok=True)
    for n in names:
        sh, r = make(n)
        for k, a in zip(('color', 'trans', 'normal', 'rough'), pictures(sh, r)):
            z = SIZES[k]; Image.fromarray(np.clip(cv2.resize(a.astype(np.float32), (z, z), interpolation=cv2.INTER_AREA) * 255 + .5, 0, 255).astype('uint8')).save('%s/cf_pane_%s_%s.png' % (out, n, k), optimize=True)
        m = sh.A[int(sh.HH * .3):int(sh.HH * .62), int(sh.W * .62):int(sh.W * .85)] if '44x44' in n else sh.A[int(sh.HH * .25):int(sh.HH * .55), int(sh.W * .3):int(sh.W * .7)]
        print('%s  mean %.2f, middle of a light %.2f' % (n, sh.A.mean(), m.mean()), flush=True)


if __name__ == '__main__': write(sys.argv[1], sys.argv[2:] or NAMES)
