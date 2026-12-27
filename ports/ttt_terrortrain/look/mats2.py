"""the second batch: wainscot, opal, glass, pictures, decals"""
import sys; sys.path.insert(0,'D:/work/terrortrain/tools')
from mats import *
from PIL import ImageFont,ImageFilter
def vm(name,body): open('%s/%s.vmat'%(OUT,name),'w',newline='\n').write('// ttt_terrortrain look pass (AI-generated)\nLayer0\n{\n'+body.replace('@',REL+'/'+name)+'}\n')
def pic(a,name): Image.fromarray((np.clip(a,0,1)*255+.5).astype(np.uint8)).save('%s/%s.png'%(OUT,name))
def wainscot():
    h,w=1024,2048; y,x=grid(h,w,41,82); tv,pv=grain(h,w,41,82,301,.8); th,ph=grain(w,h,82,41,302); th,ph=th.T,ph.T; cw=41.; k=np.floor(x/cw); xx=x-k*cw
    d=rectd(y,xx,4.2,3.6,27.5,cw-3.6); H=panelprof(d); rail=(y<4.2)|(y>27.5); j=np.minimum(xx,cw-xx); H-=.25*np.exp(-(j/.15)**2)*(~rail); t=np.where(rail,th,tv)+np.array([-.04,.04])[k.astype(int)]*(d>1.9); p=np.where(rail,ph,pv); dirt=np.clip(-H,0,1)*ss(3,1.3,np.abs(d))
    save('wainscot',ramp(t,*WOOD['mahog'])*(1-.45*dirt[...,None]),H-p*.015,.36+.1*p+.25*dirt,1/25,surf='Wood')
def opal():
    pic(np.broadcast_to(hexc('FFF3DC'),(64,64,3)),'opal_color'); pic(np.ones((64,64)),'opal_illum'); vm('opal','\tshader "csgo_complex.vfx"\n\tF_SELF_ILLUM 1\n\tTextureColor "@_color.png"\n\tTextureNormal "materials/default/default_normal.tga"\n\tTextureRoughness "[0.250 0.250 0.250 0.000]"\n\tTextureMetalness "[0.000 0.000 0.000 0.000]"\n\tTextureSelfIllumMask "@_illum.png"\n\tg_flSelfIllumScale "1.000"\n\tg_flSelfIllumBrightness "0.250"\n\tg_flSelfIllumAlbedoFactor "1.000"\n\tg_vSelfIllumTint "[1.000 0.780 0.500 0.000]"\n\tSystemAttributes\n\t{\n\t\tPhysicsSurfaceProperties "glass"\n\t}\n')
def meadow():
    n=2048; g=Image.open('D:/work/terrortrain/src/addon/materials/de_train/train_grass_floor_01.png').convert('RGB').resize((256,256),Image.LANCZOS); g=np.tile(np.asarray(g,np.float32)/255,(8,8,1)); l=g.mean(2); hf=np.clip(l/ndi.gaussian_filter(l,30,mode='wrap'),.45,1.7)
    a=big(n,n,150,150,601); b=big(n,n,55,55,602); c=big(n,n,20,20,603); C=ramp(.45+.2*a+.12*b,'2E3A1A','44502A','5C6234'); dry=ss(.5,1.7,b+.5*c); C=C*(1-dry[...,None]*.75)+ramp(.5+.2*c,'6E6638','857A48')*dry[...,None]*.75; dirt=ss(1.35,2.0,.8*a+.7*c); C=C*(1-dirt[...,None]*.8)+hexc('54432F')*dirt[...,None]*.8; bush=ss(1.1,1.5,-b*.6+gn(n,n,9,9,604)); C=C*(1-.55*bush[...,None])
    pic(C*hf[...,None]**.8,'meadow_color'); H=.6*hf+1.2*bush; Image.fromarray(nor(ndi.gaussian_filter(H,1,mode='wrap'),1.,.8)).save(OUT+'/meadow_normal.png')
    f='D:/work/terrortrain/stage/materials/de_train/blendgrassdirt001a.vmat'; os.makedirs(os.path.dirname(f),exist_ok=True); open(f,'w',newline='\n').write('// fields beside the line, painted by script (AI-generated)\nLayer0\n{\n\tshader "csgo_complex.vfx"\n\tTextureColor "materials/terrortrain/meadow_color.png"\n\tTextureNormal "materials/terrortrain/meadow_normal.png"\n\tTextureRoughness "[0.961 0.961 0.961 0.000]"\n\tTextureMetalness "[0.000 0.000 0.000 0.000]"\n\tg_vTexCoordScale "[0.125 0.125]"\n\tSystemAttributes\n\t{\n\t\tPhysicsSurfaceProperties "dirt"\n\t}\n}\n')
def glass():
    n=1024; y,x=grid(n,n,1,1); e=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y)); c=np.minimum(np.hypot(np.minimum(x,1-x),1-y),1); m=np.exp(-(e/.035))*.55+.35*np.exp(-(c/.13)**2); sm=np.clip(gn(n,n,30,30,401)-.6,0,2)*.05+np.clip(gn(n,n,40,3,402)-1.3,0,2)*.05+np.clip(gn(n,n,3,3,403)-2.6,0,1)*.2
    a=np.clip(.25+m*(1+.35*gn(n,n,12,12,404))+sm,.2,.85); C=ramp(np.clip((a-.25)*1.8,0,1),'8FA39C','A39C86','7A6F5A'); pic(C,'glass_color'); pic(a,'glass_trans'); pic(np.clip(.07+.9*(a-.25),.05,.9),'glass_rough')
    vm('glass','\tshader "csgo_complex.vfx"\n\tF_RENDER_BACKFACES 1\n\tF_DONT_FLIP_BACKFACE_NORMALS 1\n\tF_TRANSLUCENT 1\n\tTextureColor "@_color.png"\n\tTextureTranslucency "@_trans.png"\n\tTextureNormal "materials/default/default_normal.tga"\n\tTextureRoughness "@_rough.png"\n\tTextureMetalness "[0.000 0.000 0.000 0.000]"\n\tSystemAttributes\n\t{\n\t\tPhysicsSurfaceProperties "glass"\n\t}\n')
def F(n,s): return ImageFont.truetype('C:/Windows/Fonts/'+n,s)
def paper(im,name,seed,size,rough=.55):
    a=np.asarray(im.convert('RGB').resize(size,Image.LANCZOS),np.float32)/255; h,w=a.shape[:2]; age=big(h,w,60,60,seed); a=a*(1-.06*np.clip(age,-1,2)[...,None])*np.array([1,.97,.9],np.float32); fold=np.zeros((h,w),np.float32)+.02*gn(h,w,2,2,seed+1)
    save(name,a,fold*.3,rough+.05*age,1/24,surf='Cardboard')
def ctext(d,xy,t,f,fill,track=0):
    w=sum(d.textlength(c,font=f)+track for c in t)-track; x=xy[0]-w/2
    for c in t: d.text((x,xy[1]),c,font=f,fill=fill); x+=d.textlength(c,font=f)+track
def loco(d,W,y0,s,dark,mid,light,gold):
    cx=W//2; R=190*s
    d.polygon([(cx-60*s,y0+330*s),(cx+60*s,y0+330*s),(cx+430*s,y0+640*s),(cx-430*s,y0+640*s)],fill=mid)
    d.ellipse((cx-R-26*s,y0-R-26*s,cx+R+26*s,y0+R+26*s),fill=mid); d.ellipse((cx-R,y0-R,cx+R,y0+R),fill=dark); d.ellipse((cx-R*.78,y0-R*.78,cx+R*.78,y0+R*.78),outline=gold,width=int(7*s)); d.ellipse((cx-62*s,y0-62*s,cx+62*s,y0+62*s),fill=gold); d.ellipse((cx-44*s,y0-44*s,cx+44*s,y0+44*s),fill=light)
    d.rectangle((cx-52*s,y0-R-120*s,cx+52*s,y0-R+10*s),fill=dark); d.rectangle((cx-68*s,y0-R-136*s,cx+68*s,y0-R-112*s),fill=mid)
    d.rectangle((cx-250*s,y0+R+20*s,cx+250*s,y0+R+80*s),fill=dark)
    for q in (-1,1): d.ellipse((cx+q*205*s-34*s,y0+R+14*s,cx+q*205*s+34*s,y0+R+82*s),fill=light); 
    for i in range(-5,6): d.line((cx+i*38*s,y0+R+82*s,cx+i*66*s,y0+R+200*s),fill=dark,width=int(12*s))
def poster_a():
    W,H=1024,1536; im=Image.new('RGB',(W,H),(226,205,160)); d=ImageDraw.Draw(im)
    for i in range(0,360,10): a=math.radians(i); d.polygon([(512,620),(512+1700*math.cos(a),620+1700*math.sin(a)),(512+1700*math.cos(a+.087),620+1700*math.sin(a+.087))],fill=(204,120,58))
    d.rectangle((0,1090,W,H),fill=(28,34,44)); loco(d,W,700,1.35,(26,30,38),(66,72,84),(250,236,190),(206,160,72)); d.rectangle((0,1175,W,H),fill=(28,34,44)); ctext(d,(512,1190),'TERRORTRAIN',F('georgiab.ttf',112),(232,204,140),4); ctext(d,(512,1335),'EXPRESS',F('georgiab.ttf',82),(204,120,58),34); ctext(d,(512,1448),'NIGHT AND DAY  ·  TWO DECKS  ·  ONE WAY',F('georgia.ttf',32),(214,200,170),3); d.rectangle((26,26,W-27,H-27),outline=(28,34,44),width=9); paper(im,'poster_a',411,(1024,2048))
def poster_b():
    W,H=1024,1536; im=Image.new('RGB',(W,H),(74,18,20)); d=ImageDraw.Draw(im); g=(214,176,98); c=(238,222,184)
    for r in range(430,150,-46): d.ellipse((512-r,640-r,512+r,640+r),outline=g,width=6)
    d.ellipse((512-300,1010,512+300,1064),fill=c); d.ellipse((512-250,1020,512+250,1052),fill=(200,180,140)); d.pieslice((512-250,780,512+250,1280),180,360,fill=g); d.ellipse((512-30,744,512+30,804),fill=g); d.arc((512-205,825,512+205,1235),198,262,fill=(248,226,160),width=14)
    for x in (380,512,644): d.line([(x+22*math.sin(t/16),720-t*1.6) for t in range(0,190,4)],fill=c,width=9)
    ctext(d,(512,96),'DINING CAR',F('georgiab.ttf',118),c,6); ctext(d,(512,1130),'Wagon-Restaurant',F('georgiai.ttf',84),g); ctext(d,(512,1262),'LUNCH 12.00  ·  DINNER 19.30',F('georgia.ttf',46),c,2); ctext(d,(512,1350),'Please keep your weapon off the table',F('georgiai.ttf',42),g); d.rectangle((26,26,W-27,H-27),outline=g,width=7); d.rectangle((44,44,W-45,H-45),outline=g,width=2); paper(im,'poster_b',421,(1024,2048))
def timetable():
    W=H=1024; im=Image.new('RGB',(W,H),(232,222,194)); d=ImageDraw.Draw(im); k=(34,30,28); r=(124,28,26); d.rectangle((0,0,W,150),fill=(24,42,34)); ctext(d,(512,24),'TIMETABLE',F('georgiab.ttf',78),(226,196,120),10); ctext(d,(512,112),'TERRORTRAIN EXPRESS',F('georgia.ttf',26),(226,214,180),8); f,b=F('georgia.ttf',30),F('georgiab.ttf',30)
    L=[('Nordhafen','','06.12'),('Kaltbruck','06.48','06.51'),('Mill Lane','07.25','07.26'),('Altenrode','08.03','08.15'),('Grey Bridge','08.57','08.58'),('St. Alban','09.40','09.52'),('Ravensmoor','10.31','10.33'),('Port Vell','11.20','11.35'),('Dry Lake','12.44','12.45'),('Salt Works','13.30','13.31'),('Castle Halt','14.18','14.20'),('Terminus','15.00','')]
    for x,t in ((60,'Station'),(560,'arr.'),(790,'dep.')): d.text((x,172),t,font=b,fill=r)
    for i,(s,a,q) in enumerate(L):
        y=222+i*58; 
        if i%2==0: d.rectangle((36,y-6,W-36,y+48),fill=(220,208,176))
        d.text((60,y),s,font=b if i in(0,11) else f,fill=k); d.text((560,y),a,font=f,fill=k); d.text((790,y),q,font=f,fill=k)
    d.text((60,940),'Dining car on both decks. Stations are announced only once.',font=F('georgiai.ttf',26),fill=r); d.rectangle((14,14,W-15,H-15),outline=k,width=4); paper(im,'timetable',431,(1024,1024))
def linemap():
    W,H=2048,512; im=Image.new('RGB',(W,H),(236,228,206)); d=ImageDraw.Draw(im); S=['Nordhafen','Kaltbruck','Mill Lane','Altenrode','Grey Bridge','St. Alban','Ravensmoor','Port Vell','Dry Lake','Salt Works','Castle Halt','Terminus']; P=[(80+i*158,300+int(46*math.sin(i*1.3))) for i in range(12)]; d.line(P,fill=(124,28,26),width=20,joint='curve')
    for (x,y),s in zip(P,S): d.ellipse((x-19,y-19,x+19,y+19),fill=(250,246,234),outline=(30,28,26),width=6); t=Image.new('L',(330,46)); ImageDraw.Draw(t).text((0,2),s,font=F('georgiab.ttf',32),fill=255); t=t.rotate(38,expand=True,resample=3); im.paste((30,28,26),(x-8,y-24-t.height),t)
    ctext(d,(1024,418),'YOU ARE ON THE TRAIN',F('georgiab.ttf',46),(24,42,34),10); d.rectangle((10,10,W-11,H-11),outline=(24,42,34),width=6); paper(im,'linemap',441,(2048,512),.4)
OV='\tshader "csgo_static_overlay.vfx"\n\tF_BLEND_MODE 1\n\tF_LIT 1\n\tg_vColorTint "[1.000000 1.000000 1.000000 0.000000]"\n\tTextureColor "@_color.png"\n\tg_flOpacityScale "%.3f"\n\tTextureTranslucency "@_mask.png"\n\tTextureNormal "materials/default/default_normal.tga"\n\tTextureRoughness "%s"\n\tTextureMetalness "materials/default/default_metal.tga"\n'
def ov(name,col,mask,op=1.,rough='[0.850 0.850 0.850 0.000]'): h,w=mask.shape; pic(np.broadcast_to(col,(h,w,3)),name+'_color'); pic(mask,name+'_mask'); vm(name,OV%(op,rough))
def decals():
    n=512; y,x=grid(n,n,1,1); box_=ss(0,.12,np.minimum(x,1-x)); A=gn(n,n,60,3,501); B=gn(n,n,14,14,502); f=gn(n,n,1.5,1.5,503)
    st=np.clip(.55*A+.25*B+.1,0,1.3); ov('ov_leak',ramp(.5+.15*B,'2E2417','4A3A24','5C4A30'),np.clip(st*box_*(1-y)**1.1*ss(0,.04,y)*1.1,0,.85),.8)
    ov('ov_rust',ramp(.5+.2*B+.05*f,'3E1C0E','6E3214','92501F'),np.clip(st*box_*(1-y)**1.4*ss(0,.03,y)*1.2,0,.9),.85)
    X=np.abs(x-.5)*2; ed=np.clip(np.clip(1-y,0,1)**2.2*(1.0+.35*B+.15*gn(n,n,5,5,504)),0,1); ov('ov_edge',ramp(.5+.15*B,'17120C','241C13','32281B'),ed*.85*1.0,.75)   # tiles along u, dirt at the top (wall) edge
    r=np.hypot(x-.5,y-.5)*2; ov('ov_soot',ramp(.5+.1*B,'0B0A09','131110','1C1A18'),np.clip(np.clip(1-r,0,1)**1.2*(1+.3*B),0,1)*ss(1,.85,r),.8)
    D=ss(.95,.55,r+.16*B+.05*gn(n,n,6,6,505)); ov('ov_oil',ramp(.5+.1*B,'0A0908','12100D','1A1712'),D*.93,1.,'[0.120 0.120 0.120 0.000]')
    g=np.random.default_rng(506); im=Image.new('L',(n*2,n*2)); d=ImageDraw.Draw(im)
    for _ in range(150):
        a=g.normal(0,.35); cx,cy=g.normal(n,n*.36,2); L=g.uniform(20,240); w=g.integers(1,4); d.line((cx-L*math.cos(a),cy-L*math.sin(a),cx+L*math.cos(a),cy+L*math.sin(a)),fill=int(g.uniform(40,170)),width=int(w))
    sc=np.asarray(im.filter(ImageFilter.GaussianBlur(1.1)).resize((n,n),1),np.float32)/255; ov('ov_scuff',ramp(.5+.1*B,'15110D','221B14','33291E'),np.clip(sc*1.2+np.clip(.12+.1*B,0,.3),0,1)*ss(1,.55,r),.75)
    m=1024; im=Image.new('RGB',(m,m),(225,216,196)); k=Image.new('L',(m,m)); 
    for i in range(4):  # 2 x 2 atlas: newspaper, ticket stubs, letter, menu
        s=Image.new('RGB',(512,512),(222,213,192) if i!=1 else (206,170,110)); d=ImageDraw.Draw(s); mk=Image.new('L',(512,512)); dm=ImageDraw.Draw(mk)
        if i==0:
            ctext(d,(256,56),'THE DAILY LINE',F('georgiab.ttf',44),(30,28,26)); d.line((60,112,452,112),fill=(30,28,26),width=3); ctext(d,(256,122),'PASSENGER MISSING',F('georgiab.ttf',32),(30,28,26)); d.rectangle((70,176,250,300),fill=(120,114,104))
            for c in (70,270):
                for yy in range(310 if c==70 else 176,460,11): d.line((c,yy,c+g.integers(140,176),yy),fill=(96,90,82),width=3)
            dm.polygon([(52,40),(462,46),(458,470),(48,466)],fill=255)
        elif i==1:
            for q in range(3): x0=70+q*20; y0=90+q*115; d.rectangle((x0,y0,x0+330,y0+92),fill=(214-q*14,176-q*8,112),outline=(90,50,30),width=4); d.text((x0+22,y0+22),'TICKET  2nd  %04d'%g.integers(9999),font=F('georgiab.ttf',30),fill=(90,40,28)); dm.rectangle((x0,y0,x0+330,y0+92),fill=255)
        else:
            for yy in range(110,440,20 if i==2 else 34): d.line((90,yy,90+g.integers(210,330),yy),fill=(60,58,90) if i==2 else (110,40,30),width=3 if i==2 else 5)
            dm.polygon([(66,58),(444,52),(450,462),(70,468)],fill=255)
        px_,py=(i%2)*512,(i//2)*512; im.paste(s,(px_,py)); k.paste(mk,(px_,py))
    a=np.asarray(im,np.float32)/255; a=a*(1-.08*np.clip(gn(m,m,40,40,507),-1,2)[...,None]); ov('ov_paper',a,np.asarray(k.filter(ImageFilter.GaussianBlur(.7)),np.float32)/255,1.)
if __name__=='__main__':
  for f in (meadow,wainscot,opal,glass,poster_a,poster_b,timetable,linemap,decals): f()
