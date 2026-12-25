"""Sanity checks for the half-edge meshes in a vmap (mesh_geomcheck.py checks the shapes; this checks the topology).

usage: python check_mesh.py <map.vmap> [<map.vmap> ...] [--json OUT]

Prints up to 4 bad meshes per map with their problems, then '<map> <n> meshes <k> bad' (the last line; build scripts and tests
read it). Exit codes: 0 every mesh passed, 1 any bad mesh, 2 usage error or a map that is missing or unreadable.
--json OUT writes {map, meshes, bad, problems: [{mesh, name, faces, errors}], level: 'untested', manual_check_required: true}
(a list of those with several maps). Passing proves the file's meshes are well formed, nothing about how the map compiles.

Importable: check(mesh) -> list of problem strings for one CDmePolygonMesh element (empty = good); check_map(path) -> the dict above.
AI-generated (Claude) for skink52."""
import sys, os, json, argparse
import numpy as np
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path: sys.path.insert(0, _HERE)                 # dmx from this folder, also under python -I
import dmx; dmx.COMPACT = True       # big maps as packed arrays: a tenth of the memory

# a toolslightmapres shell with tens of thousands of faces makes the lightmap charting crawl: 47,912 faces ran 26+ min on one core
# without finishing, 3,170 faces took 14 s (12 Nov 2026)
LMRES_MAX = 8000
SHOW = 4            # bad meshes printed per map


def check(m):
    """problems of one CDmePolygonMesh element (dmx.Element); [] when it is well formed"""
    ev = np.array(m.get('edgeVertexIndices')); eo = np.array(m.get('edgeOppositeIndices')); en = np.array(m.get('edgeNextIndices'))
    ef = np.array(m.get('edgeFaceIndices')); fe = np.array(m.get('faceEdgeIndices')); ve = np.array(m.get('vertexEdgeIndices'))
    n = len(ev); errs = []
    if not (eo[eo] == np.arange(n)).all(): errs.append('opp')
    src = ev[eo]
    if not (src[en] == ev).all(): errs.append('next-chain')   # next starts where this ends
    if not (ef[en] == ef).all(): errs.append('next-face')
    for f, e in enumerate(fe):
        if ef[e] != f: errs.append('faceedge'); break
    if not (src[ve] == np.arange(len(ve))).all(): errs.append('vertexedge')
    # next must be a permutation and each vertex's ring (opposite -> next) must reach all its outgoing half-edges: a vertex
    # where two face fans only touch breaks both, and resourcecompiler's map load spins forever on it (12 Nov 2026)
    if len(np.unique(en)) != n: errs.append('next-not-permutation')
    else:
        out = np.bincount(src, minlength=len(ve))
        for v in range(len(ve)):
            e0 = ve[v]; e = e0; k = 0
            while k <= out[v]:
                k += 1; e = en[eo[e]]
                if e == e0: break
            if k != out[v]: errs.append('pinch vertex'); break
    nv = len(m.get('vertexData').get('streams')[0].get('data'))
    if nv != len(ve): errs.append('nverts')
    fvd = m.get('faceVertexData')
    for s in fvd.get('streams'):
        if len(s.get('data')) != n: errs.append('fvd size ' + s.name)
    mats = m.get('materials') or []
    if any('toolslightmapres' in x for x in mats) and len(fe) > LMRES_MAX:
        errs.append('toolslightmapres shell %d faces > %d' % (len(fe), LMRES_MAX))
    return errs


def check_map(path):
    """check every CDmePolygonMesh in a vmap -> {map, meshes, bad, problems, level, manual_check_required}.
    Raises OSError when the file is missing (main() turns that into exit 2)."""
    d = dmx.DMX.load(path)
    tot = 0; problems = []
    for e in d.elements:
        if e.type == 'CDmePolygonMesh':
            er = check(e)
            if er: problems.append({'mesh': tot, 'name': e.name, 'faces': len(e.get('faceEdgeIndices') or []), 'errors': er})
            tot += 1
    return {'map': path, 'meshes': tot, 'bad': len(problems), 'problems': problems,
            'level': 'untested', 'manual_check_required': True}


def main(argv=None):
    ap = argparse.ArgumentParser(prog='check_mesh.py', description='Half-edge sanity checks for every mesh in a vmap.',
                                 usage='python check_mesh.py <map.vmap> [<map.vmap> ...] [--json OUT]',
                                 epilog='exit 0: no bad meshes; 1: any bad mesh; 2: usage error or missing / unreadable map')
    ap.add_argument('maps', nargs='+', metavar='map.vmap')
    ap.add_argument('--json', metavar='OUT', help='write the report as JSON (one object, or a list with several maps)')
    a = ap.parse_args(argv)                        # exits 2 on a usage error, 0 on --help
    reports = []; code = 0
    for p in a.maps:
        if not os.path.isfile(p):
            print('check_mesh: no such map: %s' % p, file=sys.stderr); return 2
        try: r = check_map(p)
        except Exception as ex:                    # not a DMX file, truncated, ...
            print('check_mesh: cannot read %s: %s' % (p, ex), file=sys.stderr); return 2
        for b in r['problems'][:SHOW]: print(p, b['errors'])
        print(p, r['meshes'], 'meshes', r['bad'], 'bad')
        if r['bad']: code = 1
        reports.append(r)
    if a.json:
        with open(a.json, 'w', encoding='utf-8') as f:
            json.dump(reports[0] if len(reports) == 1 else reports, f, indent=1)
    return code


if __name__ == '__main__':
    sys.exit(main())
