"""Compare the PC copy of the pipeline with this clone and copy across what changed (the PC copy is what runs).

  python cs2mapping.py sync-pc [--apply] [--untracked] [--force] [--json]
  python tools/syncpc.py [--apply] [--untracked] [--force] [--json]

Where each repo file goes is docs/porting/setup.md "Where the repo goes on the PC": tools/ (not tools/weapons/) and autoport/ into the
workspace (C:\\source1\\cs2port by default), docs/porting/pipeline.md as cs2_port_pipeline.md, the PC scripts next to them, the two
importer helpers into <CS2>\\game\\csgo\\import_scripts\\, the stock prop facts into the workspace's data\\. Roots come from
tools/cs2paths.py (argument, environment variable, cs2mapping.toml, default).

Files are compared by content, CRLF and LF counted the same. Without --apply nothing is written: it lists each file as
  new        in the clone, not on the PC
  changed    on both, different content
  kept       different, but the PC copy is meant to differ (KEEP_PC: merge those by hand)
  pc-edited  different, and the PC copy matches no committed version of the file and not what sync-pc last copied there
             (workspace/.syncpc_copied.json): someone edited it on the PC. Left alone unless --force (bring the edit into the clone)
  untracked  a file git doesn't track yet (another session's work in progress): left alone unless --untracked
and, separately, code files that are only on the PC (never deleted; look at them). --apply copies new and changed files with
safepath.copy_atomic (temporary file, read back, SHA-256 checked, then moved into place) and reads each one back again.
A changed file whose PC copy is an older committed version is safe to replace. Exit code: 0 = nothing to do or everything copied, 1 = something left to copy (dry run) or a copy failed.
"""
import argparse, json, os, subprocess, sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
if TOOLS not in sys.path: sys.path.insert(0, TOOLS)
import safepath  # noqa: E402

SCRIPTS_TO_WORKSPACE = ('run_import.bat', 'run_build.bat', 'build_maps.ps1', 'run_import_then_build.bat', 'run_build_one_example.bat',
                        'run_fixrefs.bat', 'modelsfromrefs.py', 'make_import_map_auto.py')
# (repo path, or a folder ending in '/'; path under the root; root key in cs2paths)
RULES = [('tools/', 'tools/', 'workspace'),
         ('autoport/', 'autoport/', 'workspace'),
         ('docs/porting/pipeline.md', 'cs2_port_pipeline.md', 'workspace'),
         ('data/stock_prop_facts.jsonl', 'data/stock_prop_facts.jsonl', 'workspace'),
         ('data/stock_prop_facts.LICENSE', 'data/stock_prop_facts.LICENSE', 'workspace'),
         ('create/s2/kv3bin.py', 'tools/kv3bin.py', 'workspace')] + \
        [('scripts/' + f, f, 'workspace') for f in SCRIPTS_TO_WORKSPACE] + \
        [('scripts/post_import_cleanup.py', 'game/csgo/import_scripts/post_import_cleanup.py', 'cs2_root'),
         ('scripts/vmap_refs.py', 'game/csgo/import_scripts/vmap_refs.py', 'cs2_root')]
SKIP = ('tools/weapons/',)
SKIP_PARTS = ('__pycache__',)
KEEP_PC = {'scripts/build_maps.ps1': "the PC copy bakes full builds at a 2048 lightmap, the repo's at 1024 (mg_trenchwarfare needs 2048); "
                                     'merge other changes by hand'}
PC_ONLY_EXT = ('.py', '.bat', '.ps1', '.md', '.mjs', '.js')
PC_ONLY_SKIP = ('tools/addon_template/',)


def same_text(a, b):
    """same bytes, ignoring CRLF / LF (a copy made on Windows may differ only in line endings)"""
    try:
        with open(a, 'rb') as f, open(b, 'rb') as g:
            return f.read().replace(b'\r\n', b'\n') == g.read().replace(b'\r\n', b'\n')
    except OSError:
        return False


def _skipped(rel):
    return rel.startswith(SKIP) or any(p in SKIP_PARTS for p in rel.split('/')) or rel.endswith('.pyc')


def repo_files(repo):
    """{relative path: tracked?} for the files the rules cover: git's list (tracked, plus untracked files it doesn't ignore), or a
    plain walk when the folder is not a git checkout (every file counts as tracked then)"""
    tops = sorted({r[0] for r in RULES})
    try:
        tracked = subprocess.run(['git', 'ls-files', '-z', '--'] + tops, cwd=repo, capture_output=True, check=True).stdout
        others = subprocess.run(['git', 'ls-files', '-z', '--others', '--exclude-standard', '--'] + tops, cwd=repo,
                                capture_output=True, check=True).stdout
        out = {p: True for p in tracked.decode('utf-8').split('\0') if p}
        out.update({p: False for p in others.decode('utf-8').split('\0') if p})
    except (OSError, subprocess.CalledProcessError):
        out = {}
        for top in tops:
            full = os.path.join(repo, top)
            if os.path.isfile(full): out[top] = True
            for d, _, fs in os.walk(full):
                for f in fs: out[os.path.relpath(os.path.join(d, f), repo).replace('\\', '/')] = True
    return {p: t for p, t in out.items() if not _skipped(p) and os.path.isfile(os.path.join(repo, p))}


def _blob(data):
    """git's blob id of data with CRLF made LF (as the clone holds it)"""
    import hashlib
    data = data.replace(b'\r\n', b'\n')
    return hashlib.sha1(b'blob %d\0' % len(data) + data).hexdigest()


def history_blobs(repo, rel):
    """blob ids every commit gave this file, or None when git can't say"""
    try:
        out = subprocess.run(['git', 'log', '--all', '--format=', '--raw', '--no-abbrev', '--', rel], cwd=repo,
                             capture_output=True, check=True).stdout.decode('utf-8', 'replace')
    except (OSError, subprocess.CalledProcessError):
        return None
    ids = set()
    for line in out.splitlines():
        f = line.split()
        if line.startswith(':') and len(f) >= 4: ids.update(f[2:4])
    return ids


def target(rel, roots):
    for src, dst, key in RULES:
        if rel == src or (src.endswith('/') and rel.startswith(src)):
            root = roots.get(key)
            if not root: return None
            return os.path.join(root, *(dst + rel[len(src):] if src.endswith('/') else dst).split('/'))
    return None


COPIED = '.syncpc_copied.json'     # in the workspace: {repo path: blob id} of what sync-pc last copied there


def copied_record(roots):
    import json
    try:
        with open(os.path.join(roots['workspace'], COPIED), encoding='utf-8') as f: return json.load(f)
    except (OSError, ValueError, KeyError): return {}


def plan(repo, roots, untracked=False, force=False):
    files = repo_files(repo)
    copied = copied_record(roots)
    items = []
    for rel in sorted(files):
        dst = target(rel, roots)
        if dst is None: continue
        src = os.path.join(repo, rel)
        if os.path.normcase(os.path.abspath(src)) == os.path.normcase(os.path.abspath(dst)): continue    # the clone is the PC copy
        if not os.path.exists(dst): state = 'new'
        elif same_text(src, dst): state = 'same'
        elif rel in KEEP_PC: state = 'kept'
        else:
            state = 'changed'
            known = history_blobs(repo, rel) if files[rel] else None
            if known is not None and copied.get(rel): known.add(copied[rel])     # uncommitted work sync-pc itself copied
            if known is not None and not force:
                with open(dst, 'rb') as f:
                    if _blob(f.read()) not in known: state = 'pc-edited'
        if state in ('new', 'changed') and not files[rel] and not untracked: state = 'untracked'
        items.append({'repo': rel, 'pc': dst, 'state': state, 'why': KEEP_PC.get(rel, '')})
    # code files only on the PC, in the folders the repo mirrors
    have = {os.path.normcase(os.path.abspath(i['pc'])) for i in items}
    pc_only = []
    ws = roots.get('workspace')
    for top in ('tools', 'autoport'):
        base = os.path.join(ws, top) if ws else None
        if not base or not os.path.isdir(base) or safepath.is_link(base): continue
        for d, dirs, fs in os.walk(base):
            dirs[:] = [x for x in dirs if x not in SKIP_PARTS and not safepath.is_link(os.path.join(d, x))]
            for f in fs:
                p = os.path.join(d, f); rel = top + '/' + os.path.relpath(p, base).replace('\\', '/')
                if f.endswith(PC_ONLY_EXT) and not rel.startswith(PC_ONLY_SKIP) and os.path.normcase(os.path.abspath(p)) not in have:
                    pc_only.append(p)
    return {'items': items, 'pc_only': sorted(pc_only),
            'counts': {k: sum(1 for i in items if i['state'] == k) for k in ('same', 'new', 'changed', 'kept', 'pc-edited', 'untracked')}}


def apply(p, repo, roots=None):
    done, failed = [], []
    rec = copied_record(roots) if roots else None
    for i in p['items']:
        if i['state'] not in ('new', 'changed'): continue
        src, dst = os.path.join(repo, i['repo']), i['pc']
        try:
            r = safepath.copy_atomic(src, dst)
            if not same_text(src, dst): raise OSError('read back differs')
            done.append({'repo': i['repo'], 'pc': dst, 'op': r['op'], 'bytes': os.path.getsize(dst)})
            if rec is not None:
                with open(src, 'rb') as f: rec[i['repo']] = _blob(f.read())
        except OSError as e:
            failed.append({'repo': i['repo'], 'pc': dst, 'error': str(e)})
    if rec is not None and done:
        import json
        tmp = os.path.join(roots['workspace'], COPIED + '.tmp')
        with open(tmp, 'w', encoding='utf-8') as f: json.dump(rec, f, indent=0, sort_keys=True)
        os.replace(tmp, os.path.join(roots['workspace'], COPIED))
    return done, failed


def roots_from_settings():
    import cs2paths
    r = cs2paths.resolve()
    return {k: r[k]['value'] for k in ('workspace', 'cs2_root') if r.get(k) and r[k].get('value')}


def show(p, done=None, failed=None):
    c = p['counts']
    print('PC copy against this clone: %d same, %d new, %d changed, %d kept (meant to differ), %d edited on the PC, %d untracked'
          % (c['same'], c['new'], c['changed'], c['kept'], c['pc-edited'], c['untracked']))
    for state in ('new', 'changed', 'kept', 'pc-edited', 'untracked'):
        for i in p['items']:
            if i['state'] == state:
                print('  %-9s %s -> %s%s' % (state, i['repo'], i['pc'], ('  (' + i['why'] + ')') if i['why'] else ''))
    if p['pc_only']:
        print('only on the PC (left alone; look at them): %d' % len(p['pc_only']))
        for x in p['pc_only'][:40]: print('  ' + x)
        if len(p['pc_only']) > 40: print('  ...')
    if done is not None:
        for d in done: print('  copied    %s (%d bytes, read back)' % (d['pc'], d['bytes']))
        for f in failed: print('  FAILED    %s: %s' % (f['pc'], f['error']))
    elif c['new'] or c['changed']:
        print('dry run: nothing written. --apply copies the %d new and changed files.' % (c['new'] + c['changed']))


def main(argv=None, repo=None, roots=None):
    ap = argparse.ArgumentParser(prog='sync-pc', description='compare the PC copy with this clone; --apply copies what changed')
    ap.add_argument('--apply', action='store_true', help='copy new and changed files (never deletes, never touches kept files)')
    ap.add_argument('--untracked', action='store_true', help="also copy files git doesn't track yet")
    ap.add_argument('--force', action='store_true', help='also replace PC copies that were edited on the PC (pc-edited)')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args(argv)
    repo = repo or os.path.dirname(TOOLS)
    roots = roots if roots is not None else roots_from_settings()
    p = plan(repo, roots, a.untracked, a.force)
    done = failed = None
    if a.apply:
        done, failed = apply(p, repo, roots)
    if a.json:
        print(json.dumps(dict(p, copied=done, failed=failed), indent=1))
    else:
        show(p, done, failed)
    if a.apply: return 1 if failed else 0
    return 1 if p['counts']['new'] or p['counts']['changed'] else 0


if __name__ == '__main__':
    sys.exit(main())
