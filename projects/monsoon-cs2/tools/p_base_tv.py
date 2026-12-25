"""Base clutter and camp equipment rebuilt (22 Dec 2026), all on one shared atlas (tv_clutter) plus two trim sheets of our own (tv_canvas:
one strip of tent wall + roof; tv_corr: one side of a corrugated steel box). Names, origins, bounds and hulls are p_base.py's; its switch
(MV_TV_BASE=0) brings the old ones back. Real pieces they follow: US 5-gallon can (X pressed in a recessed panel, welded waist seam, three
bars, screw cap on a chain), M2A1-type can (rolled lid, cam latch, wire handle), nailed small-arms crate (battens, rope beckets), tropical
rucksack, man-pack FM radio, 400-gallon trailer, 55-gallon drum, folding cot, steel shipping box, burn-out latrine, ground-plane antenna,
general purpose tent. AI-generated (Claude) for skink52. Not compiled, not seen in game.
"""
import numpy as np
from scipy import ndimage
import geo, mv_geo as MG, tv_kit as K, tv_shade as H
from noise import fbm, ridged, hash01, smoothstep as ss
from mv_tiles import tnoise
from tv_kit import named, bevel_box, pole, frame, rot, euler

c3 = H.c3
INK = (0.71, 0.565, 0.19)      # stencil yellow
BLK = (0.085, 0.08, 0.07); WHT = (0.80, 0.79, 0.72)
def plain_img(lines, w, h, color, k=0.92):
    """small print: bold letters without bridges, each line as high as it can be, so that a few texels are enough to read it"""
    from PIL import Image, ImageDraw
    n = len(lines); o = np.zeros((h, w, 4), np.float32); o[..., :3] = color
    for i, t in enumerate(lines):
        f = MG.font(['arialbd.ttf', 'DejaVuSans-Bold.ttf'], 120); b = ImageDraw.Draw(Image.new('L', (9, 9))).textbbox((0, 0), t, font=f, spacing=0); im = Image.new('L', (b[2] - b[0], b[3] - b[1]), 0); ImageDraw.Draw(im).text((-b[0], -b[1]), t, fill=255, font=f)
        q = min(k * h / n / im.height, 0.98 * w / im.width); im = im.resize((max(1, int(im.width * q)), max(1, int(im.height * q))), Image.LANCZOS); y, x = int((i + .5) * h / n - im.height / 2), (w - im.width) // 2; o[y:y + im.height, x:x + im.width, 3] = np.asarray(im, np.float32) / 255
    return o


H.STENCILS.update(
    can=H.stencil_img(['CAL .50', 'LINKED BELT', 'AMMUNITION'], 384, 192, color=INK),
    crate=H.stencil_img(['SMALL ARMS', 'CARTRIDGES'], 512, 150, color=BLK), crateb=H.stencil_img(['KEEP DRY   HANDLE WITH CARE', 'GROSS WT 78 LBS'], 900, 140, color=BLK),
    crate2=H.stencil_img(['LOT 17', '1968'], 192, 128, color=BLK),
    water=H.stencil_img(['POTABLE WATER'], 768, 110, color=WHT),
    tyre=H.stencil_img(['45 PSI'], 192, 64, color=WHT))
bump = lambda d, w, p=0.6: np.clip(1 - (np.abs(d) / w) ** 2, 0, 1) ** p          # rounded bead of half width w where d = 0


# ---------------------------------------------------------------- shaders of this file (the rest are tv_shade's)
def stencil(ctx, col, strength=0.9):
    """tv_shade.stencil with smooth sampling: at 10 texels a unit its nearest-pixel letters come out in blocks"""
    out = np.zeros(ctx.n, np.float32)
    for c in np.unique(ctx.chart):
        i = ctx.chart_info[c]
        for name, (u0, v0, u1, v1) in i.get('st', ()):
            z = np.nonzero(ctx.chart == c)[0]; T = ctx.T[z]; T = T[:, ::-1] if i.get('st_t') else T; im = H.STENCILS[name]; h, w = im.shape[:2]; u = (T[:, 0] - u0) / (u1 - u0); v = (T[:, 1] - v0) / (v1 - v0); ok = (u > 0) & (u < 1) & (v > 0) & (v < 1)
            if (u1 - u0) == 0 or not ok.any(): continue
            a = ndimage.gaussian_filter(im[..., 3], 0.35 * max(w / (ctx.d * abs(u1 - u0) * (i['h'] if i.get('st_t') else i['w'])), 1e-3)) if hasattr(ctx, 'd') else im[..., 3]
            k = ndimage.map_coordinates(a, [np.clip((1 - v) * h - .5, 0, h - 1), np.clip(u * w - .5, 0, w - 1)], order=1); k = ss(0.22, 0.72, k) * ok * strength * np.clip(0.80 + 0.9 * fbm(ctx.P[z, 0] * 0.9, ctx.P[z, 1] * 0.9, ctx.P[z, 2] * 0.9, 3, seed=71), 0, 1)
            col[z] = H.mix(col[z], np.broadcast_to(im[0, 0, :3], (len(z), 3)), k); out[z] = np.maximum(out[z], k)
    return col, out


OD, OD_LT = c3(0.238, 0.243, 0.160), c3(0.330, 0.325, 0.228)          # olive drab: as sprayed, chalked by the sun
def enamel(ctx, base=OD, light=OD_LT, chip=0.35, mud=3.0, rusty=0.3, wear=None):
    """enamel on sheet steel. Wear goes paint - thin dark paint - steel over a soft edge (no bright primer line round every chip); it sits on
    exposed edges and where `wear` or the chart parameter grip (a height in z: hands take hold above it) says; brown runs start at the seams"""
    big, mid, fine, run = H.n3(ctx, 0.09, 4, 3), H.n3(ctx, 0.5, 4, 4), H.n3(ctx, 2.6, 3, 5), H.n3(ctx, 1.1, 3, 6, sz=0.05); h = K.hf_of(ctx); up = np.clip(ctx.N[:, 2], 0, 1); mott = H.n3(ctx, 0.23, 4, 15)
    col = H.mix(base, light, np.clip(0.20 + 0.75 * (big - 0.5) + 0.45 * (mott - 0.5) + 0.32 * up, 0, 1)) * (0.94 + 0.12 * fine)[:, None]; col = col * (1 - 0.15 * ss(0.5, 0.8, run) * (1 - up))[:, None]; col = H.mix(col, col * c3(0.86, 0.80, 0.70), ss(0.5, 0.75, mott) * 0.5)
    g = K.cparam(ctx, 'grip'); w = 0.95 * ctx.edge ** 1.8 * (1 - K.cparam(ctx, 'thin')) * (0.30 + 0.95 * ss(0.3, 0.7, mid)); w = w + (g > 0) * ss(g - 0.35, g + 0.15, ctx.P[:, 2]) * ss(0.1, 0.8, ctx.N[:, 2]) * (0.55 + 0.6 * mid)
    if wear is not None: w = w + wear
    w = np.clip(w, 0, 1.3) * (0.62 + 0.8 * chip) + 0.10 * (fine - 0.5); thin = ss(0.22, 0.50, w); c = ss(0.44, 0.74, w)
    col = H.mix(col, c3(0.155, 0.130, 0.098), thin * 0.75); st = H.mix(c3(0.30, 0.295, 0.28), H.RUST_DK * 1.35, np.clip(rusty * (2.6 * H.n3(ctx, 0.9, 3, 9) - 0.25), 0, 0.95)) * (0.85 + 0.3 * fine)[:, None]; col = H.mix(col, st, c)
    seam = np.clip(ctx.cav * 1.2, 0, 1) * ss(0.4, 0.75, mid); bleed = np.clip(0.8 * seam + 0.6 * ss(0.66, 0.84, run) * ss(0.45, 0.7, big) * (1 - up), 0, 1) * rusty; col = H.mix(col, H.RUST * c3(0.72, 0.80, 0.90) * (0.75 + 0.5 * fine)[:, None], bleed * 0.65)
    sc = ss(0.92, 0.98, ridged(ctx.S[:, 0] * 0.35 + ctx.S[:, 1] * 0.12, ctx.S[:, 1] * 0.5 - ctx.S[:, 0] * 0.1, ctx.chart * 3.1, 3, seed=7)) * ss(0.45, 0.7, big); col = H.mix(col, light * 1.12, sc * 0.35); ro = 0.62 + 0.12 * fine + 0.1 * bleed - 0.14 * c
    col, k = stencil(ctx, col * (1 - 0.35 * np.clip(ctx.cav, 0, 1))[:, None]); col, ro, d = H.weather_low(ctx, col, ro, mud); return dict(color=np.clip(col * (0.72 + 0.28 * ctx.ao)[:, None], 0, 1), rough=np.clip(ro, 0.2, 1), metal=np.clip(0.75 * c * (1 - rusty * 0.6) * (1 - d) * (1 - k), 0, 1), height=h - 0.030 * thin - 0.015 * c + 0.007 * fine)


def odp(ctx, **k):
    """enamel on small sheet-steel goods, with what the chart parameter art prints or paints on it"""
    o = enamel(ctx, **{**dict(chip=0.30, mud=3.0, rusty=0.28), **k}); ink = np.zeros(ctx.n)
    for c in np.unique(ctx.chart):
        g = ctx.chart_info[c].get('art')
        if g:
            s = np.nonzero(ctx.chart == c)[0]
            for m, col, z in ART[g](ctx.T[s, 0], ctx.T[s, 1]): o['color'][s] = H.mix(o['color'][s], np.asarray(col, np.float32), m); o['height'][s] += z; ink[s] = np.maximum(ink[s], m)
    if ink.any(): o['color'], _ = stencil(ctx, o['color'])
    o['metal'] = o['metal'] * (1 - ink); return o
ART = {}           # chart parameter art -> (u, v) -> [(mask, colour, extra height)]: printed scales, painted signs


def dirty(ctx): return odp(ctx, chip=0.6, mud=13.0, rusty=0.42)


def threads(ctx, f=5.0):
    """crossed yarns without a fixed pitch (a fixed one beats against the texel grid)"""
    u, v = ctx.S[:, 0], ctx.S[:, 1]; q = ctx.chart * 7.3
    return 0.5 + 0.5 * (fbm(u * f, v * 0.5, q, 2, seed=171) + fbm(u * 0.5, v * f, q + 5, 2, seed=172))


def cloth(ctx, base=c3(0.300, 0.305, 0.200), light=c3(0.440, 0.430, 0.305), mud=3.5, wet=0.3):
    """nylon / cotton duck of field gear. The folds are the chart's height function (geometry and normal map agree): crowns rubbed pale,
    valleys dark with dirt; straps, stitching and buckles come from the chart parameter gear(u, v, h) -> (mask, colour, extra height)"""
    h = K.hf_of(ctx); w = threads(ctx); big = H.n3(ctx, 0.13, 4, 31); fine = H.n3(ctx, 0.9, 4, 34)
    cr = np.zeros(ctx.n)
    for c in np.unique(ctx.chart):
        s = ctx.chart == c; x = h[s]; a, b = np.percentile(x, (8, 92)); cr[s] = np.clip((x - a) / max(b - a, 0.05), 0, 1) if b - a > 0.03 else 0.5
    col = H.mix(base * 0.90, light, np.clip(0.10 + 0.50 * cr + 0.8 * (big - 0.5) + 0.45 * ctx.edge + 0.2 * np.clip(ctx.N[:, 2], 0, 1), 0, 1)) * (0.88 + 0.11 * w + 0.16 * (fine - 0.5))[:, None]
    col = H.mix(col, base * 0.45, np.clip(0.55 * ctx.cav + 0.35 * ss(0.62, 0.85, H.n3(ctx, 0.3, 4, 33)), 0, 1)); hh = h + 0.012 * w; ro = np.full(ctx.n, 0.90)
    for c in np.unique(ctx.chart):
        g = ctx.chart_info[c].get('gear')
        if g:
            s = np.nonzero(ctx.chart == c)[0]
            for m, k, z in GEAR[g](ctx.T[s, 0], ctx.T[s, 1]): col[s] = H.mix(col[s], np.asarray(k, np.float32) * (0.78 + 0.4 * w[s])[:, None], m); hh[s] += z
    col, _ = stencil(ctx, col); col, ro, d = H.weather_low(ctx, col, ro, mud, 0.7, wet)
    return dict(color=np.clip(col * (0.5 + 0.5 * ctx.ao)[:, None], 0, 1), rough=ro, metal=np.zeros(ctx.n), height=hh)
GEAR = {}
WEB = c3(0.345, 0.335, 0.225)


def web(ctx):
    """cotton webbing: ribbed across, frayed pale edges"""
    v = ctx.S[:, 1]; e = np.abs(ctx.T[:, 0] - 0.5) * 2; w = threads(ctx, 4.0); col = WEB * (0.72 + 0.35 * w + 0.12 * ss(0.7, 1.0, e))[:, None]
    return dict(color=col * (0.55 + 0.45 * ctx.ao)[:, None], rough=np.full(ctx.n, 0.92), metal=np.zeros(ctx.n), height=0.05 * bump(e - 0.82, 0.18) + 0.03 * w + 0 * v)


def pine(ctx, fresh, grey, age=0.5, mud=4.0, damp=0.25, f=1.0, relief=1.0):
    """sawn softwood gone grey-brown in the rain. The boards are cut well beside the pith, so the figure is narrow lines that wander a little and
    not the wide dark tongues of a flat-sawn board; knots, fine checks, damp and dirt from below, pale worn arrises. Chart parameters:
    seed, kn (knots allowed: charts that run along the board), nails [(u, v)], damp; part parameter tone = how grey"""
    pr = ctx.parts; L = ctx.L * [1.0, f, f]; sd = K.cparam(ctx, 'seed') + np.array([float(p.get('seed', 0)) for p in pr])[ctx.part]; tn = np.array([float(p.get('tone', 0.5)) for p in pr])[ctx.part]; q = sd * 7.13; si = sd.astype(int); x, y, z = L[:, 0], L[:, 1], L[:, 2]
    oy = (8 + 9 * hash01(si, 1)) * np.where(hash01(si, 3) > .5, 1, -1); oz = (8 + 9 * hash01(si, 2)) * np.where(hash01(si, 4) > .5, 1, -1); kn = fbm(x * 0.045 + q, y * 0.12, z * 0.12, 3, seed=3); r = np.hypot(y + oy + kn * 1.5, z + oz + kn * 1.5); u, v = ctx.S[:, 0], ctx.S[:, 1]
    nz = np.zeros(ctx.n); knot = np.zeros(ctx.n); W = np.array([[c['w'], c['h']] for c in ctx.chart_info])[ctx.chart]
    for c in np.unique(ctx.chart):
        i = ctx.chart_info[c]
        if not i.get('kn') or i['h'] < 1.5: continue
        s = np.nonzero(ctx.chart == c)[0]; rg = np.random.RandomState(int(sd[s[0]] * 97 + i['w'] * 13) % 99991)
        for _ in range(min(6, int(i['w'] * i['h'] / 85.0 + rg.rand()))): a, b, k = rg.uniform(0.04, 0.96) * i['w'], rg.uniform(0.1, 0.9) * i['h'], rg.uniform(0.22, 0.48); d = np.hypot((u[s] - a) / 1.7, v[s] - b) / k; nz[s] += 1.4 * np.exp(-(d / 2.4) ** 2); knot[s] = np.maximum(knot[s], ss(1.15, 0.75, np.hypot((u[s] - a) / 1.15, v[s] - b) / k))
    p = r * 1.55 + 0.9 * fbm(r * 0.45 + q, 0 * r, q, 2, seed=14) + nz; g = p % 1.0; late = ss(0.40, 0.90, g) * (1 - ss(0.92, 1.0, g)) * (0.55 + 0.9 * hash01(np.floor(p).astype(int) + si * 31, 5)); fib = fbm(x * 0.10 + q, y * 4.6, z * 4.6, 3, seed=5); st = fbm(x * 0.018 + q, y * 0.5, z * 0.5, 3, seed=6)
    Rx = np.array([w['R'][:, 0] for w in pr])[ctx.part]; end = ss(0.6, 0.85, np.abs(np.einsum('ij,ij->i', ctx.N, Rx))); big, mid = H.n3(ctx, 0.10, 4, 8), H.n3(ctx, 0.45, 4, 33)
    a = np.clip(age + (tn - 0.5) * 0.55 + st * 0.35 + 0.7 * (big - 0.5), 0, 1); col = H.mix(fresh, grey, a) * (0.94 + 0.10 * st + 0.07 * fib)[:, None]; col = col * (1 - 0.17 * late * (1 - end))[:, None]
    chk = ss(0.925, 0.985, ridged(x * 0.02 + q, y * 0.75, z * 0.75, 3, seed=9)) * (1 - end) * ss(0.3, 0.7, a); er = (np.hypot(y + oy, z + oz) * 1.5) % 1.0; col = H.mix(col, H.mix(fresh * 0.86, fresh * 0.45, 0.5 * ss(0.3, 0.9, er) + 0.35 + 0.4 * (mid - 0.5)), end * 0.9)
    col = H.mix(col, fresh * c3(0.46, 0.40, 0.36), knot * 0.8); col = H.mix(col, fresh * 0.22, np.clip(0.75 * chk + 0.55 * ctx.cav * (1 - ctx.edge), 0, 1) * 0.8)
    lo = ctx.P[:, 2] - ctx.lo[2]; wet = np.clip(damp * (1.6 * ss(9.0, 0.0, lo + 9 * (mid - 0.5)) + 1.3 * ss(0.52, 0.80, H.n3(ctx, 0.22, 4, 35, sz=0.06)) + 0.8 * (1 - ctx.ao)), 0, 0.7); col = col * (1 - wet)[:, None]; col = H.mix(col, col * 1.22 + 0.015, ctx.edge * 0.6); h = K.hf_of(ctx) + relief * (-0.08 * chk - 0.012 * late * (1 - end) + 0.012 * fib) + 0.03 * knot
    for c in np.unique(ctx.chart):
        s = np.nonzero(ctx.chart == c)[0]
        for a_, b in ctx.chart_info[c].get('nails', ()):
            a_ = a_ if a_ >= 0 else W[s[0], 0] + a_; b = b if b >= 0 else W[s[0], 1] + b; r_ = np.hypot(u[s] - a_, v[s] - b); col[s] = H.mix(H.mix(col[s], H.RUST_DK * 1.2, np.exp(-(r_ / 0.6) ** 2) * 0.40), c3(0.19, 0.165, 0.15), ss(0.25, 0.16, r_)); h[s] -= 0.05 * np.exp(-(r_ / 0.33) ** 2)
    col, k = stencil(ctx, col, 0.85); col, ro, d = H.weather_low(ctx, col, 0.82 + 0.08 * fib - 0.10 * wet, mud, 0.6); return dict(color=np.clip(col * (0.68 + 0.32 * ctx.ao)[:, None], 0, 1), rough=np.clip(ro, 0.35, 1), metal=np.zeros(ctx.n), height=h)


def crate_wood(ctx): return pine(ctx, c3(0.455, 0.385, 0.285), c3(0.400, 0.372, 0.318), 0.50, 2.6, 0.13, 1.25)
def yard_wood(ctx): return pine(ctx, c3(0.420, 0.352, 0.262), c3(0.385, 0.360, 0.312), 0.60, 5.0, 0.18)          # sawn dunnage and posts out in the weather


SH = dict(paint=odp, dirty=dirty, steel=H.steel, crate=crate_wood, rope=H.rope, canvas=cloth, web=web, rubber=H.rubber, rust=H.rust,
          black=H.flat((0.075, 0.075, 0.07), 0.5), brass=H.brass, wood=yard_wood)
KIT = K.Kit('tv_clutter', 2048, SH, metal=True)


SHARE = dict(ammo_crate=1.4, ammo_can=1.6, rucksack=1.45, jerry_can=1.45, radio_prc25=1.7, water_trailer=0.82, windsock=0.72, fsb_sign=0.88, conex=0.92, antenna_mast=0.8)      # texels follow how often and how near a prop is met


# A far LOD that drops a part must not keep the shadow the part threw: from the LOD given here on, the charts of these names are baked again
# on the far mesh, under a name of their own. The list comes from measuring every shared chart's occlusion on both meshes.
FARCH = dict(water_trailer={'wt.rail': 1, 'wt.bar': 1, 'wt.hang': 1, 'wt.cross': 1, 'wt.boxs': 1, 'wt.boxt': 1, 'wt.boxb': 1, 'wt.bumper': 1, 'wt.hatch': 1, 'wt.nose': 1, 'wt.disc': 2, 'wt.leaf': 1}, cot={'ct.end': 1, 'ct.sleeve': 1, 'ct.leg': 2},
             fsb_sign={'sf.post': 1}, conex={'cx.skid': 1}, latrine={'lt.pole': 1, 'lt.topf': 3}, antenna_mast={'an.base': 1, 'an.stake': 1}, gp_tent={'gt.vent': 1, 'gt.screen': 2}, jerry_can={'jc.bar': 1}, ammo_can={'ac.latch': 1, 'ac.lid': 1, 'ac.lever': 1})


def add(name, fn, nlod):
    """register a model; charts that only its far LODs have get little of the atlas (one screen pixel is 1 u and more out there)"""
    near = set(); far = FARCH.get(name, {})
    def f(lod):
        m = fn(lod); near.update(c.get('name') for c in m.charts if lod == 0)
        for c in m.charts:
            n = str(c.get('name')); k = n.rsplit('.', 1)[0]; l = far.get(n, far.get(k, far.get(k[:-1] if k[-1] == 'e' else k, 99)))
            if lod >= l: c['name'] = '%s~%d' % (n, l)
            c['dens'] = c.get('dens', 1.0) * SHARE.get(name, 1.0) * (1.0 if c.get('name') in near else 0.5)
        return m
    KIT.add(name, f, nlod)


# ---------------------------------------------------------------- small geometry helpers
def shell(loops, ys, mat, name, part=None, angle=40.0):
    """closed outlines (n, 2) of (x, z) at depths y -> skin"""
    n = len(loops[0]); P = np.zeros((n + 1, len(ys), 3))
    for j, (l, y) in enumerate(zip(loops, ys)): P[:n, j, 0] = l[:, 0]; P[:n, j, 2] = l[:, 1]; P[:n, j, 1] = y; P[n, j] = P[0, j]
    m = geo.surface(P, mat, part or frame()); c = P[:n].mean((0, 1)); q = m.V[m.F].mean(1) - c; q[:, 1] = 0
    if np.einsum('ij,ij->i', m.face_normals(), q).mean() < 0: m.F = m.F[:, ::-1]
    return named(m.recompute_normals(angle=angle), name)


def rounded(pts, r, k=2):
    """polygon corners rounded with k + 1 points each"""
    p = np.asarray(pts, float); n = len(p); out = []
    for i in range(n):
        a, b, c = p[i - 1], p[i], p[(i + 1) % n]; q = r[i] if np.ndim(r) else r; u = (a - b) / np.linalg.norm(a - b); v = (c - b) / np.linalg.norm(c - b); q = min(q, 0.48 * np.linalg.norm(a - b), 0.48 * np.linalg.norm(c - b))
        for t in np.linspace(0, 1, (k[i] if np.ndim(k) else k) + 1): out.append(b + u * q * (1 - t) ** 2 + v * q * t ** 2)
    return np.array(out)


def seg_d(x, z, a, b):
    a = np.asarray(a, float); b = np.asarray(b, float); d = b - a; t = np.clip(((x - a[0]) * d[0] + (z - a[1]) * d[1]) / (d @ d), 0, 1); return np.hypot(x - a[0] - t * d[0], z - a[1] - t * d[1])


def strip(sec, x0, x1, mat, name, part=None, caps=(True, True), nose=0.0, foot=None, crisp=False, **kw):
    """a bar along x with the open section sec = [(y, z) ...] (walked up the -y side, over the top toward +y): normals are the flat faces',
    so the short chamfers between them catch the light. caps: flat ends; nose: the ends chamfered by this much instead; crisp: corners
    of 90 degrees without a chamfer get two normals. 10 + 8 triangles for a batten where a bevelled box has 44"""
    s = np.asarray(sec, float); one = np.arange(len(s))
    if crisp: d = np.diff(s, axis=0); d /= np.linalg.norm(d, axis=1, keepdims=True); k = np.nonzero((d[1:] * d[:-1]).sum(1) < 0.25)[0] + 1; s = np.insert(s, k, s[k], 0); one = one + np.searchsorted(k, one)
    d = np.diff(s, axis=0); l = np.linalg.norm(d, axis=1); sn = np.stack([-d[:, 1], d[:, 0]], 1) / np.maximum(l, 1e-9)[:, None]; n = len(s); N = np.zeros((n, 2))
    for i in range(n):
        a, b = (l[i - 1] if i else 0), (l[i] if i < n - 1 else 0); N[i] = sn[i - 1] if a > 1.6 * b else (sn[i] if b > 1.6 * a else sn[i - 1] + sn[i])
    N /= np.linalg.norm(N, axis=1, keepdims=True); xs = [x0, x1] if not nose else [x0, x0 + nose, x1 - nose, x1]; P = np.zeros((len(xs), n, 3)); Q = np.zeros_like(P)
    for i, x in enumerate(xs): P[i, :, 0] = x; P[i, :, 1:] = s; Q[i, :, 1:] = N
    if nose: P[0, :, 1:] -= N * nose; P[-1, :, 1:] -= N * nose; Q[0] = [-1, 0, 0]; Q[-1] = [1, 0, 0]
    part = part or frame(o=(0, *s.mean(0))); m = named(geo.surface(P, mat, part, N=Q), name, **{'kn': 1, **kw})
    for on, i, sg in ((caps[0], 0, -1), (caps[1], -1, 1)):
        if on:
            q = (P[i][one][:-1] if np.allclose(s[0], s[-1]) else P[i][one]) if foot is None else np.vstack([P[i]] + [[[P[i, e_, 0], s[e_, 0], foot]] for e_ in (-1, 0) if abs(s[e_, 1] - foot) > 1e-3]); k_ = len(q); c = geo.Mesh(); c.V = q.copy(); c.N = np.tile([sg, 0.0, 0.0], (k_, 1)); lo = q[:, 1:].min(0); e = np.maximum(np.ptp(q[:, 1:], 0), 1e-3); c.T = (q[:, 1:] - lo) / e
            F = np.array([[0, k, k + 1] for k in range(1, k_ - 1)] if foot is None else geo.ear_clip(q[::-1, 1:])); F = F if foot is None else k_ - 1 - F; c.F = F if sg > 0 else F[:, ::-1]
            if (c.face_normals()[:, 0] * sg).sum() < 0: c.F = c.F[:, ::-1]
            c.charts = [dict(w=e[0], h=e[1], mat=mat)]; c.FC = np.zeros(len(F), np.int64); c.FP = np.zeros(len(F), np.int64); c.parts = [part]; m.add(named(c, name + 'e', **{k: v for k, v in kw.items() if k in ('pc', 'dens', 'low')}))
    m.parts = [part]; m.FP[:] = 0; return m


def batten(p0, p1, up, w, t, mat, name, r=0.2, seed=0, back=False, **kw):
    """sawn batten from p0 to p1 lying on its hidden face, `up` = away from what it is nailed to; w wide, t thick"""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float); x = (p1 - p0) / np.linalg.norm(p1 - p0); z = np.asarray(up, float); y = np.cross(z, x); L = np.linalg.norm(p1 - p0); R = np.stack([x, y, z], 1)
    m = strip(([(-w / 2, 0), (-w / 2, t - r), (-w / 2 + r, t), (w / 2 - r, t), (w / 2, t - r), (w / 2, 0)] if r else [(-w / 2, 0), (-w / 2, t), (w / 2, t), (w / 2, 0)]) + ([(-w / 2, 0)] if back else []), 0, L, mat, name, frame(o=(0, 0, t / 2), seed=seed, tone=(seed * 0.37) % 1.0), **kw)
    return m.transform(R, p0)


def ribbon(pts, side, w, t, mat, name, part=None, back=False, end=False):
    """a strap or bent flat bar through pts on something solid: its top and both edges (6 triangles per segment); back: hangs free, closed;
    end: the last cut edge closed too"""
    p = np.asarray(pts, float); T = np.gradient(p, axis=0); s = np.asarray(side, float); s = s / np.linalg.norm(s); n = np.cross(T, s); n /= np.linalg.norm(n, axis=1, keepdims=True); a, b = p - s * w / 2, p + s * w / 2
    P = np.stack([a, a + n * t, b + n * t, b] + [a] * back, 1); N = np.stack([n - s, n - s * 0.35, n + s * 0.35, n + s] + [-n - s] * back, 1); N /= np.linalg.norm(N, axis=2, keepdims=True); m = geo.surface(P.transpose(1, 0, 2), mat, part or frame(), N=N.transpose(1, 0, 2)); q = m.face_normals()
    if (q * np.concatenate([N.transpose(1, 0, 2).reshape(-1, 3)])[m.F[:, 0]]).sum() < 0: m.F = m.F[:, ::-1]
    named(m, name)
    if end: e = geo.surface(P[-1][[[0, 1], [3, 2]]], mat, m.parts[0], N=np.tile(T[-1] / np.linalg.norm(T[-1]), (2, 2, 1))); e.F = e.F if e.face_normals()[0] @ T[-1] > 0 else e.F[:, ::-1]; m.add(named(e, name + 'e'))
    return m


def loop(pts, r, sides, mat, name):
    """a closed ring of wire or bar through pts (first = last)"""
    return named(geo.tube(np.asarray(pts, float), r, sides=sides, mat=mat, part=frame(), caps=False), name)


def onto(ms, P, d):
    """points P moved along d onto the first surface of the meshes ms they meet (straps and ropes laid on cloth); a miss stays where it is"""
    T = np.concatenate([m.V[m.F] for m in ms]); d = np.asarray(d, float) / np.linalg.norm(d); a, e, f = T[:, 0], T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]; h = np.cross(d, f); det = (e * h).sum(1); det = np.where(np.abs(det) < 1e-9, 1e-9, det); out = np.array(P, float)
    for i, p in enumerate(out): s = p - a; u = (s * h).sum(1) / det; q = np.cross(s, e); v = (q @ d) / det; t = (f * q).sum(1) / det; k = (u > -1e-4) & (v > -1e-4) & (u + v < 1.0001) & (t > 0); out[i] = p + d * (t[k].min() if k.any() else 0)
    return out


def flat(m):
    """every face its own normal: square edges stay square on the far LODs' plain bars (vertices split, no triangle added)"""
    q = m.face_normals(); V = m.V[m.F].reshape(-1, 3); T = m.T[m.F].reshape(-1, 2); N = np.repeat(q / (np.linalg.norm(q, axis=1, keepdims=True) + 1e-12), 3, 0); _, i, j = np.unique(np.round(np.hstack([V, T, N, np.repeat(m.FC, 3)[:, None]]), 4), axis=0, return_index=True, return_inverse=True)
    m.V, m.T, m.N, m.F = V[i], T[i], N[i], j.reshape(-1, 3).astype(np.int64); return m


def half_turn(m): return m.copy().transform(rot('z', 180))


# ---------------------------------------------------------------- jerry can
def _jerry_face(u, v):
    """pressed ribs of the recessed side panel: a rounded X with a flat boss where it crosses, the maker's date pressed low"""
    x, z = (u - 0.5) * 16.0, (v - 0.5) * 16.0; d = np.minimum(seg_d(x, z, (-4.5, -5.2), (4.5, 5.2)), seg_d(x, z, (-4.5, 5.2), (4.5, -5.2))); q = np.hypot(x, z)
    return 0.40 * np.maximum(np.clip(1 - (d / 1.0) ** 4, 0, 1) ** 0.7, np.clip(1 - (q / 2.2) ** 8, 0, 1) ** 0.7)
K.HF['jerry'] = _jerry_face
JO = np.array([(-6.9, 0.0), (6.9, 0.0), (6.9, 14.3), (3.2, 16.6), (-6.9, 16.6)])          # the can's outline
def _jerry_far(u, v):
    """the whole face for the far LOD on one chart (18 x 18 u): rim, step and pressed panel"""
    x, z = (u - 0.5) * 18.0, (v - 0.5) * 18.0 + 8.3; e = np.roll(JO, -1, 0) - JO; d = np.min([(a[1] - 0) * 0 + ((x - p[0]) * -a[1] + (z - p[1]) * a[0]) / np.hypot(*a) for p, a in zip(JO, e)], 0)
    return np.where(d > 2.2, _jerry_face(x / 16.0 + 0.5, (z - 8.0) / 16.0 + 0.5), 0) - 0.42 * ss(1.5, 2.3, d)
K.HF.update(jerryf=_jerry_far, capk=lambda u, v: 0.07 * np.sin(2 * np.pi * u * 26) * (v > 0.22) * (v < 0.52))


def jerry_can(lod=0):
    m = geo.Mesh(); k = 2 if lod == 0 else 1
    O = JO
    ins = lambda d: rounded(geo.offset_poly(O, -d), [max(r - d, 0.3) for r in (1.5, 1.5, 1.6, 1.4, 1.5)], (k, k, k + (lod == 0), k + (lod == 0), k)) if lod < 2 else geo.offset_poly(O, -d); o = ins(0.0); i1 = ins(0.75)
    if lod == 0: L, Y = [i1, o, o, ins(-0.16), o, o, i1], [-3.3, -2.6, -0.24, 0.0, 0.24, 2.6, 3.3]
    elif lod == 1: L, Y = [i1, o, o, i1], [-3.3, -2.6, 2.6, 3.3]
    else: L, Y = [o, o], [-3.3, 3.3]
    m.add(shell(L, Y, 'paint', 'jc.skin'))
    for s in (-1, 1):                                                   # both faces: a flat rim, the step down, the pressed panel
        a = i1 if lod < 2 else o; b = ins(1.7); c = ins(2.2); y = 3.3 * s; yi = y - 0.42 * s
        if lod < 2:
            P = np.zeros((len(a) + 1, 3, 3))
            for j, (l, yy) in enumerate(((a, y), (b, y), (c, yi))): P[:-1, j] = np.stack([l[:, 0], np.full(len(l), yy), l[:, 1]], 1)
            P[-1] = P[0]; r = geo.surface(P if lod == 0 else P[:, [0, 2]], 'paint', frame()); r.F = r.F if s > 0 else r.F[:, ::-1]
            if (r.face_normals()[:, 1] * s).sum() < 0: r.F = r.F[:, ::-1]
            m.add(named(r.recompute_normals(angle=50), 'jc.rim'))
        ring = c if lod < 2 else o; ce = np.array([0.0, yi if lod < 2 else y, 8.0]); g = geo.disk(ce, np.stack([ring[:, 0], np.full(len(ring), ce[1]), ring[:, 1]], 1), (0, s, 0), 'paint', frame())
        if lod < 2: g.T = np.stack([g.V[:, 0] * -s / 16.0 + 0.5, (g.V[:, 2] - 8.0) / 16.0 + 0.5], 1); g.charts[0].update(w=16.0, h=16.0); m.add(named(g, 'jc.face', hf='jerry', st=[('jc', (0.36, 0.115, 0.64, 0.20))]))
        else: g.T = np.stack([g.V[:, 0] * -s / 18.0 + 0.5, (g.V[:, 2] - 8.3) / 18.0 + 0.5], 1); g.charts[0].update(w=18.0, h=18.0); m.add(named(g, 'jc.facef', hf='jerryf'))
    if lod < 2:
        for y in (-1.95, 0.0, 1.95):                                       # three carrying bars
            p = [(-5.6, y, 16.4), (-4.7, y, 18.3), (-3.4, y, 18.6), (0.7, y, 18.5), (1.7, y, 16.4)] if lod == 0 else [(-5.5, y, 16.4), (-4.4, y, 18.4), (0.7, y, 18.4), (1.7, y, 16.4)]
            m.add(named(pole(p, 0.40, 5 if lod == 0 else 3, 'paint', caps=(False, False)), 'jc.bar', grip=18.5, thin=0.6))
        n = 12 if lod == 0 else 7; C = (4.62, 0, 0); nk = [(1.62, 14.3 if lod == 0 else 13.3), (1.62, 16.5)]; cp = [(1.62, 16.35), (2.12, 16.4), (2.16, 17.55), (1.86, 17.95), (0, 18.05)] if lod == 0 else [(2.12, 16.3), (2.1, 17.8), (0, 18.05)]          # a short neck and the low wide screw cap, under the bars; its chain
        m.add(named(geo.lathe(nk, n, 'paint').transform(None, C), 'jc.neck')); m.add(named(geo.lathe(cp, n, 'paint').transform(None, C), 'jc.cap', hf='capk' if lod == 0 else None, thin=0.3))
        if lod: m.T[-3 * (n + 1):, 1] = np.tile([0.125, 0.45, 1.0], n + 1)          # the cap keeps the near one's picture: its knurl belongs on the wall
        if lod == 0: m.add(named(pole([(2.9, 1.35, 16.9), (2.5, 1.95, 16.75), (2.0, 1.5, 16.5)], 0.16, 3, 'steel', caps=(False, False)), 'jc.chain'))
    else:
        m.add(named(bevel_box(-5.5, -2.3, 16.4, 1.8, 2.3, 18.6, 0.5, 'paint', skip=('-z',)), 'jc.farbar')); m.add(named(bevel_box(2.6, -2.0, 14.6, 6.7, 2.0, 18.0, 0.4, 'paint', skip=('-z',)), 'jc.farcap'))
        for c in m.charts: c['dens'] = 0.5
    return K.fit0(m, lod, (-7, -3.4, 0), (7, 3.4, 19))
H.STENCILS['jc'] = H.stencil_img(['20-5-67'], 192, 48, color=(0.30, 0.30, 0.20))


# ---------------------------------------------------------------- ammunition can
def _can_side(u, v):
    """long side: a raised picture-frame bead round a flat field for the stencil"""
    x, z = (u - 0.5) * 15.0, v * 9.6; d = np.maximum(np.abs(x) - 5.9, np.abs(z - 4.6) - 3.2); return 0.20 * bump(d, 0.42)
def _can_end(u, v):
    x, z = (u - 0.5) * 7.0, v * 9.6; d = np.maximum(np.abs(x) - 2.2, np.abs(z - 4.2) - 2.7); return 0.18 * bump(d, 0.4)
K.HF.update(canside=_can_side, canend=_can_end, canside_t=lambda u, v: _can_side(v, u),          # the box's y faces run (z, x)
            canlid=lambda u, v: 0.16 * bump(np.maximum(np.abs((u - .5) * 14.6) - 5.6, np.abs((v - .5) * 7.3) - 2.3), 0.45),
            lever=lambda u, v: 0.10 * bump(np.maximum(np.abs(u - .5) * 2 - 0.55, np.abs(v - .55) * 2.6 - 0.55), 0.22) - 0.08 * (np.abs(v - 0.13) < 0.05))


def ammo_can(lod=0):
    """M2A1-type can: ribbed body, lid with a rolled edge, cam lever and wire bail on the +x end, folding wire handle"""
    m = geo.Mesh(); st = dict(st=[('can', (0.17, 0.24, 0.83, 0.74))])
    if lod < 2:
        b = bevel_box(-7.0, -3.3, 0.0, 7.0, 3.3, 9.5, 0.45, 'paint', skip=('+z',)); m.add(named(b, 'ac.body')); own = {0: 'canend', 1: 'canend', 2: 'canside_t', 3: 'canside_t'}
        for i, c in enumerate(m.charts):
            if i in own: c['hf'] = own[i]
            if i in (2, 3): c['name'] = 'ac.body.s'; c.update(st); c['st_t'] = 1
        for i in (0, 1): m.charts[i]['name'] = 'ac.body.0'
        m.add(named(bevel_box(-7.3, -3.65, 9.0, 7.3, 3.65, 10.25, 0.32, 'paint'), 'ac.lid')); m.charts[-1]['hf'] = 'canlid'
        m.add(named(bevel_box(7.0, -1.5, 3.0, 7.28, 1.5, 9.2, 0.1, 'paint', skip=('-x',)), 'ac.latch')); l = named(bevel_box(7.24, -1.1, 4.6, 7.55, 1.1, 8.8, 0.14, 'paint', skip=('-x',)), 'ac.lever'); l.charts[0]['hf'] = 'lever'; m.add(l)
        if lod == 0:                                                              # the bail: one wire from the lever's pivots up and over the catch on the lid
            m.add(named(pole([(7.40, -0.98, 6.2), (7.50, -1.62, 9.3), (7.42, -1.5, 10.2), (6.86, -1.28, 10.42), (6.86, 1.28, 10.42), (7.42, 1.5, 10.2), (7.50, 1.62, 9.3), (7.40, 0.98, 6.2)], 0.13, 4, 'steel', caps=(False, False)), 'ac.wire'))
            m.add(named(batten((7.0, -0.95, 10.2), (7.0, 0.95, 10.2), (0, 0, 1), 0.24, 0.42, 'steel', 'x', 0), 'ac.catch'))
            m.add(named(pole([(-7.25, -2.6, 9.0), (-7.25, 2.6, 9.0)], 0.25, 5, 'steel'), 'ac.hinge'))
            for s in (-1, 1):                                                       # handle: a flat strap folded in two wire loops
                m.add(named(pole([(s * 3.9, -0.9, 10.2), (s * 3.9, -0.8, 10.6), (s * 3.9, 0.8, 10.6), (s * 3.9, 0.9, 10.2)], 0.16, 4, 'steel', caps=(False, False)), 'ac.loop'))
                m.add(named(bevel_box(s * 3.3, -0.55, 10.2, s * 4.5, 0.55, 10.42, 0.08, 'paint', skip=('-z',)), 'ac.clip'))
        p = [(-3.9, 0, 10.5), (-3.4, 0, 10.72), (0, 0, 10.78), (3.4, 0, 10.72), (3.9, 0, 10.5)] if lod == 0 else [(-4.2, 0, 10.0), (-3.5, 0, 10.7), (3.5, 0, 10.7), (4.2, 0, 10.0)]          # far: a flat bar with both ends sunk in the lid
        h = pole(p, 0.32, 5 if lod == 0 else 4, 'steel', caps=(False, False)); h.V[:, 1] *= 1.7; m.add(named(h, 'ac.grip', **({'grip': 10.6} if lod == 0 else {})))
    else:
        m.add(named(bevel_box(-7.3, -3.6, 0, 7.4, 3.6, 10.6, 0.1, 'paint', skip=('-z',)), 'ac.far', dens=0.9)); m.charts[2].update(st, st_t=1); m.charts[3].update(st, st_t=1)
    for i in range(len(m.charts)):
        q = m.FC == i
        if m.charts[i].get('st_t') and m.V[m.F[q]][..., 1].mean() > 0: K.flip_u(m, [i], 1)
    return K.fit0(m, lod, (-7.5, -3.8, 0), (7.5, 3.8, 10.9))


# ---------------------------------------------------------------- ammunition crate
def _crate_end(u, v):
    """end panel (15.4 x 12.1): the long sides' end grain left and right of it, the joint of its own two boards"""
    y, z = np.abs(u - 0.5) * 15.4, v * 12.1; return -0.14 * np.maximum(bump(y - 7.0, 0.14), bump(z - 6.2, 0.12) * (y < 7.0))
K.HF['crend'] = _crate_end
CR = (dict(st=[('crateb', (0.17, 0.22, 0.83, 0.80))]), dict(st=[('crate', (0.285, 0.12, 0.715, 0.86))]))          # lower board / upper board, clear of the hasps at x +-9.8


def ammo_crate(lod=0):
    """small-arms crate: two sawn boards a side nailed round pine ends, battens, a three-board lid with cleats, rope beckets, strap
    hinges behind and hasps in front. The board joints are V grooves in one closed skin: nothing to look into"""
    m = geo.Mesh(); r = 0.2; A = lambda x, n=None, **k: m.add(named(x, n, **k) if n else x)
    nl = [(1.1, 1.5), (1.1, -1.5), (-1.1, 1.5), (-1.1, -1.5)]
    side = [[(-7.75, 0.5), (-7.95, 0.72), (-7.95, 6.62), (-7.66, 6.8)], [(-7.66, 6.8), (-7.95, 6.98), (-7.95, 12.9)]]
    if lod == 0:
        for j, s in enumerate(side):
            for q, tone in (('', 0.45 + 0.35 * j), ('b', 0.75 - 0.4 * j)):                      # the back has boards of its own, without the words
                b = strip(s, -17.9, 17.9, 'crate', 'cr.side%d%s' % (j, q), frame(o=(0, -7.6, 4 + 6 * j), seed=3 + j + 6 * (q == 'b'), tone=tone), caps=(False, False), nose=0.22, seed=3 + j, nails=nl, **(CR[j] if not q else {})); m.add(half_turn(b) if q else b)
        lid = [[(-8.03, 12.55), (-8.03, 13.38), (-7.83, 13.6), (-2.95, 13.6), (-2.7, 13.2)], [(-2.7, 13.2), (-2.45, 13.6), (2.55, 13.6), (2.8, 13.2)], [(2.8, 13.2), (3.05, 13.6), (7.83, 13.6), (8.03, 13.38), (8.03, 12.55)]]
        for j, s in enumerate(lid): m.add(strip(s, -18.15, 18.15, 'crate', 'cr.lid%d' % j, frame(o=(0, -5.3 + 5.3 * j, 13), seed=7 + j, tone=(0.75, 0.35, 0.95)[j]), foot=12.55, seed=7 + j, nails=[(4.6, 2.2 if j != 1 else 1.4), (-4.6, 2.2 if j != 1 else 1.4), (5.2, -2.2 if j != 1 else -1.4), (-5.2, -2.2 if j != 1 else -1.4)]))
        A(geo.surface(np.array([[(-17.9, 7.5, 0.5), (-17.9, -7.5, 0.5)], [(17.9, 7.5, 0.5), (17.9, -7.5, 0.5)]]), 'crate', frame(o=(0, 0, 0), seed=12)), 'cr.bot', dens=0.25)
        for s in (-1, 1):
            Y = 7.75; e = geo.surface(np.array([[(s * 17.9, s * y, z) for z in (0.5, 12.6)] for y in (-Y, Y)]), 'crate', frame(R=rot('z', 90), o=(s * 17.9, 0, 6), seed=14, tone=0.4)); A(e, 'cr.end', hf='crend', seed=14, st=[('crate2', (0.66, 0.34, 0.90, 0.66))])
            for k, (z, n) in enumerate(((2.65, 'cr.batt0'), (9.8, 'cr.batt1'))): m.add(batten((s * 17.88, -s * 7.9, z), (s * 17.88, s * 7.9, z), (s, 0, 0), 2.2, 0.9, 'crate', n, r, seed=15 + k, nails=[(1.0, 1.9), (-1.0, 2.0), (4.0, 1.3), (-4.0, 2.4)]))
            m.add(batten((s * 13.4, -8.02, 13.58), (s * 13.4, 8.02, 13.58), (0, 0, 1), 2.1, 0.44, 'crate', 'cr.cleat', 0.12, seed=17, nails=[(1.5, 0.8), (-1.5, 1.6), (6.6, 1.6), (-6.4, 0.9)]))
            m.add(batten((s * 12.9, -7.7, 0.52), (s * 12.9, 7.7, 0.52), (0, 0, -1), 2.6, 0.52, 'crate', 'cr.skid', 0, seed=18, dens=0.6))
            t = np.linspace(0, 1, 7); p = np.stack([s * (18.75 + 0.42 * np.sin(np.pi * t)), -4.4 + 8.8 * t, 9.6 - 3.9 * np.sin(np.pi * t) ** 0.8], 1); A(pole(p, 0.42, 5, 'rope', caps=(False, False)), 'cr.rope')
            for q in (-1, 1): A(geo.lathe([(0.0, -0.3), (0.75, 0.0), (0.0, 0.55)], 5, 'rope').transform(rot('y', 90 * s), (s * 18.8, q * 4.5, 9.7)), 'cr.knot')
            A(ribbon([(s * 9.8, -4.6, 13.6), (s * 9.8, -8.02, 13.62), (s * 9.8, -8.2, 13.3), (s * 9.8, -8.1, 9.3)], (1, 0, 0), 1.5, 0.16, 'steel', 'cr.hasp')); A(bevel_box(s * 9.8 - 1.1, -8.62, 9.8, s * 9.8 + 1.1, -8.1, 12.3, 0.16, 'steel', skip=('+y',)), 'cr.cam')
            A(pole([(s * 9.8 - 1.0, -8.72, 9.9), (s * 9.8 + 1.0, -8.72, 9.9)], 0.24, 4, 'steel'), 'cr.pin')
            A(ribbon([(s * 9.8, 7.96, 8.6), (s * 9.8, 7.96, 12.3), (s * 9.8, 8.05, 12.7), (s * 9.8, 8.05, 13.62), (s * 9.8, 3.8, 13.6)], (1, 0, 0), 1.5, 0.14, 'steel', 'cr.hinge'))
    elif lod == 1:
        for j, (a, b) in enumerate(((0.5, 6.8), (6.8, 12.7))):
            for n in ('', 'b'): q = strip([(-7.95, a), (-7.95, b)], -17.9, 17.9, 'crate', 'cr.side%d%s' % (j, n), caps=(False, False)); m.add(half_turn(q) if n else q)
        for s in (-1, 1):
            e = geo.surface(np.array([[(s * 17.9, s * y, z) for z in (0.5, 12.6)] for y in (-7.95, 7.95)]), 'crate', frame()); A(e, 'cr.end')
            for z, n in ((2.65, 'cr.batt0'), (9.8, 'cr.batt1')): m.add(batten((s * 17.88, -s * 7.9, z), (s * 17.88, s * 7.9, z), (s, 0, 0), 2.2, 0.9, 'crate', n, 0))
            A(pole([(s * 18.8, -4.4, 9.6), (s * 19.2, -2, 6.2), (s * 19.2, 2, 6.2), (s * 18.8, 4.4, 9.6)], 0.42, 3, 'rope', caps=(False, False)), 'cr.rope'); m.add(batten((s * 13.4, -8.02, 13.58), (s * 13.4, 8.02, 13.58), (0, 0, 1), 2.1, 0.44, 'crate', 'cr.cleat', 0))
            A(ribbon([(s * 9.8, -8.1, 13.6), (s * 9.8, -8.1, 9.3)], (1, 0, 0), 1.9, 0.5, 'steel', 'cr.haspf')); A(ribbon([(s * 9.8, 7.96, 8.6), (s * 9.8, 8.05, 13.6)], (1, 0, 0), 1.5, 0.14, 'steel', 'cr.hingef'))
        m.add(strip([(-8.1, 12.55), (-8.1, 13.6), (8.1, 13.6), (8.1, 12.55)], -18.15, 18.15, 'crate', 'cr.lidf', frame(o=(0, 0, 13), seed=7, tone=0.6), dens=0.7, hf='crlid'))
        A(geo.surface(np.array([[(-17.9, 7.95, 0.1), (-17.9, -7.95, 0.1)], [(17.9, 7.95, 0.1), (17.9, -7.95, 0.1)]]), 'crate', frame()), 'cr.bot')
    else: m.add(named(bevel_box(-18.6, -8.0, 0.0, 18.6, 8.0, 13.9, 0.1, 'crate', frame(o=(0, 0, 7), seed=7), skip=('-z',)), 'cr.far', dens=0.6)); m.charts[2].update(hf='crfar', st_t=1, st=[('crateb', (0.17, 0.10, 0.83, 0.42)), ('crate', (0.285, 0.53, 0.715, 0.86))]); m.charts[3]['hf'] = 'crfar'
    return K.fit0(m, lod, (-19.3, -9.0, 0), (19.3, 8.0, 14.0))
K.HF['crfar'] = lambda u, v: -0.25 * np.maximum(bump(u * 13.9 - 6.8, 0.35), bump(u * 13.9 - 12.6, 0.35))
K.HF['crlid'] = lambda u, v: -0.2 * np.maximum(bump(v * 18.3 - 6.5, 0.2), bump(v * 18.3 - 11.9, 0.2))


add('jerry_can', jerry_can, 3); add('ammo_can', ammo_can, 3); add('ammo_crate', ammo_crate, 3)


# ---------------------------------------------------------------- rucksack
def folds(a, z, s, lean=0.0, f=0.32):
    """cloth over a full load: long soft folds (a round it, z up it, in units), sharper in the valleys than on the crowns; lean tips them"""
    x = a + lean * z; w = fbm(x * 0.12 + s, z * 0.10, s * 1.3, 2, seed=41) * 2.6; r = fbm(x * f + w, z * f * 0.42 - w * 0.5, s * 2.1, 3, seed=42); return np.clip(1 - np.abs(r) * 2.4, 0, 1) ** 1.6


SECT = lambda t, e: np.sign(t) * np.abs(t) ** e
RB = dict(a=6.15, b=4.55, H=13.4)                  # the bag: half width, half depth, height to the draw hem


def _bag(u, v):
    a = (u - 0.5) * 34.0; z = v * RB['H']; t = np.abs(a) / 17.0                                        # a = 0 is the middle of the front
    g = 0.55 * folds(a, z, 3.1, 0.25) * ss(1.0, 3.0, z) + 0.45 * folds(a, z, 8.7, -0.5, 0.5) * ss(8.0, 3.0, z)          # load folds; slump folds low down
    g = g + 0.35 * np.sin(a * 1.9 + 2.0 * fbm(a * 0.3, z * 0.2, 0 * a, 2, seed=43)) * ss(9.5, 13.0, z)                    # gathers under the draw hem
    return g + 0.8 * fbm(a * 0.11 + 5, z * 0.13, 0 * a, 2, seed=44) + 0.18 * bump(z - 1.1, 0.35) - 0.35 * bump(np.abs(np.abs(a) - 3.4), 0.9) * ss(3.5, 9.0, z) - 0.0 * t
def _flap(u, v):
    """the lid: u round it, v from the hem to the crown: hem tape, the pull of the two straps, creases running from them"""
    a = (u - 0.5) * 36.0; z = v * 8.6; g = 0.42 * folds(a, z, 5.3, 0.6, 0.42) * ss(0.4, 2.0, z) + 0.7 * fbm(a * 0.14, z * 0.18, 0 * a + 3, 2, seed=45)
    return g + 0.10 * bump(z - 0.45, 0.45, 0.3) - 0.40 * bump(np.abs(np.abs(a) - 3.4), 1.3) * ss(6.0, 1.0, z)
def _pock(u, v):
    a = (u - 0.5) * 11.0; z = v * 8.4; g = 0.30 * folds(a, z, 2.2, 0.3, 0.30) + 0.5 * fbm(a * 0.2 + 9, z * 0.2, 0 * a, 2, seed=46); lip = 0.30 * ss(5.15, 5.35, z); return g * 0.9 + lip + 0.10 * bump(z - 5.6, 0.25, 0.3)
def _roll(u, v):
    a = v * 15.0; g = 0.30 * folds(u * 13.0, a, 6.6, 0.0, 0.5) + 0.12 * np.sin(u * 6.283 + 2.0 * a / 15.0) - 0.0; k = np.maximum(bump(a - 4.0, 1.4), bump(a - 11.0, 1.4)); return g * (1 - 0.6 * k) - 0.40 * k
K.HF.update(rkbag=_bag, rkflap=_flap, rkpock=_pock, rkroll=_roll, rkcant=lambda u, v: 0.22 * folds(u * 9.0, v * 8.0, 7.7, 0.2, 0.28) + 0.28 * ss(0.60, 0.63, v) + 0.0)
DK = c3(0.075, 0.075, 0.07); STITCH = c3(0.42, 0.40, 0.28)


def _g_flap(u, v):
    a = (u - 0.5) * 36.0; z = v * 8.6; s = np.abs(np.abs(a) - 3.4); m = ss(0.56, 0.50, s) * (np.abs(a) < 9); return [(0.5 * ss(0.08, 0.03, np.abs(z - 0.95)) * ss(0.2, 0.6, np.sin(a * 11)), STITCH, 0 * a), (m, WEB, 0.11 * m)]
def _g_bag(u, v):
    a = (u - 0.5) * 34.0; z = v * RB['H']; s = np.abs(np.abs(a) - 3.4); m = ss(0.56, 0.50, s) * (np.abs(a) < 9) * (z > 4.0); return [(m, WEB, 0.11 * m), (0.45 * ss(0.08, 0.03, np.abs(z - 1.55)) * ss(0.2, 0.6, np.sin(a * 11)), STITCH, 0 * a)]
def _g_pock(u, v):
    a = (u - 0.5) * 11.0; z = v * 8.4; m = ss(0.42, 0.37, np.abs(a)) * (z > 2.6) * (z < 6.6); b = (np.maximum(np.abs(a) - 0.6, np.abs(z - 4.3) - 0.42) < 0) * 1.0; return [(0.55 * ss(5.32, 5.1, z) * ss(4.6, 5.1, z), DK, 0 * a), (m, WEB, 0.08 * m), (b, DK, 0.10 * b)]
def _g_roll(u, v):
    a = v * 15.0; m = np.maximum(ss(0.5, 0.45, np.abs(a - 4.0)), ss(0.5, 0.45, np.abs(a - 11.0))); return [(m, WEB, 0.12 * m)]
def _g_cant(u, v):
    s = np.abs(u - .5) * 9.0; m = ss(0.2, 0.16, np.abs(np.hypot((np.abs((u - .5) * 9.0) - 1.6), (v - .56) * 8.0) - 0.05)); return [(0.6 * ss(0.615, 0.60, v) * ss(0.52, 0.60, v), DK, 0 * s), (m, c3(0.16, 0.15, 0.10), 0.12 * m)]
GEAR['spiral'] = lambda u, v: [(0.7 * ss(0.26, 0.10, np.hypot(u - .5, (v - .5) * 1.18)), DK * 0.6, 0 * u)]          # the dark inside of a rolled poncho
GEAR.update(flap=_g_flap, bag=_g_bag, pock=_g_pock, roll=_g_roll, cant=_g_cant)


def loft(rows, nu, mat, name, hf=None, closed=True, a0=-np.pi, a1=np.pi, e=0.62, lod=0, k=1.0, turn=None, **kw):
    """soft skin from rows (z, half width, half depth, x, y): superellipse sections, chart u = 0.5 in the middle of the front (-y), v up;
    displaced by the height function (its texture holds the rest); turn: the columns' own angles in degrees, 0 = front"""
    t = (np.linspace(a0, a1, nu + 1) if turn is None else np.radians(turn)) - np.pi / 2; r = np.asarray(rows, float); P = np.stack([np.stack([x + a * SECT(np.cos(t), e), y + b * SECT(np.sin(t), e), 0 * t + z], 1) for z, a, b, x, y in r], 1)
    m = geo.surface(P, mat, frame()); q = m.face_normals()
    if (q * (m.V[m.F].mean(1) - [r[:, 3].mean(), r[:, 4].mean(), r[:, 0].min() - 3])).sum() < 0: m.F = m.F[:, ::-1]
    m.recompute_normals(angle=179)
    if hf: m.V = m.V + m.N * (k * (K.HF[hf](m.T[:, 0], m.T[:, 1]) - 0.35))[:, None]
    g = m.V.reshape(nu + 1, len(r), 3); j = r[:, 1:3].min(1) < 0.2; g[:, j] = P[:, j] + [0, 0, k * 0.1]                 # the crown stays a point
    if closed: g[-1] = g[0]
    return named(m, name, **({**kw, 'hf': hf} if hf else kw))


def pouch(w, d, h, nu, nv, mat, name, hf, lod=0, foot=0.0, **kw):
    """a stuffed pocket on a wall: half a cushion, w wide, h high, standing d off the plane y = 0 toward -y"""
    # five rows: two of them round the pocket's top off
    s = np.array([0, 0.20, 0.50, 0.78, 0.93, 1.0]) if nv == 5 else np.linspace(0, 1, nv + 1); q = np.sin(np.pi * np.clip(s * 0.94 + 0.03, 0, 1)) ** 0.42; q[0] *= 1 - foot; rows = [(h * x, w / 2 * (0.86 + 0.14 * k), d * k, 0, 0) for x, k in zip(s, q)]; rows[0] = (0.0, w * 0.40, d * 0.35, 0, 0); rows[-1] = (h, w * 0.42, 0.02, 0, 0)
    return loft(rows, nu, mat, name, hf, closed=False, a0=-np.pi / 2, a1=np.pi / 2, e=0.55, lod=lod, k=0.8 if lod == 0 else 0.4, **kw)


def rucksack(lod=0):
    """a loaded nylon rucksack leaning back a little on its frame: the bag slumped and creased, a lid drawn down by two web straps, a front
    pocket, a side pocket, a canteen, a poncho roll under the lid straps, padded shoulder straps on a black tube frame"""
    b = geo.Mesh(); A = b.add; n = (16, 9, 7)[lod]; a, d = RB['a'], RB['b']; z = [0.0, 1.3, 4.0, 7.0, 10.2, 13.4] if lod == 0 else ([0.0, 1.5, 6.5, 13.4] if lod == 1 else [0.0, 6.5, 13.4]); far = ('', '1', '2')[lod]          # each far LOD bakes its own bag and lid: straps and frame are gone there, and so are their shadows
    prof = lambda x: 0.97 + 0.08 * np.sin(np.pi * np.clip((x + 1.5) / 13.0, 0, 1)) - 0.09 * np.clip(1 - x / 1.2, 0, 1); g_ = dict(gear='bag') if lod == 0 else dict(gear='bag', dens=1.3 if lod == 1 else 0.8)
    bag = loft([(x, a * prof(x) * (1.08 if lod == 2 and x < 9 else 1), d * prof(x), 0, 0) for x in z], n, 'canvas', 'rk.bag' + far, 'rkbag', lod=lod, k=1.0 if lod < 2 else 0.5, **g_); A(bag)
    top = [(10.4, a * 1.075, d * 1.09), (12.9, a * 1.09, d * 1.10), (14.6, a * 0.99, d * 0.99), (15.5, a * 0.70, d * 0.68), (15.8, a * 0.02, d * 0.02)] if lod == 0 else ([(10.4, a * 1.075, d * 1.09), (13.6, a * 1.08, d * 1.09), (15.5, a * 0.72, d * 0.70), (15.8, a * .02, d * .02)] if lod == 1 else [(10.2, a * 1.07, d * 1.08), (14.2, a, d), (15.8, a * .02, d * .02)])
    g_['gear'] = 'flap'; fl = loft([(x, p, q, 0, -0.1) for x, p, q in top], n, 'canvas', 'rk.flap' + far, 'rkflap', lod=lod, k=0.9 if lod < 2 else 0.5, **g_); A(fl)
    if lod == 0:                                                              # hem turned under, so the lid has a thickness
        q = fl.V.reshape(n + 1, len(top), 3)[:, 0]; g = geo.surface(np.stack([q, q * [0.90, 0.90, 1] + [0, 0, 0.35]], 1), 'canvas', frame()); g.F = g.F if g.face_normals()[:, 2].sum() < 0 else g.F[:, ::-1]; A(named(g.recompute_normals(angle=179), 'rk.hem'))
    pk = pouch(9.0, 3.7, 8.0, (11, 6, 3)[lod], (5, 3, 2)[lod], 'canvas', 'rk.pock' if lod == 0 else 'rk.pocks', 'rkpock', lod, gear='pock').transform(None, (0.2, -d * (0.93 if lod == 0 else 0.84), 0.8)); A(pk)          # far off the bag has fewer sides: the pockets sit deeper, no gap opens
    if lod < 2:
        P = pouch(6.8, 3.3, 7.4, (9, 5)[lod], (5, 3)[lod], 'canvas', 'rk.pocks', 'rkpock', lod, gear='pock').transform(rot('z', 90), (a * (0.90 if lod == 0 else 0.82), 0.2, 0.8)); A(P)
        P = pouch(5.8, 3.3, 7.0, (8, 4)[lod], (4, 2)[lod], 'canvas', 'rk.cant', 'rkcant', lod, gear='cant').transform(rot('z', -90), (-a * (0.90 if lod == 0 else 0.82), 0.0, 2.2)); A(P)
    r = pole([(-7.4, 0.3, 16.75), (-2.6, 0.0, 16.95), (2.6, 0.0, 17.0), (7.4, 0.4, 16.9)] if lod == 0 else [(-7.4, 0.2, 17.2), (7.4, 0.3, 17.2)], 2.15, (10, 6, 5)[lod], 'canvas'); r.charts[0].update(hf='rkroll', gear='roll')
    for c in r.charts[1:]: c.update(hf='rkspiral', gear='spiral')
    A(named(r, 'rk.roll'))
    if lod == 0:
        A(named(geo.lathe([(0.95, 0), (0.9, 1.3), (0, 1.4)], 7, 'black').transform(None, (-a - 0.9, 0, 8.7)), 'rk.ccap'))
        for s in (-1, 1):                                                       # lid straps: out from under the poncho roll, down the lid along the painted web, over the hem, to the pocket; the buckle sits on the hem
            zz = [14.4, 12.6, 11.0, 10.3, 9.7, 8.9, 7.9]; f_ = lambda x, z: max((onto([bag, fl, pk], [(x + q, -30.0, z)], (0, 1, 0))[0] for q in (-0.45, 0, 0.45)), key=lambda c: -c[1]) * [0, 1, 1] + [x, 0, 0]          # each point clears the highest fold under the strap's width
            p = np.array([f_(s * (3.4 - (0, 0, 0, 0, 0.1, 0.35, 0.7)[k]), zz[k]) for k in range(7)]); y = p[:, 1].copy(); y[4] = min(y[4], 0.5 * (y[3] + y[5]) + 0.4); p[:, 1] = y - [0.12, 0.12, 0.12, 0.14, 0.12, 0.17, 0.10]; p[:, 2] += [0.12, 0, 0, 0, 0.04, 0.20, 0.10]; p = np.vstack([onto([fl], [(s * 3.4, -1.5, 30.0)], (0, 0, -1)), p])          # the pocket's top is nearly level: lift there
            q = np.array([p[0] + (p[1] - p[0]) * a_ + [b_, 0, 0] for a_ in (0.0, 0.2, 0.4, 0.6, 0.8) for b_ in (-0.5, 0, 0.5)]); p[0, 2] += 0.08 + max(0.0, (onto([fl], q + [0, 0, 9.0], (0, 0, -1)) - q)[:, 2].max()); p[1, 2] += 0.5 * (p[0, 2] - q[1, 2])          # the lid is a dome: the first stretch has to clear it all the way
            A(ribbon(p, (1, 0, 0), 0.95, 0.12, 'web', 'rk.tail', end=True)); v = p[4] - p[2]; v /= np.linalg.norm(v); A(batten(p[3] - [0.78, 0.10, 0], p[3] + [0.78, -0.10, 0], np.cross(v, (1, 0, 0)) * (1 if np.cross(v, (1, 0, 0))[1] < 0 else -1), 1.15, 0.36, 'black', 'rk.buck', 0.13))
            A(named(ribbon([(s * 3.0, d + 0.3, 14.2), (s * 3.4, d + 1.3, 11.8), (s * 3.9, d + 1.25, 7.0), (s * 4.6, d + 0.2, 2.4)], (-1, 0, 0), 2.0, 0.45, 'canvas', 'x', back=True), 'rk.should')); A(named(pole([(s * 5.1, d + 0.55, 0.3), (s * 4.9, d + 0.75, 14.8)], 0.32, 4, 'black', caps=(False, True)), 'rk.frame'))
        A(named(pole([(-5.1, d + 0.6, 2.0), (5.1, d + 0.6, 2.0)], 0.3, 4, 'black', caps=(False, False)), 'rk.frame2')); A(named(pole([(-4.9, d + 0.75, 13.6), (4.9, d + 0.75, 13.6)], 0.3, 4, 'black', caps=(False, False)), 'rk.frame2'))
    elif lod == 1:
        for s in (-1, 1): A(named(ribbon([(s * 3.0, d + 0.2, 14.2), (s * 3.6, d + 1.3, 9.8), (s * 4.6, d + 0.1, 2.4)], (-1, 0, 0), 2.0, 0.45, 'canvas', 'x', back=True), 'rk.should')); A(named(pole([(s * 5.1, d + 0.55, 0.3), (s * 4.9, d + 0.75, 14.8)], 0.38, 3, 'black', caps=(False, False)), 'rk.frame'))
    b.V[:, 0] -= 0.07 * b.V[:, 2]; b.V[:, 1] += 0.06 * b.V[:, 2]; b.transform(rot('z', 13))
    if lod == 0: p, q = b.bounds(); lo, hi = np.array([-11.9, -8.9, 0.0]), np.array([5.8, 5.8, 19.8]); rucksack.k = (p, (hi - lo) / (q - p), lo)
    p, k, lo = rucksack.k; b.V = (b.V - p) * k + lo; return b
rucksack.k = None
def _spiral(u, v):
    x, y = (u - .5) * 2, (v - .5) * 2; y = y * 1.18 + 0.12 * np.sin(2.6 * x); r = np.hypot(x, y); a = np.arctan2(y, x) / (2 * np.pi); n = fbm(x * 1.7, y * 1.7, 0 * x, 2, seed=47)
    return (0.085 * np.cos(2 * np.pi * (r * 3.1 + 0.45 * n - a)) - 0.10 * bump(y - 0.35 * x - 0.15, 0.10) * (r > 0.3)) * ss(1.02, 0.85, r) - 0.35 * ss(0.30, 0.10, r)
K.HF['rkspiral'] = _spiral


# ---------------------------------------------------------------- field radio
KN = [(-2.7, 0.3, 1.25), (1.0, 0.3, 1.25), (-3.8, -2.5, 0.6), (-1.4, -2.5, 0.6), (1.0, -2.5, 0.6)]           # knobs on the panel: x, y, radius


def _radio_top(u, v):
    """control panel 9.8 x 7.2: two dial windows behind their knobs, a raised rim, screws"""
    x, y = (u - .5) * 9.8, (v - .5) * 7.2; h = 0.14 * bump(np.maximum(np.abs(x) - 4.45, np.abs(y) - 3.15), 0.22)
    for cx in (-2.7, 1.0): d = np.maximum(np.abs(x - cx) - 1.2, np.abs(y - 2.35) - 0.45); h = np.where(d < 0.22, 0.16, h); h = np.where(d < 0, -0.08, h)
    return h + 0.08 * (np.hypot(np.abs(x) - 4.0, np.abs(y) - 2.75) < 0.2)
def _a_top(u, v):
    x, y = (u - .5) * 9.8, (v - .5) * 7.2; t = 0 * x
    for i, (a, b, r) in enumerate(KN): q = np.hypot(x - a, y - b); g = (np.arctan2(y - b, x - a) / (2 * np.pi) * (16 if i < 2 else 8)) % 1.0; t = np.maximum(t, (ss(r * 1.18, r * 1.18 + 0.06, q) * ss(r * 1.18 + (0.34 if i < 2 else 0.30), r * 1.18 + (0.28 if i < 2 else 0.24), q) * ss(0.15, 0.10, np.abs(g - .5)) * (1 if i < 2 else (y - b > -0.15 * r))))
    w = 0 * x
    for cx in (-2.7, 1.0): w = np.maximum(w, np.maximum(np.abs(x - cx) - 1.2, np.abs(y - 2.35) - 0.45) < 0)
    return [(w, (0.03, 0.03, 0.03), 0 * x), (t * 0.85, WHT, 0 * x)]
def _radside(u, v):
    """back and front of the case (chart u up 5.5 u, v across 9.0 u): five cooling ribs that run out before the edges"""
    z, x = (u - .5) * 5.5, (v - .5) * 9.0; k = (np.abs(x) < 3.9); return 0.17 * bump((x / 1.55 + 0.5) % 1.0 - 0.5, 0.26, 0.6) * k * ss(2.25, 1.95, np.abs(z))
K.HF.update(radtop=_radio_top, radside=_radside, coil=lambda u, v: 0.13 * np.sin(np.pi * (v * 46.0 + u)) ** 2, knurl=lambda u, v: 0.05 * np.sin(2 * np.pi * u * 24) * (v < 0.72) * (v > 0.2), radbat=lambda u, v: 0.12 * bump(np.maximum(np.abs(v - .5) * 9.2 - 3.6, np.abs(u - .5) * 3.0 - 0.85), 0.25))
ART['radtop'] = _a_top
ART['radtopf'] = lambda u, v: [(0.8 * (np.maximum(np.abs((u - .5) * 10) - 4.4, np.abs((v - .5) * 8) - 3.3) < 0), (0.10, 0.105, 0.08), 0 * u)]          # far: knobs, windows and their shade as one dark panel
H.STENCILS.update(rd38=plain_img(['38'], 160, 64, (0.85, 0.84, 0.76), 1.0), rd75=plain_img(['75'], 160, 64, (0.85, 0.84, 0.76), 1.0), rdb=H.stencil_img(['BATTERY DRY', 'REPLACE EVERY 20 HR'], 384, 96, color=WHT))


def radio_prc25(lod=0):
    """man-pack FM radio standing on its battery box: control panel up, handset hung on the case by its coiled cord, whip on a goose-neck"""
    m = geo.Mesh()
    if lod < 2:
        b = named(bevel_box(-4.9, -3.6, 3.9, 4.9, 3.6, 10.2, 0.4, 'paint', skip=('-z',)), 'pr.body'); m.add(b); m.charts[-1].update(hf='radtop', art='radtop', dens=1.25, st=[('rd38', (0.1225, 0.770, 0.3265, 0.883)), ('rd75', (0.500, 0.770, 0.704, 0.883))])
        for i in (2, 3): m.charts[i].update(hf='radside')
        b = named(bevel_box(-5.0, -3.7, 0.0, 5.0, 3.7, 3.75, 0.35, 'paint'), 'pr.batt'); b.charts[3].update(hf='radbat', st_t=1, st=[('rdb', (0.74, 0.26, 0.26, 0.72))]); b.charts[2]['hf'] = 'radbat'; m.add(b)
        for s in (-1, 1): m.add(batten((s * 4.95, 0, 2.3), (s * 4.95, 0, 5.4), (s, 0, 0), 1.4, 0.26, 'steel', 'pr.latch', 0.08))
        for x, y, r in KN:
            h = 1.0 if r > 1 else 0.8; k = geo.lathe([(r * 1.12, 10.1), (r * 1.12, 10.32), (r, 10.4), (r * 0.94, 10.1 + h), (r * 0.70, 10.25 + h), (0, 10.25 + h)] if lod == 0 and r > 1 else [(r, 10.1), (r * 0.92, 10.2 + h), (0, 10.2 + h)], (13 if r > 1 else 8) if lod == 0 else (7 if r > 1 else 4), 'black'); m.add(named(k.transform(None, (x, y, 0)), 'pr.knob%d' % (r > 1), hf='knurl'))
        if lod == 0:                                                            # panel guards, handset, cord
            for s in (-1, 1): m.add(named(pole([(s * 4.4, -3.2, 10.0), (s * 4.4, -3.0, 11.6), (s * 4.4, 3.0, 11.6), (s * 4.4, 3.2, 10.0)], 0.2, 4, 'steel', caps=(False, False)), 'pr.guard'))
            for z in (9.2, 4.6): m.add(named(geo.lathe([(0.85, -0.6), (1.05, -0.1), (0.8, 0.5), (0, 0.6)], 8, 'black').transform(rot('x', 90), (-2.2, -3.95, z)), 'pr.cup'))
            g = pole([(-2.2, -3.95, 4.8), (-2.2, -4.15, 6.0), (-2.2, -4.15, 7.8), (-2.2, -3.95, 9.0)], 0.6, 6, 'black', caps=(False, False)); m.add(named(g, 'pr.grip'))
            q = np.array([(-2.1, -3.85, 3.9), (-1.6, -3.95, 2.6), (-0.4, -4.0, 1.7), (1.2, -4.0, 1.9), (2.5, -3.95, 3.4), (3.0, -3.9, 5.8), (3.1, -3.85, 8.4), (2.9, -3.3, 10.4), (2.6, -2.6, 10.05)]); m.add(named(pole(q, 0.33, 5, 'black', caps=(False, False)), 'pr.cord', hf='coil'))
        else:                                                                   # far: the same things as plain bars, so the case keeps the shadows it has
            for s in (-1, 1): m.add(named(pole([(s * 4.4, -3.2, 10.0), (s * 4.4, -2.9, 11.6), (s * 4.4, 2.9, 11.6), (s * 4.4, 3.2, 10.0)], 0.22, 3, 'steel', caps=(False, False)), 'pr.guard'))
            m.add(named(pole([(-2.2, -4.0, 4.0), (-2.2, -4.0, 9.7)], 0.85, 4, 'black'), 'pr.gripf')); m.add(named(pole([(-2.1, -3.85, 3.9), (0.4, -4.0, 1.8), (3.0, -3.9, 5.0), (3.0, -3.7, 10.1)], 0.33, 3, 'black', caps=(False, False)), 'pr.cord'))
    else: b = named(bevel_box(-5, -4, 0, 5, 4, 10.6, 0.1, 'paint', skip=('-z',)), 'pr.far', dens=0.8); b.charts[-1]['art'] = 'radtopf'; m.add(b); m.add(named(bevel_box(-3.9, -0.9, 10.5, 2.2, 1.5, 11.3, 0.2, 'black', skip=('-z',)), 'pr.fark'))
    p = [(3.4, 1.6, 10.0), (3.4, 1.6, 11.6), (3.3, 1.6, 15.5), (3.0, 1.5, 30.0), (3.0, 1.55, 46.0)]
    m.add(named(pole(p if lod == 0 else [p[0], p[-1]], None, 5 if lod == 0 else 3, 'black', rr=[0.6, 0.45, 0.25, 0.14, 0.07] if lod == 0 else [0.4, 0.1], caps=(False, False)), 'pr.whip', hf='gneck'))
    return K.fit0(m, lod, (-5, -4, 0), (5, 4, 46))
K.HF['gneck'] = lambda u, v: 0.06 * np.sin(2 * np.pi * v * 36.0 * 2.2) * (v < 0.15)


# ---------------------------------------------------------------- water trailer
def _tread(u, v):
    """tyre skin: v over the profile (sidewall, tread, sidewall): non-directional bars with deep grooves, bead and scuff rings, lettering blocks"""
    a = u * 34.0; t = np.abs(v - 0.5) * 2; bar = np.abs(((a + np.where(v > .5, 0.5, 0.0)) % 1.0) - 0.5); lug = ss(0.36, 0.28, bar) * (t < 0.47) * (t > 0.045); w = t > 0.52
    let = (np.abs(t - 0.745) < 0.035) * (((u * 3.0) % 1.0) < 0.30) * (np.sin(u * 2 * np.pi * 95) > -0.45)
    return 0.60 * lug + w * (0.10 * bump(t - 0.60, 0.018) + 0.10 * bump(t - 0.68, 0.012) + 0.12 * bump(t - 0.86, 0.02) + 0.07 * let) + 0.05 * (np.abs(bar) < 0.03) * (t > .47) * (t < .56)
def _disc(u, v):
    """pressed wheel disc: a dished ring for the nuts, six hand holes half a step on from them on a wider circle"""
    x, y = (u - .5) * 2, (v - .5) * 2; r = np.hypot(x, y); a = np.arctan2(y, x) / (np.pi / 3); hole = np.hypot((r - 0.77) * 1.4, ((a % 1.0) - 0.5) * 0.78); return 0.35 * bump(r - 0.50, 0.12) - 0.9 * ss(0.115, 0.095, hole) + 0.12 * bump(hole - 0.14, 0.04)
def _tank_h(u, v):
    """rolled seam and rivets beside each band (u: 126 u of length, v: from the keel up to the crown)"""
    x = (u - 0.5) * 124.0; h = 0 * x
    for c in (-38.0, 0.0, 38.0): h = np.maximum(h, 0.14 * (np.hypot(np.abs(x - c) - 1.15, ((v * 104.0) % 4.0) - 2.0) < 0.32))
    return h + 0.10 * bump(v * 104.0 - 52.0, 0.5) + 0.25 * fbm(x * 0.05, v * 5.0, 0 * x, 2, seed=151)
def _tank_e(u, v):
    """insulated end: pressed rings, eight stiffening ribs between them, a rivet circle"""
    x, y = (u - .5) * 2, (v - .5) * 2; r = np.hypot(x, y); a = np.arctan2(y, x) / (np.pi / 4); q = np.abs((a + 0.5) % 1.0 - 0.5) * r * 26.0
    return 0.55 * bump(r - 0.86, 0.035) + 0.55 * bump(r - 0.34, 0.035) + 0.55 * bump(q, 1.0) * ss(0.36, 0.40, r) * ss(0.84, 0.80, r) + 0.14 * (np.hypot((r - 0.945) * 32, (((a * 5.0) % 1.0) - 0.5) * 5.0 * r) < 0.42)
K.HF.update(tread=_tread, disc=_disc, tankh=_tank_h, tanke=_tank_e, plate=lambda u, v: 0.06 * bump(np.maximum(np.abs(u - .5) * 2 - 0.88, np.abs(v - .5) * 2 - 0.82), 0.08) + 0.03 * ((v * 7) % 1.0 < 0.4) * (np.abs(u - .5) < 0.36) * (np.abs(v - .5) < 0.33))
H.STENCILS.update(water2=H.stencil_img(['POTABLE WATER', '400 GAL'], 768, 200, color=WHT), bump1=plain_img(['B 21   HQ 7'], 448, 64, WHT))


def wheel(y, s, lod):
    """disc wheel with a bar-tread tyre; s: outboard side. The disc is dished in on the outside, wheel nuts round a greasy hub"""
    n = (22, 13, 8, 6)[lod]; m = geo.Mesh(); q = 1
    pr = [(9.4, -3.9), (11.6, -4.75), (14.2, -5.05), (16.4, -4.7), (17.5, -4.0), (18.0, -2.2), (18.0, 2.2), (17.5, 4.0), (16.4, 4.7), (14.2, 5.05), (11.6, 4.75), (9.4, 3.9)] if lod == 0 else [(9.4, -3.9), (15.6, -4.9), (18.0, -2.6), (18.0, 2.6), (15.6, 4.9), (9.4, 3.9)]
    m.add(named(geo.lathe(pr, n, 'rubber'), 'wt.tyre', hf='tread', dens=0.62))
    if lod < 2:
        m.add(named(geo.lathe([(9.9, 4.1), (9.4, 4.5), (8.9, 4.0), (8.7, 1.4)] if lod == 0 else [(9.9, 4.2), (8.7, 1.4)], n, 'dirty'), 'wt.rim', thin=0.7)); r = m.charts[-1]; r['w'] = r['w']
        i = m.FC == len(m.charts) - 1; f = m.F[i]; cn = np.cross(m.V[f[:, 1]] - m.V[f[:, 0]], m.V[f[:, 2]] - m.V[f[:, 0]]); bad = (cn * (np.array([0, 0, 8.0]) - m.V[f].mean(1))).sum(1).sum() < 0
        if bad: m.F[i] = f[:, ::-1]
        ii = np.unique(m.F[i]); m.N[ii] *= -1 if (m.N[ii] * (np.array([0, 0, 9.0]) - m.V[ii])).sum() < 0 else 1
    def ring(r, z): return [(r * np.cos(a), r * np.sin(a), z) for a in np.linspace(0, 2 * np.pi, n, endpoint=False)]
    z = 1.5 if lod < 2 else 3.8; R = 8.75 if lod < 2 else 9.6; m.add(named(geo.disk(np.array([0, 0, z]), ring(R, z), (0, 0, 1), 'dirty', frame()), 'wt.disc', hf='disc', thin=0.8)); m.add(named(geo.disk(np.array([0, 0, -3.6]), ring(9.6, -3.6), (0, 0, -1), 'dirty', frame()), 'wt.back', dens=0.4))
    if lod < 2: m.add(named(geo.lathe([(3.4, 1.5), (3.2, 2.6), (2.3, 3.0), (2.2, 5.2), (1.7, 5.7), (0, 5.8)] if lod == 0 else [(3.2, 1.5), (2.2, 5.6), (0, 5.8)], 10 if lod == 0 else 6, 'steel'), 'wt.cap'))
    if lod == 0:
        for k in range(6): a = k * np.pi / 3; m.add(named(geo.lathe([(0.78, 1.5), (0.72, 2.6), (0, 2.9)], 6, 'steel').transform(None, (4.7 * np.cos(a), 4.7 * np.sin(a), 0)), 'wt.nut'))
    return m.transform(rot('x', -90 * s) @ rot('z', 17), (-10, y, 18))


def _tsec(k, n):
    """half section of the oval tank, keel to crown on the -y side: (y, z)"""
    t = np.linspace(-np.pi / 2, np.pi / 2, n + 1); f = lambda c: np.sign(c) * np.abs(c) ** (2 / 2.35); return np.stack([-33.6 * k * f(np.cos(t)), 55.0 + 29.6 * k * f(np.sin(t))], 1)


def water_trailer(lod=0):
    """400-gallon two-wheel water trailer: banded insulated oval tank with ribbed ends on a channel frame, a tap box each side behind the
    fenders' stays, filler hatch with four dogs, breather, A-frame drawbar with lunette, landing jack and safety chains"""
    m = geo.Mesh(); A = lambda x, n, **k: m.add(named(x, n, **k)); n = (14, 8, 7, 5)[lod]
    if lod < 2:
        xs = [(-62.6, 0.955), (-61.4, 1.0)]
        for c in (-38.0, 0.0, 38.0): xs += [(c - 1.9, 1.0), (c - 1.7, 1.012), (c + 1.7, 1.012), (c + 1.9, 1.0)] if lod == 0 else []
        xs += [(61.4, 1.0), (62.6, 0.955)]
    else: xs = [(-62.4, 0.98), (62.4, 0.98)]
    P = np.zeros((len(xs), n + 1, 3)); N = np.zeros_like(P)
    for i, (x, k) in enumerate(xs): l = _tsec(k, n); d = np.gradient(l, axis=0); P[i, :, 0] = x; P[i, :, 1:] = l; q = np.stack([-d[:, 1], d[:, 0]], 1); N[i, :, 1:] = q / np.linalg.norm(q, axis=1, keepdims=True)
    N[:, 0] = [0, 0, -1]; N[:, -1] = [0, 0, 1]
    if lod < 2: N[0] = N[0] * 0.55 + [-0.84, 0, 0]; N[-1] = N[-1] * 0.55 + [0.84, 0, 0]
    t = geo.surface(P, 'dirty', frame(), N=N); q = t.V[t.F].mean(1) - [0, 0, 55]; q[:, 0] = 0
    if (t.face_normals() * q).sum() < 0: t.F = t.F[:, ::-1]
    named(t, 'wt.tank', hf='tankh', dens=0.62, st=[('water2', (0.17, 0.50, 0.47, 0.60))]); m.add(t); m.add(half_turn(t))
    k0 = xs[0][1]; full = np.vstack([_tsec(k0, n), (_tsec(k0, n) * [-1, 1])[1:-1][::-1]]); c0 = np.array([0, 55.0]); nf = len(full); f = geo.Mesh()
    rg = [(62.6, 1.0), (62.6, 0.955), (61.8, 0.94), (63.2, 0.45)] if lod == 0 else ([(62.6, 1.0), (63.2, 0.5)] if lod == 1 else [(62.4, 1.0)]); Q = np.zeros((len(rg), nf + 1, 3))
    for i, (x, k) in enumerate(rg): l = c0 + (full - c0) * k; Q[i, :-1] = np.column_stack([np.full(nf, x), l]); Q[i, -1] = Q[i, 0]
    F = [[a * (nf + 1) + b, (a + 1) * (nf + 1) + b, (a + 1) * (nf + 1) + b + 1, a * (nf + 1) + b + 1] for a in range(len(rg) - 1) for b in range(nf)]; F = [g for a, b, c, d in F for g in ((a, b, c), (a, c, d))]; o = len(rg) * (nf + 1); F += [((len(rg) - 1) * (nf + 1) + b, o, (len(rg) - 1) * (nf + 1) + b + 1) for b in range(nf)]
    f.V = np.vstack([Q.reshape(-1, 3), [[rg[-1][0] + (0.1 if lod == 0 else 0), 0, 55]]]); f.F = np.array(F); f.N = np.zeros_like(f.V); f.T = np.stack([f.V[:, 1] / 68 + .5, (f.V[:, 2] - 55) / 68 + .5], 1); f.charts = [dict(w=68.0, h=68.0, mat='dirty')]; f.FC = np.zeros(len(F), np.int64); f.FP = np.zeros(len(F), np.int64); f.parts = [frame()]
    if f.face_normals()[:, 0].sum() < 0: f.F = f.F[:, ::-1]
    f.recompute_normals(angle=50); named(f, 'wt.end', hf='tanke', dens=0.62); m.add(f); m.add(half_turn(f))
    for s in (-1, 1):                                                       # frame rails (pressed channels, open side in), A-frame drawbar
        R = strip([(-2.0, -3.0), (-2.0, 2.6), (-1.6, 3.0), (2.0, 3.0), (2.0, 2.4), (-1.0, 2.4), (-1.0, -2.4), (2.0, -2.4), (2.0, -3.0), (-2.0, -3.0)] if lod == 0 else [(-2.0, -3.0), (-2.0, 3.0), (2.0, 3.0), (2.0, -3.0)], -67, 67, 'dirty', 'wt.rail', caps=(False, False), dens=0.42, thin=0.7); R = half_turn(R) if s > 0 else R; A(R.transform(None, (0, s * 15.5, 22)), 'wt.rail')
        d = np.array([118.0, s * 2.6, 19.0]) - np.array([60.0, s * 14.5, 21.35]); b = strip([(-1.9, -2.5), (-1.9, 2.1), (-1.5, 2.5), (1.5, 2.5), (1.9, 2.1), (1.9, -2.5), (-1.9, -2.5)] if lod == 0 else [(-1.9, -2.5), (-1.9, 2.5), (1.9, 2.5), (1.9, -2.5)], 0, np.linalg.norm(d), 'dirty', 'wt.bar', caps=(False, False), dens=0.6, thin=0.5); A(b.transform(geo.look_frame(d), (60, s * 14.5, 21.35)), 'wt.bar')
        if lod < 2:
            for k, z in enumerate((27.9, 27.2, 26.5, 25.8) if lod == 0 else (26.8,)):        # leaf spring under the hangers
                L = 17.0 - 3.6 * k if lod == 0 else 15.0; p = np.array([(-10 + L * a, s * 29, z - 3.4 + 2.8 * (L * a / 17.0) ** 2) for a in ((-1, -.5, 0, .5, 1) if k < 2 and lod == 0 else (-1, 0, 1))]); A(ribbon(p, (0, 1, 0), 3.0 - 0.30 * k, 0.62, 'steel', 'x'), 'wt.leaf')
            for x in (-27.5, 7.5): A(bevel_box(x - 1.6, s * 17.4, 23.2, x + 1.6, s * 31, 27.0, 0.3, 'dirty', skip=('-y' if s > 0 else '+y',)) if lod == 0 else batten((x, s * 17.4, 27.0), (x, s * 31, 27.0), (0, 0, -1), 3.2, 3.8, 'dirty', 'x', 0), 'wt.hang')
            if lod == 0:
                for x in (-12, -8): A(pole([(x, s * 29, 15.0), (x, s * 29, 26.4)], 0.4, 4, 'steel'), 'wt.ubolt')
                A(batten((-13, s * 29, 22.6), (-7, s * 29, 22.6), (0, 0, -1), 3.4, 2.2, 'steel', 'x', 0.3), 'wt.pad')
    for x in (-30, -62, 12, 50) if lod == 0 else (50, -62): A(bevel_box(x - 2, -13.6, 19.6, x + 2, 13.6, 24.6, 0.3, 'dirty', skip=('-y', '+y')), 'wt.cross')
    if lod < 2:
        for x in (-40.0, 40.0):                                                 # cradle: a plate cut to the tank's curve
            y = np.linspace(-24, 24, 9 if lod == 0 else 5); l = _tsec(1.0, 40); zt = np.interp(np.abs(y), -l[:21, 0], l[:21, 1]) + 0.4; m.add(slab(np.vstack([np.stack([y, zt], 1), [[17.6, 25.0], [-17.6, 25.0]]]), 2.8, 'dirty', 'wt.crad', thin=0.7).transform(rot('z', 90), (x, 0, 0)))
    A(pole([(-10, -41, 18), (-10, 41, 18)], 2.6, (8, 5, 4, 3)[lod], 'steel', caps=(False, False)), 'wt.axle', dens=0.35)
    for s in (-1, 1):
        m.add(wheel(s * 45, s, lod)); k = (12, 7, 4, 3)[lod]; a = np.radians(np.linspace(-6, 186, k + 1)); r = 22.5; X = -10 + r * np.cos(a) * 1.12; Z = 18 + r * np.sin(a)       # fender: rolled outer lip
        sec = [(38.0, 0), (49.4, 0), (50.6, -0.7), (50.9, -2.4)] if lod == 0 else [(38.0, 0), (50.7, -0.6)]; e = np.array([[(x, s * y, z + dz * np.clip(np.sin(b), 0.25, 1)) for y, dz in sec] for x, z, b in zip(X, Z, a)]); f = geo.surface(e, 'dirty', frame()); f.F = f.F if (f.face_normals()[:, 2]).sum() > 0 else f.F[:, ::-1]; f.recompute_normals(angle=55); A(f, 'wt.fend', dens=0.55, thin=0.85)
        g = f.copy(); g.F = g.F[:, ::-1]; g.V = g.V - f.N * 0.3; g.N = -g.N; A(g, 'wt.fendi', dens=0.3, thin=1.0)
        if lod < 2:
            for x in (-34.5, 14.5): A(pole([(x, s * 16, 24), (x, s * 39, 21.5)], 1.0, 5 if lod == 0 else 3, 'dirty', caps=(False, False)), 'wt.stay')
            # tap box: a steel cabinet hung under the tank, its front flap folded up, three push taps inside
            x0, x1, y0, y1, z0, z1 = 24.0, 54.0, s * 26.5, s * 35.0, 25.5, 37.5; o = np.array([0, s * 1.0, 0])
            for a_, b_ in (((x0, y0, z0), (x0, y1, z1)), ((x1, y0, z0), (x1, y1, z1))): sg = -1 if a_[0] == x0 else 1; A(bevel_box(a_[0] - (0.6 if sg < 0 else 0), y0, z0, a_[0] + (0.6 if sg > 0 else 0), y1, z1, 0.12, 'dirty', skip=('-z',) if lod else ()), 'wt.boxs', thin=0.6)
            A(bevel_box(x0, y0, z1 - 0.6, x1, y1, z1, 0.12, 'dirty', skip=('-x', '+x')), 'wt.boxt', thin=0.6); A(bevel_box(x0, y0 + s * 0.05, z0, x1, y0 + s * 0.65, z1 - 0.3, 0.1, 'dirty', skip=('-x', '+x')), 'wt.boxb', thin=0.6)
            fl = bevel_box(x0 - 0.4, 0, 0, x1 + 0.4, 0.5, 9.5, 0.12, 'dirty'); fl.transform(rot('x', -s * 118), (0, y1, z1)); A(fl, 'wt.flap', thin=0.9)
            A(pole([(x0 + 1, s * 30.0, 34.2), (x1 - 1, s * 30.0, 34.2)], 1.0, 6 if lod == 0 else 3, 'steel', caps=(False, False)), 'wt.pipe')
            for x in (30, 39, 48): A(pole([(x, s * 30.4, 34.2), (x, s * 33.2, 33.8), (x, s * 34.0, 32.4), (x, s * 34.0, 30.2)] if lod == 0 else [(x, s * 30, 34), (x, s * 34, 30.2)], 0.75, 6 if lod == 0 else 3, 'brass', caps=(False, True)), 'wt.tap')
            if lod == 0:
                for x in (30, 39, 48): A(pole([(x, s * 33.0, 34.2), (x, s * 33.1, 35.5)], 0.35, 4, 'brass', caps=(False, False)), 'wt.stem'); A(batten((x - 1.3, s * 33.1, 35.4), (x + 1.3, s * 33.1, 35.4), (0, 0, 1), 0.8, 0.5, 'brass', 'x', 0.15), 'wt.key')
                A(pole([(-52, s * 22.5, 80.5), (-52, s * 25, 84.6), (52, s * 25, 84.6), (52, s * 22.5, 80.5)], 0.7, 6, 'steel', caps=(False, False)), 'wt.hand'); A(pole([(0, s * 22.5, 80.5), (0, s * 25, 84.6)], 0.6, 5, 'steel', caps=(False, False)), 'wt.hand2')
                A(bevel_box(-67.6, s * 21 - 4.2, 20.0, -66.4, s * 21 + 4.2, 26.0, 0.25, 'dirty'), 'wt.lamp'); A(geo.lathe([(2.1, 0), (2.1, 0.8), (1.5, 1.4), (0, 1.55)], 10, 'tail').transform(rot('y', -90), (-67.6, s * 19.2, 23.2)), 'wt.tail'); A(geo.lathe([(1.2, 0), (1.2, 0.3), (0, 0.5)], 8, 'tail').transform(rot('y', -90), (-67.6, s * 23.2, 23.2)), 'wt.refl')
                A(pole([(-64, s * 13, 2.5), (-64, s * 13, 22)], 1.1, 6, 'steel'), 'wt.prop') if s > 0 else None
    A(bevel_box(-67.4, -26.5, 18.7, -64.8, 26.5, 25.5, 0.4, 'dirty', skip=() if lod == 0 else ('+x',)), 'wt.bumper', dens=0.7, thin=0.4); m.charts[-6 if lod == 0 else -5].update(st=[('bump1', (0.71, 0.24, 0.29, 0.78))], dens=1.8 if lod == 0 else 0.7, **({'art': 'lamps'} if lod else {}))
    A(geo.lathe([(10.6, 82.5), (10.6, 86.3), (11.5, 86.5), (11.5, 87.6), (10.2, 88.3), (6.0, 89.0), (0, 89.2)] if lod == 0 else [(11.0, 83 if lod == 1 else 79.0), (11.0, 87.6), (0, 89.2)], (16, 8, 6, 5)[lod], 'dirty'), 'wt.hatch', thin=0.4, dens=0.7)     # filler hatch
    if lod in (1, 2):                                                          # the rails and the breather carry the skyline: kept as bars
        for s in (-1, 1): A(pole([(-52, s * 22.5, 80.0), (-52, s * 25, 84.6), (52, s * 25, 84.6), (52, s * 22.5, 80.0)], 0.85, 3, 'steel', caps=(False, False)), 'wt.hand')
        A(pole([(-24, 0, 83), (-24, 0, 90.2)], 2.1, 5 if lod == 1 else 3, 'steel', caps=(False, True)), 'wt.ventf')
        if lod == 1: A(pole([(-4.2, 0, 88.6), (-3.8, 0, 91.6), (3.8, 0, 91.6), (4.2, 0, 88.6)], 0.5, 3, 'steel', caps=(False, False)), 'wt.lift')
    if lod == 0:
        for k in range(4): a = np.pi / 4 + k * np.pi / 2; c = (12.0 * np.cos(a), 12.0 * np.sin(a)); A(pole([(*c, 82.8), (*c, 89.8)], 0.5, 5, 'steel'), 'wt.dog'); A(batten((-1.8, 0, 88.6), (1.8, 0, 88.6), (0, 0, 1), 0.8, 1.2, 'steel', 'x', 0.18).transform(rot('z', np.degrees(a) + 90), (*c, 0)), 'wt.wing')
        A(pole([(-4.2, 0, 88.9), (-3.8, 0, 91.4), (3.8, 0, 91.4), (4.2, 0, 88.9)], 0.45, 5, 'steel', caps=(False, False)), 'wt.lift'); A(bevel_box(-3.2, 10.6, 85.6, 3.2, 14.2, 88.2, 0.3, 'dirty'), 'wt.hinge')
        A(geo.lathe([(1.4, 83.6), (1.4, 87.6), (2.4, 87.9), (2.4, 89.4), (1.6, 90.2), (0, 90.3)], 9, 'steel').transform(None, (-24, 0, 0)), 'wt.vent')
        q = geo.surface(np.array([[(x, -17.62, z) for z in (19.9, 24.1)] for x in (-52, -44)], float), 'brass', frame()); A(q, 'wt.plate', hf='plate', dens=1.6)
    a = np.linspace(0, 2 * np.pi, (12, 7, 5, 4)[lod]); m.add(loop(np.stack([124.6 + 4.0 * np.cos(a), 4.0 * np.sin(a), 16.0 + 0 * a], 1), 1.4, (6, 4, 3, 3)[lod], 'steel', 'wt.ring'))      # lunette, jack, chain
    A(bevel_box(113.5, -4.4, 13.0, 121.6, 4.4, 22.4, 0.6, 'steel') if lod == 0 else batten((117.5, -4.4, 13), (117.5, 4.4, 13), (0, 0, 1), 8, 9.4, 'steel', 'x', 0), 'wt.nose')
    if lod < 3: A(pole([(106, 0, 1.0), (106, 0, 14.0), (106, 0, 14.2), (106, 0, 28)] if lod == 0 else [(106, 0, 0), (106, 0, 28)], None, (9, 5, 3)[lod], 'steel', rr=[1.35, 1.35, 1.9, 1.9] if lod == 0 else [1.8, 1.8]), 'wt.jack'); A(geo.lathe([(4.0, 0), (4.0, 0.9), (1.9, 1.7)], (10, 5, 4)[lod], 'steel').transform(None, (106, 0, 0)), 'wt.foot')
    if lod == 0:
        A(bevel_box(103.6, -5.2, 17.4, 108.4, 5.2, 21.2, 0.3, 'dirty'), 'wt.jackb'); A(pole([(106, 0, 27.8), (106, 0, 29.2), (106, 5.5, 29.4), (106, 5.8, 31.8)], 0.5, 5, 'steel'), 'wt.crank')
        for s in (-1, 1): t = np.linspace(0, 1, 8); A(pole(np.stack([96 + 22 * t, s * (6.9 - 2.4 * t), 17.6 - 9.0 * np.sin(np.pi * t)], 1), 0.5, 4, 'steel', caps=(False, False)), 'wt.chain', hf='chain')
    return K.fit0(m, lod, (-70, -51, 0), (130, 51, 92))
K.HF['chain'] = lambda u, v: 0.22 * np.abs(np.sin(np.pi * v * 17.0)) * (0.6 + 0.4 * np.cos(4 * np.pi * u))


def _a_lamps(u, v):
    y, z = np.abs((u - .5) * 53.0), v * 6.8 + 18.7; return [(1.0 * (np.maximum(np.abs(y - 21) - 4.2, np.abs(z - 23.0) - 3.0) < 0), (0.16, 0.165, 0.11), 0 * u), (1.0 * (np.hypot(y - 19.2, z - 23.2) < 2.2), (0.205, 0.078, 0.056), 0 * u), (1.0 * (np.hypot(y - 23.2, z - 23.2) < 1.3), (0.190, 0.078, 0.058), 0 * u)]
ART['lamps'] = _a_lamps
def taillamp(ctx):
    """red glass behind road dust: darker toward the rim, where mud has dried (chart v: rim 0, middle 1)"""
    n = H.n3(ctx, 0.9, 4, 141); d = np.clip(0.10 + 0.30 * ss(0.35, 0.75, n) + 0.75 * ss(0.70, 0.35, ctx.T[:, 1] + 0.35 * (n - 0.5)) + 0.25 * ss(0.2, -0.8, ctx.N[:, 2]), 0, 0.85); return dict(color=H.mix(H.mix(c3(0.170, 0.032, 0.025), c3(0.235, 0.050, 0.038), n), H.DUST * 0.62, d) * (0.6 + 0.4 * ctx.ao)[:, None], rough=0.32 + 0.6 * d, metal=np.zeros(ctx.n), height=0.02 * d)
SH['tail'] = taillamp
add('rucksack', rucksack, 3); add('radio_prc25', radio_prc25, 3); add('water_trailer', water_trailer, 4)

# ---------------------------------------------------------------- 55-gallon drums
DP = [(11.92, 0.0), (11.55, 1.25), (11.5, 10.1), (12.2, 10.85), (12.2, 11.45), (11.5, 12.2), (11.5, 21.8), (12.2, 22.55), (12.2, 23.15), (11.5, 23.9), (11.55, 32.75), (11.95, 33.45), (11.6, 34.1), (11.15, 33.2)]      # chime, two rolling hoops, chime, the inside of the rim
def _drum(u, v):
    """body skin: welded seam, the shallow beads between the hoops, dents of rough handling (u round it, 72 u; v up it)"""
    a, z = u * 72.0, v * 38.5; h = 0.10 * bump(a - 9.0, 0.35)
    for c in (4.6, 7.4, 16.2, 18.8, 28.2, 30.8): h = h + 0.10 * bump(z - c, 0.7)
    for x, y, r, d in ((22.0, 17.6, 5.5, 0.55), (49.0, 6.5, 4.2, 0.42), (60.5, 28.8, 4.6, 0.5), (38.0, 30.0, 3.2, 0.35)): q = np.hypot((a - x) / 1.25, z - y) / r; h = h - d * np.clip(1 - (q + 0.25 * fbm(a * 0.15, z * 0.15, 0 * a + x, 2, seed=185)) ** 2, 0, 1) ** 2.2
    return h
def _drum_top(u, v):
    """head: a stepped ring, three stiffening arcs, the embossed maker's mark"""
    x, y = (u - .5) * 23.0, (v - .5) * 23.0; r = np.hypot(x, y); return 0.16 * ss(9.6, 9.2, r) + 0.10 * bump(r - 4.6, 0.45) * (np.abs(np.sin(np.arctan2(y, x) * 1.5)) > 0.35)
K.HF.update(drum=_drum, drumtop=_drum_top)
H.STENCILS.update(dr=H.stencil_img(['DIESEL FUEL', '55 GAL   FLAMMABLE'], 512, 128, color=INK), dr2=plain_img(['7 - 68'], 224, 64, WHT))


def drum_at(ctx):
    """where a drum's texel lies: height, distance in u to the nearest chime or hoop, 1 on the round side, radius and angle on the heads"""
    z = ctx.L[:, 2]; r = np.hypot(ctx.L[:, 0], ctx.L[:, 1]); a = np.arctan2(ctx.L[:, 1], ctx.L[:, 0]); side = r > 11.3; hoop = np.min([np.abs(z - c) for c in (0.4, 11.15, 22.85, 33.7)], 0); return z, np.where(side, hoop, np.maximum(11.2 - r, 0)), side * 1.0, r, a


def rustdrum(ctx, burnt=False):
    """a drum left in the rain: it rusts from the chimes, the hoops and the seam, runs come down from there, and the paint between them lets go
    in small patches. Rust is grey-brown and dull, only its young edge is orange; scale pits. burnt: the paint is gone and the shell is heat-grey"""
    z, d, side, r, ang = drum_at(ctx); P = ctx.L; nz = lambda f, o, s, sz=None: fbm(P[:, 0] * f, P[:, 1] * f, z * (f if sz is None else sz), o, seed=s) * 0.5 + 0.5; n1, n2, n3_, run, pit = nz(0.13, 5, 181), nz(0.50, 4, 182), nz(1.7, 3, 183), nz(0.85, 4, 184, 0.045), nz(3.4, 2, 186); h = K.hf_of(ctx)
    under = np.min([np.where(z < c, (c - z) / l, 9.0) for c, l in ((10.6, 9.0), (22.3, 9.5), (33.0, 9.0))], 0); seam = np.exp(-np.abs(((ang / (2 * np.pi) * 72.0) % 72.0) - 9.0) / 1.6) * side
    R = 0.30 + 0.52 * np.exp(-d / 1.5) + 0.30 * np.exp(-d / 4.5) + 0.35 * seam + side * 0.50 * np.exp(-under * 1.3) * ss(0.46, 0.72, run) + 0.18 * (1 - side) + 0.25 * ss(6, 0, z) * side + 1.10 * (n1 - 0.5) + 0.55 * (n2 - 0.5) + 0.22 * (n3_ - 0.5) + (0.75 if burnt else 0) + 0.3 * np.clip(-h, 0, 0.5)
    lost = ss(0.50, 0.60, R); halo = ss(0.36, 0.52, R); col = H.mix(c3(0.166, 0.126, 0.104), c3(0.246, 0.180, 0.138), ss(0.30, 0.72, 0.6 * n2 + 0.4 * n3_)); col = H.mix(col, c3(0.300, 0.212, 0.148), ss(0.62, 0.80, n3_) * 0.45 + 0.35 * ss(0.66, 0.52, R)); col = H.mix(col, c3(0.115, 0.088, 0.075), ss(0.85, 1.15, R) * 0.7)
    if burnt: col = H.mix(col, c3(0.300, 0.285, 0.265), 0.65 * ss(0.40, 0.70, n1 + 0.3 * (n3_ - 0.5))); col = H.mix(col, c3(0.045, 0.042, 0.040), 0.85 * ss(11.5, 17.5, z + 7 * (n2 - 0.5)))
    pc = H.mix(c3(0.218, 0.226, 0.160), c3(0.280, 0.280, 0.206), n2) * (0.90 + 0.18 * n3_)[:, None]; pc = H.mix(pc, c3(0.265, 0.190, 0.125), 0.75 * halo * (1 - lost) + 0.45 * side * ss(0.50, 0.75, run)); col = H.mix(pc, col, lost) * (1 - 0.22 * ss(0.62, 0.80, pit) * lost)[:, None]
    col, k = stencil(ctx, col, 0.7); ro = 0.72 + 0.20 * lost; col, ro, q = H.weather_low(ctx, col, ro, 6.0, 0.7, 0.5); return dict(color=np.clip(col * (0.62 + 0.38 * ctx.ao)[:, None], 0, 1), rough=ro, metal=0.10 * (1 - lost), height=h + 0.07 * (1 - lost) + 0.045 * n3_ * lost - 0.05 * ss(0.58, 0.78, pit) * lost)


def oildrum(ctx):
    """a drum in use: hoops and chimes rubbed bare from rolling, dust on the head, diesel spilt round the big bung and down the side below it"""
    z, d, side, r, ang = drum_at(ctx); n = H.n3(ctx, 0.35, 4, 187); st = H.n3(ctx, 0.9, 3, 188, sz=0.03); o = enamel(ctx, chip=0.55, mud=7.5, rusty=0.42, wear=side * 0.80 * np.exp(-(d / 0.42) ** 2) * ss(0.42, 0.62, n) + 0.25 * np.exp(-d / 1.2) * ss(0.5, 0.75, n)); col = o['color']
    x, y = ctx.L[:, 0], ctx.L[:, 1]; b = np.hypot(x - 7.6, y - 1.0); f = np.where(side > 0, np.exp(-((ang - 0.13) / 0.15) ** 2) * ss(0.40, 0.62, st) * ss(4.0, 26.0, z), ss(5.6, 2.2, b + 4.0 * (n - 0.5)) * ss(-9, 4, x)); col = H.mix(col, col * c3(0.42, 0.38, 0.32), 0.85 * f); o['rough'] = o['rough'] * (1 - 0.45 * f)
    o['color'] = H.mix(col, H.DUST * 0.9, (1 - side) * (0.42 * ss(0.40, 0.75, n) + 0.30 * np.exp(-(11.0 - np.minimum(r, 11.0)) / 1.2)) * (1 - f)); return o
SH['rustd'] = rustdrum; SH['scale'] = H.flat((0.205, 0.148, 0.112), 0.92, var=0.3); SH['burnt'] = lambda ctx: rustdrum(ctx, True); SH['oil'] = oildrum


def drum(lod=0, kind='od', n=None, bottom=False, bungs=2, mirror=False):
    """tight-head steel drum: rolled chimes, two hoops, a 2-inch and a 3/4-inch bung in the recessed head; `bottom` for one that lies;
    mirror: the other way round, so that neighbours do not show the same patches"""
    m = geo.Mesh(); mat = {'od': 'oil', 'rust': 'rustd'}[kind]; n = n or (24, 14, 10)[lod]
    pr = [DP[i] for i in range(14) if n > 20 or i not in (4, 8)] if lod == 0 else ([DP[i] for i in (0, 2, 3, 5, 6, 7, 9, 11, 13)] if lod == 1 else [(11.55, 0.0), (11.55, 34.1)]); s = geo.lathe(pr, n, mat); z0 = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(DP, axis=0), axis=1))]); z0 /= z0[-1]; Z_ = lambda z: float(np.interp(z, [q[1] for q in DP[:13]], z0[:13]))
    s.T[:, 1] = np.tile([z0[DP.index(q)] for q in pr] if lod < 2 else [0.0, z0[11]], n + 1)
    named(s, 'dr.%s' % kind, hf='drum', dens=1.35 if kind == 'od' else 1.2, st=[('dr', (0.52, 0.37, 0.88, 0.52)), ('dr2', (0.005, Z_(24.6), 0.115, Z_(27.3)))] if kind == 'od' else []); m.add(s)
    zt = 33.2 if lod < 2 else 34.1; R = 11.15 if lod < 2 else 11.55; ring = lambda z: [(R * np.cos(a), R * np.sin(a), z) for a in np.linspace(0, 2 * np.pi, n, endpoint=False)]
    d = geo.disk((0, 0, zt), ring(zt), (0, 0, 1), mat, frame()); d.T = d.V[:, :2] / 23.9 + 0.5; m.add(named(d, 'dr.%s.top' % kind, hf='drumtop'))
    if lod == 0:
        for x, y, r in ((7.6, 1.0, 1.45), (-7.9, -1.4, 0.8))[:bungs]: m.add(named(geo.lathe([(r, 33.1), (r * 0.92, 33.9), (0, 33.95)], 8 if r > 1 else 6, 'steel' if kind == 'od' else 'scale').transform(None, (x, y, 0)), 'dr.bung' if kind == 'od' else 'dr.bungr'))
    if bottom: b = geo.disk((0, 0, 0.7), [(x, y, 0.7) for x, y, _ in np.array(ring(0)) * 1.03], (0, 0, -1), mat, frame()); m.add(named(b, 'dr.%s.top' % kind, hf='drumtop'))
    if mirror: m.transform(np.diag([1.0, -1.0, 1.0]))
    return m


def drum_od(lod=0): return K.fit0(drum(lod), lod, (-12.2, -12.2, 0), (12.2, 12.2, 34.1))
def drum_rust(lod=0): return K.fit0(drum(lod, 'rust').transform(rot('z', 90)), lod, (-12.2, -12.2, 0), (12.2, 12.2, 34.1))


def drum_stack(lod=0):
    """five standing, one rolled over against them"""
    m = geo.Mesh(); l = min(lod, 2); n = (20, 12, 10, 8)[lod]
    for k, (x, y, a, q) in enumerate(((0, 0, 200, 'od'), (25, 2, 285, 'rust'), (12, 22, 60, 'od'), (-13, 21, 130, 'od'), (2, 44, 20, 'rust'))): m.add(drum(l, q, n, bungs=1 + (k in (0, 1, 3)), mirror=k == 4).transform(rot('z', a), (x, y, 0)))
    d = drum(l, 'rust', n, bottom=True, bungs=1).transform(rot('y', 90) @ rot('z', 215), (0, 0, 11.95)); m.add(d.transform(rot('z', 15), (40.6, 36, -0.35)))
    return K.fit0(m, lod, (-25.0, -12.2, -0.6), (75.7, 56.2, 34.1))


# ---------------------------------------------------------------- folding cot
def _cot(u, v):
    """cloth across (v) and along (u) the cot: pull folds from the rails' leg heads, the stitched hems"""
    x, y = (u - .5) * 76.0, (v - .5) * 28.0; e = 14.0 - np.abs(y); w = 0 * x
    for c in (-33.0, 0.0, 33.0): w = w + np.exp(-((x - c) / 5.0) ** 2) * np.sin((x - c) * 2.2 + 0.5 * np.sin(y)) * np.exp(-e / 5.0)
    return 0.14 * w + 0.08 * folds(y * 0.8, x, 4.4, 0.05, 0.14) + 0.4 * fbm(x * 0.09, y * 0.12, 0 * x, 2, seed=191) + 0.10 * bump(e - 3.0, 0.2, 0.3)
def _g_cot(u, v):
    e = 14.0 - np.abs((v - .5) * 28.0); return [(0.5 * ss(0.10, 0.04, np.abs(np.abs(e - 3.0) - 0.22)) * (np.sin(u * 76.0 * 11) > 0), STITCH, 0 * u)]
K.HF.update(cot=_cot, pil=lambda u, v: 0.40 * folds(u * 30.0, v * 9.0, 9.9, 0.3, 0.30), cotslv=lambda u, v: 0.12 * np.sin(v * 76.0 * 1.1 + 3 * u) * (np.abs(((v * 76.0 + 5 + 16.5) % 33.0) - 16.5) < 5)); GEAR['cot'] = _g_cot
SH['ash'] = lambda ctx: pine(ctx, c3(0.440, 0.345, 0.225), c3(0.385, 0.335, 0.265), 0.35, 3.5, 0.15, 1.6)
SH['liner'] = lambda ctx: cloth(ctx, base=c3(0.20, 0.215, 0.135), light=c3(0.33, 0.335, 0.215), mud=0.5)


def cot(lod=0):
    """folding canvas cot: hardwood rails in the cloth's side sleeves, three pairs of crossed legs pinned where they cross, end sticks that
    stretch the cloth; a folded blanket roll as pillow"""
    m = geo.Mesh(); A = lambda x, n, **k: m.add(named(x, n, **k)); nx, ny = ((12, 6), (4, 2), (2, 2))[lod]
    x = np.linspace(-37.4, 37.4, nx + 1); y = np.linspace(-1, 1, ny + 1); X, Y = np.meshgrid(x, y, indexing='ij'); q = np.minimum(np.abs(((X + 33 + 16.5) % 33.0) - 16.5) / 16.5, 1); Z = 17.55 - (1.3 + 0.8 * q) * (1 - np.abs(Y) ** 2.4)
    if lod == 0: Z += 0.35 * (K.HF['cot']((X + 38) / 76, (Y + 1) / 2) - 0.2) * (np.abs(Y) < 0.99)
    P = np.stack([X, Y * 13.0, Z], -1); A(geo.surface(P, 'canvas', frame()).recompute_normals(angle=179), 'ct.cloth', hf='cot', gear='cot', dens=0.8)
    b = P[::2] if lod == 0 else P; b = b - np.array([0, 0, 0.30]) * (np.abs(b[..., :1]) < 37) - [0, 0, 0.12 if lod == 0 else 0.25]; A(geo.surface(b[:, ::2] - [0, 0, 0.25] if lod == 0 else b, 'canvas', frame(), flip=True).recompute_normals(angle=179), 'ct.under', dens=0.4)          # the cloth's underside: the same sag, so it stays below
    for s in (-1, 1):
        A(pole([(-37.0, s * 13.1, 16.9), (37.0, s * 13.1, 16.9)], 1.0, (7, 5, 3)[lod], 'canvas', caps=(False, False)), 'ct.sleeve', hf='cotslv')
        if lod == 0: A(pole([(-38, s * 13.1, 16.9), (-36.5, s * 13.1, 16.9)], 0.72, 6, 'ash', caps=(True, False)), 'ct.rail'); A(pole([(38, s * 13.1, 16.9), (36.5, s * 13.1, 16.9)], 0.72, 6, 'ash', caps=(True, False)), 'ct.rail')
        if lod < 2: A(batten((s * 37.0, -13.4, 16.6), (s * 37.0, 13.4, 16.6), (0, 0, 1), 1.0, 1.7, 'ash', 'x', 0.2 if lod == 0 else 0, seed=3, back=True), 'ct.end')
    for i, x in enumerate((-33.0, 0.0, 33.0)):
        for s in (-1, 1): c = x + s * 0.62; A(batten((c - s * 0.45, s * 13.6, -0.6), (c - s * 0.45, -s * 13.2, 16.9), (s, 0, 0), 1.7, 0.9, 'ash', 'x', 0.18 if lod == 0 else 0, seed=5 + (i * 2 + s) % 3, back=True, caps=(lod == 0, False)) if lod < 2 else pole([(c, s * 13.6, -0.6), (c, -s * 13.2, 16.9)], 0.8, 3, 'ash', caps=(False, False), seed=5, tone=0.85), 'ct.leg')
        if lod == 0: A(pole([(x - 1.5, 0.1, 8.2), (x + 1.5, 0.1, 8.2)], 0.38, 5, 'steel'), 'ct.pin')
    if lod < 2:                                                              # spreader rods: through the legs, a little above the feet
        for s in (-1, 1): A(pole([(-34.6, s * 9.62, 2.0), (34.6, s * 9.62, 2.0)], 0.34, 5 if lod == 0 else 3, 'steel', caps=(lod == 0, lod == 0)), 'ct.rod')
    n = (12, 7, 5)[lod]; r = loft([(0, 2.1, 3.0, 0, 0), (0.7, 2.6, 5.6, 0, 0), (9.6, 2.7, 6.0, 0, 0), (18.6, 2.6, 5.6, 0, 0), (19.4, 2.0, 3.0, 0, 0)] if lod < 2 else [(0, 2.4, 5, 0, 0), (19.4, 2.4, 5, 0, 0)], n, 'liner', 'ct.pil', 'pil', e=0.7, lod=lod, k=0.8 if lod < 2 else 0)
    gr = r.V.reshape(n + 1, -1, 3)
    for z, sg in ((0.0, -1), (19.4, 1)): e = gr[:-1, 0 if sg < 0 else -1]; r.add(named(geo.disk(e.mean(0), e, (0, 0, sg), 'liner', frame()), 'ct.pile'))
    m.add(r.transform(rot('x', 90), (0, 9.7, 0)).transform(rot('y', 90), (-27.0, 0, 18.7)))
    return K.fit0(m, lod, (-38, -14, -0.6), (38, 14, 22))


# ---------------------------------------------------------------- hand-painted signs
GLY = {'A': '0,0 2,6 4,0;.8,2 3.2,2', 'B': '0,0 0,6 2.6,6 3.5,5 3.5,4 2.6,3.2 0,3.2;2.6,3.2 3.9,2.4 3.9,.8 2.8,0 0,0', 'C': '4,5 3,6 1.2,6 0,4.8 0,1.2 1.2,0 3,0 4,1', 'D': '0,0 0,6 2.4,6 4,4.4 4,1.6 2.4,0 0,0', 'E': '3.8,6 0,6 0,0 3.8,0;0,3.1 3,3.1', 'F': '3.8,6 0,6 0,0;0,3.1 3,3.1',
       'G': '4,5 3,6 1.2,6 0,4.8 0,1.2 1.2,0 3,0 4,1 4,2.7 2.4,2.7', 'H': '0,0 0,6;4,0 4,6;0,3.1 4,3.1', 'I': '2,0 2,6', 'K': '0,0 0,6;4,6 0,2.6;1.4,3.7 4,0', 'L': '0,6 0,0 3.7,0', 'M': '0,0 0.2,6 2.2,2 4.2,6 4.4,0', 'N': '0,0 0,6 4,0 4,6', 'O': '1.2,0 0,1.4 0,4.6 1.2,6 2.8,6 4,4.6 4,1.4 2.8,0 1.2,0',
       'P': '0,0 0,6 2.8,6 3.9,5.1 3.9,3.8 2.8,2.9 0,2.9', 'R': '0,0 0,6 2.8,6 3.9,5.1 3.9,3.9 2.8,3 0,3;1.8,3 4,0', 'S': '3.8,5 2.9,6 1.1,6 0,5 0.2,3.8 3.7,2.5 4,1.1 2.9,0 1,0 0,1', 'T': '0,6 4.2,6;2.1,6 2.1,0', 'U': '0,6 0,1.3 1.2,0 2.8,0 4,1.3 4,6', 'V': '0,6 2,0 4,6', 'W': '0,6 1.2,0 2.6,4 4,0 5.2,6', 'Y': '0,6 2,3 4,6;2,3 2,0', 'Z': '0,6 4,6 0,0 4,0',
       '1': '.8,4.8 2.2,6 2.2,0', '2': '0,4.8 1,6 3,6 4,4.8 3.8,3.6 0,0 4,0', '/': '0,-.4 3.4,6.4', '0': '1.2,0 0,1.4 0,4.6 1.2,6 2.8,6 4,4.6 4,1.4 2.8,0 1.2,0', ':': '1,1 1,1.3;1,4 1,4.3', '-': '.4,3 3.2,3', '4': '3,0 3,6 0,2 4,2', '3': '0,5 1,6 3,6 4,5 3.6,3.6 2,3.2 3.8,2.6 4,1 3,0 1,0 0,1'}


def brush(lines, w, h, seed=1, drips=5, art=None, ss_=2, fit=0.0):
    """words painted freehand with a flat brush: lines = [(text, colour, x centre, baseline y, cap height, brush width)] in units, y up; the
    letters wander a little (a line wider than the board less `fit` u at each end is painted narrower), the paint is thin where the brush ran dry and has run where it was loaded. -> stencil image at 8 px a unit"""
    from PIL import Image, ImageDraw
    r = np.random.RandomState(seed); p = 8 * ss_; W, Hh = int(w * p), int(h * p); col = np.zeros((Hh // ss_, W // ss_, 4), np.float32)
    def put(polys, c, bw, dr):
        im = Image.new('L', (W, Hh), 0); d = ImageDraw.Draw(im)
        for g in polys:
            q = [(x * p, (h - y) * p) for x, y in g]; d.line(q, 255, max(2, int(bw * p)), joint='curve')
            for x, y in q: d.ellipse((x - bw * p / 2, y - bw * p / 2, x + bw * p / 2, y + bw * p / 2), fill=255)
            if dr and r.rand() < dr: x, y = min(q, key=lambda t: -t[1] + r.rand() * 9); l = r.uniform(0.8, 3.0) * bw * 1.6; d.line([(x, y), (x + r.uniform(-1, 1), y + l * p)], 235, max(2, int(bw * p * 0.22)))
        a = np.asarray(im.resize((W // ss_, Hh // ss_), Image.LANCZOS), np.float32) / 255; k = a > col[..., 3] * 0; col[..., :3] = np.where((a > 0.02)[..., None] & k[..., None], c, col[..., :3]); col[..., 3] = np.maximum(col[..., 3], a)
    for t, c, xc, y, H_, bw in lines:
        s = H_ / 6.0; gl = [(5.2 if ch in 'MW' else (2.6 if ch == ' ' else (3.0 if ch in '1:-' else 4.1))) * s * 0.88 for ch in t]; kx = 1.0; room = w - 2 * fit - bw
        if fit and sum(gl) + bw * 1.25 * (len(t) - 1) > room: bw = bw * 0.9; kx = (room - bw * 1.3 * (len(t) - 1)) / sum(gl)
        adv = [q * kx + bw * (1.3 if kx < 1 else 1.25) for q in gl]; x = xc - (sum(adv) - bw * 1.25) / 2; polys = []
        for ch, a in zip(t, adv):
            if ch in GLY:
                k, dy, tl = s * r.uniform(0.95, 1.05), r.uniform(-0.12, 0.12) * s, r.uniform(-0.05, 0.05)
                for st in GLY[ch].split(';'): g = np.array([[float(v) for v in q.split(',')] for q in st.split()]); g = g * [0.88 * k * kx, k] + r.normal(0, 0.05 * s, g.shape); g[:, 0] += tl * g[:, 1]; polys.append(g + [x, y + dy])
            x += a
        put(polys, c, bw, drips / 10.0)
    if art: art(put)
    return col


RED = (0.385, 0.098, 0.070); RED_M = (0.310, 0.112, 0.080); INKB = (0.085, 0.08, 0.073); CREAM = (0.61, 0.585, 0.49)
def _border(put):
    """a red line round the big board"""
    put([[(4, 4), (4, 60), (164, 60), (164, 4), (4, 4)]], RED, 1.1, 0)
H.STENCILS.update(
    s_mines=brush([('DANGER', RED_M, 20, 17.2, 7.6, 1.55), ('MINES', RED_M, 20, 4.6, 9.0, 1.9)], 40, 30, 3, 5, fit=3.9), s_clay=brush([('FRONT TOWARD', CREAM, 15, 5.7, 2.9, 0.5), ('ENEMY', CREAM, 15, 1.4, 3.2, 0.58)], 30, 10, 4, 2, ss_=4, fit=2.0),
    s_lz=brush([('LZ ROSE', CREAM, 30, 11.0, 9.2, 1.7), ('NO SMOKING', (0.44, 0.125, 0.085), 30, 2.9, 5.0, 0.95)], 60, 24, 5, 3, fit=5.0),
    s_fsb=brush([('FSB MONSOON', INKB, 84, 38.5, 14.2, 2.7), ('B BTRY 1/21 ARTY', INKB, 84, 22.5, 9.6, 1.6), ('WELCOME TO THE VALLEY', RED, 84, 9.6, 7.2, 1.15)], 168, 64, 6, 3, _border))


def lettering(ctx, col, a):
    """brush lettering (chart parameter st, as tv_shade.stencil's) with an even coat a: no spray speckle. Changes col, returns the mask"""
    m = np.zeros(ctx.n, np.float32)
    for c in np.unique(ctx.chart):
        s = np.nonzero(ctx.chart == c)[0]; T = ctx.T[s]
        for name, (u0, v0, u1, v1) in ctx.chart_info[c].get('st', ()):
            im = H.STENCILS[name]; h, w = im.shape[:2]; u = (T[:, 0] - u0) / (u1 - u0); v = (T[:, 1] - v0) / (v1 - v0); ok = (u > 0) & (u < 1) & (v > 0) & (v < 1); q = [np.clip((1 - v) * h - .5, 0, h - 1), np.clip(u * w - .5, 0, w - 1)]
            k = ndimage.map_coordinates(im[..., 3], q, order=1) * ok * np.clip(a[s], 0, 1); i = im[np.round(q[0]).astype(int), np.round(q[1]).astype(int), :3]; j = k > 0.02; col[s[j]] = H.mix(col[s[j]], i[j], k[j]); m[s] = np.maximum(m[s], k)
    return m


def signpaint(ctx):
    """house paint on rough boards: chalked, flaked at the board ends, along the grain and round the nails; brush marks; chart parameter pc = colour"""
    sts = [c.pop('st', None) for c in ctx.chart_info]; nl = [c.pop('nails', None) for c in ctx.chart_info]; o = pine(ctx, c3(0.415, 0.345, 0.255), c3(0.375, 0.350, 0.305), 0.62, 4.0, 0.2); u, v = ctx.S[:, 0], ctx.S[:, 1]
    for c, s, k in zip(ctx.chart_info, sts, nl):
        if s: c['st'] = s
        if k: c['nails'] = k
    pc = np.array([c.get('pc', (0.6, 0.6, 0.5)) for c in ctx.chart_info], np.float32)[ctx.chart]; m = H.n3(ctx, 0.28, 5, 201); g = fbm(u * 0.10, v * 3.2, ctx.chart * 3.1, 3, seed=202); f = H.n3(ctx, 1.4, 3, 203); br = fbm(u * 0.35, v * 6.0, ctx.chart * 1.7, 2, seed=204)
    W = np.array([c['w'] for c in ctx.chart_info])[ctx.chart]; en = np.clip(1 - np.minimum(u, W - u) / 7.0, 0, 1) ** 1.5; lw = K.cparam(ctx, 'low'); side = np.clip(np.abs(np.einsum('ij,ij->i', ctx.N, np.array([p['R'][:, 1] for p in ctx.parts])[ctx.part])) * 1.5 - .3, 0, 1); lz = np.where(side > 0, np.clip(1 - (ctx.L[:, 2] - (ctx.L[:, 2]).min()) / 5.0, 0, 1), 1) * lw          # paint lets go at the board ends, at the bottom edge and at the nails, hardly anywhere else
    p = ss(0.74, 0.66, m + 0.15 * g + 0.20 * ctx.edge + 0.20 * en + 0.04 * lz - 0.30 * K.cparam(ctx, 'keep') * ss(2.2, 3.4, np.minimum(u, W - u)));          # keep: no paint lost where the words stand
    col = pc * (0.86 + 0.16 * H.n3(ctx, 0.12, 3, 205) + 0.10 * f + 0.05 * br)[:, None]
    col = H.mix(col, col * c3(0.62, 0.56, 0.46), ss(0.5, 0.78, H.n3(ctx, 0.5, 4, 206, sz=0.05)) * 0.55); col = H.mix(col, c3(0.130, 0.135, 0.095), np.clip(0.80 * lz * ss(0.34, 0.66, H.n3(ctx, 0.55, 4, 208)) + 0.45 * ss(0.60, 0.80, H.n3(ctx, 0.35, 4, 207)), 0, 1) * 0.6); k = lettering(ctx, col, 0.93 + 0.10 * br - 0.35 * ss(0.62, 0.8, f)); col = H.mix(o['color'], col * (0.70 + 0.30 * ctx.ao)[:, None], p); h = o['height'] * (1 - 0.65 * p) + 0.045 * p + 0.02 * br * p + 0.02 * k; H_ = np.array([c['h'] for c in ctx.chart_info])[ctx.chart]
    for c in np.unique(ctx.chart):
        s = np.nonzero(ctx.chart == c)[0]
        for a, b in ctx.chart_info[c].get('nails', ()): a = a if a >= 0 else W[s[0]] + a; r = np.hypot(u[s] - a, v[s] - b); q = np.hypot((u[s] - a) / 0.35, np.clip(b - v[s], 0, 9) / 2.2) + 9 * (v[s] > b + .1); col[s] = H.mix(H.mix(col[s], H.RUST_DK * 1.6, 0.5 * np.exp(-q * q)), c3(0.15, 0.125, 0.11), ss(0.36, 0.24, r))
    col, ro, d = H.weather_low(ctx, col, o['rough'] * (1 - p) + 0.68 * p, 7.0, 0.6, 0.6); return dict(color=np.clip(col, 0, 1), rough=ro, metal=np.zeros(ctx.n), height=h)
SH['sign'] = signpaint


def nail_spots(im, w, h, xs, r=0.62):
    """where to drive the nails of one plank: as near as can be to the wished columns xs, but on bare paint, never on a letter"""
    a = im[..., 3] > 0.05; H_, W_ = a.shape; free = ndimage.distance_transform_edt(np.pad(~a, 1, constant_values=True)[1:-1, 1:-1]) * w / W_ if a.any() else np.full(a.shape, 9.0); y, x = np.mgrid[0:H_, 0:W_]; x = (x + .5) * w / W_; y = (1 - (y + .5) / H_) * h; out = []
    for c in xs:
        c = c if c >= 0 else w + c
        for f in (0.24, 0.76):
            k = np.hypot(x - c, 0.6 * (y - f * h)) + 99.0 * ((free < r) | (y < 0.6) | (y > h - 0.6) | (x < 0.8) | (x > w - 0.8)); i = int(np.argmin(k))
            if k.flat[i] < 1.9 and all(np.hypot(x.flat[i] - p[0], y.flat[i] - p[1]) > 1.2 for p in out): out.append((x.flat[i], y.flat[i]))
    return out


def signboard(img, w, z0, z1, n, t, pc, name, lod, both=False, r=0.3, seed=1, dens=1.0, back=None, fdens=0.5, keep=0.0):
    """n boards nailed side by side, w long, from z0 to z1, front at y = -t/2; the words run over all of them, each board a little out of
    line. pc: ground colour. both: the words on the back too"""
    m = geo.Mesh(); rg = np.random.RandomState(seed); hb = (z1 - z0) / n; tilt = rg.uniform(-0.35, 0.35, n) * (lod == 0); dx = rg.uniform(-0.6, 0.6, n) * (lod == 0) * (n > 1); dx[np.argmax(np.abs(dx))] = 0
    for j in range(n):
        a, b = z0 + j * hb + (0.10 if j and lod == 0 else 0), z0 + (j + 1) * hb - (0.10 if j < n - 1 and lod == 0 else 0); f, k = -t / 2, t / 2
        S = [(0, a), (f + r, a), (f, a + r), (f, b - r), (f + r, b), (k - r, b), (k, b - r), (k, a + r), (k - r, a), (0, a)] if lod == 0 else [(0, a), (f, a), (f, b), (k, b), (k, a), (0, a)]; S = np.array(S); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(S, axis=0), axis=1))]); i0, i1 = (2, 3) if lod == 0 else (1, 2); T = L[-1]
        x0, x1 = -w / 2 + max(dx[j], 0), w / 2 + min(dx[j], 0); U = lambda x: (x - x0) / (x1 - x0); V = lambda z: (L[i0] + z - S[i0, 1]) / T; im = H.STENCILS[img]; q = '%s#%d/%d' % (img, j, n); zl, zh = z0 + j * hb, z0 + (j + 1) * hb; H.STENCILS[q] = im[int(round((1 - (j + 1) / n) * len(im))):int(round((1 - j / n) * len(im)))]; st = [(q, (U(-w / 2), V(zl), U(w / 2), V(zh)))]
        j0, j1 = (6, 7) if lod == 0 else (3, 4); Vb = lambda z: (L[j0] + S[j0, 1] - z) / T
        if both: st.append((q, (U(w / 2), Vb(zl), U(-w / 2), Vb(zh))))
        q = strip(S, x0, x1, 'sign', '%s%d' % (name, j) if lod == 0 else '%s%df' % (name, j), frame(o=(0, 0, (a + b) / 2), seed=seed + j, tone=rg.rand()), st=st, pc=pc, seed=seed + j, nails=[(p - max(dx[j], 0), L[i0] + q_) for p, q_ in nail_spots(H.STENCILS[q], w, hb, back or ())], low=float(j == 0), keep=keep, dens=dens * (1.0 if lod == 0 else fdens))
        if tilt[j]: c = np.array([0, 0, (a + b) / 2]); q.transform(rot('y', tilt[j] * 40 / w), c - rot('y', tilt[j] * 40 / w) @ c)
        m.add(q)
    return m


def post(x, y, h, w, name, lod, seed=1, mat='wood', top=0.5):
    """square sawn post with worn corners and a weather-cut top"""
    if lod: s = pole([(x, y, 0), (x, y, h)], w * 0.68, 4, mat, caps=(False, True)); s.V[:, :2] = (s.V[:, :2] - [x, y]) @ rot('z', 45)[:2, :2].T + [x, y]; return flat(named(s, name + 'f'))
    r = w * 0.12; a = w / 2; c = [(-a, -a + r), (-a, a - r), (-a + r, a), (a - r, a), (a, a - r), (a, -a + r), (a - r, -a), (-a + r, -a), (-a, -a + r)]
    s = strip(c, 0, h, mat, name, frame(o=(0, 0, 0), seed=seed, tone=0.6), caps=(False, True)); return s.transform(rot('y', -90), (x, y, 0))


def mines_sign(lod=0):
    m = geo.Mesh(); m.add(signboard('s_mines', 40, 30, 60, 3, 1.5, (0.535, 0.515, 0.440), 'sm', lod, seed=11, back=(2.0, -2.0)).transform(None, (0, -2.2, 0))); m.add(post(0, 0.3, 59, 3.4, 'sp.post', lod, 21))
    if lod == 0:
        for x in (-17.9, 17.9): m.add(batten((x, -1.4, 31.5), (x, -1.4, 58.5), (0, 1, 0), 2.6, 1.0, 'wood', 'sp.batt', 0.2, seed=22))
    return K.fit0(m, lod, (-20, -3, 0), (20, 2, 60))


def claymore_sign(lod=0):
    m = geo.Mesh(); m.add(signboard('s_clay', 30, 18, 28, 2, 1.2, (0.235, 0.245, 0.155), 'sc', lod, seed=12, r=0.2, back=(15.0,), dens=1.25, fdens=1.0).transform(None, (0, -2.4, 0))); m.add(post(0, 0.25, 27.5, 3.5, 'sc.post', lod, 23)); return K.fit0(m, lod, (-15, -3, 0), (15, 2, 28))


def lz_sign(lod=0):
    m = geo.Mesh(); m.add(signboard('s_lz', 60, 42, 66, 3, 1.5, (0.225, 0.235, 0.15), 'sl', lod, seed=13, back=(3.4, 30, -3.4)).transform(None, (0, -2.2, 0))); m.add(post(0, 0.3, 65, 3.4, 'sp.post', lod, 21))
    if lod == 0:
        for x in (-26.6, 26.6): m.add(batten((x, -1.4, 43.5), (x, -1.4, 64.5), (0, 1, 0), 2.6, 1.0, 'wood', 'sp.batt', 0.2, seed=22))
    return K.fit0(m, lod, (-30, -3, 0), (30, 2, 66))


def fsb_sign(lod=0):
    """the firebase's gate board: five planks bolted between two timbers, the words on both sides, a tin cap rail against the rain"""
    m = geo.Mesh(); m.add(signboard('s_fsb', 168, 60, 124, 5, 2.4, (0.535, 0.515, 0.440), 'sf', lod, True, 0.35, 14, 0.62))
    for s in (-1, 1):
        for q in (-1, 1): m.add(batten((s * 76, q * 1.15, 0), (s * 76, q * 1.15, 129.2), (0, q, 0), 6.0, 2.55, 'wood', 'sf.post', 0.4 if lod == 0 else 0, seed=31, back=True, caps=(False, True), dens=0.6))
        if lod == 0:
            m.add(batten((s * 76 - 3.0, 0, 129.2), (s * 76 + 3.0, 0, 129.2), (0, 0, 1), 8.0, 0.8, 'wood', 'sf.cap', 0.2, seed=33)); m.add(named(pole([(s * 76, -4.05, 115), (s * 76, 4.05, 115)], 0.7, 6, 'steel'), 'sf.bolt')); m.add(named(pole([(s * 76, -4.05, 69), (s * 76, 4.05, 69)], 0.7, 6, 'steel'), 'sf.bolt'))
    if lod < 2: m.add(named(strip([(-2.3, 123.6), (-1.6, 124.8), (1.6, 124.8), (2.3, 123.6)], -72.8, 72.8, 'steel', 'sf.tin'), 'sf.tin', dens=0.35)); m.add(named(strip([(2.3, 123.6), (-2.3, 123.6)], -72.8, 72.8, 'steel', 'sf.tinu', caps=(False, False)), 'sf.tinu', dens=0.25))
    m.transform(rot('z', -90)); return K.fit0(m, lod, (-4, -84, 0), (4, 84, 130))


for n_, f_ in dict(drum_od=drum_od, drum_rust=drum_rust, cot=cot, mines_sign=mines_sign, claymore_sign=claymore_sign, lz_sign=lz_sign, fsb_sign=fsb_sign).items(): add(n_, f_, 3)
add('drum_stack', drum_stack, 4)


# ---------------------------------------------------------------- rifles and the arms racks
def _clean(p):
    p = np.asarray(p, float); return p if geo.poly_area(p) > 0 else p[::-1]


def slab(poly, t, mat, name, r=0.0, y=0.0, hf=None, box=None, **kw):
    """a flat part cut to an outline in the x-z plane, t thick, edges chamfered by r. Both faces share one chart laid over `box`
    (x0, z0, x1, z1; default the outline's own), so a drawn height map fits the outline"""
    p = _clean(poly); n = len(p); m = geo.Mesh(); part = frame(); lo, hi = (p.min(0), p.max(0)) if box is None else (np.array(box[:2], float), np.array(box[2:], float)); q = geo.offset_poly(p, -r) if r else p; tr = np.array(geo.ear_clip(q))
    for s in (-1, 1):
        c = geo.Mesh(); c.V = np.stack([q[:, 0], np.full(n, y + s * t / 2), q[:, 1]], 1); c.T = (q - lo) / (hi - lo); c.F = tr if s < 0 else tr[:, ::-1]
        if (c.face_normals()[:, 1] * s).sum() < 0: c.F = c.F[:, ::-1]
        c.N = np.tile([0.0, s, 0.0], (n, 1)); c.charts = [dict(w=hi[0] - lo[0], h=hi[1] - lo[1], mat=mat)]; c.FC = np.zeros(len(tr), np.int64); c.FP = c.FC.copy(); c.parts = [part]; m.add(named(c, name, **({'hf': hf} if hf else {}), **kw))
    e = p - np.roll(p, 1, 0); en = np.stack([e[:, 1], -e[:, 0]], 1); en /= np.linalg.norm(en, axis=1, keepdims=True)                     # rim: hard corners (own points per edge), chamfers blend to the faces
    ys = [(-t / 2, 1), (-t / 2 + r, 0), (t / 2 - r, 0), (t / 2, 1)] if r else [(-t / 2, 0), (t / 2, 0)]; L = np.concatenate([[0], np.cumsum(np.linalg.norm(e, axis=1))]); V, N, T, F = [], [], [], []; hh = t + r
    for k in range(n):
        a, b = k - 1, k; o = len(V)
        for i, u in ((a, L[k]), (b, L[k + 1])):
            for j, (yy, ins) in enumerate(ys): V.append([(q if ins else p)[i][0], y + yy, (q if ins else p)[i][1]]); N.append([en[k][0], 0, en[k][1]] if not ins else [en[k][0] * 0.05, np.sign(yy), en[k][1] * 0.05]); T.append([u / L[-1], j / (len(ys) - 1)])
        w = len(ys)
        for j in range(w - 1): F += [(o + j, o + w + j, o + w + j + 1), (o + j, o + w + j + 1, o + j + 1)]
    c = geo.Mesh(); c.V, c.N, c.T, c.F = np.array(V), np.array(N, float), np.array(T), np.array(F); c.N /= np.linalg.norm(c.N, axis=1, keepdims=True); fn = c.face_normals(); bad = (fn * c.N[c.F].mean(1)).sum(1) < 0; c.F[bad] = c.F[bad][:, ::-1]
    c.charts = [dict(w=L[-1], h=hh, mat=mat)]; c.FC = np.zeros(len(F), np.int64); c.FP = c.FC.copy(); c.parts = [part]; m.add(named(c, name + '.rim', **{k: v for k, v in kw.items() if k == 'dens'})); m.parts = [part]; m.FP[:] = 0; return m


def gun(ctx):
    """parkerised steel and anodised alloy: near black, worn to bare grey on the corners, dry dust in the joints"""
    f, g = H.n3(ctx, 0.9, 3, 211), H.n3(ctx, 5.0, 2, 212); h = K.hf_of(ctx); e = np.clip(ctx.edge ** 1.6 * (0.45 + 0.8 * f), 0, 1); col = H.mix(c3(0.150, 0.153, 0.158), c3(0.215, 0.215, 0.212), f) * (0.9 + 0.2 * g)[:, None]; col = H.mix(col, c3(0.40, 0.395, 0.385), e * 0.6)
    col = H.mix(col, H.DUST * 0.75, np.clip(ctx.cav, 0, 1) * 0.35 + 0.10 * ss(0.55, 0.8, f)); return dict(color=col * (0.55 + 0.45 * ctx.ao)[:, None], rough=0.48 + 0.16 * f - 0.10 * e, metal=0.45 + 0.35 * e, height=h + 0.006 * g)
def gunwood(ctx):
    """oiled and lacquered beech, darkened by hands"""
    ctx.L = ctx.L * [0.8, 1.7, 1.7]; o = pine(ctx, c3(0.262, 0.168, 0.105), c3(0.190, 0.128, 0.086), 0.45, 0.1, 0.10, 1.0, 0.4); o['rough'] = 0.42 + 0.35 * (o['rough'] - 0.6); return o
SH.update(gun=gun, gunw=gunwood, poly=H.flat((0.125, 0.127, 0.127), 0.46, var=0.14), warh=lambda ctx: odp(ctx, base=c3(0.158, 0.172, 0.112), light=c3(0.232, 0.238, 0.164), chip=0.5, mud=6.0))


def _rel(w, h, f):
    r = K.Relief(w, h, 14.0); f(r); return r.get()
def _d_recvA(r):          # rifle A: 8.6 x 4.4 (x 10.4 .. 19.0, z -3.6 .. 0.8)
    r.rect(0, 3.0, 8.6, 4.4, 0.05, 0.06); r.rect(3.9, 3.25, 6.6, 4.05, 0.13, 0.08); r.rect(3.9, 3.2, 6.7, 3.32, 0.18, 0.05); r.blob(2.7, 3.75, 0.42, 0.42, 0.22, 0.05, p=0.3); r.rect(4.9, 0.1, 7.7, 2.35, 0.09, 0.12); r.blob(1.6, 2.45, 0.42, 0.42, 0.12, p=0.3); r.stroke([(1.6, 2.45), (2.7, 2.55)], 0.16, 0.18, p=0.4); r.blob(4.35, 2.2, 0.26, 0.26, 0.10, p=0.3); r.blob(0.55, 2.7, 0.16, 0.16, 0.09, p=0.3); r.blob(7.4, 2.75, 0.16, 0.16, 0.09, p=0.3); r.blob(5.3, 2.0, 0.34, 0.24, 0.16, p=0.3)
    r.H -= 0.10 * (np.abs(r.y - 2.98) < 0.05)
def _d_recvB(r):          # rifle B: 10.2 x 3.2 (x 9.6 .. 19.8, z -2.1 .. 1.1)
    r.rect(0.2, 2.15, 9.6, 3.2, 0.10, 0.10)
    for x in (2.2, 3.6, 5.0, 6.4, 7.8): r.rect(x, 2.25, x + 0.55, 3.2, 0.19, 0.16)
    r.rect(5.6, 1.55, 8.4, 2.3, 0.20, 0.10); r.stroke([(8.0, 2.0), (8.7, 1.95)], 0.24, 0.32, p=0.4); r.stroke([(1.9, 1.75), (5.4, 1.35)], 0.30, 0.16, r1=0.42, p=0.3); r.rect(5.9, 0.35, 7.3, 0.95, -0.09, 0.1, op='add'); r.blob(1.9, 1.75, 0.38, 0.38, 0.22, p=0.3)
    for x, y in ((0.6, 1.2), (3.2, 0.75), (4.5, 0.75), (9.4, 0.7), (9.4, 1.4)): r.blob(x, y, 0.17, 0.17, 0.10, p=0.3)
def _d_magB(r):           # curved magazine 7 x 7.8: ribs that follow the curve
    for d in (-0.62, 0.62): r.stroke([(1.8 + d, 7.6), (2.3 + d, 5.4), (3.3 + d, 3.2), (4.7 + d, 1.2)], 0.20, 0.13)
    r.stroke([(3.9, 0.55), (6.0, 1.75)], 0.16, 0.12)
K.HF.update(gA=_rel(8.6, 4.4, _d_recvA), gB=_rel(10.2, 3.2, _d_recvB), gBm=_rel(7.0, 7.8, _d_magB), gAm=lambda u, v: 0.09 * bump(((u * 3.0) % 1.0) - 0.5, 0.28) * (v < 0.86) * (v > 0.1),
            gAh=lambda u, v: 0.10 * bump(((v * 26.0) % 1.0) - 0.5, 0.36) * (v > 0.06) * (v < 0.95), gAs=lambda u, v: 0.10 * bump(np.maximum(np.abs(u - .5) * 2 - 0.86, np.abs(v - .62) * 2 - 0.36), 0.05) - 0.10 * (u < 0.045), gg=lambda u, v: 0.05 * ((u * 9 + v * 9) % 1.0 < 0.5) * ((u * 9 - v * 9) % 1.0 < 0.5) * (np.abs(u - .5) < 0.33),
            gBh=lambda u, v: -0.12 * bump(((v * 6.4) % 1.0) - 0.5, 0.2) * (np.abs(v - 0.5) < 0.30), gBs=lambda u, v: -0.10 * (u < 0.05) + 0.0 * v)


def rifle(kind, lod=0):
    """one period service rifle, butt at x = 0, muzzle along +x, sights +z. A: straight-line stock, carrying handle, ribbed round fore-end,
    tall front sight. B: raked wooden butt and fore-end, ribbed cover, curved magazine, gas tube above the barrel"""
    m = geo.Mesh(); A = lambda x, n, **k: m.add(named(x, n, **k)); S = lambda *a, **k: m.add(slab(*a, **k)); X = rot('y', 90); far = lod > 1; last = lod > 2; b = lambda r: r if lod == 0 else 0.0
    cyl = lambda x0, x1, r, z=0.0, n=6, mat='gun', nm='gn.tube', caps=(False, False), **k: A(pole([(x0, 0, z), (x1, 0, z)], r, n if lod == 0 else max(3, n // 2), mat, caps=caps), nm, **k)
    if kind == 'A':
        S([(0, 0.62), (10.6, 0.62), (10.6, -1.0), (9.2, -1.15), (0.25, -4.7)], 1.5, 'poly', 'ga.stock', b(0.28), hf='gAs')
        if far: S([(10.4, 0.75), (18.9, 0.75), (18.2, -6.0), (15.4, -6.2), (15.0, -2.0), (12.6, -4.9), (10.8, -5.0)] if not last else [(10.4, 2.4), (17.6, 2.6), (18.9, 0.7), (18.2, -6.0), (15.4, -6.2), (10.8, -4.4)], 1.2, 'gun', 'ga.far' if not last else 'ga.last')
        else:
            S([(10.4, 0.78), (18.95, 0.78), (18.95, -1.05), (18.3, -1.3), (18.15, -3.35), (15.2, -3.55), (15.0, -2.1), (11.0, -2.05), (10.4, -1.2)], 1.25, 'gun', 'ga.recv', b(0.12), hf='gA', box=(10.4, -3.6, 19.0, 0.8)); S([(11.2, -1.95), (13.05, -1.95), (12.35, -4.9), (10.75, -5.15), (10.55, -4.7)], 1.05, 'poly', 'ga.grip', b(0.2), hf='gg'); S([(15.45, -3.3), (18.0, -3.15), (17.75, -6.0), (15.3, -6.3)], 0.85, 'gun', 'ga.mag', 0, hf='gAm')
            if lod == 0: A(pole([(12.9, 0, -2.0), (13.1, 0, -3.15), (15.2, 0, -3.2)], 0.11, 4, 'gun', caps=(False, False)), 'gn.tg'); S([(13.75, -1.9), (14.05, -1.9), (13.75, -2.9), (13.5, -2.85)], 0.25, 'gun', 'gn.trig')
        if not last: S([(10.8, 0.7), (10.9, 2.75), (12.2, 3.05), (16.6, 2.75), (18.7, 0.7), (17.5, 0.7), (16.1, 2.1), (12.75, 2.2), (12.55, 0.7)], 0.72, 'gun', 'ga.handle')
        l = geo.lathe([(1.22, 18.7), (1.22, 19.3), (1.10, 19.5), (0.86, 30.4), (0.60, 30.7), (0.3, 30.72)] if lod == 0 else [(1.15, 18.8), (0.85, 30.6)], (8, 5, 3)[min(lod, 2)], 'poly').transform(X); l.V[:, 2] *= 1.12; A(l, 'ga.fore', hf='gAh')
        cyl(30.5, 38.0, 0.33 if not last else 0.5)
        if not last: S([(30.9, -0.55), (32.7, -0.55), (32.7, 0.4), (31.9, 2.55), (31.35, 2.55), (31.0, 0.5)] if lod == 0 else [(30.9, -0.4), (32.6, -0.4), (31.7, 2.55)], 0.6, 'gun', 'gn.fs')
        if lod == 0: A(geo.lathe([(0.33, 37.8), (0.43, 38.0), (0.43, 39.5), (0, 39.55)], 6, 'gun').transform(X), 'gn.muz')
        end = 39.6
    else:
        S([(0.0, -1.35), (9.9, 0.15), (9.9, -1.85), (0.45, -6.0), (0.1, -5.7)], 1.45, 'gunw', 'gb.stock', b(0.30), hf='gBs')
        if far: S([(9.6, 0.9), (19.6, 0.9), (19.6, -1.6), (21.2, -7.6), (18.9, -8.8), (15.7, -1.8), (12.6, -1.8), (11.7, -5.1), (10.2, -4.8), (9.8, -1.8)] if not last else [(9.6, 0.9), (19.6, 0.9), (19.6, -1.6), (21.2, -7.6), (18.9, -8.8), (15.7, -1.8), (10.8, -4.6)], 1.2, 'gun', 'gb.far' if not last else 'gb.last')
        else:
            S([(9.6, 0.1), (9.95, 0.85), (19.2, 1.0), (19.75, 0.3), (19.75, -1.65), (9.75, -1.9)], 1.25, 'gun', 'gb.recv', b(0.16), hf='gB', box=(9.6, -2.1, 19.8, 1.1)); S([(11.2, -1.8), (13.0, -1.8), (11.95, -5.15), (10.15, -4.85)], 1.1, 'gunw', 'gb.grip', b(0.22), hf='gg')
            S([(15.65, -1.6), (18.3, -1.6), (18.8, -3.9), (19.9, -6.0), (21.25, -7.75), (19.0, -9.05), (17.2, -6.6), (16.1, -4.0)], 0.95, 'gun', 'gb.mag', b(0.12), hf='gBm', box=(15.5, -9.2, 22.5, -1.4))
            if lod == 0: A(pole([(12.95, 0, -1.8), (13.2, 0, -3.2), (15.6, 0, -3.1), (15.75, 0, -2.0)], 0.11, 4, 'gun', caps=(False, False)), 'gn.tg'); S([(13.9, -1.8), (14.25, -1.8), (13.75, -2.9), (13.5, -2.8)], 0.25, 'gun', 'gn.trig')
        l = geo.lathe([(0.70, 19.6), (0.94, 19.9), (0.98, 22.0), (0.80, 25.5), (0.60, 25.7)] if lod == 0 else [(0.9, 19.6), (0.8, 25.6)], (7, 5, 3)[min(lod, 2)], 'gunw', frame(R=rot('y', -90))).transform(X, (0, 0, -0.45)); l.V[:, 2] = np.where(l.V[:, 2] < -0.45, -0.45 + (l.V[:, 2] + 0.45) * 1.15, l.V[:, 2]); A(l, 'gb.fore', hf='gBh')
        if not far: l = geo.lathe([(0.55, 21.4), (0.62, 21.6), (0.60, 25.3), (0.45, 25.5)] if lod == 0 else [(0.6, 21.4), (0.55, 25.5)], 6 if lod == 0 else 3, 'gunw', frame(R=rot('y', -90))).transform(X, (0, 0, 0.75)); A(l, 'gb.foreu'); cyl(25.3, 28.0, 0.38, 0.85); S([(19.3, 0.6), (21.7, 0.6), (21.7, 1.1), (20.6, 1.75), (19.4, 1.4)], 0.7, 'gun', 'gb.rs'); S([(27.2, -0.5), (28.7, -0.5), (28.7, 0.5), (27.9, 1.35), (27.2, 1.35)], 0.7, 'gun', 'gb.gas')
        cyl(25.5, 34.3, 0.33, caps=(False, not far))
        if not last: S([(31.4, -0.5), (33.0, -0.5), (33.0, 1.9), (32.6, 2.25), (31.9, 2.25), (31.4, 0.5)] if lod == 0 else [(31.4, -0.4), (33.0, -0.4), (32.4, 2.25)], 0.62, 'gun', 'gb.fs')
        if lod == 0: cyl(25.6, 33.2, 0.13, -0.62, 4)
        end = 34.3
    return m, end


H.STENCILS.update(
    s_arms=brush([('ARMS', CREAM, 20, 7.6, 5.0, 0.95), ('E: RIFLE  MG  AT', INK, 20, 2.0, 3.0, 0.52)], 40, 14, 7, 1, ss_=3, fit=3.2), s_vukhi=brush([('VU KHI', CREAM, 20, 7.6, 5.0, 0.95), ('E: RIFLE  MG  AT', INK, 20, 2.0, 3.0, 0.52)], 40, 14, 8, 2, ss_=3, fit=3.2),
    law=H.stencil_img(['LIGHT ANTI-TANK', 'ROCKET 66 MM'], 512, 96, color=INK), crate_t=H.stencil_img(['DAN 7,62 x 39', '700 VIEN'], 512, 150, color=BLK), crateb_t=H.stencil_img(['GIU KHO RAO   NHE TAY', 'LO 12   1967'], 900, 140, color=BLK), tin_t=plain_img(['7,62 x 39', '350 VIEN'], 288, 96, (0.62, 0.60, 0.50), 0.80))


def timber(p0, p1, w, name, lod, seed=1, t=None, **kw):
    """squared timber, centre line p0 -> p1, w wide, t thick: 28 triangles with four worn corners, 12 far off (closed: they stand free and are seen from every side)"""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float); t = t or w; d = (p1 - p0) / np.linalg.norm(p1 - p0); up = np.array([0, 0, 1.0]) if abs(d[2]) < 0.9 else np.array([0, 1.0, 0]); return batten(p0 - up * t / 2, p1 - up * t / 2, up, w, t, 'wood', name if lod == 0 else name + 'f', w * 0.09 if lod == 0 else 0, seed=seed, back=True, crisp=True, **kw)


def zinc_tin(lod, k=1.0):
    """soldered zinc tin of rifle cartridges in thin green paint: rolled seams, the tear strip and its wire tab, a line of stencil"""
    m = geo.Mesh(); b = named(bevel_box(-7.1, -3.4, 0, 7.1, 3.4, 5.1 * k, 0.35 if lod == 0 else 0.1, 'tin', skip=('-z',) if lod else ()), 'zt.box' if lod == 0 else 'zt.boxf', thin=0.5); b.charts[2 if lod == 0 else 2].update(hf='zinc', st_t=1, dens=1.4, st=[('tin_t', (0.13, 0.13, 0.87, 0.85))]); b.charts[3].update(hf='zinc', st_t=1, dens=1.4, st=[('tin_t', (0.87, 0.13, 0.13, 0.85))]); b.charts[-1]['hf'] = 'zinctop'; m.add(b)
    if lod == 0: m.add(named(pole([(3.4, -0.5, 5.1), (4.3, -0.55, 5.3), (4.3, 0.55, 5.3), (3.4, 0.5, 5.1)], 0.10, 3, 'steel', caps=(False, False)), 'zt.tab'))
    return m
K.HF.update(zinc=lambda u, v: 0.16 * np.maximum(bump(u - 0.90, 0.05), bump(u - 0.08, 0.05)), zinctop=lambda u, v: 0.14 * bump(np.maximum(np.abs(u - .5) * 14.2 - 6.4, np.abs(v - .5) * 6.8 - 2.75), 0.28) + 0.07 * bump(np.abs((v - .5) * 6.8) - 1.0, 0.18) * (np.abs(u - .5) < 0.42))
SH['tin'] = lambda ctx: odp(ctx, base=c3(0.215, 0.235, 0.170), light=c3(0.315, 0.330, 0.250), chip=0.6, mud=1.6, rusty=0.12)


def arms_rack(lod, side):
    """the kit station's rack: a nailed timber frame, four rifles standing butt down on a shelf with the muzzles in a notched rail, cans and
    a crate behind, and the side's anti-tank rounds on dunnage; painted board on the front rail"""
    m = geo.Mesh(); A = lambda x, n, **k: m.add(named(x, n, **k)); T = lambda *a, **k: m.add(timber(*a, lod=lod, dens=0.8, **k)); l1 = min(lod, 2)
    for s in (-1, 1):
        T((-30, s * 12, 2), (30, s * 12, 2), 4, 'ar.rail', seed=41); T((-30, s * 12, 44), (30, s * 12, 44), 4, 'ar.rail', seed=41)
        for x in (-28, 28): T((x, s * 12, 4), (x, s * 12, 42), 3.8, 'ar.post', seed=43)
        T((s * 28, -13.6, 47.2), (s * 28, 13.6, 47.2), 3.6, 'ar.cross', seed=44, t=2.4)
        if lod < 3: T((s * 28, -12, 27.7), (s * 28, 12, 27.7), 1.8, 'ar.arm', seed=45, t=3.4)                       # the muzzle rail lies on these arms, a nailed cleat over each end
        if lod < 2: T((s * 28, -4.4, 31.6), (s * 28, 2.0, 31.6), 2.6, 'ar.cleat', seed=49, t=1.2, nails=[(1.2, 1.7), (-1.2, 1.9)])
        if lod == 0: T((s * 26.0, 12.6, 6), (s * -2.0, 12.6, 42.5), 2.6, 'ar.brace', seed=46, t=1.0) if s > 0 else None
        elif lod < 3 and s > 0: T((26.0, 12.6, 6), (-2.0, 12.6, 42.5), 2.6, 'ar.brace', seed=46, t=1.0, caps=(False, False))          # the one line across open sky
    T((-27.4, -1.0, 4.7), (27.4, -1.0, 4.7), 11.0, 'ar.shelf', seed=47, t=1.4); kind = 'A' if side == 'ct' else 'B'; xs = [-18.5, -6.5, 5.5, 17.5]
    if lod < 3:                                                          # muzzle rail: a board with a sawn notch for every barrel
        z = 0.0; w = [(-29, -2.0), (29, -2.0), (29, 1.6)]
        for x in xs[::-1]: c = x + (1.0 if kind == 'A' else 0.8); w += [(c + 0.9, 1.6), (c + 0.55, -0.6), (c - 0.55, -0.6), (c - 0.9, 1.6)]
        w += [(-29, 1.6)]; q = slab(w if lod == 0 else [w[0], w[1], w[2], w[-1]], 1.6, 'wood', 'ar.notch', 0, dens=0.8); q.transform(rot('x', -90), (0, -1.2, 30.2 if lod == 0 else 30.2)); m.add(q)
    for k, x in enumerate(xs):
        g, end = rifle(kind, lod); rx = rot('y', -90); yaw = (6, -9, 4, 12)[k]; g.transform(rot('z', yaw) @ rx); lean = rot('x', (-1.0, 2.0, 0.6, -0.5)[k]) @ rot('y', (1.2, -0.8, 1.6, 0.4)[k]); g.transform(lean, (x - 0.4, -0.7, 5.45)); m.add(g)
    for k in range(3):
        if side == 't':                                                       # zinc tins of rifle rounds, two high
            for j in ((1, 0) if lod < 3 else (0,)): m.add(zinc_tin(l1, 1 if lod < 3 else 2.0).transform(rot('z', 10 * k + 5 - 11 * j), (-20 + k * 16, 24, 5.15 * j)))
        elif lod < 3: m.add(ammo_can(l1).transform(rot('z', 10 * k), (-20 + k * 16, 24, 0)))
        else: A(bevel_box(-7.3, -3.6, 0, 7.4, 3.6, 10.6, 0.1, 'paint', skip=('-z',)).transform(rot('z', 10 * k), (-20 + k * 16, 24, 0)), 'ac.far')
    c = ammo_crate(l1)
    if side == 't':
        for q in c.charts:
            if q.get('st') and q['st'][0][0] in ('crate', 'crateb'): q.update(name=q['name'] + 't', st=[(q['st'][0][0] + '_t',) + q['st'][0][1:]])
    m.add(c.transform(rot('z', 5), (14.2, 38 if side == 'ct' else 40, 0)))
    if side == 'ct':
        for k in range(3):                                                    # light anti-tank tubes: ribbed ends under rubber covers, folded sight, carrying strap
            n = (10, 6, 4)[l1]; pr = [(0, 0), (2.05, 0.1), (2.2, 0.5), (2.2, 2.2), (1.75, 2.5), (1.75, 23.2), (2.2, 23.5), (2.2, 25.2), (2.05, 25.7), (0, 25.8)] if lod == 0 else ([(0, 0), (2.1, 0), (1.85, 3), (1.85, 22), (2.1, 25.8), (0, 25.8)] if lod == 1 else [(1.95, 0), (1.95, 25.8)])
            t = named(geo.lathe(pr, n, 'paint'), 'ar.law' if lod < 2 else 'ar.lawf', hf='law', st=[('law', (0.95, 0.35, 0.60, 0.75))], st_t=0); t.charts[0]['st'] = [('law', (0.36, 0.30, 0.62, 0.66))]; t.charts[0]['st_t'] = 1
            if lod == 0: t.add(named(bevel_box(-0.75, -2.7, 13.5, 0.75, -1.6, 20.0, 0.2, 'paint', skip=('+y',)), 'ar.lawsight')); t.add(ribbon([(-1.4, -1.0, 23.6), (-2.5, -1.4, 17.0), (-2.6, -1.3, 9.0), (-1.4, -1.0, 2.4)], (0, 1, 0.0), 0.9, 0.12, 'web', 'ar.lawweb', back=True))
            t.transform(rot('x', -90) @ rot('z', (0, 25, -20)[k]), (-24.5 + k * 5.0 + (0.4 if k == 1 else 0), 30.1, 3.2)); m.add(t)
    else:
        for k in range(2):                                                    # rocket rounds: slim tail with folded fins, the fat double cone of the warhead, piezo nose
            n = (14, 7, 4)[l1]
            if lod == 0: q = named(geo.lathe([(0.0, 0), (0.9, 0.05), (0.9, 7.5), (1.35, 8.2), (1.35, 11.0), (0.95, 11.8), (0.95, 18.0)], 8, 'warh'), 'ar.rktt', hf='rktt'); m.add(q.transform(rot('x', -90), (-24.5 + k * 8, 29.9, 4.6)))
            pr = [(0.95, 17.6), (1.5, 18.6), (3.25, 22.2), (3.4, 23.6), (3.2, 24.6), (1.1, 31.6), (0.55, 32.0), (0.5, 34.0), (0, 34.05)] if lod == 0 else ([(0.9, 0), (0.95, 17.6), (3.4, 23.2), (1.0, 32), (0, 34)] if lod == 1 else [(1.0, 0), (1.2, 18), (3.3, 23.4), (0, 34)])
            m.add(named(geo.lathe(pr, n, 'warh'), 'ar.rkt' if lod == 0 else 'ar.rktf', hf='rkt' if lod == 0 else None).transform(rot('x', -90), (-24.5 + k * 8, 29.9, 4.6)))
    if lod < 3:
        for y in (34.5, 51.0): T((-29.0, y, 0.75), (-9.0, y, 0.75), 3.0, 'ar.dun', seed=48, t=1.5)
        if side == 't' and lod == 0:
            for x in (-28.4, -20.5, -12.6): m.add(timber((x, 34.5, 2.6), (x, 34.5, 1.4), 1.2, 'ar.peg', 0, seed=48)); m.add(timber((x, 51.0, 3.0), (x, 51.0, 1.4), 1.2, 'ar.peg', 0, seed=48))
    m.add(signboard('s_arms' if side == 'ct' else 's_vukhi', 40, 46, 60, 2, 1.4, (0.235, 0.245, 0.155) if side == 'ct' else (0.225, 0.105, 0.072), 'as' + side, min(lod, 1), seed=15, back=(1.8, -1.8), dens=1.1, fdens=0.8, keep=1.0).transform(None, (0, -16.05, 0)))
    if lod == 0:
        for x in (-18.1, 18.1): m.add(batten((x, -15.3, 42.5), (x, -15.3, 59), (0, 1, 0), 2.6, 1.3, 'wood', 'sp.batt', 0.2, seed=22))
    return m
K.HF.update(law=lambda u, v: 0.05 * bump(((v * 30.0) % 1.0) - 0.5, 0.3) * ((v < 0.10) | (v > 0.9)) + 0.10 * bump(v - 0.80, 0.006) + 0.10 * bump(v - 0.22, 0.006), rktt=lambda u, v: 0.07 * bump(((u * 6.0) % 1.0) - 0.5, 0.18) * (v > 0.06) * (v < 0.42), rkt=lambda u, v: 0.05 * bump(v - 0.32, 0.012) - 0.05 * bump(v - 0.39, 0.006))


def arms_rack_ct(lod=0): return K.fit0(arms_rack(lod, 'ct'), lod, (-30, -16.9, 0), (33.6, 56, 60))
def arms_rack_t(lod=0): return K.fit0(arms_rack(lod, 't'), lod, (-30, -16.9, 0), (33.6, 64, 60))
add('arms_rack_ct', arms_rack_ct, 4); add('arms_rack_t', arms_rack_t, 4)


# ---------------------------------------------------------------- trim sheets: tent canvas, corrugated steel
def _noise(h, w, fu, fv, o, seed):
    """periodic noise on an h x w sheet (tnoise is square)"""
    n = tnoise(max(h, w), fu, fv, o, seed); return n[::max(h, w) // h, ::max(h, w) // w][:h, :w]


CV_W, CV_H, EAVE = 128.0, 196.0, 60.0          # one repeat: 128 u along the tent; v from the ground (0) over the eave (60 u up) to the ridge (196)


def canvas_sheet(H_=2048, W_=1024):
    """general purpose tent, unrolled from the ground to the ridge: duck cloth in 42-inch widths joined by felled seams, eave tape with the
    tabs of the guys, a chafed ridge; red mud splashed up the wall, a drip line and mildew under the eave, sun on the roof, patches"""
    v, u = np.mgrid[0:H_, 0:W_]; x = (u + .5) / W_ * CV_W; z = (1 - (v + .5) / H_) * CV_H; q = [_noise(H_, W_, *a) for a in ((3, 5, 4, 1), (10, 14, 4, 2), (60, 90, 3, 3), (26, 3, 4, 4), (240, 24, 2, 5), (24, 360, 2, 6), (7, 2, 3, 7))]; big, mid, fine, run, warp, weft, fold = q
    roof = ss(EAVE - 1, EAVE + 1, z); w = 0.5 * warp + 0.5 * weft; col = H.mix(c3(0.285, 0.288, 0.190), c3(0.425, 0.415, 0.295), np.clip(0.30 + 0.17 * big + 0.09 * mid + 0.22 * roof * ss(EAVE, 150, z), 0, 1)); col = col * (1 + 0.035 * w + 0.03 * fine)[..., None]
    sx = np.abs((x + 0.6 + CV_W / 6) % (CV_W / 3) - CV_W / 6); seam = bump(sx, 0.75, 0.35); st = (np.abs(sx - 0.45) < 0.09) * ((z * 2.2) % 1.0 < 0.6); pk = np.exp(-(sx / 2.6) ** 2) * np.sin(z * 1.35 + 2.2 * mid)                  # felled seams, stitching, pucker
    h = 0.10 * seam + 0.035 * pk + 0.10 * np.clip(fold, -2, 2) * (0.6 + 0.4 * roof) + 0.05 * mid + 0.010 * w; col = col * (1 - 0.16 * bump(sx - 0.95, 0.3) - 0.10 * st)[..., None]
    for c, hw in ((EAVE, 1.6), (CV_H - 3.0, 2.6), (1.3, 1.2)): b = bump(z - c, hw, 0.25); h = h + 0.10 * b; col = col * (1 - 0.13 * bump(np.abs(z - c) - hw, 0.35))[..., None]; col = H.mix(col, col * 1.10, b)       # eave tape, ridge cap, sod-cloth hem
    tx = np.abs((x + 0.6) % (CV_W / 3) - CV_W / 6); tab = np.maximum(tx - 1.7, np.abs(z - EAVE - 3.0) - 3.8); h = h + 0.12 * ss(0.15, -0.15, tab); col = col * (1 - 0.22 * bump(tab, 0.25))[..., None]; e = np.hypot(tx, z - EAVE - 1.0); col = H.mix(col, c3(0.33, 0.28, 0.16), ss(0.62, 0.5, e)); col = H.mix(col, c3(0.05, 0.05, 0.04), ss(0.32, 0.24, e))     # webbing tab, grommet
    for px, pz, pw, ph, a in ((24, 104, 7.5, 5.5, 8), (72, 31, 5.5, 5, 4)):                                                    # sewn patches of newer cloth
        ca, sa = np.cos(np.radians(a)), np.sin(np.radians(a)); X, Z = (x - px) * ca + (z - pz) * sa, -(x - px) * sa + (z - pz) * ca; d = np.maximum(np.abs(X) - pw, np.abs(Z) - ph); k = ss(0.15, -0.15, d); col = H.mix(col, c3(0.265, 0.275, 0.175) * (1 + 0.05 * w)[..., None], k * 0.8); h = h + 0.09 * k; col = H.mix(col, c3(0.42, 0.41, 0.30), 0.6 * (np.abs(d + 0.6) < 0.10) * (((X + Z) * 1.7) % 1.0 < 0.6))
    rn = ss(0.4, 1.9, run); col = H.mix(col, col * c3(0.62, 0.60, 0.50), rn * (0.30 + 0.25 * ss(40, 0, np.abs(z - EAVE)) * (1 - roof)))                                    # rain runs, mildew under the eave
    mil = ss(0.2, 2.4, mid + 0.7 * fine) * (0.75 * ss(26, 0, np.abs(z - EAVE + 8)) + 0.25 * roof); col = H.mix(col, c3(0.105, 0.115, 0.075), mil * 0.60); col = H.mix(col, H.MOSS_LT * 0.9, ss(0.6, 2.0, big + 0.4 * mid) * roof * 0.16)
    mud = np.clip(1.15 - (z + 5.0 * mid + 2.0 * fine) / 24.0, 0, 1) ** 1.4; spl = ss(1.1, 1.9, fine + 0.3 * mid) * ss(44, 6, z); mk = np.clip(mud + 0.5 * spl, 0, 1) * 0.85; col = H.mix(col, H.mix(H.DUST, H.MUD, ss(16, 3, z)), mk); col = H.mix(col, H.DUST, 0.16 * roof * ss(0.2, 1.6, big))
    ch = ss(CV_H - 10, CV_H, z) * ss(0.2, 1.4, fine + 0.5 * mid); col = H.mix(col, c3(0.50, 0.48, 0.36), ch * 0.4); ao = np.clip(1 - 0.30 * np.exp(-z / 4.0) - 0.35 * np.exp(-np.clip(EAVE - z, 0, 99) / 5.0) * (z < EAVE) - 0.2 * bump(sx - 0.95, 0.4), 0.3, 1)
    return dict(color=np.clip(col * (0.85 + 0.15 * ao)[..., None], 0, 1), rough=np.clip(0.90 + 0.02 * fine + 0.04 * mk, 0, 1), height=ndimage.gaussian_filter(h, 0.8, mode='wrap'), ao=ao, d=W_ / CV_W, strength=1.15)
K.tile('tv_canvas', canvas_sheet)


CR_W, CR_H = 96.0, 84.0                        # one repeat of the box's skin: 96 u along, its full height up


def corr_sheet(N=1024):
    """skin of a steel shipping box (the corrugation itself is geometry; the sheet carries the lap welds, dents, rust and grime that follow it).
    Rust starts where paint breaks: on the folds, at the lap welds, along the bottom rail and under the roof edge; each spot has a dark
    pitted middle, a soft brown rim and a run below it"""
    v, u = np.mgrid[0:N, 0:N]; x = (u + .5) / N * CR_W; z = (1 - (v + .5) / N) * CR_H; big, mid, fine, run, r2, grit = [tnoise(N, *a) for a in ((3, 3, 5, 31), (11, 11, 4, 32), (48, 48, 3, 33), (34, 2, 4, 34), (90, 5, 3, 35), (150, 150, 2, 36))]; ph = (x / 6.0) % 1.0
    col = H.mix(OD, OD_LT * 1.02, np.clip(0.40 + 0.24 * big + 0.10 * mid + 0.15 * z / CR_H, 0, 1)) * (1 + 0.03 * fine)[..., None]; col = H.mix(col, col * c3(0.84, 0.78, 0.70), 0.5 * ss(0.3, 1.6, mid + 0.4 * r2)); h = 0.05 * mid - 0.35 * np.clip(big - 1.0, 0, 1.2); edge = np.minimum.reduce([np.abs(ph - c) for c in (0.17, 0.33, 0.67, 0.83)]) * 6.0
    lap = bump(np.abs((x % 48.0) - 1.0), 0.5); h = h + 0.10 * lap; k = ss(CR_H * 0.55, CR_H, z + 9 * mid); streak = ss(0.6, 2.0, run + 0.35 * r2); foot = ss(16, 1, z + 5 * mid + 3 * fine); top = ss(CR_H - 5, CR_H, z + 2 * fine)
    s = 0.62 * mid + 0.42 * fine + 0.10 * grit + 0.62 * np.exp(-(edge / 0.40) ** 2) + 0.95 * foot + 0.45 * top + 0.35 * np.exp(-(np.abs((x % 48.0) - 1.0) / 1.2) ** 2) + 0.25 * big; s = 0.42 * s + 0.62 * ndimage.gaussian_filter(s, 0.45 * N / CR_W, mode='wrap') + 0.10 * grit + 0.10 * fine; core = ss(1.20, 2.35, s); rim = ss(0.55, 1.65, s) ** 1.6          # no hard edge: paint - brown bloom - scale over most of a unit
    seed = ndimage.gaussian_filter(core, 1.0, mode='wrap'); fall = np.zeros_like(seed); acc = np.zeros(N)                                      # what each spot lets run down the sheet, dying out over a hand's width
    for i in range(N): acc = np.maximum(acc * (1 - 1.0 / (N / CR_H * 17.0)), seed[i] * (0.35 + 0.65 * ss(-0.4, 1.2, r2[i]))); fall[i] = acc
    fall = ndimage.gaussian_filter(fall, (3.0, 1.6), mode='wrap') * ss(-0.6, 1.0, r2 + 0.6 * run)
    col = H.mix(col, c3(0.250, 0.182, 0.120), np.clip(0.30 * streak * (0.3 + 0.7 * k) + 0.80 * fall + 0.35 * foot * ss(-0.5, 1.2, mid), 0, 0.8)); col = H.mix(col, c3(0.205, 0.150, 0.105), rim * 0.70); col = H.mix(col, H.mix(c3(0.118, 0.092, 0.076), c3(0.212, 0.154, 0.113), ss(-1.2, 1.4, fine + 0.7 * grit)), core * 0.90); col = H.mix(col, c3(0.088, 0.068, 0.056), 0.50 * ss(1.85, 2.90, s))
    mud = np.clip(1.1 - (z + 4 * mid) / 13.0, 0, 1) ** 1.3 * 0.65; col = H.mix(col, H.mix(H.DUST, H.MUD, 0.5), mud); col = col * (1 - 0.16 * ss(0.6, 1.9, r2) * k)[..., None]
    ao = np.clip(1 - 0.30 * ss(0.36, 0.46, ph) * ss(0.64, 0.54, ph) - 0.3 * np.exp(-z / 3.0) - 0.3 * np.exp(-(CR_H - z) / 3.0), 0.3, 1); return dict(color=np.clip(col * (0.8 + 0.2 * ao)[..., None], 0, 1), rough=np.clip(0.62 + 0.03 * fine + 0.2 * mud + 0.10 * streak + 0.22 * core, 0, 1), height=h - 0.03 * rim - 0.02 * core * (1 + grit), ao=ao, d=N / CR_W)
K.tile('tv_corr', corr_sheet)


def tgrid(P, key, T, out=None, smooth=False):
    """grid P (nu+1, nv+1, 3) on a tiling sheet with texture coordinates T of the same shape; out: which side is outside"""
    P = np.asarray(P, float); m = geo.surface(P, '~' + key, frame()); m.T = np.asarray(T, float).reshape(-1, 2)
    if out is not None and (m.face_normals() @ np.asarray(out, float)).sum() < 0: m.F = m.F[:, ::-1]
    m.recompute_normals(angle=179 if smooth else 30); return m


# ---------------------------------------------------------------- steel shipping box
def corr(p0, along, out, length, z0, z1, lod, up=(0, 0, 1), depth=1.3, x0=0.0, seed=0):
    """corrugated panel from p0 along `along`: 6 u pitch, flat - slope - flat - slope, `depth` deep inward from the outer face"""
    al, ou, up = (np.asarray(a, float) for a in (along, out, up)); n = int(round(length / 6.0)); xs, ds = [0.0], [0.0]
    if lod == 0:
        for k in range(n):
            for f, d in ((0.17, 0), (0.33, 1), (0.67, 1), (0.83, 0)): xs.append((k + f) * length / n); ds.append(d)
    xs.append(length); ds.append(0.0); xs = np.array(xs); ds = np.array(ds) * depth + (0.5 * depth if lod else 0); p0 = np.asarray(p0, float)
    P = np.stack([np.stack([p0 + al * x - ou * d + up * z for z in (z0, z1)]) for x, d in zip(xs, ds)]); T = np.stack([np.stack([[(x + x0) / CR_W + seed * 0.5, 1 - (z / CR_H)] for z in (z0, z1)]) for x in xs])
    return tgrid(P, 'tv_corr', T, ou)


H.STENCILS.update(cx1=H.stencil_img(['US ARMY', 'TRANSPORTATION CORPS'], 640, 176, color=WHT), cx2=H.stencil_img(['CT 1968', '0714'], 256, 144, color=WHT), cx3=H.stencil_img(['TARE', '1360 LB'], 256, 144, color=WHT))
def _door(u, v):
    """one door leaf (v up 71, u across 32): three pressed fields between its hinge stile and lock stile"""
    z, y = v * 71.0, np.abs(u - .5) * 32.0; h = 0 * z
    for a, b in ((4, 23), (26, 45), (48, 67)): d = np.maximum(y - 11.5, np.abs(z - (a + b) / 2) - (b - a) / 2); h = h + 0.45 * ss(0.5, -0.5, d)
    return h
K.HF['door'] = _door
def _a_door(u, v):
    """far LODs: hinge straps, bar guides and the lever as paint where their geometry is gone (u from the hinge side of the left leaf; the right one is mirrored by its chart name)"""
    y, z = u * 32.45 + 0.35, v * 71.0 + 9.4; s = 0 * u; g = 0 * u; k = 0 * u
    for c in (17.0, 42.0, 67.0): s = np.maximum(s, (np.abs(z - c) < 1.3) * (y > 26.0))
    for c in (5.0, 19.0):
        for q in (9.6, 30.0, 58.0, 79.6): g = np.maximum(g, (np.abs(z - q) < 1.1) * (np.abs(y - c) < 1.9))
    k = (np.abs(z - 40.7) < 0.8) * (y > 6.0) * (y < 19.0)
    return [(0.9 * s, (0.190, 0.172, 0.120), 0.3 * s), (0.9 * g, (0.255, 0.240, 0.165), 0.5 * g), (0.85 * k, (0.185, 0.165, 0.140), 0.3 * k)]
ART.update(doorL=_a_door, doorR=lambda u, v: _a_door(1 - u, v))


def conex(lod=0):
    """8 x 6 x 7 ft steel shipping box, doors on +x: folded corner posts and rails, corrugated sheet between them, two leaves with cam-lock
    bars, hinges, lifting eyes on the corners, runners with fork pockets below, a flat placard sheet for the markings"""
    m = geo.Mesh(); A = lambda x, n, **k: m.add(named(x, n, **k)); X0, X1, Y, Z0, Z1 = -47.6, 47.6, 37.0, 5.0, 83.0; r = 0.5 if lod == 0 else 0.0
    def bar(p0, p1, up, w, t, n, **k): b = batten(p0, p1, up, w, t, 'dirty', n if lod == 0 else n + 'f', r, dens=0.55, thin=0.6, caps=(k.pop('c0', True), k.pop('c1', True)), **k); m.add(b if lod == 0 else flat(b))
    for s in (-1, 1):
        for x in (X0 + 2.0, X1 - 2.0):                                          # corner posts: an angle, seen as two flats
            bar((x, s * (Y - 1.4), 3.0), (x, s * (Y - 1.4), Z1), (0, s, 0), 4.0, 1.8, 'cx.post', c0=False, c1=False)
        bar((X0 + 4.0, s * (Y - 2.6), Z1 - 2.2), (X1 - 4.0, s * (Y - 2.6), Z1 - 2.2), (0, s, 0), 4.4, 3.0, 'cx.rail'); bar((X0 + 4.0, s * (Y - 2.6), Z0 + 1.6), (X1 - 4.0, s * (Y - 2.6), Z0 + 1.6), (0, s, 0), 5.2, 3.0, 'cx.rail')
        al = (1, 0, 0) if s < 0 else (-1, 0, 0); m.add(corr((X0 + 4.0 if s < 0 else X1 - 4.0, s * (Y - 0.4), 0), al, (0, s, 0), X1 - X0 - 8.0, Z0 + 4.0, Z1 - 4.2, lod // 2, x0=0 if s < 0 else 48))
        if lod < 3: A(bevel_box(X0 + 1, s * 27 - 4, 0, X1 - 1, s * 27 + 4, 3.4, 0.4, 'dirty', skip=('+z', '-z')) if lod == 0 else batten((X0 + 1, s * 27, 3.4), (X1 - 1, s * 27, 3.4), (0, 0, -1), 8, 3.4, 'dirty', 'x', 0), 'cx.skid', dens=0.45)
    for y in np.array([-1, 1]) * (Y - 2.15): bar((X0 + 1.4, y, 3.0), (X0 + 1.4, y, Z1), (-1, 0, 0), 4.0, 1.8, 'cx.post', c0=False, c1=False); bar((X1 - 1.4, y, 3.0), (X1 - 1.4, y, Z1), (1, 0, 0), 4.0, 1.8, 'cx.post', c0=False, c1=False)
    for z, w in ((Z1 - 2.2, 4.4), (Z0 + 1.6, 5.2)): bar((X0 + 2.6, -Y + 4, z), (X0 + 2.6, Y - 4, z), (-1, 0, 0), w, 3.0, 'cx.rail2'); bar((X1 - 1.4, -Y + 4, z), (X1 - 1.4, Y - 4, z), (1, 0, 0), w, 1.8, 'cx.rail2')
    m.add(corr((X0 + 0.6 - 0.2, Y - 4.0, 0), (0, -1, 0), (-1, 0, 0), 2 * Y - 8.0, Z0 + 4.0, Z1 - 4.2, lod // 2, x0=30))
    A(geo.surface(np.array([[(x, y, 4.3) for y in (Y - 1, -Y + 1)] for x in (X0 + 1, X1 - 1)]), 'dirty', frame()), 'cx.floor', dens=0.12)
    m.add(corr((X0 + 0.4, 0, Z1 - 0.4), (1, 0, 0), (0, 0, 1), X1 - X0 - 0.8, -Y + 0.4, Y - 0.4, lod // 2, up=(0, 1, 0), depth=0.9, x0=11))
    q = m.FC == len(m.charts) - 1; i = np.unique(m.F[q]); m.T[i, 1] = 0.06 + 0.42 * (m.V[i, 1] + Y) / (2 * Y)                                                        # the roof borrows the sheet's upper half: no mud up there
    for s in (-1, 1):                                                          # door leaves
        y0, y1 = s * 0.35, s * (Y - 4.2); d = bevel_box(X1 - 2.6, y0, Z0 + 4.4, X1 - 0.6, y1, Z1 - 4.6, 0.35, 'dirty', skip=('-x', '-y', '+y') if lod else ('-x',)); named(d, 'cx.door', dens=0.6, thin=0.3)
        fc = [i for i in range(len(d.charts)) if abs(d.face_normals()[d.FC == i][:, 0]).sum() > 100][0]; d.charts[fc].update(name='cx.leaf%s%s' % ('L' if s > 0 else 'R', 'f' if lod else ''), hf='door', dens=0.95, st=[('cx2', (0.487, 0.71, 0.797, 0.81))] if s < 0 else [('cx3', (0.203, 0.71, 0.513, 0.81))])          # the words stand between the two bars, above the guides
        if lod: d.charts[fc]['art'] = 'doorL' if s > 0 else 'doorR'
        m.add(d)
        if lod < 3:
            for y in (5.0, 19.0): A(pole([(X1 + 0.7, s * y, Z0 + 2.4), (X1 + 0.7, s * y, Z1 - 2.6)], 0.85, 6 if lod == 0 else 3, 'steel', caps=(lod == 0, lod == 0)), 'cx.lock')
        if lod == 0:
            for y in (5.0, 19.0):
                for z in (Z0 + 3.0, 30.0, 58.0, Z1 - 3.4): A(batten((X1 - 0.7, s * y - 1.9, z), (X1 - 0.7, s * y + 1.9, z), (1, 0, 0), 2.2, 1.9, 'dirty', 'x', 0.3), 'cx.guide', dens=0.7)
            A(ribbon([(X1 + 1.0, s * 19.0, 41.0), (X1 + 1.7, s * 17.0, 41.0), (X1 + 1.7, s * 8.0, 41.0 - 0.6), (X1 + 1.1, s * 6.4, 41.0 - 0.6)], (0, 0, -s), 1.5, 0.45, 'steel', 'x'), 'cx.lever'); A(bevel_box(X1 - 0.6, s * 7.4 - 1.2, 38.8, X1 + 1.2, s * 7.4 + 1.2, 42.2, 0.25, 'steel', skip=('-x',)), 'cx.hasp')
            for z in (17.0, 42.0, 67.0): A(pole([(X1 - 0.1, s * (Y - 4.0), z - 3), (X1 - 0.1, s * (Y - 4.0), z + 3)], 0.8, 6, 'steel'), 'cx.hinge'); A(batten((X1 - 0.75, s * (Y - 4.0), z), (X1 - 0.75, s * (Y - 11.0), z), (1, 0, 0), 2.6, 0.55, 'dirty', 'x', 0.15), 'cx.strap', thin=0.6)
    if lod < 2:
        A(bevel_box(-30, -Y - 0.9, 46.5, 30, -Y + 0.9, 67.0, 0.25, 'dirty', skip=('+y',)), 'cx.plac', dens=0.7, thin=0.5)
        for c in m.charts:
            if c.get('name') == 'cx.plac.2': c.update(st=[('cx1', (0.05, 0.10, 0.95, 0.92))], st_t=1)
        for sx in (-1, 1):
            for sy in (-1, 1): A(pole([(sx * 45.4, sy * (Y - 3.4), Z1 - 0.6), (sx * 45.4, sy * (Y - 3.4), Z1 + 0.9), (sx * 43.6, sy * (Y - 3.4) , Z1 + 1.0), (sx * 42.6, sy * (Y - 3.4), Z1 - 0.6)], 0.5, 5 if lod == 0 else 3, 'steel', caps=(False, False)), 'cx.eye')
    else:                                                                       # the placard as a flat box front: the words stay to the last LOD
        q = strip([(0.9, 46.5), (-0.9, 46.5), (-0.9, 67.0), (0.9, 67.0)], -30, 30, 'dirty', 'cx.placf', dens=0.8, thin=1.0, st=[('cx1', (0.05, 0.17, 0.95, 0.84))]); q.V[:, 1] -= Y; m.add(q)
    return K.fit0(m, lod, (-48.0, -38.4, 0), (50.0, 37.4, 84.0))


# ---------------------------------------------------------------- latrine, antenna, wind sock
def screen(p0, along, L, z0, z1, nx, nz, lod, u0=0.0, bow=1.6, seed=1):
    """a canvas screen laced to poles: both faces, sagging between the ties, blown out a little low down; uses the wall part of the canvas sheet"""
    al = np.asarray(along, float); out = np.cross(al, [0, 0, 1.0]); p0 = np.asarray(p0, float); s = np.linspace(0, 1, nx + 1); t = np.linspace(0, 1, nz + 1); m = geo.Mesh(); S, T = np.meshgrid(s, t, indexing='ij'); half = np.abs(np.sin(2 * np.pi * S)) if nx > 4 else np.sin(np.pi * S)
    d = bow * half * (0.35 + np.sin(np.pi * T * 0.8)) + 0.7 * fbm(S * 5 + seed, T * 3, 0 * S, 2, seed=231) * (S * (1 - S) > 0); dz = -1.7 * half ** 0.8 * ss(0.5, 1.0, T) + 1.4 * half * ss(0.4, 0.0, T); P = p0 + S[..., None] * L * al + d[..., None] * out + np.stack([0 * S, 0 * S, z0 + T * (z1 - z0) + dz], -1); U = np.stack([S * L / CV_W + u0, 1 - (3.0 + T * (z1 - z0) * 0.80) / CV_H], -1)
    for k in (1, -1): q = tgrid(P + out * 0.12 * k, 'tv_canvas', U, out * k, True); m.add(q)
    return m
def _seat(u, v):
    """bench top 60 x 44: two sawn oval holes, plywood edge"""
    x, y = (u - .5) * 60.0, (v - .5) * 44.0; h = 0 * x
    for c in (-14.0, 14.0): d = np.hypot((x - c) / 5.2, y / 6.6); h = h - 1.2 * ss(1.02, 0.96, d) + 0.10 * bump(d - 1.12, 0.14)
    return h
K.HF['seat'] = _seat; K.HF['seat0'] = lambda u, v: 0.10 * bump(np.hypot(((u - .5) * 62.0 - 14.0) / 5.2, (v - .5) * 46.0 / 6.6) - 1.12, 0.14); K.HF['seatf'] = lambda u, v: np.where(u < 0.5, 0.45 * ss(1.0, 0.94, np.hypot((u * 60.0 - 16.0) / 8.3, (v - .5) * 44.0 / 9.3)), _seat(u, v))          # far: the shut lid is painted on, the open hole stays
def sooty(ctx):
    """what a burn-out leaves: wet black soot on the wall, a grey-white crust of ash with charred lumps in it"""
    a, b, c = H.n3(ctx, 0.35, 4, 227), H.n3(ctx, 1.3, 3, 228), H.n3(ctx, 0.8, 4, 229); up = ss(0.3, 0.8, ctx.N[:, 2]); col = H.mix(c3(0.030, 0.028, 0.026), c3(0.075, 0.068, 0.060), b); ash = H.mix(c3(0.150, 0.142, 0.132), c3(0.430, 0.415, 0.390), ss(0.40, 0.66, 0.6 * a + 0.4 * b)); ash = H.mix(ash, c3(0.025, 0.023, 0.022), ss(0.58, 0.72, c)); return dict(color=H.mix(col, ash, up) * (0.65 + 0.35 * ctx.ao)[:, None], rough=0.80 + 0.15 * up, metal=np.zeros(ctx.n), height=0.10 * b + 0.22 * up * (ss(0.50, 0.70, c) + 0.5 * a))
SH['sooty'] = sooty; DV = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(DP, axis=0), axis=1))]); DV = DV / DV[-1]; CUT = float(np.interp(17.0, [p[1] for p in DP[:13]], DV[:13]))          # the drum's chart coordinate at the cut
K.HF['drumcut'] = lambda u, v: _drum(u, v * CUT)
def plyedge(ctx):
    """the sawn edge of the board in the seat hole: five veneers, lit wood and darker glue lines, rubbed dirty at the top"""
    z = ctx.T[:, 1]; n = H.n3(ctx, 0.9, 4, 219); k = (z * 5.0) % 1.0; col = H.mix(c3(0.640, 0.530, 0.375), c3(0.375, 0.290, 0.195), (np.floor(z * 5.0) % 2) * 0.55 + 0.45 * bump(np.minimum(k, 1 - k), 0.14)); return dict(color=col * (0.70 + 0.45 * n)[:, None], rough=np.full(ctx.n, 0.88), metal=np.zeros(ctx.n), height=-0.03 * bump(np.minimum(k, 1 - k), 0.14), ao=np.maximum(ctx.ao, 0.8))
def pit(ctx):
    """what the seat hole shows below the board: brown for a hand's breadth, then nothing"""
    d = ss(33.0, 28.5, ctx.P[:, 2]); return dict(color=H.mix(c3(0.215, 0.172, 0.122), c3(0.012, 0.010, 0.008), d) * (0.8 + 0.4 * H.n3(ctx, 0.6, 3, 218))[:, None], rough=np.full(ctx.n, 0.95), metal=np.zeros(ctx.n), height=np.zeros(ctx.n))
SH['plyedge'] = plyedge; SH['pit'] = pit


def seat_hole(m, c, x0, a, b, n=16):
    """cut an oval hole (half axes a, b, round x0, 0) into the level top chart c of mesh m and line it: the board's edge, then a sleeve that goes dark"""
    zt = m.V[:, 2].max(); f = (m.FC == c) & (np.abs(m.V[m.F][..., 2] - zt) < 1e-6).all(1); assert f.sum() == 2; i = np.unique(m.F[f]); M = np.linalg.lstsq(np.column_stack([m.V[i, :2], np.ones(4)]), m.T[i], rcond=None)[0]; o = i[np.argsort(np.arctan2(m.V[i, 1], m.V[i, 0]))]          # corners from (-, -) round to (-, +)
    t = 2 * np.pi * np.arange(n) / n; h = np.stack([x0 + a * np.cos(t), b * np.sin(t), 0 * t + zt], 1); k0 = len(m.V); co = o[[2, 3, 0, 1]]; F = []; q = n // 4
    for k in range(n): F.append((k0 + k, co[k // q], k0 + (k + 1) % n))
    for j in range(4): F.append((k0 + (j * q + q) % n, co[j], co[(j + 1) % 4]))
    part = m.FP[f][0]; m.V = np.vstack([m.V, h]); m.N = np.vstack([m.N, np.tile([0, 0, 1.0], (n, 1))]); m.T = np.vstack([m.T, np.column_stack([h[:, :2], np.ones(n)]) @ M]); m.F = np.vstack([m.F[~f], F]); m.FC = np.concatenate([m.FC[~f], np.full(len(F), c)]); m.FP = np.concatenate([m.FP[~f], np.full(len(F), part)])
    g = m.F[-len(F):]; w = np.cross(m.V[g[:, 1]] - m.V[g[:, 0]], m.V[g[:, 2]] - m.V[g[:, 0]])[:, 2] < 0; g[w] = g[w][:, ::-1]
    for pr, mat, nm, d in (([(1.0, zt - 1.05), (1.0, zt)], 'plyedge', 'lt.edge', 1.3), ([(1.03, zt - 7.0), (1.03, zt - 1.0)], 'pit', 'lt.pit', 0.5)):
        r = geo.lathe(pr, n, mat); r.transform(np.diag([a, b, 1.0]), (x0, 0, 0)); r.F = r.F if (r.face_normals() * (np.array([x0, 0, 0]) - r.V[r.F].mean(1)))[:, :2].sum() > 0 else r.F[:, ::-1]; r.recompute_normals(angle=60); r.charts[0].update(w=2 * np.pi * (a + b) / 2, h=pr[1][1] - pr[0][1]); m.add(named(r, nm, dens=d))
    return m.add(named(geo.disk((x0, 0, zt - 6.9), np.stack([x0 + 1.03 * a * np.cos(t), 1.03 * b * np.sin(t), 0 * t + zt - 6.9], 1), (0, 0, 1), 'pit', frame()), 'lt.pitb', dens=0.2))


def drop(m, k):
    """leave out the faces k (they lie on something and nothing sees them)"""
    m.F, m.FC, m.FP = m.F[~k], m.FC[~k], m.FP[~k]; u, j = np.unique(m.F, return_inverse=True); m.V, m.N, m.T, m.F = m.V[u], m.N[u], m.T[u], j.reshape(-1, 3); return m


def plywood(ctx):
    """fir plywood: wide wavy rotary-cut figure along the sheet, grey with weather, scrubbed pale round the seats, black in the holes"""
    u, v = ctx.S[:, 0], ctx.S[:, 1]; q = ctx.chart * 5.7; w = fbm(u * 0.055 + q, v * 0.17, q, 3, seed=221); f = (v * 0.80 + w * 5.5) % 1.0; late = ss(0.45, 0.93, f) * (1 - ss(0.93, 1.0, f)); fib = fbm(u * 0.35 + q, v * 5.0, q, 3, seed=222); m, k = H.n3(ctx, 0.10, 4, 223), H.n3(ctx, 0.5, 4, 224); h = K.hf_of(ctx)
    z = ctx.P[:, 2]; d_ = np.clip(0.40 * ss(18, 0, z + 16 * (m - 0.5) + 6 * (k - 0.5)) * (np.abs(ctx.N[:, 2]) < 0.5) + 0.25 * ss(0.55, 0.78, H.n3(ctx, 0.2, 4, 226, sz=0.05)), 0, 0.6); wear = np.exp(-(np.min([np.abs(np.hypot((ctx.P[:, 0] - c) / 5.2, ctx.P[:, 1] / 6.6) - 1.5) for c in (-14.0, 14.0)], 0) / 0.5) ** 2) * (ctx.N[:, 2] > 0.5) * (z > 30)
    col = H.mix(c3(0.420, 0.350, 0.255), c3(0.385, 0.358, 0.310), ss(0.25, 0.65, m)) * (1 - 0.14 * late + 0.08 * fib)[:, None]; col = H.mix(col, c3(0.175, 0.150, 0.115), d_ + 0.25 * ss(0.55, 0.8, k) + 0.6 * ctx.cav * (1 - ctx.edge)); col = H.mix(col, c3(0.27, 0.225, 0.165), 0.45 * wear * ss(0.3, 0.6, k)); col = H.mix(col, col * 1.22, 0.6 * ctx.edge)
    ck = ss(0.92, 0.98, ridged(u * 0.03 + q, v * 0.9, q, 3, seed=225)); col = col * (1 - 0.45 * ck)[:, None]; col, ro, d = H.weather_low(ctx, col, np.full(ctx.n, 0.86), 6.0, 0.6, 0.7); b = h < -0.6; col[b] = c3(0.020, 0.016, 0.012)
    return dict(color=np.clip(col * (0.62 + 0.38 * ctx.ao)[:, None], 0, 1), rough=ro, metal=np.zeros(ctx.n), height=h - 0.02 * late + 0.012 * fib - 0.06 * ck)
SH['ply'] = plywood; SH['orange'] = lambda ctx: cloth(ctx, base=c3(0.455, 0.215, 0.105), light=c3(0.625, 0.405, 0.255), mud=0.1)


def latrine(lod=0):
    """two-hole burn-out latrine: a plywood bench with a hinged trap behind, screens of tent cloth laced to four poles with a lashed top rail,
    and a cut-down fuel drum with rebar handles waiting its turn"""
    m = geo.Mesh(); A = lambda x, n, **k: m.add(named(x, n, **k)); r = 0.35
    b = bevel_box(-30, -22, 0.0, 30, 22, 33.0, r, 'ply', skip=('+z', '-z')) if lod == 0 else bevel_box(-30, -22, 0.0, 30, 22, 34.0, 0.05, 'ply', skip=('-z',)); named(b, 'lt.box' if lod == 0 else 'lt.boxf', dens=0.42 if lod == 0 else 0.7)
    if lod:
        b.charts[-1].update(name='lt.topf', hf='seatf', dens=0.6); m.add(b)
        if lod < 3: ring = [(14 + 8.3 * np.cos(q), 12.7 + 9.3 * np.sin(q) * 0.292, 43.8 + 9.3 * np.sin(q) * 0.956) for q in np.linspace(0, 2 * np.pi, 8, endpoint=False)]; [A(geo.disk(np.array([14, 12.7 + 0.4 * k, 43.8]), np.array(ring) + [0, 0.4 * k, 0], (0, k * 0.956, -k * 0.292), 'ply', frame()), 'lt.lidf', dens=1.2) for k in (-1, 1)]
    else:
        m.add(b); t = bevel_box(-31, -23, 33.0, 31, 23, 34.0, 0.25, 'ply', skip=('-z',)); named(t, 'lt.top', dens=0.5); t.charts[-1].update(hf='seat0', dens=0.62); seat_hole(t, len(t.charts) - 1, 14.0, 5.2, 6.6); m.add(t)
        for x, a in ((14, 1), (-14, 0)):                                       # lids on two strap hinges: one open, leaning on the stop rail behind, one shut
            l = slab(np.stack([8.3 * np.cos(q := np.linspace(0, 2 * np.pi, 12, endpoint=False)), 9.3 * np.sin(q)], 1), 0.8, 'ply', 'lt.lid', 0.2, dens=0.7); l.transform(rot('x', 90 if not a else -17), (x, 0 if not a else 12.7, 34.5 if not a else 43.8)); m.add(l if a else drop(l, l.face_normals()[:, 2] < -1e-3 * np.linalg.norm(l.face_normals(), axis=1)))
            for k in (-4.2, 4.2): A(ribbon([(x + k, 13.2, 34.0), (x + k, 10.4, 34.05), (x + k, 9.2, 34.9), (x + k, 5.0, 34.9)] if not a else [(x + k, 14.0, 34.0), (x + k, 11.0, 34.1), (x + k, 11.0 + 0.292 * 1.4, 35.9), (x + k, 11.0 + 0.292 * 6.0, 40.4)], (1, 0, 0), 1.3, 0.16, 'steel', 'x'), 'lt.strap', dens=0.7)
        for x in (-28.3, 28.3):
            for y in (-22.0, 22.0): m.add(batten((x, y, 0), (x, y, 33), (0, np.sign(y), 0), 3.4, 1.2, 'wood', 'lt.frame', 0.2, seed=51))
        for s in (-1, 1): m.add(batten((s * 30.0, -21, 3.0), (s * 30.0, 21, 3.0), (s, 0, 0), 3.4, 1.2, 'wood', 'lt.frame', 0.2, seed=51))
    if lod < 3:
        m.add(batten((-28, 15.4, 45.5), (28, 15.4, 45.5), (0, -1, 0), 3.0, 1.2, 'wood', 'lt.stop' if lod == 0 else 'lt.stopf', 0.15 if lod == 0 else 0, seed=52, back=True, dens=0.7))
        for x in (-26.0, 0.0, 26.0): m.add(batten((x, 15.4, 34.0), (x, 15.4, 47.4), (0, 1, 0), 3.0, 1.2, 'wood', 'lt.stopp', 0, seed=53, back=True, dens=0.7))
    for sx in (-1, 1):
        for sy in (-1, 1):
            x, y = sx * 43.8, sy * 40.0; p = [(x, y, 0), (x + 0.3 * sy, y - 0.3 * sx, 45), (x, y, 90 - (0 if sx < 0 else 1.2))]; A(pole(p if lod == 0 else [p[0], p[2]], 1.6, (7, 4, 3, 3)[lod], 'wood', caps=(False, lod < 2)), 'lt.pole', dens=0.7)
            if lod == 0: A(K.lashing((x, y, 86.4), (0, 0, 1), 1.75, 3, 0.8, 'rope', sides=5), 'lt.lash')
    nx, nz = ((8, 4), (4, 2), (2, 1), (1, 1))[lod]
    for p0, al, L, u0 in (((-43.8, -40, 0), (1, 0, 0), 87.6, 0.0), ((43.8, 40, 0), (-1, 0, 0), 87.6, 0.4), ((-43.8, 40, 0), (0, -1, 0), 80.0, 0.7)):
        al = np.array(al, float); m.add(screen(p0, al, L, 20, 86.6, nx, nz, lod, u0, seed=u0 * 9 + 1)); q = np.asarray(p0) + [0, 0, 87.2]
        if lod < 3: A(pole([q - al * 1.5 * (lod == 0), q + al * L / 2 - [0, 0, 0.8], q + al * (L + 1.5 * (lod == 0))] if lod == 0 else [q, q + al * L], 0.75, 5 if lod == 0 else 3, 'wood', caps=(False, False)), 'lt.rail')
    n = (21, 12, 8, 6)[lod]; d = drum(min(lod, 2), 'rust', n, bungs=0); k = np.array(['.top' in c['name'] for c in d.charts])[d.FC]; d.F, d.FC, d.FP = d.F[~k], d.FC[~k], d.FP[~k]; d.charts = d.charts[:1]          # the cut-down drum: burnt grey outside, open, ash inside
    d.V[:, 2] = np.minimum(d.V[:, 2], 17.0); T = d.V[d.F]; big = (np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) > 1e-3) & (T[..., 2].min(1) < 16.99); d.F, d.FC, d.FP = d.F[big], d.FC[big], d.FP[big]; d.T[:, 1] = np.interp(d.V[:, 2], [p[1] for p in DP[:13]], DV[:13]) / CUT
    for c in d.charts: c.update(name='lt.drum', mat='burnt', hf='drumcut', h=c['h'] * CUT, dens=0.6)
    if lod < 3:
        i = geo.lathe([(11.5, 17.0), (11.2, 9.4), (7.6, 9.9), (3.6, 8.2), (0, 9.4)] if lod == 0 else [(11.5, 17.0), (11.2, 9.0), (0, 8.8)], n, 'sooty'); i.F = i.F[:, ::-1] if (i.face_normals() * (np.array([0, 0, 14.0]) - i.V[i.F].mean(1))).sum() < 0 else i.F
        if lod == 0: q = np.hypot(i.V[:, 0], i.V[:, 1]); i.V[:, 2] += 2.4 * fbm(i.V[:, 0] * 0.22, i.V[:, 1] * 0.22, 0 * q, 2, seed=232) * (q < 9) * (q > 0.1)
        i.recompute_normals(angle=60); d.add(named(i, 'lt.ash', dens=0.5))
        if lod == 0: [d.add(named(pole([(s * 11.4, -3.2, 13.0), (s * 12.1, -3.2, 14.0), (s * 12.1, 3.2, 14.0), (s * 11.4, 3.2, 13.0)], 0.38, 4, 'steel', caps=(False, False)), 'lt.reb')) for s in (-1, 1)]
    else: d.add(named(geo.disk((0, 0, 16.5), [(11.5 * np.cos(a), 11.5 * np.sin(a), 17.0) for a in np.linspace(0, 2 * np.pi, n, endpoint=False)], (0, 0, 1), 'black', frame()), 'lt.ashf'))
    m.add(d.transform(None, (60, 0, 0))); used = np.unique(m.F); re = np.full(len(m.V), -1); re[used] = np.arange(len(used)); m.V, m.N, m.T, m.F = m.V[used], m.N[used], m.T[used], re[m.F]
    return K.fit0(m, lod, (-45.4, -41.6, 0), (72.2, 41.6, 90))


def antenna_mast(lod=0):
    """ground-plane antenna on a sectional mast: swaged tube sections, a guy ring at 252 u and one half way, stakes with their pickets,
    three drooping ground elements and the radiator on the insulator head, coax taped down the mast"""
    m = geo.Mesh(); A = lambda x, n, **k: m.add(named(x, n, **k)); HT = 420.0; n = (6, 4, 3, 3)[lod]
    pts, rr = [(0, 0, 2.0)], [1.75]
    if lod == 0:
        for c in (58, 118, 178, 238, 298, 358): pts += [(0, 0, c - 3), (0, 0, c - 2.7), (0, 0, c + 3)]; rr += [1.75, 2.2, 1.75]
    pts.append((0, 0, HT)); rr.append(1.7); A(pole(pts, None, n, 'mast', rr=rr, caps=(False, lod < 2)), 'an.mast', dens=0.4)
    A(bevel_box(-4, -4, 0, 4, 4, 1.4, 0.3, 'mast', skip=('-z',)) if lod == 0 else bevel_box(-4, -4, 0, 4, 4, 3, 0.1, 'mast', skip=('-z',)), 'an.base')
    if lod == 0: A(geo.lathe([(3.0, 1.4), (2.4, 3.0), (2.3, 6.0), (1.8, 6.2)], 8, 'mast'), 'an.sock'); A(pole([(1.8, 0.7, 418), (1.85, 0.9, 190), (1.9, 0.9, 14), (4.6, 1.9, 1.75), (7.0, 4.0, 0.42), (15.0, 9.5, 0.42), (25.0, 9.0, 0.42)], 0.42, 4, 'black', caps=(False, True)), 'an.coax', dens=0.25); A(geo.lathe([(1.7, 417), (2.7, 418), (2.9, 421), (2.0, 423), (1.5, 424), (1.4, 429), (0.8, 430)], 5, 'black'), 'an.head')
    for g, zz in ((0, HT * 0.6), (1, HT * 0.32)):
        if lod < 2: A(geo.lathe([(1.7, zz - 1.0), (3.2, zz - 0.5), (3.2, zz + 0.5), (1.7, zz + 1.0)] if lod == 0 else [(1.7, zz - 0.8), (3.2, zz), (1.7, zz + 0.8)], 6 if lod == 0 else 3, 'mast'), 'an.ring')
        for k in range(3):
            if g and lod > 2: continue
            a = np.radians(120 * k + 30); e = np.array([150 * np.cos(a), 150 * np.sin(a), 6.0]); c = np.array([2.8 * np.cos(a), 2.8 * np.sin(a), zz]); t = np.linspace(0, 1, 4 if lod == 0 else 2); p = c + t[:, None] * (e - c) - np.stack([0 * t, 0 * t, (3.5 if g else 5.0) * np.sin(np.pi * t)], 1); A(pole(p, 0.30 if lod == 0 else 0.4, 3, 'rope', caps=(False, False)), 'an.guy', dens=0.35)
            if lod == 0: w = (e - c) / np.linalg.norm(e - c); A(geo.lathe([(0.0, -0.9), (0.62, 0.2), (0.0, 2.2)], 4, 'rope').transform(geo.look_frame(w) @ rot('y', 90), c + w * 0.9), 'an.knot')
            if g: continue
            q = np.array([np.cos(a), np.sin(a), 0]); A(pole([e * [1, 1, 0] + [0, 0, -2], e * [1, 1, 0] + q * 0.4 + [0, 0, 10]], 1.1 if lod < 2 else 1.3, 5 if lod == 0 else 3, 'steel', caps=(False, lod == 0)), 'an.stake')
            if lod == 0: A(named(geo.tube([e + q * 0.25 + [0, 0, -0.9], e + q * 0.25 + [0, 0, 1.0]], 1.42, sides=5, mat='rope', part=frame(o=e), caps=False), 'an.lash', turns=2), 'an.lash', turns=2)          # two turns of the guys round the stake
            if lod == 0: A(pole([c + 0.90 * (e - c) - [0, 0, 1.5], c + 0.925 * (e - c) - [0, 0, 1.2]], 0.7, 4, 'wood'), 'an.slip')
    for k in range(3):
        a = np.radians(120 * k + 30); q = np.array([np.cos(a), np.sin(a), 0]); A(pole([q * 2.0 + [0, 0, HT + 0.5], q * 24 + [0, 0, HT - 10], q * 60 + [0, 0, HT - 31]] if lod == 0 else [[0, 0, HT], q * 60 + [0, 0, HT - 31]], None, (4, 3, 3, 3)[lod], 'mast', rr=[0.7, 0.55, 0.32] if lod == 0 else [0.75, 0.5]), 'an.elem')
        if lod == 0: A(geo.lathe([(0.85, -1), (0.85, 1)], 5, 'mast').transform(geo.look_frame(q * 36 - [0, 0, 21]) @ rot('y', 90), q * 24 + [0, 0, HT - 10]), 'an.join')
    A(pole([(0, 0, HT + 8), (0, 0, HT + 36), (0, 0, HT + 70)] if lod == 0 else [(0, 0, HT), (0, 0, HT + 70)], None, (5, 3, 3, 3)[lod], 'mast', rr=[0.65, 0.5, 0.28] if lod == 0 else [0.7, 0.45]), 'an.rad')
    return K.fit0(m, lod, (-131.1, -151.4, -2), (131.1, 76.4, 490))
SH['mast'] = lambda ctx: odp(ctx, chip=0.5, mud=7.0, rusty=0.35)


K.HF['sock'] = lambda u, v: 0.8 * folds(u * 38.0, v * 64.0, 3.3, 0.4, 0.22) + 0.35 * np.sin(u * 2 * np.pi * 7 + 5 * v) * ss(0.15, 0.6, v) + 0.12 * bump(v - 0.03, 0.03)
GEAR['sock'] = lambda u, v: [((np.abs(v - 0.36) < 0.10) * 0.9 + (np.abs(v - 0.80) < 0.10) * 0.9, (0.60, 0.565, 0.470), 0 * u), (0.45 * ss(0.52, 0.75, fbm(u * 4.0, v * 7.0, 0 * u, 3, seed=239) * 0.5 + 0.5 + 0.18 * (v > 0.9)), (0.31, 0.24, 0.16), 0 * u), (0.6 * (np.abs(v - 0.055) < 0.006), (0.3, 0.15, 0.06), 0 * u)]


SOCK = np.array([(-1.0, -0.4, 127.6, 6.9, 1, 1, 1), (-8, -2.9, 127.4, 6.75, 1, 1, .97), (-16, -5.9, 126.6, 6.45, 1, .97, .90), (-25, -9.4, 125.0, 6.1, 1.02, .92, .72), (-34, -13.0, 122.3, 5.6, 1.06, .84, .50), (-42, -16.5, 118.4, 5.1, 1.10, .74, .38),
                 (-49.4, -19.7, 112.8, 4.6, 1.12, .66, .36), (-55.2, -22.2, 105.4, 4.2, 1.10, .58, .40), (-58.6, -23.8, 97.0, 3.9, 1.12, .46, .36)])          # centre, radius, width, height over and under the centre line


def windsock(lod=0):
    """landing-zone wind sock: a steel pipe in a poured collar, a swivelling throat hoop with its spider; the wind fills the throat of the
    bleached sock, the lower half hangs in and the tail drops flat"""
    m = geo.Mesh(); A = lambda x, n, **k: m.add(named(x, n, **k)); n = (14, 8, 6)[lod]
    A(pole([(0, 0, 0), (0, 0, 64), (0, 0, 64.6), (0, 0, 68), (0, 0, 68.6), (0, 0, 131)] if lod == 0 else [(0, 0, 0), (0, 0, 131)], None, (8, 5, 3)[lod], 'mast', rr=[1.9, 1.9, 2.3, 2.3, 1.6, 1.5] if lod == 0 else [1.8, 1.6]), 'ws.pole', dens=0.5); A(geo.lathe([(6.0, 0), (5.8, 4.7), (5.3, 5.5), (1.6, 6.0)] if lod == 0 else [(6.0, 0), (5.4, 5.6), (0, 6.0)], (14, 7, 4)[lod], 'conc'), 'ws.foot', dens=1.4)
    def skin(js, k, off=0.0):
        """the sock through stations js with k sides, off = moved inward"""
        r = SOCK[js]; C = r[:, :3]; T = np.gradient(C, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True); S = np.cross(T, [0, 0, 1.0]); S /= np.linalg.norm(S, axis=1, keepdims=True); U = np.cross(S, T); a = np.linspace(0, 2 * np.pi, k + 1) + np.pi / 2; c, s = np.cos(a), np.sin(a); v = np.array(js) / 8.0; P = np.zeros((k + 1, len(js), 3)); g = np.linspace(0, 1, k + 1)
        for j, q in enumerate(r):
            d = (K.HF['sock'](g, 0 * g + v[j]) - 0.4) * 1.0 * (js[j] > 0) * (1 if not off else 0.5) - off * (js[j] > 0); P[:, j] = C[j] + (S[j] * (q[4] * c)[:, None] + U[j] * (np.where(s > 0, q[5], q[6]) * s)[:, None]) * (q[3] + d)[:, None]
            if js[j] == 8 and lod == 0: P[:, j] += T[j] * (1.5 * fbm(g * 9.0, 0 * g + 3, 0 * g, 2, seed=233) + 0.6 * np.sin(g * 44.0))[:, None]                          # the frayed end
        P[-1] = P[0]; x = geo.surface(P, 'orange', frame()); x.T[:, 1] = np.tile(v, k + 1); x.charts[0].update(w=34.0, h=70.0)
        if (x.face_normals() * (x.V[x.F].mean(1) - np.repeat(C[None], k + 1, 0).reshape(-1, 3)[x.F].mean(1))).sum() < 0: x.F = x.F[:, ::-1]
        return x.recompute_normals(angle=179), S, U
    js = list(range(9)) if lod == 0 else ([0, 2, 4, 6, 8] if lod == 1 else [0, 3, 6, 8]); s, S, U = skin(js, n); A(s, 'ws.sock', hf='sock', gear='sock')
    for q, k, o in ((js[:2], n, 1.5), (js[1:], n // 2, 0.75)) if lod == 0 else ((js, n, 0.75),):                  # the inside: full sides at the mouth, half of them deeper in
        g, _, _ = skin(q, k, o); g.F = g.F[:, ::-1]; g.N = -g.N; A(g, 'ws.sockin%d' % (len(q) > 2), gear='sock', dens=0.45)
    if lod < 2:
        a = np.linspace(0, 2 * np.pi, n + 1) + np.pi / 2; hoop = SOCK[0, :3] + 7.0 * (np.cos(a)[:, None] * S[0] + np.sin(a)[:, None] * U[0]); m.add(loop(hoop, 0.32, 3, 'steel', 'ws.hoop'))
        if lod == 0:
            for k in (0, 4, 7, 10): A(pole([(0, 0, 127.6), hoop[k]], 0.25, 3, 'steel', caps=(False, False)), 'ws.spoke')
            A(geo.lathe([(1.5, 125.5), (2.4, 125.8), (2.4, 129.6), (1.4, 130.2)], 8, 'steel'), 'ws.swiv')
    return K.fit0(m, lod, (-61.8, -27.6, 0), (6.0, 6.6, 134.6))


def concrete(ctx):
    """site-mixed concrete cast in a cut-down can: grey, the lift line of the second pour, air holes, sand where the skin is gone, red mud and
    a little algae at the foot"""
    z = ctx.P[:, 2]; a, b, f, p = H.n3(ctx, 0.25, 4, 234), H.n3(ctx, 0.9, 4, 235), H.n3(ctx, 3.0, 3, 236), H.n3(ctx, 1.9, 2, 237); line = np.exp(-((z - 2.9 - 0.8 * (a - 0.5)) / 0.16) ** 2) * (ctx.N[:, 2] < 0.6); hole = ss(0.70, 0.78, p); rough = ss(0.56, 0.68, b)
    col = H.mix(c3(0.365, 0.355, 0.330), c3(0.455, 0.445, 0.415), a) * (0.92 + 0.16 * f)[:, None]; col = H.mix(col, c3(0.375, 0.335, 0.270), 0.55 * rough); col = col * (1 - 0.45 * line - 0.5 * hole)[:, None]; col = H.mix(col, col * 1.2, 0.5 * ctx.edge); col = H.mix(col, H.MOSS, 0.35 * ss(0.55, 0.75, H.n3(ctx, 0.5, 4, 238)) * ss(4.5, 0.5, z)); col = H.mix(col, H.RUST * 0.8, 0.5 * ss(2.9, 1.8, np.hypot(ctx.P[:, 0], ctx.P[:, 1])))
    col, ro, d = H.weather_low(ctx, col, np.full(ctx.n, 0.90), 3.4, 0.85, 0.7); return dict(color=np.clip(col * (0.65 + 0.35 * ctx.ao)[:, None], 0, 1), rough=ro, metal=np.zeros(ctx.n), height=0.05 * f - 0.10 * line - 0.12 * hole - 0.06 * rough)
SH['conc'] = concrete


for n_, f_, l_ in (('conex', conex, 4), ('latrine', latrine, 4), ('antenna_mast', antenna_mast, 4), ('windsock', windsock, 3)): add(n_, f_, l_)


# ---------------------------------------------------------------- general purpose tent
TL, TW, TH, TE = 160.0, 100.0, 150.0, EAVE          # half length, half width, ridge, eave
BAY = CV_W / 3; TAB0 = -3.5 * BAY; TU = lambda x: (x - TAB0 + BAY / 2 - 0.6) / CV_W       # guy tabs of the canvas sheet sit at TAB0 + k * BAY
SLOPE = float(np.hypot(TW, TH - TE))
def _roof(x, t):
    """height and half width of the roof at x, t from eave (0) to ridge (1): slack between the three ridge poles, scalloped between the guys"""
    r = np.sin(np.pi * np.clip(((x + 156.0) % 156.0) / 156.0, 0, 1)) * (np.abs(x) < 156); b = np.sin(np.pi * ((x - TAB0) % BAY) / BAY) ** 2; c = np.sin(np.pi * t)
    z = TE + (TH - TE) * t - 3.4 * r * t ** 2 - (1.6 + 1.5 * b) * c - 2.4 * b * (1 - t) ** 4 + 0.5 * fbm(x * 0.03, t * 3, 0 * x, 2, seed=241); return z, TW * (1 - t) + 1.2 * (1 - b) * (1 - t) ** 3


def _bag(u, v):
    """sandbag skin (u round it from the middle of the long side, v from the ground to the crown): sag creases and the sewn choke"""
    a = u * 60.0; z = v * 13.0; return 0.45 * folds(a, z, 5.7, 0.2, 0.22) * ss(0.0, 0.3, v) * ss(1.0, 0.6, v) + 0.5 * fbm(a * 0.13, z * 0.2, 0 * a, 2, seed=251) - 0.35 * bump(np.abs((u - .5) * 60.0) - 14.5, 1.0) * ss(0.1, 0.4, v)
K.HF['bag'] = _bag
def burlap(ctx):
    """jute sacking: open weave, bleached crowns, laterite dust washed into the folds"""
    o = cloth(ctx, base=c3(0.36, 0.295, 0.195), light=c3(0.545, 0.455, 0.315), mud=5.0, wet=0.5); u, v = ctx.S[:, 0], ctx.S[:, 1]; w = np.sin(u * 5.2 + 0.6 * np.sin(v)) * np.sin(v * 5.2 + 0.5 * np.sin(u * 0.8)); o['color'] = np.clip(o['color'] * (1 + 0.04 * w)[:, None], 0, 1); o['height'] += 0.03 * w; return o
SH['eyelet'] = lambda ctx: dict(color=H.mix(c3(0.30, 0.255, 0.15), c3(0.03, 0.03, 0.028), ss(0.26, 0.20, np.hypot(ctx.T[:, 0] - .5, ctx.T[:, 1] - .5))), rough=np.full(ctx.n, 0.5), metal=0.5 * (np.hypot(ctx.T[:, 0] - .5, ctx.T[:, 1] - .5) > 0.24), height=0 * ctx.ao)
SH['bag'] = burlap; SH['screen'] = lambda ctx: screen_wire(ctx)


def screen_wire(ctx):
    """insect screen with the dark of the tent behind it: fine wire, a paler sag line, dust"""
    u, v = ctx.S[:, 0], ctx.S[:, 1]; g = np.maximum(bump(((u * 1.6) % 1.0) - 0.5, 0.2), bump(((v * 1.6) % 1.0) - 0.5, 0.2)); f = H.n3(ctx, 0.12, 4, 261); col = H.mix(c3(0.030, 0.032, 0.026), c3(0.115, 0.118, 0.092), 0.45 * g + 0.30 * ss(0.4, 0.7, f) * ss(0.2, 1.0, ctx.T[:, 1]))
    return dict(color=col, rough=np.full(ctx.n, 0.8), metal=np.zeros(ctx.n), height=0.04 * g)


def sandbag(lod, mirror=False, low=True):
    """one filled bag, 21 x 13 x 8, lying on its side: a closed skin without an underside. Most of its columns stand on the front (-y), its
    seam is in the middle of the back; mirror: the other way round, so that neighbours do not crease alike; low: False for one whose foot is hidden: it does without the bulge below"""
    turn = ((-180, -128, -84, -56, -28, 0, 28, 56, 84, 128, 180) if low else (-180, -130, -80, -35, 0, 35, 80, 130, 180)) if lod == 0 else (-180, -122, -74, -27, 27, 74, 122, 180)
    rows = ([(0.0, 9.6, 5.6), (3.2, 10.6, 6.6)] if low else [(0.8, 10.5, 6.5)]) + [(6.5, 9.3, 5.3), (8.0, 0.0, 0.0)] if lod == 0 else [(0.0, 9.9, 6.0), (5.9, 10.1, 5.9), (8.0, 0.0, 0.0)]
    b = loft([(z, a, b, 0, 0) for z, a, b in rows], len(turn) - 1, 'bag', 'gt.bag', 'bag', e=0.70, lod=lod, k=0.8, turn=turn)
    if not low and lod == 0: b.T[:, 1] = np.tile(np.array([0.06, 0.55, 1.0]), len(turn))          # its picture still counts from the ground
    if mirror: b.V[:, 0] *= -1; b.N[:, 0] *= -1; b.F = b.F[:, ::-1]
    return b


ROWL = 124.0; _rx = np.linspace(-0.1, 1.1, 1201); _ry = _rx * 6.0 + 0.13 * np.sin(4 * np.pi * _rx + 1.0) + 0.09 * np.sin(10 * np.pi * _rx + 2.0)          # six bags to a stretch of the far row, no two of one length
def _row(u, v):
    """the far LODs' bags: (0 in the middle of a bag .. 1 at its rounded outline, up a bag -1..1, which bag); v: 0 .. 0.46 the front, then the top. Two courses in front, the second
    laps over the edge, the row behind it lies further back"""
    q = np.clip(v, 0, 1) * 31.5; c = np.digitize(q, (7.0, 20.0)); lo = np.array([-1.5, 7.0, 20.0])[c]; hi = np.array([7.0, 20.0, 32.0])[c]; x = np.interp(u, _rx, _ry) + np.array([0.0, 0.5, 0.18])[c]
    a = np.abs((x + 0.5) % 1.0 - 0.5) * 20.7; b = np.abs(q - (lo + hi) / 2); r = 4.6; return np.hypot(np.maximum(a - 10.35 + r, 0), np.maximum(b - (hi - lo) / 2 + r, 0)) / r, (q - lo) / (hi - lo) * 2 - 1, np.floor(x + 0.5) % 6 + 7 * c
def _rowh(u, v):
    d, b, k = _row(u, v); return 2.6 * np.sqrt(np.clip(1 - d * d, 0, 1)) - 1.8 + 0.25 * np.sin(k * 2.1) + 0.5 * fbm(u * 26.0, v * 7.0, k, 3, seed=252)


def bagrow(lod):
    """both courses of one skirt as a single skin along x, front at -y: the crest dips and draws in at every joint of the upper bags"""
    m = geo.Mesh(); y0, z0, yt, zt = -10.4, 0.0, 13.5, 14.6; rg = np.random.RandomState(12)
    for j in range(3):
        k = np.arange(0, 6.51, 0.5) if lod == 2 else np.array([0.0, 6.0]); k = k[k < 6.01]; u = np.interp(k, _ry, _rx) if lod == 2 else k / 6; u[0], u[-1] = 0.0, 1.0; gap = (np.round(k * 2) % 2 == 1) * 1.0; r = rg.uniform(-0.45, 0.45, len(k)); r[[0, -1]] = 0
        crest = np.stack([(u - 0.5) * ROWL, -8.8 + 2.0 * gap, 14.4 - 2.3 * gap + r], 1); e = np.linspace(0, 1, 4 if lod == 2 else 2)
        na, nb = len(e), len(crest); o = geo.Mesh(); o.V = np.vstack([np.stack([(e - .5) * ROWL, 0 * e + y0, 0 * e + z0], 1), crest, np.stack([(e - .5) * ROWL, 0 * e + yt, 0 * e + zt], 1)]); F = []
        for l0 in (0, na + nb):                                                  # the front and the top: few points along the outer line, all of them along the crest
            a = b = 0
            while a < na - 1 or b < nb - 1:
                if b == nb - 1 or (a < na - 1 and o.V[l0 + a + 1, 0] + o.V[l0 + a, 0] < crest[b + 1, 0] + crest[b, 0]): F.append((l0 + a, l0 + a + 1, na + b)); a += 1
                else: F.append((l0 + a, na + b + 1, na + b)); b += 1
        o.F = np.array(F); o.N = np.vstack([np.tile(n, (c, 1)) for n, c in (((0, -0.96, 0.28), na), ((0, -0.62, 0.78), nb), ((0, 0.1, 1.0), na))]); o.N /= np.linalg.norm(o.N, axis=1, keepdims=True); o.T = np.column_stack([o.V[:, 0] / ROWL + 0.5, np.repeat([0.0, 0.46, 1.0], (na, nb, na))]); q = (o.face_normals() * o.N[o.F].mean(1)).sum(1) < 0; o.F[q] = o.F[q][:, ::-1]
        o.charts = [dict(w=ROWL, h=31.5, mat='bag')]; o.FC = np.zeros(len(F), np.int64); o.FP = np.zeros(len(F), np.int64); o.parts = [frame()]; m.add(named(o, 'gt.row', hf='bagrow', gear='row', dens=0.45).transform(None, ((j - 1) * ROWL, 0, 0)))
    for s in (-1, 1):
        x = s * 1.5 * ROWL; P = np.array([(x, y0, z0), (x, -8.8, 14.4), (x, yt, zt), (x, yt, z0)]); o = geo.Mesh(); o.V = P; o.F = np.array([(0, 1, 2), (0, 2, 3)]); o.F = o.F if o.face_normals()[0, 0] * s > 0 else o.F[:, ::-1]; o.N = np.tile([float(s), 0, 0], (4, 1)); o.T = np.stack([(P[:, 1] + 10.4) / 19.4 * 0.16 + 0.02, P[:, 2] / 31.5], 1); o.charts = [dict(w=ROWL, h=31.5, mat='bag')]; o.FC = np.zeros(2, np.int64); o.FP = np.zeros(2, np.int64); o.parts = [frame()]; m.add(named(o, 'gt.row', hf='bagrow', gear='row', dens=0.45))
    for s in (-1, 1):                                                            # the back of the row where it stands past the gable
        a, b = sorted((s * 146.0, s * 1.5 * ROWL)); o = geo.Mesh(); o.V = np.array([(a, yt, z0), (b, yt, z0), (b, yt, zt), (a, yt, zt)]); o.F = np.array([(0, 2, 1), (0, 3, 2)]); o.N = np.tile([0, 0.96, 0.28], (4, 1)); o.T = np.stack([np.abs(o.V[:, 0]) / ROWL - 0.9, o.V[:, 2] / 31.5], 1)
        o.charts = [dict(w=ROWL, h=31.5, mat='bag')]; o.FC = np.zeros(2, np.int64); o.FP = np.zeros(2, np.int64); o.parts = [frame()]; m.add(named(o, 'gt.row', hf='bagrow', gear='row', dens=0.45))
    return m


def _wall(x0, x1, z0, z1, nx, nz, side, seed, dv=0.0, gath=1.0):
    """hanging side wall between x0 and x1 at y = side * TW: drapes from the eave, belly between the tabs, kicked out at the foot"""
    x = np.linspace(x0, x1, nx + 1); t = np.linspace(0, 1, nz + 1); X, T = np.meshgrid(x, t, indexing='ij'); Z = z0 + (z1 - z0) * T; b = np.sin(np.pi * ((X - TAB0) % BAY) / BAY) ** 2; q = Z / TE
    d = gath * (1.1 * b * np.sin(np.pi * q) + 1.0 * fbm(X * 0.11 + seed, Z * 0.018, 0 * X, 2, seed=243) * (1 - 0.4 * q)) + 0.9 * (1 - q) ** 3 - 0.6; P = np.stack([X, side * (TW - 0.6 + d * (T < 0.999)), Z], -1); return tgrid(P, 'tv_canvas', np.stack([TU(X * (1 if side < 0 else -1)), 1 - (Z + dv) / CV_H], -1), (0, side, 0), True)


def roll(p0, p1, r, n, ns, u0=0.1, ties=2, lod=0):
    """rolled-up canvas held by tapes: a tube of tent cloth with its spiral ends"""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float); s = np.linspace(0, 1, ns + 1); L = np.linalg.norm(p1 - p0); q = p0 + s[:, None] * (p1 - p0) - np.array([0, 0, 1.0]) * (0.9 * np.sin(np.pi * s))[:, None]; m = geo.tube(q, r * (1 + 0.05 * np.sin(s * 19)), sides=n, mat='~tv_canvas', part=frame(), caps=False); m.T = np.stack([m.T[:, 1] * L / CV_W + u0, 1 - (34 + m.T[:, 0] * 6.28 * r * 0.8) / CV_H], 1); g = m.V.reshape(n + 1, ns + 1, 3)
    if lod == 0:
        for j, sg in ((0, -1), (ns, 1)): m.add(named(geo.disk(q[j], g[:-1, j], (p1 - p0) * sg, 'canvas', frame()), 'gt.rolle', hf='rkspiral'))
        for k in range(ties): c = p0 + (p1 - p0) * (k + .5) / ties - [0, 0, 0.9 * np.sin(np.pi * (k + .5) / ties)]; d = (p1 - p0) / L; m.add(named(geo.tube([c - d * 0.55, c + d * 0.55], r * 1.15, sides=n, mat='web', part=frame(), caps=False), 'gt.tape'))
    return m


def gp_tent(lod=0):
    """general purpose tent, medium: a ridge of three poles whose spikes show through the ridge grommets, duck roof slack between them, a
    valance over laced side walls, two bays a side rolled up behind insect screen, laced door on +x, screened vents in the gables, sixteen
    wall guys and four corner guys to wooden stakes, sandbags along the skirts"""
    m = geo.Mesh(); A = lambda x, n, **k: m.add(named(x, n, **k)); C = m.add; sub, nt, nw, nzw = ((3, 7, 3, 5), (2, 4, 2, 2), (1, 2, 1, 1), (0, 1, 0, 1))[lod]
    xt = TAB0 + BAY * np.arange(8); xs = np.concatenate([[-TL], *[np.linspace(a, b, sub, endpoint=False) for a, b in zip(xt[:-1], xt[1:])], [xt[-1], TL]]) if sub else np.array([-TL, -156, -78, 0, 78, 156, TL]) if lod < 3 else np.array([-TL, 0, TL]); t = np.linspace(0, 1, nt + 1) ** 0.9; X, T = np.meshgrid(xs, t, indexing='ij'); Z, Y = _roof(X, T)
    for s in (-1, 1):
        ov = 3.2; R = np.stack([X, s * (Y + ov * (1 - T)), Z - 0.6 * (1 - T)], -1); V = 1 - (TE + 1.0 + T * (CV_H - TE - 1.2)) / CV_H; sgn = 1 if s < 0 else -1; q = tgrid(R, 'tv_canvas', np.stack([TU(X * sgn), V], -1), (0, s * 0.3, 1), True); C(q)
        e = R[:, 0]; lo = e + np.stack([0 * xs, 0 * xs + s * (0.5 + 0.5 * np.cos(xs * 0.9)), -7.4 + 0.5 * np.sin(xs * 0.31)], 1)                                   # valance: outside, inside
        for k in (1, -1) if lod < 2 else (1,): C(tgrid(np.stack([e, lo], 1) - [0, 0.12 * s * (k < 0), 0], 'tv_canvas', np.stack([np.stack([TU(xs * sgn), 0 * xs + 1 - 59.4 / CV_H], 1), np.stack([TU(xs * sgn), 0 * xs + 1 - 52.0 / CV_H], 1)], 1), (0, s * k, 0.0), True))
        if lod < 2:
            open_ = [(1, 2), (5, 6)] if s < 0 else [(2, 3), (4, 5)]; spans = []; c = -TL
            for a, b in open_: spans.append((c, xt[a] + 2.5)); c = xt[b] - 2.5
            spans.append((c, TL))
            for a, b in spans: C(_wall(a, b, 0, TE, max(2, int(round((b - a) / BAY * nw * 1.4))), nzw, s, 7 + s))
            for a, b in open_:                                                  # a bay rolled up: sill of cloth, screen, the roll under the eave
                x0, x1 = xt[a] + 2.5, xt[b] - 2.5; C(_wall(x0, x1, 0, 21, 3 if lod == 0 else 1, 2 if lod == 0 else 1, s, 3)); y = s * (TW - 2.6); g = geo.surface(np.array([[(x, y, z) for z in (20, 57)] for x in (x0 - 2, x1 + 2)], float), 'screen', frame()); g.F = g.F if g.face_normals()[:, 1].sum() * s > 0 else g.F[:, ::-1]; g.N = np.tile([0, float(s), 0], (4, 1)); A(g, 'gt.screen', dens=0.42)
                C(roll((x0 - 0.8, s * (TW + 1.6), 49.5), (x1 + 0.8, s * (TW + 1.6), 49.5), 3.3, (8, 5)[lod], (3, 1)[lod], 0.15 * a, 2, lod))
                if lod == 0:
                    for x, d in ((x0, 1), (x1, -1)): C(tgrid(np.array([[(x, s * (TW - 0.2), z), (x, s * (TW - 2.8), z)] for z in (20, 55)], float), 'tv_canvas', np.array([[(0.02, 1 - z / CV_H), (0.05, 1 - z / CV_H)] for z in (20, 50)]), (d, 0, 0)))
                    A(ribbon([(x0, s * (TW - 0.3), 20.6), (x1, s * (TW - 0.3), 20.6)], (0, 0, -s), 1.3, 0.3, 'web', 'x'), 'gt.sill')
        else:
            C(_wall(-TL, TL, 0, TE, (5, 1)[lod - 2], 1, s, 7, gath=0.4))
            for a in (1, 5) if s < 0 else (2, 4): x0, x1 = xt[a] + 2.5, xt[a + 1] - 2.5; g = geo.surface(np.array([[(x, s * (TW + 2.4), z) for z in (21, 47)] for x in (x0, x1)], float), 'screen', frame(), N=np.tile([0, float(s), 0], (4, 1))); g.F = g.F if g.face_normals()[:, 1].sum() * s > 0 else g.F[:, ::-1]; A(g, 'gt.screen')
    yr = _roof(np.full(nt + 1, 0.999 * TL), t); w = yr[1] + 3.2 * (1 - t); ys = np.concatenate([-w, w[:-1][::-1]]); tops = np.concatenate([yr[0], yr[0][:-1][::-1]])                                    # gable ends: the same stations as the roof's edge, so they meet
    for sx in (-1, 1):
        nz = (8, 4, 2, 2)[lod]; S, W_ = np.meshgrid(ys, np.linspace(0, 1, nz + 1), indexing='ij'); Tp = np.broadcast_to(tops[:, None], S.shape); Zt = np.where(W_ <= 0.5, W_ * 2 * (TE - 4.0), TE - 4.0 + (W_ - 0.5) * 2 * (Tp - TE + 3.8)); S = S * (0.970 + 0.030 * (W_ > 0.5)); d = (1.2 * fbm(S * 0.09 + sx, Zt * 0.02, 0 * S, 2, seed=245) * (1 - Zt / TH) + 0.8 * np.sin(np.pi * np.clip(Zt / TE, 0, 1)) + 1.0 * np.clip(1 - Zt / TE, 0, 1) ** 3 - 0.7) * (W_ < 0.999) * (np.abs(S) < 0.95 * TW) * (lod < 2)
        P = np.stack([sx * (TL - 0.4 + d), S, Zt], -1); C(tgrid(P, 'tv_canvas', np.stack([TU(S * sx), 1 - Zt / CV_H], -1), (sx, 0, 0), True))
        if True:                                                               # vents: dark screen with the flap rolled over it; the screens stay to the last LOD, the gable's face hangs on them
            for s in (-1, 1):
                g = geo.surface(np.array([[(sx * (TL + 0.9 + 0.6 * (lod > 1)), a, z) for z in (72, 90 + 2 * (lod > 1))] for a in (s * 26 - 10, s * 26 + 10)], float), 'screen', frame()); g.F = g.F if g.face_normals()[:, 0].sum() * sx > 0 else g.F[:, ::-1]; g.N = np.tile([float(sx), 0, 0], (4, 1)); A(g, 'gt.vent', dens=0.42)
                if lod < 2: C(roll((sx * (TL + 2.6), s * 26 - 11, 91.5), (sx * (TL + 2.6), s * 26 + 11, 91.5), 2.1, (7, 4)[lod], (2, 1)[lod], 0.5, 2, lod))
                if lod == 0:
                    for a, b in (((s * 26 - 10.4, 71.6), (s * 26 + 10.4, 71.6)), ((s * 26 - 10.4, 72.26), (s * 26 - 10.4, 90)), ((s * 26 + 10.4, 72.26), (s * 26 + 10.4, 90))): p, q = [np.array([sx * (TL + 0.8), *k_]) for k_ in (a, b)]; m.add(batten(p, q, (sx, 0, 0), 1.3, 0.35, 'web', 'gt.sill', 0))
    leaves = []
    if lod < 3:                                                                # laced door on +x: two leaves, the right one lapping over the left
        for s, y0, y1, x in ((1, -3.0, 33.0, TL + 1.9), (-1, -33.0, 3.0, TL + 1.2)):
            n, k = ((5, 6), (2, 2), (1, 1))[lod]; S, Tt = np.meshgrid(np.linspace(y0, y1, n + 1), np.linspace(0, 1, k + 1), indexing='ij'); d = (0.9 * fbm(S * 0.12 + s * 4, Tt * 1.2, 0 * S, 2, seed=247) + 1.2 * (1 - Tt) ** 3) * (lod == 0); P = np.stack([x + d, S, 0.2 + Tt * 68], -1)
            for k_ in (1, -1) if lod == 0 else (1,): q = tgrid(P - [0.12 * (k_ < 0), 0, 0], 'tv_canvas', np.stack([(S + 40) / CV_W + 0.03, 1 - Tt * 57.5 / CV_H], -1), (k_, 0, 0), True); leaves.append(q); C(q)
        m.add(batten((TL + 0.8, -35, 68.0), (TL + 0.8, 35, 68.0), (1, 0, 0), 3.4, 2.4, 'web', 'gt.hood', 0.4 if lod == 0 else 0, dens=0.6))
        if lod == 0:
            zz = np.arange(5.0, 64.0, 5.4); C_ = -3.0                              # one rope laced to and fro across the lap, over the edge of the right leaf, and back up: crossed stitches through eyelets
            for q in (0, 1):
                p = np.array([(TL + 12.0, C_ + (3.3 if (k + q) % 2 else -3.3), a) for k, a in enumerate(zz)]); p = onto(leaves, p, (-1, 0, 0)); p[:, 0] += 0.32 + 0.10 * q
                w = np.stack([p[:-1], (p[:-1] + p[1:]) / 2], 1).reshape(-1, 3); w = np.vstack([w, p[-1:]]); w[1::2, 0] = np.maximum(w[1::2, 0], onto(leaves, w[1::2] + [12, 0, 0], (-1, 0, 0))[:, 0] + 0.42) + 0.22 * q; A(pole(w, 0.30, 3, 'rope', caps=(False, False)), 'gt.lace', dens=0.7)
                for c in p: A(geo.disk(c - [0.12 + 0.10 * q, 0, 0], c - [0.12 + 0.10 * q, 0, 0] + 0.62 * np.array([[0, np.cos(a), np.sin(a)] for a in np.linspace(0, 2 * np.pi, 5, endpoint=False)]), (1, 0, 0), 'eyelet', frame()), 'gt.eye')
    for x in (-156, 0, 156): A(pole([(x, 0, TH - 4), (x, 0, TH + 1.0), (x, 0, TH + 1.2), (x, 0, TH + 6)] if lod == 0 else [(x, 0, TH - 4), (x, 0, TH + 6)], None, (7, 4, 3, 3)[lod], 'wood', rr=[1.5, 1.5, 0.75, 0.6] if lod == 0 else [1.4, 1.0], caps=(False, True)), 'gt.spike')
    if lod < 3: A(pole([(x_, 0, _roof(np.array([x_]), np.array([1.0]))[0][0] + 0.2) for x_ in (np.linspace(-TL, TL, 13) if lod == 0 else (-TL, -78, 0, 78, TL))], 0.9, (5, 3, 3)[lod], 'rope', caps=(False, False)), 'gt.ridge', dens=0.35)
    g = [((x, s * (TW + 4.0), TE - 0.2), (x + (1 if x > 0 else -1) * 2.0, s * 139.0, 0)) for x in xt for s in (-1, 1)] if lod < 2 else []                # guys, slips, stakes
    for a, b in g + [((sx * (TL + 0.5), sy * (TW + 1.0), TE + 1), (sx * 209.4, sy * 139.6, 0)) for sx in (-1, 1) for sy in (-1, 1)]:
        a, b = np.array(a, float), np.array(b, float); e = b + [0, 0, 5.0]; A(pole([a, (a + e) / 2 - [0, 0, 1.4], e] if lod == 0 else [a, e], 0.36 if lod < 2 else 0.5, 3, 'rope', caps=(False, False)), 'gt.guy', dens=0.45); d = (b - a) * [1, 1, 0]; d /= np.linalg.norm(d)
        A(pole([b + d * 1.0 - [0, 0, 2.0], b - d * 1.2 * 0 + [0, 0, 8.0]], 1.2, (4, 3, 3, 3)[lod], 'wood', caps=(False, True)), 'gt.stake')
        if lod == 0 and abs(a[0]) < TL: w = (e - a) / np.linalg.norm(e - a); A(geo.lathe([(0.0, -1.3), (0.80, 0.0), (0.0, 1.8)], 3, 'rope').transform(geo.look_frame(w) @ rot('y', 90), a + w * 1.0), 'gt.knot')          # the becket at the grommet
        if lod == 0: c = a + (e - a) * 0.72 - [0, 0, 1.1]; w = (e - a) / np.linalg.norm(e - a); A(pole([c, c + w * 4.0], 0.65, 4, 'wood'), 'gt.slip')
    rg = np.random.RandomState(8)
    if lod < 2:                                                                # sandbags on the skirts: two courses, broken joints
        for s in (-1, 1):
            for cz, yy, off in ((7.2, 118.4, 10.0), (0.0, 119.3, 0.0), (7.0, 107.0, 3.0)):          # the upper course first: it bakes the bag's chart, open to the sky
                for k in np.roll(np.arange(18), -8):
                    b = sandbag(lod, rg.rand() > .5, yy > 110 or k in (0, 17)); b.V *= [rg.uniform(0.96, 1.05), rg.uniform(0.95, 1.05), rg.uniform(0.96, 1.05)]
                    b.transform(euler(rg.uniform(-5, 5) + 90 * (s + 1), rg.uniform(-2, 2), 0), (-176.0 + off + 20.0 * k + rg.uniform(-0.8, 0.8), s * yy, cz - 0.3)); m.add(b)
    else:
        for s in (-1, 1): q = bagrow(lod); m.add((half_turn(q) if s > 0 else q).transform(None, (0, s * 115.0, 0)))
    return K.fit0(m, lod, (-211.0, -141.2, -2.0), (211.0, 141.2, 156.0))
K.HF['bagrow'] = _rowh
def _g_row(u, v):
    d, b, k = _row(u, v); j = ss(0.72, 1.08, d); t = (np.sin(k * 5.3) * 0.5 + 0.5)[..., None]; return [(0.35 + 0 * u, c3(0.36, 0.295, 0.19) * (1 - t) + c3(0.48, 0.40, 0.27) * t, 0 * u), (0.50 * ss(0.1, -0.9, b) * (v < 0.6), c3(0.20, 0.165, 0.11), 0 * u), (0.88 * j, c3(0.12, 0.098, 0.068), 0 * u)]
GEAR['row'] = _g_row
add('gp_tent', gp_tent, 4)


# LOD switch values (docs/OVERHAUL_5_LODS.md: x 14.4 u at 1080p)
THR = {None: [0, 45, 120], **{k: [0, 60, 130, 280] for k in ('water_trailer', 'drum_stack', 'arms_rack_ct', 'arms_rack_t', 'conex', 'latrine', 'antenna_mast', 'gp_tent')}}


def specs(old): return KIT.specs(old, THR)
