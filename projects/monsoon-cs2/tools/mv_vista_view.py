"""The big views, drawn on a machine without the game: the generated map with its 3D skybox behind it, sun and shadow, the map's own fog
numbers, leafy tree stand-ins, the skybox's mist / cloud cards with their real textures, and stand-ins for the smoke columns.

  python mv_vista_view.py <map.vmap> <skybox.vmap> <out dir> [view ...] [--w 1600] [--ss 2] [--fog map|grad] [--list] [--stats]
                          [--zoom [--aims f.json]]     3x on the skyline; f.json keeps where it looks, so two maps get the same pictures

--fog map   env_gradient_fog + env_cubemap_fog as the map file sets them (default); grad: the gradient fog alone (if CS2 leaves the
            cubemap fog off the skybox, the far layers get less haze). A view should hold up under both.
--stats     per view: share of the picture under translucent cards, mean layers there (overdraw), sky / far / near share of the pixels
What is true: every world mesh, our own props, the skybox's meshes and cards, positions, sizes, fog curve, sun. What is not: every colour
(guessed from material names), Valve's trees, tree cards and temple silhouettes (stand-ins in the right size and place), the sky picture,
particles, baked light. For massing, silhouette, layers and values; never for texture or mood. AI-generated (Claude) for skink52.
"""
import os, sys, math, re, json, time
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import layout as L
import mv_shots as MS
import mv_env

def _g(x, y): return float(L.height(np.array([float(x)]), np.array([float(y)]))[0])


# ---------------------------------------------------------------- the 15 views: (eye x, y, eye height over the ground or 'z' absolute), target (x, y, z), fov
def views():
    ry = lambda x: float(L.river_y(x)); V = {}
    def add(k, e, dz, t, fov=90.0, label='', z=None): V[k] = dict(eye=(e[0], e[1], z if z is not None else _g(*e) + dz), tgt=t, fov=fov, label=label)
    add('01_ct_first_steps', (3200.0, -2850.0), 64, (-3000.0, 2300.0, 900.0), label='US: first steps out of the firebase, over the gate')
    add('02_t_first_steps', (-2920.0, 2775.0), 64, (3600.0, -2700.0, 800.0), label='PAVN: first steps out of the camp, down the valley')
    add('03_crest_ct_crash', (2161.0, -2561.0), 64, (-1800.0, -2300.0, 420.0), label='US road crest toward the crash site')
    add('04_crest_ct_temple', (2780.0, -1900.0), 64, (2600.0, 1000.0, 520.0), label='US north slope toward the temple')
    add('05_crest_t_village', (-2080.0, 2724.0), 64, (1400.0, 2500.0, 620.0), label='PAVN road crest toward the village')
    add('06_crest_t_paddies', (-3258.0, 1799.0), 64, (-2300.0, -2600.0, 420.0), label='PAVN trail crest toward the paddies')
    add('07_river_bend', (-1950.0, ry(-1950.0) - 230.0), 64, (-5600.0, -100.0, 420.0), label='The river bend, up to the falls')
    add('08_bridge_west', (40.0, -700.0), 0, (-4500.0, 700.0, 700.0), label='The bridge, west', z=L.BRIDGE_DECK_Z + 64)
    add('09_bridge_east', (40.0, L.BRIDGE_Y + 200.0), 0, (3400.0, 1250.0, 620.0), label='The bridge, east: temple against the sun', z=L.BRIDGE_DECK_Z + 64)
    add('10_temple_court', (2210.0, 1260.0), 0, (3300.0, 1500.0, 620.0), label='The temple court', z=271.0)
    add('11_falls', (-4600.0, -600.0), 64, (-5900.0, -240.0, 330.0), label='The falls')
    add('12_ct_heli_climb', (4300.0, -3150.0), 0, (-2600.0, 1500.0, 500.0), label='US helicopter, climbing', z=1700.0)
    add('13_t_heli_climb', (-3300.0, 2700.0), 0, (3000.0, -1500.0, 500.0), label='PAVN helicopter, climbing', z=1500.0)
    add('14_heli_temple', (-900.0, -900.0), 0, (3000.0, 1150.0, 420.0), label='Helicopter approach to the temple', z=1100.0)
    add('15_paddies', (-2810.0, -1630.0), 64, (-3900.0, 3300.0, 900.0), label='The paddies, toward the PAVN hill')
    return V


# ---------------------------------------------------------------- colours (linear albedo; guesses)
def srgb(c): return tuple((v / 255.0) ** 2.2 for v in c)
AB = [(('groundmud03', 'mv_blend_mud_grass', 'mv_ground_valley'), (srgb((104, 86, 60)), srgb((92, 110, 50)))),
      (('groundrock01', 'mv_blend_rock', 'rock_moss'), (srgb((142, 138, 126)), srgb((78, 96, 44)))),
      (('groundgrass01-groundgrass02',), (srgb((74, 94, 44)), srgb((88, 104, 50))))]
FLAT = [('moss', (96, 104, 66)), ('wall_stone', (124, 121, 108)), ('stone', (128, 124, 108)), ('laterite', (140, 92, 70)), ('psp', (108, 104, 96))]


def rows_colour(mat, rows):
    """(n, 3, 3) linear albedo of a world mesh's triangles from the material's name, the blend paint and the tint"""
    for keys, (a, b) in AB:
        if any(k in mat for k in keys):
            w = np.clip(rows[..., 8:9], 0, 1); c = np.array(a) * (1 - w) + np.array(b) * w; return c * np.clip(rows[..., 12:15], 0, 1.5)
    import view_world as VW
    c = next((c for k, c in FLAT if k in mat), None) or VW.colour(mat, (128, 124, 108))
    return np.ones(rows.shape[:2] + (3,)) * np.array(srgb(c)) * np.clip(rows[..., 12:15], 0, 1.5)


# ---------------------------------------------------------------- prop meshes: (P (n,3,3), N (n,3,3), C (n,3,3))
def _leaves(rs, c, r, n, size, col, flat=False):
    """n leaf clumps (two triangles) on the shell of an ellipsoid; normals point out of it, darker underneath. flat: in the x-z plane"""
    d = rs.normal(size=(n, 3)); d /= np.linalg.norm(d, axis=1)[:, None]; d[:, 2] = np.where(d[:, 2] < -0.35, -d[:, 2], d[:, 2])
    if flat: d[:, 1] = 0.0
    q = c + d * r * rs.uniform(0.72 if not flat else 0.1, 1.05, (n, 1))
    u = rs.normal(size=(n, 3)); v = rs.normal(size=(n, 3))
    if flat: u[:, 1] = v[:, 1] = 0.0
    u /= np.linalg.norm(u, axis=1)[:, None]; v -= u * (v * u).sum(1)[:, None]; v /= np.maximum(np.linalg.norm(v, axis=1)[:, None], 1e-6)
    s = size * rs.uniform(0.6, 1.3, (n, 1)); a, b, e, f = q - u * s, q + v * s * 0.7, q + u * s, q - v * s * 0.7
    P = np.concatenate([np.stack([a, b, e], 1), np.stack([a, e, f], 1)]); nn = d.copy()
    if flat: nn = np.tile([0.0, 1.0, 0.25], (n, 1)) + 0.5 * d
    nn /= np.linalg.norm(nn, axis=1)[:, None]; N = np.repeat(np.concatenate([nn, nn])[:, None], 3, 1)
    k = (0.62 + 0.38 * np.clip(d[:, 2], -0.3, 1.0)) * rs.uniform(0.82, 1.18, n); C = np.repeat((np.array(col) * np.concatenate([k, k])[:, None])[:, None], 3, 1)
    return P, N, C


def _prism(p0, p1, r0, r1, col, n=6):
    a = np.linspace(0, 2 * np.pi, n + 1); d = np.stack([np.cos(a), np.sin(a), 0 * a], 1); A = np.array(p0) + d * r0; B = np.array(p1) + d * r1
    P = np.concatenate([np.stack([A[:-1], A[1:], B[1:]], 1), np.stack([A[:-1], B[1:], B[:-1]], 1)])
    N = np.concatenate([np.stack([d[:-1], d[1:], d[1:]], 1), np.stack([d[:-1], d[1:], d[:-1]], 1)]); return P, N, np.ones_like(P) * np.array(col)


def _join(parts): return tuple(np.concatenate([p[i] for p in parts]) for i in range(3))


def _box(lo, hi, col):
    import check_play as CP
    T = np.array(CP.box_tris(lo, hi), float); n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1)[:, None], 1e-9)
    c = T.reshape(-1, 3).mean(0); s = np.sign(((T.mean(1) - c) * n).sum(1)); n *= np.where(s == 0, 1, s)[:, None]
    return T, np.repeat(n[:, None], 3, 1), np.ones_like(T) * np.array(col)


LEAF, BARK = srgb((74, 98, 44)), srgb((92, 80, 62))
CARD_H = {'cluster_01': 959, 'cluster_02': 976, 'large_01': 1212, 'med_01': 972, 'med_02': 687, 'med_03': 694, 'small_01': 454, 'small_02': 666}
_M = {}


def prop_mesh(model, bounds):
    if model in _M: return _M[model]
    rs = np.random.RandomState(sum(ord(c) * (i + 7) for i, c in enumerate(model)) % 2 ** 31)
    nm = os.path.basename(model); lo, hi = (np.array(v, float) for v in bounds(model)); h = hi[2] - lo[2]; w = max(hi[0] - lo[0], hi[1] - lo[1]); cx, cy = (lo[:2] + hi[:2]) / 2; m = None
    if 'tree_card' in nm:
        h = next(v for k, v in CARD_H.items() if k in nm); w = h * (1.25 if 'cluster' in nm else 0.75); p = []
        for t in range(3 if 'cluster' in nm else 1):
            x0 = (t - 1) * w * 0.3 if 'cluster' in nm else 0.0; ht = h * (1.0 if t == 1 or 'cluster' not in nm else rs.uniform(0.7, 0.9)); ww = w * (0.45 if 'cluster' in nm else 0.9)
            s = 0.018 * h; q = np.array([[x0 - s, 0, 0], [x0 + s, 0, 0], [x0 + s, 0, ht * 0.7], [x0 - s, 0, ht * 0.7]], float)
            p.append((np.stack([q[[0, 1, 2]], q[[0, 2, 3]]]), np.tile([0.0, 1.0, 0.2], (2, 3, 1)), np.ones((2, 3, 3)) * np.array(BARK) * 1.2))
            for _ in range(6): p.append(_leaves(rs, np.array([x0 + rs.uniform(-0.3, 0.3) * ww, 0, ht * rs.uniform(0.5, 0.86)]), np.array([ww * 0.24, 1.0, ht * 0.15]), 42, ht * 0.035, np.array(LEAF) * 1.15, flat=True))
        m = _join(p)
    elif 'skybox_bldg' in nm:
        k = nm.split('_bldg_')[1][0]; h = {'a': 658.0, 'b': 694.0, 'c': 1215.0}[k]; W = 2.3 * h if k != 'c' else 1.4 * h; ax = 0 if k == 'a' else 1; p = []; col = srgb((122, 118, 100))
        def bx(u, hw, d, z0, z1):
            a = [0, 0, z0]; b = [0, 0, z1]; a[ax] = u - hw; b[ax] = u + hw; a[1 - ax] = -d; b[1 - ax] = d; p.append(_box(np.array(a, float), np.array(b, float), col))
        bx(0, W / 2, 0.14 * h, 0, 0.22 * h)
        for u, s in ((0.0, 1.0), (-0.42 * W, 0.6), (0.42 * W, 0.6)):
            for i in range(7): f = i / 7.0; bx(u, 0.15 * h * s * (1 - f ** 1.6 * 0.85), 0.15 * h * s * (1 - f ** 1.6 * 0.85), 0.2 * h if i == 0 else (0.2 + 0.8 * f * s) * h if s == 1 else (0.2 + 0.62 * f * s) * h, (0.2 + (0.8 if s == 1 else 0.62) * (f + 1 / 7.0) * s) * h)
        m = _join(p)
    elif 'skybox_rockwall' in nm or ('rock' in nm and model.startswith('models/props')):
        if 'rockwall' in nm: lo, hi = np.array([-337., -108., 0.]), np.array([337., 108., 194.])
        c = (lo + hi) / 2; r = (hi - lo) / 2; P, N, C = _prism((0, 0, -1), (0, 0, 1), 1, 1, srgb((128, 124, 110)), 10)
        import view_world as VW
        T = np.array(VW.blob(0, 0, 0, 1, 1, 10, 6), float); T *= (1 + 0.16 * np.sin(T[..., :1] * 5 + T[..., 1:2] * 7 + T[..., 2:] * 4)); n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); ok = np.linalg.norm(n, axis=1) > 1e-6; T = T[ok]; n = n[ok]
        n /= np.linalg.norm(n, axis=1)[:, None]; n *= np.sign((n * T.mean(1)).sum(1))[:, None]; m = (T * r * 1.05 + c, np.repeat(n[:, None], 3, 1), np.ones_like(T) * np.array(srgb((128, 124, 110))))
    elif any(k in nm for k in ('palm', 'coconut', 'nypa')):
        if 'skybox' in nm: h, w, lo, cx, cy = 31.0, 17.0, np.zeros(3), 0.0, 0.0
        p = [_prism((cx, cy, lo[2]), (cx + 0.03 * h, cy, lo[2] + h * 0.84), h * 0.012, h * 0.009, BARK)]
        for a in rs.uniform(0, 2 * np.pi, 16):
            q = [np.array([cx + 0.03 * h, cy, lo[2] + h * 0.84])]; el = rs.uniform(-0.1, 1.1)
            for k in range(1, 5): f = k / 4; q.append(q[0] + np.array([math.cos(a) * w * 0.48 * f, math.sin(a) * w * 0.48 * f, (el * f - 1.35 * f * f) * w * 0.32]))
            sd = np.array([-math.sin(a), math.cos(a), 0]) * w * 0.05
            for k in range(4):
                A, B = q[k], q[k + 1]; u, v = sd * (1 - 0.5 * abs(k - 1.5) / 1.5), sd * (1 - 0.5 * abs(k + 1 - 1.5) / 1.5) * (0.1 if k == 3 else 1); T = np.array([[A - u, A + u, B + v], [A - u, B + v, B - v]]); p.append((T, np.tile([0, 0, 1.0], (2, 3, 1)), np.ones((2, 3, 3)) * np.array(LEAF) * 1.15))
        m = _join(p)
    elif any(k in nm for k in ('banyan', 'tree', 'mangrove')) and 'root' not in nm and 'vines' not in nm and 'fallen' not in nm:
        dead = 'dead' in nm; r = min(w * 0.05, 34.0) if 'banyan' in nm else w * 0.03; p = []
        for k in range(4 if 'banyan' in nm else 1): a = rs.uniform(0, 6.28); p.append(_prism((cx + math.cos(a) * r, cy + math.sin(a) * r, lo[2]), (cx + math.cos(a) * w * 0.12, cy + math.sin(a) * w * 0.12, lo[2] + h * 0.62), r * 0.8, r * 0.45, BARK))
        for k in range(0 if dead else 15 if w > 300 else 9):
            a = rs.uniform(0, 6.28); d = math.sqrt(rs.rand()) * w * 0.36; z = lo[2] + h * (0.88 - 0.36 * (d / (w * 0.36)) ** 1.5 * rs.uniform(0.6, 1.1)) - h * 0.07
            p.append(_leaves(rs, np.array([cx + math.cos(a) * d, cy + math.sin(a) * d, z]), np.array([w * 0.17, w * 0.17, h * 0.115]), 80, w * 0.038, LEAF))
        m = _join(p)
    elif any(k in nm for k in ('foliage', 'fern', 'grass', 'reed', 'rice', 'bamboo', 'bush', 'taro', 'yucca', 'dogwood', 'plant', 'vine', 'ivy', 'shrub', 'leaf')) and not nm.startswith('bamboo_fence'):
        c = (lo + hi) / 2; m = _leaves(rs, c, (hi - lo) * 0.42, 60 if w > 60 else 26, max(w, h) * 0.09, np.array(LEAF) * (1.25 if 'grass' in nm or 'rice' in nm or 'reed' in nm else 1.0))
    if m is None:
        import view_world as VW, check_play as CP, glob
        path = None; name = nm[:-5]
        if model.startswith('models/mv/') and '/ext/' not in model:
            fs = sorted(glob.glob(os.path.join(CP.ADDON, 'models', 'mv', name, name + '_lod*.smd'))); path = fs[min(1, len(fs) - 1)] if fs else None
        mc = np.array(srgb(VW.model_colour(model)))
        if path:
            T, C = VW.smd_mesh(path, 9000); n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1)[:, None], 1e-9)
            C = np.where(C[:, :1] < 0, mc[None], (np.maximum(C, 0) / 255.0) ** 2.2); m = (T, np.repeat(n[:, None], 3, 1), np.repeat(C[:, None], 3, 1))
        else: m = _box(lo, hi, mc)
    _M[model] = m
    return m


# ---------------------------------------------------------------- shaders
HEAD = "#version 330\nuniform mat4 mvp; uniform mat4 lvp; uniform vec3 eye;\n"
VSW = HEAD + "in vec3 p; in vec3 n; in vec3 c; out vec3 vp; out vec3 vn; out vec3 vc; void main(){ vp = p; vn = n; vc = c; gl_Position = mvp * vec4(p, 1.0); }"
VSP = HEAD + """in vec3 p; in vec3 n; in vec3 c; in vec4 i0; in vec4 i1; in vec4 i2; in vec3 it; out vec3 vp; out vec3 vn; out vec3 vc;
void main(){ vec4 q = vec4(p, 1.0); vp = vec3(dot(i0, q), dot(i1, q), dot(i2, q)); vn = vec3(dot(i0.xyz, n), dot(i1.xyz, n), dot(i2.xyz, n)); vc = c * it; gl_Position = mvp * vec4(vp, 1.0); }"""
FOG = """uniform vec3 fogc, hazec, sund; uniform vec4 gf, cf; uniform float cubeon;      // gf: start, end, max, exponent (env_gradient_fog); cf the same (env_cubemap_fog)
vec3 fog(vec3 col, vec3 P){ float d = length(P - eye);
  float a = gf.z * pow(clamp((d - gf.x) / (gf.y - gf.x), 0.0, 1.0), gf.w);
  float hz = clamp((P.z + 40.0) / 1940.0, 0.0, 1.0); float b = cubeon * cf.z * pow(clamp((d - cf.x) / (cf.y - cf.x), 0.0, 1.0), cf.w) * pow(1.0 - hz, 1.2);
  float s = pow(max(dot(normalize(P - eye), sund), 0.0), 5.0); return mix(mix(col, fogc, a), hazec * (1.0 + 0.55 * s), b); }
float h3(vec3 p){ p = fract(p * vec3(0.1031, 0.1030, 0.0973)); p += dot(p, p.yxz + 33.33); return fract((p.x + p.y) * p.z); }
float vn3(vec3 p){ vec3 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f); return mix(mix(mix(h3(i), h3(i + vec3(1,0,0)), f.x), mix(h3(i + vec3(0,1,0)), h3(i + vec3(1,1,0)), f.x), f.y),
  mix(mix(h3(i + vec3(0,0,1)), h3(i + vec3(1,0,1)), f.x), mix(h3(i + vec3(0,1,1)), h3(i + vec3(1,1,1)), f.x), f.y), f.z); }
"""
FSO = "#version 330\nuniform vec3 eye; uniform mat4 lvp; uniform sampler2D shadow; uniform float far, world; uniform vec3 sunc, skyc;\nin vec3 vp; in vec3 vn; in vec3 vc; out vec4 o;\n" + FOG + """
void main(){ if (world > 0.5 && !gl_FrontFacing) discard;
  vec3 N = normalize(vn); vec3 V = normalize(eye - vp); if (world < 0.5 && dot(N, V) < -0.2 && far < 0.5) N = normalize(N + V * 0.6);
  float k = far > 0.5 ? 0.25 : 1.0; float t = 0.62 * vn3(vp * 0.013 * k) + 0.38 * vn3(vp * 0.06 * k); vec3 C = vc * (0.74 + 0.52 * t);
  float ndl = max(dot(N, sund), 0.0); if (world < 0.5) ndl = ndl * 0.75 + 0.14;
  float sh = 1.0; if (far < 0.5) { vec4 q = lvp * vec4(vp + N * 5.0, 1.0); vec3 s = q.xyz * 0.5 + 0.5; sh = 0.0; vec2 tx = 1.0 / vec2(textureSize(shadow, 0));
    for (int i = -1; i <= 1; i++) for (int j = -1; j <= 1; j++) sh += (s.z - 0.0012 > texture(shadow, s.xy + vec2(i, j) * tx).r) ? 0.0 : 1.0; sh /= 9.0; if (any(lessThan(s.xy, vec2(0))) || any(greaterThan(s.xy, vec2(1)))) sh = 1.0; }
  vec3 col = C * (sunc * ndl * sh / 3.14159 + skyc * (0.5 + 0.5 * N.z) * 0.5 + vec3(0.03)); o = vec4(fog(col, vp), 1.0); }"""
FSWAT = "#version 330\nuniform vec3 eye; uniform vec3 sunc, skyc;\nin vec3 vp; in vec3 vn; in vec3 vc; out vec4 o;\n" + FOG + """
void main(){ vec3 V = normalize(eye - vp); vec3 N = normalize(vec3(0.03 * (vn3(vp * 0.05) - 0.5), 0.03 * (vn3(vp * 0.05 + 9.0) - 0.5), 1.0)); float F = 0.04 + 0.96 * pow(1.0 - max(dot(N, V), 0.0), 5.0);
  vec3 R = reflect(-V, N); vec3 sk = hazec * (1.15 + 1.2 * pow(max(dot(R, sund), 0.0), 8.0)); vec3 col = mix(vec3(0.045, 0.055, 0.035), sk, F) + sunc * pow(max(dot(R, sund), 0.0), 350.0) * 0.6; o = vec4(fog(col, vp), 1.0); }"""
VSC = HEAD + "in vec3 p; in vec2 uv; in vec4 c; out vec3 vp; out vec2 vuv; out vec4 vc; void main(){ vp = p; vuv = uv; vc = c; gl_Position = mvp * vec4(p, 1.0); }"
FSC = "#version 330\nuniform vec3 eye; uniform sampler2D tc, ta; uniform vec3 tint; uniform float add, plain, count, nofog;\nin vec3 vp; in vec2 vuv; in vec4 vc; out vec4 o;\n" + FOG + """
void main(){ float a = plain > 0.5 ? 1.0 : texture(ta, vuv).r; vec3 c = plain > 0.5 ? vec3(1.0) : pow(texture(tc, vuv).rgb, vec3(2.2)); a *= vc.a; c *= vc.rgb * tint;
  if (count > 0.5) { o = vec4(a > 0.004 ? 1.0 : 0.0, a, 0.0, 0.0); return; }
  if (add > 0.5) { float d = length(vp - eye); float g = gf.z * pow(clamp((d - gf.x) / (gf.y - gf.x), 0.0, 1.0), gf.w); o = vec4(c * a * (1.0 - g), 0.0); return; }
  o = vec4((nofog > 0.5 ? c : fog(c, vp)) * a, a); }"""
VSD = "#version 330\nin vec2 p; out vec2 q; void main(){ q = p; gl_Position = vec4(p, 0.9999, 1.0); }"
FSD = "#version 330\nuniform mat4 inv; uniform vec3 eye; in vec2 q; out vec4 o;\n" + FOG + """
void main(){ vec4 w = inv * vec4(q, 1.0, 1.0); vec3 d = normalize(w.xyz / w.w - eye); float e = max(d.z, 0.0); vec2 u = d.xy / (e + 0.16);
  float n = 0.5 * vn3(vec3(u * 1.1, 1.7)) + 0.3 * vn3(vec3(u * 2.7, 4.0)) + 0.2 * vn3(vec3(u * 6.0, 8.0)); float s = pow(max(dot(d, sund), 0.0), 6.0);
  vec3 c = hazec * mix(1.0, 0.70 + 0.95 * n, smoothstep(0.0, 0.35, e)) * (1.0 + 1.5 * s); o = vec4(c, 1.0); }"""
VSS = "#version 330\nuniform mat4 lvp; in vec3 p; void main(){ gl_Position = lvp * vec4(p, 1.0); }"
VSSI = "#version 330\nuniform mat4 lvp; in vec3 p; in vec4 i0; in vec4 i1; in vec4 i2; void main(){ vec4 q = vec4(p, 1.0); gl_Position = lvp * vec4(dot(i0, q), dot(i1, q), dot(i2, q), 1.0); }"
FSS = "#version 330\nvoid main(){}"


def keyed(ents, cls):
    return next((e for e in ents if e['cls'] == cls), None)


def map_fog(vmap):
    """the fog numbers of a generated map: (gradient (start, end, max, exponent), cubemap the same, colour)"""
    import vmapedit as V
    m = V.Map(vmap); g = (450., 9000., .42, 1.25); c = (300., 9000., .88, 1.3); col = mv_env.env()['fog']
    for e in m.entities():
        k = m.cls(e); P = lambda n, d: m.P(e, n, d) or d
        if k == 'env_gradient_fog': g = tuple(float(P(n, d)) for n, d in (('fogstart', '450'), ('fogend', '9000'), ('fogmaxopacity', '0.42'), ('fogfalloffexponent', '1.25'))); col = P('fogcolor', col)
        elif k == 'env_cubemap_fog': c = tuple(float(P(n, d)) for n, d in (('cubemapfogstartdistance', '300'), ('cubemapfogenddistance', '9000'), ('cubemapfogmaxopacity', '0.88'), ('cubemapfogfalloffexponent', '1.3')))
    return g, c, col


CARD = ('mv_sky_', 'mv_vista_', 'mv_fall_')
SKIP = ('overlay', 'decals', 'caustics', 'fall_streak', 'fall_shore', 'fall_collar', 'fall_wake', 'fall_boil', 'fall_drift')     # thin layers on the ground and water: nothing at this distance


class View:
    def __init__(self, vmap, sky, fog='map'):
        import placer, mv_stock, mv_models, moderngl
        self.g = moderngl; self.c = __import__('gl_ctx').context(); self.E = mv_env.env()
        T = dict(mv_stock.STOCK)
        try: T.update(mv_models.bounds_table())
        except Exception as e: print('bounds_table:', e)
        self.B = placer.Bounds(table=T)
        self.gf, self.cf, fc = map_fog(vmap); self.cube = 1.0 if fog == 'map' else 0.0
        self.fogc = np.array([float(v) / 255 for v in fc.split()]) ** 2.2; self.haze = np.array(self.E['horizon_lin']); self.sun = np.array(mv_env.sun_dir())
        P = lambda v, f: self.c.program(vertex_shader=v, fragment_shader=f)
        self.pw, self.pp, self.pt, self.pc, self.pd, self.ps, self.psi = P(VSW, FSO), P(VSP, FSO), P(VSW, FSWAT), P(VSC, FSC), P(VSD, FSD), P(VSS, FSS), P(VSSI, FSS)
        main = MS.load_scene(vmap)
        import make_sky  # noqa: F401 (texture sizes)
        self.sets = [self.part(self.sky(sky), True), self.part(main, False)]
        self.tex = {}; self.shadow()

    def sky(self, path):
        s = MS.load_scene(path, 'all'); k = 16.0; hx, hy = L.TERRAIN_X, L.TERRAIN_Y; G = {}
        for m, r in s['groups'].items():
            r = r.copy(); r[:, :, :3] *= k; r = r[~((np.abs(r[..., 0]) < hx) & (np.abs(r[..., 1]) < hy)).all(1)]
            if len(r): G[m] = r
        return dict(groups=G, water=s['water'][:0], props=[dict(p, o=[v * k for v in p['o']], s=[v * k for v in p['s']]) for p in s['props']], fx=[dict(f, o=[v * k for v in f['o']]) for f in s['fx']])

    def buf(self, *a): return self.c.buffer(np.concatenate([np.asarray(x, 'f4').reshape(-1, np.asarray(x).shape[-1]) for x in a], 1).astype('f4').tobytes())

    def part(self, sc, far):
        W = []; cards = []; solid = []; t0 = time.time()
        for m, r in sc['groups'].items():
            if any(k in m for k in SKIP): continue
            if 'mv_vista_far' in m or 'mv_vista_ridge' in m: solid.append((m, r)); continue          # opaque, unlit, painted
            if any(k in m for k in CARD): cards.append((m, r)); continue
            W.append(np.concatenate([r[..., :6], rows_colour(m, r)], 2))
        W = np.concatenate(W); vb = self.c.buffer(W.reshape(-1, 9).astype('f4').tobytes()); S = dict(far=far, cards=cards, solid=solid, inst=[], n=3 * len(W))
        S['w'] = self.c.vertex_array(self.pw, [(vb, '3f 3f 3f', 'p', 'n', 'c')]); S['ws'] = self.c.vertex_array(self.ps, [(vb, '3f 24x', 'p')])
        w = np.asarray(sc['water'], 'f4').reshape(-1, 3, 3); S['t'] = None
        if len(w): z = np.zeros_like(w); S['t'] = self.c.vertex_array(self.pt, [(self.buf(w, z, z), '3f 3f 3f', 'p', 'n', 'c')])
        by = {}
        for p in sc['props']:
            if 'lightshaft' in p['model'] or 'rotor' in p['model']: continue          # rotors: a box over the parked helicopter here
            R = MS.rot_matrix(p['a']); rc = np.array([float(v) for v in p['rc'].split()[:3]]) / 255.0
            by.setdefault(p['model'], []).append((np.r_[np.c_[R * np.array(p['s']), np.array(p['o'])].reshape(-1), rc ** 1.6], p.get('fmax', 0), p['o']))
        nt = 0
        for m, L_ in by.items():
            P, N, C = prop_mesh(m, self.B); vb = self.buf(P, N, C); S['inst'].append((vb, 3 * len(P), np.array([q[0] for q in L_], 'f4'), np.array([q[1] for q in L_]), np.array([q[2] for q in L_], float))); nt += len(P) * len(L_)
        S['fx'] = sc.get('fx', [])
        print('%s: %d world triangles, %d props of %d models (%d stand-in triangles), %d card materials (%.0f s)' % ('sky' if far else 'map', len(W), sum(len(v) for v in by.values()), len(by), nt, len(cards), time.time() - t0), flush=True)
        return S

    def inst(self, prog, S, fmt, eye=None):
        for vb, n, rows, fm, o in S['inst']:
            if eye is not None and not S['far']:
                keep = (fm <= 0) | (np.linalg.norm(o - eye, axis=1) < fm); rows = rows[keep]
                if not len(rows): continue
            ib = self.c.buffer(rows.tobytes())
            va = self.c.vertex_array(prog, [(vb, '3f 3f 3f' if fmt else '3f 24x', *(('p', 'n', 'c') if fmt else ('p',))), (ib, '4f 4f 4f 3f /i' if fmt else '4f 4f 4f 12x /i', *(('i0', 'i1', 'i2', 'it') if fmt else ('i0', 'i1', 'i2')))])
            va.render(self.g.TRIANGLES, vertices=n, instances=len(rows)); va.release(); ib.release()

    def shadow(self):
        S = self.sets[1]; c = np.array([0.0, 0.0, 300.0]); self.lvp = MS.ortho(-9400, 9400, -7000, 7000, 100, 30000) @ MS.look(c + self.sun * 14000, c)
        self.sm = self.c.depth_texture((8192, 6144)); f = self.c.framebuffer(depth_attachment=self.sm); f.use(); f.clear(depth=1.0); self.c.enable(self.g.DEPTH_TEST); self.c.disable(self.g.CULL_FACE)
        for p in (self.ps, self.psi): p['lvp'].write(self.lvp.T.astype('f4').tobytes())
        S['ws'].render(self.g.TRIANGLES); self.inst(self.psi, S, False)

    def u(self, p, **k):
        for n, v in k.items():
            if n in p:
                if isinstance(v, np.ndarray) and v.size == 16: p[n].write(v.T.astype('f4').tobytes())
                else: p[n].value = tuple(float(x) for x in v) if hasattr(v, '__len__') else v

    def card_tex(self, mat):
        if mat in self.tex: return self.tex[mat]
        if 'mv_fall' in mat:                                     # the PC's pictures: plain falling white here
            self.tex[mat] = (self.c.texture((1, 1), 3, b'\xff\xff\xff', alignment=1), self.c.texture((1, 1), 1, b'\x60', alignment=1), [0.5, 0.52, 0.52], 0.0); return self.tex[mat]
        txt = open(os.path.join(MS.ADDON, mat)).read(); q = lambda k: (re.search(k + r'\s+"([^"]+)"', txt) or [None, None])[1]
        def load(p, mode):
            im = Image.open(os.path.join(MS.ADDON, p)).convert(mode) if p and os.path.exists(os.path.join(MS.ADDON, p)) else Image.new(mode, (4, 4), 255 if mode == 'L' else (255, 255, 255))
            t = self.c.texture(im.size, len(mode), im.tobytes(), alignment=1); t.build_mipmaps(); t.filter = (self.g.LINEAR_MIPMAP_LINEAR, self.g.LINEAR); return t
        tc = load(q('TextureColor'), 'RGB'); ta = load(q('TextureTranslucency') or q('TextureOpacity'), 'L'); tt = q('g_vColorTint'); tint = [float(v) for v in tt.strip('[] ').split()[:3]] if tt else [1, 1, 1]
        self.nofog = getattr(self, 'nofog', set()) | ({mat} if re.search(r'g_bFogEnabled 0', txt) else set()); self.tex[mat] = (tc, ta, tint, 1.0 if re.search(r'F_ADDITIVE_BLEND\s+1|F_BLEND_MODE\s+2', txt) else 0.0); return self.tex[mat]

    def smoke_tex(self):
        if 'smoke' not in self.tex:
            from noise import fbm
            v, u = np.mgrid[0:256, 0:128]; u = u / 127.0; v = v / 255.0; n = fbm(u * 5, v * 9, 0.3, 4, seed=5); w = 0.10 + 0.34 * (1 - v) ** 0.8; cx = 0.30 + 0.32 * (1 - v) ** 1.5 + 0.05 * n
            a = np.clip(1 - np.abs(u - cx) / w + 0.5 * n, 0, 1) ** 1.3 * np.clip(v * 3.2, 0, 1) * (0.35 + 0.65 * v); a[:, :3] = a[:, -3:] = 0
            t = self.c.texture((128, 256), 1, (np.clip(a, 0, 1) * 235).astype('u1').tobytes(), alignment=1); t.build_mipmaps(); w_ = self.c.texture((1, 1), 3, b'\xff\xff\xff', alignment=1); self.tex['smoke'] = (w_, t)
        return self.tex['smoke']

    def draw_solid(self, S, eye):
        for m, r in S['solid']:
            tc, ta, tint, add = self.card_tex(m); n = np.cross(r[:, 1, :3] - r[:, 0, :3], r[:, 2, :3] - r[:, 0, :3]); r = r[((eye - r[..., :3].mean(1)) * n).sum(1) > 0]; tc.use(1); ta.use(2); self.u(self.pc, tc=1, ta=2, tint=tint, add=0.0, plain=0.0, count=0.0, nofog=1.0)
            va = self.c.vertex_array(self.pc, [(self.c.buffer(np.concatenate([r[..., :3], r[..., 6:8], np.ones(r.shape[:2] + (4,))], 2).astype('f4').tobytes()), '3f 2f 4f', 'p', 'uv', 'c')]); va.render(self.g.TRIANGLES); va.release()

    def draw_cards(self, S, eye, count=False):
        c = self.c; g = self.g; L_ = []
        for m, r in S['cards']:
            tc, ta, tint, add = self.card_tex(m); ce = r[..., :3].mean(1); d = np.linalg.norm(ce - eye, axis=1)
            n = np.cross(r[:, 1, :3] - r[:, 0, :3], r[:, 2, :3] - r[:, 0, :3]); two = 'mv_fall' in m; ok = two | (((eye - ce) * n).sum(1) > 0)
            V = np.concatenate([r[..., :3], r[..., 6:8], r[..., 12:16]], 2)
            for i in np.nonzero(ok)[0]: L_.append((d[i], m, V[i]))
        for f in S['fx']:                                        # smoke columns: a leaning plume, about 1,900 u high in the skybox, 420 in the map
            e = f['effect']
            if not re.search('smokestack|smoke_dark', e): continue
            h = 1900.0 if S['far'] else 420.0; o = np.array(f['o']); v = o - eye; s = np.array([v[1], -v[0], 0]) / max(np.hypot(v[0], v[1]), 1) * h * 0.28; col = (0.10, 0.10, 0.10) if 'dark' in e else (0.36, 0.37, 0.37)
            q = [np.r_[o + s * (2 * a - 0.6 * 1.0) + [0, 0, h * (1 - b)], a, b, col, 0.8] for a, b in ((0, 1), (1, 1), (1, 0), (0, 0))]
            for t in ((0, 1, 2), (0, 2, 3)): L_.append((np.linalg.norm(v), 'smoke', np.array([q[i] for i in t])))
        if not L_: return
        L_.sort(key=lambda t: -t[0]); c.enable(g.BLEND); c.depth_mask = False; i = 0; c.blend_func = (g.ONE, g.ONE) if count else (g.ONE, g.ONE_MINUS_SRC_ALPHA)
        while i < len(L_):
            j = i
            while j < len(L_) and L_[j][1] == L_[i][1]: j += 1
            m = L_[i][1]
            if m == 'smoke': (tc, ta), tint, add = self.smoke_tex(), (1, 1, 1), 0.0
            else: tc, ta, tint, add = self.card_tex(m)
            tc.use(1); ta.use(2); self.u(self.pc, tc=1, ta=2, tint=tint, add=add, plain=0.0, count=1.0 if count else 0.0, nofog=1.0 if m in getattr(self, 'nofog', ()) else 0.0)
            vb = c.buffer(np.array([t[2] for t in L_[i:j]], 'f4').tobytes()); va = c.vertex_array(self.pc, [(vb, '3f 2f 4f', 'p', 'uv', 'c')]); va.render(g.TRIANGLES); va.release(); vb.release(); i = j
        c.disable(g.BLEND); c.depth_mask = True

    def draw(self, eye, tgt, fov, W, H, ss=2, stats=False):
        c = self.c; g = self.g; eye = np.array(eye, float); Wp, Hp = W * ss, H * ss
        vf = 2 * math.degrees(math.atan(math.tan(math.radians(fov) / 2) * 0.75))                   # CS2's fov is for 4:3: 90 -> 73.7 up and down, 106 across on 16:9
        M = MS.persp(vf, W / H, 6.0, 70000.0) @ MS.look(eye, tgt)
        f = c.framebuffer([c.renderbuffer((Wp, Hp), 4, dtype='f4')], c.depth_renderbuffer((Wp, Hp))); f.use(); f.clear(depth=1.0); c.enable(g.DEPTH_TEST); c.disable(g.CULL_FACE); self.sm.use(0)
        for p in (self.pw, self.pp, self.pt, self.pc, self.pd):
            self.u(p, mvp=M, lvp=self.lvp, inv=np.linalg.inv(M), eye=eye, fogc=self.fogc, hazec=self.haze, sund=self.sun, gf=self.gf, cf=self.cf, cubeon=self.cube, shadow=0,
                   sunc=np.array([1.0, 0.91, 0.77]) * 3.1, skyc=np.array([float(v) / 255 for v in self.E['sun']['skycolor'].split()]) ** 1.2 * 0.95)
        c.disable(g.DEPTH_TEST); q = c.buffer(np.array([-1, -1, 1, -1, -1, 1, 1, 1], 'f4').tobytes()); c.vertex_array(self.pd, [(q, '2f', 'p')]).render(g.TRIANGLE_STRIP); c.enable(g.DEPTH_TEST); st = {}
        def depth(): return np.frombuffer(f.read(components=1, attachment=-1, dtype='f4'), 'f4').reshape(Hp, Wp)
        for S in self.sets:
            if not S['far']: skyd = depth() < 1.0 if stats else None; f.color_mask = (False,) * 4; f.clear(depth=1.0); f.color_mask = (True,) * 4; f.use()
            for p in (self.pw, self.pp): self.u(p, far=1.0 if S['far'] else 0.0)
            self.u(self.pw, world=1.0); self.u(self.pp, world=0.0); S['w'].render(g.TRIANGLES); self.inst(self.pp, S, True, eye)
            if S['t']: S['t'].render(g.TRIANGLES)
            self.draw_solid(S, eye)
            self.draw_cards(S, eye)
        raw = np.frombuffer(f.read(components=3, dtype='f4'), 'f4').reshape(Hp, Wp, 3)[::-1]
        if stats:
            self.far_mask = (skyd & ~(depth() < 1.0))[::-1].copy()
            near = depth() < 1.0; fc = c.framebuffer([c.renderbuffer((Wp, Hp), 4, dtype='f4')], c.depth_renderbuffer((Wp, Hp))); fc.use(); fc.clear(); c.disable(g.DEPTH_TEST); self.draw_cards(self.sets[0], eye, True)
            # hidden cards cost nothing where the map has drawn first; CS2 draws the skybox before or after: both numbers
            n = np.frombuffer(fc.read(components=4, dtype='f4'), 'f4').reshape(Hp, Wp, 4)[..., 0]; vis = n * ~near
            st = dict(map=round(float(near.mean()), 3), skybox=round(float((skyd & ~near).mean()), 3), sky=round(float((~skyd & ~near).mean()), 3), layers_all=round(float(n.mean()), 3), layers_visible=round(float(vis.mean()), 3), max_layers=int(n.max())); fc.release()
        self.near_z = depth()[::-1].copy() if stats else None
        x = raw * 1.7; y = np.clip((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14), 0, 1) ** (1 / 2.2); f.release()
        return Image.fromarray((y * 255).astype('u1')).resize((W, H), Image.LANCZOS), st


def aim(R, v):
    """where a 3x zoom shows most of the skyline: (target, fov). Taken from the map given, so render the version to compare with --aims <file> of this one"""
    from scipy.ndimage import uniform_filter
    R.draw(v['eye'], v['tgt'], v['fov'], 320, 180, 1, True); m = R.far_mask.astype(float); b = uniform_filter(m, (60, 107), mode='constant'); b[:30] = b[-30:] = 0; b[:, :53] = b[:, -53:] = 0
    y, x = np.unravel_index(int(np.argmax(b)), b.shape); f = np.array(v['tgt'], float) - v['eye']; f /= np.linalg.norm(f); r = np.cross(f, [0, 0, 1.0]); r /= np.linalg.norm(r); u = np.cross(r, f); t = math.tan(math.radians(v['fov']) / 2) * 0.75
    d = f + r * ((x + 0.5) / 160 - 1) * t * 16 / 9 + u * (1 - (y + 0.5) / 90) * t; return [float(q) for q in np.array(v['eye']) + d * 5000.0], 2 * math.degrees(math.atan(math.tan(math.radians(v['fov']) / 2) / 3))


def main(a):
    opt = {k: a[a.index(k) + 1] for k in ('--w', '--ss', '--fog', '--aims') if k in a}; flags = [x for x in a if x in ('--list', '--stats', '--zoom')]; skip = set(opt.values())
    pos = [x for x in a if not x.startswith('--') and x not in skip]; V = views()
    if '--list' in flags or len(pos) < 3:
        print(__doc__); [print('  %-20s %s  eye %s' % (k, v['label'], [round(q) for q in v['eye']])) for k, v in V.items()]; return
    W = int(opt.get('--w', 1600)); os.makedirs(pos[2], exist_ok=True); R = View(pos[0], pos[1], opt.get('--fog', 'map')); out = {}; af = opt.get('--aims'); A = json.load(open(af)) if af and os.path.exists(af) else {}
    for k in pos[3:] or list(V):
        k = next(n for n in V if n.startswith(k)); v = V[k]; t0 = time.time()
        if '--zoom' in flags: A.setdefault(k, aim(R, v)); v = dict(v, tgt=A[k][0], fov=A[k][1])
        im, st = R.draw(v['eye'], v['tgt'], v['fov'], W, W * 9 // 16, int(opt.get('--ss', 2)), '--stats' in flags)
        im.save(os.path.join(pos[2], k + '.png')); out[k] = st; print('%s %.1f s %s' % (k, time.time() - t0, st or ''), flush=True)
    if af and '--zoom' in flags: json.dump(A, open(af, 'w'), indent=1)
    if '--stats' in flags: json.dump(out, open(os.path.join(pos[2], 'stats.json'), 'w'), indent=1)


if __name__ == '__main__': main(sys.argv[1:])
