"""mg_monsoon round 7 (R7-B, PLAN_R7 item 2): the two materials and the small shapes of the first-person ground layer (tools/mv_nearfield.py places them).

  materials/mv/nearfield/overlay_ground_nf_plants.vmat   csgo_complex, opaque, two-sided (both sides lit by the same soft upward normal), F_PAINT_VERTEX_COLORS: one 1024 x 1024 atlas for everything
                                             that stands up (leaves, grass blades, burlap, wood, stone, brass), so a map cell's weeds and
                                             scraps are one mesh with one material = one draw
  materials/mv/nearfield/overlay_ground_nf_soil.vmat     csgo_static_overlay, alpha test (F_BLEND_MODE 2), lit, F_PAINT_VERTEX_COLORS: a tiling trodden-soil
                                             picture with a height-like alpha; the vertex alpha eats it from the outside in, so its edge
                                             is crumbs and leaf bits, not a line. Same parameters as Valve's overlay_ground_border_dirt_01
The feature names and their allowed combinations were read from the game's own csgo_complex / csgo_static_overlay feature files (22 Dec 2026):
vertex colours together with two-sided drawing break no rule there.
Everything is procedural (fixed seeds): no picture is copied from a game.
  python p_nearfield.py materials [out/addon]      write the textures and vmats        python p_nearfield.py shapes      triangle counts and sizes
AI-generated (Claude) for skink52, 22 Dec 2026. Drawn by our own renderer only; not compiled, not seen in game."""
import os, sys, math
import numpy as np

DIR = 'materials/mv/nearfield'
PLANTS = DIR + '/overlay_ground_nf_plants.vmat'      # ('overlay_ground' in the name: check_play lists such meshes as non-solid by their material)
SOIL = DIR + '/overlay_ground_nf_soil.vmat'
N = 1024
SOIL_U = 176.0                      # world units per repeat of the soil picture
VERSION = 'nf-6'                    # part of the stamp in the vmats: a changed picture is written again

# atlas cells (u0, v0, u1, v1), v down. 8 columns of leaves and of blades: 0-3 fresh greens, 4 olive, 5 yellow-green, 6 yellowing, 7 dry
LEAF = [(k / 8.0, 0.0, (k + 1) / 8.0, 0.25) for k in range(8)]
BLADE = [(k / 8.0, 0.25, (k + 1) / 8.0, 0.5) for k in range(8)]
BURLAP = [(0.0, 0.5, 0.25, 0.75), (0.25, 0.5, 0.5, 0.75)]           # tan, green
WOOD = [(0.5, 0.5, 0.75, 0.75), (0.75, 0.5, 1.0, 0.75)]             # grey-brown, wet dark
STONE = [(0.0, 0.75, 0.25, 1.0), (0.25, 0.75, 0.5, 1.0)]            # grey, brown
BRASS = (0.5, 0.75, 0.75, 1.0)
CLOD = (0.75, 0.75, 1.0, 1.0)                                       # earth
_PAD = 5.0 / N


def cell(c, u, v):
    """atlas uv of (u, v) in 0..1 inside cell c, kept off its edge (mip bleed)"""
    return (c[0] + _PAD + u * (c[2] - c[0] - 2 * _PAD), c[1] + _PAD + v * (c[3] - c[1] - 2 * _PAD))


# ---------------------------------------------------------------- pictures
def _noise(rng, n, cells, octaves=4, tile=True):
    """tiling value noise n x n in 0..1"""
    from scipy.ndimage import zoom
    out = np.zeros((n, n)); amp = 1.0; tot = 0.0
    for o in range(octaves):
        c = cells * 2 ** o
        if c >= n: break
        g = rng.uniform(0, 1, (c, c)); x = np.arange(n) * c / n; i = x.astype(int); f = x - i; f = f * f * (3 - 2 * f); j = (i + 1) % c
        a = g[np.ix_(i, i)] * (1 - f)[None, :] + g[np.ix_(i, j)] * f[None, :]; b = g[np.ix_(j, i)] * (1 - f)[None, :] + g[np.ix_(j, j)] * f[None, :]
        out += amp * (a * (1 - f)[:, None] + b * f[:, None]); tot += amp; amp *= 0.55
    out /= tot
    return np.clip((out - out.mean()) / (out.std() * 5.0) + 0.5, 0, 1)


def _put(A, c, tile): A[int(c[1] * N):int(c[3] * N), int(c[0] * N):int(c[2] * N)] = tile


LEAF_COL = [((66, 78, 34), (112, 124, 58)), ((60, 74, 38), (100, 116, 62)), ((76, 86, 36), (130, 138, 62)), ((54, 68, 36), (88, 106, 54)),
            ((76, 76, 42), (118, 114, 64)), ((88, 94, 40), (142, 142, 66)), ((104, 94, 50), (150, 134, 78)), ((90, 76, 52), (132, 112, 78))]      # (root, tip) sRGB


def atlas():
    """-> colour (N, N, 3) 0..255, height (N, N) 0..1, roughness (N, N) 0..1"""
    rng = np.random.RandomState(70211); C = np.zeros((N, N, 3)); H = np.full((N, N), 0.5); R = np.full((N, N), 0.72)
    w, h = N // 8, N // 4; u = (np.arange(w) + 0.5) / w; v = (np.arange(h) + 0.5) / h; U, V = np.meshgrid(u, v)      # v 0 = tip, 1 = root
    big = _noise(rng, N, 16); fine = _noise(rng, N, 96, 3)
    for k in range(8):
        a, b = (np.array(x, float) for x in LEAF_COL[k]); t = (1 - V) ** 0.8
        n1 = big[:h, k * w:(k + 1) * w]; n2 = fine[h:2 * h, k * w:(k + 1) * w]
        # broad leaf: midrib, side veins running up and out, paler margin, blotches
        x = np.abs(U - 0.5) * 2; rib = np.exp(-(x / 0.07) ** 2); vein = np.exp(-(((V * 9.0 + x * 1.7) % 1.0 - 0.5) / 0.13) ** 2) * (1 - rib) * np.clip(1.15 - x, 0, 1)
        c = a + (b - a) * t[..., None]; c = c * (0.86 + 0.28 * n1 + 0.14 * (n2 - 0.5))[..., None]
        c = c * (1 - 0.13 * vein)[..., None] + (np.array([124, 130, 80]) - c) * (0.34 * rib)[..., None]
        if k >= 4:                                                # wear: brown tip and spots
            sp = np.clip((big[2 * h:3 * h, k * w:(k + 1) * w] - 0.60 + 0.18 * (1 - V)) * 7, 0, 1) * (0.55 if k < 6 else 0.8); c = c + (np.array([96, 70, 42]) - c) * sp[..., None]
        _put(C, LEAF[k], c); _put(H, LEAF[k], 0.5 + 0.35 * rib - 0.18 * vein + 0.10 * (n2 - 0.5)); _put(R, LEAF[k], 0.62 + 0.18 * n1)
        # grass blade: lengthwise fibres, light keel, darker root
        f = 0.5 + 0.5 * np.sin(U * 2 * np.pi * 7 + 2 * n1); c = a + (b - a) * ((1 - V) ** 0.6)[..., None]
        c = c * (0.90 + 0.16 * f + 0.16 * (n1 - 0.5))[..., None]; keel = np.exp(-((U - 0.5) / 0.08) ** 2); c = c + (np.array([130, 132, 80]) - c) * (0.20 * keel)[..., None]
        if k >= 4: c = c + (np.array([150, 124, 78]) - c) * (np.clip((0.42 - V) * 2.6 + 0.5 * (n1 - 0.5), 0, 1) * 0.7)[..., None]
        _put(C, BLADE[k], c); _put(H, BLADE[k], 0.5 + 0.12 * f - 0.25 * keel); _put(R, BLADE[k], 0.66 + 0.14 * n1)
    s = N // 4; x = np.arange(s); X, Y = np.meshgrid(x, x)
    for k, col in enumerate(((118, 104, 78), (74, 78, 58))):       # burlap: over-under weave, mud soaked in
        wv = 0.5 + 0.25 * np.sin(X * 2 * np.pi / 4 + 0.6) * np.sign(np.sin(Y * 2 * np.pi / 8 + 0.1)) + 0.25 * np.sin(Y * 2 * np.pi / 4 + 0.6) * np.sign(np.sin(X * 2 * np.pi / 8 + 0.1))
        m = big[k * s:(k + 1) * s, s:2 * s]; c = np.array(col, float) * (0.74 + 0.20 * wv + 0.30 * (fine[:s, :s] - 0.5))[..., None]
        c = c + (np.array([70, 58, 44]) - c) * (np.clip((m - 0.42) * 3.2, 0, 1) * 0.75)[..., None]
        _put(C, BURLAP[k], c); _put(H, BURLAP[k], 0.5 + 0.35 * (wv - 0.5) + 0.3 * (m - 0.5)); _put(R, BURLAP[k], 0.88)
    for k, col in enumerate(((112, 98, 80), (78, 64, 48))):        # sawn board, grain along u
        g = _noise(rng, s, 4, 5); gr = 0.5 + 0.5 * np.sin((Y / s * 58 + 5.0 * g + 0.8 * np.sin(X / s * 5.0)) * 2 * np.pi / 2.0); nz = np.repeat(rng.uniform(0, 1, (s, 1)), s, 1)
        c = np.array(col, float) * (0.80 + 0.10 * gr + 0.18 * nz + 0.26 * (g - 0.5))[..., None]; crack = np.clip((0.05 - gr) * 20, 0, 1) * (g > 0.52)
        c = c * (1 - 0.22 * crack)[..., None]; c = c + (np.array([72, 60, 46]) - c) * (np.clip((big[:s, 3 * s:] - 0.55) * 3, 0, 1) * 0.6)[..., None]
        _put(C, WOOD[k], c); _put(H, WOOD[k], 0.5 + 0.2 * (gr - 0.5) - 0.3 * crack); _put(R, WOOD[k], 0.80)
    for k, col in enumerate(((116, 112, 102), (104, 90, 72))):     # stone, soil in the low parts
        g = _noise(rng, s, 5, 6); g2 = _noise(rng, s, 24, 3); c = np.array(col, float) * (0.62 + 0.55 * g + 0.22 * (g2 - 0.5))[..., None]
        c = c + (np.array([74, 82, 44]) - c) * (np.clip((big[s:2 * s, 2 * s:3 * s] - 0.58) * 4, 0, 1) * 0.5)[..., None]
        _put(C, STONE[k], c); _put(H, STONE[k], g); _put(R, STONE[k], 0.80)
    g = _noise(rng, s, 6, 5); c = np.array([126, 104, 64], float) * (0.66 + 0.5 * g)[..., None]; c = c + (np.array([82, 62, 40]) - c) * np.clip((g - 0.55) * 3, 0, 1)[..., None] * 0.6
    _put(C, BRASS, c); _put(H, BRASS, 0.5 + 0.1 * g); _put(R, BRASS, 0.42 + 0.3 * g)
    g = _noise(rng, s, 8, 5); c = np.array([88, 74, 58], float) * (0.55 + 0.8 * g)[..., None]; _put(C, CLOD, c); _put(H, CLOD, g); _put(R, CLOD, 0.90)
    return np.clip(C, 0, 255), np.clip(H, 0, 1), np.clip(R, 0, 1)


def soil():
    """the trodden-soil tile -> colour, alpha 0..1 (high where the soil sits high: those parts last longest at a fading edge), height, roughness"""
    from PIL import Image, ImageDraw
    rng = np.random.RandomState(70212); lo = _noise(rng, N, 5, 4); mid = _noise(rng, N, 22, 4); fi = _noise(rng, N, 110, 3); gr = rng.uniform(0, 1, (N, N)); gr2 = _noise(np.random.RandomState(70214), N, 256, 2)
    base = np.array([88, 79, 66], float); c = base * (0.60 + 0.38 * lo + 0.36 * mid + 0.34 * (fi - 0.5) + 0.26 * (gr2 - 0.5) + 0.16 * (gr - 0.5))[..., None]
    c = c + (np.array([62, 52, 42]) - c) * (np.clip((0.42 - lo) * 3, 0, 1) * 0.6)[..., None]
    alpha = 0.10 + 0.42 * mid + 0.38 * fi + 0.22 * (lo - 0.5) + 0.12; height = 0.35 + 0.35 * mid + 0.25 * fi
    # small stones, leaves and twigs, drawn wrapped round the tile's edges; they stand over the soil, so a fading edge leaves them lying alone
    S = 2; im = Image.new('RGBA', (N * S, N * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im); hi = Image.new('L', (N * S, N * S), 0); dh = ImageDraw.Draw(hi)
    def poly(P, col, hv):
        for ox in (-N * S, 0, N * S):
            for oy in (-N * S, 0, N * S):
                Q = [(float(x) + ox, float(y) + oy) for x, y in P]
                if max(q[0] for q in Q) < 0 or min(q[0] for q in Q) > N * S or max(q[1] for q in Q) < 0 or min(q[1] for q in Q) > N * S: continue
                d.polygon(Q, fill=tuple(int(v) for v in col) + (255,)); dh.polygon(Q, fill=int(hv))
    for k in range(520):                                           # stones 0.5-2.4 u
        x, y = rng.uniform(0, N * S, 2); r = rng.uniform(0.25, 1.2) ** 1.4 * N * S / SOIL_U; n = rng.randint(6, 9); a = np.sort(rng.uniform(0, 2 * np.pi, n)); q = rng.uniform(0.75, 1.1, n) * r
        g = rng.uniform(0.62, 1.15); t = rng.uniform(); col = np.array([112, 104, 92]) * (1 - t) + np.array([100, 84, 64]) * t
        P = np.c_[x + q * np.cos(a), y + 0.8 * q * np.sin(a)]; poly(P + np.array([0, r * 0.22]), np.array([44, 37, 30]), 120); poly(P, col * g, 210)
    leafc = [(120, 92, 54), (138, 108, 62), (96, 68, 42), (110, 98, 52), (88, 92, 46), (76, 56, 38)]
    for k in range(330):                                           # leaves 2-5 u, twigs
        x, y = rng.uniform(0, N * S, 2); a = rng.uniform(0, 2 * np.pi); L_ = rng.uniform(1.6, 4.6) * N * S / SOIL_U; col = np.array(leafc[rng.randint(6)]) * rng.uniform(0.7, 1.1)
        t = np.linspace(0, 1, 7); wd = L_ * rng.uniform(0.15, 0.26) * np.sin(np.pi * t ** 0.85); bend = rng.uniform(-0.25, 0.25) * L_ * (t - 0.5) ** 2 * 4
        if k % 4 == 0: wd = np.full(7, L_ * 0.035); L_ *= 1.8; col = np.array([84, 66, 48]) * rng.uniform(0.7, 1.2)
        px = np.r_[t, t[::-1]] * L_ - L_ / 2; py = np.r_[wd + bend, (bend - wd)[::-1]]; P = np.c_[x + px * math.cos(a) - py * math.sin(a), y + px * math.sin(a) + py * math.cos(a)]
        poly(P + np.array([0, 3.0 * S]), np.array([48, 40, 32]), 150); poly(P, col, 235)
        if k % 4: poly(np.c_[x + np.array([-.5, .5, .5]) * L_ * math.cos(a), y + np.array([-.5, .5, .5]) * L_ * math.sin(a) + np.array([0, 0, 2.0 * S])], col * 0.72, 235)
    im = np.asarray(im.resize((N, N), Image.LANCZOS), float); hi = np.asarray(hi.resize((N, N), Image.LANCZOS), float) / 255.0; m = im[..., 3:] / 255.0
    c = c * (1 - m) + im[..., :3] * m; alpha = np.maximum(alpha, hi * 0.92); height = np.maximum(height, hi)
    return np.clip(c, 0, 255), np.clip(alpha, 0.02, 0.98), np.clip(height, 0, 1), np.clip(0.84 + 0.1 * (mid - 0.5) - 0.05 * m[..., 0], 0, 1)


def _normal(H, k):
    gx = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) * k; gy = (np.roll(H, -1, 0) - np.roll(H, 1, 0)) * k; n = np.dstack([-gx, gy, np.ones_like(H)])
    return (n / np.linalg.norm(n, axis=2, keepdims=True) * 0.5 + 0.5) * 255


def materials(outdir, force=False):
    """write both materials into an addon folder (out/addon) when they are missing or of an older version -> list of files written"""
    from PIL import Image
    d = os.path.join(outdir, *DIR.split('/')); stamp = 'version %s' % VERSION
    names = ['mv_nf_plants_color.png', 'mv_nf_plants_normal.png', 'mv_nf_plants_rough.png', 'mv_nf_ao.png', 'mv_nf_soil_color.png', 'mv_nf_soil_alpha.png', 'mv_nf_soil_normal.png', 'mv_nf_soil_rough.png']
    vm = [os.path.join(outdir, *m.split('/')) for m in (PLANTS, SOIL)]
    if not force and all(os.path.exists(os.path.join(d, n)) for n in names) and all(os.path.exists(p) and stamp in open(p, encoding='utf-8').read() for p in vm): return []
    os.makedirs(d, exist_ok=True)
    C, H, R = atlas(); sc, sa, sh, sr = soil(); im = lambda a: Image.fromarray(np.clip(np.asarray(a) + 0.5, 0, 255).astype('uint8'))
    pics = dict(zip(names, (C, _normal(H, 2.2), R * 255, np.full((64, 64), 255.0), sc, sa * 255, _normal(sh, 3.0), sr * 255)))
    for n, a in pics.items(): im(a).save(os.path.join(d, n), optimize=True)
    head = '// mg_monsoon near-field ground layer: %%s (tools/p_nearfield.py, AI-generated; %s)\n' % stamp; t = DIR + '/'
    open(vm[0], 'w', newline='\n').write(head % 'leaves, blades, scraps' + '\nLayer0\n{\n\tshader "csgo_complex.vfx"\n\n\tF_SPECULAR 1\n\tF_RENDER_BACKFACES 1\n\tF_DONT_FLIP_BACKFACE_NORMALS 1\n\tF_PAINT_VERTEX_COLORS 1\n'
        '\tg_flAmbientOcclusionDirectDiffuse "0.000"\n\tg_flAmbientOcclusionDirectSpecular "0.000"\n\tTextureAmbientOcclusion "%smv_nf_ao.png"\n\tg_flModelTintAmount "1.000"\n'
        '\tg_vColorTint "[1.000000 1.000000 1.000000 0.000000]"\n\tTextureColor "%smv_nf_plants_color.png"\n\tg_bFogEnabled "1"\n\tTextureNormal "%smv_nf_plants_normal.png"\n'
        '\tTextureRoughness "%smv_nf_plants_rough.png"\n\tg_flMetalness "0.000"\n\tAttributes\n\t{\n\t\tmapbuilder.nonsolid "1"\n\t}\n}\n' % (t, t, t, t))
    open(vm[1], 'w', newline='\n').write(head % 'trodden soil at the foot of things' + '\nLayer0\n{\n\tshader "csgo_static_overlay.vfx"\n\n\tF_BLEND_MODE 2\n\tF_LIT 1\n\tF_PAINT_VERTEX_COLORS 1\n'
        '\tF_DO_NOT_CAST_SHADOWS 1\n\tg_bFogEnabled 1\n\tg_flAlphaTestReference "0.500"\n\tg_flAntiAliasedEdgeStrength "1.000"\n\tg_flModelTintAmount "1.000"\n\tg_flTexCoordRotation "0.000"\n'
        '\tg_nTextureAddressModeU 0\n\tg_nTextureAddressModeV 0\n\tg_vColorTint "[1.000 1.000 1.000 0.000]"\n\tg_vTexCoordScale "[1.000 1.000 0.000 0.000]"\n'
        '\tTextureColor "%smv_nf_soil_color.png"\n\tTextureTranslucency "%smv_nf_soil_alpha.png"\n\tTextureNormal "%smv_nf_soil_normal.png"\n\tTextureRoughness "%smv_nf_soil_rough.png"\n'
        '\tTextureAmbientOcclusion "%smv_nf_ao.png"\n\tTextureMetalness "[0.000 0.000 0.000 0.000]"\n\tAttributes\n\t{\n\t\tmapbuilder.nonsolid "1"\n\t}\n}\n' % (t, t, t, t, t))
    return [os.path.join(d, n) for n in names] + vm


# ---------------------------------------------------------------- shapes: (V (n, 3) local units, faces (index lists), uv per face, shade (n,) 0..1 vertex tint, normals (n, 3))
class Shape:
    def __init__(s): s.V = []; s.F = []; s.UV = []; s.T = []; s.Nn = []
    def add(s, V, F, UV, T, Nv):
        o = len(s.V); s.V += [tuple(float(x) for x in p) for p in V]; s.F += [[int(i) + o for i in f] for f in F]; s.UV += UV; s.T += [float(t) for t in T]; s.Nn += [tuple(float(x) for x in n) for n in Nv]
    def done(s):
        V = np.array(s.V); n = np.array(s.Nn); n /= np.maximum(np.linalg.norm(n, axis=1), 1e-9)[:, None]
        return dict(V=V, F=s.F, UV=s.UV, T=np.array(s.T), N=n, r=float(np.hypot(V[:, 0], V[:, 1]).max()), h=float(V[:, 2].max()), tris=sum(len(f) - 2 for f in s.F))


def _spine(L_, a0, bend, n):
    """n + 1 points along a leaf in its own plane (out, up), starting at elevation a0 (deg) and bending down by `bend` deg over its length"""
    P = [(0.0, 0.0)]
    for k in range(n):
        a = math.radians(a0 - bend * (k + 0.5) / n); P.append((P[-1][0] + L_ / n * math.cos(a), P[-1][1] + L_ / n * math.sin(a)))
    return np.array(P)


def leaf(S, yaw, L_, wid, a0, bend, col, z0=0.0, x0=0.0, fold=0.30, shade=(0.55, 1.0), prof=(0.75, 1.0), roll=0.0, lean_=False):
    """a broad leaf bent along its length and folded at the midrib: base, one or two rows of three, tip (4 or 8 triangles)"""
    n = 2 if lean_ else 3; P = _spine(L_, a0, bend, n); ca, sa = math.cos(yaw), math.sin(yaw); w = (wid,) if lean_ else (wid * prof[0], wid * prof[1])
    out = lambda d, u, s: (ca * (x0 + d) - sa * s, sa * (x0 + d) + ca * s, z0 + u); V = [out(P[0][0], P[0][1], 0)]; UV = [(0.5, 1.0)]; Tt = [shade[0]]
    for i in range(1, n):
        for s in (-1, 0, 1):
            V.append(out(P[i][0], P[i][1] + (fold * w[i - 1] if s else 0.0) + s * roll * w[i - 1], s * w[i - 1])); UV.append((0.5 + 0.48 * s, 1.0 - i / n)); Tt.append(shade[0] + (shade[1] - shade[0]) * i / n)
    V.append(out(P[n][0], P[n][1], 0)); UV.append((0.5, 0.0)); Tt.append(shade[1])
    F = [[0, 1, 2], [0, 2, 3], [1, 4, 2], [2, 4, 3]] if lean_ else [[0, 1, 2], [0, 2, 3], [1, 4, 5, 2], [2, 5, 6, 3], [4, 7, 5], [5, 7, 6]]; c = LEAF[col]
    S.add(np.array(V), F, [[cell(c, *UV[i]) for i in f] for f in F], Tt, [np.array([0.35 * ca, 0.35 * sa, 0.8])] * len(V))


def blade(S, yaw, L_, wid, a0, bend, col, x0=0.0, shade=(0.5, 1.0), twist=0.0, n=2):
    """a grass blade: a tapering, bent strip (n = 2: 3 triangles, 3: 5)"""
    P = _spine(L_, a0, bend, n); ca, sa = math.cos(yaw), math.sin(yaw); V = []; UV = []; Tt = []; W_ = {2: (0.85, 0.80), 3: (0.8, 1.0, 0.62)}[n]
    for i, k in enumerate(W_):
        for s in (-1, 1): V.append((ca * (x0 + P[i][0]) - sa * s * wid * k, sa * (x0 + P[i][0]) + ca * s * wid * k, P[i][1] + s * twist * wid * i)); UV.append((0.5 + 0.45 * s * k, 1 - i / n)); Tt.append(shade[0] + (shade[1] - shade[0]) * i / n)
    V.append((ca * (x0 + P[n][0]), sa * (x0 + P[n][0]), P[n][1])); UV.append((0.5, 0.0)); Tt.append(shade[1])
    F = [[2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1] for i in range(n - 1)] + [[2 * n - 2, 2 * n, 2 * n - 1]]; c = BLADE[col]; up = np.array([0, 0, 1.0]); Nv = [up * 0.85 + 0.3 * np.array([ca, sa, 0])] * len(V)
    S.add(np.array(V), F, [[cell(c, *UV[i]) for i in f] for f in F], Tt, Nv)


def rosette(rng, col):
    """plantain / dock: broad leaves flat out from one root, 4-8 u high"""
    S = Shape(); n = rng.randint(5, 7); a = rng.uniform(0, 6.28)
    for k in range(n):
        in_ = k >= n - 2; L_ = rng.uniform(6.5, 10.5) * (0.65 if in_ else 1.0)
        leaf(S, a + 2 * math.pi * k / n * (1 if not in_ else 1.7) + rng.uniform(-0.3, 0.3), L_, L_ * rng.uniform(0.19, 0.26), rng.uniform(58, 74) if in_ else rng.uniform(32, 54), rng.uniform(40, 78), col if rng.uniform() < 0.8 else (col + 1) % 6, x0=0.4,
             shade=(0.62, rng.uniform(0.90, 1.10)), prof=(0.62, 1.0), roll=rng.uniform(-0.12, 0.12), lean_=True)
    return S.done()


def grass(rng, col, h=10.0, n=11, dry=0.12, seg=2):
    """a tuft of bent grass"""
    S = Shape(); a = rng.uniform(0, 6.28)
    for k in range(n):
        q = (k + rng.uniform()) / n; L_ = h * rng.uniform(0.75, 1.25) * (1.18 - 0.35 * q)
        blade(S, a + 2.399963 * k + rng.uniform(-0.35, 0.35), L_, rng.uniform(0.34, 0.54) * (1.25 if seg == 3 else 1.0), 88 - 44 * q, rng.uniform(34, 96), col if rng.uniform() > dry else rng.choice([4, 5, 6, 7]), x0=0.2 + 2.0 * q * rng.uniform(0.5, 1.2),
              shade=(0.58, rng.uniform(0.90, 1.10)), twist=rng.uniform(-0.6, 0.6), n=seg)
    return S.done()


def creeper(rng, col):
    """clover / pennywort: small round leaves held over the ground, a mat 1.5-4.5 u high"""
    S = Shape(); q = [(-0.95, 0.0), (-0.15, -0.95), (0.85, -0.55), (0.85, 0.55), (-0.15, 0.95)]
    for k in range(9):
        r = 1.5 + 8.0 * math.sqrt((k + rng.uniform()) / 9.0); a = 2.399963 * k + rng.uniform(-0.4, 0.4); z = rng.uniform(1.3, 4.2) * (1.15 - 0.05 * r); w = rng.uniform(1.3, 2.3); yaw = a + rng.uniform(-1.2, 1.2)
        x, y = r * math.cos(a), r * math.sin(a); c, s = math.cos(yaw), math.sin(yaw); t = rng.uniform(-0.3, 0.3, 2); ti = rng.uniform(0.80, 1.08)
        S.add(np.array([(x + w * (c * u - s * v), y + w * (s * u + c * v), z + w * (t[0] * u + t[1] * v)) for u, v in q]), [[0, 1, 2, 3, 4]], [[cell(LEAF[col], 0.5 + 0.46 * v, 0.5 - 0.42 * u) for u, v in q]], [ti] * 5, [(0.15 * math.cos(a), 0.15 * math.sin(a), 1.0)] * 5)
    return S.done()


def herb(rng, col, h=16.0):
    """an upright weed: a stem with pairs of leaves, smaller upward"""
    S = Shape(); n = 4; a = rng.uniform(0, 6.28); lean = rng.uniform(-0.12, 0.12, 2)
    w = 0.32; V = [(w, 0, 0), (-w * 0.5, w * 0.87, 0), (-w * 0.5, -w * 0.87, 0), (lean[0] * h, lean[1] * h, h * 0.94)]; F = [[0, 1, 3], [1, 2, 3], [2, 0, 3]]
    S.add(np.array(V), F, [[cell(BLADE[3], 0.3, 1.0), cell(BLADE[3], 0.7, 1.0), cell(BLADE[3], 0.5, 0.2)]] * 3, [0.45, 0.45, 0.45, 0.9], [(1, 0, 0.5), (-0.5, 0.87, 0.5), (-0.5, -0.87, 0.5), (0, 0, 1)])
    for k in range(n):
        t = 0.24 + 0.24 * k; z = h * t; L_ = h * (0.52 - 0.085 * k) * rng.uniform(0.9, 1.1)
        for s in (0, 1): _off(S, lambda Q: leaf(Q, a + k * 1.57 + s * math.pi + rng.uniform(-0.25, 0.25), L_, L_ * 0.24, rng.uniform(22, 46), rng.uniform(46, 80), col if rng.uniform() < 0.85 else 5, z0=z, shade=(0.68, 0.84 + 0.22 * t), lean_=True), (lean[0] * z, lean[1] * z))
    return S.done()


def _off(S, f, d):
    i = len(S.V); f(S)
    S.V[i:] = [(x + d[0], y + d[1], z) for x, y, z in S.V[i:]]


def stone(rng, k):
    """a loose stone: a squashed, uneven lump, no underside (it is sunk in the ground), about 1 u radius; scaled when placed (13 triangles)"""
    S = Shape(); n = 5; r1 = rng.uniform(0.80, 1.15, n); r2 = rng.uniform(0.42, 0.72, n); a = np.arange(n) * 2 * np.pi / n + rng.uniform(-0.25, 0.25, n); hz = rng.uniform(0.34, 0.66, n); e = rng.uniform(0.62, 0.95)
    V = np.array([(r1[i] * math.cos(a[i]), e * r1[i] * math.sin(a[i]), -0.35) for i in range(n)] + [(r2[i] * math.cos(a[i] + .15), e * r2[i] * math.sin(a[i] + .15), hz[i]) for i in range(n)])
    F = [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)] + [[n + i for i in range(n)]]; c = STONE[k]; uv = lambda i: cell(c, 0.5 + 0.38 * V[i][0] + 0.07 * V[i][2], 0.5 + 0.38 * V[i][1] + 0.1 * V[i][2])
    S.add(V, F, [[uv(i) for i in f] for f in F], np.r_[np.full(n, 0.55), np.full(n, 1.0)], V * np.array([1, 1, 0.7]) + np.array([0, 0, 0.45])); return S.done()


def case(L_=3.9, r=0.42):
    """a spent cartridge case lying on its side along +x (5-sided, open at the neck)"""
    S = Shape(); n = 5; a = np.arange(n) * 2 * np.pi / n; V = []; T = []
    for x, q, t in ((0.0, 1.0, 0.75), (0.72 * L_, 0.96, 1.0), (L_, 0.62, 0.85)):
        for i in range(n): V.append((x - L_ / 2, q * r * math.cos(a[i]), r * 0.75 + q * r * math.sin(a[i]))); T.append(t)
    V = np.array(V); F = []
    for k in range(2):
        for i in range(n): j = (i + 1) % n; F.append([k * n + i, (k + 1) * n + i, (k + 1) * n + j, k * n + j])
    F.append([i for i in range(n)]); Nv = np.c_[np.zeros(len(V)), V[:, 1], V[:, 2] - r * 0.75]; Nv[:n, 0] = -0.2
    uv = [[cell(BRASS, 0.2 + 0.6 * (V[i][0] / L_ + 0.5), 0.2 + 0.12 * ((q + (i % n - q % n) % n))) for i in f] for q, f in enumerate(F[:-1])] + [[cell(BRASS, 0.2 + 0.1 * V[i][1] / r, 0.9 + 0.08 * (V[i][2] / r - 0.75)) for i in F[-1]]]
    S.add(V, F, uv, T, Nv); return S.done()


def plank(rng, k, L_=46.0, w=5.0, t=1.5):
    """a loose board, one end broken; no underside"""
    S = Shape(); b = rng.uniform(0.0, 3.0, 2); V = np.array([(-L_ / 2, -w / 2, 0), (L_ / 2 - b[0], -w / 2, 0), (L_ / 2 - b[1], w / 2, 0), (-L_ / 2, w / 2, 0)], float); W_ = V + np.array([0, 0, t]); c = WOOD[k]
    top = [cell(c, 0.02 + 0.96 * (p[0] / L_ + 0.5), 0.1 + 0.36 * (p[1] / w + 0.5)) for p in V]; S.add(W_, [[0, 1, 2, 3]], [top], [1.0] * 4, [(0, 0, 1)] * 4)
    for i in range(4):
        j = (i + 1) % 4; d = V[j] - V[i]; nn = np.array([d[1], -d[0], 0.0]); long_ = i % 2 == 0
        uv = [cell(c, 0.02, 0.6), cell(c, 0.98 if long_ else 0.14, 0.6), cell(c, 0.98 if long_ else 0.14, 0.72), cell(c, 0.02, 0.72)]
        S.add([V[i] - (0, 0, 1.4), V[j] - (0, 0, 1.4), W_[j], W_[i]], [[0, 1, 2, 3]], [uv], [0.55, 0.55, 0.85, 0.85], [nn] * 4)
    return S.done()


def rag(rng, k):
    """an empty, torn sandbag trodden flat: a 4 x 3 sheet with folds, 1-2.6 u high"""
    S = Shape(); nx, ny = 5, 4; V = []; T = []; n = _noise(rng, 32, 5, 3); ph = rng.uniform(0, 6.28, 3)
    for i in range(nx):
        for j in range(ny):
            u, v = i / (nx - 1), j / (ny - 1); e = min(u, 1 - u, v * 0.8, (1 - v) * 0.8); fold = 0.5 + 0.5 * math.sin(9 * u + 4 * v + ph[0])
            z = 0.55 + (1.5 * fold + 0.7 * n[int(u * 31), int(v * 31)]) * min(1.0, 4 * e + 0.12)
            V.append(((u - 0.5) * 17 + 1.6 * math.sin(5 * v + ph[1]) + rng.uniform(-.7, .7), (v - 0.5) * 10 + 1.2 * math.sin(6 * u + ph[2]) + rng.uniform(-.6, .6), z)); T.append(0.66 + 0.34 * fold)
    V = np.array(V); F = []; UV = []
    for i in range(nx - 1):
        for j in range(ny - 1): f = [i * ny + j, (i + 1) * ny + j, (i + 1) * ny + j + 1, i * ny + j + 1]; F.append(f); UV.append([cell(BURLAP[k], (q // ny) / (nx - 1), (q % ny) / (ny - 1) * 0.7) for q in f])
    S.add(V, F, UV, T, [(0.0, 0.0, 1.0)] * len(V)); s = S.done(); fn = np.zeros_like(V)
    for f in F:
        q = np.cross(V[f[1]] - V[f[0]], V[f[3]] - V[f[0]])
        for i in f: fn[i] += q
    s['N'] = fn / np.linalg.norm(fn, axis=1, keepdims=True); return s


def library(seed=70213):
    """name -> list of shapes, every variant once (fixed seed)"""
    r = np.random.RandomState(seed)
    return dict(rosette=[rosette(r, c) for c in (0, 1, 2, 3, 4, 5, 0, 2)], grass=[grass(r, c, h) for c, h in ((0, 10), (2, 12), (1, 11), (3, 12.5), (4, 11.5), (5, 11), (2, 13), (7, 10))],
                tall=[grass(r, c, h, 11, 0.2, 3) for c, h in ((0, 17), (2, 19), (3, 16), (5, 18), (1, 20), (4, 17))], creeper=[creeper(r, c) for c in (0, 1, 2, 3, 5, 1)], herb=[herb(r, c, h) for c, h in ((1, 15), (0, 18), (3, 13), (2, 19), (4, 16))],
                stone=[stone(r, k % 2) for k in range(8)], case=[case()], plank=[plank(r, k % 2, L_, w) for k, (L_, w) in enumerate(((46, 5), (34, 5.5), (58, 4.6), (26, 6)))], rag=[rag(r, k % 2) for k in range(4)])


if __name__ == '__main__':
    a = sys.argv[1:]; H = os.path.dirname(os.path.abspath(__file__))
    if a[:1] == ['materials']: print('\n'.join(materials(a[1] if len(a) > 1 else os.path.join(H, '..', 'out', 'addon'), force=True)))
    elif a[:1] == ['shapes']:
        for k, v in library().items(): print('%-8s %s' % (k, ', '.join('%d tris h %.1f r %.1f' % (s['tris'], s['h'], s['r']) for s in v)))
    else: print(__doc__)
