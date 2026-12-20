"""Render a vertical (1080x1920) interactive story video in the channel style (engine v3).

usage: render.py STORY_DIR OUT.mp4 [--vote TEXT] [--stills 1,20,...] [--fast]
Needs story.json + timeline.json + narration.wav (from narrate.py) in STORY_DIR.

story.json (v3):
  title, subtitle, part, final, cover_image, particles (snow|rain|none), ambience [wind, waves], music (bool)
  option_a / option_b: {label, image, crop}
  beats: list, each one sentence or phrase of narration, shown as its own shot unless "hold": true
    text, voice (narrator|male2|female|female2), pause (s after the beat)
    img, crop [x0,y0,x1,y1] (fractions), move (dolly_in|dolly_out|push_focus|truck_left|truck_right|
         crane_up|crane_down|orbit_left|orbit_right), strength (default 1)
    hold: true -> no cut; keeps the previous shot running
    end: true  -> decision screen (blurred last shot + A/B cards); "cards": "A" or "AB"
    fx: list of {type: circle|flash|redflash|lightning|shake|title|phone, word: "...", ...}
        circle: x, y, r (screen fractions) drawn on in red at the word
        title: text (spaced serif lower-third, e.g. place and year), dur
        phone: {"contact":"Mamá","lock":true,"time":"21:47","date":"...","messages":[{"text":..,"me":false,"word":".."}],
                "underline_word": ".."}
    sfx: list of {type: impact|thump|riser|heartbeat|ping|whoosh, word: "...", offset: s}
    flicker: true (warm lights flicker), fog: true
No watermark is ever drawn.
"""
import argparse, json, math, os, re, subprocess, sys
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

sys.path.insert(0, os.path.dirname(__file__))
from camera3d import Shot, prepare, ease  # noqa: E402
from depth import cached as depth_cached  # noqa: E402
from toon import toon  # noqa: E402
import layers as L  # noqa: E402
import sound  # noqa: E402

W, H, FPS = 1080, 1920, 30
FD = os.path.join(os.path.dirname(__file__), "fonts")
F_BOLD = os.path.join(FD, "Poppins-Bold.ttf")
F_SEMI = os.path.join(FD, "Poppins-SemiBold.ttf")
F_SERIF = os.path.join(FD, "PlayfairDisplay-VF.ttf")
F_CINZEL = os.path.join(FD, "Cinzel-VF.ttf")
END_HOLD = 3.5
RED = (225, 45, 45)
rng = np.random.default_rng(11)


def font(path, size, wght=None):
    f = ImageFont.truetype(path, size)
    if wght is not None:
        try:
            f.set_variation_by_axes([wght])
        except Exception:
            pass
    return f


def to_bgra(im):
    a = np.array(im)
    return cv2.cvtColor(a[:, :, :3], cv2.COLOR_RGB2BGR), a[:, :, 3]


def blit(frame, bgr, alpha, x, y, opacity=1.0):
    h, w = alpha.shape
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + w), min(H, y + h)
    if x1 <= x0 or y1 <= y0 or opacity <= 0:
        return
    sb = bgr[y0 - y:y1 - y, x0 - x:x1 - x].astype(np.float32)
    sa = (alpha[y0 - y:y1 - y, x0 - x:x1 - x].astype(np.float32) * (opacity / 255.0))[:, :, None]
    roi = frame[y0:y1, x0:x1].astype(np.float32)
    frame[y0:y1, x0:x1] = (roi * (1 - sa) + sb * sa).astype(np.uint8)


def text_img(txt, fnt, fill=(255, 255, 255, 255), pad=24, tracking=0):
    ws = [fnt.getlength(c) for c in txt]
    tw = sum(ws) + tracking * (len(txt) - 1)
    asc, desc = fnt.getmetrics()
    im = Image.new("RGBA", (int(tw) + pad * 2, asc + desc + pad * 2), (0, 0, 0, 0))

    def draw(d, off, col):
        x = pad + off[0]
        for c, cw in zip(txt, ws):
            d.text((x, pad + off[1]), c, font=fnt, fill=col)
            x += cw + tracking
    s = Image.new("RGBA", im.size, (0, 0, 0, 0))
    draw(ImageDraw.Draw(s), (2, 3), (0, 0, 0, 230))
    im = Image.alpha_composite(im, s.filter(ImageFilter.GaussianBlur(6)))
    draw(ImageDraw.Draw(im), (0, 0), fill)
    return im


def wrap(txt, fnt, maxw):
    lines, cur = [], ""
    for w in txt.split():
        t = (cur + " " + w).strip()
        if fnt.getlength(t) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    return lines + ([cur] if cur else [])


def chunk_words(words, max_words=5, max_chars=24):
    chunks, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        text = " ".join(words[j]["w"] for j in cur)
        brk = i + 1 < len(words) and words[i + 1]["beat"] != w["beat"]
        if len(cur) >= max_words or len(text) >= max_chars or re.search(r"[\.\?\!…,;:»]$", w["w"]) or brk:
            chunks.append(cur)
            cur = []
    return chunks + ([cur] if cur else [])


class Captions:
    """Reference style: the whole phrase is visible in grey, only the word being spoken is bright and bold."""

    def __init__(self, words):
        self.words, self.cache = words, {}
        self.f_on, self.f_off = font(F_BOLD, 66), font(F_SEMI, 66)

    def render(self, idxs, active):
        key = (tuple(idxs), active)
        if key in self.cache:
            return self.cache[key]
        space = self.f_on.getlength(" ")
        lines, cur, cw = [], [], 0
        for k in idxs:
            t = self.words[k]["w"]
            f = self.f_on if k == active else self.f_off
            tw = f.getlength(t)
            if cur and cw + space + tw > 900:
                lines.append(cur)
                cur, cw = [], 0
            cw += (space if cur else 0) + tw
            cur.append((k, t, f, tw))
        lines.append(cur)
        lh, CW = 90, 1000
        im = Image.new("RGBA", (CW, lh * len(lines) + 40), (0, 0, 0, 0))
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        d, ds = ImageDraw.Draw(im), ImageDraw.Draw(sh)
        for li, line in enumerate(lines):
            x = (CW - (sum(t[3] for t in line) + space * (len(line) - 1))) / 2
            y = 12 + li * lh
            for k, t, f, tw in line:
                col = (255, 255, 255, 255) if k == active else (215, 215, 220, 165)
                ds.text((x + 2, y + 4), t, font=f, fill=(0, 0, 0, 235))
                d.text((x, y), t, font=f, fill=col)
                x += tw + space
        out = Image.alpha_composite(sh.filter(ImageFilter.GaussianBlur(7)), im)
        self.cache[key] = to_bgra(out)
        return self.cache[key]


def pil_cover(path, size, crop=None):
    im = Image.open(path).convert("RGB")
    if crop:
        x0, y0, x1, y1 = crop
        im = im.crop((int(x0 * im.width), int(y0 * im.height), int(x1 * im.width), int(y1 * im.height)))
    s = max(size[0] / im.width, size[1] / im.height)
    im = im.resize((math.ceil(im.width * s), math.ceil(im.height * s)), Image.LANCZOS)
    x0, y0 = (im.width - size[0]) // 2, (im.height - size[1]) // 2
    return im.crop((x0, y0, x0 + size[0], y0 + size[1]))


def option_card(letter, label, img_path, crop=None):
    cw, ch = 960, 300
    card = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle((0, 0, cw - 1, ch - 1), radius=18, fill=(12, 12, 15, 238), outline=(90, 90, 96, 255), width=2)
    pic = pil_cover(img_path, (330, 270), crop).convert("RGBA")
    m = Image.new("L", pic.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, pic.width - 1, pic.height - 1), radius=12, fill=255)
    pic.putalpha(m)
    card.alpha_composite(pic, (15, 15))
    x0 = 380
    d.text((x0, 4), letter, font=font(F_SERIF, 112, 500), fill=(255, 255, 255, 255))
    d.rectangle((x0, 142, cw - 40, 145), fill=RED + (255,))
    tf = font(F_BOLD, 46)
    for i, ln in enumerate(wrap(label, tf, cw - x0 - 40)[:2]):
        d.text((x0, 162 + i * 58), ln, font=tf, fill=(255, 255, 255, 255))
    return to_bgra(card)


class Phone:
    PW, PH = 700, 1240

    def __init__(self, spec):
        self.spec, self.cache = spec, {}

    def render(self, n, underline=0.0):
        key = (n, round(min(underline, 1), 2))
        if key in self.cache:
            return self.cache[key]
        PW, PH = self.PW, self.PH
        im = Image.new("RGBA", (PW + 120, PH + 60), (0, 0, 0, 0))
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle((60, 40, 60 + PW, 40 + PH), radius=80, fill=(0, 0, 0, 210))
        im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(20)))
        d = ImageDraw.Draw(im)
        ox, oy = 60, 20
        d.rounded_rectangle((ox, oy, ox + PW, oy + PH), radius=78, fill=(30, 30, 34, 255), outline=(78, 78, 84, 255), width=6)
        d.rounded_rectangle((ox + 16, oy + 16, ox + PW - 16, oy + PH - 16), radius=66, fill=(12, 12, 14, 255))
        d.rounded_rectangle((ox + PW / 2 - 90, oy + 36, ox + PW / 2 + 90, oy + 84), radius=24, fill=(0, 0, 0, 255))
        msgs = self.spec.get("messages", [])
        contact = self.spec.get("contact", "?")
        if self.spec.get("lock"):
            tf = font(F_SEMI, 34)
            date = self.spec.get("date", "")
            d.text((ox + PW / 2 - tf.getlength(date) / 2, oy + 150), date, font=tf, fill=(235, 235, 235, 255))
            bf = font(F_BOLD, 150)
            tm = self.spec.get("time", "21:47")
            d.text((ox + PW / 2 - bf.getlength(tm) / 2, oy + 190), tm, font=bf, fill=(240, 240, 240, 255))
            if n:
                m = msgs[min(n, len(msgs)) - 1]
                mf = font(F_BOLD, 46)
                lines = wrap(m["text"], mf, PW - 140)[:3]
                bh = 130 + 58 * len(lines)
                y0 = oy + 440
                d.rounded_rectangle((ox + 40, y0, ox + PW - 40, y0 + bh), radius=30, fill=(240, 238, 234, 255))
                d.rounded_rectangle((ox + 70, y0 + 30, ox + 130, y0 + 90), radius=12, fill=RED + (255,))
                d.text((ox + 86, y0 + 32), contact[0], font=font(F_BOLD, 40), fill=(255, 255, 255, 255))
                d.text((ox + 150, y0 + 36), contact, font=font(F_BOLD, 38), fill=(25, 25, 25, 255))
                d.text((ox + PW - 150, y0 + 40), "ahora", font=font(F_SEMI, 30), fill=(120, 120, 120, 255))
                for i, ln in enumerate(lines):
                    d.text((ox + 70, y0 + 110 + i * 58), ln, font=mf, fill=(20, 20, 20, 255))
                if underline > 0:
                    lw = mf.getlength(lines[-1]) * min(underline, 1)
                    yy = y0 + 110 + (len(lines) - 1) * 58 + 60
                    d.rectangle((ox + 70, yy, ox + 70 + lw, yy + 6), fill=RED + (255,))
        else:
            hf = font(F_BOLD, 38)
            d.rounded_rectangle((ox + 50, oy + 120, ox + 110, oy + 180), radius=30, fill=RED + (255,))
            d.text((ox + 66, oy + 124), contact[0], font=hf, fill=(255, 255, 255, 255))
            d.text((ox + 130, oy + 118), contact, font=hf, fill=(240, 240, 240, 255))
            d.text((ox + 130, oy + 162), "en línea", font=font(F_SEMI, 26), fill=(140, 140, 140, 255))
            d.line((ox + 30, oy + 210, ox + PW - 30, oy + 210), fill=(50, 50, 55, 255), width=2)
            mf = font(F_BOLD, 40)
            bubbles = []
            for m in msgs[:n]:
                lines = wrap(m["text"], mf, PW - 260)
                bubbles.append((m, lines, 30 + 52 * len(lines), max(mf.getlength(l) for l in lines) + 56))
            avail, used, keep = PH - 300, 0, []
            for b in reversed(bubbles):
                if used + b[2] + 22 > avail:
                    break
                keep.insert(0, b)
                used += b[2] + 22
            y = oy + 240
            for m, lines, bh, bw in keep:
                if m.get("me"):
                    x1 = ox + PW - 40
                    d.rounded_rectangle((x1 - bw, y, x1, y + bh), radius=26, fill=RED + (255,))
                    tx = x1 - bw + 28
                else:
                    d.rounded_rectangle((ox + 40, y, ox + 40 + bw, y + bh), radius=26, fill=(50, 50, 56, 255))
                    tx = ox + 68
                for i, ln in enumerate(lines):
                    d.text((tx, y + 14 + i * 52), ln, font=mf, fill=(250, 250, 250, 255))
                y += bh + 22
        self.cache[key] = to_bgra(im)
        return self.cache[key]


class Snow:
    def __init__(self, kind, n=140):
        self.kind = kind
        self.n = 0 if kind in (None, "none") else n
        self.x, self.y = rng.uniform(0, W, n), rng.uniform(0, H, n)
        self.z = rng.uniform(0, 1, n) ** 2
        self.ph = rng.uniform(0, 6.28, n)

    def draw(self, fr, t):
        if not self.n:
            return fr
        layer = np.zeros((H // 2, W // 2, 3), np.uint8)
        if self.kind == "rain":
            vy, vx = 1400 * (0.5 + self.z), -150
        else:
            vy, vx = 40 + 120 * self.z, 0
        x = (self.x + vx * t + 30 * np.sin(t * 0.7 + self.ph) * (0.5 + self.z)) % W
        y = (self.y + vy * t) % H
        for xi, yi, zi in zip(x, y, self.z):
            c = int(120 + 120 * zi)
            if self.kind == "rain":
                cv2.line(layer, (int(xi / 2), int(yi / 2)), (int(xi / 2 - 4), int(yi / 2 + 14 + 18 * zi)), (c, c, c), 1, cv2.LINE_AA)
            else:
                cv2.circle(layer, (int(xi * 8), int(yi * 8)), max(4, int((1.2 + 5 * zi) * 8)), (c, c, c), -1, cv2.LINE_AA, shift=4)
        layer = cv2.GaussianBlur(layer, (0, 0), 1.3)
        return cv2.add(fr, cv2.resize(layer, (W, H)))


class Fog:
    def __init__(self):
        n = rng.normal(0, 1, (48, 27)).astype(np.float32)
        n = cv2.GaussianBlur(n, (0, 0), 3)
        n = (n - n.min()) / (n.max() - n.min())
        self.tex = cv2.resize(np.concatenate([n, n], 1), (W * 2, H), interpolation=cv2.INTER_CUBIC)

    def draw(self, fr, t, amt=0.35):
        off = int(t * 25) % W
        f = self.tex[:, off:off + W]
        a = (np.clip(f, 0, 1) * amt * 255).astype(np.uint8)
        fog = cv2.merge([a, a, a])
        return cv2.add(fr, cv2.multiply(fog, np.full_like(fog, 150), scale=1 / 255.0))


def make_vignette():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W / 2) / (W * 0.6)) ** 2 + ((yy - H / 2) / (H * 0.6)) ** 2)
    v = np.clip(1.0 - 0.55 * np.clip(r - 0.45, 0, 1) ** 1.3, 0.35, 1)
    top = 1.0 - 0.30 * np.clip(1 - yy / (H * 0.34), 0, 1) ** 1.5
    m = (v * top * 255).astype(np.uint8)
    return cv2.merge([m, m, m])


def flicker_mask(img):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    warm = ((hsv[:, :, 0] < 30) & (hsv[:, :, 2] > 150) & (hsv[:, :, 1] > 60)).astype(np.float32)
    warm = cv2.GaussianBlur(warm, (0, 0), 25)
    return np.clip(warm * 3, 0, 1)


def vcam(move, k, p):
    """Rigid camera for vector scenes: returns (pan_x px, pan_y px, zoom)."""
    e = ease(p)
    z, tx, ty = 1.04, 0.0, 0.0
    if move == "dolly_in":
        z = 1.02 + 0.14 * k * e
    elif move == "dolly_out":
        z = 1.16 - 0.14 * k * e
    elif move == "push_focus":
        z = 1.03 + 0.09 * k * e
    elif move in ("truck_left", "orbit_left"):
        tx, z = 80 * k * (e - 0.5) * 2, 1.1
    elif move in ("truck_right", "orbit_right"):
        tx, z = -80 * k * (e - 0.5) * 2, 1.1
    elif move == "crane_up":
        ty, z = 90 * k * (e - 0.5) * 2, 1.1
    elif move == "crane_down":
        ty, z = -90 * k * (e - 0.5) * 2, 1.1
    return tx, ty, z


def word_time(words, beat, word, default):
    if not word:
        return default
    for w in words:
        if w["beat"] == beat and w["w"].lower().strip("¡!¿?.,;:«»…\"").startswith(word.lower()):
            return w["s"]
    return default


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("story_dir")
    ap.add_argument("out")
    ap.add_argument("--vote", default="Comenta A o B")
    ap.add_argument("--stills", default="")
    ap.add_argument("--fast", action="store_true")
    a = ap.parse_args()
    D = a.story_dir
    story = json.load(open(os.path.join(D, "story.json")))
    tl = json.load(open(os.path.join(D, "timeline.json")))
    words, bt, beats = tl["words"], tl["beats"], story["beats"]
    narr = tl["duration"]
    total = narr + END_HOLD
    final = story.get("final", False)

    shots = []
    for i, b in enumerate(beats):
        if b.get("hold") and shots:
            shots[-1]["e"] = bt[i]["e"]
            shots[-1]["beats"].append(i)
        else:
            shots.append({"s": bt[i]["s"], "e": bt[i]["e"], "beats": [i], "spec": b})
    shots[-1]["e"] = total
    images, depths = {}, {}

    def get_img(path):
        if path not in images:
            full = os.path.join(D, path)
            depths[path] = depth_cached(full)
            images[path] = cv2.imread(full)
        return images[path], depths[path]

    last_real = None
    for sh in shots:
        sp = sh["spec"]
        if sp.get("end"):
            sh["end"], sh["bg"] = True, last_real
            continue
        if sp.get("vscene"):
            sh["vec"] = True
            last_real = sh
            continue
        img, dep = get_img(sp["img"])
        im, dp = prepare(img, dep, crop=sp.get("crop"))
        if story.get("toon", False):  # hand-drawn / cel look, applied at screen resolution so strokes keep their size
            key = os.path.join(D, sp["img"]) + ".toon_" + "_".join(str(c) for c in (sp.get("crop") or [0, 0, 1, 1])) + ".png"
            if not os.path.exists(key):
                cv2.imwrite(key, toon(im))
            im = cv2.imread(key)
        sh["cam"] = Shot(im, dp, sp.get("move", "dolly_in"), sp.get("strength", 1.35))
        sh["cam"].set_life(water=sp.get("water", False), sky=sp.get("sky", False), breath=sp.get("breath", 0.006))
        if sp.get("flicker"):
            y0, x0 = (im.shape[0] - H) // 2, (im.shape[1] - W) // 2
            sh["flicker"] = flicker_mask(im[y0:y0 + H, x0:x0 + W])
        last_real = sh

    fx_events, sfx_events = [], []
    for i, b in enumerate(beats):
        for fx in b.get("fx", []):
            fx_events.append(dict(fx, t=word_time(words, i, fx.get("word"), bt[i]["s"]), beat=i))
        for s in b.get("sfx", []):
            sfx_events.append((word_time(words, i, s.get("word"), bt[i]["s"]) + s.get("offset", 0.0), s["type"]))
    phones = {}
    for k, f in enumerate(fx_events):
        if f["type"] == "phone":
            phones[k] = Phone(f)
            sfx_events.append((f["t"] + 0.3, "ping"))

    vign = make_vignette()
    grain = []
    for _ in range(8):
        q = rng.normal(0, 5, (H // 2, W // 2)).astype(np.float32)
        q = cv2.resize(q, (W, H), interpolation=cv2.INTER_NEAREST)
        grain.append((cv2.merge([np.clip(q, 0, 255).astype(np.uint8)] * 3), cv2.merge([np.clip(-q, 0, 255).astype(np.uint8)] * 3)))
    snow = Snow(story.get("particles", "none"))
    fog = Fog() if any(b.get("fog") for b in beats) else None
    caps = Captions(words)
    spans = [(words[c[0]]["s"], words[c[-1]]["e"], c) for c in chunk_words(words)]
    end_beats = [i for i, b in enumerate(beats) if b.get("end")]
    cards, card_t = [], []
    if end_beats and not final:
        cards = [option_card("A", story["option_a"]["label"], os.path.join(D, story["option_a"]["image"]), story["option_a"].get("crop")),
                 option_card("B", story["option_b"]["label"], os.path.join(D, story["option_b"]["image"]), story["option_b"].get("crop"))]
        ta = next((bt[i]["s"] for i in end_beats if "A" in beats[i].get("cards", "")), bt[end_beats[0]]["s"])
        tb = next((bt[i]["s"] for i in end_beats if beats[i].get("cards", "") == "AB"), ta + 3)
        card_t = [ta, tb]
    vote = to_bgra(text_img(a.vote, font(F_BOLD, 50)))
    cp = os.path.join(D, "thumb_cover.jpg")
    cover = cv2.resize(cv2.imread(cp), (W, H)) if os.path.exists(cp) else None
    title_cache = {}
    state = {"end_bg": None}

    def actor_state(a, bi, t):
        a = dict(a)
        t_in = word_time(words, bi, a.get("word"), bt[bi]["s"])
        dt = t - t_in
        if dt < 0 and a.get("enter"):
            a["alpha"] = 0.0
            return a
        en = a.get("enter")
        u = min(max(dt / 0.5, 0), 1)
        if en == "slide_up":
            a["y"] = a["y"] + (1 - L.ease(u)) * 0.6
        elif en == "slide_left":
            a["x"] = a["x"] + (1 - L.ease(u)) * 0.8
        elif en == "slide_right":
            a["x"] = a["x"] - (1 - L.ease(u)) * 0.8
        elif en == "pop":
            k = 0.6 + 0.4 * L.back(min(max(dt / 0.35, 0), 1))
            a["h"] = a["h"] * k
        elif en == "fade":
            a["alpha"] = L.ease(dt / 0.45)
        if a.get("exit_word"):
            te = word_time(words, bi, a["exit_word"], 1e9)
            if t >= te:
                a["alpha"] = a.get("alpha", 1.0) * (1 - L.ease((t - te) / 0.4))
        if a.get("arm_word"):
            ta = word_time(words, bi, a["arm_word"], 1e9)
            a["arm"] = a.get("arm_to", 0.9) * L.ease((t - ta) / 0.5)
            if t < ta:
                a["flare"] = False
        if a.get("expr_word"):
            if t >= word_time(words, bi, a["expr_word"], 1e9):
                a["expr"] = a.get("expr_to", "scared")
        if a.get("walk"):
            a["x"] = a["x"] + a["walk"] * dt
        return a

    def vec_frame(sh, t):
        import vec
        sp = sh["spec"]
        v = sp["vscene"]
        p = (t - sh["s"]) / max(sh["e"] - sh["s"], 0.1)
        tx, ty, z = vcam(sp.get("move", "dolly_in"), sp.get("strength", 1.0), p)
        actors = []
        for bi in sh["beats"]:
            src = beats[bi]["vscene"].get("actors", []) if beats[bi].get("vscene") else []
            if bi != sh["beats"][0] and beats[bi].get("vscene"):
                actors = []
            actors += [actor_state(a, bi, t) for a in src]
        if not actors:
            actors = [actor_state(a, sh["beats"][0], t) for a in v.get("actors", [])]
        return vec.render(v["scene"], t, (tx, ty, z, 0.0), actors, dict(v.get("opts", {}), bg_blur=v.get("bg_blur", 0)),
                          snow=v.get("snow", False))

    def render_shot(sh, t):
        if sh.get("vec"):
            fr = vec_frame(sh, t)
            dt = t - sh["s"]
            zz = 1.0
            if 0 <= dt < 0.2 and sh is not shots[0]:
                zz += 0.05 * (1 - ease(dt / 0.2))
            hx = 3.0 * math.sin(t * 0.83) + 1.6 * math.sin(t * 1.91 + 1.0)
            hy = 2.6 * math.sin(t * 0.67 + 2.0) + 1.4 * math.sin(t * 2.33)
            M = cv2.getRotationMatrix2D((W / 2, H / 2), 0.2 * math.sin(t * 0.5), zz * 1.01)
            M[0, 2] += hx
            M[1, 2] += hy
            return cv2.warpAffine(fr, M, (W, H), borderMode=cv2.BORDER_REFLECT)
        if sh.get("end"):
            if state["end_bg"] is None:
                src = vec_frame(sh["bg"], sh["s"]) if sh["bg"].get("vec") else sh["bg"]["cam"].frame(1.0)
                state["end_bg"] = cv2.convertScaleAbs(cv2.GaussianBlur(src, (0, 0), 18), alpha=0.38)
            return state["end_bg"].copy()
        p = (t - sh["s"]) / max(sh["e"] - sh["s"], 0.1)
        shake = 0.0
        for f in fx_events:
            if f["type"] == "shake" and f["beat"] in sh["beats"] and 0 <= t - f["t"] < 0.6:
                shake = 16 * (1 - (t - f["t"]) / 0.6)
        fr = sh["cam"].frame(p, shake=shake, t=t)
        sp = sh["spec"]
        if sp.get("bg_blur"):
            k = sp["bg_blur"]
            small = cv2.resize(fr, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
            fr = cv2.resize(cv2.GaussianBlur(small, (0, 0), k), (W, H), interpolation=cv2.INTER_LINEAR)
        lays = [dict(l, _t0=bt[bi]["s"]) for bi in sh["beats"] for l in beats[bi].get("layers", [])]
        if lays:
            tx, ty, z, _ = sh["cam"].params(p)
            cam = (tx * 0.8, ty * 0.8, 1.0 + z * 1.2)
            bidx = {id(l): bi for bi in sh["beats"] for l in beats[bi].get("layers", [])}
            for bi in sh["beats"]:
                ls = [dict(l, _t0=bt[bi]["s"]) for l in beats[bi].get("layers", [])]
                if ls:
                    L.draw_layers(fr, ls, t, sh["e"], D, lambda b, w, d: word_time(words, b, w, d), bi, cam)
        if sh.get("flicker") is not None:
            fl = 0.82 + 0.18 * (0.6 * math.sin(t * 13.1) + 0.4 * math.sin(t * 29.7 + 1.3))
            fr = np.clip(fr.astype(np.float32) * (1 + (fl - 1) * sh["flicker"][:, :, None] * 1.5), 0, 255).astype(np.uint8)
        dt = t - sh["s"]
        z = 1.025
        if 0 <= dt < 0.2 and sh is not shots[0]:
            z += 0.06 * (1 - ease(dt / 0.2))
        # handheld drift: the camera is never perfectly still
        hx = 4.0 * math.sin(t * 0.83) + 2.2 * math.sin(t * 1.91 + 1.0)
        hy = 3.5 * math.sin(t * 0.67 + 2.0) + 1.8 * math.sin(t * 2.33)
        rot = 0.25 * math.sin(t * 0.5)
        M = cv2.getRotationMatrix2D((W / 2, H / 2), rot, z)
        M[0, 2] += hx
        M[1, 2] += hy
        fr = cv2.warpAffine(fr, M, (W, H), borderMode=cv2.BORDER_REFLECT)
        return fr

    def frame_at(t):
        si = max(k for k, sh in enumerate(shots) if t >= sh["s"] or k == 0)
        sh = shots[si]
        fr = render_shot(sh, t)
        if fog is not None and any(beats[i].get("fog") for i in sh["beats"]):
            fr = fog.draw(fr, t)
        if all(beats[i].get("particles", "x") != "none" for i in sh["beats"]):
            fr = snow.draw(fr, t)
        fr = cv2.multiply(fr, vign, scale=1 / 255.0)
        if any(beats[i].get("storm") for i in sh["beats"]):
            ph = (t * 0.29) % 1.0  # a flash roughly every 3.5 s
            if ph < 0.05 or 0.08 < ph < 0.1:
                fr = cv2.addWeighted(fr, 1.0, np.full_like(fr, (255, 230, 210)), 0.35, 0)
        gp, gn = grain[int(t * FPS) % len(grain)]
        if sh.get("vec"):  # clean vector art: lighter grain
            gp, gn = gp // 2, gn // 2
        fr = cv2.subtract(cv2.add(fr, gp), gn)
        for f in fx_events:
            dt = t - f["t"]
            if f["type"] in ("flash", "lightning", "redflash") and 0 <= dt < 0.5:
                k = (1 - dt / 0.5) ** 2
                if f["type"] == "lightning" and 0.1 < dt < 0.18:
                    k *= 0.15
                col = (255, 235, 215) if f["type"] != "redflash" else (50, 50, 255)
                fr = cv2.addWeighted(fr, 1.0, np.full_like(fr, col), (0.3 if f["type"] == "redflash" else 0.55) * k, 0)
        for f in fx_events:
            if f["type"] == "circle" and f["beat"] in sh["beats"] and t >= f["t"]:
                pr = min((t - f["t"]) / 0.45, 1)
                cx, cy, r = int(f["x"] * W), int(f["y"] * H), int(f.get("r", 0.08) * W)
                cv2.ellipse(fr, (cx, cy), (r, r), -90, 0, int(360 * ease(pr)), (45, 45, 225), 9, cv2.LINE_AA)
        for k, f in enumerate(fx_events):
            if f["type"] == "phone" and f["beat"] in sh["beats"] and t >= f["t"] - 0.6:
                n = 0
                for j, m in enumerate(f.get("messages", [])):
                    if t >= word_time(words, f["beat"], m.get("word"), f["t"] + j * 1.5):
                        n = j + 1
                ul = 0.0
                if f.get("underline_word"):
                    ut = word_time(words, f["beat"], f["underline_word"], 1e9)
                    ul = max(0.0, (t - ut) / 0.4)
                pb, pa = phones[k].render(n, ul)
                rise = int((1 - ease((t - f["t"] + 0.6) / 0.6)) * 600)
                blit(fr, pb, pa, (W - pa.shape[1]) // 2, H - pa.shape[0] + 240 + rise)
        for f in fx_events:
            dur = f.get("dur", 2.6)
            if f["type"] == "title" and 0 <= t - f["t"] < dur:
                if f["text"] not in title_cache:
                    title_cache[f["text"]] = to_bgra(text_img(f["text"], font(F_CINZEL, 56, 700), tracking=8))
                tb, ta = title_cache[f["text"]]
                dt = t - f["t"]
                op = min(dt / 0.35, 1) * min((dur - dt) / 0.35, 1)
                y = int(H * 0.72)
                blit(fr, tb, ta, (W - ta.shape[1]) // 2, y, opacity=op)
                lw = int(ta.shape[1] * 0.55 * ease(dt / 0.6) * op)
                if lw > 2:
                    cv2.rectangle(fr, (W // 2 - lw // 2, y + ta.shape[0] - 4), (W // 2 + lw // 2, y + ta.shape[0] + 1), (45, 45, 225), -1)
        for k, (cb, ca) in enumerate(cards):
            if t >= card_t[k]:
                op = min((t - card_t[k]) / 0.35, 1)
                blit(fr, cb, ca, (W - ca.shape[1]) // 2, 740 + k * 340 + int((1 - ease(op)) * 80), opacity=op)
        if cards and t > narr - 0.4:
            op = min((t - narr + 0.4) / 0.4, 1) * (0.8 + 0.2 * math.sin((t - narr) * 5))
            blit(fr, vote[0], vote[1], (W - vote[1].shape[1]) // 2, 1460, opacity=op)
        in_end = sh.get("end", False)
        for ci, (cs, ce, idxs) in enumerate(spans):
            ce2 = total if ci == len(spans) - 1 else ce + 0.12
            if cs - 0.03 <= t < ce2:
                active = idxs[0]
                for j in idxs:
                    if t >= words[j]["s"] - 0.03:
                        active = j
                cb, ca = caps.render(idxs, active)
                y = sh.get("spec", {}).get("caption_y", 470 if in_end else 420)
                if sh.get("spec", {}).get("caption_box") and not in_end:
                    x0 = max((W - ca.shape[1]) // 2 - 36, 0); x1 = min((W + ca.shape[1]) // 2 + 36, W)
                    y0 = max(y - ca.shape[0] // 2 - 18, 0); y1 = min(y + ca.shape[0] // 2 + 18, H)
                    roi = fr[y0:y1, x0:x1]
                    fr[y0:y1, x0:x1] = cv2.addWeighted(roi, 0.4, np.zeros_like(roi), 0.6, 0)
                blit(fr, cb, ca, (W - ca.shape[1]) // 2, y - ca.shape[0] // 2)
                break
        if cover is not None and t < 0.45:
            fr = cover.copy() if t < 0.3 else cv2.addWeighted(cover, 1 - (t - 0.3) / 0.15, fr, (t - 0.3) / 0.15, 0)
        return fr

    if a.stills:
        for s in a.stills.split(","):
            cv2.imwrite(f"{os.path.splitext(a.out)[0]}_{s}.jpg", frame_at(float(s)), [cv2.IMWRITE_JPEG_QUALITY, 88])
        return

    import soundfile as sf
    bed = sound.mixdown(total, sfx_events, ambience=tuple(story.get("ambience", ["wind"])), music=story.get("music", True))
    bed_path = os.path.join(D, "_bed.wav")
    sf.write(bed_path, bed, sound.SR)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", os.path.join(D, "narration.wav"), "-i", bed_path,
           "-filter_complex",
           "[1:a]aresample=48000,apad,acompressor=threshold=-20dB:ratio=3:attack=5:release=120,volume=1.5,asplit=2[v1][v2];"
           "[2:a]volume=0.5[bb];[bb][v2]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=350[duck];"
           "[v1][duck]amix=inputs=2:duration=longest:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]",
           "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast" if a.fast else "medium",
           "-crf", "21", "-maxrate", "4M", "-bufsize", "8M", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
           "-t", f"{total:.3f}", "-movflags", "+faststart", a.out]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for n in range(int(total * FPS)):
        pr.stdin.write(frame_at(n / FPS).tobytes())
    pr.stdin.close()
    pr.wait()
    os.remove(bed_path)
    print("wrote", a.out, f"{total:.1f}s")


if __name__ == "__main__":
    main()
