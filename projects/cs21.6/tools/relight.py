"""Lights for every 1.6 fixture that glows and has none yet, and what they do to each cell of the floor.

Why (27 Dec 2026, skink52: dark indoor areas on nuke and train): convert_map.py made lamps only for world faces with a '~' texture.
Left without any light: textures 1.6's compiler lit from its own list (nuke's skylights 'skkylite', train's 29 emergency lamps
'emerglight') and lamps built as func_wall (35 tubes on nuke). Bomb site A, nuke's roof space and side rooms and most of train's
inside were black. The BSP says what glows: all lit faces of the texture carry one flat lightmap colour with a channel at full.

usage: python -I tools/relight.py <in.vmap> <out.vmap> <map .bsp> <_gen/maps.json> --vpk <compiled map .vpk> [--cells out.json] [--dry]
       adds the lamps (light_omni2 named cs16_relight_<n>, vis group cs16_gen; a second run replaces them), gives the older texture
       lamps their 1.6 colour, removes one that sits inside a wall, and lists the floor cells before (the probes baked in the .vpk)
       and after (calculated). Every other node stays as it is. Needs a lighting build. convert_map.py uses lamps() too.
Calculation: under single lamps of the r15 bakes the probe light from above is GAIN x lumens / (4 pi r^2) (r in units; 100 from
the lamps of train and dust2 at 72 u); BOUNCE adds the walls. Wanted: WHITE x (1.6 lightmap / 255) ^ 2.2.
AI-generated (Claude) for skink52.
"""
import argparse, json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'goldsrc'))
GAIN, BOUNCE, WHITE = 100.0, 1.4, 6.0
# lumens of one lamp, how far it hangs from the glowing face, one lamp every so many units of a panel, range (units)
TUBE = dict(lumens=2900, out=10, every=160, range=420)
LAMPS = {'skkylite': dict(lumens=4500, out=56, every=112, range=1100), 'emerglight': dict(lumens=2600, out=8, every=0, range=700),
         '+0~light6a': dict(lumens=700, out=10, every=0, range=256), '+0~generic86': dict(lumens=580, out=8, every=0, range=420)}      # inferno's wall lanterns: 2,900 baked five times 1.6's light
NOT = ('white', 'black', 'traintop02')      # flat and full for other reasons: map credits outside the map, train roofs in full sun
SKY = {'train': 2.0}                         # light_environment skyintensity: trainyard's sky gave open ground 0.23, half of nuke's 0.46 (1.6 lit train more, 195 to 70)
GLOW = 1.0                                  # self-illumination of the glowing textures' materials
NEAR = 48.0                                 # a fixture with a lamp this near has its light


def glowing(b):
    """{texture: (faces, colour)}: every lit face of the texture has the same flat lightmap colour with a channel at full"""
    T = {}
    for fi in range(len(b.faces)):
        s = b.light_samples(fi)
        if s is None: continue
        a = s[0].reshape(-1, 3).astype(int); t = T.setdefault(b.textures[b.texinfo[b.faces[fi]['texinfo']]['miptex']][0].lower(), [[], a.min(0), a.max(0)])
        t[0].append(fi); t[1] = np.minimum(t[1], a.min(0)); t[2] = np.maximum(t[2], a.max(0))
    return {n: (f, (lo + hi) / 2) for n, (f, lo, hi) in T.items() if hi.max() >= 250 and (hi - lo).max() <= 6 and len(f) >= 5}


def shining(b):
    """textures whose material shines: the glowing ones and 'yellow', the bulb in nuke's ceiling lamps"""
    return (set(glowing(b)) - set(NOT)) | {'yellow'}


def fixtures(b, faces):
    """faces that touch, as (mins, maxs, face list)"""
    C = []
    for fi in faces:
        V = b.face_verts(fi); lo, hi = V.min(0), V.max(0); f = [fi]; rest = []
        for c in C:
            if np.all(lo <= c[1] + 2) and np.all(hi >= c[0] - 2): lo, hi, f = np.minimum(lo, c[0]), np.maximum(hi, c[1]), c[2] + f
            else: rest.append(c)
        C = rest + [(lo, hi, f)]
    return C


def all_fixtures(b):
    """[(texture, mins, maxs, faces, model offset, colour)] of every glowing fixture, brush entities included"""
    own, org = {}, {0: np.zeros(3)}
    for k in range(len(b.models)):
        f0 = int(b.models[k]['firstface']); own.update({f: k for f in range(f0, f0 + int(b.models[k]['numfaces']))})
    for e in b.entities:
        if e.get('model', '').startswith('*'): org[int(e['model'][1:])] = np.array([float(x) for x in e.get('origin', '0 0 0').split()])
    out = []
    for name, (faces, col) in glowing(b).items():
        if name in NOT: continue
        for k in sorted({own.get(f, 0) for f in faces}):
            for lo, hi, f in fixtures(b, [x for x in faces if own.get(x, 0) == k]):
                o = org.get(k, np.zeros(3)); out.append((name, lo + o, hi + o, f, o, col))
    return out


def lamps(b, have=()):
    """[(texture, position in 1.6 coordinates, colour, lumens, range)] for the fixtures without a lamp among have (positions)"""
    out = []; have = np.array(have, float).reshape(-1, 3)
    for name, lo, hi, f, o, col in all_fixtures(b):
        c = (lo + hi) / 2; h = (hi - lo) / 2; L = LAMPS.get(name, TUBE); new = []
        if len(have) and np.linalg.norm(np.maximum(np.abs(have - c) - h, 0), axis=1).min() < NEAR: continue
        n = sum(b.face_normal(x) for x in f) / len(f)
        if L['every'] and np.linalg.norm(n) > .5:       # a panel or tube: lamps along it, in front of it
            for fi in f:
                V = b.face_verts(fi) + o; n = b.face_normal(fi); size = V.max(0) - V.min(0); grid = [np.zeros(3)]
                for k in range(3):
                    if size[k] < 40: continue
                    m = max(1, int(round(size[k] / L['every']))); grid = [g + np.eye(3)[k] * size[k] * ((i + .5) / m - .5) for g in grid for i in range(m)]
                new += [V.mean(0) + g - n * float(g @ n) + n * L['out'] for g in grid]
            if name != 'skkylite' and len(new) > 1:     # tubes of one fixture that nearly touch share a lamp
                keep = []
                for p in new:
                    if all(np.linalg.norm(p - q) > 96 for q in keep): keep.append(p)
                new = keep
        else:                                           # a box, or a small lamp: on the side that sees the most room
            best = None; dirs = [n] if np.linalg.norm(n) > .5 else [(0, 0, -1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1)]
            for d in dirs:
                d = np.array(d, float); p = c + d * (np.abs(d) @ h + L['out']); s = b.point_contents(p + np.outer(np.arange(0, 400, 8), d), 0) != -1
                r = int(np.argmax(s)) if s.any() else 50
                if r and (best is None or r > best[0] * 1.5): best = (r, p)
            new = [best[1]] if best else []
        out += [(name, p, col, L['lumens'], L['range']) for p in new if b.point_contents(p, 0) == -1]
    return out


def sees(b, p, Q, step=8.0):
    """which of the points Q the lamp at p sees through the 1.6 map"""
    d = Q - p; r = np.linalg.norm(d, axis=1); u = d / r[:, None]; ok = np.ones(len(Q), bool)
    for t in np.arange(step, r.max(), step):
        k = np.where(ok & (t < r - 2))[0]
        if not len(k): break
        ok[k] = b.point_contents(p + u[k] * t, 0) != -2
    return ok


def light_on(b, L, Q):
    """(n,3) linear light from above and (n,) the brightest of the six directions, at the points Q (1.6 coordinates), from the lamps L"""
    out = np.zeros((len(Q), 3)); six = np.zeros((len(Q), 6))
    for name, p, col, lm, rng in L:
        d = p - Q; r = np.linalg.norm(d, axis=1); k = np.where(r < rng)[0]
        if len(k):
            k = k[sees(b, p, Q[k])]; r2 = np.maximum(r[k], 24.0); fade = np.clip(1 - (r2 / rng) ** 4, 0, 1) ** 2
            e = (GAIN * lm / (4 * math.pi * r2 ** 2) * fade)[:, None] * d[k] / r2[:, None]; c = (np.asarray(col) / 255) ** 2.2
            out[k] += np.maximum(e[:, 2:3], 0) * c; six[k, :3] += np.maximum(e, 0) * (c @ (.299, .587, .114)); six[k, 3:] += np.maximum(-e, 0) * (c @ (.299, .587, .114))
    return out * BOUNCE, six * BOUNCE


def wanted(gold): return WHITE * (np.maximum(np.asarray(gold, float), 0) / 255) ** 2.2


def floor_cells(b, md, vpk):
    import lightgrid as G
    off = np.array(md['offset'], float); F = G.floors(b, [np.array(p[:3]) - off + (0, 0, 36) for t in ('T', 'CT') for p in md['spawns'][t]])
    lm = G.Lightmap(b); gold = np.array([(-1, -1, -1) if (c := lm.under(p)) is None else c for p in F], float); keep = gold[:, 0] >= 0
    F, gold = F[keep], gold[keep]; pr = G.Probes(vpk, 'cs16_' + md['key']); P = F + off + (0, 0, 40)
    return F, gold, np.nan_to_num(pr.at(P)), np.stack([np.nan_to_num(G.lum(pr.at(P, d))) for d in range(6)], 1)


def report(F, off, gold, before, after, m0, m1):
    from lightgrid import lum
    w, a0, a1 = lum(wanted(gold)), lum(before), lum(after)
    print('  1.6 light   cells   wanted   before: 10 % / median / 90 %      after: 10 % / median / 90 %')
    g = lum(gold)
    for lo, hi in ((0, 25), (25, 50), (50, 75), (75, 100), (100, 150), (150, 256)):
        m = (g >= lo) & (g < hi)
        if m.any(): print('  %3d - %3d  %6d   %.3f    %.3f / %.3f / %.3f          %.3f / %.3f / %.3f' % (lo, hi, m.sum(), np.median(w[m]), *np.percentile(a0[m], (10, 50, 90)), *np.percentile(a1[m], (10, 50, 90))))
    for n, a, mx in (('before', a0, m0), ('after', a1, m1)):
        print('  %s: %d cells under a quarter of 1.6, %d of them nearly black (< 0.03 from every side); over four times 1.6 and brighter than 3: %d' % (n, ((a < w / 4) & (g >= 25)).sum(), ((mx < .03) & (g >= 25)).sum(), ((a > 4 * w) & (a > 3)).sum()))
    bad = np.where((m1 < .06) & (g >= 25))[0]; X = F[bad] + off; left = np.ones(len(X), bool)
    while left.sum() > 5:
        I = np.where(left)[0]; n = [(np.linalg.norm((X[I] - x) * (1, 1, 2.5), axis=1) < 350).sum() for x in X[I]]; i = I[int(np.argmax(n))]
        q = left & (np.linalg.norm((X - X[i]) * (1, 1, 2.5), axis=1) < 350); k = bad[q]
        print('    still dark: %4d cells at %s  1.6 rgb %s  wanted %.3f  brightest side before %.4f  after %.4f' % (q.sum(), X[i].round(), gold[k].mean(0).round(), np.median(w[k]), np.median(m0[k]), np.median(m1[k]))); left &= ~q


def main():
    ap = argparse.ArgumentParser()
    for n in ('src', 'dst', 'bsp', 'mapsjson'): ap.add_argument(n)
    ap.add_argument('--vpk', required=True); ap.add_argument('--cells'); ap.add_argument('--dry', action='store_true'); a = ap.parse_args()
    sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'tools'))
    import vmapedit, dmx
    from bsp import BSP
    if os.path.abspath(a.src) == os.path.abspath(a.dst): sys.exit('refusing to overwrite the input')
    b = BSP(a.bsp); md = json.load(open(a.mapsjson))['maps'][0]; off = np.array(md['offset'], float); M = vmapedit.Map(a.src)
    old = M.by_class('light_omni2'); gone = [e for e in old if M.name(e).startswith('cs16_relight_')]; keep = [e for e in old if e not in gone]
    pos = {e: np.array(M.origin(e), float) - off for e in keep}; wall = [e for e in keep if b.point_contents(pos[e], 0) == -2]
    explicit = [np.array([float(x) for x in e['origin'].split()]) for e in b.entities if e.get('classname') in ('light', 'light_spot')]
    keep = [e for e in keep if e not in wall]; L = lamps(b, [pos[e] for e in keep]); recol = []
    for e in keep:
        if any(np.linalg.norm(pos[e] - x) < 4 for x in explicit): continue
        f = min(all_fixtures(b), key=lambda f: np.linalg.norm(np.maximum(np.abs(pos[e] - (f[1] + f[2]) / 2) - (f[2] - f[1]) / 2, 0)))
        if np.linalg.norm(np.maximum(np.abs(pos[e] - (f[1] + f[2]) / 2) - (f[2] - f[1]) / 2, 0)) < NEAR: recol.append((e, f[5]))
    names = [l[0] for l in L]
    print('%s: %d lamps there; new: %s; %d older texture lamps get their 1.6 colour; inside a wall, removed: %s' % (md['key'], len(old), {n: names.count(n) for n in sorted(set(names))}, len(recol),
          [tuple((pos[e] + off).round().astype(int).tolist()) for e in wall]))
    F, gold, before, six = floor_cells(b, md, a.vpk); add, new = light_on(b, L, F + (0, 0, 40)); env = M.by_class('light_environment')[0]
    sky = SKY.get(md['key'], 1.0) / float(M.P(env, 'skyintensity', '1')); after = before * sky + add      # (the few old lamps counted with the sky)
    if sky != 1: print('  sky light x %g' % sky)
    report(F, off, gold, before, after, six.max(1), (six * sky + new).max(1))
    if a.cells: json.dump(dict(feet=(F + off).round(1).tolist(), gold=gold.round(1).tolist(), before=before.round(5).tolist(), after=after.round(5).tolist()), open(a.cells, 'w'))
    if a.dry: return 0
    proto = {k.decode(): (v.decode() if isinstance(v, bytes) else v) for k, t, v in M.props(keep[0])['attrs'] if k != b'classname'}
    group = M.g(keep[0], b'customVisGroup', b''); parent = M.parent_of().get(keep[0], M.world)
    for e in gone + wall: M.remove_node(e)
    M.setp(env, 'skyintensity', '%.1f' % (float(M.P(env, 'skyintensity', '1')) * sky))
    for e, c in recol: M.setp(e, 'color', '%d %d %d 255' % tuple(c))
    for i, (name, p, col, lm, rng) in enumerate(L):
        pr = dict(proto, targetname='cs16_relight_%d' % (i + 1), color='%d %d %d 255' % tuple(col), brightness_lumens='%.0f' % lm, brightness='%.4f' % (lm / 2560),
                  brightness_legacy='%.3f' % (lm / 1000), range='%.0f' % rng, outer_angle='180.0', inner_angle='180.0')
        n = M.new_entity('light_omni2', p + off, pr, angles=(90, 0, 0), parent=parent)
        if group: dmx.set_(M.E[n], b'customVisGroup', vmapedit.T_STR, group)
    M.save(a.dst); print('  written', a.dst)


if __name__ == '__main__': sys.exit(main())
