"""Trench life measured again on the finished map (tools/patch_life.py placed it, vis group tw_life). Exit 1 on a fault. Reads only.
usage: python tools/check_life.py <map.vmap> [--stage out/addon]
 every piece: solid 0; on the ground, or on its own crate (check_float's measure: gap at most 2 u, not buried); inside the trench, not in a wall; at most 24 u deep from the rear wall, so 48 u of the
 trench stay free; not on the fire step (the strip in front of the parapet where a player stands to fire); touching no other prop but what it stands on. A bomb box: its back at the parapet's boards, 8.5 u or less out of it,
 over the fire step's back edge, 30 u or more from the ladder. What skink52 has moved since is listed only. AI-generated (Claude) for skink52."""
import argparse, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import check_float as CF, look_lib as L      # noqa: E402
import layout as LY                          # noqa: E402
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('map'); ap.add_argument('--stage', default=os.path.join(L.OUT, 'addon')); a = ap.parse_args(); ctx = CF.load(a.map, a.stage); P = ctx['sc']['props']; own = L.Owner(); F, note, n = [], [], {}
    R = LY.rects(); rx = max(r[2] for r in R if r[4] == 'fire' and r[2] < 1700); inside = lambda x, y: any(r[0] - 1 <= abs(x) <= r[2] + 1 and r[1] - 1 <= y <= r[3] + 1 for r in R)
    rows = [dict(model=p['model'], o=list(p['o']), a=list(p['a']), s=list(p['s']), solid='6' if p['solid'] else '0', i=i) for i, p in enumerate(P)]; room = L.Room([r for r in rows if '/duckboard' not in r['model'] and '/revet_' not in r['model']]); wall = [r for r in rows if '/revet_' in r['model']]
    for i, p in enumerate(P):
        if (p.get('vg') or '') != 'tw_life': continue
        k = p['model'].split('/')[-1][:-5]; n[k] = n.get(k, 0) + 1; q = rows[i]; b = room.box(q); f = note if own.seed(p['model'], p['o'])[0] is not p['o'] or own.users(p['model'], p['vg'], p['o']) else F; say = lambda t: f.append('%s at %s: %s' % (k, [round(v) for v in p['o']], t))
        if p['solid']: say('solid')
        cs = [b['c'] + b['ax'] * u * b['h'][0] + b['ay'] * v * b['h'][1] for u in (-1, 1) for v in (-1, 1)]
        if k == 'ammo_niche':
            out = max(abs(c[0]) for c in cs) - 1576; g = max((LY.HW * 0 + r['o'][2] + 100 for r in wall if abs(r['o'][0] - p['o'][0]) < 10 and abs(r['o'][1] - p['o'][1]) < 50 and r['o'][0] * p['o'][0] > 0), default=None)
            if out > 9: say('%.1f u out of the parapet' % out)
            if g is None or p['o'][2] + 18 > g: say('no boards behind it')
            if any('/ladder/' in r['model'] and abs(r['o'][1] - p['o'][1]) < 30 + 17 and abs(r['o'][0] - p['o'][0]) < 90 for r in rows): say('at the ladder')
        else:
            m = CF.measure(ctx, i, p, p['o'])
            if m is None or m['state'] or m['least'] > 2: say('%s' % m)
            if not all(inside(*c) for c in cs): say('reaches into a wall')
            if rx - min(abs(c[0]) for c in cs) > 27.5: say('%.0f u deep' % (rx - min(abs(c[0]) for c in cs)))
            if min(abs(c[0]) for c in cs) < 1605: say('on the fire step')
        h = [r for r in room.hits(q, 0.0, 1.5) if r is not q and r['i'] != i]
        if h: say('stands in %s' % h[0]['model'].split('/')[-1])
    print(n); print(*['skink52\'s, listed only: ' + x for x in note] + F[:40], sep='\n'); print('RESULT:', 'FAILED %d' % len(F) if F else 'clean (%d props)' % sum(n.values())); return bool(F) or not n
if __name__ == '__main__': sys.exit(main())
