"""Parity and speed of the GPU jiggle (gpujiggle.py) against cs2view's CPU JiggleSim.

usage: python -I test_gpujiggle.py <content addon> <scratch dir> [--models a,b,...] [--no-parity] [--no-one] [--rounds 1]
  1. parity: for each model, every jiggle run the gallery makes (the strip's settles, the run loop, its settle and the demo with its
     hang), on the CPU and on the GPU (batched in one dispatch, and again one dispatch per run); every recorded joint turn compared:
     max and mean angle (degrees). Passes at max < 1.0 and mean < 0.05.
  2. cs2view.one() per model with the jiggle on the CPU and on the GPU, interleaved (the drawing is on the GPU both times), into
     <scratch>/cpu and <scratch>/gpu, and the two <slug>_run.gif compared frame by frame (mean absolute pixel difference, 0-255).
Run from create/playermodels. Writes nothing outside <scratch dir>.
"""
import os, sys, time
os.environ.setdefault('CS2VIEW_SITE', '1')          # the gallery's set: strip + anim + run GIF (every jiggle run)
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import cs2view as cv

MODELS = 'scp_5,bismarck_from_azur_lane,ggst_elphelt,hatsune_miku_no_transpar,deathstroke,jinx_arcane'


def setup(addon, slug):
    """one()'s model setup, up to the drawing"""
    import dmx9
    cv._tex.clear(); cv._JC.clear(); cv._G['slug'] = slug
    for k in ('jigmodel', 'jigcache'): cv._G.pop(k, None)
    bp = cv.body_path(addon, slug)
    dm = dmx9.DMX.load(bp)
    parts = [cv.meshes(bp, addon, None, k) for k in range(len([e for e in dm.elements if e.type == 'DmeMesh']))]
    sj = bp.replace('_body.dmx', '_shadow.json')
    cv._G['left'] = __import__('json').load(open(sj)).get('left_shares', {}) if os.path.exists(sj) else {}
    cv._G['jig'] = cv.jiggle_limits(bp.replace('_body.dmx', '.vmdl')); cv._G['move'] = False
    jp = cv.jiggle_params(bp.replace('_body.dmx', '.vmdl'))
    cv._G['sim'] = cv.JiggleSim(jp); cv._G['jigM'] = None
    return parts


def runs(parts):
    """every jiggle run of one() in --site mode, as [(name, records [(pose, {joint: R})])]"""
    G = cv._G; out = []; by = dict(G['poses']); run = G['run']
    G['move'] = False
    for name in dict.fromkeys(n for n, _ in cv.STRIP): out.append(('settle ' + name, [(None, cv.jig_settle(parts[0], by[name]))]))
    G['move'] = True
    G['sim'].st.clear(); steps, per = cv.runloop_steps(run); out.append(('run loop', cv.jig_run(parts[0], steps, per)))
    out.append(('settle run', [(None, cv.jig_settle(parts[0], run[0]))]))
    out.append(('demo', cv.jig_demo(parts[0], G['poses'][0][1], run)))
    G['move'] = False
    return out


def turn(R):
    """the angle (degrees) R turns by: atan2 of its skew and symmetric parts. arccos((trace - 1) / 2) can't resolve float32 matrices
    below ~0.02 degrees (sqrt of float32's epsilon) and reads any scale error as a turn"""
    w = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]]) / 2
    return float(np.degrees(np.arctan2(np.linalg.norm(w), (np.trace(R) - 1) / 2)))


def angles(a, b):
    """angle (degrees) between every pair of recorded turns"""
    d = []
    for (na, ra), (nb, rb) in zip(a, b):
        assert na == nb and len(ra) == len(rb), (na, nb, len(ra), len(rb))
        for (_, ma), (_, mb) in zip(ra, rb):
            assert ma.keys() == mb.keys()
            for j in ma:
                d.append(turn(ma[j].T @ mb[j]))
    return np.array(d)


NOISE = 1e-9


def spread(parts, name, noise=NOISE):
    """the CPU reference against itself with `noise` u added to every tip and velocity after each substep, for one of runs()' runs"""
    G = cv._G; sim = G['sim']; B, par = cv._joints(parts[0][0]); run = G['run']
    if name == 'demo': steps, every, start, move = cv.demo_hang_steps(G['poses'][0][1], run), 60 // cv.DEMO_FPS, cv.DEMO_HANG, True
    elif name == 'run loop': (steps, every), start, move = cv.runloop_steps(run), 0, True
    else:
        pose = run[0] if name == 'settle run' else dict(G['poses'])[name[7:]]
        steps, every, start, move = cv.settle_steps(pose), 0, 0, name == 'settle run'

    def go(nz):
        sim.st.clear(); out = []; rng = np.random.default_rng(1); G['move'] = move
        for k, (pose, yaw, xy) in enumerate(steps):
            a = np.radians(yaw); sim.W = (np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1.0]]), np.array([xy[0], xy[1], 0.0]))
            for _ in range(2):
                sim.step = True; cv.skin_transforms(B, par, pose)
                for j in (sim.st if nz else ()): t, v = sim.st[j]; sim.st[j] = (t + nz * rng.standard_normal(3), v + nz * rng.standard_normal(3))
            if (every and k >= start and (k - start) % every == 0) or k == len(steps) - 1: out.append((None, dict(sim.M)))
        sim.step = False; G['move'] = False
        return out
    return angles([(name, go(0.0))], [(name, go(noise))])


def gif_frames(p):
    from PIL import Image, ImageSequence
    return [np.asarray(f.convert('RGB'), np.int16) for f in ImageSequence.Iterator(Image.open(p))]


def main():
    a = sys.argv[1:]
    addon, scratch = a[0], a[1]
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    models = opt('--models', MODELS).split(',')
    poses, run = cv.load_poses(run=True)
    cv.init(poses, ('front', 'side', 'neck', 'neck_back'), True, run)
    ok = True; rows = []; sensitive = []
    for slug in ([] if '--no-parity' in a else models):
        parts = setup(addon, slug)
        n = len([j for j in cv._joints(parts[0][0])[0] if j.startswith('gmJ_')])
        cv._G['jig_cpu'] = True; t = time.time(); cpu = runs(parts); tc = time.time() - t
        cv._G['jig_cpu'] = False
        m = cv._jig_model(parts[0])
        if m is None: print('%s: no GPU path (see stderr)' % slug); ok = False; continue
        t = time.time(); cv._G.pop('jigcache', None); cv.jig_batch(parts); gb = runs(parts); tb = time.time() - t
        t = time.time(); cv._G.pop('jigcache', None); g1 = runs(parts); t1 = time.time() - t
        db, d1 = angles(cpu, gb), angles(cpu, g1)
        good = db.max() < 1.0 and db.mean() < 0.05 and d1.max() < 1.0 and d1.mean() < 0.05
        nrec = sum(len(r) for _, r in cpu)
        rows.append((slug, n, nrec, db.max(), db.mean(), d1.max(), tc, tb, t1))
        print('%-28s gmJ %3d  records %4d  batched: max %.4f mean %.5f deg  per-run: max %.4f mean %.5f  jiggle CPU %.2f s, GPU batched %.2f s, '
              'per-run %.2f s  %s' % (slug, n, nrec, db.max(), db.mean(), d1.max(), d1.mean(), tc, tb, t1, 'ok' if good else 'FAIL'), flush=True)
        worst = max(((name, float(angles([(name, r)], [(name, s)]).max())) for (name, r), (_, s) in zip(cpu, gb)), key=lambda x: x[1])
        print('    worst run: %s %.4f deg' % worst, flush=True)
        if not good:
            # is the reference itself that sensitive? The same run on the CPU (float64) with NOISE u of noise added to every tip and
            # velocity each substep: a chaotic chain moves as far, and no other arithmetic (float32, or float64 in another order) can follow it
            sp = spread(parts, worst[0])
            expl = worst[1] <= 1.5 * sp.max() and db.mean() < 0.05
            print('    the CPU reference with %g u of noise in its state moves max %.4f mean %.5f deg on that run: %s' % (
                NOISE, sp.max(), sp.mean(), 'chaotic joints, the GPU within the reference\'s own spread' if expl else 'NOT explained'), flush=True)
            sensitive.append(slug) if expl else None
            ok &= expl
    if '--no-one' not in a:
        rounds = int(opt('--rounds', 1))
        for d in ('cpu', 'gpu'): os.makedirs(os.path.join(scratch, d), exist_ok=True)
        tim = {}
        for r in range(rounds):
            for slug in models:
                for way in (('cpu', 'gpu') if r % 2 == 0 else ('gpu', 'cpu')):        # interleaved, order swapped each round
                    cv._G['jig_cpu'] = way == 'cpu'
                    t = time.time(); s, why = cv.one((slug, addon, os.path.join(scratch, way))); dt = time.time() - t
                    if why: print('one(%s) %s FAILED: %s' % (slug, way, why)); ok = False
                    tim.setdefault((slug, way), []).append(dt)
        for slug in models:
            c, g = np.mean(tim[(slug, 'cpu')]), np.mean(tim[(slug, 'gpu')])
            fa, fb = gif_frames(os.path.join(scratch, 'cpu', slug + '_run.gif')), gif_frames(os.path.join(scratch, 'gpu', slug + '_run.gif'))
            blank = [w for w, f in (('cpu', fa), ('gpu', fb)) if max(float(x.std()) for x in f) < 2.0]
            if blank: px = 'BLANK GIF (%s): nothing drawn' % ', '.join(blank); ok = False
            elif len(fa) != len(fb) or fa[0].shape != fb[0].shape: px = 'frames differ in count/size: %s %s' % ((len(fa), fa[0].shape), (len(fb), fb[0].shape))
            else:
                per = [float(np.abs(x - y).mean()) for x, y in zip(fa, fb)]
                px = 'run GIF %d frames, mean pixel diff %.3f (worst frame %.3f)' % (len(fa), np.mean(per), max(per))
            print('%-28s one(): jiggle on CPU %.1f s, on GPU %.1f s (x%.2f; each run: CPU %s, GPU %s)  %s' % (
                slug, c, g, c / g, ' '.join('%.1f' % x for x in tim[(slug, 'cpu')]), ' '.join('%.1f' % x for x in tim[(slug, 'gpu')]), px), flush=True)
    print(('PASS' if ok else 'FAIL') + (' (max < 1 degree not met, explained as chaotic: %s)' % ', '.join(sensitive) if sensitive else ''))
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
