"""prop_static "No Shadows" back: Valve's importer writes CS:GO's disableshadows 1 as 2.

CS2's csgo.fgd: disableshadows 0 Shadows Enabled, 1 No Shadows, 2 Only Realtime Shadows, 3 Only Baked Shadows. The importer turns
every 1 (CS:GO "don't cast shadows") into 2, so those props cast sun shadows they never had in CS:GO. Confirmed offline from our own
VMF / vmap pairs on 19 Dec 2026: ba_jail_os_keimusho_v2_d.vmf has 1406 props at 1, ba_jail_keimusho.vmap 1515 at 2 and none at 1;
mg_damons_headshot 9 and 9.

Each VMF prop_static is matched to the vmap's by model (extension, case and slashes ignored: .mdl = .vmdl) and origin (within --tol,
default 1 unit). Where the VMF says 1 and the vmap says 2 the vmap gets 1. A VMF prop with no key (0) leaves the vmap alone. Every
other disagreement is reported, not changed, as are VMF props with no match and ambiguous matches (several props of one model at one
spot): those are changed only when every VMF prop at that spot says 1 and every vmap prop there says 1 or 2 (the 2s become 1).

Stage step / pass `propshadows` (stage_c.py when named, stage_d.py, run_pass.py): opt-in until skink52 has seen one map in game,
because it changes how many props look. Writes go to <root>/out/<addon>/ like every stage pass.
Standalone:
  python propshadows.py <map.vmap> [--vmf <map.vmf>] [--out <file.vmap>] [--tol 1] [--dry-run] [--store DIR] [--json]
  --vmf defaults to <source1>\\maps\\<map name>.vmf (cs2paths `source1`, C:\\source1 on skink52's PC). Writing over the map first saves
  it with mapbackup (kind before-propshadows; undo: mapbackup.py restore <map> latest). Close Hammer first.
Idea from Ebrehe's shadowfix.py (github.com/Ebrehe/cs2-map-port-tools, MIT), which sets every 2 back to 1; this is our own code and
only changes props the VMF marks No Shadows.
Status: Unit tested; the remap itself confirmed offline from our VMF/vmap pairs; the visual effect is not In-game verified.
"""
import argparse, collections, json, math, os, sys, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vmf as vmfmod
import vmapedit as V

NAMES = {'0': 'Enabled', '1': 'No Shadows', '2': 'Only Realtime', '3': 'Only Baked'}


def model_key(path):
    p = (path or '').strip().lower().replace('\\', '/')
    root, ext = os.path.splitext(p)
    return root if ext in ('.mdl', '.vmdl') else p


def _vec(s):
    try:
        v = [float(x) for x in (s or '').split()[:3]]
    except ValueError:
        return None
    return v if len(v) == 3 else None


def vmf_props(path):
    """[(model key, origin, disableshadows str, hammer id)] for every prop_static in the VMF; a missing key is '0'"""
    with open(path, encoding='utf-8', errors='replace') as f: root = vmfmod.parse(f.read())
    out = []
    for e in root.ch:
        if e.name != 'entity' or (e.get('classname') or '').lower() != 'prop_static': continue
        o = _vec(e.get('origin'))
        if o is None: continue
        v = (e.get('disableshadows') or '0').strip() or '0'
        out.append((model_key(e.get('model')), o, v, e.get('id') or '?'))
    return out


def _near(a, b, tol): return math.dist(a, b) <= tol


def run(m, c, vmfpath, tol=1.0):
    """match, fix 1->2 back to 1, report; returns a dict of counts (and logs to c.log / c.todo)"""
    src = vmf_props(vmfpath)
    dst = collections.defaultdict(list)          # model key -> [(vmap entity, origin)]
    for e in m.by_class('prop_static'):
        dst[model_key(m.P(e, 'model', ''))].append((e, m.origin(e)))
    by_model = collections.defaultdict(list)
    for i, (mk, o, v, hid) in enumerate(src): by_model[mk].append(i)
    st = collections.Counter({k: 0 for k in ('fixed', 'same', 'unmatched', 'ambiguous', 'vmf_no_key')}); kinds = collections.Counter(); samples = collections.defaultdict(list); matched = set()

    def note(kind, text):
        kinds[kind] += 1
        if len(samples[kind]) < 5: samples[kind].append(text)

    done = set()
    for i, (mk, o, v, hid) in enumerate(src):
        if i in done: continue
        cands = [e for e, eo in dst.get(mk, ()) if _near(eo, o, tol)]
        if not cands:
            st['unmatched'] += 1; note('no vmap prop', 'id %s %s at %s' % (hid, mk, ' '.join('%g' % x for x in o))); continue
        # every VMF prop of this model near any candidate: one spot, possibly several stacked props on each side
        group = [j for j in by_model[mk] if any(_near(src[j][1], eo, tol) for e, eo in dst[mk] if e in cands)]
        done.update(group); matched.update(cands)
        vals = {src[j][2] for j in group}; have = {m.P(e, 'disableshadows', '0') or '0' for e in cands}
        if len(cands) > 1 or len(group) > 1:
            st['ambiguous'] += 1
            if not (vals == {'1'} and have <= {'1', '2'}) and len(vals | have) > 1:
                note('ambiguous, left alone', '%d VMF / %d vmap props of %s at %s (VMF %s, vmap %s)' % (
                    len(group), len(cands), mk, ' '.join('%g' % x for x in o), '/'.join(sorted(vals)), '/'.join(sorted(have))))
                continue
        want = next(iter(vals))                 # one value here: a mixed spot was skipped above
        for e in cands:
            cur = m.P(e, 'disableshadows', '0') or '0'
            if want == cur: st['same'] += 1
            elif want == '1' and cur == '2':
                m.setp(e, 'disableshadows', '1'); st['fixed'] += 1
            elif want == '0':
                st['vmf_no_key'] += 1
                note('VMF 0 (Enabled), vmap other', 'id %s %s: vmap %s (%s), left alone' % (hid, mk, cur, NAMES.get(cur, '?')))
            else:
                note('other mismatch', 'id %s %s: VMF %s (%s), vmap %s (%s), left alone' % (
                    hid, mk, want, NAMES.get(want, '?'), cur, NAMES.get(cur, '?')))
    extra = sum(1 for es in dst.values() for e, _ in es if e not in matched)
    st['vmap_only'] = extra
    c.log.append('propshadows: %d prop_static set back to No Shadows (VMF 1, importer 2); %d already agree; %d VMF props had no vmap '
                 'match, %d vmap props no VMF match, %d spots ambiguous (tolerance %g u)' % (
                     st['fixed'], st['same'], st['unmatched'], extra, st['ambiguous'], tol))
    for k in sorted(kinds):
        c.todo.append('propshadows: %d %s: %s' % (kinds[k], k, '; '.join(samples[k])))
    if st['fixed']:
        c.todo.append('propshadows: %d props no longer cast shadows (as in CS:GO): look at the map in game (not In-game verified)' % st['fixed'])
    st['mismatch_kinds'] = dict(kinds)
    return dict(st)


def default_vmf(vmap):
    try:
        import cs2paths
        s1 = cs2paths.get('source1')
    except Exception:
        s1 = r'C:\source1'
    return os.path.join(s1, 'maps', os.path.splitext(os.path.basename(vmap))[0] + '.vmf')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('vmap'); ap.add_argument('--vmf'); ap.add_argument('--out')
    ap.add_argument('--tol', type=float, default=1.0)
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--store', help='mapbackup store (default: CS2MAP_BACKUPS / cs2paths backups)')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args(argv)
    vf = a.vmf or default_vmf(a.vmap)
    if not os.path.isfile(vf):
        print('no VMF at %s (give --vmf)' % vf); return 2
    m = V.Map(a.vmap); c = types.SimpleNamespace(log=[], todo=[])
    st = run(m, c, vf, a.tol)
    if a.json: print(json.dumps(st, indent=1))
    print('\n'.join(c.log + ['TO CHECK: ' + t for t in c.todo]))
    if a.dry_run or not st.get('fixed'):
        print('(dry run, nothing written)' if a.dry_run else 'nothing to change'); return 0
    out = a.out or a.vmap
    if os.path.isfile(out) and os.path.abspath(out) == os.path.abspath(a.vmap):
        import mapbackup
        b = mapbackup.Store(a.store).save(a.vmap, kind='before-propshadows')
        print('backed up -> %s' % ((b or {}).get('stamp') or 'newest copy already has these bytes'))
    print('saved %d bytes -> %s' % (m.save(out), out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
