"""mg_monsoon briefing rooms, the surfaces (round 7 job F, plan PLAN_R7 item 6, 22 Dec 2026): what make_map.lobby() builds as world
meshes when mv_lobby.R7 is on. The models that stand in the rooms are tools/p_lobby.py; sizes, lights and the dressing list are in
tools/mv_lobby.py.

  shell(team)       the room's sealed inward box (as before: floor, ceiling, four walls), with laid texcoords and the side's materials
  trim_mesh(b, k)   one box of mv_lobby.trim(): grain along its longest side, sawn ends on end grain. The old boxes used a planar
                    projection on hrts2_wood_timber_framing_01, a trim sheet whose top fifth is blank grey and fresh-cut wood: that was
                    the pale blocks on every post and beam
  extras(team)      one merged non-solid mesh (physics none): CT floor boards in one direction, board lining, PSP roof, joists, wall posts;
                    T dug earth walls with real relief; both: mud tracks from the door to the banner (Valve's static overlays)
All random draws come from this module's own streams; nothing else in the map moves. AI-generated (Claude) for skink52. Rendered offline
only: not compiled, not seen in game.
"""
import numpy as np
import vmesh, stock
import mv_lobby as LB
from noise import fbm

STK = 'materials/models/mv/stock/'
WD = 'materials/de_train/hr_train_s2/wood/'
# CS2's board, timber, earth, thatch and reed textures under darker, browner tints (stock.py's CUSTOM copies, written by stock.ensure): the outside is 0.2-0.4
# bright, so the rooms must not be
TIMBER, FLOOR_A, FLOOR_B, LINING, LINING_D, EARTH, MUD, THATCH, REED = OURS = [STK + 'lobby_%s.vmat' % k for k in ('timber', 'floor_a', 'floor_b', 'lining', 'lining_d', 'earth', 'mud', 'thatch', 'reed')]
AN = 'materials/de_ancient/hr_ancient_'
_BC, _BN = WD + 'hrts2_wood_floor_boards_02_color_psd_54447bbd', WD + 'hrts2_wood_floor_boards_02_normal_psd_651e3e65'
CUSTOM = {'lobby_timber': dict(c=WD + 'hrts2_wood_timber_framing_01_color_psd_d556a969', n=WD + 'hrts2_wood_timber_framing_01_normal_psd_54807566', tint=(0.62, 0.54, 0.45), rough=0.85),
          'lobby_floor_a': dict(c=_BC, n=_BN, tint=(0.50, 0.43, 0.35), rough=0.72), 'lobby_floor_b': dict(c=_BC, n=_BN, tint=(0.60, 0.50, 0.39), rough=0.76),
          'lobby_lining': dict(c=_BC, n=_BN, tint=(0.68, 0.60, 0.50), rough=0.86), 'lobby_lining_d': dict(c=_BC, n=_BN, tint=(0.56, 0.50, 0.42), rough=0.86),
          'lobby_crack': dict(c='materials/pbr_defaults/default_cloth001_color_psd_e8be67f8', n='materials/pbr_defaults/default_cloth001_normal_psd_a04b35dd', tint=(0.17, 0.15, 0.12), rough=0.98),
          'lobby_earth': dict(c='materials/de_dust/hr_dust/hr_dust_ground_dirt_rough_01_color_tga_ab018d30', n='materials/de_dust/hr_dust/hr_dust_ground_dirt_rough_01_normal_tga_79d11f', tint=(0.66, 0.58, 0.50), rough=0.96),
          'lobby_mud': dict(c=AN + 'ground_dirt_04_color_tga_e09c2840', n=AN + 'ground_dirt_04_normal_tga_da04f042', tint=(0.84, 0.78, 0.70), rough=0.88),
          'lobby_thatch': dict(c=AN + 'roof_thatch_01_color_tga_a9c1f8df', n=AN + 'roof_thatch_01_normal_tga_9df9faec', tint=(0.80, 0.70, 0.54), rough=0.95),
          'lobby_reed': dict(c=AN + 'ceiling_wood_01_color_tga_1d3abad7', n=AN + 'ceiling_wood_01_normal_tga_4c2a480d', tint=(0.66, 0.57, 0.41), rough=0.90)}
stock.CUSTOM.update(CUSTOM)
BAGS = STK + 'lobby_crack.vmat'                                  # what shows between the bags: old sacking in the dark
PSP = 'materials/models/mv/tile/mv_psp.vmat'
STEPS = 'materials/de_overpass/nature/dirt_footsteps_overlay_1.vmat'
DEBRIS, BORDER = 'materials/shared_base/overlay/overlay_ground_dirt_debris_01.vmat', 'materials/shared_base/overlay/overlay_ground_border_dirt_01.vmat'
for _m, _s in ((TIMBER, (1024, 1024)), (FLOOR_A, (1024, 512)), (FLOOR_B, (1024, 512)), (LINING, (1024, 512)), (LINING_D, (1024, 512)), (BAGS, (1024, 1024)), (PSP, (1024, 1024)), (EARTH, (1024, 1024)), (MUD, (1024, 1024)),
               (THATCH, (1024, 1024)), (REED, (1024, 1024)), (STEPS, (2048, 2048)), (DEBRIS, (2048, 2048)), (BORDER, (2048, 512))): vmesh.TEX_SIZE.setdefault(_m, _s)

# the timber sheet (v from the top, of 1024 rows): whole beam faces between its light arrises, and the sawn ends (u0, u1, v0, v1)
STRIPS = [(228, 316), (410, 462), (500, 556), (564, 622), (630, 685), (740, 830), (836, 926), (932, 1019)]
ENDS = [(0.004, 0.090, 0.030, 0.108), (0.098, 0.183, 0.030, 0.108), (0.292, 0.336, 0.030, 0.078), (0.350, 0.400, 0.030, 0.078)]
FACES = [[0, 3, 2, 1], [4, 5, 6, 7], [0, 1, 5, 4], [2, 3, 7, 6], [1, 2, 6, 5], [3, 0, 4, 7]]; NAX = [2, 2, 1, 1, 0, 0]
WALKED = {'ct': 192.0, 't': -192.0}           # x of the door / the tunnel mouth in the south wall
BOARD_DZ, TRACK_DZ = 0.5, 0.96                # floor boards and tracks over the floor plane (under the 1 u the spawn hulls start at)


class Soup:
    """faces for one polymesh"""
    def __init__(self): self.v, self.f, self.m, self.uv, self.t = [], [], [], [], []
    def quad(self, P, mat, uv, tint=None):
        i = len(self.v); self.v += [tuple(map(float, p)) for p in P]; self.f.append(list(range(i, i + len(P)))); self.m.append(mat); self.uv.append([tuple(map(float, q)) for q in uv])
        if tint is not None: self.t += [tuple(map(float, tint))] * len(P)
    def mesh(self, **k): return vmesh.polymesh_open(self.v, self.f, self.m, uvs=self.uv, tint=np.array(self.t) if self.t else None, **k)


def corners(b):
    x0, y0, z0, x1, y1, z1 = b
    return np.array([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], float)


def timber(S, b, seed, mat=TIMBER):
    """a squared timber: its grain runs along the longest side, each face is one beam face of the sheet, the ends are sawn wood"""
    V = corners(b); d = np.array(b[3:]) - np.array(b[:3]); a = int(np.argmax(d)); r = np.random.RandomState(seed % (2 ** 31))
    for loop, n in zip(FACES, NAX):
        P = V[loop]
        if n == a:
            u0, u1, v0, v1 = ENDS[r.randint(len(ENDS))]; p, q = [k for k in range(3) if k != n]
            uv = [(u0 + (c[p] - b[p]) / d[p] * (u1 - u0), v0 + (c[q] - b[q]) / d[q] * (v1 - v0)) for c in P]
        else:
            o = 3 - n - a; w = d[o]; fit = [s for s in STRIPS if (s[1] - s[0]) / 8.0 >= min(w, 10.5) * 0.8] or STRIPS; s0, s1 = fit[r.randint(len(fit))]
            k = (s1 - s0) / 1024.0 / w; off = r.rand(); fl = r.rand() < 0.5
            uv = [(c[a] * k + off, (s0 + ((c[o] - b[o]) if fl else (b[o] + w - c[o])) / w * (s1 - s0)) / 1024.0) for c in P]
        S.quad(P, mat, uv)


def planar(S, b, mat, su, sv, inward=False, faces=range(6), off=(0.0, 0.0)):
    """box faces with laid texcoords: u along the wall (or x), v down (or -y), su x sv u per repeat"""
    V = corners(b)
    for i in faces:
        loop = FACES[i][::-1] if inward else FACES[i]; n = NAX[i]; P = V[loop]
        S.quad(P, mat, [((c[0] if n else c[0]) / su + off[0] if n != 0 else c[1] / su + off[0], (-c[2] if n != 2 else -c[1]) / sv + off[1]) for c in P])


def boards(S, o, eu, ev, LU, LV, width, seed, mats, sheet=(100.0, 8), run=(110.0, 210.0), gap=0.35, skip=0.0):
    """a boarded surface: rows of boards along eu (faces eu x ev), staggered butt joints, each board its own piece of the sheet
    (sheet: u per repeat along the grain, boards across one repeat)"""
    o, eu, ev = (np.asarray(q, float) for q in (o, eu, ev)); r = np.random.RandomState(seed); n = max(1, int(round(LV / width))); w = LV / n
    for j in range(n):
        u = -r.uniform(0, run[1] * 0.8)
        while u < LU:
            L = r.uniform(*run); a, b = max(u, 0.0), min(u + L, LU); u += L
            if b - a < 6 or r.rand() < skip: continue
            a += gap / 2; b -= gap / 2; v0, v1 = j * w + gap / 2, (j + 1) * w - gap / 2; k = r.randint(sheet[1]); u0 = r.rand(); fl = r.rand() < 0.5
            P = [o + eu * a + ev * v0, o + eu * b + ev * v0, o + eu * b + ev * v1, o + eu * a + ev * v1]
            ua, ub = u0, u0 + (b - a) / sheet[0]
            if fl: ua, ub = ub, ua
            S.quad(P, mats[r.randint(len(mats))], [(ua, (k + 0.96) / sheet[1]), (ub, (k + 0.96) / sheet[1]), (ub, (k + 0.04) / sheet[1]), (ua, (k + 0.04) / sheet[1])])


def materials(out):
    """write the board and timber materials (and the shared texture copies they name) into an addon folder"""
    stock.ensure(out, OURS + [BAGS, PSP])


def shell(team):
    """the sealed inward box"""
    S = Soup(); b = LB.ROOMS[team]
    lay = dict(ct=((LINING_D, 100.0, 50.0), (LINING_D, 100.0, 50.0), (BAGS, 40.0, 40.0)), t=((MUD, 224.0, 224.0), (THATCH, 96.0, 96.0), (EARTH, 160.0, 160.0)))[team]
    for fs, (m, su, sv) in zip(((0,), (1,), (2, 3, 4, 5)), lay): planar(S, b, m, su, sv, True, fs)
    return S.mesh()


def trim_mesh(b, key, seed):
    """a mv_lobby.trim() box; key 'plank' (CT lining), 'mat' (T matting), 'timber', 'clip' (T: the pole frame's collision, drawn by lobby_t_frame)"""
    import mv_terrain as TER
    if key == 'clip': return vmesh.box_mesh(*b, TER.CLIP)
    S = Soup()
    if key == 'timber': timber(S, b, seed)
    elif key == 'mat': planar(S, b, REED, 116.0, 116.0, off=(0.13, (b[2] + LB.WALL_EMBED) / 116.0 + 0.02))
    else: planar(S, b, LINING, 128.0, 64.0, off=(seed * 0.37 % 1.0, 0.0))
    return S.mesh()


def tracks(S, team):
    """mud walked in from the door: boot prints up the middle of the spawn grid to the banner, fanning out along it, a litter of dirt at the
    door, and a dirt line at the foot of every wall. Valve's static overlays, darkened by their vertex tint"""
    x0, y0, z0, x1, y1, z1 = LB.ROOMS[team]; r = np.random.RandomState(dict(ct=9101, t=9102)[team]); r7 = np.random.RandomState(dict(ct=9111, t=9112)[team]); z = z0 + TRACK_DZ; dx = WALKED[team]; T = LB.WAINSCOT_T + LB.SKIRT[1]
    mud = dict(ct=(0.38, 0.33, 0.27), t=(0.34, 0.31, 0.27))[team]; dirt = dict(ct=(0.40, 0.37, 0.33), t=(0.40, 0.38, 0.35))[team]
    def patch(cx, cy, w, h, yaw, mat, tint, a=1.0, dz=0.0):
        c, s = np.cos(np.radians(yaw)), np.sin(np.radians(yaw)); P = [(cx + c * p - s * q, cy + s * p + c * q, z + dz) for p, q in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]
        if min(p[0] for p in P) < x0 + 12 or max(p[0] for p in P) > x1 - 12 or min(p[1] for p in P) < y0 + 10 or max(p[1] for p in P) > y1 - 10: return
        if mat != STEPS: S.quad(P, mat, [(0, 1), (1, 1), (1, 0), (0, 0)], tint + (a,)); return
        P = np.array(P); g = np.array([[0.0, r7.uniform(0.18, 0.34), r7.uniform(0.62, 0.80), 1.0] for _ in range(2)])     # (review) Valve's print sheet runs to its edge: each patch showed as a hard rectangle. 3 x 3 cells, clear at the rim
        at = lambda i, j: P[0] + (P[1] - P[0]) * g[0][i] + (P[3] - P[0]) * g[1][j]
        for i in range(3):
            for j in range(3):
                q = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]; k = 1 if (i, j) in ((2, 0), (0, 2)) else 0; q = q[k:] + q[:k]
                al = [a if m in (1, 2) and n in (1, 2) else 0.0 for m, n in q]; v = [at(m, n) for m, n in q]; uv = [(g[0][m], 1.0 - g[1][n]) for m, n in q]
                for t in ((0, 1, 2), (0, 2, 3)): S.quad([v[c] for c in t], mat, [uv[c] for c in t], tint + (1.0,)); S.t[-3:] = [tuple(tint) + (al[c],) for c in t]
    path = [(dx, y0 + 90), (dx * 0.72, y0 + 220), (dx * 0.4, y0 + 350), (dx * 0.15, y0 + 480), (0.0, y0 + 600), (0.0, y0 + 715)]
    for k, ((ax, ay), (bx, by)) in enumerate(zip(path[:-1], path[1:])):
        yaw = np.degrees(np.arctan2(by - ay, bx - ax)) - 90
        patch((ax + bx) / 2, (ay + by) / 2, 124, 150, yaw + r.uniform(-4, 4), STEPS, mud); patch((ax + bx) / 2 + 26, (ay + by) / 2 + 18, 112, 132, yaw + 180 + r.uniform(-9, 9), STEPS, mud, 0.8, 0.012)
    for s in (-1, 1):
        for k, (px, py) in enumerate(((150, 690), (280, 655), (410, 640), (530, 660), (610, 560), (640, 430))): patch(s * px, y0 + py, 124, 128, s * (-84 if k < 4 else 178) + r.uniform(-12, 12), STEPS, mud, 0.95 - 0.08 * k)
    for w, h, px, py in ((140, 104, dx, 78), (104, 88, dx + 34, 140), (112, 96, -40, 740)): patch(px, y0 + py, w, h, r.uniform(-14, 14), DEBRIS, dirt)
    for P0, al, inn, L in (((x0 + T, y0 + T), (1, 0), (0, 1), x1 - x0 - 2 * T), ((x1 - T, y0 + T), (0, 1), (-1, 0), y1 - y0 - 2 * T), ((x1 - T, y1 - T), (-1, 0), (0, -1), x1 - x0 - 2 * T), ((x0 + T, y1 - T), (0, -1), (1, 0), y1 - y0 - 2 * T)):
        P0, al, inn = (np.asarray(q, float) for q in (P0, al, inn)); n = int(round(L / 128.0)); w = [r.uniform(20, 34) for _ in range(n + 1)]; u = r.rand()
        for k in range(n):
            a, b = k * L / n, (k + 1) * L / n; q = [P0 + al * a + inn * w[k], P0 + al * a, P0 + al * b, P0 + al * b + inn * w[k + 1]]
            S.quad([(*c, z - 0.03) for c in (q[1], q[2], q[3], q[0])], BORDER, [(u + a / 128.0, 1.0), (u + b / 128.0, 1.0), (u + b / 128.0, 0.0), (u + a / 128.0, 0.0)], dirt + (1.0,))


def earth(S, team):
    """the dug walls above the matting: pick-cut earth, up to 9 u proud of the wall plane, flat behind the banner"""
    x0, y0, z0, x1, y1, z1 = LB.ROOMS[team]; bw = LB.BANNER_W / 2 + 14.0; za = z0 + LB.WAINSCOT_H - 3.0
    def wall(P0, along, inn, L, seed, zlo):
        P0, along, inn = (np.asarray(q, float) for q in (P0, along, inn)); nu, nv = max(4, int(round(L / 24.0))), max(3, int(round((z1 - zlo) / 22.0)))
        s, t = np.meshgrid(np.linspace(0, L, nu + 1), np.linspace(zlo, z1, nv + 1), indexing='ij')
        f = fbm(s / 95.0 + seed, t / 80.0, seed * 0.7, 4, seed=seed % 97); g = fbm(s / 30.0, t / 44.0, seed * 1.3, 2, seed=seed % 89)
        d = np.clip(4.2 + 5.5 * f + 2.6 * g, 0.7, 9.5); d[:, -1] = 0.7
        V = P0 + s[..., None] * along + d[..., None] * inn; V[..., 2] = t; i0 = len(S.v); S.v += [tuple(q) for q in V.reshape(-1, 3)]; ix = lambda a, b: i0 + a * (nv + 1) + b
        flip = np.dot(np.cross(along, (0, 0, 1.0)), inn) < 0
        for a in range(nu):
            for b in range(nv):
                q = [(a, b), (a + 1, b), (a + 1, b + 1), (a, b + 1)]; q = q[::-1] if flip else q
                S.f.append([ix(*c) for c in q]); S.m.append(EARTH); S.uv.append([((s[c] + d[c] * 0.6) / 160.0 + seed * 0.31, -(t[c]) / 160.0) for c in q])
    wall((x0, y0, 0), (0, 1, 0), (1, 0, 0), y1 - y0, 11, za); wall((x1, y0, 0), (0, 1, 0), (-1, 0, 0), y1 - y0, 23, za); wall((x0, y0, 0), (1, 0, 0), (0, 1, 0), x1 - x0, 37, za)
    wall((x0, y1, 0), (1, 0, 0), (0, -1, 0), x1 - bw, 41, za); wall((bw, y1, 0), (1, 0, 0), (0, -1, 0), x1 - bw, 43, za)


def extras(team):
    """-> [mesh, ...] the non-solid surfaces"""
    x0, y0, z0, x1, y1, z1 = LB.ROOMS[team]; T = LB.WAINSCOT_T; out = []
    if team == 'ct':
        S = Soup(); z = z0 + BOARD_DZ
        boards(S, (x1 - T, y0 + T, z), (0, 1, 0), (-1, 0, 0), y1 - y0 - 2 * T, x1 - x0 - 2 * T, 12.6, 9001, [FLOOR_A, FLOOR_A, FLOOR_A, FLOOR_B], (100.0, 8), (120, 230))
        za, hv = z0 + LB.WAINSCOT_H + LB.RAIL[0], z1 - 18.0 - (z0 + LB.WAINSCOT_H + LB.RAIL[0])                                # board lining over the rail: south wall, and the bays without bags
        boards(S, (x1, y0 + 1.6, za), (-1, 0, 0), (0, 0, 1), x1 - x0, hv, 9.6, 9002, [LINING, LINING_D, LINING_D], (100.0, 8), (90, 190))
        yw = LB.R7_WALL_POSTS
        boards(S, (x0 + 1.6, y0 + yw[2], za), (0, 1, 0), (0, 0, 1), y1 - (y0 + yw[2]), hv + 17, 9.6, 9003, [LINING, LINING_D, LINING_D], (100.0, 8), (90, 190))
        boards(S, (x1 - 1.6, y0 + yw[0], za), (0, -1, 0), (0, 0, 1), yw[0], hv + 17, 9.6, 9004, [LINING, LINING_D, LINING_D], (100.0, 8), (90, 190))
        r = np.random.RandomState(9005); n = int(round((y1 - y0) / 38.0)); w = (y1 - y0) / n                                                     # PSP over the joists: 38 u planks, six across the tile
        for j in range(n):
            x = x0 - r.uniform(0, 110)
            while x < x1:
                a, b = max(x, x0), min(x + 120.0, x1); x += 120.0
                if b - a < 5 or r.rand() < 0.03: continue
                ya, yb = y0 + j * w + 0.4, y0 + (j + 1) * w - 0.4; dz = 1.1 + 0.5 * (j % 2); k = r.randint(6); v = r.rand(); L = (b - a) / 228.0
                S.quad([(a, yb, z1 - dz), (b, yb, z1 - dz), (b, ya, z1 - dz), (a, ya, z1 - dz)], PSP, [((k + 1) / 6.0, v), ((k + 1) / 6.0, v + L), (k / 6.0, v + L), (k / 6.0, v)])
        jw, jd = LB.R7_JOIST
        for k, y in enumerate(LB.R7_JOIST_Y):
            for a, b in ((x0 - 1, x0 + 520), (x0 + 520, x1 - 500), (x1 - 500, x1 + 1)): timber(S, (a, y0 + y - jw / 2, z1 - jd, b, y0 + y + jw / 2, z1 - 0.5), 9100 + 7 * k + int(a) % 5)
        for k, y in enumerate(yw):
            for s, (a, b) in enumerate(((x0 - 1, x0 + T + 9), (x1 - T - 9, x1 + 1))): timber(S, (a, y0 + y - 7, z0 - 1, b, y0 + y + 7, z1 - jd + 1), 9200 + 3 * k + s)
        out.append(S.mesh())
    else:
        S = Soup(); earth(S, team); out.append(S.mesh(smooth=65))
        S = Soup(); r = np.random.RandomState(9301)                                                       # sitting mats before the banner, in three loose rows
        for j, y in enumerate((520.0, 585.0, 650.0)):
            for k in range(9):
                x = (k - 4) * 104.0 + r.uniform(-14, 14) + (j % 2) * 40 - 20
                if abs(x) < 62 or r.rand() < 0.12: continue                                               # the way to the banner stays open
                a = np.radians(r.uniform(-9, 9)); c, s = np.cos(a), np.sin(a); hx, hy = r.uniform(33, 39), r.uniform(19, 23); u, v = r.randint(3) / 3.0 + 0.02, r.randint(2) * 0.36 + 0.02; yy = y + r.uniform(-9, 9); z = z0 + 1.25 + 0.03 * k
                S.quad([(x + c * p - s * q, y0 + yy + s * p + c * q, z) for p, q in ((-hx, -hy), (hx, -hy), (hx, hy), (-hx, hy))], REED, [(u, v + 0.34), (u + 0.6, v + 0.34), (u + 0.6, v), (u, v)])
        out.append(S.mesh())
    D = Soup(); tracks(D, team); out.append(D.mesh())
    return out
