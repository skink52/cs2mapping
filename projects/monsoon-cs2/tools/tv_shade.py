"""Surface shaders for the tv_kit atlases (own, procedural): painted pressed steel, boards, rope, canvas, stone, plaster, tiles, thatch ...
Each takes tv_kit's texel context (P world, L part, S chart units, T chart 0..1, ao, edge, cav) and returns color / rough / metal / height.
Colours are display values. AI-generated (Claude) for skink52, 22 Dec 2026."""
import numpy as np
from noise import fbm, ridged, cells, hash01, smoothstep as ss
import tv_kit as K
import mv_geo as MG

c3 = lambda *a: np.array(a, np.float32)
OLIVE = c3(0.255, 0.265, 0.170); OLIVE_LT = c3(0.345, 0.345, 0.235); PRIMER = c3(0.36, 0.17, 0.10); STEEL = c3(0.33, 0.32, 0.30); RUST = c3(0.33, 0.175, 0.085); RUST_DK = c3(0.17, 0.09, 0.055)
DUST = c3(0.47, 0.37, 0.26); MUD = c3(0.27, 0.19, 0.125); MOSS = c3(0.185, 0.205, 0.095); MOSS_LT = c3(0.295, 0.31, 0.155); LICHEN = c3(0.60, 0.61, 0.52)


def mix(a, b, t):
    t = np.clip(np.asarray(t, np.float32), 0, 1); return a * (1 - t[..., None]) + b * t[..., None]


def n3(ctx, f, o=4, s=0, sz=None):
    """fbm in model space, 0..1-ish centred on 0.5; sz stretches along z (streaks run down)"""
    P = ctx.P; q = K.cparam(ctx, 'seed') * 3.7; return fbm(P[:, 0] * f + q, P[:, 1] * f, P[:, 2] * (f if sz is None else sz), o, seed=s) * 0.5 + 0.5


STENCILS = {}      # name -> (h, w, 4) image, rows from the top


def stencil_img(lines, w, h, color):
    """text cut like a real stencil: upright bold capitals, each closed letter held by a bridge"""
    from PIL import Image, ImageDraw
    im = Image.new('L', (w, h), 0); d = ImageDraw.Draw(im); n = len(lines); fonts = ['arialbd.ttf', 'DejaVuSans-Bold.ttf']
    for i, t in enumerate(lines):
        fs = int(h / n * 0.80); f = MG.font(fonts, fs); tw = sum(d.textlength(ch, font=f) + fs * 0.09 for ch in t)
        if tw > w * 0.97: fs = int(fs * w * 0.97 / tw); f = MG.font(fonts, fs); tw = sum(d.textlength(ch, font=f) + fs * 0.09 for ch in t)
        x = (w - tw) / 2; b = d.textbbox((0, 0), 'H', font=f); y = (i + 0.5) * h / n - (b[1] + b[3]) / 2
        for ch in t:
            cw = d.textlength(ch, font=f); d.text((x, y), ch, fill=255, font=f)
            if ch in 'ABDOPQR04689G': d.rectangle((x + cw * 0.46, y, x + cw * 0.46 + max(1, fs * 0.075), y + fs * 1.3), fill=0)
            x += cw + fs * 0.09
    o = np.zeros((h, w, 4), np.float32); o[..., :3] = color; o[..., 3] = np.asarray(im, np.float32) / 255; return o


def stencil(ctx, col, strength=0.9):
    """chart parameter st = [(name, (u0, v0, u1, v1)), ...] in chart 0..1 with v up (u0 > u1 mirrors); st_t: chart u runs up: sprayed, worn"""
    m = np.zeros(ctx.n, np.float32)
    for c in np.unique(ctx.chart):
        i = ctx.chart_info[c]
        for name, (u0, v0, u1, v1) in i.get('st', ()):
            s = ctx.chart == c; T = ctx.T[s]; T = T[:, ::-1] if i.get('st_t') else T; u = (T[:, 0] - u0) / (u1 - u0); v = (T[:, 1] - v0) / (v1 - v0)
            im = STENCILS[name]; H, W = im.shape[:2]; ok = (u > 0) & (u < 1) & (v > 0) & (v < 1); px = im[np.clip(((1 - v) * H).astype(int), 0, H - 1), np.clip((u * W).astype(int), 0, W - 1)]
            k = px[:, 3] * ok * strength * np.clip(0.75 + 0.9 * fbm(ctx.P[s, 0] * 0.9, ctx.P[s, 1] * 0.9, ctx.P[s, 2] * 0.9, 3, seed=71), 0, 1); z = np.nonzero(s)[0]; col[z] = mix(col[z], px[:, :3], k); m[z] = np.maximum(m[z], k)
    return col, m


def weather_low(ctx, col, rough, top, amt=0.8, wet=0.4):
    """laterite dust and mud from the ground up, and dust lying on upward faces"""
    z = ctx.P[:, 2]; n = n3(ctx, 0.16, 4, 61); d = np.clip(1 - (z + (n - 0.5) * top * 1.4) / top, 0, 1) ** 1.3 * amt
    col = mix(col, mix(DUST, MUD, np.clip(1.3 - z / max(top * 0.35, 0.5), 0, 1) * wet + 0.3 * (1 - n)), d); up = np.clip(ctx.N[:, 2] - 0.5, 0, 1) * 0.35 * ss(0.4, 0.75, n)
    return mix(col, DUST, up), rough + (0.93 - rough) * np.clip(d + up, 0, 1), d


def paint(ctx, base=OLIVE, light=OLIVE_LT, chip=0.5, mud=5.0, rusty=0.35, height=None):
    """sprayed sheet steel: faded on top, chipped to primer and dark steel on the edges, rust bleeding down from chips and seams, scuffs"""
    big = n3(ctx, 0.09, 4, 3); mid = n3(ctx, 0.5, 4, 4); fine = n3(ctx, 2.6, 3, 5); h = K.hf_of(ctx) if height is None else height
    col = mix(base, light, np.clip(0.22 + 0.45 * (big - 0.5) * 2 + 0.3 * np.clip(ctx.N[:, 2], 0, 1), 0, 1)) * (0.93 + 0.14 * fine)[:, None]
    run = n3(ctx, 1.1, 3, 6, sz=0.05); col = col * (1 - 0.16 * ss(0.5, 0.8, run))[:, None]                             # grime runs
    e = np.clip(ctx.edge * 1.15 + 0.35 * ss(0.62, 0.85, mid) * chip, 0, 1) * (0.35 + 0.9 * ss(0.3, 0.7, mid)); c = ss(0.50, 0.62, e * (0.6 + 0.8 * chip))
    pr = ss(0.40, 0.52, e * (0.6 + 0.8 * chip)); col = mix(col, PRIMER * (0.8 + 0.4 * fine)[:, None], pr * 0.8)
    st = mix(STEEL * 0.8, RUST, np.clip(rusty * 1.4 * n3(ctx, 0.9, 3, 9) * 2 - 0.2, 0, 1)); col = mix(col, st, c)
    seam = np.clip(ctx.cav * 1.2, 0, 1) * ss(0.35, 0.7, mid); bleed = np.clip(seam + 0.6 * ss(0.68, 0.82, run) * ss(0.45, 0.7, big), 0, 1) * rusty; col = mix(col, RUST * (0.7 + 0.6 * fine)[:, None], bleed * 0.75)
    sc = ss(0.90, 0.97, ridged(ctx.S[:, 0] * 0.35 + ctx.S[:, 1] * 0.12, ctx.S[:, 1] * 0.5 - ctx.S[:, 0] * 0.1, ctx.chart * 3.1, 3, seed=7)) * ss(0.5, 0.75, big); col = mix(col, light * 1.15, sc * 0.35)
    ro = 0.60 + 0.14 * fine + 0.1 * bleed - 0.12 * c; me = 0.75 * c * (1 - rusty * 0.6)
    col, k = stencil(ctx, col * (1 - 0.35 * np.clip(ctx.cav, 0, 1))[:, None]); col, ro, d = weather_low(ctx, col, ro, mud)
    return dict(color=np.clip(col * (0.72 + 0.28 * ctx.ao)[:, None], 0, 1), rough=np.clip(ro, 0.2, 1), metal=np.clip(me * (1 - d), 0, 1), height=h - 0.035 * pr - 0.02 * c + 0.008 * fine)


def paint_dirty(ctx): return paint(ctx, chip=0.7, mud=14.0, rusty=0.5)
def rust(ctx): return paint(ctx, base=RUST_DK * 1.2, light=RUST * 1.25, chip=0.25, mud=8.0, rusty=1.0)


def steel(ctx, tone=1.0):
    f = n3(ctx, 1.4, 4, 11); g = n3(ctx, 5.0, 2, 12); r = ss(0.5, 0.75, f)
    col = mix(c3(0.20, 0.195, 0.185) * tone, RUST * 0.9, r * 0.6) * (0.85 + 0.3 * g)[:, None]; col = mix(col, c3(0.46, 0.45, 0.43), ctx.edge * 0.55)
    return dict(color=col * (0.6 + 0.4 * ctx.ao)[:, None], rough=0.52 + 0.25 * r - 0.12 * ctx.edge, metal=0.85 - 0.6 * r, height=K.hf_of(ctx) + 0.012 * g)


def wood(ctx, fresh=c3(0.56, 0.42, 0.265), grey=c3(0.43, 0.395, 0.34), age=0.55, mud=5.0, saw=0.0):
    """a sawn or hewn board: growth rings cut by the board's own frame, checks along the grain, end grain, hand-worn arrises. chart seed
    picks the log. part param tone 0..1 = how grey"""
    L = ctx.L; sd = K.cparam(ctx, 'seed') + np.array([float(p.get('seed', 0)) for p in ctx.parts])[ctx.part]; tn = np.array([float(p.get('tone', 0.5)) for p in ctx.parts])[ctx.part]
    x, y, z = L[:, 0], L[:, 1], L[:, 2]; oy = 9 + 12 * hash01(sd.astype(int), 1); oz = 4 - 9 * hash01(sd.astype(int), 2); q = sd * 7.13
    kn = fbm(x * 0.05 + q, y * 0.12, z * 0.12, 3, seed=3); r = np.hypot(y + oy + kn * 2.2, z + oz + kn * 1.2); ring = (r * 0.85) % 1.0; late = ss(0.35, 0.92, ring) * (1 - ss(0.92, 1.0, ring))
    fib = fbm(x * 0.12 + q, y * 5.0, z * 5.0, 3, seed=5); st = fbm(x * 0.02 + q, y * 0.8, z * 0.8, 3, seed=6)
    Rx = np.array([p['R'][:, 0] for p in ctx.parts])[ctx.part]; end = ss(0.6, 0.85, np.abs(np.einsum('ij,ij->i', ctx.N, Rx)))
    a = np.clip(age + (tn - 0.5) * 0.8 + st * 0.5 + 0.25 * (n3(ctx, 0.12, 3, 8) - 0.5), 0, 1); col = mix(fresh, grey, a) * (0.80 + 0.35 * (0.5 + 0.5 * st))[:, None]
    col = col * (1 - 0.30 * late * (1 - end))[:, None] * (0.93 + 0.12 * fib)[:, None]
    chk = ss(0.90, 0.975, ridged(x * 0.022 + q, y * 0.55, z * 0.55, 3, seed=9)) * (1 - end) * ss(0.25, 0.7, a + 0.2)
    er = (np.hypot(y + oy, z + oz) * 1.1) % 1.0; col = mix(col, mix(c3(0.50, 0.38, 0.25), c3(0.22, 0.165, 0.11), 0.55 * ss(0.3, 0.9, er) + 0.35), end)
    col = mix(col, c3(0.095, 0.075, 0.055), np.clip(chk + 0.5 * ctx.cav * (1 - ctx.edge), 0, 1) * 0.85); col = mix(col, col * 1.25 + 0.02, ctx.edge * 0.55)
    h = K.hf_of(ctx) - 0.10 * chk - 0.030 * late * (1 - end) + 0.018 * fib
    if saw: h = h + 0.012 * np.sin(x * 9.0) * (1 - end)
    al = ss(0.55, 0.8, n3(ctx, 0.25, 4, 13)) * np.clip(1.15 - ctx.ao, 0, 1); col = mix(col, MOSS * 0.9, al * 0.45); ro = 0.80 + 0.1 * fib
    col, k = stencil(ctx, col, 0.8); col, ro, d = weather_low(ctx, col, ro, mud, 0.7)
    return dict(color=np.clip(col * (0.66 + 0.34 * ctx.ao)[:, None], 0, 1), rough=np.clip(ro, 0.35, 1), metal=np.zeros(ctx.n), height=h)


def wood_crate(ctx): return wood(ctx, fresh=c3(0.60, 0.46, 0.29), age=0.30, mud=3.0, saw=1.0)
def wood_old(ctx): return wood(ctx, fresh=c3(0.40, 0.30, 0.20), grey=c3(0.37, 0.345, 0.30), age=0.75, mud=9.0)
def wood_dark(ctx): return wood(ctx, fresh=c3(0.27, 0.19, 0.12), grey=c3(0.26, 0.225, 0.18), age=0.5, mud=6.0)


def rope(ctx, base=c3(0.50, 0.42, 0.28)):
    """laid rope: u round, v along: three strands, turns param = a wrapped lashing (bands round it instead)"""
    u, v = ctx.S[:, 0], ctx.S[:, 1]; t = K.cparam(ctx, 'turns'); W = np.array([[c['w'], c['h']] for c in ctx.chart_info])[ctx.chart]
    lay = np.where(t > 0, ctx.T[:, 1] * t, v / 1.5 + ctx.T[:, 0] * 3); f = lay % 1.0; b = np.sin(np.pi * f); fib = fbm(u * 1.5 + v * 6, v * 1.5 - u * 6, ctx.chart * 1.7, 2, seed=21)
    col = base * (0.55 + 0.5 * b + 0.15 * fib)[:, None] * (0.8 + 0.4 * n3(ctx, 0.4, 3, 22))[:, None]
    return dict(color=np.clip(col * (0.6 + 0.4 * ctx.ao)[:, None], 0, 1), rough=np.full(ctx.n, 0.93), metal=np.zeros(ctx.n), height=0.16 * b + 0.03 * fib + 0 * W[:, 0])


def rattan(ctx): return rope(ctx, base=c3(0.42, 0.31, 0.17))


def canvas(ctx, base=c3(0.335, 0.335, 0.225), light=c3(0.47, 0.45, 0.33), mud=5.0):
    """cotton duck: weave, seams from the height function, sun-bleached crowns, damp stains"""
    u, v = ctx.S[:, 0], ctx.S[:, 1]; w = 0.5 + 0.25 * np.cos(u * 14) + 0.25 * np.cos(v * 14); big = n3(ctx, 0.14, 4, 31); fold = ridged(ctx.P[:, 0] * 0.22, ctx.P[:, 1] * 0.22, ctx.P[:, 2] * 0.13, 3, seed=32)
    col = mix(base, light, np.clip(0.25 + 0.7 * (big - 0.45) * 2 + 0.6 * ctx.edge, 0, 1)) * (0.88 + 0.16 * w)[:, None] * (0.86 + 0.18 * fold)[:, None]; col = mix(col, base * 0.55, ss(0.6, 0.8, n3(ctx, 0.3, 4, 33)) * 0.5 + 0.55 * ctx.cav)
    col, k = stencil(ctx, col); col, ro, d = weather_low(ctx, col, np.full(ctx.n, 0.93), mud, 0.7)
    return dict(color=np.clip(col * (0.6 + 0.4 * ctx.ao)[:, None], 0, 1), rough=ro, metal=np.zeros(ctx.n), height=K.hf_of(ctx) + 0.025 * w + 0.12 * fold)


def webbing(ctx):
    v = ctx.S[:, 1]; r = np.abs(np.sin(v * 9)); col = c3(0.40, 0.38, 0.25) * (0.7 + 0.35 * r)[:, None] * (0.8 + 0.4 * n3(ctx, 0.6, 3, 35))[:, None]
    return dict(color=col * (0.6 + 0.4 * ctx.ao)[:, None], rough=np.full(ctx.n, 0.92), metal=np.zeros(ctx.n), height=0.03 * r)


def rubber(ctx):
    f = n3(ctx, 0.8, 4, 41); col = mix(c3(0.085, 0.083, 0.08), c3(0.17, 0.16, 0.145), f) * (0.65 + 0.35 * ctx.ao)[:, None]; col, ro, d = weather_low(ctx, col, np.full(ctx.n, 0.85), 14.0, 0.9, 0.6)
    col = mix(col, DUST * 0.8, np.clip(ctx.cav * 1.2, 0, 1) * 0.5); return dict(color=col, rough=ro, metal=np.zeros(ctx.n), height=K.hf_of(ctx) + 0.02 * f)


def lichen_wash(ctx, col, amt=1.0, tone=MOSS):
    """growth that follows water: moss on ledges and in joints, in the wet foot, thinning down from every ledge; crustose lichen rings on
    dry open faces; black algae streaks under edges"""
    up = np.clip(ctx.N[:, 2], 0, 1); m = n3(ctx, 0.11, 5, 51); f = n3(ctx, 0.7, 4, 52); z = ctx.P[:, 2] - ctx.lo[2]; streak = n3(ctx, 0.28, 4, 53, sz=0.022)
    foot = np.clip(1 - z / 14.0, 0, 1); w = np.clip(0.9 * up * ss(0.35, 0.6, m) + 0.85 * ctx.cav + 0.75 * foot * ss(0.3, 0.6, m) + 0.35 * (1 - ctx.ao), 0, 1); k = ss(0.38, 0.62, w * (0.55 + 0.9 * f)) * amt
    blk = ss(0.52, 0.72, streak) * (1 - up) * ss(0.25, 0.6, m + 0.15) * amt; col = mix(col, col * c3(0.42, 0.43, 0.40), blk * 0.8); f1, f2, cid = cells(ctx.P[:, 0] * 0.22, ctx.P[:, 1] * 0.22, ctx.P[:, 2] * 0.22, seed=5)
    ring = ss(0.40, 0.30, f1 + 0.22 * (f - 0.5)) * (hash01(cid, 4) > 0.62) * (1 - k); col = mix(col, LICHEN * (0.8 + 0.3 * f)[:, None], ring * 0.55 * amt * (1 - blk))
    col = mix(col, mix(tone, MOSS_LT, np.clip(f * 1.5 - 0.35 + 0.3 * up, 0, 1)), k * 0.92); return col, k, 0.30 * k * (0.5 + f) + 0.03 * ring


def sandstone(ctx, base=c3(0.475, 0.43, 0.345), pink=c3(0.50, 0.40, 0.325), grey=c3(0.385, 0.385, 0.345), moss=0.85, bed=0.05):
    """Angkor sandstone: grey-green to buff with a warm heart where a skin has flaked off, fine bedding, salt-eaten hollows"""
    P = ctx.P; big = n3(ctx, 0.045, 4, 81); mid = n3(ctx, 0.22, 5, 82); g = n3(ctx, 3.2, 3, 83); b = fbm(P[:, 0] * 0.02, P[:, 1] * 0.02, P[:, 2] * 0.9 + mid, 3, seed=84); h0 = K.hf_of(ctx)
    flake = ss(0.60, 0.66, n3(ctx, 0.10, 5, 85)); pit = ss(0.66, 0.8, n3(ctx, 0.9, 3, 86)) * ss(0.4, 0.7, mid); col = mix(base, grey, ss(0.35, 0.7, big)); col = mix(col, pink, flake * 0.65) * (0.86 + 0.2 * g + 0.10 * b)[:, None]
    col = col * (1 - 0.35 * pit)[:, None]; col = mix(col, col * 0.55, np.clip(ctx.cav * 0.9 + 0.35 * (1 - ctx.ao), 0, 1)); col = mix(col, col * 1.22, ctx.edge * 0.5); rel = K.cparam(ctx, 'rel')
    if (rel > 0).any(): col = col * (1 - rel * 0.42 * ss(0.9, 0.0, h0 / np.maximum(rel, 0.1)))[:, None]                                    # dirt in the carving's ground
    col, k, hm = lichen_wash(ctx, col, moss); st = np.array([float(p.get('tone', 0.5)) for p in ctx.parts])[ctx.part]; col = col * (0.88 + 0.24 * st)[:, None]
    return dict(color=np.clip(col * (0.6 + 0.4 * ctx.ao)[:, None], 0, 1), rough=np.clip(0.84 + 0.08 * k + 0.05 * g, 0, 1), metal=np.zeros(ctx.n), height=h0 + bed * b - 0.22 * pit - 0.20 * flake + 0.045 * g + hm)


def fieldstone(ctx):
    """river and field stones of the village: greyer, each a little different (part tone / seed)"""
    return sandstone(ctx, base=c3(0.435, 0.42, 0.375), pink=c3(0.47, 0.42, 0.35), grey=c3(0.36, 0.37, 0.35), moss=0.8, bed=0.02)


def laterite(ctx):
    """laterite block: iron-red crust full of worm holes"""
    P = ctx.P; f1, f2, cid = cells(P[:, 0] * 0.55, P[:, 1] * 0.55, P[:, 2] * 0.55, seed=9); f = n3(ctx, 0.5, 4, 91); hole = ss(0.42, 0.22, f1) * (hash01(cid, 2) > 0.35); b = n3(ctx, 0.05, 4, 92)
    col = mix(c3(0.42, 0.235, 0.145), c3(0.52, 0.335, 0.215), f) * (0.82 + 0.36 * b)[:, None]; col = mix(col, c3(0.13, 0.075, 0.05), hole * 0.8); col = mix(col, col * 1.2, ctx.edge * 0.5); col = mix(col, col * 0.5, ctx.cav * 0.8)
    col, k, hm = lichen_wash(ctx, col, 0.8); return dict(color=np.clip(col * (0.6 + 0.4 * ctx.ao)[:, None], 0, 1), rough=np.full(ctx.n, 0.94), metal=np.zeros(ctx.n), height=K.hf_of(ctx) - 0.35 * hole * (1 - k) + 0.12 * f + hm)


def plaster(ctx, wash=c3(0.74, 0.70, 0.58), old=c3(0.60, 0.53, 0.40), tint=None):
    """lime wash over cement render on brick: flaked to grey render and here and there to brick, black algae from the ledges, damp green foot"""
    P = ctx.P; m = n3(ctx, 0.13, 5, 101); f = n3(ctx, 1.0, 4, 102); z = P[:, 2] - ctx.lo[2]; col = mix(wash, old, ss(0.35, 0.75, n3(ctx, 0.06, 4, 103))) * (0.93 + 0.12 * f)[:, None]
    fl = ss(0.56, 0.60, m + 0.10 * (f - 0.5) + 0.16 * ctx.edge + 0.12 * np.clip(1 - z / 9, 0, 1)); br = ss(0.70, 0.735, m + 0.08 * (f - 0.5) + 0.10 * ctx.edge); col = mix(col, c3(0.47, 0.45, 0.40) * (0.85 + 0.3 * f)[:, None], fl)
    row = np.floor(z / 2.6); uu = (P[:, 0] + P[:, 1]) / 8.0 + 0.5 * (row % 2); j = ss(0.10, 0.03, np.minimum(np.minimum(z / 2.6 % 1, 1 - z / 2.6 % 1), 2.4 * np.minimum(uu % 1, 1 - uu % 1))); brick = mix(c3(0.50, 0.255, 0.16), c3(0.40, 0.36, 0.30), j) * (0.8 + 0.4 * hash01((row * 31 + np.floor(uu)).astype(int), 6))[:, None]
    col = mix(col, brick, br); crk = ss(0.93, 0.985, ridged(P[:, 0] * 0.07, P[:, 1] * 0.07, P[:, 2] * 0.07, 3, seed=104)); col = col * (1 - 0.5 * crk)[:, None]
    st = ss(0.5, 0.75, n3(ctx, 0.35, 4, 105, sz=0.03)); col = mix(col, c3(0.20, 0.205, 0.17), st * 0.45 * (1 - np.clip(ctx.N[:, 2], 0, 1))); g = np.clip(1 - z / 10, 0, 1) * ss(0.35, 0.65, f) + ctx.cav * 0.5; col = mix(col, MOSS * 1.1, np.clip(g, 0, 1) * 0.55)
    return dict(color=np.clip(col * (0.62 + 0.38 * ctx.ao)[:, None], 0, 1), rough=np.full(ctx.n, 0.9), metal=np.zeros(ctx.n), height=K.hf_of(ctx) - 0.10 * fl - 0.22 * br - 0.12 * j * br - 0.08 * crk + 0.02 * f)


def lacquer(ctx, base=c3(0.375, 0.085, 0.055), light=c3(0.50, 0.225, 0.155)):
    """red-painted timber, sun-faded, flaking along the grain"""
    o = wood_old(ctx); m = n3(ctx, 0.35, 5, 111); g = fbm(ctx.L[:, 0] * 0.12, ctx.L[:, 1] * 2.5, ctx.L[:, 2] * 2.5, 3, seed=112); p = ss(0.62, 0.55, m + 0.16 * g + 0.30 * ctx.edge)
    c = mix(base, light, ss(0.4, 0.7, n3(ctx, 0.12, 4, 113))) * (0.9 + 0.2 * g)[:, None] * (0.6 + 0.4 * ctx.ao)[:, None]; c = mix(c, c * 0.45, ctx.cav * 0.7)
    o['color'] = mix(o['color'], c, p); o['rough'] = o['rough'] * (1 - p) + 0.55 * p; o['height'] = o['height'] * (1 - 0.6 * p) + 0.05 * p + 0.0; return o


def terracotta(ctx, base=c3(0.47, 0.235, 0.145), dark=c3(0.30, 0.165, 0.11)):
    f = n3(ctx, 0.9, 4, 121); sd = np.array([float(p.get('tone', 0.5)) for p in ctx.parts])[ctx.part]; col = mix(base, dark, np.clip(0.75 * f + 0.7 * (sd - 0.5), 0, 1)) * (0.9 + 0.2 * n3(ctx, 3.0, 2, 122))[:, None]
    col = mix(col, col * 1.25, ctx.edge * 0.5); col = mix(col, col * 0.45, ctx.cav * 0.8); col, k, hm = lichen_wash(ctx, col, 0.75); return dict(color=np.clip(col * (0.6 + 0.4 * ctx.ao)[:, None], 0, 1), rough=np.full(ctx.n, 0.88), metal=np.zeros(ctx.n), height=K.hf_of(ctx) + 0.04 * f + hm)


def flat(col, rough=0.8, metal=0.0, var=0.2, f=1.0, spec=0):
    col = np.asarray(col, np.float32)
    def sh(ctx):
        n = n3(ctx, f, 4, 131); return dict(color=np.clip(col * (1 - var + 2 * var * n)[:, None] * (0.6 + 0.4 * ctx.ao)[:, None], 0, 1), rough=np.full(ctx.n, rough), metal=np.full(ctx.n, metal), height=K.hf_of(ctx) + 0.03 * n)
    return sh


def brass(ctx):
    f = n3(ctx, 0.8, 4, 141); col = mix(c3(0.60, 0.44, 0.18), c3(0.27, 0.21, 0.11), ss(0.3, 0.65, f)); col = mix(col, c3(0.22, 0.36, 0.28), ctx.cav * 0.6); return dict(color=col * (0.6 + 0.4 * ctx.ao)[:, None], rough=0.38 + 0.3 * f, metal=np.full(ctx.n, 0.8), height=K.hf_of(ctx) + 0.01 * f)
