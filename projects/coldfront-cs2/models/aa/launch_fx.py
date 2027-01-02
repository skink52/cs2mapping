"""launch_fx.py: the particles of rockets, missiles and shells: launch, dust, motor and smoke trail, and what they do when they hit. Writes and checks them.

  python -B launch_fx.py [--out <addon folder>]      writes particles/coldfront/cf_rk_*.vpcf and cf_bl_*.vpcf, then checks them (exit 1 on a mistake)
  python -B launch_fx.py --check | --list            only checks | one line a layer
  python -B launch_fx.py --entities                  the map entities the script needs, as the "add" list of create/patch_vmap.py (tools/gen/play.py reads ENTITIES() the same way)

ALL numbers are in LAYERS. Words of a row: see tank_fx.py (CF_FX says where it lies); new here: `sheet='flek'` = flying bits, `turn` = degrees a second.
Frames. cf_rk_launch, cf_rk_eject, cf_rk_dust and the trails: x = the way the round flies. cf_bl_*: z = out of the surface that was hit (on the ground: up), so a wall throws its dust into the street.
Real figures the sizes come from (39.37 u = 1 m for what a man carries): RPG-7 class: booster 115 m/s, motor lit 11 m from the muzzle, burns about half a second, backblast a cone of 30 deg to both sides, 20 m of it dangerous.
What the smoke may hide: a rocket's trail is thin where the gunner looks along it; the wind (WIND) carries it off across the front. Text layout: vpcf66 as tank_fx.py's.
No Valve file is copied: stock pictures and three stock effects are named by path. AI-generated (Claude) for skink52."""
import glob, json, math, os, re, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.environ.get('CF_FX', 'D:/work/warfare3/fx/final'))
import tank_fx as F, fx_check as K
import kv3text as T

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.environ.get('CF_LAUNCHFX', 'F:/CS2Offload/coldfront_r2_20270101/launchfx/fx'); WIND = (0.0, -26.0, 5.0)
FIRE = [(0, 'ffd890'), (.25, 'ff9a3c'), (.6, 'd8561a'), (1, '4a1c08')]; HOT = [(0, 'ffe8b8'), (.45, 'ffa648'), (1, 'c04a14')]; BALL = [(0, 'ffa04a'), (.22, 'd85a18'), (.5, '54200a'), (1, '16100c')]
GAS = [(0, 'd8c8a8'), (.08, 'dcd8ce'), (.5, 'c6c5c1'), (1, 'b8babb')]                         # burnt propellant: pale, a little yellow where it is dense
SNOW = [(0, 'd4d8dc'), (.5, 'dfe2e4'), (1, 'd8dcde')]; STONE = [(0, '8e8272'), (.35, 'a59b8c'), (1, 'b4afa6')]; EARTH = [(0, '3a3027'), (.35, '564a3d'), (1, '867c70')]; SOOT = [(0, '1c1916'), (.4, '34302c'), (1, '6a6762')]
FLIGHT = {'rocket': 2.3, 'missile': 6.2, 'shell': 3.2}          # s of light at most: a little over PROJ life (07_cfg_weapons.js). The script stops it at the hit
SE = 'particles/explosions_fx/'                                  # stock, by path: bits that bounce off nothing and die on the ground, thrown streamers of smoke, the scorch mark
BITS, STREAMERS, SCORCH = SE + 'explosion_hegrenade_snow_debris_small.vpcf', SE + 'explosion_hegrenade_smoketrails.vpcf', SE + 'explosion_hegrenade_decal.vpcf'


def launch():
    """the booster: a short flash at the mouth, and behind the tube a flame of three metres, then a cone of gas. The mouth is the origin, the tube's end lies BACK u behind it"""
    B = -46.0; k = 'cf_rk_launch_'
    return {
        k + 'core': dict(born=[(2, 0, 0)], life=(.045, .06), at=((0, -1, -1), (16, 1, 1)), speed=((200, -8, -8), (500, 8, 8)), drag=6, size=(34, 46, 1.3, .7), see=[(0, .9), (.4, .6), (1, 0)], colour=[(0, 'fff0cc'), (1, 'ff9a3c')], bright=4.0, own=1, sheet='glow', add=True, near=(.5, 1.1)),
        k + 'mouth': dict(born=[(5, 0, .02)], life=(.07, .11), at=((0, -1, -1), (20, 1, 1)), speed=((400, -60, -50), (1000, 60, 60)), drag=7, size=(16, 24, 2.0, .7), see=[(0, .5), (.4, .6), (1, 0)], colour=FIRE, bright=3.0, own=1, sheet='smoke', near=(.5, 1.1)),
        k + 'puff': dict(born=[(9, .02, .10)], life=(1.0, 1.9), at=((4, -4, -4), (50, 4, 4)), speed=((110, -60, -30), (460, 60, 50)), drag=5, wind=WIND, size=(18, 28, 3.4, .7), see=[(0, 0), (.04, .26), (.2, .10), (1, 0)], colour=GAS, bright=1.0, own=.12, sheet='smoke', near=(.22, .6)),
        k + 'grain': dict(born=[(14, 0, .04)], life=(.15, .4), at=((0, -2, -2), (14, 2, 2)), speed=((500, -160, -120), (1500, 160, 170)), drag=3, fall=-300, size=(1.4, 2.6, 1, .5), see=[(0, 1), (.6, .8), (1, 0)], colour=[(0, 'ffe0a0'), (1, 'ff7a28')], bright=2.6, own=1, sheet='spark', add=True, trail=(.014, .026), near=(.6, 1.2)),
        k + 'bcore': dict(born=[(4, 0, .01)], life=(.06, .085), at=((B - 60, -4, -4), (B, 4, 4)), speed=((-1300, -40, -40), (-300, 40, 40)), drag=6, size=(80, 120, 1.4, .7), see=[(0, 1), (.45, .7), (1, 0)], colour=[(0, 'fff0cc'), (1, 'ff8a30')], bright=5.0, own=1, sheet='glow', add=True, near=(.6, 1.3)),
        k + 'bfire': dict(born=[(9, 0, 0), (9, .005, .05)], life=(.09, .17), at=((B - 50, -4, -5), (B - 4, 4, 5)), speed=((-3000, -330, -260), (-700, 330, 300)), drag=7, size=(30, 46, 2.6, .7), see=[(0, .5), (.35, .66), (.7, .4), (1, 0)], colour=FIRE, bright=3.0, own=1, sheet='smoke', near=(.6, 1.3)),
        k + 'bhot': dict(born=[(7, 0, 0), (6, .01, .05)], life=(.07, .13), at=((B - 40, -3, -3), (B - 4, 3, 3)), speed=((-2600, -170, -130), (-800, 170, 150)), drag=7, size=(28, 44, 2.2, .7), see=[(0, .9), (.6, .6), (1, 0)], colour=HOT, bright=9.0, own=1, sheet='flame', add=True, near=(.6, 1.3)),
        k + 'bgas': dict(born=[(16, .01, .06), (14, .06, .20)], life=(2.4, 4.6), at=((B - 70, -8, -8), (B - 8, 8, 8)), speed=((-1900, -300, -190), (-180, 300, 230)), drag=4.6, wind=WIND, size=(34, 56, 3.6, .74), see=[(0, 0), (.02, .62), (.12, .40), (.4, .17), (1, 0)], colour=GAS, bright=1.0, own=.12, sheet='smoke', near=(.3, .8)),
        k + 'light': dict(born=[(1, 0, 0)], life=(.11, .11), at=((B - 40, 0, 0), (B - 40, 0, 0)), size=(900, 900, 1, .5), see=[(0, 1), (.4, .7), (1, 0)], colour=[(0, 'ffb468')], bright=1.5, sheet='light')}


def eject():
    """an anti-air missile: a small charge throws it out, its motor only starts well ahead of the man"""
    L = launch(); k = 'cf_rk_eject_'; keep = {q.replace('_launch_', '_eject_'): dict(v) for q, v in L.items() if q.endswith(('core', 'mouth', 'puff', 'bfire', 'bgas', 'light'))}
    keep[k + 'bfire']['born'] = [(6, 0, .02)]; keep[k + 'bgas']['born'] = [(16, .01, .14)]; keep[k + 'light']['bright'] = .8
    for q in ('bfire', 'bgas', 'bcore'): keep[k + q]['at'] = tuple((x - 22, y, z) for x, y, z in keep[k + q]['at'])          # a longer tube
    return keep


def motor(name, sec, big, hang, gas):
    """flame with its light, halo and sparks ride on the round; the smoke stays where it was made, rolls, swells and drifts for `hang` s"""
    k = 'cf_rk_%s_' % name; N = (0, 0, 0); lo, hi = hang
    return {
        k + 'lit': dict(born=[(2, 0, 0)], life=(.08, .11), at=((-24, 0, 0), (-12, 0, 0)), size=(110 * big, 150 * big, 1.5, .7), see=[(0, 1), (.4, .6), (1, 0)], colour=[(0, 'fff2d4'), (1, 'ff9a40')], bright=4.0, own=1, sheet='glow', add=True, lock=True),
        k + 'smoke': dict(rate=(118 if sec < 3 else 76, sec), life=(lo, hi), at=((-34, -2, -2), (-14, 2, 2)), speed=((-260, -26, -22), (-60, 26, 26)), drag=3.0, wind=WIND, size=(20 * big, 31 * big, 5.2, .62), see=[(0, 0), (.006, .95), (.08, .78), (.28, .50), (.6, .22), (1, 0)], colour=gas, bright=1.12, own=.16, sheet='smoke', near=(.13, .38) if sec < 3 else (.10, .28), turn=(8, 26), torn=.38),          # near: a puff that fills his view goes, or the man who fired sees neither flame nor target (seen in CS2, 2 Jan 2027)
        k + 'rope': dict(rate=(64, sec), life=(2.2, 2.2), at=((-16, 0, 0), (-16, 0, 0)), speed=((-30, -4, -4), (-10, 4, 6)), drag=2.5, wind=WIND, size=(12 * big, 15 * big, 4.2, .6), see=[(0, .95), (.25, .7), (1, 0)], colour=[(0, 'e8e0d0'), (1, 'cfcfcc')], bright=1.5, own=.14, sheet='rope', half=True, tile=260),
        k + 'halo': dict(rate=(50, sec), life=(.06, .06), at=((-20, 0, 0), (-20, 0, 0)), size=(190 * big, 230 * big, 1, .5), see=[(0, .46), (1, .46)], colour=[(0, 'ff9c48')], bright=2.2, own=1, sheet='glow', add=True, lock=True, near=(.5, 1.1)),
        k + 'flame': dict(rate=(150, sec), life=(.045, .075), at=((-17, -.4, -.4), (-13, .4, .4)), speed=((-1700, -30, -30), (-900, 30, 30)), size=(18 * big, 25 * big, .55, .5), see=[(0, .9), (.4, .75), (1, 0)], colour=[(0, 'fff6e0'), (.3, 'ffc060'), (1, 'ff6a1c')], bright=3.4, own=1, sheet='glow', add=True, lock=True),
        k + 'heart': dict(rate=(60, sec), life=(.05, .05), at=((-14, 0, 0), (-14, 0, 0)), size=(34 * big, 44 * big, 1, .5), see=[(0, 1), (1, 1)], colour=[(0, 'fff4dc')], bright=7.0, own=1, sheet='glow', add=True, lock=True, least=.0075),
        k + 'grain': dict(rate=(34, sec), life=(.2, .55), at=((-20, -1, -1), (-14, 1, 1)), speed=((-500, -90, -80), (-100, 90, 110)), drag=2, fall=-260, size=(1.5, 2.6, .7, .5), see=[(0, 1), (.6, .7), (1, 0)], colour=[(0, 'ffd890'), (1, 'ff6a20')], bright=2.6, own=1, sheet='spark', add=True, trail=(.012, .024)),
        k + 'light': dict(rate=(16, sec), life=(.13, .13), at=((-30, 0, 0), (-30, 0, 0)), size=(520 * big, 640 * big, 1, .5), see=[(0, 0), (.5, 1), (1, 0)], colour=[(0, 'ffac60')], bright=1.0, sheet='light', lock=True)}


def shell():
    """the round of the tank gun: the burning base of its tracer, seen from behind as a red-gold point, and the thin line it leaves"""
    k = 'cf_rk_shell_'; s = FLIGHT['shell']; z = ((0, 0, 0), (0, 0, 0))
    return {k + 'smoke': dict(rate=(60, s), life=(1.3, 1.3), at=((-8, 0, 0), (-8, 0, 0)), drag=2.5, wind=WIND, size=(8, 8, 4.5, .6), see=[(0, .42), (.3, .26), (1, 0)], colour=[(0, 'd4d0c8')], bright=1.8, own=.125, sheet='rope', half=True, tile=300),
            k + 'streak': dict(rate=(230, s), life=(.075, .075), at=z, size=(17, 17, .2, .5), see=[(0, 1), (1, 0)], colour=[(0, 'ffce84'), (1, 'ff6a24')], bright=3.6, own=1, sheet='rope', add=True, tile=400),
            k + 'halo': dict(rate=(60, s), life=(.05, .05), at=z, size=(110, 130, 1, .5), see=[(0, .34), (1, .34)], colour=[(0, 'ff8a40')], bright=1.5, own=1, sheet='glow', add=True, lock=True),
            k + 'base': dict(rate=(60, s), life=(.05, .05), at=z, size=(38, 46, 1, .5), see=[(0, 1), (1, 1)], colour=[(0, 'ffdca0')], bright=2.4, own=1, sheet='glow', add=True, lock=True, least=.0030),
            k + 'grain': dict(rate=(30, s), life=(.15, .35), at=((-10, 0, 0), (-4, 0, 0)), speed=((-300, -60, -50), (0, 60, 70)), drag=2, fall=-200, size=(1.6, 2.6, .7, .5), see=[(0, 1), (.6, .7), (1, 0)], colour=[(0, 'ffc870'), (1, 'ff5a18')], bright=2.6, own=1, sheet='spark', add=True, trail=(.012, .022))}


def dust():
    """what the backblast tears off the ground behind him: powder snow, mostly, that stands for a moment and sinks. On the ground under his feet"""
    k = 'cf_rk_dust_'
    return {k + 'sheet': dict(born=[(14, .02, .10)], life=(1.2, 2.6), at=((-190, -40, 6), (-60, 40, 16)), speed=((-760, -330, 14), (-120, 330, 110)), drag=3.6, wind=(0, -20, -4), size=(40, 62, 3.0, .72), see=[(0, 0), (.04, .55), (.3, .28), (1, 0)], colour=SNOW, bright=1.0, own=.12, sheet='smoke', soft=48, near=(.35, .9)),
            k + 'ring': dict(born=[(9, 0, .04)], life=(.7, 1.3), ring=(16, 60, (1, 1, 0), 160, 420), at=((-40, 0, 5), (10, 0, 12)), speed=((-60, 0, 6), (30, 0, 30)), drag=4, wind=(0, -16, 0), size=(24, 38, 2.8, .7), see=[(0, 0), (.05, .32), (.35, .15), (1, 0)], colour=SNOW, bright=1.0, own=.12, sheet='smoke', soft=40, near=(.3, .8)),
            k + 'flake': dict(born=[(26, .02, .08)], life=(.5, 1.3), at=((-150, -30, 4), (-40, 30, 10)), speed=((-900, -300, 60), (-150, 300, 330)), drag=2.4, fall=-420, size=(1.6, 3.6, .8, .5), see=[(0, .9), (.6, .8), (1, 0)], colour=[(0, 'e4e8ec')], bright=1.0, own=.2, sheet='flek', turn=(90, 700))}


def blast(name, s, fire, ground, dirt, tall, stand, sparks=0, chunks=0, smoke=None):
    """one burst. s = size against a rocket on the street, fire 0..1.5, ground = there is a surface to spread on, dirt = colours of what is thrown up, tall = how high (1 = a rocket), stand = s the smoke stands"""
    k = 'cf_bl_%s_' % name; L = {}; q = math.sqrt(s); smoke = smoke or SOOT; n = lambda a: max(1, int(round(a)))
    if fire:
        L[k + 'core'] = dict(born=[(3, 0, 0)], life=(.055, .085), at=((-12 * s, -12 * s, 0), (12 * s, 12 * s, 26 * s)), size=(230 * s, 300 * s, 1.35, .75), see=[(0, 1), (.4, .7), (1, 0)], colour=[(0, 'fff4dc'), (.5, 'ffc468'), (1, 'ff8a30')], bright=6.0, own=1, sheet='glow', add=True, near=(1.0, 2.0))
        L[k + 'ball'] = dict(born=[(n(8 * fire), 0, 0), (n(5 * fire), .02, .10)], life=(.32, .62), ring=(4, 26 * s, (1, 1, .7), 120 * q, 420 * q), at=((0, 0, 6), (0, 0, 20 * s)), speed=((-40, -40, 90 * q), (40, 40, 430 * q * tall)), drag=4.4, size=(62 * s, 92 * s, 2.1, .76), see=[(0, .5), (.2, .75), (.6, .6), (1, 0)], colour=BALL, bright=1.5, own=1, sheet='smoke', near=(.9, 1.8))
        L[k + 'hot'] = dict(born=[(n(9 * fire), 0, 0), (n(5 * fire), .02, .09)], life=(.22, .42), ring=(4, 22 * s, (1, 1, .7), 110 * q, 380 * q), at=((0, 0, 6), (0, 0, 18 * s)), speed=((-40, -40, 90 * q), (40, 40, 400 * q * tall)), drag=4.4, size=(58 * s, 88 * s, 1.9, .72), see=[(0, 1), (.55, .75), (1, 0)], colour=HOT, bright=7.0, own=1, sheet='flame', add=True, near=(.9, 1.8))
        L[k + 'light'] = dict(born=[(1, 0, 0)], life=(.20, .20), at=((0, 0, 50 * s), (0, 0, 50 * s)), size=(1300 * q, 1300 * q, 1, .5), see=[(0, 1), (.35, .55), (1, 0)], colour=[(0, 'ffb468')], bright=1.7, sheet='light')
    if sparks:
        L[k + 'spark'] = dict(born=[(sparks, 0, .02)], life=(.25, .9), at=((-6, -6, 0), (6, 6, 8)), speed=((-820 * q, -820 * q, 60), (820 * q, 820 * q, 1150 * q)), drag=1.4, fall=-700, size=(2.2, 4.6, .7, .5), see=[(0, 1), (.6, .85), (1, 0)], colour=[(0, 'fff0c8'), (.4, 'ffb050'), (1, 'c8481a')], bright=3.0, own=1, sheet='spark', add=True, trail=(.016, .038), near=(.6, 1.2))
    if chunks:          # clods and stones: thrown high, fall back
        L[k + 'chunk'] = dict(born=[(chunks, 0, .03)], life=(.9, 2.0), at=((-14 * s, -14 * s, 2), (14 * s, 14 * s, 14)), speed=((-430 * q, -430 * q, 180), (430 * q, 430 * q, 860 * q * tall)), drag=.35, fall=-800, size=(3.0, 9.0 * q, .9, .5), see=[(0, 1), (.85, 1), (1, 0)], colour=dirt[:2], bright=.9, own=.05, sheet='flek', turn=(120, 900))
    if tall and ground:          # the fountain: narrow, fast, falls into itself
        L[k + 'spout'] = dict(born=[(n(10 * q), 0, .02), (n(6 * q), .03, .09)], life=(1.1, 2.1), at=((-16 * s, -16 * s, 0), (16 * s, 16 * s, 16)), speed=((-150 * q, -150 * q, 260 * q * tall), (150 * q, 150 * q, 1250 * q * tall)), drag=3.4, fall=-160, size=(44 * s, 70 * s, 2.5, .72), see=[(0, .5), (.03, .92), (.35, .6), (1, 0)], colour=dirt, bright=1.0, own=.06, sheet='smoke', near=(.6, 1.3))
    L[k + 'cloud'] = dict(born=[(n(12 * q), .01, .06), (n(6 * q), .06, .20)], life=(1.7, 3.2), ring=(8, 40 * s, (1, 1, .55), 130 * q, 430 * q), at=((0, 0, 4), (0, 0, 26 * s)), speed=((-60, -60, 30), (60, 60, 320 * q)), drag=3.8, wind=WIND, size=(56 * s, 88 * s, 2.9, .74), see=[(0, 0), (.02, .85), (.2, .52), (.5, .2), (1, 0)], colour=dirt, bright=1.0, own=.1, sheet='smoke', near=(.55, 1.2))
    if ground:          # snow swept off the ground, low and fast
        L[k + 'sweep'] = dict(born=[(n(15 * q), 0, .04)], life=(.9, 1.7), ring=(26 * s, 80 * s, (1, 1, 0), 380 * q, 860 * q), at=((0, 0, 7), (0, 0, 15)), speed=((0, 0, 8), (0, 0, 46)), drag=3.8, wind=(0, -18, 0), size=(42 * q, 66 * q, 3.0, .72), see=[(0, .1), (.04, .6), (.3, .3), (1, 0)], colour=SNOW, bright=1.0, own=.12, sheet='smoke', soft=52, near=(.5, 1.0))
    if stand:          # what stands over the place afterwards and drifts away
        L[k + 'column'] = dict(born=[(n(7 * q), .10, .45), (n(6 * q), .45, 1.5)], life=(stand * .6, stand), at=((-26 * s, -26 * s, 10), (26 * s, 26 * s, 60 * s)), speed=((-26, -26, 60), (26, 26, 210 * q)), drag=1.1, wind=(0, -30, 34), size=(70 * s, 104 * s, 2.7, .66), see=[(0, 0), (.06, .55), (.3, .38), (.65, .16), (1, 0)], colour=smoke, bright=.9, own=.05, sheet='smoke', near=(.45, 1.0), turn=(4, 16))
    return L


LAYERS = {**launch(), **eject(), **dust(), **shell(), **motor('rocket', FLIGHT['rocket'], 1.0, (6.0, 9.5), GAS), **motor('missile', FLIGHT['missile'], 1.15, (7.0, 10.0), [(0, 'e6e0d2'), (.1, 'e4e3de'), (1, 'c8cacb')]),
    **blast('ground', 1.0, 1.0, True, EARTH, 1.0, 6.0, sparks=22, chunks=26), **blast('wall', 1.15, 1.1, False, STONE, .9, 6.5, sparks=30, chunks=34, smoke=[(0, '4c4740'), (.4, '6c665e'), (1, '908b83')]),
    **blast('armour', .8, 1.0, False, SOOT, .9, 4.2, sparks=60), **blast('shell', 1.45, 1.0, True, EARTH, 1.25, 7.0, sparks=26, chunks=40), **blast('mine', 1.2, .7, True, EARTH, 1.7, 5.5, sparks=16, chunks=36), **blast('big', 2.3, 1.2, True, EARTH, 1.3, 9.0, sparks=36, chunks=56)}
# the wall that a tank pushes in: no fire, no flash. x = the way it falls, y along the wall, z up; it stands on the ground in the wall's middle
LAYERS.update({'cf_bl_crumble_puff': dict(born=[(16, 0, .12), (12, .12, .55)], life=(2.0, 4.2), at=((-10, -84, 10), (14, 84, 110)), speed=((30, -60, -30), (300, 60, 60)), drag=2.8, fall=-14, wind=WIND, size=(46, 72, 3.0, .7), see=[(0, 0), (.04, .72), (.3, .40), (1, 0)], colour=STONE, bright=1.0, own=.1, sheet='smoke', near=(.5, 1.1)),
    'cf_bl_crumble_foot': dict(born=[(14, .22, .75)], life=(1.8, 3.4), at=((0, -84, 6), (70, 84, 16)), speed=((60, -160, 4), (380, 160, 34)), drag=3.0, wind=(0, -18, 0), size=(48, 74, 3.0, .7), see=[(0, 0), (.05, .6), (.35, .3), (1, 0)], colour=STONE, bright=1.0, own=.1, sheet='smoke', soft=52, near=(.5, 1.1)),
    'cf_bl_crumble_chunk': dict(born=[(20, 0, .2), (12, .2, .6)], life=(.6, 1.3), at=((-8, -80, 16), (12, 80, 112)), speed=((60, -70, -40), (360, 70, 130)), drag=.3, fall=-780, size=(3, 9, .95, .5), see=[(0, 1), (.85, 1), (1, 0)], colour=[(0, '80766a'), (1, '6a6056')], bright=1.0, own=.05, sheet='flek', turn=(120, 700))})
own = lambda p: [n for n in LAYERS if n.startswith(p + '_')]
PARENTS = {p: own(p) for p in ('cf_rk_launch', 'cf_rk_eject', 'cf_rk_dust', 'cf_rk_rocket', 'cf_rk_missile', 'cf_rk_shell', 'cf_bl_ground', 'cf_bl_wall', 'cf_bl_armour', 'cf_bl_shell', 'cf_bl_mine', 'cf_bl_big', 'cf_bl_crumble')}
STOCK = {'cf_bl_ground': [STREAMERS, SCORCH], 'cf_bl_wall': [STREAMERS], 'cf_bl_shell': [STREAMERS, SCORCH], 'cf_bl_mine': [STREAMERS, SCORCH], 'cf_bl_big': [STREAMERS, SCORCH]}      # one level each, few sprites
MOST = dict(cf_rk_launch=110, cf_rk_eject=60, cf_rk_dust=52, cf_rk_rocket=470, cf_rk_missile=670, cf_rk_shell=125, cf_bl_ground=165, cf_bl_wall=150, cf_bl_armour=125, cf_bl_shell=200, cf_bl_mine=175, cf_bl_big=255, cf_bl_crumble=80)
LAST = 1.6          # s after which a burst makes nothing new
WISP = 'materials/particle/smoke_wisp_breakup_01/smoke_wisp_breakup_01_tile.vtex'; PP = 'SPRITECARD_TEXTURE_PP_SCALE_SHADER_EXTRA_DATA%d'
F.TEX['flek'] = 'materials/particle/impact/fleks.vtex'


# ------------------------------------------------------------------ the map entities. The counts are the script's (CONFIG.LAUNCH.POOL in src/07_cfg_weapons.js)
def ENTITIES():
    """[(name, class, {key: value}, parent or '')] in the order the generator makes them"""
    t = open(ROOT + '/src/07_cfg_weapons.js', encoding='utf8').read(); P = {k: int(v) for k, v in re.findall(r'(\w+): (\d+)', re.search(r'FXPOOL: \{([^}]*)\}', t)[1])}; core = open(ROOT + '/src/00_cfg_core.js', encoding='utf8').read(); C = {k: int(v) for k, v in re.findall(r'(\w+): (\d+)', re.search(r'POOL: \{([^}]*)\}', core)[1])}
    fx = lambda n, e, p='': (n, 'info_particle_system', dict(effect_name=F.DIR + e + '.vpcf', start_active='0'), p); snd = lambda n, e, p='': (n, 'point_soundevent', dict(soundName=e, startOnSpawn='0', toLocalPlayer='0', stopOnNew='0', saveAndRestore='0'), p); E = []
    for k, n in P.items(): E += [fx('cf_fx_%s_%d' % (k, i), dict(launch='cf_rk_launch', eject='cf_rk_eject', ldust='cf_rk_dust').get(k) or 'cf_bl_' + k[3:]) for i in range(1, n + 1)]
    for key, e in (('ROCKET', 'rocket'), ('MISSILE', 'missile')): E += [snd('cf_%s_%d_snd' % (e, i), 'cf.motor', 'cf_%s_%d' % (e, i)) for i in range(1, C[key] + 1)]
    return E


SWAP = {'cf_rocket_%d_trail': 'cf_rk_rocket', 'cf_missile_%d_trail': 'cf_rk_missile', 'cf_shell_%d_trail': 'cf_rk_shell'}      # entities the map has already: only their effect_name changes


# ------------------------------------------------------------------ writing
def layer(q):
    s = q['sheet']; o = F.layer(dict(q, sheet='glow') if s == 'flek' else q)
    if s == 'flek':          # flying bits: one of the 25 small pictures each, lit by the scene, turning
        r = o['m_Renderers'][0]; r['m_vecTexturesInput'] = [dict(m_hTexture=T.Flagged('resource', F.TEX['flek']))]; r.pop('m_bUseMixedResolutionRendering', None)
        o['m_Initializers'] += [F.op('C_INIT_RandomSequence', m_nSequenceMin=15, m_nSequenceMax=39), F.init(F.ROLL, 0, 360)]
    if s == 'smoke' and q.get('own', 1) < .9:          # a puff eaten away from its edge inwards, differently each: without it every puff is a flat cut-out (seen in CS2, 1 Jan 2027). As stock's grenade smoke
        o['m_Renderers'][0]['m_vecTexturesInput'].append(dict(m_hTexture=T.Flagged('resource', WISP), m_nTextureBlendMode='SPRITECARD_TEXTURE_BLEND_SUBTRACT', m_flTextureBlend=F.lit(q.get('torn', .55)) if 'rate' in q else dict(m_nType='PF_TYPE_COLLECTION_AGE', m_nMapType='PF_MAP_TYPE_REMAP_BIASED', m_flInput0=0.0, m_flInput1=2.0, m_flOutput0=.42, m_flOutput1=float(q.get('torn', .85))),
            m_TextureControls=dict(m_flFinalTextureOffsetU=F.lit(.1), m_flFinalTextureOffsetV=F.lit(.1), m_flFinalTextureUVRotation=F.lit(40), m_bRandomizeOffsets=True, m_nPerParticleScale=PP % 1, m_nPerParticleOffsetU=PP % 2, m_nPerParticleOffsetV=PP % 2, m_nPerParticleRotation=PP % 1)))
        for f, a in ((39, .7), (40, 0.0)): o['m_Operators'].append(F.op('C_OP_SetFloat', m_nOutputField=f, m_InputValue=dict(F.AGE, m_nMapType='PF_MAP_TYPE_CURVE', m_Curve=F.curve([(0, a), (1, 1)]))))
    if q.get('turn'): a, b = q['turn']; o['m_Initializers'].append(F.init(5, a, b, True)); o['m_Operators'].append(F.op('C_OP_SpinUpdate'))
    if 'rate' in q: o['m_nMaxParticles'] = int(math.ceil(q['rate'][0] * min(q['rate'][1], q['life'][1]))) + 2
    reach = 6000 if 'rate' in q else 1200; o['m_BoundingBoxMin'], o['m_BoundingBoxMax'] = F.V((-reach,) * 3), F.V((reach,) * 3)          # the smoke stays when the round is put away: it must not be left out with it
    return o


def write(out):
    d = out + '/' + F.DIR; os.makedirs(d, exist_ok=True); W = {n: layer(q) for n, q in LAYERS.items()}
    for p, c in PARENTS.items():
        reach = 6000 if p in ('cf_rk_rocket', 'cf_rk_missile', 'cf_rk_shell') else 1200; o = F.parent(c); o['m_Children'] += [dict(m_ChildRef=T.Flagged('resource', x)) for x in STOCK.get(p, [])]; W[p] = dict(o, m_BoundingBoxMin=F.V((-reach,) * 3), m_BoundingBoxMax=F.V((reach,) * 3))
    for f in glob.glob(d + 'cf_rk_*.vpcf') + glob.glob(d + 'cf_bl_*.vpcf'):
        if os.path.basename(f)[:-5] not in W: os.remove(f)
    for n, o in W.items(): open(d + n + '.vpcf', 'w', encoding='utf-8', newline='\n').write(T.dumps(T.KV3(F.HDR, o)))
    return ['%s%s.vpcf' % (F.DIR, n) for n in W]


def check(out, say=print):
    """reads the files back: every word known, every picture there, an end for everything, few sprites"""
    O = {}; bad = vals = 0; F.LONGEST = FLIGHT['missile'] + .1
    for f in sorted(glob.glob(out + '/' + F.DIR + 'cf_rk_*.vpcf') + glob.glob(out + '/' + F.DIR + 'cf_bl_*.vpcf')): O[F.DIR + os.path.basename(f)] = K.plain(T.load(f).root)
    if len(O) != len(LAYERS) + len(PARENTS): say('  ERROR %d files, expected %d' % (len(O), len(LAYERS) + len(PARENTS))); bad += 1
    room = {}
    for p, o in O.items():
        err, warn, n = K.names(o, O); vals += n; err += K.shine(o); a, last, e2 = K.burden(o); err += e2; q = p.split('/')[-1][:-5]; room[q] = a
        if q.startswith('cf_bl_') and last > LAST: err.append('still makes sprites after %.1f s' % last)
        for e in err: say('  ERROR %s: %s' % (q, e))
        for w in warn: say('  warn  %s: %s' % (q, w))
        bad += len(err)
    for p, c in PARENTS.items():
        s = sum(room.get(x, 0) for x in c)
        if s > MOST[p]: say('  ERROR %s: %d sprites, limit %d' % (p, s, MOST[p])); bad += 1
    say('%d particle files, %d values checked, sprites at most: %s, %d errors' % (len(O), vals, ' '.join('%s %d' % (p[3:], sum(room.get(x, 0) for x in c)) for p, c in PARENTS.items()), bad)); return bad


if __name__ == '__main__':
    a = sys.argv[1:]; out = a[a.index('--out') + 1] if '--out' in a else OUT
    if '--list' in a: [print('%-24s %3d at most, life %.2f-%.2f s, %4.0f-%4.0f u grown x %.1f' % (n, F.alive(q)[0], *q['life'], *q['size'][:3])) for n, q in LAYERS.items()]; sys.exit()
    if '--entities' in a: print(json.dumps([dict(targetname=n, classname=c, **k, **(dict(parentname=p) if p else {})) for n, c, k, p in ENTITIES()], indent=1)); sys.exit()
    if '--check' not in a: print('written: %d files to %s' % (len(write(out)), out))
    sys.exit(1 if check(out) else 0)
