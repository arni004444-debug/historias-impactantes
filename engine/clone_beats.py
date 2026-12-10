"""Run inside the voice-clone venv: generate every beat with the cloned voice + word timestamps.

usage: vc/bin/python clone_beats.py beats.json REF.wav OUT_DIR
beats.json: [{"text": "...", "ex": 0.75, "cfg": 0.35}, ...]
writes OUT_DIR/beat_XXX.wav and OUT_DIR/clone_words.json ([[ [word, start, end], ...], ...] per beat)
"""
import json, os, sys, time
import numpy as np
import soundfile as sf
import torch

torch.set_num_threads(max(1, os.cpu_count() or 2))
from chatterbox.mtl_tts import ChatterboxMultilingualTTS  # noqa: E402

beats, ref, out = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3]
t0 = time.time()
m = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
for i, b in enumerate(beats):
    p = os.path.join(out, f"beat_{i:03d}.wav")
    if os.path.exists(p):
        continue
    torch.manual_seed(b.get("seed", 1234 + i))
    wav = m.generate(b["text"], language_id="es", audio_prompt_path=ref,
                     exaggeration=b.get("ex", 0.75), cfg_weight=b.get("cfg", 0.35), temperature=b.get("temp", 0.7))
    sf.write(p, wav.squeeze(0).cpu().numpy(), m.sr)
    print(f"beat {i+1}/{len(beats)} {time.time()-t0:.0f}s", flush=True)
del m

# word timestamps with whisper (also a quality check: we keep the transcript)
import librosa  # noqa: E402
from faster_whisper import WhisperModel  # noqa: E402
wm = WhisperModel("small", device="cpu", compute_type="int8")
res = []
for i, b in enumerate(beats):
    x, sr = sf.read(os.path.join(out, f"beat_{i:03d}.wav"))
    x16 = librosa.resample(x.astype(np.float32), orig_sr=sr, target_sr=16000)
    segs, _ = wm.transcribe(x16, language="es", word_timestamps=True, initial_prompt=b["text"])
    ws = [[w.word.strip(), float(w.start), float(w.end)] for s in segs for w in (s.words or [])]
    res.append({"words": ws, "transcript": " ".join(w[0] for w in ws)})
json.dump(res, open(os.path.join(out, "clone_words.json"), "w"), ensure_ascii=False)
print("done", round(time.time() - t0), "s")
