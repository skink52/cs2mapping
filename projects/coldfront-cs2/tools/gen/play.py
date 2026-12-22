"""play.py: everything of mg_coldfront that the game or the script reads: lobby and base spawns, flags, tanks, gunship, AA guns, racks, pools, sounds, warning lamps,
player clips, the fall zone, script and HUD entities, bot navigation.

  plan(C)   keeps spawns, racks, guns, tank parks and tank lanes free (C.reserve) before anybody builds
  build(C)  writes it all. Names: docs/SCRIPT_PLAN.md section 13; class and key forms from lab/map/make_map.py (ran in CS2) and monsoon mv_entities.py / make_map.py
Limits are in play_clips.py, bot navigation in play_nav.py, standing sound in play_sound.py. Models are stock stand-ins until ours are compiled (ctx.MODELS, --own); where the
parts of a tank, a gunship or a gun hang comes from models/*/parts.json. AI-generated (Claude) for skink52."""
import json, math, re
import numpy as np
import ctx as X
import play_clips, play_nav, play_sound
import shapes as S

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
        for s in f['spawns']: disc(s['at'], 28, 'deploy ' + f['id'])
    for b in C.d['bases'].values():
        for s in b['spawns']: disc(s, 28, 'base spawn')
    for r in C.d['racks']: disc(r['at'], 48, r['id'])
    for a in C.d['aa']: disc(a['at'], 90, a['id'])
    for i, p in tanks(C): C.reserve(S.rect(p['at'], (340, 190), p['yaw']), 'tank park ' + i)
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
    def large(self): k = self.big; self.big += 1; return (-2400 + 1600 * (k % 4), 200 + 700 * (k // 4), STORE[2] + 40)


def room_shape(b, mat): v, f, m = X.P.box(b[:3], b[3:], mat); return v, [q[::-1] for q in f], m


SCENE_ROOM = {'team_select': (-178, -193, 109, 1), 'counterterrorist_team_intro': (-53, -64, 118, 109), 'terrorist_team_intro': (-53, -64, 118, 109), 'end_of_match': (-98, -300, 162, -90)}


def lobby(C):
    """one closed room for each team; the engine spawns men here, the script sends them out (monsoon make_map.py lobby)"""
    C.scenes = []
    for side, b in C.d['bases'].items():
        s = SIDES[side]; a = np.array(b['lobby'], float); z = a[0][2]; x0, y0 = a[:, :2].min(0) - 72; x1, y1 = a[:, :2].max(0) + 72; back = y1; y1 += SCENES
        box = (x0, y0, z, x1, y1, z + LOBBY_H); c = ((x0 + x1) / 2, (y0 + back) / 2)
        C.mesh(room_shape(box, 'panel'), 'world', 'lobby/%s/room' % s, closed=False)
        for i, q in enumerate(b['lobby']):
            C.ent(CLS[s], (q[0], q[1], z + 8), (0, q[3], 0), key='lobby/%s/%d' % (s, i + 1), enabled='1', priority='0')
            C.ent('info_target', (q[0], q[1], z + 8), (0, q[3], 0), 'cf_lobby_%s_%d' % (s, i + 1))
        for i, (dx, dy) in enumerate(((-150, 0), (150, 0), (-150, 300), (150, 300))):
            C.ent('light_omni2', (c[0] + dx, c[1] + dy, z + LOBBY_H - 24), (90, 0, 0), key='lobby/%s/light%d' % (s, i), brightness_units='1', brightness_lumens='3000', brightness='2',
                color='255 226 190', range='1000', directlight='3', castshadows='0', colormode='0', enabled='1', bouncescale='1.0', shape='0')
        C.lobbies = getattr(C, 'lobbies', []) + [(s, box)]
        # no nav in here (NONAV, no seed): nobody can walk to this room, so a bot that hunts the area not seen for longest came to stand above it for ever (server test, 23 Dec)
        C.brush('func_nav_markup', X.P.box((x0 - 32, y0 - 32, z - 32), (x1 + 32, y1 + 32, z + LOBBY_H + 32)), 'nav', key='nav/no_lobby_' + s, at=(0, 0, 0), navProperty_NavGen='NONAV', flags='1')
        # picture places of the game, turned 0; the room each one needs round it is SCENE_ROOM (docs/reference/cs2-gotchas.md l. 538)
        for cls, at in ((('counterterrorist_team_intro', (x0 + 90, back + 110, z)), ('team_select', (x1 - 130, back + 300, z + 7))) if s == 'w' else
            (('terrorist_team_intro', (x0 + 90, back + 110, z)), ('end_of_match', (x1 - 190, back + 370, z)))): C.ent(cls, at, (0, 0, 0), copy=True); C.scenes.append((cls, at, box))
    x, y, z = [(C.lobbies[0][1][k] + C.lobbies[0][1][k + 3]) / 2 for k in range(3)]; z = C.lobbies[0][1][5] - 40
    C.ent('point_script', (x, y, z), name='cf_script', cs_script='maps/scripts/%s.vjs' % X.NAME)
    for k in range(1, 9):
        C.ent('custom_hud_layout', (x - 80 + 16 * k, y + 32, z), name='cf_hud' + ('' if k == 1 else '_%d' % k), layout='panorama/layout/custom_game/%s.vxml' % X.NAME,
            observable='1')
    C.ent('info_map_parameters', (x, y - 32, z), name='cf_params', buying='3', usenormalspawnsfordm='1', disableautogenerateddmspawns='1')


# ---------------------------------------------------------------- places on the map
def marks(C):
    for side, b in C.d['bases'].items():
        for i, (q, yaw) in enumerate(zip(b['spawns'], b['spawn_yaws'])): C.ent('info_target', (*q, C.stand(*q) + 4), (0, yaw, 0), 'cf_spawn_%s_%d' % (SIDES[side], i + 1))
    for f in C.d['flags']:
        i = f['id'].lower(); z = C.surf(*f['at']); C.ent('info_target', (*f['at'], z + 4), name='cf_flag_' + i); C.dyn('cf_pole_' + i, 'pole', (*f['at'], z))
        C.block(S.ngon(f['at'], 12, 8), z - 8, z + 160, 'clip', 'clip', 'flag/%s/clip' % i, tag='flag pole ' + i)
        for n, s in enumerate(f['spawns']): C.ent('info_target', (*s['at'], C.stand(*s['at']) + 4), (0, s['yaw'], 0), 'cf_flagspawn_%s_%d' % (i, n + 1))
    for n, c in enumerate(C.d['crash']): C.ent('info_target', (*c['at'], C.surf(*c['at'])), name='cf_crash_%d' % (n + 1))


# lab form D2: bullets stop, men pass
HULL = dict(cls='prop_dynamic_override', solid='6', model_archetype='', spawnflags='2560', LagCompensate='0', NoInterpolate='0', CreateNavObstacle='0', fademindist='-1',
    fademaxdist='0', health='100000', interactExclude='player')


# part: place in the frame of the hull / the body / the gun, from models/tanks, gunships and aa parts.json (checks: 'parts hang where the models say')
TANK = {s: dict(turret=(5, 0, 62), barrel=(53, 0, 80), roof_mg=(11, 18 * k, 116 + (s == 'e')), track_l=(0, 0, 0), track_r=(0, 0, 0)) for s, k in (('w', 1), ('e', -1))}
PROPS = {'w': ((141.5, 240, 45.6), (146, 117, 42), (146, -117, 42), (141.5, -240, 45.6)), 'e': ((159, 255, 43.5), (175, 127, 41.5), (175, -127, 41.5), (159, -255, 43.5))}
GUN = (('base', 0, None), ('mount', 0, None), ('guns', 60, None), ('belt', 60, 'guns'))                      # the script turns mount and guns itself


def machines(C, store):
    for i, p in tanks(C):
        s = i[0]; x, y = p['at']; z = C.surf(x, y); a = (0, p['yaw'], 0); n = 'cf_tank_%s_' % i; c, k = math.cos(math.radians(p['yaw'])), math.sin(math.radians(p['yaw']))
        kw = dict(HULL)
        def at(f, l, u): return x + c * f - k * l, y + k * f + c * l, z + u
        # no FGD lists it; Hammer writes it
        arch = kw.pop('model_archetype'); e = C.dyn(n + 'hull', 'tank_%s_hull' % s, at(0, 0, 0), a, **kw); X.G.props_of(e).set('model_archetype', X.dmx.T_STRING, arch)
        for q, o in TANK[s].items(): C.dyn(n + q, 'tank_%s_%s' % (s, q), at(*o), a)
        C.dyn(n + 'wreck', 'tank_%s_wreck' % s, store.large()); C.ent('info_target', at(-60, 0, 170), a, n + 'cam'); C.fx(n + 'dust', 'dust', at(-140, 0, 4), parentname=n + 'hull')
        C.snd(n + 'snd', 'cf.tank_loop', at(0, 0, 60))
    for s in 'we':
        o = store.large(); C.dyn('cf_gunship_%s_body' % s, 'gunship_%s_body' % s, o)
        for q, d in enumerate(PROPS[s], 1): C.dyn('cf_gunship_%s_prop%d' % (s, q), 'gunship_%s_prop' % s, [o[k] + d[k] for k in range(3)], parentname='cf_gunship_%s_body' % s)
        C.dyn('cf_gunship_%s_guns' % s, 'gunship_%s_guns' % s, o, parentname='cf_gunship_%s_body' % s)
        for q in ('tail', 'wing', 'engine'): C.dyn('cf_gunship_%s_wreck_%s' % (s, q), 'gunship_%s_wreck_%s' % (s, q), store())
    C.ent('info_target', store(), name='cf_gunship_cam'); C.fx('cf_gunship_smoke', 'smoke', store()); C.fx('cf_gunship_fire', 'fire', store())
    for q in range(1, 7): C.fx('cf_gunship_flare_%d' % q, 'flare', store())
    for n, a in enumerate(C.d['aa'], 1):
        x, y = a['at']; z = C.surf(x, y); s = 'w' if x < 0 else 'e'; yaw = math.degrees(math.atan2(-y, -x)); m = 'cf_aa_%d_' % n
        for q, u, up in GUN: C.dyn(m + q, 'aa_%s_%s' % (s, q), (x, y, z + u), (0, yaw, 0), solid='6' if q == 'base' else '0', **({'parentname': m + up} if up else {}))
        lamp(C, m + 'lamp', (x, y, z + 120), '255 60 40'); C.solid(S.ngon((x, y), 32, 8), z, z + 60, a['id'], 'detail')


def lamp(C, name, at, color, reach=500, glass=0.0):
    """a light the script turns on: dynamic, off at the start, no shadows, kept on the server so that Enable reaches it (gsLamps in src/40_gunship.js).
    glass = radius of the bulb the engine draws while the light burns (showlight, FGD "Render the light geometry in the world"), 0 = none"""
    kw = dict(showlight='1', size_params='%g %g 0.15' % (glass, glass), transmit_always='1') if glass else {}
    return C.ent('light_omni2', at, (90, 0, 0), name, brightness_units='1', brightness_lumens='4000', brightness='2', color=color, range=reach, directlight='2', castshadows='0',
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
        for q, col in (('amber', '255 170 60'), ('red', '255 40 30')): lamp(C, 'cf_%s_%s' % (l['id'], q), (x, y, z + 20), col, 900 if high else 450, 7.0 if high else 5.0)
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


def racks(C):
    for r in C.d['racks']:
        x, y = r['at']; z = C.stand(x, y); a = math.radians(r['yaw'] + 90); C.dyn('cf_rack_' + r['id'], 'rack', (x, y, z), (0, r['yaw'], 0), solid='6')
        C.solid(S.rect((x, y), (32, 32), r['yaw']), z, z + 32, r['id'], 'detail')
        for k in range(TUBES):
            d = 14 * (k - 1); C.dyn('cf_rack_%s_t%d' % (r['id'], k + 1), 'tube_' + r['kind'].lower(), (x + math.cos(a) * d, y + math.sin(a) * d, z + 36), (0, r['yaw'], 0))


# ---------------------------------------------------------------- pools and sounds: the counts are read from the script, never typed again
def pool_counts():
    t = open(X.PROJECT + '/src/00_cfg_core.js', encoding='utf8').read(); m = re.search(r'POOL:\s*\{([^}]*)\}', t)[1]
    return {k: int(v) for k, v in re.findall(r'(\w+)\s*:\s*(\d+)', m)}


def sound_pools():
    t = open(X.PROJECT + '/src/09_cfg_sound.js', encoding='utf8').read(); t = t[t.index('EVENTS'):t.index('SAME')]
    return {k: int(v) for k, v in re.findall(r'(\w+)\s*:\s*\{\s*pool:\s*(\d+)', t)}


FLAT = ('prep', 'go', 'last', 'cap_e', 'cap_w', 'win_e', 'win_w', 'draw')


def pools(C, store):
    n = pool_counts(); many = lambda k: range(1, n[k] + 1)
    for key, name, role in (('SHELL', 'shell', 'shell'), ('ROCKET', 'rocket', 'rocket'), ('MISSILE', 'missile', 'missile'), ('PICKUP', 'pickup', 'pickup'),
        ('MINE', 'mine', 'mine'), ('TRACER', 'fx_tracer', 'tracer')):
        for i in many(key):
            q = store(); C.dyn('cf_%s_%d' % (name, i), role, q)
            if name in ('rocket', 'missile'): C.fx('cf_%s_%d_trail' % (name, i), 'trail', q, parentname='cf_%s_%d' % (name, i))
    for key, name in (('BOOM', 'boom'), ('SMOKE', 'smoke'), ('MUZZLE', 'muzzle')):
        for i in many(key): C.fx('cf_fx_%s_%d' % (name, i), name, store())
    for i in range(1, 9): C.dyn('cf_crate_%d' % i, 'crate', store())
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
    store = Store(C); lobby(C); marks(C); machines(C, store); racks(C); lamps(C); halls(C); pools(C, store); fall(C); play_clips.build(C); play_nav.build(C); play_sound.build(C)
