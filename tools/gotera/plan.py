import json,subprocess,numpy as np
w=json.load(open('words.json'))
S=[.8,1.8,4.1,5.4,7.7,11.6,12.5,15.35,22.4,24.0,25.8,27.85,30.9,33.6,36.3,38.6,40.4,44.3,46.8,49.9,51.15,53.7,55.9,56.85,60.0,61.7]
sr=48000;rd=lambda f:np.frombuffer(subprocess.run(f"ffmpeg -v error -i {f} -ac 1 -ar {sr} -f f32le -",shell=True,capture_output=True).stdout,np.float32)
a=rd('voice.wav');N=64*sr;v=np.zeros(N);o=[]
for k,s in enumerate(S):
    q=[x for x in w if x[0]==k];b,e=q[0][2],q[-1][3]
    pb=max(0,b-.09);pe=min(len(a)/sr,e+.13);c=a[int(pb*sr):int(pe*sr)].copy();n=int(.03*sr);c[:n]*=np.linspace(0,1,n);c[-3*n:]*=np.linspace(1,0,3*n);i=int((s-(b-pb))*sr);v[i:i+len(c)]+=c
    for x in q:o.append([k,x[1],round(x[2]-b+s,2),round(x[3]-b+s,2),x[4]])
json.dump(o,open('words_t.json','w'),ensure_ascii=False)
# ---- sound design
from scipy.signal import butter,sosfilt
r=np.random.default_rng(2);t=np.arange(N)/sr;f=lambda x,lo,hi:sosfilt(butter(3,[lo,hi],'band',fs=sr,output='sos'),x);lp=lambda x,h:sosfilt(butter(3,h,'low',fs=sr,output='sos'),x)
env=lambda a,b,fa=.6,fb=.6:np.clip((t-a)/fa,0,1)*np.clip((b-t)/fb,0,1);nz=r.standard_normal(N)
wind=f(nz,120,700)*(.6+.4*np.sin(2*np.pi*.13*t))*.35*(env(-1,19.2,.6,.15)+env(49.2,60,1.5,2)*.8)
def pad(fr,A):return sum(np.sin(2*np.pi*x*t*(1+d)+p)*(1/(i+1.4)) for i,x in enumerate(fr) for d,p in((0,0),(.0021,1),(-.0017,2)))*A
dr=lp(pad([55,82.4,110,130.8],.07),900)*env(0,19.1,4,.12)*(.6+.4*np.clip(t/19,0,1))+lp(pad([49,73.4,98,116.5,146.8],.08),1100)*env(21.6,43.6,2,1)+lp(pad([55,110,164.8,220,261.6,329.6],.06),1800)*env(51.5,64,3,1.6)
rise=f(nz,300,3000)*np.clip((t-14)/5.1,0,1)**3*(t<19.05)*.18
hb=np.zeros(N);x=7.5
while x<19:
    for d,g in((0,1),(.17,.65)):
        i=int((x+d)*sr);m=int(.25*sr);tt=np.arange(m)/sr;hb[i:i+m]+=np.sin(2*np.pi*(52-60*tt)*tt)*np.exp(-tt*16)*g*(.35+.5*(x-7.5)/11.5)
    x+=1.15-.6*(x-7.5)/11.5
def boom(T,g):
    y=np.zeros(N);i=int(T*sr);m=min(N-i,9*sr);tt=np.arange(m)/sr;n=r.standard_normal(m)
    b=np.sin(2*np.pi*(26*tt+22*(1-np.exp(-tt*5))/5*3))*np.exp(-tt*.95)*1.5+lp(n,170)*np.exp(-tt*.75)*7+lp(n,1400)*np.exp(-tt*4)*2.2+n*np.exp(-tt*22)*.5
    q=lp(np.tanh(b*1.1),3800);e=np.minimum(1,(m-np.arange(m))/(sr*.5));y[i:i+m]=q*g*e*.8;return y
bm=boom(20.05,.95)+boom(32.95,1.0)
for T,g in((21.6,.3),(22.9,.22),(25.5,.3),(26.7,.25),(28.4,.3),(29.6,.2),(35.4,.3),(37.4,.35),(39.0,.5),(41.6,.2)):bm+=boom(T,g)*.55
ring=np.sin(2*np.pi*5200*t)*.02*np.clip((t-20.4)/.3,0,1)*np.exp(-np.clip(t-20.6,0,9)*.8)*(t>20.3)
fire=(lp(nz,240)*1.3+f(nz,900,5000)*(r.random(N)>.9992).astype(float).cumsum()*0)*.35*env(20.6,43.6,1.5,.5)
cr=np.zeros(N)
for T in r.uniform(21,43,520):
    i=int(T*sr);m=int(r.uniform(.004,.03)*sr);cr[i:i+m]+=r.standard_normal(m)*np.exp(-np.arange(m)/m*5)*r.uniform(.03,.16)
wh=np.zeros(N)
for T in r.uniform(22.5,31.5,16):
    m=int(.9*sr);i=int(T*sr);tt=np.arange(m)/sr;wh[i:i+m]+=np.sin(2*np.pi*(1900*tt-650*tt**2))*np.sin(np.pi*tt/.9)**2*.03
pn=np.zeros(N)
for T,fr,g in((44.0,220,.5),(45.6,261.6,.45),(47.2,329.6,.42),(48.9,220,.4),(53.6,261.6,.45),(55.2,329.6,.4),(56.8,392,.4),(58.4,329.6,.4),(60.0,440,.45),(61.6,329.6,.35)):
    i=int(T*sr);m=min(N-i,int(3.5*sr));tt=np.arange(m)/sr;pn[i:i+m]+=sum(np.sin(2*np.pi*fr*h*tt)*np.exp(-tt*(1.1+h*.7))/h**1.6 for h in(1,2,3,4))*g*.22*np.clip(tt/.006,0,1)
hiss=f(nz,2000,6000)*.02*env(36,43.4,.1,.02)
bed=wind+dr+rise+hb*.9+bm+ring+fire+cr+wh+pn+hiss
g=np.convolve(np.abs(v)[::480],np.ones(25)/25,'same');g=np.interp(np.arange(N),np.arange(len(g))*480,g);bed*=1-.5*np.clip(g*14,0,1)
v=v/abs(v).max()*.95;mx=np.tanh((v*.95+bed*.62)*.95)
R=np.roll(bed,int(.011*sr))*.12;st=np.stack([mx+R,mx-R],1).astype('<f4')
p=subprocess.run(f"ffmpeg -y -v error -f f32le -ar {sr} -ac 2 -i - -af highpass=f=28,volume=1.5dB,alimiter=limit=0.63:attack=4:release=120:level=false,atrim=0:64 -ar 48000 mix.wav",shell=True,input=st.tobytes());print('mix',p.returncode)
