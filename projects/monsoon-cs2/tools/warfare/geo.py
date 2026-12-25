"""Vector helpers for the WARFARE lettering: paths as pathops.Path, y up, booleans, SVG text, rasterising with cv2."""
import math, re
import numpy as np, cv2, pathops
from pathops import Path, PathVerb, op, PathOp

def path(d):
    """SVG-like string: M L C Q Z, absolute, y up."""
    p = Path(); t = re.findall(r'[MLCQZ]|-?\d+\.?\d*(?:e-?\d+)?', d); i = 0; c = None
    while i < len(t):
        if t[i] in 'MLCQZ': c = t[i]; i += 1
        if c == 'Z': p.close(); continue
        n = {'M': 2, 'L': 2, 'Q': 4, 'C': 6}[c]; a = [float(v) for v in t[i:i+n]]; i += n
        {'M': p.moveTo, 'L': p.lineTo, 'Q': p.quadTo, 'C': p.cubicTo}[c](*a)
        if c == 'M': c = 'L'
    return p
def poly(*pts):
    p = Path(); p.moveTo(*pts[0])
    for q in pts[1:]: p.lineTo(*q)
    p.close(); return p
def rect(x0, y0, x1, y1): return poly((x0, y0), (x1, y0), (x1, y1), (x0, y1))
def union(*ps):
    r = Path()
    for p in ps: r = op(r, p, PathOp.UNION, fix_winding=True)
    return r
def cut(a, *bs):
    for b in bs: a = op(a, b, PathOp.DIFFERENCE, fix_winding=True)
    return a
def clip(a, b): return op(a, b, PathOp.INTERSECTION, fix_winding=True)
def xf(p, a=1, b=0, c=0, d=1, e=0, f=0):
    r = Path()
    T = lambda q: (a*q[0]+c*q[1]+e, b*q[0]+d*q[1]+f)
    for v, pts in p:
        pts = [T(q) for q in pts]
        if v == PathVerb.MOVE: r.moveTo(*pts[0])
        elif v == PathVerb.LINE: r.lineTo(*pts[0])
        elif v == PathVerb.QUAD: r.quadTo(*pts[0], *pts[1])
        elif v == PathVerb.CONIC: r.quadTo(*pts[0], *pts[1])
        elif v == PathVerb.CUBIC: r.cubicTo(*pts[0], *pts[1], *pts[2])
        elif v == PathVerb.CLOSE: r.close()
    return r
def move(p, dx, dy=0): return xf(p, e=dx, f=dy)
def flip(p, w): return xf(p, a=-1, e=w)
def bounds(p): return p.bounds

def svgd(p, H=None, nd=1):
    """d attribute; y flipped about H when given."""
    fy = (lambda y: H-y) if H is not None else (lambda y: y)
    o = []
    for v, pts in p:
        s = ' '.join('%g %g' % (round(q[0], nd), round(fy(q[1]), nd)) for q in pts)
        o.append({PathVerb.MOVE: 'M', PathVerb.LINE: 'L', PathVerb.QUAD: 'Q', PathVerb.CONIC: 'Q', PathVerb.CUBIC: 'C', PathVerb.CLOSE: 'Z'}[v] + s)
    return ''.join(o)
def flat(p, tol=40):
    """list of np contours."""
    out = []; cur = []
    for v, pts in p:
        if v == PathVerb.MOVE:
            if len(cur) > 2: out.append(np.array(cur))
            cur = [pts[0]]
        elif v == PathVerb.LINE: cur.append(pts[0])
        elif v in (PathVerb.QUAD, PathVerb.CONIC):
            a = cur[-1]
            for t in np.linspace(0, 1, tol+1)[1:]: cur.append(tuple((1-t)**2*a[k]+2*t*(1-t)*pts[0][k]+t*t*pts[1][k] for k in (0, 1)))
        elif v == PathVerb.CUBIC:
            a = cur[-1]
            for t in np.linspace(0, 1, tol+1)[1:]:
                cur.append(tuple((1-t)**3*a[k]+3*t*(1-t)**2*pts[0][k]+3*t*t*(1-t)*pts[1][k]+t**3*pts[2][k] for k in (0, 1)))
    if len(cur) > 2: out.append(np.array(cur))
    return out
def raster(p, w, h, s=1.0, ox=0, oy=0, ss=3):
    """coverage 0..1 float array w x h; glyph units * s + (ox, oy from the top), y up in glyph space with baseline at oy."""
    m = np.zeros((h*ss, w*ss), np.uint8); cs = []
    for c in flat(p):
        q = np.stack([(c[:, 0]*s+ox)*ss, (oy-c[:, 1]*s)*ss], 1); cs.append(np.round(q*16).astype(np.int32))
    if cs: cv2.fillPoly(m, cs, 255, cv2.LINE_AA, 4)
    return cv2.resize(m, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32)/255
