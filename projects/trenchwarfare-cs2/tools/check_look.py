"""The faults the look's skips in the other checks could hide, checked on their own. Exit 1 on a fault. Reads two maps, writes nothing.
usage: python tools/check_look.py <map> <the same chain's map before stage 9t_tint>        (deploy_tw.py's gate: 9t_tint.vmap 9s_signs.vmap)
 1 every mesh in the mud material: vis group tw_mud, world child, physicsType none, no shadow, no cubemap; every tw_mud mesh: that material only (check_play and check_seams skip these)
 2 the briefing room: tw_room meshes and props not solid, none inside a spawn hull (a prop skink52 has moved himself is his to place: listed only)
 3 skink52's objects (look_lib.Owner: tw_user, ungrouped, user_edits.json): the same keys, place and group before and after the colour stage
22 Dec 2026. AI-generated (Claude) for skink52."""
import collections, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); REPO = os.path.normpath(os.path.join(HERE, '..', '..', '..'))
sys.path[:0] = [os.path.join(REPO, 'tools')]
import vmapedit as V, dmx                 # noqa: E402
sys.path.append(HERE)
import look_lib as L                      # noqa: E402
B = lambda v: v.decode('utf-8', 'replace') if isinstance(v, bytes) else v


def ents(m):
    r = {}
    for e in m.entities():
        k = {B(a): B(v) for a, t, v in m.props(e)['attrs'] if t == dmx.T_STR}
        r[m.g(e, b'nodeID')] = dict(k=k, vg=B(m.g(e, b'customVisGroup', b'') or b''), o=tuple(map(float, m.origin(e))), a=tuple(m.g(e, b'angles', [0] * 3)), s=tuple(m.g(e, b'scales', None) or (1, 1, 1)))
    return r


def meshes(m):
    r = {}; par = m.parent_of()
    for n, _ in m.walk():
        if m.type(n) != b'CMapMesh': continue
        r[m.g(n, b'nodeID')] = dict(mats=[B(x) for x in m.g(m.g(n, b'meshData'), b'materials') or []], vg=B(m.g(n, b'customVisGroup', b'') or b''), phys=B(m.g(n, b'physicsType', b'default')), sh=m.g(n, b'disableShadows'),
                                    cu=m.g(n, b'renderToCubemaps'), b=m.bounds(n), pt=m.type(par.get(n)) if par.get(n) is not None else None)
    return r


def main():
    if len(sys.argv) < 3: sys.exit(__doc__)
    A = V.Map(sys.argv[1]); a, am = ents(A), meshes(A); del A; P = V.Map(sys.argv[2]); p, pm = ents(P), meshes(P); del P; F, note, n, own = [], [], collections.Counter(), L.Owner()
    for i, q in am.items():
        if L.MUD in q['mats'] or q['vg'] == 'tw_mud':
            n['mud meshes'] += 1
            for bad, why in ((q['mats'] != [L.MUD], 'materials %s' % q['mats']), (q['vg'] != 'tw_mud', 'vis group %s' % q['vg']), (q['phys'] != 'none', 'physicsType %s' % q['phys']), (not q['sh'], 'casts shadows'), (bool(q['cu']), 'in cubemaps'),
                             (q['pt'] == b'CMapEntity', 'tied to an entity')):
                if bad: F.append('mud mesh %s: %s' % (i, why))
        if q['vg'] == 'tw_room' and q['phys'] != 'none': F.append('room mesh %s: physicsType %s' % (i, q['phys']))
    S = [e['o'] for e in a.values() if e['k'].get('classname', '').startswith('info_player')]; n['spawns'] = len(S)
    for i, e in a.items():
        if e['vg'] != 'tw_room': continue
        n['room props'] += 1; mo = e['k'].get('model', ''); his = own.users(mo, e['vg'], e['o']) or own.seed(mo, e['o'])[0] is not e['o']; f = note if his else F
        if e['k'].get('solid') != '0': f.append('room prop %s %s is solid' % (i, mo))
        if any(abs(e['o'][0] - s[0]) < 16 and abs(e['o'][1] - s[1]) < 16 for s in S): f.append('room prop %s stands in a spawn' % i)
    if not n['room props']: F.append('no tw_room props: stage 8l_look did not run')
    if not n['mud meshes']: F.append('no mud: stage 8l_look did not run')
    if len(S) != sum(e['k'].get('classname', '').startswith('info_player') for e in p.values()): F.append('spawn count changed')
    for i, e in p.items():
        if own.users(e['k'].get('model', ''), e['vg'], e['o']):
            n['objects of skink52'] += 1
            if a.get(i) != e: F.append('SKINK52: %s %s at %s changed or gone' % (i, e['k'].get('model') or e['k'].get('classname'), e['o']))
    for i, q in pm.items():
        if q['vg'] in ('', 'tw_user'):
            n['meshes of skink52'] += 1
            if am.get(i) != q: F.append('SKINK52: mesh %s changed or gone' % i)
    print(dict(n)); print(*['skink52\'s, listed only: ' + x for x in note] + F[:30], sep='\n'); print('RESULT:', 'FAILED %d' % len(F) if F else 'clean'); return bool(F)


if __name__ == '__main__': sys.exit(main())
