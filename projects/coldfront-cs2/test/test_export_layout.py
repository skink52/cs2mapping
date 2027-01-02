"""Unit tests of tools/export_layout.py on a small made-up layout.   python test/test_export_layout.py
AI-generated (Claude) for skink52. "Simulated"."""
import base64, json, math, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools'))
import numpy as np
import export_layout as E

ROW = lambda x, y, n: [[x + i * 82, y + j * 82] for j in range(4) for i in range(n)]
LOB = [[-900 + i * 64, 0, -900, 90] for i in range(32)]
MINI = dict(name='mini', boundary=[[-2000, -1200], [2000, -1200], [2000, 1200], [-2000, 1200]], terrain=dict(base=0, hills=[dict(at=[0, 900], r=300, h=100, top=0.3)]), shell=dict(box=[-2600, -1800, 2600, 1800], top=4300, bottom=-1100),
            walls=[dict(id='w', line=[[-400, -200], [400, -200]], h=124, t=16, gaps=[[0, -200, 200]])], buildings=[dict(id='b', at=[600, 500], size=[300, 200], yaw=30, h=300, roof='flat'), dict(id='open', at=[-600, 500], size=[300, 200], yaw=0, h=300, roof='flat', enter=True, doors=[[-600, 400, 64, 104]])],
            roads=[dict(id='r1', line=[[-1500, 0], [1500, 0]], w=340, surface='asphalt', tank=True), dict(id='r2', line=[[0, -900], [0, -60]], w=340, surface='cobble', tank=True)], tank_routes=[],
            bollards=[dict(line=[[-1000, 300], [-1000, 540]], gap=120)], flags=[dict(id=i, name=i, at=[x, 0], r=300, spawns=[dict(side=s, group=g, at=[x + (-200 if s == 'w' else 200), (g * 2 - 3) * 160], yaw=0) for s in 'we' for g in (1, 2)]) for i, x in (('A', -900), ('B', 900))],
            links=[['A', 'B']], mirror={'A': 'B'}, repair=[dict(id='repair_w', at=[-1500, -400], bay_r=200), dict(id='workshop_e', at=[1400, -500], bay_r=200)], racks=[dict(id='rack_A', at=[-900, 200], kind='AT', yaw=0)], aa=[dict(id='aa1', at=[0, 500])], crash=[dict(at=[1700, 1000])],
            lamps=[dict(id='lamp_x', at=[0, 0], z=500)], tank_parks=[dict(id='park_w', side='west', at=[-1600, 0], yaw=0), dict(id='park_e', side='east', at=[1600, 0], yaw=180)],
            bases=dict(west=dict(at=[-1700, -700], spawns=ROW(-1900, -1100, 8), poly=[[-2000, -1200], [-1200, -1200], [-1200, -500], [-2000, -500]], lobby=LOB, kill_zone=dict(poly=[[-2000, -1200], [-1200, -1200], [-1200, -500], [-2000, -500]], gaps=[[-1200, -800, 230]])),
                       east=dict(at=[1700, 700], spawns=ROW(1300, 800, 8), poly=[[1200, 500], [2000, 500], [2000, 1200], [1200, 1200]], lobby=LOB)))


class T(unittest.TestCase):
    @classmethod
    def setUpClass(c):
        f = os.path.join(tempfile.mkdtemp(), 'mini.json'); json.dump(MINI, open(f, 'w')); c.out = os.path.dirname(f); c.X, c.L, c.G = E.export(f, c.out)
        g = c.G['clear']; c.c = np.frombuffer(base64.b64decode(g['data']), np.uint8).reshape(g['ny'], g['nx']).astype(int) - 64
        h = c.G['height']; c.h = np.frombuffer(base64.b64decode(h['data']), '<u2').reshape(h['ny'], h['nx']) * h['step'] + h['base']
    def at(c, x, y): g = c.G['clear']; return c.c[round((y - g['y0']) / 32), round((x - g['x0']) / 32)]
    def test_checks_pass(c): c.assertEqual(c.X.bad, [])
    def test_files(c):
        for n in ('layout', 'grids', 'world'): c.assertTrue(os.path.getsize(os.path.join(c.out, n + '.json')) > 100)
    def test_grid_covers_the_play_area(c): g = c.G['clear']; c.assertTrue(g['x0'] <= -2400 and g['x0'] + 32 * (g['nx'] - 1) >= 2400 and g['y0'] <= -1600 and g['y0'] + 32 * (g['ny'] - 1) >= 1600)
    def test_clear_is_the_distance(c):
        g = c.G['clear']
        for x, y in ((-320, -96), (-320, -320), (320, 0)):      # the wall's faces are at y -192 and -208
            x, y = g['x0'] + 32 * round((x - g['x0']) / 32), g['y0'] + 32 * round((y - g['y0']) / 32); c.assertAlmostEqual(c.at(x, y), min(191, min(abs(y + 192), abs(y + 208))), delta=8)
        c.assertLess(c.at(600, 500), -40); c.assertEqual(c.at(-2100, 0), -64); c.assertLess(c.at(-1000, 416), 60)      # in a house, outside, between bollards
    def test_the_gap_is_open(c): c.assertGreater(c.at(0, -192), 70)
    def test_height(c): h = c.G['height']; c.assertAlmostEqual(c.h[round((900 - h['y0']) / 64), round((0 - h['x0']) / 64)], 100, delta=6); c.assertAlmostEqual(c.h[round((-900 - h['y0']) / 64), round((-1500 - h['x0']) / 64)], 0, delta=0.5)
    def test_surface(c): h = c.G['surf']; i = lambda x, y: h['data'][round((y - h['y0']) / 64) * h['nx'] + round((x - h['x0']) / 64)]; c.assertEqual((i(-1000, 0), i(0, -700), i(-1700, -900), i(-300, 700)), ('2', '1', '3', '0'))
    def test_men_in_houses_are_found(c): c.assertEqual(c.X.stands(600, 500, 0), 'house'); c.assertEqual(c.X.stands(-600, 500, 0), ''); c.assertEqual(c.X.stands(-740, 500, 0), 'wall'); c.assertEqual(c.X.stands(-600, 400, 0), '')      # inside a closed one, in an open one, in its wall, in its door
    def test_roads_are_one_net(c):
        R = c.L['roads']; c.assertGreaterEqual(len(R['nodes']), 6); c.assertTrue(all(c.X.clear(*q[:2]) >= 77 for q in R['nodes'])); c.assertTrue(any(math.dist(q[:2], (0, 0)) < 130 for q in R['nodes']))
    def test_a_hole_is_ground_and_no_wall(c):
        m = json.loads(json.dumps(MINI)); m['terrain']['hills'].append(dict(at=[-1000, -900], r=130, h=-110, top=0.6)); f = os.path.join(c.out, 'hole.json')
        with open(f, 'w') as o: json.dump(m, o)
        X, _, G = E.export(f); g, h, p = G['clear'], G['height'], G['fine']; n = np.frombuffer(base64.b64decode(g['data']), np.uint8).reshape(g['ny'], g['nx']).astype(int) - 64; b = np.frombuffer(base64.b64decode(p['data']), np.uint8).reshape(p['n'], 30).astype(int)
        c.assertGreater(n[round((-900 - g['y0']) / 32), round((-1000 - g['x0']) / 32)], 100); c.assertGreater(p['n'], 3); c.assertLess(p['n'], 130); at = b[:, 0] + 256 * b[:, 1]; low = (b[:, 2] + 256 * b[:, 3]) / 4 - 4096; c.assertAlmostEqual(low.min(), -110, delta=4)
        k = int(at[low.argmin()]); x, y = h['x0'] + 64 * (k % h['nx']), h['y0'] + 64 * (k // h['nx']); c.assertLess(math.hypot(x + 32 + 1000, y + 32 + 900), 160)
    def test_every_uniform_has_riding_poses(c):      # else his hands lie beside the grips: models/bikes/rider/pack.py again
        R = json.load(open(os.path.join(E.ROOT, 'models/bikes/rider/ride_clips.json'), encoding='utf8')); d = os.path.join(E.own_addon.OUT, 'models/player/gmod'); U = [u for u in os.listdir(d) if u.startswith('cf')] if os.path.isdir(d) else []
        c.assertEqual([u for u in U if R['body'].get(u) not in R['rides']['w' if u.startswith(('cf_west', 'cfw')) else 'e']], [])
    def test_names(c):
        L = c.L; c.assertEqual([f['id'] for f in L['flags']], ['a', 'b']); c.assertEqual(L['mirror'], {'a': 'b'}); c.assertEqual(L['links'], [['a', 'b']]); c.assertEqual([t['id'] for t in L['tanks']], ['w1', 'e1'])
        c.assertEqual([b['side'] for b in L['bays']], ['w', '']); c.assertEqual((L['racks'][0]['flag'], L['racks'][0]['kind']), ('a', 'at')); c.assertEqual(L['flags'][0]['spawns'][0][4:], ['w', 1]); c.assertEqual(L['bases']['w']['zone']['gaps'], [[-1200, -800, 230]]); c.assertEqual(L['lamps'][0]['id'], 'x')
    def test_a_bad_layout_is_refused(c):
        m = json.loads(json.dumps(MINI)); m['flags'][0]['spawns'][0]['at'] = [600, 500]; m['tank_parks'][0]['at'] = [-1990, 0]; f = os.path.join(c.out, 'bad.json'); json.dump(m, open(f, 'w')); X, _, _ = E.export(f); c.assertTrue(any('stands in a house' in b for b in X.bad)); c.assertTrue(any('park w1' in b for b in X.bad))


class Notes(unittest.TestCase):
    def test_tree_in_a_deck_and_pole_in_a_wagon(c):
        a = [q for q in MINI['flags'] if q['id'] == 'A'][0]['at']; d = json.loads(json.dumps(MINI)); d['railcars'] = [dict(id='loco', at=[a[0] + 100, a[1]], size=[270, 90], h=130, yaw=0)]
        d['bridges'] = [dict(id='br', line=[[-200, -500], [200, -500]], w=440, z=[40, 40], tank=True)]; d['trees'] = [dict(id='willow', at=[0, -500], r=100, h=300), dict(id='oak', at=[-600, 900], r=100, h=300)]
        f = os.path.join(tempfile.mkdtemp(), 'mini.json'); json.dump(d, open(f, 'w')); X, L, G = E.export(f)
        s = ' | '.join(X.notes); c.assertIn('tree willow stands in a bridge deck', s); c.assertNotIn('oak', s); c.assertIn('the pole of flag a stands in a', s)


if __name__ == '__main__': unittest.main()
