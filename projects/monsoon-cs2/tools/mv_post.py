"""mg_monsoon post-processing: a 1968 colour-film grade that feels humid, alive and jungly (overhaul 2, playtest finding 11).

Writes <addon>/postprocess/mg_monsoon.vpost, the file make_map's master post_processing_volume names. Until overhaul 2 that file was
the addon template's (bloom + a stock tone map, no colour at all).

Only layer classes CS2 is known to compile are used (docs/reference/cs2-gotchas.md, tools/postfx.py):
  CColorLookupColorCorrectionLayer  the grade, as an inline 32^3 table (m_nDim 32, m_lut = 98,304 floats, red fastest): compile-
                                    tested 23 Nov 2026 (zz_borrowed_test, the .vpost_c table within 1/255 of the input)
  CBloomLayer, CToneMappingLayer    as in the template vpost the map already compiled with; values retuned below
  CVignetteLayer, CLocalContrastLayer  (round 6, V11) the classes and keys of ironframe's mg_ironframe_dunes.vpost; its compiled
                                    vpost_c DATA block (Source2Viewer-CLI -b DATA, 22 Dec 2026) reads m_bHasVignetteParams = true and
                                    m_bHasLocalContrastParams = true with the source values (the live mg_monsoon.vpost_c reads false)
There is no film grain layer that this repo has seen compile, so none is attempted (the grade's lifted film base and rolled-off
highlights carry the "print" feel instead). Volumetric fog does not exist in CS2 (cs2-gotchas, 18 Nov 2026):
make_map's env_volumetric_fog_controller has never rendered; the haze is env_cubemap_fog + env_gradient_fog (make_map section 2).

The grade (applied to the tone-mapped picture, values 0..1):
  1 film base and print roll-off: blacks lifted to 0.025, whites to 0.975 (faded Ektachrome / Eastmancolor print, never pure black:
    shadows stay readable, which is also the gameplay rule)
  2 a gentle S on luminance (contrast 1.05 about 0.40), with the film base the darks come out 5-20 % lighter (a game picture sits mostly under 0.4: shadows must not get darker), hue kept (applied as a ratio)
  3 split tone: teal-green into the shadows, warm humid amber into the highlights
  4 greens: foliage hues (yellow-green .. green) deeper and richer (saturation x1.18, luminance x0.97), yellow-greens pulled a little
    toward green (period stock rendered jungle as dense blue-green, not lime)
  5 everything else slightly desaturated (x0.90), blues a little more (x0.82) toward a cyan-grey monsoon sky
  6 mid-grey kept: the mean luminance change over 0.15-0.7 is held under 3 % (check printed), so exposure and target visibility are
    not changed by the grade

Screen layers (round 6, V11), weak on purpose so an enemy at the screen edge stays readable:
  vignette        strength 0.20, radius 0.70, feather 0.65, round, tinted toward the shadow teal (ironframe runs 0.30 / 0.62)
  local contrast  strength 0.25, edge 0.15: puts back the mid-frequency leaf detail the lifted film base flattens (ironframe 0.35 / 0.2)
  Switch: MV_POST_V11=0 (or --no-v11) leaves both out, which is the round-5 vpost byte for byte. MV_POST_VIGNETTE=<strength> and
  MV_POST_LCONTRAST=<strength> override the strengths for an in-game A/B (0 drops that one layer). The preview sheet adds an
  approximation of both (a radial edge multiply and a wide unsharp mask); the in-game look is the real check.

usage: python tools/mv_post.py [--out out/addon] [--preview out/review/post_ov2.png] [--strength 1.0] [--no-v11]
       --preview applies the table to the playtest 1 screenshots (out/playtest1/*.png) side by side: an approximation (they are
       already tone-mapped), the honest check is in game.
Level: simulated (table statistics, preview sheet); the round-6 file (all five layers) compiled on its own in a scratch addon,
22 Dec 2026 (DATA block: both m_bHas flags true, colour table equal to the live one). Not seen in CS2. AI-generated (Claude) for skink52.
"""
import argparse, glob, os, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
REPO_TOOLS = os.path.normpath(os.path.join(PROJ, '..', '..', 'tools'))
sys.path.insert(0, REPO_TOOLS)
import postfx  # noqa: E402  (repo tools/postfx.py: identity_lut, lut_layer, layer, vpost)

VPOST = 'postprocess/mg_monsoon.vpost'
LUM = np.array([0.2126, 0.7152, 0.0722])

# grade parameters (see the docstring)
BASE, TOP = 0.025, 0.975
CONTRAST, PIVOT = 1.05, 0.40
SHADOW_TINT = np.array([-0.020, 0.008, 0.016])      # teal-green
HIGHLIGHT_TINT = np.array([0.030, 0.014, -0.032])   # humid amber
GREEN_SAT, GREEN_LUM, GREEN_SHIFT = 1.18, 0.97, 0.30
SAT_OTHER, SAT_BLUE = 0.90, 0.82

# bloom / tone map: a soft halation round bright sky and wet highlights (period lenses, humid air), no glare on ordinary surfaces
BLOOM = dict(m_flBloomStrength=1.25, m_flScreenBloomStrength=0.16, m_flBlurBloomStrength=1.0, m_flBloomThreshold=2.2,
             m_flBloomThresholdWidth=1.9, m_flSkyboxBloomStrength=0.85, m_flBloomStartValue=1.0)
BLUR_WEIGHT = (0.16, 0.20, 0.22, 0.22, 0.20)
BLUR_TINT = ((1.0, 0.98, 0.94),) * 2 + ((1.0, 0.96, 0.88),) * 3          # wider blur passes warmer: amber halation
TONEMAP = dict(m_flExposureBias=0.0, m_flShoulderStrength=0.22, m_flLinearStrength=0.42, m_flLinearAngle=0.1, m_flToeStrength=0.24,
               m_flToeNum=0.022, m_flToeDenom=0.3, m_flWhitePoint=5.0, m_flLuminanceSource=0.0, m_flExposureBiasShadows=0.08,
               m_flExposureBiasHighlights=-0.06, m_flMinShadowLum=0.0, m_flMaxShadowLum=0.5, m_flMinHighlightLum=2.0, m_flMaxHighlightLum=8.0)

# round 6 V11: screen layers (see the docstring). Keys as in ironframe's compiled vpost; values weaker.
VIGNETTE = dict(m_flVignetteStrength=0.20, m_vCenter=(0.0, 0.0), m_flRadius=0.70, m_flRoundness=1.0, m_flFeather=0.65,
                m_vColorTint=(0.80, 0.92, 0.90))                                     # shadow teal (SHADOW_TINT's direction)
LCONTRAST = dict(m_flLocalContrastStrength=0.25, m_flLocalContrastEdgeStrength=0.15, m_flLocalContrastVignetteStart=0.0,
                 m_flLocalContrastVignetteEnd=0.0, m_flLocalContrastVignetteBlur=0.0)
V11_CAP = dict(vignette=0.30, lcontrast=0.35)      # never stronger than ironframe's tested values (readability)


def env_on(name, default='1'):
    return os.environ.get(name, default).strip().lower() not in ('0', 'off', 'no', 'false', '')


def v11_settings(no_v11=False):
    """-> (vignette dict or None, local-contrast dict or None), from the defaults and the MV_POST_* env switches"""
    if no_v11 or not env_on('MV_POST_V11'):
        return None, None
    out = []
    for env, base, key, cap in (('MV_POST_VIGNETTE', VIGNETTE, 'm_flVignetteStrength', V11_CAP['vignette']),
                                ('MV_POST_LCONTRAST', LCONTRAST, 'm_flLocalContrastStrength', V11_CAP['lcontrast'])):
        d = dict(base)
        if os.environ.get(env, '').strip():
            d[key] = float(os.environ[env])
        assert 0.0 <= d[key] <= cap, '%s %.3g is outside 0..%.2f (readability cap)' % (env, d[key], cap)
        out.append(d if d[key] > 0 else None)
    return tuple(out)


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def rgb2hsv(c):
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    mx = c.max(-1); mn = c.min(-1); d = mx - mn
    h = np.zeros_like(mx)
    m = d > 1e-6
    rm = m & (mx == r); gm = m & (mx == g) & ~rm; bm = m & ~rm & ~gm
    h[rm] = ((g - b)[rm] / d[rm]) % 6; h[gm] = (b - r)[gm] / d[gm] + 2; h[bm] = (r - g)[bm] / d[bm] + 4
    return h * 60.0, np.where(mx > 1e-6, d / np.maximum(mx, 1e-6), 0.0), mx


def grade(c, strength=1.0):
    """c: (..., 3) display rgb 0..1 -> graded"""
    c0 = np.asarray(c, np.float64)
    c = c0.copy()
    # 2 luminance S-curve, hue kept
    y = c @ LUM
    yc = PIVOT + (y - PIVOT) * CONTRAST
    yc = np.where(y > PIVOT, y + (yc - y) * (1 - ss(0.75, 1.0, y)), yc)      # the S eases out at the top (no clipping)
    yc = np.clip(yc, 0, 1)
    c = c * (yc / np.maximum(y, 1e-5))[..., None]
    c = np.where((y < 1e-5)[..., None], c0, c)
    # 4 / 5 hue-selective saturation
    h, s, v = rgb2hsv(np.clip(c, 0, 1))
    green = ss(55, 80, h) * (1 - ss(150, 175, h)) * ss(0.08, 0.25, s)
    blue = ss(185, 205, h) * (1 - ss(250, 270, h))
    y = c @ LUM
    sat = SAT_OTHER + (GREEN_SAT - SAT_OTHER) * green + (SAT_BLUE - SAT_OTHER) * blue
    c = y[..., None] + (c - y[..., None]) * sat[..., None]
    yellowish = green * (1 - ss(85, 110, h))                                   # lime / yellow-green: less red
    c[..., 0] -= GREEN_SHIFT * 0.12 * yellowish * c[..., 1]
    c = c * (1 - (1 - GREEN_LUM) * green)[..., None]
    # 3 split tone
    y = np.clip(c @ LUM, 0, 1)
    ws = (1 - ss(0.0, 0.45, y)) * ss(0.0, 0.06, y)                            # shadows, not the deepest black (base lift handles it)
    wh = ss(0.45, 0.95, y)
    c = c + SHADOW_TINT * ws[..., None] + HIGHLIGHT_TINT * wh[..., None]
    # 1 film base and print roll-off
    c = BASE + np.clip(c, 0, 1) * (TOP - BASE)
    out = c0 + (np.clip(c, 0, 1) - c0) * strength
    return np.clip(out, 0, 1)


def build_lut(strength=1.0):
    return grade(postfx.identity_lut(), strength).astype(np.float32)


def kv(d, ind):
    return '\n'.join('%s%s = %s' % (ind, k, ('%.4g' % v) if isinstance(v, float) else v) for k, v in d.items())


def bloom_layer():
    w = ',\n'.join('\t\t\t\t\t%.4f' % x for x in BLUR_WEIGHT)
    t = ',\n'.join('\t\t\t\t\t[ %.3f, %.3f, %.3f ]' % tt for tt in BLUR_TINT)
    body = ('\t\t\tm_params = \n\t\t\t{\n\t\t\t\tm_blendMode = "BLOOM_BLEND_SCREEN"\n%s\n\t\t\t\tm_flBlurWeight = \n\t\t\t\t[\n%s,\n\t\t\t\t]\n'
            '\t\t\t\tm_vBlurTint = \n\t\t\t\t[\n%s,\n\t\t\t\t]\n\t\t\t}') % (kv(BLOOM, '\t\t\t\t'), w, t)
    return postfx.layer('CBloomLayer', 'Bloom (monsoon haze)', body)


def tonemap_layer():
    body = '\t\t\tm_params = \n\t\t\t{\n%s\n\t\t\t}\n\t\t\tm_bUseLocalTonemapOperator = true' % kv(TONEMAP, '\t\t\t\t')
    return postfx.layer('CToneMappingLayer', 'Tone Mapping (print film)', body)


def fmt(v):
    """a float always written with a point (0.0, 1.0), as Hammer writes these keys; a tuple as a KV3 array"""
    if isinstance(v, tuple):
        return '[ %s ]' % ', '.join(fmt(float(x)) for x in v)
    if isinstance(v, float):
        t = '%.4g' % v
        return t if ('.' in t or 'e' in t) else t + '.0'
    return v


def params_layer(cls, name, d):
    body = '\t\t\tm_params = \n\t\t\t{\n%s\n\t\t\t}' % '\n'.join('\t\t\t\t%s = %s' % (k, fmt(v)) for k, v in d.items())
    return postfx.layer(cls, name, body)


def vignette_layer(d):
    return params_layer('CVignetteLayer', 'Vignette (V11, weak)', d)


def lcontrast_layer(d):
    return params_layer('CLocalContrastLayer', 'Local Contrast (V11, weak)', d)


def approx_screen(a, vig, lc):
    """preview only: rough look of the two screen layers on a display-rgb image (not CS2's shader)"""
    from PIL import Image, ImageFilter
    if lc:
        im = Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))
        blur = np.asarray(im.filter(ImageFilter.GaussianBlur(max(2, a.shape[1] // 40))), np.float64) / 255.0
        a = np.clip(a + (a - blur) * lc['m_flLocalContrastStrength'], 0, 1)
    if vig:
        h, w = a.shape[:2]
        yy, xx = np.mgrid[0:h, 0:w]
        r = np.hypot((xx / (w - 1) - 0.5) * 2, (yy / (h - 1) - 0.5) * 2) / np.sqrt(2)
        f = ss(vig['m_flRadius'], min(1.0, vig['m_flRadius'] + vig['m_flFeather']), r) * vig['m_flVignetteStrength']
        tint = np.array(vig['m_vColorTint'])
        a = a * (1 - f[..., None] * (1 - tint * 0.5))
    return np.clip(a, 0, 1)


def stats(lut):
    g = np.linspace(0.15, 0.7, 12)
    grey = grade(np.stack([g, g, g], -1))
    dy = np.abs(grey @ LUM - g) / g
    fol = grade(np.array([[0.20, 0.30, 0.12], [0.32, 0.40, 0.16], [0.10, 0.16, 0.08]]))
    sky = grade(np.array([[0.62, 0.68, 0.74]]))
    return dict(grey_lum_change_mean=float(dy.mean()), grey_lum_change_max=float(dy.max()), black=grade(np.zeros(3)).round(3).tolist(),
                white=grade(np.ones(3)).round(3).tolist(), foliage=fol.round(3).tolist(), sky=sky.round(3).tolist(),
                max_shift=float(np.abs(lut - postfx.identity_lut()).max()))


def preview(path, strength, vig=None, lc=None):
    from PIL import Image
    shots = sorted(glob.glob(os.path.join(PROJ, 'out', 'playtest1', '*.png')))
    if not shots: return None
    rows = []
    for f in shots[:5]:
        im = Image.open(f).convert('RGB'); im.thumbnail((640, 360))
        a = np.asarray(im, np.float64) / 255.0
        b = approx_screen(grade(a, strength), vig, lc)
        rows.append(np.concatenate([a, b], 1))
    W = max(r.shape[1] for r in rows)
    rows = [np.pad(r, ((0, 0), (0, W - r.shape[1]), (0, 0))) for r in rows]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.fromarray((np.concatenate(rows, 0) * 255 + 0.5).astype(np.uint8)).save(path)
    return path


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(PROJ, 'out', 'addon'))
    ap.add_argument('--preview', default=os.path.join(PROJ, 'out', 'review', 'post_ov2.png'))
    ap.add_argument('--strength', type=float, default=1.0)
    ap.add_argument('--no-v11', action='store_true', help='leave out the round-6 vignette and local contrast (also MV_POST_V11=0)')
    a = ap.parse_args(argv)
    lut = build_lut(a.strength)
    st = stats(lut)
    assert st['grey_lum_change_mean'] < 0.03, 'grade shifts mid-grey luminance %.1f %%: retune' % (100 * st['grey_lum_change_mean'])
    lay = postfx.lut_layer(lut).replace(postfx.CC_NAME, 'Monsoon 1968 film grade (tools/mv_post.py)')
    vig, lc = v11_settings(a.no_v11)
    text = postfx.vpost([bloom_layer(), tonemap_layer(), lay] + ([lcontrast_layer(lc)] if lc else []) +
                        ([vignette_layer(vig)] if vig else []))
    p = os.path.join(a.out, VPOST.replace('/', os.sep)); os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, 'w', newline='\n').write(text)
    pv = preview(a.preview, a.strength, vig, lc) if a.preview else None
    print('mv_post: %s (%d KB)' % (p, os.path.getsize(p) // 1024))
    for k, v in st.items(): print('  %s: %s' % (k, v))
    print('  V11 vignette: %s' % ('strength %.3g radius %.3g feather %.3g' % (vig['m_flVignetteStrength'], vig['m_flRadius'],
                                  vig['m_flFeather']) if vig else 'off'))
    print('  V11 local contrast: %s' % ('strength %.3g edge %.3g' % (lc['m_flLocalContrastStrength'],
                                        lc['m_flLocalContrastEdgeStrength']) if lc else 'off'))
    if pv: print('  preview: %s' % pv)


if __name__ == '__main__':
    main()
