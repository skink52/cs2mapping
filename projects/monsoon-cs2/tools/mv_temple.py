"""mg_monsoon temple D (overhaul 5, track D): a walled Angkor-style complex on the widened knoll (layout.TEMPLE, r 560 / foot 1000).
docs/OVERHAUL_5.md section 5 and docs/OVERHAUL_5_STOCK.md section 3.4-3.8; plan out/scratch_ov5/temple/temple_plan.json.

  C3  outer enclosure: world-mesh walls 320 u over the highest ground of each run, 48 thick, footing 64 u under the lowest; west x 1750,
      north y 1900, east x 3450, the river closes the south. Gopuras: a triple at the west (1750, 900), singles north (2600, 1900) and
      east (3450, 1000). Breaches: (2100, 1900), (3450, 1550) and (1750, 1500), where the village trail comes in.
  C2  the gallery on a stone terrace (court floor zc): 1080 x 960, an outer wall 200 u over the court with baluster windows, a roofed walk
      112 wide on an open colonnade, four axial gopuras, four corner towers, two collapsed bays (north-east, west) as flank routes.
  C1  the central terrace (+80 ledge, +144 top) and the stepped prasat; the DShK on its top (layout.mounted_guns).
  West: the causeway from the B court (x 1520..1640, naga rails on posts), the cruciform stair up to the C2 west gopura, two libraries.
  South: a ghat landing at the C2 south gopura and a flight west along the bank to the ford.
Flag D in the south-west court (layout.TEMPLE_FLAG), aid D in the roofed west gallery (W.sites['aid_pref']).

Every wall, gopura body, tower, terrace, stair and causeway that must block sight or carry a player is a WORLD MESH (props never occlude,
cs2-gotchas 212/215). The ornament is the stock hr_aztec / de_ancient kit (mv_stock.TEMPLE_KIT) as prop_static, placed by a model-space
anchor on a measured face (orient.py in out/scratch_ov5/trackd: which side of each piece is its flat back). The lions are skink52's
"Stone lion" pair (guardian_statue / guardian_statue_l, docs/CREDITS.md).

The wall builder here is local (boxes per run, footing under the lowest ground); OVERHAUL_5 names a shared mv_khmer.wall_run (track W).
When that lands the C3 runs can move to it: _wall_run() keeps the same arguments (axis line, span, top, thickness, gaps).

AI-generated (Claude) for skink52, 18 Dec 2026. Generated and unit tested only (see docs/OVERHAUL_5.md track D notes); not compiled.
"""
import math, os, zlib
import numpy as np
import mv_bevel as BV         # overhaul 7 mesh pass (MV_BEVEL=0: boxes as before)
import layout as L
import mv_stock as S
import mv_terrain as TER
import vmesh
import mv_places as MP
import mv_khmer as KH
import mv_placecheck as PCK
import mv_worn as WN          # playtest 10: worn stone for wall ends, roof edges and steps (MV_WORN=0: as before)
P = MP.P
ME = MP.ME

AZ = 'models/props/de_aztec/hr_aztec/'
DA = 'models/props/de_ancient/'
K = {n: p for p in S.TEMPLE_KIT for n in [p.split('/')[-1][:-5]]}
K.update({n.split('/')[-1][:-5]: n for n in S.RUBBLE + S.ROCKS + S.FERNS + S.BANYAN_M + S.ROOTS})
for _n in range(1, 6): K['hr_aztec_roots_edge_0%d' % _n] = AZ + 'aztec_foliage/hr_aztec_roots_edge_0%d.vmdl' % _n

WALL = 'materials/de_ancient/hr_ancient_wall_stone_04_grey_wet.vmat'
WALL_MOSS = 'materials/de_ancient/hr_ancient_wall_stone_04_moss_wet.vmat'
RUIN = 'materials/de_ancient/hr_ancient_wall_stone_01_moss_wet.vmat'
# overhaul 7 texture pass (the audit: the C2 terrace face, 1,064 x 281 u of one all-moss quad, and the green walls of the temple shots):
# Valve's grey / moss BLENDS of the same stones, painted with noisy moss (box(): paint on the outer face), so moss reads as moss on
# stone. mv_moss counts both as blends (ground moss added). MV_FULLMOSS=1: the old all-moss materials.
if os.environ.get('MV_FULLMOSS', '0') != '1':
    WALL_MOSS = 'materials/de_ancient/hr_ancient_blend_wall_stone_04_grey-moss-wet-b.vmat'
    RUIN = 'materials/de_ancient/hr_ancient_blend_wall_stone_01_grey-moss-wet-b.vmat'
    # overhaul 7 round 2: the topmoss blend of the same stone_04 (KH.TOPMOSS; MV_TOPMOSS=0 keeps the -b blend): moss also grows on its
    # ledges and tops by facing (vertex paint .y, written by World.shape for 'topmoss' materials)
    if KH.TOPMOSS: WALL_MOSS = KH.WALL_MOSS
PAVER = TER.ground_mat('materials/de_ancient/hr_ancient_ground_paver_01_wet.vmat')     # W6 fix pass: our dry copy (tools/mv_ground.py)
ROOF = 'materials/de_ancient/hr_ancient_roof_stone_01_grey_base.vmat'
if KH.TOPMOSS: ROOF = KH.ROOF                     # round 2: hr_ancient_blend_roofstone01-moss-topmoss-wet-b (layer A = this roof stone)
STEP = MP.STONE_TOP
NODRAW = TER.NODRAW
# overhaul 7 round 2: Valve's de_ancient repeat, 128 u (512 at scale 0.25; Hammer scale 0.0625 on the 2048 textures): KH.STONE_TEX
# (MV_VALVE_TEXSCALE=0: 1024, 256 u as before). STEP (mv_places.STONE_TOP = stone_01 grey) is in KH.ANCIENT_STONE too.
for _m in (WALL, WALL_MOSS, RUIN, PAVER, ROOF, STEP): vmesh.TEX_SIZE[_m] = KH.STONE_TEX

RISE, TREAD = 8.0, 12.0          # stair risers / treads (34 deg); the processional flights between two thresholds take what fits
C3 = dict(x0=1750.0, x1=3450.0, y1=1900.0, H=320.0, T=24.0)
C2 = dict(hx=540.0, hy=480.0, wall=32.0, walk=112.0, H=200.0)
STATS = dict(boxes=0, props=0, tris=0)
TRIS = {}                         # stock LOD0 tris (mv_stock.TEMPLE_KIT comments are not data: read once from the kit catalogue rows)
# round 6 (PLAN_R6 V7 / V8 / V15, 22 Dec 2026; each its own switch, default on; simulated, not compiled or seen in game):
# - MV_STONE_BLOCK_TEMPLE (V7, with mv_khmer's MV_STONE_BLOCK / MV_STONE_BLOCK_U): every temple mesh draws its wall / roof stone at one
#   block height (KH.block_scale: ~36-u courses, the stock kit's arch voussoirs and quoins; they were ~14-u courses, brick beside the
#   kit). UVs only. stone_01 (STEP) stays at 128 u on treads, risers, copings and balusters; RUIN bodies 60 u and taller take it.
# - MV_GALLERY_SOFFIT (V8): the gallery slab's underside in the plain roof stone (ROOF_PLAIN: its colour map is 0.84 of the wall stone's
#   value, measured), so the ceiling reads as a darker soffit of long slabs, not the wall's courses seen from below.
# - MV_GALLERY_CORBEL (V8): two corbel courses (8-u steps, out 8 and 16 u) along the outer wall's inner face from zc + 140 under the slab,
#   and an architrave beam over the colonnade's capitals (zc + 142), the Khmer gallery's stepped vault line. Non-solid dressing meshes
#   (physics none, vis-excluded): headroom, collision and nav are unchanged (the slab's soffit at zc + 152 and the capitals from
#   zc + 138 were already the lowest overhead; nothing new under zc + 140).
# - MV_PIER_RELIEF (V15): a carved kit relief tile (aztec_wall_04_surface_deco_*_64x64, x 0.31 = 20 u, on the shaft's 20-u flat between
#   its rounded arrises, back 0.5 u inside the face, grey_wet) on each colonnade pillar's walk face, its centre zc + 100..116 and the
#   tile by hash; the court face too on one pillar in two. solid 0, no shadow, fade 1600 / 2000.
# - MV_PIER_PLINTH (V15): the pillar's plinth as two plain stepped boxes (zc - 2..+7 at +5, +7..+11 at +3) instead of one bevelled block
#   whose rolled facets smeared the planar (box) mapping; the outline and height are the old one's (the old 3-u roll at its top edge
#   is now a 2-u step): the same footprint.
BLOCK_T = KH.STONE_BLOCK and os.environ.get('MV_STONE_BLOCK_TEMPLE', '1') != '0'
SOFFIT_ON = os.environ.get('MV_GALLERY_SOFFIT', '1') != '0'
CORBEL_ON = os.environ.get('MV_GALLERY_CORBEL', '1') != '0'
PIER_RELIEF = os.environ.get('MV_PIER_RELIEF', '1') != '0'
PIER_PLINTH = os.environ.get('MV_PIER_PLINTH', '1') != '0'
# gen 10 (22 Dec 2026; simulated, not compiled or seen in game): check_world 15 Z4, the temple stone z-fights new in gen 9 (13 pairs), at
# their causes (temple stub, gen10 J5 REPORT): MV_TEMPLE_ZF10=0 = as before, byte for byte.
# - the V8 corbels (12 pairs at the C2 ring, z 346-363): course 1 (zc + 140 .. 147) and course 2 (zc + 146 ..) overlapped 1 u in height,
#   so their end faces (0.5 u short of each run end) shared a plane (8 self-overlaps, 18 u2); course 2 and the architrave rose 4 u into
#   the slab, their ends 0.5 u inside its end face, and their backs 2 u into the wall, 0.5 u inside its end face at a collapsed bay
#   (4 pairs, 34-128 u2). Now the courses abut (140 .. 146 .. 152), course 2 and the architrave stop at the soffit (zc + 152), the backs
#   on the wall face, and each run stops 1.5 u (was 0.5) short of its ends (World.unfight moves the slab's soffit 0.75 u down, so the
#   slab's end face reaches under zc + 152): the same faces show (the buried tops and backs are NODRAW), none lies in another's plane.
# - the cruciform landing's two boxes beside the C2 west threshold and the ghat's box beside the south threshold (3 pairs, 47-88 u2 at
#   z 207; the geometry is gen 8's, where an overlay strip 1 u over it hid them from the check): see approaches().
# - E2c library doors (2 pairs, 107 u2 at z 180-196): the colonnettes' plinths stood 2 u into the library plinth with their outer face
#   0.5 u inside its edge (the door face 2.5 u into the wall). The face is set 3.5 u in: the plinths stop 1.5 u inside the edge.
ZF10 = os.environ.get('MV_TEMPLE_ZF10', '1') != '0'
SOFFIT = KH.ROOF_PLAIN            # materials/de_ancient/hr_ancient_roof_stone_01_grey_color_wet.vmat (no moss under a roof)
PIER_TILE = (0.31, 100.0, 16.0, (1600, 2000))     # scale, lowest centre over the floor, its hash range, fade


def W():
    return MP.W


def _shape(sh, s01=False, **kw):
    """(round 6 V7) W().shape(sh, **kw) with the temple's stone at one block height (KH.block_scale; s01: its stone_01 too when the
    mesh is a body 60 u and taller, KH.block_s01)"""
    with KH.block_scale(s01=s01 and KH.block_s01(sh), on=BLOCK_T):
        return W().shape(sh, **kw)


def _deco_mesh(shapes, name='deco'):
    """(round 6 V8) non-solid stone dressing as one world mesh: no physics, vis-excluded, lightmapped (the mv_dress_mil / mv_litter way),
    at the temple's block height"""
    if not shapes: return None
    sh = P.merge(*shapes) if len(shapes) > 1 else shapes[0]
    v, f, m = sh
    # (round 6 review) the stone tint World.shape gives the walls round it (mv_moss.stone_tint: macro value / hue by world position,
    # the soffit and concave-edge darkening): without it the corbels drew at tint 1, lighter than the wall and the soffit they meet
    ti = pa = None
    try:
        import mv_moss as MOSS
        st_ = getattr(W(), 'sites', None)
        ti = MOSS.stone_tint(v, f, m, None, st_.get('surfaces', ()) if isinstance(st_, dict) else ())
        if ti is not None: pa = np.zeros((len(v), 4))
    except Exception:
        ti = pa = None
    with KH.block_scale(s01=False, on=BLOCK_T):
        e = vmesh.mesh_node(vmesh.polymesh_open(v, f, m, paint=pa, tint=ti), W().group, bake=True, shadows=True, visexclude=True, physics='none')
    STATS['deco_' + name] = STATS.get('deco_' + name, 0) + sum(len(fc) - 2 for fc, mm in zip(f, m) if mm != NODRAW)
    return e


# ---------------------------------------------------------------- ground
def H(xs, ys):
    return np.asarray(L.height(np.asarray(xs, float), np.asarray(ys, float)), float)


def grect(x0, y0, x1, y1, step=24.0):
    """(lowest, highest) ground over a rectangle, the low side from the terrain MESH (mv_terrain.mesh_low) as well"""
    xa, xb = min(x0, x1), max(x0, x1); ya, yb = min(y0, y1), max(y0, y1)
    X, Y = np.meshgrid(np.linspace(xa, xb, max(2, int((xb - xa) / step) + 2)), np.linspace(ya, yb, max(2, int((yb - ya) / step) + 2)))
    h = H(X.ravel(), Y.ravel()); lo = min(float(h.min()), float(mesh_low(X.ravel(), Y.ravel()).min()))
    return lo, float(h.max())


def mesh_low(x, y):
    """mv_terrain.mesh_low, vectorised (that one calls layout.height per point, about 22 ms each: 9 s for 400 points)"""
    x = np.asarray(x, float); y = np.asarray(y, float)
    tx = np.floor(x / 512.0) * 512.0 + 256.0; ty = np.floor(y / 512.0) * 512.0 + 256.0
    cs = np.empty(len(x))
    for k in set(zip(tx.tolist(), ty.tolist())):
        cs[(tx == k[0]) & (ty == k[1])] = TER._tile_cs(*k)
    x0 = np.floor(x / cs) * cs; y0 = np.floor(y / cs) * cs; u = (x - x0) / cs; v = (y - y0) / cs
    h00 = H(x0, y0); h10 = H(x0 + cs, y0); h01 = H(x0, y0 + cs); h11 = H(x0 + cs, y0 + cs)
    a_ = np.where(u >= v, h00 + u * (h10 - h00) + v * (h11 - h10), h00 + v * (h01 - h00) + u * (h11 - h01))
    b_ = np.where(u + v <= 1, h00 + u * (h10 - h00) + v * (h01 - h00), h11 + (1 - u) * (h01 - h11) + (1 - v) * (h10 - h11))
    return np.minimum(a_, b_)


def gz(x, y):
    return float(H([x], [y])[0])


# ---------------------------------------------------------------- world mesh
def _outer_paint(lo, hi, nrm, seed):
    """(overhaul 7 texture pass) noisy moss on the vertices of a box's outer face (nrm), none on the others (galleries stay stone):
    0.1-0.7 by fBm, more over the top 16 u (ledges). nrm (0, 0): every vertex"""
    mz = BV.moss(base=0.38, amp=0.42, seed=seed, freq=1.0 / 140.0, top=hi[2], top_band=16.0, top_amt=0.3)
    nx, ny = (nrm or (0.0, 0.0))[:2]
    if abs(nx) < 0.5 and abs(ny) < 0.5: return mz
    k = 0 if abs(nx) > 0.5 else 1; sg = nx if k == 0 else ny
    face = hi[k] if sg > 0 else lo[k]
    return lambda p: mz(p) * max(0.0, 1.0 - abs(float(p[k]) - face) / 10.0)


def box(lo, hi, side=WALL, top=None, bottom=None, outer=None, nrm=None, keep=True, name='temple', bld=False, bev=None, gmoss=None):
    """an axis-aligned world-mesh box. top / bottom: materials of the up / down faces (None: side); outer + nrm: the material of the
    faces whose normal points along nrm (a wall's outer face). keep: a placer footprint (solid, so later props and the jungle keep out)
    bev: (overhaul 7) mv_bevel.bbox keywords (r, rt, seg, cseg, free (-x, +x, -y, +y)): rounded vertical arrises and a rolled top edge"""
    lo = [float(v) for v in lo]; hi = [float(v) for v in hi]
    if min(hi[i] - lo[i] for i in range(3)) < 0.5: return None
    sh = BV.wbox(lo, hi, side, **bev) if bev else None
    if sh is None and outer in (WALL_MOSS, RUIN) and 'blend' in outer:
        sh = BV.diced_box(lo, hi, side, nrm)            # (overhaul 7) a long outer face diced ~96 u so its moss paint can vary
    if sh is None: sh = P.box(lo, hi, mat=side)
    def rule(i, n):
        if n[2] > 0.9: return top or side
        if n[2] < -0.9: return bottom or side
        if outer and nrm is not None and n[0] * nrm[0] + n[1] * nrm[1] > 0.9: return outer
        return None
    sh = P.materials(sh, rule)
    pa = _outer_paint(lo, hi, nrm, zlib.crc32(name.encode()) % 997) if BV.ON and outer in (WALL_MOSS, RUIN) and 'blend' in outer else None
    _shape(sh, s01=RUIN in (side, outer), paint=pa, **(BV.smooth_kw(W()) if bev else {}), **({} if gmoss is None else dict(gmoss=gmoss))); STATS['boxes'] += 1
    if keep:
        f = dict(c=((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2), h=((hi[0] - lo[0]) / 2, (hi[1] - lo[1]) / 2), a=0.0, z=(lo[2], hi[2]),
                 model='world/temple_%s.vmdl' % name)
        W().PL.add(f)
        if bld: W().bld.append(f)
    return sh


def _pillar(c, hw, z0, z1):
    """(overhaul 7 mesh pass; the audit: 13 colonnade pillars were 28 x 28 x 152 plain boxes) a square pillar with rounded arrises, a
    bevelled plinth block and a capital block under the slab, the shaft ending inside both (no coplanar faces: check_world 15). The
    capital's top is the slab's soffit (z1), as the old pillar's was. MV_BEVEL=0: the old box"""
    x, y = c
    if not BV.ON:
        return box((x - hw, y - hw, z0), (x + hw, y + hw, z1), side=WALL, name='c2pillar')
    if PIER_PLINTH:                     # round 6 V15: two plain stepped courses (clean box mapping), the old outline and height
        box((x - hw - 5.0, y - hw - 5.0, z0 - 2.0), (x + hw + 5.0, y + hw + 5.0, z0 + 7.0), side=WALL, name='c2pillar')
        box((x - hw - 3.0, y - hw - 3.0, z0 + 5.0), (x + hw + 3.0, y + hw + 3.0, z0 + 11.0), side=WALL, keep=False)   # (review) + 5: not on the shaft's bottom
    else:
        box((x - hw - 5.0, y - hw - 5.0, z0 - 2.0), (x + hw + 5.0, y + hw + 5.0, z0 + 11.0), side=WALL, name='c2pillar', bev=dict(r=3.0, rt=3.0))
    box((x - hw, y - hw, z0 + 6.0), (x + hw, y + hw, z1 - 6.0), side=WALL, keep=False, bev=dict(r=4.0, rt=0.0, cseg=2))
    return box((x - hw - 4.0, y - hw - 4.0, z1 - 14.0), (x + hw + 4.0, y + hw + 4.0, z1), side=WALL, keep=False, bev=dict(r=3.0, rt=0.0))


def frame(c, n):
    """a local frame at c with outward n (axis unit vector): (s, u) -> (x, y), s along t = n turned +90"""
    t = (-n[1], n[0])
    return lambda s, u: (c[0] + t[0] * s + n[0] * u, c[1] + t[1] * s + n[1] * u)


def lbox(F, s0, s1, u0, u1, z0, z1, **kw):
    a = F(s0, u0); b = F(s1, u1)
    return box((min(a[0], b[0]), min(a[1], b[1]), z0), (max(a[0], b[0]), max(a[1], b[1]), z1), **kw)


# playtest 10 (skink52: "the temple can be accessed with a bit of parkour - this is fun, but the visuals and collision up here needs to be
# updated, the meshes and edges are occasionally good and softened, but occasionally super sharp"): every roof, storey and coping of the temple a
# player can climb to is laid in worn stone slabs (mv_worn), the drawn mesh is the collision. MV_WORN=0: the plain boxes
def _stones(shapes, name, top=None, bottom=None, s01=False, gmoss=None, paint=None):
    """mv_worn stones as one world mesh; top / bottom: the material of what faces up (the rolled edges too) / down"""
    if not shapes: return None
    def rule(i, n):
        if top and n[2] > 0.3: return top
        if bottom and n[2] < -0.9: return bottom
        return None
    sh = P.materials(P.merge(*shapes), rule) if top or bottom else P.merge(*shapes)
    _shape(sh, s01=s01, paint=paint, **BV.smooth_kw(W()), **({} if gmoss is None else dict(gmoss=gmoss))); STATS['boxes'] += len(shapes)
    STATS['worn_' + name] = STATS.get('worn_' + name, 0) + len(shapes)
    return sh


def _foot(F, s0, s1, u0, u1, z0, z1, name):
    """the placer footprint box() leaves"""
    a, b = F(s0, u0), F(s1, u1)
    W().PL.add(dict(c=((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), h=(abs(b[0] - a[0]) / 2, abs(b[1] - a[1]) / 2), a=0.0, z=(z0, z1), model='world/temple_%s.vmdl' % name))


def slab_roof(F, s0, s1, u0, u1, z0, z1, side=WALL, top=None, bottom=None, name='roof', keep=True, **kw):
    """lbox laid in stone slabs (kw: mv_worn.slabs)"""
    if not WN.ON: return lbox(F, s0, s1, u0, u1, z0, z1, side=side, top=top, bottom=bottom, name=name, keep=keep)
    _stones(WN.slabs(WN.frame_of(F), s0, s1, u0, u1, z1, z1 - z0, side, name, **kw), name, top, bottom)
    if keep: _foot(F, s0, s1, u0, u1, z0, z1, name)


def cap_ring(F, outer, inner, ztop, name, h=17.0, out=3.0, mat=None, **kw):
    """a course of worn stones on the ledge at ztop round the storey that stands on it (inner; None: over the whole top): it wraps the box's
    sharp top edge, 2 u over it and `out` u past it"""
    if WN.ON: _stones(WN.ring(WN.frame_of(F), outer, inner, ztop + 2.0, h, mat or STEP, name, out=out, **kw), 'caps')


def jambs(F, o, hw_, u0, u1, zf_lo, zf_hi, zl, seed, proud=3.4):
    """both sides of a passage (centre o, half width hw_) through a body from u0 to u1, stone by stone as the river gates (mv_khmer.gate_side,
    without the arch), 5 u in front of the body. zf_lo / zf_hi: the lowest / highest floor in it, zl: its highest head"""
    if not (WN.ON and KH.GATE_ARCH): return
    K_ = WN.frame_of(F); um = (u0 + u1) / 2.0; K_ = KH.Frame(K_.w(0.0, um), K_.u, K_.n); D_ = abs(u1 - u0) / 2.0 + proud
    sd0 = zlib.crc32(('jamb ' + seed).encode()) & 0x7fffffff; pm = BV.moss(base=0.10, amp=0.34, seed=sd0 % 997, zb=zf_lo - 24.0, rise=36.0)
    for j, sg in enumerate((1.0, -1.0)):
        te = o - sg * hw_
        _shape(P.merge(*KH.gate_side(K_, te - sg * 14.0, te + sg * 5.0, sg, D_, zf_lo - 14.0, zl, zf_hi, sd0 + j, back2=te - sg * 20.0, base=zf_lo - 7.0, arch=False)),
               paint=pm, gmoss=0.45, **BV.smooth_kw(W()))
    STATS['jambs'] = STATS.get('jambs', 0) + 2


def flight(F, s0, s1, u_top, u_bot, z_top, z_bot, base=None, name='stair', gmoss=None):
    """a stair between two thresholds in frame F: the top tread edge at u_top (z_top), the foot at u_bot (z_bot), across s0..s1; risers
    of about RISE whatever the run gives (Angkor stairs are steep); a footing box under it to the lowest ground - 16"""
    steps = max(1, int(round((z_top - z_bot) / RISE)))
    a = F(s0, u_top); b = F(s1, u_bot)
    lo = (min(a[0], b[0]), min(a[1], b[1])); hi = (max(a[0], b[0]), max(a[1], b[1]))
    d = (F(0, u_top)[0] - F(0, u_bot)[0], F(0, u_top)[1] - F(0, u_bot)[1])            # toward the top
    rise = ('+x' if d[0] > 0 else '-x') if abs(d[0]) > abs(d[1]) else ('+y' if d[1] > 0 else '-y')
    zb = z_top - steps * RISE
    g0, g1 = grect(lo[0], lo[1], hi[0], hi[1])
    _shape(P.stairs((lo[0], lo[1], zb), (hi[0], hi[1], z_top), steps, rise=rise, mat=WALL, tread_mat=STEP), **({} if gmoss is None else dict(gmoss=gmoss))); STATS['boxes'] += 1
    zf = min(g0, zb) - 16.0 if base is None else base
    if zf < zb - 0.5: box((lo[0], lo[1], zf), (hi[0], hi[1], zb), side=WALL, bottom=NODRAW, keep=False)
    for (x, y) in ((lo[0] + (hi[0] - lo[0]) * i / 4, lo[1] + (hi[1] - lo[1]) * j / 4) for i in range(5) for j in range(5)):
        W().keep(x, y, 18.0, z=z_bot, name='stairs')
    # how much the ground stands over the treads (it must not: terrain through a stair is a trip and a seam)
    U, Sx = np.meshgrid(np.linspace(0.0, 1.0, 25), np.linspace(s0, s1, 5))
    u = u_bot + (u_top - u_bot) * U.ravel(); zs = z_bot + (z_top - z_bot) * U.ravel()
    xy = [F(a, b) for a, b in zip(Sx.ravel(), u)]
    worst = float(np.max(H([p[0] for p in xy], [p[1] for p in xy]) - zs))
    STATS.setdefault('stair_ground_over', []).append((name, round(worst, 1)))
    return steps


# playtest 9 (skink52 at (1641, 896, 154): "looks like it should be a step but requires a jump"): every threshold of the temple whose ground
# lies more than APRON_MIN under it gets steps of RISE x TREAD out from it (_apron), and the west gate's own flight starts at the
# causeway deck's height where the two meet (_gopura3): it started at the deck's HIGHEST point, further in, a 40-u riser at the face.
# MV_TEMPLE_APRONS=0: as before
APRONS = os.environ.get('MV_TEMPLE_APRONS', '1') != '0'
APRON_MIN = 14.0


def _apron(F, s0, s1, u, z, name='apron', grow=(0.0, 0.0), most=9):
    """steps down and out from an edge at u (frame F, outward +u; top z) across s0 .. s1 until the last is within a step of the lowest
    ground in front of it; where the ground stands higher they run into it. grow: (g0, g1) each step longer than the one over it by
    g * TREAD at that end (corners of an L). -> the number of steps"""
    n = 0
    for k in range(1, most + 1):
        a_, b_ = u + TREAD * (k - 1), u + TREAD * k
        p0, p1 = s0 - grow[0] * TREAD * k, s1 + grow[1] * TREAD * k
        lo_, hi_ = grect(*F(p0, a_), *F(p1, b_ + 10.0), 8.0)
        if z - RISE * (k - 1) - lo_ <= APRON_MIN: break
        # only as long as it shows: where the ground is level with a tread or over it the tread ends 6 u inside the ground (no slivers)
        zk = z - RISE * k; ts = np.linspace(p0, p1, max(2, int((p1 - p0) / 4.0) + 1))
        gr = np.min([H(*zip(*[F(t_, u_) for t_ in ts])) for u_ in (a_ + 1.0, (a_ + b_) / 2.0, b_ - 1.0)], 0); seen = np.nonzero(gr < zk - 2.5)[0]
        n += 1
        if not len(seen): continue
        q0, q1 = max(p0, ts[seen[0]] - 6.0), min(p1, ts[seen[-1]] + 6.0)
        if q1 - q0 < 14.0: continue
        if WN.ON: _stones(WN.steps(WN.frame_of(F), q0, q1, a_, b_, lo_ - 24.0, zk, STEP, name), 'steps', gmoss=0.65); _foot(F, q0, q1, a_, b_, lo_ - 24.0, zk, name)
        else: lbox(F, q0, q1, a_, b_, lo_ - 24.0, zk, side=WALL, top=STEP, bottom=NODRAW, name=name, gmoss=0.65)
    if n:
        # kept clear: the steps and 24 u in front of them, no wider than the edge itself (a wall's other side is not theirs)
        a_, b_ = F(s0 - grow[0] * TREAD * n, u), F(s1 + grow[1] * TREAD * n, u + TREAD * n + 24.0)
        W().PL.add(dict(c=((a_[0] + b_[0]) / 2.0, (a_[1] + b_[1]) / 2.0), h=(abs(b_[0] - a_[0]) / 2.0, abs(b_[1] - a_[1]) / 2.0), a=0.0,
                        z=(z - RISE * n - 40.0, z + 100.0), model='keepout/stairs.vmdl'))
        STATS['apron_steps'] = STATS.get('apron_steps', 0) + n
    return n


def stair_copings(F, s0, s1, u_top, u_bot, z_top, z_bot, zf, w=14.0, h=22.0, name='coping'):
    """ov5 fix pass (review 5): the side rails of a flight as WORLD-MESH sloped copings that follow its nosing line (the stock
    centerstair_left / _right has a level mid-section: scaled onto a uniform flight it left the stair line, floating and cutting in).
    One prism per side, w wide, standing on the flight's edge (s0 .. s0 + w and s1 - w .. s1, 2 u proud outside it), its top h over the
    line from the foot riser (u_bot, z_bot) to the top tread edge (u_top, z_top), its bottom at zf (under the footing)"""
    n = 0
    for (sa, sb) in ((s0 - 2.0, s0 + w), (s1 - w, s1 + 2.0)):
        pts = [(sa, u_top, zf), (sb, u_top, zf), (sb, u_bot, zf), (sa, u_bot, zf),
               (sa, u_top, z_top + h), (sb, u_top, z_top + h), (sb, u_bot, z_bot + h), (sa, u_bot, z_bot + h)]
        f = [[3, 2, 1, 0], [4, 5, 6, 7], [0, 1, 5, 4], [2, 3, 7, 6], [1, 2, 6, 5], [3, 0, 4, 7]]; m = [NODRAW, STEP, WALL, WALL, WALL, WALL]
        if WN.ON:                                       # playtest 10: both long top edges worn off 4 u
            c_ = 4.0; sec = lambda u_, z_: [(sa, u_, zf), (sb, u_, zf), (sb, u_, z_ - c_), (sb - c_, u_, z_), (sa + c_, u_, z_), (sa, u_, z_ - c_)]
            pts = sec(u_top, z_top + h) + sec(u_bot, z_bot + h)
            f = [[k, (k + 1) % 6, 6 + (k + 1) % 6, 6 + k] for k in range(6)] + [[5, 4, 3, 2, 1, 0], [6, 7, 8, 9, 10, 11]]; m = [NODRAW, WALL, STEP, STEP, STEP, WALL, WALL, WALL]
        v = [(float(F(a, b)[0]), float(F(a, b)[1]), float(c)) for (a, b, c) in pts]
        _shape(P._finish(v, f, m), **(BV.smooth_kw(W()) if WN.ON else {})); STATS['boxes'] += 1; n += 1
    STATS['copings'] = STATS.get('copings', 0) + n
    return n


# PT9 issue 2 (playtest 9: "stuck beside the stair south of the temple"): the ghat flight's north side is a vertical face with no coping,
# and the bank beside it rises at 45-68 deg; a 32-u slot between them had no standable floor (wedge.py: 13 of 14 columns stuck). A
# glacis, a stone prism whose top follows the flight's nosing line (33 deg, standable), fills the slot from the flight's side into the
# C2 wall (s 48 .. ys + 4: through the plinth, its north end inside the 32-u wall). Its top meets the steep bank and the C2 wall face
# (window sills zc + 40, 100+ u over it), and its head is the jetty's own top (zc). Routes (round 5 review, gen 7a scene): the trench
# corner by the flight's foot (2104, 392) now steps onto it, so check_play 1b's WALK graph gets CT -> D 5196 -> 4966; on the jump graph
# (the 22.5-u hop onto the first tread that players already make) every spawn -> flag distance is unchanged (CT -> D 4682 both).
# MV_GHAT_GLACIS=0: no glacis.
GLACIS = os.environ.get('MV_GHAT_GLACIS', '1') != '0'
GHAT_WIDE = os.environ.get('MV_GHAT_WIDE', '1') != '0'      # playtest 9: one wide flight instead (approaches)


def glacis_pts(F, sa, sb, u_top, u_bot, z_top, z_bot, zf):
    """the glacis prism's 8 world points (stair_copings order): s sa .. sb across, top on the line (u_bot, z_bot) -> (u_top, z_top)"""
    pts = [(sa, u_top, zf), (sb, u_top, zf), (sb, u_bot, zf), (sa, u_bot, zf),
           (sa, u_top, z_top), (sb, u_top, z_top), (sb, u_bot, z_bot), (sa, u_bot, z_bot)]
    return [(float(F(a, b)[0]), float(F(a, b)[1]), float(c)) for (a, b, c) in pts]


def glacis_foot(z_top, z_bot):
    """the top of a flight's first tread (flight(): risers of RISE down from z_top): where the nosing line starts at the foot"""
    return z_top - max(1, int(round((z_top - z_bot) / RISE))) * RISE + RISE


GLACIS_F = [[3, 2, 1, 0], [4, 5, 6, 7], [0, 1, 5, 4], [2, 3, 7, 6], [1, 2, 6, 5], [3, 0, 4, 7]]


def glacis(F, sa, sb, u_top, u_bot, z_top, z_bot, zf, name='glacis'):
    """PT9 #2: a sloped stone fill beside a flight (see GLACIS). Faces: bottom, top, head (u_top), foot (u_bot), far side (sb), stair
    side (sa). The bottom, the head (against the jetty's face), the far side (inside the C2 wall) and the stair side (against the
    flight's own side, which faces the other way) are hidden: nodraw (no same-facing coplanar pair: check_world 15). A placer
    footprint like box()'s keeps props and the jungle out of it"""
    v = glacis_pts(F, sa, sb, u_top, u_bot, z_top, z_bot, zf)
    _shape(P._finish(v, GLACIS_F, [NODRAW, WALL, NODRAW, WALL, NODRAW, NODRAW])); STATS['boxes'] += 1
    xs = [p[0] for p in v]; ys_ = [p[1] for p in v]
    W().PL.add(dict(c=((min(xs) + max(xs)) / 2, (min(ys_) + max(ys_)) / 2), h=((max(xs) - min(xs)) / 2, (max(ys_) - min(ys_)) / 2), a=0.0,
                    z=(zf, max(z_top, z_bot)), model='world/temple_%s.vmdl' % name.replace(' ', '_')))
    STATS['glacis'] = STATS.get('glacis', 0) + 1
    return v


# ---------------------------------------------------------------- stock props
def rot(yaw):
    a = math.radians(yaw); return math.cos(a), math.sin(a)


def yaw_front(front, n):
    """yaw that turns the model's front axis ('+x', '-x', '+y', '-y') onto the world direction n"""
    th = math.degrees(math.atan2(n[1], n[0]))
    return th + {'+x': 0.0, '+y': -90.0, '-x': 180.0, '-y': 90.0}[front]


NOSOLID = ('crown_02', 'comb_01', 'comb_02', 'roof_trim', 'trims_cap', 'frame_angle')      # out of reach: no physics (check_world 3)
# playtest 10 (skink52 climbed there: "the fence accents are non solid"): the roofs are in reach. The crests, crown bands, ridge trims and coping
# caps stand on them with their own stock collision, which follows the drawn shape. MV_TEMPLE_CREST_SOLID=0: as before
if os.environ.get('MV_TEMPLE_CREST_SOLID', '1') != '0': NOSOLID = ('frame_angle',)


def put(name, mp, wp, yaw, scale=1.0, tag='wall', solid='6', stock=None, check=False, reg=True, skin=None, **kw):
    """a stock kit piece whose MODEL-space point mp (scaled) lands on the world point wp"""
    if any(k in name for k in NOSOLID): solid = '0'
    sc = (scale,) * 3 if isinstance(scale, (int, float)) else tuple(scale)
    c, s_ = rot(yaw); mx, my, mz = mp[0] * sc[0], mp[1] * sc[1], mp[2] * sc[2]
    x = wp[0] - (c * mx - s_ * my); y = wp[1] - (s_ * mx + c * my); z = wp[2] - mz
    e = W().prop(None, x, y, z, yaw, scale=sc if sc != (1.0, 1.0, 1.0) else 1.0, stock=stock or K[name], solid=solid, reg=reg, check=check, tag=tag, _quiet=True, **kw)
    if e is not None:
        STATS['props'] += 1
        # ov5 fix pass (review 5): the hr_aztec stone kit in its grey_wet group, matching the world-mesh walls (wall_stone_04_grey_wet);
        # 'default' is the dry look. Pavers, roots, candles and the floor reliefs have no grey_wet group.
        if skin is None and name.startswith('aztec_') and 'floor_relief' not in name: skin = 'grey_wet'
        if skin:
            pr = e.attr('entity_properties')[2]
            if pr.attr('skin') is not None: pr.attr('skin')[2] = skin
    return e


# ---------------------------------------------------------------- C3: the outer enclosure
def drape(x, y, z, yaw, width, hang):
    """a vine_drape whose top lies on a real edge at z (as mv_places.temple's: 96 wide, hangs 153 u at scale 1, its local +y the way the
    face looks)"""
    return W().prop('vine_drape', x, y, z, yaw, scale=(width / 96.0, 1.0, hang / 153.0), solid='0', reg=False, tag='hanging')


def _wall_run(axis, f, s0, s1, top, nrm, gaps=(), name='c3'):
    """a C3 wall run along axis ('x' or 'y') at the fixed coordinate f, from s0 to s1, its outer face toward nrm; gaps (a, b) are left for
    gopura bodies and breaches. Boxes per 512 u or less, each from 64 u under its lowest ground to top, a coping 60 wide and 14 high"""
    T_ = C3['T']; cuts = sorted(gaps); spans = []; a = s0
    for (g0, g1) in cuts:
        if g0 > a: spans.append((a, g0))
        a = max(a, g1)
    if a < s1: spans.append((a, s1))
    def rect(p, q, hw):
        return ((p, f - hw, q, f + hw) if axis == 'x' else (f - hw, p, f + hw, q))
    for (p, q) in spans:
        n_ = max(1, int(math.ceil((q - p) / 512.0)))
        for k in range(n_):
            a_, b_ = p + (q - p) * k / n_, p + (q - p) * (k + 1) / n_
            x0, y0, x1, y1 = rect(a_, b_, T_)
            g0, _ = grect(x0 - 8, y0 - 8, x1 + 8, y1 + 8)
            box((x0, y0, g0 - 64.0), (x1, y1, top), side=WALL, outer=WALL_MOSS, nrm=nrm, bottom=NODRAW, name=name, bld=True)
        x0, y0, x1, y1 = rect(p, q, T_ + 6.0)
        if WN.ON: _stones(WN.slabs(KH.Frame((0.0, 0.0), (1.0, 0.0), (0.0, 1.0)), x0, x1, y0, y1, top + 14.0, 15.0, STEP, name, ln=104.0, wd=90.0, out=0.0, lift=1.5, r=6.0, rt=4.5), 'coping')
        else: box((x0, y0, top), (x1, y1, top + 14.0), side=STEP, keep=False)
    return spans


# ---------------------------------------------------------------- W3: depth on temple D's faces (the mv_khmer wall grammar, proud-only)
FD = dict(plinth=0, slabs=0, butt=0, panels={})


def _rbox(axis, f, nrm, t0, t1, u0, u1, z0, z1, name='c3face', top=None, keep=True):
    """a box on a C3 run: t along the axis, u from the wall's centre line toward nrm"""
    a, b = sorted((f + u0 * (nrm[1] if axis == 'x' else nrm[0]), f + u1 * (nrm[1] if axis == 'x' else nrm[0])))
    lo, hi = ((t0, a), (t1, b)) if axis == 'x' else ((a, t0), (b, t1))
    return box((lo[0], lo[1], z0), (hi[0], hi[1], z1), side=WALL, outer=WALL_MOSS, nrm=nrm, top=top, bottom=NODRAW, name=name, keep=keep)


def face_depth(axis, f, spans, top, nrm, rng, inner_avoid=(), outer=True):
    """W3 (Playtest 7 "quite blocky at times"): the C3 faces of one run. Both faces: a two-step plinth course (+12 to 18 u, +7 to 30 u
    over the lowest ground of each 128-u step). The outer face (nrm): body panels between buttresses every ~384 u (+18, 56 wide), each
    panel a template like mv_khmer's grammar but proud-only (the run is a 48-u box): plain, proud (+8), a pier (+10), a stepped panel
    (+6 in the middle) or a framed recess (16-u stiles and a lintel at +10 round the panel at 0), every 3rd panel framed; all stop 104 u
    under the wall top, where the cornice band runs unbroken. The inner face (-nrm): buttress strips (+12, 40 wide, a capital 2 u wider)
    midway between the false windows, clear of the drapes (inner_avoid: t values)."""
    T_ = C3['T']; zmod = top - 104.0; k_ = 0
    for (p, q) in spans:
        n128 = max(1, int(math.ceil((q - p) / 128.0))) if outer else 0    # W3 fix (review W3-R1): the plinth goes on both faces in the
        for j in range(n128):                                                  # outer call only (face_depth runs twice per run: it was doubled)
            a_, b_ = p + (q - p) * j / n128, p + (q - p) * (j + 1) / n128
            for sg in (1, -1):
                nn = (nrm[0] * sg, nrm[1] * sg)
                gl = _glow(axis, f, nn, a_, b_, T_ + 14.0)
                _rbox(axis, f, nn, a_, b_, T_ - 1.0, T_ + 12.0, gl - 40.0, gl + 18.0, name='plinth')
                _rbox(axis, f, nn, a_, b_, T_ - 1.0, T_ + 7.0, gl + 18.0, gl + 30.0, keep=False)
                FD['plinth'] += 1
        if outer:
            lines = [t for t in np.arange(p + 192.0, q - 150.0, 384.0)]
            cuts = [p + 40.0] + [v for t in lines for v in (t - 28.0, t + 28.0)] + [q - 40.0]
            for t in lines:
                g0 = _glow(axis, f, nrm, t - 28.0, t + 28.0, T_ + 18.0)
                _rbox(axis, f, nrm, t - 28.0, t + 28.0, T_ - 1.0, T_ + 18.0, g0 - 48.0, zmod, name='buttress'); FD['butt'] += 1
            for i in range(0, len(cuts), 2):
                pa, pb = cuts[i], cuts[i + 1]
                if pb - pa < 72.0: continue
                k_ += 1
                kind = 'frame' if k_ % 3 == 0 else ('plain', 'proud', 'pier', 'stepped', 'frame')[int(np.searchsorted(np.cumsum([0.15, 0.2, 0.25, 0.2, 0.2]), rng.rand()))]
                FD['panels'][kind] = FD['panels'].get(kind, 0) + 1
                g0 = _glow(axis, f, nrm, pa, pb, T_ + 12.0) - 48.0
                # W3 fix (review W3-R3 / R4: "a plinth line and faint slabs"): deeper (proud +12, piers +16, steps +10, frames +14, the
                # reference's 8-16) and the piers 24 u wide on the ~116-u module rhythm (were one 40-88 u slab per panel)
                if kind == 'proud': mods = [(pa, pb, 12.0, zmod)]
                elif kind == 'pier':
                    k8 = max(1, int(round((pb - pa) / 116.0)))
                    mods = [(c_ - 12.0, c_ + 12.0, 16.0, zmod) for c_ in (pa + (pb - pa) * (j + 0.5) / k8 for j in range(k8))]
                elif kind == 'stepped':
                    kk = (pb - pa) * 0.25; mods = [(pa + kk, pb - kk, 10.0, zmod)]
                elif kind == 'frame':
                    mods = [(pa, pa + 16.0, 14.0, zmod), (pb - 16.0, pb, 14.0, zmod)]
                    _rbox(axis, f, nrm, pa + 16.0, pb - 16.0, T_ - 1.0, T_ + 14.0, zmod - 18.0, zmod, keep=False); FD['slabs'] += 1
                else: mods = []
                for (ta, tb, off, z1) in mods:
                    _rbox(axis, f, nrm, ta, tb, T_ - 1.0, T_ + off, g0, z1, name='c3face'); FD['slabs'] += 1
        else:
            for t in np.arange(p + 384.0, q - 100.0, 384.0):
                if any(abs(t - a) < 100.0 for a in inner_avoid): continue
                inn = (-nrm[0], -nrm[1])
                g0 = _glow(axis, f, inn, t - 20.0, t + 20.0, T_ + 12.0)
                _rbox(axis, f, inn, t - 20.0, t + 20.0, T_ - 1.0, T_ + 12.0, g0 - 48.0, top - 60.0, name='buttress')
                _rbox(axis, f, inn, t - 22.0, t + 22.0, T_ - 1.0, T_ + 14.0, top - 60.0, top - 48.0, keep=False); FD['butt'] += 1


def _glow(axis, f, nrm, t0, t1, u):
    """the lowest ground under a strip t0..t1 of a C3 run from its centre line out to u toward nrm"""
    if axis == 'x': return grect(t0, f, t1, f + u * nrm[1], 16.0)[0]
    return grect(f, t0, f + u * nrm[0], t1, 16.0)[0]


def _breach(axis, f, sc_, hw, top, nrm, rng):
    """a collapsed run (the wall is cut +-hw about sc_): two broken stubs each side step down into the gap, the open +-(hw - 52) carries a
    rubble mound a player walks over (world-mesh crest and two ramps under 30 deg), stock rubble on and round it"""
    T_ = C3['T']
    def R(p, q, u0, u1):
        return ((p, f + u0, q, f + u1) if axis == 'x' else (f + u0, p, f + u1, q))
    gl, gh = grect(*R(sc_ - hw, sc_ + hw, -T_ - 8, T_ + 8))
    # playtest 10 (skink52 on the east breach, (3443, 1537)): the ends laid course by course (mv_worn.broken_end), 52 u long to a third of the
    # wall, 28 u to 0.62 of it, ragged above; and worn steps over the mound instead of two ramps
    Fb = KH.Frame((0.0, f), (1.0, 0.0), (0.0, 1.0)) if axis == 'x' else KH.Frame((f, 0.0), (0.0, 1.0), (1.0, 0.0))
    for sg in (-1, 1) if WN.ON else ():
        te = sc_ + sg * hw; g_, _ = grect(*R(*sorted((te, te - sg * 52.0)), -T_, T_)); hh = [(top - gl) * fr + rng.uniform(-12, 12) for fr in (0.62, 0.34)]
        zs_ = KH.course_lines(gl - 24.0, top); zs_[0] = g_ - 64.0
        pm_ = BV.moss(base=0.2, amp=0.36, seed=int(abs(te)) % 997, zb=gl, rise=56.0)
        _stones(WN.broken_end(Fb, te, -sg, T_, g_ - 64.0, gl, top, [(hh[1], 52.0), (hh[0], 29.0), (top - gl, 6.0)], 'c3 breach', zs_, WALL_MOSS), 'breach', paint=pm_)
        a_, b_ = sorted((te + sg * 4.0, te - sg * 9.0)); r_ = (0.0, 9.0, 12.0, 0.0) if sg < 0 else (11.0, 0.0, 0.0, 8.0)
        _stones([WN.stone(Fb, a_, b_, -T_ - 5.0, T_ + 5.0, top + 0.5, top + 13.0, STEP, r=r_, rt=4.0, free=(sg > 0, sg < 0, True, True))], 'breach')      # the coping's last stone
        x0, y0, x1, y1 = R(*sorted((te, te - sg * 52.0)), -T_, T_); f_ = dict(c=((x0 + x1) / 2, (y0 + y1) / 2), h=((x1 - x0) / 2, (y1 - y0) / 2), a=0.0, z=(g_ - 64.0, gl + hh[1]), model='world/temple_breach.vmdl')
        W().PL.add(f_); W().bld.append(f_)
    for sg in (-1, 1) if not WN.ON else ():                                                          # the broken ends: 0.62 and 0.34 of the wall
        for (a_, b_, fr) in ((hw, hw - 28.0, 0.62), (hw - 28.0, hw - 52.0, 0.34)):
            p_, q_ = sorted((sc_ + sg * a_, sc_ + sg * b_))
            x0, y0, x1, y1 = R(p_, q_, -T_, T_)
            g_, _ = grect(x0, y0, x1, y1)
            box((x0, y0, g_ - 64.0), (x1, y1, gl + (top - gl) * fr + rng.uniform(-12, 12)), side=RUIN, bottom=NODRAW, name='breach', bld=True)
    o_ = hw - 52.0
    zt = gh + 30.0                                                              # the mound's crest
    x0, y0, x1, y1 = R(sc_ - o_, sc_ + o_, -T_ - 8, T_ + 8)
    if WN.ON:
        _stones(WN.slabs(Fb, sc_ - o_, sc_ + o_, -T_ - 8.0, T_ + 8.0, zt - 1.0, zt - gl + 47.0, RUIN, 'c3 mound', ln=52.0, wd=90.0, out=0.5, lift=1.2, r=6.0, rt=3.5), 'breach', s01=True,
                paint=BV.moss(base=0.3, amp=0.4, seed=61))
        for sg in (-1, 1):
            Fs = frame((sc_, f) if axis == 'x' else (f, sc_), (0.0, float(sg)) if axis == 'x' else (float(sg), 0.0))
            _apron(Fs, -o_ + 1.0, o_ - 1.0, T_ + 8.0, zt, name='c3 breach step', most=24)
    else: box((x0, y0, gl - 48.0), (x1, y1, zt), side=RUIN, bottom=NODRAW, keep=False)
    for sg in (-1, 1) if not WN.ON else ():
        lo_ = grect(*R(sc_ - o_, sc_ + o_, sg * (T_ + 8.0), sg * (T_ + 8.0 + 160.0)))[0]
        run_ = max(48.0, (zt - lo_) * 1.8)
        u0, u1 = sorted((sg * (T_ + 8.0), sg * (T_ + 8.0 + run_)))
        x0, y0, x1, y1 = R(sc_ - o_, sc_ + o_, u0, u1)
        rise = ('-y' if sg > 0 else '+y') if axis == 'x' else ('-x' if sg > 0 else '+x')
        _shape(P.wedge((x0, y0, lo_ - 24.0), (x1, y1, zt), rise=rise, mat=RUIN), s01=True); STATS['boxes'] += 1
    for j in range(7):                                                          # stock rubble round the foot (mesh collision, low)
        s = sc_ + rng.uniform(-hw - 40, hw + 40); u = rng.choice([-1, 1]) * rng.uniform(90, 190)
        x, y = (s, f + u) if axis == 'x' else (f + u, s)
        nm = ('aztec_wall_03_collapsed_pile_01', 'aztec_wall_stone_01_rubble_loose_128', 'aztec_stairs_02_rock_09', 'aztec_stairs_02_rock_05')[j % 4]
        put(nm, (0, 0, 0), (x, y, gz(x, y) + (-6.0 if 'pile' in nm else -3.0)), rng.uniform(0, 360), tag='rock', check=True)
    for sg in (-1, 1):
        s = sc_ + sg * (hw + 40.0); x, y = (s, f + nrm[1] * 70.0) if axis == 'x' else (f + nrm[0] * 70.0, s)
        put('aztec_wall_03_collapsed_edge_01', (0, 0, 0), (x, y, gz(x, y) - 4.0), yaw_front('+x', (-nrm[0], -nrm[1])) + rng.uniform(-20, 20), tag='rock', check=True)
    # playtest 10 integration: the way through stays free of trees (a jungle banyan had come to stand 100 u before the east breach, in the middle of it)
    for sg in (-1.0, 1.0):
        W().keep_path([(sc_, f + sg * u_) if axis == 'x' else (f + sg * u_, sc_) for u_ in (T_ + 60.0, T_ + 340.0)], 60.0, name='breach way')


def _door_plate(F, o, hw_, u_face, sg, z_floor, s, ceil, name='doorplate'):
    """W3 (check_world 11: the doorframes' open spandrels seen from inside the passages): stone courses right behind the frame's deepest
    plane, round its opening, up to the passage ceiling (mv_khmer.door_plate)"""
    ub = u_face - sg * KH.DOOR_BACK * s
    n = 0
    for (w_in, w_out, z0, z1) in KH.door_plate(s, s, hw_, ceil):
        for side in (-1, 1):
            a_, b_ = sorted((o + side * w_in, o + side * w_out)); c_, d_ = sorted((ub, ub - sg * 6.0))
            lbox(F, a_, b_, c_, d_, z_floor + z0, z_floor + z1, side=WALL, keep=False); n += 1
    us = u_face + sg * KH.DOOR_SILL[0] * s                                     # the sill block behind the threshold stones (under the floor)
    c_, d_ = sorted((us, us - sg * 6.0))
    lbox(F, o - 88.0 * s, o + 88.0 * s, c_, d_, z_floor + KH.DOOR_SILL[1] * s - 12.0, z_floor + KH.DOOR_SILL[2] * s, side=RUIN, keep=False)
    STATS['door_plates'] = STATS.get('door_plates', 0) + 1
    return n


# round 6 E2b (22 Dec 2026; simulated, not compiled or seen in game): the 8 de_aztec arch frames of the C3 gopuras (west triple: the
# centre passage both faces, the side passages outside; north and east: both faces) become the Khmer lintel door of the ring and B court
# gopuras (mv_khmer.khmer_door, E2, the same switch MV_KHMER_LINTEL; 0: the arch frames and their W3 door plates, byte for byte).
# The passage is not touched: its floor (flight / slab), its clear width (168 / 132) and its stepped head (260 x s over each threshold).
# Sized to the passage (KD_SPEC): the lintel's underside on the head, its half length the colonnettes' outer edge (hw + COL_T + 14) +
# 5.5 (centre passages; 3 on the side passages, whose lintels must clear the corner quoins and the centre door); the pediment courses
# over it as the khmer door's, the side doors' bottom course no longer than their lintel (the centre lintel stands over it).
# The pediment is fitted under the storey ledge (pier_top - 2, where the crown band sits): its courses and tympanum tiles shrink in
# height, and on the two faces with under 40 % of its height to spare (the west and east gopuras' inner faces) it is left out: a lintel
# on colonnettes. The colonnettes stand on the lowest ground (terrain mesh included) under the plinth's visible part, 2 u into it; where
# that ground varies by more than KD_SUB (the inner faces: 10-19 u across the plinth) on a sub-plinth (30 x 31, moss-stained) from 4 u
# under the lowest ground to 2 u over the highest, the plinth on it. The west gopura's inner face opens onto the cruciform flight
# (approaches): the colonnette over it stands on the flight's first tread (_cruciform_tread). No threshold stones (the passage's own
# flight / slab is the threshold). The causeway face of the west gopura has no colonnettes: the causeway's two naga heads
# (mv_khmer.causeway, 2 u off the face at t +-52..128, 41 u high) stand where they would; the lintel rests on the piers.
KD_SUB = 8.0
def KD_SPEC(hw, s):
    """E2b: (lintel scale, pediment courses, tympanum spacing, tympanum tile scale) of a C3 gopura passage of half width hw at frame scale s"""
    m = 5.5 if s >= 1.0 else 3.0
    lh = hw + KH.COL_T + 14.0 + m                                              # the lintel's half length
    lin = (2.0 * lh / 257.4, 1.0 if s >= 1.0 else 0.8, 0.92 * s)
    if s >= 1.0: ped = ((64.0, lh + 16.5, 12.0), (30.0, lh - 19.0, 9.0), (26.0, lh - 52.0, 6.0))
    else: ped = ((64.0 * s, lh - 2.0, 12.0 * s), (30.0 * s, lh - 26.0, 9.0 * s), (26.0 * s, lh - 50.0, 6.0 * s))
    return lin, ped, 58.0 * s, KH.TYMP_SC * s


def _cruciform_tread(x, y, zi):
    """E2b: the top of the cruciform flight's first tread (approaches: its foot riser at C3 x0 + 112, y 816 .. 1066, risers of RISE down
    from the court floor to the west gopura's inner threshold zi) under (x, y), else None"""
    if not (816.0 <= y <= 1066.0 and abs(x - (C3['x0'] + 112.0)) < 30.0): return None
    zc = L.temple_court_z()
    return zc - max(1, int(round((zc - zi) / RISE))) * RISE + RISE


def _khmer_door3(c, n, o, hw_, s, sg, D, zl, pier_top, name, cols=True, floor=None, stand=None):
    """E2b: the Khmer lintel door (KH.khmer_door) on the face sg (1 outer, -1 inner) of a C3 gopura passage at offset o (head zl);
    stand(x, y, floor): the top of a flight built later in front of the face under a colonnette (None: the ground)"""
    t = (-n[1], n[0])
    KF = KH.Frame(c, t, n)                                                      # KF.w(t, s) = frame(c, n)(t, s)
    foot = {}; subs = []
    for side in (-1, 1):                                                        # the ground under each plinth's visible part (mesh_low too)
        tc_ = o + side * (hw_ + KH.COL_T); sc_ = sg * (D + KH.COL_S)
        a_ = KF.w(tc_ - 14.0, sg * D); b_ = KF.w(tc_ + 14.0, sg * (D + KH.COL_S + 14.0))
        glo, ghi = grect(a_[0], a_[1], b_[0], b_[1], 6.0)
        zs = stand(*KF.w(tc_, sc_), floor) if stand else None
        if zs is not None: foot[side] = zs                                     # on the flight's tread, 2 u into it
        elif ghi - glo > KD_SUB:                                                # a sub-plinth over the uneven ground
            zt = ghi + 2.0; u0, u1 = sorted((sg * (D - 10.0), sg * (D + KH.COL_S + 17.0)))
            subs.append(KH._bottom_nodraw(KH.fbox(KF, tc_ - 15.0, tc_ + 15.0, u0, u1, glo - 4.0, zt, KH.WALL_RUIN_MOSS), glo - 4.0))
            foot[side] = zt + 2.0
        else: foot[side] = glo
    lin, ped, gap, tsc = KD_SPEC(hw_, s)
    p0 = KH.STATS['props']
    sh = KH.khmer_door(W(), KF, o, sg, D, hw_, 'land', None, zl, foot, name + ('_o%+d' % o if o else '') + ('_in' if sg < 0 else ''), None,
                       lin_sc=lin, ped=ped, ztop=pier_top - 2.0, cols=cols, thr=False, tgap=gap, tsc=tsc)
    STATS['props'] += KH.STATS['props'] - p0
    if cols: sh = sh + subs
    if sh:
        _shape(P.merge(*sh) if len(sh) > 1 else sh[0], s01=False); STATS['boxes'] += 1
    if cols:                                                                    # placer footprints: later dressing keeps off the colonnettes
        for side in (-1, 1):
            x, y = KF.w(o + side * (hw_ + KH.COL_T), sg * (D + KH.COL_S))
            W().PL.add(dict(c=(float(x), float(y)), h=(15.0, 15.0), a=0.0, z=(foot[side] - 2.0, zl), model='world/temple_%s_door.vmdl' % name))
    STATS['khmer_doors'] = STATS.get('khmer_doors', 0) + 1
    return sh


# round 6 E2c (22 Dec 2026; simulated, not compiled or seen in game): the last de_aztec arch frames of temple D, the C2 gopuras' pairs
# (0.8; both faces of all four) and the two libraries' doors (0.5 x 0.35 x 0.6), become the same Khmer lintel door (KH.khmer_door, the
# switch MV_KHMER_LINTEL; 0: the arch frames and the C2 frames' W3 door plates, byte for byte), so every door of the temple is one style.
# The passages are not touched: C2 132 wide x 208 (zc + 208, the head blocks on both faces), the libraries 80 x 120 (zf + 120).
# Neither face has room for a pediment: the C2 heads stand 52 u under the storey ledge (zc + 260, the crown band on it), the library
# head 50 u under the roof slab's overhang (zt). So the door is a lintel on two colonnettes, the lintel fitted under the ledge / slab
# (2 / 1.5 u clear) at its full height: C2 three style_a_128 end to end (200 x 50 u at 0.52 x 0.59 x 0.51: one style_a_256 that long and
# low would be stretched 1.5 x, over MAX_STRETCH), the libraries one style_a_256 (146 x 48.5 at 0.57 x 0.57 x 0.50). Its half length the
# colonnettes' outer edge (hw + COL_T + 14) + 3 (C2) / + 2 (libraries: 2 u inside the body's corner, +-75).
# Colonnettes stand 2 u into the floor in front of the face: the C2 terrace (inner faces), the cruciform landing (west, outer), the
# court ground beside the processional flights' copings (north and east, outer: flat to 3 u, none needs the E2b sub-plinth; 1 u off the
# copings), the libraries' plinths (their door face set 2.5 u into the wall so the colonnettes' plinths stop 0.5 u inside the plinth's
# edge). The C2 south gopura's outer face has none: its east colonnette would stand over the ghat bank, 160-216 u under the jetty (which
# ends at the passage's edge); the lintel rests on the piers, as on the C3 west gopura's causeway face.
# Each old frame's placer footprint stays as a reservation (_frame_reserve: the same rectangle the frame registered, over its opening
# and 8 u out): the court's fallen blocks (check=True) and every free() probe after it see what they saw before (without it two blocks
# skipped at the east inner mouth would land in the passage), plus the colonnettes' own footprints.
# round 6 E2d (22 Dec 2026; simulated): the same reservation for the 8 C3 gopura frames E2b removed (_gopura3: the frame's own put
# point, yaw and scale; reserve/temple_<gopura>[_o<offset>][_in]_doorframe_old.vmdl).
KD2 = dict(c2=(3.0, 'style_a_128', 3, 2.0), library=(2.0, 'style_a_256', 1, 1.5))  # (lintel margin, kit trim, pieces, clear under the cap)
def KD2_SPEC(kind, hw, zl, zcap):
    """E2c: (lintel scale, trim, pieces) of a C2 / library door of half width hw, head zl, under zcap (the ledge / slab underside)"""
    m, key, n_, clr = KD2[kind]
    lo, hi = KH.KIT[key][1], KH.KIT[key][2]
    sx = 2.0 * (hw + KH.COL_T + 14.0 + m) / (n_ * (hi[0] - lo[0])); sz = (zcap - clr - zl) / (hi[2] - lo[2])
    sc = (sx, min(sx, sz) * 1.14, sz)
    if max(sc) / min(sc) > KH.MAX_STRETCH: raise RuntimeError('temple D E2c: %s lintel %s over MAX_STRETCH' % (kind, sc))
    return sc, key, n_


def _frame_reserve(wp, yaw, scale, name):
    """E2c: the placer footprint the old arch frame (put at wp, yaw, scale) registered, kept as a reservation"""
    sc = (scale,) * 3 if isinstance(scale, (int, float)) else tuple(scale)
    f_ = W().PL.footprint(K['aztec_decotrim_facade_a_doorframe_01'], wp[0], wp[1], wp[2], yaw, sc)
    f_['model'] = 'reserve/temple_%s_doorframe_old.vmdl' % name; W().PL.add(f_)
    return f_


def _khmer_door2(cf, nf, hw_, zl, zcap, kind, name, floor=None, cols=True):
    """E2c: the Khmer lintel door (no pediment) on the face whose centre is cf, outward nf: passage half width hw_, head zl, under zcap;
    the colonnettes on floor (a landing / terrace / plinth top), else on the lowest ground under the plinth's visible part (a sub-plinth
    over uneven ground, as E2b)"""
    KF = KH.Frame(cf, (-nf[1], nf[0]), nf)
    foot = {}; subs = []
    for side in ((-1, 1) if cols else ()):
        tc_ = side * (hw_ + KH.COL_T)
        if floor is not None: foot[side] = floor; continue
        a_ = KF.w(tc_ - 14.0, 0.0); b_ = KF.w(tc_ + 14.0, KH.COL_S + 14.0)
        glo, ghi = grect(a_[0], a_[1], b_[0], b_[1], 6.0)
        if ghi - glo > KD_SUB:
            zt = ghi + 2.0
            subs.append(KH._bottom_nodraw(KH.fbox(KF, tc_ - 15.0, tc_ + 15.0, -10.0, KH.COL_S + 17.0, glo - 4.0, zt, KH.WALL_RUIN_MOSS), glo - 4.0))
            foot[side] = zt + 2.0
        else: foot[side] = glo
    lin, key, n_ = KD2_SPEC(kind, hw_, zl, zcap)
    p0 = KH.STATS['props']
    sh = KH.khmer_door(W(), KF, 0.0, 1.0, 0.0, hw_, 'land', None, zl, foot, name, None, lin_sc=lin, ped=(), cols=cols, thr=False,
                       lin_key=key, lin_n=n_)
    STATS['props'] += KH.STATS['props'] - p0
    sh = sh + subs
    if sh:
        _shape(P.merge(*sh) if len(sh) > 1 else sh[0], s01=False); STATS['boxes'] += 1
    for side in ((-1, 1) if cols else ()):                                     # placer footprints: later dressing keeps off the colonnettes
        x, y = KF.w(side * (hw_ + KH.COL_T), KH.COL_S)
        W().PL.add(dict(c=(float(x), float(y)), h=(15.0, 15.0), a=0.0, z=(foot[side] - 2.0, zl), model='world/temple_%s_door.vmdl' % name))
    STATS['khmer_doors'] = STATS.get('khmer_doors', 0) + 1
    return sh


def _gopura3(c, n, half, passages, top_run, comb='aztec_decotrim_facade_a_comb_01', name='gopura', zo_min=None, stand=None):
    """a C3 gopura (world mesh) centred on the wall line at c, outward n: body along +-half, 220 deep; passages [(offset, half width, frame
    scale)]; each passage floor is a flight from the outer threshold to the inner one. -> {offset: (z_out, z_in)}"""
    F = frame(c, n); D = 110.0
    g0, g1 = grect(*F(-half, -D - 8), *F(half, D + 8))
    pier_top = top_run + 128.0; out = {}
    edges = [-half] + [v for (o, hw_, s) in sorted(passages) for v in (o - hw_, o + hw_)] + [half]
    for k in range(0, len(edges), 2):                                          # piers between the passages
        lbox(F, edges[k], edges[k + 1], -D, D, g0 - 48.0, pier_top, side=WALL, outer=WALL_MOSS, nrm=n, bottom=NODRAW, name=name, bld=True)
    for (o, hw_, s) in passages:
        zo = grect(*F(o - hw_, D), *F(o + hw_, D + 40))[1] + 4.0
        if zo_min and o in zo_min: zo = max(zo, zo_min[o])                       # the causeway deck (track W) runs in at its own height
        zi = grect(*F(o - hw_, -D - 40), *F(o + hw_, -D))[1] + 4.0
        out[o] = (zo, zi)
        # the passage floor: a flight (or a flat slab) from the outer threshold to the inner, on a footing
        if abs(zi - zo) < 6.0:
            lbox(F, o - hw_, o + hw_, -D, D, g0 - 48.0, max(zo, zi), side=WALL, top=PAVER, bottom=NODRAW, keep=False)
            zo = zi = max(zo, zi); out[o] = (zo, zi)
        elif zi > zo:
            zf_ = zo; deck_ = bool(zo_min and o in zo_min)
            if APRONS and deck_:                                                # playtest 9: from the deck's own height at the face
                zd_ = KH.deck_top([F(o + t_, D + 0.5) for t_ in (-hw_, 0.0, hw_)])
                if zd_ is not None and zd_ < zo: zf_ = zd_
            flight(F, o - hw_, o + hw_, -D, D, zi, zf_, base=g0 - 48.0, name=name + ' passage')
        else: flight(F, o - hw_, o + hw_, D, -D, zo, zi, base=g0 - 48.0, name=name + ' passage')
        if APRONS and not (zo_min and o in zo_min):                             # playtest 9: steps down to the ground at both faces
            n_ = max(1, int(round(abs(zi - zo) / RISE))) if abs(zi - zo) >= 6.0 else 0
            z_o = zi - (n_ - 1) * RISE if zi > zo and n_ else zo                  # what a foot meets at each face: the lowest tread
            z_i = zo - (n_ - 1) * RISE if zo > zi and n_ else zi
            _apron(F, o - hw_ + 1.0, o + hw_ - 1.0, D, z_o, name=name + '_step')
            _apron(lambda s_, u_, F=F: F(-s_, -u_), -o - hw_ + 1.0, -o + hw_ - 1.0, D, z_i, name=name + '_step')
        jambs(F, o, hw_, -D, D, min(zo, zi), max(zo, zi), max(zo, zi) + 260.0 * s, '%s %.0f' % (name, o))      # playtest 10
        # stepped lintels: the outer half's opening from its own threshold, the inner half's from its own (no slot shows over a frame)
        lbox(F, o - hw_, o + hw_, 0.0, D, zo + 260.0 * s, pier_top, side=WALL)
        lbox(F, o - hw_, o + hw_, -D, 0.0, zi + 260.0 * s, pier_top, side=WALL)
        lbox(F, o - hw_, o + hw_, -0.5, 0.5, min(zo, zi) + 260.0 * s, max(zo, zi) + 260.0 * s, side=WALL, keep=False) if abs(zo - zi) > 1 else None
        if KH.KHMER_LINTEL:                                                 # E2b: the Khmer lintel door (see KD_SPEC) in place of the arch
            nm_ = name + ('_o%+d' % o if o else '')                             # E2d: each old frame's footprint stays reserved (_frame_reserve)
            _frame_reserve((*F(o, D), zo), yaw_front('+y', n), s, nm_)
            _khmer_door3(c, n, o, hw_, s, 1.0, D, zo + 260.0 * s, pier_top, name, cols=not (zo_min and o in zo_min))
            if s >= 1.0:
                _frame_reserve((*F(o, -D), zi), yaw_front('+y', (-n[0], -n[1])), s, nm_ + '_in')
                _khmer_door3(c, n, o, hw_, s, -1.0, D, zi + 260.0 * s, pier_top, name, floor=zi, stand=stand)
            continue
        # frames on both faces (front +y, the opening +-88 x s, corbel to 265 x s)
        put('aztec_decotrim_facade_a_doorframe_01', (0, 0, 0), (*F(o, D), zo), yaw_front('+y', n), scale=s)
        _door_plate(F, o, hw_, D, 1.0, zo, s, 260.0 * s)
        if s >= 1.0:                                                        # (budget: the side passages have a frame on the outer face only)
            put('aztec_decotrim_facade_a_doorframe_01', (0, 0, 0), (*F(o, -D), zi), yaw_front('+y', (-n[0], -n[1])), scale=s)
            _door_plate(F, o, hw_, -D, -1.0, zi, s, 260.0 * s)
    # storeys
    sb_ = dict(bev=dict(r=6.0, rt=0.0)) if WN.ON else {}                        # playtest 10: worn arrises, a course of worn stones on every ledge
    lbox(F, -half + 30.0, half - 30.0, -90.0, 90.0, pier_top, pier_top + 112.0, side=WALL, name=name, **sb_)
    lbox(F, -half * 0.6, half * 0.6, -66.0, 66.0, pier_top + 112.0, pier_top + 202.0, side=WALL, name=name, **sb_)
    cap_ring(F, (-half, half, -D, D), (-half + 30.0, half - 30.0, -90.0, 90.0), pier_top, name + ' 1')
    cap_ring(F, (-half + 30.0, half - 30.0, -90.0, 90.0), (-half * 0.6, half * 0.6, -66.0, 66.0), pier_top + 112.0, name + ' 2')
    ztop = pier_top + 202.0
    if half > 300:                                                              # the triple gate's central tower
        lbox(F, -130.0, 130.0, -52.0, 52.0, ztop, ztop + 90.0, side=WALL, name=name, **sb_); ztop += 90.0
        cap_ring(F, (-half * 0.6, half * 0.6, -66.0, 66.0), (-130.0, 130.0, -52.0, 52.0), ztop - 90.0, name + ' 3')
        cap_ring(F, (-130.0, 130.0, -52.0, 52.0), None, ztop, name + ' 4')
    else: cap_ring(F, (-half * 0.6, half * 0.6, -66.0, 66.0), None, ztop, name + ' 3')
    # crown band under the first storey on both faces, the crest on the top, quoins up the four corners
    for sg in (1, -1):
        nn = (n[0] * sg, n[1] * sg)
        # W3: the crown's carved band (model y -3 .. 13.8) stood 13.8 u out past the pier face over nothing, its back in the storey; now
        # its front sits 1 u inside the face, the band on the 20-u ledge between the pier face and the first storey
        put('aztec_decotrim_facade_a_crown_02', (0, 13.8, 306.0), (*F(0.0, sg * (D - 1.0)), pier_top), yaw_front('+y', nn))
    if comb.endswith('02'): put(comb, (0, -63.0, -0.4), (*F(0.0, 0.0), ztop), yaw_front('+y', n), scale=0.9)
    else: put(comb, (0, -39.0, -24.0), (*F(0.0, 0.0), ztop), yaw_front('+y', n))
    for ss in (-1, 1):
        for su in (-1, 1):
            _quoin(F, ss * half, su * D, ss, su, n, pier_top)
    return out, pier_top, ztop


def _quoin(F, s, u, ss, su, n, ztop):
    """corner_180_02 set into the corner (s, u) of a body whose faces look ss along t and su along n.
    Overhaul 6 W1: the carved faces are model -x and -y (the L opens toward +x +y; mv_open_edges renders), not +x +y as written here
    before: the piece sat inside the body with its open back on the faces. Now -x / -y turn onto the two outward normals and the
    model point (-1, -1) (just inside the carving's outer edge) lands on the corner line, so the carving stands 1-2 u proud."""
    t = (-n[1], n[0]); a = (t[0] * ss, t[1] * ss); b = (n[0] * su, n[1] * su)
    x, y = F(s, u)
    zb = gz(x, y) - 6.0
    sz = (ztop - zb) / 177.8
    yaw = yaw_front('-x', a) if a[0] * b[1] - a[1] * b[0] > 0 else yaw_front('-x', b)      # then -y lands on the other normal
    if not KH.STACK:
        put('aztec_wall_stone_04_corner_180_02', (-1.0, -1.0, 7.3), (x, y, zb), yaw, scale=(1.0, 1.0, sz)); return
    # overhaul 7 round 2 (audit offender 5: one piece stretched 2.35-3.1x up): 178-u units at native proportions (KH.stack_plan: each
    # within 1.15 of square), corner_180_02 / _03 alternating so the carving does not repeat, each running 1 u into the next
    nq, szu, sxy = KH.stack_plan(ztop - zb, 177.4, 1.0)
    zc = zb
    for i in range(nq):
        nm, z0_, hk = (('aztec_wall_stone_04_corner_180_02', 7.3, 177.8), ('aztec_wall_stone_04_corner_180_03', 7.9, 176.9))[(i + int(ss + su + 2) // 2) % 2]
        szk = szu * 177.4 / hk if i < nq - 1 else max(0.5, (ztop - zc) / hk)
        mq = KH.QUOIN_SET['quoin_' + nm[-2:]]                              # 03 at -1.75 (its W4 set point: no coplanar margins)
        put(nm, (mq, mq, z0_), (x, y, zc), yaw, scale=(sxy, sxy, szk), stock=KH.model('quoin_' + nm[-2:]),
            fademindist='%d' % int(KH.QUOIN_FADE * 0.8), fademaxdist='%d' % KH.QUOIN_FADE,
            **({} if KH.KIT_SHADOWS else dict(disableshadows='1')))       # round 3c: set into the body, which casts the shadow (KH.NO_SHADOW)
        zc += hk * szk - KH.STACK_OVERLAP


def _cornice(F, s0, s1, u_face, z, n, cap_z=None):
    """trims_style_a_256 modules along a face from s0 to s1 at z (their back on the face), trims_cap_256 on the wall top at cap_z"""
    P_ = 257.6                                                                  # the module is 257.4 long: no overlap, no seam
    m = int((s1 - s0) // P_)
    if m < 1: return 0
    off = s0 + ((s1 - s0) - P_ * m) / 2.0
    for k in range(m):
        s = off + P_ / 2.0 + P_ * k
        put('aztec_wall_04_trims_style_a_256', (0, -2.9, -1.0), (*F(s, u_face), z), yaw_front('+y', n))
        if cap_z is not None: put('aztec_wall_04_trims_cap_256', (0, -8.7, -1.1), (*F(s, u_face - C3['T']), cap_z), yaw_front('+y', n), scale=(1.0, 1.25, 1.0))
    return m


def c3(rng, notes):
    x0, x1, y1, Hh = C3['x0'], C3['x1'], C3['y1'], C3['H']
    yw0 = float(L.river_y(x0)) + L.RIVER_HW + 20.0; ye0 = float(L.river_y(x1)) + L.RIVER_HW + 20.0
    def run_top(pts):
        return max(grect(a[0], a[1], b[0], b[1], 32.0)[1] for a, b in zip(pts[:-1], pts[1:])) + Hh
    tw = run_top([(x0 - 24, yw0), (x0 + 24, y1)]); tn = run_top([(x0, y1 - 24), (x1, y1 + 24)]); te = run_top([(x1 - 24, ye0), (x1 + 24, y1)])
    gates = {}
    # west: the triple gopura at y 900 (it faces the B court's east gate), a breach where the village trail comes in (y 1500)
    cw = [c_['z'] + 0.5 for c_ in W().sites.get('causeway', []) if abs(c_['b'][0] - x0) < 1.0 and abs(c_['b'][1] - 900.0) < 1.0]
    gates['w'] = _gopura3((x0, 900.0), (-1.0, 0.0), 360.0, [(0.0, 84.0, 1.0), (-230.0, 66.0, 0.78), (230.0, 66.0, 0.78)], tw,
                          comb='aztec_decotrim_facade_a_comb_02', name='gopura_w', zo_min={0.0: cw[0]} if cw else None, stand=_cruciform_tread)
    spans_w = _wall_run('y', x0, yw0, y1 + C3['T'], tw, (-1.0, 0.0), gaps=[(900 - 360, 900 + 360)], name='c3w')
    # north: the single gopura on the axis, a breach at x 2100
    gates['n'] = _gopura3((2600.0, y1), (0.0, 1.0), 200.0, [(0.0, 84.0, 1.0)], tn, name='gopura_n')
    spans_n = _wall_run('x', y1, x0 - C3['T'], x1 + C3['T'], tn, (0.0, 1.0), gaps=[(2400.0, 2800.0), (2100 - 128, 2100 + 128)], name='c3n')
    _breach('x', y1, 2100.0, 128.0, tn, (0.0, 1.0), rng)
    # east: the single gopura at y 1000, a breach at y 1550
    gates['e'] = _gopura3((x1, 1000.0), (1.0, 0.0), 200.0, [(0.0, 84.0, 1.0)], te, name='gopura_e')
    spans_e = _wall_run('y', x1, ye0, y1 + C3['T'], te, (1.0, 0.0), gaps=[(800.0, 1200.0), (1550 - 128, 1550 + 128)], name='c3e')
    _breach('y', x1, 1550.0, 128.0, te, (1.0, 0.0), rng)
    # W3: depth on the C3 faces (plinths, buttresses and panels outside, buttress strips inside between the false windows and drapes)
    rd = np.random.RandomState(3303)
    def wins(s0, s1, sgn): return tuple(sgn * v for v in np.arange(s0 + 192.0, s1 - 128.0, 384.0))     # the false windows' places (below)
    ww = wins(-(y1 - 80), -(yw0 + 80), -1.0); wn = wins(-(x1 - 80), -(x0 + 80), -1.0); we = wins(ye0 + 80, y1 - 80, 1.0)
    face_depth('y', x0, spans_w, tw, (-1.0, 0.0), rd)
    face_depth('y', x0, spans_w, tw, (-1.0, 0.0), rd, inner_avoid=(1500.0, 1750.0) + ww, outer=False)
    face_depth('x', y1, spans_n, tn, (0.0, 1.0), rd)
    face_depth('x', y1, spans_n, tn, (0.0, 1.0), rd, inner_avoid=(1860.0, 3150.0) + wn, outer=False)
    face_depth('y', x1, spans_e, te, (1.0, 0.0), rd)
    face_depth('y', x1, spans_e, te, (1.0, 0.0), rd, inner_avoid=(1760.0, 640.0) + we, outer=False)
    # corner bastions (NW, NE) and the river-end bastions (they stand into the bank)
    for (bx_, by_, top) in ((x0, y1, max(tw, tn)), (x1, y1, max(te, tn)), (x0, yw0, tw), (x1, ye0, te)):
        g0, _ = grect(bx_ - 56, by_ - 56, bx_ + 56, by_ + 56)
        box((bx_ - 52, by_ - 52, g0 - 64.0), (bx_ + 52, by_ + 52, top + 40.0), side=WALL, outer=WALL_MOSS, nrm=(0, 0), bottom=NODRAW, name='bastion', bld=True)
        if WN.ON: _stones(WN.slabs(KH.Frame((bx_, by_), (1.0, 0.0), (0.0, 1.0)), -58.0, 58.0, -58.0, 58.0, top + 52.0, 13.0, STEP, 'bastion', ln=58.0, wd=58.0, out=0.0, lift=2.0, r=9.0, rt=4.5), 'coping')
        else: box((bx_ - 58, by_ - 58, top + 40.0), (bx_ + 58, by_ + 58, top + 52.0), side=STEP, keep=False)
    # cornice + coping modules on the outer face within 3 modules of each gopura (OVERHAUL_5_STOCK 3.4); the whole west front
    Fw = frame((x0, 0.0), (-1.0, 0.0)); Fn = frame((0.0, y1), (0.0, 1.0)); Fe = frame((x1, 0.0), (1.0, 0.0))
    # frame s runs along t = n turned +90: west t = (0, -1) -> s = -y; north t = (-1, 0) -> s = -x; east t = (0, 1) -> s = y
    nc = 0
    # outer faces: the cornice (and on the west front the cap) along every stretch between gopuras, breaches and bastions
    for (a_, b_) in ((yw0 + 60.0, 540.0), (1260.0, y1 - 60.0)):
        nc += _cornice(Fw, -b_, -a_, C3['T'], tw - 98.0, (-1.0, 0.0), cap_z=tw + 14.0)
    for (a_, b_) in ((x0 + 60.0, 2100.0 - 148.0), (2100.0 + 148.0, 2400.0), (2800.0, x1 - 60.0)):
        nc += _cornice(Fn, -b_, -a_, C3['T'], tn - 98.0, (0.0, 1.0))
    for (a_, b_) in ((ye0 + 60.0, 800.0), (1200.0, 1550.0 - 148.0), (1550.0 + 148.0, y1 - 60.0)):
        nc += _cornice(Fe, a_, b_, C3['T'], te - 98.0, (1.0, 0.0))
    # false windows (Khmer baluster windows, blind) every ~512 u on the inner faces, pilasters on the outer faces every ~1024 u
    nw = 0
    for (F_, s0, s1, n_, top) in ((Fw, -(y1 - 80), -(yw0 + 80), (1.0, 0.0), tw), (Fn, -(x1 - 80), -(x0 + 80), (0.0, -1.0), tn), (Fe, ye0 + 80, y1 - 80, (-1.0, 0.0), te)):
        for s in np.arange(s0 + 192.0, s1 - 128.0, 384.0):
            x, y = F_(s, 0.0)
            # W3: clear of each gap by the window's half width + 20 (the west gopura is 360 u half long: a window at y 1244 stood half on its body,
            # check_world 12)
            if any(math.hypot(x - gx, y - gy) < r_ for (gx, gy, r_) in ((x0, 900.0, 445.0), (2600.0, y1, 300.0), (x1, 1000.0, 300.0), (2100.0, y1, 300.0), (x1, 1550.0, 300.0))): continue
            put('aztec_decotrim_set3_frame_angle_02', (0, 0, 0), (x + n_[0] * (C3['T'] + 2.0), y + n_[1] * (C3['T'] + 2.0), gz(x, y) + 190.0),
                yaw_front('+y', n_)); nw += 1
    # lianas over the outer faces from the coping edge (Ta Prohm), clear of the gopuras and breaches
    nr = 0
    # (on the inner faces: the outer faces carry the cornice, which a drape would cut through)
    for (F_, s_, top, n_) in ((Fn, -1860.0, tn, (0.0, -1.0)), (Fn, -3150.0, tn, (0.0, -1.0)), (Fe, 1760.0, te, (-1.0, 0.0)), (Fe, 640.0, te, (-1.0, 0.0)),
                              (Fw, -1500.0, tw, (1.0, 0.0)), (Fw, -1750.0, tw, (1.0, 0.0))):
        x, y = F_(s_, -C3['T'] - 6.5)
        drape(x, y, top + 14.0, yaw_front('+y', n_), rng.uniform(56.0, 84.0), rng.uniform(130.0, 220.0)); nr += 1
    notes.append('C3: wall tops west %.0f, north %.0f, east %.0f (320 over the highest ground of each run); %d cornice modules, %d blind windows, %d root drapes'
                 % (tw, tn, te, nc, nw, nr))
    return gates, dict(w=tw, n=tn, e=te)


# ---------------------------------------------------------------- C2: the gallery
def _side(cx, cy, key):
    hx, hy = C2['hx'], C2['hy']
    return dict(s=dict(n=(0.0, -1.0), D=hy, Lh=hx, full=False), n=dict(n=(0.0, 1.0), D=hy, Lh=hx, full=False),
                e=dict(n=(1.0, 0.0), D=hx, Lh=hy, full=True), w=dict(n=(-1.0, 0.0), D=hx, Lh=hy, full=True))[key]


def _corbels(F, n, p_, q_, u_wall, u_col, zc):
    """round 6 V8: the gallery's stepped vault line under the slab (zc + 152 .. 176) between s p_ .. q_ (1.5 u short of each end: no face
    in the gopura's / tower's end planes). Along the outer wall's inner face (u_wall): a course out 8 u (zc + 140 .. 146) and one out 16 u
    (zc + 146 .. 152, its top on the slab's soffit), their backs on the wall's face; over the colonnade (u_col): an architrave 16 u wide
    (zc + 142 .. 152) inside the capitals' 36 u and 2 u inside the slab's court edge. Faces against the wall / slab are NODRAW. (gen 10,
    ZF10 on; off: 0.5 u short, courses to zc + 147 / 156, the architrave to 156, the backs 2 u inside the wall.) Non-solid (_deco_mesh)"""
    e_ = 1.5 if ZF10 else 0.5                                                 # gen 10: 1.5 u short (World.unfight moves the slab's
    a_, b_ = p_ + e_, q_ - e_                                                  # soffit 0.75 u down, so its end face reaches under zc + 152)
    if b_ - a_ < 8.0: return 0
    sg = 1.0 if u_wall > u_col else -1.0                                       # +u: toward the outer wall
    out = []
    def cb(u0, u1, z0, z1, hide):
        lo_ = F(a_, u0); hi_ = F(b_, u1)
        sh = P.box((min(lo_[0], hi_[0]), min(lo_[1], hi_[1]), z0), (max(lo_[0], hi_[0]), max(lo_[1], hi_[1]), z1), mat=WALL)
        def rule(i, nn):
            if nn[2] > 0.9 and 'top' in hide: return NODRAW
            if 'back' in hide and nn[0] * n[0] * sg + nn[1] * n[1] * sg > 0.9: return NODRAW
            return None
        out.append(P.materials(sh, rule))
    if ZF10:                                                                   # gen 10: no face in another's plane (see ZF10)
        cb(u_wall - sg * 8.0, u_wall, zc + 140.0, zc + 146.0, ('top', 'back'))
        cb(u_wall - sg * 16.0, u_wall, zc + 146.0, zc + 152.0, ('top', 'back'))
        cb(u_col - sg * 6.0, u_col + sg * 10.0, zc + 142.0, zc + 152.0, ('top',))
    else:
        cb(u_wall - sg * 8.0, u_wall + sg * 2.0, zc + 140.0, zc + 147.0, ('top', 'back'))
        cb(u_wall - sg * 16.0, u_wall + sg * 2.0, zc + 146.0, zc + 156.0, ('top', 'back'))
        cb(u_col - sg * 6.0, u_col + sg * 10.0, zc + 142.0, zc + 156.0, ('top',))
    _deco_mesh(out, 'corbel')
    STATS['corbel_runs'] = STATS.get('corbel_runs', 0) + 1
    return len(out)


def _pier_tiles(F, n, s, u_c, hw, zc):
    """round 6 V15: a carved relief tile on a colonnade pillar's walk face (toward the outer wall) and, on one pillar in two, its court
    face; tile and height by a hash of the pillar's position (the build's random draws are left alone)"""
    x, y = F(s, u_c); h = zlib.crc32(('pier %.0f %.0f' % (x, y)).encode())
    sc_, z_lo, z_rng, fade = PIER_TILE
    keys = KH.TILES; nn_ = 0
    for k, sgn in enumerate((1.0, -1.0)):                                       # +n: the walk face (toward the outer wall)
        if k == 1 and (h >> 9) & 1: continue
        key = keys[(h >> (3 * k)) % len(keys)]
        zc_ = zc + z_lo + ((h >> (12 + 4 * k)) % 9) * z_rng / 8.0
        nrm = (n[0] * sgn, n[1] * sgn)
        wx, wy = F(s, u_c + sgn * (hw - 0.5))
        e = put(KH.KIT[key][0].split('/')[-1], (0.0, 0.0, 0.0), (wx, wy, zc_), yaw_front('-x', nrm), scale=sc_, solid='0', reg=False,
                stock=KH.model(key), fademindist='%d' % fade[0], fademaxdist='%d' % fade[1], disableshadows='1')
        if e is not None: nn_ += 1
    STATS['pier_tiles'] = STATS.get('pier_tiles', 0) + nn_
    return nn_


BARS = os.environ.get('MV_TEMPLE_BARS', '0') != '0'          # playtest 9: no stone bars in the gallery's windows


def c2(c, zc, rng, notes):
    hx, hy, Tw, walk, Hw = C2['hx'], C2['hy'], C2['wall'], C2['walk'], C2['H']
    zt = zc + Hw
    # the terrace (inside the walls, so its faces never meet a wall face)
    g0, _ = grect(c[0] - hx, c[1] - hy, c[0] + hx, c[1] + hy, 48.0)
    box((c[0] - hx + 8, c[1] - hy + 8, g0 - 48.0), (c[0] + hx - 8, c[1] + hy - 8, zc), side=RUIN, top=PAVER, bottom=NODRAW, keep=False)
    W().surface(c[0] - hx, c[1] - hy, c[0] + hx, c[1] + hy, zc)
    bays = {'n': (230.0, 422.0), 'w': (-380.0, -188.0)}              # collapsed bays (s range in the side frame): flank routes
    wins = {'s': (-380.0, -250.0, 250.0, 380.0), 'n': (-380.0, -250.0, 0.0, 0.0), 'e': (-330.0, -230.0, 230.0, 330.0), 'w': (230.0, 330.0)}
    nwin = npil = 0
    for key in ('s', 'n', 'e', 'w'):
        sd = _side(c[0], c[1], key); n = sd['n']; D = sd['D']; Lh = sd['Lh']; F = frame(c, n)
        e_ = Lh if sd['full'] else Lh - Tw                                     # E/W walls run the full length; N/S abut them
        gb0, _ = grect(*F(-Lh, D - Tw), *F(Lh, D + 48))
        base = gb0 - 64.0
        feats = [(-160.0, 160.0, 'gopura')] + ([(bays[key][0], bays[key][1], 'bay')] if key in bays else []) + \
                [(w_ - 24.0, w_ + 24.0, 'win') for w_ in wins[key] if w_]
        feats.sort(); a = -e_
        for (f0, f1, kind) in feats + [(e_, e_, 'end')]:
            if f0 > a: lbox(F, a, f0, D - Tw, D, base, zt, side=WALL, outer=WALL_MOSS, nrm=n, bottom=NODRAW, name='c2wall', bld=True)
            if kind == 'win':                                               # sill and lintel
                lbox(F, f0, f1, D - Tw, D, base, zc + 40.0, side=WALL, outer=WALL_MOSS, nrm=n, bottom=NODRAW, name='c2wall')
                lbox(F, f0, f1, D - Tw, D, zc + 100.0, zt, side=WALL, outer=WALL_MOSS, nrm=n, name='c2wall')
                # playtest 9 (skink52: "iron bars made out of stone ... not accurate to the vibe"): the two balusters are gone, the window is
                # open: seen, shot and thrown through. Playtest 10 ("invisible barriers are boring"): the player clip that filled it is no longer written either
                # (inner_clip; MV_INNER_CLIPS=1 = as before): who climbs the 40-u sill gets through, bots do not. MV_TEMPLE_BARS=1: the bars as before
                if not BARS:
                    pa_, pb_ = F(f0, D - Tw), F(f1, D)
                    if not hasattr(W(), 'windows'): W().windows = []
                    W().windows.append((*F((f0 + f1) / 2, D), n[0], n[1], 24.0, zc + 40.0, zc + 100.0))      # mv_vines hangs no ivy over an open window
                    W().inner_clip(P.box((min(pa_[0], pb_[0]), min(pa_[1], pb_[1]), zc + 40.0), (max(pa_[0], pb_[0]), max(pa_[1], pb_[1]), zc + 100.0), mat=TER.CLIP))
                    # CS2's nav generator walks through player clip (measured: 1,601 of 20,934 areas stand inside one), so a bot would climb the
                    # sill and run against the clip: no nav in the opening. From 38 u over the floor, 12 u past both faces (the frame's rim)
                    q0_, q1_ = F(f0, D - Tw - 12.0), F(f1, D + 12.0)
                    W().sites.setdefault('nav_shut', []).append((min(q0_[0], q1_[0]), min(q0_[1], q1_[1]), zc + 38.0, max(q0_[0], q1_[0]), max(q0_[1], q1_[1]), zc + 104.0))
                for b_ in (-8.0, 8.0) if BARS else ():
                    lbox(F, (f0 + f1) / 2 + b_ - 3.0, (f0 + f1) / 2 + b_ + 3.0, D - Tw + 10.0, D - 10.0, zc + 40.0, zc + 100.0, side=STEP, keep=False)
                x, y = F((f0 + f1) / 2, D + 4.2)
                # W3: x1.4 / x1.42: the frame's own opening (35 x 43, measured) now takes the 48 x 60 window, its 11-u ring on the stone
                # round it (at x1 two thirds of the ring's back hung over the opening: check_world 12)
                put('aztec_decotrim_set3_frame_64x56_01', (0, 0, 0), (x, y, zc + 70.0), yaw_front('+y', n), scale=(1.4, 1.0, 1.42)); nwin += 1
            elif kind == 'bay':                                             # broken down to 40 u over the floor, stepped ends
                zb_ = zc + 40.0 + rng.uniform(-6, 6)
                if WN.ON:                                                   # playtest 10: worn ends, worn stones on the broken wall, steps instead of ramps
                    zb_ = zc + 40.0; Kb = WN.frame_of(F); Kb = KH.Frame(Kb.w(0.0, D - Tw / 2.0), Kb.u, Kb.n)
                    lbox(F, f0, f1, D - Tw + 0.5, D - 0.5, base, zb_ - 10.0, side=RUIN, bottom=NODRAW, name='c2bay')
                    _stones(WN.slabs(Kb, f0, f1, -Tw / 2.0, Tw / 2.0, zb_ - 1.0, 21.0, RUIN, 'c2 bay', ln=46.0, wd=80.0, out=0.8, lift=1.3, r=5.0, rt=3.5, free=(False, False, True, True)), 'breach')
                    for sg, ss in ((1, f0), (-1, f1)):
                        zs_ = KH.course_lines(zb_ - 4.0, zt)
                        _stones(WN.broken_end(Kb, ss, sg, Tw / 2.0, zb_ - 4.0, zb_, zt, [(90.0, 30.0), (zt - zb_, 5.0)], 'c2 bay', zs_, WALL_MOSS), 'breach', paint=BV.moss(base=0.2, amp=0.36, seed=62))
                    _apron(F, f0 + 30.0, f1 - 30.0, D, zb_, name='c2 bay step', most=40)
                    st_ = []
                    for k_ in range(1, 5): st_ += WN.steps(WN.frame_of(F), f0 + 30.0, f1 - 30.0, D - Tw - TREAD * (k_ - 1), D - Tw - TREAD * k_, zc - 2.0, zb_ - RISE * k_, STEP, 'c2 bay in')
                    _stones(st_, 'steps')
                else:
                    lbox(F, f0, f1, D - Tw, D, base, zb_, side=RUIN, bottom=NODRAW, name='c2bay')
                    for sg, ss in ((1, f0), (-1, f1)):
                        lbox(F, ss, ss + sg * 30.0, D - Tw, D, zc + 40.0, zc + 130.0, side=RUIN, keep=False)
                gl_, gh_ = grect(*F(f0 + 30, D), *F(f1 - 30, D + 120))
                if zc + 40.0 - gl_ > 12.0 and not WN.ON:                    # a rubble ramp up to the broken top from outside
                    run_ = (zc + 40.0 - gl_) * 1.7
                    a_ = F(f0 + 30, D); b_ = F(f1 - 30, D + run_)
                    lo_ = (min(a_[0], b_[0]), min(a_[1], b_[1])); hi_ = (max(a_[0], b_[0]), max(a_[1], b_[1]))
                    rise = {'s': '+y', 'n': '-y', 'e': '-x', 'w': '+x'}[key]
                    _shape(P.wedge((lo_[0], lo_[1], gl_ - 24.0), (hi_[0], hi_[1], zc + 40.0), rise=rise, mat=RUIN), s01=True); STATS['boxes'] += 1
                a_ = F(f0 + 30, D - Tw); b_ = F(f1 - 30, D - Tw - 72.0)          # and down onto the gallery floor inside
                lo_ = (min(a_[0], b_[0]), min(a_[1], b_[1])); hi_ = (max(a_[0], b_[0]), max(a_[1], b_[1]))
                if not WN.ON: _shape(P.wedge((lo_[0], lo_[1], zc - 2.0), (hi_[0], hi_[1], zc + 40.0), rise={'s': '-y', 'n': '+y', 'e': '+x', 'w': '-x'}[key], mat=RUIN), s01=True); STATS['boxes'] += 1
                for j in range(4):                                          # the fallen roof slabs and courses
                    x, y = F(rng.uniform(f0 + 20, f1 - 20), D - Tw - rng.uniform(20, walk - 30))
                    nm_ = ('aztec_wall_stone_01_rubble_loose_128', 'aztec_stairs_02_rock_09', 'aztec_wall_03_collapsed_pile_01', 'aztec_stairs_02_rock_05')[j]
                    # overhaul 6 W4: the pile sat 7 u over the gallery floor at zc - 3 (check_play 6, W4 pass 1, once the stone rule freed
                    # its spot); piles sink 8 like the ones outside (-6 on the ground)
                    put(nm_, (0, 0, 0), (x, y, zc - (8.0 if 'pile' in nm_ else 3.0)), rng.uniform(0, 360), tag='rock', check=True)
            if kind != 'end': a = f1
        # coping on the wall top
        cs = Lh + 4.0 if sd['full'] else Lh - Tw - 4.0
        for (p_, q_) in ((-cs, -160.0), (160.0, cs)):
            bs = [(b0, b1) for (b0, b1, k_) in feats if k_ == 'bay' and b1 > p_ and b0 < q_]
            pts = [p_] + [v for b in bs for v in b] + [q_]
            for k in range(0, len(pts), 2):
                if WN.ON: slab_roof(F, pts[k], pts[k + 1], D - Tw - 4.0, D + 4.0, zt - 1.0, zt + 12.0, side=STEP, keep=False, name='c2coping %s%d' % (key, k), ln=96.0, wd=80.0, out=0.0, lift=1.5, rt=4.5)
                else: lbox(F, pts[k], pts[k + 1], D - Tw - 4.0, D + 4.0, zt, zt + 12.0, side=STEP, keep=False,
                     bev=dict(r=3.0, rt=4.0) if BV.ON else None)        # (overhaul 7) the coping's arrises rolled 4 u
        # W3: a two-step plinth course along the outer face (+12 to 18 u, +7 to 30 u over the lowest ground of each 128-u step, never
        # over the floor + 10: the window frames), none across the gopura or a collapsed bay; and stepped piers (+10, 24 wide) either
        # side of the gopura block, from the plinth to the coping
        skip = [(-160.0, 160.0)] + [(b0_, b1_) for (b0_, b1_, k_) in feats if k_ == 'bay']
        pts = [-e_] + [v for (a0_, b0_) in sorted(skip) for v in (a0_, b0_)] + [e_]
        for k in range(0, len(pts), 2):
            p_, q_ = pts[k], pts[k + 1]
            n128 = max(1, int(math.ceil((q_ - p_) / 128.0)))
            for j in range(n128):
                a_, b_ = p_ + (q_ - p_) * j / n128, p_ + (q_ - p_) * (j + 1) / n128
                if b_ - a_ < 4.0: continue
                gl_ = grect(*F(a_, D), *F(b_, D + 14.0), 16.0)[0]
                z1_ = min(gl_ + 18.0, zc + 10.0); z2_ = min(gl_ + 30.0, zc + 10.0)
                if z1_ > base + 1.0: lbox(F, a_, b_, D - 1.0, D + 12.0, base, z1_, side=WALL, outer=WALL_MOSS, nrm=n, bottom=NODRAW, name='c2plinth')
                if z2_ > z1_ + 1.0: lbox(F, a_, b_, D - 1.0, D + 7.0, z1_, z2_, side=WALL, outer=WALL_MOSS, nrm=n, keep=False)
        for sg_ in (-1, 1):
            a_, b_ = sorted((sg_ * 160.0, sg_ * 184.0))
            lbox(F, a_, b_, D - 1.0, D + 10.0, base, zt, side=WALL, outer=WALL_MOSS, nrm=n, bottom=NODRAW, name='c2pier')
        # the roofed walk: slab, stepped upper roof, inner colonnade; none over the gopura, the corner squares or a collapsed bay
        r0, r1 = -(Lh - 144.0), Lh - 144.0
        spans = [(r0, -160.0), (160.0, r1)]
        if key in bays:
            b0, b1 = bays[key]; spans = [(p_, q_) for (p_, q_) in spans for (p_, q_) in ((p_, min(q_, b0)), (max(p_, b1), q_)) if q_ - p_ > 1]
        for (p_, q_) in spans:
            slab_roof(F, p_, q_, D - Tw - walk - 8.0, D - Tw, zc + 152.0, zc + 176.0, side=WALL, top=ROOF, name='c2roof',
                      bottom=SOFFIT if SOFFIT_ON else None, **(dict(ln=74.0, wd=130.0, out=0.0, lift=0.8, rt=4.0, free=(True, True, True, False)) if WN.ON else {}))      # round 6 V8: the darker roof-stone soffit
            slab_roof(F, p_, q_, D - Tw - walk + 8.0, D - Tw, zc + 175.0 if WN.ON else zc + 176.0, zc + 196.0, side=WALL, top=ROOF, keep=False, name='c2roof2',
                      **(dict(ln=62.0, wd=130.0, out=0.0, lift=1.5, r=6.0, rt=5.0, free=(True, True, True, False)) if WN.ON else {}))
            for s in np.arange(p_ + 40.0, q_ - 24.0, 88.0):
                _pillar(F(s, D - Tw - walk), 14.0, zc, zc + 152.0); npil += 1
                if PIER_RELIEF: _pier_tiles(F, n, s, D - Tw - walk, 14.0, zc)
            if CORBEL_ON: _corbels(F, n, p_, q_, D - Tw, D - Tw - walk, zc)
            m_ = int((q_ - p_ - 8.0) // 256.0)
            for k in range(m_):                                             # the ridge trim on the court edge of the slab (2 LODs)
                s = p_ + (q_ - p_ - 256.0 * m_) / 2.0 + 128.0 + 256.0 * k
                put('aztec_roof_trim_01_g_256', (17.0, 0.0, 0.0), (*F(s, D - Tw - walk - 8.0), zc + 176.0), yaw_front('+x', (-n[0], -n[1])))
            for s in (p_ + 6.0, q_ - 6.0):                                  # the slab's broken end at a bay
                if key in bays and min(abs(s - bays[key][0]), abs(s - bays[key][1])) < 10.0:
                    x, y = F(s, D - Tw - walk / 2.0)
                    put('aztec_wall_stone_04_doorlintel_128_01', (0, 0, 0), (x, y, zc + 7.0), yaw_front('+y', n) + rng.uniform(-14, 14), scale=(0.8, 1.6, 1.0), tag='rock', check=True)
        # the axial gopura: outer block, inner block, the walk's roof block, two storeys; the passage 132 wide, the gallery runs through it
        g_o, _ = grect(*F(-160, D), *F(160, D + 40))
        for (p_, q_) in ((-160.0, -66.0), (66.0, 160.0)):
            lbox(F, p_, q_, D - Tw, D + 40.0, g_o - 64.0, zc + 260.0, side=WALL, outer=WALL_MOSS, nrm=n, bottom=NODRAW, name='c2gopura', bld=True)
            lbox(F, p_, q_, D - Tw - walk - 26.0, D - Tw - walk, zc, zc + 260.0, side=WALL, name='c2gopura')
        # the threshold outside the wall. It starts at the terrace's own face (8 u inside the wall): from D on, an open slot 8 u wide and 28 to
        # 44 u deep lay across the passage of all four gopuras. A player steps over it, but CS2's nav made no link over it in either compile: no bot
        # could use a gate of the gallery, and the yard east of it was a place without a way out for them (24 Dec 2026, compiled nav)
        lbox(F, -66.0, 66.0, D - 8.0, D + 40.0, g_o - 64.0, zc, side=WALL, top=PAVER, bottom=NODRAW, keep=False)
        lbox(F, -66.0, 66.0, D - Tw, D + 40.0, zc + 208.0, zc + 260.0, side=WALL, keep=False)
        lbox(F, -66.0, 66.0, D - Tw - walk - 26.0, D - Tw - walk, zc + 208.0, zc + 260.0, side=WALL, keep=False)
        lbox(F, -160.0, 160.0, D - Tw - walk, D - Tw, zc + 152.0, zc + 260.0, side=WALL, keep=False)
        sb_ = dict(bev=dict(r=6.0, rt=0.0)) if WN.ON else {}                  # playtest 10: worn arrises, a course of worn stones on every ledge
        lbox(F, -130.0, 130.0, D - Tw - walk - 6.0, D + 20.0, zc + 260.0, zc + 320.0, side=WALL, top=ROOF, name='c2gopura', **sb_)
        lbox(F, -96.0, 96.0, D - Tw - walk + 24.0, D, zc + 320.0, zc + 370.0, side=WALL, top=ROOF, keep=False, **sb_)
        r1_, r2_, r3_ = (-160.0, 160.0, D - Tw - walk - 26.0, D + 40.0), (-130.0, 130.0, D - Tw - walk - 6.0, D + 20.0), (-96.0, 96.0, D - Tw - walk + 24.0, D)
        cap_ring(F, r1_, r2_, zc + 260.0, 'c2 gop %s 1' % key); cap_ring(F, r2_, r3_, zc + 320.0, 'c2 gop %s 2' % key); cap_ring(F, r3_, None, zc + 370.0, 'c2 gop %s 3' % key)
        jambs(F, 0.0, 66.0, D - Tw, D + 40.0, zc, zc, zc + 208.0, 'c2 %s out' % key); jambs(F, 0.0, 66.0, D - Tw - walk - 26.0, D - Tw - walk, zc, zc, zc + 208.0, 'c2 %s in' % key)
        if KH.KHMER_LINTEL:                                                 # E2c: the Khmer lintel door on both faces (see KD2)
            _frame_reserve((*F(0.0, D + 40.0), zc), yaw_front('+y', n), 0.8, 'c2_' + key)
            _frame_reserve((*F(0.0, D - Tw - walk - 26.0), zc), yaw_front('+y', (-n[0], -n[1])), 0.8, 'c2_%s_in' % key)
            _khmer_door2(F(0.0, D + 40.0), n, 66.0, zc + 208.0, zc + 260.0, 'c2', 'c2_' + key, floor=None if key in 'ne' else zc, cols=key != 's')
            _khmer_door2(F(0.0, D - Tw - walk - 26.0), (-n[0], -n[1]), 66.0, zc + 208.0, zc + 260.0, 'c2', 'c2_%s_in' % key, floor=zc)
        else:
            put('aztec_decotrim_facade_a_doorframe_01', (0, 0, 0), (*F(0.0, D + 40.0), zc), yaw_front('+y', n), scale=0.8)
            put('aztec_decotrim_facade_a_doorframe_01', (0, 0, 0), (*F(0.0, D - Tw - walk - 26.0), zc), yaw_front('+y', (-n[0], -n[1])), scale=0.8)
            _door_plate(F, 0.0, 66.0, D + 40.0, 1.0, zc, 0.8, 208.0)                # W3: the frames' open spandrels from the passage
            _door_plate(F, 0.0, 66.0, D - Tw - walk - 26.0, -1.0, zc, 0.8, 208.0)
        put('aztec_decotrim_facade_a_crown_02', (0, 0, 306.0), (*F(0.0, D + 20.0), zc + 260.0), yaw_front('+y', n))
        put('aztec_decotrim_facade_a_comb_01', (0, -39.0, -24.0), (*F(0.0, D - Tw - walk / 2.0 + 12.0), zc + 370.0), yaw_front('+y', n), scale=0.85)
        for ss in (-1, 1): _quoin(F, ss * 160.0, D + 40.0, ss, 1, n, zc + 260.0)
        for k in (-1, 1):                                                   # relief panels on the gopura's court face, either side of the door
            put('aztec_decotrim_set2_deco_panel_01', (-46.0, -3.0, 0.0), (*F(k * 131.0, D - Tw - walk - 26.0), zc + 60.0), yaw_front('+y', (-n[0], -n[1])), scale=0.6)
        W().keep(*F(0.0, D + 20.0), 66.0, z=zc, name='gopura')
    # the corner towers: over the corner squares of the walk, on a pillar at the inner corner
    for sx in (-1, 1):
        for sy in (-1, 1):
            ox, oy = c[0] + sx * hx, c[1] + sy * hy; ix, iy = c[0] + sx * (hx - Tw - walk), c[1] + sy * (hy - Tw - walk)
            _pillar((ix, iy), 16.0, zc, zc + 152.0)
            x0_, x1_ = sorted((ox + sx * 16.0, ox - sx * 176.0)); y0_, y1_ = sorted((oy + sy * 16.0, oy - sy * 176.0))
            for k, (ins, z0_, z1_) in enumerate(((0.0, zc + 152.0, zc + 260.0), (16.0, zc + 260.0, zc + 330.0), (34.0, zc + 330.0, zc + 390.0), (52.0, zc + 390.0, zc + 430.0))):
                box((x0_ + ins, y0_ + ins, z0_), (x1_ - ins, y1_ - ins, z1_), side=WALL, top=ROOF, name='c2tower', keep=k == 0,
                    bev=dict(r=5.0, rt=5.0, seg=2) if BV.ON else None)      # (overhaul 7) tier arrises rounded (the next tier stands 16-18 u in)
            mxc, myc = (x0_ + x1_) / 2, (y0_ + y1_) / 2
            for nn in ((sx, 0.0), (0.0, sy)):
                fx = mxc + nn[0] * ((x1_ - x0_) / 2 - 16.0); fy = myc + nn[1] * ((y1_ - y0_) / 2 - 16.0)
                put('aztec_decotrim_facade_a_crown_02', (0, 0, 306.0), (fx, fy, zc + 260.0), yaw_front('+y', nn), scale=(0.55, 1.0, 1.0))
    notes.append('C2: gallery %d x %d, wall top zc+%d, %d baluster windows, %d colonnade pillars, 2 collapsed bays, 4 corner towers, 4 gopuras'
                 % (2 * hx, 2 * hy, Hw, nwin, npil))
    W().sites['waypoints'] += [('temple gallery W', c[0] - hx + Tw + walk / 2, c[1] - 200.0, zc), ('temple gallery N', c[0] + 200.0, c[1] + hy - Tw - walk / 2, zc)]


# ---------------------------------------------------------------- C1: the central terrace and the prasat
def _antefix_ring(cx, cy, r, z, w, mid=True):
    """W3: lotus-petal antefixes (world-mesh frusta, w square at the foot, 1.8 w tall, a 1-u point) round an octagonal cornice ring of
    flat radius r at z: one on each corner (on the corner's bisector, inside the octagon) and, with mid, one on each face's middle.
    Each lies wholly on the ring (support 100 % by construction)."""
    k8 = 1.0 / math.cos(math.radians(22.5)); n = 0
    for i in range(8):
        spots = [(math.radians(22.5 + 45.0 * i), r * k8 - w * 0.75 - 1.0)] + ([(math.radians(45.0 * i), r - w / 2.0 - 1.0)] if mid else [])
        for (ang, rr) in spots:
            u = (math.cos(ang), math.sin(ang)); nn = (-u[1], u[0])
            F_ = KH.Frame((cx + u[0] * rr, cy + u[1] * rr), u, nn)
            _shape(KH.fbox(F_, -w / 2, w / 2, -w / 2, w / 2, z - 0.5, z + 1.8 * w, WALL, top=(w / 2 - 0.5, w / 2 - 0.5))); STATS['boxes'] += 1; n += 1
    STATS['antefix'] = STATS.get('antefix', 0) + n
    return n


def c1(c, zc, rng, notes):
    cx, cy = c
    zl, zu = zc + 80.0, zc + 144.0
    box((cx - 200, cy - 200, zc - 4.0), (cx + 200, cy + 200, zl), side=WALL, top=PAVER, name='c1')
    box((cx - 160, cy - 160, zl), (cx + 160, cy + 160, zu), side=WALL, top=PAVER, name='c1')
    W().surface(cx - 200, cy - 200, cx + 200, cy + 200, zl); W().surface(cx - 160, cy - 160, cx + 160, cy + 160, zu)
    if WN.ON:                                           # playtest 10: both terraces' edges in worn stones (the +80 ledge whole, a 26-u course round the top)
        for k_, n_ in enumerate(((0.0, -1.0), (0.0, 1.0), (-1.0, 0.0), (1.0, 0.0))):
            Fk = WN.frame_of(frame((cx, cy), n_)); ax_ = bool(n_[0]); e_ = 157.0 if ax_ else 200.0; e2_ = 134.0 if ax_ else 160.0
            _stones(WN.slabs(Fk, -e_, e_, 157.0, 200.0, zl + 0.4, 18.0, STEP, 'c1 ledge %d' % k_, ln=70.0, wd=60.0, out=1.5, lift=0.5, r=7.0, rt=3.5, free=(not ax_, not ax_, False, True),
                             skip=((-52.0, 52.0),) if ax_ else ()), 'caps')
            _stones(WN.slabs(Fk, -e2_, e2_, 134.0, 160.0, zu + 0.3, 18.0, STEP, 'c1 top %d' % k_, ln=62.0, wd=60.0, out=1.5, lift=0.2, r=7.0, rt=3.5, free=(not ax_, not ax_, False, True)), 'caps')
    # west and east: axial flights to the top (18 risers); north and south: flights to the +80 ledge
    for sg in (-1, 1):
        F = frame((cx, cy), (sg * 1.0, 0.0))
        flight(F, -48.0, 48.0, 160.0, 376.0, zu, zc, base=zc - 4.0, name='C1 %s' % ('E' if sg > 0 else 'W'))
        # the sloped stone side rails: world-mesh copings on the nosing line (ov5 fix pass: the stock centerstair_left / _right kinked
        # level halfway down a uniform flight, floating over the steps and cutting into them)
        stair_copings(F, -48.0, 48.0, 160.0, 376.0, zu, zc, zc - 4.0)
        if os.environ.get('MV_C1_NEWEL', '1') != '0':       # playtest 13 ("the side part of the stairs is sharp and abrupt"): the cheeks' sloped tops ran out in a bare wedge
            Fw = WN.frame_of(F)                             # at the head and a sawn-off end at the foot: a squared post with a capping stone closes both (the way between them stays 61 u wide)
            for (sa, sb) in ((-50.0, -34.0), (34.0, 50.0)):
                for (ua, ub, zb_, zt_) in ((157.0, 180.0, zu - 34.0, zu + 25.0), (358.0, 381.0, zc - 4.0, zc + 35.0)):
                    _stones([WN.stone(Fw, sa - 1.5, sb + 1.5, ua, ub, zb_, zt_, WALL, r=(2.0,) * 4, rt=1.0), WN.stone(Fw, sa - 3.5, sb + 3.5, ua - 2.0, ub + 2.0, zt_ - 1.0, zt_ + 8.0, STEP, r=(3.5,) * 4, rt=2.5)], 'newel')
        Fn = frame((cx, cy), (0.0, sg * 1.0))
        flight(Fn, -48.0, 48.0, 200.0, 320.0, zl, zc, base=zc - 4.0, name='C1 %s' % ('N' if sg > 0 else 'S'))
    # the prasat (ov5 fix pass, review 5: the six square tiers r 60 -> 18 and two crossed combs read as a thin ziggurat, not Angkor). A
    # Khmer tower: a plinth (r 80, half the C1 top; the DShK at (+112, -110) and the parapet keep it from going wider), a cruciform cella
    # with a porch on each face, a cornice with crowns, five receding octagonal storeys with a crown frieze on three, and a lotus-bud
    # top of four curved octagonal frusta to a point (no finial prop). The quincunx is this tower with C2's four corner towers.
    pb_ = lambda r_, rt_: dict(bev=dict(r=r_, rt=rt_, seg=2)) if WN.ON else {}         # playtest 10: worn arrises on the tower's square parts
    box((cx - 80, cy - 80, zu - 1.0), (cx + 80, cy + 80, zc + 184), side=WALL, top=STEP, name='prasat', **pb_(5.0, 5.0))
    box((cx - 64, cy - 64, zc + 184), (cx + 64, cy + 64, zc + 330), side=WALL, keep=False, **pb_(5.0, 0.0))
    for (hx_, hy_) in ((74.0, 26.0), (26.0, 74.0)):                                    # the four porches (a cruciform plan)
        box((cx - hx_, cy - hy_, zc + 184), (cx + hx_, cy + hy_, zc + 300), side=WALL, top=ROOF, keep=False, **pb_(4.0, 5.0))
    box((cx - 74, cy - 74, zc + 330), (cx + 74, cy + 74, zc + 344), side=WALL, top=ROOF, keep=False, **pb_(5.0, 4.0))
    def octa(r0, r1, z0, z1, top=ROOF):
        a8 = [math.radians(22.5 + 45.0 * i) for i in range(8)]; k8 = 1.0 / math.cos(math.radians(22.5))    # flats on the axes at r
        v = [(cx + r0 * k8 * math.cos(t), cy + r0 * k8 * math.sin(t), z0) for t in a8] + [(cx + max(r1, 0.5) * k8 * math.cos(t), cy + max(r1, 0.5) * k8 * math.sin(t), z1) for t in a8]
        f = [list(range(7, -1, -1)), list(range(8, 16))] + [[i, (i + 1) % 8, 8 + (i + 1) % 8, 8 + i] for i in range(8)]
        _shape(P._finish(v, f, [NODRAW, top] + [WALL] * 8)); STATS['boxes'] += 1
    z_ = zc + 344.0; r_ = 62.0
    for k in range(5):                                                               # storeys: 44 u, 6 % batter, a 6-u cornice
        octa(r_, r_ * 0.94, z_, z_ + 44.0, top=WALL); octa(r_ * 0.98, r_ * 0.98, z_ + 44.0, z_ + 50.0)
        # W3 (Playtest 7: "spire fences float where they don't fit"): the crown_02 friezes (105 / 70 / 47 u long) stood on cornice
        # rings whose faces are 49 / 33 / 22 u long and only 10 / 7 / 5 u deep, so their ends and fronts hung in the air (check_world 11:
        # 4 seen from the back). Fitted to the measured outline instead: no crown fits a face that short at a readable scale (it needs
        # 0.45 x 261 u), so each ring gets lotus-petal antefixes (world mesh, the Khmer prasat's own crest): one on every corner of the
        # octagon and one mid-face where the face is at least 3 petals long, each wholly on the cornice ring.
        w_ = max(4.0, 0.13 * r_)
        _antefix_ring(cx, cy, r_ * 0.98, z_ + 50.0, w_, mid=(0.81 * r_ * 0.98 >= 3.0 * w_))
        z_ += 50.0; r_ *= 0.82
    for (ra_, rb_, h_) in ((r_ * 1.1, r_ * 0.95, 26.0), (r_ * 0.95, r_ * 0.7, 22.0), (r_ * 0.7, r_ * 0.35, 18.0), (r_ * 0.35, 0.0, 16.0)):   # the lotus bud
        octa(ra_, rb_, z_, z_ + h_); z_ += h_
    # the cornice crowns over the cella: W3 mitred: each 2 x 17 u shorter than the 148-u face (they crossed at the corners, each one's end
    # hanging past the other's front), their fronts flush with the face, and a closed corner stone (world mesh) on each corner
    cl = 148.0 - 2.0 * 17.0
    for nn in ((1.0, 0.0), (-1.0, 0.0), (0.0, 1.0), (0.0, -1.0)):
        put('aztec_decotrim_facade_a_crown_02', (0, 13.8, 306.0), (cx + nn[0] * 73.5, cy + nn[1] * 73.5, zc + 344.0), yaw_front('+y', nn), scale=(cl / 261.0, 1.0, 1.0))
    for sx in (-1, 1):
        for sy in (-1, 1):
            x0_, x1_ = sorted((cx + sx * 74.0, cx + sx * 56.0)); y0_, y1_ = sorted((cy + sy * 74.0, cy + sy * 56.0))
            box((x0_, y0_, zc + 344.0), (x1_, y1_, zc + 369.0), side=WALL, top=STEP, keep=False)
            _shape(KH.fbox(KH.Frame(((x0_ + x1_) / 2, (y0_ + y1_) / 2), (1.0, 0.0), (0.0, 1.0)), -9.0, 9.0, -9.0, 9.0, zc + 369.0, zc + 383.0, WALL, top=(8.0, 8.0)))
            STATS['boxes'] += 1
    put('aztec_stelle_01_assembly_01', (38.2, 0, -7.6), (cx - 80.0, cy, zu), yaw_front('-x', (-1.0, 0.0)))     # the false door against the plinth's west face
    # W3 (check_world 11: the stela's open back over the plinth top, seen from the C1 top): the stela (129 u) stands 89 u over the
    # 40-u plinth; a closed stone backing (world mesh) behind it from the plinth top to its crown, 2 u wider each side
    box((cx - 80.0, cy - 70.0, zc + 183.0), (cx - 72.0, cy + 70.0, zu + 121.0), side=WALL, top=STEP, keep=False)
    # (overhaul 6 integration, check_world 11: the stela's crown is open at the top, 1,934 px at 1080p from the C1 terraces above it):
    # a 4-u capstone over the stela and its backing, 1 u proud of the stela's footprint, its underside 2 u into the crown
    box((cx - 117.5, cy - 69.0, zu + 119.0), (cx - 72.0, cy + 69.0, zu + 123.0), side=WALL, top=STEP, keep=False)
    for (dy, nm) in ((-40.0, 'ancient_lighting_candle_cluster_01_lit'), (34.0, 'ancient_lighting_candle_cluster_02_lit'), (0.0, 'ancient_lighting_candle_cluster_01_lit')):
        put(nm, (0, 0, 0), (cx - 128.0 - abs(dy) * 0.1, cy + dy, zu), rng.uniform(0, 360), tag='platform', solid='0')      # (ov5 fix pass: in front of the stela)
    W().sites['waypoints'].append(('temple C1 top', cx - 120.0, cy + 100.0, zu))
    notes.append('C1: ledge zc+80 (+-200), top zc+144 (+-160), Khmer prasat (plinth r 80, 5 octagonal storeys, lotus bud) to zc+%.0f' % (z_ - zc))
    return zu


# ---------------------------------------------------------------- approaches: causeway, cruciform stair, processional flights, ghat, libraries
def rails(x0, x1, yc, zd, out_sign, rng, head=False):
    """a naga balustrade along x from x0 to x1 at yc on a deck at zd: trim_03 rail modules (256/128/64) on paired pilaster_05 posts (55 u),
    the flat back of the rail toward out_sign (outside), a corner_face_02 hood at the west end looking out along the rail"""
    n_out = (0.0, out_sign); n_in = (0.0, -out_sign)
    x = x0; posts = [x0]
    for L_ in (256.0, 128.0, 64.0):
        while x1 - x >= L_:
            nm = 'aztec_wall_02_trim_03_%d' % int(L_)
            yaw = yaw_front('+y', n_in)
            c_, s_ = rot(yaw); ax = (c_, s_)                                   # model +x along the world direction ax
            sgn = 1.0 if ax[0] > 0 else -1.0
            start = x + 0.6 if sgn > 0 else x + L_ + 0.4                            # the module runs -0.6 .. L + 0.4: it fills x .. x + L + 1
            put(nm, (0.0, -13.2, 0.0), (start, yc, zd + 28.5), yaw)
            x += L_ + 1.5; posts.append(x - 0.75)                                  # a 0.5-u joint under the post (check_world 3)
    for px in posts:
        for nn in (n_out, n_in):
            # overhaul 6 W1: the two posts' open backs 1 u apart left a slit through which each showed the other's open inside from
            # along the rail; their backs now pass 1 u into each other (check_world OK_PAIR pilaster_05 + pilaster_05)
            put('aztec_wall_02_pilaster_05', (0.0, 3.0, 1.6), (px, yc - nn[1] * 1.0, zd + 28.5), yaw_front('-y', nn))
    if head: put('aztec_sculpture_corner_face_02', (-14.0, 0.0, -49.6), (x0 + 30.0, yc, zd), yaw_front('+x', (-1.0, 0.0)), scale=0.62)
    return len(posts)


def lion_for(yaw, ox, oy):
    """out/scratch_ov5/stonelion/README.md: the pair puts its raised paw toward the stair; a lion standing on its own left of the axis is
    the mirrored guardian_statue_l"""
    a = math.radians(yaw)
    return 'guardian_statue_l' if (ox * -math.sin(a) + oy * math.cos(a)) > 0 else 'guardian_statue'


LION_FAN = (-8.0, -4.0, 0.0, 4.0, 8.0)      # overhaul 6 W4.2: the clear-view rays, degrees off the lion's facing


def _view_tris():
    """the visible world meshes placed so far (mv_places.World.view_solids), concatenated once per lion pass"""
    Wd = W(); vs = getattr(Wd, 'view_solids', None) or Wd.solids
    key = (id(vs), len(vs))
    if STATS.get('_vt_key') != key:
        STATS['_vt'] = np.concatenate(vs) if vs else np.zeros((0, 3, 3)); STATS['_vt_key'] = key
        T_ = STATS['_vt']; STATS['_vt_lo'] = T_.min(1) if len(T_) else np.zeros((0, 3)); STATS['_vt_hi'] = T_.max(1) if len(T_) else np.zeros((0, 3))
    return STATS['_vt'], STATS['_vt_lo'], STATS['_vt_hi']


def lion_view(x, y, z, face, dist=None):
    """overhaul 6 W4.2 (Playtest 7: "four between the temple and the bridge stare into a wall"): the distance each LION_FAN ray from the
    lion's head (z + 72, 50 u out) runs before it meets a world mesh, the ground or a solid prop placed so far (to dist, 512 u: the
    same rays as check_world 14, mv_placecheck.lion_rays). -> (clear: every ray ran the whole way, the shortest run, what stopped it)"""
    import mv_support as MSU
    dist = dist or PCK.LION_VIEW
    T_, lo_, hi_ = _view_tris(); worst = dist; why = ''
    for da in LION_FAN:
        a = math.radians(face + da); d = (math.cos(a), math.sin(a))
        x1, y1 = x + d[0] * dist, y + d[1] * dist
        p0 = np.array([x + d[0] * 50.0, y + d[1] * 50.0, z + 72.0]); p1 = np.array([x1, y1, max(gz(x1, y1) + 40.0, z + 72.0 - dist * 0.25)])
        ts = np.linspace(0.0, 1.0, 65); Pp = p0[None] + (p1 - p0)[None] * ts[:, None]
        run = 1.0
        g_ = H(Pp[:, 0], Pp[:, 1]); under = np.nonzero(g_ > Pp[:, 2] - 4.0)[0]
        if len(under): run = float(ts[under[0]]); why = 'ground'
        if len(T_):
            bl = np.minimum(p0, p1) - 2.0; bh = np.maximum(p0, p1) + 2.0
            sel = np.nonzero((lo_ <= bh).all(1) & (hi_ >= bl).all(1))[0]
            if len(sel):
                h_ = MSU.seg_hits(Pp[:-1], Pp[1:], T_[sel]); k_ = np.nonzero(h_)[0]
                if len(k_) and ts[k_[0]] < run: run = float(ts[k_[0]]); why = 'world mesh'
        for k_, q in enumerate(Pp[::4]):                                   # solid props (huts, rocks, kit pieces) placed so far
            f_ = dict(c=(float(q[0]), float(q[1])), h=(6.0, 6.0), a=0.0, z=(float(q[2]) - 6.0, float(q[2]) + 6.0), model='probe')
            hit = W().hit_soft(f_, soft=('keepout/', 'wall/', 'world/'), ignore=('foliage', 'fern', 'banyan', 'palm', 'grass', 'guardian_statue'))
            if hit is not None and ts[k_ * 4] < run: run = float(ts[k_ * 4]); why = hit.get('model', '?').split('/')[-1][:-5]; break
        worst = min(worst, 50.0 + run * (dist - 50.0))
    return worst >= dist - 1.0, worst, why


def lion_pair(ax, ay, face, lat, z=None, match=None, site=''):
    """two lions either side of an axis point (ax, ay), looking along `face` (degrees), lat u out each side. Each stands on a stone base
    slab (world mesh) fitted to the ground under its 92 x 66 pedestal, so it never floats on a slope; on a deck (z) it stands on it.
    match (ov5 fix pass, the causeway pair): both plinths share one top, `match` u over the HIGHER ground of the two, with a stepped
    base 12 u wider and 16 u lower (the pair beside the causeway stood 19 u apart in height and sank behind its rail).
    Overhaul 6 W4.2: a pair is placed whole or not at all, and only where each lion has LION_VIEW (512 u) of clear view in front
    (lion_view); a view corridor (keepout/lion_view) then keeps later trees, cover and kit out of it. Bases are built only for a placed
    pair (a lion that did not fit used to leave its base behind)."""
    f = (math.cos(math.radians(face)), math.sin(math.radians(face))); l_ = (-f[1], f[0])
    zm = None
    if match is not None:
        zm = max(grect(ax + l_[0] * sg * lat - 56, ay + l_[1] * sg * lat - 56, ax + l_[0] * sg * lat + 56, ay + l_[1] * sg * lat + 56, 12.0)[1]
                 for sg in (-1, 1)) + match
    plan = []
    for sg in (-1, 1):
        x, y = ax + l_[0] * sg * lat, ay + l_[1] * sg * lat
        nm = lion_for(face, l_[0] * sg, l_[1] * sg)
        if z is None:
            g0, g1 = grect(x - 56, y - 56, x + 56, y + 56, 12.0)
            zz = g1 + 4.0 if zm is None else zm
        else: g0 = g1 = zz = z
        ok_, run, why = lion_view(x, y, zz, face)
        fp = W().PL.footprint(S.mv(nm), x, y, zz, face, (1.0, 1.0, 1.0), 1.0); h_ = W().PL.hits(fp)
        plan.append((x, y, nm, g0, zz, ok_, run, why, h_))
    bad = [p for p in plan if not p[5] or p[8] is not None]
    if bad:
        for p in bad:
            STATS.setdefault('lion_skips', []).append('%s (%.0f, %.0f): %s' % (site, p[0], p[1], ('view %.0f u (%s)' % (p[6], p[7])) if not p[5] else
                                                                               'taken by ' + p[8]['model'].split('/')[-1][:-5]))
        return 0
    n = 0
    for (x, y, nm, g0, zz, *_r) in plan:
        if z is None:
            hx_, hy_ = (54.0, 40.0) if abs(f[0]) > 0.5 else (40.0, 54.0)
            box((x - hx_, y - hy_, g0 - 16.0), (x + hx_, y + hy_, zz), side=STEP, bottom=NODRAW, name='lionbase')
            if zm is not None and zz - 16.0 > g0 - 16.0:
                box((x - hx_ - 12.0, y - hy_ - 12.0, g0 - 16.0), (x + hx_ + 12.0, y + hy_ + 12.0, zz - 16.0), side=STEP, bottom=NODRAW, name='lionbase')
        if W().prop(nm, x, y, zz, face, tag='platform', check=True, pad=1.0, _quiet=True) is not None: n += 1
        # the view corridor: nothing tall placed later between the lion and LION_VIEW (low plants pass under its floor)
        c_ = (x + f[0] * (60.0 + PCK.LION_VIEW) / 2, y + f[1] * (60.0 + PCK.LION_VIEW) / 2)
        W().PL.add(dict(c=c_, h=((PCK.LION_VIEW - 60.0) / 2, 56.0), a=math.radians(face), z=(zz + 40.0, zz + 220.0), model='keepout/lion_view.vmdl'))
        # W4 fix pass (review W4-R6): plants placed BEFORE the pair are dropped from the same corridor (mv_places.World.sweep_stone)
        if not hasattr(W(), 'lion_views'): W().lion_views = []
        W().lion_views.append((c_[0], c_[1], (PCK.LION_VIEW - 60.0) / 2, 56.0, math.radians(face), zz + 40.0, zz + 220.0))
    STATS.setdefault('lion_sites', []).append('%s %d' % (site, n))
    return n


def gate_lions():
    """overhaul 6 W4.2: a guardian pair before the B court land gates that a road reaches from outside (north to the village, south to
    the crash site; west to the paddies left out, see below), on the approach, their bases flush with the gopura's footing, either side of the road. The
    east gate opens onto the causeway (the temple's west gopura 250 u on): no pair there"""
    n = 0
    for nm_, (gx, gy), side, kind in L.court_gates():
        # (W4 pass 1: the west pair's view corridor pushed the W2 cover off the paddy road in front of the west gate: check_play 13
        # paddies 4.2 % of cells over 256 u, FAIL. The paddies need that cover more than the gate needs guardians: no pair there)
        if kind != 'land' or side in ('e', 'w'): continue
        out = {'n': (0.0, 1.0), 's': (0.0, -1.0), 'w': (-1.0, 0.0), 'e': (1.0, 0.0)}[side]
        D = L.B_COURT_T / 2 + 64.0                                     # mv_khmer.gopura: half depth across the wall; footing D + 16
        s_ = D + 16.0 + 55.0
        face = math.degrees(math.atan2(out[1], out[0]))
        n += lion_pair(gx + out[0] * s_, gy + out[1] * s_, face, L.GATE_HW + 84.0, site=nm_)
    return n


def approaches(c, zc, gates, tops, rng, notes):
    cx, cy = c
    x0, x1, y1 = C3['x0'], C3['x1'], C3['y1']
    nl = 0
    # ---- west: the causeway's end. The deck, its rails and naga heads are track W's (layout.CAUSEWAY, mv_khmer.causeway: it runs on into
    # the gopura passage, under this passage's flight, which starts at the deck's height); here the lion pair on the ground either side
    # of it at the gopura's outer face, clear of its rails (+-114) and deck edge (+-128)
    zo, zi = gates['w'][0][0.0]
    xg = x0 - 110.0
    # (check_play 1, scratch generates 1 and 3: a 24-u slot between a lion base and the deck's side, then a 16-u slot between the base's
    # east face and the gopura face beside the side passages, were stuck pockets (generate 4: a low filler left the slot over it). The
    # bases stand 10 u off the deck side, and a 72-u buttress closes the slot between lion and gopura wherever it is not the passage's
    # own foot (track W's court keeps the lions from moving west)
    # overhaul 6 W4.2 (Playtest 7): the pair here, either side of the causeway at the gopura's outer face, looked west 74 u into the B
    # court's east gopura, and the pair at the cruciform stair's foot (below) 72 u into this gopura's inner face: both removed, with
    # the buttress that closed the slot between this pair's bases and the gopura. Lions stand only where lion_view finds 512 u clear
    # ---- the cruciform stair from the triple gopura's inner threshold up to the C2 west gopura. It spans both axes (the C3 gate at
    # y 900, the C2 gate at y 1000); a 40-u landing at its head runs on to the C2 wall face (no slot between them)
    xin = x0 + 110.0; xw = cx - C2['hx']; xc2 = xw - 80.0
    gl_, _ = grect(xc2, 816.0, xw, 1160.0)
    box((xc2, 816.0, gl_ - 32.0), (xw - 40.0, 1160.0, zc), side=WALL, top=PAVER, bottom=NODRAW, name='cruciform')
    if ZF10:
        # gen 10 (Z4): the two boxes beside the threshold lay inside the gopura's outer piers (s +-66 .. 160, D - Tw .. D + 40) but for
        # a 24-u strip in front of the stepped pier (cy - 184 .. cy - 160): their faces in the piers' planes were moved 0.75 u out by
        # World.unfight and their paver tops then overlapped the landing's (the 0.8-u strip at x 2019, 88 u2). The strip as its own box
        # (to the stepped pier's face, D + 10), the rest 1 u inside the piers' faces (buried, nothing coplanar)
        box((xw - 40.0, cy - 184.0, gl_ - 32.0), (xw - 10.0, cy - 160.0, zc), side=WALL, top=PAVER, bottom=NODRAW, name='cruciform')
        for (ya, yb) in ((cy - 160.0 + 1.0, cy - 66.0 - 1.0), (cy + 66.0 + 1.0, cy + 160.0 - 1.0)):
            box((xw - 39.0, ya, gl_ - 32.0), (xw - 1.0, yb, zc), side=WALL, top=PAVER, bottom=NODRAW, name='cruciform')
    else:
        for (ya, yb) in ((816.0, 934.0), (1066.0, 1160.0)):                     # beside the C2 gopura's threshold (mv_temple.c2)
            box((xw - 40.0, ya, gl_ - 32.0), (xw, yb, zc), side=WALL, top=PAVER, bottom=NODRAW, name='cruciform')
    W().surface(xc2, 816.0, xw, 1160.0, zc)
    if APRONS:                                          # playtest 9: the landing's bare 28-41 u edges beside the stair get steps round them
        # north side and the west face north of the stair's coping, one L; the south side against the coping
        _apron(frame((xc2, 1160.0), (0.0, 1.0)), -(xw - 2.0 - xc2), 0.0, 0.0, zc, name='cruciform_step', grow=(0.0, 1.0))
        _apron(frame((xc2, 1160.0), (-1.0, 0.0)), 0.0, 1160.0 - 1069.0, 0.0, zc, name='cruciform_step')
        _apron(frame((xc2, 816.0), (0.0, -1.0)), 0.5, xw - 2.0 - xc2, 0.0, zc, name='cruciform_step')
    nst = flight(frame((xc2, 0.0), (-1.0, 0.0)), -1066.0, -816.0, 0.0, xc2 - xin - 2.0, zc, zi, name='cruciform W')
    stair_copings(frame((xc2, 0.0), (-1.0, 0.0)), -1066.0, -816.0, 0.0, xc2 - xin - 2.0, zc, zi, min(zi, grect(xin, 800.0, xc2, 1082.0)[0]) - 16.0)
    # ---- north and east: processional flights from the C3 gopuras' inner thresholds to the C2 gopuras' outer thresholds
    zo_n, zi_n = gates['n'][0][0.0]
    Fn_ = frame((cx, cy + C2['hy'] + 40.0), (0.0, 1.0)); un_ = (y1 - 110.0) - (cy + C2['hy'] + 40.0) - 2.0
    flight(Fn_, -66.0, 66.0, 0.0, un_, zc, zi_n, name='processional N')
    stair_copings(Fn_, -66.0, 66.0, 0.0, un_, zc, zi_n, min(zi_n, grect(cx - 82.0, cy + C2['hy'] + 40.0, cx + 82.0, y1 - 110.0)[0]) - 16.0)
    zo_e, zi_e = gates['e'][0][0.0]
    Fe_ = frame((cx + C2['hx'] + 40.0, cy), (1.0, 0.0)); ue_ = (x1 - 110.0) - (cx + C2['hx'] + 40.0) - 2.0
    flight(Fe_, -66.0, 66.0, 0.0, ue_, zc, zi_e, name='processional E')
    stair_copings(Fe_, -66.0, 66.0, 0.0, ue_, zc, zi_e, min(zi_e, grect(cx + C2['hx'] + 40.0, cy - 82.0, x1 - 110.0, cy + 82.0)[0]) - 16.0)
    nl += lion_pair(2600.0, y1 + 110.0 + 70.0, 90.0, 150.0, site='C3 north gate')
    nl += lion_pair(x1 + 110.0 + 70.0, 1000.0, 0.0, 150.0, site='C3 east gate')
    nl += gate_lions()                                                       # overhaul 6 W4.2: the B court's land gates
    # (no pair at the C1 west stair's foot: the west strip of the inner court (182 u between the colonnade and the C1 ledge) holds the
    # flag, its kit crate and the aid post; scratch generate 1: the lions there took the crate's and the aid prompt's room)
    # ---- south: the ghat. The bank under the C2 south wall drops from about 150 to the water in 80 u, so the landing outside the south
    # gopura runs out over the river as a jetty (footings to under the bed) and one flight goes west from its south part down to the water
    ys = cy - C2['hy']; yl = ys - 232.0; xa, xb = cx - 140.0, cx + 66.0
    zfb = L.WATER_Z - L.CHANNEL_D - 32.0
    box((xa, yl, zfb), (xb, ys - 40.0, zc), side=WALL, top=PAVER, bottom=NODRAW, name='ghat')
    if ZF10:                                         # gen 10 (Z4): this box lies inside the south gopura's west pier (x cx - 160 .. cx - 66,
        # y ys - 40 .. ys + Tw); its faces in the pier's planes were moved 0.75 u out by World.unfight and its paver top then overlapped
        # the jetty's and the threshold's (56 + 47 u2 at y 480). 1 u inside the pier's faces: buried, nothing coplanar
        box((xa, ys - 39.0, zfb), (cx - 67.0, ys, zc), side=WALL, top=PAVER, bottom=NODRAW, name='ghat')
    else:
        box((xa, ys - 40.0, zfb), (cx - 66.0, ys, zc), side=WALL, top=PAVER, bottom=NODRAW, name='ghat')
    W().surface(xa, yl, xb, ys, zc)
    if WN.ON:                                           # playtest 10: the jetty's river and east edges in worn stones
        Kj = KH.Frame((0.0, 0.0), (1.0, 0.0), (0.0, 1.0))
        _stones(WN.slabs(Kj, xa, xb, yl, yl + 24.0, zc + 0.4, 18.0, STEP, 'ghat s', ln=64.0, wd=60.0, out=1.5, lift=0.4, r=7.0, rt=3.5, free=(False, True, True, False)) +
                WN.slabs(Kj, xb - 24.0, xb, yl + 24.0, ys - 42.0, zc + 0.4, 18.0, STEP, 'ghat e', ln=64.0, wd=60.0, out=1.5, lift=0.4, r=7.0, rt=3.5, free=(False, True, False, False)), 'caps')
    # playtest 9 (skink52: "the stairway south of ruins for CT to get into has had the hole patched but it's pretty obvious"): the patch was
    # the glacis, a smooth slab beside a 96-u flight. The flight itself is now as wide as the landing, from the river edge to the C2 wall:
    # one flight, its north side running into the bank. Its foot goes down to the river bed (it ended in a 25-u riser at the ford's edge).
    # MV_GHAT_WIDE=0: the narrow flight and the glacis
    zfoot = L.WATER_Z + (6.0 if not GHAT_WIDE else -10.0); s_run = math.ceil((zc - zfoot) / RISE) * TREAD
    yf0, yf1 = yl, yl + 96.0
    Fg = frame((xa, (yf0 + yf1) / 2), (1.0, 0.0))
    flight(Fg, -48.0, ys + 4.0 - (yf0 + yf1) / 2 if GHAT_WIDE else 48.0, 0.0, -s_run, zc, zfoot, base=zfb, name='ghat flight', gmoss=0.3 if GHAT_WIDE else None)
    # (the glacis' foot at the flight's first tread, on the nosing line, not at zfoot: a lower foot would stand proud of the flight's
    # first riser. Either foot gives the same walk route from the ford: see GLACIS)
    if GHAT_WIDE:                                       # the placer footprint the glacis had: nothing grows out of the wide part
        W().PL.add(dict(c=(xa - s_run / 2.0, (yf1 + ys + 4.0) / 2.0), h=(s_run / 2.0, (ys + 4.0 - yf1) / 2.0), a=0.0, z=(zfb, zc), model='world/temple_ghat_flight.vmdl'))
    elif GLACIS: glacis(Fg, 48.0, ys + 4.0 - (yf0 + yf1) / 2, 0.0, -s_run, zc, glacis_foot(zc, zfoot), zfb, name='ghat glacis')
    # overhaul 6 W1 fix pass: pilaster_05 is 54 u wide (model x -26.5 .. 27) with an open bottom, so the end posts of a rail run from
    # xa + 1 to xb - 1 hung 25 u and 16 u out past the jetty's ends: their open undersides showed from the river and the ghat flight
    # (check_world 11, 4 posts; moving the line 18 u inward across the deck, the first try, did not touch this and is undone). One 128 rail
    # module centred on the jetty: posts at xm -+ 64.75, their outer faces 38 u inside its ends
    xm = (xa + xb) / 2.0
    rails(xm - 64.75, xm + 64.75, yl + 34.0, zc, -1, rng)                      # the river edge of the jetty, posts 12 u in from it (check_play 6)
    notes.append('approaches: west passage outer threshold z %.0f at x %d (the causeway deck is track W\'s), cruciform stair %d risers (z %.0f -> %.0f), '
                 'ghat flight %.0f u (z %.0f -> %.0f), %d lions' % (zo, xg, nst, zi, zc, s_run, zc, zfoot, nl))
    return nl


def library(x, y, door_n, rng):
    """a walk-in library (world mesh) on a plinth: 150 x 200, walls 20, roof slab + stepped roof, the door (80 x 120) toward door_n"""
    hx_, hy_ = 75.0, 100.0
    F = frame((x, y), door_n); dh = hy_                                         # s across the door (+-hx_), u toward it (+-dh)
    a_, b_ = F(-hx_ - 16, -dh - 16), F(hx_ + 16, dh + 16)
    lo_, hi_ = (min(a_[0], b_[0]), min(a_[1], b_[1])), (max(a_[0], b_[0]), max(a_[1], b_[1]))
    g0, g1 = grect(lo_[0], lo_[1], hi_[0], hi_[1])
    zf = g1 + 18.0
    box((lo_[0], lo_[1], g0 - 32.0), (hi_[0], hi_[1], zf), side=WALL, top=PAVER, bottom=NODRAW, name='library', **(dict(bev=dict(r=5.0, rt=3.0)) if WN.ON else {}))      # (playtest 10) worn
    W().surface(lo_[0], lo_[1], hi_[0], hi_[1], zf)
    zt = zf + 170.0
    lbox(F, -hx_, hx_, -dh, -dh + 20.0, zf, zt, side=WALL, name='library', bld=True)
    for sg in (-1, 1): lbox(F, sg * hx_, sg * (hx_ - 20.0), -dh + 20.0, dh - 20.0, zf, zt, side=WALL, name='library', bld=True)
    for (p_, q_) in ((-hx_, -40.0), (40.0, hx_)): lbox(F, p_, q_, dh - 20.0, dh, zf, zt, side=WALL, name='library', bld=True, **(dict(bev=dict(r=4.0, rt=0.0)) if WN.ON else {}))
    lbox(F, -40.0, 40.0, dh - 20.0, dh, zf + 120.0, zt, side=WALL, keep=False)
    slab_roof(F, -hx_ - 10, hx_ + 10, -dh - 10, dh + 10, zt, zt + 22.0, side=WALL, top=ROOF, keep=False, name='library_roof', **(dict(ln=58.0, wd=90.0, out=0.0, lift=1.2, r=8.0, rt=4.5) if WN.ON else {}))
    lbox(F, -hx_ + 14, hx_ - 14, -dh + 14, dh - 14, zt + 22.0, zt + 70.0, side=WALL, top=ROOF, keep=False, **(dict(bev=dict(r=7.0, rt=8.0, seg=2, cseg=2)) if WN.ON else {}))
    # W3 (check_world 11: the frame stood 258 u over a 170-u wall and 54 u deep into the room, its open back seen from inside and over
    # the roof): z 0.6 (172 u: up to the roof slab), y 0.35 (19 u: inside the 20-u wall)
    # (E2c: the Khmer lintel door instead, its face 2.5 u into the wall, the lintel under the slab's overhang: see KD2)
    if KH.KHMER_LINTEL:
        _frame_reserve((*F(0.0, dh), zf), yaw_front('+y', door_n), (0.5, 0.35, 0.6), 'library_%d_%d' % (int(x), int(y)))
        _khmer_door2(F(0.0, dh - (3.5 if ZF10 else 2.5)), door_n, 40.0, zf + 120.0, zt, 'library', 'library_%d_%d' % (int(x), int(y)), floor=zf)
    else: put('aztec_decotrim_facade_a_doorframe_01', (0, 0, 0), (*F(0.0, dh), zf), yaw_front('+y', door_n), scale=(0.5, 0.35, 0.6))
    run_ = 0.0                                                                  # out until the 34-deg line meets the ground
    for k in range(1, 40):
        run_ = TREAD * k
        if zf - run_ * RISE / TREAD <= max(gz(*F(s, dh + 16.0 + run_)) for s in (-48.0, 0.0, 48.0)) + 2.0: break
    if run_ > TREAD:
        flight(F, -48.0, 48.0, dh + 16.0, dh + 16.0 + run_, zf, zf - run_ * RISE / TREAD, name='library step')
    put('aztec_stelle_01_assembly_01', (38.2, 0, -7.6), (*F(0.0, -dh + 20.0), zf), yaw_front('-x', door_n), scale=0.8)
    put('ancient_lighting_candle_cluster_02_lit', (0, 0, 0), (*F(14.0, -dh + 50.0), zf), rng.uniform(0, 360), tag='platform', solid='0')
    W().sites.setdefault('interiors', []).append((round(x, 1), round(y, 1), 110.0))
    W().sites['waypoints'].append(('temple library', x, y, zf))


# ---------------------------------------------------------------- dressing
def relief_spot(x0, y0, zc, turns, scales=(1.0, 0.85, 0.75, 0.68, 0.64, 0.6, 0.56, 0.52), reach=160.0, step=8.0, clear=4.0):
    """(overhaul 7 round 3) a floor relief; turns: [(yaw, half extent x, half extent y in world axes)] in order of preference ->
    (x, y, scale, yaw) of the largest scale and, at it, the first turn and the nearest spot to (x0, y0) within reach where no solid world mesh or clip made so far (W.solids) reaches into the box of its extents
    + clear from zc + 1 to zc + 60 (the separating-axis test of W.hull_hits); None when nothing fits"""
    R = reach + max(max(t_[1], t_[2]) for t_ in turns) + clear + 1.0; z0, z1 = zc + 1.0, zc + 60.0
    parts = []
    for T_ in W().solids:
        T_ = np.asarray(T_, float).reshape(-1, 3, 3)
        if not len(T_): continue
        mn = T_.min(1); mx = T_.max(1)
        k = (mx[:, 0] >= x0 - R) & (mn[:, 0] <= x0 + R) & (mx[:, 1] >= y0 - R) & (mn[:, 1] <= y0 + R) & (mx[:, 2] >= z0) & (mn[:, 2] <= z1)
        if k.any(): parts.append(T_[k])
    T = np.concatenate(parts) if parts else np.zeros((0, 3, 3))
    mn = T.min(1) if len(T) else np.zeros((0, 3)); mx = T.max(1) if len(T) else np.zeros((0, 3))
    offs = sorted(((i * step, j * step) for i in range(-int(reach / step), int(reach / step) + 1) for j in range(-int(reach / step), int(reach / step) + 1)
                   if math.hypot(i, j) * step <= reach), key=lambda q: q[0] * q[0] + q[1] * q[1])
    for s_ in scales:
        for (yaw, hx, hy) in turns:
            ax, ay = hx * s_ + clear, hy * s_ + clear
            for (dx, dy) in offs:
                x, y = x0 + dx, y0 + dy
                lo = np.array([x - ax, y - ay, z0]); hi = np.array([x + ax, y + ay, z1])
                c = np.nonzero((mx >= lo).all(1) & (mn <= hi).all(1))[0]
                if not len(c) or not MP.tri_box(T[c], lo, hi).any(): return (x, y, s_, yaw)
    return None


def dressing(c, zc, rng, notes):
    cx, cy = c
    n = 0
    # carved floors and paver patches in the inner court (no collision issue: 4-6 u reliefs on the floor)
    # (overhaul 6 final fix, check_world 11: the relief's carved grooves showed their single-sided walls from the C2 stair, 1,158 px at
    # 1080p) 2.6 u into the floor, not 0.8: the grooves' lower walls go under the paving; 4.9 u stays proud (34.7 % buried: check_play 6's limit is 35 %)
    # overhaul 7 round 3 (gen 5, check_play 6: both reliefs "48 % buried"): they never fitted the court. The 256-u reliefs at (+290,
    # +-250) reached under the inner colonnade (pillars at +396 / +-336 from the centre: 4 plinths on siteb, 2 on sitea) and siteb's
    # corner under C1's north-east flank; overhaul 6's pillars were plain shafts, whose 360-u tops check_play's ground test skips, the
    # round-1 bevelled plinths (13 u) read as ground over the relief. Each relief now takes the largest scale (x, y; the 4.9-u relief
    # height stays) and the nearest spot to its old one where nothing solid stands on it (W.solids from zc + 1, 4 u clear; sitea may turn 90 deg to fit), or is
    # left out. MV_RELIEF_FIT=0: the old spots
    rel = []
    for (nm_, mp_, dx_, dy_, dz_, turns_) in (('aztec_sculpture_floor_relief_siteb_01', (0, 0, -1.3), 290.0, 250.0, -2.6, [(0.0, 128.0, 128.0)]),
                                              ('aztec_sculpture_floor_relief_sitea_01', (0, 0, -1.8), 290.0, -250.0, -1.0, [(90.0, 145.9, 113.8), (0.0, 113.8, 145.9)])):
        spot = relief_spot(cx + dx_, cy + dy_, zc, turns_) if os.environ.get('MV_RELIEF_FIT', '1') != '0' else (cx + dx_, cy + dy_, 1.0, turns_[0][0])
        if spot is None: notes.append('court relief %s: no clear spot, left out' % nm_[-8:-3]); continue
        x_, y_, s_, yaw_ = spot
        hx_, hy_ = next((t_[1], t_[2]) for t_ in turns_ if t_[0] == yaw_)
        # round 4 (gen 7a check_world 11: both reliefs, x 0.60 / 0.68 in x, y but 1.0 in z, showed their carved border's open
        # undersides from the court, 279 / 308 px at 1080p): the scale is uniform and the sink scales with it, so the relief is the
        # overhaul 6 one shrunk whole, set as deep in proportion (check_play 6's buried share is the same 34.9 % / 12.5 %). Checked on
        # gen 7a with mv_open_edges.placement (all candidates, check_world's eye draws): 130 -> 128 instances, both reliefs clear, no
        # other change. MV_RELIEF_UNIFORM=0: z 1.0, dz as is
        uni_ = os.environ.get('MV_RELIEF_UNIFORM', '1') != '0'
        put(nm_, mp_, (x_, y_, zc + dz_ * (s_ if uni_ else 1.0)), yaw_, scale=1.0 if s_ == 1.0 else ((s_, s_, s_) if uni_ else (s_, s_, 1.0)), tag='platform')
        rel.append((x_, y_, hx_ * s_, hy_ * s_))
        if s_ != 1.0 or abs(x_ - cx - dx_) + abs(y_ - cy - dy_) > 0.5 or yaw_ != turns_[0][0]:
            # the old footprint stays reserved (hard, as the relief's own was): the court's fallen courses (cover, check=True) and
            # anything else placed after see the same obstacles as before, so the cover does not change
            f_ = W().PL.footprint(K[nm_], cx + dx_, cy + dy_, zc + dz_ - mp_[2], turns_[0][0], (1.0, 1.0, 1.0))
            f_['model'] = 'reserve/court_relief_old.vmdl'; W().PL.add(f_)
            notes.append('court relief %s at (%+.0f, %+.0f) x %.2f yaw %.0f (was (%+.0f, %+.0f) x 1 yaw %.0f)' % (nm_[-8:-3], x_ - cx, y_ - cy, s_, yaw_, dx_, dy_, turns_[0][0]))
    for k in range(16):
        x, y = cx + rng.uniform(-400, 400), cy + rng.uniform(-340, 340)
        if abs(x - cx) < 230 and abs(y - cy) < 230: continue
        if math.hypot(x - L.TEMPLE_FLAG[0], y - L.TEMPLE_FLAG[1]) < 70: continue
        if abs(x - (cx - 300.0)) < 120 and abs(y - (cy + 190.0)) < 150: continue        # the aid post (build(): its reserved spot)
        if any(abs(x - rx) < rhx + 60.0 and abs(y - ry) < rhy + 60.0 for (rx, ry, rhx, rhy) in rel):
            rng.uniform(0, 360); continue           # (round 3) not on a relief (its yaw drawn as before: the later dressing keeps its draws)
        put('hr_aztec_ground_paver_01_cluster_0%d' % (1 + k % 3), (0, 0, 1.2), (x, y, zc + 0.6), rng.uniform(0, 360), tag='platform', solid='0'); n += 1
    # fallen courses and blocks in the court corners and along the gallery (cover, low)
    for (dx, dy) in ((330, 300), (330, -110), (120, -300), (-90, 300), (370, 0)):        # (the NW strip is the aid post's)
        for j in range(3):
            nm = ('aztec_stairs_02_rock_09', 'aztec_stairs_02_rock_05', 'aztec_stairs_02_rock_01')[j]
            if put(nm, (0, 0, 0), (cx + dx + rng.uniform(-30, 30), cy + dy + rng.uniform(-30, 30), zc + 5.0), rng.uniform(0, 360), tag='platform', check=True) is not None: n += 1
    # ferns and roots in the C3 courts (jungle: the trees come with jungle(), kept off the walls' crowns by W.bld)
    for k in range(60):
        x, y = rng.uniform(C3['x0'] + 60, C3['x1'] - 60), rng.uniform(cy - 450, C3['y1'] - 60)
        if abs(x - cx) < C2['hx'] + 50 and abs(y - cy) < C2['hy'] + 50: continue
        if gz(x, y) < L.WATER_Z + 12.0 or not W().free(x, y, 16.0): continue
        W().prop(None, x, y, gz(x, y) - 1.0, rng.uniform(0, 360), stock=S.FERNS[rng.randint(len(S.FERNS))], solid='0', reg=False, scale=rng.uniform(1.0, 1.6)); n += 1
    for (x, y) in ((C3['x0'] + 200, 1750.0), (3200.0, 1750.0), (2150.0, 1700.0), (3300.0, 700.0)):
        m = S.BANYAN_M[rng.randint(3)]
        if W().prop(None, x, y, gz(x, y) - 6.0, rng.uniform(0, 360), stock=m, trunk=S.TRUNK[m], check=True, pad=20.0, _quiet=True) is not None:
            W().prop(None, x, y, gz(x, y) + 4.0, rng.uniform(0, 360), stock=S.ROOTS[0], solid='0', reg=False, tag='roots'); n += 1
    # lianas over the C2 outer wall from its coping (top zc + 212, 4 u proud of the face), clear of the windows, gopuras and the bays
    # (in the side frames the free stretches are 160-226 off the axis on N / S and 254-306 on E / W: windows, gopuras, bays, corner towers)
    # W3: the C2 windows' frames are now x1.4 (78 u wide): the drapes go between the two windows of the N / S faces (290-340 off the
    # axis, 40-46 wide); the E / W faces have no free stretch left between gopura piers, windows and corner towers, so their three
    # drapes are dropped (their rng draws are kept: the dressing after them is unchanged)
    for (dx, dy, nn) in ((315.0, C2['hy'], (0.0, 1.0)), (315.0, -C2['hy'], (0.0, -1.0)), (-315.0, -C2['hy'], (0.0, -1.0)), (C2['hx'], 280.0, (1.0, 0.0)),
                         (C2['hx'], -280.0, (1.0, 0.0)), (-C2['hx'], -280.0, (-1.0, 0.0))):
        w_, h_ = rng.uniform(44.0, 56.0), rng.uniform(110.0, 170.0)
        if nn[0]: continue
        drape(cx + dx + nn[0] * 4.5, cy + dy + nn[1] * 4.5, zc + C2['H'] + 12.0, yaw_front('+y', nn), min(w_, 46.0) - 4.0, h_); n += 1
    notes.append('dressing: %d pieces (pavers, fallen blocks, ferns, banyans, root drapes)' % n)


# ---------------------------------------------------------------- build
def build():
    """temple D. Called from mv_places.temple()"""
    rng = np.random.RandomState(4114)
    c = L.TEMPLE; z0 = gz(*c)
    _, gmax = grect(c[0] - 430, c[1] - 370, c[0] + 430, c[1] + 370, 32.0)
    zc = L.temple_court_z()                                                    # = the flag's z (layout.flag_z)
    if zc < gmax + 8.0: raise RuntimeError('temple D: the court floor %.0f is under the ground in the court (%.0f + 8)' % (zc, gmax))
    notes = ['court floor zc %.1f (knoll top %.1f, highest ground in the court %.1f)' % (zc, z0, gmax)]
    gates, tops = c3(rng, notes)
    c2(c, zc, rng, notes)
    zu = c1(c, zc, rng, notes)
    nl = approaches(c, zc, gates, tops, rng, notes)
    library(1915.0, 1450.0, (0.0, 1.0), rng); library(2900.0, 1635.0, (1.0, 0.0), rng)        # NW court; north court (64 u clear of C2 and the gopura)
    # gameplay: the flag in the south-west court, its kit crate, the DShK on C1, the aid post's preferred spot in the west gallery
    fx, fy = L.TEMPLE_FLAG
    MP.flag_site('d', fx, fy, zc, crate=(fx - 20.0, fy + 110.0, zc), crate_yaw=0.0, yaw=0.0)     # 73 u N of the pole, 30 u S of the C1 W flight's rail
    name, kind, (mx, my), myaw = L.mounted_guns()[1]
    # no sandbags: the converted sandbag_cover is 142 u wide and hung over the C1 top's edge (check_play 6). A carved stone parapet (30 u) runs round the
    # corner the gun stands in instead (layout.mounted_guns: the south-west one since playtest 9): the gun fires over it, the gunner crouches behind it
    W().mount('dshk', 'any', mx, my, myaw, z=zu, cover=False, tag='platform')
    cx_, cy_ = c; sx_ = 1.0 if mx > cx_ else -1.0
    for (xa_, ya_, xb_, yb_) in ((80.0, -160.0, 160.0, -152.0), (152.0, -152.0, 160.0, -94.0)):          # (its short arm ends at -94: the gunner's spot is behind it)
        x0_, x1_ = sorted((cx_ + sx_ * xa_, cx_ + sx_ * xb_))
        box((x0_, cy_ + ya_, zu - 1.0), (x1_, cy_ + yb_, zu + 30.0), side=WALL, top=STEP, bottom=NODRAW, name='c1parapet')
    # the aid post's preferred spot: the north end of the inner court's west strip, its prompt toward the flag (the roofed gallery cannot
    # take it: aid_stations keeps the crate out from under any roof, and the 98-u walk is narrower than the crate and its prompt). The
    # spot and its prompt are reserved before the dressing (keepout/zone_*: soft for the aid station's own search)
    ax_, ay_ = c[0] - 300.0, c[1] + 230.0
    W().sites['aid_pref'] = {'d': [(ax_, ay_)]}
    W().PL.add(dict(c=(ax_, ay_ - 40.0), h=(70.0, 110.0), a=0.0, z=(zc - 50.0, zc + 200.0), model='keepout/zone_aid_d.vmdl'))
    dressing(c, zc, rng, notes)
    # nothing of the jungle on the C2 terrace (soft for the aid station's search: keepout/zone)
    W().PL.add(dict(c=c, h=(C2['hx'] - 34.0, C2['hy'] - 34.0), a=0.0, z=(zc - 400.0, zc + 900.0), model='keepout/zone_temple.vmdl'))
    W().sites['seeds'] += [(fx + 60.0, fy + 60.0)]
    # bot nav over the whole complex (mv_entities.nav_play_mask: a disc of r + 96). The flag's own 600-u disc moved with the flag to the
    # south-west court and left the east and north courts NONAV (check_play 9 on scratch generate 3: flag spawn 6 off the nav, T -> D
    # 1.85 x its walk): the old disc round the temple's centre again, and the north and east processional gates
    W().sites.setdefault('interiors', []).extend([(c[0], c[1], 504.0), (c[0], C3['y1'] - 100.0, 220.0), (C3['x1'] - 100.0, c[1], 220.0)])
    W().sites['plat_seed'] = [(fx + 80.0, fy + 90.0, zc), (c[0] - 120.0, c[1] + 100.0, zu)]
    for nn in notes: print('temple D: ' + nn)
    if STATS.get('lion_sites'): print('temple D / court gates (W4.2): lion pairs ' + ', '.join(STATS['lion_sites']))
    if STATS.get('lion_skips'): print('temple D: lions not placed: ' + '; '.join(STATS['lion_skips']))
    print('temple D: %d world-mesh pieces, %d stock kit props; stairs: %s' % (STATS['boxes'], STATS['props'],
          ', '.join('%s %+.0f' % kv for kv in STATS.get('stair_ground_over', []))))
    return dict(zc=zc, zu=zu, lions=nl)
