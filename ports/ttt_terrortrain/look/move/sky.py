"""sky.py: Terrortrain drives. The skybox map's scroll_* faces get scrolling materials again, poles, trees and huts pass on one animated model. AI-generated (Claude).
  python move/sky.py tex | model | map | all      -> stage_move/   Everything runs towards +y (the push) with V units a second."""
import sys,os,math,re,json
sys.path[:0]=['D:/work/terrortrain/tools','C:/source1/cs2mapping/create']
import numpy as np; from PIL import Image,ImageDraw
from scipy import ndimage as ndi
ST='D:/work/terrortrain/stage_move'; REL='materials/terrortrain/move'; OUT=ST+'/'+REL; MD='models/terrortrain'; os.makedirs(OUT,exist_ok=True); os.makedirs(ST+'/'+MD+'/passing/anims',exist_ok=True); os.makedirs(ST+'/maps',exist_ok=True)
A0,B0=-6816.,7856.; LEN=B0-A0; T=13.6; V=LEN/T; CAM=np.array((1184.,468.,-373.)); FPS=10; NF=int(T*FPS)
import mats as Q
from mats import gn,big,ramp,ss,hexc,nor
UNLIT='--unlit' in sys.argv
def put(name,col,H=None,mask=None,W=2048.,rough=.9,scroll=True,twosided=False,upp=1.,surf='dirt',test=False,skin=False):
    s=lambda a,n: Image.fromarray((np.clip(a,0,1)*255+.5).astype(np.uint8)).save('%s/%s_%s.png'%(OUT,name,n)); s(col,'color'); P=REL+'/'+name; t='\tshader "csgo_%s.vfx"\n'%('unlitgeneric' if UNLIT and scroll else 'complex')
    if skin: t=t.replace('csgo_complex','csgo_character')      # csgo_complex draws nothing alpha-tested on a skinned model
    if twosided: t+='\tF_RENDER_BACKFACES 1\n'+('\tF_DONT_FLIP_BACKFACE_NORMALS 1\n' if skin else '')
    if mask is not None:
        s(mask,'trans'); t+=('\tF_BLEND_MODE %d\n'%(2 if test else 1) if UNLIT and scroll else '\tF_ALPHA_TEST 1\n\tg_flAlphaTestReference "0.350"\n' if test else '\tF_TRANSLUCENT 1\n')+'\tTextureTranslucency "%s_trans.png"\n'%P
    t+='\tTextureColor "%s_color.png"\n'%P
    if not(UNLIT and scroll):
        if H is not None: Image.fromarray(nor(H,upp)).save('%s/%s_normal.png'%(OUT,name)); n=P+'_normal.png'
        else: n='materials/default/default_normal.tga'
        t+='\tTextureNormal "%s"\n\tTextureRoughness "[%.3f %.3f %.3f 0.000]"\n\tTextureMetalness "[0.000 0.000 0.000 0.000]"\n'%(n,*(rough,)*3)
    if scroll:
        r=-V/W
        t+='\n\tDynamicParams\n\t{\n\t\tg_vTexCoordOffset "frac( float2( %.5f, 0.0 ) * time() )"\n\t}\n'%r if UNLIT else '\tg_vTexCoordScrollSpeed "[%.5f 0.000]"\n'%r
    t+='\tSystemAttributes\n\t{\n\t\tPhysicsSurfaceProperties "%s"\n\t}\n'%surf
    open('%s/%s.vmat'%(OUT,name),'w',newline='\n').write('// ttt_terrortrain: outside that drives past (AI-generated)\nLayer0\n{\n'+t+'}\n'); print(name,col.shape,flush=True)
blur=lambda a,s: ndi.gaussian_filter1d(a,s,axis=1,mode='wrap')
def tex():
    n=2048; g=np.asarray(Image.open('D:/work/terrortrain/src/addon/materials/de_train/train_grass_floor_01.png').convert('RGB').resize((256,256),Image.LANCZOS),np.float32)/255
    # grass: 2048 u along (x), 1024 across
    h,w=1024,2048; G=np.tile(g,(4,8,1)); l=G.mean(2); hf=np.clip(l/ndi.gaussian_filter(l,24,mode='wrap'),.5,1.6); a=big(h,w,70,170,701); b=big(h,w,28,60,702); c=big(h,w,10,20,703); C=ramp(.45+.2*a+.14*b,'2E3A1A','46522A','616838'); dry=ss(.4,1.6,b+.5*c); C=C*(1-.75*dry[...,None])+ramp(.5+.2*c,'6E6638','88794A')*.75*dry[...,None]; dirt=ss(1.2,1.9,.8*a+.8*c); C=C*(1-.8*dirt[...,None])+hexc('57462F')*.8*dirt[...,None]; tuft=ss(1.0,1.6,gn(h,w,7,9,704)); C=C*(1-.4*tuft[...,None])*hf[...,None]**.9
    put('grass',blur(C,5),None,W=2048,upp=1)
    # ballast 1024 u along, 256 across at 2 px
    h,w=512,2048; st=np.abs(gn(h,w,2.2,2.6,711)); st2=gn(h,w,5,6,712); lo=big(h,w,40,90,713); C=ramp(.42+.16*st+.08*st2+.09*lo,'3A3530','6B645B','A39A8D'); weed=ss(1.7,2.3,gn(h,w,9,14,714)+.4*lo); C=C*(1-.6*weed[...,None])+hexc('55602F')*.6*weed[...,None]; put('ballast',blur(C,20),None,W=1024,surf='gravel')
    # the track bed: 1024 along, 215 across: ballast, 25 sleepers, darker middle
    h,w=512,2048; y,x=np.mgrid[0:h,0:w].astype(np.float32); Y=(y+.5)/h*215-107.5; X=(x+.5)/w*1024; p=1024/25; k=np.floor(X/p); d=np.abs(X-(k+.5)*p); r=np.random.default_rng(5).normal(0,1,25)[k.astype(int)]
    C2=ramp(.42+.16*st+.08*st2+.09*lo,'3A3530','6B645B','A39A8D'); C2=C2*(1-.3*np.exp(-(Y/46)**2)[...,None]); sl=ss(11.5,9.5,d)*ss(56,53,np.abs(Y-r)); S=ramp(.5+.12*r+.1*gn(h,w,2,30,721),'2B221B','453729','5F4F3E'); C2=C2*(1-sl[...,None])+S*sl[...,None]; oil=np.exp(-((np.abs(Y)-6)/9)**2)*.25; C2*=1-oil[...,None]; put('track',blur(C2,17),None,W=1024,surf='gravel')
    # stone wall: 2048 along, 242 high
    h,w=512,2048; src=np.asarray(Image.open('D:/work/terrortrain/src/addon/materials/scroll/scroll_portcliff001.png').convert('RGB'),np.float32)/255; s=Image.fromarray((src*255).astype(np.uint8)).resize((512,512),Image.LANCZOS); C=np.tile(np.asarray(s,np.float32)/255,(1,4,1)); a=big(h,w,60,110,731); m=ss(.7,1.6,a+.5*gn(h,w,9,14,732)); y=np.linspace(0,1,h)[:,None]; C=C*(1+.13*a[...,None]); C=C*(1-.55*m[...,None])+hexc('4B5228')*C.mean(2,keepdims=True)*1.7*.55*m[...,None]; wet=ss(.9,1.6,gn(h,w,60,7,733))*(1-y); C*=(1-.35*wet[...,None])*(1-.35*ss(.86,1,y))[...,None]; put('wall',blur(C,4),(np.clip(C.mean(2),0,1)*3.),W=2048,surf='rock')
    # paling fence: 1024 along, 106 high: posts and rails, the palings one see-through veil
    h,w=256,2048; y,x=np.mgrid[0:h,0:w].astype(np.float32); X=(x+.5)/2; Y=(y+.5)/h*106; p=1024/85; k=np.floor(X/p).astype(int); d=np.abs(X-(k+.5)*p); r=np.random.default_rng(6).normal(0,1,85)[k]; gap=np.random.default_rng(7).random(85)[k]<.04; bay=np.random.default_rng(11).normal(0,1,8)[np.floor(X/128).astype(int)%8]; low=np.random.default_rng(12).random(8)[np.floor(X/128).astype(int)%8]; pal=(d<4.3)&(Y>6+1.8*r+9*(low>.8))&~gap; rail=(np.abs(Y-26)<3)|(np.abs(Y-84)<3); post=np.abs((X+64)%128-64)<4.5; M=np.where(pal|rail|post,1.,0.); C=ramp(.5+.13*r+.2*bay+.08*gn(h,w,20,2,741)+.12*big(h,w,30,60,742),'6E675B','938B7C','B2AA99'); C=np.where((rail&~pal)[...,None],C*.7,C); C=np.where(post[...,None],C*.45,C); Mb=blur(M,6); Cb=blur(C*M[...,None],6)/np.maximum(Mb,.02)[...,None]; put('fence',Cb,None,np.clip(Mb*1.12,0,1),W=1024,twosided=True,surf='Wood')
    # what stands on the passing model (no scroll)
    import stock
    v='models/foliage/trees/poplar/tree_poplar_billboard'; import vtexread as X_; L=[q+'_c' for q in X_.refs(X_.vpk_read(v+'.vmat_c'))]; c=stock.dec([q for q in L if 'billboard_color' in q.lower()][0]).convert('RGBA').resize((2048,2048),Image.LANCZOS); al=c.getchannel('A'); c=c.convert('RGB')
    a=np.asarray(c,np.float32)/255; m=np.asarray(al,np.float32)/255; f=np.where((m>.5)[...,None],a,0); w_=ndi.gaussian_filter((m>.5).astype(np.float32),6); f=np.dstack([ndi.gaussian_filter(f[...,i],6) for i in range(3)])/np.maximum(w_,1e-3)[...,None]; a=np.where((m>.5)[...,None],a,np.where((w_>1e-3)[...,None],f,.22)); put('poplar',a*.92,None,ss(.08,.45,ndi.gaussian_filter(m,.8)),scroll=False,rough=1.,test=True,skin=True,surf='foliage')
    q=stock.dec([z+'_c' for z in X_.refs(X_.vpk_read('materials/de_cache/misc/ch2_tree_card_001.vmat_c')) if 'color' in z.lower()][0]).convert('RGBA'); a=np.asarray(q,np.float32)/255; m=a[...,3]; put('grove',a[...,:3]*np.array([.92,.95,.8]),None,ss(.1,.45,m),scroll=False,rough=1.,test=True,skin=True,surf='foliage')
    n=256; put('timber',ramp(.5+.18*gn(n,n,40,2,751)+.06*gn(n,n,1,1,752),'2C241C','4A3D30','6A5A48'),None,scroll=False,surf='Wood'); put('paint',ramp(.5+.1*gn(n,n,20,20,753),'C9C4B6','DDD9CC'),None,scroll=False,surf='metal'); put('red',ramp(.5+.1*gn(n,n,20,20,754),'8A1D18','A52A22'),None,scroll=False,surf='metal'); put('black',ramp(.5+.1*gn(n,n,20,20,755),'121315','1D1E21'),None,scroll=False,surf='metal'); put('rail',ramp(.5+.12*gn(n,n,3,40,756),'4A3A30','6E5B4E','8D8078'),None,scroll=False,rough=.4,surf='metal')
    y,x=np.mgrid[0:512,0:512].astype(np.float32); X,Y=x/512*128,y/512*128; j=np.floor(Y/4); xo=(X+(j%2)*5)%10; g_=(np.minimum(Y%4,4-Y%4)<.3)|(np.minimum(xo,10-xo)<.3); r=np.random.default_rng(8).normal(0,1,(64,64))[j.astype(int)%64,np.floor((X+(j%2)*5)/10).astype(int)%64]; C=ramp(.5+.15*r+.06*gn(512,512,2,2,757),'5A2A1E','7E4230','9A5A44'); C=np.where(g_[...,None],hexc('9C9484')*.8,C); put('brick',C,None,scroll=False,surf='brick')
    row=np.floor(Y/6); xo=(X+(row%2)*4)%8; C=ramp(.5+.18*np.random.default_rng(9).normal(0,1,(64,64))[row.astype(int),np.floor((X+(row%2)*4)/8).astype(int)%64]-.25*(Y%6<1),'3A2620','5A382C','74493A'); put('tiles',C,None,scroll=False,surf='tile')
# ---------------------------------------------------------------- the ground's cross section (world x -> z)
SEC=[(-2000,536),(-1728,536),(-1386,285),(-1176,100),(-753,-22),(-666,-22),(-585,-52),(-563,-72),(-493,-96),(-431,-96),(-383,-84),(-264,-84),(-216,-96),(-69,-96),(-21,-84),(98,-84),(146,-96),(216,-96),(286,-72),(367,-52),(403,-23),(443,177),(464,219),(488,232),(540,232),(802,363),(1504,600)]
gz=lambda x: float(np.interp(x,[a for a,_ in SEC],[b for _,b in SEC]))
class G:
    """one thing on its own bone; world units round its foot"""
    def __init__(s,x,y,h): s.x,s.y,s.h=x,y,h; s.t=[]
    def tri(s,m,P,U,N=None):
        P=np.asarray(P,float); n=np.cross(P[1]-P[0],P[2]-P[0]); n=n/max(np.linalg.norm(n),1e-9); s.t.append((m,P,U,[n]*3 if N is None else N))
    def quad(s,m,P,U,N=None): s.tri(m,[P[i] for i in(0,1,2)],[U[i] for i in(0,1,2)],None if N is None else [N[i] for i in(0,1,2)]); s.tri(m,[P[i] for i in(0,2,3)],[U[i] for i in(0,2,3)],None if N is None else [N[i] for i in(0,2,3)])
    def tube(s,m,a,b,r0,r1,n=6,cap=True):
        a,b=np.array(a,float),np.array(b,float); d=b-a; L=np.linalg.norm(d); d/=L; h=np.array((0,0,1.)) if abs(d[2])<.9 else np.array((1.,0,0)); u=np.cross(d,h);u/=np.linalg.norm(u);v=np.cross(d,u); c=[u*math.cos(2*math.pi*i/n)+v*math.sin(2*math.pi*i/n) for i in range(n+1)]
        for i in range(n): s.quad(m,[a+c[i]*r0,a+c[i+1]*r0,b+c[i+1]*r1,b+c[i]*r1],[(i/n,0),((i+1)/n,0),((i+1)/n,L/64),(i/n,L/64)],[c[i],c[i+1],c[i+1],c[i]])
        if cap:
            for i in range(1,n-1): s.tri(m,[b+c[0]*r1,b+c[i]*r1,b+c[i+1]*r1],[(.1,.1)]*3)
    def box(s,m,lo,hi,t=64.):
        l,h=np.array(lo,float),np.array(hi,float)
        for ax in range(3):
            for sg in (0,1):
                o=[(ax+1)%3,(ax+2)%3]; q=[]
                for a,b in ((0,0),(1,0),(1,1),(0,1)): p=np.zeros(3); p[ax]=(l,h)[sg][ax]; p[o[0]]=(l,h)[a][o[0]]; p[o[1]]=(l,h)[b][o[1]]; q.append(p)
                if not sg: q=q[::-1]
                uv=[((p[0] if ax!=0 else p[1])/t,-p[2]/t if ax!=2 else p[1]/t) for p in q]; s.quad(m,q,uv)
    def card(s,m,w,h,uv,ang=0.,o=(0,0,0),n=2):
        for k in range(n):
            a=ang+k*math.pi/n; e=np.array((math.cos(a),math.sin(a),0)); r=e*w/2; o_=np.array(o,float); up=np.array((0,0,h)); g=np.array((math.sin(a),-math.cos(a),0)); P=[o_-r,o_+r,o_+r+up,o_-r+up]; U=[(uv[0],uv[3]),(uv[2],uv[3]),(uv[2],uv[1]),(uv[0],uv[1])]
            for sg in (1,-1):     # a face for each side, its normals towards the viewer: upright cards with normals pointing up mirror the sky and go white
                N=[sg*g+e*q*.6+np.array((0,0,.35)) for q in (-1,1,1,-1)]; N=[q/np.linalg.norm(q) for q in N]; i=(0,1,2,3) if sg>0 else (1,0,3,2); s.quad(m,[P[j] for j in i],[U[j] for j in i],[N[j] for j in i])
# crops of the two tree pictures (u0,v0,u1,v1) and height over width
POP=[(0,.0,.16,.54),(.18,0,.35,.54),(.37,0,.545,.545),(.56,0,.745,.545),(.76,0,.875,.48),(.88,0,1,.48),(0,.555,.09,.95),(.1,.555,.2,.95)]; SHR=[(.21,.555,.345,.82),(.365,.555,.475,.82)]; GRO=[(0,.02,1.,1.)]*3
def things():
    r=np.random.default_rng(77); L=[]; P=LEN/16
    for i in range(16):                                                         # telegraph poles, wires to the next one
        x=-628.; g=G(x,A0+(i+.5)*P,340); g.tube('timber',(0,0,-20),(0,0,322),5.5,4.,7)
        for z,w in ((300,44),(272,44)): 
            g.box('timber',(-w,-3,z-3.5),(w,3,z+3.5))
            for q in (-38,-20,20,38): g.tube('paint',(q,0,z+3),(q,0,z+11),2.2,1.4,5)
        for q,z in ((-38,311),(-20,311),(20,311),(38,311),(-38,283),(38,283)):
            s=[(q,P*k/8,z-34*4*(k/8)*(1-k/8)) for k in range(9)]
            for a,b in zip(s,s[1:]): g.tube('black',a,b,.75,.75,3,False)
        L.append(g)
    for y,x,sg in ((-3900,322,1),(3400,322,-1)):                                 # signals beside the second track
        g=G(x,y,300); g.box('paint',(-9,-9,-20),(9,9,10)); g.tube('paint',(0,0,0),(0,0,262),4.5,3.2,7); g.tube('black',(0,0,262),(0,0,276),2,.3,6); g.box('red' if sg>0 else 'paint',(-3,-4.,222),(-66,-2.2,237)); g.box('paint' if sg>0 else 'red',(-44,-4.6,222),(-50,-4.1,237)); g.box('black',(-8,-10,190),(8,-2,214)); g.tube('black',(9,3,0),(9,3,262),1,1,4); g.tube('black',(-9,3,0),(-9,3,262),1,1,4); 
        for z in range(14,260,14): g.box('black',(-9,2.4,z),(9,3.6,z+1.2))
        L.append(g)
    def hut(x,y,a,b,h,rf,ch=True):
        g=G(x,y,h+rf+40); g.box('brick',(-a,-b,-60),(a,b,h),128); 
        for s in (-1,1): g.quad('tiles',[(-a*s*1.16,-b*1.1*s,h-8),(-a*s*1.16,b*1.1*s,h-8),(0,b*1.1*s,h+rf),(0,-b*1.1*s,h+rf)][::1],[(-b/64,a/60),(b/64,a/60),(b/64,0),(-b/64,0)])
        for s in (-1,1): g.tri('brick',[(-a*s*-1,b*s,h),(a*s*-1,b*s,h),(0,b*s,h+rf-6)],[(a/128,-h/128),(-a/128,-h/128),(0,-(h+rf)/128)])
        for s in (-1,1):
            for q in (-.5,.5): g.box('paint',(s*a-1.5,q*b-15,h*.42),(s*a+1.5,q*b+15,h*.42+40)); g.box('black',(s*a-2,q*b-11,h*.42+4),(s*a+2,q*b+11,h*.42+36))
            g.box('timber',(s*a-1.6,-14,-20),(s*a+1.6,14,h*.42+34))
        if ch: g.box('brick',(-a*.3-9,b*.5-9,h),(-a*.3+9,b*.5+9,h+rf+26),128)
        return g
    L+= [hut(-1010,-1500,70,95,96,58),hut(980,2900,85,130,110,72),hut(-590-90,6000,34,38,84,30,False)]
    for i in range(14):                                                          # kilometre stones
        g=G(262 if i%2 else -545,A0+(i+.3)*LEN/14,60); g.box('paint',(-7,-5,-12),(7,5,34)); g.box('black',(-5,-5.4,16),(5,5.4,27)); L.append(g)
    def far(x0,x1,n,mk):
        for i in range(n): y=A0+(i+r.uniform(.1,.9))*LEN/n; x=r.uniform(x0,x1); L.append(mk(x,y))
    def pop(x,y):
        g=G(x,y,560)
        for k in range(r.integers(1,4)): c=POP[r.integers(8)]; h=r.uniform(300,520); w=h*(c[2]-c[0])/(c[3]-c[1]); dx,dy=(0,0) if not k else (r.uniform(-60,60),r.uniform(-150,150)); g.card('poplar',w,h,c,r.uniform(0,1.5),(dx,dy,gz(x+dx)-gz(x)-6))
        return g
    def gro(x,y): g=G(x,y,520); c=GRO[r.integers(3)]; h=r.uniform(210,330); w=h*(c[2]-c[0])*2/(c[3]-c[1]); g.card('grove',w,h,c,r.uniform(-.35,.35)+math.pi/2,(0,0,-14)); return g
    def shr(x,y):
        g=G(x,y,190)
        for k in range(r.integers(2,5)): c=SHR[r.integers(2)]; h=r.uniform(60,130); w=h*(c[2]-c[0])/(c[3]-c[1])*1.5; dx,dy=r.uniform(-26,26),r.uniform(-90,90); g.card('poplar',w,h,c,r.uniform(0,1.5),(dx,dy,gz(x+dx)-gz(x)-8))
        return g
    far(-1900,-1150,13,pop); far(620,1420,13,pop); far(-1750,-1250,9,gro); far(700,1400,9,gro); far(-1130,-790,18,shr); far(500,760,16,shr); far(-800,-770,7,pop); far(560,640,6,pop)
    return L
def ypos(y0,t): return A0+((y0-A0+V*t)%LEN)
def sink(y,h):
    e=np.minimum(y-A0,B0-y); return (h+70)*(1-ss(330.,1500.,e))
R9=lambda p:(p[1],-p[0],p[2])
def model():
    L=things(); S=1/16; nod=['nodes','0 "root" -1']+['%d "thing_%02d" 0'%(i+1,i) for i in range(len(L))]+['end']; pos=lambda g,t:(lambda y:(g.x*S,y*S,(gz(g.x)-sink(y,g.h))*S))(ypos(g.y,t))
    o=['version 1']+nod+['skeleton','time 0','0 0 0 0 0 0 0']; bind=[(g.x*S,g.y*S,gz(g.x)*S) for g in L]; o+=['%d %.5f %.5f %.5f 0 0 0'%(i+1,*R9(p)) for i,p in enumerate(bind)]+['end','triangles']; n=0
    for i,g in enumerate(L):
        for m,P,U,N in g.t:
            n+=1; o.append(m)
            for p,u,k in zip(P,U,N): q=R9(p*S+np.array(bind[i])); a=R9(np.asarray(k)/max(np.linalg.norm(k),1e-9)); o.append('%d %.5f %.5f %.5f %.4f %.4f %.4f %.5f %.5f 1 %d 1.0'%(i+1,*q,*a,u[0],1-u[1],i+1))
    o.append('end'); d=ST+'/'+MD+'/passing'; open(d+'/passing.smd','w',newline='\n').write('\n'.join(o)+'\n')
    o=['version 1']+nod+['skeleton']
    for f in range(NF+1):
        o+=['time %d'%f,'0 0 0 0 0 0 0']+['%d %.5f %.5f %.5f 0 0 0'%(i+1,*R9(pos(g,(f%NF)/FPS))) for i,g in enumerate(L)]
    open(d+'/anims/pass.smd','w',newline='\n').write('\n'.join(o+['end'])+'\n')
    ms=sorted({t[0] for g in L for t in g.t}); rm=''.join('\t\t\t\t\t\t\t{\n\t\t\t\t\t\t\t\tfrom = "%s.vmat"\n\t\t\t\t\t\t\t\tto = "%s/%s.vmat"\n\t\t\t\t\t\t\t},\n'%(m,REL,m) for m in ms)
    open(ST+'/'+MD+'/passing.vmdl','w',newline='\n').write(VMDL%dict(remaps=rm,d=MD+'/passing',fps=FPS)); json.dump([(g.x,g.y,g.h) for g in L],open('D:/work/terrortrain/move/things.json','w')); print('things',len(L),'triangles',n,'frames',NF+1,'V %.1f'%V)
VMDL=open('D:/work/terrortrain/move/template.vmdl').read() if os.path.exists('D:/work/terrortrain/move/template.vmdl') else ''
def map_():
    import dmx,vmaplib,vmesh,look; from dmx import Element,T_ELEMENT,T_STRING,T_VEC3,T_INT,T_UINT64,ARRAY
    d=dmx.DMX.load('D:/work/terrortrain/src/addon/maps/ttt_terrortrain_3dskybox.vmap'); vmaplib.init(d,ST); W=d.root.get('world'); px=dict(grass=(2048,1024),ballast=(2048,512),track=(2048,512),wall=(2048,512),fence=(2048,256),rail=(256,256)); look.PX.update({}); 
    for k,v in px.items(): vmesh.TEX_SIZE[REL+'/%s.vmat'%k]=v
    look.px=lambda m: px.get(os.path.basename(m)[:-5],(512,512)); n={}
    for c,o in list(look.tree(W)):
        if c.type!='CMapMesh': continue
        ms=look.Mesh(c)
        for i,K,P in ms.F:
            old=ms.mat(i); k=os.path.basename(old)[:-5]
            if not k.startswith('scroll_'): continue
            Q_=(P-CAM)*16; x0,x1=Q_[:,0].min(),Q_[:,0].max(); y=Q_[:,1]; zz=Q_[:,2]; xx=Q_[:,0]
            if k=='scroll_grass': m='grass';uv=np.c_[y/2048,(xx+(zz if x1>430 else -zz)*.5)/1024]
            elif k=='scroll_portcliff001': m='wall';uv=np.c_[y/2048,(219-zz)/242]
            elif k=='scroll_metalfence003a': m='fence';uv=np.c_[y/1024,np.clip((83-zz)/106,.004,.996)]
            elif k=='scroll_gravelfloor002b': m='track';b=-431. if x1<-200 else -69.;uv=np.c_[y/1024,(xx-b)/215]
            else: m='ballast';uv=np.c_[y/1024,xx/256]
            if k=='scroll_gravelfloor002a' and zz.min()>80: m='fence'; uv=np.c_[y/1024,np.full(len(y),.05)+(xx-x0)*1e-4]
            ms.setmat(i,REL+'/%s.vmat'%m,old,uv,K,P); n[m]=n.get(m,0)+1
    # rails: four bars, they look the same standing or driving
    for cx in (-323.5,38.5):
        for s in (-1,1):
            a=np.array(((cx+s*30-2.6,A0,-85),(cx+s*30+2.6,B0,-76)))/16+CAM; me=look.box(a[0],a[1],REL+'/rail.vmat',.06,(4.,2.))
    for (mat,cell,sm,sh),(v,f,u) in look.SOUP.items(): m=vmesh.polymesh_open(v,f,[mat]*len(f),uvs=u,smooth=sm); vmesh.mesh_node(m,'move',physics='none')
    P=dict(targetname='passing',model=MD+'/passing.vmdl',IdleAnim='pass',IdleAnimationLoopMode='ANIM_LOOP_MODE_LOOPING',StartingAnimationLoopMode='ANIM_LOOP_MODE_NOT_LOOPING',AnimateOnServer='0',randomizecycle='0',use_animgraph='0',solid='0',disableshadows='1',StartDisabled='0',rendercolor='255 255 255',renderamt='255',fademindist='-1',fademaxdist='0',rendertocubemaps='0',CreateNavObstacle='0')
    vmaplib.ent('prop_dynamic',tuple(CAM),(0,0,0),'move',**P)
    lo,hi=np.array((1040.,30.,-384.)),np.array((1290.,970.,-300.)); vmaplib.ent('env_combined_light_probe_volume',(1184.,468.,-345.),(0,0,0),'move',StartDisabled='0',cubemaptexture='',bakenearz='2.0',bakefarz='4096.0',lightgroup='',moveable='0',lightprobetexture='',box_mins='%f %f %f'%tuple(lo-(1184,468,-345)),box_maxs='%f %f %f'%tuple(hi-(1184,468,-345)),voxel_size='12.0',flood_fill='1',voxelize='1',light_probe_volume_from_cubemap='0',storage='-1',indoor_outdoor_level='0',edge_fade_dists='0 0 0',clientSideEntity='1')
    W.get('children').extend(vmaplib.new_children); d.save(ST+'/maps/ttt_terrortrain_3dskybox.vmap'); print(n,'new nodes',len(vmaplib.new_children))
if __name__=='__main__':
    for a in sys.argv[1:]:
        if a in('tex','all'): tex()
        if a in('model','all'): model()
        if a in('map','all'): map_()
