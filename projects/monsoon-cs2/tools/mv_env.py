"""mg_monsoon round 6 J2: the one place the map's sun, sky, fog and ambient colours are set (V3, V19). make_map.py stage 2 (the
light_environment, env_sky and env_gradient_fog) and make_sky.py (the 3D skybox's sun and sky, its mist and cloud cards) both read
env() from here, so the valley and the skybox cannot drift apart again.

V3, one colour family (MV_ENV_V3=0 gives the round-5 colours back): until round 6 the three colours were picked one by one. The sky
(stock sky_overcast_01, tint 226 206 180) is blue-grey at the horizon, the env_gradient_fog was a green-grey 150 158 138 and the sun's
simple sky colour a blue-grey 170 186 205, so the far ridges faded toward a green-grey that is not the sky behind them (a dull outline
at the horizon instead of aerial perspective). Now:
  horizon   the sky texture's horizon band (HORIZON_LIN, below) times the env_sky tint (colour255 -> linear) and brightness scale
  fog       the horizon's hue at the round-5 fog's luminance (so the fog cap 0.42 and make_map's fair-sightline numbers hold), with
            FOG_GREEN (10 %) of the old humid green kept; MV_ENV_FOG_LUM scales its luminance (in-game tuning, default 1)
  ambient   (light_environment skycolor) half the horizon's hue at the round-5 ambient's luminance, half the canopy-filtered green
            176 190 184 (VIS_HUNT_B V3: greener light under the leaves)
  mist      the skybox mist and cloud cards (make_sky V4): the fog colour 55 % of the way to a light grey (0.86, linear), unlit
HORIZON_LIN was measured on 22 Dec 2026 from pak01 (scratchpad r6b/F5_env/work/skysample.py + skyhor.py): the sky's g_tSkyTexture
(a BC6H cube) decoded at mip 3, the mean of the 6 % band across the horizon of the four side faces, as stored (linear). Pillow's BC6H
decoder clamps at 1.0; all three horizons are well under it.

V19, sky and sun presets for skink52 to pick from screenshots (defaults = the round-5 look):
  MV_SKY = overcast (default: sky_overcast_01) | aztec (de_aztec's sky_hr_aztec_02: humid blue-green, painted karst on its
           horizon) | rush (rush_cloudy_01a: a dark storm sky)
  MV_SUN = low (default: pitch 28, yaw 205, brightness 1.9) | mid (40 / 215) | high (52 / 225). The brightness of the higher suns is
           scaled by sqrt(sin 28 / sin pitch) (1.62, 1.47): half the extra light on flat ground a higher sun brings, so the map
           stays inside the post volume's exposure range 0.6-1.35 while sun patches still reach the paths.
The light shafts lean with the sun on their own: mv_atmos.sun_angles(W) reads the light_environment make_map has already built.
Simulated / not seen in game. AI-generated (Claude) for skink52, 22 Dec 2026.
"""
import os, math

FOG_GREEN = 0.10                                      # share of the old humid green kept in the fog
CANOPY = (176, 190, 184)                              # VIS_HUNT_B V3: ambient under the canopy
OLD = dict(fog=(150, 158, 138), ambient=(170, 186, 205))          # round 5 (MV_ENV_V3=0)
# the sky texture's horizon band, linear rgb (see the docstring)
HORIZON_LIN = {'sky_overcast_01': (0.2007, 0.2647, 0.3680), 'sky_hr_aztec_02': (0.2433, 0.4084, 0.4849),
               'rush_cloudy_01a': (0.0577, 0.0761, 0.0881)}
# what the sky's own material does to its picture before it is DRAWN (sky.vfx: colour x 2^g_flBrightnessExposureBias x 2^g_flRenderOnlyExposureBias
# x tint; the second one is left out of the light it gives). Read on 23 Dec 2026 from the compiled materials and the shader: sky_overcast_01
# is drawn one stop DARKER than its picture (render only -1), so everything painted 'at the sky's horizon' from HORIZON_LIN stood twice as
# bright as the sky behind it (skink52: "the distant rocks are brighter than the skybox")
SKY_DRAWN = {'sky_overcast_01': 2.0 ** -1.0, 'sky_hr_aztec_02': 2.0 ** 1.0, 'rush_cloudy_01a': 2.0 ** (0.313 + 1.0)}
# MV_SKY_BRIGHT=1 (to try in game, off by default): our copy of the sky's material without that stop, so the sky is drawn as bright as the light it gives.
# Sky at the horizon 0.18 instead of 0.09 (linear), the fogged rocks about 0.16: then they fade INTO the sky. Write it first: python tools/mv_env.py sky <addon>
SKY_OWN = 'materials/mv/sky/mv_sky_bright.vmat'
SKIES = {
    'overcast': dict(skyname='materials/skybox/sky_overcast_01.vmat', tint=(226, 206, 180), brightnessscale=1.05, fog_lum=1.0),
    'aztec': dict(skyname='materials/skybox/sky_hr_aztec_02.vmat', tint=(255, 248, 236), brightnessscale=1.0, fog_lum=1.0),
    'rush': dict(skyname='materials/skybox/rush_cloudy_01a.vmat', tint=(255, 255, 255), brightnessscale=1.0, fog_lum=0.7),
}
SUN_COLOR = '255 232 196'
SUN_BASE = 1.9                                        # the low sun's brightness (round 5)
SUNS = {'low': (28.0, 205.0), 'mid': (40.0, 215.0), 'high': (52.0, 225.0)}
LUMA = (0.2126, 0.7152, 0.0722)


def _on(name):
    return os.environ.get(name, '1') != '0'


def lin(c):
    return tuple((v / 255.0) ** 2.2 for v in c)


def srgb(c):
    return tuple(int(round(255.0 * min(1.0, max(0.0, v)) ** (1 / 2.2))) for v in c)


def lum(c):
    return sum(a * b for a, b in zip(LUMA, c))


def _hue_at(c, l):
    k = l / max(lum(c), 1e-6)
    return tuple(v * k for v in c)


def _mix(a, b, t):
    return tuple(x * (1 - t) + y * t for x, y in zip(a, b))


def col(c):
    return '%d %d %d' % tuple(c)


def sky_key():
    k = os.environ.get('MV_SKY', 'overcast').strip().lower()
    if k not in SKIES: raise SystemExit('MV_SKY=%s: one of %s' % (k, ', '.join(SKIES)))
    return k


def sun_key():
    k = os.environ.get('MV_SUN', 'low').strip().lower()
    if k not in SUNS: raise SystemExit('MV_SUN=%s: one of %s' % (k, ', '.join(SUNS)))
    return k


def env():
    """-> dict: sky (env_sky keys), sun (light_environment angles + keys), fog (env_gradient_fog colour), mist (rgb 0..1, unlit),
    horizon (sRGB), the choices made and the switches"""
    sk, su = sky_key(), sun_key()
    S = SKIES[sk]; name = S['skyname'].split('/')[-1][:-5]
    hz = tuple(h * t * S['brightnessscale'] for h, t in zip(HORIZON_LIN[name], lin(S['tint'])))
    v3 = _on('MV_ENV_V3'); bright = os.environ.get('MV_SKY_BRIGHT', '0') == '1'
    if v3:
        fl = lum(lin(OLD['fog'])) * S['fog_lum'] * float(os.environ.get('MV_ENV_FOG_LUM', '1') or 1)
        fog = _mix(_hue_at(hz, fl), _hue_at(lin(OLD['fog']), fl), FOG_GREEN)
        amb = _mix(_hue_at(hz, lum(lin(OLD['ambient']))), lin(CANOPY), 0.5)
    else:
        fog, amb = lin(OLD['fog']), lin(OLD['ambient'])
    pitch, yaw = SUNS[su]
    sun_b = SUN_BASE * math.sqrt(math.sin(math.radians(SUNS['low'][0])) / math.sin(math.radians(pitch)))
    mist = _mix(fog, (0.86, 0.87, 0.87), 0.55)                 # a lit cloud: brighter than the haze it stands in, the haze's hue
    return dict(sky_key=sk, sun_key=su, v3=v3,
                sky=dict(skyname=SKY_OWN if bright else S['skyname'], tint_color=col(S['tint']), brightnessscale='%g' % S['brightnessscale']),
                sun=dict(angles=(pitch, yaw, 0.0), color=SUN_COLOR, brightness='%.2f' % sun_b if su != 'low' else '1.9',
                         skycolor=col(srgb(amb)), skyintensity='1.5'),
                fog=col(srgb(fog)), fog_lin=fog, ambient_lin=amb, mist=mist, horizon=srgb(hz), horizon_lin=hz, horizon_drawn=tuple(v * (1.0 if bright else SKY_DRAWN[name]) for v in hz),
                # what the farthest, painted rocks are made from: between the drawn sky and the nearer rocks, which the fog lifts over it, so each step
                # back goes toward the sky (at the drawn sky's own value they stood out as dark cut-outs behind the pale near ones)
                horizon_far=tuple(v * (1.0 if bright else 1.35 * SKY_DRAWN[name]) for v in hz),
                sun_bearing=(yaw + 180.0) % 360.0)         # where the sun stands seen from the map (light_environment yaw points away from it)


def sun_dir():
    """unit vector toward the sun (x, y, z), for renders and anything aimed at it"""
    p, y, _ = env()['sun']['angles']
    b = math.radians((y + 180.0) % 360.0); e = math.radians(p)
    return (math.cos(e) * math.cos(b), math.cos(e) * math.sin(b), math.sin(e))


def write_sky(addon):
    """SKY_OWN: the chosen stock sky's compiled material as a source file (tools/vmatc.py), its exposure biases 0, its picture used as it is"""
    import sys, mv_waterfall as WF
    t_ = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools'))
    if t_ not in sys.path: sys.path.append(t_)
    import vmatc, vtexread as VT
    s = SKIES[sky_key()]['skyname'] + '_c'; txt = vmatc.to_vmat(vmatc.parse(VT.vpk_read(s)), s)
    for k in ('g_flRenderOnlyExposureBias', 'g_flBrightnessExposureBias'): txt = vmatc.set_param(txt, k, '"0.000000"')
    p = os.path.join(addon, SKY_OWN.replace('/', os.sep)); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'w', newline='\n').write(txt); return p


if __name__ == '__main__':
    import json, sys
    if sys.argv[1:2] == ['sky']: print(write_sky(sys.argv[2])); sys.exit(0)
    e = env()
    print(json.dumps({k: v for k, v in e.items() if not k.endswith('_lin')}, indent=1, default=str))
