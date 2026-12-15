"""The deadflare's FIRE (ZSKL A, B, C), all drawn on the wide canvas (x -120..440, frames.is_wide), no oval.

The fire is one FIRE throughout (parts.flame_field textures, parts.fire_ramp colours), so the three frames read as
one creature: flames rising (A), flaring (B), blown back by the charge (C). Every flame is rooted off screen (below
the screen bottom, beyond the canvas sides, which are the 21:9 screen edges) or on the orb, so nothing starts from
nowhere: on 16:9 the bodies of the flames cross the screen edges, on 21:9 their hot roots do.
- rising_fire() (A, B): tongues rising behind the orb's outline and, beside it, from below the screen bottom all the
  way out past both canvas sides, heights surging in clumps; A low licks that burn out before the idle line (y 122),
  B the flare, much higher at the sides.
- side_streams() (C): fire streaming in from beyond both sides along rays from the vanishing point (motion streaks:
  white-yellow roots off screen, orange bodies, dark red tips), deepest at the middle-low sides, tapering through the
  top corners, in bursts with lulls where the wall shows through; the tips burn out before a clear disc round the
  crosshair (rclear), so the middle stays clear (about 35% of a 16:9 screen covered).
- crown_blowback() (C): the orb's own flames, flattened and swept outward over its shoulders by the headwind,
  merging into the side streams at the lower corners.
Only fire connected to its own roots (or to the orb and legs) is kept, at 6x and again at the 1x Doom pixel as
run.py will see it: no loose fragments. Deterministic: fixed seeds only.
16 Dec 2026: relaid out for the wide contract (was clipped to an oval inside the 4:3 view).
"""
import numpy as np
from scipy import ndimage
from engine import sstep, fbm
import parts as P

CX, CY = 160.0, 104.0          # the vanishing point the streaks run out from (a touch below the view centre)


def _clip1x(cv, h, w):
    """the 1x pixels run.py keeps: the whole wide canvas; on a narrow canvas all but 3 columns at each side"""
    clip = np.ones((h, w), bool)
    if not cv.wide:
        clip[:, :3] = False
        clip[:, w - 3:] = False
    return clip


def _keep_connected(cv, mask, root, minpx=200):
    """drop fire not connected to root (or to what is already drawn), at 6x and at the 1x Doom pixel (a pixel is
    opaque when half covered, run.py's canvas rules applied): a thin neck connected at 6x can vanish at 1x"""
    lab, n = ndimage.label(mask)
    if n:
        keep = np.zeros(n + 1, bool)
        keep[np.unique(lab[mask & (root | cv.cover)])] = True
        keep[0] = False
        mask = keep[lab]
    S = cv.S
    H, W = mask.shape
    h, w = H // S, W // S
    cov = lambda m: m.reshape(h, S, w, S).mean((1, 3)) >= 0.5
    clip = _clip1x(cv, h, w)
    A = cov(mask | cv.cover) & clip
    seeds = (cov(mask & root) | cov(cv.cover)) & A
    lab, n = ndimage.label(A, np.ones((3, 3)))
    if not n:
        return mask
    keep = np.zeros(n + 1, bool)
    keep[np.unique(lab[seeds])] = True
    # small clumps on their own (not touching the orb or legs) read as confetti even when rooted: drop them too
    size = np.bincount(lab.ravel(), minlength=n + 1)
    body = np.zeros(n + 1, bool)
    body[np.unique(lab[cov(cv.cover) & A])] = True
    keep &= body | (size >= minpx)
    keep[0] = False
    good = keep[lab] | ~A
    return mask & np.repeat(np.repeat(good, S, 0), S, 1)


def _put(cv, win, I, root, z, thr=0.32):
    """B's put_fire, with the connectivity pass"""
    mask = _keep_connected(cv, I > thr, root)
    col = P.fire_ramp(np.clip((I - thr) / 0.75, 0, 1) ** 0.9)
    cv.put(win, mask, z + 2.0 * np.clip(I, 0, 1), col, emis=col, emit=1.0)
    return mask


def _view_edge(cv, dx, dy):
    """distance from (CX, CY) along the ray (dx, dy) to where the frame ends: the canvas' left / right edge (cv.x0,
    cv.x1: the 21:9 screen edge on the wide canvas) or the screen's top / bottom"""
    r = np.maximum(np.hypot(dx, dy), 1e-6)
    ux, uy = dx / r, dy / r
    t_x = np.where(ux < 0, (CX - cv.x0) / np.maximum(-ux, 1e-6), (cv.x1 - CX) / np.maximum(ux, 1e-6))
    t_y = np.where(uy < 0, CY / np.maximum(-uy, 1e-6), (200.0 - CY) / np.maximum(uy, 1e-6))
    return np.minimum(t_x, t_y)


def side_streams(cv, seed, z=-20.0, hot=1.0, reach=1.0, cell=6.0, over=10.0, Lb=215.0, rclear=128.0):
    """the fire streaming past the view down both sides. The root line runs `over` px beyond the canvas edge (off
    every screen, 21:9 included); from it the long tongues lick in toward (CX, CY) along rays (motion streaks:
    white-yellow at the root, orange bodies, dark red tips), so every flame on screen is the body or tip of a tongue
    rooted off screen: on 21:9 the hot roots pour in at the screen sides, on 16:9 the orange bodies cross its edges.
    Deepest at the middle-low sides, tapering out toward the top corners; the top middle and the centre stay clear"""
    win = cv.window(cv.x0, 0, cv.x1, 200)
    sl, X, Y = win
    dx, dy = X - CX, Y - CY
    adx = np.maximum(np.abs(dx), 1e-3)
    ang = np.arctan2(dy, adx)                                     # 0 straight out sideways, + down
    r = np.hypot(dx, dy)
    redge = _view_edge(cv, dx, dy)
    left = dx < 0                                                # the two sides are not mirror images
    U = ang * 170.0 + np.where(left, 0.0, 300.0)
    e = redge + over - r                                          # in from the (off-screen) root line, along the ray
    # depth by angle: none toward the top middle, rising through the top corners, full down the sides and held up
    # at the bottom corners (behind the legs and the orb's shoulders)
    prof = (sstep(np.where(left, -0.55, -0.52), np.where(left, -0.22, -0.24), ang)
            * (0.78 + 0.22 * sstep(-0.3, 0.05, ang)))
    surge = 0.22 + 0.9 * sstep(-0.25, 0.4, fbm(U / 20.0, 7.0 + 0.0 * U, seed + 3, 2))   # bursts, with lulls
    surge = np.maximum(surge, 0.9 * sstep(0.12, 0.42, ang))   # no lulls low down: one mass up from the shoulders
    # tongue by tongue lengths: some licks reach far in, their neighbours burn out sooner (depth, not a comb)
    lick = 0.5 + 0.75 * np.clip(0.5 + 0.7 * fbm(U / 7.5, 1.0 + 0.0 * U, seed + 9, 2), 0, 1) ** 1.4
    L = Lb * reach * prof * surge * lick
    # the tips never reach the centre: they burn out (v ~ 1.1) before a clear disc round the crosshair
    L = np.minimum(L, 0.62 * redge * (0.6 + 0.4 * lick))
    L = np.maximum(np.minimum(L, (redge + over - rclear) / 1.1), 1e-3)
    v = e / L
    I = P.flame_field(U, -r * 0.55, v, seed, cell, lean=0.0)
    # striations along the rays (speed): fine streaks stretched along the tongues, strongest in the bodies
    stri = fbm(U / 1.6, r / 30.0, seed + 5, 2)
    I = I + 0.07 * stri * sstep(0.0, 0.4, v) * sstep(1.2, 0.6, v)
    # root heat varies along the side: white-hot patches and deeper gold stretches, no even glow band
    heat = 0.95 + 0.24 * fbm(U / 22.0, 3.0 + 0.0 * U, seed + 7, 2)
    pres = sstep(0.06, 0.3, prof * surge)
    I = I * heat * hot * (0.6 + 0.4 * pres) * (pres > 0.02)
    # the roots (on 21:9 they fill the screen sides) are not a flat white-hot wall: streaks of gold and orange run
    # along the rays through them, white only in the hottest cores; they stay well above the cut, so no holes
    rs = 0.5 + 0.5 * np.clip(fbm(U / 2.4, r / 26.0, seed + 11, 3) * 1.4, -1, 1)
    cool = I - sstep(0.55, 0.05, v) * (0.05 + 0.3 * rs)
    I = np.where(I > 0.32, np.maximum(cool, np.minimum(I, 0.62 + 0.2 * (1.0 - rs))), I)   # never hotter
    # no hair-thin strands in the tips: fire thinner than about two Doom px out where the tongues burn out is cut
    m = I > 0.32
    S = cv.S
    thin = m & ~ndimage.binary_opening(m, np.ones((2 * S - 1, 2 * S - 1), bool)) & (v > 0.5)
    I = np.where(thin, 0.0, I)
    root = (r > redge - 3.0) & (pres > 0.3)                       # fire crossing the canvas edge is rooted
    return _put(cv, win, I, root, z)


def rising_fire(cv, c, R, seed, z=-20.0, hot=1.0, h_orb=16.0, h_side=55.0, var=0.45, cell=4.5, idle=False):
    """the deadflare's own FIRE (ZSKL A / B) rising round the orb: over the orb the flames root just inside its
    outline; beside it they root below the screen bottom, all the way out past the canvas sides, so every flame comes
    up from off screen. Heights surge in clumps along the row. idle: the tips burn out before the idle line (y 122)"""
    win = cv.window(cv.x0, 0, cv.x1, 200)
    sl, X, Y = win
    cx, cy = c
    dxo = np.abs(X - cx)
    otop = np.where(dxo < R, cy - np.sqrt(np.maximum(R * R - dxo ** 2, 0)), 1e9)
    base = np.minimum(otop + 10.0, 210.0)
    side = sstep(18, 95, dxo)
    U = X + np.where(X < cx, 0.0, 211.0)                        # the two sides are not mirror images
    surge = 1.0 + var * np.clip(fbm(U / 30.0, 3.0 + 0.0 * U, seed + 3, 3) * 1.6, -1, 1)
    H = np.maximum((h_orb + (h_side - h_orb) * side) * surge, 1e-3)
    v = (base - Y) / H
    I = P.flame_field(U, -Y, v, seed, cell, lean=0.0) * hot * (0.55 + 0.6 * side)
    if idle:
        I = I - 0.7 * sstep(142.0, 123.0, Y)                    # tongues burn out below the idle line, not cut
    root = (Y > 196.0) | ((otop < 1e8) & (v < 0.08) & (v > -0.6))
    return _put(cv, win, I, root, z)


def crown_blowback(cv, c, R, seed, z=-10.0, hot=1.0, h0=10.0, h1=32.0, lean=1.3, cell=4.5):
    """the orb's flames of A / B, flattened by the headwind and swept outward over the shoulders"""
    win = cv.window(cv.x0, 0, cv.x1, 200)
    sl, X, Y = win
    cx, cy = c
    top = cy - np.sqrt(np.maximum(R * R - (X - cx) ** 2, 0))
    top = np.where(np.abs(X - cx) < R, top, 200 + (np.abs(X - cx) - R) * 0.3)
    side = sstep(30, 104, np.abs(X - cx))
    H = h0 + (h1 - h0) * side
    v = (top + 8 - Y) / np.maximum(H, 1e-3)
    sgn = np.where(X < cx, -1.0, 1.0)
    # lean: the tongues bend outward with height (sheared sideways), the shear growing toward the shoulders
    I = P.flame_field(X - sgn * lean * np.clip(v, 0, 2) ** 1.4 * (6.0 + 14.0 * side), -Y, v, seed, cell, lean=0.0)
    I = I * hot * (0.7 + 0.45 * side) * sstep(R + 30.0, R + 12.0, np.abs(X - cx))
    root = (v < 0.05) & (v > -0.6)
    return _put(cv, win, I, root, z)
