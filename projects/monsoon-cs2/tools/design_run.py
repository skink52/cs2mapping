"""One command for a design session: build the map with your changed tools, run the checks, print what is different from the base map.
AI-generated (Claude) for skink52. Guide: design/mapgen_cloud/USE.md. Cloud only (after `source cloud_setup.sh`).

usage: python design_run.py [--checks mesh,world,place,play,spawn] [--no-checks] [--sky] [--list N] [--jobs N]
       python design_run.py --no-gen          compare the map that is already there again
       python design_run.py --set-base        store this map and its check results as the base (design/mapgen_cloud/base)
The base is main's map on the same data file. Exit 0: built, and no check fails that passes on the base; 1: something new fails; 2: no map.
"""
import argparse, json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
CHECKS = 'mesh,play,world,place,spawn'
TIMES = re.compile(r'\(?\b\d+(?:\.\d+)? ?s\b\)?')


def results(logs, names):
    """{check: dict(fails=[...], lines={rule: text})} from the logs of run_mapgen's checks; run times are taken out of the texts"""
    out = {}
    for n in names:
        p = os.path.join(logs, n + '.log')
        if not os.path.exists(p): continue
        t = open(p, encoding='utf-8', errors='replace').read(); lines = {}
        for l in t.splitlines():
            m = re.match(r'(\d+[a-z]?| *S\d[a-z]?(?: C?T)?)[ :]', l)
            if m:
                k = m.group(1).strip()
                while k in lines: k += "'"
                lines[k] = TIMES.sub('', l).strip()
        m = re.search(r'^RESULT:?(.*)$', t, re.M); f = []
        if m and 'FAILED' in m.group(1): f = [x.strip() for x in re.sub(r'\([^()]*\)', '', TIMES.sub('', m.group(1).split('FAILED', 1)[1].lstrip(': '))).split(',') if x.strip()]
        m = re.search(r'^FAILED: (.+?) in \d+s;', t, re.M)                 # check_spawn's form
        if m: f = [x.strip() for x in m.group(1).split(',')]
        if n == 'mesh': f = [] if re.search(r' 0 bad\s*$', t) else ['bad meshes']
        if 'Traceback (most recent call last)' in t: f.append('CRASHED: ' + t.strip().splitlines()[-1][:120])
        out[n] = dict(fails=f, lines=lines)
    return out


def compare(base, new, width=230):
    """prints the check lines that changed -> the list of new failures"""
    bad = []
    for n in new:
        b = base.get(n)
        if b is None: print('%s: no base result' % n); continue
        plus = [f for f in new[n]['fails'] if f not in b['fails']]; minus = [f for f in b['fails'] if f not in new[n]['fails']]
        ch = [k for k in sorted(set(b['lines']) | set(new[n]['lines']), key=lambda k: (len(k), k)) if b['lines'].get(k) != new[n]['lines'].get(k)]
        print('%-6s %s%s%s' % (n, 'no line changed' if not ch else '%d lines changed' % len(ch), '; NEW FAILURES: ' + ', '.join(plus) if plus else '', '; fixed: ' + ', '.join(minus) if minus else ''))
        for k in ch: print('    - %s\n    + %s' % (b['lines'].get(k, '(none)')[:width], new[n]['lines'].get(k, '(none)')[:width]))
        bad += ['%s: %s' % (n, f) for f in plus]
    return bad


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--checks', default=CHECKS); ap.add_argument('--no-checks', action='store_true'); ap.add_argument('--no-gen', action='store_true'); ap.add_argument('--sky', action='store_true')
    ap.add_argument('--list', type=int, default=0, help='also list up to N nodes of each sort'); ap.add_argument('--jobs', type=int, default=2); ap.add_argument('--set-base', action='store_true')
    ap.add_argument('--base', default=os.environ.get('MAPGEN_BASE')); a = ap.parse_args()
    if not os.environ.get('MV_CLOUD_DATA') or not a.base: sys.exit('design_run: source cloud_setup.sh first')
    import vmap_digest as V
    out = os.path.normpath(os.path.join(HERE, '..', 'out')); vmap = os.path.join(out, 'addon', 'maps', 'mg_monsoon.vmap'); logs = os.path.join(out, 'logs')
    names = [] if a.no_checks else [c for c in a.checks.split(',') if c]
    if not a.set_base and not (a.no_gen and a.no_checks):
        for n in names:                                                  # a check that does not get to write must not leave an old answer
            if os.path.exists(os.path.join(logs, n + '.log')) and not a.no_gen: os.remove(os.path.join(logs, n + '.log'))
        if a.no_gen: pass
        else:
            subprocess.run([sys.executable, os.path.join(HERE, 'run_mapgen.py'), '--checks', ','.join(names), '--jobs', str(a.jobs)] + ([] if a.sky else ['--no-sky']))
            m = os.path.join(logs, 'map.log'); t = open(m, errors='replace').read() if os.path.exists(m) else ''
            if ' done: ' not in t: print('NO MAP. The end of %s:\n%s' % (m, '\n'.join(t.splitlines()[-15:]))); return 2
    N = V.nodes(vmap); R = results(logs, names)
    if a.set_base:
        os.makedirs(a.base, exist_ok=True); V.dump(vmap, os.path.join(a.base, 'map.txt.gz'))
        json.dump(R, open(os.path.join(a.base, 'checks.json'), 'w'), indent=1, sort_keys=True); print('base: %s (%s)' % (a.base, ', '.join(R))); return 0
    print('\n== map against the base'); d = V.differences(V.read_dump(os.path.join(a.base, 'map.txt.gz')), N); V.report(d, names=('the base', 'yours'))
    if a.list:
        for x, _, w in d['changed'][:a.list]: print('  changed %s %s at %s: %s' % (V.label(x), x[V.NAME], x[V.POS], '; '.join(w)[:180]))
        for t, what in (('gone', 'gone'), ('new', 'new')):
            for x in d[t][:a.list]: print('  %s %s %s at %s' % (what, V.label(x), x[V.NAME], x[V.POS]))
    if not names: return 0
    print('\n== checks against the base'); bad = compare(json.load(open(os.path.join(a.base, 'checks.json'))), R)
    print('\nRESULT: ' + ('nothing fails that passes on the base' if not bad else 'NEW FAILURES: ' + ' | '.join(bad)))
    return 1 if bad else 0


if __name__ == '__main__': sys.exit(main())
