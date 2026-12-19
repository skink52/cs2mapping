"""Player clearance lint for generated geometry: stairs players can walk, slopes they don't slide on, doors and ceilings they fit under.

  import clearance as C
  C.check_stairs(mins, maxs, steps, rise='+x')   -> [notes]   riser <= movement.STEP (18), tread >= STAIR_TREAD_MIN (16)
  C.stairs_for(height, run=None, riser=8)        -> {'steps', 'riser', 'tread', 'run'}   128 u -> 16 steps of 8; raises if run is too short
  C.check_shape(shape, name='', surf=False)      -> [notes]   up faces steeper than MAX_WALK_DEG (normal z < STANDABLE_NZ 0.7):
                                                               'slope players slide on' (skipped for surf ramps: surf=True or 'surf' in name)
  C.slopes(shape)                                -> [(face, degrees)]   every up face that is neither flat (nz >= FLAT_NZ 0.98) nor a wall
  C.check_openings(layout_out | [doors])         -> [notes]   doors under PASS_WIDTH (33) wide or PASS_CROUCH (55) high block players;
                                                               55..73 high is 'crouch only' (a warning)
  C.check_ceilings(rooms)                        -> [notes]   rooms (gen_layout output 'rooms', or {name: clear height}) under 73 / 55
A note is a string that starts with 'problem:' (players cannot use it) or 'warning:' (they can, but not standing / walking normally).
gen_layout.build and gen_buildings.building put their notes under out['clearance'] (their geometry is unchanged).
primitives.stairs(..., strict=True) raises ValueError on a stair note.

Numbers: create/movement.py (PASS_* and the 16 u tread reported by worldofleveldesign.com; STANDABLE_NZ 0.7 reported by Valve's
CS:GO Mapper's Reference; CS2 assumed to match, not In-game verified). The lint itself is Unit tested (tools/tests/test_clearance.py).
Written by Claude (AI); not hand-written.
"""
import math
import movement as MV
import primitives as P

WALL_NZ = 0.02            # an up face with normal z under this is a wall (about 89 degrees), not a slope


def _axis(rise):
    return P._axis_frame(rise)


def check_stairs(mins, maxs, steps, rise='+x', name='stairs'):
    """notes for a primitives.stairs(mins, maxs, steps, rise) block: riser height and tread depth"""
    if steps < 1: return ['problem: %s: steps must be >= 1' % name]
    ax, _ = _axis(rise)
    riser = (maxs[2] - mins[2]) / steps; tread = (maxs[ax] - mins[ax]) / steps
    out = []
    if riser > MV.STEP + 1e-6:
        out.append('problem: %s: riser %g u is over the %g u step height: players have to jump each step' % (name, riser, MV.STEP))
    if tread < MV.STAIR_TREAD_MIN - 1e-6:
        out.append('problem: %s: tread %g u is under %g u' % (name, tread, MV.STAIR_TREAD_MIN))
    slope = math.degrees(math.atan2(riser, tread)) if tread > 0 else 90.0
    if not out and slope > MV.MAX_WALK_DEG + 1e-6:
        out.append('warning: %s: %.1f degrees between nosings is steeper than a walkable slope (%.1f): a smoothing clip '
                   '(autoclip.stair_clip) would make players slide' % (name, slope, MV.MAX_WALK_DEG))
    return out


def stairs_for(height, run=None, riser=8.0):
    """steps for a flight `height` high: risers of at most `riser` u; run (the flight's length) defaults to steps x 16 u treads"""
    if height <= 0: raise ValueError('height must be > 0')
    if riser > MV.STEP: raise ValueError('riser %g is over the %g u step height' % (riser, MV.STEP))
    steps = int(math.ceil(height / float(riser) - 1e-9))
    if run is None: run = steps * MV.STAIR_TREAD_MIN
    tread = run / float(steps)
    if tread < MV.STAIR_TREAD_MIN - 1e-9:
        raise ValueError('run %g is too short for %d steps: needs %g u (treads of %g)' % (run, steps, steps * MV.STAIR_TREAD_MIN, MV.STAIR_TREAD_MIN))
    return {'steps': steps, 'riser': height / float(steps), 'tread': tread, 'run': float(run)}


def slopes(shape):
    """[(face index, degrees from flat)] for every up face that is neither flat floor nor a wall"""
    verts, faces, _ = shape; out = []
    for i, f in enumerate(faces):
        nz = P._unit(P.newell(verts, f))[2]
        if WALL_NZ < nz < MV.FLAT_NZ: out.append((i, math.degrees(math.acos(min(1.0, nz)))))
    return out


def check_shape(shape, name='', surf=False):
    """notes for up faces players slide down (steeper than MAX_WALK_DEG); a surf ramp (surf=True, or 'surf' in the name) is meant to"""
    if surf or 'surf' in name.lower(): return []
    out = []
    for i, deg in slopes(shape):
        if math.cos(math.radians(deg)) < MV.STANDABLE_NZ - 1e-9:
            out.append('problem: %sface %d: %.1f degree slope players slide on (walkable up to %.1f)' % (name + ' ' if name else '', i, deg, MV.MAX_WALK_DEG))
    return out


def _opening(what, w, h):
    if w < MV.PASS_WIDTH - 1e-6: return ['problem: %s: %g u wide, players need %g' % (what, w, MV.PASS_WIDTH)]
    if h < MV.PASS_CROUCH - 1e-6: return ['problem: %s: %g u high, under the %g u a crouching player needs' % (what, h, MV.PASS_CROUCH)]
    if h < MV.PASS_STAND - 1e-6: return ['warning: %s: %g u high: crouch only (standing needs %g)' % (what, h, MV.PASS_STAND)]
    return []


def check_openings(doors):
    """doors: gen_layout.build output (its 'doors'), or a list of {'width', 'height', 'between' | 'name'} / (width, height)"""
    if isinstance(doors, dict): doors = doors.get('doors', [])
    out = []
    for k, d in enumerate(doors):
        if isinstance(d, dict):
            w, h = float(d['width']), float(d['height'])
            what = 'door ' + ('-'.join(d['between']) if d.get('between') else d.get('name', str(k)))
        else:
            w, h = float(d[0]), float(d[1]); what = 'door %d' % k
        out += _opening(what, w, h)
    return out


def check_ceilings(rooms):
    """rooms: {name: {'height': clear height}} (gen_layout output 'rooms') or {name: clear height}"""
    out = []
    for n, r in rooms.items():
        h = float(r['height'] if isinstance(r, dict) else r)
        if h < MV.PASS_CROUCH - 1e-6: out.append('problem: room %s: ceiling %g u high, under the %g u a crouching player needs' % (n, h, MV.PASS_CROUCH))
        elif h < MV.PASS_STAND - 1e-6: out.append('warning: room %s: ceiling %g u high: crouch only (standing needs %g)' % (n, h, MV.PASS_STAND))
    return out
