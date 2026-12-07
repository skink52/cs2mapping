"""Light probe volumes the bake gets right: tiles under CS2's per-volume voxel cap, origins in open air.

Why (7 Dec 2026, cs16 r14/r15 and the ports):
- CS2 keeps about 128 voxels an axis per env_combined_light_probe_volume and widens the voxels of a bigger one (cs16: 24 u asked,
  33-55 u baked). Probes that far apart light guns and probe-lit brushes through walls. Tiles of at most MAX_VOX keep the voxel size.
- With "Ignore Unreachable Space" (flood_fill 1) the bake fills from the volume's origin. An origin in the void baked the volume inside
  out (cs16 nuke: playable air shadowed); an origin inside solid did the same to mg_kohztec_course's boulder walls (shadows on them
  "through solid walls", skink52 7 Dec). probecover / probefill / waterprobe used to put the origin at the box centre, which lands in
  rock or void often enough.
- Open air = from the point, a ray along each of the six axes hits a front face (never a back face, never nothing) at least CLEAR
  units away. Candidates: spawns, teleport destinations and other places players stand inside the box first, then a grid from the
  middle out. A flood-filled box with no open air at all is left out (its probes would bake nothing useful).

run(m, c=None, merge=(), voxel=None, priority=None): fixes every volume in place; returns the log lines.
  merge: node ids or targetnames of volumes to replace by one tiling over their combined box (voxel / priority for those tiles);
  origin: the merged volume's origin (one tile only), checked to be open air, when the search would pick the wrong pocket of air.
  Volumes already right are not touched (Hammer edits stay as they are).
usage: python -I tools/probefix.py <in.vmap> <out.vmap> [--merge id,name,... [--voxel 24] [--priority 1] [--origin x,y,z]] [--dry]
"""
import math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vmapedit as V, dmx, mapsanity as MS

MAX_VOX = 120         # voxels an axis per tile (CS2 keeps about 128)
OVERLAP = 64.0        # units neighbouring tiles share
CLEAR = 24.0          # wanted distance from an origin to the nearest face
DIRS = np.array(((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)), float)
STAND = ('info_player_terrorist', 'info_player_counterterrorist', 'info_player_start', 'info_deathmatch_spawn', 'info_teleport_destination',
         'point_teleport', 'info_target', 'info_player_teleport_destination')


class Faces:
    """the enclosing faces (mapsanity.enclosing_triangles) with first-hit ray tests along the axes"""
    def __init__(s, m=None, T=None):
        T = MS.enclosing_triangles(m) if T is None else np.asarray(T, float); s.T = T
        s.e1 = T[:, 1] - T[:, 0]; s.e2 = T[:, 2] - T[:, 0]; s.N = np.cross(s.e1, s.e2)
        s.lo = T.min(1); s.hi = T.max(1)

    def first(s, p, k):
        """(distance, facing) of the first face hit from p along DIRS[k] (facing < 0: front face), or None"""
        ax = int(np.argmax(np.abs(DIRS[k]))); o = [a for a in range(3) if a != ax]
        sel = np.where((s.lo[:, o[0]] <= p[o[0]]) & (p[o[0]] <= s.hi[:, o[0]]) & (s.lo[:, o[1]] <= p[o[1]]) & (p[o[1]] <= s.hi[:, o[1]]))[0]
        if not len(sel): return None
        d = DIRS[k]; T0 = s.T[sel, 0]; e1 = s.e1[sel]; e2 = s.e2[sel]
        h = np.cross(d, e2); a = np.einsum('ij,ij->i', e1, h); ok = np.abs(a) > 1e-9; f = np.where(ok, 1.0 / np.where(ok, a, 1), 0)
        sv = p - T0; u = f * np.einsum('ij,ij->i', sv, h); q = np.cross(sv, e1); v = f * (q @ d); t = f * np.einsum('ij,ij->i', e2, q)
        hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-3)
        if not hit.any(): return None
        i = np.where(hit)[0][np.argmin(t[hit])]
        return float(t[i]), float(s.N[sel[i]] @ d)

    def state(s, p):
        """'air' (every axis hits a front face), 'void' (2+ axes hit nothing), 'solid' (2+ axes hit a back face: inside a brush, or a
        thin slab such as mg_kohztec_course's volume at (1200, -2112, -240), which baked no light at all) or 'mixed';
        and the distance to the nearest face"""
        p = np.asarray(p, float); hits = [s.first(p, k) for k in range(6)]
        miss = sum(h is None for h in hits); back = sum(h is not None and h[1] > 0 for h in hits)
        near = min([h[0] for h in hits if h is not None] or [0.0])
        if miss >= 2: return 'void', near
        if back >= 2: return 'solid', near
        return ('air' if miss == 0 and back == 0 else 'mixed'), near


def tiles(lo, hi, voxel, max_vox=MAX_VOX, overlap=OVERLAP):
    """(lo, hi) boxes covering lo..hi, each at most max_vox * voxel long an axis"""
    span = max_vox * voxel; axes = []
    for a, b in zip(lo, hi):
        L = b - a; n = max(1, math.ceil((L - overlap) / (span - overlap))); t = (L + (n - 1) * overlap) / n
        axes.append([(a + i * (t - overlap), a + i * (t - overlap) + t) for i in range(n)])
    return [((x[0], y[0], z[0]), (x[1], y[1], z[1])) for x in axes[0] for y in axes[1] for z in axes[2]]


def stand_points(m):
    """[spawns and teleport targets (+40 u), trigger centres]: places players are, best first. A trigger centre can sit in a pit
    sealed off at bake time (mg_kohztec_course's trapdoor shaft), so it comes after the spawns."""
    a = [np.array(m.origin(e), float) + (0, 0, 40) for e in m.by_class(*STAND)]
    b = []
    for e in m.by_class('trigger_teleport', 'trigger_multiple', 'trigger_once', 'func_buyzone'):
        bb = m.bounds(e)
        if bb: b.append((np.array(bb[0]) + bb[1]) / 2)
    return [np.array(a).reshape(-1, 3), np.array(b).reshape(-1, 3)]


def air_origin(F, lo, hi, stand, voxel=48.0, budget=600):
    """an open-air point inside lo..hi (12 u in from the sides), or None: places players stand first, then a grid from the middle out"""
    lo = np.asarray(lo, float) + 12; hi = np.asarray(hi, float) - 12
    if np.any(hi < lo): lo = hi = (lo + hi) / 2
    mid = (lo + hi) / 2; best = None; cands = []
    for S in (stand if isinstance(stand, list) else [stand]):
        inside = S[np.all((S >= lo) & (S <= hi), 1)] if len(S) else S
        cands += list(inside[np.argsort(np.linalg.norm(inside - mid, axis=1))]) if len(inside) else []
    step = max(voxel / 2, float(np.max(hi - lo)) / 16, 8.0)
    ax = [np.arange(lo[k], hi[k] + 1e-6, step) if hi[k] > lo[k] else np.array([lo[k]]) for k in range(3)]
    G = np.stack(np.meshgrid(*ax, indexing='ij'), -1).reshape(-1, 3)
    G = G[np.argsort(np.linalg.norm(G - mid, axis=1))][:budget]
    for p in cands + list(G):
        st, near = F.state(p)
        if st != 'air': continue
        if near >= CLEAR: return p
        if best is None or near > best[1]: best = (p, near)
    return best[0] if best and best[1] >= 4 else None


def _props(m, e):
    return {k.decode(): (v.decode() if isinstance(v, bytes) else v) for k, t, v in m.props(e)['attrs'] if k != b'classname'}


def _vec(s): return np.array([float(x) for x in str(s).split()[:3]])


def run(m, c=None, merge=(), voxel=None, priority=None, origin=None):
    log = []
    vols = list(m.by_class('env_combined_light_probe_volume'))
    if not vols: return log
    F = Faces(m); stand = stand_points(m); parents = m.parent_of()
    merge = {str(x).lower() for x in merge}
    picked = [e for e in vols if str(e) in merge or str(m.g(e, b'nodeID')) in merge or (m.name(e) or '').lower() in merge]
    jobs = []   # (volumes to replace, lo, hi, voxel, props, why)
    if picked:
        lo = np.min([np.array(m.origin(e)) + _vec(m.P(e, 'box_mins')) for e in picked], 0)
        hi = np.max([np.array(m.origin(e)) + _vec(m.P(e, 'box_maxs')) for e in picked], 0)
        pr = _props(m, picked[0]); vs = float(voxel or min(float(m.P(e, 'voxel_size', 48) or 48) for e in picked))
        pr.update(flood_fill='1', edge_fade_dists='0 0 0')
        if priority is not None: pr['indoor_outdoor_level'] = str(priority)
        jobs.append((picked, lo, hi, vs, pr, 'merged %d volumes' % len(picked)))
        if origin is not None:
            st = F.state(origin)
            if st[0] != 'air' or not np.all((lo <= origin) & (origin <= hi)): sys.exit('--origin %s is %s (%.0f u from a face), not open air inside the box' % (origin, st[0], st[1]))
    for e in vols:
        if e in picked: continue
        o = np.array(m.origin(e)); lo = o + _vec(m.P(e, 'box_mins', '-72 -72 -72')); hi = o + _vec(m.P(e, 'box_maxs', '72 72 72'))
        vs = float(m.P(e, 'voxel_size', 48) or 48); n = (hi - lo) / vs; ff = m.P(e, 'flood_fill', '1') not in ('0', 'false')
        why = []
        if n.max() > MS.PROBE_MAX_VOX: why.append('%s voxels of %g u' % ('x'.join('%d' % round(x) for x in n), vs))
        if ff:
            st = 'outside its box' if not all(lo - 1 <= o) or not all(o <= hi + 1) else F.state(o)[0]
            if st in ('void', 'solid', 'outside its box'): why.append('origin %s' % ('in the ' + st if st != 'outside its box' else st))
        if why: jobs.append(([e], lo, hi, vs, _props(m, e), ', '.join(why)))
    for olds, lo, hi, vs, pr, why in jobs:
        e0 = olds[0]; name = pr.get('targetname', ''); ff = str(pr.get('flood_fill', '1')) not in ('0', 'false')
        boxes = tiles(lo, hi, vs) if ((hi - lo) / vs).max() > MAX_VOX else [(tuple(lo), tuple(hi))]
        placed = []
        for a, b in boxes:
            a = np.array(a); b = np.array(b)
            o = (np.asarray(origin, float) if origin is not None and olds is picked and len(boxes) == 1 else air_origin(F, a, b, stand, vs)) if ff else (a + b) / 2
            if o is None: log.append('  %s: tile %s .. %s has no open air: left out' % (name or e0, a.round().tolist(), b.round().tolist())); continue
            placed.append((o, a, b))
        group = m.g(e0, b'customVisGroup', b''); parent = parents.get(e0, m.world)
        for e in olds: m.remove_node(e)
        for k, (o, a, b) in enumerate(placed):
            p = dict(pr, box_mins='%g %g %g' % tuple(a - o), box_maxs='%g %g %g' % tuple(b - o), voxel_size='%.1f' % vs)
            p.pop('origin', None); p.pop('angles', None)
            if name and len(placed) > 1: p['targetname'] = '%s_%d' % (name, k + 1)
            n = m.new_entity('env_combined_light_probe_volume', o, p, parent=parent)
            if group: dmx.set_(m.E[n], b'customVisGroup', V.T_STR, group)
        log.append('probefix: %s (%s): %s -> %d volume%s at %g u, origins %s' % (
            name or 'volume %d' % m.g(e0, b'nodeID', 0),
            why, ' '.join('%g' % round(x) for x in lo) + ' .. ' + ' '.join('%g' % round(x) for x in hi), len(placed), '' if len(placed) == 1 else 's', vs,
            '; '.join(' '.join('%g' % round(x) for x in o) for o, _, _ in placed)[:300]))
    if not jobs: log.append('probefix: every light probe volume is under the voxel cap with its origin in open air')
    if c is not None: c.log.extend(log)
    return log


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument('src'); ap.add_argument('dst'); ap.add_argument('--merge', default='')
    ap.add_argument('--voxel', type=float); ap.add_argument('--priority', type=int); ap.add_argument('--origin'); ap.add_argument('--dry', action='store_true')
    a = ap.parse_args()
    if os.path.abspath(a.src) == os.path.abspath(a.dst): sys.exit('refusing to overwrite the input')
    m = V.Map(a.src)
    org = np.array([float(x) for x in a.origin.split(',')]) if a.origin else None
    for line in run(m, merge=[x for x in a.merge.split(',') if x], voxel=a.voxel, priority=a.priority, origin=org): print(line)
    if not a.dry: m.save(a.dst)
