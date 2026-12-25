"""How a letter wears, by how it was made.  Works on polygons (shapely) for the font, on pixels for pictures (print.py)."""
import numpy as np, math
from shapely.geometry import Polygon, MultiPolygon, LineString, Point
from shapely.ops import unary_union
from shapely import affinity
from .geo import flat, poly, union, Path
def to_shape(p, tol=32):
    r = Polygon()
    for c in flat(p, tol):
        q = Polygon(c).buffer(0); r = r.symmetric_difference(q)
    return r
def to_path(g):
    p = Path()
    for q in (g.geoms if hasattr(g, 'geoms') else [g]):
        if q.is_empty or q.area < 650: continue
        for k, ring in enumerate([q.exterior]+[r for r in q.interiors if Polygon(r).area > 650]):
            c = np.array(ring.coords)[:-1]; ccw = ring.is_ccw
            if (k == 0) == ccw: c = c[::-1]                       # outer clockwise, holes the other way
            p.moveTo(*c[0]); [p.lineTo(*v) for v in c[1:]]; p.close()
    return p
def wood(p, seed, amt=1.0):
    """a used wood letter: ink spread rounds inside corners, outer corners are bruised, the long edges carry a few dents and
    grain splits that run with the stem.  No holes in the face: solid ink stays solid."""
    rng = np.random.default_rng(seed); g = to_shape(p)
    g = g.buffer(-3, join_style=2).buffer(9, join_style=1).buffer(-6, join_style=1, resolution=3)          # slivers out, crotches filled, corners just off sharp
    e = g.boundary; bites = []; L = e.length
    for _ in range(int(L/950*amt)+1):                           # dents
        q = e.interpolate(rng.uniform(0, L)); w = rng.uniform(10, 46); h = rng.uniform(4, 11); a = rng.uniform(0, 180)
        t = np.sort(rng.uniform(0, 2*math.pi, 7)); bites.append(affinity.rotate(Polygon([(q.x+w*math.cos(v)*rng.uniform(.7, 1), q.y+h*math.sin(v)*rng.uniform(.6, 1)) for v in t]).buffer(0), 90 if rng.random() < .6 else a))
    x0, y0, x1, y1 = g.bounds
    r = np.array((g if g.geom_type == 'Polygon' else max(g.geoms, key=lambda q: q.area)).simplify(4).exterior.coords)[:-1]; u = r-np.roll(r, 1, 0); v = np.roll(r, -1, 0)-r; turn = np.abs((np.degrees(np.arctan2(u[:, 0]*v[:, 1]-u[:, 1]*v[:, 0], (u*v).sum(1)))))
    c = np.flatnonzero((turn > 55) & (np.hypot(*u.T) > 26) & (np.hypot(*v.T) > 26))
    for k in rng.permutation(c)[:max(1, round(2.4*amt))]:         # corners knocked off when the letter was dropped
        s = rng.uniform(16, 38); q = r[k]; bites.append(Polygon([(q[0]+s*rng.uniform(.7, 1)*math.cos(t), q[1]+s*rng.uniform(.5, .9)*math.sin(t)) for t in np.sort(rng.uniform(0, 2*math.pi, 9))]).buffer(0))
    for q in [Point(c) for r in ([g] if g.geom_type == 'Polygon' else g.geoms) for c in np.array(r.exterior.coords)[::9]]:
        if rng.random() < .06*amt and (q.y < y0+16 or q.y > y1-16):                                       # end grain: short splits up from head and foot
            l = rng.uniform(30, 105); w = rng.uniform(3, 7); s = 1 if q.y < y0+16 else -1; bites.append(Polygon([(q.x-w, q.y-3*s), (q.x+w, q.y-3*s), (q.x+rng.uniform(-3, 3), q.y+l*s)]).buffer(0))
    g = g.difference(unary_union(bites)) if bites else g
    return g.buffer(-1.5).buffer(1.5).simplify(1.3)
