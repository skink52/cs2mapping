"""How a compiled Garry's Mod player model's $jigglebones move, offline: the engine's jiggle step (Source SDK 2013 jigglebones.cpp, is_flexible part) run over Valve's own
animations while the player stands, runs, stops, crouches and turns. Pictures on the GPU, numbers for each chain.

    python -I gmodjiggle.py <slug or addon folder or .mdl or pack> [...] [--speed 250] [--out DIR] [--tag x] [--no-pictures]

Picture columns (behind and side): standing, running (two moments), 0.1 / 0.3 / 0.7 s after the stop, crouched, in the middle of a fast half turn.
Numbers, per model: rest = how far the chains settle from the compiled pose (degrees, widest joint), run = the same while running, over = how far they swing past their rest
after the stop, still = seconds until everything moves less than 6 degrees/s, in = share of the swinging skin more than 0.75 u inside the body (standing / running / crouched).
The step was written from knowledge of the SDK's source, not checked against the game. is_rigid and base springs are not done (togmod does not write them)."""
import argparse, json, os, sys
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import gmodview as gv, mdljiggle, srcanim as sa


def unit(v): return v / max(np.linalg.norm(v), 1e-9)


class Jiggle:
    def __init__(self, a, path):
        self.a = a; J = mdljiggle.read(path); low = {n.lower(): i for i, n in enumerate(a.names)}; self.set = {low[n.lower()]: d for n, d in J.items()}; self.st = {}
        self.par = list(a.parent); self.L = sa.mat34(sa.qmat(a.f.quat), a.f.pos); self.on = [i for i in range(a.n) if i in self.set]
        self.below = [i for i in range(a.n) if i not in self.set and any(p in self.set for p in self.up(i))]

    def up(self, i):
        while self.par[i] >= 0: i = self.par[i]; yield i

    def step(self, M, dt):
        """M (n,3,4) from AnimModel.world, jiggle bones overwritten in place"""
        for i in sorted(self.on + self.below):
            G = sa.mul34(M[self.par[i]], self.L[i])
            if i not in self.set: M[i] = G; continue
            d = self.set[i]; left, up, fwd, base = G[:, 0], G[:, 1], G[:, 2], G[:, 3]; L = d['length']; goal = base + L * fwd; f = d['flags']
            if i not in self.st: self.st[i] = [goal.copy(), np.zeros(3)]
            tip, vel = self.st[i]; acc = np.array([0, 0, -d['tip_mass']])
            e = goal - tip; acc = acc + (d['yaw_stiffness'] * (left @ e) - d['yaw_damping'] * (left @ vel)) * left + (d['pitch_stiffness'] * (up @ e) - d['pitch_damping'] * (up @ vel)) * up
            if not f & 32: acc = acc + (d['along_stiffness'] * (fwd @ e) - d['along_damping'] * (fwd @ vel)) * fwd
            vel = vel + acc * dt; tip = tip + vel * dt
            for ax, side, on in (('yaw', left, 4), ('pitch', up, 8)):
                if not f & on: continue
                e = tip - base; x, z = side @ e, fwd @ e; an = np.arctan2(x, z); lo, hi = np.radians(d['min_' + ax]), np.radians(d['max_' + ax])
                if lo <= an <= hi: continue
                an = lo if an < lo else hi; o = np.cross(fwd, side); lf = np.cos(an) * fwd + np.sin(an) * side; k = lf @ e
                tip = base + (o @ e) * o + max(k, 0.) * lf; s2 = np.cos(an) * side - np.sin(an) * fwd; vel = vel - s2 * (s2 @ vel) * (1 + d[ax + '_bounce'])
            if f & 16:
                al = unit(tip - base); an = np.arccos(np.clip(al @ fwd, -1, 1)); lim = np.radians(d['angle_limit'])
                if an > lim: s = unit(al - fwd * (al @ fwd)); nw = base + np.linalg.norm(tip - base) * (np.cos(lim) * fwd + np.sin(lim) * s); tip = nw
            al = unit(tip - base)
            if f & 32: tip = base + L * al; vel = vel - al * (vel @ al)
            self.st[i] = [tip, vel]; lf = unit(np.cross(up, al)); M[i] = np.stack([lf, np.cross(al, lf), al, base], 1); d['off'] = float(np.degrees(np.arccos(np.clip(al @ fwd, -1, 1))))
        return M


PLAN = [('stand', 1.5), ('run', 1.6), ('stop', 1.8), ('crouch', 1.4), ('stand2', 1.0), ('turn', .25), ('after', .9)]


def play(M, path, speed, dt=1 / 66.):
    """-> [(time, label, matrices, offsets)]"""
    a = M.a; J = Jiggle(a, path); x = 0.; v = 0.; yaw = 0.; cyc = 0.; frames = []; t = 0.; cache = {}
    seq = {'stand': 'idle_all_01', 'run': 'run_all_01', 'stop': 'idle_all_01', 'crouch': 'cidle_smg1', 'stand2': 'idle_all_01', 'turn': 'idle_all_01', 'after': 'idle_all_01'}
    def pose(s, c):
        k = (s, round(c * 24) % 24 if s.startswith('run') else 0)
        if k not in cache: cache[k] = a.pose(s, k[1] / 24., {'move_x': 1.0} if s.startswith('run') else {})
        return cache[k]
    P, Q = pose('idle_all_01', 0)
    for lab, dur in PLAN:
        for k in range(int(round(dur / dt))):
            want = speed if lab == 'run' else 0.; v += np.clip(want - v, -speed * dt / .1, speed * dt / .12); x += v * dt; cyc = (cyc + dt * 1.6) % 1
            if lab == 'turn': yaw += 180. * dt / dur
            p, q = pose(seq[lab], cyc); r = min(1., dt / .07); P = P + (p - P) * r; q = np.where((q * Q).sum(1, keepdims=True) < 0, -q, q); Q = sa.qnorm(Q + (q - Q) * r)
            c, s = np.cos(np.radians(yaw)), np.sin(np.radians(yaw)); W = a.world(P, Q, root=np.array([[c, -s, 0, x], [s, c, 0, 0], [0, 0, 1, 0.]])); J.step(W, dt); t += dt
            frames.append((t, lab, W, np.array([J.set[i]['off'] for i in J.on]), x, yaw))
    return J, frames


def inside(M, J, W):
    from scipy.spatial import cKDTree
    P, N = M.skin(W); on = np.zeros(M.a.n, bool); on[J.on] = True; sw = (M.W * on[M.B]).sum(1); b = sw < .05; q = sw > .6
    if not q.any(): return 0.
    d, i = cKDTree(P[b]).query(P[q]); s = np.einsum('ij,ij->i', P[q] - P[b][i], N[b][i]); return round(float(((s < 0) & (d > .75) & (-s > .6 * d)).mean()), 3)


def report(name, path, roots, args):
    M = gv.Model(path, roots); J, F = play(M, path, args.speed); out = {'name': name, 'bones': M.a.n, 'jiggle': len(J.on)}
    if not J.on: print('%-13s %3d bones, nothing swings' % (name, M.a.n)); return out
    T = np.array([f[0] for f in F]); lab = np.array([f[1] for f in F]); O = np.array([f[3] for f in F]); end = lambda l: np.where(lab == l)[0][-1]; beg = lambda l: np.where(lab == l)[0][0]
    rest = O[end('stand')]; e = beg('stop'); after = O[e + 10:end('stop') + 1]; dirs = np.array([[f[2][i][:, 2] for i in J.on] for f in F[e:end('stop') + 1]]); sp = np.degrees(np.arccos(np.clip((dirs[1:] * dirs[:-1]).sum(2), -1, 1))).max(1) * 66
    st = np.where(sp > 6)[0]; d0 = dirs[-1]; swing = np.degrees(np.arccos(np.clip((dirs * d0).sum(2), -1, 1))); half = np.argmax((swing.max(1) < swing[0].max() * .5))
    out.update(rest=round(float(rest.max()), 1), run=round(float(O[beg('run') + 60:end('run')].max()), 1), over=round(float(swing[int(half) + 12:].max()), 1), still=round((st[-1] + 1) / 66. if len(st) else 0., 2),
               inside=[inside(M, J, F[k][2]) for k in (end('stand'), end('run') - 10, end('crouch'))], bind_inside=inside(M, J, M.a.bind))
    print('%-13s %3d bones %2d swing | rest %4.1f run %4.1f over %4.1f still %.2f s | in %s (compiled pose %.3f)' % (name, M.a.n, len(J.on), out['rest'], out['run'], out['over'], out['still'], out['inside'], out['bind_inside']), flush=True)
    if not args.no_pictures:
        pick = [('standing', end('stand')), ('run', end('run') - 14), ('run', end('run')), ('stop +0.1 s', e + 7), ('stop +0.3 s', e + 20), ('stop +0.7 s', e + 46), ('crouched', end('crouch')), ('turning', beg('turn') + 9)]
        w, h = 300, 420; G = gv.gpu(w * 2, h * 2); S = Image.new('RGB', (w * len(pick), h * 2))
        for k, (n, i) in enumerate(pick):
            t, l, W, _, x, yaw = F[i]; it = [M.draw_item(W)]
            for r, y in enumerate((215, 90)):
                VP = gv.ortho(y, np.array([x, 0, 38.]), 88, w, h, 6); r_ = VP[0, :3] / np.linalg.norm(VP[0, :3]); d = -VP[2, :3] / np.linalg.norm(VP[2, :3])
                S.paste(gv.label(G.draw(it, VP, d * .5 + np.array([0, 0, .75]) - r_ * .55, d * .3 + r_ * .8).resize((w, h), Image.LANCZOS), ('%s  ' % name if not k and not r else '') + n), (k * w, r * h))
        p = os.path.join(args.out, '%s_jiggle%s.png' % (name, args.tag)); S.save(p); out['picture'] = p
    return out


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('what', nargs='+'); ap.add_argument('--speed', type=float, default=250.); ap.add_argument('--out'); ap.add_argument('--tag', default=''); ap.add_argument('--no-pictures', action='store_true')
    a = ap.parse_args(); cfg = gv.config(); a.out = a.out or os.path.join(cfg['out'], 'reports', 'view'); os.makedirs(a.out, exist_ok=True)
    rs = [report(n, b, r, a) for w in a.what for n, b, h, r in gv.resolve(w, cfg) if b]
    json.dump(rs, open(os.path.join(a.out, 'jiggle%s.json' % (a.tag or '')), 'w'), indent=1)
