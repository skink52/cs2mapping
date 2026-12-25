"""Greenery for the karst towers (round 7 A, PLAN_R7 item 1): what grows on a limestone cliff. Card models from p_grass's kit (painted strips,
one shared atlas, alpha test, LODs), all non-solid. Origin = the point on the ledge, +x away from the rock, the back of the plant at x ~ -10.
  karst_shrub_a  a wide ledge thicket: leafy bushes, arching blades and creepers hanging over the edge   (about 230 x 130, 95 up, 170 down)
  karst_shrub_b  a creeper curtain under a small bush, for steep faces and the rim                        (about 170 x 80, 60 up, 250 down)
  karst_tree     a small crooked tree leaning out of a crack, bush at its foot                            (about 210 x 190, 225 up)
Placed by mv_karst.dress(). Offline renders only. AI-generated (Claude) for skink52."""
import numpy as np
import p_grass as G
from p_grass import Strip, mix

DEEP, MID, LIT, YEL = (0.095, 0.130, 0.055), (0.190, 0.245, 0.095), (0.350, 0.405, 0.165), (0.50, 0.48, 0.21)
TWIG = (0.17, 0.13, 0.09)
_I = {}


def _leaf(s, rng, p, ang, l, w, dep):
    """one small leaf, folded on its midrib; dep 0 (inside, dark) .. 1 (outside, lit)"""
    d = np.array([np.sin(ang), np.cos(ang)]); n = np.array([d[1], -d[0]]); p = np.asarray(p, float)
    c = mix(DEEP, MID, min(1.0, dep * 2)) if dep < 0.5 else mix(MID, YEL if rng.rand() < 0.10 else LIT, dep * 2 - 1); c = np.asarray(c) * rng.uniform(0.86, 1.14)
    m = p + d * l * 0.45; t = p + d * l
    s.poly([p, m + n * w / 2, t, m], c * 1.13); s.poly([p, m, t, m - n * w / 2], c * 0.87)


def bush(seed, w=130.0, h=105.0, q=4.0, n=900, lf=(8.0, 13.0)):
    """a leafy crown section: 5-7 leaf clouds at different heights on a few twigs, sky between them"""
    if ('b', seed) in _I: return _I['b', seed]
    rng = np.random.RandomState(seed); s = Strip(w, h, q); m = rng.randint(6, 9)
    C = np.stack([rng.uniform(-0.34, 0.34, m) * w, rng.uniform(0.18, 0.78, m) * h], 1); R = rng.uniform(0.13, 0.22, m) * w
    for c in C:
        a = np.array([rng.normal(0, w * 0.04), -1.0]); k = (a + c) / 2 + rng.normal(0, 5, 2)
        s.ribbon([a, k, c], [1.6, 1.1, 0.5], TWIG, TWIG)
    P = []
    for i in range(n):
        j = rng.randint(m); a = rng.uniform(0, 6.283); f = np.sqrt(rng.rand()); p = C[j] + R[j] * f * np.array([np.cos(a), 0.78 * np.sin(a)])
        up = 0.5 + 0.5 * np.sin(a) * f
        P.append((0.25 + 0.45 * up + 0.3 * rng.rand() - 0.2 * (1 - f), p, a, f))
    for dep, p, a, f in sorted(P, key=lambda t: t[0]):
        if abs(p[0]) > w / 2 - 9 or not 3 < p[1] < h - 10: continue
        l = rng.uniform(*lf); _leaf(s, rng, p, np.arctan2(np.cos(a), np.sin(a)) + rng.normal(0, 0.8), l, l * rng.uniform(0.42, 0.6), float(np.clip(dep, 0, 1)))
    _I['b', seed] = s.done(); return _I['b', seed]


def creeper(seed, w=110.0, h=210.0, q=3.2, strands=15):
    """hanging creepers: strands of uneven length with small leaves, thick at the top (the strip's top is the ledge)"""
    if ('c', seed) in _I: return _I['c', seed]
    rng = np.random.RandomState(seed); s = Strip(w, h, q)
    for k in range(strands):
        x = rng.uniform(-0.40, 0.40) * w; L_ = h * float(np.clip(rng.gamma(2.6, 0.22), 0.2, 0.97)); dep = (k + 0.5) / strands; m = 12
        t = np.linspace(0, 1, m); X = x + np.cumsum(rng.normal(0, 1.5, m)); Z = h - 1.0 - t * L_
        X = np.clip(X, -w / 2 + 9, w / 2 - 9); s.ribbon(np.stack([X, Z], 1), np.linspace(0.8, 0.35, m), TWIG, mix(TWIG, MID, 0.5))
        for i in range(int(L_ / 2.1)):
            f = rng.rand() ** 1.15; px = np.interp(f, t, X) + rng.normal(0, 2.6 * (1 - 0.5 * f)); pz = h - 2.0 - f * L_
            l = rng.uniform(7, 12) * (1 - 0.35 * f)
            if pz - l < 1 or abs(px) > w / 2 - 8: continue
            _leaf(s, rng, (px, pz), np.pi + rng.normal(0, 0.85), l, l * rng.uniform(0.45, 0.62), float(np.clip(0.15 + 0.6 * dep + rng.normal(0, 0.16), 0, 1)))
    _I['c', seed] = s.done(); return _I['c', seed]


def blades(seed, w=120.0, h=95.0, q=4.0, n=30):
    """an arching tuft (wild grass, dracaena-like): long blades from one foot"""
    if ('g', seed) in _I: return _I['g', seed]
    rng = np.random.RandomState(seed); s = Strip(w, h, q)
    for i in range(n):
        dep = (i + 0.5) / n; ang = rng.uniform(-1.05, 1.05); c = mix(MID, mix(LIT, YEL, 0.4), dep)
        s.leaf(rng.normal(0, 3.5), -1.0, ang, h * rng.uniform(0.65, 1.25) * (1 - 0.18 * abs(ang)), rng.uniform(3.0, 4.8), mix(DEEP, c, 0.5), c, droop=rng.uniform(0.5, 1.7))
    _I['g', seed] = s.done(); return _I['g', seed]


def trunk(seed, w=26.0, h=150.0, q=4.0):
    """a crooked stem with two forks"""
    if ('t', seed) in _I: return _I['t', seed]
    rng = np.random.RandomState(seed); s = Strip(w, h, q); t = np.linspace(0, 1, 14); X = 3.4 * np.sin(t * 7.0 + 0.6) * t; hw = 5.6 * (1 - t) ** 0.8 + 1.5
    s.ribbon(np.stack([X, -1 + t * (h - 4)], 1), hw, (0.20, 0.17, 0.13), (0.30, 0.27, 0.22), fold=0.22)
    for i in range(60):
        f = rng.rand(); x = np.interp(f, t, X) + rng.uniform(-0.8, 0.8) * np.interp(f, t, hw); z = f * (h - 10); c = np.array((0.24, 0.22, 0.17)) * rng.uniform(0.6, 1.5)
        s.poly([(x - 0.5, z), (x + 0.5, z), (x + rng.normal(0, 0.6), z + rng.uniform(4, 11))], c)
    _I['t', seed] = s.done(); return _I['t', seed]


# ---------------------------------------------------------------- cards
def _d(a): return np.array([np.cos(a), np.sin(a), 0.0])


def _bush(rng, img, c, w, h, face, lean=0.25, kind='bush'):
    u = _d(face + np.pi / 2) * w * rng.choice([-1, 1]); o = _d(face)
    return dict(kind=kind, img=img, p=np.asarray(c, float), u=u, v=np.array([0, 0, h]) + o * h * lean, bend=o * h * 0.12, nv=2, up=0.45)


def _hang(rng, img, c, w, h, face, off=10.0):
    """a creeper card: its strip's top edge at c, running h down the rock"""
    o = _d(face); u = _d(face + np.pi / 2) * w * rng.choice([-1, 1]); top = np.asarray(c, float)
    return dict(kind='hang', img=img, p=top + o * off * 0.4 + np.array([0, 0, -h]), u=u, v=np.array([0, 0, h]) + o * off * 0.6, bend=o * 0.0, nv=2, up=0.15)


def shrub_a():
    rng = np.random.RandomState(301); out = []
    for k, y in enumerate((-82, -44, -6, 34, 78)):
        out.append(_bush(rng, k % 2, (rng.uniform(-2, 14), y, -8), rng.uniform(96, 128), rng.uniform(72, 100), rng.normal(0, 0.45)))
    for k, y in enumerate((-60, -14, 52)): out.append(_bush(rng, (k + 1) % 2, (rng.uniform(18, 34), y, -26), rng.uniform(84, 108), rng.uniform(58, 76), rng.normal(0, 0.8), 0.55))
    for k, y in enumerate((-70, 4, 66)): out.append(_bush(rng, k % 2, (4, y, -12), 88, 80, np.pi / 2 + rng.normal(0, 0.35), 0.0, 'cross'))
    out.append(_branch((-6, 20, -14), (34, 52, 40)))
    for y in (-96, 18, 96): out.append(_bush(rng, 3, (16, y, -8), rng.uniform(86, 112), rng.uniform(62, 80), rng.normal(0, 0.5), 0.5, 'blade'))
    for k, y in enumerate((-72, -22, 30, 80)): out.append(_hang(rng, 2, (24, y, 6), rng.uniform(78, 104), rng.uniform(105, 178), rng.normal(0, 0.22), 16))
    return out


def shrub_b():
    rng = np.random.RandomState(302); out = []
    for k, y in enumerate((-46, 0, 48)): out.append(_bush(rng, k % 2, (rng.uniform(0, 12), y, -10), rng.uniform(80, 100), rng.uniform(52, 68), rng.normal(0, 0.45), 0.35))
    for k, y in enumerate((-30, 28)): out.append(_bush(rng, (k + 1) % 2, (20, y, -24), 82, 54, rng.normal(0, 0.8), 0.6))
    for k, (y, z, h) in enumerate(((-58, 4, 180), (-26, 8, 250), (8, 6, 215), (40, 8, 262), (66, 2, 150), (-8, -60, 165))):
        out.append(_hang(rng, 2, (20 + 3 * (k % 3), y, z), rng.uniform(74, 98), h, rng.normal(0, 0.25), 12))
    out.append(_branch((-6, -14, -12), (30, -44, 32)))
    out.append(_bush(rng, 3, (14, 58, -6), 84, 60, 0.3, 0.5, 'blade')); out.append(_bush(rng, 3, (14, -62, -6), 80, 56, -0.4, 0.5, 'blade'))
    return out


def tree():
    rng = np.random.RandomState(303); out = []; lean = np.array([46.0, 10.0, 0.0])
    for a in (0.3, 0.3 + np.pi / 2): out.append(dict(kind='trunk', img=4, p=np.array([0, 0, -14.0]), u=_d(a) * 26, v=np.array([0, 0, 140.0]) + lean, bend=lean * 0.25, nv=3, up=0.2))
    for k, (x, y, z, r) in enumerate(((50, 6, 150, 62), (92, 40, 128, 46), (30, -52, 122, 48), (76, -34, 104, 40), (20, 46, 100, 40), (56, 4, 100, 42))):         # crown lobes, uneven
        for j, a in enumerate(np.linspace(0, np.pi, 3, endpoint=False) + rng.uniform(0, 1)):
            w = r * 2 * rng.uniform(0.92, 1.12); h = r * rng.uniform(1.25, 1.5); f = a; o = _d(f)
            out.append(dict(kind='bush' if j < 2 else 'cross', img=(k + j) % 2, p=np.array([x, y, z - h * 0.42]) + o * rng.uniform(-6, 6), u=_d(f + np.pi / 2) * w, v=np.array([0, 0, h]) + o * h * rng.uniform(-0.25, 0.25), bend=o * 4, nv=2, up=0.5, core=(x * 0.8, y * 0.8, z - r * 0.5)))
        out.append(dict(kind='cap', img=(k + 1) % 2, p=np.array([x - r * 0.95, y, z + r * 0.02]), u=np.array([0, r * 1.8, 0]), v=np.array([r * 1.9, 0, r * 0.30]), bend=np.array([0, 0, -r * 0.45]), nv=2, up=0.9, core=(x, y, z - r)))
    out += [_branch((30, 6, 72), (88, 38, 122)), _branch((26, 4, 64), (28, -46, 112)), _branch((36, 6, 88), (74, -30, 104)), _branch((20, 4, 52), (20, 42, 94))]
    for k, (y, f) in enumerate(((-34, -0.5), (4, 0.1), (36, 0.6))): out.append(_bush(rng, k % 2, (8, y, -14), 92, 62, f, 0.45))
    out.append(_bush(rng, 3, (14, -14, -8), 90, 64, 0.2, 0.5, 'blade'))
    for y, h in ((-26, 130), (24, 100)): out.append(_hang(rng, 2, (20, y, 0), 76, h, rng.normal(0, 0.2), 14))
    return out


def _branch(a, b, w=17.0):
    a, b = np.asarray(a, float), np.asarray(b, float); d = b - a; u = np.cross(d, (0.3, 0.2, 1.0)); u /= np.linalg.norm(u) + 1e-9
    return dict(kind='trunk', img=4, p=a, u=u * w, v=d, bend=np.array([0, 0, -8.0]), nv=2, up=0.3)


def cards_mesh(cards, strips, core):
    """p_grass.cards_mesh with soft normals: every vertex looks away from the plant's core (the tree: from its lobe), so a thicket shades as
    one mass and no card goes black for facing away from the sun"""
    m = G.cards_mesh(cards, strips); i = 0
    for c in cards:
        n = 2 * (c['nv'] + 1); v = m.V[i:i + n]; q = v - np.asarray(c.get('core', core), float); q /= np.linalg.norm(q, axis=1, keepdims=True) + 1e-9
        k = q * 0.75 + np.array([0.18, 0, 0.42]); m.N[i:i + n] = k / (np.linalg.norm(k, axis=1, keepdims=True) + 1e-9); i += n
    assert i == len(m.V)
    return m


def lods(cards):
    l1 = [dict(c, nv=1) for c in cards if c['kind'] != 'cross']
    big = {'trunk'}; l2 = []; n = 0
    for c in l1:
        if c['kind'] == 'blade': continue
        if c['kind'] in big:
            if not any(q['kind'] == 'trunk' for q in l2) and np.linalg.norm(c['v']) > 90: l2.append(c)
            continue
        n += 1
        if n % 2: l2.append(dict(c, u=np.asarray(c['u']) * 1.35, p=np.asarray(c['p'], float)))
    return [cards, l1, l2]


LOD_T = (150.0, 320.0)      # 2,160 u and 4,600 u at 1080p, scale 1 (p_grass: 120 = 1,728 u); LOD0 is only 56-148 triangles


def _spec(fn, core=(-45.0, 0.0, -40.0)):
    """the same five strips in every model, so their atlases are the same picture and share() can leave one material"""
    st = [(bush(311), 0.30), (bush(312), 0.30), (creeper(313), 0.0), (blades(314), 0.40), (trunk(315), 0.2)]; L = lods(fn())
    sp = G.spec(L, st, LOD_T, cut=1024); sp['lods'] = [cards_mesh(c, st, core) for c in L]
    return sp


def specs():
    return {'karst_shrub_a': lambda: _spec(shrub_a), 'karst_shrub_b': lambda: _spec(shrub_b), 'karst_tree': lambda: _spec(tree)}


NAMES = ('karst_shrub_a', 'karst_shrub_b', 'karst_tree')


def share(out):
    """karst_shrub_b and karst_tree use karst_shrub_a's material (p_rice.share's way), so every plant on the towers merges into one batch.
    Only when the pictures really are the same; run after build_all_props (python p_karst.py [out/addon])"""
    import os, shutil
    from PIL import Image
    base = 'materials/models/mv/%s/%s_cut'; a = NAMES[0]; rd = lambda n, k: np.asarray(Image.open(os.path.join(out, (base % (n, n)) + k)), np.int32)
    for n in NAMES[1:]:
        p = os.path.join(out, 'models', 'mv', n, n + '.vmdl'); t = open(p).read(); to = (base % (n, n)) + '.vmat'
        if to not in t: print(n, 'shares already'); continue
        df = {k: float(np.abs(rd(n, k) - rd(a, k)).mean()) for k in ('_color.png', '_trans.png', '_ao.png')}
        if max(df.values()) > 0.5: print(n, 'has another atlas: left alone', df); continue
        open(p, 'w', newline='\n').write(t.replace(to, (base % (a, a)) + '.vmat')); shutil.rmtree(os.path.join(out, 'materials', 'models', 'mv', n))
        print(n, 'uses the material of', a)


if __name__ == '__main__':
    import os, sys
    share(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.environ.get('MV_OUT', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out', 'addon'))))
