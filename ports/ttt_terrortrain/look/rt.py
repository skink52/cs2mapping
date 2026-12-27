"""small numba ray caster for looks before a build (no GPU needed): textured, lamps with shadows, normal+roughness."""
import sys,os,re,pickle,math
sys.path.insert(0,'D:/work/terrortrain/tools')
import numpy as np, numba as nb
from PIL import Image
nb.set_num_threads(8)
import stock
SKIP=('materials/tools/','tools_')
def vm_params(f):
    t=open(f,encoding='utf-8',errors='replace').read()
    return dict((k,x) for k,x in re.findall(r'^\s*"?([\w.]+)"?\s+"([^"]*)"',t,re.M))
def vec(s):
    m=re.match(r'\[([^\]]+)\]',s or ''); return [float(x) for x in m.group(1).split()] if m else None
def load(p,A,mode,S=1024):
    if not p or 'default' in p: return None
    f=A+'/'+p.replace('\\','/')
    if not os.path.exists(f): return None
    im=Image.open(f).convert(mode); s=min(S,max(im.size)); return np.asarray(im.resize((s,s),Image.BOX if im.size[0]>s else Image.BILINEAR))
CACHE={}
def mat(m,A):
    """-> colour(srgb u8 S,S,4) , normal S,S,3 or None, rough array/None, rough const, metal const"""
    if (m,A) in CACHE: return CACHE[m,A]
    A=A if os.path.exists(A+'/'+m) else 'D:/work/terrortrain/src/addon'; f=A+'/'+m; col=nor=rou=None; rc=.7; mc=0.
    try:
        if os.path.exists(f):
            p=vm_params(f); c=p.get('TextureColor') or p.get('TextureColor1') or p.get('TextureColorA')
            col=load(c,A,'RGB'); v=vec(c) if col is None else None
            if v: col=np.full((8,8,3),[min(255,int(255*x)) for x in v[:3]],np.uint8)
            a=load(p.get('TextureTranslucency') or p.get('TextureAlphaTestReference'),A,'L')
            t=vec(p.get('g_vColorTint')); 
            if t and col is not None: col=(col*np.array(t[:3])).clip(0,255).astype(np.uint8)
            if a is not None:
                a=np.asarray(Image.fromarray(a).resize(col.shape[1::-1])); col=np.dstack([col,a])
            nor=load(p.get('TextureNormal'),A,'RGB'); r=p.get('TextureRoughness'); rou=load(r,A,'L'); v=vec(r)
            if v: rc=v[0]
            me=p.get('TextureMetalness'); v=vec(me); mc=v[0] if v else mc
        else:
            q=stock.dec(stock.pick(m[:-5])[0]).convert('RGB'); s=min(1024,max(q.size)); col=np.asarray(q.resize((s,s),Image.BOX))
    except Exception as e: print('mat',m,e)
    if col is None: col=np.full((8,8,3),128,np.uint8)
    if col.shape[2]==3: col=np.dstack([col,np.full(col.shape[:2],255,np.uint8)])
    CACHE[m,A]=(col,nor,rou,rc,mc); return CACHE[m,A]
def build(T):
    lo=T.min(1);hi=T.max(1);c=(lo+hi)/2; n=len(T); order=np.arange(n); nodes=[]
    st=[(0,n,-1,0)]
    while st:
        a,b,par,side=st.pop(); ix=order[a:b]; L=lo[ix].min(0); H=hi[ix].max(0); k=len(nodes); nodes.append([*L,*H,a,b,-1])
        if par>=0 and side: nodes[par][8]=k
        if b-a>6:
            ax=int(np.argmax(c[ix].max(0)-c[ix].min(0))); m=(a+b)//2; order[a:b]=ix[np.argpartition(c[ix,ax],m-a)]; nodes[k][7]=-1
            st.append((m,b,k,1)); st.append((a,m,k,0))
    return np.array(nodes,float),order
SUN=np.array([.5567,.6634,.5]); SC=np.array([3.4,3.1,2.4])
@nb.njit(fastmath=True)
def hit(o,d,N,V0,E1,E2,UV,MI,tex,off,wh,tmax,front):
    best=tmax;bi=-1;bu=0.;bv=0.; st=np.empty(64,np.int64);sp=1;st[0]=0
    ix=1/d[0] if abs(d[0])>1e-9 else 1e18; iy=1/d[1] if abs(d[1])>1e-9 else 1e18; iz=1/d[2] if abs(d[2])>1e-9 else 1e18
    while sp:
        sp-=1;k=st[sp]; n=N[k]
        a=(n[0]-o[0])*ix;b=(n[3]-o[0])*ix; t0=min(a,b);t1=max(a,b)
        a=(n[1]-o[1])*iy;b=(n[4]-o[1])*iy; t0=max(t0,min(a,b));t1=min(t1,max(a,b))
        a=(n[2]-o[2])*iz;b=(n[5]-o[2])*iz; t0=max(t0,min(a,b));t1=min(t1,max(a,b))
        if t1<max(t0,0) or t0>best: continue
        if n[7]>=0:
            for i in range(int(n[6]),int(n[7])):
                e1=E1[i];e2=E2[i]
                px=d[1]*e2[2]-d[2]*e2[1];py=d[2]*e2[0]-d[0]*e2[2];pz=d[0]*e2[1]-d[1]*e2[0]
                det=e1[0]*px+e1[1]*py+e1[2]*pz
                if (front and det<1e-9) or abs(det)<1e-9: continue
                s0=o[0]-V0[i,0];s1=o[1]-V0[i,1];s2=o[2]-V0[i,2]; u=(s0*px+s1*py+s2*pz)/det
                if u<0 or u>1: continue
                q0=s1*e1[2]-s2*e1[1];q1=s2*e1[0]-s0*e1[2];q2=s0*e1[1]-s1*e1[0]; v=(d[0]*q0+d[1]*q1+d[2]*q2)/det
                if v<0 or u+v>1: continue
                t=(e2[0]*q0+e2[1]*q1+e2[2]*q2)/det
                if t>.05 and t<best:
                    m=MI[i]; w=wh[m,0];h=wh[m,1]
                    if wh[m,2]:
                        tu=UV[i,0]*(1-u-v)+UV[i,2]*u+UV[i,4]*v; tv=UV[i,1]*(1-u-v)+UV[i,3]*u+UV[i,5]*v
                        x=int((tu%1.)*w)%w;y=int((tv%1.)*h)%h
                        if tex[off[m]+y*w+x,3]<128: continue
                    best=t;bi=i;bu=u;bv=v
        else:
            st[sp]=int(n[8]);sp+=1;st[sp]=k+1;sp+=1
    return best,bi,bu,bv
@nb.njit(parallel=True,fastmath=True)
def render(W,H,o,F,Rr,Uu,fx,fy,N,V0,E1,E2,UV,TN,TT,TB,MI,tex,off,wh,ntex,noff,nwh,rtex,roff,rwh,rc,mc,LP,LC,sky,amb,seed):
    out=np.zeros((H,W,3)); ids=np.full((H,W),-1)
    for y in nb.prange(H):
        for x in range(W):
            a=((x+.5)/W*2-1)*fx;b=(1-(y+.5)/H*2)*fy
            d=F+Rr*a+Uu*b; d=d/np.sqrt((d*d).sum())
            t,i,u,v=hit(o,d,N,V0,E1,E2,UV,MI,tex,off,wh,1e6,True)
            if i<0:
                out[y,x]=sky; continue
            ids[y,x]=i; m=MI[i]; p=o+d*t
            tu=UV[i,0]*(1-u-v)+UV[i,2]*u+UV[i,4]*v; tv=UV[i,1]*(1-u-v)+UV[i,3]*u+UV[i,5]*v
            w=wh[m,0];h=wh[m,1]; X=(tu%1.)*w-.5;Y=(tv%1.)*h-.5; x0=int(np.floor(X));y0=int(np.floor(Y));fxx=X-x0;fyy=Y-y0
            c=np.zeros(3)
            for (dx,dy,ww) in ((0,0,(1-fxx)*(1-fyy)),(1,0,fxx*(1-fyy)),(0,1,(1-fxx)*fyy),(1,1,fxx*fyy)):
                q=tex[off[m]+((y0+dy)%h)*w+(x0+dx)%w]
                for k in range(3): c[k]+=ww*(q[k]/255.)**2.2
            n=TN[i].copy()
            if nwh[m,0]>0:
                w2=nwh[m,0];q=ntex[noff[m]+(int((tv%1.)*w2)%w2)*w2+int((tu%1.)*w2)%w2]
                a1=q[0]/127.5-1;b1=q[1]/127.5-1;c1=max(q[2]/127.5-1,.1); n=TT[i]*a1+TB[i]*b1+n*c1; n=n/np.sqrt((n*n).sum())
            r=rc[m]
            if rwh[m,0]>0:
                w2=rwh[m,0]; r=rtex[roff[m]+(int((tv%1.)*w2)%w2)*w2+int((tu%1.)*w2)%w2]/255.
            r=max(r,.08); al=r*r; me=mc[m]
            if me<0:
                for k in range(3): out[y,x,k]=c[k]*2.2
                continue
            up=.65+.35*n[2]; res=np.zeros(3)
            for k in range(3): res[k]=c[k]*amb[k]*up
            ns=(n*SUN).sum()
            if ns>0:
                t2,j,_,_=hit(p+TN[i]*.3,SUN,N,V0,E1,E2,UV,MI,tex,off,wh,5000.,True)
                if j<0 or wh[MI[j],3]:
                    for k in range(3): res[k]+=c[k]*SC[k]*ns
            for l in range(len(LP)):
                L=LP[l]-p; dd=np.sqrt((L*L).sum()); 
                if dd>700: continue
                L=L/dd; nl=(n*L).sum()
                if nl<=0 or (TN[i]*L).sum()<=0: continue
                t2,j,_,_=hit(p+TN[i]*.3,L,N,V0,E1,E2,UV,MI,tex,off,wh,dd-14,True)
                if j>=0 and wh[MI[j],3]==0: continue
                hv=L-d; hv=hv/np.sqrt((hv*hv).sum()); nh=max((n*hv).sum(),0); D=al*al/(3.14*((nh*nh*(al*al-1)+1)**2)); fr=.04+.96*(1-max((hv*L).sum(),0))**5
                sp=min(D*.25/max(-(d*n).sum(),.1),40)
                E=100./(12.57*max(dd*dd,400))*nl*30
                for k in range(3):
                    f0=fr*(1-me)+me*c[k]; res[k]+=LC[l,k]*E*(c[k]*(1-me)+f0*sp)
            out[y,x]=res
    return out,ids
class Scene:
    def __init__(s,pkl,A,over=None,skiptools=True):
        R,E=pickle.load(open(pkl,'rb')); s.E=E; T=[];U=[];M=[];FI=[]; mats=[]
        ix={}
        for fi,(c,f,m,o,P,uv) in enumerate(R):
            cn=E[o][4].get('classname','') if o>=0 else ''
            if any(x in m for x in SKIP) or cn.startswith('trigger') or 'volume' in cn: continue
            m=(over or {}).get(m,m)
            if m not in ix: ix[m]=len(mats); mats.append(m)
            for k in range(1,len(P)-1): T.append((P[0],P[k],P[k+1]));U.append((*uv[0],*uv[k],*uv[k+1]));M.append(ix[m]);FI.append(fi)
        T=np.array(T,float);U=np.array(U,float);M=np.array(M);s.R=R
        s.N,od=build(T); T=T[od];s.UV=U[od];s.MI=M[od];s.FI=np.array(FI)[od];s.mats=mats
        s.V0=T[:,0].copy();s.E1=T[:,1]-T[:,0];s.E2=T[:,2]-T[:,0]; n=np.cross(s.E1,s.E2); s.TN=n/np.maximum(np.linalg.norm(n,axis=1),1e-9)[:,None]
        # tangents
        d1=s.UV[:,2:4]-s.UV[:,0:2];d2=s.UV[:,4:6]-s.UV[:,0:2];de=d1[:,0]*d2[:,1]-d2[:,0]*d1[:,1];de=np.where(abs(de)<1e-12,1e-12,de)
        t=(s.E1*d2[:,1:2]-s.E2*d1[:,1:2])/de[:,None]; b=-(s.E2*d1[:,0:1]-s.E1*d2[:,0:1])/de[:,None]
        nz=lambda v:v/np.maximum(np.linalg.norm(v,axis=1),1e-9)[:,None]; s.TT=nz(t);s.TB=nz(b)
        ct=[];nt=[];rt=[];s.off=[];s.wh=[];s.noff=[];s.nwh=[];s.roff=[];s.rwh=[];s.rc=[];s.mc=[];a=bb=cc=0
        for m in mats:
            col,nor,rou,rc,mc=mat(m,A); h,w=col.shape[:2]; ct.append(col.reshape(-1,4));s.off.append(a);a+=w*h
            glass='glass' in m and 'terrortrain/glass' not in m; s.wh.append((w,h,int((col[...,3]<128).any()) or int(glass),int(glass or 'opal' in m)))
            if glass: ct[-1]=ct[-1].copy(); ct[-1][:,3]=0
            if nor is not None: nt.append(nor.reshape(-1,3));s.noff.append(bb);bb+=nor.shape[0]**2;s.nwh.append((nor.shape[0],))
            else: s.noff.append(0);s.nwh.append((0,))
            if rou is not None: rt.append(rou.reshape(-1));s.roff.append(cc);cc+=rou.shape[0]**2;s.rwh.append((rou.shape[0],))
            else: s.roff.append(0);s.rwh.append((0,))
            s.rc.append(rc);s.mc.append(-1. if 'opal' in m else mc)
        s.tex=np.concatenate(ct);s.ntex=np.concatenate(nt or [np.zeros((1,3),np.uint8)]);s.rtex=np.concatenate(rt or [np.zeros(1,np.uint8)])
        for k in('off','wh','noff','nwh','roff','rwh','rc','mc'): setattr(s,k,np.array(getattr(s,k)))
        LP=[];LC=[]
        for e in E:
            if e[4].get('classname') in('light_omni2','light_barn'):
                LP.append(e[1]);c=np.array([float(x) for x in e[4]['color'].split()[:3]])/255; LC.append(c**2.2*float(e[4].get('brightness_lumens',100)))
        s.LP=np.array(LP,float);s.LC=np.array(LC,float)
    def view(s,eye,pitch,yaw,W=640,H=360,fov=90,ev=1.,amb=(.05,.05,.055),sky=(.35,.42,.5)):
        p,y=math.radians(pitch),math.radians(yaw); F=np.array([math.cos(p)*math.cos(y),math.cos(p)*math.sin(y),-math.sin(p)]);R=np.array([math.sin(y),-math.cos(y),0.]);U=np.cross(R,F)
        fx=math.tan(math.radians(fov)/2)
        o,ids=render(W,H,np.array(eye,float),F,R,U,fx,fx*H/W,s.N,s.V0,s.E1,s.E2,s.UV,s.TN,s.TT,s.TB,s.MI,s.tex,s.off,s.wh,s.ntex,s.noff,s.nwh,s.rtex,s.roff,s.rwh,s.rc,s.mc,s.LP,s.LC,np.array(sky),np.array(amb),1)
        c=o*ev; c=c/(1+c*.35); s.ids=ids
        return Image.fromarray((np.clip(c,0,1)**(1/2.2)*255).astype(np.uint8))
