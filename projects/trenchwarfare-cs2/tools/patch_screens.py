"""Screens along the trench -> woods runs (10 Dec 2026), as one guarded delta patch (chain stage 8w_screens, after 8f_flares).
skink52: "more props were needed to obscure line of sight from the trench -> woods run a bit more (not heaps, we still want some LOS gaps,
but a bit more)". Entities only (prop_static), so an entity compile is enough once the two new models are in the addon.

usage: python tools/patch_screens.py [--in V] [--out V] [--targets T] [--report R] [--no-guard]

Measured with check_play.py's woods-run sightlines (report only): from the enemy's run and their half of the clearing to a head on the run,
21-33 % of the lines were clear of solid geometry on the map of 10 Dec 18:15 (check_play --only 2). On each run's enemy-facing side
(south-west of the CT run, mirrored for T), outside its clip walls where nobody walks, in vis group tw_screens:
  hessian road screens of 128-u sections (models/tw/screen_hessian_a/_b, tools/p_screen.py) along the run's diagonal, ~100 u out, each
    section pitched to the ground along its length: one section at arc length ~150 u from the run's corner, two at ~590 u (where the
    wood's trees leave room: one a side on the map of 10 Dec)
  1 debris clump between them: a shattered stump, a limber wheel, planks
  (A broken plank panel by the exit ladder and a second near-trench section were tried: the exit third went to 0-3 % clear. Without them,
  on the chain of 10 Dec 21:40: T exit / mid / wood end 27 / 26 / 21 % -> 8 / 10 / 16 %, CT 33 / 32 / 23 % -> 11 / 18 / 18 %.)
Gaps between them stay open. Each side's spot is tried as planned, then up to 80 u along the run (screens up to 160 u back towards the trench) and 44 u further out, on its own (the
shell-hole ground is not mirrored); a screen needs ground level enough along its length (not across a crater). The plan is mirrored (x -> -x, yaw -> 180 - yaw). Heights are the map's own terrain mesh (check_play's
grid, so the craters and erosion of patch_terrain count); a spot whose footprint touches a solid prop is moved as above, then left out
(reported with what was in the way).
Level: "simulated" (patch_guard --strict); how it looks and plays is only known in CS2 (docs/TESTING.md Y12). AI-generated (Claude) for skink52.
"""
import argparse, json, math, os, subprocess, sys, time, zlib, importlib.util
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
REPO = os.path.normpath(os.path.join(PROJ, '..', '..'))
OUT = os.path.join(PROJ, 'out')
sys.path[:] = [os.path.join(REPO, 'tools')] + [p for p in sys.path if os.path.normcase(os.path.abspath(p or '.')) != os.path.normcase(HERE)]
import vmapedit as V      # noqa: E402
import dmx                # noqa: E402
import safepath           # noqa: E402
sys.path.append(HERE)
import layout as LY       # noqa: E402

GROUP = 'tw_screens'
SEED = 1919
BOUNDS = json.load(open(os.path.join(HERE, 'prop_bounds.json')))
MDL = lambda n: 'models/tw/%s/%s.vmdl' % (n, n)
# make_map.py's prop() keys for a lightmapped prop_static of ours
KEYS = dict(rendercolor='255 255 255', skin='default', solid='6', bakelighting='1', disableshadows='0', lodlevel='-1', baketoworld='0',
            rendertocubemaps='1')


def run_geometry():
    """the CT run as make_map.py lays it out: the exit at the north wall of the last fire traverse, 95 u north, then the diagonal to the
    clearing's entrance B_. Returns (exit x, exit y, diagonal start, unit vector along it, the enemy-side normal, its length)"""
    R = LY.rects()
    last = max((r for r in R if r[4] == 'fire'), key=lambda r: (r[3], -r[0]))
    ex, ey = float((last[0] + last[2]) / 2), float(last[3])
    s1 = np.array([ex, ey + 95.0]); b = np.array([1080.0, 3560.0 + LY.WOOD_DY])
    d = b - s1; L = float(np.hypot(*d)); u = d / L
    return ex, ey, s1, u, np.array([-u[1], u[0]]), L


def plan(G, props, rng):
    ex, ey, s1, u, n, L = run_geometry()
    yaw_d = math.degrees(math.atan2(u[1], u[0]))
    solid = [p for p in props if p['solid']]
    out, skipped = [], []

    def hits(model, x, y, z, yaw):
        lo, hi = BOUNDS[model]
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        pts = [(x + c * px - s * py, y + s * px + c * py) for px in (lo[0], hi[0]) for py in (lo[1], hi[1])]
        x0, x1 = min(p[0] for p in pts) - 3, max(p[0] for p in pts) + 3; y0, y1 = min(p[1] for p in pts) - 3, max(p[1] for p in pts) + 3
        box = dict(model=model, lo=[x0 + 3, y0 + 3, z + lo[2]], hi=[x1 - 3, y1 - 3, z + hi[2]], solid=True)
        for p in solid:
            if p['hi'][0] < x0 or p['lo'][0] > x1 or p['hi'][1] < y0 or p['lo'][1] > y1: continue
            if p['hi'][2] < z + 4 or p['lo'][2] > z + hi[2]: continue
            return p['model']
        hits.last = box
        return None

    def place(name, why, centre, yaw0, long_):
        """centre(extra, along) -> the CT spot; each side (CT as given, T mirrored) is tried as planned, then up to 80 u along the run and
        44 u further out, on its own: the shell-hole ground differs by up to 80 u between the two sides, so a strictly mirrored spot was
        rarely good on both. A 128-u screen section needs ground level enough along it (ends within 24 u, so at most ~12 deg of pitch, the
        middle within 20 u of them) and may also slide (every 20 u) up to 160 u back towards the trench, 16 u in to 66 u out, (the woods end is crowded with trees)"""
        model = MDL(name)
        for sx in (1, -1):
            why_not = []; done = False
            yaw = yaw0 if sx > 0 else 180.0 - yaw0
            alongs = (0.0, -40.0, 40.0, -80.0, 80.0) if not long_ else tuple(float(v) for v in sorted(range(-160, 81, 20), key=abs))
            for along in alongs:
                for extra in ((0.0, 22.0, 44.0) if not long_ else (0.0, -16.0, 22.0, 44.0, 66.0)):
                    c = centre(extra, along); px, y = sx * float(c[0]), float(c[1])
                    if long_:
                        ux, uy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
                        za, zb, zc = G.terrain_z(px - ux * 58, y - uy * 58), G.terrain_z(px + ux * 58, y + uy * 58), G.terrain_z(px, y)
                        if min(za, zb, zc) < -1e8: why_not.append('no terrain'); continue
                        if abs(za - zb) > 24.0 or abs(zc - (za + zb) / 2) > 20.0: why_not.append('uneven'); continue
                        z = min(za, zb, zc) + 2.0; pitch = -math.degrees(math.atan2(zb - za, 116.0))
                    else:
                        z = G.terrain_z(px, y)
                        if z < -1e8: why_not.append('no terrain'); continue
                        z -= 1.0; pitch = 0.0
                    h = hits(model, px, y, z, yaw)
                    if h: why_not.append(h.split('/')[-1]); continue
                    solid.append(hits.last)                          # the next piece must not overlap this one
                    out.append(dict(model=model, origin=[round(px, 2), round(y, 2), round(z, 2)], angles=[round(pitch, 2), round(yaw, 2), 0.0],
                                    why=why + (' (CT)' if sx > 0 else ' (T)'), moved=[along, extra]))
                    done = True; break
                if done: break
            if not done: skipped.append(dict(model=model, why=why + (' (CT)' if sx > 0 else ' (T)'), blocked_by=sorted(set(why_not))))

    on = lambda s_, off: (lambda extra, along: s1 + u * (s_ + along) + n * (off + extra))
    s_a = 190.0 + rng.uniform(-20, 20); s_b = 590.0 + rng.uniform(-25, 25); s_m = 380.0 + rng.uniform(-20, 20)
    # each screen: two 128-u sections end to end (a gap of about 8 u), fitted to the ground one by one
    # near the trench one section only, its trench-end half of the slot (two sections and the plank panel left the exit third 0-3 % clear;
    # skink52 wants gaps left)
    for k, (s_, off) in enumerate(((s_a, 98.0), (s_b, 104.0))):
        nm = 'near the trench' if k == 0 else 'near the woods'
        for j, ds in enumerate(((-40.0,) if k == 0 else (-68.0, 68.0))):
            place(('screen_hessian_a', 'screen_hessian_b')[(k + j) % 2], 'hessian screen, run %s, section %d' % (nm, j + 1),
                  on(s_ + ds, off + rng.uniform(-4, 4)), yaw_d + rng.uniform(-6, 6), True)
    place('stump_a', 'debris between the screens: stump', on(s_m, 120.0), rng.uniform(0, 360), False)
    place('wreck_wheel', 'debris between the screens: limber wheel', on(s_m + 55.0, 108.0), rng.uniform(0, 360), False)
    place('tl_planks', 'debris between the screens: planks', on(s_m - 50.0, 112.0), yaw_d + rng.uniform(-25, 25), False)
    return out, skipped


def load_ground(path):
    spec = importlib.util.spec_from_file_location('tw_check_play', os.path.join(HERE, 'check_play.py'))
    TP = importlib.util.module_from_spec(spec); sys.modules['tw_check_play'] = TP; spec.loader.exec_module(TP)
    CP = TP.CP
    CP.setup_grid(TP.A.extent, TP.A.cell)
    sc = CP.load_scene(path, TP.A, False)
    return CP.Grid(sc, False), sc['props']


def main(argv=None):
    ap = argparse.ArgumentParser(description='screens along the trench -> woods runs')
    ap.add_argument('--in', dest='inp', default=os.path.join(OUT, 'step9', 'chain', '8f_flares.vmap'))
    ap.add_argument('--out', default=os.path.join(OUT, 'screens', 'mg_trenchwarfare_screens.vmap'))
    ap.add_argument('--targets'); ap.add_argument('--report'); ap.add_argument('--no-guard', action='store_true')
    a = ap.parse_args(argv)
    outp = os.path.abspath(a.out)
    if not safepath.inside(OUT, outp) or os.path.normcase(outp) == os.path.normcase(os.path.abspath(a.inp)):
        sys.exit('patch_screens: --out must be under %s and not the input' % OUT)
    tp = a.targets or os.path.splitext(outp)[0] + '.targets.json'
    rp = a.report or os.path.splitext(outp)[0] + '.report.json'
    t0 = time.time()
    for n_ in ('screen_hessian_a', 'screen_hessian_b'):
        if MDL(n_) not in BOUNDS: sys.exit('patch_screens: %s is not in tools/prop_bounds.json (build it: tools/build_all_props.py)' % MDL(n_))
    raw = open(a.inp, 'rb').read()
    m = V.Map(a.inp, data=raw); m.path = a.inp
    T = dict(input=os.path.abspath(a.inp), input_bytes=len(raw), input_crc32='%08x' % (zlib.crc32(raw) & 0xffffffff), modify={}, remove={}, add=[],
             prefix=[], root=False)
    old = [e for e in m.entities() if (m.g(e, b'customVisGroup') or b'') == GROUP.encode()]
    if old: sys.exit('patch_screens: the input already has %d %s entities (run it on a chain stage); nothing written' % (len(old), GROUP))
    G, props = load_ground(a.inp)
    plans, skipped = plan(G, props, np.random.RandomState(SEED))
    for p in plans:
        e = m.new_entity('prop_static', p['origin'], dict(KEYS, model=p['model']), angles=p['angles'])
        dmx.set_(m.E[e], b'customVisGroup', dmx.T_STR, GROUP.encode())
        T['add'].append(dict(type='CMapEntity', **{'class': 'prop_static'}, why=p['why']))
    counts = {}
    for x in m.entities(): counts[m.cls(x)] = counts.get(m.cls(x), 0) + 1
    for attrs in m.doc.prefix:
        pre = {x[0]: x for x in attrs}
        if b'map_subasset_reference_names' in pre:
            names = sorted(counts)
            pre[b'map_subasset_reference_types'][2] = [b'entity'] * len(names)
            pre[b'map_subasset_reference_names'][2] = [nm.encode() for nm in names]
            pre[b'map_subasset_reference_counts'][2] = [counts[nm] for nm in names]
            T['prefix'] += ['map_subasset_reference_counts', 'map_subasset_reference_names', 'map_subasset_reference_types']
    os.makedirs(os.path.dirname(outp), exist_ok=True)
    nb = m.save(outp)
    T['output'] = outp
    json.dump(T, open(tp, 'w'), indent=1)
    json.dump(dict(tool='tools/patch_screens.py', seed=SEED, placed=plans, skipped=skipped), open(rp, 'w'), indent=1)
    print('patched map: %s (%d bytes); %d props placed, %d left out%s; %.1f s' % (outp, nb, len(plans), len(skipped),
          (' (' + ', '.join(s['why'] for s in skipped) + ')') if skipped else '', time.time() - t0))
    if not a.no_guard:
        r = subprocess.run([sys.executable, os.path.join(HERE, 'patch_guard.py'), a.inp, outp, tp, '--strict', '--report',
                            os.path.splitext(outp)[0] + '.guard.json'], capture_output=True, text=True)
        print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-400:])
        if r.returncode: sys.exit('patch_screens: GUARD FAILED')


if __name__ == '__main__':
    main()
