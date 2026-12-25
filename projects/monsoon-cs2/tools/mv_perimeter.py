"""PLAN_SPAWN (22 Dec 2026, job SP3): the base perimeters, gates and spawn screens, placed into the map by mv_places.

    build(W)    called by tools/mv_places.py right after firebase(), camp() (and PT9's cmd_post()), before the clutter and the jungle,
                so every footprint and keep-out here is recorded before the optional dressing looks for room (hand-over H1)

What it builds comes from tools/layout_perim.py (the lines, gates, screens as data, derived from layout.py). Everything structural is
world geometry made here (the wall heights change bay by bay, which a prop cannot follow without stretching): earth berms, bamboo
palisade posts, log revetments, log traverses, timber fire steps, drum-and-PSP revetments; sandbag caps are the stock wall segments
(W.sb_seg). Only the concertina wire is a prop (SP2's tools/p_perim.py `concertina`): with that prop not built, CT-W is left out.

T camp (PAVN): berm + palisade + inner log revetment + player clip on the inner face (nobody climbs it; bullets pass a clip), gates
with bastion posts, fire steps, the spawn screen with its stubs, the camo net, the PT9 covered way, punji outside the berm.
CT firebase: CT-R drum revetment on the pad arc, CT-G gate blast wall, CT-S spawn screen, CT-W concertina, the ct_3 depot (PT9 B).
Every piece is tested against what is already recorded (W.hit_soft, the pit berms, the solid world triangles) and dropped or cut
where it would stand in something; what was dropped is listed (STATS / the printed summary).

Switches: MV_PERIM=0 builds nothing; MV_PERIM_T=0 / MV_PERIM_CT=0 one base only; MV_PERIM_NET=0 no net; MV_PERIM_K1LIP=1 the K1 lip
boulders (A5, off: see k1_lip()).

Gen 10 (job J3, 22 Dec 2026; simulated: harness + check_spawn, nothing seen in game):
- CT-W: the concertina_triple prop is built (tools/p_perim.py, BUILD.md step 1c). The wire's player clip (H4 settled): 140 u over the
  ground (MV_PERIM_WIRE_CLIP), a 6-u wall with a knife-edge ridge on top (73-deg faces: nobody stands on it), along every chain of
  coils from the first coil's outer end to the last one's (a lone coil is clipped too; gen 9 clipped centre to centre only). A crouch
  jump reaches 66 u and a crouch jump off a 40-u kit box 106 u: both under 140. The coils fade out at 3,000-4,200 u (thin wire).
- CT-R: also on the S1b arcs (layout_perim.REV_ARCS_S1B); the firebase bag wall (sandbag_w_h3) and the neighbouring CT-R caps are no
  longer read as blocking (the 'sandbag_' soft prefix never matched a model path), a radius test keeps every piece inside the bags
  instead; more inward / shortened fits; ok() also keeps the piece and its cap out of each parked Apache's placer footprint (O1).
- drum_revet (CT-R, CT screen): the PSP face is the mv_psp tile laid along the face (vertical planks; the old single rusty_metal_1
  plate was world-planar mapped, stretched on a diagonal face), angle-iron pickets every ~64 u in front of it, an earth spill at its
  foot; the sandbag cap is flush with the piece's ends (the gen 9 cap ran 12-14 u past them: the floating end bag), its segments
  overlap 2 u and alternate 0.6 u in height (no coplanar joints, Z5), tag 'wall' (check_play 6 corner-over-a-drop, B2 #9 (a)).
- T berm: one sweep per run on a smoothed line (no back-to-back end caps between 40-point chunks, no folds at bends: Z5) on the
  terrain's mud / grass blend (TER.BLEND_VALLEY) painted mud at the foot to grass on the crest; crib_wall's earth core is one sweep
  (gen 9: a box per 32-u step, coplanar faces at every joint: Z1) on the same blend.
- Nets: a CT net over the CT ring (toward K6), and a second T net toward K3 / K2 (MV_PERIM_NET2=1, off: it changed nothing in
  check_spawn S1c). Neither fits today (the CT net: the antenna mast; see layout_perim NET_T2 / NET_CT for the measured numbers).
- (gen 10 review) CT-W: the coils are checked against everything but each other (reg=False, registered after the loop): they overlap
  8 u by design, so each coil refused the next and the wire came out as 17 lone coils in 17 chains; now 26 coils in 10 chains
  (harness); the warning signs no longer refuse a coil (5 slots): 30 coils in 8 chains, the other 24 slots taken by the
  perimeter bunkers (16), parked vehicles (3), keepouts (4) and one more.

Gen 11 (job G2, 22 Dec 2026; offline renders and checks only, nothing seen in game):
- Every log and post is laid on one strip of the timber TRIM SHEET (Poles; gen 9 / 10 let Hammer's planar uvs run over the whole sheet,
  whose top fifth is a blank pale band: the "see-through gaps" between the T screen's logs and the white post tops were that band).
- T palisade: touching culms (r 6, slant-cut heads) on the four-culm tile mv_bamboo_aged (python tools/mv_tiles.py perim), in place of
  r 8.5 hexagonal pencils; uprights and a rail inside, log-faced berm ends at the gates, the inner revetment in lengths with stakes.
- T screen (crib_wall): end posts that close the joints between pieces, an earth crown and earth banked at the foot.
- CT-R: the pieces that meet are ONE revetment (revet_run: mitred face, no gap at a bend), 2 drums + h1 bags in the middle, stepping
  down to 1 drum, a timber lid and h2 bags at each free end; a run under REV_LONE u is that low all along (gen 10: lone 96-u stacks 45 u over
  the bag wall).
"""
import os, math
from collections import Counter
import numpy as np
import layout as L
import layout_perim as LP

STATS = Counter()
NETWHY = Counter()
LOG = []
BASTION_CLIP = os.environ.get('MV_PERIM_BASTION_CLIP', '1') != '0'      # (playtest 10: written only with MV_INNER_CLIPS) (gen 9, S2 review P3) clip slabs over the T gate bastion tops
BUILT = dict(pieces=[], t_runs=[], gates=[], net=None, nets=[], wire=[])   # (SP3 review) the as-built plan view: out/perimeter.json (radar, check_spawn); gen 10: nets, wire chains
RUST = 'materials/de_overpass/metal/rusty_metal_1.vmat'          # PSP facing and drums (period: PSP planks, dirt-filled 55-gal drums)
BAMBOO = 'materials/wood/hr_w/hr_bamboo_01.vmat'                  # palisade posts and lashing
MODEL = 'models/mv/perim/%s.vmdl'                                 # placer footprint names (not real models: reservations)
PSP_VMAT = 'materials/models/mv/tile/mv_psp.vmat'                 # gen 10: the generated PSP tile (tools/mv_tiles.py psp(): 6 planks over PSP_REP u)
PSP_REP = 228.0                                                   # u per repeat of the PSP tile (p_perim PSP_S: 38-u planks)
WIRE_CLIP_H = float(os.environ.get('MV_PERIM_WIRE_CLIP', '140'))  # gen 10 (H4): the wire clip's top over the ground
WIRE_SIGNS = ('/claymore_sign.vmdl', '/mines_sign.vmdl')          # gen 10 review: footprints a wire coil may stand over
CAP_NUDGE = 3.0                                                   # gen 11: see drum_revet's cap
WIRE_FADE = (3000.0, 4200.0)                                      # gen 10: concertina fade (thin wire is sub-pixel past this)
CULM = 'materials/models/mv/tile/mv_bamboo_aged.vmat'              # gen 11 (G2): four culms side by side (tools/mv_tiles.py bamboo_aged)
CULM_S = 152.0                                                    # u per tile along a culm; a quarter of the tile goes round it
CUT_V, CUT_R, BORE = 0.965, 0.0325, 0.70                          # playtest 10: the drawn cut end in that tile (mv_tiles.bamboo_aged)
INNER_CLIPS = os.environ.get('MV_INNER_CLIPS', '0') == '1'        # playtest 10 (skink52: "the blocking clips ruin immersion"): 1 puts every clip of the camps back
CULM_R, CULM_STEP = 6.0, 10.5                                     # gen 11: palisade culms, r and spacing (they overlap)
# gen 11: mv_places.TIMBER is a trim sheet: (v0, v1) of its weathered strips, (u, v) of its two end-grain rounds (half width TRIM_END_R), in repeats
TRIM = tuple((a / 1024.0, b / 1024.0) for a, b in ((747, 815), (842, 913), (939, 1011), (237, 291), (636, 675)))
TRIM_END, TRIM_END_R = ((0.047, 0.069), (0.141, 0.069)), 0.037
REV_STEP, REV_LONE = 44.0, 150.0                                  # gen 11: CT-R's stepped-down free ends; runs shorter than this stay low
REV_LID = 14.0                                                    # gen 11: timber lid under the bags of CT-R's low parts
CAP_STAGGER = 0.6                                                 # gen 10 (Z5): alternate cap segments this much in z
_CAPK = [0]                                                       # running cap segment count (the stagger alternates along a run)
# keep-outs a required wall does not give way to (they reserve ground for optional dressing only)
SOFT_ALWAYS = ('keepout/zone', 'keepout/road', 'keepout/karst')
_MP = None
_ADDON = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out', 'addon'))


def _mp():
    global _MP
    if _MP is None:
        import mv_places as MP
        _MP = MP
    return _MP


def _P():
    return _mp().P


def _gz(x, y): return L.gz(float(x), float(y))


def _gzv(xs, ys): return L.height(np.asarray(xs, float), np.asarray(ys, float))


# ---------------------------------------------------------------- placement tests
def _fp(a, b, t, z0, z1, kind):
    """oriented footprint of a straight piece a -> b, t thick"""
    c = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0); L_ = math.dist(a, b)
    return dict(c=c, h=(L_ / 2.0, t / 2.0), a=math.atan2(b[1] - a[1], b[0] - a[0]), z=(z0, z1), model=MODEL % kind)


def _hit(W, f, soft):
    """the first recorded footprint f touches, skipping reservations a required wall does not give way to: the soft prefixes, the
    tunnel route cells (32-u keep cells over a gallery: a wall's footing is 12-30 u deep, the galleries run far deeper; the portal
    boxes are larger and still count), the pit boxes (square over a round bag ring: the berm test below is the exact one) and this
    module's own gate lanes"""
    PL = W.PL; seen = set()
    for k in PL._keys(f):
        for idx in PL.grid.get(k, ()):
            if idx in seen: continue
            seen.add(idx); g = PL.items[idx]; m_ = g.get('model', '')
            if m_.startswith(soft): continue
            if m_ == 'keepout/tunnel.vmdl' and max(g['h']) <= 20.0: continue
            if m_ in ('keepout/pit.vmdl', 'keepout/gate.vmdl'): continue
            if PL.overlap(f, g, PL.skip_degenerate): return g
    return None


def blocked(W, a, b, t, z0, z1, kind, soft=(), berm=True, tris=True):
    """does a straight piece a -> b (t thick, z0..z1) stand in anything recorded? -> the reason or None"""
    f = _fp(a, b, t, z0, z1, kind)
    g = _hit(W, f, SOFT_ALWAYS + tuple(soft))
    if g is not None: return 'prop ' + g.get('model', '?').split('/')[-1][:-5]
    n = max(2, int(math.dist(a, b) / 16.0) + 1)
    for k in range(n):
        x = a[0] + (b[0] - a[0]) * k / (n - 1); y = a[1] + (b[1] - a[1]) * k / (n - 1)
        if berm and W.in_berm(x, y, pad=t / 2.0): return 'berm'
        if tris and W.hull_hits(x, y, z0 + 4.0, z1, r=max(t / 2.0 - 2.0, 2.0)): return 'world mesh / clip at (%.0f, %.0f)' % (x, y)
    return None


def _fit_piece(W, a, b, c, t, z_fn, kind, soft=(), radial=(0.0, -20.0, 20.0, -35.0, 40.0), fracs=((0.0, 1.0), (0.2, 1.0), (0.0, 0.8), (0.35, 1.0), (0.0, 0.65), (0.25, 0.75)),
               ok=None):
    """the first version of a piece a -> b that stands clear: moved radially from c by `radial`, then shortened (fracs).
    z_fn(a, b) -> (z0, z1). ok(a, b) -> extra test. -> (a, b) or (None, reason)"""
    why = None
    for fr in fracs:
        for dr in radial:
            def mv(p):
                d = math.dist(p, c) or 1.0
                return (p[0] + (p[0] - c[0]) / d * dr, p[1] + (p[1] - c[1]) / d * dr)
            a0, b0 = mv(a), mv(b)
            a2 = (a0[0] + (b0[0] - a0[0]) * fr[0], a0[1] + (b0[1] - a0[1]) * fr[0]); b2 = (a0[0] + (b0[0] - a0[0]) * fr[1], a0[1] + (b0[1] - a0[1]) * fr[1])
            if math.dist(a2, b2) < 48.0: continue
            if ok is not None and not ok(a2, b2): why = why or 'clearance'; continue
            z0, z1 = z_fn(a2, b2)
            w = blocked(W, a2, b2, t, z0, z1, kind, soft=soft)
            if w is None: return a2, b2
            why = why or w
    return None, why


def reserve(W, a, b, t, z0, z1, kind):
    W.PL.add(_fp(a, b, t, z0, z1, kind))
    if kind != 'T wall':                                          # (the palisade is recorded as its runs, in t_wall)
        BUILT['pieces'].append(dict(kind=kind, a=[round(float(a[0]), 1), round(float(a[1]), 1)], b=[round(float(b[0]), 1), round(float(b[1]), 1)],
                                    t=round(float(t), 1), z=[round(float(z0), 1), round(float(z1), 1)]))


def _put_shape(W, shape, kind, smoothing=None, **kw):
    """kw: W.shape's paint / uvmap (gen 10)"""
    try:
        W.shape(shape, smoothing=smoothing, **kw)
        STATS[kind + ' meshes'] += 1
        return True
    except ValueError as e:
        LOG.append('%s: mesh refused (%s)' % (kind, e)); STATS[kind + ' refused'] += 1
        return False


def _clip_box(W, a, b, t, z0, z1):
    """a player clip slab along a -> b"""
    P = _P(); TER = _mp().TER
    L_ = math.dist(a, b)
    if L_ < 1.0: return
    c = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
    bx = P.box((c[0] - L_ / 2.0, c[1] - t / 2.0, z0), (c[0] + L_ / 2.0, c[1] + t / 2.0, z1), mat=TER.CLIP)
    W.inner_clip(P.rotate_z(bx, math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])), (c[0], c[1], 0.0)))
    STATS['clips' if INNER_CLIPS else 'clip volumes kept for the placing only'] += 1


def _clip_ridge(W, a, b, t, z0, z1, ridge=10.0):
    """(gen 10) a player clip wall along a -> b, t thick, z0..z1, with a knife-edge ridge `ridge` u over z1 (its faces
    atan(2 ridge / t) steep: 73 deg for t 6: nobody stands on the top of a thin clip)"""
    P = _P(); TER = _mp().TER
    if math.dist(a, b) < 1.0: return
    sec = [(-t / 2.0, z0), (t / 2.0, z0), (t / 2.0, z1), (0.0, z1 + ridge), (-t / 2.0, z1)]
    W.inner_clip(P.sweep([(a[0], a[1], 0.0), (b[0], b[1], 0.0)], sec, mat=TER.CLIP))
    STATS['clips' if INNER_CLIPS else 'clip volumes kept for the placing only'] += 1


def _smooth(pts, it=6, w=0.5, cap=10.0):
    """(gen 10) Laplacian smoothing of a 2D polyline, ends fixed, no point moved more than `cap` u: the berm's 160-u-wide section
    folded on itself where the line turns sharply (the scallop joins)"""
    p0 = np.asarray(pts, float); p = p0.copy()
    if len(p) < 3: return [tuple(q) for q in p]
    for _ in range(it):
        q = p.copy(); q[1:-1] = (1 - w) * p[1:-1] + w * 0.5 * (p[:-2] + p[2:]); p = q
    d = p - p0; n = np.linalg.norm(d, axis=1); k = np.minimum(1.0, cap / np.maximum(n, 1e-9))
    p = p0 + d * k[:, None]
    return [tuple(q) for q in p]


def _offset(pts, d):
    """polyline offset by d to the RIGHT of its direction (outward for a ccw camp line)"""
    out = []
    n = len(pts)
    for i in range(n):
        a = pts[max(i - 1, 0)]; b = pts[min(i + 1, n - 1)]
        tx, ty = b[0] - a[0], b[1] - a[1]; l = math.hypot(tx, ty) or 1.0
        out.append((pts[i][0] + ty / l * d, pts[i][1] - tx / l * d))
    return out


def _resample(pts, step):
    out = [pts[0]]; acc = 0.0
    for a, b in zip(pts, pts[1:]):
        L_ = math.dist(a, b); s = step - acc
        while s <= L_:
            out.append((a[0] + (b[0] - a[0]) * s / L_, a[1] + (b[1] - a[1]) * s / L_)); s += step
        acc = (acc + L_) % step
    if math.dist(out[-1], pts[-1]) > step * 0.3: out.append(pts[-1])
    return out


# ---------------------------------------------------------------- generic pieces (world geometry)
class Poles:
    """(gen 11) round logs, posts and culms gathered into one world mesh, each with its own uvs: a log lies along ONE strip of the timber
    trim sheet (its round face folded over the strip four times, so the strip's edge lines never show as seams), its cut ends on the end
    grain; a culm wraps a quarter of the CULM tile, its foot at z0. put() hands World.shape a uv function (per face corner)."""
    def __init__(self, rng):
        self.rng = rng; self.shapes = []; self.at = []; self.n = 0        # at: per vertex (pole, ring, side or -1, distance along)
        self.poles = []                                                   # (sides, mode, strip, u offset, repeats per u along, folds)

    def _add(self, sh, sides, along, tip, mode, strip, r):
        k = len(self.poles); assert len(sh[0]) == len(along) * sides + (1 if tip else 0)
        lo, hi = TRIM[strip % len(TRIM)]; folds = 4 if r >= 4.0 else 2
        rep_ = (hi - lo) * folds / (2.0 * math.pi * r) if mode == 'log' else min(1.0 / CULM_S, 0.92 / max(along[-1], 1.0) if mode == 'culm' else 1.0)        # the same density along as round it (a culm stays under the tile's band of cut ends)
        self.poles.append((sides, mode, strip, float(self.rng.uniform()) if mode == 'log' else 0.0, rep_, folds))
        for i, a in enumerate(along): self.at += [(k, i, j, a) for j in range(sides)]
        if tip: self.at.append((k, len(along), -1, tip))
        self.shapes.append(sh); self.n += len(sh[0])

    def log(self, path3, r, sides=8, mode='log', strip=None):
        """a round log (mode 'culm': a bamboo pole) along a 3D polyline"""
        sec = [(r * math.cos(2 * math.pi * (k + 0.5) / sides), r * math.sin(2 * math.pi * (k + 0.5) / sides)) for k in range(sides)]
        along = [0.0]
        for a, b in zip(path3, path3[1:]): along.append(along[-1] + math.dist(a, b))
        self._add(_P().sweep(path3, sec, mat=_mp().TIMBER if mode == 'log' else CULM), sides, along, None, mode, int(self.rng.randint(0, 40)) if strip is None else strip, r)

    def post(self, x, y, z0, z1, r, tip, sides=8, strip=None):
        """a standing log with an axe-cut point"""
        sh = _P().revolve([(r, 0.0), (r, z1 - z0), (0.0, z1 - z0 + tip)], sides=sides, center=(x, y, z0), mat=_mp().TIMBER)
        self._add(_P().rotate_z(sh, float(self.rng.uniform(0, 45)), (x, y, 0.0)), sides, [0.0, z1 - z0], z1 - z0 + tip, 'log', int(self.rng.randint(0, 40)) if strip is None else strip, r)

    def culm(self, x, y, z0, z1, r, slant, sides=8):
        """a standing bamboo culm, its head cut on a slant (slant u from the middle to the high side), leaning a hair"""
        rot_ = self.rng.uniform(0, 2 * math.pi); phi = self.rng.uniform(0, 2 * math.pi); lx, ly = self.rng.uniform(-1.2, 1.2, 2); v = []
        # (playtest 10) the cut end is open: a rim, the bore's wall and the diaphragm a hand down in it, on the tile's drawn cut (mv_tiles.CUT_V)
        for z, sl, dx, dy, q in ((z0, 0.0, 0.0, 0.0, 1.0), (z1, slant, lx, ly, 1.0), (z1, slant, lx, ly, BORE), (z1 - slant - 3.0, 0.0, lx, ly, BORE * 0.96)):
            for j in range(sides):
                a = rot_ + 2 * math.pi * j / sides; v.append((x + dx + q * r * math.cos(a), y + dy + q * r * math.sin(a), z + q * sl * math.cos(a - phi)))
        self._hollow(v, sides, z1 - z0, r); s0 = len(self.at) - 4 * sides; m_ = min(1.0, 0.92 * CULM_S / (z1 + slant - z0))
        self.at[s0 + sides:s0 + 2 * sides] = [(k_, i_, j_, (v[sides + j_][2] - z0) * m_) for k_, i_, j_, _ in self.at[s0 + sides:s0 + 2 * sides]]        # its height, not the axis': the nodes stay level under the slant (one tile at most: its foot is mud)

    def _hollow(self, v, sides, length, r, mode='culmh'):
        """four rings (foot, outer edge of the cut, bore's edge, bore's floor) -> a hollow culm"""
        f = [[q * sides + j, q * sides + (j + 1) % sides, (q + 1) * sides + (j + 1) % sides, (q + 1) * sides + j] for q in range(3) for j in range(sides)] + [list(range(sides))[::-1], list(range(3 * sides, 4 * sides))]
        self._add((v, f, [CULM] * len(f)), sides, [0.0, length, length, length], None, mode, int(self.rng.randint(0, 4)), r)

    def spike(self, p0, d, length, r, cut=12.0, sides=7):
        """(playtest 10) a punji stake: a bamboo from p0 along d, cut off on a long slant to a hollow point, the pale cut looking the way it points"""
        d = np.asarray(d, float); d = d / np.linalg.norm(d); a = np.cross(d, (0.0, 0.0, 1.0)); a /= max(np.linalg.norm(a), 1e-6); b = np.cross(a, d); p0 = np.asarray(p0, float); v = []
        for q in range(4):
            for j in range(sides):
                w = 2 * math.pi * j / sides; k = (1.0, 1.0, 0.42, 0.36)[q] * r; up = math.sin(w); l = (0.0, length - cut * (0.5 - 0.5 * up), length - cut * (0.5 - 0.31 * up), length - cut - 3.0)[q]
                v.append(tuple(p0 + d * l + a * k * math.cos(w) + b * k * up))
        if np.dot(np.cross(np.subtract(v[1], v[0]), np.subtract(v[sides], v[0])), np.subtract(v[0], p0)) < 0: v = [v[q * sides + (sides - j) % sides] for q in range(4) for j in range(sides)]
        self._hollow(v, sides, length, r, 'spike')

    def uvs(self, v, f):
        """World.shape's uvmap: (u, v) in repeats per face corner. None when the mesh is not the one gathered here (planar then)"""
        if len(v) != self.n: STATS['poles without uvs'] += 1; return None
        out = []
        for fc in f:
            q = [self.at[i] for i in fc]; sides, mode, st, u0, rep_, folds = self.poles[q[0][0]]
            if mode != 'log' and (len({t[1] for t in q}) == 1 or (mode != 'culm' and min(t[1] for t in q) >= 1)):      # on the drawn cut: rim, bore, floor
                if mode == 'spike':                          # a stake's long cut: the straw-pale culm's fibres along it (the drawn round cut would be stretched to stripes)
                    k_ = (1.0, 1.0, 0.42, 0.36); out.append([((1.5 + 0.30 * k_[t[1]] * math.cos(2 * math.pi * t[2] / sides)) / 4.0, 0.60 + 0.055 * k_[t[1]] * math.sin(2 * math.pi * t[2] / sides)) for t in q]); continue
                rad = (1.0, 1.0, BORE, 0.6) if mode == 'culmh' else (1.0,) * 99
                out.append([((st % 4 + 0.5 + 4.0 * CUT_R * rad[t[1]] * math.cos(2 * math.pi * t[2] / sides)) / 4.0, CUT_V + CUT_R * rad[t[1]] * math.sin(2 * math.pi * t[2] / sides)) for t in q]); continue
            if len({t[1] for t in q}) == 1:                                            # a cut end
                cs = [(math.cos(2 * math.pi * t[2] / sides), math.sin(2 * math.pi * t[2] / sides)) for t in q]
                e = TRIM_END[st % 2]; out.append([(e[0] + TRIM_END_R * a, e[1] + TRIM_END_R * b) for a, b in cs])
                continue
            js = [t[2] for t in q if t[2] >= 0]
            wrap = 0 in js and sides - 1 in js
            js_ = [None if t[2] < 0 else t[2] + (sides if wrap and t[2] == 0 else 0) for t in q]
            mid = sum(j for j in js_ if j is not None) / float(len(js)); c = []
            for t, j in zip(q, js_):
                w = (mid if j is None else j) / float(sides)
                if mode == 'log':
                    lo, hi = TRIM[st % len(TRIM)]; w = w * folds; w = abs((w + 1.0) % 2.0 - 1.0)
                    c.append((u0 + t[3] * rep_, lo + (hi - lo) * w))
                else: c.append(((st % 4 + w) / 4.0, t[3] * rep_))
            out.append(c)
        return out

    def put(self, W, kind, smoothing=60.0, solid=True):
        if not self.shapes: return True
        if not solid:
            import vmesh
            v, f, m = _P().merge(*self.shapes); vmesh.mesh_node(vmesh.polymesh_open(v, f, m, uvs=self.uvs(v, f), smooth=smoothing), W.group, bake=True, shadows=True, visexclude=True, physics='none', smoothing=smoothing)
            STATS[kind + ' meshes'] += 1; self.shapes = []; self.at = []; self.poles = []; self.n = 0; return True
        ok = _put_shape(W, _P().merge(*self.shapes), kind, smoothing=smoothing, uvmap=self.uvs); self.shapes = []; self.at = []; self.poles = []; self.n = 0
        return ok


def trim_uvs(v, f):
    """(gen 11) uvs for squared timbers (boxes) on the trim sheet: each face's longest edge along the grain, its width folded over a strip"""
    V = np.asarray(v, float); out = []
    for k, fc in enumerate(f):
        q = V[list(fc)]; e = np.roll(q, -1, 0) - q; l = np.linalg.norm(e, axis=1); i = int(np.argmax(l)); u = e[i] / l[i]
        nn = np.asarray(_P().newell(v, fc), float); w = np.cross(nn / max(float(np.linalg.norm(nn)), 1e-9), u); lo, hi = TRIM[k % len(TRIM)]
        a = q @ u; b = (q - q[0]) @ w; b = b - b.min(); wd = max(float(b.max()), 1e-6); n = max(1, int(round(wd / 14.0)))
        out.append([(float(x) * (hi - lo) / 14.0, float(lo + (hi - lo) * abs((y / wd * n + 1.0) % 2.0 - 1.0))) for x, y in zip(a, b)])
    return out


def _spill(a, b, ux, uy, off, out, wide=13.0, high=9.0, inset=1.0):
    """earth banked against the foot of a straight wall face: off = the face's distance from the line a -> b (+ = left), out = the side it
    slopes down to (+1 = left). (gen 10's strip sloped INTO the wall, so its front was an 8-u kerb)"""
    P = _P(); L_ = math.dist(a, b); nx, ny = -uy, ux; m = max(2, int(L_ / 32.0) + 1)
    p = [(a[0] + ux * (inset + (L_ - 2 * inset) * j / (m - 1)) + nx * off, a[1] + uy * (inset + (L_ - 2 * inset) * j / (m - 1)) + ny * off) for j in range(m)]
    return P.sweep([(q[0], q[1], _gz(*q)) for q in p], [(3.0 * out, -6.0), (-wide * out, -6.0), (-wide * out, -1.0), (3.0 * out, high)], mat=_mp().TER.BLEND_VALLEY)


def crib_wall(W, a, b, top_fn, t, kind, mat=None, earth=True, face_logs=True, rng=None):
    """a log-and-earth revetment a -> b: an earth core (t - 14 thick) faced on both sides with horizontal logs (r 7) to top_fn(x, y),
    vertical retaining posts every 64 u on both faces. Straight; follows the ground along its length (lowest ground under it).
    gen 11 (G2): the logs on their own trim-sheet uvs (Poles), a pair of posts across each end (they close the joint with the next
    piece and hide the core's end), the core's top an earth crown with grass on it, earth banked along both feet."""
    P = _P(); MP = _mp(); TER = MP.TER
    L_ = math.dist(a, b)
    if L_ < 24.0: return False
    rg = np.random.RandomState(int(abs(a[0] * 7.0 + a[1] * 13.0 + b[0] * 3.0)) % 100000)
    ux, uy = (b[0] - a[0]) / L_, (b[1] - a[1]) / L_; nx, ny = -uy, ux
    n = max(2, int(L_ / 32.0) + 1)
    pts = [(a[0] + ux * L_ * k / (n - 1), a[1] + uy * L_ * k / (n - 1)) for k in range(n)]
    g = _gzv([p[0] for p in pts], [p[1] for p in pts])
    tops = [top_fn(p[0], p[1], gg) for p, gg in zip(pts, g)]
    at = lambda s, o: (a[0] + ux * s + nx * o, a[1] + uy * s + ny * o)
    core = None; poles = Poles(rg)
    if earth:
        hw = t / 2.0 - 7.0
        # (gen 10, Z1) the core is ONE sweep along the ground, on the valley mud / grass blend; its end caps stand inside the end posts
        # (gen 10 check_world 15: in the log courses' end planes they z-fought)
        hc = min(float(tp - gg) for tp, gg in zip(tops, g)) - 5.0
        cp_ = [(p[0], p[1], float(gg)) for p, gg in zip(pts, g)]
        cp_[0] = (*at(3.5, 0.0), cp_[0][2]); cp_[-1] = (*at(L_ - 3.5, 0.0), cp_[-1][2])
        core = P.sweep(cp_, [(-hw, -12.0), (hw, -12.0), (hw, hc), (hw * 0.5, hc + 7.0), (-hw * 0.5, hc + 7.0), (-hw, hc)], mat=TER.BLEND_VALLEY)
    if face_logs:
        for sd in (-1.0, 1.0):
            off = sd * (t / 2.0 - 7.0)
            zb = float(np.min(g)) - 6.0; zt = float(np.max(tops))
            z = zb + 7.0
            while z < zt - 4.0:
                # one course: a log along the whole wall at height z, kept to where it stands over the ground and under the top
                ii = [i for i in range(n) if g[i] - 8.0 < z < tops[i] - 4.0]
                if len(ii) >= 2:
                    s0, s1 = L_ * ii[0] / (n - 1) + rg.uniform(1.0, 5.0), L_ * ii[-1] / (n - 1) - rg.uniform(1.0, 5.0); mid = (s0 + s1) / 2.0 + rg.uniform(-0.1, 0.1) * (s1 - s0)
                    bow = rg.uniform(-0.5, 0.5, 2); poles.log([(*at(s0, off), z), (*at(mid, off + bow[0]), z + bow[1]), (*at(s1, off), z)], 7.0 + rg.uniform(0.0, 0.7))
                z += 12.9
            for s in np.linspace(0.0, L_, max(2, int(round(L_ / 64.0)) + 1))[1:-1]:
                p_ = at(s + rg.uniform(-5, 5), off + sd * 7.5); gg = _gz(*p_); poles.post(p_[0], p_[1], gg - 10.0, top_fn(p_[0], p_[1], gg) + rg.uniform(-7.0, 5.0), 5.4, 3.0)
        for s in (4.0, L_ - 4.0):
            for o in (-7.6, 7.6):
                p_ = at(s, o); gg = _gz(*p_); poles.post(p_[0], p_[1], gg - 10.0, top_fn(p_[0], p_[1], gg) + rg.uniform(-2.0, 6.0), 8.0, 3.5, sides=12)
    if not poles.shapes and core is None: return False
    ok = poles.put(W, kind)
    if core is not None:
        ok = _put_shape(W, core, kind + ' core', smoothing=50.0, paint=lambda q: 0.2 if q[2] - _gz(q[0], q[1]) < 40.0 else 0.62 + 0.2 * math.sin(q[0] * 0.05 + q[1] * 0.043)) and ok
        for sd in (-1.0, 1.0):
            try: sp_ = _spill(a, b, ux, uy, sd * t / 2.0, sd, wide=12.0 + rg.uniform(0, 5), high=9.0 + rg.uniform(0, 4), inset=9.0)
            except ValueError: continue
            _put_shape(W, sp_, kind + ' spill', smoothing=50.0, paint=lambda q: 0.15 + 0.2 * max(0.0, math.sin(q[0] * 0.045 + q[1] * 0.06)))
    if ok: reserve(W, a, b, t, float(np.min(g)) - 10.0, float(np.max(tops)), kind)
    return ok


def palisade_wall(W, pts, top_fn, kind, rng, with_berm=True, clip=None, ports=()):
    """the T palisade along a run (ccw: right = outside): berm, bamboo posts on the crest, two lashing rails, horizontal revetment logs
    on the inner face. ports: [(arc from, arc to, sill z, lintel z)] the firing embrasures in it (t_port builds their timber). The inner player clip is
    not written since playtest 10 (World.inner_clip)"""
    P = _P(); MP = _mp(); clip = True if clip is None else clip
    arc_ = np.concatenate([[0.0], np.cumsum([math.dist(a, b) for a, b in zip(pts, pts[1:])])])
    port_at = lambda s_, pad=0.0: next((q for q in ports if q[0] - pad < s_ < q[1] + pad), None)
    if len(pts) < 2: return 0
    g = _gzv([p[0] for p in pts], [p[1] for p in pts])
    shapes = []
    # (SP3 review, 22 Dec) the wall line is fixed by the pads' scallops, so it is not moved round what camp() built first; the camp
    # side is tested HERE, before this run adds its own berm: the inner revetment logs and the inner clip are left out where they
    # would stand in a pit berm (rocket pits 1 and 3, AA pit 2) or a world mesh (the tunnel portal), so no invisible wall stands in a
    # gun pit. Posts are kept and counted; a post on a berm or inside a pit's floor is a layout conflict and is printed as WARN.
    inner = _offset(pts, -26.0) if with_berm else []
    cl = _offset(pts, -36.0) if clip else []
    gi = _gzv([p[0] for p in inner], [p[1] for p in inner]) if inner else []
    floors = [(cx, cy, r_ - hb) for (cx, cy, r_, hb, a0, a1) in getattr(W, 'berms', ())]      # a pit's floor: inside its berm's inner foot
    in_floor = lambda x, y: any(math.hypot(x - cx, y - cy) < rf for cx, cy, rf in floors)
    rev_ok = [not (in_floor(p[0], p[1]) or W.in_berm(p[0], p[1], pad=0.0) or
                   W.hull_hits(p[0], p[1], max(float(a), float(b)) + 2.0, max(float(a), float(b)) + 40.0, r=7.0)) for p, a, b in zip(inner, gi, g)]
    gc = _gzv([p[0] for p in cl], [p[1] for p in cl]) if cl else []
    clip_ok = [not (in_floor(p[0], p[1]) or W.in_berm(p[0], p[1], pad=0.0) or W.hull_hits(p[0], p[1], float(z) + 2.0, float(z) + 190.0, r=2.0))
               for p, z in zip(cl, gc)]
    for p, gg in zip(pts, g):
        if W.in_berm(p[0], p[1], pad=0.0) or W.hull_hits(p[0], p[1], float(gg) + LP.BERM_H + 4.0, float(gg) + LP.BERM_H + LP.PAL_MIN, r=9.0): STATS[kind + ' posts in a berm / mesh (WARN)'] += 1
        if in_floor(p[0], p[1]): STATS[kind + ' posts inside a pit floor (WARN)'] += 1
    STATS[kind + ' revetment samples left out'] += rev_ok.count(False); STATS[kind + ' clip samples left out'] += clip_ok.count(False)
    # berm: inner face vertical at s -20, crest to s +20 at BERM_H, outer face BERM_OUT_DEG down, footing BERM_FOOT under the ground
    run = LP.BERM_H / math.tan(math.radians(LP.BERM_OUT_DEG))
    s_out = 20.0 + run * (LP.BERM_H + LP.BERM_FOOT) / LP.BERM_H
    if with_berm:
        # (gen 10, Z5 + RN H) one sweep per run (gen 9: chunks of 40 points, two coplanar end caps back to back at every joint) along a
        # smoothed line (the section reaches 141 u outward: it folded where the line turns), on the terrain's mud / grass blend
        # painted mud at the foot to grass on the crest (gen 9: flat pale MP.DIRT with a hard line against the valley blend). TER is
        # bound locally (_mp().TER), as _clip_box does
        TER = MP.TER
        sec = [(-20.0, -LP.BERM_FOOT), (s_out, -LP.BERM_FOOT), (20.0, LP.BERM_H), (-20.0, LP.BERM_H)]
        sp = _smooth(pts)
        gs = _gzv([p[0] for p in sp], [p[1] for p in sp])
        path = [(p[0], p[1], float(gg)) for p, gg in zip(sp, gs)]
        def bpaint(q):
            h_ = float(q[2]) - L.gz(float(q[0]), float(q[1]))
            return min(0.85, max(0.08, 0.18 + 0.62 * h_ / LP.BERM_H + 0.1 * math.sin(q[0] * 0.021 + q[1] * 0.017)))
        CH = 400
        if os.environ.get('MV_BANK', '1') == '0':
            for k0 in range(0, len(path) - 1, CH):
                seg = path[k0:k0 + CH + 1]
                if len(seg) >= 2: _put_shape(W, P.sweep(seg, sec, mat=TER.BLEND_VALLEY), kind + ' berm', smoothing=50.0, paint=bpaint)
        else:                                                           # (playtest 10) laid over the real ground, running out into it (mv_bank.py); lower under a firing port
            import mv_bank
            def crest(i):
                h_ = LP.BERM_H
                for (s0, s1, zb, zt) in ports:
                    k_ = min(max(min(arc_[i] - s0, s1 - arc_[i]) / 22.0, 0.0), 1.0); h_ = min(h_, LP.BERM_H + (zb - 8.0 - float(gs[i]) - LP.BERM_H) * k_)
                return h_
            reach = mv_bank.build(W, sp, crest, 53000 + len(pts)); STATS[kind + ' banks'] += 1; LOG.append('%s bank: %d points, foot %.0f..%.0f u out, steepest %.0f deg, %d triangles over 45' % (kind, len(sp), reach.min(), reach.max(), mv_bank.build.stats['steepest'], mv_bank.build.stats['over45']))
    # (gen 11) touching culms along the crest on their own tile (gen 9 / 10: r 8.5 hexagonal pencils every 16 u, planar uvs). Their draws come
    # from a RandomState of their own; the six per old post are still taken from rng, so the punji and the wire after this keep their sequence
    posts = _resample(pts, LP.PAL_POST_STEP); rng.uniform(size=6 * len(posts))
    rg = np.random.RandomState(53101 + len(posts)); line = _resample(pts, CULM_STEP)
    gp = _gzv([p[0] for p in line], [p[1] for p in line]); poles = Poles(rg)
    for i, (p, gg) in enumerate(zip(line, gp)):
        base = gg + (LP.BERM_H if with_berm else 0.0); q_ = port_at(i * CULM_STEP)
        if q_ is not None: base = q_[3] + 13.0; rg.uniform(size=0)                                                     # over an embrasure they stand on its lintel
        q0, q1 = line[max(i - 1, 0)], line[min(i + 1, len(line) - 1)]; l = math.dist(q0, q1) or 1.0; j = rg.uniform(-1.4, 1.4)       # out of line, never apart
        poles.culm(p[0] + (q1[1] - q0[1]) / l * j, p[1] - (q1[0] - q0[0]) / l * j, base - (12.0 + rg.uniform(0.0, 12.0) if q_ is None else rg.uniform(4.0, 9.0)), top_fn(p[0], p[1], gg) - 1.0 + rg.uniform(-6.0, 7.0), CULM_R * rg.uniform(0.96, 1.1), rg.uniform(3.0, 7.5))
        if len(poles.shapes) >= 60: poles.put(W, kind + ' culms')
    poles.put(W, kind + ' culms')
    STATS[kind + ' posts'] += len(line)
    # lashing rails (bamboo) at 30 u over the crest and 24 u under the top outside, and one inside between the culms and the uprights
    for side, frac in ((1.0, 'low'), (1.0, 'high'), (-1.0, 'high')):
        path = []
        for i_, (p, gg) in enumerate(zip(_offset(pts, side * (CULM_R + 2.6)), g)):
            base = gg + (LP.BERM_H if with_berm else 0.0); q_ = port_at(arc_[i_], 24.0)
            path.append((p[0], p[1], (max(base + 30.0, q_[3] + 19.0) if q_ else base + 30.0) if frac == 'low' else top_fn(p[0], p[1], gg) - 34.0))      # (the low rail rises over a firing port's lintel)
        for k0 in range(0, len(path) - 1, 10):                         # poles of about 160 u, end to end
            seg = path[k0:k0 + 11]
            if len(seg) >= 2: poles.log([(q[0], q[1], q[2] + (0.5 if k0 % 20 else -0.5)) for q in seg], 2.7, sides=6, mode='culm')
    poles.put(W, kind + ' rails')
    # uprights behind the culms every ~96 u: heavy posts on the crest's camp side that the rail is lashed to
    for i_, p in enumerate(_resample(_offset(pts, -(CULM_R + 10.0)), 96.0)[1:-1]):
        if port_at((i_ + 1) * 96.0, 14.0): rg.uniform(-6, 8); poles.rng.uniform(size=1); continue
        gg = _gz(*p); base = gg + (LP.BERM_H if with_berm else 0.0); poles.post(p[0], p[1], base - 14.0, top_fn(p[0], p[1], gg) - 20.0 + rg.uniform(-6, 8), 5.6, 4.0)
    # inner revetment: three courses of logs against the berm's vertical inner face (s -26), ground to the crest, in lengths of 6-9
    # samples (96-144 u) with the butts of the courses staggered (gen 9: one 640-u log), stakes in front of them
    if with_berm:
        for zc in (7.0, 20.0, 33.0):
            path = [(p[0], p[1], max(float(gg), float(g0)) + zc) for p, gg, g0 in zip(inner, gi, g)]
            k = nl = 0
            while k < len(path) - 1:
                if not rev_ok[k]: k += 1; continue
                e = k; m = int(rg.randint(4, 7) if k == 0 else rg.randint(6, 10))
                if zc > 30.0 and port_at(arc_[k], 2.0): k += 1; continue                                             # the top course would stand in the embrasure
                while e + 1 < len(path) and rev_ok[e + 1] and e - k < m and not (zc > 30.0 and port_at(arc_[e + 1], 2.0)): e += 1
                # every other log 0.9 u lower: at an inner corner two of one course cross (check_world 15: 107 u2 at (-2979, 2480))
                if e > k: nl += 1; poles.log([(q[0], q[1], q[2] - 0.9 * (nl % 2)) for q in path[k:e + 1]], 6.7 + rg.uniform(-0.2, 0.5))
                k = max(e, k + 1)
        stk = _offset(pts, -34.5)
        for k in range(2, len(inner) - 1, 4):
            if rev_ok[k] and rev_ok[k - 1] and not port_at(arc_[k], 10.0):
                p = stk[k]; gg = _gz(*p)
                if not W.in_berm(p[0], p[1], pad=0.0): poles.post(p[0], p[1], gg - 12.0, max(gg, float(g[k])) + LP.BERM_H + rg.uniform(-4, 5), 3.4, 3.0, sides=8)
        # the berm's cut ends at a gate: logs across them, each as long as the bank is wide at its height, pinned by two stakes (gen 9 / 10:
        # a bare vertical triangle of earth)
        gts = [(q['p'], LP.GATE_W) for q in LP.t_plan()['gates']]
        for e, q in ((0, 1), (-1, -2)):
            if not any(math.dist(pts[e], gt) <= gw for gt, gw in gts): continue
            tx, ty = pts[q][0] - pts[e][0], pts[q][1] - pts[e][1]; l = math.hypot(tx, ty) or 1.0; tx, ty = tx / l, ty / l
            ox, oy = (ty, -tx) if e == 0 else (-ty, tx); ge = float(g[e]); cx, cy = pts[e][0] + tx * 2.5, pts[e][1] + ty * 2.5
            for zc in (6.0, 18.8, 31.6):
                so = (20.0 + (LP.BERM_H - zc) / math.tan(math.radians(LP.BERM_OUT_DEG)) if os.environ.get('MV_BANK', '1') == '0' else mv_bank.width_at(float(reach[e]), LP.BERM_H, zc) + 3.0) + rg.uniform(-2, 6); si = 24.0 + rg.uniform(-2, 3)
                poles.log([(cx - ox * si, cy - oy * si, ge + zc), (cx + ox * so, cy + oy * so, ge + zc - 0.6)], 6.8)
            for so, zt_ in ((-15.0, 43.0), (38.0, 34.0)):
                px, py = cx + ox * so - tx * 9.0, cy + oy * so - ty * 9.0; poles.post(px, py, min(ge, _gz(px, py)) - 12.0, ge + zt_, 4.4, 3.0)
    poles.put(W, kind + ' logs')
    # the inner clip: from under the ground to T_Z + 200 (or 70 over the top) just inside the revetment logs (not in a pit: clip_ok;
    # where it stops the posts still stand >= PAL_MIN over the berm crest, over the jump from a 26-30 u pit berm)
    if clip:
        for k_, (a, b) in enumerate(zip(cl[:-1], cl[1:])):
            if not (clip_ok[k_] and clip_ok[k_ + 1]): continue
            ga, gb = _gz(*a), _gz(*b); top = max(LP.T_Z + 200.0, top_fn(a[0], a[1], ga) + 70.0, top_fn(b[0], b[1], gb) + 70.0)
            _clip_box(W, a, b, 4.0, min(ga, gb) - 12.0, top)
    # placement reservation along the whole section (berm toe outside to the clip inside)
    toe = 20.0 + run
    mid = _offset(pts, (toe - 36.0) / 2.0)
    for a, b in zip(mid[:-1], mid[1:]):
        reserve(W, a, b, toe + 36.0, float(min(_gz(*a), _gz(*b))) - 10.0, LP.T_TOP + 40.0, kind)
    return len(posts)


def _at_run(pts, s):
    """point, unit tangent and segment index at arc length s of a polyline"""
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        l = math.dist(a, b)
        if s <= l or i == len(pts) - 2:
            ux, uy = (b[0] - a[0]) / l, (b[1] - a[1]) / l; return (a[0] + ux * s, a[1] + uy * s), (ux, uy), i
        s -= l


def _mitre(pts, d):
    """polyline offset by d to the LEFT, mitred at the bends"""
    out = []; n = len(pts)
    for i in range(n):
        ts = [((q[0] - p[0]) / math.dist(p, q), (q[1] - p[1]) / math.dist(p, q)) for p, q in ([(pts[i - 1], pts[i])] if i else []) + ([(pts[i], pts[i + 1])] if i < n - 1 else [])]
        bx, by = sum(-t[1] for t in ts), sum(t[0] for t in ts); l = math.hypot(bx, by) or 1.0; bx, by = bx / l, by / l
        k = max(0.5, -ts[0][1] * bx + ts[0][0] * by); out.append((pts[i][0] + bx * d / k, pts[i][1] + by * d / k))
    return out


def revet_run(W, pts, levels, kind, face=+1.0, soft=()):
    """(gen 11) a drum-and-PSP revetment along a polyline (one mitred wall; gen 10: a stack per chord). levels: [(s0, s1, tiers, cap, lid)]
    along its length: courses of dirt-filled 55-gal drums (r 12.2, 34.1 high), a PSP face on the side `face` (+1 = left), the ends boxed in with
    PSP, angle-iron pickets, a lid of squared timbers `lid` u high (0: none), a sandbag cap (stock wall segments), an earth spill along the foot, a player clip over the bags"""
    P = _P(); MP = _mp(); Ls = [math.dist(p, q) for p, q in zip(pts, pts[1:])]; LT = sum(Ls); cum = [0.0]
    for l in Ls: cum.append(cum[-1] + l)
    xs = [_at_run(pts, s)[0] for s in np.linspace(0, LT, max(6, int(LT / 20.0)))]; z0 = float(_gzv([q[0] for q in xs], [q[1] for q in xs]).min())
    shapes = []; beams = []; psp = PSP_VMAT if any(os.path.isfile(os.path.join(r_, PSP_VMAT)) for r_ in (getattr(W, 'out', '') or '', _ADDON)) else None
    fr = _mitre(pts, 13.5 * face)

    def picket(s, zt):
        (x, y), (ux, uy), i = _at_run(pts, s); px, py = x - uy * face * 16.6, y + ux * face * 16.6
        for (hx_, hy_) in ((2.2, 0.35), (0.35, 2.2)):                           # the two flanges of the angle
            shapes.append(P.rotate_z(P.box((px - hx_, py - hy_, z0 - 12.0), (px + hx_, py + hy_, zt + 3.0), mat=RUST), math.degrees(math.atan2(uy, ux)), (px, py, 0.0)))

    def plate(line, s_, zt, nm):
        """a 2-u PSP plate along a plan polyline (s_: the running length at its points), buried 10 u, the mv_psp tile laid along it"""
        pz = z0 - 10.0; h = zt - 1.0 - pz; sh = P.sweep([(q[0], q[1], pz) for q in line], [(-1.0, 0.0), (1.0, 0.0), (1.0, h), (-1.0, h)], mat=psp or RUST)
        rp = PSP_REP if psp else 256.0; V0 = np.asarray(sh[0], float); u_ = np.repeat(np.asarray(s_, float), 4)

        def uv(v, f):
            if len(v) != len(V0): return None
            out = []
            for fc in f:
                end = len({i // 4 for i in fc}) == 1; lid = len({round(float(V0[i, 2]), 3) for i in fc}) == 1       # a cut end / the top or bottom edge: 2 u across
                w = lambda i: 2.0 if i % 4 in (1, 2) else 0.0
                out.append([(float(u_[i] + (w(i) if end else 0.0)) / rp, float(V0[i, 2] - pz + (w(i) if lid else 0.0)) / rp) for i in fc])
            return out
        _put_shape(W, sh, nm, uvmap=uv)
    for (s0, s1, tiers, cap, lid) in levels:
        zd = z0 + 34.1 * tiers; zt = zd + lid; n = max(1, int((s1 - s0) / 25.0))
        for t_ in range(tiers):
            for k in range(n):
                s = s0 + (k + 0.5) * (s1 - s0) / n + (12.5 if t_ % 2 and k < n - 1 else 0.0)
                (x, y), (ux, uy), i = _at_run(pts, s); cx, cy = x + uy * face * 1.5, y - ux * face * 1.5
                shapes.append(P.cylinder((cx, cy), 12.2, z0 + 34.1 * t_ - (8.0 if t_ == 0 else 0.0), z0 + 34.1 * (t_ + 1) - 0.4, sides=10, mat=RUST))
        ks = sorted([s0 + 4.0, s1 - 4.0] + [c for c in cum[1:-1] if s0 + 20 < c < s1 - 20])
        for p, q in list(zip(ks, ks[1:])):
            m = max(1, int(round((q - p) / 60.0))); ks += [p + (q - p) * j / m for j in range(1, m)]
        for s in ks: picket(s, zt)
        # the face, one mitred plate per level; a return plate closes each free end over the drums
        cut_ = [s0] + [c for c in cum[1:-1] if s0 + 1.0 < c < s1 - 1.0] + [s1]; line = []
        for s in cut_:
            if any(abs(s - c) < 1e-6 for c in cum): line.append(fr[min(range(len(cum)), key=lambda i: abs(cum[i] - s))])
            else: (x, y), (ux, uy), i = _at_run(pts, s); line.append((x - uy * face * 13.5, y + ux * face * 13.5))
        plate(line, cut_, zd, kind + ' face')
        for s, sg in ((s0, 1.0), (s1, -1.0)):
            if s < 1.0 or s > LT - 1.0:
                (x, y), (ux, uy), i = _at_run(pts, min(max(s, 0.0), LT)); x, y = x + ux * sg * 1.2, y + uy * sg * 1.2
                plate([(x - uy * face * 12.3, y + ux * face * 12.3), (x + uy * face * 13.6, y - ux * face * 13.6)], [0.0, 26.0], zd, kind + ' face')
        if lid:
            for b0, b1 in zip(cut_, cut_[1:]):
                (x0, y0), (ux, uy), _ = _at_run(pts, b0 + 0.01); (x1, y1), _, _ = _at_run(pts, b1 - 0.01); l = math.dist((x0, y0), (x1, y1)); mx, my = (x0 + x1) / 2.0, (y0 + y1) / 2.0
                for o in (-7.6, 7.6):                                              # two baulks side by side over the drums
                    beams.append(P.rotate_z(P.box((mx - l / 2 + 0.4, my + o * face - 7.4, zd - 0.6), (mx + l / 2 - 0.4, my + o * face + 7.4, zt - 0.4 + 0.3 * (o > 0)), mat=MP.TIMBER), math.degrees(math.atan2(y1 - y0, x1 - x0)), (mx, my, 0.0)))
        # the bags: stock wall segments of about 80 u, flush with the level's ends, inside it reaching 10 u into the next one (the segments'
        # ragged ends interlock: gen 10's 1-u overlap left a notch at every joint, a V at every bend); alternate segments CAP_STAGGER higher (no coplanar joint, Z5), tag 'wall' (B2 #9 (a))
        lo_, hi_ = W.B(MP.S.mv(cap)); span = max(hi_[0] - lo_[0], 1.0); cx0 = (lo_[0] + hi_[0]) / 2.0
        br = [s0] + [c for c in cum[1:-1] if s0 + 12.0 < c < s1 - 12.0] + [s1]
        for b0, b1 in zip(br, br[1:]):
            m = max(1, int(round((b1 - b0) / 80.0)))
            for k in range(m):
                p0, p1 = b0 + (b1 - b0) * k / m, b0 + (b1 - b0) * (k + 1) / m
                (x0, y0), _, _ = _at_run(pts, p0 + 0.01); (x1, y1), _, _ = _at_run(pts, p1 - 0.01); l = math.dist((x0, y0), (x1, y1)); ux, uy = (x1 - x0) / l, (y1 - y0) / l
                e0 = 0.0 if p0 <= s0 + 0.1 else 10.0; e1 = 0.0 if p1 >= s1 - 0.1 else 10.0
                sx = (l + e0 + e1) / span; mx, my = (x0 + x1) / 2 + ux * ((e1 - e0) / 2.0 - cx0 * sx), (y0 + y1) / 2 + uy * ((e1 - e0) / 2.0 - cx0 * sx)
                # (gen 11 A6) the bags are 34 u deep, the drums 28 (REV_T, what the piece was fitted with): where the bags' own depth is
                # blocked they move CAP_NUDGE off the drum line, to the free side
                bl_ = lambda o: blocked(W, (x0 - uy * o, y0 + ux * o), (x1 - uy * o, y1 + ux * o), 34.0, zt - 2.0, zt + 38.0, kind, soft=soft, berm=False, tris=False)
                co = next((o for o in (CAP_NUDGE, -CAP_NUDGE) if bl_(o) is None), 0.0) if bl_(0.0) else 0.0
                STATS[kind + ' caps moved'] += 1 if co else 0; _CAPK[0] += 1
                W.sb_seg(cap, mx - uy * co, my + ux * co, math.degrees(math.atan2(uy, ux)), z=zt - 2.0 + CAP_STAGGER * (_CAPK[0] % 2), sx=sx, tag='wall')
        # a player clip over the flat bag cap (cap top .. + 72), as W.cap does over the bag walls (SP3 review; S2 review P3): stood on it is a
        # raised CT perch; (map join) to the very ends, where the low steps stood free, and 72 u over the high bags too
        ct_ = zt + (60.0 if cap.endswith('h3') else 38.0) + 72.0
        for i in range(len(pts) - 1):
            c0, c1 = max(cum[i], s0), min(cum[i + 1], s1)
            if c1 - c0 > 12.0: _clip_box(W, _at_run(pts, c0 + 0.01)[0], _at_run(pts, c1 - 0.01)[0], 40.0, zt + 2.0, ct_)      # 40: over the picket heads too (18.8 u from the middle), they were footholds
    ok = _put_shape(W, P.merge(*shapes), kind)
    if beams: _put_shape(W, P.merge(*beams), kind + ' lids', uvmap=trim_uvs)
    for i, (p, q) in enumerate(zip(pts, pts[1:])):
        l = Ls[i]; ux, uy = (q[0] - p[0]) / l, (q[1] - p[1]) / l
        # (gen 10 render check) the earth spill on the valley mud / grass blend, painted mud; 1 u in from each end (check_world 15 Z1)
        try: _put_shape(W, _spill(p, q, ux, uy, 15.0 * face, face, wide=14.0, high=9.0), kind + ' spill', smoothing=50.0, paint=lambda q_: 0.12)
        except ValueError: pass
        top = max(z0 + 34.1 * lv[2] + lv[4] + (60.0 if lv[3].endswith('h3') else 38.0) for lv in levels if lv[0] < cum[i + 1] - 1.0 and lv[1] > cum[i] + 1.0)
        reserve(W, p, q, LP.REV_T, z0 - 10.0, top, kind); STATS[kind + ' pieces'] += 1; STATS[kind + ' u'] += int(l)
    STATS[kind + ' runs'] += 1
    return ok


def drum_revet(W, a, b, tiers, cap, kind, soft=(), face=+1.0, c=None, radial=(0.0,), fracs=((0.0, 1.0),), ok=None):
    """one straight drum-and-PSP revetment a -> b of one height (the CT screen, the depot). With c: the first clear version moved radially
    from c / shortened (_fit_piece). -> placed or not (dropped when blocked)"""
    def zf(p, q):
        g_ = _gzv(np.linspace(p[0], q[0], 6), np.linspace(p[1], q[1], 6)); return float(g_.min()), float(g_.min()) + 34.1 * tiers + 38.0
    a0, b0 = a, b
    a, b = _fit_piece(W, a, b, c or a, LP.REV_T, zf, kind, soft=soft, radial=radial if c else (0.0,), fracs=fracs, ok=ok)
    if a is None:
        LOG.append('%s (%.0f, %.0f)-(%.0f, %.0f): left out, %s' % (kind, a0[0], a0[1], b0[0], b0[1], b)); STATS[kind + ' dropped'] += 1
        return False
    return revet_run(W, [a, b], [(0.0, math.dist(a, b), tiers, cap, 0.0)], kind, face=face, soft=soft)


# ---------------------------------------------------------------- T camp
def t_top(x, y, g):
    return max(LP.T_TOP, g + LP.BERM_H + LP.PAL_MIN)


def t_wall(W, rng):
    pl = LP.t_plan(); n = 0; ports = LP.t_ports()
    for ri, pts in enumerate(pl['run_pts']):
        # playtest 10: a run with firing ports is one wall; each port is an embrasure in it, its sill and lintel at the gun's own height
        em = [(q['s'] - q['w'] / 2.0, q['s'] + q['w'] / 2.0, _gz(*q['gun']) + LP.PORT_Z[0], _gz(*q['gun']) + LP.PORT_Z[1]) for q in ports if q['run'] == ri]
        n += palisade_wall(W, pts, t_top, 'T wall', rng, ports=em)
        BUILT['t_runs'].append([[round(float(x), 1), round(float(y), 1)] for x, y in pts])
    for q in ports: t_port(W, q, _sub_run(pl['run_pts'][q['run']], q['s'] - q['w'] / 2.0, q['s'] + q['w'] / 2.0))
    BUILT['gates'] = [dict(name=g['name'], p=[round(float(g['p'][0]), 1), round(float(g['p'][1]), 1)], brg=round(float(g['brg']), 1), w=g['w']) for g in pl['gates']]
    LOG.append('T wall: %d runs, %d posts, gates %s' % (len(pl['run_pts']), n, ', '.join('%s %.1f' % (g['name'], g['brg']) for g in pl['gates'])))
    return pl


def _sub_run(pts, s0, s1):
    """the part of a polyline between two arc lengths"""
    out = [_at_run(pts, s0)[0]]; s = 0.0
    for a, b in zip(pts, pts[1:]):
        s += math.dist(a, b)
        if s0 + 3.0 < s < s1 - 3.0: out.append(b)
    return out + [_at_run(pts, s1)[0]]


def t_port(W, q, pts):
    """playtest 9b / 10: a DShK's firing embrasure (layout_perim.t_ports). The bank, the inner logs and the culms over it are palisade_wall's (ports=); this
    is its timber: a sill log on the bank, a pair of lintel logs the culms stand on, two heavy posts at each side, and outside, in the bank under the line of fire,
    two rows of real punji stakes. 34 u high: a gun and an eye see through it, no body goes through, so no clip stands in it"""
    rg = np.random.RandomState(53801 + int(abs(q['p'][0])) % 997); (tx, ty), (nx, ny) = q['t'], q['n']; gg = _gz(*q['gun']); zb, zt = gg + LP.PORT_Z[0], gg + LP.PORT_Z[1]
    poles = Poles(rg); a, b = pts[0], pts[-1]; along = lambda o: [_offset(pts, o)[0]] + _offset(pts, o)[2:-2:4] + [_offset(pts, o)[-1]]; L_ = math.dist(a, b); ext = 12.0
    def bar(o, z, r):
        ln = along(o); ln[0] = (ln[0][0] - tx * ext, ln[0][1] - ty * ext); ln[-1] = (ln[-1][0] + tx * ext, ln[-1][1] + ty * ext); poles.log([(x + rg.uniform(-0.5, 0.5), y + rg.uniform(-0.5, 0.5), z + rg.uniform(-0.3, 0.3)) for x, y in ln], r)
    bar(5.0, zb - 5.8, 6.0); bar(-7.5, zb - 6.3, 6.4); bar(-19.0, zb - 7.6, 6.2)                                    # the sill: three logs bedded in the crest
    bar(7.2, zt + 6.6, 6.4); bar(-7.2, zt + 6.9, 6.7)                                                             # the lintel, one each side of the culms' feet
    for e, sd in ((a, -1.0), (b, 1.0)):                                                                             # its bearers, in front of and behind the wall
        for o, top, r in ((14.5, 6.0, 7.2), (-15.5, 12.0, 7.6)):
            x, y = e[0] + tx * sd * 4.0 - nx * o, e[1] + ty * sd * 4.0 - ny * o; g_ = _gz(x, y); poles.post(x, y, g_ - 14.0, zt + 14.0 + top, r, 7.0, sides=12)
    for t_ in (0.3, 0.7):                                                                                            # stakes that hold the inner logs
        (x, y), _, _ = _at_run(pts, L_ * t_); x, y = x + nx * 29.5, y + ny * 29.5; poles.post(x, y, _gz(x, y) - 12.0, zb - 9.0 + rg.uniform(-3.0, 0.0), 3.4, 3.0)
    poles.put(W, 'T port')
    stk = Poles(rg)
    for row, (o0, step, l0) in enumerate(((38.0, 12.0, 37.0), (57.0, 14.0, 36.0))):
        m = int((L_ - 8.0) / step)
        for k in range(m):
            s = 6.0 + step * (k + 0.5 * (row % 2)) + rg.uniform(-3.2, 3.2); (x, y), _, _ = _at_run(pts, min(max(s, 4.0), L_ - 4.0)); o = o0 + rg.uniform(-5.0, 6.0); x, y = x - nx * o, y - ny * o
            z = W.top_solid(x, y) if hasattr(W, 'top_solid') else _bank_z(W, x, y); up = math.radians(rg.uniform(38.0, 60.0)); sw = rg.uniform(-0.42, 0.42); d = np.array([(-nx + tx * sw) * math.cos(up), (-ny + ty * sw) * math.cos(up), math.sin(up)]); d /= np.linalg.norm(d)
            l = l0 + rg.uniform(-3.0, 6.0); tip = z + d[2] * (l - 9.0); lim = gg + 48.8 - 0.158 * (60.0 + o + 22.0)          # the tips stay under the barrel at 9 degrees down
            if tip > lim: d[2] -= (tip - lim) / (l - 9.0); d /= np.linalg.norm(d)
            stk.spike((x - d[0] * 9.0, y - d[1] * 9.0, z - d[2] * 9.0), d, l, rg.uniform(1.7, 2.3), cut=rg.uniform(14.0, 20.0))
    stk.put(W, 'T port stakes', smoothing=50.0, solid=False)          # rounds pass between them, nobody is held on them
    if True:
        cl = _offset(pts, -36.0)
        for c0, c1 in zip(cl[:-1], cl[1:]): _clip_box(W, c0, c1, 4.0, min(_gz(*c0), _gz(*c1)) - 12.0, max(LP.T_Z + 200.0, t_top(*c0, _gz(*c0)) + 70.0))
    # playtest 10 integration: no nav on the bank among the stakes, outside: by the generator's model bots came in there (34 cells at the south port) and not out again
    for k_ in range(6):
        (x0, y0), _, _ = _at_run(pts, L_ * k_ / 6.0); (x1, y1), _, _ = _at_run(pts, L_ * (k_ + 1) / 6.0); c_ = [(x - nx * o, y - ny * o) for x, y in ((x0, y0), (x1, y1)) for o in (16.0, 104.0)]
        zs_ = [_gz(*p_) for p_ in c_]; W.sites.setdefault('nav_shut', []).append((min(p_[0] for p_ in c_), min(p_[1] for p_ in c_), min(zs_) - 24.0, max(p_[0] for p_ in c_), max(p_[1] for p_ in c_), max(max(zs_), zb) + 40.0))
    # nothing optional grows or stands in the field of fire close in
    fx, fy = math.cos(math.radians(q['yaw'])), math.sin(math.radians(q['yaw']))
    W.keep_path([(q['p'][0] + fx * 60.0, q['p'][1] + fy * 60.0), (q['p'][0] + fx * 420.0, q['p'][1] + fy * 420.0)], 130.0, name='port')
    BUILT.setdefault('ports', []).append(dict(p=[round(float(v), 1) for v in q['p']], w=q['w'], gun=[round(float(v), 1) for v in q['gun']], yaw=q['yaw'], z=[round(float(zb), 1), round(float(zt), 1)])); STATS['T ports'] += 1
    LOG.append('T port: %.0f u wide, open from z %.0f to %.0f at (%.0f, %.0f), for the DShK at (%.0f, %.0f) yaw %.0f (%.0f u behind the posts)' % (q['w'], zb, zt, *q['p'], *q['gun'], q['yaw'], q['d']))


def _bank_z(W, x, y):
    """the highest solid world-mesh surface at a point (the bank's own mesh; the ground where there is none)"""
    z = _gz(x, y)
    for T_ in W.solids[-40:]:
        if x < T_[:, :, 0].min() or x > T_[:, :, 0].max() or y < T_[:, :, 1].min() or y > T_[:, :, 1].max(): continue
        A, B, C = T_[:, 0], T_[:, 1], T_[:, 2]; d = (B[:, 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (B[:, 1] - A[:, 1]) * (C[:, 0] - A[:, 0]); ok = np.abs(d) > 1e-6; d = np.where(ok, d, 1.0)
        u = ((x - A[:, 0]) * (C[:, 1] - A[:, 1]) - (y - A[:, 1]) * (C[:, 0] - A[:, 0])) / d; v = ((B[:, 0] - A[:, 0]) * (y - A[:, 1]) - (B[:, 1] - A[:, 1]) * (x - A[:, 0])) / d; k = ok & (u >= 0) & (v >= 0) & (u + v <= 1)
        if k.any(): h = (A[:, 2] + u * (B[:, 2] - A[:, 2]) + v * (C[:, 2] - A[:, 2]))[k]; h = h[h < z + 60.0]; z = max(z, float(h.max())) if len(h) else z
    return z


def t_gates(W, pl, rng):
    """bastion posts, the traverse (when it fits clear of the spawn screen), fire steps"""
    P = _P(); MP = _mp(); ring = LP.t_ring()
    for g in pl['gates']:
        (x, y), (tx, ty), (nx, ny) = g['p'], g['t'], g['n']
        hw = g['w'] / 2.0
        # bastion: two heavy gate posts each side (r 13, 30 u over the palisade), the gate stays open (no leaf, no lintel)
        poles = Poles(np.random.RandomState(53311 + int(abs(x)) % 1000))
        for sd in (-1.0, 1.0):
            tops_ = []
            for k, d in enumerate((6.0, 30.0)):
                px, py = x + tx * sd * (hw + d), y + ty * sd * (hw + d)
                gg = _gz(px, py)
                poles.post(px, py, gg - 16.0, t_top(px, py, gg) + 22.0 - 8.0 * k, 13.0 - 2.0 * k, 16.0, sides=12)
                tops_.append(t_top(px, py, gg) + 22.0 - 8.0 * k)
            # (gen 9, S2 review P3) a player clip slab over the bastion's two post tops (body top - 2 .. tip + 72), so the pair of
            # tips 24 u apart is no perch over the fire steps; only over the posts' own footprint (hw - 7 .. hw + 41), never the opening
            if BASTION_CLIP:
                _clip_box(W, (x + tx * sd * (hw - 7.0), y + ty * sd * (hw - 7.0)), (x + tx * sd * (hw + 41.0), y + ty * sd * (hw + 41.0)), 28.0,
                          min(tops_) - 2.0, max(tops_) + 16.0 + 72.0)
        poles.put(W, 'T gate posts')
        # a lane reservation through the gate: nothing optional in it
        W.keep_path([(x - nx * 260.0, y - ny * 260.0), (x + nx * 260.0, y + ny * 260.0)], g['w'] / 2.0 - 8.0, name='gate')
        # traverse: only when it leaves LANE_MIN to the spawn screen (layout_perim TRAV_OFF; near the ring the screen's stub is the dog-leg)
        tr = g['traverse']
        dmin = min(math.dist(ring, q) for q in _resample(tr, 16.0))
        if dmin < LP.T_SCREEN['stub_r'] + LP.T_SCREEN['t'] / 2.0 + 96.0:
            LOG.append('%s: no traverse (it would stand %.0f u from the spawn ring centre; the spawn screen is closed across the gate cone instead: layout_perim.gate_cones)' % (g['name'], dmin))
            g['traverse_built'] = False
        else:
            why = blocked(W, tr[0], tr[1], LP.TRAV_T, _gz(*tr[0]), LP.T_TOP, 'T traverse')
            if why: LOG.append('%s: traverse left out (%s)' % (g['name'], why)); g['traverse_built'] = False
            else:
                g['traverse_built'] = crib_wall(W, tr[0], tr[1], lambda x_, y_, g_: max(LP.T_TOP, g_ + 130.0), LP.TRAV_T, 'T traverse', earth=False)
        # fire steps: two timber tiers behind the wall each side of a road gate (eye 136 over the ground: just over the 130 top)
        for (s0, s1) in g.get('steps', ()):
            sd_ = 1.0 if s0 > g['s'] else -1.0
            if not fire_step(W, pl, g, s0, s1, nx, ny): fire_step(W, pl, g, s0 + sd_ * 48.0, s1 + sd_ * 48.0, nx, ny)


def _lane_openings(W, ring, rmax=440.0):
    """bearings (from the ring) of the walk lanes firebase() / camp() reserved near the ring (keepout/walk): a screen keeps them open"""
    out = []
    for g in W.PL.items:
        if g.get('model') == 'keepout/walk.vmdl' and math.dist(g['c'], ring) < rmax: out.append(LP.brg(ring, g['c']))
    return out


def _screen(W, ring, sp, ops, kind, put, soft, radial, cones=()):
    """a spawn screen: layout_perim.screen() pieces, each fitted (moved in the band / shortened) or dropped; put(a, b) builds one.
    ops: [(bearing, stub)]; a walk-lane opening inside a gate cone is dropped (logged)"""
    keep = []
    for o, st in ops:
        if any(LP._in_iv(o, iv) for iv in cones): LOG.append('%s: lane opening %.0f dropped (in the %s cone)' % (kind, o, [iv[2] for iv in cones if LP._in_iv(o, iv)][0])); continue
        keep.append((o, st))
    m = LP.merge_openings(keep, sp)
    segs = LP.screen(ring, sp, m); n = 0
    zf = lambda p, q: (min(_gz(*p), _gz(*q)), min(_gz(*p), _gz(*q)) + sp['h'])
    # (gen 11) every piece is fitted before any is built, and the ends of two that share a corner of the circle are brought together when both
    # stay clear: each built piece used to refuse the next, which moved or shortened it and left 29-35 u slits at six of the T screen's joints
    fit = []
    for a, b, k in segs:
        a2, b2 = _fit_piece(W, a, b, ring, sp['t'], zf, kind, soft=soft, radial=radial if k == 'screen' else (0.0, 15.0, -10.0, 30.0, 45.0, -20.0))
        if a2 is None:
            LOG.append('%s %s (%.0f, %.0f)-(%.0f, %.0f): left out, %s' % (kind, k, a[0], a[1], b[0], b[1], b2)); STATS[kind + ' dropped'] += 1
        fit.append(None if a2 is None else [a2, b2])
    clear = lambda p, q: blocked(W, p, q, sp['t'], *zf(p, q), kind, soft=soft) is None
    for i in range(len(segs)):
        for j in range(len(segs)):
            if i == j or fit[i] is None or fit[j] is None or math.dist(segs[i][1], segs[j][0]) > 1.0: continue
            e, f = fit[i][1], fit[j][0]
            if 0.5 < math.dist(e, f) < 60.0:
                for m_ in (((e[0] + f[0]) / 2.0, (e[1] + f[1]) / 2.0), e, f):
                    if clear(fit[i][0], m_) and clear(m_, fit[j][1]): fit[i][1] = fit[j][0] = m_; STATS[kind + ' joints closed'] += 1; break
    for q in fit:
        if q is not None and put(q[0], q[1]): n += 1
    LOG.append('%s: %d of %d pieces, openings %s' % (kind, n, len(segs), ', '.join('%.0f%s' % (o, '+stub' if st else '') for o, st in m)))
    return n


def fire_step(W, pl, g, s0, s1, nx, ny):
    """two timber tiers behind the wall between arc lengths s0..s1: the 72-u front tier against the clip, a 36-u back tier behind
    it (eye 136 over the ground on the front one, just over the 130 top). -> both tiers placed"""
    P = _P(); MP = _mp()
    (p0, _) = LP._frame_at(pl['pts'], pl['s_tab'], s0); (p1, _) = LP._frame_at(pl['pts'], pl['s_tab'], s1)
    parts = []
    for top, (d0, d1) in ((72.0, (42.0, 82.0)), (36.0, (82.0, 122.0))):
        a = (p0[0] + nx * (d0 + d1) / 2.0, p0[1] + ny * (d0 + d1) / 2.0); b = (p1[0] + nx * (d0 + d1) / 2.0, p1[1] + ny * (d0 + d1) / 2.0)
        gg = min(_gz(*a), _gz(*b))
        why = blocked(W, a, b, d1 - d0, gg, gg + top, 'T fire step', soft=(MODEL % 'T wall',))
        if why:
            LOG.append('%s fire step at %.0f-%.0f left out (%s)' % (g['name'], s0, s1, why)); return False
        parts.append((a, b, d1 - d0, gg, top))
    for a, b, w, gg, top in parts:
        Lb = math.dist(a, b); c = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        bx = P.box((c[0] - Lb / 2, c[1] - w / 2, gg - 12.0), (c[0] + Lb / 2, c[1] + w / 2, gg + top), mat=MP.TIMBER)
        _put_shape(W, P.rotate_z(bx, math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])), (c[0], c[1], 0.0)), 'T fire step', uvmap=trim_uvs)
        reserve(W, a, b, w, gg - 12.0, gg + top, 'T fire step')
    return True


def t_screen(W, rng):
    sc = LP.t_screen()
    return _screen(W, sc['ring'], LP.T_SCREEN, sc['ops'] + [(o, False) for o in _lane_openings(W, sc['ring'])], 'T screen',
                   lambda a, b: crib_wall(W, a, b, lambda x_, y_, g_: g_ + LP.T_SCREEN['h'], LP.T_SCREEN['t'], 'T screen'),
                   soft=('keepout/seat',), radial=(0.0, -20.0, 15.0, -30.0), cones=sc['cones'])


NET_H = 1.1             # a net's height scale, whatever its size: its middle hangs over the 130-u walls it reaches across
NET_POLES = ((-280.0, -210.0), (280.0, -210.0), (-280.0, 210.0), (280.0, 210.0), (0.0, -210.0), (0.0, 210.0))      # p_village.camo_net's, at scale 1


def _flight(g, z0, z1):
    """where the shots of the gun at g for each flag pass the heights z0..z1 over its ground (src/40_arty.js: elevation 12 + 50 x range / 13000)"""
    out = []
    for fx, fy in [f[2][:2] for f in L.FLAGS]:
        d = math.dist(g, (fx, fy)); t = math.tan(math.radians(12.0 + 50.0 * min(d / 13000.0, 1.0)))
        out += [(g[0] + (fx - g[0]) / d * (z - 44.0) / t, g[1] + (fy - g[1]) / d * (z - 44.0) / t) for z in (z0, (z0 + z1) / 2.0, z1)]
    return out


def _poles_bad(W, ring, c, yaw, sc, spawns):
    """(map join) why the model's real poles and pegs can't stand there, or None: two more poles stand in the middle of its long sides, every one has a guy
    rope to a peg at 1.15. Off the spawn points, the guns' swing (as clear_of_guns), and the roads into the base (the net's own end of a road lies under it)"""
    ca, sa = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)); at_ = lambda u, v: (c[0] + (ca * u - sa * v) * sc, c[1] + (sa * u + ca * v) * sc)
    poles = [at_(u, v) for u, v in NET_POLES]; pegs = [at_(1.15 * u, 1.15 * v) for u, v in NET_POLES]
    spawns = list(spawns) + [tuple(q[:2]) for b_ in W.sites.get('board', {}).values() for q in b_['seats']]        # and where a gunner stands at the fire board
    if any(math.dist(q, sp) < 36.0 for q in poles for sp in spawns) or any(math.dist(q, sp) < 28.0 for q in pegs for sp in spawns): return 'pole at a spawn', poles
    for g in L.firebase()['guns']:
        for q in poles + pegs:
            d = math.dist(q, g)
            o = abs(LP.adiff(LP.brg(g, q), M102_TAIL[0]))      # the trail sweeps 200 u behind it, the barrel 152 u in front, the wheels 80 u at its sides
            if d < (M102_R + 6.0 if o < M102_TAIL[1] else M102_MUZZLE + 6.0 if o > 180.0 - M102_TAIL[1] else 90.0): return 'pole in a gun\'s swing', poles
    if any(math.dist(q, g) < 85.0 for q in poles + pegs for g in [tuple(r[:2]) for r in L.camp()['rockets']]): return 'pole in a rocket pit', poles
    if any(math.dist(q, ring) > 150.0 and float(L.road_dist(*q)[0]) < 50.0 for q in poles): return 'pole in a road', poles
    if any(not W.free_solid(x, y, 8.0) or W.in_berm(x, y, 6.0) for x, y in poles): return 'pole', poles
    return None, poles


def _net(W, label, ring, spawns, brg0, offs, dbs, scales, cover, yaw0=None, posts_avoid=(), spots=()):
    """a stock camo_net near a spawn ring, at the first offset / bearing / yaw / scale (in that order of preference) where nothing taller
    than the net is under it and its corner posts stand on free ground. cover: 'all' = every spawn point under it (the T net), or a
    bearing = the ring centre and every spawn point on the side facing that bearing (+-70 deg) under it (a net offset toward a crown).
    posts_avoid: [(x, y)] posts of a net already placed (kept 60 u off). spots: [(dx, dy, yaw, scale)] from the ring centre, tried first. -> the BUILT record or None"""
    MP = _mp(); S = MP.S; why = Counter()
    model = S.mv('camo_net'); lo, hi = W.B(model)
    y0 = (brg0 - 90.0) if yaw0 is None else yaw0
    offs, dbs, scales = list(offs), list(dbs), list(scales)
    open_sky = [tuple(q[:2]) for q in list(L.camp()['rockets']) + list(L.firebase()['guns'])]        # (gen 11) a launcher fires up through what hangs over it
    tries = [(off, db, float(dyaw), sc) for sc in scales for off in offs for db in dbs for dyaw in range(0, 180, 15)]
    tries.sort(key=lambda t_: (scales.index(t_[3]), abs(t_[1]) // 41, abs(t_[0] - offs[0]) // 41))   # (gen 9's order for the T net)
    tries = [(math.hypot(dx, dy), math.degrees(math.atan2(dy, dx)) - brg0, yw - y0, sc) for dx, dy, yw, sc in spots] + tries
    for off, db, dyaw, sc in tries:
        c = LP.pol(ring, off, brg0 + db); yaw = y0 + dyaw
        if cover == 'all':
            if any(math.dist(sp, c) > min(hi[0], hi[1]) * sc * 0.92 and not _under(sp, c, yaw, hi, sc, margin=5.0) for sp in spawns): why['ring not covered'] += 1; continue
        else:
            face = [sp for sp in spawns if abs(LP.adiff(LP.brg(ring, sp), cover)) <= 70.0]
            if not _under(ring, c, yaw, hi, sc, margin=5.0) or any(not _under(sp, c, yaw, hi, sc, margin=0.0) for sp in face): why['ring not covered'] += 1; continue
        f = W.PL.footprint(model, c[0], c[1], _gz(*c) + hi[2] * NET_H - 14.0, yaw, (sc, sc, NET_H)); f['z'] = (f['z'][0], f['z'][0] + 400.0)
        g_ = W.hit_soft(f, soft=('keepout/',))
        if g_ is not None: why[g_.get('model', '?').split('/')[-1][:-5]] += 1; continue
        if any(_under(q, c, yaw, hi, sc, margin=-30.0) for q in open_sky): why['over a gun'] += 1; continue
        bad, poles = _poles_bad(W, ring, c, yaw, sc, spawns)
        if bad: why[bad] += 1; continue
        if any(math.dist(q, p_) < 60.0 for q in poles for p_ in posts_avoid): why['post by the other net'] += 1; continue
        # (map join) a shell or rocket for a flag flies under or past the net, not through it
        if any(_under(q, c, yaw, hi, sc, margin=-10.0) for g in open_sky for q in _flight(g, 118.0 * NET_H, 152.0 * NET_H)): why['line of flight'] += 1; continue
        e = W.prop('camo_net', c[0], c[1], None, yaw, scale=(sc, sc, NET_H), reg=False)
        if e is None: continue
        LOG.append('%s: camo_net at (%.0f, %.0f) yaw %.0f scale %.2f (%.0f u from the ring centre toward %.0f)' % (label, c[0], c[1], yaw, sc, off, (brg0 + db) % 360.0))
        rec = dict(name=label, c=[round(float(c[0]), 1), round(float(c[1]), 1)], yaw=round(float(yaw), 1), scale=sc, half=[float(hi[0]) * sc, float(hi[1]) * sc],
                   z=round(float(W.last_z + hi[2] * NET_H), 1), z0=round(float(W.last_z), 1), hz=[float(lo[2]) * NET_H, float(hi[2]) * NET_H],
                   posts=[[round(float(x), 1), round(float(y), 1)] for x, y in poles])
        BUILT.setdefault('nets', []).append(rec)
        STATS[label] += 1
        for x, y in poles: W.PL.add(dict(c=(x, y), h=(7.0, 7.0), a=0.0, z=(_gz(x, y) - 4.0, _gz(x, y) + 150.0 * NET_H), model='net pole.vmdl'))
        return rec
    NETWHY.update(why)
    LOG.append('%s: no spot (in the way: %s)' % (label, ', '.join('%s %d' % kv for kv in why.most_common(6))))
    return None


# (map join) both found by a fine search (12 u, 5 deg) for the net that hides its spawn points from the most rock tops with every pole and peg off the spawn
# points, roads, pits and the howitzers' swing, and no line of fire through it: (dx, dy from the ring centre, yaw, scale)
T_NET_AT = ((-6.0, 90.0, 107.5, 0.76), (-36.0, 48.0, 122.5, 0.76))
CT_NET_AT = ((-192.0, -48.0, 125.0, 0.8), (-168.0, -12.0, 120.0, 0.85), (-180.0, -36.0, 120.0, 0.8))


def t_net(W):
    """the camo net over the T spawn ring (stock camo_net), at the first offset / yaw / scale where nothing taller than the net is under
    it and its corner posts stand on free ground"""
    if os.environ.get('MV_PERIM_NET', '1') == '0': return None
    nt = LP.t_net(); ring = LP.t_ring()
    # (gen 11) 0.95 and the bearings behind the ring: with the FDC hut moved and the guns' sky kept open the largest net that fits is 0.95,
    # 30 u from the ring's centre (the full size one lies over rocket pit 2 wherever it fits)
    rec = _net(W, 'T net', ring, L.camp()['spawns'], LP.NET['brg'], (LP.NET['off'], 60.0, 100.0, 40.0, 120.0, 20.0, 140.0, 30.0),
               (0.0, -20.0, 20.0, -40.0, 40.0, -60.0, 60.0, -80.0, -100.0, -120.0, 100.0, 120.0, 140.0), (1.0, 0.95, 0.9, 0.8, 0.7), 'all', yaw0=nt['yaw'], spots=T_NET_AT)
    if rec is None: return None
    BUILT['net'] = {k: v for k, v in rec.items() if k in ('c', 'yaw', 'scale', 'half', 'z')}
    return tuple(rec['c'])


def t_net2(W):
    """(gen 10, S1c) a second T net toward K3 / K2 (LP.NET_T2), at another scale than the first (the sheets overlap: never coplanar),
    its posts 60 u off the first one's"""
    if os.environ.get('MV_PERIM_NET', '1') == '0' or os.environ.get('MV_PERIM_NET2', '0') == '0': return None   # off: see LP.NET_T2
    first = [n_ for n_ in BUILT.get('nets', []) if n_['name'] == 'T net']
    sc_ = [s_ for s_ in LP.NET_T2['scales'] if not first or abs(s_ - first[0]['scale']) > 0.04]
    return _net(W, 'T net 2', LP.t_ring(), L.camp()['spawns'], LP.NET_T2['brg'], LP.NET_T2['offs'], (0.0, -10.0, 10.0, -20.0, -30.0, -40.0, 20.0, 30.0),
                sc_, LP.NET_T2['brg'], posts_avoid=[tuple(q) for n_ in first for q in n_['posts']])


def ct_net(W):
    """(gen 10, S1c) a camo net over the CT spawn ring, offset toward K6 (the crown that saw the ring across the map)"""
    if os.environ.get('MV_PERIM_NET', '1') == '0' or os.environ.get('MV_PERIM_CT_NET', '1') == '0': return None
    ring = LP.ct_ring(); ks = [k for k in L.KARST if k[4] == 6] or sorted(L.KARST, key=lambda k: math.dist(ring, k[:2]))[:1]
    b_ = LP.brg(ring, ks[0][:2])
    return _net(W, 'CT net', ring, L.firebase()['spawns'], b_, LP.NET_CT['offs'], (0.0, -10.0, 10.0, -20.0, 20.0, -35.0, 35.0), LP.NET_CT['scales'], b_, spots=CT_NET_AT)


def _under(p, c, yaw, hi, sc, margin=40.0):
    """is p under a net centred c (half sizes hi[0], hi[1] x sc, yaw), margin u inside its edge"""
    ca, sa = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)); dx, dy = p[0] - c[0], p[1] - c[1]
    return abs(dx * ca + dy * sa) <= hi[0] * sc - margin and abs(-dx * sa + dy * ca) <= hi[1] * sc - margin


def t_covered(W):
    """PT9 covered way: a 96-u log revetment beside the walk from the screen's CP opening to the CP, on the valley (south) side
    first, else the north side; it starts later / ends earlier where a pit berm or the CP's own items stand"""
    cpw = LP.t_cp()
    if not cpw: return
    ring = LP.t_ring(); b_ = LP.brg(ring, cpw['centre']); end = cpw.get('blast') or cpw['centre']
    why0 = None
    # (map join) loose kit gives way: mv_vignette moves it into its scenes later, or takes it out where a wall now stands
    VIG = __import__('mv_vignette'); kit = tuple('models/mv/%s/' % k for k in VIG.KINDS) if VIG.ON else ()
    for side in (-1.0, 1.0):
        for s0, off_ in [(s0_, o_) for s0_ in (LP.T_SCREEN['r'] + 40.0, LP.T_SCREEN['r'] + 140.0, LP.T_SCREEN['r'] + 220.0, LP.T_SCREEN['r'] + 320.0) for o_ in (LP.COVERED_OFF, 140.0, 60.0, 110.0, 75.0, 125.0)]:
            a0 = LP.pol(ring, s0, b_); d = math.dist(a0, end); ux, uy = (end[0] - a0[0]) / d, (end[1] - a0[1]) / d
            sx, sy = uy, -ux
            if sy * side > 0: sx, sy = -sx, -sy
            for e in (160.0, 260.0, 360.0):
                a = (a0[0] + sx * off_, a0[1] + sy * off_); b = (end[0] + sx * off_ - ux * e, end[1] + sy * off_ - uy * e)
                if math.dist(a, b) < 120.0: continue
                g0 = min(_gz(*a), _gz(*b))
                why = blocked(W, a, b, 30.0, g0, g0 + LP.COVERED_H, 'T covered way', soft=kit)
                if why is None:
                    crib_wall(W, a, b, lambda x_, y_, g_: g_ + LP.COVERED_H, 30.0, 'T covered way')
                    LOG.append('T covered way: (%.0f, %.0f)-(%.0f, %.0f), %.0f u, %s side' % (a[0], a[1], b[0], b[1], math.dist(a, b), 'south' if side < 0 else 'north'))
                    return
                why0 = why0 or why
    # (map join) the planned spots are taken (a jeep, an AA gun, the crates): a shorter stretch anywhere along the walk, the longest nearest to the planned offset
    for ln in (260.0, 200.0, 160.0):
        for off_ in (90.0, 100.0, 80.0, 110.0, 70.0, 120.0):
            for side in (-1.0, 1.0):
                for s0 in np.arange(LP.T_SCREEN['r'] + 40.0, math.dist(ring, end) - 60.0, 20.0):
                    a0 = LP.pol(ring, s0, b_); d = math.dist(a0, end); ux, uy = (end[0] - a0[0]) / d, (end[1] - a0[1]) / d; sx, sy = uy, -ux
                    if ln > d - 30.0: continue
                    if sy * side > 0: sx, sy = -sx, -sy
                    a = (a0[0] + sx * off_, a0[1] + sy * off_); b = (a[0] + ux * ln, a[1] + uy * ln); g0 = min(_gz(*a), _gz(*b))
                    if blocked(W, a, b, 30.0, g0, g0 + LP.COVERED_H, 'T covered way', soft=kit) is None:
                        crib_wall(W, a, b, lambda x_, y_, g_: g_ + LP.COVERED_H, 30.0, 'T covered way')
                        _clip_box(W, (a[0] - ux * 16.0, a[1] - uy * 16.0), (b[0] + ux * 16.0, b[1] + uy * 16.0), 44.0, g0 + LP.COVERED_H + 8.0, g0 + LP.COVERED_H + 80.0)      # not a perch over the palisade
                        LOG.append('T covered way: (%.0f, %.0f)-(%.0f, %.0f), %.0f u, %s side, short' % (a[0], a[1], b[0], b[1], ln, 'south' if side < 0 else 'north')); return
    LOG.append('T covered way: left out (%s)' % why0)


def t_punji(W, pl, rng):
    """punji patches in a band outside the berm toe, never on a road, a trail or in front of a gate"""
    n = 0; gates = [g['p'] for g in pl['gates']]
    run = 20.0 + LP.BERM_H / math.tan(math.radians(LP.BERM_OUT_DEG))     # the berm toe (the wall's reservation ends there)
    for pts in pl['run_pts']:
        for p, q in zip(pts[::6], pts[6::6]):
            if rng.uniform() < 0.25: continue
            d = rng.uniform(*LP.PUNJI_BAND) + run
            tx, ty = q[0] - p[0], q[1] - p[1]; l = math.hypot(tx, ty) or 1.0
            x, y = p[0] + ty / l * d, p[1] - tx / l * d
            if any(math.dist((x, y), gp) < 260.0 for gp in gates): STATS['punji skip gate'] += 1; continue
            if min(float(L.seg_dist(np.array([x]), np.array([y]), r_[1])[0][0]) - r_[0] for r_ in L.ROADS) < 90.0: STATS['punji skip road'] += 1; continue
            if float(L.slope(x, y)) > 26.0: STATS['punji skip slope'] += 1; continue
            if W.prop('punji_stakes', x, y, None, rng.uniform(0, 360), check=True, pad=10.0, solid='0') is not None: n += 1
            else: STATS['punji skip taken'] += 1
    LOG.append('T punji: %d patches' % n)


def k1_lip(W):
    """A5 (PLAN_SPAWN 1.3): karst boulders on K1's camp-facing lip. Off by default (MV_PERIM_K1LIP=1): K1's sniper nest
    (mv_places.karst_dressing) is a sandbag crescent on the rim facing the map centre, bearing 323.5 from K1, which is the camp's own
    bearing (323) to within a degree: the lip toward the camp IS the nest. Boulders there would stand in the nest's bags; outside it
    (r > rim) they hang over the edge. The camo net closes the crown lines instead (measured in the SP3 report)."""
    if not LP.K1_LIP: return
    MP = _mp(); TER = MP.TER
    for kk, k in zip(W.karst, L.KARST):
        if k[4] != 1: continue
        face = LP.brg((k[0], k[1]), LP.t_ring())
        for da in (-24.0, 24.0, -36.0, 36.0):
            a = face + da; rr = kk['rim_min'] - 40.0
            x, y = LP.pol((k[0], k[1]), rr, a); z = TER.crown_z(kk, x, y)
            if z is None: continue
            m = MP.S.ROCKS[int(abs(da)) % len(MP.S.ROCKS)]
            if W.prop(None, x, y, z - 6.0, a, stock=m, scale=1.6, check=True, tag='karst') is not None: STATS['K1 lip boulders'] += 1


# ---------------------------------------------------------------- CT firebase
def _heli_fps(W):
    """(gen 10, O1) the parked Apaches' placer footprints (mv_entities parks S.APACHE on each CT pad at pad_yaw + the model's nose yaw;
    its bounds: the tail boom and the rotor disc): pad_clear only kept the drums off the pad centre, and a CT-R cap stood in
    mv_heli_ct_2's bounds at (4913, -2598, 686)"""
    MP = _mp(); fb = L.firebase(); out = []
    try:
        ap = MP.M.apache(); nose = float(ap.get('nose_yaw', -90.0)) if ap else -90.0
        for p in fb['pads']:
            f = W.PL.footprint(MP.S.APACHE['model'], p[0], p[1], _gz(*p) + 2.0, fb['pad_yaw'] + nose)
            out.append(f)
    except Exception as ex:
        LOG.append('CT-R: parked heli footprints not read (%s): pad_clear only' % ex)
    return out


def ct_rev(W, rng):
    fb = L.firebase()
    runs = []
    for arc in LP.ct_rev_arcs():
        cur = []
        for q in LP.ct_rev_points(arc=arc):
            if q is None:
                if len(cur) > 1: runs.append(cur)
                cur = []
            else: cur.append(q)
        if len(cur) > 1: runs.append(cur)
    # (gen 10) 'sandbag_' never matched (the placer's model names are paths): the firebase's own bag wall (h3) and the neighbouring
    # CT-R caps (h2, 1 u past a piece's end since gen 10) blocked 5 of the 14 dropped pieces. They are soft now; rmax keeps every
    # piece inside the bag wall (its inner face r wire_r - 16.8, the drums' outer edge and the cap 16 u off the centre line)
    soft = ('keepout/pad', 'keepout/track', 'keepout/fuel', 'keepout/tower', 'models/mv/sandbag_w_h3/', 'models/mv/sandbag_w_h2/', 'models/mv/sandbag_w_h1/')
    rmax = fb['wire_r'] - 16.8 - 16.0
    helis = _heli_fps(W)
    def ok(p, q):
        mid = ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2)
        if not all(min(math.dist(p, pd), math.dist(q, pd), math.dist(mid, pd)) - LP.REV_T / 2.0 >= fb['pad_clear'] + 2.0 for pd in fb['pads']): return False
        if max(math.dist(p, fb['centre']), math.dist(q, fb['centre'])) > rmax + 0.5: return False
        # playtest 9b: no stub of it behind a gun nest (a lone 55-u stack stood in the gunner's back between the two west nests)
        if any(math.dist(mid, LP.pol(fb['centre'], fb['wire_r'] - 6.0, na)) < 150.0 for na, _ in fb['nests']): return False
        if helis:
            f = _fp(p, q, 40.0, _gz(*mid) - 10.0, _gz(*mid) + 34.1 * LP.REV_TIERS + 40.0, 'CT-R')
            f['h'] = (f['h'][0] + 2.0, f['h'][1])
            if any(W.PL.overlap(f, h_, W.PL.skip_degenerate) for h_ in helis): STATS['CT-R heli footprint'] += 1; return False
        return True
    # (gen 11) the chords of an arc (about 96 u) are fitted first, each trying the radius of the one before it first, then what meets is
    # built as one run (revet_run). gen 10 built a full-height stack per chord: lone 96-u "chimneys" 45 u over the bag wall
    rads = (0.0, -8.0, -16.0, -24.0, -40.0, -56.0, -72.0); fracs = ((0.0, 1.0), (0.0, 0.6), (0.4, 1.0), (0.2, 0.8), (0.0, 0.45), (0.55, 1.0))
    def zf(p, q):
        g_ = _gzv(np.linspace(p[0], q[0], 6), np.linspace(p[1], q[1], 6)); return float(g_.min()), float(g_.min()) + 34.1 * LP.REV_TIERS + 38.0
    clear = lambda p, q: math.dist(p, q) < 1.0 or (ok(p, q) and blocked(W, p, q, LP.REV_T, *zf(p, q), 'CT-R', soft=soft) is None)
    lines = []; C_ = fb['centre']
    for run in runs:
        xy = [(q[2], q[3]) for q in run]; pcs = _resample(xy, 96.0); cur = None; last = 0.0
        for a, b in zip(pcs[:-1], pcs[1:]):
            a2, b2 = _fit_piece(W, a, b, C_, LP.REV_T, zf, 'CT-R', soft=soft, radial=(last,) + tuple(r for r in rads if r != last), fracs=fracs, ok=ok)
            if a2 is None:
                LOG.append('CT-R (%.0f, %.0f)-(%.0f, %.0f): left out, %s' % (a[0], a[1], b[0], b[1], b2)); STATS['CT-R dropped'] += 1; cur = None; continue
            if abs(math.dist(a2, b2) - math.dist(a, b)) < 2.0: last = min(rads, key=lambda r: abs(r - (math.dist(a2, C_) - math.dist(a, C_))))
            if cur is not None and math.dist(cur[-1], a2) < 64.0:
                # they meet: one wall. A short jog between two radii: the bend goes to its middle, or the jog itself becomes a chord when it is free
                m_ = ((cur[-1][0] + a2[0]) / 2.0, (cur[-1][1] + a2[1]) / 2.0)
                if math.dist(cur[-1], a2) < 1.0: cur.append(b2); continue
                if math.dist(cur[-1], a2) < 30.0 and clear(cur[-2], m_) and clear(m_, b2): cur[-1] = m_; cur.append(b2); continue
                if clear(cur[-1], a2): cur += [a2, b2]; continue
            cur = [a2, b2]; lines.append(cur)
    # (the low parts' bag tops, about z 704, are what check_spawn asks for. S1b / CT pilot spots: at 690 43 / 15 and 133, at 699 36 / 10 and 122, at 703
    # or more 35 / 10 and 116)
    for ln in lines:
        LT = sum(math.dist(p, q) for p, q in zip(ln, ln[1:]))
        # (a run of one short piece takes four courses of bags straight on the drums: as high, wider at eye height: CT pilot spots 120 -> 116)
        if LT < REV_LONE: lv = [(0.0, LT, 1, 'sandbag_w_h2', REV_LID) if LT > 70.0 else (0.0, LT, 1, 'sandbag_w_h3', 0.0)]
        else: lv = [(0.0, REV_STEP, 1, 'sandbag_w_h2', REV_LID), (REV_STEP, LT - REV_STEP, LP.REV_TIERS, 'sandbag_w_h1', 0.0), (LT - REV_STEP, LT, 1, 'sandbag_w_h2', REV_LID)]
        revet_run(W, ln, lv, 'CT-R', face=+1.0, soft=soft)
        LOG.append('CT-R run: %.0f u, %d bends, (%.0f, %.0f) -> (%.0f, %.0f)%s' % (LT, len(ln) - 2, ln[0][0], ln[0][1], ln[-1][0], ln[-1][1], '' if LT >= REV_LONE else ', low'))


def ct_gate(W):
    """CT-G: a timber sill (two logs, 24 u) with a 4-course sandbag wall (76 u) on it: 100 u, the bags' own cap clip over it"""
    P = _P(); MP = _mp()
    g_, u_, v_ = LP.ct_gate_frame(); why = None
    for du, dv, fr in ((0.0, 0.0, 0.0), (20.0, 0.0, 0.0), (0.0, 0.0, 0.15), (40.0, 0.0, 0.0), (20.0, 0.0, 0.2), (60.0, 10.0, 0.0), (40.0, 10.0, 0.25)):
        a, b = [(p[0] + u_[0] * du + v_[0] * dv, p[1] + u_[1] * du + v_[1] * dv) for p in LP.ct_gate_wall()]
        a = (a[0] + (b[0] - a[0]) * fr, a[1] + (b[1] - a[1]) * fr)
        g0 = min(_gz(*a), _gz(*b))
        why = blocked(W, a, b, 36.0, g0, g0 + LP.CT_GATE_TOP, 'CT-G', soft=('keepout/track', 'keepout/walk'))      # (playtest 9b: walk: the west nest's lane; it cost the wall 20 u)
        if why is None: break
    if why:
        LOG.append('CT-G: left out (%s)' % why); return
    poles = Poles(np.random.RandomState(53407))
    L_ = math.dist(a, b); ux, uy = (b[0] - a[0]) / L_, (b[1] - a[1]) / L_; nx, ny = -uy, ux
    for sd in (-1.0, 1.0):
        for z in (g0 + 6.0, g0 + 18.0):
            poles.log([(a[0] + nx * sd * 8.0, a[1] + ny * sd * 8.0, z), (b[0] + nx * sd * 8.0, b[1] + ny * sd * 8.0, z)], 6.5)
    for t_ in (0.0, 1.0):
        px, py = a[0] + (b[0] - a[0]) * t_, a[1] + (b[1] - a[1]) * t_
        for sd in (-1.0, 1.0): poles.post(px + nx * sd * 20.0 + ux * (12 if t_ == 0 else -12), py + ny * sd * 20.0 + uy * (12 if t_ == 0 else -12), g0 - 10.0, g0 + 96.0, 6.5, 4.0)
    poles.put(W, 'CT-G')
    W.bag_line(a, b, layers=4, z=g0 + 24.0, tag='wall')      # (gen 10 check 6) on the two-log sill, not the ground: as drum_revet's caps (B2 #9 (a))
    reserve(W, a, b, 40.0, g0 - 10.0, g0 + LP.CT_GATE_TOP, 'CT-G')
    LOG.append('CT-G: (%.0f, %.0f) -> (%.0f, %.0f), %.0f u, top %.0f' % (a[0], a[1], b[0], b[1], L_, g0 + 24.0 + 76.0))


def greedy_screen(W, ring, exits, kind, put, h, t, r_in=(200.0, 290.0), r_stub=(270.0, 340.0), lane_deg=14.0, soft=(), clear=36.0, lane=64.0,
                  lengths=(96.0, 128.0, 160.0, 192.0, 224.0), max_pieces=10, ok=None):
    """a spawn screen in a cluttered ring: straight pieces chosen greedily to close the most still-open bearings (seen from the ring
    centre), every piece clear of every recorded solid by `clear` and of the other pieces by `lane`. An exit bearing (walk lanes, the
    gate track, the kit) stays open within lane_deg for pieces nearer than r_stub[0]: only a stub further out may cross it, so the walk
    out is a dog-leg. -> (pieces, covered fraction)"""
    cov = np.zeros(720, bool)                         # 0.5-deg bins
    def bins(a, b):
        ba, bb = LP.brg(ring, a), LP.brg(ring, b); d = LP.adiff(bb, ba)
        lo = ba if d > 0 else bb; n = int(abs(d) / 0.5) + 1
        return (np.round((lo + np.arange(n) * 0.5) / 0.5).astype(int)) % 720
    cands = []
    for r_ in np.arange(r_in[0], r_stub[1] + 1.0, 15.0):
        for cb in np.arange(0.0, 360.0, 4.0):
            for L_ in lengths:
                for dy in (0.0, -20.0, 20.0):
                    c = LP.pol(ring, r_, cb); tang = cb + 90.0 + dy
                    a = (c[0] - math.cos(math.radians(tang)) * L_ / 2.0, c[1] - math.sin(math.radians(tang)) * L_ / 2.0)
                    b = (c[0] + math.cos(math.radians(tang)) * L_ / 2.0, c[1] + math.sin(math.radians(tang)) * L_ / 2.0)
                    if ok is not None and not ok(a, b): continue
                    bn = bins(a, b)
                    rmin = min(math.dist(ring, a), math.dist(ring, b), r_)
                    crosses = any(abs(LP.adiff(e, LP.brg(ring, q))) < lane_deg for e in exits for q in (a, b, c)) or any(
                        ((int(round(e / 0.5)) % 720) in set(bn.tolist())) for e in exits)
                    if crosses and rmin < r_stub[0]: continue
                    cands.append((a, b, bn, r_))
    placed = []; tested = Counter()
    for it in range(max_pieces):
        best = None
        order = sorted(cands, key=lambda q: -int((~cov[q[2]]).sum()))
        for a, b, bn, r_ in order:
            gain = int((~cov[bn]).sum())
            if gain < 12: break                         # < 6 deg new
            if any(_seg_dist(a, b, p_, q_) < lane + t for p_, q_ in placed): continue
            g0 = min(_gz(*a), _gz(*b))
            why = blocked(W, a, b, t + 2.0 * clear, g0, g0 + h, kind, soft=soft)
            tested[why.split(' at ')[0] if why else 'ok'] += 1
            if why: continue
            best = (a, b, bn); break
        if best is None: break
        a, b, bn = best
        if put(a, b):
            placed.append((a, b)); cov[bn] = True
        cands = [q for q in cands if not (q[0] == a and q[1] == b)]
    LOG.append('%s: %d pieces, %.0f %% of the bearings round the ring closed; exits kept %s; candidates refused: %s' % (
        kind, len(placed), cov.mean() * 100.0, ', '.join('%.0f' % e for e in exits), ', '.join('%s %d' % kv for kv in tested.most_common(5))))
    return placed, float(cov.mean())


def _seg_dist(a, b, c, d):
    """distance between segments ab and cd (2D)"""
    def pd(p, a, b):
        ax, ay = b[0] - a[0], b[1] - a[1]; l2 = ax * ax + ay * ay or 1e-9
        t_ = max(0.0, min(1.0, ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / l2))
        return math.hypot(p[0] - a[0] - ax * t_, p[1] - a[1] - ay * t_)
    if LP._seg_x(a, b, c, d) is not None: return 0.0
    return min(pd(a, c, d), pd(b, c, d), pd(c, a, b), pd(d, a, b))


M102_R = 204.0         # u from the howitzer's pivot that must stay free of a screen (trail end at 200)
M102_COVER = (((3520.0, -2998.0), (3592.0, -2874.0), 3, 'sandbag_w_h1'),)      # what hides the US spawn
# instead: a drum wall right behind gun pit 1's bags (outside M102_R). Found by search on check_spawn's own sight lines, for gen 11's walls and net
M102_MUZZLE = 158.0     # and on the other side its barrel's (152 u, level while it lays up)
M102_TAIL = (320.0, 60.0)      # where the trail points: opposite the aim, for aims of 80-200 deg (from the firebase to every flag: 100-171)


def ct_screen(W):
    """CT-S: the firebase ring is boxed in by the FDC bunker, gun pit 1, the mast and two walk lanes, so the layout_perim circle
    (MV_PERIM_CT_SCREEN=circle) loses most of its pieces; the default is greedy_screen with exits at the walk lanes, the gate track,
    the FDC / ammo point and the TOC"""
    sc = LP.ct_screen()
    put = lambda a, b: drum_revet(W, a, b, 3, 'sandbag_w_h1', 'CT screen', face=+1.0, soft=('keepout/seat', 'keepout/walk'))
    # (map join) our M102 is 200 u from its pivot to the end of the trail (the M101 is shorter) and the whole carriage turns with the aim: no piece
    # where the trail swings (M102_TAIL), else the trail of gun 1 goes through its drums
    guns = L.firebase()['guns'] if __import__('mv_models').pick('howitzer')['variant'] == 'proc' else ()
    def clear_of_guns(a, b):
        for t in np.linspace(0.0, 1.0, max(2, int(math.dist(a, b) / 8.0) + 1)):
            q = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
            if any(math.dist(q, g) < M102_R + LP.REV_T / 2.0 and abs(LP.adiff(LP.brg(g, q), M102_TAIL[0])) < M102_TAIL[1] for g in guns): return False
            if any(math.dist(q, g) < M102_MUZZLE + LP.REV_T / 2.0 and abs(LP.adiff(LP.brg(g, q), M102_TAIL[0] - 180.0)) < M102_TAIL[1] for g in guns): return False
        return all(_seg_dist(a, b, c, d) >= 48.0 + LP.REV_T for c, d in cover)
    cover = []
    for a, b, tiers, cap in (M102_COVER if guns else ()):
        if clear_of_guns(a, b) and drum_revet(W, a, b, tiers, cap, 'CT screen', face=-1.0, soft=('keepout/seat', 'keepout/walk')): cover.append((a, b))
    if os.environ.get('MV_PERIM_CT_SCREEN', 'greedy') == 'circle':
        return _screen(W, sc['ring'], LP.CT_SCREEN, sc['ops'] + [(o, True) for o in _lane_openings(W, sc['ring'])], 'CT screen', put,
                       soft=('keepout/seat', 'keepout/track'), radial=(0.0, -15.0, 20.0, 40.0, -25.0, 60.0))
    trk = [LP.brg(sc['ring'], g['c']) for g in W.PL.items if g.get('model') == 'keepout/track.vmdl' and 150.0 < math.dist(g['c'], sc['ring']) < 330.0]
    ex = LP.merge_openings([(o, True) for o, _ in sc['ops']] + [(o, True) for o in _lane_openings(W, sc['ring']) + trk], dict(LP.CT_SCREEN, open_w=150.0))
    exits = [o for o, _ in ex]
    return greedy_screen(W, sc['ring'], exits, 'CT screen', put, LP.CT_SCREEN['h'], LP.REV_T, soft=('keepout/seat', 'keepout/walk'), clear=16.0, r_in=(170.0, 290.0), ok=clear_of_guns, lengths=(64.0, 96.0, 128.0, 160.0, 192.0, 224.0), max_pieces=14,
                         lane_deg=12.0)


WIRE_DEBUG = Counter()


def _wire_line(W, a0, a1, rp):
    """playtest 9b: the line of the wire over one arc: for every degree the radius that keeps WIRE_WALK u off everything solid (a man can walk
    between the wire and a bunker: no closed pocket), as near WIRE_R0..R1 and as smooth as it goes (a shortest path over radius steps of 15 u)"""
    c = L.CT_BASE; th = np.linspace(a0, a1, max(3, int(round((a1 - a0) / 1.0)) + 1)); rs = np.arange(LP.WIRE_R0 - 15.0, LP.WIRE_R1 + 246.0, 15.0); C = np.zeros((len(th), len(rs)))
    for i, t in enumerate(th):
        for j, r in enumerate(rs):
            x, y = LP.pol(c, r, t); g = _gz(x, y); cost = abs(r - rp) / 60.0 + max(0.0, abs(g - L.CT_Z) - 8.0) / 25.0
            why = Counter(); no = None
            # a man's width clear where there is room; where the map's edge stands right behind a bunker (south and east) the wire squeezes through
            for q_, extra in ((14.0, 80.0), (36.0, 22.0), (WIRE_WALK, 6.0)):
                if not W.free_solid(x, y, q_, h=60.0, why=why, ignore=WIRE_SIGNS + ('claymore', '/concertina')): cost += extra; no = (list(why) or ['?'])[0] if extra > 50.0 else None; break
            if no is None and W.hull_hits(x, y, g + 6.0, g + 60.0, r=16.0): no = 'mesh'; cost += 80.0
            if no is None and float(L.slope(x, y)) > 24.0: no = 'slope'; cost += 30.0
            if no: WIRE_DEBUG[(int(round(t)) % 360, int(r))] = no
            C[i, j] = cost
    D = C[0].copy(); back = []; jump = np.abs(rs[:, None] - rs[None, :]) / 15.0; J = jump ** 2 * 0.35 + np.where(jump > 2.0, 1e3, 0.0)
    for i in range(1, len(th)): S_ = D[None, :] + J; k = S_.argmin(1); back.append(k); D = S_[np.arange(len(rs)), k] + C[i]
    j = int(D.argmin()); path = [j]
    for k in back[::-1]: j = int(k[j]); path.append(j)
    path = path[::-1]; r = rs[path].astype(float); bad = C[np.arange(len(th)), path] >= 60.0
    for _ in range(3): r[1:-1] = 0.25 * r[:-2] + 0.5 * r[1:-1] + 0.25 * r[2:]
    return [LP.pol(c, r_, t) for r_, t in zip(r, th)], [float(t) for t, q in zip(th, bad) if q]


WIRE_WALK = 58.0
STRIPS_ON = os.environ.get('MV_CT_STRIPS', '1') != '0'
STRIP_GAP, STRIP_CELL, STRIP_BAND, STRIP_IN, STRIP_PAD = 90.0, 40.0, 34.0, 80.0, 14.0      # ct_strips: how wide a walk between the coils and the next solid still counts as a pocket; its grid; the wire's own half width; how far
                                                                                           # from the wire a solid's own footprint counts (a bunker's box is wider than its wall); what the boxes reach over their cells: no slit is left
STRIP_NOT = ('keepout/', '/concertina', 'claymore', 'marker', 'sign', 'camo_net', 'foliage', 'fern', 'tree', 'banyan', 'bamboo', 'yucca')


def ct_strips(W, lines):
    """(25 Dec 2026) the walks behind the US bunkers and the bag ring, between them and the wire, are 10-60 u wide and lead nowhere; bots walked in and stuck (2940 -3532,
    3520 -1790, 4664 -1997, 4561 -1913, 4608 -1959). No nav in the wire, nor inside it wherever wire and the next solid are under STRIP_GAP apart: 40-u cells merged into the
    largest boxes. They take the place of the wire's own boxes (one per 3 deg), so there are hardly more of them. The openings in the wire stay as wide as they were. A man can
    still walk there. The jerry cans at a bunker's mouth (3640 -2055): mv_entities.can_rows"""
    C, c = STRIP_CELL, L.CT_BASE; LN = [np.array(l, float) for l in lines]; n0 = [int(round(v / C)) for v in c]; k = np.arange(-int(2200.0 // C), int(2200.0 // C)) + 0.5
    X, Y = np.meshgrid((n0[0] + k) * C, (n0[1] + k) * C, indexing='ij'); dw = np.full(X.shape, 1e9); ds = dw.copy()
    for P in LN:
        for a, b in zip(P[:-1], P[1:]):
            v = b - a; t = np.clip(((X - a[0]) * v[0] + (Y - a[1]) * v[1]) / max(float(v @ v), 1e-9), 0.0, 1.0); dw = np.minimum(dw, np.hypot(X - a[0] - t * v[0], Y - a[1] - t * v[1]))
    for f in W.PL.items:
        if f['z'][1] - f['z'][0] < 26.0 or math.dist(f['c'], c) > 2300.0 or any(q in f.get('model', '') for q in STRIP_NOT): continue
        dx, dy = X - f['c'][0], Y - f['c'][1]; co, si = math.cos(f['a']), math.sin(f['a'])
        ds = np.minimum(ds, np.hypot(np.maximum(np.abs(dx * co + dy * si) - f['h'][0], 0.0), np.maximum(np.abs(dy * co - dx * si) - f['h'][1], 0.0)))
    A = np.concatenate(LN); th = np.arctan2(A[:, 1] - c[1], A[:, 0] - c[0]); r = np.hypot(A[:, 0] - c[0], A[:, 1] - c[1]); o = np.argsort(th)
    inside = np.hypot(X - c[0], Y - c[1]) < np.interp(np.arctan2(Y - c[1], X - c[0]), th[o], r[o], period=2 * math.pi)
    no = (dw < STRIP_BAND) | (inside & (dw + ds < np.where(ds > 0.0, 40.0 + STRIP_GAP, STRIP_IN)))
    ang = lambda p: math.atan2(p[1] - c[1], p[0] - c[0]); LN.sort(key=lambda P: ang(P[len(P) // 2])); n = 0
    def box(x0, y0, x1, y1):
        zs = [_gz(x, y) for x in np.linspace(x0, x1, 4) for y in np.linspace(y0, y1, 4)]; W.sites.setdefault('nav_shut', []).append((float(x0), float(y0), min(zs) - 24.0, float(x1), float(y1), max(zs) + 90.0))
    for P, Q in zip(LN, LN[1:] + LN[:1]):                  # an opening: the end of one run, the start of the next (they run counter-clockwise)
        g = math.dist(P[-1], Q[0]); m = (P[-1] + Q[0]) / 2.0
        if g < 700.0:                                       # the opening itself and the way in from it, 260 u toward the base's middle
            u = (np.array(c, float) - m) / math.dist(c, m); al = (X - m[0]) * u[0] + (Y - m[1]) * u[1]; t = np.clip(al, 0.0, 260.0); no &= np.hypot(X - m[0] - t * u[0], Y - m[1] - t * u[1]) >= min(g / 2.0, 120.0) - 26.0 + STRIP_PAD + C * 0.71
        for p, q in ((P[-1], P[-min(3, len(P))]), (Q[0], Q[min(2, len(Q) - 1)])): n += 1; box(min(p[0], q[0]) - 26.0, min(p[1], q[1]) - 26.0, max(p[0], q[0]) + 26.0, max(p[1], q[1]) + 26.0)
    S = no.copy()
    while S.any():                                          # the largest rectangle left, over and over
        h = np.zeros(S.shape[1], int); best = (0,)
        for i in range(S.shape[0]):
            h = np.where(S[i], h + 1, 0); st = []
            if not h.any(): continue
            for j in range(len(h) + 1):
                v = int(h[j]) if j < len(h) else 0; s0 = j
                while st and st[-1][1] > v:
                    s0, hh = st.pop()
                    if hh * (j - s0) > best[0]: best = (hh * (j - s0), i - hh + 1, s0, i + 1, j)
                if v and (not st or st[-1][1] < v): st.append((s0, v))
        _, i0, j0, i1, j1 = best; S[i0:i1, j0:j1] = False; n += 1
        q = C / 2 + STRIP_PAD; box(X[i0, 0] - q, Y[0, j0] - q, X[i1 - 1, 0] + q, Y[0, j1 - 1] + q)
    LOG.append('CT-W: no nav in the wire and in the strips behind it (bunkers, bag ring): %d cells of %.0f u, %d boxes; openings %s' % (int(no.sum()), C, n, ', '.join('%.0f' % math.dist(P[-1], Q[0]) for P, Q in zip(LN, LN[1:] + LN[:1]))))
    return n


def ct_wire(W, rng):
    """CT-W: triple concertina (SP2's `concertina` prop: two base coils side by side and one on top) all round the firebase, open only at the
    gate, the two sallies and the sap's mouth.
    playtest 9b (skink52: "the barbed wire is disrupted in places other than the path"): the coils stood in fixed slots on one circle and 29 of
    54 were left out where a bunker, a vehicle or a slope of 12 u stood in the slot. The wire is laid along a line now that goes round what is
    in its way (_wire_line), coil against coil, each pitched with the ground; the player clip follows the same line without a break"""
    MP = _mp()
    # (SP3 review) SP2's prop is `concertina_triple` (two base coils + one on top, pickets, 128 x 80; local +x along the line,
    # -y outside), not `concertina`: with the old name CT-W could never be placed
    name = 'concertina_triple'
    if name not in getattr(W, 'built', ()):
        LOG.append('CT-W: %s prop not built (tools/p_perim.py, SP2): wire left out' % name); return
    lo, hi = W.B(MP.S.mv(name)); clen = max(hi[0] - lo[0] - 8.0, 32.0); rp = (LP.WIRE_R0 + LP.WIRE_R1) / 2.0 - 15.0; n = 0; fps = []; forced = []; lines = []
    for (a0, a1) in LP.ct_wire_arcs():
        line, bad = _wire_line(W, a0, a1, rp); forced += bad
        LT = sum(math.dist(p, q) for p, q in zip(line, line[1:])); m = max(1, int(round(LT / clen))); st = LT / m
        for k in range(m):
            (x0, y0), _, _ = _at_run(line, st * k + 0.01); (x1, y1), _, _ = _at_run(line, st * (k + 1) - 0.01); x, y = (x0 + x1) / 2.0, (y0 + y1) / 2.0
            # the line runs counter-clockwise: the prop's +x along it, its -y (the outer coil) away from the base
            yaw = math.degrees(math.atan2(y1 - y0, x1 - x0)); pitch = -math.degrees(math.atan2(_gz(x1, y1) - _gz(x0, y0), st)); z = (_gz(x0, y0) + _gz(x1, y1) + 2.0 * _gz(x, y)) / 4.0
            f_ = W.PL.footprint(MP.S.mv(name), x, y, z, yaw)
            # rolled with the ground across it too (half a coil's width out, two coils at the hill's north-west edge hung 13 u over the slope)
            nx, ny = -math.sin(math.radians(yaw)) * 32.0, math.cos(math.radians(yaw)) * 32.0; roll = max(-14.0, min(14.0, math.degrees(math.atan2(_gz(x + nx, y + ny) - _gz(x - nx, y - ny), 64.0))))
            if W.prop(name, x, y, z, yaw + rng.uniform(-1.5, 1.5), pitch=pitch, roll=roll, solid='0', check=False, reg=False, tag='slope', scale=(st + 8.0) / (clen + 8.0),
                      fademindist='%g' % WIRE_FADE[0], fademaxdist='%g' % WIRE_FADE[1], disableshadows='1') is not None: n += 1; fps.append(f_)
        for p, q in zip(line[::3] if (len(line) - 1) % 3 == 0 else line[::3] + [line[-1]], (line[::3] if (len(line) - 1) % 3 == 0 else line[::3] + [line[-1]])[1:]):
            gp, gq = _gz(*p), _gz(*q)
            _clip_ridge(W, p, q, 6.0, min(gp, gq) - 12.0, max(gp, gq) + WIRE_CLIP_H)
            # (playtest 10) no clip in it: a man in the wire is slowed and cut by the script (LAYOUT.wire, src/47_wire.js). Bots keep out: no nav in the band
            if not STRIPS_ON: W.sites.setdefault('nav_shut', []).append((min(p[0], q[0]) - 26.0, min(p[1], q[1]) - 26.0, min(gp, gq) - 24.0, max(p[0], q[0]) + 26.0, max(p[1], q[1]) + 26.0, max(gp, gq) + 90.0))
        lines.append(line)
        BUILT.setdefault('wire', []).append([[round(float(x), 1), round(float(y), 1)] for x, y in line])
        W.sites.setdefault('wire', []).append([[round(float(x), 1), round(float(y), 1), round(float(_gz(x, y)), 1)] for x, y in line])
        LOG.append('CT-W: %.0f-%.0f deg, %.0f u, %d coils, r %.0f..%.0f' % (a0, a1, LT, m, min(math.dist(p, L.CT_BASE) for p in line), max(math.dist(p, L.CT_BASE) for p in line)))
    if STRIPS_ON and lines: STATS['CT-W nav boxes'] += ct_strips(W, lines)
    for f_ in fps: W.PL.add(f_)
    STATS['CT-W coils'] += n
    LOG.append('CT-W: %d concertina coils, %s, open at %s%s' % (n, 'clip %.0f u over the ground (ridged)' % WIRE_CLIP_H if INNER_CLIPS else 'no clip (it slows and cuts: LAYOUT.wire)', LP.WIRE_GAPS, '; WARN close to something at %s' % ', '.join('%.0f' % t for t in forced) if forced else ''))


def ct_depot(W, rng):
    """PT9 phase B: the freed north pad's PSP disc becomes a supply depot (3 CONEX in an L, doors to the base centre, a drum revetment
    on the north and east, a pallet stack, two sandbag blast walls)"""
    d = LP.ct_depot()
    if d is None: return
    if os.environ.get('MV_PERIM_DEPOT', '0') != '1':
        LOG.append('CT depot: off (MV_PERIM_DEPOT=1; firebase() already puts a crew tent and kit in the freed north pad disc)'); return
    MP = _mp(); c = d['c']; face = d['face']; loc = lambda lx, ly: MP.local(c[0], c[1], face, lx, ly)
    for (lx, ly, yw) in ((-60.0, 110.0, 0.0), (40.0, 110.0, 0.0), (-60.0, -40.0, 90.0)):
        x, y = loc(lx, ly)
        if W.prop('conex', x, y, None, face + yw + 180.0, check=True, pad=4.0) is not None: STATS['CT depot conex'] += 1
    for (lx, ly) in ((90.0, -20.0), (90.0, -90.0)):
        x, y = loc(lx, ly); W.stack('cargo_pallet', x, y, face + rng.uniform(-8, 8), 2, jitter=rng)
    drum_revet(W, loc(-160.0, 200.0), loc(140.0, 200.0), 2, 'sandbag_w_h2', 'CT depot', face=-1.0)
    drum_revet(W, loc(-180.0, -160.0), loc(-180.0, 180.0), 2, 'sandbag_w_h2', 'CT depot', face=+1.0)
    W.bag_line(loc(160.0, 40.0), loc(160.0, -140.0), layers=3)
    W.bag_line(loc(-20.0, -170.0), loc(120.0, -170.0), layers=3)


# ---------------------------------------------------------------- entry
def build(W):
    STATS.clear(); NETWHY.clear(); del LOG[:]; _CAPK[0] = 0
    BUILT.update(pieces=[], t_runs=[], gates=[], net=None, nets=[], wire=[], ports=[])
    if not LP.ON:
        print('perimeter (PLAN_SPAWN SP3): off (MV_PERIM=0)'); return None
    rng = np.random.RandomState(52201)
    pl = None
    if os.environ.get('MV_PERIM_T', '1') != '0':
        pl = t_wall(W, rng)
        t_gates(W, pl, rng)
        t_net(W)                                     # before the screen: the net's corner posts take the first pick
        t_net2(W)                                    # gen 10 (S1c): toward K3 / K2
        t_screen(W, rng)
        # playtest 9b (skink52: "a big wall running SE->NW ... seems out of place"): the covered way (t_covered: a 96-u log wall beside the walk from the
        # spawn screen to the command post, against eyes in the valley) stood alone in the camp. The palisade round the camp (gen 9) hides that walk
        # by itself: of all ground cells outside, 64 instead of 38 see a point of the walk (the added ones over 1,000 u off), the spawn points
        # the same 21 either way (hard sight lines, no trees; simulated). MV_PERIM_COVERED=1 puts it back
        if os.environ.get('MV_PERIM_COVERED', '0') == '1': t_covered(W)
        t_punji(W, pl, rng)
        k1_lip(W)
    if os.environ.get('MV_PERIM_CT', '1') != '0':
        ct_gate(W)
        ct_net(W)                                    # gen 10 (S1c): before CT-R / the screen, as the T net, so its posts get their pick
        ct_rev(W, rng)
        ct_screen(W)
        ct_wire(W, rng)
        ct_depot(W, rng)
    if pl is not None:
        for w_ in LP.tail_conflicts() + LP.pit_conflicts(): LOG.append('WARN ' + w_)
    print('perimeter (PLAN_SPAWN SP3): %s' % ', '.join('%s %d' % kv for kv in sorted(STATS.items())))
    for l_ in LOG: print('  ' + l_)
    write_built()
    return pl


def write_built(path=None):
    """(SP3 review) the as-built plan view as json: T runs, gates, every straight piece that stood (kind, a, b, thickness, z), the net.
    MV_PERIM_JSON overrides the path (default out/perimeter.json, beside the other generated json; never in the addon)."""
    import json
    path = path or os.environ.get('MV_PERIM_JSON') or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out', 'perimeter.json')
    try:
        with open(path, 'w') as f: json.dump(dict(BUILT, t_top=LP.T_TOP, log=list(LOG)), f, indent=0)
    except OSError as ex:
        print('  perimeter json not written (%s)' % ex)
