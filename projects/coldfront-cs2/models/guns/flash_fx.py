"""flash_fx.py: particles for a gun whose CS2 class only knows the silenced flash (the G3A3 on weapon_mp5sd). Compiles nothing.

  python models/guns/flash_fx.py [--out <addon folder>]      writes particles/coldfront/cf_gun_*.vpcf, then checks them (exit 1 on a mistake)

WHY: CS2 shows a shot's flash from the class's firing CLIP (animation/anims/viewmodel|world/rifle/..._<gun>.vnmclip, event CNmClipDocEvent_Particle), not from the gun's .vmdl. A clip in an
addon is not read (gotcha 153). Two ways that need no clip; cf_guns.py FLASH says which one is in use:
  field    (dead) weapons.vdata m_szMuzzleFlashParticle + m_szMuzzleFlashParticleConfig: "Effect when firing this weapon" in the dll, used by no gun of CS2. Stock particle, nothing of ours
  tracer   cf_gun_tracer: CS2's tracer in one shot of three, as before, and the rifle's flash at its start in every shot (m_nTracerFrequency 1). Control point 0 = muzzle, 1 = where the shot ends
cf_gun_probe is for a test only: a green line out of control point 0 along its x axis, to see where it is and where it points.
Seen in CS2 on 27 Dec 2026: `field` shows nothing at all; `tracer` does, at the muzzle in first person and on another man's gun (yourself in third person: about 50 u ahead). In use: tracer.
No Valve file is copied: stock particles are named by path. AI-generated (Claude) for skink52."""
import glob, math, os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.environ.get('CF_FX', 'D:/work/warfare3/fx/final'))
import tank_fx as F, fx_check as K
import kv3text as T

OUT = 'D:/work/warfare3/own/guns/out'; ME = 'cf_gun_'; S = 'particles/unified_weapon_fx/uweapon_'; TRACER = 'particles/weapons/cs_weapon_fx/weapon_tracers_assrifle.vpcf'; GROUP = 7
# our own small flash. The stock rifle flash (uweapon_muzzleflash_rifl_smoke, _break, uweapon_muzflsh_ak47_primaryflash) was tried on 27 Dec: under a tracer it strings its puffs 120 u along the
# line of fire and puts a glow far behind the muzzle, because its other control points are a tracer's here
FLASH = ['core', 'tongue', 'side', 'puff']; HOT = [(0, 'fff0c8'), (.5, 'ffb050'), (1, 'e06a20')]
LAYERS = {'core': dict(born=[(2, 0, 0)], life=(.030, .045), at=((1, -.5, -.5), (5, .5, .5)), size=(9, 13, 1.3, .7), see=[(0, 1), (.5, .7), (1, 0)], colour=HOT, bright=5.0, own=1, sheet='glow', add=True),
          'tongue': dict(born=[(5, 0, 0)], life=(.030, .055), at=((1, -.8, -.8), (11, .8, .8)), speed=((60, -8, -8), (260, 8, 8)), drag=6, size=(5, 9, 1.6, .7), see=[(0, .9), (.5, .6), (1, 0)], colour=HOT, bright=6.0, own=1, sheet='flame', add=True),
          'side': dict(born=[(4, 0, 0)], life=(.025, .040), at=((0, -1, -1), (2, 1, 1)), speed=((20, -170, -90), (90, 170, 170)), drag=6, size=(4, 7, 1.5, .7), see=[(0, .8), (.5, .5), (1, 0)], colour=HOT, bright=5.0, own=1, sheet='flame', add=True),
          'puff': dict(born=[(3, .01, .04)], life=(.25, .45), at=((2, -1, -1), (10, 1, 1)), speed=((30, -14, -4), (120, 14, 16)), drag=5, size=(5, 8, 3.0, .7), see=[(0, 0), (.1, .22), (.4, .10), (1, 0)], colour=[(0, 'd8d2c8')], bright=1.0, own=.125, sheet='smoke'),
          'light': dict(born=[(1, 0, 0)], life=(.05, .05), at=((6, 0, 2), (6, 0, 2)), size=(200, 200, 1, .5), see=[(0, 1), (.4, .7), (1, 0)], colour=[(0, 'ffb060')], bright=.35, sheet='light'),
          'probe': dict(born=[(24, 0, .1)], life=(.6, .6), at=((0, 0, 0), (0, 0, 0)), speed=((200, 0, 0), (200, 0, 0)), size=(5, 5, 1, .5), see=[(0, 1), (1, 1)], colour=[(0, '20ff40')], bright=4.0, own=1, sheet='glow', add=True)}
child = lambda p: dict(m_ChildRef=T.Flagged('resource', p))
own = lambda n: F.DIR + ME + n + '.vpcf'


def parent(kids, pre=(), **k):
    d = {'_class': 'CParticleSystemDefinition', 'm_nBehaviorVersion': 12, 'm_nMaxParticles': 1, 'm_bInfiniteBounds': True, **k}      # a tracer crosses the map: no box around its start
    if pre: d['m_PreEmissionOperators'] = list(pre)
    return dict(d, m_Children=[child(p) for p in kids])


# 0 turned towards 1, or the flame would point along the map's x axis. 5 = scale, read by stock flashes only
AIM = [F.op('C_OP_SetSingleControlPointPosition', m_nCP1=5, m_bUseWorldLocation=True, m_vecCP1Pos=[1.0, 1.0, 1.0]), F.op('C_OP_SetCPOrientationToPointAtCP', m_nInputCP=1, m_nOutputCP=0)]
ONE = F.op('C_OP_ChooseRandomChildrenInGroup', m_nChildGroupID=GROUP, m_bRunOnce=True, m_flNumberOfChildren=F.lit(1))


def files():
    W = {n: F.layer(q) for n, q in LAYERS.items()}
    W['line'] = parent([TRACER], m_nGroupID=GROUP)
    for n in ('none1', 'none2'): W[n] = {'_class': 'CParticleSystemDefinition', 'm_nBehaviorVersion': 12, 'm_nMaxParticles': 1, 'm_nGroupID': GROUP}
    W['tracer'] = parent([own(n) for n in ('line', 'none1', 'none2')] + [own(n) for n in FLASH + ['light']], AIM + [ONE])
    W['tracer_probe'] = parent([TRACER, own('light' if os.environ.get('CF_PROBE') == 'light' else 'probe')], AIM)
    return W


def write(out):
    d = out + '/' + F.DIR; os.makedirs(d, exist_ok=True); W = files()
    for f in glob.glob(d + ME + '*.vpcf'):
        if os.path.basename(f)[len(ME):-5] not in W: os.remove(f)
    for n, o in W.items(): open(d + ME + n + '.vpcf', 'w', encoding='utf-8', newline='\n').write(T.dumps(T.KV3(F.HDR, o)))
    return W


def check(out, say=print):
    O = {f[len(out) + 1:].replace('\\', '/'): K.plain(T.load(f).root) for f in sorted(glob.glob(out + '/' + F.DIR + ME + '*.vpcf'))}; bad = vals = 0
    if set(O) != {own(n) for n in files()}: say('  ERROR files: %s' % sorted(O)); bad += 1
    for n, o in O.items():
        err, warn, k = K.names(o, O); vals += k
        if o.get('m_Emitters'): err += K.shine(o) + K.burden(o)[2]
        for e in err: say('  ERROR %s: %s' % (n, e))
        for w in warn: say('  warn  %s: %s' % (n, w))
        bad += len(err)
    say('flash particles: %d files, %d values checked, %d errors' % (len(O), vals, bad)); return bad


if __name__ == '__main__':
    a = sys.argv[1:]; out = (a[a.index('--out') + 1] if '--out' in a else OUT).replace('\\', '/'); write(out); sys.exit(1 if check(out) else 0)
