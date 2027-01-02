"""decals.py: overlays (colour + mask) laid 0.75 u over the ground: tracks, tyre marks, puddles, oil, leaves, gutter dirt, kerb stains, the border line, asphalt patches, soft road edges.
csgo_static_overlay takes colour and mask only: no gloss. A puddle that mirrors comes from the vertex paint z of the ground under it; the overlay gives its dark water and silt rim. AI-generated (Claude) for skink52."""
import math, os
import numpy as np, cv2
from scipy import ndimage as ndi
from gtex import *
from soils import tread, blades, tones, crumbs

# name: (what, size in units along x across, tiles along x, res of the square it is cut from)
DECAL = {
    'cf_d_track': dict(what='fresh tank track in mud, 24 u wide, for earth', size=[256, 32], tile=1), 'cf_d_track_old': dict(what='track print half washed out', size=[256, 32], tile=1), 'cf_d_track_hard': dict(what='thin mud print on paving; the joints fill from the ground paint', size=[256, 32], tile=1), 'cf_d_scrape': dict(what='steel scrape marks where a tank turned, on sett and slabs', size=[128, 32], tile=1),
    'cf_d_tyre': dict(what='two lorry tyres side by side, mud', size=[128, 16], tile=1), 'cf_d_mudedge': dict(what='mud and grit from the verge onto a road; dense at v = 1 (bottom row, v counted downwards)', size=[256, 64], tile=1), 'cf_d_grassedge': dict(what='grass growing over a paved edge; dense at v = 1 (bottom row, v counted downwards)', size=[128, 32], tile=1),
    'cf_d_gutter': dict(what='gutter dirt and leaves along a wall or kerb; dense at v = 1 (bottom row, v counted downwards)', size=[256, 32], tile=1), 'cf_d_kerbstain': dict(what='damp and moss along a kerb or plinth; dense at v = 1 (bottom row, v counted downwards)', size=[256, 16], tile=1), 'cf_d_line': dict(what='the border line: old white road paint, 8 u wide', size=[256, 16], tile=1),
    'cf_d_tarseal': dict(what='tar poured into a crack', size=[128, 16], tile=1), 'cf_d_saltdrift': dict(what='salt dust drifted along an edge; dense at v = 1 (bottom row, v counted downwards)', size=[256, 64], tile=1), 'cf_d_puddle_a': dict(what='puddle', size=[128, 128]), 'cf_d_puddle_b': dict(what='puddle in a rut, long', size=[128, 64]),
    'cf_d_oil_a': dict(what='oil drips under an engine', size=[64, 64]), 'cf_d_oil_b': dict(what='large old oil stain', size=[128, 128]), 'cf_d_leaves': dict(what='fallen leaves under a tree', size=[128, 128]), 'cf_d_patch_a': dict(what='asphalt patch with tar rim', size=[128, 128]), 'cf_d_patch_b': dict(what='long trench patch', size=[256, 64])}


def cut(t, a, w): n = int(round(w * t.S)); return a[t.N - n:] if a.ndim == 2 else a[t.N - n:, :]


def out_(folder, name, t, col, mask, w):
    """colour is spread under the soft rim, so that no dark or light seam shows"""
    u8 = lambda a: (sat(a) * 255 + .5).astype(np.uint8); c, m = cut(t, col, w), cut(t, mask, w); cv2.imwrite(os.path.join(folder, name + '_color.png'), u8(SRGB(c))[..., ::-1]); cv2.imwrite(os.path.join(folder, name + '_mask.png'), u8(m))


def mudcol(t, k=1.0): return C('#4c4032') * k * np.exp(.12 * t.noise('mc', 1, 10, 1.1) + .10 * t.grain('g', .1))[..., None]


def paint(folder):
    os.makedirs(folder, exist_ok=True); t = T(128, 1024, 'track'); a, b, g, big = t.noise('a', .5, 4, 1), t.noise('b', 3, 20, 1.2), t.grain('g', .08), t.noise('big', 16, 90, 1.4); x = t.y - 16
    q = T(256, 2048, 'track2')
    for nm, keep, op, sd in (('cf_d_track', .95, .92, 1), ('cf_d_track_old', .25, .60, 2), ('cf_d_track_hard', .55, .60, 3)):          # a print of pads: ragged, a third of each missing, whole ones left out, an even cover along the way
        a2, b2, c2, g2 = q.noise('a%d' % sd, .5, 4, 1), q.noise('b%d' % sd, 3, 20, 1.2), q.noise('big%d' % sd, 16, 120, 1.4), q.grain('g%d' % sd, .08); y = q.y - 16; r = q.rng('pads', sd); cell = np.floor(q.x / 6.4).astype(int) % 40; side = (y > 0).astype(int); there = np.where(r.random((40, 2)) < .16, .15, r.uniform(.6, 1, (40, 2)))[cell, side]; off = r.normal(0, .35, 40)[cell]
        h = tread(q, y + .25 * b2, q.x + off + .30 * a2 + .2 * b2, w=24, pitch=6.4); up = ss(-.62, -.35, h); lug = ss(.0, .5, h); edge = ss(12.8 + .5 * b2, 11.2 + .5 * b2, np.abs(y)); torn = ss(-.75, .10, .7 * a2 + .5 * b2 + .25 * g2); clod = np.exp(-((np.abs(y) - 12.6 - .8 * b2) / 1.1) ** 2) * ss(.1, 1.1, a2 + .5 * b2) * .40
        m = np.maximum(edge * mix(.20 + .10 * a2, .95 * torn * there, 1 - up), clod) * ss(-1.2 + (1 - keep), .3 + (1 - keep) * .8, .35 * c2 + .4 * b2 + .25 * a2); m = np.clip(m, 0, 1)[-512:] if False else np.clip(m, 0, 1); col_ = m[-256:].mean(0); col_ = ndi.gaussian_filter1d(col_, 20 * q.S, mode='wrap'); m = m * ((col_.mean() / np.maximum(col_, 1e-3)) ** .6)[None]; c = mudcol(q) * (.78 + .34 * lug + .22 * up)[..., None]; out_(folder, nm, q, c, sat(m) * op, 32)
    s = t.noise('s', .12, 30, .4, ax=26); s2 = t.noise('s2', .3, 60, .8, ax=14); m = ss(.7, 1.9, s + .7 * s2) * ss(13, 10.5, np.abs(x)) * ss(-.2, 1.1, big) * .34; out_(folder, 'cf_d_scrape', t, C('#8d887e') * np.exp(.10 * g)[..., None], m, 32)
    x8 = t.y - 8; tq = 0
    for o in (-3.6, 3.6): d = x8 - o; zig = (t.x / 1.6 + .5 * np.abs(((d / 1.5) % 2) - 1)) % 1; tq = np.maximum(tq, ss(3.1, 2.7, np.abs(d)) * (.35 + .65 * ss(.35, .5, np.abs(zig - .5) * 2)))
    out_(folder, 'cf_d_tyre', t, mudcol(t, .9), tq * .75 * ss(-1.1, .5, big + .3 * b), 16); d = np.abs(t.y - 8 + 1.2 * t.noise('tl', 8, 60, 1.6)); m = ss(1.3 + .35 * b, .9 + .35 * b, d); out_(folder, 'cf_d_tarseal', t, C('#262420') * np.exp(.12 * g + .1 * a)[..., None], m * .96, 16)
    # grass creeping over an edge
    y = t.y; l = blades(t, 'g', 60000, 4.2, .30, bend=.8, z=(.1, 2), where=ss(20, 3, y + 5 * b) * (y < 30)); gc, m = tones(l, ('#474c33', '#3b412d', '#53573b', '#605c42', '#746b50', '#30352a'), (5, 5, 3, 1.4, .9, 4)); m = m & (y < 31) & (y > .2); base = ss(14, 4, y + 5 * b); c = np.where(m[..., None], gc * (.6 + .5 * ss(0, 1.6, l['h']))[..., None], C('#3a342b')); f = to_mean(np.where(m[..., None], c, C('#3f4430')).copy(), '#3f4430'); out_(folder, 'cf_d_grassedge', t, np.where(m[..., None], f, C('#332f26')), np.maximum(m * 1.0, base * .9), 32)
    # wide strips, 4 px a unit
    t = T(256, 1024, 'strip'); a, b, g, big = t.noise('a', 1, 7, 1), t.noise('b', 5, 40, 1.2), t.grain('g', .25), t.noise('big', 30, 200, 1.4); y = t.y; H, v, k = crumbs(t, 'p', (2.4, 1.3), (.06, .25)); c = mudcol(t); c = np.where((k > 0)[..., None], C('#5a544a') * np.exp(.15 * v)[..., None], c); r = y + 7 * b + 2.5 * a + 5 * big; grit = (k > 0) * ss(52, 20, r)
    out_(folder, 'cf_d_mudedge', t, c, np.maximum(ss(30, 6, r) * .95, grit * .8) * ss(63, 54, y), 64); out_(folder, 'cf_d_saltdrift', t, C('#a29e94') * np.exp(.05 * a)[..., None], ss(34, 2, y + 6 * t.noise('sd1', 6, 60, 1.3) + 2 * t.noise('sd2', 2, 9, 1)) ** 1.4 * (.66 + .10 * t.noise('sd3', 1.5, 12, 1)) * ss(63, 52, y), 64)
    lf = blades(t, 'lv', 2500, 3.8, 2.8, bend=.35, z=(0, 1), shape=3, spread=.2, where=ss(17, 2, y + 4 * b + 4 * big) * (y < 29)); lc, lm = tones(lf, ('#5e4126', '#6b5230', '#4a3424', '#7d6434', '#3b2c20'), (3, 2, 4, 1, 4), .18); lm &= y < 31; lc = lc * (1 - .25 * lf['e'])[..., None]; dirt = ss(13, 2, y + 3 * b + 1.5 * a + 3 * big) * .85; out_(folder, 'cf_d_gutter', t, np.where(lm[..., None], lc, c * .85), np.maximum(dirt, lm * .97), 32)
    moss = ss(.2, 1.4, b + .6 * a); out_(folder, 'cf_d_kerbstain', t, mix(C('#332f27') * np.exp(.1 * a)[..., None], C('#3a3f26') * np.exp(.2 * g)[..., None], moss), ss(11, .5, y + 2 * b + 1.2 * a) * .74 * ss(15.8, 13, y), 16); gap = np.minimum.reduce([np.abs((t.x - x0 + .5 * a + 128) % 256 - 128) for x0 in np.cumsum(t.rng('breaks').uniform(12, 40, 9)) % 256]); wear = ss(-1.3, .5, .5 * a + .5 * b + .8 * t.noise('w3', 1, 5, .6) + .5 * big) * ss(.3, .9, gap); out_(folder, 'cf_d_line', t, C('#b9b6aa') * np.exp(.04 * a + .05 * g + .05 * b)[..., None], ss(4.2 + .15 * a, 3.8 + .15 * a, np.abs(y - 8 - .25 * b)) * wear * .93, 16)
    for nm, u, w, sd in (('cf_d_puddle_a', 128, 128, 1), ('cf_d_puddle_b', 128, 64, 2)):
        t = T(u, 1024 if w == u else 1024, nm); rr = np.hypot((t.x - u / 2) / (u * .36), (t.y - w / 2) / (w * .33)) + .20 * t.noise('o', 22, 90, 1.8) + .022 * t.noise('p', 3, 16, 1.4); fr = ss(.0, .05, np.minimum(np.minimum(t.x, u - t.x) / u, np.abs(np.minimum(t.y, w - t.y)) / w)) * (t.y < w); inn = ss(1.0, .86, rr); rim = ss(1.22, .98, rr); out_(folder, nm, t, mix(C('#4a4234') * np.exp(.1 * t.noise('q', 1, 9, 1))[..., None], np.broadcast_to(C('#24221e'), (t.N, t.N, 3)), inn), fr * (.40 * rim - (.12 + .03 * t.noise('dp', 8, 50, 1.4)) * inn), w)
    for nm, u, k in (('cf_d_oil_a', 64, 0), ('cf_d_oil_b', 128, 1)):
        t = T(u, 1024, nm); fr = ss(0, .15, np.minimum(np.minimum(t.x, u - t.x), np.minimum(t.y, u - t.y)) / u); rr = np.hypot(t.x - u / 2, t.y - u / 2) / (u * .34) + .24 * t.noise('o', 3, 22, 1.5) + .04 * t.noise('p', 1, 8, 1); D, I, E, _ = t.pebbles('drip', 240 if not k else 420, 1.25, spread=.35, aspect=(.75, 1), where=np.clip(1.25 - np.hypot(t.x - u / 2, t.y - u / 2) / (u * .40), 0, 1)); drip = (I >= 0) * (1 - E ** 8); out_(folder, nm, t, np.broadcast_to(C('#1d1a17'), (t.N, t.N, 3)) * np.exp(.12 * t.noise('q', 1, 9, 1))[..., None], fr * np.maximum(ss(1.0, .35, rr) * (.75 if k else .5), drip * .78), u)
    t = T(128, 1024, 'leaves'); rr = np.hypot(t.x - 64, t.y - 64) / 50 + .25 * t.noise('o', 10, 60, 1.3); l = blades(t, 'l', 1500, 4.0, 3.0, bend=.35, z=(0, 1), shape=3, spread=.2, where=ss(1.1, .1, rr) * .9); lc, m = tones(l, ('#6b4a28', '#7a5c30', '#523925', '#8a6b34', '#402f21'), (3, 3, 4, 1.4, 3), .16); fr = np.minimum(np.minimum(t.x, 128 - t.x), np.minimum(t.y, 128 - t.y)) > 1; out_(folder, 'cf_d_leaves', t, np.where(m[..., None], lc * (1 + .2 * (l['e'] < .14) - .25 * l['e'])[..., None], C('#40301f')), m * fr * .97, 128)
    import roads
    for nm, u, w, sd in (('cf_d_patch_a', 128, 128, 3), ('cf_d_patch_b', 256, 64, 5)):
        t = T(u, 1024, nm); a, b, g, big = t.noise('a', .6, 5, 1), t.noise('b', 4, 40, 1.3), t.grain('g', .08), t.noise('big', 20, 90, 1.4); H, v, k = roads.stones(t, 's', .5, 1.5); an = math.radians(1.6 if u == 128 else -.8); X, Y = t.x - u / 2, t.y - w / 2; X, Y = X * math.cos(an) - Y * math.sin(an), X * math.sin(an) + Y * math.cos(an)
        px, py = np.abs(X) - (u / 2 - 11 - 4), np.abs(Y) - (w / 2 - 11 - 4); e = -(np.hypot(np.maximum(px, 0), np.maximum(py, 0)) + np.minimum(np.maximum(px, py), 0) - 4); inner, outer = .9 + .35 * t.noise('i', 1.5, 14, 1.1), .7 + .4 * t.noise('u', 1.5, 14, 1.1); keep = ss(-1.25, -.75, t.noise('gaps', 8, 40, 1.4)); tar = ss(-.15, .15, e + outer) * ss(.15, -.15, e - inner) * keep
        c = C('#45433f') * np.exp(.09 * g + .05 * b + .08 * big)[..., None]; c = np.where((k > 0)[..., None], C('#53504b') * np.exp(.14 * v)[..., None], c); c = mix(c, C('#302e2b') * np.exp(.08 * g + .06 * a)[..., None], tar); out_(folder, nm, t, c, np.maximum(tar, ss(-.12, .12, e + .12 * a)) * (t.y < w) * .97, w)
    return DECAL


if __name__ == '__main__':
    HERE = os.path.dirname(os.path.abspath(__file__)); d = os.path.join(HERE, 'out', 'addon', 'materials/coldfront/ground'); paint(d); S = []
    for k, o in DECAL.items():
        c = cv2.imread('%s/%s_color.png' % (d, k)) / 255.; m = cv2.imread('%s/%s_mask.png' % (d, k), 0)[..., None] / 255.; q = ((np.full_like(c, .40) * (1 - m) + c * m) * 255).astype(np.uint8); w, h = o['size']; f = 640 / max(w, 128) if w > 64 else 5; S.append(cv2.resize(q, (640, int(640 * q.shape[0] / q.shape[1])), interpolation=cv2.INTER_AREA))
    h = [0, 0, 0]; cols = [[], [], []]
    for s in S: i = int(np.argmin(h)); cols[i].append(cv2.copyMakeBorder(s, 6, 6, 6, 6, 0)); h[i] += s.shape[0] + 12
    H = max(h); cv2.imwrite(os.path.join(HERE, 'out/prev/decals.jpg'), cv2.hconcat([cv2.copyMakeBorder(cv2.vconcat(c), 0, H - q, 0, 0, 0) for c, q in zip(cols, h)]))
