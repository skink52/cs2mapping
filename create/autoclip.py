"""Player clip for generated geometry: a smooth ramp over stairs and a cap over low rails, as tool-material meshes.

  import autoclip as AC
  AC.stair_clip(mins, maxs, steps, rise='+x', mat=PLAYERCLIP)  -> shape   for primitives.stairs(mins, maxs, steps, rise): the top runs
        through every step nosing (never above one), flat over the last tread, solid down to mins z; ValueError if steeper than
        movement.MAX_WALK_DEG (players would slide down the clip)
  AC.rail_clip(path, height, thickness, top=PLAYER_HEIGHT + 8, grenade=False) -> shape | None   a swept clip wall over a rail / fence
        lower than movement.CROUCH_JUMP_HEIGHT (66.02), from the path's z up to `top`; None for rails players can't get over anyway.
        grenade=True: grenade clip instead (stops grenades, not players)
  AC.from_shapes([(name, shape)], grenade=False) -> {'shapes': [(name, shape)], 'skipped': [notes]}   by name: 'stair' -> stair_clip
        (steps and rise read from the tread faces), 'rail' / 'fence' / 'railing' / 'barrier' -> a box clip over an axis-aligned part
  primitives.stairs(..., clip=True) -> (stairs, clip);  gen_world.fence(..., clip=True) appends ('playerclip', clip)
Clips are opt-in (new builds only; default outputs are unchanged). A rail clip reaches 80 u, so it also stops players jumping over
the rail: use it only where the rail is meant as a barrier. from_shapes judges a rail by its own height, not its top over the floor.

Tool materials (paths seen in CS2's VPK listings by a researcher, Dec 2026): core materials/tools/toolsplayerclip.vmat and toolsclip.vmat;
csgo materials/tools/toolsgrenadeclip.vmat and toolsblockbullets_cs.vmat. tools/tests/test_autoclip.py checks they exist where CS2 is installed.
Practice: a smooth clip ramp over stairs (no step bobbing, no snagging) and a cap over low rails so players can't stand on them are
reported by TF2Maps community threads (Source 1). The CS2 benefit is Untested; the shapes are Unit tested.
Written by Claude (AI); not hand-written.
"""
import math
import movement as MV
import primitives as P

PLAYERCLIP = 'materials/tools/toolsplayerclip.vmat'
CLIP = 'materials/tools/toolsclip.vmat'
GRENADECLIP = 'materials/tools/toolsgrenadeclip.vmat'
BLOCKBULLETS = 'materials/tools/toolsblockbullets_cs.vmat'
TOOL_MATERIALS = (PLAYERCLIP, CLIP, GRENADECLIP, BLOCKBULLETS)

RAIL_NAMES = ('rail', 'fence', 'railing', 'barrier')


def stair_clip(mins, maxs, steps, rise='+x', mat=PLAYERCLIP):
    if steps < 1: raise ValueError('steps >= 1')
    ax, sg = P._axis_frame(rise)
    lo, hi = mins[ax], maxs[ax]
    run = (hi - lo) / steps; h = (maxs[2] - mins[2]) / steps
    deg = math.degrees(math.atan2(h, run))
    if steps > 1 and deg > MV.MAX_WALK_DEG + 1e-9:
        raise ValueError('stair clip slope %.2f degrees is steeper than walkable (%.2f): longer treads or lower risers' % (deg, MV.MAX_WALK_DEG))
    start = lo if sg > 0 else hi; end = hi if sg > 0 else lo; d = run * sg
    z0, top = mins[2], maxs[2]
    last = start + d * (steps - 1)                       # nosing of the top tread
    prof = [(start, z0), (start, z0 + h), (last, top), (end, top), (end, z0)]
    prof = [p for i, p in enumerate(prof) if i == 0 or abs(p[0] - prof[i - 1][0]) + abs(p[1] - prof[i - 1][1]) > 1e-9]
    if P._area2(prof) < 0: prof = prof[::-1]
    return P._profile_solid(prof, ax, (mins[1 - ax], maxs[1 - ax]), mat)


def nosings(mins, maxs, steps, rise='+x'):
    """[(along, z)] the front edge of each tread of primitives.stairs(mins, maxs, steps, rise)"""
    ax, sg = P._axis_frame(rise)
    run = (maxs[ax] - mins[ax]) / steps; h = (maxs[2] - mins[2]) / steps
    start = mins[ax] if sg > 0 else maxs[ax]
    return [(start + run * sg * i, mins[2] + h * (i + 1)) for i in range(steps)]


def rail_clip(path, height, thickness, top=None, grenade=False, mat=None):
    if top is None: top = MV.PLAYER_HEIGHT + 8
    if height >= MV.CROUCH_JUMP_HEIGHT: return None
    mat = mat or (GRENADECLIP if grenade else PLAYERCLIP)
    path = [(p[0], p[1], p[2] if len(p) > 2 else 0.0) for p in path]
    if len(path) < 2: raise ValueError('a path needs 2+ points')
    half = thickness / 2.0                                # reach past the end posts (centred on the end points)
    def past(a, b):
        d = P._unit((a[0] - b[0], a[1] - b[1], 0.0)); return (a[0] + d[0] * half, a[1] + d[1] * half, a[2])
    path = [past(path[0], path[1])] + path[1:-1] + [past(path[-1], path[-2])]
    # sweep keeps the section square to each segment, which lowers it by cos(slope) on a slope: grow it so it reaches `top` everywhere
    cos = min(math.hypot(b[0] - a[0], b[1] - a[1]) / max(1e-9, math.dist(a, b)) for a, b in zip(path, path[1:]))
    t = float(top) / max(cos, 0.2)
    return P.sweep(path, P.rect(float(thickness), t, (0.0, t / 2.0)), False, mat)


def _bounds(shape):
    v = shape[0]
    return tuple(min(p[k] for p in v) for k in range(3)), tuple(max(p[k] for p in v) for k in range(3))


def _stairs_params(shape):
    """(steps, rise) of a primitives.stairs shape, from its tread faces"""
    verts, faces, _ = shape
    treads = []
    for f in faces:
        if P._unit(P.newell(verts, f))[2] > 0.99:
            pts = [verts[i] for i in f]
            treads.append((sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts), pts[0][2]))
    lo, hi = _bounds(shape)
    treads = [t for t in treads if t[2] > lo[2] + 1e-6]
    if len(treads) < 2: return len(treads), None
    a, b = min(treads, key=lambda t: t[2]), max(treads, key=lambda t: t[2])
    dx, dy = b[0] - a[0], b[1] - a[1]
    rise = ('+x' if dx > 0 else '-x') if abs(dx) >= abs(dy) else ('+y' if dy > 0 else '-y')
    return len(treads), rise


def from_shapes(named, grenade=False):
    out, skipped = [], []
    for name, shape in named:
        low = name.lower()
        if 'stair' in low:
            steps, rise = _stairs_params(shape)
            if not rise: skipped.append('%s: fewer than 2 treads, no stair clip' % name); continue
            lo, hi = _bounds(shape)
            try: out.append((name + '_clip', stair_clip(lo, hi, steps, rise, mat=GRENADECLIP if grenade else PLAYERCLIP)))
            except ValueError as e: skipped.append('%s: %s' % (name, e))
        elif any(k in low for k in RAIL_NAMES):
            lo, hi = _bounds(shape)
            if hi[2] - lo[2] >= MV.CROUCH_JUMP_HEIGHT: continue
            if min(hi[0] - lo[0], hi[1] - lo[1]) > 16:
                skipped.append('%s: not a thin axis-aligned part (bounds %s..%s): clip it with rail_clip(path, ...)' % (name, lo, hi)); continue
            top = lo[2] + MV.PLAYER_HEIGHT + 8
            out.append((name + '_clip', P.box(lo, (hi[0], hi[1], top), GRENADECLIP if grenade else PLAYERCLIP)))
    return {'shapes': out, 'skipped': skipped}
