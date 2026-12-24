"""Wet October ground (23 Dec 2026), chain stage 9g_ground, between 9s_signs and 9t_tint: vertex paint and two material names, nothing else.
usage: python tools/patch_ground.py --in V --out V [--targets T] [--report R]        about a minute, under 1 GB (vmap_np.py: byte edits, the file is never rebuilt)
       python tools/patch_ground.py --sky --in V --out V [...]                        the 3D skybox's ground (tools/build_step36.py calls it)
  then python tools/patch_guard.py <in> <out> <targets> --strict
Changes, only in meshes of the vis groups tw_gen and tw_mud (tw_sky with --sky):
  paint      ground tiles, banks, floors: lightness by height and slope, a warm tint, wetness only in hollows, ruts, crater floors, the water's edge and the trench floor (was .35 everywhere),
             grass thinned where water stands (tools/ground_paint.py). Mud banks take the change of the floor beside them; their own gloss is cut (they read as grey glass)
  material   Valve's grass / dirt blend -> our copy; Valve's Aztec water -> tw_crater_water on the crater ponds, trench pools and skink52's own two ponds (23 Dec 2026: "make the water consistent"); tools/build_step36.py makes both
Left alone: every position, normal, uv, face, solid, light and entity; skink52's meshes (tw_user, ungrouped; of their two ponds only the name of the water material changes); the water of the gallery (no sky above it).
Counts are asserted; anything unexpected = nothing written. After writing, both files are compared byte by byte outside the declared places. AI-generated (Claude) for skink52."""
import collections, json, os, sys, time, zlib
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE); OUT = os.path.join(PROJ, 'out'); sys.path.insert(0, HERE)
from vmap_np import Vmap                                     # noqa: E402
import ground_paint as GP                                    # noqa: E402
G = 'materials/tw/ground/'; BATTLE = G + 'tw_blend_mud_grass.vmat'; BANK = G + 'tw_mud_bank.vmat'
FOREST = 'materials/de_ancient/hr_ancient_blend_groundgrass01-grounddirt01-wet.vmat'; NFOREST = G + 'tw_hr_ancient_blend_groundgrass01-grounddirt01-wet.vmat'
WATER = 'materials/de_aztec/hr_aztec/hr_aztec_water_shallow.vmat'; NWATER = G + 'tw_crater_water.vmat'
WANT = {'battle': 304, 'forest': 396, 'ponds and pools': 125, 'gallery water, left': 1, "skink52's ponds": 2}      # exact (24 Dec 2026: 125, one more trench pool with the two new communication trenches); the mud banks (stages 8k_lanes, 8l_look) only have to be there
WANT_SKY = {'battle': 8, 'forest': 64}
BOX = (-7680, -9216, 7680, 6656)
TINT, BLEND = 'VertexPaintTintColor:0', 'VertexPaintBlendParams:0'


def die(t): sys.exit('patch_ground: %s: nothing written' % t)
def edges(q):
    """the face-vertices that a face uses, and their vertex"""
    h = np.nonzero(np.asarray(q['ef']) >= 0)[0]; return q['evd'][h], q['v'][h]


def main():
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0]); ap.add_argument('--in', dest='inp', required=True); ap.add_argument('--out', required=True); ap.add_argument('--targets'); ap.add_argument('--report'); ap.add_argument('--sky', action='store_true'); ap.add_argument('--no-guard', action='store_true', help='accepted for the chain')
    a = ap.parse_args(); t0 = time.time(); outp = os.path.abspath(a.out); inp = os.path.abspath(a.inp)
    if os.path.normcase(outp) == os.path.normcase(inp) or not os.path.normcase(outp).startswith(os.path.normcase(OUT) + os.sep): die('--out must be under %s and not the input' % OUT)
    m = Vmap(inp); C = collections.Counter(); grp = ('tw_sky',) if a.sky else ('tw_gen', 'tw_mud'); ground, bank, water, tri, sheets = [], [], [], [], []
    for n in m.of(b'CMapMesh'):
        q = m.mesh(n); ms = set(q['mats']) if q else set()
        if not ms & {BATTLE, FOREST, BANK, WATER, NFOREST, NWATER}: continue
        if ms & {NFOREST, NWATER}: die('the stage has already run on this map')
        if WATER in ms:
            top = q['P'][:, 2].max()
            if q['vg'] in ('tw_user', ''): C["skink52's ponds"] += 1; water.append(q)
            elif top < -190: C['gallery water, left'] += 1; continue
            elif q['vg'] != 'tw_gen' or ms - {WATER, 'materials/tools/toolsnodraw.vmat'}: die('water mesh %d in group %r with %s' % (n, q['vg'], ms))
            else: C['ponds and pools'] += 1; water.append(q)
            T, _, f = m.tris(q); k = q['fd']['materialindex:0'][q['fdi'][f]] == q['mats'].index(WATER); sheets.append((float(top), q['P'][T[k]])); continue
        if q['vg'] in ('tw_user', ''): C["skink52's ground, left"] += 1; continue
        if q['vg'] not in grp or len(ms) != 1: die('ground mesh %d in group %r with %s' % (n, q['vg'], ms))
        if TINT not in q['fv'] or BLEND not in q['fv']: die('ground mesh %d has no paint' % n)
        if BANK in ms: bank.append(q); C['mud banks'] += 1; continue
        q['forest'] = FOREST in ms; ground.append(q); C['forest' if q['forest'] else 'battle'] += 1
        if not a.sky: tri.append(q['P'][m.tris(q)[0]].astype('f4'))
    want = WANT_SKY if a.sky else WANT; bad = {k: (C[k], v) for k, v in want.items() if C[k] != v}
    if bad or not a.sky and not bank: die('counts (found, expected): %s' % (bad or 'no mud banks'))
    paint = GP.Paint(None if a.sky else np.concatenate(tri), sheets, BOX, flat=a.sky); tri = None; T_ = dict(input=inp, input_bytes=len(m.b), input_crc32='%08x' % (zlib.crc32(m.b) & 0xffffffff), modify={}, remove={}, add=[], prefix=[], root=False); keep, area = [], np.zeros(4)
    def mod(q, why): T_['modify'][str(m.val(q['r'], b'nodeID'))] = dict(i=int(q['n']), fields=['mesh'], why=why)
    for q in ground:
        d, v = edges(q); t, b = q['fv'][TINT], q['fv'][BLEND]; tn, bx, wet, _ = paint(q['P'][v], t[d].astype(float), b[d, 0].astype(float), np.full(len(d), q['forest'])); t2, b2 = t.copy(), b.copy(); keep.append((q['P'][v].astype('f4'), (tn / np.maximum(t[d][:, :3], .05)).astype('f4'), wet.astype('f4')))
        t2[d, :3] = tn; b2[d, 0] = bx; b2[d, 2] = wet; m.put(t, t2); m.put(b, b2); C['corners painted'] += len(d)
        if not a.sky:
            I, _, _ = m.tris(q); w_ = np.zeros(len(q['P'])); w_[v] = wet; P = q['P'][I]; e, f = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]; ar = np.abs(e[:, 0] * f[:, 1] - e[:, 1] * f[:, 0]) / 2; c = P.mean(1); k = (np.abs(c[:, 0]) < 1450) & (np.abs(c[:, 1]) < 1500) & (c[:, 2] > -190); area += np.histogram(w_[I].mean(1)[k], [-1, .1, .5, .8, 2], weights=ar[k])[0]
        if q['forest']: m.strings(q['a'], b'materials', [NFOREST.encode()])
        mod(q, 'paint by height and slope')
    if bank:
        from scipy.spatial import cKDTree
        P, R, W = (np.concatenate([k[i] for k in keep]) for i in range(3)); tree = cKDTree(P); keep = None
        for q in bank:
            d, v = edges(q); j = tree.query(q['P'][v])[1]; t, b = q['fv'][TINT], q['fv'][BLEND]; t2, b2 = t.copy(), b.copy(); t2[d, :3] = np.clip(t[d, :3] * R[j], 0, 1); b2[d, 2] = np.clip(W[j] + (b[d, 2] - .35) * .25, 0, .6); m.put(t, t2); m.put(b, b2); mod(q, 'mud bank: colour of the floor beside it, less gloss')
    for q in water: m.strings(q['a'], b'materials', [(NWATER if x == WATER else x).encode() for x in q['mats']]); mod(q, 'crater water that mirrors this map\'s sky')
    ref = m.val(m.prefix, b'map_asset_references')
    if ref is None: die('no map_asset_references')
    new = [x.encode() for x in ((NFOREST,) if a.sky else (NFOREST, NWATER)) if x.encode() not in ref]
    if new: m.strings(m.prefix, b'map_asset_references', ref + new); T_['prefix'] = ['map_asset_references']
    os.makedirs(os.path.dirname(outp), exist_ok=True); n = m.save(outp)
    if not m.same(inp, outp): os.remove(outp); die('bytes outside the paint changed')
    base = os.path.splitext(outp)[0]; T_['output'] = outp; rep = dict(tool='tools/patch_ground.py', counts=dict(C), no_mans_land_share=dict(zip(('dry', 'damp', 'wet', 'puddle'), (area / max(area.sum(), 1)).round(3).tolist())), seconds=round(time.time() - t0))
    json.dump(T_, open(a.targets or base + '.targets.json', 'w'), indent=1); json.dump(rep, open(a.report or base + '.report.json', 'w'), indent=1)
    print('patched map: %s (%d bytes); %s; no man\'s land %s; every byte outside the paint and %d material lists is the input\'s; %.0f s' % (outp, n, dict(C), rep['no_mans_land_share'], sum(e[2] is not None for e in m.edits), time.time() - t0))


if __name__ == '__main__': main()
