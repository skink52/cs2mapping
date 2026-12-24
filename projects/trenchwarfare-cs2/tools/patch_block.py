"""Chain stage 9w_block, the last one, after 9v_planes: it takes the colour of the finished ground (24 Dec 2026): the closed south ends of the two fire trenches, and the two mine notices beside the new communication trenches.
usage: python tools/patch_block.py --in V --out V [--targets T] [--report R]          needs the models of tools/build_block.py (out/addon or a folder in TW_ROOTS)
 1 skink52, 24 Dec: "not significant enough; the sandbags are too low, it looks like you should just be able to jump over them". Between |x| 1572 and 1684 at y -1003 the three low courses go; in their place a bay that fell
   in and was stopped up: bags from the trench floor to over a man's head (CT six courses, T five, burst at one corner with sheet iron and earth in the gap), broken props and boards, the earth of the fall behind
   (one mesh in the ground's material, vis group tw_mud, not solid), knife rest and wire on top, a notice. The player clip of the old end stays as it is (y -996..-992 to 110 over the ground); nothing here is in front of it.
 2 sign_sap_gb / sign_sap_de stood where the southern communication trench now opens into the support trench: each goes to the wall stub south of the mouth, facing the trench. sign_sap_de is one of skink52's moved objects; it
   keeps its purpose (the way to the mine) and is the only one of theirs touched.
AI-generated (Claude) for skink52."""
import math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np                           # noqa: E402
import patch_seams as PS, look_lib as L, layout as LY      # noqa: E402
import patch_look as LK                      # noqa: E402
from look_mud import vert, noise, orient     # noqa: E402
TW = lambda n: 'models/tw/%s/%s.vmdl' % (n, n)
BAGS = ('226 213 190', '217 206 186', '222 206 180', '209 199 178')      # the courses of one wall: one batch of bags, not a stripe each
FACE, X0, X1 = -1004.0, 1572.0, 1684.0       # the face of the lowest course; the trench is as wide as fire trench and fire step together
OLD = {TW('sandbag_wall_a'): 6, TW('cheval'): 1, TW('wire_coil'): 1, TW('tl_planks'): 1, TW('tl_bagpile'): 1}


def earth(G, s, f, gap):
    """the fall behind and between the bags: grid over the trench and its lips; f = trench floor; gap = (x0, x1, height) where the bags are burst and the earth comes through, or None. -> vertices, quads"""
    xs = np.arange(X0 - 44, X1 + 44.1, 8.0); ys = np.r_[-998.0, -1002.0, -1007.0, -1013.0, -1020.0, -1028.0, np.arange(-1036, -1206, -10.0)]; V, H = [], []
    for j, y in enumerate(ys):
        for x in xs:
            n1, n2 = noise(x * .9 + y * .35 + 900 * (s > 0), 31, 34) - .5, noise(y * .8 - x * .3, 47 + s, 22) - .5; mid = (X0 + X1) / 2; side = 1 - np.clip((abs(x - mid) - 50) / 44, 0, 1) ** 1.4
            toe = np.interp(y, (-1014, -1004, -998), (15, 9, -2)) * (.55 + .9 * noise(x, 71 + s, 26))
            fall = np.interp(y, (-1205, -1180, -1130, -1085, -1050, -1034, -1022, -1014), (-3, 1, 22, 58, 86, 84, 40, 14)) + 11 * n1 + 6 * n2
            h = max(toe, fall) if y > -1016 else fall
            if gap:                                                      # through the burst corner: a slope a man could not climb, out to the foot of the bags
                k = np.clip(min(x - gap[0] + 6, gap[1] + 10 - x) / 14, 0, 1); q = np.interp(y, (-1205, -1180, -1130, -1085, -1050, -1034, -1024, -1015, -1007, -1001, -998), (-3, 1, 22, 58, 86, 88, 80, gap[2] - 4, 34, 12, -2)) + 5 * n1; h = max(h, h * (1 - k) + q * k)
            z = f + h * (side if h > 0 else 1) - 14 * (1 - side) * (y < -1016); g = G['z'](s * x, y)
            if y == ys[0] or y == ys[-1]: z = min(z, g - 1.5)
            V.append(vert(G, s * x, y, z, .80 + .22 * noise(x + y, 5, 18), .55 if h > 30 else .85, 0, -1, .8 * max(0.0, z - f if y > -1040 else 0)))
            H.append(z - g)
    nx = len(xs); F = [(j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i) for j in range(len(ys) - 1) for i in range(nx - 1) if max(H[k] for k in (j * nx + i, j * nx + i + 1, (j + 1) * nx + i + 1, (j + 1) * nx + i)) > -.5]
    use = sorted({i for q in F for i in q}); k = {v: i for i, v in enumerate(use)}; V = [V[i] for i in use]; return V, orient(V, [tuple(k[i] for i in q) for q in F])


def main():
    a = L.args(__doc__); K = L.Patch(a, 'patch_block', PS.V, PS.dmx, PS.safepath); m, d, own = K.m, PS.dmx, L.Owner(); stop = lambda t: sys.exit('patch_block: %s: nothing written' % t)
    need = [TW(n) for n in ('block_timber_gb', 'block_timber_de', 'sign_blocked_gb', 'sign_blocked_de')]; miss = [n for n in need if not L.find(n)]
    if miss: stop('missing %s: run tools/build_block.py --stage first' % miss)
    rows = L.prop_rows(m); G = L.ground(m); K.rep['ends'] = []; R = np.random.RandomState(2417)
    if any(r['model'] in need for r in rows): stop('the block is already in this map')
    for s in (1, -1):
        old = [r for r in rows if r['model'] in OLD and X0 - 12 < r['o'][0] * s < X1 + 12 and -1135 < r['o'][1] < -1000 and r['o'][2] < -20]
        n = {k: sum(r['model'] == k for r in old) for k in OLD}
        if n != OLD: stop('the old block on side %d: %s, expected %s' % (s, n, OLD))
        if any(own.users(r['model'], r['vg'], r['o']) for r in old): stop('something of skink52\'s stands in the old block')
        for r in old: K.remove(r['e'], 'the low block at the south end')
        f = float(LY.ground_low(np.array([s * 1628.0]), np.array([FACE - 4]))[0]) - LY.DEPTH; brit = s > 0; tris = 0
        def put(n, x, y, z, yaw, why='the closed end', pitch=0.0, roll=0.0, sc=(1, 1, 1), solid='0', shadow=True, vg='tw_gen'):
            o = (s * x, y, f + z); K.prop(TW(n), o, (pitch, yaw, roll), vg, why, scale=sc, solid=solid, disableshadows='0' if shadow else '1', rendercolor=(BAGS[int(4 * L.h01('bag', L.key(o)))] if 'bag' in n else '201 181 155' if 'timber' in n else L.tint(TW(n), o)) or '255 255 255')
        # bags: local +y points away from the player (yaw 180); each course sits 1.6 u further back, joints broken; the ends run into the walls
        for k in range(6 if brit else 5):
            y = FACE - 5.0 - 1.6 * k; z = 16.2 * k - .5; j = 9.0 * (k % 2) - 4
            for i in (0, 1):
                x = (1601.0, 1657.0)[i] + j
                if not brit and ((k >= 3 and i == 1) or (k == 4 and i == 0)): continue              # T: burst at the rear corner, the top course thrown down
                put('sandbag_wall_' + 'abc'[(k + 2 * i + (s < 0)) % 3], x, y, z, 180.0 + R.uniform(-2.2, 2.2), roll=R.uniform(-1.2, 1.2), sc=(.88, 1, 1), solid='6')
        if brit: put('sandbag_low', 1624, FACE - 17, 95.5, 184, roll=-3, sc=(.9, 1, 1), solid='6')
        else:
            put('sandbag_wall_b', 1598, FACE - 14, 64.6, 176, roll=4, sc=(.86, 1, 1), solid='6'); put('sandbag_low', 1652, FACE - 20, 84, 201, roll=-9, sc=(.7, 1, 1), solid='6')
            put('tl_bagpile', 1664, FACE - 13, 47, 160, pitch=14)
            put('revet_iron', 1646, FACE - 8, 24, 180, pitch=17, roll=13, sc=(.78, 1, .74)); put('revet_planks_broken', 1606, FACE - 40, 46, 180, pitch=-12, roll=-21, sc=(.9, 1, .72))
        if brit: put('revet_planks_broken', 1650, FACE - 34, 44, 180, pitch=14, roll=-19, sc=(.9, 1, .76)); put('revet_iron', 1598, FACE - 44, 40, 180, pitch=-24, roll=-16, sc=(.8, 1, .74))
        put('block_timber_gb' if brit else 'block_timber_de', 1628, FACE + 1.0, 0, 180.0 if brit else 180.0)
        # knife rest and wire lie ON the fall (24 Dec 2026, check_float: they hung 10 to 38 u over it)
        V, F = earth(G, s, f, None if brit else (1640, 1690, 60)); A = np.array(V)
        Z = L.Zs(np.array([[A[q[0], :3], A[q[i], :3], A[q[i + 1], :3]] for q in F for i in range(1, len(q) - 1)])); top = dict(z=lambda x, y: max([G['z'](x, y)] + [float(v) for v in Z.at(x, y)[0]]))
        def lay(n, x, y, yaw, sc, shadow=True, sink=10.0): q = L.seat(top, dict(model=TW(n), o=[s * x, y, 0.0], a=[0.0, float(yaw), 0.0], s=np.array(sc, float)), sink=sink, lean=24.0); put(n, x, y, q['o'][2] - f, yaw, pitch=q['a'][0], roll=q['a'][2], sc=sc, shadow=shadow)
        lay('cheval', 1630, FACE - 52, 4 if brit else -7, (1.12, 1, 1)); lay('wire_coil', 1634, FACE - 84, -6, (.9, 1, 1), shadow=False)
        if brit: put('wire_coil', 1626, FACE - 26, 93, 3, roll=-3, sc=(.9, 1, .8), shadow=False)
        else: lay('wire_coil', 1626, FACE - 40, -5, (.9, 1, .8), shadow=False)
        put('sign_blocked_gb' if brit else 'sign_blocked_de', 1651 if brit else 1596, FACE + 6.2, 0.0, 180.0 + (3 if brit else -4), roll=2.0 if brit else -3.0, why='notice at the closed end')
        src = next(e for e in range(len(m.E)) if m.E[e]['type'] == b'CMapMesh' and (m.g(e, b'customVisGroup') or b'') == b'tw_gen' and L.GMAT in [x.decode().lower() for x in m.g(m.g(e, b'meshData'), b'materials') or []])
        e, md = PS.clone_mesh_node(m, src, K.nid); LK.write(m, md, A[:, :3], F, A[:, 6:8], A[:, 3], A[:, 5], A[:, 4], L.MUD, False)
        for k, t, v in ((b'customVisGroup', d.T_STR, b'tw_mud'), (b'disableShadows', d.T_INT, 1), (b'physicsType', d.T_STR, b'none'), (b'bakelighting', d.T_BOOL, True), (b'smoothingAngle', d.T_FLOAT, 60.0), (b'renderToCubemaps', d.T_BOOL, False)): LK.setn(m, e, k, t, v)
        K.T['add'].append(dict(type='CMapMesh', why='the earth of the closed end')); K.assets.add(L.MUD); K.rep['ends'].append(dict(side='ct' if brit else 't', floor=round(f, 1), quads=len(F), top_over_floor=round(float(A[:, 2].max()) - f, 1)))
        # the mine notice: out of the mouth of the southern communication trench
        r = [q for q in rows if q['model'] in (TW('sign_sap_gb'), TW('sign_sap_de')) and q['o'][0] * s > 0 and -900 < q['o'][1] < -780]
        if len(r) != 1: stop('%d mine notices on side %d, expected 1' % (len(r), s))
        r = r[0]; y = -863.0; x = s * 2127.0; g = float(LY.ground_low(np.array([x]), np.array([y]))[0]) - LY.DEPTH
        K.place(r['e'], (x, y, g), (0.0, 90.0 if brit else -90.0, 0.0), 'the mine notice, to the wall beside the new mouth'); K.key(r['e'], 'solid', '0', 'beside the way into the mine: nobody catches on it'); K.rep['ends'][-1]['notice'] = [r['o'], [x, y, round(g, 1)], 'skink52' if own.users(r['model'], r['vg'], r['o']) else 'generated']
    for q in K.rep['ends']: print('  %s' % q)
    G = None; K.save('two closed ends')


if __name__ == '__main__': sys.exit(main() or 0)
