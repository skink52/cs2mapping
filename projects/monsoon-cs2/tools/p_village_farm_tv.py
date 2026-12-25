"""Village field gear rebuilt (22 Dec 2026): baskets, jars, fences, fish trap, straw stack, stakes, cook fire, market stall, drying rack,
ox cart, pig pen, sign board, sampans, camouflage net. Names, origins, bounds and hulls are p_village.py's; its switch
(MV_TV_VILLAGE=0) brings the old ones back. One atlas (tv_farm), the shared village tiles (tv_thatch, tv_slats) and its own: tf_cane (weathered
culm), tf_board (eight kinds of sawn board: hulls, decks, cart bed, sign back), tf_mat (weathered matting of the boat roof) and the cut-outs
tf_fringe (straw hanks and fringe, same straws as tv_thatch), tf_splint (bamboo splints bound with rattan), tf_net (garnished net).
Shared builders: bind() = a wrap that hugs poles, course() / tuft() = straw on a stack, board() = a sawn piece on tf_board, fitted() = one scale and shift
for every LOD, so nothing jumps when the LOD changes.
AI-generated (Claude) for skink52. Not compiled, not seen in game.
"""
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
import geo, mv_geo as MG, tv_kit as K, tv_shade as H, tv_tiles  # noqa: F401
from tv_kit import named, bevel_box, pole, lashing, frame, rot, euler, NODE
from noise import fbm, cells, hash01
from mv_tiles import tnoise

c3, mix, ss = H.c3, H.mix, H.ss
PI2 = 2 * np.pi
CANE = c3(0.60, 0.485, 0.30); CANE_DK = c3(0.36, 0.265, 0.155); CANE_GR = c3(0.49, 0.455, 0.37)


# ---------------------------------------------------------------- shaders of this module
def twill(x, y, sd=0.0):
    """2/2 twill of flat split-bamboo strips, x and y counted in strips: -> (height 0..1, tone, is it a warp strip, gap mask)"""
    i, j = np.floor(x).astype(int), np.floor(y).astype(int); u, v = x - i - .5, y - j - .5; q = (i + j) % 4; over = q < 2; s = int(sd)
    hw = 0.405 + 0.07 * hash01(i, 11 + s); hf = 0.405 + 0.07 * hash01(j, 12 + s); mw, mf = np.abs(u) < hw, np.abs(v) < hf
    aw = 0.30 * np.cos(np.pi * np.where(over, v + q - 0.5, 0) / 2.0); af = 0.30 * np.cos(np.pi * np.where(~over, u + (q - 2) - 0.5, 0) / 2.0)
    zw = np.where(mw, 0.42 + np.where(over, aw, -0.30) + 0.14 * (1 - (u / 0.45) ** 2), 0); zf = np.where(mf, 0.42 + np.where(over, -0.30, af) + 0.14 * (1 - (v / 0.45) ** 2), 0)
    z = np.maximum(zw, zf); w = zw >= zf; return z, np.where(w, hash01(i, 13 + s), hash01(j, 14 + s)), w, z <= 0


def wicker(ctx, base=CANE, dark=CANE_DK, relief=0.30):
    """twill-woven split bamboo: chart parameters nu, nv = strips across the chart. Hand oil and dust at the rim, damp and mud at the foot"""
    x, y = ctx.T[:, 0] * K.cparam(ctx, 'nu', 40), ctx.T[:, 1] * K.cparam(ctx, 'nv', 40); z, t, w, gap = twill(x, y); a, b = np.where(w, x, y), np.where(w, y, x)
    fib = fbm(a * 9.0, b * 0.35, 0.0, 2, seed=301); big = H.n3(ctx, 0.10, 4, 302); mid = H.n3(ctx, 0.55, 4, 303); col = mix(base, CANE_GR, 0.55 * big) * (0.70 + 0.42 * t)[:, None] * (0.95 + 0.10 * fib)[:, None]
    col = mix(col, dark, np.clip(0.85 * ss(0.50, 0.80, mid * 0.6 + big * 0.5), 0, 1)); col = mix(col, c3(0.05, 0.038, 0.025), np.clip(1.0 - z / 0.34, 0, 1) * 0.85); col = col * (0.80 + 0.28 * ss(0.4, 0.9, z))[:, None]; col = np.where(gap[:, None], c3(0.035, 0.028, 0.02), col)
    col, ro, d = H.weather_low(ctx, col, 0.66 + 0.1 * fib, 8.0, 0.75, 0.7); return dict(color=np.clip(col * (0.55 + 0.45 * ctx.ao)[:, None], 0, 1), rough=np.clip(ro, 0.4, 1), metal=np.zeros(ctx.n), height=relief * z + 0.02 * fib)


def hoop(ctx, base=c3(0.56, 0.43, 0.25)):
    """a basket rim: split-bamboo hoops lying on each other (v), bound over with doubled rattan every few units (chart parameter wraps)"""
    n = np.maximum(K.cparam(ctx, 'hoops', 3), 1); wr = K.cparam(ctx, 'wraps', 10); v = ctx.T[:, 1] * n; j = np.floor(v); f = v - j; b = np.sqrt(np.clip(1 - ((f - 0.5) / 0.52) ** 2, 0, 1)); u = ctx.T[:, 0] * wr + 0.10 * (v - n / 2); g = (u % 1.0 - 0.5) * (ctx_w(ctx) / np.maximum(wr, 1))
    r1, r2 = np.abs(g - 0.27), np.abs(g + 0.27); q = np.minimum(r1, r2); k = (q < 0.23) & (wr > 0); fib = fbm(ctx.S[:, 0] * 0.3, v * 14, j * 3.0, 2, seed=305); m = H.n3(ctx, 0.5, 3, 306)
    col = mix(base, CANE_DK, 0.75 * ss(0.45, 0.8, m)) * (0.42 + 0.62 * b + 0.10 * fib)[:, None] * (0.80 + 0.34 * hash01(j.astype(int), 5))[:, None]; col = mix(col, H.DUST * 0.8, 0.35 * ss(0.5, 0.8, H.n3(ctx, 0.25, 4, 307))); col = np.where(k[:, None], mix(c3(0.47, 0.345, 0.20), c3(0.30, 0.205, 0.11), m) * (0.45 + 0.65 * np.sqrt(np.clip(1 - (q / 0.25) ** 2, 0, 1)))[:, None], col)
    col = np.where(((q < 0.40) & ~k & (wr > 0))[:, None], col * 0.6, col); return dict(color=np.clip(col * (0.55 + 0.45 * ctx.ao)[:, None], 0, 1), rough=np.full(ctx.n, 0.62), metal=np.zeros(ctx.n), height=0.22 * b + np.where(k, 0.14 + 0.10 * np.sqrt(np.clip(1 - (q / 0.25) ** 2, 0, 1)), 0) + 0.015 * fib)


def ctx_w(ctx): return np.array([c['w'] for c in ctx.chart_info], np.float32)[ctx.chart]


def grains(ctx, base=c3(0.64, 0.51, 0.30), dark=c3(0.40, 0.295, 0.165), size=1.75, rice=True):
    """a heap of unhusked rice: layers of slender grains lying every way, chaff and shadow between"""
    P = ctx.P; h = np.zeros(ctx.n, np.float32); t = np.zeros(ctx.n, np.float32)
    for k in range(5):
        a = k * 0.66 + 0.25; c, s = np.cos(a), np.sin(a); x = (P[:, 0] * c + P[:, 1] * s) * size * (1.0 if rice else 2.0); y = (-P[:, 0] * s + P[:, 1] * c) * size * 2.7; f1, f2, cid = cells(x, y, P[:, 2] * 0.0 + k * 7.3, seed=20 + k); e = np.sqrt(np.clip(1 - (f1 / 0.62) ** 2, 0, 1)) * (0.62 + 0.38 * hash01(cid, 3 + k)); q = e > h; h = np.where(q, e, h); t = np.where(q, hash01(cid, 9), t)
    m = H.n3(ctx, 0.13, 4, 311); col = mix(dark, base, np.clip(0.28 + 0.62 * t + 0.9 * (m - 0.5), 0, 1)) * (0.86 + 0.28 * m)[:, None] * (0.30 + 0.75 * ss(0.15, 0.85, h))[:, None]; col = mix(col, c3(0.30, 0.25, 0.12), (t > 0.90) * 0.6); col = mix(col, c3(0.72, 0.62, 0.42), (t < 0.05) * 0.7)
    return dict(color=np.clip(col * (0.6 + 0.4 * ctx.ao)[:, None], 0, 1), rough=np.full(ctx.n, 0.80), metal=np.zeros(ctx.n), height=0.17 * h)


def glaze(ctx):
    """brown-glazed stoneware water jar: a thick eel-brown glaze poured from the shoulder that ran in tongues over the bare fired foot, combed
    waves between two rings on the shoulder, lime left by water slopped over the lip, green damp at the foot, chips on the lip"""
    z = K.cparam(ctx, 'z0', 0) + ctx.T[:, 1] * K.cparam(ctx, 'z1', 1); a = ctx.T[:, 0] * PI2 * K.cparam(ctx, 'turn', 0.5); ca, sa = np.cos(2 * a), np.sin(2 * a); n = H.n3(ctx, 0.11, 4, 211); dr = fbm(ca * 1.7, sa * 1.7, 0.0, 3, seed=212); tg = np.clip(fbm(ca * 5.5, sa * 5.5, 2.0, 2, seed=213), 0, 1); edge = 0.27 - 0.10 * dr - 0.22 * tg
    g = ss(edge - 0.004, edge + 0.012, z); pool = g * ss(edge + 0.09, edge + 0.01, z); run = H.n3(ctx, 0.75, 3, 214, sz=0.05); fine = H.n3(ctx, 2.6, 3, 215)
    gl = mix(c3(0.118, 0.080, 0.050), c3(0.218, 0.162, 0.095), np.clip(0.70 * ss(.25, .75, n) + 0.42 * ss(.2, .8, run) - 0.18 + 0.22 * z, 0, 1)) * (.94 + .12 * fine)[:, None]; gl = mix(gl, c3(0.235, 0.205, 0.130), ss(0.60, 0.90, run) * ss(0.55, 0.9, z) * 0.45); gl = mix(gl, c3(0.060, 0.040, 0.027), pool * 0.7); sp = ss(0.70, 0.78, fine) * ss(0.45, 0.65, n); gl = mix(gl, c3(0.05, 0.03, 0.02), sp * 0.6)
    body = mix(c3(0.50, 0.385, 0.275), c3(0.345, 0.26, 0.19), n) * (0.9 + 0.2 * fine)[:, None]; th = 0.5 + 0.5 * np.cos(z * 215); body = body * (0.93 + 0.07 * th)[:, None]; col = mix(body, gl, g); ch = ss(0.45, 0.75, ctx.edge) * ss(0.52, 0.68, H.n3(ctx, 0.6, 3, 216)); col = mix(col, body, ch)
    b0 = 0.735; w = b0 + 0.021 * np.sin(a * 22); cm = sum(np.exp(-((z - w - d) / 0.0035) ** 2) for d in (-0.012, 0, 0.012)) * (np.abs(z - b0) < 0.05); ri = np.exp(-((z - b0 - 0.058) / 0.0065) ** 2) + np.exp(-((z - b0 + 0.058) / 0.0065) ** 2); col = mix(col, col * 1.7 + 0.015, np.clip(ri, 0, 1) * 0.55 * g); col = col * (1 - 0.45 * np.clip(cm, 0, 1))[:, None]
    li = ss(0.55, 0.78, H.n3(ctx, 0.42, 4, 217, sz=0.035)) * ss(0.40, 0.9, z); col = mix(col, c3(0.47, 0.43, 0.355), li * 0.42 * (1 - ch)); up = np.clip(ctx.N[:, 2] - 0.25, 0, 1); du = np.clip(up * (.35 + .65 * ss(0.35, 0.7, n)) * .75 + .16 * ss(.45, .8, H.n3(ctx, .22, 5, 219)), 0, .6); col = mix(col, c3(.40, .335, .25), du); spl = ss(.80, .74, z) * ss(.56, .62, H.n3(ctx, 1.1, 4, 220)) * ss(.55, .15, z); col = mix(col, c3(.37, .30, .215), spl * .55)
    col, r, d = H.weather_low(ctx, col, 0.82 - 0.42 * g * (1 - ch) * (1 - 0.5 * li) * (1 - .8 * du) + 0.07 * fine + .05 * n, 6.0, 0.75); al = np.clip(1 - ctx.P[:, 2] / 9, 0, 1) * ss(0.45, 0.65, H.n3(ctx, 0.5, 4, 218)); col = mix(col, H.MOSS, al * 0.55)
    return dict(color=np.clip(col * (0.6 + 0.4 * ctx.ao)[:, None], 0, 1), rough=np.clip(r, 0.14, 1), metal=np.zeros(ctx.n), height=0.10 * g + 0.10 * pool + 0.03 * run + 0.13 * np.clip(ri, 0, 1) - 0.08 * np.clip(cm, 0, 1) + 0.02 * th * (1 - g) - 0.08 * ch)


def cutbam(ctx):
    """a culm cut across: pale wall, dark hollow, the skin a thin green-brown line; disk or oval chart. Chart parameter asp > 0: a long slash instead (the chart's u runs from its
    foot to the point; asp = width / length of the oval): the wall shows all round as pale fibre, in it the brown trough of the hollow, shallow towards the point and closed off by
    solid wood there, one node's web across it; the last quarter browned over the fire"""
    asp = K.cparam(ctx, 'asp', 0); lg = asp > 0; x = (ctx.T[:, 0] - .5) * 2; y = (ctx.T[:, 1] - .5) * 2 / np.where(lg, asp, 1.0); r = np.hypot(x, y); f = H.n3(ctx, 3.0, 3, 321); ho = K.cparam(ctx, 'hollow', 0.5); ch = K.cparam(ctx, 'char', 0)
    fb = fbm(ctx.S[:, 0] * .5, ctx.S[:, 1] * 7, ctx.chart * 2.1, 3, seed=322) * .5 + .5; col = mix(c3(.60, .52, .35), c3(.46, .37, .235), np.where(lg, fb, f)); hol = ss(ho + .05, ho - .05, r); deep = np.where(lg, .30 + .55 * ss(.45, -.6, x) + .25 * ss(.25, .0, np.abs(y)), 1.0); hc = mix(c3(.40, .305, .19), c3(.10, .072, .046), deep); hc = hc * (.85 + .3 * fb)[:, None]; hc = np.where(lg[:, None], hc, c3(.05, .04, .028)); col = mix(col, hc, hol)
    wb = lg * np.exp(-((x - K.cparam(ctx, 'node', -.12) + .10 * y ** 2) / .045) ** 2) * (r < ho + .1); col = mix(col, c3(.52, .44, .29), wb * .9); col = mix(col, c3(.34, .30, .175), ss(.88, .95, r) * (1 - .4 * lg)); col = mix(col, c3(.155, .10, .06), np.where(lg, ch * .82 * ss(.42, .80, x + .5 * (f - .5) + .2 * (fb - .5)), ch * .8))
    return dict(color=np.clip(col, 0, 1), rough=np.full(ctx.n, .78), metal=np.zeros(ctx.n), height=-.25 * hol * np.where(lg, np.clip(1 - (y / np.maximum(ho, .1)) ** 2, 0, 1) ** .5, 1) + .15 * wb + .02 * f + .02 * fb)
def coir(ctx): return H.rope(ctx, base=c3(0.40, 0.30, 0.19))


SH = dict(ratlt=lambda c: H.rope(c, base=c3(0.60, 0.485, 0.31)), wicker=wicker, hoop=hoop, rice=grains, glaze=glaze, cutbam=cutbam, wood=H.wood_old, dark=H.wood_dark, rope=H.rope, coir=coir, rattan=H.rattan, water=H.flat((0.05, 0.058, 0.045), 0.05, var=0.1), shell=H.flat((0.17, 0.105, 0.065), 0.45, var=0.35, f=1.6))
KIT = K.Kit('tv_farm', 2048, SH)


# ---------------------------------------------------------------- cut-out tiles of this module
def splint_tile(res=512, S=16.0, n=20):
    """thin split-bamboo splints side by side (v runs along them, down the picture), bound every 4 u with two rounds of rattan; open between"""
    y, x = np.mgrid[0:res, 0:res] / res; r = np.random.RandomState(31); i = np.floor(x * n).astype(int) % n; wob = 0.10 * np.sin(PI2 * (y + r.rand(n)[i])) ; u = x * n - i - .5 - wob * 0.5; hw = r.uniform(0.27, 0.36, n)[i]; m = np.abs(u) < hw; z = np.where(m, 0.35 + 0.30 * np.sqrt(np.clip(1 - (u / hw) ** 2, 0, 1)), 0)
    fib = tnoise(res, 160, 3, 3, 32); big = tnoise(res, 4, 3, 4, 33); t = r.uniform(0.70, 1.12, n)[i]; c = np.array([0.53, 0.455, 0.315]) * (t * (0.95 + 0.06 * fib) * (0.62 + 0.55 * z / 0.65))[..., None]; c = c * (1 - 0.28 * ss(0.1, 1.5, big))[..., None]
    for k in range(4):
        for d in (-0.31, 0.31):
            yc = (k + 0.5) / 4 + (d + 0.12 * np.sin(PI2 * x * n)) / S; q = np.abs(y - yc) * S; b = q < 0.27; zb = 0.70 + 0.28 * np.sqrt(np.clip(1 - (q / 0.29) ** 2, 0, 1)); c = np.where((q < 0.45)[..., None] & ~b[..., None], c * 0.55, c); c = np.where(b[..., None], np.array([0.375, 0.285, 0.175]) * (0.40 + 0.75 * (zb - 0.70) / 0.28 + 0.10 * np.sin(PI2 * (x * n + .25)))[..., None], c); z = np.where(b, zb, z); m |= b
    f = ndimage.distance_transform_edt(~m, return_indices=True)[1]; c = c[f[0], f[1]]; return dict(color=np.clip(c, 0, 1), rough=np.full((res, res), 0.72), height=0.55 * z, ao=np.clip(0.45 + z, 0.3, 1), alpha=m.astype(np.float32), d=res / S, strength=0.8)


def cane_tile(n=1024):
    """a culm that has stood outside for years (nodes at v 0.25 and 0.75 like mv_bamboo, tv_kit.NODE): a smooth hard skin gone silver on the sunny
    side and straw-brown on the other, a pale waxy band and a dark sheath scar at each node, a little mould, few fine drying splits, a thin green film"""
    N = lambda fx, fy, o, s: tnoise(n, fx, fy, o, s); y, x = np.mgrid[0:n, 0:n] / n; vn = (y * 2 + 0.012 * np.sin(PI2 * x)) % 1.0; d = np.abs(vn - 0.5) * 32; low = vn > 0.5; a, b, f, st, sp, fib = N(2, 2, 5, 41), N(6, 4, 5, 42), N(60, 70, 4, 43), N(22, 2, 4, 44), N(40, 1, 3, 45), N(70, 1, 3, 47)
    t = ss(-1.0, 1.4, a)[..., None]; c = np.array([0.530, 0.490, 0.385]) * (1 - t) + np.array([0.525, 0.440, 0.285]) * t; c = c * (0.95 + 0.030 * fib - 0.05 * ss(0.2, 1.6, st))[..., None]; br = 0.45 * ss(0.1, 1.7, b + 0.5 * a)[..., None]; c = c * (1 - br) + np.array([0.365, 0.295, 0.195]) * br
    ridge = np.exp(-(d / 0.75) ** 2); scar = np.exp(-((d - 1.15) / 0.34) ** 2) * low; wax = np.exp(-((d - 2.6) / 1.1) ** 2) * low; c = c * (1 + 0.13 * wax - 0.48 * scar + 0.06 * ridge)[..., None]
    un = ss(2.2, 5.0, d) * ss(11, 4, d) * low * ss(0.5, 1.5, st + 0.5 * b); mo = np.clip(0.7 * ss(1.5, 2.9, f + 0.7 * b) + 0.45 * un, 0, 1); c = c * (1 - 0.42 * mo)[..., None] + np.array([0.10, 0.095, 0.075]) * 0.42 * mo[..., None]; gr = 0.28 * ss(0.6, 1.8, N(4, 3, 5, 46))[..., None]; c = c * (1 - gr) + np.array([0.27, 0.285, 0.165]) * gr
    k = ss(2.45, 2.62, sp + 0.05 * f) * ss(2.0, 4.5, d); c = c * (1 - 0.5 * k)[..., None]; h = 0.025 * fib + 0.45 * ridge - 0.30 * scar - 0.14 * k + 0.015 * f
    return dict(color=np.clip(c, 0, 1), rough=np.clip(0.56 + 0.14 * mo + 0.15 * scar - 0.08 * wax + 0.04 * b * 0.5, 0, 1), height=h, ao=np.clip(1 - 0.4 * scar - 0.3 * k, 0, 1), d=n / 32.0, strength=0.9)


def straw_tile(w=1024, h=512):
    """16 px per unit like tv_thatch and painted with the same straws, so a card is the same stuff as the body under it. Upper 20 u: four hanks of 16 u,
    each with its own ragged top, sides and cut ends (hank()). Lower 12 u: a fringe that runs on in u, ragged above and below (fringe_uv())"""
    r = np.random.RandomState(61); col, z, m = Image.new('RGB', (w, h)), Image.new('L', (w, h), 0), Image.new('L', (w, h), 0); D = [ImageDraw.Draw(i) for i in (col, z, m)]
    def lay(n, x_, y_, l_, a_, top, bot, wrap):
        for i in range(n):
            t = i / n; x = x_(t); y = y_(t, x); l = l_(t, x); a = np.radians(a_(x)); c = tv_tiles.STRAW[r.randint(6)] * r.uniform(.78, 1.18) * (.55 + .45 * t); q = r.randint(2, 5); b = l * .12 * r.uniform(-1, 1); l = min(l, (bot - 2 - y) / max(np.cos(a), .5)); p = [(x, y), (x + np.sin(a) * l * .5 + b, y + np.cos(a) * l * .5), (x + np.sin(a) * l, y + np.cos(a) * l)]
            for ox in (-w, 0, w) if wrap else (0,):
                g = [(u + ox, max(v, top + 2)) for u, v in p]; D[0].line(g, tuple(int(255 * min(1, k)) for k in c), q); D[1].line(g, int(60 + 195 * t), q); D[2].line(g, 255, q)
    for k in range(4):
        cx = 128 + 256 * k; e = lambda x: abs(x - cx) / 128.0; lean = r.uniform(-3, 3)
        lay(360, lambda t: cx + np.clip(r.normal(0, 46 + 6 * (k % 2)), -96, 96), lambda t, x: 4 + 90 * e(x) ** 1.5 + r.uniform(0, 80) * (.4 + .6 * r.rand()), lambda t, x: r.uniform(120, 262) * (1 - .30 * e(x)), lambda x: lean + 7.0 * (x - cx) / 128 + r.normal(0, 4.5), 0, 318, False)
    lay(1150, lambda t: r.uniform(0, w), lambda t, x: 328 + r.uniform(0, 46) * r.rand(), lambda t, x: r.uniform(56, 172), lambda x: r.normal(0, 5.5), 322, 510, True)
    c, z, m = (np.asarray(i, np.float32) / 255 for i in (col, z, m)); sh = ndimage.gaussian_filter(z, 5) / np.maximum(ndimage.gaussian_filter(m, 5), .05); ao = np.clip(1 - 1.3 * np.clip(sh - z, 0, 1), .35, 1)
    ix = ndimage.distance_transform_edt(m == 0, return_indices=True)[1]; c = c[ix[0], ix[1]]; ao = ao[ix[0], ix[1]]; c = c * (.55 + .45 * ao)[..., None]; c = c * (np.array([.366, .328, .243]) / c[m > 0].mean(0))
    return dict(color=np.clip(c, 0, 1), rough=np.full((h, w), .88), height=.55 * ndimage.gaussian_filter(z, .6), ao=ao, alpha=(m > .5).astype(np.float32), d=w / 64.0, strength=.8)


BOARD_ROWS = 8; BOARD_H = 6.0; BOARD_L = 96.0
def board_tile(w=2048, h=1024):
    """96 x 48 u, eight sawn boards of 6 u lying over each other, grain along u: 0-1 oiled boards worn by feet and hands, 2-4 boat planking with nails
    along the lower edge, 5 the bottom strake under them (slime and lime line below), 6-7 bare grey boards. board() and strips of T pick a row"""
    y, x = np.mgrid[0:h, 0:w]; X = x / w * BOARD_L; Y = y / h * BOARD_ROWS; row = Y.astype(int); f = Y - row; yy = f * BOARD_H; N = lambda fu, fv, o, s: tnoise(w, fu, fv, o, s)[:h]
    A = N(2, 4, 4, 71); warp = N(4, 32, 3, 72); fib = .6 * N(6, 700, 3, 73) + .7 * N(8, 260, 3, 83); st = N(3, 90, 4, 74); mid = N(14, 28, 5, 75); fine = N(160, 160, 3, 76); shift = np.array([3.1, 5.7, 1.3, 4.4, 2.2, 6.5, 0.6, 3.8]); rp = np.array([1.5, 1.9, 1.3, 1.7, 1.45, 1.6, 2.2, 1.8])
    c0 = np.array([[.285, .236, .178], [.262, .215, .160], [.222, .174, .126], [.196, .155, .114], [.240, .190, .140], [.205, .165, .120], [.400, .362, .300], [.372, .345, .295]]); g0 = np.array([[.325, .292, .240]] * 2 + [[.268, .240, .200]] * 3 + [[.24, .215, .175]] + [[.45, .425, .37], [.42, .405, .36]])
    q = (yy + shift[row] + .55 * warp + .35 * A) * rp[row]; e = np.abs((q % 2.0) - 1.0); late = ss(.45, .92, e); t = np.clip(.5 + .24 * mid + .16 * st, 0, 1)[..., None]; c = c0[row] * (1 - t) + g0[row] * t; c = c * (1 - .20 * late + .085 * fib + .05 * st)[..., None]
    ck = ss(2.45, 2.9, N(5, 420, 2, 77) + .35 * st) * ss(.04, .12, np.minimum(f, 1 - f)); hh = .025 * fib - .030 * late - .16 * ck; r = np.random.RandomState(78); kn = np.zeros((h, w), np.float32)
    for i in range(15):                                                    # knots
        ky = (r.randint(8) + r.uniform(.25, .75)) * 128; kx = r.uniform(0, w); a, b = r.uniform(7, 15), r.uniform(5, 9); dx = (x - kx + w / 2) % w - w / 2; kn = np.maximum(kn, np.clip(1 - np.sqrt((dx / a) ** 2 + ((y - ky) / b) ** 2), 0, 1))
    c = c * (1 - .55 * ss(0, .35, kn) * (1 - .4 * np.sin(kn * 22)))[..., None]; c = c * (1 - .68 * ck)[..., None]; edge = np.minimum(f, 1 - f) * BOARD_H; c = c * (.45 + .55 * ss(.02, .22, edge))[..., None]; c = c * (1 + .16 * np.exp(-((edge - .38) / .16) ** 2) * (.5 + .5 * np.clip(mid, -1, 1)))[..., None]; hh = hh - .22 * ss(.24, .0, edge)
    nr = (row >= 2) & (row <= 5); nx = (X + 1.7 * row) % 8.0 - 4.0; nd = np.hypot(nx, yy - 5.2); nl = nr & (nd < .17); c = np.where(nl[..., None], np.array([.13, .075, .05]), c); rs = nr * np.exp(-(nx / .30) ** 2) * ss(5.1, 5.5, yy); c = c * (1 - .35 * rs)[..., None] + np.array([.22, .11, .055]) * .35 * rs[..., None]; hh = hh + .08 * nl
    sl = (row == 5) * ss(1.9, 3.3, yy + .55 * mid); sg = np.array([.105, .112, .062]) * (1 - .5 * np.clip(fine[..., None] * .4 + .5, 0, 1)) + np.array([.20, .21, .115]) * .5 * np.clip(fine[..., None] * .4 + .5, 0, 1); c = c * (1 - .85 * sl)[..., None] + sg * .85 * sl[..., None]; li = (row == 5) * np.exp(-((yy + .55 * mid - 2.0) / .45) ** 2) * np.clip(.5 + .4 * fine, 0, 1); c = c * (1 - .45 * li)[..., None] + np.array([.40, .36, .28]) * .45 * li[..., None]
    wn = (row <= 1) * ss(.3, 1.6, mid + .5 * A); c = c * (1 + .14 * wn)[..., None]; dk = ss(.9, 2.0, N(5, 10, 4, 79)); c = c * (1 - .22 * dk)[..., None]; gn = (row >= 6) * ss(.7, 1.8, N(8, 14, 4, 80)) * .35; c = c * (1 - gn)[..., None] + np.array([.24, .25, .15]) * gn[..., None]
    return dict(color=np.clip(c, 0, 1), rough=np.clip(.76 + .06 * fib - .10 * wn - .26 * sl + .08 * (row >= 6) + .08 * ck, .3, 1), height=hh + .008 * fine, ao=np.clip(.5 + .5 * ss(0, .25, edge) - .3 * ck, .2, 1), d=w / BOARD_L, strength=.9)


K.tile('tf_fringe', straw_tile, alpha=True, backfaces=True); K.tile('tf_board', board_tile)
K.tile('tf_cane', cane_tile)
def net_tile(n=1024, S=128.0):
    """garnished camouflage net: a knotted twine mesh, 4 u diamonds, with burlap strips laced through it in loose bows, olive, dark green, earth and
    sun-bleached; open between. 128 u a tile"""
    r = np.random.RandomState(51); q = n / S; col = Image.new('RGB', (n, n), (70, 64, 46)); m = Image.new('L', (n, n), 0); z = Image.new('L', (n, n), 0); D = [ImageDraw.Draw(i) for i in (col, m, z)]
    def line(p, c, w, h):
        for ox in (-n, 0, n):
            for oy in (-n, 0, n):
                g = [(x + ox, y + oy) for x, y in p]
                if max(x for x, _ in g) < -20 or min(x for x, _ in g) > n + 20 or max(y for _, y in g) < -20 or min(y for _, y in g) > n + 20: continue
                D[0].line(g, tuple(int(255 * k) for k in c), w, joint='curve'); D[1].line(g, 255, w, joint='curve'); D[2].line(g, h, w, joint='curve')
    k = 32; e = n / k; wob = r.uniform(-.16, .16, (k, k, 2)) * e; P = lambda i, j: ((i + .5 * (j % 2)) * e + wob[i % k, j % k, 0], j * e + wob[i % k, j % k, 1])
    for j in range(k):
        for i in range(k): a = P(i, j); b = P(i + (j % 2), j + 1); c = P(i - 1 + (j % 2), j + 1); s_ = r.uniform(.8, 1.1); line([a, b], (.30 * s_, .275 * s_, .19 * s_), 3, 70); line([a, c], (.28 * s_, .255 * s_, .175 * s_), 3, 70)
    C = np.array([[.27, .27, .175], [.235, .24, .155], [.165, .185, .115], [.20, .215, .14], [.315, .25, .165], [.37, .335, .235]])
    def quad(p, c, h):
        for ox in (-n, 0, n):
            for oy in (-n, 0, n):
                g = [(x + ox, y + oy) for x, y in p]
                if max(x for x, _ in g) < 0 or min(x for x, _ in g) > n or max(y for _, y in g) < 0 or min(y for _, y in g) > n: continue
                D[0].polygon(g, fill=tuple(int(255 * min(1, k)) for k in c)); D[1].polygon(g, fill=255); D[2].polygon(g, fill=int(h))
    thin = [(r.uniform(0, k), r.uniform(0, k), a, b) for a, b in ((5.2, 3.4), (3.6, 4.8), (4.4, 3.0), (2.8, 2.6))]; dk = lambda a, b: abs((a - b + k / 2) % k - k / 2)
    for t in range(400):                                                    # each strip runs knot to knot, folded flat over the twine at every turn; a few places have lost theirs
        i, j = r.randint(k), r.randint(k)
        if r.rand() < max(1 - ((dk(i, a) / c_) ** 2 + (dk(j, b) / d_) ** 2) ** 2 for a, b, c_, d_ in thin) * 1.5 or r.rand() < .12: continue
        c = C[r.choice(6, p=[.28, .23, .2, .14, .12, .03])] * r.uniform(.82, 1.12); w = r.uniform(1.5, 2.7) * q; a = np.array(P(i, j)); v = 0; sd = r.choice([-1, 1]); h = 80 + 160 * t / 330
        for u in range(r.randint(4, 8)):
            v = -sd if u % 2 else (1 if r.rand() < .5 else 0) * sd; st = r.randint(1, 3); i2, j2 = i + (sd * st if u % 2 == 0 else r.choice([-1, 0, 1])), j + (r.choice([-1, 0, 1]) if u % 2 == 0 else st * r.choice([1, 1, -1])); b = np.array(P(i2, j2)); d = b - a; l = np.hypot(*d) + 1e-6
            if l > 2: nn = np.array([-d[1], d[0]]) / l; d = d / l; w0, w1 = w * r.uniform(.75, 1.15) / 2, w * r.uniform(.75, 1.15) / 2; a_, b_ = a - d * w * .28, b + d * w * .28; o = r.uniform(-.3, .3, 4) * q; f_ = r.uniform(.78, 1.16); quad([a_ + nn * (w0 + 1.6), b_ + nn * (w1 + 1.6), b_ - nn * (w1 + 1.6), a_ - nn * (w0 + 1.6)], c * .5, h - 10); quad([a_ + nn * w0 + d * o[0], b_ + nn * w1 + d * o[1], b_ - nn * w1 + d * o[2], a_ - nn * w0 + d * o[3]], c * f_, h + 4 * u); quad([a_ + nn * w0 * .1, b_ + nn * w1 * .35, b_ - nn * w1 * .1, a_ - nn * w0 * .3], c * f_ * r.uniform(.8, .92), h + 4 * u - 6)
            i, j, a = i2, j2, b
    col, m, z = (np.asarray(i, np.float32) / 255 for i in (col, m, z)); f = tnoise(n, 220, 220, 2, 52); g = tnoise(n, 300, 60, 2, 53); b = tnoise(n, 3, 3, 4, 54); ed = ndimage.gaussian_filter(m, 1.2, mode='wrap') + 0.20 * f; al = ((ed > 0.50) & (m > 0)).astype(np.float32); sh = ndimage.gaussian_filter(z, 5, mode='wrap'); ao = np.clip(1 - 1.8 * np.clip(sh - z, 0, 1), .35, 1)
    ix = ndimage.distance_transform_edt(m == 0, return_indices=True)[1]; col = col[ix[0], ix[1]] * (0.92 + 0.09 * f + 0.05 * g + 0.06 * b)[..., None]
    return dict(color=np.clip(col * (0.55 + 0.45 * ao)[..., None], 0, 1), rough=np.full((n, n), .93), height=0.5 * ndimage.gaussian_filter(z, 1.0, mode='wrap') + .02 * f, ao=ao, alpha=al, d=q, strength=.8)


K.tile('tf_net', net_tile, alpha=True, backfaces=True)
K.tile('tf_splint', splint_tile, alpha=True, backfaces=True)


# ---------------------------------------------------------------- shared pieces
def adder(m, L0=True):
    """A(mesh, chart name, **chart parameters) adds a part; tiled parts need no name"""
    return lambda x, n=None, **k: m.add(named(x, n, **k) if n else x)


def out(s, d):
    """wind a surface so its faces look along d (a vector, or a point function of the face centres)"""
    d = d(s.V[s.F].mean(1)) if callable(d) else np.asarray(d, float)
    if (s.face_normals() * d).sum() < 0: s.F = s.F[:, ::-1]; s.N = -s.N
    return s


def halves(prof, sides, mat, name, k=2, r_of=None, angle=62.0, part=None, a0=0.0, **kw):
    """a lathe in k equal sectors that share one chart (k times the texels). r_of(a, r, z) -> r bends the round. The profile
    runs up on the outside of the wall and down on its inside: that decides which way the faces look. a0: where the first sector (the one that is baked) begins"""
    m = geo.Mesh(); pr = np.asarray(prof, float); n = max(1, sides // k)
    for i in range(k):
        a = np.linspace(0, PI2 / k, n + 1) + i * PI2 / k + a0; r = np.stack([pr[:, 0] if r_of is None else r_of(t, pr[:, 0], pr[:, 1]) for t in a]); P = np.stack([r * np.cos(a)[:, None], r * np.sin(a)[:, None], np.broadcast_to(pr[:, 1], r.shape)], -1)
        L = np.linalg.norm(np.diff(pr, axis=0), axis=1).sum(); s = geo.surface(P, mat, part or frame(), w=PI2 / k * pr[:, 0].max() * 0.95, h=L)
        s = named(s, name, **{'sect': k, **kw}); m.add(s)
    m.parts = m.parts[:1]; m.FP[:] = 0; return m.recompute_normals(angle=angle)


def cane(p0, p1, r, seed=0, sides=6, nodes=True, r1=None, cut=0.0, caps=(False, True), hollow=0.55, bow=0.0, off=None, char=0):
    """a bamboo culm (tile tf_cane) whose nodes are a sharp swelling, two rings each; its upper end sawn square or, with cut > 0, slashed
    to a point (the slash cut units long, its pale face and hollow a chart of its own)"""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float); L = np.linalg.norm(p1 - p0); d = (p1 - p0) / L; rng = np.random.RandomState(int(abs(seed)) % (2 ** 31)); off = rng.uniform(0, 2 * NODE) if off is None else off; r1 = r * 0.86 if r1 is None else r1; s, k = [0.0], [1.0]
    if nodes:
        q = NODE / 2 - off + NODE * np.arange(-1, int(L / NODE) + 4)
        for c in q[(q > 1.0) & (q < L - 1.0 - cut)][::int(nodes)]: s += [c - 0.55, c + 0.05]; k += [1.0, 1.11]
    elif bow: s += [L * .33, L * .67]; k += [1, 1]
    s.append(L); k.append(1.0); s = np.array(s); k = np.array(k); t = s / L; side = np.cross(d, [0, 0, 1.0] if abs(d[2]) < 0.9 else [1.0, 0, 0]); side /= np.linalg.norm(side); pts = p0 + t[:, None] * (p1 - p0) + side * (bow * np.sin(np.pi * t))[:, None]
    ph = rng.uniform(0, PI2); m = geo.tube(pts, (r + (r1 - r) * t) * k, sides=sides, mat='~tf_cane', part=frame(o=p0, seed=seed), caps=False, phase=ph); n = len(pts); V = m.V.reshape(sides + 1, n, 3); sv = np.tile(s, (sides + 1, 1))
    if cut: a = np.linspace(0, PI2, sides + 1); e = 0.5 - 0.5 * np.cos(a); V[:, -1] -= d * (cut * e)[:, None]; sv[:, -1] -= cut * e
    m.V = V.reshape(-1, 3); m.T = np.stack([m.T[:, 0] + rng.uniform(), (sv.ravel() + off) / 32.0], 1)
    if cut: m.recompute_normals(70)
    for j, sg, on in ((0, -1, caps[0]), (n - 1, 1, caps[1])):
        if on: ring = V[:-1, j]; c = geo.disk(ring.mean(0), ring, d * sg if not (cut and j) else np.cross(ring[1] - ring[0], ring[2] - ring[0]) * (1 if np.cross(ring[1] - ring[0], ring[2] - ring[0]) @ d > 0 else -1), 'cutbam', m.parts[0]); sl = cut and j; m.add(named(c, 'fa.slash%d%d' % (char, seed % 3) if sl else 'fa.saw', hollow=hollow if not sl else .60, char=char, dens=2.2 if not sl else 2.6, **(dict(asp=2 * r1 / float(np.hypot(cut, 2 * r1)), node=(-.12, .3, -.6)[seed % 3]) if sl else {})))
    m.parts = m.parts[:1]; m.FP[:] = 0; return m


def tgrid(P, key, UV, face, angle=75.0, up=0.0):
    """grid with tile coordinates UV (image v down), wound toward `face`; up: normals leaned to the sky so straw cards shade as one mass"""
    m = geo.surface(np.asarray(P, float), '~' + key, frame()); m.T = np.asarray(UV, float).reshape(-1, 2); out(m, face); m.recompute_normals(angle=angle)
    if up: m.N = m.N * (1 - up) + np.array([0, 0, up]); m.N /= np.linalg.norm(m.N, axis=1, keepdims=True)
    return m


def fringe_uv(s, u0=0.0, v0=0.655, v1=0.995):
    """T of a strip of the running fringe (lower band of tf_fringe); s = length along it in units, two rows: top, tips"""
    return np.stack([np.stack([u0 + np.asarray(s) / 64.0, np.full(len(s), v)], 1) for v in (v0, v1)], 1)


BOARD_SETS = ((0, 2), (2, 5), (5, 6), (6, 8))
def board_span(row, wd):
    """where a piece wd units wide starts and how much its boards are widened, so it stays among boards of its own kind (rows 0-1, 2-4, 5, 6-7)"""
    g0, g1 = next(q for q in BOARD_SETS if row < q[1]); n = wd / BOARD_H; r = row if row + n <= g1 else g0; return r, min(1.0, .996 * (g1 - r) / n)


def board(m, row, u0=0.0, keep=()):
    """turn the charts of a sawn piece (T 0..1 over w x h units, grain = the part's +x) into strips of tf_board, starting at board `row`; charts in keep stay as they are.
    A flat chart whose T lies askew to the grain (the fan of geo.disk) is laid out from its own plane instead"""
    vc = np.zeros(len(m.V), np.int64); vp = np.zeros(len(m.V), np.int64); vc[m.F.ravel()] = np.repeat(m.FC, 3); vp[m.F.ravel()] = np.repeat(m.FP, 3)
    for i, c in enumerate(m.charts):
        if i in keep: continue
        q = vc == i; S = m.T[q] * [c['w'], c['h']]; X = m.V[q] @ m.parts[vp[q][0]]['R'][:, 0]; X = X - X.mean(); k = np.abs((S - S.mean(0)).T @ X); a = 0 if k[0] >= k[1] else 1; fn = m.face_normals()[m.FC == i]; fn = fn[np.linalg.norm(fn, axis=1) > 1e-6]
        if np.ptp(X) > .5 and k.min() > .12 * k.max() and (fn @ fn[0] > .98 * np.linalg.norm(fn, axis=1) * np.linalg.norm(fn[0])).all(): g_ = m.parts[vp[q][0]]['R'][:, 0]; S = np.stack([m.V[q] @ g_, m.V[q] @ np.cross(fn[0] / np.linalg.norm(fn[0]), g_)], 1); a = 0
        ac = S[:, 1 - a]; ac = ac - ac.min(); wd = max(ac.max(), 1e-6); end = np.ptp(X) < .5; r = row
        ac = ac * min(1.0, .94 * BOARD_H / wd) + max(0, (BOARD_H - wd) / 2) * (1 if wd < BOARD_H else 0) if wd < BOARD_H * 1.12 else ac
        if wd >= BOARD_H * 1.12: r, sc = board_span(row, wd); ac = ac * sc
        m.T[q] = np.stack([(S[:, a] * (.25 if end else 1)) / BOARD_L + u0 + .137 * i, (r + ac / BOARD_H) / BOARD_ROWS], 1); c['mat'] = '~tf_board'; c.pop('name', None)
    return m


def bind(c, n, prims, w, k=8, off=.05, bulge=.25, rows=3, arc=None, name='fe.lash', mat='ratlt', turns=6, dens=1.5, phase=.4, inside=False):
    """rattan or cord wound tight round poles: the band lies in the plane through c with normal n and follows the hull of every pole's cut in that plane, so it
    hugs them all and closes on itself. prims = [(point, axis, radius)]; a flat piece is given by its long edges with radius 0. rows 3 = both edges tucked in
    (off) and the middle standing out (bulge), rows 2 = flat. arc = (from, to) in radians in the plane, 0 = e1: an open strap whose ends are tucked in"""
    c, n = np.asarray(c, float), np.asarray(n, float) / np.linalg.norm(n); up = np.array([0, 0, 1.0]) if abs(n[2]) < .9 else np.array([1.0, 0, 0]); e1 = np.cross(up, n); e1 /= np.linalg.norm(e1); e2 = np.cross(n, e1); B = np.stack([e1, e2], 1); s = np.linspace(-w / 2, w / 2, rows)
    M_ = 96; a = np.linspace(0, PI2, M_ + 1) + phase if arc is None else np.linspace(arc[0], arc[1], M_ + 1); E = np.stack([np.cos(a), np.sin(a)], 1); P = np.zeros((k + 1, rows, 3)); pick = None
    for j, d in sorted(enumerate(s), key=lambda q: abs(q[1])):
        o = off + (bulge if rows == 3 and j == 1 else 0); best = np.full(M_ + 1, -1e9); Q = np.zeros((M_ + 1, 2))
        for p, ax, r in prims:
            p, ax = np.asarray(p, float), np.asarray(ax, float) / np.linalg.norm(ax); x = p + ax * ((c + n * d - p) @ n) / (ax @ n); x = (x - c - n * d) @ B; q = np.linalg.inv(B.T @ (np.eye(3) - np.outer(ax, ax)) @ B + 1e-9 * np.eye(2)); v = E @ q; l = np.sqrt((v * E).sum(1)); y = x + max(r, 0) * v / l[:, None]; h = (y * E).sum(1); t = h > best; best[t] = h[t]; Q[t] = y[t]
        Q = Q + E * o
        if pick is None: g = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]); g = g / g[-1] + np.linspace(0, 1.0, M_ + 1); g /= g[-1]; pick = np.linspace(0, 1, k + 1)               # points where the band is long and where it turns
        R = np.stack([np.interp(pick, g, Q[:, i]) for i in (0, 1)], 1)
        if arc is not None: R[[0, -1]] -= E[[0, -1]] * (o + .15)
        P[:, j] = c + n * d + R @ B.T
    if arc is None: P[-1] = P[0]
    g = geo.surface(P, mat, frame()); out(g, lambda x: x - P[:-1].mean((0, 1)) if arc is None else B @ E[M_ // 2]); return named(g.recompute_normals(100), name, turns=turns, dens=dens)


_RAW = {}
def fitted(m, lod, key, build, lo, hi):
    """the old model's bounds for every LOD with ONE scale and shift, taken from LOD0: posts and wheels stay where they are when the LOD changes"""
    if lod == 0: _RAW[key] = m.bounds()
    elif key not in _RAW: _RAW[key] = build(0, True).bounds()
    a, b = _RAW[key]; lo, hi = np.asarray(lo, float), np.asarray(hi, float); k = (hi - lo) / (b - a)
    if (abs(k - 1) > .05).any(): print('fitted %s: scale %s, raw %s %s' % (key, k.round(3), a.round(1), b.round(1)))
    if build is None or m is None: return m
    m.V = (m.V - a) * k + lo; return m


def ring_tube(r, z, t, n, sides, mat, name, c=(0, 0), rr=None, **kw):
    """a hoop: closed ring of radius r at height z, t thick, in two halves sharing a chart"""
    m = geo.Mesh()
    for i in range(2):
        a = np.linspace(0, np.pi, n // 2 + 1) + i * np.pi; b = np.linspace(0, PI2, sides + 1); q = r + t * np.cos(b)[None]; P = np.stack([q * np.cos(a)[:, None] + c[0], q * np.sin(a)[:, None] + c[1], np.broadcast_to(z + (rr or t) * np.sin(b)[None], (len(a), sides + 1))], -1); s = geo.surface(P, mat, frame()); cc = np.array([c[0], c[1], 0.0]); out(s, lambda x: x - np.stack([r * (x - cc)[:, 0] / np.hypot(*(x - cc)[:, :2].T) + c[0], r * (x - cc)[:, 1] / np.hypot(*(x - cc)[:, :2].T) + c[1], 0 * x[:, 0] + z], 1)); m.add(named(s.recompute_normals(80), name, **kw))
    return m
# ---------------------------------------------------------------- rice basket
def basket(lod, fill='rice', heap=1.0, turn=0.0, lite=False):
    """thung: twill-woven split bamboo on a square foot that opens to a round mouth, three hoops at the rim bound with rattan, two rattan
    ears for the carrying ropes, a bound foot ring; heaped with paddy that has slid to one side"""
    m = geo.Mesh(); A = adder(m); n = [16 if lite else 24, 12, 8, 6][lod]
    sq = lambda a, r, z: r * (1 + 0.16 * np.clip(1 - np.asarray(z) / 17.0, 0, 1) ** 1.2 * (np.abs(np.cos(2 * a)) * -1.0 + 0.55))                     # corners at 45 degrees
    A(halves([[(12.9, 0.4), (16.6, 5.8), (19.4, 17.0), (20.2, 28.4)] if lite else [(12.9, 0.9), (15.9, 4.2), (18.5, 12.0), (19.9, 21.0), (20.2, 28.4)], [(13.0, 0.6), (17.6, 9.0), (20.2, 28.6)], [(13.4, 0.0), (18.4, 10.5), (20.6, 27.4)], [(14.4, 0.0), (20.8, 30.6)]][lod], n, 'wicker', 'rb.side', r_of=sq, nu=68, nv=40, dens=1.75, angle=80))
    if lod == 0 and not lite: A(halves([(13.3, 0.0), (14.0, 0.5), (13.6, 2.0)], 16, 'hoop', 'rb.foot', k=4, r_of=sq, hoops=2, wraps=5, dens=1.6)); b = geo.disk((0, 0, 0.5), [(12.9 * np.cos(a), 12.9 * np.sin(a), 0.5) for a in np.linspace(0, PI2, 8, endpoint=False)], (0, 0, -1), 'wicker', frame()); A(b, 'rb.base', nu=26, nv=26, dens=.5)
    if lod < 2: A(halves([(20.2, 27.3), (21.15, 28.5), (21.0, 30.7), (20.0, 31.3), (19.2, 29.2)] if lod == 0 and not lite else [(20.3, 27.3), (21.2, 29.2), (20.5, 31.2), (19.2, 29.4)] if lod == 0 else [(20.4, 27.3), (21.15, 29.4), (20.2, 31.2), (19.0, 29.0)], n, 'hoop', 'rb.rim', k=4, hoops=6, wraps=11, dens=2.0, a0=np.pi / (4 if lod == 0 else 6)))      # baked between the ears, or their shadow would show four times
    elif lod == 2: A(halves([(20.7, 26.0), (20.95, 30.9)], n, 'hoop', 'rb.rim', k=4, hoops=6, wraps=11, dens=2.0, a0=np.pi / 4))
    # the heap: rows of a dome whose top sits off the middle; it slumps by its own angle of repose
    pr = [[(19.4, 29.6), (16.6, 31.4), (11.4, 33.9), (5.4, 35.6), (0, 35.9)], [(19.4, 29.6), (11.4, 33.9), (0, 35.9)], [(20.9, 30.9), (11.4, 33.9), (0, 35.9)], [(20.6, 30.4), (0, 35.9)]][lod]; k = [12 if lite else 16, 10, 8, 6][lod]; a = np.linspace(0, PI2, k + 1); P = np.zeros((k + 1, len(pr), 3))
    for j, (r, z) in enumerate(pr):
        q = max(0.0, 1 - (r / 19.6) ** 2); h = 29.4 + (z - 29.4) * heap + 0 * a; P[:, j] = np.stack([r * np.cos(a) + 2.4 * q, r * np.sin(a) - 1.8 * q, h + (0.55 * fbm(np.cos(a) * r * .16, np.sin(a) * r * .16, 0.0, 2, seed=97) * (q > 0.05) if lod < 2 else 0) * (r > 0)], -1)
    P[-1] = P[0]; g = out(geo.surface(P, fill, frame()), (0, 0, 1)); g.T = np.stack([0.5 + g.V[:, 0] / 41, 0.5 + g.V[:, 1] / 41], 1); g.charts[0].update(w=41.0, h=41.0); A(g.recompute_normals(80), 'rb.%s' % fill, dens=1.6 if fill == 'rice' else .85)
    if lod < 2:
        for s in (-1, 1): t = np.linspace(0, np.pi, (5 if lite else 9) if lod == 0 else 4); A(pole(np.stack([s * (20.35 - 1.3 * np.sin(t)), 4.6 * np.cos(t), 28.6 + 5.6 * np.sin(t)], 1), 0.52, 4 if lod == 0 and not lite else 3, 'ratlt', caps=(False, False)), 'rb.ear', dens=1.8)
    if turn: m.transform(rot('z', turn))
    return m


def rice_basket(lod, raw=False): m = basket(lod); return m if raw else fitted(m, lod, 'rice_basket', rice_basket, (-21.2, -21.2, 0), (21.2, 21.2, 35.9))


# ---------------------------------------------------------------- water jar
def water_jar(lod, raw=False):
    """chum: a wheel-thrown stoneware jar, narrow foot, high round shoulder, short neck and rolled lip, four ears on the shoulder where a lid
    was tied down; half its two-board lid pushed over the other half; a coconut-shell dipper standing in the water"""
    m = geo.Mesh(); A = adder(m); L0 = lod == 0; n = [28, 16, 10][lod]
    pr = [[(12.6, 0), (12.9, 1.9), (13.8, 4.4), (17.6, 11.5), (20.9, 20.0), (22.7, 28.0), (22.9, 33.5), (21.4, 38.6), (18.4, 42.4), (15.6, 44.2), (15.2, 45.0)], [(12.4, 0), (13.6, 4.4), (20.4, 18.5), (22.9, 31.5), (19.8, 41.0), (15.2, 45.0)], [(12.6, 0), (20.6, 18), (22.9, 32), (15.4, 45.0)]][lod]
    A(halves(pr, n, 'glaze', 'wj.body' if lod < 2 else 'wj.bodyf', z0=0, z1=1, turn=0.5, dens=1.15 if lod < 2 else .3, angle=75))      # the far body is baked without the ears' shadows
    A(halves([(15.2, 45.0), (16.8, 45.4), (16.8, 46.7), (15.4, 47.1), (13.9, 45.8), (15.8, 41.8)] if L0 else [(15.2, 45.0), (17.0, 45.8), (15.8, 47.0), (14.0, 46.2), (15.6, 41.8)][:5 if lod == 1 else 4], n, 'glaze', 'wj.lip', k=4 if lod < 2 else 2, z0=0.97, z1=0.001, turn=0.25, dens=1.2, angle=80))
    if lod < 2: A(geo.disk((0, 0, 42.4), [(15.3 * np.cos(a), 15.3 * np.sin(a), 42.4) for a in np.linspace(0, PI2, 14 if L0 else 8, endpoint=False)], (0, 0, 1), 'water', frame()), 'wj.water', dens=.35)
    else: A(geo.disk((0, 0, 46.0), [(14 * np.cos(a), 14 * np.sin(a), 46.0) for a in np.linspace(0, PI2, n, endpoint=False)], (0, 0, 1), 'water', frame()), 'wj.waterf', dens=.12)
    def ear(a, n, sides):                                                  # a loop of clay luted on: both ends run into the shoulder, thumbed flat there
        e = np.linspace(-.35, np.pi + .35, n); q = [((19.6 + 3.1 * np.sin(t)) * np.cos(a) - 2.5 * np.cos(t) * np.sin(a), (19.6 + 3.1 * np.sin(t)) * np.sin(a) + 2.5 * np.cos(t) * np.cos(a), 39.6 + 1.3 * np.sin(t)) for t in e]; w = np.abs(np.linspace(-1, 1, n)); A(pole(q, None, sides, 'glaze', rr=.68 + .62 * w ** 3, caps=(False, False)), 'wj.ear', z0=0.8, z1=0.0, turn=0.1, dens=1.4)
    if L0:
        for k in range(4): ear(np.pi / 4 + k * np.pi / 2, 6, 4)
    elif lod == 1: [ear(np.pi / 4 + k * np.pi / 2, 4, 3) for k in range(4)]
    # lid boards: half discs of two planks each on cleats; the second lies on the first, turned a little
    def half(z, t, deg, nm, seed, cl):
        k = [10, 5, 3][lod]; a = np.linspace(-np.pi / 2, np.pi / 2, k + 1); b = geo.Mesh(); r = 16.4; pl = lambda d: np.vstack([np.stack([(r - d) * np.cos(a), (r - d) * np.sin(a)], 1)]) + [d * 0.6, 0]
        rings = [(0, pl(0.35)), (0.3, pl(0)), (t - 0.35, pl(0)), (t, pl(0.4))] if L0 else [(0, pl(0)), (t, pl(0))]; b.add(named(MG.vloft(rings, 'wood', frame(R=rot('z', 90), seed=seed, tone=.7), cap_top=True, angle=40), nm)); b.parts[0]['R'] = rot('z', 90); board(b, 6, .11 * seed)
        if cl and lod < 2: b.add(named(bevel_box(3.6, -11.5, t - 0.05, 6.2, 11.5, t + 1.05, 0.25 if L0 else 0.05, 'wood', frame(R=rot('z', 90), seed=seed + 3, tone=.4), skip=('-z',)), 'wj.cleat'))
        return b.transform(rot('z', deg), (0, 0, z))
    A(half(47.0, 1.15, 205, 'wj.lid', 3, False)); A(half(48.15, 1.2, 192, 'wj.lid2', 5, True).transform(None, (-0.6, 0.5, 0)))
    if lod < 2:                                                          # dipper: half a coconut on a stick, leaning in the open half
        d = geo.lathe([(0, -2.6), (2.0, -1.9), (3.0, 0), (3.1, 0.6)] if L0 else [(0, -2.6), (3.1, 0.6)], 9 if L0 else 5, 'shell'); i_ = geo.lathe([(3.1, 0.6), (2.7, 0), (0, -2.0)] if L0 else [(3.1, .6), (0, -1.5)], 9 if L0 else 5, 'shell'); i_.F = i_.F[:, ::-1]; i_.recompute_normals(60); d = named(d, 'wj.dip'); i_ = named(i_, 'wj.dipin'); d.add(i_); A(d.transform(euler(-30, 0, 24), (7.4, -4.4, 43.2))); A(pole([(5.2, -3.1, 41.8), (10.0, -6.0, 45.0), (17.4, -10.2, 50.0)], None, 5 if L0 else 3, 'wood', 7, rr=[.55, .5, .6]), 'wj.stick', dens=1.2)
    return m if raw else fitted(m, lod, 'water_jar', water_jar, (-23, -22.9, 0), (23, 22.9, 50.4))


# ---------------------------------------------------------------- bamboo fence
def strap(xp, w, rz, ry, rr, s):
    """the tie of an outer pale: rattan over the rail, slantwise across the pale's face and in under the rail. xp(z) = the pale's middle, w its half width;
    the band's edges run along the rail behind and along the pale in front, so it lies flat on both"""
    q = rr + .07; R = lambda t: (ry + q * np.cos(np.radians(t)), rz + q * np.sin(np.radians(t))); P = []
    for t, a, b in ((108, -w - .70, -w - 1.75), (50, -w - .62, -w - 1.60)): P.append([(xp(rz) + s * x, *R(t)) for x in (a, b)])
    for x, a, b in ((-.55 * w, 1.15, -.05), (.55 * w, .05, -1.15)): P.append([(xp(rz + z) + s * x, 5.17, rz + z) for z in (a, b)])
    P.append([(xp(rz) + s * x, *R(-58)) for x in (w + 1.60, w + .62)]); g = out(geo.surface(P, 'ratlt', frame()), (0, 1, 0)); return named(g.recompute_normals(100), 'fe.tie', turns=2, dens=1.5)


def fence_run(lod, length, seed, hz=1.0, pitch=5.05, fine=True, step=32.0, gate=None):
    """a village fence along x: culm posts in the ground, two culm rails lashed to them crosswise with rattan, split-bamboo pales (skin side out, cut
    slantwise) before and behind the rails, the outer ones strapped to them; rail ends poke past the posts, one pale has slipped, one is broken off. hz:
    height factor; fine False: the lighter build of the pig pen. gate = (x0, x1): no pales there, loose poles in cord loops instead"""
    m = geo.Mesh(); A = adder(m); rng = np.random.RandomState(seed); L0 = lod == 0; X = np.linspace(-length / 2, length / 2, int(round(length / step)) + 1); c = [0, 0, 1, 1][lod] if fine else 1; Z = (17.5 * hz, 47.5 * hz); posts, rails = [], []
    for i, x in enumerate(X): z = (62 + rng.uniform(-4, 4)) * hz; p, q = np.array([x, 0, -4 * hz]), np.array([x + rng.uniform(-1.6, 1.6), rng.uniform(-.1, .4), z]); posts.append((p, q - p)); A(cane(p, q, 1.98, seed + 7 * i, [6 - c, 4, 3, 3][lod], nodes=2 * (L0 and fine), caps=(False, True)))
    for j, z in enumerate(Z):
        a, b = (-length / 2 - 2.3, 2.95, z + rng.uniform(-1, 1)), (length / 2 + 2.3, 2.95, z + rng.uniform(-1, 1)); a, b = (a, b) if j else (b, a); a, b = np.array(a), np.array(b); rails.append((a, b - a)); at_ = lambda x: a + (b - a) * (x - a[0]) / (b[0] - a[0])
        for p, q in ((a, b),) if not gate else ((a, at_(gate[0] + 2.6)), (at_(gate[1] - 2.6), b)): A(cane(p, q, 1.42, seed + 101 + j, [5 - c, 4 - c, 3, 3][lod], nodes=2 * (L0 and (fine or j > 0)), caps=(lod != 1, True)))
        for i, (p, d) in enumerate(posts if lod < (2 if fine else 1) else ()):
            t = (z - p[2]) / d[2]; pc = p + d * t; rz = (a + (b - a) * (pc[0] - a[0]) / (b[0] - a[0]))[2]; pr = [(p, d, 1.98 * (1 - .14 * t)), (a, b - a, 1.42)]; o = np.array([pc[0], 1.5, rz])
            for s in ((-1, 1) if L0 and (fine or j) else (1 - 2 * (i % 2),)): full = L0 and fine and s > 0; A(bind(o, (s, 0, 1.12), pr, (1.7 if s > 0 else 1.6) if L0 else 2.4, [(9 if s > 0 else 8) if fine else 6, 5][lod], off=.08 if full else .22, bulge=.36, rows=3 if full else 2, phase=.45))
    xs = np.arange(-length / 2 + 3.6, length / 2 - 2, pitch); br = len(xs) // 3; sl = 2 * len(xs) // 3
    for k, x in enumerate(xs):
        w = rng.uniform(0.85, 1.6); y = 4.48 if k % 2 else 1.42; z1 = (46.5 + rng.uniform(-6.5, 9.5)) * hz; z0 = -2.4; dx = rng.uniform(-1, 1)
        if min(abs(x - X)) < 3.2 and y < 3: y = 4.48
        if k == br: z1 = 33.0 * hz
        if k == sl: dx = 4.6 * hz; z0 = 1.8; z1 = 43 * hz
        if gate and gate[0] < x < gate[1]: continue
        if lod == 2 and k % 4 == 3 or lod == 3 and k % 2: continue                                  # far LODs drop pales, the others stay where they stand
        w = w * (1 if lod < 2 else 1.12 if lod == 2 else 1.5); A(pale((x, y, z0), (x + dx, y, z1), w, seed + 300 + k, lod if fine else max(lod, min(lod + 1, 2)), 1 if y > 3 else -1))
        if L0 and fine and y > 3:
            for (a, d) in rails:
                t = (x - a[0]) / d[0]; rz = float((a + d * t)[2])
                if rz < z1 - 2.0: A(strap(lambda z: x + dx * (z - z0) / (z1 - z0), w, rz, 2.95, 1.42 * (1 - .14 * t), 1 if k % 3 else -1))
    if gate:                                                                # three loose poles that slide out of cord loops
        g0, g1 = gate; gp = [min(range(len(X)), key=lambda i: abs(X[i] - g)) for g in gate]
        for j, z in enumerate((9.5, 18.0, 26.5) if lod < 2 else (10, 25)):
            p, q = np.array([g0 - 4.5 - j, 3.0, z + .6]), np.array([g1 + 6.5 - 2 * j, 3.0, z - .5]); A(cane(p, q, 1.2, seed + 70 + j, [5, 4, 3, 3][lod], nodes=2 * L0, caps=(lod < 2, lod < 2)))
            for i in gp if L0 else (): o, d = posts[i]; A(bind((X[i], 1.2, z), ((-1) ** j * .8, 0, 1), [(o, d, 1.95), (p, q - p, 1.35)], .9, 7, off=.16, rows=2, name='fe.cord', mat='coir', turns=2))
    return m


def fence(lod, length, seed, lo, hi, raw=False): m = fence_run(lod, length, seed); return m if raw else fitted(m, lod, ('fence', length), lambda l, r: fence(l, length, seed, lo, hi, r), lo, hi)
def pale(p0, p1, w, seed, lod, face=1):
    """a split-bamboo pale: a third of a culm's round, skin outward, its pith side flat; top slashed at a slant. v is the real height, so nodes lie level"""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float); rng = np.random.RandomState(seed); L = np.linalg.norm(p1 - p0); off = rng.uniform(0, 32); sl = rng.uniform(-1.6, 1.6); m = geo.Mesh(); t = 0.62; u0 = rng_u(seed)
    pr = [(-w, 0.0), (-w * 0.55, t), (w * 0.55, t), (w, 0.0)] if lod == 0 else [(-w, 0.0), (0, t), (w, 0)] if lod == 1 else [(-w, 0), (w, 0)]
    q = np.array([[p + np.array([x, face * y, 0]) for p in (p0, p1 + [0, 0, sl * x / w])] for x, y in pr]); g = tgrid(q, 'tf_cane', [[(u0 + x * 0.085, off / 32), (u0 + x * 0.085, (off + L + sl * x / w) / 32)] for x, y in pr], (0, face, 0), 60); m.add(g)
    b = q[[0, -1]] - ([0, face * .08, 0] if lod > 1 else 0); m.add(tgrid(b, 'tf_cane', [[(.5 + u0 + x * .085, off / 32), (.5 + u0 + x * .085, (off + L + sl * x) / 32)] for x in (-1, 1)], (0, -face, 0)))
    if lod == 0: r = q[:, 1]; c = geo.surface(np.stack([r[[0, 3]], r[[1, 2]]], 1), 'cutbam', frame()); out(c, (0, 0, 1)); c.recompute_normals(); m.add(named(c, 'fa.pale', hollow=0.0, dens=2.0))
    return m
def rng_u(seed): return float(hash01(np.array([seed]), 7)[0])


KIT.add('rice_basket', rice_basket, 3); KIT.add('water_jar', water_jar, 3)
KIT.add('bamboo_fence', lambda l: fence(l, 128, 96, (-67.3, -2.2, -4.1), (66.5, 5.2, 65.3)), 4); KIT.add('bamboo_fence_64', lambda l: fence(l, 64, 97, (-34.2, -2.2, -4.0), (35.3, 5.2, 65.8)), 4)

# ---------------------------------------------------------------- fish trap
def fish_trap(lod, raw=False):
    """lo: a long basket of thin bamboo splints bound with rattan, a funnel in its mouth that lets fish in and not out, hoops inside the binding,
    the tail tied shut round a plug; it leans, tail up, on the stake that holds it in the stream"""
    m = geo.Mesh(); A = adder(m); L0 = lod == 0; n = [14, 10, 6][lod]; R = rot('y', 70); o = np.array([0, 0, 8.0]); W = lambda x: x.transform(R, o)
    pr = np.array([[(8.7, 0), (10.9, 8), (11.7, 17), (10.4, 26), (7.0, 35), (3.2, 43), (1.9, 45.2), (3.5, 48)], [(8.8, 0), (11.7, 16), (7.6, 34), (1.8, 45), (3.5, 48)], [(9.2, 0), (11.6, 17), (1.9, 45), (3, 48)]][lod], float); rr = lambda z: np.interp(z, pr[:, 1], pr[:, 0])
    def skin(p, rep, n, ins=False, v0=0.0):
        a = np.linspace(0, PI2, n + 1); P = np.stack([p[:, 0] * np.cos(a)[:, None], p[:, 0] * np.sin(a)[:, None], np.broadcast_to(p[:, 1], (n + 1, len(p)))], -1); P[-1] = P[0]; s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]); g = geo.surface(P, '~tf_splint', frame()); g.T = np.stack([np.repeat(a / PI2 * rep, len(p)), np.tile(v0 + s / 16.0, n + 1)], 1)
        out(g, lambda x: x * [1, 1, 0] * (-1 if ins else 1)); return g.recompute_normals(80)
    A(W(skin(pr, 4, n)))
    if lod < 2: A(W(skin(np.array([(8.6, 0.2), (5.2, 5.6), (2.9, 11.5)] if L0 else [(8.6, .2), (2.9, 11.5)], float), 3, 10 if L0 else 6, True)))
    for i, (z, t) in enumerate(((0.2, .75), (9.5, .42), (21, .46), (32.5, .42)) if L0 else ((0.2, .75), (19, .40), (33, .36)) if lod == 1 else ()): A(W(ring_tube(rr(z) + (0.05 if i else 0), z, t, n, 4 if L0 and not i else 3, 'hoop' if not i else 'ratlt', 'ft.mouth' if not i else 'ft.ring', dens=1.6, hoops=2, wraps=9)))
    if L0:
        for k in range(7):                                               # the thicker outer splints that carry it
            a = k * PI2 / 7 - np.pi / 2; z = pr[:-1, 1]; r = pr[:-1, 0]; q = []
            for d, h in ((-0.33, 0.05), (0, 0.36), (0.33, 0.05)): q.append(np.stack([(r + h) * np.cos(a) - d * np.sin(a), (r + h) * np.sin(a) + d * np.cos(a), z], -1))
            q = np.array(q); s_ = z / 32 + rng_u(k); A(W(tgrid(q, 'tf_cane', [[(rng_u(k + 40) + j * .05, v) for v in s_] for j in range(3)], (np.cos(a), np.sin(a), 0), 80)))
    A(W(pole([(0, 0, 43.6), (0, 0, 46.8)], None, [7, 5, 3][lod], 'coir', rr=[2.9, 2.5], caps=(False, False))), 'ft.tie', turns=4, dens=1.5)
    A(W(geo.disk((0, 0, 47.6), [((3.3 if lod < 2 else 2.95) * np.cos(a), (3.3 if lod < 2 else 2.95) * np.sin(a), 47.4) for a in np.linspace(0, PI2, 7 if lod < 2 else 6, endpoint=False)], (0, 0, 1), 'straw', frame())), 'ft.plug', dens=1.4)
    # the stake: driven in beside the body, tied at a hoop
    rt = rr(36.0); c = R @ np.array([0, -(rt + .35), 36.0]) + o; sd = R @ np.array([0, .47, 1.0]); s0, s1 = np.array([c[0] + 2.2, c[1] - 1.75, 0]), np.array([c[0] - .8, c[1] - 1.05, 27.6]); st = s1 - s0; A(cane(s0, s1, 1.15, 41, [5, 4, 3][lod], nodes=L0, cut=3.4 if L0 else 0, caps=(False, L0)))
    if L0: A(W(ring_tube(2.95, 11.5, .30, 6, 3, 'ratlt', 'ft.throat', dens=1.6)))
    if lod < 2:                                                             # the lashing: two turns, closed round the stake and the carrying splint on that side
        p = s0 + st * (c[2] - s0[2]) / st[2]; q = (p + c) / 2; ax, bx = st / np.linalg.norm(st), sd / np.linalg.norm(sd)
        for s in (-1, 1) if L0 else (1,): A(bind(q, ax + s * .9 * bx, [(p, ax, 1.10), (c, bx, .45)], 1.15 if L0 else 1.8, 6 if L0 else 5, off=.14, bulge=.3, rows=3 if s > 0 and L0 else 2, name='ft.lace', turns=2))
    return m if raw else fitted(m, lod, 'fish_trap', fish_trap, (-2.7, -12, 0.0), (46.1, 12, 27.3))


def straw(ctx, base=c3(0.56, 0.475, 0.31), dark=c3(0.30, 0.235, 0.135)):
    """cut straw ends / loose straw: fine stalks at all angles"""
    P = ctx.P; f = fbm(P[:, 0] * 0.6 + P[:, 2], P[:, 1] * 3.2, P[:, 2] * 0.7, 4, seed=331) * 0.5 + 0.5; g = H.ridged(P[:, 0] * 1.6, P[:, 1] * 1.6, P[:, 2] * 1.6, 3, seed=332); col = mix(dark, base, np.clip(0.2 + 0.9 * f * (0.4 + g), 0, 1)); return dict(color=np.clip(col * (0.55 + 0.45 * ctx.ao)[:, None], 0, 1), rough=np.full(ctx.n, 0.92), metal=np.zeros(ctx.n), height=0.2 * g)
SH['straw'] = straw


# ---------------------------------------------------------------- straw stack
def straw_body(pf, zs, n, u0=0.0):
    """the combed outside of a stack: straw running down the surface r = pf(angle, z); -> mesh"""
    a = np.linspace(0, PI2, n + 1); a[-1] = 0; P = np.stack([np.stack([(r := pf(a, z)) * np.cos(a), r * np.sin(a), np.full(n + 1, z)], -1) for z in zs], 1); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=1), axis=2).mean(0))]); rp = max(1, round(PI2 * np.linalg.norm(P[..., :2], axis=2).max() / 64)); a = np.linspace(0, PI2, n + 1)
    g = tgrid(P, 'tv_thatch', np.stack(np.broadcast_arrays((a / PI2 * rp)[:, None] + u0, s[None] / 64), -1), (0, 0, 1), 85); out(g, lambda x: x * [1, 1, 0]); return g.recompute_normals(85)


def slope_n(pf, a, z):
    """outward normal of a stack's skin at angle a, height z: what lies on it is lit like it"""
    s = (pf(a, z - 3.0) - pf(a, z + 3.0)) / 6.0; n = np.stack([np.cos(a), np.sin(a), np.clip(s, -.3, 3)], -1); return n / np.linalg.norm(n, axis=1, keepdims=True)


def course(pf, z, l, lift, n, seed, skip=None, amp=2.2, top=-1.2):
    """one course of straw all round a stack: a closed fringe, its upper edge pressed into the body, its cut ends standing off below; skip = (angle, half width)
    where it has been pulled out"""
    r = np.random.RandomState(seed); p = r.uniform(0, 6.28, 3); a = np.linspace(0, PI2, n + 1); w = amp * (.6 * np.sin(2 * a + p[0]) + .4 * np.sin(5 * a + p[1])); ln = l * (1 + .16 * np.sin(3 * a + p[2]) + .10 * np.sin(7 * a + p[0])); w[-1], ln[-1] = w[0], ln[0]; a_ = a.copy(); a_[-1] = 0; P, N = [], []
    for q, o in ((0, top), (1, lift)): zz = np.maximum(z + w - ln * q, .4); rr = pf(a_, zz) + o; P.append(np.stack([rr * np.cos(a_), rr * np.sin(a_), zz], -1)); N.append(slope_n(pf, a_, zz))
    c = np.linalg.norm(np.diff(P[1], axis=0), axis=1); s = np.concatenate([[0], np.cumsum(c)]); s = s / s[-1] * max(1, round(s[-1] / 64)) * 64; g = tgrid(np.stack(P, 1), 'tf_fringe', fringe_uv(s, r.rand()), (0, 0, 1)); out(g, lambda x: x * [1, 1, 0]); g.N = np.stack(N, 1).reshape(-1, 3)
    if skip: sg = (g.F // 2).min(1); mid = PI2 * (sg + .5) / n; k = np.abs((mid - skip[0] + np.pi) % PI2 - np.pi) > skip[1]; g.F, g.FC, g.FP = g.F[k], g.FC[k], g.FP[k]
    return g


def tuft(pf, a, z, w, l, lift, k, skew=0.0, seg=2):
    """one hank (cell k of tf_fringe) combed down the skin pf at angle a, its ragged top at height z lying on the skin, its cut ends standing off by lift"""
    t = np.linspace(-1, 1, seg + 1); r0 = max(float(pf(np.array([a]), z - l / 2)[0]), 4.0); dr = float(pf(np.array([a]), z)[0] - pf(np.array([a]), z - l)[0]); sl = np.hypot(dr, l); P, N = [], []
    for q, o in ((0, .12), (1, lift)): zz = z - l * l / sl * q; aa = a + t * w / 2 / r0 + skew * q; r = pf(aa, zz) + o; P.append(np.stack([r * np.cos(aa), r * np.sin(aa), 0 * t + zz], -1)); N.append(slope_n(pf, aa, zz))
    g = tgrid(np.stack(P, 1), 'tf_fringe', hank_uv(k, seg), (0, 0, 1)); out(g, lambda x: x * [1, 1, 0]); g.N = np.stack(N, 1).reshape(-1, 3); return g


def hank_uv(k, seg=1, flip=False):
    """T of a card (seg + 1, 2) holding one whole hank: top edge, tips"""
    u = (k % 4 + np.linspace(.01, .99, seg + 1)[::-1 if flip else 1]) / 4; return np.stack([np.stack([u, 0 * u + v], 1) for v in (.004, .622)], 1)
def haystack(lod, raw=False):
    """cay rom: threshed rice straw trodden down course by course round a bamboo pole, combed so that every course sheds rain over the one below,
    drawn in under the pole's top and tied; an old pot stands on the pole to keep the rain from running down it. The buffalo has eaten a hollow on
    one side, loose straw lies round the foot"""
    m = geo.Mesh(); A = adder(m); L0 = lod == 0; rng = np.random.RandomState(100); n = [20, 14, 9, 7][lod]
    zs, rs = np.array([0, 9, 24, 40, 56, 70, 82, 91, 95]), np.array([39.0, 45.5, 46.6, 43.5, 38.3, 30.0, 19.0, 7.0, 2.6]); ea = 2.1
    def pf(a, z):                                                          # course steps, slumps, the hollow the buffalo ate
        z = np.asarray(z, float); a = np.asarray(a, float); d = np.abs((a - ea + np.pi) % PI2 - np.pi); r = np.interp(z, zs, rs); st = (z + 3.5 * np.cos(a * 2 + z * .02) + 2 * np.cos(3 * a)) / 17.0
        return r * (1 + 0.03 * np.cos(3 * a + 1) + 0.03 * np.cos(2 * a - 1)) + np.clip(r / 25, 0, 1) * (1.8 * (0.5 - st % 1.0) + 2.4 * fbm(np.cos(a) * 1.6, np.sin(a) * 1.6, z * .045, 3, seed=61)) - 2.5 * np.clip(1 - (d / 0.80) ** 2, 0, 1) ** 1.3 * np.clip(1 - (np.abs(z - 16) / 22) ** 2, 0, 1)
    A(straw_body(pf if lod < 2 else (lambda a, z: pf(a, z) + 5.0 * (z < 1)), [[0, 5, 13, 21, 30, 39, 48, 57, 66, 75, 84, 91, 95], [0, 16, 34, 52, 68, 82, 95], [0, 24, 52, 76, 95], [0, 30, 66, 95]][lod], n, .3))
    if lod < 3:                                                             # courses lapping each other, and single hanks that have slipped
        for k, z in enumerate(np.linspace(13, 89, 9) if L0 else (15, 27, 39, 51, 63, 74, 86) if lod == 1 else (19, 47, 64, 85)): A(course(pf, z, [12.5, 13.5, 17][lod], [1.5, 1.9, 1.9][lod], int(round(20 * max(np.interp(z, zs, rs) / 45, .55))) if L0 else n, 900 + k, (ea, .42) if z < 34 and lod < 2 else None, [2.2, 1.6, 3.6][lod], [-1.2, -.5, .3][lod]))
    if lod < 2:
        for k, z in enumerate(np.linspace(20, 90, [8, 5][lod])):
            c = int(round([10, 6][lod] * max(np.interp(z, zs, rs) / 45, .4)))
            for i in range(c):
                a = (i + .5 * (k % 2) + rng.uniform(-.38, .38)) * PI2 / c; zz = z + rng.uniform(-5, 5); w = rng.uniform(13, 20); d = abs((a - ea + np.pi) % PI2 - np.pi)
                if d < .75 and zz < 42 or zz > 92: continue
                A(tuft(pf, a, zz, min(w, 5 + .5 * np.interp(zz, zs, rs)), min(rng.uniform(15, 20), zz - .5), rng.uniform(.9, 2.6), rng.randint(4), rng.uniform(-.05, .05)))
    # foot: straw pulled out and trodden flat, lying outward, more of it where the beast stands
    for i in range([15, 7, 0, 0][lod]):
        a = i * PI2 / 13 * (1 if L0 else 1.85) + rng.uniform(-.2, .2) if i < 13 else ea + (i - 13.5) * .5; r = float(pf(np.array([a]), 2.0)[0]) - 2.5; w = rng.uniform(8, 11); d = np.array([np.cos(a), np.sin(a), 0]); q = np.array([-d[1], d[0], 0]); l = min(rng.uniform(13, 18), 49.5 - r) if i < 13 else 19; z = rng.uniform(4, 8) if i < 13 else 1.5; P = np.stack([[d * (r + f * l) + q * w * s * (.8 + .3 * f) + [0, 0, z * (1 - f) ** 1.6 + .25 + .05 * (i % 4)] for f in (0, .4, 1)] for s in (-1, 1)]); uv = hank_uv(i, 1); A(tgrid(P, 'tf_fringe', np.stack([uv[:, 0], uv[:, 0] * [1, 0] + [0, .25], uv[:, 1]], 1), (0, 0, 1), 80, up=.4))
    # top: straw drawn up and tied round the pole, the pot over it
    k = [10, 7, 5, 4][lod]; g = geo.lathe([(8.5, 89.5), (4.6, 93.2), (3.0, 95.0), (4.0, 97.2), (0, 97.6)] if lod < 2 else [(8, 90), (3, 97)], k, '~tv_thatch'); g.T = g.T * [0.5, 0.19] + .2; A(g)
    if lod < 3: A(pole([(0, 0, 94.2), (0, 0, 95.8)], 3.35, k, 'coir', caps=(False, False)), 'hs.tie', turns=3)
    A(cane((0, 0, 97) if lod else (0.4, .2, 96), (0.3, 0, 101.5), 1.7, 105, [6, 4, 3, 3][lod], nodes=False, caps=(False, False)))
    A(halves([(4.5, 97.5), (5.1, 97.8), (4.4, 98.7), (4.5, 99.2), (5.6, 100.5), (5.7, 101.6), (4.8, 103.0), (2.8, 103.8), (0, 104.0)] if L0 else [(5.1, 97.6), (4.4, 98.9), (5.7, 101.2), (3.6, 103.6), (0, 104)] if lod == 1 else [(5, 97.6), (5.6, 101.4), (0, 104)], [16, 10, 6, 4][lod], 'clay', 'hs.pot', dens=1.2))
    if L0: A(pole([(0, 0, -4), (0, 0, 2)], 1.9, 5, '~tf_cane', caps=(False, False)))
    if L0:                                                                  # the trodden straw reaches to the old model's edge on each side
        lo = (m.V[:, 2] < 3) & (np.hypot(m.V[:, 0], m.V[:, 1]) > 40)
        for ax, sg, t in ((0, -1, 51), (0, 1, 48.6), (1, -1, 50.5), (1, 1, 50.1)): e = m.V[lo, ax] * sg; q = e > 30; v = m.V[lo]; v[q, ax] = sg * (30 + (e[q] - 30) * (t - 30) / (e.max() - 30)); m.V[lo] = v
    m.V[:, 0] += 2.6 * (m.V[:, 2].clip(0) / 97) ** 2; return m if raw else fitted(m, lod, 'haystack', haystack, (-51, -50.5, -4), (48.6, 50.1, 104))


def clay(ctx):
    """coarse earthenware from the kitchen: grey-brown body, thrown rings, soot that never comes off, rain streaks, a chipped rim"""
    n = H.n3(ctx, .25, 4, 451); f = H.n3(ctx, 2.2, 3, 452); st = H.n3(ctx, .9, 3, 453, sz=.06); rg = .5 + .5 * np.cos(ctx.T[:, 1] * 95); col = mix(c3(.325, .280, .232), c3(.235, .203, .170), n) * (.90 + .16 * f + .05 * rg)[:, None]; col = mix(col, c3(.085, .075, .066), np.clip(1.25 * ss(.42, .75, n + .25 * (f - .5)), 0, 1) * .80); col = mix(col, c3(.36, .32, .26), ss(.60, .85, st) * .28); col = mix(col, c3(.37, .30, .235), ss(.4, .8, ctx.edge) * ss(.5, .65, f) * .7); col = mix(col, col * .5, ctx.cav * .7)
    return dict(color=np.clip(col * (.6 + .4 * ctx.ao)[:, None], 0, 1), rough=np.clip(.86 + .06 * f, 0, 1), metal=np.zeros(ctx.n), height=.03 * rg + .03 * f)
SH['clay'] = clay


KIT.add('haystack', haystack, 4)
KIT.add('fish_trap', fish_trap, 3)
# ---------------------------------------------------------------- punji stakes
def soil(ctx):
    """dug earth: crumbs and clods, drier on top, running out into the ground round it"""
    P = ctx.P; ao = np.maximum(ctx.ao, .85 * K.cparam(ctx, 'heap')); f = H.n3(ctx, 0.5, 5, 341); f1, f2, cid = cells(P[:, 0] * 0.9, P[:, 1] * 0.9, P[:, 2] * 0.9, seed=8); g = ss(0.55, 0.1, f1); col = mix(c3(0.285, 0.238, 0.180), c3(0.425, 0.362, 0.275), 0.65 * f + 0.4 * g * hash01(cid, 3)) * (0.78 + 0.27 * g)[:, None]; rim = K.cparam(ctx, 'heap') * ss(.62, .20, ctx.T[:, 1] + .30 * (f - .5)); col = mix(col, c3(.40, .345, .265) * (.85 + .30 * f)[:, None], rim * .9)
    return dict(color=np.clip(col * (0.7 + 0.3 * ao)[:, None], 0, 1), rough=np.full(ctx.n, .95), metal=np.zeros(ctx.n), ao=ao, height=(0.35 * g + 0.2 * f) * (1 - .7 * rim))
SH['soil'] = soil


def slat(p0, p1, w, seed, L0):
    """a split of thick bamboo whittled to a point: skin outside, pale pith inside"""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float); d = (p1 - p0) / np.linalg.norm(p1 - p0); L = np.linalg.norm(p1 - p0); a = rng_u(seed) * PI2; s = np.cross(d, [np.cos(a), np.sin(a), .1]); s /= np.linalg.norm(s); n = np.cross(s, d); tp = 5 + 4 * rng_u(seed + 3); rows = [0, L - tp, L]; m = geo.Mesh(); u = rng_u(seed + 5)
    pr = [(-1, 0), (-.5, .55), (.5, .55), (1, 0)] if L0 else [(-1, 0), (0, .55), (1, 0)]; P = np.array([[p0 + d * r + s * w * x * (1 if k < 2 else .10) + n * y * w * (1 if k < 2 else .1) for k, r in enumerate(rows)] for x, y in pr]); m.add(tgrid(P, 'tf_cane', [[(u + x * .1, (r + 40 * u) / 32) for r in rows] for x, _ in pr], n, 60)); g = geo.surface(P[[0, -1]], 'cutbam', frame()); out(g, -n); m.add(named(g, 'fa.slat', hollow=0.0, char=0, dens=1.6)); return m


def punji_stakes(lod, raw=False):
    """a patch of bamboo stakes set at a lean in rammed earth: culms slashed to a long point and browned over the fire, a few split slats between them, one that has snapped and
    lies beside its stump; the pit floor below ground"""
    m = geo.Mesh(); A = adder(m); rng = np.random.RandomState(107); r2 = np.random.RandomState(8); L0 = lod == 0; k = [12, 8, 8][lod]
    for i in range(14):
        x, y = rng.uniform(-30, 30), rng.uniform(-30, 30); p = np.array([x + rng.uniform(-4, 4), y + rng.uniform(-4, 4), rng.uniform(16, 26)]); d = p - [x, y, -8]; f = np.array([x, y, -8.0]) + d * (4.5 if L0 else 6) / d[2]; ct = (5.5, 9.5, 4.2, 7.5, 11, 6.2, 8.3)[i % 7]; r = r2.uniform(1.0, 1.55)
        if i in (2, 6, 9, 12): A(slat(f, p, r2.uniform(1.0, 1.5), 640 + i, L0))
        elif i == 4: h = p - d * .52; A(cane(f, h, 1.35, 600 + i, [6, 4, 3][lod], nodes=L0, cut=2.0, caps=(False, lod < 2), char=0)); q = np.array([h[0] - 2, h[1] + 1.5, 1.2]); A(cane(q, q + [9.5, -8.5, -.2], 1.25, 610, [5, 4, 3][lod], nodes=False, cut=5.5, caps=(L0, lod < 2), char=1, r1=1.1)) if lod < 2 else None
        else: A(cane(f, p, r if lod < 2 else 1.4, 600 + i, [6, 4, 3][lod], nodes=2 * L0, cut=ct, caps=(False, True), char=1, r1=r * .84))
        hq = r2.uniform(-1.15, 1.15, 8)
        if lod < 2:                                    # earth heaped and trodden round the foot, its edge under the ground
            n = 7 if L0 else 5; a = np.linspace(0, PI2, n + 1) + i; q = 5.3 + .8 * np.sin(2 * a + i) + hq[:n + 1]; q[-1] = q[0]; c = np.array([x, y, 0]) + d * [1, 1, 0] * 8 / d[2]; P = np.stack([np.stack([q * np.cos(a), q * np.sin(a), 0 * a - 1.2], -1), np.stack([1.1 * np.cos(a), 1.1 * np.sin(a), 0 * a + 1.25], -1)], 1) + c; g = out(geo.surface(P, 'soil', frame()), (0, 0, 1)).recompute_normals(85); g.N = g.N * .45 + [0, 0, .55]; g.N /= np.linalg.norm(g.N, axis=1, keepdims=True); A(g, 'pj.soil', dens=1.2, heap=1)
    ring = np.array([(40 * np.cos(a), 40 * np.sin(a)) for a in np.linspace(0, PI2, k, endpoint=False)]); A(MG.vloft([(-8.2, ring), (-4.2, ring)], 'soil', frame(), cap_top=True, cap_bottom=True), 'pj.pit', dens=.2)
    return m if raw else fitted(m, lod, 'punji', punji_stakes, (-40, -40, -8.2), (40, 40, 25.9))


# ---------------------------------------------------------------- camouflage net
def burlap(ctx, tones=((0.27, 0.27, 0.175), (0.165, 0.185, 0.115), (0.315, 0.25, 0.165))):
    """a strip of dyed sacking: coarse weave, frayed pale edges"""
    u, v = ctx.S[:, 0], ctx.S[:, 1]; w = 0.5 + 0.25 * np.cos(u * 16) + 0.25 * np.cos(v * 16); c = np.array(tones, np.float32)[K.cparam(ctx, 'dye').astype(int)]; e = np.minimum(ctx.T[:, 0], 1 - ctx.T[:, 0]); col = c * (0.75 + 0.35 * w)[:, None] * (0.75 + 0.5 * H.n3(ctx, .4, 3, 351))[:, None]; col = mix(col, c3(.46, .41, .28), ss(.10, .02, e) * .6)
    return dict(color=np.clip(col, 0, 1), rough=np.full(ctx.n, .95), metal=np.zeros(ctx.n), height=.05 * w)
SH['burlap'] = burlap


def barkpole(ctx):
    """a pole cut from the forest: grey-brown wood, bark left on in ragged patches, lichen, paler where it was barked"""
    o = H.wood(ctx, fresh=c3(.42, .335, .235), grey=c3(.385, .355, .30), age=.65, mud=9.0); L = ctx.L; bk = H.ridged(L[:, 0] * .10, L[:, 1] * 1.3, L[:, 2] * 1.3, 3, seed=465); n = fbm(L[:, 0] * .06, L[:, 1] * .30, L[:, 2] * .30, 4, seed=466) * .5 + .5; k = ss(.47, .53, n); b = mix(c3(.215, .175, .135), c3(.345, .305, .25), bk) * (.7 + .3 * ctx.ao)[:, None]; b = mix(b, c3(.40, .41, .34), ss(.62, .72, H.n3(ctx, .5, 4, 467)) * .5)
    o['color'] = mix(o['color'], b, k * .92); o['height'] = o['height'] * (1 - k) + (.14 + .16 * bk) * k; o['rough'] = o['rough'] * (1 - k) + .93 * k; return o
SH['barkpole'] = barkpole


def camo_net(lod, raw=False):
    """a garnished twine net over a parking bay: six rough poles with crossed laths at their heads so the net does not tear, a taut ridge rope, the net
    sagging between and hanging over at the edges, guy ropes to driven pegs, burlap strips trailing loose"""
    m = geo.Mesh(); A = adder(m); L0 = lod == 0; W, D = 280.0, 210.0; rng = np.random.RandomState(109); poles = [(-W, -D, 139), (W, -D, 141), (-W, D, 140), (W, D, 138), (0, -D, 145.6), (0, D, 145.6)]
    ox, oy = np.linspace(-W, W, 6), np.linspace(-D, D, 5); OX, OY = np.meshgrid(ox, oy, indexing='ij'); OZ = 150 - 18 * ((OX / W) ** 2 + (OY / D) ** 2) + 6 * fbm(OX * .02, OY * .02, 0.0, 2, seed=109)
    old = lambda x, y: ndimage.map_coordinates(OZ, [np.clip((np.atleast_1d(x) / W + 1) * 2.5, 0, 5), np.clip((np.atleast_1d(y) / D + 1) * 2, 0, 4)], order=1).reshape(np.shape(x))      # the net of p_village.camo_net: people and things stand under it, so nothing hangs lower
    def z(x, y):
        x, y = np.asarray(x, float), np.asarray(y, float); q = 147.2 - 9.5 * (np.abs(x) / W) ** 1.15 + 1.5 * fbm(x * .011, y * .011, 0.0, 2, seed=109) - 2.4 * np.abs(np.sin(np.pi * x / W)) - 1.4 * (np.abs(y) / D) ** 2; q = np.minimum(np.maximum(q, old(x, y) + 3.0), 148.5)
        for a, b, h in poles: k = np.exp(-(np.hypot(x - a, y - b) / 42.0) ** 2); q = q + (h - q) * k
        return q
    nu, nv = [(16, 12), (12, 8), (6, 4), (4, 2)][lod]; X, Y = np.meshgrid(np.linspace(-1, 1, nu + 1), np.linspace(-1, 1, nv + 1), indexing='ij'); px = W * X * (1 - .045 * np.sin(np.pi * (Y + 1) / 2) * X ** 2); py = D * Y * (1 - .05 * np.abs(np.sin(np.pi * X)) * Y ** 2); Z = z(px, py); Z[1:-1, 1:-1] += 1.6 * ((np.arange(nu - 1)[:, None] + np.arange(nv - 1)[None]) % 2) * (lod < 2)
    P = np.stack([px, py, Z], -1); UV = np.stack([px / 128 + .2, py / 128], -1); A(tgrid(P, 'tf_net', UV, (0, 0, 1), 80))
    if True:                                                                # the part that hangs over the edge
        for e, o in ((P[:, 0], (0, -1)), (P[:, -1], (0, 1)), (P[0], (-1, 0)), (P[-1], (1, 0))):
            e = e if lod < 2 else e; L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(e, axis=0), axis=1))]); d = np.clip(np.minimum(8 + 5 * fbm(L * .02, o[0] * 3 + o[1], 0.0, 2, seed=11) + 9 * np.maximum(1 - L / 60, 1 - (L[-1] - L) / 60).clip(0), e[:, 2] - old(np.clip(e[:, 0], -W, W), np.clip(e[:, 1], -D, D)) - .3), 1.5, 18); b = e + np.outer(d * .35, [*o, 0]) - np.outer(d, [0, 0, 1.0]); u = rng.rand(); A(tgrid(np.stack([e, b], 1), 'tf_net', np.stack([np.stack([u + L / 128, 0 * L], 1), np.stack([u + L / 128, d * 1.1 / 128], 1)], 1), (*o, .3), 80))
    for i, (x, y, h) in enumerate(poles):
        k = [6, 5, 4, 3][lod]; j = rng.uniform(1.6, 3.2, 2) * rng.choice([-1, 1], 2) * .8; zp = 148.5 if i > 3 else h + 2.5; q = [(x, y, 0), (x + j[0] * .8, y + j[1] * .8, zp * .3), (x + j[0] * .9, y + j[1] * .9, zp * .66), (x, y, zp)]; A(pole(q if L0 else [q[0], q[3]], None, k, 'barkpole', i, rr=[2.9, 2.7, 2.42, 2.1] if L0 else [2.8, 2.1], caps=(False, lod < 2)), 'cn.pole%d' % (i % 2) if L0 else 'cn.polef', dens=.55 if L0 else .3)
        sx, sy = np.sign(x), np.sign(y)
        if lod < 2:
            for s in (40, 130): c = np.array([np.cos(np.radians(s)), np.sin(np.radians(s)), 0]) * 11; o = np.array([x - sx * 5, y - sy * 5, h - 7.4 - .8 * (s > 90)]); l = pole([o - c, o + c], 1.0, 4 if L0 else 3, 'wood', 4, caps=(L0, L0)); A(l, 'cn.lath', dens=.8)
        G = [(1.15 * x, 1.15 * y)] if i > 3 else [(1.15 * x, 1.15 * y)]; G = G if not L0 or i > 3 else G + [(x + sx * 40, y - sy * 24)]
        for gx, gy in G:
            if lod < 3: t = np.linspace(0, 1, 4 if L0 else 2)[:, None]; r = np.array([x, y, h - 1.5]) * (1 - t) + np.array([gx, gy, 1.5]) * t - np.array([0, 0, 3.0]) * np.sin(np.pi * t); A(pole(r, .42, 4 if L0 else 3, 'rope', caps=(False, False)), 'cn.guy' if L0 else 'cn.guyf', dens=.5)
            if L0: A(pole([(gx * .998, gy * .998, 5.2), (gx * 1.0, gy * 1.0, 0)], None, 5, 'wood', 3, rr=[.95, .8], caps=(True, False)), 'cn.peg')
        if L0: A(lashing((x, y, h - 2.2), (0, 0, 1), 2.45, 5, .8, 'rope', sides=6, name='cn.lash'))
    if lod < 2: A(pole([(0, -D, 143), (0, -D / 2, z(0, -D / 2) - .9), (0, 0, z(0, 0) - .9), (0, D / 2, z(0, D / 2) - .9), (0, D, 143)], .5, 4 if L0 else 3, 'rope', caps=(False, False)), 'cn.ridge', dens=.4)
    if L0:                                                                  # strips worked loose, hanging and stirring
        from scipy.interpolate import griddata; zm = lambda x, y: float(griddata((px.ravel(), py.ravel()), Z.ravel(), (x, y)))
        for i in range(24):
            x, y = rng.uniform(-W * .93, W * .93), rng.uniform(-D * .93, D * .93); a = rng.uniform(0, np.pi); w = rng.uniform(.9, 1.5); l = rng.uniform(8, 17); zh = zm(x, y) + .2; t = np.linspace(0, 1, 3); c = np.array([np.cos(a), np.sin(a), 0]); q = np.array([[np.array([x, y, zh]) + c * w * s * (1 - .5 * k) + np.array([-c[1], c[0], 0]) * 2.4 * np.sin(k * 3 + i) * k - [0, 0, l * k] for k in t] for s in (-1, 1)]); g = geo.surface(q, 'burlap', frame()); b = g.copy(); b.F = b.F[:, ::-1]; b.N = -b.N
            for h_ in (g, b): A(h_, 'cn.rag%d' % (i % 3), dye=i % 3)
    return m if raw else fitted(m, lod, 'camo_net', camo_net, (-322.5, -242, -.1), (322.5, 242, 148.5))


KIT.add('punji_stakes', punji_stakes, 3); KIT.add('camo_net', camo_net, 4)
# ---------------------------------------------------------------- cook fire
def char_wood(ctx):
    """firewood burning from its inner end: bark, then a brown scorched band, then black alligator char, then white ash at the tip. u runs in"""
    P = ctx.P; r = np.hypot(P[:, 0], P[:, 1]); n = H.n3(ctx, .5, 4, 361); q = (13.5 - r) / 9.0 + (n - .5) * .5; f1, f2, cid = cells(ctx.L[:, 0] * .75, ctx.L[:, 1] * 1.1, ctx.L[:, 2] * 1.1, seed=6); ck = ss(.03, .13, f2 - f1); bk = H.ridged(ctx.L[:, 0] * .12, ctx.L[:, 1] * 1.4, ctx.L[:, 2] * 1.4, 3, seed=362)
    bark = mix(c3(.30, .235, .165), c3(.155, .12, .085), bk) * (.8 + .4 * n)[:, None]; col = mix(bark, c3(.12, .07, .04), ss(.0, .25, q)); col = mix(col, c3(.035, .032, .03) * (.6 + .9 * ck)[:, None], ss(.2, .4, q)); ash = ss(.72, 1.05, q + .3 * (n - .5)); col = mix(col, c3(.50, .485, .46) * (.75 + .3 * ck)[:, None], ash * .85)
    return dict(color=np.clip(col * (.55 + .45 * ctx.ao)[:, None], 0, 1), rough=.86 + .1 * ash, metal=np.zeros(ctx.n), height=.12 * bk * (1 - ss(.1, .3, q)) + .16 * ck * ss(.2, .4, q))


def ash_r(a):
    """the ash bed's outline: blown and trodden, 14.9 at the most (at angle pi)"""
    b = np.asarray(a, float) - np.pi; return 14.9 - 4.6 * np.clip(.36 * np.sin(1.5 * b) ** 2 + .34 * np.sin(2.5 * b + .5 * np.sin(b)) ** 2 + .26 * np.sin(4 * b) ** 2 + .22 * np.sin(3 * b) * np.sin(b / 2) ** 2, 0, 1)


def ash_bed(ctx):
    """grey wood ash over fine soot, small broken charcoal, running out into trodden earth at its ragged edge"""
    x, y = ctx.P[:, 0], ctx.P[:, 1]; z0 = 0 * x; r = np.hypot(x, y) / ash_r(np.arctan2(y, x)); n = H.n3(ctx, .35, 5, 371); f = H.n3(ctx, 2.6, 3, 372); s_ = H.n3(ctx, .9, 4, 374); col = mix(c3(.43, .415, .385), c3(.25, .235, .21), ss(.32, .78, .6 * n + .4 * s_)) * (.86 + .28 * f)[:, None]; co = np.zeros(ctx.n)
    for k, (d, q, t) in enumerate(((.62, 2.6, .95), (1.5, 1.8, .96))): a = .6 + 1.3 * k; f1, f2, cid = cells((x * np.cos(a) + y * np.sin(a)) * d, (-x * np.sin(a) + y * np.cos(a)) * d * q, z0 + 3.7 * k, seed=8 + k); co = np.maximum(co, ss(.10, .16, f2 - f1) * (hash01(cid, 4) > t - .05 * ss(.75, .35, r)))      # broken bits with straight sides
    col = mix(col, c3(.085, .075, .065), .70 * ss(.56, .86, .60 * H.n3(ctx, .30, 4, 375) + .40 * s_ + .20 * ss(.35, .9, r))); e = ss(.62, .98, r + .55 * (n - .5) + .25 * (s_ - .5)); col = mix(col, c3(.265, .220, .165) * (.80 + .40 * f)[:, None], e); co = co * (1 - .7 * e); col = mix(col, c3(.045, .041, .038) * (.8 + .6 * f)[:, None], co * .92)
    return dict(color=np.clip(col * (.5 + .5 * ctx.ao)[:, None], 0, 1), rough=np.full(ctx.n, .97), metal=np.zeros(ctx.n), height=.22 * co + .12 * n + .05 * f)


def soot(ctx):
    """a cooking pot: cast aluminium or iron under years of soot, matt black at the bottom, dull metal where hands and ladle rub, boil-over runs"""
    z = ctx.T[:, 1]; n = H.n3(ctx, .6, 4, 381); run = H.n3(ctx, 1.2, 3, 382, sz=.05); b = np.clip(1.25 - 1.3 * z + .5 * (n - .5), 0, 1); col = mix(c3(.27, .26, .24), c3(.035, .032, .03), b); w = ss(.35, .8, ctx.edge) * ss(.35, .6, n); col = mix(col, c3(.50, .49, .46), w * .7); col = mix(col, c3(.42, .36, .26), ss(.62, .8, run) * ss(.5, 1, z) * .4)
    return dict(color=np.clip(col * (.6 + .4 * ctx.ao)[:, None], 0, 1), rough=np.clip(.5 + .42 * b - .15 * w, .25, 1), metal=np.clip(.8 * (1 - b) * w, 0, 1), height=K.hf_of(ctx) + .03 * n)


def stew(ctx):
    """rice gruel with greens; swill 1: the pigs' slops, dark and wet, their scraps drifted together along the sides"""
    n = H.n3(ctx, .5, 4, 391); m = H.n3(ctx, 1.6, 2, 392); f1, f2, cid = cells(ctx.P[:, 0] * .75, ctx.P[:, 1] * .75, 0 * n, seed=3); g = ss(.36, .22, f1 + .6 * (m - .5)) * (hash01(cid, 2) > .5); sw = K.cparam(ctx, 'swill'); W = np.array([[c['w'], c['h']] for c in ctx.chart_info])[ctx.chart]; e = (np.minimum(ctx.T, 1 - ctx.T) * W).min(1); dr = ss(.50, .66, H.n3(ctx, .22, 3, 393) + .22 * ss(3.2, .4, e)); g = g * (1 - sw) + sw * dr * ss(.44, .60, .6 * m + .4 * H.n3(ctx, 3.0, 2, 394))
    col = mix(mix(c3(.50, .43, .29), c3(.38, .29, .17), n), mix(c3(.185, .150, .098), c3(.115, .092, .060), n), sw); col = mix(col, mix(c3(.20, .25, .10), mix(c3(.315, .285, .18), c3(.20, .215, .10), hash01(cid, 5)), sw), g * .75); return dict(color=col * (.6 + .4 * ctx.ao)[:, None], rough=.22 + .3 * g, metal=np.zeros(ctx.n), height=.12 * g + .03 * n)


def hearthstone(ctx):
    """a field stone that has ringed many fires: grey-buff sandstone, coarse grain, pits and bedding, cracked by heat, smoked brown to black on the side to the flames"""
    P = ctx.P; q0 = K.cparam(ctx, 'seed'); o = H.sandstone(ctx, base=c3(.385, .365, .32), pink=c3(.41, .345, .285), grey=c3(.315, .315, .295), moss=.10, bed=.03); g = H.n3(ctx, 2.2, 4, 396); g2 = H.n3(ctx, 5.0, 2, 397); bd = fbm(P[:, 0] * .10 + P[:, 2] * .3, P[:, 1] * .10, P[:, 2] * 1.5 + P[:, 0] * .25, 3, seed=398); ck = ss(.90, .97, H.ridged(P[:, 0] * .16, P[:, 1] * .16, P[:, 2] * .16 + q0, 3, seed=399)); pt = ss(.62, .74, H.n3(ctx, 1.5, 3, 394))
    c = o['color'] * (.55 + .50 * g + .42 * g2 + .16 * bd)[:, None]; c = c * (1 - .45 * pt - .55 * ck).clip(.2)[:, None]; r = np.hypot(P[:, 0], P[:, 1]) + 1e-3; q = -(ctx.N[:, 0] * P[:, 0] + ctx.N[:, 1] * P[:, 1]) / r; k = ss(.15, .95, q + .9 * (H.n3(ctx, .45, 5, 395) - .5) + .25 * np.clip(-ctx.N[:, 2], 0, 1)); c = mix(c, c3(.105, .088, .072), k * .60); o['color'] = np.clip(c, 0, 1); o['height'] = o['height'] + .10 * g + .05 * g2 + .10 * bd - .22 * pt - .20 * ck; o['rough'] = np.full(ctx.n, .92); return o


SH.update(char=char_wood, ashbed=ash_bed, soot=soot, stew=stew, iron=lambda c: H.steel(c, .55), stone=hearthstone)


def cobble(seed, lod=0):
    """a broken field stone about 1 across: long, flat-topped, its sides knocked into uneven faces. Far LOD: five-sided, flat on top"""
    r = np.random.RandomState(seed); k, t = [(10, [-1, -.55, .12, .62, .93, 1]), (7, [-1, -.2, .6, 1]), (5, [-1, .15, .80, .86])][lod]; a = np.linspace(0, PI2, k + 1); t = np.array(t); w = np.array({0: [.55, .92, 1, .84, .48, 0], 1: [.6, 1, .82, 0], 2: [.72, 1, .66, 0]}[lod]); D = np.stack([np.cos(a)[:, None] * w[None], np.sin(a)[:, None] * w[None], np.broadcast_to(t, (k + 1, len(t)))], -1); q = 1 + .30 * fbm(D[..., 0] * .9 + seed * 3.1, D[..., 1] * .9, D[..., 2] * .6, 3, seed=seed); P = D * np.stack([q, q, 1 + .5 * (q - 1)], -1)
    for _ in range(6 if lod < 2 else 2): n = r.normal(size=3); n[2] *= .35; n /= np.linalg.norm(n); h = r.uniform(.60, .82); e = P @ n - h; P = P - np.clip(e, 0, None)[..., None] * n * .92                  # broken faces
    P[:, -1] = P[:-1, -1].mean(0); P[-1] = P[0]; P[..., 2] += .10 * P[..., 0] * r.uniform(-1, 1); g = out(geo.surface(P, 'stone', frame(seed=seed, tone=r.rand())), lambda x: x * [1, 1, .6]); return g.recompute_normals([48, 55, 60][lod])
def cook_fire(lod, raw=False):
    """a camp hearth: river stones in a horseshoe, open to the wind; five sticks fed in from the edge burning to ash at the middle; a soot-black pot with
    a rolled lip hung on a chain from three poles tied at the head"""
    m = geo.Mesh(); A = adder(m); L0 = lod == 0; r = np.random.RandomState(12); st = [(-7.2, 17.8, 8.4, 8.4, 5.8), (1.6, 22.6, 11.8, 10.4, 7), (9.2, 20.4, 8, 10.4, 6.6), (15.2, 16, 9.4, 9.0, 6.4), (21.6, 4.2, 10, 11.4, 6), (12.6, -19.8, 10.6, 9.6, 6), (-4.2, -20.6, 7.4, 9.6, 6.4), (4.4, -20.2, 8.4, 8, 5.2)]
    for i, (x, y, a, b, c) in enumerate(st):
        A(cobble(3 + i % 5, lod).transform(np.diag([a / 1.8, b / 1.8, c / 1.9])).transform(rot('z', r.uniform(-25, 25)), (x, y, c * .40)), 'cf.st%d' % (i % 5), dens=2.2, seed=i % 5)
    g = geo.lathe([(14.9, -.12), (11, .7), (5, 1.7), (0, 1.9)] if L0 else [(14.9, -.12), (0, 1.8)], [18, 10, 6][lod], 'ashbed'); a = np.arctan2(g.V[:, 1], g.V[:, 0]); g.V[:, :2] *= (1 + (ash_r(a) / 14.9 - 1) * np.clip(np.hypot(g.V[:, 0], g.V[:, 1]) / 14.9, 0, 1))[:, None]; g.recompute_normals(80); g.T = .5 + g.V[:, :2] / 30; g.charts[0].update(w=30.0, h=30.0); A(g, 'cf.ash', dens=1.1)
    for i, (a, l, t) in enumerate(((12, 17, 2.4), (78, 15, 1.9), (140, 15.5, 2.5), (208, 14.5, 2.1), (285, 16, 2.7))):
        if lod == 2 and i % 2: continue
        c, q = np.cos(np.radians(a)), np.sin(np.radians(a)); p = [(c * l, q * l, t * .8), (c * l * .5 - q * .7, q * l * .5 + c * .7, 3.4), (c * 2.0, q * 2.0, 4.4 + .5 * (i % 2))]; A(pole(p if L0 else [p[0], p[2]], None, [7, 5, 3][lod], 'char', i, rr=[t, t * .92, t * .5] if L0 else [t, t * .5], caps=(True, L0)), 'cf.log%d' % (i % 5) if lod < 2 else 'cf.log0', dens=1.3)
    top = np.array([0, 0, 52.2])
    for i, a in enumerate((0, 120, 240)): e = np.array([25.6 * np.cos(np.radians(a)), 25.6 * np.sin(np.radians(a)), 0]); d = top - e; o = np.array([-np.sin(np.radians(a)), np.cos(np.radians(a)), 0]) * 1.0; A(pole([e + o * .4, e + d * .5 + o * 1.3, e + d * 1.045 + o * .8] if L0 else [e, e + d * 1.04], None, [6, 4, 3][lod], 'wood', 3 + i, rr=[1.35, 1.2, .95] if L0 else [1.3, 1], caps=(False, lod < 2)), 'cf.leg%d' % (i % 2) if lod < 2 else 'cf.leg0', dens=.9)
    if lod < 2: A(lashing((0, 0, 51.2), (0, 0, 1), 2.6, 4, .8, 'coir', sides=8 if L0 else 5, name='cf.lash'))
    z = 12.0; k = [24, 10, 7][lod]; pr = [(0, 0), (6.5, .3), (9.4, 2.2), (10.8, 6.0), (10.9, 9.6), (9.9, 13.2), (9.6, 14.2), (10.7, 15.4), (10.3, 16), (9.5, 15.6)] if L0 else [(0, 0), (8, .6), (10.9, 8), (9.7, 14), (10.6, 16)]
    A(halves([(a, b + z) for a, b in (pr if lod < 2 else [(0, 0), (7.5, 1.2), (10.9, 7), (10.4, 16)])], k, 'soot', 'cf.pot', k=2 if lod < 2 else 1, dens=1.2)); A(halves([(9.6, z + 15.6), (9.1, z + 13), (10, z + 9)] if L0 else [(10.5, z + 16), (9.1, z + 13.8), (9.3, z + 10)] if lod == 1 else [(10.3, z + 16), (9.2, z + 9)], k, 'soot', 'cf.potin', k=2 if lod < 2 else 1))
    A(geo.disk((0, 0, z + 11.6), [(9.8 * np.cos(a), 9.8 * np.sin(a), z + 11.6) for a in np.linspace(0, PI2, k if lod < 2 else 6, endpoint=False)], (0, 0, 1), 'stew', frame()), 'cf.stew', dens=1.0); t = np.linspace(0, np.pi, [12, 6, 4][lod])
    A(pole(np.stack([10.6 * np.cos(t), 0 * t, z + 14.2 + 6.6 * np.sin(t)], 1), .42, [5, 3, 3][lod], 'iron', caps=(False, False)), 'cf.bail', dens=1.2)
    if L0:
        for s in (-1, 1): A(ring_tube(1.1, 0, .35, 6, 3, 'iron', 'cf.lug').transform(rot('x', 90), (s * 10.7, 0, z + 14)))
        A(pole([(-3.4, -4.2, z + 11), (-5.4, -6.6, z + 16), (-8.2, -9.4, z + 21.6)], None, 5, 'wood', 9, rr=[.5, .55, .7]), 'cf.ladle', dens=1.2); d = geo.lathe([(0, -1.7), (1.7, -1.1), (2.35, .3), (2.0, .3), (0, -.9)], 8, 'shell'); A(d.transform(euler(20, -25, 0), (-3.0, -3.7, z + 11.9)), 'cf.bowl', dens=1.3); zc = np.linspace(z + 20.2, 49.6, 8); hl = zc[1] - zc[0]
        for i, q in enumerate(zc[:-1]): t = np.linspace(0, PI2, 7)[:-1]; P = np.stack([1.0 * np.cos(t), 0 * t, q + hl / 2 + (hl / 2 + .42) * np.sin(t)], 1); g = pole(np.vstack([P, P[:1] + [0, .001, 0]]), .26, 3, 'iron', caps=(False, False)); A(g.transform(rot('z', 90 * (i % 2) + 20)), 'cf.link', dens=1.2)
    else: A(pole([(0, 0, z + 20), (0, 0, 50)], .55 if lod == 1 else .4, 3, 'iron', caps=(False, False)), 'cf.chain')
    return m if raw else fitted(m, lod, 'cook_fire', cook_fire, (-14.9, -25.6, -.8), (26.8, 27.9, 54.4))


# ---------------------------------------------------------------- drying rack
def cotton(ctx):
    """homespun hung to dry: chart parameter dye 0 faded black, 1 red-and-white checked scarf, 2 indigo; slubs, wear and pale fold lines, damp hem. placket 1 = a buttoned front at
    chart u pu, down to chart v pv"""
    u, v = ctx.S[:, 0], ctx.S[:, 1]; k = K.cparam(ctx, 'dye').astype(int); n = H.n3(ctx, .2, 4, 401); fo = fbm(ctx.P[:, 0] * .42, ctx.P[:, 2] * .045, 3.0 * np.sign(ctx.N[:, 1]), 3, seed=403); f = H.n3(ctx, .9, 3, 402); sl = fbm(u * 3.2, v * .5, ctx.chart * 1.3, 2, seed=404) + fbm(u * .5, v * 3.2, ctx.chart * 2.3, 2, seed=405); a, b = (u * .62) % 1.0 < .5, (v * .62) % 1.0 < .5; ck = np.where(a & b, 1.0, np.where(a | b, .5, .0)); bd = (np.minimum(ctx.T[:, 1], 1 - ctx.T[:, 1]) < .06)
    col = np.where((k == 0)[:, None], mix(c3(.098, .101, .106), c3(.192, .195, .200), n), np.where((k == 1)[:, None], mix(c3(.45, .415, .35), c3(.27, .115, .10), np.where(bd, .85, ck)), mix(c3(.15, .175, .215), c3(.27, .29, .31), n))); pu = (ctx.T[:, 0] - K.cparam(ctx, 'pu', .25)) * ctx_w(ctx); on = (K.cparam(ctx, 'placket') > 0) & (ctx.T[:, 1] < K.cparam(ctx, 'pv', 1.0)) & (np.abs(pu) < 3); ed = on & (np.abs(np.abs(pu) - .85) < .10); col = np.where(ed[:, None], col * .45, col); bt = on & (np.hypot(pu, (v % 4.4) - 2.2) < .30); col = np.where(bt[:, None], c3(.36, .335, .29), col)
    col = col * (.93 + .10 * sl)[:, None] * (.88 + .24 * f)[:, None] * (.80 + .40 * ss(-.5, .5, fo))[:, None]; col = mix(col, H.DUST * .6, ss(.62, .85, n) * .14); return dict(color=np.clip(col * (.5 + .5 * ctx.ao)[:, None], 0, 1), rough=np.full(ctx.n, .93), metal=np.zeros(ctx.n), height=.02 * sl + .03 * f + .45 * fo + .08 * bt - .06 * ed)


def dryfish(ctx):
    """a gutted fish dried in the sun: brown back, dull silver-gold flank with a net of scales, dark gill line. u along it from the head"""
    u, v = ctx.T[:, 1], np.abs((ctx.T[:, 0] % .5) * 4 - 1); n = H.n3(ctx, .8, 3, 411); x = ctx.S[:, 1] * 2.2; y = ctx.S[:, 0] * 2.6; sc = np.abs(np.sin(np.pi * (x + .5 * np.floor(y)))) * np.abs(np.sin(np.pi * y)); col = mix(c3(.43, .355, .25), c3(.20, .145, .095), ss(.35, .9, v + .3 * (n - .5))); col = col * (.88 + .16 * sc)[:, None] * (.85 + .3 * n)[:, None]; col = mix(col, c3(.10, .06, .04), np.exp(-((u - .22) / .018) ** 2) * .8); col = mix(col, c3(.05, .04, .035), (np.hypot((u - .10) * 11, (v - .35) * 2.2) < .32) * .95)
    return dict(color=np.clip(col, 0, 1), rough=.50 - .1 * sc, metal=np.zeros(ctx.n), height=.02 * sc)


SH.update(cotton=cotton, fish=dryfish)


def drape(x0, x1, zb, front, back, L0, seed, folds, name, dye, yb=-2.0, r=1.95, nu=8):
    """cloth thrown over the bar at height zb: front and back lengths; folds that start flat on the bar and open downward, the sides drawn in by them, the hem uneven, both faces"""
    th = np.linspace(0, np.pi, 4 if L0 else 3); u = np.linspace(0, 1, nu + 1); rng = np.random.RandomState(seed); ph = rng.uniform(0, 6.28); rows = [('f', q) for q in (1.0, .66, .33)] + [('t', a) for a in th] + [('b', q) for q in ((.4, 1.0) if L0 else (1.0,))]; P = np.zeros((nu + 1, len(rows), 3)); xc, w = (x0 + x1) / 2, x1 - x0
    for j, (k, q) in enumerate(rows):
        s = 1 if k == 'f' else -1; g = 0 if k == 't' else q; fo = np.sin(u * PI2 * folds + ph + .5 * g) * 2.7 * g ** .8 + .9 * np.sin(u * PI2 * folds * 1.9 + ph * 2) * g
        if k == 't': y, z = r * np.cos(q), r * np.sin(q)
        else: y = s * r + (fo + 1.0 * g) * (1 if s > 0 else .75) * s; z = -(front if s > 0 else back) * q + (1.5 * np.sin(u * 4 + ph) + 1.1 * (u - .5) * np.cos(ph)) * q
        x = xc + (u - .5) * w * (1 - .17 * g * (1 + .4 * np.sin(ph + s))) + .55 * np.sin(q * 5 + ph + 3 * u) * g + .9 * np.cos(ph) * g; P[:, j] = np.stack([x, np.clip(yb + y, -8, 5.2) + 0 * u, zb + z + 0 * u], -1)
    g = out(geo.surface(P, 'cotton', frame()), lambda x: x - [0, yb, zb - 12]); g.recompute_normals(100); b = g.copy(); b.F = b.F[:, ::-1]; b.V = b.V - b.N * .16; b.N = -b.N; m = named(g, name, dye=dye, dens=.95); m.add(named(b, name, dye=dye, dens=.95)); return m


def shirt(xc, zb, L0, lined=True, yb=-2.0):
    """a peasant's black blouse with the bar pushed through its sleeves. One cloth from cuff to cuff: a yoke laid over the bar, the sleeves sagging under it, the body hanging from the
    same edge; an open round neck with a narrow collar, folds running from the shoulders to the sides"""
    m = geo.Mesh(); X = np.array([-19, -14, -9.4, -5.8, -3.3, 0, 3.3, 5.8, 9.4, 14, 19.0]) if L0 else np.array([-19, -9.4, -3.3, 0, 3.3, 9.4, 19.0]); ax = np.abs(X); body = ax < 9.5; nb = body.sum()
    low = np.interp(ax, [0, 9.4, 14, 19], [-9.8, -9.6, -7.9, -6.3]) - .35 * (X > 0) * (ax > 10); dp = np.interp(ax, [0, 5.8, 9.4, 14, 19], [2.5, 2.7, 1.5, 1.7, 1.6]); fl = lambda x, z, s: .75 * np.sin(1.15 * np.abs(x) + .42 * z + (0 if s > 0 else 1.7)) * np.clip(-z / 6, 0, 1)      # the folds run slantwise off the shoulders
    nk = np.clip(1 - (X / 3.3) ** 2, 0, 1) ** .5; R = []                       # at the neck's corners the cloth still covers the bar
    for s, q in ((1, 1.0), (1, .52), (1, .08), (0, 0), (-1, .08), (-1, .52), (-1, 1.0)) if L0 else ((1, 1.0), (1, .15), (0, 0), (-1, .15), (-1, 1.0)):
        if s == 0: y, z = 0 * X, 2.15 - .20 * L0 * (ax < 3.4)
        else: z = 1.75 + (low - 1.75) * q; y = s * (1.95 + (dp - 1.95) * min(1, q * 2)) * np.where(~body & (q == 1), .35, 1) * np.where((ax > 9.3) & body & (q == 1), .45, 1) + s * fl(X, z, s) * (1 if q < 1 or L0 else .6) * np.where(ax > 9, .5, 1); z = z - (nk * (4.3 if s > 0 else 1.0) if q < .3 else 0)
        R.append(np.stack([xc + X + .3 * np.sin(z), yb + y, zb + z], -1))
    P = np.stack(R, 1); g = out(geo.surface(P, 'cotton', frame()), lambda x: x - np.stack([x[:, 0], 0 * x[:, 0] + yb, 0 * x[:, 0] + zb - 3], 1)); mid = P.shape[1] // 2; nr = P.shape[1]; vi, vj = g.F // nr, g.F % nr; top = ((vj >= mid - 1) & (vj <= mid + 1)).all(1) & (np.abs(X[vi]) < 3.4).all(1); g.F, g.FC, g.FP = g.F[~top], g.FC[~top], g.FP[~top]; g.recompute_normals(100); m.add(named(g, 'dr.yoke', dye=0, placket=1, pu=.5, pv=.40))
    ne = np.nonzero(ax < 3.4)[0]; c = np.vstack([P[ne, mid - 1], P[ne[-1:], mid], P[ne, mid + 1][::-1], P[ne[:1], mid]]); up = np.array([1.25] * len(ne) + [.35] + [1.25] * len(ne) + [.35, 1.25]); up[[0, len(ne) - 1, len(ne) + 1, 2 * len(ne)]] = .85; c = np.vstack([c, c[:1]]); o = (c - c[:-1].mean(0)) * [1, 1, 0]; o /= np.linalg.norm(o, axis=1, keepdims=True) + 1e-6
    for s in (1, -1): h = geo.surface(np.stack([c - o * .02 * s, c - o * (.45 + .08 * (s < 0)) + up[:, None] * [0, 0, 1]], 1), 'cotton', frame()); out(h, lambda x: (x - c[:-1].mean(0)) * [s, s, 0]); m.add(named(h.recompute_normals(100), 'dr.neck', dye=0)) if L0 or s > 0 else None
    ring = np.vstack([P[body, 0], P[body, -1][::-1]]); ring = np.vstack([ring, ring[:1]]); n = len(ring); t = np.linspace(0, 1, n); lx = ring[:, 0] - xc; sy = np.sign(np.where(np.arange(n) % (n - 1) < nb, 1, -1)); Q = [ring]
    for q in (.33, .68, 1.0) if L0 else (.5, 1.0,): z = low[body].mean() + (-24.8 - low[body].mean()) * q; k = 1 + .15 * q; am = (.75 + 1.0 * q); yy = sy * (1.9 + .9 * q) * np.sqrt(np.clip(1 - (lx / 9.9) ** 2, .06, 1)) + am * np.sin(lx * .80 + sy * 1.1 + .25 * z) * np.clip(1.25 - np.abs(lx) / 9.4, .2, 1); Q.append(np.stack([xc + lx * k + .5 * np.sin(z * .3), yb + yy, zb + z + .55 * np.sin(lx * .5 + sy) * q], -1))
    Q = np.stack(Q, 1); Q[-1] = Q[0]; g = out(geo.surface(Q, 'cotton', frame()), lambda x: (x - [xc, yb, 0]) * [.3, 1, 0]); g.recompute_normals(100); m.add(named(g, 'dr.body', dye=0, placket=1, pu=.5 * (nb - 1) / (n - 1) if not L0 else float(g.T.reshape(n, -1, 2)[nb // 2, 0, 0])))
    _, w = np.unique(np.round(m.V, 3), axis=0, return_inverse=True); w = w.ravel(); N = np.stack([np.bincount(w, m.N[:, i]) for i in range(3)], 1)[w]; yk = np.isin(np.arange(len(m.V)), m.F[np.array(['neck' not in m.charts[c]['name'] for c in m.FC])]); m.N[yk] = (N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-9))[yk]                      # yoke and body are one cloth: no crease where they meet
    if lined:
        for S, nm in [(Q[:, -2:], 'dr.in'), (P[:2], 'dr.cuff'), (P[-2:], 'dr.cuff')] + ([(P[3:8, 4:], 'dr.lining')] if L0 else []): S = np.array(S); h = geo.surface(S, 'cotton', frame()); cc = S.mean((0, 1)); out(h, (lambda x: -(x - cc) * [.3, 1, 0]) if nm == 'dr.in' else (lambda x: 0 * x + [0, 1, 0]) if nm == 'dr.lining' else (lambda x: -(x - [0, yb, zb - 3]) * [0, 1, 1])); h.recompute_normals(100); h.V = h.V + h.N * .15; m.add(named(h, nm, dye=0, dens=.7))
    return m


def drying_rack(lod, raw=False):
    """two bamboo posts with a raking strut each, a culm across in their forks, tied; a black blouse with the pole through its sleeves, a checked scarf, a
    pair of trousers over it and a row of split fish on rattan loops"""
    m = geo.Mesh(); A = adder(m); L0 = lod == 0; k = [6, 5, 4, 3][lod]
    for i, x in enumerate((-50, 50)): A(cane((x, -2, 0), (x, -2, 70.5), 1.95, 31 + i, k, nodes=L0 * (1 + i), caps=(False, True))); A(cane((x + (2.6 if x < 0 else -2.6), -22.0, 0), (x + (1.6 if x < 0 else -1.6), 4.0, 69.5), 1.3, 35 + i, k - (lod < 2), nodes=2 * L0, caps=(False, True)))
    A(cane((-56, -2, 67.4), (56, -2, 68.0), 1.5, 47, k, nodes=L0, caps=(True, True)))
    if lod < 2:
        for x in (-50, 50):                                                # crosswise round post and bar
            for s in (-1, 1) if L0 else (1,): A(bind((x, -2, 67.5 + (x + 56) * .0054), (s, 0, 1.05), [((x, -2, 0), (0, 0, 1), 1.75), ((x, -2, 67.4 + (x + 56) * .0054), (1, 0, .0054), 1.5)], 1.9 if L0 else 2.6, 8 if L0 else 5, off=.08 if s > 0 and L0 else .22, bulge=.36, rows=3 if s > 0 and L0 else 2, name='dr.lash', mat='coir', turns=3))
    if lod < 3: A(shirt(-25, 67.7, L0, lod < 2))
    else:
        for s in (-1, 1): q = np.array([[(x, -2 + s * .05, z) for z in (43, 68)] for x in (-35, -15)]); A(out(geo.surface(q, 'cotton', frame()), (0, s, 0)), 'dr.farshirt', dye=0, dens=.2)
    A(drape(-2.5, 7.5, 67.7, 25, 12, lod < 2, 5, 1.2, 'dr.scarf', 1, nu=[6, 4, 2, 1][lod])); A(drape(11.5, 23.0, 67.8, 19.5, 24, lod < 2, 9, 1.0, 'dr.trou', 2, nu=[6, 4, 2, 1][lod]))
    for i, x in enumerate(np.linspace(27.5, 46, 6)):
        l = [13, 11.5, 14, 12.5, 13.5, 11][i % 6]; a = (-1) ** i * 24 + 10 * i; pr = [(.15, 0), (1.5, .12), (2.0, .36), (1.2, .70), (.45, .88), (1.5, 1.0)] if L0 else [(.2, 0), (2.0, .36), (.5, .88), (1.4, 1)]; n = [5, 4, 3, 3][lod]; pr = (pr if lod < 2 else [(.2, 0), (2.1, .38), (.6, .9)] if lod == 2 else [(.2, 0), (2.2, .4), (.8, 1)]) + ([(.22, 1 + 4.6 / l)] if 0 < lod < 3 else []); t = np.linspace(0, PI2, n + 1); P = np.stack([np.stack([r * np.cos(t), r * (.42 if j < len(pr) - 1 else .06) * np.sin(t), np.full(n + 1, z * l)], -1) for j, (r, z) in enumerate(pr)], 1); g = out(geo.surface(P, 'fish', frame()), lambda q: q * [1, 1, 0]).recompute_normals(80)
        A(g.transform(rot('z', a), (x, -2, 63.6 - l)), 'dr.fish', dens=1.5)
        if L0: A(pole([(x, -2, 62.4), (x, -.2, 66), (x, -2, 69.5)], .22, 3, 'ratlt', caps=(False, False)), 'dr.loop')
    return m if raw else fitted(m, lod, 'drying_rack', drying_rack, (-56, -23.3, -.5), (56, 5.3, 70.5))


# ---------------------------------------------------------------- sign board
def _sign_words(w=2048, h=748):
    """the two lines of the old model's board (p_village.propaganda_board) as a sign painter of the time wrote them, with their tone marks: every letter set by eye,
    the strokes a little uneven. Room is left over and under each line for the marks"""
    r = np.random.RandomState(6); im = Image.new('L', (w, h), 0); fs = 250; f = MG.font(['arialbd.ttf', 'DejaVuSans-Bold.ttf'], fs); up = max(-f.getbbox(c, anchor='ls')[1] for c in 'ẾẮỸÁ'); H_ = h // 2
    for i, t in enumerate(('QUYẾT TÂM ĐÁNH THẮNG', 'GIẶC MỸ XÂM LƯỢC')):
        x = 20; row = Image.new('L', (9000, H_ + 40), 0); base = min(up + 14, H_ - int(.27 * fs)) + 6
        for c in t:
            if c == ' ': x += int(.34 * fs); continue
            g = Image.new('L', (int(f.getlength(c)) + 40, H_ + 40), 0); ImageDraw.Draw(g).text((20, base + r.randint(-4, 5)), c, fill=255, font=f, anchor='ls'); g = g.rotate(r.uniform(-1.6, 1.6), resample=Image.BICUBIC, center=(g.size[0] / 2, base)); row.paste(255, (x, 0), g); x += int(f.getlength(c)) + 6 + r.randint(-4, 5)
        k = row.crop((0, 0, x + 20, H_ + 6)).resize((int(w * (.985 if i == 0 else .86)), H_ + 6), Image.LANCZOS); im.paste(k, ((w - k.size[0]) // 2, i * H_ - (6 if i else 0)), k)
    a = np.asarray(im, np.float32) / 255; y, x = np.mgrid[0:h, 0:w]; n = fbm(x * .02, y * .05, 0.0, 3, seed=7); a = np.clip((ndimage.gaussian_filter(a, 1.6) - .5 + .10 * n) * 9 + .5, 0, 1); o = np.zeros((h, w, 4), np.float32); o[..., :3] = 1; o[..., 3] = a; return o
H.STENCILS['farm_sign'] = _sign_words()


def signpaint(ctx):
    """boards painted red long ago and lettered in yellow by brush: chalked, flaking off in splinters that follow the grain down to grey wood, thin at the edges, rust from nails"""
    o = H.wood_old(ctx); L = ctx.L; m = H.n3(ctx, .16, 4, 421); g = fbm(L[:, 0] * .045, L[:, 1] * 1.6, L[:, 2] * 1.6, 4, seed=422); g2 = fbm(L[:, 0] * .16, L[:, 1] * 5.0, L[:, 2] * 5.0, 2, seed=425); st = H.n3(ctx, .5, 4, 424, sz=.05); w = .55 * (m - .5) + .62 * g + .20 * g2 + .34 * ctx.edge + .10 * (st - .5); p = ss(.27, .21, w); q = ss(.225, .185, w + .05 * g2)      # red under yellow: the letters went on last and come off first
    red = mix(c3(.36, .098, .07), c3(.445, .215, .165), ss(.3, .8, H.n3(ctx, .10, 4, 423) + .3 * g)) * (.90 + .14 * g2 + .12 * st)[:, None]; k = np.zeros(ctx.n, np.float32)
    for c in np.unique(ctx.chart):
        for name, (u0, v0, u1, v1) in ctx.chart_info[c].get('st', ()): s = ctx.chart == c; u, v = (ctx.T[s, 0] - u0) / (u1 - u0), (ctx.T[s, 1] - v0) / (v1 - v0); im = H.STENCILS[name][..., 3]; k[s] = ndimage.map_coordinates(im, [(1 - v) * im.shape[0] - .5, u * im.shape[1] - .5], order=1, cval=0)
    k = k * q; yel = mix(c3(.60, .47, .185), c3(.68, .58, .33), ss(.3, .8, m + .4 * g)) * (.92 + .10 * g2)[:, None]; c = mix(red, yel, k); c = mix(c, c * .62, ss(.55, .85, st) * .45) * (.65 + .35 * ctx.ao)[:, None]
    o['color'] = mix(o['color'], c, p); o['rough'] = o['rough'] * (1 - p) + (.66 + .06 * k) * p; o['height'] = o['height'] + .05 * p + .025 * k; nl = K.hf_of(ctx) < -.05; o['color'] = np.where(nl[:, None], c3(.10, .055, .035), o['color']); return o
SH['sign'] = signpaint
def _nails(u, v):
    """a pair of nail heads near each post, where the planks are fixed"""
    x, z = np.asarray(u) * 128 - 64, np.asarray(v) * 10; d = np.minimum.reduce([np.hypot(np.abs(x) - 59.5 + q, z - y) for q, y in ((-.8, 2.6), (.9, 7.2))] + [np.hypot(x + .7 - q * 1.6, z - y) for q, y in ((0, 2.6), (1, 7.4))]); return -.12 * (d < .38)
K.HF['signnails'] = _nails


def propaganda_board(lod):
    """five boards nailed to two bamboo posts and a middle batten, painted red, lettered in yellow; the lowest has split and slipped at one end"""
    m = geo.Mesh(); A = adder(m); L0 = lod == 0; rng = np.random.RandomState(106)
    for s in (-1, 1): A(cane((-1.1, s * 58.6, 0), (-1.1 + rng.uniform(-.3, .3), s * 58.6, 110), 2.0, 106 + s, [8, 5, 4, 3][lod], nodes=L0, caps=(False, lod < 3), r1=1.75))
    z = 56.0; hs = [10.4, 9.6, 10.2, 9.9, 9.9] if lod < 2 else [50.0]
    for i, h in enumerate(hs):
        g_ = .28 if lod < 2 else 0; y0, y1 = (-64 + rng.uniform(0, 1.6) * (i not in (1, 2)), 64 - rng.uniform(0, 1.6) * (i not in (1, 2))) if lod < 2 else (-64, 64); b = bevel_box(.9, y0, z + g_, 2.3, y1, z + h - g_, .28 if L0 else .02, 'sign', frame(R=rot('z', 90), o=(1.5, i * 7.3, z), seed=20 + i, tone=rng.uniform(.2, .8)), skip=() if lod < 2 else ('-x',)); fc = 1 if lod < 2 else 0
        named(b, 'pb.b%d' % i if lod < 2 else 'pb.far', dens=.8); lo, hi = z + g_, z + h - g_; V = lambda q: (q - lo) / (hi - lo); U = lambda q: (q - y0) / (y1 - y0); b.charts[fc].update(st=[('farm_sign', (U(-61), V(58.4), U(61), V(103.6)))], hf='signnails' if lod < 2 else None, dens=1.0 if lod < 2 else .3)
        board(b, 6 + i % 2, .19 + .37 * i, keep=(fc,))                                  # back and edges: bare boards, each its own piece of the tile
        if lod > 1:                                                             # the same five bare boards behind the one painted front
            for j, h_ in enumerate((10.4, 9.6, 10.2, 9.9, 9.9)): z_ = z + sum((10.4, 9.6, 10.2, 9.9, 9.9)[:j]); q0, sc = board_span(6 + j % 2, h_ - .56); u_ = .19 + .37 * j; A(tgrid([[(.9, y, z_ + v) for v in (0, h_)] for y in (-64, 64)], 'tf_board', [[(u_ + (y + 64) / BOARD_L, (q0 + v * h_ * sc / BOARD_H) / BOARD_ROWS) for v in (.02, .97)] for y in (-64, 64)], (-1, 0, 0)))
        if i == 0 and lod < 2: b.transform(rot('x', -1.1), (0, 0, 0)); b.transform(None, (.25, -1.0, 56 - b.V[:, 2].min() - .2))
        A(b); z += h
    if lod < 3: A(bevel_box(-1.0, -2.4, 57.5, .95, 2.0, 104.6, .3 if L0 else .02, 'wood', frame(R=rot('y', -90), seed=9), skip=('+x',)), 'pb.batten', dens=.8)
    if lod < 2:
        for s in (-1, 1):
            for q in (61.5, 100.5): A(lashing((-.35, s * 58.6, q), (0, 0, 1), 2.25, 3, .9, 'coir', sides=7 if L0 else 4, name='pb.lash'))
        if L0:
            for s in (-1, 1): A(pole([(-1.6, s * 57.0, 57.8), (-1.4, s * 30, 80), (-1.6, s * 2.5, 103)], .75, 5, 'wood', 5, caps=(True, True)), 'pb.brace', dens=.6)
    return m


# ---------------------------------------------------------------- market stall
def heap_of(cols, size, stretch, seed):
    """produce heaped in a basket: layers of rounded things of one kind; cols = its colours, size per unit, stretch 1 = round"""
    cols = np.array(cols, np.float32)
    def sh(ctx):
        P = ctx.P; h = np.zeros(ctx.n, np.float32); t = np.zeros(ctx.n, np.float32)
        for k in range(4):
            a = k * .83 + .3; c, s = np.cos(a), np.sin(a); f1, f2, cid = cells((P[:, 0] * c + P[:, 1] * s) * size, (-P[:, 0] * s + P[:, 1] * c) * size * stretch, 0 * h + k * 5.1, seed=seed + k); e = np.sqrt(np.clip(1 - (f1 / .60) ** 2, 0, 1)) * (.66 + .34 * hash01(cid, 3 + k)); q = e > h; h = np.where(q, e, h); t = np.where(q, hash01(cid, 9), t)
        i = np.clip((t * len(cols)).astype(int), 0, len(cols) - 1); col = cols[i] * (.80 + .35 * ((t * 7) % 1))[:, None] * (.12 + .95 * ss(.1, .8, h))[:, None]; return dict(color=np.clip(col * (.55 + .45 * ctx.ao)[:, None], 0, 1), rough=.78 - .16 * h, metal=np.zeros(ctx.n), height=.55 / size * h)
    return sh


def tuber(ctx, sh=None):
    """sweet potato: dusty purple-brown skin, root scars, dried soil in the hollows"""
    n = H.n3(ctx, .5, 4, 433); f = H.n3(ctx, 2.4, 3, 434); s = ss(.62, .72, H.n3(ctx, 1.1, 3, 435)); o = sh(ctx) if sh else dict(color=mix(c3(.305, .205, .190), c3(.385, .280, .235), n) * (.85 + .25 * f)[:, None] * (.6 + .4 * ctx.ao)[:, None], metal=np.zeros(ctx.n), height=.05 * f); o['color'] = np.clip(mix(o['color'], c3(.36, .285, .205) * (.8 + .4 * f)[:, None], .30 + .45 * ss(.4, .75, n)) * (1 - .3 * s)[:, None], 0, 1); o['rough'] = np.full(ctx.n, .88); o['height'] = o['height'] - .05 * s; return o


def limeskin(ctx):
    """a lime: matt green, a yellow side, fine pores"""
    n = H.n3(ctx, .45, 3, 436); f = H.n3(ctx, 4.5, 2, 437); v = ctx.T[:, 1]; col = mix(c3(.185, .235, .085), c3(.36, .345, .13), ss(.35, .75, n)) * (.88 + .22 * f)[:, None]; col = mix(col, c3(.24, .18, .09), np.clip(ss(.05, .01, v) + ss(.96, .995, v), 0, 1) * .8)
    return dict(color=np.clip(col * (.55 + .45 * ctx.ao)[:, None], 0, 1), rough=np.full(ctx.n, .62), metal=np.zeros(ctx.n), height=.03 * f)


def awning(ctx):
    """army canvas split and sewn into a stall roof: three breadths with flat seams, sun-bleached, water stains where it sags, patches of other cloth"""
    u, v = ctx.T[:, 0], ctx.T[:, 1]; S0 = ctx.S; ctx.S = S0 * 0; o = H.canvas(ctx, c3(.28, .27, .215), c3(.42, .395, .315), 0.1); ctx.S = S0; col = o['color']; h = o['height']
    for x0, y0, w, d, t in ((.14, .20, .11, .13, c3(.365, .33, .275)), (.62, .60, .10, .15, c3(.305, .315, .29)), (.70, .13, .15, .10, c3(.41, .375, .285)), (.33, .74, .08, .10, c3(.275, .275, .215))):
        q = np.minimum(np.minimum(u - x0, x0 + w - u) * 112, np.minimum(v - y0, y0 + d - v) * 92) + .35 * (H.n3(ctx, .8, 2, 431) - .5); m = q > 0; col = np.where(m[:, None], t * (col.mean(1) / .33)[:, None], col); st = (np.abs(q - .55) < .14) & (np.sin((u * 112 + v * 92) * 5) > -.2); col = np.where(st[:, None], c3(.55, .5, .4), col); h = h + .12 * np.clip(q, 0, .3) / .3
    s = np.abs((v * 3 + .5) % 1.0 - .5) * 92 / 3; h = h + .10 * ss(1.1, .8, s); col = col * (1 - .35 * np.exp(-((s - .95) / .14) ** 2))[:, None]; c = np.hypot((u - .55) * 1.1, v - .5); wv = H.n3(ctx, .035, 3, 432) - .5; br = ss(.38, .62, H.n3(ctx, .055, 3, 438)) * (1 - .85 * ss(-.02, .14, u - .55)); w_ = .012 + .02 * H.n3(ctx, .10, 2, 439); ring = np.exp(-((c - .25 + .34 * wv) / w_) ** 2) + .6 * np.exp(-((c - .15 + .28 * wv) / (1.4 * w_)) ** 2); col = mix(col, c3(.20, .165, .10), np.clip(ring, 0, 1) * br * .20 + .14 * ss(.34, .06, c + .30 * wv)); o.update(color=np.clip(col, 0, 1), height=h); return o


SH.update(chili=heap_of(((.50, .06, .035), (.40, .045, .03), (.52, .16, .04), (.25, .27, .07)), 1.05, 3.4, 40), lime=heap_of(((.225, .275, .095), (.33, .345, .13), (.18, .225, .08)), .33, 1.05, 50), yam=lambda c: tuber(c, heap_of(((.315, .21, .19), (.365, .26, .22), (.275, .185, .17)), .22, 2.4, 60)), awning=awning, limes=limeskin, yams=tuber, banana=lambda c: banana(c), sack=lambda c: H.canvas(c, c3(.42, .34, .22), c3(.55, .47, .33), 4.0), mat=lambda c: leafhat(c))


def banana(ctx):
    """green going yellow, a brown stalk and a black tip, bruises along the ridges. fing > 0: a whole hand on one far body, that many fingers round it"""
    v = ctx.T[:, 1]; n = H.n3(ctx, .35, 3, 441); f = H.n3(ctx, 2.2, 3, 442); fg = K.cparam(ctx, 'fing'); q = np.abs(np.sin(np.pi * fg * ctx.T[:, 0])); rg = np.where(fg > 0, q, .5 + .5 * np.cos(ctx.T[:, 0] * PI2 * 5)); far = np.where(fg > 0, .34 + .66 * ss(.06, .60, q), 1); col = mix(c3(.285, .315, .095), c3(.525, .425, .135), ss(.25, .75, n + .15 * K.cparam(ctx, 'ripe'))) * (.88 + .14 * rg)[:, None]; col = mix(col, c3(.15, .11, .06), np.clip(ss(.93, .985, v) + ss(.10, .03, v) + .7 * ss(.66, .78, f) * (.3 + .7 * rg), 0, 1)); col = mix(col, H.DUST * .8, .12 * f) * far[:, None]
    return dict(color=np.clip(col * (.6 + .4 * ctx.ao)[:, None], 0, 1), rough=.58 + .15 * f, metal=np.zeros(ctx.n), height=.03 * rg + .5 * (far - 1))
def leafhat(ctx):
    """conical hat: palm leaves sewn on sixteen thin hoops"""
    v = ctx.T[:, 1]; a = ctx.T[:, 0] * PI2; h = np.abs(np.sin(v * np.pi * 15)); r = .5 + .5 * np.cos(a * 46); col = c3(.62, .545, .38) * (.72 + .2 * h + .14 * r)[:, None] * (.8 + .35 * H.n3(ctx, .3, 4, 451))[:, None]; return dict(color=np.clip(col * (.6 + .4 * ctx.ao)[:, None], 0, 1), rough=np.full(ctx.n, .75), metal=np.zeros(ctx.n), height=.06 * h + .03 * r)


def market_stall(lod, raw=False):
    """a roadside stall: four bamboo posts, two head poles, a patched canvas laced to them and sagging with rain; a slat-topped bamboo table with a low
    rail; four baskets - paddy, chillies, limes, sweet potatoes - a hand of bananas on a cord, the seller's hat, a sack and a jar underneath"""
    m = geo.Mesh(); A = adder(m); L0 = lod == 0; rng = np.random.RandomState(105); k = [7, 5, 4, 3][lod]; zt = lambda x: 100 - 20 * (x + 56) / 112.0
    for i, (x, y) in enumerate(((-50, -40), (-50, 40), (50, -40), (50, 40))):
        z = zt(x); A(cane((x, y, 0), (x + rng.uniform(-.4, .4), y, z - (3.6 if lod < 3 else .8)), 2.45, 71 + i, k, nodes=2 * L0, caps=(False, L0)))
        if lod < 2: 
            s_ = np.sign(x); A(bind((x, y, z - 6.4), (0, 0, 1), [((x, y, 0), (0, 0, 1), 2.3)], 2.0, 6 if L0 else 5, off=.06, bulge=.5, name='ms.lash', mat='coir', turns=3)); g_ = [((x, y, 0), (0, 0, 1), 2.35), ((x - s_ * 2.9, y, z - 3.7), (0, 1, 0), 1.35)]
            if L0: A(bind((x - s_ * 1.4, y, z - 3.9), (0, np.sign(y), 2.0), g_, 1.5, 8, off=.2, rows=2, name='ms.bind', mat='coir', turns=2))
    for x in (-50, 50): A(cane((x + (2.9 if x < 0 else -2.9), -44.0, zt(x) - 3.6), (x + (2.9 if x < 0 else -2.9), 44.0, zt(x) - 3.8), 1.35, 81 + x, max(k - 2, 3), nodes=2 * L0, caps=(True, True))) if lod < 3 else None
    xs = np.array([[-56, -47.1, -40, -26, -9, 9, 26, 40, 47.1, 56], [-56, -47.1, -20, 20, 47.1, 56], [-56, -47.1, 0, 47.1, 56], [-56, 0, 56]][lod], float); nv = [8, 4, 2, 2][lod]; nu = len(xs) - 1; X, V = np.meshgrid(xs, np.linspace(0, 1, nv + 1), indexing='ij'); U = (X + 56) / 112; Y = -46 + 92 * V; sg = np.sin(np.pi * U) * np.sin(np.pi * V)
    Z = zt(X) - 6.5 * sg ** .8 + (1.1 * np.sin(V * 21 + U * 3) * np.abs(U - .5) * 2 * np.sin(np.pi * V) + .9 * fbm(X * .05, Y * .05, 0., 2, seed=105)) * (lod < 2) - 2.4 * np.abs(2 * V - 1) ** 6 * np.sin(np.pi * U) - 1.6 * np.abs(2 * U - 1) ** 6 * np.sin(np.pi * V); on = np.abs(np.abs(X) - 47.1) < .1; Z = np.where(on, zt(X) - 1.95 + .35 * np.abs(np.sin(V * 23)) * (lod < 2), Z)      # over the head poles the cloth lies on them, between them it sags
    for s, d in ((1, 0), (-1, -.35 if lod < 2 else -.07)): g = out(geo.surface(np.stack([X, Y, Z + d], -1), 'awning', frame()), (0, 0, s)); g.recompute_normals(85); A(g, 'ms.awn', dens=.6)
    P = np.stack([X, Y, Z], -1); e = np.vstack([P[:, 0], P[-1, 1:], P[::-1, -1][1:], P[0, ::-1][1:]])
    if lod < 2: h = geo.surface(np.stack([e + [0, 0, .05], e * [.994, .994, 1] - np.outer(1.5 + 1.1 * fbm(np.arange(len(e)) * .7, 0., 0., 2, seed=3) if L0 else np.full(len(e), 1.4), [0, 0, 1.0])], 1), 'awning', frame()); b = h.copy(); b.F = b.F[:, ::-1]; b.V = b.V * [.996, .996, 1]; A(out(h, lambda x: x * [1, 1, 0]), 'ms.hem', dens=.5); A(out(b, lambda x: -x * [1, 1, 0]), 'ms.hem', dens=.5)
    if L0:
        for x in (-47.1, 47.1):
            for y in (-24, -1, 22): A(bind((x, y, zt(x) - 3.4), (.15, 1, 0), [((x, y, zt(x) - 3.7), (0, 1, 0), 1.35)], .5, 7, off=.6, rows=2, name='ms.lace', mat='rope', turns=1))       # laced to the pole through the cloth
        for i, j in ((0, 0), (0, -1), (-1, 0), (-1, -1)): c = np.array([X[i, j], Y[i, j], Z[i, j]]); s_ = np.sign(c); w = np.array([50 * s_[0], 40 * s_[1], zt(50 * s_[0]) - 6.0]); A(pole([c * [.985, .985, 1] + [0, 0, .5], c * [1.0, 1.0, 1] - [0, 0, .8], (c * .4 + w * .6) - [0, 0, .7], w + [1.9 * s_[0], 1.9 * s_[1], 0]], .30, 3, 'coir', caps=(False, False)), 'ms.guy')
    # table
    F = np.array([[[x, y, 40.0] for y in (-34.6, 34.6)] for x in (-42.6, 42.6)]); uv = [[(y / 32, x / 32) for y in (-34.6, 34.6)] for x in (-42.6, 42.6)]; A(tgrid(F, 'tv_slats', uv, (0, 0, 1))); A(tgrid(F - [0, 0, 1.0], 'tv_slats', uv, (0, 0, -1)))
    for q in range(4):                                          # the slats' ends and outer edges: open, they let you look through the table
        d = np.array([[1, 0], [0, 1], [-1, 0], [0, -1]][q], float); c, e = d * [42.6, 34.6], np.abs(d[::-1]) * [42.6, 34.6]; A(tgrid(np.array([[[*(c + k * e), z] for z in (39.0, 40.0)] for k in (-1, 1)]), 'tv_slats', [[(k * e.sum() / 32, z / 32) for z in (39.0, 40.0)] for k in (-1, 1)], (*d, 0)))
    for s in (-1, 1): A(cane((-44, s * 34.4, 38.3), (44, s * 34.4, 38.3), 1.65, 90 + s, max(k - 2, 3), nodes=2 * L0, caps=(lod < 2, lod < 2))); A(cane((s * 42.2, -36, 37.6), (s * 42.2, 36, 37.6), 1.5, 93 + s, max(k - 2, 3), nodes=2 * L0, caps=(lod < 2, lod < 2)))
    if L0: [A(cane((x, -34, 37.6), (x, 34, 37.6), 1.2, 96 + x, 4, nodes=False, caps=(False, False))) for x in (-14, 14)]
    for x in (-41, 41):
        for y in (-33, 33): A(cane((x, y, 0), (x, y, 37.0), 1.75, 99 + x + y, max(k - 2, 3), nodes=2 * L0, caps=(False, False)))
        if L0: [A(bind((x, y, 35.9), (.12, .1, 1), [((x, y, 0), (0, 0, 1), 1.62)], 2.6, 6, off=.24, rows=2, name='ms.lash2', mat='coir', turns=4)) for y in (-33, 33)]
    if lod < 3: [A(cane((-44, s * 30, 20), (44, s * 30, 20), 1.4, 120 + s, max(k - 2, 3), nodes=2 * L0, caps=(lod < 2, lod < 2))) for s in (-1, 1)]
    for i, (x, y, f) in enumerate(((-21.4, -17.8, 'yam'), (21.4, -17.2, 'chili'), (-20.8, 17.6, 'rice'), (21.2, 17.9, 'lime'))):
        b = basket(lod, f, 1.0 if f in ('rice', 'chili') else .75, 70 * i + 20, lite=True); b.V = b.V * [.78, .78, .7]
        if L0 and f in ('lime', 'yam'):
            for q in range(4 if f == 'lime' else 3):
                a = q * 2.4 + i; r = (2.2 if f == 'lime' else 2.8) + 3.6 * np.sqrt(q); o = out(geo.lathe([(.12, -1), (.80, -.62), (1, .0), (.80, .60), (.10, 1.0)] if f == 'lime' else [(.10, -1), (.62, -.70), (1, -.15), (.78, .45), (.16, 1.0)], 7, 'limes' if f == 'lime' else 'yams'), lambda x: x); o.recompute_normals(80)
                if f == 'yam': o.V[:, 0] += .35 * (o.V[:, 2] ** 2); o.transform(np.diag([1.75, 1.6, 4.9])).transform(rot('y', 90)).transform(rot('z', a * 57 + 60), (r * np.cos(a), r * np.sin(a), 24.1 - .012 * r * r))
                else: o.transform(np.diag([1.8, 1.8, 2.05])).transform(euler(a * 57, 40 * q, 0), (r * np.cos(a), r * np.sin(a), 24.0 - .012 * r * r))
                b.add(named(o, 'ms.%s' % f, dens=1.2))
        b.transform(None, (x, y, 40.0)); A(b)
    if lod < 2:
        c = np.array([46.6, -15.0, 68.4]); A(pole([(47.1, -15, 78.5), (46.9, -15, 74), tuple(c + [0, 0, 1.2])], .3, 3, 'coir', caps=(False, False)), 'ms.cord'); A(pole([c + [0, 0, 2.0], c - [0, 0, .4]], None, 5 if L0 else 3, 'banana', rr=[.55, .8]), 'ms.stalk')
        if L0:                                                              # one hand of fruit hung by its crown: two rows of fingers side by side, fanning and curving one way
            A(pole([c + [.1, -2.1, -.35], c + [.1, 0, .15], c + [.1, 2.1, -.35]], None, 5, 'banana', rr=[.62, .95, .62]), 'ms.crown', dens=1.0)
            for q in range(12):
                w = q // 6; t = (q % 6 - 2.5) / 2.5 * (.90 if w else 1); j_ = np.sin(q * 2.3 + 1); X_ = ((.45, 1.75, 2.35, 1.35), (-.35, .15, .55, -.25))[w]; k_ = 1 + .07 * j_
                A(pole([c + [x + .12 * j_ * (i > 0), y * t + .15 * j_ * (i > 1), z * k_] for i, (x, y, z) in enumerate(zip(X_, (1.75, 2.7, 3.65, 4.0), (-.2, -2.1, -4.9, -7.6)))], None, 5, 'banana', rr=[.52, .80, .84, .22], caps=(False, False)), 'ms.banana%d' % (q % 2), dens=1.2)
        else: a = np.linspace(0, PI2, 9); P = np.stack([np.stack([x + d * np.cos(a), y * np.sin(a), 0 * a + z], -1) for x, d, y, z in ((.1, .1, .1, .7), (.1, .9, 2.2, .1), (.95, 1.55, 3.4, -2.3), (1.4, 1.7, 4.35, -5.0), (.6, 1.0, 3.9, -7.3), (.6, .1, .1, -6.9))], 1); A(out(geo.surface(P + c, 'banana', frame()), lambda x: (x - c + [0, 0, 3]) * [1, 1, .3] - [.8, 0, 0]).recompute_normals(75), 'ms.bunch', dens=1.2, fing=11)
        h = geo.lathe([(9.2, 0), (4.8, 3.4), (.3, 7.2), (0, 7.2)] if L0 else [(9.2, 0), (0, 7.2)], 10 if L0 else 8, 'mat'); q = h.copy(); q.F = q.F[:, ::-1]; q.N = -q.N; q.V[:, 2] -= .25; h = named(h, 'ms.hat', dens=1.1); h.add(named(q, 'ms.hat', dens=1.1)); A(h.transform(rot('y', 82), (-46.9, 36.4, 70)))
        A(geo.lathe([(6.6, 0), (8.4, 1.6), (8.8, 6), (8.2, 11), (5.4, 14.6), (2.4, 16.2), (3.8, 19), (0, 18.4)] if L0 else [(7, 0), (8.8, 5), (7.6, 12), (2.5, 16), (3, 19)], 9 if L0 else 6, 'sack').transform(np.diag([1.1, .85, 1.0])).transform(rot('z', 25), (-22, 6, 0)), 'ms.sack', dens=.75)
        A(geo.lathe([(5, 0), (8, 3.5), (9.2, 8.5), (7.6, 13), (5.2, 14.8), (5.8, 16), (4.6, 16), (4.2, 14.4), (0, 13.6)] if L0 else [(5, 0), (9.2, 8), (5.2, 15), (5.6, 16), (0, 15)], 9 if L0 else 7, 'clay').transform(None, (14, -10, 0)), 'ms.jar', dens=.7)
    return m if raw else fitted(m, lod, 'market_stall', market_stall, (-56.1, -46, 0), (56, 46, 100))



# ---------------------------------------------------------------- ox cart
def cartwood(ctx):
    """hewn hardwood of a working cart: oiled dark by hands and hay, grey where the rain stands, laterite mud low down"""
    o = H.wood(ctx, fresh=c3(.36, .26, .165), grey=c3(.36, .325, .275), age=.62, mud=20.0); return o


def felloe(ctx):
    """the wooden rim: the grain follows the curve, a dowelled joint every sixth, mud from the ruts dried on it. Local z is the wheel's axis"""
    L = ctx.L; r = np.hypot(L[:, 0], L[:, 1]); a = np.arctan2(L[:, 1], L[:, 0]); P0 = ctx.parts; ctx.L = np.stack([a * r, r - 34, L[:, 2]], 1); ctx.parts = [dict(p, R=np.zeros((3, 3))) for p in P0]; o = H.wood(ctx, fresh=c3(.37, .27, .17), grey=c3(.37, .335, .28), age=.6, mud=1.0); ctx.L = L; ctx.parts = P0
    q = (a / (PI2 / 6)) % 1.0; j = np.minimum(q, 1 - q) * PI2 / 6 * r; g = ss(.16, .07, j); col = o['color'] * (1 - .8 * g)[:, None]; n = H.n3(ctx, .35, 4, 461); md = np.clip(ss(33.2, 36.6, r + 3.0 * (n - .5)) * .9 + ctx.cav * .3, 0, 1); col = mix(col, mix(c3(.31, .235, .17), c3(.44, .355, .27), n), md * .9); o.update(color=col, height=o['height'] - .25 * g + .10 * md * n, rough=np.clip(o['rough'] + .1 * md, 0, 1)); return o


def tyre(ctx):
    """hand-forged iron tyre: rust, worn bright on the tread, nail heads, dried mud"""
    o = H.steel(ctx, .8); n = H.n3(ctx, .5, 4, 471); m = ss(.42, .66, n); o['color'] = mix(o['color'], c3(.40, .27, .18), m * .8); o['metal'] = o['metal'] * (1 - m); o['rough'] = o['rough'] * (1 - m) + .95 * m; return o


def stubble(ctx):
    """the cut butts of a sheaf: pale hollow straw ends packed together, a few pushed in"""
    x, y = ctx.S[:, 0], ctx.S[:, 1]; f1, f2, cid = cells(x * 2.4, y * 2.4, 0 * x, seed=21); t = hash01(cid, 5); n = H.n3(ctx, .35, 3, 462); e = ss(.02, .22, f2 - f1); col = mix(c3(.41, .355, .245), c3(.60, .535, .385), t) * (.62 + .46 * e)[:, None]; col = np.where(((f1 < .15) & (t > .3))[:, None], col * .62, col); col = mix(col, c3(.22, .18, .12), ss(.84, .90, hash01(cid, 8)) * .65); col = col * (.84 + .30 * n)[:, None]
    return dict(color=np.clip(col, 0, 1), rough=np.full(ctx.n, .92), metal=np.zeros(ctx.n), height=.16 * e - .10 * (f1 < .15) + .22 * t, ao=np.full(ctx.n, .9))                         # no traced ao: the straw cards in front of it would count as solid


def strawrope(ctx):
    """a rope twisted of the straw itself"""
    ctx.ao = np.maximum(ctx.ao, .7); return H.rope(ctx, base=c3(.54, .465, .32))
SH['strawrope'] = strawrope


def troughwood(ctx):
    """a log hollowed out years ago: grey, water-stained, caked with mud and old swill"""
    o = H.wood(ctx, fresh=c3(.28, .245, .195), grey=c3(.335, .325, .295), age=.92, mud=15.0); n = H.n3(ctx, .30, 4, 463); st = H.n3(ctx, .8, 3, 464, sz=.06); o['color'] = mix(o['color'], c3(.185, .16, .125), .75 * ss(.50, .80, n) + .35 * ss(.5, .8, st)); return o
SH.update(trough=troughwood, cart=cartwood, felloe=felloe, tyre=tyre, stub=stubble)


def wheel(lod, s, turn):
    """a bullock-cart wheel: six felloes in an iron tyre, twelve shaved spokes tenoned into a turned hub with two iron bands, dished outward; axis y"""
    m = geo.Mesh(); A = adder(m); L0 = lod == 0; n = [24, 16, 12, 8][lod]; w = 1.55
    if lod < 3: A(halves([(31.6, -w), (36.0, -w), (36.05, w), (31.95, w), (31.6, w - .35), (31.6, -w)] if L0 else [(31.7, -w), (36.9, -w), (36.9, w), (31.7, w), (31.7, -w)], n, 'felloe', 'ox.rim', k=2 if lod else 3, sect=1, dens=.95, angle=40))
    else: A(halves([(31.7, -w), (36.9, -w), (36.9, w), (31.7, w), (31.7, -w)], n, 'felloe', 'ox.rim', k=1, sect=1, dens=.95))
    if lod < 2: A(halves([(35.9, -1.4), (36.9, -1.4), (37.15, -1.1), (37.15, 1.1), (36.9, 1.4), (35.9, 1.4)] if L0 else [(36.7, -1.4), (37.15, -1.4), (37.15, 1.4), (36.7, 1.4)], n, 'tyre', 'ox.tyre', k=2 if lod else 3, sect=1, dens=.9, angle=40))
    ns = 12 if lod < 3 else 6
    for i in range(ns):
        a = (i + .5) * PI2 / ns; d = np.array([np.cos(a), np.sin(a), 0]); p = [d * 4.2 + [0, 0, -1.2], d * 12.5 + [0, 0, -.9], d * 32.0]; rr = [1.35, 1.7, 1.1]
        g = pole(p if L0 else [p[0], p[2]], None, [5, 4, 3, 3][lod], 'cart', i % 3, rr=rr if L0 else [1.7, 1.25] if lod < 3 else [2.6, 1.8], caps=(False, False)); A(g, 'ox.spoke%d' % (i % 3) if lod < 2 else 'ox.spoke0', dens=1.0)
    A(geo.lathe([(3.0, -6.4), (4.0, -6.2), (4.3, -4.6), (5.6, -2.6), (5.8, 1.4), (4.6, 2.8), (4.3, 5.0), (3.6, 5.8), (0, 5.8)] if L0 else [(4.0, -6.3), (5.8, -1), (4.2, 5.4), (0, 5.8)], [10, 7, 5, 4][lod], 'cart', frame(R=rot('y', -90), seed=5)), 'ox.hub', dens=1.0)
    if L0:
        for z, r in ((-4.9, 4.75), (3.7, 4.9)): A(geo.lathe([(r - .5, z - .7), (r, z - .55), (r, z + .55), (r - .5, z + .7)], 10, 'tyre'), 'ox.band', dens=1.2)
        A(geo.lathe([(1.9, 5.7), (1.9, 6.15), (1.5, 6.3), (0, 6.3)], 7, 'cart', frame(R=rot('y', -90), seed=6)), 'ox.axend'); A(pole([(-2.7, .3, 6.0), (2.5, -.2, 6.0)], .42, 4, 'tyre'), 'ox.pin', dens=1.2)
    return m.transform(rot('z', turn)).transform(rot('x', -90 * s), (0, s * 33.2, 37.05))


SHEAF_X = [(0, 1.04), (.26, .80), (.50, .99), (.72, .74), (1, 1.02)]
def sheaf(L, r, seed, lod, bound=True, open_end=1, k=None):
    """a sheaf of rice straw along x, pressed out of round by its neighbours: cut butts at x 0 (a domed, bristling face), waisted where the straw ropes bite, the thin
    ends loose at x = L (a ragged mouth with stalks standing out of it). open_end: which end shows, 0 butts, 1 the thin end; the other one is buried in the load"""
    rng = np.random.RandomState(seed); k = k or [9, 6][lod]; m = geo.Mesh(); a = np.linspace(0, PI2, k + 1) + rng.uniform(0, .6); o = rng.rand(2); X = [q for q in SHEAF_X if bound or (q[0] < .3 if open_end == 0 else q[0] > .7)]
    if bound: j = 0 if open_end else -1; X[j] = (X[j][0], .80)            # the buried end is squeezed in, so its edge lies inside the sheaf it meets
    w = rng.uniform(-.45, .45, (len(X), 2)); lb = 1 + rng.uniform(-.09, .09, k + 1); lb[-1] = lb[0]; sq = lambda v: np.sign(v) * np.abs(v) ** .80; hw, hh = r * 1.10, r * .98
    def ring(x, q, d=0.0, i=0): return np.stack([0 * a + x, w[i, 0] + (hw * q * lb + d) * sq(np.cos(a)), w[i, 1] + (hh * q * lb + d) * sq(np.sin(a))], -1)
    R = [ring(x * L, q, 0, i) for i, (x, q) in enumerate(X)]; T_ = [x * L for x, _ in X]
    if open_end: R += [ring(L + 2.6, .66, 0, -1), ring(L + 3.8, .02, 0, -1)] if lod == 0 else [ring(L + 3.0, .02, 0, -1)]; T_ += [L + 3.2, L + 8.0] if lod == 0 else [L + 6.0]              # the brush end: straw all the way in, no cut face
    P = np.stack(R, 1); P[-1] = P[0]; per = max(.5, round(PI2 * r / 32) / 2); rad = lambda q: (q - [0, *w.mean(0)]) * [0, 1, 1]
    g = tgrid(P, 'tv_thatch', np.stack(np.broadcast_arrays((np.linspace(0, 1, k + 1) * per)[:, None] + o[0], np.array(T_)[None] / 64 + o[1]), -1), (0, 0, 1), 85); out(g, lambda q: rad(q) + [.2, 0, 0]); m.add(g.recompute_normals(100)); s = np.linspace(0, 1, k + 1) * PI2 * r * 1.05
    def fr(p0, p1, v0=.665, v1=.99, u=0.0): f = tgrid(np.stack([p0, p1], 1), 'tf_fringe', fringe_uv(s, o[0] + u, v0, v1), (0, 0, 1), 85); out(f, rad); f.recompute_normals(85); m.add(f)
    if open_end == 0: c = geo.disk((-1.5 * rng.uniform(.6, 1.2), *w[0]), P[:-1, 0], (-1, 0, 0), 'stub', frame()); out(c, (-1, 0, 0)); m.add(named(c.recompute_normals(80), 'ox.butt', dens=1.1)); fr(ring(3.4, 1.02, .25), ring(-2.2 + rng.uniform(-.5, .5), 1.06), .80, .985)
    else:
        fr(ring(L - 3.5, 1.0, .25, -1), ring(L + 5.5, .84, 0, -1))
        if lod == 0: fr(ring(L + .8, .88, 0, -1), ring(L + 8.5, .40, 0, -1), .67, .99, .4)
    if lod == 0 and bound:
        for i in (1, 3): x = X[i][0] * L; g = geo.surface(np.stack([ring(x - .8, X[i][1], .40, i), ring(x + .8, X[i][1], .40, i)], 1), 'strawrope', frame()); out(g, rad); m.add(named(g.recompute_normals(85), 'ox.tie', turns=2))
    return m


def load_far(lod):
    """the whole load as one lumpy body for the far LODs: the same three tiers, pale ends"""
    m = geo.Mesh(); Q = np.array([(-28.6, 50), (-29, 60), (-22.5, 65.5), (-21, 71), (-14.5, 77), (-13, 83), (-6.5, 88.5), (0, 87.2), (6.5, 88.5), (13, 83), (14.5, 77), (21, 71), (22.5, 65.5), (29, 60), (28.6, 50)]); Q = Q if lod == 2 else Q[[0, 1, 3, 5, 6, 8, 9, 11, 13, 14]]; X = np.array([-57, -38, -20, -4, 14, 33, 49]) if lod == 2 else np.array([-57, 49]); c = np.array([0, 66.0]); lm = np.array([1.0, .955, 1.0, .95, 1.0, .955, 1.0])[:len(X)]
    P = np.stack([np.stack([0 * Q[:, 0] + x, *(c + (Q - c) * f).T], -1) for x, f in zip(X, lm)], 1); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]); g = tgrid(P, 'tv_thatch', np.stack(np.broadcast_arrays(s[:, None] / 64, X[None] / 64), -1), (0, 0, 1), 70); out(g, lambda q: (q - [0, 0, 62]) * [0, 1, 1]); m.add(g.recompute_normals(50))
    for e in (0, -1):
        d = np.array([-1.0 if e == 0 else 1.0, 0, 0]); c_ = np.array([X[e], 0, 66.0]); f = geo.disk(c_ + d * 3, P[:, e], d, '~tv_thatch', frame()); f.T = np.stack([(f.V[:, 1] + .3 * f.V[:, 2]) / 50, f.V[:, 2] / 50], 1); m.add(out(f, d).recompute_normals(80))
        if lod == 2 and e == 0:
            for i0, i1 in ((2, 3), (4, 5)):
                for s_ in (1, -1): p, q = Q[i0] * [s_, 1], Q[i1] * [s_, 1]; r_ = (q * .75 + p * .25); m.add(tgrid(np.array([[(x, r_[0] - s_ * .5, r_[1] + 2), (x, p[0] + s_ * 1.6, p[1] - 4.5)] for x in (-56, 48)]), 'tf_fringe', fringe_uv([0, 104], .3 * s_), (0, s_, .6), 85))          # the tiers show as two ragged steps
        if lod == 2: m.add(tgrid(np.stack([P[:, e] - d * 2 + (P[:, e] - c_) * .012, P[:, e] + d * 6 + (P[:, e] - c_) * .04], 1), 'tf_fringe', fringe_uv(s, .1), (0, 0, 1), 85))
    return m
def surf(m, o, d, off=0.0):
    """the outermost point of mesh m on the ray from o along d, lifted by off"""
    o, d = np.asarray(o, float), np.asarray(d, float); T = m.V[m.F]; e1, e2, w = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0], o - T[:, 0]; p = np.cross(d, e2); k = (e1 * p).sum(1); k = np.where(np.abs(k) < 1e-9, 1e-9, k); u = (w * p).sum(1) / k; q = np.cross(w, e1); v = q @ d / k; t = (e2 * q).sum(1) / k; h = (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 0) & (t < 14); return o + d * ((t[h].max() if h.any() else 8.0) + off)


def ox_cart(lod, raw=False):
    """xe bo: two spoked wheels on a square axle, bolsters, two sills that run out as the shafts to a carved yoke with neck pegs and throat ropes; a plank
    bed, bamboo stakes and rails tied with rattan, a load of bound rice straw roped down. Parked, the yoke on a forked prop"""
    m = geo.Mesh(); A = adder(m); L0 = lod == 0; rng = np.random.RandomState(102); bv = .45 if L0 else .02; Y = frame(R=rot('z', 90), seed=3)
    for s in (-1, 1): A(wheel(lod, s, 11 + 23 * s))
    A(board(bevel_box(-2.6, -30, 34.4, 2.6, 30, 39.8, bv, 'cart', Y, skip=('-y', '+y')), 1, .1))
    if lod < 3:
        for i, x in enumerate((-7.5, 7.5)): A(board(bevel_box(x - 2.6, -26.6, 39.0, x + 2.6, 26.6, 43.2, bv, 'cart', frame(R=rot('z', 90), seed=7)), i, .4 * i))
    for s in (-1, 1): A(board(bevel_box(-60, s * 26 - 2.4, 43.0, 46, s * 26 + 2.4, 48.0, bv, 'cart', frame(seed=9)), s < 0, .3 * s))
    if lod < 2:
        for i in range(9 if L0 else 1):
            w = 106 / 9.0 if L0 else 106; x = -59.4 + i * w; j = rng.uniform(-1.1, 1.1, 2) if L0 else (0, 0); A(board(bevel_box(x + .3, -29 + j[0], 48 + rng.uniform(0, .25), x + w - .3, 29 + j[1], 50, .3 if L0 else .02, 'cart', frame(R=rot('z', 90))), 6 * (i % 2), .23 * i))
    else: A(board(bevel_box(-59, -29, 48, 46, 29, 50, .02, 'cart', Y), 0))
    X = np.linspace(-56, 44, 5 if lod < 2 else 3)
    for s in (-1, 1):
        for i, x in enumerate(X if lod < 3 else X[[0, 2]]): A(cane((x, s * 28.7, 43.5), (x + rng.uniform(-.8, .8), s * 28.5, 73 + rng.uniform(-1.5, 1.5)), 1.4, 150 + i + 9 * s, [6, 4, 3, 3][lod], nodes=2 * L0, caps=(False, lod < 2)))
        for j, z in enumerate((58, 69.5) if lod < 3 else (69,)):
            A(cane((-60.6, s * 30.35, z + .5 * s), (48, s * 30.35, z + rng.uniform(-.7, .7)), 1.12, 170 + j + 3 * s, [5, 4, 3, 3][lod], nodes=2 * L0, caps=(lod < 2, lod < 2)))
            if L0: [A(bind((x + .2 * s, s * 29.5, z + .5 * s * (j == 0)), ((-1) ** i, 0, 1.2), [((x, s * 28.6, z), (0, 0, 1), 1.4), ((x, s * 30.35, z + .5 * s * (j == 0)), (1, 0, 0), 1.15)], 1.25, 6, off=.18, rows=2)) for i, x in enumerate(X)]
    # shafts, yoke, prop
    for s in (-1, 1): A(pole([(44, s * 25.6, 45.4), (66, s * 23.4, 45.0), (98, s * 17.6, 46.6), (127.2, s * 12.9, 51.4)] if lod < 2 else [(44, s * 25.6, 45.4), (127.2, s * 12.9, 51.4)], None, [8, 5, 4, 3][lod], 'cart', 21, rr=[2.7, 2.6, 2.3, 1.9] if lod < 2 else [2.7, 1.9], caps=(True, True)), 'ox.shaft', dens=.8)
    y = np.linspace(-29.5, 29.5, [17, 9, 5, 2][lod]); A(pole(np.stack([0 * y + 124.6, y, 52.4 - 2.6 * np.cos(y * PI2 / 28.0) + .0035 * y ** 2], 1), None, [8, 5, 4, 3][lod], 'cart', 23, rr=2.30 + .42 * np.exp(-((np.abs(y) - 14) / 4.6) ** 2) - .85 * np.abs(y / 29.5) ** 3), 'ox.yoke', dens=1.0)      # a carved beam: a hollow over each neck, thick where it bears
    if lod < 3:
        for yp in (-21.5, -7.5, 7.5, 21.5): A(pole([(124.6, yp, 61), (124.6, yp * 1.01, 40.4)], None, [5, 3, 3][lod], 'cart', 25, rr=[1.05, .7], caps=(L0, L0)), 'ox.pegy', dens=1.1)
    if lod < 2:
        for s in (-1, 1): t = np.linspace(0, 1, 7 if L0 else 4); A(pole(np.stack([124.6 + 0 * t, s * (7.5 + 14 * t), 41.6 - 6.5 * np.sin(np.pi * t)], 1), .5, 4 if L0 else 3, 'coir', caps=(False, False)), 'ox.throat')
        for s in (-1, 1):                                                    # the yoke lies on the shafts, bound to them crosswise
            for d in (-1, 1): f_ = L0 and d > 0; A(bind((124.6, s * 13.3, 53.2), (1, d, 0), [((124.6, s * 13.3, 50.95), (29.2, -4.7 * s, 4.8), 1.95), ((124.6, s * 13.3, 55.55), (0, 1, .18 * s), 2.66 if L0 else 2.45)], 1.7 if L0 else 2.4, 7 if L0 else 5, off=.08 if f_ else .24, bulge=.36, rows=3 if f_ else 2, name='ox.lash', mat='coir', turns=5))
    A(cane((119.5, 0, 0), (123.6, 0, 47.0 if lod < 3 else 51.6), 1.6, 191, [6, 4, 3, 3][lod], nodes=L0, caps=(False, False)))
    if L0: [A(pole([(123.2, 0, 43.2), (123.4 + .6, s * 3.6, 50.6)], None, 5, 'cart', 27, rr=[1.2, .8]), 'ox.fork') for s in (-1, 1)]
    # the load: three tiers of sheaves, butts and thin ends turn about, each pressed into the ones below
    z = 50.0
    if lod > 1: A(load_far(lod))
    else:
        for i, (ys, r) in enumerate((((-20.4, -6.9, 6.8, 20.3), 7.5), ((-14.0, .2, 13.8), 7.7), ((-7.0, 7.1), 7.5))):
            zc = z + r * .93
            for j, yy in enumerate(ys):
                for h, (x0, x1) in enumerate(((-55, -4.0), (-6.0, 44.5))):
                    hid = (i, j) in ((0, 1), (0, 2), (1, 1)); l = (x1 - x0) * rng.uniform(1.01, 1.07); oe = (i + j + h) % 2; g = sheaf(l, r * rng.uniform(.99, 1.08), 300 + 17 * i + 5 * j + h, lod, bound=not hid, open_end=oe, k=(7 if L0 else 5) if hid else None); ya = rng.uniform(-2.5, 2.5)
                    out_ = -1 if h == 0 else 1; f = out_ < 0 if oe else out_ > 0; xe = (x0 if h == 0 else x1) + rng.uniform(-1.5, 1.5)      # the end that shows lies at the edge of the load
                    if f: g.transform(rot('z', 180))
                    g.transform(euler(ya, rng.uniform(-1.5, 1.5), 0)); g.transform(None, (xe if oe == 0 else xe - out_ * l, yy + rng.uniform(-.4, .4), zc + rng.uniform(-.4, .4))); A(g)
            z = zc + r * .68
        for k_, s in enumerate((-1, 1)):                                        # over the joint of the two top sheaves a hank lies along them, laid on what is there
            ds = [np.array([0, s * np.cos(t), np.sin(t)]) for t in np.radians((-8, 42, 88, 128))]; hi = lambda x, d, o: max((surf(m, (q, s * 7.0, 80.5), d, o) for q in x), key=lambda p: p[1:] @ d[1:]) * [0, 1, 1] + [np.mean(x), 0, 0]
            G = np.array([[hi(x, d, o) for x, o in (((-15,), .25), ((-11, -9, -7, -5, -3, -1, 1), .55), ((6.5, 7.5), .8))] for d in ds]); uv = hank_uv(1 + 2 * k_, 3, k_ > 0); A(tgrid(G, 'tf_fringe', np.stack([uv[:, 0], uv.mean(1), uv[:, 1]], 1), (0, 0, 1), 85, up=.2))
        for i in range(12 if L0 else 5):                                        # hanks thrown over the seams between the sheaves
            s = 1 if i % 2 else -1; x = -46 + i * (7.6 if L0 else 19) + rng.uniform(-3, 3); q0, q1 = [((8, 87.5), (17, 76.5)), ((15, 80.5), (25, 68.5)), ((1.5, 89.5), (13, 83.5))][i % 3]; w = rng.uniform(7, 10); sk = rng.uniform(-9, 9); A(tgrid(np.array([[(x + v * w, s * y_, z_) if not k_ else (x + v * w * 1.1 + sk, s * y_, z_) for k_, (y_, z_) in enumerate((q0, q1))] for v in (-1, 1)]), 'tf_fringe', hank_uv(i), (0, s * .6, 1), 85, up=.3))
    if lod < 2:
        for x in (-36, 8, 31) if L0 else (-30, 26): Q = np.array([(-30.6, 58), (-28.6, 63), (-22.5, 71), (-15, 78.6), (-8, 87.4), (0, 88.4), (8, 87.6), (15, 78.4), (22.5, 71), (28.6, 63), (30.6, 58)]); A(pole(np.stack([x + .5 * np.sin(Q[:, 0] * .2), Q[:, 0], Q[:, 1] + .3], 1)[::1 if L0 else 2], .5, 3, 'rope', caps=(False, False)), 'ox.rope', dens=.7)
    if L0:                                                                  # straw that has slipped through the rails
        for i in range(12): s = 1 if i % 2 else -1; x = -54 + i * 8.4 + rng.uniform(-3, 3); w = rng.uniform(6, 8.5); uv = hank_uv(i); q = np.array([[(x + d, s * 26.5, 63.5), (x + d * 1.05, s * 30.0, 57.0), (x + d * 1.15 + rng.uniform(-1, 1), s * 30.9, 45.5 + rng.uniform(-2, 2))] for d in (-w, w)]); A(tgrid(q, 'tf_fringe', np.stack([uv[:, 0], uv[:, 0] + [0, .24], uv[:, 1]], 1), (0, s, 0), 85, up=.3))
    return m if raw else fitted(m, lod, 'ox_cart', ox_cart, (-61, -39.7, -.2), (128.4, 39.6, 90.9))



# ---------------------------------------------------------------- pig pen
def pig_pen(lod, raw=False):
    """a sty: a low fence of split bamboo on culm posts, a lean-to of straw thatch on four posts over one end with bedding under it, a trough hewn from
    a log with swill in it"""
    m = geo.Mesh(); A = adder(m); L0 = lod == 0; rng = np.random.RandomState(101)
    for k, (x0, y0, x1, y1) in enumerate(((-70, -50, 70, -50), (70, -50, 70, 50), (70, 50, -70, 50), (-70, 50, -70, -50))): L = float(np.hypot(x1 - x0, y1 - y0)); A(fence_run(lod, L - (0 if k % 2 == 0 else 3), 101 + k, .6, 6.4, False, 35.0 if L > 120 else 33.4, gate=(-16.2, 16.2) if k == 1 else None).transform(rot('z', np.degrees(np.arctan2(y1 - y0, x1 - x0))), ((x0 + x1) / 2, (y0 + y1) / 2, 0)))
    # lean-to: posts, two plates, rafters, three lapped courses with ragged edges
    zr = lambda y: 56.4 - 18.0 * (y + 46) / 92.0; k = [6, 4, 3, 3][lod]; nr = np.array([0, 18, 92]) / 93.74; dn = np.array([0, 92, -18]) / 93.74
    for i, x in enumerate((-60, -10)):
        for j, y in enumerate((-40, 40)): A(cane((x, y, 0), (x + rng.uniform(-.8, .8), y, zr(y) - 1.6), 2.2, 131 + 3 * i + j, k, nodes=2 * L0, caps=(False, False)))
        A(cane((x, -45, zr(-45) - .8), (x, 45, zr(45) - .8), 1.5, 141 + i, max(k - 1, 3), nodes=2 * L0, caps=(lod < 2, lod < 2))) if lod < 3 else None
        if L0: [A(lashing((x, y, zr(y) - 2.6), (0, 0, 1), 2.65, 4, .9, 'coir', sides=6, name='pp.lash')) for y in (-40, 40)]
    if lod < 2: [A(cane((-65.4, y, zr(y) + 1.8), (-6.6, y, zr(y) + 1.8), 1.2, 151 + int(y), 4 if L0 else 3, nodes=2 * L0, caps=(L0, L0))) for y in ((-42, -14, 14, 42) if L0 else (-42, 42))]
    n = [6, 4, 2, 1][lod]; X = np.linspace(-66, -6, n + 1); C = [4, 2, 1, 1][lod]; pt = lambda x, d, h: np.stack([x, 0 * x - 46, 0 * x + 58.2], -1) + dn * np.asarray(d)[..., None] + nr * np.asarray(h)[..., None]
    for c in range(C):
        d0, d1 = max(0, c * 91 / C - 8), (c + 1) * 91 / C; o = rng.rand(2); lum = .9 * fbm(X * .06, c * 1.7, 0., 3, seed=5 + c); rag = 1.6 * fbm(X * .09, c * 2.1, 3., 2, seed=9 + c) * (c < C - 1); h = [1.4, 3.6, 4.4, 1.2] if lod < 3 else [2.4, 4.4]; f = [0, .55, 1.0, .99] if lod < 3 else [0, 1.0]
        P = np.stack([pt(X, d0 + (d1 - d0) * a + rag * (a > .8), b + lum * (.3 + .7 * a)) for a, b in zip(f, h)], 1); v = d0 + (d1 - d0) * np.array(f); v[-1] += 3 * (lod < 3); A(tgrid(P, 'tv_thatch', np.stack(np.broadcast_arrays((X / 64)[:, None] + o[0], v[None] / 64 + o[1]), -1), nr, 80))
        if lod < 3: e = P[:, 2] - nr * .3 - dn * .8; last = c == C - 1; q = np.stack([e, e + (dn * .92 - nr * .14 if not last else dn * .35 - np.array([0, 0, .9])) * (13 if not last else 11) * (1 + .15 * lum[:, None])], 1); q[..., 1] = np.minimum(q[..., 1], 47.0); A(tgrid(q, 'tf_fringe', fringe_uv(X, o[0]), nr, 80, up=.3))
    U = np.stack([pt(X[[0, -1]], np.full(2, d), np.full(2, .2)) for d in (0., 91.)], 1); A(tgrid(U, 'tv_thatch', [[(0, 0), (0, 1.4)], [(.94, 0), (.94, 1.4)]], -nr))
    for g in (-1, 1):                                                       # the gables: a hand's breadth of straw, its ends combed down over the edge
        D_ = np.linspace(0, 91, 2) if lod == 3 else np.concatenate([np.array([c, c + .5, c + .999] if L0 else [c, c + .999]) * 91 / C for c in range(C)]); ci = np.clip((D_ / 91 * C + 1e-6).astype(int), 0, C - 1); a0 = np.maximum(0, ci * 91 / C - 8); aa = np.clip((D_ - a0) / ((ci + 1) * 91 / C - a0), 0, 1); th = np.interp(aa, f[:3], h[:3]) + np.array([.9 * fbm(X[[0, -1]] * .06, k_ * 1.7, 0., 3, seed=5 + k_)[-(g > 0)] for k_ in ci]) * (.3 + .7 * aa) if lod < 3 else 0 * D_ + 3.4; e = lambda d, h_, s=0.0: pt(np.full(len(D_), (X[0] if g < 0 else X[-1]) + g * s), d, h_ + 0 * D_); A(tgrid(np.stack([e(D_, -1.6), e(D_, th)], 1), 'tv_thatch', np.stack([np.stack([D_ / 64, 0 * D_], 1), np.stack([D_ / 64, 0 * D_ + .09], 1)], 1), (g, 0, 0)))
        if lod < 3: q = np.stack([e(D_ - .5, th - .1, -.3), e(D_ + 1.5, -3.6 + 1.1 * np.sin(D_ * .3), 1.3)], 1); A(tgrid(q, 'tf_fringe', fringe_uv(D_, .37 * g, .70, .99), (g, 0, 0), 80, up=.3))
    if lod < 2:
        for x in np.linspace(-58, -14, 5 if L0 else 3): q = np.array([[(x + s, *pt(np.array([x]), np.array([d]), np.array([-.65]))[0][1:]) for d in (1, 90)] for s in (-1.3, 1.3)]); A(tgrid(q, 'tf_cane', [[(.1 * x + .12 * s, 0), (.1 * x + .12 * s, 2.8)] for s in (-1, 1)], -nr))      # split-bamboo battens under the straw
    for e, f in ((np.stack([X, 0 * X - 46, 0 * X + 58.4], -1), (0, -1, 0)),): A(tgrid(np.stack([e, e + nr * 3.0], 1), 'tv_thatch', [[(x / 64, 0), (x / 64, .06)] for x in X], f))
    if lod == 3: A(tgrid(np.stack([pt(X, np.full(2, 91.), np.full(2, q)) for q in (4.4, .2)], 1), 'tv_thatch', [[(0, 0), (0, .07)], [(.94, 0), (.94, .07)]], (0, 1, 0)))
    if lod < 3: t = np.linspace(0, 1, 2 if lod else 4); r = geo.tube(np.stack([-66 + 60 * t, 0 * t - 44.6, 60.6 + .4 * np.sin(t * 9)], 1), 2.9, [7, 5, 4][lod], '~tv_thatch', frame(), caps=False); r.T = r.T[:, ::-1] * [1.0, .3]; A(r); [A(geo.disk((x, -44.6, 60.6), [(x, -44.6 + 2.9 * np.cos(a), 60.6 + 2.9 * np.sin(a)) for a in np.linspace(0, PI2, 7, endpoint=False)], (g, 0, 0), 'stub', frame()), 'pp.ridge') for x, g in ((-66, -1), (-6, 1))] if L0 else None
    if L0:
        for i in range(9): c = np.array([-58 + (i % 3) * 21 + rng.uniform(-4, 4), -30 + (i // 3) * 25 + rng.uniform(-5, 5), .35 + .05 * i]); a = rng.uniform(0, PI2); u = np.array([np.cos(a), np.sin(a), 0]); w = np.array([-u[1], u[0], 0]); o = rng.rand(); q = np.array([[c + u * s - w * 11, c + u * s * .9 + [0, 0, 1.6], c + u * s + w * 11] for s in (-9, 9)]); uv = hank_uv(i); A(tgrid(q, 'tf_fringe', np.stack([uv[:, 0], uv[:, 0] + [0, .31], uv[:, 1]], 1), (0, 0, 1), 85, up=.5))
    # trough
    O = [(-8.6, 12.2), (-9.9, 8.6), (-9.2, 3.4), (-5.4, .2), (5.4, .2), (9.2, 3.4), (9.9, 8.6), (8.6, 12.2), (6.9, 12.2), (5.4, 5.6), (-5.4, 5.6), (-6.9, 12.2)] if lod < 2 else [(-9.4, 12), (-9.4, .2), (9.4, .2), (9.4, 12)]; g = geo.prism(O, -20, 20, 'trough', frame(R=rot('z', 90), seed=31)); q = g.FC < 2; g.F, g.FC, g.FP = g.F[q], g.FC[q], g.FP[q]; g.charts = g.charts[:2]; g.V, g.N, g.T = (a[:2 * len(O)] for a in (g.V, g.N, g.T)); board(g, 6, .3); O_ = np.array(O + O[:1]); sg = np.sign((O_[:-1, 0] * O_[1:, 1] - O_[1:, 0] * O_[:-1, 1]).sum())
    for i, (p, q) in enumerate(zip(O_[:-1], O_[1:])): wd = float(np.hypot(*(q - p))); r0, sc = board_span(6 + i % 2, wd) if wd > 6.7 else (6 + i % 2, min(1, 5.6 / wd)); d_ = max(0, 1 - wd * sc / BOARD_H) / 2; g.add(tgrid([[(e[0], y, e[1]) for y in (-20, 20)] for e in (p, q)], 'tf_board', [[(.21 * i + y / BOARD_L, (r0 + d_ + f * wd * sc / BOARD_H) / BOARD_ROWS) for y in (-20, 20)] for f in (0, 1)], (sg * (q - p)[1], 0, -sg * (q - p)[0])))      # each face its own grey board
    A(g.transform(rot('z', 90), (40, 0, 0)))
    if lod < 2: [A(board(bevel_box(x - 1.3, -6.9, 4.5, x + 1.3, 6.9, 11.6, .4 if L0 else .02, 'trough', frame(R=rot('z', 90), seed=33), skip=('-z',)), 7, .02 * x)) for x in (22.6, 57.4)]; q = np.array([[(x, y, 7.9) for y in (-6.0, 6.0)] for x in (23.6, 56.4)]); A(out(geo.surface(q, 'stew', frame()), (0, 0, 1)), 'pp.swill', dens=.8, swill=1)
    if lod > 1: q = np.array([[(x, y, 12.15) for y in (-6.6, 6.6)] for x in (23.0, 57.0)]); A(out(geo.surface(q, 'stew', frame()), (0, 0, 1)), 'pp.swill', swill=1)
    return m if raw else fitted(m, lod, 'pig_pen', pig_pen, (-72.2, -52.2, -2.4), (72.5, 53.6, 63.8))


# ---------------------------------------------------------------- sampans
def hullwood(ctx):
    """boat planking: oiled and tarred hardwood, bleached at the rail, a green-brown slime line at the water, caulked seams, nail heads along the laps"""
    o = H.wood(ctx, fresh=c3(.275, .19, .115), grey=c3(.33, .29, .235), age=.5, mud=.1); z = ctx.P[:, 2]; n = H.n3(ctx, .22, 4, 481); f = H.n3(ctx, 1.3, 3, 482); col = o['color']; u, v = ctx.S[:, 0], ctx.T[:, 1]
    ou = K.cparam(ctx, 'outer'); sl = ou * ss(12.5, 8.0, z + 3.0 * (n - .5)); col = mix(col, mix(c3(.10, .105, .06), c3(.20, .21, .11), f), sl * .85); li = ou * np.exp(-((z - 11.4 - 1.6 * (n - .5)) / .8) ** 2); col = mix(col, c3(.42, .37, .28), li * .5 * f)
    nl = (K.cparam(ctx, 'nails') > 0) & (np.hypot((u % 7.0) - 3.5, (v - .09) * np.array([c['h'] for c in ctx.chart_info])[ctx.chart]) < .27); rs = (K.cparam(ctx, 'nails') > 0) * np.exp(-(((u % 7.0) - 3.5) / .35) ** 2) * ss(.12, .0, v) ; col = np.where(nl[:, None], c3(.11, .06, .04), col); col = mix(col, c3(.24, .12, .06), rs * .4); st = ss(.55, .8, H.n3(ctx, .5, 3, 483, sz=.05)); col = col * (1 - .3 * st * ou)[:, None]
    o.update(color=np.clip(col, 0, 1), rough=np.clip(o['rough'] - .32 * sl, .3, 1), height=o['height'] + .08 * nl - .06 * sl * f); return o


def eye(ctx):
    """the painted eye of a river boat: a white almond with a black pupil in a thin red line, worn"""
    x, y = ctx.T[:, 0] * 2 - 1, ctx.T[:, 1] * 2 - 1; al = np.abs(y) / np.maximum(1 - .35 * np.sqrt(np.clip(1 - y * y, 0, 1)), .3); r = np.hypot(x, al); p = np.hypot(x - .10, y * .52); n = H.n3(ctx, .9, 4, 484); g = fbm(ctx.P[:, 0] * .5, 0 * n, ctx.P[:, 2] * 6, 3, seed=485); col = np.where((r < .80)[:, None], c3(.52, .485, .39), c3(.285, .10, .075)); col = np.where((p < .33)[:, None], c3(.06, .056, .052), col) * (.90 + .16 * g)[:, None]; w = ss(.66, .76, n + .22 * g + .14 * ss(.8, 1.0, r)); col = mix(col, c3(.225, .18, .13) * (1 + .2 * g)[:, None], w)
    return dict(color=np.clip(col, 0, 1), rough=.72 + .1 * w, metal=np.zeros(ctx.n), height=.02 * (1 - w), ao=np.full(ctx.n, .95))


SH.update(hull=hullwood, eye=eye)


def matting():
    """the canopy's mats: tv_weave gone grey in the weather. The picture's top edge is the ridge, its bottom edge the eaves (the roof is laid on mirrored at the
    ridge): rain has run down it in streaks, the lower edge is dark with damp. 50 x 50 u, strips 1.25 u wide, their tones drawn together"""
    o = tv_tiles.weave(); o = {k: (np.tile(ndimage.zoom(v, (.5, .5, 1)[:v.ndim], order=1, grid_mode=True, mode='grid-wrap'), (2, 2, 1)[:v.ndim]) if np.ndim(v) > 1 else v) for k, v in o.items()}; o['height'] = o['height'] * .6; c = o['color']; n = c.shape[0]; lw = ndimage.gaussian_filter(c, (7, 7, 0), mode='wrap'); c = c * (lw.mean((0, 1)) / lw) ** .38; v = (np.arange(n) / n)[:, None]; g = c.mean(2, keepdims=True); c = (c * .42 + g * np.array([1.04, .98, .84]) * .58) * .73; st = ss(.2, 1.9, tnoise(n, 44, 1, 3, 91) + .5 * tnoise(n, 9, 2, 3, 92)); b = tnoise(n, 4, 4, 5, 93); lo = ss(.62, 1.0, v + .06 * b); hi = np.exp(-(np.minimum(v, .5) / .05) ** 2)
    c = c * (1 - .42 * st * ss(0, .25, v) * (.55 + .45 * v))[..., None]; k = np.clip(.62 * lo + .25 * hi, 0, 1)[..., None]; c = c * (1 - k) + np.array([.155, .145, .105]) * (.6 + 1.2 * g) * k; gr = .35 * ss(.5, 1.8, b)[..., None]; c = c * (1 - gr) + np.array([.235, .245, .15]) * gr; o['color'] = np.clip(c, 0, 1); o['rough'] = np.clip(o['rough'] + .1, 0, 1); return o
K.tile('tf_mat', matting)


def oar(A, a, b, L, w, rr, sides, name, bev, lod, t=.95):
    """a straight oar: shaft from a towards b; the blade, L long, is let onto the shaft's last 9 u and runs on in line with it"""
    a, b = np.asarray(a, float), np.asarray(b, float); d = (b - a) / np.linalg.norm(b - a); e = b - d * (L - 9.0); A(pole([a, a + (e - a) * .5, e] if lod == 0 else [a, e], None, sides, 'hull', 73, rr=[rr * .82, rr, rr * .9] if lod == 0 else [rr * .82, rr * .9]), name + 'm', dens=1.0); g = bevel_box(-L / 2, -w / 2, -t / 2, L / 2, w / 2, t / 2, bev, 'hull', frame(seed=75, tone=.8)); s = g.V[:, 0] < -L / 2 + .1 * L; g.V[s, 1] *= .55; q = geo.look_frame(d); g.transform(q, b - d * L / 2); A(g, name + 'b', dens=.9)


def sampan(lod, roof=True, raw=False):
    """a plank river boat: a flat bottom, four lapped strakes a side nailed along the laps, a rubbing rail, sawn frames and thwarts, loose bottom boards
    above the bilge, decked ends, a steering oar in a rope grommet on the stern post; amidships a hoop of bamboo ribs roofed with woven matting, the
    middle breadth lying over the two ends. Bow +x, waterline z 8"""
    m = geo.Mesh(); A = adder(m); L0 = lod == 0; X = np.linspace(-120, 120, [17, 11, 7, 5][lod]); ns = [4, 3, 2, 1][lod]; rng = np.random.RandomState(103)
    W = lambda x: 29.0 * (1 - .55 * (x / 120) ** 4) * (1 - .25 * np.clip(-x / 120, 0, 1) ** 2); zb = lambda x: 2 + 13.0 * (np.abs(x) / 120) ** 3.4; zt = lambda x: 25.4 + 7.6 * (x / 120) ** 2; WB = lambda x: W(x) * (.70 - .10 * (x / 120) ** 2)
    def at(x, f, d=0.0): x = np.asarray(x, float); return np.stack([x, WB(x) + (W(x) - WB(x)) * f ** .8 + d, zb(x) + (zt(x) - zb(x)) * f], -1)
    mir = lambda P, s: P * [1, s, 1]
    def buv(s, *rows): return np.stack([np.stack([np.asarray(s) / BOARD_L, np.full(len(s), r / BOARD_ROWS)], 1) for r in rows], 1)
    def yin(x, z, w=0.0): return min(float(WB(q) + (W(q) - WB(q)) * np.clip((z - zb(q)) / (zt(q) - zb(q)), 0, 1) ** .8) for q in (x - w, x + w)) - 1.3        # half-width inside the skin
    def level(q, d, u0, inside=False):                                      # a board across the hull: its planks lie level and at the heights of the side planks, slime at the foot
        g = geo.disk(q.mean(0), q, d, '~tf_board', frame()); f = np.clip((g.V[:, 2] - zb(g.V[:, 0])) / (zt(g.V[:, 0]) - zb(g.V[:, 0])), 0, 1); g.T = np.stack([u0 + g.V[:, 1] / BOARD_L, (4.98 - 2.96 * f if inside else np.clip(6 - 4 * f, 2.02, 5.98)) / BOARD_ROWS], 1); return g
    for s in (-1, 1):
        for i in range(ns):
            f0, f1 = i / ns, (i + 1) / ns; lap = .75 if L0 else 0; P = np.stack([mir(at(X, f0, lap), s), mir(at(X, f1), s)], 1); A(tgrid(P, 'tf_board', buv(X + 31 * i + 17 * s, 6 - 4 * f0 - .02, 6 - 4 * f1 + .02), (0, s, 0)))      # planking rows 2-5 of the tile, bottom strake lowest, the same at every LOD
            if L0: Q = np.stack([mir(at(X, f0, 0), s), mir(at(X, f0, lap), s)], 1); A(tgrid(Q, 'tf_board', buv(X, 2.02, 2.12), (0, 0, -1)))
        fr = (0, .5, 1) if lod < 2 else (0, 1); P = np.stack([mir(at(X, f, -1.5), s) for f in fr], 1); A(tgrid(P, 'tf_board', buv(X + 40 * s, *[4.98 - 2.96 * f for f in fr]), (0, -s, 0)))
        # rail: a cap over the top strake, proud on both sides
        c = at(X, 1.0); sec = [(1.0, -2.2), (1.0, .7), (-.1, 1.2), (-2.5, 1.0), (-2.5, -.9)] if L0 else [(.8, -1.5), (.8, 1.0), (-2.4, 1.0), (-2.4, -.9)]; P = np.stack([mir(c + [0, dy, dz], s) for dy, dz in sec], 1); P[0, :, 0] -= .3; P[-1, :, 0] += .3; q = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(np.array(sec), axis=0).T))]); A(tgrid(P, 'tf_board', buv(X + 13 * s, *(1.08 + .86 * q / q[-1])), (0, .3 * s, 1), 50))
        if lod < 3: [A(board(geo.disk(P[j].mean(0), P[j], (e, 0, 0), 'hull', frame(R=rot('z', 90))), 1)) for j, e in ((0, -1), (-1, 1))]
    B = np.stack([mir(at(X, 0), -1), mir(at(X, 0), 1)], 1); A(tgrid(B, 'tf_board', buv(X, 5.62, 5.95), (0, 0, -1))); A(tgrid(np.stack([mir(at(X, 0, -1.2), -1), mir(at(X, 0, -1.2), 1)], 1) + [0, 0, 1.0], 'tf_board', buv(X, 2.02, 4.98), (0, 0, 1)))
    for e in (-1, 1):                                                        # transoms and the decks behind them
        x = 120.0 * e; f = np.linspace(0, 1, 3); r = at(np.full(3, x), f, .5 if L0 else 0); q = np.vstack([r, (r * [1, -1, 1])[::-1]]); A(level(q, (e, 0, 0), .2)); A(level(q - [.7 * e, 0, 0], (-e, 0, 0), .5, True))
        if lod < 3:
            for i in range(4):
                w = 6.9; xc = e * (119.9 - i * 7.0 - w / 2)
                if L0: hw = float(W(xc)) - 1.9; z = float(zt(xc)) - .9; b = bevel_box(xc - w / 2 + .12, -hw, z - 1.3, xc + w / 2 - .12, hw, z + .35, .28, 'hull', frame(R=rot('z', 90), o=(xc, 0, z), seed=55 + i, tone=rng.rand()), skip=('-y', '+y')); A(board(b, i % 2, .21 * i + .1 * e)); continue
                x_ = np.array([xc - 3.5, xc + 3.5]); hw = np.interp(x_, X, W(X)) - 1.7; z = np.interp(x_, X, zt(X)) - .55; A(tgrid([[(x, s_ * h, q) for s_ in (-1, 1)] for x, h, q in zip(x_, hw, z)], 'tf_board', [[(.21 * i + .1 * e + s_ * h / BOARD_L, (i % 2 + v) / BOARD_ROWS) for s_ in (-1, 1)] for v, h in zip((.03, .97), hw)], (0, 0, 1)))      # the far decks: the same four boards, cut to the narrowing hull
                if i == 3: j = 0 if e > 0 else 1; A(tgrid([[(x_[j], s_ * hw[j], z[j] - q) for s_ in (-1, 1)] for q in (0, 1.7)], 'tf_board', [[(.1 + s_ * .2, v / BOARD_ROWS) for s_ in (-1, 1)] for v in (.1, .4)], (-e, 0, 0)))
            if lod < 2: x = e * 91.5; r = at(np.full(3, x), np.array([0, .5, .93]), -1.4); q = np.vstack([r, (r * [1, -1, 1])[::-1]]); A(level(q + [-e * .5, 0, 0], (-e, 0, 0), .3, True))
    if lod < 3:                                                             # frames, thwarts, bottom boards
        for x in np.linspace(-78, 78, 9 if L0 else 5) if lod < 2 else ():
            p = [mir(at(x, 1.0, -2.2), -1) - [0, 0, 1.2], mir(at(x, .45, -2.3), -1), mir(at(x, .05, -3.0), -1) + [0, 0, 1.6], at(x, .05, -3.0) + [0, 0, 1.6], at(x, .45, -2.3), at(x, 1.0, -2.2) - [0, 0, 1.2]]; g = pole(p if L0 else [p[0], p[2], p[3], p[5]], 1.45, 4, 'hull', 61, caps=(True, True)); g.parts[0]['R'] = rot('z', 90); A(board(g, int(abs(x)) % 2, x / 40))
        for i, x in enumerate((-68.5, -18.5, 31.5, 77.5)): w = 3.8; hw = yin(x, 19.2, w); hu = yin(x, 9.6, 1.0); A(board(bevel_box(x - w, -hw, 19.0, x + w, hw, 20.7, .35 if L0 else .02, 'hull', frame(R=rot('z', 90), seed=63, tone=.7), skip=('-y', '+y')), i % 2, .3 * i)); A(board(bevel_box(x - 1.0, -hu, 9.4, x + 1.0, hu, 19.0, .2, 'hull', frame(R=rot('z', 90), seed=64), skip=('+z', '-z', '-y', '+y')), 3, .3 * i)) if L0 else None
        for i, y in enumerate((-13.0, -6.5, 0, 6.5, 13.0)):
            w = 3.05; l0, l1 = (-84 + rng.uniform(0, 5) + 9 * (abs(y) > 12), 84 - rng.uniform(0, 5)) if L0 else (-80 + 8 * (abs(y) > 12), 82)
            if L0: A(board(bevel_box(l0, y - w, 8.7, l1, y + w, 9.9 + .15 * (i % 2), .2, 'hull', frame(o=(0, y, 9), seed=66 + i % 3, tone=.6), skip=('-z',)), i % 2, .27 * i))
            else: A(tgrid([[(x, y + v * 3.2, 9.9) for v in (-1, 1)] for x in (l0, l1)], 'tf_board', [[(x / BOARD_L + .27 * i, (i % 2 + .5 + .47 * v) / BOARD_ROWS) for v in (-1, 1)] for x in (l0, l1)], (0, 0, 1)))
    # steering oar over the stern, its loom through a grommet on a short post; an eye on each bow
    A(pole([(-116.9, 0, 26), (-117.6, 0, 36.6)], None, [6, 4, 3, 3][lod], 'hull', 71, rr=[1.8, 1.5]), 'sp.post'); oar(A, (-100, 0, 28.6), (-179.7, 0, 56.3), 33, 6.4, 1.35, [7, 5, 3, 3][lod], 'sp.oar', .4 if L0 else .02, lod)
    if lod < 2:
        A(bind((-118.2, 0, 35.2), (-.62, .10, .80), [((-118.0, 0, 34.9), (-.945, 0, .328), 1.35), ((-117.5, 0, 36), (-.1, 0, 1), 1.45)], 2.2, 7 if L0 else 5, off=.12, bulge=.35, name='sp.grom', mat='coir', turns=3))
        for s in (-1, 1):                                                    # the painted eyes lie on the second strake, clear of the rail's shadow, a hair off the wood
            a = np.linspace(0, PI2, 14 if L0 else 8, endpoint=False); ex = 101 + 5.0 * np.cos(a); F_ = .5 + .25 * (.44 + .35 * np.sin(a) * (1 - .35 * np.abs(np.cos(a)))); p = []
            for x, f in zip(ex, F_): i = min(int(f * ns), ns - 1); t = f * ns - i; p.append([np.interp(x, X, at(X, i / ns, .75 if L0 else 0)[:, j]) * (1 - t) + np.interp(x, X, at(X, (i + 1) / ns)[:, j]) * t for j in range(3)])
            p = np.array(p) + [0, .17 if L0 else .25, 0]; q = p * [1, s, 1]; g = geo.disk(q.mean(0), q, (0, s, 0), 'eye', frame()); c = g.V[0]; g.T = np.stack([.5 + (g.V[:, 0] - c[0]) / 10.0 * .97, .5 + (g.V[:, 2] - c[2]) / np.ptp(q[:, 2]) * .97], 1); g.charts[0].update(w=10.0, h=float(np.ptp(q[:, 2]))); A(g, 'sp.eye', dens=2.0)
    if roof: canopy(A, lod)
    elif L0:                                                                # left in the open boat: a paddle, a coil of rope, a bailer
        oar(A, (-46, -10, 11.0), (42, -5.5, 22.6), 24, 5.2, .9, 6, 'sp.pad', .3, 0, .8); [A(ring_tube(4.6 - .5 * i, 11.0 + 1.0 * i, .62, 12, 4, 'coir', 'sp.coil', c=(52, 8))) for i in range(3)]
    m.V[:, 1] = np.clip(m.V[:, 1], -31.4, 31.4); return m if raw else fitted(m, lod, ('sampan', roof), lambda l, r: sampan(l, roof, r), (-180, -31.4 if roof else -30, 2), (120, 31.4 if roof else 30, 56.9))


def canopy(A, lod):
    """the shelter: arched mats of twilled bamboo on bent ribs, held down by outer battens, tied; straw-fringed ends"""
    L0 = lod == 0; n = [12, 8, 6, 4][lod]; th = np.linspace(-.02, np.pi + .02, n + 1); arc = lambda x, r: np.stack([0 * th + x, r * np.cos(th), 22.6 + (r + 1.9) * np.clip(np.sin(th), 0, 1) ** .9], -1)
    for i, (x0, x1, r) in enumerate(((-60, -22, 30.6), (-29, 12, 31.05), (3, 40, 30.6)) if lod < 2 else ((-60, 40, 30.8),)):
        U = np.abs(np.linspace(-1, 1, n + 1)) * .985 + .006
        for s, d in ((1, 0), (-1, -.55)): P = np.stack([arc(x0, r + d), arc((x0 + x1) / 2, r + d) - np.outer(np.clip(np.sin(th), 0, 1) ** .5 * (np.sin(th) > .3), [0, 0, .35]), arc(x1, r + d)] if L0 else [arc(x0, r + d), arc(x1, r + d)], 0); u = np.array([x0, (x0 + x1) / 2, x1]) if L0 else np.array([x0, x1]); g = tgrid(P, 'tf_mat', np.stack(np.broadcast_arrays(u[:, None] / 50 + .37 * i, U[None]), -1), (0, 0, 1), 85); out(g, lambda q: s * (q - [0, 0, 30]) * [0, 1, 1]); A(g.recompute_normals(85))
        if L0:
            for x in (x0, x1): p = np.stack([arc(x, r), arc(x, r - .55)], 1); A(tgrid(p, 'tf_mat', [[(k * .2, .9), (k * .2, .92)] for k in range(n + 1)], (-1 if x == x0 else 1, 0, 0)))
    if lod < 3:
        for x in (-59, -26, 8, 39) if L0 else (-59, 39): p = arc(x, 29.1); g = geo.tube(p[::1 if L0 else 2], .95, [5, 3, 3][lod], '~tf_cane', frame(), caps=False); g.T = np.stack([g.T[:, 0] * .4, g.T[:, 1] * 2.6 + .1 * x], 1); A(g)
    if lod < 2:
        for k in (1, 3, 6, 9, 11) if L0 else (2, 4, 6): a = arc(-61.5, 31.9)[k]; b = arc(41.5, 31.9)[k]; A(cane(a, b, .7, 250 + k, 4 if L0 else 3, nodes=False, caps=(L0, L0)))
        if L0:
            for x in (-57, 37):
                for k in (1, 3, 6, 9, 11): c = arc(x, 31.9)[k]; A(lashing(c, (1, 0, 0), .95, 3, .7, 'coir', sides=5, name='sp.tie'))


KIT.add('pig_pen', pig_pen, 4); KIT.add('sampan', sampan, 4); KIT.add('sampan_open', lambda l: sampan(l, False), 4)
KIT.add('ox_cart', ox_cart, 4)
KIT.add('market_stall', market_stall, 4)
KIT.add('cook_fire', cook_fire, 3); KIT.add('drying_rack', drying_rack, 4); KIT.add('propaganda_board', propaganda_board, 4)
# ---------------------------------------------------------------- sectors
def sectored(sh):
    """charts made by halves() repeat round their axis: their noise is taken on a circle that closes after one sector, so no seam shows"""
    def f(ctx):
        k = K.cparam(ctx, 'sect', 1); q = k > 1
        if q.any(): P = ctx.P.copy(); r = np.hypot(P[q, 0], P[q, 1]) / k[q]; a = np.arctan2(P[q, 1], P[q, 0]) * k[q]; P[q, 0], P[q, 1] = r * np.cos(a), r * np.sin(a); ctx.P = P
        return sh(ctx)
    return f


for _k in list(SH): SH[_k] = sectored(SH[_k])

# LOD switch values (docs/OVERHAUL_5_LODS.md: x 14.4 u at 1080p)
THR = {None: [0, 60, 130, 280], 'rice_basket': [0, 45, 120], 'water_jar': [0, 45, 120], 'fish_trap': [0, 45, 120], 'punji_stakes': [0, 45, 120], 'cook_fire': [0, 55, 140], 'camo_net': [0, 90, 190, 400], 'bamboo_fence': [0, 70, 150, 300], 'bamboo_fence_64': [0, 60, 130, 280]}


def specs(old): return KIT.specs(old, THR)
