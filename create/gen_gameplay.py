"""Gameplay setup: competitive plans (defuse / hostage / wingman) with spawn grids, buyzones, bomb sites and timings; game modes (deathmatch,
arms race, aim, surf, bhop, kz) with their convars; movement-course pieces (surf ramps, bhop platforms, start / finish zones).

  plan = competitive('defuse', anchors={'t': (x, y, z), 'ct': (...), 'a': (...), 'b': (...)}, paths={'t-a': [(x, y), ...], ...})
       -> {'spawns': {2: [...], 3: [...]}, 'buyzones': {2: box, 3: box}, 'sites': {'a': box, ...}, 'hostages': [...], 'rescue': box,
           'timings': {'t-a': {'units', 'speed', 'team_s', 'knife_s', 'rifle_s'}, ...}, 'balance': [...warnings]}
     team_s: the path at the team's rifle speed (T 215, CT 225 u/s; create/movement.py); timing='knife' balances on knife_s instead
     (wingman: one site 'a', 2 + 2 spawns; hostage: hostages at 'b' (or 'a'), rescue zone at the CT spawn)
  place_competitive(plan, group)                 entities + buyzone / site / rescue / bomb-reset brushes into the vmaplib map
     (func_bomb_target gets bomb_site_designation 0 for A, 1 for B: csgo.fgd choices, default 0 = 'A')
  competitive(..., reserve=11, spacing=64, hostages=4, walls=[box, ...], bomb_reset=[box, ...]) or **STANDARD: tiered spawns
     (the first per_team at priority 0 nearest the anchor, `reserve` more at priority 1, keys priority + enabled 1), hostages on a ring,
     a balance note for spawns closer than 128 u to each other or to a wall box (csgo.fgd advice; wall_boxes(layout) from gen_layout).
     Opt-in: reserve None / 0, spacing None / 48, hostages None keep the pre-20 Dec 2026 spawn / hostage output byte for byte.
  dm_spawns(areas, count=24, min_gap=128, wall_clear=64, seed=1, cls='info_deathmatch_spawn' | 'armsrace')
       -> {'spawns': [{'cls', 'origin', 'angles'}], 'warnings': [...]}   Poisson-disc points in room interiors; place_dm_spawns(plan, group)
  mode_config(mode, **overrides) -> mechkit "mode" config {name, commands, give};  MODES[mode]['launch'] = the game_type / game_mode line
  surf_ramp(start_xy, end_xy, z_top, width=256, height=256, angle=50)   bhop_platforms(start_xyz, count, gap=160, size=64, rise=0)
  course_zones(start_box, finish_box, name='kz')  -> trigger shapes wired to mechkit's race minigame (<name>_cp_0 / _cp_1)
Timings use cs2-map-mcp's rule of thumb: CT should reach each site 5-10 s before T. Speeds come from create/movement.py (community
tables, not In-game verified): each team at its rifle's speed (T AK-47 215, CT M4A4 225 u/s) by default, or both at knife speed (250).

Ported from competitive.py (add_comp_plan, timings), modes.py (mode_setup, add_surf_ramp, add_bhop_platforms, add_movement_course) of
cs2-map-mcp by Rmgs123 (github.com/Rmgs123/cs2-map-mcp, MIT). Fresh code; their bot-round playtests are live-game (autoport's part).
"""
import math, random
import primitives as P
import movement as MV

KNIFE, RIFLE = MV.WEAPON_SPEED['knife'], MV.WEAPON_SPEED['ak47']       # 250, 215 (knife_s / rifle_s, kept for older readers)
TEAM_SPEED = dict(MV.TEAM_SPEED)                                         # {'t': 215, 'ct': 225}
SITE_DESIGNATION = {'a': 0, 'b': 1}          # func_bomb_target bomb_site_designation choices in the installed csgo.fgd (checked 20 Dec 2026); default 0 = 'A'
FGD_SPAWN_GAP = 128.0                        # csgo.fgd info_player_*: "at least 128 units away from each other and surrounding walls"
STANDARD = {'reserve': 11, 'spacing': 64.0, 'hostages': 4}   # opt-in: 5 + 11 = 16 per team (casual size); FGD "usually four hostages"
MODES = {
    'casual':     {'launch': 'game_type 0; game_mode 0', 'commands': []},
    'wingman':    {'launch': 'game_type 0; game_mode 2', 'commands': []},
    'deathmatch': {'launch': 'game_type 1; game_mode 2', 'commands': ['mp_respawn_on_death_t 1', 'mp_respawn_on_death_ct 1', 'mp_buy_anywhere 1',
                                                                      'mp_respawn_immunitytime 2', 'mp_teammates_are_enemies 1']},
    'armsrace':   {'launch': 'game_type 1; game_mode 0', 'commands': ['mp_respawn_on_death_t 1', 'mp_respawn_on_death_ct 1']},
    'aim':        {'launch': 'game_type 3; game_mode 0', 'commands': ['mp_buy_anywhere 0', 'mp_buytime 0', 'mp_freezetime 0'], 'give': ['weapon_ak47', 'weapon_m4a1_silencer']},
    'surf':       {'launch': 'game_type 3; game_mode 0', 'commands': ['sv_airaccelerate 150', 'sv_staminamax 0', 'sv_falldamage_scale 0',
                                                                    'mp_respawn_on_death_t 1', 'mp_respawn_on_death_ct 1', 'mp_freezetime 0']},
    'bhop':       {'launch': 'game_type 3; game_mode 0', 'commands': ['sv_enablebunnyhopping 1', 'sv_autobunnyhopping 1', 'sv_staminamax 0',
                                                                    'sv_staminajumpcost 0', 'sv_staminalandcost 0', 'sv_falldamage_scale 0', 'mp_freezetime 0']},
    'kz':         {'launch': 'game_type 3; game_mode 0', 'commands': ['sv_staminamax 0', 'sv_falldamage_scale 0', 'mp_respawn_on_death_t 1',
                                                                    'mp_respawn_on_death_ct 1', 'mp_freezetime 0']},
}


def _grid(centre, n, spacing=48.0, height=8.0, cols=None):
    cols = cols or max(1, int(math.ceil(math.sqrt(n))))
    rows = int(math.ceil(n / cols))
    x0 = centre[0] - (cols - 1) * spacing / 2; y0 = centre[1] - (rows - 1) * spacing / 2
    return [[x0 + (i % cols) * spacing, y0 + (i // cols) * spacing, centre[2] + height] for i in range(n)]


def _box_around(points, pad=64.0, zpad=(0.0, 128.0)):
    xs = [p[0] for p in points]; ys = [p[1] for p in points]; zs = [p[2] for p in points]
    return [[min(xs) - pad, min(ys) - pad, min(zs) - 8 - zpad[0]], [max(xs) + pad, max(ys) + pad, max(zs) + zpad[1]]]


def path_length(points):
    return sum(math.dist(a[:2], b[:2]) for a, b in zip(points, points[1:]))


def team_seconds(units, team, timing='team'):
    """seconds to walk `units` for team 't' / 'ct': at its rifle speed (timing='team') or at knife speed (timing='knife')"""
    return units / (KNIFE if timing == 'knife' else TEAM_SPEED[team])


def _flat(box):
    """[x0, y0, x1, y1] or [[x0, y0, z0], [x1, y1, z1]] -> (x0, y0, x1, y1, z0 or None)"""
    if len(box) == 4: return tuple(float(v) for v in box) + (None,)
    (a, b) = box
    return (min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]), float(min(a[2], b[2])))


def _box_gap(p, box):
    """XY distance from point p to a box (0 inside)"""
    x0, y0, x1, y1, _ = _flat(box)
    return math.hypot(max(x0 - p[0], 0, p[0] - x1), max(y0 - p[1], 0, p[1] - y1))


def wall_boxes(layout):
    """bounding boxes of gen_layout.build()'s wall shapes (door holes are inside the box, so a check against them is conservative)"""
    out = []
    for name, shape in layout['shapes']:
        if not name.startswith('wall_'): continue
        v = shape[0]
        out.append([[min(p[i] for p in v) for i in range(3)], [max(p[i] for p in v) for i in range(3)]])
    return out


def _tiered(centre, first, reserve, spacing):
    """grid of first + reserve, nearest the centre first (the priority-0 group sits in the middle)"""
    pts = _grid(centre, first + reserve, spacing)
    return sorted(pts, key=lambda p: (round(math.dist(p[:2], centre[:2]), 6), p[1], p[0]))


def competitive(kind, anchors, paths=None, per_team=None, site_size=(384, 384, 160), timing='team', reserve=None, spacing=None, hostages=None,
                walls=None, bomb_reset=None):
    if timing not in ('team', 'knife'): raise ValueError("timing: 'team' (T 215, CT 225 u/s) or 'knife' (250 u/s)")
    if kind not in ('defuse', 'hostage', 'wingman'): raise ValueError('kind: defuse, hostage or wingman')
    need = {'t', 'ct', 'a'} | ({'b'} if kind == 'defuse' else set())
    if need - set(anchors): raise ValueError('anchors needed: %s' % ', '.join(sorted(need)))
    n = per_team or (2 if kind == 'wingman' else 5)
    gap = 48.0 if spacing is None else float(spacing)          # None / 48 and reserve None / 0: the pre-20 Dec 2026 output exactly
    extra = int(reserve or 0)
    if extra > 0:
        spawns = {2: _tiered(anchors['t'], n, extra, gap), 3: _tiered(anchors['ct'], n, extra, gap)}
        prio = {t: [0] * n + [1] * extra for t in (2, 3)}
    else:
        spawns = {2: _grid(anchors['t'], n, gap), 3: _grid(anchors['ct'], n, gap)}
        prio = None
    plan = {'kind': kind, 'spawns': spawns, 'buyzones': {t: _box_around(s) for t, s in spawns.items()}, 'sites': {}, 'hostages': [],
            'rescue': None, 'timings': {}, 'balance': [], 'priority': prio, 'bomb_reset': [list(map(list, b)) for b in (bomb_reset or [])]}
    if bomb_reset and kind == 'hostage': raise ValueError('bomb_reset boxes are for defuse / wingman plans')
    if gap < FGD_SPAWN_GAP:
        plan['balance'].append('spawns %g u apart: csgo.fgd advises at least %g u between spawns' % (gap, FGD_SPAWN_GAP))
    for team, pts in spawns.items():
        near = [(round(_box_gap(p, w)), i) for i, p in enumerate(pts) for w in (walls or []) if _box_gap(p, w) < FGD_SPAWN_GAP]
        if near:
            plan['balance'].append('team %d: %d spawn(s) closer than %g u to a wall (closest %d u; csgo.fgd advice)'
                                   % (team, len({i for _, i in near}), FGD_SPAWN_GAP, min(d for d, _ in near)))
    sx, sy, sz = site_size
    if kind in ('defuse', 'wingman'):
        for s in (['a', 'b'] if kind == 'defuse' else ['a']):
            c = anchors[s]; plan['sites'][s] = [[c[0] - sx / 2, c[1] - sy / 2, c[2]], [c[0] + sx / 2, c[1] + sy / 2, c[2] + sz]]
    else:
        h = anchors.get('b', anchors['a'])
        if hostages is None: plan['hostages'] = [[h[0] + dx, h[1], h[2] + 8] for dx in (-48, 48)]
        else:
            r = max(48.0, 24.0 * hostages / math.pi)               # ring: at least ~48 u between neighbours
            plan['hostages'] = [[round(h[0] + r * math.cos(2 * math.pi * i / hostages), 3), round(h[1] + r * math.sin(2 * math.pi * i / hostages), 3),
                                 h[2] + 8] for i in range(int(hostages))]
        plan['rescue'] = _box_around(spawns[3], 128)
    paths = paths or {}
    for team in ('t', 'ct'):
        for s in ([k for k in ('a', 'b') if k in anchors]):
            key = '%s-%s' % (team, s)
            pts = paths.get(key) or [anchors[team], anchors[s]]
            L = path_length([tuple(p) + (0,) * (3 - len(p)) for p in pts])
            plan['timings'][key] = {'units': round(L), 'speed': KNIFE if timing == 'knife' else TEAM_SPEED[team], 'team_s': round(team_seconds(L, team, timing), 1),
                                    'knife_s': round(L / KNIFE, 1), 'rifle_s': round(L / RIFLE, 1), 'straight_line': key not in paths}
    for s in [k for k in ('a', 'b') if k in anchors]:
        t, c = plan['timings'].get('t-' + s), plan['timings'].get('ct-' + s)
        if t and c:
            lead = t['team_s'] - c['team_s']
            if lead < 5: plan['balance'].append('site %s: CT arrives only %.1f s before T (aim for 5-10 s)' % (s, lead))
            elif lead > 12: plan['balance'].append('site %s: CT arrives %.1f s before T: T can hardly take it' % (s, lead))
    return plan


def place_competitive(plan, group='comp'):
    import mechkit
    nodes = []
    for team, cls in ((2, 'info_player_terrorist'), (3, 'info_player_counterterrorist')):
        prio = (plan.get('priority') or {}).get(team)
        for i, p in enumerate(plan['spawns'][team]):
            keys = {'priority': prio[i], 'enabled': 1} if prio else {}
            nodes.append(P.entity(cls, p, (0, 0, 0), group=group, strict=False, **keys))
    for team, box in plan['buyzones'].items():
        nodes.append(mechkit._brush_loose('func_buyzone', P.box(box[0], box[1], 'materials/tools/toolstrigger.vmat'), group, {'TeamNum': team}))
    for s, box in plan['sites'].items():
        nodes.append(mechkit._brush_loose('func_bomb_target', P.box(box[0], box[1], 'materials/tools/toolstrigger.vmat'), group,
                                         {'targetname': 'site_' + s, 'bomb_site_designation': SITE_DESIGNATION[s]}))
    for i, box in enumerate(plan.get('bomb_reset') or []):
        nodes.append(mechkit._brush_loose('trigger_bomb_reset', P.box(box[0], box[1], 'materials/tools/toolstrigger.vmat'), group,
                                          {'targetname': 'bomb_reset_%d' % i}))
    for h in plan['hostages']: nodes.append(P.entity('hostage_entity', h, group=group, strict=False))
    if plan['rescue']:
        nodes.append(mechkit._brush_loose('func_hostage_rescue', P.box(plan['rescue'][0], plan['rescue'][1], 'materials/tools/toolstrigger.vmat'), group, {}))
    for team in (2, 3):
        c = plan['spawns'][team][0]
        nodes.append(P.entity('point_nav_walkable', (c[0], c[1], c[2] - 4), group=group, strict=False))
    return nodes


# ---------------------------------------------------------------- deathmatch / arms race spawns
DM_CLASSES = {'info_deathmatch_spawn': None, 'armsrace': ('info_armsrace_terrorist', 'info_armsrace_counterterrorist')}


def _areas(areas, floor=0.0):
    """-> ('boxes', [(x0, y0, x1, y1, z)]) or ('points', [(x, y, z)]). Takes gen_layout.build() output, rects, 3D boxes or walk points"""
    if isinstance(areas, dict):
        rooms = areas.get('rooms', areas)
        rooms = [r if isinstance(r, dict) else {'box': r} for r in rooms.values()]          # build() output or a plan's raw rects
        return 'boxes', [tuple(float(v) for v in r['box']) + (float(r.get('z', floor)),) for r in rooms]
    areas = list(areas)
    if not areas: raise ValueError('dm_spawns: no areas')
    first = areas[0]
    if len(first) == 3 and all(isinstance(v, (int, float)) for v in first):
        return 'points', [tuple(float(v) for v in p) for p in areas]
    out = []
    for b in areas:
        x0, y0, x1, y1, z = _flat(b)
        out.append((x0, y0, x1, y1, floor if z is None else z))
    return 'boxes', out


def _poisson(boxes, r, rng, k=30):
    """Bridson's Poisson-disc sampling (SIGGRAPH 2007 sketch) over several rectangles sharing one background grid, so no two
    samples anywhere are closer than r. -> [(x, y, z, box index)]"""
    cell = r / math.sqrt(2); grid = {}; out = []
    def ok(x, y):
        gx, gy = int(math.floor(x / cell)), int(math.floor(y / cell))
        for i in range(gx - 2, gx + 3):
            for j in range(gy - 2, gy + 3):
                q = grid.get((i, j))
                if q is not None and math.hypot(q[0] - x, q[1] - y) < r: return False
        return True
    def add(x, y, z, bi):
        grid[(int(math.floor(x / cell)), int(math.floor(y / cell)))] = (x, y); out.append((x, y, z, bi))
    for bi, (x0, y0, x1, y1, z) in enumerate(boxes):
        if x1 < x0 or y1 < y0: continue
        inside = lambda x, y: x0 <= x <= x1 and y0 <= y <= y1
        seed = None
        for _ in range(k):
            x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
            if ok(x, y): seed = (x, y); break
        if seed is None: continue
        add(seed[0], seed[1], z, bi); active = [seed]
        while active:
            i = rng.randrange(len(active)); ax, ay = active[i]
            for _ in range(k):
                a = rng.uniform(0, 2 * math.pi); d = rng.uniform(r, 2 * r)
                x, y = ax + d * math.cos(a), ay + d * math.sin(a)
                if inside(x, y) and ok(x, y):
                    add(x, y, z, bi); active.append((x, y)); break
            else:
                active.pop(i)
    return out


def _spread(pts, count):
    """farthest-point subset of `count` points (deterministic: starts from the first), so a cap keeps the spread"""
    if len(pts) <= count: return list(pts)
    pick = [0]; best = [math.dist(p[:2], pts[0][:2]) for p in pts]
    while len(pick) < count:
        i = max(range(len(pts)), key=lambda j: (best[j], -j))
        pick.append(i)
        best = [min(b, math.dist(p[:2], pts[i][:2])) for b, p in zip(best, pts)]
    return [pts[i] for i in sorted(pick)]


def _yaw_far_wall(x, y, box):
    """yaw (degrees) toward the farthest wall of the room: the longest look across it"""
    x0, y0, x1, y1 = box[:4]
    return max(((x1 - x, 0.0), (x - x0, 180.0), (y1 - y, 90.0), (y - y0, 270.0)))[1]


def dm_spawns(areas, count=24, min_gap=128.0, wall_clear=64.0, seed=1, cls='info_deathmatch_spawn', anchors=None, height=8.0, floor=0.0):
    """deathmatch / arms race spawns spread over room interiors.
    areas: gen_layout.build() output, room rects [x0, y0, x1, y1] (z = floor), 3D boxes [[x0, y0, z0], [x1, y1, z1]] (z0 = floor), or walk
    points [(x, y, z)] (e.g. a nav sample); rooms are shrunk by wall_clear, points are thinned to min_gap.
    cls 'armsrace' splits the points into info_armsrace_terrorist / _counterterrorist halves by distance to anchors (t, ct); by default the
    two points farthest apart. -> {'spawns': [{'cls', 'origin', 'angles'}], 'warnings': [...]}"""
    if cls not in DM_CLASSES: raise ValueError("cls: 'info_deathmatch_spawn' or 'armsrace'")
    rng = random.Random(seed); warnings = []
    kind, data = _areas(areas, floor)
    if kind == 'boxes':
        shrunk = [(x0 + wall_clear, y0 + wall_clear, x1 - wall_clear, y1 - wall_clear, z) for x0, y0, x1, y1, z in data]
        for (x0, y0, x1, y1, _), b in zip(shrunk, data):
            if x1 < x0 or y1 < y0: warnings.append('room %s is narrower than 2 x wall_clear (%g u): no spawns in it' % (list(b[:4]), wall_clear))
        pts = _poisson(shrunk, float(min_gap), rng)
    else:
        order = list(range(len(data))); rng.shuffle(order); pts = []
        for i in order:
            p = data[i]
            if all(math.dist(p[:2], q[:2]) >= min_gap for q in pts): pts.append(p + (None,))
    if len(pts) < count:
        warnings.append('only %d of %d spawns fit at min_gap %g u (wall_clear %g u): add rooms or lower count' % (len(pts), count, min_gap, wall_clear))
    pts = _spread(pts, count)
    spawns = []
    for x, y, z, bi in pts:
        if bi is not None: yaw = _yaw_far_wall(x, y, data[bi])
        else:
            far = max(data, key=lambda q: math.dist(q[:2], (x, y)))
            yaw = math.degrees(math.atan2(far[1] - y, far[0] - x)) % 360.0
        spawns.append({'cls': cls, 'origin': [round(x, 2), round(y, 2), round(z + height, 2)], 'angles': [0.0, round(yaw, 1), 0.0]})
    if cls == 'armsrace' and spawns:
        if anchors is None:
            pairs = [(math.dist(a['origin'][:2], b['origin'][:2]), i, j) for i, a in enumerate(spawns) for j, b in enumerate(spawns) if i < j]
            _, i, j = max(pairs) if pairs else (0, 0, 0)
            anchors = (spawns[i]['origin'], spawns[j]['origin'])
        t, ct = anchors
        ranked = sorted(range(len(spawns)), key=lambda k: (math.dist(spawns[k]['origin'][:2], t[:2]) - math.dist(spawns[k]['origin'][:2], ct[:2]), k))
        half = (len(spawns) + 1) // 2
        for r, k in enumerate(ranked): spawns[k]['cls'] = DM_CLASSES['armsrace'][0 if r < half else 1]
    return {'spawns': spawns, 'warnings': warnings, 'min_gap': min_gap, 'wall_clear': wall_clear}


def place_dm_spawns(plan, group='dm'):
    """the spawn entities; strict (classes and keys checked) when an FGD catalog is loaded (CS2 installed)"""
    try: strict = bool(P._cat().classes)
    except Exception: strict = False
    return [P.entity(s['cls'], s['origin'], s['angles'], group=group, strict=strict, enabled=1) for s in plan['spawns']]


def mode_config(mode, **overrides):
    if mode not in MODES: raise ValueError('mode must be one of %s' % ', '.join(MODES))
    m = MODES[mode]
    cfg = {'name': mode, 'commands': list(m['commands']), 'every_round': True}
    if m.get('give'): cfg['give'] = list(m['give'])
    cfg.update(overrides)
    return cfg


def surf_ramp(start, end, z_top, width=256.0, height=256.0, angle=50.0, mat='materials/dev/reflectivity_50.vmat'):
    """a triangular surf ramp from start to end (axis-aligned line); its two faces slope `angle` degrees (surfable: 45-60)"""
    (sx, sy), (ex, ey) = start, end
    half = height / math.tan(math.radians(angle))
    prof = [(-half, z_top - height), (half, z_top - height), (0.0, z_top)]
    if abs(ey - sy) < 1e-6:
        x0, x1 = sorted((sx, ex))
        return P.extrude([(p[0] + sy, p[1]) for p in prof], x1 - x0, 'yz', (x0, 0, 0), mat)
    if abs(ex - sx) < 1e-6:
        y0, y1 = sorted((sy, ey))
        return P.extrude([(p[0] + sx, p[1]) for p in prof], y1 - y0, 'xz', (0, y0, 0), mat)
    raise ValueError('surf_ramp takes an axis-aligned line')


def bhop_platforms(start, count=8, gap=160.0, size=64.0, rise=0.0, direction=(1, 0), thick=16.0, mat='materials/dev/reflectivity_70.vmat'):
    """a row of small platforms `gap` apart (edge to edge), each `rise` higher than the last"""
    dx, dy = direction; L = math.hypot(dx, dy); dx, dy = dx / L, dy / L
    out = []
    for i in range(count):
        cx = start[0] + dx * i * (size + gap); cy = start[1] + dy * i * (size + gap); z = start[2] + rise * i
        out.append(('bhop_%d' % i, P.box((cx - size / 2, cy - size / 2, z - thick), (cx + size / 2, cy + size / 2, z), mat)))
    return out


def course_zones(start_box, finish_box, name='kz', script='mech', group='course'):
    """start / finish triggers that drive mechkit's race minigame {'kind': 'race', 'name': name, 'checkpoints': 2}"""
    import mechkit
    return [mechkit.trigger(P.box(start_box[0], start_box[1], 'materials/tools/toolstrigger.vmat'), name + '_cp_0', script, 'OnEndTouch', group=group),
            mechkit.trigger(P.box(finish_box[0], finish_box[1], 'materials/tools/toolstrigger.vmat'), name + '_cp_1', script, 'OnStartTouch', group=group)]
