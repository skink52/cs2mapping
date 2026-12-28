"""Chain stage 9z_mend, the last one (after 9y_shop, 28 Dec 2026): the bag rows over the mine's second entrance, both sides.
usage: python tools/patch_mend.py --in V --out V [--targets T] [--report R]          then tools/patch_guard.py <in> <out> <targets> --strict
skink52, 28 Dec 2026: "floating sandbags on the western entrance of eastern trench, same on other side". patch_mine.py cuts mouth E2 (x 1880..1976) into the trench wall at y -832 and clears what stands beyond
the wall line by more than 1 u; these two rows stand exactly 1 u behind it and stayed. While the plank blocker is in the mouth they seem to lie on it; once the mine is open, 80 to 88 u of the row hang 92 u over the floor.
 out  exactly those two rows
 in   the upper piece of the trench wall's player clip over the mouth (z 20..111, 4 thick, a copy of the wall's own clip beside it). patch_mine.py took it out with the rest; then only the bags kept players from
      climbing over the blocker before the mine opens (British side: 63 u from the lantern on the crate to its top, a crouch jump clears about 66). 90 u of headroom below it, as under the bags
Runs on the live map as well (the local step changes nothing here). A row or clip that is missing, doubled or skink52's own stops the stage; nothing is written. AI-generated (Claude) for skink52."""
import math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import look_lib as L                          # noqa: E402
MODEL = 'models/tw/sandbag_wall_128/sandbag_wall_128.vmdl'
AT = ((1948, -833), (-1948, -833))
CLIP = b'materials/tools/toolsplayerclip.vmat'; X, Y, Z0 = (1888.0, 1974.0), (-836.0, -832.0), 20.0


def stop(t): sys.exit('patch_mend: %s. Nothing written' % t)


def main():
    import patch_seams as PS
    a = L.args(__doc__); K = L.Patch(a, 'patch_mend', PS.V, PS.dmx, PS.safepath); m, d = K.m, PS.dmx; own = L.Owner(); gone = []
    R = [r for r in L.prop_rows(m) if r['model'] == MODEL]; walls = []
    for n, _ in list(m.walk()):
        if m.type(n) != b'CMapMesh' or (m.g(n, b'customVisGroup', b'') or b'') != b'tw_gen': continue
        md = m.g(n, b'meshData')
        if md is None or [x.lower() for x in m.g(md, b'materials') or []] != [CLIP]: continue
        lo, hi = map(np.array, m.bounds(n))
        if abs(lo[1] - Y[0]) < .1 and abs(hi[1] - Y[1]) < .1 and abs(min(abs(lo[0]), abs(hi[0])) - 1972) < 1: walls.append((1 if lo[0] > 0 else -1, n, lo, hi))
    if sorted(w[0] for w in walls) != [-1, 1]: stop('%d wall clips beside the mouths instead of one a side' % len(walls))
    for p in AT:
        q = [r for r in R if math.dist(r['o'][:2], p) < 2.5]
        if len(q) != 1: stop('%d bag rows at %s instead of 1: the map has changed' % (len(q), p))
        r = q[0]
        if r['vg'] != 'tw_gen' or own.users(r['model'], r['vg'], r['o']): stop("the bag row at %s is skink52's" % (p,))
        gone.append(dict(at=list(map(float, r['o'])), angles=list(map(float, r['a'])))); K.remove(r['e'], "hung over the mine's second entrance")
    for s, n, lo, hi in walls:
        e, md = PS.clone_mesh_node(m, n, K.nid); mi = PS.mesh_info(m, e); q = np.asarray(mi['P'], float); mid = (q.min(0) + q.max(0)) / 2
        if len(q) != 8: stop('the wall clip is no plain box')
        x0, x1 = sorted((s * X[0], s * X[1]))
        PS.sdata(m, mi['vst']['position:0'])[2] = [[x1 if p[0] > mid[0] else x0, Y[1] if p[1] > mid[1] else Y[0], float(hi[2]) if p[2] > mid[2] else Z0] for p in q]
        d.set_(m.E[e], b'origin', d.T_V3, [0.0, 0.0, 0.0]); K.T['add'].append(dict(type='CMapMesh', why="the wall's player clip over the mine's second entrance"))
    K.rep.update(removed=gone, clips=[[s * X[0], s * X[1], *Y, Z0, float(hi[2])] for s, n, lo, hi in walls]); K.save("%d bag rows out over the mine's second entrance, %d pieces of wall clip back" % (len(gone), len(walls))); return 0


if __name__ == '__main__': sys.exit(main())
