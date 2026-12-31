import math,io,urllib.request,numpy as np,time
from PIL import Image
from concurrent.futures import ThreadPoolExecutor as T
Image.MAX_IMAGE_PIXELS=None
S2="https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg";EL="https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
def get(u):
    for k in range(5):
        try: return Image.open(io.BytesIO(urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"AMG-explainer/1.0"}),timeout=40).read())).convert("RGB")
        except Exception as e: err=e;time.sleep(1+k)
    print("FAIL",u,err);return Image.new("RGB",(256,256))
def px(lon,lat,z): n=256*2**z;return (lon+180)/360*n,(1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*n
def mos(t,z,b):
    x0,y0=px(b[0],b[3],z);x1,y1=px(b[2],b[1],z);X=range(int(x0//256),int(x1//256)+1);Y=range(int(y0//256),int(y1//256)+1)
    im=Image.new("RGB",(256*len(X),256*len(Y)));J=[(x,y) for x in X for y in Y]
    with T(16) as p:
        for (x,y),i in zip(J,p.map(lambda q:get(t.format(z=z,x=q[0],y=q[1])),J)): im.paste(i,((x-X[0])*256,(y-Y[0])*256))
    return im.crop((round(x0-X[0]*256),round(y0-Y[0]*256),round(x1-X[0]*256),round(y1-Y[0]*256)))

for n,(b,z,ze) in {"L1":((33.2,10.4,39.2,15.4),10,9),"L2":((35.45,12.28,36.85,13.64),12,11),"L3":((36.03,12.85,36.27,13.08),14,12)}.items():
    a=mos(S2,z,b);e=np.asarray(mos(EL,ze,b)).astype(np.float32);h=e[...,0]*256+e[...,1]+e[...,2]/256-32768
    a.save(n+".png");np.save(n+".npy",h);print(n,a.size,h.min(),h.max(),flush=True)
