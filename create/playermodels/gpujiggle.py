"""gpujiggle: Source 1 jiggle bones ("jigglebones") stepped on the GPU, many timelines in one compute dispatch.

The model (Valve's Source 1 jigglebone, as a vmdl JiggleBone describes it; float32 here):
  every simulated joint has a tip `length` along its x axis. Each substep (dt seconds) the tip is pulled back towards where the
  joint's parent carries it (the goal) by springs in the joint's frame G = Rw A Rb: along x (only with allow_flex_length), yaw (y)
  and pitch (z), each with stiffness and damping; gravity pulls it down by tip_mass. The new tip is then held inside the angle
  limit (a cone of half-angle angle_limit round the goal direction) and the yaw / pitch limits (min/max degrees of the tip's
  direction in the joint frame), put back at `length` from the joint (or left at its distance with allow_flex_length), and the
  part of the velocity that pushed into a limit is removed. The joint turns by the rotation taking its x axis onto the tip.
  jiggle_type 0 joints are rigid (they follow their parent). Joints given no parameters ("static sag") turn from where their
  parent carries them towards "down" by `sag` of the gap, at most sag_limit degrees; with the step's move flag set, "down"
  leans back by `lag` (a trailing chain while running). Static joints are not stepped in time; they are there so simulated
  joints below them get the right parent.
  The simulation runs in world space: the character's model space is placed in the world by W (turn by yaw degrees about z,
  then move by (x, y)), so running, stopping and turning swing the tips. The output rotations are in model space.
  This is the same maths as cs2view.JiggleSim (create/playermodels/cs2view.py), the float64 CPU reference.

API (numpy in, numpy out; nothing here knows about DMX, vmdl or cs2view):
  forest = Forest(parent, Rb, tb, params, sag_limit=None)
      parent  (N,) int: parent index within the forest, -1 for a root; parents before children (parents-first order)
      Rb, tb  (N,3,3), (N,3): bind rotation and bind position of each joint in model space
      params  N entries: a dict of vmdl JiggleBone keys (jiggle_type, length, tip_mass, along_/yaw_/pitch_stiffness and _damping,
              allow_flex_length, has_angle_constraint + angle_limit, has_yaw_constraint + min_yaw/max_yaw, has_pitch_constraint +
              min_pitch/max_pitch; missing keys take Source's defaults as cs2view does), or None for a static-sag joint
      sag_limit (N,) degrees for the static-sag joints (default 30)
      forest.roots: indices of the root joints; a timeline gives each root its parent's transform, in this order
  tl = Timeline(A, b, yaw, xy, move=None, record=None, state=None)
      S steps (one per frame, e.g. 60 Hz); each step runs `substeps` substeps of dt with that step's inputs
      A (S,R,3,3), b (S,R,3): the skinning transform (skinned = A @ v + b) of each root's parent at each step, model space.
              Broadcastable: (R,3,3) / (R,3) for a still pose
      yaw (S,) degrees, xy (S,2): the world placement W of the model at each step
      move (S,) bool: the static-sag "running" flag; record (S,) bool: which steps to output (default: the last)
      state: a previous Result's .state, to carry on from it (None: every tip starts at its goal, at rest)
  sim = JiggleGPU(ctx=None)          its own moderngl standalone context (OpenGL 4.3), or an existing ctx of version >= 4.3.
      Creating a standalone context leaves it current, so any other moderngl context in the process must be entered
      (`with ctx:`) around its own work, as cs2view's renderer does; this module enters its own every time.
  results = sim.run([(forest, tl), ...], substeps=2, dt=1/120, sag=0.85, lag=0.8)
      one dispatch, one work group per timeline; jobs may share a forest. Each Result has
      .rot (n_recorded, N, 3, 3) float32: per recorded step, each joint's model-space turn Rm (its transform M = Rm @ A_parent;
           rigid joints the identity, static-sag joints their sag turn), forest order
      .state (tip (N,3), vel (N,3), live (N,) bool) after the last step, world space: pass it as Timeline(state=...) to continue
  Joint transform at a step, as a skinning matrix: pos = A_p @ tb + b_p, M = Rm @ A_p, b = pos - M @ tb, with (A_p, b_p) the
  parent's (the timeline's A, b for a root).

float32: the shader keeps positions relative to the model's place in the world at each step (the moves between steps come in as
float64 differences), so precision doesn't fall off as the model runs away from the origin; f (the joint's x axis) is normalised
before use, and the push into the limits is worked out from the limited direction rather than as a difference of positions. All
three are the same in exact maths and were needed to match the float64 reference (see the comments in the shader); with them the
parity test (test_gpujiggle.py) holds every recorded turn within a few thousandths of a degree on average. Some settings are
chaotic (a short, heavy tip pressed against a narrow cone: jinx_arcane's straps, where the float64 reference itself moves 0.24 degrees
when 1e-12 u of noise is added to its tips): no other arithmetic follows such a joint step for step, only in kind.

Example (a two-joint tail hanging from a still parent, then running along x for a second):
  import numpy as np, gpujiggle
  p = {'length': 10.0, 'tip_mass': 50.0, 'yaw_stiffness': 50.0, 'yaw_damping': 5.0, 'pitch_stiffness': 50.0,
       'pitch_damping': 5.0, 'has_angle_constraint': True, 'angle_limit': 40.0}
  fo = gpujiggle.Forest([-1, 0], [np.eye(3)] * 2, [[0, 0, 40], [10, 0, 40]], [p, p])
  S = 60; tl = gpujiggle.Timeline(np.eye(3)[None], np.zeros((1, 3)), np.zeros(S), np.c_[np.arange(S) * 4.0, np.zeros(S)],
                                  record=np.ones(S, bool))
  rot = gpujiggle.JiggleGPU().run([(fo, tl)])[0].rot          # (60, 2, 3, 3): each joint's turn at each step

GPU layout: each work group walks its timeline's steps inside the shader; the joints are reordered by depth so each level is a
contiguous range, a thread per joint within a level, barrier() between levels (std430 buffers, every vec3 padded to a vec4).
"""
import numpy as np

SIM, SAG, RIGID = 0, 1, 2
F_FLEX, F_ANGLE, F_YAW, F_PITCH = 1, 2, 4, 8
LOCAL = 64

SHADER = """#version 430
layout(local_size_x = %(LOCAL)d) in;
struct Joint { vec4 rb0, rb1, rb2, tbL; ivec4 info; vec4 k0, k1, lim, yaw, pitch; };
// info: kind, parent (forest-local, depth order), root slot, flags; tbL.w: length; k0: along s/d, yaw s/d;
// k1: pitch s/d, tip_mass, sag limit (rad); lim: cos(limit) test value, cos, sin; yaw/pitch: min, max (deg), tan(min), tan(max)
struct Job { ivec4 a, b, c; };
// a: joint offset, joints, state offset, roots; b: step offset, steps, root-transform offset, output offset; c: level offset, levels
layout(std430, binding = 0) readonly buffer Joints { Joint J[]; };
layout(std430, binding = 1) readonly buffer Jobs { Job jobs[]; };
layout(std430, binding = 2) readonly buffer Levels { int lev[]; };
layout(std430, binding = 3) readonly buffer Steps { vec4 stp[]; };      // cos yaw, sin yaw, the move in x, y since the last step
layout(std430, binding = 4) readonly buffer StepI { ivec4 sti[]; };     // move, output slot (-1: none)
layout(std430, binding = 5) readonly buffer Roots { vec4 rab[]; };      // per step per root: A's columns, b
layout(std430, binding = 6) coherent buffer State { vec4 st[]; };       // per job joint: tip (w: live), vel
layout(std430, binding = 7) coherent buffer Scratch { vec4 sc[]; };     // per job joint: M's columns, b
layout(std430, binding = 8) writeonly buffer Out { vec4 o[]; };         // per recorded step per joint: Rm's columns
uniform float dt, sagk; uniform int substeps; uniform vec3 gstill, gmove;

mat3 skew(vec3 k) { return mat3(vec3(0., k.z, -k.y), vec3(-k.z, 0., k.x), vec3(k.y, -k.x, 0.)); }

mat3 rot(vec3 u, vec3 v) {                 // the turn taking unit u onto unit v (cs2view._rot)
    vec3 k = cross(u, v); float sn = length(k), cs = dot(u, v);
    if (sn < 1e-9) return mat3(1.);
    mat3 K = skew(k / sn); return mat3(1.) + sn * K + (1. - cs) * (K * K);
}

vec3 toward(vec3 f, vec3 d, float cl, float sl) {   // JiggleSim._toward: f turned towards d by the limit
    d = d / max(length(d), 1e-9); vec3 k = cross(f, d); float sn = length(k);
    if (sn < 1e-9) return f;
    k = k / sn; return f * cl + cross(k, f) * sl;
}

void joint(int i, Job jb, int k, int sub, vec4 W, ivec4 si) {
    Joint jt = J[jb.a.x + i];
    int p = jt.info.y, q;
    mat3 A; vec3 b;
    if (p < 0) { q = (jb.b.z + k * jb.a.w + jt.info.z) * 4; }
    else { q = (jb.a.z + p) * 4; }
    if (p < 0) { A = mat3(rab[q].xyz, rab[q + 1].xyz, rab[q + 2].xyz); b = rab[q + 3].xyz; }
    else { A = mat3(sc[q].xyz, sc[q + 1].xyz, sc[q + 2].xyz); b = sc[q + 3].xyz; }
    mat3 Rb = mat3(jt.rb0.xyz, jt.rb1.xyz, jt.rb2.xyz); vec3 tb = jt.tbL.xyz;
    vec3 pos = A * tb + b;
    mat3 Rm = mat3(1.), M;
    int kind = jt.info.x, fl = jt.info.w;
    if (kind == 1) {                                     // static sag (cs2view skin_transforms, gmJ_ without parameters)
        vec3 u = A * Rb[0]; vec3 g = si.x != 0 ? gmove : gstill;
        vec3 kx = cross(u, g); float sn = length(kx);
        float ang = atan(sn, dot(u, g)); float th = min(jt.k1.w, ang * sagk);
        if (!(sn < 1e-9 || th <= 0.)) { mat3 K = skew(kx / sn); Rm = mat3(1.) + sin(th) * K + (1. - cos(th)) * (K * K); }
        M = Rm * A;
    } else if (kind == 2) {
        M = A;
    } else {
        mat3 Rw = mat3(vec3(W.x, W.y, 0.), vec3(-W.y, W.x, 0.), vec3(0., 0., 1.));
        mat3 G = Rw * A * Rb; mat3 Gt = transpose(G);
        // f is G's x axis, a unit vector; normalised here because in float32 a parent's turn that is 1e-7 short of unit length made
        // rot() 1e-7 short again (1 - cs too large), so M = Rm A shrank by about twice as much at every level of a chain
        // (2.9e-5 at the 9th joint of scp_5's tail, the mesh drawn smaller and the next goal pulled in). Exact maths: no change.
        vec3 f = normalize(G[0]);
        // positions are kept relative to the model's place in the world at this step (Tw), not in world units: the same maths
        // (only differences of positions are used), and float32 then resolves 1e-5 u however far the model has run
        vec3 base = Rw * pos;
        float L = jt.tbL.w; vec3 goal = base + L * f;
        int s = (jb.a.z + i) * 2;
        vec4 s0 = st[s]; vec3 tip = s0.xyz, vel = st[s + 1].xyz;
        if (s0.w == 0.) { tip = goal; vel = vec3(0.); }
        else if (sub == 0) tip -= vec3(W.z, W.w, 0.);      // the world moved the model by (W.z, W.w) since the last step
        bool flex = (fl & 1) != 0;
        vec3 e = Gt * (goal - tip), v = Gt * vel;
        vec3 a = vec3(flex ? jt.k0.x * e.x - jt.k0.y * v.x : 0., jt.k0.z * e.y - jt.k0.w * v.y, jt.k1.x * e.z - jt.k1.y * v.z);
        vec3 acc = G * a - vec3(0., 0., jt.k1.z);
        vel = vel + acc * dt; vec3 t0 = tip + vel * dt;
        vec3 rel = t0 - base; float n = length(rel); vec3 d0 = rel / max(n, 1e-9), d = d0; bool held = false;
        if ((fl & 2) != 0 && dot(d, f) < jt.lim.x) { d = toward(f, rel, jt.lim.y, jt.lim.z); held = true; }
        vec3 dl = Gt * d;
        if ((fl & 4) != 0) {
            float a_ = degrees(atan(dl.y, dl.x)); float c = min(max(a_, jt.yaw.x), jt.yaw.y);
            if (c != a_) { dl.y = (c == jt.yaw.y ? jt.yaw.w : jt.yaw.z) * dl.x; dl = dl / length(dl); held = true; }
        }
        if ((fl & 8) != 0) {
            float a_ = degrees(atan(dl.z, dl.x)); float c = min(max(a_, jt.pitch.x), jt.pitch.y);
            if (c != a_) { dl.z = (c == jt.pitch.y ? jt.pitch.w : jt.pitch.z) * dl.x; dl = dl / length(dl); held = true; }
        }
        d = G * dl;
        float len = flex ? n : L;
        tip = base + d * len;
        // off = t0 - tip, the push into the limits. With no limit hit it is exactly (n - len) d0: zero for a flexible tip. As a
        // float32 difference of positions it was ~1e-5 u of rounding in a random direction, over JiggleSim's 1e-9 threshold,
        // and the velocity along it was removed (Bismarck's 217 u flexible hair: 16 degrees off in 96 steps).
        vec3 off = held ? rel - d * len : (n - len) * d0; float on = length(off);
        if (on > 1e-9) { vec3 kk = off / on; vel = vel - max(0., dot(vel, kk)) * kk; }
        st[s] = vec4(tip, 1.); st[s + 1] = vec4(vel, 0.);
        vec3 dd = d * len; dd = dd / max(length(dd), 1e-9);    // tip - base
        mat3 R = rot(f, dd);
        Rm = transpose(Rw) * R * Rw;
        M = Rm * A;
    }
    q = (jb.a.z + i) * 4;
    sc[q] = vec4(M[0], 0.); sc[q + 1] = vec4(M[1], 0.); sc[q + 2] = vec4(M[2], 0.); sc[q + 3] = vec4(pos - M * tb, 0.);
    if (sub == substeps - 1 && si.y >= 0) {
        int r = (jb.b.w + si.y * jb.a.y + i) * 3;
        o[r] = vec4(Rm[0], 0.); o[r + 1] = vec4(Rm[1], 0.); o[r + 2] = vec4(Rm[2], 0.);
    }
}

void main() {
    Job jb = jobs[gl_WorkGroupID.x];
    int lid = int(gl_LocalInvocationID.x);
    for (int k = 0; k < jb.b.y; k++) {
        vec4 W = stp[jb.b.x + k]; ivec4 si = sti[jb.b.x + k];
        for (int sub = 0; sub < substeps; sub++) {
            for (int l = 0; l < jb.c.y; l++) {
                int e = lev[jb.c.x + l + 1];
                for (int i = lev[jb.c.x + l] + lid; i < e; i += %(LOCAL)d) joint(i, jb, k, sub, W, si);
                memoryBarrierBuffer(); barrier();
            }
        }
    }
}
""" % {'LOCAL': LOCAL}


def _f(p, k, d):
    return float(p.get(k, d))


class Forest:
    """jiggle joints in parents-first order (see the module docstring)"""
    def __init__(self, parent, Rb, tb, params, sag_limit=None):
        parent = np.asarray(parent, int); N = len(parent)
        self.N = N; self.parent = parent
        self.Rb = np.asarray(Rb, float).reshape(N, 3, 3); self.tb = np.asarray(tb, float).reshape(N, 3)
        self.params = list(params)
        sag_limit = np.full(N, 30.0) if sag_limit is None else np.asarray(sag_limit, float)
        depth = np.zeros(N, int)
        for i, p in enumerate(parent):
            if p >= i: raise ValueError('joint %d: parent %d is not before it (parents-first order)' % (i, p))
            depth[i] = depth[p] + 1 if p >= 0 else 0
        self.roots = [i for i in range(N) if parent[i] < 0]
        self.order = np.argsort(depth, kind='stable')          # GPU order: by depth (each level contiguous)
        inv = np.empty(N, int); inv[self.order] = np.arange(N)
        self.levels = np.searchsorted(depth[self.order], np.arange(depth.max() + 2 if N else 1)).astype(np.int32)
        rslot = {r: k for k, r in enumerate(self.roots)}
        rec = np.zeros((N, 40), np.float32); info = rec[:, 16:20].view(np.int32)     # one struct Joint (10 vec4) per joint
        for gi, i in enumerate(self.order):
            p = self.params[i]; r = rec[gi]
            R = self.Rb[i]
            r[0:3], r[4:7], r[8:11] = R[:, 0], R[:, 1], R[:, 2]
            r[12:15] = self.tb[i]
            par = int(inv[parent[i]]) if parent[i] >= 0 else -1
            if p is None:
                info[gi] = (SAG, par, rslot.get(i, -1), 0)
                r[27] = np.radians(sag_limit[i])
                continue
            kind = RIGID if _f(p, 'jiggle_type', 1.0) == 0.0 else SIM
            r[15] = max(_f(p, 'length', 10.0), 0.5)
            fl = 0
            if p.get('allow_flex_length'): fl |= F_FLEX
            if p.get('has_angle_constraint') and 'angle_limit' in p:
                fl |= F_ANGLE; lim = np.radians(float(p['angle_limit']))
                # JiggleSim: arccos(d.f) > lim; the same test as d.f < cos(lim) for lim in [0, pi] (never past pi, always below 0)
                r[28] = -2.0 if lim >= np.pi else 2.0 if lim < 0 else np.cos(lim); r[29], r[30] = np.cos(lim), np.sin(lim)
            for ax, flag, o in (('yaw', F_YAW, 32), ('pitch', F_PITCH, 36)):
                if p.get('has_%s_constraint' % ax): fl |= flag
                mn, mx = _f(p, 'min_' + ax, -180.0), _f(p, 'max_' + ax, 180.0)
                r[o:o + 4] = (mn, mx, np.tan(np.radians(mn)), np.tan(np.radians(mx)))
            info[gi] = (kind, par, rslot.get(i, -1), fl)
            r[20:24] = (_f(p, 'along_stiffness', 100.0), _f(p, 'along_damping', 0.0), _f(p, 'yaw_stiffness', 100.0), _f(p, 'yaw_damping', 0.0))
            r[24:27] = (_f(p, 'pitch_stiffness', 100.0), _f(p, 'pitch_damping', 0.0), _f(p, 'tip_mass', 0.0))
        self.record = rec
        self.inv = inv


class Timeline:
    """one run of S steps over a forest (see the module docstring)"""
    def __init__(self, A, b, yaw, xy, move=None, record=None, state=None):
        yaw = np.asarray(yaw, float).reshape(-1); S = len(yaw)
        self.S = S; self.yaw = yaw; self.xy = np.broadcast_to(np.asarray(xy, float), (S, 2))
        A = np.asarray(A, float); b = np.asarray(b, float)
        self.A = A if A.ndim == 4 else np.broadcast_to(A, (S,) + A.shape)
        self.b = b if b.ndim == 3 else np.broadcast_to(b, (S,) + b.shape)
        self.move = np.zeros(S, bool) if move is None else np.broadcast_to(np.asarray(move, bool), (S,))
        if record is None: record = np.arange(S) == S - 1
        self.record = np.asarray(record, bool)
        self.state = state


class Result:
    def __init__(self, rot, state): self.rot, self.state = rot, state


class JiggleGPU:
    """the compute shader and its context (see the module docstring)"""
    def __init__(self, ctx=None):
        import moderngl
        if ctx is not None and ctx.version_code < 430: raise RuntimeError('gpujiggle needs OpenGL 4.3 (compute shaders); ctx is %d' % ctx.version_code)
        self.ctx = ctx if ctx is not None else moderngl.create_standalone_context(require=430)
        with self.ctx:
            self.cs = self.ctx.compute_shader(SHADER)

    def run(self, jobs, substeps=2, dt=1.0 / 120, sag=0.85, lag=0.8):
        """jobs: [(Forest, Timeline)]; returns [Result] in the same order, all from one dispatch"""
        forests, foff, loff, recs, levs = {}, {}, {}, [], []
        nj = nl = 0
        for fo, _ in jobs:
            if id(fo) in forests: continue
            forests[id(fo)] = fo; foff[id(fo)] = nj; loff[id(fo)] = nl
            recs.append(fo.record); levs.append(fo.levels); nj += fo.N; nl += len(fo.levels)
        hdr, stp, sti, rab, st0 = [], [], [], [], []
        soff = soff_steps = roff = ooff = 0
        for fo, tl in jobs:
            R = len(fo.roots)
            if tl.A.shape[1:] != (R, 3, 3) or tl.b.shape[1:] != (R, 3):
                raise ValueError('timeline A/b must give one transform per forest root (%d)' % R)
            nrec = int(tl.record.sum())
            hdr.append([foff[id(fo)], fo.N, soff, R, soff_steps, tl.S, roff, ooff, loff[id(fo)], len(fo.levels) - 1, 0, 0])
            a = np.radians(tl.yaw); mv = np.diff(tl.xy, axis=0, prepend=tl.xy[:1])     # float64 differences: the shader works relative to Tw
            stp.append(np.stack([np.cos(a), np.sin(a), mv[:, 0], mv[:, 1]], 1))
            slot = np.where(tl.record, np.cumsum(tl.record) - 1, -1)
            sti.append(np.stack([tl.move.astype(int), slot, np.zeros(tl.S, int), np.zeros(tl.S, int)], 1))
            m = np.zeros((tl.S, R, 4, 4)); m[:, :, :3, :3] = np.swapaxes(tl.A, -1, -2); m[:, :, 3, :3] = tl.b   # A's columns, then b
            rab.append(m.reshape(-1, 4))
            s = np.zeros((fo.N, 2, 4))
            if tl.state is not None:
                tip, vel, live = tl.state
                s[:, 0, :3] = (np.asarray(tip, float) - [tl.xy[0, 0], tl.xy[0, 1], 0.0])[fo.order]; s[:, 1, :3] = np.asarray(vel)[fo.order]; s[:, 0, 3] = np.asarray(live)[fo.order]
            st0.append(s.reshape(-1, 4))
            soff += fo.N; soff_steps += tl.S; roff += tl.S * R; ooff += nrec * fo.N
        buf = lambda a, dt_='f4': np.ascontiguousarray(np.concatenate(a) if isinstance(a, list) else a, dt_).tobytes() or b'\0' * 16
        gs = np.array([0.0, 0.0, -1.0]); gm = np.array([-lag, 0.0, -1.0]); gm = gm / np.linalg.norm(gm)
        with self.ctx:
            bufs = [self.ctx.buffer(x) for x in (
                buf(recs), buf(np.array(hdr), 'i4'), buf(levs, 'i4'), buf(stp), buf(sti, 'i4'), buf(rab), buf(st0),
                b'\0' * max(16, soff * 64), b'\0' * max(16, ooff * 48))]
            for k, bf in enumerate(bufs): bf.bind_to_storage_buffer(k)
            cs = self.cs
            cs['dt'].value = float(dt); cs['sagk'].value = float(sag); cs['substeps'].value = int(substeps)
            cs['gstill'].value = tuple(gs); cs['gmove'].value = tuple(gm)
            cs.run(len(jobs))
            st = np.frombuffer(bufs[6].read(), np.float32).reshape(-1, 2, 4)
            out = np.frombuffer(bufs[8].read(), np.float32).reshape(-1, 3, 4)
            for bf in bufs: bf.release()
        res = []; soff = ooff = 0
        for fo, tl in jobs:
            nrec = int(tl.record.sum())
            o = out[ooff:ooff + nrec * fo.N].reshape(nrec, fo.N, 3, 4)[:, :, :, :3]
            rot = np.swapaxes(o, -1, -2)[:, fo.inv]               # columns back to matrices, depth order back to forest order
            s = st[soff:soff + fo.N][fo.inv]
            tip = s[:, 0, :3].astype(float) + [tl.xy[-1, 0], tl.xy[-1, 1], 0.0]            # back to world space
            res.append(Result(np.ascontiguousarray(rot), (tip, s[:, 1, :3].astype(float), s[:, 0, 3] != 0)))
            soff += fo.N; ooff += nrec * fo.N
        return res
