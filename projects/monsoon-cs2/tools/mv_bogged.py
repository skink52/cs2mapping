"""mg_monsoon: a truck bogged down to its hubs (playtest 10: "truck in dirt ... looks like a design choice but it's too stuck - looks unnatural, too deep in dirt").

    solve(ground, wheels, under, x, y, yaw, ...) -> the pose nearest the wish in which every wheel stands SINK u deep in the mud and nothing of the body does
    place(W, logical, x, y, yaw, ...)            -> puts the vehicle there (pitched and rolled with the ground), mud thrown up behind its rear wheels; (x, y, yaw) or None

The cause: World.park asked only for four level footprint CORNERS. By the bridge they lie on the two rims of a 45-u dip, 47 / 39 / 33 / 45 u up, and the truck was set
flat on the dip's floor with its bonnet and its tail in both banks. The wheels are mv_m35_wheels.WHEELS. AI-generated (Claude) for skink52.
"""
import math
import numpy as np
import layout as L

SINK = (5.0, 17.0)            # how deep the tyres may stand in the mud (their radius is 21: the hubs stay out)
WANT = 11.0
LIMIT = (15.0, 9.0)           # pitch, roll
# the M35's underside in its own frame: (x, half width, height)
UNDER = [(x, hw, z) for x, z in ((-134, 20.0), (-110, 24.0), (-58, 12.0), (-10, 3.0), (20, 3.0), (50, 3.0), (75, 9.0), (128, 16.0), (139, 18.0)) for hw in (0.0, 25.0, 50.0)]


def _frame(yaw, a, b):
    """model axes in the world for a slope a along the nose and b along the left side"""
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)); X = np.array([c, s, a]); X /= np.linalg.norm(X); Y = np.array([-s, c, b]); Y -= X * (Y @ X); Y /= np.linalg.norm(Y)
    return np.stack([X, Y, np.cross(X, Y)], 1)


def angles(M):
    """rotation matrix (columns: the model's axes) -> CS2 (pitch, yaw, roll)"""
    return -math.degrees(math.asin(max(-1.0, min(1.0, M[2, 0])))), math.degrees(math.atan2(M[1, 0], M[0, 0])), math.degrees(math.atan2(M[2, 1], M[2, 2]))


def solve(ground, wheels, x, y, yaw, search=160.0, step=20.0, ok=None, under=UNDER, turn=180.0):
    Wh = np.array(wheels, float); Un = np.array([(u[0], s * u[1], u[2]) for u in under for s in (-1, 1)], float); n = int(search / step); best = None
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            d = math.hypot(i, j) * step
            if d > search: continue
            for dy in np.arange(0.0, turn + 0.1, 15.0):
                for sg in ((1.0,) if dy in (0.0, 180.0) else (1.0, -1.0)):
                    yw = yaw + sg * dy; cost = d / 100.0 + dy / 120.0
                    if best is not None and cost >= best[0]: continue
                    a = b = 0.0
                    for _ in range(3):
                        M = _frame(yw, a, b); P = Wh @ M.T; g = ground(x + i * step + P[:, 0], y + j * step + P[:, 1]); q = np.c_[Wh[:, 0], Wh[:, 1], np.ones(len(Wh))]; a, b, _c = np.linalg.lstsq(q, g, rcond=None)[0]
                    M = _frame(yw, a, b); P = Wh @ M.T; g = ground(x + i * step + P[:, 0], y + j * step + P[:, 1]); oz = float((g - P[:, 2]).mean()) - WANT; sink = g - P[:, 2] - oz; oz += max(0.0, float(sink.max()) - SINK[1]); sink = g - P[:, 2] - oz
                    pi, _y, ro = angles(M)
                    if sink.min() < SINK[0] or sink.max() > SINK[1] + 0.1 or abs(pi) > LIMIT[0] or abs(ro) > LIMIT[1]: continue
                    U = Un @ M.T; gap = U[:, 2] + oz - ground(x + i * step + U[:, 0], y + j * step + U[:, 1])
                    if gap.min() < -1.0: continue
                    if ok is not None and not ok(x + i * step, y + j * step, yw): continue
                    best = (cost, x + i * step, y + j * step, oz, pi, yw % 360.0, ro, sink.round(1).tolist(), round(float(gap.min()), 1), P)
    return best


def place(W, logical, x, y, yaw, search=160.0, clear=8.0):
    import mv_models as M, mv_m35_wheels as MW, mv_spoil
    m = M.static(logical)
    if m is None or not m.endswith('/m35.vmdl'): return None
    r = solve(lambda a, b: L.height(np.asarray(a, float), np.asarray(b, float)), MW.WHEELS, x, y, yaw, search, ok=lambda a, b, yw: not W.taken(m, a, b, yw, clear))
    if r is None: W.big_skips.append('%s: no dip within %.0f of (%.0f, %.0f) its wheels can be stuck in' % (logical, search, x, y)); return None
    _, px, py, pz, pi, yw, ro, sink, gap, P = r
    if W.sprop(logical, px, py, pz, yw, pitch=pi, roll=ro, tag='slope') is None: return None
    a = math.radians(yw); rx, ry = -math.cos(a), -math.sin(a)
    for k, q in enumerate(P[4:6]):                       # what the spinning rear wheels threw out behind them: a low heap each, walkable
        hx, hy = px + q[0] + rx * 34.0, py + q[1] + ry * 34.0; mv_spoil.heap(W, hx, hy, yw + 100.0, yw + 260.0, 24.0, 9.0, 22.0, 16.0, 9311 + k, grass=0.15)
    print('  %s bogged down at (%.0f, %.0f, %.0f), yaw %.0f pitch %.1f roll %.1f: wheels %s u in the mud, body %.0f u over the ground at least' % (logical, px, py, pz, yw, pi, ro, sink, gap))
    return px, py, yw
