"""Render a vertical (1080x1920) interactive story video in the channel style.

usage: render.py STORY_DIR OUT.mp4 [--vote TEXT] [--stills 1,20,...] [--fast]

STORY_DIR holds story.json, timeline.json (from narrate.py), narration.wav and images.

story.json scene fields:
  image   path of the illustration, or "END" for the final decision scene
  crop    optional [x0,y0,x1,y1] fractions of the image to frame (lets one image serve several shots)
  phone   optional {"contact": "Mamá", "lock": true, "date": "jueves, 14 de noviembre", "time": "21:47",
                    "messages": [{"me": false, "text": "...", "at": 1.2}]}
          draws a phone with a lock-screen notification (lock) or a chat; messages pop in during the scene
  text / lines   narration (see narrate.py)
story fields: part, title, option_a/option_b {label, image, crop}, final (bool), particles (snow|dust|rain|none),
              ambience (wind|room|rain), sfx [{scene, word, type: thump|riser|buzz, offset}]
No watermark is drawn.
"""
import argparse, json, math, os, re, subprocess
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
FD = os.path.join(os.path.dirname(__file__), "fonts")
F_BOLD = os.path.join(FD, "Poppins-Bold.ttf")
F_SEMI = os.path.join(FD, "Poppins-SemiBold.ttf")
F_SERIF = os.path.join(FD, "PlayfairDisplay-VF.ttf")
F_CINZEL = os.path.join(FD, "Cinzel-VF.ttf")
XFADE = 0.45
END_HOLD = 4.5
RED = (225, 45, 45)
rng = np.random.default_rng(7)


def font(path, size, wght=None):
    f = ImageFont.truetype(path, size)
    if wght is not None:
        try:
            f.set_variation_by_axes([wght])
        except Exception:
            pass
    return f


def ease(p):
    return 0.5 - 0.5 * math.cos(math.pi * min(max(p, 0), 1))


def load_cover(path, crop=None, w=W, h=H):
    im = cv2.imread(path, cv2.IMREAD_COLOR)
    if crop:
        ih, iw = im.shape[:2]
        x0, y0, x1, y1 = crop
        im = im[int(y0 * ih):int(y1 * ih), int(x0 * iw):int(x1 * iw)]
    ih, iw = im.shape[:2]
    s = max(w / iw, h / ih)
    im = cv2.resize(im, (math.ceil(iw * s), math.ceil(ih * s)), interpolation=cv2.INTER_CUBIC if s > 1 else cv2.INTER_AREA)
    y0, x0 = (im.shape[0] - h) // 2, (im.shape[1] - w) // 2
    im = im[y0:y0 + h, x0:x0 + w]
    bl = cv2.GaussianBlur(im, (0, 0), 1.4)
    return cv2.addWeighted(im, 1.35, bl, -0.35, 0)


def pil_cover(path, size, crop=None):
    im = Image.open(path).convert("RGB")
    if crop:
        x0, y0, x1, y1 = crop
        im = im.crop((int(x0 * im.width), int(y0 * im.height), int(x1 * im.width), int(y1 * im.height)))
    s = max(size[0] / im.width, size[1] / im.height)
    im = im.resize((math.ceil(im.width * s), math.ceil(im.height * s)), Image.LANCZOS)
    x0, y0 = (im.width - size[0]) // 2, (im.height - size[1]) // 2
    return im.crop((x0, y0, x0 + size[0], y0 + size[1]))


def ken_burns(img, p, mode):
    zin, zout = 1.03, 1.13
    z = zin + (zout - zin) * ease(p) if mode % 2 == 0 else zout - (zout - zin) * ease(p)
    dx, dy = [(0, -1), (1, 0), (0, 1), (-1, 0)][mode % 4]
    px = dx * (z - 1) * W * 0.35 * (p - 0.5)
    py = dy * (z - 1) * H * 0.35 * (p - 0.5)
    M = np.float32([[z, 0, (1 - z) * W / 2 + px], [0, z, (1 - z) * H / 2 + py]])
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def make_shade():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2)
    vig = np.clip(1.0 - 0.5 * np.clip(r - 0.5, 0, 1) ** 1.4, 0.4, 1.0)
    top = 1.0 - 0.42 * np.clip(1 - yy / (H * 0.40), 0, 1) ** 1.6
    m = (vig * top * 255).astype(np.uint8)
    return cv2.merge([m, m, m])


class Particles:
    def __init__(self, kind, n=90):
        self.kind = kind
        self.n = 0 if kind == "none" else n
        self.x, self.y = rng.uniform(0, W, n), rng.uniform(0, H, n)
        self.r = rng.uniform(1.2, 4.0, n)
        self.vy = {"snow": rng.uniform(25, 70, n), "rain": rng.uniform(900, 1300, n)}.get(kind, rng.uniform(-10, 10, n))
        self.vx = rng.uniform(-15, 15, n) if kind != "rain" else np.full(n, -120.0)
        self.a = rng.uniform(0.25, 0.75, n)
        self.ph = rng.uniform(0, 6.28, n)

    def draw(self, frame, t):
        if not self.n:
            return frame
        layer = np.zeros((H // 2, W // 2, 3), np.uint8)
        x = (self.x + self.vx * t + 22 * np.sin(t * 0.6 + self.ph)) % W
        y = (self.y + self.vy * t) % H
        for xi, yi, ri, ai in zip(x, y, self.r, self.a):
            c = int(190 * ai)
            if self.kind == "rain":
                cv2.line(layer, (int(xi / 2), int(yi / 2)), (int(xi / 2 - 3), int(yi / 2 + 16)), (c, c, c), 1, cv2.LINE_AA)
            else:
                cv2.circle(layer, (int(xi * 8), int(yi * 8)), max(1, int(ri * 8)), (c, c, c), -1, cv2.LINE_AA, shift=4)
        layer = cv2.GaussianBlur(layer, (0, 0), 1.1)
        return cv2.add(frame, cv2.resize(layer, (W, H)))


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


def text_img(txt, fnt, fill=(255, 255, 255, 255), pad=20):
    w = int(fnt.getlength(txt)) + pad * 2
    asc, desc = fnt.getmetrics()
    im = Image.new("RGBA", (w, asc + desc + pad * 2), (0, 0, 0, 0))
    s = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(s).text((pad + 2, pad + 3), txt, font=fnt, fill=(0, 0, 0, 220))
    im = Image.alpha_composite(im, s.filter(ImageFilter.GaussianBlur(5)))
    ImageDraw.Draw(im).text((pad, pad), txt, font=fnt, fill=fill)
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


def chunk_words(words, max_words=5, max_chars=26):
    chunks, cur = [], []
    for i, w in enumerate(words):
        cur.append(i)
        text = " ".join(words[j]["w"] for j in cur)
        nxt_break = i + 1 < len(words) and (words[i + 1]["scene"] != w["scene"] or words[i + 1]["voice"] != w["voice"])
        if len(cur) >= max_words or len(text) >= max_chars or re.search(r"[\.\?\!…,;:»]$", w["w"]) or nxt_break:
            chunks.append(cur)
            cur = []
    return chunks + ([cur] if cur else [])


class Captions:
    def __init__(self, words):
        self.words, self.font, self.cache = words, font(F_BOLD, 74), {}

    def render(self, idxs, active):
        key = (tuple(idxs), active)
        if key in self.cache:
            return self.cache[key]
        f = self.font
        space = f.getlength(" ")
        lines, cur, cw = [], [], 0
        for k in idxs:
            t = self.words[k]["w"]
            tw = f.getlength(t)
            if cur and cw + space + tw > 920:
                lines.append(cur)
                cur, cw = [], 0
            cw += (space if cur else 0) + tw
            cur.append((k, t, tw))
        lines.append(cur)
        lh, CW = 92, 1000
        im = Image.new("RGBA", (CW, lh * len(lines) + 40), (0, 0, 0, 0))
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        d, ds = ImageDraw.Draw(im), ImageDraw.Draw(sh)
        for li, line in enumerate(lines):
            x = (CW - (sum(t[2] for t in line) + space * (len(line) - 1))) / 2
            y = 12 + li * lh
            for k, t, tw in line:
                col = (255, 255, 255, 255) if k <= active else (205, 205, 210, 150)
                ds.text((x + 2, y + 4), t, font=f, fill=(0, 0, 0, 230))
                d.text((x, y), t, font=f, fill=col)
                x += tw + space
        out = Image.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)), im)
        self.cache[key] = to_bgra(out)
        return self.cache[key]


def option_card(letter, label, img_path, crop=None):
    cw, ch = 960, 300
    card = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle((0, 0, cw - 1, ch - 1), radius=18, fill=(14, 14, 17, 236), outline=(95, 95, 100, 255), width=2)
    pic = pil_cover(img_path, (330, 270), crop).convert("RGBA")
    m = Image.new("L", pic.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, pic.width - 1, pic.height - 1), radius=12, fill=255)
    pic.putalpha(m)
    card.alpha_composite(pic, (15, 15))
    x0 = 380
    d.text((x0, 6), letter, font=font(F_SERIF, 110, 500), fill=(255, 255, 255, 255))
    d.rectangle((x0, 140, cw - 40, 143), fill=RED + (255,))
    tf = font(F_BOLD, 46)
    for i, ln in enumerate(wrap(label, tf, cw - x0 - 40)[:2]):
        d.text((x0, 160 + i * 58), ln, font=tf, fill=(255, 255, 255, 255))
    return to_bgra(card)


class Phone:
    PW, PH = 700, 1240

    def __init__(self, spec):
        self.spec, self.cache = spec, {}

    def render(self, n_msgs):
        if n_msgs in self.cache:
            return self.cache[n_msgs]
        PW, PH = self.PW, self.PH
        im = Image.new("RGBA", (PW + 120, PH + 60), (0, 0, 0, 0))
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle((60, 40, 60 + PW, 40 + PH), radius=80, fill=(0, 0, 0, 200))
        im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(18)))
        d = ImageDraw.Draw(im)
        ox, oy = 60, 20
        d.rounded_rectangle((ox, oy, ox + PW, oy + PH), radius=78, fill=(28, 28, 32, 255), outline=(70, 70, 76, 255), width=6)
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
            if n_msgs:
                m = msgs[min(n_msgs, len(msgs)) - 1]
                mf = font(F_BOLD, 44)
                lines = wrap(m["text"], mf, PW - 140)[:3]
                bh = 120 + 56 * len(lines)
                d.rounded_rectangle((ox + 40, oy + 440, ox + PW - 40, oy + 440 + bh), radius=30, fill=(238, 236, 232, 255))
                d.rounded_rectangle((ox + 70, oy + 470, ox + 130, oy + 530), radius=12, fill=RED + (255,))
                d.text((ox + 86, oy + 472), contact[0], font=font(F_BOLD, 40), fill=(255, 255, 255, 255))
                d.text((ox + 150, oy + 476), contact, font=font(F_BOLD, 38), fill=(25, 25, 25, 255))
                d.text((ox + PW - 150, oy + 480), "ahora", font=font(F_SEMI, 30), fill=(120, 120, 120, 255))
                for i, ln in enumerate(lines):
                    d.text((ox + 70, oy + 550 + i * 56), ln, font=mf, fill=(20, 20, 20, 255))
        else:
            hf = font(F_BOLD, 38)
            d.rounded_rectangle((ox + 50, oy + 120, ox + 110, oy + 180), radius=30, fill=RED + (255,))
            d.text((ox + 66, oy + 124), contact[0], font=hf, fill=(255, 255, 255, 255))
            d.text((ox + 130, oy + 118), contact, font=hf, fill=(240, 240, 240, 255))
            d.text((ox + 130, oy + 162), "en línea", font=font(F_SEMI, 26), fill=(140, 140, 140, 255))
            d.line((ox + 30, oy + 210, ox + PW - 30, oy + 210), fill=(50, 50, 55, 255), width=2)
            mf = font(F_BOLD, 40)
            bubbles = []
            for m in msgs[:n_msgs]:
                lines = wrap(m["text"], mf, PW - 260)
                bubbles.append((m, lines, 30 + 52 * len(lines), max(mf.getlength(l) for l in lines) + 56))
            # keep only the latest messages that fit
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
                    d.rounded_rectangle((ox + 40, y, ox + 40 + bw, y + bh), radius=26, fill=(48, 48, 54, 255))
                    tx = ox + 68
                for i, ln in enumerate(lines):
                    d.text((tx, y + 14 + i * 52), ln, font=mf, fill=(250, 250, 250, 255))
                y += bh + 22
        self.cache[n_msgs] = to_bgra(im)
        return self.cache[n_msgs]


def make_ambience(path, dur, kind, sfx=()):
    import soundfile as sf
    sr = 24000
    n = int(dur * sr)
    t = np.arange(n) / sr
    lfo = 0.6 + 0.4 * np.sin(2 * np.pi * 0.07 * t)
    drone = (np.sin(2 * np.pi * 55 * t) + 0.6 * np.sin(2 * np.pi * 55.4 * t) + 0.35 * np.sin(2 * np.pi * 82.4 * t)) * lfo / 1.95
    wn = np.cumsum(rng.normal(0, 1, n))
    wn -= np.convolve(wn, np.ones(4000) / 4000, mode="same")
    wn /= np.abs(wn).max() + 1e-9
    gust = 0.5 + 0.5 * np.sin(2 * np.pi * 0.09 * t + 1.3) * np.sin(2 * np.pi * 0.037 * t)
    level = {"wind": 0.16, "room": 0.04, "rain": 0.12}.get(kind, 0.08)
    mix = 0.05 * drone + level * wn * (0.3 + 0.7 * gust)
    mix *= np.clip(np.minimum(t / 2.0, (dur - t) / 2.5), 0, 1)
    for at, typ in sfx:
        i0 = int(at * sr)
        if typ == "thump":
            L = int(0.5 * sr); tt = np.arange(L) / sr
            hit = np.sin(2 * np.pi * (70 - 30 * tt) * tt) * np.exp(-tt * 9) + 0.4 * rng.normal(0, 1, L) * np.exp(-tt * 40)
            hit = 1.6 * hit / np.abs(hit).max()
        elif typ == "riser":
            L = int(2.5 * sr); tt = np.arange(L) / sr
            hit = 0.45 * np.sin(2 * np.pi * (200 + 300 * tt) * tt) * (tt / 2.5) ** 2
        elif typ == "buzz":
            L = int(0.6 * sr); tt = np.arange(L) / sr
            hit = 0.09 * np.sign(np.sin(2 * np.pi * 180 * tt)) * ((tt % 0.3) < 0.18)
        else:
            continue
        i1 = min(n, i0 + L)
        if i0 < n:
            mix[i0:i1] += hit[:i1 - i0]
    sf.write(path, mix.astype(np.float32), sr)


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
    words, scenes_t, scenes = tl["words"], tl["scenes"], story["scenes"]
    narr = tl["duration"]
    total = narr + END_HOLD
    final = story.get("final", False)

    imgs = []
    for sc in scenes:
        if sc["image"] == "END":
            imgs.append(cv2.convertScaleAbs(cv2.GaussianBlur(imgs[-1], (0, 0), 16), alpha=0.42))
        else:
            imgs.append(load_cover(os.path.join(D, sc["image"]), sc.get("crop")))
    phones = {i: Phone(sc["phone"]) for i, sc in enumerate(scenes) if sc.get("phone")}
    shade = make_shade()
    parts = Particles(story.get("particles", "dust"))
    caps = Captions(words)
    spans = [(words[c[0]]["s"], words[c[-1]]["e"], c) for c in chunk_words(words)]
    badge = to_bgra(text_img(f"PARTE {story['part']}", font(F_CINZEL, 58, 700)))
    vote = to_bgra(text_img(a.vote, font(F_BOLD, 52)))
    end_i = next((i for i, sc in enumerate(scenes) if sc["image"] == "END"), None)
    cards, card_times = [], []
    if end_i is not None and not final:
        cards = [option_card("A", story["option_a"]["label"], os.path.join(D, story["option_a"]["image"]), story["option_a"].get("crop")),
                 option_card("B", story["option_b"]["label"], os.path.join(D, story["option_b"]["image"]), story["option_b"].get("crop"))]
        b_time = next((w["s"] for w in words if w["scene"] == end_i and re.match(r"^B[:\.,]?$", w["w"])), scenes_t[end_i]["s"] + 2.5)
        card_times = [scenes_t[end_i]["s"], b_time]

    def scene_frame(i, t):
        st = scenes_t[i]
        e = st["e"] if i < len(scenes) - 1 else total
        p = (t - st["s"]) / (e - st["s"] + XFADE)
        fr = imgs[i].copy() if scenes[i]["image"] == "END" else ken_burns(imgs[i], p, i)
        if i in phones:
            msgs = scenes[i]["phone"].get("messages", [])
            n = 0
            for k, m in enumerate(msgs):
                at = m.get("at")
                tk = st["s"] + (at if at is not None else 0.6 + k * (e - st["s"] - 0.6) / max(len(msgs), 1))
                if t >= tk:
                    n = k + 1
            pb, pa = phones[i].render(n)
            rise = int((1 - ease((t - st["s"]) / 0.5)) * 300)
            blit(fr, pb, pa, (W - pa.shape[1]) // 2, H - pa.shape[0] + 260 + rise)
        return fr

    def frame_at(t):
        si = max([i for i, st in enumerate(scenes_t) if t >= st["s"]] or [0])
        fr = scene_frame(si, t)
        if si > 0 and t - scenes_t[si]["s"] < XFADE:
            k = (t - scenes_t[si]["s"]) / XFADE
            fr = cv2.addWeighted(scene_frame(si - 1, t), 1 - k, fr, k, 0)
        fr = parts.draw(fr, t)
        fr = cv2.multiply(fr, shade, scale=1 / 255.0)
        if t < 0.5:
            fr = cv2.convertScaleAbs(fr, alpha=t / 0.5)
        in_end = end_i is not None and si == end_i
        for k, (cb, ca) in enumerate(cards):
            if t >= card_times[k]:
                op = min((t - card_times[k]) / 0.4, 1)
                blit(fr, cb, ca, (W - ca.shape[1]) // 2, 760 + k * 340 + int((1 - ease(op)) * 70), opacity=op)
        if cards and t > narr - 0.3:
            op = min((t - narr + 0.3) / 0.4, 1) * (0.85 + 0.15 * math.sin((t - narr) * 4))
            blit(fr, vote[0], vote[1], (W - vote[1].shape[1]) // 2, 1470, opacity=op)
        for ci, (cs, ce, idxs) in enumerate(spans):
            if ci == len(spans) - 1:
                ce = total
            if cs - 0.02 <= t < ce + 0.15:
                active = idxs[0]
                for j in idxs:
                    if t >= words[j]["s"]:
                        active = j
                cb, ca = caps.render(idxs, active)
                y = 470 if in_end else 520
                blit(fr, cb, ca, (W - ca.shape[1]) // 2, y - ca.shape[0] // 2, opacity=min((t - cs + 0.02) / 0.08, 1))
                break
        if t < 3.2:
            op = min(t / 0.4, 1) * min((3.2 - t) / 0.4, 1)
            blit(fr, badge[0], badge[1], (W - badge[1].shape[1]) // 2, 150, opacity=op)
        return fr

    if a.stills:
        for s in a.stills.split(","):
            cv2.imwrite(f"{os.path.splitext(a.out)[0]}_{s}.jpg", frame_at(float(s)), [cv2.IMWRITE_JPEG_QUALITY, 88])
        return

    sfx = []
    for fx in story.get("sfx", []):
        for w in words:
            if w["scene"] == fx["scene"] and w["w"].lower().startswith(fx["word"].lower()):
                sfx.append((w["s"] + fx.get("offset", 0.0), fx["type"]))
                break
    for i in phones:
        sfx.append((scenes_t[i]["s"] + 0.6, "buzz"))
    amb = os.path.join(D, "ambience.wav")
    make_ambience(amb, total, story.get("ambience", "wind"), sfx)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", os.path.join(D, "narration.wav"), "-i", amb,
           "-filter_complex", "[1:a]apad[v];[2:a]volume=0.45[b];[v][b]amix=inputs=2:duration=shortest:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]",
           "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-preset", "veryfast" if a.fast else "medium",
           "-crf", "22", "-maxrate", "3500k", "-bufsize", "7M", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
           "-t", f"{total:.3f}", "-movflags", "+faststart", a.out]
    pr = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for n in range(int(total * FPS)):
        pr.stdin.write(frame_at(n / FPS).tobytes())
    pr.stdin.close()
    pr.wait()
    print("wrote", a.out, f"{total:.1f}s")


if __name__ == "__main__":
    main()
