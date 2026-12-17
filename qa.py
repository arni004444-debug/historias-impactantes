import sys, json, os, glob, re, difflib
from faster_whisper import WhisperModel
m = WhisperModel("small", device="cpu", compute_type="int8")
norm = lambda s: re.sub(r"[^a-záéíóúñü ]", "", s.lower())
for d in sys.argv[1:]:
    s = json.load(open(f"{d}/story.json"))
    for i, b in enumerate(s["beats"]):
        f = glob.glob(f"{d}/_clone/beat_{i:03d}.wav")
        if not f: print(d, i, "NOFILE"); continue
        import subprocess, numpy as np
        a=np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",f[0],"-ac","1","-ar","16000","-f","f32le","-"],capture_output=True).stdout,np.float32)
        segs, _ = m.transcribe(a, language="es", beam_size=3)
        tx = " ".join(x.text for x in segs).strip()
        r = difflib.SequenceMatcher(None, norm(b["text"]).split(), norm(tx).split()).ratio()
        flag = "  <<<" if r < 0.85 else ""
        print(f"{d} {i:2d} {r:.2f}{flag} | {tx}" if flag else f"{d} {i:2d} {r:.2f}")
    print(d, "dur", json.load(open(f"{d}/timeline.json")).get("total", "?") if os.path.exists(f"{d}/timeline.json") else "")
