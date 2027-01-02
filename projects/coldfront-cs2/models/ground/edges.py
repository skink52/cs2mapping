"""edges.py: kerb and gutter as mesh along a line, for the generator (C.mesh) and for our pictures. AI-generated (Claude) for skink52.

The line is the kerb's street edge and the street lies left of it (turn the line AND its heights round for the other side of a road). Write the result with ground_mesh.write, which keeps texture places; C.mesh does not take them. Each call gives (verts, faces, uvs, material keys): faces run counter-clockwise seen from outside; uvs are texture places as the engine counts them (v grows downwards), 1 = one picture."""
import math


def _offset(line, d):
    out = []
    for i, p in enumerate(line):
        a = line[max(i - 1, 0)]; b = line[min(i + 1, len(line) - 1)]; q = line[i]; u = [(q[0] - a[0], q[1] - a[1]), (b[0] - q[0], b[1] - q[1])]; u = [(x / math.hypot(x, y), y / math.hypot(x, y)) for x, y in u if math.hypot(x, y) > 1e-6]
        if len(u) == 1: n = (-u[0][1], u[0][0]); k = 1
        else: n = (-(u[0][1] + u[1][1]) / 2, (u[0][0] + u[1][0]) / 2); L = math.hypot(*n); n = (n[0] / L, n[1] / L); k = min(1 / max(L, .5), 2)
        out.append((p[0] + n[0] * d * k, p[1] + n[1] * d * k))
    return out


def _strip(line, z, prof, key, v0, s0=0.0, solid=False, loop=False):
    """prof: [(offset to the left, height, v in units from the bottom of the picture)] from the back to the street. solid: closed along the back and underneath, with ends"""
    line = [tuple(p[:2]) for p in line]; Zz = list(z) if hasattr(z, '__len__') else [z] * len(line)
    if loop and math.dist(line[0], line[-1]) > .01: line.append(line[0]); Zz.append(Zz[0])
    s = [s0]; [s.append(s[-1] + math.dist(a, b)) for a, b in zip(line, line[1:])]; k_ = max(1, round((s[-1] - s0) / 128)) * 128 / (s[-1] - s0) if loop else 1; s = [s0 + (q - s0) * k_ for q in s]; V, F, U = [], [], []; m, n = len(prof), len(line); uv = lambda a, b: (a / 128.0, -b / 128.0)
    for o, h, v in prof:
        P = _offset([line[-2]] + line + [line[1]], o)[1:-1] if loop else _offset(line, o); V += [(x, y, Zz[i] + h) for i, (x, y) in enumerate(P)]
    if loop: W = n - 1; idx = lambda j, i: j * n + i % W
    else: idx = lambda j, i: j * n + i
    for j in range(m if solid else m - 1):
        k = (j + 1) % m; va, vb = v0 + prof[j][2], v0 + prof[k][2]
        if j == m - 1: vb = va + 6.0                                                                        # the hidden underside
        for i in range(n - 1): F.append((idx(j, i), idx(j, i + 1), idx(k, i + 1), idx(k, i))); U.append([uv(s[i], va), uv(s[i + 1], va), uv(s[i + 1], vb), uv(s[i], vb)])
    if solid and not loop:
        for i, fl in ((0, 1), (n - 1, 0)): q = [idx(j, i) for j in range(m)]; w = [uv(s[i] + prof[j][0], v0 + 14 + prof[j][1]) for j in range(m)]; F.append(tuple(q if fl else q[::-1])); U.append(w if fl else w[::-1])
    if loop: keep = sorted({i for f in F for i in f}); re = {a: b for b, a in enumerate(keep)}; V = [V[i] for i in keep]; F = [tuple(re[i] for i in f) for f in F]
    return V, F, U, [key] * len(F)


def kerb(line, z=0.0, h=8.0, w=12.0, row=0, s0=0.0, loop=False, foot=10.0):
    """dressed kerb, a closed solid: top `w` wide, rounded edge of 1.4 u, down to `foot` under the street. row 0..3: grey granite, warm granite, sandstone, basalt. h up to 12 (a man steps over 18)"""
    return _strip(line, z, [(-w, -foot, 4.0), (-w, h - .25, 0.3), (-1.3, h, 11.6), (-.35, h - .35, 12.7), (0, h - 1.4, 13.9), (.5, -foot, 13.9 + h + 8.5)], 'g_kerb_row', 32.0 * row, s0, True, loop)


def gutter(line, z=0.0, w=24.0, row=0, s0=0.0, loop=False):
    """four rows of small stones as a shallow trough in front of the kerb, an open sheet that lies ON the ground: .3 u over it, 1.2 u at the kerb; its street edge dips under the street. row 0..4"""
    return _strip(line, z, [(0, 1.2, .1), (w * .28, .5, 6.9), (w * .5, .3, 12.8), (w * .72, .3, 18.7), (w - .4, .35, 24.9), (w + .3, -.5, 25.6)], 'g_gutter', 25.6 * row, s0, False, loop)
