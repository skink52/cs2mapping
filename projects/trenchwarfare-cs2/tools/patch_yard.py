"""Chain stage 8y_yard, before 9_user (23 Dec 2026): the two hangar yards.
usage: python tools/patch_yard.py --in V --out V [--targets T] [--report R]
 1 one sheet of churned mud at each hangar mouth (a material each, tools/build_step34.py: browner on the moonlit side, so the line goes), draped .75 u over the ground across the edge of the hangar's moon shadow: vis group tw_craters like the other ground
   overlays (check_seams and patch_extend know it), physicsType none, no shadow, not in cubemaps
 2 the ten petrol cans at the hangars' side walls (tools/make_map.py put them 18 u apart, a gap of 4 u): the same ten entities in a group of three and one of two, 27-41 u apart, a little turned
Writes nothing unless exactly these ten cans stand where make_map put them, none of them is skink52's (look_lib.Owner), the new places are free and the sheet lies over the ground everywhere.
Nothing else is touched. The pale rock at (264,1612) is skink52's own and stays. AI-generated (Claude) for skink52."""
import math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import patch_seams as PS                      # noqa: E402  the chain's mesh writer; puts the repo's vmapedit / dmx first
import numpy as np                            # noqa: E402
import build_step34 as Y, look_lib as L, patch_dress as D      # noqa: E402  patch_dress last: it takes this folder off the path
V, dmx, safepath = PS.V, PS.dmx, PS.safepath
CAN = 'models/tw/ext/petrol_can/petrol_can.vmdl'; OLD = [(5990 + 18 * j, -346) for j in range(5)]
NEW = [(5984, -347, 97), (6012, -352, 84), (6041, -346, 93), (6082, -353, 106), (6110, -347, 88)]      # x, y, yaw on the CT side; the T side is the same turned half round
LIFT, STEP = .75, 20.


def sheet(G, dx, M):
    """grid over the drawn part of the sheet: vertices, quads, uv, and how far it lies over the ground (least, most)"""
    nx, ny = int(round(Y.W / STEP)), int(round(Y.H / STEP)); used, F, P, U = {}, [], [], []
    def v(i, j):
        if (i, j) not in used:
            x = Y.CX - Y.W / 2 + Y.W * i / nx; y = Y.CY - Y.H / 2 + Y.H * j / ny; used[i, j] = len(P); P.append([x + dx, y, max(G['z'](x + dx + a, y + b) for a in (-5, 0, 5) for b in (-5, 0, 5)) + LIFT]); U.append((i / nx, 1 - j / ny))
        return used[i, j]
    h, w = M.shape; lo, hi = 9., -9.
    for i in range(nx):
        for j in range(ny):
            if M[int(h * (1 - (j + 1) / ny)):int(math.ceil(h * (1 - j / ny))), int(w * i / nx):int(math.ceil(w * (i + 1) / nx))].max() < 6: continue
            q = [v(i, j), v(i + 1, j), v(i + 1, j + 1), v(i, j + 1)]; F.append(q); a, b, c, d = (np.array(P[k]) for k in q)
            for s in (.1, .3, .5, .7, .9):
                for t in (.1, .3, .5, .7, .9):
                    p = (a * (1 - s) + b * s) * (1 - t) + (d * (1 - s) + c * s) * t; e = p[2] - G['z'](p[0], p[1]); lo, hi = min(lo, e), max(hi, e)
    return np.array(P), F, np.array(U), lo, hi


def main():
    a = L.args(__doc__); K = L.Patch(a, 'patch_yard', V, dmx, safepath); m, T, own = K.m, K.T, L.Owner(); B = lambda s: s.decode() if isinstance(s, bytes) else s
    stop = lambda s: sys.exit('patch_yard: %s: nothing written' % s)
    old = {x for e in range(len(m.E)) if m.E[e]['type'] == b'CMapMesh' for x in (m.g(m.g(e, b'meshData'), b'materials') or [])}
    if any(x.startswith((Y.YARD + '/tw_yard_mud').encode()) for x in old): stop('the yard mud is already in this map')
    from PIL import Image
    M = {k: np.asarray(Image.open(L.find(v[:-5] + '_mask.png') or stop('%s_mask.png missing: run tools/build_step34.py first' % v[:-5])).convert('L')) for k, v in Y.MATS.items()}
    # ---- the ten cans, all of them or none
    rows = L.prop_rows(m); cans = [r for r in rows if r['model'].lower() == CAN]; plan = []
    for s in (1, -1):
        for (ox, oy), (nx, ny, yaw) in zip(OLD, NEW):
            f = [r for r in cans if abs(r['o'][0] - s * ox) < 1.5 and abs(r['o'][1] - s * oy) < 1.5]
            if len(f) != 1: stop('%d cans at %s, expected 1' % (len(f), (s * ox, s * oy)))
            r = f[0]
            if own.users(r['model'], r['vg'], r['o']) or r['vg'] != 'tw_gen': stop('the can at %s is skink52\'s' % (r['o'],))
            plan.append((r, s * nx, s * ny, float(yaw)))
    G = L.ground(m); mine = {id(r) for r, *_ in plan}; near = [r for r in rows if id(r) not in mine and ('hangar' in r['model'] or any(math.hypot(r['o'][0] - x, r['o'][1] - y) < 260 for _, x, y, _ in plan)) and r['solid'] != '0']
    out = []
    for r, x, y, yaw in plan:
        dz = r['o'][2] - G['z'](r['o'][0], r['o'][1])
        if abs(dz) > 2.5: stop('the can at %s stands %.1f u off the ground' % (r['o'], dz))
        out.append(dict(r, o=(float(x), float(y), G['z'](x, y) - .3), a=(0.0, yaw, 0.0)))
    gaps = [min(L.hull_gap(q, k) for k in out if k is not q) for q in out]; free = [min([L.hull_gap(q, k) for k in near if 'hangar' not in k['model']] or [999.]) for q in out]; wall = [min([L.hull_gap(q, k) for k in near if 'hangar' in k['model']] or [0.]) for q in out]
    if min(gaps) < 8 or min(free) < 6 or not 1 <= min(wall) <= max(wall) < 40: stop('no room: %.1f u between cans, %.1f u to the next prop, %.1f to %.1f u to the hangar wall' % (min(gaps), min(free), min(wall), max(wall)))
    # ---- the mud
    src = next(e for e in range(len(m.E)) if m.E[e]['type'] == b'CMapMesh' and (m.g(e, b'customVisGroup') or b'') == b'tw_gen'); S = [sheet(G, dx, M[k]) for k, dx in (('ct', 0.), ('t', Y.SHIFT))]
    for P, F, U, lo, hi in S:
        if lo < .15 or hi > 6 or not 150 < len(F) < 900: stop('the mud sheet lies %.2f to %.2f u over the ground with %d quads' % (lo, hi, len(F)))
    for (P, F, U, lo, hi), side in zip(S, ('CT', 'T')):
        e, md = PS.clone_mesh_node(m, src, K.nid); D.write_overlay(m, md, P, F, U, Y.MATS[side.lower()])
        for k, t, v in ((b'customVisGroup', dmx.T_STR, b'tw_craters'), (b'disableShadows', dmx.T_INT, 1), (b'physicsType', dmx.T_STR, b'none'), (b'bakelighting', dmx.T_BOOL, True), (b'smoothingAngle', dmx.T_FLOAT, 60.0), (b'renderToCubemaps', dmx.T_BOOL, False)): D.setn(m, e, k, t, v)
        T['add'].append(dict(type='CMapMesh', why='churned mud at the %s hangar mouth' % side))
    K.assets.update(Y.MATS.values())
    for (r, *_), q in zip(plan, out): K.place(r['e'], q['o'], q['a'], 'petrol can: room between the cans')
    K.rep.update(cans=[dict(was=[round(v, 1) for v in r['o']], now=[round(v, 1) for v in q['o']], yaw=q['a'][1], gap=round(g, 1), next_prop=round(f, 1), wall=round(w, 1)) for (r, *_), q, g, f, w in zip(plan, out, gaps, free, wall)],
                 mud=[dict(quads=len(F), over_ground=[round(lo, 2), round(hi, 2)]) for P, F, U, lo, hi in S])
    if (len(T['modify']), len(T['add']), len(T['remove'])) != (10, 2, 0): stop('%d changed, %d added, expected 10 and 2' % (len(T['modify']), len(T['add'])))
    G = near = rows = cans = None      # the height grid is some 300 MB, and saving needs the room
    K.save('10 cans %.0f u apart or more, 2 mud sheets of %s quads, %.2f to %.2f u over the ground' % (min(gaps), ' and '.join(str(len(s[1])) for s in S), min(s[3] for s in S), max(s[4] for s in S)))


if __name__ == '__main__': sys.exit(main() or 0)
