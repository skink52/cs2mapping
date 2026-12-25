"""Spacing and setting: optical kerning measured from the outlines, and lines of worn letters for the pictures."""
import numpy as np, functools
from . import glyphs as GL, wear
from .geo import *
SPACED = [k for k in GL.G if k not in ' ']
YS = np.arange(10, 1000, 20)
@functools.lru_cache(None)
def sides(n):
    """left and right profile (distance from the advance box edges) at each height"""
    p, a = GL.G[n]; m = raster(p, 1100, 1300, 1, 60, 1100, ss=1) > .5
    l = np.full(len(YS), 400.); r = l.copy()
    for i, y in enumerate(YS):
        x = np.flatnonzero(m[1100-y-6:1100-y+6].any(0))
        if len(x): l[i] = x[0]-60; r[i] = a-(x[-1]-60)
    return l, r
def kern(a, b, want=90, near=26, cap=135):
    """units to add between a and b so the white between them looks the same in every pair"""
    if ' ' in (a, b) or a not in GL.G or b not in GL.G: return 0
    near = 46 if a.isdigit() or b.isdigit() else 34; r, l = sides(a)[1], sides(b)[0]; g = r+l; lo, hi = -400, 200
    for _ in range(14):
        k = (lo+hi)/2; m = np.minimum(np.maximum(g+k, 0), cap).mean(); lo, hi = (k, hi) if m < want else (lo, k)
    least = min(np.roll(r, d)[2:-2].min() if 0 else (r[max(0, d):len(r)+min(0, d)]+l[max(0, -d):len(l)-max(0, d)]).min()+abs(d)*4 for d in range(-3, 4))      # closest point, also on a slant (60 units up or down)
    return int(round(max((lo+hi)/2, near-least, -190)/2)*2)
@functools.lru_cache(None)
def worn(n, alt=0, amt=1.0): return wear.to_path(wear.wood(GL.G[n][0], (sum(map(ord, n))*7+alt*991+3), amt))
def line(s, track=0, amt=1.0, clean=False, want=90):
    """a set line: (path, width), cap height 1000, repeated letters take different alternates"""
    x = 0; o = []; seen = {}
    for i, c in enumerate(s):
        k = seen.get(c, 0); seen[c] = k+1
        if c != ' ': o.append(move(GL.G[c][0] if clean else worn(c, k % 3, amt), x))
        x += GL.G[c][1]+track+(kern(c, s[i+1], want) if i+1 < len(s) else 0)
    return union(*o), x-track
