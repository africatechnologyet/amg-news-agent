"""Narration: ElevenLabs API (needs ELEVENLABS_API_KEY and network access to api.elevenlabs.io); falls back to offline espeak-ng Amharic."""
import os, json, subprocess, urllib.request, urllib.error, wave, ctypes
import numpy as np
VOICE_ID = os.environ.get("AMG_VOICE_ID", "CwhRBWXzGAHq8TQ4Fs17")  # Roger
API = "https://api.elevenlabs.io/v1"

def _req(url, data=None, key=None):
    h = {"xi-api-key": key, "Content-Type": "application/json", "Accept": "*/*"}
    r = urllib.request.Request(url, data=json.dumps(data).encode() if data else None, headers=h, method="POST" if data else "GET")
    return urllib.request.urlopen(r, timeout=120).read()

def pick_model(key):
    pref = os.environ.get("AMG_MODEL")
    if pref: return pref
    try:
        models = json.loads(_req(f"{API}/models", key=key))
        cands = []
        for m in models:
            if not m.get("can_do_text_to_speech"): continue
            langs = [l.get("language_id") for l in m.get("languages", [])]
            score = ("am" in langs) * 10 + ("v4" in m["model_id"]) * 3 + ("v3" in m["model_id"]) * 2
            cands.append((score, m["model_id"]))
        cands.sort(reverse=True)
        if cands and cands[0][0] > 0: return cands[0][1]
    except Exception as e:
        print("model list failed:", e)
    return "eleven_v4"

def tts_eleven(lines, outdir, key):
    first = pick_model(key); models = [first] + [m for m in ("eleven_v4", "eleven_v3") if m != first]
    for name, text in lines.items():
        audio, err = None, None
        for model in models:
            body = {"text": text, "model_id": model, "language_code": "am",
                    "voice_settings": {"stability": float(os.environ.get("AMG_STABILITY", "0.5")), "similarity_boost": 0.8, "style": 0.0, "speed": float(os.environ.get("AMG_SPEED", "0.95"))}}
            for attempt in range(2):
                try:
                    audio = _req(f"{API}/text-to-speech/{VOICE_ID}?output_format=mp3_44100_128", body, key); break
                except urllib.error.HTTPError as e:
                    err = f"HTTP {e.code}: {e.read()[:300]!r}"
                    if e.code == 401: raise RuntimeError(err)
                    if e.code in (400, 422) and attempt == 0: body.pop("language_code"); body.pop("voice_settings", None); continue
                    break
            if audio: models = [model]; break
        if not audio: raise RuntimeError(err)
        mp3 = os.path.join(outdir, f"v_{name}.mp3"); open(mp3, "wb").write(audio)
        _trim(mp3, os.path.join(outdir, f"voice_{name}.wav"))
    print("ElevenLabs model:", models[0])
    return "elevenlabs:" + models[0]

def _trim(src, dst):
    af = "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.12,areverse,afade=t=in:d=0.02"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-af", af, "-ar", "44100", "-ac", "1", dst], check=True)

def tts_espeak(lines, outdir):
    import espeakng_loader as E
    lib = ctypes.CDLL(E.get_library_path()); buf = []
    CB = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.POINTER(ctypes.c_short), ctypes.c_int, ctypes.c_void_p)
    def cb(w, n, ev):
        if n > 0: buf.append(np.ctypeslib.as_array(w, shape=(n,)).copy())
        return 0
    cbf = CB(cb); sr = lib.espeak_Initialize(1, 500, E.get_data_path().encode(), 0)
    lib.espeak_SetSynthCallback(cbf); lib.espeak_SetVoiceByName(b"am")
    lib.espeak_SetParameter(1, 150, 0); lib.espeak_SetParameter(3, 45, 0)
    for name, text in lines.items():
        buf.clear(); t = text.encode(); lib.espeak_Synth(t, len(t) + 1, 0, 1, 0, 1, None, None); lib.espeak_Synchronize()
        raw = os.path.join(outdir, f"v_{name}.wav")
        with wave.open(raw, "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(np.concatenate(buf).astype(np.int16).tobytes())
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", raw, "-af", "highpass=f=90,lowpass=f=7000", "-ar", "44100", "-ac", "1", os.path.join(outdir, f"voice_{name}.wav")], check=True)
    return "espeak (robotic fallback)"

def make_voice(lines, outdir):
    key = os.environ.get("ELEVENLABS_API_KEY")
    if key:
        try: return tts_eleven(lines, outdir, key)
        except Exception as e: print("ElevenLabs failed, using fallback:", e)
    return tts_espeak(lines, outdir)

def length(path):
    w = wave.open(path); return w.getnframes() / w.getframerate()
