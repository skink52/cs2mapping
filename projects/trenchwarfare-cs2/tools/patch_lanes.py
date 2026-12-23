"""Firing lanes (23 Dec 2026): men on the two fire steps could not see each other in CS2; tank wrecks, stumps and trunks stood in the way, not the mist. One guarded delta patch (chain stage 8k_lanes, before the mud banks).
usage: python tools/patch_lanes.py --in V --out V [--targets T] [--report R]
  LANES: 14 generated things, each kept: the four Mark IV wrecks bogged into shell holes (their smoke goes with them), stumps and knife rests sunk below the eye line (z 36), four trunks moved up to 240 u.
  Planned and ray-tested with out/ov_warfare/sight/lanes_plan.py: 62 -> 220 of 576 eye-to-head lines clear, at least 4 from every place. Never touches what is skink52's (look_lib.Owner). AI-generated (Claude) for skink52."""
import json, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import patch_seams as PS, look_lib as L      # noqa: E402
LANES = json.loads('''[
["models/tw/wreck_tank/wreck_tank.vmdl", [-380.0, 286.6666564941406, -8.978302955627441], [-380.0, 766.67, -75.4], [-1.15, 4.0, 12.0]],
["models/tw/wreck_tank/wreck_tank.vmdl", [784.0, 497.3333435058594, -32.82312774658203], [624.0, 737.33, -66.6], [-3.3, 287.0, 8.5]],
["models/tw/wreck_tank/wreck_tank.vmdl", [520.0, -573.3333129882812, -17.023563385009766], [280.0, -893.33, -89.78], [-12.0, 205.0, 12.0]],
["models/tw/wreck_tank/wreck_tank.vmdl", [-968.0, -735.3333129882812, -65.16726684570312], [-448.0, -775.33, -84.18], [-0.61, 255.0, -4.49]],
["models/tw/cheval/cheval.vmdl", [-290.6890869140625, -256.2354431152344, 11.35615062713623], [-290.69, -176.24, -12.62], [-1.9, 76.48, -4.61]],
["models/tw/tree_shattered_a/tree_shattered_a.vmdl", [-86.13774108886719, -21.526939392089844, -11.925616264343262], [-1.28, -106.38, -38.03], [2.5, 330.74, 1.99]],
["models/tw/stump_a/stump_a.vmdl", [365.4032287597656, -219.2732391357422, -7.666933536529541], [365.4, -219.27, -40.02], [-3.99, 96.99, 0.1]],
["models/tw/cheval/cheval.vmdl", [844.5949096679688, 248.6013946533203, 6.301050662994385], [844.59, 248.6, -17.96], [2.67, 323.42, -1.75]],
["models/tw/stump_a/stump_a.vmdl", [430.654296875, 283.0384521484375, 4.8447136878967285], [473.08, 240.61, -25.08], [-5.93, 2.27, 1.56]],
["models/tw/tree_shattered_c/tree_shattered_c.vmdl", [683.1729125976562, 112.21236419677734, -1.6894463300704956], [824.59, -29.21, -11.12], [3.75, 4.74, -4.92]],
["models/tw/cheval/cheval.vmdl", [767.0801391601562, -0.8096932172775269, -4.204488277435303], [767.08, -0.81, -30.74], [18.8, 124.16, -4.65]],
["models/tw/tree_shattered_b/tree_shattered_b.vmdl", [318.6634216308594, -33.27103042602539, -12.65733528137207], [395.2, 151.5, -34.21], [5.02, 113.31, 3.02]],
["models/tw/stump_a/stump_a.vmdl", [-1269.7510986328125, -14.71665096282959, -11.22083854675293], [-1269.75, -14.72, -44.86], [-4.05, 144.25, 1.6]],
["models/tw/tree_shattered_a/tree_shattered_a.vmdl", [-904.0037231445312, 68.6459732055664, 0.28642207384109497], [-812.16, 290.38, -49.13], [-6.62, 115.38, -4.16]]
]''')


def main():
    a = L.args(__doc__); K = L.Patch(a, 'patch_lanes', PS.V, PS.dmx, PS.safepath); m = K.m; own = L.Owner(); P = L.prop_rows(m); done = []; smoke = 0
    fx = [(e, [float(v) for v in m.origin(e)]) for e in m.entities() if m.cls(e) == 'info_particle_system' and 'smoke' in (m.P(e, 'effect_name', '') or '')]
    for model, at, to, ang in LANES:
        q = [p for p in P if p['model'] == model and math.dist(p['o'], at) < 2]
        if len(q) != 1 or own.users(q[0]['model'], q[0]['vg'], q[0]['o']): sys.exit('patch_lanes: TARGET MISMATCH, nothing written: %s at %s (%d found)' % (model, at, len(q)))
        K.place(q[0]['e'], to, ang, 'firing lanes'); done.append(model)
        if 'wreck_tank' in model:
            for e, o in fx:
                if math.dist(o[:2], at[:2]) < 100 and o[2] > at[2] + 40: K.place(e, [o[i] + to[i] - at[i] for i in range(3)], None, 'smoke of the wreck'); smoke += 1
    K.rep.update(moved=len(done), smoke=smoke); K.save('firing lanes: %d things, %d smokes' % (len(done), smoke))


if __name__ == '__main__': main()
