"""Test of four small rules in the shared tools: two builds that write one props.json, normals that cancel out in a LOD, digests that must not
hash a memory address, flat pieces in a ready-made hull list. Synthetic data, no CS2.

usage: python create/test/toolfix_test.py        a few seconds; exit code 1 when a check fails
How far checked: Unit tested. AI-generated code for skink52's cs2mapping. Licence: PolyForm Noncommercial 1.0.0 (see LICENSE)."""
import array, json, os, subprocess, sys, tempfile
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); CREATE = os.path.dirname(HERE); sys.path.insert(0, CREATE)
import numpy as np
BAD = []


def check(name, ok, more=''):
    print('%-4s %s %s' % ('ok' if ok else 'FAIL', name, more))
    if not ok: BAD.append(name)


def writers(n=4, each=12):
    """n processes put `each` props into one file at the same time: nobody's entry may be lost, however slow the PC is"""
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, 'props.json'); code = ('import sys; sys.path.insert(0, %r)\nimport build_all_props as B\nfor i in range(%d): B.save("%%s_%%d" %% (sys.argv[1], i), {"n": i}, sys.argv[2])' % (CREATE, each))
        with open(p, 'w') as f: json.dump({'old': 1}, f)
        ps = [subprocess.Popen([sys.executable, '-B', '-c', code, 'w%d' % k, p]) for k in range(n)]; rc = [q.wait() for q in ps]
        with open(p) as f: got = json.load(f)
        check('props.json: %d writers' % n, not any(rc) and len(got) == n * each + 1 and got['old'] == 1, '%d entries' % len(got))
        check('props.json: nothing left beside it', os.listdir(d) == ['props.json'], str(os.listdir(d)))
        import build_all_props as B
        open(p + '.lock', 'w').close(); os.utime(p + '.lock', (1e9, 1e9)); B.save('late', 1, p); check('props.json: a stale lock does not stop a build', 'late' in json.load(open(p)) and not os.path.exists(p + '.lock'))
        import threading, time
        open(p + '.lock', 'w').close(); t = threading.Thread(target=B.save, args=('patient', 1, p), daemon=True); t.start(); time.sleep(1.5); held = 'patient' not in json.load(open(p)); os.remove(p + '.lock'); t.join(60)
        check('props.json: a lock in use is waited for, not gone round', held and 'patient' in json.load(open(p)))


def normals():
    import lod_decimate as LD
    P = np.array([[[0, 0, 0], [8, 0, 0], [0, 8, 0]]], float); N = np.array([[[0, 0, 1], [0.01, 0, 0], [0, 0, 0]]], float); UV = np.zeros((1, 3, 2))
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, 'a.smd'); LD.write_smd(p, ['version 1', 'triangles'], ['m'], P, N, UV, [0])
        rows = [l.split() for l in open(p) if len(l.split()) == 9]; n = np.array([[float(v) for v in r[4:7]] for r in rows])
    check('lod_decimate: cancelled normals become the face\'s own', np.allclose(np.linalg.norm(n, axis=1), 1) and np.allclose(n[1], n[2]) and np.allclose(n[1], [0, 0, 1]), str(n.tolist()))


def digests():
    import hashlib, vmapgen
    def h(v): q = hashlib.sha1(); vmapgen._dval(q, v); return q.hexdigest()
    v = [1.5, 2.0, -0.0]
    check('digest: list, tuple, array.array and numpy give one hash', len({h(v), h(tuple(v)), h(array.array('f', v)), h(np.array(v, np.float32))}) == 1)
    check('digest: rows of numbers', h([(1.0, 2.0), (3.0, 4.0)]) == h(np.array([[1, 2], [3, 4]], np.float32)))
    check('digest: a numpy number', h(np.float32(0.25)) == h(0.25) and h(np.int32(7)) == h(7))
    class Odd: pass
    try: h(Odd()); ok = False
    except TypeError: ok = True
    check('digest: an unknown type is an error', ok)


def crumbs():
    import build_prop as BP
    cube = [(x, y, z) for x in (0, 4) for y in (0, 4) for z in (0, 4)]
    check('hull volume: cube 64, flat piece 0', abs(BP._hull_volume(cube) - 64) < 1e-6 and BP._hull_volume([(0, 0, 0), (4, 0, 0), (0, 4, 0), (4, 4, 0)]) == 0)


if __name__ == '__main__':
    for f in (writers, normals, digests, crumbs): f()
    print('%d failed' % len(BAD)); sys.exit(1 if BAD else 0)
