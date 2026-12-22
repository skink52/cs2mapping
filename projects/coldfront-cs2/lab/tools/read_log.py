"""read_log.py: reads the lab's result lines (CONTRACT.md 4.2) out of a console log and prints the verdict table.
usage: python tools/read_log.py <log file> [--all] [--exp E2] [--json]
  <log file>   what tools/lab_session.py saved (out/lab_console.log), or the game's console.log if the script lines are in it
  --json       only the last LABRESULT object (one line of JSON; exit codes as below)
  --all        also every single [tlr] measurement       --exp E2   only this experiment

Takes the LAST run in the file (from the last TABLE header; without one, the [tlr] lines alone). Lines may carry a time stamp or channel
name in front. Exit code of an !auto run = its decision (LABRESULT): 0 clear (E2, E3 and E10 agree on form and architecture), 1 conflict (they
disagree), 2 incomplete (one of them is INVALID or missing), stopped, no END line or no lab lines at all. FAILs outside that are listed, not coded.
A single experiment: 0, or 1 with a FAIL. XFAIL (failed as expected: solid in E2, nocol in E3) never counts.
AI-generated (Claude) for skink52."""
import argparse, json, re, sys

RES = r'(PASS|XFAIL|FAIL|INVALID|HUMAN|INFO)'
TLT = re.compile(r'\[tlt\] +(\S+) +(\S+) +' + RES + r'(?: +(.*))?$')
TLR = re.compile(r'\[tlr\] +(\S+) +(\S+)(?: +(.*?))? *-> *' + RES + r'\s*$')
HEAD = re.compile(r'\[tlt\] ===== TABLE (\S+) =====')
END = re.compile(r'\[tlt\] ===== END pass=(\d+) fail=(\d+) invalid=(\d+) human=(\d+)(?: xfail=(\d+))? =====')
LAST = re.compile(r'\[tl\] LABRESULT (\{.*\})')
BEGIN = re.compile(r'\[tl\] auto( quick)?: about ')
NOTE = re.compile(r'\[tl\] (.*(?:VERDICT|exception|Error|CVAR|fallback).*)$', re.I)


def read(path):
    raw = open(path, 'rb').read()
    txt = raw.decode('utf-16') if raw[:2] in (b'\xff\xfe', b'\xfe\xff') else raw.decode('utf-8-sig', 'replace')
    return [l.rstrip() for l in txt.replace('\r', '\n').split('\n') if '[tl' in l]


def parse(lines):
    """-> dict(version, table: [(exp, subject, result, rest)], runs: [(exp, case, rest, result)], end: counts or None, notes, bad)"""
    out = dict(version=None, table=[], runs=[], end=None, notes=[], bad=[], result=None, open=False)
    start = max([i for i, l in enumerate(lines) if HEAD.search(l)], default=None)
    prev = max([i for i, l in enumerate(lines[:start or 0]) if END.search(l)], default=-1)      # measurements since the run before
    for i, l in enumerate(lines):
        if BEGIN.search(l): out['result'] = None; out['open'] = True          # a new run: the result before it is history
        m = LAST.search(l)
        if m:
            out['open'] = False
            try: out['result'] = json.loads(m[1])
            except ValueError: out['bad'].append(l)
            continue
        if i <= prev: continue
        m = TLR.search(l)
        if m: out['runs'].append((m[1], m[2], m[3] or '', m[4])); continue
        if start is not None and i >= start:
            m = HEAD.search(l)
            if m: out['version'] = m[1]; continue
            m = END.search(l)
            if m: out['end'] = dict(zip(('PASS', 'FAIL', 'INVALID', 'HUMAN', 'XFAIL'), (int(g or 0) for g in m.groups()))); continue
            m = TLT.search(l)
            if m: out['table'].append((m[1], m[2], m[3], m[4] or '')); continue
        m = NOTE.search(l)
        if m: out['notes'].append(m[1]); continue
        if '[tlr]' in l or ('[tlt]' in l and start is not None and i >= start): out['bad'].append(l)
    return out


def code(result, fails):
    """exit code of a finished run"""
    d = (result or {}).get('decision')
    return {'clear': 0, 'conflict': 1}.get(d, 2) if d else 1 if fails else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0]); ap.add_argument('log'); ap.add_argument('--all', action='store_true'); ap.add_argument('--exp'); ap.add_argument('--json', action='store_true')
    a = ap.parse_args(argv); r = parse(read(a.log)); want = lambda e: not a.exp or e.lower() == a.exp.lower()
    if a.json:
        if not r['result']: print('{}'); return 2
        print(json.dumps(r['result'])); return 2 if r['result'].get('status') != 'done' else code(r['result'], r['result'].get('fail'))
    if not (r['table'] or r['runs'] or r['version']):
        print('no lab lines ([tlr] / [tlt]) in %s. The game\'s own console.log may lack script output: record with tools/lab_session.py' % a.log); return 2
    if a.all or not r['table']:
        for e, c, rest, res in r['runs']:
            if want(e): print('%-8s %-5s %-24s %s' % (res, e, c, rest))
        print()
    if r['table']:
        print('TABLE %s' % r['version'])
        for e, s, res, rest in r['table']:
            if want(e): print('%-8s %-5s %-24s %s' % (res, e, s, rest))
    for n in r['notes'][-12:]: print('note     ' + n)
    for b in r['bad'][:5]: print('unread   ' + b)
    n = {k: sum(1 for t in r['table'] if t[2] == k) for k in ('PASS', 'FAIL', 'INVALID', 'HUMAN', 'INFO', 'XFAIL')}
    print('%d PASS, %d FAIL, %d INVALID, %d HUMAN, %d INFO, %d XFAIL (expected)' % tuple(n[k] for k in ('PASS', 'FAIL', 'INVALID', 'HUMAN', 'INFO', 'XFAIL')))
    if r['result']:
        print('result   ' + json.dumps(r['result'])); q = r['result']
        if q.get('decision'):
            print('DECISION %s%s: form %s, architecture %s by E2 and %s by E10' % (q['decision'], ' (provisional: quick run)' if q.get('provisional') else '', q.get('form'), q.get('arch_e2'), q.get('arch')))
            if q.get('failed'): print('also failed: ' + ', '.join(q['failed']))
    if (r['result'] or {}).get('status', 'done') == 'stopped': print('STOPPED: the last run was broken off'); return 2
    if r['open']: print('NO RESULT: a later !auto began and did not finish, or the log was cut'); return 2
    if r['end'] is None: print('NO END LINE: the run did not finish, or the log was cut'); return 2
    if any(r['end'][k] != n[k] for k in r['end']): print('warning: the END line counts %s, the table lines differ (lines lost?)' % r['end'])
    return code(r['result'], n['FAIL'] or r['end']['FAIL'])


if __name__ == '__main__': sys.exit(main())
