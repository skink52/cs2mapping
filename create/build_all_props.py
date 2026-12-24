"""Builds every procedural prop from spec modules and records model path, triangle counts and bounds per prop in props.json
(placer.py and clean_stale.py read it). Each spec module provides specs() -> {name: spec} (a spec is what build_prop.build takes);
a module with only spec() gives one prop named after the module (p_sandbag -> sandbag). A spec may be a callable returning the spec
(built lazily, so listing many heavy props costs nothing until they are built).

usage: build_all_props.py <module>[,<module>...] [prop names...] [--no-preview]
       build_all_props.py props.list.json [prop names...]      JSON: {"modules": ["p_sandbag", "p_crates"]}
Prop names limit the build to those props; props.json keeps entries from earlier runs. Spec modules are imported from this
folder or from the current directory. Output: $CS2_ADDON_OUT (models/<CS2_MODEL_PREFIX>/<name>/...), props.json next to it.
Two builds may run side by side: each adds its own prop to props.json as it is on disk at that moment (lock file props.json.lock).
toolkit.json "props" (see modelio.CONF) = {"modules": [...], "calls": {name: ["module.func", [args], {kwargs}]}} sets the project's
props; then every argument is a prop name: build_all_props.py [prop names...] [--no-preview].

From trenchwarfare-cs2/tools/build_all_props.py (MIT), made project-neutral.
"""
import os, sys, json, importlib, time, traceback
sys.path.insert(0, os.getcwd())
import build_prop

PROPS_JSON = os.path.join(os.path.dirname(os.path.abspath(build_prop.OUT)), 'props.json')


def all_specs(modules, calls=None):
    sp = {}
    for n, (fn, args, kw) in (calls or {}).items():
        mod, f = fn.rsplit('.', 1)
        sp[n] = getattr(importlib.import_module(mod), f)(*args, **kw)
    for name in modules:
        mod = importlib.import_module(name)
        if hasattr(mod, 'specs'): sp.update(mod.specs())
        elif hasattr(mod, 'spec'): sp[name[2:] if name.startswith('p_') else name] = mod.spec()
        else: print('%s: no specs() or spec()' % name)
    return sp


def _again(fn, tries=100):
    """fn(), tried again while Windows refuses it because another program has the file open"""
    for k in range(tries):
        try: return fn()
        except PermissionError:
            if k == tries - 1: raise
            time.sleep(0.05)


def save(n, entry, path=None, stale=60.0):
    """puts one prop into props.json as it is on disk now -> all entries. Two builds side by side keep each other's props: lock file, read
    again, write beside it, rename. However long the queue is, nobody goes on without the lock; a lock file older than `stale` seconds was
    left behind by a build that was ended, and is taken away."""
    path = path or PROPS_JSON; lock = path + '.lock'; gone = 0; os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    while True:
        try: os.close(os.open(lock, os.O_CREAT | os.O_EXCL)); break
        except OSError as e:                                     # it is there, or (Windows) just being deleted
            try:
                if time.time() - os.path.getmtime(lock) > stale: os.remove(lock); continue
            except FileNotFoundError:
                gone += 1
                if gone > 200: raise e                           # no lock and none can be made: the folder can't be written to
            except OSError: pass
            time.sleep(0.05)
    try:
        def read():
            with open(path) as f: return json.load(f)
        now = _again(read) if os.path.exists(path) else {}
        now[n] = entry; tmp = '%s.%d' % (path, os.getpid())
        with open(tmp, 'w') as f: json.dump(now, f, indent=1)
        _again(lambda: os.replace(tmp, path))
    finally:
        try: _again(lambda: os.remove(lock))
        except OSError: pass
    return now


def main(argv):
    preview = '--no-preview' not in argv
    argv = [a for a in argv if a != '--no-preview']
    conf = build_prop.CONF.get('props')
    if conf:
        modules, calls, names = conf.get('modules', []), conf.get('calls'), argv
    elif not argv:
        print(__doc__); return 2
    else:
        first, names, calls = argv[0], argv[1:], None
        modules = json.load(open(first))['modules'] if first.endswith('.json') else [m for m in first.split(',') if m]
    info = json.load(open(PROPS_JSON)) if os.path.exists(PROPS_JSON) else {}
    sp = all_specs(modules, calls)
    bad = 0
    for n in (names or sorted(sp)):
        if n not in sp: print('no spec', n); bad += 1; continue
        try:
            spec = sp[n]() if callable(sp[n]) else sp[n]      # a callable spec builds its meshes only when asked for
            info.update(save(n, build_prop.build(n, spec, preview=preview)))
        except Exception:
            traceback.print_exc(); bad += 1
    print('done: %d props in %s, %d failed' % (len(info), PROPS_JSON, bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
