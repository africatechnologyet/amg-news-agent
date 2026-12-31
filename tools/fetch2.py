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

b=(43.27,12.5,43.53,12.76)
a=mos(S2,14,b);e=np.asarray(mos(EL,12,b)).astype(np.float32);h=e[...,0]*256+e[...,1]+e[...,2]/256-32768
a.save("L4.png");np.save("L4.npy",h);print(a.size,h.shape,h.max())
u="https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi?SERVICE=WMS&REQUEST=GetMap&VERSION=1.1.1&LAYERS=BlueMarble_ShadedRelief_Bathymetry&STYLES=&SRS=EPSG:4326&BBOX=%d,%d,%d,%d&WIDTH=2048&HEIGHT=2048&FORMAT=image/jpeg"
g=Image.new("RGB",(8192,4096))
for i in range(4):
    for j in range(2): g.paste(get(u%(-180+i*90,-90+j*90,-90+i*90,j*90)),(i*2048,(1-j)*2048))
x=np.asarray(g).astype(np.float32)/255;x=np.clip(x**1.12*np.array([1,1.02,1.08],np.float32),0,1);Image.fromarray((x*255).astype("uint8")).save("/home/claude/ev/repo/styles/amg-sat/demo/earth.jpg",quality=92);print(x.mean())
