"""Cover images in the channel style.

usage: thumbnail.py STORY_DIR OUT_PREFIX
writes OUT_PREFIX_cover.jpg (1080x1920, reels/tiktok cover) and OUT_PREFIX_yt.jpg (1280x720)
"""
import json, math, os, sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

FD = os.path.join(os.path.dirname(__file__), "fonts")
PLAYFAIR = os.path.join(FD, "PlayfairDisplay-VF.ttf")
CINZEL = os.path.join(FD, "Cinzel-VF.ttf")
BRAND = "HISTORIAS IMPACTANTES"
RED = (214, 40, 40)


def f(path, size, wght):
    fo = ImageFont.truetype(path, size)
    try:
        fo.set_variation_by_axes([wght])
    except Exception:
        pass
    return fo


def cover_fit(im, w, h, focus_y=0.5):
    s = max(w / im.width, h / im.height)
    im = im.resize((math.ceil(im.width * s), math.ceil(im.height * s)), Image.LANCZOS)
    x0 = (im.width - w) // 2
    y0 = int((im.height - h) * focus_y)
    return im.crop((x0, y0, x0 + w, y0 + h))


def spaced(draw, xy_center, text, fnt, fill, tracking, anchor_y):
    widths = [fnt.getlength(c) for c in text]
    total = sum(widths) + tracking * (len(text) - 1)
    x = xy_center - total / 2
    for c, cw in zip(text, widths):
        draw.text((x, anchor_y), c, font=fnt, fill=fill)
        x += cw + tracking
    return total


def shadowed(base, draw_fn, blur=6, alpha=200):
    sh = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(sh), (0, 0, 0, alpha), (3, 4))
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    base.alpha_composite(sh)
    draw_fn(ImageDraw.Draw(base), None, (0, 0))


def gradient(w, h, stops):
    """stops: list of (y_frac, alpha)"""
    g = Image.new("L", (1, h))
    for y in range(h):
        fy = y / h
        for (y0, a0), (y1, a1) in zip(stops, stops[1:]):
            if y0 <= fy <= y1:
                k = (fy - y0) / max(y1 - y0, 1e-6)
                g.putpixel((0, y), int(a0 + (a1 - a0) * k))
                break
    g = g.resize((w, h))
    black = Image.new("RGBA", (w, h), (0, 0, 0, 255))
    black.putalpha(g)
    return black


def vertical(story, D, out):
    W, H = 1080, 1920
    bg = Image.open(os.path.join(D, story["cover_image"])).convert("RGB")
    bg = cover_fit(bg, W, H)
    bg = ImageEnhance.Brightness(bg).enhance(0.92).convert("RGBA")
    bg.alpha_composite(gradient(W, H, [(0, 235), (0.3, 120), (0.5, 0), (0.66, 40), (0.8, 210), (1, 245)]))
    d = ImageDraw.Draw(bg)
    brand_f = f(CINZEL, 40, 600)
    spaced(d, W / 2, BRAND, brand_f, (235, 235, 235), 9, 110)
    part_f = f(PLAYFAIR, 150, 500)
    ptxt = "FINAL" if story.get("final") else f"PARTE {story['part']}"

    def draw_part(dd, col, off):
        tw = part_f.getlength(ptxt)
        dd.text((W / 2 - tw / 2 + off[0], 175 + off[1]), ptxt, font=part_f, fill=col or (255, 255, 255))
    shadowed(bg, draw_part)
    title_f = f(PLAYFAIR, 170, 500)
    tt = story["title"]
    tw = title_f.getlength(tt)
    while tw > W - 120:
        title_f = f(PLAYFAIR, int(title_f.size * 0.9), 500)
        tw = title_f.getlength(tt)
    ty = 1500

    def draw_title(dd, col, off):
        dd.text((W / 2 - tw / 2 + off[0], ty + off[1]), tt, font=title_f, fill=col or (255, 255, 255))
    shadowed(bg, draw_title)
    d = ImageDraw.Draw(bg)
    asc, desc = title_f.getmetrics()
    ly = ty + asc + desc + 10
    d.rectangle((W / 2 - tw / 2 - 10, ly, W / 2 + tw / 2 + 10, ly + 7), fill=RED)
    sub_f = f(CINZEL, 44, 600)
    spaced(d, W / 2, story["subtitle"], sub_f, (230, 230, 230), 8, ly + 40)
    bg.convert("RGB").save(out + "_cover.jpg", quality=90)


def horizontal(story, D, out):
    W, H = 1280, 720
    bg = Image.open(os.path.join(D, story.get("cover_image_wide", story["cover_image"]))).convert("RGB")
    bg = cover_fit(bg, W, H, focus_y=0.35)
    bg = ImageEnhance.Brightness(bg).enhance(0.95).convert("RGBA")
    # left-side darkening
    g = Image.new("L", (W, 1))
    for x in range(W):
        g.putpixel((x, 0), int(max(0, 235 - 235 * (x / (W * 0.62)) ** 1.6)))
    g = g.resize((W, H))
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    sh.putalpha(g)
    bg.alpha_composite(sh)
    d = ImageDraw.Draw(bg)
    x0 = 70
    brand_f = f(CINZEL, 30, 600)
    xx = x0
    for c in BRAND:
        d.text((xx, 70), c, font=brand_f, fill=(230, 230, 230))
        xx += brand_f.getlength(c) + 6
    part_f = f(PLAYFAIR, 110, 600)
    ptxt = "FINAL" if story.get("final") else f"PARTE {story['part']}"
    shadowed(bg, lambda dd, col, off: dd.text((x0 + off[0], 120 + off[1]), ptxt, font=part_f, fill=col or (255, 255, 255)))
    title_f = f(PLAYFAIR, 120, 500)
    tt = story["title"]
    while title_f.getlength(tt) > W * 0.6:
        title_f = f(PLAYFAIR, int(title_f.size * 0.9), 500)
    ty = 390
    shadowed(bg, lambda dd, col, off: dd.text((x0 + off[0], ty + off[1]), tt, font=title_f, fill=col or (255, 255, 255)))
    d = ImageDraw.Draw(bg)
    asc, desc = title_f.getmetrics()
    ly = ty + asc + desc + 4
    d.rectangle((x0, ly, x0 + title_f.getlength(tt), ly + 6), fill=RED)
    sub_f = f(CINZEL, 32, 600)
    xx = x0
    for c in story["subtitle"]:
        d.text((xx, ly + 28), c, font=sub_f, fill=(230, 230, 230))
        xx += sub_f.getlength(c) + 5
    bg.convert("RGB").save(out + "_yt.jpg", quality=90)


if __name__ == "__main__":
    D, out = sys.argv[1], sys.argv[2]
    story = json.load(open(os.path.join(D, "story.json")))
    vertical(story, D, out)
    horizontal(story, D, out)
    print("ok")
