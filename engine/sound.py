"""Procedural sound design: dark music bed, whooshes on cuts, impacts, risers, heartbeat, notification ping."""
import numpy as np

SR = 48000
rng = np.random.default_rng(3)


def _env(n, a, r):
    e = np.ones(n)
    na, nr = int(a * SR), int(r * SR)
    if na:
        e[:na] = np.linspace(0, 1, na)
    if nr:
        e[-nr:] *= np.linspace(1, 0, nr)
    return e


def lowpass(x, alpha):
    # one-pole lowpass, vectorised via cumulative trick is unstable -> simple loop in blocks with numpy
    y = np.empty_like(x)
    acc = 0.0
    for i in range(0, len(x), 4096):
        blk = x[i:i + 4096]
        out = np.empty_like(blk)
        for j, v in enumerate(blk):
            acc += alpha * (v - acc)
            out[j] = acc
        y[i:i + 4096] = out
    return y


def noise(n):
    return rng.normal(0, 1, n)


def pink(n):
    w = np.fft.rfft(noise(n))
    f = np.arange(len(w)) + 1
    w = w / np.sqrt(f)
    x = np.fft.irfft(w, n)
    return x / (np.abs(x).max() + 1e-9)


def band(x, lo, hi):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X[(f < lo) | (f > hi)] = 0
    return np.fft.irfft(X, len(x))


def whoosh(d=0.7):
    n = int(d * SR)
    t = np.arange(n) / SR
    x = pink(n)
    # sweep: amplitude bell + spectral tilt via mixing bands
    bell = np.sin(np.pi * np.clip(t / d, 0, 1)) ** 2
    hi = band(x, 1500, 7000)
    lo = band(x, 150, 1500)
    mix = lo * (1 - t / d) + hi * (t / d)
    return 0.55 * mix / (np.abs(mix).max() + 1e-9) * bell


def impact(d=2.2):
    n = int(d * SR)
    t = np.arange(n) / SR
    sub = np.sin(2 * np.pi * (55 * np.exp(-t * 1.5) + 30) * t) * np.exp(-t * 2.2)
    crack = band(noise(n), 200, 4000) * np.exp(-t * 25)
    tail = band(pink(n), 60, 900) * np.exp(-t * 1.8) * 0.5
    x = sub + 0.4 * crack / (np.abs(crack).max() + 1e-9) + tail
    return 0.9 * x / (np.abs(x).max() + 1e-9)


def thump():
    n = int(0.45 * SR)
    t = np.arange(n) / SR
    x = np.sin(2 * np.pi * (90 - 50 * t) * t) * np.exp(-t * 11) + 0.25 * band(noise(n), 100, 1500) * np.exp(-t * 35)
    return 0.95 * x / np.abs(x).max()


def riser(d=2.5):
    n = int(d * SR)
    t = np.arange(n) / SR
    f = 120 + 900 * (t / d) ** 2
    ph = 2 * np.pi * np.cumsum(f) / SR
    tone = np.sin(ph) + 0.5 * np.sin(2.01 * ph)
    hiss = band(noise(n), 2000, 9000)
    x = (0.5 * tone + 0.3 * hiss / (np.abs(hiss).max() + 1e-9)) * (t / d) ** 2.2
    return 0.6 * x


def heartbeat(beats=3, bpm=70):
    per = 60 / bpm
    n = int(per * beats * SR)
    out = np.zeros(n)
    b = thump() * 0.8
    for i in range(beats):
        for off in (0.0, 0.28):
            s = int((i * per + off) * SR)
            e = min(n, s + len(b))
            out[s:e] += b[:e - s] * (1.0 if off == 0 else 0.7)
    return out


def ping():
    n = int(0.5 * SR)
    t = np.arange(n) / SR
    x = (np.sin(2 * np.pi * 1318 * t) + 0.6 * np.sin(2 * np.pi * 1760 * t)) * np.exp(-t * 9)
    x[int(0.12 * SR):] += (np.sin(2 * np.pi * 1760 * t[:n - int(0.12 * SR)]) * np.exp(-t[:n - int(0.12 * SR)] * 9)) * 0.7
    return 0.35 * x


def thunder():
    n = int(3.2 * SR)
    t = np.arange(n) / SR
    x = band(noise(n), 25, 400)
    env = np.exp(-t * 1.3) * (0.4 + 0.6 * np.abs(np.sin(t * 7 + np.sin(t * 3) * 2)))
    crack = band(noise(n), 800, 5000) * np.exp(-t * 18)
    y = x / (np.abs(x).max() + 1e-9) * env + 0.25 * crack / (np.abs(crack).max() + 1e-9)
    return 0.9 * y / np.abs(y).max()


def footsteps(steps=6, gap=0.42):
    n = int((steps * gap + 0.4) * SR)
    out = np.zeros(n)
    for k in range(steps):
        L = int(0.18 * SR)
        tt = np.arange(L) / SR
        st = band(noise(L), 150 + 40 * (k % 2), 2500) * np.exp(-tt * 38) + 0.6 * np.sin(2 * np.pi * 85 * tt) * np.exp(-tt * 30)
        s0 = int(k * gap * SR)
        out[s0:s0 + L] += st / (np.abs(st).max() + 1e-9) * (0.8 + 0.2 * (k % 2))
    return 0.6 * out


def gate_rattle():
    n = int(1.4 * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for k, at in enumerate((0.0, 0.18, 0.31, 0.55)):
        s0 = int(at * SR)
        L = n - s0
        tt = t[:L]
        ring = sum(np.sin(2 * np.pi * f * tt) for f in (523 + 40 * k, 1187, 2290)) * np.exp(-tt * 9)
        hit = band(noise(L), 1500, 8000) * np.exp(-tt * 60)
        out[s0:] += 0.5 * ring / 3 + 0.4 * hit / (np.abs(hit).max() + 1e-9)
    return 0.55 * out / np.abs(out).max()


def creak():
    n = int(1.3 * SR)
    t = np.arange(n) / SR
    f = 180 + 70 * np.sin(t * 2.3) + 40 * t
    ph = 2 * np.pi * np.cumsum(f) / SR
    saw = 2 * (ph / (2 * np.pi) % 1) - 1
    grit = (np.random.default_rng(4).random(n) < 0.08) * 1.0
    y = band(saw * (0.6 + 0.4 * grit), 200, 2500) * np.sin(np.pi * t / t[-1])
    return 0.35 * y / (np.abs(y).max() + 1e-9)


def crackle(d=2.5):
    n = int(d * SR)
    t = np.arange(n) / SR
    rng2 = np.random.default_rng(9)
    clicks = (rng2.random(n) < 0.004) * rng2.uniform(0.3, 1, n)
    y = band(clicks + 0.15 * noise(n) * 0.1, 900, 9000) + 0.35 * band(noise(n), 300, 3000)
    y *= np.minimum(1, t / 0.1) * np.exp(-t * 0.6)
    return 0.45 * y / (np.abs(y).max() + 1e-9)


def splash():
    n = int(1.2 * SR)
    t = np.arange(n) / SR
    y = band(noise(n), 300, 6000) * np.exp(-t * 4) * np.minimum(1, t / 0.03)
    return 0.5 * y / (np.abs(y).max() + 1e-9)


def gust():
    n = int(2.6 * SR)
    t = np.arange(n) / SR
    y = band(pink(n), 150, 1500) * np.sin(np.pi * t / t[-1]) ** 2
    return 0.5 * y / (np.abs(y).max() + 1e-9)


def music_bed(dur, mood="dark"):
    """Slow minor pad + sparse piano motif + low pulse."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    # chord progression Am - F - Dm - E (8 s each)
    chords = [[110.0, 130.81, 164.81], [87.31, 110.0, 130.81], [73.42, 87.31, 110.0], [82.41, 103.83, 123.47]]
    pad = np.zeros(n)
    seg = 8.0
    for i in range(int(dur / seg) + 1):
        ch = chords[i % 4]
        s, e = int(i * seg * SR), min(n, int((i + 1) * seg * SR) + int(1.5 * SR))
        if s >= n:
            break
        tt = np.arange(e - s) / SR
        env = np.minimum(1, tt / 2.0) * np.clip((e - s) / SR - tt, 0, 1.5) / 1.5
        v = sum(np.sin(2 * np.pi * f * tt) + 0.5 * np.sin(2 * np.pi * f * 1.003 * tt) + 0.25 * np.sin(2 * np.pi * f * 2.0 * tt) for f in ch)
        pad[s:e] += v * env
    pad /= np.abs(pad).max() + 1e-9
    # piano motif (A minor), notes every 2 s with decay
    notes = [440.0, 523.25, 659.25, 587.33, 523.25, 493.88, 440.0, 329.63]
    pno = np.zeros(n)
    for k, start in enumerate(np.arange(1.0, dur, 2.0)):
        f = notes[k % len(notes)]
        s = int(start * SR)
        L = min(n - s, int(2.5 * SR))
        tt = np.arange(L) / SR
        v = (np.sin(2 * np.pi * f * tt) + 0.4 * np.sin(2 * np.pi * 2 * f * tt) + 0.15 * np.sin(2 * np.pi * 3 * f * tt)) * np.exp(-tt * 2.2)
        pno[s:s + L] += v
    pno /= np.abs(pno).max() + 1e-9
    # simple reverb: a few delayed copies
    rev = pno.copy()
    for d, g in ((0.11, 0.4), (0.23, 0.3), (0.37, 0.22), (0.53, 0.15)):
        k = int(d * SR)
        rev[k:] += pno[:-k] * g
    pulse = np.sin(2 * np.pi * 41 * t) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.5 * t)) ** 4
    mix = 0.30 * pad + 0.14 * rev + 0.20 * pulse
    fade = np.clip(np.minimum(t / 1.5, (dur - t) / 2.0), 0, 1)
    return mix * fade


def wind(dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = band(pink(n), 80, 1200)
    x /= np.abs(x).max() + 1e-9
    gust = 0.45 + 0.55 * (0.5 + 0.5 * np.sin(2 * np.pi * 0.08 * t + 1.1)) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.031 * t))
    return x * gust


def waves(dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = band(pink(n), 100, 3000)
    x /= np.abs(x).max() + 1e-9
    sw = (0.5 + 0.5 * np.sin(2 * np.pi * t / 7.0)) ** 2
    return x * (0.25 + 0.75 * sw)



# ------------------------------------------------------------------ real recorded sounds (CC0, SFXMint via Hugging Face)
import os as _os
import soundfile as _sf
_SFX_DIR = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "sfx")
_cache = {}


def sample(name, start=0.0, dur=None, gain=0.5, fade=0.04):
    key = (name, start, dur)
    if key not in _cache:
        x, sr = _sf.read(_os.path.join(_SFX_DIR, name + ".wav"))
        x = x.astype(np.float64)
        s0 = int(start * SR)
        x = x[s0:] if dur is None else x[s0:s0 + int(dur * SR)]
        x = x / (np.abs(x).max() + 1e-9)
        f = int(fade * SR)
        if f and len(x) > 2 * f:
            x[:f] *= np.linspace(0, 1, f)
            x[-f:] *= np.linspace(1, 0, f)
        _cache[key] = x
    return gain * _cache[key]


def loop(name, dur, gain, xf=1.0, seed=0):
    x = sample(name, gain=1.0, fade=0)
    n = int(dur * SR)
    out = np.zeros(n + len(x))
    k = int(xf * SR)
    step = max(1, len(x) - k)
    ramp_in, ramp_out = np.linspace(0, 1, k), np.linspace(1, 0, k)
    pos = 0
    rng = np.random.default_rng(seed)
    while pos < n:
        seg = np.roll(x, int(rng.integers(0, len(x)))) if pos else x.copy()
        seg[:k] *= ramp_in
        seg[-k:] *= ramp_out
        out[pos:pos + len(seg)] += seg
        pos += step
    return gain * out[:n]


def mix(*parts):
    n = max(len(p) for p in parts)
    out = np.zeros(n)
    for p in parts:
        out[:len(p)] += p
    return out


REAL = {
    "creak": lambda: sample("door-creak-01", gain=0.45),
    "door": lambda: sample("door-open-01", gain=0.5),
    "knock": lambda: sample("door-knock-01", gain=0.7),
    "gate": lambda: sample("iron-gate-01", gain=0.5),
    "thump": lambda: sample("impact-slam-35", gain=0.55),
    "bang": lambda: mix(sample("impact-slam-35", gain=0.6), 0.5 * sample("glass-crack-41", dur=0.8, gain=0.35)),
    "glass": lambda: sample("glass-crack-41", gain=0.45),
    "impact": lambda: sample("reveal-impact-01", gain=0.6),
    "boom": lambda: sample("cinematic-boom-01", gain=0.55),
    "thunder": lambda: sample("cinematic-boom-01", gain=0.55),
    "heartbeat": lambda: sample("horror-heartbeat-34", start=0.0, dur=3.6, gain=0.6, fade=0.3),
    "footsteps": lambda: sample("footsteps-stone-01", gain=0.45),
    "stairs": lambda: sample("boot-step-on-metal-plate-01", gain=0.45),
    "riser": lambda: sample("transition-riser-01", gain=0.4),
    "splash": lambda: sample("flood-water-rush-01", start=1.0, dur=2.5, gain=0.4, fade=0.4),
    "gust": lambda: sample("blizzard-wind-01", gain=0.35, fade=0.6),
    "crackle": lambda: sample("sparkler-01", gain=0.4),
    "match": lambda: sample("match-strike-01", gain=0.5),
    "paper": lambda: sample("paper-fabric-card-flip-06", gain=0.5),
    "rock": lambda: sample("rock-crumbling-01", gain=0.5),
}


def mixdown(dur, events, ambience=("wind",), music=True):
    """events: list of (time, kind). Returns float32 stereo-less mono at SR."""
    n = int(dur * SR)
    out = np.zeros(n)
    if music:
        out += 0.22 * music_bed(dur)
    for a in ambience:
        if a == "wind":
            out += loop("blizzard-wind-01", dur, 0.05, xf=1.5, seed=1)
        elif a == "waves":
            out += loop("owner-continuous-20260922-ocean-arriving-ships-composite", dur, 0.06, xf=2.0, seed=2)
    fx = {"whoosh": lambda: 0.35 * whoosh(), "impact": impact, "thump": thump, "riser": riser,
          "heartbeat": heartbeat, "ping": ping, "thunder": thunder, "footsteps": footsteps, "gate": gate_rattle,
          "creak": creak, "crackle": crackle, "splash": splash, "gust": gust}
    fx.update(REAL)
    for at, kind in events:
        if kind not in fx:
            continue
        x = fx[kind]()
        s = int(max(at, 0) * SR)
        e = min(n, s + len(x))
        if s < n:
            out[s:e] += x[:e - s]
    return out.astype(np.float32)
