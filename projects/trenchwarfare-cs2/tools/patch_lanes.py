"""Firing lanes (23 Dec 2026): men on the two fire steps could not see each other in CS2; tank wrecks, stumps and trunks stood in the way, not the mist. One guarded delta patch (chain stage 8k_lanes, before the mud banks).
usage: python tools/patch_lanes.py --in V --out V [--targets T] [--report R]
  LANES: 15 generated things, each kept: the four Mark IV wrecks bogged into shell holes (their smoke goes with them), stumps and knife rests sunk below the eye line (z 36), four trunks moved up to 402 u, one stump 64 u out of the second wreck's side.
  Mud (tools/lane_mud.py): per wreck the earth pushed up along its frames, slumped earth under what hangs over the hole and the two ruts of its way in, one mesh, vis group tw_mud, not solid. The ground itself does not change.
  Planned and ray-tested with out/ov_warfare/sight/lanes_plan.py: 65 / 67 -> 213 / 206 of 576 eye-to-head lines clear (British / German eyes, each man on his own fire step). The first wreck stands 300 u from the planned spot: there a man could
  drop in between its nose and a stump and not get out, and one of skink52's shell bursts (env_explosion) went off inside its hull.
  Two of the trunks stand where check_play's 'sightlines' (a coarse height field, eye to eye) finds no line from a fire step to a mortar crew. That does NOT hide the crews: on the real triangles the top of a standing
  crewman's head is in sight on 27 of 200 lines (10 before the wrecks went down; 27 or 28 wherever these two trunks stand). Only more cover at the pits would change that.
  Never touches what is skink52's (look_lib.Owner), and stops when something of theirs stands where a thing would go. AI-generated (Claude) for skink52."""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np                           # noqa: E402
import patch_seams as PS, look_lib as L, lane_mud as LM      # noqa: E402
WRECK = 'models/tw/wreck_tank/wreck_tank.vmdl'
RUTS = [((-530, 286), 180.0), ((554, -427), 77.8), ((612, 447), 187.7), ((-1078, -638), 105.0)]      # where the ruts patch_terrain cut start, and which way they lead
LANES = json.loads('''[
["models/tw/wreck_tank/wreck_tank.vmdl", [-380.0, 286.6666564941406, -8.978302955627441], [-80.0, 786.67, -55.8], [-4.5, 34.0, -10.1]],
["models/tw/wreck_tank/wreck_tank.vmdl", [784.0, 497.3333435058594, -32.82312774658203], [624.0, 737.33, -66.6], [-3.3, 287.0, 8.5]],
["models/tw/wreck_tank/wreck_tank.vmdl", [520.0, -573.3333129882812, -17.023563385009766], [280.0, -893.33, -89.78], [-12.0, 205.0, 12.0]],
["models/tw/wreck_tank/wreck_tank.vmdl", [-968.0, -735.3333129882812, -65.16726684570312], [-448.0, -775.33, -84.18], [-0.61, 255.0, -4.49]],
["models/tw/cheval/cheval.vmdl", [-290.6890869140625, -256.2354431152344, 11.35615062713623], [-290.69, -176.24, -12.62], [-1.9, 76.48, -4.61]],
["models/tw/tree_shattered_a/tree_shattered_a.vmdl", [-86.13774108886719, -21.526939392089844, -11.925616264343262], [-322.6, -346.6, -16.6], [2.5, 330.74, 1.99]],
["models/tw/stump_a/stump_a.vmdl", [365.4032287597656, -219.2732391357422, -7.666933536529541], [365.4, -219.27, -40.02], [-3.99, 96.99, 0.1]],
["models/tw/cheval/cheval.vmdl", [844.5949096679688, 248.6013946533203, 6.301050662994385], [844.59, 248.6, -17.96], [2.67, 323.42, -1.75]],
["models/tw/stump_a/stump_a.vmdl", [430.654296875, 283.0384521484375, 4.8447136878967285], [473.08, 240.61, -25.08], [-5.93, 2.27, 1.56]],
["models/tw/tree_shattered_c/tree_shattered_c.vmdl", [683.1729125976562, 112.21236419677734, -1.6894463300704956], [824.59, -29.21, -11.12], [3.75, 4.74, -4.92]],
["models/tw/cheval/cheval.vmdl", [767.0801391601562, -0.8096932172775269, -4.204488277435303], [767.08, -0.81, -30.74], [18.8, 124.16, -4.65]],
["models/tw/tree_shattered_b/tree_shattered_b.vmdl", [318.6634216308594, -33.27103042602539, -12.65733528137207], [395.2, 151.5, -34.21], [5.02, 113.31, 3.02]],
["models/tw/stump_a/stump_a.vmdl", [-1269.7510986328125, -14.71665096282959, -11.22083854675293], [-1269.75, -14.72, -44.86], [-4.05, 144.25, 1.6]],
["models/tw/stump_b/stump_b.vmdl", [516.4894409179688, 694.4320068359375, -43.69154357910156], [456.35, 716.32, -37.85], [-5.22, 171.7, -0.76]],
["models/tw/tree_shattered_a/tree_shattered_a.vmdl", [-904.0037231445312, 68.6459732055664, 0.28642207384109497], [-781.9, 162.0, -15.4], [-6.62, 115.38, -4.16]]
]''')



def water(m):
    """is there a water sheet over the ground at (x, y)?"""
    A = []
    for n, _ in m.walk():
        if m.type(n) != b'CMapMesh': continue
        r = L.mesh_tris(m, n)
        if r is None: continue
        k = np.array(['water' in x for x in r[1]])
        if k.any(): t = np.asarray(r[0], float)[k]; c = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); A.append(t[np.abs(c[:, 2]) > .9 * np.linalg.norm(c, axis=1)])
    return L.Zs(np.concatenate(A)) if A else None


def mud(K, wrecks, props):
    """the pushed-up earth and the ruts of each bogged wreck: one mesh each, in the mud material and group of stage 8l_look"""
    import patch_look as LK
    m, d = K.m, PS.dmx; G = L.ground(m); W = water(m); B = LM.blockers([p for p in props if abs(p['o'][0]) < 1700 and abs(p['o'][1]) < 1900 and p['o'][2] > -190 and p['model'] != WRECK]); out = []
    src = next(e for e in range(len(m.E)) if m.E[e]['type'] == b'CMapMesh' and (m.g(e, b'customVisGroup') or b'') == b'tw_gen' and L.GMAT in [x.decode().lower() for x in m.g(m.g(e, b'meshData'), b'materials') or []])      # any ground mesh: the mud is written into a copy
    def wet(x, y): z = W.at(x, y)[0] if W else (); return len(z) > 0 and max(z) > G['z'](x, y) + .5
    for w in wrecks:
        cost, line, how = LM.way(G, w, B, [(q, math.radians(h)) for q, h in RUTS], wet); Q = [LM.bank(G, w), LM.fill(G, w)] + LM.ruts(G, w, line, B, wet); V, F = [], []
        for v, f in Q: o = len(V); V += v; F += [[i + o for i in q] for q in f]
        A = np.array(V); e, md = PS.clone_mesh_node(m, src, K.nid); LK.write(m, md, A[:, :3], F, A[:, 6:8], A[:, 3], A[:, 5], A[:, 4], L.MUD, False)
        for k, t, v in ((b'customVisGroup', d.T_STR, b'tw_mud'), (b'disableShadows', d.T_INT, 1), (b'physicsType', d.T_STR, b'none'), (b'bakelighting', d.T_BOOL, True), (b'smoothingAngle', d.T_FLOAT, 60.0), (b'renderToCubemaps', d.T_BOOL, False)): LK.setn(m, e, k, t, v)
        K.T['add'].append(dict(type='CMapMesh', why='mud and ruts of a bogged wreck')); out.append(dict(at=[round(v) for v in w['o']], quads=len(F), way=how, highest=round(max(v[2] - G['z'](v[0], v[1]) for v in V), 1))); print('  %s' % out[-1])
    K.assets.add(L.MUD); return out


def main():
    a = L.args(__doc__); K = L.Patch(a, 'patch_lanes', PS.V, PS.dmx, PS.safepath); m = K.m; own = L.Owner(); P = L.prop_rows(m); done = []; smoke = 0; after = L.user_rows(P); his = [p for p in after if abs(p['o'][0]) < 1700 and own.users(p['model'], p['vg'], p['o'])]; new = {}
    fx = [(e, [float(v) for v in m.origin(e)]) for e in m.entities() if m.cls(e) == 'info_particle_system' and 'smoke' in (m.P(e, 'effect_name', '') or '')]
    for model, at, to, ang in LANES:
        q = [p for p in P if p['model'] == model and math.dist(p['o'], at) < 2]
        if len(q) != 1 or own.users(q[0]['model'], q[0]['vg'], q[0]['o']): sys.exit('patch_lanes: TARGET MISMATCH, nothing written: %s at %s (%d found)' % (model, at, len(q)))
        r = dict(q[0], o=to, a=ang); bad = [p['model'].split('/')[-1] for p in his if math.dist(p['o'][:2], to[:2]) < 500 and L.hull_gap(r, p) < 1]
        if bad: sys.exit('patch_lanes: %s would stand in what skink52 placed (%s), nothing written' % (model, bad))
        new[q[0]['e']] = r; K.place(q[0]['e'], to, ang, 'firing lanes'); done.append(model)
        if 'wreck_tank' in model:
            for e, o in fx:
                if math.dist(o[:2], at[:2]) < 100 and o[2] > at[2] + 40: K.place(e, [o[i] + to[i] - at[i] for i in range(3)], None, 'smoke of the wreck'); smoke += 1
    if smoke != 4: sys.exit('patch_lanes: %d smokes found at the four wrecks, want 4: nothing written' % smoke)
    after = [new.get(p.get('e'), p) for p in after]; dirt = mud(K, [r for r in new.values() if r['model'] == WRECK], after)
    K.rep.update(moved=len(done), smoke=smoke, mud=dirt); K.save('firing lanes: %d things, %d smokes, mud %d quads in %d meshes' % (len(done), smoke, sum(q['quads'] for q in dirt), len(dirt)))


if __name__ == '__main__': main()
