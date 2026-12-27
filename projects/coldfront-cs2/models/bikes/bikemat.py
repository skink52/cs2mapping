"""Surfaces of the motorbikes: army paint, cast alloy, chrome, tyre tread, seat cover, exhaust heat, plates and dials, then salt, road dirt and snow over all of it, and the burnt state.
Works through tankmat.bake_atlas (its MATS and HOOKS are filled in here). A bike is seen from much nearer than a tank, so the tanks' noise runs FINE times finer.
AI-generated (Claude) for skink52. All computed."""
import numpy as np
import bikekit as BK          # sets the path to the tank kit
import tankmat as M
from tankmat import c_, mix, raw
from noise import smoothstep
from scipy import ndimage
from PIL import Image, ImageDraw, ImageFont
FINE = 2.4; SALT = c_(0.62, 0.62, 0.60); SNOW = c_(0.84, 0.865, 0.89); DIRT = c_(0.225, 0.200, 0.165); ASH = c_(0.30, 0.285, 0.27)
BASE = {'w': c_(0.268, 0.262, 0.185), 'e': c_(0.318, 0.330, 0.268)}; CLOTH = {'w': c_(0.285, 0.278, 0.205), 'e': c_(0.31, 0.295, 0.235)}
PORT = {'w': (5, 0, 20), 'e': (5, 0, 20)}; PLATE = {}; SEAMS = {'w': 1.7, 'e': 1.35}
T1 = lambda s, c: np.tile(np.asarray(c, np.float32), (s.n, 1))


def fine(s):
    """the scale of a motorbike: noise coordinates and the distance to edges FINE times larger. bake_atlas hands ed and cv out fresh for every paint"""
    s.x, s.y, s.z = s.P.T * FINE; s.rz = s.P[:, 2]; s.ed = s.ed * FINE; s.cv = s.cv * FINE
    if not hasattr(s, 'fine_'): s.lo, s.mid, s.hi, s.fine = s.f(0.022, 3, 401), s.f(0.11, 3, 402), s.f(0.55, 2, 403), s.f(2.1, 1, 404); s.run = M.fbm(s.x * 0.55, s.y * 0.55, s.z * 0.035, 3, seed=405); s.fine_ = 1
    return s


OWN = {}
def mat(bk):
    def w(fn):
        def f(s): o = M.dots(fn(fine(s)), s) if fn.__name__ in ('alloy', 'paint', 'black') else fn(fine(s)); o['bk'] = bk; o['height'] = o['height'] / FINE; return o
        OWN[fn.__name__] = f; return fn
    return w


@mat('paint')
def paint(s): return M.paint(s, BASE[s.side], gloss=0.12)
@mat('paint')
def black(s): return M.paint(s, c_(0.060, 0.060, 0.060), gloss=0.20)
@mat('metal')
def steel(s):
    c = T1(s, (0.47, 0.465, 0.45)) * (1 + 0.12 * s.mid + 0.08 * s.hi)[:, None]; rc, ra = M.rusty(s, 0.75 * smoothstep(0.05, 0.45, s.mid + 0.4 * s.hi)); return raw(mix(c, rc, ra), 0.40 + 0.4 * ra, 0.85 * (1 - ra), 0.004 * s.fine)
@mat('metal')
def alloy(s):
    c = T1(s, (0.50, 0.50, 0.49)) * (1 + 0.10 * s.lo + 0.10 * s.mid + 0.05 * s.fine)[:, None]; ox = smoothstep(-0.3, 0.5, s.f(0.10, 3, 611) + 0.3 * s.hi) * 0.35; c = mix(c, T1(s, (0.60, 0.60, 0.575)), ox)
    g = smoothstep(1.5, 0.1, s.cv + 0.5 * s.mid) * 0.75; oil = s.p('oil') * smoothstep(0.0, 0.35, s.f(0.05, 3, 612) + 0.2 * s.mid); c = mix(c, T1(s, (0.115, 0.095, 0.075)), np.clip(g + 0.8 * oil, 0, 0.85))
    e = smoothstep(0.35, 0.05, s.ed + 0.2 * s.hi) * 0.6; c = mix(c, T1(s, (0.70, 0.70, 0.69)), e); return raw(c, 0.48 + 0.16 * ox + 0.05 * s.fine - 0.18 * e - 0.1 * oil, 0.80 - 0.3 * ox, 0.02 * s.fine + 0.015 * s.hi)
@mat('metal')
def fin(s):
    o = alloy(s); o['color'] = o['color'] * 0.95; e = smoothstep(0.30, 0.02, s.ed + 0.1 * s.hi); o['color'] = mix(o['color'], T1(s, (0.64, 0.635, 0.62)), e * 0.7)
    o['color'] = mix(o['color'], T1(s, (0.10, 0.085, 0.07)), smoothstep(0.55, 0.10, s.ao) * 0.55); return o
@mat('metal')
def chrome(s):
    p = smoothstep(0.30, 0.42, s.f(0.9, 2, 621)) * smoothstep(-0.05, 0.3, s.mid); c = T1(s, (0.66, 0.665, 0.67)) * (1 + 0.05 * s.lo)[:, None]
    return raw(mix(c, M.RUST_L * 0.85, p * 0.75), 0.16 + 0.10 * smoothstep(-0.2, 0.4, s.mid) + 0.55 * p, 0.95 * (1 - 0.8 * p), None)
@mat('metal')
def rim(s): o = raw(T1(s, (0.60, 0.60, 0.59)) * (1 + 0.06 * s.mid)[:, None], 0.30 + 0.10 * smoothstep(-0.2, 0.3, s.hi), 0.9, None); g = smoothstep(1.0, 0.1, s.cv + 0.4 * s.mid) * 0.55; o['color'] = mix(o['color'], DIRT * 0.7, g); o['metal'] *= 1 - g; return o
@mat('metal')
def lever(s): return raw(T1(s, (0.62, 0.62, 0.61)) * (1 + 0.06 * s.mid)[:, None], 0.30 + 0.06 * s.hi, 0.9, None)
@mat('rubber')
def rubber(s): return raw(T1(s, (0.062, 0.060, 0.058)) * (1 + 0.25 * s.mid)[:, None], 0.72 + 0.08 * s.mid, 0, 0.01 * s.fine)
@mat('rubber')
def sheath(s): return raw(T1(s, (0.055, 0.055, 0.058)) * (1 + 0.2 * s.mid)[:, None], 0.5, 0, None)
@mat('rubber')
def grip(s): r = np.abs(np.sin(np.pi * s.S[:, 1] / 0.30)); q = np.abs(np.sin(np.pi * s.S[:, 0] / 0.42)); k = np.minimum(r, q) ** 0.5; return raw(T1(s, (0.070, 0.068, 0.066)) * (0.65 + 0.45 * k)[:, None], 0.78, 0, 0.16 * k)


@mat('rubber')
def tyre(s):
    """tread from the texel's place round (u) and across (v) the tyre. w: blocks for road and field, e: ribbed road tyre with cut shoulders"""
    wh = s.wh(); u = s.S[:, 0] / wh[:, 0]; v = np.abs(s.S[:, 1] / wh[:, 1] - 0.5) * 2; sgn = np.sign(s.S[:, 1] / wh[:, 1] - 0.5); n = 6.0; tz = smoothstep(0.60, 0.565, v)
    ln = lambda a, w: smoothstep(w, w * 0.55, np.abs((a % 1) - 0.5)); band = lambda q, w: smoothstep(w, w * 0.5, np.abs(q)); zz = lambda a: np.abs((a % 1) * 2 - 1)          # ln: a groove in the middle of each period; band: a line
    if s.side == 'w': g = np.maximum.reduce([ln(u * n + 0.10 * np.sin(v * 9) + 0.25 * sgn, 0.13), band(v - 0.13 - 0.02 * np.sin(u * n * 2 * np.pi), 0.035), band(v - 0.34, 0.035) * 0.9])
    else: g = np.maximum.reduce([band(v - 0.05 - 0.035 * zz(u * n * 2), 0.022), band(v - 0.24 - 0.03 * zz(u * n * 2 + .5), 0.022), ln(u * n * 2 + 0.6 * v * sgn, 0.10) * smoothstep(0.30, 0.34, v), 0.5 * ln(u * n * 4 + 0.8 * v, 0.07) * smoothstep(0.24, 0.20, v)])
    g = np.maximum(g * tz, ln(u * n + 0.25 * sgn, 0.16) * smoothstep(0.55, 0.60, v) * smoothstep(0.72, 0.66, v))
    rg = band(v - 0.78, 0.012) + band(v - 0.90, 0.012) + 0.6 * band(v - 0.84, 0.03) * (np.abs(((u * 9) % 1) - 0.5) < 0.28) * (((u * 2) % 1) < 0.62)          # rings, and raised blocks where the maker's letters would be
    c = T1(s, (0.078, 0.076, 0.074)) * (1 + 0.16 * s.mid)[:, None]; c = mix(c, T1(s, (0.105, 0.102, 0.098)), tz * (1 - g) * 0.8); c = c * (1 - 0.55 * g)[:, None]
    ua = u * 2 * np.pi; pk = smoothstep(0.25, 0.7, g) * smoothstep(-0.12, 0.22, M.fbm(np.cos(ua) * 0.9, np.sin(ua) * 0.9, v * 6 + sgn * 3, 3, seed=640))          # snow pressed into the grooves; the same at both ends of the repeat
    c = mix(c, SNOW * 0.88, pk * 0.72); c = mix(c, SALT * 0.62, smoothstep(0.62, 0.95, v) * 0.30); return raw(c, 0.80 + 0.08 * s.fine, 0, FINE * (-0.17 * g * (1 - 0.35 * pk) + 0.035 * rg))


@mat('soft')
def seat(s):
    """leatherette: pleats across, a welt round the edge, creases, split seams with the yellow foam behind at the worst places"""
    a = SEAMS[s.side]; up = smoothstep(0.35, 0.7, s.N[:, 2]); p = np.abs(((s.P[:, 0] / a) % 1) - 0.5) * a; h = -0.10 * np.exp(-(p / 0.09) ** 2) * up; st = np.exp(-(p / 0.05) ** 2) * up; w = np.exp(-((s.N[:, 2] - 0.45) / 0.10) ** 2); h = h + 0.09 * w
    cr = M.ridged(s.x * 0.5, s.y * 0.8, s.z * 0.5, 3, seed=650); c = T1(s, (0.072, 0.066, 0.060) if s.side == 'w' else (0.085, 0.072, 0.060)) * (1 + 0.25 * s.mid + 0.1 * s.hi)[:, None]
    c = mix(c, c * 1.7 + 0.02, up * smoothstep(-0.1, 0.4, s.lo + 0.3 * s.mid) * 0.6); c = c * (1 - 0.6 * st)[:, None]; tear = smoothstep(0.42, 0.50, s.f(0.10, 3, 651) + 0.15 * s.hi) * w; c = mix(c, T1(s, (0.55, 0.45, 0.25)), tear * 0.8)
    return raw(c, 0.50 + 0.10 * s.mid + 0.2 * tear, 0, FINE * (h + 0.012 * cr - 0.05 * tear))
@mat('soft')
def canvas(s): return M.canvas(s, CLOTH[s.side])
@mat('soft')
def strap(s): return raw(T1(s, (0.20, 0.135, 0.085)) * (1 + 0.25 * s.mid + 0.12 * s.fine)[:, None], 0.62, 0, 0.03 * s.fine)


@mat('metal')
def exhaust(s):
    """straw, purple, blue by the port, brown further on, rust and soot at the tip: the distance to the port says how hot. can = 1: the silencer (black on w, chrome on e)"""
    d = np.linalg.norm(s.P - np.asarray(PORT[s.side], np.float32), axis=1) + 1.6 * s.mid; k = s.p('can') * (s.side == 'w'); c = T1(s, (0.56, 0.555, 0.55))
    for col, a, b, q in (((0.58, 0.44, 0.24), 16, 8, 0.8), ((0.36, 0.23, 0.33), 9.5, 6.5, 0.75), ((0.22, 0.28, 0.40), 7, 4.5, 0.8), ((0.32, 0.29, 0.26), 4, 2, 0.9)): c = mix(c, T1(s, col), smoothstep(a, b, d) * q)
    c = mix(c, T1(s, (0.075, 0.073, 0.070)), k); ru = smoothstep(0.02, 0.45, s.f(0.12, 3, 661) + 0.35 * s.hi + 0.25 * (s.N[:, 2] < -0.3)) * (0.75 if s.side == 'w' else 0.55); rc, ra = M.rusty(s, ru); so = s.p('soot')
    ro = 0.30 + 0.25 * k + 0.5 * ra; return raw(mix(mix(c, rc, ra * 0.85), M.SOOT, so), ro + (0.9 - ro) * so, 0.85 * (1 - ra) * (1 - 0.7 * k) * (1 - so), 0.02 * s.hi * ra)


@mat('rubber')
def chain(s): q = smoothstep(0.42, 0.30, np.abs(((s.S[:, 1] / 0.5) % 1) - 0.5)); return raw(T1(s, (0.16, 0.135, 0.11)) * (0.35 + 0.95 * q)[:, None], 0.48, 0.6, FINE * 0.10 * q)
@mat('metal')
def spring(s): return raw(T1(s, (0.40, 0.40, 0.39)) * (1 + 0.1 * s.mid)[:, None], 0.38, 0.8, None)
@mat('glass')
def lens(s): w = s.wh(); f = np.abs((s.S[:, 0] / w[:, 0] * 11) % 1 - 0.5) * 2; g = np.abs((s.S[:, 1] / w[:, 1] * 4) % 1 - 0.5) * 2; return raw(T1(s, (0.56, 0.585, 0.59)) * (0.62 + 0.30 * f + 0.12 * (g > 0.92))[:, None], 0.10 + 0.08 * f, 0.45, FINE * 0.035 * f)
@mat('glass')
def red(s): return raw(T1(s, (0.42, 0.030, 0.026)) * (1 + 0.15 * np.sin(s.S[:, 1] * 18))[:, None], 0.18, 0, 0.03 * np.sin(s.S[:, 1] * 18))
@mat('glass')
def amber(s): return raw(T1(s, (0.72, 0.31, 0.035)) * (1 + 0.12 * np.sin(s.S[:, 1] * 18))[:, None], 0.18, 0, 0.03 * np.sin(s.S[:, 1] * 18))
@mat('glass')
def mirror(s): return raw(T1(s, (0.70, 0.73, 0.76)), 0.06 + 0.05 * np.abs(s.mid), 1.0, None)


@mat('glass')
def dial(s):
    """speedometer: ring of strokes, needle at zero"""
    p = (s.S / s.wh() - 0.5) * 2; r = np.linalg.norm(p, axis=1); a = (np.degrees(np.arctan2(p[:, 1], p[:, 0])) + 360) % 360; tk = (np.abs(((a / 15 + .5) % 1) - 0.5) < 0.08) & (r > 0.68) & (r < 0.86); big = (np.abs(((a / 45 + .5) % 1) - 0.5) < 0.06) & (r > 0.52) & (r < 0.86)
    c = T1(s, (0.030, 0.030, 0.032)); c[(tk | big) & ((a < 235) | (a > 305))] = (0.80, 0.80, 0.74); th = np.radians(236); d = np.abs(p[:, 0] * np.sin(th) - p[:, 1] * np.cos(th)); c[(d < 0.035) & (p @ np.array([np.cos(th), np.sin(th)]) > -0.1) & (r < 0.7)] = (0.75, 0.14, 0.06); c[r < 0.11] = 0.12; return raw(c, 0.14, 0, None)


def plate_img(lines, px=640):
    """black letters of a number plate as a mask; lines: one or two rows (invented numbers)"""
    im = Image.new('L', (px, int(px * (0.42 if len(lines) == 1 else 0.78))), 0); d = ImageDraw.Draw(im); H_ = im.height; d.rounded_rectangle((8, 8, px - 9, H_ - 9), 26, outline=255, width=9)
    for i, t in enumerate(lines):
        for n in range(200, 20, -6):
            f = ImageFont.truetype('arialbd.ttf', n); b = d.textbbox((0, 0), t, font=f)
            if b[2] - b[0] < px * 0.84 and b[3] - b[1] < H_ / len(lines) * 0.60: break
        d.text((px / 2 - (b[0] + b[2]) / 2, H_ * (i + 0.5) / len(lines) - (b[1] + b[3]) / 2), t, 255, font=f)
    return np.asarray(im, np.float32) / 255


@mat('paint')
def plate(s):
    """number plate; PLATE[side] = (y of the left edge seen from behind, z of the top, width, height, picture)"""
    o = raw(T1(s, (0.74, 0.735, 0.70)) * (1 + 0.05 * s.mid)[:, None], 0.42, 0, 0.004 * s.hi); y0, z1, w, h, im = PLATE[s.side]; u, v = (y0 - s.P[:, 1]) / w, (z1 - s.P[:, 2]) / h
    t = ndimage.map_coordinates(im, [v * im.shape[0] - .5, u * im.shape[1] - .5], order=1, mode='constant') * (s.N[:, 0] < -0.5); o['color'] = mix(o['color'], T1(s, (0.05, 0.05, 0.05)), t); o['height'] += FINE * 0.03 * t; return o
@mat('paint')
def void(s): return raw(T1(s, (0.022, 0.021, 0.020)), 0.95, 0, None)


def weather(o, s, lo_z=0.0):
    """grime in corners, road spray that dries grey-white with salt towards the ground, snow that lies on tops and packs into corners (k.use(snow=..), spin=1 for the wheels: no tops)"""
    c, ro, me, h = o['color'], o['rough'], o['metal'], o['height']; ao = np.clip(s.ao, 0, 1); spin = s.p('spin'); bt = 'burnt' in o; gl = o.get('bk') == 'glass'
    g = np.clip(smoothstep(1.3, 0.1, s.cv + 0.5 * s.mid) * 0.45 + smoothstep(0.7, 0.2, ao) * 0.35, 0, 0.7) * (0.3 if gl else 1); c = mix(c, DIRT * (0.75 + 0.2 * s.mid)[:, None], g * (0.6 if bt else 1)); ro = ro + (0.88 - ro) * g; me = me * (1 - g)
    if not bt:
        low = np.where(spin > 0, 0.55, smoothstep(30, 7, s.rz + 4 * s.lo + 2.5 * s.mid)); sp = smoothstep(0.30, 0.55, s.f(1.5, 2, 701) + 0.20 * low) * low
        film = np.clip(low * (0.14 + 0.20 * smoothstep(-0.5, 0.5, s.lo + 0.7 * s.mid + 0.25 * s.hi)) + 0.30 * sp, 0, 0.6) * np.where(spin > 0, 0.6, 1.0) * (0.35 if gl else 1) * s.p('salt', 1.0)
        c = mix(c, mix(T1(s, SALT), T1(s, DIRT * 1.5), 0.35 + 0.4 * smoothstep(0.3, -0.3, s.f(0.06, 3, 702))), film); ro = ro + (0.90 - ro) * film; me = me * (1 - film); k = np.clip(s.p('snow') * (1 - np.minimum(spin, 1)), 0, 1)
        if (k > 0).any():
            sn = (k > 0) * smoothstep(0.55, 0.85, s.N[:, 2]) * smoothstep(0.30 - 0.40 * k, 0.38 - 0.40 * k, s.f(0.075, 4, 703) + 0.18 * s.hi + 0.35 * smoothstep(1.6, 0.0, s.cv))
            c = mix(c, SNOW * (0.96 + 0.05 * s.hi)[:, None], sn); ro = ro + (0.80 - ro) * sn; me = me * (1 - sn); h = h * (1 - 0.7 * sn) + 0.10 * sn * (0.8 + 0.5 * s.hi)
    return dict(color=np.clip(c * (0.62 + 0.38 * ao)[:, None], 0.008, 0.92), rough=np.clip(ro, 0.07, 1), metal=np.clip(me, 0, 1), height=h)


def burnt(o, s):
    """the wreck: paint burnt off to grey and rust, rubber and cloth to char and ash, glass gone (black holes), chrome blued"""
    b = o['bk']; q = s.f(0.055, 4, 720) + 0.25 * s.mid; ash = smoothstep(0.05, 0.40, s.f(0.16, 3, 721) + 0.3 * s.hi)
    if b == 'glass': c, ro, me = T1(s, (0.016, 0.015, 0.014)), 0.96, 0.0
    elif b in ('rubber', 'soft'): c = mix(T1(s, (0.030, 0.028, 0.027)), ASH * 0.85, ash * (0.55 if b == 'rubber' else 0.75)); ro, me = 0.96, 0.0; o['height'] = o['height'] * 0.7 + 0.04 * s.hi + 0.03 * s.fine
    else:
        rc = mix(T1(s, (0.150, 0.098, 0.070)), T1(s, (0.255, 0.165, 0.110)), np.clip(0.4 + 1.1 * s.hi + 0.6 * s.mid, 0, 1)); c = mix(T1(s, (0.082, 0.076, 0.072)), rc, smoothstep(-0.10, 0.35, q + 0.35 * s.hi) * 0.85); c = mix(c, T1(s, ASH), smoothstep(0.18, 0.42, -q) * 0.55)
        if b == 'metal': c = mix(c, o['color'] * np.array([0.42, 0.38, 0.36], np.float32), 0.55)
        ro, me = 0.88, 0.12 if b == 'paint' else 0.30; o['height'] = o['height'] + 0.03 * s.hi
    n = np.ones(s.n, np.float32); return dict(o, color=np.asarray(c, np.float32), rough=ro * n, metal=me * n, burnt=1)


def install():
    M.MATS.update(OWN)
    for sd in 'we': M.HOOKS[('damaged', sd)] = lambda o, s, hits: o; M.HOOKS[('burnt', sd)] = burnt; M.HOOKS[('weather', sd)] = weather
