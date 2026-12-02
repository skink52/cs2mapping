"""Parked aircraft without their pilots (2 Dec 2026, skink52: "remove the pilots from the plane models that are inside the hangars? they
ruin the team camera a bit as they look off").

The two static aircraft in each hangar use models/tw/ext/plane_<x>/plane_<x>.vmdl; the flyable ones use plane_<x>_dyn.vmdl (its pilot stays:
the player is hidden inside it in flight). The sources this aircraft was converted from (out/ext_src) are gone, so the pilot is taken out of
the shipped SMD by its connected pieces, picked by component and checked in renders (out/step20/renders): head, scarf, torso, arms, legs,
boots and jacket buttons; the cockpit rim, seat, windscreen, guns and controls stay. The pieces are numbered by tools comps() below on the
exact file (sha256 checked), so a changed SMD stops the tool. Writes plane_<x>_parked.smd + its own LODs (tools/lod_decimate.py, lightmapped
pair like the original) and points the static vmdl at them; the textures, hulls and the _dyn model are not touched.

usage: python tools/parked_planes.py      (reads the addon, writes out/step20/addon + out/step20/deploy_files.txt)
Level: simulated (renders); in game TESTING X17. AI-generated (Claude) for skink52.
"""
import hashlib, json, os, re, shutil, sys
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
sys.path.insert(0, HERE)
SRC = r'C:\source1\links\content_addons\mg_trenchwarfare'
OUT = os.path.join(PROJ, 'out', 'step20', 'addon')
SHA = {'plane_dr1': 'ea9e8c7af870a92f', 'plane_spad7': 'cd390bfaaf040149'}      # first 16 hex of the shipped SMDs the piece numbers belong to
PILOT = {
    'plane_dr1': [55, 56, 61, 66, 72, 73, 75, 77, 78, 79, 82, 84, 99, 111, 114, 117, 123, 127, 129, 130, 134, 135, 136, 144, 157, 159, 161,
                  180, 183, 185, 190, 192, 193, 194, 197, 205, 206, 208, 210, 211, 212],
    'plane_spad7': [35, 36, 37, 38, 41, 42, 44, 46, 47, 48, 49, 50, 51, 52, 53, 54, 58, 59, 61, 62, 66, 68, 71, 73, 76, 77, 79, 84, 85, 88, 89,
                    90, 91, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102],
}


def read(path):
    L = open(path, encoding='latin1').read().split('\n'); i = L.index('triangles') + 1; tris = []
    while L[i].strip() != 'end': tris.append(L[i:i + 4]); i += 4
    return L[:L.index('triangles') + 1], tris


def comps(tris):
    P = np.array([[float(v) for v in t[k].split()[1:4]] for t in tris for k in (1, 2, 3)])
    u, inv = np.unique(np.round(P, 3), axis=0, return_inverse=True); inv = inv.reshape(-1, 3)
    r = np.concatenate([inv[:, 0], inv[:, 1]]); c = np.concatenate([inv[:, 1], inv[:, 2]])
    return connected_components(coo_matrix((np.ones(len(r)), (r, c)), shape=(len(u), len(u))), directed=False)[1][inv[:, 0]]


def main():
    import lod_decimate
    LM = set(json.load(open(os.path.join(PROJ, 'out', 'step14', 'lightmapped.json'))))
    if os.path.isdir(OUT): shutil.rmtree(OUT)
    rep = {}
    for name, drop in PILOT.items():
        rel = 'tw/ext/' + name
        src = os.path.join(SRC, 'models', rel)
        h = hashlib.sha256(open(os.path.join(src, name + '.smd'), 'rb').read()).hexdigest()[:16]
        if h != SHA[name]: raise SystemExit('%s.smd changed (%s, want %s): pick the pilot pieces again; nothing written' % (name, h, SHA[name]))
        head, tris = read(os.path.join(src, name + '.smd'))
        lab = comps(tris)
        keep = [t for t, l in zip(tris, lab) if l not in set(drop)]
        print('%s: %d triangles, %d pieces; pilot %d pieces, %d triangles out' % (name, len(tris), lab.max() + 1, len(drop), len(tris) - len(keep)))
        tmp = os.path.join(PROJ, 'out', 'step20', 'tmp'); d = os.path.join(tmp, 'models', rel)
        if os.path.isdir(tmp): shutil.rmtree(tmp)
        os.makedirs(d)
        open(os.path.join(d, name + '.smd'), 'w', encoding='latin1', newline='\n').write('\n'.join(head + [x for t in keep for x in t] + ['end', '']))
        shutil.copy(os.path.join(src, name + '.vmdl'), d)
        lod_decimate.process(tmp, tmp, rel, set(), LM)
        dst = os.path.join(OUT, 'models', rel); os.makedirs(dst, exist_ok=True)
        for f in os.listdir(d):
            if f.endswith('.smd'): shutil.copy(os.path.join(d, f), os.path.join(dst, f.replace(name, name + '_parked', 1)))
        vm = open(os.path.join(d, name + '.vmdl'), encoding='utf-8').read()
        vm = re.sub(r'(models/%s/)%s((_lod\dd)?\.smd)' % (re.escape(rel), name), r'\g<1>%s_parked\2' % name, vm)
        vm = re.sub(r'name = "%s((_lod\dd)?)"' % name, r'name = "%s_parked\1"' % name, vm)
        vm = re.sub(r'mesh_name = "%s((_lod\dd)?)"' % name, r'mesh_name = "%s_parked\1"' % name, vm)
        open(os.path.join(dst, name + '.vmdl'), 'w', encoding='utf-8', newline='\n').write(vm)
        assert 'parked' in vm and '%s.smd"' % name not in vm, 'vmdl not re-pointed'
        rep[name] = dict(triangles=len(tris), out=len(tris) - len(keep))
        shutil.rmtree(tmp)
    L = ['# 2 Dec 2026: parked aircraft (the hangars\' static planes) without pilots; tools/parked_planes.py']
    for r, _, fs in os.walk(OUT):
        for x in sorted(fs):
            p = os.path.relpath(os.path.join(r, x), OUT).replace(os.sep, '/'); L.append('%s <- out/step20/addon/%s' % (p, p))
    open(os.path.join(OUT, '..', 'deploy_files.txt'), 'w', newline='\n').write('\n'.join(L) + '\n')
    print('\n'.join(L))


if __name__ == '__main__': main()
