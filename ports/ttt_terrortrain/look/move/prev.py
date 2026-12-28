import sys,pickle,numpy as np; sys.path[:0]=['D:/work/terrortrain/tools','D:/work/terrortrain/move']; import sky,rt,extract
from PIL import Image,ImageDraw
S,E=extract.run(sky.ST+'/maps/ttt_terrortrain_3dskybox.vmap','D:/work/terrortrain/move/sky2.pkl'); L=sky.things()
W=dict(grass=2048,ballast=1024,track=1024,wall=2048,fence=1024)
def scene(t):
    R=[]
    for c,f,m,o,P,U in S:
        if 'tools' in m or (o>=0): continue
        k=m.split('/')[-1][:-5]; U=U.copy()
        if k in W: U[:,0]=(U[:,0]-sky.V*t/W[k])
        R.append((c,f,m,-1,(P-sky.CAM)*16,U))
    for g in L:
        y=sky.ypos(g.y,t); o=np.array((g.x,y,sky.gz(g.x)-sky.sink(y,g.h)))
        for m,P,U,N in g.t: R.append((0,0,sky.REL+'/%s.vmat'%m,-1,P+o,np.array(U,float)))
    pickle.dump((R,[]),open('D:/work/terrortrain/move/t.pkl','wb')); s=rt.Scene('D:/work/terrortrain/move/t.pkl',sky.ST); s.LP=np.zeros((1,3))-1e6;s.LC=np.zeros((1,3)); return s
VW=[('east',(-300,900,140),2,40),('west',(-340,900,140),2,150),('back',(-322,3800,60),2,88)]
def sheet(ts,out,W_=640,H_=300):
    im=Image.new('RGB',(W_*len(VW),H_*len(ts))); d=ImageDraw.Draw(im)
    for j,t in enumerate(ts):
        s=scene(t)
        for i,(n,e,p,y) in enumerate(VW): im.paste(s.view(e,p,y,W_,H_,fov=100,ev=.42,amb=(.55,.6,.7),sky=(1.9,2.1,2.4)),(i*W_,j*H_)); d.text((i*W_+4,j*H_+3),'%s t=%.2f'%(n,t),fill=(255,0,0))
    im.save(out,quality=88)
if __name__=='__main__': sheet([0,.05,sky.T/4,sky.T/2,sky.T],'D:/work/terrortrain/out/move_prev.jpg')
