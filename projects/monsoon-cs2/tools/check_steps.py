"""Steps a player has to jump (playtest 9, skink52 at temple D's west gate: "looks like it should be a step but requires a jump").

usage: python check_steps.py <map.vmap> x0,y0,x1,y1 [lo hi]        temple D: 1400,240,3560,2060   B court: -1560,-1660,1560,1660
On a 4-u grid: every edge 20 u and longer where the walkable floor rises between lo (18) and hi (56) u within 12 u, both floors standable,
with headroom, outside every closed solid and each part of 2,900 u2 or more of floor. It lists; which of them stand across a route is for a
person to say (the side of a stair, a plinth or a cover block is listed too).
AI-generated (Claude) for skink52, 23 Dec 2026. Offline scan of the vmap's collision (check_play.load_scene)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, check_play as CP
from collections import defaultdict
C=4.0
def layers(sc,box):
    x0,y0,x1,y1=box; t=sc['tris']; k=sc['kinds']; ok=np.isin(k,(CP.K_TERRAIN,CP.K_WORLD,CP.K_CLIP,CP.K_HULL))
    mn=t.min(1); mx=t.max(1); ok&=(mx[:,0]>=x0)&(mn[:,0]<=x1)&(mx[:,1]>=y0)&(mn[:,1]<=y1); I=np.nonzero(ok)[0]
    nx,ny=int((x1-x0)/C),int((y1-y0)/C); up=defaultdict(list); solid=defaultdict(list)
    for i in I:
        a,b,c=t[i]; n=np.cross(b-a,c-a); l=np.linalg.norm(n)
        if l<1e-6: continue
        nz=n[2]/l
        if abs(nz)<0.02: continue
        i0=max(0,int(np.ceil((mn[i,0]-x0)/C-0.5))); i1=min(nx-1,int(np.floor((mx[i,0]-x0)/C-0.5))); j0=max(0,int(np.ceil((mn[i,1]-y0)/C-0.5))); j1=min(ny-1,int(np.floor((mx[i,1]-y0)/C-0.5)))
        if i1<i0 or j1<j0: continue
        X,Y=np.meshgrid(x0+(np.arange(i0,i1+1)+.5)*C,y0+(np.arange(j0,j1+1)+.5)*C,indexing='ij')
        d=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1]); u=((b[1]-c[1])*(X-c[0])+(c[0]-b[0])*(Y-c[1]))/d; v=((c[1]-a[1])*(X-c[0])+(a[0]-c[0])*(Y-c[1]))/d; w=1-u-v
        m=(u>=-1e-6)&(v>=-1e-6)&(w>=-1e-6)
        if not m.any(): continue
        Z=u*a[2]+v*b[2]+w*c[2]
        kd=int(k[i]); s=int(sc['srcs'][i])
        for (p,q) in zip(*np.nonzero(m)): up[(p+i0,q+j0)].append((float(Z[p,q]),nz,kd,s))
    return up,nx,ny
def scan(sc,box,lo=18.0,hi=56.0):
    up,nx,ny=layers(sc,box); fl={}
    for c,L in up.items():
        L.sort(); zs=np.array([q[0] for q in L]); f=[]
        for (z,nz,kd,s) in L:
            if nz<0.7: continue
            if f and z-f[-1][0]<1.0: f[-1]=(z,kd,s); continue
            f.append((z,kd,s))
        # headroom 64: nothing between z+2 and z+64
        g=[]
        for (z,kd,s_) in f:
            a=[q for q in L if q[0]>z+2]
            if a and a[0][0]<z+64: continue          # no headroom
            if sum((1 if q[1]>0 else -1) for q in L if q[0]>z+1.5 and q[2]!=CP.K_TERRAIN)>0: continue          # inside a closed solid (winding)
            g.append((z,kd,s_))
        fl[c]=g
    # components of the floors walkable without a jump (both ways within 18 u a cell)
    comp={}; size={}; n=0
    for c,L in fl.items():
        for k in range(len(L)):
            if (c,k) in comp: continue
            st=[(c,k)]; comp[(c,k)]=n; m=0
            while st:
                (a,b),q=st.pop(); m+=1; z=fl[(a,b)][q][0]
                for d in ((1,0),(-1,0),(0,1),(0,-1)):
                    o=(a+d[0],b+d[1])
                    for r,t in enumerate(fl.get(o,())):
                        if abs(t[0]-z)<=8 and (o,r) not in comp: comp[(o,r)]=n; st.append((o,r))
            size[n]=m; n+=1
    big=lambda c,z: any(abs(t[0]-z)<0.01 and size[comp[(c,k)]]>=180 for k,t in enumerate(fl.get(c,())))
    E=[]
    for (i,j),L in fl.items():
        for di,dj in ((3,0),(-3,0),(0,3),(0,-3)):
            M=fl.get((i+di,j+dj))
            if not M: continue
            mid=[fl.get((i+di*t//3,j+dj*t//3),[]) for t in (1,2)]
            for (z,kd,s) in L:
                H=[m for m in M if lo<m[0]-z<=hi]
                if not H or any(abs(m[0]-z)<=lo for m in M): continue
                h=H[0]
                # a jump in the profile inside the 12 u, not a slope
                zz=[z]+[min((abs(q[0]-z),q[0]) for q in L2)[1] if L2 else None for L2 in mid]+[h[0]]
                zz=[q for q in zz if q is not None]; j_=max(b-a for a,b in zip(zz,zz[1:]))
                if j_>lo and big((i,j),z) and big((i+di,j+dj),h[0]) and h[0]<360: E.append((box[0]+(i+.5+di/2)*C,box[1]+(j+.5+dj/2)*C,z,h[0],h[1],h[2],(di>0)-(di<0),(dj>0)-(dj<0),i,j))
    # cluster
    P=defaultdict(list)
    for n,e in enumerate(E): P[(int(e[0]//8),int(e[1]//8),e[6],e[7])].append(n)
    seen=set(); out=[]
    for n in range(len(E)):
        if n in seen: continue
        st=[n]; seen.add(n); g=[]
        while st:
            a=st.pop(); g.append(a); e=E[a]; k0,k1=int(e[0]//8),int(e[1]//8)
            for p in (-1,0,1):
                for q in (-1,0,1):
                    for b in P.get((k0+p,k1+q,e[6],e[7]),()):
                        if b not in seen and abs(E[b][2]-e[2])<8 and abs(E[b][3]-e[3])<8: seen.add(b); st.append(b)
        G=np.array([E[a][:4] for a in g]); ln=max(np.ptp(G[:,0]),np.ptp(G[:,1]))
        if ln<20: continue
        # room on both sides: flat floor 24 u deep behind the edge
        s=E[g[0]][5]; src=(sc['meshes'][-1-s]['mats'][0].split('/')[-1] if s<0 else CP.short(sc['props'][s]['model']))
        d=E[g[0]][6:8]; up_ok=0; dn_ok=0
        for a in g:
            e=E[a]; i,j=e[8],e[9]
            up_ok+=all(any(abs(q[0]-e[3])<18 for q in fl.get((i+d[0]*t,j+d[1]*t),[])) for t in (4,6,8)); dn_ok+=all(any(abs(q[0]-e[2])<18 for q in fl.get((i-d[0]*t,j-d[1]*t),[])) for t in (1,3,5))
        out.append((ln,G.mean(0),d,src,up_ok/len(g),dn_ok/len(g),(G[:,3]-G[:,2]).min(),(G[:,3]-G[:,2]).max()))
    return sorted(out,key=lambda q:-q[0])
if __name__=='__main__':
    if len(sys.argv)<3: print(__doc__); sys.exit(2)
    sc=CP.load_scene(sys.argv[1]); box=tuple(map(float,sys.argv[2].split(','))); lo,hi=(float(sys.argv[3]),float(sys.argv[4])) if len(sys.argv)>4 else (18.0,56.0)
    for (ln,m,d,src,a,b,h0,h1) in scan(sc,box,lo,hi):
        if a>0.5 and b>0.5: print('len %4.0f at (%6.0f,%6.0f) %5.1f -> %5.1f  rise %.1f..%.1f dir %s  %s  up %.2f dn %.2f'%(ln,m[0],m[1],m[2],m[3],h0,h1,d,src,a,b))
