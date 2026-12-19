"""Give custom player models the stock agent's ragdoll mass, inertia, damping and joint friction.

Why: a player model built from a Source 2 Viewer decompile of an agent (docs/creation/models.md, gmod2cs2.py, cs21.6 models.py) has
physics shapes and rebuilt joints but no body markup, so it compiles with mass 0 (engine default from shape volume), inertia scale 1,
no damping and frictionless joints (motion_resistance "none"). The stock agent compiles with 272 kg over 15 bodies, inertia scale 7,
angular damping 1-3 and joint friction 0.15-0.38 (read from tm_phoenix.vmdl_c PHYS, 5 Dec 2026). The same death impulse throws the
light, undamped custom ragdoll across the room.

This adds a PhysicsBodyMarkupList (target_body, mass_override, inertia_scale, linear_damping, angular_damping, linear_drag,
angular_drag) for every body the model's PhysicsShapeList has, with the stock agent's values, and sets motion_resistance "friction"
with the stock joint's friction on each joint whose parent/child pair the stock agent has. Read from the installed game at run time
(nothing of Valve's is stored here). Running it again replaces its own block, so it is safe to repeat.

usage: python -I create/playermodels/ragdoll_fix.py --out <dir> [--root <dir>] [--vpk <game/csgo/pak01_dir.vpk>]
                                                    [--stock agents/models/tm_phoenix/tm_phoenix.vmdl_c] [--scale 1.0] <vmdl or folder>...
  Writes each patched vmdl to <out>/<path relative to --root> (never in place); deploy with create/deploy_addon.py.
  --scale  multiplies every mass (1.0 = stock). Exit 1 when a vmdl has no PhysicsShapeList or no body matched.
  --dump   print the stock values and stop.
"""
import os, re, sys, json, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
_T16 = os.path.join(HERE, '..', '..', 'projects', 'cs21.6', 'tools')     # vpk.py (VPK reader, loaded by file below)
_S2 = os.path.join(HERE, '..', 's2')                                       # kv3bin.py (binary KV3)
if _S2 not in sys.path: sys.path.append(_S2)
import kv3bin   # noqa: E402
import importlib.util   # noqa: E402
# cs21.6's vpk.py, loaded under its own name: create/playermodels has a different vpk.py (entries()) that cs2view needs, and a plain
# `import vpk` here cached this one for the whole pipeline run, so the CS2 poses failed to load (17 Dec 2026)
_spec = importlib.util.spec_from_file_location('vpk_cs16', os.path.join(_T16, 'vpk.py'))
vpk = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(vpk)

DEF_VPK = r'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive\game\csgo\pak01_dir.vpk'
MARK = '// ragdoll_fix: stock agent body markup'


def stock_values(vpk_path, name):
    v = kv3bin.decode_resource(vpk.extract(vpk_path, name), 'PHYS')
    names = v['m_boneNames']
    bodies = {}
    for i, p in enumerate(v['m_parts']):
        bodies[names[i]] = {'mass': float(p['m_flMass']), 'inertia': float(p['m_flInertiaScale']),
                            'lin_damp': float(p['m_flLinearDamping']), 'ang_damp': float(p['m_flAngularDamping']),
                            'lin_drag': float(p['m_flLinearDrag']), 'ang_drag': float(p['m_flAngularDrag'])}
    joints = {}
    for j in v.get('m_joints', []):
        a, b = names[j['m_nBody1']], names[j['m_nBody2']]
        joints[(a, b)] = float(j.get('m_flFriction', 0.0))
    return bodies, joints


def _block_end(lines, i):
    """index of the line closing the { ... } block whose opening brace is on line i"""
    depth = 0
    for k in range(i, len(lines)):
        depth += lines[k].count('{') + lines[k].count('[') - lines[k].count('}') - lines[k].count(']')
        if depth == 0 and k > i: return k
    raise ValueError('unbalanced block from line %d' % (i + 1))


def _open_brace(lines, i):
    k = i
    while lines[k].strip() != '{': k -= 1
    return k


def patch(txt, bodies, joints, scale=1.0):
    lines = txt.split('\n')
    # drop an earlier run's block
    for i, l in enumerate(lines):
        if MARK in l:
            s = _open_brace(lines, i)
            e = _block_end(lines, s)
            del lines[s:e + 1]
            break
    # the decompile's CPhysicsBodyGameMarkupData game data (one empty-tag entry per body) also counts as body markup: the compiler
    # stops on "Duplicate target body ... in body markup" unless it goes. Only removed when every tag is empty.
    for i, l in enumerate(lines):
        if 'game_class = "CPhysicsBodyGameMarkupData"' in l:
            s = _open_brace(lines, i); e = _block_end(lines, s)
            if any(re.search(r'm_Tag = "[^"]', x) for x in lines[s:e]): return None, 'CPhysicsBodyGameMarkupData has tags; not touched'
            del lines[s:e + 1]
            break
    shapes = [i for i, l in enumerate(lines) if '_class = "PhysicsShapeList"' in l]
    if not shapes: return None, 'no PhysicsShapeList'
    s = _open_brace(lines, shapes[0]); e = _block_end(lines, s)
    have = []
    for l in lines[s:e]:
        m = re.search(r'parent_bone = "([^"]+)"', l)
        if m and m.group(1) not in have: have.append(m.group(1))
    used = [b for b in have if b in bodies]
    if not used: return None, 'no physics body matches the stock agent (%s)' % ', '.join(have[:6])
    # joints: motion_resistance friction + the stock joint's friction
    nj = 0
    i = 0
    while i < len(lines):
        if re.search(r'_class = "PhysicsJoint(Conical|Revolute|Fixed|Spherical)"', lines[i]):
            js = _open_brace(lines, i); je = _block_end(lines, js)
            blk = lines[js:je + 1]
            pb = next((re.search(r'"([^"]+)"', l).group(1) for l in blk if 'parent_body' in l), None)
            cb = next((re.search(r'"([^"]+)"', l).group(1) for l in blk if 'child_body' in l), None)
            fr = joints.get((pb, cb), joints.get((cb, pb)))
            if fr is not None:
                ind = re.match(r'\s*', lines[i]).group(0)
                blk = [l for l in blk if not re.match(r'\s*(friction|motion_resistance) = ', l)]
                at = next(k for k, l in enumerate(blk) if '_class' in l) + 1
                blk[at:at] = [ind + 'motion_resistance = "friction"', ind + 'friction = %.6f' % fr]
                lines[js:je + 1] = blk
                je = js + len(blk) - 1
                nj += 1
            i = je + 1
            continue
        i += 1
    # body markup list: a sibling of the PhysicsShapeList, inserted before it
    s = _open_brace(lines, next(i for i, l in enumerate(lines) if '_class = "PhysicsShapeList"' in l))
    ind = re.match(r'\s*', lines[s]).group(0)
    t1, t2, t3 = ind + '\t', ind + '\t\t', ind + '\t\t\t'
    out = [ind + '{', t1 + MARK, t1 + '_class = "PhysicsBodyMarkupList"', t1 + 'children = ', t1 + '[']
    for b in used:
        v = bodies[b]
        out += [t2 + '{', t3 + '_class = "PhysicsBodyMarkup"', t3 + 'target_body = "%s"' % b,
                t3 + 'mass_override = %.6f' % (v['mass'] * scale), t3 + 'inertia_scale = %.6f' % v['inertia'],
                t3 + 'linear_damping = %.6f' % v['lin_damp'], t3 + 'angular_damping = %.6f' % v['ang_damp'],
                t3 + 'linear_drag = %.6f' % v['lin_drag'], t3 + 'angular_drag = %.6f' % v['ang_drag'],
                t3 + 'use_mass_center_override = false', t3 + 'mass_center_override = [ 0.0, 0.0, 0.0 ]', t2 + '},']
    out += [t1 + ']', ind + '},']
    lines[s:s] = out
    res = '\n'.join(lines)
    if res.count('{') != res.count('}') or res.count('[') != res.count(']'): return None, 'braces unbalanced after patch'
    return res, '%d bodies (%.0f kg), %d joints' % (len(used), sum(bodies[b]['mass'] for b in used) * scale, nj)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('paths', nargs='*')
    ap.add_argument('--out'); ap.add_argument('--root')
    ap.add_argument('--vpk', default=DEF_VPK)
    ap.add_argument('--stock', default='agents/models/tm_phoenix/tm_phoenix.vmdl_c')
    ap.add_argument('--scale', type=float, default=1.0)
    ap.add_argument('--dump', action='store_true')
    a = ap.parse_args()
    bodies, joints = stock_values(a.vpk, a.stock)
    if a.dump:
        print(json.dumps({'bodies': bodies, 'joints': {'%s>%s' % k: v for k, v in joints.items()}}, indent=1)); return 0
    if not a.out: ap.error('--out is required')
    files = []
    for p in a.paths:
        if os.path.isdir(p):
            for d, _, fs in os.walk(p):
                files += [os.path.join(d, f) for f in fs if f.endswith('.vmdl')]
        else: files.append(p)
    root = a.root or os.path.commonpath([os.path.dirname(f) for f in files]) if files else '.'
    bad = 0
    for f in sorted(files):
        txt = open(f, encoding='utf-8').read()
        if 'PhysicsShapeList' not in txt: continue          # props, weapons: not player models
        res, msg = patch(txt, bodies, joints, a.scale)
        rel = os.path.relpath(f, root)
        if res is None: print('SKIP', rel, '-', msg); bad += 1; continue
        dst = os.path.join(a.out, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, 'w', encoding='utf-8', newline='') as o: o.write(res)
        print('ok  ', rel, '-', msg)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
