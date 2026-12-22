"""Mud for tools/patch_look.py. Every strip end that would stand open tapers to the ground and goes under it (tested, repeated until none is left); a strip is split where the floor
steps; mud never covers a small prop, a crate top or a duckboard; collars stay below the top of what they surround.
Mud banks against wall feet and round trunks / crates, as opaque ground: same material layer, same planar uv (x/256, -y/256) and the same vertex paint as the floor under them,
so the colour cannot differ; the outer edge dips under the floor (no alpha, no z-fight), the inner edge goes into the wall. G: look_lib.ground(map), dict(z=f(x,y), tint=f(x,y), blend=f(x,y)). 22 Dec 2026. AI-generated (Claude) for skink52."""
import math,collections
import numpy as np
from look_lib import Zs,h01,key,rot,placed
def noise(t,seed,per):
    a=math.floor(t/per); f=t/per-a; f=f*f*(3-2*f); return h01(seed,a)*(1-f)+h01(seed,a+1)*f
SMALL=('tl_planks','tl_bucket','tl_bagpile','tl_tins','helmet','casings','tl_tools','field_telephone','shell_pile','tl_mess','tl_lantern','tl_wirereel','crate_medical')
#      share of depth out, share of height, darkness (1 = the floor's own tint), wetness
ROW=((-0.16,1.00,.55,.90),(0.10,.78,.62,.85),(0.34,.40,.74,.75),(0.64,.13,.90,.55),(1.0,None,1.0,.35))
def vert(G,x,y,z,dark,wet,ox=0.0,oy=0.0,rise=0.0):
    """uv unfolded up the slope (rise), so the steep inner side does not smear; at the outer edge it is the floor's own uv"""
    t=G['tint'](x,y)*dark; return (x,y,z,t,G['blend'](x,y),wet,(x-ox*rise)/256.0,-(y-oy*rise)/256.0)
_O={}
TAPER=22.0
def prepare(props):
    """surface lookups of the real meshes: boards (mud stays under their tops), small props (mud stays at their feet), walls (what closes a strip end)"""
    g=dict(board=[],small=[],wall=[],round=[])
    for p in props:
        b=p['model'].split('/')[-1]
        if not -170<p['o'][2]<200: continue
        k='board' if 'duckboard' in b else 'wall' if b.startswith(('revet_','firestep','sandbag_','shelter','ladder')) else 'round' if b.startswith(('stump_','tree_shattered','crate_','tl_barrel')) else 'small' if any(q in p['model'] for q in SMALL) else None
        if not k: continue
        A=placed(p)
        if A is None: continue
        g[k].append(A)
        if k=='round' and b.startswith('crate_'): g['small'].append(A)
    for k,v in g.items(): _O[k]=Zs(np.concatenate(v))
def lid(x,y,z,zf):
    """height clamped under what lies there"""
    for k,lo in (('board',-.9),('small',1.2)):
        q,_=_O[k].at(x,y); q=q[(q>zf-2)&(q<zf+40)] if len(q) else q
        if not len(q): continue
        z=min(z,q.max()-.9) if k=='board' else min(z,zf+.35)
    return z
def floor_line(G,c,al,out,L,step=9.0):
    n=max(2,int(round(2*L/step))); ts=np.linspace(-L,L,n+1); return ts,[G['z'](c[0]+al[0]*t+out[0]*9,c[1]+al[1]*t+out[1]*9) for t in ts]
def strip(G,c,al,out,L,seed,H0,D0,ta,tb,near,ts,zs):
    """one wall piece over the columns ts (floor heights zs); ta / tb: that end tapers to nothing"""
    V=[]; s0=(c[0]*abs(al[0])+c[1]*abs(al[1])); sg=1.0 if al[0]*abs(al[0])+al[1]*abs(al[1])>0 else -1.0; ln=min(TAPER,(ts[-1]-ts[0])*.6)
    for t,zf in zip(ts,zs):
        s=s0+sg*t; k=noise(s,seed,46)*.6+noise(s,seed+1,17)*.4; k=max(0.0,(k-.16)/.84)
        H=H0*(.18+1.15*k*k*1.25); D=D0*(.55+.65*noise(s,seed+2,38)); e=1.0
        if ta: e=min(e,(t-ts[0])/ln)
        if tb: e=min(e,(ts[-1]-t)/ln)
        x,y=c[0]+al[0]*t,c[1]+al[1]*t
        for q in near:
            if math.dist((x+out[0]*8,y+out[1]*8),q)<20: e=min(e,max(.30,0) if e>.3 else e)
        e=max(0.0,e); e=e*e*(3-2*e); H*=e; D*=.45+.55*e; col=[]
        for d,h,dk,w in ROW:
            px,py=x+out[0]*D*d,y+out[1]*D*d
            z0=zf if d<.4 else G['z'](px,py)
            if h is None or e<=0: z=z0-1.6
            else: z=lid(px,py,z0+.35*min(1,e*4)+H*h+(.8*noise(px+py,seed+5,7)*e if .05<d<.9 else 0),z0)
            col.append(vert(G,px,py,z,dk+(1-dk)*(1-e)*.7,w,out[0],out[1],.85*H*(h or 0)))
        V.append(col)
    m=len(ROW); Fq=[(i*m+j,i*m+j+1,(i+1)*m+j+1,(i+1)*m+j) for i in range(len(V)-1) for j in range(m-1)]
    return [v for col in V for v in col],orient([v for col in V for v in col],Fq)
def open_ends(G,pc,info):
    """info: per piece None or (key a, key b). -> keys of the ends that stand open 1.5 u past them"""
    T=[]; own=[]
    for i,(V,F,_) in enumerate(pc):
        P=[v[:3] for v in V]
        for f in F: T+=[[P[f[0]],P[f[1]],P[f[2]]],[P[f[0]],P[f[2]],P[f[3]]]]; own+=[i,i]
    mud=Zs(np.array(T)); own=np.array(own); m=len(ROW); r=set()
    for i,(V,F,_) in enumerate(pc):
        if not info[i]: continue
        nc=len(V)//m
        for k,c,nb in((info[i][0],0,1),(info[i][1],nc-1,nc-2)):
            v=np.array([V[c*m+j][:3] for j in range(m)]); d=(v-np.array([V[nb*m+j][:3] for j in range(m)]))[:,:2].mean(0); d/=np.linalg.norm(d)+1e-9
            for j in range(1,m-1):
                for t in(0,.5):
                    P=v[j]*(1-t)+v[j+1]*t; g=G['z'](P[0],P[1])
                    if P[2]-g<.8: continue
                    x,y=P[0]+d[0]*1.5,P[1]+d[1]*1.5; z,I=mud.at(x,y); z=z[own[I]!=i] if len(z) else z; w,_q=_O['wall'].at(x,y)
                    if len(z) and z.max()>P[2]-1.0 or len(w) and w.max()>P[2]-.5 and w.min()<g+14: continue
                    r.add(k)
    return r
def orient(V,F):
    o=[]
    for f in F:
        P=np.array([V[i][:3] for i in f]); n=np.cross(P[1]-P[0],P[2]-P[0])+np.cross(P[2]-P[0],P[3]-P[0]); o.append(tuple(f) if n[2]>=0 else tuple(f[::-1]))
    return o
def lid2(x,y,z,zf):
    q,_=_O['board'].at(x,y); q=q[(q>zf-2)&(q<zf+40)] if len(q) else q; return min(z,q.max()-.9) if len(q) else z
def ring(G,o,R,rr,seed,H0,D0,n=18):
    """rr(dir)->radius of the object in its own axes"""
    V=[]; F=[]; m=len(ROW)
    for i in range(n):
        a=2*math.pi*i/n; d=np.array([math.cos(a),math.sin(a)]); w=R[:2,:2]@d; w/=np.linalg.norm(w); r=rr(d)
        k=h01(seed,i)*.5+h01(seed,(i//3)*3)*.5; H=H0*(.35+.9*k); D=D0*(.65+.6*k)
        q,_i=_O['round'].at(o[0]+w[0]*r*.86,o[1]+w[1]*r*.86); g0=G['z'](o[0]+w[0]*r,o[1]+w[1]*r); H=min(H,max(0.0,(q.max()-g0)*.45)) if len(q) else 0.0
        for dd,h,dk,wt in ROW:
            x,y=o[0]+w[0]*(r+D*dd),o[1]+w[1]*(r+D*dd); z=G['z'](x,y); z=z-1.6 if h is None or H<.4 else lid2(x,y,z+.35+H*h,z)
            V.append(vert(G,x,y,z,min(1,dk*1.12),wt*.6,w[0],w[1],.85*H*(h or 0)))
    if max(v[2] for v in V)-min(v[2] for v in V)>34: return [],[]
    for i in range(n):
        for j in range(m-1): F.append((i*m+j,i*m+j+1,((i+1)%n)*m+j+1,((i+1)%n)*m+j))
    return V,orient(V,F)
BOX=dict(crate_long=(25,10),crate_german=(21,11),crate_shells=(18,9),crate_medical=(18,11),tl_barrel=(11,11))
def build(G,props,users):
    """props: dicts model,o,a,s,vg,cls. -> [(verts,quads,why)], counts"""
    pieces=[]; cnt=collections.Counter(); W=[]; jobs=[]
    for p in props:
        b=p['model'].split('/')[-1][:-5]
        if p['cls']!='prop_static' or p['o'][2]<-150 or p['o'][2]>200: continue
        if b.startswith('revet_') or b=='firestep':
            R=rot(p['a']); o=np.array(p['o']); out=(R@np.array([0,-1.0,0]))[:2]; out/=np.linalg.norm(out); al=(R@np.array([1.0,0,0]))[:2]; al/=np.linalg.norm(al)
            L=(64 if '128' in b else 32)*p['s'][0]; yf=33.5 if b=='firestep' else 3.5; W.append(dict(b=b,p=p,o=o,out=out,al=al,L=L,c=o[:2]+out*yf*p['s'][1]))
    st=[w for w in W if w['b']=='firestep']; ends=[(i,w['c']+w['al']*s*w['L']) for i,w in enumerate(W) for s in(-1,1)]
    small=[p['o'][:2] for p in props if any(k in p['model'] for k in SMALL) and p['o'][2]>-150]
    for i,w in enumerate(W):
        if users(w['p']['model'],w['p']['vg'],w['p']['o']): cnt['left: wall of skink52']+=1; continue
        if w['b']!='firestep' and any(abs(np.dot(q['c']-w['c'],w['al']))<w['L']-4 and 0<np.dot(q['c']-w['c'],w['out'])<44 and np.dot(q['out'],w['out'])>.9 for q in st): cnt['left: behind a fire step']+=1; continue
        zf=G['z'](*(w['c']+w['out']*9)); 
        if abs(zf-w['o'][2])>24: cnt['left: floor not at the wall foot']+=1; continue
        oa,ob=[not any(j!=i and math.dist(e,w['c']+w['al']*s*w['L'])<26 for j,e in ends) for s in(-1,1)]
        near=[q for q in small if math.dist(q,w['c'])<w['L']+30]
        fs=w['b']=='firestep'
        ts,zs=floor_line(G,w['c'],w['al'],w['out'],w['L']); a=0
        for k in range(1,len(ts)+1):                                          # split where the floor steps
            if k==len(ts) or abs(zs[k]-zs[k-1])>9:
                if k-a>=3: jobs.append(dict(w=w,fs=fs,near=near,ts=ts[a:k],zs=zs[a:k],ta=oa if a==0 else True,tb=ob if k==len(ts) else True,i=len(jobs)))
                elif a or k<len(ts): cnt['left: sliver at a floor step']+=1
                a=k
    for it in range(8):
        pieces=[]; info=[]
        for q in jobs:
            w=q['w']; V,F=strip(G,w['c'],w['al'],w['out'],w['L'],11,9.0 if q['fs'] else 12.0,15.0 if q['fs'] else 19.0,q['ta'],q['tb'],q['near'],q['ts'],q['zs'])
            pieces.append((V,F,'foot of %s'%w['b'])); info.append((None if q['ta'] else (q['i'],'ta'),None if q['tb'] else (q['i'],'tb')))
        bad=open_ends(G,pieces,info)-{None}
        if not bad: break
        for i,k in bad: jobs[i][k]=True; cnt['ends closed by a taper']+=1
    cnt['passes']=it+1; cnt['wall strips']=len(pieces)
    for p in props:
        b=p['model'].split('/')[-1][:-5]; o=p['o']
        if p['cls']!='prop_static' or not -150<o[2]<200 or abs(o[0])>4300 or not b.startswith(('stump_','tree_shattered','crate_','tl_barrel')): continue
        if users(p['model'],p['vg'],o): cnt['left: prop of skink52']+=1; continue
        if abs(o[2]-G['z'](o[0],o[1]))>14 and b.startswith(('crate','tl_')) or abs(o[2]-G['z'](o[0],o[1]))>26: cnt['left: not on the ground']+=1; continue
        tr=b.startswith(('stump','tree')); r=dict(stump_a=17,stump_b=15,stump_burnt=22).get(b,19)*p['s'][0]*.82
        e=BOX.get(b,(18,10)); rr=(lambda d,r=r:r) if tr else (lambda d,e=e,s=p['s'][0]:min(e[0]/max(abs(d[0]),1e-6),e[1]/max(abs(d[1]),1e-6))*s*.97)
        V,F=ring(G,o,rot(p['a']),rr,key(o),8.0 if tr else 3.6,24.0 if tr else 11.0,18 if tr else 16)
        if F: pieces.append((V,F,'collar of %s'%b)); cnt['collars']+=1
    return pieces,cnt
