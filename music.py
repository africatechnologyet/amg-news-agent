"""Broadcast-news music bed: staccato string pulse, soft timpani, warm pad, clock tick. Writes music_bed.wav."""
import numpy as np, wave, json, os
ED = json.load(open('edition.json')); NS = len(ED['stories'])
D = json.load(open('durs.json')); names = (['intro'] if 'intro' in D else []) + [str(i) for i in range(NS)] + ['outro']
ST = []; acc = 0
for n in names: ST.append(acc); acc += D[n]
SR = 44100; T = acc; N = int(SR * T); t = np.arange(N) / SR
BED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "audio", "news_bed.mp3")
if os.path.exists(BED) and os.environ.get("AMG_SYNTH_MUSIC") != "1":  # ElevenLabs-made news bed, looped to the edition length
    import subprocess
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-stream_loop", "-1", "-i", BED, "-t", f"{T:.2f}", "-af",
                    f"afade=t=in:d=1.2,afade=t=out:st={max(T - 2.5, 0):.2f}:d=2.5", "-ar", "44100", "-ac", "2", "music_bed.wav"], check=True)
    raise SystemExit
L = np.zeros(N); R = np.zeros(N)

def add(sig, start, g=1.0, pan=0.0):
    i = int(start * SR); j = min(N, i + len(sig))
    if 0 <= i < N and j > i:
        L[i:j] += sig[:j - i] * g * (1 - pan); R[i:j] += sig[:j - i] * g * (1 + pan)
def tt(d): return np.arange(int(d * SR)) / SR
def saw(f, x, det=0.0):  # soft saw from a few harmonics (string/synth tone)
    return sum(np.sin(2 * np.pi * f * (1 + det) * k * x) / k for k in range(1, 7))

bpm = 112; beat = 60 / bpm; bar = 4 * beat; nbar = int(T / bar) + 1
# D minor news progression: Dm  Bb  F  C
chords = [[146.83, 174.61, 220.0], [116.54, 146.83, 174.61], [174.61, 220.0, 261.63], [130.81, 164.81, 196.0]]
bass = [73.42, 58.27, 87.31, 65.41]
x = tt(beat / 4 * 0.8)
env_st = np.minimum(1, x / 0.004) * np.exp(-x * 22)           # staccato stab
xb = tt(bar); env_pad = np.minimum(1, xb / 0.6) * np.minimum(1, (bar - xb) / 0.4)
xt = tt(1.4); timp = lambda f: (np.sin(2 * np.pi * f * xt) + 0.5 * np.sin(2 * np.pi * f * 1.5 * xt)) * np.exp(-xt * 3.5)
tk = tt(0.03); tick = np.sin(2 * np.pi * 3800 * tk) * np.exp(-tk * 180)
body0 = ST[1]
for k in range(nbar):
    s0 = k * bar; ch = chords[k % 4]; full = s0 >= body0 - 0.01
    for q in range(16):  # 16th-note pulse with a news-theme accent pattern
        st = s0 + q * beat / 4
        if st >= T: break
        a = (1.0 if q in (0, 3, 6, 8, 11, 14) else 0.55) * (1 if full else 0.6)
        f = ch[q % 3] * (2 if q % 4 == 3 else 1)
        add(saw(f, x, 0.003) * env_st, st, 0.020 * a, pan=-0.25)
        add(saw(f, x, -0.003) * env_st, st, 0.020 * a, pan=0.25)
    pad = sum(np.sin(2 * np.pi * f * xb) + 0.3 * np.sin(2 * np.pi * 2 * f * xb) for f in ch) * env_pad
    add(pad, s0, 0.018)
    for st, d in ((s0, beat * 1.4), (s0 + beat * 1.5, beat * 0.9), (s0 + beat * 3, beat * 0.9)):
        xx = tt(d); add(np.sin(2 * np.pi * bass[k % 4] * xx) * np.minimum(1, xx / 0.01) * np.exp(-xx * 2.5), st, 0.16 if full else 0.08)
    if k % 2 == 0: add(timp(bass[k % 4]), s0, 0.12)
    for q in range(4): add(tick, s0 + q * beat, 0.05 if q else 0.08)  # newsroom clock tick
fade = np.minimum(1, np.minimum(t / 1.2, (T - t) / 2.5)); L *= fade; R *= fade
out = np.stack([L, R], 1); out = np.tanh(out * 1.5); out /= np.max(np.abs(out)) * 1.12
with wave.open('music_bed.wav', 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((out * 32767).astype(np.int16).tobytes())
