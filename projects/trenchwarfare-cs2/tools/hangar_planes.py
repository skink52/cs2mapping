"""Hangar aircraft facing the team cameras, propellers on their noses (2 Dec 2026, skink52: "rotate the planes all 180 so they face the
camera too (the pilotless ones)"; and yes to moving each propeller with its plane).

Appends one capture to user_edits.json (replayed by chain stage 9_user after skink52's own edits, so it matches the planes where skink52 left
them). The intro cameras look into the hangars (T westward, CT eastward), so a parked plane faces the camera with its nose (+x in the model)
at yaw ~0 on the T side and ~180 on the CT side. A plane not facing it is turned 180 about its origin (the model is centred there, so it keeps
its floor space). Each propeller (a separate prop) keeps its offset to the nose: new = O + Rnew Rold^-1 (prop - Oold), angles likewise,
taking the plane's pose from the last deploy (before skink52's 13:19 save) as "old".

usage: python tools/hangar_planes.py [--dry-run]     (reads the addon map = skink52's save, and out/step9/deployed_map.vmap)
AI-generated (Claude) for skink52.
"""
import json, math, os, sys, time
import numpy as np
from scipy.spatial.transform import Rotation as Rot

HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE)
sys.path[:] = [os.path.join(PROJ, '..', '..', 'tools')] + sys.path
import vmapedit as V      # noqa: E402

USER = r'C:\source1\links\content_addons\mg_trenchwarfare\maps\mg_trenchwarfare.vmap'
DEPLOYED = os.path.join(PROJ, 'out', 'step9', 'deployed_map.vmap')
EDITS = os.path.join(PROJ, 'user_edits.json')
R = lambda a: Rot.from_euler('ZYX', [a[1], a[0], a[2]], degrees=True)
A = lambda r: (lambda z, y, x: [round(float(y), 2), round(float(z) % 360, 2), round(float(x), 2)])(*r.as_euler('ZYX', degrees=True))


def pairs(path):
    m = V.Map(path); out = []
    ents = [e for e in m.entities() if m.cls(e) == 'prop_static' and 'models/tw/ext/plane_' in (m.P(e, 'model', '') or '')]
    planes = [e for e in ents if not m.P(e, 'model').endswith('_prop.vmdl')]
    props = [e for e in ents if m.P(e, 'model').endswith('_prop.vmdl')]
    for p in planes:
        o = np.array(m.origin(p)); mdl = m.P(p, 'model')
        q = min((e for e in props if m.P(e, 'model') == mdl.replace('.vmdl', '_prop.vmdl')), key=lambda e: math.dist(m.origin(e)[:2], o[:2]))
        out.append(dict(model=mdl, o=o, a=list(m.g(p, b'angles')), s=list(m.g(p, b'scales') or [1, 1, 1]), pm=m.P(q, 'model'),
                        po=np.array(m.origin(q)), pa=list(m.g(q, b'angles')), ps=list(m.g(q, b'scales') or [1, 1, 1])))
    return out


def main():
    new, old = pairs(USER), pairs(DEPLOYED)
    edits = []
    for p in new:
        q = min((x for x in old if x['model'] == p['model']), key=lambda x: math.dist(x['o'][:2], p['o'][:2]))
        if math.dist(q['o'][:2], p['o'][:2]) > 250: sys.exit('no deployed pose for %s at %s' % (p['model'], p['o']))
        want = 0.0 if p['o'][0] < 0 else 180.0                       # T hangar (x < 0): nose east; CT: nose west
        a = list(p['a'])
        d = (a[1] - want + 180) % 360 - 180
        if abs(d) > 90: a = A(Rot.from_euler('Z', 180, degrees=True) * R(a))
        rel = R(a) * R(q['a']).inv()
        po = p['o'] + rel.apply(q['po'] - q['o']); pa = A(rel * R(q['pa']))
        match = lambda mdl, at, ang, sc: dict(cls='prop_static', model=mdl, name='', at=[round(float(v), 2) for v in at], angles=[round(float(v), 2) for v in ang], scales=sc)
        if a != list(p['a']):
            edits.append(dict(op='edit', match=match(p['model'], p['o'], p['a'], p['s']), to=[round(float(v), 2) for v in p['o']], to_angles=a, to_scales=p['s'],
                              note='turned 180 to face the team camera (Claude, skink52 2 Dec 2026)'))
        edits.append(dict(op='edit', match=match(p['pm'], p['po'], p['pa'], p['ps']), to=[round(float(v), 2) for v in po], to_angles=pa, to_scales=p['ps'],
                          note='propeller kept on its plane\'s nose (Claude, skink52 2 Dec 2026)'))
        print('%s at %s: yaw %.1f -> %.1f; propeller %s -> %s' % (os.path.basename(p['model']), p['o'].round(0).tolist(), p['a'][1], a[1],
                                                                   p['po'].round(0).tolist(), np.round(po, 0).tolist()))
    if '--dry-run' in sys.argv: return
    d = json.load(open(EDITS))
    if any(c.get('by') == 'tools/hangar_planes.py' for c in d['captures']): sys.exit('already recorded: nothing written')
    d['captures'].append(dict(date=time.strftime('%Y-%m-%d %H:%M'), by='tools/hangar_planes.py', from_sha256='', against_sha256='', edits=edits))
    json.dump(d, open(EDITS, 'w'), indent=1)
    print('user_edits.json: capture %d, %d edits' % (len(d['captures']), len(edits)))


if __name__ == '__main__': main()
