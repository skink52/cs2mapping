"""Source 1 animation (MDL v44-49, .ani blocks, $includemodel) posed the way the game's bone_setup does it; numpy only. Used by gmodview.py.

    a = AnimModel('models/player/foo.mdl', roots=[...])          # opens the $includemodel files too (m_anm.mdl ...), as the virtual model
    P = a.pose('idle_pistol', cycle=0.0, params={'aim_pitch': 0}, layers=[...])      # -> (pos (n,3), quat (n,4) x y z w), parent space
    M = a.world(*P)                                              # (n, 3, 4) bone -> model, procedural helper bones solved
    a.skin(M)                                                    # (n, 3, 4) skinning matrices (world x poseToBone)

What is done: RLE rotations and positions, Quaternion48/64, Vector48, sections, animation blocks, 9-way blends by pose parameter, bone weight
lists, delta / predelta (autoplay ones such as togmod's "proportions" included), auto layers, IK locks and IK rules (touch and
release; ground rules only as "keep"), $driverbone style quaternion-interpolated helper bones. Missing tracks take the bone's pose
of the file the animation is in (m_anm.mdl), not the player model's: that is why proportions need the subtract trick.
Not done: local hierarchy, jiggle bones, movement (root motion), zero-frame streaming.
"""
import os, struct, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SEQ = dict(LOOPING=1, SNAP=2, DELTA=4, AUTOPLAY=8, POST=0x10, ALLZEROS=0x20, CYCLEPOSE=0x80, REALTIME=0x100, LOCAL=0x200, HIDDEN=0x400, OVERRIDE=0x800,
           ACTIVITY=0x1000, EVENT=0x2000, WORLD=0x4000)
IK_NAMES = {1: 'SELF', 2: 'WORLD', 3: 'GROUND', 4: 'RELEASE', 5: 'ATTACHMENT', 6: 'UNLATCH'}


# ---------------------------------------------------------------- quaternions (x, y, z, w), rows
def qmul(a, b):
    ax, ay, az, aw = np.moveaxis(np.asarray(a, float), -1, 0); bx, by, bz, bw = np.moveaxis(np.asarray(b, float), -1, 0)
    return np.stack([ax * bw + ay * bz - az * by + aw * bx, -ax * bz + ay * bw + az * bx + aw * by,
                     ax * by - ay * bx + az * bw + aw * bz, -ax * bx - ay * by - az * bz + aw * bw], -1)


def qinv(q): return np.asarray(q, float) * [-1, -1, -1, 1]
def qnorm(q): return q / np.maximum(np.linalg.norm(q, axis=-1, keepdims=True), 1e-12)


def euler_q(e):
    """RadianEuler (x, y, z) -> quaternion, as AngleQuaternion"""
    e = np.asarray(e, float) * 0.5
    sr, sp, sy = np.sin(np.moveaxis(e, -1, 0)); cr, cp, cy = np.cos(np.moveaxis(e, -1, 0))
    return np.stack([sr * cp * cy - cr * sp * sy, cr * sp * cy + sr * cp * sy, cr * cp * sy - sr * sp * cy, cr * cp * cy + sr * sp * sy], -1)


def qmat(q):
    x, y, z, w = np.moveaxis(np.asarray(q, float), -1, 0)
    return np.stack([np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], -1),
                     np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], -1),
                     np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1)], -2)


def matq(R):
    m = np.asarray(R, float); t = np.trace(m)
    if t > 0:
        s = np.sqrt(t + 1) * 2; return np.array([(m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s, s / 4])
    i = int(np.argmax(np.diag(m))); j, k = (i + 1) % 3, (i + 2) % 3
    s = np.sqrt(max(1 + m[i, i] - m[j, j] - m[k, k], 1e-12)) * 2; q = np.zeros(4)
    q[i] = s / 4; q[j] = (m[j, i] + m[i, j]) / s; q[k] = (m[k, i] + m[i, k]) / s; q[3] = (m[k, j] - m[j, k]) / s
    return q


def slerp(a, b, t):
    """row-wise; t scalar or (n,)"""
    a, b = np.asarray(a, float), np.asarray(b, float); t = np.broadcast_to(np.asarray(t, float), a.shape[:-1])[..., None]
    d = (a * b).sum(-1, keepdims=True); b = np.where(d < 0, -b, b); d = np.abs(d)
    om = np.arccos(np.clip(d, -1, 1)); so = np.sin(om); ok = so > 1e-6
    so_ = np.where(ok, so, 1)
    return qnorm(np.where(ok, np.sin((1 - t) * om) / so_, 1 - t) * a + np.where(ok, np.sin(t * om) / so_, t) * b)


def qscale(q, s):
    """QuaternionScale: the turn made s times as large"""
    q = np.where(q[..., 3:4] < 0, -q, q); s = np.broadcast_to(np.asarray(s, float), q.shape[:-1])[..., None]
    v = q[..., :3]; n = np.linalg.norm(v, axis=-1, keepdims=True); a = np.arcsin(np.clip(n, 0, 1)) * s
    out = np.concatenate([np.where(n > 1e-9, v / np.maximum(n, 1e-9), 0) * np.sin(a), np.cos(a)], -1)
    return qnorm(out)


def mat34(R, t): return np.concatenate([R, np.asarray(t)[..., None]], -1)


def mul34(a, b):
    return mat34(a[..., :3, :3] @ b[..., :3, :3], (a[..., :3, :3] @ b[..., :3, 3:4])[..., 0] + a[..., :3, 3])


def inv34(a):
    R = np.swapaxes(a[..., :3, :3], -1, -2)
    return mat34(R, -(R @ a[..., :3, 3:4])[..., 0])


# ---------------------------------------------------------------- one .mdl's animation side
class AnimFile:
    def __init__(self, path):
        self.path = path
        d = self.d = open(path, 'rb').read()
        if d[:4] != b'IDST': raise ValueError('%s: not a Source MDL' % path)
        u = struct.unpack_from
        s = lambda o: d[o:d.index(b'\0', o)].decode('latin-1')
        self.version, self.checksum = u('<ii', d, 4)
        nb, bi = u('<ii', d, 156)
        self.names, self.parent, pos, quat, rot, ps, rs, align, p2b, self.bflags, self.proc = [], [], [], [], [], [], [], [], [], [], []
        for k in range(nb):
            o = bi + 216 * k
            self.names.append(s(o + u('<i', d, o)[0])); self.parent.append(u('<i', d, o + 4)[0])
            pos.append(u('<3f', d, o + 32)); quat.append(u('<4f', d, o + 44)); rot.append(u('<3f', d, o + 60)); ps.append(u('<3f', d, o + 72)); rs.append(u('<3f', d, o + 84))
            p2b.append(np.array(u('<12f', d, o + 96)).reshape(3, 4)); align.append(u('<4f', d, o + 144)); self.bflags.append(u('<i', d, o + 160)[0])
            pt, pi = u('<ii', d, o + 164); self.proc.append((pt, o + pi) if pt and pi else (0, 0))
        self.pos, self.quat, self.rot, self.posscale, self.rotscale, self.align = (np.array(x, float).reshape(nb, -1) for x in (pos, quat, rot, ps, rs, align))
        self.p2b = np.array(p2b)
        self.low = {n.lower(): i for i, n in reversed(list(enumerate(self.names)))}
        # animations
        na, ai, ns, si = u('<4i', d, 180)
        self.anims = []
        for k in range(na):
            o = ai + 100 * k
            v = u('<iifiiii', d, o)
            blk, idx, nik, iki, abik, nlh, lhi, sec, secf = u('<9i', d, o + 52)
            self.anims.append(dict(o=o, name=s(o + v[1]), fps=v[2], flags=v[3], frames=v[4], block=blk, index=idx, nik=nik, iki=iki, abik=abik, nlh=nlh, sec=sec, secf=secf))
        self.seqs = []
        for k in range(ns):
            o = si + 212 * k
            q = dict(o=o, name=s(o + u('<i', d, o + 4)[0]), act=s(o + u('<i', d, o + 8)[0]), flags=u('<i', d, o + 12)[0], nblend=u('<i', d, o + 56)[0],
                     group=u('<2i', d, o + 68), param=u('<2i', d, o + 76), pstart=u('<2f', d, o + 84), pend=u('<2f', d, o + 92))
            nx, ny = max(q['group'][0], 1), max(q['group'][1], 1)
            q['anim'] = np.array(u('<%dh' % (nx * ny), d, o + u('<i', d, o + 60)[0])).reshape(ny, nx)
            nal, ali, wl, pk, nil, ili = u('<6i', d, o + 148)
            q['layers'] = [dict(zip(('seq', 'pose', 'flags', 'start', 'peak', 'tail', 'end'), u('<hhi4f', d, o + ali + 24 * j))) for j in range(nal)]
            q['weight'] = np.array(u('<%df' % nb, d, o + wl)) if wl else np.ones(nb)
            q['posekey'] = (np.array(u('<%df' % nx, d, o + pk)), np.array(u('<%df' % ny, d, o + pk + 4 * nx))) if pk else None
            q['iklocks'] = [dict(zip(('chain', 'pos', 'local_q', 'flags'), u('<iffi', d, o + ili + 32 * j))) for j in range(nil)]
            q['cyclepose'] = u('<i', d, o + 180)[0]
            self.seqs.append(q)
        npp, ppi = u('<ii', d, 300)
        self.params = []
        for k in range(npp):
            o = ppi + 20 * k; v = u('<iifff', d, o)
            self.params.append(dict(name=s(o + v[0]), start=v[2], end=v[3], loop=v[4]))
        nc, ci = u('<ii', d, 284)
        self.chains = []
        for k in range(nc):
            o = ci + 16 * k; ni, lt, nl, li = u('<4i', d, o)
            self.chains.append(dict(name=s(o + ni), links=[(u('<i', d, o + li + 28 * j)[0], np.array(u('<3f', d, o + li + 28 * j + 4))) for j in range(nl)]))
        nlk, lki = u('<ii', d, 320)
        self.autolocks = [dict(zip(('chain', 'pos', 'local_q', 'flags'), u('<iffi', d, lki + 32 * j))) for j in range(nlk)]
        ninc, inci = u('<ii', d, 336)
        self.includes = [s(inci + 8 * k + u('<i', d, inci + 8 * k + 4)[0]).replace('\\', '/') for k in range(ninc)]
        nbl, bli = u('<ii', d, 352); an, = u('<i', d, 348)
        self.blockname = s(an) if nbl else ''; self.blocks = [u('<ii', d, bli + 8 * k) for k in range(nbl)]
        self._ani = None
        natt, ati = u('<ii', d, 240)
        self.attachments = {}
        for k in range(natt):
            o = ati + 92 * k; self.attachments[s(o + u('<i', d, o)[0])] = (u('<i', d, o + 8)[0], np.array(u('<12f', d, o + 12)).reshape(3, 4))

    @property
    def ani(self):
        if self._ani is None: self._ani = open(self.path[:-4] + '.ani', 'rb').read()
        return self._ani

    def _loc(self, block, index, o):
        """(buffer, offset) of animation data"""
        if block == 0: return self.d, o + index
        return self.ani, self.blocks[block][0] + index

    def _track(self, buf, o, frame):
        """one RLE channel's value (unscaled) at a frame"""
        k = frame
        while True:
            valid, total = buf[o], buf[o + 1]
            if total == 0: return 0.0
            if total > k: break
            k -= total; o += 2 * (valid + 1)
        return float(struct.unpack_from('<h', buf, o + 2 * (min(k, valid - 1) + 1))[0])

    def _frame(self, a, f):
        """raw decode of one whole frame: {bone: (q, p, isdelta)}"""
        block, index = a['block'], a['index']
        if a['secf']:
            if a['frames'] > a['secf'] and f == a['frames'] - 1: sec = a['frames'] // a['secf'] + 1; f = 0
            else: sec = f // a['secf']; f -= sec * a['secf']
            block, index = struct.unpack_from('<ii', self.d, a['o'] + a['sec'] + 8 * sec)
        if block < 0: raise ValueError('%s: animation %s has no data (block -1)' % (self.path, a['name']))
        buf, o = self._loc(block, index, a['o']); out = {}
        while True:
            b, fl, nx = struct.unpack_from('<BBh', buf, o)
            if b == 255: break
            p = o + 4; delta = bool(fl & 0x10); q = v = None
            if fl & 2:
                x, y, z = struct.unpack_from('<3H', buf, p); p += 6
                q = np.array([(x - 32768) / 32768., (y - 32768) / 32768., ((z & 0x7fff) - 16384) / 16384.]); q = np.append(q, np.sqrt(max(0, 1 - q @ q)) * (-1 if z & 0x8000 else 1))
            elif fl & 0x20:
                w, = struct.unpack_from('<Q', buf, p); p += 8
                q = np.array([(((w >> s) & 0x1fffff) - 1048576) / 1048576.5 for s in (0, 21, 42)]); q = np.append(q, np.sqrt(max(0, 1 - q @ q)) * (-1 if w >> 63 else 1))
            elif fl & 8:
                off = struct.unpack_from('<3h', buf, p)
                e = np.array([self._track(buf, p + k, f) if k else 0.0 for k in off]) * self.rotscale[b]; p += 6
                if not delta: e = e + self.rot[b]
                q = euler_q(e)
                if not delta and self.bflags[b] & 0x100000 and q @ self.align[b] < 0: q = -q
            if fl & 1: v = np.array(np.frombuffer(buf, '<f2', 3, p), float)
            elif fl & 4:
                off = struct.unpack_from('<3h', buf, p)
                v = np.array([self._track(buf, p + k, f) if k else 0.0 for k in off]) * self.posscale[b]
                if not delta: v = v + self.pos[b]
            out[b] = (q, v)
            if nx == 0: break
            o += nx
        return out

    def sample(self, ai, cycle):
        """animation -> (pos, quat) over this file's own bones; missing tracks: bone defaults (or no change for a delta)"""
        a = self.anims[ai]; n = len(self.names)
        ff = np.clip(cycle, 0, 1) * (a['frames'] - 1); f0 = int(ff); s = ff - f0
        dl = a['flags'] & 4
        res = []
        for f in ((f0, f0 + 1) if s > 1e-4 else (f0,)):
            P = np.zeros((n, 3)) if dl else self.pos.copy(); Q = np.tile([0, 0, 0, 1.], (n, 1)) if dl else self.quat.copy()
            if not a['flags'] & 0x20:
                for b, (q, v) in self._frame(a, f).items():
                    if q is not None: Q[b] = q
                    if v is not None: P[b] = v
            res.append((P, Q))
        if len(res) == 1: return res[0]
        return res[0][0] * (1 - s) + res[1][0] * s, slerp(res[0][1], res[1][1], s)

    def has_pos(self, ai, f=0):
        return {self.names[b] for b, (q, v) in self._frame(self.anims[ai], f).items() if v is not None}

    def ikerror(self, r, ai, cycle):
        """a touch rule's target (pos, quat) relative to its bone at a cycle"""
        buf, o = r['buf'], r['o']; fr = (self.anims[ai]['frames'] - 1) * (cycle - r['start']) + (self.anims[ai]['frames'] - 1) * r['start'] - r['istart']
        k = max(0, int(fr))
        if r['err']: v = struct.unpack_from('<7f', buf, o + r['err'] + 28 * k); return np.array(v[:3]), np.array(v[3:])
        if not r['comp']: return None
        c = o + r['comp']; sc = struct.unpack_from('<6f', buf, c); off = struct.unpack_from('<6h', buf, c + 24)
        v = np.array([self._track(buf, c + x, k) * z if x else 0.0 for x, z in zip(off, sc)])
        return v[:3], euler_q(v[3:])

    def ikrules(self, ai):
        a = self.anims[ai]; out = []
        if not a['nik']: return out
        if a['iki']: buf, o0 = self.d, a['o'] + a['iki']
        else: buf, o0 = self._loc(a['block'], a['abik'], a['o'])
        for k in range(a['nik']):
            o = o0 + 152 * k; u = struct.unpack_from
            idx, ty, chain, bone, slot = u('<5i', buf, o); hgt, rad, floor = u('<3f', buf, o + 20)
            pos = np.array(u('<3f', buf, o + 32)); q = np.array(u('<4f', buf, o + 44)); cei, unused, istart, ei = u('<4i', buf, o + 60)
            start, peak, tail, end = u('<4f', buf, o + 76); contact, drop, top = u('<3f', buf, o + 96)
            att, = u('<i', buf, o + 120)
            out.append(dict(type=ty, chain=chain, bone=bone, slot=slot, height=hgt, radius=rad, floor=floor, pos=pos, q=q, o=o, buf=buf, comp=cei, istart=istart, err=ei,
                            start=start, peak=peak, tail=tail, end=end, contact=contact, drop=drop, top=top, att=att))
        return out


def nlerp(a, b, t):
    """QuaternionBlend"""
    b = np.where((a * b).sum(-1, keepdims=True) < 0, -b, b)
    return qnorm(a * (1 - t) + b * t)


# ---------------------------------------------------------------- the virtual model: a player model + its $includemodel files
class Seq:
    def __init__(self, file, q): self.f, self.q, self.name, self.flags = file, q, q['name'], q['flags']


_FILES = {}


def open_anim(path):
    k = os.path.abspath(path).lower(); t = os.path.getmtime(path)
    if _FILES.get(k, (0,))[0] != t: _FILES[k] = (t, AnimFile(path))
    return _FILES[k][1]


class AnimModel:
    def __init__(self, path, roots=(), log=None):
        self.f = f = open_anim(path)
        self.names, self.parent, self.low, self.n = f.names, f.parent, f.low, len(f.names)
        self.bind = inv34(f.p2b)
        self.groups = [f]; self.missing = []
        def add(x):
            for inc in x.includes:
                c = next((os.path.join(r, inc) for r in roots if os.path.exists(os.path.join(r, inc))), None)
                if c is None: self.missing.append(inc); continue
                g = open_anim(c)
                if g not in self.groups: self.groups.append(g); add(g)
        add(f)
        self.seqs = {}; self.map = {}; self.params = {}
        for g in self.groups:
            self.map[id(g)] = np.array([g.low.get(n.lower(), -1) for n in f.names])
            for q in g.seqs: self.seqs.setdefault(q['name'].lower(), Seq(g, q))
            for p in g.params: self.params.setdefault(p['name'].lower(), p)
        self.autoplay = [s for s in self.seqs.values() if s.flags & SEQ['AUTOPLAY']]
        self.autolocks = []
        for g in self.groups:                       # virtualmodel_t::AppendIKLocks: an included file's locks count too
            for l in g.autolocks:
                if l['chain'] not in [x['chain'] for x in self.autolocks] and l['chain'] < len(f.chains): self.autolocks.append(l)
        self.roots_ok = not self.missing

    def _param(self, seq, k, params):
        """-> (index, setting) along blend axis k"""
        q = seq.q; pi = q['param'][k]
        if pi < 0 or q['group'][k] < 2: return 0, 0.0
        p = self.params[seq.f.params[pi]['name'].lower()]
        v = float(np.clip(params.get(p['name'].lower(), 0.0 if p['start'] <= 0 <= p['end'] else p['start']), p['start'], p['end'])); m = q['group'][k]
        if q['posekey'] is None:
            a, b = q['pstart'][k], q['pend'][k]; s = float(np.clip((v - a) / (b - a), 0, 1)) if b != a else 0.0; i = 0
            if m > 2: i = min(int(s * (m - 1)), m - 2); s = s * (m - 1) - i
            return i, s
        key = q['posekey'][k]; i = 0
        while True:
            s = (v - key[i]) / (key[i + 1] - key[i]) if key[i + 1] != key[i] else 0.0
            if i < m - 2 and s > 1: i += 1; continue
            return i, float(np.clip(s, 0, 1))

    def _anims(self, seq, params):
        """[(animation index, weight)] of the up to four corners"""
        i0, s0 = self._param(seq, 0, params); i1, s1 = self._param(seq, 1, params); A = seq.q['anim']; out = {}
        for y, wy in ((i1, 1 - s1), (i1 + 1, s1)):
            for x, wx in ((i0, 1 - s0), (i0 + 1, s0)):
                if wx * wy > 0.001: a = int(A[y, x]); out[a] = out.get(a, 0) + wx * wy
        return list(out.items())

    def single(self, seq, cycle, params):
        """one sequence's own pose on this model's bones"""
        P = Q = None; tot = 0.0
        for a, w in self._anims(seq, params):
            p, q = seq.f.sample(a, cycle); tot += w
            if P is None: P, Q = p, q
            else: s = w / tot; P = P * (1 - s) + p * s; Q = nlerp(Q, q, s)
        m = self.map[id(seq.f)]; ok = m >= 0
        delta = bool(seq.flags & SEQ['DELTA'])
        pos = np.zeros((self.n, 3)) if delta else self.f.pos.copy(); quat = np.tile([0, 0, 0, 1.], (self.n, 1)) if delta else self.f.quat.copy()
        pos[ok], quat[ok] = P[m[ok]], Q[m[ok]]
        w = np.zeros(self.n); w[ok] = seq.q['weight'][m[ok]]
        return pos, quat, w

    def _blend(self, pos, quat, seq, p2, q2, w, weight):
        s = np.clip(w * weight, 0, 1)
        if seq.flags & SEQ['DELTA']:
            qs = qscale(q2, s)
            quat = qnorm(qmul(quat, qs) if seq.flags & SEQ['POST'] else qmul(qs, quat))
            return pos + p2 * s[:, None], quat
        on = s > 0
        return np.where(on[:, None], pos * (1 - s[:, None]) + p2 * s[:, None], pos), np.where(on[:, None], slerp(quat, q2, s), quat)

    def accumulate(self, pos, quat, seq, cycle, params, weight, rules):
        q = seq.q
        locks = self._locks(pos, quat, q['iklocks']) if q['iklocks'] else None
        p2, q2, w = self.single(seq, cycle, params)
        for l in q['layers']:
            if l['flags'] & 0x1000: p2, q2 = self._layer(p2, q2, seq, l, cycle, params, 1.0, rules)
        pos, quat = self._blend(pos, quat, seq, p2, q2, w, weight)
        if rules is not None: self._rules(seq, cycle, params, weight, rules)
        for l in q['layers']:
            if not l['flags'] & 0x1000: pos, quat = self._layer(pos, quat, seq, l, cycle, params, weight, rules)
        if locks: pos, quat = self._solve_locks(pos, quat, locks)
        return pos, quat

    def _layer(self, pos, quat, seq, l, cycle, params, weight, rules):
        s, w, c = 1.0, weight, cycle
        if l['start'] != l['end'] and l['end'] == l['end']:
            index = cycle
            if l['flags'] & 0x4000:
                p = self.params[seq.f.params[l['pose']]['name'].lower()]; index = params.get(p['name'].lower(), 0.0)
            if index < l['start'] or index >= l['end']: return pos, quat
            if index < l['peak'] and l['start'] != l['peak']: s = (index - l['start']) / (l['peak'] - l['start'])
            elif index > l['tail'] and l['end'] != l['tail']: s = (l['end'] - index) / (l['end'] - l['tail'])
            if l['flags'] & 0x40: s = 3 * s * s - 2 * s ** 3
            w = weight * s
            if not l['flags'] & 0x4000: c = (cycle - l['start']) / (l['end'] - l['start'])
        nm = seq.f.seqs[l['seq']]['name'].lower()
        return self.accumulate(pos, quat, self.seqs[nm], c, params, w, rules)

    # ------------------------------------------------------------ inverse kinematics (Studio_SolveIK, SolveLock, SolveDependencies)
    def local_world(self, pos, quat):
        L = mat34(qmat(quat), pos); M = np.zeros((self.n, 3, 4))
        for i, p in enumerate(self.parent): M[i] = L[i] if p < 0 else mul34(M[p], L[i])
        return M

    def _solve(self, M, b, foot, knee_pos, knee_dir):
        t, k, f = b; o = M[t][:, 3].copy(); l1 = np.linalg.norm(M[k][:, 3] - o); l2 = np.linalg.norm(M[f][:, 3] - M[k][:, 3])
        F = foot - o; d = max(l1, np.linalg.norm(F) - min(l1, l2)) * 100
        K = knee_pos + knee_dir * d - o; L = np.linalg.norm(F)
        if L > (l1 + l2) * 0.9998: F = F / L * (l1 + l2) * 0.9998
        mn = max(abs(l1 - l2) * 1.15, min(l1, l2) * 0.15)
        if np.linalg.norm(F) < mn: F = M[f][:, 3] - o; F = F / np.linalg.norm(F) * mn
        L = np.linalg.norm(F); u = F / L; x = (L * L + l1 * l1 - l2 * l2) / (2 * L); h = np.sqrt(max(l1 * l1 - x * x, 0))
        v = K - u * (K @ u); nv = np.linalg.norm(v)
        if nv < 1e-9: return False
        kn = u * x + v / nv * h
        for i, ax in ((t, kn), (k, F - kn)):
            X = ax / np.linalg.norm(ax); Y = np.cross(M[i][:, 2], X); Y /= np.linalg.norm(Y)
            M[i][:, 0], M[i][:, 1], M[i][:, 2] = X, Y, np.cross(X, Y)
        M[k][:, 3] = o + kn; M[f][:, 3] = o + F
        return True

    def _knee(self, M, chain):
        l = self.f.chains[chain]['links']
        return [x[0] for x in l], M[l[1][0]][:, 3].copy(), M[l[0][0]][:, :3] @ l[0][1]

    def _back(self, M, pos, quat, bones):
        for i in reversed(bones):
            L = mul34(inv34(M[self.parent[i]]), M[i]); pos[i] = L[:, 3]; quat[i] = matq(L[:, :3])

    def _locks(self, pos, quat, locks):
        M = self.local_world(pos, quat); out = []
        for l in locks:
            b, kp, kd = self._knee(M, l['chain']); out.append((l, b, M[b[2]].copy(), kp, kd))
        return out

    def _solve_locks(self, pos, quat, locks):
        pos, quat = pos.copy(), quat.copy()
        for l, b, tgt, kp, kd in locks:
            M = self.local_world(pos, quat); p = M[b[2]][:, 3] * (1 - l['pos']) + tgt[:, 3] * l['pos']
            q0 = quat[b[2]].copy(); self._solve(M, b, p, kp, kd); M[b[2]][:, :3] = tgt[:, :3]
            self._back(M, pos, quat, b); quat[b[2]] = slerp(quat[b[2]][None], q0[None], l['local_q'])[0]
        return pos, quat

    def _rules(self, seq, cycle, params, weight, rules):
        """AddDependencies: the sequence's touch / release rules per chain"""
        an = self._anims(seq, params); rs = [(w, a, seq.f.ikrules(a)) for a, w in an]
        if not rs or not rs[0][2] or any(len(r[2]) != len(rs[0][2]) for r in rs): return
        for k in range(len(rs[0][2])):
            rr = [(w, a, r[k]) for w, a, r in rs]; r0 = rr[0][2]
            st, pk, tl, en = (sum(w * r[n] for w, a, r in rr) for n in ('start', 'peak', 'tail', 'end')); c = cycle
            if en > 1 and c < st: c += 1
            if c < st or c > en: continue
            rw = 1.0
            if c < pk and pk != st: rw = (c - st) / (pk - st)
            elif c > tl and en != tl: rw = (en - c) / (en - tl)
            rw = 3 * rw * rw - 2 * rw ** 3
            if rw <= 0.001 or r0['chain'] >= len(self.f.chains) or r0['type'] not in (1, 4): continue
            tgt = None
            if r0['type'] == 1:
                b = self.low.get(seq.f.names[r0['bone']].lower(), -1) if r0['bone'] >= 0 else -1
                if r0['bone'] >= 0 and b < 0: continue
                P = np.zeros(3); Q = np.zeros(4)
                for w, a, r in rr:
                    e = seq.f.ikerror(r, a, c)
                    if e is None: break
                    P += e[0] * w; Q += e[1] * (w if Q @ e[1] >= 0 else -w)
                else: tgt = (b, P, qnorm(Q))
                if tgt is None: continue
            if weight * rw > 0.999:
                rules[r0['chain']] = []
                if r0['type'] == 4: continue
            rules.setdefault(r0['chain'], []).append((r0['type'], weight * rw, tgt))

    def _solve_rules(self, pos, quat, rules):
        pos, quat = pos.copy(), quat.copy()
        for ch in range(len(self.f.chains)):
            if not rules.get(ch): continue
            M = self.local_world(pos, quat); b, kp, kd = self._knee(M, ch); tot = 0.0; P = np.zeros(3); Q = np.array([0, 0, 0, 1.])
            for ty, w, t in rules[ch]:
                T = M[b[2]] if ty == 4 else mul34(M[t[0]], mat34(qmat(t[2]), t[1])) if t[0] >= 0 else mat34(qmat(t[2]), t[1])
                tot = tot * (1 - w) + w; P = P * (1 - w) + T[:, 3] * w; Q = slerp(Q[None], matq(T[:, :3])[None], w)[0]
            if tot > 0 and self._solve(M, b, P, kp, kd): M[b[2]][:, :3] = qmat(Q); self._back(M, pos, quat, b)
        return pos, quat

    # ------------------------------------------------------------ a whole pose
    def pose(self, name, cycle=0.0, params=None, time=None, ik=True, layers=(), autoplay=True):
        """sequence -> auto layers -> gesture layers [(sequence, cycle, weight)] -> autoplay sequences between the autoplay IK locks -> IK rules.
        time: seconds, for REALTIME autoplay sequences (default 0). ik False: no locks and rules; autoplay False: without proportions."""
        params = {k.lower(): v for k, v in (params or {}).items()}; rules = {}
        s = self.seqs.get(name.lower())
        if s is None: raise KeyError('%s has no sequence %s%s' % (self.f.path, name, ' (missing %s)' % self.missing if self.missing else ''))
        P, Q = self.accumulate(self.f.pos.copy(), self.f.quat.copy(), s, cycle, params, 1.0, rules)
        for nm, c, w in layers: P, Q = self.accumulate(P, Q, self.seqs[nm.lower()], c, params, w, rules)
        if autoplay:
            locks = self._locks(P, Q, self.autolocks) if ik and self.autolocks else []
            for a in self.autoplay:
                P, Q = self.accumulate(P, Q, a, 0.0, params, 1.0, None)
            if locks: P, Q = self._solve_locks(P, Q, locks)
        if ik and rules: P, Q = self._solve_rules(P, Q, rules)
        return P, Q

    def world(self, pos, quat, merged=None, root=None):
        """bone -> world. merged {bone index: 3x4}: bonemerged bones (they win over everything, the game's order); then helper bones; then parent chain"""
        L = mat34(qmat(quat), pos); M = np.zeros((self.n, 3, 4)); merged = merged or {}
        for i, p in enumerate(self.parent):
            if i in merged: M[i] = merged[i]; continue
            if self.f.proc[i][0] == 2:
                r = self._quatinterp(i, M)
                if r is not None: M[i] = r; continue
            M[i] = (L[i] if root is None else mul34(root, L[i])) if p < 0 else mul34(M[p], L[i])
        return M

    def _quatinterp(self, i, M):
        d = self.f.d; o = self.f.proc[i][1]; ctl, nt, ti = struct.unpack_from('<iii', d, o); cp = self.parent[ctl]
        if cp < 0 or not nt: return None
        q = matq((inv34(M[cp])[:, :3] @ M[ctl][:, :3])); tr = [struct.unpack_from('<f4f3f4f', d, o + ti + 48 * k) for k in range(nt)]
        w = np.array([max(0.0, 1 - 2 * np.arccos(min(1.0, abs(np.dot(t[1:5], q)))) * t[0]) for t in tr])
        if w.sum() <= 0.001: p, r = np.array(tr[0][5:8]), np.array(tr[0][8:12])
        else:
            w /= w.sum(); p = np.zeros(3); r = np.zeros(4)
            for x, t in zip(w, tr):
                if x: tq = np.array(t[8:12]); p += x * np.array(t[5:8]); r += x * (tq if r @ tq >= 0 else -tq)
            r = qnorm(r)
        return mul34(M[self.parent[i]], mat34(qmat(r), p))

    def skin(self, M): return mul34(M, self.f.p2b)


if __name__ == '__main__':
    sys.stdout.reconfigure(errors='replace')
    f = AnimFile(sys.argv[1]); pat = sys.argv[2:]
    print('%d bones, %d anims, %d seqs, includes %s, params %s, chains %s, autolocks %s, blocks %d' % (len(f.names), len(f.anims), len(f.seqs), f.includes,
          [(p['name'], p['start'], p['end']) for p in f.params], [(c['name'], [f.names[l[0]] for l in c['links']]) for c in f.chains], f.autolocks, len(f.blocks)))
    for q in f.seqs:
        if pat and q['name'] not in pat: continue
        print(q['name'], q['act'], [k for k, v in SEQ.items() if q['flags'] & v], 'blend', q['group'], [f.params[p]['name'] if p >= 0 else None for p in q['param']],
              'layers', [(f.seqs[l['seq']]['name'], hex(l['flags']), l['start'], l['peak'], l['tail'], l['end']) for l in q['layers']], 'locks', q['iklocks'])
        if pat:
            for ai in q['anim'].ravel():
                a = f.anims[ai]; print('    anim', a['name'], a['fps'], a['frames'], hex(a['flags']), 'block', a['block'], 'sec', a['secf'], 'nlh', a['nlh'],
                      'ik', [(IK_NAMES.get(r['type'], r['type']), f.chains[r['chain']]['name'], f.names[r['bone']] if r['bone'] >= 0 else -1, r['slot'], np.round(r['pos'], 2).tolist(), round(r['start'], 2), round(r['peak'], 2), round(r['tail'], 2), round(r['end'], 2)) for r in f.ikrules(ai)])
