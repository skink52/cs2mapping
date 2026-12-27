"""True materials for the big surfaces, painted from height fields. numpy + scipy. Output: out/mats/<name>_{color,normal,rough,ao,metal}.png + .vmat"""
import os,sys,math
import numpy as np
from scipy import ndimage as ndi
from PIL import Image,ImageDraw
OUT='D:/work/terrortrain/stage/materials/terrortrain'; os.makedirs(OUT,exist_ok=True)
REL='materials/terrortrain'
rs=np.random.default_rng
def gn(h,w,sy,sx,seed):
    a=ndi.gaussian_filter(rs(seed).standard_normal((h,w)).astype(np.float32),(sy,sx),mode='wrap'); return a/a.std()
def big(h,w,sy,sx,seed,k=8):
    k=max(1,min(k,int(max(min(sy,sx)/3,1)))); a=gn(h//k,w//k,sy/k,sx/k,seed); return ndi.zoom(np.pad(a,2,mode='wrap'),k,order=1,mode='nearest')[2*k:2*k+h,2*k:2*k+w] if k>1 else a
def hexc(s): return np.array([int(s[i:i+2],16) for i in (0,2,4)],np.float32)/255
def ramp(t,*cs):
    t=np.clip(t,0,1)*(len(cs)-1); i=np.clip(t.astype(int),0,len(cs)-2); f=(t-i)[...,None]; C=np.array([hexc(c) for c in cs],np.float32); return C[i]*(1-f)+C[i+1]*f
def ss(a,b,x): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def grid(h,w,uh,uw): # units
    y,x=np.mgrid[0:h,0:w].astype(np.float32); return (y+.5)/h*uh,(x+.5)/w*uw
def nor(H,upp,k=1.):
    """H in units, upp units per pixel"""
    dx=(np.roll(H,-1,1)-np.roll(H,1,1))/(2*upp)*k; dy=(np.roll(H,-1,0)-np.roll(H,1,0))/(2*upp)*k
    n=np.dstack([-dx,dy,np.ones_like(H)]); n/=np.linalg.norm(n,axis=2,keepdims=True); return ((n*.5+.5)*255+.5).astype(np.uint8)
def aof(H,upp,r=1.2,k=.5): # r units
    b=ndi.gaussian_filter(H,r/upp,mode='wrap'); return np.clip(1-np.maximum(b-H,0)*k,.35,1)
def save(name,col,H,rough,upp,metal=0.,surf='metal',ao=None,k=1.,mask=None,tint=None,alpha=None,extra='',aor=1.2,aok=.5):
    h,w=H.shape; A=aof(H,upp,aor,aok) if ao is None else ao
    im=lambda a,n: Image.fromarray(a).save('%s/%s_%s.png'%(OUT,name,n))
    im((np.clip(col,0,1)*255+.5).astype(np.uint8),'color'); im(nor(H,upp,k),'normal')
    g=lambda a:(np.clip(a,0,1)*255+.5).astype(np.uint8)
    q=lambda a,n:Image.fromarray(g(a)).resize((max(w//2,8),max(h//2,8)),Image.BOX).save('%s/%s_%s.png'%(OUT,name,n))
    q(np.broadcast_to(rough,(h,w)).astype(np.float32),'rough'); q(A,'ao')
    if np.ndim(metal): q(metal,'metal'); mt='%s/%s_metal.png'%(REL,name)
    else: mt='[%.3f %.3f %.3f 0.000]'%((metal,)*3)
    if alpha is not None: im(g(alpha),'trans'); extra+='\tF_ALPHA_TEST 1\n\tTextureTranslucency "%s/%s_trans.png"\n'%(REL,name)
    open('%s/%s.vmat'%(OUT,name),'w',newline='\n').write('// ttt_terrortrain look pass, painted by script (AI-generated)\nLayer0\n{\n\tshader "csgo_complex.vfx"\n%s%s\tTextureColor "%s/%s_color.png"\n\tTextureNormal "%s/%s_normal.png"\n\tTextureRoughness "%s/%s_rough.png"\n\tTextureAmbientOcclusion "%s/%s_ao.png"\n\tTextureMetalness "%s"\n\tSystemAttributes\n\t{\n\t\tPhysicsSurfaceProperties "%s"\n\t}\n}\n'%('\tF_METALNESS_TEXTURE 1\n' if np.ndim(metal) else '',extra,*(REL,name)*4,mt,surf)); print(name,flush=True)
N=2048
# ---------------------------------------------------------------- wood
def grain(h,w,uh,uw,seed,fig=1.,calm=.55):
    """tone 0..1 and pore height, grain along the rows (v). uh,uw: size in units"""
    py,px=h/uh,w/uw
    warp=big(h,w,10*py,2.2*px,seed)*1.1+big(h,w,30*py,6*px,seed+1)*2.2
    y,x=grid(h,w,uh,uw); n=max(1,round(uw/2.4)); r=np.sin(2*np.pi*(x/uw*n+warp*.42*fig))
    band=big(h,w,16*py,1.0*px,seed+2); fine=gn(h,w,4*py,.05*px+.5,seed+3); p=gn(h,w,.9*py,.6,seed+4); por=np.clip(p-1.25,0,1.2)/1.2
    return np.clip(.5+calm*(.17*r+.14*band)+.07*fine-.3*por,0,1),por
WOOD=dict(mahog=('1E0C07','35170C','4A2212','5C2F1A'),panel=('1F1009','381F11','4D2E1A','624024'),door=('1A0906','2A110A','3A190E','4A2314'),red=('210D08','3A180E','4F2415','60311D'),plank=('2A1D14','4A3524','65492F','7D6143'),parq=('200F07','3B1F0F','54301A','6B4426'))
def w_mahogany():
    h,w=N,N//2; t,p=grain(h,w,128,64,11,.8,.5); half=w//2; t[:,half:]=t[:,:half][:,::-1]; p[:,half:]=p[:,:half][:,::-1]
    cl=big(h,w,300,200,16); col=ramp(t+.05*cl,*WOOD['mahog']); save('mahogany',col,-p*.02,.37+.07*p+.03*np.clip(big(h,w,40,40,17),-2,2),1/16,surf='Wood')
def rectd(y,x,y0,x0,y1,x1): return np.minimum(np.minimum(y-y0,y1-y),np.minimum(x-x0,x1-x))   # + inside
def panelprof(d):
    """raised and fielded panel: moulding, recess, bevelled field"""
    H=np.where(d<0,0,0.); b=(d>=0)&(d<1.4); H=np.where(b,.35*np.sin(np.pi*np.clip(d/1.4,0,1)),H); H=np.where(d>=1.4,-.9,H); return np.where(d>=1.9,-.9+.8*ss(1.9,5.4,d),H)
def w_wall04():
    h=w=N; y,x=grid(h,w,128,128); tv,pv=grain(h,w,128,128,21); th,ph=grain(w,h,128,128,31); th,ph=th.T,ph.T
    cw=128/3; k=np.floor(x/cw); xx=x-k*cw; d=np.maximum(rectd(y,xx,26,4.6,121,cw-4.6),rectd(y,xx,6,4.6,20.5,cw-4.6)); H=panelprof(d)
    rail=((y<6)|(y>121)|((y>20.5)&(y<26))); joint=np.minimum(xx,cw-xx); H-=.25*np.exp(-(joint/.18)**2)*(~rail)
    H+=.5*np.exp(-((y-1.6)/1.0)**2)-.35*np.exp(-((y-3.6)/.3)**2)
    t=np.where(rail,th,tv)+np.array([-.05,.03,.0])[k.astype(int)]*(d>1.9); p=np.where(rail,ph,pv); dirt=np.clip(-H,0,1)*ss(3,1.3,np.abs(d))
    col=ramp(t,*WOOD['panel'])*(1-.45*dirt[...,None]); save('panelling',col,H-p*.02,.38+.12*p+.25*dirt+.04*big(h,w,60,60,24),1/16,surf='Wood')
def w_wall016():
    h=w=N; y,x=grid(h,w,128,128); t,p=grain(h,w,128,128,41,1.2); th,ph=grain(w,h,128,128,42); half=w//2; t[:,half:]=t[:,:half][:,::-1]
    d=np.maximum(rectd(y,x,20,1.0,126,63),rectd(y,x,20,65.,126,127)); rail=y<18; H=np.where(d>0,.35*ss(0,.7,d),-.35); H=np.where(rail,.55*ss(0,1,np.minimum(y-.6,17.4-y)),H)
    H+=np.where(rail,.4*np.exp(-((y-9)/1.2)**2),0)
    br=np.exp(-(np.minimum(np.abs(d-3.2),9)/.35)**2)*(d>0); col=ramp(np.where(rail,th.T-.12,t),*WOOD['red']); g=br[...,None]; col=col*(1-g)+hexc('B08A45')*g
    save('veneer',col,H+.12*br-p*.015,.36+.1*p-.08*br,1/16,metal=br*(br>.5),surf='Wood')
def w_planks():
    h=w=N; y,x=grid(h,w,128,128); n=24; bw=128/n; i=np.floor(x/bw).astype(int); xx=x-i*bw; R=rs(5); L=64.; off=R.random(n)*L; j=np.floor((y+off[i])/L).astype(int)%2; yy=(y+off[i])%L
    t,p=grain(h,w,128,128,51,.8); tone=R.normal(0,.11,(n,2)); sh=R.integers(0,h,(n,2)); T=t[(np.arange(h)[:,None]+sh[i,j])%h,(np.arange(w)[None]+sh[i,j]//3)%w]
    e=np.minimum(np.minimum(xx,bw-xx),np.minimum(yy,L-yy)); gap=np.exp(-(e/.14)**2); wear=big(h,w,120,60,52); T=T+tone[i,j]+.05*wear
    nail=np.exp(-((np.hypot(np.minimum(yy,L-yy)-1.6,np.abs(xx-bw/2)-1.5))/.22)**2)
    col=ramp(T,*WOOD['plank'])*(1-.75*gap[...,None])*(1-.5*nail[...,None]); save('planks',col,-.22*gap-p*.03+.05*ss(0,.5,e)-.06*nail+tone[i,j]*.12,.42+.3*gap+.1*np.clip(wear,-1.5,2)+.12*p,1/16,surf='Wood')
def w_parquet():
    h=w=N; y,x=grid(h,w,128,128); S=32.; v,pv=grain(h,w,128,128,61,.6); hh,ph=v.T.copy(),pv.T.copy(); a=x%S-S/2; b=y%S-S/2; m=np.maximum(np.abs(a),np.abs(b)); fr=m>S/2-3.2; tri=np.abs(a)>np.abs(b)
    vert=np.where(fr,np.abs(a)>np.abs(b),tri); inner=m<5; bw=2.35; c=np.where(vert,np.abs(a),np.abs(b)); s=np.floor((S/2-3.2-c)/bw); ec=((S/2-3.2-c)%bw); ec=np.minimum(ec,bw-ec); dia=np.abs(np.abs(a)-np.abs(b))/1.414
    e=np.minimum(np.abs(m-(S/2-3.2)),S/2-m); e=np.where(fr,np.minimum(e,dia),np.minimum(e,np.minimum(ec,dia))); e=np.where(inner,np.abs(m-5),e); g=np.exp(-(e/.11)**2)
    k=(np.floor(x/S)+4*np.floor(y/S)).astype(int); rn=rs(8).normal(0,.09,(16,4,12)); q=(np.where(vert,0,1)+2*np.where(np.where(vert,a,b)>0,1,0)).astype(int); t=np.where(vert,v,hh)+rn[k,q,np.clip(s,-1,10).astype(int)+1]-.12*fr+.1*inner
    p=np.where(vert,pv,ph); col=ramp(t,*WOOD['parq'])*(1-.65*g[...,None]); H=-.16*g-p*.02+.45*fr*ss(0,.6,np.minimum(np.abs(m-(S/2-3.2)),S/2-m)); save('parquet',col,H,.3+.3*g+.1*p+.03*big(h,w,80,80,64),1/16,surf='Wood')
# ---------------------------------------------------------------- damask
def leaf(m,cx,cy,ang,L,W,X,Y,curl=0.):
    a=math.radians(ang); dx,dy=X-cx,Y-cy; t=(dx*math.cos(a)+dy*math.sin(a))/L; s=(-dx*math.sin(a)+dy*math.cos(a))-curl*L*t*t
    ok=(t>0)&(t<1); w=W*np.sin(np.pi*np.clip(t,0,1)**.75); e=np.where(ok,w-np.abs(s),-1.); vein=np.abs(s)<.0045; m[:]=np.maximum(m,np.where((e>0)&~(vein&(t>.12)&(t<.85)),np.clip(e/.004,0,1),0))
def motif(n=1024):
    """one repeat 1 x 1.333 (w x h), half drop; returns mask"""
    H=int(n*4/3); m=np.zeros((H,n),np.float32); yy,xx=np.mgrid[0:H,0:n].astype(np.float32)/n
    for (cx,cy) in ((.5,.36),(0,.36+2/3),(1,.36+2/3),(0,.36-2/3),(1,.36-2/3),(.5,.36+4/3)):
        X=np.abs(xx-cx); Y=-(yy-cy)     # mirror; up positive
        if True:
            for ang,L,W,c in ((62,.36,.058,.75),(30,.33,.055,1.0),(2,.24,.045,1.3)): leaf(m,.012,.0,ang,L,W,X,Y,-c)
            for ang,L,W,c in ((-58,.27,.045,-.9),(-90,.24,.03,0)): leaf(m,.004,-.07,ang,L,W,X,Y,-c)
            e=np.sqrt((X/.085)**2+((Y-.155)/(.17-.25*np.clip(Y-.155,0,.2)))**2); m[:]=np.where(e<1.22,0,m); m[:]=np.maximum(m,((e<1.12)&(e>.92))|((e<.72)&((np.abs((X*14+Y*14)%1-.5)<.3)&(np.abs((X*14-Y*14)%1-.5)<.3))))
            r=np.hypot(X,Y+.03); m[:]=np.maximum(m,((r<.034)&(r>.02))|(r<.011))
            r=np.hypot(X-0,Y-.29); m[:]=np.maximum(m,(r<.017)); 
            for k,(px,py) in enumerate(((.1,.27),(.19,.2),(.25,.08))): m[:]=np.maximum(m,np.hypot(X-px,Y-py)<.011)
    # ogee lattice through the half-drop
    for s in (1,-1):
        for off in (0,1): 
            xc=.5+s*(.25+.0)-0*off; path=.5+s*(.5*(.5+.5*np.cos(2*np.pi*(yy-.36-2/3+off*0)/(4/3))))
            d=np.abs((xx-path+.5)%1-.5)/np.sqrt(1+(.5*np.pi/(4/3)*np.sin(2*np.pi*(yy-.36)/(4/3)))**2); m[:]=np.maximum(m,((d<.018)&(d>.010))|((d<.0045)))
            ph=(yy*18)%1-.5; m[:]=np.maximum(m,(np.hypot((d-.03),ph/18)<.0085))
    return ndi.gaussian_filter(m,.8,mode='wrap')
_M=None
def damask(name,bg,fg,nx=10,ny=8,seed=0,sheen=.3):
    global _M
    if _M is None: _M=motif()
    h=w=N; q=np.asarray(Image.fromarray((_M*255).astype(np.uint8)).resize((w//nx,h//ny if h%ny==0 else round(h/ny)),Image.LANCZOS),np.float32)/255; T=np.tile(q,(ny,nx)); T=np.asarray(Image.fromarray((T*255).astype(np.uint8)).resize((w,h),Image.LANCZOS),np.float32)/255
    y,x=grid(h,w,128,128); weave=(np.sin(2*np.pi*x*4)*.5+np.sin(2*np.pi*y*4)*.5); fib=gn(h,w,.6,6,seed+1)*.5+gn(h,w,6,.6,seed+2)*.5; age=big(h,w,150,90,seed+3); fade=big(h,w,300,30,seed+4)
    seam=np.exp(-(np.minimum(x%64,64-x%64)/.12)**2)
    c=ramp(.5+.10*age+.07*fade+.05*fib,*bg)*(1-T[...,None])+ramp(.5+.08*age+.06*fib+.12*weave*0,*fg)*T[...,None]
    col=c*(1-.18*seam[...,None]); H=.07*ndi.gaussian_filter(T,1.2,mode='wrap')+.006*weave*(1-T)+.005*fib-.03*seam; save(name,col,H,.78-sheen*T+.05*age,1/16,surf='Cardboard' if 0 else 'plaster',aok=2)
# ---------------------------------------------------------------- stone
def veins(h,w,seed,f=1.):
    a=big(h,w,90*f,60*f,seed); b=big(h,w,40*f,28*f,seed+1); r=np.abs(a+.35*b+.1*gn(h,w,6,6,seed+2)); r2=np.abs(b+.3*gn(h,w,14,14,seed+3)); return (np.exp(-(r/.03)**2)*.7+np.exp(-(r/.3)**2)*.3+np.exp(-(r2/.02)**2)*.3*(a>0))*ss(-.9,.9,big(h,w,70*f,70*f,seed+7)), big(h,w,60*f,60*f,seed+5)
def stones(name,kind,cols,seed,upp=1/16,rough=.2,joint='5E564A',jw=.35,uw=128,uh=128,bev=.5,rvar=.05,chip=True,surf='tile',S=None,uneven=.06,crack=.0,dirtk=1.):
    h=w=S or N; upp=uw/w; y,x=grid(h,w,uh,uw)
    if kind[0]=='dia':
        p=kind[1]; a=(x+y)/p; b=(x-y)/p; i=np.floor(a);j=np.floor(b); e=np.minimum(np.minimum(a-i,i+1-a),np.minimum(b-j,j+1-b))*p/1.414; par=((i+j)%2).astype(int); per=round(uw/p); key=((i%per)*7+(j%per)*13+((i+j)//(2*per))%2*0).astype(int)
        key=((i.astype(int)%(per))+(j.astype(int)%(per))*per)
    elif kind[0]=='sq':
        p=kind[1]; i=np.floor(x/p);j=np.floor(y/p); e=np.minimum(np.minimum(x-i*p,i*p+p-x),np.minimum(y-j*p,j*p+p-y)); par=((i+j)%2).astype(int); key=(i+j*round(uw/p)).astype(int)
    else: # brick
        pw,ph=kind[1:]; j=np.floor(y/ph); xo=(x+(j%2)*pw/2)%uw; i=np.floor(xo/pw); xx=xo-i*pw; yy=y-j*ph; e=np.minimum(np.minimum(xx,pw-xx),np.minimum(yy,ph-yy)); par=np.zeros((h,w),int); key=(i+j*round(uw/pw)).astype(int)
    R=rs(seed); nk=key.max()+1; ox=R.integers(0,w,nk)[key]; oy=R.integers(0,h,nk)[key]; V,cl=veins(h,w,seed+1); I=(np.arange(h)[:,None]+oy)%h; J=(np.arange(w)[None]+ox)%w; v=V[I,J]; c=cl[I,J]; tone=R.normal(0,1,nk)[key]
    col=np.zeros((h,w,3),np.float32); 
    for q,(lo,hi,vc,va) in enumerate(cols):
        m=par==q if len(cols)>1 else np.ones((h,w),bool); C=ramp(.5+.18*c+.1*tone+.05*gn(h,w,1.5,1.5,seed+9),lo,hi); C=C*(1-va*v[...,None])+hexc(vc)*va*v[...,None]; col[m]=C[m]
    e2=e-(np.clip(gn(h,w,5,5,seed+20)-1.4,0,1)*.5 if chip else 0); g=1-ss(jw*.5,jw*.5+.12,e2); H=-(.28 if dirtk==1 else .16)*g+.12*ss(jw*.5,jw*.5+bev,e2)
    tx,ty=R.normal(0,uneven/20,nk)[key],R.normal(0,uneven/20,nk)[key]; H=H+tx*(x%16)+ty*(y%16)*0
    dirt=np.exp(-(np.maximum(e2-jw*.5,0)/.9)**1)*.25*dirtk*(1+.5*big(h,w,40,40,seed+21)); wear=big(h,w,70,70,seed+22)
    col=col*(1-np.clip(dirt,0,.5)[...,None]*(1-g[...,None])); J_=hexc(joint)*(1+.12*gn(h,w,2,2,seed+23)[...,None]); col=col*(1-g[...,None])+J_*g[...,None]
    scr=np.clip(gn(h,w,1,14,seed+30)-2.2,0,1)+np.clip(gn(h,w,14,1,seed+31)-2.2,0,1)
    save(name,col,H,np.clip(rough+rvar*wear+.2*np.clip(dirt,0,1)+.12*scr,.06,1)*(1-g)+.85*g,upp,surf=surf,aok=1.2)
# ---------------------------------------------------------------- metal
def rust(h,w,seed,amt,at=None):
    n=.55*big(h,w,40,40,seed)+.35*gn(h,w,9,9,seed+1)+.25*gn(h,w,2.5,2.5,seed+2); b=0 if at is None else at; return ss(0,.35,n+b-amt)
RC=('2E1710','5A2C16','7E4320','9A6234')
def riveted(name,paint,pw,ph,seed,amt=1.5,rough=.42,S=N,uw=128,bare='5C5F61',streak=.5):
    h=w=S; upp=uw/S; y,x=grid(h,w,uw,uw); j=np.floor(y/ph); xo=(x+(j%2)*pw/2)%uw; i=np.floor(xo/pw); xx=xo-i*pw; yy=y-j*ph; ex=np.minimum(xx,pw-xx); ey=np.minimum(yy,ph-yy); e=np.minimum(ex,ey); seam=np.exp(-(e/.14)**2)
    rx=np.minimum(np.abs(ex-2.2),99); py=np.abs((yy-2)%4-2); px=np.abs((xx-2)%4-2); r=np.minimum(np.hypot(ex-2.2,py),np.hypot(ey-2.2,px)); riv=np.sqrt(np.clip(1-(r/.62)**2,0,1))
    buckle=big(h,w,120,120,seed+3)*.10; H=-.25*seam+.38*riv+buckle*ss(0,8,e)+.06*np.exp(-((e-4.2)/.3)**2)*0
    R=rs(seed); tone=R.normal(0,.035,(8,8)); T=tone[(j%8).astype(int),(i%8).astype(int)]
    st=ndi.gaussian_filter1d(np.clip(gn(h,w,2,1.6,seed+5)-1.2,0,2)*(seam+riv>.3),60,axis=0,mode='wrap'); st=np.roll(st,40,0); st/=max(st.max(),1e-6)
    ru=rust(h,w,seed+6,amt,.95*np.exp(-(e/1.1)**2)+.75*np.exp(-((r-.7)/.35)**2)+1.1*st); chip=rust(h,w,seed+16,amt+.35,.8*np.exp(-(e/1.4)**2)+.4*riv)
    P=ramp(.5+T*3+.10*big(h,w,90,60,seed+7)+.03*gn(h,w,1.5,1.5,seed+8),*paint); P=P*(1-streak*.6*np.clip(st*3,0,1)[...,None])
    col=P*(1-chip[...,None])+hexc(bare)*chip[...,None]*(.9+.1*gn(h,w,1,5,seed+9)[...,None]); Rc=ramp(.45+.2*gn(h,w,5,5,seed+10)+.12*gn(h,w,1.2,1.2,seed+11),*RC); col=col*(1-ru[...,None])+Rc*ru[...,None]
    H=H-.03*chip+.02*ru*gn(h,w,1.5,1.5,seed+12); save(name,col*(1-.35*seam[...,None]),H,(rough+.05*big(h,w,60,60,seed+13))*(1-ru)*(1-chip)+.38*chip*(1-ru)+.85*ru,upp,metal=chip*(1-ru)*(chip>.4),surf='metal',aok=.8)
def tread(name,base,seed,amt=1.6,S=N,uw=128,seams=64,surf='metal',met=.0):
    h=w=S; upp=uw/S; y,x=grid(h,w,uw,uw); p=4.; i=np.floor(x/p);j=np.floor(y/p); a=x-i*p-p/2;b=y-j*p-p/2; s=np.where((i+j)%2==0,1,-1); u=(a+s*b)/1.414;v=(a-s*b)/1.414; d=1-np.sqrt((u/1.75)**2+(v/.48)**2); loz=ss(0,.35,d)
    e=np.minimum(x%seams,seams-x%seams); e=np.minimum(e,np.minimum(y%seams,seams-y%seams)); seam=np.exp(-(e/.15)**2); sc=np.minimum(np.hypot(np.minimum(x%seams,seams-x%seams)-3,np.minimum(y%seams,seams-y%seams)-3),9); riv=np.sqrt(np.clip(1-(sc/.9)**2,0,1))
    loz=loz*(sc>1.6)*(e>1.1); H=.16*loz-.3*seam+.2*riv; wear=big(h,w,110,80,seed); ru=rust(h,w,seed+3,amt,.7*np.exp(-(e/1.4)**2)-.8*loz); pol=np.clip(loz*(.55+.35*wear),0,1)
    dirt=ss(-.6,1.6,big(h,w,35,35,seed+5)+.5*gn(h,w,4,4,seed+6))*(1-loz); C=ramp(.5+.10*wear+.05*gn(h,w,1.2,1.2,seed+7),*base); C=C*(1-.45*dirt[...,None]); C=C*(1-pol[...,None]*.65)+hexc('8E9294')*pol[...,None]*.65
    col=C*(1-ru[...,None])+ramp(.45+.2*gn(h,w,4,4,seed+8),*RC)*ru[...,None]; save(name,col*(1-.5*seam[...,None]),H,(.5+.25*dirt-.2*pol)*(1-ru)+.85*ru,upp,metal=np.clip(met+pol,0,1)*(1-ru)*(1-.6*dirt),surf=surf,aok=1.2)
def ceiling():
    h=w=N; y,x=grid(h,w,128,128); xx=np.minimum(x,128-x); yy=np.minimum(y%64,64-y%64); fx=np.abs(x-64)
    st=ss(9.4,8.6,xx); H=.7*st; bead=lambda d,r: np.sqrt(np.clip(1-(d/r)**2,0,1))*r
    H+=.8*bead(xx-10.6,.8)+.8*bead(xx-7.2,.5)*0; cr=ss(3.2,2.7,yy)*(1-st); H+=.45*cr; d=np.minimum(xx-15,yy-6.5); H+=.7*bead(d,.7)*(d>-.7)-.0; H+=np.where(d>.7,-.25*ss(.7,1.2,d),0)
    bb=np.minimum(x%8,8-x%8); H+=np.where(d>2,-.28*np.exp(-(bb/.22)**2)+.1*np.exp(-((bb-.7)/.3)**2),0)   # beaded boards
    r=np.minimum(np.hypot(xx-4.6,(y%8)-4),np.hypot(yy,(x%8)-4)*np.where(st>0,99,1)); riv=np.sqrt(np.clip(1-(r/.55)**2,0,1)); H+=.3*riv; cre=np.clip(ndi.gaussian_filter(H,8,mode='wrap')-H,0,.5)*2
    soot=ss(-.4,2.4,big(h,w,100,70,72)); yel=big(h,w,220,160,73); C=ramp(.5+.12*yel+.02*gn(h,w,2,2,74),'C9BC9A','DDD3B8','E6DFCB'); C=C*(1-.32*cre[...,None])*(1-.16*soot[...,None]*hexc('90A8C8')); crack=np.clip(gn(h,w,5,1.,75)-3.1,0,1)
    save('ceiling',C,H,.34+.18*cre+.1*soot,1/16,surf='metal',aok=.5)
def plain(name,cs,rough,seed,S=1024,uw=64,surf='Wood',orange=.004,metal=0.,brush=0.):
    h=w=S; upp=uw/S; C=ramp(.5+.08*big(h,w,120,120,seed)+.02*gn(h,w,1.5,1.5,seed+1),*cs); H=orange*gn(h,w,4,4,seed+2); br=gn(h,w,.5,60,seed+3); C=C*(1+.05*brush*br[...,None]); sm=ss(.4,2.5,big(h,w,50,50,seed+4))
    save(name,C,H+brush*.004*br,rough+.1*sm+.06*brush*br,upp,metal=metal,surf=surf)
def corrugated(name,cs,seed,vert=True,pitch=5.333,depth=1.1,amt=1.9,slat=False,S=N,surf='metal'):
    h=w=S; y,x=grid(h,w,128,128); c=x if vert else y; t=(c/pitch)%1; prof=ss(.08,.3,t)*ss(.92,.7,t) if not slat else (np.sin(np.pi*t)**.6); H=depth*prof; o=y if vert else x
    if not slat:
        lap=np.exp(-(np.minimum((o+20)%64,64-(o+20)%64)/.2)**2); r=np.hypot((t-.5)*pitch,np.minimum((o+17)%32,32-(o+17)%32)); riv=np.sqrt(np.clip(1-(r/.6)**2,0,1)); H=H+.3*riv-.2*lap
    else: lap=np.exp(-((t if True else 0)*pitch/.25)**2); riv=0
    st=np.clip(gn(h,w,70,2.5,seed),0,3)/3; ru=rust(h,w,seed+1,amt,.7*lap+.5*(1-prof)+.6*st); C=ramp(.5+.1*big(h,w,150,60,seed+4)+.03*gn(h,w,1.5,1.5,seed+5),*cs)*(1-.4*(1-prof)[...,None])*(1-.25*st[...,None]); C=C*(1-ru[...,None])+ramp(.45+.2*gn(h,w,4,4,seed+6),*RC)*ru[...,None]
    save(name,C,H,(.42+.08*st)*(1-ru)+.85*ru,1/16,surf=surf,aok=.35,aor=2)
def frost():
    h=w=N; y,x=grid(h,w,128,128); e=np.minimum(np.minimum(x%64,64-x%64),np.minimum(y%64,64-y%64)); seam=np.exp(-(e/.2)**2); sn=ss(.1,1.3,big(h,w,60,60,81)*.8+gn(h,w,10,10,82)*.4+1.0*np.exp(-(e/5)**2)); C=ramp(.5+.14*big(h,w,50,50,83)+.08*gn(h,w,2,2,84),'6E7478','8D9396','A3A8AA'); C=C*(1-sn[...,None])+ramp(.6+.1*gn(h,w,2,2,85),'C9D4DC','EEF3F6')*sn[...,None]
    save('frost',C*(1-.35*(seam*(1-sn))[...,None]),-.25*seam*(1-.7*sn)+.12*sn+.03*sn*gn(h,w,3,3,86)+.02*gn(h,w,2,2,87),.45+.2*sn,1/16,surf='concrete')
def runner():
    """runner carpet: 64 u wide (u), 128 long (v)"""
    h,w=N,N//2; y,x=grid(h,w,128,64); e=np.minimum(x,64-x); u=(x-32); P=32.; v=(y%P)-P/2; r=np.hypot(u,v); th=np.arctan2(v,u); lob=9.5+1.3*np.cos(8*th)
    T=((np.abs(r-lob)<.45)|(np.abs(r-lob*.82)<.2)|((r<5.4+1.5*np.cos(8*th))&(r>1.9)&(np.abs(((th/(2*np.pi)*8)%1)-.5)<.34))|(r<1.1)).astype(np.float32)
    a_=(u+v+P/2)%8-4; b_=(u-v+P/2)%8-4; lat=(np.minimum(np.abs(a_),np.abs(b_))<.16)|(np.hypot(((u+4)%8)-4,((v+4)%8)-4)<.8)|((np.hypot((u%8)-4,(v%8)-4)<1.5)&(np.hypot((u%8)-4,(v%8)-4)>1.0)); T=np.where(r>lob+1.4,np.maximum(T,.62*lat),T)
    kn=gn(h,w,1.1,1.1,91); T=ndi.gaussian_filter(T,1.5)*(e>9.5); C=ramp(.5+.1*big(h,w,90,60,92)+.12*kn,'3E0A0C','5C1114','74191B'); G=ramp(.5+.12*kn,'8A6A34','AE8B4C'); B=ramp(.5+.12*kn,'10182A','1C2640'); C=C*(1-T[...,None])+G*T[...,None]
    zz=np.abs(((y/8)%1)-.5)*2; bord=(e<9)&(e>2.2); C=np.where(bord[...,None],B,C); orn=bord&(np.abs(e-5.6-1.9*(zz*2-1))<.5); C=np.where((orn|((np.abs(e-9.2)<.3)|(np.abs(e-2)<.3)))[...,None],G,C); dot=bord&(np.hypot(e-5.6,((y%4)-2))<.55); C=np.where(dot[...,None],ramp(.5+.1*kn,'9A3A28','B85A3A'),C)
    walk=np.exp(-((x-32)/11)**2)*(.6+.3*big(h,w,120,40,93)); C=C*(1-.18*walk[...,None])+.07*walk[...,None]*hexc('A09078'); H=.05*kn-.06*walk; save('runner',C,H,.93-.0*walk,1/16,surf='carpet',k=.7)
def velvet(name,cs,seed):
    h=w=512; C=ramp(.5+.1*gn(h,w,20,2,seed)+.08*gn(h,w,1,1,seed+1),*cs); save(name,C,.01*gn(h,w,1,1,seed+2),.82,32/512,surf='Cloth',extra='\tF_RENDER_BACKFACES 1\n')
def leather():
    h=w=1024; y,x=grid(h,w,64,64); c=ndi.gaussian_filter(rs(3).random((h,w)),3,mode='wrap'); c=(c-c.min())/(c.max()-c.min()); a=np.abs(gn(h,w,4,4,4)); H=.03*np.minimum(a,.6); wr=big(h,w,40,60,5); save('leather',ramp(.5+.15*wr+.1*np.minimum(a,.8),'2A100C','451A13','5A281C'),H+.02*wr,.42+.12*np.clip(wr,-1,1),1/16,surf='Cloth')
ALL=dict(
 mahogany=w_mahogany,panelling=w_wall04,veneer=w_wall016,planks=w_planks,parquet=w_parquet,
 damask_cream=lambda:damask('damask_cream',('B79C6C','C9AF7E','D8C294'),('D3BD8B','DEC99A'),seed=100,sheen=.3),
 damask_red=lambda:damask('damask_red',('451214','5C1A1B','6F2524'),('66231F','713026'),seed=200,sheen=.16),
 damask_blue=lambda:damask('damask_blue',('1C2430','2B3645','3A4759'),('3C4C5F','526377'),seed=300,sheen=.34),
 marble=lambda:stones('marble',('dia',32.),[('C9C3B4','E8E4D8','8C8478',.55),('4F5C68','758390','C9D0D4',.45)],7,rough=.17),
 checker=lambda:stones('checker',('sq',16.),[('B79E72','D6C299','8A6C44',.35),('16171A','2B2C30','A8A49C',.4)],57,rough=.22,joint='3A342A'),
 slabs=lambda:stones('slabs',('sq',64.),[('7F7568','A39888','D8CDB8',.5)],67,rough=.2,joint='4A4238'),
 whitetile=lambda:stones('whitetile',('brick',16.,8.),[('B5AE9B','CBC5B3','A39A82',.10)],77,rough=.2,joint='837C6C',jw=.24,bev=.7,rvar=.06,dirtk=.8,chip=False),
 greentile=lambda:stones('greentile',('sq',16.),[('2E4438','46604F','6E8A72',.2)],87,rough=.2,joint='23281F'),
 greensmall=lambda:stones('greensmall',('sq',8.),[('3F6650','5E8A6E','A8C4A8',.15)],97,uw=64,uh=64,S=1024,rough=.16,joint='B8B4A4',bev=.7),
 deck=lambda:stones('deck',('brick',32.,16.),[('4E4A44','6E6860','8A8276',.25)],107,rough=.5,joint='26231F',jw=.5,bev=.6,rvar=.08),
 riveted_green=lambda:riveted('riveted_green',('56675B','6A7C6E','7D8E80'),64,42.6667,121,amt=1.35),
 riveted_grey=lambda:riveted('riveted_grey',('5A6468','6E797D','808B8E'),64,32,141,amt=1.75),
 riveted_dark=lambda:riveted('riveted_dark',('2C3033','3A3F42','474C4F'),64,64,161,amt=1.7),
 tread=lambda:tread('tread',('3E3F42','525356','66676A'),181),
 tread_rusty=lambda:tread('tread_rusty',('48443F','5C5650','6E675E'),191,amt=.55),
 ceiling=ceiling,
 ivory=lambda:plain('ivory',('CDC1A2','DED4BA','E8E1CE'),.3,201),
 door_l=lambda:door('door_l',-1),door_r=lambda:door('door_r',1),
 mahogany_trim=lambda:trimwood(),
 brass=lambda:plain('brass',('A67C37','C2964A','D4AC62'),.27,211,S=512,uw=32,surf='metal',metal=1.,brush=.5),
 steel=lambda:plain('steel',('8E9092','A2A4A5','B0B2B3'),.36,221,S=1024,uw=32,surf='metal',metal=1.,brush=1.),
 iron=lambda:plain('iron',('121314','1C1D1F','27282A'),.45,231,S=512,uw=32,surf='metal',orange=.012),
 corr_red=lambda:corrugated('corr_red',('6B3A30','85493C','985C4B'),241),
 shutter=lambda:corrugated('shutter',('66706C','808A85','959E98'),251,vert=False,pitch=5.333,depth=.8,slat=True,amt=1.7),
 frost=frost,runner=runner,velvet_red=lambda:velvet('velvet_red',('4A0C0E','6A1417','841F20'),261),velvet_green=lambda:velvet('velvet_green',('14281C','1E3A29','2A4C36'),271),leather=leather)
def door(name,hs):
    h,w=N,N//2; y,x=grid(h,w,98,54); tv,pv=grain(h,w,98,54,501,.7,.5); th,ph=grain(w,h,54,98,502,.7,.5); th,ph=th.T,ph.T; m=2.6; fr=(x<m)|(x>54-m)|(y<m); X=x-m; Wd=54-2*m; st=5.2; R=[(m+5,m+33),(m+37.5,m+52),(m+56.5,98-7)]; d=np.full((h,w),-9.,np.float32); mid=Wd/2
    for y0,y1 in R:
        for x0,x1 in ((st,mid-1.9),(mid+1.9,Wd-st)): d=np.maximum(d,rectd(y,X,y0,x0,y1,x1))
    H=panelprof(d); rail=np.zeros((h,w),bool)
    for a,b in ((m,m+5),(m+33,m+37.5),(m+52,m+56.5),(91,98)): rail|=(y>=a)&(y<b)&(X>st)&(X<Wd-st)
    gap=np.exp(-(np.minimum(np.abs(np.minimum(x-m,54-m-x)),np.where((x>m)&(x<54-m),np.abs(y-m),9))/.18)**2); H=H-.5*gap+np.where(fr,.35,0); j=np.exp(-(np.minimum(np.abs(X-st),np.abs(X-Wd+st))/.1)**2)*(~fr); H-=.12*j
    t=np.where(rail|(y<m),th,tv)+.03*(d>1.9)-.05*fr; p=np.where(rail|(y<m),ph,pv); dirt=np.clip(-H,0,1)*ss(3,1.3,np.abs(d)); C=ramp(t+.02,*WOOD['door'])*(1-.45*dirt-.6*gap)[...,None]
    hx=m+3.2 if hs<0 else 54-m-3.2; hy=50.; s_=1 if hs<0 else -1; pl=rectd(y,x,hy-5.5,hx-1.35,hy+5.5,hx+1.35); plate=ss(0,.15,pl); kn=np.hypot(x-hx,y-hy+1.5); L=rectd(y,x,hy-2.1,min(hx,hx+s_*5.2),hy-.9,max(hx,hx+s_*5.2)); lev=np.maximum(ss(0,.3,L),ss(1.2,.9,kn)); key=(np.hypot(x-hx,y-hy-2.6)<.38); kick=rectd(y,x,91.5,m+1.6,96.8,54-m-1.6); kp=ss(0,.15,kick)
    br=np.maximum(np.maximum(plate,lev),kp); H=H*(1-kp)+.15*np.maximum(plate,kp)+.8*lev; B_=ramp(.5+.15*gn(h,w,.6,40,503)+.1*big(h,w,40,40,504),'8A652C','B08A45','CDA65C'); C=C*(1-br[...,None])+B_*br[...,None]*(1-.8*key[...,None])
    save(name,C,H-p*.015,(.36+.1*p+.25*dirt)*(1-br)+(.3+.05*gn(h,w,.6,40,505))*br,54/w,metal=br*(br>.5),surf='Wood',aok=.4)
def trimwood():
    h,w=512,1024; t,p=grain(w,h,64,32,281); save('mahogany_trim',ramp(t.T,*WOOD['mahog']),-p.T*.02,.36+.08*p.T,1/16,surf='Wood')
if __name__=='__main__':
    from concurrent.futures import ProcessPoolExecutor
    L=sys.argv[1:] or list(ALL)
    if len(L)==1: ALL[L[0]]()
    else:
        import subprocess
        P=[];
        for n in L:
            while len([p for p in P if p.poll() is None])>=6: import time; time.sleep(.2)
            P.append(subprocess.Popen([sys.executable,__file__,n]))
        print('failed',[n for n,p in zip(L,P) if p.wait()])
