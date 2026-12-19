"""Compiled models whose cloth setup can crash CS2 clients (mixed model changes): any Cloth-flagged bone (every JiggleBone is one).

usage: python -I clothcheck.py <folder or .vmdl_c>... [--stock agents/models/<a>/<a>.vmdl_c] [--all] [--morph]     exit 1 when something is flagged

The same test as github.com/madheffer/cs2-cloth-fix (`cs2clothfix check`, MIT; its README has the crash), without .NET: DATA
m_modelSkeleton.m_nFlag & 8, CTRL embedded_meshes[].m_nMorphBlock >= 0. Their rule (two or more cloth bones; stock agents carry one)
is out of date: on 18 Dec 2026 none of the 183 stock agent/character models had a cloth bone (jiggle_primary is no longer cloth), so one
is flagged too, as unproven. Mesh morph blocks are listed but don't flag: stock agents carry them (tm_phoenix thirdperson_body); --morph
flags them as cs2-cloth-fix does. Crash reproduced here on jiggle builds (docs/creation/gmod-playermodels.md, Cloth crash).
--stock reads a model from the installed game's pak01 instead, as a control. Only reads; a flagged model is fixed at its source
(drop the Cloth flag / the morphs in the .vmdl) or with the tool above.
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..', 's2')]   # create/s2/kv3bin.py (binary KV3)
import kv3bin
CS2 = r'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive'


def inspect(data):
    sk = kv3bin.decode_resource(data)['m_modelSkeleton']
    if len(sk['m_nFlag']) != len(sk['m_boneName']): raise ValueError('bone flags and names differ in number')
    cloth = [n for n, f in zip(sk['m_boneName'], sk['m_nFlag']) if f & 8]
    blocks = kv3bin.read_resource(data)['blocks']
    meshes = (kv3bin.decode_resource(data, 'CTRL').get('embedded_meshes') or []) if 'CTRL' in blocks else []
    morph = [m.get('m_Name', m.get('name', '?')) for m in meshes if m.get('m_nMorphBlock', -1) >= 0]
    return cloth, morph, len(meshes), len(sk['m_boneName'])


def main():
    a, todo = sys.argv[1:], []
    while '--stock' in a:
        i = a.index('--stock'); want = a[i + 1]; del a[i:i + 2]
        import vpk
        base = os.path.join(CS2, 'game', 'csgo')
        for p, n, off, size, pre in vpk.entries(os.path.join(base, 'pak01_dir.vpk')):
            if p == want:
                with open(os.path.join(base, 'pak01_%03d.vpk' % n), 'rb') as f: f.seek(off); todo.append((p, pre + f.read(size)))
    for p in (x for x in a if not x.startswith('--')):
        if os.path.isdir(p): todo += [(os.path.join(d, f), None) for d, _, fs in os.walk(p) for f in sorted(fs) if f.endswith('.vmdl_c')]
        else: todo.append((p, None))
    flagged, failed, count = 0, 0, {}
    for n, (p, data) in enumerate(todo, 1):
        try: cloth, morph, meshes, bones = inspect(data if data is not None else open(p, 'rb').read())
        except Exception as e: failed += 1; print('FAILED %s: %r' % (p, e), flush=True); continue
        count[len(cloth)] = count.get(len(cloth), 0) + 1
        bad = len(cloth) >= 1 or ('--morph' in a and morph)
        flagged += bool(bad)
        if bad or '--all' in a: print('%s %s: %d bones, cloth %s, %d meshes, morphs %s' % ('FLAGGED' if bad else 'ok', p, bones, cloth, meshes, morph), flush=True)
        if n % 200 == 0: print('%d/%d' % (n, len(todo)), flush=True)
    print('%d models, %d flagged, %d unreadable; models by number of cloth bones: %s' % (len(todo), flagged, failed, dict(sorted(count.items()))))
    sys.exit(1 if flagged or failed else 0)


if __name__ == '__main__': main()
