"""Damage for converted lasers: every CS:GO env_laser (and, since 20 Dec 2026, env_beam: LightningStart -> LightningEnd, the
ones beams.py flags too) with damage > 0 that has no trigger_hurt along it gets a trigger_hurt
box (8 units wide) between its end points, named <laser>_hurt (or laserhurt_N when unnamed), same start state as the beam, and
every Enable / Disable / Toggle sent to the beam is also sent to the hurt. Run after stage C (the beams are already func_brushes).

usage: laserhurt.py <vmap in> <csgo vmf> <vmap out>
       laserhurt.py <vmap in> <csgo vmf> --dry-run      report what would be added; writes nothing
Rerun-safe: a laser with a trigger_hurt along it already (an earlier run's, or the mapper's) is skipped. No VMF left (older ports)?
`bsp2vmf_lite.py <map.bsp> <out.vmf> --entities` writes one from the BSP's entity lump that this reads the same way.
"""
import os, sys, re
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dmx, vmapedit as V, vmf as vmfmod, beams

argv = [a for a in sys.argv[1:] if a != '--dry-run']; dry = '--dry-run' in sys.argv[1:]
if len(argv) != (2 if dry else 3): sys.exit(__doc__)
src, vmfp = argv[:2]; dst = None if dry else argv[2]
m = V.Map(src)
root = vmfmod.parse(open(vmfp, encoding='utf-8', errors='replace').read())
ents = [n for n in root.ch if n.name == 'entity']
names = {}
for e in ents:
    n = e.get('targetname')
    if n: names.setdefault(n.lower(), e)
def org(e): return [float(x) for x in e.get('origin', '0 0 0').split()]
hurts = []
added_segs = []                                   # thin laser hurts, this run's or an earlier run's: (a, b) of their 8-wide beam boxes
LH_NAME = re.compile(r'^(.+_hurt|laserhurt_(\d+))$', re.I); k0 = 0
def _laserhurt_seg(h):
    """(a, b) of a trigger_hurt an earlier laserhurt run made (named <laser>_hurt / laserhurt_N, one mesh of build_mesh's 8 points:
    start, end, end, start, start, end, end, start), else None. Its bounding box would hide a neighbouring laser on a rerun."""
    if not LH_NAME.match(m.name(h) or ''): return None
    ms = [n for n in m.children(h) if m.type(n) == b'CMapMesh']
    if len(ms) != 1 or m.children(ms[0]): return None
    P = [np.array(p, float) for p in m.mesh_points(ms[0])]
    if len(P) != 8: return None
    a = (P[0] + P[3] + P[4] + P[7]) / 4; b = (P[1] + P[2] + P[5] + P[6]) / 4
    if max(float(np.linalg.norm(P[i] - a)) for i in (0, 3, 4, 7)) > 5 or max(float(np.linalg.norm(P[i] - b)) for i in (1, 2, 5, 6)) > 5: return None
    return a, b
for h in m.by_class('trigger_hurt'):
    mm = LH_NAME.match(m.name(h) or '')
    if mm and mm.group(2): k0 = max(k0, int(mm.group(2)))
    seg = _laserhurt_seg(h)
    if seg is not None: added_segs.append(seg); continue
    bb = m.bounds(h)
    if bb: hurts.append((np.array(bb[0]) - 8, np.array(bb[1]) + 8))
def _near_seg(p, a, b, r=8.0):
    a, b = np.array(a, float), np.array(b, float); d = b - a; L = float(d @ d)
    t = 0.0 if L == 0 else min(1.0, max(0.0, float((p - a) @ d) / L))
    return float(np.linalg.norm(p - (a + d * t))) <= r
def hurt_along(a, b):
    """a trigger_hurt the map has (its bounds + 8) touches the laser, or the laser lies along one this run added (every sample within
    8 units of it: the added ones are thin boxes, so their bounding box would swallow a crossing or neighbouring laser; mg_faohu_course
    stage 5's fan of diagonal lasers, mg_metal_course_level_2's laser chain, 20 Dec 2026)"""
    P = [np.array(a) * (1 - t) + np.array(b) * t for t in np.linspace(0, 1, 9)]
    if any(any((p >= lo).all() and (p <= hi).all() for lo, hi in hurts) for p in P): return True
    return any(all(_near_seg(p, sa, sb) for p in P) for sa, sb in added_segs)
tm = V.Map(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'laser_template.vmap')); tnode = tm.children(tm.world)[0]
done = set(); added = []; k = k0                # unnamed ones carry on from an earlier run's laserhurt_N
targeted = {}
for e, cc in list(m.all_conns()):
    targeted.setdefault(dmx.get(cc, b'targetName').decode().lower(), []).append((e, cc))
for e in ents:
    cls = (e.get('classname') or '').lower()
    if cls not in ('env_laser', 'env_beam') or float(e.get('damage', '0') or 0) <= 0: continue
    if cls == 'env_laser':
        t = names.get((e.get('LaserTarget') or '').lower())
        if t is None: continue
        a, b = org(e), org(t)
    else:                                       # env_beam: LightningStart -> LightningEnd, a missing end at the beam itself (as beams.py draws it)
        s0 = names.get((e.get('LightningStart') or '').lower()); t = names.get((e.get('LightningEnd') or '').lower())
        if s0 is None and t is None: continue
        a = org(s0) if s0 is not None else org(e); b = org(t) if t is not None else org(e)
        if sum((x - y) ** 2 for x, y in zip(a, b)) < 1: continue
    key = tuple(sorted([tuple(round(x) for x in a), tuple(round(x) for x in b)]))
    if key in done or hurt_along(a, b): continue
    done.add(key); k += 1
    nm = e.get('targetname', '')
    hname = (nm + '_hurt') if nm else 'laserhurt_%d' % k
    sf = int(e.get('spawnflags', '0') or 0); on = bool(sf & 1) or not nm
    mid = [(x + y) / 2 for x, y in zip(a, b)]
    ent = m.new_entity('trigger_hurt', mid, {'targetname': hname, 'spawnflags': '1', 'StartDisabled': '0' if on else '1',
                       'damage': e.get('damage'), 'damagecap': '20', 'damagetype': '0', 'damagemodel': '0', 'nodmgforce': '0',
                       'forgivedelay': '3', 'thinkalways': '0'})
    j = beams.build_mesh(m, tm, tnode, a, b, 8.0, 'materials/tools/toolstrigger.vmat')
    dmx.geta(m.E[ent], b'children')[2].append(j)
    added_segs.append((a, b))
    n_io = 0
    for src_e, cc in targeted.get(nm.lower(), []) if nm else []:
        inp = dmx.get(cc, b'inputName').decode().lower()
        if inp in ('enable', 'disable', 'toggle'):
            m.add_conn(src_e, dmx.get(cc, b'outputName').decode(), hname, inp.capitalize(), dmx.get(cc, b'overrideParam').decode(),
                       dmx.get(cc, b'delay'), dmx.get(cc, b'timesToFire')); n_io += 1
    added.append('%s (damage %s%s%s)' % (hname, e.get('damage'), '' if on else ', starts off', ', %d I/O copied' % n_io if n_io else ''))
if dry:
    print('dry run, nothing written: would add %d trigger_hurt along lasers: %s' % (len(added), '; '.join(added)))
else:
    open(dst, 'wb').write(m.dumps())
    print('added %d trigger_hurt along lasers: %s' % (len(added), '; '.join(added)))
