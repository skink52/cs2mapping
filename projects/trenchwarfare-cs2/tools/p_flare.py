"""Star shells (10 Dec 2026): the burning flare the script carries over no man's land at night (src/modules/77_flares.js), and the
step 22 deploy list (with the front-score HUD and the script).

The flare is one info_particle_system (tools/patch_flares.py, tw_flare_N) that the script moves every tick, with a dynamic light_omni2
beside it: a hot white core and a soft halo that both follow the entity (C_OP_PositionLock), a thin smoke trail left in the air behind
it, and a few dripping sparks. Field names and layout are the vpcf54 text format p_rain.py writes and IRONFRAME's flare sprites use
(projects/ironframe-cs2/tools/particles.py: those were seen in CS2). Stock textures only, so nothing but the .vpcf files ship.
Every emitter is small (the large translucent sprites are the overdraw cost: cs2-gotchas).

usage: python tools/p_flare.py [out root]      (default out/step22/addon) writes particles/tw/tw_flare*.vpcf and out/step22/deploy_files.txt
Level: written; compiled only after deploy; not seen in game (docs/TESTING.md Y5-Y7). AI-generated (Claude) for skink52.
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'tools'))
from kv3text import KV3, Flagged, dumps      # noqa: E402

HDR = '<!-- kv3 encoding:text:version{e21c7f3c-8a33-41c5-9977-a76d3a32aa0d} format:vpcf54:version{326b1595-45e8-4004-aa5a-3e08655ff51f} -->'
FLARE = 'materials/particle/particle_flares/particle_flare_001.vtex'
SPARK = 'materials/effects/yellowflare.vtex'
SMOKE = 'materials/particle/particle_smokegrenade.vtex'
LIFE, RADIUS, ROT, ALPHA = 1, 3, 4, 7
lit = lambda v: dict(m_nType='PF_TYPE_LITERAL', m_flLiteralValue=float(v))
rnd = lambda a, b, flip=False: dict(m_nType='PF_TYPE_RANDOM_UNIFORM', m_flRandomMin=float(a), m_flRandomMax=float(b),
                                    m_nRandomMode='PF_RANDOM_MODE_CONSTANT', **({'m_bHasRandomSignFlip': True} if flip else {}))


def init(field, lo, hi=None, flip=False):
    d = {'_class': 'C_INIT_InitFloat', 'm_InputValue': lit(lo) if hi is None else rnd(lo, hi, flip)}
    if field != RADIUS: d['m_nOutputField'] = field
    return d


def color(a, b): return {'_class': 'C_INIT_RandomColor', 'm_ColorMin': list(a) + [255], 'm_ColorMax': list(b) + [255]}
def sphere(rmax=0.0, speed=None, bias=None, local=None):
    d = {'_class': 'C_INIT_CreateWithinSphereTransform'}
    if rmax: d['m_fRadiusMax'] = float(rmax)
    if speed: d.update(m_fSpeedMin=float(speed[0]), m_fSpeedMax=float(speed[1]))
    if bias: d['m_vecDistanceBias'] = [float(v) for v in bias]
    if local: d.update(m_LocalCoordinateSystemSpeedMin=[float(v) for v in local[0]], m_LocalCoordinateSystemSpeedMax=[float(v) for v in local[1]])
    return d


def move(drag=None, gravity=None):
    d = {'_class': 'C_OP_BasicMovement'}
    if drag is not None: d['m_fDrag'] = float(drag)
    if gravity is not None: d['m_Gravity'] = [float(v) for v in gravity]
    return d


def fade_out(t, prop=False):
    d = {'_class': 'C_OP_FadeOut', 'm_flFadeOutTimeMin': float(t), 'm_flFadeOutTimeMax': float(t)}
    if not prop: d['m_bProportional'] = False
    return d


def flicker(fmin, fmax, rmin, rmax, field=RADIUS):
    return {'_class': 'C_OP_OscillateScalar', 'm_FrequencyMin': float(fmin), 'm_FrequencyMax': float(fmax), 'm_RateMin': float(rmin),
            'm_RateMax': float(rmax), 'm_nField': field}


def sprites(tex, additive=True, overbright=None, anim=None):
    d = {'_class': 'C_OP_RenderSprites', 'm_vecTexturesInput': [{'m_hTexture': Flagged('resource', tex)}]}
    if overbright: d['m_flOverbrightFactor'] = float(overbright)
    if anim: d.update(m_flAnimationRate=float(anim), m_bAnimateInFPS=True)
    if additive: d['m_nOutputBlendMode'] = 'PARTICLE_OUTPUT_BLEND_MODE_ADD'
    return d


def system(maxp, renderers, ops, inits, rate, children=(), bbox=256.0):
    return {'_class': 'CParticleSystemDefinition', 'm_nBehaviorVersion': 5, 'm_nMaxParticles': maxp,
            'm_BoundingBoxMin': [-bbox] * 3, 'm_BoundingBoxMax': [bbox] * 3,
            'm_Renderers': renderers, 'm_Operators': ops, 'm_Initializers': inits,
            'm_Emitters': [{'_class': 'C_OP_ContinuousEmitter', 'm_flEmitRate': lit(rate)}],
            'm_Children': [{'m_ChildRef': Flagged('resource', 'particles/tw/%s.vpcf' % c)} for c in children]}


WHITE = ((255, 250, 236), (255, 238, 205))
DEFS = {
    # the burning star: small, very bright, flickering; follows the entity
    'tw_flare': system(40, [sprites(FLARE, overbright=3.0)],
                       [{'_class': 'C_OP_Decay'}, move(), fade_out(0.05), flicker(12, 22, 0.6, 1.4), {'_class': 'C_OP_PositionLock'}],
                       [sphere(), init(LIFE, 0.1, 0.14), init(RADIUS, 22, 30), init(ROT, 0, 360, True), color(*WHITE), init(ALPHA, 1.0)],
                       60, children=('tw_flare_halo', 'tw_flare_smoke', 'tw_flare_sparks')),
    # the glow round it (what reads from across the map through the fog)
    'tw_flare_halo': system(6, [sprites(FLARE, overbright=1.2)],
                            [{'_class': 'C_OP_Decay'}, move(), fade_out(0.1), flicker(5, 9, 0.15, 0.3), {'_class': 'C_OP_PositionLock'}],
                            [sphere(), init(LIFE, 0.22, 0.28), init(RADIUS, 150, 210), color(*WHITE), init(ALPHA, 0.26, 0.34)],
                            18, bbox=400.0),
    # the smoke trail: stays where it was made, drifts and spreads, lit grey
    'tw_flare_smoke': system(48, [sprites(SMOKE, additive=False, anim=1)],
                             [{'_class': 'C_OP_Decay'}, move(0.05, (0, 0, 12)), fade_out(1.2, prop=True),
                              {'_class': 'C_OP_InterpolateRadius', 'm_flStartScale': 0.4, 'm_flEndScale': 2.6}],
                             [sphere(4, speed=(4, 14)), init(LIFE, 3.0, 4.0), init(RADIUS, 16, 24), init(ROT, 0, 360, True),
                              color((150, 148, 140), (190, 186, 176)), init(ALPHA, 0.16, 0.24)],
                             12, bbox=600.0),
    # burning drips falling away
    'tw_flare_sparks': system(24, [sprites(SPARK, overbright=2.0)],
                              [{'_class': 'C_OP_Decay'}, move(0.02, (0, 0, -380)), fade_out(0.25)],
                              [sphere(3, speed=(20, 60), bias=(1, 1, 0.3)), init(LIFE, 0.5, 0.8), init(RADIUS, 1.5, 3.0), color(*WHITE), init(ALPHA, 1.0)],
                              18),
}


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(PROJ, 'out', 'step22', 'addon')
    out = os.path.join(root, 'particles', 'tw'); os.makedirs(out, exist_ok=True)
    for n, d in DEFS.items():
        open(os.path.join(out, n + '.vpcf'), 'w', encoding='utf-8', newline='\n').write(dumps(KV3(HDR, d)))
    rel = lambda p: os.path.relpath(p, PROJ).replace('\\', '/')
    L = ['# 10 Dec 2026: front score (HUD tally, script) and star shells (flare particles; the rigs are map entities from tools/patch_flares.py,',
         '# chain stage 8f_flares). FORCE-compile the HUD xml / css and maps/scripts/mg_trenchwarfare.js after the copy (resourcecompiler -f -i).',
         'maps/scripts/mg_trenchwarfare.js   <- src/mg_trenchwarfare.js']
    for f in ('panorama/layout/custom_game/mg_trenchwarfare.xml', 'panorama/styles/custom_game/mg_trenchwarfare.css', 'panorama/images/custom_game/tw/score.png'):
        L.append('%s   <- out/addon/%s' % (f, f))
    for n in DEFS:
        L.append('particles/tw/%s.vpcf   <- %s' % (n, rel(os.path.join(out, n + '.vpcf'))))
    # the star shell sounds (10 Dec evening): tools/sounds.py writes them to out/addon (their events are in soundevents_addon.vsndevts)
    for n in ('flare_pop', 'flare_burn'):
        L.append('sounds/tw/%s.wav   <- out/addon/sounds/tw/%s.wav' % (n, n))
    lst = os.path.join(root, '..', 'deploy_files.txt')
    open(lst, 'w', encoding='utf-8', newline='\n').write('\n'.join(L) + '\n')
    print('flare: %s in %s; list %s' % (', '.join(DEFS), out, os.path.normpath(lst)))


if __name__ == '__main__': main()
