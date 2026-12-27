"""up.py list | run | pbr : one-of-a-kind pictures x4 (Real-ESRGAN, graphics card), then clean normal / roughness. AI-generated (Claude)"""
import sys,os,re,json,pickle,subprocess,shutil; sys.path.insert(0,'D:/work/terrortrain/tools')
import numpy as np; from PIL import Image
from mats import gn,big,nor,ndi,ss,rs
A='D:/work/terrortrain/src/addon/'; O='D:/work/terrortrain/up/'; S='D:/work/terrortrain/stage/'; REL='materials/terrortrain/up/'
sys.path.insert(0,'D:/work/terrortrain/tools')
def params(f): return dict((k,x) for k,x in re.findall(r'^\s*"?([\w.]+)"?\s+"([^"]*)"',open(f,encoding='utf-8',errors='replace').read(),re.M))
def jobs():
    import look
    R,E=pickle.load(open('D:/work/terrortrain/out/faces.pkl','rb')); M={r[2] for r in R if r[2] not in look.MAP and os.path.exists(A+r[2]) and 'tools' not in r[2]}; world=set(M)
    for e in E:
        m=e[4].get('model')
        if m and os.path.exists(A+m): M|={x.lower() if x.lower().startswith('materials') else x.lower() for x in re.findall(r'"((?:materials/)?[^"]+\.vmat)"',open(A+m,encoding='utf-8',errors='replace').read())}
    import glob
    M|={f.replace(chr(92),'/')[len(A):].lower() for f in glob.glob(A+'materials/models/**/*.vmat',recursive=True) if 'gibs' not in f and not any(f.lower().endswith(x) and os.path.exists(f[:-len(x)]+'.vmat') for x in ('_color.vmat','_tintmask.vmat','_selfillum.vmat'))}
    R=[]
    for m in sorted(M):
        if not os.path.exists(A+m) or 'brickfloor' in m or 'skybox' in m: continue
        p=params(A+m); c=(p.get('TextureColor') or '').replace('\\','/'); 
        if not os.path.exists(A+c): continue
        R.append((m,m in world,c,(p.get('TextureTranslucency') or '').replace('\\','/'),(p.get('TextureNormal') or '').replace('\\','/'),(p.get('TextureRoughness') or '').replace('\\','/'),p.get('F_SELF_ILLUM') or p.get('F_TRANSLUCENT') or ''))
    return R
def key(p): return re.sub(r'\W+','_',os.path.splitext(p)[0].replace('materials/',''))
def main(a):
    J=jobs()
    if a=='list':
        for j in J: print('W' if j[1] else 'm',j[0][10:],Image.open(A+j[2]).size,'a' if j[3] and os.path.exists(A+j[3]) else '','N' if 'default' not in j[4] else '',j[6])
        print(len(J))
    if a=='run':
        shutil.rmtree(O,ignore_errors=True); os.makedirs(O+'in');os.makedirs(O+'out')
        for j in J:
            for p in (j[2],j[3]):
                if p and os.path.exists(A+p):
                    im=Image.open(A+p).convert('RGB')
                    if max(im.size)<=1024: # wrap border so that tiles stay seamless
                        w,h=im.size; b=16; a_=np.pad(np.asarray(im),((b,b),(b,b),(0,0)),mode='wrap'); Image.fromarray(a_).save(O+'in/%s.png'%key(p))
        for f in os.listdir('D:/work/terrortrain/dec'):
            im=Image.open('D:/work/terrortrain/dec/'+f).convert('RGBA'); im.convert('RGB').save(O+'in/dec_'+f); im.getchannel('A').convert('RGB').save(O+'in/deca_'+f)
        def bad():
            L=[]
            for f in os.listdir(O+'in'):
                if not os.path.exists(O+'out/'+f): L.append(f); continue
                x=Image.open(O+'in/'+f).convert('RGB'); w,h=max(8,x.width//8),max(8,x.height//8); y=Image.open(O+'out/'+f).convert('RGB').resize((w,h),Image.BOX); d=np.abs(np.asarray(x.resize((w,h),Image.BOX),float)-np.asarray(y,float)).max(2)
                if (d>45).mean()>.004: L.append(f)
            return L
        for t in (256,192,128):
            B=bad(); print('to do',len(B),flush=True)
            if not B: break
            shutil.rmtree(O+'redo',ignore_errors=True); os.makedirs(O+'redo')
            for f in B: shutil.copy(O+'in/'+f,O+'redo/'+f)
            r=subprocess.run(['D:/work/realesrgan/app/realesrgan-ncnn-vulkan.exe','-i',O+'redo','-o',O+'out','-n','realesrgan-x4plus','-s','4','-t',str(t),'-j','1:1:1'],capture_output=True,text=True,cwd='D:/work/realesrgan/app'); print(t,r.returncode,flush=True)
        print('still wrong',bad())
    if a=='pbr':
        os.makedirs(S+REL,exist_ok=True); size={}
        for m,world,c,t,n,ro,fl in J:
            f=O+'out/%s.png'%key(c)
            if not os.path.exists(f): print('no',c); continue
            get=lambda p:(lambda im:im.crop((64,64,im.width-64,im.height-64)))(Image.open(O+'out/%s.png'%key(p)).convert('RGB'))
            im=get(c); cap=2048 if world else 1024; k=min(1,cap/max(im.size)); W,H=[max(4,2**round(np.log2(v*k))) for v in im.size]; im=im.resize((W,H),Image.LANCZOS); a_=np.asarray(im,np.float32)/255; g=a_@np.array([.3,.59,.11],np.float32)
            K=key(m); sv=lambda x,q:Image.fromarray((np.clip(x,0,1)*255+.5).astype(np.uint8)).save(S+REL+K+q)
            fam=m; wood=any(w in m for w in('wood','mailbox','door','table','chair','crate','bench','furnit','offdr')) and 'metal' not in m; cloth=any(w in m for w in('couch','sofa','cloth')); metal=any(w in m for w in('metal','train','stove','drum','steel','ladder','rail','lamp','lock','freezer','refriger','handrail'))
            lo=ndi.gaussian_filter(g,24,mode='wrap'); hp=np.clip(g-lo,-.25,.25); fine=gn(H,W,1.1,1.1,7)
            col=np.clip(lo[...,None]*0+a_*(1+.0*hp[...,None])+.012*fine[...,None],0,1)
            if 'couch' in m: col=col*np.array([.66,.52,.46],np.float32)
            sv(col,'_color.png')
            N_=nor(ndi.gaussian_filter(hp,1.2,mode='wrap')*(.9 if world else .5),1/16.,1.)
            if n and 'default' not in n and os.path.exists(A+n):
                b=np.asarray(Image.open(A+n).convert('RGB').resize((W,H),Image.BICUBIC),np.float32)/127.5-1; q=N_.astype(np.float32)/127.5-1; b[...,:2]+=.5*q[...,:2]; b/=np.maximum(np.linalg.norm(b,axis=2,keepdims=True),1e-6); N_=((b*.5+.5)*255).clip(0,255).astype(np.uint8)
            Image.fromarray(N_).save(S+REL+K+'_normal.png')
            base=.36 if wood else .5 if cloth else .42 if metal else .5; r=base+np.clip(-hp*1.1,-.12,.3)+.03*big(H,W,W/12,W/12,9)
            if metal: sat=a_.max(2)-a_.min(2); r=r+.6*np.clip(sat*(a_[...,0]>a_[...,2]+.1)-.12,0,.6)
            sv(r,'_rough.png'); s=open(A+m,encoding='utf-8',errors='replace').read(); P=REL+K
            sub=lambda k_,v,s:re.sub(r'(?m)^(\s*"?%s"?\s+)"[^"]*"'%k_,lambda q:q.group(1)+'"%s"'%v,s)
            s=sub('TextureColor',P+'_color.png',s); s=sub('TextureNormal',P+'_normal.png',s); s=sub('TextureRoughness',P+'_rough.png',s)
            if t and os.path.exists(O+'out/%s.png'%key(t)): x=np.asarray(get(t).resize((W,H),Image.LANCZOS).convert('L'),np.float32)/255; sv(ss(.25,.75,x) if 'F_ALPHA_TEST' in s else x,'_trans.png'); s=sub('TextureTranslucency',P+'_trans.png',s)
            os.makedirs(os.path.dirname(S+m),exist_ok=True); open(S+m,'w',newline='\n').write(s); size[m]=(W,H)
        from mats2 import OV
        for f in os.listdir('D:/work/terrortrain/dec'):
            n='dec_'+f[:-4]; Image.open(O+'out/dec_'+f).convert('RGB').save(S+REL+n+'_color.png'); Image.open(O+'out/deca_'+f).convert('L').save(S+REL+n+'_mask.png'); b=(OV%(1.,'[0.550 0.550 0.550 0.000]')).replace('@',REL+n); open(S+REL+n+'.vmat','w',newline='\n').write('Layer0\n{\n'+b+'}\n')
            q='\tshader "csgo_complex.vfx"\n\tF_TRANSLUCENT 1\n\tTextureColor "@_color.png"\n\tTextureTranslucency "@_mask.png"\n\tTextureNormal "materials/default/default_normal.tga"\n\tTextureRoughness "[0.550 0.550 0.550 0.000]"\n'.replace('@',REL+n); open(S+REL+n+'_quad.vmat','w',newline='\n').write('Layer0\n{\n'+q+'}\n')
        json.dump(size,open('D:/work/terrortrain/out/up.json','w')); print(len(size))
main(sys.argv[1])
