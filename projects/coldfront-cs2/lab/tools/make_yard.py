"""make_yard.py: the ONE source of the mg_tanklab yard. Writes ../yard.json (geometry, named points, tanks, tours) and
../entities.json (every entity with its keyvalues). FROZEN by CONTRACT.md: change it here, never in the JSON.
usage: python tools/make_yard.py [--check] [--fgd]     --fgd also checks class and key names against the installed FGDs
AI-generated (Claude) for skink52's mg_tanklab. Everything here is simulated until seen in CS2."""
import json, math, os, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
REPO = 'C:/source1/cs2mapping'

S, P, B = [], {}, []          # solids, points, boards


def box(id, x0, y0, z0, x1, y1, z1, mat, **k):
    S.append(dict(id=id, kind='box', mins=[x0, y0, z0], maxs=[x1, y1, z1], mat=mat, **k))


def wedge(id, x0, y0, z0, x1, y1, z1, rise, mat):
    S.append(dict(id=id, kind='wedge', mins=[x0, y0, z0], maxs=[x1, y1, z1], rise=rise, mat=mat))


def bnd(s):           # bounds on the map of a solid that may be turned (yaw about its centre; mins / maxs are its shape before that)
    a, b, w = s['mins'], s['maxs'], math.radians(s.get('yaw', 0))
    if not w: return s
    c, k = abs(math.cos(w)), abs(math.sin(w)); hx, hy, mx, my = (b[0] - a[0]) / 2, (b[1] - a[1]) / 2, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    X, Y = hx * c + hy * k, hx * k + hy * c
    return dict(s, mins=[mx - X, my - Y, a[2]], maxs=[mx + X, my + Y, b[2]])


def pt(name, x, y, z=0, yaw=0): P[name] = [x, y, z, yaw]
def board(name, x, y, z, yaw, text): B.append(dict(name='bd_' + name, origin=[x, y, z], yaw=yaw, text=text))


W, FLOOR0 = 4096, -192
# ---- floor (top z 0) with the two pits cut out
PY0, PY1 = 1056, 1376
box('floor_s', -W, -W, FLOOR0, W, PY0, 0, 'floor'); box('floor_n', -W, PY1, FLOOR0, W, W, 0, 'floor')
xs = [-W, -3200, -3104, -2560, -2304, W]
box('floor_m0', xs[0], PY0, FLOOR0, xs[1], PY1, 0, 'floor'); box('pit_t1', xs[1], PY0, FLOOR0, xs[2], PY1, -72, 'pit')
box('floor_m1', xs[2], PY0, FLOOR0, xs[3], PY1, 0, 'floor'); box('pit_t2', xs[3], PY0, FLOOR0, xs[4], PY1, -96, 'pit')
box('floor_m2', xs[4], PY0, FLOOR0, 2304, PY1, 0, 'floor'); box('floor_m3', 2944, PY0, FLOOR0, xs[5], PY1, 0, 'floor')
# a shell crater as a trough, 96 deep (skink52, 24 Dec: a tank must be able to drive into holes)
box('crater_u0', 2304, PY0, FLOOR0, 2544, PY1, -96, 'crater'); wedge('crater_dn', 2304, PY0, -96, 2544, PY1, 0, '-x', 'crater'); box('crater_mid', 2544, PY0, FLOOR0, 2704, PY1, -96, 'crater')
box('crater_u1', 2704, PY0, FLOOR0, 2944, PY1, -96, 'crater'); wedge('crater_up', 2704, PY0, -96, 2944, PY1, 0, '+x', 'crater'); pt('crater', 2056, 1216)
# a cliff, 256 high: up by the ramp, down on three sides
wedge('cliff_up', 2048, 2240, 0, 2816, 2560, 256, '+x', 'cliff'); box('cliff_top', 2816, 2240, 0, 3200, 2560, 256, 'cliff'); pt('cliff', 1800, 2400)
# ---- perimeter: 192 high wall + sky shell written by the map builder from bounds
for n, a in dict(w=(-W, -W, -W + 32, W), e=(W - 32, -W, W, W), s=(-W + 32, -W, W - 32, -W + 32), n=(-W + 32, W - 32, W - 32, W)).items():
    box('rim_' + n, a[0], a[1], 0, a[2], a[3], 192, 'wall')
# ---- lanes A and E (E1): one set of kerbs across both
for h, x in ((8, -1536), (16, -1024), (24, -512), (32, 1024)): box('kerb%d' % h, x, -1408, 0, x + 96, -640, h, 'kerb')
pt('laneA', -3584, -1216); pt('laneA_end', 1536, -1216); pt('laneE', -3584, -832); pt('laneE_end', 1536, -832); pt('bystander', -2560, -1024, 0, 180); pt('bystander_kerb', -720, -1024, 0, 180)     # between the lanes, equally far from both; the second one between the 16 and the 24 kerb
# ---- ramp row y 480..800
for n, d, x0, x1, x2, x3 in ((10, 10, -3584, -2858, -2538, -1812), (20, 20, -1536, -1184, -864, -512), (30, 30, -256, -34, 286, 508)):
    wedge('r%d_up' % n, x0, 480, 0, x1, 800, 128, '+x', 'ramp'); box('r%d_top' % n, x1, 480, 0, x2, 800, 128, 'ramp')
    wedge('r%d_dn' % n, x2, 480, 0, x3, 800, 128, '-x', 'ramp')
wedge('r40_up', 768, 480, 0, 920, 800, 128, '+x', 'ramp'); box('r40_top', 920, 480, 0, 1240, 800, 128, 'ramp')
pt('ramps', -3808, 640); pt('ramps_end', 608, 640); pt('r40', 560, 640); pt('r40_top', 1080, 640, 128)
# ---- trench row and dock y 1056..1376
pt('trench', -3584, 1216); pt('trench_end', -2720, 1216); pt('pit2', -2768, 1216)
wedge('dock_up', -2048, PY0, 0, -1792, PY1, 64, '+x', 'ramp'); box('dock_top', -1792, PY0, 0, -1408, PY1, 64, 'ramp')
pt('dock', -2200, 1216); pt('dock_end', -960, 1216)
# ---- wall pad
box('wallpad', 2800, -1408, 0, 2832, -640, 128, 'wall'); box('clipwall', 2272, -1408, 0, 2288, -640, 256, 'clip', tag='playerclip')
pt('wallpad', 2560, -1024)
# ---- alley 190 and doorway 190
for n, y0, y1 in (('s', 1697, 1761), ('n', 1951, 2015)): box('alley_' + n, -3584, y0, 0, -2560, y1, 160, 'wall')
box('door_s', -2048, 1536, 0, -2016, 1761, 192, 'wall'); box('door_n', -2048, 1951, 0, -2016, 2176, 192, 'wall')
box('door_lintel', -2048, 1761, 135, -2016, 1951, 192, 'wall', tag='overhead')
pt('alley', -3808, 1856); pt('alley_mid', -3072, 1856); pt('door_end', -1792, 1856)
# ---- S-bend street 260 wide
for i, a in enumerate(((-1536, 1694, -606, 1726), (-1536, 1986, -898, 2018), (-930, 2018, -898, 2658), (-898, 2626, 128, 2658), (-638, 1726, -606, 2334), (-638, 2334, 128, 2366))):
    box('sbend%d' % i, a[0], a[1], 0, a[2], a[3], 160, 'wall')
pt('sbend', -1728, 1856)
P['sbend_path'] = [[-1728, 1856], [-820, 1908], [-768, 2176], [-716, 2444], [60, 2488]]   # every bend point lets the 158 u hull pivot in place; the last one leaves the 144 u nose 20 u before the pen's wall (x 224)
# ---- crowd pen (E10): 1280 x 1280 inside, opening in the west side
for i, a in enumerate(((224, 1504, 1568, 1536), (224, 2816, 1568, 2848), (1536, 1536, 1568, 2816), (224, 1536, 256, 2046), (224, 2306, 256, 2816))):
    box('pen%d' % i, a[0], a[1], 0, a[2], a[3], 96, 'wall'); box('pencl%d' % i, a[0], a[1], 96, a[2], a[3], 256, 'clip', tag='playerclip')
pt('pen', 896, 2176); pt('pen_in', 440, 2176); P['pen_min'] = [288, 1568]; P['pen_max'] = [1504, 2784]
# ---- E2 pads: the pad centre is where the tank ends the front push; wall 400 ahead of it
PADS = [('P1', -3072, -2304), ('P2', -2048, -2304), ('P3', -1024, -2304), ('P4', 0, -2304), ('P5', 1024, -2304), ('P6', -3072, -3200), ('P7', -2048, -3200), ('P8', -1024, -3200)]
for id, x, y in PADS:
    box('wall_' + id, x + 400, y - 192, 0, x + 432, y + 192, 128, 'wall'); pt('pad_' + id, x, y)
# ---- E3 range: hull runs along y at x 3072, shooters west, baits low behind it (a line to them crosses the hull at z 30..80), lures in front of it
# (bots only fire at what they see; what misses or goes through a lure hits the hull), backstop
box('bait_block', 3232, -2816, 0, 3296, -1792, 48, 'wall'); box('backstop', 3360, -2816, 0, 3392, -1792, 256, 'wall')
pt('range_a', 3072, -2752, 0, 90); pt('range_b', 3072, -1856, 0, 90); pt('range_mid', 3072, -2304, 0, 90)
for i in range(4): pt('shooter%d' % (i + 1), 2176, -2400 + 64 * i); pt('bait%d' % (i + 1), 3186, -2400 + 64 * i, 0, 180); pt('lure%d' % (i + 1), 2952, -2400 + 64 * i, 0, 180)
# ---- tank against tank, E4, sight range
pt('tvt', 2560, 640); pt('tvt_a', 2176, 640, 0, 0); pt('tvt_b', 2944, 640, 0, 180); pt('e4_a', 2368, 1856); pt('e4_b', 2816, 1856)
pt('sight', -3712, -1632)
for i, d in enumerate((500, 1000, 1500, 2000, 3000, 4000, 6000)):
    s = 64 if i % 2 else -64
    box('tgt%d' % d, -3712 + d - 16, -1632 + s - 16, 0, -3712 + d + 16, -1632 + s + 16, 72, 'target')
    board('sight%d' % d, -3712 + d, -1632 + s, 88, 180, '%d u / %d m' % (d, round(d * .0254)))
# ---- zoom marks: two 128 u boards, 400 u from middle to middle. For E7 1200 u in front of the sight point, for the gunship flat on the ground under the orbit's centre
for i, k in enumerate((-200, 200)):
    box('zoom%d' % i, -2512 - 8, -1632 + k - 64, 0, -2512 + 8, -1632 + k + 64, 128, 'target'); box('air%d' % i, k - 64, 250 - 64, 0, k + 64, 250 + 64, 4, 'target')
# ---- E4: a left-hand curve on the open floor, then a pivot. The viewer stands inside the curve
pt('curve', 2100, 1240, 0, 0); pt('curve_view', 2300, 1560, 0, 270)
# ---- walls at 15, 30 and 45 deg to the axes: a hull that slides along a wall no grid line follows. Start: heading 0, the right front corner 400 west of the wall's face 120 u in from its end
for d, x in ((15, -1000), (30, 400), (45, 1800)):
    box('turn%d' % d, x - 320, 3500 - 16, 0, x + 320, 3500 + 16, 160, 'wall', yaw=d); c, k = math.cos(math.radians(d)), math.sin(math.radians(d))
    pt('turn%d' % d, round(x - 200 * c) - 544, round(3500 - 200 * k + 16 / c) + 66)
# ---- hub, holding pen, look booth
for i in range(32):
    pt('spawn_t%d' % (i + 1), -3840 + 96 * (i % 16), -352 + 96 * (i // 16)); pt('spawn_ct%d' % (i + 1), -3840 + 96 * (i % 16), 128 + 96 * (i // 16))
for i, a in enumerate(((3552, 2528, 4064, 2560), (3552, 3040, 4064, 3072), (3552, 2560, 3584, 3040))): box('hold%d' % i, a[0], a[1], 0, a[2], a[3], 160, 'wall')
pt('hold', 3824, 2800); pt('booth_plain', 3856, 3968); pt('booth_thermal', 4000, 3968); pt('home', -2400, -80, 0, 0)
# a crowd for the overhead look test, on the open north-east floor
pt('crowd_look', 2560, 2816)

# ============================================================== tanks
APC = 'models/props/de_inferno/hr_i/inferno_apc/inferno_apc.vmdl'
MON = 'models/vehicles/tank_monument_01/tank_monument_01.vmdl'; TUR = 'models/vehicles/tank_monument_01/tank_monument_01_turret.vmdl'
SZ = {'apc': dict(hull=dict(x0=-142, x1=144, y=66, z0=0, z1=90), ring=[-10, 0, 88]),
      'monument': dict(hull=dict(x0=-129, x1=135, y=65, z0=0, z1=76), ring=[-10, 0, 72.8])}
# form: solid = plain solid hull, no push | solidpush | excl = interactExclude "player" + push | nocol = collision off for everything, push
#       exclmove = interactExclude "player,player_movement" (both names are in vphysics2.dll; which one a walking player uses is what E2's probe asks)
#       phys = architecture E | mixed = Valve's tank monument, whose model has several physics parts, some of which do and some of which do not let players
#       through: a reference only, never ranked. The real test of an exclusion written in the model is a small hull model of our own (STATUS.md)
#       pair = invisible solid hull with interactExclude + a separate non-solid drawn hull (the real map's layout)
T = {}
def tank(id, form, x, y, yaw=0, size='apc', turret='world', lag='0'):
    T[id] = dict(form=form, arch='E' if form == 'phys' else 'A', home=[x, y, 0, yaw], size=size, turret=turret, lag=lag)
for (id, x, y), f in zip(PADS, ('solid', 'solidpush', 'excl', 'nocol', 'phys', 'mixed', 'pair', 'exclmove')):
    tank(id, f, x - 256, y, size='monument' if f == 'mixed' else 'apc')
for i, x in enumerate((-1536, -1024, -512, 0)): tank('D%d' % (i + 1), 'pair' if i == 0 else 'excl', x, -32, turret='parent' if i == 1 else 'world')
tank('X1', 'phys', 640, -32); tank('X2', 'phys', 1152, -32); tank('L1', 'excl', 1664, -32, lag='1')

# ============================================================== entities
E = []
def ent(cls, name, x, y, z, pitch=0, yaw=0, roll=0, **k):
    kv = {('targetname' if n == 'name' else n): str(v) for n, v in k.items()}
    if name: kv = dict(targetname=name, **kv)
    E.append(dict(cls=cls, name=name or '', origin=[x, y, z], angles=[pitch, yaw, roll], keys=kv))
def prop(name, model, x, y, z, yaw=0, cls='prop_dynamic_override', **k):
    kv = dict(model=model, model_archetype='', solid='6', spawnflags=str(512 | 2048), LagCompensate='0', NoInterpolate='0', CreateNavObstacle='0',
              fademindist='-1', fademaxdist='0', disableshadows='0'); kv.update(k)
    ent(cls, name, x, y, z, yaw=yaw, **{a: b for a, b in kv.items()})

EXCL = dict(excl='player', pair='player', exclmove='player,player_movement')
for id, t in T.items():
    x, y, z, yaw = t['home']; f = t['form']; hm = MON if t['size'] == 'monument' else APC; r = SZ[t['size']]['ring']; n = 'tk_%s_' % id
    if f == 'phys':
        # damagetoenablemotion / forcetoenablemotion are deliberately NOT written (any value, even 0, spawns it motion-disabled)
        ent('prop_physics_override', n + 'hull', x, y, z + 2, yaw=yaw, model=hm, health='100000', spawnflags='2', massScale='6', inertiaScale='2',
            forcenavignore='1', nonavmeshblocker='1', fademindist='-1', fademaxdist='0')
    else:
        k = dict(health='100000', LagCompensate=t['lag'])
        if f in EXCL: k['interactExclude'] = EXCL[f]
        if f == 'nocol': k['spawnflags'] = str(512 | 2048 | 256)
        if f == 'pair': k.update(rendermode='kRenderNone', disableshadows='1')
        prop(n + 'hull', hm, x, y, z, yaw, **k)
        if f == 'pair': prop(n + 'vis', hm, x, y, z, yaw, cls='prop_dynamic_override', solid='0', health='0')
    tk = dict(health='100000', LagCompensate=t['lag'])
    if f in ('nocol',): tk['spawnflags'] = str(512 | 2048 | 256)
    if f in EXCL: tk['interactExclude'] = EXCL[f]
    if f == 'phys': tk['solid'] = '0'
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    prop(n + 'turret', TUR, x + c * r[0] - s * r[1], y + s * r[0] + c * r[1], z + r[2], yaw, **tk)
    ent('info_target', n + 'cam', x, y, z + 150, yaw=yaw, spawnflags='2')
# running-gear strip (E8): two hulls with material groups, one animated fan
prop('gear_skin8', MON, -2300, 3000, 0, 270, health='0'); prop('gear_skin16', MON, -1900, 3000, 0, 270, health='0')
prop('gear_anim', 'models/props/de_inferno/hr_i/inferno_ceiling_fan/inferno_ceiling_fan.vmdl', -1500, 3000, 160, 0, solid='0', health='0', StartingAnim='idle', idleanim='idle')
pt('gear', -1900, 2600, 0, 90)
# wheel markers (E1/E8 track feel): four each side, driven by the script on D1 only
for i in range(8): prop('wheel_%d' % (i + 1), 'models/props/de_inferno/hr_i/inferno_apc/inferno_apc_wheel.vmdl', -1536 + 60 * (i % 4) - 90, -32 + (66 if i < 4 else -66), 25, 0, solid='0', health='0')
# shells: small solid-free balls moved with Move; parked under the booth floor level is not needed, they wait in the holding pen corner
for i in range(24): prop('shell_%d' % (i + 1), 'models/props/de_dust/hr_dust/dust_soccerball/dust_soccer_ball001.vmdl', 3616 + 16 * (i % 12), 2600 + 24 * (i // 12), 8, 0, solid='0', health='0', disableshadows='1')
for i in range(8):
    ent('info_particle_system', 'fx_boom_%d' % (i + 1), 3700, 2700, 32, effect_name='particles/explosions_fx/explosion_hegrenade_brief.vpcf', start_active='0')
for i in range(2): ent('info_particle_system', 'fx_dust_%d' % (i + 1), 3700, 2740, 32, effect_name='particles/ambient_fx/apc_wheeldust.vpcf', start_active='0')
for n, ev, src in (('snd_idle_D1', 'bank.truck', 'tk_D1_hull'), ('snd_drive_D1', 'train_move', 'tk_D1_hull'), ('snd_idle_X1', 'bank.truck', 'tk_X1_hull'),
                   ('snd_fix_1', 'bank.truck', ''), ('snd_fix_2', 'train_move', ''), ('snd_fire_1', 'BaseGrenade.Explode', ''), ('snd_boom_1', 'c4.explode', ''), ('snd_boom_2', 'BaseGrenade.Explode', '')):
    ent('point_soundevent', n, -1536, -32, 64, soundName=ev, sourceEntityName=src, startOnSpawn='0', toLocalPlayer='0', stopOnNew='1', saveAndRestore='0', entityIndexSelection='1' if src else '0')
# gunship probe
GS = dict(model='models/vehicles/airplane_medium_01/airplane_medium_01_landed.vmdl', center=[0, 0], radius=3400, height=3500, speed=535, alt=dict(radius=4300, height=3800, speed=680))
prop('gs_hull', GS['model'], 3400, 0, 3500, 90, solid='0', health='0'); ent('info_target', 'gs_cam', 3400, 0, 3420, spawnflags='2'); ent('info_target', 'gs_dolly', 3400, 0, 3420, spawnflags='2')
# looks: master volume over all, a thermal volume in half of the booth (which look follows the PAWN is question G4)
VOL = [dict(cls='post_processing_volume', name='pp_main', mins=[-W, -W, -192], maxs=[W, W, 5600], keys=dict(postprocessing='', master='1', fadetime='0.2', enableexposure='1', minexposure='0.6', maxexposure='1.6', exposurespeedup='1', exposurespeeddown='1')),
       dict(cls='post_processing_volume', name='pp_thermal', mins=[3936, 3872, 0], maxs=[4064, 4064, 192], keys=dict(postprocessing='lighting/postprocessing/mg_tanklab/thermal.vpost', master='0', fadetime='0.1', enableexposure='0'))]
ent('env_fog_controller', 'fog_main', 0, 0, 256, spawnflags='1', fogenable='1', fogcolor='150 160 170', fogstart='1500', fogend='9000', fogmaxdensity='0.6', farz='12000')
ent('env_fog_controller', 'fog_gun', 0, 0, 288, spawnflags='0', fogenable='1', fogcolor='40 44 48', fogstart='6000', fogend='16000', fogmaxdensity='0.15', farz='20000')
ent('light_environment', 'sun', 0, 0, 5000, pitch=48, yaw=35); ent('env_sky', 'sky', 0, 0, 512); ent('env_combined_light_probe_volume', 'probes', 0, 0, 0)
ent('info_map_parameters', 'map_params', 0, 0, 64, buying='3', usenormalspawnsfordm='1', disableautogenerateddmspawns='1')
ent('point_script', 'script', 0, 0, 96, cs_script='maps/scripts/mg_tanklab.vjs')
for i in range(32):
    a, b = P['spawn_t%d' % (i + 1)], P['spawn_ct%d' % (i + 1)]
    ent('info_player_terrorist', '', a[0], a[1], 8, enabled='1', priority='0'); ent('info_player_counterterrorist', '', b[0], b[1], 8, enabled='1', priority='0')
# boards
for id, x, y in PADS: board('pad_' + id, x + 396, y, 160, 180, 'E2 %s\n%s' % (id, T[id]['form']))
for n, x, y, z, yaw, t in (('lanes', -3700, -1024, 128, 180, 'E1 lanes\nA south / E north'), ('ramps', -3650, 640, 128, 180, 'ramps\n10 20 30 40'), ('trench', -3650, 1216, 128, 180, 'trench 72 / pit 96 / dock 64'),
    ('alley', -3650, 1856, 200, 180, 'alley + door 190'), ('sbend', -1580, 1856, 200, 180, 'street 260'), ('pen', 210, 2176, 180, 180, 'E10 crowd'), ('range', 2100, -2304, 180, 180, 'E3 range'),
    ('tvt', 2048, 640, 160, 180, 'tank v tank'), ('gear', -1900, 3100, 200, 270, 'E8  8/s   16/s   anim'), ('crater', 2296, 1040, 150, 180, 'CRATER'), ('cliff', 2040, 2224, 170, 180, 'CLIFF  256 HIGH')): board(n, x, y, z, yaw, t)
for b in B:
    ent('point_worldtext', b['name'], *b['origin'], yaw=b['yaw'], message=b['text'], enabled='1', fullbright='1', color='255 230 150 255', font_size='60', world_units_per_pixel='0.4', justify_horizontal='1', justify_vertical='1')
ent('point_worldtext', 'bd_result', -2300, -80, 150, yaw=180, message='!help', enabled='1', fullbright='1', color='200 255 200 255', font_size='48', world_units_per_pixel='0.3', justify_horizontal='1', justify_vertical='1')

# ============================================================== nav, tours
NAV = [[-3900, -500, 4, -3700, -300, 12], [896 - 64, 2176 - 64, 4, 896 + 64, 2176 + 64, 12], [3760, 2740, 4, 3890, 2860, 12]]
TOURS = {'ramps': [[-3808, 640], [608, 640]], 'laneA': [[-3584, -1216], [832, -1216]], 'laneE': [[-3584, -832], [832, -832]], 'trench': [[-3584, 1216], [-2720, 1216]],
         'sbend': P['sbend_path'], 'alley': [[-3808, 1856], [-1792, 1856]], 'dock': [[-2200, 1216], [-960, 1216]],
         'pen': [[-64, 2176], [440, 2176], [896, 2176], [1280, 1840], [1280, 2512], [560, 2512], [560, 1840], [896, 2176]]}
YARD = dict(version=1, units='u', bounds=dict(mins=[-W, -W, FLOOR0], maxs=[W, W, 5632]), sky=dict(half=5632, top=5632), floorZ=0, sizes=SZ, solids=S, points=P,
            pads={id: [x, y] for id, x, y in PADS}, tanks=T, tours=TOURS, gunship=GS, volumes=VOL, navSeeds=NAV, crowdBots=20,
            bake=dict(cell=16, x0=-W, y0=-W, nx=512, ny=512))


# ============================================================== checks
def fail(m): print('FAIL', m); fail.n += 1
fail.n = 0
def ov(a, b): a, b = bnd(a), bnd(b); return all(a['mins'][i] < b['maxs'][i] - 1e-6 and b['mins'][i] < a['maxs'][i] - 1e-6 for i in range(3))
ids = [s['id'] for s in S]
if len(set(ids)) != len(ids): fail('duplicate solid id')
for i, a in enumerate(S):
    if any(a['mins'][k] >= a['maxs'][k] for k in range(3)): fail('empty solid ' + a['id'])
    for b in S[i + 1:]:
        if ov(a, b): fail('overlap %s %s' % (a['id'], b['id']))
names = [e['name'] for e in E if e['name']]
if len(set(names)) != len(names): fail('duplicate entity name: %s' % sorted({n for n in names if names.count(n) > 1}))
def clear(tag, x, y, r, zmin=0):
    for s in map(bnd, S):
        if s['maxs'][2] <= zmin + .5 or s.get('tag') == 'overhead': continue
        dx = max(s['mins'][0] - x, 0, x - s['maxs'][0]); dy = max(s['mins'][1] - y, 0, y - s['maxs'][1])
        if math.hypot(dx, dy) < r: fail('%s (%g,%g) is %.0f from %s, wants %g' % (tag, x, y, math.hypot(dx, dy), s['id'], r))
for id, t in T.items(): clear('tank ' + id, t['home'][0], t['home'][1], 165)
for id, x, y in PADS: clear('pad ' + id, x, y, 165)
for n in ('turn15', 'turn30', 'turn45', 'e4_a', 'e4_b', 'tvt_a', 'tvt_b', 'range_mid', 'wallpad', 'curve'): clear(n, P[n][0], P[n][1], 158)
for n, p in P.items():
    if n.startswith('spawn'):
        clear(n, p[0], p[1], 24)
        for id, t in T.items():
            if math.hypot(p[0] - t['home'][0], p[1] - t['home'][1]) < 200: fail('%s too near tank %s' % (n, id))
ks = list(T)
for i, a in enumerate(ks):
    for b in ks[i + 1:]:
        if math.dist(T[a]['home'][:2], T[b]['home'][:2]) < 330: fail('tanks %s %s too near' % (a, b))
for g in (GS, GS['alt']):
    if g['radius'] + 840 > 5632 or g['height'] + 516 > 5632: fail('orbit leaves the sky shell')
if '--fgd' in sys.argv:
    sys.path.insert(0, REPO + '/create'); sys.path.insert(0, REPO + '/create/dmx'); sys.path.insert(0, REPO + '/tools')
    import primitives; cat = primitives._cat()
    for cls, kv in {(e['cls'], tuple(e['keys'])): (e['cls'], e['keys']) for e in E}.values():
        if not cat.is_entity(cls): fail('no class ' + cls); continue
        known = {k.lower() for k in cat.keys(cls)} | {k.lower() for k in cat.helper_keys(cls)} | {'targetname', 'spawnflags', 'parentname', 'model_archetype'}   # model_archetype: Hammer writes it, no FGD lists it (cs2-gotchas "Props the script moves")
        for k in kv:
            if k.lower() not in known: fail('%s has no key %s in the FGD' % (cls, k))
    for v in VOL:
        known = {k.lower() for k in cat.keys(v['cls'])}
        for k in v['keys']:
            if k.lower() not in known: fail('%s has no key %s in the FGD' % (v['cls'], k))
def dump(o): return json.dumps(o, indent=1) + '\n'
for f, o in (('yard.json', YARD), ('entities.json', E)):
    p = os.path.join(ROOT, f); txt = dump(o)
    if '--check' in sys.argv:
        if not os.path.exists(p) or open(p, encoding='utf-8').read() != txt: fail(f + ' is stale')
    elif not fail.n: open(p, 'w', encoding='utf-8', newline='\n').write(txt)
from collections import Counter
print('%d solids, %d points, %d tanks, %d entities %s' % (len(S), len(P), len(T), len(E), dict(Counter(e['cls'] for e in E))))
print('OK' if not fail.n else '%d problems' % fail.n); sys.exit(1 if fail.n else 0)
