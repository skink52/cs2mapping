"""Which files does a tool ask for, and which of them are missing? Runs a script unchanged and logs every open / exists / isfile.

usage: python trace_inputs.py <out.json> <script.py> [its arguments]
AI-generated (Claude) for skink52. The list behind design/mapgen_cloud/NEEDS.md. Writes {path: {found, how, n, by: [file:line, ...]}};
python's own and installed packages' files are left out. Child processes are not followed.
"""
import atexit, builtins, json, os, runpy, sys
REC = {}
HERE = os.path.dirname(os.path.abspath(__file__))


def note(path, how, found):
    if isinstance(path, bytes): path = path.decode('utf-8', 'replace')
    if not isinstance(path, (str, os.PathLike)): return
    p = os.path.normpath(str(path)).replace('\\', '/')
    f = sys._getframe(2)
    while f and (f.f_code.co_filename.startswith('<') or f.f_code.co_filename == __file__ or 'site-packages' in f.f_code.co_filename
                 or os.sep + 'lib' + os.sep + 'python' in f.f_code.co_filename): f = f.f_back
    if f is None or '/lib/python' in p or 'site-packages' in p or p.endswith(('.pyc', '.py')): return
    r = REC.setdefault(p, dict(found=found, how=[], n=0, by=[])); r['n'] += 1; r['found'] = r['found'] and found
    if how not in r['how']: r['how'].append(how)
    w = '%s:%d' % (os.path.basename(f.f_code.co_filename), f.f_lineno)
    if w not in r['by'] and len(r['by']) < 8: r['by'].append(w)


def main():
    out, script = sys.argv[1], os.path.abspath(sys.argv[2]); sys.argv = sys.argv[2:]
    sys.path[0] = os.path.dirname(script)
    real = {}
    for n in ('exists', 'isfile', 'isdir', 'getsize', 'getmtime'):
        real[n] = getattr(os.path, n)
        def w(p, n=n):
            ok = real['exists'](p) if n[0] == 'g' else real[n](p)
            note(p, n, bool(ok)); return real[n](p)
        setattr(os.path, n, w)
    op = builtins.open
    def o(p, mode='r', *a, **k):
        if 'r' in mode and not isinstance(p, int): note(p, 'open', real['exists'](p))
        return op(p, mode, *a, **k)
    builtins.open = o
    atexit.register(lambda: json.dump(dict(sorted(REC.items())), op(out, 'w'), indent=1))
    runpy.run_path(script, run_name='__main__')


if __name__ == '__main__': main()
