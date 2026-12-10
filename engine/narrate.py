"""Narration for story.json (v3, beat based) -> narration.wav + timeline.json.

Each beat: {"text": "...", "voice": "narrator" | "male2" | "female", ...}.
Voice engine: Microsoft neural voices via edge-tts when the host is reachable (much more human),
otherwise Kokoro (offline). Word timings come from edge-tts word boundaries, or are estimated for Kokoro.
"""
import asyncio, json, math, os, re, subprocess, sys, tempfile
import numpy as np
import soundfile as sf

SR = 24000
EDGE_VOICES = {"narrator": "es-ES-AlvaroNeural", "male2": "es-MX-JorgeNeural", "female": "es-ES-ElviraNeural",
               "female2": "es-MX-DaliaNeural", "kid": "es-ES-AlvaroNeural"}
EDGE_STYLE = {"narrator": ("-4%", "-6Hz"), "male2": ("+0%", "-2Hz"), "female": ("-2%", "+0Hz"), "female2": ("+0%", "+0Hz")}
KOKORO_VOICES = {"narrator": "em_alex", "male2": "em_santa", "female": "ef_dora", "female2": "ef_dora"}
GAP = 0.18  # silence between beats (s); beats are already split on sentences/phrases


def proxy():
    return os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")


async def _edge(text, voice, rate, pitch, mp3):
    import edge_tts
    kw = {"proxy": proxy()} if proxy() else {}
    c = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch, boundary="WordBoundary", **kw)
    words = []
    with open(mp3, "wb") as f:
        async for ch in c.stream():
            if ch["type"] == "audio":
                f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                words.append((ch["text"], ch["offset"] / 1e7, (ch["offset"] + ch["duration"]) / 1e7))
    return words


def edge_ok():
    try:
        tmp = tempfile.mktemp(suffix=".mp3")
        asyncio.run(asyncio.wait_for(_edge("Hola.", EDGE_VOICES["narrator"], "+0%", "+0Hz", tmp), 15))
        return os.path.getsize(tmp) > 1000
    except Exception:
        return False


def decode(mp3):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", mp3, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def trim(x, thr=0.008):
    idx = np.where(np.abs(x) > thr)[0]
    if len(idx) == 0:
        return x, 0.0
    a = max(0, idx[0] - int(0.015 * SR))
    b = min(len(x), idx[-1] + int(0.05 * SR))
    return x[a:b], a / SR


def est_words(text, dur):
    words = text.split()
    ws = []
    for w in words:
        core = re.sub(r"[^\wáéíóúüñÁÉÍÓÚÜÑ]", "", w)
        ws.append(max(len(core), 2) + 1.5 + (2.5 if re.search(r"[,;:]$", w) else 0))
    tot, acc, out = sum(ws), 0.0, []
    for w, k in zip(words, ws):
        d = dur * k / tot
        out.append((w, acc, acc + d))
        acc += d
    return out


def align_display(text, bounds):
    """edge-tts boundaries drop punctuation; map them back onto the display words of `text`."""
    disp = text.split()
    out, j = [], 0
    for w in disp:
        core = re.sub(r"[^\wáéíóúüñÁÉÍÓÚÜÑ]", "", w).lower()
        if j < len(bounds):
            s, e = bounds[j][1], bounds[j][2]
            # a display word may cover several boundary tokens (rare) or none (pure punctuation)
            if core:
                j += 1
            out.append((w, s, e))
        else:
            last = out[-1][2] if out else 0
            out.append((w, last, last + 0.2))
    return out


VOICE_REF = os.environ.get("VOICE_REF", "/home/claude/voice/ref.wav")
VC_PY = os.environ.get("VC_PY", "/home/claude/vc/bin/python")
# narrator: calm, steady tone like the reference videos (owner request 10 Dec): low exaggeration, low temperature
CLONE_STYLE = {"narrator": (0.25, 0.5, 0.5), "male2": (0.8, 0.35, 0.6), "female": (0.25, 0.5, 0.5), "female2": (0.25, 0.5, 0.5)}


def map_words(text, ws, dur):
    """Give each display word of `text` a time from whisper words `ws` ([w, s, e])."""
    disp = text.split()
    if not ws:
        return est_words(text, dur)
    if len(ws) == len(disp):
        return [(d, w[1], w[2]) for d, w in zip(disp, ws)]
    out = []
    for i, d in enumerate(disp):
        f = i * (len(ws) - 1) / max(len(disp) - 1, 1)
        a, b = int(math.floor(f)), min(int(math.floor(f)) + 1, len(ws) - 1)
        k = f - a
        s = ws[a][1] * (1 - k) + ws[b][1] * k
        e = ws[a][2] * (1 - k) + ws[b][2] * k
        out.append((d, s, e))
    return out


def clone_all(story, out_dir):
    beats = []
    for b in story["beats"]:
        ex, cfg, temp = CLONE_STYLE.get(b.get("voice", "narrator"), (0.25, 0.5, 0.5))
        d = {"text": b["text"], "ex": b.get("ex", ex), "cfg": b.get("cfg", cfg), "temp": b.get("temp", temp)}
        if "seed" in b:
            d["seed"] = b["seed"]
        beats.append(d)
    work = os.path.join(out_dir, "_clone")
    os.makedirs(work, exist_ok=True)
    bj = os.path.join(work, "beats.json")
    old = json.load(open(bj)) if os.path.exists(bj) else None
    if old != beats:  # text changed: regenerate the beats that differ
        for i, b in enumerate(beats):
            if not old or i >= len(old) or old[i] != b:
                p = os.path.join(work, f"beat_{i:03d}.wav")
                if os.path.exists(p):
                    os.remove(p)
        if os.path.exists(os.path.join(work, "clone_words.json")):
            os.remove(os.path.join(work, "clone_words.json"))
    json.dump(beats, open(bj, "w"), ensure_ascii=False)
    if not os.path.exists(os.path.join(work, "clone_words.json")):
        subprocess.run([VC_PY, os.path.join(os.path.dirname(os.path.abspath(__file__)), "clone_beats.py"), bj, VOICE_REF, work], check=True)
    return work, json.load(open(os.path.join(work, "clone_words.json")))


def main(story_path, out_dir, engine="auto"):
    story = json.load(open(story_path))
    if engine == "auto":
        engine = "clone" if (os.path.exists(VOICE_REF) and os.path.exists(VC_PY)) else ("edge" if edge_ok() else "kokoro")
    print("voice engine:", engine)
    if engine == "kokoro":
        from kokoro_onnx import Kokoro
        k = Kokoro("/home/claude/tts/kokoro-v1.0.onnx", "/home/claude/tts/voices.bin")
    if engine == "clone":
        work, cw = clone_all(story, out_dir)
    audio, t = [], 0.0
    tl = {"beats": [], "words": [], "engine": engine}
    for bi, beat in enumerate(story["beats"]):
        role = beat.get("voice", "narrator")
        text = beat["text"]
        if engine == "clone":
            x = decode(os.path.join(work, f"beat_{bi:03d}.wav"))
            x, off = trim(x)
            ws = [[w, max(0.0, s - off), max(0.0, e - off)] for w, s, e in cw[bi]["words"]]
            if ws:  # cut breaths / hiss after the last spoken word: follow the energy, not just whisper's time
                end = min(len(x), int((ws[-1][2] + 0.35) * SR))
                env = np.sqrt(np.convolve(x ** 2, np.ones(480) / 480, mode="same"))
                body = np.percentile(env[:end], 90) + 1e-9
                k = int((ws[-1][2] + 0.12) * SR)
                while k < end and env[k] > body * 0.02:
                    k += 120
                x = x[:min(end, k + int(0.04 * SR))]
                fade = min(len(x), int(0.06 * SR))
                x[-fade:] *= np.linspace(1, 0, fade)
            words = map_words(text, ws, len(x) / SR)
        elif engine == "edge":
            rate, pitch = EDGE_STYLE.get(role, ("+0%", "+0Hz"))
            mp3 = os.path.join(out_dir, f"_b{bi}.mp3")
            bounds = asyncio.run(_edge(text, EDGE_VOICES.get(role, EDGE_VOICES["narrator"]), beat.get("rate", rate), pitch, mp3))
            x = decode(mp3)
            os.remove(mp3)
            x, off = trim(x)
            words = [(w, max(0, s - off), max(0, e - off)) for w, s, e in align_display(text, bounds)]
        else:
            x, _ = k.create(text, voice=KOKORO_VOICES.get(role, "em_alex"), speed=beat.get("speed", 0.97), lang="es")
            x, _ = trim(x)
            words = est_words(text, len(x) / SR)
        dur = len(x) / SR
        for w, s, e in words:
            tl["words"].append({"w": w, "s": round(t + s, 3), "e": round(t + min(e, dur), 3), "beat": bi, "voice": role})
        pause = beat.get("pause", GAP)
        tl["beats"].append({"i": bi, "s": round(t, 3), "speech_end": round(t + dur, 3), "e": round(t + dur + pause, 3)})
        audio += [x.astype(np.float32), np.zeros(int(pause * SR), np.float32)]
        t += dur + pause
    full = np.concatenate(audio)
    full = full / (np.abs(full).max() + 1e-9) * 0.9
    raw = os.path.join(out_dir, "_narr_raw.wav")
    sf.write(raw, full, SR)
    # voice polish: close, bright, upfront voice (restores the treble the phone recording lost), steady level
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", raw, "-af",
                    "highpass=f=90,afftdn=nr=5:nf=-45,equalizer=f=280:t=q:w=1:g=-3,equalizer=f=2800:t=q:w=1.2:g=5,treble=g=7:f=4500,aexciter=amount=3:drive=7.5:blend=0:freq=2500:ceil=11000,deesser=i=0.3,acompressor=threshold=-24dB:ratio=4:attack=5:release=120:makeup=4,alimiter=limit=0.95",
                    "-ar", str(SR), os.path.join(out_dir, "narration.wav")], check=True)
    os.remove(raw)
    tl["duration"] = round(len(full) / SR, 3)
    json.dump(tl, open(os.path.join(out_dir, "timeline.json"), "w"), ensure_ascii=False, indent=1)
    print("duration", tl["duration"], "s;", len(story["beats"]), "beats;", len(tl["words"]), "words")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "auto")
