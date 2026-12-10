"""Channel branding: profile picture (round logo) and YouTube banner."""
import math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

FD = os.path.join(os.path.dirname(__file__), "fonts")
OUT = "/home/claude/branding"
os.makedirs(OUT, exist_ok=True)


def f(name, size, wght):
    fo = ImageFont.truetype(os.path.join(FD, name), size)
    try:
        fo.set_variation_by_axes([wght])
    except Exception:
        pass
    return fo


def spaced(d, cx, y, text, fnt, fill, tracking):
    ws = [fnt.getlength(c) for c in text]
    x = cx - (sum(ws) + tracking * (len(text) - 1)) / 2
    for c, w in zip(text, ws):
        d.text((x, y), c, font=fnt, fill=fill)
        x += w + tracking


def ring_gradient(S):
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    ang = (np.arctan2(yy - S / 2, xx - S / 2) + math.pi) / (2 * math.pi)  # 0..1
    stops = np.array([[255, 196, 0], [255, 120, 20], [240, 40, 90], [200, 20, 200], [140, 40, 230], [255, 196, 0]], np.float32)
    pos = np.linspace(0, 1, len(stops))
    rgb = np.stack([np.interp(ang, pos, stops[:, i]) for i in range(3)], -1)
    return Image.fromarray(rgb.astype(np.uint8))


def profile(S=1080):
    im = Image.new("RGB", (S, S), (14, 16, 20))
    # gradient ring
    ring = ring_gradient(S)
    m = Image.new("L", (S, S), 0)
    d = ImageDraw.Draw(m)
    pad = int(S * 0.06)
    w = int(S * 0.03)
    d.ellipse((pad, pad, S - pad, S - pad), fill=255)
    d.ellipse((pad + w, pad + w, S - pad - w, S - pad - w), fill=0)
    im.paste(ring, (0, 0), m)
    # inner dark disc with soft radial light
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    r = np.sqrt((xx - S / 2) ** 2 + (yy - S * 0.47) ** 2) / (S / 2)
    shade = np.clip(34 - 26 * r, 6, 34)
    disc = Image.fromarray(np.stack([shade, shade, shade * 1.06], -1).astype(np.uint8))
    dm = Image.new("L", (S, S), 0)
    inset = pad + w + int(S * 0.012)
    ImageDraw.Draw(dm).ellipse((inset, inset, S - inset, S - inset), fill=255)
    im.paste(disc, (0, 0), dm)
    d = ImageDraw.Draw(im)
    spaced(d, S / 2, S * 0.36, "HISTORIAS", f("Cinzel-VF.ttf", int(S * 0.045), 500), (150, 150, 155), int(S * 0.018))
    big = f("PlayfairDisplay-VF.ttf", int(S * 0.13), 500)
    txt = "IMPACTANTES"
    tw = big.getlength(txt)
    while tw > S * 0.74:
        big = f("PlayfairDisplay-VF.ttf", int(big.size * 0.95), 500)
        tw = big.getlength(txt)
    y = S * 0.43
    d.text((S / 2 - tw / 2, y), txt, font=big, fill=(245, 245, 245))
    asc, desc = big.getmetrics()
    ly = int(y + asc * 0.62)
    d.rectangle((S / 2 - tw / 2 - S * 0.03, ly, S / 2 + tw / 2 + S * 0.03, ly + max(3, int(S * 0.006))), fill=(225, 35, 35))
    return im


def banner(W=2560, H=1440):
    im = Image.new("RGB", (W, H), (12, 13, 16))
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt(((xx - W / 2) / (W * 0.5)) ** 2 + ((yy - H / 2) / (H * 0.5)) ** 2)
    g = np.clip(30 - 22 * r, 8, 30)
    im = Image.fromarray(np.stack([g, g, g * 1.08], -1).astype(np.uint8))
    d = ImageDraw.Draw(im)
    # safe area 1546x423 centred
    spaced(d, W / 2, H / 2 - 150, "HISTORIAS", f("Cinzel-VF.ttf", 54, 500), (160, 160, 165), 22)
    big = f("PlayfairDisplay-VF.ttf", 170, 500)
    txt = "IMPACTANTES"
    tw = big.getlength(txt)
    y = H / 2 - 95
    d.text((W / 2 - tw / 2, y), txt, font=big, fill=(245, 245, 245))
    asc, _ = big.getmetrics()
    ly = int(y + asc * 0.62)
    d.rectangle((W / 2 - tw / 2 - 40, ly, W / 2 + tw / 2 + 40, ly + 7), fill=(225, 35, 35))
    spaced(d, W / 2, H / 2 + 135, "TÚ DECIDES CÓMO SIGUE LA HISTORIA", f("Cinzel-VF.ttf", 40, 600), (210, 210, 215), 8)
    return im


if __name__ == "__main__":
    p = profile()
    p.save(f"{OUT}/perfil.png")
    p.resize((400, 400), Image.LANCZOS).save(f"{OUT}/perfil_400.jpg", quality=92)
    banner().save(f"{OUT}/banner_youtube.jpg", quality=92)
    print("ok")
