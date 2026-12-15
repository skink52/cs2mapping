"""Zombie first-person view frames (the zombie's "weapon" psprites), drawn the way Doom's own weapon sprites are:
on the 320x200 screen grid, one palette index per pixel (Freedoom PLAYPAL), hard silhouettes, long smooth light ramps
like the rendered Freedoom weapons (PUNG, PISG, SHTG). Nothing is anti-aliased against the background; hud.py scales
the result 6x nearest like PISG/SHTG/PUNG, so every pixel here is a pixel on screen.

Redrawn 16 Dec 2026 ("a bit cheap, out of place next to the weapons"): the colours now come from the creatures' own
sprites index by index, the forms are modelled (ribbed tentacles, ridged petals, wrinkled orb) and lit with one light
from the upper left like the Freedoom weapons, quantised with a fixed 4x4 ordered dither (no random speckle, no noise
blotches), and every part gets a contour a few tones darker than itself (darker still on its shadow side) instead of
a black outline.
- serpentipede (TROO): its near-black brown tentacle hide (72-79, 137-143, 238/239, 1/2) with TROOA1's gold body
  chevrons (161-167) on the forearm, finger-tentacles ending in horn hooks. The fireball is drawn in BAL1's own
  colours (4, 160-166, 224-227): white core, yellow, gold, a ragged rim of flame licks.
- flesh worm (SARG): the star mouth seen from inside, its lobes rooted off the top/bottom screen edges and pointing
  in on rays from the mouth's centre (A lower half leaning in, B gaping top and bottom, C snapped shut, D peeled
  back). Lobes are broad notched leaves in SARGF's reds (19-47) with veins, a midrib groove, a wet pink sheen on the
  lit edge, dark roots and small bone barbs; SARG's thin branching pink feelers at the sides.
- deadflare (SKUL): the peach orb's crown below the view (52-78, SKULA5's broad soft diagonal folds, no crease
  lines; B/C get SKULC's yellow sparks), its thin hooked pink-red legs at the corners, and banks of FIRE-style
  tongues (ragged, yellow-white roots, gold-brown streaks, dark red edge pixels, loose wisps).
16 Dec 2026 art-direction pass: worm and deadflare redesigned as above, imp darkened to TROO's hide with chevrons.

SHIPPED FRAMES (16 Dec 2026, "still lack the vibe of the main game ... look like a flash game"): the painted 2.5D
renders from tools/zviews_lab/painted (lit geometry with AO, cast shadows, subsurface, specular and skin texture,
rendered at 6x, downsampled and dithered into the creature's own PLAYPAL colours, like Freedoom's digitised hands).
The build copies their checked-in palette frames from tools/zviews_lab/painted/src; --render re-renders that cache
(1-2 min: run under the watchdog). --legacy draws the frames described above instead (the code below main()).

usage: zviews.py <out_dir> [--sheet preview/zviews_sheet.png] [--ingame preview/zviews_ingame.png]
                 [--ingame-wide preview/zviews_ingame_wide.png] [--preview out/preview_zviews.png]
                 [--legacy | --render [--S 6] [--jobs 7]]
writes <out_dir>/<SPR><F>0.png (RGBA, 1 pixel = 1 Doom pixel) and <out_dir>/offsets.json {name: [left, top]}, offsets in
the weapon-sprite convention hud.py uses (screen x = 1 - left, screen y = 16 - top, x 0..320 being the 4:3 view; frames
run on to y 200 so the bob never shows an edge).

CANVAS CONTRACT (16 Dec 2026; hud.py's weapon panels are overflow: noclip, so a frame may draw past the 4:3 panel):
- narrow frames (the claws and hands, ZIMP / ZIMF, and the idle jaw ZDMNA): inside the 4:3 view, x 0..320, y 0..200,
  nothing in the 3 columns at each side (that edge would show as a hard cut beside the world on a 16:9 screen).
- wide frames (WIDE below: the full-view frames ZDMN B-D, ZSKL A-C): anywhere in x WX0..WX1 = -120..440, y 0..200.
  That covers a 16:9 screen (x -53..373) and 21:9 ultrawide (x -120..440); no oval, no side rule: the flesh / fire
  simply runs on off every screen edge, like the Freedoom fist runs off the bottom. Their left offsets reach 121.
- idle (A) frames start no higher than y 122 on either canvas; every frame: hard alpha (0/255), PLAYPAL colours only.
The sheet shows every frame at 3x on the whole wide canvas over a Freedoom view (STARTAN3/FLOOR4_8), with PISGA,
SHTGA and PUNGB placed the same way for comparison; guides: blue = the idle limit, white = the 4:3 view's edges,
magenta = a 16:9 screen's edges (the cell's edge is 21:9). A 1.5x copy is written next to it as zviews_zoom.png.
--ingame writes 1920x1080 (16:9) mock screens (ZIMPA, ZIMFB, ZDMNA-D, ZSKLA, ZSKLC): the world across the whole screen,
the 4:3 view centred, each frame placed exactly as hud.py places it (panel x = 240 + (1 - left) * 4.5 px,
y = (16 - top) * 5.4 px), the status bar at hud.py's 85% scale; --ingame-wide the same at 2520x1080 (21:9).
--preview writes one review sheet: every frame at 1x and 3x, each beside a Freedoom weapon.

Frames (STATUS.md contract): ZIMP A-D imp claw (A idle, B wind-up, C swipe, D follow-through); ZIMF A-C imp fireball
(A cupped hands, B bright fireball, C release); ZDMN A-D flesh-worm jaws (A idle, B open, C bite, D lunge);
ZSKL A-C deadflare (A idle, B flare, C dash). Idle frames start no higher than y 122 (SHTGA starts at 123), so above
the status bar they show about as much as the shotgun does. Held frames keep the middle of the view clear (ZDMN D is
held 14 tics during the lunge, ZSKL C 12 tics during the dash).
"""
import json, math, os, sys
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import assets

VW, VH = 320, 200
FRAMES = {'ZIMP': 'ABCD', 'ZIMF': 'ABC', 'ZDMN': 'ABCD', 'ZSKL': 'ABC'}
# the wide canvas of the full-view frames (Doom x; 21:9 at 1080p) and which frames use it (tools/zviews_lab/painted
# draws these on the wide canvas: frames.is_wide reads this)
WX0, WX1 = -120, 440
WW = WX1 - WX0
WIDE = {'ZDMN': 'ABCD', 'ZSKL': 'ABC'}
SX, SY = 4.5, 5.4                   # screen px per Doom px at 1080p (hud.py)


def is_wide(name):
    return name[4] in WIDE.get(name[:4], '')
IDLE_TOP = 122                      # idle frames stay below this line, like SHTGA (top at 123)
PAL = assets.PAL
LIGHT = np.array([-0.55, -0.62, 0.56]); LIGHT = LIGHT / np.linalg.norm(LIGHT)   # x right, y down, z to the viewer

# ---------------------------------------------------------------- ramps (palette indices, light -> dark)
# every index below occurs in the creature's own sprite (TROO*, SARG*, SKUL*, BAL1*, FIRE*)
R_TENT = [137, 139, 72, 140, 141, 73, 74, 142, 75, 76, 77, 78, 238, 79, 239, 1, 2, 8]
R_GOLD = [161, 162, 163, 164, 165, 166, 167, 235, 239, 1]
R_CLAW = [80, 128, 130, 132, 134, 136, 138, 140, 142, 13, 14, 238, 239, 1, 2]
R_BONE = [80, 82, 84, 128, 129, 131, 133, 135, 137, 139, 141, 143, 15, 2]
R_SKIN = [52, 53, 54] + list(range(55, 76)) + [76, 77, 78]                          # SKUL orb
R_LEG = [18, 20, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 35, 37, 39, 41, 44, 47]
R_FIRE = [224, 225, 226, 227, 228, 229, 230, 231, 161, 162, 163, 164, 165, 166, 167, 235, 41, 43]
R_BALL = [224, 225, 226, 227, 4, 160, 161, 162, 163, 164, 165, 166, 167]


# ---------------------------------------------------------------- deterministic texture
def _hash(x, y, seed):
    h = (x.astype(np.int64) * 374761393 + y.astype(np.int64) * 668265263 + seed * 2147483647) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0


YY, XX = np.mgrid[0:VH, 0:VW]
PX, PY = XX + 0.5, YY + 0.5
_B4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0 + 1 / 32.0
BAYER = _B4[YY % 4, XX % 4]          # fixed ordered dither: smooth ramps without random speckle


def grain(seed):
    return _hash(XX, YY, seed)


def vnoise(cell, seed):
    """smooth value noise over the screen, cell in pixels, [0, 1]"""
    gx, gy = XX / cell, YY / cell
    x0, y0 = np.floor(gx).astype(int), np.floor(gy).astype(int)
    fx, fy = gx - x0, gy - y0
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = _hash(x0, y0, seed), _hash(x0 + 1, y0, seed)
    c, d = _hash(x0, y0 + 1, seed), _hash(x0 + 1, y0 + 1, seed)
    return a + (b - a) * fx + (c - a) * fy + (a - b - c + d) * fx * fy


# ---------------------------------------------------------------- frame + painting
# LEGACY (the drawn frames below and the Blender lab): when the 4:3 panel still clipped, full-view frames stayed inside
# this oval so the panel's left/right edge never showed as a hard cut. The shipped painted frames no longer use it:
# full-view frames are now wide (WIDE, x -120..440) and run off the real screen edges; claws and hands keep off the
# sides of the 4:3 view (SIDE).
OVAL = np.hypot((PX - 160) / 157.0, (PY - 100) / 175.0)
SIDE = (XX >= 3) & (XX < VW - 3)


class Frame:
    def __init__(self, oval=False):
        self.idx = np.full((VH, VW), -1, np.int16)
        self.clip = (OVAL < 1 if oval else np.ones((VH, VW), bool)) & SIDE


def border(mask):
    """pixels of mask with a 4-neighbour outside it (the screen edge counts as inside, so cut-offs get no rim)"""
    p = np.pad(mask, 1, mode='edge')
    inner = p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]
    return mask & ~inner


def shadow_edge(mask):
    """contour pixels on the side away from the light (an outside neighbour below or to the right)"""
    p = np.pad(mask, 1, mode='edge')
    return mask & (~p[2:, 1:-1] | ~p[1:-1, 2:])


def paint(fr, mask, v, ramp, seed=0, dith=0.85, gr=0.0, rim=2, rim_shadow=2, rim_bg=False, norim=None):
    """quantise light v (0 dark .. 1 light) to ramp with the ordered dither; the contour goes rim tones darker,
    rim + rim_shadow on the shadow side"""
    mask = mask & fr.clip
    if not mask.any():
        return
    n = len(ramp)
    k = (1 - np.clip(np.nan_to_num(v), 0, 1)) * (n - 1) + (BAYER - 0.5) * dith
    if gr:
        k = k + (grain(seed) - 0.5) * gr
    if rim:
        e = border(mask)
        if rim_bg:      # contour only against empty pixels, so the part merges into what it overlaps
            p = np.pad(fr.idx < 0, 1, constant_values=False)
            e &= p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
        if norim is not None:
            e &= ~norim
        k = np.where(e, k + rim, k)
        k = np.where(e & shadow_edge(mask), k + rim_shadow, k)
    col = np.asarray(ramp)[np.clip(np.round(k), 0, n - 1).astype(int)]
    fr.idx[mask] = col[mask]


def light(nx, ny, nz, amb=0.14, diff=0.86, spec=0.2, power=12):
    d = np.clip(nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2], 0, 1)
    h = LIGHT + np.array([0, 0, 1.0]); h = h / np.linalg.norm(h)
    s = np.clip(nx * h[0] + ny * h[1] + nz * h[2], 0, 1) ** power
    return amb + diff * d + spec * s


# ---------------------------------------------------------------- swept tubes (arms, fingers, claws, petals, legs)
def bez(ctrl, t):
    ctrl = np.asarray(ctrl, float); t = np.asarray(t, float)[:, None]
    n = len(ctrl) - 1
    return sum(math.comb(n, i) * (1 - t) ** (n - i) * t ** i * ctrl[i] for i in range(n + 1))


class Tube:
    """a tube swept along a bezier; per pixel: inside mask, s (-1..1 across), t (0..1 along), the unit direction,
    r (the radius there)"""

    def __init__(self, ctrl, r0, r1, taper=1.0, n=96, rfun=None):
        P = bez(ctrl, np.linspace(0, 1, n + 1))
        self.P = P
        self.length = float(np.hypot(*np.diff(P, axis=0).T).sum())
        rf = rfun or (lambda t: r0 + (r1 - r0) * t ** taper)
        self.rf = rf
        rmax = float(np.max(rf(np.linspace(0, 1, 50)))) + 2
        x0, x1 = int(max(0, P[:, 0].min() - rmax)), int(min(VW, P[:, 0].max() + rmax + 1))
        y0, y1 = int(max(0, P[:, 1].min() - rmax)), int(min(VH, P[:, 1].max() + rmax + 1))
        self.mask = np.zeros((VH, VW), bool)
        self.s = np.zeros((VH, VW)); self.t = np.zeros((VH, VW)); self.r = np.ones((VH, VW))
        self.dx = np.zeros((VH, VW)); self.dy = np.zeros((VH, VW))
        if x0 >= x1 or y0 >= y1:
            return
        px, py = PX[y0:y1, x0:x1], PY[y0:y1, x0:x1]
        best = np.full(px.shape, 1e9); bs = np.zeros(px.shape); bt = np.zeros(px.shape); br = np.ones(px.shape)
        bdx = np.zeros(px.shape); bdy = np.zeros(px.shape); bin_ = np.zeros(px.shape, bool)
        for i in range(n):
            ax, ay = P[i]; bx, by = P[i + 1]
            abx, aby = bx - ax, by - ay
            L2 = abx * abx + aby * aby
            if L2 < 1e-9:
                continue
            apx, apy = px - ax, py - ay
            h = np.clip((apx * abx + apy * aby) / L2, 0, 1)
            qx, qy = apx - h * abx, apy - h * aby
            d = np.hypot(qx, qy)
            tt = (i + h) / n
            r = np.maximum(rf(tt), 1e-3)
            score = d - r
            upd = score < best
            Ln = math.sqrt(L2)
            cross = (abx * apy - aby * apx) / Ln
            best = np.where(upd, score, best)
            bs = np.where(upd, np.clip(cross / r, -1, 1), bs)
            bt = np.where(upd, tt, bt); br = np.where(upd, r, br)
            bdx = np.where(upd, abx / Ln, bdx); bdy = np.where(upd, aby / Ln, bdy)
            bin_ = np.where(upd, d < r, bin_)
        self.mask[y0:y1, x0:x1] = bin_
        self.s[y0:y1, x0:x1] = bs; self.t[y0:y1, x0:x1] = bt; self.r[y0:y1, x0:x1] = br
        self.dx[y0:y1, x0:x1] = bdx; self.dy[y0:y1, x0:x1] = bdy

    def normal(self):
        s = self.s
        nz = np.sqrt(np.clip(1 - s * s, 0, 1))
        nx, ny = -self.dy * s, self.dx * s
        return nx, ny, nz

    def at(self, t):
        """point and unit direction at fraction t of the curve"""
        i = int(round(t * (len(self.P) - 1)))
        i = min(max(1, i), len(self.P) - 1)
        d = self.P[i] - self.P[i - 1]
        return self.P[i], d / (np.linalg.norm(d) + 1e-9)

    def end(self, back=0.0):
        return self.at(1 - back)


def warm_light(nx, ny, nz, warm):
    """light from a fireball at (wx, wy), strength wpow, falling off over 80 px"""
    if warm is None:
        return 0
    wx, wy, wpow = warm
    lx, ly = wx - PX, wy - PY
    dist = np.hypot(lx, ly) + 1e-6
    lz = 0.3 * dist
    ln = np.sqrt(lx * lx + ly * ly + lz * lz)
    return wpow * np.clip((nx * lx + ny * ly + nz * lz) / ln, 0, 1) * np.clip(1 - dist / 80.0, 0, 1)


def ribbed(tb, period, depth=0.22, bow=0.5, phase=0.0):
    """ring segments across a tube (the TROO tentacles, the worm's body, the deadflare's legs): each ring is a
    rounded band, lit on its upper side, with a narrow dark groove between rings. The rings bow with the roundness
    of the tube so they read as rings, not stripes. Returns (shade offset, groove mask)."""
    l = tb.t * tb.length + bow * tb.r * (1 - np.sqrt(np.clip(1 - tb.s ** 2, 0, 1))) + phase
    per = period(tb) if callable(period) else period
    ph = (l / per) % 1.0
    band = np.sin(ph * math.pi)                      # 0 at the grooves, 1 mid-band
    off = depth * (band - 0.65) + 0.08 * np.cos(ph * 2 * math.pi + 1.0)
    groove = ph < 0.16
    return off, groove


# ---------------------------------------------------------------- serpentipede arm
def claw(fr, base, d, length, hook, r, warm=None, seed=0):
    """a horn hook: pale at the point, dark at the root, curving to the side hook (signed, px)"""
    ux, uy = d; px_, py_ = -uy, ux
    bx, by = base
    ctrl = [(bx - ux * 2, by - uy * 2), (bx + ux * length * 0.55, by + uy * length * 0.55),
            (bx + ux * length * 0.9 + px_ * hook * 0.55, by + uy * length * 0.9 + py_ * hook * 0.55),
            (bx + ux * length * 0.95 + px_ * hook, by + uy * length * 0.95 + py_ * hook)]
    tb = Tube(ctrl, r, 0.35, taper=0.8, n=40)
    nx, ny, nz = tb.normal()
    v = tube_light(nx, ny, nz, amb=0.06, spec=0.55, power=16) * 0.62 + 0.36 * tb.t ** 1.4 + warm_light(nx, ny, nz, warm) * 0.6
    paint(fr, tb.mask, v, R_CLAW, seed=seed, rim=1, rim_shadow=2)


# tubes take the light more from the side than the flat parts do, so a limb pointing up-left (into the light) still
# shows a lit flank and a shadowed one, like the PUNG forearm
LIGHT_T = np.array([-0.82, -0.38, 0.45]); LIGHT_T = LIGHT_T / np.linalg.norm(LIGHT_T)


def tube_light(nx, ny, nz, amb=0.1, spec=0.3, power=10):
    d = np.clip(nx * LIGHT_T[0] + ny * LIGHT_T[1] + nz * LIGHT_T[2], 0, 1)
    h = LIGHT_T + np.array([0, 0, 1.0]); h = h / np.linalg.norm(h)
    sp = np.clip(nx * h[0] + ny * h[1] + nz * h[2], 0, 1) ** power
    return amb + (1 - amb) * d + spec * sp


def tentacle(fr, ctrl, r0, r1, warm=None, seed=0, stripes=False, swell=0.12, amb=0.08, segs=0.0, rim_bg=False, root_norim=0.0):
    """a TROO tentacle: smooth dark grey-brown hide, a pale streak along the lit flank, a dark seam on the shadow
    side; segs > 0 adds the body's broad segment swellings (the forearm). Returns the tube"""
    rf = lambda t: (r0 + (r1 - r0) * np.clip(t, 0, 1) ** 0.85) * (1 + swell * np.sin(np.clip(t, 0, 1) * math.pi * 1.5) ** 2)
    tb = Tube(ctrl, r0, r1, n=max(40, int(np.hypot(*np.diff(np.asarray(ctrl, float), axis=0).T).sum() / 1.5)), rfun=rf)
    nx, ny, nz = tb.normal()
    v = tube_light(nx, ny, nz, amb=amb, spec=0.35, power=12)
    # the pale streak: where the surface faces the light most, a narrow band two tones up
    lit = nx * LIGHT_T[0] + ny * LIGHT_T[1]
    v = v + 0.16 * np.exp(-((lit - 0.62) / 0.16) ** 2)
    if segs:
        off, groove = ribbed(tb, lambda tb: segs + tb.r * 0.35, depth=0.18, bow=0.7)
        v = v + off * 0.6
    v = v * 0.9 + warm_light(nx, ny, nz, warm)
    if stripes:     # the striped body hide is near black between the chevrons (TROOA1)
        v = v - 0.12 * np.clip((0.86 - tb.t) / 0.2, 0, 1)
    paint(fr, tb.mask, np.clip(v, 0, None) ** 1.25, R_TENT, seed=seed, rim_bg=rim_bg,
          norim=(tb.t < root_norim) if root_norim else None)
    if stripes:
        # the body's gold chevrons (TROOA1's belly and back): broad bars slanting back from the spine on both
        # flanks, a dark gap along the spine, fading out towards the wrist; shaded with the arm's own light
        l = tb.t * tb.length
        per = 9.0 + tb.r * 0.25
        ph = (l / per - np.abs(tb.s) * 0.95) % 1.0
        lo, hi = stripes if isinstance(stripes, tuple) else (0.08, 0.86)
        fade = np.clip((hi - tb.t) / 0.12, 0, 1)
        st = tb.mask & (ph < 0.36 * fade) & (np.abs(tb.s) > 0.14) & (np.abs(tb.s) < 0.9) & (tb.t > lo)
        st &= ~border(tb.mask)
        gv = np.clip(v, 0, None) ** 0.6 * 0.6 - 0.22 * (ph / 0.36) + 0.4
        paint(fr, st, gv, R_GOLD, seed=seed + 2, rim=0)
    return tb


def imp_arm(fr, ctrl, r0, r1, fingers, warm=None, seed=10, palm=1.45):
    """a serpentipede tentacle-arm from off screen (broad body segments), flaring into a palm, and
    finger-tentacles ending in horn hooks. fingers: (angle from the arm, length, curl, radius, claw length)"""
    tb = tentacle(fr, ctrl, r0, r1, warm=warm, seed=seed, segs=7.0, stripes=True)
    (hx, hy), (dx, dy) = tb.end()
    rp = r1 * palm
    # the palm: the arm flaring into the finger roots; its contour only on the outside, so it grows out of the arm
    tentacle(fr, [(hx - dx * rp * 1.2, hy - dy * rp * 1.2), (hx - dx * rp * 0.5, hy - dy * rp * 0.5), (hx + dx * rp * 0.2, hy + dy * rp * 0.2)],
             r1 * 1.02, rp * 0.95, warm=warm, seed=seed + 3, swell=0.0, rim_bg=True)
    base_ang = math.atan2(dy, dx)
    for i in sorted(range(len(fingers)), key=lambda i: -abs(fingers[i][0])):     # outer fingers first
        da, ln, cu, rr, cl = fingers[i]
        a = base_ang + da
        ca, sa = math.cos(a), math.sin(a)
        px_, py_ = -sa, ca
        bx = hx + ca * rp * 0.2; by = hy + sa * rp * 0.2
        fctrl = [(bx, by), (bx + ca * ln * 0.45 + px_ * cu * 0.15, by + sa * ln * 0.45 + py_ * cu * 0.15),
                 (bx + ca * ln * 0.85 + px_ * cu * 0.6, by + sa * ln * 0.85 + py_ * cu * 0.6),
                 (bx + ca * ln + px_ * cu * 1.3, by + sa * ln + py_ * cu * 1.3)]
        ft = tentacle(fr, fctrl, rr, rr * 0.5, warm=warm, seed=seed + 10 + i * 3, swell=0.22, root_norim=0.25)
        (ex, ey), (ux, uy) = ft.end(0.02)
        claw(fr, (ex - ux * 1.5, ey - uy * 1.5), (ux, uy), cl, (1 if cu >= 0 else -1) * cl * 0.55, rr * 0.62,
             warm=warm, seed=seed + 40 + i)


# ---------------------------------------------------------------- fireball (BAL1's colours, drawn at hand size)
def fireball(fr, cx, cy, R, seed, flicker=1.0, behind=None):
    """a ball of fire: white-yellow core, yellow, gold, a ragged rim of flame licks curling up, a few loose embers.
    behind: mask of pixels already drawn that the ball must stay behind"""
    rng = np.random.default_rng(seed)
    dx, dy = PX - cx, PY - cy
    rr = np.hypot(dx, dy); th = np.arctan2(dy, dx)
    ph = rng.uniform(0, 2 * math.pi, 3)
    edge = R * (1 + 0.06 * flicker * np.sin(5 * th + ph[0]) + 0.05 * flicker * np.sin(9 * th + ph[1])
                + 0.04 * np.sin(17 * th + ph[2]) + 0.14 * flicker * np.clip(-np.sin(th), 0, 1) ** 3)
    m = rr < edge
    q = rr / np.maximum(edge, 1e-3)
    v = 1.05 - 0.95 * q ** 1.8 + 0.1 * np.sin(rr * 0.8 - th * 2 + ph[0]) * q ** 0.5 * (1 - q)
    v = v - 0.1 * np.clip(dx + dy, 0, None) / (R * 2)          # a little darker away from the light
    if behind is not None:
        m &= ~behind
    paint(fr, m, v, R_BALL, seed=seed, rim=2, rim_shadow=1)
    for k in range(int(6 * flicker + 3)):                       # embers thrown off upwards
        a = -math.pi / 2 + rng.uniform(-1.3, 1.3); d = R * rng.uniform(1.25, 1.9)
        x, y = int(cx + math.cos(a) * d), int(cy + math.sin(a) * d)
        if 0 <= x < VW and 0 <= y < VH and fr.idx[y, x] < 0 and (behind is None or not behind[y, x]):
            fr.idx[y, x] = [226, 161, 163, 164][k % 4]
            if k % 3 == 0 and y + 1 < VH and fr.idx[y + 1, x] < 0:
                fr.idx[y + 1, x] = 165


# ---------------------------------------------------------------- serpentipede: claw
FINGERS_R = [  # (angle from the arm, length, curl, radius, claw length) for the right hand
    (-0.85, 28, -7, 7.6, 10), (-0.3, 38, -10, 8.6, 12), (0.22, 37, -10, 8.4, 12), (0.72, 27, -6, 7.2, 9)]


def zimp(f):
    fr = Frame()
    if f == 'A':     # idle: the claw half-raised on the right, over the status bar like the pistol hand
        imp_arm(fr, [(288, 254), (280, 218), (262, 192), (244, 177)], 36, 16, FINGERS_R)
    elif f == 'B':   # wind-up: drawn back and up to the right, talons cocked high
        imp_arm(fr, [(272, 256), (292, 208), (292, 166), (280, 136)], 34, 16,
                [(a - 0.2, l, c - 3, r, t) for a, l, c, r, t in FINGERS_R])
    elif f == 'C':   # swipe: across the screen to the upper left, three claw streaks behind the talons
        imp_arm(fr, [(284, 258), (262, 182), (216, 130), (170, 108)], 38, 16,
                [(a, l + 4, c, r, t + 2) for a, l, c, r, t in FINGERS_R])
    elif f == 'D':   # follow-through: low on the left, recovering
        imp_arm(fr, [(254, 258), (198, 212), (142, 186), (104, 170)], 36, 16,
                [(a + 0.25, l, c + 2, r, t) for a, l, c, r, t in FINGERS_R])
    return fr


# ---------------------------------------------------------------- serpentipede: fireball
def zimf(f):
    fr = Frame()
    ball = {'A': (160, 148, 9), 'B': (160, 134, 17), 'C': (160, 80, 7)}[f]
    warm = (ball[0], ball[1], {'A': 0.4, 'B': 0.65, 'C': 0.18}[f])
    if f == 'A':     # cupped low round a small flame
        wl, wr = (126, 170), (194, 170)
        cup = [(-1.0, 20, 6, 5.0, 8), (-0.45, 26, 7, 5.6, 9), (0.1, 26, 7, 5.6, 9), (0.62, 21, 7, 5.0, 8)]
    elif f == 'B':   # raised, spread round the full fireball
        wl, wr = (114, 160), (206, 160)
        cup = [(-1.05, 21, 6, 5.0, 9), (-0.5, 27, 7, 5.6, 10), (0.05, 27, 7, 5.6, 10), (0.58, 22, 7, 5.0, 9)]
    else:            # release: flung apart, talons splayed
        wl, wr = (98, 178), (222, 178)
        cup = [(-1.1, 22, -5, 5.0, 9), (-0.55, 28, -6, 5.6, 10), (0.0, 28, -6, 5.6, 10), (0.55, 23, -6, 5.0, 9)]
    hands = Frame()
    imp_arm(hands, [(wl[0] - 58, 252), (wl[0] - 40, 216), (wl[0] - 16, wl[1] + 12), wl], 26, 12,
            [(-a, l, -c, r, t) for a, l, c, r, t in cup], warm=warm, seed=40)
    imp_arm(hands, [(wr[0] + 58, 252), (wr[0] + 40, 216), (wr[0] + 16, wr[1] + 12), wr], 26, 12, cup, warm=warm, seed=60)
    if f == 'C':     # a short trail of sparks back down to the hands
        for i in range(10):
            y = ball[1] + ball[2] + 3 + i * 5; x = ball[0] + int(round(1.5 * math.sin(i * 1.9)))
            if i < 9:
                fr.idx[int(y), x] = [226, 227, 161, 162, 163, 164, 165, 165, 166][i]
    fireball(fr, ball[0], ball[1], ball[2], seed={'A': 3, 'B': 4, 'C': 5}[f], flicker={'A': 0.8, 'B': 1.0, 'C': 0.5}[f])
    m = hands.idx >= 0
    fr.idx[m] = hands.idx[m]          # the hands are in front of the ball (the fingers cup round it)
    return fr


# ---------------------------------------------------------------- flesh worm: the star mouth from inside
def fang(fr, root, tip, r, seed, bend=0.0):
    """a bone tooth: round at the root, curving to a point, pale where it catches the light"""
    root = np.asarray(root, float); tip = np.asarray(tip, float)
    d = tip - root; L = np.linalg.norm(d) + 1e-9; pr = np.array([-d[1], d[0]]) / L
    tt = Tube([tuple(root), tuple((root + tip) / 2 + pr * bend), tuple(tip)], r, 0.3, taper=0.9, n=16)
    nx, ny, nz = tt.normal()
    vv = tube_light(nx, ny, nz, amb=0.12, spec=0.45, power=14) * 0.78 + 0.18 * tt.t
    paint(fr, tt.mask, vv, R_BONE, seed=seed, rim=1, rim_shadow=1)


R_LOBE = [19, 21, 23, 25, 27, 28, 29, 31, 32, 33, 35, 37, 39, 41, 43, 45, 47]       # SARGF's mouth reds
R_TENDRIL = [18, 20, 22, 24, 26, 27, 28, 29, 30, 31, 33, 35, 37, 39, 41, 44, 47]


def lobe(fr, base, tip, width, bend, seed, hook=0.0):
    """one lobe of SARG's star mouth, seen from inside the mouth: a broad fleshy leaf rooted behind the lip,
    tapering to a hooked point; notched, ragged edges, veins running along it, wet highlights, dark red deepening
    to the root and the point, pink where it catches the light (SARGF's own reds)"""
    bx, by = base; tx, ty = tip
    dx, dy = tx - bx, ty - by
    L = math.hypot(dx, dy); ux, uy = dx / L, dy / L
    px_, py_ = -uy, ux
    ctrl = [(bx, by), (bx + dx * 0.5 + px_ * bend, by + dy * 0.5 + py_ * bend),
            (bx + dx * 0.88 + px_ * bend * 0.7, by + dy * 0.88 + py_ * bend * 0.7),
            (tx + px_ * hook, ty + py_ * hook)]
    rf = lambda t: 0.7 + width * np.clip(1 - t, 0, 1) ** 0.8 * (0.78 + 0.22 * np.sin(np.clip(t * 2.2, 0, 1) * math.pi))
    tb = Tube(ctrl, width, 0.7, n=max(60, int(L)), rfun=rf)
    s, t = tb.s, tb.t
    ph = [((seed * 37 + k * 101) % 97) / 97.0 * 6.283 for k in range(4)]
    l = t * tb.length
    saw = ((l / 6.5 + ph[0] / 6.283 + (s > 0) * 0.5) % 1.0)
    notch = 0.16 * saw ** 6 * (0.5 + 0.5 * np.sin(l / 11.0 + ph[3])) + 0.06 * (0.5 + 0.5 * np.sin(l / 3.1 + ph[1]))
    keep = tb.mask & (np.abs(s) < 1 - notch * (t > 0.1))
    nx, ny, nz = tb.normal()
    nz = nz * 1.15 + 0.3
    nn = np.sqrt(nx * nx + ny * ny + nz * nz)
    v = tube_light(nx / nn, ny / nn, nz / nn, amb=0.1, spec=0.6, power=18) * 0.72 - 0.02
    v = v + 0.13 * np.cos(s * math.pi * 2.6 + 0.9 * np.sin(l / 9.0 + ph[2]))            # veins along the lobe
    v = v + 0.05 * np.sin(l / 2.8 + 2 * s + ph[3]) * (0.3 + 0.7 * np.abs(s))                 # cross wrinkles
    v = v - 0.2 * np.exp(-(s / 0.13) ** 2) * (t < 0.92)                                 # the midrib groove
    v = v + 0.1 * np.exp(-((s + 0.3) / 0.12) ** 2) * (t < 0.85)                         # its lit lip
    v = v + 0.08 * (vnoise(5, seed) - 0.5) + 0.05 * (vnoise(2.5, seed + 1) - 0.5)       # fleshy mottling
    v = v - 0.6 * np.clip(0.34 - t, 0, 1) / 0.34 - 0.18 * np.clip(t - 0.72, 0, 1) / 0.28  # dark root, darker point
    lit_side = np.sign(-(tb.dy * LIGHT_T[0] - tb.dx * LIGHT_T[1]) + 1e-6)              # which edge faces the light
    v = v + 0.22 * np.exp(-((s * lit_side - 0.8) / 0.12) ** 2) * (t > 0.12)             # wet pink sheen on that edge
    paint(fr, keep, v, R_LOBE, seed=seed, rim=1, rim_shadow=1)
    return tb


def tendril(fr, ctrl, r0, seed, twigs=()):
    """one of SARG's branching feelers: a thin dark-pink tentacle, faintly ringed, with small curling twigs.
    twigs: (t along the feeler, side +-1, length)"""
    tb = Tube(ctrl, r0, 0.7, taper=0.8, n=90)
    for j, (bt, sd, ln) in enumerate(twigs):
        (x, y), (dx, dy) = tb.at(bt)
        a = math.atan2(dy, dx) + sd * 0.95
        r = max(1.0, float(tb.rf(bt)) * 0.55)
        tw = [(x, y), (x + math.cos(a) * ln * 0.6, y + math.sin(a) * ln * 0.6),
              (x + math.cos(a + sd * 0.5) * ln * 0.95, y + math.sin(a + sd * 0.5) * ln * 0.95),
              (x + math.cos(a + sd * 1.1) * ln * 1.05, y + math.sin(a + sd * 1.1) * ln * 1.05)]
        bb = Tube(tw, r, 0.5, n=30)
        bnx, bny, bnz = bb.normal()
        paint(fr, bb.mask, tube_light(bnx, bny, bnz, amb=0.14, spec=0.4) * 0.8 + 0.06 - 0.15 * bb.t, R_TENDRIL,
              seed=seed + j + 1, rim=1, rim_shadow=1)
    nx, ny, nz = tb.normal()
    off, groove = ribbed(tb, lambda tb: 3.0 + tb.r * 0.5, depth=0.14)
    v = tube_light(nx, ny, nz, amb=0.14, spec=0.45) * 0.85 + off * 0.6 + 0.06 - 0.12 * tb.t
    paint(fr, tb.mask, v, R_TENDRIL, seed=seed, rim=1, rim_shadow=1)


def barbs(fr, tb, side, n, size, seed):
    """small bone hooks along one edge of a lobe (side +-1), pointing to its tip"""
    for k in range(n):
        tt_ = 0.4 + k * (0.3 / max(1, n - 1))
        (x, y), (dx, dy) = tb.at(tt_)
        r = float(tb.rf(tt_))
        pr = np.array([-dy, dx]) * side
        root = np.array([x, y]) + pr * (r - 1.2)
        ln = size * (1.1 - 0.4 * (tt_ - 0.4) / 0.3)
        fang(fr, root, root + (pr * 0.55 + np.array([dx, dy]) * 0.85) * ln, 1.3 + ln * 0.13, seed + k, bend=0.7 * side)


def mirror_pt(ctrl):
    return [(320 - x, y) for x, y in ctrl]


def star(fr, cx, cy, lobes, seed, sq=0.82, barb=7):
    """SARG's star mouth seen from inside: each lobe roots off the bottom (sg 1) or top (sg -1) edge of the screen
    and curves in to its point on a ray from the mouth's centre (cx, cy). lobes: (root x, sg, angle deg (0 = right,
    90 = down), r_in, width, bend); each mirrored across x = 160 unless its root is in the middle. Outer lobes are
    drawn first so the middle ones overlap them"""
    todo = []
    for i, (rx_, sg, ang, rin, w, bend) in enumerate(lobes):
        if rx_ < 158:            # the angle is given for the right-hand twin; this one points the other way
            ang = 180 - ang
        todo.append((rx_, sg, ang, rin, w, bend, seed + i * 7))
        if abs(rx_ - 160) > 2:
            todo.append((320 - rx_, sg, 180 - ang, rin, w, -bend, seed + i * 7 + 3))
    todo.sort(key=lambda o: -abs(o[0] - 160))
    for rx_, sg, ang, rin, w, bend, sd in todo:
        c, sn = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        base = (rx_, VH + 16 if sg > 0 else -16)
        tb = lobe(fr, base, (cx + c * rin, cy + sn * rin * sq), w, bend, sd, hook=bend * 0.35)
        if barb:
            barbs(fr, tb, 1 if (rx_ < 160) == (sg > 0) else -1, 2, barb, sd + 40)


FEEL_A = [(40, 214), (30, 188), (44, 164), (36, 146), (50, 134), (64, 140)]
FEEL_B = [(36, 214), (14, 178), (30, 146), (14, 116), (32, 98), (50, 106)]
FEEL_D = [(30, 216), (48, 176), (86, 182), (104, 150), (134, 152), (142, 130)]
TW_A = ((0.3, -1, 15), (0.52, 1, 13), (0.74, -1, 10))


def tw_mirror(tw):
    return tuple((t, -sd, ln) for t, sd, ln in tw)


def zdmn(f):
    fr = Frame(oval=True)
    if f == 'A':     # idle: the lower half of the star, lobes leaning in from below; feelers curled at the corners
        tendril(fr, FEEL_A, 7, 71, twigs=TW_A)
        tendril(fr, mirror_pt(FEEL_A), 7, 72, twigs=tw_mirror(TW_A))
        star(fr, 160, 100, [(160, 1, 90, 58, 22, 0), (128, 1, 72, 44, 27, -5), (76, 1, 38, 64, 26, -10)], 1)
    elif f == 'B':   # open: the star gapes, lobes peeled back, the upper ones showing at the top, feelers spread
        tendril(fr, FEEL_B, 7.5, 73, twigs=TW_A)
        tendril(fr, mirror_pt(FEEL_B), 7.5, 74, twigs=tw_mirror(TW_A))
        star(fr, 160, 100, [(160, 1, 90, 92, 22, 0), (124, 1, 74, 84, 26, 7), (68, 1, 40, 104, 25, 9)], 4)
        star(fr, 160, 100, [(160, -1, -90, 94, 21, 0), (124, -1, -74, 86, 25, -7), (68, -1, -40, 106, 24, -9)], 8)
    elif f == 'C':   # bite: the star snaps shut, lobes from above and below meeting in the middle
        star(fr, 160, 100, [(160, 1, 90, 10, 26, 0), (110, 1, 62, 14, 25, -6), (56, 1, 24, 20, 23, -12)], 10)
        star(fr, 160, 100, [(160, -1, -90, 9, 26, 0), (110, -1, -62, 13, 25, 6), (56, -1, -24, 20, 23, 12)], 20)
    else:            # lunge: mouth gaping, lobes peeled right back, the feelers thrust forward to grab
        star(fr, 160, 100, [(112, 1, 66, 100, 26, 8), (54, 1, 30, 120, 24, 10)], 16)
        star(fr, 160, 100, [(112, -1, -66, 102, 25, -8), (54, -1, -30, 122, 22, -10)], 26)
        tendril(fr, FEEL_D, 8, 75, twigs=((0.35, -1, 13), (0.58, 1, 11), (0.8, -1, 8)))
        tendril(fr, mirror_pt(FEEL_D), 8, 76, twigs=((0.35, 1, 13), (0.58, -1, 11), (0.8, 1, 8)))
    return fr


# ---------------------------------------------------------------- deadflare
def orb_rim(fr, cy, rx, ry, seed, crackle=0):
    """the top of the deadflare's own orb below the view: SKUL's peach hide covered in broad, soft, swirling folds
    (SKULA5), each lit on its upper side and shaded below, no hard crease lines; crackle > 0 draws SKULC's yellow
    sparks crawling over it"""
    nx = (PX - 160) / rx; ny = (PY - cy) / ry
    rr = nx * nx + ny * ny
    m = rr < 1
    nz = np.sqrt(np.clip(1 - rr, 0, 1))
    base = light(nx, ny, nz + 0.2, amb=0.2, spec=0.18)
    warp = 2.0 * (vnoise(40, seed) - 0.5) + 0.5 * (vnoise(17, seed + 1) - 0.5)
    a = (PX * 0.5 + PY * 1.0) / 16.0 + warp * 1.6 + 0.5 * np.sin(PX / 23.0 + seed)
    ph = a % 1.0
    fold = np.sin(ph * math.pi) ** 0.7                       # rounded ridge, soft groove between ridges
    lit = -np.sin(ph * 2 * math.pi)                          # upper flank of each ridge faces the light
    v = base * (0.45 + 0.4 * fold) + 0.13 * lit + 0.0
    v = v + 0.05 * (vnoise(4, seed + 2) - 0.5)
    v = v - 0.32 * np.clip((np.sqrt(rr) - 0.84) / 0.16, 0, 1)   # turning away at the rim
    paint(fr, m, v, R_SKIN, seed=seed, rim=1, rim_shadow=1)
    if crackle:
        rng = np.random.default_rng(seed)
        for k in range(crackle):
            x, y = 160 + rng.uniform(-0.75, 0.75) * rx, cy - ry * rng.uniform(0.6, 0.95)
            for j in range(rng.integers(14, 24)):
                ang = rng.uniform(0, 2 * math.pi)
                for _ in range(rng.integers(2, 4)):
                    x += math.cos(ang) * 1.0; y += math.sin(ang) * 1.0
                    xi, yi = int(x), int(y)
                    if 0 <= xi < VW and 0 <= yi < VH and m[yi, xi] and fr.clip[yi, xi]:
                        fr.idx[yi, xi] = [224, 227, 229, 231, 161][(j + k) % 5]


def leg(fr, ctrl, r0, seed):
    """a SKUL leg: thin, pink-red, faintly ringed, hooking to a point"""
    tb = Tube(ctrl, r0, 0.8, taper=1.0, n=80)
    nx, ny, nz = tb.normal()
    off, groove = ribbed(tb, lambda tb: 3.0 + tb.r * 0.5, depth=0.16)
    v = tube_light(nx, ny, nz, amb=0.14, spec=0.45) * 0.85 + off * 0.7 + 0.08 - 0.2 * np.clip(0.3 - tb.t, 0, 1) / 0.3
    paint(fr, tb.mask, v, R_LEG, seed=seed, rim=1, rim_shadow=1)


def tongue_field(specs):
    """FIRE-style flame tongues: each a wavering blade, wide and white-hot at its root, tapering to a flicking
    point; returned as one heat field (max of the tongues, so overlaps merge without blooming)"""
    V = np.zeros((VH, VW))
    for (bx, by, ang, ln, hw, sway, ph) in specs:
        ca, sa = math.cos(ang), math.sin(ang)
        lx, ly = PX - bx, PY - by
        u = (lx * ca + ly * sa) / ln
        w = -lx * sa + ly * ca
        c = sway * np.sin(u * 5.0 + ph) * np.clip(u, 0, 1) ** 1.1 * ln * 0.1
        half = hw * np.clip(1 - u, 0, 1) ** 0.9 * np.clip(0.5 + 2.5 * u, 0, 1)
        q = np.abs(w - c) / np.maximum(half, 1e-3)
        val = np.clip(1 - q, 0, 1) ** 0.7 * (1.0 - 0.55 * np.clip(u, 0, 1)) * ((u > -0.3) & (u < 1))
        V = np.maximum(V, val)
    return V


def wisps(specs):
    """small detached flame licks above the main tongues (FIREA-E have them)"""
    V = np.zeros((VH, VW))
    for (x, y, ln, hw, ph) in specs:
        u = (y - PY) / ln                      # upwards
        c = 0.12 * ln * np.sin(u * 4 + ph)
        half = hw * np.sin(np.clip(u, 0, 1) * math.pi) ** 0.8
        q = np.abs(PX - x - c) / np.maximum(half, 1e-3)
        V = np.maximum(V, np.clip(1 - q, 0, 1) ** 0.7 * ((u > 0) & (u < 1)) * (0.62 - 0.3 * np.clip(u, 0, 1)))
    return V


def flames(x0, x1, ybase, height, seed, lean=0.0, n=9):
    """a bank of FIRE tongues between x0 and x1 at ybase: tallest towards the outside, leaning by lean (radians,
    + outwards for the left bank), plus loose wisps above it"""
    rng = np.random.default_rng(seed)
    specs, ws = [], []
    for i in range(n):
        f = i / (n - 1)
        bx = x0 + (x1 - x0) * f + rng.uniform(-3, 3)
        ln = height * (1.0 - 0.55 * f) * rng.uniform(0.7, 1.1)
        ang = -math.pi / 2 - lean * (1.1 - 0.6 * f) + rng.uniform(-0.12, 0.12)
        specs.append((bx, ybase + rng.uniform(0, 8), ang, ln, rng.uniform(9, 14) * (1.1 - 0.3 * f),
                      rng.choice([-1.0, 1.0]) * rng.uniform(0.6, 1.3), rng.uniform(0, 6.28)))
        if rng.uniform() < 0.8:
            tipx = bx + math.cos(ang) * ln; tipy = ybase + math.sin(ang) * ln
            ws.append((tipx + rng.uniform(-6, 6), tipy - rng.uniform(2, 10), rng.uniform(7, 14), rng.uniform(1.6, 2.6), rng.uniform(0, 6)))
    for i in range(4):          # the broad body of the fire at the base
        f = i / 3
        specs.append((x0 + (x1 - x0) * f, ybase + 6, -math.pi / 2 - lean * 0.5, height * 0.42, 20 - 4 * f,
                      rng.uniform(-0.6, 0.6), rng.uniform(0, 6.28)))
    return specs, ws


def fire(fr, specs, wisp=(), cut=0.1, hot=1.0, seed=0):
    V = np.maximum(tongue_field(specs), wisps(wisp))
    V = V * (0.82 + 0.36 * vnoise(4, seed)) - 0.06 * vnoise(2, seed + 1)       # ragged, broken edges like FIRE*
    m = V > cut
    v = np.clip((V - cut) / (1 - cut) * hot, 0, 1) ** 0.9
    v = v + 0.12 * (vnoise(3, seed + 2) - 0.5)                                   # gold-brown streaks inside
    paint(fr, m, v, R_FIRE, seed=seed, rim=1, rim_shadow=0)


def mirror(specs):
    return [(320 - bx, by, -math.pi - ang, ln, hw, -sway, ph + 0.9) for bx, by, ang, ln, hw, sway, ph in specs]


def mirror_w(ws):
    return [(320 - x, y, ln, hw, ph + 1.1) for x, y, ln, hw, ph in ws]


LEGS_A = [[(70, 206), (56, 184), (38, 180), (32, 198)], [(84, 212), (76, 196), (62, 192), (58, 206)]]


def legs(fr, sets, r0, seed):
    for i, c in enumerate(sets):
        leg(fr, c, r0 - i * 0.8, seed + i)
        leg(fr, mirror_pt(c), r0 - i * 0.8, seed + 10 + i)


def zskl(f):
    fr = Frame(oval=True)
    if f == 'A':     # idle: flames licking up at both lower corners, the orb's crown below, legs hooked out over the fire
        sp, ws = flames(16, 100, 210, 80, 21, lean=0.05, n=10)
        ws = ws[::2]
        fire(fr, sp + mirror(sp), ws + mirror_w(ws), seed=21)
        orb_rim(fr, 252, 120, 100, 41)
        legs(fr, LEGS_A, 5.5, 31)
    elif f == 'B':   # flare: the fire roars up both sides, sparks crawl over the orb (SKULC)
        sp, ws = flames(10, 112, 210, 108, 22, lean=0.1, n=12)
        fire(fr, sp + mirror(sp), ws + mirror_w(ws), seed=22, hot=1.1)
        orb_rim(fr, 252, 124, 102, 42, crackle=9)
        legs(fr, [[(66, 204), (50, 176), (30, 168), (22, 186)], [(80, 210), (70, 188), (54, 182), (48, 198)]], 6, 33)
    else:            # dash: the fire streams back up past both sides, the middle of the view clear; legs tucked in
        sp, ws = flames(8, 90, 214, 150, 23, lean=-0.12, n=11)
        fire(fr, sp + mirror(sp), ws + mirror_w(ws), seed=23, hot=1.15)
        orb_rim(fr, 264, 128, 94, 43, crackle=3)
        legs(fr, [[(74, 214), (66, 200), (54, 198), (52, 210)]], 5, 35)
    return fr


BUILD = {'ZIMP': zimp, 'ZIMF': zimf, 'ZDMN': zdmn, 'ZSKL': zskl}


# ---------------------------------------------------------------- output
def to_rgba(fr):
    out = np.zeros((VH, VW, 4), np.uint8)
    m = fr.idx >= 0
    out[m, :3] = PAL[fr.idx[m]]
    out[m, 3] = 255
    return out


def crop(img, ox=0):
    """crop to the opaque pixels; ox = screen x of the image's column 0 (0 for a 320 image, WX0 for a wide one).
    Returns (crop, (left, top), (x0, y0)) with x0, y0 in screen pixels: left = 1 - x0, top = 16 - y0"""
    ys, xs = np.nonzero(img[..., 3])
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    sx0 = int(x0) + ox
    return img[y0:y1, x0:x1], (int(1 - sx0), int(16 - y0)), (sx0, int(y0))


def widen(img):
    """a frame image on the wide canvas (WW x VH, column 0 = screen x WX0); 320-wide images are the 4:3 view"""
    if img.shape[1] == WW:
        return img
    assert img.shape[1] == VW, img.shape
    out = np.zeros((VH, WW) + img.shape[2:], img.dtype)
    out[:, -WX0:-WX0 + VW] = img
    return out


# ---------------------------------------------------------------- the shipped frames: painted 2.5D renders
# Chosen 16 Dec 2026 over the drawn frames below and a Blender 3D set (tools/zviews_lab/blender, kept as a lab only):
# tools/zviews_lab/painted renders every frame as lit geometry (height field, AO, cast shadows, subsurface, wet and
# keratin specular, scaly hide / rugae / fire fields) at 6x, downsamples it and maps it to the creature's own PLAYPAL
# indices with a damped Floyd-Steinberg dither. That takes 1-2 minutes, so its final palette frames are checked in as
# a cache (tools/zviews_lab/painted/src, ~350 KB) and the normal build just copies them; --render re-renders the cache.
LAB = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'zviews_lab', 'painted')
CACHE = os.path.join(LAB, 'src')
PAL_SET = {tuple(int(v) for v in c) for c in PAL}


def frame_names():
    return [sp + f for sp, frames in FRAMES.items() for f in frames]


def render_painted(S=6, jobs=7):
    """re-render the painted frames (1-2 minutes at 6x on 7 workers: run it under the watchdog) and refresh CACHE"""
    import shutil, subprocess
    work = os.path.join(LAB, 'out')           # scratch (git-ignored): run.py also writes hi/ previews there
    cmd = [sys.executable, os.path.join(LAB, 'run.py'), '--S', str(S), '--jobs', str(jobs), '--out', work,
           '--sheet', os.path.join(LAB, 'sheet.png')]
    print('rendering painted frames:', ' '.join(cmd), flush=True)
    subprocess.run(cmd, check=True, cwd=LAB)
    os.makedirs(CACHE, exist_ok=True)
    for n in frame_names():
        shutil.copyfile(os.path.join(work, n.lower() + '0.png'), os.path.join(CACHE, n.lower() + '0.png'))
    shutil.copyfile(os.path.join(work, 'offsets.json'), os.path.join(CACHE, 'offsets.json'))


def load_painted():
    """the cached frames placed back on the wide canvas (WW x VH, column 0 = screen x WX0) from their offsets
    (screen x = 1 - left, y = 16 - top). Narrow frames must fit the 4:3 view (x 0..320), wide frames (WIDE) the wide
    canvas (x -120..440); both y 0..200, hard alpha, PLAYPAL colours only"""
    offs = json.load(open(os.path.join(CACHE, 'offsets.json')))
    full = {}
    for n in frame_names():
        c = np.array(Image.open(os.path.join(CACHE, n.lower() + '0.png')).convert('RGBA'))
        left, top = offs[n + '0']
        x0, y0 = 1 - left, 16 - top
        h, w = c.shape[:2]
        lo, hi = (WX0, WX1) if is_wide(n) else (0, VW)
        if x0 < lo or y0 < 0 or x0 + w > hi or y0 + h > VH:
            sys.exit('zviews: cached %s0 (x %d..%d, y %d..%d) does not fit its %s canvas (x %d..%d, y 0..%d)'
                     % (n, x0, x0 + w, y0, y0 + h, 'wide' if is_wide(n) else 'narrow 4:3', lo, hi, VH))
        a = c[..., 3]
        if not np.isin(a, (0, 255)).all():
            sys.exit('zviews: cached %s0 has soft alpha' % n)
        bad = {tuple(int(v) for v in px) for px in c[a > 0, :3]} - PAL_SET
        if bad:
            sys.exit('zviews: cached %s0 has %d colours outside PLAYPAL' % (n, len(bad)))
        img = np.zeros((VH, WW, 4), np.uint8)
        img[y0:y0 + h, x0 - WX0:x0 - WX0 + w] = c
        img[img[..., 3] == 0] = 0
        full[n] = img
    return full


def have_cache():
    return os.path.exists(os.path.join(CACHE, 'offsets.json')) and all(
        os.path.exists(os.path.join(CACHE, n.lower() + '0.png')) for n in frame_names())


def main():
    out = sys.argv[1]
    arg = lambda k: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else None
    sheet, ingame, prev = arg('--sheet'), arg('--ingame'), arg('--preview')
    ingame_wide = arg('--ingame-wide')
    os.makedirs(out, exist_ok=True)
    if '--legacy' in sys.argv:          # the 16 Dec drawn frames (BUILD below), kept in case they are preferred
        print('zviews: legacy drawn frames')
        full = {n: widen(to_rgba(BUILD[n[:4]](n[4]))) for n in frame_names()}
    else:
        if '--render' in sys.argv or not have_cache():
            render_painted(int(arg('--S') or 6), int(arg('--jobs') or 7))
        print('zviews: painted frames from', os.path.relpath(CACHE))
        full = load_painted()
    offs = {}
    for n in frame_names():
        img = full[n]
        c, o, (x0, y0) = crop(img, WX0)
        name = n + '0'
        Image.fromarray(c).save(os.path.join(out, name.lower() + '.png'))
        offs[name] = list(o)
        view = img[:, -WX0:-WX0 + VW]
        cover = (view[..., 3] > 0).mean() * 100          # of the 4:3 view
        print('%s %3dx%-3d at %4d,%3d offsets %s cover %5.1f%% of 4:3 (%s)'
              % (name, c.shape[1], c.shape[0], x0, y0, o, cover, 'wide' if is_wide(n) else 'narrow'))
        if n[4] == 'A' and y0 < IDLE_TOP:          # the idle line holds on either canvas
            print('  WARNING: idle frame reaches y %d (limit %d)' % (y0, IDLE_TOP))
        if not is_wide(n):                          # narrow frames: keep off the 4:3 view's sides
            side = int(view[:180, :2, 3].astype(bool).sum() + view[:180, -2:, 3].astype(bool).sum())
            if side:
                print('  WARNING: %d pixels on the left/right edge would show a cut on a 16:9 screen' % side)
    json.dump(offs, open(os.path.join(out, 'offsets.json'), 'w'), indent=1)
    if sheet:
        contact(full, sheet)
    if ingame:
        mock_ingame(full, ingame)
    if ingame_wide:
        mock_ingame(full, ingame_wide, W=2520)
    if prev:
        preview(full, prev)


# ---------------------------------------------------------------- previews
def doom_bg(x0=0, x1=VW):
    """a Freedoom view: STARTAN3 wall, FLOOR4_8 floor in perspective, darkening with distance; columns for screen
    x x0..x1 (default the 4:3 view; doom_bg(WX0, WX1) is the whole wide canvas, the perspective carried on)"""
    wall = assets.texture('STARTAN3'); flr = assets.flat('FLOOR4_8')
    xs = np.arange(x0, x1)
    bg = np.zeros((VH, len(xs), 3), np.float32)
    hor = 104
    for y in range(hor):
        bg[y] = wall[(y + 20) % wall.shape[0], xs % wall.shape[1], :3] * 0.8
    for y in range(hor, VH):
        dist = 2200.0 / (y - hor + 4)
        u = ((xs - 160) * dist / 160).astype(int) % 64
        v = int(dist) % 64
        bg[y] = flr[v, u, :3] * np.clip(1.15 - dist / 700, 0.35, 1)
    return bg.astype(np.uint8)


def ref_frame(name, wide=False):
    """a Freedoom weapon sprite placed on the 320x200 screen the way hud.py places it (wide: on the wide canvas)"""
    a, (lo, to) = assets.sprite(name)
    img = np.zeros((VH, VW, 4), np.uint8)
    x0, y0 = 1 - lo, 16 - to
    h, w = a.shape[:2]
    ys, xs = slice(max(0, y0), min(VH, y0 + h)), slice(max(0, x0), min(VW, x0 + w))
    img[ys, xs] = a[ys.start - y0:ys.stop - y0, xs.start - x0:xs.stop - x0]
    return widen(img) if wide else img


def composite(bg, img):
    c = bg.copy(); m = img[..., 3] > 0; c[m] = img[m, :3]
    return c


def guides(dr, x, y, scale, sy=None):
    """on a wide-canvas cell at (x, y): white = the 4:3 view's edges, magenta = a 16:9 screen's, blue = idle line"""
    sy = sy or scale
    for gx, colr in ((0, (255, 255, 255)), (VW, (255, 255, 255)), (VW / 2 - 640 / 3.0, (255, 0, 255)),
                     (VW / 2 + 640 / 3.0, (255, 0, 255))):
        px_ = x + int(round((gx - WX0) * scale))
        dr.line((px_, y, px_, y + VH * sy - 1), fill=colr)
    dr.line((x, y + IDLE_TOP * sy, x + WW * scale - 1, y + IDLE_TOP * sy), fill=(0, 140, 255))


def contact(full, path, scale=3):
    bg = doom_bg(WX0, WX1)
    cells = [(n, ref_frame(n, wide=True)) for n in ('PISGA0', 'SHTGA0', 'PUNGB0')] + \
        [(n, widen(img)) for n, img in full.items()]
    cols = 3
    pad = 6 * scale
    cw, ch = WW * scale, VH * scale
    rows = (len(cells) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * (cw + pad), rows * (ch + pad)), (20, 20, 24))
    dr = ImageDraw.Draw(sheet)
    for i, (name, img) in enumerate(cells):
        im = Image.fromarray(composite(bg, img)).resize((cw, ch), Image.NEAREST)
        x, y = (i % cols) * (cw + pad), (i // cols) * (ch + pad)
        sheet.paste(im, (x, y))
        guides(dr, x, y, scale)
        dr.rectangle((x, y, x + 260, y + 26), fill=(0, 0, 0))
        label = '  (Freedoom reference)' if name.endswith('0') else ('  wide' if is_wide(name) else '  narrow 4:3')
        dr.text((x + 6, y + 6), name + label, fill=(255, 255, 0))
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    sheet.save(path)
    zoom = os.path.join(os.path.dirname(path), 'zviews_zoom.png')
    sheet.resize((sheet.size[0] // 2, sheet.size[1] // 2), Image.NEAREST).save(zoom)
    print('sheet', path, sheet.size, '| overview', zoom)


def frame_screen_x(left, W=1920):
    """screen px of a frame's left edge as hud.py places it: the 1440 px 4:3 panel centred on a W x 1080 screen, the
    frame at margin_left = (1 - left) * 4.5 inside it"""
    return (W - int(VW * SX)) / 2.0 + (1 - left) * SX


MOCK_SHOTS = ['ZIMPA', 'ZIMFB', 'ZDMNA', 'ZDMNB', 'ZDMNC', 'ZDMND', 'ZSKLA', 'ZSKLC']


def mock_ingame(full, path, W=1920, shots=None):
    """W x 1080 screens (1920 = 16:9, 2520 = 21:9): the world across the whole screen, the 4:3 view (1440 px, 4.5 x 5.4
    screen px per Doom px) centred, each frame placed where hud.py puts it (frames may be 320 wide, the 4:3 view, or
    WW wide, the wide canvas: they run past the 4:3 view to the screen edges), the status bar as hud.py lays it out
    (85%); a thin line marks the 4:3 view's edges. Two screens per row."""
    H = 1080
    ox = (W - int(VW * SX)) / 2.0 + WX0 * SX               # screen px of the wide canvas' left edge (x WX0)
    world = Image.new('RGB', (W, H))
    world.paste(Image.fromarray(doom_bg(WX0, WX1)).resize((int(WW * SX), int(VH * SY)), Image.NEAREST),
                (int(round(ox)), H - int(VH * SY)))
    shots = [n for n in (shots or MOCK_SHOTS) if n in full]
    tiles = []
    for n in shots:
        scr = world.copy()
        img = widen(full[n])
        spr = Image.fromarray(img).resize((int(WW * SX), int(VH * SY)), Image.NEAREST)
        scr.paste(spr, (int(round(ox)), H - int(VH * SY)), spr)
        sb = assets.graphic('STBAR')[0]
        sbi = np.array(sb)
        face = assets.graphic('STFST01')[0]
        sbi[1:1 + face.shape[0], 143:143 + face.shape[1]][face[..., 3] > 0] = face[face[..., 3] > 0]
        for k, d in enumerate('100'):
            g = assets.graphic('STTNUM' + d)[0]
            x = 90 - (3 - k) * 13
            sbi[3:3 + g.shape[0], x:x + g.shape[1]][g[..., 3] > 0] = g[g[..., 3] > 0]
        sw, sh = int(320 * SX * 0.85), int(32 * SY * 0.85)
        sbim = Image.fromarray(sbi).resize((sw, sh), Image.NEAREST)
        scr.paste(sbim, ((W - sw) // 2, H - sh), sbim)
        d = ImageDraw.Draw(scr)
        d.line((W // 2 - 12, H // 2, W // 2 + 12, H // 2), fill=(0, 255, 0), width=3)
        d.line((W // 2, H // 2 - 12, W // 2, H // 2 + 12), fill=(0, 255, 0), width=3)
        for gx in ((W - VW * SX) / 2, (W + VW * SX) / 2):           # the 4:3 view's edges (a guide, not in game)
            for yy in range(0, 40, 4):
                d.point((int(gx), yy), fill=(255, 255, 255))
        d.rectangle((0, 0, 330, 40), fill=(0, 0, 0))
        d.text((10, 12), '%s0 in game (%dx%d%s)' % (n, W, H, ', 21:9' if W > 1920 else ''), fill=(255, 255, 0))
        tiles.append(scr)
    cols = 2
    out = Image.new('RGB', (W * cols, H * ((len(tiles) + cols - 1) // cols)))
    for i, t in enumerate(tiles):
        out.paste(t, ((i % cols) * W, (i // cols) * H))
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    out.save(path)
    print('ingame', path, out.size)


REF = {'ZIMP': 'PUNGB0', 'ZIMF': 'PISGA0', 'ZDMN': 'SHTGA0', 'ZSKL': 'CHGGA0'}


def preview(full, path, only=None):
    """review sheet: each frame over the Freedoom view at 1x and 3x, beside a Freedoom weapon at 3x placed the same
    way (PUNGB for the claw, PISGA for the fireball, SHTGA for the worm, CHGGA for the deadflare)"""
    bg = doom_bg(WX0, WX1)
    names = [n for n in full if only is None or n.startswith(only)]
    gap = 8
    W = WW + gap + WW * 3 + gap + WW * 3
    H = len(names) * (VH * 3 + gap)
    sheet = Image.new('RGB', (W, H), (20, 20, 24))
    dr = ImageDraw.Draw(sheet)
    for i, n in enumerate(names):
        y = i * (VH * 3 + gap)
        one = Image.fromarray(composite(bg, widen(full[n])))
        sheet.paste(one, (0, y))
        sheet.paste(one.resize((WW * 3, VH * 3), Image.NEAREST), (WW + gap, y))
        guides(dr, WW + gap, y, 3)
        ref = REF[n[:4]]
        sheet.paste(Image.fromarray(composite(bg, ref_frame(ref, wide=True))).resize((WW * 3, VH * 3), Image.NEAREST),
                    (WW + gap + WW * 3 + gap, y))
        dr.text((4, y + VH + 6), n + '0  1x / 3x', fill=(255, 255, 0))
        dr.text((WW + gap + WW * 3 + gap + 6, y + 6), ref + ' (Freedoom)', fill=(255, 255, 0))
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    sheet.save(path)
    print('preview', path, sheet.size)


if __name__ == '__main__':
    main()
