"""Offline viewer and measurements for compiled Garry's Mod player models (and their c_arms hands), drawn on the GPU (moderngl).

    python -I gmodview.py <what> [<what> ...] [--pose idle_all_01,run_all_01@0.3,idle_pistol+aim_pitch=40,...] [--fp] [--numbers] [--out DIR]

<what>: a slug (addons/<slug> under gmod_ports.json's "out"), an addon folder, a .mdl, a pack ("lol_pack" = its members), or stock_male / stock_female.
default: a third-person sheet per model, the model beside Valve's citizen in the same poses with the weapon in the hand  -> <out>/<slug>_third.png
--fp        the hands bonemerged on Valve's c_ view models, seen from the view model camera, with the citizen's below    -> <out>/<slug>_fp.png
--numbers   feet, hands on the gun, joints against the citizen, skin stretch, finger lengths                             -> <out>/<slug>.json and a table
--contact   every model given on one sheet (--columns 2; poses as sequence@cycle/view)
Options: --views three,side,back  --no-stock  --no-ik  --no-proportions  --vm-fov 54 --whole  --tile 420x560  --weapons c_pistol:idle01,c_smg1:reload@0.4
         --shade normals|clay|unlit|holes (red: the back of a face, not drawn in the game)  --smooth 80 (what-if: smooth normals)  --anims DIR (another models root for m_anm / f_anm)  --close hands|lefthand|shoulders|legs|face  --bind (rest pose)
Pose spec: sequence[@cycle][+poseparam=value...]; run and walk default to move_x=1 (forward).

How the poses are made: srcanim.py. The files read are the compiled .mdl/.vvd/.dx90.vtx/.vtf, not our sources. Missing Valve files are taken once from the
game's VPKs into gmod_ref ("ref_root" below). $jigglebones are drawn where they come to rest in the pose (--no-jiggle: as compiled). Not drawn: phong, cube maps, flexes.
"""
import argparse, json, os, pickle, sys, time
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import srcanim as sa
import vpk, vtf
from srcmdl import SrcModel

REF = 'F:/CS2Offload/gmod_ref'
GMOD = 'F:/SteamLibrary/steamapps/common/GarrysMod'
VPKS = ['garrysmod/garrysmod_dir.vpk', 'sourceengine/hl2_misc_dir.vpk', 'sourceengine/hl2_textures_dir.vpk', 'sourceengine/content_hl2_dir.vpk', 'garrysmod/fallbacks_dir.vpk',
        'platform/platform_misc_dir.vpk', 'sourceengine/content_cstrike_dir.vpk']
BG = (72, 78, 88)
POSES = 'idle_all_01,walk_all@0.25,run_all_01@0.25,cwalk_all@0.25,cidle_smg1,idle_pistol,idle_revolver,idle_smg1,idle_ar2,idle_shotgun,idle_melee,idle_physgun'
WEAPONS = 'c_pistol:idle01,c_357:idle01,c_smg1:idle01,c_shotgun:idle01,c_irifle:idle01,c_crossbow:idle01,c_crowbar:idle01,c_grenade:idle01,c_physcannon:idle,c_pistol:reload@0.4,c_smg1:reload@0.45,c_crowbar:misscenter1@0.12'
HOLD = [('pistol', 'w_pistol'), ('revolver', 'w_357'), ('smg1', 'w_smg1'), ('ar2', 'w_irifle'), ('shotgun', 'w_shotgun'), ('crossbow', 'w_crossbow'), ('rpg', 'w_rocket_launcher'),
        ('physgun', 'w_physics'), ('melee', 'w_crowbar'), ('grenade', 'w_grenade'), ('dual', None), ('camera', None)]
B = 'valvebiped.bip01_'


def smooth_normals(V, tris, crease=80.0, tol=0.02):
    """normals the way a game export has them: corner-angle weighted over the faces that meet at a place (seams of UV and material included), except faces turned
    more than `crease` degrees away (hard edges, the inside of two-sided cloth). -> (len(tris), 3, 3) one normal per triangle corner"""
    inv = np.unique(np.round(V / tol).astype(np.int64), axis=0, return_inverse=True)[1].ravel(); P = V[tris]
    fn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); fn = fn / np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12); ang = np.zeros((len(tris), 3))
    for k in range(3):
        a, b = P[:, (k + 1) % 3] - P[:, k], P[:, (k + 2) % 3] - P[:, k]
        ang[:, k] = np.arccos(np.clip((a * b).sum(1) / np.maximum(np.linalg.norm(a, axis=1) * np.linalg.norm(b, axis=1), 1e-12), -1, 1))
    at = inv[tris].ravel(); face = np.repeat(np.arange(len(tris)), 3); w = ang.ravel(); o = np.argsort(at, kind='stable'); st = np.r_[0, np.flatnonzero(np.diff(at[o])) + 1, len(o)]
    out = np.zeros((len(o), 3)); c = np.cos(np.radians(crease))
    for i, j in zip(st[:-1], st[1:]):
        q = o[i:j]; F = fn[face[q]]; out[q] = ((F @ F.T > c) * w[q][None]) @ F
    n = np.linalg.norm(out, axis=1, keepdims=True); out = np.where(n > 1e-9, out / np.maximum(n, 1e-9), fn[face])
    return out.reshape(-1, 3, 3)


# ---------------------------------------------------------------- files
class Assets:
    """Valve's files: gmod_ref first, else out of the game's VPKs into it"""
    def __init__(self, ref=REF, gmod=GMOD):
        self.ref, self.gmod, self.idx = ref, gmod, None

    def _index(self):
        c = os.path.join(self.ref, '_vpk_index.pkl')
        src = [os.path.join(self.gmod, v) for v in VPKS if os.path.exists(os.path.join(self.gmod, v))]
        key = [(v, os.path.getmtime(v)) for v in src]
        if os.path.exists(c):
            with open(c, 'rb') as f: k, idx = pickle.load(f)
            if k == key: return idx
        idx = {}
        for v in src:
            for p, arc, off, ln, pre in vpk.entries(v):
                if p.startswith(('models/', 'materials/')): idx.setdefault(p, (v, arc, off, ln, pre))
        with open(c + '.tmp%d' % os.getpid(), 'wb') as f: pickle.dump((key, idx), f)
        os.replace(c + '.tmp%d' % os.getpid(), c)
        return idx

    def get(self, rel):
        rel = rel.replace('\\', '/').lower(); rel = '/'.join(x for x in rel.split('/') if x)
        p = os.path.join(self.ref, *rel.split('/'))
        if os.path.exists(p): return p
        if self.idx is None: self.idx = self._index()
        e = self.idx.get(rel)
        if e is None: return None
        v, arc, off, ln, pre = e; src = v if arc == 0x7FFF else '%s_%03d.vpk' % (v[:-8], arc)
        with open(src, 'rb') as f: f.seek(off); data = pre + f.read(ln)
        os.makedirs(os.path.dirname(p), exist_ok=True); tmp = p + '.tmp%d' % os.getpid()
        with open(tmp, 'wb') as f: f.write(data)
        os.replace(tmp, p)
        return p

    def model(self, rel):
        """path of a stock .mdl with its .vvd, .vtx, .ani, .phy beside it"""
        p = self.get(rel)
        if p:
            for e in ('.vvd', '.dx90.vtx', '.ani', '.phy'): self.get(rel[:-4] + e)
        return p


ASSETS = Assets()
SMOOTH = 0.0


def find(rel, roots):
    rel = rel.replace('\\', '/').lstrip('/')
    for r in roots:
        p = os.path.join(r, rel)
        if os.path.exists(p): return p
    return ASSETS.get(rel)


class Model:
    """a compiled model: mesh, materials, animation"""
    def __init__(self, path, roots=(), mesh=True, need_anims=True):
        self.path = path; self.roots = list(roots) + [REF]
        for inc in sa.open_anim(path).includes:
            if need_anims: ASSETS.model(inc)
        self.a = sa.AnimModel(path, self.roots)
        self.m = m = SrcModel(path)
        self.V, self.N, self.UV, self.W, self.B = m.V, m.N, m.UV, m.W, m.B
        self.groups = []
        for me in m.default_meshes(None):
            if len(me['tris']): self.groups.append((me['tris'], m.textures[m.skins[0][me['material']]]))
        self.mats = {t: self._material(t) for _, t in self.groups}
        if SMOOTH and m.data and not os.path.abspath(path).lower().startswith(os.path.abspath(REF).lower()): self._smooth()

    def _smooth(self):
        """what-if (--smooth): the same mesh with smooth normals, one vertex per triangle corner"""
        T = np.vstack([t for t, _ in self.groups]); N = smooth_normals(self.V, T, SMOOTH); f = T.ravel(); g = []; n = 0
        for t, x in self.groups: g.append((np.arange(n, n + 3 * len(t)).reshape(-1, 3), x)); n += 3 * len(t)
        self.V, self.UV, self.W, self.B, self.N, self.groups = self.V[f], self.UV[f], self.W[f], self.B[f], N.reshape(-1, 3), g

    def _material(self, name):
        out = {'name': name, 'shader': None, 'img': np.full((4, 4, 4), (255, 0, 255, 255), np.uint8), 'bump': None, 'cut': -1.0, 'nocull': False, 'params': {}, 'half': False, 'blend': False}
        p = next((q for c in self.m.cdtextures + [''] for q in [find('materials/' + c.rstrip('/') + ('/' if c else '') + name + '.vmt', self.roots)] if q), None)
        if p is None: out['missing'] = 'no vmt'; return out
        sh, k = vtf.load_vmt(p, self.roots + [REF + '/']); out['shader'], out['params'] = sh, k
        base = k.get('$basetexture') or k.get('$iris')
        t = find('materials/' + base.removesuffix('.vtf') + '.vtf', self.roots) if base else None
        if t is None: out['missing'] = 'no texture %s' % base; return out
        try: out['img'] = vtf.load_vtf(t)
        except Exception as e: out['missing'] = repr(e); return out
        b = k.get('$bumpmap') or k.get('$normalmap'); b = find('materials/' + b.removesuffix('.vtf') + '.vtf', self.roots) if b else None
        if b:
            try: out['bump'] = vtf.load_vtf(b)
            except Exception: pass
        on = lambda x: k.get(x, '0').strip() not in ('0', '')
        if on('$alphatest'): out['cut'] = float(k.get('$alphatestreference', '0.7') or 0.7)
        out['blend'] = on('$translucent'); out['nocull'] = on('$nocull'); out['half'] = on('$halflambert')
        return out

    def skin(self, M):
        S = self.a.skin(M); T = np.einsum('nk,nkij->nij', self.W, S[self.B])
        P = np.einsum('nij,nj->ni', T[:, :, :3], self.V) + T[:, :, 3]
        Nn = np.einsum('nij,nj->ni', T[:, :, :3], self.N)
        return P, Nn / np.maximum(np.linalg.norm(Nn, axis=1, keepdims=True), 1e-9)

    def bone(self, n): return self.a.low.get(n.lower() if n.lower().startswith('valvebiped') else B + n.lower(), -1)

    def draw_item(self, M):
        P, Nn = self.skin(M); return (P, Nn, self.UV, [(t, self.mats[x]) for t, x in self.groups])


# ---------------------------------------------------------------- GPU
VS = """#version 330
in vec3 pos; in vec3 nrm; in vec2 uv; uniform mat4 VP; out vec3 wp; out vec3 vn; out vec2 vuv;
void main(){ gl_Position = VP*vec4(pos, 1.); wp = pos; vn = nrm; vuv = uv; }"""
FS = """#version 330
in vec3 wp; in vec3 vn; in vec2 vuv; uniform sampler2D tex; uniform sampler2D bump; uniform int hasbump, half_, mode; uniform float cut; uniform vec3 key, fill; out vec4 o;
void main(){ vec4 c = texture(tex, vuv); if (cut >= 0. && c.a < cut) discard;
  vec3 n = normalize(vn);
  if (hasbump == 1) { vec3 p1 = dFdx(wp), p2 = dFdy(wp); vec2 u1 = dFdx(vuv), u2 = dFdy(vuv);
    vec3 a = cross(p2, n), b = cross(n, p1); vec3 T = a*u1.x + b*u2.x, Bt = a*u1.y + b*u2.y; float m = max(dot(T,T), dot(Bt,Bt));
    if (m > 1e-20) { float s = inversesqrt(m); vec3 q = texture(bump, vuv).xyz*2. - 1.; n = normalize(T*s*q.x + Bt*s*q.y + n*q.z); } }
  vec3 alb = pow(c.rgb, vec3(2.2));
  if (mode == 1) { o = vec4(n*.5 + .5, 1.); return; }
  if (mode == 2) alb = vec3(.45);
  if (mode == 4) { o = gl_FrontFacing ? vec4(0., 1., 0., 1.) : vec4(1., 0., 0., 1.); return; }
  if (mode == 3) { o = vec4(c.rgb, 1.); return; }
  float k = dot(n, key), f = dot(n, fill); k = half_ == 1 ? pow(k*.5 + .5, 2.) : max(k, 0.); f = half_ == 1 ? pow(f*.5 + .5, 2.) : max(f, 0.);
  vec3 amb = mix(vec3(.16, .15, .14), vec3(.30, .32, .36), n.z*.5 + .5);
  vec3 l = amb + vec3(.95, .92, .86)*k + vec3(.16, .18, .22)*f;
  o = vec4(pow(min(alb*l, 1.), vec3(1./2.2)), 1.); }"""


class GPU:
    """one context for every picture size (textures belong to their context)"""
    def __init__(self):
        import moderngl
        self.mgl = moderngl; self.ctx = c = moderngl.create_standalone_context(); self.samples = min(8, c.max_samples)
        self.fb = {}; self.pr = c.program(vertex_shader=VS, fragment_shader=FS); self.tex = {}

    def size(self, w, h):
        c = self.ctx; self.w, self.h = w, h
        if (w, h) not in self.fb:
            self.fb[w, h] = (c.framebuffer(c.renderbuffer((w, h), 4, samples=self.samples), c.depth_renderbuffer((w, h), samples=self.samples)), c.framebuffer(c.renderbuffer((w, h), 4)))
        self.ms, self.out = self.fb[w, h]; return self

    def texture(self, img):
        k = id(img)
        if k not in self.tex:
            t = self.ctx.texture((img.shape[1], img.shape[0]), 4, np.ascontiguousarray(img[..., :4]).tobytes()); t.repeat_x = t.repeat_y = True
            t.build_mipmaps(); t.filter = (self.mgl.LINEAR_MIPMAP_LINEAR, self.mgl.LINEAR); t.anisotropy = 8.0; self.tex[k] = (t, img)
        return self.tex[k][0]

    def draw(self, items, VP, key, fill, mode=0):
        """items [(P, N, UV, [(tris, material)])] -> picture"""
        c, pr = self.ctx, self.pr
        self.ms.use(); c.viewport = (0, 0, self.w, self.h); c.clear(*(np.array(BG) / 255.), 1.0, depth=1.0); c.enable(self.mgl.DEPTH_TEST); c.front_face = 'ccw'
        pr['VP'].write(np.asarray(VP, 'f4').T.tobytes())
        for n, v in (('key', key), ('fill', fill)): pr[n].value = tuple(np.asarray(v, float) / np.linalg.norm(v))
        pr['tex'].value = 0; pr['bump'].value = 1; pr['mode'].value = mode
        for P, N, UV, gs in items:
            vb = c.buffer(np.hstack([P, N, UV]).astype('f4').tobytes())
            for tris, m in gs:
                ib = c.buffer(np.asarray(tris, 'i4').tobytes()); va = c.vertex_array(pr, [(vb, '3f 3f 2f', 'pos', 'nrm', 'uv')], ib)
                if m['nocull'] or mode == 4: c.disable(self.mgl.CULL_FACE)
                else: c.enable(self.mgl.CULL_FACE); c.cull_face = 'back'
                self.texture(m['img']).use(0); pr['hasbump'].value = int(m['bump'] is not None); pr['half_'].value = int(m['half']); pr['cut'].value = m['cut']
                if m['bump'] is not None: self.texture(m['bump']).use(1)
                va.render(self.mgl.TRIANGLES); va.release(); ib.release()
            vb.release()
        c.copy_framebuffer(self.out, self.ms)
        im = np.frombuffer(self.out.read(components=3), np.uint8).reshape(self.h, self.w, 3)[::-1]
        e = c.error
        if e != 'GL_NO_ERROR': raise RuntimeError('OpenGL: %s' % e)
        return Image.fromarray(im)


_GPU = []


def gpu(w, h):
    if not _GPU: _GPU.append(GPU())
    return _GPU[0].size(w, h)


def ortho(yaw, centre, tall, w, h, pitch=0.0):
    """looking along the direction from `yaw` degrees (0 = from the front, +X) at the centre"""
    a, b = np.radians(yaw), np.radians(pitch); f = -np.array([np.cos(a) * np.cos(b), np.sin(a) * np.cos(b), np.sin(b)]); r = np.cross(f, [0, 0, 1.]); r /= np.linalg.norm(r); u = np.cross(r, f)
    s = 2 / tall; M = np.eye(4); M[0, :3] = r * s * h / w; M[1, :3] = u * s; M[2, :3] = f / 400; M[:3, 3] = -M[:3, :3] @ centre
    return M


def eye(fov43, w, h, near=1.0, far=400.0):
    """the view model camera: eye at the origin, +X ahead, +Z up; fov as the game's, horizontal at 4:3 (wider pictures see more)"""
    t = np.tan(np.radians(fov43) / 2); sy = 1 / (t * 3 / 4); sx = sy * h / w; M = np.zeros((4, 4))
    M[0, 1] = -sx; M[1, 2] = sy; M[2, 0] = (far + near) / (far - near); M[2, 3] = -2 * far * near / (far - near); M[3, 0] = 1
    return M


# ---------------------------------------------------------------- models by name
def config(): return json.load(open(os.path.join(HERE, 'gmod_ports.json'), encoding='utf-8'))


def resolve(what, cfg):
    """-> [(name, body mdl or None, hands mdl or None, [material roots])]"""
    for p in cfg.get('packs', []):
        if what == p['slug']: return [x for s in p['members'] for x in resolve(s, cfg)]
    if what in ('stock_male', 'stock_female'):
        m = what == 'stock_male'
        return [(what, ASSETS.model('models/player/group01/%s.mdl' % ('male_08' if m else 'female_01')), ASSETS.model('models/weapons/c_arms_citizen.mdl'), [REF])]
    if what.lower().endswith('.mdl'):
        w = os.path.abspath(what).replace('\\', '/'); root = w[:w.lower().index('/models/')]; hands = 'c_arms' in os.path.basename(w)
        return [(os.path.basename(w)[:-4], None if hands else w, w if hands else None, [root])]
    d = what if os.path.isdir(what) else os.path.join(cfg['out'], 'addons', what)
    if not os.path.isdir(d): raise SystemExit('no model, addon or slug: %s' % what)
    body, hands = [], []
    for r, _, fs in os.walk(os.path.join(d, 'models')):
        for f in fs:
            if f.endswith('.mdl'): (hands if 'c_arms' in f or f.startswith('v_') else body).append(os.path.join(r, f).replace('\\', '/'))
    if len(body) > 1:              # a pack folder: one entry per model
        return [(os.path.basename(b)[:-4], b, next((h for h in hands if os.path.basename(b)[:-4] in h), None), [d]) for b in sorted(body)]
    return [(os.path.basename(os.path.normpath(d)), body[0] if body else None, hands[0] if hands else None, [d])]


def stock_for(M): return resolve('stock_female' if any('f_anm' in i for i in M.a.f.includes) else 'stock_male', {})[0]


def parse_pose(s):
    nm, *kv = s.split('+'); nm, _, c = nm.partition('@'); p = {}
    if any(k in nm for k in ('run', 'walk')): p['move_x'] = 1.0
    for x in kv: k, v = x.split('='); p[k] = float(v)
    return nm, float(c or 0), p


_WEAP = {}


def weapon_for(pose):
    nm = pose.split('_')[-1] if not pose.startswith('menu') else ''
    w = next((v for k, v in HOLD if nm.startswith(k)), None)
    if not w: return None
    if w not in _WEAP:
        p = ASSETS.model('models/weapons/%s.mdl' % w); _WEAP[w] = Model(p, [REF]) if p else None
    return _WEAP[w]


def merge(child, M_parent, parent_names, root_bone=None):
    """child posed on the parent's bones by name (EF_BONEMERGE)"""
    mg = {i: M_parent[parent_names[n.lower()]] for i, n in enumerate(child.a.names) if n.lower() in parent_names}
    seq = next(iter(child.a.seqs), None)
    P, Q = child.a.pose(seq, 0.0, autoplay=False) if seq else (child.a.f.pos, child.a.f.quat)
    return child.a.world(P, Q, mg), mg


def hang(M, W, secs=2.5):
    """what hangs on the model where it comes to rest in this pose (gmodjiggle's copy of the engine's step, standing still)"""
    from gmodjiggle import Jiggle
    J = Jiggle(M.a, M.path)
    if J.on:
        W = np.array(W)
        for _ in range(int(secs * 66)): J.step(W, 1 / 66.)
    return W


def label(im, txt, xy=(6, 4), col=(240, 240, 240)):
    d = ImageDraw.Draw(im); d.text((xy[0] + 1, xy[1] + 1), txt, fill=(0, 0, 0)); d.text(xy, txt, fill=col); return im


# ---------------------------------------------------------------- third person
VIEWS = {'top': 60, 'front': 0, 'three': 35, 'side': 90, 'back': 180, 'threeback': 215, 'left': 90, 'right': -90}
CLOSE = {'hands': 20., 'lefthand': 20., 'shoulders': 34., 'legs': 48., 'face': 18.}


def aim(X, W, close):
    """-> centre, height of the picture"""
    if not close: c = np.array([0, 0, 36.]); c[:2] = W[X.bone('pelvis')][:2, 3]; return c, 84.
    q = {'hands': ('r_hand', 'r_finger2'), 'lefthand': ('l_hand', 'l_finger2'), 'shoulders': ('l_upperarm', 'r_upperarm'), 'legs': ('l_calf', 'r_calf'), 'face': ('head1',)}[close]
    return np.mean([W[X.bone(b)][:, 3] for b in q], 0) + (np.array([0, 0, 3.]) if close == 'face' else 0), CLOSE[close]


def third(name, M, S, poses, args):
    tw, th = args.tile; vs = args.views.split(','); mode = {'normals': 1, 'clay': 2, 'unlit': 3, 'holes': 4}.get(args.shade, 0); rows = []
    cols = [(M, v) for v in vs] + ([(S, v) for v in vs[:2]] if S else [])
    G = gpu(tw * 2, th * 2)
    for ps in poses:
        nm, cyc, prm = parse_pose(ps); w = weapon_for(nm); done = {}; row = Image.new('RGB', (tw * len(cols), th), BG)
        for k, (X, v) in enumerate(cols):
            if id(X) not in done:
                if nm == 'bind': W = X.a.bind
                else: P, Q = X.a.pose(nm, cyc, prm, ik=not args.no_ik, autoplay=not args.no_proportions); W = X.a.world(P, Q); W = hang(X, W) if X is M and not args.no_jiggle else W
                it = [X.draw_item(W)]
                if w and nm != 'bind': it.append(w.draw_item(merge(w, W, X.a.low)[0]))
                done[id(X)] = (it, W)
            it, W = done[id(X)]; yaw = VIEWS[v] - (90 if nm == 'bind' else 0); c, tall = aim(X, W, args.close)
            VP = ortho(yaw, c, tall, tw, th, 6 if v != 'front' else 0)
            f = VP[:3, :3]; r = f[0] / np.linalg.norm(f[0]); d = -f[2] / np.linalg.norm(f[2])
            im = G.draw(it, VP, d * .5 + np.array([0, 0, .75]) - r * .55, d * .3 + r * .8, mode).resize((tw, th), Image.LANCZOS)
            y = th / 2 - (VP @ np.array([c[0], c[1], 0, 1.]))[1] * th / 2
            dr = ImageDraw.Draw(im); dr.line([(0, y), (tw, y)], fill=(150, 170, 120))
            label(im, ('%s  %s' % (name if X is M else 'stock citizen', nm + ('@%.2f' % cyc if cyc else '') + ''.join(' %s=%g' % x for x in prm.items() if x[0] != 'move_x'))) if k in (0, len(vs)) else v)
            row.paste(im, (k * tw, 0))
        rows.append(row)
    # two poses per line when the sheet would be very tall
    n = 2 if len(rows) > 5 and len(cols) <= 5 else 1; H = -(-len(rows) // n); sheet = Image.new('RGB', (rows[0].size[0] * n + (n - 1) * 6, H * th), (20, 20, 20))
    for i, r in enumerate(rows): sheet.paste(r, ((i % n) * (r.size[0] + 6), (i // n) * th))
    p = os.path.join(args.out, '%s_%s%s%s.png' % (name, 'third' if not args.close else args.close, '_' + args.shade if args.shade else '', args.tag)); sheet.save(p); return p


def contact(todo, poses, stock, args):
    """one line of small pictures per model (pose/view), for a whole pack on one sheet"""
    tw, th = args.tile; mode = {'normals': 1, 'clay': 2, 'unlit': 3, 'holes': 4}.get(args.shade, 0); lines = []
    for name, body, hands, roots in todo:
        if not body: continue
        M = Model(body, roots); line = Image.new('RGB', (tw * len(poses), th), BG); G = gpu(tw * 2, th * 2)
        for k, ps in enumerate(poses):
            ps, _, v = ps.partition('/'); nm, cyc, prm = parse_pose(ps); w = weapon_for(nm); P, Q = M.a.pose(nm, cyc, prm, ik=not args.no_ik, autoplay=not args.no_proportions); W = M.a.world(P, Q); W = W if args.no_jiggle else hang(M, W)
            it = [M.draw_item(W)] + ([w.draw_item(merge(w, W, M.a.low)[0])] if w else []); c, tall = aim(M, W, args.close); c = c + (0 if args.close else np.array([0, 0, 4.])); VP = ortho(VIEWS[v or 'three'], c, tall + (0 if args.close else 6), tw, th, 5)
            r = VP[0, :3] / np.linalg.norm(VP[0, :3]); d = -VP[2, :3] / np.linalg.norm(VP[2, :3])
            im = G.draw(it, VP, d * .5 + np.array([0, 0, .75]) - r * .55, d * .3 + r * .8, mode).resize((tw, th), Image.LANCZOS); line.paste(label(im, name if not k else ps), (k * tw, 0))
        lines.append(line); print('  ', name, flush=True)
    n = args.columns; R = -(-len(lines) // n); s = Image.new('RGB', (n * (lines[0].size[0] + 6), R * (th + 2)), (20, 20, 20))
    for i, l in enumerate(lines): s.paste(l, ((i % n) * (l.size[0] + 6), (i // n) * (th + 2)))
    p = os.path.join(args.out, 'contact%s%s.png' % ('_' + args.close if args.close else '', args.tag)); s.save(p); print(p)


# ---------------------------------------------------------------- first person
def view_model(spec):
    nm, _, rest = spec.partition(':'); seq, _, c = (rest or 'idle01').partition('@')
    if nm not in _WEAP: p = ASSETS.model('models/weapons/%s.mdl' % nm); _WEAP[nm] = Model(p, [REF]) if p else None
    v = _WEAP[nm]
    if v is None: raise KeyError(nm)
    if seq.lower() not in v.a.seqs: seq = next((s for s in v.a.seqs if 'idle' in s), next(iter(v.a.seqs)))
    P, Q = v.a.pose(seq, float(c or 0)); return v, v.a.world(P, Q), '%s %s%s' % (nm, seq, '@' + c if c else '')


def first(name, H, S, specs, args):
    w, h = 960, 540; box = (int(w * .28), int(h * .36), w, h) if not args.whole else (0, 0, w, h); G = gpu(w * 2, h * 2); mode = {'normals': 1, 'clay': 2, 'unlit': 3, 'holes': 4}.get(args.shade, 0); tiles = []; VP = eye(args.vm_fov, w, h)
    for sp in specs:
        try: v, W, lab = view_model(sp)
        except KeyError as e: print('   no view model', e); continue
        pair = []
        for X, n in ((H, name), (S, 'c_arms_citizen')):
            if X is None: continue
            A, mg = merge(X, W, v.a.low)
            im = G.draw([v.draw_item(W), X.draw_item(A)], VP, np.array([-.5, .45, .75]), np.array([-.4, -.8, .1]), mode).resize((w, h), Image.LANCZOS).crop(box)
            pair.append(label(im, '%s  %s' % (n, lab)))
        t = Image.new('RGB', (box[2] - box[0], (box[3] - box[1]) * len(pair)))
        for i, im in enumerate(pair): t.paste(im, (0, i * im.size[1]))
        tiles.append(t)
    n = 4; R = -(-len(tiles) // n); w, th = tiles[0].size; sheet = Image.new('RGB', (n * (w + 4), R * (th + 8)), (20, 20, 20))
    for i, t in enumerate(tiles): sheet.paste(t, ((i % n) * (w + 4), (i // n) * (th + 8)))
    p = os.path.join(args.out, '%s_fp%s%s.png' % (name, '_' + args.shade if args.shade else '', args.tag)); sheet.save(p); return p


# ---------------------------------------------------------------- numbers
JOINT = {'shoulder': ('%s_upperarm', '%s_forearm'), 'elbow': ('%s_forearm', '%s_hand'), 'wrist': ('%s_hand', '%s_forearm'), 'hip': ('%s_thigh', '%s_calf'), 'knee': ('%s_calf', '%s_foot'), 'neck': ('neck1', 'head1')}
REACH = {'shoulder': .45, 'elbow': .35, 'wrist': .28, 'hip': .35, 'knee': .3, 'neck': 1.3}
NUM_POSES = ['idle_all_01', 'walk_all', 'run_all_01', 'cwalk_all', 'idle_pistol', 'idle_revolver', 'idle_smg1', 'idle_ar2', 'idle_shotgun', 'idle_melee', 'cidle_smg1']


class Meter:
    def __init__(self, M):
        self.M = M; a = M.a; self.tri = np.vstack([t for t, _ in M.groups]); e = np.vstack([self.tri[:, [0, 1]], self.tri[:, [1, 2]], self.tri[:, [2, 0]]]); e = np.unique(np.sort(e, 1), axis=0)
        L = np.linalg.norm(M.V[e[:, 0]] - M.V[e[:, 1]], axis=1); k = L > 0.2; self.e, self.L = e[k], L[k]
        mid = (M.V[self.e[:, 0]] + M.V[self.e[:, 1]]) / 2; J = lambda n: a.bind[M.bone(n)][:, 3]
        dom = np.take_along_axis(M.B, M.W.argmax(1)[:, None], 1)[:, 0]; self.dom = np.array([a.names[i].lower().replace(B, '') for i in range(a.n)], object)[dom]
        self.reg = {}
        for r, (j, k2) in JOINT.items():
            sel = np.zeros(len(self.e), bool)
            for s in ('l', 'r') if '%' in j else ('',):
                j1, j2 = (x % s if '%' in x else x for x in (j, k2)); d = np.linalg.norm(mid - J(j1), axis=1); near = d < REACH[r] * np.linalg.norm(J(j2) - J(j1))
                if r in ('shoulder', 'elbow', 'wrist', 'hip', 'knee'):          # skin that some limb bone carries, not a cape passing by
                    limb = {'shoulder': (j1, s + '_clavicle', 'spine4', 'spine2'), 'elbow': (j1, s + '_upperarm'), 'wrist': (j1, s + '_forearm'), 'hip': (j1, 'pelvis'), 'knee': (j1, s + '_thigh')}[r]
                    near &= np.isin(self.dom[self.e[:, 0]], limb) | np.isin(self.dom[self.e[:, 0]], [s + '_ulna', s + '_wrist', s + '_elbow', s + '_bicep', s + '_shoulder'])
                sel |= near
            self.reg[r] = np.where(sel)[0]
        self.foot = {s: np.where(np.isin(self.dom, [s + '_foot', s + '_toe0']))[0] for s in 'lr'}

    def stretch(self, P):
        l = np.linalg.norm(P[self.e[:, 0]] - P[self.e[:, 1]], axis=1) / self.L
        return {r: (np.percentile(l[i], 98), np.percentile(l[i], 2)) for r, i in self.reg.items() if len(i) > 20}


_MET = {}


def meter(M):
    if id(M) not in _MET: _MET[id(M)] = Meter(M)
    return _MET[id(M)]


def rel(W, X, a, b): return (sa.inv34(W[X.bone(a)]) @ np.append(W[X.bone(b)][:, 3], 1))


def measure(name, M, H, SM, SH, args):
    ma, sb = meter(M), meter(SM); out = {'name': name, 'poses': {}}; L = lambda X, a, b: float(np.linalg.norm(X.a.bind[X.bone(a)][:, 3] - X.a.bind[X.bone(b)][:, 3]))
    seg = {'upperarm': ('l_upperarm', 'l_forearm'), 'forearm': ('l_forearm', 'l_hand'), 'thigh': ('l_thigh', 'l_calf'), 'calf': ('l_calf', 'l_foot'), 'shoulder_width': ('l_upperarm', 'r_upperarm'),
           'hip_width': ('l_thigh', 'r_thigh'), 'spine': ('pelvis', 'neck1'), 'palm': ('l_hand', 'l_finger2')}
    out['lengths'] = {k: (round(L(M, *v), 2), round(L(SM, *v), 2)) for k, v in seg.items()}
    # do the joints land on the model's own lengths in a playing pose?
    P, Q = M.a.pose('idle_all_01'); W = M.a.world(P, Q)
    k3 = [float(np.linalg.norm(rel(M.a.bind, M, 'r_hand', 'r_finger%d' % f) - rel(SM.a.bind, SM, 'r_hand', 'r_finger%d' % f))) for f in (1, 2, 3, 4) if M.bone('r_finger%d' % f) >= 0]
    out['knuckles_off_grip'] = round(max(k3), 2) if k3 else None      # the gun hangs on the hand bone: how far this hand's knuckles are from the citizen's in it
    out['length_error_posed'] = round(max(abs(float(np.linalg.norm(W[M.bone(a)][:, 3] - W[M.bone(b)][:, 3])) - L(M, a, b)) for k, (a, b) in seg.items() if k not in ('shoulder_width', 'spine', 'hip_width')), 3)
    out['ankle_height'] = [round(float(np.mean([X.a.bind[X.bone(b + '_foot')][2, 3] - X.V[mt.foot[b], 2].min() for b in 'lr'])), 2) for X, mt in ((M, ma), (SM, sb))]
    out['bones'] = M.a.n; out['bbox_bind'] = [round(float(x), 1) for x in np.concatenate([M.V.min(0), M.V.max(0)])]
    worst = {}
    for nm in NUM_POSES:
        loop = nm.startswith(('walk', 'run', 'cwalk')); r = {}; foot = {'m': [], 's': []}; ank = {'m': [], 's': []}; cs = np.linspace(0, 1, 13)[:-1] if loop else [0.0]
        for c in cs:
            Ws = []
            for k, X, mt in (('m', M, ma), ('s', SM, sb)):
                P, Q = X.a.pose(nm, c, {'move_x': 1.0} if loop else {}); W = X.a.world(P, Q); V = X.skin(W)[0]; Ws.append(W)
                foot[k].append([float(V[mt.foot[s], 2].min()) if len(mt.foot[s]) else np.nan for s in 'lr']); ank[k].append([W[X.bone(s + '_foot')][:, 3] for s in 'lr'])
                for g, (hi, lo) in mt.stretch(V).items():
                    w = worst.setdefault(g, {'m': [1, 1], 's': [1, 1]})[k]; w[0] = max(w[0], hi); w[1] = min(w[1], lo)
            if not loop:
                r['left_hand_off'] = round(float(np.linalg.norm(rel(Ws[0], M, 'r_hand', 'l_hand') - rel(Ws[1], SM, 'r_hand', 'l_hand'))), 2)
                r['joints_vs_stock'] = {j: round(float(np.linalg.norm(Ws[0][M.bone(j)][:, 3] - Ws[1][SM.bone(j)][:, 3])), 1) for j in ('pelvis', 'neck1', 'head1', 'r_hand', 'l_hand', 'r_foot', 'l_foot')}
        fm, fs = np.array(foot['m']), np.array(foot['s']); r['sole_low'] = round(float(np.nanmin(fm)), 2); r['sole_low_stock'] = round(float(np.nanmin(fs)), 2)
        if not loop: r['soles'] = [round(float(x), 2) for x in fm[0]]
        else:                                            # stance: the stock foot near its lowest; its backward speed is what the ground does
            am, as_ = np.array(ank['m']), np.array(ank['s']); num = []; full = float(np.ptp(as_[:, :, 0]))
            for s in (0, 1):
                n = len(cs); st = as_[:, s, 2] < as_[:, s, 2].min() + 1.2
                num += [np.linalg.norm((am[(i + 1) % n, s] - am[i, s] - as_[(i + 1) % n, s] + as_[i, s])[:2]) for i in range(n) if st[i] and st[(i + 1) % n]]
            r['slide_per_step'] = round(float(np.sum(num) / 2), 2); r['stride_stock'] = round(full, 1)
            r['stance_sole'] = [round(float(fm.min(1).max()), 2), round(float(fs.min(1).max()), 2)]
        out['poses'][nm] = r
    out['stretch'] = {g: {'model': [round(float(x), 2) for x in w['m']], 'stock': [round(float(x), 2) for x in w['s']]} for g, w in worst.items()}
    out['normals'] = normals_numbers(M); out['see_through'] = see_through(M)
    if H: out['hands'] = hands_numbers(H, SH, M)
    return out


def normals_numbers(M):
    """share of triangles shaded flat (all three normals = the face's), and how far normals at one place spread"""
    T = np.vstack([t for t, _ in M.groups]); P = M.V[T]; f = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); f /= np.maximum(np.linalg.norm(f, axis=1, keepdims=True), 1e-12)
    d = (M.N[T] * f[:, None]).sum(2); return {'flat_triangles': round(float((d > .999).all(1).mean()), 2), 'inward': round(float((d.sum(1) < 0).mean()), 3), 'vertices': int(len(np.unique(T)))}


def see_through(M):
    """share of the model's picture, over 8 directions standing, where the nearest face shows its back (a hole in the game unless $nocull)"""
    P, Q = M.a.pose('idle_all_01'); W = M.a.world(P, Q); it = [M.draw_item(W)]; G = gpu(400, 560); r = g = 0
    for y in range(0, 360, 45):
        a = np.asarray(G.draw(it, ortho(y, np.array([0, 0, 38.]), 88, 400, 560, 8), [0, 0, 1], [0, 0, 1], 4)).astype(int); r += int((a[..., 0] > 200).sum()); g += int((a[..., 1] > 200).sum())
    return round(r / max(1, r + g), 3)


def hands_numbers(H, S, M=None):
    """the c_arms model against Valve's: skeleton, finger tips past the last joint, stretch on the view models, how much of the picture it fills"""
    r = {}; bd = [(n, float(np.linalg.norm(H.a.bind[H.a.low[n.lower()]][:, 3] - S.a.bind[S.a.low[n.lower()]][:, 3]))) for n in S.a.names if n.lower() in H.a.low]
    r['skeleton_error'] = round(max(x for _, x in bd), 3); r['bones_missing'] = [n for n in S.a.names if n.lower() not in H.a.low]
    def tips(X):
        dom = np.take_along_axis(X.B, X.W.argmax(1)[:, None], 1)[:, 0]; o = {}
        for s in 'lr':
            for f in range(5):
                j, k = X.bone('%s_finger%d2' % (s, f)), X.bone('%s_finger%d1' % (s, f)); v = X.V[dom == j]
                if len(v) < 3: o['%s%d' % (s, f)] = None; continue
                J, K = X.a.bind[j][:, 3], X.a.bind[k][:, 3]; u = (J - K) / np.linalg.norm(J - K); q = v - J; al = q @ u
                o['%s%d' % (s, f)] = (round(float(al.max()), 2), round(float(np.percentile(np.linalg.norm(q - al[:, None] * u, axis=1), 90)), 2))
        return o
    tm, ts = tips(H), tips(S); r['tip_past_joint'] = {k: (tm[k], ts[k]) for k in tm}
    r['fingers_without_skin'] = [k for k in tm if tm[k] is None]
    if M is not None:                                     # the body's own finger lengths against the ones the view model forces
        fl = lambda X, f: float(sum(np.linalg.norm(X.a.bind[X.bone('l_finger%d%s' % (f, b))][:, 3] - X.a.bind[X.bone('l_finger%d%s' % (f, a))][:, 3]) for a, b in (('', '1'), ('1', '2'))))
        r['body_finger_vs_c_arms'] = {f: round(fl(M, f) / fl(S, f), 2) for f in range(5) if M.bone('l_finger%d2' % f) >= 0}
    e = {}; near = {}
    for X, k in ((H, 'model'), (S, 'stock')):
        t = np.vstack([a for a, _ in X.groups]); ed = np.unique(np.sort(np.vstack([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1), axis=0); L = np.linalg.norm(X.V[ed[:, 0]] - X.V[ed[:, 1]], axis=1); ed, L = ed[L > .05], L[L > .05]
        hi, lo, nm = 1, 1, 1e9
        for sp in ('c_pistol:idle01', 'c_smg1:idle01', 'c_shotgun:idle01', 'c_crowbar:idle01', 'c_pistol:reload@0.4'):
            v, W, _ = view_model(sp); A, _ = merge(X, W, v.a.low); P = X.skin(A)[0]; l = np.linalg.norm(P[ed[:, 0]] - P[ed[:, 1]], axis=1) / L
            hi = max(hi, np.percentile(l, 99.5)); lo = min(lo, np.percentile(l, .5))
        e[k] = [round(float(hi), 2), round(float(lo), 2)]
    r['stretch_on_view_models'] = e
    return r


def main():
    global SMOOTH
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('what', nargs='+'); ap.add_argument('--pose', default=None); ap.add_argument('--fp', action='store_true'); ap.add_argument('--numbers', action='store_true')
    ap.add_argument('--third', action='store_true', help='with --fp / --numbers: the third-person sheet as well'); ap.add_argument('--out'); ap.add_argument('--views', default='three,side,back')
    ap.add_argument('--no-stock', action='store_true'); ap.add_argument('--no-ik', action='store_true'); ap.add_argument('--no-proportions', action='store_true'); ap.add_argument('--vm-fov', type=float, default=54.0)
    ap.add_argument('--tile', default='300x420'); ap.add_argument('--weapons', default=WEAPONS); ap.add_argument('--shade', choices=['normals', 'clay', 'unlit', 'holes']); ap.add_argument('--close', choices=list(CLOSE))
    ap.add_argument('--whole', action='store_true', help='--fp: the whole 16:9 picture, not its lower right part'); ap.add_argument('--contact', action='store_true', help='all the models on one sheet; poses as sequence[@cycle]/view'); ap.add_argument('--columns', type=int, default=2); ap.add_argument('--smooth', type=float, nargs='?', const=80.0, default=0.0)
    ap.add_argument('--bind', action='store_true'); ap.add_argument('--no-jiggle', action='store_true', help='jiggle bones stay in the compiled rest pose'); ap.add_argument('--tag', default='')
    a = ap.parse_args(); SMOOTH = a.smooth; a.tile = tuple(int(x) for x in a.tile.split('x')); cfg = config(); a.out = a.out or os.path.join(cfg['out'], 'reports', 'view'); os.makedirs(a.out, exist_ok=True)
    todo = [x for w in a.what for x in resolve(w, cfg)]; stock = {}; all_ = []
    poses = (['bind'] if a.bind else []) + (a.pose or ('' if a.bind else POSES)).split(','); poses = [p for p in poses if p]
    if a.contact: return contact(todo, a.pose.split(',') if a.pose else 'idle_all_01,idle_all_01/back,run_all_01@0.25/side,idle_smg1,idle_revolver,cidle_ar2/side'.split(','), stock, a)
    for i, (name, body, hands, roots) in enumerate(todo):
        t = time.time(); M = Model(body, roots) if body and (a.third or a.numbers or not a.fp) else None; H = Model(hands, roots) if hands and (a.fp or a.numbers) else None; S = SH = None; msg = []
        if M:
            if M.a.missing: print('   ! missing', M.a.missing)
            for m in M.mats.values():
                if m.get('missing'): print('   ! material %s: %s' % (m['name'], m['missing']))
            s = stock_for(M); S = stock.get(s[0]) or stock.setdefault(s[0], Model(s[1], s[3]))
        if H: SH = stock.get('hands') or stock.setdefault('hands', Model(ASSETS.model('models/weapons/c_arms_citizen.mdl'), [REF]))
        if M and (a.third or not (a.fp or a.numbers)): msg.append(third(name, M, None if a.no_stock else S, poses, a))
        if H and a.fp: msg.append(first(name, H, None if a.no_stock else SH, a.weapons.split(','), a))
        if M and a.numbers:
            r = measure(name, M, H, S, SH, a); all_.append(r); p = os.path.join(a.out, name + a.tag + '.json'); json.dump(r, open(p, 'w'), indent=1); msg.append(p)
        print('[%d/%d] %s %.1f s: %s' % (i + 1, len(todo), name, time.time() - t, '  '.join(msg)), flush=True)
    if all_: table(all_)


def table(rs):
    """arm, leg, shoulders: length / the citizen's. head: distance of the head joint from the citizen's, idle. sole: lowest foot skin above the floor. slide: how far
    the feet move over the ground per step more than the citizen's. ankle: joint height over the sole, minus the citizen's. grip: right knuckles from the citizen's in
    the hand bone's frame. g: left hand off the citizen's place on the gun. stretch: skin edges posed / rest, worst pose"""
    print('\n%-15s %4s %4s %5s %5s %6s|%6s %6s %6s|%5s %5s|%5s %5s %5s %5s %5s %5s| stretch 98%%/2%%' % ('model', 'arm', 'leg', 'shldr', 'head', 'lenerr', 'sole:i', 'smg', 'crouch', 'sl:wk', 'run', 'ankle', 'grip', 'g:rev', 'smg', 'ar2', 'shotg'),
          ' '.join('%-10s' % g for g in JOINT))
    for r in rs:
        l, p = r['lengths'], r['poses']; q = lambda a, b: (l[a][0] + l[b][0]) / (l[a][1] + l[b][1])
        print('%-15s %4.2f %4.2f %5.2f %5.1f %6.3f|%6.2f %6.2f %6.2f|%5.2f %5.2f|%5.2f %5.2f %5.2f %5.2f %5.2f %5.2f|                ' % (r['name'], q('upperarm', 'forearm'), q('thigh', 'calf'), l['shoulder_width'][0] / l['shoulder_width'][1],
              p['idle_all_01']['joints_vs_stock']['head1'], r['length_error_posed'], p['idle_all_01']['sole_low'], p['idle_smg1']['sole_low'], p['cidle_smg1']['sole_low'], p['walk_all']['slide_per_step'], p['run_all_01']['slide_per_step'],
              r['ankle_height'][0] - r['ankle_height'][1], r['knuckles_off_grip'], *[p['idle_' + k]['left_hand_off'] for k in ('revolver', 'smg1', 'ar2', 'shotgun')]), ' '.join('%-10s' % ('%.2f/%.2f' % tuple(r['stretch'][g]['model'])) if g in r['stretch'] else '%-10s' % '-' for g in JOINT))


if __name__ == '__main__':
    main()
