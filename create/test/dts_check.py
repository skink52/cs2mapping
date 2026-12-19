"""Is create/test/point_script.d.ts still Valve's current typings, and are the project copies still the same file?

  python create/test/dts_check.py                  compare with Valve's copy in the CS2 install (when there is one) and every copy
                                                   create/libsync.json lists for it
  python create/test/dts_check.py --install        only Valve's copy: <CS2>/content/csgo_addons/cs_script_demo/maps/scripts/point_script.d.ts
                                                   (the CS2 folder from tools/cs2paths.py; read only)
  python create/test/dts_check.py --copies         only the libsync copies (what CI runs; needs no CS2)
  python create/test/dts_check.py --remote         the newest copy GameTracking-CS2 has recorded, read with `gh api` (read only, no clone;
                                                   by hand only, never in CI: it needs the network and a gh login)
  python create/test/dts_check.py --against FILE   one other file
  [--dts FILE]  the file to compare (default: point_script.d.ts next to this file)   [--json]

Line endings are ignored (CR removed). For each copy that differs it prints the declarations added, removed and changed, read with
api.py's parser, or "comments or whitespace only" when no declaration moved. Exit 1 when anything differs, 0 when all match,
2 when nothing could be compared. A missing install copy is reported and skipped.

Why: Valve changes the typings with CS2 updates; api.py, tscheck.sh and the mock engine all read this file, so a stale copy makes
every check answer for an older API. The copy here matched Valve's install copy on build 2000955 (16 Dec 2026). Standard library only.
"""
import argparse, base64, json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import api  # noqa: E402

DTS = os.path.join(HERE, 'point_script.d.ts')
LIBSYNC = os.path.join(REPO, 'create', 'libsync.json')
CANON = 'create/test/point_script.d.ts'
INSTALL_REL = os.path.join('content', 'csgo_addons', 'cs_script_demo', 'maps', 'scripts', 'point_script.d.ts')
REMOTE = 'repos/SteamTracking/GameTracking-CS2/contents/content/csgo_addons/cs_script_demo/maps/scripts/point_script.d.ts'


def read(path):
    with open(path, encoding='utf-8', errors='replace', newline='') as f:
        return f.read().replace('\r', '')


def decl_map(text):
    """{(container, name): [signature, ...]} (a list: overloads share a name)"""
    out = {}
    for d in api.parse_text(text):
        out.setdefault((d['container'], d['name']), []).append(d['sig'] + ('  @deprecated' if d['deprecated'] else ''))
    return out


def diff(ours, theirs):
    """-> {'same': bool, 'added': [...], 'removed': [...], 'changed': [...]} for theirs against ours (added = in theirs only)"""
    if ours == theirs: return {'same': True, 'added': [], 'removed': [], 'changed': []}
    a, b = decl_map(ours), decl_map(theirs)
    label = lambda k: (k[0] + '.' if k[0] else '') + k[1]
    added = ['%s: %s' % (label(k), ' | '.join(b[k])) for k in sorted(set(b) - set(a))]
    removed = ['%s: %s' % (label(k), ' | '.join(a[k])) for k in sorted(set(a) - set(b))]
    changed = ['%s: %s  ->  %s' % (label(k), ' | '.join(a[k]), ' | '.join(b[k])) for k in sorted(set(a) & set(b)) if a[k] != b[k]]
    return {'same': False, 'added': added, 'removed': removed, 'changed': changed}


def copies():
    """[(label, path)] for every libsync copy of the typings (projects/<name>/<path>)"""
    with open(LIBSYNC, encoding='utf-8') as f:
        outs = json.load(f).get('copies', {}).get(CANON, {})
    res = []
    for repo, v in sorted(outs.items()):
        for p in ([v] if isinstance(v, str) else v):
            res.append(('%s:%s' % (repo, p), os.path.join(REPO, p) if repo == 'cs2mapping' else os.path.join(REPO, 'projects', repo, p)))
    return res


def install_path():
    sys.path.insert(0, os.path.join(REPO, 'tools'))
    try:
        import cs2paths
        root = cs2paths.get('cs2_root')
    except Exception:                                        # noqa: BLE001 (no settings, odd PC: just skip)
        root = None
    return os.path.join(root, INSTALL_REL) if root else None


def remote_text():
    r = subprocess.run(['gh', 'api', REMOTE], capture_output=True, text=True)
    if r.returncode != 0: raise RuntimeError('gh api failed: ' + (r.stderr.strip() or r.stdout.strip())[:300])
    j = json.loads(r.stdout)
    return base64.b64decode(j['content']).decode('utf-8', 'replace').replace('\r', '')


def main(argv=None):
    ap = argparse.ArgumentParser(description='Compare point_script.d.ts with Valve\'s copy and the project copies')
    ap.add_argument('--install', action='store_true'); ap.add_argument('--copies', action='store_true'); ap.add_argument('--remote', action='store_true')
    ap.add_argument('--against', action='append', default=[], metavar='FILE'); ap.add_argument('--dts', default=DTS); ap.add_argument('--json', action='store_true')
    a = ap.parse_args(argv)
    if not (a.install or a.copies or a.remote or a.against): a.install = a.copies = True
    ours = read(a.dts)
    targets, notes = [], []                                  # targets: (label, text or None, why missing)
    if a.install:
        p = install_path()
        if p and os.path.isfile(p): targets.append(('Valve install copy ' + p, read(p), ''))
        else: notes.append('no install copy (%s): skipped' % (p or 'no CS2 folder'))
    if a.copies:
        for label, p in copies():
            targets.append((label, read(p) if os.path.isfile(p) else None, 'missing'))
    if a.remote:
        try: targets.append(('GameTracking-CS2 (newest)', remote_text(), ''))
        except (RuntimeError, OSError, ValueError, KeyError) as ex: notes.append('remote: %s' % ex)
    for p in a.against:
        targets.append((p, read(p) if os.path.isfile(p) else None, 'missing'))
    rows, bad = [], 0
    for label, text, why in targets:
        if text is None: rows.append({'target': label, 'state': why}); bad += 1; continue
        d = diff(ours, text)
        state = 'same' if d['same'] else ('differs' if d['added'] or d['removed'] or d['changed'] else 'comments')
        rows.append(dict(d, target=label, state=state)); bad += state != 'same'
    if a.json:
        print(json.dumps({'dts': a.dts, 'compared': len(rows), 'different': bad, 'notes': notes, 'targets': rows}, indent=1))
    else:
        for n in notes: print('note: ' + n)
        for r in rows:
            if r['state'] == 'same': print('SAME     ' + r['target']); continue
            if r['state'] == 'missing': print('MISSING  ' + r['target']); continue
            print('DIFFERS  %s%s' % (r['target'], ' (comments or whitespace only)' if r['state'] == 'comments' else ''))
            for k, sign in (('added', '+'), ('removed', '-'), ('changed', '~')):
                for x in r[k][:40]: print('  %s %s' % (sign, x[:300]))
                if len(r[k]) > 40: print('  %s ... %d more' % (sign, len(r[k]) - 40))
        print('dts_check: %d compared, %d different%s' % (len(rows), bad, ' (+ = only in the other copy, - = only in ours)' if bad else ''))
    if not rows: return 2
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
