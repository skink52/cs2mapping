import os,shutil,hashlib,json,sys
A='C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive/%s/csgo_addons/ttt_terrortrain'; B='F:/CS2Offload/terrortrain_20261228/full_before'
sha=lambda f:hashlib.sha256(open(f,'rb').read()).hexdigest()
def scan(r): return {os.path.relpath(os.path.join(d,f),r).replace('\\','/'):sha(os.path.join(d,f)) for d,_,fs in os.walk(r) for f in fs}
if sys.argv[1]=='copy':
    assert not os.path.exists(B); M={}
    for k in('content','game'): shutil.copytree(A%k,B+'/'+k); a,b=scan(A%k),scan(B+'/'+k); assert a==b,k; M[k]=a; print(k,len(a),'files, checksums equal')
    json.dump(M,open(B+'/sha256.json','w'),indent=0)
else:
    M=json.load(open(B+'/sha256.json'))
    for k in M: a=scan(A%k); print(k,'new',len(set(a)-set(M[k])),'gone',[f for f in M[k] if f not in a][:10],'changed',[f for f in a if f in M[k] and a[f]!=M[k][f]][:20])
