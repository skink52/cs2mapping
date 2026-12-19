"""Read-only gameplay sanity checks of a .vmap: spawns, floors and headroom, sun / sky, light probes, lightmap resolution, nav seeds, buyzones.

  python mapsanity.py <map.vmap> [--json] [--mode classic|minigame|course|story] [--light] [--bsp <source.bsp>]

Never writes the map. Exit 0 = no errors, 1 = errors. Lines are SEVERITY<tab>CODE<tab>text.
--light: only the lighting checks (LIGHT_CODES: probe_oversize, probe_origin_void, probe_origin_solid, sky_moondome, sky_shell_missing), exit 1 on any;
the cs16 arena build (projects/cs21.6/tools/build_all.sh) and stage C step `probes` (probecover.light_checks) run them.

  error    spawn_missing        no enabled info_player_terrorist and no info_player_counterterrorist (nobody can join)
  error    spawn_in_floor       a spawn origin on or under the floor plane (cs2-map-mcp found CS2 rejects it: "all teams are full")
  warning  spawn_low            a spawn origin 0.05-2 u above the floor (imported spawns sit at 0.6-0.8 and play; 8 is the safe height)
  warning  team_missing         one team has no spawns (fine for one-team course maps; not reported with --mode story)
  warning  spawn_not_on_floor   no solid face within 130 u under a spawn (players drop, or spawn in the void)
  warning  spawn_headroom       something solid less than 72 u above a spawn's 32 x 32 footprint (player stuck)
  warning  spawn_too_close      two same-team spawns closer than 32 u (CS2 skips blocked spawns, so the team holds fewer players)
  warning  spawn_count          fewer spawns per team than --min-spawns (default 10 for minigame, 5 otherwise)
  warning  sun_missing          no light_environment (only matters for outdoor / baked light)
  warning  sky_missing          no env_sky and no sky material on any mesh
  warning  probe_missing        no light probe volume (players and weapons render near black)
  warning  probe_uncovered      spawns outside every light probe volume
  warning  probe_oversize       a probe volume over 128 voxels on an axis: CS2 widens its voxels to fit (cs16 r14: 24 u asked, 33-55 u baked)
  warning  probe_origin_void    a probe volume's origin outside its own box or in the void (rays from it leave the map on 2+ sides): with
                                "Ignore Unreachable Space" (flood_fill) the bake fills from the origin and the volume comes out inside
                                out, guns dark where the sun is (cs16 r15, nuke)
  warning  probe_origin_solid   a flood-filled probe volume's origin inside solid (rays from it hit back faces on 2+ sides): the same
                                inside-out bake (mg_kohztec_course boulder walls shadowed through solid walls, 7 Dec 2026);
                                tools/probefix.py moves origins into open air and tiles oversize volumes
  warning  sky_moondome         faces with a *_moondome material: guns go dark in walled sunlit spots in game (cs16 r15, dust2);
                                put toolsskybox on those faces and let env_sky draw the sky
  warning  sky_shell_missing    an env_sky but no toolsskybox face: nothing for CS2 to draw the sky on (cs16 r15, dust2 after a Hammer save)
  info     lightmapres_missing  no toolslightmapres volume (the bake picks a default resolution)
  info     nav_seed_missing     no point_nav_walkable / func_nav_markup WALKABLESEED (bots get no nav mesh)
  info     buyzone_uncovered    a func_buyzone exists but some spawns of its team stand outside every buyzone
  info     bombsite_missing     classic mode only: no func_bomb_target and no hostage entity
  warning  bombsite_designation_dup  two func_bomb_target with the same bomb_site_designation (unset = the FGD default 0, "A"): both
                                plant as one site
  warning  bombsite_place_missing a func_bomb_target whose centre is in no env_cs_place named Bombsite<letter> (place_name): compiled
                                CS2 navs on the PC hold no place names (7 navs read, 20 Dec 2026), so the place volume is the only
                                source, and the cs16 project's r7 notes report radar letters come from it; effect in game Untested
  info     places_none          a de_ / cs_ map with no env_cs_place: no callout names (needs the map name: run() passes it)
  info     nav_markup_unknown_tag  a func_nav_markup navProperty_NavGen / navProperty_NavAttributes value the FGD doesn't list
                                (NavGen WALKABLESEED / NONAV / NONAVNONSOLID / NONAVSPACE; NavAttributes AVOID / SPLIT)
  info     detail_props         --bsp <source .bsp>: its 'dprp' game lump holds detail props (grass sprites / models), which the
                                importer does not bring over; CS2 has no documented replacement (18 sampled BSPs held 0)

Floors and headroom are measured on solid mesh faces: world meshes and brush entities, minus trigger / volume classes, meshes with
physicsType none, and tool materials that don't collide (trigger, lightmapres, hint, skip, nav, fog, areaportal, skybox ...).

The checks follow check_map in cs2-map-mcp by Rmgs123 (github.com/Rmgs123/cs2-map-mcp, MIT), re-implemented on skink52's vmapedit with
thresholds from the ports (spawn spacing 32, minigame spawn counts).
"""
import argparse, collections, json, math, os, re, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vmapedit as V

NONSOLID_CLASSES = ('trigger_', 'func_buyzone', 'func_bomb_target', 'func_hostage_rescue', 'func_nav_', 'post_processing_volume',
                    'env_', 'func_water', 'func_illusionary', 'fog_volume', 'func_clip_vphysics', 'func_ladder', 'func_precipitation',
                    'func_dustmotes', 'func_smokevolume', 'func_no_defuse', 'func_nav_markup', 'point_')
NONSOLID_MATS = ('toolstrigger', 'toolslightmapres', 'toolshint', 'toolsskip', 'toolsnavattribute', 'toolsfog', 'toolsareaportal',
                 'toolsskybox', 'toolsblocklight', 'toolsoccluder', 'toolsbuyzone', 'toolsaudio', 'toolsnoportal', 'toolsclip_vphysics',
                 'toolsdotted', 'toolsbullet', 'toolsblockbullets', 'toolswater')
PROBE_CLASSES = ('env_light_probe_volume', 'env_combined_light_probe_volume')
PROBE_MAX_VOX = 128           # CS2 keeps about this many voxels an axis per volume (cs16 r14, 7 Dec 2026)
SKY_MATS = ('toolsskybox', 'moondome', 'sky')   # faces that close the map off at the sky (for the probe origin ray test)
SPAWN_CLASSES = {2: 'info_player_terrorist', 3: 'info_player_counterterrorist'}
SEV = {'spawn_missing': 'error', 'spawn_in_floor': 'error', 'spawn_low': 'warning', 'team_missing': 'warning', 'spawn_not_on_floor': 'warning', 'spawn_headroom': 'warning',
       'spawn_too_close': 'warning', 'spawn_count': 'warning', 'sun_missing': 'warning', 'sky_missing': 'warning',
       'probe_missing': 'warning', 'probe_uncovered': 'warning', 'probe_oversize': 'warning', 'probe_origin_void': 'warning', 'probe_origin_solid': 'warning',
       'sky_moondome': 'warning', 'sky_shell_missing': 'warning', 'lightmapres_missing': 'info', 'nav_seed_missing': 'info',
       'buyzone_uncovered': 'info', 'bombsite_missing': 'info', 'bombsite_designation_dup': 'warning', 'bombsite_place_missing': 'warning',
       'places_none': 'info', 'nav_markup_unknown_tag': 'info', 'detail_props': 'info'}
# from the local CS2 FGDs (csgo.fgd func_bomb_target / env_cs_place, core markup_volumes.fgd func_nav_markup), 20 Dec 2026;
# fgd_lists() rereads them from an installed CS2 and test_mapsanity checks they still match
BOMB_SITES = {'0': 'A', '1': 'B'}           # bomb_site_designation choices; the FGD default is 0
BOMB_SITE_DEFAULT = '0'
PLACE_KEY = 'place_name'
NAV_GEN_TAGS = ('WALKABLESEED', 'NONAV', 'NONAVNONSOLID', 'NONAVSPACE')
NAV_ATTR_TAGS = ('AVOID', 'SPLIT')
CELL = 64.0
LIGHT_CODES = ('probe_oversize', 'probe_origin_void', 'probe_origin_solid', 'sky_moondome', 'sky_shell_missing')


def _vec(s, default=(0.0, 0.0, 0.0)):
    try:
        p = [float(x) for x in str(s).replace(',', ' ').split()]
        return p[:3] if len(p) >= 3 else list(default)
    except ValueError:
        return list(default)


def _streams(m, md, part):
    pd = m.g(md, part)
    return {m.E[st]['name'].decode('utf-8', 'replace'): m.g(st, b'data') for st in (m.g(pd, b'streams') or [])} if pd is not None else {}


def mesh_faces(m, node):
    """-> [(material, [world xyz, ...])] for every face of a CMapMesh"""
    md = m.g(node, b'meshData')
    if md is None: return []
    dest, nxt = m.g(md, b'edgeVertexIndices') or [], m.g(md, b'edgeNextIndices') or []
    fe = m.g(md, b'faceEdgeIndices') or []
    fdi = m.g(md, b'faceDataIndices') or []
    vdi = m.g(md, b'vertexDataIndices') or []
    mats = [x.decode('utf-8', 'replace') if isinstance(x, (bytes, bytearray)) else str(x) for x in (m.g(md, b'materials') or [])]
    vs = _streams(m, md, b'vertexData')
    pos = next((v for k, v in vs.items() if k.startswith('position')), None)
    if not pos: return []
    fs = _streams(m, md, b'faceData')
    mi = next((v for k, v in fs.items() if k.startswith('materialindex')), None)
    o = m.g(node, b'origin', [0, 0, 0]); ang = m.g(node, b'angles', [0, 0, 0]); sc = m.g(node, b'scales', [1, 1, 1])
    world = [V.xform([p[0] * sc[0], p[1] * sc[1], p[2] * sc[2]], o, ang) for p in pos]
    out = []
    for f, h0 in enumerate(fe):
        loop, h = [], h0
        for _ in range(len(dest) + 1):
            loop.append(world[vdi[dest[h]]] if vdi else world[dest[h]])
            h = nxt[h]
            if h == h0: break
        mat = mats[mi[fdi[f]]] if (mi and fdi and mats and mi[fdi[f]] < len(mats)) else (mats[0] if mats else '')
        out.append((mat, loop))
    return out


def solid_triangles(m, keep_xy=None):
    """triangles of solid faces; keep_xy(set of cells) limits them to those over the given 64-unit cells"""
    tris = []
    def visit(node, owner_cls):
        t = m.type(node)
        if t == b'CMapEntity':
            owner_cls = m.cls(node).lower()
        if t == b'CMapMesh':
            phys = m.g(node, b'physicsType', b'default')
            phys = phys.decode() if isinstance(phys, (bytes, bytearray)) else str(phys)
            if phys.lower() != 'none' and not (owner_cls and owner_cls.startswith(NONSOLID_CLASSES)):
                for mat, loop in mesh_faces(m, node):
                    if any(x in mat.lower() for x in NONSOLID_MATS) or len(loop) < 3: continue
                    for i in range(1, len(loop) - 1):
                        tri = (loop[0], loop[i], loop[i + 1])
                        if keep_xy is not None:
                            x0 = int(math.floor(min(p[0] for p in tri) / CELL)); x1 = int(math.floor(max(p[0] for p in tri) / CELL))
                            y0 = int(math.floor(min(p[1] for p in tri) / CELL)); y1 = int(math.floor(max(p[1] for p in tri) / CELL))
                            if (x1 - x0 + 1) * (y1 - y0 + 1) <= 64:
                                if not any((cx, cy) in keep_xy for cx in range(x0, x1 + 1) for cy in range(y0, y1 + 1)): continue
                            elif not any(x0 <= cx <= x1 and y0 <= cy <= y1 for cx, cy in keep_xy): continue
                        tris.append(tri)
        for c in m.children(node): visit(c, owner_cls)
    visit(m.world, '')
    return tris


def z_at(tri, x, y):
    """z of the triangle's plane at (x, y) when (x, y) is inside its xy projection, else None"""
    (ax, ay, az), (bx, by, bz), (cx, cy, cz) = tri
    d = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
    if abs(d) < 1e-9: return None
    l1 = ((by - cy) * (x - cx) + (cx - bx) * (y - cy)) / d
    l2 = ((cy - ay) * (x - cx) + (ax - cx) * (y - cy)) / d
    l3 = 1 - l1 - l2
    if min(l1, l2, l3) < -1e-6: return None
    return l1 * az + l2 * bz + l3 * cz


def floor_below(tris, p, start=2.0, drop=130.0):
    best = None
    for t in tris:
        z = z_at(t, p[0], p[1])
        if z is not None and z <= p[2] + start and z >= p[2] - drop and (best is None or z > best): best = z
    return best


def ceiling_above(tris, p, foot=18.0, height=72.0):
    """lowest solid surface between step height (18) and head (72) over the 32 x 32 footprint (9 sample columns)"""
    low = None
    for dx in (-15, 0, 15):
        for dy in (-15, 0, 15):
            x, y = p[0] + dx, p[1] + dy
            for t in tris:
                z = z_at(t, x, y)
                if z is not None and p[2] + foot < z < p[2] + height and (low is None or z < low): low = z
    return low


def enclosing_triangles(m):
    """numpy (N, 3, 3) of the faces that close the map off: solid faces plus sky faces (toolsskybox, moondome)"""
    import numpy as np
    tris = []
    def visit(node, owner_cls):
        t = m.type(node)
        if t == b'CMapEntity': owner_cls = m.cls(node).lower()
        if t == b'CMapMesh' and not (owner_cls and owner_cls.startswith(NONSOLID_CLASSES)):
            for mat, loop in mesh_faces(m, node):
                ml = mat.lower()
                if len(loop) < 3 or (any(x in ml for x in NONSOLID_MATS) and not any(x in ml for x in SKY_MATS)): continue
                for i in range(1, len(loop) - 1): tris.append((loop[0], loop[i], loop[i + 1]))
        for c in m.children(node): visit(c, owner_cls)
    visit(m.world, '')
    return np.array(tris, float).reshape(-1, 3, 3)


def ray_escapes(T, p, dirs=((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))):
    """the directions in which a ray from p hits none of the triangles T (Moller-Trumbore)"""
    import numpy as np
    if not len(T): return list(dirs)
    p = np.asarray(p, float); e1 = T[:, 1] - T[:, 0]; e2 = T[:, 2] - T[:, 0]; s = p - T[:, 0]; out = []
    for d in dirs:
        d = np.asarray(d, float); h = np.cross(d, e2); a = np.einsum('ij,ij->i', e1, h)
        ok = np.abs(a) > 1e-9; f = np.where(ok, 1.0 / np.where(ok, a, 1), 0)
        u = f * np.einsum('ij,ij->i', s, h); q = np.cross(s, e1); v = f * (q @ d); t = f * np.einsum('ij,ij->i', e2, q)
        if not np.any(ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-3)): out.append(tuple(d))
    return out


def _box_of(m, e):
    """world box of a volume entity: its mesh bounds, else origin + box_mins / box_maxs"""
    b = m.bounds(e)
    if b: return b
    o = m.origin(e)
    lo = _vec(m.P(e, 'box_mins', '-64 -64 -64')); hi = _vec(m.P(e, 'box_maxs', '64 64 64'))
    return [o[i] + lo[i] for i in range(3)], [o[i] + hi[i] for i in range(3)]


def _inside(p, box, pad=0.0):
    return all(box[0][i] - pad <= p[i] <= box[1][i] + pad for i in range(3))


def check(m, mode='minigame', min_spawns=None, name=None):
    found = []
    def add(code, text, e=None):
        f = {'severity': SEV[code], 'code': code, 'text': text}
        if e is not None: f['node'] = m.g(e, b'nodeID'); f['at'] = [round(x, 1) for x in m.origin(e)]
        found.append(f)
    ents = m.entities()
    by_cls = collections.defaultdict(list)
    for e in ents: by_cls[m.cls(e).lower()].append(e)
    min_spawns = min_spawns or (10 if mode == 'minigame' else 5)

    spawns = {team: [(e, m.origin(e)) for e in by_cls[c] if m.P(e, 'enabled', '1') != '0'] for team, c in SPAWN_CLASSES.items()}
    cells = {(int(math.floor((p[0] + dx) / CELL)), int(math.floor((p[1] + dy) / CELL)))
             for team in spawns for _, p in spawns[team] for dx in (-16, 16) for dy in (-16, 16)}
    tris = solid_triangles(m, cells) if cells else []
    buckets = collections.defaultdict(list)
    for t in tris:
        x0 = int(math.floor(min(p[0] for p in t) / CELL)); x1 = int(math.floor(max(p[0] for p in t) / CELL))
        y0 = int(math.floor(min(p[1] for p in t) / CELL)); y1 = int(math.floor(max(p[1] for p in t) / CELL))
        for c in cells:
            if x0 <= c[0] <= x1 and y0 <= c[1] <= y1: buckets[c].append(t)
    def near(p):
        out = {}
        for dx in (-16, 0, 16):
            for dy in (-16, 0, 16):
                for t in buckets.get((int(math.floor((p[0] + dx) / CELL)), int(math.floor((p[1] + dy) / CELL))), ()): out[id(t)] = t
        return list(out.values())

    for team, cls in SPAWN_CLASSES.items():
        sp = spawns[team]
        if not sp:
            other = spawns[5 - team]
            if not other:
                if team == 2: add('spawn_missing', 'no enabled info_player_terrorist or info_player_counterterrorist: nobody can join')
            elif mode != 'story':
                add('team_missing', 'no enabled %s: nobody can join %s (fine for a one-team map)' % (cls, 'T' if team == 2 else 'CT'))
            continue
        if len(sp) < min_spawns:
            add('spawn_count', '%d %s (fewer than %d)' % (len(sp), cls, min_spawns), sp[0][0])
        for e, p in sp:
            ts = near(p)
            fz = floor_below(ts, p)
            if fz is None:
                add('spawn_not_on_floor', '%s at %s: no solid floor within 130 u below' % (cls, ' '.join('%g' % round(x, 1) for x in p)), e)
            elif p[2] - fz < 2.0:
                add('spawn_in_floor' if p[2] - fz < 0.05 else 'spawn_low', '%s at %s: origin %.1f u above the floor at z %g; raise it to %g'
                    % (cls, ' '.join('%g' % round(x, 1) for x in p), p[2] - fz, round(fz, 2), round(fz + 8, 2)), e)
            ceil = ceiling_above(ts, p)
            if ceil is not None:
                add('spawn_headroom', '%s at %s: solid surface %.1f u above the feet (player is 72 tall)' % (cls, ' '.join('%g' % round(x, 1) for x in p), ceil - p[2]), e)
        close = 0
        for i in range(len(sp)):
            for j in range(i + 1, len(sp)):
                if math.dist(sp[i][1][:2], sp[j][1][:2]) < 32 and abs(sp[i][1][2] - sp[j][1][2]) < 72:
                    close += 1
                    if close <= 10:
                        add('spawn_too_close', '%s at %s and %s are %.1f u apart' % (cls, ' '.join('%g' % round(x, 1) for x in sp[i][1]), ' '.join('%g' % round(x, 1) for x in sp[j][1]), math.dist(sp[i][1], sp[j][1])), sp[i][0])

    if not by_cls['light_environment']: add('sun_missing', 'no light_environment')
    sky_mat = any('sky' in mat.lower() for n, _ in m.walk() if m.type(n) == b'CMapMesh' for mat in _mats(m, n))
    if not by_cls['env_sky'] and not sky_mat: add('sky_missing', 'no env_sky and no sky material on any mesh')
    probes = [e for c in PROBE_CLASSES for e in by_cls[c]]
    if not probes:
        add('probe_missing', 'no env_light_probe_volume / env_combined_light_probe_volume: players and weapons render near black')
    else:
        boxes = [_box_of(m, e) for e in probes]
        out = [p for team in spawns for _, p in spawns[team] if not any(_inside(p, b, 1.0) for b in boxes)]
        if out: add('probe_uncovered', '%d of %d spawns are outside every light probe volume (first at %s)' % (len(out), sum(len(v) for v in spawns.values()), ' '.join('%g' % round(x) for x in out[0])))
        T = F = None
        for e, b in zip(probes, boxes):
            nm = m.name(e) or m.cls(e)
            try: vs = float(m.P(e, 'voxel_size', '') or 0)
            except ValueError: vs = 0
            if vs > 0:
                n = [(b[1][i] - b[0][i]) / vs for i in range(3)]
                if max(n) > PROBE_MAX_VOX:
                    add('probe_oversize', '%s: %s voxels of %g u; CS2 keeps about %d an axis and widens the voxels (tools/probefix.py tiles it)'
                        % (nm, 'x'.join('%d' % round(x) for x in n), vs, PROBE_MAX_VOX), e)
            o = m.origin(e)
            if not _inside(o, b, 1.0):
                add('probe_origin_void', '%s: origin %s is outside its own box' % (nm, ' '.join('%g' % round(x) for x in o)), e); continue
            if m.P(e, 'flood_fill', '1') in ('0', 'false'): continue
            if T is None: T = enclosing_triangles(m)
            esc = ray_escapes(T, o)
            if len(esc) >= 2:   # one open side is a hole or an open roof (seaside, nuke tile 3 baked fine); two is outside the map
                add('probe_origin_void', '%s: origin %s is in the void (a ray toward %s leaves the map); move it into air players reach (tools/probefix.py)'
                    % (nm, ' '.join('%g' % round(x) for x in o), ' '.join('%d,%d,%d' % d for d in esc[:2])), e)
                continue
            if F is None:
                import probefix; F = probefix.Faces(m)
            if F.state(o)[0] == 'solid':
                add('probe_origin_solid', '%s: origin %s is inside solid (rays from it hit back faces); move it into open air (tools/probefix.py)'
                    % (nm, ' '.join('%g' % round(x) for x in o)), e)
    mesh_mats = [mat.lower() for n, _ in m.walk() if m.type(n) == b'CMapMesh' for mat in _mats(m, n)]
    dome = sorted({x for x in mesh_mats if x.endswith('_moondome.vmat')})
    if dome: add('sky_moondome', 'faces with %s: guns go dark in walled sunlit spots; use toolsskybox + env_sky (projects/cs21.6/tools/skyshell.py)' % ', '.join(dome))
    if by_cls['env_sky'] and not any('toolsskybox' in x for x in mesh_mats):
        add('sky_shell_missing', 'env_sky but no toolsskybox face: the sky has nothing to draw on')
    if not any('toolslightmapres' in mat.lower() for n, _ in m.walk() if m.type(n) == b'CMapMesh' for mat in _mats(m, n)):
        add('lightmapres_missing', 'no toolslightmapres volume')
    seeds = by_cls['point_nav_walkable'] + [e for e in by_cls['func_nav_markup'] if 'walkableseed' in m.P(e, 'navProperty_NavGen', '').lower()]
    if not seeds: add('nav_seed_missing', 'no point_nav_walkable or func_nav_markup WALKABLESEED: bots get no nav mesh')
    if by_cls['func_buyzone']:
        zones = [(m.P(e, 'TeamNum', '0'), m.bounds(e)) for e in by_cls['func_buyzone']]
        for team, sp in spawns.items():
            boxes = [b for t, b in zones if b and t in ('0', '', str(team))]
            outside = [p for _, p in sp if not any(_inside(p, b, 1.0) for b in boxes)]
            if outside and boxes: add('buyzone_uncovered', '%d %s outside every buyzone of their team' % (len(outside), SPAWN_CLASSES[team]))
    if mode == 'classic' and not by_cls['func_bomb_target'] and not (by_cls['hostage_entity'] or by_cls['info_hostage_spawn']):
        add('bombsite_missing', 'no func_bomb_target and no hostages')
    bomb_sites(m, by_cls, add, name)
    nav_markup_tags(m, by_cls, add)
    return found


def fgd_lists(cat=None):
    """(bomb site choices {value: letter}, default, NavGen tags, NavAttributes tags) from the installed CS2's FGDs (fgdcat), or the
    constants above when CS2 is not installed"""
    try:
        if cat is None:
            import fgdcat; cat = fgdcat.load()
        k = cat.keys('func_bomb_target').get('bomb_site_designation')
        nav = cat.keys('func_nav_markup')
        g, a = nav.get('navproperty_navgen'), nav.get('navproperty_navattributes')
        # tags only: fgdcat reads a choice's 4th field (markup_volumes.fgd's NONAV "test detailed description") as another choice
        tags = lambda key, dflt: tuple(v for v, _ in key.choices if re.fullmatch(r'[A-Z0-9_]+', v)) if key and key.choices else dflt
        return ({v: l for v, l in k.choices} if k and k.choices else dict(BOMB_SITES), (k.default if k else '') or BOMB_SITE_DEFAULT,
                tags(g, NAV_GEN_TAGS), tags(a, NAV_ATTR_TAGS))
    except (OSError, ImportError, ValueError):
        return dict(BOMB_SITES), BOMB_SITE_DEFAULT, NAV_GEN_TAGS, NAV_ATTR_TAGS


def _centre(m, e):
    b = m.bounds(e)
    return [(b[0][i] + b[1][i]) / 2 for i in range(3)] if b else m.origin(e)


def bomb_sites(m, by_cls, add, name=None, lists=None):
    """bombsite_designation_dup / bombsite_place_missing / places_none. Report only: what CS2 does with a missing place is Untested."""
    sites, default = (lists or (BOMB_SITES, BOMB_SITE_DEFAULT))[:2]
    targets = by_cls['func_bomb_target']
    places = [(m.P(e, PLACE_KEY, '') or '', _box_of(m, e)) for e in by_cls['env_cs_place']]
    if name and name.lower().startswith(('de_', 'cs_')) and not places:
        add('places_none', 'no env_cs_place on a %s map: no callout / bombsite place names (compiled CS2 navs here hold none)' % name.lower()[:3])
    seen = {}
    for e in targets:
        d = (m.P(e, 'bomb_site_designation', '') or default).strip()
        letter = sites.get(d, d)
        c = _centre(m, e); at = ' '.join('%g' % round(x) for x in c)
        if d in seen:
            add('bombsite_designation_dup', 'func_bomb_target %s at %s: bomb_site_designation %s (%s) again (also %s); set the second site to 1 (B)'
                % (m.name(e) or '(unnamed)', at, d, letter, m.name(seen[d]) or '(unnamed)'), e)
        else: seen[d] = e
        want = 'bombsite' + letter.lower()
        if not any(p.lower().replace(' ', '') == want and _inside(c, b, 1.0) for p, b in places):
            add('bombsite_place_missing', 'func_bomb_target %s (site %s) at %s: centre is in no env_cs_place with %s Bombsite%s; add one round the site '
                '(radar letter / callout; Untested in game)' % (m.name(e) or '(unnamed)', letter, at, PLACE_KEY, letter), e)


def nav_markup_tags(m, by_cls, add, lists=None):
    gen, attr = (lists or (None, None, NAV_GEN_TAGS, NAV_ATTR_TAGS))[2:]
    for e in [x for c, xs in by_cls.items() if c.startswith('func_nav_') for x in xs]:
        for key, ok in (('navProperty_NavGen', gen), ('navProperty_NavAttributes', attr)):
            v = m.P(e, key, '') or ''
            bad = [t for t in re.split(r'[\s,;]+', v) if t and t.upper() not in ok]
            if bad: add('nav_markup_unknown_tag', '%s %s: %s %s not in the FGD list (%s)' % (m.cls(e), m.name(e) or '(unnamed)', key, ' '.join(bad), ' / '.join(ok)), e)


GAME_LUMP = 35
DPRP = 0x64707270   # 'dprp' as the game lump id int


def _unlzma(raw):
    import lzma
    size, = struct.unpack_from('<I', raw, 4); props = raw[12:17]
    dec = lzma.LZMADecompressor(lzma.FORMAT_RAW, filters=[{'id': lzma.FILTER_LZMA1, 'dict_size': struct.unpack('<I', props[1:5])[0],
                                                            'lc': props[0] % 9, 'lp': (props[0] // 9) % 5, 'pb': props[0] // 45}])
    return dec.decompress(raw[17:], size)


def detail_prop_count(bsp_path):
    """detail props in a Source 1 .bsp: the 'dprp' game lump (model dict, sprite dict, then the prop count), read with texlights.Bsp.
    None when the BSP has no dprp lump."""
    import texlights
    b = texlights.Bsp(bsp_path)
    gl = b.lump(GAME_LUMP)
    if len(gl) < 4: return None
    n, = struct.unpack_from('<i', gl, 0)
    for i in range(n):
        gid, flags, ver, off, ln = struct.unpack_from('<iHHii', gl, 4 + 16 * i)
        if gid != DPRP: continue
        with open(bsp_path, 'rb') as f:   # compressed: filelen is the unpacked size, the LZMA header holds the packed one
            f.seek(off); raw = f.read(17)
            raw += f.read(struct.unpack_from('<I', raw, 8)[0] if raw[:4] == b'LZMA' else max(ln - 17, 0))
        if raw[:4] == b'LZMA': raw = _unlzma(raw)
        if len(raw) < 4: return 0
        p = 0
        nm, = struct.unpack_from('<i', raw, p); p += 4 + 128 * nm      # model names, 128 chars each
        ns, = struct.unpack_from('<i', raw, p); p += 4 + 32 * ns       # sprite dict: four Vector2D
        if p + 4 > len(raw): return 0
        return struct.unpack_from('<i', raw, p)[0]
    return None


def _mats(m, n):
    md = m.g(n, b'meshData')
    if md is None: return []
    return [x.decode('utf-8', 'replace') if isinstance(x, (bytes, bytearray)) else str(x) for x in (m.g(md, b'materials') or [])]


def run(path, mode='minigame', min_spawns=None, bsp=None):
    m = V.Map(path)
    found = check(m, mode, min_spawns, name=os.path.splitext(os.path.basename(path))[0])
    if bsp:
        n = detail_prop_count(bsp)
        if n: found.append({'severity': SEV['detail_props'], 'code': 'detail_props', 'text': '%d detail props in %s are not imported; CS2 has no '
                            'documented replacement (TO CHECK)' % (n, os.path.basename(bsp))})
    c = collections.Counter('%s/%s' % (f['severity'], f['code']) for f in found)
    return {'map': os.path.basename(path), 'mode': mode, 'errors': sum(f['severity'] == 'error' for f in found),
            'warnings': sum(f['severity'] == 'warning' for f in found), 'counts': dict(sorted(c.items())), 'findings': found}


def main(argv=None):
    ap = argparse.ArgumentParser(description='Read-only gameplay sanity checks of a .vmap')
    ap.add_argument('vmap'); ap.add_argument('--json', action='store_true')
    ap.add_argument('--mode', default='minigame', choices=['classic', 'minigame', 'course', 'story'])
    ap.add_argument('--min-spawns', type=int)
    ap.add_argument('--light', action='store_true', help='only the lighting checks; exit 1 on any finding')
    ap.add_argument('--bsp', help="the CS:GO .bsp the map came from: count its detail props ('dprp' game lump)")
    a = ap.parse_args(argv)
    try:
        res = run(a.vmap, a.mode, a.min_spawns, a.bsp)
        if a.light:
            fl = [f for f in res['findings'] if f['code'] in LIGHT_CODES]
            res.update(findings=fl, errors=len(fl), warnings=0, counts=dict(collections.Counter('light/' + f['code'] for f in fl)))
    except (OSError, ValueError, AssertionError, StopIteration) as ex:
        print('cannot read %s: %s' % (a.vmap, ex), file=sys.stderr); return 2
    if isinstance(res, dict):
        # a read of the .vmap file only: it finds problems, it cannot show the map works (docs/reference/compatibility.md)
        res.setdefault('level', 'untested'); res.setdefault('manual_check_required', True); res.setdefault('checked', 'the .vmap file, offline')
    if a.json: print(json.dumps(res, indent=1))
    else:
        for f in res['findings']: print('%s\t%s\t%s' % (f['severity'], f['code'], f['text']))
        print('# %s (%s): %d errors, %d warnings; %s' % (res['map'], res['mode'], res['errors'], res['warnings'],
                                                       ', '.join('%s %d' % kv for kv in res['counts'].items()) or 'clean'))
    return 1 if res['errors'] else 0


if __name__ == '__main__':
    sys.exit(main())
