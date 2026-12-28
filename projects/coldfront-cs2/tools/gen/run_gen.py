"""run_gen.py: one command that writes mg_coldfront.vmap and mg_coldfront_3dskybox.vmap from data/layout_blockout.json, then checks them.

  python tools/gen/run_gen.py                      grey look, all passes, both files, checks -> D:/work/warfare3/gen
  python tools/gen/run_gen.py --look full          stock materials instead of grey
  python tools/gen/run_gen.py --only town          one builder's pass, seconds; the terrain sheet is left out unless ground is named; give --out a folder of your own
  python tools/gen/run_gen.py --no-tools           skip mapdigest, check_mesh and mapsanity; --no-checks skips all; --own uses our compiled models
  --strict: exit 1 when a check is red.  Run it below normal priority with OMP_NUM_THREADS=2; it does that for itself where it can.
Same layout and same code give the same bytes. No CS2 and no compiler is started. AI-generated (Claude) for skink52."""
import argparse, hashlib, importlib, json, os, re, sys, time
os.environ.setdefault('OMP_NUM_THREADS', '2'); sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ctx as X

PASSES = ('ground', 'town', 'play', 'light')              # order of build; plan() runs first for all of them, in the order below
PLANS = ('town', 'play', 'light', 'ground')


def digest(p): h = hashlib.sha256(); h.update(open(p, 'rb').read()); return h.hexdigest()


def own_names(C, vmaps):
    """models and materials the written files name that the install does not have: ours. Read from the files themselves, so nothing a pass writes past C.mesh is missed"""
    n = {x.decode() for p in vmaps for x in re.findall(rb'(?:materials|models)/[\w/.\- ]+?\.(?:vmat|vmdl)', open(p, 'rb').read())}; return sorted(n - C.pak)


def own_check(C, own):
    """the line 'materials and models in the install' of checks.py always passes with --own; this one looks where our files are made (the sky lies in <out>/addon)"""
    d = C.out + '/addon'; sky = {n for n in own if os.path.exists(d + '/' + n)}; own = [n for n in own if n not in sky]
    here = X.own_addon.built() if own else (); miss = [n for n in own if n.lower() not in here] if C.own else own
    return 'our own models and materials are built', not miss, '%d of %d, and %d in the map\'s own folder' % (len(own) - len(miss), len(own), len(sky)), '; '.join(miss[:12])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('--look', choices=('grey', 'full'), default='grey')
    ap.add_argument('--out', default=X.GEN); ap.add_argument('--layout', default=X.LAYOUT); ap.add_argument('--only', default='')
    for f in ('--own', '--no-checks', '--no-tools', '--no-sky', '--strict'): ap.add_argument(f, action='store_true')
    a = ap.parse_args(); t0 = time.time(); only = [q for q in a.only.split(',') if q]; go = [q for q in PASSES if not only or q in only or q == 'ground']
    def say(s): print('[%6.1f s] %s' % (time.time() - t0, s), flush=True)
    say('layout, raster, template'); C = X.Ctx(a.layout, a.out, a.look, a.own, log=say); X.polite()
    C.quick = bool(only) and 'ground' not in only; M = {q: importlib.import_module(q) for q in PASSES}
    for q in PLANS: M[q].plan(C)
    say('plan: %d holes, %d kept-clear places' % (len(C.holes), len(C.keep)))
    for i, q in enumerate(go): t = time.time(); n = dict(C.stats); M[q].build(C); say('pass %d of %d %-6s %5.1f s  %s' % (i + 1, len(go), q, time.time() - t, sums(C.stats, n)))
    if C.own and a.look == 'full' and (not only or 'extras' in only): import extras; t = time.time(); n = dict(C.stats); extras.build(C); say('extras %5.1f s  %s' % (time.time() - t, sums(C.stats, n)))
    vmaps = [C.finish()]; C.main = dict(names=dict(C.names), keys=set(C._n) | getattr(C, 'prop_keys', set()), stats=dict(C.stats)); C.world_json(); say('written ' + vmaps[0])
    if not a.no_sky and not only: C.names, C._n = {}, {}; vmaps.append(M['light'].build_sky(C)); say('written ' + vmaps[-1])
    for n in C.notes: say('note: ' + n)
    red = 0; own = own_names(C, vmaps)
    if not a.no_checks:
        import checks
        for n, ok, v, t in checks.run(C, vmaps, not a.no_tools) + [own_check(C, own)] if not only else partial(checks, C):
            red += ok is False; print('  %-6s %-52s %s%s' % ({True: 'ok', False: 'RED', None: 'yellow'}[ok], n, v, '  | ' + t if t and ok is not True else ''))
    rep = dict(seconds=round(time.time() - t0, 1), look=a.look, own=own, passes=go, layout=X.sha(a.layout), stats=C.main['stats'], notes=C.notes, refused=C.bad, red=red,
        sha256={os.path.basename(p): digest(p) for p in vmaps}, peak_mb=peak())
    with open(C.out + '/run.json', 'w', encoding='utf8') as f: json.dump(rep, f, indent=1)
    say('done: %d red, peak %s MB, %s' % (red, rep['peak_mb'], ' '.join('%s %s' % (k, v[:12]) for k, v in rep['sha256'].items()))); return 1 if red and a.strict else 0


def partial(checks, C):
    """a run of some passes only: just what the writer refused"""
    red = [n for n in C.notes if n.startswith('RED')] + C.bad; return [('shapes the writer refused, places a pass could not fill', not red, len(red), '; '.join(red[:12]))]


def sums(new, old):
    return ', '.join('%s %d' % (k, v - old.get(k, 0)) for k, v in sorted(new.items()) if v != old.get(k,
        0) and not k.startswith('ent/')) + ', entities %d' % (sum(v - old.get(k, 0) for k, v in new.items() if k.startswith('ent/')))


def peak():
    try: import psutil; m = psutil.Process().memory_info(); return round(getattr(m, 'peak_wset', m.rss) / 1e6)
    except ImportError: return None


if __name__ == '__main__': sys.exit(main())
