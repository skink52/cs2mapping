"""Village rebuilt (22 Dec 2026): thatched hooches, the camp's command shelter, the school, the well and the spirit shrine. Names, origins, bounds,
doorways and hulls are p_village.py's; its switch (MV_TV_VILLAGE=0) brings the old ones back. One atlas (tv_village) plus tiling materials:
tv_tiles (split-bamboo floor) and this module's own, which are mapped by height so that weather sits where it belongs:
  hu_wall 168 x 84 u woven panels, foot to wall plate   hu_daub 168 x 21 u mud skirt     hu_roof 128 u straw      hu_fringe 128 x 32 u straw butts (cut-out)
  hu_under 64 u roof from inside, laths and ties        hu_cane bamboo culm, 64 u        sc_wall 220 x 110 u school wall     sc_tin 128 x 135 u, eight sheets of corrugated iron
  hu_net 32 x 32 u fishing net, left half open mesh (cut-out), right half gathered
How a hooch is built here: bamboo posts, tie poles and rafters lashed with rattan; twill-woven panels bound at their seams, held by split battens
and closed by a corner culm; a mud-daub skirt; five courses of straw bundles a slope, each lapping the one below and ending in its own step at
the gable under trimmed verge straw; a saddle of folded straw on the ridge pinned with crossed pegs. Each hut has its own household. No CS2 stock texture is used.
AI-generated (Claude) for skink52. Not compiled, not seen in game.
"""
import numpy as np
import geo, mv_geo as MG, tv_kit as K, tv_shade as H, tv_tiles  # noqa: F401
from tv_kit import named, bevel_box, pole, culm, lashing, frame, rot, euler, hf_surface, Relief
from PIL import Image, ImageDraw
from noise import fbm, hash01, ridged, cells, smoothstep as ss_

SH = dict(stone=lambda c: well_stone(c), plaster=lambda c: lime_wash(c), red=lambda c: old_red(c), tile=lambda c: roof_tile(c), brass2=lambda c: lit_brass(c), wood=H.wood_old, dark=H.wood_dark, rope=lambda c: H.rope(c, H.c3(.40, .345, .245)), rattan=lambda c: lash_rattan(c), brass=H.brass, iron=lambda c: H.steel(c, 0.8), black=H.flat((0.035, 0.03, 0.028), 0.9),
          water=lambda c: dark_water(c), clay=lambda c: H.terracotta(c, H.c3(0.40, 0.27, 0.18), H.c3(0.26, 0.17, 0.115)), glaze=lambda c: glaze(c), incense=H.flat((0.50, 0.12, 0.09), 0.8), gold=lambda c: old_gold(c), map=lambda c: field_map(c), sheet=lambda c: fire_sheet(c), arch=lambda c: arch_face(c), front=lambda c: shrine_front(c), bowl=lambda c: bowl_brass(c),
          leaf=H.flat((0.24, 0.33, 0.13), 0.55, var=0.3), petal=H.flat((0.78, 0.40, 0.09), 0.8, var=0.25), fruit=H.flat((0.66, 0.36, 0.10), 0.55, var=0.25), cloth=lambda c: H.canvas(c, H.c3(0.36, 0.30, 0.25), H.c3(0.52, 0.45, 0.38), 0.5), mat=lambda c: matting(c), ash=H.flat((0.40, 0.385, 0.36), 0.95), cut=lambda c: cut_end(c), mortar=H.flat((0.135, 0.11, 0.08), 0.95, var=0.35, f=.5), lamp=lambda c: H.paint(c, H.c3(.165, .185, .15), H.c3(.27, .28, .22), .6, .5, .6), burlap=lambda c: sacking(c), shell=H.flat((0.17, 0.115, 0.07), 0.6, var=0.35), coil=lambda c: coil_end(c), leafhat=lambda c: leaf_hat(c), paper=lambda c: red_paper(c), glass=H.flat((0.42, 0.42, 0.37), 0.10, var=0.35),
          slats=lambda c: slats(c), lead=H.flat((0.20, 0.20, 0.195), 0.6, var=0.3), cork=H.flat((0.46, 0.335, 0.215), 0.9, var=0.35), grain=lambda c: grain(c), cloth2=lambda c: H.canvas(c, H.c3(0.115, 0.115, 0.125), H.c3(0.22, 0.215, 0.215), 0.5), porcelain=lambda c: porcelain(c))
c3_ = H.c3
KIT = K.Kit('tv_village', 2048, SH)


# ---------------------------------------------------------------- tiling materials of this module (mapped by height, so weather sits where it belongs)
def nz(h, w, fu, fv, o, seed, gain=0.5):
    """periodic value noise, h x w px, fu x fv lattice cells: zero mean, unit deviation (mv_tiles.tnoise for oblong pictures)"""
    from scipy import ndimage
    r = np.random.RandomState(seed); out = np.zeros((h, w), np.float32); a = 1.0
    for k in range(o):
        gu, gv = max(1, int(fu * 2 ** k)), max(1, int(fv * 2 ** k))
        if gu > w or gv > h: break
        out += a * ndimage.zoom(r.rand(gv, gu).astype(np.float32), (h / gv, w / gu), order=3 if gu < w and gv < h else 1, mode='grid-wrap', grid_mode=True)[:h, :w]; a *= gain
    out -= out.mean(); return out / (out.std() + 1e-9)


def _px(col, t): return np.asarray(col, np.float32) * np.asarray(t, np.float32)[..., None]
def _mx(a, b, t): t = np.clip(t, 0, 1)[..., None]; return a * (1 - t) + np.asarray(b, np.float32) * t


WALL_U, WALL_V = 168.0, 84.0
def t_wall(h=1024, w=2048):
    """woven bamboo wall, picture top = wall plate, bottom = floor: unbroken 2/2 twill of 0.7-u strips in panels 42 u wide, neighbours woven the
    other way round and bound by a split culm; strips lie close, only a thin shadow between them; the foot splashed with laterite and gone dark,
    the head smoke-brown under the eave, rain-grey between; a few strips patched in later"""
    from scipy import ndimage
    nu, nv = 240, 120; r = np.random.RandomState(12); y, x = np.mgrid[0:h, 0:w].astype(np.float32); X, H = x / w * WALL_U, 1 - y / h; x = x / w * nu; y = y / h * nv; wob = .10 * nz(h, w, 24, 3, 2, 15); wo2 = .10 * nz(h, w, 6, 12, 2, 11); i, j = np.floor(x + wob).astype(int) % nu, np.floor(y + wo2).astype(int) % nv; u, v = (x + wob) % 1 - .5, (y + wo2) % 1 - .5
    pan = np.floor(x / 60).astype(int) % 4; dr = np.where(pan % 2 == 0, 1, -1); q = (i + dr * j) % 4; over = q < 2; arc = lambda s: .26 * np.cos(np.pi * s / 2)                    # each strip arches over the two it covers
    hw, hf = r.uniform(.455, .495, nu), r.uniform(.455, .495, (nv, 4)); fa, fb = nz(h, w, 900, 8, 2, 13), nz(h, w, 16, 480, 2, 14); mw, mf = np.abs(u) < hw[i], np.abs(v) < hf[j, pan]; dome = lambda s: .13 * (1 - (s / .48) ** 2)
    zw = np.where(mw, .42 + np.where(over, arc(np.where(dr > 0, v, -v) + q - .5), -.30) + dome(u), 0); zf = np.where(mf, .42 + np.where(over, -.30, arc(u + q - 2.5)) + dome(v), 0); z = np.maximum(zw, zf); f = zw >= zf; fib = np.where(f, fa, fb)
    tw, tf = r.normal(1.02, .045, (nu, 5)), r.normal(.98, .045, (nv, 13)); t = np.where(f, tw[i, ((j + 7 * i) // 34) % 5], tf[j, ((i + 11 * j) // 44) % 13]); new = np.where(f, r.rand(nu, 3)[i, j // 40] < .025, r.rand(nv, 4)[j, pan] < .025); old = np.where(f, r.rand(nu, 4)[i, j // 30] < .05, r.rand(nv, 8)[j, i // 30] < .05); t = np.where(new, t * 1.13, np.where(old, t * .86, t))
    big, mid, run = nz(h, w, 4, 2, 5, 16), nz(h, w, 16, 8, 4, 17), nz(h, w, 90, 2, 4, 18); age = np.clip(.55 + .22 * big + .12 * mid + .10 * run + .14 * r.normal(0, 1, 4)[pan] + .5 * (1 - np.clip(H / .5, 0, 1)) - .25 * ss_(.72, .95, H), 0, 1)
    c = _mx(np.array([.545, .445, .28]) * np.ones((h, w, 1), np.float32), (.41, .37, .295), age) * (t * (1 + .035 * fib))[..., None]
    nod = np.where(f, np.abs(((y + 7.3 * i) % 22.0) - 11), np.abs(((x + 5.1 * j) % 22.0) - 11)); nd = np.exp(-(nod / .16) ** 2); c = c * (1 - .22 * nd)[..., None]
    c = _mx(c, (.24, .185, .125), .50 * ss_(.84, 1.0, H + .02 * mid) + .45 * ss_(.7, 2.2, run + .5 * mid) * ss_(.2, .5, H)); foot = ss_(.36, .10, H + .035 * mid + .03 * run); c = _mx(c, (.30, .195, .13), .62 * foot); c = _mx(c, (.175, .165, .10), .5 * ss_(.2, 1.4, mid + .4 * big) * foot)
    c = np.where((z <= 0)[..., None], c * .58, c); s = np.abs((X + 21) % 42 - 21); bd = s < 1.15; rn = np.sqrt(np.clip(1 - (s / 1.15) ** 2, 0, 1)); V = (1 - H) * WALL_V; bn = np.exp(-(((V + 7 * np.floor((X + 21) / 42)) % 16.8 - 8.4) / .22) ** 2)
    c = np.where(bd[..., None], _px((.43, .375, .28), (.72 + .3 * rn) * (1 - .3 * bn) * (.95 + .05 * fa)) * (1 - .35 * foot[..., None]), c); z = np.where(bd, 1.0 + .75 * rn + .12 * bn, z); tb = .5 + .5 * np.cos((V % 21 - 10.5) * 7 + ((X + 21) % 42 - 21) * .8)
    tie = (np.abs(V % 21 - 10.5) < 1.1) & (s < 1.45); c = np.where(tie[..., None], _px((.315, .235, .15), .6 + .45 * tb), c); z = np.where(tie, 1.95 + .2 * tb, z)
    b = ndimage.gaussian_filter(z, 5, mode='wrap'); ao = np.clip(1 - .95 * np.clip(b - z, 0, 1), .35, 1)
    return dict(color=np.clip(c * (.50 + .50 * ao)[..., None], 0, 1), rough=np.clip(.76 + .05 * fib + .12 * foot, 0, 1), height=.42 * ndimage.gaussian_filter(z, .7, mode='wrap') + .010 * fib + .03 * nd, ao=ao, d=w / WALL_U, strength=.95)


def t_roof(h=2048, w=2048):
    """old rice-straw roof, 128 x 128 u: tv_tiles' straw laid in hand-wide bundles that slipped, sun-grey on the crowns, rotten brown and
    mossy where water sits"""
    from scipy import ndimage
    o = tv_tiles.thatch(); c = np.tile(o['color'], (2, 2, 1)); z = np.tile(o['height'], (2, 2)); r = np.random.RandomState(31); y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    wob = 20 * nz(h, w, 3, 2, 2, 32) + 7 * nz(h, w, 24, 5, 2, 37); e = np.cumsum(r.uniform(.6, 1.5, 17)); e = np.concatenate([[0], e / e[-1] * w]); X = (x + wob) % w; k = np.clip(np.searchsorted(e, X.ravel(), 'right').reshape(h, w) - 1, 0, 16); wd = (e[1:] - e[:-1])[k]; f = (X - e[k]) / wd; dome = np.sqrt(np.clip(4 * f * (1 - f), 0, 1)); ton = r.normal(1, .07, (17, 3))[k, (y // 700).astype(int) % 3]
    big, mid, fine = nz(h, w, 2, 2, 5, 33), nz(h, w, 9, 5, 5, 34), nz(h, w, 60, 7, 3, 35); ton = ndimage.gaussian_filter(ton, (40, 2), mode='wrap'); lum = .94 * ton * (.74 + .26 * dome) * (1 + .06 * mid + .05 * fine)
    c = c * lum[..., None]; g = c.mean(2, keepdims=True); c = _mx(c, g * np.array([1.05, 1.0, .90]), .45 * ss_(-.4, 1.4, big) * dome + .15) * 1.04; c = _mx(c, g * np.array([.86, .66, .44]), .75 * ss_(.3, 1.6, -big + .5 * mid) * (1 - .45 * dome)); m = ss_(.9, 2.4, mid * .7 + .7 * nz(h, w, 3, 3, 4, 36) - .45 * dome + .40 * fine)
    c = _mx(c, _px((.33, .34, .185), .35 + 1.3 * g[..., 0]), .62 * m); return dict(color=np.clip(c, 0, 1), rough=np.clip(.90 - .06 * m, 0, 1), height=z + .55 * dome + .10 * mid + .2 * m, ao=np.clip(np.tile(o['ao'], (2, 2)) * (.62 + .38 * dome), 0, 1), d=w / 128.0, strength=.75)


def t_fringe(h=512, w=2048):
    """128 x 32 u of straw butts in the shades of hu_roof. v 0 - .2: single stalks begin, so a card laid over a slope has no hard upper edge;
    .2 - .4 closed (cards that hang from something start at v .22); below that clumps of uneven length with cut, sun-bleached ends"""
    from scipy import ndimage
    r = np.random.RandomState(71); cl = nz(1, w, 34, 1, 4, 72)[0]; cs = nz(1, w, 7, 1, 2, 73)[0]; im = [Image.new('RGB', (w, h)), Image.new('L', (w, h), 0), Image.new('L', (w, h), 0)]; D = [ImageDraw.Draw(i) for i in im]; N = 9000
    for i in range(N):
        t = i / N; x = r.uniform(0, w); k = int(x) % w; e = h * np.clip(.72 + .075 * cl[k] + .04 * cs[k] + r.normal(0, .10), .42, .985); y0 = h * (.02 + .20 * r.beta(1.6, 1.6)) + h * .25 * (r.rand() < .3); a = r.normal(0, .055) + .035 * cs[(k + 200) % w]; b = r.normal(0, 7); q = int(r.randint(2, 4)); c = tv_tiles.STRAW[r.randint(6)] * r.uniform(.76, 1.14) * (.62 + .38 * t)
        P = [(x, y0), (x + b, (y0 + e) / 2), (x + a * (e - y0), e)]
        for o in (-w, 0, w):
            g = [(u + o, v) for u, v in P]
            if max(u for u, _ in g) < -6 or min(u for u, _ in g) > w + 6: continue
            D[0].line(g, tuple(int(255 * min(1, j)) for j in c), q); D[1].line(g, int(60 + 195 * t), q); D[2].line(g, 255, q)
    c, z, m = [np.asarray(i, np.float32) / 255 for i in im]; m = m.copy(); m[int(.21 * h):int(.40 * h)] = 1; y = np.linspace(0, 1, h)[:, None]; bg = ndimage.gaussian_filter(np.where(z[..., None] > 0, c, 0), (6, 6, 0), mode='wrap') / np.maximum(ndimage.gaussian_filter((z > 0).astype(np.float32), 6, mode='wrap'), .05)[..., None]; far = ndimage.gaussian_filter(np.where(z[..., None] > 0, c, 0), (60, 25, 0), mode='wrap') / np.maximum(ndimage.gaussian_filter((z > 0).astype(np.float32), (60, 25), mode='wrap'), .02)[..., None]; near = np.clip(ndimage.gaussian_filter((z > 0).astype(np.float32), 6, mode='wrap') * 8, 0, 1)[..., None]; c = np.where(z[..., None] > 0, c, np.where(m[..., None] > 0, bg * .8, bg * near + far * (1 - near)))                # no dark halo in the mips
    big, mid = nz(h, w, 5, 1, 4, 74), nz(h, w, 26, 2, 4, 75); g = c.mean(2, keepdims=True); c = _mx(c, g * np.array([1.05, 1., .9]), .30 * ss_(-.4, 1.4, big) + .15); c = _mx(c, g * np.array([.86, .66, .44]), .55 * ss_(.2, 1.7, -big + .5 * mid)); st = nz(h, w, 90, 2, 3, 76); c = c * (.93 + .06 * mid + .09 * st - .18 * ss_(.7, 1.9, -st + .4 * mid))[..., None]; c = c * (1 - .20 * ss_(.45, .8, y + .06 * mid) * (1 - .6 * ss_(.8, .97, y)))[..., None]
    sh = ndimage.gaussian_filter(z, 5, mode='wrap'); ao = np.where(m > 0, np.clip(1 - 1.2 * np.clip(sh - z, 0, 1), .4, 1), 1); return dict(color=np.clip(c * (.60 + .40 * ao)[..., None], 0, 1), rough=np.full((h, w), .92, np.float32), height=np.where(m > 0, .5 * z, .3) + .15 * mid + .25 * st, ao=ao, alpha=(m > 0).astype(np.float32), d=w / 128.0, strength=.75)


def t_under(n=1024, S=64.0):
    """the same roof from inside: split-bamboo laths a hand and a half apart, each bundle tied to them, all of it smoked brown; laths run along u"""
    from scipy import ndimage
    o = tv_tiles.thatch(); g = o['color'].mean(2, keepdims=True); c = g * np.array([.92, .72, .47]) * (.80 + .10 * nz(n, n, 3, 3, 4, 41)[..., None]); z = .6 * o['height']; y, x = np.mgrid[0:n, 0:n].astype(np.float32); U, V = x / n * S, y / n * S; P = S / 6; r = np.random.RandomState(42)
    j = np.floor(V / P).astype(int) % 6; q = V % P - P / 2 + .28 * nz(n, n, 3, 6, 2, 43); w = r.uniform(.75, 1.05, 6)[j]; la = np.abs(q) < w; pr = np.sqrt(np.clip(1 - (q / w) ** 2, 0, 1)); fib = nz(n, n, 5, 300, 3, 44); nd = np.exp(-((((U + r.uniform(0, 16, 6)[j]) % 16) - 8) / .22) ** 2)
    lc = _px((.40, .315, .195), r.uniform(.75, 1.15, 6)[j] * (.62 + .42 * pr) * (.95 + .06 * fib) * (1 - .3 * nd)); sh = np.exp(-np.clip(np.abs(q) - w, 0, 9) / 1.0) * (~la); c = np.where(la[..., None], lc, c * (1 - .62 * sh)[..., None]); z = np.where(la, 1.1 + .55 * pr + .1 * nd, z)
    a = (U + 3.7 * j) % 10.667 - 5.33; tie = (np.abs(a) < .55) & (np.abs(q) < 1.5); tb = .5 + .5 * np.cos((a * .9 + q * .25) * 9); c = np.where(tie[..., None], _px((.30, .215, .125), .55 + .5 * tb), c); z = np.where(tie, 1.75 + .15 * tb, z); b = ndimage.gaussian_filter(z, 7, mode='wrap'); ao = np.clip(1 - .55 * np.clip(b - z, 0, 1.4), .3, 1)
    return dict(color=np.clip(c, 0, 1), rough=np.full((n, n), .9, np.float32), height=.55 * z, ao=ao, d=n / S, strength=.8)


DAUB_V = 21.0
def t_daub(h=256, w=2048):
    """mud, chopped straw and dung smeared over the wall foot by hand, 168 x 21 u, top = the upper edge: overlapping palm strokes, a net of
    shrinkage cracks with lost flakes, pale dry crown, dark wet splashed foot"""
    from scipy import ndimage
    y, x = np.mgrid[0:h, 0:w].astype(np.float32); H = 1 - y / h; n = nz(h, w, 12, 2, 5, 51); s = nz(h, w, 30, 5, 3, 52); st = np.maximum(nz(h, w, 26, 16, 3, 53), nz(h, w, 40, 10, 3, 58)) - .55; f = nz(h, w, 256, 32, 3, 54)
    r = np.random.RandomState(55); p = np.stack([r.uniform(0, w, 700), r.uniform(-10, h + 10, 700)], 1); pp = np.concatenate([p, p + [w, 0], p - [w, 0]])
    from scipy.spatial import cKDTree
    wx = x + 3.5 * nz(h, w, 90, 12, 3, 56); wy = y + 3.5 * nz(h, w, 90, 12, 3, 57); D, I = cKDTree(pp).query(np.stack([wx.ravel(), wy.ravel()], 1), k=2); e = (D[:, 1] - D[:, 0]).reshape(h, w); I = I[:, 0].reshape(h, w) % 700; cr = ss_(2.6, .3, e) * ss_(-.7, .5, n + .3 * s + .8 * (H - .45)); fl = (r.rand(700) < .035)[I] & (e > 1.5) & (H > .2)
    c = _mx(_px((.44, .36, .26), 1 + .07 * n + .10 * st + .05 * f), (.375, .29, .20), .8 * ss_(-.4, 1.4, s)); c = _mx(c, (.55, .465, .345), .55 * ss_(.55, 1.0, H + .10 * n)); wet = ss_(.60, .05, H + .05 * n + .03 * s); c = _mx(c, (.215, .155, .105), .8 * wet); c = _mx(c, (.175, .19, .095), .55 * wet * ss_(.2, 1.3, s + .3 * f)); c = np.where(fl[..., None], c * [.66, .60, .55], c); c = c * (1 - .5 * cr)[..., None]
    sx = r.uniform(0, w, 900); sy = r.uniform(0, h, 900); im = Image.new('L', (w, h), 0); dd = ImageDraw.Draw(im)
    for q in range(900): t = r.uniform(0, 3.14); l = r.uniform(5, 15); dd.line([(sx[q], sy[q]), (sx[q] + l * np.cos(t), sy[q] + l * np.sin(t))], int(r.uniform(90, 255)), 1)
    S_ = np.asarray(im, np.float32) / 255 * (1 - .7 * wet); c = _mx(c, (.62, .53, .35), .7 * S_); z = .30 * n + .16 * st + .10 * s + .05 * f - .55 * cr - .45 * fl + .10 * S_; ao = np.clip(1 - .5 * cr - .2 * fl, .3, 1)
    return dict(color=np.clip(c, 0, 1), rough=np.clip(.93 - .35 * wet, 0, 1), height=ndimage.gaussian_filter(z, .6, mode='wrap') * .8, ao=ao, d=w / WALL_U, strength=.9)


def t_cane(h=1024, w=512):
    """bamboo culm that has stood two or three seasons: straw brown gone grey, each internode its own shade, smoke and hand grease, scars at the
    nodes (rings where tv_kit.culm puts them: v 8 + 16 k u of 64)"""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32); r = np.random.RandomState(61); fib, f2, bl, fk = nz(h, w, 64, 2, 4, 62), nz(h, w, 128, 8, 2, 63), nz(h, w, 3, 4, 5, 64), nz(h, w, 40, 80, 3, 65); V = (y / h * 4 + .014 * np.sin(2 * np.pi * x / w)) % 4; s = (V % 1 - .5) * 16; k = np.floor(V - .5).astype(int) % 4
    rg = np.exp(-(s / .6) ** 2); gr = np.exp(-((s - .95) / .20) ** 2); wax = np.exp(-np.clip(s - 1.1, 0, 99) / 1.6) * (s > 1.1); c = np.array([[.50, .41, .26], [.455, .395, .285], [.53, .445, .285], [.42, .35, .235]], np.float32)[k] * (1 + .055 * fib + .025 * f2)[..., None]; c = _mx(c, (.40, .375, .32), .65 * ss_(-.2, 1.3, bl)); c = _mx(c, (.24, .18, .115), .5 * ss_(.4, 1.7, -bl + .3 * fib)); c = _mx(c, (.61, .58, .48), .55 * wax * (.75 + .25 * f2))
    c = _mx(c, (.27, .225, .165), .75 * gr) * (1 + .05 * rg)[..., None]; sp = ss_(1.7, 2.4, fk + .3 * bl); c = _mx(c, (.18, .145, .10), .38 * sp); return dict(color=np.clip(c, 0, 1), rough=np.clip(.56 + .12 * ss_(0, 1.5, bl) + .2 * gr, 0, 1), height=.04 * fib + .012 * f2 + .30 * rg - .13 * gr, ao=np.clip(1 - .25 * gr, 0, 1), d=w / 20.0, strength=.8)


def t_net(h=512, w=1024):
    """fishing net, 32 x 32 u, bark-dyed cotton gone pale: left half one layer of open mesh (cut-out), right half the gathered bulk, layer behind
    layer closing to brown dark; the meshes hang long, their lines wander"""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32); X, Y = x / w * 32, y / h * 32; hw = w // 2; U = X % 16; tl = lambda *a: np.tile(nz(h, hw, *a), (1, 2)); w1, w2, f, cr = tl(4, 4, 3, 101), tl(5, 3, 3, 102), tl(64, 64, 2, 103), tl(9, 1, 3, 104)
    def lay(nu, nv, a, r, o=0.):
        p = U / 16 * nu + o + a * w1; q = Y / 32 * nv + a * w2; k = 1 / np.hypot(nu / 16, nv / 32); d1, d2 = np.abs((p + q) % 1 - .5) * k, np.abs((p - q) % 1 - .5) * k; d = np.minimum(d1, d2); kn = np.hypot(d1, d2) < r * 2.3; return np.where(kn, r * .2, d) / r
    d = lay(9, 12, .16, .125); one = d < 1; c = _px((.47, .40, .285), (.62 + .38 * np.sqrt(np.clip(1 - d * d, 0, 1))) * (1 + .10 * f)); z = np.where(one, 1., 0.); a = one.astype(np.float32); c = np.where(one[..., None], c, np.array((.36, .305, .215), np.float32))
    D = _px((.105, .082, .055), 1 + .2 * f); zz = 0 * z
    for i, (nu, nv, lum) in enumerate(((20, 11, .42), (17, 13, .62), (14, 10, 1.0))): e = lay(nu, nv, .30, .12, i * .37); D = np.where((e < 1)[..., None], _px((.45, .38, .265), lum * (.65 + .35 * np.sqrt(np.clip(1 - e * e, 0, 1))) * (1 + .12 * f + .16 * cr)), D); zz = np.where(e < 1, .3 + .35 * i, zz)
    s = X >= 16; return dict(color=np.clip(np.where(s[..., None], D, c), 0, 1), rough=np.full((h, w), .93, np.float32), height=np.where(s, zz, z) * .25, ao=np.where(s, .75 + .25 * (zz > .5), 1.).astype(np.float32), alpha=np.where(s, 1., a), d=w / 32.0, strength=.8)


for _k, _f in (('hu_wall', t_wall), ('hu_roof', t_roof), ('hu_under', t_under), ('hu_daub', t_daub), ('hu_cane', t_cane)): K.tile(_k, _f)
K.tile('hu_fringe', t_fringe, alpha=True, backfaces=True); K.tile('hu_net', t_net, alpha=True, backfaces=True)


SCH_U, SCH_V = 220.0, 110.0
def t_school(h=1024, w=2048):
    """school wall, 220 x 110 u, top = eave, bottom = ground: ochre lime wash gone patchy and pale over cement render, a bare cement dado to
    knee height, algae hanging from the eave and rising in the foot, laterite splash; the render has burst off to the brick near one end; a few
    settlement cracks and pock marks of splinters"""
    from scipy import ndimage
    r = np.random.RandomState(81); y, x = np.mgrid[0:h, 0:w].astype(np.float32); X, Z = x / w * SCH_U, (1 - y / h) * SCH_V; big, mid, f, g = nz(h, w, 5, 3, 5, 82), nz(h, w, 18, 9, 5, 83), nz(h, w, 80, 40, 4, 84), nz(h, w, 512, 256, 2, 85); st, s2, trow = nz(h, w, 70, 1, 4, 86), nz(h, w, 14, 1, 3, 87), nz(h, w, 14, 34, 3, 88)
    sand = nz(h, w, 900, 450, 1, 89); c = _mx(_px((.60, .51, .355), 1 + .035 * mid + .03 * f + .035 * g + .03 * sand), (.625, .575, .465), ss_(-.3, 1.5, big + .5 * mid)); c = c * (1 + .025 * trow)[..., None]; thin = ss_(.5, 1.5, mid + .5 * f - .4 * big); c = _mx(c, _px((.50, .455, .37), 1 + .05 * g), .75 * thin); chip = ss_(1.30, 1.45, mid * .8 + .55 * f + .35 * ss_(60, 20, Z)); c = _mx(c, _px((.40, .375, .325), 1 + .05 * g), chip)
    da = ss_(.4, -.4, Z - 29.5 - .5 * f - .35 * mid); c = _mx(c, _px((.375, .355, .31), 1 + .07 * mid + .04 * g), da); ln = np.exp(-((Z - 29.6 - .4 * f) / .5) ** 2); c = c * (1 - .22 * ln)[..., None]
    q = np.hypot(((X - 14 + SCH_U / 2) % SCH_U - SCH_U / 2) / 24, (Z - 22) / 17); q2 = np.hypot((X - 150) / 9, (Z - 44) / 6); br = np.maximum(ss_(1.06, .98, q + .16 * mid + .07 * f), ss_(1.05, .97, q2 + .2 * mid + .07 * f)); ed = np.maximum(ss_(1.34, 1.26, q + .20 * mid + .09 * f), ss_(1.45, 1.35, q2 + .25 * mid + .09 * f))
    row = np.floor(Z / 2.75); bu = X / (SCH_U / 26) + .5 * (row % 2); jd = np.minimum(np.minimum(Z / 2.75 % 1, 1 - Z / 2.75 % 1) * 2.75, np.minimum(bu % 1, 1 - bu % 1) * 8.46); jt = ss_(.32, .12, jd + .05 * f); ton = r.rand(64, 64)[row.astype(int) % 64, np.floor(bu).astype(int) % 26]; bc = _px((.395, .268, .205), .70 + .5 * ton + .06 * f); bc = _mx(bc, (.335, .305, .255), jt); c = _mx(c, _px((.415, .385, .33), 1 + .06 * g), ed); c = np.where((br > .5)[..., None], bc, c)
    crk = np.zeros((h, w), np.float32); im = Image.new('L', (w, h), 0); D = ImageDraw.Draw(im)
    for sx, sz, dx, n_ in ((36, 34, .9, 60), (118, 108, -.25, 44), (182, 62, .5, 40), (150, 50, -.8, 26)):
        p = [(sx * w / SCH_U, (1 - sz / SCH_V) * h)]
        for _ in range(n_): p.append((p[-1][0] + (dx + r.normal(0, .9)) * 7, p[-1][1] + (8 if sz > 100 else -7) * r.uniform(.3, 1.3)))
        for a, b in zip(p[:-1], p[1:]): D.line([a, b], 255, int(r.randint(1, 4)))
    crk = ndimage.gaussian_filter(np.asarray(im, np.float32) / 255, .7) * (br < .5); pk = np.zeros((h, w), np.float32); ph = np.zeros((h, w), np.float32)
    for i in range(17):
        a, b, e = (r.normal(96, 13), r.normal(66, 9), r.uniform(.5, 1.5)) if i < 11 else (r.uniform(0, SCH_U), r.uniform(20, 100), r.uniform(.4, .9)); u = np.hypot(X - a + .5 * mid, (Z - b) * r.uniform(.8, 1.3)) / e + .30 * f; pk = np.maximum(pk, ss_(2.1, 1.7, u)); ph = np.maximum(ph, ss_(1.25, .7, u))
    c = _mx(c, (.44, .415, .36), pk * (br < .5)); c = _mx(c, (.30, .27, .22), ph * .8); c = c * (1 - .55 * crk)[..., None]; al = np.clip(np.exp(-(SCH_V - Z) / 11) * (.45 + .5 * st) + .55 * ss_(.9, 2.2, st + .5 * s2) * ss_(20, 95, Z) + ss_(8, 0, Z - 3 * mid) * .55 + .35 * ss_(.4, 1.6, mid + s2) * da, 0, 1); c = _mx(c, (.125, .125, .10), .66 * al)
    sp = ss_(26, 2, Z + 3.5 * mid + 2 * f + 2 * big); c = _mx(c, (.33, .22, .145), .55 * sp); c = _mx(c, (.17, .185, .085), .45 * ss_(7, 0, Z - 2 * mid) * ss_(-.4, .9, f + mid)); z = -.45 * ed - .85 * (br > .5) - .35 * jt * (br > .5) + .10 * f * (br > .5) - .10 * chip - .06 * thin + .10 * da * 0 + .05 * mid + .03 * f + .022 * g + .018 * sand + .02 * trow - .9 * ph - .2 * pk - .35 * crk + .12 * ln * 0
    return dict(color=np.clip(c, 0, 1), rough=np.clip(.92 - .10 * al, 0, 1), height=ndimage.gaussian_filter(z, .7, mode='wrap'), ao=np.clip(1 - .35 * ed * (br < .5) * ss_(.3, .9, ed) * 0 - .4 * jt * (br > .5) - .5 * ph - .4 * crk, .3, 1), d=w / SCH_U, strength=.9)


TIN_P, TIN_V = 4.0, 67.5
def tin_wave(u): return .72 * np.sin(2 * np.pi * np.asarray(u) / TIN_P)
def t_tin(h=2048, w=2048):
    """corrugated roofing: eight sheets of 32 x 67.5 u, four across and two down, each with its own history, so that a roof can deal them out at
    random: zinc gone dull and dirty, rust starting at the side laps, the nails and the cut edges and running down the valleys, black algae
    where the sheet stays wet; one is far gone, one a later replacement that has lost its shine too"""
    r = np.random.RandomState(91); y, x = np.mgrid[0:h, 0:w].astype(np.float32); U, V = x / w * 128, y / h * TIN_V * 2; k = np.floor(U / 32).astype(int) % 4 + 4 * (np.floor(V / TIN_V).astype(int) % 2); V = V % TIN_V; uu = U % 32; big, mid, f, g = nz(h, w, 9, 8, 5, 92), nz(h, w, 32, 22, 4, 93), nz(h, w, 160, 120, 4, 94), nz(h, w, 512, 512, 2, 95); run, r2 = nz(h, w, 128, 4, 4, 96), nz(h, w, 36, 3, 3, 97); wv = tin_wave(U) / .72
    base = np.array([[.35, .355, .345], [.30, .30, .285], [.34, .33, .305], [.375, .38, .37], [.325, .33, .32], [.36, .35, .325], [.31, .315, .31], [.345, .345, .33]], np.float32)[k]; c = base * (1 + .05 * big + .03 * f + .03 * g + .05 * wv)[..., None]; c = _mx(c, (.42, .42, .395), .30 * ss_(.5, 1.7, mid - .3 * big))
    am = np.array([.60, 1.45, .80, .22, .95, .70, 1.15, .45], np.float32)[k]; lap = np.minimum(uu, 32 - uu); nail = np.zeros((h, w), np.float32); tail = np.zeros((h, w), np.float32)
    for vn in (5.0, 35.0, 62.5):
        a = np.abs(((U - 1.0) % 8) - 4); rad = np.hypot(a, V - vn); nail = np.maximum(nail, ss_(.62, .42, rad)); dv = (V - vn) % TIN_V; tail = np.maximum(tail, np.exp(-(a / (.45 + .022 * dv)) ** 2) * np.exp(-dv / 20) * (dv > 0) * (.5 + .7 * ss_(-1, 1, r2)))
    ru = am * (.62 * ss_(TIN_V - 13, TIN_V, V + 4 * mid) + .30 * ss_(7, 0, V + 2 * mid) + .55 * ss_(3.4, .3, lap + .5 * f) + .60 * tail + .42 * ss_(.3, 1.7, run + .4 * r2) * ss_(5, 50, V + 8 * mid) + .22 * ss_(.4, 1.7, big) * ss_(12, 2, lap + 2 * mid) - .10 * wv * 1.2 + .03) + .10 * f * am; ra = ss_(.30, .80, ru); c = _mx(c, _mx(_px((.325, .20, .13), 1 + .10 * f + .06 * g), (.205, .13, .095), ss_(-.2, 1.3, mid + .5 * f)), .90 * ra); c = _mx(c, (.40, .265, .16), .35 * ra * ss_(.6, 1.6, f - .3 * mid))
    dirt = ss_(-.2, -.95, wv) * (.40 + .25 * ss_(-.5, 1.5, big)); c = _mx(c, (.155, .135, .105), dirt); st = .50 * tail * (1 - ra) + .40 * ss_(.5, 1.8, run - .3 * r2) * (1 - ra); c = _mx(c, (.17, .155, .125), st); al = ss_(.2, 1.3, .8 * mid + .5 * run + 1.1 * ss_(TIN_V - 24, TIN_V, V) - .9 * wv * .3 - .35) * ss_(TIN_V - 40, TIN_V - 4, V + 7 * mid); c = _mx(c, (.105, .11, .08), .62 * al)
    ls = np.exp(-((uu - .35) / .22) ** 2); c = c * (1 - .55 * ls)[..., None]; c = _mx(c, (.15, .10, .07), nail * .8); le = ss_(TIN_V - .5, TIN_V, V); c = c * (1 - .5 * le)[..., None]
    z = tin_wave(U) + .16 * (uu < 3.0) * ss_(.2, .5, uu) + .22 * nail + .02 * f * ra + .05 * big; return dict(color=np.clip(c, 0, 1), rough=np.clip(.52 + .34 * ra + .12 * dirt + .2 * al + .04 * f, 0, 1), height=z, ao=np.clip(1 - .28 * ss_(0, -1, wv) - .35 * ls, .3, 1), d=w / 128.0, strength=.85)


K.tile('sc_wall', t_school); K.tile('sc_tin', t_tin, backfaces=True)


# ---------------------------------------------------------------- shaders of this module
def glaze(ctx):
    """brown-glazed stoneware: thick dark glaze that ran in tongues over a bare fired foot, combed bands on the shoulder"""
    z = ctx.T[:, 1]; a = ctx.T[:, 0] * 2 * np.pi; n = H.n3(ctx, 0.12, 4, 211); dr = fbm(np.cos(a) * 2.6, np.sin(a) * 2.6, 0.0, 3, seed=212); g = K.smoothstep(0.22, 0.245, z + 0.10 * dr); pool = g * K.smoothstep(0.34, 0.25, z + 0.10 * dr); run = H.n3(ctx, 0.9, 3, 213, sz=0.06)
    gl = H.mix(H.c3(0.115, 0.062, 0.036), H.c3(0.32, 0.175, 0.075), np.clip(0.55 * n + 0.6 * run - 0.15, 0, 1)); gl = H.mix(gl, H.c3(0.055, 0.032, 0.022), pool * 0.7); body = H.mix(H.c3(0.48, 0.335, 0.235), H.c3(0.36, 0.25, 0.18), n); col = H.mix(body, gl, g); ch = K.smoothstep(0.5, 0.8, ctx.edge) * K.smoothstep(0.5, 0.7, H.n3(ctx, 0.5, 3, 214)); col = H.mix(col, body, ch)
    b = np.cos((z - 0.60) * 260) * ((z > 0.585) & (z < 0.655)); col, r, d = H.weather_low(ctx, col, 0.80 - 0.58 * g * (1 - ch), 5.0, 0.7)
    return dict(color=np.clip(col * (0.6 + 0.4 * ctx.ao)[:, None], 0, 1), rough=np.clip(r, 0.12, 1), metal=np.zeros(ctx.n), height=0.07 * b + 0.10 * g + 0.08 * pool + 0.03 * run)


def matting(ctx):
    """sedge sleeping mat: fine ribs, two dyed bands near each end"""
    u, v = ctx.S[:, 0], ctx.S[:, 1]; r = np.abs(np.sin(v * 7.5)); w = np.cos(u * 2.2) * 0.5 + 0.5; e = np.minimum(ctx.T[:, 0], 1 - ctx.T[:, 0]); col = H.mix(H.c3(0.56, 0.47, 0.29), H.c3(0.43, 0.13, 0.085), ((e > 0.06) & (e < 0.10)) * 0.8 + ((e > 0.12) & (e < 0.135)) * 0.8) * (0.72 + 0.3 * r + 0.06 * w)[:, None] * (0.75 + 0.45 * H.n3(ctx, 0.12, 4, 221))[:, None]
    return dict(color=np.clip(col * (0.6 + 0.4 * ctx.ao)[:, None], 0, 1), rough=np.full(ctx.n, 0.85), metal=np.zeros(ctx.n), height=0.05 * r + 0.02 * w)


def porcelain(ctx):
    """cheap blue-and-white ware: a brushed ring and quick strokes"""
    v = ctx.T[:, 1]; a = ctx.T[:, 0] * 14; b = np.maximum(K.smoothstep(0.02, 0.008, np.abs(v - 0.78)), K.smoothstep(0.35, 0.2, np.abs((a % 1) - 0.5)) * (np.abs(v - 0.6) < 0.09)); col = H.mix(H.c3(0.72, 0.72, 0.66), H.c3(0.12, 0.17, 0.33), b * 0.85) * (0.6 + 0.4 * ctx.ao)[:, None]
    return dict(color=col * (0.85 + 0.2 * H.n3(ctx, 0.8, 3, 231))[:, None], rough=np.full(ctx.n, 0.25), metal=np.zeros(ctx.n), height=0 * v)


def cut_end(ctx):
    """sawn end of a bamboo culm: pale wall, the hollow dark"""
    q = ctx.T - .5; r = np.hypot(q[:, 0], q[:, 1]) * 2; w = ss_(.60, .68, r); c = H.mix(H.c3(.05, .038, .027), H.c3(.13, .10, .065), ss_(.25, .62, r) * (q[:, 1] < 0)); c = H.mix(c, H.c3(.53, .445, .30), w); c = H.mix(c, H.c3(.36, .30, .19), ss_(.86, .93, r)); c = c * (.84 + .3 * H.n3(ctx, 3., 3, 241))[:, None]; return dict(color=c * (.6 + .4 * ctx.ao)[:, None], rough=np.full(ctx.n, .85), metal=np.zeros(ctx.n), height=.25 * w)


def coil_end(ctx):
    """end of a rolled mat: its turns"""
    x, y = ctx.T[:, 0] - .5, ctx.T[:, 1] - .5; r = np.hypot(x, y) * 2; f = (r * 5 + np.arctan2(y, x) / 6.283) % 1; b = ss_(.15, .4, f) * ss_(1.0, .75, f); c = H.mix(H.c3(.07, .055, .04), H.c3(.47, .385, .25), b); return dict(color=c * (.55 + .45 * ctx.ao)[:, None], rough=np.full(ctx.n, .9), metal=np.zeros(ctx.n), height=.2 * b)


def field_map(ctx):
    """a contour map on its board under acetate: hills, a river, paddy land, the grid; the fire plan drawn on in grease pencil; no names"""
    u, v = ctx.S[:, 0], ctx.S[:, 1]; T = ctx.T; w = np.array([[c['w'], c['h']] for c in ctx.chart_info])[ctx.chart]; f = (np.minimum(w[:, 0], w[:, 1]) > 8) & (ctx.N[:, 0] > .5); h = fbm(u * .11, v * .11, 3.1, 4, seed=431) * 5; k = np.abs((h * 2.6) % 1 - .5); q = v - 9 - 3.2 * np.sin(u * .24) - 1.5 * np.sin(u * .61 + 1); c = H.mix(H.c3(.66, .63, .50), H.c3(.47, .55, .36), ss_(-.2, .5, h) * .8); c = H.mix(c, H.c3(.50, .36, .22), ss_(.44, .49, k) * .75 * ss_(-.6, -.1, h)); c = H.mix(c, H.c3(.36, .47, .52), ss_(.75, .45, np.abs(q)))
    g = np.minimum(np.abs(u % 3.75 - 1.9), np.abs(v % 3.75 - 1.9)); c = H.mix(c, H.c3(.13, .13, .12), .6 * ss_(.10, .04, g)); r = np.abs(np.hypot(u - 19, v - 14) - 2.6); l = np.abs((v - 5) - (u - 7) * .72) / 1.23; c = H.mix(c, H.c3(.55, .10, .07), .9 * ss_(.24, .12, r)); c = H.mix(c, H.c3(.11, .17, .42), .9 * ss_(.20, .10, l) * (u > 7) * (u < 16.6)); c = c * (.86 + .2 * H.n3(ctx, .35, 3, 432))[:, None]; e = np.minimum(np.minimum(T[:, 0], 1 - T[:, 0]) * w[:, 0], np.minimum(T[:, 1], 1 - T[:, 1]) * w[:, 1]); b = f & (e > .7)
    c = np.where(b[:, None], c, H.c3(.30, .225, .145) * (.85 + .3 * H.n3(ctx, .8, 3, 433))[:, None]); return dict(color=np.clip(c * (.6 + .4 * ctx.ao)[:, None], 0, 1), rough=np.where(b, .22, .8), metal=np.zeros(ctx.n), height=np.where(b, .10, 0.))


def fire_sheet(ctx):
    """typed forms on a clip board: lines of grey, a ruled table"""
    u, v = ctx.T[:, 0], ctx.T[:, 1]; f = ctx.N[:, 0] > .5; b = f & (u > .06) & (u < .94) & (v > .03) & (v < .92); ln = (np.abs((v * 26) % 1 - .5) < .17) & (hash01(np.floor(v * 26).astype(int), np.floor(u * 9).astype(int)) > .3) & (u > .14) & (u < .86) & (v < .84); c = np.where(ln[:, None], H.c3(.36, .36, .36), H.c3(.66, .64, .55)); cl = f & (np.abs(u - .5) < .16) & (v > .90); c = np.where(b[:, None], c, H.c3(.29, .215, .14)); c = np.where(cl[:, None], H.c3(.42, .42, .40), c); return dict(color=c * (.6 + .4 * ctx.ao)[:, None], rough=np.full(ctx.n, .8), metal=np.zeros(ctx.n), height=.05 * b + .2 * cl)


def slats(ctx):
    """fish trap: thin bamboo slats along the chart's v, dark between them, bound by four rings of rattan"""
    u, v = ctx.S[:, 0], ctx.T[:, 1]; q = np.abs((u / .95) % 1 - .5); g = ss_(.40, .47, q); s = hash01(np.floor(u / .95).astype(int), 6); b = np.abs((v * 4 + .02 * np.cos(ctx.T[:, 0] * 6.28)) % 1 - .5) > .455; c = H.mix(H.c3(.47, .385, .245), H.c3(.36, .31, .225), .7 * s + .4 * (H.n3(ctx, .4, 3, 246) - .4)) * (1 - .82 * g)[:, None]; c = np.where(b[:, None], H.c3(.30, .215, .13) * (.8 + .3 * np.cos(u * 9))[:, None], c)
    return dict(color=np.clip(c * (.6 + .4 * ctx.ao)[:, None], 0, 1), rough=np.full(ctx.n, .8), metal=np.zeros(ctx.n), height=np.where(b, .30, .22 * (1 - g)))


def grain(ctx):
    """unhusked rice in a basket, and maize on the cob"""
    n, f = H.n3(ctx, .5, 3, 247), H.n3(ctx, 5., 2, 248); c = H.mix(H.c3(.52, .41, .20), H.c3(.40, .30, .15), n) * (.55 + .85 * f)[:, None]; return dict(color=np.clip(c * (.55 + .45 * ctx.ao)[:, None], 0, 1), rough=np.full(ctx.n, .85), metal=np.zeros(ctx.n), height=.18 * f)


def lash_rattan(ctx):
    """split rattan turned round a joint; one chart serves every joint, so its own shade is kept light"""
    ctx.ao = np.maximum(ctx.ao, .78); return dict(H.rope(ctx, H.c3(.36, .275, .17)), ao=ctx.ao)


def sacking(ctx):
    """jute sack: coarse weave, seams, dust; no print"""
    u, v = ctx.S[:, 0], ctx.S[:, 1]; w = .5 + .25 * np.cos(u * 9) + .25 * np.cos(v * 9); n, f = H.n3(ctx, .16, 4, 271), H.n3(ctx, 1.2, 3, 272); fo = ridged(ctx.P[:, 0] * .16, ctx.P[:, 1] * .16, ctx.P[:, 2] * .2, 3, seed=273); c = H.mix(H.c3(.52, .425, .295), H.c3(.40, .32, .215), ss_(.3, .75, n)) * (.74 + .26 * w + .10 * (f - .5) + .14 * (fo - .5))[:, None]; c = H.mix(c, H.c3(.13, .10, .07), .7 * ctx.cav); return dict(color=np.clip(c * (.55 + .45 * ctx.ao)[:, None], 0, 1), rough=np.full(ctx.n, .94), metal=np.zeros(ctx.n), height=.05 * w + .22 * fo)


def leaf_hat(ctx):
    """conical hat: palm leaves radiating over bamboo hoops, stitched, sweat and sun darkened round the peak"""
    a, v = ctx.T[:, 0], ctx.T[:, 1]; q = a * 26; f = np.abs(q % 1 - .5); s = H.hash01(np.floor(q).astype(int), 3); h = ss_(.42, .5, np.abs((v * 9) % 1 - .5)); c = H.mix(H.c3(.60, .535, .37), H.c3(.47, .39, .25), .7 * s + .3 * H.n3(ctx, .4, 3, 251)) * (1 - .3 * ss_(.40, .5, f) - .16 * h)[:, None]; c = H.mix(c, H.c3(.30, .22, .135), ss_(.72, 1., v) * .6)
    return dict(color=c * (.6 + .4 * ctx.ao)[:, None], rough=np.full(ctx.n, .7), metal=np.zeros(ctx.n), height=.05 * h - .06 * ss_(.4, .5, f))


def red_paper(ctx):
    """a new-year wish on red paper, faded, its border and ornament in old gold (no lettering). Chart parameter pat: 0 a square with a
    cross-shaped ornament, 1 a hanging strip with a row of blossoms, 2 a round one"""
    u, v = ctx.T[:, 0], ctx.T[:, 1]; w, h = np.array([[c['w'], c['h']] for c in ctx.chart_info])[ctx.chart].T; e = np.minimum(np.minimum(u, 1 - u) * w, np.minimum(v, 1 - v) * h); p = K.cparam(ctx, 'pat'); b = (e > .5) & (e < .5 + .035 * np.minimum(w, h)); X, Y = (u - .5) * w, (v - .5) * h; d = np.abs(X) + np.abs(Y); o = (np.abs(d - 4.2) < .32) | (np.abs(d - 3.0) < .2) | (d < 1.2)
    y1 = (Y + h / 2) % 4.4 - 2.2; r1 = np.hypot(X, y1); o = np.where(p == 1, (np.abs(r1 - 1.25 - .22 * np.cos(8 * np.arctan2(y1, X))) < .2) | (r1 < .45) | ((np.abs(X) < .16) & (r1 > 1.6)), np.where(p == 2, (np.abs(np.hypot(X, Y) - 4.4) < .3) | (np.hypot(X, Y) < 1.8 + .9 * np.cos(8 * np.arctan2(Y, X))), o)); n = H.n3(ctx, .3, 4, 261); c = H.mix(H.c3(.36, .10, .07), H.c3(.46, .25, .185), ss_(.4, .8, n)); c = H.mix(c, H.c3(.60, .47, .22), (b | o) * (.55 + .4 * n)); return dict(color=c * (.6 + .4 * ctx.ao)[:, None], rough=np.full(ctx.n, .85), metal=np.zeros(ctx.n), height=0 * u)


def well_stone(ctx):
    """field stone of a village well: grey-brown, each stone its own; moss kept to where water stays. Chart parameters: moss 0..1 (how shaded
    and wet the place is), worn 0..1 (hands, buckets and ropes polish it), wet 0..1 (inside: black, slick, a green water line)"""
    lt = K.cparam(ctx, 'light'); ctx.ao = np.maximum(ctx.ao, lt); ctx.cav = ctx.cav * (1 - lt)                                              # light: a joint filled with earth, not a slot into the dark
    P = ctx.P; mo, wo, we = K.cparam(ctx, 'moss', .3), K.cparam(ctx, 'worn'), K.cparam(ctx, 'wet'); fr = K.cparam(ctx, 'far'); big, mid, f, g = H.n3(ctx, .05, 4, 301), H.n3(ctx, .24, 5, 302), H.n3(ctx, .9, 4, 303), H.n3(ctx, 3.4, 3, 304); st = np.array([float(p.get('tone', .5)) for p in ctx.parts])[ctx.part]; h0 = K.hf_of(ctx)
    if fr.any():                                                         # the whole ring as one picture: each stone's own shade and moss, laid out by side and course like _shade() does near by, and the depth of the joints as shade
        q = _ring_id(ctx.T[:, 0], ctx.T[:, 1]); jo = ss_(-.10, -.95, h0) * fr; st = np.where(fr > 0, hash01(q, 5), st); mo = np.where(fr > 0, np.clip(_shade(ctx.T[:, 0] * 2 * np.pi) * (1 - .10 * (q // 20)) + .55 * (q < 20) - .10 + .4 * (hash01(q, 9) - .5), .05, 1), mo); ctx.ao = np.where(fr > 0, np.clip(.60 + .25 * (hash01(q, 2) - .5) - .55 * jo, .05, 1), ctx.ao)
    c = H.mix(H.c3(.40, .375, .325), H.c3(.305, .30, .275), ss_(.35, .7, mid * .5 + st * .5)); c = H.mix(c, H.c3(.43, .345, .26), .55 * ss_(.55, .75, H.n3(ctx, .12, 4, 305))) * (.80 + .26 * g + .14 * (f - .5) + .22 * (st - .5))[:, None]; pit = ss_(.66, .82, f) * ss_(.35, .7, mid) * np.clip(1 - 1.4 * wo, 0, 1); fl = ss_(.61, .66, H.n3(ctx, .16, 5, 306)) * np.clip(1 - 1.4 * wo, 0, 1); c = c * (1 - .38 * pit - .08 * fl)[:, None]
    cav = np.clip(ctx.cav * 1.1 + .5 * (1 - ctx.ao), 0, 1); cav = np.maximum(cav, .95 * ss_(-.35, -1.0, h0)); c = H.mix(c, H.c3(.115, .095, .07), .75 * np.clip(cav, 0, 1)); c = H.mix(c, c * 1.28 + .015, .5 * ctx.edge * (1 - .6 * mo)); up = np.clip(ctx.N[:, 2], 0, 1); z = P[:, 2]
    li = ss_(.62, .70, H.n3(ctx, .45, 4, 307)) * ss_(.45, .7, big) * (1 - mo) * (1 - we); c = H.mix(c, H.c3(.50, .50, .44) * (.85 + .3 * g)[:, None], .45 * li)                                     # grey lichen on the dry faces
    m = mo * (.85 * ss_(.38, .66, mid) + .30 * np.clip(ctx.N[:, 2] + .2, 0, 1) * (1 - wo) + .9 * cav + .35 * np.clip(1 - z / 9, 0, 1)) + .30 * cav; m = ss_(.34, .66, m + .60 * (f - .5) + .45 * (g - .5)); c = H.mix(c, H.mix(H.c3(.115, .13, .058), H.c3(.255, .27, .115), .25 + 1.6 * (g - .35) * (.4 + f)), .9 * m)
    sl = ss_(.5, .75, H.n3(ctx, .5, 4, 308, sz=.03)); c = c * (1 - .28 * sl * (1 - up) * (1 - .6 * wo))[:, None]; c = H.mix(c, c * c3_(.78, .72, .64), .5 * wo); wl = np.exp(-((z - 17.5 - 2 * (mid - .5)) / 2.2) ** 2); dp = we * ss_(33, 24, z + 5 * (sl - .5)); c = c * (1 - .62 * dp)[:, None]; c = H.mix(c, H.c3(.085, .105, .045), we * wl * .8); c = H.mix(c, H.c3(.42, .40, .34), we * .35 * ss_(.72, .85, sl) * (z > 20))
    ro = .90 - .34 * wo * (1 - .5 * f) - .62 * dp + .06 * m * (1 - dp); c = c * (1 - .72 * jo)[:, None] if fr.any() else c; return dict(ao=ctx.ao, color=np.clip(c * (.55 + .45 * ctx.ao)[:, None], 0, 1), rough=np.clip(ro, .14, 1), metal=np.zeros(ctx.n), height=h0 - .20 * pit - .14 * fl + .05 * g * (1 - .6 * wo) + .10 * (f - .5) * (1 - .7 * wo) + .16 * m * (.4 + g))


def dark_water(ctx):
    """black still water, green where the light still reaches at the edge: a scum line along the stones, a broken skin of dust, a few leaves blown to the rim"""
    x, y = ctx.P[:, 0], ctx.P[:, 1]; r = np.hypot(x, y); n, f, g = H.n3(ctx, .12, 4, 345), H.n3(ctx, .9, 4, 346), H.n3(ctx, 3., 2, 347); c = H.mix(H.c3(.010, .017, .014), H.c3(.040, .056, .034), ss_(12, 29, r + 8 * (n - .5))); d = ss_(.60, .78, n + .22 * ss_(18, 29, r) + .25 * (f - .5)); c = H.mix(c, H.c3(.115, .125, .07), .38 * d)
    sc = ss_(27.2, 28.9, r + 2.6 * (n - .5) + 1.2 * (f - .5)); c = H.mix(c, H.c3(.20, .20, .105) * (.6 + .8 * g)[:, None], .75 * sc); lf = np.zeros(ctx.n); lc = np.zeros((ctx.n, 3), np.float32); q = np.random.RandomState(11)
    for i in range(13):
        a, l, t, k = q.uniform(0, 6.28), q.uniform(1.1, 2.3), q.uniform(0, 6.28), 29 - 15 * q.rand() ** 2.2; dx, dy = x - k * np.cos(a), y - k * np.sin(a); u, v = (dx * np.cos(t) + dy * np.sin(t)) / l, (-dx * np.sin(t) + dy * np.cos(t)) / (l * .42); s = (np.abs(u) < 1) & (np.abs(v) < np.clip(1 - u * u, 0, 1)); lf = np.maximum(lf, s); lc[s] = H.mix(H.c3(.36, .26, .11), H.c3(.20, .22, .08), np.array(q.rand())) * (1 - .35 * (np.abs(v[s]) < .10))[:, None] * (.8 + .4 * f[s])[:, None]
    c = np.where(lf[:, None] > 0, lc, c); return dict(color=c, rough=np.clip(.05 + .16 * d + .35 * sc + .6 * lf, 0, 1), metal=np.zeros(ctx.n), height=.10 * lf + .03 * sc)


def old_red(ctx):
    """oxblood paint on timber, decades old: chalked and pinkish where the sun falls, worn to grey wood at arrises, foot and along the grain,
    smoked black towards the top of the niche"""
    o = wood_grey(ctx); m = H.n3(ctx, .30, 5, 311); g = fbm(ctx.L[:, 0] * .10, ctx.L[:, 1] * 2.2, ctx.L[:, 2] * 2.2, 3, seed=312); z = ctx.P[:, 2]; inn = ss_(13.1, 12.6, np.abs(ctx.P[:, 1])) * (ctx.P[:, 0] < 16.5) * (ctx.P[:, 0] > -15.7); sun = 1 - inn
    p = ss_(.60, .50, m + .20 * g + .34 * ctx.edge + .16 * ss_(58, 49, z) * sun - .12 * inn); c = H.mix(H.c3(.235, .092, .070), H.c3(.36, .225, .185), sun * ss_(.32, .72, H.n3(ctx, .11, 4, 313) + .15 * g)) * (.86 + .28 * (g * .5 + .5))[:, None]; c = H.mix(c, H.c3(.115, .055, .042), .8 * ctx.cav); c = H.mix(c, H.c3(.085, .062, .05), inn * .38 * ss_(66, 86, z + 6 * (m - .5))); c = c * (1 + 1.15 * inn)[:, None]
    run = ss_(.55, .8, H.n3(ctx, .8, 3, 314, sz=.04)) * sun; c = c * (1 - .30 * run)[:, None]; o['color'] = H.mix(o['color'], np.clip(c * (.55 + .45 * ctx.ao)[:, None], 0, 1), .94 * p); o['rough'] = o['rough'] * (1 - p) + (.66 + .14 * sun) * p; o['height'] = o['height'] * (1 - .5 * p) + .035 * p; return o


def _spandrel():
    r = Relief(8.4, 9.4, 14); r.scroll(5.6, 5.9, 2.1, 1.5, 250, .42, .5); r.stroke([(4.9, 3.9), (6.2, 2.2), (7.0, .4)], .36, .4, r1=.18); r.leaf(3.6, 6.4, 3.0, 1.5, 165, .4); r.leaf(6.4, 3.4, 2.6, 1.3, 215, .35); r.blob(7.5, 8.4, .5, .5, .4); r.weather(.35, 5, .2); return r.get()
SPAN = _spandrel()


def arch_face(ctx):
    """front boards of the shrine: a beaded moulding follows the arch, a scroll with leaves fills each corner, the gilt on both nearly gone"""
    o = old_red(ctx); y, z = np.abs(ctx.P[:, 1]), ctx.P[:, 2]; q = np.clip(y / 10.4, 0, 1); d = np.where(y < 10.4, (z - 78.5 + 9.5 * q ** 2.2) / np.sqrt(1 + (2.01 * q ** 1.2) ** 2), y - 10.4); d = np.where(z < 60, y - 10.4, d); f = np.abs(ctx.N[:, 0]) > .7; h = np.where(f, .34 * np.clip(1 - ((d - .95) / .42) ** 2, 0, 1) ** .5, 0)
    u, v = (y - 3.8) / 8.4, (z - 71.0) / 9.4; s = f & (u > 0) & (u < 1) & (v > 0) & (v < 1) & (d > 1.5); h[s] = np.maximum(h[s], SPAN(u[s], v[s])); g = ss_(.10, .30, h + .10 * (H.n3(ctx, 1.2, 3, 316) - .5)) * ss_(.66, .46, H.n3(ctx, .35, 4, 317)); o['color'] = H.mix(o['color'], H.c3(.52, .40, .19) * (.55 + .45 * ctx.ao)[:, None], .85 * g); lo = ss_(.16, .0, h) * (ss_(.0, .05, h) + s * .35); o['color'] = o['color'] * (1 - .35 * lo)[:, None]; o['height'] = o['height'] + h; o['rough'] = o['rough'] - .1 * g; return o


def shrine_front(ctx):
    """the whole front as one picture for the far LODs: sill, arch with the dark niche behind it, gilt fascia"""
    ctx.ao = np.full(ctx.n, .8, np.float32); ctx.cav = ctx.cav * 0; o = arch_face(ctx); y, z = np.abs(ctx.P[:, 1]), ctx.P[:, 2]; n = (y < 10.4) & (z > 51.6) & (z < 78.5 - 9.5 * np.clip(y / 10.4, 0, 1) ** 2.2); c = H.mix(H.c3(.105, .055, .045), H.c3(.055, .036, .03), ss_(60, 80, z)); tb = (y < 3.6) & (z < 68.5) & (z > 55.4); c = np.where(tb[:, None], H.c3(.26, .19, .10), c); o['color'] = np.where(n[:, None], c, o['color']); o['height'] = np.where(n, -.4, o['height']); fa = z > 80.2
    o['color'] = np.where(fa[:, None], H.mix(H.c3(.20, .085, .06), H.c3(.50, .385, .18), (.5 + .5 * np.cos(ctx.P[:, 1] * 1.7)) * .55 + .35 * (np.abs(z - 82) > 1.35)), o['color']); return o


def lit_brass(ctx):
    """the candlesticks in the niche: kept bright by hands, no baked shade on top of the niche's own"""
    ctx.ao = np.maximum(ctx.ao, .85); return dict(H.brass(ctx), ao=ctx.ao)


def bowl_brass(ctx):
    """cast brass of an incense bowl, rubbed by hands, brown and green in the grain of the casting"""
    f, m, g = H.n3(ctx, 2.6, 4, 141), H.n3(ctx, .5, 3, 142), H.n3(ctx, 7., 2, 143); z = ctx.T[:, 1]; c = H.mix(H.c3(.50, .375, .165), H.c3(.285, .215, .11), np.clip(ss_(.35, .75, f) * .7 + .5 * (m - .4), 0, 1)) * (.88 + .24 * g)[:, None]; c = H.mix(c, H.c3(.20, .29, .225), np.clip(ctx.cav * .6 + .3 * ss_(.62, .8, f), 0, 1)); c = H.mix(c, H.c3(.62, .48, .23), .6 * ctx.edge); return dict(color=c * (.6 + .4 * ctx.ao)[:, None], rough=.36 + .3 * f, metal=np.full(ctx.n, .75), height=.02 * f + .012 * g + .06 * np.cos(np.clip((z - .42) * 60, -3.14, 3.14)))


def wood_grey(ctx): return H.wood(ctx, fresh=H.c3(.34, .27, .195), grey=H.c3(.36, .34, .30), age=.85, mud=.5)


LEDGES = (48.0, 41.0, 9.0, 5.0)      # undersides water drips from (shrine, z)
def lime_wash(ctx):
    """many coats of lime wash on rendered brick, the last one cream gone grey over an older ochre one: thin where rain runs, rubbed at the
    arrises, black algae hanging from every ledge, red earth splashed up the plinth; render broken off only at a few corners"""
    P = ctx.P; z = P[:, 2]; up = np.clip(ctx.N[:, 2], 0, 1); m, f, g = H.n3(ctx, .12, 5, 321), H.n3(ctx, .8, 4, 322), H.n3(ctx, 3., 3, 323); a = (P[:, 0] + 1.7 * P[:, 1]); st = fbm(a * .55, z * .018, 0., 4, seed=324) * .5 + .5; s2 = fbm(a * .16, z * .01, 5., 3, seed=325) * .5 + .5
    c = H.mix(H.c3(.60, .565, .475), H.c3(.505, .465, .375), ss_(.3, .75, H.n3(ctx, .07, 4, 326))) * (.94 + .10 * (f - .5) + .06 * (g - .5))[:, None]; thin = ss_(.50, .66, m + .10 * (f - .5) + .12 * ctx.edge + .10 * (st - .5)); c = H.mix(c, H.c3(.52, .405, .235) * (.9 + .2 * f)[:, None], .62 * thin); bare = ss_(.70, .74, m + .05 * (f - .5) + .30 * ctx.edge * ss_(.45, .7, H.n3(ctx, .22, 3, 327))); c = H.mix(c, H.c3(.36, .335, .29) * (.8 + .4 * g)[:, None], bare)
    d = np.full(ctx.n, 99.0)
    for l in LEDGES: d = np.where(z < l - .05, np.minimum(d, l - z), d)
    al = np.clip(np.exp(-d / 5.5) * (.35 + 1.1 * st) + .55 * ss_(.55, .8, st) * ss_(.4, .7, s2), 0, 1) * (1 - up); c = H.mix(c, H.c3(.135, .135, .11), .72 * ss_(.18, .85, al)); top = up * ss_(.35, .7, m + .3 * (f - .5)); c = H.mix(c, H.c3(.25, .235, .175), .6 * top); mo = np.clip(ctx.cav * .9 + up * .5 * ss_(.55, .8, f) + np.clip(1 - z / 7, 0, 1) * .5, 0, 1) * ss_(.38, .62, m * .5 + f * .5); c = H.mix(c, H.c3(.175, .185, .09), .6 * mo)
    foot = ss_(15, 1, z + 9 * (f - .5) + 5 * (m - .5)); c = H.mix(c, H.c3(.345, .235, .155), .60 * foot); ck = ss_(.945, .985, ridged(P[:, 0] * .06, P[:, 1] * .06, P[:, 2] * .06, 3, seed=328)); c = c * (1 - .45 * ck)[:, None]; c = H.mix(c, c * .5, .6 * ctx.cav); c = c * (1 - .64 * ss_(-.06, -.34, K.hf_of(ctx)))[:, None]
    return dict(color=np.clip(c * (.58 + .42 * ctx.ao)[:, None], 0, 1), rough=np.clip(.92 - .08 * al, 0, 1), metal=np.zeros(ctx.n), height=K.hf_of(ctx) - .05 * thin - .16 * bare - .08 * ck + .025 * f + .012 * g + .05 * mo)


def roof_tile(ctx):
    """old fired tiles: brick red gone brown, each run its own shade, black algae in the troughs and at the butts, a little moss, lime at the ridge"""
    sd = np.array([float(p.get('tone', .5)) for p in ctx.parts])[ctx.part]; f, m, g = H.n3(ctx, .8, 4, 331), H.n3(ctx, .16, 5, 332), H.n3(ctx, 3., 2, 333); c = H.mix(H.c3(.395, .24, .165), H.c3(.245, .165, .125), np.clip(.8 * f + 1.1 * (sd - .5), 0, 1)) * (.88 + .24 * g)[:, None]; c = H.mix(c, H.c3(.445, .325, .24), .5 * ctx.edge); al = np.clip(ss_(.40, .68, m + .3 * (f - .5)) * .85 + .8 * ctx.cav, 0, 1); c = H.mix(c, H.c3(.095, .088, .07), .72 * al); mo = ss_(.60, .75, m * .6 + f * .4 + .25 * ctx.cav - .1); c = H.mix(c, H.c3(.18, .195, .09), .6 * mo)
    return dict(color=np.clip(c * (.55 + .45 * ctx.ao)[:, None], 0, 1), rough=np.clip(.86 + .06 * mo, 0, 1), metal=np.zeros(ctx.n), height=K.hf_of(ctx) + .035 * f + .10 * mo)


def old_gold(ctx):
    """gilt over red lacquer rubbed through on the high places, grime in the ground"""
    ctx.ao = np.maximum(ctx.ao, K.cparam(ctx, 'light')); h = K.hf_of(ctx); n, f = H.n3(ctx, .4, 4, 341), H.n3(ctx, 1.6, 3, 342); q = ss_(.03, .28, h + .12 * (n - .5) + .12 * K.cparam(ctx, 'light')); c = H.mix(H.c3(.22, .08, .055), H.c3(.60, .455, .20) * (.75 + .5 * f)[:, None], q * ss_(.72, .45, n) * .9); c = H.mix(c, H.c3(.09, .065, .045), .7 * ctx.cav); return dict(color=np.clip(c * (.55 + .45 * ctx.ao)[:, None], 0, 1), rough=.62 - .12 * q, metal=.35 * q, height=h + .02 * f, ao=ctx.ao)


# ---------------------------------------------------------------- bamboo, straw, woven panels
def cane(p0, p1, r, seed=0, sides=6, ends=(False, False), nodes=False, **k):
    """a pole of aged bamboo (tile hu_cane); ends: which sawn ends can be seen: pale wall, dark hollow"""
    m = culm(p0, p1, r, seed, sides, nodes=nodes, caps=False, **k); m.T[:, 1] = m.T[:, 1] / 2 + 0.5 * (int(abs(seed)) % 2)
    for c in m.charts: c['mat'] = '~hu_cane'
    n = len(m.V) // (sides + 1)
    if n > 2 and not (nodes or k.get('sag') or k.get('bow')):            # a straight pole needs no rings between its ends
        q = np.arange(len(m.V)).reshape(sides + 1, n)[:, [0, -1]].ravel(); m.V, m.N, m.T = m.V[q], m.N[q], m.T[q]; i = np.arange(sides) * 2; F = np.concatenate([np.stack([i, i + 2, i + 3], 1), np.stack([i, i + 3, i + 1], 1)]); s = np.cross(m.V[F[:, 1]] - m.V[F[:, 0]], m.V[F[:, 2]] - m.V[F[:, 0]]); m.F = F if (s * m.N[F[:, 0]]).sum() > 0 else F[:, ::-1]; m.FC = np.zeros(len(F), np.int64); m.FP = np.zeros(len(F), np.int64); n = 2
    V = m.V.reshape(sides + 1, n, 3); d = V[0, -1] - V[0, 0]; d = d / np.linalg.norm(d)
    for j, s in ((0, -1), (n - 1, 1)):
        if ends[j > 0]: m.add(named(geo.disk(V[:-1, j].mean(0), V[:-1, j], d * s, 'cut', frame()), 'hu.cut'))
    return m


def wrap(c, axis, r, w=3.0, sides=6, mat='rattan', name='hu.lash', turns=4, bumps=0):
    """rattan or rope turned round a joint: one bulged band, the turns are in the height map; bumps: so many turns stand out in the outline too"""
    c = np.asarray(c, float); a = np.asarray(axis, float); a = a / np.linalg.norm(a) * w / 2
    if not bumps: return named(geo.tube([c - a, c, c + a], [r * 0.98, r * 1.16, r * 0.98], sides=sides, mat=mat, part=frame(o=c), caps=False), name, turns=turns)
    t = np.linspace(-1, 1, 2 * bumps + 1); return named(geo.tube([c + a * q for q in t], [r * (1.20 if i % 2 else 1.02) for i in range(len(t))], sides=sides, mat=mat, part=frame(o=c), caps=False), name + 'b', turns=bumps * 2)


def tgrid(P, key, UV, face, angle=75.0, up=0.0):
    """grid with tile coordinates UV (image v down), wound toward `face`; up: normals leaned to the sky so straw cards shade as one mass"""
    m = geo.surface(np.asarray(P, float), '~' + key, frame()); m.T = np.asarray(UV, float).reshape(-1, 2)
    if (m.face_normals() @ np.asarray(face, float)).sum() < 0: m.F = m.F[:, ::-1]
    m.recompute_normals(angle=angle)
    if up: m.N = m.N * (1 - up) + np.array([0, 0, up]); m.N /= np.linalg.norm(m.N, axis=1, keepdims=True)
    return m


def tri3(a, b, c, key, uv, face, up=0.0):
    """one tile-mapped triangle"""
    m = tgrid([[a, b], [c, c]], key, [[uv[0], uv[1]], [uv[2], uv[2]]], face, up=up); q = np.linalg.norm(np.cross(m.V[m.F[:, 1]] - m.V[m.F[:, 0]], m.V[m.F[:, 2]] - m.V[m.F[:, 0]]), axis=1) > 1e-6; m.F, m.FC, m.FP = m.F[q], m.FC[q], m.FP[q]; return m


def fringe_strip(p0s, down, depth, face, u0=0.0, v0=0.22):
    """straw ends hanging from the points p0s along `down` (one vector, or one per point); depth a number or one per point"""
    p = np.asarray(p0s, float); n = len(p); d = np.broadcast_to(np.asarray(down, float), (n, 3)); d = d / np.linalg.norm(d, axis=1, keepdims=True); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]); P = np.stack([p, p + d * np.broadcast_to(np.asarray(depth, float), (n,))[:, None]], 1)
    return tgrid(P, 'hu_fringe', np.stack([np.stack([u0 + L / 128.0, 0 * L + v0], 1), np.stack([u0 + L / 128.0, 0 * L + 0.99], 1)], 1), face, up=0.35)


def straw_roof(L, W, ridge_z, eave_z, seed, lod, overhang=22.0, droop=3.5, rafters=6, nu0=13):
    """an old straw roof. Five courses of bundles a slope, each lapping the one below, their butts slipped and rotted to an uneven edge; the
    eave hangs over by its own weight; the butts of every course hang over a shadowed step, and it ends in its own step at the gable. Inside: laths and ties (tile hu_under) on rafters
    and purlins. A saddle of folded straw on the ridge under two poles, pinned by crossed pegs. The outer face is the old roof's within 2 u"""
    m = geo.Mesh(); span = W / 2 + overhang; rise = ridge_z - eave_z; sl = float(np.hypot(span, rise)); Lr = L + 2 * overhang; C = [5, 5, 3, 1][lod]; nu = [nu0, 7, 4, 2][lod]; rng = np.random.RandomState(seed); L0 = lod == 0; sd = seed % 97; v3 = lambda *a: np.array(a, float)
    xs = np.linspace(-Lr / 2, Lr / 2, nu + 1); xs[1:-1] += rng.uniform(-.3, .3, nu - 1) * Lr / nu; x0 = xs; dr = lambda x: -droop * np.clip(1 - (2 * np.asarray(x) / Lr) ** 2, 0, 1) + 1.1 * fbm(np.asarray(x) * .03, seed * .7, 0., 2, seed=sd); cl = (sl - 12.0) / C
    for s in (-1, 1):
        dn = np.array([0, s * span, -rise]) / sl; nr = np.array([0, s * rise, span]) / sl; pt = lambda x, d, h: np.stack([x, 0 * x, ridge_z + dr(x)], -1) + dn * np.asarray(d)[..., None] + nr * np.asarray(h)[..., None]; verge = {}
        for c in range(C):
            xs = np.concatenate([[x0[0] - .16 * c], x0[1:-1], [x0[-1] + .16 * c]])                                                    # lower courses stand out a little at the gables
            q = c / max(C - 1, 1) if C > 1 else 0.6; d0, d1 = max(0.0, c * cl - 9.0), (c + 1) * cl; h1 = 8.2 + 8.3 * q; h0 = 4.6 if not c else h1 - 7.6; last = c == C - 1; o = rng.rand(2)
            rag = 5.0 * fbm(xs * 0.05, c * 1.7 + s, 0.3, 2, seed=sd + c) + (3.6 * fbm(xs * 0.21, c * 3.1 + s, 1.3, 2, seed=sd + 7 + c) if L0 else 0) - 0.8; lump = (1.0 + 1.1 * q) * fbm(xs * 0.06, c * 2.3 + s * 5, 1.0, 3, seed=(sd + 13 + c) % 97)
            f = [0, 0.55, 1.0] if lod < 2 else [0, 1.0]; hh = [h0, h1 - (1.4 if not c else 3.2), h1] if lod < 2 else [h0, h1]; i1 = len(f) - 1; sag = v3(0, 0, 2.4) * last; v = np.array([d0 + (d1 - d0) * a for a in f])
            P = np.stack([pt(xs, np.full_like(xs, d0 + (d1 - d0) * a) + rag * (a > .8), np.full_like(xs, b) + lump * (0.25 + 0.75 * a)) - sag * (a > .8) for a, b in zip(f, hh)], 1); E = P[:, i1]; D = pt(xs, np.full_like(xs, sl - 5.2), np.full_like(xs, -0.6))
            uvr = lambda v: np.stack(np.broadcast_arrays((xs / 128.0)[:, None] + o[0], np.asarray(v)[None] / 128.0 + o[1]), -1)
            P0 = P[:, 0] if not c else P0
            if lod == 3:                                                 # one sheet that turns down to the lowest straw of the eave, lit like the slope; the gable closes it
                D = D - [0, 0, 9.0]; m.add(tgrid(np.concatenate([P, D[:, None]], 1), 'hu_roof', uvr([*v, v[-1] + 22]), nr, 80, up=.45))
                for g, j in ((-1, 0), (1, -1)): R = pt(xs[[j]], np.zeros(1), np.full(1, -.5))[0]; m.add(tgrid([[R, P[j, 0]], [D[j], E[j]]], 'hu_roof', [[(.05, .1), (.12, .1)], [(.05, .1 + sl / 128), (.17, .1 + sl / 128)]], (g, 0, 0), up=.6))
                break
            m.add(tgrid(P, 'hu_roof', uvr(v), nr, 80)); C_ = E - nr * 5.8                                    # below the butts: a step in deep shade (straw of the inside, no lath)
            if last: m.add(tgrid(np.stack([E, C_, D], 1), 'hu_under', np.stack(np.broadcast_arrays((xs / 64.0)[:, None], np.array([.70, 3.6, 4.6])[None] / 64), -1), nr * .3 + dn, 60))
            w = 1 + .35 * fbm(xs * .12, c * 2.9, s, 2, seed=sd + 3) + (.30 * fbm(xs * .5, c * 1.3, s, 1, seed=sd + 4) if L0 else 0)
            # (fix round 23 Dec: 0.80 u over the sheet, was 0.22: the two flickered into each other, check_world 15)
            # the butts lie on the sheet, bend over its edge and end on the course below; at the eave they hang
            fd = dn * .42 - v3(0, 0, .9) if last else dn - nr * .015; fd /= np.linalg.norm(fd); a = P[:, i1 - 1] + (E - P[:, i1 - 1]) * (.52 if lod < 2 else .8) + nr * .80; b = E + nr * .80; tip = b + fd * ((15.0 if last else 12.5) * w)[:, None]; u = (o[0] + xs / 128.0)[:, None]
            m.add(tgrid(np.stack([a, b, tip], 1), 'hu_fringe', np.stack(np.broadcast_arrays(u, np.array([.01, .25, .99])[None]), -1), nr, up=.35))
            if last and lod < 2: m.add(fringe_strip(C_ - dn * 4.6 - nr * .5, dn * 0.16 - v3(0, 0, 1.0), 17.5, nr, o[1]))
            for g, j in ((-1, 0), (1, -1)):                                  # the course's own step at each gable, straw lying along the slope
                top = P[j, :i1 + 1]; bot = pt(np.full(len(v), xs[j]), v, np.full(len(v), -0.5)); bot[:, 2] = np.minimum(bot[:, 2], top[:, 2] - .3); th = np.array(hh) / 128
                if last: bot[-1] = E[j] - nr * (h1 + 1.0)
                m.add(tgrid(np.stack([bot, top], 1), 'hu_roof', np.stack([np.stack([0 * v, v / 128], 1), np.stack([th, v / 128], 1)], 1), (g, 0, 0), up=.25))
                k = 0.0 if not c else 9.0 / max(v[1] - v[0], 9.0); G = [(top[0] + (top[1] - top[0]) * k, hh[0] + (hh[1] - hh[0]) * k, 0)] * (not c) + ([(E[j], h1, 0), (b[j] + fd * 9.5, h1 - 2.5, 0)] if not last else [(b[j] + fd * 1.5, h1 - 1.0, 1)]); verge[g] = verge.get(g, []) + [(p + [g * .8, 0, 0] + nr * .9, t, e, fd) for p, t, e in G]
                if last:                                                 # the trimmed verge straw: one mass from ridge to eave that follows the courses' steps, stalks loose at its upper edge, turning down with the straw of the eave
                    e, t, z = [np.array(q, float) for q in list(zip(*verge[g]))[:3]]; ww = np.linspace(0, 9, len(e)); m.add(fringe_strip(e, v3(g * .10, 0, 0) + np.where(z[:, None] > 0, fd, dn * .42 - nr * .9), (t + 3.2) * 1.12 * (1 + .16 * fbm(ww * 1.7, g * 2.0 + s, .5, 2, seed=sd + 21)) + 1.5 * z, (g, 0, 0), .13 + .4 * (g > 0) + .21 * (s > 0), .10))
                if last:                                                 # the eave's end: closed by a solid piece, straw hanging over it
                    m.add(tri3(bot[-1], C_[j], D[j], 'hu_under', [(0, .014), (.12, .014), (.04, .068)], (g, 0, 0)))                          # in the shade of the straw that hangs over it
                    m.add(fringe_strip(np.stack([b[j] - nr * .3, (C_[j] + D[j]) / 2, D[j] - dn * 9.0]) + [g * .12, 0, 0], np.array([fd, fd * .5 - [0, 0, .5], v3(0, 0, -1)]) + [g * .06, 0, 0], [15.0, 13.0, 9.0], (g, 0, 0), .90 + .02 * g, .36))
        xs = x0
        if lod < 3:                                                      # the wedge between the two slopes at each gable
            for g, j in ((-1, 0), (1, -1)):
                T0 = [np.array([xs[j], y * a, z]) for y, z in ((abs(P0[j, 1]), P0[j, 2]),) for a in (-1, 1)]; m.add(tri3(np.array([xs[j] - g * .4, 0, ridge_z - .4 + float(dr(xs[j]))]), T0[0] - [g * .4, 0, 0], T0[1] - [g * .4, 0, 0], 'hu_roof', [(0, .3), (.04, .27), (.04, .33)], (g, 0, 0), .25)) if s > 0 else None
        # underside with its laths, the straw hanging along each verge, barge poles, rafters, purlins
        U = np.stack([pt(xs[[0, len(xs) // 2, -1]], np.full(3, d), np.full(3, -0.5)) for d in (0.0, sl - 5.0)], 1); U[:, 1, 2] -= 9.0 * (lod == 3); m.add(tgrid(U, 'hu_under' if lod < 3 else 'hu_roof', np.stack(np.broadcast_arrays(np.array([0, .5, 1])[:, None] * Lr / 64, np.array([0, 1])[None] * (sl - 5) / 64), -1), -nr))
        for g in (-1, 1):
            x = np.full(1, g * Lr / 2)
            if lod < 2: t = np.linspace(0, 1, 7 if L0 else 4); e = np.stack([pt(x, np.array([a * (sl - 6)]), np.array([0.5 + 3 * a]))[0] for a in t]) + [g * 0.35, 0, 0]; m.add(fringe_strip(e, (g * 0.20, 0, -1.0), 9.5 * (1 + .35 * fbm(t * 6, g * 3., s, 2, seed=sd)), (g, 0, 0), rng.rand()))
            if lod < 3: a, b = pt(x, np.array([4.0]), np.array([-2.0]))[0], pt(x, np.array([sl - 1.0]), np.array([-2.0]))[0]; m.add(cane(a - [g * 1.4, 0, 0], b - [g * 1.4, 0, 0], 1.7, seed + 3 + g + 7 * s, [6, 4, 3][lod], ends=(False, L0)))
        if lod < 2:
            for k, x in enumerate(np.linspace(-L / 2 + 4, L / 2 - 4, rafters if L0 else 4)): a, b = pt(np.array([x, x]), np.array([5.0, sl - 3.0]), np.array([-2.2, -2.2])); m.add(cane(a, b, 1.8, seed + 500 + 13 * k + s, 5 if L0 else 3, ends=(False, L0)))
            for k, d in enumerate((sl * 0.33, sl * 0.62, sl - 9.0) if L0 else (sl - 9.0,)): a, b = pt(np.array([-Lr / 2 + 3, Lr / 2 - 3]), np.full(2, d), np.full(2, -5.0)); m.add(cane(a, b, 1.7, seed + 600 + k + s, 5 if L0 else 3, sag=2.0, ends=(L0, L0)))
    k = [7, 5, 5, 3][lod]; a = np.radians(np.linspace(-28, 208, k)); X = xs if lod else np.linspace(-Lr / 2, Lr / 2, 11); rr = 8.3 + 1.5 * fbm(X * 0.09, 0.4, 0.0, 2, seed=5) + .8 * fbm(X * .31, seed, 0., 2, seed=6); cz = ridge_z + 6 + dr(X)
    S = np.stack([np.stack([X, rr * np.cos(t) * 1.08, cz + rr * np.sin(t)], -1) for t in a], 1); m.add(tgrid(S, 'hu_roof', np.stack(np.broadcast_arrays(X[:, None] / 128 + .3, np.linspace(0, 0.25, k)[None] + .2), -1), (0, 0, 1)))
    for i, g in ((0, -1), (-1, 1)): c = geo.disk(S[i].mean(0), S[i], (g, 0, 0), '~hu_roof', frame()); c.T = c.V[:, 1:] / 128; m.add(c)
    if lod < 3:
        for s in (-1, 1):
            e = np.stack([X, s * rr * 0.95, cz - rr * 0.42], -1); m.add(fringe_strip(e, (0, s * 0.72, -0.62), 13.0 * (1 + .3 * fbm(X * .1, s, 0., 2, seed=sd)), (0, s * .5, .8), 0.3 + s * .2)); i = [0, len(X) // 2, -1]
            if lod < 2: m.add(cane((X[0] - 2, s * 8.3, cz[0] + 4.6), (X[-1] + 2, s * 8.3, cz[-1] + 4.6), 1.2, seed + 40 + s, 5 if L0 else 3, sag=droop, ends=(L0, L0)))
    if lod < 2:
        for j, x in enumerate(np.linspace(-Lr / 2 + 16, Lr / 2 - 16, 5)):
            x += rng.uniform(-4, 4); z = ridge_z + 6 + float(dr(x)); tw = rng.uniform(-.12, .12)
            for g in (-1, 1): m.add(cane((x - 1.0 * g, -g * 13.5, z - 9.5), (x + 0.9 * g, g * (5.5 + 8 * tw), z + 14.6 + rng.uniform(-2.5, .6)), 1.15, seed + 700 + 7 * j + g, 4 if L0 else 3, ends=(False, L0)))
            if L0: m.add(wrap((x, 0.2, z + 9.4), (1, 0, 0), 2.1, 3.2, 4))
    return m


def panel(org, along, out, s0, s1, z0, z1, holes=(), t=1.6, inner=True, u0=0.0, top=None, key='hu_wall', SU=None, SV=None):
    """wall skin on the plane org + along * s + z, `out` its outside, a second skin t behind; holes = [(s0, s1, z0, z1)] stay open. The
    picture is hung from `top` (default z1), so its weather sits at the right height"""
    m = geo.Mesh(); org = np.asarray(org, float); al = np.asarray(along, float); ou = np.asarray(out, float); xs = sorted({s0, s1} | {h[0] for h in holes} | {h[1] for h in holes}); top = z1 if top is None else top; SU = SU or WALL_U; SV = SV or WALL_V
    for a, b in zip(xs[:-1], xs[1:]):
        h = [q for q in holes if q[0] <= a + 1e-6 and q[1] >= b - 1e-6]; spans = [(z0, z1)] if not h else [(z0, h[0][2]), (h[0][3], z1)]
        for za, zb in spans:
            if zb - za < 0.5: continue
            for f, d in ((1, 0.0), (-1, -t)) if inner else ((1, 0.0),):
                P = np.array([[org + al * x + ou * d + [0, 0, z] for z in (zb, za)] for x in (a, b)]); m.add(tgrid(P, key, [[(x / SU + u0 + .3 * (f < 0), (top - z) / SV) for z in (zb, za)] for x in (a, b)], ou * f))
    return m


def gable(at, u, s0, s1, top, rz, u0, inner=True):
    """woven gable over a wall: two bands, the upper one turned over (a batten hides the turn)"""
    m = geo.Mesh(); h = (rz - top) * .52; k = 1 - .52
    for f, d in ((1, 0.0), (-1, -1.6)) if inner else ((1, 0.0),):
        for za, zb, wa, wb, va, vb in ((top, top + h, 1, k, 0, h), (top + h, rz, k, 0, h, 2 * h - (rz - top))):
            P = np.array([[at(s * wb, zb, d), at(s * wa, za, d)] for s in (s0, s1)]); m.add(tgrid(P, 'hu_wall', [[(s * wb / WALL_U + u0 + .3 * (f < 0), vb / WALL_V), (s * wa / WALL_U + u0 + .3 * (f < 0), va / WALL_V)] for s in (s0, s1)], u * f))
    q = np.linalg.norm(np.cross(m.V[m.F[:, 1]] - m.V[m.F[:, 0]], m.V[m.F[:, 2]] - m.V[m.F[:, 0]]), axis=1) > 1e-3; m.F, m.FC, m.FP = m.F[q], m.FC[q], m.FP[q]; return m


def skirt(org, along, out, s0, s1, z0, h, lod, seed, taper=(False, False)):
    """mud daub smeared over the wall foot (tile hu_daub), its top edge by hand; taper: ends feathered to the wall (beside a doorway)"""
    n = max(3, int((s1 - s0) / (17 if lod == 0 else 45))); s = np.linspace(s0, s1, n + 1); top = h + 2.6 * fbm(s * 0.07, seed * 1.3, 0.0, 3, seed=seed % 71); top[[0, -1]] = h; al, ou = np.asarray(along, float), np.asarray(out, float); rows = ((0.0, 1.7), (0.5, 1.25), (0.93, 0.8), (1.0, -0.25)); k = np.ones(n + 1); k[0] -= .8 * taper[0]; k[-1] -= .8 * taper[1]
    rows = rows if lod == 0 else (rows[0], rows[2], rows[3]); bu = 1 + (.25 * fbm(s * .11, seed * 2.1, 3., 2, seed=5) if lod == 0 else 0)
    P = np.stack([np.asarray(org, float) + s[:, None] * al + np.outer(d * k * (bu if d > 0 else 1), ou) + np.outer(z0 + top * f, [0, 0, 1.0]) for f, d in rows], 1); u0 = hash01(seed, 9)
    return tgrid(P, 'hu_daub', [[(x / WALL_U + u0, .985 - .965 * f) for f, d in rows] for x in s], ou, 70)


# ---------------------------------------------------------------- household things
def bowl(c, r, h, mat, name, sides=9):
    return named(geo.lathe([(r * 0.5, 0), (r * 0.9, h * 0.6), (r, h), (r * 0.88, h * 0.93), (r * 0.3, h * 0.25), (0, h * 0.22)], sides, mat).transform(None, c), name)


def hat(c, r, R=None):
    """conical palm-leaf hat"""
    m = geo.lathe([(r, 0), (r * 0.52, r * 0.34), (0.0, r * 0.72)], 11, 'leafhat'); q = m.copy(); q.F = q.F[:, ::-1]; q.N = -q.N; m.add(q); m = named(m, 'hu.hat')
    for i in m.charts: i['name'] = 'hu.hat.0'
    return m.transform(R, c)


def shirt(c, a, n, k=1.0, name='hu.shirt', seed=1, mat='cloth2'):
    """a cotton blouse on a peg: c the peg, a along the wall, n away from it; collar gathered on the peg, sleeves hanging"""
    c, a, n = np.asarray(c, float), np.asarray(a, float), np.asarray(n, float); row = [(0.6, 0.8, 1.6), (-3, 3.0, 2.2), (-8, 5.2, 2.8), (-15, 6.0, 2.6), (-25, 7.2, 1.8)]; U = np.linspace(-1, 1, 6)
    P = np.array([[c + a * (w * x * k) + n * (.25 + b * np.sqrt(max(0, 1 - x * x)) * (.8 + .3 * np.sin(x * 7 + z * .3 + seed))) + [0, 0, z * k + .5 * np.sin(x * 5 + seed) * (z < -20)] for z, w, b in row] for x in U]); m = geo.surface(P, mat, frame())
    if (m.face_normals() @ n).sum() < 0: m.F = m.F[:, ::-1]
    m = named(m.recompute_normals(angle=80), name)
    for s in (-1, 1): m.add(named(pole([c + a * s * 2.2 * k + n * 1.2 + [0, 0, -3.0 * k], c + a * s * 6.0 * k + n * 1.7 + [0, 0, -11 * k], c + a * s * (7.4 + s) * k + n * 1.0 + [0, 0, -22 * k]], None, 5, mat, rr=[1.9, 1.8, 2.2], caps=(False, False)), name + 's'))
    return m


def tray(c, r, R):
    """winnowing tray of woven bamboo with a bound rim"""
    m = geo.lathe([(0, 0), (r * .8, .3), (r, 1.9)], 14, '~hu_wall'); m.T = 1.4 * m.V[:, :2] / (WALL_U, WALL_V) + (.125, .40); q = m.copy(); q.F = q.F[:, ::-1]; q.N = -q.N; q.V[:, 2] -= .15; m.add(q); t = np.linspace(0, 2 * np.pi, 15); m.add(named(geo.tube(np.stack([r * np.cos(t), r * np.sin(t), 0 * t + 1.9], 1), .55, sides=4, mat='rattan', part=frame(), caps=False), 'hu.rim')); return m.transform(R, c)


def incense(x, y, z, ax=1.0, n=5):
    """brass bowl of ash with a few sticks (the bowl of the shrine)"""
    m = named(geo.lathe([(1.9, 0), (3.3, 1.6), (3.6, 3.6), (3.0, 5.0), (3.3, 5.6), (2.7, 5.5), (2.5, 4.6), (0, 4.6)], 10, 'bowl').transform(None, (x, y, z)), 'sh.pot'); r = np.random.RandomState(4)
    for k in range(n): a = r.uniform(-1.4, 1.4, 2); m.add(named(pole([(x + a[0] * .6, y + a[1] * .8, z + 4.6), (x + a[0] * 1.4, y + a[1] * 1.7, z + 4.6 + r.uniform(6, 10))], 0.13, 3, 'incense', caps=(False, False)), 'sh.stick'))
    return m


def basket(c, r, h, fill=True, sides=10):
    """round basket of woven bamboo on the wall tile (the weave mirrored so that no panel seam shows), full of rice or empty"""
    pr = [(r * .62, 0), (r * .92, h * .55), (r, h)]; m = geo.lathe(pr, sides, '~hu_wall'); u = np.repeat(np.linspace(0, 4, sides + 1), len(pr)); u = np.abs((u + 1) % 2 - 1); m.T = np.stack([(4 + 32 * u) / WALL_U, .28 + np.tile([h * 1.4 / WALL_V, h * .6 / WALL_V, 0], sides + 1)], 1); ring = np.array([(np.cos(t), np.sin(t)) for t in np.linspace(0, 2 * np.pi, sides, endpoint=False)])
    m.add(named(geo.lathe([(r * 1.05, h - 1.3), (r * 1.07, h + .1), (r * .93, h + .15), (r * .9, h - 2.0)], sides, 'rattan'), 'hu.brim'))
    m.add(named(geo.disk((0, 0, h - (.4 if fill else h * .8)), np.column_stack([ring * r * (.93 if fill else .72), np.full(sides, h - (1.7 if fill else h * .8))]), (0, 0, 1), 'grain' if fill else 'black', frame()), 'hu.grain' if fill else 'hu.bdark')); return m.transform(None, c)


def trap(c, R, k=1.0):
    """fish trap: a long basket of slats with a funnel mouth"""
    m = named(geo.lathe([(2.0, 0), (4.6, 4), (6.0, 15), (5.4, 25), (6.6, 28)], 10, 'slats'), 'hu.trap', dens=.8); m.add(named(geo.disk((0, 0, 24), [(6.5 * np.cos(t), 6.5 * np.sin(t), 27.9) for t in np.linspace(0, 2 * np.pi, 10, endpoint=False)], (0, 0, 1), 'black', frame()), 'hu.bdark')); m.V *= k; return m.transform(R, c)


def paper(x, y, z, w, h, pat):
    """red paper on the wall x, facing +x, its corners lifting"""
    P = np.array([[[x + .12 + .3 * (q in (0, 1)), yy, z + h * q] for q in (1, .5, 0)] for yy in (y - w / 2, y + w / 2)]); g = geo.surface(P, 'paper', frame()); g.F = g.F if g.face_normals()[:, 0].sum() > 0 else g.F[:, ::-1]; return named(g.recompute_normals(80), 'hu.paper%d' % pat, pat=pat)


def fish_net(c):
    """a net gathered on its peg (c, on a wall facing +x): the bulk in uneven folds, a loose layer of open mesh over it, two bights hanging free, cork
    floats at the head, the lead line in scallops at the foot (tile hu_net)"""
    m = geo.Mesh(); A = lambda x, n=None, **k: m.add(named(x, n, **k) if n else x); c = np.asarray(c, float); r = np.random.RandomState(12)
    def rings(rows, th, amp, u0, u1, name=None):                         # rows (z, y, stand-off, half width, depth); th angles from the wall's normal; amp per angle
        P = np.array([[c + [d + k * np.cos(t) * a, y + w * np.sin(t + .10 * j) * a, z] for j, (z, y, d, w, k) in enumerate(rows)] for t, a in zip(th, amp)]); L = np.linspace(u0, u1, len(th)); return tgrid(P, 'hu_net', [[(l, -q[0] / 32.0) for q in rows] for l in L], (1, 0, 0), 60)
    n = 11; th = np.linspace(-np.pi, np.pi, n); a = np.where(np.arange(n) % 2, r.uniform(1.05, 1.3, n), r.uniform(.62, .82, n)); a[-1] = a[0]; g = rings([(1, 0, 1.6, .7, .6), (-4, -.2, 2.6, 2.0, 1.5), (-15, -.8, 3.6, 3.5, 2.5), (-29, -.4, 4.2, 4.5, 3.1), (-41, .4, 4.6, 4.7, 3.4)], th, a, .5, 1.0)
    if ((g.V[g.F].mean(1) - (c + [3.6, 0, -20])) * g.face_normals() * [1, 1, 0]).sum() < 0: g.F = g.F[:, ::-1]; g.recompute_normals(angle=60)
    A(g)
    n = 9; th = np.linspace(-1.75, 1.75, n); a = np.where(np.arange(n) % 2, r.uniform(1.12, 1.32, n), r.uniform(.86, 1.0, n)); g = rings([(-3, -.2, 2.6, 2.6, 2.2), (-15, -.7, 3.6, 4.4, 3.5), (-29, -.2, 4.2, 5.7, 4.4), (-44, .5, 4.4, 6.4, 5.0)], th, a, 0., .5); e = 1.6 * np.cos(np.arange(n) * np.pi) + r.uniform(-1.2, 1.2, n); g.V[3::4, 2] += e; g.T[3::4, 1] -= e / 32; A(g); foot = g.V[3::4]                                       # the loose layer
    A(pole(foot + [0, 0, -.1], .30, 3, 'rope', caps=(False, False)), 'hu.lead')
    for i in range(1, n, 2): p = foot[i]; A(pole([p + [0, 0, .9], p, p - [0, 0, 1.0]], None, 5, 'lead', caps=(True, True), rr=[.35, .68, .4]), 'hu.leadw')
    for i, (q, rr) in enumerate(((((2.2, -.6, -2), (3.6, -5.2, -12), (4.2, -7.4, -22), (4.4, -5.6, -29.5), (4.6, -2.6, -24)), (.7, 1.3, 1.7, 1.5, .8)), (((2.2, .8, -3), (3.8, 5.6, -11), (4.4, 7.0, -17.5), (4.6, 4.4, -21.5), (4.6, 1.6, -16)), (.6, 1.1, 1.5, 1.2, .7)))): g = geo.tube(c + np.array(q), rr, 5, '~hu_net', frame(), caps=False); g.T = np.stack([.52 + .3 * g.T[:, 0] + .1 * i, g.T[:, 1] * (1.1 - .3 * i)], 1); A(g)
    q = np.array([(3.4, -2.6, -1.2), (4.7, -1.2, -4.6), (4.6, 1.1, -7.0), (3.2, 2.9, -3.2)])                                                    # the head rope with its corks
    A(pole(c + np.vstack([(1.6, -.6, .6), q, (1.6, .8, .4)]), .26, 3, 'rope', caps=(False, False)), 'hu.lead')
    for i in range(4): d = q[min(i + 1, 3)] - q[min(i, 2)]; d = d / np.linalg.norm(d); A(pole([c + q[i] - d * .85, c + q[i] + d * .85], 1.25, 6, 'cork'), 'hu.cork')
    return m


def household(kind, bx, hl, hw, fz, T):
    """what a family keeps in its one room; no two of the three huts alike. All of it hangs on the back wall or stands where the old jars, table and
    tray stood. a: a couple with their field clothes, tea on the table; b: a fisherman, his nets and traps; c: a big farm at harvest"""
    m = geo.Mesh(); A = lambda x, n=None, **k: m.add(named(x, n, **k) if n else x); peg = lambda y, z: A(cane((bx - .5, y, fz + z + .4), (bx + 3.0, y, fz + z + 1.6), .35, 5 + y, 4, ends=(False, True)))
    pot = lambda x, y: (A(geo.lathe([(2.2, 0), (3.6, 1.4), (4.0, 3.6), (3.0, 5.8), (1.3, 6.5), (0.8, 6.9), (0.7, 7.5), (0, 7.7)], 10, 'porcelain').transform(None, (x, y, T)), 'hu.pot'), A(pole([(x + 3.2, y, T + 2.6), (x + 5.6, y, T + 4.2), (x + 6.4, y, T + 6)], 0.5, 5, 'porcelain', caps=(False, False)), 'hu.spout'), A(pole([(x - 3.2, y, T + 5.4), (x - 5.4, y, T + 5), (x - 5.4, y, T + 2.6), (x - 3.6, y, T + 2)], 0.35, 4, 'porcelain', caps=(False, False)), 'hu.grip'))
    lamp = lambda x, y: (A(geo.lathe([(2.6, 0), (2.8, 1.8), (1.2, 2.6), (1.0, 3.0)], 8, 'brass').transform(None, (x, y, T)), 'hu.lamp'), A(geo.lathe([(1.0, 2.7), (1.9, 4.6), (1.0, 7.2), (0.8, 9.4), (0, 9.5)], 7, 'glass').transform(None, (x, y, T)), 'hu.chim')); bowls = lambda *p: [A(bowl((x, y, T + z), 2.7, 2.4, 'porcelain', 'hu.bowl', 7)) for x, y, z in p]
    jar = lambda x, y, k=1.0: A(geo.lathe([(5 * k, 0), (8 * k, 3 * k), (9.4 * k, 9 * k), (8.6 * k, 15 * k), (5.6 * k, 18.4 * k), (5.8 * k, 19.6 * k), (0, 17 * k)], 11, 'glaze').transform(None, (x, y, fz)), 'hu.jar'); crock = lambda x, y: A(geo.lathe([(4, 0), (6.4, 3), (7.2, 7), (5.4, 11), (4.0, 12.4), (4.2, 13.2), (0, 12)], 9, 'clay').transform(None, (x, y, fz)), 'hu.jar2')
    if kind == 'a':
        A(paper(bx - .1, 0, fz + 62, 13, 15, 0)); pot(2, 40); bowls((13, 34, 0), (17, 45, 0), (-9, 31, 0)); lamp(22, 29); jar(-hl + 17, hw - 17); crock(-hl + 34, hw - 15)
        for y, z, r in ((36, 62, 9.5), (54, 55, 8.8)): A(hat((bx + .9, y, fz + z), r, rot('y', 86))); peg(y, z + 7)
        A(shirt((bx + .1, -30, fz + 66), (0, 1, 0), (1, 0, 0))); A(shirt((bx + .1, -52, fz + 64), (0, 1, 0), (1, 0, 0), .92, 'hu.shirtb', 4, 'cloth')); peg(-30, 66); peg(-52, 64); A(tray((40, hw - 5.6, fz + 14.5), 14.0, rot('x', 80)))                 # winnowing tray leant on the wall
    elif kind == 'b':
        for s in (-1, 1): A(paper(bx - .1, s * 19, fz + 46, 5.2, 26, 1))
        A(trap((bx + 6.8, 33, fz + 45), rot('x', -14))); peg(33.5, 71); A(trap((-hl + 33, hw - 13, fz + 6.0), rot('y', 90) @ rot('x', 12), .9)); jar(-hl + 17, hw - 17, .9); y = -36                      # the net gathered on its peg, lead line at the foot
        A(fish_net((bx, y, fz + 69))); peg(y, 68.5); A(hat((bx + .9, -54, fz + 56), 9.2, rot('y', 86))); peg(-54, 63)
        for k in range(2): A(cane((bx + 3.0 + 1.6 * k, -hw + 12 + 5 * k, fz + 77.5 + k), (bx + 3.4 + 1.6 * k, hw - 16 + 4 * k, fz + 78.6 - k), .8 - .15 * k, 31 + k, 5, ends=(True, True)))                                          # rods across the wall
        A(pole([(16, hw - 5.5, fz), (17, hw - 5.0, fz + 34), (18, hw - 4.6, fz + 62)], .95, 6, 'wood', 51, caps=(False, True)), 'hu.shaft', dens=.7); A(bevel_box(-3.1, -.5, 0, 3.1, .5, 17, .3, 'wood', frame(R=rot('y', -90), seed=52), skip=('-z',)).transform(rot('x', 3), (16.2, hw - 6.0, fz + .2)), 'hu.blade', seed=53, dens=.8)          # a paddle
        lamp(6, 41); bowls((-10, 33, 0), (-10.2, 33.1, 1.3), (-9.9, 32.9, 2.6), (19, 47, 0)); A(basket((22, 32, T), 5.6, 4.0, False, 9))
    else:
        A(paper(bx - .1, 0, fz + 63, 12, 12, 2)); A(shirt((bx + .1, 33, fz + 65), (0, 1, 0), (1, 0, 0), .96, 'hu.shirtb', 4, 'cloth')); peg(33, 65); A(hat((bx + .9, 52, fz + 58), 9.4, rot('y', 86))); peg(52, 65)
        A(basket((-hl + 18, hw - 18, fz), 10.5, 15.0)); A(basket((-hl + 38, hw - 16, fz), 8.6, 11.5)); crock(-hl + 52, hw - 14)
        A(pole([(bx + 9.0, -58, fz), (bx + 5.4, -50, fz + 36), (bx + 2.6, -44, fz + 62)], .85, 6, 'wood', 54, caps=(False, True)), 'hu.shaft', dens=.7); A(bevel_box(-4.6, -.35, -5.2, 4.6, .35, 5.2, .2, 'iron', frame()).transform(rot('y', 78) @ rot('z', 90), (bx + 4.6, -43.2, fz + 60.4)), 'hu.hoe', dens=.9)                # a hoe
        for k, (y, l) in enumerate(((-30, 9), (-26.4, 10), (-23, 8.6))):                                                               # seed maize tied by the husks
            for q in (0, 1): A(geo.lathe([(0, -l + 1), (1.25, -l + 2.4), (1.35, -3.6), (.7, -1.6), (.35, 0)], 6, 'grain').transform(euler(0, 7 * (q - .5), 0) @ rot('x', 9 * (q - .5) * (1 + k % 2)), (bx + 1.9 + .9 * q, y + 1.5 * q, fz + 66 - 6.0 * q)), 'hu.cob', dens=1.2)
        A(cane((bx + 1.6, -34, fz + 66.6), (bx + 1.6, -19, fz + 66.2), .5, 41, 4, ends=(True, True))); bowls((-10, 33, 0), (-3, 47, 0), (6, 34, 0), (16, 46, 0), (23, 34, 0)); pot(6, 42)
    return m


def loft_goods(x1, hw, z):
    """the harvest under the roof: sacks and a basket at the edge of the loft, spare mats rolled up behind them"""
    m = geo.Mesh(); A = lambda x, n=None, **k: m.add(named(x, n, **k) if n else x)
    for i, (x, y, a) in enumerate(((x1 - 9, -36, 84), (x1 - 10, 38, 95))): A(sack((x, y, z - .3), 21.5 - i % 2, 14.5, 12.5 + i % 2, a, i))
    A(basket((x1 - 11, 15, z), 9.4, 12.0))
    for i, (x, zz) in enumerate(((x1 - 27, 3.1), (x1 - 33.4, 3.1), (x1 - 30, 8.6))):
        r = geo.tube([(x, -52 + 5 * i, z + zz), (x + 1, 34 - 6 * i, z + zz)], 3.2, 9, '~hu_wall', frame(), caps=False); r.T = np.stack([np.tile([0., .5], 10) + .01, r.T[:, 0] * .22 + .08], 1); A(r)
        for s in (0, 1): c = np.array([x + s, (34 - 6 * i) if s else (-52 + 5 * i), z + zz]); A(geo.disk(c, [c + [3.2 * np.cos(t), 0, 3.2 * np.sin(t)] for t in np.linspace(0, 2 * np.pi, 9, endpoint=False)], (0, 2 * s - 1, 0), 'coil', frame()), 'hu.roll')
    return m


def hooch(lod, L, W, seed, loft=False, wall_h=84.0, bb=None, home='a'):
    m = geo.Mesh(); L0 = lod == 0; fz = 10.0; top = fz + wall_h; rz = top + W * 0.42; rng = np.random.RandomState(seed); A = lambda x, n=None, **k: m.add(named(x, n, **k) if n else x); hl, hw = L / 2, W / 2; DW, DH = 28.0, 78.0
    # floor of split bamboo on a hewn sill, posts in the ground (they reach 40 u down: a hut lifted on a slope shows no gap)
    F = np.array([[[x, y, fz] for y in (-hw + 1, hw - 1)] for x in (-hl + 1, hl - 1)]); fuv = [[(y / 32, x / 32) for y in (-hw + 1, hw - 1)] for x in (-hl + 1, hl - 1)]; A(tgrid(F, 'tv_slats', fuv, (0, 0, 1)))
    if lod < 3: A(tgrid(F - [0, 0, 1.2], 'tv_slats', fuv, (0, 0, -1)))
    for s in (-1, 1): A(bevel_box(-hl, s * (hw - 3.4), 4.6, hl, s * hw, 9.2, 0.6, 'dark', frame(seed=3 + s), skip=('-x', '+x', '-z')), 'hu.sill', dens=0.4, seed=2)
    for s in (-1, 1): A(bevel_box(s * (hl - 3.4), -hw + 3.4, 4.6, s * hl, hw - 3.4, 9.2, 0.6, 'dark', frame(R=rot('z', 90), seed=5), skip=('-y', '+y')), 'hu.sill2', dens=0.4, seed=3)
    if lod < 3: A(bevel_box(hl - 3.6, -DW - 1, 9.1, hl + .3, DW + 1, 10.7, 0.4, 'dark', frame(R=rot('z', 90), seed=15), skip=('-z', '-y', '+y')), 'hu.tread', dens=0.9, seed=14)
    for x in np.linspace(-hl + 8, hl - 8, 4 if lod < 2 else 2):
        for y in np.linspace(-hw + 8, hw - 8, 3 if lod < 2 else 2): A(pole([(x, y, -40), (x + rng.uniform(-.5, .5), y, 8.0)], 3.0, [5, 4, 3, 3][lod], 'wood', 11, caps=(False, False), rr=[3.3, 2.9]), 'hu.stilt', dens=0.4)
    # outer planes of the four walls (the old hut's); the posts stand just inside them
    ox, oy = {-1: -hl + 2, 1: hl - .4}, {-1: -hw + .4, 1: hw - 2}; px, py = [{g: q[g] - g * 4.9 for g in (-1, 1)} for q in (ox, oy)]
    if lod < 3:
        n = [7, 5, 3][lod]
        for k, (x, y) in enumerate([(px[sx], py[sy]) for sx in (-1, 1) for sy in (-1, 1)] + [(0, py[sy]) for sy in (-1, 1)]): A(cane((x, y, fz), (x, y, top + 3), 3.1, seed + k, 8 if L0 else n, nodes=L0 and k in (2, 3)))
        for sx in (-1, 1):
            for sy in (-1, 1): A(cane((ox[sx] + .2 * sx, oy[sy] + .2 * sy, fz - 1), (ox[sx] + .2 * sx, oy[sy] + .2 * sy, top + 1), 2.7, seed + 60 + sx + 3 * sy, 8 if L0 else n, nodes=L0 and sx > 0))              # the corner culm that closes and holds the matting
        for s in (-1, 1): A(cane((-hl - 13, py[s], top), (hl + 13, py[s], top), 2.9, seed + 20 + s, 9 if L0 else n, sag=1.0, ends=(L0, L0)))
        A(cane((-hl - 18, 0, rz - 5), (hl + 18, 0, rz - 5), 3.0, seed + 30, 9 if L0 else n, sag=2.5, ends=(L0, L0)))
        for s in (-1, 1): A(cane((px[s], 0, top - 2), (px[s], 0, rz - 5), 2.7, seed + 40 + s, n))
        if lod < 2:
            for x in (px[-1], 0, px[1]) if not loft else (px[-1], px[1]): A(cane((x, -hw + 2, top + 3.6), (x, hw - 2, top + 3.6), 2.5, seed + 50 + int(x), n - 1, sag=1.0))
            if L0:
                for sx in (0, -1, 1):
                    for s in (-1, 1): A(wrap((px[sx] if sx else 0, py[s], top - 1.5), (0, 0, 1), 3.4, 4.5))
    # woven walls; openings as before: door 56 x 78 on +x, a 40 x 30 window in each long wall
    zw = (fz + 40, fz + 70); w1, w2 = -L / 4, L / 4; walls = [((0, oy[1], 0), (1, 0, 0), (0, 1, 0), -hl + 2, hl - 1, [(w2 - 20, w2 + 20, *zw)]), ((0, oy[-1], 0), (1, 0, 0), (0, -1, 0), -hl + 2, hl - 1, [(w1 - 20, w1 + 20, *zw)]),
        ((ox[-1], 0, 0), (0, 1, 0), (-1, 0, 0), -hw + 1, hw - 2, []), ((ox[1], 0, 0), (0, 1, 0), (1, 0, 0), -hw + 1, hw - 2, [(-DW, DW, fz, fz + DH)])]
    for i, (o, a, u, s0, s1, ho) in enumerate(walls):
        u0 = int(rng.randint(4)) * .25 + (0.02, .06, .1, .125)[i]; A(panel(o, a, u, s0, s1, fz, top, ho, u0=u0)); o = np.asarray(o, float); a = np.asarray(a, float); u = np.asarray(u, float); at = lambda s, z, d=0.0: o + a * s + u * d + [0, 0, z]
        door = i == 3; runs = [(s0, s1)] if not door else [(s0, -DW - 1.6), (DW + 1.6, s1)]
        for r0, r1 in runs: A(skirt(o, a, u, r0, r1, fz - 1.6, 16.5, lod, seed + i + (r0 > 0) * 5, (door and r0 > 0, door and r0 < 0))) if lod < 3 else None
        if lod < 2:                                                      # split battens hold the matting, tied through it
            for z in (fz + 28.0, fz + 60.0, fz + 81.8):
                for r0, r1 in runs if z < fz + DH else [(s0, s1)]:
                    cuts = [(r0, r1)] if not ho or door or not zw[0] - 2 < z < zw[1] + 2 else [(r0, ho[0][0] - 1), (ho[0][1] + 1, r1)]
                    for c0, c1 in cuts:
                        A(cane(at(c0 + .5, z + rng.uniform(-.8, .8), 0.8), at(c1 - .5, z + rng.uniform(-.8, .8), 0.8), 1.3, seed + 60 + int(z) + i + int(c0), 4 if L0 else 3, ends=(L0 and door and r0 > 0, L0 and door and r0 < 0)))
                        if L0 and z < fz + 80:
                            for sp in np.linspace(c0, c1, max(2, int((c1 - c0) / 62) + 2))[1:-1]: A(wrap(at(sp, z, .75), a, 1.35, 2.6, 5, name='hu.lash2'))
        for h in ho:
            e = [(h[0], h[2]), (h[1], h[2]), (h[1], h[3]), (h[0], h[3])]
            if lod < 2:
                for j in range(4) if not door else (1, 3):               # frame of split bamboo round the opening, on the wall's edge
                    p, q = e[j], e[(j + 1) % 4]; w = 1.0; k = [(0, -w), (w, 0), (0, w), (-w, 0)][j]; A(cane(at(p[0] + k[0], p[1] + k[1], -0.5), at(q[0] + k[0], q[1] + k[1], -0.5), 1.45 if door else 1.2, seed + 90 + j + i, 8 if L0 and door else (5 if L0 else 3), nodes=L0 and door))
            if not door:
                if lod < 2:
                    for j, sb in enumerate(np.linspace(h[0] + 5, h[1] - 5, 5 if L0 else 4)): A(cane(at(sb, h[2] - 1, -0.9), at(sb, h[3] + 1, -0.9), 0.8, seed + 110 + j, 4 if L0 else 3))
                t = np.radians(20.0); dv = u * np.sin(t) * 32 + np.array([0, 0, -np.cos(t) * 32]); p0 = at(h[0] - 1, h[3] + 1, 1.0); N = np.cross(a, dv); N = N * np.sign(N @ u)                    # shutter propped at 20 degrees
                for f in (1, -1): A(tgrid(np.array([[p0 + a * x + dv * v + N / 32 * 0.4 * f for v in (0, 1)] for x in (0, 42)]), 'hu_wall', [[(x / WALL_U + .01, .1 + v * 32 / WALL_V) for v in (0, 1)] for x in (0, 42)], N * f))
                if lod < 2:
                    for x0, v0, x1, v1, r in ((-1.5, 0, 43.5, 0, 1.15), (0, 1, 42, 1, 0.95), (0.6, 0, 0.6, 1, 0.9), (41.4, 0, 41.4, 1, 0.9)) + (((20.5, 0.02, 20.5, .98, .8),) if L0 else ()): A(cane(p0 + a * x0 + dv * v0, p0 + a * x1 + dv * v1, r, seed + 130 + int(x0) + int(v0 * 3), 5 if L0 else 3, ends=(L0 and v0 == v1, L0 and v0 == v1)))
                    for x in (3.0, 39.0): A(cane(at(h[0] - 1 + x, h[2] + 0.5, 0.2), p0 + a * x + dv * 0.97, 0.75, seed + 140 + int(x), 4 if L0 else 3))
        if i >= 2:
            A(gable(at, u, s0, s1, top, rz - 2, u0, inner=lod < 3)); zb = top + (rz - 2 - top) * .52
            if lod < 2: A(cane(at(s0 * .50, zb, .8), at(s1 * .50, zb + .5, .8), 1.25, seed + 190 + i, 5 if L0 else 3))
            if L0:
                for q in (-.36, .34): A(cane(at(q * s1, top - 3.2, .9), at(q * s1, top + (rz - top) * (1 - abs(q)) - 3, .9), 1.1, seed + 195 + i + int(q * 9), 5))
    if lod < 3:                                                          # lintel board, the rolled-up door mat over it
        A(bevel_box(hl - 0.5, -DW - 7, fz + DH + 0.4, hl + 1.5, DW + 7, fz + DH + 5.4, 0.35, 'dark', frame(R=rot('z', 90), seed=9), skip=('-x',)), 'hu.lintel', seed=4)
        n = [12, 7, 5][lod]; zr = fz + DH + 9.6; r = geo.tube([(hl + 3.6, -DW - 2, zr + .4), (hl + 4.0, 3, zr - .7), (hl + 3.6, DW + 3, zr + .1)], 4.3, n, '~hu_wall', frame(), caps=False); r.T = np.stack([(np.tile([0., 31., 61.], n + 1)) / WALL_U + .01, r.T[:, 0] * .30 + .08], 1); A(r)
        for s in (-1, 1): A(geo.disk((hl + 3.6, s * (DW + 2.5) + .5, zr + .25), [(hl + 3.6 + 4.3 * np.cos(t), s * (DW + 2.5) + .5, zr + .25 + 4.3 * np.sin(t)) for t in np.linspace(0, 2 * np.pi, n, endpoint=False)], (0, s, 0), 'coil', frame()), 'hu.roll')
        if L0:
            for y in (-19, 20): A(wrap((hl + 3.9, y, zr - .35), (0, 1, 0), 4.35, 1.8, 9, name='hu.tie', turns=2))
    A(straw_roof(L, W, rz, top - 6, seed, lod, nu0=16 if loft else 14))
    if lod < 2:                                                          # inside: where the family lived
        bx = -hl + 3.7; mx, my = -hl + 20, -hw + 14                      # sleeping mat on a low slatted bed
        A(bevel_box(mx, my, fz - .1, mx + 70, my + 46, fz + 2.2, 0.3, 'dark', frame(seed=6), skip=('-z', '+z')), 'hu.bed', dens=0.5); P = np.array([[[mx + x, my + y, fz + 2.3 + 0.3 * np.sin(x * .3 + y * .2)] for y in (0.4, 23, 45.6)] for x in (0.4, 24, 47, 69.6)]); g = geo.surface(P, 'mat', frame()); g.F = g.F if g.face_normals()[:, 2].sum() > 0 else g.F[:, ::-1]; A(g.recompute_normals(80), 'hu.mat')
        A(bevel_box(-20, 22, fz + 17.4, 30, 58, fz + 20, 0.4, 'wood', frame(seed=8)), 'hu.table', seed=5); m.charts[-1]['name'] = 'hu.table%s.5' % home.replace('a', '')               # what stands on it differs from hut to hut, so does its shade
        A(bevel_box(-17, 25, fz + 13.4, 27, 55, fz + 17.5, 0.2, 'wood', frame(seed=9), skip=('+z', '-z')), 'hu.apron', dens=0.6)
        for x in (-17.4, 27.4):
            for y in (24.6, 55.4): A(bevel_box(x - 1.4, y - 1.4, fz - .2, x + 1.4, y + 1.4, fz + 17.5, 0.25, 'wood', frame(R=rot('y', 90), seed=4), skip=('-z', '+z')), 'hu.leg', dens=0.8)
        A(bevel_box(bx - .4, -13, fz + 46, bx + 13, 13, fz + 47.6, 0.3, 'dark', frame(R=rot('z', 90), seed=21), skip=('-x',)), 'hu.shelf', seed=8)                               # the house altar on the back wall, facing the door
        if L0:
            A(bevel_box(bx + 11.6, -13.3, fz + 43.4, bx + 12.8, 13.3, fz + 46.3, .25, 'red', frame(R=rot('z', 90), seed=22), skip=('-x', '+z')), 'hu.fascia', seed=9, hf='fret')
            for s in (-1, 1): A(geo.prism([(0, 0), (9.5, 9), (9.5, 10.2), (0, 10.2)], -.6, .6, 'dark', frame(seed=23)).transform(None, (bx - .3, s * 9.5, fz + 36)), 'hu.brack', seed=10)
            A(incense(bx + 8, 0, fz + 47.5)); A(bevel_box(bx + 1.0, -3.6, fz + 47.5, bx + 2.2, 3.6, fz + 60.6, .3, 'gold', frame(), skip=('-x', '-z')), 'sh.tablet', hf='tablet')
            for s in (-1, 1): A(geo.lathe([(1.5, -.1), (1.4, .6), (.45, 1.0), (.5, 3.2), (.95, 3.7), (.45, 4.0), (.4, 6.4)], 6, 'brass').transform(None, (bx + 7, s * 8, fz + 47.6)), 'sh.candle')
            A(pole([(mx + 6, my + 6, fz + 5.3), (mx + 5.4, my + 23, fz + 5.0), (mx + 6, my + 40, fz + 5.3)], None, 8, 'cloth', rr=[2.6, 3.1, 2.6]), 'hu.pillow'); m.add(household(home, bx, hl, hw, fz, fz + 19.9))
    if loft and lod < 3:
        Q = np.array([[[x, y, top + 2] for y in (-hw + 7, hw - 7)] for x in (-hl + 4, -10)]); uv = [[(y / 32, x / 32) for y in (-hw + 7, hw - 7)] for x in (-hl + 4, -10)]; A(tgrid(Q, 'tv_slats', uv, (0, 0, 1))); A(tgrid(Q - [0, 0, 3.4], 'tv_slats', uv, (0, 0, -1)))
        if lod < 2: A(bevel_box(-12, -hw + 4, top - 2, -9.6, hw - 4, top + 2.1, 0.3, 'dark', frame(R=rot('z', 90), seed=12), skip=('-y', '+y')), 'hu.joist', dens=0.5)
        for x in ((-hl * .72, -hl * .42) if lod < 2 else ()): A(cane((x, -hw + 4, top - 3.4), (x, hw - 4, top - 3.4), 2.0, seed + 170 + int(x), 5))
        if L0: A(loft_goods(-10, hw, top + 2))
    return K.fit0(m, lod, *bb)




# ---------------------------------------------------------------- command shelter of the camp
def lantern(c, L0=True):
    """hurricane lantern: oil fount, sooty globe in its guard, chimney hood, two air tubes and a bail"""
    m = geo.Mesh(); A = lambda x, n, **k: m.add(named(x.transform(None, c), n, **k)); n = 10 if L0 else 5
    A(geo.lathe([(0, .3), (3.4, 0), (4.6, .5), (4.7, 2.6), (3.2, 3.6), (2.3, 4.6)], n, 'lamp'), 'ch.fount'); A(geo.lathe([(2.0, 4.5), (2.9, 6.8), (2.7, 9.0), (1.8, 10.6)], 8 if L0 else 5, 'glass'), 'ch.globe'); A(geo.lathe([(2.5, 10.4), (2.6, 11.2), (1.5, 12.0), (1.5, 13.4), (2.3, 13.7), (0, 14.8)], 8 if L0 else 5, 'lamp'), 'ch.hood')
    for s in (-1, 1): A(pole([(0, s * 3.6, 2.8), (0, s * 4.6, 5.0), (0, s * 4.4, 10.8), (0, s * 1.6, 13.0)], .42, 5 if L0 else 3, 'lamp', caps=(False, False)), 'ch.tube')
    if L0: t = np.linspace(0, np.pi, 4); A(pole(np.stack([0 * t, 4.5 * np.cos(t), 10.6 + 6.4 * np.sin(t)], 1), .16, 3, 'iron', caps=(False, False)), 'ch.bail')
    return m


def sack(c, l, w, h, yaw, i):
    """a rice sack that has been sat on: loft of rounded outlines, ears at the ends"""
    U = np.linspace(-1, 1, 5); k = np.array([.68, .98, 1., .97, .62]); a = np.linspace(0, 2 * np.pi, 8) + .39; P = np.array([[[u * l / 2, w / 2 * q * np.sign(np.cos(t)) * abs(np.cos(t)) ** .6 * (1 + .06 * np.sin(5 * u + i)), h / 2 + h / 2 * q * np.sign(np.sin(t)) * abs(np.sin(t)) ** .6] for u, q in zip(U, k)] for t in a]); s = geo.surface(P, 'burlap', frame(seed=i))
    if ((s.V[s.F].mean(1) - [0, 0, h / 2]) * s.face_normals()).sum() < 0: s.F = s.F[:, ::-1]
    s.recompute_normals(angle=85)
    for j, g in ((0, -1), (-1, 1)): s.add(geo.disk(P[:-1, j].mean(0) + [g * .8, 0, 0], P[:-1, j], (g, 0, 0), 'burlap', frame()))
    return named(s.transform(rot('z', yaw), c), 'ch.sack', dens=.9)


def camp_hut(lod):
    """open-sided straw shelter put up by the battalion as command post: six bamboo posts set in the ground, tie beams, knee braces lashed on, a
    breast-high woven wall on three sides stiffened with stakes and a rail, earth floor; a plank bench with rice sacks under it, a lantern"""
    m = geo.Mesh(); L0 = lod == 0; L, W, H, seed = 260.0, 180.0, 92.0, 92; hl, hw = L / 2 - 6, W / 2 - 6; rz = H + W * .38; A = lambda x, n=None, **k: m.add(named(x, n, **k) if n else x); n = [9, 5, 4, 3][lod]; WT = 45.0
    for i, x in enumerate((-hl, 0, hl)):
        for sy in (-1, 1):
            A(cane((x, sy * hw, -1), (x, sy * hw, H + 1.5), 3.8, seed + 3 * i + sy, n - (L0 and i == 2), nodes=L0 and i == 2, r1=3.4, bow=.5 * sy))
            if lod < 2:
                for d in ((1,) if i == 0 else (-1, 1) if i == 1 else (-1,)): A(cane((x + d * 1.5, sy * hw, H - 23), (x + d * 21, sy * hw, H - 3.2), 1.6, seed + 40 + i + d, 5 if L0 else 3))                # knee brace
                if L0: A(wrap((x, sy * hw, H - 2.6), (0, 0, 1), 3.75, 5.0, 7)); A(wrap((x, sy * hw, H - 22.5), (0, 0, 1), 3.85, 3.2, 9, bumps=2))
    if lod < 3:
        for sy in (-1, 1): A(cane((-hl - 18, sy * hw, H - 1.4), (hl + 18, sy * hw, H - 1.4), 3.1, seed + 20 + sy, min(n, 8), sag=1.4, ends=(L0, L0)))
        A(cane((-hl - 22, 0, rz - 5), (hl + 22, 0, rz - 5), 3.1, seed + 30, min(n, 8), sag=2.5, ends=(L0, L0)))
        for x in (-hl, 0, hl): A(cane((x, -hw - 6, H + 3.8), (x, hw + 6, H + 3.8), 2.7, seed + 50 + int(x), max(n - 1, 3), sag=1.2, ends=(L0, L0)))
        for x in (-hl, hl): A(cane((x, 0, H + 3), (x, 0, rz - 5), 2.8, seed + 45 + int(x), max(n - 2, 3)))
        if L0:
            for x in (-hl, hl): A(wrap((x, 0, rz - 7.5), (0, 0, 1), 2.9, 4.0, 6)); A(wrap((x, 0, H + 5.8), (0, 0, 1), 2.75, 3.4, 6))
    # breast-high matting on three sides: rail, stakes, daubed foot
    walls = [((0, hw, 0), (1, 0, 0), (0, 1, 0), -hl + 2, hl - 2), ((0, -hw - 1.6, 0), (1, 0, 0), (0, -1, 0), -hl + 2, hl - 2), ((-hl, 0, 0), (0, 1, 0), (-1, 0, 0), -hw + 2, hw - 2)]
    for i, (o, a, u, s0, s1) in enumerate(walls):
        o = np.asarray(o, float); a = np.asarray(a, float); u = np.asarray(u, float); at = lambda s, z, d=0.0: o + a * s + u * d + [0, 0, z]
        A(panel(o, a, u, s0, s1, 0, 44, u0=.13 * i, top=84.0))
        if lod < 3: A(skirt(o, a, u, s0, s1, -1.0, 15.5, lod, seed + i))
        if lod < 3: A(cane(at(s0 - 1, WT, -.8), at(s1 + 1, WT, -.8), 2.0, seed + 60 + i, 6 if L0 else 3, sag=.8))                                                    # rail
        if lod < 2:
            A(cane(at(s0, 27, .9), at(s1, 27.6, .9), 1.3, seed + 64 + i, 4 if L0 else 3)); t = np.linspace(s0, s1, 7 if i < 2 else 4)[1:-1]
            for j, s in enumerate(t):
                if i < 2 and abs(s) < 6: continue
                A(cane(at(s, -1, 1.2), at(s + rng_(i, j) * 2, WT + 3.5 + 2 * rng_(j, i), 1.2), 1.5, seed + 70 + 9 * i + j, 4 if L0 else 3, ends=(False, L0)))
                if L0: A(wrap(at(s + rng_(i, j) * 1.9, WT, .4), (0, 0, 1), 2.4, 2.2, 4, name='hu.lash2'))
    A(straw_roof(L, W, rz, H - 8, seed, lod, overhang=26.0, rafters=6, nu0=11))
    # bench of two planks on trestles along the back, rice sacks under it, lantern from the ridge
    bx0, bx1 = -L / 2 + 14, -L / 2 + 34
    if lod < 3:
        for k, (xa, xb) in enumerate(((bx0, bx0 + 9.7), (bx0 + 10.1, bx1))): A(bevel_box(xa, -60 + k, 15.9 + .3 * k, xb, 60 - 2 * k, 18, .35 if L0 else .05, 'wood', frame(R=rot('z', 90), seed=30 + k), skip=() if L0 else ('-z',)), 'ch.plank%d' % k, seed=12 + k, dens=.8)
        for y in (-48, 0, 48): A(bevel_box(bx0 + 1.5, y - 1.6, 0, bx1 - 1.5, y + 1.6, 16.1, .4 if L0 else .05, 'wood', frame(seed=33), skip=('-z', '+z')), 'ch.trest', seed=15, dens=.6)
        if L0:
            for i, y in enumerate((-36, -13, 12, 35)): A(sack((bx0 + 9.6 + .8 * (i % 2), y, -.4), 20.5 - (i % 3), 15.5, 15.6 - .7 * (i % 2), 90 + 5 * (i % 3 - 1), i))
        else: A(bevel_box(bx0 + 3, -46, 0, bx1 - 3, 46, 15.8, .1, 'burlap', frame(), skip=('-z', '+z', '-x')), 'ch.sackf', dens=.4)
        if lod < 2: c = (20.0, 0.0, 104.4); A(lantern(c, L0)); A(pole([(20, 0, 121.2), (20.3, .2, 138), (20, 0, rz - 7)], .38, 3, 'rope', caps=(False, False)), 'ch.cord')
        if L0:                                                            # what makes it a command post: the map under its acetate, a clip board, the telephone wire along the rail
            A(wrap((20, 0, rz - 6.6), (1, 0, 0), 3.4, 2.6, 3, 'rope', 'ch.hitch')); tl = rot('y', -7); A(plain_box(-.5, -15, 0, .5, 15, 22.5, 'map', 'ch.map', R=rot('z', 90), skip=('-x', '-z')).transform(tl, (-hl + 4.2, 12, 18.2)), 'ch.map', dens=1.1)
            A(plain_box(-.25, -4.6, 0, .25, 4.6, 12.5, 'sheet', 'ch.clip', R=rot('z', 90), skip=('-x', '-z')).transform(tl, (-hl + 3.4, -17, 18.2)), 'ch.clip', dens=1.2); xr = -hl + 2.6; y = np.linspace(-hw + 4, 30, 5); A(pole(np.column_stack([0 * y + xr + .4, y, 47.4 + .5 * np.cos(np.arange(5) * np.pi) - .3]), .22, 3, 'black', caps=(False, False)), 'ch.wire', dens=.5)
            A(pole([(xr + .4, 30, 46.6), (xr + 1.8, 31, 38), (xr + 2.5, 29.5, 27), (bx0 + 6, 33, 22.4)], .22, 3, 'black', caps=(False, False)), 'ch.wire', dens=.5); A(bevel_box(bx0 + 3, 31, 18, bx0 + 8, 41, 22.6, .5, 'lamp', frame(), skip=('-z',)), 'ch.phone', dens=.9); A(pole([(bx0 + 5.5, 31.6, 23.9), (bx0 + 5.5, 36, 24.3), (bx0 + 5.5, 40.4, 23.9)], None, 5, 'black', rr=[1.15, .6, 1.15]), 'ch.hset')
    return K.fit0(m, lod, (-158.1, -122.1, -1), (158, 122.1, 181.4))
def rng_(i, j): return float(hash01(i * 17 + 3, j * 5 + 1)) - .5


# ---------------------------------------------------------------- well
def _well_layout(seed=95):
    """(course z0, z1, [stone edges as angles]) of the hand-laid ring: courses of uneven height, stones of uneven length, joints broken"""
    r = np.random.RandomState(seed); h = np.array([7.6, 6.2, 6.9, 5.8, 6.0]); z = np.concatenate([[0], np.cumsum(h)]) * 31.6 / h.sum(); out = []
    for k in range(5):
        w = r.uniform(0.6, 1.45, 13 + k % 2); out.append((z[k], z[k + 1], np.concatenate([[0], np.cumsum(w)]) / w.sum() * 2 * np.pi + k * 0.23))
    return out
WELL = _well_layout()


def _ring_h(u, v):
    """the same stones as a height picture (for the far LODs and the inside)"""
    a = np.asarray(u, float) * 2 * np.pi; z = np.asarray(v, float) * 31.6; h = np.full(a.shape, -1.2)
    for k, (z0, z1, e) in enumerate(WELL):
        s = (z >= z0) & (z < z1); t = (a[s] - e[0]) % (2 * np.pi) + e[0]; i = np.clip(np.searchsorted(e, t) - 1, 0, len(e) - 2); d = np.minimum(np.minimum(t - e[i], e[i + 1] - t) * 36, np.minimum(z[s] - z0, z1 - z[s])); h[s] = -1.2 + 1.5 * np.clip(d / 1.5, 0, 1) ** 0.5
    return h
K.HF['wellring'] = _ring_h


def _ring_id(u, v):
    """which stone of the ring: one number per stone"""
    a = np.asarray(u, float) * 2 * np.pi; z = np.asarray(v, float) * 31.6; o = np.zeros(a.shape, int)
    for k, (z0, z1, e) in enumerate(WELL): s = (z >= z0) & (z < z1); t = (a[s] - e[0]) % (2 * np.pi) + e[0]; o[s] = 20 * k + np.clip(np.searchsorted(e, t) - 1, 0, len(e) - 2)
    return o


def _shade(a): return 0.5 - 0.5 * np.cos(a - np.radians(55))       # 0 on the side the sun dries, 1 on the side it never reaches


def hewn(x, y, z, w, d, seed, ch=1.0, taper=.06, wob=.22, mat='wood', cap=True, angle=40):
    """squared timber dressed with an axe, standing at x, y: rings at the heights z, chamfered (ch 0: four plain sides), every ring a little off"""
    r = np.random.RandomState(seed); a, b = w / 2, d / 2; c = np.array([(a, -b + ch), (a, b - ch), (a - ch, b), (-a + ch, b), (-a, b - ch), (-a, -b + ch), (-a + ch, -b), (a - ch, -b)] if ch else [(a, -b), (a, b), (-a, b), (-a, -b)], float); f = (np.asarray(z, float) - z[0]) / (z[-1] - z[0])
    return MG.vloft([(q, c * (1 - taper * t) + (r.uniform(-wob, wob, c.shape) + r.uniform(-wob, wob, 2)) * (0 < t) + [x, y]) for q, t in zip(z, f)], mat, frame(R=rot('y', -90), o=(x, y, z[0]), seed=seed), cap_top=cap, angle=angle)


def well(lod):
    """hand-dug village well: a dry-laid ring of field stone, moss in its joints, on its shaded side and at the wet foot; coping slabs worn hollow and
    chipped, earth in their joints, the two at front and back cut by generations of ropes; two axe-dressed posts let into the ring from the
    ground up, each on a footing stone, with a windlass, a stave bucket, a coconut-shell dipper"""
    m = geo.Mesh(); A = lambda x, n=None, **k: m.add(named(x, n, **k) if n else x); R0 = 36.4; rng = np.random.RandomState(95); cy = lambda r, a, z: np.stack([r * np.cos(a), r * np.sin(a), z], -1); L0 = lod == 0
    wav = lambda k, a: (0.75 * np.sin(np.asarray(a) * 3 + k * 2.1) + 0.55 * np.sin(np.asarray(a) * 7 + k * 4.7)) * (0 < k < 5)
    if L0:
        cnt = {}
        for k, (z0, z1, e) in enumerate(WELL):                            # every stone a pillow of its own: no two courses level, corners knocked off
            for i in range(len(e) - 1):
                g = 0.5 / R0; am = (e[i] + e[i + 1]) / 2; mo = _shade(am) * (1 - .10 * k) + (.55 if k == 0 else 0) - .10 + rng.uniform(-.2, .2); c = int(np.digitize(mo, (.38, .78))); q = cnt[c] = cnt.get(c, -1) + 1; w = e[i + 1] - e[i]
                a = np.array([e[i] + g * .2, e[i] + g * 2.6, e[i + 1] - g * 2.6, e[i + 1] - g * .2]); f = np.array([.02, .20, .80, .98]); b = rng.uniform(0.1, 1.3); lean = rng.uniform(-.35, .35, 2); P = np.zeros((4, 4, 3)); cut = rng.uniform(.04, .17, 4)
                for ii in range(4):
                    for jj in range(4):
                        edge = ii in (0, 3) or jj in (0, 3); co = ii in (0, 3) and jj in (0, 3); d = -1.7 - 0.5 * co if edge else b + lean[0] * (ii - 1.5) + lean[1] * (jj - 1.5); aa = a[ii] + (rng.uniform(-.010, .010) if not edge else 0); u = f[jj]
                        if co: aa += w * cut[(ii > 0) * 2 + (jj > 0)] * (1 if ii == 0 else -1); u += (.5 - u) * .16
                        za, zb = z0 + wav(k, aa), z1 + wav(k + 1, aa); P[ii, jj] = cy(min(R0 + d, 37.8), aa, za + (zb - za) * u + (rng.uniform(-.4, .4) if not edge else 0))
                if k == 4: P = P[:, :3]; P[:, 2, 2] = 31.6; q_ = np.hypot(P[:, 2, 0], P[:, 2, 1]); P[:, 2, :2] *= (np.minimum(q_, 36.7) / q_)[:, None]                                          # it leans back a little and runs up into the coping
                A(geo.surface(P, 'stone', frame(tone=rng.rand())).recompute_normals(angle=85), 'we.st%d_%d%s' % (c, q % (7, 6, 5)[c], 't' * (k == 4)), seed=q % 7 + 9 * c, dens=1.0, moss=(.08, .5, 1.0)[c])
        A(MG.vloft([(z, MG.ngon(R0 - 1.9, 18)) for z in (0, 31.6)], 'mortar', frame(), cap_top=False), 'we.bed', dens=0.35)
        u_ = geo.lathe([(33.9, 30.8), (37.5, 31.5)], 18, 'stone'); u_.F = u_.F if u_.face_normals()[:, 2].sum() < 0 else u_.F[:, ::-1]; A(u_.recompute_normals(80), 'we.soffit', dens=.3, moss=.5)                                                            # underside of the coping
    else:                                                                # the same courses as one skin; the near one still steps in and out
        n = [0, 18, 11, 6][lod]; z = np.array([0, *[(a + b) / 2 for a, b, _ in WELL[:4]], 28.5, 31.6]) if lod == 1 else np.array([0, 31.6]); a = np.linspace(0, 2 * np.pi, n + 1); r = R0 + .35 + (0 if lod > 1 else np.random.RandomState(3).uniform(-1.3, .8, (n + 1, len(z)))) * np.ones((n + 1, len(z))); r[-1] = r[0]; r = np.minimum(r, 37.2); r[:, -1] = R0 + .5
        g = geo.surface(cy(r, a[:, None], z[None] * np.ones((n + 1, 1))), 'stone', frame()); g.T = np.stack(np.meshgrid(a / 2 / np.pi, z / 31.6, indexing='ij'), -1).reshape(-1, 2); g.F = g.F if (g.face_normals() * g.V[g.F].mean(1) * [1, 1, 0]).sum() > 0 else g.F[:, ::-1]; g.N = np.column_stack([np.repeat(np.cos(a), len(z)), np.repeat(np.sin(a), len(z)), np.zeros(len(g.V))]); A(g, 'we.ring', hf='wellring', dens=0.7, moss=.5, far=1.0)
    N = 11 if lod < 2 else 1; ed = np.linspace(0, 2 * np.pi, N + 1) - np.pi / N + (rng.uniform(-.06, .06, N + 1) if N > 1 else 0); ed[-1] = ed[0] + 2 * np.pi; rn = np.random.RandomState(7); gap = rn.uniform(.05, .30, 11) / 34; gap[[2, 6]] = .012, .013
    if N > 1:
        for i in range(N):                                               # each slab has its own picture: the shade of a post or the dipper never turns up on another one
            am = (ed[i] + ed[i + 1]) / 2; gr = i in (0, N // 2) and L0; g0, g1 = gap[i], gap[(i + 1) % N]; zt = 36.0 - rng.uniform(0, .8); ro = 37.9 - rng.uniform(0, .5); e0, e1 = ed[i] + g0, ed[i + 1] - g1; bv = .75 / 34; a = np.array([e0, e0 + bv, am, e1 - bv, e1]) if L0 else np.array([ed[i], am, ed[i + 1]])
            pr = [(28.9, 31.4), (28.8, zt - 1.3), (30.0, zt), (ro - 1.4, zt - .15), (ro, zt - 1.4), (ro - .1, 31.4)] if L0 else [(28.9, 31.4), (29.2, zt), (ro - .4, zt), (ro, 31.4)]; dep = 0 * a
            if gr:
                gs = ([am - .19, am, am + .16] if i == 0 else [am - .10, am + .08]); a = np.sort(np.concatenate([[e0, e0 + bv, e1 - bv, e1]] + [[q - .046, q - .027, q, q + .027, q + .046] if j == (i == 0) else [q - .046, q, q + .046] for j, q in enumerate(gs)])); dep = np.zeros(len(a))
                for q, h_ in zip(gs, (.75, 1.45, .6) if i == 0 else (1.35, .8)): dep += h_ * np.interp(np.abs(a - q), (0, .027, .046), (1, .62, 0))
            P = np.stack([cy(np.full(len(a), r) + dep * (.9 if j in (1, 2) else 0), a, z - dep * (0, .9, 1., .30, 0, 0)[j] if L0 else np.full(len(a), z)) for j, (r, z) in enumerate(pr)], 1)
            if L0:                                                       # arrises at the joints rounded, a corner knocked off here and there
                for c_, sg in ((0, 1), (-1, -1)):
                    k_ = rn.uniform(.15, .5, 4) + (rn.rand(4) < .28) * rn.uniform(.5, 1.1, 4); t = np.array([-np.sin(a[c_]), np.cos(a[c_]), 0]) * sg
                    for j, (di, w_) in enumerate((((0, 0, -.6), .5), ((.25, 0, -1), 1.), ((-.25, 0, -1), 1.), ((-.8, 0, -.4), 1.))): er = np.array([np.cos(a[c_]), np.sin(a[c_]), 0]); P[c_, j + 1] += (er * di[0] + [0, 0, di[2]] + t * .25) * k_[j] * w_
            s = geo.surface(P, 'stone', frame(tone=rng.rand())); s.F = s.F if s.face_normals()[:, 2].sum() > 0 else s.F[:, ::-1]
            sh = _shade(am); A(s.recompute_normals(angle=88 if L0 else 50), 'we.cap%d' % i, seed=20 + i % 5, moss=.12 if i in (0, 5) else (.62 if sh > .55 else .22), worn=1.0 if i in (0, 5) else .45, dens=1.1, light=.3)
            if L0:
                for e_, sg in ((0, -1), (-1, 1)): c = P[e_]; t = np.array([-np.sin(a[e_]), np.cos(a[e_]), 0]) * sg; A(geo.disk(c.mean(0), c, t, 'stone', frame()), 'we.capend', dens=0.4, moss=.45, light=.6)
                q = np.array([(29.5, 31.4), (29.3, 35.0 + .35 * rn.rand()), (36.9, 34.85 + .35 * rn.rand()), (37.1, 31.6)]); w_ = np.array([ed[i] - gap[i] - .02, ed[i] + gap[i] + .02]); f = geo.surface(np.stack([cy(np.full(2, r), w_, np.full(2, z)) for r, z in q], 1), 'stone', frame(tone=.2)); f.F = f.F if f.face_normals()[:, 2].sum() > 0 else f.F[:, ::-1]; A(f.recompute_normals(80), 'we.fill', dens=.7, moss=.85, light=.7)          # earth and moss washed into the joint
    else: A(geo.lathe([(29, 31), (29, 36), (37.8, 36), (37.8, 31)], [0, 0, 9, 6][lod], 'stone'), 'we.capf', dens=0.4, moss=.3, light=.45)
    n = [16, 12, 9, 6][lod]; I = geo.lathe([(29.3, 13), (29.2, 31.35)], n, 'stone'); I.F = I.F[:, ::-1]; I.N = -I.N; A(I, 'we.in', hf='wellring', dens=0.75, wet=1.0, moss=.45); A(geo.disk((0, 0, 14.0), [(29.4 * np.cos(t), 29.4 * np.sin(t), 14.0) for t in np.linspace(0, 2 * np.pi, n, endpoint=False)], (0, 0, 1), 'water', frame()), 'we.water', dens=0.6)
    if L0:                                                               # half a coconut shell on a stick, left on the coping
        q = np.array([33.0 * np.cos(2.35), 33.0 * np.sin(2.35), 38.35]); sh = geo.lathe([(0.0, -2.5), (1.9, -1.7), (2.5, 0), (2.2, .05), (0, -1.9)], 8, 'shell').transform(rot('y', 10), q); A(sh, 'we.shell'); A(pole([q + [1.9, -.6, -.5], q + [6.0, -5.2, -1.0], q + [9.6, -9.4, -1.75]], .42, 4, 'wood', 6, caps=(False, True)), 'we.stick', seed=11)
    # windlass: forked posts from the ground up through the coping, a roller on an axle, crank, rope and stave bucket
    for s in (-1, 1):
        A(hewn(0, s * 36.7, [2.6, 20, 37, 64, 88] if L0 else [0, 88 if lod < 3 else 92.5], 5.6, 5.9, 3 + s, ch=.9 if L0 else 0, wob=.22 if L0 else 0, taper=.13), 'we.post%d' % (s > 0), seed=1 + s)
        if L0:                                                           # footing stone
            f = np.array([(-8.2, 35.5), (-7.0, 39.2), (-2.5, 40), (4.0, 39.7), (7.4, 38.6), (8.4, 35.5)]) * [s, s]; P = np.stack([np.column_stack([f, np.zeros(6)]), np.column_stack([f * [.97, .996], 2.0 + .5 * np.cos(np.arange(6) * 2.2)]), np.column_stack([f * [.80, .982], np.full(6, 3.2)]), np.column_stack([f * [.8, 0] + [0, s * 34.5], np.full(6, 3.1)])], 1); g = geo.surface(P, 'stone', frame(tone=.35 + .3 * (s > 0))); g.F = g.F if g.face_normals()[:, 2].sum() > 0 else g.F[:, ::-1]; A(g.recompute_normals(60), 'we.foot%d' % (s > 0), moss=.8, seed=31 + s)
        if lod < 3:
            for x in (-1, 1): b = bevel_box(-1.3, -2.1, 0, 1.3, 2.1, 12.8, .4, 'wood', frame(R=rot('y', -90), seed=7), skip=('-z',)) if L0 else plain_box(-1.3, -2.1, 0, 1.3, 2.1, 12.8, 'wood', 'we.forkf', frame(R=rot('y', -90), seed=7)['R'], skip=('-z',)); A(b.transform(rot('y', x * 15), (x * 1.9, s * 36.5, 83.8)), 'we.fork' + 'f' * (lod > 0), seed=3, dens=1.0 if L0 else .4)
            A(lashing((0, s * 36.6, 84.5), (0, 0, 1), 3.35 if L0 else 3.5, 4, 0.9, 'rope', sides=8) if L0 else geo.tube([(0, s * 36.6, 82.7), (0, s * 36.6, 86.3)], 3.65, [0, 6, 5][lod], 'rope', frame(), caps=False), 'we.lash', turns=4)
    k = [14, 7, 5, 3][lod]; A(pole([(0, -40, 91.8), (0, 40, 91.8)], 1.9, [8, 6, 5, 3][lod], 'wood', 5, caps=(lod < 2, lod < 2)), 'we.axle', seed=4); T_ = lambda q: q.transform(rot('x', 90), (0, 0, 91.8))
    if lod < 3:
        for s in (-1, 1): q = T_(geo.lathe([(1.7, -12), (4.45, -12), (4.8, -11.3), (4.4, -3.2)] if L0 else [(1.7, -12), (4.7, -12), (4.4, -3.2)], k, 'wood', frame(R=rot('y', -90), seed=6))); A(q.transform(rot('z', 180 * (s > 0)), (0, 0, 0)), 'we.roll', seed=5)                                          # the log under the rope is one piece; its middle is never seen
        z_ = np.linspace(-3.9, 3.9, 13); A(T_(geo.lathe([(4.62 + .82 * (i % 2), z) for i, z in enumerate(z_)] if L0 else [(4.4, -3.9), (5.35, -3.5), (5.35, 3.5), (4.4, 3.9)], k, 'rope')), 'we.coil', turns=6)
        A(bevel_box(-1.0, 24, 91.8 - 1.2, 11.5, 25.8, 91.8 + 1.2, .3, 'wood', frame(seed=8)) if L0 else plain_box(-1.0, 24, 90.6, 11.5, 25.8, 93, 'wood', 'x', seed=8), 'we.arm' + 'f' * (lod > 0), seed=6, dens=1.0 if L0 else .4); A(pole([(10, 25, 91.8), (10, 15.5, 91.8)], 0.95, [7, 4, 3][lod], 'wood', 9), 'we.crank', seed=7)
    A(pole([(5.2, 0, 91.5), (5.0, 0, 72), (4.9, .2, [57.2, 56.0, 49.0, 49.0][lod])], 0.55, 5 if lod == 0 else 3, 'rope', caps=(False, False)), 'we.rope')
    bx = np.array([4.9, 0, 37.5]); nb = [12, 9, 6, 4][lod]; o = geo.lathe([(0, 0), (5.2, 0), (6.7, 12.4)], nb, 'wood', frame(R=rot('y', -90), seed=4)); A(o.recompute_normals(40).transform(None, bx), 'we.buck' if lod < 2 else 'we.buckf', seed=8, hf='staves', dens=1.0 if lod < 2 else .5)
    if lod < 2:
        i_ = geo.lathe([(5.9, 12.4), (4.7, 3.0), (0, 3.0)], nb, 'wood', frame(R=rot('y', -90), seed=4)); i_.F = i_.F[:, ::-1]; A(i_.recompute_normals(40).transform(None, bx), 'we.buckin', seed=8, hf='staves'); A(geo.surface(np.array([[bx + [r * np.cos(t), r * np.sin(t), 12.4] for r in (6.7, 5.9)] for t in np.linspace(0, 2 * np.pi, nb + 1)]), 'wood', frame()), 'we.lip')
        m.charts[-1]['name'] = 'we.lip.0'
        for z, r in ((2.6, 5.66), (9.4, 6.48)): A(geo.lathe([(r, z), (r + .16, z + 1.3)], nb, 'iron').transform(None, bx), 'we.hoop')
        t = np.linspace(0, np.pi, 7 if lod == 0 else 4); A(pole(np.stack([bx[0] + 0 * t, 6.5 * np.cos(t), bx[2] + 11.6 + 8.2 * np.sin(t)], 1), 0.38, 4 if lod == 0 else 3, 'iron', caps=(False, False)), 'we.bail')
        if lod == 0: A(lashing((4.9, 0, 57.6), (0, 0, 1), 0.95, 3, 0.7, 'rope', sides=5, name='we.knot'))
    else: A(geo.disk(bx + [0, 0, 12.2], [bx + [6.66 * np.cos(t), 6.66 * np.sin(t), 12.35] for t in np.linspace(0, 2 * np.pi, nb, endpoint=False)], (0, 0, 1), 'black', frame()), 'we.buckt')
    q = m.V[:, 2] < 0; m.V[q, 2] = 0; return K.fit0(m, lod, (-38, -40, 0), (38, 40, 96.3))
K.HF['staves'] = lambda u, v: -0.22 * np.exp(-(((np.asarray(u) * 14) % 1.0 - 0.5) / 0.05) ** 2)


# ---------------------------------------------------------------- spirit shrine
def _petals(w, h, n, seed):
    r = Relief(w, h, 10)
    for i in range(n): r.leaf((i + .5) * w / n, 0.1, h * .95, w / n * .98, 90, 0.5)
    r.rect(0, h * .93, w, h, .35, .1); r.weather(0.25, seed, 0.3); return r.get()
K.HF['lotusband'] = _petals(40, 5, 9, 3)


def shrine(lod):
    m = geo.Mesh(); A = lambda x, n=None, **k: m.add(named(x, n, **k) if n else x); L0 = lod == 0; bv = 0.6 if L0 else 0.05
    # pedestal of rendered brick: plinth, waisted die with a sunk panel each side, spreading cornice with a band of lotus petals
    A(bevel_box(-20, -20, 0, 20, 20, 5, bv, 'plaster', skip=('-z',)), 'sh.plinth', dens=.8); A(bevel_box(-17.6, -17.6, 5, 17.6, 17.6, 9, bv, 'plaster', skip=('-z',)), 'sh.step', dens=.8); A(bevel_box(-15, -15, 9, 15, 15, 37, bv, 'plaster', skip=('-z', '+z')), 'sh.die' if L0 else 'sh.dief', **({} if L0 else dict(hf='diepan', dens=.45)))
    if L0:
        for a in (0, 90, 180, 270): A(bevel_box(-11, -15.8, 12.5, 11, -14.8, 33, .45, 'plaster', frame(), skip=('+y',)).transform(rot('z', a)), 'sh.pan', dens=.6)
    for a in (0, 90, 180, 270):
        u = np.linspace(-1, 1, 2); P = np.array([[[x * w, -w, z] for w, z in ((15.0, 36.4), (18.6, 41.2))] for x in u]); s = geo.surface(P, 'plaster', frame()); s.F = s.F if (s.face_normals()[:, 1]).sum() < 0 else s.F[:, ::-1]; A(s.recompute_normals(40).transform(rot('z', a)), 'sh.lotus', hf='lotusband')
    A(bevel_box(-22, -20, 41, 22, 20, 44.2, bv, 'plaster', skip=() if L0 else ('-z',)), 'sh.slab'); A(bevel_box(-24, -20.8, 44.2, 24.6, 20.8, 48, bv, 'plaster'), 'sh.slab2')
    # the house: timber sill and corner posts, red boarded walls, front open under a carved arch
    fx = 17.0
    for sy in (-1, 1):
        for x in (-16.4, fx - 1.4): A(bevel_box(x - 1.7, sy * 13.8 - 1.7, 48, x + 1.7, sy * 13.8 + 1.7, 84, .35 if L0 else .05, 'red', frame(R=rot('y', -90), seed=4), skip=('-z',) if L0 else ('-z', '+z')), 'sh.post', seed=2) if lod < 2 else A(plain_box(x - 1.7, sy * 13.8 - 1.7, 48, x + 1.7, sy * 13.8 + 1.7, 84, 'red', 'sh.postf', R=rot('y', -90), skip=('-z', '+z')), 'sh.postf', dens=.8)
        w = named(bevel_box(-15, -13.6, 48, 14, -12.4, 84, .1, 'red', frame(R=rot('y', -90), seed=6), skip=('-z', '+z', '-x', '+x') + (('+y',) if lod > 1 else ())), 'sh.wall', seed=3, hf='boards'); A(w if sy < 0 else flip_y(w))          # mirrored: both outsides wear the same weather
        if lod < 3: A(plain_box(-18.0, sy * 13.8 - 1.0, 83.9, fx + .2, sy * 13.8 + 1.0, 86.2, 'dark', 'x', skip=('-z',)), 'sh.plate', seed=8, dens=.5)                                    # wall plate under the roof
    A(bevel_box(-17.0, -12.4, 48, -15.6, 12.4, 84, .1, 'red', frame(R=rot('y', -90), seed=7), skip=('-z', '+z', '-y', '+y')), 'sh.back', seed=4, hf='boardsu')
    if lod < 2:
        A(bevel_box(-15.6, -12.4, 48, fx + 1, 12.4, 49.4, .1, 'wood', frame(seed=8), skip=('-z', '-x', '-y', '+y')), 'sh.floor')
        A(bevel_box(-15.6, -12.4, 82.4, fx, 12.4, 83.6, .1, 'dark', frame(seed=9), skip=('+z', '-x', '-y', '+y', '+x')), 'sh.ceil', dens=.4)
    if lod < 2:
        for sy in (-1, 1):                                                   # arch spandrels with a scroll each, door sill, hanging fascia
            y = np.linspace(10.4, 0, 9 if L0 else 5); z = 78.5 - 9.5 * (y / 10.4) ** 2.2; pl = np.vstack([[[12.2, 82.6], [12.2, 51.0], [10.4, 51.0]], np.stack([y, z], 1), [[0, 82.6]]]) * [sy, 1]; g = geo.prism(pl, -0.6, 0.6, 'arch', frame(R=rot('x', 90), seed=11)); A(g.transform(rot('z', 90), (fx - .4, 0, 0)), 'sh.arch%d' % (sy > 0), seed=5)
        A(bevel_box(fx - 1.6, -12.2, 48, fx + .8, 12.2, 51.6, .3 if L0 else .05, 'red', frame(R=rot('z', 90), seed=12), skip=('-z',)), 'sh.sill', seed=6)
        A(bevel_box(fx - .2, -15.4, 80.2, fx + 1.3, 15.4, 83.8, .25 if L0 else .05, 'gold', frame(), skip=('-x',)), 'sh.fascia', hf='fret')
    else: g = geo.surface(np.array([[[fx + .9, y, z] for z in (48, 83.8)] for y in (-15.4, 15.4)]), 'front', frame(R=rot('y', -90), seed=11)); g.F = g.F if g.face_normals()[:, 0].sum() > 0 else g.F[:, ::-1]; A(g.recompute_normals(10), 'sh.front', dens=.7)
    for g_ in (-1, 1): A(plain_box(-16.8, -13.4, 83.4, 16.8, 13.4, [88.0, 88.2, 88.0, 90.4][lod], 'dark', 'sh.topf', R=Rz_, skip=('-y', '+y', '-z', '+z', '-x' if g_ > 0 else '+x'), seed=8, dens=.5))                              # board over front and back, up into the roof: no slit of sky
    # roof: two swept slopes of half-round tiles, corners lifted, ridge with two flames and a pearl
    nu, nv = [(12, 4), (6, 3), (4, 2), (2, 1)][lod]; Y = np.linspace(-1, 1, nu + 1); T = np.linspace(0, 1, nv + 1)
    def rf(y, t, s, d=0.0):
        k = np.abs(y) ** 3.5; return np.stack([s * (1.2 + (30.6 + 2.9 * k) * t), y * (25.0 + 3.2 * t), 100.0 - 15.6 * (1 - np.clip(1 - t, 0, 1) ** 1.7) + 6.6 * k * t ** 2.2 + d], -1)
    def rs(y, t, s, d=0.0):                                              # a point on the sheet as built (chords), so that nothing laid on it dips under
        i = np.clip(np.searchsorted(Y, y) - 1, 0, nu - 1); k = (y - Y[i]) / (Y[i + 1] - Y[i]); return rf(np.full(len(t), Y[i]), t, s, d) * (1 - k) + rf(np.full(len(t), Y[i + 1]), t, s, d) * k
    for s in (-1, 1):
        YY, TT = np.meshgrid(Y, T, indexing='ij'); g = geo.surface(rf(YY, TT, s), 'tile', frame()); g.F = g.F if g.face_normals()[:, 2].sum() > 0 else g.F[:, ::-1]; A(g.recompute_normals(75), 'sh.roof', hf='tiles')
        u = geo.surface(rf(YY, TT, s, -1.6), 'dark', frame()); u.F = u.F if u.face_normals()[:, 2].sum() < 0 else u.F[:, ::-1]; A(u.recompute_normals(75), 'sh.under', dens=.5)
        e = geo.surface(np.stack([rf(Y, 0 * Y + 1, s), rf(Y, 0 * Y + 1, s, -1.6)], 1), 'tile', frame()); e.F = e.F if (e.face_normals()[:, 0] * s).sum() > 0 else e.F[:, ::-1]; A(e, 'sh.eave', dens=.8)
        for g_ in (-1, 1): e = geo.surface(np.stack([rf(0 * T + g_, T, s), rf(0 * T + g_, T, s, -1.6)], 1), 'tile', frame()); e.F = e.F if (e.face_normals()[:, 1] * g_).sum() > 0 else e.F[:, ::-1]; A(e, 'sh.verge', dens=.8)
        if lod < 2:
            for i, y in enumerate(np.linspace(-0.92, 0.92, 13)):                # cover tiles down the slope, half round, each run ending in a moulded disc
                c = rs(y, np.array([.02, .25, .5, .75, 1.012] if L0 else [.02, .333, .667, 1.01]), s, .12); t = np.gradient(c, axis=0); t /= np.linalg.norm(t, axis=1, keepdims=True); up = np.cross(t, [0, 1.0, 0]) * (-s); up *= np.sign(up[:, 2:]); a = np.radians(np.linspace(-14, 194, 7 if L0 else 3)); r = 1.08 if L0 else 1.25
                g = geo.surface(np.stack([c + r * (np.cos(q) * np.array([0, 1.0, 0]) + np.sin(q) * up) for q in a]), 'tile', frame(tone=hash01(i, 3))); g.F = g.F if (g.face_normals() * up.mean(0)).sum() > 0 else g.F[:, ::-1]; A(g.recompute_normals(80), 'sh.rib%d' % (i % 3), hf='ribj', dens=1.1)
                if L0:
                    o, n = c[-1] + up[-1] * .12, t[-1]; a = np.linspace(0, 2 * np.pi, 10, endpoint=False); ring = lambda r_, d: o + n * d + r_ * (np.cos(a)[:, None] * np.array([0, 1.0, 0]) + np.sin(a)[:, None] * up[-1]); d = geo.disk(o + n * .30, ring(1.26, .30), n, 'tile', frame(tone=.4)); A(d, 'sh.disc', hf='antefix', dens=1.6)
                    b = geo.surface(np.stack([np.vstack([q, q[:1]]) for q in (ring(1.20, -.35), ring(1.26, .30))], 1), 'tile', frame(tone=.4)); b.F = b.F if ((b.V[b.F].mean(1) - o) * b.face_normals()).sum() > 0 else b.F[:, ::-1]; A(b.recompute_normals(60), 'sh.rim', dens=.8)
        if lod < 2:
            for g_ in (-1, 1):                                                 # hip ridge: follows the verge, then leaves the roof in a thinning upward curl
                c = rf(np.full(5 if L0 else 4, g_ * .975), np.linspace(0, .93, 5 if L0 else 4), s, .9); q = np.array([(1.45, .30, 1.3), (2.35, .45, 3.2), (2.25, .5, 5.1), (1.35, .35, 6.3)] if L0 else [(1.7, .4, 2.0), (2.0, .4, 5.6)]) * [s, g_, 1]; rr = [1.25, 1.25, 1.3, 1.35, 1.3, 1.08, .78, .48, .16] if L0 else [1.3, 1.3, 1.35, 1.4, 1.0, .3]; A(pole(np.vstack([c, c[-1] + q]), None, 7 if L0 else 4, 'tile', rr=rr, caps=(False, L0)), 'sh.hip', hf='ribj')
    A(bevel_box(-1.9, -26.0, 98.4, 1.9, 26.0, 101.6, .5 if L0 else .1, 'plaster', frame(), skip=('-z',)), 'sh.ridge', dens=.8)
    if True:                                                             # gable boards cut to the curve of the roof, no gap over them
        X = np.array([[17.0, 12.5, 7.0], [17.0, 9.0], [17.0, 9.0], [17.0]][lod]); zz = [float(rf(np.array(0.), np.array((x - 1.2) / 30.6), 1, -1.3)[2]) for x in X]; pl = [(17.0, 84), *zip(X, zz), (0.0, 98.6), *zip(-X[::-1], zz[::-1]), (-17.0, 84)]
        for g_ in (-1, 1): A(geo.prism(pl, -.7, .7, 'plaster', frame()).transform(None, (0, g_ * 13.4, 0)), 'sh.gable', dens=.7)
        for g_ in (-1, 1) if lod < 3 else (): z = np.linspace(0, 1, 5 if L0 else 3); A(pole(np.stack([0 * z, g_ * (25.4 - 3.4 * np.sin(z * 2.7)), 101 + 3.0 * z], 1), None, 6 if L0 else 3, 'plaster', rr=(1.7 * (1 - z) ** .7 + .18)), 'sh.flame')
        A(geo.lathe([(1.5, 101.4), (1.0, 102.0), (1.55, 102.9), (1.2, 103.7), (0, 104.0)], 8 if L0 else 4, 'gold'), 'sh.pearl', hf='gilt') if lod < 3 else None
    # inside and on the ledge: tablet, candlesticks, incense bowl, fruit, flowers
    if lod < 2:
        A(bevel_box(-6.5, -7, 49.4, -1.5, 7, 55.4, .3 if L0 else .05, 'red', frame(R=rot('z', 90), seed=13), skip=('-z', '-x')), 'sh.altar', seed=7); A(bevel_box(-5.6, -3.6, 55.4, -4.4, 3.6, 68.5, .3 if L0 else .05, 'gold', frame(), skip=('-x', '-z')), 'sh.tablet', hf='tablet', light=.75); m.charts = [dict(c_, name=c_['name'].replace('sh.tablet', 'sh.tablet2')) for c_ in m.charts]
        A(geo.lathe([(1.6, 48), (1.9, 48.4), (3.3, 49.6), (3.6, 51.6), (3.0, 53.0), (3.3, 53.6), (2.7, 53.5), (2.5, 52.6), (0, 52.6)], 10 if L0 else 6, 'bowl').transform(None, (20.4, 0, 0)), 'sh.pot')
    if lod == 1:                                                         # the two vases with their orange still show at the switch
        for s in (-1, 1): A(geo.lathe([(1.0, 0), (1.7, 1.6), (.8, 4.4), (.9, 5.0)], 5, 'porcelain').transform(None, (20.0, s * 12.4, 48)), 'sh.vase'); A(geo.lathe([(.5, 5.2), (2.5, 7.6), (1.8, 8.8), (0, 9.1)], 5, 'petal').transform(None, (20.0, s * 12.4, 48)), 'sh.flower')
    if L0:
        A(geo.disk((20.4, 0, 52.9), [(20.4 + 2.7 * np.cos(t), 2.7 * np.sin(t), 52.8) for t in np.linspace(0, 2 * np.pi, 8, endpoint=False)], (0, 0, 1), 'ash', frame()), 'sh.ash'); r = np.random.RandomState(4)
        for k in range(7): a = r.uniform(-1.4, 1.4, 2); l = r.uniform(6, 10); A(pole([(20.4 + a[0] * .6, a[1] * .8, 52.6), (20.4 + a[0] * 1.5, a[1] * 1.7, 52.6 + l)], 0.13, 3, 'incense', caps=(False, False)), 'sh.stick')
        for s in (-1, 1):
            A(geo.lathe([(1.5, 0), (1.4, .5), (.4, .9), (.5, 3.2), (.9, 3.7), (.45, 4.0), (.4, 6.4), (0, 6.6)], 6, 'brass2').transform(None, (-3.8, s * 5.2, 55.4)), 'sh.candle2'); A(geo.lathe([(1.0, 0), (1.7, 1.6), (1.5, 3.4), (.8, 4.4), (1.1, 5.0), (.5, 5.0)], 7, 'porcelain').transform(None, (20.0, s * 12.4, 48)), 'sh.vase')
            for k in range(5): a = k * 1.26 + s; q = np.array([20.0 + 1.6 * np.cos(a), s * 12.4 + 1.6 * np.sin(a), 48 + 7.6 + .7 * (k % 2)]); A(pole([(20.0, s * 12.4, 52.6), q], .12, 3, 'leaf', caps=(False, False)), 'sh.stem'); A(geo.lathe([(0, -.4), (1.0, .1), (.8, .7), (0, .9)], 5, 'petal').transform(euler(0, 0, 20 * (k - 2)), q), 'sh.flower')
        A(bowl((20.2, 6.4, 48), 3.3, 1.3, 'porcelain', 'sh.dish', 9))
        for x, y, z in ((-1.2, -.8, 1.9), (1.2, -.7, 1.9), (0, 1.3, 1.9), (0, 0, 3.5)): A(geo.lathe([(0, -1.2), (.95, -.75), (1.25, 0), (.95, .8), (0, 1.1)], 6, 'fruit').transform(None, (20.2 + x, 6.4 + y, 48.2 + z)), 'sh.fruit')
        A(bowl((20.4, -6.2, 48), 1.3, 1.6, 'porcelain', 'sh.cup', 7)); A(bowl((20.8, -8.9, 48), 1.3, 1.6, 'porcelain', 'sh.cup', 6))
    return K.fit0(m, lod, (-35.3, -29.3, 0), (35.3, 29.3, 104))
K.HF['boards'] = lambda u, v: -0.18 * np.exp(-(((np.asarray(v) * 6) % 1.0 - 0.5) / 0.035) ** 2)
def _diepan(u, v):
    x, z = np.abs(np.asarray(u) - .5), np.abs(np.asarray(v) - .5); d = np.maximum(x / .37, z / .37); return np.where(d < 1, .5, 0.0) - .5 * np.exp(-((d - 1.04) / .03) ** 2)
K.HF['diepan'] = _diepan; K.HF['gilt'] = lambda u, v: .22 + 0 * np.asarray(u)
K.HF['boardsu'] = lambda u, v: K.HF['boards'](v, u)
K.HF['tiles'] = lambda u, v: -0.35 * ((np.asarray(v) * 9) % 1.0) + 0.0 * np.asarray(u)
K.HF['ribj'] = lambda u, v: -0.30 * ((np.asarray(v) * 9) % 1.0)
def _antefix():
    r = Relief(2.2, 2.2, 30); r.blob(1.1, 1.1, .34, .34, .3)
    for i in range(6): r.leaf(1.1 + .34 * np.cos(i * 1.047), 1.1 + .34 * np.sin(i * 1.047), .52, .5, i * 60, .22)
    return r.get()
K.HF['antefix'] = _antefix()
def _fret(w, h):
    r = Relief(w, h, 14); r.rect(0, 0, w, .5, .3, .1); r.rect(0, h - .5, w, h, .3, .1)
    for i in range(8): x = (i + .5) * w / 8; r.scroll(x - .8, h / 2, 1.05, 1.3, 200, .3, .32); r.scroll(x + .8, h / 2, 1.05, 1.3, -20, .3, .32, cw=-1)
    return r.get()
K.HF['fret'] = lambda u, v, f=_fret(30, 3.6): f(u, v)
def _tablet():
    r = Relief(7.2, 13.1, 14); r.rect(.2, .2, 7.0, 12.9, .3, .2); r.rect(1.1, 1.3, 6.1, 10.6, -.15, .15, op='add'); r.scroll(2.1, 11.7, .9, 1.2, 180, .28, .5); r.scroll(5.1, 11.7, .9, 1.2, 0, .28, .5, cw=-1); r.blob(3.6, 12.0, .7, .7, .5)
    for i in range(4): r.stroke([(3.6 - .5, 9.4 - 2 * i), (3.6 + .5, 9.4 - 2 * i)], .28, .22); r.stroke([(3.6, 10.0 - 2 * i), (3.6, 8.7 - 2 * i)], .25, .22)
    return r.get()
K.HF['tablet'] = _tablet()


# ---------------------------------------------------------------- village school
def louvres(u, v):
    """framed shutter leaf: two louvred fields, a lock rail between them; chart u across, v up (22 x 44 u)"""
    x, z = np.asarray(u) * 22, np.asarray(v) * 44; ins = (np.abs(x - 11) < 8.4) & (((z > 3) & (z < 19.6)) | ((z > 23.4) & (z < 41.2))); return np.where(ins, -.62 + .55 * ((z / 1.75) % 1), 0.0)
K.HF['louvre'] = louvres
K.HF['planks'] = lambda u, v: -.22 * np.exp(-(((np.asarray(u) * 5) % 1.0 - .02) / .045) ** 2) + .05 * hash01(np.floor(np.asarray(u) * 5).astype(int), 4)
def _vent():
    r = Relief(40, 18, 12); r.rect(0, 0, 40, 18, .9, .2); r.H[:] = .9
    for i in range(5):
        for j in range(2):
            x, y = 4 + 8 * i, 4.6 + 8.8 * j; r.rect(x - 3.5, y - 3.8, x + 3.5, y + 3.8, .22, .15, op='min'); r.stroke([(x - 3.4, y - 3.6), (x + 3.4, y + 3.6)], .75, .75, p=.3); r.stroke([(x - 3.4, y + 3.6), (x + 3.4, y - 3.6)], .75, .75, p=.3); r.blob(x, y, 1.7, 1.8, .9, p=.2)
    return r.get()
K.HF['vent'] = _vent()


def school_paint(ctx):
    """blue-green oil paint of the school's doors and shutters: chalky, crazed, peeled off the lower rails and round the hands' reach"""
    o = wood_grey(ctx); m = H.n3(ctx, .28, 5, 351); g = fbm(ctx.L[:, 0] * .10, ctx.L[:, 1] * 2., ctx.L[:, 2] * 2., 3, seed=352); low = ss_(.35, 0, ctx.T[:, 1]); h = K.hf_of(ctx); p = ss_(.63, .54, m + .20 * g + .30 * ctx.edge + .20 * low - K.cparam(ctx, 'keep') * (1 - .7 * ss_(.16, .03, ctx.T[:, 1]))); c = H.mix(H.c3(.145, .235, .225), H.c3(.275, .355, .325), ss_(.3, .75, H.n3(ctx, .10, 4, 353) + .1 * g)) * (.88 + .22 * (g * .5 + .5))[:, None]
    dk = np.clip(ctx.cav * .7 + .75 * ss_(-.15, -.6, h), 0, 1); c = H.mix(c, H.c3(.045, .055, .05), .8 * dk); run = ss_(.55, .8, H.n3(ctx, .7, 3, 354, sz=.04)); c = c * (1 - .22 * run)[:, None]; c = H.mix(c, H.c3(.30, .225, .16), .35 * low * ss_(.35, .7, m)); o['color'] = H.mix(o['color'] * (1 - .6 * dk)[:, None], np.clip(c * (.55 + .45 * ctx.ao)[:, None], 0, 1), .95 * p); o['rough'] = o['rough'] * (1 - p) + .70 * p; o['height'] = o['height'] * (1 - .5 * p) + .5 * h * p + .03 * p; return o


def chalkboard(ctx):
    """black-painted boards, wiped a thousand times: grey chalk haze in arcs, the last lesson half rubbed out"""
    im = BOARDS['lesson']; u, v = ctx.T[:, 0], ctx.T[:, 1]; hh, ww = im.shape; k = im[np.clip(((1 - v) * hh).astype(int), 0, hh - 1), np.clip((u * ww).astype(int), 0, ww - 1)]; n, f = H.n3(ctx, .07, 5, 361), H.n3(ctx, .8, 3, 362); hz = ss_(.35, .8, fbm(u * 5 + v * 3, v * 9 - u * 2, 0., 4, seed=363) * .5 + .5); c = H.mix(H.c3(.045, .055, .05), H.c3(.20, .21, .20), .42 * hz + .2 * (n - .5)); c = H.mix(c, H.c3(.72, .72, .68), k * np.clip(1.25 * f + .1 - .35 * hz, 0, 1)); return dict(color=c * (.6 + .4 * ctx.ao)[:, None], rough=np.full(ctx.n, .78), metal=np.zeros(ctx.n), height=.01 * f)


def name_board(ctx):
    """the school's name, brushed by hand on whitewashed boards"""
    im = BOARDS['name']; u, v = ctx.T[:, 0], ctx.T[:, 1]; hh, ww = im.shape; k = im[np.clip(((1 - v) * hh).astype(int), 0, hh - 1), np.clip((u * ww).astype(int), 0, ww - 1)]; n, f = H.n3(ctx, .16, 5, 371), H.n3(ctx, 1.1, 4, 372); st = ss_(.5, .8, H.n3(ctx, .6, 4, 373, sz=.05)); pl = ss_(.68, .73, n + .10 * (f - .5) + .2 * ctx.edge); c = H.mix(H.c3(.60, .575, .50), H.c3(.46, .43, .35), st * .7 + .4 * (n - .4)); c = H.mix(c, H.c3(.14, .20, .235), k * np.clip(1.5 - 1.1 * f, 0, 1) * .92); c = H.mix(c, H.c3(.345, .32, .275) * (.8 + .4 * f)[:, None], pl); c = c * (1 - .35 * (np.abs((v * 2) % 1 - .5) > .485))[:, None]; return dict(color=np.clip(c * (.6 + .4 * ctx.ao)[:, None], 0, 1), rough=np.full(ctx.n, .85), metal=np.zeros(ctx.n), height=-.05 * pl + .02 * f)


BOARDS = {}
def _boards():
    im = Image.new('L', (768, 144), 0); d = ImageDraw.Draw(im)
    for t, y, s in (('TRƯỜNG TIỂU HỌC', 6, 66), ('BÌNH AN', 78, 54)): f = MG.font(['arialbd.ttf', 'DejaVuSans-Bold.ttf'], s); d.text(((768 - d.textlength(t, font=f)) / 2, y - s * .06), t, fill=255, font=f)
    BOARDS['name'] = np.asarray(im, np.float32) / 255; im = Image.new('L', (900, 540), 0); d = ImageDraw.Draw(im); f = MG.font(['ariali.ttf', 'DejaVuSans-Oblique.ttf', 'DejaVuSans.ttf'], 62); g = MG.font(['ariali.ttf', 'DejaVuSans-Oblique.ttf', 'DejaVuSans.ttf'], 54); r = np.random.RandomState(7)
    for i, t in enumerate(('a  ă  â  b  c  d  đ', 'mẹ  bé  nhà  tre')): d.text((60 + 6 * i, 70 + 105 * i), t, fill=255, font=f)
    for i, t in enumerate(('3 + 4 = 7', '8 - 5 = 3', '6 + 2 =')): d.text((500 + r.randint(-6, 6), 285 + 70 * i), t, fill=225, font=g)
    d.line([(60, 285), (430, 278)], 200, 4); P = [(110, 470), (110, 390), (175, 335), (245, 390), (245, 470), (110, 470)]; d.line(P, 230, 5); d.line([(110, 390), (245, 390)], 230, 5); d.rectangle((160, 420, 192, 470), outline=220, width=4); d.line([(320, 472), (322, 380), (300, 340), (322, 380), (350, 345), (322, 380), (322, 335)], 220, 5); BOARDS['lesson'] = np.asarray(im, np.float32) / 255
_boards()


def sweep(p0, p1, out, rows, key, u0=0.0, mit=(0, 0), v_top=SCH_V, SU=SCH_U, SV=SCH_V, angle=35):
    """wall moulding from p0 to p1 (plan points on the wall face): rows = [(z, stand-off)], mit = how far each end runs on per unit of
    stand-off (1 = mitred outer corner). Mapped like the wall behind it"""
    p0, p1, o = np.asarray(p0, float), np.asarray(p1, float), np.asarray(out, float); d = p1 - p0; L = np.linalg.norm(d); d = d / L; P = np.array([[np.append(p0 - d * mit[0] * s + o * s, z) for z, s in rows], [np.append(p1 + d * mit[1] * s + o * s, z) for z, s in rows]]); s0 = p0 @ d
    zz = np.array([z for z, s in rows]); vv = (v_top - zz) / SV; vv = vv + np.concatenate([[0], np.cumsum(np.where(np.abs(np.diff(zz)) < .3, .008, 0))]); return tgrid(P, key, [[((q / SU) + u0, v) for v in vv] for q in (s0, s0 + L)], np.append(o, .01), angle)


def tbox(x0, y0, z0, x1, y1, z1, mat, name, L0, r=.35, R=None, seed=1, skip=(), **k): return named(bevel_box(x0, y0, z0, x1, y1, z1, r if L0 else .03, mat, frame(R=R, seed=seed), skip=skip), name, seed=seed, **k)


def plain_box(x0, y0, z0, x1, y1, z1, mat, name, R=None, skip=(), seed=1, **k):
    """12-triangle box for things nobody can walk up to"""
    m = geo.Mesh(); lo, hi = np.array([x0, y0, z0], float), np.array([x1, y1, z1], float)
    for a in range(3):
        for s in (-1, 1):
            if ('-' if s < 0 else '+') + 'xyz'[a] in skip: continue
            b, c = [(1, 2), (0, 2), (0, 1)][a]; P = np.zeros((2, 2, 3)); P[..., a] = (lo if s < 0 else hi)[a]; P[0, :, b] = lo[b]; P[1, :, b] = hi[b]; P[:, 0, c] = lo[c]; P[:, 1, c] = hi[c]; g = geo.surface(P, mat, frame(R=R, seed=seed)); f = np.zeros(3); f[a] = s
            if (g.face_normals() @ f).sum() < 0: g.F = g.F[:, ::-1]
            m.add(g.recompute_normals(10))
    m.parts = m.parts[:1]; m.FP[:] = 0; return named(m, name, seed=seed, **k)


def cleared(m):
    """MV_TV_COLLISION=1 (see p_village.specs): the school's hulls in the air go, and with them what was put there to fill them: drum, basin, yard altar"""
    import os
    from build_prop import submesh
    if os.environ.get('MV_TV_COLLISION', '0') != '1': return m
    V = m.V[m.F]; gone = np.zeros(len(m.F), bool)
    for lo, hi in (((174, 2, -1), (199, 29, 72)), ((122, -136, -1), (146, -111, 48)), ((-67, 145, -3), (-47, 167, 90))): gone |= ((V >= lo) & (V <= hi)).all((1, 2))
    m = m.copy(); m.F, m.FC, m.FP = m.F[~gone], m.FC[~gone], m.FP[~gone]; return submesh(m, list(np.unique(m.FC)))


def school(lod):
    """two-room village school from the French years: brick under cement render and ochre wash, a bare cement dado, pilasters, louvred shutters, a
    barred double door, corrugated iron nailed on sawn purlins, pierced vent blocks in the gables; schoolroom with its blackboard seen through
    the one open leaf a side. In the yard: the bell on its post, the school drum, a wash stand, a shelf altar on a post, fallen brick"""
    m = geo.Mesh(); L0 = lod == 0; near = lod < 2; A = lambda x, n=None, **k: m.add(named(x, n, **k) if n else x); hl, hw, H, rz = 150.0, 100.0, 110.0, 156.0; rx = rot('x', 90); T = 7.0; Rz, Ry = rot('z', 90), rot('y', -90)
    # walls: (origin, along, out, half length, holes, picture offset); the long walls keep the broken-render corner of the picture at -x
    win = lambda x: (x - 24, x + 24, 44.0, 90.0); walls = [((0, -hw, 0), (1, 0, 0), (0, -1, 0), hl, [win(-80), win(80)], hl / SCH_U), ((0, hw, 0), (1, 0, 0), (0, 1, 0), hl, [win(-80), win(80)], .42), ((-hl, 0, 0), (0, 1, 0), (-1, 0, 0), hw, [], -hw / SCH_U), ((hl, 0, 0), (0, 1, 0), (1, 0, 0), hw, [], .52)]; SG = (1, 1, -1, 1)                                                      # the wall runs on behind the shut door
    ry = lambda y: rz - 1.2 - (rz - 106) / 125.0 * abs(y)
    for i, (o, a, u, s1, ho, u0) in enumerate(walls):
        o, a, u = [np.asarray(q, float) for q in (o, a, u)]; at = lambda s, z, d=0.0: o + a * s + u * d + [0, 0, z]; A(panel(o, a, u, -s1, s1, 0, H, ho if near else [], T, inner=near, u0=u0, key='sc_wall', SU=SCH_U * SG[i], SV=SCH_V))
        if i > 1:                                                        # gable, the picture turned over at the eave line
            for f, d in ((1, 0.0), (-1, -T)) if near else ((1, 0.0),): P = np.array([[at(s, ry(s), d), at(s, H, d)] for s in (-s1, 0, s1)]); A(tgrid(P, 'sc_wall', [[(SG[i] * s / SCH_U + u0 + .3 * (f < 0), (ry(s) - H) / SCH_V), (SG[i] * s / SCH_U + u0 + .3 * (f < 0), 0)] for s in (-s1, 0, s1)], u * f))
            if True: P = np.array([[at(s, z, .5) for z in (138.0, 120.0)] for s in ((20, -20) if i == 2 else (-20, 20))]); g = geo.surface(P, 'cement', frame()); g.F = g.F if (g.face_normals() @ u).sum() > 0 else g.F[:, ::-1]; g.T = np.array([[0, 1], [0, 0], [1, 1], [1, 0]], float); A(g.recompute_normals(80), 'sc.vent', hf='vent', dens=1.1)
            if L0:
                for z0, z1 in ((138, 140.5), (117.5, 120)): A(plain_box(*np.minimum(at(-21.5, z0), at(21.5, z1, 1.4)), *np.maximum(at(-21.5, z0), at(21.5, z1, 1.4)), 'cement', 'sc.ventf', dens=.5))
        for h in ho:
            if i > 2 or not near: continue
            for (sa, za), (sb, zb), n_ in (((h[0], h[2]), (h[0], h[3]), a), ((h[1], h[2]), (h[1], h[3]), -a), ((h[0], h[3]), (h[1], h[3]), (0, 0, -1)), ((h[0], h[2]), (h[1], h[2]), (0, 0, 1))): P = np.array([[at(sa, za, d), at(sb, zb, d)] for d in (0, -T)]); A(tgrid(P, 'sc_wall', [[((sa + d) / SCH_U + u0, (H - za) / SCH_V), ((sb + d) / SCH_U + u0, (H - zb) / SCH_V)] for d in (0, -T)], n_))
    # plinth with a weathered top, corner pilasters, string course under the eave; the front plinth stops at the door
    C = [(-hl, -hw), (hl, -hw), (hl, hw), (-hl, hw)]; O = [(0, -1), (1, 0), (0, 1), (-1, 0)]; U0 = [walls[0][5], walls[3][5], .42, walls[2][5]]; rows = [(9.5, 1.8), (0, 1.8)] if not L0 else [(12.0, 0.0), (10.6, 1.8), (0, 1.8)]
    if lod < 3:
        for k in range(4):
            p, q = np.array(C[k], float), np.array(C[(k + 1) % 4], float); runs = [(p, q, (1, 1))] if k != 1 else [(p, np.array([hl, -29.]), (1, 0)), (np.array([hl, 29.]), q, (0, 1))]; d = (q - p) / np.linalg.norm(q - p); fl = d.sum() < 0
            for a_, b_, mt in runs: A(sweep(b_ if fl else a_, a_ if fl else b_, O[k], rows, 'sc_wall', U0[k], mt[::-1] if fl else mt, SU=SCH_U * (-1 if k == 3 else 1)))
            if near: A(sweep(q if fl else p, p if fl else q, O[k], [(H + .2, 0), (H, 3.0), (H - 2.2, 3.0), (H - 5.5, .9), (H - 6.5, 0)] if L0 else [(H, 0), (H, 3), (H - 5, 0)], 'sc_wall', U0[k], (1, 1), SU=SCH_U * (-1 if k == 3 else 1), angle=50))
            if near:
                w = 13.0
                for e, g in ((p, 1), (q, -1)):
                    a0, a1 = e, e + d * g * w; s0, s1 = (a0, a1) if (a1 - a0) @ np.abs(d) > 0 else (a1, a0); near_c = s0 is a0; ad = np.abs(d); P = []; t0 = 1.5; pr = [(0.0, t0), (w - .5, t0), (w, t0 - .5), (w, 0.0)] if L0 else [(0., t0), (w, t0), (w, 0.)]
                    G = np.array([[np.append(e + d * g * (s if s else -t0) + np.array(O[k]) * t, z) for z in (H - 5.6, 1.0)] for s, t in pr]); ss0 = [(e + d * g * s) @ ad / SCH_U * (-1 if k == 3 else 1) + U0[k] + (.01 if t == 0 else 0) for s, t in pr]; A(tgrid(G, 'sc_wall', [[(q_, (H - z) / SCH_V) for z in (H - 5.6, 1.0)] for q_ in ss0], np.append(O[k], 0), 40))
    for k in range(4): p, q = C[k], C[(k + 1) % 4]; fd = geo.surface(np.array([[np.array([*(np.array(c) + 1.8 * np.sign(c)), z]) for z in (0.0, -80.5)] for c in (p, q)]), 'cement', frame()); fd.F = fd.F if (fd.face_normals()[:, :2] @ np.array(O[k], float)).sum() > 0 else fd.F[:, ::-1]; A(fd.recompute_normals(10), 'sc.found%d' % (k % 2), dens=.12)        # footings: a school on a slope shows no gap
    # windows: frame, fixed mullion, louvred leaves (one a side stands open), bars, sill
    for i in (0, 1):
        s_ = -1 if i == 0 else 1; yf = s_ * hw; bx = lambda x0, x1, d0, d1, z0, z1, *a, **k: A((tbox(x0, min(yf + s_ * d0, yf + s_ * d1), z0, x1, max(yf + s_ * d0, yf + s_ * d1), z1, *a[:2], L0, **k)) if L0 else plain_box(x0, min(yf + s_ * d0, yf + s_ * d1), z0, x1, max(yf + s_ * d0, yf + s_ * d1), z1, *a[:2], **{q: v for q, v in k.items() if q in ('R', 'seed', 'skip', 'dens')}))
        for x in (-80.0, 80.0):
            op = x > 0; ins = '-y' if s_ > 0 else '+y'
            if lod == 3:
                A(plain_box(x - 23, min(yf, yf + s_ * 2), 45, x + (1 if op else 23), max(yf, yf + s_ * 2), 89, 'paint', 'sc.leaff', skip=(ins,), dens=.3))
                if op: A(plain_box(x + 1, min(yf, yf + s_ * .5), 44.5, x + 24, max(yf, yf + s_ * .5), 89.5, 'black', 'sc.dkwin', skip=(ins, '-x', '+x', '-z', '+z'), dens=.2))                                                     # the open half stays a dark hole
                continue
            if near:
                bx(x - 27, x + 27, -.5, 3.6, 41.5, 44.6, 'cement', 'sc.sill', r=.6, skip=(ins,), dens=.8)
                for a, b in ((-24, -21.6), (21.6, 24)): bx(x + a, x + b, -3.0, .6, 44, 90, 'paint', 'sc.jamb', R=Ry, seed=4, skip=(ins, '-z', '+z'), dens=.7)
                bx(x - 24, x + 24, -3.0, .6, 87.8, 90, 'paint', 'sc.head', seed=5, skip=(ins, '-x', '+x'), dens=.7); bx(x - 2, x + 2, -3.0, .9, 44.4, 88, 'paint', 'sc.mull', R=Ry, seed=6, skip=(ins, '-z', '+z'), dens=.7)
            for g_ in (-1, 1):
                x0, x1 = (x - 23.8, x - 1.8) if g_ < 0 else (x + 1.8, x + 23.8); lf = bevel_box(0, -.7, 45, 22, .7, 88.6, .25 if L0 else .03, 'paint', frame(R=Ry, seed=7), skip=() if near else ('-z', '+z')); lf = named(lf, 'sc.leaf', seed=7)
                for j in (2, 3):
                    if j < len(lf.charts): lf.charts[j]['name'] = 'sc.leaf.2'
                leaf_faces(lf)
                if op and g_ > 0: A(lf.transform(rot('z', 90 * s_), (x + 2.6, yf + s_ * 1.4, 0)))                                                       # stands open on the mullion
                else: A(lf.transform(None, (x0, yf + s_ * 1.6, 0)))
                if L0:
                    for z in (52, 81): A(tbox(x0 + (0 if g_ < 0 else 14), yf + s_ * 2.3 - .25, z - .8, x0 + (8 if g_ < 0 else 22), yf + s_ * 2.3 + .25, z + .8, 'iron', 'sc.strap', L0, r=.12, seed=8, skip=(ins,))) if not (op and g_ > 0) else None
            if op and lod == 2: A(plain_box(x + 2, min(yf, yf + s_ * .5), 44.5, x + 24, max(yf, yf + s_ * .5), 89.5, 'black', 'sc.dkwin', skip=(ins, '-x', '+x', '-z', '+z'), dens=.2))
            if op and near:
                for k in range(5 if L0 else 3): xb = x + 2 + (20 / (6 if L0 else 4)) * (k + 1); A(pole([(xb, yf - s_ * 1.8, 44), (xb, yf - s_ * 1.8, 88.2)], .42, 5 if L0 else 3, 'iron', caps=(False, False)), 'sc.bar', dens=.8)
    # the door: shut, barred and padlocked; clearly not a way in
    if lod < 3:
        for s in (-1, 1):
            d = bevel_box(hl + .4, 0, 1.0, hl + 2.2, 25.8, 83.4, .3 if L0 else .03, 'paint', frame(R=Ry, seed=9), skip=('-x', '-z')); d = named(d, 'sc.door', seed=9, dens=1.15); d.charts[0].update(hf='planks'); A(d if s > 0 else flip_y(d))
            A(tbox(hl - 1, min(s * 25.8, s * 29), 0, hl + 3.6, max(s * 25.8, s * 29), 86, 'dark', 'sc.djamb', L0, R=Ry, seed=10, skip=('-x', '-z')))
            if near:
                for z in (14, 72): A(tbox(hl + 2.1, min(s * 5, s * 26), z - 1.3, hl + 2.65, max(s * 5, s * 26), z + 1.3, 'iron', 'sc.dstrap', L0, r=.15, seed=11, skip=('-x',)))
                A(tbox(hl + .5, min(s * 28, s * 32), 41.6, hl + 3.2, max(s * 28, s * 32), 51.4, 'iron', 'sc.staple', L0, r=.3, seed=12, skip=('-x',))); A(tbox(hl + 5.1, min(s * 28.6, s * 31.4), 42.4, hl + 6.0, max(s * 28.6, s * 31.4), 50.6, 'iron', 'sc.staple2', L0, r=.2, seed=13))
                for z0, z1 in ((42.2, 43.6), (49.4, 50.8)): A(plain_box(hl + 3, min(s * 28.6, s * 31.4), z0, hl + 5.4, max(s * 28.6, s * 31.4), z1, 'iron', 'sc.staple3', skip=('-x', '+x')))
        A(tbox(hl - 1, -30, 84, hl + 3.9, 30, 88.6, 'dark', 'sc.lintel', L0, R=Rz, seed=14, skip=('-x',))); A(tbox(hl + 2.7, -33, 43.8, hl + 5.1, 33, 49.2, 'wood', 'sc.dbar', L0, r=.45, R=Rz, seed=15, dens=.9)); A(tbox(hl - 1, -26, 0, hl + 3.3, 26, 1.3, 'cement', 'sc.tread', L0, r=.4, seed=16, skip=('-z', '-x'), dens=.7)) if near else None
        if near:
            A(tbox(hl + 5.0, -1.4, 43.2, hl + 5.7, 1.4, 51.0, 'iron', 'sc.hasp', L0, r=.15, seed=17)); A(tbox(hl + 5.6, -2.4, 37.6, hl + 7.2, 2.4, 42.4, 'brass', 'sc.lock', L0, r=.45, seed=18, dens=1.4))
            if L0: t = np.linspace(0, np.pi, 6); A(pole(np.stack([0 * t + hl + 6.4, 1.5 * np.cos(t), 42.2 + 2.6 * np.sin(t)], 1), .32, 5, 'steel', caps=(False, False)), 'sc.shackle')
        nb = lambda R_, c: A(name_plate(L0).transform(R_, c)); nb(None, (hl + .2, 0, 97.4)); nb(rot('z', -90), (70, -hw - .2, 98.0))
    else:                                                                # the front keeps its face: frame, two leaves, bar, name
        plate = lambda y0, y1, z0, z1, x, mat, n, **k: plain_box(hl, y0, z0, hl + x, y1, z1, mat, n, R=Ry, skip=('-x', '-y', '+y', '-z', '+z'), **k); A(plate(-29, 29, 0, 88.6, 1.0, 'dark', 'sc.dfar', seed=10, dens=.3)); d = named(plate(0, 25.8, 1, 83.4, 1.6, 'paint', 'x'), 'sc.door', hf='planks', seed=9, dens=1.15); A(d); A(flip_y(d)); A(plate(-33, 33, 43.8, 49.2, 3.4, 'wood', 'sc.dbarf', seed=15, dens=.4)); g = plate(-32.6, 32.6, 90.8, 104.0, 1.4, 'nameb', 'x'); A(named(g, 'sc.name', dens=1.2))
    # the schoolroom: cement floor, blackboard on the back wall, benches
    if near:
        fl = tgrid(np.array([[[x, y, .3] for y in (-hw + T, hw - T)] for x in (-hl + T, hl - T)]), 'sc_wall', [[(x / SCH_U, .80 + .06 * (y > 0)) for y in (0, 1)] for x in (-hl + T, hl - T)], (0, 0, 1)); fl.T[:, 1] = .84; fl.T = np.stack([fl.V[:, 0] / SCH_U, .84 + fl.V[:, 1] / 2600], 1); A(fl)
        xb = -hl + T; g = geo.surface(np.array([[[xb + 1.3, y, z] for z in (40, 100)] for y in (-50, 50)]), 'chalk', frame()); g.F = g.F if g.face_normals()[:, 0].sum() > 0 else g.F[:, ::-1]; A(g.recompute_normals(10), 'sc.board', dens=.8)
        for y0, y1, z0, z1 in ((-53, 53, 37.5, 40.4), (-53, 53, 99.6, 102.5), (-53, -49.6, 40.4, 99.6), (49.6, 53, 40.4, 99.6)): A(plain_box(xb - .2, y0, z0, xb + 2.2, y1, z1, 'dark', 'sc.bframe' + 'ab'[z1 - z0 > 5], R=Rz if z1 - z0 < 5 else Ry, skip=('-x',), dens=.35))
        for k in range(3):
            x = -60 + 60 * k; A(plain_box(x, -40, 28.4, x + 18, 0, 30.6, 'wood', 'sc.desk', R=Rz, seed=20, dens=.6)); A(plain_box(x + 24, -40, 16, x + 33, 0, 17.8, 'wood', 'sc.seat', R=Rz, seed=21, dens=.5))
            for y in (-36, -5): A(plain_box(x + 1.5, y - 1, 0, x + 32, y + 1, 5, 'wood', 'sc.foot', seed=22, skip=('-z',), dens=.4)); A(plain_box(x + 4, y - 1, 5, x + 14, y + 1, 28.4, 'wood', 'sc.dleg', R=Ry, seed=23, skip=('-z', '+z'), dens=.4)); A(plain_box(x + 26, y - 1, 5, x + 31, y + 1, 16, 'wood', 'sc.sleg', R=Ry, seed=24, skip=('-z', '+z'), dens=.4))
    school_roof(m, lod, rz); school_yard(m, lod)
    return cleared(K.fit0(m, lod, (-176, -165.8, -80.5), (218, 164.4, 163.5)))


def leaf_faces(b):
    """the two broad faces of a shutter leaf share one louvred chart that reads the right way up"""
    for i, c in enumerate(b.charts):
        if c['w'] > 5 and c['h'] > 5: c['hf'] = 'louvre' if c['w'] < c['h'] else 'louvre_t'
K.HF['louvre_t'] = lambda u, v: louvres(v, u)


def flip_y(m):
    """mirror image about y = 0 (texels shared, winding turned)"""
    m = m.copy(); m.V[:, 1] *= -1; m.N[:, 1] *= -1; m.F = m.F[:, ::-1]; return m


def name_plate(L0):
    """64 x 12 u board, face +x"""
    b = named(plain_box(0, -32.6, -6.6, 1.2, 32.6, 6.6, 'dark', 'sc.nback', R=rot('z', 90), skip=('-x', '+x'), dens=.6), 'sc.nback'); P = np.array([[[1.2, y, z] for z in (-6.6, 6.6)] for y in (-32.6, 32.6)]); g = geo.surface(P, 'nameb', frame()); g.F = g.F if g.face_normals()[:, 0].sum() > 0 else g.F[:, ::-1]; b.add(named(g.recompute_normals(10), 'sc.name', dens=1.2)); return b


def _deal():
    """which of the eight sheets lies where: [slope][row 0 = lower][sheet]; no sheet beside, above or below itself"""
    r = np.random.RandomState(8); o = []
    for s in range(2):
        a = np.zeros((2, 11), int)
        for w in range(2):
            for i in range(11): c = [q for q in range(8) if q not in (a[w, i - 1] if i else -1, a[w, i - 2] if i > 1 else -1, a[0, i] if w else -1, a[0, i - 1] if w and i else -1, a[0, min(i + 1, 10)] if w else -1) and not (q == 1 and (a[w, max(0, i - 4):i] == 1).any())]; a[w, i] = c[r.randint(len(c))]
        o.append(a)
    return o
SHEETS = _deal()


def school_roof(m, lod, rz):
    """corrugated iron: two sheet lengths a slope, the upper lapped over the lower; every sheet nailed a little out of line, one at the broken
    corner torn loose and curling; ridge capping bent from flat sheet; rafters, purlins and verge boards of sawn timber"""
    L0 = lod == 0; A = lambda x, n=None, **k: m.add(named(x, n, **k) if n else x); hx = 175.0; run, rise = 125.0, rz - 106.0; sl = float(np.hypot(run, rise)); r = np.random.RandomState(5)
    for s in (-1, 1):
        dn = np.array([0, s * run, -rise]) / sl; nr = np.array([0, s * rise, run]) / sl; p0 = np.array([0, 0, rz + .4])
        if L0:
            ph = np.array([.25, .5833, .9167]) * TIN_P; n = int(2 * hx / TIN_P); u = (np.arange(n)[:, None] * TIN_P + ph).ravel(); u = np.sort(np.concatenate([[0], u, [2 * hx], np.repeat(np.arange(1, 11) * 32.0, 2)])); x = u - hx; k = np.clip(np.searchsorted(np.arange(1, 11) * 32.0, u, 'left'), 0, 10); e_ = np.nonzero(np.diff(u) == 0)[0]; k[e_ + 1] = k[e_] + 1; wv = tin_wave(u)
            for row, (d0, d1, lift) in enumerate(((TIN_V - 3.0, sl + .4, 0.0), (0.4, TIN_V + 3.2, .55))):
                e = r.uniform(-1.3, .6, 11)[k] * (row == 0) + r.uniform(-1.0, .8, 11)[k] * (row == 1); hh = r.uniform(-.1, .5, 11)[k]; ds = np.array([d0, d1]); P = np.zeros((len(x), 2, 3)); dd = np.stack([0 * x + d0, d1 + e], 1); h = np.stack([wv + lift * .3, wv + lift + hh], 1)
                if row == 0 and s < 0: t = np.clip(1 - (u - 1.0) / 31.0, 0, 1) * (u < 32.5); h[:, 1] += 13.0 * t ** 1.5 + .8 * (t > 0); dd[:, 1] -= 4.5 * t; dd[:, 0] += 5.4 * (t > 0)
                P = p0 + x[:, None, None] * np.array([1.0, 0, 0]) + dd[..., None] * dn + h[..., None] * nr; g = tgrid(P, 'sc_tin', np.stack([np.broadcast_to(((u - 32 * k) / 128 + SHEETS[s > 0][row][k] % 4 * .25)[:, None], dd.shape), np.stack([.003 + 0 * x, .497 + 0 * x], 1) + .5 * (SHEETS[s > 0][row][k] // 4)[:, None]], -1), nr, 75); q = (g.T[g.F][..., 0].max(1) - g.T[g.F][..., 0].min(1)) < .1; g.F, g.FC, g.FP = g.F[q], g.FC[q], g.FP[q]; g.N = g.N * (.8 if row == 0 and s < 0 else 0) + nr; g.N /= np.linalg.norm(g.N, axis=1, keepdims=True); A(g)
        else:
            for q in range(11):                                              # sheet by sheet like the near one (from LOD2 on one quad for both lengths)
                x = np.array([q * 32.0, min(q * 32.0 + 32, 2 * hx)]); rows = ((.4, TIN_V, 1), (TIN_V, sl, 0)) if lod == 1 else ((.4, sl, 1),)
                for d0, d1, row in rows:
                    i = SHEETS[s > 0][row][q]; d = np.array([d0, d1]); P = p0 + (x - hx)[:, None, None] * np.array([1.0, 0, 0]) + d[None, :, None] * dn; vv = np.array([.003, .497]) + .5 * (i // 4) if lod == 1 else np.array([.003, .997]) + .5 * (i // 4); g = tgrid(P, 'sc_tin', np.stack(np.broadcast_arrays(((x - 32 * q) / 128 + i % 4 * .25)[:, None], vv[None]), -1), nr); g.N[:] = nr; A(g)
        if lod < 2:
            for j, x in enumerate(np.linspace(-hx + 8, hx - 8, 9 if L0 else 5)):                                                                 # rafters
                x += 2.1 * s; a, b = p0 + [x, 0, 0] + dn * 2 - nr * 5.6, p0 + [x, 0, 0] + dn * (sl - 5) - nr * 5.6; A(square(a, b, 1.9, 2.4, 'sc.raft', L0))
            for d in ((14.0, 52.0, 92.0, 127.0) if L0 else (127.0,)): a, b = [p0 + [q * (hx - 2.5), 0, 0] + dn * d - nr * 2.0 for q in (-1, 1)]; A(square(a, b, 1.6, 1.25, 'sc.purl', True))
            for g_ in (-1, 1): a, b = p0 + [g_ * (hx - 1.0 - .12 * (s > 0)), 0, 0] + dn * 1 - nr * 4.0, p0 + [g_ * (hx - 1.0 - .12 * (s > 0)), 0, 0] + dn * (sl - .5) - nr * 4.0; A(square(a, b, .7, 3.4, 'sc.verge', L0))
            A(square(np.array([-hx + 6, s * 98.0, 112.2]), np.array([hx - 6, s * 98.0, 112.2]), 2.6, 2.0, 'sc.plate', L0))
    a = np.radians(np.linspace(-22, 202, [7, 4, 3, 3][lod])); q = [(np.cos(t) * 3.4, rz + 1.6 + np.sin(t) * 3.3) for t in a]; q = [(run / sl * 11, rz + 1.7 - rise / sl * 11)] + q + [(-run / sl * 11, rz + 1.7 - rise / sl * 11)] if lod < 3 else q
    if L0:
        n = 5; X = np.linspace(-hx - 1, hx + 1, n + 1)
        for i in range(n): z = .35 * (i % 2); P = np.array([[[x, y * (1 + .04 * (i % 2)), zz + z] for y, zz in q] for x in (X[i] - .9, X[i + 1] + .9)]); A(ridge_uv(P, i))
    else: P = np.array([[[x, y, zz] for y, zz in q] for x in (-hx - 1, hx + 1)]); A(ridge_uv(P, 1))


def ridge_uv(P, i):
    g = tgrid(P, 'sc_tin', np.zeros(P.shape[:2] + (2,)), (0, 0, 1), 70); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P[0], axis=0), axis=1))]); g.T = np.stack([np.tile((.7 + .25 * i + L / 900), 2) * 0 + .7815 + L.reshape(1, -1).repeat(2, 0).ravel() / 128 * .1, np.repeat([.1 + .13 * i, .9 + .13 * i], P.shape[1])], 1); return g


def square(a, b, w, h, name, ends=True):
    """sawn timber w x h (half sizes) from a to b, h upright"""
    a, b = np.asarray(a, float), np.asarray(b, float); d = (b - a) / np.linalg.norm(b - a); s = np.cross(d, [0, 0, 1.0]); s /= np.linalg.norm(s); u = np.cross(s, d); c = [(-w, -h), (w, -h), (w, h), (-w, h)]; m = geo.Mesh(); fr = frame(R=geo.look_frame(d), o=a, seed=len(name) * 3)
    for i in range(4):
        p, q = c[i], c[(i + 1) % 4]; P = np.array([[o + s * k[0] + u * k[1] for k in (p, q)] for o in (a, b)]); g = geo.surface(P, 'dark', fr); n = s * (p[0] + q[0]) + u * (p[1] + q[1]); g.F = g.F if (g.face_normals() @ n).sum() > 0 else g.F[:, ::-1]; m.add(g.recompute_normals(10))
    if ends:
        for o, g_ in ((a, -1), (b, 1)): P = np.array([[o + s * x * w + u * y * h for y in (-1, 1)] for x in (-1, 1)]); g = geo.surface(P, 'dark', fr); g.F = g.F if (g.face_normals() @ (d * g_)).sum() > 0 else g.F[:, ::-1]; m.add(g.recompute_normals(10))
    m = named(m, name, dens=.5)
    for i, c_ in enumerate(m.charts): c_['name'] = '%s.%d' % (name, (i % 2) if i < 4 else 2)
    return m


def school_yard(m, lod):
    L0 = lod == 0; near = lod < 2; A = lambda x, n=None, **k: m.add(named(x, n, **k) if n else x)
    # bell of cast bronze on a post with an arm and a brace
    A(pole([(210, -70, -2), (210, -70, 60), (209.7, -70, 121)], None, [8, 5, 4, 3][lod], 'wood', 31, caps=(False, near), rr=[3.3, 3.0, 2.7]), 'sc.bpost', seed=30, dens=.6)
    if lod < 3:
        A(pole([(210, -72.5, 117.5), (210, -47.8, 117.5)], 1.9, 6 if L0 else 4, 'wood', 32, caps=(near, near)), 'sc.barm', seed=31, dens=.7); z = 97.0; n = [14, 8, 5][lod]
        pr = [(7.9, 0), (8.0, .7), (6.6, 2.6), (5.7, 6.0), (5.2, 10.5), (4.4, 13.0), (2.4, 14.6), (0, 15.0)] if L0 else [(8, 0), (5.4, 9), (3.6, 14), (0, 15)]; A(geo.lathe(pr, n, 'bronze').transform(None, (210, -56, z)), 'sc.bell', hf='bellrings')
        if near: I = geo.lathe([(7.4, .1), (5.2, 5), (4.2, 12), (0, 13)], n, 'bronze'); I.F = I.F[:, ::-1]; I.N = -I.N; A(I.transform(None, (210, -56, z)), 'sc.bellin', dens=.4)
        if L0:
            A(pole([(210, -56, z + 14.6), (210, -56, z + 17.2), (210, -56, 119.8)], None, 6, 'iron', rr=[1.2, .8, 1.0]), 'sc.crown'); A(pole([(210, -56, z + 12), (210.3, -56, z + 1.5), (210.4, -56, z - 1.6)], None, 6, 'iron', rr=[.4, .6, 1.6]), 'sc.clap'); A(pole([(210.4, -56, z - 1.2), (211.4, -57.5, 76), (211.2, -58.6, 58)], .22, 4, 'rope', caps=(False, False)), 'sc.pull'); A(pole([(210, -69, 101), (210, -58, 116.4)], 1.3, 5, 'wood', 33, caps=(False, False)), 'sc.brace', seed=32, dens=.6); A(wrap((210, -70, 117.6), (0, 0, 1), 2.95, 5.0, 7, 'rope', 'sc.blash'))
    # the drum that calls the classes in, lying in the cradle of a stout stand on a plank base (the old model has a hull at the drum)
    c = np.array([186.5, 15.0, 62.4]); n = [14, 8, 6, 4][lod]; pr = [(0, -6.4), (4.7, -6.4), (5.1, -6.0), (5.9, -3.0), (6.1, 0), (5.9, 3.0), (5.1, 6.0), (4.7, 6.4), (0, 6.4)] if L0 else [(0, -6.4), (5, -6.4), (6.1, 0), (5, 6.4), (0, 6.4)]; A(geo.lathe(pr, n, 'drum', frame(R=Ry_, seed=3)).transform(rot('y', 90), c), 'sc.drum', dens=1.1)
    if lod < 3:
        bx = lambda x0, y0, z0, x1, y1, z1, n_, R, **k: A(tbox(c[0] + x0, c[1] + y0, z0, c[0] + x1, c[1] + y1, z1, 'wood', n_, True, r=.35, R=R, **k) if L0 else plain_box(c[0] + x0, c[1] + y0, z0, c[0] + x1, c[1] + y1, z1, 'wood', n_, R=R, **{a: b for a, b in k.items() if a != 'r'}))
        for q in (-1, 1): bx(-6.6, q * 8.4 - 2.3, 0, 6.6, q * 8.4 + 2.3, 2.6, 'sc.dfoot', None, skip=('-z',), seed=33, dens=.6)
        if near: bx(-4.4, -6.2, 2.5, 4.4, 6.2, 3.9, 'sc.dplank', rot('z', 90), skip=('-z', '-y', '+y'), seed=35, dens=.6)
        for q in (-1, 1):
            for g in (-1, 1): A(square(c + [q * 3.6, g * 8.3, -60.2], c + [q * 3.6, g * 6.2, 3.2], 1.25, 1.25, 'sc.dpost', near))
            if near: bx(q * 3.6 - 1.05, -7.6, 53.6, q * 3.6 + 1.05, 7.6, 57.0, 'sc.dcrad', rot('z', 90), skip=('-y', '+y'), seed=36, dens=.7); bx(q * 3.6 - .8, -8.4, 22, q * 3.6 + .8, 8.4, 24.6, 'sc.drail', rot('z', 90), skip=('-y', '+y'), seed=37, dens=.6)
        if L0:
            for g in (-1, 1): A(wrap(c + [3.6, g * 6.65, -7.6], (0, 0, 1), 1.75, 2.6, 6, 'rope', 'sc.blash'))
    else:
        for g in (-1, 1): A(pole([c + [0, g * 8.3, -62.4], c + [0, g * 5.6, -1]], 1.7, 3, 'wood', caps=(False, False)), 'sc.dlegf', dens=.4)
    # enamel basin on a three-legged stand under the south eave
    c = np.array([134.0, -123.5, 0.0]); n = [14, 8, 5, 4][lod]
    if lod < 3:
        b = geo.lathe([(3.6, 38.0), (6.4, 40.2), (7.4, 44.6), (8.3, 45.4), (8.2, 45.7), (7.0, 45.0), (5.9, 40.8), (0, 39.0)] if L0 else [(3.6, 38), (8.2, 45.5), (0, 40)], n, 'enamel'); A(b.transform(None, c), 'sc.basin', dens=1.1)
        for k in range(3): a = 2.1 * k + .5; e = np.array([np.cos(a), np.sin(a), 0]); A(pole([c + e * 9.0 + [0, 0, -.5], c + e * 7.0 + [0, 0, 39.2]], .95, 6 if L0 else 3, 'wood', 36, caps=(False, L0)), 'sc.wleg', seed=35, dens=.7)
        if near: t = np.linspace(0, 2 * np.pi, 13 if L0 else 7); A(geo.tube(np.stack([c[0] + 7.0 * np.cos(t), c[1] + 7.0 * np.sin(t), 0 * t + 39.4], 1), .7, sides=4 if L0 else 3, mat='wood', part=frame(seed=5), caps=False), 'sc.wring', dens=.6); A(geo.tube(np.stack([c[0] + 7.9 * np.cos(t), c[1] + 7.9 * np.sin(t), 0 * t + 14.0], 1), .6, sides=4 if L0 else 3, mat='wood', part=frame(seed=5), caps=False), 'sc.wring', dens=.6)
    # shelf altar to the sky on its post, north side
    c = np.array([-57.0, 156.2, 0.0]); A(tbox(c[0] - 7, c[1] - 8.2, 56, c[0] + 7, c[1] + 8.2, 57.8, 'plaster2', 'sc.shelf', near, r=.4, dens=.8, seed=36)); A(pole([c + [0, 0, -2], c + [0, 0, 56.2]], 2.6, [8, 5, 4, 3][lod], 'wood', 37, caps=(False, False)), 'sc.apost', seed=37, dens=.6)
    if near:
        A(tbox(c[0] - 4.4, c[1] - 5, 52.8, c[0] + 4.4, c[1] + 5, 56.1, 'dark', 'sc.acap', L0, r=.5, seed=38, skip=('+z',), dens=.7)); A(geo.prism([(-7, 57.7), (7, 57.7), (7, 65.2), (4.6, 66.2), (0, 69.4), (-4.6, 66.2), (-7, 65.2)] if L0 else [(-7, 57.7), (7, 57.7), (7, 65.2), (0, 69.4), (-7, 65.2)], -.55, .55, 'red2', frame(seed=39)).transform(None, (c[0], c[1] + 7.4, 0)), 'sc.aback', seed=39)
        if L0: A(plain_box(c[0] - 7.5, c[1] + 6.3, 64.5, c[0] + 7.5, c[1] + 8.3, 65.6, 'dark', 'sc.amould', seed=41, skip=('+y',), dens=.7)); A(plain_box(c[0] - 7.5, c[1] - 5.6, 57.7, c[0] + 7.5, c[1] - 4.6, 58.7, 'dark', 'sc.amould', seed=41, skip=('-z',), dens=.7))
        for q in (-1, 1): A(plain_box(min(c[0] + q * 6, c[0] + q * 7), c[1] - 5, 57.7, max(c[0] + q * 6, c[0] + q * 7), c[1] + 6.8, 62.0, 'red2', 'sc.aside', R=rot('z', 90), seed=40, skip=('-z', '+y')))
        if L0:
            A(incense(c[0], c[1] - 1, 57.7, n=4))
            for q in (-1, 1): A(bowl((c[0] + q * 4.6, c[1] - 3.2, 57.7), 1.2, 1.5, 'porcelain', 'sh.cup', 7))
    # letter box on the back wall, a lid of flattened tin
    A(tbox(-164.5, -57, 61, -149.6, -44, 70.5, 'paint', 'sc.lbox', near, r=.4, R=rot('z', 90), seed=41, skip=('+x',), dens=.8, keep=.16))
    if near:
        P = np.array([[[x, y, z] for x, z in ((-149.8, 74.0), (-166, 70.6), (-166.2, 69.8))] for y in (-58.2, -42.8)]); g = geo.surface(P, 'iron', frame()); g.F = g.F if g.face_normals()[:, 2].sum() > 0 else g.F[:, ::-1]; A(g.recompute_normals(40), 'sc.lid')
        for q in (-1, 1): A(geo.prism([(0, 0), (12, 8.2), (12, 9.4), (0, 9.4)], -.6, .6, 'dark', frame(seed=42)).transform(rot('z', 180), (-149.8, -50.5 + q * 5, 51.8)), 'sc.lbr', seed=42)
        for q in (-1, 1): g = geo.surface(np.array([[[x, -50.5 + q * 6.4, z] for z in (70.2, zt)] for x, zt in ((-150, 73.7), (-164.4, 70.6))]), 'paint', frame()); g.F = g.F if (g.face_normals()[:, 1] * q).sum() > 0 else g.F[:, ::-1]; A(g.recompute_normals(10), 'sc.lcheek')
    # brick: two spills of fallen wall, one small stack kept for the repair
    r = np.random.RandomState(17); br = lambda R_, t, i: A(named(bevel_box(-4.2, -2.0, -1.3, 4.2, 2.0, 1.3, .3 if L0 else .02, 'brick', frame(tone=hash01(i, 8)), skip=() if near else ('-z',)), 'sc.br%d' % (i % 3), seed=43 + i % 3, dens=.9).transform(R_, t))
    if lod < 3:
        for (cx, cy_), sd in (((-53, -131), 1), ((12, -157), 5)):
            lump = lambda x, y, z, s, a, e, i: A(chunk(s, i, L0).transform(euler(a, e, 0), (x, y, z)))
            lump(cx + 1, cy_ - 1, 3.2, (13, 11, 7.6), 20 * sd, 8, 0); lump(cx - 4.5, cy_ + 4.4, 1.9, (7, 6, 4.4), 50 + sd * 30, -10, 1)
            if near:
                for i, (x, y, z, a, e) in enumerate(((5, 4.6, 1.2, 20, 0), (-1, -6.6, 1.2, 80, 4), (4, -2.4, 7.4, 130, 14))): br(euler(a + sd * 11, e, 3), (cx + x, cy_ + y, z), i + sd)
    lay = [(-2.15, -4.3, 0), (2.15, -4.3, 0), (-2.15, 4.3, 0), (2.15, 4.3, 0), (-2.2, -4.2, 1), (2.1, -4.4, 1), (-2.1, 4.4, 1), (2.3, 4.0, 1), (.2, -4.2, 2)] if near else []
    for i, (x, y, z) in enumerate(lay): br(rot('z', 90 + 5 * rng_(i, 2)), (162.5 + x, -10.5 + y * .87, 1.25 + 2.62 * z), i)
    if lod == 2: A(plain_box(158, -18, 0, 167, -3, 7, 'brick', 'sc.stackf', skip=('-z',), dens=.4))
Ry_, Rz_ = rot('y', -90), rot('z', 90)
K.HF['bellrings'] = lambda u, v: .10 * np.exp(-((np.asarray(v) - .12) / .012) ** 2) + .10 * np.exp(-((np.asarray(v) - .17) / .012) ** 2) + .10 * np.exp(-((np.asarray(v) - .62) / .012) ** 2)


def chunk(s, i, L0):
    """a lump of brickwork with its render still on one side: broken all round"""
    r = np.random.RandomState(i + 3); k = 6 if L0 else 4; a = np.linspace(0, 2 * np.pi, k + 1)[:-1] + r.uniform(-.25, .25, k); w = r.uniform(.72, 1.05, k); w2 = w * r.uniform(.55, .95, k); lo = np.stack([np.cos(a) * w * s[0] / 2, np.sin(a) * w * s[1] / 2, r.uniform(-.5, -.35, k) * s[2]], 1); hi = np.stack([np.cos(a) * w2 * s[0] / 2, np.sin(a) * w2 * s[1] / 2, r.uniform(.3, .5, k) * s[2]], 1)
    P = np.stack([np.vstack([lo, lo[:1]]), np.vstack([hi, hi[:1]])], 1); m = geo.surface(P, 'rubble', frame()); m.F = m.F if (m.face_normals() * m.V[m.F].mean(1)).sum() > 0 else m.F[:, ::-1]; m.recompute_normals(35); m.add(geo.disk(hi.mean(0), hi, (0, 0, 1), 'rubbletop', frame())); return named(m, 'sc.lump%d' % i, dens=.8)


def brick(ctx):
    sd = np.array([float(p.get('tone', .5)) for p in ctx.parts])[ctx.part]; f, m, g = H.n3(ctx, .7, 4, 381), H.n3(ctx, .2, 4, 382), H.n3(ctx, 3.2, 3, 383); c = H.mix(H.c3(.425, .255, .18), H.c3(.32, .20, .15), np.clip(.5 * f + .7 * sd, 0, 1)) * (.84 + .30 * g)[:, None]; mt = ss_(.52, .66, m + .3 * (f - .5)); c = H.mix(c, H.c3(.43, .405, .345), .75 * mt); c = H.mix(c, c * 1.25, .5 * ctx.edge); c = H.mix(c, H.c3(.12, .09, .065), .7 * ctx.cav); c, ro, d = H.weather_low(ctx, c, np.full(ctx.n, .93), 4., .6); return dict(color=np.clip(c * (.55 + .45 * ctx.ao)[:, None], 0, 1), rough=ro, metal=np.zeros(ctx.n), height=.05 * f + .04 * g + .10 * mt)


def cement(ctx, base=H.c3(.43, .41, .355), dark=H.c3(.30, .285, .245)):
    """cement render, floated by hand: sand grain, algae in the wet, rubbed edges, laterite splash low down"""
    f, m, g = H.n3(ctx, .8, 4, 391), H.n3(ctx, .13, 5, 392), H.n3(ctx, 3.4, 3, 393); st = ss_(.5, .78, H.n3(ctx, .5, 4, 394, sz=.05)); h = K.hf_of(ctx); up = np.clip(ctx.N[:, 2], 0, 1); c = H.mix(base, dark, ss_(.35, .75, m)) * (.90 + .20 * g)[:, None]; c = H.mix(c, H.c3(.13, .13, .10), np.clip(.45 * st * (1 - up) + .55 * up * ss_(.4, .75, m + .3 * (f - .5)) + .8 * ctx.cav, 0, 1)); hv = np.array(['hf' in c_ for c_ in ctx.chart_info])[ctx.chart]; c = c * (1 - .80 * hv * ss_(.55, .2, h))[:, None]; c = H.mix(c, c * 1.2, .5 * ctx.edge)
    c, ro, d = H.weather_low(ctx, c, np.full(ctx.n, .92), 9., .5); return dict(color=np.clip(c * (.55 + .45 * ctx.ao)[:, None], 0, 1), rough=ro, metal=np.zeros(ctx.n), height=h + .03 * f + .02 * g)


def rubble(ctx, top=False):
    """broken brickwork: courses with mortar on the break, render and old wash on the flat"""
    if top: return cement(ctx, H.c3(.56, .475, .33), H.c3(.42, .385, .32))
    o = brick(ctx); z = ctx.P[:, 2] + .6 * (H.n3(ctx, .3, 3, 396) - .5); j = ss_(.30, .12, np.minimum(z / 2.7 % 1, 1 - z / 2.7 % 1) * 2.7); o['color'] = H.mix(o['color'], H.c3(.40, .375, .32) * (.6 + .4 * ctx.ao)[:, None], .8 * j); o['height'] = o['height'] - .2 * j; return o


def enamel(ctx):
    """white enamelled iron with a blue rim, chipped to black, rust in the chips"""
    v = ctx.T[:, 1]; f, m = H.n3(ctx, 1.1, 4, 401), H.n3(ctx, .4, 4, 402); c = H.mix(H.c3(.66, .665, .63), H.c3(.50, .49, .43), ss_(.4, .8, m)); c = H.mix(c, H.c3(.11, .16, .28), ss_(.45, .48, v) * ss_(.60, .57, v)); q = ss_(.70, .76, f * .6 + m * .35 + .22 * ctx.edge); c = H.mix(c, H.mix(H.c3(.05, .05, .05), H.c3(.26, .13, .07), f), q); return dict(color=c * (.55 + .45 * ctx.ao)[:, None], rough=np.clip(.22 + .5 * q + .15 * m, 0, 1), metal=np.zeros(ctx.n), height=-.04 * q)


def drum_skin(ctx):
    """school drum: buffalo-hide heads gone brown where the stick falls, laced with bamboo pegs, red-brown staves"""
    x = ctx.P[:, 0] - 186.5; r = np.hypot(ctx.P[:, 1] - 15., ctx.P[:, 2] - 62.4); a = np.arctan2(ctx.P[:, 2] - 62.4, ctx.P[:, 1] - 15.); f, m = H.n3(ctx, .9, 4, 411), H.n3(ctx, .3, 4, 412); hd = np.abs(x) > 6.2; lap = (np.abs(x) > 4.6) & ~hd; st = np.exp(-(((a * 14 / 6.283) % 1 - .5) / .05) ** 2); c = H.mix(H.c3(.27, .095, .06), H.c3(.36, .20, .14), ss_(.4, .75, m)) * (.85 + .3 * f)[:, None] * (1 - .5 * st)[:, None]; hide = H.mix(H.c3(.58, .49, .345), H.c3(.36, .27, .165), ss_(3.6, .6, r + 1.5 * (m - .5)) * .8 + .3 * (f - .4)); c = np.where((hd | lap)[:, None], hide * (.92 if 1 else 1), c)
    pg = lap & (np.abs((a * 22 / 6.283) % 1 - .5) < .16) & (np.abs(np.abs(x) - 5.2) < .42); c = np.where(pg[:, None], H.c3(.20, .14, .08), c); return dict(color=np.clip(c * (.55 + .45 * ctx.ao)[:, None], 0, 1), rough=np.where(hd, .6, .68), metal=np.zeros(ctx.n), height=.18 * lap + .15 * pg - .1 * st * ~(hd | lap))


def bronze(ctx):
    f, m = H.n3(ctx, .8, 4, 421), H.n3(ctx, .25, 4, 422); h = K.hf_of(ctx); c = H.mix(H.c3(.30, .225, .125), H.c3(.15, .13, .095), ss_(.3, .7, m)); c = H.mix(c, H.c3(.20, .31, .255), ss_(.55, .75, .5 * f + .4 * m + .5 * ctx.cav)); c = H.mix(c, H.c3(.45, .345, .18), .6 * ctx.edge); return dict(color=c * (.55 + .45 * ctx.ao)[:, None], rough=.45 + .3 * f, metal=np.full(ctx.n, .6), height=h + .02 * f)


SH.update(paint=school_paint, chalk=chalkboard, nameb=name_board, brick=brick, cement=cement, rubble=rubble, rubbletop=lambda c: rubble(c, True), enamel=enamel, drum=drum_skin, bronze=bronze, plaster2=cement, steel=H.steel, red2=old_red)


# texel density per chart (over the dens= of the part): undersides, tops under something else and far-LOD skins give their room to what is looked at
DENS = {'sc.leaf': 1.2, 'hu.fascia': 1.3, 'hu.table.4': .15, 'hu.table.5': 1.1, 'hu.tableb.5': 1.1, 'hu.tablec.5': 1.1, 'sh.slab.4': .5, 'sh.slab.5': .12, 'sh.slab2.4': .45, 'sh.die': .75, 'sh.roof': .75, 'sh.back': .85, 'sh.floor': .6, 'sh.step.4': .5, 'sh.plinth.4': .7, 'ch.plank0.4': .15, 'ch.plank1.4': .15, 'we.ring': .32, 'we.capf': .2, 'we.bed': .2, 'sc.board': .6, 'hu.mat': .8, 'sc.desk': .4,
        'sc.dbar': 1.0, 'hu.shelf.3': .2, 'hu.jar': .8, 'sh.under': .3, 'sc.name': 1.35, 'we.axle': .7, 'hu.pillow': .6, 'sc.bell': .8, 'sc.plate': .2, 'sc.raft': .35, 'sc.purl': .3}


def _fin(fn, **k):
    def build(lod):
        m = fn(lod, **k)
        for c in m.charts:
            n = c.get('name')
            if n and c['mat'][0] != '~': d = DENS.get(n, DENS.get(n.rsplit('.', 1)[0])); c.update(dens=d) if d is not None else None
        return m
    return build


for _n, _f, _k in (('hooch_a', hooch, dict(L=220, W=160, seed=91, bb=((-134.1, -108.7, -40), (134, 108.8, 182)))), ('hooch_b', hooch, dict(L=180, W=140, seed=111, home='b', bb=((-114, -98.5, -40), (114.1, 98.5, 173.5)))), ('hooch_c', hooch, dict(L=260, W=180, seed=112, loft=True, home='c', bb=((-154, -118.7, -40), (154, 118.9, 190.5)))),
                   ('camp_hut', camp_hut, {}), ('well', well, {}), ('shrine', shrine, {}), ('school', school, {})): KIT.add(_n, _fin(_f, **_k), 4)

THR = {None: [0, 60, 130, 280]}


def specs(old): return KIT.specs(old, THR)
