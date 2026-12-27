"""First-person arms preview: a model's own hands and sleeves (cut by make_arms.py) in CS2's own first-person idle poses, seen from the player's eye.

usage: python fpview.py <content addon> <out dir> [--models a,b | --list file] [--jobs 10] [--upper 7] [--stock] [--force]
           <out dir>/<slug>_fp.png for each model (listmodels.py puts it under the pose strip); resumable; prints progress
           Models in stock_arms.txt get CS2's arms drawn instead (they keep those in the game too).
       --stock: draw the template's own gloves and sleeves instead (the check that poses, camera and bone matching are right)

The poses (rifle, pistol, knife) are read at run time from the installed game: viewmodel.vnmskel_c and the idle .vnmclip_c in
game/csgo/pak01 (KV3, decoded by create/s2/kv3bin.py); nothing from the game is stored in the repo. Camera: the viewmodel
skeleton's origin, looking along +X, viewmodel_fov 60 and offset 1,1,-1 (CS2's defaults).

What it can't tell: the weapon isn't drawn, and how the engine places a model with its own arm length is not known. Here the hand sits
where CS2's hand is and the arm keeps its own length behind it, with each bone turned as CS2 turns it. Not a substitute for the game.
"""
import os, re, sys, tempfile, time
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, '..'), os.path.join(HERE, '..', 's2')]
import dmx9, make_arms, vpk

CS2 = r'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive'
SKEL = 'animation/skeletons/characters/viewmodel.vnmskel_c'
CLIPS = (('rifle', 'animation/anims/viewmodel/rifle/rifle_ak/idle_ak.vnmclip_c'),
         ('pistol', 'animation/anims/viewmodel/pistol/pistol_glock18/idle_glock.vnmclip_c'),
         ('knife', 'animation/anims/viewmodel/knife/knife_default_t/idle_default_t.vnmclip_c'))
W, H, SS = 420, 170, 2                # a tile, and supersampling
SCREEN, CROP = (560, 315), (140, 145)  # the 16:9 screen a tile is cut from, and where (right of x, below y: the rest is empty)
FOV, OFFSET = 60.0, (1.0, -1.0, -1.0)  # horizontal at 4:3; offset forward, left, up
BG = (46, 50, 58)
NEAR = 1.0


def qmat(q): return make_arms.quat_mat(q / np.linalg.norm(q))


# ------------------------------------------------------------------ poses from the game
def quat48(d):
    """three uint16 -> quaternion: 15 bits each for the three smaller parts, the index of the largest in the top bits of the first two"""
    k = ((d[0] >> 14) & 2) | (d[1] >> 15)
    v = [(x & 0x7FFF) / 0x7FFF * np.sqrt(2) - np.sqrt(.5) for x in d]
    v.insert(k, np.sqrt(max(0.0, 1 - sum(x * x for x in v))))
    return np.array(v)


def load_poses():
    """[(name, {bone: (R, position)})] at frame 0, in the viewmodel's space (x forward, y left, z up, eye at the origin)"""
    import kv3bin
    base = os.path.join(CS2, 'game', 'csgo')
    want, raw = {SKEL} | {c for _, c in CLIPS}, {}
    for p, a, off, n, pre in vpk.entries(os.path.join(base, 'pak01_dir.vpk')):
        if p in want:
            with open(os.path.join(base, 'pak01_%03d.vpk' % a), 'rb') as f: f.seek(off); raw[p] = kv3bin.decode_resource(pre + f.read(n))
    missing = want - set(raw)
    if missing: sys.exit('not in pak01: %s' % sorted(missing))
    sk = raw[SKEL]
    out = []
    for name, path in CLIPS:
        c = raw[path]
        data = np.frombuffer(c['m_compressedPoseData'], '<u2')
        at = c['m_compressedPoseOffsets'][0]
        P = []
        for i, par in enumerate(sk['m_parentIndices']):
            t = c['m_trackCompressionSettings'][i]
            rng = [t['m_translationRange' + a] for a in 'XYZ']
            if t['m_bIsRotationStatic']: q = np.array(t['m_constantRotation'], float)
            else: q = quat48([int(x) for x in data[at:at + 3]]); at += 3
            pos = np.array([r['m_flRangeStart'] for r in rng])
            if not t['m_bIsTranslationStatic']:
                pos = pos + data[at:at + 3] / 65535.0 * np.array([r['m_flRangeLength'] for r in rng]); at += 3
            if not t['m_bIsScaleStatic']: at += 1
            R, T = qmat(q), pos
            if par >= 0: R, T = P[par][0] @ R, P[par][0] @ T + P[par][1]
            P.append((R, T))
        out.append((name, dict(zip(sk['m_boneIDs'], P))))
    return out


# ------------------------------------------------------------------ the model's joints in a pose
def joints(dm):
    """{joint: (R, position)} of the bind pose, and {joint: parent}"""
    B, par = {}, {}

    def walk(j, R, t, p):
        tr = j['transform']
        B[j.name] = (R @ qmat(np.array(tr['orientation'], float)), R @ np.array(tr['position']) + t); par[j.name] = p
        for c in j['children'] or []:
            if c.type == 'DmeJoint': walk(c, *B[j.name], j.name)

    for c in dm.root['skeleton']['children']:
        if c.type == 'DmeJoint': walk(c, np.eye(3), np.zeros(3), None)
    return B, par


def twist_of(R, ax):
    """angle (radians) of rotation R about unit axis ax (swing-twist)"""
    tr = np.trace(R); w = np.sqrt(max(0, 1 + tr)) / 2
    v = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
    if w < 1e-4: return 0.0
    return 2 * np.arctan2(float(v @ ax) / (4 * w), w)


def about(ax, a):
    K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K


def place(B, par, pose):
    """{joint: (A, b)}: skinned = A @ v + b. Rotations are CS2's; the hand sits on CS2's hand; everything else keeps the model's lengths."""
    S = {}
    for s in 'LR':
        n = lambda k: '%s_%s' % (k, s)
        A = {j: pose[j][0] @ B[j][0].T for j in pose if j in B}
        pos = {n('hand'): pose[n('hand')][1]}
        pos[n('arm_lower')] = pos[n('hand')] - A[n('arm_lower')] @ (B[n('hand')][1] - B[n('arm_lower')][1])
        pos[n('arm_upper')] = pos[n('arm_lower')] - A[n('arm_upper')] @ (B[n('arm_lower')][1] - B[n('arm_upper')][1])
        for j in (n('hand'), n('arm_lower'), n('arm_upper')): S[j] = (A[j], pos[j] - A[j] @ B[j][1])
        e, h = B[n('arm_lower')][1], B[n('hand')][1]
        ax = (h - e) / np.linalg.norm(h - e)
        roll = twist_of(A[n('arm_lower')].T @ A[n('hand')], ax)
        for j in B:                                        # parents come before children
            if j in S or par[j] not in S: continue
            p = par[j]
            if p == n('arm_lower') and 'twist' in j.lower():
                f = float(np.clip((B[j][1] - e) @ ax / np.linalg.norm(h - e), 0, 1))
                M = A[p] @ about(ax, roll * f)
            else: M = A[j] if j in A else S[p][0]
            at = S[p][0] @ B[j][1] + S[p][1]
            S[j] = (M, at - M @ B[j][1])
    return S


# ------------------------------------------------------------------ picture
_tex = {}


def material(addon, mtl):
    """(texture, alpha cut or None, both sides) of a faceSet's material; a flat grey when there is no picture"""
    key = mtl.replace('\\', '/').lower()
    key = key if key.startswith('materials/') else 'materials/' + key
    key = key if key.endswith('.vmat') else key + '.vmat'
    if key in _tex: return _tex[key]
    p, r = os.path.join(addon, *key.split('/')), (np.full((1, 1, 4), 150, np.uint8), None, False)
    if os.path.exists(p):
        txt = open(p, encoding='utf-8', errors='replace').read()
        m = re.search(r'"?TextureColor"?\s+"([^"]+)"', txt)
        tint = re.search(r'"?g_vColorTint"?\s+"\[([^\]]+)\]"', txt)
        im = None
        if m and m.group(1).startswith('['): im = Image.new('RGBA', (1, 1), tuple(int(255 * min(1, float(x))) for x in m.group(1).strip('[]').split()[:3]) + (255,))
        elif m and os.path.exists(os.path.join(addon, *m.group(1).split('/'))): im = Image.open(os.path.join(addon, *m.group(1).split('/'))).convert('RGBA')
        if im is not None:
            if max(im.size) > 1024: im.thumbnail((1024, 1024), Image.BOX)
            a = np.array(im)
            if tint: a[..., :3] = np.clip(a[..., :3] * np.array([float(x) for x in tint.group(1).split()[:3]]), 0, 255).astype(np.uint8)
            cut = 128 if re.search(r'F_ALPHA_TEST"?\s+"?1', txt) else None
            tr = re.search(r'"?TextureTranslucency"?\s+"([^"\[]+)"', txt)      # CS2 reads the cut-out from its own picture, not from the colour's alpha
            if cut and tr and os.path.exists(os.path.join(addon, *tr.group(1).split('/'))):
                a[..., 3] = np.array(Image.open(os.path.join(addon, *tr.group(1).split('/'))).convert('RGB').resize(im.size, Image.BOX))[..., 0]
                ref = re.search(r'g_flAlphaTestReference"?\s+"?([\d.]+)', txt)
                if ref: cut = 255 * float(ref.group(1))
            r = (a, cut, bool(re.search(r'F_RENDER_BACKFACES"?\s+"?1', txt)))
    _tex[key] = r
    return r


def meshes(path, addon, flat=None, part=0):
    """positions, normals, uv, [(joint, weight)...] arrays, faces per material of a cut DMX (the stock ones have a mesh per material: part)"""
    dm = dmx9.DMX.load(path)
    mesh = [e for e in dm.elements if e.type == 'DmeMesh'][part]
    vd = mesh['currentState']
    jc, n, jl = vd['jointCount'], len(vd['position$0']), [j.name for j in dm.root['skeleton']['jointList']]
    ids, w = np.array(vd['blendindices$0']).reshape(n, jc), np.array(vd['blendweights$0']).reshape(n, jc)
    pi = np.array(vd['position$0Indices'])
    at = lambda a: np.array(vd[a], float)[np.array(vd[a + 'Indices'])]
    P, N, UV = at('position$0'), at('normal$0'), at('texcoord$0')
    if vd.get('flipVCoordinates'): UV = UV * [1, -1] + [0, 1]      # unset: v counts from the top of the picture already
    fs = []
    for s in mesh['faceSets']:
        cur, tri = [], []
        for i in s['faces']:
            if i < 0: tri += [(cur[0], cur[k], cur[k + 1]) for k in range(1, len(cur) - 1)]; cur = []
            else: cur.append(i)
        fs.append((np.array(tri, int).reshape(-1, 3), flat or material(addon, s['material']['mtlName'])))
    return dm, P, N, UV, ids[pi], w[pi], jl, fs


def posed(parts, pose):
    """every part skinned into the pose: [(Q eye-space positions, Nw normals, UV, face sets)]"""
    out = []
    for dm, P, N, UV, ids, wt, jl, fs in parts:
        B, par = joints(dm)
        S = place(B, par, pose)
        A = np.array([S[j][0] if j in S else np.zeros((3, 3)) for j in jl]); b = np.array([S[j][1] if j in S else np.zeros(3) for j in jl])
        ok = np.array([j in S for j in jl])
        wt = wt * ok[ids]; wt = wt / np.maximum(wt.sum(1, keepdims=True), 1e-6)      # spine and clavicle aren't in the viewmodel
        M = np.einsum('vj,vjab->vab', wt, A[ids]); c = np.einsum('vj,vja->va', wt, b[ids])
        Q = np.einsum('vab,vb->va', M, P) + c + np.array(OFFSET)
        Nw = np.einsum('vab,vb->va', M, N); Nw /= np.maximum(np.linalg.norm(Nw, axis=1, keepdims=True), 1e-6)
        out.append((Q, Nw, UV, fs))
    return out


# ------------------------------------------------------------------ the same tile on the GPU (moderngl, as cs2view.py): the default
VS = """#version 330
in vec3 pos; in vec3 nrm; in vec2 uv; uniform float f, cx, cy, w, h, near; out vec3 vn; out vec2 vuv;
void main(){ float px = cx - pos.y/pos.x*f, py = cy - pos.z/pos.x*f;
  gl_Position = vec4((px/w*2.-1.)*pos.x, (1.-py/h*2.)*pos.x, pos.x - 2.*near, pos.x); vn = nrm; vuv = uv; }"""
FS = """#version 330
in vec3 vn; in vec2 vuv; uniform sampler2D tex; uniform vec3 L; uniform float cut; out vec4 o;
void main(){ vec4 c = texture(tex, vuv); if (cut >= 0. && c.a*255. < cut) discard; vec3 n = normalize(vn);
  float s = .42 + .58*clamp(dot(n, L), 0., 1.) + .12*clamp(-n.x, 0., 1.); if (!gl_FrontFacing) s *= .7; o = vec4(c.rgb*s, 1.); }"""


class GPU:
    def __init__(self):
        import moderngl
        self.mgl, self.ctx = moderngl, moderngl.create_standalone_context()
        self.prog = self.ctx.program(vertex_shader=VS, fragment_shader=FS)
        self.fbo = self.ctx.framebuffer(self.ctx.renderbuffer((W * SS, H * SS)), self.ctx.depth_renderbuffer((W * SS, H * SS)))
        self.tex = {}

    def texture(self, img):
        k = id(img)
        if k not in self.tex:
            a = img if img.shape[2] >= 4 else np.dstack([img, np.full(img.shape[:2], 255, img.dtype)])
            t = self.ctx.texture((a.shape[1], a.shape[0]), 4, np.ascontiguousarray(np.clip(a[..., :4], 0, 255)).astype(np.uint8).tobytes())
            t.repeat_x = t.repeat_y = True; t.filter = (self.mgl.NEAREST, self.mgl.NEAREST)   # as the CPU tile: nearest texel
            self.tex[k] = (t, img)
        return self.tex[k][0]

    def release_textures(self):
        for t, _ in self.tex.values(): t.release()
        self.tex.clear()

    def draw(self, pp):
        ctx, pr, mgl = self.ctx, self.prog, self.mgl
        w, h = W * SS, H * SS
        light = np.array([-.45, .35, .82]); light /= np.linalg.norm(light)
        self.fbo.use(); ctx.viewport = (0, 0, w, h); ctx.clear(*(np.array(BG) / 255.0), 1.0, depth=1.0)
        ctx.enable(mgl.DEPTH_TEST); ctx.front_face = FRONT
        pr['f'].value = (SCREEN[1] * SS / 2) / (np.tan(np.radians(FOV / 2)) * .75)
        pr['cx'].value = (SCREEN[0] / 2 - CROP[0]) * SS; pr['cy'].value = (SCREEN[1] / 2 - CROP[1]) * SS
        pr['w'].value, pr['h'].value, pr['near'].value, pr['L'].value = w, h, NEAR, tuple(light)
        for Q, Nw, UV, fs in pp:
            vb = ctx.buffer(np.hstack([Q, Nw, UV]).astype('f4').tobytes())
            for faces, (tex, cut, both) in fs:
                faces = np.asarray(faces, 'i4')
                if not len(faces): continue
                ib = ctx.buffer(faces.tobytes()); va = ctx.vertex_array(pr, [(vb, '3f 3f 2f', 'pos', 'nrm', 'uv')], ib)
                if both: ctx.disable(mgl.CULL_FACE)
                else: ctx.enable(mgl.CULL_FACE); ctx.cull_face = 'back'
                self.texture(tex).use(0); pr['tex'].value = 0; pr['cut'].value = -1.0 if cut is None else float(cut)
                va.render(mgl.TRIANGLES); va.release(); ib.release()
            vb.release()
        im = np.frombuffer(self.fbo.read(components=3), np.uint8).reshape(h, w, 3)[::-1]
        z = np.frombuffer(self.fbo.read(components=1, attachment=-1, dtype='f4'), 'f4').reshape(h, w)
        if ctx.error != 'GL_NO_ERROR': raise RuntimeError('OpenGL error while drawing')
        return Image.fromarray(im).resize((W, H), Image.LANCZOS), float((z < 1.0).mean())


FRONT = 'ccw'                      # outer sides, the same ones the CPU tile draws (signed screen area < 0 with y down). It was 'cw' from 19 to 26 Dec 2026: hands inside out


def draw(parts, pose):
    """one tile: on the GPU when there is one (the CPU path is the reference and the fallback)"""
    if _G.get('use_gpu', '--cpu' not in sys.argv):
        try:
            g = _G.get('gpu') or _G.setdefault('gpu', GPU())
            return g.draw(posed(parts, pose))
        except Exception as e:
            _G['use_gpu'] = False; print('GPU drawing failed, on the CPU from here:', repr(e)[:200], flush=True)
    return draw_cpu(parts, pose)


def draw_cpu(parts, pose):
    """one tile: every part skinned into the pose and drawn in perspective with a depth buffer"""
    w, h = W * SS, H * SS
    img, zb = np.full((h, w, 3), BG, np.float32), np.zeros((h, w))     # zb holds 1/depth
    f = (SCREEN[1] * SS / 2) / (np.tan(np.radians(FOV / 2)) * .75)
    cx, cy = (SCREEN[0] / 2 - CROP[0]) * SS, (SCREEN[1] / 2 - CROP[1]) * SS
    light = np.array([-.45, .35, .82]); light /= np.linalg.norm(light)
    for dm, P, N, UV, ids, wt, jl, fs in parts:
        B, par = joints(dm)
        S = place(B, par, pose)
        A = np.array([S[j][0] if j in S else np.zeros((3, 3)) for j in jl]); b = np.array([S[j][1] if j in S else np.zeros(3) for j in jl])
        ok = np.array([j in S for j in jl])
        wt = wt * ok[ids]; wt = wt / np.maximum(wt.sum(1, keepdims=True), 1e-6)      # spine and clavicle aren't in the viewmodel
        M = np.einsum('vj,vjab->vab', wt, A[ids]); c = np.einsum('vj,vja->va', wt, b[ids])
        Q = np.einsum('vab,vb->va', M, P) + c + np.array(OFFSET)
        Nw = np.einsum('vab,vb->va', M, N); Nw /= np.maximum(np.linalg.norm(Nw, axis=1, keepdims=True), 1e-6)
        x = Q[:, 0]; iz = 1 / np.maximum(x, 1e-3)
        sx, sy = cx - Q[:, 1] * iz * f, cy - Q[:, 2] * iz * f
        sh = .42 + .58 * np.clip(Nw @ light, 0, 1) + .12 * np.clip(-Nw[:, 0], 0, 1)
        for faces, (tex, cut, both) in fs:
            th, tw = tex.shape[:2]
            for t in faces:
                if x[t].min() < NEAR: continue
                X, Y = sx[t], sy[t]
                d = (Y[1] - Y[2]) * (X[0] - X[2]) + (X[2] - X[1]) * (Y[0] - Y[2])
                if abs(d) < 1e-9: continue
                if d > 0 and not both: continue                          # faces away
                x0, x1 = max(0, int(X.min())), min(w - 1, int(X.max()) + 1)
                y0, y1 = max(0, int(Y.min())), min(h - 1, int(Y.max()) + 1)
                if x1 < x0 or y1 < y0: continue
                gx, gy = np.arange(x0, x1 + 1) + .5, (np.arange(y0, y1 + 1) + .5)[:, None]
                a = ((Y[1] - Y[2]) * (gx - X[2]) + (X[2] - X[1]) * (gy - Y[2])) / d
                e = ((Y[2] - Y[0]) * (gx - X[2]) + (X[0] - X[2]) * (gy - Y[2])) / d
                g = 1 - a - e
                z = a * iz[t[0]] + e * iz[t[1]] + g * iz[t[2]]
                sub = zb[y0:y1 + 1, x0:x1 + 1]
                m = (a >= -1e-4) & (e >= -1e-4) & (g >= -1e-4) & (z > sub)
                if not m.any(): continue
                k = np.stack([a[m] * iz[t[0]], e[m] * iz[t[1]], g[m] * iz[t[2]]], 1) / z[m][:, None]   # perspective-correct
                uv = (k @ UV[t]) % 1.0
                col = tex[np.clip((uv[:, 1] * th).astype(int), 0, th - 1), np.clip((uv[:, 0] * tw).astype(int), 0, tw - 1)]
                s = k @ (sh[t] if d < 0 else sh[t] * .7)
                if cut is not None:
                    on = col[:, 3] >= cut
                    if not on.any(): continue
                    idx = np.argwhere(m); m = np.zeros_like(m); m[tuple(idx[on].T)] = True
                    col, s = col[on], s[on]
                sub[m] = z[m]
                img[y0:y1 + 1, x0:x1 + 1][m] = col[:, :3] * s[:, None]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).resize((W, H), Image.LANCZOS), float((zb > 0).mean())


def sheet(parts, poses, out):
    tiles = [(n, *draw(parts, p)) for n, p in poses]
    im = Image.new('RGB', (W * len(tiles) + 4 * (len(tiles) - 1), H), BG)
    for k, (n, t, _) in enumerate(tiles): im.paste(t, (k * (W + 4), 0))
    im.save(out + '.tmp', 'PNG'); os.replace(out + '.tmp', out)
    return [round(c, 3) for _, _, c in tiles]


# ------------------------------------------------------------------ run
_G = {}


def stock_list():
    p = os.path.join(HERE, 'stock_arms.txt')
    return {l.strip() for l in open(p, encoding='utf-8') if l.strip() and not l.startswith('#')} if os.path.exists(p) else set()


def stock_parts(addon):
    d = os.path.join(addon, *make_arms.MODELS.split('/'), 'shared')
    flat = lambda *c: (np.array([[c + (255,)]], np.uint8), None, False)
    return [meshes(os.path.join(d, f), addon, flat(*c), k) for f, c, k in (
        ('firstperson_arms.dmx', (95, 100, 90), 0), ('firstperson_arms.dmx', (205, 160, 130), 1),
        ('firstperson_sleeves.dmx', (205, 160, 130), 0), ('firstperson_sleeves.dmx', (90, 90, 120), 1))]


def init(poses): _G['poses'] = poses


def one(job):
    slug, addon, out, upper = job
    try:
        _tex.clear()
        if _G.get('gpu'): _G['gpu'].release_textures()
        if slug in stock_list(): return slug, sheet(stock_parts(addon), _G['poses'], os.path.join(out, slug + '_fp.png')), ''
        body = os.path.join(addon, *make_arms.MODELS.split('/'), slug, slug + '_body.dmx')
        with tempfile.TemporaryDirectory() as d:
            parts = []
            for hands in (True, False):
                p = os.path.join(d, 'h.dmx' if hands else 's.dmx')
                if not make_arms.cut(body, p, 'fp', hands, upper)[0]: return slug, None, 'no %s' % ('hands' if hands else 'forearm')
                parts.append(meshes(p, addon))
        return slug, sheet(parts, _G['poses'], os.path.join(out, slug + '_fp.png')), ''
    except Exception as e: return slug, None, repr(e)[:300]


def main():
    a = sys.argv[1:]
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    addon, out = a[0], a[1]
    os.makedirs(out, exist_ok=True)
    poses = load_poses()
    upper = float(opt('--upper', 7))
    if '--stock' in a:
        print('covered', sheet(stock_parts(addon), poses, os.path.join(out, 'stock_fp.png')))
        return
    ids = (opt('--models') or open(opt('--list')).read().replace('\n', ',')).split(',')
    ids = [i.strip() for i in ids if i.strip()]
    body = lambda s: os.path.join(addon, *make_arms.MODELS.split('/'), s, s + '_body.dmx')
    fresh = lambda s: os.path.exists(os.path.join(out, s + '_fp.png')) and os.path.getmtime(os.path.join(out, s + '_fp.png')) > os.path.getmtime(body(s))
    todo = [i for i in ids if '--force' in a or not (os.path.exists(body(i)) and fresh(i))]
    print('%d models, %d to draw' % (len(ids), len(todo)), flush=True)
    from concurrent.futures import ProcessPoolExecutor, as_completed
    t, bad = time.time(), 0
    with ProcessPoolExecutor(int(opt('--jobs', 10)), initializer=init, initargs=(poses,)) as ex:
        for n, f in enumerate(as_completed([ex.submit(one, (s, addon, out, upper)) for s in todo]), 1):
            slug, cov, why = f.result()
            if why: bad += 1; print('FAILED %s: %s' % (slug, why), flush=True)
            elif min(cov) < .02 or max(cov) > .75: print('LOOK %s: arms cover %s of the picture' % (slug, cov), flush=True)
            if n % 25 == 0 or n == len(todo): print('%d/%d  %.0fs, %d failed' % (n, len(todo), time.time() - t, bad), flush=True)
    sys.exit(1 if bad else 0)


if __name__ == '__main__': main()
