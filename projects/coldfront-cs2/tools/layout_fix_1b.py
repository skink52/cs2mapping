"""layout change 1b: hand repairs of what the generator and the balance simulation found. v3/layout.json -> v4/layout.json. AI-generated (Claude)."""
import json, math
d = json.load(open('D:/work/warfare3/design/v3/layout.json', encoding='utf8')); F = {f['id']: f for f in d['flags']}; B = {b['id']: b for b in d['buildings']}
def sp(f, old, new):
    q = [p for p in F[f]['spawns'] if p['at'] == old]; assert len(q) == 1, (f, old); q[0]['at'] = new; q[0]['yaw'] = round(math.degrees(math.atan2(F[f]['at'][1] - new[1], F[f]['at'][0] - new[0])))
F['B']['at'] = [-1890, 1628]; F['D']['at'] = [1866, -1586]      # the poles stood in the mill's door and in the locomotive
for o, n in (([-2316, -828], [-2316, -872]), ([-2380, -812], [-2520, -860]), ([-2252, -828], [-2252, -872]), ([-2204, -780], [-2188, -872])): sp('A', o, n)      # out of the stair
sp('C', [-804, 500], [-628, 452]); sp('E', [2084, 1620], [1968, 1684]); sp('E', [2020, 1604], [2184, 1684])
w = [w for w in d['walls'] if w['id'] == 'l_w3r_0'][0]; w['line'] = [[x, y - 20] for x, y in w['line']]     # the tail of a tank on beet_cut touched it
def wall(b, p):
    x0, y0, x1, y1 = b['box']; return ('x', y0) if abs(p[1] - y0) < 2 else ('x', y1) if abs(p[1] - y1) < 2 else ('y', x0) if abs(p[0] - x0) < 2 else ('y', x1)
for b in B.values():                                                                         # a window inside its own door: along the wall to the nearest free place
    if 'box' not in b or not isinstance(b.get('windows'), list): continue
    for q in b['windows']:
        ax, at = wall(b, q); i = 0 if ax == 'x' else 1; lo, hi = b['box'][i] + 40, b['box'][i + 2] - 40
        no = [(p[i], p[2] / 2 + q[2] / 2 + 16) for p in b.get('doors', []) if wall(b, p) == (ax, at)] + [(p[i], q[2] + 16) for p in b['windows'] if p is not q and None not in p and wall(b, p) == (ax, at)]
        ok = lambda v: lo <= v <= hi and all(abs(v - c) >= r for c, r in no)
        if any(abs(q[i] - p[i]) < p[2] / 2 + q[2] / 2 + 4 for p in b.get('doors', []) if wall(b, p) == (ax, at)):
            c = [v for k in range(0, 400, 4) for v in (q[i] - k, q[i] + k) if ok(v)]; print(b['id'], 'window', q[:2], '->', c[0] if c else 'dropped'); q[i] = c[0] if c else None
    b['windows'] = [q for q in b['windows'] if None not in q]
json.dump(d, open('D:/work/warfare3/design/v4/layout.json', 'w', encoding='utf8'), indent=1, ensure_ascii=False)
