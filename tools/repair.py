"""Small importer-repair steps (stage C steps and stage D passes of the same names). Methods from github.com/Ninja-Chris/cs2-slop-porting 3.5
(MIT) unless marked skink52; written for this pipeline 2 Nov 2026.

nullparams    outputs the importer wrote with "(null)" as parameter -> "" (else restore_io re-adds the "" copy and the output fires twice)
trigmat       trigger volumes whose faces store another material (copied floor brush) -> toolstrigger (Hammer draws them as toolstrigger anyway)
toolpaths     tools*.vmat referenced outside materials/tools/ -> materials/tools/<same name>
culled        faces of axis-aligned world boxes the importer culled because a water brush lies on them (sea floors) -> box rebuilt from the
              VMF, nodraw except that face
trigsplit     trigger_teleport / trigger_hurt / trigger_multiple spread over several meshes (or one mesh of separate pieces) don't work in
              game the way Hammer shows them -> one entity per piece, same name / keyvalues / outputs (skink52, as in the cs2kz mapping notes)
displaybrush  func_brush / func_illusionary that only display (never solid, no name / parent / outputs / render settings) and sit flush in a
              world surface of the same material -> world meshes with Physics Type None, so they bake with the surface around them
origindup     world meshes that are the importer's copies of brush entities at their local coordinates (around 0 0 0): reported in stage C,
              deleted only by the stage D pass `origindup` (skink52: delete only when they are a problem)
thintrig      boost / gravity triggers (push, AddOutput basevelocity / gravity) at most 4 u high: reported (stage C); stage D `thintrigfix`
              raises their top face to 6 u (opt-in; idea from CS2-Porter vmf.py, MIT, copyright bcanusar)
spawnlift     spawns on or up to 8 u in the floor (mapsanity spawn_in_floor): reported (stage C); stage D `spawnliftfix` puts them 2 u above the
              floor when a player fits there (opt-in; idea from CS2-Porter vmf.py, MIT, copyright bcanusar)
numnames      names (and target / parentname / output targets) the importer read as numbers ("000" -> "0", "1.01" -> "1.010000") -> the
              VMF's exact text (VMF needed; run before io; CS2-Porter vmf.py decimal_values, MIT, copyright bcanusar)
"""
import math, random, collections, re
import numpy as np
import dmx, vmapedit as V, vmf as vmfmod

TRIGGER_MAT = b'materials/tools/toolstrigger.vmat'
TRIGGER_CLASSES = ('trigger_', 'func_buyzone', 'func_bomb_target', 'func_hostage_rescue')
SPLIT_CLASSES = ('trigger_teleport', 'trigger_hurt', 'trigger_multiple')


def _is_trigger(cls): return any(cls.startswith(x) if x.endswith('_') else cls == x for x in TRIGGER_CLASSES)


def _stream(m, md, group, prefix):
    return next((st for st in m.g(m.g(md, group), b'streams') or [] if m.E[st]['name'].startswith(prefix)), None)


def null_params(m, c):
    n = 0
    for e, cc in m.all_conns():
        if (dmx.get(cc, b'overrideParam') or b'').strip().lower() == b'(null)':
            dmx.set_(cc, b'overrideParam', dmx.T_STR, b''); n += 1
    if n: c.log.append('nullparams: %d output parameters "(null)" cleared' % n)
    return n


def trigger_materials(m, c):
    n = 0
    for e in m.entities():
        if not _is_trigger(m.cls(e)): continue
        for ch in m.children(e):
            if m.type(ch) != b'CMapMesh': continue
            md = m.g(ch, b'meshData'); mats = [x.lower() for x in m.g(md, b'materials') or []]
            if not mats or mats == [TRIGGER_MAT]: continue
            dmx.set_(m.E[md], b'materials', dmx.ARR + dmx.T_STR, [TRIGGER_MAT])
            mi = _stream(m, md, b'faceData', b'materialindex')
            if mi is not None:
                a = dmx.geta(m.E[mi], b'data'); a[2] = [0] * len(a[2])
            n += 1
    if n: c.log.append('trigmat: %d trigger meshes storing other materials set to toolstrigger' % n)
    return n


def tool_paths(m, c):
    fixed = collections.Counter()
    for nd, _ in m.walk():
        if m.type(nd) != b'CMapMesh': continue
        a = dmx.geta(m.E[m.g(nd, b'meshData')], b'materials')
        if not a: continue
        new = []
        for x in a[2]:
            low = x.decode('utf-8', 'replace').replace('\\', '/').lower(); base = low.rsplit('/', 1)[-1]
            good = 'materials/tools/' + base
            if base.startswith('tools') and not low.startswith('materials/tools/') and not c.exists(low) and (c.cs2v is None or c.cs2v.has(good + '_c')):
                fixed[low] += 1; x = good.encode()
            new.append(x)
        a[2] = new
    if fixed: c.log.append('toolpaths: %d tool material references moved to materials/tools/ (%s)' % (sum(fixed.values()), ', '.join(sorted(fixed))[:300]))
    return sum(fixed.values())


# ---------------------------------------------------------------- VMF solids
def _solids(node, origin=(0, 0, 0)):
    o = np.array(origin, float); out = []
    for sd in node.ch:
        if sd.name != 'solid': continue
        sides = []; pts = []
        for s in sd.ch:
            if s.name != 'side' or any(x.name == 'dispinfo' for x in s.ch): continue
            try:
                pl = [np.array([float(v) for v in t.split()]) - o for t in (s.get('plane') or '').replace('(', '').split(')')[:3]]
                if len(pl) != 3: continue
                nrm = np.cross(pl[1] - pl[0], pl[2] - pl[0]); ln = np.linalg.norm(nrm)
                if ln < 1e-9: continue
                nrm = nrm / ln
            except ValueError: continue
            ua = (s.get('uaxis') or '').replace('[', '').split(']'); va = (s.get('vaxis') or '').replace('[', '').split(']')
            try:
                u4 = [float(x) for x in ua[0].split()[:4]]; us = float(ua[1].split()[0]); v4 = [float(x) for x in va[0].split()[:4]]; vs = float(va[1].split()[0])
            except (ValueError, IndexError): u4 = v4 = None; us = vs = 1.0
            sides.append(dict(n=nrm, d=float(nrm @ pl[0]), mat=(s.get('material') or '').lower().replace('\\', '/'), ua=u4, us=us, va=v4, vs=vs))
            pts += pl
        if len(sides) < 4: continue
        P = np.array(pts); cen = P.mean(0)
        for x in sides:
            if x['n'] @ cen - x['d'] > 0: x['n'] = -x['n']; x['d'] = -x['d']
        out.append(dict(sides=sides, lo=P.min(0), hi=P.max(0)))
    return out


def _vmf(vmfp):
    root = vmfmod.parse(open(vmfp, encoding='utf-8', errors='replace').read())
    world = next((n for n in root.ch if n.name == 'world'), None)
    ents = [n for n in root.ch if n.name == 'entity']
    return world, ents


def _box(m, mn, mx, mat=b'materials/tools/toolsnodraw.vmat'):
    import watervol
    tm = V.Map(watervol.TEMPLATE)
    return watervol.box(m, tm, tm.children(tm.world)[0], mn, mx, mat)


def _faces_world(m, node):
    """[(face, [world pos], [faceVertexData idx], material)]"""
    md = m.g(node, b'meshData')
    pos = m.g(_stream(m, md, b'vertexData', b'position'), b'data')
    evx, nxt, vdi, evd = m.g(md, b'edgeVertexIndices'), m.g(md, b'edgeNextIndices'), m.g(md, b'vertexDataIndices'), m.g(md, b'edgeVertexDataIndices')
    o, a = m.g(node, b'origin', [0, 0, 0]), m.g(node, b'angles', [0, 0, 0])
    mats = [x.decode('utf-8', 'replace').lower() for x in m.g(md, b'materials') or []]
    mi = m.g(_stream(m, md, b'faceData', b'materialindex'), b'data') if _stream(m, md, b'faceData', b'materialindex') is not None else None
    fdi = m.g(md, b'faceDataIndices'); out = []
    for f, h0 in enumerate(m.g(md, b'faceEdgeIndices') or []):
        loop, h = [], h0
        for _ in range(64):
            loop.append((vdi[evx[h]], evd[h])); h = nxt[h]
            if h == h0: break
        j = mi[fdi[f]] if mi is not None else -1
        out.append((f, [V.xform(list(pos[v]), o, a) for v, _ in loop], [k for _, k in loop], mats[j] if 0 <= j < len(mats) else ''))
    return out


def culled_faces(m, c, vmfp):
    import texfix
    world, _ = _vmf(vmfp)
    if world is None: return 0
    sol = _solids(world)
    axis = lambda n: (lambda k: k if abs(abs(n[k]) - 1) < 1e-4 else None)(int(np.argmax(np.abs(n))))
    water = [s for s in sol if all('water' in x['mat'] for x in s['sides'])]
    cands = []
    for s in sol:
        if any(s is w for w in water) or len(s['sides']) != 6 or any(axis(x['n']) is None for x in s['sides']): continue
        for x in s['sides']:
            if (x['mat'].startswith('tools/') and 'skybox' not in x['mat']) or 'water' in x['mat'] or x['ua'] is None: continue
            k = axis(x['n']); plane = s['hi'][k] if x['n'][k] > 0 else s['lo'][k]; o1, o2 = [i for i in range(3) if i != k]
            for w in water:
                wp = w['lo'][k] if x['n'][k] > 0 else w['hi'][k]
                if abs(wp - plane) < 1.5 and w['lo'][o1] < s['hi'][o1] and s['lo'][o1] < w['hi'][o1] and w['lo'][o2] < s['hi'][o2] and s['lo'][o2] < w['hi'][o2]:
                    lo, hi = s['lo'].copy(), s['hi'].copy()
                    for i in (o1, o2): lo[i], hi[i] = max(lo[i], w['lo'][i]), min(hi[i], w['hi'][i])
                    cands.append((x, k, plane, lo, hi))
    if not cands: return 0
    faces = []
    for nd, _ in m.walk():
        if m.type(nd) != b'CMapMesh': continue
        for _f, P, _k, fm in _faces_world(m, nd):
            if len(P) < 3 or ('tools' in fm and 'skybox' not in fm) or 'water' in fm or 'liquids/' in fm: continue
            P = np.array(P)
            for k in range(3):
                if np.ptp(P[:, k]) < 0.05: faces.append((k, P[0, k], P.min(0), P.max(0))); break
    n = 0
    for x, k, plane, lo, hi in cands:
        cen = (lo + hi) / 2; cen[k] = plane
        if any(fk == k and abs(fp - plane) < 0.5 and all(a[i] - 1 <= cen[i] <= b[i] + 1 for i in range(3) if i != k) for fk, fp, a, b in faces): continue
        box = _box(m, lo.tolist(), hi.tolist())
        mat = 'materials/' + x['mat'] + '.vmat'
        ts = texfix.tex_size(c, mat) or (512, 512, 1.0)
        md = m.g(box, b'meshData')
        dmx.set_(m.E[md], b'materials', dmx.ARR + dmx.T_STR, [b'materials/tools/toolsnodraw.vmat', mat.encode()])
        st = {m.E[s]['name'].split(b':')[0]: s for g in (b'faceVertexData', b'faceData') for s in m.g(m.g(md, g), b'streams') or []}
        fdi = m.g(md, b'faceDataIndices')
        for f, P, fv, _m in _faces_world(m, box):
            P = np.array(P); nrm = np.cross(P[1] - P[0], P[2] - P[0]); nrm /= (np.linalg.norm(nrm) or 1)
            fd = fdi[f] if fdi else f
            mine = abs(abs(nrm[k]) - 1) < 1e-3 and abs(P[0, k] - plane) < 0.5
            dmx.geta(m.E[st[b'materialindex']], b'data')[2][fd] = 1 if mine else 0
            if not mine: continue
            ua, va = x['ua'], x['va']
            dmx.geta(m.E[st[b'textureAxisU']], b'data')[2][fd] = [float(v) for v in ua]
            dmx.geta(m.E[st[b'textureAxisV']], b'data')[2][fd] = [float(v) for v in va]
            dmx.geta(m.E[st[b'textureScale']], b'data')[2][fd] = [float(x['us']), float(x['vs'])]
            tc = dmx.geta(m.E[st[b'texcoord']], b'data')[2]
            for q, i in zip(P, fv):
                tc[i] = [(float(q @ ua[:3]) / (x['us'] or 1) + ua[3]) / ts[0], (float(q @ va[:3]) / (x['vs'] or 1) + va[3]) / ts[1]]
        dmx.geta(m.E[m.world], b'children')[2].append(box)
        n += 1
    if n: c.log.append('culled: %d brush faces the importer culled under water brushes rebuilt as boxes (nodraw except that face)' % n)
    return n


# ---------------------------------------------------------------- multi-mesh triggers (skink52)
def _components(polys):
    """polys from splitfaces.mesh_read -> list of index lists, one per connected piece (shared vertex positions)"""
    par = list(range(len(polys))); owner = {}
    def f(i):
        while par[i] != i: par[i] = par[par[i]]; i = par[i]
        return i
    for i, p in enumerate(polys):
        for cn in p['corners']:
            k = tuple(np.round(cn['pos'], 2))
            if k in owner: par[f(i)] = f(owner[k])
            else: owner[k] = i
    g = collections.defaultdict(list)
    for i in range(len(polys)): g[f(i)].append(i)
    return list(g.values())


FLAT_TRIGGER = 0.6   # u; a piece thinner than this in its own thinnest direction has no volume to touch


def _thickness(pts):
    """extent of a point set in its thinnest direction (any angle)"""
    P = np.array(pts, float)
    if len(P) < 4: return 0.0
    P = P - P.mean(0)
    n = np.linalg.svd(P, full_matrices=False)[2][2]
    return float(np.ptp(P @ n))


def split_triggers(m, c):
    import splitfaces as S
    par = m.parent_of(); made = 0; ents = 0; flat = 0
    for e in [e for e in m.entities() if m.cls(e) in SPLIT_CLASSES]:
        meshes = [ch for ch in m.children(e) if m.type(ch) == b'CMapMesh']
        pieces = []                                     # mesh nodes, each one closed piece
        for nd in meshes:
            try: polys, _ = S.mesh_read(m, nd)
            except Exception: pieces.append(nd); continue
            comps = _components(polys)
            if len(comps) < 2: pieces.append(nd); continue
            if S.mesh_write(m, nd, [polys[i] for i in comps[0]]): pieces.append(nd); continue
            pieces.append(nd)
            for comp in comps[1:]:
                new = m.import_subtree(m, nd, {}, [m.next_node_id()])
                if S.mesh_write(m, new, [polys[i] for i in comp]) is None: pieces.append(new)
        if len(pieces) < 2: continue
        others = [ch for ch in m.children(e) if m.type(ch) != b'CMapMesh']
        kids = dmx.geta(m.E[e], b'children')
        # a loose face next to a real box would become a trigger with no volume that fires the same outputs (mg_kohztec_course)
        solid = [nd for nd in pieces if _thickness(m.mesh_points(nd)) >= FLAT_TRIGGER]
        if solid and len(solid) < len(pieces):
            flat += len(pieces) - len(solid); pieces = solid
            if len(pieces) == 1: kids[2] = others + pieces; continue
        parent = par.get(e, m.world)
        for nd in pieces[1:]:
            kids[2] = others + [nd]
            cl = m.import_subtree(m, e, {}, [m.next_node_id()])
            dmx.set_(m.E[cl], b'referenceID', dmx.T_U64, random.getrandbits(63))
            dmx.geta(m.E[parent], b'children')[2].append(cl)
            made += 1
        kids[2] = others + [pieces[0]]
        ents += 1
    if flat: c.log.append('trigsplit: %d flat trigger pieces (a loose face beside a real volume) removed' % flat)
    if ents:
        c.log.append('trigsplit: %d trigger_teleport/hurt/multiple spread over several meshes or pieces split into %d extra single-mesh entities (same name, keyvalues and outputs)' % (ents, made))
        c.todo.append('trigsplit: split triggers keep their outputs on every piece; a counter fed by OnStartTouch/OnTrigger can now count once per piece touched')
    return made


# ---------------------------------------------------------------- display brushes
def _plane_key(P):
    nrm = np.zeros(3)
    for i in range(1, len(P) - 1): nrm += np.cross(P[i] - P[0], P[i + 1] - P[0])
    ln = np.linalg.norm(nrm)
    if ln < 1e-6: return None
    nrm /= ln
    return tuple(round(float(x), 3) + 0.0 for x in nrm), round(float(P[0] @ nrm) * 2) / 2


def _world_polys(m, par, nd, S):
    a = m.g(nd, b'angles', [0, 0, 0]); sc = m.g(nd, b'scales', [1, 1, 1])
    if any(abs(x) > 1e-4 for x in a) or any(abs(x - 1) > 1e-4 for x in sc): return None
    off = np.array(m.g(nd, b'origin', [0, 0, 0]), float); q = par.get(nd)
    while q is not None:
        if m.type(q) == b'CMapGroup':
            if any(abs(x) > 1e-4 for x in m.g(q, b'angles', [0, 0, 0])) or any(abs(x - 1) > 1e-4 for x in m.g(q, b'scales', [1, 1, 1])): return None
            off = off + np.array(m.g(q, b'origin', [0, 0, 0]), float)
        q = par.get(q)
    try: polys, mats = S.mesh_read(m, nd)
    except Exception: return None
    return polys, [str(x).lower() for x in mats], off


def _in_entity(m, par, nd):
    q = par.get(nd)
    while q is not None:
        if m.type(q) == b'CMapEntity': return q
        q = par.get(q)
    return None


def display_brushes(m, c):
    import splitfaces as S
    par = m.parent_of(); world = {}
    for nd in list(par):
        if m.type(nd) != b'CMapMesh' or _in_entity(m, par, nd) is not None: continue
        r = _world_polys(m, par, nd, S)
        if not r: continue
        polys, mats, off = r
        for q in polys:
            mat = mats[q['attrs'].get('materialindex:0', 0)]
            if 'materials/tools/' in mat: continue
            P = np.array([cn['pos'] for cn in q['corners']]) + off; k = _plane_key(P)
            if k: world.setdefault((mat, k), []).append((P.min(0), P.max(0)))
    ok = lambda v, good: (v or '').strip() in good
    named = {m.name(x).lower() for x in m.entities() if m.name(x)}
    targeted = {dmx.get(cc, b'targetName').decode().lower() for _, cc in m.all_conns()}
    done = []
    for e in m.by_class('func_brush', 'func_illusionary'):
        if m.cls(e) == 'func_brush' and (m.P(e, 'Solidity', '0') or '0') != '1': continue
        if m.name(e) or m.P(e, 'parentname', '') or m.conns(e): continue
        if not (ok(m.P(e, 'StartDisabled'), ('', '0')) and ok(m.P(e, 'rendermode'), ('', '0', 'kRenderNormal')) and ok(m.P(e, 'renderamt'), ('', '255'))
                and ok(m.P(e, 'renderfx'), ('', '0', 'kRenderFxNone')) and ok(m.P(e, 'rendercolor'), ('', '255 255 255'))
                and ok(m.P(e, 'fademindist'), ('', '-1')) and ok(m.P(e, 'fademaxdist'), ('', '0'))): continue
        meshes = [ch for ch in m.children(e) if m.type(ch) == b'CMapMesh']
        if not meshes or len(meshes) != len(m.children(e)): continue
        flush = False; bad = False
        for ch in meshes:
            r = _world_polys(m, par, ch, S)
            if not r: bad = True; break
            polys, mats, off = r
            for q in polys:
                mat = mats[q['attrs'].get('materialindex:0', 0)]
                if 'materials/tools/' in mat: continue
                P = np.array([cn['pos'] for cn in q['corners']]) + off; k = _plane_key(P); lo, hi = P.min(0), P.max(0)
                if k and any((lo <= wh + 0.1).all() and (wl <= hi + 0.1).all() for wl, wh in world.get((mat, k), ())): flush = True
        if bad or not flush: continue
        done.append((e, meshes))
    for e, meshes in done:
        p = par[e]; a = dmx.geta(m.E[p], b'children'); i = a[2].index(e)
        for ch in meshes: dmx.set_(m.E[ch], b'physicsType', dmx.T_STR, b'none')
        a[2][i:i + 1] = meshes
    if done: c.log.append('displaybrush: %d never-solid, never-changing func_brush/func_illusionary flush in a world surface -> world meshes with Physics Type None (bake with the surface)' % len(done))
    return len(done)


# ---------------------------------------------------------------- importer copies of brush entities at the origin
def origin_duplicates(m, c, vmfp, delete=False):
    world, ents = _vmf(vmfp)
    if world is None: return 0
    bent = []
    for e in ents:
        if not e.get('origin') or not any(x.name == 'solid' for x in e.ch): continue
        try: o = [float(x) for x in e.get('origin').split()[:3]]
        except ValueError: continue
        sl = _solids(e, o)
        if sl: bent.append(('%s %s' % (e.get('classname', ''), e.get('targetname', '') or '(unnamed)'), sl,
                            {x['mat'].rsplit('/', 1)[-1] for s in sl for x in s['sides']}))
    wsol = [s for s in _solids(world) if any(not (x['mat'].startswith('tools/') or 'water' in x['mat'] or 'skybox' in x['mat']) for x in s['sides'])]

    def on_surface(P, sols, tol=1.0):
        on = np.zeros(len(P), bool); lo, hi = P.min(0), P.max(0)
        for s in sols:
            if (hi < s['lo'] - tol).any() or (lo > s['hi'] + tol).any(): continue
            N = np.array([x['n'] for x in s['sides']]); D = np.array([x['d'] for x in s['sides']])
            mx = (P @ N.T - D).max(1); on |= np.abs(mx) <= tol
        return on
    par = m.parent_of(); found = []
    for nd, p in par.items():
        if m.type(nd) != b'CMapMesh' or _in_entity(m, par, nd) is not None: continue
        pts = m.mesh_points(nd)
        if len(pts) < 3: continue
        P = np.array(pts); lo, hi = P.min(0), P.max(0)
        near = [b for b in bent if any(not ((hi < s['lo'] - 1).any() or (lo > s['hi'] + 1).any()) for s in b[1])]
        if not near or on_surface(P, [s for b in near for s in b[1]]).mean() < 0.95: continue
        if wsol and on_surface(P, wsol).mean() >= 0.9: continue
        mats = {x.decode('utf-8', 'replace').lower().rsplit('/', 1)[-1].rsplit('.', 1)[0] for x in m.g(m.g(nd, b'meshData'), b'materials') or []}
        if mats - {x for b in near for x in b[2]}: continue
        found.append((nd, p, lo, hi, sorted({b[0] for b in near})[:3]))
    if not found: return 0
    desc = '; '.join('%s..%s (copy of %s)' % (lo.round().astype(int).tolist(), hi.round().astype(int).tolist(), ', '.join(w)) for _, _, lo, hi, w in found)[:800]
    if delete:
        for nd, p, *_ in found:
            a = dmx.geta(m.E[p], b'children'); a[2] = [x for x in a[2] if x != nd]
        c.log.append('origindup: %d importer copies of brush entities at their local coordinates deleted: %s' % (len(found), desc))
    else:
        c.todo.append('origindup: %d world meshes look like the importer\'s copies of brush entities at the origin (run stage D origindup to delete them if they are in the way): %s' % (len(found), desc))
    return len(found)


# ---------------------------------------------------------------- thin boost / gravity triggers (B2, Nov 2026)
# Idea from CS2-Porter vmf.py (MIT, copyright bcanusar), adapted: it raises the top of boost / gravity trigger_multiples at most 4 u high
# to 6 u, on the claim that CS2 misses touches on them. Nothing here has shown that in a map skink52 played, and on 14 Nov 2026 13 thin
# triggers on ba_jail_keimusho were thickened on an untested guess and reverted the same day. So the stage C step only REPORTS
# (`thintrig`); the stage D pass `thintrigfix` moves the top faces up, for a map where a boost was seen not to fire in game.
THIN_MAX = 4.0        # a boost / gravity trigger at most this high (z) is reported
THIN_TO = 6.0         # thintrigfix: its height afterwards (top face moved up, bottom kept)
BOOST_CLASSES = ('trigger_push', 'trigger_gravity', 'trigger_multiple', 'trigger_once')


def _boost_kind(m, e):
    """'push' / 'gravity' / 'basevelocity' when the trigger changes a player's velocity or gravity, else None"""
    cls = m.cls(e)
    if cls == 'trigger_push': return 'push'
    if cls == 'trigger_gravity': return 'gravity'
    if cls not in BOOST_CLASSES: return None
    for cc in m.conns(e):
        inp = (dmx.get(cc, b'inputName') or b'').decode('utf-8', 'replace').lower()
        par = (dmx.get(cc, b'overrideParam') or b'').decode('utf-8', 'replace').lower()
        if inp == 'addoutput' and 'basevelocity' in par: return 'basevelocity'
        if inp == 'addoutput' and 'gravity' in par: return 'gravity'
        if inp == 'runscriptinput' and par.startswith(('pushin_', 'gravity_', 'launch_')): return 'push' if par.startswith(('pushin_', 'launch_')) else 'gravity'
    return None


def thin_triggers(m, c, fix=False, max_h=THIN_MAX, to=THIN_TO):
    """report (fix=False) or raise the top face of (fix=True) boost / gravity triggers at most max_h units high; returns [(name, kind, h)]"""
    found = []
    for e in m.entities():
        kind = _boost_kind(m, e)
        if kind is None: continue
        b = m.bounds(e)
        if not b: continue
        lo, hi = b; h = hi[2] - lo[2]
        if h > max_h + 1e-3: continue
        label = '%s %s' % (m.cls(e), m.name(e) or '(unnamed, node %s)' % m.g(e, b'nodeID'))
        found.append((label, kind, round(h, 2), [round(x) for x in lo], [round(x) for x in hi]))
        if not fix: continue
        top = hi[2]; dz = to - h
        for ch in [n for n, _ in m.walk(e)] if m.children(e) else []:
            if m.type(ch) != b'CMapMesh': continue
            if any(abs(x) > 1e-4 for x in m.g(ch, b'angles', [0, 0, 0])) or any(abs(x - 1) > 1e-4 for x in m.g(ch, b'scales', [1, 1, 1])): continue
            oz = m.g(ch, b'origin', [0, 0, 0])[2]
            st = _stream(m, m.g(ch, b'meshData'), b'vertexData', b'position')
            if st is None: continue
            a = dmx.geta(m.E[st], b'data')
            a[2] = [[p[0], p[1], p[2] + dz] if p[2] + oz >= top - 0.01 else list(p) for p in a[2]]
    if not found: return found
    desc = '; '.join('%s (%s, %g u high, %s..%s)' % x for x in found)[:900]
    if fix:
        c.log.append('thintrigfix: %d boost/gravity triggers at most %g u high: top face raised to %g u high (bottom kept): %s' % (len(found), max_h, to, desc))
        c.todo.append('thintrigfix: check in game that the %d raised boost/gravity triggers fire once per touch and nothing else changed' % len(found))
    else:
        c.todo.append('thintrig: %d boost/gravity triggers are at most %g u high (CS2-Porter reports CS2 can miss touches on these; not seen in our ports yet). If one does not fire in game, run stage D thintrigfix: %s' % (len(found), max_h, desc))
    return found


# ---------------------------------------------------------------- spawns in the floor (B3, Nov 2026)
# From CS2-Porter vmf.py _lift_spawns (MIT, copyright bcanusar), adapted to mapsanity's mesh floors: a spawn whose origin is on the floor
# or up to 8 u in it goes to 2 u above the highest floor under its five footprint columns, when nothing solid is within 72 u above that.
# mapsanity (read-only) reports these as spawn_in_floor ("all teams are full", cs2-map-mcp's finding). Spawns 0.05-2 u above the floor
# (spawn_low) are left alone: imported spawns sit at 0.6-0.8 and play. The stage C step reports; stage D `spawnliftfix` moves them.
SPAWN_LIFT = 2.0
SPAWN_SINK = 8.0
SPAWN_DROP = (16.0, 48.0)    # spawns floating this far over the floor: CS2 put the player ~35 u up, into a low roof (cs2-slop-porting SPAWN_DROP_MAX,
                             # ba_jail_os_gulag_d); CS:GO dropped them to the floor. Only stage D `spawndropfix` moves them (a prop floor isn't seen)
SPAWN_COLS = [(0.0, 0.0)] + [(sx * 15.5, sy * 15.5) for sx in (-1, 1) for sy in (-1, 1)]


def spawn_drop(m, c, fix=False):
    """Spawns SPAWN_DROP[0]..[1] units over the solid floor under their 32 x 32 footprint -> SPAWN_LIFT over it (stage D `spawndropfix`);
    report only otherwise (stage C `spawnlift`). Props aren't meshes, so a spawn standing on a prop would drop through it: check the list."""
    import mapsanity as MS
    spawns = [e for e in m.by_class('info_player_terrorist', 'info_player_counterterrorist', 'info_player_start')]
    if not spawns: return []
    cells = {(int(math.floor((m.origin(e)[0] + dx) / MS.CELL)), int(math.floor((m.origin(e)[1] + dy) / MS.CELL)))
             for e in spawns for dx in (-16, 16) for dy in (-16, 16)}
    tris = MS.solid_triangles(m, cells)
    props = [m.origin(e) for e in m.entities() if m.cls(e).startswith('prop_')]
    out = []
    for e in spawns:
        o = m.origin(e)
        near = [t for t in tris if min(p[0] for p in t) <= o[0] + 17 and max(p[0] for p in t) >= o[0] - 17
                and min(p[1] for p in t) <= o[1] + 17 and max(p[1] for p in t) >= o[1] - 17]
        fl = [MS.floor_below(near, (o[0] + dx, o[1] + dy, o[2]), start=0.0, drop=SPAWN_DROP[1] + 1) for dx, dy in SPAWN_COLS]
        fl = [z for z in fl if z is not None]
        if not fl: continue
        floor = max(fl); gap = o[2] - floor
        if not SPAWN_DROP[0] <= gap <= SPAWN_DROP[1]: continue
        prop = any(abs(p[0] - o[0]) < 48 and abs(p[1] - o[1]) < 48 and floor - 4 <= p[2] <= o[2] for p in props)
        label = '%s %s at %s' % (m.cls(e), m.name(e) or '(unnamed)', ' '.join('%g' % round(x, 1) for x in o))
        out.append((label, round(gap, 1), round(floor + SPAWN_LIFT, 2), not prop))
        if fix and not prop: dmx.set_(m.E[e], b'origin', dmx.T_V3, [float(o[0]), float(o[1]), float(round(floor + SPAWN_LIFT, 2))])
    if not out: return out
    desc = lambda L: '; '.join('%s (%g u up)' % x[:2] for x in L)[:700]
    moved = [x for x in out if x[3]]; held = [x for x in out if not x[3]]
    if fix:
        if moved: c.log.append('spawndropfix: %d spawns floating %g-%g u over the floor put down to 2 u over it: %s' % (len(moved), SPAWN_DROP[0], SPAWN_DROP[1], desc(moved)))
        if held: c.todo.append('spawndropfix: %d floating spawns left (a prop under them may be the floor): %s' % (len(held), desc(held)))
    else:
        c.todo.append('spawndrop: %d spawns float %g-%g u over the floor (CS2 may spawn the player into a low roof; stage D spawndropfix puts them down): %s'
                      % (len(out), SPAWN_DROP[0], SPAWN_DROP[1], desc(out)))
    return out


def spawn_lift(m, c, fix=False):
    import mapsanity as MS
    spawns = [e for e in m.by_class('info_player_terrorist', 'info_player_counterterrorist', 'info_player_start')]
    if not spawns: return []
    cells = {(int(math.floor((m.origin(e)[0] + dx) / MS.CELL)), int(math.floor((m.origin(e)[1] + dy) / MS.CELL)))
             for e in spawns for dx in (-16, 16) for dy in (-16, 16)}
    tris = MS.solid_triangles(m, cells)
    out = []
    for e in spawns:
        o = m.origin(e)
        near = [t for t in tris if min(p[0] for p in t) <= o[0] + 17 and max(p[0] for p in t) >= o[0] - 17
                and min(p[1] for p in t) <= o[1] + 17 and max(p[1] for p in t) >= o[1] - 17]
        fl = [MS.floor_below(near, (o[0] + dx, o[1] + dy, o[2]), start=SPAWN_SINK, drop=0.5 + SPAWN_SINK) for dx, dy in SPAWN_COLS]
        fl = [z for z in fl if z is not None]
        if not fl: continue
        floor = max(fl)
        if o[2] - floor >= 0.05: continue                       # standing on it (or above): not in the floor
        z = round(floor + SPAWN_LIFT, 2)
        ok = MS.ceiling_above(near, (o[0], o[1], z), foot=0.01) is None
        label = '%s %s at %s' % (m.cls(e), m.name(e) or '(unnamed)', ' '.join('%g' % round(x, 1) for x in o))
        out.append((label, round(o[2] - floor, 2), z, ok))
        if fix and ok: dmx.set_(m.E[e], b'origin', dmx.T_V3, [float(o[0]), float(o[1]), float(z)])
    if not out: return out
    moved = [x for x in out if x[3]]; stuck = [x for x in out if not x[3]]
    desc = lambda L: '; '.join('%s (%+g u, to z %g)' % x[:3] for x in L)[:700]
    if fix:
        if moved: c.log.append('spawnliftfix: %d spawns on or in the floor moved to 2 u above it: %s' % (len(moved), desc(moved)))
        if stuck: c.todo.append('spawnliftfix: %d spawns in the floor left in place (no 72 u of headroom above the lifted spot): %s' % (len(stuck), desc(stuck)))
    else:
        c.todo.append('spawnlift: %d spawns on or up to 8 u in the floor (CS2 may refuse them: "all teams are full"; %d can be lifted 2 u above it '
                      'with stage D spawnliftfix, %d have no room): %s' % (len(out), len(moved), len(stuck), desc(out)))
    return out


# ---------------------------------------------------------------- names that look like numbers (B4, Nov 2026)
# Valve's importer reads entity values that look like numbers as numbers: mg_antique_course's path_tracks "001".."003" and sounds "000"
# came out as "1".."3" and "0" (targetname, target and parentname alike, 23 Nov 2026), and CS2-Porter (vmf.py decimal_values, MIT,
# copyright bcanusar) reports "1.01" -> "1.010000". Outputs still name the original text ("000" PlaySound), so they reach nothing, and two
# names can collapse into one ("0" and "000"). `numnames` puts the exact VMF text back on name-like keys and output targets, before `io`
# restores the dropped outputs. A converted value with more than one possible original is listed, not guessed.
NAME_KEYS = ('targetname', 'target', 'parentname', 'filtername', 'damagefilter', 'landmark', 'measurereference', 'measuretarget',
             'lightingorigin', 'sourceentityname', 'cpoint1', 'cpoint2', 'cpoint3', 'cpoint4', 'template01', 'template02', 'template03',
             'template04', 'template05', 'template06', 'template07', 'template08', 'template09', 'template10', 'target_destination')


def imported_form(v):
    """the text the importer writes for a value that looks like a number (None when it keeps the text as it is)"""
    t = v.strip()
    if re.fullmatch(r'[-+]?\d+', t):
        f = str(int(t))
    elif re.fullmatch(r'[-+]?(?:\d+\.\d*|\.\d+)', t):
        f = '%f' % float(t)
    else:
        return None
    return f if f != v else None


def numeric_names(m, c, vmfp):
    world, ents = _vmf(vmfp)
    names = {(e.get('targetname') or '') for e in ents} - {''}
    back = collections.defaultdict(set)                  # (key, imported text) -> originals
    for e in ents:
        for k, v in e.kv:
            kl = k.lower()
            if kl in NAME_KEYS or (v in names and kl not in ('classname', 'model')):
                f = imported_form(v)
                if f is not None: back[(kl, f)].add(v)
        for cn in (x for x in e.ch if x.name == 'connections'):
            for _k, v in cn.kv:
                tgt = v.split('\x1b' if '\x1b' in v else ',')[0]
                f = imported_form(tgt)
                if f is not None: back[('@target', f)].add(tgt)
    if not back: return 0
    for e in ents:                                       # a VMF name that already is the converted text makes that text ambiguous
        for k, v in e.kv:
            if (k.lower(), v) in back: back[(k.lower(), v)].add(v)
        for cn in (x for x in e.ch if x.name == 'connections'):
            for _k, v in cn.kv:
                tgt = v.split('\x1b' if '\x1b' in v else ',')[0]
                if ('@target', tgt) in back: back[('@target', tgt)].add(tgt)
    fixed = collections.Counter(); unsure = set()
    for e in m.entities():
        for a in m.props(e)['attrs']:
            if not isinstance(a[2], bytes): continue
            key = (a[0].decode('utf-8', 'replace').lower(), a[2].decode('utf-8', 'replace'))
            orig = back.get(key)
            if not orig: continue
            if len(orig) == 1: a[2] = next(iter(orig)).encode('utf-8'); fixed[key[0]] += 1
            else: unsure.add('%s "%s" (was one of %s)' % (key[0], key[1], ', '.join(sorted(orig))))
    for e, cc in m.all_conns():
        t = (dmx.get(cc, b'targetName') or b'').decode('utf-8', 'replace')
        orig = back.get(('@target', t)) or back.get(('targetname', t))
        if orig and len(orig) == 1: dmx.set_(cc, b'targetName', dmx.T_STR, next(iter(orig)).encode('utf-8')); fixed['output target'] += 1
        elif orig: unsure.add('output target "%s" (was one of %s)' % (t, ', '.join(sorted(orig))))
    n = sum(fixed.values())
    if n: c.log.append('numnames: %d values the importer read as numbers put back as the VMF text (%s)' % (n, ', '.join('%s %d' % kv for kv in sorted(fixed.items()))))
    if unsure: c.todo.append('numnames: names the importer changed that could come from several VMF names, left as they are: %s' % '; '.join(sorted(unsure))[:600])
    return n
