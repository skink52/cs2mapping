"""Materials of the rebuilt vehicles (p_veh_*.py): painted aircraft skin with panel gaps, lap seams, rivet rows, hatches with screws,
quilting between the frames, soot and oil laid along the airflow, foot-worn metal, wind-shield glass, tyres, burnt metal, decks.

A part describes what lies on it in its own coordinates (see Fields): lines = [dict(ax, at, al, st, ...)], hatches = [dict(...)],
wear = [(x, y, z, radius, amount)], soot = [(x, y, z, length, radius, amount)]. Everything is painted from code; heights in units."""
import numpy as np
import shaders as S
from shaders import _c, mix, ao_tint
from noise import fbm, ridged, cells, hash01, smoothstep

BLACK = _c(.035, .034, .032)
ALU = _c(.62, .63, .63)
PRIMER = _c(.47, .49, .24)          # zinc chromate


def uv(ctx):
    """chart coordinates in units, in the grid's own (u, v) order whatever way the packer turned the chart"""
    ci = ctx.chart_info; rot = np.array([c.get('rot', False) for c in ci])[ctx.chart]; k = np.array([c.get('k', 1.0) for c in ci])[ctx.chart]
    w = np.array([c['w'] for c in ci])[ctx.chart] / k; h = np.array([c['h'] for c in ci])[ctx.chart] / k; a, b = ctx.S[:, 0] / k, ctx.S[:, 1] / k
    return np.where(rot, b, a), np.where(rot, a, b), np.where(rot, h, w), np.where(rot, w, h)


def edge_wear(ctx, r=.55):
    """distance to the chart border as edge wear: right for boxes and plates, whose charts end at their edges"""
    u, v, w, h = uv(ctx); return smoothstep(r, 0, np.minimum(np.minimum(u, w - u), np.minimum(v, h - v)))


def nz(P, s, o=3, seed=0, sz=None): return fbm(P[:, 0] * (s if np.isscalar(s) else s[0]), P[:, 1] * (s if np.isscalar(s) else s[1]), P[:, 2] * (s if np.isscalar(s) else s[2]), o, seed=seed)


class Fields:
    """seams, rivets, hatches, per-panel tone and quilting of the parts that define them"""
    def __init__(self, ctx, px):
        n = ctx.n; self.h = np.zeros(n, np.float32); self.groove = np.zeros(n, np.float32); self.rivet = np.zeros(n, np.float32); self.hatch = np.zeros(n, np.float32); self.quilt = np.zeros(n, np.float32)
        pid = np.zeros(n, np.int64); P = ctx.P; u, v, _, _ = uv(ctx); aa = 0.5 / px
        for p in np.unique(ctx.part):
            pt = ctx.parts[p]; L, H = pt.get('lines', ()), pt.get('hatches', ())
            if not L and not H: continue
            s = np.nonzero(ctx.part == p)[0]; q = P[s]; C = dict(x=q[:, 0], y=q[:, 1], z=q[:, 2], a=np.abs(q[:, 1]), u=u[s], v=v[s], r=np.hypot(q[:, 1], q[:, 2]))
            for ln in L:
                c = C[ln['ax']]; at = np.sort(np.asarray(ln['at'], float)); m = np.ones(len(s), bool)
                for ax, lo, hi in ln.get('rng', ()): m &= (C[ax] > lo) & (C[ax] < hi)
                i = np.clip(np.searchsorted(at, c), 1, len(at) - 1) if len(at) > 1 else np.zeros(len(s), int)
                if len(at) > 1: i = np.where(c - at[i - 1] < at[i] - c, i - 1, i)
                d = np.abs(c - at[i]); st = ln.get('st', 'lap')
                if st != 'rivet':
                    w = ln.get('w', .16 if st == 'lap' else .3); g = np.clip((w + aa - d) / (2 * aa), 0, 1) * m; dp = ln.get('d', .10 if st == 'lap' else .30)
                    self.groove[s] = np.maximum(self.groove[s], g * (.6 if st == 'lap' else 1.)); self.h[s] = np.minimum(self.h[s], -g * dp)
                    if st == 'lap': self.h[s] += .035 * smoothstep(1.6, 0, c - at[i]) * (c > at[i]) * m
                if ln.get('cell', st != 'rivet'): pid[s] = np.where(m, (pid[s] * 131 + np.searchsorted(at, c) + 7), pid[s])
                sp = ln.get('sp', 2.4)
                if sp and 'al' in ln:
                    al = C[ln['al']]; ra = (al / sp + .5) % 1 * sp - sp / 2; rr = ln.get('r', .42)
                    for off in (ln.get('off', (1.1,) if st != 'rivet' else (0.,))):
                        for o in ({off, -off} if ln.get('both', True) else {off}):
                            b = np.clip(1 - (((c - at[i]) - o) ** 2 + ra ** 2) / rr ** 2, 0, 1) * m; self.rivet[s] = np.maximum(self.rivet[s], b)
                if ln.get('q'):                                        # the skin bellies slightly between the lines
                    k = np.clip(np.searchsorted(at, c), 1, len(at) - 1); t = np.clip((c - at[k - 1]) / np.maximum(at[k] - at[k - 1], 1e-3), 0, 1); self.quilt[s] += ln['q'] * np.sin(np.pi * t) * m
            for ht in H:
                a, b = C[ht['ax'][0]] - ht['c'][0], C[ht['ax'][1]] - ht['c'][1]; m = np.ones(len(s), bool)
                for ax, lo, hi in ht.get('rng', ()): m &= (C[ax] > lo) & (C[ax] < hi)
                hw, hh = ht['s']; r = min(ht.get('r', 1.5), hw, hh); dx, dy = np.abs(a) - hw + r, np.abs(b) - hh + r; sd = np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) + np.minimum(np.maximum(dx, dy), 0) - r
                g = np.clip((ht.get('w', .22) + aa - np.abs(sd)) / (2 * aa), 0, 1) * m; self.groove[s] = np.maximum(self.groove[s], g); self.h[s] = np.minimum(self.h[s], -g * .22); ins = (sd < 0) & m; self.hatch[s] = np.maximum(self.hatch[s], ins)
                pid[s] = np.where(ins, 991 + int(abs(ht['c'][0] * 7 + ht['c'][1] * 13)), pid[s]); sp = ht.get('sp', 3.0)
                if sp:
                    e = np.where(dx > dy, b, a); ra = (e / sp + .5) % 1 * sp - sp / 2; bmp = np.clip(1 - ((sd + .95) ** 2 + ra ** 2) / .42 ** 2, 0, 1) * m; self.rivet[s] = np.maximum(self.rivet[s], bmp * .8)
        self.pid = pid; self.tone = hash01(pid, 5).astype(np.float32); self.h = self.h + .13 * np.sqrt(np.clip(self.rivet, 0, 1)) + self.quilt


def _near(ctx, key):
    """max of (1 - dist / r) x amount over the part's marked spots; mirrored spots count on both sides"""
    out = np.zeros(ctx.n, np.float32)
    for p in np.unique(ctx.part):
        L = ctx.parts[p].get(key, ())
        if not L: continue
        s = np.nonzero(ctx.part == p)[0]; q = ctx.P[s]
        for x, y, z, r, k in L: out[s] = np.maximum(out[s], k * np.clip(1 - np.sqrt((q[:, 0] - x) ** 2 + (np.abs(q[:, 1]) - abs(y)) ** 2 + (q[:, 2] - z) ** 2) / r, 0, 1))
    return out


def _plume(ctx, key='soot'):
    """exhaust and oil plumes: start at (x, |y|, z), run aft L units, spread from r and sink"""
    out = np.zeros(ctx.n, np.float32)
    for p in np.unique(ctx.part):
        L = ctx.parts[p].get(key, ())
        if not L: continue
        s = np.nonzero(ctx.part == p)[0]; q = ctx.P[s]
        for x, y, z, ln, r, k in L:
            t = (x - q[:, 0]) / ln; rr = r * (1 + 1.3 * np.clip(t, 0, 1)); d = np.sqrt(((np.abs(q[:, 1]) - abs(y)) / rr) ** 2 + ((q[:, 2] - z + r * 1.2 * np.clip(t, 0, 1)) / rr) ** 2)
            out[s] = np.maximum(out[s], k * smoothstep(-.03, .02, t) * (1 - smoothstep(.15, 1, t)) * smoothstep(1.25, .2, d))
    return out


def paint(ctx, base, rough=.62, wear=1.0, dirt=1.0, mud=0.0, mudz=0.0, chip_to=ALU, fade=.3, streak=1.0, fields=True, seed=0, primer=PRIMER, rust=0.0, metalwear=.85):
    """weathered paint on metal. base: colour (3,) or per texel (n, 3)"""
    P, N = ctx.P, ctx.N; px = ctx.d; F = Fields(ctx, px) if fields else None; col = np.broadcast_to(np.asarray(base, np.float32), (ctx.n, 3)).copy()
    n1 = nz(P, .02, 4, 11 + seed); n2 = nz(P, .16, 4, 12 + seed); n3 = nz(P, .9, 3, 13 + seed); up = np.clip(N[:, 2], 0, 1); g = groove = np.zeros(ctx.n, np.float32); riv = g; h = .012 * n3
    if F is not None: col *= (.955 + .09 * F.tone[:, None]); groove, riv = F.groove, F.rivet; h = h + F.h
    col = mix(col, col * 1.13 + .035, fade * (.35 + .65 * up) * np.clip(.6 + n1, 0, 1)); col *= (1 + .05 * n2 + .035 * n3)[:, None]
    r = rough + .07 * n1 + .05 * n2 - .1 * _near(ctx, 'wear') + .08 * up; met = np.zeros(ctx.n, np.float32)
    # grime: in the seams, washed down from them, long smears with the airflow
    if streak:
        air = smoothstep(.12, .62, nz(P, (.012, .28, .28), 4, 21 + seed)); rain = smoothstep(.05, .75, nz(P, (.13, .13, .010), 5, 22 + seed)) * (1 - np.abs(N[:, 2])) ** 1.5
        col = mix(col, col * _c(.60, .56, .48), np.clip(.34 * air + .30 * rain, 0, .7) * dirt * streak)
    col = mix(col, col * _c(.34, .31, .27), np.clip(groove * .85 + smoothstep(.35, .95, 1 - ctx.ao) * .55 * dirt, 0, .9)); col = mix(col, col * .72, np.clip(riv * 3, 0, 1) * (1 - np.clip(riv * 1.6, 0, 1)) * .5)
    # paint gone: rivet heads, edges of panels, where hands and boots go
    w = _near(ctx, 'wear'); k = n3 * .5 + .5 * n2; bare = smoothstep(.50, .62, k + .55 * w + .10 * ctx.edge) * (w > 0) * wear
    chips = smoothstep(.60, .70, k * .9 + .5 * n1 + .30 * np.clip(groove + riv, 0, 1)) * wear; ring = smoothstep(.44, .60, k + .55 * w) * (w > 0) * wear
    col = mix(col, primer * (.9 + .2 * n3[:, None]), np.clip(np.maximum(ring, chips * .8) - bare, 0, 1) * .75); b = np.maximum(bare, chips * .55); col = mix(col, np.asarray(chip_to) * (.86 + .2 * n2[:, None]), b); met = np.maximum(met, b * metalwear); r = r - .22 * b; h = h - .02 * b
    if rust: rs = smoothstep(.25, .7, n2 * .6 + n1 * .5 + .35 * np.clip(groove + b, 0, 1)) * rust; col = mix(col, mix(_c(.36, .19, .10), _c(.22, .12, .075), n3 * .5 + .5), rs); met *= (1 - rs); r = r * (1 - rs) + .9 * rs
    so = np.clip(_plume(ctx) * (1.0 + .5 * nz(P, (.02, .2, .2), 3, 31)), 0, 1); col = mix(col, BLACK * (1.1 + .5 * n2[:, None]), np.clip(so, 0, .93)); r = r * (1 - so) + .88 * so; met *= 1 - so
    oil = np.clip(_plume(ctx, 'oil') * (.7 + 1.1 * nz(P, (.015, .5, .5), 3, 32)), 0, 1); col = mix(col, col * _c(.36, .28, .20), oil * .9); r = r * (1 - oil * .6) + .22 * oil * .6
    if mud:
        z = P[:, 2] - mudz; m = np.clip(smoothstep(mud, mud * .15, z + n2 * mud * .45) * .75 + smoothstep(.30, .62, n3 * .7 + .3 * n2) * smoothstep(mud * 1.9, mud * .5, z) * .8 + .35 * smoothstep(-.3, -.9, N[:, 2]) * smoothstep(.0, .5, n2), 0, 1)
        col = mix(col, mix(_c(.36, .29, .20), _c(.21, .155, .10), n1 + .5), m * .92); r = r * (1 - m) + .88 * m; met *= 1 - m; h = h + m * (.05 + .06 * n3)
    return dict(color=np.clip(ao_tint(col, ctx, .35), 0, 1), rough=np.clip(r, .12, 1), metal=np.clip(met, 0, 1), height=h)


def blotch(P, seed, s=.011, zs=.018): return nz(P, (s, s, zs), 3, seed)


def windows(ctx, out):
    """from LOD2 on the round windows and panes are painted: discs / blocks given by the part"""
    P = ctx.P
    for p in np.unique(ctx.part):
        for x, z, r in ctx.parts[p].get('discs', ()):
            s = (ctx.part == p) & ((P[:, 0] - x) ** 2 + (P[:, 2] - z) ** 2 < r * r); out['color'][s] = _c(.10, .12, .13); out['rough'][s] = .2
        for u0, u1, v0, v1 in ctx.parts[p].get('panes', ()):
            u, v, _, _ = uv(ctx); s = (ctx.part == p) & (u > u0) & (u < u1) & (v > v0) & (v < v1); out['color'][s] = _c(.11, .135, .15); out['rough'][s] = .15; out['metal'][s] = 0
    return out


def glass(ctx, tint=_c(.20, .25, .26), a=.17, dust=1.0):
    """acrylic: opacity in the metal channel (the glass atlas is translucent). Dust gathers low and in the corners, wiped in the middle"""
    P = ctx.P; u, v, w, h = uv(ctx); e = np.hypot(u / w - .5, v / h - .5) * 2; n = nz(P, .12, 4, 41); f = nz(P, 1.3, 3, 42)
    d = np.clip(smoothstep(.45, 1.08, e + .28 * n) * .75 + smoothstep(.25, .7, n) * .25 + smoothstep(.45, .7, f) * .10, 0, 1) * dust
    return dict(color=mix(tint, _c(.46, .43, .35), d), rough=.05 + .5 * d, metal=np.clip(a + .45 * d, 0, 1), height=.004 * n)


def rubber(ctx, tread=True):
    """tyre: chart u round the wheel, v across; blocks on the crown, ribbed walls"""
    P = ctx.P; u, v, w, h = uv(ctx); n = nz(P, .5, 3, 51); hgt = .02 * n; t = v / h; crown = smoothstep(.30, .36, t) * smoothstep(.70, .64, t)
    if tread: z = np.abs((u / 3.2 + 1.2 * np.abs(t - .5)) % 1 - .5) * 2; gv = np.maximum(smoothstep(.30, .15, z), smoothstep(.035, .02, np.abs(np.abs(t - .5) - .07))) * crown; hgt = hgt - .28 * gv
    else: gv = np.max([smoothstep(.02, .01, np.abs(t - q)) for q in (.42, .5, .58)], 0); hgt = hgt - .2 * gv
    col = _c(.085, .083, .08) * (1 + .3 * n[:, None]); m = np.clip(smoothstep(.05, .6, nz(P, .18, 4, 52) + .35 * gv) * .9 + gv * .4, 0, 1); col = mix(col, _c(.34, .28, .20), m * .85)
    return dict(color=np.clip(ao_tint(col, ctx, .5), 0, 1), rough=.86 + .08 * n, metal=0 * n, height=hgt)


def steel(ctx, base=_c(.23, .235, .235), rough=.42, wear=1.0, oily=.3):
    """machined / parkerised steel, bright on the edges, oily film"""
    P = ctx.P; n = nz(P, .4, 4, 61); f = nz(P, 2.2, 2, 62); e = edge_wear(ctx, .35) * smoothstep(-.1, .4, n) * wear; col = np.broadcast_to(base, (ctx.n, 3)) * (1 + .18 * n[:, None]); col = mix(col, _c(.62, .61, .59), e * .75)
    o = smoothstep(.1, .5, n + .4 * (1 - ctx.ao)) * oily; col = mix(col, col * .45, o)
    return dict(color=np.clip(ao_tint(col, ctx, .4), 0, 1), rough=np.clip(rough + .12 * f - .12 * e - .1 * o, .1, 1), metal=np.clip(.8 + .1 * e - .3 * o, 0, 1), height=.012 * f)


def fabric(ctx, base=_c(.30, .32, .23), worn=1.0):
    P = ctx.P; u, v, w, h = uv(ctx); wv = np.cos(u * 6.5) * np.cos(v * 6.5); n = nz(P, .12, 4, 71); f = nz(P, .7, 3, 72); ed = np.minimum(np.minimum(u, w - u), np.minimum(v, h - v)); st = smoothstep(.22, .05, np.abs(ed - .9)) * (np.cos(u * 9) * np.cos(v * 9) > -.2) * (np.minimum(w, h) > 6)
    col = np.broadcast_to(base, (ctx.n, 3)) * (1 + .12 * n[:, None] + .05 * wv[:, None]); col = mix(col, col * .5, smoothstep(.1, .6, f * .6 + n) * .5 * worn); col = mix(col, col * 1.35 + .03, smoothstep(.3, .7, -n) * .3); col = mix(col, col * .6, st * .7)
    return dict(color=np.clip(ao_tint(col, ctx, .55), 0, 1), rough=.93 + 0 * n, metal=0 * n, height=.03 * wv + .10 * f - .06 * st)


def deckplate(ctx, base=_c(.34, .36, .33), pitch=2.6, mud=1.0):
    """non-slip floor: raised diamond bars, worn bright down the middle, mud trodden in; the part's lines give panel joints"""
    P = ctx.P; F = Fields(ctx, ctx.d); a, b = P[:, 0] / pitch, P[:, 1] / pitch; q = (np.floor(a) + np.floor(b)) % 2; x, y = a % 1 - .5, b % 1 - .5; s = np.where(q > 0, np.hypot((x + y) * .75, (x - y) * 2.6), np.hypot((x - y) * .75, (x + y) * 2.6)); bar = smoothstep(.5, .32, s) if ctx.d > 1.5 else 0 * a
    n = nz(P, .05, 4, 81); f = nz(P, .5, 3, 82); mid = smoothstep(46, 8, np.abs(P[:, 1])); wr = smoothstep(.15, .65, f * .5 + .5 + .25 * n - .45 * (1 - mid)) * bar; m = smoothstep(.0, .55, n + .35 * f + .2 * (1 - bar)) * mud
    col = np.broadcast_to(base, (ctx.n, 3)) * (.9 + .2 * F.tone[:, None] + .1 * n[:, None]); col = mix(col, _c(.55, .55, .53), wr * .7); col = mix(col, _c(.27, .21, .14) * (1 + .3 * f[:, None]), m * .8); col = mix(col, col * .35, F.groove * .8)
    return dict(color=np.clip(ao_tint(col, ctx, .5), 0, 1), rough=np.clip(.62 - .25 * wr + .28 * m, .2, 1), metal=wr * .7 * (1 - m), height=.12 * bar * (1 - .5 * m) + F.h)


def panel_black(ctx, base=_c(.10, .115, .11)):
    """instrument panel: rows of dials with white marks and needles, placed by the part's dials = [(u, v, r)] on the chart; toggles in between"""
    u, v, w, h = uv(ctx); P = ctx.P; n = nz(P, .6, 3, 91); col = np.broadcast_to(base, (ctx.n, 3)) * (1 + .15 * n[:, None]); hgt = 0 * n; r_ = .6 + .08 * n; em = 0 * n
    for p in np.unique(ctx.part):
        for i, (a, b, r) in enumerate(ctx.parts[p].get('dials', ())):
            s = (ctx.part == p); dx, dy = u - a, v - b; d = np.hypot(dx, dy); th = np.arctan2(dy, dx); face = s & (d < r * .86); col[face] = _c(.03, .032, .035); r_ = np.where(face, .14, r_)
            tick = face & (d > r * .62) & (np.abs((th / (2 * np.pi) * 12) % 1 - .5) > .38); col[tick] = _c(.80, .80, .74); na = hash01(np.array([i * 7 + int(p)]), 3)[0] * 5.2 - 2.6; nd = face & (np.abs(dx * np.sin(na) - dy * np.cos(na)) < max(.07 * r, .10)) & (dx * np.cos(na) + dy * np.sin(na) > -.15 * r) & (d < r * .7); col[nd] = _c(.86, .82, .70)
            bz = s & (d >= r * .86) & (d < r * 1.08); col[bz] = _c(.20, .21, .20); hgt = np.where(bz, .25, np.where(face, -.12, hgt))
        for a, b, r, c in ctx.parts[p].get('lamps', ()): s = (ctx.part == p) & (np.hypot(u - a, v - b) < r); col[s] = _c(*c); hgt = np.where(s, .2, hgt); r_ = np.where(s, .25, r_)
    return dict(color=np.clip(ao_tint(col, ctx, .4), 0, 1), rough=r_, metal=0 * n, height=hgt)


def burnt(ctx, base=_c(.25, .28, .20), k=1.0, ash=.6, rustc=1.0, alu=False, fields=True):
    """burnt-out skin: paint left only in patches, scale and rust (or dull melted aluminium), white ash on ledges, soot under them"""
    P, N = ctx.P, ctx.N; F = Fields(ctx, ctx.d) if fields else None; b = np.broadcast_to(np.asarray(base, np.float32), (ctx.n, 3)); n1 = nz(P, .018, 4, 101); n2 = nz(P, .11, 4, 102); n3 = nz(P, .75, 4, 103); up = np.clip(N[:, 2], 0, 1)
    left = smoothstep(.12, .34, n1 * .9 + n2 * .5 - .62 * (k - .5) * 1.0); scale = mix(_c(.12, .10, .09), _c(.33, .185, .105), smoothstep(-.35, .5, n2 + .5 * n3)); scale = mix(scale, _c(.47, .27, .14), smoothstep(.30, .75, n3 + .3 * n1) * .8 * rustc)
    if alu: scale = mix(_c(.150, .143, .137), _c(.335, .325, .31), smoothstep(-.7, .9, n2 * .6 + .7 * n3)); scale = mix(scale, BLACK * 1.8, smoothstep(-.35, .6, n1 + .3 * n2) * .75)
    col = mix(scale, b * (.80 + .2 * n3[:, None]) * .8, left); col = mix(col, BLACK * 1.3, smoothstep(.05, .5, nz(P, (.05, .05, .025), 4, 104)) * .72 * (1 - .4 * up)); a = smoothstep(.55, .95, up) * smoothstep(-.05, .45, n2 + .3 * n1) * ash; col = mix(col, _c(.50, .48, .45) * (1 + .15 * n3[:, None]), a * .75)
    h = .05 * n3 * (1 - left) + .02 * n2 + .05 * a; g = np.zeros(ctx.n)
    if F is not None: h = h + F.h; g = F.groove; col = mix(col, col * .4, g * .8)
    e = edge_wear(ctx, .4) * smoothstep(-.1, .5, n3); col = mix(col, _c(.42, .24, .13) if not alu else _c(.55, .55, .54), e * .55)
    return dict(color=np.clip(ao_tint(col, ctx, .5), 0, 1), rough=np.clip(.86 - .12 * left + .06 * n3, .3, 1), metal=np.clip((1 - left) * (.18 if not alu else .5) * (1 - a), 0, 1), height=h)


def moss(ctx, out, amt=1.0, zref=None, h=60.0):
    """jungle damp: green film and moss on ledges and low down"""
    P, N = ctx.P, ctx.N; n = nz(P, .09, 4, 111); f = nz(P, .8, 3, 112); up = np.clip(N[:, 2], 0, 1); z = (P[:, 2] - (ctx.lo[2] if zref is None else zref)) / h
    m = np.clip(smoothstep(.12, .5, n + .35 * up + .35 * np.clip(1 - z, 0, 1) - .25), 0, 1) * amt * (.35 + .65 * np.maximum(up, np.clip(1 - z, 0, 1))); c = mix(_c(.13, .18, .065), _c(.29, .33, .13), f * .5 + .5)
    out['color'] = mix(out['color'], c, m * .8); out['rough'] = out['rough'] * (1 - m) + .92 * m; out['metal'] = out['metal'] * (1 - m); out['height'] = out['height'] + m * (.05 + .08 * f); return out


GLASS_ATLAS = dict(size=256, fixed=True, translucent=True, metal=False, fill=.8, alpha=lambda b: b['metal'])
