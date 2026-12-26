"""test_play.py: every check of play_checks.py must turn red when the thing it looks at is broken, and the helpers must do what they say.

  python test/gen/test_play.py [--layout file]        builds town, play and light once (no file is written into the project), then breaks one thing at a time
AI-generated (Claude) for skink52."""
import contextlib, copy, math, os, sys, time
os.environ.setdefault('OMP_NUM_THREADS', '2'); sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)) + '/tools/gen')
import ctx as X, shapes as S
import numpy as np
import ground, town, play, light, play_checks as K, play_clips, play_nav, play_sky

lay = sys.argv[sys.argv.index('--layout') + 1] if '--layout' in sys.argv else X.LAYOUT
t0 = time.time(); C = X.Ctx(lay, X.GEN + '/play/test', log=lambda s: None); X.polite(); C.quick = True
for m in (town, play, light, ground): m.plan(C)
for m in (ground, town, play, light): m.build(C); print('  %s built, %.0f s' % (m.__name__, time.time() - t0), flush=True)
play_sky.ground(C); n_ok = n_bad = 0


def say(ok, what, more=''):
    global n_ok, n_bad
    n_ok += ok; n_bad += not ok; print('  %-4s %s%s' % ('ok' if ok else 'FAIL', what, '  | ' + more if more and not ok else ''), flush=True)


def result(f, name):
    q = [r for r in f(C) if r[0].startswith(name)]; assert q, 'no line ' + name; return q[0]


@contextlib.contextmanager
def swap(o, k, v):
    """o.k or o[k] = v for a while"""
    d = isinstance(o, (dict, list)); old = o[k] if d else getattr(o, k)
    if d: o[k] = v
    else: setattr(o, k, v)
    try: yield
    finally:
        if d: o[k] = old
        else: setattr(o, k, old)


def breaks(f, name, *ctx):
    a = result(f, name); ok = a[1] is not False
    with contextlib.ExitStack() as st:
        for c in ctx: st.enter_context(c)
        b = result(f, name)
    say(b[1] is False, '%s: red when broken' % name, 'before %s, broken %s' % (a[1:3], b[1:])); say(ok, '%s: %s' % (name, a[2]), a[3])


def ent(name): return next(e for e in C.main_ents if X.G.props_of(e).get('targetname') == name)


@contextlib.contextmanager
def moved(name, by):
    e = ent(name); a = e.attr('origin'); old = a[2]; a[2] = tuple(old[k] + by[k] for k in range(3))
    try: yield
    finally: a[2] = old


@contextlib.contextmanager
def keyed(name, k, v):
    p = X.G.props_of(ent(name)); a = p.attr(k); old = a[2]; a[2] = v
    try: yield
    finally: a[2] = old


d = C.d; west = d['bases']['west']; lift = lambda q, dz: (*q[:2], q[2] + dz)
breaks(K.scenes, 'team select', swap(C, 'scenes', [(c, (a[0] - 200, *a[1:]), b) for c, a, b in C.scenes])); breaks(K.scenes, 'team select', swap(C, 'scenes', C.scenes[:3]))
breaks(K.zones, 'kill zones', swap(west['kill_zone'], 'poly', [[-5000, -4000], [-4400, -4000], [-4400, -2480]]))
breaks(K.parts, 'parts hang', moved('cf_tank_w1_turret', (0, 0, 5))); breaks(K.parts, 'parts hang', moved('cf_gunship_e_prop2', (0, 9, 0)))
breaks(K.parts, 'parts hang', moved('cf_aa_1_guns', (0, 0, 4)))
breaks(K.lamps, 'lamps in free air', keyed('cf_lamp_A_red', 'enabled', '1'))
breaks(K.lamps, 'lamps in free air', swap(C, 'lamp_at', [(C.lamp_at[0][0], lift(C.lamp_at[0][1], -60), C.lamp_at[0][2])] + C.lamp_at[1:]))
r = d['racks'][0]['at']; ring = [(S.rect((r[0] + 60 * math.cos(a), r[1] + 60 * math.sin(a)), (60, 60)), C.surf(*r), C.surf(*r) + 100, 'x', 'world') for a in np.arange(0, 6.2, .5)]
def add(*q):
    @contextlib.contextmanager
    def f():
        n = len(C.solids); [C.solid(*s) for s in q]
        try: yield
        finally:
            for v in C._hash.values(): v[:] = [i for i in v if i < n]
            del C.solids[n:]
    return f()
breaks(K.racks, 'racks can', add(*ring)); breaks(K.roofs, 'no roof', swap(C, 'clipped', C.clipped[1:]))
f = d['flags'][0]['spawns'][0]['at']; z = C.surf(*f); breaks(K.roofs, 'clips over tops', swap(C, 'clipped', C.clipped + [(S.rect(f, (40, 40)), z, z + 100, 'x')]))
breaks(K.stairs, 'ramp clips', swap(C, 'ramps', [(*q[:6], 6) for q in C.ramps])); breaks(K.stairs, 'ramp clips', swap(C, 'ramps', C.ramps[1:]))
breaks(K.throws, 'grenade clip', swap(C, '_n', {k: v for k, v in C._n.items() if k != 'clip/grenade/3'}))
b = S.bounds(d['boundary']); q = d['flags'][2]['at']
breaks(K.nav, 'nav: walkable', swap(C, 'nav_rects', C.nav_rects[:3])); breaks(K.nav, 'nav: flags and bases', swap(C, 'nav_rects', C.nav_rects + [(-1000, b[1], -900, b[3])]))
breaks(K.nav, 'nav: no NONAV', swap(C, 'nav_rects', C.nav_rects + [(q[0] - 50, q[1] - 50, q[0] + 50, q[1] + 50)]))
breaks(K.nav, 'nav: boxes over', swap(C, 'nav_up', [(i, q, z - 120) for i, q, z in C.nav_up]))
breaks(K.sound, 'loops near', swap(C, 'loops', [(*l[:3], (0, 0, 100)) for l in C.loops]))
breaks(K.sound, 'sound places', add((S.rect(C.loops[0][3][:2], (30, 30)), C.loops[0][3][2] - 9, C.loops[0][3][2] + 9, 'x', 'world')))
breaks(K.sound, 'a soundscape', swap(C, 'scapes', C.scapes[:5])); breaks(K.sound, 'sound event', swap(C, 'events', {**C.events, 'cf.nonsense': ['x']})); P = C.probes
breaks(K.probes, 'light probe volumes', swap(C, 'probes', P + [P[1]]))
breaks(K.probes, 'cubemaps', swap(C, 'probes', [(*P[0][:5], (*S.centre(C.solids[0][0]), (C.solids[0][1] + C.solids[0][2]) / 2))])); breaks(K.probes, 'a cubemap at', swap(C, 'probes', P[:6]))
breaks(K.fog, 'fog and', swap(d['light']['gradient_fog'], 'max', .6)); breaks(K.fog, 'fog and', keyed('cf_post', 'maxexposure', '4')); breaks(K.sun, 'the sun', swap(light, 'SUN_TO_SOURCE', False))
breaks(K.sky, '3D sky joins', swap(C, 'sky_rim', (C.sky_rim[0], C.sky_rim[1] + 40))); cam = d['light']['heap']['cameras'][0]['at']
breaks(K.sky, 'the white mountain', add((S.rect((cam[0] + 300, cam[1]), (40, 3000)), -50, 2500, 'x', 'world'))); breaks(K.store, 'pools wait', moved('cf_shell_1', (0, 0, 900))); breaks(K.store, 'guns hang', keyed('cf_crate_1', 'model', 'models/weapons/cf/any/any.vmdl'))

# helpers
no = np.zeros((9, 9), bool); no[1:4, 1:7] = no[3:8, 2:4] = True; may = no.copy(); q = play_nav.boxes(no, may); c = np.zeros_like(no)
for i, j, i1, j1 in q: c[i:i1, j:j1] = True
say((c == no).all() and len(q) == 2, 'boxes() covers just what it should, with two boxes'); v, fc, m = play_clips.ramp((0, 0), (160, 0), 60, 0, 120, 10)
say(not X.P.check((v, fc, m)), 'ramp() is closed')
say(not X.P.check(play_sky.beam((0, 0, 0), (100, 40, 60), 10, 8, 'iron')), 'beam() is closed and wound outward'); im = play_sky.panorama(C, 512); y = lambda a: int((180 - a) / 360 * 512) % 512
say(im[118, y(-41)].mean() < .75 * im[118, y(139)].mean(), 'panorama(): dark bank in the south-east', '%s %s' % (im[118, y(-41)], im[118, y(139)])); names = {n for n in C.names}
say(len(names) == len(C.names), 'names are unique')
print('%d ok, %d failed, %.0f s' % (n_ok, n_bad, time.time() - t0)); sys.exit(1 if n_bad else 0)
