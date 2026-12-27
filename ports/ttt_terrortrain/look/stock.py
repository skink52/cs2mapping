import sys,os,re; sys.path.insert(0,'C:/source1/cs2mapping/create'); import vtexread as X
from PIL import Image
def texs(vm):
    vm=vm.replace('.vmat_c','')+'.vmat_c'
    return [r+'_c' for r in X.refs(X.vpk_read(vm))]
def pick(vm,kind='color'):
    T=texs(vm); c=[t for t in T if re.search(r'_%s'%kind,t)] ; return c or T
def dec(t,maxs=None):
    d=X.vpk_read(t); im=X.decode_vtex(d); im=im[0] if isinstance(im,tuple) else im
    return im if isinstance(im,Image.Image) else Image.fromarray(im)
def sheet(L,out,W=8,S=200):
    from PIL import ImageDraw
    rows=(len(L)+W-1)//W; im=Image.new('RGB',(W*S,rows*(S+22)),(20,20,24)); d=ImageDraw.Draw(im)
    for i,v in enumerate(L):
        x,y=i%W*S,i//W*(S+22); s='';
        try:
            c=pick('materials/'+v)[0]; q=dec(c).convert('RGB'); s='%dx%d'%q.size; im.paste(q.resize((S-4,S-4),1),(x,y))
        except Exception as e: s='ERR '+str(e)[:20]
        d.text((x+2,y+S-3),'%d %s'%(i,v.split('/')[-1][:30]),fill=(255,255,255)); d.text((x+2,y+S+8),s,fill=(200,200,120))
    im.save(out,quality=85)
