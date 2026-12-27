"""The faults the look's skips in the other checks could hide, checked on their own. Exit 1 on a fault. Reads two maps, writes nothing.
usage: python tools/check_look.py <map> <the same chain's map before stage 9t_tint>        (deploy_tw.py's gate: 9t_tint.vmap 9s_signs.vmap)
 1 every mesh in the mud material: vis group tw_mud, world child, physicsType none, no shadow, no cubemap; every tw_mud mesh: that material only (check_play and check_seams skip these)
 2 the briefing room: tw_room meshes and props not solid, none inside a spawn hull (a prop skink52 has moved himself is his to place: listed only)
 3 skink52's objects (look_lib.Owner: tw_user, ungrouped, user_edits.json): the same keys, place and group before and after the colour stage (their maple and their beech: the brown copy as model, they asked for it; their aircraft: pitch and height, stage 9v_planes)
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


def october(old, new):
    """skink52's two trees, 23 Dec 2026: "turn them brown". The same tree at the same place with the brown copy as its model and nothing else changed: 'maple' / 'beech', else None"""
    if not new: return None
    mo = old['k'].get('model', ''); kind = 'maple' if 'maple_tree' in mo else 'beech' if 'small_beech' in mo else None
    return kind if kind and new == dict(old, k=dict(old['k'], model='models/tw/bare/' + mo.split('/')[-1])) else None


def pond(old, new):
    """stage 9g_ground, 23 Dec 2026, skink52: "make the water consistent". Their own pond with the crater water's name in place of the Aztec one and nothing else changed"""
    w = 'materials/de_aztec/hr_aztec/hr_aztec_water_shallow.vmat'
    return bool(new) and w in old['mats'] and new == dict(old, mats=['materials/tw/ground/tw_crater_water.vmat' if x == w else x for x in old['mats']])


def parked(old, new):
    """stage 9v_planes, 23 Dec 2026: skink52's own aircraft and propellers on wheels and skid: every key, the group, the scale, heading and roll as before; an aircraft at the same place seen from above,
    pitched nose up and lower; a propeller moved less than 40 u with its hub"""
    f = old['k'].get('model', '').replace('\\', '/').split('/')[-1]
    if not new or not f.startswith(('plane_spad7', 'plane_dr1')) or any(new[k] != old[k] for k in ('k', 'vg', 's')) or max(abs(new['a'][k] - old['a'][k]) for k in (1, 2)) > .01 or not -20.5 < new['a'][0] < -12.5: return False
    d = [new['o'][k] - old['o'][k] for k in range(3)]
    return sum(v * v for v in d) < 1600 if f.endswith('_prop.vmdl') else abs(d[0]) < .01 and abs(d[1]) < .01 and -32 < d[2] < 1


PILED = ('wheelbarrow01a.vmdl', 'barrel_02_a.vmdl', 'barrel_03_a.vmdl', 'crate_wooden_01_c.vmdl')


def mined(old, new):
    """stage 9w_mine, 25 Dec 2026 (skink52: "thats OK yeah, new mines woo"): what the new mines do with skink52's own things and nothing else. 'bench': bridged the old crouched mouth, gone; 'timber set': of the old
    galleries, gone; 'moved': the stacks of the old landings (one fixed step into the haulage way) and the two lanterns (under the new portals), everything else about them as before; else None"""
    o, b = old['o'], old['k'].get('model', '').split('/')[-1]; mouth = 2080 < abs(o[0]) < 2210 and -960 < o[1] < -880 and o[2] < 12; under = o[2] < -100 and o[1] < -890
    if new is None: return 'bench' if b == 'tl_bench.vmdl' and mouth else 'timber set' if b == 'tunnel_set.vmdl' and (under or mouth) else None
    if b in PILED and under and new['vg'] == old['vg'] and new['s'] == old['s'] and {k: v for k, v in new['k'].items() if k not in ('origin', 'angles')} == {k: v for k, v in old['k'].items() if k not in ('origin', 'angles')}:
        # 27 Dec 2026, skink52 said yes: the pile stands at the north wall of the haulage way, turned half round (patch_mine.py)
        import mine_plan as P; s = 1 if o[0] > 0 else -1; q = P.PILE[s]; t = (s * q[0] - o[0], q[1] - o[1], o[2] - 132 - (P.PILE['sunk'] if b.startswith('barrel_03') or b.startswith('crate') and o[2] > -211 else 0))
        turn = [(x - y - z + 180) % 360 - 180 for x, y, z in zip(new['a'], old['a'], (0, 180, 0))]
        if max(abs(x - y) for x, y in zip(new['o'], t)) < .1 and max(map(abs, turn)) < .1: return 'moved'
    if any(new[k] != old[k] for k in ('vg', 's', 'a')) or {k: v for k, v in new['k'].items() if k != 'origin'} != {k: v for k, v in old['k'].items() if k != 'origin'}: return None
    s = 1 if o[0] > 0 else -1; d = [new['o'][k] - v for k, v in enumerate((o[0] - s * 820, o[1] - 314, o[2] - 132))]
    if b in PILED and under and max(map(abs, d)) < .1: return 'moved'
    return 'moved' if b == 'tl_lantern.vmdl' and mouth and max(abs(new['o'][k] - o[k]) for k in (0, 1, 2)) < 200 else None


MINED = {'bench': 23, 'timber set': 31, 'moved': 12}      # exactly these, no more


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
    trees, gone = [], collections.Counter()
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
            t = october(e, a.get(i))
            if t: trees.append(t)
            elif parked(e, a.get(i)): n['aircraft of skink52 parked on their skids'] += 1
            elif a.get(i) != e and mined(e, a.get(i)): gone[mined(e, a.get(i))] += 1
            elif a.get(i) != e: F.append('SKINK52: %s %s at %s changed or gone' % (i, e['k'].get('model') or e['k'].get('classname'), e['o']))
    if sorted(trees) != ['beech', 'maple']: F.append('SKINK52: one maple and one beech go brown, found %s' % trees)
    if gone and dict(gone) != MINED: F.append('SKINK52: the mines took or moved %s, agreed is %s' % (dict(gone), MINED))
    n.update({'mines, skink52\'s ' + k: v for k, v in gone.items()})
    for i, q in pm.items():
        if q['vg'] in ('', 'tw_user'):
            n['meshes of skink52'] += 1
            if pond(q, am.get(i)): n['ponds of skink52, new water'] += 1
            elif am.get(i) != q: F.append('SKINK52: mesh %s changed or gone' % i)
    print(dict(n)); print(*['skink52\'s, listed only: ' + x for x in note] + F[:30], sep='\n'); print('RESULT:', 'FAILED %d' % len(F) if F else 'clean'); return bool(F)


if __name__ == '__main__': sys.exit(main())
