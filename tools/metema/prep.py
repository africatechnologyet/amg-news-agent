import numpy as np,json,math
from PIL import Image,ImageDraw,ImageFilter
from scipy import ndimage as nd
Image.MAX_IMAGE_PIXELS=None
O="/home/claude/ev/repo/styles/amg-metema/demo/"
B={"L0":(28,-2,58,27),"L1":(33.2,10.4,39.2,15.4),"L2":(35.45,12.28,36.85,13.64),"L3":(36.03,12.85,36.27,13.08)};PAR={"L1":"L0","L2":"L1","L3":"L2"}
G={"L0":560,"L1":460,"L2":520,"L3":300,"L4":320}
my=lambda la:math.asinh(math.tan(math.radians(la)))
res={};gridmeta={}
def rs(a,w,h,o=1):
    return np.asarray(Image.fromarray(a.astype(np.float32),"F").resize((w,h),[0,Image.BILINEAR,Image.BICUBIC][o]))
def crop(a,p,c):
    H,W=a.shape[:2];f=lambda lo:(lo-p[0])/(p[2]-p[0])*W;g=lambda la:(my(p[3])-my(la))/(my(p[3])-my(p[1]))*H
    return a[int(g(c[3])):int(round(g(c[1]))),int(f(c[0])):int(round(f(c[2])))]
def nblur(a,m,s): return nd.gaussian_filter(a*m,s)/(nd.gaussian_filter(m,s)+1e-3)
for n,b in B.items():
    im=np.asarray(Image.open(n+".png")).astype(np.float32);H,W=im.shape[:2]
    h=rs(np.load(n+".npy"),W,H,2);r,g,bl=im[...,0],im[...,1],im[...,2]
    lim=6 if n=="L0" else 9
    g_=nd.gaussian_filter;rb=g_(bl-r,1.5);gr=g_(g-r,1.5);wat=((h<lim)&((rb>1)|(gr>(7 if n in('L2','L3','L4') else 99))))|(h<-25)&(n!="L1")&(bl>r) | ((h<-160)&(bl>r))
    wat=np.pad(wat,8,mode='edge');wat=nd.binary_opening(nd.binary_closing(wat,iterations=2),iterations=2)[8:-8,8:-8]
    lab,k=nd.label(wat);sz=np.bincount(lab.ravel());keep=sz>(W*H*.0004);keep[0]=False;wat=keep[lab]
    lab,k=nd.label(~wat);sz=np.bincount(lab.ravel());col=np.bincount(lab.ravel(),(r-bl).ravel())/np.maximum(sz,1);hh=np.bincount(lab.ravel(),(h>25).ravel());keep=(sz>40)&~((sz<W*H*.012)&(col<9)&(hh==0));keep[0]=False;wat=~keep[lab]
    land=(~wat).astype(np.float32);kmpp=(b[2]-b[0])*111.3*math.cos(math.radians((b[1]+b[3])/2))/W
    dist=nd.distance_transform_edt(wat).astype(np.float32)*kmpp
    if n!="L0": 
        P=res[PAR[n]];pd=rs(crop(P["dist"],B[PAR[n]],b),W,H);dist=np.where(wat,np.where(dist<pd*1.0,dist,pd*.5+dist*.5),0)
    # colour match to parent
    if n!="L0":
        pc=crop(P["raw"],B[PAR[n]],b).astype(np.float32);pl=crop(P["land"],B[PAR[n]],b);q=256;s=14
        sl=rs(land,q,q);pl2=rs(pl,q,q);gain=np.stack([rs(np.clip(nblur(rs(pc[...,c],q,q),pl2,s)/(nblur(rs(im[...,c],q,q),sl,s)+1),.6,1.7),W,H) for c in range(3)],-1)
        im=im*(1+(gain-1)*.85)
    raw=np.clip(im,0,255)
    # land grade
    x=raw/255;lum=(x*np.array([.3,.59,.11],np.float32)).sum(-1,keepdims=True);x=lum+(x-lum)*.92;x=x*np.array([.98,.94,1.03] if n not in('L3','L4') else [1.25,1.2,1.25],np.float32);x=np.clip(x,0,1.3)**1.22*1.02;x=x/(1+np.maximum(0,x-.72)*.55)
    # relief shading
    hs=nd.gaussian_filter(np.where(wat,0,np.maximum(h,0)),1.2 if n<"L3" else 3);gy,gx=np.gradient(hs,kmpp*1000);ex={"L0":9,"L1":5,"L2":3.2,"L3":2,"L4":2}[n]
    nx,ny=-gx*ex,-gy*ex;nz=1/np.sqrt(nx*nx+ny*ny+1);shade=(nx*-.55+ny*-.5+.67)*nz/.67
    x*=np.clip(.35+.65*shade,.3,1.4)[...,None]
    del nx,ny,nz,gx,gy,shade,lum
    # sea
    e=lambda k:np.exp(-dist/np.float32(k))[...,None];f4=lambda *q:np.array(q,np.float32);deep=f4(.012,.055,.125);mid=f4(.018,.16,.25);sh=f4(.07,.40,.44)
    sea=deep+(mid-deep)*e(42)+(sh-mid)*e(5.5)*.75
    reef=np.clip((g-r-14)/26,0,1)*np.clip((g-bl+22)/20,0,1);reef=nd.gaussian_filter(reef*wat,1.2)[...,None]
    sea=sea*(1-reef*.8)+np.clip(raw/255*np.array([.75,1.12,1.1],np.float32),0,1)*reef*.8
    m=nd.gaussian_filter(wat.astype(np.float32),.9)[...,None];x=x*(1-m)+sea*m
    Image.fromarray((np.clip(x,0,1)*255).astype("uint8")).save(O+n+".jpg",quality=91)
    Image.fromarray((m[...,0]*255).astype("uint8")).resize((2048,2048) if W>2100 else (W,H)).save(O+n+"w.jpg",quality=88)
    gh=rs(hs,G[n]+1,G[n]+1);gh.clip(0,6000).astype("<i2").tofile(O+n+".bin")
    res[n]=dict(raw=raw.astype('uint8'),land=land,dist=dist);res.pop({'L2':'L0','L3':'L1'}.get(n),None);del im,x,sea,reef,m,h,raw,e,r,g,bl,rb,gr,wat,lab,hs;print(n,W,H,'')
json.dump({n:dict(b=B[n],g=G[n]) for n in B},open(O+"lod.json","w"))
# country masks
d=json.load(open("/tmp/c.json"));S=3072;b=B["L0"];M={};bord={}
pt=lambda p:((p[0]-b[0])/(b[2]-b[0])*S,(my(b[3])-my(p[1]))/(my(b[3])-my(b[1]))*S)
for f in d["features"]:
    n=f["properties"]["ADMIN"]
    if n not in("Ethiopia","Sudan"):continue
    g=f["geometry"];P=g["coordinates"] if g["type"]=="MultiPolygon" else [g["coordinates"]];im=Image.new("L",(S,S));D=ImageDraw.Draw(im)
    for p in P:D.polygon([pt(q) for q in p[0]],fill=255)
    M[n]=im;r=max(P,key=lambda p:len(p[0]))[0];bord[n]=[[round(q[0],3),round(q[1],3)] for q in r[::(2 if n=="Djibouti" else 3)]]
E=np.asarray(M["Ethiopia"]).astype(np.float32);ed=nd.distance_transform_edt(E>0);glow=np.where(E>0,np.exp(-ed/16),0)*255
bl=lambda n:M[n].filter(ImageFilter.GaussianBlur(1));Z=Image.new("L",(S,S))
Image.merge("RGB",[bl("Ethiopia"),Image.fromarray(glow.astype("uint8")),Z]).save(O+"mask.png")
Image.merge("RGB",[bl("Sudan"),Z,Z]).save(O+"mask2.png")
E_=[q for q in next(f for f in d["features"] if f["properties"]["ADMIN"]=="Ethiopia")["geometry"]["coordinates"]]
ring=max(E_ if len(E_[0][0])==2 else [p[0] for p in E_],key=len)
import itertools
sud=set()
for f in d["features"]:
    if f["properties"]["ADMIN"]=="Sudan":
        g=f["geometry"]
        for p in (g["coordinates"] if g["type"]=="MultiPolygon" else [g["coordinates"]]):sud|={(round(q[0],4),round(q[1],4)) for q in p[0]}
hit=[(round(q[0],4),round(q[1],4)) in sud for q in ring];k=hit.index(False);r2=ring[k:]+ring[:k];h2=hit[k:]+hit[:k]
bord["Border"]=[[round(q[0],4),round(q[1],4)] for q,x in zip(r2,h2) if x];print("border pts",len(bord["Border"]),bord["Border"][0],bord["Border"][-1],[q for q in bord["Border"] if abs(q[1]-12.96)<.12])
json.dump(bord,open(O+"bord.json","w"))
s=Image.new("RGB",(1800,600))
for i,n in enumerate(("L1","L2","L3")):t=Image.open(O+n+".jpg");t.thumbnail((600,600));s.paste(t,(600*i,0))
s.save("chk.jpg")
