import sys,os; from PIL import Image,ImageDraw
D=sys.argv[1].split(','); L=sys.argv[2]; W=int(sys.argv[4]); cols=int(sys.argv[5]); H=W*9//16; im=Image.new('RGB',(W*cols,(H+0)*((len(L)*len(D)+cols-1)//cols))); d=ImageDraw.Draw(im)
i=0
for n in L:
    for q in D:
        f='out/shots_%s/%s.jpg'%(q,n)
        if os.path.exists(f): im.paste(Image.open(f).convert('RGB').resize((W,H),1),(i%cols*W,i//cols*H))
        d.text((i%cols*W+5,i//cols*H+4),n+' '+q,fill=(255,255,0),stroke_width=2,stroke_fill=(0,0,0)); i+=1
im.save(sys.argv[3],quality=88)
