"""mg_monsoon atmosphere layer (overhaul 7 round 3, "atmos"): light shafts, ambient particles, wind and positional ambience.

build(W) -> stats dict. Called by mv_places.build() after mv_vines and mv_overlay, so every prop, stone mesh and site is in. Purely
visual / audio: nothing here collides, takes nav, casts a sun shadow or blocks a sight line on purpose.
MV_ATMOS=0 turns the whole layer off; MV_ATMOS_SHAFTS / _FX / _WIND / _SOUND = 0 turn one part off.

  shafts   models/anubis/lightshaft.vmdl (Valve's de_anubis card: 2 tris, 747 x 175 u, its quad along +x from the origin;
           materials/effects/smoke/lightshaft_001.vmat = csgo_effects additive, F_RENDER_BACKFACES, depth feather 131 u, near-camera
           fade 482 u, fresnel fade at grazing angles: read from the compiled vmat_c). Each card points along the sun's light
           direction (angles = the light_environment's pitch and yaw, read from the generator; 28 / 205 in gen 5), so they lean with
           the sun; 3-5 cards per spot at different rolls and scales. Spots: canopy gaps beside the big banyans near play, the temple
           courts (over the sun-side gallery roofs), the sun-side faces of the gopuras (beside the doorway, off the road), the
           bridge ends, river glades and the B court's two water gates. Every card's whole quad (sampled every 24 u) stays
           SHAFT_HEAD u over the terrain, any walk surface and any solid prop, out of the stone mask, inside the foot line and outside
           the keep-outs below, so no card meets geometry or comes down to a player's head (its bottom fades by the near-camera fade
           anyway). prop_static solid 0, shadows off, fade 5,000-6,000, no lightmap bake, not in cubemaps; listed in W.exc (tag
           'wall': hung in the air by design, check_play 6 / check_world 2 skip it).
  fx       info_particle_system, start_active 1 (Valve's, names checked in pak01): particles/ambient_fx/dustmotes_64 in the temple
           galleries and gopura passages, the hooches and the French bunker, and under some shafts; particles/environment/
           ambient_leaves_02 (falling leaf models) under big banyan crowns near play; low fog over still water away from the lanes
           (particles/maps/gg_vietnam/vietnam_fog_volume_512 over the oxbow and the far east reach, particles/maps/de_aztec/
           aztec_fog_volume_128_128 over paddy cells and quiet river reaches: both fade out past ~1,000-1,280 u from the camera, so
           they are kept that far from the flags and fords); particles/ambient_fx/leaf_blow_green_vertical on open ridge tops.
  wind     one env_wind, global (windradius -1), de_anubis' values: csgo_foliage vertex animation sways with it (not seen in game).
  sound    point_soundevent loops (tools/sounds.py, mv.amb.* events on Valve's looping vsnds, LoopStart 0 in their vsnd_c): river lap
           zig-zagging along both banks every ~800 u, interior drones in the galleries, gopura and water-gate passages and the
           French bunker, palm / bamboo rustle in the groves, swamp beds over the paddies, the oxbow and the marsh.
Keep-outs (all of it): road half width + 40, FLAG_R + 60 of a flag, the two bases (plateau + 200), the fords, the bridge deck and its
ramps, outside the foot line; the fog keeps 1,300 u off the flags and 700 off the fords and the bridge.
Budget: <= MAX_CARDS shaft cards, <= MAX_ENTS particle / wind / sound entities (asserted; 80 / 40 since the perf pass, 300 / 80 before).

r3d review (21 Dec): every card's top end starts inside a tree crown or within 60 u of a roof / wall edge (top_hidden; a top in open air
read as a cut-off beam in eye-height renders: 111 of 193 cards before), cards slide up their own axis to find one; the top fifth keeps off
solid tree trunks; env_wind moved out of the flag keep-out; the shaft count is what W.prop placed.
perf pass (21 Dec, PERF_REPORT A2 / A3; MV_PERF_FX=0 restores every old value below): shafts <= 80 cards, 2-3 a spot (was 300 /
3-5), fade 2,000-3,000 (was 5,000-6,000); entities <= 40 (was 80); the two fog volumes are gone (the haze is env_gradient_fog's;
MV_ATMOS_FOG=1 brings them back); falling leaves 13 -> the 6 crowns nearest play; dust motes only in roofed rooms and the temple (the
under-shaft motes out in the jungle are gone). Measured on gen 7a's geometry with a harness; simulated, not seen in game.
round 6 (22 Dec, PLAN_R5 R13 + PLAN_R6 V22; MV_ATMOS_WET=0 off): drips under the soffits by the water and banyan limbs over still
water, ground mist on the low inner banks of the river bends, ripples and eave stream impacts inside the rain tiles only; their own cap
(WET_MAX 24, MAX_ENTS untouched) and all named mv_atmos_fog_* so the script's particle gate stops them away from every human. Simulated.
AI-generated (Claude) for skink52, 21 Dec 2026. Tested on the gen-5 map's geometry with a harness; not compiled, not seen in game.
"""
import os, sys, math, re
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import layout as L

ON = os.environ.get('MV_ATMOS', '1') != '0'
PART_ON = {k: ON and os.environ.get('MV_ATMOS_' + k.upper(), '1') != '0' for k in ('shafts', 'fx', 'wind', 'sound')}

SHAFT = 'models/anubis/lightshaft.vmdl'
SHAFT_BOUNDS = ((-13.27, -0.5, -87.86), (733.64, 0.5, 87.86))    # its LOD0 quad (x -13.3..733.6, z +-87.9), y given 1 u
SHAFT_X0, SHAFT_X1, SHAFT_HW = -13.27, 733.64, 87.86
# fix round 23 Dec 2026 (skink52: "the god rays have a visible white X at the base closest to ground"): the last row of the card's picture
# (smoke_shaft_002_mask, 256 x 512) is not black: rows 508-510 are 0, row 511 is 23 of 255 (up to 32), and the card's lower edge lies exactly
# on it. Every card ends in a thin bright line, and two or three cards of a spot cross there: the X. (The picture also wraps: past its end
# comes its first row, 17.) Our own card is the same quad with Valve's material and Valve's vertex alphas, cut into rows, its picture ending
# 7 rows earlier (at 0) and its vertex alpha running to 0 over the lower CARD_FADE. card_model() writes it (mv_combatfx.py models calls it,
# before make_map.py); a map built without it, or with MV_ATMOS_CARD=0, keeps the stock card
SHAFT_OWN = 'models/mv/fx/lightshaft/lightshaft.vmdl'
SHAFT_MAT = 'materials/effects/smoke/lightshaft_001.vmat'
CARD_ROWS = (0.0, 0.12, 0.25, 0.40, 0.55, 0.66, 0.76, 0.85, 0.93, 1.0)
CARD_V = (0.004, 0.985)
CARD_FADE = 0.45
SHAFT_HEAD = 96.0          # every point of a card at least this far over the ground / a walk surface / a solid prop under it
PERF = os.environ.get('MV_PERF_FX', '1') != '0'     # (perf pass) 0 = the round-3 values
SHAFT_FADE = ('2000', '3000') if PERF else ('5000', '6000')
MAX_CARDS, MAX_ENTS = (80, 40) if PERF else (300, 80)
SHAFT_N = (2, 3) if PERF else (3, 5)          # cards a spot (random in this range)
SHAFT_MIN = 2 if PERF else 3                  # a spot with fewer cards that fit is dropped
NEAR_FLAG = 1500.0                            # (PERF) a spot this near a flag gets SHAFT_N[1] cards, others SHAFT_N[0]
LEAVES_N = 6 if PERF else 20                  # falling-leaf systems (the crowns nearest play first under PERF)
MOTES_N = 10 if PERF else 13                  # dust-mote systems: rooms first, then (PERF: temple only) under shafts
FOG_VOL = os.environ.get('MV_ATMOS_FOG', '0' if PERF else '1') != '0'      # the vietnam / aztec fog volumes over still water
FX = dict(motes='particles/ambient_fx/dustmotes_64.vpcf', leaves='particles/environment/ambient_leaves_02.vpcf',
          fog='particles/maps/gg_vietnam/vietnam_fog_volume_512.vpcf', fog_s='particles/maps/de_aztec/aztec_fog_volume_128_128.vpcf',
          blow='particles/ambient_fx/leaf_blow_green_vertical.vpcf')
SND = dict(river='mv.amb.riverlap', drone='mv.amb.drone', palms='mv.amb.palms', swamp='mv.amb.swamp')     # tools/sounds.py events()
WIND = dict(minwind='10', maxwind='20', mingust='20', maxgust='30', mingustdelay='10', maxgustdelay='20', gustduration='5',
            gustdirchange='20', windradius='-1')                    # de_anubis' env_wind (research_jungle_detail H)
ROAD_PAD, FLAG_PAD, BASE_PAD = 40.0, 60.0, 200.0
SOFT_KEYS = ('banyan', 'rubber_tree', 'dead_tree', 'jungle_tree', 'palm', 'mangrove', 'nypa', 'bamboo', 'foliage', 'fern', 'grass', 'reeds',
             'rice_clump', 'rice_row', 'taro', 'yucca', 'bush', 'weeds', 'plant', 'ivy', 'vine', 'root', 'dogwood', 'shrub', 'leaves', 'camo_net')
FOG_FLAG, FOG_FORD = 1300.0, 700.0
CROWN_KEYS = ('banyan', 'rubber_tree', 'dead_tree', 'jungle_tree', 'palm', 'mangrove', 'nypa', 'coconut')
TOP_AT = 0.08              # (r3d review) the card's top-end test point: 8 % of its length down from the top edge
TOP_MESH = 60.0            # ... hidden when inside a crown or within this of a solid world-mesh triangle (a roof / wall edge)
STATS = {}


# ---------------------------------------------------------------- helpers
def rot_matrix(ang):
    """Source angles (pitch, yaw, roll) -> 3x3 (tools/check_play.py rot_matrix)"""
    p, y, r = (math.radians(a) for a in ang)
    cp, sp, cy, sy, cr, sr = math.cos(p), math.sin(p), math.cos(y), math.sin(y), math.cos(r), math.sin(r)
    return np.array([[cp * cy, sp * sr * cy - cr * sy, sp * cr * cy + sr * sy], [cp * sy, sp * sr * sy + cr * cy, sp * cr * sy - sr * cy], [-sp, cp * sr, cp * cr]])


def H(x, y):
    return L.height(np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(y, float)))


def GW(x, y):
    """the ground or the river's water surface, whichever is higher (cards and fx stand over the water, not the bed)"""
    x = np.atleast_1d(np.asarray(x, float)); y = np.atleast_1d(np.asarray(y, float))
    g = H(x, y)
    wet = np.abs(y - L.river_y(x)) < L.RIVER_HW + 40.0
    wz = np.where(x < L.FALL_X, L.UPPER_WATER_Z, L.WATER_Z)
    return np.where(wet, np.maximum(g, wz), g)


def sun_angles(W):
    """(pitch, yaw) of the map's light_environment: from the map being built, else make_map.py's clone line, else gen 5's 28 / 205"""
    try:
        import vmapgen as G
        if getattr(W, 'd', None) is not None:
            for c in G.entities(W.d):
                ep = c.get('entity_properties')
                if ep is not None and ep.get('classname') == 'light_environment':
                    a = c.get('angles'); return float(a[0]), float(a[1])
    except Exception:
        pass
    try:
        t = open(os.path.join(HERE, 'make_map.py'), encoding='utf-8').read()
        m = re.search(r"clone\('light_environment',\s*\([^)]*\),\s*\(\s*([-\d.]+)\s*,\s*([-\d.]+)\s*,", t)
        if m: return float(m.group(1)), float(m.group(2))
    except Exception:
        pass
    try:                                                    # round 6 J2: the angles now come from tools/mv_env.py (the regex above no longer matches)
        import mv_env; p_, y_, _ = mv_env.env()['sun']['angles']; return float(p_), float(y_)
    except Exception:
        pass
    return 28.0, 205.0


def placed():
    """every entity made so far this run (vmaplib.new_children): [dict(cls, model, o, a, s, solid, name)]"""
    import vmaplib
    out = []
    for e in vmaplib.new_children:
        if getattr(e, 'type', None) != 'CMapEntity': continue
        ep = e.get('entity_properties')
        if ep is None: continue
        o = e.get('origin') or (0, 0, 0)
        out.append(dict(cls=ep.get('classname') or '', model=ep.get('model') or '', o=tuple(float(v) for v in o),
                        a=tuple(float(v) for v in (e.get('angles') or (0, 0, 0))), s=tuple(float(v) for v in (e.get('scales') or (1, 1, 1))),
                        solid=ep.get('solid') or '', name=ep.get('targetname') or '', fx=ep.get('effect_name') or '', snd=ep.get('soundName') or ''))
    return out


def set_kv(e, key, value):
    """change an entity key on a vmaplib entity after W.prop made it"""
    ep = e.get('entity_properties')
    if ep is None: return
    a = ep.attr(key)
    if a is not None: a[2] = str(value)
    else:
        import dmx
        ep.attrs.append([key, dmx.T_STRING, str(value)])


class Ctx:
    """what the placers share: W, the sun, the keep-outs, the solid-prop boxes, the walk surfaces"""
    def __init__(self, W):
        self.W = W
        self.pitch, self.yaw = sun_angles(W)
        self.d = rot_matrix((self.pitch, self.yaw, 0.0))[:, 0]            # the light's travel direction (down, away from the sun)
        self.rows = placed()
        self.surf = [tuple(map(float, s_)) for s_ in W.sites.get('surfaces', [])]
        self.flags = [f[2] for f in L.FLAGS]
        self.bases = [(L.CT_BASE, L.CT_PLATEAU_R + BASE_PAD), (L.T_BASE, L.T_PLATEAU_R + BASE_PAD)]
        # solid props as oriented boxes (x, y, cos, sin, hx, hy, ox, oy, top): no card passes through a hut roof or a bunker
        sb = []
        for r in self.rows:
            if r['cls'] not in ('prop_static', 'prop_dynamic') or r['solid'] == '0' or not r['model'].endswith('.vmdl'): continue
            if any(k in r['model'] for k in SOFT_KEYS): continue      # trees and plants: a card through a crown is the point
            try: lo, hi = W.B(r['model'])
            except Exception: continue
            s_ = r['s']; ya = math.radians(r['a'][1])
            cx, cy = (lo[0] + hi[0]) / 2 * s_[0], (lo[1] + hi[1]) / 2 * s_[1]
            c, s = math.cos(ya), math.sin(ya)
            sb.append((r['o'][0] + c * cx - s * cy, r['o'][1] + s * cx + c * cy, c, s, (hi[0] - lo[0]) / 2 * s_[0] + 8.0, (hi[1] - lo[1]) / 2 * s_[1] + 8.0,
                       r['o'][2] + hi[2] * s_[2]))
        self.sbox = np.array(sb, float) if sb else np.zeros((0, 7))
        # (r3d review) tree crowns as upright cylinders (x, y, z0, z1, r): a shaft's top end must start inside one (or at a wall / roof
        # edge), never in open air: a card's top end fades in over ~5 % of its length, so a top hanging in the sky read as a cut-off beam
        cr = []
        for r in self.rows:
            m = r['model']
            if r['cls'] != 'prop_static' or not any(k in m for k in CROWN_KEYS) or '_roots' in m or '_vines' in m: continue
            try: lo, hi = W.B(L_stock(m))
            except Exception: continue
            s_ = r['s'][0]; ht = (hi[2] - lo[2]) * s_
            if ht < 250.0: continue
            cr.append((r['o'][0], r['o'][1], r['o'][2] + 0.45 * ht, r['o'][2] + hi[2] * s_, 0.32 * max(hi[0] - lo[0], hi[1] - lo[1]) * s_))
        self.crowns = np.array(cr, float) if cr else np.zeros((0, 5))
        # (r3d review) solid trees' trunks (x, y, z0, z1, r): a card may pass through a crown, not through a trunk / its collision hull
        # (check_play 6 "dressing inside a solid" tests a non-solid prop's origin against the solid hulls)
        tk = []
        for r in self.rows:
            m = r['model']
            if r['cls'] != 'prop_static' or r['solid'] == '0' or not any(k in m for k in CROWN_KEYS + ('tree',)) or '_vines' in m: continue
            try: lo, hi = W.B(L_stock(m))
            except Exception: continue
            s_ = r['s'][0]
            tk.append((r['o'][0], r['o'][1], r['o'][2] - 20.0, r['o'][2] + 0.8 * hi[2] * s_, 0.07 * max(hi[0] - lo[0], hi[1] - lo[1]) * s_ + 16.0))
        self.trunks = np.array(tk, float) if tk else np.zeros((0, 5))
        # the solid world meshes made so far (World.shape keeps them as triangles: walls, gopuras, terraces, boulders, outcrops)
        vs = [t for t in (getattr(W, 'view_solids', None) or getattr(W, 'solids', None) or []) if len(t)]
        self.T = np.concatenate(vs).astype(float) if vs else np.zeros((0, 3, 3))
        self.Tlo = self.T.min(1) if len(self.T) else np.zeros((0, 3)); self.Thi = self.T.max(1) if len(self.T) else np.zeros((0, 3))
        self.cards = 0; self.ents = 0; self.shaft_kind = {}
        self.points = []                 # [(kind, x, y, z)] what was placed (fx and sound spacing)
        self.rej = {}

    def why(self, k):
        self.rej[k] = self.rej.get(k, 0) + 1
        return False, k

    # ---- keep-outs
    def keep_ok(self, x, y, pad=0.0, foot=True):
        x = np.atleast_1d(np.asarray(x, float)); y = np.atleast_1d(np.asarray(y, float))
        ok = np.ones(x.shape, bool)
        rd, hw = L.road_dist(x, y); ok &= rd - hw >= ROAD_PAD + pad
        for fx, fy in self.flags: ok &= np.hypot(x - fx, y - fy) >= L.FLAG_R + FLAG_PAD + pad
        for (bx, by), br in self.bases: ok &= np.hypot(x - bx, y - by) >= br + pad
        ry = L.river_y(x)
        for fx_, hl in L.FORDS: ok &= ~((np.abs(x - fx_) < hl + 100.0 + pad) & (np.abs(y - ry) < L.BANK_W + 60.0 + pad))
        ok &= ~((np.abs(x - L.BRIDGE_X) < 170.0 + pad) & (np.abs(y - L.BRIDGE_Y) < L.BRIDGE_LEN / 2 + L.BRIDGE_RAMP + 60.0 + pad))
        if foot and hasattr(L, 'foot_dist') and os.environ.get('MV_FOOT', '1') != '0':
            ok &= np.array([float(L.foot_dist(a, b)) < -(40.0 + pad) for a, b in zip(x, y)])
        elif getattr(L, 'RING', None) is not None:
            ok &= np.array([bool(L.in_ring(a, b, 120.0 + pad)) for a, b in zip(x, y)])
        return ok

    def floor_z(self, x, y, below=None):
        """the highest walk floor at (x, y): terrain or a surface (under `below` when given)"""
        z = float(GW(x, y)[0])
        for (x0, y0, x1, y1, zt) in self.surf:
            if x0 <= x <= x1 and y0 <= y <= y1 and (below is None or zt < below): z = max(z, zt)
        return z

    def spaced(self, kind, x, y, r):
        return all(math.hypot(x - px, y - py) >= r for (k, px, py, pz) in self.points if k == kind)


# ---------------------------------------------------------------- light shafts
def card_grid():
    """-> (P (n, 3), UV (n, 2), alpha (n,), quads): our light-shaft card, x along the ray as the stock one"""
    P, UV, A, Q = [], [], [], []
    for t in CARD_ROWS:
        f = min(max((t - (1.0 - CARD_FADE)) / CARD_FADE, 0.0), 1.0); low = 1.0 - f * f * (3.0 - 2.0 * f)
        for u in (0.0, 0.5, 1.0):
            P.append((SHAFT_X0 + (SHAFT_X1 - SHAFT_X0) * t, 0.0, (2.0 * u - 1.0) * SHAFT_HW)); UV.append((u, CARD_V[0] + (CARD_V[1] - CARD_V[0]) * t))
            A.append(((0.365 + (0.008 - 0.365) * u) * (1.0 - t) + t) * low)             # Valve's corner alphas (0.365, 0.008 at the top, 1 below)
    for r in range(len(CARD_ROWS) - 1):
        for c in (0, 1): Q.append((3 * r + c + 1, 3 * r + c, 3 * r + c + 3, 3 * r + c + 4))      # the stock quad's winding
    return np.array(P), np.array(UV), np.array(A), Q


def card_model(addon):
    """write our card (DMX: an SMD cannot carry vertex alpha) and its vmdl into the addon -> the model's path"""
    import dmx as D, modelio
    P, UV, A, Q = card_grid(); n = len(P); d = os.path.join(addon, os.path.dirname(SHAFT_OWN)); os.makedirs(d, exist_ok=True); nm = 'lightshaft'
    EL, AR = D.ModelElement, D.Attr; arr = lambda t, v: (D.AOFF + t, AR(t, v)); f4 = lambda a: np.asarray(a, '<f4')
    def tf():
        e = EL('DmeTransform', ''); e.attrs.update(position=(D.T_VEC3, (0.0, 0.0, 0.0)), orientation=(D.T_QUAT, (0.0, 0.0, 0.0, 1.0))); return e
    vd = EL('DmeVertexData', 'bind'); ix = np.arange(n, dtype='<i4'); one = np.ones(n)
    vd.attrs.update(vertexFormat=arr(D.T_STRING, ['position$0', 'texcoord$0', 'normal$0', 'tangent$0', 'VertexPaintTintColor$0']), jointCount=(D.T_INT, 0), flipVCoordinates=(D.T_BOOL, 0))
    for k, t, v in (('position$0', D.T_VEC3, P), ('texcoord$0', D.T_VEC2, UV), ('normal$0', D.T_VEC3, np.tile((0.0, -1.0, 0.0), (n, 1))),
                    ('tangent$0', D.T_VEC4, np.tile((0.0, 0.0, 1.0, -1.0), (n, 1))), ('VertexPaintTintColor$0', D.T_VEC4, np.stack([one, one, one, A], 1))):
        vd.attrs[k] = arr(t, f4(v)); vd.attrs[k + 'Indices'] = arr(D.T_INT, ix)
    mt = EL('DmeMaterial', 'material'); mt.attrs['mtlName'] = (D.T_STRING, SHAFT_MAT)
    fs = EL('DmeFaceSet', 'card'); fs.attrs.update(faces=arr(D.T_INT, np.array([i for q in Q for i in (*q, -1)], '<i4')), material=(D.T_ELEMENT, mt))
    ms = EL('DmeMesh', nm); ms.attrs.update(visible=(D.T_BOOL, 1), bindState=(D.T_ELEMENT, None), currentState=(D.T_ELEMENT, vd), baseStates=arr(D.T_ELEMENT, [vd]),
                                           deltaStates=arr(D.T_ELEMENT, []), faceSets=arr(D.T_ELEMENT, [fs]))
    dg = EL('DmeDag', nm); dg.attrs.update(transform=(D.T_ELEMENT, tf()), shape=(D.T_ELEMENT, ms), visible=(D.T_BOOL, 1), children=arr(D.T_ELEMENT, []))
    tl = EL('DmeTransformsList', ''); tl.attrs['transforms'] = arr(D.T_ELEMENT, [tf()])
    ax = EL('DmeAxisSystem', ''); ax.attrs.update(upAxis=(D.T_INT, 3), forwardParity=(D.T_INT, 1), coordSys=(D.T_INT, 0))
    md = EL('DmeModel', nm); md.attrs.update(transform=(D.T_ELEMENT, tf()), shape=(D.T_ELEMENT, None), visible=(D.T_BOOL, 1), children=arr(D.T_ELEMENT, [dg]), jointList=arr(D.T_ELEMENT, [dg]),
                                            baseStates=arr(D.T_ELEMENT, [tl]), axisSystem=(D.T_ELEMENT, ax))
    root = EL('DmElement', 'root'); root.attrs.update(skeleton=(D.T_ELEMENT, md), model=(D.T_ELEMENT, md))
    D.write(os.path.join(d, nm + '.dmx'), root)
    rel = os.path.dirname(SHAFT_OWN)
    txt = modelio.vmdl_text(nm, rel, [nm], [], [], archetype='', entity='prop_static', single_lod=True).replace('%s/%s.smd' % (rel, nm), '%s/%s.dmx' % (rel, nm))
    open(os.path.join(addon, SHAFT_OWN), 'w', newline='\n').write(txt)
    return SHAFT_OWN


def shaft_model():
    """our card when its model is written, else Valve's"""
    return SHAFT_OWN if os.environ.get('MV_ATMOS_CARD', '1') != '0' and os.path.exists(os.path.join(HERE, '..', 'out', 'addon', SHAFT_OWN)) else SHAFT


def card_points(o, ang, sc, step=24.0):
    """sample points (N, 3) over one card's quad in the world"""
    n = max(2, int((SHAFT_X1 - SHAFT_X0) * sc / step) + 1)
    u = np.linspace(SHAFT_X0, SHAFT_X1, n); v = np.array([-1.0, -0.5, 0.0, 0.5, 1.0]) * SHAFT_HW
    U, V = np.meshgrid(u, v, indexing='ij')
    P = np.stack([U.ravel(), np.zeros(U.size), V.ravel()], 1) * sc
    return P @ rot_matrix(ang).T + np.asarray(o, float)


def card_ok(C, o, ang, sc):
    """may this card stand here? -> (ok, why)"""
    P = card_points(o, ang, sc)
    g = GW(P[:, 0], P[:, 1])
    if (P[:, 2] < g + SHAFT_HEAD).any(): return C.why('ground')
    if not C.keep_ok(P[:, 0], P[:, 1], foot=False).all(): return C.why('keepout')
    q = P[[0, 4, len(P) - 5, len(P) - 1]]                      # the foot line is convex enough: the four corners
    if not C.keep_ok(q[:, 0], q[:, 1]).all(): return C.why('foot')
    for (x0, y0, x1, y1, zt) in C.surf:
        m = (P[:, 0] >= x0) & (P[:, 0] <= x1) & (P[:, 1] >= y0) & (P[:, 1] <= y1)
        if m.any() and (P[m, 2] < zt + SHAFT_HEAD).any(): return C.why('surface')
    st = C.W.stone
    import mv_placecheck as PCK
    i = np.clip(((P[:, 0] - PCK.GX0) / PCK.CELL).astype(int), 0, PCK.GNX - 1); j = np.clip(((P[:, 1] - PCK.GY0) / PCK.CELL).astype(int), 0, PCK.GNY - 1)
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            ii = np.clip(i + di, 0, PCK.GNX - 1); jj = np.clip(j + dj, 0, PCK.GNY - 1)
            if ((st.zt[ii, jj] > P[:, 2] - 10.0) & (st.zb[ii, jj] < P[:, 2] + 12.0)).any(): return C.why('stone')
    if (L.karst_dist(P[:, 0], P[:, 1]) < 80.0).any() or any((np.hypot(P[:, 0] - kx, P[:, 1] - ky) < kr + 80.0).any() for (kx, ky, kr, kh, ks) in L.KARST_ALL):
        return C.why('karst')
    K = C.trunks
    if len(K):
        K = K[(np.abs(K[:, 0] - o[0]) < 1100.0) & (np.abs(K[:, 1] - o[1]) < 1100.0)]
        Q = P[:max(5, 5 * int(0.2 * len(P) / 5))]           # the card's top fifth (its origin end): that is what sits in the crowns
        if len(K) and ((np.hypot(Q[None, :, 0] - K[:, None, 0], Q[None, :, 1] - K[:, None, 1]) < K[:, None, 4]) &
                       (Q[None, :, 2] > K[:, None, 2]) & (Q[None, :, 2] < K[:, None, 3])).any(): return C.why('trunk')
    if mesh_hit(C, o, ang, sc): return C.why('mesh')
    if len(C.sbox):
        B = C.sbox
        B = B[(np.abs(B[:, 0] - o[0]) < 1000.0) & (np.abs(B[:, 1] - o[1]) < 1000.0)]
        if len(B):
            dx = P[None, :, 0] - B[:, None, 0]; dy = P[None, :, 1] - B[:, None, 1]
            u_ = dx * B[:, None, 2] + dy * B[:, None, 3]; v_ = -dx * B[:, None, 3] + dy * B[:, None, 2]
            m = (np.abs(u_) < B[:, None, 4]) & (np.abs(v_) < B[:, None, 5]) & (P[None, :, 2] < B[:, None, 6] + SHAFT_HEAD)
            if m.any(): return C.why('prop')
    return True, ''


def mesh_hit(C, o, ang, sc, pad=6.0):
    """does the card's quad (its grid lines, 16 u apart along, 22 across) cross a solid world-mesh triangle? (+- pad: the card is tested
    as three parallel sheets, pad u apart along its normal)"""
    if not len(C.T): return False
    nu = max(2, int((SHAFT_X1 - SHAFT_X0) * sc / 16.0) + 1)
    u = np.linspace(SHAFT_X0, SHAFT_X1, nu); v = np.linspace(-SHAFT_HW, SHAFT_HW, 9)
    R = rot_matrix(ang); n = R[:, 1]
    G0 = (np.stack(np.meshgrid(u, np.zeros(1), v, indexing='ij'), -1).reshape(nu, 9, 3) * sc) @ R.T + np.asarray(o, float)
    lo = G0.reshape(-1, 3).min(0) - pad - 2.0; hi = G0.reshape(-1, 3).max(0) + pad + 2.0
    m = np.all(C.Thi >= lo, 1) & np.all(C.Tlo <= hi, 1)
    if not m.any(): return False
    Tn = C.T[m]; v0 = Tn[:, 0]; e1 = Tn[:, 1] - v0; e2 = Tn[:, 2] - v0
    for off in (-pad, 0.0, pad):
        G = G0 + n * off
        P0 = np.concatenate([G[:-1].reshape(-1, 3), G[:, :-1].reshape(-1, 3)]); P1 = np.concatenate([G[1:].reshape(-1, 3), G[:, 1:].reshape(-1, 3)])
        d = P1 - P0                                                      # (S, 3) segments against (N, 3, 3) triangles, Moller-Trumbore
        h = np.cross(d[:, None, :], e2[None]); a = (e1[None] * h).sum(2)
        ok = np.abs(a) > 1e-9; f = np.where(ok, 1.0 / np.where(ok, a, 1.0), 0.0)
        sv = P0[:, None, :] - v0[None]; uu = f * (sv * h).sum(2)
        q = np.cross(sv, e1[None]); vv = f * (q * d[:, None, :]).sum(2); t = f * (e2[None] * q).sum(2)
        if (ok & (uu >= 0) & (uu <= 1) & (vv >= 0) & (uu + vv <= 1) & (t >= 0) & (t <= 1)).any(): return True
    return False


def top_hidden(C, o, ax, sc):
    """(r3d review) is the card's top end (TOP_AT down its length) inside a tree crown or within TOP_MESH of a solid world-mesh triangle?"""
    p = np.asarray(o, float) + ax * (SHAFT_X0 + TOP_AT * (SHAFT_X1 - SHAFT_X0)) * sc
    K = C.crowns
    if len(K) and ((np.hypot(K[:, 0] - p[0], K[:, 1] - p[1]) < K[:, 4]) & (p[2] > K[:, 2]) & (p[2] < K[:, 3])).any(): return True
    T_, lo_, hi_ = getattr(C, 'Tloc', None) or (C.T, C.Tlo, C.Thi)
    if not len(T_): return False
    a, b = p - TOP_MESH, p + TOP_MESH
    m = np.nonzero((hi_[:, 0] >= a[0]) & (lo_[:, 0] <= b[0]))[0]; h2, l2 = hi_[m], lo_[m]
    m = m[(h2[:, 1] >= a[1]) & (l2[:, 1] <= b[1]) & (h2[:, 2] >= a[2]) & (l2[:, 2] <= b[2])]
    if not len(m): return False
    return bool((point_tri_dist(p, T_[m]) < TOP_MESH).any())


def point_tri_dist(p, Tn):
    """distance from the point p to each triangle (N, 3, 3)"""
    a, b, c = Tn[:, 0], Tn[:, 1], Tn[:, 2]
    n = np.cross(b - a, c - a); nl = np.linalg.norm(n, axis=1); ok = nl > 1e-9
    n = n / np.where(ok, nl, 1.0)[:, None]
    dpl = ((p - a) * n).sum(1); q = p - dpl[:, None] * n
    def inside(u, v, w):
        return (np.cross(v - u, q - u) * n).sum(1) >= 0
    ins = ok & inside(a, b, c) & inside(b, c, a) & inside(c, a, b)
    def seg(u, v):
        d = v - u; t = np.clip(((p - u) * d).sum(1) / np.maximum((d * d).sum(1), 1e-9), 0.0, 1.0)
        return np.linalg.norm(p - (u + d * t[:, None]), axis=1)
    de = np.minimum(np.minimum(seg(a, b), seg(b, c)), seg(c, a))
    return np.where(ins, np.abs(dpl), de)


def origin_for(C, bottom, sc, pitch=None, yaw=None):
    """the card origin whose far (bottom) end is at `bottom` for this scale and angles"""
    d = rot_matrix((C.pitch if pitch is None else pitch, C.yaw if yaw is None else yaw, 0.0))[:, 0]
    return np.asarray(bottom, float) - d * SHAFT_X1 * sc


def spot(C, rng, bottom_xy, hb, sc0, n, kind, why, lateral=50.0):
    """n cards (SHAFT_N: 2-3, round 3 3-5) whose bottoms land round bottom_xy at hb over the floor there; -> number placed (0 when fewer
    than SHAFT_MIN fit)"""
    bx, by = bottom_xy
    zf = C.floor_z(bx, by)
    roll0 = rng.uniform(0.0, 180.0)
    cards = []
    side = np.array([-math.sin(math.radians(C.yaw)), math.cos(math.radians(C.yaw)), 0.0])
    if len(C.T):                                         # (r3d review) the world-mesh triangles near this spot, for top_hidden
        R_ = 1300.0
        m_ = (C.Thi[:, 0] >= bx - R_) & (C.Tlo[:, 0] <= bx + R_) & (C.Thi[:, 1] >= by - R_) & (C.Tlo[:, 1] <= by + R_)
        C.Tloc = (C.T[m_], C.Tlo[m_], C.Thi[m_])
    for k in range(n * 3):
        if len(cards) >= n: break
        sc = float(np.clip(sc0 * rng.uniform(0.72, 1.08), 0.28, 1.25))
        pitch = C.pitch + rng.uniform(-2.5, 2.5); yaw = C.yaw + rng.uniform(-7.0, 7.0)
        roll = (roll0 + len(cards) * 180.0 / n + rng.uniform(-12.0, 12.0)) % 180.0
        off = side * rng.uniform(-lateral, lateral)
        b = np.array([bx, by, zf + hb + rng.uniform(0.0, 40.0)]) + off
        o = origin_for(C, b, sc, pitch, yaw)
        P = card_points(o, (pitch, yaw, roll), sc, step=48.0)       # lift the card until its lowest point clears the ground by SHAFT_HEAD
        lift = float((GW(P[:, 0], P[:, 1]) + SHAFT_HEAD + 6.0 - P[:, 2]).max())
        if lift > 160.0: C.why('lift'); continue
        if lift > 0.0: o = o + np.array([0.0, 0.0, lift])
        # (r3d review) the top end starts in a crown or at a roof / wall edge: slide the card up its own axis (toward the sun) until it does
        ax = rot_matrix((pitch, yaw, roll))[:, 0]
        for t in np.arange(0.0, 481.0, 40.0):
            if top_hidden(C, o - ax * t, ax, sc): o = o - ax * t; break
        else:
            C.why('top in air'); continue
        ok, _ = card_ok(C, o, (pitch, yaw, roll), sc)
        if ok: cards.append((o, (pitch, yaw, roll), sc))
    if len(cards) < SHAFT_MIN or C.cards + len(cards) > MAX_CARDS: return 0
    put = 0
    for (o, ang, sc) in cards:
        e = C.W.prop(None, float(o[0]), float(o[1]), float(o[2]), yaw=ang[1], pitch=ang[0], roll=ang[2], scale=sc, stock=shaft_model(), solid='0',
                     reg=False, check=False, tag='wall', disableshadows='1', fademindist=SHAFT_FADE[0], fademaxdist=SHAFT_FADE[1])
        if e is None: continue
        set_kv(e, 'bakelighting', '0'); set_kv(e, 'rendertocubemaps', '0')
        C.cards += 1; put += 1
    if not put: return 0                                 # (r3d review) W.prop can still refuse a card (ring wall): count what was placed
    C.points.append(('shaft', bx, by, zf))
    C.shaft_kind[(bx, by)] = kind
    STATS.setdefault('shaft_spots', {}).setdefault(kind, 0)
    STATS['shaft_spots'][kind] += 1
    return put


def best_scale(C, bottom_xy, hb, top_floor):
    """the largest card scale whose top stays under top_floor (absolute z) given the bottom height"""
    zb = C.floor_z(*bottom_xy) + hb
    rise = math.sin(math.radians(C.pitch)) * (SHAFT_X1 - SHAFT_X0)
    return float(np.clip((top_floor - zb) / rise, 0.3, 1.2))


def shafts(C):
    W = C.W
    rng = np.random.RandomState(20261221)
    sun_h = np.array([math.cos(math.radians(C.yaw + 180.0)), math.sin(math.radians(C.yaw + 180.0))])   # toward the sun, horizontal
    run = math.cos(math.radians(C.pitch)) * SHAFT_X1                                                 # a 1.0 card's horizontal run
    placed_ = 0

    def try_family(cands, kind, want, space, hb=(110.0, 150.0), n=SHAFT_N, top=None, why=''):
        nonlocal placed_
        got = 0; r0 = dict(C.rej); nc = 0
        for (x, y, extra) in cands:
            if got >= want: break
            if not C.spaced('shaft', x, y, space): continue
            if not C.keep_ok([x], [y])[0]: continue
            nc += 1
            h_ = rng.uniform(*hb)
            tz = top(x, y, extra) if top else C.floor_z(x, y) + 480.0
            sc = best_scale(C, (x, y), h_, tz)
            nn = int(rng.randint(n[0], n[1] + 1))
            if PERF:                           # (perf pass) the 80-card budget goes where players see it: 3 cards near a flag, 2 elsewhere
                nn = n[1] if min(math.hypot(x - fx, y - fy) for fx, fy in C.flags) < NEAR_FLAG else n[0]
            k = spot(C, rng, (x, y), h_, sc, nn, kind, why)
            if k: got += 1; placed_ += k
        STATS.setdefault('shaft_tries', {})[kind] = dict(cands=nc, spots=got, rejects={k_: C.rej.get(k_, 0) - r0.get(k_, 0) for k_ in C.rej if C.rej.get(k_, 0) - r0.get(k_, 0)})
        return got

    # 2 temple D courts: over the sun-side gallery roofs into the C2 courts (the court floor is a walk surface)
    zc = L.temple_court_z(); tx, ty = L.TEMPLE
    cands = [(tx + dx, ty + dy, None) for dx in np.linspace(-400.0, 400.0, 9) for dy in np.linspace(-360.0, 360.0, 9)]
    rng.shuffle(cands)
    try_family(cands, 'temple', 6, 220.0, hb=(230.0, 280.0), top=lambda x, y, e: zc + 720.0, why='temple court')   # (the courts are narrow strips between
    # galleries roofed to zc + 320: at the sun's 28 deg a card must end high over the court floor to clear the sun-side roof)

    # 3 gopuras: on the sun-side face of each gate, beside the doorway (the passage carries a road: the cards land off it)
    gates = []
    for nm, (gx, gy), side, kind in L.court_gates():
        if kind != 'land': continue
        nrm = dict(n=(0.0, 1.0), s=(0.0, -1.0), e=(1.0, 0.0), w=(-1.0, 0.0))[side]
        gates.append((gx, gy, nrm, L.GOPURA_HL['court']))
    for (gx, gy, nn) in ((1750.0, 900.0, (-1.0, 0.0)), (2600.0, 1900.0, (0.0, 1.0)), (3450.0, 1000.0, (1.0, 0.0)),
                         (tx - 540.0, ty, (-1.0, 0.0)), (tx + 540.0, ty, (1.0, 0.0)), (tx, ty + 480.0, (0.0, 1.0)), (tx, ty - 480.0, (0.0, -1.0))):
        gates.append((gx, gy, nn, 200.0))
    cands = []
    for (gx, gy, nn, hl) in gates:
        for sg in (1.0, -1.0):                 # both faces: the one toward the sun gets the light
            n_ = (nn[0] * sg, nn[1] * sg)
            if n_[0] * sun_h[0] + n_[1] * sun_h[1] < 0.15: continue
            t_ = (-n_[1], n_[0])
            for a in (150.0, -150.0, 190.0, -190.0, 225.0, -225.0):
                for out_ in (130.0, 180.0):
                    cands.append((gx + n_[0] * out_ + t_[0] * a, gy + n_[1] * out_ + t_[1] * a, None))
    try_family(cands, 'gopura', 8, 280.0, hb=(100.0, 150.0), top=lambda x, y, e: C.floor_z(x, y) + 330.0, why='gopura face')

    # 4 the bridge ends and the B court water gates (light down onto the banks and the water beside the abutments / under the arches' mouths)
    cands = []
    for yy in (L.BRIDGE_Y + L.BRIDGE_LEN / 2 - 40.0, L.BRIDGE_Y - L.BRIDGE_LEN / 2 + 40.0, L.BRIDGE_Y + 520.0, L.BRIDGE_Y - 520.0):
        for xx in (-260.0, 260.0, -380.0, 380.0): cands.append((L.BRIDGE_X + xx, yy, None))
    for nm, (gx, gy), side, kind in L.court_gates():
        if kind != 'water': continue
        for dx in (-160.0, 160.0):
            for dy in (-120.0, 0.0, 120.0): cands.append((gx + dx, gy + dy, None))
    try_family(cands, 'bridge', 5, 400.0, top=lambda x, y, e: C.floor_z(x, y) + 470.0, why='bridge / water gate')

    # 5 river glades: over the water near the banks, every ~700 u along the river
    cands = []
    for x in np.arange(L.FALL_X + 500.0, 5400.0, 350.0):
        ry = float(L.river_y(x))
        for dy in (-(L.RIVER_HW - 40.0), -(L.RIVER_HW - 90.0), -20.0, L.RIVER_HW - 60.0):     # (the cards run toward the sun, +x and +y: they
            # start on the south half so they cross the water rather than climb the north bank)
            cands.append((float(x) + rng.uniform(-80, 80), ry + dy, None))
    rng.shuffle(cands)
    try_family(cands, 'river', 12, 650.0, top=lambda x, y, e: L.WATER_Z + 390.0, why='river glade')
    # 5 canopy gaps (last: the open spots the other families want are taken first): the big banyans near play; the light comes through the crown on the sun side and lands in the open beyond
    trees = []
    for r in C.rows:
        m = r['model']
        if r['cls'] != 'prop_static' or not ('banyan_large' in m or 'banyan_medium_0' in m or 'rubber_tree' in m): continue
        if '_roots' in m or '_vines' in m: continue
        x, y = r['o'][:2]
        dfl = min(math.hypot(x - fx, y - fy) for fx, fy in C.flags)
        rd, hw = L.road_dist(np.array([x]), np.array([y]))
        if dfl > 2600.0 and float(rd[0] - hw[0]) > 900.0: continue
        try: lo, hi = W.B(L_stock(m))
        except Exception: lo, hi = (-200, -200, 0), (200, 200, 600)
        ht = (hi[2] - lo[2]) * r['s'][2]
        trees.append((dfl, x, y, r['o'][2], ht))
    trees.sort(key=(lambda t: t[0]) if PERF else (lambda t: (0 if t[4] > 700 else 1, t[0])))   # (perf pass) nearest a flag first: the
    # card cap binds in this last family, so the spots players stand under come first (round 3: the tall trees first)
    cands = []
    for (dfl, x, y, z, ht) in trees:
        for f in (0.55, 0.75, 0.95):           # the landing point: beyond the crown edge on the shade side, in the open
            bx, by = x - sun_h[0] * run * f * 0.8, y - sun_h[1] * run * f * 0.8
            cands.append((bx, by, (z, ht)))
    STATS['canopy_trees'] = len(trees)
    try_family(cands, 'canopy', 30, 600.0, top=lambda x, y, e: e[0] + max(300.0, min(0.78 * e[1], 600.0)), why='canopy gap')

    STATS['shaft_cards'] = C.cards; STATS['shaft_rejects'] = dict(C.rej)
    return C.cards


def L_stock(m):
    """our LOD'd banyan copy -> the stock path (bounds)"""
    if m.startswith('models/mv/foliage_banyan/'):
        return 'models/props/de_aztec/hr_aztec/aztec_foliage/' + m.split('/')[-1]
    return m


# ---------------------------------------------------------------- particles, wind, sound
def add_fx(C, kind, effect, x, y, z, name, space=0.0, angles=(0.0, 0.0, 0.0)):
    if C.ents >= MAX_ENTS: return False
    if space and not C.spaced(kind, x, y, space): return False
    from vmaplib import ent
    ent('info_particle_system', (float(x), float(y), float(z)), angles, group=C.W.group, targetname=name, effect_name=effect, start_active='1')
    C.ents += 1; C.points.append((kind, x, y, z))
    STATS.setdefault('fx', {}).setdefault(kind, 0); STATS['fx'][kind] += 1
    return True


def add_snd(C, kind, event, x, y, z, name, space=0.0):
    if C.ents >= MAX_ENTS: return False
    if space and not C.spaced('snd_' + kind, x, y, space): return False
    from vmaplib import ent
    ent('point_soundevent', (float(x), float(y), float(z)), group=C.W.group, targetname=name, soundName=event, startOnSpawn='1', toLocalPlayer='0',
        stopOnNew='0', saveAndRestore='0')
    C.ents += 1; C.points.append(('snd_' + kind, x, y, z))
    STATS.setdefault('sound', {}).setdefault(kind, 0); STATS['sound'][kind] += 1
    return True


def mesh_near(C, x, y, z, r):
    """any solid world-mesh triangle's box within r of the point"""
    if not len(C.T): return False
    lo = np.array([x - r, y - r, z - r]); hi = np.array([x + r, y + r, z + r])
    return bool((np.all(C.Thi >= lo, 1) & np.all(C.Tlo <= hi, 1)).any())


def interior_spots(C):
    """[(kind, x, y, z)] rooms with a roof: temple C2 galleries and east / north gopura passages, B court water-gate passages, hooches
    and the French bunker (outside the keep-outs)"""
    out = []
    zc = L.temple_court_z(); tx, ty = L.TEMPLE
    gal = [(tx + 452.0, ty + s_) for s_ in (-250.0, 250.0)] + [(tx - 452.0, ty + s_) for s_ in (-250.0, 250.0)] + \
          [(tx + s_, ty + 392.0) for s_ in (-300.0, 300.0)] + [(tx + s_, ty - 392.0) for s_ in (-300.0, 300.0)]
    for (x, y) in gal: out.append(('gallery', x, y, zc + 72.0))
    out += [('gopura', tx + 540.0 - 60.0, ty, zc + 96.0), ('gopura', tx, ty + 480.0 - 60.0, zc + 96.0)]
    for nm, (gx, gy), side, kind in L.court_gates():
        if kind == 'water':
            py = gy + (L.RIVER_HW + 60.0) * (1 if side == 'e' else -1)
            out.append(('watergate', gx, py, float(GW(gx, py)[0]) + 90.0))
    for r in C.rows:
        m = r['model']
        if r['cls'] != 'prop_static': continue
        if m.endswith(('/hooch_a.vmdl', '/hooch_b.vmdl', '/hooch_c.vmdl')): out.append(('hooch', r['o'][0], r['o'][1], r['o'][2] + 10.0 + 58.0))
        elif m.endswith('/french_bunker.vmdl'): out.append(('bunker', r['o'][0], r['o'][1], r['o'][2] + 56.0))
    return [p for p in out if C.keep_ok([p[1]], [p[2]], foot=False)[0]]


def fx_and_sound(C):
    W = C.W
    rng = np.random.RandomState(1968)
    zw = L.WATER_Z
    rooms = interior_spots(C)
    STATS['rooms'] = len(rooms)
    # ---- sound first (its emitters are the most useful entities per slot): river, rooms, groves, swamp
    if PART_ON['sound']:
        k = 0
        xs = np.arange(L.FALL_X + 700.0, 5500.0, 800.0)
        for i, x in enumerate(xs):
            ry = float(L.river_y(x)); sg = 1.0 if i % 2 == 0 else -1.0
            for dy in (sg * (L.RIVER_HW + 30.0), -sg * (L.RIVER_HW + 30.0)):
                y = ry + dy
                if C.W.stone.hit(x, y, 40.0, zw - 10.0, zw + 90.0) or mesh_near(C, x, y, zw + 28.0, 40.0): continue
                if C.keep_ok([x], [y])[0] and add_snd(C, 'river', SND['river'], x, y, zw + 28.0, 'mv_atmos_snd_river_%d' % k, space=500.0):
                    k += 1; break
        n = 0
        for (kind, x, y, z) in rooms:
            if kind in ('gallery', 'gopura', 'watergate', 'bunker') and add_snd(C, 'drone', SND['drone'], x, y, z, 'mv_atmos_snd_drone_%d' % n, space=520.0): n += 1
            if n >= 6: break
        # groves: palm / bamboo / nypa clusters
        G_ = {}
        for r in C.rows:
            if r['cls'] == 'prop_static' and any(k_ in r['model'] for k_ in ('palm', 'bamboo', 'nypa')):
                key = (int(r['o'][0] // 500), int(r['o'][1] // 500)); G_.setdefault(key, []).append(r['o'][:2])
        n = 0
        for key, pts in sorted(G_.items(), key=lambda kv: -len(kv[1])):
            if len(pts) < 4 or n >= 4: break
            x, y = np.mean(pts, 0)
            if not C.keep_ok([x], [y])[0]: continue
            if add_snd(C, 'palms', SND['palms'], x, y, float(H(x, y)[0]) + 140.0, 'mv_atmos_snd_palms_%d' % n, space=1500.0): n += 1
        # swamp: the paddy fields' far corners, the oxbow, the east marsh
        sw = []
        for (x0, x1, y0, y1) in ((L.PADDY_X0, L.PADDY_X1, L.PADDY_YR0, L.PADDY_YR1), (L.PADDY2_X0, L.PADDY2_X1, L.PADDY2_YR0, L.PADDY2_YR1)):
            best = None
            for x in np.linspace(x0 + 120, x1 - 120, 7):
                for yr in np.linspace(y0 + 100, y1 - 100, 5):
                    y = float(L.river_y(x)) + yr
                    if not C.keep_ok([x], [y])[0]: continue
                    dfl = min(math.hypot(x - fx, y - fy) for fx, fy in C.flags)
                    if best is None or dfl > best[0]: best = (dfl, float(x), y)
            if best: sw.append(best[1:])
        ox = np.array(L.OXBOW, float); sw.append(tuple(ox.mean(0)))
        sw.append((L.MARSH_X0 + 200.0, float(L.river_y(L.MARSH_X0 + 200.0)) + L.BANK_W + 150.0))
        n = 0
        for (x, y) in sw:
            if C.keep_ok([x], [y])[0] and add_snd(C, 'swamp', SND['swamp'], x, y, float(H(x, y)[0]) + 50.0, 'mv_atmos_snd_swamp_%d' % n, space=900.0): n += 1
    if PART_ON['wind'] and C.ents < MAX_ENTS:
        from vmaplib import ent
        # (r3d review) global (windradius -1), so its place does not matter: kept off the flags / roads / bases like everything else
        wx, wy = next(((x_, y_) for r_ in np.arange(400.0, 4000.0, 200.0) for a_ in np.radians(np.arange(0.0, 360.0, 30.0))
                       for (x_, y_) in [(r_ * math.cos(a_), r_ * math.sin(a_))] if C.keep_ok([x_], [y_], pad=100.0, foot=False)[0]), (0.0, 0.0))
        ent('env_wind', (float(wx), float(wy), float(H(wx, wy)[0]) + 900.0), (0.0, C.yaw - 5.0, 0.0), group=W.group, targetname='mv_atmos_wind', **WIND)
        C.ents += 1; STATS['wind'] = 1
    if not PART_ON['fx']: return
    # ---- dust motes: rooms first, then under the temple / gopura shafts
    n = 0
    for (kind, x, y, z) in rooms:
        if n >= 9: break
        if add_fx(C, 'motes', FX['motes'], x, y, z, 'mv_atmos_motes_%d' % n, space=300.0): n += 1
    for (k_, x, y, zf) in list(C.points):
        if n >= MOTES_N: break
        if k_ != 'shaft': continue
        if PERF and C.shaft_kind.get((x, y)) != 'temple': continue     # (perf pass) motes under the jungle / river shafts are gone
        if add_fx(C, 'motes', FX['motes'], x, y, zf + 80.0, 'mv_atmos_motes_%d' % n, space=600.0): n += 1
    # ---- falling leaves under big crowns near play
    n = 0
    big = []
    for r in C.rows:
        m = r['model']
        if r['cls'] == 'prop_static' and ('banyan_large' in m or 'banyan_medium_0' in m) and '_roots' not in m and '_vines' not in m:
            x, y = r['o'][:2]
            dfl = min(math.hypot(x - fx, y - fy) for fx, fy in C.flags)
            rd, hw = L.road_dist(np.array([x]), np.array([y]))
            big.append((0 if 'large' in m else 1, min(dfl, 1.6 * float(rd[0] - hw[0]) + 300.0), x, y, r['o'][2], r['s'][2], m))
    big.sort(key=(lambda b: (b[1], b[0])) if PERF else None)     # (perf pass) the LEAVES_N crowns nearest play (round 3: large first)
    for (_, dd, x, y, z, s_, m) in big:
        if n >= LEAVES_N or dd > 2600.0: break
        for (ax, ay) in ((0.0, 0.0), (90.0, 0.0), (-90.0, 0.0), (0.0, 90.0), (0.0, -90.0)):     # under the crown, off the trunk
            px, py = x + ax + 60.0, y + ay + 60.0
            if not C.keep_ok([px], [py])[0]: continue
            hz = (520.0 if 'large' in m else 420.0) * s_
            if C.W.stone.hit(px, py, 64.0, z + 40.0, z + hz): continue
            if add_fx(C, 'leaves', FX['leaves'], px, py, z + min(hz, 520.0), 'mv_atmos_leaves_%d' % n, space=650.0): n += 1
            break
    # ---- fog: still water away from the lanes (both fade out past ~1,000-1,280 u from the camera)
    def fog_ok(x, y):
        if not C.keep_ok([x], [y])[0]: return False
        if min(math.hypot(x - fx, y - fy) for fx, fy in C.flags) < FOG_FLAG: return False
        if any(abs(x - fx_) < hl + FOG_FORD for fx_, hl in L.FORDS): return False
        if abs(x - L.BRIDGE_X) < FOG_FORD + 300.0 and abs(y - L.BRIDGE_Y) < 1200.0: return False
        if math.hypot(x - L.FALL_X, y - float(L.river_y(L.FALL_X))) < 1200.0: return False     # the falls have their own fog
        return True
    n = 0 if FOG_VOL else 99                         # (perf pass) off by default: n >= every cap below
    ox = np.array(L.OXBOW, float); oc = ox.mean(0)
    if FOG_VOL and fog_ok(*oc): n += add_fx(C, 'fog', FX['fog'], oc[0], oc[1], zw + 40.0, 'mv_atmos_fog_%d' % n)
    for x in (4700.0, 3900.0, -4300.0, -3600.0, -1600.0, 1400.0):
        y = float(L.river_y(x))
        if n >= 6: break
        if fog_ok(x, y) and add_fx(C, 'fog', FX['fog'] if x > 4000 else FX['fog_s'], x, y, zw + (40.0 if x > 4000 else 20.0), 'mv_atmos_fog_%d' % n, space=1400.0): n += 1
        if n >= 6: break
    for (x0, x1, y0, y1) in ((L.PADDY_X0, L.PADDY_X1, L.PADDY_YR0, L.PADDY_YR1), (L.PADDY2_X0, L.PADDY2_X1, L.PADDY2_YR0, L.PADDY2_YR1)):
        for x in np.linspace(x0 + L.PADDY_CELL_X / 2, x1 - L.PADDY_CELL_X / 2, 4):
            for yr in np.linspace(y0 + L.PADDY_CELL_Y / 2, y1 - L.PADDY_CELL_Y / 2, 3):
                if n >= 9: break
                y = float(L.river_y(x)) + yr
                if fog_ok(x, y) and add_fx(C, 'fog', FX['fog_s'], x, y, float(H(x, y)[0]) + 14.0, 'mv_atmos_fog_%d' % n, space=700.0): n += 1
    # ---- leaf gusts on open ridge tops
    xs = np.arange(-5200.0, 5200.0, 160.0); ys = np.arange(-4200.0, 4200.0, 160.0)
    X, Y = np.meshgrid(xs, ys, indexing='ij'); Z = H(X.ravel(), Y.ravel()).reshape(X.shape)
    from scipy.ndimage import uniform_filter, maximum_filter
    rel = Z - uniform_filter(Z, 9, mode='nearest')
    peak = (Z >= maximum_filter(Z, 5, mode='nearest') - 1e-3) & (rel > 45.0)
    J = L.jungle(X.ravel(), Y.ravel()).reshape(X.shape)
    cand = [(float(rel[i, j]), float(X[i, j]), float(Y[i, j]), float(Z[i, j])) for i, j in zip(*np.nonzero(peak & (J < 0.45)))]
    cand.sort(reverse=True)
    n = 0
    for (r_, x, y, z) in cand:
        if n >= 7: break
        if not C.keep_ok([x], [y])[0] or C.W.stone.hit(x, y, 80.0, z, z + 200.0): continue
        if add_fx(C, 'blow', FX['blow'], x, y, z + 70.0, 'mv_atmos_blow_%d' % n, space=1400.0, angles=(0.0, C.yaw, 0.0)): n += 1


# ---------------------------------------------------------------- (round 6) wet monsoon fx: drips, river mist, rain wetness
# PLAN_R5 R13 and PLAN_R6 V22, kept OUT of the perf pass's MAX_ENTS (its 40 is reached exactly on gen 7a): their own cap WET_MAX, and
# every one named mv_atmos_fog_* so the script's particle gate (src/10_util.js tickFxGate, CONFIG.FXGATE PREFIX) stops it while no
# living human is within 3,000 u, as it does the falls spray. MV_ATMOS_WET=0 turns all of it off (the map as after the perf pass);
# MV_ATMOS_DRIPS / _MIST / _RAINWET = 0 each part.
#   drips    particles/environment/water_drip_area_01_small (_fewer_drips on every other one) just under the eave line of a soffit
#            (a world-mesh face looking down 90-420 u over the floor under it: lintels, gopura passages, gallery roof edges) within
#            DRIP_WATER u of the river or the falls, and under big banyan limbs over still water (the oxbow, the marsh reach).
#   mist     particles/maps/gg_vietnam/vietnam_fog_ground on the low inner bank of the river's bends (the point bars, where cold air
#            pools at dawn), under the fog keep-outs (1,300 u off the flags, 700 off the fords, the bridge, the falls).
#   rainwet  only inside the rain tiles (mv_places.weather(): 800-u squares over the 5 flags and 2 bases): rain_puddle_ripples_small on
#            a puddle prop that has none within 48 u, and rain_single_drip_ground on the ground under two eave corners of each roofed hut
#            (hooch, camp hut, market stall, shrine, the FDC bunker, conex), at most RAIN_EAVE a tile. No terrain wetness (skink52: "too
#            shiny"). (r6 review: not rain_stream_01_impact: it and its children spawn at control point 1, which an info_particle_system
#            here never sets: research_valve_ref "avoid it unless we wire one". rain_single_drip_ground uses CP0 only.)
#   mist cap the perf audit (PERF_REPORT A2) keeps vietnam_fog_ground to 2: a new sheet only where at most FOG_GROUND_LOCAL of them
#            (the falls' own included) lie within FOG_GROUND_R (the script gate's radius) of every sheet near it, so no player has more
#            than 2 running round him; the sheets beside the falls are dropped. MV_ATMOS_MIST_LOCAL raises it knowingly.
#   seeding  mv_litter (round 6 V2, inside mv_overlay, before this) already put mv_atmos_fog_ripples_<n> on its rut puddles and counted
#            them in STATS['wet'], which build() clears: wet_fx re-counts every mv_atmos_fog_<kind>_<n> made so far, so the caps hold
#            over both and no name is used twice.
WET = ON and os.environ.get('MV_ATMOS_WET', '1') != '0'
WET_ON = {k: WET and os.environ.get('MV_ATMOS_' + k.upper(), '1') != '0' for k in ('drips', 'mist', 'rainwet')}
WET_MAX = 24                                  # all wet fx; per part below
WET_CAP = dict(drips=8, mist=3, ripples=5, eaves=8)
DRIP_WATER = 900.0                            # a soffit this near the river (past its half width) or the falls
DRIP_H = (90.0, 420.0)                        # the soffit's height over the floor under it
DRIP_SPACE = 320.0
RAIN_TILE = 400.0                             # mv_places.weather: c +- 400
RAIN_EAVE = 2                                 # stream impacts a tile
MIST_ALT = (-4300.0, -3600.0, -1600.0, 4700.0, 1400.0)     # after the bends: fx_and_sound's river fog stations
WFX = dict(drip='particles/environment/water_drip_area_01_small.vpcf', drip_f='particles/environment/water_drip_area_01_fewer_drips.vpcf',
           mist='particles/maps/gg_vietnam/vietnam_fog_ground.vpcf', ripple='particles/rain_fx/rain_puddle_ripples_small.vpcf',
           eave='particles/rain_fx/rain_single_drip_ground.vpcf')
FOG_GROUND_LOCAL = int(os.environ.get('MV_ATMOS_MIST_LOCAL', '2'))     # (r6 review) the perf audit's 2 vietnam_fog_ground, per gate radius
FOG_GROUND_R = 3000.0                                                  # CONFIG.FXGATE.RADIUS
ROOF_KEYS = ('/hooch_a.', '/hooch_b.', '/hooch_c.', '/camp_hut.', '/market_stall.', '/shrine.', '/fdc_bunker.', '/french_bunker.', '/conex.')


def add_wet(C, kind, effect, x, y, z, angles=(0.0, 0.0, 0.0)):
    """one gated wet emitter (name mv_atmos_fog_<kind>_<n>: the script's particle gate covers it); -> True when placed"""
    if C.wet >= WET_MAX or STATS.setdefault('wet', {}).get(kind, 0) >= WET_CAP[kind]: return False
    from vmaplib import ent
    nx_ = getattr(C, 'wet_next', {}); n = max(STATS['wet'].get(kind, 0), nx_.get(kind, 0)); nx_[kind] = n + 1
    ent('info_particle_system', (float(x), float(y), float(z)), angles, group=C.W.group, targetname='mv_atmos_fog_%s_%d' % (kind, n),
        effect_name=effect, start_active='1')
    C.wet += 1; C.points.append(('wet_' + kind, x, y, z))
    STATS['wet'][kind] = STATS['wet'].get(kind, 0) + 1
    return True


def wet_seed(C):
    """(r6 review) the wet fx other placers made before this build (mv_litter's rut-puddle ripples): counted in STATS['wet'] and C.wet,
    and C.wet_next past their highest index, so the caps cover them and no targetname repeats"""
    STATS['wet'] = {}; C.wet = 0; C.wet_next = {}
    for r in C.rows:
        if r['cls'] != 'info_particle_system' or not r['name'].startswith('mv_atmos_fog_'): continue
        rest = r['name'][len('mv_atmos_fog_'):]; kind, _, idx = rest.rpartition('_')
        if kind not in WET_CAP or not idx.isdigit(): continue
        STATS['wet'][kind] = STATS['wet'].get(kind, 0) + 1; C.wet += 1
        C.wet_next[kind] = max(C.wet_next.get(kind, 0), int(idx) + 1)
    STATS['wet_seeded'] = dict(STATS['wet'])


def _near_river(x, y, r):
    return abs(y - float(L.river_y(x))) < L.RIVER_HW + r or math.hypot(x - L.FALL_X, y - float(L.river_y(L.FALL_X))) < r + 400.0


def drip_spots(C):
    """[(score, x, y, z)] eave points of the down-facing world-mesh faces near the water"""
    if not len(C.T): return []
    T = C.T
    nrm = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); ar = 0.5 * np.linalg.norm(nrm, axis=1)
    nz = nrm[:, 2] / np.maximum(2 * ar, 1e-9)
    cen = T.mean(1)
    yr = np.abs(cen[:, 1] - np.asarray(L.river_y(cen[:, 0]), float))
    near = (yr < L.RIVER_HW + DRIP_WATER) | (np.hypot(cen[:, 0] - L.FALL_X, cen[:, 1] - float(L.river_y(L.FALL_X))) < DRIP_WATER + 400.0)
    m = (nz < -0.9) & (ar > 60.0) & near
    if not m.any(): return []
    D = T[m]
    # rasterise the soffits on a 16-u grid (their lowest z per cell), then the eave cells: a soffit cell with an open neighbour
    c = 16.0
    lo = D[:, :, :2].min(1); hi = D[:, :, :2].max(1)
    x0, y0 = lo.min(0) - 2 * c; x1, y1 = hi.max(0) + 2 * c
    nx_, ny_ = int((x1 - x0) / c) + 1, int((y1 - y0) / c) + 1
    Z = np.full((nx_, ny_), np.nan)
    for t in D:
        i0, j0 = int((t[:, 0].min() - x0) / c), int((t[:, 1].min() - y0) / c); i1, j1 = int((t[:, 0].max() - x0) / c), int((t[:, 1].max() - y0) / c)
        for i in range(i0, i1 + 1):
            for j in range(j0, j1 + 1):
                px, py = x0 + (i + 0.5) * c, y0 + (j + 0.5) * c
                a, b, d = t[0], t[1], t[2]
                v0, v1, v2 = b[:2] - a[:2], d[:2] - a[:2], np.array([px, py]) - a[:2]
                den = v0[0] * v1[1] - v1[0] * v0[1]
                if abs(den) < 1e-9: continue
                u = (v2[0] * v1[1] - v1[0] * v2[1]) / den; v = (v0[0] * v2[1] - v2[0] * v0[1]) / den
                if u < -0.05 or v < -0.05 or u + v > 1.05: continue
                z = a[2] + u * (b[2] - a[2]) + v * (d[2] - a[2])
                if np.isnan(Z[i, j]) or z < Z[i, j]: Z[i, j] = z
    has = ~np.isnan(Z)
    edge = np.zeros_like(has)
    for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        nb = np.roll(np.roll(has, di, 0), dj, 1)
        edge |= has & ~nb
    out = []
    for i, j in zip(*np.nonzero(edge)):
        x, y, z = x0 + (i + 0.5) * c, y0 + (j + 0.5) * c, float(Z[i, j])
        zf = C.floor_z(x, y, below=z - 20.0)
        if not DRIP_H[0] <= z - zf <= DRIP_H[1]: continue
        if not C.keep_ok([x], [y], foot=True)[0]: continue
        if C.W.stone.hit(x, y, 10.0, zf + 20.0, z - 12.0): continue        # stone between the soffit and the floor: not an open eave
        yr_ = abs(y - float(L.river_y(x)))
        out.append((yr_ + 0.3 * (z - zf), x, y, z - 6.0))
    out.sort()
    return out


def banyan_drips(C):
    """[(x, y, z)] under big banyan limbs over still water (the oxbow, the marsh reach)"""
    ox = np.array(L.OXBOW, float); out = []
    for r in C.rows:
        m = r['model']
        if r['cls'] != 'prop_static' or not ('banyan_large' in m or 'banyan_medium_0' in m) or '_roots' in m or '_vines' in m: continue
        x, y, z = r['o']
        for a in np.radians(np.arange(0.0, 360.0, 45.0)):
            px, py = x + 130.0 * math.cos(a), y + 130.0 * math.sin(a)
            still = (np.hypot(ox[:, 0] - px, ox[:, 1] - py).min() < 140.0 and float(H(px, py)[0]) < L.WATER_Z + 2.0) or \
                    (px > getattr(L, 'MARSH_X0', 1e9) and abs(py - float(L.river_y(px))) < L.RIVER_HW - 20.0)
            if not still: continue
            pz = z + 0.55 * 450.0 * r['s'][2]
            if pz - L.WATER_Z < 150.0 or not C.keep_ok([px], [py])[0]: continue
            out.append((px, py, pz)); break
    return out


def mist_spots(C):
    """[(x, y, z)] the low inner bank at the river's bends (dy/dx of the centre line changes sign), point bars first"""
    xs = np.arange(L.FALL_X + 600.0, 5600.0, 40.0)
    ry = np.asarray(L.river_y(xs), float); d = np.gradient(ry, xs); dd = np.gradient(d, xs)
    out = []
    for k in range(1, len(xs) - 1):
        if not (d[k - 1] * d[k + 1] < 0.0): continue
        x = float(xs[k]); side = 1.0 if dd[k] > 0 else -1.0          # the inner bank: toward the bend's centre of curvature
        for off in (L.RIVER_HW + 60.0, L.RIVER_HW + 120.0):
            y = float(ry[k]) + side * off
            g = float(H(x, y)[0])
            if g > L.WATER_Z + 40.0: continue                            # a low bank only
            out.append((g - L.WATER_Z, x, y, max(g, L.WATER_Z) + 10.0)); break
    out.sort()
    alt = []                                          # then the river fog stations (fx_and_sound's, off since the perf pass): their lower bank
    for x in MIST_ALT:
        for off in (L.RIVER_HW + 60.0, L.RIVER_HW + 120.0):
            b_ = []
            for side in (-1.0, 1.0):
                y = float(L.river_y(x)) + side * off; g = float(H(x, y)[0])
                if g <= L.WATER_Z + 40.0: b_.append((g - L.WATER_Z, x, y, max(g, L.WATER_Z) + 10.0))
            if b_: alt.append(min(b_)); break
    return [p[1:] for p in out] + [p[1:] for p in alt]


def fog_ok_(C, x, y):
    if not C.keep_ok([x], [y])[0]: return False
    if min(math.hypot(x - fx, y - fy) for fx, fy in C.flags) < FOG_FLAG: return False
    if any(abs(x - fx_) < hl + FOG_FORD for fx_, hl in L.FORDS): return False
    if abs(x - L.BRIDGE_X) < FOG_FORD + 300.0 and abs(y - L.BRIDGE_Y) < 1200.0: return False
    if math.hypot(x - L.FALL_X, y - float(L.river_y(L.FALL_X))) < 1200.0: return False
    return True


def rain_tiles():
    return [c for _, _, c in L.FLAGS] + [L.CT_BASE, L.T_BASE]


def wet_fx(C):
    W = C.W
    rng = np.random.RandomState(1969)
    if WET_ON['drips']:
        n = 0
        old_ = [r['o'] for r in C.rows if r['cls'] == 'info_particle_system' and 'water_drip' in r['fx']]     # the falls' own drips (mv_falls_fx)
        for (_, x, y, z) in drip_spots(C):
            if not C.spaced('wet_drips', x, y, DRIP_SPACE) or any(math.hypot(x - o[0], y - o[1]) < DRIP_SPACE for o in old_): continue
            if add_wet(C, 'drips', WFX['drip_f'] if n % 2 else WFX['drip'], x, y, z): n += 1
            if STATS.get('wet', {}).get('drips', 0) >= WET_CAP['drips'] - 2: break       # two left for the banyans over still water
        for (x, y, z) in banyan_drips(C):
            if C.spaced('wet_drips', x, y, DRIP_SPACE) and add_wet(C, 'drips', WFX['drip'], x, y, z): pass
    if WET_ON['mist']:
        fogs = [r['o'][:2] for r in C.rows if r['cls'] == 'info_particle_system' and 'vietnam_fog_ground' in r['fx']]     # the falls' pool fog

        def local_ok(x, y):
            F = fogs + [(x, y)]
            for (ax, ay) in F:
                if math.hypot(ax - x, ay - y) > FOG_GROUND_R: continue
                if sum(1 for (bx, by) in F if math.hypot(ax - bx, ay - by) <= FOG_GROUND_R) > FOG_GROUND_LOCAL: return False
            return True
        for (x, y, z) in mist_spots(C):
            if fog_ok_(C, x, y) and C.spaced('wet_mist', x, y, 1400.0):
                if not local_ok(x, y): STATS.setdefault('wet_rej', {})['mist: perf fog cap'] = STATS.get('wet_rej', {}).get('mist: perf fog cap', 0) + 1; continue
                if add_wet(C, 'mist', WFX['mist'], x, y, z, angles=(0.0, float(rng.uniform(0, 360)), 0.0)): fogs.append((x, y))
    if WET_ON['rainwet']:
        tiles = rain_tiles()
        fx_rip = [r for r in C.rows if r['cls'] == 'info_particle_system' and 'puddle_ripples' in r['fx']]
        for (cx, cy) in tiles:
            def inside(r): return abs(r['o'][0] - cx) < RAIN_TILE and abs(r['o'][1] - cy) < RAIN_TILE
            for r in C.rows:                                    # ripples on the tile's puddles that have none
                if r['cls'] != 'prop_static' or 'puddle' not in r['model'] or not inside(r): continue
                if any(math.hypot(q['o'][0] - r['o'][0], q['o'][1] - r['o'][1]) < 48.0 for q in fx_rip): continue
                if add_wet(C, 'ripples', WFX['ripple'], r['o'][0], r['o'][1], r['o'][2] + 1.0):
                    fx_rip.append(dict(o=r['o'])); break               # one a tile
            k = 0
            huts = [r for r in C.rows if r['cls'] in ('prop_static', 'prop_dynamic') and any(s in r['model'] for s in ROOF_KEYS) and inside(r)]
            for r in sorted(huts, key=lambda r: math.hypot(r['o'][0] - cx, r['o'][1] - cy)):
                try: lo, hi = W.B(r['model'])
                except Exception: continue
                s_ = r['s']; ya = math.radians(r['a'][1]); c_, s__ = math.cos(ya), math.sin(ya)
                cor = []
                for (u, v) in ((lo[0], lo[1]), (hi[0], lo[1]), (hi[0], hi[1]), (lo[0], hi[1])):
                    u = (u + (8.0 if u > 0 else -8.0)) * s_[0]; v = (v + (8.0 if v > 0 else -8.0)) * s_[1]
                    px, py = r['o'][0] + c_ * u - s__ * v, r['o'][1] + s__ * u + c_ * v
                    g = C.floor_z(px, py, below=r['o'][2] + 24.0)        # the floor the hut stands on (a bridge deck, a slab), not the terrain under it
                    if abs(g - r['o'][2]) > 30.0 or g < L.WATER_Z + 4.0: continue     # off its floor, or over water
                    cor.append((g, px, py))
                cor.sort()                                       # the lowest corners drain first
                for (g, px, py) in cor[:2]:
                    if k >= RAIN_EAVE: break
                    if C.W.stone.hit(px, py, 12.0, g, g + 60.0): continue
                    if add_wet(C, 'eaves', WFX['eave'], px, py, g + 1.0): k += 1
                if k >= RAIN_EAVE: break


def build(W):
    """-> stats dict (also mv_atmos.STATS)"""
    STATS.clear()
    if not ON:
        print('  atmos (round 3): off (MV_ATMOS=0)'); return dict(off=True)
    for m_ in (SHAFT, SHAFT_OWN):
        W.B.table[m_] = SHAFT_BOUNDS; W.B.cache.pop(m_, None)
        try:
            import mv_stock as S_
            S_.STOCK.setdefault(m_, SHAFT_BOUNDS)
        except Exception:
            pass
    if shaft_model() == SHAFT: print('  atmos: NOTE Valve\'s light-shaft card (white line at its foot); run mv_combatfx.py models before make_map.py for ours')
    C = Ctx(W)
    STATS['sun'] = (C.pitch, C.yaw)
    if PART_ON['shafts']: shafts(C)
    fx_and_sound(C)
    wet_seed(C)                          # (r6 review) mv_litter's ripples count (STATS was cleared above)
    if WET: wet_fx(C)                    # (r6) R13 / V22: after everything above (its own budget and RandomState: nothing above moves)
    STATS['cards'] = C.cards; STATS['entities'] = C.ents; STATS['wet_entities'] = C.wet
    STATS['lod0_tris'] = 2 * C.cards
    assert C.cards <= MAX_CARDS and C.ents <= MAX_ENTS and C.wet <= WET_MAX, STATS
    print('  atmos (round 3): %d shaft cards (%s spots), %d entities: fx %s, sound %s, wind %d; (r6) wet fx %d (gated) %s' % (
        C.cards, STATS.get('shaft_spots'), C.ents, STATS.get('fx'), STATS.get('sound'), STATS.get('wind', 0), C.wet, STATS.get('wet', {})))
    return dict(STATS)
