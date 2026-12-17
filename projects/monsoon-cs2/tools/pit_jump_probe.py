"""Gun-pit crossing probe (overhaul 4 fix pass; "simulated" in the words of docs/reference/compatibility.md).

usage: pit_jump_probe.py <map.vmap> [--strict] [--json out.json] [--step 10]

skink52, mv-1.0.1: the barriers round the artillery guns were "lower than jump height but you can't jump over them". This walks a
32 x 32 player column out of every gun pit (mv_gun_ct_* / mv_gun_t_*) along rays every --step degrees, from just outside the gun to
R_OUT past the wall, and back in again, over the scene check_play.py builds from the vmap (terrain, world meshes, player clips, solid
prop hulls, trunks). At each 4-u step the highest solid surface under the column that the body would touch (bottom below feet + 72)
is the floor: a rise up to STEP (18) walks, up to JUMP (40, a plain jump) or CROUCH (54, a crouch jump) jumps, more blocks. A player
clip over a wall reads as a rise of its clip height, so an invisible wall over a low bank blocks here. Per gun: rays that are open (no
rise over STEP), jumpable both ways, crouch-jump only, or blocked one or both ways, with the tallest thing on each blocked ray.
--strict: exit 1 when any ray is blocked either way (the target is 0).
"""
import os, sys, json, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_play as CP

STEP, JUMP, CROUCH, BODY, HALF, DS = 18.0, 40.0, 54.0, 72.0, 16.0, 4.0
R_IN = {'ct': 190.0, 't': 124.0}          # inside the wall (CT sandbags at pit_r 232, T berm crest at 131, toe 103), clear of the gun, its rack and crates
R_OUT = {'ct': 300.0, 't': 225.0}         # 64 u past the wall's outer toe: the landing a jump needs


def column_floor(T, src, trunks, x, y, feet):
    """highest solid top under a 32 x 32 column whose bottom is below feet + BODY (things the body touches); (z, src) or (None, None)"""
    lo, hi = CP._tri_zrange_in_box(T, x, y, HALF)
    ok = np.isfinite(hi) & (lo < feet + BODY)
    z, who = None, None
    if ok.any():
        k = int(np.argmax(np.where(ok, hi, -np.inf))); z = float(hi[k]); who = int(src[k])
    for (tx, ty, z0, z1, r, pi) in trunks:
        if abs(tx - x) <= HALF + r and abs(ty - y) <= HALF + r and z0 < feet + BODY and (z is None or z1 > z): z, who = z1, pi
    return z, who


def walk(T, src, trunks, pts, z0):
    """walk the column along pts from the floor at z0; -> (worst rise met, blocked, source of the worst rise)"""
    feet = z0; worst = 0.0; wsrc = None; blocked = False
    for (x, y) in pts:
        z, who = column_floor(T, src, trunks, x, y, feet)
        if z is None: continue
        rise = z - feet
        if rise > worst: worst, wsrc = rise, who
        if rise > CROUCH: blocked = True; break
        feet = z
    return worst, blocked, wsrc


def name_of(sc, who):
    if who is None: return '-'
    if who < 0: m = sc['meshes'][-1 - who]; return 'mesh:%s' % m['mat'].split('/')[-1]
    return os.path.basename(sc['props'][who]['model'])


def main(path, strict=False, out_json=None, step=10.0):
    sc = CP.load_scene(path)
    by = {e['name']: e for e in sc['ents'] if e['name']}
    tris, kinds, srcs = sc['tris'], sc['kinds'], sc['srcs']
    solid = kinds != CP.K_WATER
    res = {}; bad = 0
    for tg in ('ct', 't'):
        for i in range(1, 9):
            nm = 'mv_gun_%s_%d' % (tg, i)
            if nm not in by: continue
            gx, gy, gz = by[nm]['o']
            R = R_OUT[tg] + 40.0
            near = solid & (tris[:, :, 0].min(1) < gx + R) & (tris[:, :, 0].max(1) > gx - R) & (tris[:, :, 1].min(1) < gy + R) & (tris[:, :, 1].max(1) > gy - R)
            T, S = tris[near], srcs[near]
            tr = [t for t in sc['trunks'] if abs(t[0] - gx) < R and abs(t[1] - gy) < R]
            rows = []
            for a in np.arange(0.0, 360.0, step):
                c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
                rr = np.arange(R_IN[tg], R_OUT[tg] + 0.1, DS)
                pts = [(gx + r * c, gy + r * s) for r in rr]
                zin, _ = column_floor(T, S, tr, pts[0][0], pts[0][1], gz + 20.0)
                zout, _ = column_floor(T, S, tr, pts[-1][0], pts[-1][1], gz + 200.0)
                wo, bo, so = walk(T, S, tr, pts, zin if zin is not None else gz)
                wi, bi, si = walk(T, S, tr, pts[::-1], zout if zout is not None else gz)
                worst = max(wo, wi)
                kind = 'blocked' if (bo or bi) else 'open' if worst <= STEP else 'jump' if worst <= JUMP else 'crouch-jump'
                who = so if wo >= wi else si
                rows.append(dict(a=float(a), kind=kind, out=round(wo, 1), back=round(wi, 1), blocked_out=bo, blocked_back=bi, by=name_of(sc, who)))
            n = {k: sum(1 for r in rows if r['kind'] == k) for k in ('open', 'jump', 'crouch-jump', 'blocked')}
            bad += n['blocked']
            res[nm] = dict(counts=n, rays=rows)
            print('%-12s open %2d  jump %2d  crouch-jump %2d  blocked %2d' % (nm, n['open'], n['jump'], n['crouch-jump'], n['blocked']))
            for r in rows:
                if r['kind'] in ('blocked', 'crouch-jump'):
                    print('   %5.0f deg  %-11s out %5.1f%s  back %5.1f%s  (%s)' % (r['a'], r['kind'], r['out'], ' X' if r['blocked_out'] else '', r['back'], ' X' if r['blocked_back'] else '', r['by']))
    print('RESULT %s: %d blocked rays over %d guns' % ('clean' if not bad else 'BLOCKED', bad, len(res)))
    if out_json: json.dump(res, open(out_json, 'w'), indent=1)
    return 1 if (strict and bad) else 0


if __name__ == '__main__':
    if len(sys.argv) < 2: print(__doc__); sys.exit(2)
    a = sys.argv
    sys.exit(main(a[1], '--strict' in a, a[a.index('--json') + 1] if '--json' in a else None, float(a[a.index('--step') + 1]) if '--step' in a else 10.0))
