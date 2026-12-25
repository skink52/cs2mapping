"""mg_monsoon waterfall particles (overhaul 7 falls pass; skink52: "we also want an appropriate particle system for the drips / water mask
to show it's moving").

usage: python tools/mv_falls_fx.py list        the emitters (position, angles, effect, why) and whether each effect is in the game's pak

Every effect is one of Valve's own CS2 particle systems (names checked in out/vpk_index/cs2_index.pkl; their behaviour read from the
decompiled .vpcf text, not seen in game). Placed by mv_waterfall.build() as info_particle_system, start_active 1 (de_ancient starts its
cascade foam inactive and fires it from logic; we have no logic, so they start on spawn). What each group does:

  foot     particles/water_fx/waterfall_anubis.vpcf (de_anubis' fall: Valve's base foam / ripples / splash blobs / bubbles plus a
           60-u-wide foam band along its local X) alternating with particles/water_fx/waterfall_base.vpcf (de_ancient's, a 15-20 u ring of
           flat foam), along the impact line on the pool surface, every ~58 u, local X along the lip (yaw 90)
  splash   particles/water_impact/water_splash_02_continuous.vpcf: froth + vertical splash sheets + droplets where the heaviest water lands
  sheet    particles/rain_fx/rain_sheet_mist.vpcf: a faint falling mist sheet (local X 0..512 u, falling 400-500 u/s) just in front of the
           brink, its origin at one end, local X along the lip (yaw 90): the curtain's face gets moving spray over the scrolling texture.
           (rain_sheet itself, the streak version, is NOT used: its 512-u span is fixed and would rain 60 u past each end of a 392-u lip.)
  mist     particles/rain_fx/rain_mist.vpcf: a slow mist cloud that spawns 50-220 u UNDER its origin, so the origins are 90 u over the pool
  fog      particles/maps/gg_vietnam/vietnam_fog_ground.vpcf: low flat fog sprites (a 128-u box) drifting over the pool downstream
  drips    particles/environment/water_drip_area_01_fewer_drips.vpcf: drips falling off the lip slab's underside onto the walkway behind the
           fall (seen by a player there), upright as de_overpass places its ten (angles 0, origins just under the overhang)
  trickle  particles/ambient/ambient_water_stream.vpcf: thin streams off the two corner rocks, just outside the curtain's width (it traces
           128 u down itself and puts its splash on the hit: the bank beside the foot)
Round 2 (21 Dec 2026): the sheet mist moved in front of the bowed curtain, the trickles off its width onto the corner rocks, 7 foot
systems -> 5.
  ripples  particles/rain_fx/rain_puddle_ripples.vpcf (refracting rings over a 24-u disc) and particles/water_fx/waterfall_base_ripples.vpcf
           (slow wide rings) on the calmer pool water past the foam: the surface keeps moving away from the fall

Perf pass (21 Dec 2026, PERF_REPORT A2; MV_PERF_FX=0 restores the round-2 set): splash 3 -> 1 (the middle, where the bowed curtain
throws the heaviest water; each one carries a droplet child at ~500/s, the falls' worst overdraw), mist clouds 3 -> 2 (at MIST_DY +-70 u,
still covering the plunge's width). Kept as they read: the 5 foot systems, the sheet mist, both pool fogs, the 4 drips (skink52 asked for
drips / moving water), the trickles and the ripples. Simulated, not seen in game.

MV_FALLS_FX=0 turns this off (mv_waterfall then places its overhaul 6 set: 5 waterfall_base + 2 rain_mist).
AI-generated (Claude) for skink52, 21 Dec 2026. Nothing here is compiled or seen in game.
"""
import os, sys, math
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

FX = dict(
    anubis='particles/water_fx/waterfall_anubis.vpcf',
    base='particles/water_fx/waterfall_base.vpcf',
    splash='particles/water_impact/water_splash_02_continuous.vpcf',
    sheet='particles/rain_fx/rain_sheet_mist.vpcf',
    mist='particles/rain_fx/rain_mist.vpcf',
    fog='particles/maps/gg_vietnam/vietnam_fog_ground.vpcf',
    drips='particles/environment/water_drip_area_01_fewer_drips.vpcf',
    trickle='particles/ambient/ambient_water_stream.vpcf',
    ripples='particles/rain_fx/rain_puddle_ripples.vpcf',
    rings='particles/water_fx/waterfall_base_ripples.vpcf',
)
ON = os.environ.get('MV_FALLS_FX', '1') != '0'
SHEET_SPAN = 512.0          # rain_sheet_mist spawns along local X from 0 to this
SHEET_CLEAR = 6.0           # (round 2) its falling sprites' nearest x stays this far in front of the veil
FOOT_N = 5                  # (round 2) foot systems along the impact line (was 7)
TRICKLE_DY = 214.0          # (round 2) the trickles' |dy| from the river line (the veil's top reaches 206)
TRICKLE_TRACE = 128.0       # ambient_water_stream traces this far straight down (its STATIC set) and splashes on the hit
PERF = os.environ.get('MV_PERF_FX', '1') != '0'                     # (perf pass) 0 = the round-2 set
SPLASH_DY = (0.0,) if PERF else (-118.0, 0.0, 118.0)                 # continuous splashes along the impact line (from its middle)
MIST_DY = (-70.0, 70.0) if PERF else (-120.0, 0.0, 120.0)            # mist clouds over the plunge
# round 6 V18 (A-V11): two more ambient_water_stream trickles, over the side cliffs beside the curbs, where the bank steps down from
# the upper river's level (~80) to the ledges beside the foot (~0-20) at x FALL_X - 10 .. + 30: water spilling round the lip's ends.
# MV_FALLS_SIDE_TRICKLE=0 drops them (2 more always-on particle systems: 56 -> 58; ambient_water_stream is a thin stream, one of the
# cheapest systems in the set).
SIDE_ON = os.environ.get('MV_FALLS_SIDE_TRICKLE', '1') != '0'
SIDE_DY = (232.0, 300.0)    # the search band (|dy| from the river line): outside the curbs (CURB_Y 206 + 18 + their 2.5-u noise)


def sheet_front_x():
    """the veil's furthest x over the pool (the curtain's front: the bow and the splay included)"""
    import mv_waterfall as WF
    V = WF.sheet('veil')['V']; lp = WF.lip()
    return float(V[:, :, 0][V[:, :, 2] > lp['z_pool']].max())


def trickle_points():
    """-> [(x, y, z)] the two trickle origins: TRICKLE_DY out, 3 u in front of the corner rock's front face there (its LOD0 mesh through
    tools/mv_open_edges, else its measured half size), 4 u under its top there"""
    import mv_waterfall as WF, mv_falls_rock as FR
    lp = WF.lip(); yc = lp['y']; out = []
    if FR.ON: return FR.spills()[::2]              # (24 Dec) over the edge of the bedrock beside the curtain
    for (model, x, y, z, yaw, sc, why) in WF.lip_rocks():
        if why != 'corner': continue
        sg = 1.0 if y > yc else -1.0; yt = yc + sg * TRICKLE_DY
        k = int(model[-6]); xf = x + max(WF.ROCK_HALF[k][:2]) * sc; zt = z + WF.ROCK_HALF[k][2] * sc
        try:
            import check_play as CP, mv_open_edges as O
            r = O.model_mesh(model)
            if r is not None:
                P = ((np.asarray(r[0], float) * sc) @ CP.rot_matrix((0.0, yaw, 0.0)).T + np.array([x, y, z])).reshape(-1, 3)
                s_ = P[np.abs(P[:, 1] - yt) < 4.0]
                if len(s_): xf = float(s_[:, 0].max()); zt = float(s_[:, 2].max())
        except Exception:
            pass
        out.append((xf + 3.0, yt, zt - 4.0))
    return out


def side_trickle_points():
    """-> [(x, y, z)]: per side, the first spot (from the curb outward, then upstream) where ground 24 u upstream stands within 10 u of
    the origin (a ledge to pour from) and the ground under the origin is inside the stream's 128-u trace, 44 u or more down"""
    if not SIDE_ON: return []
    import mv_waterfall as WF, layout as L, mv_falls_rock as FR
    if FR.ON: return FR.spills()[1::2]
    lp = WF.lip(); yc = lp['y']; out = []
    for sg in (-1.0, 1.0):
        got = None
        for dy in np.arange(SIDE_DY[0], SIDE_DY[1] + 1e-6, 4.0):
            for x in np.arange(lp['x'] - 30.0, lp['x'] + 40.0, 4.0):
                y = yc + sg * dy
                top = float(L.height(np.array([x - 24.0]), np.array([y]))[0]); z = top - 4.0
                g = float(L.height(np.array([x]), np.array([y]))[0])
                if top > lp['z_top'] - 30.0 and z - TRICKLE_TRACE + 8.0 < g < z - 44.0: got = (float(x), float(y), z); break
            if got: break
        if got: out.append(got)
    return out


def emitters():
    """-> [(x, y, z, (pitch, yaw, roll), effect, group, why)] for the waterfall in the current layout"""
    import mv_waterfall as WF
    import layout as L
    lp = WF.lip(); zp = lp['z_pool']; yc = lp['y']
    imp = WF.impact_line(); imp = imp[np.argsort(imp[:, 1])]
    wet = np.array([WF._water_ok(px + 6.0, py, zp) for px, py in imp])
    iw = imp[np.nonzero(wet)[0].min():np.nonzero(wet)[0].max() + 1]
    def ix(y): return float(np.interp(y, iw[:, 1], iw[:, 0]))
    out = []
    # foot foam: along the wet impact line, 6 u downstream of it (Valve's sit on the water where the cascade lands).
    # (round 2: 7 systems every ~58 u -> FOOT_N, anubis at both ends and the middle (its 60-u foam band along local X), base between: the
    # boil mesh and the drifting ring carry the continuous foam now, so 5 overlapping systems keep the look for 2 fewer bubble children)
    ya, yb = iw[0, 1] + 20.0, iw[-1, 1] - 20.0
    n = FOOT_N
    for k, y in enumerate(np.linspace(ya, yb, n)):
        out.append((ix(y) + 6.0, float(y), zp + 2.0, (0.0, 90.0, 0.0), FX['anubis'] if k % 2 == 0 else FX['base'], 'foot', 'foam, ripples, bubbles where the curtain lands'))
    # splash: where the heaviest water lands (the middle throws furthest: BOW), and between the middle and the ends
    for dy in SPLASH_DY:
        y = yc + dy
        if ya <= y <= yb: out.append((ix(y) + 12.0, y, zp + 1.0, (0.0, 0.0, 0.0), FX['splash'], 'splash', 'continuous splash sheets and droplets'))
    # sheet mist over the face: origin at the south end, local X (yaw 90 = +y) along the lip. (round 2: it was 16 u in front of the brink,
    # but the curtain bows out past that within 10 u of the lip, so the mist fell inside the sheets.) Its sprites spread +-24 u in world x
    # (local Y) as they fall straight down: the origin sits that far plus SHEET_CLEAR in front of the veil's furthest point over the pool
    out.append((sheet_front_x() + 24.0 + SHEET_CLEAR, yc - SHEET_SPAN / 2.0, lp['z_top'] - 6.0, (0.0, 90.0, 0.0), FX['sheet'], 'sheet', 'falling mist over the curtain face'))
    # mist clouds: spawn 50-220 u under the origin, so the origins are high over the plunge, in front of the veil
    xm = float(iw[:, 0].mean())
    for dy in MIST_DY:
        out.append((xm + 60.0, yc + dy, zp + 90.0, (0.0, 0.0, 0.0), FX['mist'], 'mist', 'mist drifting off the plunge'))
    # ground fog over the pool downstream (flat sprites in a 128-u box), only where it is water
    for dx, dy in ((300.0, -70.0), (330.0, 90.0)):
        x, y = lp['x'] + dx, yc + dy
        if WF._water_ok(x, y, zp): out.append((x, y, zp + 4.0, (0.0, 0.0, 0.0), FX['fog'], 'fog', 'low fog over the pool'))
    # drips off the lip slab's underside (its bottom is UPPER_WATER_Z - 18) over the walkway behind the fall
    sx0, sx1 = lp['shelf_x']
    for dy in (-150.0, -50.0, 50.0, 150.0):
        out.append((min(sx1 - 6.0, lp['x_slab'] - 10.0), yc + dy, lp['z_top'] - 18.0 - 3.0, (0.0, 0.0, 0.0), FX['drips'], 'drips', 'drips off the overhang onto the walkway'))
    # trickles off the lip's two corner rocks. (round 2: at |dy| 178 they were inside the curtain's width, hidden by its sheets, and
    # their 128-u trace could miss the pool bed.) Now TRICKLE_DY out (past the veil's top half width, 206), 3 u in front of the corner
    # rock's front face there, just under its top: the stream pours off the rock beside the curtain and its trace hits the bank under it
    # fix round 23 Dec: two of the foot's foam systems where the rapid breaks on its rocks (tools/mv_rapids.py)
    import mv_rapids as RP
    if RP.ON and os.environ.get('MV_RAPIDS_SPLASH', '0') != '0':      # (24 Dec: "it's too violent in this form for the part before the waterfall": off)
        for (x, dy, k, sc, top) in (RP.ROCKS[3], RP.ROCKS[4]):
            out.append((x + 0.8 * WF.ROCK_HALF[k][0] * sc + 14.0, yc + dy, lp['z_top'] + 4.0, (0.0, 0.0, 0.0), FX['base'], 'rapid', 'foam and splashes behind the rapid\'s two big rocks'))
    for p_ in trickle_points(): out.append(p_ + ((0.0, 0.0, 0.0), FX['trickle'], 'trickle', 'thin stream off the corner rock beside the curtain'))
    for p_ in side_trickle_points(): out.append(p_ + ((0.0, 0.0, 0.0), FX['trickle'], 'side', 'water spilling over the side cliff past the curb (round 6)'))
    # surface movement past the foam: refracting ripples and slow rings, on water only
    for dx, dy, eff in ((260.0, -150.0, 'ripples'), (380.0, 40.0, 'ripples'), (470.0, -60.0, 'rings'), (250.0, 160.0, 'rings')):
        x, y = lp['x'] + dx, yc + dy
        if WF._water_ok(x, y, zp) and WF._water_ok(x + 24.0, y, zp) and WF._water_ok(x, y + 24.0, zp) and WF._water_ok(x, y - 24.0, zp):
            out.append((x, y, zp + 0.5, (0.0, 0.0, 0.0), FX[eff], 'ripples', 'surface movement on the calmer pool'))
    return out


def place(group, ent):
    """write the emitters as info_particle_system entities (ent = vmaplib.ent) -> count"""
    n = 0
    for k, (x, y, z, ang, eff, grp, why) in enumerate(emitters()):
        ent('info_particle_system', (x, y, z), ang, group=group, targetname='mv_falls_fx_%s_%d' % (grp, k), effect_name=eff, start_active='1')
        n += 1
    return n


def check():
    """-> problems: every effect in the game's pak, every emitter where it should be"""
    import mv_waterfall as WF
    prob = []; lp = WF.lip(); zp = lp['z_pool']
    E = emitters()
    idx = os.path.join(os.path.dirname(HERE), 'out', 'vpk_index', 'cs2_index.pkl')
    if os.path.exists(idx):
        import pickle
        have = pickle.load(open(idx, 'rb'))
        for e in sorted(set(FX.values())):
            if e + '_c' not in have: prob.append('falls fx: %s is not in the game' % e)
    groups = {}
    for (x, y, z, ang, eff, grp, why) in E:
        groups[grp] = groups.get(grp, 0) + 1
        if grp in ('foot', 'splash', 'ripples', 'fog') and not WF._water_ok(x, y, zp): prob.append('falls fx %s at (%.0f, %.0f) is not over the pool' % (grp, x, y))
        if grp == 'drips':
            sx0, sx1 = lp['shelf_x']
            if not (sx0 < x < sx1 and lp['z_top'] - 30 < z < lp['z_top'] - 18): prob.append('falls fx drips at (%.0f, %.0f) not under the slab over the shelf' % (x, z))
        if grp in ('trickle', 'side'):
            import layout as L
            g = float(L.height(np.array([x]), np.array([y]))[0])
            if not (z - TRICKLE_TRACE + 4.0 < g < z - 40.0): prob.append('falls fx trickle at (%.0f, %.0f): ground %.0f not within its trace (%.0f..%.0f)' % (x, y, g, z - TRICKLE_TRACE, z))
            if abs(y - lp['y']) < 206.0 + 4.0: prob.append('falls fx trickle at dy %.0f is inside the curtain' % (y - lp['y']))
        if grp == 'sheet':
            if x - 24.0 < sheet_front_x() + 2.0: prob.append('falls fx: the sheet mist falls inside the curtain (x %.0f, veil front %.0f)' % (x, sheet_front_x()))
            y0, y1 = y, y + SHEET_SPAN
            if not (y0 <= lp['y'] - lp['open_hw'] and y1 >= lp['y'] + lp['open_hw']): prob.append('falls fx: the sheet mist does not span the lip')
    if SIDE_ON and groups.get('side', 0) < 2: prob.append('falls fx: %d side trickles (want 2: no ledge found in the search band)' % groups.get('side', 0))
    for g, lo in (('foot', 5), ('splash', 1 if PERF else 2), ('sheet', 1), ('mist', 2), ('drips', 4), ('trickle', 2), ('ripples', 2)):
        if groups.get(g, 0) < lo: prob.append('falls fx: %d %s emitters (want %d+)' % (groups.get(g, 0), g, lo))
    return prob, groups


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'list'
    if cmd == 'list':
        for e in emitters(): print('%-8s (%7.1f, %7.1f, %6.1f) ang %-18s %s' % (e[5], e[0], e[1], e[2], e[3], e[4]))
        p, g = check(); print(g); print('\n'.join(p) or 'falls fx: OK'); sys.exit(1 if p else 0)
    raise SystemExit(__doc__)
