import sys,time; sys.path.insert(0,'tools'); import rt
from PIL import Image,ImageDraw
V=[('A',(-300,-1330,14),2,90),('B',(-400,-900,146),2,60),('C',(-280,140,14),2,-100),('D',(-290,1250,14),2,92),
('E',(-330,950,146),2,-80),('F',(-300,1900,146),2,80),('G',(-300,2180,14),2,80),('H',(-320,-1420,146),2,-90),
('I',(-380,-2080,140),2,-75),('J',(-250,-2350,14),2,-95),('K',(-330,3000,14),2,90),('L',(-330,3500,300),10,-90),
('M',(-900,1100,120),5,-20),('N',(-330,430,146),2,85),('O',(-300,2650,146),2,-90),('P',(-404,834,14),2,60)]
def go(pkl,A,out,W=480,H=270,cols=4,only=None,**k):
    s=rt.Scene(pkl,A); L=[v for v in V if not only or v[0] in only]; r=(len(L)+cols-1)//cols; im=Image.new('RGB',(W*cols,H*r)); d=ImageDraw.Draw(im)
    for i,(n,e,p,y) in enumerate(L):
        im.paste(s.view(e,p,y,W,H,fov=100,ev=.32,**k),(i%cols*W,i//cols*H)); d.text((i%cols*W+4,i//cols*H+3),n,fill=(255,255,0))
    im.save(out,quality=88); return s
if __name__=='__main__':
    t=time.time(); go(sys.argv[1],sys.argv[2],sys.argv[3],only=sys.argv[4] if len(sys.argv)>4 else None); print(time.time()-t)
