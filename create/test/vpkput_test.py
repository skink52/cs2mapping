"""vpkput.py: a small .vpk written, changed and read back (AI-generated). python create/test/vpkput_test.py"""
import os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..'))
import vpkput as K


def main():
    names = [n for n in ('write', 'save', 'dump') if hasattr(K, n)]
    assert names, 'vpkput has no writer'
    with tempfile.TemporaryDirectory() as d:
        a, b, c = (os.path.join(d, x) for x in ('a.vpk', 'b.vpk', 'c.vpk')); f = {'maps/x.vmap_c': b'map' * 500, 'maps/x/y.vtex_c': bytes(range(256))}
        w = getattr(K, names[0])
        try: w(a, f)
        except TypeError: w(f, a)
        assert K.read(a) == f
        n = os.path.join(d, 'n.nav'); open(n, 'wb').write(b'nav0')
        r = subprocess.run([sys.executable, os.path.join(HERE, '..', 'vpkput.py'), a, b, '--add', 'maps/x.nav=' + n], capture_output=True, text=True); assert r.returncode == 0, r.stderr
        assert K.read(b) == dict(f, **{'maps/x.nav': b'nav0'})
        r = subprocess.run([sys.executable, os.path.join(HERE, '..', 'vpkput.py'), b, c, '--remove', 'maps/x.nav'], capture_output=True, text=True); assert r.returncode == 0, r.stderr
        assert K.read(c) == f
    print('vpkput: ok')


if __name__ == '__main__': main()
