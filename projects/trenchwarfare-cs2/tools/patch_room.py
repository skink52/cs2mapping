"""The briefing room as a crowded headquarters dugout (23 Dec 2026), as one guarded delta patch: chain stage 8r_room, after 8t_kit, before 9_user (skink52 can move or delete the props in Hammer and the capture finds them).
usage: python tools/patch_room.py --in V --out V [--targets T] [--report R]
  The plan is room_plan.py. Added, in vis group tw_room (the lamps: tw_gen), nothing solid: one mesh per material (timber, poles, cloth; no physics, no shadow), props with the fog-free "room" skin, six small warm lamps without shadow. The board's material is unlit, so its mesh takes no light map.
  Old props that a better model exists for (room_plan.SWAP: benches, drums, reels, sacks, stretchers, plotting tables, the two empty arms racks) keep their entity and take the new model; what skink52 moved or added is left alone.
  The big board is drawn anew, facing the room: the old one's only drawn face looks at the wall behind it, which is why no picture from CS2 shows it.
  Changed: the two rear lamps go from y -250, 184 up, to y -396, 106 up (CS2 shows a face that no lamp reaches black: the "gap" between beam and ceiling, and the undersides of the new timber), ten generated lanterns come down under the low side roofs, the boards of
  walls, ceiling and frame are drawn at half the size (boards up to 40 u wide, joints as wide as a hand).
Stops and writes nothing when: the kit is not in, the room is done already, a lamp or lantern is not where the plan expects it, a model has no "room" skin, a new thing stands in a spawn, in a lane or in another prop, or hides more of the board.
Never touches what is skink52's (look_lib.Owner). AI-generated (Claude) for skink52."""
import collections, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import patch_seams as PS, look_lib as L, patch_look as PK, look_room as RM, room_plan as R, check_room as CR      # noqa: E402
VG = 'tw_room'; V, dmx = PS.V, PS.dmx


def vg(m, e): return (m.g(e, b'customVisGroup', b'') or b'').decode()
def mats(m, n): md = m.g(n, b'meshData'); return [x.decode().lower() for x in m.g(md, b'materials') or []] if md is not None and md >= 0 else []


def half_boards(m, n):
    """twice as many boards on every face of a room mesh but the floor; returns the faces done"""
    md = m.g(n, b'meshData'); ev, nx, fe, dv, vd = (m.g(md, k) for k in (b'edgeVertexIndices', b'edgeNextIndices', b'faceEdgeIndices', b'edgeVertexDataIndices', b'vertexDataIndices')); c = 0
    pos = np.array(PS.sdata(m, PS.streams(m, m.g(md, b'vertexData'))['position:0'])[2], float) + np.array(m.g(n, b'origin', [0, 0, 0]), float); uv = PS.sdata(m, PS.streams(m, m.g(md, b'faceVertexData'))['texcoord:0'])[2]
    for h0 in fe:
        lp = [h0]; h = nx[h0]
        while h != h0: lp.append(h); h = nx[h]
        if pos[[vd[ev[h]] for h in lp]][:, 2].max() < R.Z + 1: continue
        c += 1
        for h in lp: uv[dv[h]] = [2 * float(v) for v in uv[dv[h]]]
    return c


def main():
    a = L.args(__doc__); K = L.Patch(a, 'patch_room', V, dmx, PS.safepath); m, C, own = K.m, collections.Counter(), L.Owner(); stop = lambda t: sys.exit('patch_room: %s: nothing written' % t)
    room = [n for n, _ in m.walk() if m.type(n) == b'CMapMesh' and vg(m, n) == VG]; shell = [n for n, _ in m.walk() if m.type(n) == b'CMapMesh' and vg(m, n) == 'tw_gen' and RM.DARK in mats(m, n)]
    if len(room) != 1 or len(shell) != 1: stop('TARGET MISMATCH: %d meshes in tw_room and %d room shells (want 1 and 1; more: the room is done already, none: run 8l_look first)' % (len(room), len(shell)))
    if not any(vg(m, e) == 'tw_kit' for e in m.entities()): stop('the trench kit (stage 8t_kit) is not in this map')
    # ---- the plan against the room as it is, skink52's own edits played on
    B = R.build(); new = [dict(model=mo, o=[o[0], o[1], o[2] + R.Z], a=[0.0, yaw, 0.0], s=[1, 1, 1]) for mo, o, yaw in R.props()]
    for mo in sorted({p['model'] for p in new}):
        f = L.find(mo)
        if not f or 'name = "room"' not in open(f, encoding='utf-8', errors='ignore').read(): stop('%s has no "room" skin (tools/build_step28.py, tools/build_step32.py)' % mo)
    CR.own_bounds(m); old, swaps = [], []
    for p in L.user_rows(L.prop_rows(m)):
        if not CR.inside(p['o']): continue
        q = CR.swap(p) if p['vg'] in (VG, 'tw_kit') and not own.users(p['model'], p['vg'], p['o']) else None
        if q: swaps.append(q)
        old.append(q or p)
    for q in swaps:
        f = L.find(q['model'])
        if not f or 'name = "room"' not in open(f, encoding='utf-8', errors='ignore').read(): stop('%s has no "room" skin (tools/build_room.py --stage)' % q['model'])
    for p in old: k = CR.key(p['o']); p['o'] = [*R.LANTERNS[k][:2], R.LANTERNS[k][2] + R.Z] if p['model'].endswith('/tl_lantern.vmdl') and k in R.LANTERNS else p['o']
    # what stood on the two rear plotting tables goes down with their tops: the better table is 10.7 lower (review of 24 Dec 2026: telephone and lantern hung in the air)
    rear = [q['o'] for q in swaps if q['model'].endswith('/tk_map_table.vmdl')]; TOP = R.Z + 41.2
    on_table = lambda o: any(abs(o[0] - t[0]) < 40 and abs(o[1] - t[1]) < 40 for t in rear) and -1.5 < o[2] - TOP < 11.5
    for p in old:
        if on_table(p['o']) and not own.users(p['model'], p['vg'], p['o']): p['o'] = [p['o'][0], p['o'][1], p['o'][2] - 10.7]
    bad = CR.faults(B, new, old, CR.spawns(m))
    if bad: stop('%d faults in the plan:\n  %s\n' % (len(bad), '\n  '.join(bad[:20])))
    # ---- the old board: is its picture really turned to the wall?
    bo = [n for n, _ in m.walk() if m.type(n) == b'CMapMesh' and vg(m, n) == 'tw_gen' and R.BOARD in mats(m, n)]
    if len(bo) != 1: stop('TARGET MISMATCH: %d boards (want 1)' % len(bo))
    md = m.g(bo[0], b'meshData'); T, M, _ = L.mesh_tris(m, bo[0]); k = np.array([x == R.BOARD for x in M]); no = np.cross(T[k][:, 1] - T[k][:, 0], T[k][:, 2] - T[k][:, 0]); C['old board faces, turned to the wall'] = int((no[:, 1] > 0).sum())
    sh = L.mesh_tris(m, shell[0])[0]; ns = np.cross(sh[:, 1] - sh[:, 0], sh[:, 2] - sh[:, 0]); fl = sh[..., 2].max(1) < R.Z + 1
    if not (ns[fl][:, 2] > 0).all(): stop('the room shell is not wound as expected, so the board cannot be judged')
    if not (no[:, 1] > 0).all(): stop('the old board faces the room (mended in make_map.py?): take the new one out of room_plan.py')
    # ---- lamps and lanterns
    for e in list(m.entities()):
        o = [float(v) for v in m.origin(e)]; k = CR.key(o)
        if not CR.inside(o): continue
        if on_table(o) and m.cls(e) in ('light_omni2', 'prop_static') and not own.users(m.P(e, 'model', '') or '', vg(m, e), o): K.place(e, [o[0], o[1], o[2] - 10.7], None, 'down onto the lower table'); C['set down on the rear tables'] += 1; continue
        if m.cls(e) == 'light_omni2' and vg(m, e) == 'tw_gen' and k in R.LAMPS_FROM_TO: t = R.LAMPS_FROM_TO[k]; K.place(e, [*t[:2], t[2] + R.Z], None, 'rear lamp behind the first beam'); C['lamps moved'] += 1
        elif m.cls(e) == 'prop_static' and vg(m, e) == VG and (m.P(e, 'model', '') or '').endswith('/tl_lantern.vmdl') and k in R.LANTERNS and not own.users(m.P(e, 'model', ''), VG, o): t = R.LANTERNS[k]; K.place(e, [*t[:2], t[2] + R.Z], None, 'under the low side roof'); C['lanterns moved'] += 1
    if C['set down on the rear tables'] != 6: stop('TARGET MISMATCH: %d things on the rear tables (want 2 telephones, 2 lanterns, 2 lamps)' % C['set down on the rear tables'])
    if (C['lamps moved'], C['lanterns moved']) != (2, 10): stop('TARGET MISMATCH: %s (want 2 lamps and 10 lanterns)' % dict(C))
    for n in room + shell: C['board faces'] += half_boards(m, n); K.mod(n, ['mesh'], 'boards at half the size')
    # ---- new meshes, props, lamps
    src = next(e for e in range(len(m.E)) if m.E[e]['type'] == b'CMapMesh' and vg(m, e) == 'tw_gen' and L.GMAT in mats(m, e))
    for mat, f in sorted(B.f.items()):
        P, U, F, _ = R.weld(f); P = [(x, y, z + R.Z) for x, y, z in P]; n = len(P)
        e, md = PS.clone_mesh_node(m, src, K.nid); PK.write(m, md, P, F, U, [1.0] * n, [0.0] * n, [0.0] * n, mat, False)
        for k, t, v in ((b'customVisGroup', dmx.T_STR, VG.encode()), (b'disableShadows', dmx.T_INT, 1), (b'physicsType', dmx.T_STR, b'none'), (b'bakelighting', dmx.T_BOOL, mat != R.BOARD), (b'smoothingAngle', dmx.T_FLOAT, 60.0), (b'renderToCubemaps', dmx.T_BOOL, False)): PK.setn(m, e, k, t, v)
        K.T['add'].append(dict(type='CMapMesh', why='briefing room, %s' % mat.split('/')[-1])); K.assets.add(mat); C['meshes'] += 1; C['quads'] += len(F)
    for q in swaps:      # better models in the places of old ones
        why = 'better model'; K.key(q['e'], 'model', q['model'], why); K.key(q['e'], 'skin', 'room', why); K.key(q['e'], 'rendercolor', L.tint(q['model'], [q['o'][0], q['o'][1], 0]) or '255 255 255', why); K.write_place(q['e'], q, why)
        dmx.set_(m.E[q['e']], b'scales', dmx.T_V3, [float(v) for v in q['s']]); K.mod(q['e'], ['scales'], why); K.assets.add(q['model']); C['old props with a better model'] += 1
    for p in new: K.prop(p['model'], p['o'], p['a'], VG, 'briefing room', rendercolor=L.tint(p['model'], [p['o'][0], p['o'][1], 0]) or '255 255 255', skin='room'); C['props'] += 1
    for x, y, z, kv, why in [(*q, 112, R.SIDE_LAMP, 'side room lamp') for q in R.SIDE_LAMPS] + [(*q, 236, R.LOFT_LAMP, 'lamp over the loft') for q in R.LOFT_LAMPS]:
        e = m.new_entity('light_omni2', [float(x), float(y), float(R.Z + z)], dict(brightness_units='1', brightness='1', directlight='3', castshadows='0', colormode='0', enabled='1', bouncescale='1.0', shape='0', **kv), angles=[90.0, 0.0, 0.0])
        dmx.set_(m.E[e], b'customVisGroup', dmx.T_STR, b'tw_gen'); K.T['add'].append({'type': 'CMapEntity', 'class': 'light_omni2', 'why': why}); C['new lamps'] += 1
    K.rep.update(counts=C, triangles=2 * C['quads']); K.save('briefing room: ' + ', '.join('%d %s' % (v, k) for k, v in C.items()))


if __name__ == '__main__': main()
