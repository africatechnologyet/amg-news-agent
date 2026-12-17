"""Narration: ElevenLabs API (needs ELEVENLABS_API_KEY and network access to api.elevenlabs.io); falls back to offline espeak-ng Amharic."""
import os, json, base64, subprocess, urllib.request, urllib.error, wave, ctypes
import numpy as np
VOICE_ID = os.environ.get("AMG_VOICE_ID", "RICX2eZrynfIVzQW9IWC")  # AMG Narrator Native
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
            score = ("am" in langs) * 10 + ("v4" in m["model_id"]) * 3 + ("v3" in m["model_id"]) * 2 - any(x in m["model_id"] for x in ("turbo", "flash")) * 4
            cands.append((score, m["model_id"]))
        cands.sort(reverse=True)
        if cands and cands[0][0] > 0: return cands[0][1]
    except Exception as e:
        print("model list failed:", e)
    return "eleven_v4"

# Spoken-form fixes: names the voice swallows or misreads. Applied to the audio only; subtitles keep the written form.
SAY = [(k, x) for k, x in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "say_am.json"), encoding="utf-8")).items() if not k.startswith("_")]
import re as _re
_E = "ሀ-፿"
def collapse(t):
    """Remove gemination marks: a 6th-form letter followed by a letter of the same row -> just that letter."""
    out = []
    for ch in t:
        if out and 0x1200 <= ord(ch) <= 0x137F and (ord(out[-1]) - 0x1200) % 8 == 5 and (ord(out[-1]) - 0x1200) // 8 == (ord(ch) - 0x1200) // 8 \
                : out[-1] = ch
        else: out.append(ch)
    return "".join(out)
def _lex(t):
    for k, x in SAY:
        if k[0] == "*":
            kk = k[1:]; p = x.find(kk)  # don't re-mark a word that already carries this mark
            guard = (f"(?<!{_re.escape(x[:p])})" if p > 0 else "") if p >= 0 else ""
            t = _re.sub(guard + _re.escape(kk), x, t)
        elif k[0] == "^": t = _re.sub(f"(?<![{_E}])" + _re.escape(k[1:]), x, t)
        elif _re.fullmatch(f"[{_E}]+", k): t = _re.sub(f"(?<![{_E}])" + _re.escape(k) + f"(?![{_E}])", x, t)
        else: t = t.replace(k, x)
    return t
def spoken(t, say=None):
    """Audio text: the agent's gemination-marked 'say' text, plus the shared lexicon for any word it left unmarked."""
    lex = _lex(t)
    if not say: return lex
    nw, sw, lw = t.split(), say.split(), lex.split()
    if len(nw) == len(sw) == len(lw):
        return " ".join(s if s != n else l for s, n, l in zip(sw, nw, lw))
    for k, x in SAY:  # word counts differ: keep the agent's marks, apply only the phrase/abbreviation fixes
        if k[0] not in "*^" and not _re.fullmatch(f"[{_E}]+", k): say = say.replace(k, x)
    return say

def tts_eleven(lines, outdir, key):
    first = pick_model(key); models = [first] + [m for m in ("eleven_v4", "eleven_v3") if m != first]
    keys = list(lines)
    for idx, (name, text) in enumerate(lines.items()):
        audio, err = None, None
        for model in models:
            body = {"text": text, "model_id": model, "language_code": "am",
                    "voice_settings": {"stability": float(os.environ.get("AMG_STABILITY", "0.7")), "similarity_boost": 0.8, "style": 0.0, "speed": float(os.environ.get("AMG_SPEED", "1.12"))},
                    "previous_text": lines[keys[idx-1]] if idx else "", "next_text": lines[keys[idx+1]] if idx + 1 < len(keys) else "",
                    "apply_text_normalization": "off"}
            for attempt in range(2):
                try:
                    try:  # word-level timings for subtitles (falls back to the plain request)
                        js = json.loads(_req(f"{API}/text-to-speech/{VOICE_ID}/with-timestamps?output_format=mp3_44100_128", body, key))
                        audio = base64.b64decode(js["audio_base64"]); al = js.get("alignment") or {}
                    except urllib.error.HTTPError as e2:
                        if e2.code == 401: raise
                        audio = _req(f"{API}/text-to-speech/{VOICE_ID}?output_format=mp3_44100_128", body, key); al = {}
                    break
                except urllib.error.HTTPError as e:
                    err = f"HTTP {e.code}: {e.read()[:300]!r}"
                    if e.code == 401: raise RuntimeError(err)
                    if e.code in (400, 422) and attempt == 0: [body.pop(x, None) for x in ("language_code", "previous_text", "next_text", "apply_text_normalization")]; continue
                    break
            if audio: models = [model]; break
        if not audio: raise RuntimeError(err)
        mp3 = os.path.join(outdir, f"v_{name}.mp3"); open(mp3, "wb").write(audio)
        words = _words(al)
        cut = max(0.0, words[0][0] - 0.05) if words else None
        _trim(mp3, os.path.join(outdir, f"voice_{name}.wav"), cut)
        if words: json.dump([[a - cut, b - cut] for a, b in words], open(os.path.join(outdir, f"voice_{name}.align.json"), "w"))
    print("ElevenLabs model:", models[0])
    return "elevenlabs:" + models[0]

def _words(al):
    """[(start, end)] per spoken word from ElevenLabs character alignment."""
    ch, st, en = al.get("characters") or [], al.get("character_start_times_seconds") or [], al.get("character_end_times_seconds") or []
    out, cur = [], None
    for c, a, b in zip(ch, st, en):
        if c.isspace():
            if cur: out.append(cur); cur = None
        elif cur is None: cur = [a, b]
        else: cur[1] = b
    if cur: out.append(cur)
    return out

def _trim(src, dst, cut=None):
    if cut is not None:  # exact lead cut (keeps word timings valid), then trailing silence as before
        af = f"atrim=start={cut:.3f},asetpts=PTS-STARTPTS,areverse,silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.12,areverse,afade=t=in:d=0.02"
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", src, "-af", af, "-ar", "44100", "-ac", "1", dst], check=True); return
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


# ---- Native-accent route: a native Amharic neural voice speaks the line (Microsoft Azure am-ET-AmehaNeural),
# then ElevenLabs Speech-to-Speech re-voices it with the AMG voice. Result: native Amharic rhythm and accent,
# AMG anchor's tone. Used only when AZURE_SPEECH_KEY (+ AZURE_SPEECH_REGION) is set.
AZ_VOICE = os.environ.get("AMG_NATIVE_VOICE", "am-ET-AmehaNeural")

def _azure_tts(text, key, region):
    ssml = ("<speak version='1.0' xml:lang='am-ET' xmlns:mstts='https://www.w3.org/2001/mstts'><voice name='%s'>"
            "<mstts:express-as style='newscast'><prosody rate='%s'>%s</prosody></mstts:express-as></voice></speak>"
            % (AZ_VOICE, os.environ.get("AMG_NATIVE_RATE", "-3%"), text.replace("&", "እና").replace("<", " ").replace(">", " ")))
    r = urllib.request.Request(f"https://{region}.tts.speech.microsoft.com/cognitiveservices/v1", data=ssml.encode(), method="POST",
        headers={"Ocp-Apim-Subscription-Key": key, "Content-Type": "application/ssml+xml",
                 "X-Microsoft-OutputFormat": "riff-44100hz-16bit-mono-pcm", "User-Agent": "amg-news"})
    return urllib.request.urlopen(r, timeout=120).read()

def _sts(wav_bytes, key):
    b = "----amg" + os.urandom(8).hex()
    def part(name, val, fn=None, ct=None):
        h = f'--{b}\r\nContent-Disposition: form-data; name="{name}"' + (f'; filename="{fn}"' if fn else "") + "\r\n"
        if ct: h += f"Content-Type: {ct}\r\n"
        return h.encode() + b"\r\n" + (val if isinstance(val, bytes) else val.encode()) + b"\r\n"
    vs = json.dumps({"stability": 0.6, "similarity_boost": 0.9, "style": 0.0, "use_speaker_boost": True})
    data = part("audio", wav_bytes, "line.wav", "audio/wav" if wav_bytes[:4] == b"RIFF" else "audio/mpeg") + part("model_id", os.environ.get("AMG_STS_MODEL", "eleven_multilingual_sts_v2")) \
         + part("voice_settings", vs) + part("remove_background_noise", "false") + f"--{b}--\r\n".encode()
    r = urllib.request.Request(f"{API}/speech-to-speech/{VOICE_ID}?output_format=mp3_44100_128", data=data, method="POST",
        headers={"xi-api-key": key, "Content-Type": f"multipart/form-data; boundary={b}"})
    return urllib.request.urlopen(r, timeout=180).read()

def _addis_tts(text, key):
    """Addis AI Voice 2: native Ethiopian Amharic TTS (best native-speaker naturalness in Amharic listening tests)."""
    import base64, uuid
    body = {"text": text, "voice_id": os.environ.get("AMG_ADDIS_VOICE", "am-simon"), "language": "am", "output_format": "wav_44100",
            "client_request_id": "amg-" + uuid.uuid4().hex}
    r = urllib.request.Request("https://api.addisassistant.com/api/v1/voice/generations", data=json.dumps(body).encode(), method="POST",
                               headers={"x-api-key": key, "content-type": "application/json", "User-Agent": "curl/8.5.0", "Accept": "*/*"})
    d = json.loads(urllib.request.urlopen(r, timeout=180).read()).get("data", {})
    a = d.get("audio") or ""
    if a.startswith("data:"): return base64.b64decode(a.split(",", 1)[1])
    url = d.get("audio_url") or (d.get("playback") or {}).get("url")
    if url: return urllib.request.urlopen(urllib.request.Request(url, headers={"x-api-key": key, "User-Agent": "curl/8.5.0"}), timeout=120).read()
    raise RuntimeError(f"Addis AI: no audio in response keys {list(d)}")

def tts_native_addis(lines, outdir, el_key, ad_key):
    for name, text in lines.items():
        src = _addis_tts(text, ad_key); direct = os.environ.get("AMG_NATIVE_MODE", "direct") == "direct" or not el_key
        raw = os.path.join(outdir, f"v_{name}." + ("wav" if direct else "mp3")); open(raw, "wb").write(src if direct else _sts(src, el_key))
        _trim(raw, os.path.join(outdir, f"voice_{name}.wav"))
    return f"native:addis-{os.environ.get('AMG_ADDIS_VOICE', 'am-simon')}" + ("" if direct else "+elevenlabs-sts")

def tts_native(lines, outdir, el_key, az_key, region):
    for name, text in lines.items():
        src = _azure_tts(text, az_key, region)
        mp3 = os.path.join(outdir, f"v_{name}.mp3"); open(mp3, "wb").write(_sts(src, el_key))
        _trim(mp3, os.path.join(outdir, f"voice_{name}.wav"))
    return f"native:{AZ_VOICE}+elevenlabs-sts"

CACHE = os.path.expanduser(os.environ.get("AMG_VOICE_CACHE", "~/.cache/amg_voice"))

def _synth(lines, outdir):
    key = os.environ.get("ELEVENLABS_API_KEY")
    ad = os.environ.get("ADDIS_API_KEY")
    if key and ad:
        try: return tts_native_addis(lines, outdir, key, ad)
        except Exception as e: print("Addis native route failed, trying next:", e)
    az = os.environ.get("AZURE_SPEECH_KEY")
    if key and az:
        try: return tts_native(lines, outdir, key, az, os.environ.get("AZURE_SPEECH_REGION", "eastus"))
        except Exception as e: print("Native route failed, using ElevenLabs direct:", e)
    if key:
        try: return tts_eleven(lines, outdir, key)
        except Exception as e: print("ElevenLabs failed, using fallback:", e)
    return tts_espeak(lines, outdir)

def make_voice(lines, outdir):
    """Synthesize each line once; identical text + voice settings are reused from the cache on rebuilds (saves credits and time)."""
    import hashlib, shutil
    lines = {k: (spoken(*t) if isinstance(t, tuple) else spoken(t)) for k, t in lines.items()}
    route = "|".join(os.environ.get(x, "") for x in ("AMG_VOICE_ID", "AMG_MODEL", "AMG_STABILITY", "AMG_ADDIS_VOICE")) + "|speed=" + os.environ.get("AMG_SPEED", "1.12") + "|align1" + \
            "|" + "".join("1" if os.environ.get(x) else "0" for x in ("ELEVENLABS_API_KEY", "ADDIS_API_KEY", "AZURE_SPEECH_KEY"))
    os.makedirs(CACHE, exist_ok=True)
    hk = {n: hashlib.sha1((route + "|" + t).encode()).hexdigest() for n, t in lines.items()}
    todo = {n: t for n, t in lines.items() if not os.path.exists(os.path.join(CACHE, hk[n] + ".wav"))}
    label = None
    if todo:
        label = _synth(todo, outdir)
        if not label.startswith("espeak"):
            for n in todo:
                shutil.copy(os.path.join(outdir, f"voice_{n}.wav"), os.path.join(CACHE, hk[n] + ".wav"))
                if os.path.exists(os.path.join(outdir, f"voice_{n}.align.json")): shutil.copy(os.path.join(outdir, f"voice_{n}.align.json"), os.path.join(CACHE, hk[n] + ".align.json"))
                open(os.path.join(CACHE, hk[n] + ".txt"), "w").write(label)
    for n in lines:
        if n not in todo:
            shutil.copy(os.path.join(CACHE, hk[n] + ".wav"), os.path.join(outdir, f"voice_{n}.wav"))
            if os.path.exists(os.path.join(CACHE, hk[n] + ".align.json")): shutil.copy(os.path.join(CACHE, hk[n] + ".align.json"), os.path.join(outdir, f"voice_{n}.align.json"))
            label = label or open(os.path.join(CACHE, hk[n] + ".txt")).read()
    if len(todo) < len(lines): print(f"voice cache: reused {len(lines) - len(todo)} of {len(lines)} lines")
    tempo = float(os.environ.get("AMG_TEMPO", "1.12"))  # social-media pace: speed up without changing the voice's pitch
    if abs(tempo - 1) > 0.01 and not label.startswith("espeak"):
        for n in lines:
            p = os.path.join(outdir, f"voice_{n}.wav"); q = p + ".t.wav"
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", p, "-af", f"atempo={tempo}", q], check=True); os.replace(q, p)
            ap = os.path.join(outdir, f"voice_{n}.align.json")
            if os.path.exists(ap): json.dump([[a / tempo, b / tempo] for a, b in json.load(open(ap))], open(ap, "w"))
    return label

def length(path):
    w = wave.open(path); return w.getnframes() / w.getframerate()
