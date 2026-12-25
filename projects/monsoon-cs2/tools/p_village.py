"""Village and camp dressing: thatched hooches (3 sizes, one with a loft), the open-sided camp hut (T FDC), a small school, a
roadside shrine, a well, bamboo fences, rice baskets, water jars, a drying rack, haystacks, a pig pen, an ox cart, sampans, a fish
trap, a market stall, a propaganda board, punji stakes, a cook fire, a camouflage net. Origins on the ground, fronts to +x.
"""
import numpy as np
import geo
import mv_geo as MG
import mv_shaders as M
import shaders as S
import mv_tiles  # noqa: F401  (registers the generated tiling materials, e.g. mv_bamboo)
from noise import fbm


def bamboo_pole(p0, p1, r, seed, sides=8):
    return geo.tube([p0, ((np.asarray(p0) + np.asarray(p1)) / 2).tolist(), p1], r, sides=sides, mat='bamboo', part=geo.frame(seed=seed, tone=np.random.RandomState(int(abs(seed)) % (2 ** 31)).uniform(0.2, 0.9)))


FRINGE_S = 96.0      # units along the eave per tile of the CS2 thatch-edge texture (2048 x 512): a card is FRINGE_S / 4 deep


def fringe_card(p0, p1, down, depth, seed, nseg=None, face=None):
    """alpha-tested thatch-edge card hanging from the line p0-p1 along `down` (unit-ish), `depth` deep; uv laid for stock key
    v_thatch_edge (u along the edge at FRINGE_S units per tile, v 0 at the attached edge -> 1 at the straw tips); the tips sag"""
    p0 = np.asarray(p0, float); p1 = np.asarray(p1, float); dn = np.asarray(down, float); dn = dn / np.linalg.norm(dn)
    Lx = float(np.linalg.norm(p1 - p0))
    n = nseg or max(2, int(Lx / 24))
    t = np.linspace(0, 1, n + 1)
    P = np.zeros((n + 1, 3, 3))
    rng = np.random.RandomState(int(abs(seed)) % (2 ** 31))
    wob = fbm(t * Lx * 0.05, seed * 0.37, 0.0, 2, seed=int(abs(seed)) % 997)
    for j, f in enumerate((0.0, 0.5, 1.0)):
        P[:, j] = p0[None] + (p1 - p0)[None] * t[:, None] + dn[None] * depth * f * (1 + 0.12 * wob[:, None])
    m = geo.surface(P, 'thatch_fringe', geo.frame(seed=seed))
    if face is not None and (m.face_normals().sum(0) @ np.asarray(face, float)) < 0:   # front face toward the viewer side
        m.F = m.F[:, ::-1]; m.N = -m.N
    ou = rng.rand()
    m.T = np.stack([np.repeat(t * Lx / FRINGE_S + ou, 3), np.tile([0.0, 0.5, 0.995], n + 1)], 1)
    return m


ROOF_DROOP = 3.5     # (PT9 #9c) an old ridge sags this much at mid-span (0 at the gables)


def roof_droop(x, Lr):
    return -ROOF_DROOP * np.clip(1.0 - (2.0 * np.asarray(x, float) / Lr) ** 2, 0.0, 1.0)


def thatch_roof(L, W, ridge_z, eave_z, part, overhang=18, hip=False, lod=0, courses=4):
    """gabled thatch roof built the way it is laid: `courses` overlapping bundles of straw per slope, each tilted a little steeper
    than the roof so its butt end stands proud of the course below (a stepped silhouette), with a fringe of straw (alpha cards,
    CS2's de_ancient thatch edge) under every course line and the eaves, and a round ridge bundle. Surfaces use CS2's tiling thatch
    (stock key v_thatch, 1140 px/m) instead of the baked atlas (playtest 1, finding 16: 'flat brown plane').
    PT9 #9c (skink52: "some huts lack realistic detail"): each course was MG.plate, one rbox cell a face, so its fbm sag moved only the
    corners and every course was a ruler-flat plane. Now a subdivided slab (grid_slab) that really bends: the ridge sags to mid-span
    (ROOF_DROOP), each course bulges like a bundle, fbm lumps, and the eave's lower edge is ragged; the fringes follow the same
    displacement. Under it, bamboo rafters down each slope and an eave purlin; crossed ridge pegs with rattan bindings on top. The
    roof's profile (ridge, eave, overhang) is unchanged: the outer face stays inside roof_hulls' top line within 2 u."""
    m = geo.Mesh()
    sd = part['seed']
    span = W / 2 + overhang
    rise = ridge_z - eave_z
    slope_len = float(np.hypot(span, rise))
    Lr = L + 2 * overhang
    for s in (-1, 1):
        y0 = s * span
        down = np.array([0.0, s * span, -rise]) / slope_len            # down the slope, toward the eave
        u_ax = np.array([1.0, 0, 0])
        nrm = np.cross(u_ax, -down); nrm = nrm if nrm[2] > 0 else -nrm   # outward, up
        # courses from the ridge down: course c spans [c, c+1] / courses of the slope plus an overlap under the course above
        cl = (slope_len - 8.0) / courses                           # 8 u short: the proud butts and the fringe keep the old footprint
        for c in range(courses):
            top_d = max(0.0, c * cl - 10.0); bot_d = (c + 1) * cl
            lift = 3.0 + 2.5 * (c / max(courses - 1, 1))              # butt end stands proud of the course below
            top = np.array([0.0, 0.0, ridge_z]) + down * top_d + nrm * (0.5 * c)
            bot = np.array([0.0, 0.0, ridge_z]) + down * bot_d + nrm * (0.5 * c + lift)
            v = bot - top
            u = np.array([Lr, 0, 0])
            org = top - u / 2
            fr = geo.frame(R=np.stack([v / np.linalg.norm(v), u_ax, np.cross(v, u_ax) / np.linalg.norm(np.cross(v, u_ax))], 1), seed=sd + 17 * c + s)
            th = 5.0 + 1.5 * c
            amp = 1.6 * (0.3 + 0.7 * c / max(courses - 1, 1))
            last = c == courses - 1

            def disp(S_, T_, c=c, org=org, u=u, v=v, amp=amp, last=last):
                """offset of the course at (s along the ridge, t down the course): ridge sag, bundle bulge, fbm lumps, ragged eave"""
                base = org[None, None, :] + S_[..., None] * u + T_[..., None] * v
                x = base[..., 0]; y = base[..., 1]
                d = np.zeros(base.shape)
                d[..., 2] += roof_droop(x, Lr)
                d += nrm * (1.2 * np.sin(np.pi * T_))[..., None]
                d[..., 2] += amp * fbm(x * 0.03, y * 0.03 + c, 0.0, 3, seed=sd + 3 + c)
                rag = np.minimum((2.5 if last else 1.2) * fbm(x * 0.04, c * 1.7 + s, 0.3, 2, seed=sd + 11 + c), 0.4)   # ragged inward, not out (bounds)
                d += down * (rag * T_ ** 4)[..., None]
                return d
            nu = (3 if lod else max(6, int(Lr / 28.0)))
            slab = grid_slab(lambda S_, T_: org + S_[..., None] * u + T_[..., None] * v + nrm * th + disp(S_, T_), nu, 3 if not lod else 2,
                             lambda S_, T_: np.broadcast_to(-nrm * th, S_.shape + (3,)).copy(), 'thatch', fr)
            m.add(slab)
            # straw butts under the course line: cards hanging from the course's (displaced) lower edge
            e0 = bot - u / 2 + nrm * (th - 0.5); e1 = bot + u / 2 + nrm * (th - 0.5)
            hang = (down * 0.25 + np.array([0, 0, -0.95])) if last else (down * 0.95 - nrm * 0.12)
            depth = FRINGE_S / 4 * (0.8 if last else 0.7)
            layers = [(0.0, 1.0, sd * 31 + c * 7 + s)] + ([(3.0, 1.1, sd * 37 + s)] if last else [])   # the eave: a second, deeper layer
            for back, dk, fs in layers:
                fc = fringe_card(e0 - nrm * back, e1 - nrm * back, hang, depth * dk, fs, nseg=max(2, int(Lr / 48.0)) if lod else None, face=nrm)
                sx_ = np.clip((fc.V[:, 0] - org[0]) / Lr, 0, 1)
                fc.V += disp(sx_[:, None], np.ones((len(sx_), 1)))[:, 0]
                m.add(fc)
        # rake (gable) edges: a short fringe down each verge
        for sx in (-1, 1):
            xg = sx * (L / 2 + overhang - 1)
            r0 = np.array([xg, 0.0, ridge_z + 4]); r1 = np.array([xg, y0, eave_z])
            m.add(fringe_card(r0, r1, (sx * 0.25, 0, -1.0), FRINGE_S / 4 * 0.5, sd * 41 + sx + 3 * s, nseg=6, face=(sx, 0, 0)))
        # the frame under the slope: bamboo rafters from the ridge to the eave (their tails show under it) and an eave purlin under them
        und = -nrm
        if not lod:
            for k, x in enumerate(np.linspace(-L / 2 - overhang + 9.0, L / 2 + overhang - 9.0, max(4, int(round(Lr / 44.0))) + 1)):
                dz = float(roof_droop(x, Lr))
                a = np.array([x, s * 8.0, ridge_z - 8.0 * rise / span]) + und * 2.0 + (0, 0, dz)
                b = np.array([x, s * (span - 3.0), eave_z + 3.0 * rise / span]) + und * 2.0 + (0, 0, dz)
                m.add(bamboo_pole(a, b, 1.6, sd + 500 + 13 * k + s, sides=6))
        xs_ = np.linspace(-L / 2 - overhang + 3.0, L / 2 + overhang - 3.0, 5)
        yp = s * (span - 12.0); zp = ridge_z - (span - 12.0) * rise / span
        m.add(bamboo_path([np.array([x, yp, zp + float(roof_droop(x, Lr))]) + und * (5.6 if not lod else 2.4) for x in xs_], 2.2, sd + 600 + s, sides=6 if lod else 8))
    # ridge cap: a round bundle along the ridge (sagging with it), straw wrapped over it, with a fringe each side
    xr_ = np.linspace(-Lr / 2, Lr / 2, 7)
    m.add(geo.tube([(x, 0, ridge_z + 6 + float(roof_droop(x, Lr))) for x in xr_], 9.0, sides=12,
                   mat='thatch_ridge', part=geo.frame(R=geo.rot('z', 90), seed=sd + 9)))
    for s in (-1, 1):
        fc = fringe_card((-Lr / 2, s * 6, ridge_z + 9), (Lr / 2, s * 6, ridge_z + 9), (0, s * 0.8, -0.6), FRINGE_S / 4 * 0.7, sd * 43 + s, face=(0, s * 0.6, 0.8))
        fc.V[:, 2] += roof_droop(fc.V[:, 0], Lr); m.add(fc)
    if not lod:
        # crossed split-bamboo pegs pinning the ridge bundle every ~38 u, each pair bound to the bundle with a rattan ring
        npg = max(3, int(round((Lr - 30.0) / 38.0)))
        for k, x in enumerate(np.linspace(-Lr / 2 + 15.0, Lr / 2 - 15.0, npg)):
            zc = ridge_z + 6 + float(roof_droop(x, Lr))
            for sg in (-1, 1):
                m.add(bamboo_pole((x, -sg * 13.0, zc - 11.0), (x + 0.6 * sg, sg * 5.0, zc + 15.0), 1.1, sd + 700 + 7 * k + sg, sides=5))
            m.add(MG.cyl((x - 0.8, 0, zc), (x + 0.8, 0, zc), 9.5, 'rope', geo.frame(seed=sd + 800 + k), sides=12))
    return m

DOOR_H = 78.0      # overhaul 2: was 70, under the 72-u standing player: every hut door had to be crouched through
DOOR_W = 56.0      # collision track (16 Dec 2026): was 44. A player is a 32 x 32 box that stays square to the WORLD axes, so a door turned 45
                   # degrees needs 32 * (cos + sin) = 45.3 u: a 44-u door at a yaw of 40 blocked everyone (check_play 12 door walk)


def wattle_wall(x0, x1, y, z0, z1, part, seed, door=None, window=None):
    """woven bamboo matting wall between x0..x1 at y, from z0..z1; door/window: (x centre, width[, sill, height]) openings"""
    m = geo.Mesh()
    pan = MG.plate((x0, y, z0), (x1 - x0, 0, 0), (0, 0, z1 - z0), 'wattle', part, thick=1.6)
    cen_pred = []
    if door: cen_pred.append(lambda c, d=door: (np.abs(c[:, 0] - d[0]) < d[1] / 2) & (c[:, 2] < z0 + DOOR_H))
    if window: cen_pred.append(lambda c, w=window: (np.abs(c[:, 0] - w[0]) < w[1] / 2) & (c[:, 2] > w[2]) & (c[:, 2] < w[2] + w[3]))
    # the plate is a box; openings are made by splitting into strips: simpler = build strips
    m = geo.Mesh()
    strips = [(x0, x1)]
    cuts = []
    if door: cuts.append((door[0] - door[1] / 2, door[0] + door[1] / 2, z0, z0 + DOOR_H))
    if window: cuts.append((window[0] - window[1] / 2, window[0] + window[1] / 2, window[2], window[2] + window[3]))
    xs = sorted({x0, x1} | {c[0] for c in cuts} | {c[1] for c in cuts})
    for a, b in zip(xs[:-1], xs[1:]):
        cut = next((c for c in cuts if c[0] <= a and c[1] >= b), None)
        if cut is None:
            m.add(MG.plate((a, y, z0), (b - a, 0, 0), (0, 0, z1 - z0), 'wattle', part, thick=1.6))
        else:
            if cut[2] > z0: m.add(MG.plate((a, y, z0), (b - a, 0, 0), (0, 0, cut[2] - z0), 'wattle', part, thick=1.6))
            if cut[3] < z1: m.add(MG.plate((a, y, cut[3]), (b - a, 0, 0), (0, 0, z1 - cut[3]), 'wattle', part, thick=1.6))
    return m


def roof_hulls(L, W, ridge_z, eave_z, overhang, thick=10.0):
    """the two slopes of a gabled thatch roof (thatch_roof's geometry) as two convex slabs: the top through the ridge bundle and the
    eave, `thick` under it. The old roof hull was one box from the eave to over the ridge, so the air above both slopes and past the
    eaves was solid (grenades and players stopped on nothing)"""
    span = W / 2 + overhang; xr = L / 2 + overhang
    out = []
    for s in (-1, 1):
        top = [(0.0, ridge_z + 12.0), (s * span, eave_z + 2.0)]
        pts = []
        for x in (-xr, xr):
            for (y, z) in top: pts += [(x, y, z), (x, y, z - thick)]
        out.append(np.array(pts, float))
    return out


def hut_hulls(L, W, wall_h, floor_z=10.0, door_w=44.0, overhang=22.0, ridge_k=0.42, loft=False, table=True, wall_t=4.0):
    """hooch collision that follows the hut (overhaul 2, skink52: "collision around the buildings near flag A is dodgy"): the old hull
    was a solid box over the whole hut and another over the roof, so the door and the inside were solid and the walls stood out at the
    stilts. Now: the raised floor (stilts included, nobody crawls under), four wattle walls as slabs with the +x door open (DOOR_H x
    door_w), the gable ends, the two roof slopes, the low table, the loft floor of hooch_c. The windows stay solid (40 x 30: no player
    fits). Every piece is convex."""
    top = floor_z + wall_h; ridge_z = top + W * ridge_k; eave_z = top - 6.0
    x0, x1, y0, y1 = -L / 2, L / 2, -W / 2, W / 2
    h = [MG.pts_box(x0, y0, -4.0, x1, y1, floor_z)]                                     # floor + stilts
    h.append(MG.pts_box(x0, y0, floor_z, x0 + wall_t, y1, top + 8.0))                    # back wall
    h.append(MG.pts_box(x0, y0, floor_z, x1, y0 + wall_t, top + 8.0))                    # side walls
    h.append(MG.pts_box(x0, y1 - wall_t, floor_z, x1, y1, top + 8.0))
    dz = floor_z + DOOR_H
    h.append(MG.pts_box(x1 - wall_t, y0, floor_z, x1, -door_w / 2, top + 8.0))           # front wall, either side of the door
    h.append(MG.pts_box(x1 - wall_t, door_w / 2, floor_z, x1, y1, top + 8.0))
    h.append(MG.pts_box(x1 - wall_t, -door_w / 2, dz, x1, door_w / 2, top + 8.0))        # lintel
    for sx in (-1, 1):                                                                   # gable triangles
        xa, xb = (x0, x0 + wall_t) if sx < 0 else (x1 - wall_t, x1)
        h.append(np.array([(x, y, z) for x in (xa, xb) for (y, z) in ((y0, top), (y1, top), (0.0, ridge_z))], float))
    h += roof_hulls(L, W, ridge_z, eave_z, overhang)
    if table: h.append(MG.pts_box(-20, 10, floor_z, 30, 50, floor_z + 20))
    if loft: h.append(MG.pts_box(x0 + 4, y0 + 4, top - 2, -10, y1 - 4, top + 2))
    return h


SKIRT_H = 18.0       # (PT9 #9c) the mud-daub skirt round a hut's wall foot
DOOR_CLEAR = 16.0    # PT9: wall dressing (skirt, battens) stops this far from each side of a hut door (collision, see hut_dress)


def hut_dress(L, W, wall_h, floor_z, p, seed, lod=0, window_xs=(), door=True):
    """(PT9 #9c) what made the hooches read as clean CG boxes, added outside the walls (L x W, walls at -+(L/2-2) / -+(W/2-2)):
    a mud-daub skirt round the wall foot (baked _mud_daub, not the stock reed: the stock map replaced the old mud band), two
    split-bamboo battens per face lashed at the posts, a bamboo door frame with a rolled woven mat over the lintel, and a woven
    shutter propped open over each window. The 56 x 78 door opening and the 40 x 30 windows are unchanged."""
    m = geo.Mesh()
    rng = np.random.RandomState(seed + 900)
    sp = geo.frame(seed=seed + 901, z0=floor_z)
    zt = floor_z + SKIRT_H
    hd = DOOR_W / 2
    # skirt: 0.6 u thick, 0.25 u off the wall faces (long walls: faces at y +(W/2-2) and -(W/2-0.4); back x -(L/2-2); front x L/2-0.4)
    for s, yf in ((1, W / 2 - 2.0), (-1, -W / 2 + 0.4)):
        y0 = yf + s * 0.25
        m.add(MG.box(-L / 2 + 1.2, y0, floor_z - 1.0, L / 2 - 1.2, y0 + s * 0.6, zt, 'mud_daub', sp, r=0.2))
    xb = -L / 2 + 2.0 - 0.25
    m.add(MG.box(xb - 0.6, -W / 2 + 1.0, floor_z - 1.0, xb, W / 2 - 1.0, zt, 'mud_daub', sp, r=0.2))
    xf = L / 2 - 0.4 + 0.25
    # (the front skirt and battens stop DOOR_CLEAR short of the opening: a piece proud of the wall beside the doorway is merged by the
    # fitted hulls into the floor or head piece, which then reaches 3-6 u into the doorway; PT9 #9c measured 72 u of standing room)
    for (ya, yb) in (((-W / 2 + 1.0, -hd - DOOR_CLEAR), (hd + DOOR_CLEAR, W / 2 - 1.0)) if door else ((-W / 2 + 1.0, W / 2 - 1.0),)):
        m.add(MG.box(xf, ya, floor_z - 1.0, xf + 0.6, yb, zt, 'mud_daub', sp, r=0.2))
    if not lod:
        # battens: split bamboo across each face at +28 and +60, broken round the window and the door, lashed at the posts
        for zb_ in (floor_z + 28.0, floor_z + 60.0):
            for s, yf in ((1, W / 2 - 2.0), (-1, -W / 2 + 0.4)):
                yb_ = yf + s * 1.5
                cuts = [(-L / 2 + 3.0, L / 2 - 3.0)]
                for wx in window_xs:
                    if floor_z + 38.0 < zb_ < floor_z + 72.0 and (wx * s) > 0:
                        cuts = [(-L / 2 + 3.0, wx - 22.0), (wx + 22.0, L / 2 - 3.0)]
                for (a, b) in cuts:
                    m.add(bamboo_pole((a, yb_, zb_ + rng.uniform(-0.5, 0.5)), (b, yb_, zb_ + rng.uniform(-0.5, 0.5)), 1.4, seed + 910 + int(a) + int(zb_), sides=6))
                for xp in (-L / 2 + 4.0, 0.0, L / 2 - 4.0):
                    if any(a < xp < b for (a, b) in cuts):
                        m.add(MG.cyl((xp - 1.0, yb_, zb_), (xp + 1.0, yb_, zb_), 1.9, 'rope', geo.frame(seed=seed + 920 + int(xp)), sides=7))
            m.add(bamboo_pole((xb - 1.5, -W / 2 + 3.0, zb_), (xb - 1.5, W / 2 - 3.0, zb_ + rng.uniform(-0.6, 0.6)), 1.4, seed + 930 + int(zb_), sides=6))
            if door and zb_ < floor_z + DOOR_H:
                for (a, b) in ((-W / 2 + 3.0, -hd - DOOR_CLEAR), (hd + DOOR_CLEAR, W / 2 - 3.0)):
                    m.add(bamboo_pole((xf + 2.1, a, zb_), (xf + 2.1, b, zb_ + rng.uniform(-0.5, 0.5)), 1.4, seed + 940 + int(a) + int(zb_), sides=6))
            elif door:
                m.add(bamboo_pole((xf + 2.1, -W / 2 + 3.0, zb_), (xf + 2.1, W / 2 - 3.0, zb_), 1.4, seed + 945 + int(zb_), sides=6))
    if door:
        # door head: a lintel board flat on the wall face over the 56-u opening and a rolled mat above it tied at two points. No jambs:
        # anything proud of the wall beside the opening gets merged by the fitted hulls (tol 4) into the floor or the head piece, which
        # then reach 4-6 u into the doorway (round jamb poles: 72.5 u of standing room under DOOR_H 78; flat jamb boards: the floor
        # hull rose 4.5 u). With the head alone the doorway keeps the old 76-78 u.
        xj = xf + 2.4
        fp = geo.frame(seed=seed + 950, tone=0.4)
        m.add(MG.box(xf - 0.2, -hd - 7.0, floor_z + DOOR_H + 0.4, xf + 1.6, hd + 7.0, floor_z + DOOR_H + 5.6, 'wood_dark', fp, r=0.4))
        zr_ = floor_z + DOOR_H + 9.4
        m.add(geo.tube([(xj + 1.2, -hd - 1.0, zr_), (xj + 1.6, 0.0, zr_ - 0.4), (xj + 1.2, hd + 1.0, zr_)], 4.5, sides=8 if lod else 12, mat='wattle',
                       part=geo.frame(R=geo.rot('z', 90), seed=seed + 954)))
        if not lod:
            for yt in (-hd + 8.0, hd - 8.0):
                m.add(MG.cyl((xj + 1.4, yt - 0.7, zr_), (xj + 1.4, yt + 0.7, zr_), 5.0, 'rope', geo.frame(seed=seed + 955), sides=10))
    for wx in window_xs:
        # a woven shutter hinged at the window head, propped a little open (20 degrees) on stays
        # (PT9 review: propped 55 degrees it stood 26 u off the wall at chest height and its fitted hulls (tol 2) closed the wedge under it,
        # 10.4-13 u from anything drawn: check_play 12 FAILED on hooch_a/b/c, and the shutters added snags beside the walls. At 20 degrees
        # the wedge is 11 u deep at most, too narrow for hull_fit's 12-u reach ball and within 6 u of the wall or the shutter everywhere)
        s = 1 if wx > 0 else -1
        yf = (W / 2 - 2.0) if s > 0 else (-W / 2 + 0.4)
        zh = floor_z + 71.0; a = np.radians(20.0)
        dv = np.array([0.0, s * np.sin(a), -np.cos(a)]) * 32.0
        p0 = np.array([wx - 21.0, yf + s * 0.6, zh])
        m.add(MG.plate(p0, (42.0, 0, 0), dv, 'wattle', geo.frame(seed=seed + 960 + s), thick=1.2))
        m.add(bamboo_pole(p0 + (0, 0, 0.6), p0 + (42.0, 0, 0.6), 1.1, seed + 963 + s, sides=6))                                     # hinge pole
        m.add(bamboo_pole(p0 + dv + (2.0, 0, 0), p0 + dv + (40.0, 0, 0), 0.9, seed + 964 + s, sides=5))                            # stiffener
        # (PT9 review: a stay at each end of the shutter and split-bamboo bars across the window, so the fitted hull that fills the
        # shutter's wedge has a drawn surface behind it, not the open window; the window was solid in collision already)
        for xs_ in (wx - 18.0, wx + 18.0):
            m.add(bamboo_pole((xs_, yf + s * 1.0, floor_z + 40.5), (xs_, yf + s * (np.sin(a) * 32.0 - 0.8), zh - np.cos(a) * 32.0 + 0.8), 0.8,
                              seed + 965 + s + int(xs_), sides=5))
        for k, xb_ in enumerate(np.linspace(wx - 16.0, wx + 16.0, 6)):
            m.add(bamboo_pole((xb_, yf - s * 0.8, floor_z + 39.0), (xb_, yf - s * 0.8, floor_z + 71.0), 0.9, seed + 970 + 7 * k + s, sides=5))
    return m


def hooch(lod=0, seed=91, L=220, W=160, wall_h=84, loft=False, open_front=False):
    """thatched hut on a low bamboo frame: wattle walls, a door on +x, a window each side, raised floor of split bamboo"""
    rng = np.random.RandomState(seed)
    p = geo.frame(seed=seed, tone=0.5)
    m = geo.Mesh()
    floor_z = 10.0
    # floor platform and short stilts
    m.add(MG.box(-L / 2, -W / 2, floor_z - 4, L / 2, W / 2, floor_z, 'bamboo_floor', p))
    for xx in np.linspace(-L / 2 + 8, L / 2 - 8, 4):
        for yy in np.linspace(-W / 2 + 8, W / 2 - 8, 3):
            m.add(MG.cyl((xx, yy, -40), (xx, yy, floor_z - 4), 3.0, 'wood_dark', p, sides=6))   # to -40: a hut lifted on a slope (mv_places.hut_floor) shows no gap
    # posts and beams
    posts = [(sx * (L / 2 - 4), sy * (W / 2 - 4)) for sx in (-1, 1) for sy in (-1, 1)] + [(0, sy * (W / 2 - 4)) for sy in (-1, 1)]
    for k, (xx, yy) in enumerate(posts):
        m.add(bamboo_pole((xx, yy, floor_z), (xx, yy, wall_h + floor_z + 2), 3.4, seed + k))
    for sy in (-1, 1):
        m.add(bamboo_pole((-L / 2 - 10, sy * (W / 2 - 4), wall_h + floor_z), (L / 2 + 10, sy * (W / 2 - 4), wall_h + floor_z), 3.0, seed + 20 + sy))
    ridge_z = wall_h + floor_z + W * 0.42
    m.add(bamboo_pole((-L / 2 - 14, 0, ridge_z - 4), (L / 2 + 14, 0, ridge_z - 4), 3.2, seed + 30))
    for sx in (-1, 1):   # king posts under the ridge
        m.add(bamboo_pole((sx * (L / 2 - 4), 0, wall_h + floor_z), (sx * (L / 2 - 4), 0, ridge_z - 6), 3.0, seed + 40 + sx))
    # walls
    if not open_front:
        m.add(wattle_wall(-L / 2 + 2, L / 2 - 2, -W / 2 + 2, floor_z, wall_h + floor_z, p, seed, window=(-L / 4, 40, floor_z + 40, 30)))
        m.add(wattle_wall(-L / 2 + 2, L / 2 - 2, W / 2 - 2, floor_z, wall_h + floor_z, p, seed, window=(L / 4, 40, floor_z + 40, 30)))
        back = wattle_wall(-W / 2 + 2, W / 2 - 2, 0, floor_z, wall_h + floor_z, p, seed); back.transform(geo.rot('z', 90), (-L / 2 + 2, 0, 0)); m.add(back)
        front = wattle_wall(-W / 2 + 2, W / 2 - 2, 0, floor_z, wall_h + floor_z, p, seed, door=(0, DOOR_W)); front.transform(geo.rot('z', 90), (L / 2 - 2, 0, 0)); m.add(front)
        # gable infill (wattle triangles)
        for sx in (-1, 1):
            tri = geo.prism([(-W / 2 + 2, wall_h + floor_z), (W / 2 - 2, wall_h + floor_z), (0, ridge_z - 2)], -0.8, 0.8, 'wattle', p)
            tri.transform(geo.rot('z', 90), (sx * (L / 2 - 3), 0, 0)); m.add(tri)
        m.add(hut_dress(L, W, wall_h, floor_z, p, seed, lod, window_xs=(-L / 4, L / 4)))      # PT9 #9c: skirt, battens, door frame, shutters
    # roof
    m.add(thatch_roof(L, W, ridge_z, wall_h + floor_z - 6, dict(seed=seed), overhang=22, lod=lod))
    # inside: sleeping mat, a low table, a lamp; the loft (second floor on the back half) if asked
    ip = geo.frame(seed=seed + 50)
    m.add(MG.box(-L / 2 + 20, -W / 2 + 14, floor_z, -L / 2 + 90, -W / 2 + 60, floor_z + 2.5, 'mat', ip))
    m.add(MG.box(-20, 22, floor_z, 30, 58, floor_z + 20, 'wood_dark', ip))      # low table, clear of the door lane (|y| < 22 + a box turned 45)
    for (xx, yy) in ((-18, 24), (28, 24), (-18, 56), (28, 56)):
        m.add(MG.cyl((xx, yy, floor_z), (xx, yy, floor_z + 20), 1.2, 'wood_dark', ip, sides=5))
    if loft:
        m.add(MG.box(-L / 2 + 4, -W / 2 + 4, floor_z + wall_h - 2, -10, W / 2 - 4, floor_z + wall_h + 2, 'bamboo_floor', ip))
        # (overhaul 3 fix pass) no ladder: it could not be climbed (no ladder volume; 82 u up to the loft) and its fitted rail / rung hulls
        # snagged players and left 6 u to the table. A storage loft over the back half, its ladder taken away
    m.recompute_normals(angle=50)
    return m


def camp_hut(lod=0, seed=92):
    """open-sided thatched shelter (the T FDC / briefing hut): six posts, thatch roof, a low bamboo wall on three sides, earth floor"""
    p = geo.frame(seed=seed, tone=0.4)
    m = geo.Mesh()
    L, W, H = 260, 180, 92
    for xx in (-L / 2 + 6, 0, L / 2 - 6):
        for sy in (-1, 1):
            m.add(bamboo_pole((xx, sy * (W / 2 - 6), 0), (xx, sy * (W / 2 - 6), H), 3.8, seed + int(xx) + sy))
    for sy in (-1, 1): m.add(bamboo_pole((-L / 2 - 12, sy * (W / 2 - 6), H - 2), (L / 2 + 12, sy * (W / 2 - 6), H - 2), 3.2, seed + 20 + sy))
    ridge_z = H + W * 0.38
    m.add(bamboo_pole((-L / 2 - 16, 0, ridge_z - 4), (L / 2 + 16, 0, ridge_z - 4), 3.2, seed + 30))
    for sx in (-1, 1): m.add(bamboo_pole((sx * (L / 2 - 6), 0, H - 4), (sx * (L / 2 - 6), 0, ridge_z - 6), 3.0, seed + 40 + sx))
    m.add(thatch_roof(L, W, ridge_z, H - 8, dict(seed=seed), overhang=26, lod=lod))
    for sy in (-1, 1):   # half-height wattle on the long sides and the back
        m.add(wattle_wall(-L / 2 + 8, L / 2 - 8, sy * (W / 2 - 6), 0, 44, p, seed + sy))
    back = wattle_wall(-W / 2 + 8, W / 2 - 8, 0, 0, 44, p, seed + 5); back.transform(geo.rot('z', 90), (-L / 2 + 6, 0, 0)); m.add(back)
    # PT9 #9c: the mud-daub skirt along the half walls' foot (long walls: faces at y +(W/2-6) and -(W/2-4.4); back x -(L/2-6))
    sp = geo.frame(seed=seed + 901, z0=0.0)
    for s_, yf in ((1, W / 2 - 6.0), (-1, -W / 2 + 4.4)):
        m.add(MG.box(-L / 2 + 7.2, yf + s_ * 0.25, -1.0, L / 2 - 7.2, yf + s_ * 0.85, SKIRT_H, 'mud_daub', sp, r=0.2))
    m.add(MG.box(-L / 2 + 5.15, -W / 2 + 7.2, -1.0, -L / 2 + 5.75, W / 2 - 7.2, SKIRT_H, 'mud_daub', sp, r=0.2))
    # a bench along the back, a hanging lamp
    m.add(MG.box(-L / 2 + 14, -60, 0, -L / 2 + 34, 60, 18, 'wood_dark', p))
    m.add(MG.cyl((20, 0, ridge_z - 8), (20, 0, ridge_z - 40), 0.5, 'rope', p, sides=4))
    m.add(MG.lathe_x([(0, 0), (5, 0), (6, 6), (4, 12), (2, 16), (0, 16)], 'gunsteel', sides=10, part=p).transform(geo.rot('y', -90), (20, 0, ridge_z - 56)))
    m.recompute_normals(angle=50)
    return m


def camp_hut_hulls(L=260.0, W=180.0, H=92.0):
    """overhaul 2 hull audit (57 % of the old hull surface floated): the old set had a 10-u slab over the whole earth floor (an invisible
    step into a hut that has no floor) and one box from the eaves to over the ridge. Now: the three half walls, the bench, the six
    posts and the two roof slopes (camp_hut's own numbers)"""
    h = [MG.pts_box(-L / 2 + 2, -W / 2 + 2, 0, L / 2 - 2, -W / 2 + 10, 46), MG.pts_box(-L / 2 + 2, W / 2 - 10, 0, L / 2 - 2, W / 2 - 2, 46),
         MG.pts_box(-L / 2 + 2, -W / 2 + 10, 0, -L / 2 + 10, W / 2 - 10, 46), MG.pts_box(-L / 2 + 14, -60, 0, -L / 2 + 34, 60, 18)]
    for xx in (-L / 2 + 6, 0, L / 2 - 6):
        for sy in (-1, 1):
            h.append(MG.pts_box(xx - 4, sy * (W / 2 - 6) - 4, 0, xx + 4, sy * (W / 2 - 6) + 4, H))
    return h + roof_hulls(L, W, H + W * 0.38, H - 8, 26)


def school(lod=0, seed=93):
    """small plastered-brick village school with a tin roof, a bell on a post, shuttered windows; door on +x; bomb-damaged corner"""
    p = geo.frame(seed=seed, tone=0.5)
    m = geo.Mesh()
    L, W, H = 300, 200, 110
    walls = MG.box(-L / 2, -W / 2, 0, L / 2, W / 2, H, 'plaster', p, r=1.0)
    # openings: door (+x) and four windows cut by removing faces and adding reveals
    MG.remove_faces(walls, lambda c: ((c[:, 0] > L / 2 - 1) & (np.abs(c[:, 1]) < 26) & (c[:, 2] < 84)) |
                    ((np.abs(c[:, 1]) > W / 2 - 1) & (np.abs(np.abs(c[:, 0]) - 80) < 24) & (c[:, 2] > 44) & (c[:, 2] < 90)))
    m.add(walls)
    # interior box (dark) so openings don't show the void
    m.add(MG.box(-L / 2 + 6, -W / 2 + 6, 0, L / 2 - 6, W / 2 - 6, H - 6, 'interior_dark', p, r=0.5))
    for sy in (-1, 1):
        for sx in (-1, 1):
            xx = sx * 80
            m.add(MG.box(xx - 26, sy * (W / 2 - 3), 42, xx + 26, sy * (W / 2 + 2), 46, 'plaster', p))              # sills
            m.add(MG.plate((xx - 24, sy * (W / 2 + 2.2), 46), (22, 0, 0), (0, 0, 42), 'shutter', p, thick=1.2))    # shutters (one closed, one open)
            m.add(MG.plate((xx + 2, sy * (W / 2 + 2.2), 46), (22, 0, 0) if sx < 0 else (0, sy * 22, 0), (0, 0, 42), 'shutter', p, thick=1.2))
    # the door is shut (collision track, 16 Dec 2026): it was a dark card across the opening with a leaf swung open, which read as a way
    # in and was solid. Now two closed plank leaves in a frame, a bar across them and a padlock: clearly not a way in
    m.add(MG.box(L / 2 - 2, -26, 0, L / 2 + 0.5, 26, 84, 'interior_dark', p))                                    # backing (no void)
    for s_ in (-1, 1):
        m.add(MG.plate((L / 2 + 0.6, 0 if s_ > 0 else -25.6, 0.5), (0, 25.6, 0), (0, 0, 82.5), 'shutter', p, thick=1.6))   # leaves
        m.add(MG.box(L / 2 + 0.5, s_ * 26 - 1.5 - (0 if s_ > 0 else 0), 0, L / 2 + 3.5, s_ * 26 + 1.5, 86, 'wood_dark', p))  # jambs
    m.add(MG.box(L / 2 + 0.5, -27.5, 84, L / 2 + 3.5, 27.5, 88, 'wood_dark', p))                                 # lintel
    m.add(MG.box(L / 2 + 2.2, -30, 44, L / 2 + 5.2, 30, 49, 'wood_dark', p))                                     # bar across both leaves
    for s_ in (-1, 1): m.add(MG.box(L / 2 + 2.2, s_ * 30 - 2, 41, L / 2 + 5.6, s_ * 30 + 2, 52, 'gunsteel', p))     # bar brackets
    m.add(MG.box(L / 2 + 5.2, -2.5, 38, L / 2 + 7.2, 2.5, 44, 'gunsteel', p))                                    # padlock
    # tin roof: corrugated sheets with overhang, on purlins; a chunk missing at the -x -y corner (bomb damage)
    ridge_z = H + 46
    for s in (-1, 1):
        u = np.array([L + 50, 0, 0]); v = np.array([0, -s * (W / 2 + 25), ridge_z - H + 4])
        sheet = MG.plate((-L / 2 - 25, s * (W / 2 + 25), H - 4), u, v, 'tin', p, thick=1.2)
        if s < 0: MG.remove_faces(sheet, lambda c: (c[:, 0] < -L / 2 + 60) & (c[:, 1] < -W / 2 + 40))
        m.add(sheet)
        for xx in np.arange(-L / 2 - 20, L / 2 + 20, 48):
            m.add(MG.cyl((xx, s * (W / 2 + 20), H - 6), (xx, s * 3, ridge_z - 4), 2.2, 'wood_dark', p, sides=5))      # rafters under the sheets
    m.add(MG.cyl((-L / 2 - 26, 0, ridge_z + 4), (L / 2 + 26, 0, ridge_z + 4), 4.0, 'tin', p, sides=6))
    # rubble at the damaged corner, bell post, chalkboard inside, a few desks
    rp = geo.frame(seed=seed + 7)
    for k in range(14):
        rng = np.random.RandomState(seed + k)
        b = geo.rbox(rng.uniform(8, 20), rng.uniform(6, 14), rng.uniform(4, 10), r=1.0, mat='plaster', part=rp, center=(-L / 2 - 20 + rng.uniform(-10, 60), -W / 2 - 20 + rng.uniform(-10, 60), rng.uniform(2, 10)))
        b.transform(geo.euler(rng.uniform(0, 360), rng.uniform(-20, 20), rng.uniform(-20, 20)), (0, 0, 0)); m.add(b)
    m.add(MG.cyl((L / 2 + 60, -70, 0), (L / 2 + 60, -70, 120), 3.0, 'wood_dark', p, sides=8))
    m.add(MG.cyl((L / 2 + 60, -70, 120), (L / 2 + 60, -56, 118), 2.0, 'wood_dark', p, sides=6))
    m.add(MG.lathe_x([(0, 0), (6, 0), (8, 8), (6, 14), (2, 16), (0, 16)], 'brass', sides=12, part=p).transform(geo.rot('y', -90) @ geo.rot('y', 180) @ geo.rot('y', 180), (L / 2 + 60, -56, 100)))
    for k in range(3):
        m.add(MG.box(-60 + k * 60, -40, 0, -30 + k * 60, 0, 28, 'wood', rp))
        m.add(MG.box(-60 + k * 60, -40, 28, -30 + k * 60, 0, 31, 'wood', rp))
    m.add(MG.plate((-L / 2 + 7, -50, 40), (0, 100, 0), (0, 0, 60), 'blackboard', rp, thick=1.0))
    BOARD = MG.text_img(['TRUONG TIEU HOC', 'BINH AN'], 512, 128, color=(0.1, 0.1, 0.1), fonts=MG.SANS)
    m.add(geo.decal('board', (L / 2 - 80, -W / 2 - 1.3, 92), (1, 0, 0), (0, 0, 1), (64, 16), lift=0.8))     # overhaul 6 final fix (decal cards 0.8 u off)
    m.recompute_normals(angle=50)
    return m, dict(board=BOARD)


def shrine(lod=0, seed=94):
    """roadside spirit house: a small pagoda-roofed box on a pedestal, incense pot, offerings"""
    p = geo.frame(seed=seed)
    m = geo.Mesh()
    m.add(MG.box(-16, -16, 0, 16, 16, 44, 'plaster', p, r=1.0))
    m.add(MG.box(-24, -20, 44, 24, 20, 48, 'plaster', p, r=0.6))
    m.add(MG.box(-18, -14, 48, 18, 14, 84, 'paint_red', p, r=0.8))
    MG.remove_faces(m, lambda c: (c[:, 0] > 17.5) & (np.abs(c[:, 1]) < 10) & (c[:, 2] > 52) & (c[:, 2] < 80))
    m.add(MG.box(-17, -13, 49, 17, 13, 83, 'interior_dark', p))
    # tiled roof with upturned corners
    roof = geo.prism([(-30, 84), (30, 84), (0, 104)], -24, 24, 'tile', p)
    m.add(roof)
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.add(MG.cyl((sx * 28, sy * 22, 85), (sx * 34, sy * 28, 96), 1.6, 'tile', p, sides=6))
    m.add(MG.lathe_x([(0, 0), (5, 0), (6, 3), (6, 10), (4, 11), (0, 11)], 'brass', sides=10, part=p).transform(geo.rot('y', -90), (6, 0, 48)))
    for k in range(5): m.add(MG.cyl((6 + k * 0.6, -1.5 + k * 0.7, 59), (7 + k * 0.4, -1 + k * 0.6, 74), 0.25, 'wood_dark', p, sides=4))
    m.recompute_normals(angle=50)
    return m


def well(lod=0, seed=95):
    """stone well ring with a timber frame, roller and bucket on a rope"""
    p = geo.frame(seed=seed)
    m = geo.Mesh()
    m.add(geo.lathe([(0, 0), (38, 0), (38, 36), (30, 36), (30, 2), (0, 2)], sides=20, mat='stone', part=p))
    # overhaul 6 final fix: the water sat at z 1.5, 0.5 u under the shaft's floor (z 2): 2,599 u2 z-fight (check_world 15) and no water seen.
    # Now 22 u down from the rim, inside the shaft (r 30)
    m.add(geo.disk((0, 0, 14.0), [(29 * np.cos(a), 29 * np.sin(a), 14.0) for a in np.linspace(0, 2 * np.pi, 20, endpoint=False)], (0, 0, 1), 'water_dark', p))
    for s in (-1, 1): m.add(MG.cyl((0, s * 36, 0), (0, s * 36, 96), 3.2, 'wood_dark', p, sides=8))
    m.add(MG.cyl((0, -40, 92), (0, 40, 92), 2.2, 'wood_dark', p, sides=8))
    m.add(MG.cyl((0, -10, 92), (0, 10, 92), 4.5, 'wood', p, sides=10))
    m.add(MG.cyl((0, 12, 92), (0, 22, 86), 1.4, 'gunsteel', p, sides=6))
    m.add(MG.cyl((0, 0, 92), (0, 0, 50), 0.5, 'rope', p, sides=4))
    m.add(geo.lathe([(0, 0), (6, 0), (7, 12), (0, 12)], sides=12, mat='wood', part=p).transform(None, (0, 0, 38)))
    m.recompute_normals(angle=50)
    return m


def bamboo_fence(lod=0, seed=96, length=128):
    """woven / tied bamboo fence section along x, 60 tall"""
    p = geo.frame(seed=seed)
    m = geo.Mesh()
    rng = np.random.RandomState(seed)
    for xx in np.arange(-length / 2, length / 2 + 1, 32):
        m.add(bamboo_pole((xx, 0, -4), (xx + rng.uniform(-2, 2), 0, 62 + rng.uniform(-4, 4)), 2.2, seed + int(xx)))
    for z in (18, 48):
        m.add(bamboo_pole((-length / 2 - 2, 2.4, z), (length / 2 + 2, 2.4, z + rng.uniform(-1, 1)), 1.6, seed + 100 + int(z)))
    for xx in np.arange(-length / 2 + 4, length / 2, 6.5):
        m.add(bamboo_pole((xx + rng.uniform(-0.6, 0.6), 4.2, 0), (xx + rng.uniform(-1, 1), 4.2, 44 + rng.uniform(-6, 8)), 1.0, seed + 200 + int(xx * 10), sides=5))
    m.recompute_normals(angle=50)
    return m


# CS2's de_dust grain basket texture (1024 px atlas, materials/models/props/de_dust/hr_dust/dust_grain_basket): the side weave
# strip (rim band at the top) and the woven spiral of the base, in image uv (v from the top)
BASKET_SIDE = (588 / 1024, 1016 / 1024, 244 / 1024, 1018 / 1024)     # u0, u1, v_rim, v_bottom (inside the strip's border)
BASKET_BASE = (770 / 1024, 112 / 1024, 180 / 1024)                  # centre u, v, radius


def woven_lathe(profile, segs=6, per=4, mat='basket', part=None, seed=0):
    """a lathe in `segs` separate segments, each mapping the full width of the basket side strip once (the weave repeats round
    the basket at about its own scale instead of one stretched copy); v follows the profile, rim at the top of the strip"""
    pr = np.asarray(profile, float)
    plen = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pr, axis=0), axis=1))]); plen /= plen[-1]
    u0, u1, vr, vb = BASKET_SIDE
    m = geo.Mesh()
    ph = np.random.RandomState(seed).uniform(0, 2 * np.pi)
    for k in range(segs):
        th = ph + np.linspace(k, k + 1, per + 1) * 2 * np.pi / segs
        P = np.zeros((per + 1, len(pr), 3))
        P[..., 0] = np.cos(th)[:, None] * pr[None, :, 0]; P[..., 1] = np.sin(th)[:, None] * pr[None, :, 0]; P[..., 2] = pr[None, :, 1]
        s = geo.surface(P, mat, part or geo.frame(seed=seed))
        fn = s.face_normals(); cen = s.V[s.F].mean(1); radial = cen.copy(); radial[:, 2] = 0
        if np.einsum('ij,ij->i', fn, radial).mean() < 0: s.F = s.F[:, ::-1]
        uu, vv = np.meshgrid(np.linspace(u0, u1, per + 1), vb + (vr - vb) * plen, indexing='ij')
        s.T = np.stack([uu.ravel(), vv.ravel()], 1)
        m.add(s)
    return m


def rice_basket(lod=0, seed=97):
    """round woven rice basket (thung) with a rolled rim, heaped with paddy: CS2's photo-sourced basket weave (de_dust grain
    basket texture) instead of the procedural wicker (playtest 1, finding 17)"""
    p = geo.frame(seed=seed)
    rng = np.random.RandomState(seed)
    prof = [(13, 0.5), (16, 3), (18.5, 10), (20, 20), (20.3, 27), (21.2, 29.5), (20.6, 31.2), (19.2, 31)]
    m = MG.solidify(woven_lathe(prof, segs=6, per=4, part=p, seed=seed), 0.8)     # overhaul 6 W1: the rolled rim's inner lip was open
    m.recompute_normals(angle=60)
    # woven base (the spiral of the texture)
    cu, cv, cr = BASKET_BASE
    ring = [(13 * np.cos(a), 13 * np.sin(a), 0.5) for a in np.linspace(0, 2 * np.pi, 16, endpoint=False)]
    base = geo.disk((0, 0, 0.0), ring, (0, 0, -1), 'basket', p)
    base.T = np.stack([cu + base.V[:, 0] / 13 * cr, cv + base.V[:, 1] / 13 * cr], 1)
    m.add(base)
    # paddy heaped a little above the rim, uneven
    h = 2.0 + rng.uniform(0, 3)
    dome = geo.lathe([(19.4, 29.5), (17, 30.5 + h * 0.5), (11, 31 + h * 0.85), (4, 31 + h), (0, 31 + h)], sides=18, mat='rice', part=geo.frame(seed=seed + 1))
    dome.V[:, 2] += 0.6 * fbm(dome.V[:, 0] * 0.3, dome.V[:, 1] * 0.3, 0.0, 2, seed=seed)
    dome.recompute_normals(angle=70)
    m.add(dome)
    return m


def _catmull(pts, per=4):
    """a Catmull-Rom curve through pts (2D), `per` points per span: a lathe profile with no visible kinks"""
    P = np.asarray(pts, float); P = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for t in np.linspace(0, 1, per, endpoint=False):
            out.append(0.5 * (2 * p1 + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(P[-2])
    return [tuple(q) for q in out]


# foot ring, belly (a smooth curve, the old profile's kinks read as facets), shoulder, neck, rolled rim (outside)
def _jar_profile(per):
    return ([(0, 0), (14, 0), (15, 1.5)] + _catmull([(14.2, 3), (17.4, 6.0), (20.6, 11.0), (22.5, 18), (23, 27), (21.6, 34.5), (18.6, 40.6),
                                                    (16.0, 44.0), (14.6, 45.6)], per) + [(15.3, 46.6), (15.9, 47.6), (16.2, 49), (15.8, 50.0), (15.0, 50.4), (14.2, 50.1)])


JAR_PROFILE = _jar_profile(4)
JAR_INNER = [(14.2, 50.1), (13.4, 48.8), (13.0, 46.5), (13.0, 43.0), (0, 43.0)]   # inside the mouth down to a floor under the water


def water_jar(lod=0, seed=98):
    """(PT9 #9b, skink52: the pots lack realistic detail) a Vietnamese chum: a glazed stoneware water jar, 46 x 46 x 50, open at the
    mouth with a rolled rim and water standing in the neck, a foot ring, a dark iron-brown glaze stopping in drips a third of the way
    down over the unglazed fired body (_glaze). Was a 16-sided lathe closed over at the mouth (the water hidden under a clay lid) in
    the concrete shader tinted orange."""
    p = geo.frame(seed=seed)
    sides = 16 if lod else 30
    m = geo.lathe(_jar_profile(1) if lod else JAR_PROFILE, sides=sides, mat='glaze', part=p)
    inner = geo.lathe(JAR_INNER, sides=sides, mat='glaze', part=p)
    inner.F = inner.F[:, ::-1]; inner.recompute_normals(angle=60)      # faces toward the axis (seen from above, into the mouth)
    m.add(inner)
    m.add(geo.disk((0, 0, 44.6), [(13.05 * np.cos(a), 13.05 * np.sin(a), 44.6) for a in np.linspace(0, 2 * np.pi, 24 if not lod else 12, endpoint=False)],
                   (0, 0, 1), 'water_dark', p))
    m.recompute_normals(angle=60)
    return m

def drying_rack(lod=0, seed=99):
    """bamboo rack with fish / clothes drying"""
    p = geo.frame(seed=seed)
    m = geo.Mesh()
    for xx in (-50, 50):
        m.add(bamboo_pole((xx, -2, 0), (xx, -2, 70), 2.0, seed + xx))
        m.add(bamboo_pole((xx, -22, 0), (xx, 4, 70), 1.4, seed + 7 + xx, sides=6))
    m.add(bamboo_pole((-56, -2, 68), (56, -2, 68), 1.6, seed + 20))
    rng = np.random.RandomState(seed)
    for k in range(6):
        xx = -40 + k * 16
        m.add(MG.plate((xx, -1, 40 + rng.uniform(-4, 4)), (10, 0, 0), (0, 0, 26), 'cloth', p, thick=0.4))
    m.recompute_normals(angle=50)
    return m


def straw_card(c, w, h, yaw, tilt, seed, z0=0.0):
    """one loose-straw card (CS2's de_anubis hay pile strands, alpha-tested): w wide, h tall, standing at c, leaning `tilt` deg
    outward from vertical toward yaw"""
    rng = np.random.RandomState(int(abs(seed)) % (2 ** 31))
    P = np.zeros((3, 3, 3))
    a = np.radians(yaw); out = np.array([np.cos(a), np.sin(a), 0.0]); side = np.array([-np.sin(a), np.cos(a), 0.0])
    up = np.array([0, 0, 1.0]) * np.cos(np.radians(tilt)) + out * np.sin(np.radians(tilt))
    for i, s in enumerate((-0.5, 0.0, 0.5)):
        for j, t in enumerate((0.0, 0.5, 1.0)):
            P[i, j] = np.asarray(c, float) + side * s * w + up * t * h + out * (0.15 * h * t * t) + np.array([0, 0, z0])
    m = geo.surface(P, 'straw', geo.frame(seed=seed))
    if m.face_normals().sum(0) @ out < 0: m.F = m.F[:, ::-1]; m.N = -m.N
    u0 = rng.uniform(0, 0.5); v0 = rng.uniform(0, 0.3)
    uu, vv = np.meshgrid([u0, u0 + 0.25, u0 + 0.5], [v0 + 0.7, v0 + 0.35, v0], indexing='ij')
    m.T = np.stack([uu.ravel(), vv.ravel()], 1)
    return m


def haystack(lod=0, seed=100):
    """Vietnamese rice-straw stack (cay rom): straw built up round a bamboo pole into a shaggy dome, laid in courses with the
    straw running down so the rain sheds, a straw top-knot round the pole, loose straw at the foot. Surfaces: CS2's thatch
    (straw running down the profile) and thatch-edge fringes per course, de_anubis hay-pile strands at the foot (playtest 1,
    finding 17: the old one was a smooth noise-shaded lathe). Same footprint as before (r 48-52, about 100 tall)."""
    p = geo.frame(seed=seed)
    rng = np.random.RandomState(seed)
    m = geo.Mesh()
    prof = [(0, 0), (43, 0), (47, 10), (48, 26), (46, 42), (41, 58), (33, 72), (22, 84), (11, 92), (4, 96), (0, 97)]
    body = geo.lathe(prof, sides=22, mat='straw_body', part=p)
    lump = fbm(body.V[:, 0] * 0.05, body.V[:, 1] * 0.05, body.V[:, 2] * 0.05, 3, seed=seed)
    lean = np.clip(body.V[:, 2] / 97.0, 0, 1) ** 2 * rng.uniform(2, 5)          # a slight lean, the top settles to one side
    body.V += body.N * (lump * 3.0)[:, None]
    body.V[:, 0] += lean
    body.recompute_normals(angle=70)
    m.add(body)

    def rz(z):            # radius of the profile at height z
        zs = [q[1] for q in prof]; rs = [q[0] for q in prof]
        return float(np.interp(z, zs[1:], rs[1:]))
    # a straw fringe under each course line, hanging down over the course below
    for k, z in enumerate((30.0, 50.0, 68.0, 82.0)):
        r = rz(z) + 1.0; n = 9
        a0 = rng.uniform(0, 2 * np.pi)
        for i in range(n):
            a1, a2 = a0 + i * 2 * np.pi / n, a0 + (i + 1.08) * 2 * np.pi / n
            q1 = (r * np.cos(a1), r * np.sin(a1), z); q2 = (r * np.cos(a2), r * np.sin(a2), z)
            mid = 0.5 * (a1 + a2)
            dn = (0.15 * np.cos(mid), 0.15 * np.sin(mid), -1.0)
            m.add(fringe_card(q1, q2, dn, FRINGE_S / 4 * (0.75 - 0.08 * k), seed * 13 + k * 31 + i, nseg=2, face=(np.cos(mid), np.sin(mid), 0)))
    # pole and top-knot
    m.add(bamboo_pole((0, 0, -4), (rng.uniform(-1, 1), rng.uniform(-1, 1), 104), 2.0, seed + 5))
    knot = geo.lathe([(0, 90), (9, 90), (8, 94), (5, 98), (2.5, 100.5), (0, 101)], sides=12, mat='straw_body', part=geo.frame(seed=seed + 6))
    m.add(knot)
    for i in range(6):
        a1, a2 = i * np.pi / 3, (i + 1.1) * np.pi / 3
        m.add(fringe_card((8 * np.cos(a1), 8 * np.sin(a1), 97), (8 * np.cos(a2), 8 * np.sin(a2), 97), (0.5 * np.cos(a1 + 0.5), 0.5 * np.sin(a1 + 0.5), -1), 12.0, seed * 17 + i, nseg=1, face=(np.cos(a1 + 0.5), np.sin(a1 + 0.5), 0)))
    # loose straw at the foot
    for i in range(14):
        a = rng.uniform(0, 360)
        c = (37 * np.cos(np.radians(a)), 37 * np.sin(np.radians(a)), 0.0)
        m.add(straw_card(c, rng.uniform(16, 24), rng.uniform(9, 12), a, rng.uniform(25, 45), seed * 19 + i))
    m.recompute_normals(angle=60)
    return m


def haystack_hull():
    """the stack's own dome (the lathe profile, 12 sides) instead of its bounding box: the box's top corners stood 40 u clear of the
    straw (overhaul 2 hull audit: 67 % of the box surface over 10 u from the stack)"""
    prof = [(43, 0), (47, 10), (48, 26), (46, 42), (41, 58), (33, 72), (22, 84), (11, 92), (4, 96)]
    a = np.linspace(0, 2 * np.pi, 12, endpoint=False)
    return np.array([(r * np.cos(t) + 2.0, r * np.sin(t), z) for r, z in prof for t in a] + [(0.0, 0.0, 99.0)], float)


def pig_pen(lod=0, seed=101):
    """low split-bamboo pen with a thatch lean-to and a trough"""
    p = geo.frame(seed=seed)
    m = geo.Mesh()
    for k, (x0, y0, x1, y1) in enumerate(((-70, -50, 70, -50), (70, -50, 70, 50), (70, 50, -70, 50), (-70, 50, -70, -50))):
        f = bamboo_fence(lod, seed + k, length=float(np.hypot(x1 - x0, y1 - y0)))
        f.V[:, 2] *= 0.6
        ang = np.degrees(np.arctan2(y1 - y0, x1 - x0))
        f.transform(geo.rot('z', ang), ((x0 + x1) / 2, (y0 + y1) / 2, 0)); m.add(f)
    for xx in (-60, -10):
        m.add(bamboo_pole((xx, -40, 0), (xx, -40, 60), 2.4, seed + 30 + xx))
        m.add(bamboo_pole((xx, 40, 0), (xx, 40, 40), 2.4, seed + 40 + xx))
    m.add(MG.plate((-66, -46, 58), (60, 0, 0), (0, 92, -18), 'thatch', geo.frame(R=geo.rot('z', 90), seed=seed + 50), thick=6.0))
    m.add(MG.box(20, -10, 0, 60, 10, 12, 'wood_dark', p))
    m.add(MG.box(22, -8, 10, 58, 8, 12.5, 'mud', p))
    m.recompute_normals(angle=50)
    return m


def bamboo_path(pts, r, seed, sides=8):
    """a bamboo culm through several points (a purlin that follows the roof's sag)"""
    return geo.tube([list(map(float, q)) for q in pts], r, sides=sides, mat='bamboo', part=geo.frame(seed=seed, tone=np.random.RandomState(int(abs(seed)) % (2 ** 31)).uniform(0.2, 0.9)))


def _orient(m, d):
    """wind a mesh's faces so their mean normal points along d (vector, or (k, 3) per face)"""
    fn = m.face_normals()
    if np.einsum('ij,ij->i', fn, np.broadcast_to(np.asarray(d, float), fn.shape)).mean() < 0: m.F = m.F[:, ::-1]
    return m


def grid_slab(pos, nu, nv, th_dir, mat, part):
    """(PT9 #9) a closed slab whose top is the grid pos(s, t) (s, t in 0..1, nu x nv cells) and whose bottom is the same grid moved by
    th_dir(s, t) (the thickness, inward): top, bottom and four edge strips, each wound outward. Unlike MG.plate (one rbox cell a face)
    the grid bends where pos displaces it, so a thatch course can sag, bulge and fray instead of staying a ruler-flat plane"""
    s = np.linspace(0, 1, nu + 1); t = np.linspace(0, 1, nv + 1)
    S_, T_ = np.meshgrid(s, t, indexing='ij')
    top = pos(S_, T_); bot = top + th_dir(S_, T_)
    up = -th_dir(np.array([[0.5]]), np.array([[0.5]]))[0, 0]
    m = geo.Mesh()
    m.add(_orient(geo.surface(top, mat, part), up))
    m.add(_orient(geo.surface(bot, mat, part), -up))
    cen = top.reshape(-1, 3).mean(0) + 0.5 * th_dir(np.array([[0.5]]), np.array([[0.5]]))[0, 0]
    for e in (np.stack([top[:, 0], bot[:, 0]], 1), np.stack([top[:, -1], bot[:, -1]], 1), np.stack([top[0], bot[0]], 1), np.stack([top[-1], bot[-1]], 1)):
        st = geo.surface(e, mat, part)
        m.add(_orient(st, (st.V[st.F].mean(1) - cen)))
    m.recompute_normals(angle=50)
    return m


def ring_seg(r0, r1, w, a0, a1, n, mat, part, yc=0.0, caps=True):
    """(PT9 #9a) a closed box-section ring segment round the y axis (wheel felloe, iron tyre): radius r0..r1, y yc -+ w/2, angles a0..a1
    in the xz plane"""
    th = np.linspace(a0, a1, n + 1)
    sec = [(r0, -w / 2), (r1, -w / 2), (r1, w / 2), (r0, w / 2), (r0, -w / 2)]
    P = np.zeros((n + 1, 5, 3))
    for j, (r, y) in enumerate(sec):
        P[:, j, 0] = r * np.cos(th); P[:, j, 1] = yc + y; P[:, j, 2] = r * np.sin(th)
    m = geo.surface(P, mat, part)
    c = m.V[m.F].mean(1); ph = np.arctan2(c[:, 2], c[:, 0]); rm = 0.5 * (r0 + r1)
    _orient(m, c - np.stack([rm * np.cos(ph), np.full(len(ph), yc), rm * np.sin(ph)], 1))
    if caps:
        for a, sg in ((a0, -1.0), (a1, 1.0)):
            q = [(r * np.cos(a), yc + y, r * np.sin(a)) for (r, y) in sec[:4]]
            m.add(geo.disk(np.mean(q, 0), q, (-np.sin(a) * sg, 0.0, np.cos(a) * sg), mat, part))
    m.recompute_normals(angle=50)
    return m


AXLE_Z, WHEEL_R = 37.0, 36.0          # (PT9 #9a) the xe bo's wheel: tyre to 37.2, axle 37 u up (the old disc wheel's footprint)


def cart_wheel(yc, s, seed, lod=0):
    """(PT9 #9a, skink52: the hay cart's wheels were solid discs: the capped tube hid its spokes) an open spoked wheel in the xz plane at
    y yc, outer face toward s*y: six felloes with 0.6-u joints, an iron tyre, 12 tapered spokes dished 2 u, a turned hub and a linch pin"""
    p = geo.frame(seed=seed, tone=0.6)
    m = geo.Mesh()
    n = 6; gap = 0.6 / (WHEEL_R - 2.5)                                                 # the joint between felloes, radians
    a_ofs = np.random.RandomState(seed).uniform(0, np.pi / 3)
    if lod:                                                                                     # LOD1: the rim and tyre as one ring
        m.add(ring_seg(WHEEL_R - 5.0, WHEEL_R + 1.2, 6.0, 0.0, 2 * np.pi, 24, 'wood_dark', p, yc=yc, caps=False))
    else:
        for k in range(n):
            a0 = a_ofs + k * 2 * np.pi / n + gap / 2; a1 = a_ofs + (k + 1) * 2 * np.pi / n - gap / 2
            m.add(ring_seg(WHEEL_R - 5.0, WHEEL_R, 6.0, a0, a1, 8, 'wood_dark', geo.frame(seed=seed + 3 * k, tone=0.5), yc=yc))
        m.add(ring_seg(WHEEL_R, WHEEL_R + 1.2, 5.0, 0.0, 2 * np.pi, 48, 'iron', p, yc=yc, caps=False))
    ns = 12
    for k in range(ns):
        a = a_ofs + (k + 0.5) * 2 * np.pi / ns
        d = np.array([np.cos(a), 0.0, np.sin(a)])
        m.add(MG.cyl(d * 6.0 + (0, yc - s * 2.0, 0), d * (WHEEL_R - 4.0) + (0, yc, 0), 1.6, 'wood', geo.frame(seed=seed + 40 + k, tone=0.4), sides=4 if lod else 6, r1=1.1))
    hub = geo.lathe([(0, -6.5), (4.5, -6.5), (6.5, -3.5), (7.2, 0.0), (6.6, 2.5), (4.6, 4.2), (2.8, 4.6), (0, 4.6)], sides=8 if lod else 14, mat='wood_dark', part=p)
    hub.V[:, 2] *= s
    hub = _orient(hub, hub.V[hub.F].mean(1) * (1, 1, 0) + (0, 0, 1e-3))
    hub.transform(geo.rot('x', -90), (0, yc, 0)); hub.recompute_normals(angle=60); m.add(hub)
    if not lod:
        m.add(MG.cyl((0, yc + s * 2.0, 0), (0, yc + s * 4.8, 0), 4.9, 'iron', p, sides=12))                    # hub band
        m.add(MG.cyl((-3.4, yc + s * 5.6, 0), (3.4, yc + s * 5.6, -0.6), 0.6, 'iron', p, sides=5))              # linch pin through the axle end
    m.transform(None, (0, 0, AXLE_Z))
    return m


def sheaf(c, Ls, r, yaw, seed, lod=0):
    """(PT9 #9a) one bound sheaf of rice straw lying along local x: flared cut butt at -x, waist bound twice, the heads tapering to +x"""
    rng = np.random.RandomState(int(abs(seed)) % (2 ** 31))
    ph = rng.uniform(0, 2 * np.pi)
    xs = np.array([-0.5, -0.3, -0.1, 0.12, 0.32, 0.5]) * Ls
    rad = np.array([1.0, 0.96, 0.82, 0.9, 0.78, 0.45]) * r
    pts = [(x, 0.0, rng.uniform(-0.6, 0.6)) for x in xs]
    m = geo.tube(pts, rad, sides=5 if lod else 7, mat='straw_body', part=geo.frame(seed=seed),
                 rnoise=lambda th, s_: 1 + 0.10 * np.sin(3 * th + ph + s_ * 0.2) + 0.05 * np.sin(7 * th + 2 * ph))
    if not lod:
        for xb in (-0.1 * Ls, 0.12 * Ls - 6.0):
            m.add(MG.cyl((xb - 0.7, 0, 0), (xb + 0.7, 0, 0), 0.86 * r, 'rope', geo.frame(seed=seed + 1), sides=7, caps=False))
    m.transform(geo.rot('z', yaw), c)
    return m


def ox_cart(lod=0, seed=102):
    """(PT9 #9a, skink52: "props lack realistic detail: hay cart") a Vietnamese bullock cart (xe bo) loaded with bound rice straw:
    two open spoked wheels on an axle, a plank bed between two sills on bolsters, split-bamboo side stakes with rails lashed to them,
    two shafts closing to a yoke with neck pegs, resting on a forked prop. Same box as the old cart (x -60..130, y -+40, z 0..92), so
    mv_places' W.fit finds the same spots. Shafts to +x."""
    p = geo.frame(seed=seed, tone=0.6)
    rng = np.random.RandomState(seed)
    m = geo.Mesh()
    for s in (-1, 1):
        m.add(cart_wheel(s * 33.5, s, seed + 10 * (s + 2), lod))
    m.add(MG.cyl((0, -39.6, AXLE_Z), (0, 39.6, AXLE_Z), 2.6, 'wood_dark', p, sides=6 if lod else 8))                 # axle
    for xb in (-7.0, 7.0):                                                                                              # bolsters on the axle
        m.add(MG.box(xb - 4, -29, AXLE_Z + 2.0, xb + 4, 29, AXLE_Z + 6.0, 'wood_dark', geo.frame(seed=seed + 5, tone=0.7), r=0.6))
    zs = AXLE_Z + 6.0                                                                                                   # sill bottom 43
    for s in (-1, 1):
        m.add(geo.plank(112, 6.0, 5.0, mat='wood_dark', seed=seed + 20 + s, warp=0.4, div=(3, 1, 1), seg=1, t=(-5.0, s * 26.0, zs + 2.5), tone=0.5))   # sills
    zb = zs + 5.0                                                                                                       # bed top 48 + 2
    n_pl = 8
    if lod:
        m.add(MG.box(-58.0, -29.0, zb, 50.0, 29.0, zb + 2.0, 'wood', p, r=0.3))
    else:
        for k in range(n_pl):
            x = -58.0 + (k + 0.5) * 108.0 / n_pl
            m.add(geo.plank(58 + rng.uniform(-1.5, 1.5), 108.0 / n_pl - 0.9, 2.0, mat='wood', seed=seed + 30 + k, warp=0.5, div=(2, 1, 1), seg=1,
                            R=geo.rot('z', 90 + rng.uniform(-1.2, 1.2)), t=(x, rng.uniform(-0.8, 0.8), zb + 1.0), tone=rng.rand()))
    xst = np.linspace(-56.0, 46.0, 5)
    for s in (-1, 1):                                                                                                   # stakes and rails
        for k, x in enumerate(xst):
            m.add(bamboo_pole((x, s * 29.0, zs), (x + rng.uniform(-0.8, 0.8), s * 29.6, 72.0 + rng.uniform(-1.5, 1.5)), 1.5, seed + 60 + 10 * s + k, sides=4 if lod else 6))
        for zr in (58.0, 69.0):
            m.add(bamboo_pole((-59.0, s * 30.9, zr), (49.0, s * 30.9, zr + rng.uniform(-0.6, 0.6)), 1.25, seed + 80 + int(zr) + s, sides=4 if lod else 6))
            if not lod:
                for x in xst:
                    m.add(MG.cyl((x - 0.9, s * 30.4, zr), (x + 0.9, s * 30.4, zr), 2.5, 'rope', geo.frame(seed=seed + 90 + int(x)), sides=6, caps=False))
    # draught: two shafts from the sills closing to the yoke, the yoke with neck pegs, a forked prop stick under it (the cart is parked)
    for s in (-1, 1):
        m.add(geo.tube([(44.0, s * 24.0, zs + 2.0), (86.0, s * 19.0, zs + 1.0), (124.0, s * 13.0, 49.0)], [2.6, 2.4, 2.0], sides=6 if lod else 8, mat='wood',
                       part=geo.frame(seed=seed + 100 + s, tone=0.5)))
    m.add(geo.tube([(126.0, -30.0, 54.0), (126.0, -16.0, 50.0), (126.0, 0.0, 49.0), (126.0, 16.0, 50.0), (126.0, 30.0, 54.0)], [2.0, 2.3, 2.4, 2.3, 2.0],
                   sides=6 if lod else 8, mat='wood_dark', part=geo.frame(seed=seed + 103, tone=0.6)))
    for yp in (-21.0, -7.0, 7.0, 21.0):
        m.add(MG.cyl((126.0, yp, 41.0), (126.0, yp * 1.04, 60.0), 0.9, 'wood_dark', p, sides=5))
    m.add(bamboo_pole((121.0, 0.0, 0.0), (125.0, 0.0, 47.0), 1.6, seed + 105, sides=6))
    for s in (-1, 1): m.add(MG.cyl((124.6, 0.0, 44.0), (125.4, s * 4.0, 50.0), 1.0, 'wood', p, sides=5))              # the fork
    # load: bound sheaves of rice straw, 4 / 3 / 2 across, two lengths end to end, ropes over the top, loose straw over the sides
    zl = zb + 2.0
    rows = (((-19.5, -6.5, 6.5, 19.5), 7.6), ((-13.0, 0.0, 13.0), 7.8), ((-6.5, 6.5), 7.4))
    z = zl
    for i, (ys, r) in enumerate(rows):
        zc = z + r
        for j, y in enumerate(ys):
            for half, (x0, x1) in enumerate(((-57.0, -4.0), (-3.0, 47.0))):
                Ls = (x1 - x0) * rng.uniform(0.92, 1.0)
                flip = 180.0 if (i + j + half) % 2 else 0.0
                m.add(sheaf(((x0 + x1) / 2 + rng.uniform(-1.5, 1.5), y + rng.uniform(-0.8, 0.8), zc + rng.uniform(-0.6, 0.6)), Ls,
                            r * rng.uniform(0.94, 1.06), flip + rng.uniform(-5, 5), seed + 200 + 17 * i + 5 * j + half, lod))
        z = zc + r * 0.62
    ztop = z + 7.4 * 0.38
    if not lod:
        for x in (-34.0, 22.0):                                                                                         # ropes over the load
            yy = np.array([-30.0, -24.0, -14.0, 0.0, 14.0, 24.0, 30.0]); zz = np.array([58.0, zl + 23.0, ztop - 4.0, ztop + 0.6, ztop - 4.0, zl + 23.0, 58.0])
            m.add(geo.tube([(x + 0.3 * k, y, z_) for k, (y, z_) in enumerate(zip(yy, zz))], 0.55, sides=5, mat='rope', part=geo.frame(seed=seed + 300 + int(x)), caps=False))
        for k in range(6):                                                                                              # straw hanging over the sides
            s = 1 if k % 2 else -1; x = -50.0 + k * 17.0 + rng.uniform(-4, 4)
            m.add(straw_card((x, s * 28.0, 60.0), rng.uniform(14, 20), rng.uniform(9, 13), 90.0 * s, rng.uniform(140, 160), seed * 23 + k))
    m.recompute_normals(angle=50)
    return m

def sampan(lod=0, seed=103, roof=True):
    """flat-bottomed wooden sampan, 240 long, with a woven arched shelter amidships; bow +x; sits in water: waterline at z 8"""
    p = geo.frame(seed=seed, tone=0.7)
    m = geo.Mesh()
    xs = np.linspace(-120, 120, 9)
    secs = []
    for x in xs:
        t = x / 120
        w = 30 * (1 - 0.55 * t ** 4) * (1 - 0.25 * max(0, -t) ** 2)
        zb = 2 + 10 * t ** 4; zt = 26 + 8 * t ** 2
        loop = MG.rrect_section(w, zb, zt, 2.6, n=12, flat_bottom=0.7)
        secs.append((x, loop))
    hull = MG.loft(secs, 'wood', p, n=12)
    MG.remove_faces(hull, lambda c: (c[:, 2] > 22) & (np.abs(c[:, 0]) < 112))   # open top
    # overhaul 6 W1 (Playtest 7: "a boat in the river" with invisible faces): the open hull was one single-sided skin, so its inside and
    # the far side seen over the gunwale drew nothing. Now planking 2.2 u thick with a gunwale strip along the cut.
    m.add(MG.solidify(hull, 2.2))
    m.add(MG.box(-84, -17, 6, 84, 17, 8, 'wood_dark', p))                         # bottom boards (inside the hull, not past it)
    for xx in (-70, -20, 30, 76): m.add(MG.box(xx, -25, 8, xx + 3, 25, 20, 'wood', p))   # ribs
    if roof:
        th = np.linspace(0, np.pi, 10)
        P = np.zeros((2, len(th), 3))
        for i, x in enumerate((-60, 40)):
            P[i, :, 0] = x; P[i, :, 1] = 30 * np.cos(th); P[i, :, 2] = 22 + 34 * np.sin(th)
        m.add(MG.solidify(geo.surface(P, 'wicker', p), 1.4))                   # W1: a woven mat both sides, edges closed
    m.add(MG.cyl((-124, 0, 24), (-150, 0, 56), 1.6, 'wood', p, sides=6))            # steering oar
    m.add(MG.plate((-150, -3, 56), (-30, 0, 0), (0, 6, 0), 'wood', p, thick=1.0))
    m.recompute_normals(angle=50)
    return m


def fish_trap(lod=0, seed=104):
    p = geo.frame(seed=seed)
    m = geo.lathe([(0, 0), (8, 0), (12, 20), (6, 40), (3, 48), (0, 48)], sides=12, mat='wicker', part=p)
    m.transform(geo.rot('y', 70), (0, 0, 8))
    return m


def market_stall(lod=0, seed=105):
    """bamboo table under a tarp awning with baskets of produce.
    PT9 #9d: four baskets 42 u across stood 20 u apart and fused into one blob; the tarp was a rigid plate. Now four baskets in a 2 x 2
    grid, apart; the tarp sags between the poles, is lashed to each pole top, and the table stands on its own legs"""
    p = geo.frame(seed=seed)
    m = geo.Mesh()
    rng = np.random.RandomState(seed)
    for (xx, yy, h) in ((-50, -40, 100), (-50, 40, 100), (50, -40, 80), (50, 40, 80)):
        m.add(bamboo_pole((xx, yy, 0), (xx, yy, h), 2.6, seed + xx + yy))
    # tarp: a 9 x 7 grid over the four pole tops, sagging between them (zero at the edges), wrinkled, 0.4 thick
    nu, nv = (8, 6) if not lod else (4, 3)
    U, V = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1), indexing='ij')
    X = -56 + 112 * U; Y = -46 + 92 * V; Z = 100.0 - 20.0 * U
    Z = Z - 5.0 * np.sin(np.pi * U) * np.sin(np.pi * V) + 0.8 * fbm(X * 0.05, Y * 0.05, 0.0, 2, seed=seed) * np.sin(np.pi * U) * np.sin(np.pi * V)
    Z = Z - 1.5 * (np.abs(V - 0.5) * 2) ** 3 * (1 - np.abs(U - 0.5) * 2)                          # the loose side edges droop between the poles
    tarp = geo.surface(np.stack([X, Y, Z], -1), 'tarp_blue', p)
    tarp = _orient(tarp, (0, 0, 1))
    m.add(MG.solidify(tarp, 0.4))
    if not lod:
        for (xx, yy, h) in ((-50, -40, 100), (-50, 40, 100), (50, -40, 80), (50, 40, 80)):
            zt = 100.0 - 20.0 * (xx + 56) / 112.0
            m.add(MG.cyl((xx, yy, zt - 2.2), (xx, yy, zt + 0.2), 3.3, 'rope', geo.frame(seed=seed + 7), sides=8))       # lashing at the pole top
    m.add(MG.box(-44, -36, 36, 44, 36, 40, 'bamboo_floor', p))
    for (xx, yy) in ((-41, -33), (41, -33), (-41, 33), (41, 33)):                                       # table legs
        m.add(bamboo_pole((xx, yy, 0), (xx, yy, 36), 1.8, seed + 30 + xx + yy, sides=6))
    for s in (-1, 1): m.add(bamboo_pole((-44, s * 30, 0), (44, s * 30, 0), 1.8, seed + 10 + s).transform(None, (0, 0, 20)))
    for k, (xx, yy) in enumerate(((-21.0, -17.5), (21.0, -17.5), (-21.0, 17.5), (21.0, 17.5))):
        b = rice_basket(lod, seed + 20 + k)
        b.transform(geo.rot('z', rng.uniform(0, 360)))
        b.V[:, 0] *= 0.78; b.V[:, 1] *= 0.78; b.V[:, 2] *= 0.7
        b.transform(None, (xx + rng.uniform(-1, 1), yy + rng.uniform(-1, 1), 40.0)); m.add(b)
    m.recompute_normals(angle=50)
    return m

def propaganda_board(lod=0, seed=106):
    p = geo.frame(seed=seed, tone=0.5)
    m = geo.Mesh()
    for s in (-1, 1): m.add(bamboo_pole((0, s * 60, 0), (0, s * 60, 110), 3.0, seed + s))
    m.add(MG.box(-1.5, -64, 56, 1.5, 64, 106, 'paint_red', p, r=0.4))
    img = MG.text_img(['QUYET TAM DANH THANG', 'GIAC MY XAM LUOC'], 1024, 400, color=(0.95, 0.9, 0.3), fonts=MG.SANS)
    m.add(geo.decal('txt', (2.1, -62, 58), (0, 1, 0), (0, 0, 1), (124, 46)))     # overhaul 6 W4.3: 0.66 u off the board (was 0.26: z-fight)
    m.recompute_normals(angle=50)
    return m, dict(txt=img)


def punji_stakes(lod=0, seed=107):
    """a patch of sharpened bamboo stakes in a shallow pit"""
    p = geo.frame(seed=seed)
    m = geo.Mesh(); rng = np.random.RandomState(seed)
    for k in range(14):
        x, y = rng.uniform(-30, 30), rng.uniform(-30, 30)
        m.add(MG.cyl((x, y, -8), (x + rng.uniform(-4, 4), y + rng.uniform(-4, 4), rng.uniform(16, 26)), 1.1, 'bamboo', p, sides=5, r1=0.1))
    # overhaul 6 W1: the pit floor was a one-sided disc, seen from below wherever the ground fell away past its rim; now a 4-u slab
    # (top at -4, so its foot stays at the stakes' -8: check_play 6's buried share is measured on the bounds)
    m.add(MG.solidify(geo.disk((0, 0, -4.0), [(40 * np.cos(a), 40 * np.sin(a), -4.0) for a in np.linspace(0, 2 * np.pi, 16, endpoint=False)], (0, 0, 1), 'mud', p), 4.0))
    m.recompute_normals(angle=50)
    return m


def cook_fire(lod=0, seed=108):
    """stones in a ring, charred logs, a pot hung from an iron tripod (the fire particle sits on top in the map).
    PT9 #9b: the pot was a sealed black lathe at the height where the tripod's legs pass through it; now an open sooty pot with a
    rolled lip and stew in it, hung low over the logs by an iron bail and a chain from the tripod's head"""
    p = geo.frame(seed=seed)
    m = geo.Mesh(); rng = np.random.RandomState(seed)
    for k in range(9):
        a = k * 2 * np.pi / 9
        s = geo.rbox(rng.uniform(8, 12), rng.uniform(7, 10), rng.uniform(5, 8), r=2.5, seg=1, mat='stone', part=p, center=(22 * np.cos(a), 22 * np.sin(a), 3))
        s.transform(geo.euler(rng.uniform(0, 360), 0, 0)); m.add(s)
    for k in range(3):
        a = k * 2.1
        m.add(geo.tube([(14 * np.cos(a), 14 * np.sin(a), 3), (-10 * np.cos(a), -10 * np.sin(a), 6)], 3.0, sides=7, mat='charred', part=p))
    for k in range(3):
        a = k * 2 * np.pi / 3
        m.add(MG.cyl((26 * np.cos(a), 26 * np.sin(a), 0), (0, 0, 54), 0.9, 'gunsteel', p, sides=5))
    zp = 12.0                                                                                  # pot base: rim at 28, the legs 12.5 out there
    pot = MG.solidify(geo.lathe([(0, 0), (8, 0), (10.5, 5), (11, 10), (9.5, 14), (10.2, 15.5), (9.6, 16)], sides=12 if lod else 20, mat='soot_iron', part=p), 0.8)
    pot.transform(None, (0, 0, zp)); m.add(pot)
    m.add(geo.disk((0, 0, zp + 12.5), [(9.0 * np.cos(a), 9.0 * np.sin(a), zp + 12.5) for a in np.linspace(0, 2 * np.pi, 16, endpoint=False)], (0, 0, 1), 'stew', p))
    a_ = np.linspace(0, np.pi, 7)
    m.add(geo.tube([(10.4 * np.cos(t), 0.0, zp + 15.0 + 5.0 * np.sin(t)) for t in a_], 0.45, sides=5, mat='soot_iron', part=p, caps=True))   # bail
    zc0, zc1 = zp + 20.0, 53.0                                                                  # chain from the bail up to the tripod head
    if lod:
        m.add(MG.cyl((0, 0, zc0), (0, 0, zc1), 0.35, 'soot_iron', p, sides=4))
    else:
        nl = 5; hl = (zc1 - zc0) / nl
        for k in range(nl):
            z0 = zc0 + k * hl; w = 1.2 if k % 2 else 0.0                                           # links alternate a quarter turn
            q = [(w, 1.2 - w, z0 + 0.3), (w * 1.15, 1.35 - w * 1.15, z0 + hl / 2), (w, 1.2 - w, z0 + hl - 0.3),
                 (-w, -1.2 + w, z0 + hl - 0.3), (-w * 1.15, -1.35 + w * 1.15, z0 + hl / 2), (-w, -1.2 + w, z0 + 0.3), (w, 1.2 - w, z0 + 0.3)]
            m.add(geo.tube(q, 0.3, sides=4, mat='soot_iron', part=p, caps=False))
    m.recompute_normals(angle=50)
    return m

NET_S = 192.0        # units per tile of the garnished net texture (mv_tiles.camonet)


def camo_net(lod=0, seed=109, W=560, D=420, H=150):
    """garnished camouflage net on six poles. gen 11 (G2): one sheet on the tiling net texture (10.7 px/u; it was a 512 px atlas over the
    whole net, two sheets back to back: 40-u hard blobs), hung as a net hangs: tied at the pole heads and to a ridge rope along each
    long side, slack in the spans, a skirt drooping past the ropes. Same outline, height and pole feet as before (bounds, hulls, posts)."""
    p = geo.frame(seed=seed); m = geo.Mesh()
    nx, ny = (28, 22) if lod == 0 else (14, 10)
    su = np.linspace(-1.09, 1.09, nx + 1); sv = np.linspace(-1.10, 1.10, ny + 1)
    U, V = np.meshgrid(su, sv, indexing='ij'); u = np.clip(U, -1, 1); v = np.clip(V, -1, 1)

    def top(u, v):
        ez = 9.0 * np.sin(np.pi * (u + 1.0)) ** 2 * np.abs(v) ** 3             # the long ropes sag between their three poles
        mid = 24.0 * (1.0 - v * v) * (0.72 + 0.28 * np.cos(np.pi * u))         # the net between the ropes
        return H - 3.5 - ez - mid
    Z = top(u, v)
    dp = np.min([np.hypot((u - a) * W / 2, (v - b) * D / 2) for a in (-1.0, 0.0, 1.0) for b in (-1.0, 1.0)], axis=0)
    loose = np.clip(dp / 90.0, 0, 1)
    Z = Z + loose * (4.5 * fbm(U * 5.0, V * 4.0, 0.0, 3, seed=seed) + 1.6 * np.sin(U * 37.0 + 3.0 * V))
    out = np.maximum(np.abs(U) - 1.0, 0) * W / 2 + np.maximum(np.abs(V) - 1.0, 0) * D / 2      # past the ropes: the skirt hangs
    drop = out * (1.0 + 0.45 * fbm(U * 9.0, V * 9.0, 3.0, 2, seed=seed + 1)); over = np.clip(out / 20.0, 0, 1)
    X = u * W / 2 + np.sign(U) * np.maximum(np.abs(U) - 1.0, 0) * W / 2 * 0.35; Y = v * D / 2 + np.sign(V) * np.maximum(np.abs(V) - 1.0, 0) * D / 2 * 0.35
    X = X + loose * (1 - over) * 2.0 * fbm(U * 6.0, V * 6.0, 7.0, 2, seed=seed + 2)
    P = np.stack([X, Y, np.minimum(Z - drop * 1.05, H - 3.0)], -1)
    net = geo.surface(P, 'net', p)
    net.T = np.stack([(U * W / 2).ravel() / NET_S, (V * D / 2).ravel() / NET_S], 1)
    m.add(net)
    for (xx, yy) in ((-W / 2, -D / 2), (W / 2, -D / 2), (-W / 2, D / 2), (W / 2, D / 2), (0, -D / 2), (0, D / 2)):
        m.add(MG.cyl((xx, yy, 0), (xx, yy, H - 2), 2.4, 'bamboo', p, sides=8 if lod == 0 else 5))
        m.add(MG.cyl((xx, yy, H - 4), (xx * 1.15, yy * 1.15, 0), 0.5, 'rope', p, sides=4))
        if lod == 0:
            m.add(MG.cyl((xx * 1.128, yy * 1.128, 0.0), (xx * 1.142, yy * 1.142, 10), 1.3, 'wood_dark', p, sides=5))       # the peg
            m.add(MG.cyl((xx, yy, H - 9), (xx, yy, H - 4.5), 3.1, 'rope', p, sides=8))                                    # the lashing at the head
    ur = np.linspace(-1, 1, 17 if lod == 0 else 9)
    for sd in (-1.0, 1.0):
        zr = top(ur, np.full_like(ur, sd)); m.add(geo.tube([(a * W / 2, sd * D / 2, z - 0.6) for a, z in zip(ur, zr)], 0.55, sides=4, mat='rope', part=p, caps=False))
    m.recompute_normals(angle=60)
    return m


def net_img(w=512):
    """camouflage net texture with alpha: diamond mesh plus leafy garnish"""
    from PIL import Image, ImageDraw
    im = Image.new('RGBA', (w, w), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    rng = np.random.RandomState(3)
    step = 24
    for x in range(0, w, step):
        d.line([(x, 0), (w, w - x)], fill=(60, 55, 40, 255), width=2); d.line([(0, x), (w - x, w)], fill=(60, 55, 40, 255), width=2)
        d.line([(x, w), (w, x)], fill=(60, 55, 40, 255), width=2); d.line([(0, w - x), (w - x, 0)], fill=(60, 55, 40, 255), width=2)
    for _ in range(900):
        x, y = rng.randint(0, w), rng.randint(0, w); r = rng.randint(6, 16)
        col = [(70, 90, 40), (96, 84, 46), (52, 72, 34), (110, 100, 60)][rng.randint(0, 4)]
        d.ellipse([x - r, y - r // 2, x + r, y + r // 2], fill=col + (255,))
    return np.asarray(im, np.float32) / 255.0


NET_IMG = None


def _sh():
    global NET_IMG
    if NET_IMG is None: NET_IMG = net_img()
    return {'bamboo': M.bamboo, 'bamboo_floor': lambda c: M.bamboo(c), 'wood': M.wood, 'wood_dark': M.wood_dark, 'thatch': M.thatch,
            'wattle': lambda c: _wattle(c), 'mat': lambda c: S.canvas(c, base=S._c(0.60, 0.52, 0.30), mud_top=0.0, stains=0.3),
            'plaster': lambda c: M.concrete(c, tone=S._c(0.78, 0.72, 0.58), damage=0.6), 'interior_dark': lambda c: dict(color=np.full((c.n, 3), 0.06, np.float32), rough=np.full(c.n, 0.9, np.float32)),
            'shutter': lambda c: S.painted_steel(c, S._c(0.22, 0.42, 0.45), chip=0.35), 'tin': lambda c: _tin(c), 'blackboard': lambda c: dict(color=np.full((c.n, 3), 0.1, np.float32), rough=np.full(c.n, 0.7, np.float32)),
            'paint_red': lambda c: S.painted_steel(c, S._c(0.62, 0.12, 0.10), chip=0.3), 'tile': lambda c: M.concrete(c, tone=S._c(0.45, 0.28, 0.22), damage=0.2),
            'brass': M.brass, 'stone': lambda c: M.concrete(c, tone=S._c(0.50, 0.50, 0.46), damage=0.5), 'water_dark': lambda c: dict(color=np.full((c.n, 3), 0.08, np.float32), rough=np.full(c.n, 0.1, np.float32)),
            'gunsteel': M.gun_steel, 'rope': M.rope, 'wicker': lambda c: _wicker(c), 'rice': lambda c: _rice(c),
            'clay': lambda c: M.concrete(c, tone=S._c(0.48, 0.30, 0.22), damage=0.2), 'cloth': lambda c: S.canvas(c, base=S._c(0.55, 0.45, 0.55), mud_top=0.0, stains=0.3),
            'hay': lambda c: _hay(c), 'mud': M.earth, 'tarp_blue': lambda c: M.tarp(c, base=S._c(0.18, 0.30, 0.52)), 'charred': lambda c: S.rust_steel(c, burnt=1.0),
            'net': lambda c: M.grass_card(c, NET_IMG),
            # PT9 #9: the cart's iron tyre, the cook pot's sooty iron, the chum jar's glaze, the huts' mud-daub skirt, the pot's stew
            'iron': M.rust, 'soot_iron': lambda c: S.rust_steel(c, burnt=0.75, mud_top=0.0), 'glaze': lambda c: _glaze(c),
            'mud_daub': lambda c: _mud_daub(c), 'stew': lambda c: _stew(c)}


def _wattle(ctx):
    """split-bamboo matting: flat strips 3.4 u wide woven over uprights every 10 u, each row shifted (soft relief, no checkerboard)"""
    from noise import hash01, smoothstep
    S_ = ctx.S
    u, v = S_[:, 0], S_[:, 1]
    row = np.floor(v / 3.4); fv = v / 3.4 - row
    over = np.cos(u / 10.0 * np.pi + row * np.pi)
    gap = smoothstep(0.14, 0.0, np.minimum(fv, 1 - fv))
    tone = hash01(row.astype(np.int64), 5)
    col = S.mix(S._c(0.53, 0.45, 0.27), S._c(0.42, 0.35, 0.20), tone) * (0.86 + 0.14 * over)[:, None]
    col = col * (1 - 0.45 * gap)[:, None]
    n = fbm(ctx.P[:, 0] * 0.1, ctx.P[:, 1] * 0.1, ctx.P[:, 2] * 0.1, 3, seed=301) * 0.5 + 0.5
    col = col * (0.82 + 0.28 * n[:, None])
    h = 0.22 * over - 0.45 * gap
    col, rough, h, _ = S.mud_layer(ctx, col, np.full(ctx.n, 0.9, np.float32), h, top=16.0, amount=0.8, splash=0.6)
    return dict(color=np.clip(S.ao_tint(col, ctx, 0.6), 0, 1), rough=rough, height=h)


def _glaze(ctx):
    """(PT9 #9b) chum jar stoneware: a dark iron-brown glaze, thicker and darker where it ran, over the shoulder and the inside of the
    mouth, stopping about a third of the way down in drip tongues; below it the unglazed fired body; two incised bands on the shoulder;
    mud splashed up the foot"""
    from noise import smoothstep
    P = ctx.P
    z = P[:, 2] - ctx.lo[2]; H = 50.0
    th = np.arctan2(P[:, 1], P[:, 0])
    n = fbm(P[:, 0] * 0.08, P[:, 1] * 0.08, P[:, 2] * 0.08, 4, seed=331)
    drip = fbm(np.cos(th) * 2.6, np.sin(th) * 2.6, 0.0, 3, seed=332)
    g = smoothstep(0.30, 0.36, z / H + 0.08 * drip + 0.015 * n)
    run = fbm(np.cos(th) * 5.0, np.sin(th) * 5.0, z * 0.06, 3, seed=333) * 0.5 + 0.5
    glaze = S.mix(S._c(0.15, 0.085, 0.05), S._c(0.31, 0.18, 0.085), np.clip(0.7 * (n * 0.5 + 0.5) + 0.3 * run, 0, 1))
    glaze = S.mix(glaze, S._c(0.10, 0.06, 0.04), smoothstep(0.45, 0.33, z / H + 0.08 * drip) * 0.6)       # the glaze pools thick at its lower edge
    body = S.mix(S._c(0.52, 0.38, 0.27), S._c(0.42, 0.30, 0.22), np.clip(n * 0.5 + 0.5, 0, 1))
    col = S.mix(body, glaze, g)
    band = smoothstep(0.7, 0.0, np.abs(z - 30.0)) + smoothstep(0.7, 0.0, np.abs(z - 34.0))
    col = col * (1 - 0.3 * np.clip(band, 0, 1))[:, None]
    chip = smoothstep(0.80, 0.90, fbm(P[:, 0] * 0.3, P[:, 1] * 0.3, P[:, 2] * 0.3, 3, seed=334) * 0.5 + 0.5) * smoothstep(45.0, 48.0, z) * g   # knocks on the rim
    col = S.mix(col, body * 0.9, chip)
    rough = (0.74 - 0.52 * g * (1 - chip) + 0.06 * n).astype(np.float32)
    h = -0.35 * np.clip(band, 0, 1) + 0.04 * n + 0.08 * g * run
    col, rough, h, _ = S.mud_layer(ctx, col, rough, h, top=5.0, amount=0.7, splash=0.45)
    return dict(color=np.clip(S.ao_tint(col, ctx, 0.55), 0, 1), rough=np.clip(rough, 0.05, 1).astype(np.float32), height=h)


def _mud_daub(ctx):
    """(PT9 #9c) the mud smeared over a hut's wall foot: wet and dark at the ground, drying paler up to SKIRT_H, hand-smeared strokes,
    a few cracks, splashes; part 'z0' = the hut's floor"""
    from noise import smoothstep, ridged
    P = ctx.P
    z = P[:, 2] - S.part_param(ctx, 'z0', 0.0)
    n = fbm(P[:, 0] * 0.06, P[:, 1] * 0.06, P[:, 2] * 0.12, 4, seed=341)
    stroke = fbm(P[:, 0] * 0.25 + P[:, 1] * 0.25, P[:, 2] * 0.06, 0.5, 3, seed=342)
    crack = smoothstep(0.86, 0.97, ridged(P[:, 0] * 0.12, P[:, 1] * 0.12, P[:, 2] * 0.12, 3, seed=343))
    wet = smoothstep(9.0, 0.0, z + 4.0 * n)
    col = S.mix(S._c(0.50, 0.42, 0.31), S._c(0.40, 0.33, 0.24), np.clip(stroke * 0.5 + 0.5, 0, 1))
    col = S.mix(col, S._c(0.20, 0.15, 0.10), wet * 0.85)
    col = S.mix(col, S._c(0.24, 0.27, 0.13), smoothstep(0.6, 0.85, n * 0.5 + 0.5) * wet * 0.5)       # algae in the wet band
    col = col * (1 - 0.45 * crack)[:, None]
    h = 0.5 * stroke + 0.25 * n - 0.6 * crack
    rough = (0.92 - 0.45 * wet).astype(np.float32)
    return dict(color=np.clip(S.ao_tint(col, ctx, 0.6), 0, 1), rough=rough, height=h)


def _stew(ctx):
    P = ctx.P
    n = fbm(P[:, 0] * 0.5, P[:, 1] * 0.5, 0.0, 3, seed=351)
    col = S.mix(S._c(0.22, 0.14, 0.07), S._c(0.34, 0.24, 0.10), np.clip(n * 0.5 + 0.5, 0, 1))
    return dict(color=col, rough=np.full(ctx.n, 0.25, np.float32), height=0.3 * n)


def _tin(ctx):
    out = S.rust_steel(ctx, paint=S._c(0.55, 0.56, 0.54), chip=0.5, mud_top=0.0)
    corr = np.sin(ctx.S[:, 1] * 1.4) * 0.5
    out['height'] = out['height'] + corr * 0.6
    return out


def _wicker(ctx):
    """basket weave: thin weavers (1.3 u) over stakes every 3.6 u"""
    from noise import hash01, smoothstep
    S_ = ctx.S
    u, v = S_[:, 0], S_[:, 1]
    row = np.floor(v / 1.3); fv = v / 1.3 - row
    over = np.cos(u / 3.6 * np.pi + row * np.pi)
    gap = smoothstep(0.2, 0.0, np.minimum(fv, 1 - fv))
    col = S.mix(S._c(0.60, 0.49, 0.28), S._c(0.50, 0.40, 0.22), hash01(row.astype(np.int64), 6)) * (0.84 + 0.16 * over)[:, None] * (1 - 0.4 * gap)[:, None]
    return dict(color=np.clip(S.ao_tint(col, ctx, 0.6), 0, 1), rough=np.full(ctx.n, 0.88, np.float32), height=0.2 * over - 0.3 * gap)


def _rice(ctx):
    """unhusked paddy heaped in a basket: grains about 0.3 u (8 mm), golden to grey-brown per grain, husk sheen"""
    from noise import cells, hash01
    P = ctx.P * 3.4
    f1, f2, cid = cells(P[:, 0], P[:, 1], P[:, 2], seed=7)
    t = hash01(cid, 3)
    col = S.mix(S._c(0.78, 0.64, 0.36), S._c(0.62, 0.50, 0.30), t) * (0.75 + 0.25 * np.clip(f2 - f1, 0, 1) * 2)[:, None]
    n = fbm(ctx.P[:, 0] * 0.15, ctx.P[:, 1] * 0.15, ctx.P[:, 2] * 0.15, 2, seed=9)
    col = col * (0.9 + 0.1 * n)[:, None]
    h = 0.12 * np.clip(f2 - f1, 0, 0.5)
    return dict(color=np.clip(S.ao_tint(col, ctx, 0.7), 0, 1), rough=np.clip(0.62 + 0.2 * f1, 0, 1).astype(np.float32), height=h)


def _hay(ctx):
    P = ctx.P
    n = fbm(P[:, 0] * 0.4, P[:, 1] * 0.4, P[:, 2] * 0.4, 3, seed=311)
    col = S.mix(S._c(0.70, 0.60, 0.30), S._c(0.50, 0.40, 0.18), np.clip(n * 0.5 + 0.5, 0, 1))
    return dict(color=np.clip(S.ao_tint(col, ctx, 0.7), 0, 1), rough=np.full(ctx.n, 0.95, np.float32), height=0.3 * n)


# chart material -> CS2 tiling material (stock.py keys) for the large surfaces (playtest 1, finding 16): roofs, wall panels,
# floors and plaster at CS2's own texel density; poles, posts and small pieces stay on the baked atlas
VSTOCK = {'thatch': 'v_thatch', 'thatch_ridge': 'v_thatch_cyl', 'thatch_fringe': 'v_thatch_edge', 'wattle': 'v_reed',
          'bamboo_floor': 'v_bamboo', 'plaster': 'v_plaster', 'straw': 'v_hay', 'straw_body': 'v_thatch', 'basket': 'v_basket', 'bamboo': 'mv_bamboo', 'net': 'mv_camonet'}


def _two(fn, size=1024, hulls=None, ground=0.0, thr=30.0, surface='wood', cut=False, stock=None, **kw):
    a = fn(lod=0, **kw); b = fn(lod=1, **kw)
    imgs = {}
    if isinstance(a, tuple): a, imgs = a; b = b[0]
    lo, hi = a.bounds()
    spec = dict(lods=[a, b], lod_thresholds=[0.0, thr], size=size, decal_size=512, ground=ground, surface=surface, metal=False, shaders=_sh(),
                decal_imgs=imgs, stock=VSTOCK if stock is None else stock, hulls=hulls if hulls is not None else [MG.pts_box(lo[0], lo[1], lo[2], hi[0], hi[1], hi[2])])
    if cut: spec['atlases'] = {'main': dict(size=size), 'cut': dict(size=512, alpha=lambda b: b['metal'], metal=False, fill=0.9, backfaces=True)}
    return spec


def _specs():
    return {
        'hooch_a': lambda: _two(hooch, 2048, hulls=hut_hulls(220, 160, 84), L=220, W=160),
        'hooch_b': lambda: _two(hooch, 2048, hulls=hut_hulls(180, 140, 84), L=180, W=140, seed=111),
        'hooch_c': lambda: _two(hooch, 2048, hulls=hut_hulls(260, 180, 84, loft=True), L=260, W=180, loft=True, seed=112),
        'camp_hut': lambda: _two(camp_hut, 2048, hulls=camp_hut_hulls()),
        'school': lambda: _two(school, 2048, hulls=[MG.pts_box(-150, -100, 0, 150, -94, 110), MG.pts_box(-150, 94, 0, 150, 100, 110), MG.pts_box(-150, -100, 0, -144, 100, 110), MG.pts_box(144, -100, 0, 150, -26, 110), MG.pts_box(144, 26, 0, 150, 100, 110), MG.pts_box(-175, -125, 104, 175, 125, 160), MG.pts_box(206, -74, 0, 214, -66, 120)], surface='concrete'),
        'shrine': lambda: _two(shrine, 1024, hulls=[MG.pts_box(-24, -20, 0, 24, 20, 104)], surface='concrete'),
        'well': lambda: _two(well, 1024, hulls=[MG.pts_box(-38, -38, 0, 38, 38, 36), MG.pts_box(-4, -40, 0, 4, 40, 96)], surface='concrete'),
        'bamboo_fence': lambda: _two(bamboo_fence, 1024, hulls=[MG.pts_box(-66, -2, 0, 66, 6, 60)]),
        'bamboo_fence_64': lambda: _two(bamboo_fence, 512, hulls=[MG.pts_box(-34, -2, 0, 34, 6, 60)], length=64, seed=97),
        'rice_basket': lambda: _two(rice_basket, 256),
        'water_jar': lambda: _two(water_jar, 256, surface='concrete'),
        'drying_rack': lambda: _two(drying_rack, 512, hulls=[MG.pts_box(-52, -4, 0, -48, 0, 70), MG.pts_box(48, -4, 0, 52, 0, 70)]),
        'haystack': lambda: _two(haystack, 512, hulls=[haystack_hull()]),
        'pig_pen': lambda: _two(pig_pen, 1024, hulls=[MG.pts_box(-72, -52, 0, 72, -48, 36), MG.pts_box(-72, 48, 0, 72, 52, 36), MG.pts_box(68, -52, 0, 72, 52, 36), MG.pts_box(-72, -52, 0, -68, 52, 36)]),
        'ox_cart': lambda: _two(ox_cart, 1024, hulls=[MG.pts_box(-60, -40, 0, 50, 40, 62), MG.pts_box(-60, -30, 40, 50, 30, 92)]),
        'sampan': lambda: _two(sampan, 1024, hulls=[MG.pts_box(-120, -30, 0, 120, 30, 30), MG.pts_box(-60, -30, 22, 40, 30, 56)]),
        'sampan_open': lambda: _two(sampan, 1024, hulls=[MG.pts_box(-120, -30, 0, 120, 30, 30)], roof=False, seed=104),
        'fish_trap': lambda: _two(fish_trap, 256),
        'market_stall': lambda: _two(market_stall, 1024, hulls=[MG.pts_box(-44, -36, 0, 44, 36, 40), MG.pts_box(-52, -42, 0, -48, -38, 100), MG.pts_box(-52, 38, 0, -48, 42, 100), MG.pts_box(48, -42, 0, 52, -38, 80), MG.pts_box(48, 38, 0, 52, 42, 80)]),
        'propaganda_board': lambda: _two(propaganda_board, 1024, hulls=[MG.pts_box(-3, -64, 0, 3, 64, 110)]),
        'punji_stakes': lambda: _two(punji_stakes, 512, hulls=[]),
        'cook_fire': lambda: _two(cook_fire, 512, hulls=[MG.pts_box(-30, -30, 0, 30, 30, 10)]),
        'camo_net': lambda: _two(camo_net, 1024, hulls=[MG.pts_box(-282, -212, 0, -278, -208, 150), MG.pts_box(278, -212, 0, 282, -208, 150), MG.pts_box(-282, 208, 0, -278, 212, 150), MG.pts_box(278, 208, 0, 282, 212, 150)]),
    }


# collision track (16 Dec 2026, overhaul 2 point 8): these props get physics hulls fitted to their drawn LOD0 by tools/hull_fit.py
# (convex pieces with open doorways, insides and gaps; no invisible walls; nothing walk-through) instead of the hand-placed boxes above ({'max': n}: a bigger hull budget for the walk-in buildings)
# (PT9 #9c: the hooches fit at tol 2: at the default 4 the fitted floor and door-head pieces each reach up to 4 u into the 78-u doorway,
# measured 72-74.5 u of standing room after the wall dressing; at 2: 76.5 u, ~86-110 hulls instead of 41-51)
FIT_HULLS = {'bamboo_fence': 'fit', 'bamboo_fence_64': 'fit', 'camp_hut': {'max': 96}, 'cook_fire': 'fit', 'drying_rack': 'fit', 'fish_trap': 'fit', 'haystack': 'fit', 'hooch_a': {'max': 96, 'tol': 2.0}, 'hooch_b': {'max': 96, 'tol': 2.0}, 'hooch_c': {'max': 128, 'tol': 2.0}, 'market_stall': 'fit', 'ox_cart': 'fit', 'pig_pen': 'fit', 'propaganda_board': 'fit', 'rice_basket': 'fit', 'sampan': 'fit', 'sampan_open': 'fit', 'school': {'max': 96}, 'shrine': 'fit', 'water_jar': 'fit', 'well': 'fit'}


def stray(h):
    """a hull of the school that belongs to a brick in the air: less than 20 u in every direction and off the ground
    (not the one on the west wall: the letter box is drawn there)"""
    h = np.asarray(h, float); return np.ptp(h, 0).max() < 20 and h[:, 2].min() > 30 and h[:, 0].max() > -150


def specs():
    """the props of this file. MV_TV_VILLAGE=0 is the one switch back to the old models; otherwise the rebuilt ones of p_village_tv.py and
    p_village_farm_tv.py (22 Dec 2026) take their place under the same names, with the old models' hulls (fitted to the OLD mesh, so nothing a player walks into moves)"""
    import os, hull_fit
    sp = hull_fit.fitted(_specs(), FIT_HULLS)
    if os.environ.get('MV_TV_VILLAGE', '1') != '0':
        import p_village_tv, p_village_farm_tv
        new = dict(p_village_tv.specs(sp)); new.update(p_village_farm_tv.specs(sp))
        if os.environ.get('MV_TV_NET', '0') != '1': new.pop('camo_net', None)      # (map join) the net above (gen 11 G2) is the newer one, with real mesh and a skirt; 1: the farm kit's
        sp.update(new)
        if os.environ.get('MV_TV_COLLISION', '0') == '1':
            # a collision change, off until skink52 says yes: a fault in the old school mesh threw four loose bricks into the air and the fit made them solid
            sch = sp['school']; sp['school'] = lambda: (lambda q: dict(q, hulls=[h for h in q['hulls'] if not stray(h)]))(sch())
    return sp
