"""front_kit.py: the pieces that hang on, lean at and stand before a house front in mg_coldfront. Pure geometry, no map in here.

Frame of every piece: x to the right as seen from the street, y INTO the wall (the street is at negative y), z up; origin where the text of the piece says. Units are inches.
lod 0 = near, 1 = 580 u and more, 2 = 1,600 u and more (outline only). A material is (sheet, strip): 'b' the houses' picture cf_house_b, 'f' our own cf_front (sheet.py).
Every face is drawn once, from outside: nothing here needs a two-sided material. AI-generated (Claude) for skink52."""
import importlib.util, math, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name, path): s = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


HM = _load('cf_house_mesh', HERE + '/../houses/mesh.py'); AT = _load('cf_house_atlas', HERE + '/../houses/atlas.py'); SH = _load('cf_front_sheet', HERE + '/sheet.py'); ST = _load('cf_front_stain', HERE + '/stain.py')      # ST: marks on the wall, see-through, letter 's'
f = lambda n: ('f', n)
b = lambda n: ('b', n)
IRON, RUST, STEEL, ICE, WOOD, STAVE, ZINC, STONE, BASE, PLANK = f('iron'), f('rust'), f('steel'), f('ice'), b('timber2'), f('stave'), b('zinc'), b('stone'), b('base'), b('boards')


def strip_h(m): return SH.strip_h(m[1]) if m[0] == 'f' else AT.STRIPS[m[1]][2] / AT.STRIPS[m[1]][4] - 1.0
def suv(m, u, v): return SH.uv(m[1], u, v) if m[0] == 'f' else AT.suv(m[1], u, v)
def cuv(m, u, v): return ST.uv(m[1], u, v) if m[0] == 's' else SH.cuv(m[1], u, v) if m[0] == 'f' else AT.cuv(m[1], u, v)


class Kit:
    def __init__(self, lod=0, seed=0): self.m = HM.Mesh(); self.lod = lod; self.A = np.eye(3); self.o = np.zeros(3); self.sm = 100; self.g = np.random.default_rng(seed)

    def at(self, x=0, y=0, z=0, yaw=0.0, pitch=0.0, roll=0.0):
        """a kit whose origin sits there; same mesh. yaw about z, pitch about x (positive leans the top into the wall), roll about y"""
        k = object.__new__(Kit); vars(k).update(vars(self)); c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)); R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])
        if pitch: c, s = math.cos(math.radians(pitch)), math.sin(math.radians(pitch)); R = R @ np.array([[1, 0, 0], [0, c, s], [0, -s, c]])
        if roll: c, s = math.cos(math.radians(roll)), math.sin(math.radians(roll)); R = R @ np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
        k.o = self.o + self.A @ np.array([x, y, z], float); k.A = self.A @ R; k.root = getattr(self, 'root', self); return k

    def smooth(self): r = getattr(self, 'root', self); r.sm += 1; return r.sm

    def add(self, p, uv, m, sm=0): self.m.add(np.asarray(p, float) @ self.A.T + self.o, uv, m[0], 'front', (1, 1, 1), sm)

    def face(self, p, m, grain=(1, 0, 0), out=None, sm=0, u0=0.0, v0=0.0, fit=False):
        """flat face with a strip laid along the grain. out: a direction that must be in front of it. fit: the strip's height once over the face"""
        p = np.asarray(p, float); n = np.cross(p - p[0], np.roll(p, -1, 0) - p[0]).sum(0); l = np.linalg.norm(n)
        if l < 1e-6: return
        n /= l
        if out is not None and np.dot(n, out) < 0: p = p[::-1]; n = -n
        u = None
        for g in (np.asarray(grain, float), np.array([0, 0, 1.0]), np.array([1.0, 0, 0]), np.array([0, 1.0, 0])):
            g = g / np.linalg.norm(g); u = g - n * np.dot(g, n)
            if np.linalg.norm(u) > .35: break
        u /= np.linalg.norm(u); w = np.cross(n, u); U, V = p @ u, p @ w; H = strip_h(m); h = V.max() - V.min(); V = V - V.min(); k = 1.0 if h <= H and not fit else H / h; V = V * k + min(v0, max(0.0, H - h * k)); self.add(p, [suv(m, a + u0, c) for a, c in zip(U, V)], m, sm)

    def cell(self, p, m, sm=0):
        """four corners, lower left first, against the clock as seen: a whole cell on it"""
        self.add(p, [cuv(m, *q) for q in ((0, 0), (1, 0), (1, 1), (0, 1))], m, sm)

    def box(self, x0, x1, y0, y1, z0, z1, m, bev=.35, grain='x', skip='', u0=None):
        """box with broken edges. skip: sides nobody sees, of l r f b u d (f = towards the street); no edge is broken there"""
        S = {'l': (0, 0), 'r': (0, 1), 'f': (1, 0), 'b': (1, 1), 'd': (2, 0), 'u': (2, 1)}; off = {S[c] for c in skip}; lo = np.array([min(x0, x1), min(y0, y1), min(z0, z1)], float); hi = np.array([max(x0, x1), max(y0, y1), max(z0, z1)], float)
        bev = 0.0 if self.lod else min(bev, .4 * (hi - lo).min()); gr = {'x': (1, 0, 0), 'y': (0, 1, 0), 'z': (0, 0, 1)}[grain]; u0 = float(self.g.uniform(0, 200)) if u0 is None else u0
        def v(c, a):
            """corner c (three 0/1) as the face across axis a has it"""
            p = np.where(c, hi, lo).astype(float)
            for x in range(3):
                if x != a and (x, c[x]) not in off: p[x] += -bev if c[x] else bev
            return p
        for a in range(3):
            i, j = [x for x in range(3) if x != a]
            for s in (0, 1):
                if (a, s) in off: continue
                c = np.zeros(3, int); c[a] = s; q = []
                for d, e in ((0, 0), (1, 0), (1, 1), (0, 1)): c[i], c[j] = d, e; q.append(v(c, a))
                n = np.zeros(3); n[a] = 1 if s else -1; self.face(q, m, gr, n, u0=u0 + a * 31, v0=float(self.g.uniform(0, 4)))
        if bev <= 0: return
        for a in range(3):                                       # the edges along axis a
            i, j = [x for x in range(3) if x != a]
            for si in (0, 1):
                for sj in (0, 1):
                    if (i, si) in off or (j, sj) in off: continue
                    c0 = np.zeros(3, int); c0[i], c0[j] = si, sj; c1 = c0.copy(); c1[a] = 1; n = np.zeros(3); n[i], n[j] = (1 if si else -1), (1 if sj else -1); self.face([v(c0, i), v(c1, i), v(c1, j), v(c0, j)], m, gr, n, u0=u0)
        for k in range(8):
            c = np.array([k & 1, k >> 1 & 1, k >> 2 & 1])
            if any((x, c[x]) in off for x in range(3)): continue
            self.face([v(c, 0), v(c, 1), v(c, 2)], m, gr, np.where(c, 1, -1), u0=u0)

    def plate(self, poly, y0, y1, m, bev=.3, grain=(1, 0, 0), u0=0.0):
        """a flat piece cut to an outline poly (x, z), its back on y1, its face at y0 (y0 < y1)"""
        q = np.asarray(poly, float)
        if sum(q[i - 1][0] * q[i][1] - q[i][0] * q[i - 1][1] for i in range(len(q))) < 0: q = q[::-1]
        bev = 0.0 if self.lod else bev; i_ = inset(q, bev) if bev else q; n = len(q); self.face([(x, y0, z) for x, z in i_], m, grain, (0, -1, 0), u0=u0)
        for k in range(n):
            a, d = q[k], q[(k + 1) % n]; e = d - a; L = np.hypot(*e); o = (e[1], 0, -e[0]); g = (e[0], 0, e[1])
            if L < 1e-6: continue
            if bev: self.face([(i_[k][0], y0, i_[k][1]), (a[0], y0 + bev, a[1]), (d[0], y0 + bev, d[1]), (i_[(k + 1) % n][0], y0, i_[(k + 1) % n][1])], m, g, (o[0], -L, o[2]), u0=u0)
            self.face([(a[0], y0 + bev, a[1]), (a[0], y1, a[1]), (d[0], y1, d[1]), (d[0], y0 + bev, d[1])], m, g, o, u0=u0)

    def tube(self, path, r, m, n=8, caps=(False, False), sm=True, u0=0.0):
        """round bar or pipe along a path; r a number or one a point"""
        p = np.asarray(path, float); n = max(3, n if self.lod == 0 else n * 5 // 8 if self.lod == 1 else 4); R = np.full(len(p), float(r)) if np.isscalar(r) else np.asarray(r, float); d = np.diff(p, axis=0); L = np.linalg.norm(d, axis=1); d /= np.maximum(L, 1e-9)[:, None]
        T = [d[0]] + [(d[i - 1] + d[i]) / max(1e-6, np.linalg.norm(d[i - 1] + d[i])) for i in range(1, len(d))] + [d[-1]]; x = np.cross(T[0], (0, 0, 1.0) if abs(T[0][2]) < .9 else (0, 1.0, 0)); x /= np.linalg.norm(x); rings = []; g = self.smooth() if sm else 0; s = np.concatenate([[0], np.cumsum(L)]) + u0
        for i in range(len(p)):
            if i and i < len(d): a, c = d[i - 1], d[i]; q = 1 + np.dot(a, c); xn = x - (a + c) * np.dot(x, c) / q if q > .02 else x      # carried round the bend, so that two sharp bends do not turn the skin inside out
            else: xn = x
            x = x - T[i] * np.dot(x, T[i]); x /= np.linalg.norm(x); y = np.cross(T[i], x); k = 1.0; e = np.zeros(3)
            if 0 < i < len(p) - 1:
                k = 1 / float(np.clip(np.dot(d[i - 1], T[i]), .35, 1)); e = d[i] - d[i - 1]; e = e / np.linalg.norm(e) if np.linalg.norm(e) > 1e-6 else np.zeros(3)
            ring = []
            for j in range(n): a = 2 * math.pi * j / n; v = (x * math.cos(a) + y * math.sin(a)) * R[i]; ring.append(p[i] + (v + e * np.dot(v, e) * (k - 1) if k > 1.001 else v))
            rings.append(ring); x = xn
        C = 2 * math.pi * float(R.max()); k = min(1.0, strip_h(m) / C)
        for i in range(len(p) - 1):
            for j in range(n): h = (j + 1) % n; self.add([rings[i][j], rings[i][h], rings[i + 1][h], rings[i + 1][j]], [suv(m, a, v * k * C / n) for a, v in ((s[i], j), (s[i], j + 1), (s[i + 1], j + 1), (s[i + 1], j))], m, g)
        for e, i in ((0, 0), (1, -1)):
            if caps[e]: self.face(rings[i], m, (1, 0, 0), T[i] * (1 if e else -1))

    def lathe(self, prof, m, n=12, sm=True, grain='z', phase=0.0):
        """profile [(radius, z)] turned about the z axis; the outside is on the right hand going up, so a profile going down gives an inside"""
        n = max(4, n if self.lod == 0 else n * 5 // 8 if self.lod == 1 else max(4, n // 3)); g = self.smooth() if sm else 0; P = np.asarray(prof, float); A = [2 * math.pi * j / n + phase for j in range(n + 1)]; H = strip_h(m); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); C = 2 * math.pi * P[:, 0].max()
        pt = lambda i, j: (P[i, 0] * math.cos(A[j]), P[i, 0] * math.sin(A[j]), P[i, 1])
        for i in range(len(P) - 1):
            for j in range(n):
                q = [pt(i, j), pt(i, j + 1), pt(i + 1, j + 1), pt(i + 1, j)]; u = [(s[i], j), (s[i], j + 1), (s[i + 1], j + 1), (s[i + 1], j)]; keep = [k for k in range(4) if not any(np.allclose(q[k], q[l]) for l in range(k))]
                if len(keep) < 3: continue
                if grain == 'z': k = min(1.0, H / C); w = [suv(m, a, v / n * C * k) for a, v in u]
                else: k = min(1.0, H / max(1e-6, s[-1])); w = [suv(m, v / n * C, a * k) for a, v in u]
                self.add([q[k] for k in keep], [w[k] for k in keep], m, g)

    def tris(self): return self.m.tris()


def inset(q, d):
    n = len(q); out = []
    for i in range(n):
        a, p, c = q[i - 1], q[i], q[(i + 1) % n]; u, v = p - a, c - p; u = u / max(1e-9, np.hypot(*u)); v = v / max(1e-9, np.hypot(*v)); nu, nv = np.array([-u[1], u[0]]), np.array([-v[1], v[0]]); k = max(.35, 1 + np.dot(nu, nv)); out.append(p + (nu + nv) / k * d)
    return np.array(out)


def ring3(c, n, r, k):
    """a circle in space: k points about c, across n"""
    n = np.array(n, float); n /= np.linalg.norm(n); u = np.cross(n, (0, 0, 1.0) if abs(n[2]) < .9 else (1.0, 0, 0)); u /= np.linalg.norm(u); v = np.cross(n, u); return [np.array(c) + (u * math.cos(2 * math.pi * i / k) + v * math.sin(2 * math.pi * i / k)) * r for i in range(k)]


def pane(K, a, c, d, o, lift, t, m, under=None, edge=None, fit=False, grain=(1, 0, 0)):
    """a sloping roof or lid of thickness t between two horizontal edges: a = (x0, x1), c = (y, z) low edge, d = (y, z) high edge"""
    (x0, x1), (y0, z0), (y1, z1) = a, c, d; q = [(x0, y0, z0 + lift), (x1, y0, z0 + lift), (x1, y1, z1 + lift), (x0, y1, z1 + lift)]; e = edge or m; K.face(q, m, grain, o, fit=fit); K.face([(x, y, z - t) for x, y, z in q], under or m, (1, 0, 0), [-v for v in o]); low = lambda p: (p[0], p[1], p[2] - t)
    K.face([q[0], q[1], low(q[1]), low(q[0])], e, (1, 0, 0), (0, -1, 0)); [K.face([q[i], q[j], low(q[j]), low(q[i])], e, (0, y1 - y0, z1 - z0), (s, 0, 0)) for s, i, j in ((-1, 0, 3), (1, 1, 2))]


# ---------------------------------------------------------------- water
def pipe(K, zs, top=None, foot='gully', r=2.1, clamps=78.0, stand=52.0):
    """down pipe. zs: [(z, y of the wall's skin there)] from above downwards; top: (x, y, z) of the gutter's outlet, or 'hopper'; origin x = the pipe's axis, z = ground at the foot.
    foot: 'gully' cast shoe over a grate, 'none' the shoe alone, 'barrel' it ends over a rain barrel"""
    l = K.lod; off = r + .3; w = [(0.0, y - off, z) for z, y in zs]
    if top == 'hopper':                                          # a flat roof lets its water out through the parapet into a box
        z, y = zs[0]; K.plate([(-6, z), (6, z), (7.2, z + 11), (-7.2, z + 11)], y - 9.5, y, ZINC); K.box(-8, 8, y - 10.4, y, z + 11, z + 13, ZINC, .3, skip='b'); K.plate([(-3, z - 6), (3, z - 6), (6, z), (-6, z)], y - 8, y - 1, ZINC, .2)
        if l == 0: K.box(-3.2, 3.2, y - 6, y, z + 13, z + 17, ZINC, .3, skip='bd')
        w = [(0.0, y - off, z - 4)] + w[1:]
    elif top is not None: x, y, z = top; w = [(x, y, z), (x, y, z - 5)] + [(0.0, zs[0][1] - off, zs[0][0])] + w[1:]      # swan neck from the gutter back to the wall
    end = {'gully': 7.0, 'none': 7.0, 'barrel': 47.0, 'broken': stand + 16.0}[foot]; y0 = w[-1][1]; w[-1] = (0.0, y0, end)
    if l == 2: K.tube(w, r, ZINC, 4, sm=False); return
    if foot == 'broken':                                         # rusted through at a joint: the end has come off its hook and hangs out a little, the cast shoe still stands below, an icicle where it drips
        K.tube([q for q in w if q[2] > end + 10] + [(0.0, y0, end + 9), (.8, y0 - 1.0, end)], r, ZINC, 8); K.face(ring3((.8, y0 - 1.0, end + .3), (0, .1, -1), r - .1, 8), f('rust'), (1, 0, 0), (0, .1, -1)); [icicle(K, .8 + a, y0 - 1.0 + b_, end + .8, l_, .9) for a, b_, l_ in ((1.2, -1.2, 13), (-1.0, -1.4, 8), (.2, 1.0, 6))]
    st = max(end, stand); foot != 'broken' and K.tube([q for q in w if q[2] > st + 1] + [(0.0, y0, st - 2)], r, ZINC, 8)
    if foot == 'broken': K.tube([(0, y0, 7), (0, y0, 40.0)], r + .55, IRON, 8, (True, True)); shoe(K, y0, 30.0, 7.0, r)
    elif foot != 'barrel': shoe(K, y0, st, end, r)
    else: K.tube([(0, y0, st - 1), (0, y0, end)], r + .3, ZINC, 8, (True, True))
    if l == 0:                                                   # sockets and pipe hooks, always just under a socket
        a, z1 = st + 24, w[1][2] if top is None or top == 'hopper' else w[2][2]
        while a < z1 - 12:
            y = float(np.interp(a, [q[0] for q in zs][::-1], [q[1] for q in zs][::-1])) - off
            if all(abs(a - q[0]) > 9 for q in zs[1:-1]): hook(K, y, a, r, off)
            a += clamps
    if foot == 'gully': gully(K.at(0, y0 - 9.5, 0))


def hook(K, y, a, r, off): K.tube([(0, y, a), (0, y, a + 3)], r + .4, ZINC, 8, (True, True)); K.tube([(0, y, a - 3.2), (0, y, a - 2)], r + .5, IRON, 8, (True, True)); K.box(-.7, .7, y, y + off + .4, a - 3.2, a - 2, IRON, 0, skip='bf'); K.box(-r - 1.9, -r - .3, y - .5, y + .5, a - 3.4, a - 1.8, IRON, .15)


def shoe(K, y0, st, end, r):
    """cast iron where carts and boots reach, bent out at the foot"""
    K.tube([(0, y0, st + 2), (0, y0, end + 3), (0, y0 - 1.0, end), (0, y0 - 4.6, end - 2.8)], r + .55, IRON, 8, (True, True)); K.tube([(0, y0, st - 1), (0, y0, st + 3.4)], r + .7, IRON, 8, (True, True)); n = (0, -.82, -.57); K.face(ring3((0, y0 - 4.85, end - 2.95), n, r - .3, 8), f('coal'), (1, 0, 0), n)
    if K.lod == 0: K.tube([(0, y0 - 3.6, end - 2.1), (0, y0 - 4.5, end - 2.7)], r + 1.05, IRON, 8, (True, True))


def gully(K):
    """grate in a stone frame, 1.6 u proud, and the ice that every shoe has at its foot in a hard winter"""
    if K.lod == 2: return
    for x0, x1, y0, y1 in ((-9, -5.6, -8, 8), (5.6, 9, -8, 8), (-5.6, 5.6, -8, -5.2), (-5.6, 5.6, 5.2, 8)): K.box(x0, x1, y0, y1, -4, 1.6, STONE, .5, skip='d')
    K.cell([(-5.6, -5.2, .9), (5.6, -5.2, .9), (5.6, 5.2, .9), (-5.6, 5.2, .9)], f('gully')); tongue(K.at(0, 3, 1.2), 13, 21)


def tongue(K, w, l, h=1.6):
    """frozen run-off on the ground: a flat, uneven pane, thickest where the water falls"""
    n = 12 if K.lod == 0 else 7; g = K.g; a = [2 * math.pi * i / n for i in range(n)]; q = [(math.cos(t) * w / 2 * (.8 + .4 * g.random()), math.sin(t) * l / 2 * (.8 + .4 * g.random()) - l * .36) for t in a]; s = K.smooth(); c = (0, -l * .16, h); I = [(x * .5, y * .55 + c[1] * .45, h * .8) for x, y in q]
    for i in range(n): j = (i + 1) % n; K.face([(*q[i], -1.2), (*q[j], -1.2), I[j], I[i]], ICE, (0, 1, 0), (0, 0, 1), s); K.face([I[i], I[j], c], ICE, (0, 1, 0), (0, 0, 1), s)


def icicle(K, x, y, z, l, r=.8):
    if K.lod == 0: K.tube([(x, y, z), (x + .1, y, z - l * .5), (x, y + .1, z - l)], [r, r * .55, .06], ICE, 5)


def barrel(K, h=39.0, r=12.5, lid=False, foot=4.0):
    """rain barrel on two stones, frozen; origin on the ground under its middle. lid: a shut barrel (beer, salt, herring)"""
    l = K.lod; z = foot
    if l < 2 and foot: [K.box(x - 3.4, x + 3.4, -9.5, 9.5, -4, z, STONE, .7, skip='d') for x in (-7, 7)]
    R_ = lambda t: r * (.86 + .14 * math.sin(math.pi * t)); K.lathe([(R_(t), z + h * t) for t in ([0, .18, .38, .62, .82, 1] if l == 0 else [0, .5, 1])], STAVE, 18); R = R_(0)
    if l == 2: K.face(ring3((0, 0, z + h - 1), (0, 0, 1), R, 6), STAVE, out=(0, 0, 1)); return
    k = 18 if l == 0 else 11; K.lathe([(R, z + h), (R - 1.2, z + h), (R - 1.2, z + h - 4)], STAVE, 18, sm=False); K.face(ring3((0, 0, z + h - (1.2 if lid else 3)), (0, 0, 1), R - .6, k), STAVE if lid else ICE, out=(0, 0, 1))
    for t in ((.06, .30, .70, .94) if l == 0 else (.3, .7)): q = R_(t); K.lathe([(q - 1.2, z + h * t - 1.1), (q + .55, z + h * t - 1), (q + .55, z + h * t + 1), (q - 1.2, z + h * t + 1.1)], RUST, 18, sm=False)


def tap(K):
    """yard tap wrapped in sacking against the frost, an icicle on it. Origin on the wall, z = the tap"""
    if K.lod == 2: return
    K.tube([(0, 1, -26), (0, -1.4, -24), (0, -1.4, 0), (0, -4, 1)], .9, IRON, 6, (False, True))
    if K.lod == 0: K.tube([(0, -1.4, -17), (0, -1.4, -13), (0, -1.5, -5), (0, -1.6, -3)], [1.3, 2.3, 2.1, 1.2], f('burlap'), 8, (True, True)); K.tube([(0, -3.6, 1), (0, -4.8, .8), (0, -5.3, -1.6)], .8, f('brass'), 6, (True, True)); K.box(-1.8, 1.8, -4.4, -3.6, 2.6, 3.3, f('brass'), .2); K.tube([(0, -4, 1), (0, -4, 2.8)], .35, f('brass'), 5); icicle(K, 0, -5.3, -1.6, 7)


# ---------------------------------------------------------------- the foot of the wall
def cellar(K, w=26, h=13, face='cellar0', bags=0, low=4.0):
    """cellar window in the plinth: stone frame, grille; origin at the middle of its sill on the wall's skin, the ground `low` under it; bags: rows of sandbags before it"""
    l = K.lod; x = w / 2; K.cell([(-x, -.25, 0), (x, -.25, 0), (x, -.25, h), (-x, -.25, h)], f(face))
    if l == 2: return
    K.box(-x - 3.6, x + 3.6, -2.4, .4, -3, .2, STONE, .5, skip='b'); K.box(-x - 3.6, x + 3.6, -1.9, .4, h - .2, h + 3.4, STONE, .5, skip='b'); [K.box(s * x, s * (x + 3.2), -1.6, .4, .2, h - .2, STONE, .4, skip='bud') for s in (-1, 1)]
    if face == 'cellar0' and not bags:
        n = 5 if l == 0 else 3; [K.tube([(((i + .5) / n * 2 - 1) * x, -1.1, .2), (((i + .5) / n * 2 - 1) * x, -1.1, h - .2)], .42, IRON, 5, sm=l == 0) for i in range(n)]
        if l == 0: K.box(-x, x, -1.35, -.85, h * .5 - .35, h * .5 + .35, IRON, 0, skip='lrb')
    for r in range(bags): n = max(1, int((w + 10 - r * 6) // 16)); [bag(K.at((i - (n - 1) / 2) * 16.5 + (r % 2) * 1.5, -7.5 + r * .9, -low + r * 6.4, yaw=float(K.g.uniform(-9, 9)))) for i in range(n)]


def bag(K, l=16.5, w=9.5, h=7.2):
    """filled sack, lying; origin under its middle"""
    q = [(-.5, .30), (-.40, .80), (-.15, 1.0), (.15, .98), (.40, .78), (.5, .28)] if K.lod == 0 else [(-.5, .4), (0, 1.0), (.5, .4)] if K.lod == 1 else [(-.45, .8), (.45, .8)]; n = 8 if K.lod == 0 else 5 if K.lod == 1 else 4; s = K.smooth(); R = []
    for x, k in q: R.append([(x * l, math.cos(a) * w / 2 * k ** .6, h / 2 + math.copysign(abs(math.sin(a)) ** .7, math.sin(a)) * h / 2 * k) for a in [2 * math.pi * (j + .5) / n for j in range(n)]])
    for i in range(len(R) - 1):
        for j in range(n): t = (j + 1) % n; K.add([R[i][j], R[i + 1][j], R[i + 1][t], R[i][t]][::-1], [suv(f('burlap'), v[0] + l, u * 8.0 / n) for v, u in ((R[i][t], j + 1), (R[i + 1][t], j + 1), (R[i + 1][j], j), (R[i][j], j))], f('burlap'), s)
    K.face(R[0], f('burlap'), (0, 1, 0), (-1, 0, 0), s); K.face(R[-1], f('burlap'), (0, 1, 0), (1, 0, 0), s)


def sack(K, h=29.0, r=8.5, m=None):
    """a full sack standing, tied at the neck: flour, coal, malt; origin on the ground"""
    m = m or f('burlap'); k = K.at(0, 0, 0, yaw=float(K.g.uniform(0, 90)), pitch=float(K.g.uniform(-3, 5))); k.lathe([(r * .82, 0), (r * 1.02, h * .10), (r, h * .42), (r * .92, h * .66), (r * .60, h * .80), (r * .24, h * .86), (r * .46, h * .97), (r * .20, h), (0, h + .1)], m, 12); k.lod == 0 and k.lathe([(r * .30, h * .845), (r * .34, h * .86), (r * .30, h * .875)], f('split'), 8)


def well(K, w=34, d=15):
    """light well before a cellar window: kerb 2.6 u high, grate a little lower. Origin on the ground at the wall, middle"""
    if K.lod == 2: return
    x = w / 2; [K.box(s * x, s * (x + 4), -d - 4, 0, -5, 2.6, STONE, .6, skip='bd') for s in (-1, 1)]; K.box(-x, x, -d - 4, -d, -5, 2.6, STONE, .6, skip='dlr'); K.cell([(-x, -d, 1.7), (x, -d, 1.7), (x, 0, 1.7), (-x, 0, 1.7)], f('grate'))


def flap(K, w=30, d=19):
    """coal shute: sloped iron doors in a stone frame at the foot of the wall, 13 u high there, coal dust before it. Origin on the ground at the wall, middle"""
    x = w / 2; h = 11.0; e = x + 3.5
    for s in (-1, 1): q = [(s * x, -d - 3, 3.0), (s * e, -d - 3, 3.0), (s * e, 0, h + 3), (s * x, 0, h + 3)]; K.face(q, STONE, (0, 1, .5), (0, -.3, 1)); K.face([(s * e, -d - 3, -4), (s * e, 0, -4), (s * e, 0, h + 3), (s * e, -d - 3, 3)], STONE, (0, 1, 0), (s, 0, 0)); K.face([(s * x, -d - 3, -4), (s * x, 0, -4), (s * x, 0, h + 3), (s * x, -d - 3, 3)], STONE, (0, 1, 0), (-s, 0, 0))
    K.box(-e, e, -d - 3.4, -d - .4, -4, 3.0, STONE, .6, skip='d'); n = np.array([0, -.42, .9]); t = np.array([0, d, h - 1.6])
    for s in (-1, 1):
        k = K.at(s * x / 2, -d, 2.6); k.face([(-x / 2 + .3, -.6, -.3), (x / 2 - .3, -.6, -.3), (x / 2 - .3, d, h - 1.6), (-x / 2 + .3, d, h - 1.6)], RUST, (0, 1, .5), (0, -.4, 1))
        if K.lod == 0:
            for y in (.18, .82): c = t * y + n * .5; k.face([c + (-x / 2 + 1, 0, 0), c + (x / 2 - 1, 0, 0), c + (x / 2 - 1, 0, 0) + t * .07, c + (-x / 2 + 1, 0, 0) + t * .07], IRON, (1, 0, 0), n)
            c = t * .42 + n * .3 + (-s * x * .30, 0, 0); k.tube([c, c + n * 1.6, c + n * 1.6 + t * .16, c + t * .16], .4, IRON, 5)
    if K.lod == 0: lumps(K.at(0, -d - 5, 0), x, 5, 9)


def lumps(K, w, d, n, hi=2.1):
    """bits of coal lying about"""
    for i in range(n): r = float(K.g.uniform(.8, hi)); K.at(float(K.g.uniform(-w, w)), -abs(float(K.g.normal(0, d))), 0, yaw=float(K.g.uniform(0, 90)), pitch=float(K.g.uniform(-25, 25))).box(-r, r, -r * .8, r * .8, -.5, r * 1.3, f('coal'), .3, skip='d')


def heap(K, w=44.0, d=24.0, h=17.0, m=None):
    """a heap against the wall (coal, sand, beets): half a cone with a rough face"""
    m = m or f('coal'); n = 9 if K.lod == 0 else 5; g = K.g; R = [1.0, .72, .40] if K.lod == 0 else [1.0, .5]; Z = [-.05, .42, .80] if K.lod == 0 else [-.05, .65]; s = 0 if K.lod == 0 else K.smooth(); q = [[(-math.cos(math.pi * i / n) * w / 2 * r * g.uniform(.88, 1.1), -math.sin(math.pi * i / n) * d * r * g.uniform(.86, 1.12) + .3, h * z * g.uniform(.88, 1.1)) for i in range(n + 1)] for r, z in zip(R, Z)]
    for j in range(len(R)):
        for i in range(n): K.face([q[j][i], q[j][i + 1], q[j + 1][i + 1], q[j + 1][i]] if j + 1 < len(R) else [q[j][i], q[j][i + 1], (0, .3, h)], m, (1, 0, 0), (0, -.3, 1), s, u0=7 * i)
    if K.lod == 0: lumps(K.at(0, -d * .7, 0), w * .5, d * .35, 10, 2.6)


def vents(K, n=2):
    """air bricks for the floor space"""
    if K.lod == 2: return
    for i in range(n): k = K.at((i - (n - 1) / 2) * 14, 0, 0); k.plate([(-6, -3.4), (6, -3.4), (6, 3.4), (-6, 3.4)], -.45, .2, STONE, .15); k.cell([(-5.4, -.52, -3), (5.4, -.52, -3), (5.4, -.52, 3), (-5.4, -.52, 3)], f('vent'))


def guard(K, h=27.0, r=7.5):
    """guard stone at a corner that carts cut: a rough cone, scarred by hubs; origin on the ground"""
    g = K.g; P = [(1.12, -5), (1.0, 2), (.88, h * .45), (.70, h * .82), (.42, h * .98), (0, h)] if K.lod == 0 else [(1.05, -5), (.88, h * .5), (.5, h * .95), (0, h)]; w = [g.uniform(.9, 1.1) for _ in range(40)]; m = 9 if K.lod == 0 else 6; s = K.smooth(); q = [[(p * r * w[(i + j * 3) % 40] * math.cos(2 * math.pi * i / m), p * r * w[(i + j * 3) % 40] * math.sin(2 * math.pi * i / m) + z * .06, z) for i in range(m)] for j, (p, z) in enumerate(P)]
    for j in range(len(P) - 1):
        for i in range(m): t = (i + 1) % m; v = [q[j][i], q[j][t], q[j + 1][t], q[j + 1][i]] if P[j + 1][0] > 0 else [q[j][i], q[j][t], q[j + 1][t]]; K.add(v, [suv(BASE, (i + a) * 5.0, 2 + max(0, z) * .8) for a, z in ((0, P[j][1]), (1, P[j][1]), (1, P[j + 1][1]), (0, P[j + 1][1]))][:len(v)], BASE, s)


def scraper(K):
    """boot scraper: iron bar between two scrolls set in a stone. Origin on the ground at the wall"""
    if K.lod: return
    K.box(-6.5, 6.5, -5.4, .3, -3, 1.4, STONE, .5, skip='bd'); [K.tube([(s * 4.6, -3.2, 1), (s * 4.6, -3.2, 7.5), (s * 5.4, -3.2, 9), (s * 6.4, -3.2, 8.2), (s * 6.0, -3.2, 7.2)], .45, IRON, 5, (False, True)) for s in (-1, 1)]; K.box(-4.6, 4.6, -3.45, -2.95, 4.4, 6.2, IRON, .1, skip='lr')


# outlines of render that has come off: corners in a box -1..1 by 0..1, and the point the pieces are cut from; every edge is broken up again by chance
BARE = {
    'flake': ([(-.9, .25), (-.35, 0), (.55, .08), (1, .5), (.6, .95), (-.1, 1), (-.75, .75)], (0, .5)),                                        # knocked off by a barrow: palm size
    'foot': ([(-1, -.2), (1, -.2), (.93, .38), (.55, .52), (.32, .98), (-.12, .72), (-.5, .82), (-.8, .4)], (0, .25)),                          # frost at the foot of the wall: low and wide
    'strip': ([(-1, -.1), (1, -.1), (.7, .28), (1, .5), (.45, .78), (.2, 1), (-.55, .9), (-.35, .62), (-.95, .4)], (0, .45)),                   # along a leaking pipe: tall
    'gutter': ([(-1, .86), (-.72, .55), (-.4, .5), (-.22, .1), (.06, 0), (.22, .42), (.52, .62), (.95, .72), (1, 1), (.3, .96), (-.4, 1)], (0, .74)),      # from a gutter that runs over: wide above, a tongue below
    'corner': ([(1, 0), (1, 1), (.4, .92), (.05, .7), (-.5, .62), (-1, .36), (-.45, .2), (-.1, .04)], (.35, .45)),                               # a wheel or a bumper took the corner
    'shell': ([(-1, .52), (-.66, .36), (-.7, .14), (-.24, .16), (.08, 0), (.36, .17), (.8, .22), (.74, .46), (1, .66), (.52, .8), (.3, 1), (-.1, .86), (-.6, .92), (-.72, .68)], (0, .5)),      # round a mark of a shell: ragged all round
    'field': ([(-.8, .1), (-.3, 0), (.2, .12), (.72, .06), (1, .36), (.7, .55), (.92, .84), (.4, 1), (-.05, .86), (-.55, .96), (-1, .7), (-.7, .42)], (0, .5))}      # years of water: as big as a door leaf


def patch(K, w, h, seed=0, brick=True, kind='foot', flip=False):
    """render that has come off, the edge broken in two steps as it breaks: the hard top coat, the soft undercoat behind it, old brick in the hole; shadow under the upper edge. Origin at its lower middle on the wall's skin"""
    if K.lod == 2: return
    g = np.random.default_rng(seed); O, c = BARE[kind]; sx = -1 if flip else 1; O = np.array([(x * sx * w / 2, z * h) for x, z in O]); c = np.array([c[0] * sx * w / 2, c[1] * h]); O = O[::-1] if flip else O; small = min(w, h) < 20; q = []; full = 2.7 if K.lod == 0 else 8.0
    for i in range(len(O)):                                      # every edge in short breaks
        a, d = O[i], O[(i + 1) % len(O)]; L = np.hypot(*(d - a)); n = max(1, min(8, int(L / (full * (.8 if small else 1.7))))); e = np.array([d[1] - a[1], a[0] - d[0]]) / max(L, 1e-6); q += [a + (d - a) * k / n + e * (0 if kind == 'corner' and abs(a[0] - d[0]) < .1 or not k else float(g.uniform(-1, 1)) * min(2.8, L / n * .42)) for k in range(n)]
    q = np.array(q); n = len(q); m = f('brick') if brick else f('coat'); e = .6 if small else 1.0; y1 = -.26 if K.lod == 0 else -.40; E_ = np.roll(q, -1, 0) - q; ar = np.sign((q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]).sum()); N_ = np.stack([E_[:, 1], -E_[:, 0]], 1) * ar; N_ /= np.linalg.norm(N_, axis=1)[:, None] + 1e-9; out = N_ + np.roll(N_, 1, 0); out /= np.linalg.norm(out, axis=1)[:, None] + 1e-9; r = (.25 + 1.5 * g.random(n) ** 1.6)[:, None]; r2 = (.45 + .9 * g.random(n))[:, None]
    B = q + out * 1.5 * e * r; A = B + out * 1.1 * e * r2; P = lambda v, y: [(x, y, z) for x, z in v]; a_, b_, q_, i_ = P(A, -.02), P(B, -1.35 * e), P(q, -.72 * e - .1), P(q, y1)
    for i in range(n):
        j = (i + 1) % n; K.face([a_[i], a_[j], b_[j], b_[i]], b('white2'), (1, 0, 0), (0, -1, 0)); e_ = i_ if K.lod else q_; K.face([b_[i], b_[j], e_[j], e_[i]], f('coat'), (1, 0, 0), (0, -1, 0) if K.lod == 0 else (-N_[i][0], -.5, -N_[i][1]), v0=9)
        if K.lod == 0:
            d = c - (q[i] + q[j]) / 2; K.face([q_[i], q_[j], i_[j], i_[i]], f('coat'), (1, 0, 0), (-N_[i][0], 0, -N_[i][1]), v0=20)
            if brick and d[1] < -.35 * np.hypot(*d): s = lambda v: v + (c - v) / np.linalg.norm(c - v) * min(3.4, .5 * np.linalg.norm(c - v)) * e; t0, t1 = s(q[i]), s(q[j]); p = [(t0[0], y1 - .07, t0[1]), (t1[0], y1 - .07, t1[1]), (q[j][0], y1 - .07, q[j][1]), (q[i][0], y1 - .07, q[i][1])]; o = [0, 1, 2, 3] if np.cross(np.subtract(p[1], p[0]), np.subtract(p[2], p[0]))[1] < 0 else [1, 0, 3, 2]; K.add([p[k] for k in o], [cuv(('s', 'shade'), a, b) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))], ('s', 'shade'))
    H = strip_h(m); H = H if H < 38.6 or not brick else 38.57; u0 = float(g.uniform(0, 300)); z0 = float(q[:, 1].min())      # twelve courses, then again from the first
    for i in range(n):
        t = [c, q[i], q[(i + 1) % n]]; t = t if (t[1][0] - t[0][0]) * (t[2][1] - t[0][1]) - (t[1][1] - t[0][1]) * (t[2][0] - t[0][0]) > 0 else [t[0], t[2], t[1]]
        for k in range(int((min(p[1] for p in t) - z0) // H), int((max(p[1] for p in t) - z0 - 1e-6) // H) + 1):
            p = cut(cut(t, z0 + k * H, 1), z0 + (k + 1) * H, -1)
            if len(p) > 2: K.add([(x, y1, z) for x, z in p], [suv(m, x + w + u0, z - z0 - k * H) for x, z in p], m)


def cut(p, z, s):
    """what of the outline p lies above (s 1) or below (s -1) the height z"""
    r = []
    for i in range(len(p)):
        a, b = p[i], p[(i + 1) % len(p)]; x, y = (a[1] - z) * s, (b[1] - z) * s
        if x >= -1e-9: r.append((a[0], a[1]))
        if x * y < -1e-12: t = x / (x - y); r.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return r


def buttress(K, w=30.0, d=22.0, h=112.0):
    """masonry pier against a wall that leans: sandstone, two steps with weatherings steeper than a man can stand on. Origin on the ground at the wall, middle"""
    x = w / 2; a = h * .52; P = [(d, -8), (d - 1.5, a - 12), (d * .52, a + 7), (d * .46, h - 14), (0, h + 4)]; H = strip_h(BASE)
    for i in range(4):
        (y0, z0), (y1, z1) = P[i], P[i + 1]; slope = i in (1, 3); m = STONE if slope else BASE; n = 1 if slope else max(1, int(math.ceil((z1 - z0) / H)))
        for j in range(n):
            s, t = j / n, (j + 1) / n; ya, yb, za, zb = y0 + (y1 - y0) * s, y0 + (y1 - y0) * t, z0 + (z1 - z0) * s, z0 + (z1 - z0) * t; K.face([(-x, -ya, za), (x, -ya, za), (x, -yb, zb), (-x, -yb, zb)], m, (1, 0, 0), (0, -1, .3), u0=17 * i + 40 * j)
            for q in (-1, 1): K.face([(q * x, -ya, za), (q * x, .5, za), (q * x, .5, zb), (q * x, -yb, zb)], m, (0, 1, 0), (q, 0, 0), u0=60 * j + 9 * i)
        if not slope and K.lod == 0: K.box(-x - 1.6, x + 1.6, -y1 - 1.8, .3, z1 - 2.6, z1 + .8, STONE, .5, skip='b')


# ---------------------------------------------------------------- beside the door
def lamp(K, kind=0):
    """lamp over a door: 0 enamel shade on a goose neck, 1 square lantern on a scroll arm, 2 bulkhead light. Origin on the wall; stands 6 to 20 u out"""
    l = K.lod; u = K.at(0, 0, 0, pitch=-90)                        # its z runs out of the wall
    if l == 2: return
    if kind == 2:
        u.lathe([(4.8, -.3), (4.8, 1.6), (4.0, 2.2)], IRON, 12); u.lathe([(3.8, 2.0), (3.6, 3.6), (2.2, 5.0), (0, 5.4)], f('milkglass'), 12)
        if l == 0: [u.tube([(4.2 * math.cos(a), 4.2 * math.sin(a), 1.8), (3.6 * math.cos(a), 3.6 * math.sin(a), 4.2), (0, 0, 5.9), (-3.6 * math.cos(a), -3.6 * math.sin(a), 4.2), (-4.2 * math.cos(a), -4.2 * math.sin(a), 1.8)], .22, IRON, 4) for a in (.785, 2.356)]
        return
    if kind == 0:
        u.lathe([(2.6, -.2), (2.6, .7), (1.2, 1.4), (0, 1.5)], IRON, 8); K.tube([(0, -.5, 0), (0, -4, 2.5), (0, -9, 4.2), (0, -13, 2.5), (0, -14, -1.5)], .55, IRON, 6); k = K.at(0, -14, -4.4)
        k.lathe([(6.5, -4.2), (6.3, -3.4), (4.6, -1.0), (1.7, .6), (1.5, 2.8), (0, 3.2)], f('lack'), 14, grain='x'); k.lathe([(0, -.2), (4.3, -1.3), (6.5, -4.2)][::-1][::-1], f('porcelain'), 14, grain='x'); k.lathe([(0, -5.0), (1.5, -4.0), (1.7, -2.4), (.8, -.6)], f('milkglass'), 8); return
    K.tube([(0, 0, 5), (0, -11, 5)], .5, IRON, 5, (False, True)); K.plate([(-1.2, -6), (1.2, -6), (1.2, 7), (-1.2, 7)], -.8, .2, IRON, .2)
    if l == 0: K.tube([(0, -.6, -5), (0, -4, -3.5), (0, -7, -.5), (0, -7.6, 2.6), (0, -5.6, 3.6), (0, -4.6, 2.2)], .38, IRON, 5, (True, True))
    k = K.at(0, -11, -7); t, u = 3.0, 4.4; C = ((-1, -1), (1, -1), (1, 1), (-1, 1))
    for i in range(4): p, q = C[i], C[(i + 1) % 4]; k.face([(p[0] * t, p[1] * t, 0), (q[0] * t, q[1] * t, 0), (q[0] * u, q[1] * u, 9), (p[0] * u, p[1] * u, 9)], f('milkglass'), (1, 0, 0), (p[0] + q[0], p[1] + q[1], 0), fit=True)
    if l == 0: [k.tube([(a * t, c * t, -.3), (a * u, c * u, 9.2)], .34, IRON, 4, sm=False) for a, c in C]; k.box(-3.25, 3.25, -3.25, 3.25, -.9, 0, IRON, 0)
    k.face([(a * t, c * t, -.5 if l == 0 else 0) for a, c in C], IRON, out=(0, 0, -1)); k.lathe([(7.4, 9), (2.0, 12.4), (1.5, 13.6), (0, 14)], IRON, 4, sm=False, phase=math.pi / 4); k.face([(a * 5.2, c * 5.2, 9) for a, c in C], IRON, out=(0, 0, -1))


def sign_flat(K, cell, w, h, t=.5, rim=IRON):
    """enamel or tin plate on the wall, a finger off it; origin in its middle"""
    if K.lod == 2 and w * h < 500: return
    x, z = w / 2, h / 2; e = .15; y = -t - .48; K.box(-x, x, -t - .45, 0, -z, z, rim, .12, skip='b'); K.cell([(-x + e, y, -z + e), (x - e, y, -z + e), (x - e, y, z - e), (-x + e, y, z - e)], f(cell))


def sign_hang(K, cell, s=27.0, out=9.0):
    """trade sign across the street on a wrought arm with a scroll; origin on the wall at the arm. The board hangs under it, painted on both sides"""
    l = K.lod; e = out + s; K.tube([(0, .5, 0), (0, -e - 3, 0)], .8, IRON, 6, (False, True)); z = -4.0
    if l < 2:
        K.plate([(-1.8, -20), (1.8, -20), (1.8, 9), (-1.8, 9)], -.9, .2, IRON, .25); K.tube([(0, 0, 8), (0, -e * .72, .6)], .45, IRON, 5)
        c = lambda y0, z0, r, a0, turns, n: [(0, y0 - math.cos(a0 + turns * 2 * math.pi * i / n) * r * (1 - .72 * i / n), z0 + math.sin(a0 + turns * 2 * math.pi * i / n) * r * (1 - .72 * i / n)) for i in range(n + 1)]
        if l == 0: K.tube(c(-5, -8, 6.5, 1.2, -1.3, 18), .42, IRON, 5, (True, True)); K.tube(c(-e - 2.6, 3.2, 3.2, -1.5, 1.2, 12), .4, IRON, 5, (True, True)); [K.tube([(0, -out - k * s, -.6), (0, -out - k * s, z)], .3, IRON, 4) for k in (.14, .86)]
    y0, y1 = -out - s, -out; K.box(-.7, .7, y0, y1, z - s, z, IRON, .15, skip='lr')
    K.cell([(.7, y0, z - s), (.7, y1, z - s), (.7, y1, z), (.7, y0, z)], f(cell)); K.cell([(-.7, y1, z - s), (-.7, y0, z - s), (-.7, y0, z), (-.7, y1, z)], f(cell))


def letter(K):
    """letter box, origin in its middle"""
    if K.lod == 2: return
    K.box(-6, 6, -3.6, 0, -4.4, 4.4, f('lack'), .3, skip='b'); K.cell([(-5.7, -3.64, -4.1), (5.7, -3.64, -4.1), (5.7, -3.64, 4.1), (-5.7, -3.64, 4.1)], f('letter'))
    if K.lod == 0: K.plate([(-6.6, 4.2), (6.6, 4.2), (6.6, 5), (-6.6, 5)], -4.8, 0, f('lack'), .15)


def bell(K):
    if K.lod < 2: K.box(-2.5, 2.5, -.7, 0, -3, 3, f('brass'), .15, skip='b'); K.cell([(-2.35, -.74, -2.85), (2.35, -.74, -2.85), (2.35, -.74, 2.85), (-2.35, -.74, 2.85)], f('bell'))


def number(K, n): sign_flat(K, 'no%d' % ((n - 1) % 48), 9.6, 7.2, .3)


def board(K, w=48.0, h=36.0):
    """notice board with a little roof, papers pinned to it; 4 u deep; origin in its middle"""
    x, z = w / 2, h / 2; K.box(-x, x, -1.9, 0, -z, z, WOOD, 0, skip='b'); K.cell([(-x + 2, -2.0, -z + 2), (x - 2, -2.0, -z + 2), (x - 2, -2.0, z - 2), (-x + 2, -2.0, z - 2)], f('notice'))
    for e, g_ in ((-z, -z + 2.4), (z - 2.4, z)): K.box(-x, x, -3.0, 0, e, g_, WOOD, .35, skip='b')
    [K.box(s * x, s * (x - 2.4), -3.0, 0, -z, z, WOOD, .35, 'z', skip='b') for s in (-1, 1)]
    if K.lod < 2: pane(K, (-x - 3, x + 3), (-5.6, z + 1), (0, z + 5), (0, -.4, 1), 0, .7, ZINC, PLANK)


def porch(K, w=66.0, d=27.0, kind=0):
    """roof on two timber brackets over a door; origin on the wall in the middle at the underside of the front beam. 0 slate, 1 zinc sheet"""
    l = K.lod; x = w / 2; r = 15.0; pane(K, (-x - 4, x + 4), (-d - 3, 3.2), (0, r + 5), (0, -.4, 1), 0, 2.0, b('slate') if kind == 0 else ZINC, PLANK, WOOD, fit=kind == 0)
    if l == 2: return
    K.box(-x - 1, x + 1, -d, -d + 3.6, -2.2, 1.4, WOOD, .4); n = 6 if l == 0 else 2; P = [(-3.2 - (d - 9) * (1 - math.cos(t)), -22 + 20 * math.sin(t)) for t in [math.pi / 2 * i / n for i in range(n + 1)]]; Q = [(y + 1.2, min(z + 5, -1.9)) for y, z in P]
    for s in (-1, 1):
        k = K.at(s * (x - 5), 0, 0); k.box(-2, 2, -d + 1, 0, -2.0, 1.6, WOOD, .35, 'y', skip='b'); k.box(-2, 2, -3.4, .2, -25, 14, WOOD, .35, 'z', skip='b')
        for i in range(n):                                       # the curved strut
            p, q, u, v = P[i], P[i + 1], Q[i], Q[i + 1]; g = (0, q[0] - p[0], q[1] - p[1]); k.face([(-1.5, *p), (1.5, *p), (1.5, *q), (-1.5, *q)], WOOD, g, (0, -1, -1)); k.face([(-1.5, *u), (1.5, *u), (1.5, *v), (-1.5, *v)], WOOD, g, (0, 1, 1)); [k.face([(t * 1.5, *p), (t * 1.5, *u), (t * 1.5, *v), (t * 1.5, *q)], WOOD, g, (t, 0, 0)) for t in (-1, 1)]


# ---------------------------------------------------------------- on the wall
def anchor(K, kind=0):
    """wall anchor: the iron that holds a floor beam. 0 straight bar, 1 X, 2 round rose"""
    if K.lod == 2: return
    if kind == 2: K.at(0, 0, 0, pitch=-90).lathe([(5.2, -.2), (5.2, .8), (4.2, 1.1), (1.6, 1.2), (1.6, 2.2), (0, 2.4)], IRON, 10); return
    for a in ((8,) if kind == 0 else (38, -38)): K.at(0, 0, 0, roll=a).box(-1.0, 1.0, -1.2, .2, -10, 10, IRON, .25, 'z', skip='b')
    if K.lod == 0: K.box(-1.9, 1.9, -2.0, -.8, -1.9, 1.9, IRON, .4, skip='b')


def meter(K, up=60.0, low=40.0):
    """meter box of the light company, its pipe going up to where the line comes in; origin in the middle of the box, `low` over the ground"""
    if K.lod == 2: return
    K.box(-7.5, 7.5, -5.2, 0, -10, 10, STEEL, .4, skip='b'); K.cell([(-7.1, -5.24, -9.6), (7.1, -5.24, -9.6), (7.1, -5.24, 9.6), (-7.1, -5.24, 9.6)], f('meter')); K.tube([(0, -1.5, 10), (0, -1.5, up)], .8, STEEL, 6)
    if K.lod == 0: K.tube([(-4, -2, -10), (-4, -2, -low)], .8, STEEL, 6)


def insulators(K, n=2, out=9.0):
    """bracket with porcelain insulators where a line comes to the house; origin on the wall. Returns where the wires sit"""
    P = []
    for i in range(n):
        x = (i - (n - 1) / 2) * 9
        if K.lod < 2: K.tube([(x, 0, 0), (x, -out, 0), (x, -out, 3)], .5, IRON, 5); K.at(x, -out, 3).lathe([(0, 0), (.8, 0), (1.7, .4), (1.7, 1.6), (1.0, 2.2), (1.5, 3.2), (1.1, 4.4), (0, 4.8)], f('porcelain'), 8)
        P.append((x, -out - .9, 5.2))
    return P


def wire(K, a, c, sag=3.0, r=.28):
    n = 6 if K.lod == 0 else 3; a, c = np.array(a, float), np.array(c, float)
    if K.lod < 2: K.tube([a + (c - a) * i / n - np.array([0, 0, sag * 4 * (i / n) * (1 - i / n)]) for i in range(n + 1)], r, IRON, 4, sm=False)


def window_box(K, w=34.0):
    """flower box with last summer's stalks, on two irons before an upper window; origin at the middle of its back, underside"""
    if K.lod == 2: return
    x = w / 2; K.box(-x, x, -7.4, -.4, 0, 6.4, f('lack'), .35); K.face([(-x + .9, -6.5, 6.45), (x - .9, -6.5, 6.45), (x - .9, -1.3, 6.45), (-x + .9, -1.3, 6.45)], f('coal'), out=(0, 0, 1))
    if K.lod == 0:
        [K.tube([(s * x * .72, 0, -5), (s * x * .72, -7, -.4), (s * x * .72, -8, -.4), (s * x * .72, -8, 4)], .4, IRON, 4, (False, True)) for s in (-1, 1)]
        for i in range(7): u = -x + 3 + (w - 6) * (i + K.g.random() * .6) / 7; h = float(K.g.uniform(4, 10)); K.tube([(u, -4, 6), (u + K.g.uniform(-1, 1), -4.4, 5 + h * .6), (u + K.g.uniform(-2.5, 2.5), -5 - K.g.random() * 2, 5 + h)], [.22, .16, .1], f('bark'), 3, sm=False)


def stovepipe(K, h=46.0, out=11.0):
    """sheet iron stove pipe through the wall, up under the eave, with a hood. Origin where it leaves the wall"""
    q = out; K.tube([(0, .5, 0), (0, -q + 3.5, 0), (0, -q, 3.5), (0, -q, h)], 3.0, RUST, 9, (False, True))
    if K.lod == 2: return
    K.at(0, 0, 0, pitch=-90).lathe([(5.4, -.2), (5.4, .6), (2.8, .9)], RUST, 10); k = K.at(0, -q, h); k.lathe([(5.4, 3.2), (0, 6.4)], RUST, 9); k.lathe([(0, 3.1), (5.4, 3.2)], RUST, 9)
    if K.lod == 0: [K.tube([(0, -q, z), (0, -q, z + 1.6)], 3.35, RUST, 9, (True, True)) for z in (12, h - 9)]; K.box(-.5, .5, -q, 0, h * .62, h * .62 + 1.2, IRON, 0, skip='bf'); [K.box(x - .3, x + .3, -q - .3, -q + .3, h, h + 4, IRON, 0) for x in (-2.4, 2.4)]


def awning(K, w=80.0):
    """shop awning rolled up for the winter: canvas roll on arms, valance under a zinc cover; origin in the middle of its board on the wall; 9 u deep"""
    x = w / 2; K.box(-x - 2, x + 2, -8.8, 0, 4.2, 6.0, ZINC, .3, skip='b'); K.tube([(-x, -4.4, 0), (-x * .3, -4.6, -.4), (x * .4, -4.4, -.2), (x, -4.4, 0)], 3.4, f('canvas'), 10, (True, True))
    if K.lod == 0: [K.tube([(s * (x + 1), 0, -16), (s * (x + 1), -3.6, -12), (s * (x + 1), -5, -1)], .45, IRON, 5) for s in (-1, 1)]; K.tube([(x - 7, -4.6, -3), (x - 7, -2.6, -20), (x - 7, -2.2, -30)], .3, IRON, 4, (True, True))
    if K.lod < 2:
        n = max(2, int(w // 14))
        for i in range(n): u, v, t = -x + w * i / n, -x + w * (i + 1) / n, -x + w * (i + .5) / n; p = [(u, -8.6, -1.5), (t, -8.6, -3.8), (v, -8.6, -1.5), (v, -8.6, 4.2), (u, -8.6, 4.2)]; K.face(p, f('canvas'), (1, 0, 0), (0, -1, 0)); K.face([(a, -8.57, c) for a, _, c in p], f('canvas'), (1, 0, 0), (0, 1, 0))


def ladder(K, w=132.0):
    """ladder hung flat on two hooks under an eave: farm, forge, workshop. 4 u deep; origin in the middle of its lower rail"""
    if K.lod == 2: return
    [K.box(-w / 2, w / 2, -4.0, -1.6, z, z + 2.6, WOOD, .45) for z in (0, 13.4)]; n = int(w // 11); [K.tube([((i - (n - 1) / 2) * 11, -2.8, 2), ((i - (n - 1) / 2) * 11, -2.8, 14)], .7, WOOD, 6) for i in range(n)]
    if K.lod == 0: [K.tube([(s * w * .32, .5, 17.5), (s * w * .32, -2.6, 17.5), (s * w * .32, -4.8, 16.6), (s * w * .32, -5, 14.5)], .5, IRON, 5) for s in (-1, 1)]


def hoist(K, out=30.0, drop=26.0):
    """beam with a pulley over a loft door; origin on the wall under the beam"""
    K.box(-3.2, 3.2, -out, .5, 0, 7.4, WOOD, .5, 'y', skip='b')
    if K.lod == 2: return
    K.plate([(-2.2, -25), (2.2, -25), (2.2, 0), (-2.2, 0)], -3.2, .2, WOOD, .3); a, c = np.array([0, -2.0, -23.0]), np.array([0, -out * .62, 2.6]); d = c - a; n = np.array([0, d[2], -d[1]]); n = n / np.linalg.norm(n) * 2.0
    for q in (-1.8, 1.8): K.face([a + n + (q, 0, 0), c + n + (q, 0, 0), c - n + (q, 0, 0), a - n + (q, 0, 0)], WOOD, d, (q, 0, 0))
    for q in (-1, 1): K.face([a + n * q + (-1.8, 0, 0), a + n * q + (1.8, 0, 0), c + n * q + (1.8, 0, 0), c + n * q + (-1.8, 0, 0)], WOOD, d, n * q)
    y = -out + 5; K.tube([(0, y, .5), (0, y, -3.5)], .5, IRON, 5)
    if K.lod == 0: wheel(K.at(0, y, -7), 3.4, .9); K.box(-1.6, -1.1, y - 1, y + 1, -8, -2.6, IRON, 0); K.box(1.1, 1.6, y - 1, y + 1, -8, -2.6, IRON, 0)
    K.tube([(0, y - 3.1, -7), (0, y - 3.1, -7 - drop), (0, y - 2.6, -9 - drop), (0, y - 1.6, -8 - drop)], .45, f('burlap'), 5, (True, True))


def wheel(K, r, t, m=IRON, n=12):
    """a solid wheel standing in the plane across x, origin at its hub"""
    k = K.at(0, 0, 0, yaw=90, pitch=-90); k.lathe([(0, -t), (r, -t), (r * .85, 0), (r, t), (0, t)], m, n, sm=False)


def cartwheel(K, r=21.0, n=10):
    """spoked wheel leaning at the wall, seen flat on; origin on the ground, middle; 6 u deep"""
    k = K.at(0, -5.2, 0, pitch=9).at(0, 0, r, pitch=-90); s = 20; k.lathe([(r - 3, 1.2), (r - 3, -1.2), (r, -1.2), (r, 1.2), (r - 3, 1.2)], WOOD, s, sm=False, grain='x')
    if K.lod < 2: k.lathe([(r - .8, -1.4), (r + .5, -1.4), (r + .5, 1.4), (r - .8, 1.4)], RUST, s, sm=False, grain='x'); k.lathe([(0, -2.6), (3.2, -2.6), (3.8, 0), (2.6, 3.6), (0, 3.8)], WOOD, 10); [k.tube([(3 * math.cos(a), 3 * math.sin(a), 0), ((r - 2.6) * math.cos(a), (r - 2.6) * math.sin(a), 0)], [1.15, .85], WOOD, 6) for a in [2 * math.pi * (i + .3) / n for i in range(n)]]


def oriel(K, w=62.0, d=15.0, h=84.0, win='win1', roof='slate'):
    """bay on carved corbels, windows on its front, splayed sides, zinc ledge, roof with a bend in it. Origin: middle of its floor on the wall's skin"""
    l = K.lod; x, s = w / 2, 11.0; O = [(-x, 0), (-x + s, -d), (x - s, -d), (x, 0)]; T = b('timber'); D = ((-1, -.7, 0), (0, -1, 0), (1, -.7, 0)); P_ = lambda p: [(-x - p, 0), (-x + s - p * .5, -d - p), (x - s + p * .5, -d - p), (x + p, 0)]
    def band(z0, z1, p, q, m, up=0.0, fit=False):
        A, C = P_(p), P_(q)
        for i in range(3): K.face([(*A[i], z0), (*A[i + 1], z0), (*C[i + 1], z1), (*C[i], z1)], m, (A[i + 1][0] - A[i][0], A[i + 1][1] - A[i][1], 0), (*D[i][:2], up), u0=37 * i, fit=fit)
    band(0, 24, 0, 0, WOOD); band(24, h - 20, 0, 0, b('white2'), fit=True); band(h - 20, h, 0, 0, WOOD); K.face([(*O[i], 0) for i in range(4)], PLANK, (1, 0, 0), (0, 0, -1)); y = -d - .3
    for u0, u1 in ((-x + s + 3, 0), (0, x - s - 3)): K.cell([(u0, y, 26), (u1, y, 26), (u1, y, h - 21), (u0, y, h - 21)], b(win))
    if l == 2: band(h, h + 24, .5, -s * .85, b(roof), .6, True); return
    for p, z0, z1 in ((3.0, -1, 3), (2.4, 21.5, 24.5), (1.6, h - 22, h - 19), (3.0, h - 2.5, h + 1)):
        band(z0, z1, p, p, T); A = P_(p); [K.face([(*A[i], z), (*A[i + 1], z), (*O[i + 1], z), (*O[i], z)], T, (1, 0, 0), (0, 0, o)) for i in range(3) for z, o in ((z0, -1), (z1, 1))]
    if l == 0: [K.at(u, -d, 0).box(-1.7, 1.7, -1.3, .4, 24, h - 20, T, .3, 'z', skip='bud') for u in (-x + s + 1.5, 0, x - s - 1.5)]
    for u in (-x + 7, 0, x - 7) if l == 0 else (-x + 7, x - 7):                                             # corbels
        e = d * (.94 if abs(u) < 5 else .62); P = [(.3, -24), (-3, -24), (-4.4, -17), (-e * .5, -11), (-e * .66, -6), (-e, -4.5), (-e, -1), (.3, -1)]; k = K.at(u, 0, 0); [k.face([(q, y_, z) for y_, z in P], T, (0, 0, 1), (q, 0, 0)) for q in (-3, 3)]
        for i in range(6): (y0, z0), (y1, z1) = P[i], P[i + 1]; k.face([(-3, y0, z0), (3, y0, z0), (3, y1, z1), (-3, y1, z1)], T, (0, y1 - y0, z1 - z0), (0, -(z1 - z0) - .01, y1 - y0 - .01))
    band(h + 1, h + 9, 6.5, -1, b(roof), .8); band(h + 9, h + 27, -1, -s * .85, b(roof), .5, True); A = P_(6.5); [K.face([(*A[i], h + 1), (*A[i + 1], h + 1), (*O[i + 1], h + 1), (*O[i], h + 1)], T, (1, 0, 0), (0, 0, -1)) for i in range(3)]; K.face([(*q, h + 27) for q in P_(-s * .85)], b(roof), (1, 0, 0), (0, 0, 1))


def breast(K, h, w=38.0, d=13.0, slim=24.0, above=34.0, shoulder=.42):
    """chimney built outside against the gable, brick, broad at the hearth, sloped shoulders, going up through the verge. h: height of the roof's edge over the ground there. Origin on the ground at the wall, middle"""
    l = K.lod; m = b('brick_c'); H = strip_h(m); zs = h * shoulder; top = h + above; a, c = w / 2, slim / 2; r = (a - c) * 1.5
    def col(q, y, z0, z1):
        n = max(1, int(math.ceil((z1 - z0) / H)))
        for i in range(n): p, t = z0 + (z1 - z0) * i / n, z0 + (z1 - z0) * (i + 1) / n; K.face([(-q, -y, p), (q, -y, p), (q, -y, t), (-q, -y, t)], m, (1, 0, 0), (0, -1, 0), v0=0); [K.face([(s * q, -y, p), (s * q, 1, p), (s * q, 1, t), (s * q, -y, t)], m, (0, 1, 0), (s, 0, 0), u0=23) for s in (-1, 1)]
    col(a, d, -8, zs); col(c, d - 2, zs, top); K.face([(-a, -d, zs), (a, -d, zs), (c, -d + 2, zs + 3), (-c, -d + 2, zs + 3)], STONE, (1, 0, 0), (0, -.6, 1))
    for s in (-1, 1): K.face([(s * a, -d, zs), (s * a, 1, zs), (s * c, 1, zs + r), (s * c, -d + 2, zs + r)], STONE, (0, 1, 0), (s, 0, .6)); K.face([(s * a, -d, zs), (s * c, -d + 2, zs + r), (s * c, -d + 2, zs)], m, (1, 0, 0), (0, -1, 0))
    K.face([(-c, 1, h - 60), (-c, 1, top), (c, 1, top), (c, 1, h - 60)], m, (1, 0, 0), (0, 1, 0), fit=True); K.face([(-c, -d + 2, top), (c, -d + 2, top), (c, 1, top), (-c, 1, top)], f('coal'), out=(0, 0, 1))
    if l == 2: return
    K.box(-c - 2.2, c + 2.2, -d - .2, 3.2, top - 9, top - 5.5, STONE, .4); K.box(-c - 3, c + 3, -d - 1, 4, top - 1.5, top + 2.6, f('concrete'), .5); K.at(0, -(d - 3) / 2, top + 2.6).lathe([(3.6, 0), (3.2, 7), (3.7, 8.2), (2.6, 8.2), (2.4, 3), (0, 3)], m, 10, grain='x'); K.box(-a - 1.4, a + 1.4, -d - 1.4, 1, -8, 9, BASE, .6, skip='bd')
    if l == 0: K.box(-5, 5, -d - .5, -d + 1, 14, 24, RUST, .3, skip='b'); K.tube([(3.4, -d - .5, 19), (3.4, -d - 1.4, 19), (3.4, -d - 1.4, 21)], .35, IRON, 4)


# ---------------------------------------------------------------- what stands before the wall
def logs(K, w=84.0, d=21.0, h=66.0, seed=0, roof=True, post=True, top=None, r=4.3):
    """firewood stacked against the wall between posts under a small lean-to roof; origin on the ground at the wall, middle. top(x): height of the stack there, for a pile that follows a stair"""
    l = K.lod; g = np.random.default_rng(seed); x = w / 2 - (3 if post else 0); hi = top or (lambda u: h); n = 1 if top is None else 6
    for i in range(n): a, c = -x + .4 + (2 * x - .8) * i / n, -x + .4 + (2 * x - .8) * (i + 1) / n; ha, hc = max(1, hi(a) - 3), max(1, hi(c) - 3); m = f('bark') if l < 2 else f('split'); K.face([(a, -d + 1.6, 0), (c, -d + 1.6, 0), (c, -d + 1.6, hc), (a, -d + 1.6, ha)], m, (0, 0, 1), (0, -1, 0)); K.face([(a, -d + 1.6, ha), (c, -d + 1.6, hc), (c, 0, hc), (a, 0, ha)], f('bark'), (0, 1, 0), (0, 0, 1))
    if not post:                                                 # an open stack: its two ends, split wood seen from the side
        for s, a in ((-1, -x + .4), (1, x - .4)): ha = max(1, hi(a) - 3); K.face([(a, -d + 1.6, 0), (a, 0, 0), (a, 0, ha), (a, -d + 1.6, ha)], f('split') if l < 2 else f('bark'), (0, 1, 0), (s, 0, 0))
    if l == 2: return
    r = r if l == 0 else r * 1.45; z = 0.0; row = 0
    while z + r < h:
        u = -x + r * (1.0 if row % 2 else 1.55)
        while u + r * .7 < x:
            q = r * g.choice((.62, .78, .95, 1.08, 1.24), p=(.14, .22, .30, .22, .12)) * g.uniform(.95, 1.05); cx, cz = u + g.uniform(-.5, .5), z + q * .92 + g.uniform(-.3, .3); y = -d + g.uniform(-1.4, 1.0); n = (8 if g.random() < .55 else 4) if l == 0 else 5; a0 = g.uniform(0, 6); u += 2 * r * (.93 if n > 4 else .90)
            if cz + q * .8 > hi(cx): continue
            P = [(cx + q * math.cos(a0 + 2 * math.pi * i / n) * (1 if n > 4 else g.uniform(1.0, 1.22)), cz + q * math.sin(a0 + 2 * math.pi * i / n) * (1 if n > 4 else g.uniform(1.0, 1.22))) for i in range(n)]; P = [(min(max(a, -x), x), max(c_, .2)) for a, c_ in P]; c = f('log%d' % g.choice(7, p=(.20, .13, .17, .08, .17, .13, .12))); t = g.uniform(0, 6)
            K.add([(a, y, c_) for a, c_ in P], [cuv(c, .5 + .47 * math.cos(t + 2 * math.pi * i / n), .5 + .47 * math.sin(t + 2 * math.pi * i / n)) for i in range(n)], c)
            if l == 0:
                for i in range(n): a, c_ = P[i], P[(i + 1) % n]; o = ((a[0] + c_[0]) / 2 - cx, 0, (a[1] + c_[1]) / 2 - cz); K.face([(a[0], y, a[1]), (c_[0], y, c_[1]), (c_[0], y + 3.4, c_[1]), (a[0], y + 3.4, a[1])], f('bark') if n > 4 or i % 2 else f('split'), (0, 1, 0), o)
        z += r * 1.58; row += 1
    if post:
        for s in (-1, 1): K.box(s * (w / 2 - 3.4), s * (w / 2 + .6), -d - 1, -d + 3, -5, h + 7, WOOD, .5, 'z', skip='d'); K.box(s * (w / 2 - 3), s * (w / 2 + .2), -d + 3, 0, h - 1, h + 3, WOOD, .4, 'y', skip='bf')
    if roof:
        a = w / 2 + 6; pane(K, (-a, a), (-d - 8, h + 7), (0, h + 25), (0, -.5, 1), 0, 1.6, ZINC, PLANK, WOOD, grain=(0, 1, .5))
        if l == 0: K.box(-w / 2, w / 2, -d - .6, -d + 2.6, h + 5.4, h + 8.2, WOOD, .35); [K.tube([(t * a, -d - 8, h + 7.5), (t * a, 0, h + 25.5)], .7, ZINC, 5, (True, True), sm=False) for t in (-.985, -.5, 0, .5, .985)]


def leanto(K, w=92.0, d=38.0, lo=74.0, hi=96.0, seed=0):
    """board shed against the wall: door with strap hinges and a bolt, zinc or slate roof; origin on the ground at the wall, middle"""
    l = K.lod; x = w / 2; H = strip_h(PLANK); n = 3 if l == 0 else 1
    def wall(p, q, za, zb, o, u):
        k = 2 if max(za, zb) + 6 > H else 1
        for i in range(k): a, c = i / k, (i + 1) / k; K.face([(*p, -6 + (za + 6) * a), (*q, -6 + (zb + 6) * a), (*q, -6 + (zb + 6) * c), (*p, -6 + (za + 6) * c)], PLANK, (0, 0, 1), o, u0=u + i * 60)
    [wall((-x + w * i / n, -d), (-x + w * (i + 1) / n, -d), lo, lo, (0, -1, 0), 40 * i) for i in range(n)]; wall((-x, 0), (-x, -d), hi, lo, (-1, 0, 0), 10); wall((x, -d), (x, 0), lo, hi, (1, 0, 0), 90)
    s = (lo - hi) / d; pane(K, (-x - 5, x + 5), (-d - 7, hi + s * (d + 7)), (0, hi), (0, -.5, 1), 2.4, 2.2, ZINC if seed % 2 else b('slate'), PLANK, WOOD, fit=not seed % 2, grain=(0, 1, .5) if seed % 2 else (1, 0, 0))
    if l == 2: return
    [K.box(s * (x - 3), s * (x + .7), -d - .7, -d + 3, -6, lo, WOOD, .4, 'z', skip='bud') for s in (-1, 1)]; k = K.at(-w * .14, -d, 0); t = 18.0; k.box(-t, t, -1.2, .2, 2, 66, PLANK, .3, 'z', skip='b'); [k.box(-t, t, -2.0, -1.1, z, z + 4.5, PLANK, .3, skip='b') for z in (9, 53)]; K.box(-x - 1, x + 1, -d - 1.4, .2, -6, 4.5, BASE, .6, skip='bd')
    if l == 0: [k.box(-t - 1.5, t * .45, -2.6, -1.9, z + 1.4, z + 3.2, IRON, .15, skip='b') for z in (9, 53)]; k.box(t - 6, t + 3, -2.4, -1.4, 34, 35.6, IRON, .2, skip='b'); q = K.at(w * .30, -d, 44); q.box(-7, 7, -1.0, .2, -6, 6, WOOD, .3, skip='b'); q.cell([(-5.5, -1.05, -4.5), (5.5, -1.05, -4.5), (5.5, -1.05, 4.5), (-5.5, -1.05, 4.5)], f('cellar0'))


def bulkhead(K, w=52.0, d=36.0, h=44.0):
    """cellar entrance: stone cheeks and two board flaps lying at 48 degrees, too steep to stand on; origin on the ground at the wall, middle"""
    x = w / 2; l = K.lod; P = [(1, -6), (-d - 3, -6), (-d - 3, 5), (-3, h + 3), (1, h + 3)]
    for s in (-1, 1): A, B_ = s * (x + 5), s * x; [K.face([(u, y, z) for y, z in P], BASE, (0, 1, 0), (o, 0, 0), fit=True) for u, o in ((A, s), (B_, -s))]; [K.face([(A, *P[i]), (B_, *P[i]), (B_, *P[i + 1]), (A, *P[i + 1])], STONE, (0, 1, 1), ((0, -1, 0), (0, -1, 1), (0, 0, 1))[i - 1]) for i in (1, 2, 3)]
    a = np.array([0, -d - 1.5, 2.0]); c = np.array([0, -2.0, h]); t = c - a; n = np.array([0, -t[2], t[1]]); n /= np.linalg.norm(n); K.box(-x, x, -d - 3, -d - .5, -6, 3, STONE, .5, skip='dlr'); K.box(-x - 6, x + 6, -4, .3, h + 3, h + 6.5, STONE, .5, skip='b')
    for s in (-1, 1):
        e = lambda v, u, k=0.0: a + t * v + n * k + (s * u, 0, 0); K.face([e(0, .25), e(0, x), e(1, x), e(1, .25)], PLANK, t, n, u0=50 * s + 60)
        if l < 2:
            for v in (.12, .78): w_ = v + .09; K.face([e(v, 1.5, .9), e(v, x - 1, .9), e(w_, x - 1, .9), e(w_, 1.5, .9)], PLANK, (1, 0, 0), n); K.face([e(v, 1.5), e(v, x - 1), e(v, x - 1, .9), e(v, 1.5, .9)], PLANK, (1, 0, 0), -t); K.face([e(w_, 1.5), e(w_, x - 1), e(w_, x - 1, .9), e(w_, 1.5, .9)], PLANK, (1, 0, 0), t)
        if l == 0: [K.tube([e(v, x - 1, 1.1), e(v, x * .35, 1.1)], .55, IRON, 5, (True, True)) for v in (.165, .825)]; K.tube([e(.5, 4), e(.5, 4, 2.2), e(.6, 4, 2.2), e(.6, 4)], .45, IRON, 5)


def churn(K, h=25.0, r=6.6):
    """milk churn with its lid"""
    K.lathe([(r * .94, 0), (r, .8), (r, h * .60), (r * .56, h * .78), (r * .56, h * .86), (r * .74, h * .88), (r * .74, h * .97), (r * .2, h), (0, h)], STEEL, 14, grain='x')
    if K.lod == 0: [K.tube([(s * r * .56, 0, h * .84), (s * (r + .6), 0, h * .80), (s * (r + .6), 0, h * .66), (s * r * .98, 0, h * .60)], .42, STEEL, 5) for s in (-1, 1)]; [K.lathe([(r - .4, z), (r + .4, z + .3), (r + .4, z + 1), (r - .4, z + 1.3)], STEEL, 14, sm=False) for z in (2, h * .54)]


def crate(K, w=24.0, d=17.0, h=13.0, bottles=False):
    """slatted crate; bottles: necks standing out of it. Origin on the ground, middle"""
    x, y = w / 2, d / 2
    if K.lod == 2: K.box(-x, x, -y, y, 0, h, WOOD, skip='d'); return
    n = 3; g = h / n; K.face([(-x + 1, -y + 1, h - 2.5 if bottles else 2), (x - 1, -y + 1, h - 2.5 if bottles else 2), (x - 1, y - 1, h - 2.5 if bottles else 2), (-x + 1, y - 1, h - 2.5 if bottles else 2)], f('coal'), out=(0, 0, 1)); K.box(-x + .62, x - .62, -y + .62, y - .62, 0, h - .7, f('coal'), 0, skip='ud')
    zi = h - 2.5 if bottles else 1; [K.face([(a * (x - .64), c * (y - .64), zi if z == 1 else z) for a, c, z in q], f('split'), out=o) for q, o in (([(-1, -1, 1), (1, -1, 1), (1, -1, h - .7), (-1, -1, h - .7)], (0, 1, 0)), ([(-1, 1, 1), (1, 1, 1), (1, 1, h - .7), (-1, 1, h - .7)], (0, -1, 0)), ([(-1, -1, 1), (-1, 1, 1), (-1, 1, h - .7), (-1, -1, h - .7)], (1, 0, 0)), ([(1, -1, 1), (1, 1, 1), (1, 1, h - .7), (1, -1, h - .7)], (-1, 0, 0)))]
    for i in range(n): z = g * i; [K.box(-x, x, s * y - .6 * s, s * y + .2 * s, z + .4 * (i > 0), z + g - .6, f('split'), .2) for s in (-1, 1)]; [K.box(s * x - .6 * s, s * x + .2 * s, -y, y, z + .4 * (i > 0), z + g - .6, f('split'), .2, 'y') for s in (-1, 1)]
    if K.lod == 0: [K.box(p * x - p * 1.8, p * x + p * .5, q * y - q * 1.4, q * y + q * .6, 0, h, WOOD, .25, 'z') for p in (-1, 1) for q in (-1, 1)]
    if bottles and K.lod == 0: [K.at(-x + 3.5 + (w - 7) * i / 4, -y + 3.5 + (d - 7) * j / 2, h - 3).lathe([(1.5, 0), (1.5, 2), (.55, 4.2), (.55, 6), (.7, 6.2), (0, 6.5)], f('lack'), 7) for i in range(5) for j in range(3)]


def planks(K, w=70.0, d=15.0, n=5, h=17.0):
    """boards stacked on bearers; origin on the ground at the wall, middle"""
    t = (h - 3) / n; [K.box(u - 1.6, u + 1.6, -d, -1, -2, 3, WOOD, .3, 'y', skip='d') for u in (-w * .34, w * .34)]
    for i in range(n if K.lod < 2 else 1):
        z = 3 + i * t; k = 2 if K.lod == 0 else 1; [K.box(-w / 2 + float(K.g.uniform(-3, 3)), w / 2 + float(K.g.uniform(-3, 3)), -d + (d - 1) * j / k + .3, -d + (d - 1) * (j + 1) / k - .3, z, z + (t - .5 if K.lod < 2 else h - 3), PLANK, .25) for j in range(k)]


def handcart(K, w=52.0):
    """small ladder cart parked, shafts up; origin on the ground, middle; 30 u deep"""
    l = K.lod; y = 13; K.box(-w / 2, w / 2, -y, y, 15, 17.5, PLANK, .3); [K.at(0, s * (y + 2), 0).at(0, 0, 11.5, pitch=-90).lathe([(0, -.9), (11.5, -.9), (11.5, .9), (0, .9)], WOOD, 16, sm=False) if l else spoked(K.at(0, s * (y + 2.4), 11.5), 11.5) for s in (-1, 1)]
    if l < 2: K.tube([(0, -y - 3, 11.5), (0, y + 3, 11.5)], 1.0, IRON, 6); K.box(-3, 3, -y + 1, y - 1, 11.8, 15, WOOD, .3); [K.box(-w / 2, w / 2, s * y - .7, s * y + .7, z, z + 2.6, WOOD, .3) for s in (-1, 1) for z in (20, 26)]; [K.box(u - .9, u + .9, s * y - 1.2, s * y + 1.2, 16, 29.5, WOOD, .3, 'z') for s in (-1, 1) for u in (-w * .46, -w * .16, w * .16, w * .46)]; [K.tube([(w / 2 - 2, s * 9, 16), (w / 2 + 14, s * 9, 24), (w / 2 + 26, s * 8, 34)], 1.1, WOOD, 6, (True, True)) for s in (-1, 1)]; K.tube([(w / 2 + 25, -10, 33), (w / 2 + 25, 10, 33)], .8, WOOD, 6, (True, True)); K.box(-w * .40 - 1.2, -w * .40 + 1.2, -2, 2, 0, 15, WOOD, .3, 'z')


def spoked(K, r, n=8, m=WOOD):
    """spoked wheel standing in the plane across y, origin at the hub"""
    k = K.at(0, 0, 0, pitch=-90); k.lathe([(r - 2.2, 1.0), (r - 2.2, -1.0), (r, -1.0), (r, 1.0), (r - 2.2, 1.0)], m, 18, sm=False, grain='x'); k.lathe([(r - .7, -1.1), (r + .4, -1.1), (r + .4, 1.1), (r - .7, 1.1)], RUST, 18, sm=False, grain='x'); k.lathe([(0, -2), (2.2, -2), (2.4, 0), (1.8, 2.2), (0, 2.3)], m, 8); [k.tube([(2 * math.cos(a), 2 * math.sin(a), 0), ((r - 2) * math.cos(a), (r - 2) * math.sin(a), 0)], .75, m, 5) for a in [2 * math.pi * i / n for i in range(n)]]


def shelf(K, w=60.0, h=62.0, d=13.0, what='jars'):
    """rough shelf for what a cellar or a shop keeps under a stair: jars, tins, tools' boxes. Origin on the ground at its back, middle"""
    x = w / 2; [K.box(s * x - 1, s * x + 1, -d, 0, 0, h, WOOD, .3, 'z', skip='d') for s in (-1, 1)]
    for z in (6, 24, 42) if h > 55 else (6, 24): K.box(-x + .6, x - .6, -d + .2, 0, z, z + 1.6, PLANK, 0, skip='lrb')
    if K.lod == 0:
        for z in (7.6, 25.6, 43.6) if h > 55 else (7.6, 25.6):
            u = -x + 6
            while u < x - 6: r = float(K.g.uniform(2.4, 3.8)); q = float(K.g.uniform(7, 12)); K.at(u, -d / 2 + float(K.g.uniform(-1.5, 1.5)), z).lathe([(r, 0), (r, q * .7), (r * .7, q * .85), (r * .75, q), (0, q)], f(('porcelain', 'stave', 'rust', 'brass')[int(K.g.integers(4))]), 8, grain='x'); u += r * 2 + float(K.g.uniform(.6, 4))


def bench(K, w=58.0):
    """plank bench on two stone blocks; seat 17.4 u: no higher than a step; origin on the ground at the wall, middle; 17 u deep"""
    [K.box(s * w * .34 - 4, s * w * .34 + 4, -15.5, -2.5, -5, 14.6, STONE, .7, skip='d') for s in (-1, 1)]; [K.box(-w / 2, w / 2, y, y + 7.2, 14.8, 17.4, WOOD, .6) for y in (-16.6, -8.8)]


def step(K, w=52.0, d=13.0, h=6.0):
    """doorstep, worn hollow in the middle; origin on the ground at the wall, middle"""
    x = w / 2; n = 6 if K.lod == 0 else 1; e = .9; z = lambda u: h - 1.0 * math.exp(-(u / (w * .22)) ** 2) if K.lod == 0 else h - .3; U = [-x + e + (w - 2 * e) * i / n for i in range(n + 1)]; s = K.smooth()
    for i in range(n): a, c = U[i], U[i + 1]; K.face([(a, -d + e, z(a)), (c, -d + e, z(c)), (c, .4, z(c)), (a, .4, z(a))], STONE, (1, 0, 0), (0, 0, 1), s); K.face([(a, -d, z(a) - e), (c, -d, z(c) - e), (c, -d + e, z(c)), (a, -d + e, z(a))], STONE, (1, 0, 0), (0, -1, 1)); K.face([(a, -d, -5), (c, -d, -5), (c, -d, z(c) - e), (a, -d, z(a) - e)], STONE, (1, 0, 0), (0, -1, 0))
    for q in (-1, 1): y = -d + e; X, Y = q * x, q * (x - e); K.face([(Y, -d, -5), (X, y, -5), (X, y, h - e), (Y, -d, h - e)], STONE, (0, 0, 1), (q, -1, 0)); K.face([(X, y, -5), (X, .4, -5), (X, .4, h - e), (X, y, h - e)], STONE, (0, 1, 0), (q, 0, 0)); K.face([(X, y, h - e), (X, .4, h - e), (Y, .4, z(Y)), (Y, y, z(Y))], STONE, (0, 1, 0), (q, 0, 1)); K.face([(Y, -d, h - e), (X, y, h - e), (Y, y, z(Y))], STONE, (1, 0, 0), (q, -1, 1))
    for a, c in [*zip(U, U[1:]), (-x, U[0]), (U[-1], x)]: K.face([(a, .4, -5), (c, .4, -5), (c, .4, h - e if c == x else z(c)), (a, .4, h - e if a == -x else z(a))], STONE, (1, 0, 0), (0, 1, 0))      # seen from inside the house, over the edge of the floor


up_ = lambda fn, z, *a, **k: (lambda K: fn(K.at(0, 0, z), *a, **k))
ALL = dict(pipe=lambda K: pipe(K, [(180, 0), (100, 0), (96, 2.5), (0, 2.5)], (3, -14, 190)), hopper=lambda K: (pipe(K, [(180, 0), (0, 0)], 'hopper', 'barrel'), barrel(K.at(0, -14, 0))), tap=up_(tap, 32), cellar=up_(cellar, 4), cellarb=up_(cellar, 4, face='cellar1', bags=2), well=well, flap=flap, heap=heap,
           vents=up_(vents, 8), guard=guard, scraper=scraper, patch=lambda K: patch(K, 60, 40), buttress=buttress, lamp0=up_(lamp, 30, 0), lamp1=up_(lamp, 30, 1), lamp2=up_(lamp, 30, 2), plate=up_(sign_flat, 30, 'ad_coffee', 34, 23), hang=up_(sign_hang, 40, 'sign_inn'), letter=up_(letter, 40), bell=up_(bell, 40), number=up_(number, 40, 14), board=up_(board, 40), porch=up_(porch, 60), anchor=up_(anchor, 20, 1),
           meter=up_(meter, 40), insul=up_(insulators, 30), wbox=up_(window_box, 20), stove=up_(stovepipe, 10), awning=up_(awning, 60), ladder=up_(ladder, 40), hoist=up_(hoist, 60), wheel=cartwheel, oriel=up_(oriel, 50), breast=lambda K: breast(K, 150), logs=logs, wedge=lambda K: logs(K, 90, 24, 80, 3, False, False, lambda u: 10 + (u + 45) * .75), leanto=leanto, bulkhead=bulkhead, churn=churn, sack=sack, crate=lambda K: crate(K, bottles=True),
           planks=planks, cart=handcart, shelf=shelf, bench=bench, step=step)
