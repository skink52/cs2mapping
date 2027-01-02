"""ground_mesh.py: the terrain of mg_coldfront as one tight sheet: grid cells outside, own strips on roads and rails, all edges shared.

  s = Sheet(C, height)            height(X, Y) = the design height plus what ground_far adds beyond the play line; also sets C.T
  s.area(poly, cls, frame)        a place with its own floor (yard, field plot): its outline is cut into the grid cells
  s.road(line, cols, cls, ...)    a strip mesh along a line; later roads lie over earlier ones, roads over areas
  s.build(look)                   -> writes one mesh a 512 tile. look = ground_look.Look: material, texture direction and vertex paint of each piece

Every piece is a flat polygon in plan. Where two pieces meet, each gets the other's corners (mend), so there are no T-joints, no gaps and no second surface under a road.
Height of every corner = the terrain mesh (C.surf), so what stands on C.surf stands on the ground. Numbers here are in units. AI-generated (Claude) for skink52."""
import math
import numpy as np
import vmaplib, vmesh, vmapgen as G
import ctx as X
import shapes as S

TILE, FINE, WALK = 512, 32, 64                           # terrain tile, small cell, largest cell inside the play line
CLOSE, NEAR_WAY = 16, 400.0                              # cells where a bank is looked at from close by (Sheet(fine=...)); how near a way of men or tanks the cells are FINE
TOL_IN, TOL_OUT = 1.5, 6.0                               # how far the sheet may lie off the design height before a tile gets a finer grid
BIN, LEAST, NEAR = 256.0, 0.004, 0.12                     # NEAR: corners closer than this are one


def split(p, hole):
    """convex polygon against a convex counter-clockwise one -> (pieces outside, piece inside or None)"""
    out, cur = [], p
    for i in range(len(hole)):
        a, b = hole[i - 1], hole[i]; o = S.clip(cur, a, b, -1)
        if S.alive(o, LEAST): out.append(o)
        cur = S.clip(cur, a, b, 1)
        if not S.alive(cur, LEAST): return [p], None
    return out, cur


def simple(k):
    """a loop that touches itself (thin places closed by the merging of corners) as loops that do not"""
    out, st = [], []
    for v in k:
        if v in st: i = st.index(v); out.append(st[i:]); st = st[:i]
        st.append(v)
    return out + [st]


class Bins:
    """items by bounding box"""
    def __init__(self): self.h, self.items = {}, []

    def put(self, b, item):
        k = len(self.items); self.items.append((b, item))
        for i in range(int(b[0] // BIN), int(b[2] // BIN) + 1):
            for j in range(int(b[1] // BIN), int(b[3] // BIN) + 1): self.h.setdefault((i, j), []).append(k)

    def near(self, b):
        ks = {k for i in range(int(b[0] // BIN), int(b[2] // BIN) + 1) for j in range(int(b[1] // BIN), int(b[3] // BIN) + 1) for k in self.h.get((i, j), ())}
        return [self.items[k][1] for k in sorted(ks) for q in [self.items[k][0]] if q[0] < b[2] and q[2] > b[0] and q[1] < b[3] and q[3] > b[1]]


class Piece:
    __slots__ = ('p', 'cls', 'fr', 'z')
    def __init__(self, p, cls, fr=None, z=None): self.p, self.cls, self.fr, self.z = p, cls, fr, z


class Strip:
    """texture frame and cross section of one quad of a road: s along, t to the left, both without a jump from quad to quad"""
    def __init__(self, a, b, na, nb, sa, sb, road): self.a, self.b, self.na, self.nb, self.sa, self.sb, self.road = a, b, na, nb, sa, sb, road

    def st(self, q):
        (ax, ay), (bx, by) = self.a, self.b; L = math.dist(self.a, self.b); ux, uy = (bx - ax) / L, (by - ay) / L
        def off(c, n): m = -n[1], n[0]; return (q[0] - c[0]) * m[0] + (q[1] - c[1]) * m[1]                    # distance from the joint line through c along n
        da, db = abs(off(self.a, self.na)), abs(off(self.b, self.nb)); f = da / (da + db) if da + db > 1e-9 else 0.0
        return self.sa + (self.sb - self.sa) * f, -(q[0] - ax) * uy + (q[1] - ay) * ux


class Sheet:
    def __init__(self, C, height, fine=()):
        self.C, self.height, self.fine = C, height, list(fine); self.areas, self.roads, self.n, self.over = [], [], {}, []; C.T = self.grid(); C._tiles.clear()

    # ------------------------------------------------ the grid
    def grid(self):
        """cell size of each tile: the coarsest that keeps to the design height; finer where a hole is cut or something asks for it"""
        C = self.C; x0, y0, _, x1, y1, _ = C.shell; hb = [S.bounds(h) for h in C.holes]; bd = C.d['boundary']; ways = [np.array([k[:2] for k in q['line']], float) for q in C.d['roads'] + C.d['tank_routes'] + C.d['foot_routes']]
        def res(cx, cy):
            a, b, c, d = cx - TILE / 2, cy - TILE / 2, cx + TILE / 2, cy + TILE / 2
            if any(S.touch(f, [(a, b), (c, b), (c, d), (a, d)]) for f in self.fine): return CLOSE
            if any(h[0] < c + 40 and h[2] > a - 40 and h[1] < d + 40 and h[3] > b - 40 for h in hb): return FINE
            play = any(S.inside(x, y, bd) for x in np.linspace(a, c, 5) for y in np.linspace(b, d, 5)); u = np.arange(a + 8, c, 16.0); XX, Y = np.meshgrid(u, u - a + b, indexing='ij')
            Z = self.height(XX, Y); 
            if play:
                g = np.arange(a + 16, c, 32.0); U, W = np.meshgrid(g, g - a + b, indexing='ij'); m = C.core.inside(U, W, np.array(bd, float))
                if m.any() and min(float(C.core.line_dist(U[m], W[m], w)[0].min()) for w in ways) < NEAR_WAY: return FINE       # snow line and shading follow the ground, not the grid
            for r in ((WALK,) if play else (128, 64)):
                g = np.arange(a, c + 1, r); GZ = self.height(*np.meshgrid(g, g - a + b, indexing='ij')); i, j = ((XX - a) // r).astype(int), ((Y - b) // r).astype(int)
                p, q = (XX - a) / r - i, (Y - b) / r - j
                E = GZ[i, j] * (1 - p) * (1 - q) + GZ[i + 1, j] * p * (1 - q) + GZ[i, j + 1] * (1 - p) * q + GZ[i + 1, j + 1] * p * q
                if np.abs(E - Z).max() < (TOL_IN if play else TOL_OUT): return r
            return FINE if play else 64
        return G.Terrain(self.height, x0, y0, x1, y1, tile=TILE, res=res)

    # ------------------------------------------------ what lies on it
    def area(self, poly, cls, frame=None):
        for p in S.convex_parts(poly): self.areas.append((p, cls, frame))

    def road(self, line, cols, cls, step=96.0, bars=(), sink=None, tag='', closed=False):
        """cols = offsets of the strip lines from the middle, right to left; cls = class name or function (s, t) -> class; bars = convex polygons the road leaves out (a bridge);
        sink = function (point, t) -> depth under the ground (ditch); 0 on its outline and where another line crosses"""
        ln = [(float(q[0]), float(q[1])) for q in line]; q = S.cum(ln); st = S.stations(ln, 0, q[-1], step); pts = [S.at_s(ln, s, q) for s in st]; n = len(pts)
        def u(a, b): d = math.dist(a, b); return (b[0] - a[0]) / d, (b[1] - a[1]) / d
        nrm = []
        for i in range(n):
            if closed and i in (0, n - 1): d0, d1 = u(pts[-2], pts[-1]), u(pts[0], pts[1])
            else: d0 = u(pts[i - 1], pts[i]) if i else u(pts[0], pts[1]); d1 = u(pts[i], pts[i + 1]) if i < n - 1 else d0
            v = (-(d0[1] + d1[1]), d0[0] + d1[0]); k = 2.0 / max(0.5, v[0] ** 2 + v[1] ** 2); nrm.append((v[0] * k, v[1] * k))
        unit = [(a / math.hypot(a, b), b / math.hypot(a, b)) for a, b in nrm]; r = dict(quads=[], outline=[], cls=cls, tag=tag, line=ln, half=max(abs(cols[0]), abs(cols[-1])), sink=sink)
        for i in range(n - 1):
            fr = Strip(pts[i], pts[i + 1], unit[i], unit[i + 1], st[i], st[i + 1], r)
            def at(k, t): return pts[k][0] + nrm[k][0] * t, pts[k][1] + nrm[k][1] * t
            def free(p):
                for h in bars: p = [w for q in p for w in split(q, h)[0]]
                return p
            r['outline'] += [(i, q) for q in free([S.ccw([at(i, cols[0]), at(i + 1, cols[0]), at(i + 1, cols[-1]), at(i, cols[-1])])])]
            for a, b in zip(cols, cols[1:]): r['quads'] += [(q, fr, (st[i] + st[i + 1]) / 2, (a + b) / 2, i) for q in free([S.ccw([at(i, a), at(i + 1, a), at(i + 1, b), at(i, b)])])]
        self.roads.append(r); return r

    # ------------------------------------------------ cutting
    def pieces(self):
        C = self.C; B, A = Bins(), Bins(); k = 0
        for r_i, r in enumerate(self.roads):
            for i, p in r['outline']: B.put(S.bounds(p), (r_i, p, i))
        for h in C.holes: B.put(S.bounds(h), (len(self.roads), S.ccw(h), 0))
        for p, cls, fr in self.areas: A.put(S.bounds(p), (k, p, cls, fr)); k += 1
        houses = Bins(); out = []
        for b in C.d['buildings']: p = S.ccw(C.core.poly_of(b)); houses.put(S.bounds(p), p)
        for (tx, ty), r in C.T.tiles.items():
            tb = (tx, ty, tx + TILE, ty + TILE); tr, ta, th = B.near(tb), A.near(tb), houses.near(tb); rb, ab = [S.bounds(q[1]) for q in tr], [S.bounds(q[1]) for q in ta]
            for i in range(TILE // r):
                for j in range(TILE // r):
                    x, y = float(tx + i * r), float(ty + j * r); cell = [(x, y), (x + r, y), (x + r, y + r), (x, y + r)]
                    if any(all(S.inside(*c, p) and S.edge_dist(*c, p) > 4 for c in cell) for p in th): continue              # nobody sees the ground under a house
                    todo = [Piece(cell, 'auto')]
                    for (_, p, cls, fr), b in zip(ta, ab):
                        if not (b[0] < x + r and b[2] > x and b[1] < y + r and b[3] > y): continue
                        new = []
                        for q in todo:
                            o, i_ = split(q.p, p); new += [Piece(w, q.cls, q.fr) for w in o]
                            if i_: new.append(Piece(i_, cls, fr))
                        todo = new
                    for (_, p, _i), b in zip(tr, rb):
                        if b[0] < x + r and b[2] > x and b[1] < y + r and b[3] > y: todo = [Piece(w, q.cls, q.fr) for q in todo for w in split(q.p, p)[0]]
                    out += todo
        x0, y0, _, x1, y1, _ = C.shell; box = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        for r_i, r in enumerate(self.roads):
            for p, fr, s, t, i in r['quads']:
                for a, b in zip(box, box[1:] + box[:1]): p = S.clip(p, a, b)
                if not S.alive(p, LEAST): continue
                over = [q for q in B.near(S.bounds(p)) if q[0] > r_i or q[0] == r_i and q[2] < i]; todo = [p]                  # a sharp bend lies over itself
                for _, h, _i in over: todo = [w for q in todo for w in split(q, h)[0]]
                cls = r['cls'](s, t) if callable(r['cls']) else r['cls']; out += [Piece(q, cls, fr) for q in todo]
        return out

    def mend(self, P):
        """one number for each corner of the plan, and every corner that lies on somebody's edge becomes a corner of his too"""
        C = self.C; x0, y0, _, x1, y1, _ = C.shell; ids, V, loops = {}, [], []; H = {}
        def vid(q):
            x, y = min(max(q[0], x0), x1), min(max(q[1], y0), y1); a, b = round(x * 8), round(y * 8)
            for k in ((a + i, b + j) for i in (0, -1, 1) for j in (0, -1, 1)):
                if k in ids and math.dist(V[ids[k]], (x, y)) < NEAR: return ids[k]
            ids[(a, b)] = len(V); V.append((x, y)); H.setdefault((int(x // 32), int(y // 32)), []).append(len(V) - 1); return len(V) - 1
        for q in P:
            k = [vid(c) for c in q.p]; loops.append([a for i, a in enumerate(k) if a != k[i - 1]])
        added = 0
        for n, k in enumerate(loops):
            new = []
            for i in range(len(k)):
                a, b = k[i - 1], k[i]; (ax, ay), (bx, by) = V[a], V[b]; L = math.hypot(bx - ax, by - ay); new.append(a)
                if L < 0.1: continue
                ux, uy = (bx - ax) / L, (by - ay) / L; on = set(); ts = {0.0, 1.0}                    # the 32 u boxes the edge runs through
                for p, d in ((ax, bx - ax), (ay, by - ay)):
                    if abs(d) > 1e-6: ts |= {(g * 32.0 - p) / d for g in range(int(math.floor(min(p, p + d) / 32)) + 1, int(math.floor(max(p, p + d) / 32)) + 1)}
                ts = sorted(ts); mid = [(u + w) / 2 for u, w in zip(ts, ts[1:])]
                for c in {(int((ax + (bx - ax) * t + e) // 32), int((ay + (by - ay) * t + g) // 32)) for t in mid + ts for e in (-NEAR, NEAR) for g in (-NEAR, NEAR)}:
                    for v in H.get(c, ()):
                        if v == a or v == b: continue
                        dx, dy = V[v][0] - ax, V[v][1] - ay; s = dx * ux + dy * uy
                        if NEAR < s < L - NEAR and abs(dy * ux - dx * uy) < NEAR: on.add((s, v))
                for s, v in sorted(on): new.append(v); added += 1
            loops[n] = new
        keep, lost = [], 0
        for q, k in zip(P, loops):
            for c in simple(k):
                if len(c) >= 3 and S.area([V[i] for i in c]) > 1e-3: keep.append((Piece(q.p, q.cls, q.fr), c))
                else: lost += 1
        used, bad = {}, 0
        for q, k in sorted(keep, key=lambda w: -S.area([V[i] for i in w[1]])):               # where two still lie over each other the smaller one goes
            e = [(k[i - 1], k[i]) for i in range(len(k))]
            if any(c in used for c in e): q.cls = None; bad += 1; self.over.append((q.p, [V[i] for i in k])); continue
            used.update(dict.fromkeys(e, q))
        keep = [w for w in keep if w[0].cls is not None]
        self.n.update(overlaps=sum(S.area(c) > 1 for _, c in self.over), corners=len(V), mended=added, dropped=lost); return V, keep

    # ------------------------------------------------ writing
    def draft(self, look):
        """the sheet as it would be now, nothing written: corners and pieces with their class (ground_seam.py looks for borders in it)"""
        V, keep = self.mend(self.pieces()); look.choose(V, None, keep); self.n, self.over = {}, []; return V, keep

    def build(self, look):
        import ground_seam as SM, ground2 as G2
        C = self.C; P_ = self.pieces(); V, keep = self.mend(G2.cut(C, P_, look) if G2.IN else P_); Z = [C.surf(min(max(x, C.shell[0]), C.shell[3] - 1e-6), min(max(y, C.shell[1]), C.shell[4] - 1e-6)) for x, y in V]; self.V, self.Z = V, Z
        deep, level = {}, set()                                             # one depth for each corner; none where the ditch meets anything else
        for q, k in keep:
            f = q.fr.road['sink'] if isinstance(q.fr, Strip) else None
            if f: deep.update({i: f(V[i], q.fr.st(V[i])[1]) for i in k if i not in deep})
            else: level.update(k)
        for i in level & set(deep): deep[i] = 0.0
        up = G2.normals(C, V, keep) if G2.IN else C.T.normals
        if G2.IN: deep.update({i: -z for i, z in G2.lift(C, V, keep).items()})
        look.choose(V, Z, keep); tiles = {}; self.deep = deep; self.kept = keep
        bd = C.d['boundary']; far = {t for t in C.T.tiles if all(not S.inside(t[0] + i * TILE / 2, t[1] + j * TILE / 2, bd) for i in range(3) for j in range(3)) and S.edge_dist(t[0] + TILE / 2, t[1] + TILE / 2, bd) > 420}
        for q, k in keep: c = S.centre([V[i] for i in k]); t = (int(c[0] // TILE) * TILE, int(c[1] // TILE) * TILE); tiles.setdefault(tuple(int(a // 1024) * 1024 for a in t) + (1,) if t in far else t, []).append((q, k))      # land behind the fence: one mesh for four tiles
        flat = [(q, [V[i] for i in k]) for q, k in keep]; row = np.cumsum([0] + [len(k) for _, k in keep]); at = {id(q): i for i, (q, _) in enumerate(keep)}; B, T = look.paint(flat); W = look.share
        if look.snow: a, b, W = SM.join(C, look, V, keep, B, T, W); self.n.update(shared=a, edges=b)
        B, T = B.round(3), T.round(3); look.keep_(flat, B, T); self.B, self.T_, self.W, self.row = B, T, W, row; faces = tris = 0
        for t in sorted(tiles):
            ids, v, f, m, uv, pa = {}, [], [], [], [], []; rows = []
            for q, k in tiles[t]:
                loop = []
                for i in k:
                    if i not in ids: ids[i] = len(v); v.append((round(V[i][0], 5), round(V[i][1], 5), round(Z[i] - deep.get(i, 0.0), 5)))
                    loop.append(ids[i])
                f.append(loop); m.append(q.cls); uv.append([look.uv(q, V[i]) for i in k]); i_ = at[id(q)]; rows.extend(range(row[i_], row[i_ + 1]))
            faces += len(f); tris += sum(len(k) - 2 for k in f); rows = np.array(rows); n = np.cumsum([0] + [len(k) for k in f]); hard = [q.z == 'seam' and q.fr.p.hard for q, _ in tiles[t]]; far_ = 'far' if len(t) > 2 else ''
            for h, name in ((False, 'ground/%s%d,%d'), (True, 'ground/stones/%s%d,%d')):          # kerbs and edge courses of seams.py are a mesh of their own, with the normals of stones
                k = [i for i, e in enumerate(hard) if e == h]
                if k: r = rows[np.concatenate([np.arange(n[i], n[i + 1]) for i in k])]; used = sorted({a for i in k for a in f[i]}); to = {a: b for b, a in enumerate(used)}; write(C, [v[a] for a in used], [[to[a] for a in f[i]] for i in k], [m[i] for i in k], [uv[i] for i in k], (B[r], T[r]), name % (far_, *t[:2]), None if h else up, smooth=40.0 if h else None)
        self.n.update(faces=faces, triangles=tris, tiles=len(tiles)); return self.n


def three(P):
    """vmesh._best_three without numpy for each triple (same rule: the largest triangle); half of the writing time of 38,000 faces went there"""
    n = len(P)
    if n > 16: return SLOW(P)
    P = [tuple(map(float, p)) for p in P]; best, pick = -1.0, (0, 1, 2)
    for i in range(n - 2):
        ax, ay, az = P[i]
        for j in range(i + 1, n - 1):
            x, y, z = P[j][0] - ax, P[j][1] - ay, P[j][2] - az
            for k in range(j + 1, n):
                u, v, w = P[k][0] - ax, P[k][1] - ay, P[k][2] - az; q = (y * w - z * v) ** 2 + (z * u - x * w) ** 2 + (x * v - y * u) ** 2
                if q > best: best, pick = q, (i, j, k)
    return pick


SLOW = vmesh._best_three


def write(C, v, f, cls, uv, paint, key, vnormal=None, layer='world', smooth=None):
    """C.mesh with texture coordinates and vertex paint for each face corner. cls = material keys; paint = (blend, tint) lists of one row a face corner, in the order of f"""
    w = {k: C.mat(k)[0] for k in sorted(set(cls))}; mats = [w[k] for k in cls]; vmesh._best_three = three
    try: el = vmesh.polymesh_open(v, f, mats, uvs=uv, vnormal=vnormal, smooth=smooth)
    finally: vmesh._best_three = SLOW
    if paint is not None and C.look != 'grey':
        dest, face = np.array(el.get('edgeVertexIndices')), np.array(el.get('edgeFaceIndices')); pos = [tuple(q) for q in next(s for s in el.get('vertexData').get('streams')
            if s.get('semanticName') == 'position').get('data')]; row, r = {}, 0
        for i, loop in enumerate(f):
            for a in loop: row[(i,) + tuple(round(float(c), 4) for c in v[a])] = r; r += 1
        idx = np.array([row[(int(b),) + tuple(round(float(c), 4) for c in pos[a])] if b >= 0 else -1 for a, b in zip(dest, face)]); st = el.get('faceVertexData').get('streams')
        for name, A in (('VertexPaintTintColor', paint[1]), ('VertexPaintBlendParams', paint[0])):
            q = np.zeros((len(idx), 4)); q[idx >= 0] = np.asarray(A)[idx[idx >= 0]]; st.append(vmesh.paint_stream(name, [tuple(round(float(c), 4) for c in z) for z in q]))
    C._count('mesh/' + layer); C._count('faces/' + layer, len(f)); return vmesh.mesh_node(el, X.GROUP, key=C.key(key), **X.LAYERS[layer])
