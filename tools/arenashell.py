"""Stage D pass `arenashell`: a sky-occluder shell around each separate arena of a map built as boxes floating in the void.

Why (mg_damons_headshot, 13 Dec 2026): CS:GO arena maps are often hollowed boxes whose inner faces are toolsskybox and outer faces
toolsnodraw. The importer drops the toolsskybox faces and keeps the nodraw ones, and CS2's vis ignores toolsnodraw, so every arena is
open to the void for vis (vis broke in the spawn area); the nodraw hulls also kept the sun out until they were set to cast no shadows.
CS2's `materials/tools/toolsskybox_occluder.vmat` (shader sky_occluder.vfx: draws the sky, `mapbuilder.visblocker 1`,
`mapbuilder.nonsolid 1`, `DoNotCastShadows 1`) closes an arena for vis without blocking players, bullets or the sun.

What it does: world meshes are grouped into compartments (meshes within GAP units of each other, then groups whose boxes overlap once
widened by MARGIN + THICK are merged). Every group holding a spawn or teleport destination gets a hollow box of six THICK-unit slabs,
MARGIN units outside its bounds, in the occluder material. Rerun-safe: world meshes made only of the occluder material are removed
first and rebuilt. Not for maps with a 3D skybox (the shell would hide it); those are reported and left alone.
Nothing here is in-game verified yet (first use: mg_damons_headshot).
    arenashell.run(m, c)
"""
import os
import numpy as np
import dmx

OCC = 'materials/tools/toolsskybox_occluder.vmat'
PLAY = ('info_player_counterterrorist', 'info_player_terrorist', 'info_player_start', 'info_teleport_destination')
GAP = 64.0
MARGIN = 32.0
THICK = 16.0


def _mats(m, n):
    md = m.g(n, b'meshData')
    return [x.decode().lower() for x in (m.g(md, b'materials') or [])] if md is not None else []


def _world_meshes(m):
    return [n for n in m.children(m.world) if m.type(n) == b'CMapMesh'] + \
           [n for g in m.children(m.world) if m.type(g) == b'CMapGroup' for n, _ in m.walk(g) if m.type(n) == b'CMapMesh']


def groups(m, gap=GAP, widen=MARGIN + THICK):
    boxes = []
    for n in _world_meshes(m):
        if set(_mats(m, n)) == {OCC}: continue
        pts = m.mesh_points(n)
        if pts: boxes.append((np.min(pts, 0), np.max(pts, 0)))
    if not boxes: return []
    lo = np.array([b[0] for b in boxes]); hi = np.array([b[1] for b in boxes])
    par = list(range(len(boxes)))
    def f(i):
        while par[i] != i: par[i] = par[par[i]]; i = par[i]
        return i
    for i in range(len(boxes)):
        near = np.flatnonzero(np.all((lo[i] - gap <= hi) & (lo - gap <= hi[i]), 1))
        for j in near: par[f(int(j))] = f(i)
    out = {}
    for i in range(len(boxes)):
        r = f(i); a = out.get(r)
        out[r] = (np.minimum(a[0], lo[i]), np.maximum(a[1], hi[i])) if a else (lo[i].copy(), hi[i].copy())
    gs = list(out.values())
    merged = True
    while merged:                                  # groups whose shells would overlap become one
        merged = False
        for i in range(len(gs)):
            for j in range(i + 1, len(gs)):
                a, b = gs[i], gs[j]
                if np.all(a[0] - widen <= b[1] + widen) and np.all(b[0] - widen <= a[1] + widen):
                    gs[i] = (np.minimum(a[0], b[0]), np.maximum(a[1], b[1])); del gs[j]; merged = True; break
            if merged: break
    return gs


def _slab(m, tm, tnode, mn, mx):
    j = m.import_subtree(tm, tnode, {}, [m.next_node_id()])
    md = m.g(j, b'meshData')
    dmx.set_(m.E[md], b'materials', dmx.ARR + dmx.T_STR, [OCC.encode()])
    dmx.set_(m.E[j], b'origin', dmx.T_V3, [0.0, 0.0, 0.0])
    dmx.set_(m.E[j], b'disableShadows', dmx.T_INT, 1)
    for st in m.g(m.g(md, b'vertexData'), b'streams'):
        if m.E[st]['name'].startswith(b'position'):
            a = dmx.geta(m.E[st], b'data'); pts = a[2]
            ctr = [sum(p[k] for p in pts) / len(pts) for k in range(3)]
            a[2] = [[float(mx[k]) if p[k] > ctr[k] else float(mn[k]) for k in range(3)] for p in pts]
    dmx.geta(m.E[m.world], b'children')[2].append(j)


def run(m, c, margin=MARGIN, thick=THICK):
    if m.by_class('sky_camera') or m.by_class('skybox_reference'):
        c.todo.append('arenashell: the map has a 3D skybox; no occluder shells added (they would hide it)'); return 0
    import vmapedit as V
    old = [n for n in _world_meshes(m) if set(_mats(m, n)) == {OCC}]
    for n in old: m.remove_node(n)
    tm = V.Map(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'box_template.vmap'))
    tnode = tm.children(tm.world)[0]
    play = np.array([m.origin(e) for e in m.by_class(*PLAY)], float)
    made = []
    for lo, hi in groups(m):
        if not len(play) or not np.any(np.all((play >= lo) & (play <= hi), 1)): continue
        a = lo - margin; b = hi + margin                     # inner faces of the shell
        A = a - thick; B = b + thick                         # outer faces
        for k in range(3):
            for side in (0, 1):
                mn = A.copy(); mx = B.copy()
                if side == 0: mx[k] = a[k]
                else: mn[k] = b[k]
                _slab(m, tm, tnode, mn, mx)
        made.append(([round(x) for x in A], [round(x) for x in B]))
    c.log.append('arenashell: %d sky-occluder shells (%s, 6 slabs of %g u, %g u outside each arena; %d old shell meshes replaced): %s'
                 % (len(made), OCC, thick, margin, len(old), '; '.join('%s..%s' % (a, b) for a, b in made)))
    if made: c.todo.append('arenashell: check in game that each arena shows the sky through its shell and that vis culls the other arenas')
    return len(made)
