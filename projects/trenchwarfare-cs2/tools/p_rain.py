"""Rain that follows each viewer (2 Dec 2026, skink52: "would be cool to see if we could have a rain effect too").

The stock particles/rain_fx/rain.vpcf spawns round control point 1, which only func_precipitation sets (and CS2's FGD leaves that entity
out): on an info_particle_system it rains in a 120-u ball at the map's origin, so the old tiles never showed anything. These two do the
same streaks round the viewer instead: C_OP_SetControlPointToPlayer (as Valve's env_sun_screenspace_flare uses) puts control point 1 on
the local player, so one info_particle_system serves the whole map and a client only ever pays for its own rain. Each drop is traced from
400 u above (C_INIT_LifespanFromVelocity, as stock): solid physics over the place where it starts and it is never seen, else it ends where it lands.
24 Dec 2026: rain fell in the hangars and the briefing room because that trace never ran. particles.dll skips an initializer whose attributes are all
written already, up to number m_nFirstMultipleOverride_BackwardCompat (left out = all of them; behaviour version 5), so noise, height and trace were dead:
drops started at the eye, lived 0.6 s and fell through everything. MULTI is stock rain.vpcf's own value; the hangar's roof hulls were right all along.
Trace tolerance 24, not stock's 48: a drop may borrow a trace that far away, and 48 let some in under the edges of the dressing stations (96 x 68).
Additive streaks, no smoke or mist sprites (the fog sprites were the FPS cost: NOTES, tw32).

usage: python tools/p_rain.py [out root]      (default out/step18/addon) writes particles/tw/tw_rain.vpcf, tw_rain_far.vpcf
Level: the first version was seen in CS2; with MULTI read from the engine's code and simulated (24 Dec 2026 against the compiled map's physics), not compiled or seen in game yet. AI-generated (Claude) for skink52.
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'tools'))
from kv3text import KV3, Flagged, dumps      # noqa: E402

HDR = '<!-- kv3 encoding:text:version{e21c7f3c-8a33-41c5-9977-a76d3a32aa0d} format:vpcf54:version{326b1595-45e8-4004-aa5a-3e08655ff51f} -->'
STREAK = 'materials/particle/rain_streak.vtex'
SPLASH = 'particles/rain_fx/rain_impact_04.vpcf'
lit = lambda v: dict(m_nType='PF_TYPE_LITERAL', m_flLiteralValue=float(v))
# drops a second only while the viewer (control point 1) is above DEEP, none from DEEP - FADE down: a second lock on the mines and the briefing room, whatever
# the trace does. The narrow step fits both ways CS2 may place the point: at the feet the deepest crater (floor -180) still has all its rain and the galleries
# (floors -264 to -250) none; at the eyes (64 higher) crater and trenches are far above it and the galleries (-188 and lower) under it. Read off the compiled map
DEEP = -181.0
FADE = 6.0
MULTI = 5       # the first of rain()'s initializers that may write again what an earlier one wrote: 5 noise, 6 height, 7 the trace (see above)
above = lambda v: dict(m_nType='PF_TYPE_CONTROL_POINT_COMPONENT', m_nControlPoint=1, m_nVectorComponent=2, m_nMapType='PF_MAP_TYPE_REMAP', m_nInputMode='PF_INPUT_MODE_CLAMPED',
                       m_flInput0=DEEP - FADE, m_flInput1=DEEP, m_flOutput0=0.0, m_flOutput1=float(v))
rnd = lambda a, b: dict(m_nType='PF_TYPE_RANDOM_UNIFORM', m_flRandomMin=float(a), m_flRandomMax=float(b), m_nRandomMode='PF_RANDOM_MODE_CONSTANT')


def init(field, v):
    d = {'_class': 'C_INIT_InitFloat', 'm_InputValue': v}
    if field != 3: d['m_nOutputField'] = field               # 3 = radius, the default
    return d


def rain(rmin, rmax, rate, most, speed, life, zoff, width, alpha, length, children, planes):
    cp = dict(m_nControlPoint=1)
    return {
        '_class': 'CParticleSystemDefinition', 'm_nBehaviorVersion': 5, 'm_nFirstMultipleOverride_BackwardCompat': MULTI, 'm_nMaxParticles': most, 'm_bShouldSort': False,
        'm_BoundingBoxMin': [-64.0, -64.0, -64.0], 'm_BoundingBoxMax': [64.0, 64.0, 64.0],
        'm_ConstantColor': [200, 210, 214, 255],
        'm_PreEmissionOperators': [{'_class': 'C_OP_SetControlPointToPlayer', 'm_nCP1': 1}],
        'm_Emitters': [{'_class': 'C_OP_ContinuousEmitter', 'm_flEmitRate': above(rate)}],
        'm_Initializers': [
            init(7, rnd(*alpha)), init(3, rnd(*width)), init(1, lit(life)), init(10, rnd(*length)),
            {'_class': 'C_INIT_CreateWithinSphereTransform', 'm_fRadiusMin': float(rmin), 'm_fRadiusMax': float(rmax), 'm_vecDistanceBias': [1.0, 1.0, 0.0],
             'm_LocalCoordinateSystemSpeedMin': [0.0, 0.0, -float(speed)], 'm_LocalCoordinateSystemSpeedMax': [0.0, 0.0, -float(speed)], 'm_TransformInput': cp},
            {'_class': 'C_INIT_InitialVelocityNoise', 'm_flNoiseScale': 0.05, 'm_flNoiseScaleLoc': 0.0, 'm_vecAbsVal': [1.0, 1.0, 0.0],
             'm_vecAbsValInv': [1.0, 1.0, 0.0], 'm_vecOutputMin': [-60.0, -60.0, 0.0], 'm_vecOutputMax': [60.0, 60.0, 0.0],
             'm_TransformInput': dict(m_nType='PT_TYPE_INVALID')},
            {'_class': 'C_INIT_PositionOffset', 'm_OffsetMin': [0.0, 0.0, float(zoff[0])], 'm_OffsetMax': [0.0, 0.0, float(zoff[1])]},
            {'_class': 'C_INIT_LifespanFromVelocity', 'm_CollisionGroupName': 'DEBRIS', 'm_flMaxTraceLength': 900.0, 'm_flTraceOffset': -400.0,
             'm_flTraceTolerance': 24.0, 'm_nMaxPlanes': planes, 'm_vecComponentScale': [0.98, 0.98, 0.98]}],
        'm_Operators': [{'_class': 'C_OP_Decay'}, {'_class': 'C_OP_BasicMovement'},
                        {'_class': 'C_OP_FadeOut', 'm_flFadeOutTimeMin': 0.1, 'm_flFadeOutTimeMax': 0.1}],
        'm_Renderers': [{'_class': 'C_OP_RenderTrails', 'm_flMinLength': 3.0, 'm_flMaxLength': 60.0, 'm_flRadiusScale': lit(0.5),
                         'm_vecTexturesInput': [{'m_hTexture': Flagged('resource', STREAK),
                                                 'm_TextureControls': dict(m_flFinalTextureScaleV=lit(-1.0), m_flFinalTextureOffsetV=lit(1.0))}],
                         'm_nOutputBlendMode': 'PARTICLE_OUTPUT_BLEND_MODE_ADD'}],
        'm_Children': [{'m_ChildRef': Flagged('resource', c)} for c in children]}


def main():
    out = os.path.join(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'out', 'step18', 'addon'), 'particles', 'tw'); os.makedirs(out, exist_ok=True)
    defs = {'tw_rain': rain(8, 300, 1500, 900, 850, 0.6, (60, 240), (0.4, 0.9), (0.45, 0.75), (0.05, 0.08), ['particles/tw/tw_rain_far.vpcf', SPLASH], 48),
            'tw_rain_far': rain(280, 900, 2000, 1400, 900, 0.7, (40, 420), (0.7, 1.4), (0.2, 0.4), (0.06, 0.1), [], 64)}
    for n, d in defs.items():
        open(os.path.join(out, n + '.vpcf'), 'w', encoding='utf-8', newline='\n').write(dumps(KV3(HDR, d)))
    print('rain: %s in %s' % (', '.join(defs), out))


if __name__ == '__main__': main()
