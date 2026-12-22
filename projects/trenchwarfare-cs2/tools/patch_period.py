"""Ypres, October 1917: what is out of period goes (22 Dec 2026, docs/OVERHAUL_WARFARE.md section 4 batch 2), as one guarded delta patch (chain stage 5p_period).
usage: python tools/patch_period.py --in V --out V [--targets T] [--report R]
  tank_a7v (first action 21 Mar 1918), tank_renault_ft (31 May 1918) -> Mark IV wrecks (models/tw/wreck_tank), in place, each turned its own way (four wrecks, headings at least 45 degrees apart, each in front of its own track ruts), sunk 20 / 44 u into the
      ground, at least 34 u (a player and 2), collision hull to hull, from the next solid thing higher than a step; the place moves up to 96 u when it has to
  inferno_pallet_wood_01 x5 (shipping pallets) removed, what stood on them set down; wheelbarrow01a x2 at the aerodromes (steel tray, rubber tyre) removed
  casings x2 in the mortar pits removed (a muzzle loader leaves no brass; the two in no man's land stay)
  ancient_lighting_candle_cluster x4 in the dressing stations -> tl_lantern
Only generated props (look_lib.Owner). What is skink52's and out of period is listed in the report and left alone. The aerodrome sign's words: tools/build_step28.py. AI-generated (Claude) for skink52."""
import math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import patch_seams as PS, look_lib as L      # noqa: E402
WRECK = 'models/tw/wreck_tank/wreck_tank.vmdl'; LAMP = 'models/tw/tl_lantern/tl_lantern.vmdl'
TANKS = {'tank_a7v': 347.0, 'tank_renault_ft': 285.0}      # new heading wanted: away from the track ruts patch_terrain cut behind each (they leave at 190 and 105 degrees); the other two stand at 34 and 205
SINK = {'tank_a7v': 20.0, 'tank_renault_ft': 44.0}      # u into the mud. The Renault was low (top 46): a Mark IV on the ground there would hide 17 % of the fire lines between the trenches instead of 3 %
WANT = dict(tank_a7v=1, tank_renault_ft=1, inferno_pallet_wood_01=5, wheelbarrow01a=2, casings=2, ancient_lighting_candle_cluster_01_lit=4)
turn = lambda a, b: abs((a - b + 180) % 360 - 180)


def main():
    a = L.args(__doc__); K = L.Patch(a, 'patch_period', PS.V, PS.dmx, PS.safepath); m = K.m; own = L.Owner(); G = L.ground(m); P = L.prop_rows(m); hit, his, tanks = {}, [], []
    for p in P: p['n'] = p['model'].split('/')[-1][:-5]; p['his'] = own.users(p['model'], p['vg'], p['o'])
    for p in L.user_rows(P):
        n = p['model'].split('/')[-1][:-5]
        if (n in WANT and n != 'casings' or n in ('howitzer_bl8', 'field_telephone', 'gm_canon75', 'gun_75mm')) and own.users(p['model'], p['vg'], p['o']): his.append('%s at %s' % (n, [round(v) for v in p['o']]))
    room = L.Room([p for p in L.user_rows(P) if p['model'].split('/')[-1][:-5] not in TANKS])
    low = lambda r: max((h[2] for h in L.hulls(r)), default=-1e9) < G['z'](*r['o'][:2]) + 18      # what a player steps over may stand close by, never inside
    for p in P:
        n, e = p['n'], p['e']
        if n not in WANT or p['his'] or n == 'casings' and abs(p['o'][0]) < 2600: continue
        hit[n] = hit.get(n, 0) + 1
        if n in TANKS:
            yaws = [q['a'][1] for q in P if q['model'] == WRECK] + [t['yaw'] for t in tanks]; best = None
            for dy in (0, 10, -10, 20, -20, 30, -30):
                yaw = TANKS[n] + dy
                if min(turn(yaw, y) for y in yaws) < 45: continue
                for dx, dz in sorted(((i, j) for i in range(-96, 97, 24) for j in range(-96, 97, 24)), key=lambda d: d[0] ** 2 + d[1] ** 2):
                    q = L.seat(G, dict(model=WRECK, solid='6', o=[p['o'][0] + dx, p['o'][1] + dz, 0], a=[0, yaw, 0], s=[1, 1, 1]), grid=16, sink=SINK[n], lean=12.0); H = [(r, L.hull_gap(q, r)) for r in room.hits(q, 34.0, 0.0)]; near = [r for r, d in H if r['solid'] not in ('0', '') and d < (3 if low(r) else 34)]; wire = sum(r['solid'] in ('0', '') and d <= 0 for r, d in H)
                    cost = math.hypot(dx, dz) + abs(dy) + 2.5 * q['rough'] + 400 * len(near) + 40 * wire
                    if best is None or cost < best[0]: best = (cost, q, near, dx, dz)
            c, q, near, dx, dz = best
            if near: sys.exit('patch_period: no free place for the Mark IV at %s (%s): nothing written' % (p['o'], [r['model'] for r in near]))
            K.key(e, 'model', WRECK, 'Mark IV wreck for %s' % n); K.place(e, q['o'], q['a'], 'Mark IV wreck for %s' % n); K.assets.add(WRECK); room.add(q)
            tanks.append(dict(was=n, yaw=q['a'][1], at=[round(v, 1) for v in q['o']], angles=[round(v, 1) for v in q['a']], moved=[dx, dz], rough=round(q['rough'], 1)))
        elif n.startswith('ancient'): K.key(e, 'model', LAMP, 'hurricane lamp for altar candles'); K.assets.add(LAMP)
        else:
            if n.startswith('inferno'):
                for q in P:                                                    # what stands on the pallet comes down with it
                    if q is not p and q['n'] not in WANT and not q['his'] and math.hypot(q['o'][0] - p['o'][0], q['o'][1] - p['o'][1]) < 34 and 3 < q['o'][2] - p['o'][2] < 60:
                        dz = 0.0 if q.get('down') else 5.9; q['down'] = True; K.place(q['e'], [q['o'][0], q['o'][1], q['o'][2] - dz], None, 'set down: its pallet is gone'); hit['set down'] = hit.get('set down', 0) + 1
            K.remove(e, 'out of period: %s' % n)
    bad = {k: (hit.get(k, 0), v) for k, v in WANT.items() if hit.get(k, 0) != v}
    if bad: sys.exit('patch_period: TARGET MISMATCH (found, wanted), nothing written: %s' % bad)
    K.rep.update(counts=hit, tanks=tanks, skink52_left_alone=his); [print('  Mark IV for the %(was)s at %(at)s, angles %(angles)s, moved %(moved)s, ground uneven by %(rough)s u' % t) for t in tanks]; print("  skink52's own, left alone: %s" % '; '.join(his)); K.save('period: %s' % hit)


if __name__ == '__main__': main()
