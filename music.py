import numpy as np, wave
import json
ED=json.load(open('edition.json')); NS=len(ED['stories'])
D=json.load(open('durs.json')); names=['intro']+[str(i) for i in range(NS)]+['outro']
ST=[];acc=0
for n in names: ST.append(acc); acc+=D[n]
SR=44100; T=acc; N=int(SR*T); t=np.arange(N)/SR
out=np.zeros(N)
rng=np.random.default_rng(3)
def add(sig,start,g=1.0):
    i=int(start*SR); j=min(N,i+len(sig))
    if i<N and j>i: out[i:j]+=sig[:j-i]*g
def lp(x,a):  # one-pole lowpass
    y=np.empty_like(x); s=0.0
    for i in range(len(x)): s+=a*(x[i]-s); y[i]=s
    return y
bpm=120; beat=60/bpm
# kick
kt=np.arange(int(0.35*SR))/SR
kick=np.sin(2*np.pi*(45*kt+ (120/18)*(1-np.exp(-18*kt))))*np.exp(-7*kt)
# clap/snare
sn=rng.standard_normal(int(0.2*SR)); sn=(sn-lp(sn,0.15))*np.exp(-np.arange(len(sn))/SR*22)
# hat
ht=rng.standard_normal(int(0.05*SR)); ht=(ht-lp(ht,0.5))*np.exp(-np.arange(len(ht))/SR*90)
nb=int(T/beat)
for b in range(nb):
    st=b*beat
    if st<ST[1]: g=0.5
    else: g=1.0
    if st>T-3: g=0.6
    if b%4 in (0,2) or (b%8==7): add(kick,st,0.9*g)
    if b%4 in (1,3) and st>=ST[1]: add(sn,st,0.35*g)
    add(ht,st+beat/2,0.12*g); 
    if st>=ST[1]: add(ht,st,0.06*g)
# bass: A minor progression per bar (4 beats): A F C G
roots=[55.0,43.65,65.41,49.0]
bar=4*beat
for k in range(int(T/bar)+1):
    f=roots[k%4]; st=k*bar; n=int(bar*SR); tt=np.arange(n)/SR
    for q in range(8):
        s=int(q*beat/2*SR); e=s+int(beat/2*SR*0.9); 
        if e>n: break
        seg=tt[s:e]-tt[s]
        v=np.sin(2*np.pi*f*seg)+0.3*np.sin(2*np.pi*2*f*seg)
        env=np.minimum(1,seg/0.005)*np.exp(-seg*5)
        add(v*env,st+q*beat/2,0.28 if st>=ST[1] else 0.15)
# pluck arp
scale=[220,261.63,329.63,392,440,523.25]
chords=[[220,261.63,329.63],[174.61,220,261.63],[261.63,329.63,392],[196,246.94,293.66]]
for k in range(int(T/bar)+1):
    ch=chords[k%4]
    for q in range(16):
        st=k*bar+q*beat/4
        if st>=T or q%3==2: continue
        f=ch[q%3]*(2 if q%8>=4 else 1); n=int(0.25*SR); tt=np.arange(n)/SR
        v=(2*((f*tt)%1)-1); v=lp(v,0.25)*np.exp(-tt*14)
        add(v,st,0.06)
# pad drone
out+=0.05*np.sin(2*np.pi*110*t)*(0.6+0.4*np.sin(2*np.pi*0.1*t))
# whooshes and blips
starts=ST[1:]
wl=int(0.6*SR); wn=rng.standard_normal(wl); wt=np.arange(wl)/SR
for s0 in starts:
    env=np.sin(np.pi*wt/0.6)**2
    w=lp(wn*env, 0.08)*3
    pass
bt=np.arange(int(0.08*SR))/SR; blip=np.sin(2*np.pi*1320*bt)*np.exp(-bt*45)
for s0 in [0.6]+starts[:-1]:
    pass
# fades & normalize
fade=np.minimum(1,np.minimum(t/1.0,(T-t)/2.5)); out*=fade
out=np.tanh(out*1.2); out/=np.max(np.abs(out))*1.12
st=np.stack([out,out],1)
with wave.open('music_bed.wav','wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((st*32767).astype(np.int16).tobytes())
