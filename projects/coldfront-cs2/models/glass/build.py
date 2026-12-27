"""build.py: breakable frosted panes, window frames, boards and ice rims of mg_coldfront, as a content addon.

  python models/glass/build.py [--out F:/CS2Offload/coldfront_partb_20261228/glass/addon] [--pics DIR]     pictures of frost.py must be in <pics>; writes the models, the compile list, prints numbers

A pane = the text of Valve's own example (content/csgo/workshop/content_examples/breakable_glass/breakable_glass_01.vmdl, installed with the tools and also in the game's pak): prop_data
Glass.Window + allowstatic, a "piece" made by the compiler (Voronoi plane, inflated, each shard's pivot in texcoord$4) that csgo_glass throws about with F_VERTEX_BREAK_ANIMATION.
Changed: size, thickness, materials, uv 0..1 over the pane (measured on the compiled example: u = .5 + y / box.y, v = .5 - z / box.z), the floor the shards fall to.
Way two, only for the lab: cf_pane_44x44_gib breaks into six small loose shards (BreakPieceExternal, tools/gibfix.py), no shader trick at all.
Model axes: +x out of the house, y along the wall, z up, origin in the middle of the hole on the pane's plane. AI-generated (Claude) for skink52. Not compiled when written."""
import argparse, math, os, shutil, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/'); ROOT = os.path.dirname(os.path.dirname(HERE)); REPO = os.path.dirname(os.path.dirname(ROOT))
sys.dont_write_bytecode = True; sys.path[:0] = [HERE, ROOT + '/models/houses', REPO + '/create']
import atlas, modelio
import frost

M, T = 'models/cf/glass', 'materials/cf/glass'; TRIM = 'materials/coldfront/houses/cf_house_trim.vmat'; THICK = .3
SILL = {'44x44': 45.7, '44x56': 37.7}                    # the hole's foot over the room's floor: the shards fall that far below the pane
FRAME = 3.0; HOLES = {'48x48': (48, 48), '48x60': (48, 60)}; BAR = (0.0, 22.0 - frost.SASH['z'])      # y of the upright bar, z of the cross bar over the middle
DEP = {'m': 5.0, 't': 3.6}; WALL = 12.0                  # how deep the pane stands behind the outer face: stone and timber houses (models/houses/house.py)


# ------------------------------------------------------------ panes
def example():
    p = os.environ.get('CS2_ROOT', 'C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive') + '/content/csgo/workshop/content_examples/breakable_glass/breakable_glass_01.vmdl'
    return open(p, encoding='utf8').read().replace('\r\n', '\n')


def one(t, a, b, n=1):
    assert t.count(a) == n, (t.count(a), a); return t.replace(a, b)


def pane_vmdl(name, w, h, seed, points):
    t = example(); S = 'workshop/content_examples/breakable_glass/breakable_glass_01'
    t = one(t, S + '_broken.vmat', '%s/%s_broken.vmat' % (T, name)); t = one(t, S + '.vmat', '%s/%s.vmat' % (T, name))
    t = one(t, 'box_dimensions = [ 0.0, 40.0, 76.0 ]', 'box_dimensions = [ 0.0, %.1f, %.1f ]' % (w, h)); t = one(t, 'box_dimensions = [ 0.75, 40.0, 76.0 ]', 'box_dimensions = [ %.2f, %.1f, %.1f ]' % (THICK, w, h))
    t = one(t, 'position = [ 0.0, -0.047012, -0.215666 ]', 'position = [ 0.0, 0.0, 0.0 ]'); t = one(t, 'box_dimensions = [ 10.0, 39.094025, 74.56868 ]', 'box_dimensions = [ 10.0, %.2f, %.2f ]' % (w - .9, h - 1.4))
    t = one(t, 'amount = 0.75', 'amount = %.2f' % THICK); t = one(t, 'num_points = 64', 'num_points = %d' % points); t = one(t, 'rnd_seed = 2', 'rnd_seed = %d' % seed)
    for a, b in (('position = [ -8.719345, 19.880798, -12.568283 ]', 'box_dimensions = [ 0.0, 79.223099, 101.19754 ]'), ('position = [ -14.123287, 18.838581, -12.568283 ]', 'box_dimensions = [ 0.0, 77.138657, 101.19754 ]')):
        t = one(t, a, 'position = [ 0.0, 0.0, 0.0 ]'); t = one(t, b, 'box_dimensions = [ 0.0, %.1f, %.1f ]' % (w, h))
    return one(t, 'position = [ 0.0, -20.293474, -38.544853 ]', 'position = [ 0.0, 0.0, %.2f ]' % (-h / 2 - .5))


def vmat(name, broken=None, floor=0.0, rim=False):
    """a pane, or (broken = the piece's model) its shards. The keys are those of the example's two .vmat files"""
    q = lambda k: '%s/%s_%s.png' % (T, name, k)
    t = '// AI-generated (Claude) for skink52\nLayer0\n{\n\tshader "csgo_glass.vfx"\n\n\tF_DO_NOT_CAST_SHADOWS 1\n' + ('\tF_VERTEX_BREAK_ANIMATION 1\n' if broken else '') + ('\tF_RENDER_BACKFACES 1\n' if rim else '')
    t += '\n\tg_bFogEnabled "1"\n\n\tg_flTranslucencyRemap "[0.000 1.000]"\n\tGlassMaskColor "%s"\n\tGlassMaskTranslucency "%s"\n' % (q('color'), q('trans'))
    t += '\tGlassMaskTransmission "[0.550000 0.550000 0.550000 0.000000]"\n\tGlassTintColor "[1.000000 1.000000 1.000000 0.000000]"\n\n\tTextureNormal "%s"\n\tTextureRoughness "%s"\n' % (q('normal'), q('rough'))
    t += '\n\tg_nTextureAddressModeU "0"\n\tg_nTextureAddressModeV "0"\n\n\tg_flModelTintAmount "1.000"\n'
    if broken: t += '\n\tg_flBreakBounceFloor "%.3f"\n\tg_flBreakShotSize "100.000"\n\tg_flBreakTime "0.000"\n\tg_vBreakShotPosition "[0.000 0.000 0.000]"\n\n\tAttributes\n\t{\n\t\tPreviewModel "%s"\n\t}\n' % (floor + 22, broken)
    t += '\n\tSystemAttributes\n\t{\n\t\tPhysicsSurfaceProperties "glass"\n\t}\n'
    if broken: t += '\n\tDynamicParams\n\t{\n\t\tg_flBreakBounceFloor "($ent_renderbounds.z / 2.0) + %.2f"\n\t\tg_flBreakShotSize "DamageSize"\n\t\tg_flBreakTime "$ent_age"\n\t\tg_vBreakShotPosition "DamagePositionObjectSpace"\n\t}\n' % floor
    return t + '}\n'


def gib_vmdl(name):
    """way two: the same pane, broken into loose little models"""
    a, b = name.split('_broken')[0], ''; t = pane_vmdl('cf_pane_44x44_a', 44, 44, 3, 60); i = t.index('\t\t\t{\n\t\t\t\t_class = "BreakPieceList"'); j = t.index('\t\t\t{\n\t\t\t\t_class = "GameDataList"')
    piece = open(REPO + '/tools/gibfix.py', encoding='utf8').read().split("PIECE = '''")[1].split("'''")[0]; r = np.random.default_rng(4); out = ''
    for k in range(12):
        y, z = (k % 4 - 1.5) * 10.5 + r.uniform(-2, 2), (k // 4 - 1) * 13.5 + r.uniform(-2, 2); p = piece % ('%s/cf_shard_%d' % (M, k % 6 + 1)); p = one(p, 'offset = [ 0.0, 0.0, 0.0 ]', 'offset = [ 0.0, %.1f, %.1f ]' % (y, z))
        out += one(p, 'offset_rotation = [ 0.0, 0.0, 0.0 ]', 'offset_rotation = [ 0.0, 0.0, %d.0 ]' % r.integers(0, 360))
    return t[:i] + '\t\t\t{\n\t\t\t\t_class = "BreakPieceList"\n\t\t\t\tchildren =\n\t\t\t\t[\n' + out + '\t\t\t\t]\n\t\t\t},\n' + t[j:]


# ------------------------------------------------------------ meshes
class Mesh:
    """polygons with their own corners; mat = one of trim, rime, or a pane's name"""
    def __init__(self): self.P = []
    def face(self, pts, uv, mat, smooth=None): self.P.append((np.asarray(pts, float), np.asarray(uv, float), mat, smooth))
    def tris(self): return sum(len(p[0]) - 2 for p in self.P)

    def quadstrip(self, a, b, strip, v0, v1, u0=0.0, uax=None):
        """the band between two edges a[2], b[2]; u along the strip by length"""
        a, b = np.asarray(a, float), np.asarray(b, float); d = a[1] - a[0]; L = np.linalg.norm(d) or 1; d = d / L; o = a[0]; U = lambda q: float((q - o) @ d) + u0
        self.face([a[0], a[1], b[1], b[0]], [atlas.suv(strip, U(a[0]), v0), atlas.suv(strip, U(a[1]), v0), atlas.suv(strip, U(b[1]), v1), atlas.suv(strip, U(b[0]), v1)], 'trim')

    def ring(self, prof, w, h, strip='white', sides=(0, 1, 2, 3), foot=None):
        """a mitred frame: prof = [(in from the hole's edge, x)] from the outside round to the inside of the house. sides: 0 foot, 1 right (+y), 2 head, 3 left. foot = z where the uprights end when there is no foot"""
        run = np.concatenate([[0], np.cumsum([math.dist(p, q) for p, q in zip(prof, prof[1:])])])
        def corner(k, d, x):
            y, z = w / 2 - d, h / 2 - d; q = [(x, -y, -z), (x, y, -z), (x, y, z), (x, -y, z)][k % 4]
            if foot is not None and k % 4 in (0, 1): q = (x, q[1], foot)
            return q
        for s in sides:
            for i in range(len(prof) - 1):
                (d0, x0), (d1, x1) = prof[i], prof[i + 1]; a = (corner(s, d0, x0), corner(s + 1, d0, x0)); b = (corner(s, d1, x1), corner(s + 1, d1, x1)); v = run[i] % 3.0; self.quadstrip(a, b, strip, .3 + v, .3 + v + run[i + 1] - run[i], u0=31.0 * s)

    def bar(self, prof, a, b, up, strip='white', caps=False, u0=0.0, vs=1.0):
        """a straight stick from a to b; prof = closed cross section [(side, x)], side runs along `up` (unit vector in the wall's plane)"""
        a, b, up = np.asarray(a, float), np.asarray(b, float), np.asarray(up, float); X = np.array((1., 0, 0)); P = [q[0] * up + q[1] * X for q in prof]; mid = (a + b) / 2; v = .2
        for i in range(len(P)):
            p, q = P[i], P[(i + 1) % len(P)]; L = float(np.linalg.norm(q - p)); F = np.array([a + p, b + p, b + q, a + q]); n = np.cross(F[1] - F[0], F[2] - F[0]); out = (p + q) / 2
            uv = [atlas.suv(strip, 0, v, u0), atlas.suv(strip, np.linalg.norm(b - a), v, u0), atlas.suv(strip, np.linalg.norm(b - a), v + L * vs, u0), atlas.suv(strip, 0, v + L * vs, u0)]
            if n @ out < 0: F, uv = F[::-1], uv[::-1]
            self.face(F, uv, 'trim'); v = (v + L) % 2.0 + .2
        if caps:
            for e, s in ((a, -1), (b, 1)):
                F = [e + p for p in P]; d = b - a; n = np.cross(F[1] - F[0], F[2] - F[0]); F = F if n @ d * s > 0 else F[::-1]; self.face(F, [atlas.suv(strip, float((q - e) @ up) + 7, 1.5 + float(q[0] - e[0]), u0) for q in F], 'trim')

    def smd(self, path):
        """x, y, z -> y, -x, z: ModelDoc turns an SMD by 90 degrees (create/modelio.py write_smd). Corners of one smooth group share their normal"""
        N = []; acc = {}
        for P, _, _, s in self.P:
            n = np.cross(P[1] - P[0], P[2] - P[0])
            if len(P) > 3: n = n + np.cross(P[2] - P[0], P[3] - P[0])
            N.append(n)
            if s is not None:
                for q in P: k = (s, *np.round(q, 2)); acc[k] = acc.get(k, 0) + n
        L = ['version 1', 'nodes', '0 "root" -1', 'end', 'skeleton', 'time 0', '0 0 0 0 0 0 0', 'end', 'triangles']; bad = 0
        for (P, uv, mat, s), n in zip(self.P, N):
            for j in range(1, len(P) - 1):
                if np.linalg.norm(np.cross(P[j] - P[0], P[j + 1] - P[0])) < 1e-5: bad += 1; continue
                L.append('cf_' + mat)
                for i in (0, j, j + 1):
                    m = acc[(s, *np.round(P[i], 2))] if s is not None else n; m = m / (np.linalg.norm(m) or 1); x, y, z = P[i]; L.append('0 %.3f %.3f %.3f %.4f %.4f %.4f %.5f %.5f' % (y, -x, z, m[1], -m[0], m[2], uv[i][0], 1 - uv[i][1]))
        open(path, 'w', newline='\n').write('\n'.join(L + ['end']) + '\n'); return self.tris()


def chamfer(w, x0, x1, c): return [(-w, x0 + c), (-w, x1 - c), (-w + c, x1), (w - c, x1), (w, x1 - c), (w, x0 + c), (w - c, x0), (-w + c, x0)]


def frame(hole, dep, low=False):
    """casement, bars, and on the inside of the wall casing, window board with a nosing and apron. dep = how deep behind the outer face"""
    w, h = HOLES[hole]; m = Mesh(); xi = dep - WALL; n = HOLES[hole][1] < 50
    m.ring([(0, 2.6), (3, 2.6), (3, -2.6), (0, -2.6)] if low else [(0, 2.6), (1.35, 2.6), (1.6, 2.35), (1.6, 1.95), (2.75, 1.95), (3, 1.7), (3, -1.7), (2.75, -1.95), (1.6, -1.95), (1.6, -2.35), (1.35, -2.6), (0, -2.6)], w, h)
    if n:
        s = frost.SASH; y, z = BAR; c = .05 if low else .35; m.bar(chamfer(s['xw'], -1.35, 1.35, c), (0, y, -h / 2 + 2.6), (0, y, h / 2 - 2.6), (0, 1, 0))
        for a, b in ((-w / 2 + 2.6, y - s['xw'] + .1), (y + s['xw'] - .1, w / 2 - 2.6)): m.bar(chamfer(s['zw'], -1.2, 1.2, c), (0, a, z), (0, b, z), (0, 0, 1), u0=40 if a < 0 else 90)
    m.ring([(.0, xi), (.0, xi - 1), (-4.2, xi - 1), (-4.2, xi)] if low else [(.35, xi + .3), (.35, xi - .75), (.1, xi - 1), (-2.9, xi - 1), (-3.1, xi - 1.35), (-4.1, xi - 1.35), (-4.4, xi - 1.05), (-4.4, xi)], w, h, sides=(1, 2, 3), foot=-h / 2 + .2)
    b = -h / 2; m.bar([(b - .5, -2.4), (b + .8, -2.4), (b + .8, xi), (b - .5, xi)], (0, -w / 2, 0), (0, w / 2, 0), (0, 0, 1), 'white2' if 'white2' in atlas.STRIPS else 'white', u0=13)      # the board in the hole
    nose = [(b - .6, xi + .1), (b + .8, xi + .1), (b + .8, xi - 2.6), (b - .6, xi - 2.6)] if low else [(b - .6, xi + .1), (b + .8, xi + .1), (b + .8, xi - 2.5), (b + .55, xi - 2.85), (b + .1, xi - 3), (b - .35, xi - 2.85), (b - .6, xi - 2.5)]
    m.bar(nose, (0, -w / 2 - 5.6, 0), (0, w / 2 + 5.6, 0), (0, 0, 1), 'white2' if 'white2' in atlas.STRIPS else 'white', caps=True, u0=13)
    m.bar([(b - 3.7, xi), (b - .5, xi), (b - .5, xi - .8), (b - 3.4, xi - .8), (b - 3.7, xi - .5)], (0, -w / 2 - 4.2, 0), (0, w / 2 + 4.2, 0), (0, 0, 1), caps=True, u0=5); return m


def boards(hole, seed):
    """two or three planks nailed across from outside; the middle stays open to look and shoot through"""
    w, h = HOLES[hole]; m = Mesh(); r = np.random.default_rng(seed); at = [-h * .36, h * .33] + ([-h * .15] if h > 50 else [])
    for k, z in enumerate(at):
        t = math.tan(math.radians(r.uniform(3, 7) * (1 if (k + seed) % 2 else -1))); hw = r.uniform(3.3, 4.1); y0, y1 = -w / 2 + .3 + r.uniform(0, 1), w / 2 - .3 - r.uniform(0, 1); x = 2.65 + .02 * k
        dz = abs(t) * w / 2; z = min(max(z, -h / 2 + hw + dz + .3), h / 2 - hw - dz - .3); m.bar(chamfer(hw, x, x + .85, .12), (0, y0, z + t * y0), (0, y1, z + t * y1), (0, -t, 1), 'boards', caps=True, u0=60 * k + 17 * seed, vs=1.0)
        for y in (y0 + 1.6, y1 - 1.6):
            for s in (-hw * .5, hw * .5): q = np.array((x + .85, y, z + t * y + s)); m.bar([(-.22, 0), (-.22, .1), (.22, .1), (.22, 0)], q - (0, .22, 0), q + (0, .22, 0), (0, 0, 1), 'white2' if 'white2' in atlas.STRIPS else 'white', caps=True)
    return m


def rim(hole, seed, pane, low=False):
    """what stays when the pane is gone, and dresses it before: ice on the ledge outside, icicles, rime along the frame, glass teeth in the putty"""
    w, h = HOLES[hole]; m = Mesh(); r = np.random.default_rng(seed); W, H = w - 4, h - 4; rk = np.random.default_rng(seed + 50)
    def uvr(p): return (p[1] / 24 + .5, (p[2] + p[0]) / 24 + .5)
    def lump(x0, x1, z, y0, y1, top, n, gid, side=0):
        """a low ragged ridge of ice between x0 and x1 on a ledge at z (side: up a post instead)"""
        k = 3 if low else 5; n = max(4, n // 3) if low else n; Y = np.linspace(y0, y1, n + 1); hh = np.interp(Y, np.linspace(y0, y1, 9), r.uniform(.35, 1, 9)) * r.uniform(.8, 1.2, n + 1); hh[0] = hh[-1] = .15; G = []
        for i, y in enumerate(Y):
            row = []
            for j in range(k + 1): u = j / k; x = x0 + (x1 - x0) * u; e = top * hh[i] * math.sin(math.pi * (.10 + .80 * u)) ** .8 * (1 if 0 < j < k else 0); row.append((x, y, z + e - (.05 if e == 0 else 0)) if not side else (x, side * (w / 2 - 3 - e + (.05 if e == 0 else 0)), y))
            G.append(row)
        for i in range(n):
            for j in range(k):
                F = [G[i][j], G[i][j + 1], G[i + 1][j + 1], G[i + 1][j]]; nn = np.cross(np.subtract(F[1], F[0]), np.subtract(F[2], F[0])); want = np.array((0, -side, 0) if side else (0, 0, 1)); F = F if nn @ want > 0 else F[::-1]; m.face(F, [uvr(q) for q in F], 'rime', gid)
    lump(1.7, 3.55, -h / 2, -w / 2 + .2, w / 2 - .2, 2.2, 22, 1); lump(-1.6, 1.65, -h / 2 + 3, -w / 2 + 3, w / 2 - 3, 1.5, 22, 2)
    for s, k in ((-1, 3), (1, 4)): lump(-1.3, 1.3, 0, -h / 2 + 3, -h / 2 + 3 + h * r.uniform(.32, .6), .75, 14, k, side=s)
    if not low:
        for k in range(int(rk.integers(6, 11))):               # icicles under the head
            y = rk.uniform(-w / 2 + 2, w / 2 - 2); L = rk.uniform(1.2, 6.5) * (.5 + abs(y) / w); a = .16 + .05 * L; x = 2.9; n = 5; ring = lambda f, z: [(x + math.cos(2 * math.pi * i / n) * a * f, y + math.sin(2 * math.pi * i / n) * a * f, h / 2 - z) for i in range(n)]
            R = [ring(1.25, -.05), ring(.8, L * .35), ring(.42, L * .72)]; tip = (x + .05, y, h / 2 - L)
            for i in range(n):
                j = (i + 1) % n
                for A, B in zip(R, R[1:]): m.face([A[i], B[i], B[j], A[j]], [uvr(q) for q in (A[i], B[i], B[j], A[j])], 'rime', 100 + k)
                m.face([R[2][i], tip, R[2][j]], [uvr(q) for q in (R[2][i], tip, R[2][j])], 'rime', 100 + k)
    P = pane; uvp = lambda y, z: (.5 + y / W, .5 - z / H); x = -.24          # glass teeth just behind the pane's plane, with the pane's own frost on them
    def teeth(p0, p1, inw, deep, keep=.8):
        p0, p1, inw = np.array(p0, float), np.array(p1, float), np.array(inw, float); L = np.linalg.norm(p1 - p0); s = 0.0
        while s < L - .5:
            b = min(rk.choice((2.2, 4, 7, 12), p=(.2, .35, .3, .15)) * rk.uniform(.7, 1.3), L - s); near = abs(s + b / 2 - L / 2) / (L / 2); f = deep * (.12 + rk.random() ** 1.8 * (.5 + .75 * near)) * (1 if rk.random() < keep else 0)
            if f == 0: s += b; continue
            a = s + b * rk.uniform(.15, .85); q = [p0 + (p1 - p0) * (s / L), p0 + (p1 - p0) * ((s + b) / L), p0 + (p1 - p0) * (a / L) + inw * f]
            if rk.random() < .4: q.insert(2, p0 + (p1 - p0) * ((s + b * .97) / L) + inw * f * .45)
            q = [np.clip(v, (-W / 2, -H / 2), (W / 2, H / 2)) for v in q]; F = [(x, *v) for v in q]; n = np.cross(np.subtract(F[1], F[0]), np.subtract(F[2], F[0])); F = F if n[0] > 0 else F[::-1]; m.face(F, [uvp(v[1], v[2]) for v in F], P); s += b
    e = W / 2 - .9; g = H / 2 - .9
    if not low: teeth((-e, -g), (e, -g), (0, 1), 9 if h > 50 else 7); teeth((-e, -g), (-e, g), (1, 0), 6); teeth((e, -g), (e, g), (-1, 0), 6); teeth((-e, g), (e, g), (0, -1), 5, .45)
    return m


def shard(k):
    """one loose splinter for way two: a flat prism, its points give the hull"""
    r = np.random.default_rng(80 + k); n = int(r.integers(3, 6)); a = np.sort(r.uniform(0, 2 * math.pi, n)); a = a if min(np.diff(np.append(a, a[0] + 2 * math.pi))) > .5 else np.arange(n) * 2 * math.pi / n + r.uniform(0, .4, n)
    d = r.uniform(3.0, 6.5, n); q = [(math.cos(v) * e, math.sin(v) * e) for v, e in zip(a, d)]; m = Mesh(); t = THICK / 2; uv = lambda v: (.5 + v[0] / 44 + .27 * (k % 2), .82 - v[1] / 44); m.face([(t, *v) for v in q], [uv(v) for v in q], 'cf_pane_44x44_a'); m.face([(-t, *v) for v in q[::-1]], [uv(v) for v in q[::-1]], 'cf_pane_44x44_a')
    for v, e in zip(q, q[1:] + q[:1]): m.face([(-t, *v), (-t, *e), (t, *e), (t, *v)], [uv(v), uv(e), uv(e), uv(v)], 'cf_pane_44x44_a')
    return m, [(x, *v) for x in (-t, t) for v in q]


GIBDATA = '''			{
				_class = "GameDataList"
				children =
				[
					{
						_class = "GenericGameData"
						game_class = "prop_data"
						game_keys =
						{
							base = "Glass.Small"
						}
					},
				]
			},
'''


def rime_pictures(out):
    """256: grainy, slightly blue ice with a little depth"""
    from PIL import Image
    import cv2
    r = np.random.default_rng(9); a = r.random((256, 256)).astype('float32'); wrap = lambda s: cv2.GaussianBlur(np.tile(a, (3, 3)), (0, 0), s)[256:512, 256:512]; q = lambda v: (v - v.mean()) / v.std(); g = .5 * q(wrap(1.0)) + .8 * q(wrap(4)) + .9 * q(wrap(14)); g = g / g.std()
    t = np.clip(.80 + .055 * g, .5, .97); col = np.stack([t * .90, t * .955, t], -1); gx, gy = [np.gradient(np.tile(g, (3, 3)), axis=k)[256:512, 256:512] for k in (1, 0)]; n = np.stack([-gx * 1.1, gy * 1.1, np.ones_like(gx)], -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
    for k, v in (('color', col), ('normal', n * .5 + .5), ('rough', np.clip(.52 - .09 * g, .2, .9))): Image.fromarray((np.clip(v, 0, 1) * 255 + .5).astype('uint8')).save('%s/%s/cf_rime_%s.png' % (out, T, k))
    open('%s/%s/cf_rime.vmat' % (out, T), 'w', newline='\n').write('// AI-generated (Claude) for skink52\nLayer0\n{\n\tshader "csgo_complex.vfx"\n\n\tF_SPECULAR 1\n\tF_RENDER_BACKFACES 1\n\tTextureColor "%s/cf_rime_color.png"\n\tTextureNormal "%s/cf_rime_normal.png"\n\tTextureRoughness "%s/cf_rime_rough.png"\n'
        '\tg_vColorTint "[1.0000 1.0000 1.0000 0.000000]"\n\tg_flMetalness "0.000"\n\tg_bFogEnabled "1"\n\tSystemAttributes\n\t{\n\t\tPhysicsSurfaceProperties "ice"\n\t}\n}\n' % (T, T, T))


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--out', default='F:/CS2Offload/coldfront_partb_20261228/glass/addon'); ap.add_argument('--pics', default='F:/CS2Offload/coldfront_partb_20261228/glass/pics'); a = ap.parse_args(); O = a.out
    for d in (M, T): shutil.rmtree('%s/%s' % (O, d), ignore_errors=True); os.makedirs('%s/%s' % (O, d))
    rows = []; vm = lambda n, t: open('%s/%s/%s.vmdl' % (O, M, n), 'w', encoding='utf8', newline='\n').write(t); remap = lambda mats: [('cf_' + q, TRIM if q == 'trim' else '%s/%s.vmat' % (T, 'cf_rime' if q == 'rime' else q)) for q in mats]
    for i, n in enumerate(frost.NAMES):
        size, v = n.split('_'); w, h = [int(q) for q in size.split('x')]; p = 'cf_pane_' + n
        for k in frost.SIZES: shutil.copyfile('%s/%s_%s.png' % (a.pics, p, k), '%s/%s/%s_%s.png' % (O, T, p, k))
        vm(p, pane_vmdl(p, w, h, 3 + i, 60 if h < 50 else 72)); f = '%s/%s/%s' % (O, T, p); open(f + '.vmat', 'w', newline='\n').write(vmat(p)); open(f + '_broken.vmat', 'w', newline='\n').write(vmat(p, '%s/%s/piece.vmdl' % (M, p), SILL[size])); rows.append((p, 12, 'pane; its piece about 2,500 triangles (64 shards of the example: 2,592)'))
    vm('cf_pane_44x44_gib', gib_vmdl('cf_pane_44x44_gib')); rows.append(('cf_pane_44x44_gib', 12, 'way two, lab only'))
    for k in range(6):
        n = 'cf_shard_%d' % (k + 1); m, pts = shard(k); t = m.smd('%s/%s/%s.smd' % (O, M, n)); modelio.write_hull_smd('%s/%s/%s_hull.smd' % (O, M, n), [np.array(pts)]); x = modelio.vmdl_text(n, M, [n], [('cf_cf_pane_44x44_a', T + '/cf_pane_44x44_a.vmat')], [n + '_hull'], 'glass', archetype='physics_prop_model', entity='prop_physics')
        i = x.index('\t\t]\n\t\tmodel_archetype'); vm(n, x[:i] + GIBDATA + x[i:]); rows.append((n, t, 'loose splinter, lab only'))
    def static(n, hi, lo, at):
        t = [hi.smd('%s/%s/%s.smd' % (O, M, n))]; names = [n]
        if lo: names.append(n + '_lod1'); t.append(lo.smd('%s/%s/%s_lod1.smd' % (O, M, n)))
        mats = sorted({p[2] for q in (hi, lo) if q for p in q.P}); vm(n, modelio.vmdl_text(n, M, names, remap(mats), [], 'wood', [0.0, at] if lo else None)); rows.append((n, t[0], 'frame %s, far %s' % (t[0], t[1] if lo else '-')))
    for hole in HOLES:
        for k, d in DEP.items(): static('cf_wframe_%s_%s' % (hole, k), frame(hole, d), frame(hole, d, True), 1.6)
        for k in (1, 2): static('cf_wboards_%s_%d' % (hole, k), boards(hole, k), None, 0)
        size = '44x%d' % (HOLES[hole][1] - 4)
        for k, v in ((1, 'a'), (2, 'b')): static('cf_wrim_%s_%d' % (hole, k), rim(hole, 20 + k + HOLES[hole][1], 'cf_pane_%s_%s' % (size, v)), rim(hole, 20 + k + HOLES[hole][1], '', True), 1.0)
    rime_pictures(O)
    lst = sorted('%s/%s' % (T, f) for f in os.listdir('%s/%s' % (O, T)) if f.endswith('.vmat')) + sorted('%s/%s' % (M, f) for f in os.listdir('%s/%s' % (O, M)) if f.endswith('.vmdl')); open(os.path.dirname(O) + '/compile_list.txt', 'w', newline='\n').write('\n'.join(lst) + '\n')
    from PIL import Image
    px = 0
    for f in os.listdir('%s/%s' % (O, T)):
        if f.endswith('.png'): s = Image.open('%s/%s/%s' % (O, T, f)).size; assert all(q & (q - 1) == 0 for q in s), f; px += s[0] * s[1]
    for r in rows: print('%-24s %5d  %s' % r)
    print('%d files to compile; textures %.1f MB in the game (1 byte a pixel and mips)' % (len(lst), px * 4 / 3 / 1e6))


if __name__ == '__main__': main()
