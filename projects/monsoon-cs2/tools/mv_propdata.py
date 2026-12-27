"""mv_propdata.py: props that CS2 deletes when the map starts. A prop_dynamic whose model carries prop_data without `allowstatic = true` (every weapon model, stock or ours; many stock physics props) is removed at
the spawn: "...uses model ... which has propdata which means that it be used on a prop_physics or prop_door_xxx. DELETED." prop_dynamic_override takes such models (docs/reference/cs2-gotchas.md g-1fc185).
  python tools/mv_propdata.py <map .vmap or compiled .vpk> [...] [--game <game addon folder>]...      names each such prop with its place; exit 1 when there is one. Reads files only
Checked against the console of a dedicated server (27 Dec 2026, mg_monsoon mv-2.11: the same 12 props). AI-generated (Claude) for skink52."""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); CLASSES = ('prop_dynamic',)
REPO = next((r for r in (os.path.abspath(os.path.join(HERE, '..', '..', '..')), r'C:\source1\cs2mapping') if os.path.isfile(os.path.join(r, 'create', 's2', 'kv3bin.py'))), '')
sys.path[:0] = [p for p in (os.path.join(REPO, 'create', 's2'),) if p not in sys.path]


class Models:
    def __init__(s, game=()):
        import vtexread; s.V, s.idx, s.game, s.memo = vtexread, vtexread.index(), list(game), {}

    def data(s, rel):
        for r in s.game:
            f = os.path.join(r, *(rel + '_c').split('/'))
            if os.path.isfile(f):
                with open(f, 'rb') as h: return h.read()
        return s.V.vpk_read(rel + '_c') if rel + '_c' in s.idx else None

    def bad(s, rel):
        """True: a prop_dynamic with this model is deleted. None: the model could not be read"""
        rel = rel.replace('\\', '/').lower()
        if rel not in s.memo:
            import kv3bin
            b = s.data(rel); s.memo[rel] = None
            if b is not None:
                t = str((kv3bin.decode_resource(b).get('m_modelInfo') or {}).get('m_keyValueText') or ''); m = re.search(r'\bprop_data\s*=\s*\{(.*?)\n\t\}', t, re.S)
                s.memo[rel] = bool(m) and not re.search(r'allowstatic\s*=\s*(true|1)\b', m.group(1))
        return s.memo[rel]


def check(props, game=()):
    """props: [(classname, targetname, model, origin)] -> (those CS2 deletes, models that could not be read)"""
    M = Models(game); hit = []; lost = set()
    for c, n, m, o in props:
        if c not in CLASSES or not m: continue
        b = M.bad(m); hit += [(c, n, m, o)] if b else []; lost |= {m} if b is None else set()
    return hit, sorted(lost)


def of_vmap(p):
    import dmx
    out = []; stack = [dmx.DMX.load(p).root.get('world')]
    while stack:
        for c in stack.pop().get('children') or []:
            if c.type == 'CMapEntity': e = c.get('entity_properties'); out.append((e.get('classname'), e.get('targetname') or '', e.get('model') or '', tuple(round(float(v)) for v in c.get('origin'))))
            stack.append(c)
    return out


def of_vpk(p):
    import importlib.util, kv3bin
    q = importlib.util.spec_from_file_location('mv_vpk_', os.path.join(REPO, 'tools', 'vpk.py')); v = importlib.util.module_from_spec(q); q.loader.exec_module(v); k = v.VPK(p); out = []
    for f in k.files:
        if f.endswith('.vents_c'):
            for e in kv3bin.decode_resource(k.read(f, None), keep_flags=True)['m_entityKeyValues']:
                x = e['keyValues3Data']['values']; g = lambda n: x.get(n) if not isinstance(x.get(n), dict) else ''
                out.append((str(g('classname')), str(g('targetname') or '').replace('[PR#]', ''), re.sub(r'^resource(?:_name)?:"?|"$', '', str(g('model') or '')), tuple(round(float(q)) for q in (g('origin') or (0, 0, 0)))))
    return out


def main(A):
    game = [A[i + 1] for i, a in enumerate(A) if a == '--game']; files = [a for i, a in enumerate(A) if a != '--game' and (i == 0 or A[i - 1] != '--game')]; bad = 0
    for p in files:
        g = game or [os.path.dirname(os.path.dirname(os.path.abspath(p))).replace(os.sep + 'content' + os.sep, os.sep + 'game' + os.sep)]; hit, lost = check((of_vpk if p.endswith('.vpk') else of_vmap)(p), g); bad += len(hit)
        print('%s: %d props that CS2 deletes at the start%s' % (os.path.basename(p), len(hit), '; models not found: ' + ', '.join(lost[:6]) if lost else ''))
        for c, n, m, o in hit: print('  DELETED AT THE START: %s %s %s at %s -> prop_dynamic_override' % (c, n or '(no name)', m, o))
    return 1 if bad else 0


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
