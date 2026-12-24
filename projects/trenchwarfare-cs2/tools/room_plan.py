"""The briefing room as a crowded headquarters dugout (23 Dec 2026): the plan of tools/patch_room.py (chain stage 8r_room), read by tools/check_room.py too. AI-generated (Claude) for skink52.
Built on top of look_room.py (frame, wall lining, first furniture) and kit_plan.py (telephones, map tables, racks). Heights here are over the floor (z -2900). British side x < 0, German side x > 0.
  Free floor: 64 spawns in rows y -420, -340, -260, -180 (T) and -80, 0, 80, 160 (CT), hull 32 wide. New things stand between the rows, in the side aisles (|x| > 632), under the loft at the back (y < -440) or in front (y > 250).
  LANES   the ways that stay clear of new things: the middle, two lengthwise lanes a side, the cross lane before the front row, the way from it to each side door
  Sight   from the rearmost spawn (y -420, eye 64) to the board's top edge (y 574, 320 up) the line is at 64 + 0.2575 * (y + 420): whatever hangs is above it, whatever stands between the spawns and the board is under 60 (the board's foot)
Everything is timber, cloth and poles as plain meshes without physics (one mesh per material) and props with solid 0: nobody can be caught.
  24 Dec 2026: the furniture (benches, tables, partitions, cases, packs, straw beds, bunks, shelves, sand table, arms racks) is no longer drawn as boxes here but stands as models: tools/p_room.py, built by tools/build_room.py.
  The old drawing code still runs with its pen lifted (Build.mute), so that every random number, and with it the place of all that did not change, stays the same."""
import contextlib, functools, math, random
import numpy as np
Z = -2900.0; S = 'materials/models/tw/stock/'
BOARD = 'materials/tw/briefing_banner_room.vmat'
DARK, WARM, BARK, SACK, CANVAS, MUD = (S + n + '_room.vmat' for n in ('boards_dark', 'boards_warm', 'bark_maple', 'hessian_b', 'canvas', 'mud_brown'))
KHAKI, FELD, TAR, ROPE, CLOTH = (S + n + '_room.vmat' for n in ('paint_khaki', 'paint_feldgrau', 'paint_dark', 'rope', 'hessian_c'))      # painted cases and tins, tarred straps, rope (its yellow strands are the straw too), dark cloth
TILE = {DARK: 128.0, WARM: 128.0, BARK: 64.0, SACK: 48.0, CANVAS: 48.0, MUD: 96.0, KHAKI: 96.0, FELD: 96.0, TAR: 64.0, ROPE: 24.0, CLOTH: 40.0}
LANES = [(-44, -436, 44, 250), (164, -436, 212, 250), (-212, -436, -164, 250), (476, -436, 526, 250), (-526, -436, -476, 250), (-626, 180, 626, 248), (626, 124, 696, 194), (-696, 124, -626, 194)]
RULE_Y = lambda y: 64 + .2575 * (y + 420)
# what patch_room.py moves: the two rear lamps (CS2 shows a face that no lamp reaches black: they go behind the first beam AND under the new timber, 106 up, each beside a lantern over a group of men, between two spawn columns; not in its glass: then the lantern itself would be black) and the ten lanterns of the side aisles that the low roof would hide
# ---- old props that give their place to a better model: name -> (new name, scale); the arms racks of the kit and the drum by the back wall by their place
SWAP = {'tl_bench': ('rk_bench_m', (1, 1, 1.03)), 'tl_barrel': ('rk_barrel', (1, 1, 1)), 'tl_wirereel': ('rk_reel', (1, 1, 1)), 'tl_bagpile': ('rk_sacks', (1, 1, 1)), 'stretcher': ('rk_stretcher', (1, 1, 1)), 'plotting_table': ('tk_map_table', (1, 1, 1))}
RACKS = {-741: ('rk_rack_gb_b', -748, 180.0), 741: ('rk_rack_de_b', 748, 0.0)}      # x of the kit's empty rack -> model, new x, yaw: back to the wall, rifles to the room
def swap(name, o):
    """(new name, scale, place over the floor or None, yaw or None) for an old prop of the room, or None"""
    if name == 'tk_rifle_rack' and round(o[0]) in RACKS and 30 < o[1] < 45: n, x, yaw = RACKS[round(o[0])]; return n, (1, 1, 1), (float(x), float(o[1]), 0.0), yaw
    if name not in SWAP: return None
    z = 0.0 if name == 'tl_bench' else 10.2 if name == 'tl_bagpile' and o[2] - Z > 5 else o[2] - Z; return (*SWAP[name], (float(o[0]), float(o[1]), z), None)


# ---- heights of the new models' tops, to set down what lies on them
TOP = {'rk_case_gb_b': 14.6, 'rk_case_de_b': 14.6, 'rk_case_gb': 14.6, 'rk_case_de': 14.6, 'rk_case_gb_s': 13.1, 'rk_case_de_s': 13.1, 'rk_case_gb_t': 13.1, 'rk_case_de_t': 13.1, 'rk_box': 17.1}; FOOT = {'rk_case_gb_b': (20.7, 11.2), 'rk_case_de_b': (20.7, 11.2), 'rk_case_gb': (20.7, 11.2), 'rk_case_de': (20.7, 11.2), 'rk_case_gb_s': (16.7, 9.6), 'rk_case_de_s': (16.7, 9.6), 'rk_case_gb_t': (16.7, 9.6), 'rk_case_de_t': (16.7, 9.6), 'rk_box': (8, 7.9)}
HUNG = {(-640, 83), (378, -500), (-418, 262)}      # partitions with a blanket over them (their middles)
LAMPS_FROM_TO = {(-400, -250, 184): (-360, -396, 106), (400, -250, 184): (440, -396, 106)}
LANTERNS = {(s * 742, y, 196): (s * (746 if y == 384 else 742), y + d, 98) for s in (-1, 1) for y, d in ((-384, -4.6), (0, 4.6), (384, 0))}; LANTERNS.update({(s * 640, y, 150): (s * 640, y, 104) for s in (-1, 1) for y in (-291, -121)})
SIDE_LAMPS = [(-692, -150), (692, -150), (-692, 250), (692, 250)]      # x, y; 112 up, no shadow; one for each half of a side aisle
LOFT_LAMPS = [(-400, -380), (400, -380)]      # 236 up, weak: the rear lamps went under the new timber, so the loft's top, the upper back wall and the ceiling there would have been left dark (seen from above, camera brief1)
LOFT_LAMP = dict(brightness_lumens='2400', range='800', color='255 214 160')
SIDE_LAMP = dict(brightness_lumens='1500', range='800', color='255 196 128')


class Build:
    def __init__(s): s.f = {}; s.b = []; s.p = []; s.r = random.Random(1917); s.at()                  # material -> [(four corners, uvs)]; every piece as (what, lo, hi) for the checks; props (name, x, y, z, yaw)
    def at(s, x=0.0, y=0.0, yaw=0.0):
        """what follows is built round this point and turned by yaw (a group of things that stand together)"""
        a = math.radians(yaw); s.t = (np.array([x, y, 0.0]), np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]]), yaw); return s
    @contextlib.contextmanager
    def mute(s):
        """the drawing code in this block runs (and uses up its random numbers) but leaves nothing"""
        k = s.f, s.b, s.p, s.t; s.f, s.b, s.p = {}, [], []
        try: yield s
        finally: s.f, s.b, s.p, s.t = k
    def quad(s, mat, c, uv): s.f.setdefault(mat, []).append(([tuple(map(float, s.t[1] @ np.array(p, float) + s.t[0])) for p in c], [tuple(map(float, q)) for q in uv]))
    def note(s, what, P): P = np.array(P, float) @ s.t[1].T + s.t[0]; s.b.append((what, P.min(0).tolist(), P.max(0).tolist()))
    def put(s, name, x, y, z, yaw=0.0): q = s.t[1] @ np.array([x, y, 0.0]) + s.t[0]; s.p.append((name, float(q[0]), float(q[1]), float(z), float((yaw + s.t[2]) % 360)))
    def box(s, what, mat, lo, hi, yaw=0.0, open_=''):
        """a timber from lo to hi, turned round its own middle; the grain runs along its longest side. open_: faces nobody sees (x X y Y z Z = low / high side)"""
        lo, hi = np.array(lo, float), np.array(hi, float); lo, hi = np.minimum(lo, hi), np.maximum(lo, hi); mid = (lo + hi) / 2; a = math.radians(yaw); R = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]]); lng = int(np.argmax(hi - lo)); t = TILE[mat]; du, dv = s.r.random() * 4, s.r.randrange(8) / 8; A = []
        for ax in range(3):
            u, v = [i for i in range(3) if i != ax]
            for sg in (0, 1):
                c = []
                for i, j in ((0, 0), (1, 0), (1, 1), (0, 1)): p = np.zeros(3); p[ax] = (lo, hi)[sg][ax]; p[u] = (lo, hi)[i][u]; p[v] = (lo, hi)[j][v]; c.append(p)
                k = np.zeros(3); k[ax] = 1 if sg else -1
                if np.dot(np.cross(c[1] - c[0], c[2] - c[0]), k) < 0: c = c[::-1]
                A += c
                if 'xXyYzZ'[ax * 2 + sg] in open_: continue
                g, h = (lng, next(i for i in (u, v) if i != lng)) if ax != lng else (u, v); s.quad(mat, [R @ (p - mid) + mid for p in c], [(p[g] / t + du, p[h] / t + dv) for p in c])
        s.note(what, [R @ (p - mid) + mid for p in A])
    def pole(s, what, a, b, r, n=6, mat=BARK):
        """a round log from a to b, a little thinner at b, no ends"""
        a, b = np.array(a, float), np.array(b, float); d = (b - a) / np.linalg.norm(b - a); x = np.cross(d, (0, 0, 1) if abs(d[2]) < .9 else (1, 0, 0)); x /= np.linalg.norm(x); y = np.cross(d, x); q = s.r.random(); L = np.linalg.norm(b - a) / TILE[mat]; w = [x * math.cos(2 * math.pi * (i + q) / n) + y * math.sin(2 * math.pi * (i + q) / n) for i in range(n + 1)]
        for i in range(n): s.quad(mat, [a + w[i] * r, a + w[i + 1] * r, b + w[i + 1] * r * .85, b + w[i] * r * .85], [(q + i / n, 0), (q + (i + 1) / n, 0), (q + (i + 1) / n, L), (q + i / n, L)])
        k = 1 if min(abs(d)) > .999 or max(abs(d)) > .9999 else 12
        for i in range(k): s.note(what, [a + (b - a) * j / k + v * r for v in w for j in (i, i + 1)])
    def sheet(s, what, mat, f, nu, nv, size):
        """cloth seen from both sides: f(u, v) -> point, u and v 0..1"""
        P = [[np.array(f(i / nu, j / nv), float) for j in range(nv + 1)] for i in range(nu + 1)]; t = TILE[mat]; uv = lambda i, j: (i / nu * size[0] / t, j / nv * size[1] / t)
        for i in range(nu):
            for j in range(nv): I = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)); s.quad(mat, [P[a][b] for a, b in I], [uv(*q) for q in I]); s.quad(mat, [P[a][b] for a, b in I[::-1]], [uv(*q) for q in I[::-1]])
        for i in range(nu):
            for j in range(nv): s.note(what, [P[i][j], P[i + 1][j], P[i][j + 1], P[i + 1][j + 1]])
    # ---- furniture
    def _bench(s, x0, x1, y, yaw=0.0):
        """seat 18 up (a man is 72 tall), 11 deep; a pair of legs every 50 or so"""
        a = math.radians(yaw); m = (x0 + x1) / 2; n = 2 if x1 - x0 < 90 else 3; s.box('bench', WARM, (x0, y - 5.5, 16), (x1, y + 5.5, 18), yaw)
        for i in range(n): x = (x0 + 9 + (x1 - x0 - 18) * i / (n - 1)) - m; s.box('bench', DARK, (m + x * math.cos(a) - 1, y + x * math.sin(a) - 4.6, 0), (m + x * math.cos(a) + 1, y + x * math.sin(a) + 4.6, 16), yaw, 'zZ')
        s.box('bench', DARK, (x0 + 10, y - 1, 6), (x1 - 10, y + 1, 9), yaw, 'xX')
    def _table(s, x, y, w, d, yaw=0.0, h=30.0):
        """trestle table, top 30 up"""
        s.box('table', WARM, (x - w / 2, y - d / 2, h - 2), (x + w / 2, y + d / 2, h), yaw)
        for i in (-1, 1):
            q = i * (w / 2 - 8)
            for j in (-1, 1): s.box('table', DARK, (x + q - 1.6, y + j * (d / 2 - 4) - 1.6, 0), (x + q + 1.6, y + j * (d / 2 - 4) + 1.6, h - 2), 0, 'zZ')
            s.box('table', DARK, (x + q - 1, y - d / 2 + 4, h - 6), (x + q + 1, y + d / 2 - 4, h - 2), 0, 'yYZ')
        s.box('table', DARK, (x - w / 2 + 8, y - 1, 8), (x + w / 2 - 8, y + 1, 11), 0, 'xX')
    def _fence(s, a, b, h=42.0):
        """low partition of three planks between two uprights, from a to b (x, y), along x or y"""
        a, b = np.array(a, float), np.array(b, float); ax = 0 if abs(b[0] - a[0]) > abs(b[1] - a[1]) else 1
        for p in (a, b): s.box('partition', DARK, (*(p - 2.5), 0), (*(p + 2.5), h + 2), s.r.uniform(-4, 4), 'z')
        for k in range(3):
            j = s.r.uniform(-.8, .8); lo, hi = np.minimum(a, b), np.maximum(a, b); e = np.zeros(2); e[ax] = 3 + s.r.uniform(-2, 1.5); w = np.zeros(2); w[1 - ax] = 1.0; z = 3 + k * (h - 3) / 3 + j; s.box('partition', (WARM, DARK)[(k + int(a[0] + a[1])) % 2], (*(lo - e - w), z), (*(hi + e + w), z + (h - 3) / 3 - 2.2))
    def wall(s, x0, x1, y0, y1, h=116.0):
        """cross wall of upright planks, along its longer side"""
        ax = 0 if x1 - x0 > y1 - y0 else 1; lo, hi = np.array([x0, y0], float), np.array([x1, y1], float); n = max(2, round((hi[ax] - lo[ax]) / 17)); st = (hi[ax] - lo[ax]) / n
        for i in range(n): p, q = lo.copy(), hi.copy(); p[ax] = lo[ax] + i * st + .5; q[ax] = p[ax] + st - 1; o = s.r.uniform(-.7, .7); p[1 - ax] += o; q[1 - ax] += o; s.box('cross wall', (DARK, WARM, DARK)[s.r.randrange(3)], (*p, 0), (*q, h + s.r.uniform(-5, 4)), 0, 'z')
        c = (lo + hi) / 2; p, q = lo.copy(), hi.copy(); p[1 - ax] = c[1 - ax] - 3.2; q[1 - ax] = c[1 - ax] + 3.2; s.box('cross wall', DARK, (*p, 82.4), (*q, 87.4))
    def _case(s, x, y, z, w, d, h, yaw=0.0, side=0, mat=None):
        """a closed packing case: two battens round it, a lid, rope handles. side: -1 British, 1 German, so half of them carry that army's paint"""
        c = mat or ((KHAKI if side < 0 else FELD) if side and s.r.random() < .5 else WARM if s.r.random() < .65 else DARK); painted = c in (KHAKI, FELD)
        s.box('case', c, (x - w / 2, y - d / 2, z), (x + w / 2, y + d / 2, z + h), yaw, 'z'); a = math.radians(yaw)
        for i in (-1, 1):
            q = i * w * .3; X, Y = x + q * math.cos(a), y + q * math.sin(a); s.box('case', c if painted else DARK, (X - 1.6, Y - d / 2 - .7, z), (X + 1.6, Y + d / 2 + .7, z + h + .5), yaw, 'z')
            q = i * (w / 2 + .6); X, Y = x + q * math.cos(a), y + q * math.sin(a); s.box('case', ROPE, (X - .6, Y - 3.2, z + h * .55), (X + .6, Y + 3.2, z + h * .55 + 1.3), yaw, 'xX'[i < 0])
        s.box('case', c, (x - w / 2 - .35, y - d / 2 - .35, z + h - 2.6), (x + w / 2 + .35, y + d / 2 + .35, z + h - 2.1), yaw)
    def stack(s, x, y, w, d, n, h=16.0, side=None):
        """n cases one on the other, none quite in line"""
        z = 0.0
        for k in range(n): X, Y = x + s.r.uniform(-1.5, 1.5), y + s.r.uniform(-1.5, 1.5); z += s.case(X, Y, z, w - 2 * k if n < 3 else w, d - k, h, s.r.uniform(-4, 4), (1 if x > 0 else -1) if side is None else side) + .1
    # ---- the same as models (tools/p_room.py). Lengths are those of the plan; the nearest model that fits is taken
    def bench(s, x0, x1, y, yaw=0.0):
        with s.mute(): s._bench(x0, x1, y, yaw)
        L = x1 - x0; s.put('rk_bench_' + ('s' if L < 55 else 'm' if L < 80 else 'l'), (x0 + x1) / 2, y, 0, yaw + 180 * (round(x0 + y) % 2))
    def table(s, x, y, w, d, yaw=0.0, h=30.0):
        with s.mute(): s._table(x, y, w, d, yaw, h)
        if h < 25: s.put('rk_sandtable', x, y, 0, yaw); return
        if d > w: w, d, yaw = d, w, yaw + 90
        s.put('rk_table_' + ('l' if w > 69 else 'm' if w > 50 else 's'), x, y, 0, yaw)
    def fence(s, a, b, h=42.0):
        with s.mute(): s._fence(a, b, h)
        L = math.hypot(a[0] - b[0], a[1] - b[1]); m = 's' if L < 78 else 'm' if L < 100 else 'l'; c = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2); n = 'rk_screen_' + ('h' if m == 'm' and tuple(map(round, c)) in HUNG else m)
        s.put(n, *c, 0, (90 if abs(a[0] - b[0]) < 1 else 0) + 180 * (round(c[0] * 3 + c[1]) % 2))
    def case(s, x, y, z, w, d, h, yaw=0.0, side=0, mat=None):
        """returns the case's height"""
        with s.mute(): s._case(x, y, z, w, d, h, yaw, side, mat)
        g = 'gb' if side < 0 else 'de'; n, t = ('rk_box', 0) if max(w, d) < 20 else ('rk_case_%s_%s' % (g, 'st'[round(x / 41 + y / 9 + z / 13) % 2]), 90 * (d > w)) if max(w, d) < 41.5 else ('rk_case_%s%s' % (g, ('', '_b', '')[round(x * 5 + y + z * 3) % 3]), 90 * (d > w)); s.put(n, x, y, z, yaw + t + 180 * (round(x * 7 + y * 3) % 2)); return TOP[n]
    def pack(s, x, y, z, side, yaw=0.0, flat=False):
        with s.mute(): s._pack(x, y, z, side, yaw, flat)
        s.put('rk_pack_%s%s' % ('gb' if side < 0 else 'de', '_lie' if flat else ''), x, y, z, yaw)
    def bed(s, x, y, side, yaw=90.0, L=70.0, w=26.0):
        q = s.world(x, y); t = s.t[2]
        with s.mute(): s._bed(x, y, side, yaw, L, w)
        s.at(*q, yaw + t); s.put('rk_bed_' + ('gb' if side < 0 else 'de'), -3 if L > 68 else -5, 0, 0)
    def rack(s, x, y, yaw):
        with s.mute(): s._rack(x, y, yaw)
        s.at(); s.put('rk_rack_%s_%s' % ('gb' if x < 0 else 'de', 'a' if y < 0 else 'b'), x, y, 0, 90)          # rifles to the men who look at the board
    def bunk(s, x0, x1, y0, y1, head):
        with s.mute(): s._bunk(x0, x1, y0, y1, head)
        s.put('rk_bunk_' + ('gb' if x0 < 0 else 'de'), (x0 + x1) / 2, (y0 + y1) / 2, 0, 0 if head < 0 else 180)
    def shelf(s, x0, x1, y0, y1, face, h=94.0):
        with s.mute(): s._shelf(x0, x1, y0, y1, face, h)
        s.put('rk_shelf_' + ('gb' if x0 < 0 else 'de'), (x0 + x1) / 2, (y0 + y1) / 2 + 2.2 * face, 0, 0 if face < 0 else 180)
    def drawn(s, what, *a, **k):
        """a box whose random numbers are used up while a model stands for it"""
        with s.mute(): s.box(what, *a, **k)
    def settle(s):
        """small kit goes down onto the case under it"""
        for i, (n, x, y, z, yaw) in enumerate(s.p):
            if not (n.startswith('tk_') or n.startswith('helmet')) or z < 5: continue
            for m, X, Y, Zc, w in s.p:
                if m not in TOP: continue
                a = math.radians(w); u, v = (x - X) * math.cos(a) + (y - Y) * math.sin(a), -(x - X) * math.sin(a) + (y - Y) * math.cos(a)
                if abs(u) < FOOT[m][0] and abs(v) < FOOT[m][1] and abs(Zc + TOP[m] - z) < 10: s.p[i] = (n, x, y, Zc + TOP[m] + .1, yaw)
    # ---- what the men have brought with them
    def soft(s, what, mat, x, y, z, w, d, h, yaw=0.0, nu=8, nv=5, p=6.0, lump=.12):
        """a stuffed thing lying at (x, y, z): straw sack, pack, folded blanket. Round shoulders, a lumpy top, no underside"""
        a = math.radians(yaw); t = TILE[mat]; e = [s.r.uniform(1 - lump, 1) for _ in range((nu + 1) * (nv + 1))]; g = lambda n: [-math.cos(math.pi * i / n) for i in range(n + 1)] if p < 8 else [-1.0, *np.linspace(-.93, .93, n - 1).tolist(), 1.0]; U, W = g(nu), g(nv); P = []
        for i, u in enumerate(U):
            r = []
            for j, v in enumerate(W): k = max(0.0, 1 - abs(u) ** p) ** (1 / 2.2) * max(0.0, 1 - abs(v) ** p) ** (1 / 2.2); X, Y = u * w / 2, v * d / 2; r.append(np.array([x + X * math.cos(a) - Y * math.sin(a), y + X * math.sin(a) + Y * math.cos(a), z + h * k * e[i * (nv + 1) + j]]))
            P.append(r)
        o = s.r.random() * 3; k = lambda q: math.copysign(1 - (max(0.0, 1 - abs(q) ** p) ** (1 / 2.2)), q); uv = lambda i, j: ((U[i] * w / 2 + h * k(U[i])) / t + o, (W[j] * d / 2 + h * k(W[j])) / t)      # the sides take their own length of picture
        for i in range(nu):
            for j in range(nv): I = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)); s.quad(mat, [P[q][k] for q, k in I], [uv(*q) for q in I])
        s.note(what, [q for r in P for q in r])
    def roll(s, what, mat, a, b, r, n=8):
        """a rolled blanket from a to b with closed ends"""
        a, b = np.array(a, float), np.array(b, float); d = (b - a) / np.linalg.norm(b - a); x = np.cross(d, (0, 0, 1)); x /= np.linalg.norm(x); y = np.cross(x, d); L = np.linalg.norm(b - a) / TILE[mat]; w = [x * math.cos(2 * math.pi * i / n) + y * math.sin(2 * math.pi * i / n) for i in range(n)]; t = TILE[mat]
        for i in range(n): j = (i + 1) % n; c = [a + w[i] * r, a + w[j] * r, b + w[j] * r, b + w[i] * r]; k = np.cross(c[1] - c[0], c[2] - c[0]) @ (w[i] + w[j]); u = [(i * r * .8 / t, 0), ((i + 1) * r * .8 / t, 0), ((i + 1) * r * .8 / t, L), (i * r * .8 / t, L)]; s.quad(mat, c if k > 0 else c[::-1], u if k > 0 else u[::-1])
        for o, q in ((a, -d), (b, d)):
            for I in ((0, 1, 2, 3), (0, 3, 4, 7), (4, 5, 6, 7)): c = [o + w[i] * r for i in I]; u = [(math.cos(i) * r / t, math.sin(i) * r / t) for i in I]; k = np.cross(c[1] - c[0], c[2] - c[0]) @ q; s.quad(mat, c if k > 0 else c[::-1], u if k > 0 else u[::-1])
        s.note(what, [q + v * r for q in (a, b) for v in w])
    def _pack(s, x, y, z, side, yaw=0.0, flat=False):
        """a man's pack with his blanket rolled over it and two straps; flat = lying down. British webbing pale, German cow hide brown"""
        a = math.radians(yaw); w, d, h = (14.5, 12.0, 7.5) if flat else (14.0, 7.5, 13.0); R = lambda u, v: (x + u * math.cos(a) - v * math.sin(a), y + u * math.sin(a) + v * math.cos(a)); s.soft('pack', CANVAS if side < 0 else MUD, x, y, z, w, d, h, yaw, 5, 4, 14.0, .05); wool = KHAKI if side < 0 else FELD
        q = (0, d / 2 - .5, h - 1) if flat else (0, 0, h + 1.4); s.roll('pack', wool, (*R(-8.5, q[1]), z + q[2]), (*R(8.5, q[1]), z + q[2]), 2.7)
        for i in (-1, 1): X, Y = R(i * 4, 0); s.box('pack', TAR, (X - .6, Y - d / 2 - .25, z + .3), (X + .6, Y + d / 2 + .25, z + h + (.15 if flat else -.6)), yaw, 'z')
    def _bed(s, x, y, side, yaw=90.0, L=70.0, w=26.0):
        """a straw sack on the floor with a blanket thrown back; the pack is the pillow"""
        s.at(*s.world(x, y), yaw + s.t[2]); s.soft('straw sack', SACK, 0, 0, 0, L, w, 6.5, 0, 12, 6, 6.0, .22); s.soft('blanket', CLOTH if s.r.random() < .4 else KHAKI if side < 0 else FELD, L * .17, s.r.uniform(-1.5, 1.5), 3.4, L * .5, w + 1.5, 5.0, s.r.uniform(-5, 5), 7, 5, 8.0, .25); s._pack(-L / 2 + 9, 0, 5.2, side, 90, True)
    def _rack(s, x, y, yaw):
        """the kit's rifle rack (six notches 7.3 apart, 30 up) with five rifles in it: stock, butt, magazine, barrel, bolt"""
        s.at(x, y, yaw); s.put('tk_rifle_rack', 0, 0, .1); d = np.array([.272, 0, .962]); n = np.array([.962, 0, -.272]); e = np.array([0, 1.0, 0]); gap = s.r.randrange(6)
        for i in range(6):
            if i == gap: continue
            o = np.array([-5.9, -18.2 + 7.3 * i + s.r.uniform(-.4, .4), .5])
            for mat, a, b, h0, h1, w, u0, u1 in ((MUD, 0, 12.5, 2.4, 1.1, .8, -1.7, -.2), (MUD, 12.5, 37.5, 1.15, .85, .85, 0, 0), (TAR, 15.5, 19, 1.0, 1.0, .5, -2.0, -1.8), (TAR, 37.5, 44, .42, .38, .4, .25, .25)):
                q = [[o + d * t + n * (u + g * h) + e * k * w for g, k in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for t, h, u in ((a, h0, u0), (b, h1, u1))]; t = TILE[mat]; m = sum(q[0] + q[1]) / 8
                for F in [[q[0][j], q[0][(j + 1) % 4], q[1][(j + 1) % 4], q[1][j]] for j in range(4)] + [q[0], q[1]]:
                    if np.cross(F[1] - F[0], F[2] - F[0]) @ (sum(F) / 4 - m) < 0: F = F[::-1]
                    s.quad(mat, F, [(p[2] / t + i * .13, (p[0] + p[1]) / t) for p in F])
                s.note('rifle', q[0] + q[1])
            s.pole('rifle', o + d * 14 + e * .7, o + d * 13.6 + e * 2.9, .35, 5, TAR)
        s.at()
    def world(s, x, y): q = s.t[1] @ np.array([x, y, 0.0]) + s.t[0]; return float(q[0]), float(q[1])
    def straw(s, x, y, rx, ry, n):
        """loose straw: single stalks, flat on the boards (under 1.6 u)"""
        P = []
        for _ in range(n):
            q, g = s.r.random() ** .8, s.r.random() * 2 * math.pi; c = np.array([x + rx * q * math.cos(g), y + ry * q * math.sin(g)]); a = s.r.random() * math.pi; L, w = s.r.uniform(3.5, 9.5), s.r.uniform(.25, .55); d = np.array([math.cos(a), math.sin(a)]); e = np.array([-d[1], d[0]]); z0, z1 = s.r.uniform(.25, 1.5), s.r.uniform(.25, 1.5); u = s.r.random()
            f = [(*(c - d * L - e * w), z0), (*(c + d * L - e * w), z1), (*(c + d * L + e * w), z1), (*(c - d * L + e * w), z0)]; s.quad(ROPE, f, [(0, u), (.6, u + .04), (.6, u + .08), (0, u + .04)]); P += f
        s.note('straw', P)
    def trod(s, what, mat, x0, y0, x1, y1, w, rag=.35, z=.3, seg=10.0):
        """something flat and ragged along a line: trodden mud on a way, a length of old sacking"""
        a = np.array([x0, y0], float); d = np.array([x1 - x0, y1 - y0], float); L = np.linalg.norm(d); d /= L; e = np.array([-d[1], d[0]]); n = max(2, round(L / seg)); t = TILE[mat]; q = []; wa = s.r.random() * 6; wb = s.r.random() * 6; edge = lambda i, f: 1 + rag * (.6 * math.sin(i * .83 + f) + .4 * math.sin(i * 1.9 + 2 * f)) + s.r.uniform(-.05, .05)
        for i in range(n + 1): k = w / 2 * (min(1, .25 + .3 * min(i, n - i)) if mat == MUD else 1); m = a + d * (L * i / n + s.r.uniform(-1, 1) * rag * 5) + e * (math.sin(i * .7 + wa) * w * .3 * rag); q.append([(*(m - e * k * edge(i, wa)), z + s.r.uniform(0, .08)), (*m, z + s.r.uniform(.08, .16)), (*(m + e * k * edge(i, wb)), z + s.r.uniform(0, .08))])
        for i in range(n):
            for j in (0, 1): c = [q[i][j], q[i + 1][j], q[i + 1][j + 1], q[i][j + 1]]; s.quad(mat, c, [((np.array(p[:2]) - a) @ d / t, (np.array(p[:2]) - a) @ e / t) for p in c])
        s.note(what, [p for r in q for p in r])
    def prints(s, x0, y0, x1, y1, step=27.0):
        """muddy boot prints along a way"""
        d = np.array([x1 - x0, y1 - y0], float); L = np.linalg.norm(d); d /= L; e = np.array([-d[1], d[0]]); n = int(L / step)
        for i in range(n):
            if s.r.random() < .16: continue
            c = np.array([x0, y0]) + d * (i * step + s.r.uniform(-4, 4)) + e * ((5.5 if i % 2 else -5.5) + s.r.uniform(-3, 3)); a = s.r.uniform(-.25, .25) + math.atan2(d[1], d[0]); f = np.array([math.cos(a), math.sin(a)]); g = np.array([-f[1], f[0]]); z = .22 + .02 * (i % 4); q = []
            for u0, u1, w0, w1 in ((-1.2, 3.2, 1.6, 2.1), (3.2, 7.4, 2.1, 1.2), (-5.4, -2.0, 1.5, 1.6)): h = [(*(c + f * u + g * w), z) for u, w in ((u0, -w0), (u1, -w1), (u1, w1), (u0, w0))]; s.quad(MUD, h, [(v[0] / 96, v[1] / 96) for v in h]); q += h
            s.note('boot print', q)
    def _bunk(s, x0, x1, y0, y1, head):
        """two berths, 14 and 43 up: poles, plank bottoms, straw sacks and a blanket"""
        x0, x1 = sorted((x0, x1))
        for x in (x0 + 2, x1 - 2):
            for y in (y0 + 2, y1 - 2): s.pole('bunk', (x, y, 0), (x, y, 70 + s.r.uniform(-3, 3)), 2.3)
        for z in (14, 43):
            s.box('bunk', WARM, (x0, y0 + 1, z), (x1, y1 - 1, z + 2)); s.box('bunk', DARK, (x0, y0, z - 1), (x1, y0 + 1.6, z + 6)); s.box('bunk', DARK, (x0, y1 - 1.6, z - 1), (x1, y1, z + 6)); s.box('bunk', SACK, (x0 + 4, y0 + 3, z + 2), (x1 - 4, y1 - 3, z + 5.5), 0, 'z')
            h = x0 + 13 if head < 0 else x1 - 13; s.box('bunk', CANVAS, (h - 7, y0 + 5, z + 5), (h + 7, y1 - 5, z + 8.5), s.r.uniform(-7, 7), 'z'); f = x1 - 28 if head < 0 else x0 + 28; s.box('bunk', CANVAS, (f - 20, y0 + 2.4, z + 4), (f + 20, y1 - 2.4, z + 7), 0, 'z')
    def _shelf(s, x0, x1, y0, y1, face, h=94.0):
        """stores rack along x: four boards, boxes and tins on them. face = the open side (+1 looks to +y)"""
        x0, x1 = sorted((x0, x1))
        for x in (x0, x1 - 2, (x0 + x1) / 2 - 1): s.box('shelf', DARK, (x, y0, 0), (x + 2, y1, h), 0, 'z')
        for k in range(4):
            z = 6 + k * 26; s.box('shelf', WARM, (x0 - .4, y0 - .3, z), (x1 + .4, y1 + .3, z + 1.6))
            x = x0 + 4
            while x < x1 - 10 and z < 80:
                w, d, t = s.r.uniform(7, 15), s.r.uniform(7, y1 - y0 - 3), s.r.uniform(6, 17); y = y1 - 1 - d if face > 0 else y0 + 1
                if x + w > x1 - 3: break
                if not (x < (x0 + x1) / 2 + 2 and x + w > (x0 + x1) / 2 - 2): s.box('shelf', (WARM, KHAKI if x0 < 0 else FELD, CANVAS, DARK, SACK, KHAKI if x0 < 0 else FELD, TAR)[s.r.randrange(7)], (x, y, z + 1.6), (x + w, y + d, z + 1.6 + t), 0, 'z')
                x += w + s.r.uniform(.6, 5)


def build():
    """Build with every new timber, pole and cloth"""
    B = Build(); r = B.r
    def seat(x0, y0, x1, y1, yaw): B.drawn('box seat', WARM, (x0, y0, 0), (x1, y1, 17), yaw, 'z'); B.put('rk_box', (x0 + x1) / 2, (y0 + y1) / 2, 0, yaw)
    def papers(x0, y0, x1, y1, yaw): B.drawn('papers', CANVAS, (x0, y0, 30), (x1, y1, 30.35), yaw, 'z'); B.put('rk_papers', (x0 + x1) / 2, (y0 + y1) / 2, 30.15, yaw)
    # ---------------- 1 the side aisles: a low plank roof on poles, low partitions with ways in, cross walls that make five small rooms a side
    for s in (-1, 1):
        B.box('header', DARK, (s * 633, -560, 126), (s * 647, 506, 138))
        for i, (a, b) in enumerate(zip((-572, -384, -192, 0, 172, 344), (-384, -192, 0, 172, 344, 512))): o = r.uniform(-4, 4); B.box('side roof', (DARK, WARM)[i % 3 == 1], (s * (628 + o), a, 141 + .5 * (i % 2)), (s * 751, b, 144 + .5 * (i % 2)))
        for i in range(18): y = -560 + i * 62; B.pole('roof pole', (s * 631, y, 138), (s * 752, y + r.uniform(-3, 3), 138), 3.0)
        for y in (-400, -215, -45, 120, 200, 265, 330, 400, 460): B.pole('pole', (s * 640, y, 0), (s * 640, y, 127), 4.2)
        for a, b in ((-490, -404), (-290, -219), (50, 116), (204, 261), (334, 396)): B.fence((s * 640, a), (s * 640, b))
        for y in (-384, -192, 0, 344): B.wall(*sorted((s * 654, s * 750)), y - 1.3, y + 1.3)
        B.bunk(s * 662, s * 742, -381, -351, s); B.bunk(s * 662, s * 742, -189, -159, -s)
        B.shelf(s * 662, s * 742, 327, 342, -1); B.shelf(s * 662, s * 742, -404, -386, -1)
        B.table(s * 668, 82, 26, 44); seat(s * 688, 74, s * 702, 90, 8)
        # the way out: a gas door, blanket down
        for y in (-67, -16): B.box('door', DARK, (s * 747, y, 0), (s * 755.5, y + 5, 90), 0, 'z')
        B.box('door', DARK, (s * 746, -71, 90), (s * 755.5, -10.5, 98)); B.pole('door', (s * 745.5, -65, 88), (s * 745.5, -13, 88), 2.6, 6, SACK)
        B.sheet('door', SACK, lambda u, v: (s * (749.5 + 1.6 * math.sin(u * 19) * (.4 + v)), -62 + u * 46, 88 - v * (86 + 1.5 * math.sin(u * 7))), 10, 3, (46, 88))
        # the hall ends at the posts of the side aisles: boarded up from the low roof to the ceiling, so that it is 1280 wide to the eye and not 1536
        for a, b, h in ((-559.4, -300, 246), (-300, -131, 246), (-131, 40, 246), (40, 200.6, 246), (200.6, 352, 318), (352, 505.4, 318)): B.box('upper wall', (DARK, WARM)[a in (-131, 352)], (s * 641, a, 137), (s * 644, b, h), 0, 'zZ')
        for y in (200, 352, 502): B.box('upper wall', DARK, (s * 636, y - 4, 138), (s * 641, y + 4, 318), 0, 'zZ')
        B.box('upper wall', DARK, (s * 644, 503, 140), (s * 750, 506, 318), 0, 'zZ')
    # ---------------- 2 the loft over the back aisle
    B.box('header', DARK, (-633, -507, 126), (633, -493, 138))
    for a, b in ((-634, -320), (-320, 0), (0, 320), (320, 634)): B.box('upper wall', (DARK, WARM)[a == 0], (a, -505.7, 137), (b, -502.7, 246), 0, 'zZ')
    xs = [-633.4, -520, -404, -292, -170, -58, 64, 176, 290, 410, 522, 633.4]
    for i, (a, b) in enumerate(zip(xs, xs[1:])): B.box('loft', (DARK, WARM)[i % 4 == 2], (a, -557, 144 + .5 * (i % 2)), (b, -444 + r.uniform(-7, 5), 147 + .5 * (i % 2)))
    for x in (-480, -160, 160, 480): B.pole('pole', (x, -500, 0), (x, -500, 127), 4.4)
    for s in (-1, 1):
        for a, b in ((500, 616), (336, 420), (56, 144)): B.fence((s * a, -500), (s * b, -500))
        for x in (212, 425): B.wall(s * x - 1.3, s * x + 1.3, -557, -507, 104)
    # ---------------- 3 timber over the spawns: low at the back, rising towards the board, always above the sight line
    for y, z in ((-300, 126), (-131, 150), (40, 192)): B.box('tie beam', DARK, (-633, y - 7.6, z), (633, y + 7.6, z + 12))
    for x in range(-583, 600, 106):
        for (a, z), (b, w) in zip(((-558, 141), (-300, 141), (-131, 165)), ((-288, 141), (-119, 165), (52, 207))): B.pole('rafter', (x + r.uniform(-4, 4), a, z), (x + r.uniform(-4, 4), b, w), 3.2)
    for x in (-640, -320, 320, 640):
        for d in (-1, 1): B.pole('brace', (x + d * 5, -300, 104), (x + d * 25, -300, 127), 2.4, 5); B.pole('brace', (x + d * 5, 40, 206), (x + d * 34, 40, 235), 2.8, 5); B.pole('brace', (x + d * 5, -131, 206), (x + d * 34, -131, 235), 2.8, 5)
    for x, y in ((-530, -296), (212, -296), (-212, -127), (424, -127), (-106, -296)):      # sheets of canvas against the drip, laid over the rafters
        z = 145.5 if y < -200 else 169.5; e = 24.0 if y < -200 else 41.0; n = 171.0 if y < -200 else 167.0
        B.sheet('canvas', CANVAS, lambda u, v: (x - 58 + 116 * u + 2 * math.sin(v * 9), y + 4 + (n - 12) * v, z + e * v - 6.5 * math.sin(math.pi * u) * (1 + .3 * math.sin(v * 7))), 6, 5, (116, 160))
    # ---------------- 4 between the spawns: benches turned and pushed together, men's kit, beds on the floor, straw. Every group stands in a column that no spawn and no lane uses, so it may be longer than the 48 u between two rows
    def bench(x, y, L, yaw=0.0, *on):
        """on: (kit piece or 'pack', place along the seat, yaw to the bench, under the bench?)"""
        B.at(x, y, yaw); B.bench(-L / 2, L / 2, 0)
        for n, u, w, *low in on:
            z = .3 if low else 18.2; h = L / 2 - 20.4
            if low: u = math.copysign(18.3, u) if L > 80 else max(-h, min(h, u))      # between the legs
            if n == 'pack': B.pack(u, 0, z, -1 if x < 0 else 1, w, bool(low))
            else: B.put(n, u, .8 if n == 'tk_gasmask_de' else .9 if n == 'tk_respirator_gb' else 0, z + .2, w)
        B.at()
    # -- the rear block, British side
    bench(-398, -372, 58, 84, ('tk_respirator_gb', -14, 0), ('helmet_brodie', 12, 40)); bench(-322, -384, 56, 97, ('tk_cutters', 8, 0), ('pack', -12, 0, 1))      # cards on a case, under the left lamp
    B.case(-360, -379, 0, 32, 22, 21, 6, -1, KHAKI); B.at(-360, -379, 6); B.put('tk_mess_gb', -7, 1, 21.6, 20); B.put('tk_candle', 9, 4, 21.6); B.put('tk_bottle_gb', 9, -5, 21.6, 60); B.at()
    B.bed(-384, -221, -1, 88); B.at(); B.bed(-344, -224, -1, 94); B.at(); B.put('helmet_brodie', -365, -174, .3, 70); B.put('tk_respirator_gb', -413, -236, .3, 95)
    bench(-556, -384, 52, 24, ('pack', -8, 0), ('tk_bottle_gb', 14, 20)); B.bed(-556, -222, -1, 90); B.at()
    bench(-75, -383, 48, -20, ('tk_respirator_gb', 9, 0)); bench(-75, -211, 54, 6, ('pack', 14, 4)); bench(-74, -229, 50, -3, ('tk_bottle_gb', -15, 0)); bench(-238, -379, 46, 38, ('pack', 4, 0, 1)); bench(-238, -221, 46, -9, ('helmet_brodie', 8, 20), ('tk_respirator_gb', -12, 0))
    # -- German side
    B.at(429, -380, 7); B.table(0, 0, 58, 30); papers(-22, -11, 6, 10, 0); B.put('tk_candle', 20, 8, 30.2); B.put('tk_bottle_de', 15, -7, 30.2, 30); B.put('tk_flare_de', -10, 3, 30.5, 50); B.at()      # a map under the right lamp
    B.case(391, -351, 0, 17, 14, 17, 14, 1, FELD); B.case(467, -346, 0, 16, 15, 17, -4, 1)
    bench(84, -376, 50, 27, ('pack', -14, 0), ('tk_gasmask_de', 12, 0)); bench(138, -385, 48, -22, ('tk_bottle_de', -8, 0), ('pack', 6, 0, 1)); bench(108, -212, 100, 3, ('tk_gasmask_de', -30, 0), ('pack', 30, 2)); bench(106, -227, 92, -2, ('helmet_stahl', 12, 30), ('pack', -22, 5, 1))
    B.bed(302, -374, 1, 86); B.at(); bench(238, -372, 62, 92, ('tk_gasmask_de', -12, 0), ('pack', 14, 0, 1)); B.put('helmet_stahl', 271, -352, .2, 10)
    B.stack(262, -221, 36, 22, 2, 14.5); B.case(306, -226, 0, 34, 22, 15, 14, 1); B.put('tk_grenades_de', 263, -221, 29.7, 180); B.at(306, -226, 14); B.put('tk_club', 2, -3, 15.8, 12); B.at()
    bench(424, -222, 82, -15, ('pack', -24, 0), ('tk_gasmask_de', 20, 0)); bench(580, -377, 52, 31, ('tk_bottle_de', 9, 0), ('pack', -8, 0, 1)); bench(560, -222, 60, 88, ('helmet_stahl', 15, 0), ('pack', -12, 0)); B.bed(596, -222, 1, 91, 66, 24); B.at()
    # -- the front block, British side
    B.put('tl_brazier', -426, -40, .2, 20); bench(-458, -38, 60, 82, ('tk_respirator_gb', 14, 0), ('pack', -14, 0, 1)); bench(-392, -44, 58, 96, ('helmet_brodie', -14, 0), ('tk_mess_gb', 10, 90))      # round the brazier
    B.bed(-316, -44, -1, 92); B.at(); B.bed(-264, -42, -1, 85); B.at(); B.put('helmet_brodie', -290, 10, .3, 15); B.put('tk_rumjar', -290, -30, .2, 40)
    bench(-138, -36, 50, 26, ('pack', 9, 0)); bench(-84, -44, 48, -24, ('tk_bottle_gb', -10, 0), ('tk_respirator_gb', 10, 0)); bench(-556, -40, 50, -26, ('pack', 0, 4))
    B.at(-428, 111, -4); B.table(0, 0, 66, 26); papers(-12, -10, 14, 9, 7); B.put('tk_mess_gb', -23, 1, 30.2, 100); B.put('tk_candle', 24, 5, 30.2); B.at(); bench(-430, 136, 62, 3, ('tk_cutters', -14, 0))
    bench(-268, 118, 92, -14, ('tk_respirator_gb', -30, 0), ('pack', 26, 0), ('pack', -8, 0, 1)); bench(-136, 116, 66, 78, ('helmet_brodie', 16, 0), ('tk_respirator_gb', -14, 0)); B.case(-92, 122, 0, 34, 24, 17, -13, -1, KHAKI); B.at(-92, 122, -13); B.put('tk_bombs_mills', 0, 1, 17.8, 0); B.at(); bench(-556, 120, 52, 16, ('pack', -9, 0), ('helmet_brodie', 12, 0))
    # -- German side
    bench(74, -40, 50, -27, ('pack', 7, 0)); B.stack(75, 119, 38, 24, 2, 14.0); B.put('tk_mess_de', 74, 119, 28.9, 30); bench(238, -40, 58, 87, ('tk_gasmask_de', 14, 0), ('pack', -10, 0, 1)); bench(238, 121, 46, -36, ('tk_bottle_de', 8, 0), ('pack', -8, 0))
    for x in (330, 390): B.case(x, -40, 0, 15, 26, 14, 0, 1)      # a stretcher across two cases
    B.put('rk_stretcher', 360, -40, 13.3, 2)
    with B.mute(): B.soft('blanket', FELD, 372, -40, 19.8, 44, 20, 3.0, 2, 7, 4)
    B.put('rk_blanket', 374, -40, 18.3, 2)
    bench(360, 108, 98, -5, ('tk_gasmask_de', -32, 0), ('helmet_stahl', -8, 0), ('pack', 28, 0)); bench(362, 126, 88, -2, ('tk_club', 14, 0), ('pack', -24, 0, 1)); bench(556, -42, 56, 80, ('tk_gasmask_de', -12, 0), ('pack', 12, 0)); bench(556, 119, 52, -22, ('tk_bottle_de', -12, 0), ('pack', 7, 0, 1))
    for x, y, w in ((-128, -300, 90), (128, -300, 270), (-112, 40, 270), (110, 40, 90)): B.rack(x, y, w)      # arms in the middle of the hall
    for x, y, rx, ry, n in ((520, -350, 60, 50, 50), (-20, -400, 70, 40, 45), (-364, -222, 52, 46, 95), (-556, -222, 26, 42, 45), (302, -374, 34, 44, 60), (596, -222, 26, 42, 45), (-290, -42, 48, 42, 85), (-100, -380, 90, 24, 50), (110, -376, 56, 30, 45), (-300, -420, 110, 18, 40), (250, -424, 120, 16, 40), (-80, -224, 40, 30, 40), (420, -230, 60, 26, 40), (-440, -40, 40, 36, 35), (90, 30, 60, 40, 40), (580, 60, 40, 60, 40), (-560, 40, 40, 70, 45), (370, 30, 60, 60, 45), (0, -300, 40, 100, 45), (-600, -330, 30, 60, 35), (660, -170, 26, 40, 40), (-664, -170, 26, 40, 40), (690, -360, 40, 26, 40), (-690, -360, 40, 26, 40)): B.straw(x, y, rx, ry, int(n * 1.5))
    for x0, y0, x1, y1 in ((-12, -420, 8, 180), (188, -430, 184, 240), (-184, 236, -190, -430), (500, -430, 502, 236), (-500, 230, -504, -430), (-600, 232, 600, 236), (590, 186, -590, 184), (640, 158, 720, 128), (-640, 158, -720, 128), (-280, -428, -420, -436), (0, 180, 60, 280), (520, 240, 610, 300), (-520, 240, -610, 300)): B.prints(x0, y0, x1, y1)
    for x0, y0, x1, y1, w in ((188, -436, 190, -330, 22), (186, -300, 190, -90, 26), (190, -60, 186, 170, 20), (-188, -432, -186, -250, 26), (-190, -215, -188, 30, 20), (-186, 60, -190, 176, 28), (500, -430, 503, -250, 28), (502, -210, 498, -20, 20), (499, 20, 502, 178, 24), (-502, -436, -499, -300, 22), (-498, -270, -503, -60, 26), (-500, -30, -500, 176, 22),
                              (-590, 206, -330, 212, 30), (-300, 208, -40, 214, 24), (30, 212, 300, 206, 28), (340, 210, 600, 208, 26), (610, 196, 716, 134, 30), (-610, 196, -716, 134, 30), (-430, -448, -250, -444, 24), (270, -446, 470, -450, 26)): B.trod('mud', MUD, x0, y0, x1, y1, w, .42, .75 if y0 > 190 and abs(x1) < 610 else .26)      # the ways, brown from boots
    for x0, y0, x1, y1, w in ((492, -404, 510, -318, 34), (-506, -196, -494, -104, 32), (176, -262, 200, -176, 32), (-176, -404, -200, -330, 30), (508, 60, 494, 150, 34), (-30, -270, 26, -262, 30), (-26, 96, 30, 104, 30), (-600, 60, -596, 128, 30), (196, 60, 180, 140, 30)): B.trod('sacking', SACK if x0 % 3 else CLOTH, x0, y0, x1, y1, w, .12, 1.0 if abs(x0) < 40 else .48, 11.0)      # old sacking laid down where it is wettest
    for i in range(26): x, y = r.choice((-1, 1)) * r.uniform(60, 600), r.choice((r.uniform(255, 300), r.uniform(385, 470), r.uniform(-410, 150))); q = r.uniform(3, 4.5); B.at(x, y, r.uniform(0, 90)); B.quad(CANVAS, [(-q, -q * 1.4, .5), (q, -q * 1.4, .3), (q, q * 1.4, .55), (-q, q * 1.4, .35)], [(0, 0), (.1, 0), (.1, .15), (0, .15)]); B.note('paper', [(-q, -q, .3), (q, q, .55)]); B.at()
    # the two lamps: a pole laid across two rafters, a wire, a lantern with the light in its glass
    for x, a, b in ((-360, -377, -259), (440, 366, 482)): B.pole('lamp pole', (a, -380, 136), (b, -380, 136), 2.2); B.box('lamp wire', TAR, (x - .3, -380.3, 116), (x + .3, -379.7, 136), 0, 'zZ'); B.put('tl_lantern', x, -380, 104, 25)
    for s in (-1, 1):      # a low partition between the two blocks, behind the row of old benches
        for a, b in ((54, 156), (222, 298), (376, 466), (536, 606)): B.fence((s * a, -152), (s * b, -152), 36)
    # ---------------- 5 in front, below the board: the model of the front, staff tables, low partitions
    B.table(0, 354, 150, 78, 0, 22)      # (24 Dec: 24 u nearer to the board: the team menu's line-up stands in front of it, patch_start.py)
    for a, b in (((-75.4, 290.6), (75.4, 294)), ((-75.4, 366), (75.4, 369.4)), ((-75.4, 294), (-72, 366)), ((72, 294), (75.4, 366))): B.drawn('sand table', DARK, (*a, 19.6), (*b, 28))
    for s in (-1, 1):
        for a, b in (((s * 176, 262), (s * 238, 262)), ((s * 362, 262), (s * 474, 262)), ((s * 474, 268), (s * 474, 344)), ((s * 560, 262), (s * 628, 262))): B.fence(a, b, 38)
        B.table(s * 172, 330, 84, 32, 0); lo, hi = sorted((s * 174, s * 222)); B.bench(lo, hi, 299, r.uniform(-3, 3)); B.bench(*sorted((s * 134, s * 206)), 358, r.uniform(-3, 3))
        B.table(s * 562, 340, 40, 74); seat(s * 526, 330, s * 512, 346, 12); seat(s * 524, 364, s * 510, 378, -9)
        B.table(s * 440, 440, 72, 30); B.bench(*sorted((s * 408, s * 472)), 412, r.uniform(-3, 3))
        papers(s * 172 - 24, 318, s * 172 + 24, 342, 5 * s); B.drawn('papers', CANVAS, (0, 0, 30), (1, 1, 30.3)); B.put('rk_rifle_%s_lie' % ('gb' if s < 0 else 'de'), s * 440, 448, 30.15, 90 - 90 * s + 2); B.put('rk_oilkit_' + ('gb' if s < 0 else 'de'), s * 441, 433, 30.15, 4 * s)      # the armourer's table
        B.stack(s * 676, 478, 46, 20, 4, 14.6); B.stack(s * 672, 503, 38, 18, 3, 13); B.stack(s * 700, 449, 26, 20, 2, 14); B.stack(s * 566, 404, 46, 20, 2, 15); B.stack(s * 568, 428, 44, 20, 3, 15)
        # stores banked up under the board, never higher than its foot
        x = 82
        while x < 590:
            w = r.uniform(34, 46); n = r.choice((1, 2, 3, 3, 2))
            if r.random() > .12: B.stack(s * (x + w / 2), 501 + r.uniform(-4, 4), w, 24, n)
            x += w + r.uniform(3, 9)
        B.stack(s * 243, 316, 28, 22, 2); B.stack(s * 436, 316, 44, 26, 3, 15); B.stack(s * 392, 318, 34, 24, 2)
    # the board: its old mesh looks at the wall behind it (its one drawn face is wound the wrong way round), the CS2 picture brief2 of 23 Dec 2026 shows a bare wall there. The same picture, facing the room, in a frame
    c = [(-550, 573.4, 60), (550, 573.4, 60), (550, 573.4, 320), (-550, 573.4, 320)]; B.quad(BOARD, c, [((x + 550) / 1100, 1 - (z - 60) / 260) for x, _, z in c])
    for lo, hi in (((-556, 570.5, 55), (556, 574.5, 60.5)), ((-556, 570.5, 319.5), (556, 574.5, 325)), ((-556, 570.5, 60.5), (-549.5, 574.5, 319.5)), ((549.5, 570.5, 60.5), (556, 574.5, 319.5))): B.box('board frame', WARM, lo, hi, 0, 'Y')
    # ---------------- 6 boards on the lanes, trodden loose
    for x in range(-600, 600, 100): B.box('floor board', WARM, (x + 2, 190, 0), (x + 99, 207, .7), r.uniform(-.7, .7), 'z'); B.box('floor board', DARK, (x + 2, 210, 0), (x + 99, 227, .7), r.uniform(-.7, .7), 'z')
    for y in range(-430, 80, 101): B.box('floor board', WARM, (-19, y, 0), (-1, y + 98, .7), r.uniform(-.8, .8), 'z'); B.box('floor board', DARK, (2, y, 0), (20, y + 98, .7), r.uniform(-.8, .8), 'z')
    for s, x, y, yaw in ((-1, 192, 276.5, 270), (1, 220, 276.5, 270), (-1, 415, 276.5, 270), (1, 372, 276.5, 270)): B.put('rk_rifle_%s_stand' % ('gb' if s < 0 else 'de'), s * x, y, 0, yaw)      # rifles leant against the partitions
    B.settle(); return B


def weld(f):
    """[(corners, uvs)] -> points, uvs, faces, normals: corners with the same place and picture become one, so cloth, sacks and logs are shaded round and boxes keep their edges"""
    K, P, U, F, A = {}, [], [], [], []
    for c, u in f:
        c = np.array(c); n = np.cross(c[2] - c[0], c[3] - c[1]); g = n @ (.31, .23, 1.0) > 0; q = []
        for p, w in zip(c, u):
            k = (*np.round(p, 3), *np.round(w, 4), g)
            if k not in K or K[k] in q: K[k] = len(P); P.append(p.tolist()); U.append(w)
            q.append(K[k])
        F.append(q); A.append(n)
    N = np.zeros((len(P), 3))
    for q, n in zip(F, A): N[q] += n
    return P, U, F, N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-9)


m = lambda n: 'models/tw/%s/%s.vmdl' % (n, n.split('/')[-1])
def props():
    """(model, (x, y, height over the floor), yaw): only models that have the fog-free "room" skin already (tools/build_step28.py, tools/build_step32.py)"""
    P = []; add = lambda n, x, y, z=0.0, a=0.0: P.append((m(n), (float(x), float(y), float(z)), float(a)))
    for s, g in ((-1, 'gb'), (1, 'de')):
        cr, h = ('crate_long', 14.8) if g == 'gb' else ('crate_german', 14.8); hel = 'helmet_brodie' if g == 'gb' else 'helmet_stahl'; hz = 0.0
        # stores round the posts between the rows
        add(cr, s * 288, -300, 0, 3); add(cr, s * 290, -300, h, -4); add('rk_barrel', s * 345, -299, 0, 40 * s); add('rk_sacks', s * 289, -300, 2 * h + .3, 3)
        add('crate_shells', s * 293, 40, 0, 2); add('crate_shells', s * 292, 41, 12.9, -5); add(cr, s * 354, 40, 0, 5 * s); add('tl_bucket', s * 352, 40, h, 30)
        add('rk_sacks', s * 349, -131, 0, 1); add('rk_sacks', s * 349, -130, 10.2, 179)
        # side rooms: magazine at the north end, brazier and lantern in the middle ones
        add('tl_brazier', s * 676, -106, .2, 30); add('tl_lantern', s * 668, 92, 30.1, 20)
        add('crate_medical', s * 690, -230, 0, 90 + 5 * s)
        # in front, all under the board's foot
        add('tl_lantern', s * 206, 336, 30.1, 10); add('rk_reel', s * 520, 440, 0, 80); add('tl_lantern', s * 562, 366, 30.1, 0)
        add('tk_mess_' + g, s * 560, 318, 30.2, 90 * s); add('tk_flare_' + g, s * 554, 341, 30.2, 70); add('crate_medical', s * 566, 462, 0, 7)
        add('rk_barrel', s * 330, 466, 0, 15); add('rk_barrel', s * 358, 470, 0, 70); add('rk_sacks', s * 128, 462, 0, 8); add('rk_sacks', s * 129, 462, 10.2, 176); add('rk_sacks', s * 236, 464, 0, -6)
        for x in (106, 212, 477): add('tl_lantern', s * x, -300, 113.7, 15 + x)      # under the first tie beam
        # kit on the old benches between the blocks, on the stacks at the posts, on the staff's tables
        gas, bot, pile = ('tk_respirator_gb', 'tk_bottle_gb', 'tk_bombs_mills') if g == 'gb' else ('tk_gasmask_de', 'tk_bottle_de', 'tk_grenades_de')
        add(gas, s * 552, -130, 18.7, 0 if s < 0 else 180); add(bot, s * 410, -130, 18.7, 15); add(gas, s * 228, -130, 18.7, 180 if s < 0 else 0); add(hel, s * 92, -130, 18.7 + hz, 50)
        add(gas, s * 292, 41, 25.9, 30); add(pile, s * 362, 318, 0.3, 90); add('tk_candle', s * 160, 336, 30.2); add(bot, s * 186, 322, 30.4, 40); add('tk_candle', s * 469, 433, 30.2); add('tk_mess_' + g, s * 413, 431, 30.3, 15)
    return P + [(m(n), (x, y, z), a) for n, x, y, z, a in _built().p]


@functools.lru_cache(1)
def _built(): return build()      # for props() only: who wants to change a Build makes his own


def pieces():
    """[(what, lo, hi)] of all new things, floor heights: timbers from build(), props are measured by the caller"""
    return build().b
