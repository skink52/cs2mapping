import sys, os
sys.path.insert(0, r'C:/source1/cs2mapping/projects/hellmatch-ze-cs2/tools')
import assets
from PIL import Image
import numpy as np
names = sys.argv[2:]; sc = 4
ims = []
for n in names:
    try: a,_ = assets.sprite(n)
    except Exception as e: print(n, e); continue
    bg = np.zeros(a.shape[:2]+(3,),np.uint8); bg[:] = (60,60,70)
    m = a[...,3]>0; bg[m]=a[m,:3]
    ims.append(Image.fromarray(bg).resize((a.shape[1]*sc,a.shape[0]*sc),Image.NEAREST))
W = sum(i.size[0]+8 for i in ims); H = max(i.size[1] for i in ims)
s = Image.new('RGB',(W,H),(20,20,20)); x=0
for i in ims: s.paste(i,(x,0)); x+=i.size[0]+8
s.save(sys.argv[1]); print(s.size)
