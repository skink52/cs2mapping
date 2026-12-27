"""What stands round the charge rooms of the next build, for test/mock.mjs (scenario charge): the outline of every solid hull and wall clip a man meets there and the rooms, taken off the
builder's trial map itself, so that no door post is forgotten (27 Dec 2026: the hand-copied boxes had none, and the test let bots run through one). Run it again after every new trial map.
usage: python test/charge_solids.py [region.pkl of the patched map (tools/mine_survey.py); default out/mine2/trial.pkl]          writes test/charge_solids.json; about 20 s
  rooms  [name, x0, y0, x1, y1, roof] of tools/mine_plan.py on the deep level, both halves; hulls  {m model or clip, u 1 = skink52's own, x = 1 | -1 the half, p outline seen from above, z [foot, top]}
AI-generated (Claude) for skink52."""
import datetime, json, os, pickle, sys
sys.dont_write_bytecode = True; P_ = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); sys.path.insert(0, os.path.join(P_, 'tools'))
import check_mine as K, mine_plan as P                     # noqa: E402
from shapely.geometry import MultiPoint                    # noqa: E402
X0, X1, Y0, Y1 = 640., 1600., -1700., -990.                # |x| and y of what the script's bots can meet on the way out


def main(src):
    O, bare = K.bodies(pickle.load(open(src, 'rb'))); hulls = []; r1 = lambda v: round(float(v), 1)
    if bare: sys.exit('solid, but no hull in the model: %s' % sorted(bare))
    for b in O:
        for V in b['V']:
            z0, z1 = V[:, 2].min(), V[:, 2].max(); h = MultiPoint(V[:, :2]).convex_hull
            if h.geom_type != 'Polygon' or z1 <= P.DEEP + K.LO or z0 >= P.DEEP + K.HI: continue          # under a step, or over his head
            s = 1 if h.centroid.x > 0 else -1; x = [q[0] * s for q in h.exterior.coords]; y = [q[1] for q in h.exterior.coords]
            if min(x) > X1 or max(x) < X0 or min(y) > Y1 or max(y) < Y0: continue
            hulls.append(dict(m=b['m'], u=int(bool(b['user'])), x=s, p=[[r1(q[0]), r1(q[1])] for q in h.exterior.coords[:-1]], z=[r1(z0), r1(z1)]))
    hulls.sort(key=lambda h: (-h['x'], h['m'], h['p'])); near = lambda r: min(abs(r[0]), abs(r[2])) < X1 and max(abs(r[0]), abs(r[2])) > X0 and r[1] < Y1 and r[3] > Y0
    rooms = [[k, *map(r1, r[:4]), r1(P.DEEP + r[5])] for k, r in P.rooms().items() if r[4] == P.DEEP and r[5] and near(r)]; j = lambda v: json.dumps(v, separators=(', ', ': '))
    if sum(h['m'] == 'clip' for h in hulls) < 20 or len(rooms) < 10: sys.exit('that map has no mines of tools/mine_plan.py')
    at = datetime.datetime.fromtimestamp(os.path.getmtime(src)).strftime('%Y-%m-%d %H:%M'); head = dict(by='test/charge_solids.py', map=os.path.basename(src), read=at, floor=P.DEEP)
    open(os.path.join(P_, 'test', 'charge_solids.json'), 'w', newline='\n').write('{"from": %s,\n "rooms": [\n  %s],\n "hulls": [\n  %s]}\n' % (j(head), ',\n  '.join(map(j, rooms)), ',\n  '.join(map(j, hulls))))
    print('%d rooms, %d hulls (%d clips) of %s, %s' % (len(rooms), len(hulls), sum(h['m'] == 'clip' for h in hulls), src, at))


if __name__ == '__main__': main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(P_, 'out', 'mine2', 'trial.pkl'))
