"""The picture test of lod_foliage.py: what a player at 1920 x 1080, CS2 fov 90 (73.74 deg high) sees change at a LOD switch, with the real textures.
AI-generated (Claude) for skink52. GPU (moderngl). The mips are the compiled textures' own. Not CS2's renderer: one sun, no fog, no wind, no transmission, no alpha boost.

Pictures: Z x Z pixels round the plant, 4 x 4 samples a pixel (8 x 8 for a plant under 128 pixels), texture mips as at one sample a pixel, alpha test
per sample: close to MSAA with alpha to coverage. Views: 8 directions at eye height, jungle behind (WOOD), and 4 from 30 deg above, ground behind.
compare(A, B, d): per view
  changed   % of the plant's pixels that differ by more than 24 / 255 in any channel after a 3-pixel blur (mv_lodfar.py's measure)
  sky       the same for the 8 level views with bright sky behind instead: the hardest case, rare past 800 u in this walled valley
  cover     change of the covered area, % (samples, so thin leaves count by their share of a pixel); worst(): a view where that is under 3 pixels in
            all counts as 5 % at most (cover_raw has the plain figure)
  colour    change of the mean colour of the covered area, largest channel, of 255
  bright    % of the plant's pixels brighter than the old picture's brightest half per cent by 12 / 255 or more, two single pixels allowed
walk(A, d): the same `changed` for the old mesh against itself after a side step of 8 u: what changes anyway while walking."""
# K: world units per LOD threshold unit at 1080p, not calibrated in game; lod_foliage.py --unit gives another one. One pixel at distance d is d / PX units
import glob, math, os, re, sys
import numpy as np
from PIL import Image
LEVEL = tuple((q, 3) for q in range(20, 380, 45)); AIR = tuple((q, 30) for q in (65, 155, 245, 335)); VIEWS = LEVEL + AIR
SKY, WOOD, GROUND = (168., 180., 190.), (90., 100., 80.), (74., 82., 62.); SUN = np.array([-.36, .55, .75]); K = 14.4; PX = 720.; GAME = 'C:/source1/links/game_addons/mg_monsoon'; CTX = None


def find_tex(vmat, key, roots):
    m = re.search(r'"?Texture%s"?\s+"([^"\[]+)"' % key, vmat)
    if not m: return None
    return next((os.path.join(r, m.group(1)) for r in roots if os.path.exists(os.path.join(r, m.group(1)))), None)


def compiled_mips(png, vmat):
    """the texture's own mips as CS2 draws them (its compiler keeps the alpha-tested coverage in our textures' mips; a plain halving lost whole grass
    clumps past 800 u): from the game addon for our textures, from pak01 for Valve's. None when it is not there"""
    import vtexread as VT; b = os.path.basename(png)
    try:
        if b.endswith('_Color.png'):                                       # decompiled from pak01: <name>_<ext>_<hash>_Color.png
            k = next((x for x in VT.refs(VT.vpk_read(vmat + '_c')) if x.split('/')[-1][:-5] == b[:-10]), None); d = VT.vpk_read(k + '_c') if k else None
        else:
            f = glob.glob(glob.escape(os.path.join(GAME, os.path.dirname(vmat))) + '/' + b[:-4] + '_png_*.vtex_c'); d = open(max(f, key=os.path.getmtime), 'rb').read() if f else None
        if d is None: return None
        out = []
        while True:
            im = VT.decode_vtex(d, len(out)).convert('RGBA')
            if out and im.size == out[-1].size: break
            out.append(im)
            if min(im.size) <= 4: break
        return out
    except Exception as e: print('  no compiled mips for %s (%r)' % (b, e)); return None


def made_mips(im, ref):
    """halvings that keep the covered share at the alpha test"""
    out = [im]; c = (np.asarray(im)[..., 3] >= ref * 255).mean() if ref else 1.
    while min(out[-1].size) > 4:
        x = np.asarray(im.resize((im.size[0] >> len(out), im.size[1] >> len(out)), Image.BOX)).astype(float)
        if ref and 0 < c < 1: q = max(np.quantile(x[..., 3], 1 - c), 1.); x[..., 3] = np.clip(x[..., 3] * ref * 255 / q, 0, 255)
        out.append(Image.fromarray(x.round().astype('u1'), 'RGBA'))
    return out


def material(path, roots, name=None):
    """-> ([RGBA mips], alpha reference or None)"""
    t = open(path, encoding='utf-8', errors='replace').read(); c = find_tex(t, 'Color', roots); a = find_tex(t, 'Translucency', roots); on = re.search(r'F_ALPHA_TEST"?\s+"?1', t); r = re.search(r'AlphaTestReference"?\s+"?([\d.]+)', t)
    im = Image.open(c).convert('RGB') if c else Image.new('RGB', (4, 4), (110, 110, 90))
    if a and on: im.putalpha(Image.open(a).convert('L').resize(im.size, Image.LANCZOS))
    else: im = im.convert('RGBA'); im.putalpha(255)
    ref = (float(r.group(1)) if r else .5) if a and on else None; q = compiled_mips(c, name) if c and name else None
    if q and not (a and on): q = [x.convert('RGB').convert('RGBA') for x in q]
    return q or made_mips(im, ref), ref


class View:
    def __init__(self, mats):
        """mats: {material name in the mesh: (RGBA mips, alpha reference or None)}"""
        import gl_ctx, moderngl; self.gl = moderngl; 
        # one context for every View: moderngl frees a buffer in whichever context is current, so with one each the next plant lost its textures
        global CTX
        if CTX is None: CTX = gl_ctx.context(require=330); CTX.gc_mode = 'auto'
        c = self.c = CTX; self.tex = {}; self.fb = {}
        self.p = c.program(vertex_shader='#version 330\nuniform mat4 M;in vec3 v;in vec3 n;in vec2 t;out vec3 N;out vec2 T;void main(){N=n;T=t;gl_Position=M*vec4(v,1);}', fragment_shader='''#version 330
in vec3 N;in vec2 T;out vec4 f;uniform sampler2D s;uniform float r;uniform float b;uniform vec3 e;uniform vec3 L;void main(){vec4 c=texture(s,T,b);if(c.a<r)discard;vec3 n=normalize(N);if(dot(n,e)<0)n=-n;f=vec4(c.rgb*(.38+.17*n.z+.5*max(dot(n,L),0)),1);}''')
        self.p['L'].value = tuple(SUN / np.linalg.norm(SUN))
        for m, (im, ref) in mats.items():
            t = c.texture(im[0].size, 4, im[0].tobytes()); t.build_mipmaps(max_level=len(im) - 1); [t.write(x.tobytes(), level=k) for k, x in enumerate(im) if k and x.size == (max(im[0].size[0] >> k, 1), max(im[0].size[1] >> k, 1))]; t.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR); t.anisotropy = 4.; self.tex[m] = (t, ref if ref is not None else -1.)

    def mesh(self, V, sets):
        r = []
        for s in sets:
            if not len(s['F']): continue
            i = np.asarray(s['F']).ravel(); d = np.c_[V['position$0'][i][:, :3], V['normal$0'][i][:, :3], V['texcoord$0'][i][:, :2]].astype('f4'); r.append((s['mat'], self.c.vertex_array(self.p, [(self.c.buffer(d.tobytes()), '3f 3f 2f', 'v', 'n', 't')])))
        P = V['position$0'][:, :3]; u = np.unique(np.concatenate([np.asarray(s['F']).ravel() for s in sets])); return dict(va=r, lo=P[u].min(0), hi=P[u].max(0), mem={}, keep=False)      # keep: hold its pictures (the meshes everything is compared with)

    def shot(self, m, C, R, d, yaw, pit, side=0., z=None):
        """-> (picture Z x Z x 3 with the background in, cover Z x Z 0..1); d to the centre C, half-size R"""
        Z = z or min(max(int(math.ceil(2 * R / (d * 1.5) * 1080 / 16)) * 16 + 16, 48), 768); q = (round(d, 2), yaw, pit, side, Z, tuple(np.round(C, 2)))
        if q in m['mem']: return m['mem'][q]
        y, p = math.radians(yaw), math.radians(pit); fw = np.array([math.cos(y) * math.cos(p), math.sin(y) * math.cos(p), -math.sin(p)]); r = np.array([fw[1], -fw[0], 0]); r /= np.linalg.norm(r); u = np.cross(r, fw); e = C - fw * d + r * side; V = np.eye(4); V[0, :3], V[1, :3], V[2, :3] = r, u, -fw; V[:3, 3] = -V[:3, :3] @ e
        h = Z / 1080 * .75; n, f = max(d - R * 1.6, 4), d + R * 1.6; ox = side / d / h; pr = np.array([[1 / h, 0, -ox, 0], [0, 1 / h, 0, 0], [0, 0, -(f + n) / (f - n), -2 * f * n / (f - n)], [0, 0, -1, 0]]); self.p['M'].write((pr @ V).T.astype('f4').tobytes()); self.p['e'].value = tuple(-fw)
        if Z not in self.fb: self.fb[Z] = self.c.simple_framebuffer((Z * (8 if Z <= 128 else 4),) * 2, 4)
        fb = self.fb[Z]; SS = 8 if Z <= 128 else 4; self.p['b'].value = math.log2(SS); fb.use(); self.c.enable(self.gl.DEPTH_TEST); self.c.disable(self.gl.CULL_FACE); fb.clear(0, 0, 0, 0)
        for k, va in m['va']: t, ref = self.tex[k]; t.use(0); self.p['r'].value = ref; va.render()
        a = np.frombuffer(fb.read(components=4), 'u1').reshape(Z, SS, Z, SS, 4)[::-1, ::-1].astype(float).mean((1, 3)); c = a[..., 3] / 255; bg = np.array(WOOD if pit < 15 else GROUND); r_ = ((a[..., :3] + (1 - c[..., None]) * bg).astype('f4'), c.astype('f4'), a[..., :3].astype('f4'))
        if m.get('keep'): m['mem'][q] = r_
        return r_

    def frame(self, m): lo, hi = m['lo'], m['hi']; return (lo + hi) / 2, float(np.linalg.norm(hi - lo) / 2)

    def compare(self, A, B, d, views=VIEWS, side=0.):
        """B against A at distance d -> list of dicts, one per view"""
        from scipy.ndimage import uniform_filter
        C, R = self.frame(A); out = []
        for q in views:
            a, ca, ra = self.shot(A, C, R, d, *q); b, cb, rb = self.shot(B, C, R, d, *q, side=side); n = max(int(((ca > .02) | (cb > .02)).sum()), 1); sk = 100. * (np.abs(uniform_filter(a - b + (cb - ca)[..., None] * (np.array(SKY) - WOOD), (3, 3, 1))).max(2) > 24).sum() / n if q[1] < 15 else 0.; df = np.abs(uniform_filter(a - b, (3, 3, 1))).max(2)
            la, lb = ra.sum(2) / np.maximum(ca, .02) / 3, rb.sum(2) / np.maximum(cb, .02) / 3; top = np.percentile(la[ca > .3], 99.5) if (ca > .3).any() else 255
            out.append(dict(view=q, sky=sk, changed=100. * (df > 24).sum() / n, cover=100. * (cb.sum() / max(ca.sum(), 1e-6) - 1), px=float(cb.sum() - ca.sum()), colour=float(np.abs(ra.sum((0, 1)) / max(ca.sum(), 1e-6) - rb.sum((0, 1)) / max(cb.sum(), 1e-6)).max()), bright=100. * max(((lb > top + 12) & (cb > .3)).sum() - 2, 0) / n, mean=float(df[(ca > .02) | (cb > .02)].mean())))
        return out

    def walk(self, A, d, step=8.): return self.compare(A, A, d, side=step)


def worst(r):
    return dict(changed=max(x['changed'] for x in r), changed_mean=float(np.mean([x['changed'] for x in r])), sky=max(x['sky'] for x in r), sky_mean=float(np.mean([x['sky'] for x in r if x['view'][1] < 15] or [0])), cover=max((x['cover'] if abs(x['px']) > 3 else x['cover'] * abs(x['px']) / 3 / max(1, abs(x['cover']) / 5) if abs(x['cover']) > 5 else x['cover'] for x in r), key=abs), cover_raw=max((x['cover'] for x in r), key=abs), cover_mean=float(np.mean([x['cover'] for x in r])), colour=max(x['colour'] for x in r), bright=max(x['bright'] for x in r), diff=float(np.mean([x['mean'] for x in r])))
