"""Blender script: a rigged humanoid FBX or GLB (Mixamo / Unreal / Riot style bone names, as The Models Resource rips carry) ->
<out>.npz for the converter, with the skeleton renamed to GMod's ValveBiped names so gmod2cs2 treats it like any GMod player model.

    blender -b --factory-startup -P fbx_export.py -- <model.fbx|.glb> <out.npz> [--drop material,material] [--drop-bones regex] [--fold-bones regex [--fold-dir down|back|backdown] [--fold-scale k]] [--drop-orphans] [--drop-weapons] [--anim-pose]

--drop leaves out the triangles of those materials (props lying at the feet, a weapon held in the bind pose); --drop-bones leaves out
triangles with a vertex mostly (> 50 %) skinned to bones whose name matches (tails or wings CS2 can't move: Ahri's '.*Tail.*').
--fold-bones keeps them instead: each matching chain is swung from its root to hang back and down behind the body (its curl kept), the
mesh baked in that pose, and the chain then rides rigidly on its nearest mapped parent (pelvis for tails), like a hat on the head.
--anim-pose takes the file's first animation frame as the rest pose (modelviewer.lol exports carry the T-Pose picked there; some Riot
bind poses are contorted: Wukong's head sits beside his body).
--drop-orphans leaves out parts mostly skinned to bones with no body bone above them (Riot: weapons and props hung off the root,
which would float where the bind pose left them). --drop-weapons leaves out weapons and props by name: materials matching WEAPON
(never the model's largest material: Graves' body texture is "gunslinger") and parts mostly skinned to a bone matching it or below one.
A CS2 player holds CS2 weapons.

Meshes with no skin weights (stray spheres, markers) are left out when the file has an armature. Textures a material carries in its
nodes (GLB: embedded) are saved beside the npz as <material>_color.png / _normal.png / _alpha.png and listed in 'textures' (JSON);
fbxprep.py uses them when there is no .mtl. glTF normal maps are OpenGL (Y+): flipped to Source's Y- here.

Writes (Source units, inches; z up; v from the top like a VVD):
  names, parents, world (n,3,4 bone -> model, reference pose), V, N, UV, W, B (3 weights per vertex, like a VVD), tris (k,3),
  tri_mat (k,), materials (names). Prints the bone mapping and any main bone it could not find. srcmdl.SrcModel reads the npz.
Bones it doesn't map (face, hair, props) keep their names; the converter moves them with their nearest mapped parent.
"""
import bpy, re, sys
from mathutils import Vector
import numpy as np

INCH = 1 / 0.0254
WEAPON = re.compile(r'(?i)weapon|wpn|sword|blade|(?<![a-z])axe|gun|rifle|pistol|cannon|staff|spear|scythe|hammer|shield|(?<![a-z])bow(?![a-z])|'
                    r'kama|kunai|lantern|club|mace|dagger|knife|wand|sickle|glaive|halberd|lance|teddy|tibbers|guitar|umbrella|chakram')
SIDE = {'left': 'L', 'right': 'R'}
FINGER = {'thumb': 0, 'index': 1, 'middle': 2, 'ring': 3, 'pinky': 4}


def side_rest(n):
    """'LeftArm' / 'L_Shoulder' / 'l_hand' -> ('L', 'arm'); None when the bone has no side"""
    n = re.sub(r'^.*[:|]', '', n)
    m = re.match(r'(?i)(left|right)_?(.*)$', n) or re.match(r'([LRlr])_(.*)$', n)
    if not m:                                                       # Unreal / Fortnite: side as a suffix (upperarm_l, index_01_r)
        m = re.match(r'(.+?)_([lr])$', n)
        return (m.group(2).upper(), m.group(1).lower().replace('_', '')) if m else None
    return ('L' if m.group(1).lower()[0] == 'l' else 'R'), m.group(2).lower().replace('_', '')


def vb_name(n, spines, riot, leg_is_thigh=False):
    """bone name -> ValveBiped name (or None). riot: the skeleton has its own clavicle, so 'shoulder' is the upper arm (Riot:
    Clavicle, Shoulder, Elbow, Hand; Hip, KneeUpper, Foot, Toe) rather than Mixamo's clavicle"""
    k = re.sub(r'^.*[:|]', '', n).lower()
    k = re.sub(r'^c_', '', k).replace('_', '')                      # Vladimir: C_Hip, C_Waist (C = centre)
    base = {'pevis': 'Pelvis', 'hips': 'Pelvis', 'pelvis': 'Pelvis', 'hip': 'Pelvis', 'waist': 'Pelvis', 'neck': 'Neck1', 'neck1': 'Neck1', 'neck01': 'Neck1', 'head': 'Head1'}
    if k in base: return 'ValveBiped.Bip01_' + base[k]
    if k in spines: return 'ValveBiped.Bip01_' + spines[k] if spines[k] else None
    sr = side_rest(n)
    if not sr: return None
    s, rest = sr
    part = {'shoulder': 'UpperArm' if riot else 'Clavicle', 'clavicle': 'Clavicle', 'arm': 'UpperArm', 'upperarm': 'UpperArm',
            'uparm': 'UpperArm', 'forearm': 'Forearm', 'lowerarm': 'Forearm', 'ball': 'Toe0', 'elbow': 'Forearm', 'elbowlower': 'Forearm', 'lowarm': 'Forearm', 'hand': 'Hand', 'upleg': 'Thigh', 'thigh': 'Thigh', 'hip': 'Thigh',
            'leg': 'Thigh' if leg_is_thigh else 'Calf', 'calf': 'Calf', 'forarm': 'Forearm', 'kneelower': 'Calf', 'knee': 'Calf', 'foot': 'Foot', 'toebase': 'Toe0', 'toe': 'Toe0',
            'armroll': 'Bicep', 'shouldertwist': 'Bicep', 'forearmroll': 'Ulna', 'handtwist': 'Ulna', 'uplegroll': 'Quad'}
    part = part.get(rest) or (part.get(rest[:-1]) if rest.endswith('1') else None)        # Blitzcrank: L_uparm1
    if part: return 'ValveBiped.Bip01_%s_%s' % (s, part)
    f = re.match(r'(?:hand)?(?:finger)?(thumb|index|middle|ring|pinky)0?([123abc]?)(?:jnt)?$', rest)   # Unreal: index_01_l    # Index1-3, index/_b/_c, _jnt
    if f:
        seg = {'': 0, '1': 0, 'a': 0, '2': 1, 'b': 1, '3': 2, 'c': 2}[f.group(2)]
        return 'ValveBiped.Bip01_%s_Finger%d%s' % (s, FINGER[f.group(1)], ('', '1', '2')[seg])
    return None


def node_images(mat):
    """{'color' / 'normal' / 'alpha': bpy image} from a material's node tree (Principled BSDF inputs)"""
    out = {}
    if not mat or not mat.use_nodes: return out
    def img_from(sock, depth=0):
        if not sock.is_linked or depth > 4: return None
        nd = sock.links[0].from_node
        if nd.type == 'TEX_IMAGE': return nd.image
        for i in nd.inputs:
            im = img_from(i, depth + 1)
            if im: return im
        return None
    for nd in mat.node_tree.nodes:
        if nd.type != 'BSDF_PRINCIPLED': continue
        for key, sock in (('color', 'Base Color'), ('normal', 'Normal'), ('alpha', 'Alpha')):
            if sock in nd.inputs:
                im = img_from(nd.inputs[sock])
                if im: out[key] = im
    if 'color' not in out:                   # toon node groups (Fortnite FRv2: T_<name>_CL = colour lit, _N = normal): by texture name
        ims = [nd.image for nd in mat.node_tree.nodes if nd.type == 'TEX_IMAGE' and nd.image]
        big = lambda rx: max((i for i in ims if re.search(rx, i.name, re.I)), key=lambda i: i.size[0] * i.size[1], default=None)
        c = big(r'_(cl|d|bc|basecolor|diffuse|albedo)\.[a-z]+$')
        if c: out['color'] = c
        n = big(r'_n\.[a-z]+$')
        if n and 'normal' not in out and n.size[0] >= 1024: out['normal'] = n
    if 'color' not in out:                   # unlit materials (glTF KHR_materials_unlit): no Principled BSDF, the image feeds an emission mix
        im = next((nd.image for nd in mat.node_tree.nodes if nd.type == 'TEX_IMAGE' and nd.image), None)
        if im: out['color'] = im
    return out


def stand_in_arms(arm):
    """Some rigs leave the standard arm bones without skin and drive the visible arms with custom chains laid over them (Fortnite
    General Grievous: dyn_L_customFrontArm_upperarm / _BackArm_ on upperarm_l, ...). An unmapped bone named <side>_..<part> that
    sits within 4 in of the standard bone of that side and part hands its skin weights to it, so CS2's arms move the mesh. Legs
    the same (thigh_l_IK, dyn_L_custom_calf / _foot / _ball_corrective on Grievous; the foot sits 3.2 in off its standard bone)."""
    part = {'clavicle': 'clavicle', 'upperarm': 'upperarm', 'lowerarm': 'lowerarm', 'forearm': 'lowerarm', 'wrist': 'hand', 'hand': 'hand',
            'thigh': 'thigh', 'calf': 'calf', 'foot': 'foot', 'ball': 'ball'}       # legs too (Grievous: thigh_l_IK, dyn_L_custom_calf / _foot)
    std = {}
    for b in arm.data.bones:
        sr = side_rest(b.name)
        if sr and sr[1] in part and part[sr[1]] == sr[1]: std[(sr[0], sr[1])] = b
    from mathutils.geometry import intersect_point_line
    sc = INCH * arm.matrix_world.to_scale()[0]
    def seg_dist(p, sb):                      # from p to the standard bone's segment (its head to its first child's head, else its tail)
        e = sb.children[0].head_local if sb.children else sb.tail_local
        q, f = intersect_point_line(p, sb.head_local, e)
        q = sb.head_local if f < 0 else e if f > 1 else q
        return (p - q).length * sc
    stdset = {b.name for b in std.values()}
    moves = {}
    for b in arm.data.bones:
        if b.name in stdset: continue
        sr = side_rest(b.name)
        if sr and sr[1] in part: continue                   # a standard bone of another spelling: mapped by vb_name
        sd = (sr[0],) if sr else re.search(r'(?i)(?:^|_)([lr])(?:_|$)', b.name)
        ks = re.findall(r'(?i)(clavicle|upperarm|lowerarm|forearm|wrist|hand|thigh|calf|foot|ball)', b.name)
        if not (sd and ks): continue
        side = sd[0] if sr else sd.group(1)
        tgt = std.get((side.upper(), part[ks[-1].lower()]))
        # on the standard bone (within 4 in of its head: Grievous' custom chains) or along it (3 in of its segment: Sonic's
        # thighRePos_bend_2..5 laid down the thigh, Eggman's l_thigh_ret)
        if tgt and ((b.head_local - tgt.head_local).length * sc < 4.0 or seg_dist(b.head_local, tgt) < 3.0): moves[b.name] = tgt.name
    if not moves: return
    n = 0
    for o in bpy.data.objects:
        if o.type != 'MESH': continue
        for src, dst in moves.items():
            g = o.vertex_groups.get(src)
            if not g: continue
            d = o.vertex_groups.get(dst) or o.vertex_groups.new(name=dst)
            for v in o.data.vertices:
                for e in v.groups:
                    if e.group == g.index and e.weight > 0:
                        d.add([v.index], e.weight, 'ADD'); n += 1
            o.vertex_groups.remove(g)
    # their children (claw fingers, wires) now hang from the standard bone, so they move with the arm rather than the custom chain's root
    bpy.context.view_layer.objects.active = arm
    for o in bpy.context.view_layer.objects: o.select_set(o is arm)
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.data.edit_bones; k = 0
    for src, dst in moves.items():
        for c in [c for c in eb[src].children if c.name not in moves]:
            c.use_connect = False; c.parent = eb[dst]; k += 1
    bpy.ops.object.mode_set(mode='OBJECT')
    print('  stand-in arm bones: %s (%d weights moved, %d children re-parented)' % (', '.join('%s -> %s' % kv for kv in sorted(moves.items())), n, k))


def fold(arm, rx, how='backdown', scale=1.0):
    """swing every chain of bones matching rx (from its first matching bone) to point back and down, keeping a little of its
    sideways spread; children follow. Front is found from the feet (toe - foot), else -Y (glTF imports face -Y)."""
    from mathutils import Matrix
    pb = arm.pose.bones
    names = [b.name for b in arm.data.bones]
    def find(*keys):
        for b in arm.data.bones:
            k = b.name.lower().replace('_', '')
            if any(k.endswith(x) for x in keys): return b
    toe, foot = find('lefttoebase', 'ltoe', 'lefttoe'), find('leftfoot', 'lfoot')
    fwd = Vector((0, -1, 0))
    if toe and foot:
        f = (toe.head_local - foot.head_local); f.z = 0
        if f.length > 1e-4: fwd = f.normalized()
    back, down = -fwd, Vector((0, 0, -1))
    def kids(b): return [c for c in b.children if rx.fullmatch(c.name)]
    roots, todo = [], [b for b in arm.data.bones if rx.fullmatch(b.name) and not (b.parent and rx.fullmatch(b.parent.name))]
    while todo:                          # a hub several chains branch from (Ahri's nine tails share one) is not swung: its branches are
        b = todo.pop()
        if len(kids(b)) > 1: todo += kids(b)
        else: roots.append(b)
    for b in roots:
        tips = [c for c in b.children_recursive] or [b]
        tip = max(tips, key=lambda c: (pb[c.name].tail - pb[b.name].head).length)
        d = (pb[tip.name].tail - pb[b.name].head)
        if d.length < 1e-4: continue
        side = d - back * d.dot(back); side.z = 0
        bw, dw = {'down': (0.25, 1.0), 'back': (1.0, 0.15)}.get(how, (0.7, 0.6))     # capes hang down; a tail sticks out back
        target = (back * bw + down * dw + (side.normalized() * 0.25 if side.length > 1e-4 else Vector())).normalized()
        q = d.normalized().rotation_difference(target)
        h = pb[b.name].head.copy()
        M = Matrix.Translation(h) @ q.to_matrix().to_4x4() @ Matrix.Translation(-h)
        p = pb[b.name]
        p.matrix = M @ p.matrix
        if scale != 1.0: p.scale = (p.scale[0] * scale, p.scale[1] * scale, p.scale[2] * scale)   # --fold-scale: a long tail shortened
        bpy.context.view_layer.update()
    print('  folded %d chains back and down (%s)' % (len(roots), rx.pattern))


def anc_chain(k, parents):
    out = []
    while parents[k] >= 0: k = parents[k]; out.append(k)
    return out


def chains(arm, meshes, bones, names, index, parents, deps, fold_rx):
    """Unmapped skinned parts (a chain = the first unmapped bone below a mapped one or the root, with everything under it).
    A chain hung off the root or the torso that sits on a limb or the head is re-parented onto that bone (Riot helpers: Ezreal's
    R_MidLeg on the pelvis, Aurora's hat on the root); a chain that is a prop is returned (its bones' skin is left out): hung off the
    root and away from the body, below the floor or lying flat at the feet, or anything (not on an arm, not folded) whose centre is
    far out from the body. parents[] is edited in place."""
    from collections import defaultdict
    pb = arm.pose.bones
    mapped = [x.startswith('ValveBiped.') for x in names]
    def root_of(i):
        r = i
        while parents[r] >= 0 and not mapped[parents[r]]: r = parents[r]
        return r
    pts, ptsb = defaultdict(list), defaultdict(list)
    for o in meshes:
        ev = o.evaluated_get(deps).data
        gname = {g.index: g.name for g in o.vertex_groups}
        for v in o.data.vertices:
            gs = [(g.weight, gname.get(g.group)) for g in v.groups if gname.get(g.group) in index]
            if not gs: continue
            w, nm = max(gs)
            i = index[nm]
            if mapped[i]: continue
            pts[root_of(i)].append(np.array(o.matrix_world @ ev.vertices[v.index].co)); ptsb[i].append(pts[root_of(i)][-1])
    def head(i): return np.array(pb[bones[i].name].head)
    pel = next((i for i, n in enumerate(names) if n.endswith('_Pelvis')), None)
    axis = head(pel)[:2] if pel is not None else np.zeros(2)
    segs = []                                         # mapped bone -> its first mapped child: the segment its skin lies along
    for i, n in enumerate(names):
        if not mapped[i]: continue
        def up(c):                                    # nearest mapped ancestor (Ezreal: Thigh -> KneeUpper -> Calf)
            q = parents[c]
            while q >= 0 and not mapped[q]: q = parents[q]
            return q
        kids = [c for c in range(len(names)) if mapped[c] and up(c) == i]
        for c in kids or [i]: segs.append((i, head(i), head(c) if c != i else head(i) + np.array([0, 0, 0.12 if 'Head' in n else 0.04])))
    def seg_dist(x, a, b):
        ab = b - a; t = np.clip((x - a) @ ab / max(1e-9, ab @ ab), 0, 1); return np.linalg.norm(x - (a + t * ab))
    torso = ('Pelvis', 'Spine', 'Spine1', 'Spine2', 'Spine4')
    props = set()
    for r, P in pts.items():
        P = np.array(P); c = P.mean(0); lo, hi = P.min(0), P.max(0)
        par = parents[r]; pname = names[par].replace('ValveBiped.Bip01_', '') if par >= 0 else None
        if fold_rx and fold_rx.fullmatch(bones[r].name): continue
        hd = np.linalg.norm(c[:2] - axis)
        on_arm = pname is not None and any(k in pname for k in ('Clavicle', 'UpperArm', 'Forearm', 'Hand', 'Finger'))
        # a chain on the head or neck is the head's own (jaw, muzzle, ears): never "far out", Warwick's head sits 26 in forward of his
        # hips and the whole of it was left out (skink52 16 Dec 2026: "no head?")
        on_head = pname is not None and any(k in pname for k in ('Head', 'Neck'))
        # a cape's top pieces sit out behind wide shoulders: Darius's R_/L_Cape_1 at 15.3 in were left out and the rest hung loose
        # ("cape appears detached", skink52 16 Dec 2026)
        # ... and so do a long tail's segments and a backpack's scrolls (Warwick's Tail2-4 at 43-90 in, Ryze's scrolls: "tail seems to be cut off",
        # "backpack scrolls are still invisible", jiggle review 16 Dec 2026)
        cape = bool(re.search(r'(?i)cape|cloak|mantle|tail|scroll', bones[r].name))
        prop = (par < 0 and (hd > 0.23 or lo[2] < -0.025 or (hi[2] < 0.25 and hi[2] - lo[2] < 0.2))) or lo[2] < -0.05 \
            or (not on_arm and not on_head and not cape and hd > 0.38)
        if prop:
            sub = [i for i in range(len(names)) if root_of(i) == r and not mapped[i]]
            props.update(bones[i].name for i in sub)
            print('  prop left out: %s (%d vertices, centre %s)' % (bones[r].name, len(P), np.round(c / 0.0254, 1)))
            continue
        best = min((sg for sg in segs if names[sg[0]].replace('ValveBiped.Bip01_', '') not in torso), key=lambda sg: seg_dist(c, sg[1], sg[2]), default=None)
        def descends(q, anc):
            while q >= 0:
                if q == anc: return True
                q = parents[q]
            return False
        if par >= 0 and pname not in torso and not (best and best[0] != par and descends(best[0], par)): continue   # Neeko: an
        # elbow helper hung off the clavicle moves onto the forearm it lies on; a limb's own helpers otherwise stay where they are
        below = set()                                  # never re-parent a chain that holds body bones (a loop in the tree: Vi, Shaco)
        stack = [r]
        while stack:
            q = stack.pop(); below.add(q); stack += [c for c in range(len(names)) if parents[c] == q]
        if any(mapped[q] for q in below): continue
        best = min(segs, key=lambda sg: seg_dist(c, sg[1], sg[2]))
        d = seg_dist(c, best[1], best[2])
        if best[0] != par and d < 0.08 and names[best[0]].replace('ValveBiped.Bip01_', '') not in torso:
            parents[r] = best[0]
            print('  re-parented %s onto %s (%.1f in from it)' % (bones[r].name, names[best[0]].replace('ValveBiped.Bip01_', ''), d / 0.0254))
    # a weapon left lying at the feet inside a bigger chain (Ekko's sword under Root: "something on the ground", skink52 16 Dec 2026):
    # an unmapped Weapon* bone whose own skin stays below 0.3 m is a prop with everything under it
    for i, n in enumerate(names):
        if mapped[i] or bones[i].name in props or not re.search(r'(?i)weapon', bones[i].name) or not ptsb[i]: continue
        P = np.array(ptsb[i])
        if P[:, 2].max() < 0.3:
            sub = [k for k in range(len(names)) if not mapped[k] and (k == i or any(q == i for q in anc_chain(k, parents)))]
            props.update(bones[k].name for k in sub)
            print('  weapon at the feet left out: %s (%d vertices)' % (bones[i].name, len(P)))
    return props


def main():
    a = sys.argv[sys.argv.index('--') + 1:]
    src, out = a[0], a[1]
    drop = set(a[a.index('--drop') + 1].split(',')) if '--drop' in a else set()
    drop_bones = re.compile(a[a.index('--drop-bones') + 1], re.I) if '--drop-bones' in a else None
    drop_orphans = '--drop-orphans' in a
    drop_weapons = '--drop-weapons' in a
    fold_dir = a[a.index('--fold-dir') + 1] if '--fold-dir' in a else 'backdown'
    fold_bones = re.compile(a[a.index('--fold-bones') + 1], re.I) if '--fold-bones' in a else None
    bpy.ops.wm.read_factory_settings(use_empty=True)
    gltf = src.lower().endswith(('.glb', '.gltf'))
    if src.lower().endswith('.blend'):           # a rigged .blend (Fortnite exports): open it; the toon outline (Solidify inverted hull) and
        bpy.ops.wm.open_mainfile(filepath=src)   # geometry-node modifiers are display-only, and the meshes are read raw anyway
        for o in bpy.data.objects:
            for m in [m for m in o.modifiers if m.type in ('SOLIDIFY', 'NODES')]: o.modifiers.remove(m)
    elif gltf: bpy.ops.import_scene.gltf(filepath=src)
    else: bpy.ops.import_scene.fbx(filepath=src)
    arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
    stand_in_arms(arm)
    meshes = []
    for o in bpy.data.objects:
        if o.type != 'MESH' or not len(o.data.vertices): continue
        if not o.vertex_groups: print('  left out unskinned mesh %s (%d vertices)' % (o.name, len(o.data.vertices))); continue
        meshes.append(o)
    bones = list(arm.data.bones)
    anim = '--anim-pose' in a
    if anim:
        ad = arm.animation_data
        act = ad.action if ad else None
        if act is None and bpy.data.actions: act = bpy.data.actions[0]; arm.animation_data_create().action = act
        if act:
            bpy.context.scene.frame_set(int(act.frame_range[0])); bpy.context.view_layer.update()
            print('  rest pose from animation %s frame %d' % (act.name, act.frame_range[0]))
        else: print('  no animation: bind pose kept'); anim = False
    fold_scale = float(a[a.index('--fold-scale') + 1]) if '--fold-scale' in a else 1.0
    if fold_bones: fold(arm, fold_bones, fold_dir, fold_scale)
    deps = bpy.context.evaluated_depsgraph_get()
    keys = [re.sub(r'^.*[:|]', '', b.name).lower().replace('_', '') for b in bones]
    sides = [(side_rest(b.name) or ('', ''))[1] for b in bones]
    leg_is_thigh = 'calf' in sides and not any(x in sides for x in ('thigh', 'upleg', 'hip'))   # Shaco: L_leg + L_calf
    riot = any((side_rest(b.name) or ('', ''))[1] == 'clavicle' for b in bones)
    sp = sorted(k for k in keys if re.fullmatch(r'spine\d{0,2}', k))   # Unreal: spine_01 .. spine_05     # spine, spine1, spine2 (, spine3): onto Spine .. Spine4
    if 'chest' in keys: sp.append('chest')                              # Riot: Spine1, Spine2, Chest
    target = {1: ['Spine'], 2: ['Spine', 'Spine4'], 3: ['Spine', 'Spine2', 'Spine4'], 4: ['Spine', 'Spine1', 'Spine2', 'Spine4'],
              5: ['Spine', 'Spine1', 'Spine2', None, 'Spine4']}.get(len(sp), [])     # Fortnite: spine_04 rides spine_03
    spines = dict(zip(sp, target))
    if not any(k in ('hips', 'pelvis', 'hip', 'waist') for k in keys) and len(sp) >= 2:   # no pelvis bone (Annie, Elise): the lowest spine is it
        spines = dict(zip(sp, ['Pelvis'] + {1: ['Spine'], 2: ['Spine', 'Spine4'], 3: ['Spine', 'Spine2', 'Spine4']}.get(len(sp) - 1, [])))
    names, used = [], set()
    for b in bones:
        v = vb_name(b.name, spines, riot, leg_is_thigh)
        if v and v not in used: used.add(v); names.append(v); print('  %-28s -> %s' % (b.name, v))
        else: names.append(b.name)
    for need in ('Pelvis', 'L_Thigh', 'R_Thigh', 'L_UpperArm', 'R_UpperArm', 'Head1', 'L_Hand', 'R_Hand', 'L_Foot', 'R_Foot'):
        if 'ValveBiped.Bip01_' + need not in used: print('  MISSING main bone', need)
    index = {b.name: i for i, b in enumerate(bones)}
    def body_above(b):
        while b is not None:
            if names[index[b.name]].startswith('ValveBiped.'): return True
            b = b.parent
        return False
    orphans = {b.name for b in bones if not body_above(b)}
    def weapon_above(b):
        while b is not None:
            if WEAPON.search(b.name) and not names[index[b.name]].startswith('ValveBiped.'): return True
            b = b.parent
        return False
    weapons = {b.name for b in bones if weapon_above(b)} if drop_weapons else set()
    if weapons: print('  weapon bones left out: %s' % ', '.join(sorted(weapons))[:300])
    parents = [index[b.parent.name] if b.parent else -1 for b in bones]
    lower = {b.name.lower(): i for i, b in enumerate(bones)}
    for i, b in enumerate(bones):      # Riot '<bone>_SNAP' helpers (skinned, parented to the root) follow their base bone in game
        m = re.match(r'(?i)(.+)_snap$', b.name)
        if m and m.group(1).lower() in lower:
            parents[i] = lower[m.group(1).lower()]; print('  %-28s follows %s' % (b.name, m.group(1)))
    world = []
    for b in bones:
        M = arm.matrix_world @ (arm.pose.bones[b.name].matrix if anim else b.matrix_local)
        R = np.array(M.to_3x3().normalized()); t = np.array(M.translation) * INCH
        world.append(np.hstack([R, t[:, None]]))
    props = set()
    if drop_weapons: props = chains(arm, meshes, bones, names, index, parents, deps, fold_bones)
    V, N, UV, W, B, tris, tmat, mats = [], [], [], [], [], [], [], []
    for o in meshes:
        me = o.data
        ev = o.evaluated_get(deps).data if (fold_bones or anim) else me        # folded chains: the posed (armature-deformed) positions
        me.calc_loop_triangles()
        uvl = me.uv_layers.active.data if me.uv_layers.active else None
        cn = me.corner_normals if hasattr(me, 'corner_normals') else None
        Mw = o.matrix_world; R3 = Mw.to_3x3()
        gname = {g.index: g.name for g in o.vertex_groups}
        vw, dropv = [], []
        for v in me.vertices:
            if drop_bones or drop_orphans or weapons or props:
                gs = [(g.weight, gname.get(g.group, '')) for g in v.groups if g.weight > 0]
                t_ = sum(w for w, _ in gs) or 1.0
                dropv.append(sum(w for w, nm in gs if (drop_bones and drop_bones.fullmatch(nm)) or (drop_orphans and nm in orphans) or nm in weapons or nm in props) / t_)
            ws = sorted(((g.weight, index[gname[g.group]]) for g in v.groups if g.group in gname and gname[g.group] in index and g.weight > 0),
                        reverse=True)[:3]
            if not ws: ws = [(1.0, index.get(o.parent_bone) or 0)]
            tot = sum(w for w, _ in ws)
            vw.append((([w / tot for w, _ in ws] + [0, 0, 0])[:3], ([j for _, j in ws] + [0, 0, 0])[:3]))
        mbase = len(mats)
        if drop_weapons and me.materials:
            from collections import Counter
            use = Counter(lt.material_index for lt in me.loop_triangles)
            big = use.most_common(1)[0][0] if use else -1
            wmat = {m.name for k, m in enumerate(me.materials) if m and k != big and WEAPON.search(m.name)}
            if wmat: print('  weapon materials left out: %s' % ', '.join(sorted(wmat))); drop |= wmat
        mats += [m.name if m else 'default' for m in me.materials] or ['default']
        key = {}
        for lt in me.loop_triangles:
            if me.materials and lt.material_index < len(me.materials) and me.materials[lt.material_index] and me.materials[lt.material_index].name in drop: continue
            if dropv and any(dropv[vi] > 0.5 for vi in lt.vertices): continue
            tri = []
            for vi, li in zip(lt.vertices, lt.loops):
                uv = tuple(round(x, 5) for x in uvl[li].uv) if uvl else (0.0, 0.0)
                nv = Vector(cn[li].vector if cn else me.vertices[vi].normal)
                if nv.dot(lt.normal) < 0: nv = -nv          # Riot meshes carry inward normals; the converter flips triangles to match normals
                n = tuple(round(x, 3) for x in nv)
                k = (vi, uv, n)
                if k not in key:
                    key[k] = len(V)
                    V.append(np.array(Mw @ ev.vertices[vi].co) * INCH)
                    nn = np.array(R3 @ Vector(n)); N.append(nn / (np.linalg.norm(nn) or 1))
                    UV.append((uv[0], 1 - uv[1])); W.append(vw[vi][0]); B.append(vw[vi][1])
                tri.append(key[k])
            tris.append(tri); tmat.append(mbase + min(lt.material_index, len(me.materials) - 1 if me.materials else 0))
    import json, os
    tex, tdir = {}, os.path.dirname(os.path.abspath(out))
    for o in meshes:
        for m in o.data.materials:
            if not m or m.name in tex: continue
            got = {}
            for key, im in node_images(m).items():
                path = os.path.join(tdir, re.sub(r'[^A-Za-z0-9_]', '_', m.name).lower() + '_' + key + '.png')
                w, h = im.size
                px = np.array(im.pixels[:], np.float32).reshape(h, w, 4)[::-1]
                if key == 'normal' and gltf: px[..., 1] = 1 - px[..., 1]        # OpenGL -> Source's DirectX-style normal map
                tmp = bpy.data.images.new('x_' + key, w, h, alpha=True)     # Blender's Python has no PIL: save through bpy
                tmp.pixels[:] = px[::-1].ravel(); tmp.filepath_raw = path; tmp.file_format = 'PNG'; tmp.save()
                got[key] = os.path.basename(path)
            tex[m.name] = got
            print('  material %s: %s' % (m.name, ', '.join(got) or 'no textures'))
    np.savez_compressed(out, drop=np.array(','.join(sorted(drop)) + ('|' + drop_bones.pattern if drop_bones else '') + ('^' + fold_bones.pattern + fold_dir + ('%g' % fold_scale) if fold_bones else '') + ('~orphans' if drop_orphans else '') + ('~weapons' if drop_weapons else '') + ('~anim' if anim else '')), textures=np.array(json.dumps(tex)), names=np.array(names), parents=np.array(parents), world=np.array(world), V=np.array(V), N=np.array(N),
                        UV=np.array(UV), W=np.array(W), B=np.array(B, np.int32), tris=np.array(tris, np.int64), tri_mat=np.array(tmat),
                        materials=np.array(mats))
    print('wrote %s: %d bones, %d vertices, %d triangles, %d materials' % (out, len(names), len(V), len(tris), len(mats)))


main()
