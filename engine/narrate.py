"""Narration: story.json -> narration.wav + timeline.json (scene and word timings).

Each scene has either "text" (read by the narrator, story["voice"]) or
"lines": [{"voice": "ef_dora", "text": "..."}, ...] for character voices.
Spanish voices available: em_alex (male narrator), em_santa (male), ef_dora (female).
"""
import json, re, sys
import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro

MODEL_DIR = "/home/claude/tts"
SENT_GAP = 0.26
SCENE_GAP = 0.42


def split_sentences(text):
    return [p for p in re.split(r"(?<=[\.\?\!…:])\s+", text.strip()) if p]


def trim(samples, sr, thr=0.01):
    idx = np.where(np.abs(samples) > thr)[0]
    if len(idx) == 0:
        return samples
    return samples[max(0, idx[0] - int(0.02 * sr)):min(len(samples), idx[-1] + int(0.06 * sr))]


def word_weights(words):
    out = []
    for x in words:
        core = re.sub(r"[^\wáéíóúüñÁÉÍÓÚÜÑ]", "", x)
        w = max(len(core), 2) + 1.5
        if re.search(r"[,;:]$", x):
            w += 2.5
        out.append(w)
    return out


def scene_lines(story, scene):
    if "lines" in scene:
        return [(l.get("voice", story["voice"]), l["text"], l.get("speed", story["speed"])) for l in scene["lines"]]
    return [(story["voice"], scene["text"], story["speed"])]


def main(story_path, out_dir):
    story = json.load(open(story_path))
    k = Kokoro(f"{MODEL_DIR}/kokoro-v1.0.onnx", f"{MODEL_DIR}/voices.bin")
    sr = 24000
    audio, t = [], 0.0
    tl = {"scenes": [], "words": []}
    for si, scene in enumerate(story["scenes"]):
        s_start = t
        for voice, text, speed in scene_lines(story, scene):
            for sent in split_sentences(text):
                samples, sr = k.create(sent, voice=voice, speed=speed, lang="es")
                samples = trim(samples, sr)
                dur = len(samples) / sr
                words = sent.split()
                ws = word_weights(words)
                tot, acc = sum(ws), t
                for word, wgt in zip(words, ws):
                    d = dur * wgt / tot
                    tl["words"].append({"w": word, "s": round(acc, 3), "e": round(acc + d, 3), "scene": si, "voice": voice})
                    acc += d
                audio += [samples, np.zeros(int(SENT_GAP * sr), np.float32)]
                t += dur + SENT_GAP
        audio.append(np.zeros(int(SCENE_GAP * sr), np.float32))
        t += SCENE_GAP
        tl["scenes"].append({"i": si, "s": round(s_start, 3), "e": round(t, 3)})
    full = np.concatenate(audio)
    sf.write(f"{out_dir}/narration.wav", full, sr)
    tl["duration"] = round(len(full) / sr, 3)
    json.dump(tl, open(f"{out_dir}/timeline.json", "w"), ensure_ascii=False, indent=1)
    print("duration", tl["duration"], "s;", len(tl["words"]), "words")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
