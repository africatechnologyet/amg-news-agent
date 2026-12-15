import numpy as np, wave, json
SR=44100; rng=np.random.default_rng(7)
ED=json.load(open('edition.json')); NS=len(ED['stories'])
D=json.load(open('durs.json')); names=['intro']+[str(i) for i in range(NS)]+['outro']
ST=[];acc=0
for n in names: ST.append(acc); acc+=D[n]
T=acc; N=int(SR*T); out=np.zeros(N)
def add(sig,t,g=1.0):
    i=int(t*SR); j=min(N,i+len(sig))
    if 0<=i<N: out[i:j]+=sig[:j-i]*g
def lp(x,a):
    y=np.empty_like(x); s=0.0
    for i in range(len(x)): s+=a*(x[i]-s); y[i]=s
    return y
def tt(d): return np.arange(int(d*SR))/SR
# whoosh (filtered noise swell with sweep)
def whoosh(d=0.7):
    t=tt(d); n=rng.standard_normal(len(t)); env=np.sin(np.pi*t/d)**2
    lo=lp(n,0.03); mid=lp(n,0.15)-lo
    k=t/d; return (lo*(1-k)+mid*k*1.5)*env*4
def boom(d=1.2):
    t=tt(d); f=55*np.exp(-t*1.5)+30
    return (np.sin(2*np.pi*np.cumsum(f)/SR)*np.exp(-t*3.2) + lp(rng.standard_normal(len(t)),0.02)*np.exp(-t*8)*3)
def pop(f=900,d=0.12):
    t=tt(d); return np.sin(2*np.pi*(f*t+ 600*t*t*-3))*np.exp(-t*38)+0.3*lp(rng.standard_normal(len(t)),0.4)*np.exp(-t*80)
def tick(f=2400,d=0.03):
    t=tt(d); return np.sin(2*np.pi*f*t)*np.exp(-t*160)
def ding(f=1568,d=0.9):
    t=tt(d); return (np.sin(2*np.pi*f*t)+0.4*np.sin(2*np.pi*f*2.01*t)+0.2*np.sin(2*np.pi*f*3.02*t))*np.exp(-t*5)
def ping(f=1050,d=1.0):
    t=tt(d); return np.sin(2*np.pi*f*t)*np.exp(-t*4)*(1+0.3*np.sin(2*np.pi*6*t))
def swipe(d=0.25):
    t=tt(d); n=lp(rng.standard_normal(len(t)),0.35)-lp(rng.standard_normal(len(t)),0.05); return n*np.sin(np.pi*t/d)**1.5*2
def riser(d=1.0):
    t=tt(d); f=200+900*(t/d)**2; return (np.sin(2*np.pi*np.cumsum(f)/SR)*0.4+lp(rng.standard_normal(len(t)),0.1)*1.5)*(t/d)**2
def type_clicks(t0,dur,n):
    for k in range(n): add(tick(3200+rng.integers(-400,400),0.02),t0+k*dur/n,0.12)
nums={str(i):int(bool(st.get("num"))) for i,st in enumerate(ED["stories"])}
# intro
add(riser(0.9),0.0,0.25); add(boom(),0.55,0.55); add(swipe(),0.3,0.3); add(swipe(),0.6,0.35)
for j in range(min(NS,5)): add(ping(1050+j*120),0.6+j*0.22,0.12)
for k,n in enumerate(names[1:-1]):
    s=ST[k+1]; d=D[n]
    add(whoosh(0.9),s-0.35,0.5)                     # camera fly between stories
    add(boom(0.9),s+0.55,0.3); add(whoosh(1.0)*0.6,s+0.5,0.25)   # red ink spreads
    for q in range(4): add(tick(3000+q*150,0.02),s+0.55+q*0.09,0.1)  # headline words typing
    add(swipe(),s+0.95,0.3)                          # red box sweep
    add(ping(),s+1.0,0.15)                           # pin lands
    add(pop(700),s+1.15,0.5)                         # picture card bounce
    if nums[n]:
        for q in range(14): add(tick(2600,0.025),s+1.45+q*(1.0/14),0.18)
        add(ding(),s+2.45,0.16)
    add(pop(1100,0.1),s+2.1,0.4); type_clicks(s+2.15,0.4,8)
    add(tick(1800,0.05),s+d-1.4,0.25)                # NEXT label
# outro
s=ST[-1]; add(pop(900),s+1.5,0.4); add(pop(1500,0.08),s+2.5,0.5); add(ding(2093,0.6),s+2.55,0.08); add(whoosh(),s-0.5,0.45); add(boom(1.6),s+0.1,0.45); add(ding(1175,1.6),s+0.5,0.12); add(ding(1568,1.6),s+0.55,0.08)
out=np.tanh(out*1.1)*0.9
st=np.stack([out,out],1)
with wave.open('sfx.wav','wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((st*32767).astype(np.int16).tobytes())
print(T)
