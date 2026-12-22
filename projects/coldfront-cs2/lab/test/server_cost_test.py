"""put/take of server_cost.py in a temporary folder: never overwrites, never removes what is not ours. python test/server_cost_test.py"""
import os, sys, tempfile
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
import server_cost as S
with tempfile.TemporaryDirectory() as d:
    j = lambda n: os.path.join(d, n); w = lambda n, b: open(j(n), 'wb').write(b); r = lambda n: open(j(n), 'rb').read()
    w('src', b'map' * 999); S.put(j('src'), j('dst'), j('note')); assert r('dst') == r('src')
    assert S.take(j('note')) and not os.path.exists(j('dst')) and not os.path.exists(j('note'))
    w('dst', b'other')
    try: S.put(j('src'), j('dst'), j('note')); raise AssertionError('overwrote')
    except SystemExit: pass
    assert r('dst') == b'other' and not os.path.exists(j('note'))
    os.remove(j('dst')); S.put(j('src'), j('dst'), j('note')); w('dst', b'changed'); assert S.take(j('note')) is False and r('dst') == b'changed' and os.path.exists(j('note'))
    w('dst', r('src'))
    with open(j('dst'), 'rb'): assert S.take(j('note'), tries=1) is False and os.path.exists(j('dst'))
    assert S.take(j('note')) and S.take(j('note'))
print('server_cost: ok')
