import numpy as np, wave, json
SR=44100; rng=np.random.default_rng(7)
ED=json.load(open('edition.json')); NS=len(ED['stories'])
D=json.load(open('durs.json')); names=(['intro'] if 'intro' in D else [])+[str(i) for i in range(NS)]+['outro']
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
# intro: one clean broadcast hit
add(riser(0.9),0.0,0.12); add(boom(1.4),0.55,0.35); add(swipe(),0.5,0.12)
T0_=0.0 if 'intro' in D else 2.3  # no intro: story 1 starts already 2.3 s into its animation
for k,n in enumerate(names[1:-1] if 'intro' in D else names[:-1]):
    s0=ST[names.index(n)]-(T0_ if n=='0' else 0)
    add(lp(whoosh(1.0),0.25),s0-0.4,0.22)            # soft camera move
    add(boom(1.0),s0+0.55,0.12)                      # low, gentle hit under the headline
    add(ping(880,1.2),s0+1.0,0.05)                   # pin, quiet bell
    if nums[n]: add(ding(1318,1.0),s0+2.45,0.05)
# outro
s0=ST[-1]; add(lp(whoosh(),0.25),s0-0.5,0.22); add(boom(1.6),s0+0.1,0.25); add(ding(1175,1.6),s0+0.5,0.06); add(ding(1568,1.6),s0+0.55,0.04)
import os, subprocess
AUD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "audio")
def load(n):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", os.path.join(AUD, n + ".mp3"), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32).astype(np.float64); return x / (np.abs(x).max() + 1e-9)
NEED = ("whoosh", "hit", "ping", "intro_sting", "pop", "swipe", "typing", "riser", "ding", "transition")
if all(os.path.exists(os.path.join(AUD, n + ".mp3")) for n in NEED) and os.environ.get("AMG_SYNTH_SFX") != "1":
    out[:] = 0  # ElevenLabs broadcast effects, each tied to an on-screen motion (times match render.py)
    A = {n: load(n) for n in NEED}
    add(A["intro_sting"], 0.0, 0.5)
    FLIGHT = ED.get("look") == "flight"
    if FLIGHT:  # satellite flight look: sounds follow beats.py
        import sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import beats
        for k, n in enumerate(names[1:-1] if "intro" in D else names[:-1]):
            s0, d, st = ST[names.index(n)], D[n], ED["stories"][int(n)]; first = n == "0"
            if not first: add(A["whoosh"], s0 - 0.05, 0.45); add(A["hit"], s0 + beats.FLY, 0.28); add(A["typing"], s0 + 0.55, 0.12); add(A["swipe"], s0 + 1.0, 0.22)
            if st.get("dive") is not False and not st.get("link"): add(A["swipe"], s0 + beats.dive_at(first) + 0.2, 0.3)
            for kind, a, b in beats.plan(st, d, first):
                if a > 0: add(A["pop"], s0 + a, 0.3)
                if kind == "num" and a > 0: add(A["typing"], s0 + a + 0.15, 0.1); add(A["ding"], s0 + a + 1.15, 0.22)
            if st.get("link"): add(A["riser"], s0 + beats.FLY + 0.2, 0.2)
    for k, n in enumerate([] if FLIGHT else names[1:-1] if "intro" in D else names[:-1]):
        s0, d, st = ST[names.index(n)] - (T0_ if n == "0" else 0), D[n], ED["stories"][int(n)]
        add(A["whoosh"], s0 - 0.1, 0.4)                  # camera flies to the new place (motion blur)
        add(A["hit"], s0 + 0.55, 0.28)                   # red ink spreads over the country
        add(A["typing"], s0 + 0.55, 0.12)                # headline types in
        add(A["swipe"], s0 + 1.0, 0.25)                  # red headline box sweeps in
        add(A["ping"], s0 + 1.0, 0.22)                   # pin lands, radar rings
        add(A["pop"], s0 + 1.15, 0.3)                    # picture / quote / people card pops in
        if st.get("num"): add(A["typing"], s0 + 1.45, 0.1); add(A["ding"], s0 + 2.45, 0.22)   # number counts up, lands
        if st.get("link"): add(A["riser"], s0 + 1.2, 0.2)                                     # line drawn to the second place
        add(A["pop"], s0 + 2.1, 0.22)                    # source card pops in
        add(A["transition"], s0 + d - 0.5, 0.42)         # story outro transition
    s0 = ST[-1]; add(A["hit"], s0 + 0.1, 0.35); add(A["pop"], s0 + 1.5, 0.25)
out=np.tanh(out*1.1)*0.9
st=np.stack([out,out],1)
with wave.open('sfx.wav','wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((st*32767).astype(np.int16).tobytes())
print(T)
