"""Builds every procedural prop from spec modules and records model path, triangle counts and bounds per prop in props.json
(placer.py and clean_stale.py read it). Each spec module provides specs() -> {name: spec} (a spec is what build_prop.build takes);
a module with only spec() gives one prop named after the module (p_sandbag -> sandbag). A spec may be a callable returning the spec
(built lazily, so listing many heavy props costs nothing until they are built).

usage: build_all_props.py <module>[,<module>...] [prop names...] [--no-preview]
       build_all_props.py props.list.json [prop names...]      JSON: {"modules": ["p_sandbag", "p_crates"]}
Prop names limit the build to those props; props.json keeps entries from earlier runs. Spec modules are imported from this
folder or from the current directory. Output: $CS2_ADDON_OUT (models/<CS2_MODEL_PREFIX>/<name>/...), props.json next to it.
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


def save(n, info):
    """adds one prop to props.json as it is on disk now, so that two builds side by side keep each other's entries"""
    lock = PROPS_JSON + '.lock'; t = time.time()
    while True:
        try: os.close(os.open(lock, os.O_CREAT | os.O_EXCL)); break
        except OSError:
            if time.time() - t > 30: break                      # left behind by a build that was ended
            time.sleep(0.1)
    try:
        now = json.load(open(PROPS_JSON)) if os.path.exists(PROPS_JSON) else {}
        now[n] = info[n]; info.update(now); tmp = '%s.%d' % (PROPS_JSON, os.getpid())
        with open(tmp, 'w') as f: json.dump(now, f, indent=1)
        os.replace(tmp, PROPS_JSON)
    finally:
        if os.path.exists(lock): os.remove(lock)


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
            info[n] = build_prop.build(n, spec, preview=preview)
        except Exception:
            traceback.print_exc(); bad += 1
        os.makedirs(os.path.dirname(PROPS_JSON), exist_ok=True)
        if n in info: save(n, info)
    print('done: %d props in %s, %d failed' % (len(info), PROPS_JSON, bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
