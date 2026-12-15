"""The deadflare's dash fire (ZSKL C): looking out from inside the charging skull, its FIRE streams back past the view.

The fire is the same FIRE as in ZSKL A and B (parts.flame_field textures, parts.fire_ramp colours), so the three frames
read as one creature: flames rising (A), flaring (B), blown back by the charge (C).
- side_streams(): a mass of fire down each side of the view, rooted on the screen's side edge (the white-hot roots
  are the near flames, just beside the eye) and running in along rays from the vanishing point, so every tongue is a
  motion streak: long, striated along its length, licking in and burning out to dark red tips. Deepest at the
  middle-low sides, tapering out toward the top corners (the top and the middle stay clear; no ring round the view).
- crown_blowback(): the orb's own flames from A / B, flattened and swept outward over its shoulders by the
  headwind, merging into the side streams at the lower corners.
Only fire connected to its own roots (or to the orb and legs) is kept, at 6x and again at the 1x Doom pixel as
run.py will see it: no loose fragments. Deterministic: fixed seeds only.
"""
import numpy as np
from scipy import ndimage
from engine import sstep, fbm
import parts as P

CX, CY = 160.0, 104.0          # the vanishing point the streaks run out from (a touch below the view centre)


def _oval1x(h, w):
    yy, xx = np.mgrid[0:h, 0:w]
    return np.hypot((xx + 0.5 - 160) / 157.0, (yy + 0.5 - 100) / 175.0) < 1


def _keep_connected(cv, mask, root, minpx=200):
    """drop fire not connected to root (or to what is already drawn), at 6x and at the 1x Doom pixel (a pixel is
    opaque when half covered, oval clip and side columns applied): a thin neck connected at 6x can vanish at 1x"""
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
    clip = _oval1x(h, w)
    clip[:, :3] = False
    clip[:, w - 3:] = False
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


def _view_edge(dx, dy):
    """distance from (CX, CY) along the ray (dx, dy) to where the view ends: the oval clip of run.py
    (x / 157, y / 175 about 160, 100) or the screen's top / bottom"""
    r = np.maximum(np.hypot(dx, dy), 1e-6)
    ux, uy = dx / r, dy / r
    # oval: ((CX - 160 + t ux) / 157)^2 + ((CY - 100 + t uy) / 175)^2 = 1
    ox, oy = CX - 160.0, CY - 100.0
    A = (ux / 157.0) ** 2 + (uy / 175.0) ** 2
    B = 2 * (ox * ux / 157.0 ** 2 + oy * uy / 175.0 ** 2)
    C = (ox / 157.0) ** 2 + (oy / 175.0) ** 2 - 1
    t_ov = (-B + np.sqrt(B * B - 4 * A * C)) / (2 * A)
    t_scr = np.where(uy < 0, CY / np.maximum(-uy, 1e-6), (200.0 - CY) / np.maximum(uy, 1e-6))
    return np.minimum(t_ov, t_scr)


def side_streams(cv, seed, z=-20.0, hot=1.0, reach=1.0, cell=6.0):
    """the fire streaming past the view down both sides. A root line runs a ragged 3-13 px inside the view edge;
    from it the long tongues lick in toward (CX, CY) along rays (motion streaks: white-yellow at the root, orange
    bodies, dark red tips), and a short torn fringe trails outward, burning out before the edge, so the fire has
    its own flame silhouette on the outside too and never stops on the frame's straight cut (in widescreen the
    320 x 200 frame's edge is not the screen's edge) or traces the oval clip"""
    win = cv.window(0, 0, 320, 200)
    sl, X, Y = win
    dx, dy = X - CX, Y - CY
    adx = np.maximum(np.abs(dx), 1e-3)
    ang = np.arctan2(dy, adx)                                     # 0 straight out sideways, + down
    r = np.hypot(dx, dy)
    redge = _view_edge(dx, dy)
    # each side its own fire: offset the across-coordinate (right side) so the two are not mirror images
    U = ang * 170.0 + np.where(dx < 0, 0.0, 300.0)
    inset = (4.0 + 22.0 * np.clip(0.5 + 1.1 * fbm(U / 15.0, 4.0 + 0.0 * U, seed + 21, 2), 0, 1) ** 1.3
             + 4.0 * np.clip(0.5 + 0.7 * fbm(U / 5.0, 6.0 + 0.0 * U, seed + 23, 2), 0, 1))
    e = redge - r - inset                                         # in from the root line, along the ray (px)
    # depth of the fire by angle: deepest a little below the horizon, tapering out toward the top corners, held up
    # toward the bottom (behind the legs and the orb's shoulders); surges along the side so no two stretches match
    left = dx < 0                                                # the two sides are not mirror images
    prof = (sstep(np.where(left, -0.48, -0.56), np.where(left, -0.18, -0.26), ang)
            * (0.6 + 0.4 * sstep(-0.25, 0.08, ang)) * (1.0 - 0.3 * sstep(0.25, 0.5, ang)))
    surge = 0.3 + 0.95 * sstep(-0.35, 0.35, fbm(U / 22.0, 7.0 + 0.0 * U, seed + 3, 2))   # bursts, with lulls
    surge = np.maximum(surge, 0.8 * sstep(0.0, 0.3, ang))     # no lulls low down: one mass up from the shoulders
    # tongue by tongue lengths: some licks reach far in, their neighbours burn out near the root (depth, not a comb)
    lick = 0.55 + 0.75 * np.clip(0.5 + 0.7 * fbm(U / 7.5, 1.0 + 0.0 * U, seed + 9, 2), 0, 1) ** 1.6
    lick = np.maximum(lick, 0.95 * sstep(0.02, 0.3, ang))     # low down a full mass, merging with the shoulders
    L = np.maximum(36.0 * reach * prof * surge * lick * (1.0 + 0.25 * sstep(0.0, 0.3, ang)), 1e-3)
    I_in = P.flame_field(U, -r * 0.55, e / L, seed, cell, lean=0.0)
    # the outward fringe: short ragged licks trailing back toward the edge (finer cells, their own noise)
    Lo = np.maximum(inset * 0.5 * np.minimum(prof * surge * 2.5, 1.0), 1e-3)
    I_out = P.flame_field(U, r * 0.8, -e / Lo, seed + 77, cell * 0.55, lean=0.0)
    I = np.where(e >= 0, I_in, I_out)
    # striations along the rays (speed): fine streaks stretched along the tongues, strongest in the bodies
    stri = fbm(U / 1.6, r / 30.0, seed + 5, 2)
    v = e / L
    I = I + 0.07 * stri * sstep(0.0, 0.4, v) * sstep(1.2, 0.6, v)
    # root heat varies along the side: white-hot patches and deeper gold stretches, no even glow band
    heat = 0.95 + 0.24 * fbm(U / 22.0, 3.0 + 0.0 * U, seed + 7, 2)
    # in the lulls the fire goes out altogether (no thin ribbon of root left running up the side): each burst is a
    # clump of tongues with its own root, the root band thinning and burning out at the burst's ends
    pres = sstep(0.12, 0.42, prof * surge)
    I = I * heat * hot * (0.55 + 0.45 * pres) * (pres > 0.02) * (r < redge - 1.0)
    I = I - 0.5 * (1 - pres) * sstep(-0.2, 0.0, -np.abs(e) / 6.0)
    root = (np.abs(e) < 3.0) & (pres > 0.5)
    return _put(cv, win, I, root, z)


def crown_blowback(cv, c, R, seed, z=-10.0, hot=1.0, h0=10.0, h1=32.0, lean=1.3, cell=4.5):
    """the orb's flames of A / B, flattened by the headwind and swept outward over the shoulders"""
    win = cv.window(0, 0, 320, 200)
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
