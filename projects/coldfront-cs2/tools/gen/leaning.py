"""AI-generated (Claude) for skink52. How a stock tool leans on a wall: its foot stands out from the wall, its upper end touches it, the lowest point is on the ground.
The stock models stand bolt upright on their own origin and none of them is even (the handle of the snow shovel is 7 u behind its blade, the bristles of the broom are skew), so a tool set by its origin stands free or sinks in.
POINTS are the outermost points of the real meshes, measured 28 Dec 2026. BACK = the side of the model that goes to the wall: (x, y)."""
import math
import numpy as np

POINTS = {
    'broom': ((1.7, -1.1, 67.9), (.9, -.3, 67.9), (1.7, .6, 67.9), (2.6, -.3, 67.9), (2.7, 1.6, .4), (-3.0, 1.6, .7), (-3.4, -1.6, .5), (2.7, -5.6, .3), (-2.9, -7.4, .8), (1.8, -8.8, .9), (-1.4, -10.4, 1.7), (0, -11.6, 2.3), (0, 6.0, 1.8), (1.5, 4.1, .9), (3.0, -1.7, .2), (.2, -2.4, 20.0)),
    'shovel': ((-.8, 0, 76.2), (0, -.8, 76.2), (.8, 0, 76.2), (0, .8, 76.2), (1.6, 3.7, 3.1), (1.6, 3.2, 2.4), (1.6, -3.2, 2.4), (1.6, -3.7, 3.1), (1.8, 0, 0), (-.8, 4.8, 14.0), (-.8, -4.8, 14.0), (-.8, 0, 20.0)),
    'snow': ((3.3, 6.6, 65.2), (0, 7.7, 64.4), (-3.3, 6.6, 65.2), (3.3, 7.2, 64.5), (-3.3, 7.2, 64.5), (-10.9, -4.7, -.2), (10.9, -4.7, -.2), (-10.9, 5.6, 9.3), (10.9, 5.6, 9.3), (10.9, 7.3, 14.0), (-10.9, 7.3, 14.0), (0, 7.3, 24.0)),
    'ladder': ((-9.1, -2.4, 78.1), (9.1, -2.4, 78.1), (-9.1, 4.8, 78.1), (9.1, 4.8, 78.1), (12.8, 3.4, .1), (-12.8, 3.4, .1), (12.8, -3.0, 2.1), (-12.8, -3.0, 2.1), (12.6, -3.2, 2.2), (-12.6, -3.2, 2.2), (10.5, -2.2, 34.0), (-10.5, -2.2, 34.0))}
BACK = {'broom': (-1, 0), 'shovel': (-1, 0), 'snow': (0, 1), 'ladder': (0, -1)}


def turn(pitch, roll): p, q = math.radians(pitch), math.radians(roll); return np.array(((math.cos(p), 0, math.sin(p)), (0, 1, 0), (-math.sin(p), 0, math.cos(p)))) @ np.array(((1, 0, 0), (0, math.cos(q), -math.sin(q)), (0, math.sin(q), math.cos(q))))


def pose(name, lean=9.0, side=0.0, ledge=None, flip=False):
    """tilt = (pitch, roll) for C.prop; yaw = to add to the direction the wall looks in; out = its origin before the wall; up = its origin over the ground; foot = where it stands, before the wall.
    lean = degrees to the wall, side = degrees along it, ledge = (depth, height) of a rail on the wall it must clear; flip = the other side of the tool to the wall"""
    bx, by = BACK[name]; bx, by = (-bx, -by) if flip else (bx, by)
    tilt = (bx * lean, side) if bx else (side, -by * lean); M = turn(*tilt); X = np.array(POINTS[name], float) @ M.T; t = X[:, 0] * bx + X[:, 1] * by; up = -float(X[:, 2].min()); out = float(t.max()) + .15
    if ledge:                                             # the line from the highest point down to the ground side of the handle
        k = int(X[:, 2].argmax()); low = X[:, 2] < 30; j = int(np.where(low)[0][X[low, 2].argmax()]); z = ledge[1] - up; f = (z - X[j, 2]) / (X[k, 2] - X[j, 2])
        if 0 < f < 1: out = max(out, float(t[j] + f * (max(t[X[:, 2] > 50]) - t[j])) + ledge[0] + .15)
    foot = X[:, 2] + up < 1.5; return dict(tilt=(round(tilt[0], 3), round(tilt[1], 3)), yaw=-math.degrees(math.atan2(-by, -bx)), out=out, up=up, foot=float(out - t[foot].mean()))
