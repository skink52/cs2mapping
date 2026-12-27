"""what is placed by looking at the map (rays against the old faces): carpets, wall lamps, pictures, racks, deck lamps, decals, light, probes"""
import numpy as np, math, rt, copy, collections
from dmx import *
_S=None
def scene():
    global _S
    if _S is None: _S=rt.Scene('D:/work/terrortrain/out/faces.pkl','D:/work/terrortrain/src/addon')
    return _S
def cast(p,d,far=600.):
    s=scene(); d=np.array(d,float); t,i,_,_=rt.hit(np.array(p,float),d/np.linalg.norm(d),s.N,s.V0,s.E1,s.E2,s.UV,s.MI,s.tex,s.off,s.wh,far,True)
    if i<0: return None
    f=s.R[s.FI[i]]; o=f[3]; return t,np.array(p)+np.array(d)/np.linalg.norm(d)*t,s.TN[i],f[2][10:-5],('world' if o<0 else s.E[o][4]['classname'])
def flat(c,n,up,w,h,allow=None,tol=.6):
    """is there one flat, free wall of w x h round c?"""
    c,n,up=map(lambda q:np.array(q,float),(c,n,up)); r=np.cross(up,n)
    for a in (-.5,0,.5):
        for b in (-.5,0,.5):
            q=cast(c+n*14+r*w*a+up*h*b,-n,40)
            if q is None or abs(q[0]-14)>tol or q[4]!='world' or (allow and not any(k in q[3] for k in allow)): return False
    return True
WALLS=('wall01b','wall02b','wall03b','wall04pnl','woodwall016a','offdesktop')
CARS=[(-3072,-2232),(-2232,-1378),(-1378,-528),(-528,325),(325,1175),(1175,2028),(2028,2880),(2880,3720)]
def run(L,W,ents,wins,rng,note):
    M=L.M; V=lambda *a:np.array(a,float); Z=V(0,0,1)
    cls=lambda e:e.get('entity_properties').get('classname')
    # ---- runner carpets
    for x,y0,y1,w,f in ((-322,-1340,-575,60,-49),(-322,-425,285,60,-49),(-285,1216,1930,52,-49),(-268,-1335,-640,48,74),(-398,-485,285,48,74),(-256,1216,1985,48,74),(-400,2070,2840,48,74)):
        ys=np.arange(y0,y1+.1,8.); ok=[]
        for y in ys:
            q=[cast((x+a*w,y,f+58),(0,0,-1),70) for a in (-.52,-.25,0,.25,.52)]; ok.append(all(k is not None and abs(k[1][2]-f)<.6 and k[4]=='world' for k in q))
        i=0
        while i<len(ys):
            if not ok[i]: i+=1; continue
            j=i
            while j+1<len(ys) and ok[j+1]: j+=1
            a,b=ys[i],ys[j]; i=j+1
            if b-a<120: continue
            n=int(np.ceil((b-a)/128)); 
            for k in range(n):
                p,q=a+k*128,min(b,a+(k+1)*128); z=f+.3; L.add(M('runner'),[(x-w/2,p,z),(x+w/2,p,z),(x+w/2,q,z),(x-w/2,q,z)],[[0,1,2,3]],[[(0,0),(1,0),(1,-(q-p)/128),(0,-(q-p)/128)]],None,shadows=False)
            for s in (-1,1): L.sweep([(x+s*w/2,a,f),(x+s*w/2,b,f)],[(0,-.9),(.3,-.9),(.62,-.35),(.62,.35),(.3,.9),(0,.9)],(0,0,1),M('brass'),tile=(32,16))
            for y in (a,b): L.sweep([(x-w/2,y,f),(x+w/2,y,f)],[(0,-1.1),(.35,-1.1),(.7,-.4),(.7,.4),(.35,1.1),(0,1.1)],(0,0,1),M('brass'),tile=(32,16))
            note['runner']+=1; note['runner u']+=int(b-a)
    # ---- wall lamps in the wide gaps between two windows
    g=collections.defaultdict(list)
    for w,y0,y1,z0,z1,k in wins:
        if k=='fancy': g[(w,z0>60)].append((y0,y1))
    lamps=[]
    for (w,upper),R in g.items():
        R.sort(); q=0
        for (a,b),(c,d) in zip(R,R[1:]):
            if 24<c-b<130:
                q+=1; y=(b+c)/2; x,s=(-434.,1.) if w else (-211.,-1.); z=(74 if upper else -49)+80
                if flat((x,y,z),(s,0,0),Z,9,16,WALLS): lamps.append((x,s,y,z))
    for x,s,y,z in lamps:
        B=M('brass'); L.sweep([(x,y,z-6.5),(x,y,z+6.5)],[(0,-2.2),(.35,-2.2),(.75,-1.5),(.75,1.5),(.35,2.2),(0,2.2)],(s,0,0),B,tile=(32,16)); L.rod((x+s*.6,y,z-2.5),(x+s*3.4,y,z-3.4),.45,B); L.rod((x+s*3.4,y,z-3.7),(x+s*3.4,y,z-.6),.45,B)
        c=(x+s*3.4,y,z-1.); L.revolve(c,[(0,-.2),(1.5,.1),(1.9,.7)],B,14); L.revolve(c,[(1.5,.5),(2.3,1.8),(2.5,3.4),(2.2,5.4),(2.7,6.8)],M('opal'),14,shadows=False); L.revolve(c,[(2.7,6.8),(2.1,5.4),(0,5.2)],M('opal'),14,shadows=False); note['wall lamp']+=1
    # ---- pictures: end and partition walls
    def frame(c,n,w,h,mat,uv=(0,0,1,1)):
        c,n=np.array(c,float),np.array(n,float); r=np.cross(Z,n); P=[c-r*w/2-Z*h/2,c+r*w/2-Z*h/2,c+r*w/2+Z*h/2,c-r*w/2+Z*h/2]; u=np.cross(n,P[1]-P[0]); P=P if u[2]<0 else P[::-1]
        L.sweep(P,[(0,0),(1.0,0),(1.3,.4),(1.0,.9),(1.5,1.6),(1.1,2.3),(0,2.5)],n,M('mahogany_trim'),closed=True); L.quad(c+n*.35,r,Z,w,h,mat,uv); note['picture']+=1
    want=[('poster_a',20,30),('timetable',26,26),('poster_b',20,30),('linemap',52,13)]; done=[]; k=0
    for f in (-49.,74.):
        for y in np.arange(-1330,2830,24.):
            for x in (-412,-398,-380,-350,-322,-290,-262,-244):
                for sy in (1,-1):
                    q=cast((x,y,f+66),(0,sy,0),30)
                    if q is None or q[4]!='world' or abs(q[2][1])<.95 or not any(t in q[3] for t in WALLS): continue
                    n=np.round(q[2]); m,w,h=want[k%4]; c=q[1].copy(); c[2]=f+66
                    if any(np.linalg.norm(c-d)<150 for d in done): continue
                    for m,w,h in (want[k%4],want[(k+1)%4],want[(k+2)%4]):
                        if flat(c,n,Z,w+7,h+7,WALLS): frame(c,n,w,h,M(m)); done.append(c); k+=1; break
    # ---- luggage racks in the lounge car
    from vmaplib import ent
    for f,z in ((-49.,54.),(74.,177.)):
        for x,s in ((-434.,1.),(-211.,-1.)):
            a,b=(-470.,284.) if f<0 else (-330.,284.); B=M('brass'); xs=[x+s*t for t in (3.2,7.4,11.6,15.8,20.)]
            for q in xs: L.rod((q,a,z),(q,b,z),.32,B,6)
            L.rod((xs[-1],a,z+2.6),(xs[-1],b,z+2.6),.4,B,6)
            for y in np.arange(a+6,b,(b-a-12)/round((b-a)/64)): L.rod((x+s*.3,y,z-.55),(xs[-1],y,z-.55),.42,B,6); L.rod((x+s*.6,y,z-7),(xs[-2],y,z-.6),.42,B,6); L.rod((xs[-1],y,z-.6),(xs[-1],y,z+2.6),.4,B,6)
            y=a+rng.uniform(30,70)
            while y<b-30:
                yaw=90+rng.uniform(-7,7); ent('prop_static',(x+s*13.6,y,z+6.6),(0,yaw,90),L.G,model='models/props_c17/suitcase001a.vmdl',solid='0',skin='0',rendercolor='255 255 255' if rng.random()<.5 else '176 150 128',disableshadows='1',bakelighting='0',fademindist='-1',fademaxdist='0'); note['suitcase']+=1; y+=rng.uniform(70,190)
    # ---- lamps along the open deck
    pl=next(e for e,p in ents if p.get('classname')=='light_omni2'); 
    def clone(e,o,**kw):
        import vmaplib
        n=Element(e.type,e.name); n.attrs=[list(a) for a in e.attrs]; p=e.get('entity_properties'); q=Element(p.type,p.name); q.attrs=[list(a) for a in p.attrs]; n.set('entity_properties',T_ELEMENT,q); r=e.get('relayPlugData'); 
        if r is not None: z=Element(r.type,r.name); z.attrs=[[a[0],a[1],list(a[2]) if isinstance(a[2],list) else a[2]] for a in r.attrs]; n.set('relayPlugData',T_ELEMENT,z)
        n.set('connectionsData',T_ELEMENT+ARRAY,[]); n.set('children',T_ELEMENT+ARRAY,[]); n.set('nodeID',T_INT,vmaplib.node_id()); n.set('referenceID',T_UINT64,vmaplib.rng.getrandbits(63)); n.set('transformPin',T_ELEMENT,vmaplib.transform_pin()); n.set('origin',T_VEC3,tuple(map(float,o))); n.set('angles',T_QANGLE,(0.,0.,0.))
        for k,v in kw.items(): q.set(k,T_STRING,str(v))
        vmaplib.new_children.append(n); return n
    I=M('iron')
    for i,y in enumerate(np.linspace(440,1060,5)):
        for x,s in ((-433.,1.),(-212.,-1.)):
            L.revolve((x,y,74),[(3.,0),(3.,1.2),(2.2,2.),(1.7,6),(1.15,8),(1.0,60),(1.6,61),(1.6,62.5),(.9,63.5),(.9,66),(2.4,68),(2.8,69.2)],I,12); c=(x,y,74+69.2); L.revolve(c,[(2.5,-.2),(4.2,2.2),(4.8,5.2),(4.2,8.2),(2.4,10.2)],M('opal'),16,shadows=False); L.revolve(c,[(2.9,9.9),(2.5,10.8),(1.2,11.8),(.9,13.4),(0,14.4)],I,12); note['deck lamp']+=1
            clone(pl,(x+s*7,y,74+74),color='255 196 128',brightness_lumens='420',brightness='-1.25',range='420',brightness_units='1',targetname='')
    for y in (3745.,3835.):
        for x,s in ((-425.,1.),(-220.,-1.)):
            pass
    # ---- light: warmer rooms, cooler shade outside
    for e,p in ents:
        c=p.get('classname'); y=e.get('origin')[1]
        if c in('light_omni2','light_barn') and (p.get('targetname') or '')=='':
            col=tuple(int(float(v)) for v in p.get('color').split()[:3]); r=None
            if min(col)<150: continue
            if L.FANCY[0]<y<L.FANCY[1]: r='255 214 164'
            elif y<-2210: r='255 222 176'
            elif y>2900: r='255 212 150'
            if r: p.set('color',T_STRING,r); note['light colour']+=1
            if y<-2210 or y>2900:
                p.set('brightness_lumens',T_STRING,'%d'%round(float(p.get('brightness_lumens'))*1.8)); p.set('brightness',T_STRING,'%.5f'%(float(p.get('brightness'))+.848)); note['light stronger']+=1
        if c=='light_environment': p.set('skycolor',T_STRING,'158 186 222'); p.set('skyintensity',T_STRING,'0.420000')
    # ---- light probes and reflections: one volume a deck and carriage, one round the whole train
    pv=next(e for e,p in ents if p.get('classname')=='env_combined_light_probe_volume')
    def vol(o,lo,hi,vox,pri):
        o=np.array(o,float); clone(pv,o,box_mins='%f %f %f'%tuple(np.array(lo)-o),box_maxs='%f %f %f'%tuple(np.array(hi)-o),voxel_size='%.1f'%vox,flood_fill='1',indoor_outdoor_level=str(pri),edge_fade_dists='0 0 0',targetname=''); note['probe volume']+=1
    def air(y0,y1,z):
        best=None
        for y in np.linspace((y0+y1)/2,(y0+y1)/2+1,1).tolist()+sorted(np.arange(y0+80,y1-80,16.),key=lambda v:abs(v-(y0+y1)/2)):
            for x in (-322,-300,-270,-380,-250):
                h=[cast((x,y,z),d) for d in ((1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1))]; 
                m=min([99]+[q[0] for q in h if q is not None]); full=h[4] is not None and h[5] is not None
                if full and (best is None or m>best[0]+4): best=(m,x,y)
                if best and best[0]>45: return best
        return best
    for (a,b) in CARS:
        for lo,hi,z in ((-52.,71.,10.),(71.,199.,132.)):
            if a==325 and lo>0: vol((-322,520,190),(-441,a,71),(-204,b,330),24,0); continue
            if a==2880:
                if lo<0: q=air(a,b,20.); vol((q[1],q[2],20),(-441,a,-52),(-204,b,199),20,0)
                continue
            q=air(a,b,z); vol((q[1],q[2],z),(-441,a,lo),(-204,b,hi),16,0); note['probe clear %d'%q[0]]+=1
    vol((-322,750,300),(-640,-3300,-130),(-20,4100,460),64,-1)
    # the old window volumes would stand in the same place at the same rank: they go
    old=[e for e,p in ents if p.get('classname')=='env_combined_light_probe_volume']
    def drop(e):
        for c in e.get('children') or []: drop(c)
        q=e.get('children')
        if q: q[:]=[x for x in q if not any(x is k for k in old)]
    drop(W); note['old volumes out']=len(old)
    # ---- decals
    X=V(1,0,0); Y=V(0,1,0)
    def wall_dec(name,n_,ys,zs,wh,allow=None,xs=(-322,)):
        k=0
        for _ in range(4000):
            if k>=n_: break
            y=rng.uniform(*ys); z=rng.uniform(*zs); x=rng.choice(xs); d=[(1,0,0),(-1,0,0),(0,1,0),(0,-1,0)][rng.integers(4)]; q=cast((x,y,z),d)
            if q is None or q[4]!='world' or abs(q[2][2])>.05 or 'glass' in q[3] or (allow and not any(t in q[3] for t in allow)): continue
            n=np.round(q[2]); 
            if max(abs(n))<1: continue
            w,h=rng.uniform(*wh[0]),rng.uniform(*wh[1])
            if not flat(q[1],n,Z,w*.8,h*.8): continue
            L.overlay(q[1],n,Z,w,h,M(name),(0,0,1,1) if rng.random()<.5 else (1,0,0,1)); k+=1; note[name]+=1
    METAL=('metal','tilewall','conc'); 
    wall_dec('ov_leak',10,(-3000,-2280),(20,62),((18,34),(30,46)),METAL); wall_dec('ov_leak',10,(-2190,-1420),(130,176),((18,34),(30,44)),METAL); wall_dec('ov_leak',8,(-2190,-1420),(10,50),((18,34),(30,44)),METAL); wall_dec('ov_rust',14,(2930,3690),(20,170),((16,34),(40,64)),METAL); wall_dec('ov_rust',8,(-3000,-2280),(130,180),((16,30),(30,46)),METAL); wall_dec('ov_leak',7,(-1330,2820),(20,60),((14,24),(24,36)),('wall0',))
    # outside: soot and rust under the windows and the roof edge
    for side,x in ((V(1,0,0),-700),(V(-1,0,0),60)):
        k=0
        while k<26:
            y=rng.uniform(-3000,3650); z=rng.choice([-22,56,104,186])+rng.uniform(-6,4); q=cast((x,y,z),side,800); k+=1
            if q is None or q[4]!='world' or abs(q[2][0])<.98 or 'glass' in q[3]: continue
            w,h=rng.uniform(20,44),rng.uniform(26,44)
            L.overlay(q[1],np.round(q[2]),Z,w,h,M('ov_rust' if rng.random()<.6 else 'ov_leak')); note['outside streak']+=1
    # dirt line on the floor along the long walls
    for f,(a,b) in ((-49.,(-3040,3690)),(74.,(-2960,2830))):
        for x,s in ((-430.,1.),(-215.,-1.)):
            for y in np.arange(a+64,b-64,128.):
                q=[cast((x+s*7,y+t,f+30),(0,0,-1),40) for t in (-60,-30,0,30,60)]
                if any(p is None or abs(p[1][2]-f)>.5 or p[4]!='world' for p in q): continue
                h=rng.uniform(13,20); L.overlay((x+s*(h/2-1.),y,f),Z,(-s,0,0),128,h,M('ov_edge'),(0,0,2,1)); note['ov_edge']+=1
    def floor_dec(name,n_,cars,f,wh,allow=None,uvf=None,sq=False):
        k=0
        for _ in range(3000):
            if k>=n_: break
            a,b=CARS[rng.choice(cars)]; x,y=rng.uniform(-415,-230),rng.uniform(a+50,b-50); q=cast((x,y,f+50),(0,0,-1),60)
            if q is None or abs(q[1][2]-f)>.5 or q[4]!='world' or (allow and not any(t in q[3] for t in allow)): continue
            w=rng.uniform(*wh); h=w if sq else w*rng.uniform(.6,1.); t=rng.uniform(0,2*math.pi); up=V(math.cos(t),math.sin(t),0); r=np.cross(up,Z)
            if any((p:=cast(V(x,y,f+50)+r*w*.45*i+up*h*.45*j,(0,0,-1),60)) is None or abs(p[1][2]-f)>.5 for i in(-1,1) for j in(-1,1)): continue
            L.overlay((x,y,f),Z,up,w,h,M(name),uvf(rng) if uvf else (0,0,1,1)); k+=1; note[name]+=1
    at=lambda r:[(0,0,.5,.5),(.5,0,1,.5),(0,.5,.5,1),(.5,.5,1,1)][r.integers(4)]
    for f in (-49.,74.): floor_dec('ov_scuff',26,[0,1,2,3,4,5,6],f,(50,96)); floor_dec('ov_paper',9,[1,2,3,5,6],f,(11,15),uvf=at,sq=True)
    floor_dec('ov_oil',7,[0,0,7],-49.,(26,60)); floor_dec('ov_oil',3,[0],74.,(20,40)); floor_dec('ov_scuff',14,[7],-49.,(60,110)); floor_dec('ov_soot',5,[0,1],-49.,(50,90)); floor_dec('ov_soot',5,[0,1],74.,(40,80))
    hoods=[]
    for e,p in ents:
        if 'kitchen_stove' in (p.get('model') or ''):
            o=np.array(e.get('origin'),float)
            for dx in ((1,0,0),(-1,0,0),(0,1,0),(0,-1,0)):
                q=cast(o+V(0,0,50),dx,60)
                if q and q[4]=='world' and flat(q[1],np.round(q[2]),Z,30,30): L.overlay(q[1],np.round(q[2]),Z,52,58,M('ov_soot')); note['stove soot']+=1; hoods.append((o,q[1],np.round(q[2]))); break

    done=[]
    for o,w,n in hoods:
        f=-49. if w[2]<60 else 74.; top=f+117; r=np.cross(Z,n); c=w.copy(); 
        if any(np.linalg.norm(c-d)<46 for d in done): continue
        done.append(c); z0,z1,z2=f+80,f+86,f+103; dp=25.; A=lambda z,hw,d:[V(*(c+r*s*hw+n*t))*V(1,1,0)+Z*z for s,t in((-1,.2),(-1,d),(1,d),(1,.2))]
        P=A(z0,21,dp)+A(z1,21,dp)+A(z2,9,11)+A(top,9,11); fs=[];uv=[]
        for k in range(3):
            for a,b in((0,1),(1,2),(2,3)):
                q=[P[k*4+a],P[k*4+b],P[k*4+4+b],P[k*4+4+a]]; m=np.cross(q[1]-q[0],q[2]-q[0]); ce=c+n*8; g=[k*4+a,k*4+b,k*4+4+b,k*4+4+a]; L_=np.linalg.norm(q[1]-q[0]); H_=np.linalg.norm(q[3]-q[0]); u=[(0,0),(L_/32,0),(L_/32,H_/32),(0,H_/32)]
                if m@((sum(q)/4-ce)*V(1,1,0))<0: g=g[::-1];u=u[::-1]
                fs.append(g);uv.append(u)
        g=[0,1,2,3]; m=np.cross(P[1]-P[0],P[2]-P[0]); g=g if m[2]<0 else g[::-1]; fs.append(g); uv.append([(P[i][0]/32,P[i][1]/32) for i in g]); L.add(M('steel'),P,fs,uv,20.); note['hood']+=1
