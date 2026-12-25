"""Procedural TILING materials for mg_monsoon's props (playtest 1, finding 16), where CS2 has no stock material that fits.
Each is generated once and shared by every prop that maps a chart material onto it (a stock.py key plus a stock.GENERATORS hook,
so build_prop writes it on first use in a run), at a fixed texel density:

  mv_bamboo                             1024 px over 32 u (0.8 m): 32 px/u = 1280 px/m. u round the culm, v along it; two
                                        internodes per tile. Posts, poles, fences, stakes.
  mv_sandstone_lichen / _moss / _dark / _laterite   2048 px over 128 u (3.2 m): 16 px/u = 640 px/m, box-projected. Khmer temple blocks (the
                                        joints are real geometry, so the texture has none).

Noise: periodic fractal value noise (tnoise), so every texture tiles in both directions. Normals from height with
bake.height_to_normal (np.roll: periodic), OpenGL +Y up like the baked atlases.

Also the waterfall material fix (overhaul 2): `python tools/mv_tiles.py waterfall` writes an addon override of de_anubis water_falling02.vmat
(its textures are gone from the game) with mg_kohztec_course's waterfall texture; see waterfall_fix. AI-generated (Claude) for skink52.
"""
import os
import numpy as np
from PIL import Image
import stock, bake, modelio

PREFIX = stock.PREFIX
REL = 'materials/models/%s/tile' % PREFIX


def tnoise(res, fu, fv, octaves, seed, gain=0.5):
    """periodic fractal value noise (res x res): octave k is a random (fv*2^k, fu*2^k) lattice upsampled cubically with wrap-around,
    so it tiles in both directions; fu != fv stretches it (fv small = streaks running down the image). ~zero mean, unit std"""
    from scipy import ndimage
    rng = np.random.RandomState(seed)
    out = np.zeros((res, res)); amp = 1.0
    for k in range(octaves):
        gu, gv = max(1, int(fu * 2 ** k)), max(1, int(fv * 2 ** k))
        if gu > res or gv > res: break
        g = rng.rand(gv, gu)
        # cubic upsampling with wrap-around (grid_mode: pixel-edge aligned, so the result tiles exactly)
        big = ndimage.zoom(g, (res / gv, res / gu), order=3, mode='grid-wrap', grid_mode=True)
        out += amp * big[:res, :res]
        amp *= gain
    out -= out.mean()
    return out / (out.std() + 1e-9)


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def _save(name, color, rough, height, ao, d, strength=1.0, comment=''):
    def outdir_fn(outdir):
        dd = os.path.join(outdir, REL); os.makedirs(dd, exist_ok=True)
        nrm = bake.height_to_normal(height, d, strength)
        tex = {}
        for k, arr in (('color', color), ('normal', nrm * 0.5 + 0.5), ('rough', rough), ('ao', ao)):
            Image.fromarray(modelio.to8(arr)).save(os.path.join(dd, '%s_%s.png' % (name, k)), optimize=True)
            tex[k] = '%s/%s_%s.png' % (REL, name, k)
        modelio.write_vmat(outdir, '%s/%s.vmat' % (REL, name), tex, comment='mg_monsoon %s (procedural tiling material, AI-generated) %s' % (name, comment))
    return outdir_fn


def bamboo(res=1024, S=32.0, seed=11):
    """weathered dry bamboo culm: straw-grey to tan with a faint green-yellow cast, fine lengthwise fibres, two nodes per tile
    (raised ring, a dark sheath scar just above it, a paler band), grey lichen flecks, grime in the grooves"""
    y, x = np.mgrid[0:res, 0:res] / float(res)
    U, V = x, y                                                   # U round the culm, V along it (image rows)
    fib = tnoise(res, 64, 1, 4, seed + 1)                         # fibres: fine across, long along
    fib2 = tnoise(res, 128, 4, 3, seed + 2)
    blot = tnoise(res, 3, 2, 5, seed + 3)
    fleck = tnoise(res, 48, 48, 3, seed + 4)
    vn = (V * 2 + 0.02 * np.sin(2 * np.pi * U)) % 1.0
    dn = np.abs(vn - 0.5) * 2 * (S / 2)                           # distance to the node line in units
    ridge = np.exp(-(dn / 0.9) ** 2)
    groove = np.exp(-((dn - 1.4) / 0.45) ** 2) * (vn > 0.5)       # scar on one side of the ring only
    band = np.exp(-(dn / 2.0) ** 2)
    tan = np.array([0.62, 0.55, 0.38]); grey = np.array([0.52, 0.50, 0.44]); green = np.array([0.48, 0.50, 0.32])
    t1 = ss(-1.2, 1.2, blot)[..., None]
    col = grey * (1 - t1) + tan * t1
    col = col * (1 - 0.15 * ss(0.3, 1.8, -blot))[..., None] + green * 0.12 * ss(0.5, 2.0, blot)[..., None]
    col = col * (0.94 + 0.05 * fib[..., None] + 0.02 * fib2[..., None])
    col = col * (1 + 0.08 * band[..., None]) * (1 - 0.4 * groove[..., None]) * (1 - 0.1 * ridge[..., None])
    lichen = ss(1.9, 2.6, fleck + 0.3 * blot)
    col = col * (1 - 0.35 * lichen[..., None]) + np.array([0.62, 0.63, 0.58]) * 0.35 * lichen[..., None]
    col = np.clip(col, 0, 1)
    h = 0.05 * fib + 0.02 * fib2 + 0.5 * ridge - 0.3 * groove + 0.04 * lichen
    rough = np.clip(0.50 + 0.10 * ss(0, 2, -blot) + 0.25 * groove + 0.2 * lichen - 0.03 * fib, 0, 1)
    ao = np.clip(1 - 0.35 * groove - 0.06 * ss(0, 2, -fib), 0, 1)
    return _save('mv_bamboo', col, rough, h, ao, d=res / S, strength=1.0, comment='(culm, %d px over %g u)' % (res, S))


def sandstone(variant='lichen', res=2048, S=128.0, seed=21):
    """weathered Angkor sandstone surface without joints (the blocks are real geometry): grey-beige stone with a fine grain and
    faint bedding, eroded hollows, pores, patches of black lichen that run down in rain stains (image v = down on walls in box
    mode), white crustose lichen rosettes; 'moss' adds olive moss in the hollows, 'dark' is older, more stained stone"""
    grain = tnoise(res, 256, 256, 3, seed + 1)
    mid = tnoise(res, 8, 8, 6, seed + 2)
    big = tnoise(res, 2, 2, 4, seed + 3)
    bed = tnoise(res, 1, 24, 3, seed + 4)                        # bedding: bands across v
    drip = tnoise(res, 24, 2, 5, seed + 5)                       # long streaks down v
    pits = tnoise(res, 512, 512, 1, seed + 6)
    rose = tnoise(res, 32, 32, 3, seed + 7)
    patch = tnoise(res, 4, 4, 5, seed + 8)
    base = {'lichen': np.array([0.52, 0.50, 0.44]), 'moss': np.array([0.50, 0.49, 0.42]), 'dark': np.array([0.40, 0.40, 0.35]),
            'laterite': np.array([0.52, 0.36, 0.27])}[variant]
    warm = np.array([0.56, 0.49, 0.41]); cool = np.array([0.45, 0.47, 0.43])
    tw = ss(-1.5, 1.5, big)[..., None]
    col = cool * (1 - tw) + warm * tw
    col = (0.5 * col + 0.5 * base) if variant != 'laterite' else base * (0.9 + 0.2 * tw)
    col = col * (0.92 + 0.07 * grain[..., None] + 0.06 * mid[..., None] + 0.03 * bed[..., None])
    # black lichen: patches, and stains running down from them
    thr = {'lichen': 0.6, 'moss': 0.9, 'dark': 0.2, 'laterite': 0.8}[variant]
    black = np.maximum(ss(thr, thr + 0.8, patch + 0.35 * mid), 0.7 * ss(thr + 0.6, thr + 1.6, drip + 0.5 * patch))
    col = col * (1 - 0.42 * black[..., None])
    pit = ss(2.0, 2.8, pits) * ss(-0.5, 0.8, mid)
    if variant == 'laterite':      # laterite is vesicular: dense small holes everywhere
        pit = np.maximum(pit, ss(0.9, 1.6, tnoise(res, 160, 160, 2, seed + 9)))
    col = col * (1 - 0.4 * pit[..., None])
    white = ss(1.7, 2.3, rose + 0.3 * mid) * (1 - black)
    col = col * (1 - 0.5 * white[..., None]) + np.array([0.80, 0.80, 0.74]) * 0.5 * white[..., None]
    moss = np.zeros((res, res))
    if variant == 'moss':
        moss = ss(-0.2, 0.9, -mid * 0.7 - big * 0.3 + 0.35 * patch) * (0.75 + 0.25 * ss(-1, 1, grain))
        mcol = np.array([0.29, 0.33, 0.19]) * (0.85 + 0.15 * grain[..., None])
        col = col * (1 - moss[..., None]) + mcol * moss[..., None]
    col = np.clip(col, 0, 1)
    h = 0.09 * grain + 0.45 * mid + 0.3 * big + 0.06 * bed - 0.5 * pit + 0.25 * moss + 0.05 * white
    rough = np.clip(0.80 + 0.05 * grain + 0.08 * moss - 0.05 * black + 0.05 * pit, 0, 1)
    ao = np.clip(1 - 0.35 * pit - 0.18 * ss(0.0, 1.5, -mid), 0, 1)
    return _save('mv_sandstone_%s' % variant, col, rough, h, ao, d=res / S, strength=0.6, comment='(Khmer sandstone, %d px over %g u)' % (res, S))


def psp(res=2048, S=228.0, seed=41):
    """pierced steel planking (M8A1 landing mat, 1968): six planks 38 u (15 in) wide across the tile, running along v; each plank has
    three rows of round lightening holes with pressed flanges (a raised ring), two pressed ribs between the rows, a hooked edge and a
    slot edge (dark joint lines); olive-drab paint worn bright on the ribs and flange rims, rust in the joints and round the holes, red
    laterite mud packed in the holes and smeared along the joints, tyre-dark streaks along the planks. 2048 px over 228 u: 9 px/u
    (360 px/m, 4.5 x the baked pad's 80). Tiles in both directions (hole pitch 228/40 along the plank)."""
    y, x = np.mgrid[0:res, 0:res] / float(res)
    U, V = x * S, y * S                                           # units: U across the planks, V along them
    W = 38.0; pu = U % W                                          # position across a plank
    pitch = S / 40.0; pv = V % pitch
    rows = np.array([W * 0.22, W * 0.5, W * 0.78])
    dr = np.min(np.abs(pu[..., None] - rows), -1)                 # distance across to the nearest hole row
    dv = np.abs(pv - pitch / 2)
    rr = np.hypot(dr, dv * 1.0)
    R = 1.75
    hole = rr < R
    flange = np.exp(-((rr - R - 0.45) / 0.35) ** 2)               # the pressed ring round each hole
    ribs = np.array([W * 0.36, W * 0.64])
    rib = np.exp(-(np.min(np.abs(pu[..., None] - ribs), -1) / 0.6) ** 2)
    edge = np.minimum(pu, W - pu)
    joint = np.exp(-(edge / 0.35) ** 2)
    hook = np.exp(-((edge - 1.0) / 0.5) ** 2)
    n1 = tnoise(res, 6, 6, 5, seed + 1); n2 = tnoise(res, 32, 32, 3, seed + 2); n3 = tnoise(res, 2, 12, 4, seed + 3)
    streak = tnoise(res, 24, 1, 4, seed + 4)                      # tyre / skid streaks along the planks (v)
    od = np.array([0.27, 0.29, 0.19]); od_lt = np.array([0.36, 0.37, 0.26]); steel = np.array([0.46, 0.45, 0.42])
    rust = np.array([0.40, 0.22, 0.11]); mud = np.array([0.38, 0.24, 0.15]); mud_dk = np.array([0.16, 0.11, 0.08])
    col = od * (1 - ss(-1, 1.5, n1))[..., None] + od_lt * ss(-1, 1.5, n1)[..., None]
    wear = np.clip(0.8 * rib + 0.9 * flange + 0.5 * hook, 0, 1) * ss(-0.3, 1.2, n2 + 0.6 * n1)
    col = col * (1 - wear[..., None]) + steel * wear[..., None]
    rst = np.clip(0.8 * joint + 0.6 * ss(R + 0.9, R, rr) + 0.4 * ss(1.0, 2.2, n2 - n1), 0, 1) * (0.6 + 0.4 * ss(-1, 1, n1))
    col = col * (1 - 0.8 * rst[..., None]) + rust * 0.8 * rst[..., None]
    sm = ss(0.6, 1.6, n3) * 0.6 + 0.5 * joint * ss(-0.5, 0.8, n3)
    col = col * (1 - sm[..., None]) + mud * sm[..., None]
    col = col * (1 - 0.25 * ss(0.5, 1.8, streak))[..., None]
    col = np.where(hole[..., None], mud_dk * (0.8 + 0.4 * ss(-1, 1, n2))[..., None] + mud * 0.3, col)
    col = np.clip(col, 0, 1)
    h = 0.55 + 0.25 * rib + 0.35 * flange - 0.6 * hole - 0.35 * joint + 0.12 * hook + 0.03 * n2 - 0.1 * sm * (1 - hole)
    rough = np.clip(0.62 - 0.22 * wear + 0.2 * rst + 0.25 * sm + 0.25 * hole, 0.25, 1.0)
    ao = np.clip(1 - 0.55 * hole - 0.35 * joint - 0.15 * ss(R + 1.2, R, rr) * (1 - hole), 0, 1)
    return _save('mv_psp', col, rough, h, ao, d=res / S, strength=1.4, comment='(pierced steel planking, %d px over %g u)' % (res, S))


def camonet(res=2048, S=192.0, seed=57):
    """(gen 11 G2) garnished camouflage net, alpha tested, 2048 px over 192 u (10.7 px/u; the old net was one 512 px atlas over 560 u: 0.6 px/u,
    40-u ellipses): a knotted cord mesh (3.2-u diamonds) with burlap strips woven through it in short bow ties and zigzags, three faded
    colours, dense and thin patches so daylight comes through in dapples. Tiles both ways (every stroke is drawn wrapped)."""
    from PIL import ImageDraw
    rng = np.random.RandomState(seed); px = res / S; n = int(round(S / 3.2)); cell = res / n
    dens = tnoise(res, 7, 7, 3, seed + 1); tone = tnoise(res, 40, 40, 4, seed + 2); weave = tnoise(res, 256, 256, 1, seed + 3)
    A = Image.new('L', (res, res), 0); C = Image.new('RGB', (res, res), (44, 42, 30)); H = Image.new('L', (res, res), 0)
    dA, dC, dH = ImageDraw.Draw(A), ImageDraw.Draw(C), ImageDraw.Draw(H)

    def stroke(pts, w, col, h):
        p = np.asarray(pts, float); lo, hi = p.min(0) - w, p.max(0) + w
        for ox in (-res, 0, res):
            for oy in (-res, 0, res):
                if hi[0] + ox < 0 or lo[0] + ox > res or hi[1] + oy < 0 or lo[1] + oy > res: continue
                q = [(float(x + ox), float(y + oy)) for x, y in p]
                yield q, w, col, h

    def ribbon(pts, w, col, h):
        """a flat strip along pts, its width breathing, ends cut on a slant"""
        p = np.asarray(pts, float); d = np.gradient(p, axis=0); d /= np.maximum(np.linalg.norm(d, axis=1), 1e-9)[:, None]
        nrm = np.stack([-d[:, 1], d[:, 0]], 1); ww = w * 0.5 * (0.72 + 0.45 * rng.rand(len(p))); sl = rng.uniform(-0.8, 0.8, 2) * w
        a = p + nrm * ww[:, None]; b = p - nrm * ww[:, None]; a[0] += d[0] * sl[0]; b[-1] += d[-1] * sl[1]
        poly = np.concatenate([a, b[::-1]])
        for q, _, _, _ in stroke(poly, w, col, h):
            dA.polygon(q, fill=255); dH.polygon(q, fill=h)
            dC.line(q + [q[0]], fill=tuple(int(c * 0.55) for c in col), width=3); dC.polygon(q, fill=col)      # a darker rim: the strip under it
    # the cord mesh: two families of diagonals, a knot at each crossing
    for k in range(-n, 2 * n):
        for q, _, _, _ in stroke([(k * cell, 0), ((k + n) * cell, res)], 5, None, 0):
            dA.line(q, fill=255, width=3); dH.line(q, fill=60, width=3)
        for q, _, _, _ in stroke([(k * cell, res), ((k + n) * cell, 0)], 5, None, 0):
            dA.line(q, fill=255, width=3); dH.line(q, fill=60, width=3)
    pal = [(84, 88, 56), (98, 94, 62), (70, 76, 48), (112, 98, 68), (92, 76, 52), (124, 112, 82), (64, 66, 44)]
    big = tnoise(res, 5, 5, 2, seed + 4)
    order = [(i, j) for i in range(n) for j in range(n)]; rng.shuffle(order)
    for (i, j) in order:
        x, y = (i + 0.5 * (j % 2)) * cell, j * cell; ix, iy = int(x) % res, int(y) % res
        if rng.rand() > 0.44 + 0.22 * dens[iy, ix]: continue
        ki = int(np.clip((big[iy, ix] + 2.0) / 4.0 * len(pal) + rng.uniform(-1.6, 1.6), 0, len(pal) - 1)); col = np.array(pal[ki], float) * rng.uniform(0.82, 1.15)
        a = rng.choice([45.0, -45.0, 135.0, 0.0, 90.0]) + rng.uniform(-18, 18); m = rng.randint(3, 7); p = [(x, y)]
        for q in range(m):                                                    # woven over and under: the strip zigzags from knot to knot
            aa = np.radians(a + (32.0 if q % 2 else -32.0) + rng.uniform(-14, 14)); L_ = cell * rng.uniform(0.7, 1.15)
            p.append((p[-1][0] + np.cos(aa) * L_, p[-1][1] + np.sin(aa) * L_))
        p = np.asarray(p); t = np.linspace(0, len(p) - 1, 4 * len(p)); pp = np.stack([np.interp(t, range(len(p)), p[:, k]) for k in (0, 1)], 1)
        ribbon(pp, rng.uniform(1.5, 2.9) * px, tuple(int(np.clip(c, 0, 255)) for c in col), int(rng.uniform(120, 250)))
    from PIL import ImageFilter
    al = np.asarray(A.filter(ImageFilter.GaussianBlur(1.0)), np.float64) / 255.0; h = np.asarray(H.filter(ImageFilter.GaussianBlur(3.0)), np.float64) / 255.0
    col = np.asarray(C.filter(ImageFilter.GaussianBlur(0.8)), np.float64) / 255.0
    col = np.clip(col * (0.92 + 0.10 * tone + 0.06 * weave)[..., None], 0, 1)
    solid = np.asarray(A, np.float64) / 255.0 > 0.5
    col = np.where(solid[..., None], col, col[solid].mean(0))                    # under the holes: the mean colour (no dark fringe in the mips)
    rough = np.clip(0.93 + 0.03 * tone, 0, 1); ao = np.clip(0.72 + 0.28 * h, 0, 1); base = _save('mv_camonet', col, rough, h + 0.03 * weave, ao, d=px, strength=1.0)

    def outdir_fn(outdir):
        base(outdir); tr = '%s/mv_camonet_trans.png' % REL; Image.fromarray(modelio.to8(al)).save(os.path.join(outdir, tr), optimize=True)
        tex = {k: '%s/mv_camonet_%s.png' % (REL, k) for k in ('color', 'normal', 'rough', 'ao')}
        modelio.write_vmat(outdir, '%s/mv_camonet.vmat' % REL, tex, comment='mg_monsoon mv_camonet (procedural tiling material, AI-generated) (garnished camouflage net, %d px over %g u)' % (res, S), alpha=tr, backfaces=True)
    return outdir_fn


CUT_V, CUT_R, BORE = 0.965, 0.0325, 0.70          # the cut end in the culms' tile: its middle and radius along v (in repeats; a quarter of the tile is 0.25 wide), the bore's share of the radius


def bamboo_aged(res=2048, S=152.0, seed=83):
    """(gen 11 G2) the T palisade's culms: FOUR giant bamboo culms side by side (u: a quarter each, 38 u round = r 6), 152 u along v, 13.5 px/u.
    Cut poles that have stood in the wet: green-olive to straw to grey, each culm its own; nodes every 15-22 u (raised ring, dark sheath
    scar, pale bloom under it), algae and moss down one side, mud splash and rot at the foot (v 0 = the foot), split and bleached heads.
    Each quarter is periodic round its culm, so a culm's u may start anywhere inside its own quarter."""
    rng = np.random.RandomState(seed); q = res // 4; v = (np.arange(res) + 0.5) / res * S; cols = []; hs = []; rs = []; aos = []
    pal = [((0.35, 0.36, 0.24), (0.46, 0.45, 0.31)), ((0.47, 0.43, 0.31), (0.58, 0.53, 0.39)), ((0.41, 0.40, 0.33), (0.52, 0.50, 0.42)), ((0.42, 0.36, 0.25), (0.53, 0.46, 0.33))]

    def per(fu, fv, o, sd):                                                   # noise periodic in one quarter (q wide) and in v
        from scipy import ndimage
        r = np.random.RandomState(sd); out = np.zeros((res, q)); amp = 1.0
        for k in range(o):
            gu, gv = max(1, int(fu * 2 ** k)), max(1, int(fv * 2 ** k))
            if gu > q or gv > res: break
            out += amp * ndimage.zoom(r.rand(gv, gu), (res / gv, q / gu), order=3, mode='grid-wrap', grid_mode=True)[:res, :q]; amp *= 0.5
        out -= out.mean(); return out / (out.std() + 1e-9)
    for k in range(4):
        a, b = (np.array(c) for c in pal[k]); sd = seed + 20 * k
        fib = per(48, 2, 3, sd + 1); blot = per(3, 5, 4, sd + 2); fleck = per(16, 64, 3, sd + 3); ang = (np.arange(q) + 0.5) / q
        side = 0.5 + 0.5 * np.cos(2 * np.pi * (ang - rng.rand()))                       # the shaded, mossy side
        nodes = []; z = rng.uniform(4, 12)
        while z < S - 4: nodes.append(z); z += rng.uniform(15.0, 22.0)
        dn = np.min(np.abs(v[:, None] - np.array(nodes)[None]), 1); above = np.array([min((x - t for t in nodes if x - t >= -2.0), default=99.0) for x in v]); below = np.array([min((t - x for t in nodes if t - x >= 0), default=99.0) for x in v])
        ring = np.exp(-(dn / 0.55) ** 2)[:, None]; scar = np.exp(-((above - 1.1) / 0.35) ** 2)[:, None]; bloom = np.exp(-below / 2.6)[:, None]
        t = ss(-1.3, 1.3, blot)[..., None]; col = a * (1 - t) + b * t
        col = col * (0.95 + 0.055 * fib + 0.02 * fleck)[..., None]
        col = col * (1 + 0.16 * bloom - 0.45 * scar + 0.05 * ring)[..., None]
        head = ss(S - 26.0, S, v)[:, None]; foot = ss(34.0, 2.0, v + 5.0 * blot[:, 0])[:, None]
        col = col * (1 - 0.30 * head[..., None]) + np.array([0.55, 0.53, 0.47]) * 0.30 * head[..., None]
        moss = np.clip(ss(0.35, 1.5, 1.5 * side[None] + 0.55 * blot + 0.25 * fleck - 0.45) * (0.55 + 0.45 * foot), 0, 1) * (0.75 if k != 1 else 0.4)
        col = col * (1 - moss[..., None]) + np.array([0.24, 0.29, 0.13]) * (1 + 0.16 * fleck)[..., None] * moss[..., None]
        mud = np.clip(foot * ss(-0.9, 0.9, blot + 1.6 * (foot - 0.5)), 0, 1) * 0.8
        col = col * (1 - mud[..., None]) + np.array([0.24, 0.17, 0.11]) * (1 + 0.1 * fleck)[..., None] * mud[..., None]
        crack = np.zeros((res, q))
        for _ in range(3):                                                    # drying splits down from the head and between nodes
            u0 = rng.rand() * q; z0, z1 = sorted(rng.uniform(20, S, 2)); w = np.abs((np.arange(q)[None] - u0 - 6 * np.sin(v[:, None] * 0.12) + q / 2) % q - q / 2) * S / res
            crack = np.maximum(crack, np.exp(-(w / 0.16) ** 2) * ((v > z0) & (v < z1))[:, None])
        col = col * (1 - 0.6 * crack)[..., None]
        g_ = col.mean(-1, keepdims=True); col = (g_ + 0.78 * (col - g_)) * 0.94                                    # weathered: less colour
        cols.append(np.clip(col, 0, 1)); hs.append(0.05 * fib + 0.6 * ring - 0.35 * scar + 0.25 * moss * (1 + 0.3 * fleck) + 0.1 * mud - 0.5 * crack)
        rs.append(np.clip(0.62 + 0.25 * moss + 0.2 * mud + 0.1 * head, 0, 1)); aos.append(np.clip(1 - 0.35 * scar - 0.4 * crack - 0.15 * moss, 0, 1))
        # playtest 10 ("the texture on the top of bamboo poles is a bit boring too"): the tile's top band (v CUT_V +- CUT_R) is the pole's cut end, drawn round and
        # to scale: rind, pale wall with its fibre bundles, the hollow and the papery diaphragm in it. mv_perimeter.Poles.culm lays its rim, bore and floor there
        yy, xx = np.mgrid[0:res, 0:q]; X_, Y_ = (xx + 0.5) / q - 0.5, ((yy + 0.5) / res - CUT_V) * 4.0; rr = np.hypot(X_, Y_) / (4.0 * CUT_R); an = np.arctan2(Y_, X_); band = (yy + 0.5) / res > CUT_V - CUT_R * 1.06; r_ = np.random.RandomState(sd + 7)
        fine = per(96, 384, 2, sd + 11); slow = per(5, 20, 3, sd + 12); g1 = np.clip((rr - BORE) / (1 - BORE), 0, 1)                   # 0 at the bore, 1 at the rind
        wall_ = np.array([0.60, 0.53, 0.37]) * (0.86 + 0.10 * slow + 0.05 * fine)[..., None]; dots = np.zeros((res, q))
        for _ in range(230):                                                  # fibre bundles: small and dense at the rind, larger and sparse inside
            t_ = r_.rand() ** 0.55; a_ = r_.uniform(-np.pi, np.pi); rad = (BORE + (1 - BORE) * t_) * 4.0 * CUT_R; w_ = (0.010 - 0.0065 * t_)
            dots = np.maximum(dots, np.exp(-((X_ - rad * np.cos(a_)) ** 2 + (Y_ - rad * np.sin(a_)) ** 2) / (w_ * w_)))
        wall_ = wall_ * (1 - 0.55 * dots)[..., None]; rind = ss(0.90, 0.985, rr)[..., None]; wall_ = wall_ * (1 - rind) + a * 0.62 * rind; mould = ss(0.2, 1.4, slow + 0.35 * fine)[..., None] * 0.6; wall_ = wall_ * (1 - mould) + np.array([0.20, 0.20, 0.17]) * mould
        for _ in range(3):                                                    # drying cracks through the wall
            a_ = r_.uniform(-np.pi, np.pi); wall_ = wall_ * (1 - 0.75 * np.exp(-((((an - a_ + np.pi) % (2 * np.pi)) - np.pi) * rr / 0.018) ** 2) * (rr > BORE))[..., None]
        pith = np.array([0.42, 0.37, 0.27]) * (0.62 + 0.14 * slow + 0.08 * fine)[..., None] * (1 - 0.55 * ss(0.55 * BORE, BORE, rr))[..., None]; wet = ss(-0.2, 1.0, slow + 0.8 - 2.2 * rr / BORE)[..., None]; pith = pith * (1 - 0.65 * wet)         # rain and rot in the cup
        cut = np.where((rr > BORE)[..., None], wall_, pith); cols[-1] = np.where(band[..., None], np.clip(cut, 0, 1), cols[-1]); hs[-1] = np.where(band, np.where(rr > BORE, 0.9 + 0.12 * fine - 0.5 * dots, 0.1 * slow), hs[-1])
        rs[-1] = np.where(band, np.where(rr > BORE, 0.82, 0.9 - 0.45 * wet[..., 0]), rs[-1]); aos[-1] = np.where(band, np.where(rr > BORE, 1.0, 0.45 + 0.25 * (1 - rr / BORE)), aos[-1])
    return _save('mv_bamboo_aged', np.concatenate(cols, 1), np.concatenate(rs, 1), np.concatenate(hs, 1), np.concatenate(aos, 1), d=res / S, strength=1.0,
                 comment='(four aged culms, %d px over %g u)' % (res, S))


def register():
    """add the generated tiles to stock.STOCK / stock.GENERATORS (idempotent)"""
    if 'mv_psp' not in stock.STOCK:
        vm = '%s/mv_psp.vmat' % REL
        stock.STOCK['mv_psp'] = dict(vmat=vm, mode='uv')          # p_base.psp_pad writes the planks' uv itself (seams on the texture's)
        stock.GENERATORS[vm] = lambda outdir: psp()(outdir)
    if 'mv_camonet' not in stock.STOCK:
        vm = '%s/mv_camonet.vmat' % REL
        stock.STOCK['mv_camonet'] = dict(vmat=vm, mode='uv', alpha=True)      # p_village.camo_net lays its own uv (NET_S)
        stock.GENERATORS[vm] = lambda outdir: camonet()(outdir)
    if 'mv_bamboo_aged' not in stock.STOCK:
        vm = '%s/mv_bamboo_aged.vmat' % REL
        stock.STOCK['mv_bamboo_aged'] = dict(vmat=vm, mode='uv')          # mv_perimeter's palisade culms (world geometry; written by `mv_tiles.py perim`)
        stock.GENERATORS[vm] = lambda outdir: bamboo_aged()(outdir)
    if 'mv_bamboo' not in stock.STOCK:
        vm = '%s/mv_bamboo.vmat' % REL
        stock.STOCK['mv_bamboo'] = dict(vmat=vm, mode='cyl', S=32.0)
        stock.GENERATORS[vm] = lambda outdir: bamboo()(outdir)
    for v in ('lichen', 'moss', 'dark', 'laterite'):
        key = 'mv_sandstone_' + v
        if key not in stock.STOCK:
            vm = '%s/%s.vmat' % (REL, key)
            stock.STOCK[key] = dict(vmat=vm, mode='box', S=128.0)
            stock.GENERATORS[vm] = (lambda vv: (lambda outdir: sandstone(vv)(outdir)))(v)


register()


# ---------------------------------------------------------------- the waterfall (overhaul 2, playtest finding 13)
KOHZTEC_WF = os.environ.get('KOHZTEC_WATERFALL', r'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive'
                            r'\content\csgo_addons\mg_kohztec_course\materials\watersource\waterfall')
ANUBIS_FALL_VMAT = 'materials/de_anubis/models/unique/water_falling02.vmat'
MV_FALL_VMAT = 'materials/mv/water/mv_waterfall.vmat'


def waterfall_fix(outdir, speed=0.45, tint=(0.86, 0.90, 0.86)):
    """The pink / black checker at the waterfall (FALL_X, the wide upper river's east end): the curtain is 7 x Valve's
    models/de_anubis/unique/water_wall02 (mv_places.waterfall), whose material de_anubis/models/unique/water_falling02.vmat_c names two
    textures CS2 no longer ships (models/props/hr_massive/liquids/survival_river_02_normal_tga_bd52aff5.vtex and
    survival_river_04_color_tga_88091baf.vtex: tools/mv_asset_check.py). Fix: an addon material at the SAME path, which the addon
    mounts over the game's, so the 7 props draw it with no map change. Texture: mg_kohztec_course's waterfall (skink52: reuse allowed;
    it is the CS:GO map's watersource/waterfallfull_1024_clear, a third-party map texture: private use, not for a Workshop release
    without asking), as kohztec has it in game (csgo_unlitgeneric, translucent, scrolling; "seen in game" there 1 Dec 2026).
    The anubis model's U runs up the curtain (0..1 over its 184 u) and V across, and Valve scrolled +0.35 U/s (the water moves down):
    kohztec's picture falls down its rows, so it is turned a quarter (rows -> -U) and scrolled +speed in U. Also written at our own path
    (materials/mv/water/mv_waterfall.vmat) for a future own curtain model. -> files written"""
    from PIL import Image
    src_c = os.path.join(KOHZTEC_WF, 'waterfallfull_1024_clear.png'); src_t = os.path.join(KOHZTEC_WF, 'waterfallfull_1024_clear_trans.png')
    if not (os.path.isfile(src_c) and os.path.isfile(src_t)):
        raise SystemExit('waterfall_fix: kohztec waterfall textures not found under %s' % KOHZTEC_WF)
    d = os.path.join(outdir, 'materials', 'mv', 'water'); os.makedirs(d, exist_ok=True)
    col = Image.open(src_c).convert('RGBA').transpose(Image.Transpose.ROTATE_270)          # image down (+rows) -> -U (image left)
    tra = Image.open(src_t).convert('L').transpose(Image.Transpose.ROTATE_270)
    col.save(os.path.join(d, 'mv_waterfall_color.png'), optimize=True); tra.save(os.path.join(d, 'mv_waterfall_trans.png'), optimize=True)
    body = ('Layer0\n{\n\tshader "csgo_unlitgeneric.vfx"\n\tF_BLEND_MODE 1\n\tTextureColor "materials/mv/water/mv_waterfall_color.png"\n'
            '\tTextureTranslucency "materials/mv/water/mv_waterfall_trans.png"\n\tg_vColorTint "[%.3f %.3f %.3f 0.000]"\n'
            '\tDynamicParams\n\t{\n\t\tg_vTexCoordOffset "frac( float2( %.3f, 0.000 ) * time() )"\n\t}\n}\n') % (tint[0], tint[1], tint[2], speed)
    files = []
    for rel, what in ((ANUBIS_FALL_VMAT, "override of Valve's %s (its textures are not in the game)" % ANUBIS_FALL_VMAT), (MV_FALL_VMAT, 'own path')):
        p = os.path.join(outdir, rel.replace('/', os.sep)); os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, 'w', newline='\n').write('// mg_monsoon waterfall: %s; texture from mg_kohztec_course (tools/mv_tiles.py waterfall_fix, AI-generated)\n' % what + body)
        files.append(rel)
    return files + ['materials/mv/water/mv_waterfall_color.png', 'materials/mv/water/mv_waterfall_trans.png']


if __name__ == '__main__':
    import sys
    out = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out', 'addon')
    if 'waterfall' in sys.argv:
        for f in waterfall_fix(out): print('  ' + f)
    elif 'perim' in sys.argv:
        bamboo_aged()(out); camonet()(out); print('  mv_bamboo_aged, mv_camonet')      # gen 11 G2: mv_perimeter's culms (no prop writes that one), the nets
    else:
        print('usage: python tools/mv_tiles.py waterfall | perim [--out out/addon]   (the tiling materials are written by build_prop on first use)')
