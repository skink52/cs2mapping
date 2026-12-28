"""play.py: everything of mg_coldfront that the game or the script reads: lobby and base spawns, flags, tanks, gunship, AA guns, racks, pools, sounds, warning lamps,
player clips, the fall zone, script and HUD entities, bot navigation.

  plan(C)   keeps spawns, racks, guns, tank parks and tank lanes free (C.reserve) before anybody builds
  build(C)  writes it all. Names: docs/SCRIPT_PLAN.md section 13; class and key forms from lab/map/make_map.py (ran in CS2) and monsoon mv_entities.py / make_map.py
Limits are in play_clips.py, bot navigation in play_nav.py, standing sound in play_sound.py. Models are stock stand-ins, with --own ours (ctx.MODELS); where the
parts of a tank, a gunship or a gun hang comes from models/*/parts.json. AI-generated (Claude) for skink52."""
import json, math, os, re
import numpy as np
import ctx as X
import own_addon
import play_clips, play_nav, play_sound
import shapes as S
import notices, props_in, room_sets, town_lamps, town_parts, town_rooms, vmesh

SIDES = {'west': 'w', 'east': 'e'}; CLS = {'w': 'info_player_counterterrorist', 'e': 'info_player_terrorist'}      # west = CT, east = T (src/10_util.js teamOfSide)
STORE = (-3000.0, -1600.0, -1084.0, 3000.0, 1600.0, -680.0)                          # dark closed room under the map: everything the script takes out later
FALL = (-640.0, -600.0); LOBBY_H = 200.0; TUBES = 3
SCENES = 440.0                                                                       # room behind the lobby spawns for team select, team intro and end of match


def tanks(C):
    """[(id, park)]: w1 is the first park of the west in the layout, w2 the second"""
    n, out = {}, []
    for p in C.d['tank_parks']: s = SIDES[p['side']]; n[s] = n.get(s, 0) + 1; out.append(('%s%d' % (s, n[s]), p))
    return out


def plan(C):
    def disc(at, r, tag): C.reserve(S.ngon(at, r, 8), tag)
    for f in C.d['flags']:
        disc(f['at'], 40, 'flag ' + f['id'])
        if len(f.get('pole', ())) == 2: disc(f['pole'], 24, 'flag pole ' + f['id'])
        for s in f['spawns']: disc(s['at'], 28, 'deploy ' + f['id'])
    for b in C.d['bases'].values():
        for s in b['spawns']: disc(s, 28, 'base spawn')
    for r in C.d['racks']: disc(r['at'], 48, r['id'])
    for a in C.d['aa']: disc(a['at'], 90, a['id'])
    for i, p in tanks(C): C.reserve(S.rect(p['at'], (340, 190), p['yaw']), 'tank park ' + i)
    ex = X.PROJECT + '/out/real/layout.json'                             # the exporter looks for the motorbikes' places (tools/export_layout.py bikes)
    for b in json.load(open(ex, encoding='utf8')).get('bikes', []) if os.path.exists(ex) else (): C.reserve(S.rect([float(v) for v in b['at'][:2]], (130, 74), float(b['yaw'])), 'bike park ' + b['id'])
    for r in C.d['tank_routes']:
        for a, b in zip(r['line'], r['line'][1:]): C.reserve(S.strip(a, b, 190, 60, 60), 'tank lane ' + r['id'])
    for l in C.d['lamps']: disc(l['at'], 16, l['id'])
    for s in C.d['nav']['strips']:
        for a, b in zip(s['line'], s['line'][1:]): C.reserve(S.strip(a, b, 64, 16, 16), 'walk')


# ---------------------------------------------------------------- the store and the lobby
class Store:
    """next free place in the store room"""
    def __init__(self, C): self.i = 0; self.big = 0; C.mesh(room_shape(STORE, 'black'), 'unlit', 'store/room', closed=False)
    def __call__(self): k = self.i; self.i += 1; return (STORE[0] + 60 + 48 * (k % 120), STORE[1] + 60 + 48 * (k // 120), STORE[2] + 60)
    def large(self): k = self.big; self.big += 1; return (-2400 + 1600 * (k % 4), 200 + 700 * (k // 4), STORE[2] + 130)


def room_shape(b, mat): v, f, m = X.P.box(b[:3], b[3:], mat); return v, [q[::-1] for q in f], m


SCENE_ROOM = {'team_select': (-178, -193, 109, 1), 'counterterrorist_team_intro': (-53, -64, 118, 109), 'terrorist_team_intro': (-53, -64, 118, 109), 'end_of_match': (-98, -300, 162, -90)}


HUD_COPIES = 32                                           # CONFIG.HUD.COPIES of the script: the men are spread over them, 2 a copy at 64 (docs/SCRIPT_HUD.md)


def lobby(C):
    """one closed room for each team; the engine spawns men here, the script sends them out (monsoon make_map.py lobby)"""
    C.scenes = []
    for side, b in C.d['bases'].items():
        s = SIDES[side]; a = np.array(b['lobby'], float); z = a[0][2]; x0, y0 = a[:, :2].min(0) - 72; x1, y1 = a[:, :2].max(0) + 72; back = y1; y1 += SCENES
        box = (x0, y0, z, x1, y1, z + LOBBY_H); c = ((x0 + x1) / 2, (y0 + back) / 2)
        briefing(C, s, box)
        for i, q in enumerate(b['lobby']):
            C.ent(CLS[s], (q[0], q[1], z + 8), (0, q[3], 0), key='lobby/%s/%d' % (s, i + 1), enabled='1', priority='0')
            C.ent('info_target', (q[0], q[1], z + 8), (0, q[3], 0), 'cf_lobby_%s_%d' % (s, i + 1))
        C.lobbies = getattr(C, 'lobbies', []) + [(s, box)]
        # a nav seed: the engine's player starts are in here, and without nav under them "Early Occupy Times" took 1,502 s of the compile (1.7 s with it, 23 Dec). Nobody can walk out,
        # and bots walk because of the real start in the base (below): bot_path_require_reachable_goal stays at CS2's 1
        X.G.nav_seed((c[0] - 24, c[1] - 24, z + 2, c[0] + 24, c[1] + 24, z + 34), X.GROUP, key='nav/lobby_' + s)
        # picture places of the game, turned 0; the room each one needs round it is SCENE_ROOM (docs/reference/cs2-gotchas.md l. 538)
        for cls, at in ((('counterterrorist_team_intro', (x0 + 90, back + 110, z)), ('team_select', (x1 - 130, back + 300, z + 7))) if s == 'w' else
            (('terrorist_team_intro', (x0 + 90, back + 110, z)), ('end_of_match', (x1 - 190, back + 370, z)))): C.ent(cls, at, (0, 0, 0), copy=True); C.scenes.append((cls, at, box))
    x, y, z = [(C.lobbies[0][1][k] + C.lobbies[0][1][k + 3]) / 2 for k in range(3)]; z = C.lobbies[0][1][5] - 40
    C.ent('point_script', (x, y, z), name='cf_script', cs_script='maps/scripts/%s.vjs' % X.NAME)
    # observable 0: with 1 a man who watches another one (dead, spectator, no side yet) keeps that man's panels on his screen until he reconnects (mg_monsoon, 26 Dec, two players)
    for k in range(1, HUD_COPIES + 1):
        C.ent('custom_hud_layout', (x - 80 + 16 * ((k - 1) % 8 + 1), y + 32 + 16 * ((k - 1) // 8), z), name='cf_hud' + ('' if k == 1 else '_%d' % k), layout='panorama/layout/custom_game/%s.vxml' % X.NAME,
            observable='0')
    C.ent('info_map_parameters', (x, y - 32, z), name='cf_params', buying='3', usenormalspawnsfordm='1', disableautogenerateddmspawns='1')


# ---------------------------------------------------------------- the two waiting rooms: a barracks cellar in the west, a command bunker in the east
BAY, DADO, BEAM = (12.0, 206.0, 388.0, 594.0, 788.0), 52.0, 16.0      # middles of the piers along y from the south wall, height of the oil paint, depth of the beams
LAMPS = ((296, 172, 27, 3800), (440, 548, 27, 3800), (0, 0, 40, 2600))      # x, y in the room, drop, lumens: over the men, over the picture places, over the map table (its place: TABLE)
TABLE = {'w': (262.0, 706.0), 'e': (118.0, 690.0)}
MORE = {'ammocrate': ('generic/ammo_crate_01/ammo_crate_01', 0, (-15.3, -45, 0), (15.3, 45, 22.3), 1913),
         'footlocker': ('props/coop_cementplant/coop_foot_locker/coop_foot_locker_closed', 90, (-24.9, -12.1, 0), (24.9, 14.7, 24.4), 1458), 'extinguisher': ('generic/fire_extinguisher_01/fire_extinguisher_01', 90, (-7.1, -3.8, 0), (6, 3.8, 25), 2218)}


class Den:
    """what town_rooms.Spot, room_sets and props_in want to know of a room, for a room outside the town"""
    def __init__(self, C, K, s, box):
        self.C, self.K, self.z, self.key, self.r, self.have, self.F, self.id, self.high, self.used, self.upper = C, K, box[2], 'lobby_' + s, C.rng('lobby/' + s), [], self, 'lobby_' + s, LOBBY_H, [], False
        x0, y0, x1, y1 = box[0], box[1], box[3], box[4]; z = box[2]; q = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]; side = lambda a, b: town_parts.Side(q[a], q[b], z)
        self.w, self.d = x1 - x0, y1 - y0; self.walls = dict(n=side(3, 2), s=side(1, 0), e=side(2, 1), w=side(0, 3)); self.at = lambda x, y: (x0 + x, y0 + y); self.paper = ([], [], [])
    def on(self, wall, at):
        """a place on a wall: at = x or y in the room"""
        return town_rooms.Spot(self, self.walls[wall], at if wall in 'nw' else (self.w if wall == 's' else self.d) - at)
    def sheet(self, name, pts):
        """a notice (tools/gen/notices.py) on four corners, the lower left one first"""
        V, F, U = self.paper; o = len(V); u0, v0, u1, v1 = notices.uv(name); V += [tuple(round(float(c), 4) for c in p) for p in pts]; F.append([o, o + 1, o + 2, o + 3]); U.append([(u0, v1), (u1, v1), (u1, v0), (u0, v0)])
    def pin(self, name, wall, at, z, k=1.0, d=1.0):
        P = self.on(wall, at); w, h = [c * k / 2 for c in notices.CELL[name][2:]]; self.sheet(name, [P.sd.P(P.s + a, d, z + b) for a, b in ((-w, -h), (w, -h), (w, h), (-w, h))])


def shell(R, K, up, low, floor, ceiling, line):
    """floor, ceiling and walls in bays, all corners shared; the walls change their paint at DADO. Piers and beams stand in front"""
    x0, y0 = R.at(0, 0); z = R.z; X_, Y_, Z_ = (0.0, R.w / 2, R.w), (0.0, 206.0, 400.0, 594.0, R.d), (0.0, DADO, LOBBY_H); v, f, m, ix = [], [], [], {}
    def P(*c):
        if c not in ix: ix[c] = len(v); v.append((x0 + c[0], y0 + c[1], z + c[2]))
        return ix[c]
    def quad(*c, mat): f.append([P(*q) for q in c]); m.append(mat)
    for a, b in zip(X_, X_[1:]):
        for c, d in zip(Y_, Y_[1:]): quad((a, c, 0.0), (b, c, 0.0), (b, d, 0.0), (a, d, 0.0), mat=floor); quad((a, d, LOBBY_H), (b, d, LOBBY_H), (b, c, LOBBY_H), (a, c, LOBBY_H), mat=ceiling)
    for lo, hi, mat in zip(Z_, Z_[1:], (low, up)):
        for a, b in zip(X_, X_[1:]): quad((b, 0.0, lo), (a, 0.0, lo), (a, 0.0, hi), (b, 0.0, hi), mat=mat); quad((a, R.d, lo), (b, R.d, lo), (b, R.d, hi), (a, R.d, hi), mat=mat)
        for a, b in zip(Y_, Y_[1:]): quad((0.0, a, lo), (0.0, b, lo), (0.0, b, hi), (0.0, a, hi), mat=mat); quad((R.w, b, lo), (R.w, a, lo), (R.w, a, hi), (R.w, b, hi), mat=mat)
    R.C.mesh((v, f, m), 'world', 'lobby/%s/room' % R.key[-1], closed=False)
    for wall in 'nsew':
        sd = R.walls[wall]; sd_box = lambda *a, **k: K.add('trim', sd.box(*a, **k)); cuts = [0.0] + [q for y in BAY for q in (y - 12, y + 12)] + [sd.L] if wall in 'ew' else [0.0, sd.L]; cuts = sorted({min(max(c, 0.0), sd.L) for c in cuts}); step = 2 if wall in 'ew' else 1
        for a, b in list(zip(cuts, cuts[1:]))[1 if wall in 'ew' else 0::step]: sd_box(a, b, 0, 1.0, 0, 5, line, 'bulr'); sd_box(a, b, 0, .5, DADO - 1.2, DADO + 1.2, line, 'blr')      # skirting, the line over the paint
        if wall in 'ew':
            for y in BAY: sd_box(y - 12, y + 12, 0, 10, 0, DADO, low, 'but'); sd_box(y - 12, y + 12, 0, 10, DADO, LOBBY_H - BEAM, up, 'but')
    for x in (196.0, 396.0):                                                    # two columns under the middle beam, between the men and the picture places
        c = lambda h, m, z0: K.add('detail', S.prism(S.rect(R.at(x, BAY[2]), (h, h)), z + z0[0], z + z0[1], m)); c(25, line, (0, 5)); c(24, low, (5, DADO - 1)); c(24.8, line, (DADO - 1, DADO + 1)); c(24, up, (DADO + 1, LOBBY_H - BEAM + .5))
    for y in BAY: K.add('trim', R.walls['w'].box(y - 12, y + 12, 0, R.w, LOBBY_H - BEAM, LOBBY_H, ceiling, 'btf'))


def tube(K, a, b, r, mat, n=10):
    """a pipe along x or y"""
    d = 0 if abs(a[0] - b[0]) > abs(a[1] - b[1]) else 1; a, b = sorted((a, b), key=lambda p: p[d])
    ring = lambda p: [(p[0], p[1] + r * math.cos(t), p[2] + r * math.sin(t)) if d == 0 else (p[0] + r * math.sin(t), p[1], p[2] + r * math.cos(t)) for t in [2 * math.pi * k / n for k in range(n)]]; K.add('trim', town_parts.loft([ring(a), ring(b)], [mat] * n, (mat, mat)))


def steel_door(R, wall, at, leaf):
    P = R.on(wall, at); [P.box(x - 2.5, x + 2.5, 0, 3, 0, 92, 'gutter', 'bu') for x in (-23, 23)]; P.box(-25.5, 25.5, 0, 3, 92, 97, 'gutter', 'b'); P.box(-20.5, 20.5, 0, 1.4, 0, 92, leaf, 'btu')
    for z in (22, 70): P.box(-19, 19, 1.4, 2.2, z - 1.5, z + 1.5, 'gutter', 'b')
    P.box(13, 17, 1.4, 2, 40, 50, 'iron', 'b'); P.box(9, 16, 2, 4.2, 45, 46.4, 'iron', 'b'); [P.box(-22, -19, 1.4, 3.8, z - 3, z + 3, 'iron', 'b') for z in (14, 78)]


def flat_plan(R, P, x, d, w, h, z):
    """the town plan flat on a table, to be read from the room"""
    c, u, n = P.xy(x, d), P.sd.u, P.sd.n; R.sheet('plan', [(c[0] + u[0] * a - n[0] * b, c[1] + u[1] * a - n[1] * b, R.z + z) for a, b in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))])


def big_plan(R, wall, at, z, w, moves):
    """the town plan on a board over the whole middle of a wall, with what each side means to do; moves = [(x0, z0, x1, z1, colour)] from the middle of the sheet"""
    P = R.on(wall, at); h = w * 40 / 46; P.box(-w / 2 - 5, w / 2 + 5, 0, 1.6, z - h / 2 - 5, z + h / 2 + 5, 'planks_d', 'b', 'detail'); R.pin('plan', wall, at, z, w / 46, 1.9); s = P.sd
    for a, b, c, d, mat in moves:
        L = math.hypot(c - a, d - b); u, n = ((c - a) / L, (d - b) / L), (-(d - b) / L, (c - a) / L); R.K.add('trim', s.bar(P.s + a, z + b, P.s + c - u[0] * 4, z + d - u[1] * 4, 1.7, 2.5, mat, 1.95))
        R.K.add('trim', s.plate([(P.s + c, z + d), (P.s + c - u[0] * 6 + n[0] * 3.4, z + d - u[1] * 6 + n[1] * 3.4), (P.s + c - u[0] * 6 - n[0] * 3.4, z + d - u[1] * 6 - n[1] * 3.4)], 1.95, 2.6, mat))


def chalk(R, P, w, z0, z1):
    """a blackboard with a sketch of two roads, a few crosses and arrows; ledge, chalk and sponge under it"""
    P.box(-w / 2 - 3, w / 2 + 3, 0, 1.8, z0 - 3, z1 + 3, 'planks_d', 'b', 'detail'); P.box(-w / 2, w / 2, 1.8, 2.1, z0, z1, 'soot', 'be'); P.box(-w / 2, w / 2, 1.8, 5, z0 - 3, z0 - 2, 'planks_d', 'b'); s, o, m = P.sd, P.s, (z0 + z1) / 2
    line = lambda a, b, c, d, t=.55: R.K.add('trim', s.bar(o + a, m + b, o + c, m + d, t, 2.25, 'white', 2.1))
    k = w / 90; path = [(-38, -12), (-20, -6), (-4, -9), (12, 2), (38, 6)]; [line(a * k, b, c * k, d) for (a, b), (c, d) in zip(path, path[1:])]; [line(a * k + 1, b + 5, c * k + 1, d + 5) for (a, b), (c, d) in zip(path, path[1:])]
    for x, y in ((-24, 10), (6, 14), (22, -8), (30, 17)): line(x * k - 2, y - 2, x * k + 2, y + 2); line(x * k - 2, y + 2, x * k + 2, y - 2)
    for a, b, c, d in ((-34, 16, -14, 3), (-10, -20, 10, -9)): line(a * k, b, c * k, d, .8); line(c * k, d, c * k - 4, d + (3.6 if b > d else -.6), .8); line(c * k, d, c * k - 2.4, d - (-4.4 if b > d else 4.4), .8)
    P.box(-10, -7.4, 2.2, 3.2, z0 - 2, z0 - 1.2, 'white', 'u'); P.box(14, 20, 2.2, 4.8, z0 - 2, z0 + .6, 'yellow', 'u')


def briefing(C, s, box):
    """everything in a waiting room: seen from the lobby spawns at eye height behind the class menu, and behind the victors at the end. Clear of the men, of SCENE_ROOM and of the HUD's things under the beams;
    at most 60 props, all static. The lamps are the town's kind (town_lamps.light): baked with shadows, one live light without for the men"""
    for n, (p, front, lo, hi, tris) in MORE.items(): room_sets.facts().setdefault(n, (lo, hi, tris)); room_sets.PROPS.setdefault(n, (p, front))
    west = s == 'w'; K = town_parts.Kit(C, 'lobby/%s/trim' % s, (0.0, 1.0)); O = town_parts.Kit(C, 'lobby/%s/pipes' % s, (0.0, 1.0), 50); R = Den(C, K, s, box); on, pin, r = R.on, R.pin, R.r; S_, I = room_sets, props_in
    shell(R, K, *(('w_cream', 'steel', 'quarry', 'w_white', 'timber') if west else ('concrete', 'sh_brown', 'lino_g', 'slabs', 'iron')))
    tx, ty = TABLE[s]; table = on('n', tx)
    def bags(P, x, d, z, n=2):
        for i in range(n): I.own(P, 'sack', x + 19 * i, d, z, 1.0, r.uniform(-9, 9), False, '118 122 84' if west else '132 126 104')
    def rack(P, garb, w=60):                                                   # hook board with coats, a bench under it
        S_.pegs(P, 74, w); [S_.wear(P, n, x, 77, t, r.uniform(-6, 6)) for n, x, t in garb]; S_.bench(P)
    def locker_row(ats, wall):
        for a in ats: on(wall, a).prop('lockers', 0, 9.5, 0, 0, tint='150 168 140' if west else '150 158 168')
    def board(x):                                                              # radio and telephone rack, its cables up the wall
        P = on('n', x); I.own(P, 'switchboard'); [P.box(a - .6, a + .6, 0, 1.3, 82, LOBBY_H - BEAM, 'soot', 'btu') for a in (-15, -12.6, -10.2, 13)]
        for z in (112, 148): P.box(-17, -8, 0, 1.8, z, z + 1.2, 'gutter', 'b')
    # the map table: chairs, the plan, lamp over it
    table.prop('worktable', 0, R.d - ty, 0, 0, tint='176 146 108'); flat_plan(R, table, 0, R.d - ty, 46, 32, 37.25); d = R.d - ty
    for x, e, t in ((-20, d - 32, 0), (19, d - 31, 0)) if west else ((-20, d - 32, 0), (19, d - 31, 0), (20, d + 32, 180)): table.prop('chair', x, e, 0, t + r.uniform(-14, 14))
    table.prop('fieldphone', -32, d - 6, 37, 30); table.prop('mug', 29, d + 9, 37, 40); table.prop('folders', 31, d - 8, 37, 70)
    if west:
        big_plan(R, 'n', 262, 101, 120, ((-50, 4, -22, 10, 'sh_blue'), (-46, -30, -14, -22, 'sh_blue'), (34, 26, 12, 14, 'red')))
        chalk(R, on('n', 134), 88, 62, 114); steel_door(R, 'n', 42, 'e_grey'); pin('roster', 'n', 74, 84); P = on('n', 392); P.prop('desk', 0, 19, tint='128 134 112'); P.prop('woodradio', -24, 13, 37.2, 8); P.prop('telephone', 28, 14, 37.2, 10); P.prop('desklamp', 6, 9, 37.2, 60); P.prop('papers', 4, 24, 37.2, 12)
        P.prop('chair', 4, 48, 0, 166); pin('calendar', 'n', 356, 96); pin('trains', 'n', 392, 102); P.prop('clock', 42, 1.5, 128); board(470); P = on('n', 541); P.prop('metalshelf2', 0, 15.5)
        locker_row((52, 101, 150), 'w'); bags(on('w', 101), -40, 1, 71, 3); S_.radiator(on('w', 303), ribs=5); pin('skat', 'w', 303, 100, 1.3)
        rack(on('w', 497), (('overall', -21, '96 102 66'), ('shirt', 0, '104 108 76'), ('overall', 21, '90 96 64'))); bags(on('w', 497), -20, 2, 18, 1)
        S_.along(on('w', 650), 'bunk'); bags(on('w', 650), -30, 6, 64.5, 1); P = on('w', 730); P.prop('ammocrate', 0, 18); P.prop('ammocrate', 2, 18, 22.4, 3); P.prop('ammobox', -20, 17, 44.8, 12)
        S_.bench(on('e', 109)); bags(on('e', 109), -18, 2, 18); pin('mill', 'e', 109, 96, 1.6); locker_row((254, 303, 352), 'e'); bags(on('e', 303), -30, 1, 71, 2)
        rack(on('e', 497), (('overall', -20, '92 98 64'), ('sweater', 2, '100 104 74'), ('overall', 22, '98 104 70'))); pin('evacuate', 'e', 632, 92, 1.3); pin('border', 'e', 670, 94, 1.2)
        P = on('e', 744); I.own(P, 'shelf'); [I.own(P, 'files', x, 2, z, solid=False) for x, z in ((-15, 21), (14, 21), (-14, 50.4), (15, 35.8))]; on('e', 688).prop('footlocker', 0, 14)
        K.add('trim', S.prism(S.rect(R.at(296, 342), (470, 3)), R.z - .3, R.z + .25, 'white'))                    # where they line up
        steel_door(R, 's', 296, 'e_grey'); on('s', 340).prop('extinguisher', 0, 5, 30); [S_.bench(on('s', x)) for x in (180, 440)]; pin('smoking', 's', 180, 96); pin('customs', 's', 440, 96); on('s', 296).prop('fusebox', 70, 5, 60)
        for x, q in ((9, 5.0), (19, 3.2)): tube(O, (*R.at(x, 0), R.z + 172), (*R.at(x, R.d), R.z + 172), q, 'white' if q > 4 else 'red')
    else:
        big_plan(R, 'n', 434, 112, 126, ((52, 6, 20, 12, 'red'), (50, -26, 14, -20, 'red'), (56, 34, 24, 28, 'red'), (-38, -4, -18, 2, 'sh_blue')))
        board(334); board(281); P = on('n', 541); P.prop('desk', 0, 19, tint='150 112 76'); P.prop('woodradio', -20, 13, 37.2, -8); P.prop('fieldphone', 12, 20, 37.2, 20); P.prop('desklamp', 30, 10, 37.2, 60); P.prop('papers', 0, 24, 37.2, 8); P.prop('chair', -4, 49, 0, 172); pin('trains', 'n', 541, 104, 1.1); S_.files(on('n', 86))
        chalk(R, on('n', 176), 96, 60, 116); pin('customs', 'n', 241, 98, .85); I.own(on('w', 756), 'stove'); on('w', 712).prop('bucket', 0, 14, 0, 20); O.add('trim', S.prism(S.ngon(R.at(18, 756), 4.2, 10), R.z + 84, R.z + LOBBY_H - BEAM + 1, 'iron'))
        rack(on('w', 109), (('overall', -20, '98 92 74'), ('trousers', 1, '92 88 72'), ('overall', 20, '90 86 70'))); locker_row((254, 303, 352), 'w'); bags(on('w', 303), -30, 1, 71, 2)
        pin('border', 'w', 470, 92, 1.3); pin('evacuate', 'w', 524, 92, 1.3); P = on('w', 640); P.prop('ammocrate', 0, 18); P.prop('ammocrate', -1, 18, 22.4, 2); P.prop('fieldphone', 10, 16, 44.8, 20)
        P = on('e', 109); P.prop('ammocrate', -47, 15.5); P.prop('ammocrate', 45, 15.5); P.prop('ammocrate', 45, 15.5, 22.4, -1); pin('smoking', 'e', 109, 92); rack(on('e', 303), (('overall', -19, '92 88 70'), ('overall', 14, '98 94 76')))
        P = on('e', 497); S_.radiator(P); P = on('e', 690); P.prop('metalshelf1', 0, 17); P.prop('ammobox', -43, 16, 0, 8, tint='120 124 96'); P.prop('ammobox', -42, 16, 12.2, -5, tint='120 124 96')
        steel_door(R, 's', 296, 'e_grey'); on('s', 340).prop('extinguisher', 0, 5, 30); locker_row((130, 179), 's'); S_.bench(on('s', 450)); pin('roster', 's', 420, 92); pin('calendar', 's', 450, 94); on('s', 226).prop('fusebox', 0, 5, 58)
        K.add('trim', R.walls['w'].box(0, R.d, 12, 42, LOBBY_H - BEAM - 18, LOBBY_H - BEAM - .1, 'gutter', 'lr')); [K.add('trim', R.walls['w'].box(y - 1, y + 1, 11, 43, LOBBY_H - BEAM - 19, LOBBY_H - BEAM, 'iron', 't')) for y in range(60, 800, 97)]      # the air duct
        tube(O, (*R.at(R.w - 14, 0), R.z + 174), (*R.at(R.w - 14, R.d), R.z + 174), 4.2, 'iron'); [tube(O, (*R.at(0, y), R.z + 177), (*R.at(R.w, y), R.z + 177), 1.3, 'iron') for y in (150, 545)]
    path = notices.NAME + '.vmat'
    if C.own and os.path.exists('%s/%s' % (notices.OUT, path)):
        vmesh.TEX_SIZE[path] = (notices.SIZE,) * 2; V, F, U = R.paper; vmesh.mesh_node(vmesh.polymesh_open(V, F, [path] * len(F), uvs=U), X.GROUP, key=C.key('lobby/%s/papers' % s), **X.LAYERS['deco']); C._count('mesh/deco')
    kw = dict(brightness_units='1', brightness='2', colormode='0', enabled='1', shape='0', color=town_lamps.WARM if west else '255 214 164')
    for i, (x, y, drop, lm) in enumerate(LAMPS):
        x, y = R.at(*((x, y) if x else TABLE[s])); top = R.z + LOBBY_H; town_lamps.fixture(K, x, y, top, drop, 'lamp')
        C.ent('light_omni2', (x, y, top - drop - 5), (90, 0, 0), key='lobby/%s/light%d' % (s, i), brightness_lumens='%d' % lm, range='760', directlight='1', castshadows='1', bouncescale='1.6', **kw)
    C.ent('light_omni2', (*R.at(300, 330), R.z + 168), (90, 0, 0), key='lobby/%s/light live' % s, brightness_lumens='900', range='520', directlight='3', castshadows='0', bouncescale='0', **kw)
    K.write(); O.write(); C.briefing = getattr(C, 'briefing', {}); C.briefing[s] = len(R.have); C.note('waiting room %s: %d props' % (s, len(R.have)))


# ---------------------------------------------------------------- places on the map
POLE = 525.0                                              # height of the flagpole, the stock one's and ours
CLOTH = dict(low=243.0, fly=202.0, sway=46.0, down=95.0, up=62.0)      # our cloth at scale 1 (tools/flag_models.py): its middle at the low place = CONFIG.FLAGS.CLOTH TOP - TRAVEL (src/02_cfg_game.js), and what it sweeps


def cloth_yaw(C, q, z, k, i):
    """which way the cloth of a flag flies: along +x, away from the west wind, or as little off it as walls, lamps and tree crowns allow"""
    lo, hi = z + (CLOTH['low'] - CLOTH['down']) * k, z + POLE * k; best = None
    for n in range(19):
        yaw = (n + 1) // 2 * 10 * (1 if n % 2 else -1); a = math.radians(yaw); P = lambda x, y: (q[0] + (x * math.cos(a) - y * math.sin(a)) * k, q[1] + (x * math.sin(a) + y * math.cos(a)) * k)
        s = [P(8, -6), P(CLOTH['fly'], -CLOTH['sway']), P(CLOTH['fly'], CLOTH['sway']), P(8, 6)]; t = C.hits(s, lo, hi, skip=('flag pole ' + i,))
        t += ['crown of ' + str(o['o'].get('id', 'a tree')) for o in C.R.items if o['kind'] == 'tree' and C.surf(*o['at']) + o['h'] > lo and S.dist(*o['at'], s) < .9 * o['r']]
        if not t: return yaw
        if best is None or len(t) < best[0]: best = (len(t), yaw, t)
    C.note('flag %s: its cloth flies through %s' % (i.upper(), ', '.join(best[2][:3]))); return best[1]


def marks(C):
    for side, b in C.d['bases'].items():
        for i, (q, yaw) in enumerate(zip(b['spawns'], b['spawn_yaws'])): C.ent('info_target', (*q, C.stand(*q) + 4), (0, yaw, 0), 'cf_spawn_%s_%d' % (SIDES[side], i + 1))
        # one real player start in the base, used last (priority 9, the 32 of the lobby have 0): the nav build marks what it reaches from a start, and bots at bot_path_require_reachable_goal 1 go
        # nowhere else. At 0 they walk, but a bot command costs 30 to 45 ms (7 fps with 38 bots, v12, 24 Dec). Whether this start mends it: look in v13
        q, yaw = b['spawns'][0], b['spawn_yaws'][0]; C.ent(CLS[SIDES[side]], (*q, C.stand(*q) + 4), (0, yaw, 0), key='base/%s/nav_start' % side, enabled='1', priority='9')
    for f in C.d['flags']:
        i = f['id'].lower(); C.ent('info_target', (*f['at'], C.surf(*f['at']) + 4), name='cf_flag_' + i); q = f.get('pole', f['at']); up = len(q) > 2; q, z = q[:2], q[2] if up else C.surf(*q[:2])      # a pole with a height of its own stands on a roof
        k = max(.55, min(1.0, f.get('pole_h', POLE) / POLE)); own = {'pole', 'pole_roof', 'pole_cloth'} <= C.ours      # on a roof smaller, but not so small that the cloth cannot be read
        if own:                                           # mast and cloth are two props: the script moves the cloth (src/60_conquest.js) and reads the size from its scale
            yaw = cloth_yaw(C, q, z, k, i); e = C.dyn('cf_pole_' + i, 'pole_roof' if up else 'pole', (*q, z), (0, yaw, 0), solid='6'); e.attr('scales')[2] = (k,) * 3
            e = C.dyn('cf_flagcloth_' + i, 'pole_cloth', (*q, z + CLOTH['low'] * k), (0, yaw, 0), IdleAnim='fly', IdleAnimationLoopMode='ANIM_LOOP_MODE_LOOPING'); e.attr('scales')[2] = (k,) * 3
            if not up:                                    # the step of the stone, then the block and the mast
                C.block(S.ngon(q, 22 * k, 8, math.pi / 8), z - 8, z + 12 * k, 'clip', 'clip', 'flag/%s/step' % i, tag='flag pole ' + i); C.block(S.ngon(q, 14 * k, 8, math.pi / 8), z - 8, z + POLE * k, 'clip', 'clip', 'flag/%s/clip' % i, tag='flag pole ' + i)
        else:
            e = C.dyn('cf_pole_' + i, 'pole', (*q, z)); e.attr('scales')[2] = (k,) * 3
            if not up: C.block(S.ngon(q, 12, 8), z - 8, z + 160, 'clip', 'clip', 'flag/%s/clip' % i, tag='flag pole ' + i)
        for n, s in enumerate(f['spawns']): C.ent('info_target', (*s['at'], C.stand(*s['at']) + 4), (0, s['yaw'], 0), 'cf_flagspawn_%s_%d' % (i, n + 1))
    for n, c in enumerate(C.d['crash']): C.ent('info_target', (*c['at'], C.surf(*c['at'])), name='cf_crash_%d' % (n + 1))


def crash_ground(C, step=32, n=20):
    """<out>/crash_ground.json: the ground as built round each crash place (they lie beyond the play line, where the land is not the design's) and where something stands.
    tools/export_layout.py lays the wreck pieces on it"""
    out = []
    for c in C.d['crash']:
        x0, y0 = c['at'][0] - n * step, c['at'][1] - n * step; k = 2 * n + 1; P = [(x0 + i * step, y0 + j * step) for j in range(k) for i in range(k)]; Z = [C.surf(*q) for q in P]
        out.append(dict(at=c['at'], x0=x0, y0=y0, step=step, n=k, z=[round(z, 1) for z in Z], busy=[int(bool(C.hits(S.rect(q, (step, step), 0), z + 12, z + 250, kinds=('world', 'detail')))) for q, z in zip(P, Z)]))
    with open(C.out + '/crash_ground.json', 'w', encoding='utf8', newline='\n') as f: json.dump(out, f, separators=(',', ':'))
    C.note('crash places: ' + ', '.join('%d %% taken' % round(100 * sum(o['busy']) / len(o['busy'])) for o in out))


# lab form D2: bullets stop, men pass
HULL = dict(cls='prop_dynamic_override', solid='6', model_archetype='', spawnflags='2560', LagCompensate='0', NoInterpolate='0', CreateNavObstacle='0', fademindist='-1',
    fademaxdist='0', health='100000', interactExclude='player')


# part: place in the frame of the hull / the body / the gun: read from models/tanks, gunships and aa parts.json (checks: 'parts hang where the models say')
_T, _G, _A = [own_addon.parts(k) for k in ('tanks', 'gunships', 'aa')]
TANK = {s: {q: tuple(_T['cf_tank_' + s]['parts'][q]['pivot_hull']) for q in ('turret', 'barrel', 'roof_mg', 'track_l', 'track_r')} for s in 'we'}
PROPS = {s: tuple(tuple(q) for q in sorted(_G['cf_gunship_' + s]['parts']['prop']['pivots'], key=lambda q: -q[1])) for s in 'we'}      # 1 to 4 = left outer, left inner, right inner, right outer
GUNS = (('gun_25', 'guns'), ('gun_40', 'gun_40'), ('gun_105', 'gun_105'))            # model part, entity cf_gunship_<s>_<..>
STATION = (500, 600)                                                                  # the gunner's place fades out between these distances: only he is that near
GUN = (('base', None), ('mount', None), ('guns', None), ('belt', 'guns'))             # the script turns mount and guns itself
AA_SIDE = lambda a: 'w' if a['at'][0] < 0 else 'e'                                    # the west has the Rh 202, the east the ZU-23 (tools/export_layout.py says the same to the script)


def machines(C, store):
    for i, p in tanks(C):
        s = i[0]; x, y = p['at']; z = C.surf(x, y); a = (0, p['yaw'], 0); n = 'cf_tank_%s_' % i; c, k = math.cos(math.radians(p['yaw'])), math.sin(math.radians(p['yaw']))
        kw = dict(HULL)
        def at(f, l, u): return x + c * f - k * l, y + k * f + c * l, z + u
        # no FGD lists it; Hammer writes it
        arch = kw.pop('model_archetype'); e = C.dyn(n + 'hull', 'tank_%s_hull' % s, at(0, 0, 0), a, **kw); X.G.props_of(e).set('model_archetype', X.dmx.T_STRING, arch)
        for q, o in TANK[s].items(): C.dyn(n + q, 'tank_%s_%s' % (s, q), at(*o), a)
        C.dyn(n + 'wreck', 'tank_%s_wreck' % s, store.large(), solid='6');      # cover for men and stops bullets
        for q in ('thin', 'dark', 'burn', 'death'): C.fx(n + q, 'tank' + q, store())
        C.snd(n + 'fire', 'cf.tank_burn', store()); C.ent('info_target', at(-60, 0, 170), a, n + 'cam', spawnflags='2'); C.fx(n + 'dust', 'dust', at(-140, 0, 4), parentname=n + 'hull')
        C.snd(n + 'snd', 'cf.tank_loop', at(0, 0, 60))
    for s in 'we':
        o = store.large(); C.dyn('cf_gunship_%s_body' % s, 'gunship_%s_body' % s, o)
        for q, d in enumerate(PROPS[s], 1): C.dyn('cf_gunship_%s_prop%d' % (s, q), 'gunship_%s_prop' % s, [o[k] + d[k] for k in range(3)], parentname='cf_gunship_%s_body' % s)
        G = _G['cf_gunship_' + s]['parts']; put = lambda q: [o[k] + G[q]['pivot'][k] for k in range(3)]
        for q, n in GUNS: C.dyn('cf_gunship_%s_%s' % (s, n), 'gunship_%s_%s' % (s, q), put(q), G[q]['rest_angles'], parentname='cf_gunship_%s_body' % s)
        # his own place round the camera: there is no call that shows a thing to one player, so distance does it. Off until somebody sits there
        C.dyn('cf_gunship_%s_station' % s, 'gunship_%s_gunner_station' % s, put('gunner_station'), parentname='cf_gunship_%s_body' % s, fademindist=STATION[0], fademaxdist=STATION[1], disableshadows='1', StartDisabled='1')
        for q in ('tail', 'wing', 'engine'): C.dyn('cf_gunship_%s_wreck_%s' % (s, q), 'gunship_%s_wreck_%s' % (s, q), store())
    C.ent('info_target', store(), name='cf_gunship_cam', spawnflags='2'); C.fx('cf_gunship_smoke', 'smoke', store()); C.fx('cf_gunship_fire', 'fire', store())
    for q in range(1, 7): C.fx('cf_gunship_flare_%d' % q, 'flare', store())
    for n, a in enumerate(C.d['aa'], 1):
        x, y = a['at']; z = C.surf(x, y); s = AA_SIDE(a); yaw = math.degrees(math.atan2(-y, -x)); m = 'cf_aa_%d_' % n
        for q, up in GUN: C.dyn(m + q, 'aa_%s_%s' % (s, q), (x, y, z + _A['cf_aa_' + s]['parts'][q]['pivot'][2]), (0, yaw, 0), solid='6' if q == 'base' else '0', **({'parentname': m + up} if up else {}))
        nest_lamp(C, m + 'lamp', (x, y), z, yaw); C.solid(S.ngon((x, y), 32, 8), z, z + 60, a['id'], 'detail')


RIDER = dict(StartingAnimationLoopMode='ANIM_LOOP_MODE_LOOPING', IdleAnimationLoopMode='ANIM_LOOP_MODE_LOOPING', use_animgraph='0')
HANG = dict(parentAttachmentName='!bonemerge', useLocalOffset='1', local__origin='0 0 0', local__angles='0 0 0', local__scales='1 1 1', use_animgraph='0')


def bikes_on(C): return {'bike_rig', 'bike_hit'} | {'bike_%s_%s' % (s, q) for s in 'we' for q in ('body', 'fork', 'wheel', 'stand')} <= C.ours


def bikes(C, store):
    """two motorbikes a side, in the store under the map: the script parks them (docs/SCRIPT_BIKE.md, table of entities). A figure hangs on an invisible carrier that holds the riding pose"""
    if not bikes_on(C): C.note('motorbikes: their models are not staged, none in the map'); return
    U = uniforms()
    for s in 'we':
        men = [m for m in U if ('/cf_west_' if s == 'w' else '/cf_east_') in m] or [m for m in U if '/cf%s' % s in m]
        for i in (1, 2):
            n = 'cf_bike_%s_%d_' % (s, i); o = (-1500 + 800 * ('we'.index(s) * 2 + i - 1), -500, STORE[2] + 40)
            for q, r in (('body', 'bike_%s_body' % s), ('hit', 'bike_hit')): kw = dict(HULL); arch = kw.pop('model_archetype'); e = C.dyn(n + q, r, o, **kw); X.G.props_of(e).set('model_archetype', X.dmx.T_STRING, arch)
            for q, r in (('fork', 'fork'), ('wheel_f', 'wheel'), ('wheel_r', 'wheel'), ('stand', 'stand')): C.dyn(n + q, 'bike_%s_%s' % (s, r), o)
            for q, a in (('d', 'drive_idle'), ('p', 'ride_idle')): C.dyn(n + 'rig_' + q, 'bike_rig', o, StartingAnim=a, IdleAnim=a, **RIDER); C.dyn(n + 'fig_' + q, men[0], o, parentname=n + 'rig_' + q, **HANG)
            C.ent('info_target', o, (0, 0, 0), n + 'cam', spawnflags='2'); C.fx(n + 'smoke', 'tankthin', store()); C.snd(n + 'snd', 'cf.bike_loop', store())


def nest_lamp(C, name, at, z, yaw):
    """the warning lamp of an anti-air gun: a 25 W bulb (230 lm) under a tin hood on a thin pole behind the gunner's shoulder, 158 over the ground. It used to burn 4,000 lm 60 units over his head and dyed the
    whole nest red. The pole stops nobody and no shot; it stands at the first place round the gun's rear where nothing else is"""
    spots = [(at[0] + r * math.cos(math.radians(yaw + 180 + a)), at[1] + r * math.sin(math.radians(yaw + 180 + a))) for r in (84, 76, 92, 100) for a in (55, -55, 70, -70, 40, -40, 85, -85, 0)]
    x, y = next((q for q in spots if not C.hit(*q, z + 2, z + 168, 6)), spots[0]); g = C.surf(x, y); h = z + 158; i = math.radians(yaw); u = math.cos(i), math.sin(i); bx, by = x + 9 * u[0], y + 9 * u[1]; k = 'lamp/' + name; put = lambda *s: [C.mesh(q, 'trim', k + '/' + n) for n, q in s]
    put(('pole', S.prism(S.ngon((x, y), 1.6, 6), g - 12, h + 9, 'iron')), ('arm', S.prism(S.rect((x + 4.5 * u[0], y + 4.5 * u[1]), (13, 1.8), yaw), h + 5.5, h + 7.5, 'iron')), ('hood', S.prism(S.ngon((bx, by), 5, 8), h + 3.2, h + 5.5, 'iron')), ('glass', S.prism(S.ngon((bx, by), 1.5, 6), h - 1.6, h + 3.3, 'red')), ('box', S.prism(S.rect((x, y), (6, 5), yaw), g + 44, g + 53, 'iron')))
    return lamp(C, name, (bx, by, h), '255 60 40', 190, 2.0, 230)


def lamp(C, name, at, color, reach, glass, lumens):
    """a light the script turns on: dynamic, off at the start, no shadows, kept on the server so that Enable reaches it (gsLamps in src/40_gunship.js).
    glass = radius of the bulb the engine draws while the light burns (showlight, FGD "Render the light geometry in the world"): it is what one sees from afar, so a weaker lamp gets a smaller bulb, as bright to
    look at. lumens / (4 pi r2) over .01 dyes what stands there even by day"""
    kw = dict(showlight='1', size_params='%g %g 0.15' % (glass, glass), transmit_always='1')
    return C.ent('light_omni2', at, (90, 0, 0), name, brightness_units='1', brightness_lumens='%d' % lumens, brightness='2', color=color, range=reach, directlight='2', castshadows='0',
        colormode='0', enabled='0', bouncescale='0', shape='0', clientSideEntity='0', **kw)


def lamps(C):
    """alarm lamps: the high ones stand on top of the tower that carries them, the low ones on siren masts of our own (the layout names a place, nobody else builds them)"""
    C.lamp_at = []
    for l in C.d['lamps']:
        x, y = l['at']; high = l['z'] > 250; g = C.surf(x, y); k = 'lamp/' + l['id']; box = S.rect((x, y), (40, 40))
        if high:
            top = [s[2] for s in C.solids if s[4] != 'clip' and S.touch(s[0], box)]; z = max(top + [g])
            for i, b in enumerate(C.d['buildings']):
                p = C.core.poly_of(b)
                if S.inside(x, y, p) and b.get('roof') not in ('flat', 'none'): z = max(z, float(C.R.bz[i]) + b['h'] + C.core.roof_ridge(b, np.array(p)))
            z = max(z, l['z'] - 40)
        else:
            z = g + l['z']; C.block(S.ngon((x, y), 5, 6), g - 24, z, 'iron', 'detail', k + '/mast', tag='mast ' + l['id'])
            for a in (0, 180): q = math.radians(a + 45); C.mesh(S.prism(S.rect((x + 16 * math.cos(q), y + 16 * math.sin(q)), (26, 14), a + 45), z - 26, z - 12, 'iron'), 'detail', k + '/horn')
        C.mesh(S.prism(S.ngon((x, y), 9, 8), z - 2, z + 6, 'iron'), 'detail', k + '/foot'); C.mesh(S.prism(S.ngon((x, y), 11, 8), z + 34, z + 38, 'iron'), 'detail', k + '/cap')
        for q in (45, 165, 285): e = math.radians(q); C.mesh(S.prism(S.ngon((x + 9 * math.cos(e), y + 9 * math.sin(e)), 1.2, 4), z + 6, z + 34, 'iron'), 'detail', k + '/cage')
        for q, col in (('amber', '255 170 60'), ('red', '255 40 30')): lamp(C, 'cf_%s_%s' % (l['id'], q), (x, y, z + 20), col, *((420, 4.0, 1000) if high else (230, 2.5, 380)))
        C.lamp_at.append((l['id'], (x, y, z + 20), l['z'] if high else g + l['z']))


def paint(C, pts, w, key, mat='paint'):
    """a painted line 1.5 u over the ground"""
    n = [q for a, b in zip(pts, pts[1:]) for m in [max(1, round(math.dist(a, b) / 32))] for q in [(a[0] + (b[0] - a[0]) * t / m, a[1] + (b[1] - a[1]) * t / m) for t in range(m)]] + [pts[-1]]
    z = [max(C.surf(x + u, y + v) for u in (-w / 2, w / 2) for v in (-w / 2, w / 2)) + 1.5 for x, y in n]; C.mesh(S.ribbon(n, w, [q - 6 for q in z], z, mat), 'deco', key)


def halls(C):
    """what shows a crew where to stop: corner marks and a stop line at the four repair places, a frame round each tank park; two work lights at each repair place"""
    P = C.d['tank_parks']
    for r in C.d['repair']:
        x, y = r['at']; yaw = min(P, key=lambda p: math.dist(p['at'], r['at']))['yaw'] if r['id'].startswith('repair') else 90.0; q = S.rect((x, y), (340, 190), yaw)
        for k in range(4):
            a, b, c = q[k - 1], q[k], q[(k + 1) % 4]; u = lambda o: (b[0] + (o[0] - b[0]) * 60 / math.dist(o, b), b[1] + (o[1] - b[1]) * 60 / math.dist(o, b))
            paint(C, [u(a), b, u(c)], 8, 'repair/%s/corner%d' % (r['id'], k))
        a = math.radians(yaw); d = math.cos(a) * 100, math.sin(a) * 100; n = -math.sin(a) * 60, math.cos(a) * 60
        paint(C, [(x + d[0] - n[0], y + d[1] - n[1]), (x + d[0] + n[0], y + d[1] + n[1])], 12, 'repair/%s/stop' % r['id'])
        for k in (-1, 1):
            e = (x + n[0] * k * 2.4, y + n[1] * k * 2.4); z = C.surf(*e); lid = min([s[1] for s in C.solids if s[1] > z + 90 and s[4] != 'clip' and S.inside(*e, s[0])] + [z + 230])
            C.ent('light_omni2', (*e, lid - 14), (90, 0, 0), key='repair/%s/light%d' % (r['id'], k), brightness_units='1', brightness_lumens='2600', brightness='2', color='255 214 160', range='520',
                directlight='1', castshadows='1', colormode='0', enabled='1', bouncescale='1.0', shape='0')
    for i, p in tanks(C): q = S.rect(p['at'], (330, 180), p['yaw']); paint(C, q + q[:1], 6, 'park/' + i)


def tube_name(kind, s): return ('cf_at_' if kind == 'at' else 'cf_aa_msl_') + s


def racks(C):
    """the rack and its first three slots. Ours: tubes stand nearly upright where parts.json has the slots; which side's tube is shown changes with the flag (45_launcher.js)"""
    own = 'rack' in C.ours; B = _A['cf_rack']['parts']['rack']['bounds']; S_ = _A['cf_rack']['points']['slots']
    for r in C.d['racks']:
        x, y = own_addon.rack_at(r, C.d) if own else r['at']; z = C.stand(x, y); a = math.radians(r['yaw']); c, n = math.cos(a), math.sin(a); kind = r['kind'].lower(); s = play_side(r); at = lambda f, l, u: (x + f * c - l * n, y + f * n + l * c, z + u)
        C.dyn('cf_rack_' + r['id'], 'rack', (x, y, z), (0, r['yaw'], 0), solid='6')
        if own: C.solid(S.rect(at((B[0][0] + B[1][0]) / 2, 0, 0)[:2], (B[1][0] - B[0][0], B[1][1] - B[0][1]), r['yaw']), z, z + B[1][2], r['id'], 'detail')
        else: C.solid(S.rect((x, y), (32, 32), r['yaw']), z, z + 32, r['id'], 'detail')
        for k in range(TUBES):
            q = S_[tube_name(kind, s)][k] if own else dict(origin=(0, 14 * (k - 1), 36), angles=(0, 0, 0)); g = q['angles']
            C.dyn('cf_rack_%s_t%d' % (r['id'], k + 1), 'tube_%s_%s' % (kind, s), at(*q['origin']), (g[0], (g[1] + r['yaw'] + 180) % 360 - 180, g[2]))


def play_side(r): return SIDES.get(r.get('side'), '') or ('w' if r['at'][0] < 0 else 'e')


# ---------------------------------------------------------------- pools and sounds: the counts are read from the script, never typed again
def pool_counts():
    t = open(X.PROJECT + '/src/00_cfg_core.js', encoding='utf8').read(); m = re.search(r'POOL:\s*\{([^}]*)\}', t)[1]
    return {k: int(v) for k, v in re.findall(r'(\w+)\s*:\s*(\d+)', m)}


def sound_pools():
    t = open(X.PROJECT + '/src/09_cfg_sound.js', encoding='utf8').read(); t = t[t.index('EVENTS'):t.index('SAME')]
    return {k: int(v) for k, v in re.findall(r'(\w+)\s*:\s*\{\s*pool:\s*(\d+)', t)}


def uniforms():
    """the soldiers' models that are staged, those of the shop (cfw*, cfe*) included; no arms and no preview pieces"""
    return sorted(p for p in own_addon.staged() if re.fullmatch(r'models/player/gmod/(cf_(?:west|east)_\w+|cf[we][a-z0-9]+)/\1\.vmdl', p))


def own_looks():
    """models one side's gun gets by script (src/09_cfg_own_guns.js LOOK): no entry of weapons.vdata names them, so the map has to load them"""
    return set(re.findall(r'"(models/weapons/cf/[^"]+\.vmdl)"', open(own_addon.ROOT + '/src/09_cfg_own_guns.js', encoding='utf8').read()))


FLAT = ('prep', 'go', 'last', 'cap_e', 'cap_w', 'win_e', 'win_w', 'draw')


def pools(C, store):
    n = pool_counts(); many = lambda k: range(1, n[k] + 1)
    # a pool of several looks starts mixed: the script gives a prop the look it needs, and CS2 only takes a model the map has loaded
    for key, name, role in (('SHELL', 'shell', ('shell',)), ('ROCKET', 'rocket', ('rocket_w', 'rocket_e')), ('MISSILE', 'missile', ('missile_w', 'missile_e')),
        ('PICKUP', 'pickup', ('pickup_at_w', 'pickup_at_e', 'pickup_aa_w', 'pickup_aa_e')), ('MINE', 'mine', ('mine',)), ('TRACER', 'fx_tracer', ('tracer',))):
        for i in many(key):
            q = store(); C.dyn('cf_%s_%d' % (name, i), role[(i - 1) % len(role)], q, disableshadows=str(int(name == 'fx_tracer')))      # a streak of light throws no shadow
            if name in ('rocket', 'missile'): C.fx('cf_%s_%d_trail' % (name, i), 'trail', q, parentname='cf_%s_%d' % (name, i))
            if name == 'shell' and C.own_fx: C.fx('cf_shell_%d_trail' % i, 'shelltrail', q, parentname='cf_shell_%d' % i)
    for key, name in (('BOOM', 'boom'), ('SMOKE', 'smoke'), ('MUZZLE', 'muzzle')):
        for i in many(key): C.fx('cf_fx_%s_%d' % (name, i), name, store())
    if C.own_fx:                                                                     # the tank gun's shot: one place a tank, West 1 and 2 before East 1 and 2. The script moves them
        for k, s in enumerate('we'):
            for i in (1, 2): C.fx('cf_fx_shot_%s_%d' % (s, i), 'shot_' + s, store()); C.fx('cf_fx_shotdust_%d' % (2 * k + i), 'shotdust', store()); C.fx('cf_fx_shotpave_%d' % (2 * k + i), 'shotpave', store())
    for i in many('TORCH'): C.fx('cf_fx_torch_%d' % i, 'torch', store()); C.snd('cf_torch_%d_snd' % i, 'cf.torch_loop', store())      # SUPPORT's blowtorch at the hull, one place a tank in the same order
    for i in range(1, 9): C.dyn('cf_crate_%d' % i, 'crate', store()); C.dyn('cf_medbox_%d' % i, 'medbox', store())      # SUPPORT's crate and the MEDIC's box: four men a side
    # cf_cache_<n>: one hidden prop for each model the script puts on later (uniforms, the other side's tubes). It believes only in what hangs here (20_players.js loadModels)
    keep = uniforms() if C.own else []
    if 'rack' in C.ours: keep += [X.MODELS['tube_%s_%s' % (k, s)][0] for k in ('at', 'aa') for s in 'we']
    if C.own: keep += sorted(own_looks() & set(own_addon.staged()))
    # a gun's model has propdata: CS2 deletes a plain prop_dynamic with it on load (seen in v16: no Mosin, no SSG 82 for the East), the override class may carry it
    for i, m in enumerate(keep, 1): C.dyn('cf_cache_%d' % i, m, store(), cls='prop_dynamic_override' if m.startswith('models/weapons/') else 'prop_dynamic')
    for ev, k in sound_pools().items():
        C.snd('cf_snd_' + ev, 'cf.' + ev + '.flat', store())
        for i in range(1, k + 1): C.snd('cf_snd3d_%s_%d' % (ev, i), 'cf.' + ev, store())
    for ev in FLAT: C.snd('cf_snd_' + ev, 'cf.' + ev, store())


# ---------------------------------------------------------------- limits
def fall(C):
    # form: create/gen_physics.py
    x0, y0, _, x1, y1, _ = C.shell
    C.brush('trigger_hurt', X.P.box((x0 + 8, y0 + 8, FALL[0]), (x1 - 8, y1 - 8, FALL[1])), name='cf_fall', damage='10000', damagecap='10000', damagetype='0')


def build(C):
    store = Store(C); lobby(C); marks(C); machines(C, store); bikes(C, store); racks(C); lamps(C); halls(C); pools(C, store); fall(C); play_clips.build(C); play_nav.build(C); play_sound.build(C); crash_ground(C); import winter; winter.play(C); import glass; glass.build(C)
