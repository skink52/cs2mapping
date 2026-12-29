"""wallart.py: paint on what is left of the border wall in the market of mg_coldfront: people of the west side wrote and painted on theirs, the east side is whitewashed and numbered. Models: tools/make_wallart.py.
Runs from extras.py after everything else. Not solid, no shadow. Not seen in CS2. AI-generated (Claude) for skink52."""
import json, math, os
import shapes as S
from feet import Face
OUT = os.environ.get('COLDFRONT_EXTRAS', 'F:/CS2Offload/coldfront_extras_20261229') + '/wallart'; REL = 'models/coldfront/wallart/cf_wa_%s.vmdl'
WEST, EAST = (-.36, -.93), (.36, .93)
# wall, side, [(picture, how far along from the left end when one looks at it, middle over the ground, size)]; places outside a piece of the wall, or behind a thing that stands there, are left out and named
PLAN = (('grenzmauer_e', WEST, (('frei', .5, 76, 1.0),)), ('grenzmauer_w', WEST, (('door', .24, 58, 1.0), ('hands', .74, 70, 1.0))), ('grenzmauer_eb', WEST, (('heart', .5, 72, .95),)), ('grenzmauer_wb', WEST, (('year', .0, 82, .72), ('hands', .97, 58, .8))),
        ('grenzmauer_w', EAST, (('white', .5, 98, .6),)), ('grenzmauer_wb', EAST, (('white', .30, 98, 1.0), ('weg', .30, 44, .9))), ('grenzmauer_e', EAST, (('white', .72, 98, 1.0), ('warum', .72, 44, .9))))


def pieces(w, side):
    """the straight pieces of a wall without its gaps, seen from that side"""
    ln = [tuple(q[:2]) for q in w['line']]; a, b = ln[0], ln[-1]; L = math.dist(a, b); u = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); cut = [(0.0, L)]
    for g in w.get('gaps') or []:
        m = (g[0] - a[0]) * u[0] + (g[1] - a[1]) * u[1]; cut = [q for s, e in cut for q in ((s, min(e, m - g[2] / 2)), (max(s, m + g[2] / 2), e)) if q[1] - q[0] > 30]
    out = []
    for s, e in cut:
        p, q = (a[0] + u[0] * s, a[1] + u[1] * s), (a[0] + u[0] * e, a[1] + u[1] * e); n = (u[1], -u[0]); out.append(Face(w, p, q, 1 if n[0] * side[0] + n[1] * side[1] > 0 else -1, w['t']))
    return out


def build(C):
    if not (getattr(C, 'own', False) and os.path.exists(OUT + '/wallart.json')): C.note('wallart: models are missing, nothing placed'); return
    J = json.load(open(OUT + '/wallart.json')); W = {w['id']: w for w in C.d['walls']}; n = []; miss = []
    for wid, side, pics in PLAN:
        if wid not in W: miss.append(wid); continue
        F = max(pieces(W[wid], side), key=lambda f: f.L); taken = []
        for k, t, up, size in pics:
            w, h = J[k]['w'] * size, J[k]['h'] * size
            if w > F.L - 8: size *= (F.L - 8) / w; w, h = J[k]['w'] * size, J[k]['h'] * size
            s = F.L - (w / 2 + 4 + t * (F.L - w - 8)); z = min(C.surf(*F.at(s + e * w / 2, 2)) for e in (-1, 0, 1)); up = min(up, W[wid]['h'] - 9 - h / 2)          # s runs to the left, t to the right
            if size < .4: miss.append('%s on %s: piece %d long' % (k, wid, F.L)); continue
            if any(s - w / 2 < b and s + w / 2 > a and z0 < up + h / 2 and z1 > up - h / 2 and k0 != 'white' for a, b, z0, z1, k0 in taken): miss.append('%s on %s: no room' % (k, wid)); continue
            C.prop(REL % k, (*(round(v, 2) for v in F.at(s, .25 if k != 'white' else .1)), round(z + up, 2)), F.yaw % 360, round(size, 3), 'wallart/%s_%s_%s' % (wid, 'w' if side is WEST else 'e', k), '0', disableshadows='1'); taken.append((s - w / 2, s + w / 2, up - h / 2, up + h / 2, k)); n.append('%s %d %d' % (k, *F.at(s)))
    C.note('wallart: %d pictures on the border wall: %s; left out: %s' % (len(n), ', '.join(n), '; '.join(miss) or 'nothing'))
