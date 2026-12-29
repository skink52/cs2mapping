"""make_feet.py: what lies at the foot of free-standing walls and hangs on them in mg_coldfront: snow drifts with dead grass, posters, painted words, a pipe, a cable, planks, pallets, wire, bricks; concrete blocks
with worn edges; the stock conifer with snow on its branches.

  python tools/make_feet.py                sheets, materials, models, check   -> F:/CS2Offload/coldfront_extras_20261229/feet/addon
  python tools/make_feet.py models [name ...] | sheet | check | draw [name ...] [q=0]
Frame: x along the wall, the wall's face at y = 0, +y away from it, z up from the ground. Wood, iron, concrete and snow use the materials of make_props.py, grass those of make_green.py; two materials are new.
The conifer is Valve's cedar mesh and picture with snow added; it stays on the PC like everything under OUT. Not seen in CS2. AI-generated (Claude) for skink52."""
import json, math, os, sys
os.environ.setdefault('OMP_NUM_THREADS', '2'); os.environ.setdefault('OPENBLAS_NUM_THREADS', '2'); sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path[:0] = [HERE, ROOT + '/test/gen', os.path.dirname(os.path.dirname(ROOT)) + '/create']
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import make_props as MP, make_green as MG
BASE = os.environ.get('COLDFRONT_EXTRAS', 'F:/CS2Offload/coldfront_extras_20261229'); OUT = BASE + '/feet'; ADD = OUT + '/addon'; REL = 'models/coldfront/feet'; N = 2048; step, mix, noise, rot, unit = MP.step, MP.mix, MP.noise, MP.rot, MP.unit
LIT = BASE + '/litter/addon/materials/coldfront/litter/cf_lit_wall_%s.png'; BARK = 'materials/models/props/de_nuke/hr_nuke/foliage/cedar_bark_01.vmat'; TREE = 'models/props/de_nuke/hr_nuke/foliage/%s.vmdl_c'
CH = {'drA': (0, 0, 1024, 256), 'drB': (1024, 0, 1024, 256), 'bill_a': (0, 256, 320, 448), 'bill_b': (320, 256, 320, 448), 'bill_c': (640, 256, 320, 448), 'bill_d': (960, 256, 320, 448), 'bill_e': (1280, 256, 256, 448), 'net': (1536, 256, 512, 448),
      'stay': (0, 704, 512, 192), 'noshot': (512, 704, 512, 192), 'club': (1024, 704, 512, 192), 'love': (1536, 704, 512, 192), 'gate': (0, 896, 512, 128), 'nobill': (512, 896, 512, 128), 'depot': (1024, 896, 512, 128), 'nr': (1536, 896, 256, 128), 'nr2': (1792, 896, 256, 128)}
FROM = ('bill_a', 'bill_b', 'bill_c', 'bill_d', 'bill_e', 'stay', 'noshot', 'club', 'love', 'gate'); SHEET = (2048, 1024)
MAT = dict(feet=REL + '/cf_feet.vmat', cedar=REL + '/cf_feet_cedar.vmat', bark=BARK, green=MG.REL + '/cf_green.vmat', **{s: 'models/coldfront/out/cf_out_%s.vmat' % s for s in ('wood', 'soft', 'hard', 'snow')})


# ================================================================ pictures
def save(name, col, a, nm, rough, ao):
    d = ADD + '/' + REL + '/tex'; os.makedirs(d, exist_ok=True); f = lambda k, v: Image.fromarray((np.clip(v, 0, 1) * 255).astype('u1')).save('%s/%s_%s.png' % (d, name, k))
    f('color', col); f('mask', a); f('normal', nm); f('rough', rough); f('ao', ao)


def normal(h, k): gx, gy = np.gradient(h, axis=1) * k, np.gradient(h, axis=0) * k; n = np.stack([-gx, -gy, np.ones_like(h)], -1); return unit(n) * .5 + .5


def words(w, h, rows, col, seed, worn=.17):
    """stencilled paint: letters with worn spots"""
    im = Image.new('L', (w * 2, h * 2)); d = ImageDraw.Draw(im)
    for t, y, s in rows:
        q = s * 2; f = ImageFont.truetype('C:/Windows/Fonts/STENCIL.TTF' if os.path.exists('C:/Windows/Fonts/STENCIL.TTF') else 'C:/Windows/Fonts/arialbd.ttf', q)
        while d.textlength(t, font=f) > w * 1.9: q -= 2; f = f.font_variant(size=q)
        d.text((w, y * h * 2), t, font=f, fill=255, anchor='mm')
    a = np.asarray(im.resize((w, h), Image.LANCZOS)) / 255.0; a = a * step(worn, worn + .15, noise(h, w, 5, seed, 3, .6) * .5 + noise(h, w, 40, seed + 1, 3) * .5); return np.broadcast_to(MP.rgb(col), (h, w, 3)) * (.85 + .3 * noise(h, w, 24, seed + 2))[..., None], a


def sheet():
    W, H = SHEET; C, A, B, R, O = np.full((H, W, 3), .55, 'f4'), np.zeros((H, W), 'f4'), np.zeros((H, W), 'f4'), np.full((H, W), .88, 'f4'), np.ones((H, W), 'f4')
    c0 = np.asarray(Image.open(MP.SNOWPIC + 'cf_w_snow_color.png').convert('RGB').resize((1024, 1024)), 'f4') / 255
    for i, k in enumerate(('drA', 'drB')):
        x, y, w, h = CH[k]; v = np.linspace(0, 1, h)[:, None]; u = np.linspace(-1, 1, w)[None]; n1, n2 = noise(h, w, 46, 41 + i, 4, .6), noise(h, w, 9, 51 + i, 3, .7); f = n1 * .55 + n2 * .45; e = v + .10 * np.abs(u) ** 6; a = step(-.01, .01, 1.05 - e * 1.02 - (f - .28) * np.clip((e - .60) / .4, 0, 1) * 1.15)
        s = c0[300 * i:300 * i + h, :w]; s = mix(s, np.broadcast_to(s.mean((0, 1)), s.shape), .35); dirt = step(.55, .95, e + (n1 - .5) * .5) * .30 + step(.62, .85, n2 * .5 + n1 * .5) * .10; s = mix(s, np.broadcast_to(MP.rgb('8d857a'), s.shape), dirt)
        C[y:y + h, x:x + w] = s; A[y:y + h, x:x + w] = a; B[y:y + h, x:x + w] = noise(h, w, 60, 61 + i, 4, .5, .5) * 5 + n2 * .8
    lc, lm = (np.asarray(Image.open(LIT % k).convert('RGB' if k == 'color' else 'L'), 'f4') / 255 for k in ('color', 'mask')); import make_litter as ML
    for k in FROM:
        a, b, w, h = ML.WALL[k][:4]; s = lm.shape[0] / ML.N; assert s == 1, s; x, y, w1, h1 = CH[k]; h2 = min(h, h1); C[y:y + h2, x:x + w] = lc[b:b + h2, a:a + w]; m = lm[b:b + h2, a:a + w]; A[y:y + h2, x:x + w] = np.clip(m * (1.0 if 'bill' in k else 1.25), 0, 1); B[y:y + h2, x:x + w] = m * (1.5 if 'bill' in k else .3)
    for k, rows, col, sd in (('nobill', (('PLAKATE ANKLEBEN', .30, 54), ('VERBOTEN', .72, 54)), '23211f', 71), ('depot', (('LAGER 3', .5, 104),), 'c9c4b6', 74), ('nr', (('17', .5, 110),), 'c9c4b6', 77), ('nr2', (('B 4', .5, 104),), '2a2826', 80)): x, y, w, h = CH[k]; C[y:y + h, x:x + w], A[y:y + h, x:x + w] = words(w, h, rows, col, sd, .02 if k[:2] == 'nr' else .12)
    x, y, w, h = CH['net']; X, Y = np.meshgrid(np.arange(w), np.arange(h)); t = 32; d = np.minimum(np.abs((X + Y) % t - t / 2), np.abs((X - Y) % t - t / 2)); a = step(5.0, 3.4, d); C[y:y + h, x:x + w] = mix(np.broadcast_to(MP.rgb('6f7273'), (h, w, 3)), np.broadcast_to(MP.rgb('6b4029'), (h, w, 3)), step(.45, .7, noise(h, w, 60, 91, 4))); A[y:y + h, x:x + w] = a; B[y:y + h, x:x + w] = a * 2; R[y:y + h, x:x + w] = .6
    save('cf_feet', C, A, normal(B, 1.0), R, O); cedar_sheet(); material()


def cedar_sheet():
    """2048 square: upper left the stock branch, upper right the snow lying on that same branch, lower left the stock far tree with snow painted on, lower right
    our own snowy conifer seen from two sides (portrait), for its far meshes"""
    D = OUT + '/ref/'; os.makedirs(D, exist_ok=True)
    if not os.path.exists(D + 'card.png'):
        import ground_mats as GM
        for m, k in (('cedar_branch_01', 'branch'), ('cedar_tree_card_01', 'card')): GM.image(GM.params('materials/models/props/de_nuke/hr_nuke/foliage/%s.vmat' % m)[1]['g_tColor'], 1024)[0].convert('RGBA').save(D + k + '.png')
    from scipy import ndimage as nd; C, A, B = np.full((N, N, 3), .3, 'f4'), np.zeros((N, N), 'f4'), np.zeros((N, N), 'f4'); br, cd = (np.asarray(Image.open(D + k + '.png'), 'f4') / 255 for k in ('branch', 'card')); H = 1024; w = np.array((.80, .835, .87), 'f4')
    a = br[..., 3]; n1, n2 = noise(H, H, 26, 5, 3, .6), noise(H, H, 90, 6, 3); dust = step(.52, .74, n1 * .7 + n2 * .3) * .55; C[:H, :H] = mix(br[..., :3] * .92, np.broadcast_to(w * .92, (H, H, 3)), dust); A[:H, :H] = step(.25, .45, a)            # some frost on the green itself
    full = nd.gaussian_filter(a, 9); blob = full * 1.5 + (n1 - .5) * .9 + (n2 - .5) * .35; m = step(.66, .70, blob) * step(.10, .2, full); th = nd.gaussian_filter(m, 7); lit = nd.gaussian_filter(th, 3); C[:H, H:] = w * (.80 + .22 * np.clip(lit, 0, 1) - .10 * (1 - step(.3, .9, th)))[..., None] * (.96 + .08 * noise(H, H, 7, 8))[..., None]; A[:H, H:] = m; B[:H, H:] = lit * 7; B[:H, :H] = a * 1.2
    a = cd[..., 3]; g = cd[..., :3].mean(-1); up = np.clip(nd.gaussian_filter(a, 3) - np.roll(nd.gaussian_filter(a, 3), 9, 0), 0, 1); lay = noise(H, H, 34, 11, 4, .6, .55) * .6 + noise(H, H, 11, 12, 3, .6, .5) * .4; hue = cd[..., 1] - cd[..., 2]; leaf = step(-.01, .05, hue) * step(.3, .5, a)
    s = np.clip(step(.47, .60, lay + up * .5 + (g - .32) * .45), 0, 1) * leaf; C[H:, :H] = mix(cd[..., :3], w * (.80 + .22 * lay)[..., None], s * .93); A[H:, :H] = a; B[H:, :H] = s * 3
    for y in (slice(0, H), slice(H, N)):                                      # colour runs on under the cut edge, no dark or pink seams
        for x in (slice(0, H), slice(H, N)): q, m_ = C[y, x], A[y, x] > .4; i = nd.distance_transform_edt(~m_, return_distances=False, return_indices=True) if m_.any() else None; C[y, x] = q[i[0], i[1]] if i is not None else q
    rgb, a = portrait(C, A); C[H:, H:] = rgb; A[H:, H:] = a
    save('cf_feet_cedar', C, A, normal(B, 1.0), np.full((N, N), .86, 'f4'), np.ones((N, N), 'f4'))


def material():
    import modelio
    for n, what, surf in (('cf_feet', 'drift edges, posters, painted words, wire', 'snow'), ('cf_feet_cedar', 'conifer with snow, after the stock cedar', 'foliage')): t = REL + '/tex/' + n + '_%s.png'; modelio.write_vmat(ADD, REL + '/%s.vmat' % n, {k: t % k for k in ('color', 'normal', 'rough', 'ao')}, 'mg_coldfront: %s (tools/make_feet.py, AI-generated)' % what, alpha=t % 'mask', backfaces=True, extra=['SystemAttributes', '{', '\tPhysicsSurfaceProperties "%s"' % surf, '}'])


# ================================================================ parts
class Mesh(MP.Mesh):
    def fuv(self, k, u, v): x, y, w, h = CH[k]; return np.stack([(x + 1.5 + np.asarray(u) * (w - 3)) / SHEET[0], (y + 1.5 + np.asarray(v) * (h - 3)) / SHEET[1]], -1)

    def grid(self, G, UV, slot='feet', flip=False, ang=80, nm=None):
        a, b = G.shape[:2]; i = np.arange(a * b).reshape(a, b); q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4); t = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]]); t = t[:, ::-1] if flip else t; P = G.reshape(-1, 3)[t]; ok = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) > 1e-3
        self.add(P[ok], UV.reshape(-1, 2)[t][ok], slot, None if nm is None else np.broadcast_to(nm, P[ok].shape), ang)

    def flat(self, k, c, w, h, turn=0.0, n=(3, 2, 1), y=.3, curl=0.0, m=None):
        """a picture upright on the wall (front +y): c = (x, z) of its middle. +x of the picture runs to -x of the wall, so it reads right from the front"""
        g = n[self.q]; g2 = (m or n)[self.q]; s, t = np.meshgrid(np.linspace(0, 1, g + 1), np.linspace(0, 1, g2 + 1), indexing='ij'); X, Z = -(s - .5) * w, (.5 - t) * h; a = math.radians(turn); co, si = math.cos(a), math.sin(a); lift = curl * np.clip((s * .6 + t * .8) - .85, 0, 1) ** 2 * 12
        G = np.stack([c[0] + X * co - Z * si, y + lift, c[1] + X * si + Z * co], -1); self.grid(G, self.fuv(k, s, t), flip=True)

    def tufts(self, L, D, H, n, seed, chs=('grass', 'grass', 'grass', 'thistle', 'flower'), top=None):
        """dead grass and stalks that stand out of the snow"""
        G = MG.Mesh(self.q, seed); r = G.r; k = (n, max(2, n // 2), max(1, n // 4))[self.q]
        for i in range(k): x = r.uniform(-L * .43, L * .43); y = r.uniform(2.5, D * .5); ch = chs[r.integers(len(chs))]; h = r.uniform(.6, 1.0) * H * (1.25 if ch != 'grass' else .85); a = r.uniform(0, math.pi); z = (top(x, y) if top else 0) - 1.5; d = unit(np.array((r.uniform(-.25, .25), r.uniform(0, .28), 1.0))); G.card(ch, np.array((x, y, z)), d, np.array((math.cos(a), math.sin(a), 0)), h)
        P, NN, U, S = G.done(); self.P.append(P); self.N.append(NN); self.U.append(U); self.S += ['green'] * len(P)


def drift(L, D, H, seed, side='drA', skew=0.0, grass=5, gh=20.0):
    """wind-blown snow against a wall: hollow towards the open side, ripples, its rim runs under the ground and breaks up"""
    def f(M):
        nx, ny = ((22, 9), (11, 5), (6, 3))[M.q]; r = np.random.default_rng(seed); p = r.uniform(0, 6.28, 6); t = np.linspace(-1, 1, nx + 1); t = np.sign(t) * np.abs(t) ** .9; v = np.linspace(0, 1, ny + 1)
        env = lambda t: np.clip(1 - np.abs((t - skew) / (1 + np.where(t > skew, -skew, skew))) ** 2.3, 0, 1); wave = lambda t: 1 + .16 * np.sin(t * 4.1 + p[0]) + .10 * np.sin(t * 9.3 + p[1])
        hz = lambda t, v: H * env(t) ** .8 * wave(t) * np.maximum(0, (1 - v)) ** 1.55 * (1 + .10 * np.sin(v * 9 + t * 5 + p[2])) + .9 * env(t) * (1 - v) - 1.1 * v ** 3 - .9 * (1 - env(t))
        dep = lambda t: D * (.30 + .70 * env(t) ** .6) * (1 + .13 * np.sin(t * 5.3 + p[3]) + .07 * np.sin(t * 12 + p[4])); T, V = np.meshgrid(t, v, indexing='ij'); X = T * L / 2 + 3 * np.sin(V * 3 + p[5]) * V; Y = -1.2 + (dep(T) + 1.2) * V; G = np.stack([X, Y, hz(T, V)], -1); M.grid(G, M.fuv(side, (T + 1) / 2, V), flip=False)
        if grass: M.tufts(L, D, gh, grass, seed + 9, top=lambda x, y: float(hz(np.array(x / L * 2), np.array(min(1, y / float(dep(np.array(x / L * 2))))))))
        M.hbox(-L * .4, L * .4, 0, D * .5, -2, H * .5)
    return f


def bills(which, seed):
    def f(M):
        r = np.random.default_rng(seed); n = len(which); w = 27.0
        for i, k in enumerate(which): h = w * 448 / 320 if k != 'bill_e' else w * .8 * 448 / 256; M.flat(k, (((n - 1) / 2 - i) * (w - 1.5) + r.uniform(-1, 1), r.uniform(-2.5, 2.5)), w if k != 'bill_e' else w * .8, h, r.uniform(-3, 3), (4, 2, 1), .28 + .07 * i, r.uniform(.15, .5))
        M.hbox(-n * w / 2, n * w / 2, 0, 1, -18, 18)
    return f


def paint(k, w): return lambda M: (M.flat(k, (0, 0), w, w * CH[k][3] / CH[k][2], 0, (4, 2, 1), .22, m=(2, 1, 1)), M.hbox(-w / 2, w / 2, 0, 1, -6, 6))


def board(M):
    """a wooden board for notices hung over the wall's top on two wires: stands on uneven panels where paper would not hold. Origin = middle of the board"""
    r = M.r
    for k in range(4): M.box((r.uniform(-.8, .8), 1.7, 17 - k * 11.4), (66, 11.0, 1.5), 'board%d' % r.integers(4), 'plankend', rot(0, 0, 90), .3)
    for x in (-24, 24): M.box((x, .5, 0), (47, 4.4, 1.0), 'board1', 'plankend', np.array([(0, 0, 1.0), (1.0, 0, 0), (0, 1.0, 0)]).T, .2)
    M.flat('bill_e', (13, 0), 22, 38, 2, (3, 2, 1), 2.75, .4); M.flat('bill_c', (-14, 1), 27, 37.8, -2, (3, 2, 1), 2.8, .3); M.snow((0, 2, 22), 66, 4.4, 1.6, 0, (8, 3), over=.4)
    if M.q < 2: [M.tube((x, 1.8, 20), (x * .97, .5, 60), .35, n=5, side='rust', cap='rust', rep=0) for x in (-24, 24)]
    M.hbox(-33, 33, 0, 4, -23, 23)


def pipe(M):
    """a rusty pipe that leaves the wall, runs along it on three brackets, dips and goes back in; snow on its back"""
    L, y = 156.0, 6.5; pts = [(-L / 2, -2, 0), (-L / 2, y, 0), (24, y, -.6), (24, y, -26), (L / 2, y, -26.6), (L / 2, -2, -26.6)]
    for a, b in zip(pts, pts[1:]): M.tube(a, b, 2.7, n=12, seg=1, side='rust', cap='rust', rep=1)
    if M.q < 2:
        for p in pts[1:-1]: M.lathe([(0, -3.2), (2.6, -2.6), (3.5, -1), (3.5, 1), (2.6, 2.6), (0, 3.2)], 10, 'rust', p)
        for x, z in ((-52, 0), (-8, 0), (52, -26.4)): M.box((x, 1.0, z), (4, 1.4, 11), 'rust', 'rust', None, .2); M.box((x, 4.6, z - 3.5), (2.2, 8, 1.2), 'rust', 'rust'); M.lathe([(3.1, -1.2), (3.3, -1.2), (3.3, 1.2), (3.1, 1.2)], 10, 'rust', (x, y, z), rot(0, 90))
        for x in (-L / 2, L / 2): M.lathe([(2.6, 0), (5.2, 0), (5.2, 1.0), (2.6, 1.4)], 10, 'rust', (x, 0, 0 if x < 0 else -26.6), np.array([(1.0, 0, 0), (0, 0, -1.0), (0, 1.0, 0)]).T)
    M.snowbar((-L / 2 + 5, y, .3), (20, y, 0), 2.7, 1.5); M.snowbar((29, y, -26.2), (L / 2 - 5, y, -26.4), 2.7, 1.5); M.hbox(-L / 2, L / 2, 0, 9, -30, 3)


def cable(M):
    """two cables on clips that sag between them, a grey box, one of them goes down into the ground. Origin on the ground"""
    L = 168.0; xs = np.linspace(-L / 2, 46, 7); z = 74.0
    for d in (0, 2.6):
        for a, b in zip(xs, xs[1:]):
            n = (4, 2, 1)[M.q]; t = np.linspace(0, 1, n + 1); q = [(a + (b - a) * k, 4.9, z - d - (2.6 + 1.2 * d) * 4 * k * (1 - k)) for k in t]
            for p0, p1 in zip(q, q[1:]): M.tube(p0, p1, .75, n=6, side='black', cap='black', caps=(0, 0), rep=0)
        M.tube((50.1 + d * .7, 3.6, z - 9), (50.1 + d * .7, 3.6, 24), .75, n=6, side='black', cap='black', rep=0)
    M.box((46 + 3, 3.8, z - 1), (15, 8.0, 18), 'zinc', 'zinc', None, .7); M.snow((49, 3.8, z + 8), 14, 8, 1.4, n=(5, 3), over=.2); M.box((-L / 2, 3.4, z - 1.2), (8, 7.4, 9), 'zinc', 'zinc', None, .6); M.snow((-L / 2, 3.4, z + 3.3), 7.6, 7, 1.0, n=(4, 3), over=.1)
    if M.q < 2: [M.box((x, 2.9, z - 1.2), (1.8, 6.4, 6.2), 'rust', 'rust') for x in xs[1:-1]]; M.tube((51, 3.6, -6), (51, 3.6, 26), 1.9, n=8, side='rust', cap='rust', rep=0); [M.box((51, 2.4, h), (7, 4.8, 1.8), 'rust', 'rust') for h in (8, 22)]
    M.hbox(-L / 2, L / 2, 0, 3, z - 8, z + 2); M.hbox(41, 57, 0, 7, z - 11, z + 8)


def lean(L, out, y0=0.0):
    """frame of something long that stands at y = out on the ground and leans with its top on the wall: angle, its own way up, the way off the wall"""
    a = math.asin(min(.95, (out - y0) / L)); return a, np.array((0, -math.sin(a), math.cos(a))), np.array((0, math.cos(a), math.sin(a)))


def planks(M):
    for i, (x, L, w, o, t) in enumerate(((-15, 98, 9.5, 24, 1.8), (-4.5, 104, 9, 25, 1.8), (6, 88, 10, 22, 1.8), (-8, 92, 8.5, 29, 1.8), (19, 76, 7, 20, 3.4))):
        a, u, n = lean(L, o); s = math.radians((-3, 2, 4, 7, -9)[i]); u2 = unit(u + np.array((math.sin(s), 0, 0))); R = np.stack([u2, unit(np.cross(n, u2)), n], -1); c = np.array((x, o, 0)) + u2 * L / 2 + n * (t / 2 + .6 + (1.6 if i == 3 else 0)) - u2 * 1.0; M.box(c, (L, w, t), 'board%d' % (i % 4), 'plankend', R, .3)
    M.box((2, 27, .8), (84, 9, 1.8), 'board2', 'plankend', rot(8, 1), .3); M.snow((2, 27, 1.4), 78, 8, 1.5, 8, (8, 3), over=.2); M.snow((0, 22, -.4), 58, 13, 2.6, 0, (8, 4)); M.hull([(x, y, z) for x in (-22, 24) for y, z in ((0, 0), (30, 0), (0, 96), (3, 98))])


def pallets(M):
    """three flat pallets: two lean on the wall, one lies before them"""
    for x, o in ((-14, 14), (-9, 21)):
        a, u, n = lean(46, o); m = len(M.P); MP.pallet(M, 0, 0, 0, 46, 46); R = np.stack([u, np.cross(n, u), n], -1); c = np.array((x, o, 0)) + u * 23 + n * .3
        for i in range(m, len(M.P)): M.P[i] = M.P[i] @ R.T + c; M.N[i] = M.N[i] @ R.T
    m = len(M.P); MP.pallet(M, 0, 0, 0, 46, 38); R = rot(-14)
    for i in range(m, len(M.P)): M.P[i] = M.P[i] @ R.T + np.array((40, 24, 0)); M.N[i] = M.N[i] @ R.T
    M.snow((40, 24, 5.2), 42, 35, 2.6, -14, (8, 6), over=0); M.snow((-12, 16, -.6), 44, 12, 2.6, 0, (7, 4)); M.hull([(x, y, z) for x in (-38, 14) for y, z in ((0, 0), (24, 0), (0, 44), (5, 45))]); M.hbox(18, 62, 4, 44, 0, 6)


def wire(M):
    """fence wire: one roll stands, one lies, three iron posts lean"""
    def roll(c, h, R):
        n = (14, 9, 6)[M.q]
        for rr in (9.5, 7.8, 6.0)[:3 - M.q]:
            t = np.linspace(0, 2 * math.pi, n + 1); G = np.stack([np.stack([rr * np.cos(t), rr * np.sin(t), np.full(n + 1, z)], -1) for z in (0, h)]) @ R.T + np.array(c, float); U = np.stack(np.broadcast_arrays(np.linspace(.02, .98, n + 1)[None], np.array((.97, .03))[:, None]), -1); M.grid(G, M.fuv('net', U[..., 0], U[..., 1]), flip=True)
    x_ = unit(np.array((1.0, .1, 0))); roll((-20, 11.5, 0), 54, rot(0, 0, 3)); roll((-6, 27, 9.4), 52, np.stack([(0, 0, 1.0), np.cross(x_, (0, 0, 1.0)), x_], -1)); M.snow((20, 29, 17.5), 46, 9, 2.0, 6, (8, 3), over=0)
    for i, (x, L, o) in enumerate(((16, 92, 17), (22, 88, 20), (30, 94, 15))): a, u, n = lean(L, o); u = unit(u + np.array(((.02, -.05, .09)[i], 0, 0))); M.tube(np.array((x, o, -1.0)) + n * 1.6, np.array((x, o, 0)) + u * L + n * 1.6, 1.5, n=8, side='rust', cap='rust', rep=0)
    M.hbox(-30, -10, 1, 21, 0, 54); M.hbox(-6, 46, 18, 37, 0, 19)


def bricks(M):
    """old bricks put aside for the next repair: courses laid crosswise, some fallen"""
    r = np.random.default_rng(3); l, w, h = 10.0, 4.8, 3.0
    if M.q == 2: M.box((0, 13, 13), (52, 21, 26), 'rust', 'rust')
    else:
        for z in range(9):
            n = 10 - (z > 6) * 3 - (z > 7) * 3
            if M.q: M.box((-26 + n * 2.6, 13, (z + .5) * h), (n * 5.2 - .4, 20.5, h - .15), 'rust', 'rust'); continue
            for i in range(n):
                for j in (0, 1): M.box((-26 + (i + .5) * 5.2 + r.uniform(-.2, .2), 8 + j * 10.3 + r.uniform(-.4, .4), (z + .5) * h), (l, w, h - .1), 'rust', 'rust', rot(90 + r.uniform(-3, 3)), 0, 'z')
        for x, y, a, z in ((31, 14, 25, 1.4), (35, 20, 70, 1.4), (29, 24, -10, 1.4), (33, 16, 100, 4.2)): M.box((x, y, z), (l, w, h), 'rust', 'rust', rot(a), .2)
    M.snow((8, 13, 21), 34, 20, 2.2, 0, (7, 5), over=.3); M.snow((-18, 13, 27), 17, 20, 2.2, 0, (5, 5), over=0) if M.q < 2 else None; M.hbox(-26, 26, 2, 24, 0, 27)


def block(seed, cap):
    """concrete weight in the frame of the stock block it stands for: 40 x 128 x 46, long along y; corners knocked off, edges worn, two lifting irons"""
    def f(M):
        r = np.random.default_rng(seed); g = (4.6, 14, 60)[M.q]; planes = []
        for sx in (-1, 1):
            for sy in (-1, 1):
                for z in (0, 1): n = unit(np.array((sx * r.uniform(.4, 1), sy * r.uniform(.5, 1.1), (1 if z else -1) * r.uniform(.3, 1.1)))); q = np.array((sx * 64, sy * 20, 46.0 * z)); planes.append((n, n @ q - r.uniform(.6, 2.6) * (2.0 if r.random() < .3 else 1)))
        for sy in (-1, 1): x = r.uniform(-44, 44); n = unit(np.array((r.uniform(-.2, .2), sy, .9))); planes.append((n, n @ np.array((x, sy * 20, 46)) - 1.0))
        ph = r.uniform(0, 6.28, 6)
        def warp(p):
            q = np.clip(p, (-62.6, -18.6, 1.4), (62.6, 18.6, 44.6)); d = p - q; m = np.linalg.norm(d, axis=-1, keepdims=True); p = q + d / np.maximum(m, 1e-6) * np.minimum(m, 1.4 + .5 * np.sin(p[..., :1] * .5 + ph[0]) * np.sin(p[..., 2:] * .4 + ph[1]))
            for n, c in planes: e = np.maximum(0, p @ n - c); p = p - e[..., None] * n * (1 + .25 * np.sin(p[..., :1] * 1.3 + ph[2]))
            return p
        for ax in range(3):
            for sg in (-1, 1):
                i, j = [(1, 2), (0, 2), (0, 1)][ax]; lo, hi = np.array((-64.0, -20, 0)), np.array((64.0, 20, 46)); cut = lambda k: np.unique(np.concatenate([[lo[k], lo[k] + 1.4, hi[k] - 1.4, hi[k]], np.linspace(lo[k] + 4, hi[k] - 4, max(2, int((hi[k] - lo[k]) / g)))])) if M.q < 2 else np.array((lo[k], hi[k]))
                a, b = cut(i), cut(j); G = np.zeros((len(a), len(b), 3)); G[..., ax] = hi[ax] if sg > 0 else lo[ax]; G[..., i] = a[:, None]; G[..., j] = b[None]; ch = 'concrete'; s, x, y, W, H = M.CH[ch]; k_ = min(9.0, .94 * H / (b[-1] - b[0]), .94 * W / (a[-1] - a[0])); u0, du, v0, dv = M.span(ch, a[-1] - a[0], b[-1] - b[0], k_); U = np.stack(np.broadcast_arrays((u0 + du * (a - a[0]) / (a[-1] - a[0]))[:, None], (v0 + dv * (1 - (b - b[0]) / (b[-1] - b[0])))[None]), -1)
                M.quads(warp(G) @ rot(90).T, U, ch, 50, flip=(sg > 0) == (ax == 1))
        if M.q < 2:
            for x in (-34, 34): p = [(0, x - 5, 44), (0, x - 4, 49), (0, x + 4, 49), (0, x + 5, 44)]; [M.tube(a, b, .8, n=6, side='rust', cap='rust', rep=0) for a, b in zip(p, p[1:])] if cap else M.box((0, x, 45.9), (12, 5, .5), 'rust', 'rust', rot(90), 0, 'z')
        if cap: M.snow((0, 0, 44.6), 124, 37, 2.4, 90, (12, 6), over=-.5)
        M.hbox(-20, 20, -64, 64, 0, 46)
    return f


def ctri():
    f = OUT + '/ref/cedar.json'
    if not os.path.exists(f): import ground_view as GV; b = json.load(open(GV.CACHE + '/props2.json')); os.makedirs(OUT + '/ref', exist_ok=True); json.dump({m: b[TREE % m] for m in ('cedar_tree_small_03', 'cedar_tree_card_01')}, open(f, 'w'))
    return json.load(open(f))


AXIS, SPAN, FOOT, TALL = (-2.0, -3.3), 176.5, -7.0, 353.0                    # the frame of the conifer's portraits: middle, width, lowest point, height


def portrait(C, A):
    """the near conifer drawn flat from +y and from +x into two tiles of 512 x 1024: colour without light, a little darker towards the trunk -> (colour, mask)"""
    import moderngl, ground_mats as GM; from scipy import ndimage as nd; f = OUT + '/ref/bark.png'
    if not os.path.exists(f): GM.image(GM.params(BARK)[1]['g_tColor'], 512)[0].convert('RGB').save(f)
    g = moderngl.create_standalone_context(require=330); P, NN, U, S = mesh('spruce', 0).done(); W, H = 2048, 4096; rgb, al = np.zeros((1024, 1024, 3), 'f4'), np.zeros((1024, 1024), 'f4')
    def tex(a): a = (np.clip(a, 0, 1) * 255).astype('u1'); t = g.texture(a.shape[1::-1], a.shape[2], np.ascontiguousarray(a).tobytes()); t.build_mipmaps(); return t
    T = {'cedar': tex(np.dstack([C, A])), 'bark': tex(np.asarray(Image.open(f).convert('RGBA'), 'f4') / 255)}
    pr = g.program(vertex_shader='#version 330\nin vec3 p; in vec2 t; out vec2 T; out float r; uniform vec3 s, d; uniform vec4 c; void main(){ T = t; vec3 q = p - vec3(c.xy, 0.); r = length(q.xy); gl_Position = vec4(dot(q, s) / c.z * 2., (p.z - c.w) / %f * 2. - 1., -dot(q, d) / 200., 1.); }' % TALL,
        fragment_shader='#version 330\nin vec2 T; in float r; out vec4 o; uniform sampler2D tx; void main(){ vec4 q = texture(tx, T); if(q.a < .5) discard; o = vec4(q.rgb * mix(.90, 1.06, clamp(r / 45., 0., 1.)), 1.); }')
    fb = g.framebuffer([g.renderbuffer((W, H))], g.depth_renderbuffer((W, H))); fb.use(); g.enable(moderngl.DEPTH_TEST); pr['c'] = (*AXIS, SPAN, FOOT)
    for k, (s, d) in enumerate((((-1, 0, 0), (0, 1, 0)), ((0, 1, 0), (1, 0, 0)))):
        fb.clear(0, 0, 0, 0, 1.); pr['s'], pr['d'] = s, d
        for m in ('cedar', 'bark'):
            i = S == m; T[m].use(0); g.vertex_array(pr, [(g.buffer(np.concatenate([P[i].reshape(-1, 3), U[i].reshape(-1, 2)], 1).astype('f4').tobytes()), '3f 2f', 'p', 't')]).render()
        I = np.frombuffer(fb.read(components=4), 'u1').reshape(H, W, 4)[::-1].astype('f4') / 255; I = I.reshape(1024, 4, 512, 4, 4).mean((1, 3)); a = I[..., 3]; c = I[..., :3] / np.maximum(a, 1e-3)[..., None]
        n = nd.distance_transform_edt(a < .3, return_distances=False, return_indices=True); rgb[:, k * 512:k * 512 + 512], al[:, k * 512:k * 512 + 512] = c[n[0], n[1]], np.clip(a * 1.15, 0, 1)
    return rgb, al


def cards(M):
    """the two portraits, crossed in the trunk, 8 triangles; normals run outwards so that the light falls round it"""
    for k, (s, d) in enumerate((((-1.0, 0, 0), (0, 1.0, 0)), ((0, 1.0, 0), (1.0, 0, 0)))):
        s, d = np.array(s), np.array(d); G = np.array([[(*AXIS, z) + s * u * SPAN * .43 for z in (FOOT + TALL, FOOT)] for u in (-1, 0, 1)]); T = np.array([[(.75 * (k == 1) + .5 * (k == 0) + .25 * (.5 + u * .43), v) for v in (.501, .999)] for u in (-1, 0, 1)])
        q = [[(a, 0), (a, 1), (a + 1, 1)] for a in (0, 1)] + [[(a, 0), (a + 1, 1), (a + 1, 0)] for a in (0, 1)]; P, U = (np.array([[X[i] for i in t] for t in q]) for X in (G, T)); out = P - (*AXIS, 0); M.add(P, U, 'cedar', unit(out * (1, 1, 0) + d * 40 + (0, 0, 60.0)))


def spruce(M):
    """the stock conifer; over every branch that is not upright a second leaf of snow a little higher. Farther meshes: fewer and larger branches"""
    if M.q > 1: cards(M)                                 # far off: two crossed pictures of the tree carry the shape, with some real branches (about 600 u) or alone (1,700 u). Trunk in the picture: one material
    if M.q == 3: return
    J = ctri()['cedar_tree_small_03']; r = np.random.default_rng(8)
    for g in J:
        P, T, I = np.array(g['P']).reshape(-1, 3), np.array(g['T']).reshape(-1, 2), np.array(g['I'], int).reshape(-1, 3)
        if 'bark' in g['material']:
            if M.q == 2: continue
            I = I if M.q == 0 else I[(P[I][:, :, 2].max(1) < (260, 200)[M.q - 1])]; I = I if M.q < 2 else I[:40]; M.add(P[I], T[I], 'bark', ang=60); continue
        _, w = np.unique(np.round(np.c_[P, T], 3), axis=0, return_inverse=True); w = w.ravel(); lab = np.arange(w.max() + 1); E = w[I]
        while 1:
            m = lab[E].min(1); new = lab.copy(); np.minimum.at(new, E.ravel(), np.repeat(m, 3)); new = new[new]
            if (new == lab).all(): break
            lab = new
        L = lab[E[:, 0]]; ids = np.unique(L); keep = r.permutation(ids); share = (1.0, .5, .13)[M.q]; keep = set(keep[:int(len(ids) * share)].tolist()); big = (1, 1.28, 1.0)[M.q]
        for i in ids.tolist():
            if i not in keep: continue
            Q, U = P[I[L == i]], np.clip(T[I[L == i]], .004, .996); c = Q.reshape(-1, 3).mean(0); Q = c + (Q - c) * big; n = np.cross(Q[:, 1] - Q[:, 0], Q[:, 2] - Q[:, 0]); n = unit(n * np.sign(n[:, 2:] + 1e-9)); mid = unit(Q.reshape(-1, 3) - (-2.0, -4.0, c[2] - 25)).reshape(Q.shape); nm = unit(mid + (0, 0, .35)); M.add(Q, U * .5, 'cedar', nm)
            flat = n[:, 2] > .16
            if flat.any(): e = np.einsum('ij,ij->i', np.cross(Q[:, 1] - Q[:, 0], Q[:, 2] - Q[:, 0]), n) < 0; q = Q + np.array((0, 0, 1.0)) + unit(n.mean(0)) * .8; v = U.copy(); q[e] = q[e][:, ::-1]; v[e] = v[e][:, ::-1]; M.add(q[flat], v[flat] * .5 + (.5, 0), 'cedar', unit(nm * .5 + (0, 0, .8))[flat])
    M.hbox(-9, 7, -10, 6, -4, 300)


def spruce_far(M):
    g = ctri()['cedar_tree_card_01'][0]; P, T, I = np.array(g['P']).reshape(-1, 3), np.array(g['T']).reshape(-1, 2), np.array(g['I'], int).reshape(-1, 3); P, U = P[I], T[I]
    if M.q == 0: h = lambda A: (lambda a, b, c: np.concatenate([np.stack(t, 1) for t in ((a, (a + b) / 2, (a + c) / 2), ((a + b) / 2, b, (b + c) / 2), ((a + c) / 2, (b + c) / 2, c), ((a + b) / 2, (b + c) / 2, (a + c) / 2))]))(A[:, 0], A[:, 1], A[:, 2]); P, U = h(P), h(U)
    U = np.clip(U, .003, .997); nm = unit(P * (1, 1, 0) + (0, 0, 60.0)); M.add(P, U * .5 + (0, .5), 'cedar', nm); M.hbox(-20, 20, -20, 20, 0, 500)


# name: (function, surface, 0 = near things, 1 = seen from afar, 2 = far tree with two meshes)
MODELS = {'drift_a': (drift(236, 46, 13, 1, 'drA', .15, 7, 24), 'snow', 1), 'drift_b': (drift(150, 36, 10.5, 2, 'drB', -.2, 5, 22), 'snow', 1), 'drift_c': (drift(92, 28, 8, 3, 'drA', .1, 5, 20), 'snow', 0), 'drift_d': (drift(168, 21, 8.5, 4, 'drB', .3, 4, 19), 'snow', 0), 'drift_e': (drift(116, 40, 14, 5, 'drB', -.45, 3, 26), 'snow', 0),
    'bills_a': (bills(('bill_d', 'bill_a', 'bill_b'), 1), 'paper', 0), 'bills_b': (bills(('bill_c', 'bill_e'), 2), 'paper', 0), 'bills_c': (bills(('bill_b', 'bill_d'), 3), 'paper', 0), 'board': (board, 'wood', 0),
    'p_nobill': (paint('nobill', 84), 'concrete', 0), 'p_gate': (paint('gate', 96), 'concrete', 0), 'p_depot': (paint('depot', 88), 'concrete', 0), 'p_nr': (paint('nr', 34), 'concrete', 0), 'p_nr2': (paint('nr2', 34), 'concrete', 0), 'p_noshot': (paint('noshot', 104), 'concrete', 0), 'p_stay': (paint('stay', 112), 'concrete', 0), 'p_club': (paint('club', 92), 'concrete', 0),
    'pipe': (pipe, 'metal', 0), 'cable': (cable, 'metal', 0), 'planks': (planks, 'wood', 0), 'pallets': (pallets, 'wood', 0), 'wire': (wire, 'metal', 0), 'bricks': (bricks, 'brick', 0), 'block_a': (block(1, 0), 'concrete', 1), 'block_b': (block(2, 0), 'concrete', 1), 'block_top': (block(3, 1), 'concrete', 1), 'spruce': (spruce, 'foliage', 1), 'spruce_far': (spruce_far, 'foliage', 2)}


def mesh(name, q):
    if MP.Mesh.CH is None: MP.Mesh.CH = json.load(open(MP.OUT + '/charts.json'))
    M = Mesh(q, sum(map(ord, name)) * 3 + 1); MODELS[name][0](M); return M


def smd(path, P, NN, U, S):
    L = ['version 1', 'nodes', '0 "root" -1', 'end', 'skeleton', 'time 0', '0 0 0 0 0 0 0', 'end', 'triangles']
    for m in MAT:
        for p, n, u in zip(P[S == m], NN[S == m], U[S == m]): L.append('cf_f_' + m); L += ['0 %.3f %.3f %.3f %.4f %.4f %.4f %.5f %.5f' % (p[j][1], -p[j][0], p[j][2], n[j][1], -n[j][0], n[j][2], u[j][0], 1 - u[j][1]) for j in (0, 1, 2)]
    open(path, 'w', newline='\n').write('\n'.join(L + ['end']) + '\n')


def models(names=()):
    import modelio; d = ADD + '/' + REL; os.makedirs(d, exist_ok=True); j = OUT + '/feet.json'; J = json.load(open(j)) if os.path.exists(j) and names else {}
    for m in names or MODELS:
        tri, ms, used, hs = [], [], set(), []; _, surf, far = MODELS[m]
        for q in (0, 1) if far == 2 else (0, 1, 2, 3) if m == 'spruce' else (0, 1, 2):
            M = mesh(m, q); P, NN, U, S = M.done(); ok = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) > 2e-3; P, NN, U, S = P[ok], NN[ok], U[ok], S[ok]; assert np.isfinite(P).all() and np.isfinite(NN).all() and np.isfinite(U).all(), m
            tri.append(len(P)); used |= set(S.tolist()); n = 'cf_f_%s_lod%d' % (m, q); ms.append(n); smd('%s/%s.smd' % (d, n), P, NN, U, S)
            if not q: H = [MP.thin(h) for h in M.hulls]; lo, hi = P.min((0, 1)), P.max((0, 1))
        for k, h in enumerate(H): n = 'cf_f_%s_hull%d' % (m, k); modelio.write_hull_smd('%s/%s.smd' % (d, n), [h]); hs.append(n)
        t = (0, 14, 42, 120) if m == 'spruce' else ((0, 16, 45), (0, 24, 70), (0, 24))[far]; open('%s/cf_f_%s.vmdl' % (d, m), 'w', newline='\n').write(modelio.vmdl_text('cf_f_' + m, REL, ms, [('cf_f_%s.vmat' % s, MAT[s]) for s in MAT if s in used], hs, surface=surf, lod_thresholds=[v / modelio.LOD_SCALE for v in t]))
        A = np.concatenate(H); J[m] = dict(tris=tri, min=lo.round(1).tolist(), max=hi.round(1).tolist(), solid=[A.min(0).round(1).tolist(), A.max(0).round(1).tolist()], hulls=len(H), slots=sorted(used)); print('%-11s %-18s x %4d..%-4d y %4d..%-4d z %4d..%-4d %s' % (m, tri, lo[0], hi[0], lo[1], hi[1], lo[2], hi[2], sorted(used)), flush=True)
    json.dump(J, open(j, 'w'), indent=1)


def check():
    import re; J = json.load(open(OUT + '/feet.json')); d = ADD + '/' + REL; bad = [] if set(J) == set(MODELS) else ['models: %d written, %d wanted' % (len(J), len(MODELS))]
    for m, v in J.items():
        t = v['tris']; bad += ['%s: near mesh %d' % (m, t[0])] * (t[0] >= 5000) + ['%s: far mesh %d' % (m, t[-1])] * (t[-1] > 600) + ['%s: distance meshes not lighter %s' % (m, t)] * any(a <= b for a, b in zip(t, t[1:])) + [m + ': no hull'] * (not v['hulls']) + ['%s lod%d missing' % (m, q) for q in range(len(t)) if not os.path.exists('%s/cf_f_%s_lod%d.smd' % (d, m, q))]
        x = open('%s/cf_f_%s.vmdl' % (d, m)).read(); bad += ['%s: material %s not in the vmdl' % (m, MAT[s]) for s in v['slots'] if MAT[s] not in x]
    t = d + '/tex/'; bad += [f for f in os.listdir(t) if any(s & (s - 1) for s in Image.open(t + f).size)]; new = [f for f in os.listdir(d) if f.endswith('.vmat')]
    for f in new: bad += ['%s: %s missing' % (f, q) for q in re.findall(r'"(models/[^"]+\.png)"', open(d + '/' + f).read()) if not os.path.exists(ADD + '/' + q)]
    n = [v['tris'] for v in J.values()]; print('make_feet check: %d models, near meshes %d..%d triangles, far ones %d..%d, %d new materials' % (len(J), min(v[0] for v in n), max(v[0] for v in n), min(v[-1] for v in n), max(v[-1] for v in n), len(new))); [print('  ' + b) for b in bad]; print('ok' if not bad else 'NOT ok'); return bool(bad)


# ================================================================ drawing (GPU)
FS = '''#version 330
in vec3 N, W; in vec2 T; out vec4 o; uniform sampler2D c, a; uniform int k; void main(){ vec3 n = normalize(N); if(k == 0 && !gl_FrontFacing){ o = vec4(1, 0, 1, 1); return; } if(k == 1 && texture(a, T).r < .5) discard; vec3 q = pow(texture(c, T).rgb, vec3(2.2)); if(k == 0) q = mix(q, vec3(.65, .69, .73), .92 * clamp((n.z - .66) / .2, 0., 1.)); if(k == 3) q *= .75;
 vec3 l = vec3(1., .95, .88) * .55 * max(dot(n, normalize(vec3(.45, .6, .65))), 0.) + mix(vec3(.25, .24, .23), vec3(.60, .64, .70), n.z * .5 + .5); q *= l; o = vec4(pow(q * 1.2 / (1. + .3 * q), vec3(1. / 2.2)), 1.); }'''


def draw(names, q=0, size=(620, 480)):
    import moderngl; g = moderngl.create_standalone_context(require=330); W, H = size[0] * 2, size[1] * 2; out = []; pic = {'feet': ADD + '/' + REL + '/tex/cf_feet_', 'cedar': ADD + '/' + REL + '/tex/cf_feet_cedar_', 'green': MG.ADD + '/' + MG.REL + '/tex/cf_green_', **{s: '%s/%s/tex/cf_out_%s_' % (MP.ADD, MP.REL, s) for s in ('wood', 'soft', 'hard')}, 'snow': MP.SNOWPIC + 'cf_w_snow_'}; tex = {}
    def load(f, col=(110, 105, 95)): im = Image.open(f).convert('RGB') if os.path.exists(f) else Image.new('RGB', (4, 4), col); t = g.texture(im.size, 3, im.tobytes()); t.build_mipmaps(); t.anisotropy = 8; return t
    pr = g.program(vertex_shader='#version 330\nin vec3 p, n; in vec2 t; uniform mat4 m; out vec3 N, W; out vec2 T; void main(){ N = n; W = p; T = t; gl_Position = m * vec4(p, 1.); }', fragment_shader=FS)
    for m in names or list(MODELS):
        P, NN, U, S = mesh(m, q).done(); lo, hi = P.min((0, 1)), P.max((0, 1)); c = (lo + hi) / 2; r = np.linalg.norm(hi - lo) / 2; free = m.startswith(('block', 'spruce')); az = math.radians(60 if not free else 35); e = c + np.array((math.cos(az), math.sin(az), .30)) * r * 3.2; d = unit(c - e); s = unit(np.cross(d, (0, 0, 1.0))); V = np.eye(4); V[0, :3], V[1, :3], V[2, :3] = s, np.cross(s, d), -d; V[:3, 3] = -V[:3, :3] @ e; a = 1 / math.tan(math.radians(17)); K = np.zeros((4, 4)); K[0, 0], K[1, 1], K[2, 2], K[2, 3], K[3, 2] = a * H / W, a, -9001 / 8999, -18000 / 8999, -1
        fb = g.framebuffer([g.renderbuffer((W, H), samples=4)], g.depth_renderbuffer((W, H), samples=4)); fin = g.framebuffer([g.renderbuffer((W, H))]); fb.use(); fb.clear(.62, .66, .70, 1., 1.); g.enable(moderngl.DEPTH_TEST); pr['m'].write((K @ V).T.astype('f4').tobytes()); pr['c'], pr['a'] = 0, 1; z = 0 if lo[2] > -10 else lo[2] - 20
        def go(A, slot, k):
            if slot not in tex: b = pic.get(slot, '-'); tex[slot] = (load(b + 'color.png'), load(b + 'mask.png', (255,) * 3))
            tex[slot][0].use(0); tex[slot][1].use(1); pr['k'] = k; g.vertex_array(pr, [(g.buffer(A.astype('f4').tobytes()), '3f 3f 2f', 'p', 'n', 't')]).render()
        f = lambda p, n: np.array([(*p[i], *n, *((0, 0), (4, 0), (4, 4), (0, 4))[i]) for i in (0, 1, 2, 0, 2, 3)], float); go(f(((-900, -900, z), (900, -900, z), (900, 900, z), (-900, 900, z)), (0, 0, 1)), 'snow', 3)
        if not free: go(f(((900, 0, z), (-900, 0, z), (-900, 0, 130), (900, 0, 130)), (0, 1, 0)), 'plain', 2)
        for s in set(S.tolist()): i = S == s; go(np.concatenate([P[i].reshape(-1, 3), NN[i].reshape(-1, 3), U[i].reshape(-1, 2)], 1), s, 1 if s in ('feet', 'cedar', 'green') else 2 if s == 'bark' else 0)
        g.copy_framebuffer(fin, fb); im = Image.frombytes('RGB', (W, H), fin.read(components=3)).transpose(Image.FLIP_TOP_BOTTOM).resize(size, Image.LANCZOS); ImageDraw.Draw(im).text((6, 4), '%s  %dx%dx%d  %d' % (m, *(hi - lo), len(P)), fill=(10, 10, 10)); out.append(im)
    n = min(3, len(out)); o = Image.new('RGB', (size[0] * n, size[1] * math.ceil(len(out) / n))); [o.paste(im, (k % n * size[0], k // n * size[1])) for k, im in enumerate(out)]; os.makedirs(OUT + '/look', exist_ok=True); f = OUT + '/look/feet_%s_q%d.jpg' % ('_'.join(names)[:40] or 'all', q); o.save(f, quality=88); print(f)


def main():
    a = sys.argv[1:] or ['all']; n = [x for x in a[1:] if x in MODELS]
    if a[0] in ('all', 'sheet'): sheet()
    if a[0] in ('all', 'models'): models(n)
    if a[0] == 'draw': draw(n, int(next((x[2:] for x in a if x.startswith('q=')), 0)))
    if a[0] in ('all', 'models', 'check'): return check()


if __name__ == '__main__': sys.exit(main())
