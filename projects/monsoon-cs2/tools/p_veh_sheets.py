"""Review sheets of the rebuilt vehicles into design/models/vehicles/: <prop>_compare.jpg (old | new, same cameras), <prop>_detail.jpg,
<prop>_distance.jpg (old | new at 5, 20 and 60 m in real 1080p pixels at CS2's field of view, with the LOD the game draws there, then
LOD0-3 as wire). usage: p_veh_sheets.py [prop ...] [--size 2048] [--only compare,detail,distance]"""
import os, sys, math
import numpy as np
import p_veh_view as V

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), *['..'] * 3, 'design', 'models', 'vehicles')
CMP = dict(heli_hip=['q', 'side', 'nose', 'cowl', 'eye', 'rider'], heli_hip_gun=['q', 'nose', 'front', 'back'], rotor_hip=['disc', 'hub'], rotor_huey=['disc', 'hub'], tailrotor_hip=['q', 'hub'], tailrotor_huey=['q', 'hub'], c123_fuselage=['q', 'rearq', 'rin', 'tear'],
           c123_wing=['q', 'root', 'tip'], m113_hulk=['q', 'rear', 'gear'], truck_wreck=['q', 'rear', 'cab'], pbr_wreck=['q', 'stern', 'tub'], wreck_huey=['q', 'cabin', 'back'], wreck_hip=['q', 'cabin', 'back'], c123_engine=['q', 'back', 'close'])
U_LOD = 16 * 14.4                      # modelio.LOD_SCALE x units per threshold step at 1080p (docs/OVERHAUL_5_LODS.md)


def main(a):
    size = int(a[a.index('--size') + 1]) if '--size' in a else 2048; only = a[a.index('--only') + 1].split(',') if '--only' in a else ['compare', 'detail', 'distance']; names = [x for x in a if x in CMP] or list(CMP)
    for n in names:
        new, old = V.cached(n, size), V.cached(n, 1024, True); fly = (lambda r, l, o: V.with_rotors(r['lods'][l], 1024, l, o)) if n.startswith('heli_hip') else (lambda r, l, o: r['lods'][l]); sh = V.SHOTS[n]; ro = 'rotor' in n; kw = dict(gz=None if ro else 0.0); W, H = 960, 600; lab = lambda r, t: '%s, %s triangles' % (t, format(r['tris'][0], ','))
        if 'compare' in only:
            v = [(k,) + sh[k] for k in CMP[n]]; A, B = V.shots(fly(old, 0, True), v, W, H, **kw), V.shots(fly(new, 0, False), v, W, H, **kw); V.sheet([t for x, y in zip(A, B) for t in ((lab(old, 'before: ' + x[0]), x[1]), (lab(new, 'after: ' + y[0]), y[1]))], os.path.join(OUT, n + '_compare.jpg'))
        if 'detail' in only:
            v = [(k,) + sh[k] for k in sh if k not in CMP[n]]
            if v: V.sheet(V.shots(fly(new, 0, False), v, W, H, **kw), os.path.join(OUT, n + '_detail.jpg'), 2 if len(v) < 7 else 3)
        if 'distance' in only and not ro:
            import p_veh_lib; th = [0.0, 3.0, 8.0, 19.0]; lo, hi = np.array(new['bounds']); c = (lo + hi) / 2; w, h = 640, 400; fov = math.degrees(2 * math.atan(w / 1920 * math.tan(math.radians(106.26 / 2)))); t = []
            for m in (5, 20, 60):
                d = m * 39.37 + (np.ptp([lo[1], hi[1]]) / 2 if m == 5 else 0); e = c + np.array([.72, .69, 0]) * d; e[2] = 64; k = max(i for i, q in enumerate(th) if np.linalg.norm(e - c) >= q * U_LOD)
                for r, s, l in ((old, 'before', 0), (new, 'after', k)): t.append(('%s, %d m, LOD%d' % (s, m, l), V.render(fly(r, l, s == 'before'), e, c, w, h, fov, **kw)))
            e = c + np.array([.72, .69, .25]) * np.linalg.norm(hi - lo) * 1.15
            for l in range(4): t.append(('LOD%d, %s triangles' % (l, format(new['tris'][l], ',')), V.wire(V._joined(new['lods'][l]), e, c, w, h, 50)))
            V.sheet(t, os.path.join(OUT, n + '_distance.jpg'))
        print(n, 'sheets written', flush=True)


if __name__ == '__main__': main(sys.argv[1:])
