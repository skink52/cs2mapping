"""gpujiggle: Source 1 jiggle bones ("jigglebones") stepped on the GPU, many timelines in one compute dispatch.

The model (Valve's Source 1 jigglebone, as a vmdl JiggleBone describes it):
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
      parent  (N,) int: parent index within the forest, -1 for a root; parents before children (parents-first order); N >= 1
      Rb, tb  (N,3,3), (N,3): bind rotation and bind position of each joint in model space
      params  N entries: a dict of vmdl JiggleBone keys (jiggle_type, length, tip_mass, along_/yaw_/pitch_stiffness and _damping,
              allow_flex_length, has_angle_constraint + angle_limit, has_yaw_constraint + min_yaw/max_yaw, has_pitch_constraint +
              min_pitch/max_pitch; missing keys take Source's defaults as cs2view does), or None for a static-sag joint
      sag_limit (N,) degrees for the static-sag joints (default 30)
      forest.roots: indices of the root joints; a timeline gives each root its parent's transform, in this order
  tl = Timeline(A, b, yaw, xy, move=None, record=None, state=None)
      S >= 1 steps (one per frame, e.g. 60 Hz); each step runs `substeps` substeps of dt with that step's inputs
      A (S,R,3,3), b (S,R,3): the skinning transform (skinned = A @ v + b) of each root's parent at each step, model space.
              Broadcastable: (R,3,3) / (R,3) for a still pose
      yaw (S,) degrees, xy (S,2): the world placement W of the model at each step
      move (S,) bool: the static-sag "running" flag; record (S,) bool: which steps to output (default: the last; may be none)
      state: a previous Result's .state, to carry on from it (None: every tip starts at its goal, at rest)
  sim = JiggleGPU(ctx=None, precision='auto')
      its own moderngl standalone context (OpenGL 4.3), or an existing ctx of version >= 4.3. precision: 'fp64' (doubles in the
      shader, GL 4.0 core; matches the float64 reference to rounding), 'fp32', or 'auto' (fp64 if the shader compiles, else fp32);
      sim.precision says which it got. Creating a standalone context leaves it current, so any other moderngl context in the
      process must be entered (`with ctx:`) around its own work, as cs2view's renderer does; this module enters its own every time.
  results = sim.run([(forest, tl), ...], substeps=2, dt=1/120, sag=0.85, lag=0.8)
      one work group per timeline; jobs may share a forest. The steps go in dispatches of at most `max_steps` (sim.max_steps,
      default 240) each, the state staying on the GPU between them, so no dispatch comes near Windows' 2 s GPU timeout. Each
      Result has
      .rot (n_recorded, N, 3, 3) float64: per recorded step, each joint's model-space turn Rm (its transform M = Rm @ A_parent;
           rigid joints the identity, static-sag joints their sag turn), forest order
      .state (tip (N,3), vel (N,3), live (N,) bool) after the last step, world space: pass it as Timeline(state=...) to continue
      run() checks what it reads back (every work group's completion word for that dispatch, the GL error state, every turn finite
      and a rotation): a GPU reset (a Windows TDR, from any process) leaves stale memory that reads back without an error. It
      raises GPUJiggleError then; the caller falls back to the CPU. run([]) returns [].
  Joint transform at a step, as a skinning matrix: pos = A_p @ tb + b_p, M = Rm @ A_p, b = pos - M @ tb, with (A_p, b_p) the
  parent's (the timeline's A, b for a root).

Precision. fp64 (the default on the Arc B580): the whole step in doubles, inputs passed as doubles, and the trigonometry the
reference uses (atan2 for the yaw / pitch limits and the sag angle, sin / cos of the sag turn) done in double too (GLSL has no
double trig: a float first guess refined by Newton steps, and Taylor series), and each step written in the reference's own form
(world positions, the joint's axis as it comes, the push as t0 - tip): a deep chain of near-straight joints doubles rounding at every
level, so even an exact-maths rewrite drifts (yyb_hatsune_miku_10th_an's hair: 2 degrees). It follows the reference to rounding. That
matters: about 5% of the jiggle models have a yaw or pitch bound of exactly 0 degrees with the rest direction on it, and those sit on
a knife edge where float32 rounding of the inputs alone moved the result 4.5 degrees (zenless_zone_zero_ellen). Some settings are
chaotic even so (a short, heavy tip pressed against a narrow cone: jinx_arcane's straps, where the float64 reference itself moves
0.24 degrees when 1e-12 u of noise is added to its tips): no other arithmetic follows those step for step, only in kind.
fp32 (fallback where doubles fail): positions relative to the model's place in the world each step, f normalised, the push into a
limit taken from the limited direction and ignored below float32 resolution, near-antiparallel turns treated as the reference
treats exact ones, the cone test by sine below 90 degrees. Close on most models; the 0-degree-bound ones diverge by degrees.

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
import random
import numpy as np

SIM, SAG, RIGID = 0, 1, 2
F_FLEX, F_ANGLE, F_YAW, F_PITCH = 1, 2, 4, 8
LOCAL = 64


class GPUJiggleError(RuntimeError):
    pass


SHADER = """#version 430
#define FP64 %(FP64)d
layout(local_size_x = %(LOCAL)d) in;
#if FP64
#define R double
#define V3 dvec3
#define V4 dvec4
#define M3 dmat3
#define EPS_ROT 1e-9
#else
#define R float
#define V3 vec3
#define V4 vec4
#define M3 mat3
// float32: a turn between near-antiparallel unit vectors has sn ~1e-7 from rounding alone, where the float64 reference has ~1e-16
// and takes the identity (chloe_skull's straps, clamped to a yaw 0 / pitch 0 corner behind the joint, were drawn turned 180 degrees)
#define EPS_ROT 1e-6
#endif
struct Joint { V4 rb0, rb1, rb2, tbL, k0, k1, lim, yaw, pitch; };
// tbL.w: length; k0: along s/d, yaw s/d; k1: pitch s/d, tip_mass, sag limit (rad); lim: cos(limit) test value, cos, sin, sine test
// (1: below 90 degrees); yaw/pitch: min, max (deg), tan(min), tan(max)
struct Job { ivec4 a, b, c; };
// a: joint offset, joints, state offset, roots; b: step offset, steps, root-transform offset, output offset; c: level offset, levels
layout(std430, binding = 0) readonly buffer Joints { Joint J[]; };
layout(std430, binding = 1) readonly buffer Jobs { Job jobs[]; };
layout(std430, binding = 2) readonly buffer Levels { int lev[]; };
layout(std430, binding = 3) readonly buffer Steps { V4 stp[]; };        // cos yaw, sin yaw, then fp32: the move in x, y since the last step; fp64: x, y
layout(std430, binding = 4) readonly buffer StepI { ivec4 sti[]; };     // move, output slot (-1: none)
layout(std430, binding = 5) readonly buffer Roots { V4 rab[]; };        // per step per root: A's columns, b
layout(std430, binding = 6) coherent buffer State { V4 st[]; };         // per job joint: tip (w: live), vel
layout(std430, binding = 7) coherent buffer Scratch { V4 sc[]; };       // per job joint: M's columns, b
layout(std430, binding = 8) writeonly buffer Out { V4 o[]; };           // per recorded step per joint: Rm's columns
layout(std430, binding = 9) readonly buffer JInfo { ivec4 ji[]; };      // per joint: kind, parent (forest-local, depth order), root slot, flags
layout(std430, binding = 10) writeonly buffer Done { int done[]; };     // per job: nonce + job index once its steps of this dispatch are done
layout(std430, binding = 11) readonly buffer Par { V4 par[]; };         // (dt, sag, 0, 0), "down" still, "down" moving
uniform int substeps, k0, k1, nonce;

#if FP64
// GLSL has no double trigonometry. The reference (numpy) is exact to rounding, and on the 0-degree yaw / pitch bounds a float
// error of 1e-7 is enough to change the result by degrees, so: Taylor series for sin / cos (|x| <= pi here; the first term left
// out is below 1e-16), atan2 as a float first guess refined by two Newton steps.
const double PI_ = 3.14159265358979311600LF, DEG = 57.29577951308232311024LF;
double rsin(double x) { double x2 = x * x, t = 1.LF; for (int n = 14; n >= 1; n--) t = 1.LF - x2 / double((2 * n) * (2 * n + 1)) * t; return x * t; }
double rcos(double x) { double x2 = x * x, t = 1.LF; for (int n = 14; n >= 1; n--) t = 1.LF - x2 / double((2 * n - 1) * (2 * n)) * t; return t; }
double ratan2(double y, double x) {
    if (y == 0.LF) {                                    // numpy: arctan2(+-0, x) is +-0 for x >= 0 and +-pi for x < 0
        bool neg = (unpackDouble2x32(y).y & 0x80000000u) != 0u;
        return x < 0.LF ? (neg ? -PI_ : PI_) : 0.LF;
    }
    double t = double(atan(float(y), float(x)));
    for (int it = 0; it < 2; it++) { double s = rsin(t), c = rcos(t); t += (y * c - x * s) / (x * c + y * s); }
    if (t > PI_) t -= 2.LF * PI_; else if (t < -PI_) t += 2.LF * PI_;
    return t;
}
#else
const float DEG = 57.2957795;
float rsin(float x) { return sin(x); }
float ratan2(float y, float x) { return atan(y, x); }
#endif

M3 skew(V3 k) { return M3(V3(0., k.z, -k.y), V3(-k.z, 0., k.x), V3(k.y, -k.x, 0.)); }

M3 rot(V3 u, V3 v) {                       // the turn taking unit u onto unit v (cs2view._rot)
    V3 k = cross(u, v); R sn = length(k), cs = dot(u, v);
    if (sn < R(EPS_ROT)) return M3(1.);
    M3 K = skew(k / sn); return M3(1.) + sn * K + (R(1) - cs) * (K * K);
}

V3 toward(V3 f, V3 d, R cl, R sl) {        // JiggleSim._toward: f turned towards d by the limit
    d = d / max(length(d), R(1e-9)); V3 k = cross(f, d); R sn = length(k);
    if (sn < R(EPS_ROT)) return f;
    k = k / sn; return f * cl + cross(k, f) * sl;
}

bool outside(V3 d, V3 f, V4 lim) {         // JiggleSim: arccos(d.f) > limit
#if FP64
    return dot(d, f) < lim.x;
#else
    // float32's cosine can't resolve angles under ~0.02 degrees (a limit of 0 let the tip off by that much); the sine can
    if (lim.w > 0.) return dot(d, f) <= 0. || length(cross(d, f)) > lim.z;
    return dot(d, f) < lim.x;
#endif
}

void joint(int i, Job jb, int k, int sub, V4 W, ivec4 si) {
    Joint jt = J[jb.a.x + i]; ivec4 inf = ji[jb.a.x + i];
    int p = inf.y, q;
    M3 A; V3 b;
    if (p < 0) { q = (jb.b.z + k * jb.a.w + inf.z) * 4; A = M3(rab[q].xyz, rab[q + 1].xyz, rab[q + 2].xyz); b = rab[q + 3].xyz; }
    else { q = (jb.a.z + p) * 4; A = M3(sc[q].xyz, sc[q + 1].xyz, sc[q + 2].xyz); b = sc[q + 3].xyz; }
    M3 Rb = M3(jt.rb0.xyz, jt.rb1.xyz, jt.rb2.xyz); V3 tb = jt.tbL.xyz;
    V3 pos = A * tb + b;
    M3 Rm = M3(1.), M;
    int kind = inf.x, fl = inf.w;
    if (kind == 1) {                                     // static sag (cs2view skin_transforms, gmJ_ without parameters)
        V3 u = A * Rb[0]; V3 g = si.x != 0 ? par[2].xyz : par[1].xyz;
        V3 kx = cross(u, g); R sn = length(kx);
        R ang = ratan2(sn, dot(u, g)); R th = min(jt.k1.w, ang * par[0].y);
        if (!(sn < R(1e-9) || th <= R(0))) {
            // 1 - cos(th) written as 2 sin(th/2)^2: Arc's float cos() is 3e-5 off, which left the turn up to 7e-5 short of a rotation
            M3 K = skew(kx / sn); R s = rsin(R(.5) * th); Rm = M3(1.) + rsin(th) * K + R(2) * s * s * (K * K);
        }
        M = Rm * A;
    } else if (kind == 2) {
        M = A;
    } else {
        M3 Rw = M3(V3(W.x, W.y, 0.), V3(-W.y, W.x, 0.), V3(0., 0., 1.));
        M3 G = Rw * A * Rb; M3 Gt = transpose(G);
        // f is G's x axis, a unit vector; normalised here because in float32 a parent's turn that is 1e-7 short of unit length made
        // rot() 1e-7 short again (1 - cs too large), so M = Rm A shrank by about twice as much at every level of a chain
        // (2.9e-5 at the 9th joint of scp_5's tail, the mesh drawn smaller and the next goal pulled in). Exact maths: no change.
        // float64: left as it is, as the reference does. Its length is 1 to a few ulps, but in a deep chain of near-straight joints
        // (yyb_hatsune_miku_10th_an's 15-joint hair, each turned ~1e-6 rad) that rounding doubles at every level, and normalising
        // took the GPU 2 degrees from the reference over the demo while the reference with f normalised followed the GPU to 1e-11
#if FP64
        V3 f = G[0];
#else
        V3 f = normalize(G[0]);
#endif
        // positions are kept relative to the model's place in the world at this step (Tw), not in world units: the same maths
        // (only differences of positions are used), and float32 then resolves 1e-5 u however far the model has run
#if FP64
        V3 base = Rw * pos + V3(W.z, W.w, 0.);            // float64: world positions, as the reference (W.zw: where the model is)
#else
        V3 base = Rw * pos;
#endif
        R L = jt.tbL.w; V3 goal = base + L * f;
        int s = (jb.a.z + i) * 2;
        V4 s0 = st[s]; V3 tip = s0.xyz, vel = st[s + 1].xyz;
        if (s0.w == R(0)) { tip = goal; vel = V3(0.); }
#if !FP64
        else if (sub == 0) tip -= V3(W.z, W.w, 0.);      // the world moved the model by (W.z, W.w) since the last step
#endif
        bool flex = (fl & 1) != 0;
        V3 e = Gt * (goal - tip), v = Gt * vel;
        V3 a = V3(flex ? jt.k0.x * e.x - jt.k0.y * v.x : R(0), jt.k0.z * e.y - jt.k0.w * v.y, jt.k1.x * e.z - jt.k1.y * v.z);
        V3 acc = G * a - V3(0., 0., jt.k1.z);
        R dt = par[0].x;
        vel = vel + acc * dt; V3 t0 = tip + vel * dt;
        V3 rel = t0 - base; R n = length(rel); V3 d0 = rel / max(n, R(1e-9)), d = d0; bool held = false;
        if ((fl & 2) != 0 && outside(d, f, jt.lim)) { d = toward(f, rel, jt.lim.y, jt.lim.z); held = true; }
        V3 dl = Gt * d;
        if ((fl & 4) != 0) {
            R a_ = ratan2(dl.y, dl.x) * DEG; R c = min(max(a_, jt.yaw.x), jt.yaw.y);
            if (c != a_) { dl.y = (c == jt.yaw.y ? jt.yaw.w : jt.yaw.z) * dl.x; dl = dl / length(dl); held = true; }
        }
        if ((fl & 8) != 0) {
            R a_ = ratan2(dl.z, dl.x) * DEG; R c = min(max(a_, jt.pitch.x), jt.pitch.y);
            if (c != a_) { dl.z = (c == jt.pitch.y ? jt.pitch.w : jt.pitch.z) * dl.x; dl = dl / length(dl); held = true; }
        }
        d = G * dl;
        R len = flex ? n : L;
        tip = base + d * len;
        // off = t0 - tip, the push into the limits. With no limit hit it is exactly (n - len) d0: zero for a flexible tip. As a
        // float32 difference of positions it was ~1e-5 u of rounding in a random direction, over JiggleSim's 1e-9 threshold,
        // and the velocity along it was removed (Bismarck's 217 u flexible hair: 16 degrees off in 96 steps). A held tip's push
        // is still such a difference; in float32 one below the positions' resolution is noise and is ignored.
#if FP64
        // float64: every step written as the reference writes it (a different but equal form is a different rounding, and deep
        // chains of near-straight joints double rounding at each level: the result then drifts from the reference by degrees)
        V3 off = t0 - tip; R on = length(off);
        if (on > R(1e-9)) { V3 kk = off / on; vel = vel - max(R(0), dot(vel, kk)) * kk; }
#else
        V3 off = held ? rel - d * len : (n - len) * d0; R on = length(off);
        if (on > 2e-6 * len + 1e-9) { V3 kk = off / on; vel = vel - max(0., dot(vel, kk)) * kk; }
#endif
        st[s] = V4(tip, 1.); st[s + 1] = V4(vel, 0.);
#if FP64
        V3 dd = tip - base; dd = dd / max(length(dd), R(1e-9));
#else
        V3 dd = d * len; dd = dd / max(length(dd), R(1e-9));    // tip - base
#endif
        M3 Rr = rot(f, dd);
        Rm = transpose(Rw) * Rr * Rw;
        M = Rm * A;
    }
    q = (jb.a.z + i) * 4;
    sc[q] = V4(M[0], 0.); sc[q + 1] = V4(M[1], 0.); sc[q + 2] = V4(M[2], 0.); sc[q + 3] = V4(pos - M * tb, 0.);
    if (sub == substeps - 1 && si.y >= 0) {
        int r = (jb.b.w + si.y * jb.a.y + i) * 3;
        o[r] = V4(Rm[0], 0.); o[r + 1] = V4(Rm[1], 0.); o[r + 2] = V4(Rm[2], 0.);
    }
}

void main() {
    Job jb = jobs[gl_WorkGroupID.x];
    int lid = int(gl_LocalInvocationID.x);
    int ke = min(k1, jb.b.y);
    for (int k = k0; k < ke; k++) {
        V4 W = stp[jb.b.x + k]; ivec4 si = sti[jb.b.x + k];
        for (int sub = 0; sub < substeps; sub++) {
            for (int l = 0; l < jb.c.y; l++) {
                int e = lev[jb.c.x + l + 1];
                for (int i = lev[jb.c.x + l] + lid; i < e; i += %(LOCAL)d) joint(i, jb, k, sub, W, si);
                memoryBarrierBuffer(); barrier();
            }
        }
    }
    if (lid == 0) done[gl_WorkGroupID.x] = nonce + int(gl_WorkGroupID.x);
}
"""


def shader(fp64):
    return SHADER % {'LOCAL': LOCAL, 'FP64': int(bool(fp64))}


def _f(p, k, d):
    return float(p.get(k, d))


class Forest:
    """jiggle joints in parents-first order (see the module docstring)"""
    def __init__(self, parent, Rb, tb, params, sag_limit=None):
        parent = np.asarray(parent, int).reshape(-1); N = len(parent)
        if N == 0: raise ValueError('a Forest needs at least one joint')
        self.N = N; self.parent = parent
        self.Rb = np.asarray(Rb, float).reshape(N, 3, 3); self.tb = np.asarray(tb, float).reshape(N, 3)
        self.params = list(params)
        if len(self.params) != N: raise ValueError('params: %d entries for %d joints' % (len(self.params), N))
        sag_limit = np.full(N, 30.0) if sag_limit is None else np.asarray(sag_limit, float)
        depth = np.zeros(N, int)
        for i, p in enumerate(parent):
            if p >= i: raise ValueError('joint %d: parent %d is not before it (parents-first order)' % (i, p))
            depth[i] = depth[p] + 1 if p >= 0 else 0
        self.roots = [i for i in range(N) if parent[i] < 0]
        self.order = np.argsort(depth, kind='stable')          # GPU order: by depth (each level contiguous)
        inv = np.empty(N, int); inv[self.order] = np.arange(N)
        self.levels = np.searchsorted(depth[self.order], np.arange(depth.max() + 2)).astype(np.int32)
        rslot = {r: k for k, r in enumerate(self.roots)}
        rec = np.zeros((N, 36)); info = np.zeros((N, 4), np.int32)     # one struct Joint (9 vec4) per joint; JInfo apart
        for gi, i in enumerate(self.order):
            p = self.params[i]; r = rec[gi]
            R = self.Rb[i]
            r[0:3], r[4:7], r[8:11] = R[:, 0], R[:, 1], R[:, 2]
            r[12:15] = self.tb[i]
            par = int(inv[parent[i]]) if parent[i] >= 0 else -1
            if p is None:
                info[gi] = (SAG, par, rslot.get(i, -1), 0)
                r[23] = np.radians(sag_limit[i])
                continue
            kind = RIGID if _f(p, 'jiggle_type', 1.0) == 0.0 else SIM
            r[15] = max(_f(p, 'length', 10.0), 0.5)
            fl = 0
            if p.get('allow_flex_length'): fl |= F_FLEX
            if p.get('has_angle_constraint') and 'angle_limit' in p:
                fl |= F_ANGLE; lim = np.radians(float(p['angle_limit']))
                # JiggleSim: arccos(d.f) > lim; the same test as d.f < cos(lim) for lim in [0, pi] (never past pi, always below 0)
                r[24] = -2.0 if lim >= np.pi else 2.0 if lim < 0 else np.cos(lim); r[25], r[26] = np.cos(lim), np.sin(lim)
                r[27] = 1.0 if 0 <= lim < np.pi / 2 else 0.0
            for ax, flag, o in (('yaw', F_YAW, 28), ('pitch', F_PITCH, 32)):
                if p.get('has_%s_constraint' % ax): fl |= flag
                mn, mx = _f(p, 'min_' + ax, -180.0), _f(p, 'max_' + ax, 180.0)
                r[o:o + 4] = (mn, mx, np.tan(np.radians(mn)), np.tan(np.radians(mx)))
            info[gi] = (kind, par, rslot.get(i, -1), fl)
            r[16:20] = (_f(p, 'along_stiffness', 100.0), _f(p, 'along_damping', 0.0), _f(p, 'yaw_stiffness', 100.0), _f(p, 'yaw_damping', 0.0))
            r[20:23] = (_f(p, 'pitch_stiffness', 100.0), _f(p, 'pitch_damping', 0.0), _f(p, 'tip_mass', 0.0))
        self.record = rec; self.info = info
        self.inv = inv


class Timeline:
    """one run of S steps over a forest (see the module docstring)"""
    def __init__(self, A, b, yaw, xy, move=None, record=None, state=None):
        yaw = np.asarray(yaw, float).reshape(-1); S = len(yaw)
        if S == 0: raise ValueError('a Timeline needs at least one step')
        self.S = S; self.yaw = yaw; self.xy = np.broadcast_to(np.asarray(xy, float), (S, 2))
        A = np.asarray(A, float); b = np.asarray(b, float)
        self.A = A if A.ndim == 4 else np.broadcast_to(A, (S,) + A.shape)
        self.b = b if b.ndim == 3 else np.broadcast_to(b, (S,) + b.shape)
        self.move = np.zeros(S, bool) if move is None else np.broadcast_to(np.asarray(move, bool), (S,))
        if record is None: record = np.arange(S) == S - 1
        self.record = np.broadcast_to(np.asarray(record, bool), (S,))
        self.state = state


class Result:
    def __init__(self, rot, state): self.rot, self.state = rot, state


class JiggleGPU:
    """the compute shader and its context (see the module docstring)"""
    max_steps = 240

    def __init__(self, ctx=None, precision='auto'):
        import moderngl
        if ctx is not None and ctx.version_code < 430: raise RuntimeError('gpujiggle needs OpenGL 4.3 (compute shaders); ctx is %d' % ctx.version_code)
        if precision not in ('auto', 'fp64', 'fp32'): raise ValueError('precision: auto, fp64 or fp32')
        self.ctx = ctx if ctx is not None else moderngl.create_standalone_context(require=430)
        self.cs = None; err = None
        with self.ctx:
            for fp64 in ((True, False) if precision == 'auto' else (precision == 'fp64',)):
                try: self.cs = self.ctx.compute_shader(shader(fp64)); self.precision = 'fp64' if fp64 else 'fp32'; break
                except Exception as e: err = e
        if self.cs is None: raise err
        self.fdt = 'f8' if self.precision == 'fp64' else 'f4'

    def run(self, jobs, substeps=2, dt=1.0 / 120, sag=0.85, lag=0.8):
        """jobs: [(Forest, Timeline)]; returns [Result] in the same order (see the module docstring)"""
        if not jobs: return []
        fdt = self.fdt; fs = np.dtype(fdt).itemsize
        forests, foff, loff, recs, infos, levs = {}, {}, {}, [], [], []
        nj = nl = 0
        for fo, _ in jobs:
            if id(fo) in forests: continue
            forests[id(fo)] = fo; foff[id(fo)] = nj; loff[id(fo)] = nl
            recs.append(fo.record); infos.append(fo.info); levs.append(fo.levels); nj += fo.N; nl += len(fo.levels)
        hdr, stp, sti, rab, st0 = [], [], [], [], []
        soff = soff_steps = roff = ooff = 0
        for fo, tl in jobs:
            R = len(fo.roots)
            if tl.A.shape[1:] != (R, 3, 3) or tl.b.shape[1:] != (R, 3):
                raise ValueError('timeline A/b must give one transform per forest root (%d)' % R)
            nrec = int(tl.record.sum())
            hdr.append([foff[id(fo)], fo.N, soff, R, soff_steps, tl.S, roff, ooff, loff[id(fo)], len(fo.levels) - 1, 0, 0])
            a = np.radians(tl.yaw); mv = np.diff(tl.xy, axis=0, prepend=tl.xy[:1])     # float64 differences: the shader works relative to Tw
            stp.append(np.stack([np.cos(a), np.sin(a), *((tl.xy[:, 0], tl.xy[:, 1]) if fdt == 'f8' else (mv[:, 0], mv[:, 1]))], 1))
            slot = np.where(tl.record, np.cumsum(tl.record) - 1, -1)
            sti.append(np.stack([tl.move.astype(int), slot, np.zeros(tl.S, int), np.zeros(tl.S, int)], 1))
            m = np.zeros((tl.S, R, 4, 4)); m[:, :, :3, :3] = np.swapaxes(tl.A, -1, -2); m[:, :, 3, :3] = tl.b   # A's columns, then b
            rab.append(m.reshape(-1, 4))
            s = np.zeros((fo.N, 2, 4))
            if tl.state is not None:
                tip, vel, live = tl.state
                s[:, 0, :3] = (np.asarray(tip, float) - (0.0 if fdt == 'f8' else [tl.xy[0, 0], tl.xy[0, 1], 0.0]))[fo.order]; s[:, 1, :3] = np.asarray(vel)[fo.order]; s[:, 0, 3] = np.asarray(live)[fo.order]
            st0.append(s.reshape(-1, 4))
            soff += fo.N; soff_steps += tl.S; roff += tl.S * R; ooff += nrec * fo.N
        buf = lambda a, dt_=fdt: np.ascontiguousarray(np.concatenate(a) if isinstance(a, list) else a, dt_).tobytes() or b'\0' * 32
        gs = np.array([0.0, 0.0, -1.0]); gm = np.array([-lag, 0.0, -1.0]); gm = gm / np.linalg.norm(gm)
        par = np.array([[dt, sag, 0.0, 0.0], [*gs, 0.0], [*gm, 0.0]])
        S = max(tl.S for _, tl in jobs); nb = len(jobs)
        with self.ctx:
            bufs = []
            try:
                for x in (buf(recs), buf(np.array(hdr), 'i4'), buf(levs, 'i4'), buf(stp), buf(sti, 'i4'), buf(rab), buf(st0),
                          b'\0' * max(32, soff * 4 * 4 * fs), b'\0' * max(32, ooff * 3 * 4 * fs), buf(infos, 'i4'), b'\0' * (4 * nb), buf(par)):
                    bufs.append(self.ctx.buffer(x))
                for k, bf in enumerate(bufs): bf.bind_to_storage_buffer(k)
                cs = self.cs
                cs['substeps'].value = int(substeps)
                for k0 in range(0, S, self.max_steps):
                    nonce = random.randrange(1, 1 << 30)
                    cs['k0'].value = k0; cs['k1'].value = k0 + self.max_steps; cs['nonce'].value = nonce
                    cs.run(nb)
                    self.ctx.memory_barrier()        # GL 4.3: shader writes are only sure to be seen by a read-back after this
                    done = np.frombuffer(bufs[10].read(), np.int32)
                    if not np.array_equal(done, nonce + np.arange(nb)):
                        raise GPUJiggleError('the GPU did not finish the jiggle dispatch (steps %d-%d: %d of %d work groups; a GPU reset?)'
                                             % (k0, min(S, k0 + self.max_steps), int((done == nonce + np.arange(nb)).sum()), nb))
                st = np.frombuffer(bufs[6].read(), fdt)[:soff * 8].reshape(-1, 2, 4).astype(float)
                out = np.frombuffer(bufs[8].read(), fdt)[:ooff * 12].reshape(-1, 3, 4).astype(float)
                e = self.ctx.error
                if e != 'GL_NO_ERROR': raise GPUJiggleError('OpenGL error after the jiggle dispatch: %s' % e)
            finally:
                for bf in bufs: bf.release()
        rr = out[:, :, :3]
        bad = not (np.isfinite(st).all() and np.isfinite(rr).all())
        if not bad and len(rr):
            dev = np.abs(np.einsum('nij,nik->njk', rr, rr) - np.eye(3)).max()       # columns as rows: R R^T - I either way
            bad = dev > 1e-3
        if bad: raise GPUJiggleError('the jiggle dispatch read back turns that are not rotations (a GPU reset?)')
        res = []; soff = ooff = 0
        for fo, tl in jobs:
            nrec = int(tl.record.sum())
            o = out[ooff:ooff + nrec * fo.N].reshape(nrec, fo.N, 3, 4)[:, :, :, :3]
            rot = np.swapaxes(o, -1, -2)[:, fo.inv]               # columns back to matrices, depth order back to forest order
            s = st[soff:soff + fo.N][fo.inv]
            tip = s[:, 0, :3] + (0.0 if fdt == 'f8' else [tl.xy[-1, 0], tl.xy[-1, 1], 0.0])            # fp32: back to world space
            res.append(Result(np.ascontiguousarray(rot), (tip, s[:, 1, :3].copy(), s[:, 0, 3] != 0)))
            soff += fo.N; ooff += nrec * fo.N
        return res
