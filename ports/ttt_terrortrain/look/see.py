import pickle, sys, collections, numpy as np
R, E = pickle.load(open('out/faces.pkl','rb'))
SKIP=('tools/','tools_')
cl=lambda o: E[o][4].get('classname','') if o>=0 else 'world'
T=[];FI=[]
for i,(c,f,mat,o,P,U) in enumerate(R):
    if any(s in mat for s in SKIP) or cl(o).startswith('trigger') or 'volume' in cl(o): continue
    for k in range(1,len(P)-1): T.append((P[0],P[k],P[k+1])); FI.append(i)
T=np.array(T); FI=np.array(FI); e1=T[:,1]-T[:,0]; e2=T[:,2]-T[:,0]; N=np.cross(e1,e2)
print(len(T),'tris')
def cast(o,d):
    # one origin, many dirs
    s=o-T[:,0]; q=np.cross(s,e1); t2=(e2*q).sum(1)
    out=np.full(len(d),-1); 
    for k,dd in enumerate(d):
        p=np.cross(dd,e2); a=(e1*p).sum(1)
        with np.errstate(all='ignore'):
            u=(s*p).sum(1)/a; v=q@dd/a; t=t2/a
        ok=(a>1e-9)&(u>=0)&(v>=0)&(u+v<=1)&(t>1)
        if ok.any():
            j=np.where(ok)[0]; out[k]=j[np.argmin(t[j])]
    return out
if __name__=='__main__':
    rng=np.random.default_rng(1)
    sp=[np.array(e[1])+(0,0,60) for e in E if e[4].get('classname','').startswith('info_player')]
    wp=[np.array(e[1])+(0,0,50) for e in E if e[4].get('classname','').startswith('weapon_')]
    eyes=sp+wp; C=collections.Counter(); seen=collections.Counter()
    for o in eyes:
        d=rng.normal(size=(120,3)); d[:,2]*=.6; d/=np.linalg.norm(d,axis=1)[:,None]
        for h in cast(np.array(o),d):
            m=R[FI[h]][2] if h>=0 else 'sky/void'; C[m]+=1
    n=sum(C.values())
    pickle.dump(C,open('out/seen.pkl','wb'))
    a=0
    for k,v in C.most_common(60): a+=v; print('%5.1f%% %5.1f%% %s'%(100*v/n,100*a/n,k))
