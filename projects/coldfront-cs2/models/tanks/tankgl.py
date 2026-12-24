"""GPU side of the tank kit (moderngl, OpenGL 4.3, no window): noise for the materials, ambient occlusion for the bake, the review renderer
and the back-face probe of check.py. "Rendered with our own renderer": none of this is CS2.
AI-generated (Claude) for skink52.

    fbm(x, y, z, octaves, seed=)  ridged(...)     drop-in for create/noise.py, same numbers, about 100 x faster; CPU when there is no GPU
    ao(P, N, tris, ground=0.0)                    0..1 sky visibility of points P with normals N among triangles (n, 3, 3)
    render(items, eye, at, W, H, ...) -> uint8    items: dict(V, N, UV, F, tex=dict of maps or None, R, t, tint); blend=True: laid over the others by its alpha, last, without a shadow (marks)
    backfaces(items, n) -> per item face ids seen from behind
"""
import os, sys
import numpy as np

CREATE = os.environ.get('CF_CREATE', os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '..', 'create')))
if CREATE not in sys.path: sys.path.insert(0, CREATE)
import noise as _n

_C = {}
RESERVED = os.environ.get('CF_GPU_RESERVED', 'D:/work/GPU_RESERVED.txt')      # while this file exists another job needs the card alone


def ctx():
    if 'c' not in _C:
        if os.path.exists(RESERVED): sys.exit('tankgl: the graphics card is reserved (%s exists), nothing rendered. Do not retry before the file is gone, and do not fall back to the CPU.' % RESERVED)
        try:
            import moderngl
            _C['c'] = moderngl.create_standalone_context(require=430); _C['m'] = moderngl
        except Exception as e:
            print('tankgl: no GPU (%s), noise on the CPU' % e, file=sys.stderr); _C['c'] = None
    return _C['c']


# ---------------------------------------------------------------- noise
NOISE = """#version 430
layout(local_size_x=256) in;
layout(std430,binding=0) readonly buffer A{float p[];};
layout(std430,binding=1) writeonly buffer B{float o[];};
layout(std430,binding=2) readonly buffer C{int perm[];};
layout(std430,binding=3) readonly buffer D{vec4 grad[];};
uniform int n, oct, seed, step_; uniform float lac, gain; uniform bool rid; uniform uint base;
int h(int x,int y,int z){return perm[(perm[(perm[x&255]+y)&255]+z)&255];}
float g(ivec3 i,vec3 f,ivec3 d){return dot(grad[h(i.x+d.x,i.y+d.y,i.z+d.z)].xyz,f-vec3(d));}
float perlin(vec3 q,int s){
  q+=float(s)*vec3(17.13,31.71,7.77); ivec3 i=ivec3(floor(q)); vec3 f=q-vec3(i),u=f*f*f*(f*(f*6-15)+10);
  float a=mix(mix(g(i,f,ivec3(0,0,0)),g(i,f,ivec3(1,0,0)),u.x),mix(g(i,f,ivec3(0,1,0)),g(i,f,ivec3(1,1,0)),u.x),u.y);
  float b=mix(mix(g(i,f,ivec3(0,0,1)),g(i,f,ivec3(1,0,1)),u.x),mix(g(i,f,ivec3(0,1,1)),g(i,f,ivec3(1,1,1)),u.x),u.y);
  return mix(a,b,u.z)*1.6;}
void main(){
  uint k=gl_GlobalInvocationID.x; if(k>=uint(n)) return;
  vec3 q=vec3(p[3*k],p[3*k+1],p[3*k+2]); float s=0,a=1,f=1,w=0;
  for(int i=0;i<oct;i++){float v=perlin(q*f,seed+i*step_); if(rid){v=1-abs(v); v*=v;} s+=a*v; w+=a; a*=gain; f*=lac;}
  o[k]=s/w;}
"""


def _noise(x, y, z, octaves, seed, lac, gain, rid, step):
    c = ctx(); x, y, z = np.broadcast_arrays(*[np.asarray(v, np.float32) for v in (x, y, z)]); sh = x.shape
    if 'np' not in _C:
        _C['np'] = c.compute_shader(NOISE); g = np.zeros((256, 4), np.float32); g[:, :3] = _n.GRAD
        _C['perm'] = c.buffer(_n.PERM.astype(np.int32).tobytes()); _C['grad'] = c.buffer(g.tobytes())
    P = np.stack([x.ravel(), y.ravel(), z.ravel()], 1); out = np.empty(len(P), np.float32); pr = _C['np']
    for a in range(0, len(P), 4000000):
        q = np.ascontiguousarray(P[a:a + 4000000]); A = c.buffer(q.tobytes()); B = c.buffer(reserve=max(4, len(q) * 4))
        A.bind_to_storage_buffer(0); B.bind_to_storage_buffer(1); _C['perm'].bind_to_storage_buffer(2); _C['grad'].bind_to_storage_buffer(3)
        for k, v in dict(n=len(q), oct=int(octaves), seed=int(seed), step_=step, lac=lac, gain=gain, rid=rid).items(): pr[k].value = v
        pr.run((len(q) + 255) // 256); out[a:a + 4000000] = np.frombuffer(B.read(), np.float32)[:len(q)]; A.release(); B.release()
    return out.reshape(sh)


def fbm(x, y, z, octaves=5, lac=2.03, gain=0.5, seed=0):
    if ctx() is None or np.size(x) + np.size(y) + np.size(z) < 3000: return _n.fbm(x, y, z, octaves, lac, gain, seed)
    return _noise(x, y, z, octaves, seed, lac, gain, False, 13)


def ridged(x, y, z, octaves=4, seed=0):
    if ctx() is None or np.size(x) < 1000: return _n.ridged(x, y, z, octaves, seed)
    return _noise(x, y, z, octaves, seed, 2.1, 0.5, True, 7)


# ---------------------------------------------------------------- helpers
def ortho(d, lo, hi, pad=2.0):
    """row-major world -> clip matrix that looks along -d (d points at the light) and holds the box lo..hi"""
    d = np.asarray(d, float) / np.linalg.norm(d); u = np.array([0, 0, 1.0]) if abs(d[2]) < 0.95 else np.array([1.0, 0, 0])
    r = np.cross(u, d); r /= np.linalg.norm(r); u = np.cross(d, r); B = np.stack([r, u, d])
    c = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]) @ B.T
    a, b = c.min(0) - pad, c.max(0) + pad; M = np.eye(4)
    M[0, :3] = 2 * B[0] / (b[0] - a[0]); M[1, :3] = 2 * B[1] / (b[1] - a[1]); M[2, :3] = -2 * B[2] / (b[2] - a[2])
    M[0, 3] = -(a[0] + b[0]) / (b[0] - a[0]); M[1, 3] = -(a[1] + b[1]) / (b[1] - a[1]); M[2, 3] = (a[2] + b[2]) / (b[2] - a[2])
    return M


def persp(eye, at, fov_v, asp, near=2.0, far=9000.0, up=(0, 0, 1)):
    eye = np.asarray(eye, float); f = np.asarray(at, float) - eye; f /= np.linalg.norm(f); r = np.cross(f, up); r /= np.linalg.norm(r); u = np.cross(r, f)
    V = np.eye(4); V[:3, :3] = np.stack([r, u, -f]); V[:3, 3] = -V[:3, :3] @ eye; t = np.tan(np.radians(fov_v) / 2)
    P = np.array([[1 / (t * asp), 0, 0, 0], [0, 1 / t, 0, 0], [0, 0, -(far + near) / (far - near), -2 * far * near / (far - near)], [0, 0, -1, 0]])
    return P @ V


def ortho_view(d, at, half, asp, up=None):
    """clip matrix of a drawing-board view from direction d, half = half the height shown"""
    d = np.asarray(d, float) / np.linalg.norm(d); up = np.array(up if up is not None else ((0, 0, 1) if abs(d[2]) < 0.95 else (1, 0, 0)), float)
    r = np.cross(up, d); r /= np.linalg.norm(r); u = np.cross(d, r); M = np.eye(4); at = np.asarray(at, float)
    for i, (b, s) in enumerate(((r, half * asp), (u, half), (-d, 4000.0))): M[i, :3] = b / s; M[i, 3] = -(b @ at) / s
    return M


mbytes = lambda M: np.asarray(M, np.float32).T.tobytes()


# ---------------------------------------------------------------- ambient occlusion
def ao(P, N, tris, ground=None, dirs=160, size=1400, bounce=0.35, bias=0.35):
    """cosine-weighted share of the sky a point sees: a depth map from each of `dirs` directions. Below the horizon the ground gives `bounce`"""
    c = ctx(); m = _C['m']; k = len(P); W = 2048; H = max(1, -(-k // W))
    pad = lambda a: np.vstack([a, np.zeros((W * H - k, 3), np.float32)]).astype(np.float32)
    tp = c.texture((W, H), 3, pad(np.asarray(P, np.float32)).tobytes(), dtype='f4'); tn = c.texture((W, H), 3, pad(np.asarray(N, np.float32)).tobytes(), dtype='f4')
    for t in (tp, tn): t.filter = (m.NEAREST, m.NEAREST)
    vb = c.buffer(np.asarray(tris, np.float32).tobytes())
    pd = c.program(vertex_shader='#version 330\nin vec3 p; uniform mat4 M; void main(){gl_Position=M*vec4(p,1);}', fragment_shader='#version 330\nvoid main(){}')
    pa = c.program(vertex_shader='#version 330\nin vec2 q; void main(){gl_Position=vec4(q,0,1);}', fragment_shader="""#version 330
uniform sampler2D tp,tn; uniform sampler2DShadow dm; uniform mat4 M; uniform vec3 d; uniform float bias,low; out vec2 o;
void main(){ivec2 i=ivec2(gl_FragCoord.xy); vec3 n=texelFetch(tn,i,0).xyz; float w=dot(n,d); if(w<=0.03) discard;
 vec4 q=M*vec4(texelFetch(tp,i,0).xyz+n*bias+d*bias*0.4,1); float v=texture(dm,q.xyz*0.5+0.5); o=vec2(v*w*low,w);}""")
    dt = c.depth_texture((size, size)); dt.compare_func = '<='; dt.filter = (m.LINEAR, m.LINEAR); dt.repeat_x = dt.repeat_y = False; fd = c.framebuffer(depth_attachment=dt)
    ot = c.texture((W, H), 2, dtype='f4'); fo = c.framebuffer([ot]); fo.clear()
    va = c.vertex_array(pd, [(vb, '3f', 'p')]); qb = c.buffer(np.array([-1, -1, 3, -1, -1, 3], np.float32).tobytes()); vq = c.vertex_array(pa, [(qb, '2f', 'q')])
    lo, hi = np.asarray(tris).reshape(-1, 3).min(0), np.asarray(tris).reshape(-1, 3).max(0); lo, hi = np.minimum(lo, P.min(0)), np.maximum(hi, P.max(0))
    i = np.arange(dirs) + 0.5; z = 1 - 2 * i / dirs; a = np.pi * (1 + 5 ** 0.5) * i; r = np.sqrt(1 - z * z)
    for d in np.stack([r * np.cos(a), r * np.sin(a), z], 1):
        M = ortho(d, lo, hi); fd.use(); fd.viewport = (0, 0, size, size); fd.clear(depth=1.0); c.enable_only(m.DEPTH_TEST); pd['M'].write(mbytes(M)); va.render(m.TRIANGLES)
        fo.use(); fo.viewport = (0, 0, W, H); c.enable_only(m.BLEND); c.blend_func = m.ONE, m.ONE; tp.use(0); tn.use(1); dt.use(2)
        pa['tp'].value, pa['tn'].value, pa['dm'].value = 0, 1, 2; pa['M'].write(mbytes(M)); pa['d'].value = tuple(d); pa['bias'].value = bias
        pa['low'].value = 1.0 if d[2] > 0 or ground is None else bounce; vq.render(m.TRIANGLES)
    q = np.frombuffer(ot.read(), np.float32).reshape(-1, 2)[:k]; c.enable_only(m.NOTHING)
    for x in (tp, tn, vb, dt, fd, ot, fo, va, qb, vq, pd, pa): x.release()
    return np.clip(q[:, 0] / np.maximum(q[:, 1], 1e-4), 0, 1)


# ---------------------------------------------------------------- the review renderer
VS = """#version 330
in vec3 p; in vec3 n; in vec2 t; uniform mat4 M,X; out vec3 wp,wn; out vec2 uv; void main(){vec4 q=X*vec4(p,1); wp=q.xyz; wn=mat3(X)*n; uv=t; gl_Position=M*q;}"""
FS = """#version 330
in vec3 wp,wn; in vec2 uv; out vec4 o; uniform sampler2D tc,tn,tr; uniform sampler2DShadow sm; uniform mat4 L; uniform vec3 eye,sun,tint; uniform int mode,tex; uniform float ov,expo;
uniform vec4 box; uniform bool ortho_,blend; uniform vec3 vd; uniform sampler2D td,tm; uniform float ds;
vec3 sky(vec3 d,float r){float t=d.z; vec3 z=vec3(0.33,0.43,0.60),h=vec3(0.66,0.70,0.74),g=vec3(0.17,0.155,0.13); float s=mix(0.04,0.55,r); vec3 u=mix(h,z,smoothstep(0,0.9,t));
 vec3 c=mix(g,u,smoothstep(-s,s,t)); return mix(c,vec3(dot(c,vec3(0.33)))*1.05,ov*0.7);}
float hsh(vec2 q){return fract(sin(dot(q,vec2(12.9898,78.233)))*43758.5453);}
float vn(vec2 q){vec2 i=floor(q),f=fract(q); f=f*f*(3-2*f); return mix(mix(hsh(i),hsh(i+vec2(1,0)),f.x),mix(hsh(i+vec2(0,1)),hsh(i+1),f.x),f.y);}
void main(){
 vec3 n=normalize(wn),V=ortho_?vd:normalize(eye-wp); vec3 alb=tint; float ro=0.62,me=0,ao=1;
 float op=1; if(mode==2){o=vec4(tint,1);return;}
 if(tex==1){vec4 c=texture(tc,uv); if(blend) op=c.a; else if(c.a<0.5) discard; if(mode==0||mode==4) alb=c.rgb; if(ds>0&&mode==0){float g=mix(1.0,texture(td,uv*ds).r*2.0,texture(tm,uv).r); alb=clamp(alb*g,0,1);} vec4 q=texture(tr,uv); ro=q.r; me=q.g; ao=q.b;
  vec3 a=dFdx(wp),b=dFdy(wp); vec2 e=dFdx(uv),f=dFdy(uv); vec3 b1=cross(b,n),a1=cross(n,a); vec3 T=b1*e.x+a1*f.x,B=b1*e.y+a1*f.y; float k=inversesqrt(max(max(dot(T,T),dot(B,B)),1e-20));
  vec3 m=texture(tn,uv).xyz*2-1; n=normalize(T*k*m.x-B*k*m.y+n*m.z); }
 if(tex==2){float g=vn(wp.xy*0.11)*0.5+vn(wp.xy*0.021)*0.5; vec2 s=wp.xy/vec2(11,7.4); s.x+=0.5*mod(floor(s.y),2); vec2 j=abs(fract(s)-0.5); float l=smoothstep(0.5,0.42,max(j.x,j.y));
  alb=mix(vec3(0.20,0.19,0.175),vec3(0.33,0.32,0.30)*(0.94+0.12*hsh(floor(s))),0.55+0.45*l)*(0.80+0.30*g);
  ro=0.85; vec2 d=max(abs(wp.xy-box.xy)-box.zw,0); ao=mix(1,0.25,exp(-length(d)/22)*step(1,box.z));
  float far=smoothstep(500,1500,length(wp.xy)); alb=mix(alb,vec3(0.27,0.26,0.24),far); }
 vec3 c=pow(alb,vec3(2.2)); if(mode==1){c=vec3(0.45); ro=0.7; me=0;}
 vec4 q=L*vec4(wp+n*0.7,1); vec3 s=q.xyz*0.5+0.5; float sh=0; for(int i=0;i<9;i++) sh+=texture(sm,s+vec3(i%3-1,i/3-1,0)*0.0007); sh/=9; if(s.x<0||s.x>1||s.y<0||s.y>1||s.z>1) sh=1;
 float nl=max(dot(n,sun),0),nv=max(dot(n,V),0.02); vec3 h=normalize(sun+V); float nh=max(dot(n,h),0),vh=max(dot(V,h),0),a=max(ro*ro,0.03),D=a*a/(3.1416*pow(nh*nh*(a*a-1)+1,2));
 float kk=(ro+1)*(ro+1)/8; float G=1/((nl*(1-kk)+kk)*(nv*(1-kk)+kk)*4); vec3 F0=mix(vec3(0.04),c,me),F=F0+(1-F0)*pow(1-vh,5); vec3 dif=c*(1-me);
 vec3 S=mix(vec3(3.1,2.75,2.3),vec3(0.55),ov)*sh*nl; vec3 r=reflect(-V,n); vec3 Fa=F0+(max(vec3(1-ro),F0)-F0)*pow(1-nv,5);
 vec2 ab=vec2(-1.04,1.04)*(min(pow(1-ro,2),exp2(-9.28*nv))*(1-ro)+0.0425)+vec2(0.0425,0.0)*0+vec2(1-ro*0.55,0)*0.55; ab=clamp(ab,0,1);
 vec3 col=dif*S/3.1416*1.35+D*G*F*S*0.9+dif*sky(n,1)*mix(1.0,1.35,ov)*ao+Fa*clamp(ab.x+ab.y,0,1)*sky(r,ro)*ao*mix(ao,1,0.4);
 if(tex==2&&!ortho_){float f=smoothstep(900,5000,length(wp-eye)); col=mix(col,vec3(0.36,0.37,0.375),f);}
 col*=expo; col=(col*(2.51*col+0.03))/(col*(2.43*col+0.59)+0.14); o=vec4(pow(clamp(col,0,1),vec3(1/2.2)),op);}"""
SKYF = """#version 330
in vec2 q; out vec4 o; uniform mat4 I; uniform float ov; uniform bool flat_;
void main(){if(flat_){o=vec4(0.80,0.82,0.84,1);return;} vec4 a=I*vec4(q,-1,1),b=I*vec4(q,1,1); vec3 d=normalize(b.xyz/b.w-a.xyz/a.w); float t=clamp(d.z,0,1);
 vec3 c=mix(vec3(0.80,0.83,0.86),vec3(0.50,0.62,0.78),pow(t,0.6)); c=mix(c,vec3(0.78,0.79,0.80)-0.12*t,ov); o=vec4(mix(vec3(0.745,0.755,0.76),c,smoothstep(0.0,0.06,d.z)),1);}"""


def _tex(img, srgb=False, rep=False):
    c = ctx(); m = _C['m']; key = id(img)
    if key in _C.setdefault('tex', {}): return _C['tex'][key][0]
    a = np.ascontiguousarray(img); a = a if a.dtype == np.uint8 else (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)
    t = c.texture((a.shape[1], a.shape[0]), a.shape[2], a.tobytes(), alignment=1); t.build_mipmaps(); t.filter = (m.LINEAR_MIPMAP_LINEAR, m.LINEAR); t.anisotropy = 8.0
    t.repeat_x = t.repeat_y = True          # belts and detail textures tile; atlases never leave 0..1
    _C['tex'][key] = (t, img); return t


def free():
    for t, _ in _C.pop('tex', {}).values(): t.release()


def pack_tex(b):
    """maps of a bake (float or uint8) -> the three RGBA images the renderer wants; keep the returned dict, it is the cache key"""
    f = lambda a: a if a.dtype == np.uint8 else (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)
    C = f(b['color']); h, w = C.shape[:2]; A = f(b['alpha']) if b.get('alpha') is not None else np.full((h, w), 255, np.uint8)
    nr = b['normal'] if b['normal'].dtype == np.uint8 else f(b['normal'] * 0.5 + 0.5)
    q = dict(c=np.dstack([C, A]), n=nr[..., :3].copy(), r=np.dstack([f(b['rough']), f(b['metal']), f(b['ao'])]))
    if b.get('detail') is not None: q.update(d=np.repeat(f(b['detail'])[..., None], 3, 2).copy(), m=np.repeat(f(b['dmask'])[..., None], 3, 2).copy(), ds=float(b['dscale']))          # tiling grain over the paint (vmat: F_DETAIL_TEXTURE, mod2x)
    return q


def _items(items, attrs=True):
    """per item: buffer of unindexed corners"""
    out = []
    for it in items:
        F = it['F']; n = len(F) * 3; uv = it.get('UV'); uv = np.zeros((n, 2)) if uv is None else (uv[F].reshape(-1, 2) if uv.ndim == 2 else uv.reshape(-1, 2))
        out.append(np.hstack([it['V'][F].reshape(-1, 3), it['N'][F].reshape(-1, 3), uv]).astype(np.float32))
    return out


def _X(it):
    X = np.eye(4); X[:3, :3] = it.get('R', np.eye(3)); X[:3, 3] = it.get('t', (0, 0, 0)); return X


def render(items, eye=None, at=(0, 0, 40), W=960, H=600, fov=50, mode='lit', sun=(0.50, 0.58, 0.64), overcast=0.0, ground=True, view=None, wire=False, expo=1.0, ss=2, flat=False):
    """view: a clip matrix (ortho_view) instead of eye / at / fov, with key 'd' = its direction. mode: lit, clay, flat (tint only), wire over clay with wire=True"""
    c = ctx(); m = _C['m']; W2, H2 = W * ss, H * ss
    if 'p' not in _C:
        _C['p'] = c.program(vertex_shader=VS, fragment_shader=FS)
        _C['ps'] = c.program(vertex_shader='#version 330\nin vec3 p; uniform mat4 M,X; void main(){gl_Position=M*X*vec4(p,1);}',
            fragment_shader='#version 330\nvoid main(){}')
        _C['pk'] = c.program(vertex_shader='#version 330\nin vec2 p; out vec2 q; void main(){q=p; gl_Position=vec4(p,1,1);}', fragment_shader=SKYF)
    items = sorted(items, key=lambda i: bool(i.get('blend'))); p, ps, pk = _C['p'], _C['ps'], _C['pk']; bufs = [c.buffer(b.tobytes()) for b in _items(items)]; Xs = [_X(it) for it in items]
    pts = np.vstack([it['V'][::7] @ X[:3, :3].T + X[:3, 3] for it, X in zip(items, Xs)]); lo, hi = pts.min(0) - 4, pts.max(0) + 4; lo[2] = min(lo[2], 0)
    sun = np.asarray(sun, float); sun /= np.linalg.norm(sun); reach = (hi[2] - lo[2]) * np.abs(sun[:2]) / max(sun[2], 0.2); L = ortho(sun, lo - np.r_[reach, 0], hi + np.r_[reach, 0])
    dt = c.depth_texture((4096, 4096)); dt.compare_func = '<='; dt.filter = (m.LINEAR, m.LINEAR); dt.repeat_x = dt.repeat_y = False; fd = c.framebuffer(depth_attachment=dt)
    fd.use(); fd.clear(depth=1.0); c.enable_only(m.DEPTH_TEST | m.CULL_FACE); c.front_face = 'ccw'; c.cull_face = 'back'; c.polygon_offset = 1.5, 3.0
    for b, X in [q[1:] for q in zip(items, bufs, Xs) if not q[0].get('blend')]:
        ps['M'].write(mbytes(L)); ps['X'].write(mbytes(X)); v = c.vertex_array(ps, [(b, '3f 20x', 'p')]); v.render(m.TRIANGLES); v.release()
    c.polygon_offset = 0, 0
    M = view['M'] if view is not None else persp(eye, at, fov, W / H); fb = c.framebuffer([c.renderbuffer((W2, H2), 4, samples=4)], c.depth_renderbuffer((W2, H2), samples=4))
    fb.use(); fb.clear(depth=1.0); c.disable(m.DEPTH_TEST); c.disable(m.CULL_FACE)
    qb = c.buffer(np.array([-1, -1, 3, -1, -1, 3], np.float32).tobytes()); pk['I'].write(mbytes(np.linalg.inv(M))); pk['ov'].value = overcast; pk['flat_'].value = flat or view is not None
    v = c.vertex_array(pk, [(qb, '2f', 'p')]); v.render(m.TRIANGLES); v.release(); c.enable_only(m.DEPTH_TEST | m.CULL_FACE)
    st = lambda k, x: p[k].__setattr__('value', x) if k in p else None
    dt.use(3); st('tc', 0); st('tn', 1); st('tr', 2); st('sm', 3); p['M'].write(mbytes(M)); p['L'].write(mbytes(L)); st('sun', tuple(sun)); st('ov', overcast)
    st('expo', expo); st('ortho_', view is not None); st('td', 4); st('tm', 5)
    st('eye', tuple(np.asarray(eye if eye is not None else (0, 0, 0), float))); st('vd', tuple(np.asarray(view['d'], float) / np.linalg.norm(view['d'])) if view is not None else (0, 0, 1))
    md = {'lit': 0, 'clay': 1, 'flat': 2}[mode]
    if ground and mode != 'flat':
        g = 6000.0; Q = np.array([[-g, -g], [g, -g], [g, g], [-g, -g], [g, g], [-g, g]], np.float32); G = np.hstack([Q, np.zeros((6, 1)), np.tile([0, 0, 1.0], (6, 1)), Q]).astype(np.float32)
        gb = c.buffer(G.tobytes()); p['X'].write(mbytes(np.eye(4))); st('tex', 2); st('mode', 0); big = pts[pts[:, 2] < 60] if (pts[:, 2] < 60).any() else pts; a, b_ = big.min(0), big.max(0)
        st('box', (float(a[0] + b_[0]) / 2, float(a[1] + b_[1]) / 2, float(b_[0] - a[0]) / 2 - 6, float(b_[1] - a[1]) / 2 - 6))
        v = c.vertex_array(p, [(gb, '3f 3f 2f', 'p', 'n', 't')]); v.render(m.TRIANGLES); v.release(); gb.release()
    for ps_ in (0, 1) if wire else (0,):
        if ps_: c.wireframe = True; c.enable_only(m.DEPTH_TEST | m.CULL_FACE); c.polygon_offset = -1.0, -1.0
        for it, b, X in zip(items, bufs, Xs):
            t = it.get('tex'); p['X'].write(mbytes(X)); st('tint', (0.05, 0.12, 0.30) if ps_ else tuple(np.asarray(it.get('tint', (0.45, 0.45, 0.43)), float))); st('mode', 2 if ps_ else md)
            if t is not None and not ps_: _tex(t['c']).use(0); _tex(t['n']).use(1); _tex(t['r']).use(2)
            dt_ = t is not None and not ps_ and 'd' in t; st('ds', t['ds'] if dt_ else 0.0)
            if dt_: _tex(t['d']).use(4); _tex(t['m']).use(5)
            bl = bool(it.get('blend')) and not ps_ and t is not None and md != 2; st('blend', bl)
            if bl: c.enable(m.BLEND); c.blend_func = m.SRC_ALPHA, m.ONE_MINUS_SRC_ALPHA, m.ZERO, m.ONE; fb.depth_mask = False; c.polygon_offset = -2.0, -4.0          # as the vmat's F_TRANSLUCENT and F_DEPTH_BIAS
            st('tex', 1 if t is not None and not ps_ else 0); v = c.vertex_array(p, [(b, '3f 3f 2f', 'p', 'n', 't')], skip_errors=True); v.render(m.TRIANGLES); v.release()
            if bl: c.disable(m.BLEND); fb.depth_mask = True; c.polygon_offset = 0, 0
    c.wireframe = False; c.polygon_offset = 0, 0
    f2 = c.framebuffer([c.texture((W2, H2), 4)]); c.copy_framebuffer(f2, fb); im = np.frombuffer(f2.read(components=3, alignment=1), np.uint8).reshape(H2, W2, 3)[::-1]
    for x in (fb.color_attachments[0], fb.depth_attachment, fb, f2.color_attachments[0], f2, fd, dt, qb, *bufs): x.release()
    c.enable_only(m.NOTHING)
    if ss > 1: im = im.reshape(H, ss, W, ss, 3).astype(np.float32).mean((1, 3)).astype(np.uint8)
    return im


# ---------------------------------------------------------------- back faces
def backfaces(items, dirs=60, size=1400, ground=0.0):
    """orthographic views from `dirs` directions: how many pixels of each face are nearest to the viewer with their back. A closed, rightly
    wound model has none. Returns one count array per item (length of its F). Views from below the ground are left out when ground is set."""
    c = ctx(); m = _C['m']; V = []; ids = []; n = 0
    for it in items: X = _X(it); V.append((it['V'] @ X[:3, :3].T + X[:3, 3])[it['F']].reshape(-1, 3)); ids.append(n); n += len(it['F'])
    V = np.vstack(V).astype(np.float32); F = np.repeat(np.arange(n), 3).astype(np.float32)[:, None]; b = c.buffer(np.hstack([V, F]).astype(np.float32).tobytes())
    p = c.program(vertex_shader='#version 330\nin vec3 p; in float f; uniform mat4 M; flat out float k; void main(){k=f; gl_Position=M*vec4(p,1);}',
                  fragment_shader='#version 330\nflat in float k; out float o; void main(){o=gl_FrontFacing?-1.0:k+1.0;}')
    ct = c.texture((size, size), 1, dtype='f4'); fb = c.framebuffer([ct], c.depth_renderbuffer((size, size))); va = c.vertex_array(p, [(b, '3f 1f', 'p', 'f')])
    lo, hi = V.min(0), V.max(0); cnt = np.zeros(n, int); seen = 0
    i = np.arange(dirs) + 0.5; z = 1 - 2 * i / dirs; a = np.pi * (1 + 5 ** 0.5) * i; r = np.sqrt(1 - z * z); c.front_face = 'ccw'
    for d in np.stack([r * np.cos(a), r * np.sin(a), z], 1):
        if ground is not None and d[2] < -0.05: continue
        fb.use(); fb.clear(0, 0, 0, 0, depth=1.0); c.enable_only(m.DEPTH_TEST); p['M'].write(mbytes(ortho(d, lo, hi))); va.render(m.TRIANGLES)
        q = np.frombuffer(ct.read(), np.float32); seen += int((q != 0).sum()); k = q[q > 0].astype(int) - 1; cnt += np.bincount(k, minlength=n)
    for x in (b, p, fb.depth_attachment, ct, fb, va): x.release()
    c.enable_only(m.NOTHING); return [cnt[a_:a_ + len(it['F'])] for a_, it in zip(ids, items)], seen
