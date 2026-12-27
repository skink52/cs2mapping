"""look.py <in.vmap> <out.vmap>: the look pass on ttt_terrortrain: materials, profiles, frames, curtains, lamps, carpets, overlays, light, probes.
Adds only things without collision; no entity that plays is touched. AI-generated (Claude)."""
import sys,math,os,json,copy,collections
sys.path.insert(0,'C:/source1/cs2mapping/create'); sys.path.insert(0,'D:/work/terrortrain/tools')
import numpy as np, dmx, vmaplib, vmesh
from dmx import *
ST='D:/work/terrortrain/stage'; T='materials/terrortrain/'; G='look'
def M(n): return T+n+'.vmat'
PX=dict(door_l=(1024,2048),door_r=(1024,2048),glass=(1024,1024),mahogany=(1024,2048),runner=(1024,2048),wainscot=(2048,1024),mahogany_trim=(1024,512),brass=(512,512),iron=(512,512),ivory=(1024,1024),steel=(1024,1024),greensmall=(1024,1024),leather=(1024,1024),velvet_red=(512,512),velvet_green=(512,512),opal=(64,64),poster_a=(1024,1536),poster_b=(1024,1536),timetable=(1024,1024),linemap=(2048,512))
def px(m):
    if m in UP: return tuple(UP[m])
    n=os.path.basename(m)[:-5]; return PX.get(n,(2048,2048))
MAP={'wood/infdoorc':'door_l','wood/infdoora':'door_r','wood/wooddoor014a':'door_l','vehicle/metaltrain002d':'ceiling','de_chateau/wall01b':'damask_cream','de_chateau/wall02b':'damask_red','de_chateau/wall03b':'damask_blue','de_chateau/wall04pnl':'panelling','de_chateau/interiortile03':'marble','wood/offdesktop':'mahogany','metal/metalfloor001a':'tread','de_piranesi/woodfloor02':'parquet','metal/metalwall021b_plain':'corr_red','de_train/train_officetile_01':'deck','metal/metalwall005b':'riveted_grey','tile/tilefloor021a':'slabs','wood/infwoodfloor007a':'planks','props/metalstainless01':'steel','concrete/concwsnow01':'frost','metal/proddoora':'riveted_green','metal/offgaragedr':'shutter','metal/metalfloor010a':'tread_rusty','tile/tilewall006b':'whitetile','tile/tilefloor001a':'checker','metal/metalfloor003a':'riveted_dark','tile/tilefloor019a':'greentile','tile/tilefloor008a':'greensmall','wood/woodwall016a':'veneer','de_nuke/nuke_metalfloor_01':'tread','vehicle/rubbertrainfloor001a':'tread','wood/offdra':'mahogany','metal/metalfloor002a':'tread','glass/glasswindowbreak070a':'glass','metal/metalstair004b':'tread','metal/metalhull003a':'ivory'}
MAP={'materials/%s.vmat'%k:M(v) for k,v in MAP.items()}
FLOORS=(-49.,74.); FANCY=(-1352.,2850.)
def lmul(a,b): return [x*y for x,y in zip(a,b)]
def streams(md,k): return {s.name.split(':')[0]:s for s in md.get(k).get('streams')}
def nrm(P): q=np.roll(P,-1,0); n=np.cross(P-P[0],q-P[0]).sum(0); a=np.linalg.norm(n); return n/max(a,1e-9),a/2
def rot(a):
    p,y,r=[math.radians(x) for x in a]; cp,sp,cy,sy,cr,sr=math.cos(p),math.sin(p),math.cos(y),math.sin(y),math.cos(r),math.sin(r)
    return np.array([[cp*cy,sr*sp*cy-cr*sy,cr*sp*cy+sr*sy],[cp*sy,sr*sp*sy+cr*cy,cr*sp*sy-sr*cy],[-sp,sr*cp,cr*cp]])
def ang(m):
    """QAngle of a matrix with columns forward, left, up"""
    f,l,u=m[:,0],m[:,1],m[:,2]; h=math.hypot(f[0],f[1])
    if h>1e-6: return (math.degrees(math.atan2(-f[2],h)),math.degrees(math.atan2(f[1],f[0])),math.degrees(math.atan2(l[2],u[2])))
    return (math.degrees(math.atan2(-f[2],h)),math.degrees(math.atan2(-l[0],l[1])),0.)
def tree(e,owner=None):
    for c in e.get('children') or []:
        o=c if c.type=='CMapEntity' else owner
        yield c,o; yield from tree(c,o)
class Mesh:
    def __init__(s,c):
        s.c=c; md=s.md=c.get('meshData'); g=md.get; s.mats=g('materials'); V=streams(md,'vertexData')['position'].get('data'); s.fv=streams(md,'faceVertexData'); s.fd=streams(md,'faceData'); s.uv=s.fv['texcoord'].get('data')
        o=np.array(c.get('origin'),float); R=rot(c.get('angles')); sc=np.array(c.get('scales'),float); s.o,s.R=o,R; s.F=[]
        fei,evi,nxt,vdi,fdi,evd=(g(k) for k in('faceEdgeIndices','edgeVertexIndices','edgeNextIndices','vertexDataIndices','faceDataIndices','edgeVertexDataIndices')); W=(np.array(V,float)*sc)@R.T+o
        for f,he in enumerate(fei):
            h=he; I=[];K=[]
            while True:
                I.append(vdi[evi[h]]);K.append(evd[h]);h=nxt[h]
                if h==he: break
            s.F.append((fdi[f],K,W[I]))
    def mat(s,i): return s.mats[s.fd['materialindex'].get('data')[i]].lower()
    def setmat(s,i,m,old,uv=None,K=None,P=None):
        """face data i gets material m; uv: new texture coordinates (repeats) per corner"""
        L=s.mats
        if m not in L: L.append(m)
        s.fd['materialindex'].get('data')[i]=L.index(m); sc=s.fd['textureScale'].get('data'); AU=s.fd['textureAxisU'].get('data'); AV=s.fd['textureAxisV'].get('data'); w,h=px(m)
        if uv is None:
            a,b=OLD(old); sc[i]=(sc[i][0]*a/w,sc[i][1]*b/h); AU[i]=(*AU[i][:3],AU[i][3]*w/a); AV[i]=(*AV[i][:3],AV[i][3]*h/b)
        else:
            for k,q in zip(K,uv): s.uv[k]=(float(q[0]),float(q[1]))
            loc=(P-s.o)@s.R; U,V_,S_,O_=vmesh.fit_face_params([tuple(p) for p in loc],[tuple(q) for q in uv],(w,h)); sc[i]=tuple(map(float,S_)); AU[i]=(*map(float,U),float(O_[0])); AV[i]=(*map(float,V_),float(O_[1]))
            n,_=nrm(loc); t=np.array(U,float); t-=n*(t@n); t/=max(np.linalg.norm(t),1e-9); hand=1. if np.cross(n,t)@np.array(V_)<0 else -1.
            for k in K: s.fv['tangent'].get('data')[k]=(*map(float,t),s.fv['tangent'].get('data')[k][3])
_old={}
UP=json.load(open('D:/work/terrortrain/out/up.json')) if os.path.exists('D:/work/terrortrain/out/up.json') else {}
def OLD(m):
    if m not in _old:
        import texsize; _old[m]=texsize.size(m,'D:/work/terrortrain/src/addon',fallback=(512,512))
    return _old[m]
# ---------------------------------------------------------------- own geometry: soups merged per material and place
SOUP=collections.defaultdict(lambda:[[],[],[]])   # (mat, cell, smooth) -> verts, faces, uvs
def add(mat,vs,fs,uvs,smooth=40.,cell=None,shadows=True):
    vs=np.asarray(vs,float); c=cell or (int(vs[:,1].mean()//256),int(vs[:,2].mean()>60)); S=SOUP[mat,c,smooth,shadows]; b=len(S[0]); S[0]+=vs.tolist(); S[1]+=[[i+b for i in f] for f in fs]; S[2]+=uvs
def sweep(path,prof,nrml,mat,closed=False,tile=(64.,32.),up=None,smooth=30.,caps=True):
    """profile points (out, up) carried along a path; nrml: outward direction (or per point); mitred. The profile runs so that its faces look outward."""
    P=np.asarray(path,float); n=len(P); prof=np.asarray(prof,float); segs=n if closed else n-1; D=[(P[(i+1)%n]-P[i]) for i in range(segs)]; Ln=[np.linalg.norm(d) for d in D]; D=[d/l for d,l in zip(D,Ln)]; O=np.asarray(nrml,float); rings=[]
    for i in range(n):
        a=D[i-1] if (closed or i>0) else D[0]; b=D[i%segs] if (closed or i<n-1) else D[-1]
        ua=np.cross(O,a); ub=np.cross(O,b); m=ua+ub; m/=np.linalg.norm(m); m/=max(m@ub,.3); rings.append([P[i]+O*q[0]+m*q[1] for q in prof])
    k=len(prof); L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(prof,axis=0),axis=1))]; s0=0.
    for j in range(segs):
        A=np.array(rings[j]);B=np.array(rings[(j+1)%n]); vs=np.r_[A,B]; fs=[];uv=[]
        for q in range(k-1): fs.append([q,k+q,k+q+1,q+1]); uv.append([(s0/tile[0],L[q]/tile[1]),((s0+Ln[j])/tile[0],L[q]/tile[1]),((s0+Ln[j])/tile[0],L[q+1]/tile[1]),(s0/tile[0],L[q+1]/tile[1])])
        n_,_=nrm(vs[fs[0]]); mid=vs[fs[0]].mean(0); inside=(A.mean(0)+B.mean(0))/2-O*.3
        if (mid-inside)@n_<0: fs=[f[::-1] for f in fs]; uv=[u[::-1] for u in uv]
        add(mat,vs,fs,uv,smooth); s0+=Ln[j]
    if caps and not closed:
        for r,dd in ((rings[0],-D[0]),(rings[-1],D[-1])):
            v=np.array(r); f=list(range(k)); n_,a=nrm(v)
            if a>.02: f=f if n_@dd>0 else f[::-1]; add(mat,v,[f],[[(v[i]@np.array([.02,.02,.02]),v[i][2]*.02) for i in f]],smooth)
def revolve(c,prof,mat,seg=20,smooth=50.,tile=16.,shadows=True,flip=False):
    """profile (r, z) round a vertical axis at c"""
    c=np.asarray(c,float); k=len(prof); vs=[];
    for i in range(seg):
        a=2*math.pi*i/seg; vs+= [(c[0]+r*math.cos(a),c[1]+r*math.sin(a),c[2]+z) for r,z in prof]
    fs=[];uv=[]
    for i in range(seg):
        j=(i+1)%seg
        for q in range(k-1):
            f=[i*k+q,j*k+q,j*k+q+1,i*k+q+1]; t=[(i/seg*4,prof[q][1]/tile),((i+1)/seg*4,prof[q][1]/tile),((i+1)/seg*4,prof[q+1][1]/tile),(i/seg*4,prof[q+1][1]/tile)]
            if prof[q][0]<1e-4: f,t=[f[0],f[2],f[3]],[t[0],t[2],t[3]]
            elif prof[q+1][0]<1e-4: f,t=f[:3],t[:3]
            fs.append(f if not flip else f[::-1]);uv.append(t if not flip else t[::-1])
    # shared axis points: weld
    va=np.round(np.array(vs),4); _,ix,inv=np.unique(va,axis=0,return_index=True,return_inverse=True); inv=inv.ravel(); add(mat,va[ix],[[int(inv[i]) for i in f] for f in fs],uv,smooth,shadows=shadows)
def rod(a,b,r,mat,seg=8):
    a,b=np.asarray(a,float),np.asarray(b,float); d=b-a; L=np.linalg.norm(d); d/=L; h=np.array([0,0,1.]) if abs(d[2])<.9 else np.array([1.,0,0]); u=np.cross(d,h);u/=np.linalg.norm(u);v=np.cross(d,u); vs=[];fs=[];uv=[]
    for e in (a,b): vs+=[e+r*(u*math.cos(2*math.pi*i/seg)+v*math.sin(2*math.pi*i/seg)) for i in range(seg)]
    for i in range(seg): j=(i+1)%seg; fs.append([i,j,seg+j,seg+i]); uv.append([(0,i/seg),(0,(i+1)/seg),(L/32,(i+1)/seg),(L/32,i/seg)])
    fs+=[list(range(seg))[::-1],[seg+i for i in range(seg)]]; uv+=[[(0,0)]*seg]*2; uv[-2:]=[[(.1*math.cos(i),.1*math.sin(i)) for i in range(seg)]]*2; add(mat,vs,fs,uv,50.)
def box(lo,hi,mat,bev=.25,tile=(64.,32.)):
    """a box with bevelled edges along its longest axis"""
    lo,hi=np.asarray(lo,float),np.asarray(hi,float); s=hi-lo; ax=int(np.argmax(s)); o=[i for i in range(3) if i!=ax]; b=min(bev,s[o].min()/3); q=[(b,0),(s[o[0]]-b,0),(s[o[0]],b),(s[o[0]],s[o[1]]-b),(s[o[0]]-b,s[o[1]]),(b,s[o[1]]),(0,s[o[1]]-b),(0,b)]; vs=[]
    for e in (0,s[ax]):
        for p in q: v=np.zeros(3); v[ax]=e; v[o[0]],v[o[1]]=p; vs.append(lo+v)
    fs=[];uv=[];l=0.; cen=(lo+hi)/2
    for i in range(8):
        j=(i+1)%8; d=math.dist(q[i],q[j]); f=[i,j,8+j,8+i]; t=[(0,l/tile[1]),(0,(l+d)/tile[1]),(s[ax]/tile[0],(l+d)/tile[1]),(s[ax]/tile[0],l/tile[1])]; l+=d; fs.append(f);uv.append(t)
    fs+=[list(range(8)),list(range(8,16))]; uv+=[[(p[0]/tile[0],p[1]/tile[1]) for p in q]]*2; vs=np.array(vs)
    for i,f in enumerate(fs):
        n_,_=nrm(vs[f])
        if n_@(vs[f].mean(0)-cen)<0: fs[i]=f[::-1]; uv[i]=uv[i][::-1]
    add(mat,vs,fs,uv,20.)
def quad(c,right,up,w,h,mat,uv=(0,0,1,1),shadows=False):
    c,r,u=map(lambda q:np.asarray(q,float),(c,right,up)); vs=[c-r*w/2-u*h/2,c+r*w/2-u*h/2,c+r*w/2+u*h/2,c-r*w/2+u*h/2]; add(mat,vs,[[0,1,2,3]],[[(uv[0],uv[3]),(uv[2],uv[3]),(uv[2],uv[1]),(uv[0],uv[1])]],None,shadows=shadows)
OVL=[]
def overlay(c,n,up,w,h,mat,uv=(0,0,1,1)): OVL.append((np.asarray(c,float),np.asarray(n,float),np.asarray(up,float),w,h,mat,uv))
def drape(x,sx,y,side,zt,zb,mat,rng):
    """a tied-back curtain: hangs from (y) outward side; pinched at 60 %"""
    nu,nv=11,8; vs=[];uv0=[]
    for j in range(nv+1):
        v=j/nv; z=zt+(zb-zt)*v; pin=math.exp(-((v-.62)/.17)**2); w=8.5*(1-.55*pin)*(1+.12*v); 
        for i in range(nu+1):
            u=i/nu; yy=y+side*(w*u-1.0*(1-pin)); d=.9+.75*math.sin(u*math.pi*2*3+.8*math.sin(3*v))*(1-.45*pin)+.35*math.sin(math.pi*u); vs.append((x+sx*max(d,.15),yy,z)); uv0.append((u*12/32,v*(zt-zb)/32))
    fs=[];uv=[]
    for j in range(nv):
        for i in range(nu):
            f=[j*(nu+1)+i,j*(nu+1)+i+1,(j+1)*(nu+1)+i+1,(j+1)*(nu+1)+i]; fs.append(f)
    n_,_=nrm(np.array(vs)[fs[0]]); 
    tot=sum(nrm(np.array(vs)[f])[0][0]*sx for f in fs)
    if tot<0: fs=[f[::-1] for f in fs]
    uv=[[uv0[i] for i in f] for f in fs]; add(mat,vs,fs,uv,80.)
    zz=zt+(zb-zt)*.62; box((min(x,x+sx*1.9),min(y,y+side*4.6),zz-.5),(max(x,x+sx*1.9),max(y,y+side*4.6),zz+.5),M('brass'),.15)
BEAD=[(0,-1.1),(.55,-1.1),(.9,-.75),(.75,-.35),(1.35,.1),(1.35,.7),(.95,1.0),(0,1.15)]
CAP=[(0,-1.0),(.5,-1.0),(.8,-.6),(1.7,-.1),(1.9,.35),(1.55,.75),(0,.95)]
FLAT=[(0,-.9),(.45,-.9),(.6,-.7),(.6,.7),(.45,.9),(0,.9)]
FRAME=[(0,0),(.55,0),(.75,.25),(.75,.7),(1.15,1.1),(1.25,1.9),(.95,2.4),(.45,2.75),(0,2.8)]
DECK=lambda P:345<P[:,1].mean()<1155 and P[:,2].min()>70
def car(y): return 'fancy' if FANCY[0]<y<FANCY[1] else 'kitchen' if -2204<y<=FANCY[0] else 'freight'
def main(src,out):
    d=dmx.DMX.load(src); vmaplib.init(d,'D:/work/terrortrain/stage'); W=d.root.get('world'); rng=np.random.default_rng(52); note=collections.Counter()
    for m in [M(k) for k in ('wainscot',)]+list(MAP.values()): vmesh.TEX_SIZE[m]=px(m)
    ents=[(c,c.get('entity_properties')) for c,o in tree(W) if c.type=='CMapEntity']; cls=lambda c:c.get('entity_properties').get('classname')
    trims=[];rails=[];glass=[];occ=[]
    for c,o in list(tree(W)):
        if c.type!='CMapMesh': continue
        ms=Mesh(c); cn=cls(o) if o is not None else 'world'
        if cn.startswith('trigger'): continue
        A=np.concatenate([P for _,_,P in ms.F]); lo,hi=A.min(0),A.max(0); fl=FLOORS[1] if lo[2]>60 else FLOORS[0]
        seat=hi[0]-lo[0]<62 and hi[1]-lo[1]<62 and hi[2]<fl+63 and fl+3<lo[2]<fl+22 and any('de_chateau/wall0' in m and 'pnl' not in m for m in ms.mats)
        for i,K,P in ms.F:
            old=ms.mat(i); new=MAP.get(old)
            if not new:
                if old in UP: ms.setmat(i,old,old)
                continue
            n,a=nrm(P); zl,zh=P[:,2].min(),P[:,2].max(); ax=1 if abs(n[0])>abs(n[1]) else 0; kind=car(P[:,1].mean()); uv=None; al=P[:,ax]*(1 if (n[0]<0 if ax==1 else n[1]>0) else -1)
            wall=abs(n[2])<.2
            if 'wall0' in old and 'chateau' in old:
                if seat: new=M('leather')
                elif wall and cn=='world' and abs(zl-fl)<1.5 and abs(zh-fl-41)<1.5: new=M('wainscot'); uv=np.c_[al/82,(fl+41-P[:,2])/41]; note['wainscot']+=1; rails.append((P,n,fl+41,kind))
                elif 'pnl' in old and wall: top=fl+104 if fl==74 else fl+104; uv=np.c_[al/128,(top-P[:,2])/92]
            elif 'metalhull003a' in old:
                if zl<-50: new=M('iron')
                elif not wall and abs(n[2])<.6 and zh-zl>8:
                    low=n[2]>0; e=P[np.abs(P[:,2]-(zh if low else zl))<.1]
                    s=(zh-P[:,2])/abs(n[2]) if abs(n[2])>.05 else P[:,2]
                    new=M('mahogany_trim' if low and kind=='fancy' else 'steel' if low and kind=='kitchen' else 'iron' if kind=='freight' else 'ivory')
                    if new==M('mahogany_trim'): uv=np.c_[al/64,(zh-P[:,2])/16*.5]
                    if len(e)==2 and cn=='world': trims.append((e,n,low,kind))
                else: new=M('mahogany_trim' if kind=='fancy' else 'steel' if kind=='kitchen' else 'iron')
            elif 'door_' in new and cn.startswith('func_door') and abs(n[2])<.2:
                a=P[:,ax]; q=np.ptp(a); full=hi[ax]-lo[ax]>30; v=(hi[2]-P[:,2])/(hi[2]-lo[2]); uv=np.c_[(a-lo[ax])/(hi[ax]-lo[ax]) if full else .055+.05*(a-a.min())/max(q,.1),v]; note['door face']+=1
            elif 'metalstainless01' in old:
                U0=np.array([ms.uv[k] for k in K])
                if kind!='kitchen' or zl<-52 or zl>188: new=M('riveted_dark'); uv=U0/4
            elif 'glasswindow' in old and abs(n[0])>.9 and a>900: glass.append((lo.copy(),hi.copy(),n[0]))
            if 'glasswindow' in old and abs(n[2])<.3 and hi[2]-lo[2]>10: q=max(hi[ax]-lo[ax],1.); uv=np.c_[(P[:,ax]-lo[ax])/q,(hi[2]-P[:,2])/(hi[2]-lo[2])]
            if new==M('mahogany_trim') and DECK(P): new=M('iron')
            ms.setmat(i,new,old,uv,K,P); note[os.path.basename(new)]+=1
        c.get('meshData')
    # ---- rails: merge collinear pieces
    def merge(items):
        g=collections.defaultdict(list)
        for (p,q,n,kind,what) in items:
            ax=1 if abs(p[1]-q[1])>abs(p[0]-q[0]) else 0; a,b=sorted((p[ax],q[ax])); g[(ax,round(p[1-ax]*2)/2,round(p[2]*2)/2,tuple(np.round(n[:2]).astype(int)),kind,what)].append((a,b))
        for (ax,o,z,n,kind,what),L in g.items():
            L.sort(); cur=list(L[0])
            for a,b in L[1:]+[(1e9,1e9)]:
                if a<=cur[1]+.6: cur[1]=max(cur[1],b)
                else:
                    if cur[1]-cur[0]>3:
                        p,q=np.zeros(3),np.zeros(3); p[ax],q[ax]=cur; p[1-ax]=q[1-ax]=o; p[2]=q[2]=z; yield p,q,np.array([n[0],n[1],0.]),kind,what
                    cur=[a,b]
    items=[]
    for e,n,low,kind in trims: items.append((e[0],e[1],np.array([np.sign(round(n[0])),np.sign(round(n[1])),0.]) ,kind,'skirt' if low else 'cove'))
    for P,n,z,kind in rails:
        e=P[np.abs(P[:,2]-z)<1.6]
        if len(e)==2 and kind=='fancy': items.append((e[0],e[1],n,kind,'dado'))
    for p,q,n,kind,what in merge(items):
        prof={'skirt':CAP,'cove':BEAD,'dado':BEAD}[what] if kind=='fancy' else FLAT; m=M('iron') if DECK(np.array([p,q])) else M('mahogany_trim') if kind=='fancy' else M('steel' if kind=='kitchen' else 'iron')
        if what=='cove': p[2]-=.6; q[2]-=.6
        if what=='skirt': p[2]+=.4;q[2]+=.4
        sweep([p,q],prof,n,m); note['rail '+what]+=1
        if what=='cove' and kind=='fancy': pp,qq=p.copy(),q.copy(); pp[2]+=1.9; qq[2]+=1.9; sweep([pp,qq],[(0,-.35),(.5,-.35),(.75,0),(.5,.35),(0,.35)],n,M('brass'),tile=(32.,8.))
    # ---- windows
    W_={}
    for lo,hi,nx in glass:
        w=lo[0]<-400; e=hi[0]>-240
        if not(w or e) or hi[1]-lo[1]<20: continue
        W_[(w,round(lo[1]),round(lo[2]))]=(lo,hi)
    wins=[]
    for (w,_,_),(lo,hi) in sorted(W_.items(),key=lambda t:t[0]):
        x,n=(-434.,np.array([1.,0,0])) if w else (-211.,np.array([-1.,0,0])); y0,y1,z0,z1=lo[1],hi[1],lo[2],hi[2]; c=2.; k=car((y0+y1)/2); wins.append((w,y0,y1,z0,z1,k))
        loop=[(x,y0+c,z0),(x,y1-c,z0),(x,y1,z0+c),(x,y1,z1-c),(x,y1-c,z1),(x,y0+c,z1),(x,y0,z1-c),(x,y0,z0+c)]
        if not w: loop=loop[::-1]
        u=np.cross(n,np.array(loop[1])-np.array(loop[0])); 
        if u[2]>0: loop=loop[::-1]
        sweep(loop,FRAME if k=='fancy' else [(a*.6,b*.8) for a,b in FRAME],n,M('mahogany_trim' if k=='fancy' else 'steel' if k=='kitchen' else 'iron'),closed=True); note['window']+=1
        if k=='fancy':
            s=n[0]; box((min(x,x+s*3.2),y0-3.4,z0-1.7),(max(x,x+s*3.2),y1+3.4,z0-.3),M('mahogany_trim'),.35)
            zr=z1+3.6; rod((x+s*1.9,y0-6.6,zr),(x+s*1.9,y1+6.6,zr),.42,M('brass'))
            for q in (y0-6.6,y1+6.6): revolve((x+s*1.9,q,zr),[(.0,-.85),(.6,-.6),(.85,0),(.6,.6),(0,.85)],M('brass'),10)
            v=M('velvet_green' if (y0<-400 or y0>2000) and z0>60 or y0>2000 else 'velvet_red')
            drape(x+s*.35,s,y0+2.4,-1,zr-.3,z0-7,v,rng); drape(x+s*.35,s,y1-2.4,1,zr-.3,z0-7,v,rng)
    # ---- ceiling lamps: the prison lamps of the passenger cars become brass and opal glass
    kids=collections.defaultdict(list)
    for c,p in ents:
        if 'prison_lamp001' in (p.get('model') or '') and car(c.get('origin')[1])=='fancy':
            o=np.array(c.get('origin'),float); kids['lamp'].append(c); top=68. if o[2]<100 else 191.
            revolve((o[0],o[1],top),[(0,-7.2),(1.2,-7.0),(1.0,-6.2)],M('brass'),12); revolve((o[0],o[1],top),[(.9,-6.6),(4.2,-6.0),(7.0,-4.4),(8.6,-2.2),(8.8,-1.6)],M('opal'),20,shadows=False); revolve((o[0],o[1],top),[(8.6,-2.4),(9.4,-2.6),(10.0,-1.9),(9.7,-1.1),(10.9,-.7),(11.4,0)],M('brass'),20,shadows=False); note['lamp']+=1
    def drop(e):
        for c in e.get('children') or []: drop(c)
        L=e.get('children')
        if L: L[:]=[x for x in L if not any(x is k for k in kids['lamp'])]
    drop(W)
    json.dump([[bool(a),*map(float,b[:4]),b[4]] for a,*b in wins],open('D:/work/terrortrain/out/wins.json','w'))
    import dress; dress.run(sys.modules[__name__],W,ents,wins,rng,note)
    # ---- into the map
    for (mat,cell,sm,sh),(v,f,u) in SOUP.items():
        vmesh.TEX_SIZE[mat]=px(mat); m=vmesh.polymesh_open(v,f,[mat]*len(f),uvs=u,smooth=sm); vmesh.mesh_node(m,G,bake=True,shadows=sh,physics='none')
    for c,_ in list(tree(W)):
        if c.type!='CMapStaticOverlay': continue
        mt=c.get('meshData').get('materials'); n=os.path.basename(mt[0])[:-5]
        if n[:-1] in('milswitch00','train_security_decal_0'):
            mt[0]=T+'up/dec_'+n+'.vmat'; note['old decal repaired']+=1; o=np.array(c.get('origin'),float)
            if n=='train_security_decal_01' and abs(o[0]+249)<2 and o[1]>2800:
                best=None
                for e,p in ents:
                    if p.get('classname')!='func_door': continue
                    for k in e.get('children') or []:
                        if k.type!='CMapMesh': continue
                        A=np.concatenate([P for _,_,P in Mesh(k).F]); q=np.maximum(np.maximum(A.min(0)-o,o-A.max(0)),0).max(); best=min(best or (9e9,),(q,id(e),e,A),key=lambda t:t[0])
                nn=rot(c.get('angles'))[:,2]; up=np.array([0,0,1.]); r=np.cross(up,nn); a=o.copy(); a[1]=best[3][:,1].min()-.35 if nn[1]<0 else best[3][:,1].max()+.35; v=[a-r*5.12-up*5.12,a+r*5.12-up*5.12,a+r*5.12+up*5.12,a-r*5.12+up*5.12]; mq=T+'up/dec_'+n+'_quad.vmat'; vmesh.TEX_SIZE[mq]=(1024,1024)
                print('door decal',o,'->',best[0],best[2].get('entity_properties').get('targetname')); me=vmesh.polymesh_open(v,[[0,1,2,3]],[mq],uvs=[[(0,1),(1,1),(1,0),(0,0)]]); best[2].get('children').append(vmesh.mesh_node(me,'',attach=False,bake=False,shadows=False,physics='none')); c.set('customVisGroup',T_STRING,'DROP')
    def dropo(e):
        q=e.get('children')
        if q:
            for x in q: dropo(x)
            q[:]=[x for x in q if not(x.type=='CMapStaticOverlay' and x.get('customVisGroup')=='DROP')]
    proto=next(c for c,_ in tree(W) if c.type=='CMapStaticOverlay')
    dropo(W)
    for c,n,up,w,h,mat,uv in OVL:
        r=np.cross(up,n); vmesh.TEX_SIZE.setdefault(mat,(1024,1024)); m=vmesh.polymesh_open([(-w/2,-h/2,0),(w/2,-h/2,0),(w/2,h/2,0),(-w/2,h/2,0)],[[0,1,2,3]],[mat],uvs=[[(uv[0],uv[3]),(uv[2],uv[3]),(uv[2],uv[1]),(uv[0],uv[1])]])
        e=Element('CMapStaticOverlay',''); e.attrs=[list(a) for a in proto.attrs]; e.set('nodeID',T_INT,vmaplib.node_id()); e.set('referenceID',T_UINT64,vmaplib.rng.getrandbits(63)); e.set('children',T_ELEMENT+ARRAY,[]); e.set('meshData',T_ELEMENT,m); e.set('transformPin',T_ELEMENT,vmaplib.transform_pin())
        ma=proto.get('MaterialAdjustmentParamsStruct')
        if ma is not None: q=Element(ma.type,ma.name); q.attrs=[list(a) for a in ma.attrs]; e.set('MaterialAdjustmentParamsStruct',T_ELEMENT,q)
        e.set('origin',T_VEC3,tuple(map(float,c))); e.set('angles',T_QANGLE,tuple(map(float,ang(np.c_[r,up,n])))); vmaplib.new_children.append(e)
    W.get('children').extend(vmaplib.new_children); d.save(out)
    tris=sum(sum(len(f)-2 for f in v[1]) for v in SOUP.values()); print(dict(note)); print('added meshes',len(SOUP),'triangles',tris,'overlays',len(OVL),'new nodes',len(vmaplib.new_children))
if __name__=='__main__': main(sys.argv[1],sys.argv[2])
