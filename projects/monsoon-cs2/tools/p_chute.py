"""The helicopter passengers' parachute (src/33_chute.js moves it, mv_entities.py parks ten as mv_chute_1..10): one prop,
`chute_canopy`, a dynamic model with no collision. CS2 ships only a texture of its old Danger Zone parachute, no model
(pak01: materials/models/props_survival/parachute only), so it is ours: a round US T-10 / Soviet D-5 style canopy, olive nylon.

Origin: between the jumper's shoulders, where the risers meet (CONFIG.CHUTE.UP over his feet); +z up. True shape, not true size: a
real 35 ft canopy hangs 9 m over the man and is 7.6 m wide (360 u / 300 u); here 214 u and 236 u, so that it stays in his own view
and clears the helicopter sooner (CONFIG.CHUTE.OPEN_DROP = the height here).

usage: build_all_props.py p_chute chute_canopy        (env MV_OUT = the addon content folder)
"""
import numpy as np
import geo
import mv_geo as MG
import shaders as S
from noise import fbm, smoothstep

GORES = 20
R_HEM, Z_HEM, H_DOME = 118.0, 214.0, 86.0         # widest radius, height of the hem over the shoulders, the dome over it
CONN = [(sx * 6.0, sy * 9.0, 34.0) for sx in (1, -1) for sy in (1, -1)]      # the four connector links at the risers' ends


def _canopy(rings, per_gore, part):
    """grid (around, up): scalloped between the lines (each gore bellies out, the seams are drawn in), the skirt turned a little inwards, a vent on top"""
    n = GORES * per_gore
    ph = np.linspace(0, 2 * np.pi, n + 1)
    th = np.radians(np.linspace(103.0, 3.5, rings + 1))
    PH, TH = np.meshgrid(ph, th, indexing='ij')
    belly = np.sqrt(np.abs(np.sin(PH * GORES / 2.0)))                       # 0 on a seam, 1 in the middle of a gore
    w = np.sin(TH) ** 1.5
    r = R_HEM * np.sin(TH) * (0.945 + 0.055 * belly * w)
    z = Z_HEM + H_DOME * np.cos(TH) + 5.0 * belly * w * np.clip(np.cos(TH) + 0.35, 0, 1)
    z = z - 5.0 * (1 - belly) * np.clip((TH - np.radians(80)) / np.radians(23), 0, 1)      # the hem hangs lower at the lines
    r = r * (1 + 0.02 * np.sin(3 * PH + 0.6) + 0.012 * np.sin(5 * PH))      # not a perfect circle
    return np.stack([r * np.cos(PH), r * np.sin(PH), z], -1), ph


def _gores(P, per, part, flip):
    """one surface per gore (a crease at every line); all even gores share one chart and all odd ones another, so that the atlas spends its texels ten
    times over (one chart for the whole canopy came out at 1.8 px/u). The shader answers in the frame of the first pair of gores"""
    m = geo.Mesh()
    for k in range(GORES):
        s = geo.surface(P[k * per:(k + 1) * per + 1], 'nylon', part, flip=flip)
        if k < 2: m.add(s); T = (T, s.T) if k else s.T; continue
        nv = len(m.V); m.V = np.vstack([m.V, s.V]); m.N = np.vstack([m.N, s.N]); m.T = np.vstack([m.T, T[k % 2]])
        m.F = np.vstack([m.F, s.F + nv]); m.FC = np.concatenate([m.FC, np.full(len(s.F), k % 2)]); m.FP = np.concatenate([m.FP, np.full(len(s.F), k % 2)])
    return m


def chute_canopy(lod=0):
    rings, per = ((11, 4), (6, 2), (4, 1))[lod]
    m = geo.Mesh()
    out, inn = geo.frame(seed=11, inner=0.0), geo.frame(seed=11, inner=1.0)
    P, ph = _canopy(rings, per, out)
    m.add(_gores(P, per, out, False)); m.add(_gores(P * [0.994, 0.994, 1.0] - [0, 0, 0.7], per, inn, True))      # (0.7 u inside: two faces in one place flicker)
    lp = geo.frame(seed=12)
    for sx, sy, z in CONN:                                                    # the risers: webbing from the shoulders to the links
        m.add(geo.tube([(sx * 0.7, sy * 0.75, 0.0), (sx * 0.95, sy, z * 0.55), (sx, sy, z)], [1.1, 1.0, 0.9], sides=4 if lod == 0 else 3, mat='webbing', part=lp, caps=False))
    if lod < 2:                                                               # the suspension lines, seam to link
        for k in range(GORES):
            a = 2 * np.pi * k / GORES; hem = P[k * per, 0]
            c = CONN[(0 if np.cos(a) >= 0 else 2) + (0 if np.sin(a) >= 0 else 1)]
            m.add(geo.tube([np.array(c), hem], [0.30, 0.42] if lod == 0 else [0.45, 0.6], sides=3, mat='line', part=lp, caps=False))
    return m


def nylon(ctx):
    """ripstop nylon: seams with their tapes along the lines, cross seams between the panels, the skirt band; the inside lit through by the sky"""
    P = ctx.P
    inner = np.array([p.get('inner', 0.0) for p in ctx.parts], np.float32)[ctx.part]
    ang = (np.arctan2(P[:, 1], P[:, 0]) / (2 * np.pi)) % 1.0 * GORES
    rad = np.hypot(P[:, 0], P[:, 1])
    # (a texel on the canopy's last line belongs to either side of it: the chart's own coordinate says to which gore)
    ang = ang % 2.0; a2 = ang * 2 * np.pi / GORES; P = np.stack([rad * np.cos(a2), rad * np.sin(a2), P[:, 2]], 1)
    fr = np.abs(ang - np.round(ang))
    seam = smoothstep(1.9, 1.1, fr * 2 * np.pi / GORES * rad)                 # a tape of about 3 u, the same width all the way up
    zz = (P[:, 2] - Z_HEM) / H_DOME
    k = np.floor(ang).astype(np.int64) % 2
    bias = zz * 5.0 + 0.42 * (ang - np.floor(ang) - 0.5) * np.where(k % 2 == 0, 1, -1)      # the panels are cut on the bias, mirrored gore by gore
    cross = smoothstep(0.035, 0.012, np.abs(bias - np.round(bias))) * (zz < 0.97)
    hem = smoothstep(-0.10, -0.16, zz)
    panel = np.sin((k * 7 + np.round(bias) * 13) * 1.7) * 0.5 + 0.5
    n = fbm(P[:, 0] * 0.03, P[:, 1] * 0.03, P[:, 2] * 0.03, 4, seed=311)
    fine = fbm(P[:, 0] * 0.25, P[:, 1] * 0.25, P[:, 2] * 0.25, 3, seed=312)
    top, low = S._c(0.245, 0.262, 0.150), S._c(0.400, 0.415, 0.235)
    col = np.where(inner[:, None] > 0.5, low, top) * (0.93 + 0.10 * panel[:, None] + 0.10 * n[:, None] + 0.05 * fine[:, None])
    dark = np.clip(seam * 0.42 + cross * 0.22 + hem * 0.30, 0, 0.55)
    col = col * (1 - dark[:, None])
    crease = np.sin(ang * 2 * np.pi * 3) * smoothstep(0.55, -0.15, zz) * 0.10 * (1 - seam)      # drawn-in folds towards the hem
    h = 0.30 * seam + 0.12 * cross + 0.22 * hem + crease + 0.05 * fine
    return dict(color=np.clip(col, 0, 1), rough=np.clip(0.62 + 0.10 * fine + 0.1 * seam, 0.4, 0.9), height=h, ao=np.where(inner > 0.5, 0.86, 1.0).astype(np.float32))


def specs():
    flat = lambda c, r: (lambda ctx: dict(color=np.full((ctx.n, 3), 1.0, np.float32) * S._c(*c), rough=np.full(ctx.n, r, np.float32), ao=np.ones(ctx.n, np.float32)))
    return {'chute_canopy': lambda: dict(lods=[chute_canopy(k) for k in range(3)], size=1024, atlas_max=1024, metal=False, surface='default', dynamic=True, hulls=[], stock={},
                                         shaders={'nylon': nylon, 'webbing': flat((0.30, 0.31, 0.20), 0.85), 'line': flat((0.52, 0.52, 0.42), 0.8)}, lod_thresholds=[0.0, 14.0, 40.0], normal_strength=0.8)}
