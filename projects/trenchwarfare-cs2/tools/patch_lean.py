"""Chain stage 9x_lean, after 9w_mine (27 Dec 2026): spade and pick lean against the wall, everywhere outside the mines.
usage: python tools/patch_lean.py --in V --out V [--targets T] [--report R]
skink52, 26 Dec 2026: rifles, spade and pickaxe lean out of the wall instead of against it. tl_tools could not be right at any turn (its two tools leaned 99 degrees apart): the mended model
(tools/fix_sandbags.py --props, list step47) leans both to local +x, and here each pair gets the place and turn that tools/check_props.py LEAN asks for. Place and turn only; no other key.
The mines' own (rifles, tools, stretcher) come right from mine_dress.py. The two pairs in the start scene stand in the open with no wall to lean on: taken out.
A pair skink52 has moved or placed himself is left alone and listed. One that is not where the table has it stops the stage. Moves go to <out>.moves.json for tools/user_edits.py. AI-generated (Claude) for skink52."""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import look_lib as L                          # noqa: E402
MODEL = 'models/tw/tl_tools/tl_tools.vmdl'
# (x, y) before -> origin, yaw
T = (((-1666.9, -64.9), (-1674.7, -65.6, -69.5), 189), ((-1961.9, 736), (-1963.3, 736, -63), 184), ((1713.6, -217.9), (1714.6, -211.9, -65.4), 264), ((1719, 38.1), (1717.7, 43.1, -70), 289),
     ((1666.9, 649.4), (1673.2, 650.7, -69.4), 15), ((-3354.6, -632.9), (-3362.2, -633.0, -27.8), 232), ((-3102.5, -700.4), (-3094.6, -703, -28), 345), ((-3311.7, 689.4), (-3317.7, 693.6, -20.4), 149),
     ((3292.8, -703.6), (3296.2, -709.5, -15.8), 304), ((3368.5, -531), (3377, -528.7, -15.4), 19), ((3246, -395.4), (3246, -388.7, -15.7), 94), ((-560, -553), (-560.7, -560.8, -2899.2), 269), ((560, -553), (560, -561.1, -2899.2), 274))
OUT_ = ((5966, -140), (-5966, -140))          # patch_start.py's


def main():
    import patch_seams as PS
    a = L.args(__doc__); K = L.Patch(a, 'patch_lean', PS.V, PS.dmx, PS.safepath); m = K.m; own = L.Owner(); moves, kept, gone, seen = [], [], [], set()
    R = [r for r in L.prop_rows(m) if '/tl_tools/' in r['model']]
    near = lambda r, p: math.dist(r['o'][:2], p) < 2.5
    for r in R:
        if any(near(r, p) for p in OUT_): K.remove(r['e'], 'start scene: no wall to lean on'); gone.append(r['o']); continue
        t = next((i for i, q in enumerate(T) if near(r, q[0])), None)
        if own.users(r['model'], r['vg'], r['o']) or own.seed(r['model'], r['o'])[0] is not r['o']: kept.append(dict(at=r['o'], angles=r['a'])); seen.add(t); continue
        if t is None:
            if r['vg'] == 'tw_mine': continue          # mine_dress.py
            sys.exit('patch_lean: %s at %s is in no table: run tools/check_props.py --only lean and add it. Nothing written' % (r['model'], r['o']))
        q = T[t]; seen.add(t); K.place(r['e'], q[1], (0, q[2], 0), 'leans against the wall'); moves.append(dict(cls=r['cls'], name=m.name(r['e']) or '', model=r['model'], old=r['o'], new=list(map(float, q[1]))))
    miss = [T[i][0] for i in range(len(T)) if i not in seen]
    if miss: sys.exit('patch_lean: no tl_tools at %s: the map has changed. Nothing written' % miss)
    K.rep.update(moved=moves, skink52=kept, removed=gone); json.dump(dict(tool='tools/patch_lean.py', moves=moves), open(os.path.splitext(K.outp)[0] + '.moves.json', 'w'), indent=1)
    for k in kept: print("  skink52's, left alone: %s %s" % (k['at'], k['angles']))
    K.save('%d pairs of tools against their walls, %d of skink52\'s left, %d taken out of the start scene' % (len(moves), len(kept), len(gone))); return 0


if __name__ == '__main__': sys.exit(main())
