"""town_rooms.py: what makes a room a room. Every place men can enter gets a job (tap room, bakery, surgery, customs hall, stable ...), walls of its own and the things that belong there.

  furnish(C)     after the town stands, before town_lamps.light(C): lamps hang where nothing is in the way
What a room gets: a lining of its walls (dado, paper or paint, skirting), sometimes lino, furniture from the game's own props (room_sets.py; bounds read from data/stock_prop_facts.jsonl),
our own models for what the game has not (tools/make_props_in.py: beds, bunks, wardrobe, tile stove, counter, filled shelves, trunk, switchboard ...; without --own plain blocks), a few plain things made here (loom, vat, manger), papers from notices.py and framed pictures from prints.py.
Rules, all checked here for every piece: inside its half of the house; off everything the design keeps free; 42 u from doors; not before a window; not on the stair or beside a stair hole; and a man
(lane of 40 u, of 80 u where the empty room has one) still gets from every door, stair and window to every other one, with no new dead corner. <out>/rooms.json says what each room got. A piece without a place is left out.
Seen in pictures drawn offline, not in CS2. AI-generated (Claude) for skink52."""
import json, math, os
import numpy as np
from scipy import ndimage
import ctx as X, shapes as S, vmesh, notices, prints
import props_in, town_parts as T

THIN = .8                                                # thickness of a lining
CELL, LANE, WIDE, BODY = 6.0, 20.0, 37.0, 16.0                       # u of the grid men are walked on, half the width of a lane, half of the wide lane (80 u less what the grid cannot tell), half a man
X.MATS.update({'wp_crown': ('materials/cbble/wallpaper/wallpaper_1.vmat', 96, 'wall'), 'wp_ring': ('materials/wallpaper/hr_italy_wallpaper_01_clean.vmat', 72, 'wall'),
    'wp_tulip': ('materials/de_inferno/wallpaper/inferno_wallpaper_01.vmat', 128, 'wall'), 'wp_torn': ('materials/de_inferno/wallpaper/inferno_wallpaper_02.vmat', 128, 'wall'),
    'tiles_w': ('materials/de_inferno/tile/interno_tile_wall_01.vmat', 56, 'wall'), 'tiles_o': ('materials/de_overpass/tile/tile_wall_1a.vmat', 128, 'wall'),
    'lino_c': ('materials/de_cache/floor/ch2_floor_vinyl_checker_01.vmat', 128, 'floor'), 'lino_g': ('materials/shared_base/tile/floor_tile_vinyl_001.vmat', 128, 'floor'),
    'quarry': ('materials/cs_italy/ground/tile_floor_diamond_1.vmat', 96, 'floor')})
OWN_MATS = ('wp_crown', 'wp_ring', 'wp_tulip', 'wp_torn', 'tiles_w', 'tiles_o', 'lino_c', 'lino_g', 'quarry')


def pdist(p, x, y):
    """distance of many points to a polygon, 0 inside"""
    d, n, f = np.full(np.shape(x), 1e9), len(p), np.zeros(np.shape(x), bool)
    for k in range(n):
        (ax, ay), (bx, by) = p[k - 1], p[k]; ux, uy = bx - ax, by - ay; t = np.clip(((x - ax) * ux + (y - ay) * uy) / max(1e-9, ux * ux + uy * uy), 0, 1)
        d = np.minimum(d, np.hypot(x - ax - t * ux, y - ay - t * uy))
        if ay != by: f ^= ((ay > y) != (by > y)) & (x < (bx - ax) * (y - ay) / (by - ay) + ax)
    return np.where(f, 0.0, d)


# ---------------------------------------------------------------- where men walk
class Walk:
    """where a man can stand on this floor, and whether he still gets from every door, stair and window to every other"""

    def __init__(self, C, q, z, holes, points):
        x0, y0, x1, y1 = S.bounds(q); self.x, self.y = np.meshgrid(np.arange(x0 + 4, x1, CELL), np.arange(y0 + 4, y1, CELL), indexing='ij'); poly = [(float(a), float(b)) for a, b in q]
        inn = pdist(poly, self.x, self.y) <= 0; self.d = np.where(inn, 400.0, 0.0)
        for k in range(len(poly)): self.d = np.minimum(self.d, np.where(inn, pdist([poly[k - 1], poly[k]], self.x, self.y), 0))
        for k in C._near(C._hash, S.bounds(q)):
            p, a, b, _, _ = C.solids[k]
            if a < z + 70 and b > z + 18: self.d = np.minimum(self.d, pdist(p, self.x, self.y))
        for h in holes: self.d = np.minimum(self.d, pdist(h, self.x, self.y))
        self.points, self.lost = [], []; f = self.label(self.d, BODY)
        for tag, (x, y) in points:                       # the nearest free cell stands for the point
            e = np.where(f > 0, np.hypot(self.x - x, self.y - y), 1e9); k = np.unravel_index(int(e.argmin()), e.shape); (self.points if e[k] < (100 if tag == 'stair' else 46) else self.lost).append((tag, k))
        self.now = self.state(self.d)

    def label(self, d, r): return ndimage.label(d >= r)[0]

    def state(self, d):
        """(pairs of points joined by a lane, pairs a man can squeeze between, cells free but cut off, points still free)"""
        L, B = self.label(d, LANE), self.label(d, BODY); P = self.points; own = []
        for _, (a, b) in P: w = L[max(0, a - 4):a + 5, max(0, b - 4):b + 5]; own.append({int(v) for v in np.unique(w) if v})      # beside a door the lane begins up to 26 u away
        lane = {(i, j) for i in range(len(P)) for j in range(i + 1, len(P)) if own[i] & own[j] and 'window' not in (P[i][0], P[j][0])}; at = [{int(v) for v in np.unique(B[max(0, a - 2):a + 3, max(0, b - 2):b + 3]) if v} for _, (a, b) in P]
        tight = {(i, j) for i in range(len(P)) for j in range(i + 1, len(P)) if at[i] & at[j]}; main = sorted(set().union(*at))
        W = self.label(d, WIDE); far = [{int(v) for v in np.unique(W[max(0, a - 6):a + 7, max(0, b - 6):b + 7]) if v} for _, (a, b) in P]      # the 80 u lane of a room: where there is one between two ways, it stays
        wide = {(i, j) for i, j in lane if far[i] & far[j]}; return lane, tight, int(((B > 0) & ~np.isin(B, main)).sum()), {i for i, v in enumerate(at) if v}, wide

    def tried(self, polys):
        """(distances, state) with these pieces in, or None when somebody is cut off"""
        d = self.d
        for p in polys: d = np.minimum(d, pdist(p, self.x, self.y))
        s = self.state(d); return (d, s) if self.now[0] <= s[0] and self.now[1] <= s[1] and s[2] <= self.now[2] + 2 and self.now[3] <= s[3] and self.now[4] <= s[4] else None


# ---------------------------------------------------------------- one place, one room, one floor
class Spot:
    """a place for one set: x along the wall from its middle, d away from the wall, z over the floor"""

    def __init__(self, R, sd, s, flip=False): self.R, self.sd, self.s, self.g = R, sd, s, -1 if flip else 1; self.yaw = math.degrees(math.atan2(sd.n[1], sd.n[0]))

    def xy(self, x, d): return self.sd.at(self.s + x * self.g, d)

    def area(self, x0, x1, d0, d1): a, b = sorted((x0 * self.g, x1 * self.g)); return self.sd.solid(self.s + a, self.s + b, d0, d1)

    def box(self, x0, x1, d0, d1, z0, z1, mat, skip='', layer='trim', top=None):
        a, b = sorted((x0 * self.g, x1 * self.g)); self.R.K.add(layer, self.sd.box(self.s + a, self.s + b, d0, d1, z0, z1, mat, skip, top=top))

    def round(self, x, d, r, z0, z1, mat, n=10, top=None, layer='trim', r1=None):
        c = self.xy(x, d); z = self.R.z; a, b = [[(*p, z + h) for p in S.ngon(c, q, n)] for q, h in ((r, z0), (r if r1 is None else r1, z1))]; self.R.K.add(layer, T.loft([a, b], [mat] * n, (mat, top or mat)))

    def prop(self, name, x, d, z=0.0, turn=0.0, solid=False, scale=1.0, tilt=(0.0, 0.0), small=None, tint=None, skin=None):
        """a stock prop: the middle of its footprint at x, d and its underside at z. turn = degrees away from looking into the room"""
        import room_sets as Q
        R = self.R; lo, hi, tris = Q.facts()[name]; path, front = Q.PROPS[name]; yaw = (self.yaw + turn - front) % 360; a = math.radians(yaw); mx, my = (lo[0] + hi[0]) / 2 * scale, (lo[1] + hi[1]) / 2 * scale; low = lo[2] * scale
        if tilt != (0.0, 0.0):                           # laid down or on its side: the box of the turned model
            p, q = [math.radians(v) for v in tilt]; T_ = np.array(((math.cos(p), 0, math.sin(p)), (0, 1, 0), (-math.sin(p), 0, math.cos(p)))) @ np.array(((1, 0, 0), (0, math.cos(q), -math.sin(q)), (0, math.sin(q), math.cos(q))))
            e = np.array([T_ @ ((lo, hi)[i][0], (lo, hi)[j][1], (lo, hi)[k][2]) for i in (0, 1) for j in (0, 1) for k in (0, 1)]) * scale; mx, my, low = float(e[:, 0].min() + e[:, 0].max()) / 2, float(e[:, 1].min() + e[:, 1].max()) / 2, float(e[:, 2].min())
        x, y = self.xy(x, d); at = (x - mx * math.cos(a) + my * math.sin(a), y - mx * math.sin(a) - my * math.cos(a), R.z + z - low); small = max(hi[k] - lo[k] for k in range(3)) * scale < 34 if small is None else small
        kw = dict(rendercolor=tint) if tint else {}      # no fade: DESIGN 13, a prop with one is drawn on its own
        e = R.C.prop('models/%s.vmdl' % path, at, yaw, scale, 'room/%s/%s' % (R.key, name), '6' if solid else '0', tilt=tilt, disableshadows='1' if small else '0', **kw)
        if skin and e is not None: e.get('entity_properties').attr('skin')[2] = skin
        R.C._count('room/props'); R.C._count('room/prop triangles', tris); R.have.append(name)


class Room:
    """one half of one floor. walls = [(side that looks into the room, [(s, width, low, high, kind)])]"""

    def __init__(self, F, key, half):
        self.F, self.C, self.K, self.z, self.key, self.half, self.walls = F, F.C, F.K, F.z, key, half, F.walls; self.have, self.sets, self.missing, self.on, self.r, self.rail = [], [], [], [], F.C.rng('town/rooms/' + key), 0
        self.runs = [self.stretch(sd) for sd, _ in self.walls]; self.inner = S.grow(half, -.9); self.along = max((s for s, _ in self.walls), key=lambda s: s.L).u

    def stretch(self, sd):
        """the part of a wall that belongs to this half"""
        n = max(2, int(sd.L)); ok = [k * sd.L / n for k in range(n + 1) if S.inside(*sd.at(k * sd.L / n, 3.0), self.half)]; return (ok[0], ok[-1]) if len(ok) > 8 else None

    # -------------------------------- placing
    def free(self, whole, h, low=False, foot=44.0):
        """None when a piece may stand here, else why not"""
        F, C = self.F, self.C
        if not all(S.inside(*c, self.inner) for c in whole): return 'wall'
        for k in C._near(C._khash, S.bounds(whole)):     # upstairs only what is kept free for a guest or an oven counts: the rest is meant for the ground
            p, tag = C.keep[k]
            if tag.startswith('stair ') or tag == 'door ' + F.id or (F.upper or F.deep) and not tag.startswith(('free corner', 'oven')): continue      # meant for things outside; inside the lines below look after doors and stairs
            if S.touch(whole, S.grow(p, -12) if tag == 'walk' else p): return 'kept free: ' + tag
        if any(S.touch(whole, q) for q in F.used) or C.hits(S.grow(whole, 1), F.z + 1, F.z + max(h, 72)): return 'taken'
        if any(S.touch(q, whole) for q in F.doors): return 'door'
        if any(S.dist(*c, whole) < foot for c in F.steps): return 'foot of the stair'
        if any(S.touch(S.grow(w, 7), whole) for w in F.holes): return 'stair hole'
        return 'window' if not low and any(S.touch(q, whole) for q in F.shots) else None

    def put(self, name, tries=400, near=None):
        """one set at the best of the places along the walls or in the room; True when it stands"""
        from room_sets import SETS
        for n in name if isinstance(name, tuple) else (name,):
            w, d, h, build, *o = SETS[n]; o = o[0] if o else {}; best = []; mid = o.get('mid'); g = 0.0 if mid else self.F.gap
            if mid:                                      # free in the room, square to the house, far from the walls
                x0, y0, x1, y1 = S.bounds(self.half); u0 = self.along
                for x in np.arange(x0 + d / 2, x1 - d / 2, 12.0):
                    for y in np.arange(y0 + d / 2, y1 - d / 2, 12.0):
                        c = (float(x), float(y))
                        if not S.inside(*c, self.half): continue
                        for u in (u0, (-u0[1], u0[0])): best.append((-min(60.0, S.edge_dist(*c, self.half)) + self.r.random() * 14, self.square(c, u, w, d), w / 2, False, None))
            else:                                        # corners first
                for k, (sd, _) in enumerate(self.walls):
                    if not self.runs[k]: continue
                    a, b = self.runs[k][0] + w / 2 + 1.5, self.runs[k][1] - w / 2 - 1.5
                    dark = 90 if self.F.upper and n in ('bed', 'cot', 'cot_s') and any(o[4] == 'open' for o in self.walls[k][1]) else 0      # nobody sleeps under a window that is shot at
                    for s in np.arange(a, b + .1, 6.0) if b > a else (): end = dark + (min(s - a, b - s) if near is None else 3 * math.dist(sd.at(float(s), 30), near)); best.append((end + self.r.random() * 34, sd, float(s), self.r.random() < .5, k))
            best.sort(key=lambda q: q[0]); parts = o.get('parts', [(-w / 2, w / 2, 0, d, h)])
            for _, sd, s, flip, k in best[:tries]:
                P = Spot(self, sd, s, flip); whole = P.area(-w / 2, w / 2, g, g + d)
                if self.free(whole, h, o.get('low'), o.get('foot', 44.0)): continue
                sol = [(P.area(x0, x1, g + d0, g + d1), hh) for x0, x1, d0, d1, hh in parts if hh > 18]; t = self.F.walk.tried([p for p, _ in sol])
                if t is None: continue
                self.F.walk.d, self.F.walk.now = t
                for p, hh in sol: self.C.solid(p, self.z, self.z + hh, self.F.id + ' furniture', 'detail')
                if k is not None: self.on.append((k, s - w / 2, s + w / 2, 0.0, h))
                build(P); self.sets.append((n, whole, h)); self.F.used.append(S.grow(whole, -.5)); self.C._count('town/furniture'); return True
        self.missing.append(name if isinstance(name, str) else name[0]); return False

    def beside(self, w, d, h, build, kind='way', gap=11.0, low=1.0, note=''):
        """something flat on the wall beside a street door (kind way) or a window (open): the nearest free piece of wall"""
        L = []
        for k, (sd, ops) in enumerate(self.walls[:len(self.F.outer)]):
            if self.runs[k]: L += [(e + self.r.random() * 3, k, o[0] + g * (o[1] / 2 + gap + w / 2 + e), g) for o in ops if o[4] == kind for g in (1, -1) for e in (0, 6, 12, 18, 26)]
        for _, k, s, g in sorted(L):
            sd, ops = self.walls[k]
            if s - w / 2 < self.runs[k][0] + 2 or s + w / 2 > self.runs[k][1] - 2 or any(abs(o[0] - s) < (o[1] + w) / 2 + 5 and o[2] < h and o[3] > low for o in ops) or any(q[0] == k and q[1] < s + w / 2 and q[2] > s - w / 2 and q[3] < h and q[4] > low for q in self.on): continue
            p = sd.solid(s - w / 2, s + w / 2, 1, d)
            if self.C.hits(p, self.z + low, self.z + h) or not all(S.inside(*c, S.grow(self.half, .5)) for c in p) or any(S.touch(p, q) for q in self.F.used + self.F.holes + self.F.steprun): continue
            build(Spot(self, sd, float(s), g < 0)); self.on.append((k, s - w / 2, s + w / 2, low, h)); self.F.used.append(S.grow(p, -.5)); return True
        self.missing.append(note or 'beside a ' + kind); return False

    def lookout(self):
        """the observer's chair and table, back in the dark and beside the axis of a window"""
        from room_sets import SETS
        for name in ('lookout', 'lookout_s'):
            w, d, h, build, *o = SETS[name]; L = []
            for k, sd, (s, ww, lo, hi, _) in self.windows(): L += [(abs(g - 60) * .3 + e * .5 + self.r.random() * 10, sd, s + q * (ww / 2 + 6 + w / 2 + e), float(g)) for g in range(48, 121, 8) for q in (-1, 1) for e in (0, 12, 24)]
            for _, sd, s, g in sorted(L, key=lambda q: q[0]):
                P = Spot(self, T.Side(sd.at(0, g), sd.at(sd.L, g), self.z), s); whole = P.area(-w / 2, w / 2, 0, d)
                if self.free(whole, h): continue
                t = self.F.walk.tried([whole])
                if t is None: continue
                self.F.walk.d, self.F.walk.now = t; self.C.solid(whole, self.z, self.z + 34, self.F.id + ' furniture', 'detail'); build(P); self.sets.append((name, whole, h)); self.F.used.append(S.grow(whole, -.5)); self.C._count('town/furniture'); return True
        self.missing.append('lookout'); return False

    def cover(self, *names, most=2):
        """a place to fall back to behind the windows upstairs: something that stops a bullet 64 to 140 u behind a window, side on to it, room for two men between, 80 u round it where there were 80"""
        from room_sets import SETS
        n = 0; L = []
        for k, sd, (s, w, lo, hi, _) in self.windows():
            for g in range(64, 145, 8):
                for o in (0, -24, 24, -48, 48, -72, 72): L.append((abs(g - 92) * .5 + abs(o) * .35 + self.r.random() * 14, k, sd, s + o, float(g)))
        done = set()
        for _, k, sd, s, g in sorted(L, key=lambda q: q[0]):
            if n >= most: break
            if (k, round(s / 176)) in done: continue
            for m in names[n % len(names):] + names[:n % len(names)]:
                w, d, h, build, *o = SETS[m]; o = o[0] if o else {}; back = T.Side(sd.at(0, g), sd.at(sd.L, g), self.z); P = Spot(self, back, s); whole = P.area(-w / 2, w / 2, 0, d)
                if self.free(whole, h): continue
                sol = [(P.area(*q[:4]), q[4]) for q in o.get('parts', [(-w / 2, w / 2, 0, d, h)])]; t = self.F.walk.tried([p for p, _ in sol])
                if t is None: continue
                self.F.walk.d, self.F.walk.now = t; [self.C.solid(p, self.z, self.z + hh, self.F.id + ' furniture', 'detail') for p, hh in sol]; build(P); self.sets.append((m, whole, h)); self.F.used.append(S.grow(whole, -.5)); self.C._count('town/furniture'); self.C._count('room/cover behind windows'); done.add((k, round(s / 176))); n += 1; break
        if self.windows() and not n: self.missing.append('cover behind a window')

    def square(self, c, u, w, d): a = (c[0] - u[0] * w / 2 + u[1] * -d / 2, c[1] - u[1] * w / 2 + u[0] * d / 2); return T.Side(a, (a[0] + u[0] * w, a[1] + u[1] * w), self.z)

    def hang(self, w, h, zc, build, note=''):
        """something flat on a free piece of wall, its middle zc over the floor"""
        L = []
        for k, (sd, ops) in enumerate(self.walls):
            if not self.runs[k]: continue
            for s in np.arange(self.runs[k][0] + w / 2 + 5, self.runs[k][1] - w / 2 - 4.9, 5.0):
                a, b, lo, hi = s - w / 2 - 3, s + w / 2 + 3, zc - h / 2 - 2, zc + h / 2 + 2
                if any(q[0] == k and q[1] < b and q[2] > a and q[3] < hi and q[4] > lo for q in self.on) or any(abs(o[0] - s) < (o[1] + w) / 2 + 9 and o[2] < hi and o[3] > lo for o in ops): continue
                p = sd.solid(s - w / 2, s + w / 2, 1.5, 6)
                if self.C.hits(p, self.z + lo, self.z + hi) or not all(S.inside(*c, S.grow(self.half, .5)) for c in p): continue
                L.append((self.r.random() + (0 if any(q[0] == k and q[1] < s < q[2] for q in self.on) else .5), k, float(s)))
        if not L: self.missing.append(note or 'wall piece'); return False
        _, k, s = min(L); self.on.append((k, s - w / 2, s + w / 2, zc - h / 2, zc + h / 2)); build(Spot(self, self.walls[k][0], s)); return True

    def off_rail(self, zc, h):
        """the middle of a picture moved up (or down) until the rail of the panelling does not cross it"""
        if not self.rail or not zc - h / 2 - 3 < self.rail < zc + h / 2 + 3: return zc
        up = self.rail + 3 + h / 2; return up if up + h / 2 < min(self.F.high - 10, 112) else self.rail - 3 - h / 2

    def paper(self, name, zc=70.0): w, h = notices.CELL[name][2:]; zc = self.off_rail(zc, h); return self.hang(w, h, zc, lambda P: self.C.papers.append((P, name, zc)), name)

    def pic(self, name, zc=70.0, scale=1.0):
        import room_sets as Q
        w, d, h = [q * scale for q in Q.span(name)]; zc = self.off_rail(zc, h); return self.hang(w, h, zc, lambda P: P.prop(name, 0, d / 2 + THIN + .2, zc - h / 2, scale=scale, small=True), name)

    def framed(self, name, zc=72.0): w, h = prints.size(name); zc = self.off_rail(zc, h); return self.hang(w, h, zc, lambda P: self.C.prints.append((P, name, zc)), name)

    def windows(self):
        """[(wall number, side, opening)] of the windows men look out of"""
        return [(k, sd, o) for k, (sd, ops) in enumerate(self.walls) for o in ops if o[4] == 'open' and self.runs[k] and self.runs[k][0] < o[0] < self.runs[k][1]]

    def curtains(self, tint=None, style=('pair',), rod='timber'):
        """at every window: style goes round. pair / tie / flower / long = one on each side (KIND); 'half ' before it = the left one drawn over a third of the opening; none; 'one ' = the other was torn down, 'single ' = and this one drawn; blind = rolled up under the lintel.
        Never more than a third of a window men shoot from; all of them are stiff models without cloth bones"""
        import room_sets as Q
        for i, (k, sd, (s, w, lo, hi, _)) in enumerate(self.windows()):
            if hi - lo < 40 or style[i % len(style)] == 'none': continue
            P = Spot(self, sd, s); st = style[i % len(style)]; run = self.runs[k]; clear = lambda a, b, z: run[0] + 2 < s + a and s + b < run[1] - 2 and not any(q[0] == k and q[1] < s + b and q[2] > s + a and q[4] > z for q in self.on)
            if st == 'blind':
                c = (w + 4) / Q.span('blind')[0]; h = Q.span('blind')[2] * c
                if clear(-w / 2 - 3, w / 2 + 3, hi - 6): P.prop('blind', 0, 4.0, hi + 8 - h, scale=c, small=False, tint=tint); P.box(-w / 2 - 4, w / 2 + 4, 0, 3.6, hi + 7.4, hi + 9, rod, 'b'); self.on.append((k, s - w / 2 - 4, s + w / 2 + 4, hi - 8, hi + 10))
                continue
            how, st = st.split() if ' ' in st else ('', st); A, B, more = Q.KIND[st]; g0 = 1 if st == 'long' else self.r.choice((-1, 1)); L = []
            for g, n in ((-1, A), (1, B)):
                if how in ('one', 'single') and g != g0: continue
                c = (hi - lo + more) / Q.span(n)[2]; e = Q.span(n)[0] * c; x = w / 2 + max(7.0, e / 2 - 1.6)
                if how in ('half', 'single') and g == g0: x = max(w / 6 + 2.4 + e / 2, w / 2 + 1 - e / 2)
                L.append((n, g * x, c, e))
            if any(not clear(x - e / 2, x + e / 2, lo - 16) for _, x, _, e in L): continue
            for n, x, c, e in L: P.prop(n, x, 4.2, hi + 10 - Q.span(n)[2] * c, 180.0 if x > 0 and n in Q.TURNED else 0.0, scale=c, small=False, tint=tint); self.on.append((k, s + x - e / 2, s + x + e / 2, lo - 16, hi + 10))
            P.box(-w / 2 - 20, w / 2 + 20, 3.4, 4.6, hi + 8, hi + 9.2, rod)

    def radiators(self, n=9):
        """under the windows, 10 u deep"""
        import room_sets as Q
        for k, sd, (s, w, lo, hi, _) in self.windows():
            if n <= 0 or lo < 37 or not self.runs[k][0] + 26 < s < self.runs[k][1] - 26: continue
            P = Spot(self, sd, s); q = P.area(-25, 25, 1, 11)
            if (self.free(q, 38, True) or '').startswith('kept free') or self.C.hits(q, self.z + 2, self.z + 38) or any(S.touch(q, h) for h in self.F.holes) or any(o[0] == k and o[1] < s + 25 and o[2] > s - 25 and o[3] < 38 for o in self.on): continue
            t = self.F.walk.tried([q])
            if t: self.F.walk.d, self.F.walk.now = t; self.C.solid(q, self.z, self.z + 38, self.F.id + ' furniture', 'detail'); Q.radiator(P); self.on.append((k, s - 25, s + 25, 0, 38)); n -= 1

    # -------------------------------- walls and floor
    def line(self, low, mid, up=None, rail='timber', foot='timber', top=None):
        """low = material up to `mid` u, up = above it (None: the bare wall), top = height it ends (None: the ceiling)"""
        H = top or self.F.high; self.rail = mid if rail else 0
        for (sd, ops), run in zip(self.walls, self.runs):
            if not run: continue
            ks = T.cuts(max(0.0, run[0] - 3.5), min(sd.L, run[1] + 3.5), [o[0] + k * o[1] / 2 for o in ops for k in (-1, 1)]); shapes = []
            for s0, s1 in zip(ks, ks[1:]):
                hole = [o for o in ops if abs((s0 + s1) / 2 - o[0]) < o[1] / 2]; zs = sorted({0.0, min(float(mid), H), float(H)} | {min(H, max(0.0, float(z))) for o in hole for z in o[2:4]})
                for z0, z1 in zip(zs, zs[1:]):
                    if z1 - z0 < .5 or any(o[2] < (z0 + z1) / 2 < o[3] for o in hole): continue
                    m = low if z1 <= mid + .01 else up
                    if m: shapes.append(([sd.P(s0, THIN, z0), sd.P(s1, THIN, z0), sd.P(s1, THIN, z1), sd.P(s0, THIN, z1)], [[0, 1, 2, 3]], [m], (0.0, 0.0, 1.0)))
                if foot and not any(o[2] < 4 < o[3] for o in hole): shapes.append(sd.box(s0, s1, 0, 1.7, 0, 5.5, foot, 'bulr'))
                if rail and mid and not any(o[2] < mid + 2 and o[3] > mid - 2 for o in hole): shapes.append(sd.box(s0, s1, 0, 2.0, mid - 1.4, mid + 1.4, rail, 'blr'))
            self.K.add('trim', shapes)

    def timbers(self, pitch=78.0, rail=36.0, mat='timber'):
        """posts, plates, a rail and braces before the bare walls of a barn, 3 deep; call it when the furniture stands and before the papers hang: they keep between the posts"""
        H = self.F.high; d = 3.2
        for k, ((sd, ops), run) in enumerate(zip(self.walls, self.runs)):
            if not run or run[1] - run[0] < 50: continue
            a, b = max(0.0, run[0] - 3.5), min(sd.L, run[1] + 3.5); n = max(1, round((b - a - 7) / pitch)); P = []
            for j in range(n + 1):
                c = a + 3.5 + (b - a - 7) * j / n; hit = next((o for o in ops if abs(o[0] - c) < o[1] / 2 + 6), None)
                if hit: c = hit[0] + (1 if c > hit[0] else -1) * (hit[1] / 2 + 7)
                if a + 3 < c < b - 3 and all(abs(c - q) > 16 for q in P) and not any(abs(o[0] - c) < o[1] / 2 + 5 for o in ops): P.append(c)
            P.sort(); X = [sd.box(a, b, 0, d + .8, H - 8, H - .1, mat, 'b')] + [sd.box(c - 3.5, c + 3.5, 0, d, 0, H - 8, mat, 'btu') for c in P]
            for i, (c, e) in enumerate(zip(P, P[1:])):
                full = not any(c < o[0] + o[1] / 2 and e > o[0] - o[1] / 2 for o in ops); low = full or all(o[2] > rail + 6 for o in ops if c < o[0] + o[1] / 2 and e > o[0] - o[1] / 2)
                if low: X.append(sd.box(c + 3.5, e - 3.5, 0, d - .6, rail, rail + 6, mat, 'blr'))
                if full and e - c > 44:
                    for g, x in ((1, c + 3.5), (-1, e - 3.5)): X.append(sd.bar(x - g * 2, H - 40, x + g * 27, H - 9, 5.4, d - .9, mat))
                    if i % 2: X.append(sd.bar(c + 4, 3, e - 4, rail + 1, 5.4, d - 1.2, mat))
            for c in P: self.on.append((k, c - 5, c + 5, 44.0, H))
            self.K.add('trim', *X)

    def lay(self, mat, z=.5):
        """a covering over the boards of this half"""
        for p in S.convex_parts(S.grow(self.half, -.2)):
            for q in S.minus_all(p, self.F.holes + self.F.steprun):
                if S.alive(q, 20): self.K.add('trim', S.prism(q, self.z - .6, self.z + z, mat))

    def rug(self, scale=1.0, tint=None):
        """flat, so it may lie in the way; best where no furniture stands on it"""
        import room_sets as Q
        w, d, _ = [q * scale for q in Q.span('rug')]; a = self.along; best = None; x0, y0, x1, y1 = S.bounds(self.half); small = S.grow(self.half, -8)
        for u in (a, (-a[1], a[0])):
            for x in np.arange(x0, x1, 14.0):
                for y in np.arange(y0, y1, 14.0):
                    sd = self.square((float(x), float(y)), u, w, d); p = sd.solid(0, w, 0, d)
                    if not all(S.inside(*c, small) for c in p) or any(S.touch(S.grow(h, 6), p) for h in self.F.holes + self.F.steprun): continue
                    t = sum(S.touch(p, q) for _, q, _ in self.sets) * 50 - S.edge_dist(float(x), float(y), self.half)
                    if best is None or t < best[0]: best = (t, sd)
        if best: Spot(self, best[1], w / 2).prop('rug', 0, d / 2, .6, scale=scale, small=False, tint=tint)


class Floor:
    """everything the rooms of one floor share. d = one entry of C.inner (written by town_house.floors and town_marks.gate_room)"""

    def __init__(self, C, K, d, upper):
        self.cloth = props_in.Cloth('%s/%d' % (d['id'], upper)) if props_in.ready(C) else None; self.C, self.K, self.id, self.upper = C, K, d['id'], upper; self.z = d['z'][1 if upper else 0]; self.high = d['high'][1 if upper else 0]; q = d['q']; off = self.z - d['base']; self.walls, self.doors, self.shots, self.used, pts = [], [], [], [S.ccw(c) for c in d.get('taken', ())], []; self.deep, self.gap = d.get('deep'), d.get('gap', 1.4)
        for o in C.d.get('breaches', ()) if upper else ():               # from a gate tower's stair to the hole in the party wall: the whole strip stays free
            if o['houses'][0] == self.id: (x, y), e = o['at']; g = 1 if y > e[1] else -1; self.doors.append(S.ccw([(x - 34, y), (x + 34, y), (x + 34, y + 220 * g), (x - 34, y + 220 * g)]))
        self.outer = q
        for k in range(len(q)):
            sd = T.Side(q[k], q[k - 1], self.z); out = T.Side(d['p'][k - 1], d['p'][k]); ops = []
            for s, w, lo, hi, kind in d['by'].get(k, []):
                if hi - off < 6 or lo - off > self.high - 6: continue
                t = sd.s_of(out.at(s, 0)); ops.append((t, w, 0.0 if kind == 'way' else max(lo - off, 0.0), min(hi - off, self.high), kind))
                if kind == 'way': self.doors.append(sd.solid(t - w / 2 - 6, t + w / 2 + 6, 0, 82 if upper else 54)); pts.append(('door', sd.at(t, 24)))
                elif kind == 'open' and lo - off < 60: self.shots.append(sd.solid(t - w / 2 - 4, t + w / 2 + 4, 0, 40)); pts.append(('window', sd.at(t, 36)))      # men shoot from here
            self.walls.append((sd, ops))
        st = d.get('stair'); self.steps, self.steprun, self.holes = [], [], [] if upper else [list(w) for w in d['wells']]
        if st:
            c = d['top' if upper else 'foot']; self.steps.append(c); pts.append(('stair', c))
            if upper: self.holes += [list(h) for h in d['holes']]
            else: self.steprun += [list(h) for h in d['body']]
        pts += [('cellar', w) for w in d['ends']] if not upper else []; self.steps += [] if upper else d['ends']; cross = None if upper else d.get('cross'); halves = [S.ccw(q)]
        if cross:
            A, B, way, t, ways = cross; L = math.dist(A, B); n = ((B[1] - A[1]) / L, -(B[0] - A[0]) / L); halves = []
            for g in (1, -1):
                a, b = [(c[0] + n[0] * g * t / 2, c[1] + n[1] * g * t / 2) for c in (A, B)]; mark = (way[0] + n[0] * g * 28, way[1] + n[1] * g * 28); sd = T.Side(a, b, self.z) if g > 0 else T.Side(b, a, self.z)
                halves.append(S.ccw(next(h for h in (S.clip(q, a, b, 1), S.clip(q, a, b, -1)) if S.alive(h) and S.inside(*mark, h)))); pts.append(('way', mark)); ops = []
                for c, w in ways: s = sd.s_of(c); ops.append((s, w, 0.0, 107.0, 'way')); self.doors.append(sd.solid(s - w / 2 - 6, s + w / 2 + 6, 0, 50)); c is ways[0][0] or pts.append(('way', sd.at(s, 28)))
                self.walls.append((sd, ops))
            if st and S.inside(*S.centre(d['body'][0]), halves[0]): halves.reverse()                                          # first the half without the stair
        names = [self.id + ('_up' if upper else '')] if len(halves) == 1 else [self.id, self.id + '_back']; self.walk = Walk(C, q, self.z, self.holes + self.steprun, pts); self.rooms = [Room(self, n, h) for n, h in zip(names, halves)]


# ---------------------------------------------------------------- the whole town
def border_line(C, F):
    """the border, painted across the floor of the Line House"""
    L = C.d['border']['line']; n = 0
    for R in F.rooms:
        h = S.grow(R.half, -.4)
        for a, b in zip(L, L[1:]):
            for w, m, z in ((13, 'white', .85), (7, 'red', 1.05)):
                p = S.ccw(S.strip(a, b, w))
                for k in range(len(h)): p = S.clip(p, h[k - 1], h[k], 1) if S.alive(p) else p
                for q in S.minus_all(p, F.holes + F.steprun) if S.alive(p, 8) else []:
                    if S.alive(q, 8): F.K.add('trim', S.prism(S.ccw(q), F.z - .5, F.z + z, m)); n += 1
    return n


def papers(C):
    """all papers in one mesh a house, each with its own piece of the picture"""
    path = notices.NAME + '.vmat'; by = {}
    if not (C.own and os.path.exists('%s/%s' % (notices.OUT, path))):
        if C.own: C.note('papers left out: run tools/gen/notices.py once')
        return
    vmesh.TEX_SIZE[path] = (notices.SIZE, notices.SIZE)
    for P, name, z in C.papers:
        w, h = notices.CELL[name][2:]; V, F, U = by.setdefault(P.R.F.id, ([], [], [])); o = len(V); u0, v0, u1, v1 = notices.uv(name); C._count('room/papers')
        V += [tuple(round(c, 4) for c in P.sd.P(P.s + a, 1.1, z + b)) for a, b in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]; F.append([o, o + 1, o + 2, o + 3]); U.append([(u0, v1), (u1, v1), (u1, v0), (u0, v0)])
    for k, (V, F, U) in by.items(): vmesh.mesh_node(vmesh.polymesh_open(V, F, [path] * len(F), uvs=U), X.GROUP, key=C.key('town/%s/papers' % k), **X.LAYERS['deco']); C._count('mesh/deco')


def pictures(C):
    """the framed pictures, one mesh a house"""
    path = prints.NAME + '.vmat'; by = {}
    if not (getattr(C, 'own_in', C.own) and os.path.exists('%s/%s' % (prints.OUT, path))):
        if C.own: C.note('pictures left out: run tools/gen/prints.py once')
        return
    vmesh.TEX_SIZE[path] = (prints.W, prints.H)
    for P, name, z in C.prints:
        V, F, U = by.setdefault(P.R.F.id, ([], [], [])); C._count('room/pictures')
        for pts, uv in prints.frame(name): o = len(V); V += [tuple(round(c, 4) for c in P.sd.P(P.s + a, THIN + d, z + b)) for a, d, b in pts]; F.append(list(range(o, o + 4))); U.append(uv)
    for k, (V, F, U) in by.items(): vmesh.mesh_node(vmesh.polymesh_open(V, F, [path] * len(F), uvs=U), X.GROUP, key=C.key('town/%s/pictures' % k), **X.LAYERS['deco']); C._count('mesh/deco')


def check(C):
    import room_sets as Q
    miss = [p for p, _ in Q.PROPS.values() if 'models/%s.vmdl' % p not in C.pak] + [X.MATS[k][0] for k in OWN_MATS if X.MATS[k][0] not in C.pak] + ['no size known: ' + n for n in Q.PROPS if n not in Q.facts()]
    if miss: raise SystemExit('town_rooms, not in the install: ' + ', '.join(miss))


def furnish(C):
    from room_sets import JOBS
    check(C); C.papers, C.prints, C.room_report, C.room_floors = [], [], [], []
    for d in C.inner:
        K = T.Kit(C, 'town/%s/rooms' % d['id'], T.Side(d['q'][0], d['q'][1]).u)
        for upper in (False, True)[:len(d['high'])]:
            F = Floor(C, K, d, upper); C.room_floors.append(F)
            if d['id'] == 'B_mill' and not upper and not border_line(C, F): C.note('RED no border line on the floor of the Line House')
            lost = [t for t, _ in F.walk.lost if t != 'window']      # beside a stair nobody stands at the window
            if lost: C.note('RED %s: no room to stand at %s' % (F.rooms[0].key, ', '.join(lost)))
            for R in F.rooms:
                if R.key not in JOBS: C.note('RED no job for the room ' + R.key); continue
                JOBS[R.key](R); C.room_report.append(dict(id=R.key, job=JOBS[R.key].__name__, floor=round(F.z, 1), area=round(abs(S.area(R.half))), sets=[s[0] for s in R.sets], left_out=R.missing, props=len(R.have)))
                if len(R.sets) < 3 and not R.key.startswith(('gate', 'church', 'N1_back')): C.note('room %s holds only %d pieces: %s' % (R.key, len(R.sets), ', '.join(s[0] for s in R.sets)))
            if F.cloth: F.cloth.write(C, 'deco', 'town/%s/cloth%d' % (F.id, upper))
        K.write()
    papers(C); pictures(C); g = C.stats.get; C.note('rooms: %d furnished with %d sets, %d stock props (%d triangles), %d papers' % (len(C.room_report), sum(len(r['sets']) for r in C.room_report), g('room/props', 0), g('room/prop triangles', 0), g('room/papers', 0)))
    os.makedirs(C.out, exist_ok=True); json.dump(C.room_report, open(C.out + '/rooms.json', 'w'), indent=0)
