"""approach.py: the ground where a bridge ends. The river's bank (layout_core._water) is cut after the plateaus and knows no bridge, so the ground fell away under the ends of six of the
eight bridges: up to 37 u below the deck of the farm bridge, 36 u below the blown one, 36 u below the tanners' footbridge. A road does not do that: it runs level on to the abutment and its side falls to the water as a pitched cone.

  P = ends(d, height)      d = the layout, height(x, y) = its ground (arrays) -> [end]: dict(id, end 0|1, at, u outwards, n left, hw half width, z, e length to where the ground has the height of the deck, drop)
  lift(P, X, Y, Z)         Z with the approaches filled up: z of the deck over the width of the bridge and e outwards, a cone of SLOPE beside it. Never lowers anything, so it may run twice
  raised(R, d)             for tools/layout_core.py: the same for its raster R (x0, y0, cell, nx, ny, xs, ys, X, Y, z) -> new z. With COLDFRONT_BANKS2=1 the banks and ramps of tools/gen/banks2.py instead, as in the map
Used by tools/gen/ground.py (the map) and, when the patch of the job `ground` of 1 Jan 2027 is in, by tools/layout_core.py (the script's heights, tank ground, checks). AI-generated (Claude) for skink52."""
import math
import numpy as np

SLOPE, SHOULDER, IN, MOST, TOL, RAMP = .92, 12.0, 14.0, 230.0, 1.2, .16          # fall of the pitched cone (43 degrees), level strip beside the road, how far it reaches under the deck, longest approach, what counts as level, fall of the road down from a bridge that stands higher than the land (9 degrees)


def at_s(ln, s):
    """point and direction on a line"""
    for a, b in zip(ln, ln[1:]):
        L = math.dist(a, b)
        if s <= L or b is ln[-1]: u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); return (a[0] + u[0] * s, a[1] + u[1] * s), u
        s -= L


def ends(d, height):
    if not isinstance(d, dict): d = d.d                                                    # a layout_core.Layout
    stairs = [([tuple(map(float, q[:2])) for q in r['line']], float(r.get('w', 72)) / 2 + 6) for r in d.get('river_parts', ()) if r['kind'] == 'steps']; out = []; roads = [[tuple(map(float, q[:2])) for q in r['line']] for r in d['roads']]
    for b in d['bridges']:
        if b['id'].endswith('_way'): continue                                              # its ends lie on the two stubs
        ln = [tuple(map(float, q[:2])) for q in b['line']]; z = b['z'] if isinstance(b['z'], list) else [b['z']] * 2; hw = b['w'] / 2.0
        for k in (0, 1):
            if b.get('kind') == 'blown' and (k == 1) == b['id'].endswith('_w'): continue   # the torn end hangs over the river
            p, q = (ln[0], ln[1]) if k == 0 else (ln[-1], ln[-2]); L = math.dist(p, q); u = ((p[0] - q[0]) / L, (p[1] - q[1]) / L); zz = float(z[0 if k == 0 else -1])
            for r in roads:                                                                # the approach leaves the bridge as the road does, so that both have one direction
                for r_ in (r, r[::-1]):
                    s = 0.0
                    for a, c in zip(r_, r_[1:]):
                        m = math.dist(a, c); v = ((c[0] - a[0]) / m, (c[1] - a[1]) / m); t = (p[0] - a[0]) * v[0] + (p[1] - a[1]) * v[1]; o = abs((p[0] - a[0]) * v[1] - (p[1] - a[1]) * v[0])
                        if -2 <= t <= m + 2 and o < 30 and v[0] * u[0] + v[1] * u[1] > .8 and s + t < 1e9: w, v2 = at_s(r_, s + max(0.0, t) + 90); g = math.dist(p, w); u = ((w[0] - p[0]) / g, (w[1] - p[1]) / g) if g > 40 else u; break
                        s += m
                    else: continue
                    break
            n = (-u[1], u[0]); T = np.linspace(-hw, hw, 9); e, drop = MOST, 0.0
            for s in np.arange(0.0, MOST + 1, 8.0):
                g = np.asarray(height(p[0] + u[0] * s + n[0] * T, p[1] + u[1] * s + n[1] * T), float); drop = max(drop, float((zz - g).max())) if s < 9 else drop
                if (zz - g).max() <= TOL: e = float(s); break
            else:                                                                          # a hump with its own side slopes (approach of the blown bridge): as far as its middle holds the height
                for s in np.arange(0.0, MOST + 1, 8.0):
                    if zz - float(np.asarray(height(np.array([p[0] + u[0] * s]), np.array([p[1] + u[1] * s])))[0]) <= TOL: e = float(s) + 8.0; break
            out.append(dict(id=b['id'], end=k, at=p, u=u, n=n, hw=hw, z=zz, e=e, drop=round(drop, 1), tank=bool(b.get('tank')), foot=b.get('kind') == 'foot', stairs=[s for s in stairs if min(math.dist(p, c) for c in s[0]) < 260]))
    return out


def lift(P, X, Y, Z):
    Z = np.array(Z, copy=True); f = Z.dtype
    for q in P:
        if q['drop'] <= TOL: continue
        m = q['hw'] + q['e'] + 80 + (q['z'] / RAMP + 60 if q['z'] > 10 else 0); s = np.nonzero((np.abs(X - q['at'][0]) < m) & (np.abs(Y - q['at'][1]) < m))
        if not len(s[0]): continue
        dx, dy = X[s] - q['at'][0], Y[s] - q['at'][1]; a = dx * q['u'][0] + dy * q['u'][1]; t = np.abs(dx * q['n'][0] + dy * q['n'][1]); sh = 4.0 if q['foot'] else SHOULDER; k = 1.7 if q['foot'] else SLOPE
        high = q['z'] > 10; far = np.maximum(0, a - (min(q['e'], 40.0) if high else q['e'])); out = np.hypot(np.maximum(0, t - q['hw'] - sh), np.maximum(0, -a - IN) if high else np.maximum(0, np.maximum(-a - IN, a - q['e']))); under = (a < -IN) & (t < q['hw'] + sh)
        z = q['z'] - k * out - (RAMP * far ** 2 / (far + 60.0) if high else 0.0); z = np.where(under, q['z'] - 2.0 * (-a - IN), z);          # under the deck the earth ends as a steep face
        for (c, e), w in q['stairs']:                                                      # a stair cut into the quay beside the bridge stays open
            m = math.dist(c, e); ux, uy = (e[0] - c[0]) / m, (e[1] - c[1]) / m; px, py = X[s] - c[0], Y[s] - c[1]; z = np.where((np.abs(px * uy - py * ux) < w) & (px * ux + py * uy > -20) & (px * ux + py * uy < m + 4), -1e9, z)
        Z[s] = np.maximum(Z[s], z).astype(f)
    return Z


def raised(R, d):
    """the ground of the layout tools with the bridge ends (and with the switch the river banks) the map has: the script drives its tanks on these heights"""
    import os, sys, types
    from scipy import ndimage as ndi
    g = lambda x, y: ndi.map_coordinates(R.z, [(np.asarray(y, float) - R.y0) / R.cell - .5, (np.asarray(x, float) - R.x0) / R.cell - .5], order=1, mode='nearest')
    if os.environ.get('COLDFRONT_BANKS2', '0') != '1': return lift(ends(d, g), R.X, R.Y, R.z)
    sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'gen')); import banks2
    z = np.array(R.z, copy=True); C = types.SimpleNamespace(R=types.SimpleNamespace(x0=R.x0, y0=R.y0, cell=R.cell, nx=R.nx, ny=R.ny, xs=R.xs, ys=R.ys, sheet=z, ground=z), d=d, ground=g, holes=[], _tiles={}, T=None); banks2.plan(C); return z
