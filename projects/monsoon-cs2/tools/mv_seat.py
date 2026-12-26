"""mg_monsoon: every loose stone lies as a stone can lie; lit lanterns and candles give light (playtest 13, 26 Dec 2026). MV_SEAT=0 / MV_SMALL_LIGHTS=0: off.

The last pass over the placed props, so nothing else of the map moves (no draw, no footprint changes). What was wrong and what it does:
  collapsed_edge_01   Valve's broken END of a wall: 16 stones that cling to a wall on their left. Set down alone, a third of them hang in the air ("physics
                      defying rocks"). Near the ground each becomes the stock pile of fallen stones (collapsed_pile_01) in the same place
  loose_rock_11       a flat wall stone 20 u thick and 28 u square; it was stood on its thin edge and tipped up to 25 degrees. It lies on its broad face now
  stair rocks         tipped by a random angle against a level plane, whatever the slope: where an end stands more than HANG u clear the tilt goes over to the ground's
  rubble meshes       flat sets of up to 50 loose stones, set level: on a slope the outer ones floated. They follow the ground and sink by what still shows
  cover rocks         the big fallen stones beside the ruin walls (mv_ruins.cover) were left non-solid: solid from SOLID_H u over the ground
python mv_seat.py selftest. Offline numbers: D:/work/monsoon_pt13/map/an2.py. AI-generated (Claude) for skink52; not seen in CS2 yet."""
import math, os, sys
import numpy as np
from collections import Counter

AZ = 'models/props/de_aztec/hr_aztec/'
EDGE, PILE, SLAB = AZ + 'aztec_walls/aztec_wall_03_collapsed_edge_01.vmdl', AZ + 'aztec_walls/aztec_wall_03_collapsed_pile_01.vmdl', AZ + 'aztec_walls/aztec_wall_stone_04_loose_rock_11.vmdl'
ROCK, SETS = ('aztec_stairs_02_rock_', 'aztec_wall_03_stone_0'), ('stone_01_rubble_', 'stone_05_edge_debris')
EXTRA = {(-810, -1602): 7.0}      # rubble sets the rule does not catch (stones of the second layer hanging), lowered by hand: (x, y) -> u
HANG, SOLID_H, NEAR, SINK_MAX = 6.0, 18.0, 30.0, 9.0


def turn(p, y, r):
    p, y, r = (math.radians(a) for a in (p, y, r)); cp, sp, cy, sy, cr, sr = math.cos(p), math.sin(p), math.cos(y), math.sin(y), math.cos(r), math.sin(r)
    return np.array([[cp * cy, sp * sr * cy - cr * sy, sp * cr * cy + sr * sy], [cp * sy, sp * sr * sy + cr * cy, sp * cr * sy - sr * cy], [-sp, cp * sr, cp * cr]])


def angles(R):
    """the (pitch, yaw, roll) of a rotation matrix (turn's inverse)"""
    p = math.asin(max(-1.0, min(1.0, -R[2, 0])))
    if abs(R[2, 0]) > 0.9999: return math.degrees(p), math.degrees(math.atan2(-R[0, 1], R[1, 1])), 0.0
    return math.degrees(p), math.degrees(math.atan2(R[1, 0], R[0, 0])), math.degrees(math.atan2(R[2, 1], R[2, 2]))


def tilt_to(n):
    """the smallest rotation that takes +z to n"""
    n = np.asarray(n, float) / np.linalg.norm(n); v = np.cross((0, 0, 1.0), n); c = n[2]; K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / (1.0 + c)


class Ground:
    """the terrain, and what a stone can lie on over it: the solid world meshes"""
    def __init__(self, W, H):
        import mv_restcheck as RC
        self.H = H; T = [t for t in W.solids if len(t)]; T = np.concatenate(T) if T else np.zeros((0, 3, 3)); n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); L_ = np.linalg.norm(n, axis=1); up = n[:, 2] > 0.5 * np.maximum(L_, 1e-9)
        T = T[up & (np.ptp(T[:, :, :2], axis=1).max(1) < 900.0)]; self.D = RC.Down(T, np.zeros(len(T), int)) if len(T) else None

    def __call__(self, u, top):
        """the highest surface under `top` at the points u; the terrain where there is none"""
        g = np.asarray(self.H(u[:, 0], u[:, 1]), float)
        if self.D is None: return g
        h = self.D.heights(u, -1); return np.array([max([a] + [z for z, _ in b if z < top]) for a, b in zip(g, h)])

    def normal(self, x, y, r):
        a = np.linspace(0, 2 * math.pi, 12, endpoint=False); px, py = np.r_[x + r * np.cos(a), x + r * 0.5 * np.cos(a)], np.r_[y + r * np.sin(a), y + r * 0.5 * np.sin(a)]
        z = np.asarray(self.H(px, py), float); k = np.linalg.lstsq(np.c_[px - x, py - y, np.ones(len(px))], z, rcond=None)[0]; n = np.array([-k[0], -k[1], 1.0]); return n / np.linalg.norm(n)


def under(T, n=6):
    """(points, the underside's z there) of triangles T"""
    import mv_restcheck as RC
    V = T.reshape(-1, 3); lo, hi = V.min(0), V.max(0); u = np.stack(np.meshgrid(np.linspace(lo[0], hi[0], n + 2)[1:-1], np.linspace(lo[1], hi[1], n + 2)[1:-1]), -1).reshape(-1, 2)
    h = RC.Down(T, np.zeros(len(T), int)).heights(u, -1); k = [i for i in range(len(u)) if len(h[i])]
    return u[k], np.array([h[i][:, 0].min() for i in k])


def hang(d):
    """how far a stone's underside stands clear of what is under it (one edge sample in eight may be a rounded corner or a hole beside it)"""
    return float(np.percentile(d, 88)) if len(d) else 0.0


def seat(T0, s, R0, o, G):
    """a single stone: the least change of its tilt after which its underside is at most 4 u clear, sunk by a third of its height at most -> (R, o, hang)"""
    V0 = T0 * s; yaw = angles(R0)[1]; n = G.normal(o[0], o[1], 0.35 * float(np.ptp(V0.reshape(-1, 3) @ R0.T, axis=0)[:2].max())); F = tilt_to(n); best = None; p0, _, r0 = angles(R0)
    for f in (None, 0.6, 0.35, 0.15, 0.0):
        R = R0 if f is None else F @ turn(p0 * f, yaw, r0 * f); T = V0 @ R.T + np.array([o[0], o[1], 0.0]); u, z = under(T); h_ = float(np.ptp(T[:, :, 2])); d = z - G(u, o[2] + 0.5 * h_)
        zz = max(4.0 - hang(d), -float(np.percentile(d, 15)) - 0.33 * h_); zz = min(zz, -float(np.percentile(d, 15)) - 0.1 * h_); hg = hang(d) + zz
        if best is None or hg < best[2] - 0.5: best = (R, (o[0], o[1], zz), hg)
        if hg <= 4.5: break
    return best


def build(W, clone_lamp=True):
    import vmaplib, mv_open_edges as OE, mv_restcheck as RC, layout as L
    from mv_perf import _get, _set
    if os.environ.get('MV_SEAT', '1') != '0':
        G = Ground(W, L.height); c = Counter(); mesh = {}; left = []; hard = []
        def tri(m):
            if m not in mesh:
                OE.stock_dump([m]); mm = OE.model_mesh(m); mesh[m] = None if mm is None else np.asarray(mm[0], float)
            return mesh[m]
        for e in [x for x in vmaplib.new_children if getattr(x, 'type', '') == 'CMapEntity']:
            p = e.get('entity_properties')
            if p is None or _get(p, 'classname') != 'prop_static': continue
            m = _get(p, 'model'); edge, slab, rock, sets = m == EDGE, m == SLAB, any(k in m for k in ROCK), any(k in m for k in SETS)
            if not (edge or slab or rock or sets): continue
            o = np.array(e.attr('origin')[2], float); a = tuple(float(v) for v in e.attr('angles')[2]); s = np.array(e.attr('scales')[2], float); g0 = float(L.height(o[0], o[1])); T0 = tri(m)
            if T0 is None: c['no mesh'] += 1; continue
            R0 = turn(*a); T = (T0 * s) @ R0.T + o; lo, hi = float(T[:, :, 2].min()), float(T[:, :, 2].max()); new = None; m2 = m
            if hi < g0 - 2.0 or lo > g0 + NEAR: c['not on the ground'] += 1; continue                 # buried, or on a roof / a floor
            if edge:
                f = R0 @ np.array([27.0 * s[0], 0.0, 0.0]); s2 = s * 1.25; m2 = PILE; T2 = tri(PILE); n = G.normal(o[0] + f[0], o[1] + f[1], 45.0); R = tilt_to(n) @ turn(0, a[1], 0); t = (T2 * s2) @ R.T + np.array([o[0] + f[0], o[1] + f[1], 0.0]); u, z = under(t)
                new = (R, (o[0] + f[0], o[1] + f[1], -float(np.percentile(z - np.asarray(L.height(u[:, 0], u[:, 1])), 40)) - 2.0)); _set(p, 'model', PILE); _set(p, 'skin', 'moss_wet'); e.attr('scales')[2] = tuple(float(v) for v in s2); c['wall ends made piles'] += 1
            elif slab:
                fl = turn(90.0 if a[0] >= 0 else -90.0, 0.0, 0.0); R1 = turn(0.0, a[1], 0.0) @ fl; new_ = None
                n = G.normal(o[0], o[1], 14.0 * s[0]); R = tilt_to(n) @ turn(0.15 * a[0], 0, 0.15 * a[2]) @ R1; t = (T0 * s) @ R.T + np.array([o[0], o[1], 0.0]); u, z = under(t); d = z - G(u, hi); new = (R, (o[0], o[1], -float(np.percentile(d, 40)) - 0.28 * float(np.ptp(t[:, :, 2])))); c['slabs laid flat'] += 1
            elif rock:
                u, z = under(T); hg = hang(z - G(u, hi)) if len(u) else 0.0
                if hg > HANG:
                    R, o2, h2 = seat(T0, s, R0, o, G)
                    if h2 < hg - 1.0: new = (R, o2); c['stones seated'] += 1
                    else: left.append((m[-12:-5], [round(float(v)) for v in o], round(hg)))
            else:
                own = RC.split(T0); n = G.normal(o[0], o[1], 45.0 * s[0]); lvl = max(abs(a[0]), abs(a[2])) < 0.5; best = None
                for R in ([R0, tilt_to(n) @ R0] if lvl and 'rubble_loose' in m else [R0]):
                    t = (T0 * s) @ R.T + o; w = []
                    for i in range(own.max() + 1):
                        q = t[own == i]
                        if len(q) < 7: continue
                        u, z = under(q, 4)
                        if len(u): w.append((float((z - G(u, q[:, :, 2].max())).min()), float(T0[own == i][:, :, 2].min())))
                    base = min(z_ for _, z_ in w); k = max([d for d, z_ in w if z_ < base + 3.0])      # the lowest layer: what lies on another stone is held by it
                    if best is None or k < best[1] - 1.0: best = (R, k)
                R, k = best
                if 'rubble_loose' in m and k > 5.0:                                                    # too uneven for a flat set: the stock pile of fallen stones in its place
                    m2 = PILE; R = tilt_to(n) @ turn(0, a[1], 0); t = (tri(PILE) * s) @ R.T + np.array([o[0], o[1], 0.0]); u, z = under(t); new = (R, (o[0], o[1], -float(np.percentile(z - np.asarray(L.height(u[:, 0], u[:, 1])), 40)) - 2.0)); _set(p, 'model', PILE); _set(p, 'skin', 'moss_wet'); c['loose sets made piles'] += 1
                elif k > 2.0 or R is not R0: new = (R, (o[0], o[1], o[2] - min(max(k - 0.5, 0.0), SINK_MAX))); c['rubble sets lowered'] += 1; k > SINK_MAX + 3.0 and left.append((m.split('/')[-1][:-5], [round(float(v)) for v in o], round(k)))
            x_ = EXTRA.get((round(o[0]), round(o[1])), 0.0) if sets else 0.0
            if x_: new = (new[0], (new[1][0], new[1][1], new[1][2] - x_)) if new else (R0, (o[0], o[1], o[2] - x_)); c['lowered by hand'] += 1
            if new is not None:
                R, o2 = new; an = angles(R); e.attr('origin')[2] = tuple(round(float(v), 2) for v in o2); e.attr('angles')[2] = tuple(round(float(v), 2) for v in an); W.exc.append([m2, round(o2[0], 1), round(o2[1], 1), round(o2[2], 1), 'rock']); T = ((tri(m2)) * np.array(e.attr('scales')[2])) @ R.T + np.array(o2)
            if (rock or slab) and _get(p, 'solid') == '0' and float(T[:, :, 2].max()) - g0 >= SOLID_H and lo < g0 + 4.0:
                _set(p, 'solid', '6'); c['made solid'] += 1
                b_ = T0.reshape(-1, 3); hard.append((np.array(e.attr('origin')[2], float), R0 if new is None else new[0], 0.85 * 0.5 * np.ptp(b_, axis=0) * s))
                try: W.solids.append(T)
                except Exception: pass
        out = set()                                                                     # a plant that stood in one of the stones that are solid now goes (check_play 6)
        for e in vmaplib.new_children if hard else []:
            p = e.get('entity_properties') if getattr(e, 'type', '') == 'CMapEntity' else None
            if p is None or _get(p, 'classname') != 'prop_static' or _get(p, 'solid') != '0' or not any(k in _get(p, 'model') for k in ('fern', 'shrub', 'foliage', 'bush', 'plant')): continue
            o = np.array(e.attr('origin')[2], float)
            if any(np.all(np.abs(R.T @ (o - q))[:2] < h[:2]) and abs(o[2] - q[2]) < 40.0 for q, R, h in hard): out.add(id(e)); c['plants in stones out'] += 1; print('  out:', _get(p, 'model').split('/')[-1], [round(float(v)) for v in o])
        vmaplib.new_children[:] = [e for e in vmaplib.new_children if id(e) not in out]; vmaplib.counts['prop_static'] = vmaplib.counts.get('prop_static', len(out)) - len(out)
        print('mv_seat: %s; left as they are %s' % (dict(c), left))
    if os.environ.get('MV_SMALL_LIGHTS', '1') != '0':
        LAMPS = [np.array(e.attr('origin')[2], float) for e in vmaplib.new_children if getattr(e, 'type', '') == 'CMapEntity' and _get(e.get('entity_properties'), 'classname') == 'light_omni2']; n = Counter(); done = []
        for e in list(vmaplib.new_children):
            p = e.get('entity_properties') if getattr(e, 'type', '') == 'CMapEntity' else None
            if p is None or _get(p, 'classname') != 'prop_static': continue
            m = _get(p, 'model').split('/')[-1]; o = np.array(e.attr('origin')[2], float); lan = m == 'it_lantern1.vmdl'
            if not lan and not (m.startswith('ancient_lighting_candle_cluster') and m.endswith('_lit.vmdl')): continue
            if any(np.linalg.norm(q - o) < 45.0 for q in LAMPS + done): continue                        # it has its light (or shares its neighbour's)
            if lan: W.lamp(o[0], o[1], o[2] + 4.0, 220, '255 169 87', rng_=240.0)                      # as the lanterns of the posts
            else:                                                                                       # candles: baked only, no cost at run time; over the middle of the cluster
                off = turn(*[float(v) for v in e.attr('angles')[2]]) @ (np.array([-12.0, 11.4, 0.0]) if '_02_' in m else np.zeros(3)); W.fill_light(o[0] + off[0], o[1] + off[1], o[2] + 20.0, 45, '255 158 74', rng_=130.0)
            done.append(o); n['lantern' if lan else 'candles'] += 1
        print('mv_seat: small lights %s' % dict(n))


def selftest():
    r = np.random.RandomState(1)
    for _ in range(200):
        a = (r.uniform(-89, 89), r.uniform(-180, 180), r.uniform(-179, 179)); assert np.abs(turn(*angles(turn(*a))) - turn(*a)).max() < 1e-6, a
    for p in (90.0, -90.0): assert np.abs(turn(*angles(turn(0, 40, 0) @ turn(p, 0, 0))) - turn(0, 40, 0) @ turn(p, 0, 0)).max() < 1e-6
    n = np.array([0.3, -0.2, 0.9]); n /= np.linalg.norm(n); assert np.abs(tilt_to(n) @ (0, 0, 1.0) - n).max() < 1e-9; print('selftest ok')


if __name__ == '__main__': selftest() if sys.argv[1:] == ['selftest'] else print(__doc__)
