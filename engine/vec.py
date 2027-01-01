"""Hand-built 2D vector art for the channel (flat shapes + soft gradients, like the 'mamá' reference).

Everything is drawn with cairo every frame, so every part can move on its own: blinking eyes, arms, waves,
clouds, smoke, lamp glow, clock hands... Characters are consistent across shots because they are code.

render(scene, t, p, cam, actors) -> BGR uint8 frame (1080x1920)
"""
import math
import numpy as np
import cairocffi as cairo

W, H = 1080, 1920
TAU = math.tau


# ------------------------------------------------------------------ helpers
def hexc(h, a=1.0):
    h = h.lstrip("#")
    return (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, a)


def mix(c1, c2, k):
    return tuple(a + (b - a) * k for a, b in zip(c1, c2))


def lin(x0, y0, x1, y1, stops):
    g = cairo.LinearGradient(x0, y0, x1, y1)
    for o, c in stops:
        g.add_color_stop_rgba(o, *c)
    return g


def rad(cx, cy, r0, r1, stops):
    g = cairo.RadialGradient(cx, cy, r0, cx, cy, r1)
    for o, c in stops:
        g.add_color_stop_rgba(o, *c)
    return g


def poly(ctx, pts, close=True):
    ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)
    if close:
        ctx.close_path()


def rrect(ctx, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -TAU / 4, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, TAU / 4)
    ctx.arc(x + r, y + h - r, r, TAU / 4, TAU / 2)
    ctx.arc(x + r, y + r, r, TAU / 2, 3 * TAU / 4)
    ctx.close_path()


def ellipse(ctx, cx, cy, rx, ry):
    ctx.save()
    ctx.translate(cx, cy)
    ctx.scale(rx, ry)
    ctx.arc(0, 0, 1, 0, TAU)
    ctx.restore()


def fill(ctx, src):
    if isinstance(src, tuple):
        ctx.set_source_rgba(*src)
    else:
        ctx.set_source(src)
    ctx.fill()


def noise1(x, seed=0.0):
    return (math.sin(x * 1.7 + seed) + 0.6 * math.sin(x * 3.1 + seed * 2.3) + 0.3 * math.sin(x * 5.3 + seed * 0.7)) / 1.9


# ------------------------------------------------------------------ palette
P = {
    "night0": hexc("0b1220"), "night1": hexc("1b2a41"), "night2": hexc("33506e"), "dusk": hexc("6c7f99"),
    "sea0": hexc("0d1b2a"), "sea1": hexc("1d3550"), "sea2": hexc("2f5577"), "foam": hexc("c9d6e2"),
    "rock0": hexc("1f2228"), "rock1": hexc("343943"), "rock2": hexc("4b525e"),
    "white0": hexc("d9dde3"), "white1": hexc("aab3bf"), "navy0": hexc("1b2540"), "navy1": hexc("2b3a63"),
    "skin0": hexc("e8b892"), "skin1": hexc("c98f6d"), "brass": hexc("d9a84a"), "wood0": hexc("5a3b28"),
    "wood1": hexc("7a5236"), "grass0": hexc("3f5b3a"), "grass1": hexc("6f8f52"), "warm": hexc("ffc46b"),
}


# ------------------------------------------------------------------ sky / clouds / sea
def sky(ctx, top, bottom, horizon=H * 0.55):
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, 0, horizon, [(0, top), (1, bottom)]))


def clouds(ctx, t, y=300, n=7, col=None, speed=12, scale=1.0, seed=1.0):
    col = col or (0.16, 0.21, 0.3, 0.85)
    for i in range(n):
        x = ((i * 260 + seed * 97 + t * speed * (0.6 + 0.4 * ((i * 37) % 5) / 5)) % (W + 700)) - 350
        yy = y + 70 * math.sin(i * 2.1 + seed)
        s = scale * (0.8 + 0.5 * ((i * 53) % 7) / 7)
        ctx.set_source_rgba(*col)
        for k, (dx, dy, r) in enumerate([(0, 0, 80), (70, -25, 95), (150, 5, 75), (-70, 10, 60), (220, 20, 55)]):
            ellipse(ctx, x + dx * s, yy + dy * s, r * s * 1.25, r * s * 0.62)
            ctx.fill()


def sea(ctx, t, top, cols=None, amp=14, bands=6, speed=1.0):
    cols = cols or [P["sea2"], P["sea1"], P["sea0"]]
    for b in range(bands):
        k = b / max(bands - 1, 1)
        y = top + (H - top) * (k ** 1.6) * 0.95
        c = mix(cols[0], cols[-1], k) if len(cols) == 2 else (mix(cols[0], cols[1], k * 2) if k < 0.5 else mix(cols[1], cols[2], (k - 0.5) * 2))
        a = amp * (0.4 + 1.3 * k)
        wl = 140 + 160 * k
        ph = t * speed * (1.2 + 0.6 * b) + b * 1.7
        ctx.move_to(-20, H + 10)
        x = -20
        while x <= W + 40:
            ctx.line_to(x, y + a * math.sin(x / wl * TAU + ph) + 0.4 * a * math.sin(x / (wl * 0.43) * TAU - ph * 1.3))
            x += 24
        ctx.line_to(W + 40, H + 10)
        ctx.close_path()
        fill(ctx, c)
        # foam crests
        if b >= 2:
            ctx.set_line_width(2 + 2 * k)
            ctx.set_source_rgba(*P["foam"][:3], 0.18 + 0.25 * k)
            x = -20
            first = True
            while x <= W + 40:
                yy = y + a * math.sin(x / wl * TAU + ph) + 0.4 * a * math.sin(x / (wl * 0.43) * TAU - ph * 1.3)
                if math.sin(x / wl * TAU + ph) > 0.55:
                    if first:
                        ctx.move_to(x, yy)
                        first = False
                    else:
                        ctx.line_to(x, yy)
                else:
                    if not first:
                        ctx.stroke()
                    first = True
                x += 12
            if not first:
                ctx.stroke()


def glow(ctx, x, y, r, col, a=0.6):
    ctx.arc(x, y, r, 0, TAU)
    fill(ctx, rad(x, y, 0, r, [(0, (*col[:3], a)), (1, (*col[:3], 0))]))


# ------------------------------------------------------------------ objects
def rocks(ctx, pts_top, base_y, x0, x1, seed=0):
    """Faceted low-poly island silhouette: pts_top = outline from left to right."""
    poly(ctx, [(x0, base_y)] + pts_top + [(x1, base_y)])
    fill(ctx, lin(0, min(p[1] for p in pts_top), 0, base_y, [(0, P["rock2"]), (1, P["rock0"])]))
    # facets
    for i in range(len(pts_top) - 1):
        (ax, ay), (bx, by) = pts_top[i], pts_top[i + 1]
        mx, my = (ax + bx) / 2, max(ay, by) + 60 + 40 * math.sin(i * 1.7 + seed)
        poly(ctx, [(ax, ay), (bx, by), (mx, my)])
        shade = 0.25 if (i + seed) % 2 else 0.1
        ctx.set_source_rgba(1, 1, 1, shade * 0.25) if i % 3 == 0 else ctx.set_source_rgba(0, 0, 0, shade)
        ctx.fill()


def lighthouse(ctx, x, base, h, lit=False, t=0.0, beam=False):
    w0, w1 = h * 0.17, h * 0.11
    top = base - h
    poly(ctx, [(x - w0, base), (x + w0, base), (x + w1, top), (x - w1, top)])
    fill(ctx, lin(x - w0, 0, x + w0, 0, [(0, P["white0"]), (0.55, P["white0"]), (0.56, P["white1"]), (1, P["white1"])]))
    # bands / door / windows
    ctx.set_source_rgba(0.15, 0.18, 0.24, 1)
    rrect(ctx, x - h * 0.035, base - h * 0.12, h * 0.07, h * 0.12, h * 0.02)
    ctx.fill()
    for k in (0.42, 0.68):
        rrect(ctx, x - h * 0.018, base - h * k, h * 0.036, h * 0.05, h * 0.01)
        ctx.set_source_rgba(1, 0.8, 0.45, 0.9) if (lit and k == 0.42) else ctx.set_source_rgba(0.12, 0.15, 0.2, 1)
        ctx.fill()
    # gallery
    ctx.rectangle(x - w1 * 1.45, top - h * 0.03, w1 * 2.9, h * 0.03)
    fill(ctx, P["night0"])
    ctx.set_line_width(max(1.5, h * 0.004))
    ctx.set_source_rgba(*P["night0"])
    for i in range(9):
        xx = x - w1 * 1.4 + i * w1 * 2.8 / 8
        ctx.move_to(xx, top - h * 0.03)
        ctx.line_to(xx, top - h * 0.075)
    ctx.move_to(x - w1 * 1.45, top - h * 0.075)
    ctx.line_to(x + w1 * 1.45, top - h * 0.075)
    ctx.stroke()
    # lantern room
    lr = top - h * 0.16
    ctx.rectangle(x - w1 * 0.85, lr, w1 * 1.7, h * 0.13)
    if lit:
        fill(ctx, lin(0, lr, 0, lr + h * 0.13, [(0, hexc("fff1c4")), (1, hexc("ffb347"))]))
    else:
        fill(ctx, lin(x - w1, 0, x + w1, 0, [(0, hexc("24303f")), (1, hexc("121820"))]))
    ctx.set_line_width(max(1.5, h * 0.005))
    ctx.set_source_rgba(*P["night0"])
    for i in range(4):
        xx = x - w1 * 0.85 + i * w1 * 1.7 / 3
        ctx.move_to(xx, lr)
        ctx.line_to(xx, lr + h * 0.13)
    ctx.stroke()
    poly(ctx, [(x - w1 * 1.05, lr), (x + w1 * 1.05, lr), (x, lr - h * 0.09)])
    fill(ctx, P["night0"])
    ctx.arc(x, lr - h * 0.095, h * 0.012, 0, TAU)
    fill(ctx, P["night0"])
    if lit:
        glow(ctx, x, lr + h * 0.06, h * 0.35, hexc("ffcf7a"), 0.35)
        if beam:
            ang = t * 0.9
            ctx.save()
            ctx.translate(x, lr + h * 0.06)
            ctx.rotate(math.sin(ang) * 0.9)
            poly(ctx, [(0, -h * 0.03), (W * 1.2, -h * 0.25), (W * 1.2, h * 0.25), (0, h * 0.03)])
            fill(ctx, lin(0, 0, W * 1.2, 0, [(0, (1, 0.9, 0.6, 0.35)), (1, (1, 0.9, 0.6, 0))]))
            ctx.restore()


def station(ctx, tx, base, th, t=0.0, lit=False, house_lit=False):
    """The Flannan lighthouse station, always the same design: white tower (height th) with the long, low
    keepers' house attached to its left side. (tx, base) = centre of the tower base on the ground."""
    hw, hh = th * 0.78, th * 0.2
    hx = tx - th * 0.17 - hw + th * 0.02
    # house body
    ctx.rectangle(hx, base - hh, hw, hh)
    fill(ctx, lin(hx, 0, hx + hw, 0, [(0, hexc("d6d9de")), (1, hexc("a9afb8"))]))
    # roof
    poly(ctx, [(hx - th * 0.03, base - hh), (hx + hw + th * 0.01, base - hh), (hx + hw - th * 0.06, base - hh - th * 0.1), (hx + th * 0.04, base - hh - th * 0.1)])
    fill(ctx, lin(0, base - hh - th * 0.1, 0, base - hh, [(0, hexc("2b313c")), (1, hexc("434b58"))]))
    # chimney
    ctx.rectangle(hx + hw * 0.18, base - hh - th * 0.15, th * 0.04, th * 0.07)
    fill(ctx, hexc("3a404b"))
    # windows + door
    for k in range(3):
        ctx.rectangle(hx + hw * (0.12 + k * 0.27), base - hh * 0.72, hw * 0.1, hh * 0.38)
        fill(ctx, hexc("ffcf7a") if house_lit else hexc("1c222c"))
    ctx.rectangle(hx + hw * 0.82, base - hh * 0.7, hw * 0.09, hh * 0.7)
    fill(ctx, P["wood0"])
    # garden wall in front
    ctx.rectangle(hx - th * 0.05, base - hh * 0.22, hw + th * 0.05, hh * 0.22)
    fill(ctx, hexc("8b9098"))
    lighthouse(ctx, tx, base, th, lit=lit, t=t, beam=lit)


def island_mass(ctx, cx, top, w, t=0.0, grass=True, lit=False, station_scale=1.0):
    """Big rocky island: steep faceted cliffs, grassy plateau on top, the station standing on the plateau."""
    h = w * 0.42
    sea_y = top + h
    pts = [(cx - w * 0.62, sea_y), (cx - w * 0.55, top + h * 0.55), (cx - w * 0.46, top + h * 0.22), (cx - w * 0.36, top + h * 0.06),
           (cx - w * 0.15, top), (cx + w * 0.12, top - h * 0.02), (cx + w * 0.34, top + h * 0.05), (cx + w * 0.46, top + h * 0.2),
           (cx + w * 0.55, top + h * 0.5), (cx + w * 0.63, sea_y)]
    poly(ctx, pts)
    fill(ctx, lin(0, top, 0, sea_y, [(0, P["rock2"]), (1, P["rock0"])]))
    rnd = np.random.default_rng(21)
    for i in range(len(pts) - 1):
        (ax, ay), (bx, by) = pts[i], pts[i + 1]
        for j in range(3):
            fy = 0.25 + j * 0.25
            px, py = ax + (bx - ax) * 0.5, ay + (sea_y - ay) * fy
            r = w * 0.05
            poly(ctx, [(px - r, py), (px - r * 0.2, py - r * 0.9), (px + r * 0.8, py - r * 0.3), (px + r * 0.5, py + r * 0.6)])
            ctx.set_source_rgba(1, 1, 1, 0.06) if (i + j) % 2 else ctx.set_source_rgba(0, 0, 0, 0.14)
            ctx.fill()
    if grass:
        gp = [(cx - w * 0.38, top + h * 0.07), (cx - w * 0.15, top), (cx + w * 0.12, top - h * 0.02), (cx + w * 0.34, top + h * 0.05)]
        poly(ctx, gp + [(cx + w * 0.3, top + h * 0.11), (cx, top + h * 0.06), (cx - w * 0.33, top + h * 0.13)])
        fill(ctx, lin(0, top - h * 0.02, 0, top + h * 0.13, [(0, hexc("6e8a5a")), (1, hexc("3e5536"))]))
    th = w * 0.5 * station_scale
    station(ctx, cx + w * 0.1, top + h * 0.03, th, t=t, lit=lit, house_lit=lit)


def cottage(ctx, x, base, w, h, lit=False):
    ctx.rectangle(x, base - h, w, h)
    fill(ctx, lin(x, 0, x + w, 0, [(0, hexc("8d8f94")), (1, hexc("63666d"))]))
    poly(ctx, [(x - w * 0.08, base - h), (x + w * 1.08, base - h), (x + w * 0.5, base - h - h * 0.6)])
    fill(ctx, lin(0, base - h * 1.6, 0, base - h, [(0, hexc("2a2f3a")), (1, hexc("3d4452"))]))
    for k in (0.2, 0.62):
        ctx.rectangle(x + w * k, base - h * 0.62, w * 0.18, h * 0.28)
        fill(ctx, hexc("ffcf7a") if lit else hexc("1a1f28"))
    ctx.rectangle(x + w * 0.43, base - h * 0.5, w * 0.14, h * 0.5)
    fill(ctx, P["wood0"])


def steamship(ctx, x, y, s, t, lit=True, smoke=True):
    poly(ctx, [(x - 220 * s, y), (x + 260 * s, y), (x + 210 * s, y + 70 * s), (x - 190 * s, y + 70 * s)])
    fill(ctx, lin(0, y, 0, y + 70 * s, [(0, hexc("3a2a2a")), (1, hexc("1a1314"))]))
    ctx.rectangle(x - 200 * s, y - 6 * s, 450 * s, 10 * s)
    fill(ctx, hexc("8b3a32"))
    ctx.rectangle(x - 110 * s, y - 70 * s, 170 * s, 64 * s)
    fill(ctx, lin(x - 110 * s, 0, x + 60 * s, 0, [(0, hexc("b9b5ad")), (1, hexc("8c877f"))]))
    for i in range(4):
        ctx.rectangle(x - 95 * s + i * 40 * s, y - 55 * s, 22 * s, 18 * s)
        fill(ctx, hexc("ffcf7a") if lit else hexc("2a2f3a"))
    ctx.rectangle(x - 20 * s, y - 150 * s, 40 * s, 80 * s)
    fill(ctx, lin(x - 20 * s, 0, x + 20 * s, 0, [(0, hexc("2b2b2b")), (1, hexc("111111"))]))
    ctx.rectangle(x - 20 * s, y - 135 * s, 40 * s, 12 * s)
    fill(ctx, hexc("8b3a32"))
    ctx.set_line_width(3 * s)
    ctx.set_source_rgba(0.1, 0.1, 0.12, 1)
    ctx.move_to(x + 150 * s, y - 6 * s)
    ctx.line_to(x + 150 * s, y - 220 * s)
    ctx.stroke()
    if smoke:
        for i in range(6):
            k = ((t * 0.35 + i / 6) % 1.0)
            ctx.set_source_rgba(0.25, 0.27, 0.3, 0.55 * (1 - k))
            ellipse(ctx, x + k * 160 * s, y - 160 * s - k * 220 * s, (20 + 50 * k) * s, (16 + 36 * k) * s)
            ctx.fill()


def snowflakes(ctx, t, n=90, seed=3):
    rnd = np.random.default_rng(seed)
    xs, ys, zs = rnd.uniform(0, W, n), rnd.uniform(0, H, n), rnd.uniform(0.2, 1, n)
    for x, y, z in zip(xs, ys, zs):
        yy = (y + t * (40 + 90 * z)) % H
        xx = (x + 25 * math.sin(t * 0.8 + y)) % W
        ctx.arc(xx, yy, 1.5 + 3.5 * z, 0, TAU)
        ctx.set_source_rgba(1, 1, 1, 0.35 + 0.5 * z)
        ctx.fill()


# ------------------------------------------------------------------ characters
CHAR = {
    "joseph": dict(coat=hexc("26324f"), coat2=hexc("1a2238"), cap=hexc("1c2235"), hair=hexc("3b2a20"), beard=None, stubble=True,
                   skin=P["skin0"], skin2=P["skin1"], age=0.3),
    "james": dict(coat=hexc("1f2b4a"), coat2=hexc("151d33"), cap=hexc("161c2c"), hair=hexc("2a2220"), beard=None, stubble=False,
                  skin=hexc("e2b08a"), skin2=hexc("c08766"), age=0.45, badge=True),
    "thomas": dict(coat=hexc("1f2b4a"), coat2=hexc("151d33"), cap=hexc("161c2c"), hair=hexc("b5531f"), beard=hexc("c8622a"),
                   stubble=False, skin=hexc("f0c4a0"), skin2=hexc("cf9a78"), age=0.35, badge=True),
    "donald": dict(coat=hexc("1f2b4a"), coat2=hexc("151d33"), cap=hexc("161c2c"), hair=hexc("a9adb3"), beard=None, moustache=hexc("b8bcc2"),
                   stubble=False, skin=hexc("dcaa86"), skin2=hexc("b98363"), age=0.75, badge=True),
    "sailor1": dict(coat=hexc("3a4640"), coat2=hexc("26302b"), cap=hexc("20262e"), hair=hexc("4a2e1c"), beard=hexc("5a3a22"),
                    stubble=False, skin=hexc("e0ad88"), skin2=hexc("bf8565"), age=0.3),
    "sailor2": dict(coat=hexc("4a3b2e"), coat2=hexc("30261d"), cap=hexc("20262e"), hair=hexc("1e1a18"), beard=None, stubble=True,
                    skin=hexc("d29c78"), skin2=hexc("ad7656"), age=0.25),
    "trader": dict(coat=hexc("6b4a2c"), coat2=hexc("442c18"), cap=hexc("3a3430"), hair=hexc("3a2616"), beard=hexc("4a3220"), stubble=False,
                   skin=hexc("e8b894"), skin2=hexc("c48e6c"), age=0.4),
    "dealer": dict(coat=hexc("2e2e34"), coat2=hexc("1a1a1e"), cap=hexc("15151a"), hair=hexc("2a1e18"), beard=None, moustache=hexc("2a1e18"),
                   stubble=False, skin=hexc("ecc0a0"), skin2=hexc("cc9878"), age=0.45),
    "analyst": dict(coat=hexc("6a5a44"), coat2=hexc("463a2a"), cap=hexc("4a4a4e"), hair=hexc("8a6a4a"), beard=None, stubble=False,
                    skin=hexc("f0c8a8"), skin2=hexc("d0a080"), age=0.5),
    "geologist": dict(coat=hexc("b49a6a"), coat2=hexc("7a6440"), cap=hexc("8a7448"), hair=hexc("4a3220"), beard=None, stubble=True,
                      skin=hexc("e0a880"), skin2=hexc("b88060"), age=0.35),
    "researcher": dict(coat=hexc("b8322a"), coat2=hexc("7e1f19"), cap=hexc("1d2433"), hair=hexc("5a3a22"), beard=None, stubble=True,
                       skin=hexc("ecc0a0"), skin2=hexc("cc9878"), age=0.25),
    "researcher2": dict(coat=hexc("2f5a8a"), coat2=hexc("1e3c5e"), cap=hexc("6b1f1a"), hair=hexc("c9a46a"), beard=hexc("b08a50"), stubble=False,
                        skin=hexc("f0c8a8"), skin2=hexc("d0a080"), age=0.35),
    "historian": dict(coat=hexc("6e5a40"), coat2=hexc("4a3a28"), cap=hexc("3a3026"), hair=hexc("4a3a2a"), beard=None, moustache=hexc("4a3a2a"),
                      stubble=False, skin=hexc("ecc0a0"), skin2=hexc("cc9878"), age=0.45),
    "farmer70": dict(coat=hexc("3a5a8a"), coat2=hexc("2a4268"), cap=hexc("2a3a5a"), hair=hexc("1a1a1a"), beard=None, moustache=None,
                      stubble=False, skin=hexc("e0b088"), skin2=hexc("c09068"), age=0.4),
    "captain": dict(coat=hexc("1b2850"), coat2=hexc("121a36"), cap=hexc("f2f2ee"), capband=hexc("161c2c"), hair=hexc("e6e6e6"),
                    beard=hexc("ececea"), stubble=False, skin=hexc("e6b38e"), skin2=hexc("c48a68"), age=0.7, gold=True),
}


def head(ctx, c, x, y, s, t, expr="neutral", look=0.0, blink_seed=0.0):
    """Head centred at (x, y) (centre of face), s = head height. Mamá-style: long face, two-tone shading."""
    hw, hh = s * 0.36, s * 0.5
    # neck
    ctx.rectangle(x - hw * 0.3, y + hh * 0.6, hw * 0.6, hh * 0.55)
    fill(ctx, c["skin2"])
    # ears
    for sx in (-1, 1):
        ellipse(ctx, x + sx * hw * 0.98, y + hh * 0.05, hw * 0.16, hh * 0.18)
        fill(ctx, c["skin2"] if sx > 0 else c["skin"])
    # face shape (jaw)
    ctx.save()
    ctx.move_to(x - hw, y - hh * 0.2)
    ctx.curve_to(x - hw, y + hh * 0.55, x - hw * 0.55, y + hh * 0.95, x, y + hh)
    ctx.curve_to(x + hw * 0.55, y + hh * 0.95, x + hw, y + hh * 0.55, x + hw, y - hh * 0.2)
    ctx.curve_to(x + hw, y - hh * 0.95, x - hw, y - hh * 0.95, x - hw, y - hh * 0.2)
    ctx.close_path()
    path = ctx.copy_path()
    fill(ctx, c["skin"])
    # half-face shadow (right side), the signature look
    ctx.append_path(path)
    ctx.clip()
    poly(ctx, [(x + hw * 0.08, y - hh), (x + hw * 1.2, y - hh), (x + hw * 1.2, y + hh * 1.1), (x + hw * 0.02, y + hh * 1.1), (x - hw * 0.05, y + hh * 0.25)])
    fill(ctx, (*c["skin2"][:3], 0.55))
    # cheek blush / age lines
    ctx.set_source_rgba(0.75, 0.4, 0.35, 0.18)
    ellipse(ctx, x - hw * 0.55, y + hh * 0.3, hw * 0.22, hh * 0.1)
    ctx.fill()
    ctx.restore()
    # stubble / beard
    if c.get("stubble"):
        ctx.save()
        ctx.append_path(path)
        ctx.clip()
        ellipse(ctx, x, y + hh * 0.85, hw * 0.85, hh * 0.32)
        ctx.set_source_rgba(0.25, 0.2, 0.18, 0.12)
        ctx.fill()
        ctx.restore()
    if c.get("beard"):
        ctx.move_to(x - hw * 1.02, y + hh * 0.05)
        ctx.curve_to(x - hw * 1.05, y + hh * 1.0, x - hw * 0.4, y + hh * 1.45, x, y + hh * 1.45)
        ctx.curve_to(x + hw * 0.4, y + hh * 1.45, x + hw * 1.05, y + hh * 1.0, x + hw * 1.02, y + hh * 0.05)
        ctx.line_to(x + hw * 0.75, y + hh * 0.2)
        ctx.curve_to(x + hw * 0.5, y + hh * 0.75, x - hw * 0.5, y + hh * 0.75, x - hw * 0.75, y + hh * 0.2)
        ctx.close_path()
        fill(ctx, lin(x - hw, 0, x + hw, 0, [(0, c["beard"]), (1, mix(c["beard"], (0, 0, 0, 1), 0.25))]))
    # eyes
    blink = ((t + blink_seed) % 3.7) < 0.13
    eye_y = y - hh * 0.05
    wide = 1.35 if expr in ("scared", "shout") else 1.0
    for sx in (-1, 1):
        ex = x + sx * hw * 0.42
        ew, eh = hw * 0.26, hh * 0.085 * wide
        if blink:
            ctx.set_line_width(max(1.5, s * 0.012))
            ctx.set_source_rgba(0.2, 0.12, 0.1, 1)
            ctx.move_to(ex - ew, eye_y)
            ctx.curve_to(ex - ew * 0.3, eye_y + eh * 0.6, ex + ew * 0.3, eye_y + eh * 0.6, ex + ew, eye_y)
            ctx.stroke()
        else:
            ctx.move_to(ex - ew, eye_y)
            ctx.curve_to(ex - ew * 0.4, eye_y - eh * 1.4, ex + ew * 0.4, eye_y - eh * 1.4, ex + ew, eye_y)
            ctx.curve_to(ex + ew * 0.4, eye_y + eh * 1.0, ex - ew * 0.4, eye_y + eh * 1.0, ex - ew, eye_y)
            ctx.close_path()
            fill(ctx, hexc("f7f1ea"))
            ix = ex + look * ew * 0.45
            ctx.arc(ix, eye_y - eh * 0.1, eh * 0.95, 0, TAU)
            fill(ctx, hexc("5a3a22"))
            ctx.arc(ix, eye_y - eh * 0.1, eh * 0.45, 0, TAU)
            fill(ctx, hexc("140c08"))
            ctx.arc(ix - eh * 0.3, eye_y - eh * 0.45, eh * 0.22, 0, TAU)
            fill(ctx, (1, 1, 1, 0.9))
            ctx.set_line_width(max(1.5, s * 0.012))
            ctx.set_source_rgba(0.18, 0.1, 0.08, 1)
            ctx.move_to(ex - ew * 1.05, eye_y + eh * 0.05)
            ctx.curve_to(ex - ew * 0.4, eye_y - eh * 1.45, ex + ew * 0.4, eye_y - eh * 1.45, ex + ew * 1.05, eye_y)
            ctx.stroke()
        if not blink:
            ctx.set_line_width(max(1.0, s * 0.007))
            ctx.set_source_rgba(0.35, 0.2, 0.15, 0.45)
            ctx.move_to(ex - ew * 0.9, eye_y - eh * 1.25)
            ctx.curve_to(ex - ew * 0.3, eye_y - eh * 2.0, ex + ew * 0.3, eye_y - eh * 2.0, ex + ew * 0.95, eye_y - eh * 1.1)
            ctx.stroke()
            ctx.set_source_rgba(0.45, 0.25, 0.2, 0.3)
            ctx.move_to(ex - ew * 0.7, eye_y + eh * 0.95)
            ctx.curve_to(ex - ew * 0.2, eye_y + eh * 1.3, ex + ew * 0.3, eye_y + eh * 1.3, ex + ew * 0.8, eye_y + eh * 0.8)
            ctx.stroke()
        # brows
        lift = {"worried": 0.35, "scared": 0.55, "shout": -0.25, "angry": -0.3}.get(expr, 0.0)
        ctx.set_line_width(max(2, s * 0.02))
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_source_rgba(*mix(c["hair"], (0, 0, 0, 1), 0.3))
        by = eye_y - hh * 0.27
        ctx.move_to(ex - ew * 1.0 * sx * -1 if False else ex - ew, by + (hh * 0.06 * lift if sx < 0 else -hh * 0.06 * lift) * sx * -1)
        ctx.curve_to(ex - ew * 0.3, by - hh * 0.06, ex + ew * 0.3, by - hh * 0.06, ex + ew, by - (hh * 0.08 * lift) * (1 if sx < 0 else -1) * -1)
        ctx.stroke()
    # nose
    ctx.set_line_width(max(1.5, s * 0.012))
    ctx.set_source_rgba(*c["skin2"][:3], 1)
    ctx.move_to(x + hw * 0.02, eye_y + hh * 0.05)
    ctx.curve_to(x + hw * 0.1, y + hh * 0.3, x + hw * 0.12, y + hh * 0.36, x - hw * 0.06, y + hh * 0.38)
    ctx.stroke()
    for sx in (-1, 1):
        ellipse(ctx, x + sx * hw * 0.1 - hw * 0.02, y + hh * 0.37, hw * 0.045, hh * 0.022)
        fill(ctx, (0.35, 0.15, 0.12, 0.55))
    # moustache
    if c.get("moustache"):
        ctx.move_to(x - hw * 0.45, y + hh * 0.55)
        ctx.curve_to(x - hw * 0.2, y + hh * 0.38, x + hw * 0.2, y + hh * 0.38, x + hw * 0.45, y + hh * 0.55)
        ctx.curve_to(x + hw * 0.2, y + hh * 0.48, x - hw * 0.2, y + hh * 0.48, x - hw * 0.45, y + hh * 0.55)
        fill(ctx, c["moustache"])
    # mouth
    my = y + hh * 0.58
    if expr in ("scared", "shout"):
        op = 0.16 if expr == "scared" else 0.22 + 0.06 * math.sin(t * 9)
        ellipse(ctx, x, my, hw * 0.2, hh * op * 0.6)
        fill(ctx, hexc("4a1d1d"))
    else:
        ctx.set_line_width(max(1.5, s * 0.014))
        ctx.set_source_rgba(0.55, 0.25, 0.22, 1)
        dip = -0.03 if expr == "worried" else 0.02
        ctx.move_to(x - hw * 0.25, my)
        ctx.curve_to(x - hw * 0.1, my + hh * dip, x + hw * 0.1, my + hh * dip, x + hw * 0.25, my)
        ctx.stroke()
    # hair sides + peaked cap
    ctx.move_to(x - hw * 1.02, y - hh * 0.05)
    ctx.line_to(x - hw * 1.02, y - hh * 0.55)
    ctx.line_to(x - hw * 0.7, y - hh * 0.62)
    ctx.line_to(x - hw * 0.8, y - hh * 0.1)
    ctx.close_path()
    fill(ctx, c["hair"])
    ctx.move_to(x + hw * 1.02, y - hh * 0.05)
    ctx.line_to(x + hw * 1.02, y - hh * 0.55)
    ctx.line_to(x + hw * 0.7, y - hh * 0.62)
    ctx.line_to(x + hw * 0.8, y - hh * 0.1)
    ctx.close_path()
    fill(ctx, mix(c["hair"], (0, 0, 0, 1), 0.2))
    cy = y - hh * 0.62
    ctx.move_to(x - hw * 1.12, cy)
    ctx.curve_to(x - hw * 1.3, cy - hh * 0.55, x + hw * 1.3, cy - hh * 0.55, x + hw * 1.12, cy)
    ctx.close_path()
    fill(ctx, lin(x - hw, 0, x + hw, 0, [(0, c["cap"]), (1, mix(c["cap"], (0, 0, 0, 1), 0.3))]))
    if c.get("capband"):
        ctx.rectangle(x - hw * 1.1, cy - hh * 0.12, hw * 2.2, hh * 0.12)
        fill(ctx, c["capband"])
    ctx.move_to(x - hw * 1.05, cy)
    ctx.curve_to(x - hw * 0.4, cy + hh * 0.18, x + hw * 0.4, cy + hh * 0.18, x + hw * 1.05, cy)
    ctx.curve_to(x + hw * 0.4, cy + hh * 0.05, x - hw * 0.4, cy + hh * 0.05, x - hw * 1.05, cy)
    fill(ctx, hexc("0c0e14"))
    if c.get("badge") or c.get("gold"):
        ellipse(ctx, x, cy - hh * 0.07, hw * 0.13, hh * 0.06)
        fill(ctx, P["brass"])


def character(ctx, name, x, y, h, t, view="front", expr="neutral", look=0.0, arm=0.0, lantern=False, flare=False, bust=False):
    """Draw a character standing with feet at (x, y), total height h. arm: right arm raise 0..1."""
    c = CHAR[name]
    s = h / 7.2  # head height unit
    seed = sum(map(ord, name)) * 0.37
    breath = math.sin(t * 2.0 + seed) * s * 0.03
    sway = math.sin(t * 1.1 + seed) * 0.012
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(sway)
    ctx.translate(-x, -y)
    top = y - h
    hs = s * 1.6
    hx, hy = x, top + hs * 0.55 + breath
    shoulder_y = top + hs * 1.22 + breath
    hip_y = top + s * 4.4
    cw = s * 0.88
    # contact shadow on the ground
    ellipse(ctx, x, y - s * 0.02, cw * 1.7, s * 0.2)
    fill(ctx, rad(x, y, 0, cw * 1.7, [(0, (0, 0, 0, 0.45)), (1, (0, 0, 0, 0.0))]))
    # legs: tailored trousers with a crease, leather boots with a sole and a shine
    for sx in (-1, 1):
        lx = x + sx * cw * 0.32
        top_w, bot_w = s * 0.52, s * 0.42
        ank = y - s * 0.32
        poly(ctx, [(lx - top_w / 2, hip_y), (lx + top_w / 2, hip_y), (lx + bot_w / 2, ank), (lx - bot_w / 2, ank)])
        fill(ctx, lin(lx - top_w / 2, 0, lx + top_w / 2, 0, [(0, hexc("1d2232")), (1, hexc("0c0f17"))]) if sx < 0 else
             lin(lx - top_w / 2, 0, lx + top_w / 2, 0, [(0, hexc("161a27")), (1, hexc("080a10"))]))
        ctx.set_line_width(max(1.0, s * 0.025))
        ctx.set_source_rgba(1, 1, 1, 0.07)
        ctx.move_to(lx - sx * s * 0.04, hip_y + s * 0.2)
        ctx.line_to(lx - sx * s * 0.03, ank - s * 0.05)
        ctx.stroke()
        # boot
        toe = sx * s * 0.16
        ctx.move_to(lx - bot_w / 2 - s * 0.02, ank)
        ctx.line_to(lx + bot_w / 2 + s * 0.02, ank)
        ctx.curve_to(lx + bot_w / 2 + s * 0.06, y - s * 0.12, lx + toe + s * 0.32, y - s * 0.18, lx + toe + s * 0.3, y - s * 0.04)
        ctx.line_to(lx - bot_w / 2 - s * 0.04, y - s * 0.04)
        ctx.close_path()
        fill(ctx, lin(0, ank, 0, y, [(0, hexc("1c1612")), (1, hexc("0a0807"))]))
        ctx.rectangle(lx - bot_w / 2 - s * 0.05, y - s * 0.06, bot_w + s * 0.42 * abs(sx) * 0.9, s * 0.06)
        fill(ctx, hexc("2a221c"))
        ellipse(ctx, lx + toe + s * 0.12, y - s * 0.15, s * 0.09, s * 0.035)
        fill(ctx, (1, 1, 1, 0.12))
    # back arm (left)
    def arm_draw(side, raise_k, hold_lantern=False, hold_flare=False):
        sx = side
        ax, ay = x + sx * cw * 1.0, shoulder_y + s * 0.2
        ang = (-0.1 * sx) + (-sx * raise_k * 2.6)
        L1 = s * 2.25
        ctx.save()
        ctx.translate(ax, ay)
        ctx.rotate(ang)
        rrect(ctx, -s * 0.25, -s * 0.1, s * 0.5, L1 + s * 0.1, s * 0.24)
        fill(ctx, lin(-s * 0.25, 0, s * 0.25, 0, [(0, mix(c["coat"], (1, 1, 1, 1), 0.06)), (1, mix(c["coat2"], (0, 0, 0, 1), 0.15))]))
        ctx.set_line_width(s * 0.04)
        ctx.set_source_rgba(0, 0, 0, 0.35)
        ctx.move_to(sx * -s * 0.23, s * 0.2)
        ctx.line_to(sx * -s * 0.23, L1 - s * 0.1)
        ctx.stroke()
        rrect(ctx, -s * 0.27, L1 - s * 0.25, s * 0.54, s * 0.2, s * 0.06)
        fill(ctx, mix(c["coat2"], (0, 0, 0, 1), 0.3))
        ctx.set_line_width(max(1.0, s * 0.025))
        ctx.set_source_rgba(0, 0, 0, 0.22)
        for k in range(3):
            yy = L1 * (0.45 + k * 0.06)
            ctx.move_to(-s * 0.2, yy)
            ctx.curve_to(-s * 0.05, yy + s * 0.08, s * 0.05, yy + s * 0.08, s * 0.2, yy - s * 0.02)
        ctx.stroke()
        ellipse(ctx, 0, L1 + s * 0.14, s * 0.17, s * 0.22)
        fill(ctx, c["skin"] if sx < 0 else c["skin2"])
        ellipse(ctx, -sx * s * 0.13, L1 + s * 0.06, s * 0.06, s * 0.11)
        fill(ctx, c["skin2"])
        ctx.set_line_width(max(1.0, s * 0.02))
        ctx.set_source_rgba(0, 0, 0, 0.18)
        for k in (-1, 0, 1):
            ctx.move_to(k * s * 0.06, L1 + s * 0.22)
            ctx.line_to(k * s * 0.06, L1 + s * 0.33)
        ctx.stroke()
        if hold_lantern:
            lx, ly = 0, L1 + s * 0.3
            ctx.set_line_width(s * 0.05)
            ctx.set_source_rgba(0.1, 0.1, 0.1, 1)
            ctx.move_to(lx, ly - s * 0.1)
            ctx.line_to(lx, ly + s * 0.15)
            ctx.stroke()
            rrect(ctx, lx - s * 0.28, ly + s * 0.15, s * 0.56, s * 0.7, s * 0.08)
            fill(ctx, hexc("2a2a2a"))
            fl = 0.85 + 0.15 * math.sin(t * 13 + seed)
            rrect(ctx, lx - s * 0.2, ly + s * 0.25, s * 0.4, s * 0.48, s * 0.06)
            fill(ctx, lin(0, ly + s * 0.25, 0, ly + s * 0.73, [(0, (1, 0.95, 0.7, 1)), (1, (1, 0.6, 0.2, fl))]))
            glow(ctx, lx, ly + s * 0.5, s * 2.2 * fl, hexc("ffc46b"), 0.35)
        if hold_flare:
            fx, fy = 0, L1 + s * 0.2
            rrect(ctx, fx - s * 0.12, fy, s * 0.24, s * 0.5, s * 0.05)
            fill(ctx, hexc("333333"))
            for k in range(14):
                kk = k / 14
                ctx.arc(fx + math.sin(t * 7 + k) * s * 0.12 * kk, fy + s * 0.5 + kk * s * 3.5 + ((t * 9) % 1) * s * 0.2, s * (0.35 - 0.2 * kk), 0, TAU)
                ctx.set_source_rgba(1, 0.25 + 0.3 * (1 - kk), 0.15, 0.85 * (1 - kk))
                ctx.fill()
            glow(ctx, fx, fy + s * 1.0, s * 6, hexc("ff3b2f"), 0.45)
        ctx.restore()
    # coat body
    ctx.move_to(x - cw * 1.05, shoulder_y + s * 0.1)
    ctx.curve_to(x - cw * 1.0, shoulder_y - s * 0.2, x + cw * 1.0, shoulder_y - s * 0.2, x + cw * 1.05, shoulder_y + s * 0.1)
    ctx.line_to(x + cw * 1.25, hip_y + s * 1.2)
    ctx.line_to(x - cw * 1.25, hip_y + s * 1.2)
    ctx.close_path()
    coat_path = ctx.copy_path()
    fill(ctx, lin(x - cw, 0, x + cw, 0, [(0, mix(c["coat"], (1, 1, 1, 1), 0.08)), (0.52, c["coat"]), (0.53, c["coat2"]), (1, c["coat2"])]))
    # rim light on the lit side + soft outline that sharpens the silhouette
    ctx.save()
    ctx.append_path(coat_path)
    ctx.clip()
    poly(ctx, [(x - cw * 1.3, shoulder_y), (x - cw * 1.0, shoulder_y), (x - cw * 1.15, hip_y + s * 1.3), (x - cw * 1.4, hip_y + s * 1.3)])
    fill(ctx, (1, 1, 1, 0.07))
    # fabric folds
    ctx.set_line_width(max(1.0, s * 0.03))
    for k, fx_ in enumerate((-0.7, -0.25, 0.3, 0.75)):
        ctx.set_source_rgba(0, 0, 0, 0.16)
        ctx.move_to(x + cw * fx_, hip_y - s * 0.2)
        ctx.curve_to(x + cw * fx_ * 1.05, hip_y + s * 0.4, x + cw * fx_ * 1.12, hip_y + s * 0.8, x + cw * fx_ * 1.2, hip_y + s * 1.2)
        ctx.stroke()
    # hem shadow
    ctx.rectangle(x - cw * 1.4, hip_y + s * 1.05, cw * 2.8, s * 0.2)
    fill(ctx, (0, 0, 0, 0.18))
    ctx.restore()
    ctx.append_path(coat_path)
    ctx.set_line_width(max(1.2, s * 0.035))
    ctx.set_source_rgba(0.02, 0.03, 0.06, 0.55)
    ctx.stroke()
    belt_y = shoulder_y + s * 2.25
    if view == "front":
        # knitted jersey collar under the coat
        ellipse(ctx, x, shoulder_y - s * 0.02, cw * 0.42, s * 0.2)
        fill(ctx, hexc("d8cfba"))
        ctx.set_line_width(max(1.0, s * 0.02))
        ctx.set_source_rgba(0, 0, 0, 0.15)
        for k in range(-3, 4):
            ctx.move_to(x + k * cw * 0.1, shoulder_y - s * 0.18)
            ctx.line_to(x + k * cw * 0.11, shoulder_y + s * 0.12)
        ctx.stroke()
        # belt with brass buckle and pocket flaps
        ctx.rectangle(x - cw * 1.12, belt_y, cw * 2.24, s * 0.22)
        fill(ctx, mix(c["coat2"], (0, 0, 0, 1), 0.35))
        rrect(ctx, x - s * 0.17, belt_y - s * 0.02, s * 0.34, s * 0.26, s * 0.04)
        ctx.set_source_rgba(*P["brass"][:3], 1)
        ctx.set_line_width(max(1.5, s * 0.05))
        ctx.stroke()
        for sx in (-1, 1):
            rrect(ctx, x + sx * cw * 0.62 - s * 0.3, belt_y + s * 0.55, s * 0.6, s * 0.2, s * 0.05)
            fill(ctx, mix(c["coat2"], (0, 0, 0, 1), 0.25))
    else:
        # back: centre seam, half-belt with two buttons, back vent, shoulder seams
        ctx.set_line_width(max(1.0, s * 0.03))
        ctx.set_source_rgba(0, 0, 0, 0.3)
        ctx.move_to(x, shoulder_y + s * 0.1)
        ctx.line_to(x, belt_y)
        ctx.move_to(x, belt_y + s * 0.22)
        ctx.line_to(x, hip_y + s * 1.2)
        for sx in (-1, 1):
            ctx.move_to(x + sx * cw * 0.35, shoulder_y - s * 0.05)
            ctx.curve_to(x + sx * cw * 0.55, shoulder_y + s * 0.5, x + sx * cw * 0.6, shoulder_y + s * 1.2, x + sx * cw * 0.55, belt_y)
        ctx.stroke()
        ctx.rectangle(x - cw * 0.62, belt_y, cw * 1.24, s * 0.22)
        fill(ctx, mix(c["coat2"], (0, 0, 0, 1), 0.3))
        for sx in (-1, 1):
            ctx.arc(x + sx * cw * 0.5, belt_y + s * 0.11, s * 0.07, 0, TAU)
            fill(ctx, P["brass"])
        poly(ctx, [(x - s * 0.04, hip_y + s * 0.6), (x + s * 0.12, hip_y + s * 1.2), (x - s * 0.04, hip_y + s * 1.2)])
        fill(ctx, (0, 0, 0, 0.3))
    if view == "front":
        # lapels + buttons
        poly(ctx, [(x - cw * 0.35, shoulder_y - s * 0.05), (x, shoulder_y + s * 0.9), (x + cw * 0.35, shoulder_y - s * 0.05)])
        fill(ctx, mix(c["coat2"], (0, 0, 0, 1), 0.3))
        for i in range(4):
            for sx in (-1, 1):
                ctx.arc(x + sx * cw * 0.28, shoulder_y + s * (1.2 + i * 0.75), s * 0.07, 0, TAU)
                fill(ctx, P["brass"])
        ctx.set_line_width(s * 0.03)
        ctx.set_source_rgba(0, 0, 0, 0.35)
        ctx.move_to(x, shoulder_y + s * 0.9)
        ctx.line_to(x, hip_y + s * 1.2)
        ctx.stroke()
    # arms (over the coat, like the reference characters)
    if view == "front":
        arm_draw(-1, 0.0, hold_lantern=lantern)
        arm_draw(1, arm, hold_flare=flare)
    else:
        arm_draw(-1, 0.0)
        arm_draw(1, 0.0, hold_lantern=lantern)
    # head
    if view == "front":
        head(ctx, c, hx, hy, hs, t, expr, look, seed)
    else:
        hw, hh = hs * 0.36, hs * 0.5
        # neck with a shadow under the skull
        ctx.rectangle(hx - hw * 0.45, hy + hh * 0.45, hw * 0.9, hh * 0.75)
        fill(ctx, lin(0, hy + hh * 0.45, 0, hy + hh * 1.2, [(0, mix(c["skin2"], (0, 0, 0, 1), 0.3)), (1, c["skin2"])]))
        # ears
        for sx in (-1, 1):
            ellipse(ctx, hx + sx * hw * 0.98, hy + hh * 0.08, hw * 0.17, hh * 0.2)
            fill(ctx, c["skin"] if sx < 0 else c["skin2"])
            ellipse(ctx, hx + sx * hw * 0.98, hy + hh * 0.08, hw * 0.08, hh * 0.11)
            fill(ctx, (0.55, 0.3, 0.25, 0.35))
        # skull with hair, tapered nape with a few strands
        ctx.move_to(hx - hw, hy - hh * 0.3)
        ctx.curve_to(hx - hw * 1.02, hy + hh * 0.3, hx - hw * 0.7, hy + hh * 0.62, hx - hw * 0.35, hy + hh * 0.68)
        ctx.line_to(hx - hw * 0.15, hy + hh * 0.58)
        ctx.line_to(hx, hy + hh * 0.7)
        ctx.line_to(hx + hw * 0.15, hy + hh * 0.58)
        ctx.line_to(hx + hw * 0.35, hy + hh * 0.68)
        ctx.curve_to(hx + hw * 0.7, hy + hh * 0.62, hx + hw * 1.02, hy + hh * 0.3, hx + hw, hy - hh * 0.3)
        ctx.curve_to(hx + hw, hy - hh * 0.95, hx - hw, hy - hh * 0.95, hx - hw, hy - hh * 0.3)
        ctx.close_path()
        fill(ctx, lin(hx - hw, 0, hx + hw, 0, [(0, mix(c["hair"], (1, 1, 1, 1), 0.08)), (0.5, c["hair"]), (1, mix(c["hair"], (0, 0, 0, 1), 0.4))]))
        ctx.set_line_width(max(1.0, hs * 0.012))
        ctx.set_source_rgba(0, 0, 0, 0.25)
        for k in range(-3, 4):
            ctx.move_to(hx + k * hw * 0.22, hy - hh * 0.4)
            ctx.curve_to(hx + k * hw * 0.24, hy, hx + k * hw * 0.2, hy + hh * 0.3, hx + k * hw * 0.16, hy + hh * 0.55)
        ctx.stroke()
        # cap: crown, band, brass badge peeking, peak visible at the front edge
        cy = hy - hh * 0.55
        ctx.move_to(hx - hw * 1.12, cy)
        ctx.curve_to(hx - hw * 1.3, cy - hh * 0.6, hx + hw * 1.3, cy - hh * 0.6, hx + hw * 1.12, cy)
        ctx.close_path()
        fill(ctx, lin(hx - hw, 0, hx + hw, 0, [(0, mix(c["cap"], (1, 1, 1, 1), 0.1)), (1, mix(c["cap"], (0, 0, 0, 1), 0.3))]))
        ctx.set_line_width(max(1.0, hs * 0.012))
        ctx.set_source_rgba(1, 1, 1, 0.08)
        ctx.move_to(hx - hw * 0.9, cy - hh * 0.2)
        ctx.curve_to(hx - hw * 0.4, cy - hh * 0.42, hx + hw * 0.4, cy - hh * 0.42, hx + hw * 0.9, cy - hh * 0.2)
        ctx.stroke()
        ctx.rectangle(hx - hw * 1.1, cy - hh * 0.04, hw * 2.2, hh * 0.13)
        fill(ctx, hexc("0c0e14"))

        # turned-up collar
        ctx.move_to(x - cw * 0.68, shoulder_y + s * 0.05)
        ctx.curve_to(x - cw * 0.62, shoulder_y - s * 0.45, x + cw * 0.62, shoulder_y - s * 0.45, x + cw * 0.68, shoulder_y + s * 0.05)
        ctx.curve_to(x + cw * 0.3, shoulder_y + s * 0.18, x - cw * 0.3, shoulder_y + s * 0.18, x - cw * 0.68, shoulder_y + s * 0.05)
        fill(ctx, lin(x - cw * 0.7, 0, x + cw * 0.7, 0, [(0, mix(c["coat"], (1, 1, 1, 1), 0.05)), (1, mix(c["coat2"], (0, 0, 0, 1), 0.3))]))
        ctx.set_line_width(max(1.0, s * 0.03))
        ctx.set_source_rgba(0, 0, 0, 0.35)
        ctx.move_to(x - cw * 0.6, shoulder_y - s * 0.12)
        ctx.curve_to(x - cw * 0.3, shoulder_y - s * 0.3, x + cw * 0.3, shoulder_y - s * 0.3, x + cw * 0.6, shoulder_y - s * 0.12)
        ctx.stroke()
    ctx.restore()


def bust(ctx, name, t, expr="scared", look=0.0, zoom=1.0):
    """Close-up portrait like the mamá reference: head + shoulders filling the frame."""
    c = CHAR[name]
    s = 760 * zoom
    x, y = W / 2, H * 0.47
    seed = sum(map(ord, name)) * 0.37
    y += math.sin(t * 2.0 + seed) * 6
    # shoulders
    ctx.move_to(-50, H + 20)
    ctx.curve_to(0, H * 0.78, W * 0.2, H * 0.74, W * 0.5, H * 0.74)
    ctx.curve_to(W * 0.8, H * 0.74, W, H * 0.78, W + 50, H + 20)
    ctx.close_path()
    fill(ctx, lin(0, 0, W, 0, [(0, mix(c["coat"], (1, 1, 1, 1), 0.06)), (0.5, c["coat"]), (0.51, c["coat2"]), (1, c["coat2"])]))
    # knitted jersey neck
    ctx.move_to(W * 0.36, H * 0.745)
    ctx.curve_to(W * 0.4, H * 0.82, W * 0.6, H * 0.82, W * 0.64, H * 0.745)
    ctx.line_to(W * 0.62, H * 0.86)
    ctx.line_to(W * 0.38, H * 0.86)
    ctx.close_path()
    fill(ctx, lin(W * 0.36, 0, W * 0.64, 0, [(0, hexc("e2d9c4")), (1, hexc("b9ae95"))]))
    ctx.set_line_width(3)
    ctx.set_source_rgba(0, 0, 0, 0.13)
    for k in range(-6, 7):
        ctx.move_to(W * 0.5 + k * W * 0.019, H * 0.76)
        ctx.line_to(W * 0.5 + k * W * 0.02, H * 0.86)
    ctx.stroke()
    # coat lapels, seams, brass buttons
    for sx in (-1, 1):
        poly(ctx, [(W * 0.5 + sx * W * 0.14, H * 0.75), (W * 0.5 + sx * W * 0.36, H * 0.79), (W * 0.5 + sx * W * 0.2, H * 0.95), (W * 0.5 + sx * W * 0.1, H * 0.86)])
        fill(ctx, mix(c["coat2"] if sx > 0 else c["coat"], (0, 0, 0, 1), 0.12))
        ctx.set_line_width(4)
        ctx.set_source_rgba(0, 0, 0, 0.35)
        poly(ctx, [(W * 0.5 + sx * W * 0.14, H * 0.75), (W * 0.5 + sx * W * 0.36, H * 0.79), (W * 0.5 + sx * W * 0.2, H * 0.95), (W * 0.5 + sx * W * 0.1, H * 0.86)])
        ctx.stroke()
        for k in range(2):
            ctx.arc(W * 0.5 + sx * W * 0.16, H * (0.92 + k * 0.05), 13, 0, TAU)
            fill(ctx, P["brass"])
            ctx.arc(W * 0.5 + sx * W * 0.16 - 4, H * (0.92 + k * 0.05) - 4, 4, 0, TAU)
            fill(ctx, (1, 1, 1, 0.5))
    # shoulder seams + rim light
    ctx.set_line_width(4)
    ctx.set_source_rgba(0, 0, 0, 0.25)
    for sx in (-1, 1):
        ctx.move_to(W * 0.5 + sx * W * 0.38, H * 0.765)
        ctx.curve_to(W * 0.5 + sx * W * 0.42, H * 0.85, W * 0.5 + sx * W * 0.44, H * 0.93, W * 0.5 + sx * W * 0.45, H)
    ctx.stroke()
    head(ctx, c, x, y, s, t, expr, look, seed)



# ------------------------------------------------------------------ scenes
def sc_island(ctx, t, o):
    sky(ctx, hexc("0f1a2c"), hexc("4a5d78"), H * 0.58)
    glow(ctx, W * 0.75, H * 0.42, 420, hexc("8fa2bf"), 0.25)
    clouds(ctx, t, 260, 8, (0.09, 0.13, 0.2, 0.9), 10, 1.3, 1.0)
    clouds(ctx, t, 520, 6, (0.18, 0.24, 0.33, 0.75), 16, 1.0, 4.0)
    sea(ctx, t, H * 0.6, [P["sea2"], P["sea1"], P["sea0"]], amp=16)
    island_mass(ctx, W * 0.5, H * 0.42, W * 1.2, t, lit=o.get("lit", False), station_scale=0.85)
    ix = W * 0.5
    # splash at rocks
    for i in range(3):
        k = (t * 0.6 + i / 3) % 1
        ctx.set_source_rgba(0.85, 0.9, 0.95, 0.5 * (1 - k))
        ellipse(ctx, W * (0.05 + 0.45 * i), H * 0.7 - k * 90, 40 + 60 * k, 20 + 40 * k)
        ctx.fill()
    sea(ctx, t + 3, H * 0.7, [P["sea1"], P["sea0"]], amp=22, bands=3, speed=1.3)
    if o.get("fg"):  # rocky shore in the foreground where a character can stand
        pts = [(-30, H * 0.8), (W * 0.12, H * 0.77), (W * 0.3, H * 0.79), (W * 0.5, H * 0.765), (W * 0.68, H * 0.79), (W * 0.88, H * 0.775), (W + 30, H * 0.8)]
        poly(ctx, pts + [(W + 30, H + 30), (-30, H + 30)])
        fill(ctx, lin(0, H * 0.76, 0, H, [(0, hexc("59606c")), (1, hexc("23262c"))]))
        poly(ctx, pts + [(W + 30, H * 0.8 + 14)] + [(x, y + 14) for x, y in reversed(pts)])
        fill(ctx, hexc("7a828f"))
        for i in range(len(pts) - 1):
            (ax, ay), (bx, by) = pts[i], pts[i + 1]
            poly(ctx, [(ax, ay), (bx, by), ((ax + bx) / 2, max(ay, by) + 70)])
            ctx.set_source_rgba(1, 1, 1, 0.05) if i % 2 else ctx.set_source_rgba(0, 0, 0, 0.18)
            ctx.fill()
        for i in range(4):
            k = (t * 0.5 + i / 4) % 1
            ctx.set_source_rgba(0.85, 0.9, 0.95, 0.45 * (1 - k))
            ellipse(ctx, W * (0.1 + 0.27 * i), H * 0.77 - k * 50, 40 + 50 * k, 14 + 22 * k)
            ctx.fill()
    if o.get("boat"):
        bx = W * 0.3 + math.sin(t * 0.5) * 10
        by = H * 0.83 + math.sin(t * 1.6) * 10
        poly(ctx, [(bx - 110, by), (bx + 110, by), (bx + 80, by + 40), (bx - 80, by + 40)])
        fill(ctx, P["wood0"])
        for k in (-1, 1):
            character(ctx, "joseph" if k < 0 else "captain", bx + k * 40, by + 5, 120, t, view="back")


def sc_harbour(ctx, t, o):
    sky(ctx, hexc("0a1322"), hexc("2c3d56"), H * 0.5)
    clouds(ctx, t, 220, 7, (0.08, 0.11, 0.17, 0.9), 14, 1.3, 2.0)
    if math.sin(t * 2.3) > 0.985:
        ctx.rectangle(0, 0, W, H)
        ctx.set_source_rgba(0.8, 0.85, 1, 0.25)
        ctx.fill()
    sea(ctx, t, H * 0.5, [P["sea2"], P["sea1"], P["sea0"]], amp=18)
    # breakwater + harbour lighthouse standing on it
    poly(ctx, [(W * 0.66, H * 0.535), (W * 0.72, H * 0.5), (W * 0.93, H * 0.5), (W * 1.02, H * 0.535)])
    fill(ctx, lin(0, H * 0.5, 0, H * 0.535, [(0, hexc("5a5e66")), (1, hexc("33363c"))]))
    # small harbour beacon on the breakwater (not the island lighthouse)
    ctx.rectangle(W * 0.8, H * 0.43, 34, H * 0.075)
    fill(ctx, lin(W * 0.8, 0, W * 0.8 + 34, 0, [(0, hexc("c74b3d")), (1, hexc("8e2f26"))]))
    ctx.rectangle(W * 0.8 - 6, H * 0.415, 46, 22)
    fill(ctx, hexc("1a1d24"))
    fl = 0.6 + 0.4 * (math.sin(t * 3.0) > 0)
    glow(ctx, W * 0.8 + 17, H * 0.425, 120 * fl, hexc("ffcf7a"), 0.5)
    # stone quay on the left with the houses standing on it
    poly(ctx, [(-20, H * 0.505), (W * 0.42, H * 0.505), (W * 0.45, H * 0.545), (-20, H * 0.56)])
    fill(ctx, lin(0, H * 0.5, 0, H * 0.56, [(0, hexc("5d6168")), (1, hexc("2f3237"))]))
    for i, (hx, hw, hh) in enumerate([(0, 170, 230), (150, 140, 200), (270, 160, 250)]):
        cottage(ctx, hx - 40, H * 0.512, hw, hh * 0.6, lit=(i != 1))
    steamship(ctx, W * 0.55, H * 0.56, 1.0, t)
    # stone pier (perspective)
    poly(ctx, [(W * 0.05, H * 0.55), (W * 0.32, H * 0.55), (W * 0.72, H), (-W * 0.1, H)])
    fill(ctx, lin(0, H * 0.6, 0, H, [(0, hexc("4c4f55")), (1, hexc("2a2c30"))]))
    ctx.set_line_width(2)
    ctx.set_source_rgba(0, 0, 0, 0.25)
    for k in range(1, 9):
        yy = H * 0.55 + (H * 0.45) * (k / 9) ** 1.4
        ctx.move_to(0, yy)
        ctx.line_to(W * 0.75, yy)
    ctx.stroke()
    poly(ctx, [(W * 0.32, H * 0.55), (W * 0.36, H * 0.55), (W * 0.82, H), (W * 0.72, H)])
    fill(ctx, hexc("1d1f23"))
    # lamp post with flickering glow
    lx, ly = W * 0.12, H * 0.74
    ctx.rectangle(lx - 6, ly - 330, 12, 330)
    fill(ctx, hexc("111318"))
    rrect(ctx, lx - 26, ly - 380, 52, 60, 8)
    fill(ctx, hexc("ffd48a"))
    fl = 0.8 + 0.2 * math.sin(t * 11) * math.sin(t * 3.7)
    glow(ctx, lx, ly - 350, 260 * fl, hexc("ffc46b"), 0.4)
    sea(ctx, t + 5, H * 0.84, [P["sea1"], P["sea0"]], amp=10, bands=2)


def sc_hill(ctx, t, o):
    sky(ctx, hexc("3c4f69"), hexc("8a9bb2"), H * 0.6)
    clouds(ctx, t, 300, 7, (0.45, 0.52, 0.62, 0.7), 12, 1.4, 3.0)
    clouds(ctx, t, 520, 5, (0.55, 0.62, 0.72, 0.6), 18, 1.0, 6.0)
    sea(ctx, t, H * 0.57, [hexc("5b708b"), hexc("3a4d66")], amp=6, bands=3)
    station(ctx, W * 0.66, H * 0.575, 600, t=t)
    ctx.move_to(-20, H * 0.6)
    ctx.curve_to(W * 0.3, H * 0.575, W * 0.7, H * 0.565, W + 20, H * 0.6)
    ctx.line_to(W + 20, H + 20)
    ctx.line_to(-20, H + 20)
    ctx.close_path()
    fill(ctx, lin(0, H * 0.5, 0, H, [(0, P["grass1"]), (1, P["grass0"])]))
    # grass tufts swaying
    rnd = np.random.default_rng(5)
    for i in range(70):
        gx, gy = rnd.uniform(0, W), rnd.uniform(H * 0.6, H)
        sz = 18 + 40 * (gy - H * 0.6) / (H * 0.4)
        bend = math.sin(t * 1.8 + gx * 0.01) * sz * 0.4
        ctx.move_to(gx - sz * 0.2, gy)
        ctx.curve_to(gx, gy - sz * 0.5, gx + bend * 0.5, gy - sz * 0.8, gx + bend, gy - sz)
        ctx.curve_to(gx + bend * 0.3, gy - sz * 0.6, gx + sz * 0.1, gy - sz * 0.3, gx + sz * 0.2, gy)
        fill(ctx, (*P["grass0"][:3], 0.9) if i % 2 else (*mix(P["grass1"], (1, 1, 1, 1), 0.1)[:3], 0.9))


def sc_deck(ctx, t, o):
    if o.get("no_island") and not o.get("night"):
        _overcast(ctx, t, 0.5)
    else:
        sky(ctx, hexc("060b14"), hexc("1d2b40"), H * 0.55)
        glow(ctx, W * 0.3, H * 0.18, 260, hexc("cfd8e6"), 0.35)
        ctx.arc(W * 0.3, H * 0.18, 55, 0, TAU)
        fill(ctx, hexc("dfe6ef"))
        clouds(ctx, t, 230, 7, (0.06, 0.09, 0.14, 0.92), 14, 1.2, 7.0)
    roll = math.sin(t * 0.9) * 0.025
    ctx.save()
    ctx.translate(W / 2, H * 0.55)
    ctx.rotate(roll)
    ctx.translate(-W / 2, -H * 0.55)
    sea(ctx, t, H * 0.5, [hexc("4a6580"), hexc("2c4560"), hexc("162638")] if (o.get("no_island") and not o.get("night")) else [hexc("22374f"), hexc("13233a"), hexc("08111e")], amp=16)
    if not o.get("no_island"):
        island_mass(ctx, W * 0.66, H * 0.462, W * 0.42, t, lit=False)
    if o.get("ship_far"):
        brig(ctx, W * 0.7, H * 0.5, 0.25, t)
    if o.get("rk_far"):
        poly(ctx, [(W * 0.35, H * 0.5 + 2), (W * 0.45, H * 0.5 - 14), (W * 0.95, H * 0.5 - 16), (W * 1.05, H * 0.5 + 2)])
        fill(ctx, hexc("1a261f") if o.get("night") else hexc("3b5a3f"))
        treeline(ctx, H * 0.5 - 8, t, n=22, hmin=30, hmax=60, col=hexc("142019") if o.get("night") else hexc("2f4a33"), seed=3, x0=W * 0.42, x1=W * 1.02)
    ctx.restore()
    # deck + railing (foreground, rolls a bit more)
    ctx.save()
    ctx.translate(W / 2, H)
    ctx.rotate(roll * 1.5)
    ctx.translate(-W / 2, -H)
    poly(ctx, [(-100, H * 0.78), (W + 100, H * 0.74), (W + 100, H + 50), (-100, H + 50)])
    fill(ctx, lin(0, H * 0.74, 0, H, [(0, P["wood1"]), (1, P["wood0"])]))
    ctx.set_source_rgba(0, 0, 0, 0.3)
    ctx.set_line_width(3)
    for k in range(8):
        ctx.move_to(W * 0.5 + (k - 4) * 60, H * 0.76)
        ctx.line_to(W * 0.5 + (k - 4) * 260, H + 50)
    ctx.stroke()
    ctx.rectangle(-100, H * 0.66, W + 200, 22)
    fill(ctx, hexc("3a2617"))
    for k in range(9):
        ctx.rectangle(k * 135 - 10, H * 0.66, 16, H * 0.12)
        fill(ctx, hexc("2c1c11"))
    ctx.restore()


def sc_jetty(ctx, t, o):
    sky(ctx, hexc("59677c"), hexc("9aa6b6"), H * 0.5)
    clouds(ctx, t, 200, 7, (0.45, 0.5, 0.58, 0.7), 10, 1.4, 9.0)
    sea(ctx, t, H * 0.62, [hexc("3d5068"), hexc("26364a"), hexc("162232")], amp=14)
    # cliff
    pts = [(W * 0.25, H * 0.62), (W * 0.3, H * 0.4), (W * 0.42, H * 0.22), (W * 0.58, H * 0.08), (W * 0.8, H * 0.02), (W + 30, H * 0.0)]
    poly(ctx, pts + [(W + 30, H * 0.75), (W * 0.25, H * 0.75)])
    fill(ctx, lin(W * 0.25, 0, W, 0, [(0, hexc("5a606a")), (1, hexc("2e3238"))]))
    rnd = np.random.default_rng(8)
    for i in range(26):
        cx, cy = rnd.uniform(W * 0.32, W), rnd.uniform(H * 0.05, H * 0.7)
        r = rnd.uniform(40, 120)
        poly(ctx, [(cx - r, cy), (cx - r * 0.3, cy - r * 0.8), (cx + r * 0.6, cy - r * 0.5), (cx + r, cy + r * 0.2), (cx, cy + r * 0.6)])
        ctx.set_source_rgba(1, 1, 1, 0.06) if i % 2 else ctx.set_source_rgba(0, 0, 0, 0.12)
        ctx.fill()
    # switchback stone staircase carved into the cliff
    flights = [((W * 0.44, H * 0.705), (W * 0.80, H * 0.585)), ((W * 0.80, H * 0.585), (W * 0.52, H * 0.455)),
               ((W * 0.52, H * 0.455), (W * 0.84, H * 0.33)), ((W * 0.84, H * 0.33), (W * 0.6, H * 0.205)),
               ((W * 0.6, H * 0.205), (W * 0.88, H * 0.09))]
    th = 46  # stair width as seen from the side
    for (ax, ay), (bx, by) in flights:
        # retaining wall / carved shadow under the flight
        poly(ctx, [(ax, ay), (bx, by), (bx, by + th + 30), (ax, ay + th + 30)])
        fill(ctx, lin(0, min(ay, by), 0, max(ay, by) + th + 30, [(0, hexc("3c4048")), (1, hexc("23262b"))]))
        n = max(4, int(math.hypot(bx - ax, by - ay) / 26))
        for k in range(n):
            u0, u1 = k / n, (k + 1) / n
            x0, y0 = ax + (bx - ax) * u0, ay + (by - ay) * u0
            x1, y1 = ax + (bx - ax) * u1, ay + (by - ay) * u1
            # stepped profile: tread (light, flat) then riser (darker, vertical)
            up = y1 < y0
            ty = min(y0, y1)
            poly(ctx, [(x0, ty), (x1, ty), (x1, ty + th * 0.55), (x0, ty + th * 0.55)])
            fill(ctx, hexc("b9bcc2") if k % 2 == 0 else hexc("aeb2b9"))
            poly(ctx, [(x0, ty + th * 0.55), (x1, ty + th * 0.55), (x1, max(y0, y1) + th), (x0, max(y0, y1) + th)])
            fill(ctx, hexc("7d8189"))
            ctx.set_line_width(2)
            ctx.set_source_rgba(0.25, 0.26, 0.3, 0.8)
            ctx.move_to(x1 if up else x0, ty)
            ctx.line_to(x1 if up else x0, max(y0, y1) + th)
            ctx.stroke()
        # landing at the end of the flight
        rrect(ctx, bx - 40, by - 8, 80, th + 16, 6)
        fill(ctx, hexc("a7abb2"))
        # iron railing on the sea side
        ctx.set_line_width(4)
        ctx.set_source_rgba(0.1, 0.1, 0.12, 1)
        m = max(3, int(math.hypot(bx - ax, by - ay) / 70))
        for k in range(m + 1):
            px, py = ax + (bx - ax) * k / m, ay + (by - ay) * k / m
            ctx.move_to(px, py)
            ctx.line_to(px, py - 48)
        ctx.move_to(ax, ay - 48)
        ctx.line_to(bx, by - 48)
        ctx.stroke()
    # jetty block + empty flagpole
    poly(ctx, [(W * 0.0, H * 0.74), (W * 0.62, H * 0.7), (W * 0.7, H * 0.8), (W * 0.0, H * 0.86)])
    fill(ctx, hexc("8e9196"))
    poly(ctx, [(W * 0.0, H * 0.86), (W * 0.7, H * 0.8), (W * 0.7, H * 0.86), (W * 0.0, H * 0.94)])
    fill(ctx, hexc("5d6066"))
    ctx.rectangle(W * 0.3, H * 0.42, 8, H * 0.31)
    fill(ctx, hexc("c9ccd1"))
    ctx.arc(W * 0.3 + 4, H * 0.42, 10, 0, TAU)
    fill(ctx, hexc("c9ccd1"))
    sea(ctx, t + 2, H * 0.88, [hexc("26364a"), hexc("101a26")], amp=16, bands=2, speed=1.4)
    for i in range(3):
        k = (t * 0.7 + i / 3) % 1
        ctx.set_source_rgba(0.9, 0.93, 0.96, 0.5 * (1 - k))
        ellipse(ctx, W * (0.1 + 0.25 * i), H * 0.88 - k * 70, 50 + 50 * k, 18 + 30 * k)
        ctx.fill()


def sc_kitchen(ctx, t, o):
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, W, 0, [(0, hexc("3e4b5e")), (1, hexc("2a3342"))]))
    # floor
    poly(ctx, [(0, H * 0.62), (W, H * 0.62), (W, H), (0, H)])
    fill(ctx, lin(0, H * 0.62, 0, H, [(0, hexc("4a3a2e")), (1, hexc("2b211a"))]))
    ctx.set_source_rgba(0, 0, 0, 0.2)
    ctx.set_line_width(3)
    for k in range(10):
        ctx.move_to(W * 0.5 + (k - 5) * 40, H * 0.62)
        ctx.line_to(W * 0.5 + (k - 5) * 240, H)
    ctx.stroke()
    # window with stormy sea
    wx, wy, ww, wh = W * 0.12, H * 0.16, 300, 380
    ctx.rectangle(wx - 18, wy - 18, ww + 36, wh + 36)
    fill(ctx, P["wood0"])
    ctx.save()
    ctx.rectangle(wx, wy, ww, wh)
    ctx.clip()
    ctx.translate(wx, wy)
    ctx.scale(ww / W, wh / H)
    sky(ctx, hexc("1a2638"), hexc("56677f"), H * 0.55)
    clouds(ctx, t, 300, 6, (0.12, 0.16, 0.24, 0.9), 30, 1.2, 2.0)
    sea(ctx, t, H * 0.55, [P["sea2"], P["sea0"]], amp=30, bands=3)
    ctx.restore()
    ctx.set_source_rgba(*P["wood0"])
    ctx.set_line_width(14)
    ctx.move_to(wx + ww / 2, wy)
    ctx.line_to(wx + ww / 2, wy + wh)
    ctx.move_to(wx, wy + wh / 2)
    ctx.line_to(wx + ww, wy + wh / 2)
    ctx.stroke()
    # stove: fire went out, charred logs, a thin thread of smoke still rising
    sx, sy = W * 0.06, H * 0.51
    ctx.rectangle(sx + 120, sy - 460, 60, 460)
    fill(ctx, lin(sx + 120, 0, sx + 180, 0, [(0, hexc("2a2d32")), (1, hexc("15171a"))]))
    rrect(ctx, sx, sy, 300, 260, 14)
    fill(ctx, lin(sx, 0, sx + 300, 0, [(0, hexc("3a3f46")), (1, hexc("181a1e"))]))
    rrect(ctx, sx - 10, sy - 12, 320, 24, 6)
    fill(ctx, hexc("2a2e34"))
    for k in (0, 1):
        rrect(ctx, sx + 30 + k * 220, sy + 255, 20, 30, 4)
        fill(ctx, hexc("101114"))
    fbx, fby, fbw, fbh = sx + 40, sy + 100, 220, 120
    rrect(ctx, fbx, fby, fbw, fbh, 10)
    fill(ctx, hexc("0a0b0d"))
    for i, (lx, ly, lw, ang) in enumerate([(fbx + 40, fby + 88, 130, -0.12), (fbx + 70, fby + 72, 120, 0.18), (fbx + 30, fby + 100, 150, 0.02)]):
        ctx.save()
        ctx.translate(lx + lw / 2, ly)
        ctx.rotate(ang)
        rrect(ctx, -lw / 2, -12, lw, 24, 12)
        fill(ctx, lin(0, -12, 0, 12, [(0, hexc("4a3a30")), (1, hexc("1c1512"))]))
        ellipse(ctx, lw / 2 - 4, 0, 9, 11)
        fill(ctx, hexc("6b5a4e"))
        ctx.set_source_rgba(0.55, 0.55, 0.55, 0.5)
        ellipse(ctx, -lw * 0.15, -8, lw * 0.25, 5)
        ctx.fill()
        ctx.restore()
    ellipse(ctx, fbx + fbw / 2, fby + fbh - 8, fbw * 0.42, 10)
    fill(ctx, (0.6, 0.6, 0.6, 0.45))
    for i in range(7):
        k = ((t * 0.18 + i / 7) % 1.0)
        ctx.set_source_rgba(0.75, 0.78, 0.82, 0.22 * (1 - k) * min(1, k * 5))
        ellipse(ctx, fbx + fbw * 0.55 + math.sin(t * 1.3 + i) * 18 + k * 30, fby + 60 - k * 260, 14 + 30 * k, 10 + 18 * k)
        ctx.fill()
    # wall clock (stopped) -- kept still on purpose
    cx, cy, r = W * 0.72, H * 0.2, 95
    ctx.arc(cx, cy, r + 14, 0, TAU)
    fill(ctx, P["wood1"])
    ctx.arc(cx, cy, r, 0, TAU)
    fill(ctx, hexc("efe6d2"))
    ctx.set_source_rgba(0.1, 0.1, 0.1, 1)
    for k in range(12):
        a = k / 12 * TAU
        ctx.move_to(cx + math.cos(a) * r * 0.8, cy + math.sin(a) * r * 0.8)
        ctx.line_to(cx + math.cos(a) * r * 0.92, cy + math.sin(a) * r * 0.92)
    ctx.set_line_width(4)
    ctx.stroke()
    ctx.set_line_width(7)
    ctx.move_to(cx, cy)
    ctx.line_to(cx + math.cos(-TAU / 4 + 4.33 / 12 * TAU) * r * 0.5, cy + math.sin(-TAU / 4 + 4.33 / 12 * TAU) * r * 0.5)
    ctx.stroke()
    ctx.set_line_width(5)
    ctx.move_to(cx, cy)
    ctx.line_to(cx + math.cos(-TAU / 4 + 20 / 60 * TAU) * r * 0.78, cy + math.sin(-TAU / 4 + 20 / 60 * TAU) * r * 0.78)
    ctx.stroke()
    # table with three plates
    tx, ty = W * 0.42, H * 0.6
    poly(ctx, [(tx, ty), (tx + 560, ty - 40), (tx + 640, ty + 90), (tx + 40, ty + 140)])
    fill(ctx, lin(tx, ty, tx + 600, ty + 100, [(0, P["wood1"]), (1, P["wood0"])]))
    for lx, ly in [(tx + 60, ty + 140), (tx + 600, ty + 85), (tx + 520, ty - 30)]:
        ctx.rectangle(lx - 12, ly, 24, 260)
        fill(ctx, hexc("3b2718"))
    for j, (px, py) in enumerate([(tx + 170, ty + 50), (tx + 330, ty + 30), (tx + 480, ty + 5)]):
        ellipse(ctx, px, py + 4, 74, 28)
        fill(ctx, (0, 0, 0, 0.25))
        ellipse(ctx, px, py, 72, 27)
        fill(ctx, hexc("ecebe6"))
        ellipse(ctx, px, py, 52, 19)
        fill(ctx, hexc("dcdad3"))
        # salad: lettuce leaves, tomato slices, onion rings (half eaten: one plate emptier)
        leaves = 6 if j != 1 else 3
        for q in range(leaves):
            a_ = q / leaves * TAU + j
            ellipse(ctx, px + math.cos(a_) * 22, py + math.sin(a_) * 7, 20, 9)
            fill(ctx, hexc("6aa84f") if q % 2 else hexc("8cc56a"))
        for q in range(3 if j != 1 else 1):
            tx2, ty2 = px - 16 + q * 15, py - 3 + (q % 2) * 6
            ellipse(ctx, tx2, ty2, 10, 5.5)
            fill(ctx, hexc("d9412f"))
            ellipse(ctx, tx2, ty2, 6, 3.2)
            fill(ctx, hexc("f0816e"))
        ctx.set_line_width(2.2)
        for q in range(2):
            ctx.set_source_rgba(0.86, 0.75, 0.88, 1)
            ellipse(ctx, px + 14 - q * 26, py + 2 + q * 3, 9, 4)
            ctx.stroke()
        ctx.set_line_width(3)
        ctx.set_source_rgba(0.7, 0.72, 0.75, 1)
        ctx.move_to(px + 60, py + 14)
        ctx.line_to(px + 92, py - 4)
        ctx.stroke()
    # chair knocked over: lying on its back, legs toward the viewer
    cx2, cy2 = W * 0.2, H * 0.83
    ellipse(ctx, cx2 + 40, cy2 + 70, 190, 26)
    fill(ctx, (0, 0, 0, 0.3))
    wood_l, wood_d = hexc("8a5d3c"), hexc("5a3b28")
    # backrest flat on the floor
    poly(ctx, [(cx2 - 170, cy2 + 40), (cx2 + 10, cy2 + 10), (cx2 + 30, cy2 + 52), (cx2 - 150, cy2 + 82)])
    fill(ctx, wood_d)
    for k in range(3):
        f = 0.25 + k * 0.25
        x0 = cx2 - 170 + 180 * f
        poly(ctx, [(x0 - 6, cy2 + 40 - 30 * f), (x0 + 8, cy2 + 40 - 30 * f), (x0 + 28, cy2 + 82 - 30 * f), (x0 + 14, cy2 + 82 - 30 * f)])
        fill(ctx, wood_l)
    # seat standing up vertically
    poly(ctx, [(cx2 + 10, cy2 + 10), (cx2 + 30, cy2 + 52), (cx2 + 34, cy2 - 120), (cx2 + 14, cy2 - 150)])
    fill(ctx, lin(cx2, 0, cx2 + 40, 0, [(0, wood_l), (1, wood_d)]))
    # four legs sticking out toward the viewer
    for (lx, ly) in [(cx2 + 24, cy2 + 40), (cx2 + 30, cy2 - 105), (cx2 + 18, cy2 + 25), (cx2 + 22, cy2 - 130)]:
        rrect(ctx, lx, ly - 9, 150, 18, 6)
        fill(ctx, lin(0, ly - 9, 0, ly + 9, [(0, wood_l), (1, wood_d)]))
    ctx.set_line_width(8)
    ctx.set_source_rgba(*wood_d)
    ctx.move_to(cx2 + 120, cy2 + 40)
    ctx.line_to(cx2 + 125, cy2 - 105)
    ctx.stroke()
    # cold blue light from the window
    poly(ctx, [(wx, wy), (wx + ww, wy), (wx + ww + 500, H * 0.9), (wx + 100, H * 0.95)])
    fill(ctx, lin(0, wy, 0, H, [(0, (0.6, 0.75, 0.95, 0.12)), (1, (0.6, 0.75, 0.95, 0.0))]))


def sc_tower(ctx, t, o):
    sky(ctx, hexc("05080f"), hexc("1f2c42"), H)
    clouds(ctx, t, 140, 8, (0.08, 0.11, 0.17, 0.9), 22, 1.4, 11.0)
    clouds(ctx, t, 560, 6, (0.12, 0.16, 0.24, 0.7), 30, 1.1, 13.0)
    # tower seen from below, converging toward the top
    poly(ctx, [(W * 0.1, H + 20), (W * 0.9, H + 20), (W * 0.64, H * 0.42), (W * 0.36, H * 0.42)])
    fill(ctx, lin(W * 0.1, 0, W * 0.9, 0, [(0, P["white0"]), (0.55, P["white0"]), (0.56, P["white1"]), (1, hexc("7c8593"))]))
    rrect(ctx, W * 0.47, H * 0.62, 56, 90, 8)
    fill(ctx, hexc("ffcf7a") if o.get("window_lit", True) else hexc("1a1f28"))
    if o.get("window_lit", True):
        glow(ctx, W * 0.47 + 28, H * 0.62 + 45, 160, hexc("ffc46b"), 0.3)
    # gallery floor + railing
    poly(ctx, [(W * 0.24, H * 0.43), (W * 0.76, H * 0.43), (W * 0.72, H * 0.4), (W * 0.28, H * 0.4)])
    fill(ctx, P["night0"])
    ctx.set_line_width(5)
    ctx.set_source_rgba(*P["night0"])
    for k in range(13):
        xx = W * 0.25 + k * W * 0.5 / 12
        ctx.move_to(xx, H * 0.405)
        ctx.line_to(xx, H * 0.35)
    ctx.move_to(W * 0.25, H * 0.35)
    ctx.line_to(W * 0.75, H * 0.35)
    ctx.stroke()
    # lantern room (dark glass), a shadow moves inside
    ctx.rectangle(W * 0.33, H * 0.25, W * 0.34, H * 0.15)
    fill(ctx, lin(W * 0.33, 0, W * 0.67, 0, [(0, hexc("3a4a60")), (1, hexc("1a2230"))]))
    if o.get("shadow", True):
        sxp = W * 0.33 + (0.5 + 0.5 * math.sin(t * 0.7)) * W * 0.34
        ctx.save()
        ctx.rectangle(W * 0.33, H * 0.25, W * 0.34, H * 0.15)
        ctx.clip()
        ellipse(ctx, sxp, H * 0.33, 45, 120)
        fill(ctx, (0, 0, 0, 0.8))
        ellipse(ctx, sxp, H * 0.27, 30, 34)
        fill(ctx, (0, 0, 0, 0.8))
        ctx.restore()
    ctx.set_source_rgba(*P["night0"])
    ctx.set_line_width(7)
    for k in range(5):
        xx = W * 0.33 + k * W * 0.34 / 4
        ctx.move_to(xx, H * 0.25)
        ctx.line_to(xx, H * 0.4)
    ctx.stroke()
    poly(ctx, [(W * 0.3, H * 0.25), (W * 0.7, H * 0.25), (W * 0.5, H * 0.17)])
    fill(ctx, P["night0"])
    ctx.arc(W * 0.5, H * 0.165, 14, 0, TAU)
    fill(ctx, P["night0"])


def sc_gate(ctx, t, o):
    sky(ctx, hexc("1b2638"), hexc("4d5d75"), H * 0.5)
    clouds(ctx, t, 220, 7, (0.13, 0.17, 0.25, 0.85), 12, 1.3, 14.0)
    station(ctx, W * 0.8, H * 0.69, 960, t=t)
    # ground
    ctx.rectangle(0, H * 0.66, W, H * 0.34)
    fill(ctx, lin(0, H * 0.66, 0, H, [(0, hexc("3f4a3a")), (1, hexc("1e241c"))]))
    # stone wall
    ctx.rectangle(0, H * 0.7, W, H * 0.12)
    fill(ctx, lin(0, H * 0.7, 0, H * 0.82, [(0, hexc("7a7d83")), (1, hexc("4f5258"))]))
    ctx.set_source_rgba(0, 0, 0, 0.25)
    ctx.set_line_width(3)
    for r in range(4):
        y = H * 0.7 + r * H * 0.03
        ctx.move_to(0, y)
        ctx.line_to(W, y)
        for k in range(12):
            x = (k * 110 + (55 if r % 2 else 0)) % W
            ctx.move_to(x, y)
            ctx.line_to(x, y + H * 0.03)
    ctx.stroke()
    # iron gate
    gx0, gx1 = W * 0.3, W * 0.7
    ctx.rectangle(gx0 - 30, H * 0.55, 30, H * 0.3)
    ctx.rectangle(gx1, H * 0.55, 30, H * 0.3)
    fill(ctx, hexc("6b6e74"))
    ctx.set_source_rgba(0.05, 0.05, 0.07, 1)
    ctx.set_line_width(9)
    for k in range(11):
        x = gx0 + k * (gx1 - gx0) / 10
        ctx.move_to(x, H * 0.84)
        ctx.line_to(x, H * 0.6)
    ctx.move_to(gx0, H * 0.62)
    ctx.line_to(gx1, H * 0.62)
    ctx.move_to(gx0, H * 0.8)
    ctx.line_to(gx1, H * 0.8)
    ctx.stroke()
    for k in range(11):
        x = gx0 + k * (gx1 - gx0) / 10
        poly(ctx, [(x - 9, H * 0.6), (x, H * 0.585), (x + 9, H * 0.6)])
        fill(ctx, (0.05, 0.05, 0.07, 1))


def sc_black(ctx, t, o):
    ctx.rectangle(0, 0, W, H)
    fill(ctx, hexc("06080c"))


# ------------------------------------------------------------------ part 2 scenes
def _text(ctx, txt, x, y, size, col, font="Caveat", italic=False, rot=0.0, bold=False):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(rot)
    ctx.select_font_face(font, cairo.FONT_SLANT_ITALIC if italic else cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)
    ctx.set_source_rgba(*col)
    ctx.move_to(0, 0)
    ctx.show_text(txt)
    ctx.restore()


def sc_stair(ctx, t, o):
    """Inside the tower: iron spiral staircase around a central column, rising into darkness."""
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, 0, H, [(0, hexc("05070b")), (0.45, hexc("1c2330")), (1, hexc("343c49"))]))
    # curved wall shading (cylinder) + mortar rings
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, W, 0, [(0, (0, 0, 0, 0.55)), (0.3, (0, 0, 0, 0.0)), (0.7, (0, 0, 0, 0.0)), (1, (0, 0, 0, 0.6))]))
    ctx.set_line_width(2.5)
    for k in range(26):
        y = H * 1.02 - k * 78
        a = max(0.0, 0.16 - k * 0.005)
        ctx.set_source_rgba(0, 0, 0, a)
        ctx.move_to(-20, y)
        ctx.curve_to(W * 0.3, y + 34, W * 0.7, y + 34, W + 20, y)
        ctx.stroke()
    # narrow slit window with cold light
    wx, wy = W * 0.8, H * 0.42
    rrect(ctx, wx, wy, 46, 190, 20)
    fill(ctx, lin(0, wy, 0, wy + 190, [(0, hexc("8fa7c6")), (1, hexc("4d6584"))]))
    poly(ctx, [(wx, wy), (wx + 46, wy), (wx - 160, wy + 760), (wx - 420, wy + 700)])
    fill(ctx, lin(wx, wy, wx - 300, wy + 700, [(0, (0.6, 0.72, 0.9, 0.16)), (1, (0.6, 0.72, 0.9, 0.0))]))
    cx = W * 0.5
    N = 24
    R = W * 0.42
    ellipse(ctx, cx, H * 0.985, W * 0.62, 90)
    fill(ctx, lin(0, H * 0.94, 0, H, [(0, hexc("3e4652")), (1, hexc("1c2027"))]))
    steps = []
    for i in range(N):
        a = i * 0.62
        y = H * 1.0 - i * H * 0.052
        sc = 1.0 - i * 0.018
        steps.append((math.cos(a), a, y, sc, i))
    def draw_step(c, a, y, sc, i):
        r = R * sc
        x_out = cx + math.sin(a) * r
        th = 34 * sc
        dark = 0.45 + 0.55 * (c * 0.5 + 0.5)
        fade = max(0.0, 1 - i / N * 1.05)
        col = mix(hexc("15181d"), hexc("8a95a3"), dark * fade)
        poly(ctx, [(cx, y - 14 * sc), (x_out, y - th * 0.4), (x_out, y + th * 0.6), (cx, y + 14 * sc)])
        fill(ctx, col)
        # tread highlight
        ctx.set_source_rgba(0.9, 0.93, 0.97, 0.55 * dark * fade)
        ctx.set_line_width(4 * sc)
        ctx.move_to(cx, y - 14 * sc)
        ctx.line_to(x_out, y - th * 0.4)
        ctx.stroke()
        # baluster + rail post
        ctx.set_source_rgba(*mix(hexc("0c0e12"), hexc("3a414b"), dark * fade)[:3], 1)
        ctx.set_line_width(5 * sc)
        ctx.move_to(x_out, y - th * 0.4)
        ctx.line_to(x_out, y - 120 * sc)
        ctx.stroke()
        return (x_out, y - 120 * sc)
    back = [s for s in steps if s[0] < 0]
    front = [s for s in steps if s[0] >= 0]
    rail_pts = {}
    for c, a, y, sc, i in back:
        rail_pts[i] = draw_step(c, a, y, sc, i)
    # central column
    ctx.rectangle(cx - 34, -10, 68, H + 20)
    fill(ctx, lin(cx - 34, 0, cx + 34, 0, [(0, hexc("2b3039")), (0.4, hexc("6c7480")), (1, hexc("1d2128"))]))
    ctx.rectangle(cx - 34, -10, 68, H * 0.45)
    fill(ctx, lin(0, 0, 0, H * 0.45, [(0, (0.02, 0.03, 0.05, 1)), (1, (0.02, 0.03, 0.05, 0))]))
    for c, a, y, sc, i in front:
        rail_pts[i] = draw_step(c, a, y, sc, i)
    # handrail following the outer edge
    ctx.set_line_width(7)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for i in range(N - 1):
        (x0, y0), (x1, y1) = rail_pts[i], rail_pts[i + 1]
        fade = max(0.0, 1 - i / N * 1.15)
        ctx.set_source_rgba(0.62, 0.68, 0.76, fade * 0.9)
        ctx.move_to(x0, y0)
        ctx.line_to(x1, y1)
        ctx.stroke()
    # darkness above
    ctx.rectangle(0, 0, W, H * 0.3)
    fill(ctx, lin(0, 0, 0, H * 0.3, [(0, (0.01, 0.01, 0.02, 1)), (1, (0.01, 0.01, 0.02, 0))]))
    # dust motes in the cold light
    rnd = np.random.default_rng(5)
    for k in range(40):
        px = (rnd.random() * W * 0.6 + W * 0.3 + math.sin(t * 0.4 + k) * 30)
        py = (rnd.random() * H + t * 18 * (0.3 + rnd.random())) % H
        ctx.arc(px, py, 1.5 + rnd.random() * 2.5, 0, TAU)
        ctx.set_source_rgba(0.85, 0.9, 1, 0.15 + 0.2 * rnd.random())
        ctx.fill()


def sc_lamp(ctx, t, o):
    """Inside the lantern room: windows all round onto the storm, the big brass-and-glass lens, one window pane banging."""
    # storm outside
    sky(ctx, hexc("05080f"), hexc("243246"), H * 0.7)
    clouds(ctx, t, 260, 8, (0.1, 0.13, 0.2, 0.9), 40, 1.4, 21.0)
    clouds(ctx, t, 700, 6, (0.14, 0.18, 0.26, 0.8), 55, 1.2, 23.0)
    sea(ctx, t, H * 0.72, [P["sea1"], P["sea0"]], amp=22, bands=4, speed=1.5)
    # rain streaks
    ctx.set_line_width(2)
    rnd = np.random.default_rng(8)
    for k in range(90):
        x = (rnd.random() * W * 1.3 - t * 260 * (0.8 + rnd.random() * 0.4)) % (W * 1.3) - W * 0.15
        y = (rnd.random() * H + t * 1400 * (0.7 + rnd.random() * 0.5)) % H
        ctx.set_source_rgba(0.75, 0.82, 0.95, 0.25)
        ctx.move_to(x, y)
        ctx.line_to(x - 18, y + 60)
        ctx.stroke()
    # window frame: mullions and sill
    ctx.set_source_rgba(*hexc("0d1016")[:3], 1)
    for k in range(6):
        x = k * W / 5
        ctx.rectangle(x - 14, 0, 28, H * 0.78)
    ctx.fill()
    ctx.rectangle(0, H * 0.06, W, 22)
    ctx.rectangle(0, H * 0.44, W, 18)
    ctx.fill()
    # glass sheen
    for k in range(5):
        x = k * W / 5
        poly(ctx, [(x + 40, 0), (x + 90, 0), (x + 20, H * 0.78), (x - 30, H * 0.78)])
        fill(ctx, (0.8, 0.88, 1, 0.04))
    # the broken pane (top right), swinging and banging
    hx, hy, pw, ph = W * 0.2 + 14, H * 0.06 + 22, W / 5 - 28, H * 0.44 - H * 0.06 - 22
    open_k = 0.45 + 0.35 * math.sin(t * 2.3)
    ctx.rectangle(hx, hy, pw, ph)
    fill(ctx, (0.01, 0.015, 0.03, 0.9))
    w2 = pw * (1 - open_k)
    poly(ctx, [(hx, hy), (hx + w2, hy - 30 * open_k), (hx + w2, hy + ph + 30 * open_k), (hx, hy + ph)])
    fill(ctx, (0.72, 0.8, 0.94, 0.7))
    ctx.set_source_rgba(0.05, 0.06, 0.08, 1)
    ctx.set_line_width(14)
    poly(ctx, [(hx, hy), (hx + w2, hy - 30 * open_k), (hx + w2, hy + ph + 30 * open_k), (hx, hy + ph)])
    ctx.stroke()
    # crack lines on the pane
    ctx.set_line_width(4)
    ctx.set_source_rgba(0.9, 0.95, 1, 0.5)
    for (a, b) in [((0.2, 0.3), (0.6, 0.1)), ((0.2, 0.3), (0.7, 0.55)), ((0.2, 0.3), (0.1, 0.8))]:
        ctx.move_to(hx + w2 * a[0], hy + ph * a[1])
        ctx.line_to(hx + w2 * b[0], hy + ph * b[1])
    ctx.stroke()
    # floor of the lantern room
    poly(ctx, [(0, H * 0.78), (W, H * 0.78), (W, H), (0, H)])
    fill(ctx, lin(0, H * 0.78, 0, H, [(0, hexc("2b2f36")), (1, hexc("121418"))]))
    ctx.set_source_rgba(0, 0, 0, 0.3)
    ctx.set_line_width(3)
    for k in range(9):
        ctx.move_to(W * 0.5 + (k - 4) * 60, H * 0.78)
        ctx.line_to(W * 0.5 + (k - 4) * 300, H)
    ctx.stroke()
    # pedestal
    cx = W * 0.5
    poly(ctx, [(cx - 170, H * 0.78), (cx + 170, H * 0.78), (cx + 230, H * 0.95), (cx - 230, H * 0.95)])
    fill(ctx, lin(cx - 230, 0, cx + 230, 0, [(0, hexc("2c3a2f")), (0.5, hexc("4a5e4d")), (1, hexc("1c241e"))]))
    ellipse(ctx, cx, H * 0.78, 175, 28)
    fill(ctx, hexc("5c705f"))
    # the lens: stacked glass bands and brass rings (beehive)
    top, bot = H * 0.3, H * 0.76
    n = 13
    for k in range(n):
        f = k / (n - 1)
        y = top + (bot - top) * f
        wdt = 230 * math.sin(0.25 + f * 2.65) + 40
        hgt = (bot - top) / n
        rrect(ctx, cx - wdt, y, wdt * 2, hgt * 0.78, 10)
        fill(ctx, lin(cx - wdt, 0, cx + wdt, 0, [(0, (0.55, 0.7, 0.75, 0.55)), (0.45, (0.9, 0.97, 1, 0.75)),
                                                (0.55, (0.6, 0.78, 0.82, 0.6)), (1, (0.3, 0.42, 0.48, 0.6))]))
        ctx.rectangle(cx - wdt, y + hgt * 0.78, wdt * 2, hgt * 0.22)
        fill(ctx, P["brass"])
    # vertical brass ribs
    ctx.set_source_rgba(*mix(P["brass"], (0, 0, 0, 1), 0.25)[:3], 1)
    ctx.set_line_width(8)
    for sx in (-0.55, 0, 0.55):
        ctx.move_to(cx + sx * 200, top)
        ctx.line_to(cx + sx * 260, bot)
    ctx.stroke()
    # moving glints
    for k in range(3):
        gy = top + ((t * 0.12 + k / 3) % 1) * (bot - top)
        glow(ctx, cx - 60 + k * 50, gy, 70, hexc("ffffff"), 0.25)
    # the lamp inside: brass burner with clean wicks, unlit
    rrect(ctx, cx - 50, H * 0.5, 100, 70, 14)
    fill(ctx, lin(cx - 50, 0, cx + 50, 0, [(0, hexc("f0c76a")), (1, hexc("8c6a25"))]))
    for k in range(3):
        rrect(ctx, cx - 30 + k * 22, H * 0.485, 14, 22, 4)
        fill(ctx, hexc("f2ede2"))
    if o.get("lit"):
        fl = 1 + 0.08 * math.sin(t * 12)
        for k in range(3):
            ellipse(ctx, cx - 23 + k * 22, H * 0.47, 13 * fl, 34 * fl)
            fill(ctx, (1, 0.75, 0.3, 1))
            ellipse(ctx, cx - 23 + k * 22, H * 0.475, 6, 16)
            fill(ctx, (1, 0.98, 0.85, 1))
        glow(ctx, cx, H * 0.49, 760 * fl, hexc("ffd27a"), 0.85)
        glow(ctx, cx, H * 0.49, 260 * fl, hexc("fff3d0"), 0.9)
        ctx.rectangle(cx - 240, top, 480, bot - top)
        fill(ctx, rad(cx, H * 0.5, 30, 300, [(0, (1, 0.85, 0.5, 0.45)), (1, (1, 0.85, 0.5, 0.0))]))
        ang = t * 0.9
        for side in (0, math.pi):
            c_ = math.cos(ang + side)
            if c_ > -0.2:
                wbeam = 260 * (0.3 + 0.7 * max(0, c_))
                ex = cx + math.sin(ang + side) * W * 1.2
                poly(ctx, [(cx, H * 0.5 - 30), (ex, H * 0.5 - wbeam), (ex, H * 0.5 + wbeam), (cx, H * 0.5 + 30)])
                fill(ctx, lin(cx, 0, ex, 0, [(0, (1, 0.92, 0.65, 0.7)), (1, (1, 0.92, 0.65, 0.0))]))
        ctx.rectangle(0, 0, W, H)
        fill(ctx, (1, 0.75, 0.4, 0.12))
    # dome
    ctx.arc(cx, top, 120, math.pi, TAU)
    fill(ctx, lin(cx - 120, 0, cx + 120, 0, [(0, hexc("2b2f36")), (1, hexc("121418"))]))
    # oil can on the floor
    rrect(ctx, W * 0.14, H * 0.86, 90, 110, 10)
    fill(ctx, lin(W * 0.14, 0, W * 0.14 + 90, 0, [(0, hexc("b03a2e")), (1, hexc("5e1d16"))]))
    poly(ctx, [(W * 0.14 + 80, H * 0.87), (W * 0.14 + 150, H * 0.83), (W * 0.14 + 150, H * 0.84), (W * 0.14 + 85, H * 0.89)])
    fill(ctx, hexc("3a3a3a"))
    # cold storm light
    ctx.rectangle(0, 0, W, H)
    fill(ctx, (0.05, 0.08, 0.15, 0.18))


def sc_log(ctx, t, o):
    """Desk seen from above: the open logbook, a candle, and the slate with chalk."""
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, W, H, [(0, hexc("6b4630")), (1, hexc("3b2517"))]))
    ctx.set_line_width(2)
    for k in range(14):
        y = k * 140 + 30
        ctx.set_source_rgba(0, 0, 0, 0.16)
        ctx.move_to(0, y)
        ctx.line_to(W, y + 20)
        ctx.stroke()
        ctx.set_source_rgba(1, 0.9, 0.7, 0.05)
        ctx.move_to(0, y + 60)
        ctx.curve_to(W * 0.3, y + 40, W * 0.6, y + 90, W, y + 70)
        ctx.stroke()
    # slate (top right)
    sx, sy, sw, sh = W * 0.52, H * 0.12, 470, 330
    ctx.save()
    ctx.translate(sx + sw / 2, sy + sh / 2)
    ctx.rotate(0.06)
    rrect(ctx, -sw / 2 - 22, -sh / 2 - 22, sw + 44, sh + 44, 10)
    fill(ctx, lin(0, -sh / 2, 0, sh / 2, [(0, hexc("a5784e")), (1, hexc("6b4a2d"))]))
    ctx.rectangle(-sw / 2, -sh / 2, sw, sh)
    fill(ctx, lin(0, -sh / 2, 0, sh / 2, [(0, hexc("2f3536")), (1, hexc("1d2222"))]))
    for k in range(5):
        ctx.set_source_rgba(1, 1, 1, 0.04)
        ellipse(ctx, -sw * 0.2 + k * 60, -sh * 0.1 + (k % 2) * 60, 120, 40)
        ctx.fill()
    chalk = (0.93, 0.94, 0.92, 0.92)
    for i, line in enumerate(["Tormenta terminada.", "Mar en calma.", "Dios está sobre todo."]):
        _text(ctx, line, -sw / 2 + 30, -sh / 2 + 85 + i * 90, 64, chalk)
    ctx.restore()
    # candle (top left)
    cx, cy = W * 0.18, H * 0.2
    ellipse(ctx, cx, cy + 60, 110, 40)
    fill(ctx, hexc("7a5a2e"))
    rrect(ctx, cx - 38, cy - 120, 76, 180, 10)
    fill(ctx, lin(cx - 38, 0, cx + 38, 0, [(0, hexc("f4ecd6")), (1, hexc("c9bc98"))]))
    fl = 1 + 0.12 * math.sin(t * 11) + 0.06 * math.sin(t * 23)
    glow(ctx, cx, cy - 160, 420 * fl, hexc("ffc46b"), 0.32)
    ellipse(ctx, cx + math.sin(t * 7) * 3, cy - 160, 18 * fl, 42 * fl)
    fill(ctx, (1, 0.8, 0.35, 0.95))
    ellipse(ctx, cx, cy - 150, 8, 20)
    fill(ctx, (1, 0.97, 0.85, 1))
    # the ledger
    bx, by, bw, bh = W * 0.08, H * 0.4, W * 0.84, H * 0.5
    rrect(ctx, bx - 20, by - 16, bw + 40, bh + 34, 16)
    fill(ctx, hexc("3a1a14"))
    for side in (0, 1):
        px = bx + side * bw / 2
        rrect(ctx, px, by, bw / 2, bh, 6)
        fill(ctx, lin(px, 0, px + bw / 2, 0, [(0, hexc("efe5cc") if side else hexc("d9cda9")), (1, hexc("d9cda9") if side else hexc("efe5cc"))]))
        ctx.set_line_width(1.5)
        for k in range(18):
            y = by + 120 + k * 46
            ctx.set_source_rgba(0.35, 0.45, 0.6, 0.35)
            ctx.move_to(px + 30, y)
            ctx.line_to(px + bw / 2 - 30, y)
            ctx.stroke()
    ctx.rectangle(bx + bw / 2 - 6, by, 12, bh)
    fill(ctx, (0, 0, 0, 0.25))
    ink = (0.12, 0.13, 0.22, 0.9)
    _text(ctx, "Diciembre 1900", bx + 40, by + 80, 52, ink, bold=True)
    left = ["9 — Viento fuerte del O.", "10 — Mar muy agitada.", "11 — Tormenta. Olas enormes.", "12 — Sigue la tormenta.",
            "    Nunca vi algo así.", "13 — Tormenta. Todos", "    rezamos."]
    for i, l in enumerate(left):
        _text(ctx, l, bx + 40, by + 155 + i * 92, 44, ink, rot=-0.01)
    right = ["14 — Tormenta.", "15 —"]
    for i, l in enumerate(right):
        _text(ctx, l, bx + bw / 2 + 40, by + 155 + i * 92, 44, ink, rot=-0.01)
    # empty lines after 15: nothing else written
    _text(ctx, "15 dic.", bx + bw / 2 + 140, by + 250, 44, (0.12, 0.13, 0.22, 0.0))
    # pen and inkwell
    ellipse(ctx, W * 0.86, H * 0.33, 60, 56)
    fill(ctx, hexc("111216"))
    ellipse(ctx, W * 0.86, H * 0.33, 30, 26)
    fill(ctx, hexc("050608"))
    ctx.save()
    ctx.translate(W * 0.62, H * 0.86)
    ctx.rotate(-0.55)
    rrect(ctx, -170, -9, 340, 18, 8)
    fill(ctx, hexc("1d1d24"))
    poly(ctx, [(170, -9), (215, 0), (170, 9)])
    fill(ctx, P["brass"])
    ctx.restore()
    # warm vignette from the candle
    ctx.rectangle(0, 0, W, H)
    fill(ctx, rad(W * 0.2, H * 0.15, 200, H * 1.1, [(0, (0, 0, 0, 0)), (1, (0, 0, 0, 0.55))]))


def sc_west(ctx, t, o):
    """The west landing: cliff face, twisted railings, the torn crane box, the moved boulder; huge waves."""
    sky(ctx, hexc("070b14"), hexc("2c3a50"), H * 0.45)
    clouds(ctx, t, 200, 8, (0.09, 0.12, 0.18, 0.95), 35, 1.5, 31.0)
    clouds(ctx, t, 520, 6, (0.13, 0.17, 0.25, 0.8), 48, 1.2, 33.0)
    sea(ctx, t, H * 0.42, [P["sea2"], P["sea1"], P["sea0"]], amp=34, bands=7, speed=1.6)
    # cliff mass on the left, plateau edge on top
    poly(ctx, [(-20, H * 0.3), (W * 0.35, H * 0.32), (W * 0.62, H * 0.38), (W * 0.78, H * 0.48), (W * 0.85, H * 0.62),
               (W * 0.95, H * 0.8), (W + 20, H + 20), (-20, H + 20)])
    fill(ctx, lin(0, H * 0.3, 0, H, [(0, P["rock2"]), (1, P["rock0"])]))
    rnd = np.random.default_rng(41)
    for k in range(40):
        x, y = rnd.random() * W * 0.9, H * 0.36 + rnd.random() * H * 0.62
        r = 30 + rnd.random() * 70
        poly(ctx, [(x - r, y), (x - r * 0.3, y - r * 0.8), (x + r * 0.7, y - r * 0.4), (x + r * 0.4, y + r * 0.5)])
        ctx.set_source_rgba(1, 1, 1, 0.05) if k % 2 else ctx.set_source_rgba(0, 0, 0, 0.15)
        ctx.fill()
    poly(ctx, [(-20, H * 0.3), (W * 0.35, H * 0.32), (W * 0.62, H * 0.38), (W * 0.6, H * 0.4), (W * 0.33, H * 0.345), (-20, H * 0.325)])
    fill(ctx, hexc("4f6a45"))
    # landing path: concrete stairs cut down the cliff to the water
    path = [(W * 0.08, H * 0.46), (W * 0.42, H * 0.53), (W * 0.62, H * 0.6), (W * 0.8, H * 0.72)]
    for i in range(len(path) - 1):
        (x0, y0), (x1, y1) = path[i], path[i + 1]
        poly(ctx, [(x0, y0), (x1, y1), (x1, y1 + 70), (x0, y0 + 70)])
        fill(ctx, lin(0, y0, 0, y0 + 70, [(0, hexc("8a8d92")), (1, hexc("4e5156"))]))
        n = 9
        ctx.set_source_rgba(0, 0, 0, 0.3)
        ctx.set_line_width(3)
        for k in range(n):
            f = k / n
            xx, yy = x0 + (x1 - x0) * f, y0 + (y1 - y0) * f
            ctx.move_to(xx, yy)
            ctx.line_to(xx, yy + 70)
        ctx.stroke()
    # twisted iron railing along the path
    ctx.set_line_width(7)
    ctx.set_source_rgba(0.08, 0.08, 0.1, 1)
    pts = []
    for k in range(25):
        f = k / 24
        seg = min(2, int(f * 3))
        lf = f * 3 - seg
        (x0, y0), (x1, y1) = path[seg], path[seg + 1]
        x, y = x0 + (x1 - x0) * lf, y0 + (y1 - y0) * lf
        twist = 0.0
        if 0.35 < f < 0.62:
            twist = math.sin((f - 0.35) / 0.27 * math.pi) * 1.0
        top = (x + twist * 60 * math.sin(k * 1.7), y - 110 + twist * 70 * math.cos(k * 1.3))
        ctx.move_to(x, y)
        ctx.line_to(*top)
        pts.append(top)
    ctx.stroke()
    ctx.set_line_width(9)
    ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)
    ctx.stroke()
    # torn crane box (ropes spilling out)
    bx, by = W * 0.68, H * 0.5
    ctx.save()
    ctx.translate(bx, by)
    ctx.rotate(0.35)
    rrect(ctx, -80, -50, 160, 100, 6)
    fill(ctx, lin(-80, 0, 80, 0, [(0, hexc("7a5236")), (1, hexc("3f2a1b"))]))
    poly(ctx, [(-80, -50), (60, -110), (90, -90), (-60, -40)])
    fill(ctx, hexc("5a3b28"))
    ctx.restore()
    ctx.set_line_width(6)
    ctx.set_source_rgba(0.75, 0.66, 0.45, 1)
    for k in range(3):
        ctx.move_to(bx - 30 + k * 20, by + 30)
        ctx.curve_to(bx + 40, by + 120 + k * 20, bx - 90, by + 160, bx - 40 + k * 30, by + 230 + k * 10)
    ctx.stroke()
    # big boulder sitting on the path where it doesn't belong
    rx, ry = W * 0.25, H * 0.6
    poly(ctx, [(rx - 150, ry + 60), (rx - 120, ry - 70), (rx + 10, ry - 120), (rx + 140, ry - 50), (rx + 160, ry + 60)])
    fill(ctx, lin(rx - 150, 0, rx + 160, 0, [(0, hexc("6a707a")), (1, hexc("2c3036"))]))
    poly(ctx, [(rx - 120, ry - 70), (rx + 10, ry - 120), (rx + 20, ry - 20), (rx - 60, ry + 10)])
    fill(ctx, (1, 1, 1, 0.08))
    ctx.set_line_width(4)
    ctx.set_source_rgba(0, 0, 0, 0.35)
    ctx.move_to(rx - 210, ry + 40)
    ctx.curve_to(rx - 260, ry + 20, rx - 300, ry, rx - 330, ry - 10)
    ctx.stroke()
    if o.get("wave"):
        ph = (t * 0.33) % 1.0
        hgt = math.sin(ph * math.pi) ** 1.3
        cxw, cyw = W * (1.02 - 0.4 * hgt), H * (0.66 - 0.36 * hgt)
        ctx.move_to(W + 40, H * 0.92)
        ctx.line_to(W * 0.9, H * 0.76)
        ctx.curve_to(W * 0.84, H * 0.62, cxw + W * 0.06, cyw + H * 0.12, cxw, cyw)
        ctx.curve_to(cxw - 70 * hgt, cyw + 30 * hgt, cxw - 90 * hgt, cyw + 110 * hgt, cxw - 40 * hgt, cyw + 150 * hgt)
        ctx.curve_to(cxw + 40, cyw + 60, cxw + 160, cyw - 20, W + 40, cyw + 40)
        ctx.close_path()
        fill(ctx, lin(cxw, cyw, W, H * 0.9, [(0, (0.82, 0.9, 0.97, 0.95)), (0.25, (0.38, 0.56, 0.72, 0.95)), (1, (0.11, 0.21, 0.31, 0.98))]))
        ctx.set_line_width(18)
        ctx.set_source_rgba(0.95, 0.98, 1, 0.85 * hgt)
        ctx.move_to(cxw - 40 * hgt, cyw + 150 * hgt)
        ctx.curve_to(cxw - 90 * hgt, cyw + 110 * hgt, cxw - 70 * hgt, cyw + 30 * hgt, cxw, cyw)
        ctx.curve_to(cxw + 160, cyw - 20, W, cyw + 10, W + 40, cyw + 40)
        ctx.stroke()
        rnd = np.random.default_rng(int(ph * 4) + 7)
        for k in range(160):
            ang = -math.pi * (0.35 + 0.75 * rnd.random())
            d = (0.1 + rnd.random()) * H * 0.18 * hgt
            sx_ = cxw + 200 * rnd.random() + math.cos(ang) * d
            sy_ = cyw + 40 * rnd.random() + math.sin(ang) * d
            ctx.arc(sx_, sy_, 2 + rnd.random() * 8, 0, TAU)
            ctx.set_source_rgba(0.92, 0.96, 1, (0.2 + 0.5 * rnd.random()) * hgt)
            ctx.fill()
    if o.get("cap"):
        kx, ky = W * 0.47, H * 0.572
        ellipse(ctx, kx + 10, ky + 18, 120, 22)
        fill(ctx, (0.6, 0.7, 0.85, 0.25))
        ctx.save()
        ctx.translate(kx, ky)
        ctx.rotate(-0.25)
        ellipse(ctx, 0, 0, 62, 26)
        fill(ctx, lin(-62, 0, 62, 0, [(0, hexc("232c45")), (1, hexc("10142a"))]))
        ctx.move_to(-58, 4)
        ctx.curve_to(-40, -40, 40, -40, 58, 4)
        ctx.close_path()
        fill(ctx, hexc("1b2238"))
        ctx.move_to(30, 10)
        ctx.curve_to(60, 20, 90, 22, 100, 8)
        ctx.curve_to(80, 2, 50, 0, 30, 10)
        fill(ctx, hexc("07080c"))
        ellipse(ctx, 0, -16, 11, 7)
        fill(ctx, P["brass"])
        ctx.restore()
        for k in range(5):
            ctx.arc(kx - 40 + k * 22, ky + 26 + (k % 2) * 6, 3, 0, TAU)
            ctx.set_source_rgba(0.8, 0.88, 1, 0.5)
            ctx.fill()
    if o.get("light"):
        f = (t * 0.06) % 1.0
        lx = W * (0.42 + 0.35 * f)
        ly = H * (0.53 + 0.17 * f) - 40
        fl = 0.85 + 0.15 * math.sin(t * 13)
        glow(ctx, lx, ly, 160 * fl, hexc("ffc46b"), 0.55)
        ctx.arc(lx, ly, 12, 0, TAU)
        fill(ctx, (1, 0.9, 0.6, 1))
        ellipse(ctx, lx + 6, ly + 40, 14, 40)
        fill(ctx, (0.02, 0.02, 0.03, 0.85))
    if o.get("gallery"):
        # seen from the lighthouse gallery: iron railing in the foreground
        ctx.rectangle(0, H * 0.86, W, H * 0.14)
        fill(ctx, lin(0, H * 0.86, 0, H, [(0, hexc("1a1d22")), (1, hexc("07080a"))]))
        ctx.set_source_rgba(0.04, 0.05, 0.06, 1)
        ctx.set_line_width(16)
        ctx.move_to(-20, H * 0.74)
        ctx.line_to(W + 20, H * 0.72)
        ctx.stroke()
        ctx.set_line_width(10)
        for k in range(8):
            x = k * W / 7
            ctx.move_to(x, H * 0.73)
            ctx.line_to(x, H * 0.87)
        ctx.stroke()


def sc_pegs(ctx, t, o):
    """Entrance of the keepers' house: peg rail with two empty pegs and one oilskin still hanging."""
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, W, 0, [(0, hexc("5b6370")), (1, hexc("3a404b"))]))
    # wainscot
    ctx.rectangle(0, H * 0.58, W, H * 0.42)
    fill(ctx, lin(0, H * 0.58, 0, H, [(0, hexc("5a3e2a")), (1, hexc("2d1f15"))]))
    ctx.set_line_width(4)
    ctx.set_source_rgba(0, 0, 0, 0.3)
    for k in range(9):
        ctx.move_to(k * 135, H * 0.6)
        ctx.line_to(k * 135, H * 0.86)
    ctx.stroke()
    ctx.rectangle(0, H * 0.575, W, 24)
    fill(ctx, hexc("6e4c33"))
    # floor
    ctx.rectangle(0, H * 0.86, W, H * 0.14)
    fill(ctx, lin(0, H * 0.86, 0, H, [(0, hexc("3a2c20")), (1, hexc("1c140e"))]))
    # door frame on the left with cold light
    ctx.rectangle(-40, H * 0.1, 200, H * 0.76)
    fill(ctx, hexc("2c1e14"))
    ctx.rectangle(-40, H * 0.13, 170, H * 0.73)
    fill(ctx, lin(0, 0, 170, 0, [(0, hexc("9fb4cf")), (1, hexc("5a6d88"))]))
    poly(ctx, [(130, H * 0.13), (130, H * 0.86), (W * 0.7, H), (W * 0.2, H)])
    fill(ctx, (0.6, 0.72, 0.9, 0.1))
    # peg rail
    ry = H * 0.25
    rrect(ctx, W * 0.18, ry - 20, W * 0.78, 40, 8)
    fill(ctx, lin(0, ry - 20, 0, ry + 20, [(0, hexc("8a5d3c")), (1, hexc("4d3322"))]))
    pegs = [W * 0.3, W * 0.48, W * 0.72]
    for px in pegs:
        rrect(ctx, px - 14, ry - 10, 28, 70, 10)
        fill(ctx, hexc("3b2718"))
        ellipse(ctx, px, ry + 62, 20, 14)
        fill(ctx, hexc("5a3b28"))
    # pale outlines where the coats usually hang (empty)
    for px in pegs[:2]:
        poly(ctx, [(px - 90, ry + 90), (px + 90, ry + 90), (px + 120, ry + 620), (px - 120, ry + 620)])
        fill(ctx, (0, 0, 0, 0.06))
    # the remaining oilskin (yellow), swaying slightly
    px = pegs[2]
    ctx.save()
    ctx.translate(px, ry + 62)
    ctx.rotate(math.sin(t * 1.3) * 0.025)
    ctx.move_to(-40, 0)
    ctx.curve_to(-120, 40, -150, 120, -150, 200)
    ctx.line_to(-170, 600)
    ctx.curve_to(-60, 630, 60, 630, 170, 600)
    ctx.line_to(150, 200)
    ctx.curve_to(150, 120, 120, 40, 40, 0)
    ctx.close_path()
    fill(ctx, lin(-170, 0, 170, 0, [(0, hexc("e8b934")), (0.55, hexc("d2a020")), (0.56, hexc("a87a14")), (1, hexc("8c650f"))]))
    ctx.set_line_width(4)
    ctx.set_source_rgba(0, 0, 0, 0.25)
    ctx.move_to(0, 60)
    ctx.line_to(0, 615)
    ctx.move_to(-150, 220)
    ctx.curve_to(-120, 330, -130, 450, -150, 560)
    ctx.move_to(150, 220)
    ctx.curve_to(120, 330, 130, 450, 150, 560)
    ctx.stroke()
    for k in range(4):
        ctx.arc(-18, 130 + k * 110, 9, 0, TAU)
        fill(ctx, hexc("3a2a10"))
    # sou'wester hat on top
    ellipse(ctx, 0, -20, 120, 30)
    fill(ctx, hexc("c99a1e"))
    ellipse(ctx, 0, -45, 70, 45)
    fill(ctx, hexc("e0af2c"))
    ctx.restore()
    # boots: one pair under the coat; two empty spots
    for bxp in (px - 60, px + 50):
        rrect(ctx, bxp - 30, H * 0.8, 60, 120, 12)
        fill(ctx, hexc("15171b"))
        ellipse(ctx, bxp + 10, H * 0.86 + 6, 55, 16)
        fill(ctx, hexc("0d0e11"))
    # warm lantern light from the right
    ctx.rectangle(0, 0, W, H)
    fill(ctx, rad(W * 0.95, H * 0.6, 50, W * 1.1, [(0, (1, 0.75, 0.4, 0.22)), (1, (0, 0, 0, 0.35))]))


def sc_door(ctx, t, o):
    """Night inside the keepers' house: the front door, a sliver of light under it, the lantern on the table."""
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, W, 0, [(0, hexc("1a1f28")), (1, hexc("0d1016"))]))
    ctx.rectangle(0, H * 0.82, W, H * 0.18)
    fill(ctx, lin(0, H * 0.82, 0, H, [(0, hexc("2a2018")), (1, hexc("120d09"))]))
    # door
    dx, dy, dw, dh = W * 0.27, H * 0.22, W * 0.46, H * 0.6
    ctx.rectangle(dx - 36, dy - 36, dw + 72, dh + 36)
    fill(ctx, hexc("1c140e"))
    ctx.rectangle(dx, dy, dw, dh)
    fill(ctx, lin(dx, 0, dx + dw, 0, [(0, hexc("4a3322")), (1, hexc("2e1f15"))]))
    ctx.set_line_width(4)
    ctx.set_source_rgba(0, 0, 0, 0.35)
    for k in range(1, 5):
        ctx.move_to(dx + dw * k / 5, dy)
        ctx.line_to(dx + dw * k / 5, dy + dh)
    ctx.stroke()
    for yy in (0.2, 0.8):
        ctx.save()
        ctx.translate(dx + dw / 2, dy + dh * yy)
        ctx.rectangle(-dw / 2, -18, dw, 36)
        fill(ctx, hexc("3b291b"))
        ctx.restore()
    # iron latch + keyhole
    rrect(ctx, dx + dw * 0.78, dy + dh * 0.5 - 10, 90, 20, 8)
    fill(ctx, hexc("111216"))
    ctx.arc(dx + dw * 0.8, dy + dh * 0.56, 12, 0, TAU)
    fill(ctx, hexc("050506"))
    # light under the door: the lighthouse beam sweeping outside, and a shadow standing there
    sweep = max(0.0, math.sin(t * 1.4)) ** 3
    ctx.rectangle(dx, dy + dh - 6, dw, 8)
    fill(ctx, (1, 0.9, 0.65, 0.25 + 0.65 * sweep))
    poly(ctx, [(dx, dy + dh), (dx + dw, dy + dh), (dx + dw + 120, H * 0.95), (dx - 120, H * 0.95)])
    fill(ctx, lin(0, dy + dh, 0, H * 0.95, [(0, (1, 0.9, 0.65, 0.18 * sweep)), (1, (1, 0.9, 0.65, 0))]))
    for fx_ in (0.38, 0.55):
        ctx.rectangle(dx + dw * fx_, dy + dh - 7, dw * 0.1, 10)
        fill(ctx, (0.02, 0.02, 0.03, 1))
    # small window beside the door
    wx, wy = W * 0.82, H * 0.3
    ctx.rectangle(wx, wy, 150, 220)
    fill(ctx, lin(0, wy, 0, wy + 220, [(0, hexc("0b1220")), (1, hexc("1b2a41"))]))
    glow(ctx, wx + 75, wy + 60, 160 * sweep + 1, hexc("ffe2a0"), 0.35 * sweep)
    ctx.set_line_width(10)
    ctx.set_source_rgba(0.06, 0.05, 0.04, 1)
    ctx.rectangle(wx, wy, 150, 220)
    ctx.move_to(wx + 75, wy)
    ctx.line_to(wx + 75, wy + 220)
    ctx.stroke()
    # table with lantern (left, foreground)
    poly(ctx, [(-20, H * 0.8), (W * 0.24, H * 0.8), (W * 0.22, H * 0.84), (-20, H * 0.84)])
    fill(ctx, hexc("3b2718"))
    lx, ly = W * 0.1, H * 0.74
    rrect(ctx, lx - 34, ly, 68, 90, 8)
    fill(ctx, hexc("2a2a2a"))
    fl = 0.85 + 0.15 * math.sin(t * 13)
    rrect(ctx, lx - 24, ly + 12, 48, 62, 6)
    fill(ctx, (1, 0.8, 0.4, fl))
    glow(ctx, lx, ly + 40, 520 * fl, hexc("ffc46b"), 0.28)


SCENES_P2 = {"stair": sc_stair, "lamp": sc_lamp, "log": sc_log, "west": sc_west, "pegs": sc_pegs, "door": sc_door}

# ------------------------------------------------------------------ Mary Celeste scenes
SAIL = hexc("e4d9bf")
SAIL2 = hexc("b9ac8e")


def _overcast(ctx, t, hor=0.5):
    sky(ctx, hexc("3b4a5f"), hexc("8e9cb0"), H * hor)
    clouds(ctx, t, 160, 8, (0.33, 0.38, 0.46, 0.85), 10, 1.6, 41.0)
    clouds(ctx, t, 420, 6, (0.45, 0.5, 0.58, 0.6), 14, 1.3, 43.0)
    glow(ctx, W * 0.7, H * 0.2, 500, hexc("dfe4ea"), 0.18)


def brig(ctx, cx, wl, sc, t, name=False, torn=True):
    """The Mary Celeste: a two-masted brigantine with torn sails, rocking and drifting."""
    L = 600 * sc
    ctx.save()
    ctx.translate(cx, wl + math.sin(t * 1.1) * 6 * sc)
    ctx.rotate(math.sin(t * 0.8) * 0.05)
    # hull
    ctx.move_to(-L * 0.5, -L * 0.13)
    ctx.line_to(L * 0.42, -L * 0.12)
    ctx.curve_to(L * 0.5, -L * 0.12, L * 0.55, -L * 0.1, L * 0.58, -L * 0.15)
    ctx.curve_to(L * 0.5, -L * 0.02, L * 0.42, L * 0.04, L * 0.3, L * 0.05)
    ctx.line_to(-L * 0.42, L * 0.05)
    ctx.curve_to(-L * 0.48, L * 0.02, -L * 0.5, -L * 0.05, -L * 0.5, -L * 0.13)
    ctx.close_path()
    fill(ctx, lin(0, -L * 0.13, 0, L * 0.05, [(0, hexc("2b221c")), (1, hexc("120e0b"))]))
    ctx.rectangle(-L * 0.49, -L * 0.1, L * 0.95, L * 0.018)
    fill(ctx, hexc("d6ccb6"))
    for k in range(7):
        ctx.rectangle(-L * 0.4 + k * L * 0.12, -L * 0.097, L * 0.025, L * 0.012)
        fill(ctx, hexc("2b221c"))
    if name:
        _text(ctx, "MARY CELESTE", -L * 0.47, -L * 0.03, L * 0.05, (0.92, 0.88, 0.78, 1), font="Playfair Display", bold=True)
    # bowsprit
    ctx.set_line_width(max(2, L * 0.012))
    ctx.set_source_rgba(0.12, 0.09, 0.07, 1)
    ctx.move_to(L * 0.55, -L * 0.15)
    ctx.line_to(L * 0.85, -L * 0.3)
    ctx.stroke()
    masts = [(L * 0.22, L * 1.05), (-L * 0.15, L * 1.0)]
    for mx, mh in masts:
        ctx.rectangle(mx - L * 0.008, -L * 0.12 - mh, L * 0.016, mh)
        fill(ctx, hexc("2a1f17"))
    # rigging
    ctx.set_line_width(max(1, L * 0.003))
    ctx.set_source_rgba(0.1, 0.08, 0.07, 0.8)
    for mx, mh in masts:
        for ex in (-L * 0.45, L * 0.5, L * 0.84):
            ctx.move_to(mx, -L * 0.12 - mh)
            ctx.line_to(ex, -L * 0.13 if ex != L * 0.84 else -L * 0.3)
    ctx.stroke()
    # foremast square sails: torn, one hanging loose and flapping
    fm, fh = masts[0]
    for k, (yy, wdt, hgt) in enumerate([(0.95, 0.18, 0.18), (0.72, 0.24, 0.22), (0.45, 0.3, 0.26)]):
        top = -L * 0.12 - fh * yy
        ctx.set_line_width(max(2, L * 0.008))
        ctx.set_source_rgba(0.15, 0.11, 0.08, 1)
        ctx.move_to(fm - L * wdt * 0.6, top)
        ctx.line_to(fm + L * wdt * 0.6, top)
        ctx.stroke()
        flap = math.sin(t * 3.1 + k) * L * 0.02
        ctx.move_to(fm - L * wdt * 0.5, top)
        ctx.line_to(fm + L * wdt * 0.5, top)
        if k == 1 and torn:  # torn sail hanging down on one side
            ctx.line_to(fm + L * wdt * 0.45 + flap, top + L * hgt * 0.5)
            for j in range(6):
                ctx.line_to(fm + L * wdt * (0.35 - j * 0.12) + flap * (1 - j / 6), top + L * hgt * (0.55 + 0.25 * (j % 2)))
            ctx.line_to(fm - L * wdt * 0.5, top + L * hgt * 0.2)
        else:
            ctx.curve_to(fm + L * wdt * 0.55 + flap, top + L * hgt * 0.5, fm + L * wdt * 0.5 + flap, top + L * hgt, fm + L * wdt * 0.45, top + L * hgt)
            for j in range(5):
                ctx.line_to(fm + L * wdt * (0.3 - j * 0.18), top + L * hgt * ((0.88 + 0.12 * (j % 2)) if torn else 1.0))
            ctx.curve_to(fm - L * wdt * 0.55, top + L * hgt, fm - L * wdt * 0.55 + flap, top + L * hgt * 0.5, fm - L * wdt * 0.5, top)
        ctx.close_path()
        fill(ctx, lin(fm - L * wdt, 0, fm + L * wdt, 0, [(0, SAIL), (1, SAIL2)]))
        if k == 2 and torn:
            ellipse(ctx, fm + L * 0.05, top + L * hgt * 0.45, L * 0.03, L * 0.04)
            fill(ctx, (0.25, 0.3, 0.38, 1))
    # main: gaff sail half furled
    mm, mh = masts[1]
    poly(ctx, [(mm - L * 0.01, -L * 0.12 - mh * 0.85), (mm - L * 0.3, -L * 0.12 - mh * 0.55), (mm - L * 0.32, -L * 0.2), (mm - L * 0.01, -L * 0.18)])
    fill(ctx, lin(mm - L * 0.3, 0, mm, 0, [(0, SAIL2), (1, SAIL)]))
    ctx.set_line_width(max(1, L * 0.004))
    ctx.set_source_rgba(0, 0, 0, 0.15)
    for j in range(4):
        ctx.move_to(mm - L * 0.01, -L * 0.12 - mh * (0.8 - j * 0.18))
        ctx.line_to(mm - L * 0.3, -L * 0.12 - mh * (0.5 - j * 0.1))
    ctx.stroke()
    ctx.restore()
    # water in front of the hull
    for k in range(5):
        ph = t * 1.2 + k * 1.3
        x = cx - L * 0.5 + k * L * 0.25 + math.sin(ph) * L * 0.03
        ellipse(ctx, x, wl + L * 0.035, L * 0.16, L * 0.03)
        fill(ctx, (0.17, 0.27, 0.38, 1))
        ellipse(ctx, x, wl + L * 0.02, L * 0.1, L * 0.008)
        fill(ctx, (0.85, 0.9, 0.95, 0.5))


def sc_ocean(ctx, t, o):
    night = o.get("night")
    if night:
        sky(ctx, hexc("03050a"), hexc("1a2538"), H * 0.5)
        if not o.get("storm"):
            glow(ctx, W * 0.25, H * 0.15, 260, hexc("cfd8e6"), 0.3)
            ctx.arc(W * 0.25, H * 0.15, 50, 0, TAU)
            fill(ctx, hexc("dfe6ef"))
        clouds(ctx, t, 220, 7, (0.05, 0.07, 0.11, 0.9), 12, 1.3, 61.0)
        sea(ctx, t, H * 0.5, [hexc("1e3048"), hexc("122035"), hexc("080f1b")], amp=18, bands=7, speed=1.0)
    else:
        _overcast(ctx, t, 0.5)
        sea(ctx, t, H * 0.5, [hexc("4a6580"), hexc("2c4560"), hexc("162638")], amp=18, bands=7, speed=1.0)
    if o.get("spout"):
        ctx.move_to(W * 0.2, 0)
        ctx.curve_to(W * 0.28, H * 0.2, W * 0.18 + math.sin(t * 2) * 30, H * 0.38, W * 0.24, H * 0.5)
        ctx.line_to(W * 0.3, H * 0.5)
        ctx.curve_to(W * 0.26 + math.sin(t * 2) * 30, H * 0.38, W * 0.42, H * 0.2, W * 0.42, 0)
        ctx.close_path()
        fill(ctx, lin(W * 0.2, 0, W * 0.42, 0, [(0, (0.6, 0.66, 0.74, 0.75)), (1, (0.3, 0.36, 0.44, 0.75))]))
        for k in range(30):
            a = t * 4 + k
            ctx.arc(W * 0.27 + math.cos(a) * (60 + k * 3), H * 0.5 - abs(math.sin(a)) * 40, 5, 0, TAU)
            ctx.set_source_rgba(0.9, 0.94, 1, 0.5)
            ctx.fill()
    if o.get("lifeboat"):
        bx, by = W * 0.38 + math.sin(t * 0.4) * 20, H * 0.62 + math.sin(t * 1.3) * 10
        ctx.save()
        ctx.translate(bx, by)
        ctx.rotate(math.sin(t * 1.1) * 0.08)
        ctx.move_to(-120, -20)
        ctx.line_to(120, -20)
        ctx.curve_to(110, 20, 60, 35, 0, 36)
        ctx.curve_to(-60, 35, -110, 20, -120, -20)
        fill(ctx, hexc("3a2817"))
        for k in range(5):
            ellipse(ctx, -80 + k * 40, -40, 14, 22)
            fill(ctx, hexc("11151d"))
        ctx.restore()
    if not o.get("empty_sea") and "ship" in o:
        sx, sy, ss = o.get("ship", [0.6, 0.5, 0.35])
        if o.get("wreck"):
            ctx.save()
            ctx.translate(W * sx, H * sy)
            ctx.rotate(-0.22)
            ctx.translate(-W * sx, -H * sy)
            brig(ctx, W * sx, H * sy, ss, t * 0.2)
            ctx.restore()
            rnd = np.random.default_rng(9)
            for k in range(7):
                rx = W * (0.08 + k * 0.14)
                ry = H * 0.6 + (k % 2) * 14
                poly(ctx, [(rx - 110, ry + 12), (rx - 70, ry - 18), (rx - 10, ry - 30 - (k % 3) * 8), (rx + 60, ry - 16), (rx + 110, ry + 12)])
                fill(ctx, lin(0, ry - 30, 0, ry + 12, [(0, hexc("3a3f46")), (1, hexc("15181c"))]))
                for j in range(8):
                    ph = (t * 0.9 + j * 0.13 + k * 0.3) % 1.0
                    ctx.arc(rx - 90 + j * 26, ry + 6 - ph * 50, 3 + 5 * (1 - ph), 0, TAU)
                    ctx.set_source_rgba(0.92, 0.96, 1, 0.6 * (1 - ph))
                    ctx.fill()
                ellipse(ctx, rx, ry + 14, 130, 10)
                fill(ctx, (0.9, 0.95, 1, 0.45))
        else:
            brig(ctx, W * sx + math.sin(t * 0.15) * 20, H * sy, ss, t, name=o.get("name", False), torn=not o.get("intact"))
        if o.get("lamp"):
            L = 600 * ss
            fl = 0.85 + 0.15 * math.sin(t * 9)
            lx, ly = W * sx - L * 0.1 + math.sin(t * 0.15) * 20, H * sy - L * 0.18
            glow(ctx, lx, ly, 120 * ss * 2 * fl, hexc("ffc46b"), 0.8)
            ctx.arc(lx, ly, 8 * ss * 2, 0, TAU)
            fill(ctx, (1, 0.9, 0.6, 1))
    if o.get("storm"):
        for k in range(4):
            y = H * (0.6 + k * 0.1)
            ctx.move_to(-20, y)
            for i in range(10):
                ctx.line_to(i * W / 9, y + math.sin(t * 1.8 + i * 1.1 + k) * 50)
            ctx.line_to(W + 20, H + 20)
            ctx.line_to(-20, H + 20)
            ctx.close_path()
            fill(ctx, (0.05 + k * 0.02, 0.09 + k * 0.02, 0.15 + k * 0.02, 0.55))
        rnd = np.random.default_rng(17)
        ctx.set_line_width(2.5)
        for k in range(140):
            x = (rnd.random() * W * 1.4 - t * 300 * (0.8 + rnd.random() * 0.4)) % (W * 1.4) - W * 0.2
            y = (rnd.random() * H + t * 1500 * (0.7 + rnd.random() * 0.5)) % H
            ctx.set_source_rgba(0.75, 0.82, 0.95, 0.3)
            ctx.move_to(x, y)
            ctx.line_to(x - 22, y + 70)
            ctx.stroke()
    if o.get("night") and "ship" in o and not o.get("empty_sea"):
        ctx.rectangle(0, 0, W, H)
        fill(ctx, (0.02, 0.03, 0.07, 0.25))
    # foreground swell
    for k in range(3):
        y = H * (0.82 + k * 0.06)
        ctx.move_to(-20, y)
        for i in range(12):
            x = i * W / 11
            ctx.line_to(x, y + math.sin(t * 1.3 + i * 0.9 + k) * 18)
        ctx.line_to(W + 20, H + 20)
        ctx.line_to(-20, H + 20)
        ctx.close_path()
        fill(ctx, (0.1 + k * 0.02, 0.18 + k * 0.02, 0.27 + k * 0.02, 0.5))


def sc_rowboat(ctx, t, o):
    _overcast(ctx, t, 0.42)
    sea(ctx, t, H * 0.42, [hexc("4a6580"), hexc("2c4560"), hexc("162638")], amp=20, bands=8, speed=1.0)
    if o.get("shore"):
        poly(ctx, [(-40, H * 0.43), (W * 0.1, H * 0.4), (W * 0.9, H * 0.39), (W + 40, H * 0.43)])
        fill(ctx, hexc("4c6b4a"))
        treeline(ctx, H * 0.41, t, n=34, hmin=70, hmax=150, seed=5)
        ctx.rectangle(-20, H * 0.425, W + 40, 14)
        fill(ctx, hexc("d8c9a2"))
    else:
        brig(ctx, W * 0.55, H * 0.43, 0.4 if o.get("away") else 0.75, t)
    # our rowboat, seen from behind, rising and falling
    by = H * 0.86 + math.sin(t * 1.4) * 14
    ctx.save()
    ctx.translate(W / 2, by)
    ctx.rotate(math.sin(t * 1.1) * 0.03)
    # oars
    stroke = math.sin(t * 2.2)
    ctx.set_line_width(14)
    ctx.set_source_rgba(0.45, 0.33, 0.2, 1)
    for sx in (-1, 1):
        ctx.move_to(sx * 150, -130)
        ctx.line_to(sx * (470 + 60 * stroke), -60 + 70 * stroke)
    ctx.stroke()
    for sx in (-1, 1):
        ellipse(ctx, sx * (500 + 60 * stroke), -55 + 70 * stroke, 50, 16)
        fill(ctx, hexc("6b4d2e"))
    # two rowers' backs
    for k, (rx, ry, sc_, col) in enumerate([(-90, -250, 1.0, hexc("2c3a55")), (110, -330, 0.85, hexc("3a4640"))]):
        ctx.save()
        ctx.translate(rx, ry + stroke * 10)
        ctx.scale(sc_, sc_)
        ctx.move_to(-110, 120)
        ctx.curve_to(-120, 20, -80, -20, 0, -25)
        ctx.curve_to(80, -20, 120, 20, 110, 120)
        ctx.close_path()
        fill(ctx, lin(-110, 0, 110, 0, [(0, mix(col, (1, 1, 1, 1), 0.08)), (1, mix(col, (0, 0, 0, 1), 0.3))]))
        ellipse(ctx, 0, -70, 48, 54)
        fill(ctx, hexc("3a2a1e"))
        ellipse(ctx, 0, -105, 58, 24)
        fill(ctx, hexc("161b26"))
        ctx.restore()
    # hull
    ctx.move_to(-330, -150)
    ctx.line_to(330, -150)
    ctx.curve_to(320, 40, 200, 120, 0, 130)
    ctx.curve_to(-200, 120, -320, 40, -330, -150)
    fill(ctx, lin(-330, 0, 330, 0, [(0, hexc("7a5a3a")), (0.5, hexc("5e4229")), (1, hexc("3a2817"))]))
    ctx.rectangle(-330, -160, 660, 22)
    fill(ctx, hexc("2a1d12"))
    ctx.set_line_width(3)
    ctx.set_source_rgba(0, 0, 0, 0.25)
    for k in range(4):
        ctx.move_to(-320 + k * 8, -110 + k * 55)
        ctx.curve_to(-200, -100 + k * 60, 200, -100 + k * 60, 320 - k * 8, -110 + k * 55)
    ctx.stroke()
    ctx.restore()
    # splash at the bow
    for k in range(10):
        a = t * 3 + k
        ctx.arc(W / 2 + math.cos(a) * 300, by + 120 + math.sin(a * 1.3) * 20, 6 + 6 * (k % 3), 0, TAU)
        ctx.set_source_rgba(0.9, 0.95, 1, 0.45)
        ctx.fill()


def sc_mcdeck(ctx, t, o):
    """On board the empty Mary Celeste. stern=True looks aft at the empty lifeboat davits and the trailing rope."""
    roll = math.sin(t * 0.8) * 0.04
    if o.get("night"):
        sky(ctx, hexc("04060b"), hexc("18233a"), H * 0.45)
        clouds(ctx, t, 200, 7, (0.06, 0.08, 0.12, 0.9), 12, 1.4, 51.0)
    else:
        _overcast(ctx, t, 0.45)
    ctx.save()
    ctx.translate(W / 2, H * 0.45)
    ctx.rotate(roll)
    ctx.translate(-W / 2, -H * 0.45)
    sea(ctx, t, H * 0.45, [hexc("4a6580"), hexc("2c4560"), hexc("162638")], amp=14, bands=5, speed=1.0)
    ctx.restore()
    vx, vy = W / 2, H * 0.42
    # bulwarks (sides) and deck planks converging
    poly(ctx, [(-50, H * 0.5), (W + 50, H * 0.5), (W + 50, H + 20), (-50, H + 20)])
    fill(ctx, lin(0, H * 0.5, 0, H, [(0, hexc("6d5236")), (1, hexc("3b2a1a"))]))
    ctx.set_line_width(3)
    ctx.set_source_rgba(0, 0, 0, 0.3)
    for k in range(-9, 10):
        ctx.move_to(vx + k * 40, H * 0.5)
        ctx.line_to(vx + k * 220, H + 20)
    ctx.stroke()
    for k in range(6):
        y = H * 0.5 + (H * 0.5) * (k / 6) ** 1.6
        ctx.set_source_rgba(0, 0, 0, 0.12)
        ctx.move_to(-50, y)
        ctx.line_to(W + 50, y)
        ctx.stroke()
    for sx in (-1, 1):
        x0 = W / 2 + sx * W * 0.42
        poly(ctx, [(x0, H * 0.47), (x0 + sx * W * 0.02, H * 0.47), (W / 2 + sx * (W * 0.7), H * 0.2), (W / 2 + sx * W * 0.7, H * 0.62)])
        fill(ctx, hexc("2e2116"))
        poly(ctx, [(x0, H * 0.47), (x0, H * 0.52), (W / 2 + sx * W * 0.7, H * 0.75), (W / 2 + sx * W * 0.7, H * 0.62)])
        fill(ctx, hexc("4a3522"))
    if o.get("stern"):
        # stern rail with two empty davits and a rope trailing into the sea
        ctx.rectangle(W * 0.08, H * 0.45, W * 0.84, 26)
        fill(ctx, hexc("2a1d12"))
        for dx in (0.3, 0.7):
            ctx.set_line_width(16)
            ctx.set_source_rgba(0.12, 0.12, 0.14, 1)
            ctx.move_to(W * dx, H * 0.47)
            ctx.curve_to(W * dx, H * 0.3, W * dx, H * 0.28, W * dx + (0.12 if dx < 0.5 else -0.12) * W * 0.5, H * 0.29)
            ctx.stroke()
            sw = math.sin(t * 1.7 + dx * 5) * 12
            ctx.set_line_width(5)
            ctx.set_source_rgba(0.75, 0.66, 0.45, 1)
            ctx.move_to(W * dx + (0.06 if dx < 0.5 else -0.06) * W, H * 0.29)
            ctx.line_to(W * dx + (0.06 if dx < 0.5 else -0.06) * W + sw, H * 0.4)
            ctx.stroke()
        ctx.set_line_width(9)
        ctx.set_source_rgba(0.75, 0.66, 0.45, 1)
        ctx.move_to(W * 0.42, H * 0.6)
        ctx.curve_to(W * 0.5, H * 0.52, W * 0.55, H * 0.46, W * 0.58, H * 0.46)
        ctx.curve_to(W * 0.62, H * 0.47, W * 0.66 + math.sin(t) * 10, H * 0.5, W * 0.7 + math.sin(t * 1.3) * 20, H * 0.44)
        ctx.stroke()
        ellipse(ctx, W * 0.4, H * 0.62, 90, 30)
        ctx.set_line_width(9)
        ctx.stroke()
    else:
        # mainmast with a torn sail hanging from its yard
        ctx.rectangle(W * 0.47, -10, 58, H * 0.55)
        fill(ctx, lin(W * 0.47, 0, W * 0.47 + 58, 0, [(0, hexc("5a432c")), (1, hexc("2a1f17"))]))
        flap = math.sin(t * 2.6) * 30
        ctx.move_to(W * 0.05, H * 0.06)
        ctx.line_to(W * 0.95, H * 0.06)
        ctx.line_to(W * 0.9 + flap, H * 0.2)
        for j in range(8):
            ctx.line_to(W * (0.85 - j * 0.1) + flap * (1 - j / 8), H * (0.24 + 0.05 * (j % 2)))
        ctx.close_path()
        fill(ctx, lin(0, H * 0.06, 0, H * 0.3, [(0, SAIL), (1, SAIL2)]))
        ctx.rectangle(W * 0.02, H * 0.05, W * 0.96, 18)
        fill(ctx, hexc("2a1f17"))
        # strewn ropes
        ctx.set_line_width(8)
        ctx.set_source_rgba(0.72, 0.62, 0.42, 1)
        ctx.move_to(W * 0.05, H * 0.86)
        ctx.curve_to(W * 0.25, H * 0.8, W * 0.2, H * 0.92, W * 0.4, H * 0.88)
        ctx.curve_to(W * 0.5, H * 0.86, W * 0.45, H * 0.97, W * 0.55, H * 0.99)
        ctx.stroke()
        for k in range(3):
            ellipse(ctx, W * 0.24, H * 0.74 - k * 10, 90 - k * 18, 26 - k * 4)
            ctx.stroke()
        # open cargo hatch with water glinting below
        hx, hy = W * 0.6, H * 0.78
        poly(ctx, [(hx - 170, hy - 60), (hx + 170, hy - 60), (hx + 210, hy + 70), (hx - 210, hy + 70)])
        fill(ctx, hexc("2a1d12"))
        poly(ctx, [(hx - 140, hy - 45), (hx + 140, hy - 45), (hx + 175, hy + 55), (hx - 175, hy + 55)])
        fill(ctx, hexc("050608"))
        for k in range(4):
            ph = math.sin(t * 2 + k)
            ellipse(ctx, hx - 80 + k * 55, hy + 25 + ph * 6, 30, 5)
            fill(ctx, (0.5, 0.62, 0.75, 0.35))
        # hatch cover thrown aside
        ctx.save()
        ctx.translate(hx + 260, hy + 120)
        ctx.rotate(0.3)
        rrect(ctx, -120, -40, 240, 80, 6)
        fill(ctx, hexc("5a4129"))
        ctx.restore()
        # barrel
        rrect(ctx, W * 0.82, H * 0.6, 120, 160, 40)
        fill(ctx, lin(W * 0.82, 0, W * 0.82 + 120, 0, [(0, hexc("7a5532")), (1, hexc("3a2617"))]))
        for k in (0.2, 0.8):
            ctx.rectangle(W * 0.82, H * 0.6 + 160 * k, 120, 10)
            fill(ctx, hexc("2b2b2b"))
    if o.get("cuts"):
        for k in range(5):
            cx_, cy_ = W * (0.08 + k * 0.035), H * (0.53 + k * 0.012)
            poly(ctx, [(cx_ - 10, cy_ - 34), (cx_ + 12, cy_ - 30), (cx_ + 4, cy_ + 30), (cx_ - 6, cy_ + 28)])
            fill(ctx, hexc("c9a36e"))
            poly(ctx, [(cx_ - 10, cy_ - 34), (cx_ - 2, cy_ - 32), (cx_ - 4, cy_ + 28), (cx_ - 6, cy_ + 28)])
            fill(ctx, (0, 0, 0, 0.4))
    if o.get("night"):
        ctx.rectangle(0, 0, W, H)
        fill(ctx, (0.02, 0.03, 0.08, 0.5))
        fl = 1 + 0.08 * math.sin(t * 12)
        glow(ctx, W * 0.5, H * 0.95, 700 * fl, hexc("ffb35c"), 0.3)
    else:
        ctx.rectangle(0, 0, W, H)
        fill(ctx, (0.05, 0.08, 0.12, 0.12))


def sc_mccabin(ctx, t, o):
    """The captain's cabin: wood panels, porthole, logbook on the table, provisions, an empty sextant case."""
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, W, 0, [(0, hexc("4a3220")), (1, hexc("2c1d12"))]))
    ctx.set_line_width(4)
    for k in range(9):
        ctx.set_source_rgba(0, 0, 0, 0.25)
        ctx.move_to(k * 135, 0)
        ctx.line_to(k * 135, H * 0.62)
        ctx.stroke()
    ctx.rectangle(0, H * 0.3, W, 20)
    fill(ctx, hexc("2a1b10"))
    # porthole with the tilting horizon
    px, py, pr = W * 0.32, H * 0.2, 120
    ctx.arc(px, py, pr + 26, 0, TAU)
    fill(ctx, P["brass"])
    ctx.save()
    ctx.arc(px, py, pr, 0, TAU)
    ctx.clip()
    ctx.rectangle(px - pr, py - pr, 2 * pr, 2 * pr)
    fill(ctx, hexc("8e9cb0"))
    ctx.translate(px, py)
    ctx.rotate(math.sin(t * 0.8) * 0.12)
    ctx.rectangle(-pr * 2, 0, pr * 4, pr * 2)
    fill(ctx, hexc("2c4560"))
    ctx.restore()
    # hanging oil lamp, swinging
    ctx.save()
    ctx.translate(W * 0.55, 0)
    ctx.rotate(math.sin(t * 0.8) * 0.1)
    ctx.set_line_width(4)
    ctx.set_source_rgba(0.1, 0.1, 0.1, 1)
    ctx.move_to(0, 0)
    ctx.line_to(0, H * 0.12)
    ctx.stroke()
    rrect(ctx, -40, H * 0.12, 80, 110, 12)
    fill(ctx, hexc("2a2a2a"))
    rrect(ctx, -28, H * 0.12 + 18, 56, 70, 8)
    fill(ctx, (1, 0.8, 0.45, 0.9))
    ctx.restore()
    glow(ctx, W * 0.55, H * 0.17, 500, hexc("ffc46b"), 0.25)
    # bunk on the left
    ctx.rectangle(-20, H * 0.38, W * 0.22, H * 0.2)
    fill(ctx, hexc("3a2617"))
    ctx.rectangle(-20, H * 0.42, W * 0.2, H * 0.09)
    fill(ctx, lin(0, H * 0.42, 0, H * 0.51, [(0, hexc("7a2f2a")), (1, hexc("4e1c18"))]))
    if o.get("sword"):
        ctx.save()
        ctx.translate(W * 0.14, H * 0.6)
        ctx.rotate(-0.08)
        poly(ctx, [(-130, -6), (150, -4), (175, 0), (150, 4), (-130, 6)])
        fill(ctx, lin(0, -6, 0, 6, [(0, hexc("d9dde2")), (1, hexc("7c838c"))]))
        ellipse(ctx, 40, 0, 18, 3)
        fill(ctx, (0.45, 0.2, 0.12, 0.6))
        rrect(ctx, -150, -22, 14, 44, 4)
        fill(ctx, P["brass"])
        rrect(ctx, -205, -7, 58, 14, 6)
        fill(ctx, hexc("2a1a10"))
        ctx.restore()
        glow(ctx, W * 0.16, H * 0.6, 160, hexc("dfe6ef"), 0.15)
    # shelf with the open, empty sextant case
    ctx.rectangle(W * 0.66, H * 0.47, W * 0.32, 18)
    fill(ctx, hexc("2a1b10"))
    bx, by = W * 0.8, H * 0.42
    rrect(ctx, bx - 110, by - 20, 220, 75, 8)
    fill(ctx, hexc("6b4a2c"))
    rrect(ctx, bx - 95, by - 8, 190, 52, 6)
    fill(ctx, hexc("4d1a22"))
    poly(ctx, [(bx - 70, by + 30), (bx, by - 2), (bx + 70, by + 30)])
    fill(ctx, hexc("3a121a"))
    poly(ctx, [(bx - 110, by - 20), (bx + 110, by - 20), (bx + 100, by - 110), (bx - 100, by - 110)])
    fill(ctx, hexc("7a5634"))
    # table
    poly(ctx, [(W * 0.05, H * 0.62), (W * 0.95, H * 0.62), (W * 1.05, H * 0.86), (-W * 0.05, H * 0.86)])
    fill(ctx, lin(0, H * 0.62, 0, H * 0.86, [(0, hexc("7a5532")), (1, hexc("4a3220"))]))
    ctx.rectangle(-20, H * 0.86, W + 40, H * 0.14)
    fill(ctx, hexc("1c130c"))
    # logbook
    lx, ly = W * 0.6, H * 0.66
    ctx.save()
    ctx.translate(lx, ly)
    ctx.rotate(-0.05)
    rrect(ctx, -200, -90, 400, 180, 8)
    fill(ctx, hexc("3a1a14"))
    for side in (-1, 1):
        rrect(ctx, -190 if side < 0 else 4, -82, 186, 164, 4)
        fill(ctx, hexc("ece2c8"))
    ink = (0.12, 0.13, 0.22, 0.9)
    _text(ctx, "Nov. 1872", -175, -50, 26, ink, bold=True)
    for i, l in enumerate(["23 — viento O.", "24 — mar gruesa", "25 — Sta. María"]):
        _text(ctx, l, -178, -12 + i * 32, 22, ink)
    ctx.set_line_width(1.2)
    for k in range(6):
        ctx.set_source_rgba(0.35, 0.45, 0.6, 0.35)
        ctx.move_to(14, -40 + k * 26)
        ctx.line_to(180, -40 + k * 26)
        ctx.stroke()
    ctx.restore()
    # provisions: bread, plate, bottle, crate
    ellipse(ctx, W * 0.28, H * 0.7, 120, 34)
    fill(ctx, hexc("e8e2d4"))
    ellipse(ctx, W * 0.28, H * 0.69, 70, 30)
    fill(ctx, hexc("b07a3e"))
    ctx.set_line_width(3)
    ctx.set_source_rgba(0.4, 0.25, 0.1, 1)
    for k in range(3):
        ctx.move_to(W * 0.28 - 40 + k * 30, H * 0.675)
        ctx.line_to(W * 0.28 - 30 + k * 30, H * 0.7)
    ctx.stroke()
    rrect(ctx, W * 0.42, H * 0.6, 44, 110, 14)
    fill(ctx, lin(W * 0.42, 0, W * 0.42 + 44, 0, [(0, hexc("2f5a3a")), (1, hexc("15291b"))]))
    rrect(ctx, W * 0.06, H * 0.88, 260, 160, 8)
    fill(ctx, hexc("6b4a2c"))
    for k in range(3):
        ctx.arc(W * 0.06 + 60 + k * 70, H * 0.885, 30, math.pi, TAU)
        fill(ctx, hexc("c9a46a"))
    ctx.rectangle(0, 0, W, H)
    fill(ctx, rad(W * 0.55, H * 0.3, 100, H, [(0, (0, 0, 0, 0)), (1, (0, 0, 0, 0.45))]))


def sc_hold(ctx, t, o):
    """Looking down into the dark cargo hold: barrels, sloshing water, a shaft of light from the hatch."""
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, 0, H, [(0, hexc("0c0a08")), (1, hexc("050404"))]))
    for k in range(7):
        y = H * 0.08 + k * H * 0.12
        ctx.rectangle(0, y, W, 26)
        fill(ctx, (0.18, 0.12, 0.08, 0.6))
    rnd = np.random.default_rng(12)
    for r in range(4):
        for c in range(5):
            x = W * (0.12 + c * 0.2) + (r % 2) * W * 0.1
            y = H * (0.3 + r * 0.12)
            rr = 85
            empty = o.get("empty") and r == 2 and c in (2, 3)
            ctx.arc(x, y, rr, 0, TAU)
            if empty:
                fill(ctx, rad(x, y, 5, rr, [(0, hexc("020202")), (0.75, hexc("120c07")), (1, hexc("6b4a2c"))]))
            else:
                fill(ctx, rad(x - 20, y - 20, 5, rr, [(0, hexc("7a5532")), (1, hexc("2a1a0e"))]))
            ctx.set_line_width(8)
            ctx.set_source_rgba(0.15, 0.15, 0.15, 1)
            ctx.arc(x, y, rr - 8, 0, TAU)
            ctx.stroke()
            ctx.arc(x, y, rr * 0.45, 0, TAU)
            ctx.set_line_width(3)
            ctx.set_source_rgba(0, 0, 0, 0.3)
            ctx.stroke()
    # water sloshing over the floor
    lvl = H * 0.8 + math.sin(t * 1.2) * 20
    ctx.move_to(-20, lvl)
    for i in range(13):
        ctx.line_to(i * W / 12, lvl + math.sin(t * 2 + i) * 14)
    ctx.line_to(W + 20, H + 20)
    ctx.line_to(-20, H + 20)
    ctx.close_path()
    fill(ctx, lin(0, lvl, 0, H, [(0, (0.15, 0.22, 0.3, 0.95)), (1, (0.04, 0.06, 0.09, 1))]))
    for k in range(8):
        ellipse(ctx, W * (0.1 + k * 0.12), lvl + 20 + math.sin(t * 2 + k) * 8, 50, 6)
        fill(ctx, (0.6, 0.72, 0.85, 0.3))
    if o.get("loose"):
        bx = W * 0.5 + math.sin(t * 1.3) * W * 0.25
        ctx.save()
        ctx.translate(bx, lvl - 40)
        ctx.rotate(math.sin(t * 1.3) * 1.2)
        rrect(ctx, -110, -75, 220, 150, 40)
        fill(ctx, lin(-110, 0, 110, 0, [(0, hexc("8a6038")), (1, hexc("3a2617"))]))
        for k in (-0.6, 0.6):
            ctx.rectangle(110 * k - 6, -75, 12, 150)
            fill(ctx, hexc("2b2b2b"))
        ctx.restore()
        for k in range(6):
            ctx.arc(bx + (k - 3) * 30, lvl - 5, 5 + (k % 3) * 3, 0, TAU)
            ctx.set_source_rgba(0.85, 0.9, 1, 0.5)
            ctx.fill()
    if o.get("lantern"):
        fl = 1 + 0.08 * math.sin(t * 12)
        ctx.rectangle(0, 0, W, H)
        fill(ctx, rad(W * 0.5, H * 0.75, 50, H * 0.8 * fl, [(0, (1, 0.7, 0.35, 0.35)), (0.6, (1, 0.6, 0.3, 0.08)), (1, (0, 0, 0, 0.35))]))
        return
    # shaft of daylight from the hatch
    poly(ctx, [(W * 0.35, 0), (W * 0.65, 0), (W * 0.8, H), (W * 0.25, H)])
    fill(ctx, lin(0, 0, 0, H, [(0, (0.75, 0.82, 0.9, 0.28)), (1, (0.75, 0.82, 0.9, 0.0))]))
    for k in range(40):
        x = W * 0.35 + rnd.random() * W * 0.35 + math.sin(t * 0.3 + k) * 20
        y = (rnd.random() * H + t * 15) % H
        ctx.arc(x, y, 2 + rnd.random() * 2, 0, TAU)
        ctx.set_source_rgba(0.9, 0.92, 1, 0.3)
        ctx.fill()


def sc_gibraltar(ctx, t, o):
    sky(ctx, hexc("2d3550"), hexc("e6a77a"), H * 0.5)
    glow(ctx, W * 0.8, H * 0.47, 380, hexc("ffd2a0"), 0.5)
    clouds(ctx, t, 180, 6, (0.75, 0.6, 0.58, 0.35), 8, 1.2, 71.0)
    # the Rock
    # the Rock: sheer north face on the left, long ridge sloping down to the south
    rock = [(W * 0.08, H * 0.5), (W * 0.1, H * 0.34), (W * 0.13, H * 0.24), (W * 0.16, H * 0.2), (W * 0.2, H * 0.21),
            (W * 0.3, H * 0.23), (W * 0.42, H * 0.25), (W * 0.55, H * 0.29), (W * 0.68, H * 0.35), (W * 0.82, H * 0.42),
            (W * 0.95, H * 0.47), (W * 1.05, H * 0.5)]
    poly(ctx, rock)
    fill(ctx, lin(0, H * 0.2, 0, H * 0.5, [(0, hexc("575069")), (1, hexc("2a2836"))]))
    poly(ctx, [(W * 0.08, H * 0.5), (W * 0.1, H * 0.34), (W * 0.13, H * 0.24), (W * 0.16, H * 0.2), (W * 0.18, H * 0.3), (W * 0.15, H * 0.5)])
    fill(ctx, (0, 0, 0, 0.3))
    ctx.move_to(W * 0.16, H * 0.2)
    for x_, y_ in rock[4:10]:
        ctx.line_to(x_, y_)
    ctx.set_line_width(5)
    ctx.set_source_rgba(1, 0.82, 0.62, 0.45)
    ctx.stroke()
    for k in range(9):
        x_ = W * (0.22 + k * 0.08)
        ctx.move_to(x_, H * (0.23 + k * 0.025))
        ctx.line_to(x_ - 20, H * (0.3 + k * 0.02))
    ctx.set_line_width(3)
    ctx.set_source_rgba(0, 0, 0, 0.15)
    ctx.stroke()
    # town
    rnd = np.random.default_rng(3)
    for k in range(26):
        x = W * 0.02 + k * W * 0.03
        hgt = 30 + rnd.random() * 50
        ctx.rectangle(x, H * 0.5 - hgt, W * 0.026, hgt)
        fill(ctx, mix(hexc("d9c7b0"), hexc("8a7a6a"), rnd.random() * 0.6))
        if rnd.random() < 0.4:
            ctx.rectangle(x + 8, H * 0.5 - hgt + 12, 8, 10)
            fill(ctx, hexc("ffcf7a"))
    sea(ctx, t, H * 0.5, [hexc("6a7f99"), hexc("3a5068"), hexc("1d2c3e")], amp=12, bands=6, speed=0.7)
    for k in range(8):
        ellipse(ctx, W * 0.8 + math.sin(t + k) * 10, H * (0.52 + k * 0.02), 120 - k * 10, 4)
        fill(ctx, (1, 0.85, 0.6, 0.35))
    brig(ctx, W * 0.42, H * 0.62, 0.55, t * 0.5)


SCENES_MC = {"gibraltar": sc_gibraltar, "ocean": sc_ocean, "rowboat": sc_rowboat, "mcdeck": sc_mcdeck, "mccabin": sc_mccabin, "hold": sc_hold}

# ------------------------------------------------------------------ Roanoke scenes
def pine(ctx, x, base, h, t=0.0, col=None, seed=0):
    col = col or hexc("2f4a33")
    sway = math.sin(t * 0.9 + seed) * h * 0.01
    ctx.rectangle(x - h * 0.025, base - h * 0.35, h * 0.05, h * 0.35)
    fill(ctx, hexc("3a2a1c"))
    for k in range(4):
        f = k / 4
        w = h * (0.34 - f * 0.07)
        y0 = base - h * (0.25 + f * 0.2)
        poly(ctx, [(x - w + sway * f, y0), (x + sway * (f + 0.3), y0 - h * 0.38), (x + w + sway * f, y0)])
        fill(ctx, lin(x - w, 0, x + w, 0, [(0, mix(col, (1, 1, 1, 1), 0.08)), (1, mix(col, (0, 0, 0, 1), 0.35))]))


def treeline(ctx, y, t, n=26, hmin=160, hmax=320, col=None, seed=1, x0=-60, x1=None):
    x1 = W + 60 if x1 is None else x1
    rnd = np.random.default_rng(seed)
    pts = sorted([(x0 + rnd.random() * (x1 - x0), hmin + rnd.random() * (hmax - hmin)) for _ in range(n)], key=lambda p: -p[1])
    for x, h in pts:
        pine(ctx, x, y + rnd.random() * 20, h, t, col, seed=x)


def _day(ctx, t, hor):
    sky(ctx, hexc("6f8fae"), hexc("d9d2bd"), H * hor)
    clouds(ctx, t, 180, 6, (0.95, 0.95, 0.95, 0.55), 8, 1.2, 81.0)


def _night(ctx, t, hor):
    sky(ctx, hexc("03050a"), hexc("1a2538"), H * hor)
    rnd = np.random.default_rng(4)
    for k in range(70):
        ctx.arc(rnd.random() * W, rnd.random() * H * hor * 0.8, 1 + rnd.random() * 2, 0, TAU)
        ctx.set_source_rgba(1, 1, 1, 0.4 + 0.5 * abs(math.sin(t * 1.5 + k)))
        ctx.fill()


def sc_rkshore(ctx, t, o):
    night = o.get("night")
    hor = 0.52
    (_night if night else _day)(ctx, t, hor)
    if o.get("far"):
        sea(ctx, t, H * hor, [hexc("5b7a96"), hexc("33506b"), hexc("1a2c3f")], amp=14, bands=6, speed=0.8)
        poly(ctx, [(W * 0.55, H * hor + 2), (W * 0.7, H * hor - 18), (W * 0.95, H * hor - 14), (W * 1.05, H * hor + 2)])
        fill(ctx, hexc("3b4f48"))
        _text(ctx, "CROATOAN", W * 0.62, H * hor - 40, 34, (1, 1, 1, 0.55), font="Playfair Display")
        return
    # island: low sandy shore with a dense pine forest
    poly(ctx, [(-40, H * hor + 10), (W * 0.1, H * hor - 20), (W * 0.9, H * hor - 26), (W + 40, H * hor + 10)])
    fill(ctx, hexc("1f2b25") if night else hexc("4c6b4a"))
    treeline(ctx, H * hor - 10, t, n=40, hmin=90, hmax=200, col=hexc("142019") if night else hexc("2f4a33"), seed=2)
    if o.get("smoke"):
        for k in range(14):
            ph = (t * 0.08 + k / 14) % 1.0
            x = W * 0.58 + math.sin(ph * 6 + k) * 40 + ph * 160
            y = H * hor - 120 - ph * H * 0.35
            ellipse(ctx, x, y, 50 + ph * 140, 40 + ph * 90)
            ctx.set_source_rgba(0.55, 0.58, 0.62, 0.35 * (1 - ph))
            ctx.fill()
        glow(ctx, W * 0.58, H * hor - 90, 120, hexc("ff9a4a"), 0.5)
    ctx.rectangle(-20, H * hor + 4, W + 40, 18)
    fill(ctx, hexc("2c3a3a") if night else hexc("d8c9a2"))
    sea(ctx, t, H * hor + 20, [hexc("1e3048"), hexc("122035"), hexc("080f1b")] if night else [hexc("5b7a96"), hexc("33506b"), hexc("1a2c3f")], amp=14, bands=6, speed=0.8)
    if night:
        ctx.rectangle(0, 0, W, H)
        fill(ctx, (0.02, 0.03, 0.07, 0.2))


def sc_rkbeach(ctx, t, o):
    """Sandy shore at dawn, forest edge, footprints, and a tree with C R O carved in its bark."""
    _day(ctx, t, 0.4)
    sea(ctx, t, H * 0.4, [hexc("6a88a3"), hexc("3a5874")], amp=8, bands=3, speed=0.6)
    poly(ctx, [(-40, H * 0.43), (W + 40, H * 0.45), (W + 40, H + 20), (-40, H + 20)])
    fill(ctx, lin(0, H * 0.43, 0, H, [(0, hexc("e6d7b0")), (1, hexc("b99f6e"))]))
    for k in range(4):
        y = H * (0.44 + k * 0.012)
        ctx.move_to(-40, y)
        for i in range(12):
            ctx.line_to(i * W / 11, y + math.sin(t * 1.5 + i + k) * 5)
        ctx.set_line_width(3)
        ctx.set_source_rgba(1, 1, 1, 0.5 - k * 0.1)
        ctx.stroke()
    treeline(ctx, H * 0.47, t, n=16, hmin=260, hmax=420, seed=7, x0=W * 0.35)
    # the carved tree (oak-like trunk) on the right
    tx = W * 0.7
    poly(ctx, [(tx - 90, H * 0.95), (tx - 60, H * 0.1), (tx + 60, H * 0.1), (tx + 90, H * 0.95)])
    fill(ctx, lin(tx - 90, 0, tx + 90, 0, [(0, hexc("6b5640")), (0.5, hexc("4d3c2b")), (1, hexc("2c2218"))]))
    ctx.set_line_width(4)
    for k in range(14):
        ctx.set_source_rgba(0, 0, 0, 0.25)
        x = tx - 70 + k * 10
        ctx.move_to(x, H * 0.12)
        ctx.curve_to(x + 8, H * 0.4, x - 6, H * 0.7, x + 4, H * 0.94)
        ctx.stroke()
    rrect(ctx, tx - 80, H * 0.4, 160, 120, 12)
    fill(ctx, hexc("d9c39a"))
    _text(ctx, "C R O", tx - 66, H * 0.4 + 84, 50, (0.25, 0.17, 0.1, 1), font="Playfair Display", bold=True)
    ellipse(ctx, tx, H * 0.06, 360, 160)
    fill(ctx, hexc("2f4a33"))
    ellipse(ctx, tx - 160, H * 0.1, 220, 110)
    fill(ctx, hexc("3a5a3d"))
    if o.get("prints") or True:
        for k in range(10):
            x = W * (0.2 + k * 0.05) + (k % 2) * 30
            y = H * (0.9 - k * 0.04)
            sc = 1 - k * 0.06
            ellipse(ctx, x, y, 16 * sc, 32 * sc)
            fill(ctx, (0.55, 0.45, 0.3, 0.5))


def sc_rkfort(ctx, t, o):
    """The abandoned settlement: a palisade of sharpened logs, an empty clearing; one gate post with CROATOAN carved on it."""
    _day(ctx, t, 0.45)
    treeline(ctx, H * 0.45, t, n=30, hmin=180, hmax=320, seed=11)
    poly(ctx, [(-40, H * 0.44), (W + 40, H * 0.44), (W + 40, H + 20), (-40, H + 20)])
    fill(ctx, lin(0, H * 0.44, 0, H, [(0, hexc("7d8a56")), (1, hexc("4d5a33"))]))
    rnd = np.random.default_rng(13)
    for k in range(120):
        x, y = rnd.random() * W, H * 0.45 + rnd.random() * H * 0.55
        ctx.move_to(x, y)
        ctx.line_to(x + 4, y - 14 - rnd.random() * 20)
        ctx.set_line_width(3)
        ctx.set_source_rgba(0.35, 0.45, 0.22, 0.7)
        ctx.stroke()
    # remains of dismantled houses: square outlines in the grass, a few planks
    for (hx, hy, hw) in [(0.18, 0.72, 0.22), (0.62, 0.8, 0.26)]:
        poly(ctx, [(W * hx, H * hy), (W * (hx + hw), H * hy), (W * (hx + hw + 0.03), H * (hy + 0.06)), (W * (hx - 0.03), H * (hy + 0.06))])
        ctx.set_line_width(6)
        ctx.set_source_rgba(0.3, 0.22, 0.12, 0.8)
        ctx.stroke()
    for k in range(4):
        ctx.save()
        ctx.translate(W * (0.25 + k * 0.12), H * (0.86 + (k % 2) * 0.03))
        ctx.rotate(0.3 * (k - 1.5))
        rrect(ctx, -90, -10, 180, 20, 4)
        fill(ctx, hexc("7a5a3a"))
        ctx.restore()
    if o.get("chests"):
        # dug-up trench with broken open chests and scattered papers
        ellipse(ctx, W * 0.45, H * 0.86, W * 0.42, H * 0.07)
        fill(ctx, hexc("3a2a1a"))
        for k, (cx_, cy_, rot) in enumerate([(0.3, 0.84, -0.15), (0.58, 0.87, 0.12)]):
            ctx.save()
            ctx.translate(W * cx_, H * cy_)
            ctx.rotate(rot)
            rrect(ctx, -130, -70, 260, 120, 8)
            fill(ctx, lin(-130, 0, 130, 0, [(0, hexc("7a5532")), (1, hexc("3a2617"))]))
            for b_ in (-0.6, 0.6):
                ctx.rectangle(130 * b_ - 8, -70, 16, 120)
                fill(ctx, hexc("2b2b2b"))
            poly(ctx, [(-130, -70), (130, -70), (110, -170), (-150, -150)])
            fill(ctx, hexc("5a3d24"))
            ctx.rectangle(-110, -60, 220, 30)
            fill(ctx, hexc("0e0a06"))
            ctx.restore()
        rnd = np.random.default_rng(31)
        for k in range(14):
            ctx.save()
            ctx.translate(W * (0.12 + rnd.random() * 0.7), H * (0.78 + rnd.random() * 0.15))
            ctx.rotate(rnd.random() * 2 - 1)
            ctx.rectangle(-34, -24, 68, 48)
            fill(ctx, hexc("efe6cf"))
            ctx.set_line_width(2)
            ctx.set_source_rgba(0.3, 0.3, 0.4, 0.5)
            for j in range(4):
                ctx.move_to(-26, -14 + j * 10)
                ctx.line_to(26, -14 + j * 10)
            ctx.stroke()
            ctx.restore()
        ax, ay = W * 0.78, H * 0.89
        ellipse(ctx, ax, ay + 28, 120, 18)
        fill(ctx, (0, 0, 0, 0.3))
        ctx.move_to(ax - 110, ay + 20)
        ctx.curve_to(ax - 90, ay + 5, ax - 60, ay, ax - 55, ay - 10)
        ctx.curve_to(ax - 50, ay - 80, ax + 50, ay - 80, ax + 55, ay - 10)
        ctx.curve_to(ax + 60, ay, ax + 90, ay + 5, ax + 110, ay + 20)
        ctx.curve_to(ax + 40, ay + 30, ax - 40, ay + 30, ax - 110, ay + 20)
        fill(ctx, lin(ax - 110, 0, ax + 110, 0, [(0, hexc("8a5a34")), (0.45, hexc("a26b3c")), (1, hexc("4d3018"))]))
        ctx.move_to(ax - 6, ay - 68)
        ctx.curve_to(ax - 4, ay - 100, ax + 4, ay - 100, ax + 6, ay - 68)
        fill(ctx, hexc("6b4426"))
        rnd2 = np.random.default_rng(41)
        for k in range(30):
            ctx.arc(ax + (rnd2.random() - 0.5) * 180, ay - rnd2.random() * 60, 3 + rnd2.random() * 6, 0, TAU)
            ctx.set_source_rgba(0.45, 0.22, 0.08, 0.6)
            ctx.fill()
    # palisade
    py = H * 0.58
    for k in range(18):
        x = W * (-0.02 + k * 0.06)
        if 0.52 < k * 0.06 < 0.66:
            continue
        hgt = 300 + (k % 3) * 20
        poly(ctx, [(x - 26, py), (x - 26, py - hgt), (x, py - hgt - 40), (x + 26, py - hgt), (x + 26, py)])
        fill(ctx, lin(x - 26, 0, x + 26, 0, [(0, hexc("8a6a48")), (1, hexc("4a3622"))]))
        ctx.set_line_width(2)
        ctx.set_source_rgba(0, 0, 0, 0.25)
        ctx.move_to(x - 6, py - hgt + 20)
        ctx.line_to(x - 4, py - 20)
        ctx.stroke()
    ctx.rectangle(-20, py - 200, W + 40, 16)
    fill(ctx, hexc("3a2a1a"))
    # gate posts, the right one with CROATOAN carved down it
    for gx in (0.5, 0.62):
        x = W * gx
        poly(ctx, [(x - 34, py + 10), (x - 34, py - 420), (x, py - 470), (x + 34, py - 420), (x + 34, py + 10)])
        fill(ctx, lin(x - 34, 0, x + 34, 0, [(0, hexc("9a7a56")), (1, hexc("5a4128"))]))
    x = W * 0.62
    rrect(ctx, x - 24, py - 400, 48, 380, 6)
    fill(ctx, hexc("d9c39a"))
    for i, ch in enumerate("CROATOAN"):
        _text(ctx, ch, x - 14, py - 360 + i * 46, 42, (0.25, 0.17, 0.1, 1), font="Playfair Display", bold=True)


def sc_rkforest(ctx, t, o):
    """Dense dark woods; with shadow=True a figure slips between the trunks."""
    sky(ctx, hexc("1f2b25"), hexc("4a5a48"), H * 0.6)
    for layer, (col, n, hmin, hmax, y) in enumerate([(hexc("2b3b30"), 30, 500, 800, H * 0.62), (hexc("1d2a21"), 18, 700, 1100, H * 0.75)]):
        rnd = np.random.default_rng(20 + layer)
        for k in range(n):
            x = rnd.random() * W
            w = 30 + layer * 30 + rnd.random() * 30
            ctx.rectangle(x - w / 2, 0, w, y)
            fill(ctx, lin(x - w / 2, 0, x + w / 2, 0, [(0, mix(col, (1, 1, 1, 1), 0.08)), (1, mix(col, (0, 0, 0, 1), 0.4))]))
        ctx.rectangle(0, y - 40, W, H - y + 40)
        fill(ctx, mix(col, (0, 0, 0, 1), 0.2))
    if o.get("shadow"):
        sx = W * (0.25 + 0.5 * ((t * 0.12) % 1.0))
        ellipse(ctx, sx, H * 0.55, 260, 380)
        fill(ctx, rad(sx, H * 0.55, 20, 380, [(0, (0.62, 0.7, 0.66, 0.55)), (1, (0.62, 0.7, 0.66, 0.0))]))
        ctx.save()
        ctx.translate(sx, H * 0.7)
        ctx.scale(1.4, 1.4)
        ellipse(ctx, 0, -330, 46, 56)
        fill(ctx, (0.01, 0.01, 0.01, 0.97))
        ctx.move_to(-20, -285)
        ctx.curve_to(-70, -280, -95, -250, -98, -200)
        ctx.curve_to(-105, -120, -120, -50, -130, 0)
        ctx.line_to(130, 0)
        ctx.curve_to(120, -50, 105, -120, 98, -200)
        ctx.curve_to(95, -250, 70, -280, 20, -285)
        ctx.close_path()
        fill(ctx, (0.01, 0.01, 0.01, 0.97))
        ctx.move_to(-55, -385)
        ctx.curve_to(-60, -330, -50, -300, -30, -285)
        ctx.line_to(30, -285)
        ctx.curve_to(50, -300, 60, -330, 55, -385)
        ctx.curve_to(40, -420, -40, -420, -55, -385)
        fill(ctx, (0.01, 0.01, 0.01, 0.97))
        ctx.restore()
        # nearer trunks pass in front of it
        for x in (W * 0.4, W * 0.75):
            ctx.rectangle(x - 45, 0, 90, H * 0.75)
            fill(ctx, lin(x - 45, 0, x + 45, 0, [(0, hexc("2e3f33")), (1, hexc("101812"))]))
    if o.get("prints"):
        for k in range(22):
            x = W * (0.3 + (k % 5) * 0.1) + (k % 2) * 25 + (k // 5) * 30
            y = H * (0.97 - (k // 5) * 0.06 - (k % 2) * 0.015)
            sc = 1 - (k // 5) * 0.15
            ellipse(ctx, x, y, 14 * sc, 28 * sc)
            fill(ctx, (0.05, 0.07, 0.05, 0.75))
    for k in range(6):
        y = H * (0.55 + k * 0.07)
        ellipse(ctx, W * 0.5 + math.sin(t * 0.2 + k) * 200, y, W * 0.8, 60)
        fill(ctx, (0.75, 0.8, 0.78, 0.08))
    ctx.rectangle(0, 0, W, H)
    fill(ctx, rad(W / 2, H / 2, 200, H * 0.8, [(0, (0, 0, 0, 0)), (1, (0, 0, 0, 0.5))]))


SCENES_RK = {"rkshore": sc_rkshore, "rkbeach": sc_rkbeach, "rkfort": sc_rkfort, "rkforest": sc_rkforest}

# ------------------------------------------------------------------ Oak Island scenes
def oak(ctx, x, base, h, t=0.0):
    """A big old oak: thick trunk, a sawn-off branch with an old ship's pulley block hanging from it."""
    ctx.move_to(x - h * 0.09, base)
    ctx.curve_to(x - h * 0.07, base - h * 0.3, x - h * 0.06, base - h * 0.5, x - h * 0.05, base - h * 0.62)
    ctx.line_to(x + h * 0.05, base - h * 0.62)
    ctx.curve_to(x + h * 0.06, base - h * 0.5, x + h * 0.07, base - h * 0.3, x + h * 0.1, base)
    ctx.close_path()
    fill(ctx, lin(x - h * 0.09, 0, x + h * 0.1, 0, [(0, hexc("6b5640")), (0.5, hexc("4d3c2b")), (1, hexc("2c2218"))]))
    ctx.set_line_width(3)
    for k in range(9):
        ctx.set_source_rgba(0, 0, 0, 0.22)
        xx = x - h * 0.06 + k * h * 0.015
        ctx.move_to(xx, base - h * 0.6)
        ctx.curve_to(xx + 6, base - h * 0.4, xx - 4, base - h * 0.2, xx + 3, base)
        ctx.stroke()
    # the sawn branch reaching right, cut flat at the end
    ctx.move_to(x + h * 0.03, base - h * 0.5)
    ctx.curve_to(x + h * 0.12, base - h * 0.55, x + h * 0.2, base - h * 0.58, x + h * 0.28, base - h * 0.585)
    ctx.line_to(x + h * 0.28, base - h * 0.545)
    ctx.curve_to(x + h * 0.2, base - h * 0.54, x + h * 0.12, base - h * 0.5, x + h * 0.04, base - h * 0.45)
    ctx.close_path()
    fill(ctx, hexc("4d3c2b"))
    ellipse(ctx, x + h * 0.28, base - h * 0.565, h * 0.008, h * 0.02)
    fill(ctx, hexc("c9a46a"))
    # pulley block swaying on its rope
    px, py = x + h * 0.25, base - h * 0.55
    sw = math.sin(t * 1.3) * 0.12
    ctx.save()
    ctx.translate(px, py)
    ctx.rotate(sw)
    ctx.set_line_width(4)
    ctx.set_source_rgba(0.6, 0.5, 0.32, 1)
    ctx.move_to(0, 0)
    ctx.line_to(0, h * 0.09)
    ctx.stroke()
    rrect(ctx, -h * 0.025, h * 0.09, h * 0.05, h * 0.07, h * 0.015)
    fill(ctx, hexc("3a2a1a"))
    ctx.arc(0, h * 0.125, h * 0.014, 0, TAU)
    fill(ctx, hexc("6b6a62"))
    ctx.restore()
    # crown
    for (dx, dy, r, c) in [(-0.25, -0.75, 0.25, "2f4a33"), (0.1, -0.85, 0.3, "3a5a3d"), (-0.05, -0.7, 0.22, "456b47"), (0.3, -0.72, 0.2, "2f4a33")]:
        ellipse(ctx, x + h * dx, base + h * dy, h * r, h * r * 0.75)
        fill(ctx, hexc(c))


def sc_oishore(ctx, t, o):
    if o.get("tunnel"):
        # cross-section: the island, the shaft, and a flood tunnel from the beach
        ctx.rectangle(0, 0, W, H)
        fill(ctx, lin(0, 0, 0, H * 0.35, [(0, hexc("6f8fae")), (1, hexc("d9d2bd"))]))
        sea(ctx, t, H * 0.35, [hexc("5b7a96"), hexc("33506b")], amp=8, bands=3, speed=0.8)
        poly(ctx, [(-40, H * 0.33), (W * 0.55, H * 0.3), (W * 0.72, H * 0.36), (W + 40, H * 0.4), (W + 40, H + 20), (-40, H + 20)])
        fill(ctx, lin(0, H * 0.3, 0, H, [(0, hexc("8a6a48")), (0.5, hexc("5e4630")), (1, hexc("3a2a1c"))]))
        for k in range(6):
            ctx.move_to(-40, H * (0.4 + k * 0.1))
            ctx.curve_to(W * 0.3, H * (0.39 + k * 0.1), W * 0.6, H * (0.42 + k * 0.1), W + 40, H * (0.43 + k * 0.1))
            ctx.set_line_width(3)
            ctx.set_source_rgba(0, 0, 0, 0.15)
            ctx.stroke()
        treeline(ctx, H * 0.31, t, n=12, hmin=60, hmax=110, seed=8, x0=0, x1=W * 0.5)
        sx = W * 0.28
        ctx.rectangle(sx - 50, H * 0.31, 100, H * 0.6)
        fill(ctx, hexc("1c140d"))
        for k in range(6):
            ctx.rectangle(sx - 50, H * (0.36 + k * 0.085), 100, 14)
            fill(ctx, hexc("8a6a48"))
        lvl = H * 0.42 + math.sin(t * 1.5) * 8
        ctx.rectangle(sx - 50, lvl, 100, H * 0.91 - lvl)
        fill(ctx, (0.25, 0.42, 0.6, 0.85))
        ctx.move_to(sx + 50, H * 0.86)
        ctx.curve_to(W * 0.5, H * 0.82, W * 0.7, H * 0.6, W * 0.8, H * 0.39)
        ctx.set_line_width(36)
        ctx.set_source_rgba(0.25, 0.42, 0.6, 0.9)
        ctx.stroke()
        for k in range(8):
            f = ((t * 0.25 + k / 8) % 1.0)
            x_ = W * 0.8 - (W * 0.8 - sx - 50) * f
            y_ = H * 0.39 + (H * 0.86 - H * 0.39) * (f ** 0.7)
            ctx.arc(x_, y_, 8, 0, TAU)
            ctx.set_source_rgba(0.85, 0.95, 1, 0.7)
            ctx.fill()
        _text(ctx, "?", sx - 18, H * 0.96, 70, (1, 0.85, 0.4, 1), font="Playfair Display", bold=True)
        return
    _day(ctx, t, 0.52)
    sea(ctx, t, H * 0.52, [hexc("5b7a96"), hexc("33506b"), hexc("1a2c3f")], amp=14, bands=6, speed=0.8)
    poly(ctx, [(W * 0.08, H * 0.53), (W * 0.2, H * 0.47), (W * 0.75, H * 0.46), (W * 0.92, H * 0.53)])
    fill(ctx, hexc("4c6b4a"))
    treeline(ctx, H * 0.48, t, n=24, hmin=80, hmax=170, seed=9, x0=W * 0.14, x1=W * 0.86)
    ellipse(ctx, W * 0.5, H * 0.53, W * 0.44, 12)
    fill(ctx, hexc("d8c9a2"))


def sc_oiclear(ctx, t, o):
    night = o.get("night")
    (_night if night else _day)(ctx, t, 0.5)
    treeline(ctx, H * 0.52, t, n=26, hmin=280, hmax=480, seed=12, col=hexc("142019") if night else None)
    poly(ctx, [(-40, H * 0.5), (W + 40, H * 0.5), (W + 40, H + 20), (-40, H + 20)])
    fill(ctx, lin(0, H * 0.5, 0, H, [(0, hexc("2b3a24") if night else hexc("7d8a56")), (1, hexc("1a2416") if night else hexc("4d5a33"))]))
    oak(ctx, W * 0.38, H * 0.95, H * 0.9, t)
    if o.get("hole"):
        for hx in ([0.74] + ([0.93] if o.get("hole2") else [])):
            ellipse(ctx, W * hx, H * 0.82, 170, 60)
            fill(ctx, hexc("3a2a1a"))
            ellipse(ctx, W * hx, H * 0.83, 130, 42)
            fill(ctx, hexc("0a0705"))
            for sx_ in (-1, 1):
                ctx.rectangle(W * hx + sx_ * 140 - 10, H * 0.8, 20, 50)
                fill(ctx, hexc("6b4a2c"))
        if o.get("crane"):
            ctx.set_line_width(14)
            ctx.set_source_rgba(0.35, 0.25, 0.15, 1)
            for dx in (-150, 0, 150):
                ctx.move_to(W * 0.74 + dx, H * 0.86)
                ctx.line_to(W * 0.74, H * 0.6)
            ctx.stroke()
            ctx.set_line_width(4)
            ctx.set_source_rgba(0.7, 0.62, 0.42, 1)
            ctx.move_to(W * 0.74, H * 0.6)
            ctx.line_to(W * 0.74, H * 0.8 + math.sin(t) * 10)
            ctx.stroke()
    else:
        ellipse(ctx, W * 0.74, H * 0.83, 160, 48)
        fill(ctx, rad(W * 0.74, H * 0.83, 10, 160, [(0, (0.22, 0.15, 0.07, 0.85)), (1, (0.22, 0.15, 0.07, 0.0))]))
    if night:
        ctx.rectangle(0, 0, W, H)
        fill(ctx, (0.02, 0.03, 0.07, 0.45))


def sc_oipit(ctx, t, o):
    """Looking down the shaft. depth 0..4 shows what has been dug through; flood fills it with sea water."""
    d = o.get("depth", 0)
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, 0, H, [(0, hexc("6b5038")), (1, hexc("2a1d12"))]))
    # perspective walls of the square shaft
    cx, cy = W / 2, H * 0.55
    inner = max(60, 420 - d * 80)
    for k in range(4):
        pts = [[(0, 0), (W, 0), (cx + inner, cy - inner), (cx - inner, cy - inner)],
               [(W, 0), (W, H), (cx + inner, cy + inner), (cx + inner, cy - inner)],
               [(W, H), (0, H), (cx - inner, cy + inner), (cx + inner, cy + inner)],
               [(0, H), (0, 0), (cx - inner, cy - inner), (cx - inner, cy + inner)]][k]
        poly(ctx, pts)
        fill(ctx, [hexc("7a5c40"), hexc("5e4630"), hexc("4a3624"), hexc("6b5038")][k])
    # spade marks
    rnd = np.random.default_rng(3)
    for k in range(60):
        x, y = rnd.random() * W, rnd.random() * H
        ctx.move_to(x, y)
        ctx.line_to(x + 20, y + 6)
        ctx.set_line_width(3)
        ctx.set_source_rgba(0, 0, 0, 0.15)
        ctx.stroke()
    # layers seen on the walls: oak platforms every 3 m
    for k in range(min(d, 4)):
        f = (k + 1) / (d + 1.5)
        s_ = W / 2 - (W / 2 - inner) * f
        ctx.rectangle(cx - s_, cy - s_ * (H / W) * 0.0 - s_, 2 * s_, 2 * s_)
        ctx.set_line_width(max(6, 30 * (1 - f)))
        ctx.set_source_rgba(0.55, 0.4, 0.25, 1)
        ctx.stroke()
    # bottom
    ctx.rectangle(cx - inner, cy - inner, 2 * inner, 2 * inner)
    fill(ctx, hexc("1a120b") if d >= 4 else hexc("3a2a1a"))
    if d == 1:
        for i in range(3):
            for j in range(3):
                rrect(ctx, cx - inner + 10 + i * inner * 0.66, cy - inner + 10 + j * inner * 0.66, inner * 0.62, inner * 0.62, 10)
                fill(ctx, mix(hexc("8f8a80"), hexc("5d5a54"), ((i + j) % 2) * 0.5))
    if d in (2, 3):
        for i in range(6):
            rrect(ctx, cx - inner, cy - inner + i * inner * 2 / 6, 2 * inner, inner * 2 / 6 - 6, 8)
            fill(ctx, lin(cx - inner, 0, cx + inner, 0, [(0, hexc("8a6a48")), (1, hexc("5a4128"))]))
    if o.get("lantern"):
        fl = 1 + 0.08 * math.sin(t * 12)
        ctx.rectangle(0, 0, W, H)
        fill(ctx, rad(cx, cy, 30, H * 0.7 * fl, [(0, (1, 0.7, 0.35, 0.3)), (1, (0, 0, 0, 0.55))]))
    if o.get("flood"):
        lvl = 1.0
        ctx.rectangle(0, 0, W, H)
        fill(ctx, (0.12, 0.25, 0.36, 0.55))
        ctx.rectangle(cx - inner - 300, cy - inner - 300, 2 * inner + 600, 2 * inner + 600)
        fill(ctx, (0.1, 0.22, 0.32, 0.6))
        for k in range(10):
            ph = (t * 0.6 + k * 0.1) % 1.0
            ellipse(ctx, cx + math.sin(k * 2.1) * inner, cy + math.cos(k * 1.7) * inner, 40 + ph * 200, 14 + ph * 70)
            ctx.set_line_width(3)
            ctx.set_source_rgba(0.8, 0.9, 1, 0.5 * (1 - ph))
            ctx.stroke()


def sc_oistone(ctx, t, o):
    """The flat stone found deep in the pit, carved with unknown symbols."""
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, 0, H, [(0, hexc("3a2a1a")), (1, hexc("1a120b"))]))
    rnd = np.random.default_rng(6)
    for k in range(80):
        ctx.arc(rnd.random() * W, rnd.random() * H, 3 + rnd.random() * 10, 0, TAU)
        ctx.set_source_rgba(0, 0, 0, 0.2)
        ctx.fill()
    sx, sy, sw, sh = W * 0.15, H * 0.36, W * 0.7, H * 0.28
    poly(ctx, [(sx, sy + 20), (sx + 40, sy), (sx + sw - 30, sy + 10), (sx + sw, sy + 40), (sx + sw - 10, sy + sh), (sx + 20, sy + sh - 10)])
    fill(ctx, lin(sx, sy, sx + sw, sy + sh, [(0, hexc("8a8579")), (1, hexc("4f4b44"))]))
    glyphs = "∴ △ ◇ ⊕ ∵ ▽ ⊗ ∷ ◁ ▷ ⋈ ∆"
    rnd2 = np.random.default_rng(10)
    for row in range(3):
        for col in range(6):
            x = sx + 70 + col * (sw - 120) / 6
            y = sy + 110 + row * 150
            kind = rnd2.integers(0, 5)
            ctx.set_line_width(7)
            ctx.set_source_rgba(0.18, 0.16, 0.14, 0.9)
            if kind == 0:
                ctx.arc(x, y - 30, 28, 0, TAU)
            elif kind == 1:
                poly(ctx, [(x - 30, y), (x, y - 60), (x + 30, y)])
            elif kind == 2:
                ctx.move_to(x - 30, y - 60); ctx.line_to(x + 30, y); ctx.move_to(x + 30, y - 60); ctx.line_to(x - 30, y)
            elif kind == 3:
                for j in range(3):
                    ctx.arc(x - 25 + j * 25, y - 30, 6, 0, TAU)
            else:
                ctx.move_to(x - 30, y - 30); ctx.line_to(x + 30, y - 30); ctx.move_to(x, y - 60); ctx.line_to(x, y)
            ctx.stroke()
    if o.get("cracked"):
        ctx.set_line_width(6)
        ctx.set_source_rgba(0.05, 0.04, 0.03, 1)
        ctx.move_to(sx + sw * 0.45, sy)
        ctx.line_to(sx + sw * 0.5, sy + sh * 0.4)
        ctx.line_to(sx + sw * 0.42, sy + sh * 0.7)
        ctx.line_to(sx + sw * 0.52, sy + sh)
        ctx.stroke()
    if o.get("chain"):
        for k in range(3):
            ctx.save()
            ctx.translate(W * (0.42 + k * 0.08), H * 0.72)
            ctx.rotate(0.6 if k % 2 else -0.3)
            ellipse(ctx, 0, 0, 36, 22)
            ctx.set_line_width(12)
            ctx.set_source_rgba(*hexc("f0c76a")[:3], 1)
            ctx.stroke()
            ctx.restore()
        glow(ctx, W * 0.5, H * 0.72, 220, hexc("ffd27a"), 0.25)
    fl = 1 + 0.08 * math.sin(t * 12)
    ctx.rectangle(0, 0, W, H)
    fill(ctx, rad(W * 0.5, H * 0.5, 50, H * 0.7 * fl, [(0, (1, 0.7, 0.35, 0.22)), (1, (0, 0, 0, 0.55))]))


def sc_oicove(ctx, t, o):
    """The small cove at low tide; sand bubbling; dug=True shows the buried layers of coconut fibre."""
    storm = o.get("storm")
    if storm:
        sky(ctx, hexc("1b2230"), hexc("4a5566"), H * 0.4)
        clouds(ctx, t, 150, 8, (0.15, 0.17, 0.22, 0.95), 20, 1.6, 91.0)
    else:
        _day(ctx, t, 0.4)
    sea(ctx, t, H * 0.4, [hexc("5b7a96"), hexc("33506b")] if not storm else [hexc("2c3e52"), hexc("17222f")], amp=10 if not storm else 40, bands=4, speed=1.0)
    poly(ctx, [(-40, H * 0.44), (W + 40, H * 0.46), (W + 40, H + 20), (-40, H + 20)])
    fill(ctx, lin(0, H * 0.44, 0, H, [(0, hexc("cdbb92")), (1, hexc("9c8660"))]))
    for k in range(18):
        ph = (t * 0.8 + k * 0.17) % 1.0
        x = W * (0.2 + (k * 0.137) % 0.6)
        y = H * (0.55 + (k * 0.071) % 0.35)
        ctx.arc(x, y - ph * 10, 4 + ph * 6, 0, TAU)
        ctx.set_line_width(2)
        ctx.set_source_rgba(1, 1, 1, 0.6 * (1 - ph))
        ctx.stroke()
    if o.get("dug"):
        ellipse(ctx, W * 0.5, H * 0.75, W * 0.36, H * 0.1)
        fill(ctx, hexc("5e4a30"))
        for k in range(4):
            ellipse(ctx, W * 0.5, H * (0.72 + k * 0.02), W * (0.32 - k * 0.04), H * (0.07 - k * 0.01))
            fill(ctx, mix(hexc("8a6a3a"), hexc("5a4224"), k / 4))
            ctx.set_line_width(2)
            ctx.set_source_rgba(0.95, 0.85, 0.6, 0.5)
            rnd = np.random.default_rng(k)
            for j in range(40):
                a = rnd.random() * TAU
                r = rnd.random()
                x = W * 0.5 + math.cos(a) * W * (0.3 - k * 0.04) * r
                y = H * (0.72 + k * 0.02) + math.sin(a) * H * (0.06 - k * 0.01) * r
                ctx.move_to(x, y)
                ctx.line_to(x + 16, y + 4)
            ctx.stroke()
    treeline(ctx, H * 0.47, t, n=8, hmin=200, hmax=320, seed=14, x0=-40, x1=W * 0.25)
    if storm:
        rnd = np.random.default_rng(17)
        ctx.set_line_width(2.5)
        for k in range(140):
            x = (rnd.random() * W * 1.4 - t * 300) % (W * 1.4) - W * 0.2
            y = (rnd.random() * H + t * 1500 * (0.7 + rnd.random() * 0.5)) % H
            ctx.set_source_rgba(0.75, 0.82, 0.95, 0.3)
            ctx.move_to(x, y)
            ctx.line_to(x - 22, y + 70)
            ctx.stroke()


SCENES_OI = {"oishore": sc_oishore, "oiclear": sc_oiclear, "oipit": sc_oipit, "oistone": sc_oistone, "oicove": sc_oicove}

# ------------------------------------------------------------------ Hessdalen scenes
def _hlight(ctx, x, y, t, r=26, col=None, k=0, blink=False):
    col = col or hexc("ffd87a")
    on = 1.0
    if blink:
        ph = (t * 2.0 + k) % 2.0
        on = 1.0 if (ph < 0.25 or 0.5 < ph < 0.75) else 0.35
    fl = (0.9 + 0.1 * math.sin(t * 7 + k)) * on
    glow(ctx, x, y, r * 9 * fl, col, 0.55 * fl)
    glow(ctx, x, y, r * 3 * fl, hexc("ffffff"), 0.6 * fl)
    ctx.arc(x, y, r * fl, 0, TAU)
    fill(ctx, (1, 0.97, 0.85, fl))


def sc_hesvalley(ctx, t, o):
    day = o.get("day")
    if day:
        sky(ctx, hexc("2e3a4d"), hexc("9aa8ba"), H * 0.5)
    else:
        sky(ctx, hexc("02040a"), hexc("1a2538"), H * 0.5)
        rnd = np.random.default_rng(2)
        for k in range(90):
            ctx.arc(rnd.random() * W, rnd.random() * H * 0.4, 1 + rnd.random() * 2, 0, TAU)
            ctx.set_source_rgba(1, 1, 1, 0.3 + 0.5 * abs(math.sin(t + k)))
            ctx.fill()
    # mountain ridges
    for layer, (y0, amp, col) in enumerate([(0.46, 0.12, "4a5a70" if day else "1a2333"), (0.55, 0.1, "6d7f95" if day else "232f42")]):
        rnd = np.random.default_rng(30 + layer)
        pts = [(-40, H)]
        for i in range(12):
            pts.append((i * W / 11, H * (y0 - amp * rnd.random())))
        pts.append((W + 40, H))
        poly(ctx, pts)
        fill(ctx, lin(0, H * (y0 - amp), 0, H * 0.7, [(0, hexc(col)), (1, mix(hexc(col), (0, 0, 0, 1), 0.3))]))
        # snow caps
        poly(ctx, pts[1:-1] + [(W, H * y0 + 30), (0, H * y0 + 30)])
        fill(ctx, (0.92, 0.95, 1, 0.25 if day else 0.12))
    # valley floor with snow
    poly(ctx, [(-40, H * 0.62), (W * 0.3, H * 0.6), (W * 0.7, H * 0.61), (W + 40, H * 0.63), (W + 40, H + 20), (-40, H + 20)])
    fill(ctx, lin(0, H * 0.6, 0, H, [(0, hexc("e8eef5") if day else hexc("6b7d96")), (1, hexc("c9d4e2") if day else hexc("3a4760"))]))
    # frozen lake
    ellipse(ctx, W * 0.62, H * 0.7, W * 0.22, H * 0.03)
    fill(ctx, hexc("aebfd3") if day else hexc("2c3e58"))
    ellipse(ctx, W * 0.58, H * 0.695, W * 0.1, H * 0.006)
    fill(ctx, (1, 1, 1, 0.35))
    # farm houses with lit windows and dark spruce
    for k, (hx, hy, s_) in enumerate([(0.15, 0.68, 1.0), (0.32, 0.72, 1.2), (0.82, 0.69, 0.9), (0.45, 0.66, 0.7)]):
        x, y, w_ = W * hx, H * hy, 90 * s_
        ctx.rectangle(x - w_ / 2, y - w_ * 0.6, w_, w_ * 0.6)
        fill(ctx, hexc("8b3a2a") if k % 2 else hexc("6b4a2c"))
        poly(ctx, [(x - w_ * 0.62, y - w_ * 0.6), (x, y - w_ * 1.05), (x + w_ * 0.62, y - w_ * 0.6)])
        fill(ctx, hexc("f2f5f9") if day else hexc("c9d4e2"))
        ctx.rectangle(x - w_ * 0.25, y - w_ * 0.4, w_ * 0.18, w_ * 0.18)
        fill(ctx, hexc("ffcf7a") if not day else hexc("394656"))
        if not day:
            glow(ctx, x - w_ * 0.16, y - w_ * 0.31, 50, hexc("ffcf7a"), 0.35)
    for k in range(10):
        x = W * (0.05 + k * 0.1) + (k % 3) * 20
        pine(ctx, x, H * (0.78 + (k % 2) * 0.05), 120 + (k % 3) * 40, t, col=hexc("1d2a24") if not day else hexc("2f4a33"), seed=k)
    # the lights
    lights = o.get("lights", [])
    cols = [hexc("ffd87a"), hexc("ffffff"), hexc("ff6a5a"), hexc("ffd87a"), hexc("ffffff")]
    for k, (lx, ly) in enumerate(lights):
        drift = math.sin(t * 0.5 + k) * 12
        r = 46 if o.get("near") else 24
        x, y = W * lx + drift, H * ly + math.cos(t * 0.4 + k) * 8
        if o.get("trails"):
            for j in range(12):
                ctx.arc(x - (W * 0.5 - x) * 0.04 * j, y + (H * 0.45 - y) * 0.04 * j, r * (1 - j / 13), 0, TAU)
                ctx.set_source_rgba(1, 0.9, 0.6, 0.25 * (1 - j / 12))
                ctx.fill()
        _hlight(ctx, x, y, t, r, cols[k % len(cols)] if o.get("colors") else None, k, o.get("blink"))
        # reflection on the snow
        ellipse(ctx, x, H * 0.7, r * 4, r * 0.5)
        fill(ctx, (1, 0.9, 0.6, 0.12))
    if o.get("laser") and lights:
        lx, ly = W * lights[0][0], H * lights[0][1]
        ctx.set_line_width(5)
        ctx.set_source_rgba(0.3, 1, 0.4, 0.85)
        ctx.move_to(W * 0.5, H + 10)
        ctx.line_to(lx, ly)
        ctx.stroke()
        ctx.set_line_width(16)
        ctx.set_source_rgba(0.3, 1, 0.4, 0.2)
        ctx.move_to(W * 0.5, H + 10)
        ctx.line_to(lx, ly)
        ctx.stroke()


def sc_hescamp(ctx, t, o):
    """Mountain-top research hut: radar dish turning, antennas, camera tripod, snow."""
    sky(ctx, hexc("02040a"), hexc("1d2a40"), H * 0.55)
    rnd = np.random.default_rng(5)
    for k in range(80):
        ctx.arc(rnd.random() * W, rnd.random() * H * 0.45, 1 + rnd.random() * 2, 0, TAU)
        ctx.set_source_rgba(1, 1, 1, 0.3 + 0.5 * abs(math.sin(t + k)))
        ctx.fill()
    for k, (lx, ly) in enumerate(o.get("lights", [])):
        _hlight(ctx, W * lx + math.sin(t * 0.5) * 10, H * ly, t, 44 if o.get("near") else 22, None, k)
    poly(ctx, [(-40, H * 0.62), (W * 0.4, H * 0.56), (W + 40, H * 0.6), (W + 40, H + 20), (-40, H + 20)])
    fill(ctx, lin(0, H * 0.56, 0, H, [(0, hexc("7a8ba3")), (1, hexc("3f4c63"))]))
    if o.get("station"):
        # modern automatic station: white box, solar panel, mast with cameras
        x, y = W * 0.55, H * 0.62
        rrect(ctx, x - 140, y - 180, 280, 180, 10)
        fill(ctx, lin(x - 140, 0, x + 140, 0, [(0, hexc("eef2f6")), (1, hexc("b9c4d2"))]))
        poly(ctx, [(x - 160, y - 180), (x + 160, y - 180), (x + 120, y - 260), (x - 200, y - 260)])
        fill(ctx, hexc("1d2c4a"))
        ctx.set_line_width(3)
        ctx.set_source_rgba(0.6, 0.7, 0.9, 0.5)
        for k in range(1, 4):
            ctx.move_to(x - 160 + k * 80, y - 180)
            ctx.line_to(x - 200 + k * 80, y - 260)
        ctx.stroke()
        ctx.rectangle(x + 180, y - 520, 14, 520)
        fill(ctx, hexc("8b95a3"))
        for k in range(3):
            rrect(ctx, x + 160 + (k % 2) * 30, y - 500 + k * 70, 50, 34, 6)
            fill(ctx, hexc("2a2f38"))
        blink = 1.0 if (t % 1.5) < 0.2 else 0.0
        glow(ctx, x + 187, y - 525, 40, hexc("ff4a3a"), 0.8 * blink)
    else:
        # wooden hut with a lit window
        x, y = W * 0.3, H * 0.6
        ctx.rectangle(x - 170, y - 220, 340, 220)
        fill(ctx, lin(x - 170, 0, x + 170, 0, [(0, hexc("8b3a2a")), (1, hexc("5a2218"))]))
        poly(ctx, [(x - 200, y - 220), (x, y - 330), (x + 200, y - 220)])
        fill(ctx, hexc("e8eef5"))
        ctx.rectangle(x - 60, y - 160, 90, 70)
        fill(ctx, hexc("ffcf7a"))
        glow(ctx, x - 15, y - 125, 140, hexc("ffcf7a"), 0.35)
        ctx.rectangle(x + 70, y - 130, 60, 130)
        fill(ctx, hexc("3a2214"))
        # antennas
        ctx.set_line_width(5)
        ctx.set_source_rgba(0.6, 0.65, 0.72, 1)
        ctx.move_to(x + 120, y - 260)
        ctx.line_to(x + 120, y - 480)
        for k in range(4):
            ctx.move_to(x + 80, y - 450 + k * 40)
            ctx.line_to(x + 160, y - 450 + k * 40)
        ctx.stroke()
        # radar dish turning
        rx, ry = W * 0.75, H * 0.52
        ctx.rectangle(rx - 10, ry, 20, H * 0.1)
        fill(ctx, hexc("8b95a3"))
        ang = t * 1.2
        wdt = abs(math.cos(ang)) * 130 + 20
        ellipse(ctx, rx, ry - 30, wdt, 90)
        fill(ctx, lin(rx - wdt, 0, rx + wdt, 0, [(0, hexc("dfe6ef")), (1, hexc("8b95a3"))]))
        ellipse(ctx, rx + math.sin(ang) * 40, ry - 30, 10, 10)
        fill(ctx, hexc("3a3f48"))
    if o.get("camera"):
        cx = W * 0.62
        ctx.set_line_width(8)
        ctx.set_source_rgba(0.1, 0.1, 0.12, 1)
        for dx in (-60, 0, 60):
            ctx.move_to(cx, H * 0.78)
            ctx.line_to(cx + dx, H * 0.92)
        ctx.stroke()
        rrect(ctx, cx - 60, H * 0.76, 120, 70, 10)
        fill(ctx, hexc("1d1f24"))
        ctx.arc(cx + 70, H * 0.795, 28, 0, TAU)
        fill(ctx, hexc("2a2f38"))
    ctx.rectangle(0, 0, W, H)
    fill(ctx, (0.02, 0.03, 0.07, 0.2))


def sc_hesinside(ctx, t, o):
    """Inside the hut: radar screen with its green sweep, instruments, window onto the night (or day)."""
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, W, 0, [(0, hexc("5a3a24")), (1, hexc("3a2416"))]))
    ctx.set_line_width(4)
    for k in range(9):
        ctx.set_source_rgba(0, 0, 0, 0.25)
        ctx.move_to(k * 135, 0)
        ctx.line_to(k * 135, H)
        ctx.stroke()
    # window
    wx, wy = W * 0.62, H * 0.1
    ctx.rectangle(wx, wy, 300, 240)
    fill(ctx, lin(0, wy, 0, wy + 240, [(0, hexc("8ea2b8") if o.get("day") else hexc("05080f")), (1, hexc("dfe4ea") if o.get("day") else hexc("1a2538"))]))
    ctx.set_line_width(12)
    ctx.set_source_rgba(0.2, 0.13, 0.08, 1)
    ctx.rectangle(wx, wy, 300, 240)
    ctx.move_to(wx + 150, wy)
    ctx.line_to(wx + 150, wy + 240)
    ctx.stroke()
    # desk
    ctx.rectangle(-20, H * 0.62, W + 40, H * 0.4)
    fill(ctx, lin(0, H * 0.62, 0, H, [(0, hexc("7a5532")), (1, hexc("3a2617"))]))
    # radar console
    cx, cy, r = W * 0.5, H * 0.42, 230
    rrect(ctx, cx - 300, cy - 290, 600, 560, 24)
    fill(ctx, hexc("2a2f38"))
    ctx.arc(cx, cy, r, 0, TAU)
    fill(ctx, hexc("06140a"))
    ctx.set_line_width(2)
    for k in (0.33, 0.66, 1.0):
        ctx.arc(cx, cy, r * k, 0, TAU)
        ctx.set_source_rgba(0.3, 1, 0.4, 0.3)
        ctx.stroke()
    ang = t * 1.5
    for j in range(20):
        a = ang - j * 0.04
        ctx.move_to(cx, cy)
        ctx.line_to(cx + math.cos(a) * r, cy + math.sin(a) * r)
        ctx.set_line_width(4)
        ctx.set_source_rgba(0.3, 1, 0.4, 0.6 * (1 - j / 20))
        ctx.stroke()
    if o.get("blip"):
        bx, by = cx + r * 0.25, cy - r * 0.3
        a_b = math.atan2(by - cy, bx - cx)
        since = ((ang - a_b) % TAU) / TAU
        glow(ctx, bx, by, 40, hexc("6aff7a"), 0.9 * (1 - since))
        ctx.arc(bx, by, 9, 0, TAU)
        fill(ctx, (0.6, 1, 0.65, 1 - since * 0.7))
    # knobs and dials
    for k in range(5):
        ctx.arc(cx - 220 + k * 110, cy + 235, 18, 0, TAU)
        fill(ctx, hexc("8b95a3"))
    # a thermos and a notebook
    rrect(ctx, W * 0.08, H * 0.56, 70, 150, 16)
    fill(ctx, hexc("2f5a3a"))
    rrect(ctx, W * 0.75, H * 0.7, 200, 140, 8)
    fill(ctx, hexc("efe6cf"))
    if o.get("photos"):
        for k in range(3):
            ctx.save()
            ctx.translate(W * (0.22 + k * 0.1), H * 0.74)
            ctx.rotate(-0.2 + k * 0.15)
            ctx.rectangle(-90, -70, 180, 140)
            fill(ctx, hexc("f4f4f0"))
            ctx.rectangle(-80, -60, 160, 110)
            fill(ctx, hexc("0a0f1a"))
            glow(ctx, -10 + k * 15, -10, 30, hexc("ffd87a"), 0.9)
            ctx.restore()
    glow(ctx, cx, cy, 500, hexc("4aff6a"), 0.08)


def sc_hescompass(ctx, t, o):
    """Close-up of a compass in a gloved hand; the needle spins wildly."""
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, 0, H, [(0, hexc("1a2538")), (1, hexc("3a4760"))]))
    ellipse(ctx, W * 0.5, H * 0.62, 380, 300)
    fill(ctx, hexc("2a2f3a"))
    cx, cy, r = W * 0.5, H * 0.5, 260
    ctx.arc(cx, cy, r + 30, 0, TAU)
    fill(ctx, lin(cx - r, 0, cx + r, 0, [(0, hexc("c9a46a")), (1, hexc("7a5a2e"))]))
    ctx.arc(cx, cy, r, 0, TAU)
    fill(ctx, hexc("efe9dc"))
    for k in range(36):
        a = k * TAU / 36
        l = 30 if k % 9 == 0 else 14
        ctx.move_to(cx + math.cos(a) * (r - 10), cy + math.sin(a) * (r - 10))
        ctx.line_to(cx + math.cos(a) * (r - 10 - l), cy + math.sin(a) * (r - 10 - l))
        ctx.set_line_width(4)
        ctx.set_source_rgba(0.2, 0.2, 0.2, 1)
        ctx.stroke()
    for k, ch in enumerate("NESO"):
        a = -math.pi / 2 + k * math.pi / 2
        _text(ctx, ch, cx + math.cos(a) * (r - 75) - 16, cy + math.sin(a) * (r - 75) + 16, 48, (0.2, 0.2, 0.2, 1), font="Playfair Display", bold=True)
    ang = t * 6 + math.sin(t * 3) * 2
    ctx.save()
    ctx.translate(cx, cy)
    ctx.rotate(ang)
    poly(ctx, [(0, -r * 0.8), (22, 0), (0, r * 0.8), (-22, 0)])
    fill(ctx, hexc("2a2f38"))
    poly(ctx, [(0, -r * 0.8), (22, 0), (-22, 0)])
    fill(ctx, hexc("c8382a"))
    ctx.restore()
    ctx.arc(cx, cy, 16, 0, TAU)
    fill(ctx, P["brass"])
    glow(ctx, W * 0.8, H * 0.15, 300, hexc("ffd87a"), 0.3)


SCENES_HV = {"hesvalley": sc_hesvalley, "hescamp": sc_hescamp, "hesinside": sc_hesinside, "hescompass": sc_hescompass}

# ------------------------------------------------------------------ Antikythera scenes
def _diver(ctx, x, y, s, t, arm=False, hose=True, modern=False):
    """Standard-dress sponge diver (copper helmet, canvas suit). (x,y) = feet."""
    sw = math.sin(t * 1.2) * 4 * s
    ctx.save()
    ctx.translate(x, y + sw)
    ctx.scale(s, s)
    if hose and not modern:
        ctx.set_line_width(10)
        ctx.set_source_rgba(0.12, 0.12, 0.12, 0.9)
        ctx.move_to(20, -330)
        ctx.curve_to(80, -500, -40, -800, 40 + math.sin(t) * 30, -1400)
        ctx.stroke()
    suit = hexc("2a3a4a") if modern else hexc("b5aa8e")
    suit2 = mix(suit, (0, 0, 0, 1), 0.35)
    # legs and weighted boots
    for dx in (-38, 38):
        rrect(ctx, dx - 30, -150, 60, 140, 20)
        fill(ctx, lin(dx - 30, 0, dx + 30, 0, [(0, suit), (1, suit2)]))
        rrect(ctx, dx - 40, -22, 84 if dx > 0 else 80, 30, 10)
        fill(ctx, hexc("2b2620") if not modern else hexc("111111"))
    # body
    rrect(ctx, -80, -330, 160, 200, 50)
    fill(ctx, lin(-80, 0, 80, 0, [(0, suit), (1, suit2)]))
    ctx.set_line_width(3)
    ctx.set_source_rgba(0, 0, 0, 0.18)
    for k in range(3):
        ctx.move_to(-60, -280 + k * 50)
        ctx.curve_to(-20, -270 + k * 50, 20, -270 + k * 50, 60, -280 + k * 50)
    ctx.stroke()
    if modern:
        rrect(ctx, -60, -340, 120, 160, 20)
        fill(ctx, hexc("8b95a3"))
    # weight on chest (old dress)
    if not modern:
        rrect(ctx, -50, -300, 100, 50, 8)
        fill(ctx, hexc("4a4a4a"))
    # arms
    ang = -0.6 if arm else 0.25
    for side in (-1, 1):
        ctx.save()
        ctx.translate(side * 75, -310)
        ctx.rotate(side * (0.25 if side < 0 else ang))
        rrect(ctx, -24, 0, 48, 150, 22)
        fill(ctx, lin(-24, 0, 24, 0, [(0, suit), (1, suit2)]))
        ctx.arc(0, 158, 22, 0, TAU)
        fill(ctx, hexc("3a3028"))
        ctx.restore()
    if arm:
        # the bronze statue arm held up
        ctx.save()
        ctx.translate(125, -440)
        ctx.rotate(-0.5)
        rrect(ctx, -22, -150, 44, 190, 20)
        fill(ctx, lin(-22, 0, 22, 0, [(0, hexc("6f8a5a")), (0.5, hexc("4c6a44")), (1, hexc("2c4030"))]))
        for k in range(4):
            rrect(ctx, -20 + k * 11, -195, 9, 50, 4)
            fill(ctx, hexc("4c6a44"))
        ctx.restore()
    # helmet
    if modern:
        ellipse(ctx, 0, -380, 55, 60)
        fill(ctx, hexc("15181d"))
        rrect(ctx, -40, -405, 80, 40, 14)
        fill(ctx, (0.6, 0.8, 0.95, 0.7))
    else:
        rrect(ctx, -95, -360, 190, 50, 14)
        fill(ctx, lin(-95, 0, 95, 0, [(0, hexc("d99a5a")), (1, hexc("8a5328"))]))
        ctx.arc(0, -430, 92, 0, TAU)
        fill(ctx, rad(-30, -460, 10, 110, [(0, hexc("f4c08a")), (0.5, hexc("c27a3e")), (1, hexc("6e3e1a"))]))
        for px, py, pr in ((0, -430, 40), (-70, -440, 22), (70, -440, 22)):
            ctx.arc(px, py, pr + 8, 0, TAU)
            fill(ctx, hexc("a8a8a8"))
            ctx.arc(px, py, pr, 0, TAU)
            fill(ctx, (0.15, 0.25, 0.3, 0.9))
            ctx.arc(px - pr * 0.3, py - pr * 0.3, pr * 0.25, 0, TAU)
            fill(ctx, (1, 1, 1, 0.35))
        ctx.set_line_width(5)
        ctx.set_source_rgba(0.6, 0.6, 0.6, 1)
        ctx.move_to(-22, -430)
        ctx.line_to(22, -430)
        ctx.move_to(0, -452)
        ctx.line_to(0, -408)
        ctx.stroke()
    ctx.restore()


def _caique(ctx, cx, wl, s, t, diver=False, arm=False):
    """Small Greek sponge boat."""
    rock = math.sin(t * 1.3) * 0.04
    ctx.save()
    ctx.translate(cx, wl + math.sin(t * 1.1) * 8)
    ctx.rotate(rock)
    ctx.scale(s, s)
    # mast and lowered sail
    ctx.rectangle(-12, -620, 24, 620)
    fill(ctx, hexc("5a3a1e"))
    ctx.set_line_width(4)
    ctx.set_source_rgba(0.15, 0.1, 0.05, 0.9)
    ctx.move_to(0, -600)
    ctx.line_to(-330, -40)
    ctx.move_to(0, -600)
    ctx.line_to(330, -40)
    ctx.stroke()
    rrect(ctx, -200, -170, 400, 40, 16)
    fill(ctx, hexc("e8dcc0"))
    # hull
    ctx.move_to(-380, -60)
    ctx.curve_to(-200, -40, 200, -40, 400, -90)
    ctx.curve_to(360, 40, 200, 90, 0, 95)
    ctx.curve_to(-220, 90, -360, 40, -380, -60)
    ctx.close_path()
    fill(ctx, lin(0, -80, 0, 95, [(0, hexc("2f6f9a")), (0.35, hexc("2f6f9a")), (0.36, hexc("f2efe6")), (0.5, hexc("f2efe6")), (0.51, hexc("b8432f")), (1, hexc("7a2a1c"))]))
    ctx.set_line_width(6)
    ctx.set_source_rgba(0.1, 0.06, 0.03, 0.8)
    ctx.move_to(-380, -60)
    ctx.curve_to(-200, -40, 200, -40, 400, -90)
    ctx.stroke()
    # eye on the bow
    ellipse(ctx, 300, -30, 22, 12)
    fill(ctx, hexc("f2efe6"))
    ctx.arc(300, -30, 7, 0, TAU)
    fill(ctx, hexc("1d2433"))
    # air pump wheel
    ctx.arc(-150, -110, 45, 0, TAU)
    ctx.set_line_width(10)
    ctx.set_source_rgba(0.25, 0.25, 0.28, 1)
    ctx.stroke()
    a = t * 3
    ctx.move_to(-150, -110)
    ctx.line_to(-150 + math.cos(a) * 45, -110 + math.sin(a) * 45)
    ctx.stroke()
    ctx.restore()
    if diver:
        _diver(ctx, cx + 80 * s, wl - 50 * s, s * 0.9, t, arm=arm, hose=False)


def sc_antsea(ctx, t, o):
    storm = o.get("storm")
    if storm:
        sky(ctx, hexc("1c232e"), hexc("5d6b7e"), H * 0.52)
        clouds(ctx, t, 200, 8, (0.12, 0.14, 0.18, 0.92), 12, 1.6, 71.0)
        if (t % 4.0) < 0.12:
            ctx.rectangle(0, 0, W, H)
            fill(ctx, (1, 1, 1, 0.35))
    else:
        sky(ctx, hexc("1f4f80"), hexc("b9d0e0"), H * 0.52)
        glow(ctx, W * 0.8, H * 0.12, 300, hexc("fff4d0"), 0.6)
        clouds(ctx, t, 260, 5, (1, 1, 1, 0.55), 10, 1.0, 72.0)
    # Antikythera: rocky island on the left, terraced brown slopes
    pts = [(-40, H * 0.53), (W * 0.05, H * 0.38), (W * 0.18, H * 0.33), (W * 0.3, H * 0.4), (W * 0.42, H * 0.47), (W * 0.5, H * 0.53)]
    poly(ctx, pts)
    fill(ctx, lin(0, H * 0.33, 0, H * 0.53, [(0, hexc("8a7a5e") if not storm else hexc("4a4436")), (1, hexc("5a4c38") if not storm else hexc("2a261e"))]))
    rnd = np.random.default_rng(12)
    for k in range(14):
        x, y = W * (0.02 + rnd.random() * 0.42), H * (0.42 + rnd.random() * 0.1)
        ellipse(ctx, x, y, 20 + rnd.random() * 20, 8)
        fill(ctx, (0.25, 0.3, 0.18, 0.6))
    sea(ctx, t, H * 0.52, [hexc("2f6f9a"), hexc("1c4d72"), hexc("0d2c48")] if not storm else [hexc("3b5268"), hexc("24384c"), hexc("111e2c")], amp=26 if storm else 12, bands=7, speed=1.5 if storm else 0.7)
    if o.get("boats"):
        for k, (bx, bs) in enumerate([(0.25, 0.25), (0.78, 0.3)]):
            _caique(ctx, W * bx + math.sin(t * 0.2 + k) * 15, H * 0.58, bs, t + k)
    _caique(ctx, W * 0.55, H * 0.7, 0.75, t, diver=o.get("diver"), arm=o.get("arm"))
    if o.get("splash"):
        ph = (t * 0.6) % 1.0
        for k in range(26):
            a = math.pi + k * math.pi / 25
            r = 60 + ph * 220
            ctx.arc(W * 0.85 + math.cos(a) * r * 0.8, H * 0.78 + math.sin(a) * r * 0.6, 10 * (1 - ph) + 3, 0, TAU)
            ctx.set_source_rgba(0.92, 0.97, 1, 0.8 * (1 - ph))
            ctx.fill()
    if storm:
        ctx.set_line_width(3)
        for k in range(80):
            x = (k * 137 + t * 900) % (W + 200) - 100
            y = (k * 251 + t * 1600) % H
            ctx.move_to(x, y)
            ctx.line_to(x - 18, y + 50)
            ctx.set_source_rgba(0.8, 0.85, 0.95, 0.25)
            ctx.stroke()


def _statue_lying(ctx, x, y, s, bronze, rot=0.0):
    col = [hexc("4c6a44"), hexc("2c4030")] if bronze else [hexc("e8e2d4"), hexc("a8a294")]
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(rot)
    ctx.scale(s, s)
    g = lin(0, -40, 0, 40, [(0, col[0]), (1, col[1])])
    ellipse(ctx, -170, -4, 44, 40)          # head
    fill(ctx, g)
    rrect(ctx, -130, -46, 170, 84, 36)       # torso
    fill(ctx, g)
    rrect(ctx, 30, -40, 190, 34, 16)         # legs
    fill(ctx, g)
    rrect(ctx, 30, 2, 200, 34, 16)
    fill(ctx, g)
    rrect(ctx, -110, -70, 140, 26, 12)       # arm
    fill(ctx, g)
    ctx.restore()


def sc_antunder(ctx, t, o):
    d = o.get("depth", 0.6)
    top = mix(hexc("3f9ac4"), hexc("0b2a44"), d)
    bot = mix(hexc("0e4a6e"), hexc("020b16"), d)
    if o.get("modern"):
        top, bot = hexc("2a7fae"), hexc("06243c")
    sky(ctx, top, bot, H)
    # light rays
    for k in range(6):
        x = W * (0.1 + k * 0.17) + math.sin(t * 0.3 + k) * 30
        poly(ctx, [(x, 0), (x + 70, 0), (x + 220, H * 0.9), (x + 120, H * 0.9)])
        ctx.set_source_rgba(0.7, 0.9, 1, 0.08 * (1 - d * 0.7))
        ctx.fill()
    # sea floor
    if d > 0.5:
        ctx.move_to(-40, H * 0.72)
        for i in range(12):
            ctx.line_to(i * W / 11, H * (0.72 + 0.02 * math.sin(i * 1.7)))
        ctx.line_to(W + 40, H * 0.72)
        ctx.line_to(W + 40, H + 20)
        ctx.line_to(-40, H + 20)
        ctx.close_path()
        fill(ctx, lin(0, H * 0.7, 0, H, [(0, mix(hexc("b6a27a"), bot, 0.45)), (1, mix(hexc("6e5c3e"), bot, 0.5))]))
        rnd = np.random.default_rng(4)
        for k in range(10):
            x = rnd.random() * W
            ellipse(ctx, x, H * (0.74 + rnd.random() * 0.2), 60 + rnd.random() * 60, 22)
            fill(ctx, mix(hexc("5b5a4c"), bot, 0.4))
        # posidonia
        for k in range(16):
            x = (k * 83) % W
            ctx.move_to(x, H * 0.76)
            ctx.curve_to(x + math.sin(t + k) * 30, H * 0.7, x - 10, H * 0.66, x + math.sin(t * 1.3 + k) * 40, H * 0.62)
            ctx.set_line_width(6)
            ctx.set_source_rgba(0.2, 0.4, 0.25, 0.6)
            ctx.stroke()
    if o.get("wreck"):
        cx, cy = W * 0.55, H * 0.78
        for k in range(8):
            ctx.save()
            ctx.translate(cx - 360 + k * 100, cy)
            ctx.rotate(-0.15 + k * 0.04)
            rrect(ctx, -12, -220 + (k % 3) * 40, 24, 230 - (k % 3) * 40, 8)
            fill(ctx, mix(hexc("4a3420"), bot, 0.35))
            ctx.restore()
        rrect(ctx, cx - 420, cy - 20, 840, 30, 10)
        fill(ctx, mix(hexc("3a2817"), bot, 0.35))
        # amphorae
        rnd = np.random.default_rng(8)
        for k in range(14):
            ax, ay = cx - 450 + rnd.random() * 900, cy + 20 + rnd.random() * 120
            ctx.save()
            ctx.translate(ax, ay)
            ctx.rotate(1.2 + rnd.random() * 0.8)
            ctx.move_to(0, -60)
            ctx.curve_to(40, -40, 40, 40, 0, 70)
            ctx.curve_to(-40, 40, -40, -40, 0, -60)
            fill(ctx, mix(hexc("b8643a"), bot, 0.35))
            rrect(ctx, -8, -90, 16, 34, 5)
            fill(ctx, mix(hexc("9a5030"), bot, 0.35))
            ctx.restore()
    if o.get("statues"):
        _statue_lying(ctx, W * 0.3, H * 0.83, 1.25, True, 0.1)
        _statue_lying(ctx, W * 0.72, H * 0.79, 1.1, False, -0.15)
        _statue_lying(ctx, W * 0.5, H * 0.92, 1.0, True, 0.25)
    if o.get("coin"):
        g = 0.6 + 0.4 * abs(math.sin(t * 3))
        glow(ctx, W * 0.62, H * 0.82, 70, hexc("ffd87a"), 0.7 * g)
        ellipse(ctx, W * 0.62, H * 0.82, 18, 12)
        fill(ctx, hexc("d9b44a"))
    if o.get("diver"):
        dx = W * (0.42 if d > 0.5 else 0.5)
        dy = H * (0.86 if d > 0.5 else 0.7) - (0 if d > 0.5 else math.sin(t * 0.5) * 30)
        _diver(ctx, dx, dy, 0.75, t, arm=o.get("arm"), modern=o.get("modern"))
        for k in range(10):
            ph = (t * 0.5 + k * 0.1) % 1.0
            ctx.arc(dx + 30 + math.sin(t * 3 + k) * 10, dy - 380 * 0.75 - ph * 700, 6 + 8 * ph, 0, TAU)
            ctx.set_source_rgba(0.85, 0.95, 1, 0.6 * (1 - ph))
            ctx.stroke() if False else ctx.fill()
    if o.get("silt"):
        for k in range(30):
            ellipse(ctx, W * 0.4 + math.sin(k) * 260 + t * 8, H * 0.82 - (k % 6) * 25, 90, 40)
            ctx.set_source_rgba(0.7, 0.62, 0.45, 0.08)
            ctx.fill()
    # floating particles
    rnd = np.random.default_rng(3)
    for k in range(60):
        x = (rnd.random() * W + t * 10) % W
        y = (rnd.random() * H - t * 15) % H
        ctx.arc(x, y, 2, 0, TAU)
        ctx.set_source_rgba(0.85, 0.95, 1, 0.3)
        ctx.fill()
    if o.get("dark"):
        ctx.rectangle(0, 0, W, H)
        fill(ctx, rad(W * 0.5, H * 0.75, 200, 1100, [(0, (0, 0, 0, 0)), (1, (0, 0.02, 0.05, 0.75))]))


def sc_anthelmet(ctx, t, o):
    """Close-up through the front glass of the copper helmet."""
    sky(ctx, hexc("0b2a44"), hexc("020b16"), H)
    for k in range(40):
        ph = (t * 0.6 + k * 0.025) % 1.0
        ctx.arc(W * (0.2 + (k * 0.37) % 0.6), H * (1 - ph), 5 + 10 * ph, 0, TAU)
        ctx.set_source_rgba(0.85, 0.95, 1, 0.4 * (1 - ph))
        ctx.fill()
    cx, cy = W * 0.5, H * 0.5
    ctx.arc(cx, cy, 470, 0, TAU)
    fill(ctx, rad(cx - 150, cy - 200, 50, 520, [(0, hexc("f4c08a")), (0.5, hexc("c27a3e")), (1, hexc("5e3416"))]))
    for k in range(8):
        a = k * TAU / 8
        ctx.arc(cx + math.cos(a) * 330, cy + math.sin(a) * 330, 16, 0, TAU)
        fill(ctx, hexc("a8a8a8"))
    ctx.arc(cx, cy, 280, 0, TAU)
    fill(ctx, hexc("b0b0b0"))
    ctx.arc(cx, cy, 250, 0, TAU)
    fill(ctx, hexc("0c1a22"))
    # face behind the glass
    ctx.save()
    ctx.arc(cx, cy, 250, 0, TAU)
    ctx.clip()
    sc = o.get("scared")
    ellipse(ctx, cx, cy + 30, 150, 190)
    fill(ctx, lin(cx - 150, 0, cx + 150, 0, [(0, hexc("d9a27a")), (1, hexc("9a6a48"))]))
    ctx.rectangle(cx - 160, cy - 200, 320, 90)
    fill(ctx, hexc("2a1c14"))
    blink = 1.0 if (t % 3.2) > 0.12 else 0.1
    for side in (-1, 1):
        ex, ey = cx + side * 58, cy - 10
        ellipse(ctx, ex, ey, 30, (26 if sc else 18) * blink)
        fill(ctx, hexc("f4f0ea"))
        ctx.arc(ex + math.sin(t * 2) * 4, ey, 13 * blink, 0, TAU)
        fill(ctx, hexc("3a2616"))
        ctx.move_to(ex - 34, ey - (42 if sc else 34))
        ctx.line_to(ex + 30, ey - (50 if sc else 36) + side * 6 * (1 if sc else 0))
        ctx.set_line_width(9)
        ctx.set_source_rgba(0.16, 0.1, 0.06, 1)
        ctx.stroke()
    # moustache and mouth
    ctx.move_to(cx - 70, cy + 80)
    ctx.curve_to(cx - 30, cy + 60, cx + 30, cy + 60, cx + 70, cy + 80)
    ctx.curve_to(cx + 30, cy + 75, cx - 30, cy + 75, cx - 70, cy + 80)
    fill(ctx, hexc("2a1c14"))
    if sc:
        ellipse(ctx, cx, cy + 118, 22, 28)
        fill(ctx, hexc("3a1612"))
    else:
        ctx.move_to(cx - 30, cy + 115)
        ctx.line_to(cx + 30, cy + 115)
        ctx.set_line_width(6)
        ctx.set_source_rgba(0.35, 0.15, 0.12, 1)
        ctx.stroke()
    ctx.restore()
    # glass reflection + condensation
    ctx.arc(cx, cy, 250, 0, TAU)
    fill(ctx, (0.3, 0.6, 0.8, 0.12))
    ctx.arc(cx - 90, cy - 110, 70, 0, TAU)
    fill(ctx, (1, 1, 1, 0.12))
    ctx.set_line_width(8)
    ctx.set_source_rgba(0.75, 0.75, 0.75, 1)
    ctx.move_to(cx - 250, cy)
    ctx.line_to(cx + 250, cy)
    ctx.move_to(cx, cy - 250)
    ctx.line_to(cx, cy + 250)
    ctx.stroke()


def _lump(ctx, x, y, s, t, cracked=False):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    halves = [(-1, -0.06), (1, 0.06)] if cracked else [(0, 0)]
    for side, rot in halves:
        ctx.save()
        ctx.translate(side * 40, 0)
        ctx.rotate(rot)
        if cracked:
            ctx.rectangle(-170 if side < 0 else 0, -120, 170, 240)
            ctx.clip()
        poly(ctx, [(-160, -80), (-90, -115), (20, -105), (150, -90), (170, 0), (140, 95), (10, 110), (-120, 100), (-170, 20)])
        fill(ctx, rad(-40, -40, 10, 220, [(0, hexc("7a9a6a")), (0.6, hexc("4c6a50")), (1, hexc("2c3e30"))]))
        rnd = np.random.default_rng(6)
        for k in range(30):
            ellipse(ctx, -150 + rnd.random() * 300, -90 + rnd.random() * 180, 6 + rnd.random() * 10, 4 + rnd.random() * 6)
            fill(ctx, (0.55, 0.68, 0.5, 0.5))
        ctx.restore()
    if cracked:
        # inner face: bronze gear revealed
        gx, gy = 0, 0
        r = 62
        ctx.save()
        ctx.translate(gx, gy)
        ctx.rotate(0.15)
        for k in range(36):
            a = k * TAU / 36
            ctx.save()
            ctx.rotate(a)
            ctx.rectangle(r - 2, -5, 14, 10)
            fill(ctx, hexc("b98a4a"))
            ctx.restore()
        ctx.arc(0, 0, r, 0, TAU)
        fill(ctx, lin(-r, 0, r, 0, [(0, hexc("d6a65e")), (1, hexc("8a5f2a"))]))
        for k in range(4):
            ctx.save()
            ctx.rotate(k * TAU / 4 + 0.4)
            rrect(ctx, 14, -12, 36, 24, 8)
            fill(ctx, hexc("3a4a36"))
            ctx.restore()
        ctx.arc(0, 0, 10, 0, TAU)
        fill(ctx, hexc("5a3a1c"))
        ctx.restore()
        glow(ctx, 0, 0, 160, hexc("ffd18a"), 0.3)
    ctx.restore()


def sc_antmuseum(ctx, t, o):
    """National Museum storeroom, Athens 1902."""
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, 0, H, [(0, hexc("4a3d2e")), (1, hexc("2e251b"))]))
    # tall window with sunbeam
    wx = W * 0.62
    rrect(ctx, wx, H * 0.06, 300, 520, 150)
    fill(ctx, lin(0, H * 0.06, 0, H * 0.35, [(0, hexc("bfe0f4")), (1, hexc("f4f0e0"))]))
    ctx.set_line_width(10)
    ctx.set_source_rgba(0.35, 0.28, 0.2, 1)
    ctx.move_to(wx + 150, H * 0.06)
    ctx.line_to(wx + 150, H * 0.06 + 520)
    ctx.move_to(wx, H * 0.2)
    ctx.line_to(wx + 300, H * 0.2)
    ctx.stroke()
    poly(ctx, [(wx, H * 0.33), (wx + 300, H * 0.33), (W * 0.65, H * 0.62), (W * 0.2, H * 0.62)])
    ctx.set_source_rgba(1, 0.85, 0.55, 0.07 + 0.02 * math.sin(t))
    ctx.fill()
    # shelves with amphorae and fragments
    for row in range(3):
        y = H * (0.12 + row * 0.14)
        ctx.rectangle(-10, y, W * 0.55, 16)
        fill(ctx, hexc("5a3e24"))
        for k in range(5):
            x = 40 + k * 110 + (row % 2) * 40
            ctx.move_to(x, y)
            ctx.curve_to(x - 40, y - 30, x - 40, y - 90, x, y - 110)
            ctx.curve_to(x + 40, y - 90, x + 40, y - 30, x, y)
            fill(ctx, hexc("b8643a") if (k + row) % 2 else hexc("9a8a70"))
    # marble bust on a column (right)
    px = W * 0.86
    rrect(ctx, px - 70, H * 0.42, 140, H * 0.3, 6)
    fill(ctx, lin(px - 70, 0, px + 70, 0, [(0, hexc("e6dfd0")), (1, hexc("b5ac98"))]))
    for k in range(4):
        ctx.rectangle(px - 55 + k * 35, H * 0.43, 6, H * 0.28)
        fill(ctx, (0, 0, 0, 0.08))
    rrect(ctx, px - 90, H * 0.4, 180, 30, 6)
    fill(ctx, hexc("d6cdb9"))
    ctx.move_to(px - 110, H * 0.4)
    ctx.curve_to(px - 100, H * 0.33, px - 50, H * 0.31, px, H * 0.31)
    ctx.curve_to(px + 50, H * 0.31, px + 100, H * 0.33, px + 110, H * 0.4)
    fill(ctx, lin(px - 110, 0, px + 110, 0, [(0, hexc("f4efe4")), (1, hexc("c9c1ae"))]))
    rrect(ctx, px - 22, H * 0.28, 44, 50, 10)
    fill(ctx, hexc("e6dfd0"))
    ellipse(ctx, px, H * 0.245, 52, 64)
    fill(ctx, lin(px - 52, 0, px + 52, 0, [(0, hexc("f6f1e7")), (1, hexc("c4bba6"))]))
    for k in range(7):
        ctx.arc(px - 48 + k * 16, H * 0.215 - abs(3 - k) * 3, 14, 0, TAU)
        fill(ctx, hexc("e2dac8"))
    ctx.move_to(px - 4, H * 0.24)
    ctx.line_to(px - 12, H * 0.26)
    ctx.line_to(px - 2, H * 0.262)
    ctx.set_line_width(3)
    ctx.set_source_rgba(0.5, 0.45, 0.38, 0.6)
    ctx.stroke()
    # table with the lump
    ty = H * 0.72
    rrect(ctx, W * 0.08, ty, W * 0.84, 40, 8)
    fill(ctx, lin(0, ty, 0, ty + 40, [(0, hexc("7a5532")), (1, hexc("4a3018"))]))
    for x in (W * 0.12, W * 0.86):
        ctx.rectangle(x, ty + 40, 30, H * 0.3)
        fill(ctx, hexc("4a3018"))
    rrect(ctx, W * 0.25, ty - 22, W * 0.5, 24, 6)
    fill(ctx, hexc("e8e0cc"))
    _lump(ctx, W * 0.5, H * 0.67, 0.8, t, cracked=o.get("cracked"))
    # small labelled fragments next to it
    for k, x in enumerate((0.3, 0.68)):
        ellipse(ctx, W * x, ty - 18, 40, 20)
        fill(ctx, hexc("5a7a5a"))
    if o.get("lamp"):
        lx, ly = W * 0.2, H * 0.6
        rrect(ctx, lx - 30, ly, 60, 80, 10)
        fill(ctx, hexc("2a2620"))
        fl = 0.9 + 0.1 * math.sin(t * 8)
        glow(ctx, lx, ly - 30, 260 * fl, hexc("ffcf7a"), 0.5)
        ellipse(ctx, lx, ly - 30, 30, 45)
        fill(ctx, (1, 0.92, 0.7, 0.9))
        # tools
        ctx.set_line_width(8)
        ctx.set_source_rgba(0.3, 0.3, 0.32, 1)
        ctx.move_to(W * 0.62, ty - 30)
        ctx.line_to(W * 0.74, ty - 50)
        ctx.stroke()
    # dust motes in the sunbeam
    for k in range(30):
        x = W * 0.3 + ((k * 97 + t * 12) % (W * 0.4))
        y = H * 0.35 + ((k * 53 + t * 6) % (H * 0.25))
        ctx.arc(x, y, 2, 0, TAU)
        ctx.set_source_rgba(1, 1, 0.9, 0.35)
        ctx.fill()


def _gear(ctx, x, y, r, n, a, col, col2):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(a)
    for k in range(n):
        ctx.save()
        ctx.rotate(k * TAU / n)
        poly(ctx, [(r - 2, -r * 0.06), (r + r * 0.1, -r * 0.025), (r + r * 0.1, r * 0.025), (r - 2, r * 0.06)])
        fill(ctx, col2)
        ctx.restore()
    ctx.arc(0, 0, r, 0, TAU)
    fill(ctx, rad(-r * 0.3, -r * 0.3, r * 0.1, r * 1.2, [(0, col), (1, col2)]))
    for k in range(4):
        ctx.save()
        ctx.rotate(k * TAU / 4 + 0.3)
        rrect(ctx, r * 0.22, -r * 0.18, r * 0.55, r * 0.36, r * 0.12)
        fill(ctx, (0.08, 0.06, 0.04, 0.85))
        ctx.restore()
    ctx.arc(0, 0, r * 0.12, 0, TAU)
    fill(ctx, hexc("3a2614"))
    ctx.restore()


def sc_antgears(ctx, t, o):
    """The mechanism: reconstruction with turning gears, or corroded fragments, or an X-ray view."""
    xr = o.get("xray")
    frag = o.get("fragment")
    ctx.rectangle(0, 0, W, H)
    fill(ctx, rad(W * 0.5, H * 0.45, 100, 1200, [(0, hexc("2a2118") if not xr else hexc("0c1a2a")), (1, hexc("0a0806") if not xr else hexc("02060c"))]))
    br, br2 = (hexc("e0b06a"), hexc("7a4f20"))
    if frag:
        br, br2 = hexc("7a9a6a"), hexc("2c3e30")
    if xr:
        br, br2 = hexc("dff2ff"), hexc("3a6a8a")
    sp = 0.0 if frag else 0.35
    gears = [(0.5, 0.52, 230, 223 // 4, 1), (0.25, 0.71, 120, 32, -1), (0.74, 0.73, 140, 38, -1), (0.3, 0.36, 90, 24, -1), (0.72, 0.35, 100, 28, -1), (0.52, 0.84, 80, 22, -1)]
    for i, (gx, gy, r, n, dirn) in enumerate(gears):
        if o.get("broken") and i in (2, 4):
            continue
        a = t * sp * dirn * (230 / r)
        _gear(ctx, W * gx, H * gy, r, n, a, br, br2)
    if not frag and not xr:
        # front dial ring with pointers for sun and moon
        cx, cy = W * 0.5, H * 0.52
        ctx.arc(cx, cy, 300, 0, TAU)
        ctx.set_line_width(14)
        ctx.set_source_rgba(0.85, 0.65, 0.35, 0.8)
        ctx.stroke()
        for k in range(36):
            a = k * TAU / 36
            ctx.move_to(cx + math.cos(a) * 285, cy + math.sin(a) * 285)
            ctx.line_to(cx + math.cos(a) * 310, cy + math.sin(a) * 310)
            ctx.set_line_width(3)
            ctx.stroke()
        for rr, spd, col in ((250, 0.2, hexc("ffd34a")), (200, 0.55, hexc("cfd8e6"))):
            a = t * spd
            ctx.move_to(cx, cy)
            ctx.line_to(cx + math.cos(a) * rr, cy + math.sin(a) * rr)
            ctx.set_line_width(6)
            ctx.set_source_rgba(*col[:3], 1)
            ctx.stroke()
            ctx.arc(cx + math.cos(a) * rr, cy + math.sin(a) * rr, 22, 0, TAU)
            fill(ctx, col)
        # crank handle
        hx, hy = W * 0.9, H * 0.6
        ctx.set_line_width(16)
        ctx.set_source_rgba(0.5, 0.35, 0.18, 1)
        ctx.move_to(W * 0.78, H * 0.6)
        ctx.line_to(hx, hy)
        ctx.line_to(hx + math.cos(t * 0.8) * 50, hy + math.sin(t * 0.8) * 50)
        ctx.stroke()
    if frag or xr:
        rnd = np.random.default_rng(10)
        for k in range(160 if xr else 70):
            x, y = W * (0.1 + rnd.random() * 0.8), H * (0.2 + rnd.random() * 0.6)
            ctx.set_font_size(26)
            ctx.select_font_face("Serif")
            ctx.move_to(x, y)
            ctx.set_source_rgba(*((0.85, 0.95, 1, 0.45) if xr else (0.75, 0.8, 0.6, 0.35)))
            ctx.show_text("ΑΒΓΔΕΖΗΘΚΛΜΝΞΠΡΣΤΦΧΨΩ"[k % 21])
    if frag:
        # crust over everything
        rnd = np.random.default_rng(11)
        for k in range(40):
            ellipse(ctx, W * (0.15 + rnd.random() * 0.7), H * (0.2 + rnd.random() * 0.6), 30 + rnd.random() * 50, 20 + rnd.random() * 30)
            fill(ctx, (0.3, 0.4, 0.3, 0.45))
    if xr:
        y = (t * 0.25 % 1.0) * H
        ctx.rectangle(0, y - 6, W, 12)
        fill(ctx, (0.7, 0.9, 1, 0.35))
        glow(ctx, W * 0.5, y, 400, hexc("9fd8ff"), 0.15)
    glow(ctx, W * 0.5, H * 0.42, 600, hexc("ffcf7a") if not xr else hexc("9fd8ff"), 0.08)


SCENES_AK = {"antsea": sc_antsea, "antunder": sc_antunder, "anthelmet": sc_anthelmet, "antmuseum": sc_antmuseum, "antgears": sc_antgears}

# ------------------------------------------------------------------ Tunguska scenes
def _tgsky(ctx, t, o, hor=0.55):
    if o.get("night_glow"):
        sky(ctx, hexc("1a2038"), hexc("b8b2d0"), H * hor)
        glow(ctx, W * 0.5, H * hor, 900, hexc("f0e6ff"), 0.35)
        return
    if o.get("blast"):
        sky(ctx, hexc("7a1e10"), hexc("ffa040"), H * hor)
        return
    sky(ctx, hexc("143660"), hexc("a8b8c6"), H * hor)
    clouds(ctx, t, 200, 5, (1, 1, 1, 0.45), 8, 1.0, 91.0)
    fb = o.get("fireball")
    if fb:
        # streak from upper left to the right, brighter as it goes
        x0, y0 = W * -0.1, H * 0.02
        x1, y1 = W * 0.62 + fb * W * 0.1, H * 0.2 + fb * H * 0.05
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for k, (w_, a_) in enumerate(((90, 0.25), (45, 0.5), (16, 0.9))):
            ctx.set_line_width(w_)
            ctx.set_source(lin(x0, y0, x1, y1, [(0, (1, 0.8, 0.4, 0)), (1, (1, 0.95, 0.8, a_))]))
            ctx.move_to(x0, y0)
            ctx.line_to(x1, y1)
            ctx.stroke()
        fl = 0.9 + 0.1 * math.sin(t * 20)
        glow(ctx, x1, y1, (250 + 400 * fb) * fl, hexc("fff0b0"), 0.9)
        ctx.arc(x1, y1, 40 + 30 * fb, 0, TAU)
        fill(ctx, (1, 1, 0.95, 1))
        ctx.rectangle(0, 0, W, H)
        fill(ctx, (1, 0.7, 0.4, 0.06 + 0.12 * fb))


def _cabin(ctx, x, y, s, t, broken=False, glow_win=False):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    w_, h_ = 520, 300
    for k in range(9):
        rrect(ctx, -w_ / 2 - 10, -h_ + k * (h_ / 9), w_ + 20, h_ / 9 - 2, 14)
        fill(ctx, lin(0, -h_ + k * h_ / 9, 0, -h_ + (k + 1) * h_ / 9, [(0, hexc("8a5a32")), (1, hexc("5a3a1e"))]))
    poly(ctx, [(-w_ / 2 - 60, -h_), (0, -h_ - 200), (w_ / 2 + 60, -h_)])
    fill(ctx, lin(0, -h_ - 200, 0, -h_, [(0, hexc("4a3a2a")), (1, hexc("2e2418"))]))
    for wx in (-150, 120):
        ctx.rectangle(wx - 50, -h_ + 70, 100, 90)
        fill(ctx, hexc("ffcf7a") if glow_win else hexc("1a2230"))
        ctx.set_line_width(8)
        ctx.set_source_rgba(0.85, 0.8, 0.7, 1)
        ctx.rectangle(wx - 50, -h_ + 70, 100, 90)
        ctx.stroke()
        if broken:
            ctx.set_line_width(3)
            ctx.set_source_rgba(0.9, 0.95, 1, 0.8)
            for a in range(6):
                ctx.move_to(wx, -h_ + 115)
                ctx.line_to(wx + math.cos(a) * 60, -h_ + 115 + math.sin(a) * 50)
            ctx.stroke()
        else:
            ctx.move_to(wx, -h_ + 70)
            ctx.line_to(wx, -h_ + 160)
            ctx.stroke()
    ctx.rectangle(-30, -170, 80, 170)
    fill(ctx, hexc("3a2614"))
    # porch with bench
    ctx.rectangle(-w_ / 2 - 40, -12, w_ + 80, 24)
    fill(ctx, hexc("6b4626"))
    for px in (-w_ / 2 - 30, w_ / 2 + 20):
        ctx.rectangle(px, -h_ + 20, 16, h_ - 20)
        fill(ctx, hexc("5a3a1e"))
    ctx.restore()


def sc_tgpost(ctx, t, o):
    shake = o.get("shake")
    if shake:
        ctx.save()
        ctx.translate(math.sin(t * 47) * 14, math.cos(t * 39) * 10)
    hor = 0.55
    if o.get("inside"):
        ctx.rectangle(0, 0, W, H)
        fill(ctx, lin(0, 0, 0, H, [(0, hexc("5a3a1e")), (1, hexc("2e1e10"))]))
        for k in range(12):
            ctx.rectangle(0, k * H / 12, W, 6)
            fill(ctx, (0, 0, 0, 0.3))
        for wx in (0.25, 0.7):
            ctx.rectangle(W * wx - 140, H * 0.25, 280, 260)
            fill(ctx, hexc("8a2f24"))
            for k in range(6):
                ctx.rectangle(W * wx - 140 + k * 47, H * 0.25, 20, 260)
                fill(ctx, (0, 0, 0, 0.18))
            glow(ctx, W * wx, H * 0.25 + 130, 120, hexc("ffe6b0"), 0.25)
        ctx.rectangle(0, H * 0.75, W, H * 0.25)
        fill(ctx, hexc("3a2614"))
        fl = 0.9 + 0.1 * math.sin(t * 9)
        rrect(ctx, W * 0.45, H * 0.6, 120, 160, 16)
        fill(ctx, hexc("2a2620"))
        glow(ctx, W * 0.5, H * 0.58, 320 * fl, hexc("ffcf7a"), 0.55)
        ellipse(ctx, W * 0.5, H * 0.58, 22, 34)
        fill(ctx, (1, 0.9, 0.6, 1))
        if shake:
            ctx.restore()
        return
    _tgsky(ctx, t, o, hor)
    # distant taiga
    treeline(ctx, H * hor + 20, t, n=40, hmin=120, hmax=220, col=hexc("2e4a3a") if not o.get("night_glow") else hexc("1f2a33"), seed=21)
    if o.get("smoke"):
        sx = W * 0.72
        for k in range(14):
            yy = H * hor - k * 70
            r = 40 + k * k * 4 + math.sin(t + k) * 6
            ctx.arc(sx + k * k * 3 + math.sin(t * 0.3 + k * 0.7) * 20, yy, r, 0, TAU)
            ctx.set_source_rgba(0.35, 0.32, 0.3, 0.3 - k * 0.015)
            ctx.fill()
    # ground
    ctx.rectangle(-20, H * hor + 10, W + 40, H)
    fill(ctx, lin(0, H * hor, 0, H, [(0, hexc("5a6a3a")), (1, hexc("3a4424"))]))
    bend = 0.0
    if o.get("blast"):
        bend = 0.35 + 0.1 * math.sin(t * 9)
    for k in range(6):
        x = W * (0.03 + k * 0.19)
        if 0.25 < x / W < 0.75:
            continue
        ctx.save()
        ctx.translate(x, H * 0.9)
        ctx.rotate(bend)
        pine(ctx, 0, 0, 520 + (k % 2) * 120, t, col=hexc("1f3a2a"), seed=k)
        ctx.restore()
    _cabin(ctx, W * 0.5, H * 0.86, 1.05, t, broken=o.get("broken"), glow_win=o.get("night_glow"))
    if o.get("blast"):
        ctx.rectangle(0, 0, W, H)
        fill(ctx, (1, 0.6, 0.3, 0.15 + 0.08 * math.sin(t * 12)))
        r = (t * 900) % 1600
        ctx.arc(W * 0.8, H * 0.5, r, 0, TAU)
        ctx.set_line_width(40)
        ctx.set_source_rgba(1, 1, 1, 0.25)
        ctx.stroke()
    if o.get("dust"):
        for k in range(30):
            ellipse(ctx, (k * 73 + t * 60) % (W + 200) - 100, H * (0.7 + (k % 5) * 0.05), 150, 50)
            ctx.set_source_rgba(0.6, 0.55, 0.45, 0.12)
            ctx.fill()
        for k in range(25):
            ctx.save()
            ctx.translate((k * 131 + t * 300) % W, (k * 211 + t * 200) % H)
            ctx.rotate(t * 3 + k)
            ellipse(ctx, 0, 0, 10, 5)
            fill(ctx, (0.3, 0.45, 0.2, 0.8))
            ctx.restore()
    if shake:
        ctx.restore()


def _fallen(ctx, x, y, L, ang, col=None):
    ctx.save()
    ctx.translate(x, y)
    ctx.rotate(ang)
    rrect(ctx, 0, -9, L, 18, 8)
    fill(ctx, col or hexc("4a3420"))
    ctx.restore()


def sc_tgforest(ctx, t, o):
    if o.get("aerial"):
        # seen from above: trees fallen radially out from the centre
        ctx.rectangle(0, 0, W, H)
        fill(ctx, rad(W * 0.5, H * 0.5, 50, 1200, [(0, hexc("3a2e22")), (0.4, hexc("5a4a32")), (1, hexc("3d5a34"))]))
        rnd = np.random.default_rng(5)
        cx, cy = W * 0.5, H * 0.5
        for k in range(700):
            a = rnd.random() * TAU
            r = 120 + rnd.random() ** 0.6 * 1100
            x, y = cx + math.cos(a) * r, cy + math.sin(a) * r * 1.1
            _fallen(ctx, x, y, 40 + rnd.random() * 40, a + rnd.normal(0, 0.08), hexc("2a1e14") if r < 400 else hexc("5a4630"))
        for k in range(30):
            a = rnd.random() * TAU
            r = rnd.random() * 110
            ctx.arc(cx + math.cos(a) * r, cy + math.sin(a) * r, 9, 0, TAU)
            fill(ctx, hexc("111111"))
        # living forest at the corners
        for k in range(40):
            x, y = rnd.random() * W, rnd.random() * H
            if math.hypot(x - cx, (y - cy) / 1.1) > 1050:
                ctx.arc(x, y, 40, 0, TAU)
                fill(ctx, hexc("2e4a30"))
        glow(ctx, cx, cy, 200, hexc("ffb070"), 0.08 * (1 + math.sin(t)))
        return
    hor = 0.48
    if o.get("night_glow"):
        sky(ctx, hexc("1a2038"), hexc("b8b2d0"), H * hor)
        glow(ctx, W * 0.5, H * hor, 900, hexc("f0e6ff"), 0.35)
    else:
        sky(ctx, hexc("143660"), hexc("a8b8c6"), H * hor)
        clouds(ctx, t, 200, 5, (1, 1, 1, 0.4), 8, 0.8, 92.0)
    burnt = o.get("burnt") or o.get("center") or o.get("flattened")
    if o.get("smoke"):
        for k in range(12):
            ctx.arc(W * 0.6 + k * 8, H * hor - k * 70, 50 + k * 16, 0, TAU)
            ctx.set_source_rgba(0.25, 0.22, 0.2, 0.45 - k * 0.03)
            ctx.fill()
    # far ridge: living taiga
    treeline(ctx, H * hor + 30, t, n=44, hmin=90, hmax=170, col=hexc("2e4a3a"), seed=33)
    ground = (hexc("3a3026"), hexc("1e1812")) if burnt else (hexc("5a6a3a"), hexc("34401f"))
    ctx.rectangle(-20, H * hor + 20, W + 40, H)
    fill(ctx, lin(0, H * hor, 0, H, [(0, ground[0]), (1, ground[1])]))
    if o.get("swamp"):
        for k, (px, py, rx) in enumerate([(0.3, 0.68, 0.18), (0.72, 0.72, 0.14), (0.5, 0.82, 0.22)]):
            ellipse(ctx, W * px, H * py, W * rx, H * 0.03)
            fill(ctx, lin(0, H * py - 30, 0, H * py + 30, [(0, hexc("5a7088")), (1, hexc("2a3a48"))]))
            ellipse(ctx, W * px - 40, H * py - 6, W * rx * 0.4, 5)
            fill(ctx, (1, 1, 1, 0.25 + 0.1 * math.sin(t * 2 + k)))
        rnd = np.random.default_rng(9)
        for k in range(60):
            ctx.arc(rnd.random() * W, H * (0.6 + rnd.random() * 0.4), 10 + rnd.random() * 14, 0, TAU)
            fill(ctx, (0.45, 0.55, 0.25, 0.7))
    if o.get("flattened"):
        rnd = np.random.default_rng(14)
        for k in range(60):
            y = H * (0.56 + rnd.random() * 0.42)
            sc_ = 0.5 + (y - H * 0.56) / (H * 0.42)
            _fallen(ctx, rnd.random() * W, y, (160 + rnd.random() * 120) * sc_, rnd.normal(0, 0.12) + (math.pi if k % 2 else 0) * 0, hexc("4a3420") if k % 3 else hexc("2a1e14"))
    if o.get("center"):
        rnd = np.random.default_rng(17)
        for k in range(16):
            x = W * (0.04 + k * 0.062) + rnd.normal(0, 10)
            h = 400 + rnd.random() * 300
            base = H * (0.7 + (k % 3) * 0.06)
            ctx.rectangle(x - 10, base - h, 20, h)
            fill(ctx, lin(x - 10, 0, x + 10, 0, [(0, hexc("2a201a")), (1, hexc("0e0a08"))]))
            for j in range(3):
                yy = base - h * (0.5 + j * 0.15)
                ctx.move_to(x, yy)
                ctx.line_to(x + (1 if j % 2 else -1) * 30, yy - 25)
                ctx.set_line_width(6)
                ctx.set_source_rgba(0.08, 0.06, 0.05, 1)
                ctx.stroke()
    if o.get("burnt") and not o.get("flattened"):
        rnd = np.random.default_rng(19)
        for k in range(20):
            x = rnd.random() * W
            ctx.rectangle(x - 8, H * 0.62 - 120, 16, 120)
            fill(ctx, hexc("1a1410"))
    if o.get("dig"):
        ellipse(ctx, W * 0.5, H * 0.8, 260, 70)
        fill(ctx, hexc("1a120c"))
        if o.get("water"):
            ellipse(ctx, W * 0.5, H * 0.81, 220, 50)
            fill(ctx, lin(0, H * 0.78, 0, H * 0.84, [(0, hexc("5a6a78")), (1, hexc("2a323a"))]))
            ellipse(ctx, W * 0.45, H * 0.8, 80, 6)
            fill(ctx, (1, 1, 1, 0.25 + 0.1 * math.sin(t * 2)))
        poly(ctx, [(W * 0.72, H * 0.8), (W * 0.82, H * 0.7), (W * 0.95, H * 0.81)])
        fill(ctx, hexc("4a3626"))
        ctx.set_line_width(10)
        ctx.set_source_rgba(0.45, 0.32, 0.18, 1)
        ctx.move_to(W * 0.8, H * 0.72)
        ctx.line_to(W * 0.86, H * 0.6)
        ctx.stroke()
        rrect(ctx, W * 0.775, H * 0.71, 50, 40, 6)
        fill(ctx, hexc("6a6a6a"))
    if o.get("camp"):
        for k, x in enumerate((0.25, 0.48)):
            poly(ctx, [(W * x - 130, H * 0.72), (W * x, H * 0.58), (W * x + 130, H * 0.72)])
            fill(ctx, lin(W * x - 130, 0, W * x + 130, 0, [(0, hexc("d8ccb0")), (1, hexc("9a8e74"))]))
            poly(ctx, [(W * x - 25, H * 0.72), (W * x, H * 0.64), (W * x + 25, H * 0.72)])
            fill(ctx, hexc("2a2218"))
        fx_, fy = W * 0.7, H * 0.76
        fl = 0.85 + 0.15 * math.sin(t * 11)
        glow(ctx, fx_, fy - 30, 200 * fl, hexc("ffb050"), 0.5)
        poly(ctx, [(fx_ - 40, fy), (fx_, fy - 90 * fl), (fx_ + 40, fy)])
        fill(ctx, (1, 0.7, 0.25, 0.9))
        for k in range(5):
            ctx.arc(fx_ + math.sin(t + k) * 20, fy - 120 - ((t * 60 + k * 50) % 250), 20 + k * 4, 0, TAU)
            ctx.set_source_rgba(0.6, 0.6, 0.6, 0.2)
            ctx.fill()
        # horse
        hx, hy = W * 0.88, H * 0.74
        ellipse(ctx, hx, hy, 80, 40)
        fill(ctx, hexc("5a3a22"))
        rrect(ctx, hx - 100, hy - 70, 40, 80, 14)
        fill(ctx, hexc("5a3a22"))
        for dx in (-50, -20, 30, 60):
            ctx.rectangle(hx + dx, hy + 20, 12, 70)
            fill(ctx, hexc("4a2e18"))
    if o.get("reindeer"):
        for k, (rx, ry, s_) in enumerate([(0.66, 0.8, 1.5), (0.8, 0.86, 1.3)]):
            x, y = W * rx + math.sin(t * 0.5 + k) * 8, H * ry
            ctx.save()
            ctx.translate(x, y)
            ctx.scale(s_, s_)
            ellipse(ctx, 0, 0, 80, 38)
            fill(ctx, hexc("7a6a58"))
            rrect(ctx, -110, -70, 40, 70, 14)
            fill(ctx, hexc("7a6a58"))
            ctx.set_line_width(5)
            ctx.set_source_rgba(0.35, 0.28, 0.2, 1)
            for sd in (-1, 1):
                ctx.move_to(-95, -70)
                ctx.line_to(-95 + sd * 30, -130)
                ctx.line_to(-95 + sd * 45, -150)
                ctx.move_to(-95 + sd * 15, -100)
                ctx.line_to(-95 + sd * 40, -110)
            ctx.stroke()
            for dx in (-50, -25, 30, 55):
                ctx.rectangle(dx, 20, 10, 60)
                fill(ctx, hexc("5a4a3a"))
            ctx.restore()
    # foreground standing pines when the forest is alive
    if not burnt and not o.get("swamp"):
        for k, x in enumerate((0.04, 0.95)):
            pine(ctx, W * x, H * 1.02, 900, t, col=hexc("1f3a2a"), seed=40 + k)


def sc_tgsky(ctx, t, o):
    """High above Siberia: the rock/comet entering the atmosphere, or bursting."""
    sky(ctx, hexc("03060f"), hexc("2a4a78"), H * 0.75)
    rnd = np.random.default_rng(8)
    for k in range(80):
        ctx.arc(rnd.random() * W, rnd.random() * H * 0.4, 1 + rnd.random() * 2, 0, TAU)
        ctx.set_source_rgba(1, 1, 1, 0.4 + 0.4 * abs(math.sin(t + k)))
        ctx.fill()
    # curved horizon with forest far below
    ctx.arc(W * 0.5, H * 2.6, H * 1.85, 0, TAU)
    fill(ctx, rad(W * 0.5, H * 0.8, 50, 1600, [(0, hexc("3a5a3a")), (1, hexc("1c2e22"))]))
    ctx.arc(W * 0.5, H * 2.6, H * 1.87, math.pi * 1.2, math.pi * 1.8)
    ctx.set_line_width(30)
    ctx.set_source_rgba(0.5, 0.75, 1, 0.35)
    ctx.stroke()
    if o.get("burst"):
        r = 150 + (t * 250) % 900
        bx, by = W * 0.5, H * 0.58
        glow(ctx, bx, by, r * 1.6, hexc("fff0b0"), 0.9)
        ctx.arc(bx, by, r * 0.5, 0, TAU)
        fill(ctx, (1, 1, 0.95, 0.95))
        ctx.arc(bx, by, r, 0, TAU)
        ctx.set_line_width(20)
        ctx.set_source_rgba(1, 0.85, 0.5, 0.5)
        ctx.stroke()
        ctx.rectangle(0, 0, W, H)
        fill(ctx, (1, 0.9, 0.6, 0.18))
    else:
        p = (t * 0.12) % 1.0
        x, y = W * (0.15 + p * 0.5), H * (0.12 + p * 0.4)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for w_, a_ in ((80, 0.25), (35, 0.6), (12, 1)):
            ctx.set_line_width(w_)
            ctx.set_source(lin(x - 600, y - 480, x, y, [(0, (0.6, 0.85, 1, 0)), (1, (1, 0.95, 0.85, a_))]))
            ctx.move_to(x - 600, y - 480)
            ctx.line_to(x, y)
            ctx.stroke()
        glow(ctx, x, y, 220, hexc("ffe0a0"), 0.9)
        # rocky body
        ctx.save()
        ctx.translate(x, y)
        ctx.rotate(t * 0.5)
        poly(ctx, [(-40, -20), (-10, -42), (30, -30), (45, 5), (20, 38), (-25, 35), (-45, 10)])
        fill(ctx, rad(-10, -10, 5, 50, [(0, hexc("ffefc0")), (1, hexc("a8643a"))]))
        ctx.restore()


SCENES_TG = {"tgpost": sc_tgpost, "tgforest": sc_tgforest, "tgsky": sc_tgsky}

# ------------------------------------------------------------------ Voynich scenes
def sc_vyvilla(ctx, t, o):
    sky(ctx, hexc("2a3a66"), hexc("f0a86a"), H * 0.52)
    glow(ctx, W * 0.25, H * 0.45, 400, hexc("ffcf8a"), 0.5)
    clouds(ctx, t, 220, 5, (1, 0.85, 0.75, 0.35), 8, 0.6, 101.0)
    # rolling hills
    for k, (y0, col) in enumerate([(0.5, "6a6a4a"), (0.56, "5a6a3a")]):
        ctx.move_to(-40, H)
        for i in range(13):
            ctx.line_to(i * W / 12, H * (y0 + 0.025 * math.sin(i * 1.3 + k)))
        ctx.line_to(W + 40, H)
        ctx.close_path()
        fill(ctx, hexc(col))
    # villa: ochre facade with arches and a tower
    vx, vy = W * 0.5, H * 0.66
    ctx.rectangle(vx - 380, vy - 330, 760, 330)
    fill(ctx, lin(vx - 380, 0, vx + 380, 0, [(0, hexc("e0b27a")), (1, hexc("b07e4e"))]))
    ctx.rectangle(vx + 160, vy - 520, 180, 190)
    fill(ctx, lin(vx + 160, 0, vx + 340, 0, [(0, hexc("e0b27a")), (1, hexc("a87244"))]))
    poly(ctx, [(vx + 140, vy - 520), (vx + 250, vy - 590), (vx + 360, vy - 520)])
    fill(ctx, hexc("9a4a30"))
    poly(ctx, [(vx - 410, vy - 330), (vx - 380, vy - 370), (vx + 380, vy - 370), (vx + 410, vy - 330)])
    fill(ctx, hexc("9a4a30"))
    for k in range(7):
        ax = vx - 330 + k * 100
        ctx.move_to(ax - 30, vy)
        ctx.line_to(ax - 30, vy - 110)
        ctx.arc(ax, vy - 110, 30, math.pi, 0)
        ctx.line_to(ax + 30, vy)
        ctx.close_path()
        fill(ctx, hexc("4a3020"))
        ctx.rectangle(ax - 22, vy - 270, 44, 70)
        fill(ctx, hexc("ffcf7a") if k % 3 == 1 else hexc("3a2a1e"))
    for k in range(3):
        ctx.rectangle(vx + 210 + k * 0, vy - 480, 80, 60)
        fill(ctx, hexc("3a2a1e"))
    # cypresses
    for k, x in enumerate((0.08, 0.16, 0.86, 0.94)):
        cx_, cy_ = W * x, H * 0.72
        sw = math.sin(t * 0.8 + k) * 6
        ctx.move_to(cx_, cy_)
        ctx.curve_to(cx_ - 55, cy_ - 150, cx_ - 30 + sw, cy_ - 420, cx_ + sw, cy_ - 520)
        ctx.curve_to(cx_ + 30 + sw, cy_ - 420, cx_ + 55, cy_ - 150, cx_, cy_)
        fill(ctx, lin(cx_ - 50, 0, cx_ + 50, 0, [(0, hexc("2a3a22")), (1, hexc("15201a"))]))
    # gravel path
    poly(ctx, [(W * 0.42, H), (W * 0.47, vy), (W * 0.53, vy), (W * 0.58, H)])
    fill(ctx, lin(0, vy, 0, H, [(0, hexc("c8b088")), (1, hexc("8a7458"))]))
    ctx.rectangle(0, 0, W, H)
    fill(ctx, (0.05, 0.03, 0.08, 0.12))


def _glyphs(ctx, x, y, w, rows, size, seed, col=(0.25, 0.18, 0.12, 0.9)):
    rnd = np.random.default_rng(seed)
    ctx.set_source_rgba(*col)
    ctx.set_line_width(size * 0.13)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for r in range(rows):
        cx = x
        yy = y + r * size * 1.5
        while cx < x + w - size:
            n = rnd.integers(2, 6)
            for _ in range(n):
                g = rnd.integers(0, 6)
                s = size * 0.5
                if g == 0:
                    ctx.arc(cx + s * 0.5, yy, s * 0.4, 0, TAU)
                elif g == 1:
                    ctx.move_to(cx, yy + s * 0.4)
                    ctx.curve_to(cx + s * 0.3, yy - s, cx + s * 0.8, yy - s, cx + s, yy + s * 0.4)
                elif g == 2:
                    ctx.move_to(cx + s * 0.2, yy - s * 0.9)
                    ctx.line_to(cx + s * 0.2, yy + s * 0.4)
                    ctx.arc(cx + s * 0.55, yy, s * 0.35, math.pi, 0)
                elif g == 3:
                    ctx.move_to(cx, yy)
                    ctx.curve_to(cx + s * 0.4, yy - s * 0.6, cx + s * 0.8, yy + s * 0.6, cx + s, yy)
                elif g == 4:
                    ctx.arc(cx + s * 0.5, yy, s * 0.4, 0.3, TAU - 0.3)
                else:
                    ctx.move_to(cx + s * 0.1, yy + s * 0.4)
                    ctx.line_to(cx + s * 0.5, yy - s * 0.9)
                    ctx.line_to(cx + s * 0.9, yy + s * 0.4)
                ctx.new_sub_path()
                cx += s * 1.15
            cx += size * 0.6
        ctx.stroke()


def _vyplant(ctx, x, y, s, t, seed, kind=0):
    rnd = np.random.default_rng(seed)
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    # tangled roots
    ctx.set_line_width(10)
    for k in range(7):
        ctx.move_to(0, 0)
        a = rnd.uniform(0.3, 2.8)
        ctx.curve_to(math.cos(a) * 60, 40 + rnd.random() * 30, math.cos(a) * 120, 80 + rnd.random() * 60, math.cos(a) * (140 + rnd.random() * 60), 150 + rnd.random() * 60)
        ctx.set_source_rgba(0.55, 0.38, 0.2, 0.9)
        ctx.stroke()
    ellipse(ctx, 0, 30, 60, 40)
    fill(ctx, hexc("9a6a3a"))
    # stem
    sw = math.sin(t * 0.8 + seed) * 8
    ctx.move_to(0, 0)
    ctx.curve_to(10, -120, -10 + sw, -260, sw, -360)
    ctx.set_line_width(12)
    ctx.set_source_rgba(0.35, 0.5, 0.25, 1)
    ctx.stroke()
    # odd leaves
    for k in range(5 if kind == 0 else 7):
        yy = -60 - k * 55
        side = 1 if k % 2 else -1
        ctx.save()
        ctx.translate(sw * (k / 5), yy)
        ctx.rotate(side * (0.6 + 0.1 * math.sin(t + k)))
        ellipse(ctx, side * 70, 0, 75, 24 if kind == 0 else 34)
        fill(ctx, lin(0, -30, 0, 30, [(0, hexc("7aa04a")), (1, hexc("3f6a2c"))]))
        if kind == 1:
            for j in range(4):
                ctx.arc(side * (30 + j * 25), 0, 6, 0, TAU)
                fill(ctx, hexc("2f5a24"))
        ctx.restore()
    # flower: blue and red petals in a strange ring
    fx_, fy = sw, -380
    for k in range(9 if kind == 0 else 6):
        a = k * TAU / (9 if kind == 0 else 6) + t * 0.1
        ellipse(ctx, fx_ + math.cos(a) * 45, fy + math.sin(a) * 45, 32, 22)
        fill(ctx, hexc("4a6ab8") if k % 2 else hexc("c8563a"))
    ctx.arc(fx_, fy, 30, 0, TAU)
    fill(ctx, hexc("e0b84a"))
    ctx.restore()


def sc_vybook(ctx, t, o):
    page = o.get("page", "plant")
    ctx.rectangle(0, 0, W, H)
    fill(ctx, rad(W * 0.5, H * 0.5, 100, 1100, [(0, hexc("4a3020")), (1, hexc("1a100a"))]))
    # candle light
    fl = 0.9 + 0.1 * math.sin(t * 9)
    glow(ctx, W * 0.15, H * 0.15, 600 * fl, hexc("ffcf7a"), 0.25)
    if page == "copy":
        # dealer's notebook with copied glyphs and a pencil
        rrect(ctx, W * 0.1, H * 0.2, W * 0.8, H * 0.62, 10)
        fill(ctx, hexc("efe9d8"))
        for k in range(22):
            ctx.rectangle(W * 0.1, H * 0.24 + k * 50, W * 0.8, 2)
            fill(ctx, (0.4, 0.5, 0.7, 0.35))
        _glyphs(ctx, W * 0.14, H * 0.27, W * 0.7, 12, 46, 77, (0.15, 0.15, 0.2, 0.85))
        ctx.save()
        ctx.translate(W * 0.62 + math.sin(t * 3) * 20, H * 0.62)
        ctx.rotate(-0.7)
        rrect(ctx, 0, -10, 340, 22, 6)
        fill(ctx, hexc("d8a23a"))
        poly(ctx, [(0, -11), (-40, 0), (0, 11)])
        fill(ctx, hexc("e8c8a0"))
        ctx.restore()
        return
    # open vellum book, two pages
    bx, by, bw, bh = W * 0.06, H * 0.18, W * 0.88, H * 0.66
    rrect(ctx, bx - 14, by - 14, bw + 28, bh + 28, 18)
    fill(ctx, hexc("5a3a22"))
    for side in (0, 1):
        px = bx + side * bw / 2
        ctx.rectangle(px, by, bw / 2, bh)
        fill(ctx, lin(px, 0, px + bw / 2, 0, [(0, hexc("e8dcbc") if side else hexc("c9b890")), (0.15, hexc("efe4c6")), (1, hexc("d6c6a0") if side else hexc("efe4c6"))]))
    ctx.rectangle(bx + bw / 2 - 3, by, 6, bh)
    fill(ctx, (0.3, 0.2, 0.1, 0.4))
    # stains
    rnd = np.random.default_rng(31)
    for k in range(10):
        ellipse(ctx, bx + rnd.random() * bw, by + rnd.random() * bh, 30 + rnd.random() * 50, 20 + rnd.random() * 30)
        fill(ctx, (0.6, 0.45, 0.25, 0.08))
    if page in ("plant", "plant2"):
        _glyphs(ctx, bx + 40, by + 60, bw / 2 - 80, 9, 34, 5 if page == "plant" else 6)
        _vyplant(ctx, bx + bw * 0.73, by + bh * 0.62, 1.0, t, 3 if page == "plant" else 8, 0 if page == "plant" else 1)
        _glyphs(ctx, bx + bw / 2 + 40, by + bh - 160, bw / 2 - 80, 3, 30, 9)
        _glyphs(ctx, bx + 40, by + bh * 0.55, bw / 2 - 80, 9, 34, 15 if page == "plant" else 16)
    elif page == "stars":
        cx, cy = bx + bw * 0.5, by + bh * 0.47
        for k, (r, col) in enumerate(((330, "4a6ab8"), (250, "e0b84a"), (170, "c8563a"))):
            ctx.arc(cx, cy, r, 0, TAU)
            ctx.set_line_width(5)
            ctx.set_source_rgba(0.3, 0.2, 0.12, 0.9)
            ctx.stroke()
            ctx.arc(cx, cy, r - 6, 0, TAU)
            ctx.arc_negative(cx, cy, r - 70, TAU, 0)
            fill(ctx, (*hexc(col)[:3], 0.25))
        for k in range(12):
            a = k * TAU / 12 + t * 0.05
            r = 290
            x, y = cx + math.cos(a) * r, cy + math.sin(a) * r
            for j in range(5):
                b = j * TAU / 5 - math.pi / 2
                ctx.line_to(x + math.cos(b) * 18, y + math.sin(b) * 18)
                ctx.line_to(x + math.cos(b + 0.63) * 7, y + math.sin(b + 0.63) * 7)
            ctx.close_path()
            fill(ctx, hexc("e0b84a"))
        # sun face in centre
        ctx.arc(cx, cy, 90, 0, TAU)
        fill(ctx, hexc("e8c04a"))
        for k in range(16):
            a = k * TAU / 16 + t * 0.2
            poly(ctx, [(cx + math.cos(a - 0.1) * 90, cy + math.sin(a - 0.1) * 90), (cx + math.cos(a) * 130, cy + math.sin(a) * 130), (cx + math.cos(a + 0.1) * 90, cy + math.sin(a + 0.1) * 90)])
            fill(ctx, hexc("d89a3a"))
        _glyphs(ctx, cx - 200, cy + 370, 400, 2, 30, 41)
    elif page == "letter":
        _glyphs(ctx, bx + 40, by + 60, bw - 80, 6, 34, 51)
        ctx.save()
        ctx.translate(W * 0.5, H * 0.56)
        ctx.rotate(-0.06 + 0.01 * math.sin(t))
        rrect(ctx, -330, -260, 660, 520, 6)
        fill(ctx, hexc("f4ecd6"))
        ctx.set_source_rgba(0.2, 0.15, 0.1, 0.85)
        ctx.select_font_face("Caveat")
        ctx.set_font_size(54)
        for k, line in enumerate(("Reverende et Eximie", "Domine…", "librum hunc…", "nemo legere potuit", "", "Pragae, 1665")):
            ctx.move_to(-280, -170 + k * 75)
            ctx.show_text(line)
        ctx.arc(200, 190, 50, 0, TAU)
        fill(ctx, (0.6, 0.12, 0.1, 0.9))
        ctx.restore()


def _bookstack(ctx, x, y, n, seed):
    rnd = np.random.default_rng(seed)
    yy = y
    for k in range(n):
        w = 160 + rnd.random() * 80
        h = 26 + rnd.random() * 20
        rrect(ctx, x - w / 2 + rnd.normal(0, 8), yy - h, w, h, 4)
        fill(ctx, [hexc("6a2a1e"), hexc("3a4a2a"), hexc("5a3a22"), hexc("2a3a5a")][k % 4])
        yy -= h


def sc_vylibrary(ctx, t, o):
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, 0, H, [(0, hexc("3a2a1e")), (1, hexc("1e140c"))]))
    # tall window with dusty beam
    wx = W * 0.62
    ctx.move_to(wx, H * 0.36)
    ctx.line_to(wx, H * 0.12)
    ctx.arc(wx + 120, H * 0.12, 120, math.pi, 0)
    ctx.line_to(wx + 240, H * 0.36)
    ctx.close_path()
    fill(ctx, lin(0, 0, 0, H * 0.36, [(0, hexc("b8d0e0")), (1, hexc("f0d8a8"))]))
    poly(ctx, [(wx, H * 0.36), (wx + 240, H * 0.36), (W * 0.7, H * 0.8), (W * 0.25, H * 0.8)])
    ctx.set_source_rgba(1, 0.85, 0.55, 0.07 + 0.02 * math.sin(t))
    ctx.fill()
    # shelves full of books
    for row in range(4):
        y = H * (0.12 + row * 0.11)
        ctx.rectangle(0, y, W * 0.5, 14)
        fill(ctx, hexc("4a2e18"))
        rnd = np.random.default_rng(row)
        x = 10
        while x < W * 0.48:
            w = 18 + rnd.random() * 22
            h = 90 + rnd.random() * 40
            ctx.rectangle(x, y - h, w, h)
            fill(ctx, [hexc("6a2a1e"), hexc("3a4a2a"), hexc("5a3a22"), hexc("2a3a5a"), hexc("7a5a2a")][int(rnd.random() * 5)])
            x += w + 2
    # floor
    ctx.rectangle(0, H * 0.78, W, H * 0.22)
    fill(ctx, lin(0, H * 0.78, 0, H, [(0, hexc("4a3220")), (1, hexc("241810"))]))
    if o.get("chests"):
        for k, (cx, s_) in enumerate(((0.22, 1.0), (0.78, 0.9))):
            x, y = W * cx, H * 0.86
            rrect(ctx, x - 200 * s_, y - 180 * s_, 400 * s_, 180 * s_, 10)
            fill(ctx, lin(0, y - 180, 0, y, [(0, hexc("6a4424")), (1, hexc("3a2412"))]))
            for b in (-120, 0, 120):
                ctx.rectangle(x + b * s_ - 10, y - 180 * s_, 20, 180 * s_)
                fill(ctx, hexc("2a2a2a"))
        cx, y = W * 0.5, H * 0.92
        rrect(ctx, cx - 230, y - 200, 460, 200, 10)
        fill(ctx, lin(0, y - 200, 0, y, [(0, hexc("7a5028")), (1, hexc("3a2412"))]))
        if o.get("open"):
            poly(ctx, [(cx - 230, y - 200), (cx - 250, y - 420), (cx + 210, y - 420), (cx + 230, y - 200)])
            fill(ctx, hexc("5a381c"))
            _bookstack(ctx, cx - 110, y - 200, 4, 2)
            _bookstack(ctx, cx + 110, y - 200, 3, 3)
            if o.get("glow_book"):
                gb = 0.6 + 0.4 * abs(math.sin(t * 1.5))
                glow(ctx, cx, y - 250, 160, hexc("ffd88a"), 0.5 * gb)
                rrect(ctx, cx - 60, y - 290, 120, 80, 8)
                fill(ctx, hexc("c8a878"))
                rrect(ctx, cx - 50, y - 282, 100, 64, 6)
                fill(ctx, hexc("b8966a"))
        else:
            rrect(ctx, cx - 240, y - 220, 480, 40, 10)
            fill(ctx, hexc("5a381c"))
    # dust in the beam
    for k in range(30):
        x = W * 0.3 + ((k * 97 + t * 12) % (W * 0.4))
        y = H * 0.4 + ((k * 53 + t * 6) % (H * 0.35))
        ctx.arc(x, y, 2, 0, TAU)
        ctx.set_source_rgba(1, 1, 0.9, 0.35)
        ctx.fill()


def sc_vystudy(ctx, t, o):
    night = o.get("night")
    modern = o.get("modern")
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, 0, H, [(0, hexc("2e3238") if not modern else hexc("3a4452")), (1, hexc("15181c"))]))
    # window
    ctx.rectangle(W * 0.6, H * 0.08, 340, 380)
    fill(ctx, lin(0, H * 0.08, 0, H * 0.3, [(0, hexc("0a1020") if night else hexc("8aa8c8")), (1, hexc("1a2440") if night else hexc("cfd8e0"))]))
    ctx.set_line_width(12)
    ctx.set_source_rgba(0.2, 0.2, 0.22, 1)
    ctx.rectangle(W * 0.6, H * 0.08, 340, 380)
    ctx.move_to(W * 0.6 + 170, H * 0.08)
    ctx.line_to(W * 0.6 + 170, H * 0.08 + 380)
    ctx.stroke()
    # wall board with pinned pages and strings
    rrect(ctx, W * 0.05, H * 0.08, W * 0.48, H * 0.28, 6)
    fill(ctx, hexc("8a6a4a"))
    rnd = np.random.default_rng(12)
    pts = []
    for k in range(7):
        x, y = W * (0.08 + rnd.random() * 0.38), H * (0.1 + rnd.random() * 0.2)
        rrect(ctx, x, y, 110, 80, 3)
        fill(ctx, hexc("efe6cf"))
        _glyphs(ctx, x + 8, y + 18, 95, 3, 18, 100 + k)
        pts.append((x + 55, y + 5))
    ctx.set_line_width(3)
    ctx.set_source_rgba(0.8, 0.15, 0.12, 0.9)
    for a, b in zip(pts, pts[1:]):
        ctx.move_to(*a)
        ctx.line_to(*b)
    ctx.stroke()
    # desk
    ty = H * 0.66
    ctx.rectangle(-20, ty, W + 40, 40)
    fill(ctx, hexc("5a3a22"))
    ctx.rectangle(-20, ty + 40, W + 40, H)
    fill(ctx, hexc("2a1c12"))
    for k in range(4):
        ctx.save()
        ctx.translate(W * (0.12 + k * 0.12), ty - 6)
        ctx.rotate(-0.1 + k * 0.08)
        ctx.rectangle(-80, -30, 160, 36)
        fill(ctx, hexc("efe6cf"))
        ctx.restore()
    if o.get("machine"):
        mx = W * 0.65
        rrect(ctx, mx - 170, ty - 200, 340, 200, 16)
        fill(ctx, lin(0, ty - 200, 0, ty, [(0, hexc("3a3a36")), (1, hexc("1e1e1c"))]))
        for r in range(3):
            for c in range(8):
                ctx.arc(mx - 140 + c * 40, ty - 120 + r * 38, 14, 0, TAU)
                lit = (int(t * 3) + r * 3 + c) % 11 == 0
                fill(ctx, hexc("ffd06a") if lit else hexc("cfc8b0"))
        for k in range(3):
            ctx.arc(mx - 60 + k * 60, ty - 175, 22, 0, TAU)
            fill(ctx, hexc("8a8478"))
    if modern:
        mx = W * 0.62
        rrect(ctx, mx - 190, ty - 300, 380, 250, 12)
        fill(ctx, hexc("1a1c20"))
        rrect(ctx, mx - 175, ty - 285, 350, 220, 6)
        fill(ctx, hexc("0e2a3a"))
        _glyphs(ctx, mx - 160, ty - 250, 320, 5, 22, 300 + int(t * 2) % 5, (0.4, 0.9, 1, 0.8))
        ctx.rectangle(mx - 20, ty - 50, 40, 50)
        fill(ctx, hexc("1a1c20"))
    if o.get("lamp") or night:
        lx = W * 0.25
        ctx.move_to(lx, ty)
        ctx.line_to(lx + 40, ty - 200)
        ctx.set_line_width(10)
        ctx.set_source_rgba(0.2, 0.3, 0.2, 1)
        ctx.stroke()
        poly(ctx, [(lx - 20, ty - 220), (lx + 100, ty - 220), (lx + 70, ty - 170), (lx + 10, ty - 170)])
        fill(ctx, hexc("2a5a3a"))
        glow(ctx, lx + 40, ty - 60, 360, hexc("ffd88a"), 0.45)
    if o.get("people"):
        for k, (x, s_) in enumerate(((0.2, 0.9), (0.82, 1.0))):
            ctx.save()
            ctx.translate(W * x, H * 0.9)
            ctx.scale(s_, s_)
            ellipse(ctx, 0, -470, 55, 65)
            fill(ctx, hexc("1e1a18"))
            rrect(ctx, -110, -410, 220, 420, 70)
            fill(ctx, hexc("1e1a18"))
            ctx.restore()
    if night and not o.get("lamp"):
        ctx.rectangle(0, 0, W, H)
        fill(ctx, (0.02, 0.03, 0.08, 0.25))


def sc_vytrain(ctx, t, o):
    night = o.get("night")
    # landscape rushing by through the window
    ctx.rectangle(0, 0, W, H)
    fill(ctx, hexc("3a2418"))
    wx, wy, ww, wh = W * 0.08, H * 0.12, W * 0.84, H * 0.38
    ctx.save()
    rrect(ctx, wx, wy, ww, wh, 40)
    ctx.clip()
    sky(ctx, hexc("0a1020") if night else hexc("6a9ac8"), hexc("1a2a40") if night else hexc("f0d8b0"), wy + wh * 0.6)
    for k in range(10):
        x = ((k * 230 - t * 600) % (W + 400)) - 200
        ctx.arc(x, wy + wh * 0.65, 140, math.pi, 0)
        fill(ctx, hexc("1a2a1a") if night else hexc("5a7a3a"))
    for k in range(3):
        x = ((k * 460 - t * 1500) % (W + 300)) - 150
        ctx.rectangle(x, wy + wh * 0.15, 10, wh)
        fill(ctx, (0.15, 0.1, 0.06, 0.7))
        ctx.rectangle(x - 30, wy + wh * 0.18, 70, 6)
        fill(ctx, (0.15, 0.1, 0.06, 0.7))
    if night:
        ctx.arc(wx + ww * 0.8, wy + 80, 40, 0, TAU)
        fill(ctx, hexc("efe9d8"))
    ctx.restore()
    ctx.set_line_width(26)
    ctx.set_source_rgba(0.45, 0.3, 0.18, 1)
    rrect(ctx, wx, wy, ww, wh, 40)
    ctx.stroke()
    # seat backs and small table
    rrect(ctx, W * 0.04, H * 0.55, W * 0.92, H * 0.2, 30)
    fill(ctx, lin(0, H * 0.55, 0, H * 0.75, [(0, hexc("7a2a24")), (1, hexc("4a1814"))]))
    for k in range(6):
        ctx.arc(W * (0.12 + k * 0.15), H * 0.62, 10, 0, TAU)
        fill(ctx, hexc("3a100c"))
    ty = H * 0.78 + math.sin(t * 14) * 3
    rrect(ctx, W * 0.15, ty, W * 0.7, 40, 8)
    fill(ctx, hexc("6a4424"))
    ctx.rectangle(0, ty + 40, W, H)
    fill(ctx, hexc("2a1810"))
    if o.get("book"):
        rrect(ctx, W * 0.36, ty - 30, W * 0.28, 40, 6)
        fill(ctx, hexc("c8a878"))
        rrect(ctx, W * 0.36, ty - 40, W * 0.28, 14, 6)
        fill(ctx, hexc("efe4c6"))
    else:
        # leather suitcase
        rrect(ctx, W * 0.3, ty - 220, W * 0.4, 220, 18)
        fill(ctx, lin(0, ty - 220, 0, ty, [(0, hexc("8a5a2a")), (1, hexc("5a3818"))]))
        rrect(ctx, W * 0.46, ty - 260, W * 0.08, 50, 14)
        ctx.set_line_width(12)
        ctx.set_source_rgba(0.3, 0.2, 0.1, 1)
        ctx.stroke()
        for x in (0.36, 0.64):
            ctx.rectangle(W * x - 10, ty - 220, 20, 220)
            fill(ctx, hexc("4a2a10"))


def sc_vyvault(ctx, t, o):
    """Rare-book library: dark marble hall, glass case with the open manuscript."""
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, 0, H, [(0, hexc("1a1e24")), (1, hexc("0a0c10"))]))
    # translucent marble wall panels glowing
    for k in range(4):
        x = W * (0.02 + k * 0.25)
        rrect(ctx, x, H * 0.06, W * 0.22, H * 0.5, 6)
        fill(ctx, rad(x + W * 0.11, H * 0.3, 20, 500, [(0, hexc("d8a860")), (1, hexc("5a3a1c"))]))
        rnd = np.random.default_rng(k)
        for j in range(6):
            ctx.move_to(x + rnd.random() * W * 0.22, H * 0.06)
            ctx.curve_to(x + rnd.random() * W * 0.22, H * 0.2, x + rnd.random() * W * 0.22, H * 0.4, x + rnd.random() * W * 0.22, H * 0.56)
            ctx.set_line_width(3)
            ctx.set_source_rgba(0.95, 0.8, 0.5, 0.3)
            ctx.stroke()
    # glass case on a plinth
    cx = W * 0.5
    rrect(ctx, cx - 260, H * 0.7, 520, H * 0.3, 8)
    fill(ctx, lin(cx - 260, 0, cx + 260, 0, [(0, hexc("2a2e34")), (1, hexc("15181c"))]))
    rrect(ctx, cx - 280, H * 0.5, 560, H * 0.2, 6)
    fill(ctx, (0.6, 0.8, 0.9, 0.12))
    ctx.set_line_width(4)
    ctx.set_source_rgba(0.8, 0.9, 1, 0.45)
    rrect(ctx, cx - 280, H * 0.5, 560, H * 0.2, 6)
    ctx.stroke()
    # tiny open book inside
    bx, by = cx - 200, H * 0.6
    poly(ctx, [(bx, by), (cx, by - 40), (cx + 200, by), (cx + 200, by + 110), (cx, by + 80), (bx, by + 110)])
    fill(ctx, hexc("efe4c6"))
    _vyplant(ctx, cx + 100, by + 80, 0.18, t, 3)
    _glyphs(ctx, bx + 20, by + 10, 160, 4, 14, 9)
    glow(ctx, cx, by + 40, 300, hexc("fff0c8"), 0.25 + 0.05 * math.sin(t))
    poly(ctx, [(cx - 270, H * 0.51), (cx - 200, H * 0.51), (cx - 320, H * 0.69), (cx - 390, H * 0.69)])
    fill(ctx, (1, 1, 1, 0.08))
    if o.get("dark"):
        ctx.rectangle(0, 0, W, H)
        fill(ctx, rad(cx, H * 0.6, 200, 1200, [(0, (0, 0, 0, 0)), (1, (0, 0, 0, 0.7))]))


SCENES_VY = {"vyvilla": sc_vyvilla, "vybook": sc_vybook, "vylibrary": sc_vylibrary, "vystudy": sc_vystudy, "vytrain": sc_vytrain, "vyvault": sc_vyvault}

# ------------------------------------------------------------------ Racetrack Playa scenes
_DV_ROCKS = [(0.22, 0.70, 1.0, 0.9), (0.55, 0.78, 1.3, -0.4), (0.78, 0.66, 0.8, 1.6), (0.40, 0.90, 1.6, 0.3), (0.88, 0.84, 1.2, -1.2)]


def _dvrock(ctx, x, y, s, seed=0):
    rnd = np.random.default_rng(seed)
    pts = []
    for k in range(9):
        a = k * TAU / 9
        r = 1 + rnd.normal(0, 0.12)
        pts.append((x + math.cos(a) * 46 * s * r, y + math.sin(a) * 26 * s * r - 14 * s))
    ellipse(ctx, x + 6 * s, y + 6 * s, 52 * s, 16 * s)
    fill(ctx, (0.2, 0.15, 0.1, 0.35))
    poly(ctx, pts)
    fill(ctx, lin(x - 40 * s, y - 40 * s, x + 40 * s, y + 20 * s, [(0, hexc("6a5a4e")), (1, hexc("2e2620"))]))
    poly(ctx, pts[5:8] + [(x, y - 16 * s)])
    fill(ctx, (1, 1, 1, 0.12))


def _trail(ctx, x, y, s, ang, L, curve, alpha=0.55):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(1, 0.45)
    ctx.move_to(0, 0)
    ex, ey = -math.cos(ang) * L, -math.sin(ang) * L
    cx, cy = ex * 0.5 + curve * math.sin(ang) * L, ey * 0.5 - curve * math.cos(ang) * L
    ctx.curve_to(cx * 0.6, cy * 0.6, cx, cy, ex, ey)
    ctx.set_line_width(34 * s)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_source_rgba(0.45, 0.38, 0.3, alpha)
    ctx.stroke_preserve()
    ctx.set_line_width(14 * s)
    ctx.set_source_rgba(0.32, 0.26, 0.2, alpha)
    ctx.stroke()
    ctx.restore()


def sc_dvplaya(ctx, t, o):
    night = o.get("night")
    storm = o.get("storm")
    hor = 0.45
    if o.get("aerial"):
        ctx.rectangle(0, 0, W, H)
        fill(ctx, lin(0, 0, 0, H, [(0, hexc("d8c8a8")), (1, hexc("c4b090"))]))
        rnd = np.random.default_rng(2)
        for k in range(160):
            x, y = rnd.random() * W, rnd.random() * H
            ctx.move_to(x, y)
            for j in range(5):
                a = j * TAU / 5 + rnd.random() * 0.4
                ctx.line_to(x + math.cos(a) * 70, y + math.sin(a) * 70)
            ctx.close_path()
            ctx.set_line_width(2)
            ctx.set_source_rgba(0.55, 0.45, 0.35, 0.35)
            ctx.stroke()
        for k, (x, y, s, ang) in enumerate(((0.3, 0.3, 1.2, 0.6), (0.7, 0.45, 1.0, 2.2), (0.45, 0.7, 1.4, 4.0), (0.8, 0.82, 0.9, 0.2), (0.18, 0.62, 1.0, 1.4))):
            px, py = W * x, H * y
            ctx.save()
            ctx.translate(px, py)
            ctx.move_to(0, 0)
            L = 500 * s
            ctx.curve_to(-math.cos(ang) * L * 0.3 + 120, -math.sin(ang) * L * 0.3, -math.cos(ang) * L * 0.7 - 100, -math.sin(ang) * L * 0.7 + 60, -math.cos(ang) * L, -math.sin(ang) * L)
            ctx.set_line_width(30 * s)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.set_source_rgba(0.42, 0.35, 0.27, 0.6)
            ctx.stroke()
            ctx.restore()
            ctx.arc(px, py, 30 * s, 0, TAU)
            fill(ctx, hexc("3e342c"))
        return
    if night:
        sky(ctx, hexc("05070f"), hexc("2a2a48"), H * hor)
        rnd = np.random.default_rng(6)
        for k in range(140):
            ctx.arc(rnd.random() * W, rnd.random() * H * hor, 1 + rnd.random() * 2, 0, TAU)
            ctx.set_source_rgba(1, 1, 1, 0.3 + 0.6 * abs(math.sin(t * 0.8 + k)))
            ctx.fill()
    elif storm:
        sky(ctx, hexc("2a2e38"), hexc("6a6e78"), H * hor)
        clouds(ctx, t, 220, 8, (0.18, 0.2, 0.24, 0.95), 12, 1.2, 111.0)
    elif o.get("ice"):
        sky(ctx, hexc("1e3a66"), hexc("f4c8a0"), H * hor)
        glow(ctx, W * 0.75, H * hor, 300, hexc("ffe0b0"), 0.6)
    else:
        sky(ctx, hexc("1a4a88"), hexc("a8c8e0"), H * hor)
        glow(ctx, W * 0.85, H * 0.08, 260, hexc("fff8e0"), 0.6)
    # mountains ringing the playa
    for k, (y0, amp, col) in enumerate(((hor, 0.12, "7a5a5a"), (hor + 0.01, 0.07, "9a7060"))):
        rnd = np.random.default_rng(40 + k)
        pts = [(-40, H * (hor + 0.02))]
        for i in range(14):
            pts.append((i * W / 13, H * (y0 - amp * (0.3 + rnd.random() * 0.7))))
        pts.append((W + 40, H * (hor + 0.02)))
        poly(ctx, pts)
        c = hexc(col)
        if night:
            c = mix(c, hexc("0a0a18"), 0.7)
        fill(ctx, c)
    # playa surface with perspective cracks
    gtop = hexc("d8c8a8") if not night else hexc("3a3846")
    gbot = hexc("c0aa88") if not night else hexc("24222e")
    ctx.rectangle(-20, H * hor + 10, W + 40, H)
    fill(ctx, lin(0, H * hor, 0, H, [(0, gtop), (1, gbot)]))
    rnd = np.random.default_rng(3)
    for k in range(220):
        y = H * hor + (rnd.random() ** 1.6) * H * (1 - hor)
        sc_ = 0.15 + (y - H * hor) / (H * (1 - hor))
        x = rnd.random() * W
        ctx.save()
        ctx.translate(x, y)
        ctx.scale(sc_, sc_ * 0.4)
        ctx.move_to(0, 0)
        for j in range(5):
            a = j * TAU / 5 + rnd.random() * 0.5
            ctx.line_to(math.cos(a) * 90, math.sin(a) * 90)
        ctx.close_path()
        ctx.restore()
        ctx.set_line_width(1.2 + sc_ * 2)
        ctx.set_source_rgba(0.45, 0.36, 0.26, 0.35 if not night else 0.2)
        ctx.stroke()
    if o.get("pond") or o.get("ice"):
        ctx.rectangle(-20, H * (hor + 0.03), W + 40, H)
        if o.get("ice"):
            fill(ctx, lin(0, H * hor, 0, H, [(0, (0.95, 0.85, 0.8, 0.55)), (1, (0.85, 0.9, 0.98, 0.5))]))
        else:
            fill(ctx, lin(0, H * hor, 0, H, [(0, (0.55, 0.7, 0.88, 0.7)), (1, (0.2, 0.38, 0.62, 0.75))]))
        for k in range(14):
            y = H * (hor + 0.05 + k * 0.035)
            ctx.rectangle(0, y + math.sin(t + k) * 2, W, 2)
            fill(ctx, (1, 1, 1, 0.12))
        if o.get("cracked"):
            rnd = np.random.default_rng(13)
            for k in range(30):
                y = H * hor + (rnd.random() ** 1.3) * H * (1 - hor)
                x = rnd.random() * W
                L = 120 + rnd.random() * 300
                ctx.move_to(x, y)
                ctx.line_to(x + L, y + rnd.normal(0, 20))
                ctx.set_line_width(3)
                ctx.set_source_rgba(0.3, 0.35, 0.45, 0.7)
                ctx.stroke()
    if o.get("rocks") or o.get("moving") or o.get("ice") or o.get("stakes"):
        drift = (t * 6) if o.get("moving") else 0
        for k, (x, y, s, ang) in enumerate(_DV_ROCKS):
            px, py = W * x, H * y
            sc_ = s * (0.5 + (y - hor) / (1 - hor) * 0.8)
            if o.get("stakes"):
                sx, sy = px, py
                ctx.rectangle(sx - 5 * sc_ - (60 * sc_ if o.get("moved") and k % 2 == 0 else 0), sy - 110 * sc_, 10 * sc_, 110 * sc_)
                fill(ctx, hexc("8a6a3a"))
                poly(ctx, [(sx + 5 * sc_ - (60 * sc_ if o.get("moved") and k % 2 == 0 else 0), sy - 110 * sc_), (sx + 50 * sc_ - (60 * sc_ if o.get("moved") and k % 2 == 0 else 0), sy - 95 * sc_), (sx + 5 * sc_ - (60 * sc_ if o.get("moved") and k % 2 == 0 else 0), sy - 80 * sc_)])
                fill(ctx, hexc("ff7a2a"))
                if o.get("moved") and k % 2 == 0:
                    px += 160 * sc_
            if not o.get("stakes") or o.get("moved"):
                _trail(ctx, px + drift * math.cos(ang), py + drift * 0.45 * math.sin(ang), sc_, ang, 420 * sc_ + drift, 0.25 * (1 if k % 2 else -1), 0.55 if not o.get("pond") else 0.25)
            _dvrock(ctx, px + drift * math.cos(ang), py + drift * 0.45 * math.sin(ang), sc_, k)
    if o.get("camp"):
        x, y = W * 0.25, H * 0.8
        poly(ctx, [(x - 170, y), (x, y - 190), (x + 170, y)])
        fill(ctx, lin(x - 170, 0, x + 170, 0, [(0, hexc("6a7a4a")), (1, hexc("3a4a2a"))]))
        poly(ctx, [(x - 35, y), (x, y - 100), (x + 35, y)])
        fill(ctx, hexc("1a1a12"))
        if night:
            fx_ = x + 260
            fl = 0.85 + 0.15 * math.sin(t * 11)
            glow(ctx, fx_, y - 20, 280 * fl, hexc("ffb050"), 0.55)
            poly(ctx, [(fx_ - 40, y), (fx_, y - 90 * fl), (fx_ + 40, y)])
            fill(ctx, (1, 0.7, 0.25, 0.95))
    if o.get("camera"):
        cx = W * 0.72
        ctx.set_line_width(8)
        ctx.set_source_rgba(0.1, 0.1, 0.12, 1)
        for dx in (-60, 0, 60):
            ctx.move_to(cx, H * 0.72)
            ctx.line_to(cx + dx, H * 0.88)
        ctx.stroke()
        rrect(ctx, cx - 60, H * 0.69, 120, 70, 10)
        fill(ctx, hexc("1d1f24"))
        ctx.arc(cx - 70, H * 0.705, 26, 0, TAU)
        fill(ctx, hexc("3a3f48"))
        if (t % 2.0) < 0.15:
            glow(ctx, cx - 70, H * 0.705, 80, hexc("ffffff"), 0.7)
    if storm:
        ctx.set_line_width(3)
        for k in range(90):
            x = (k * 137 + t * 400) % (W + 200) - 100
            y = (k * 251 + t * 1500) % H
            ctx.move_to(x, y)
            ctx.line_to(x - 10, y + 50)
            ctx.set_source_rgba(0.8, 0.85, 0.95, 0.3)
            ctx.stroke()
    if night:
        ctx.rectangle(0, 0, W, H)
        fill(ctx, (0.02, 0.02, 0.08, 0.15))


def sc_dvrock(ctx, t, o):
    """Ground level: one rock and the long trail it has carved."""
    sky(ctx, hexc("1a4a88"), hexc("b8d0e0"), H * 0.3)
    poly(ctx, [(-40, H * 0.31), (W * 0.2, H * 0.24), (W * 0.45, H * 0.28), (W * 0.7, H * 0.22), (W + 40, H * 0.3), (W + 40, H * 0.32), (-40, H * 0.32)])
    fill(ctx, hexc("8a6a5e"))
    ctx.rectangle(-20, H * 0.31, W + 40, H)
    fill(ctx, lin(0, H * 0.3, 0, H, [(0, hexc("d4c4a4")), (1, hexc("b8a282"))]))
    rnd = np.random.default_rng(21)
    for k in range(90):
        y = H * 0.32 + (rnd.random() ** 1.4) * H * 0.7
        sc_ = 0.2 + (y - H * 0.32) / (H * 0.7) * 1.8
        x = rnd.random() * W
        ctx.save()
        ctx.translate(x, y)
        ctx.scale(sc_, sc_ * 0.45)
        ctx.move_to(0, 0)
        for j in range(5):
            a = j * TAU / 5 + rnd.random() * 0.5
            ctx.line_to(math.cos(a) * 80, math.sin(a) * 80)
        ctx.close_path()
        ctx.restore()
        ctx.set_line_width(1 + sc_ * 2)
        ctx.set_source_rgba(0.45, 0.36, 0.26, 0.4)
        ctx.stroke()
    if o.get("empty"):
        return
    far = o.get("far")
    rx, ry, rs = (W * 0.62, H * 0.5, 1.2) if far else (W * 0.55, H * 0.68, 3.2 if o.get("big") else 2.6)
    if o.get("ice"):
        off = (t * 10) % 60 if o.get("push") else 0
        poly(ctx, [(-40, H * 0.55 + off * 0.2), (rx - 120 + off, H * 0.6), (rx - 60 + off, H * 0.82), (-40, H * 0.9)])
        fill(ctx, (0.88, 0.94, 1, 0.55))
        ctx.set_line_width(4)
        ctx.set_source_rgba(1, 1, 1, 0.8)
        ctx.move_to(rx - 120 + off, H * 0.6)
        ctx.line_to(rx - 60 + off, H * 0.82)
        ctx.stroke()
        rx += off
    # trail running back towards the horizon
    ctx.move_to(rx - 20 * rs, ry)
    ctx.curve_to(rx - 100, ry - H * 0.08, rx - 240, ry - H * 0.18, W * 0.32, H * 0.33)
    ctx.line_to(W * 0.33, H * 0.33)
    ctx.curve_to(rx - 220, ry - H * 0.18, rx - 60, ry - H * 0.08, rx + 20 * rs, ry)
    ctx.close_path()
    fill(ctx, lin(0, H * 0.33, 0, ry, [(0, (0.45, 0.37, 0.28, 0.3)), (1, (0.38, 0.3, 0.22, 0.75))]))
    for side in (-1, 1):
        ctx.move_to(rx + side * 26 * rs, ry)
        ctx.curve_to(rx - 100 + side * 20, ry - H * 0.08, rx - 230 + side * 8, ry - H * 0.18, W * 0.325 + side * 6, H * 0.33)
        ctx.set_line_width(3 + rs)
        ctx.set_source_rgba(0.62, 0.52, 0.4, 0.8)
        ctx.stroke()
    _dvrock(ctx, rx, ry, rs, 7)
    if o.get("stake") or far:
        sx, sy = (W * 0.25, H * 0.88) if far else (W * 0.3, H * 0.7)
        s_ = 2.2 if far else 1.6
        ctx.rectangle(sx - 7 * s_, sy - 150 * s_, 14 * s_, 150 * s_)
        fill(ctx, lin(sx - 7 * s_, 0, sx + 7 * s_, 0, [(0, hexc("a8844a")), (1, hexc("6a5028"))]))
        poly(ctx, [(sx + 7 * s_, sy - 150 * s_), (sx + 70 * s_, sy - 128 * s_), (sx + 7 * s_, sy - 106 * s_)])
        fill(ctx, hexc("ff7a2a"))
        if not far:
            ctx.select_font_face("Caveat")
            ctx.set_font_size(90)
            ctx.move_to(rx - 40, ry - 40)
            ctx.set_source_rgba(1, 1, 1, 0.9)
            ctx.show_text("17")
    if o.get("gps"):
        rrect(ctx, rx - 40, ry - 120, 80, 50, 8)
        fill(ctx, hexc("1a1c20"))
        ctx.rectangle(rx + 20, ry - 200, 6, 80)
        fill(ctx, hexc("2a2a2a"))
        if (t % 1.2) < 0.25:
            glow(ctx, rx + 23, ry - 205, 40, hexc("4aff6a"), 0.9)
    if o.get("hand"):
        ctx.save()
        ctx.translate(rx + 220, ry - 160)
        ctx.rotate(-0.4)
        rrect(ctx, 0, -50, 340, 100, 40)
        fill(ctx, hexc("b89a6a"))
        rrect(ctx, -90, -55, 130, 110, 50)
        fill(ctx, hexc("e8b894"))
        for k in range(4):
            rrect(ctx, -170, -50 + k * 27, 100, 24, 12)
            fill(ctx, hexc("e0b08c"))
        ctx.restore()


def sc_dvoffice(ctx, t, o):
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, 0, H, [(0, hexc("3a3a44")), (1, hexc("1a1a20"))]))
    rrect(ctx, W * 0.05, H * 0.07, W * 0.9, H * 0.32, 8)
    fill(ctx, hexc("7a5a3a"))
    # pinned photos of rocks with trails + a map
    rnd = np.random.default_rng(4)
    for k in range(6):
        x, y = W * (0.08 + (k % 3) * 0.2), H * (0.1 + (k // 3) * 0.14)
        ctx.save()
        ctx.translate(x, y)
        ctx.rotate(rnd.normal(0, 0.06))
        ctx.rectangle(0, 0, 180, 130)
        fill(ctx, hexc("f4f0e8"))
        ctx.rectangle(10, 10, 160, 100)
        fill(ctx, hexc("d4c4a4"))
        ctx.move_to(130, 70)
        ctx.curve_to(100, 50, 60, 80, 20, 40)
        ctx.set_line_width(8)
        ctx.set_source_rgba(0.4, 0.32, 0.24, 0.7)
        ctx.stroke()
        ctx.arc(135, 72, 12, 0, TAU)
        fill(ctx, hexc("3e342c"))
        ctx.restore()
        ctx.arc(x + 90, y + 4, 7, 0, TAU)
        fill(ctx, hexc("c8382a"))
    mx, my = W * 0.68, H * 0.1
    ctx.rectangle(mx, my, 260, 300)
    fill(ctx, hexc("e8dcc0"))
    ctx.set_line_width(3)
    ctx.set_source_rgba(0.4, 0.3, 0.2, 0.7)
    for k in range(6):
        ctx.move_to(mx + 20, my + 40 + k * 45)
        ctx.curve_to(mx + 90, my + 20 + k * 45, mx + 160, my + 70 + k * 45, mx + 240, my + 40 + k * 45)
    ctx.stroke()
    ellipse(ctx, mx + 130, my + 160, 70, 40)
    fill(ctx, (0.85, 0.75, 0.55, 0.9))
    # desk with laptop showing GPS tracks
    ty = H * 0.68
    ctx.rectangle(-20, ty, W + 40, 40)
    fill(ctx, hexc("5a3a22"))
    ctx.rectangle(-20, ty + 40, W + 40, H)
    fill(ctx, hexc("2a1c12"))
    lx = W * 0.58
    poly(ctx, [(lx - 220, ty), (lx + 220, ty), (lx + 250, ty + 30), (lx - 250, ty + 30)])
    fill(ctx, hexc("8a8e96"))
    rrect(ctx, lx - 200, ty - 280, 400, 270, 12)
    fill(ctx, hexc("2a2e34"))
    rrect(ctx, lx - 185, ty - 265, 370, 240, 6)
    fill(ctx, hexc("0e1a24"))
    for k in range(4):
        n = int((t * 4) % 40) + 10
        pts = [(lx - 150 + j * 6, ty - 220 + k * 50 + math.sin(j * 0.3 + k) * 12) for j in range(n)]
        ctx.move_to(*pts[0])
        for p in pts[1:]:
            ctx.line_to(*p)
        ctx.set_line_width(3)
        ctx.set_source_rgba(0.3, 1, 0.5, 0.9)
        ctx.stroke()
        ctx.arc(*pts[-1], 6, 0, TAU)
        fill(ctx, hexc("ff4a3a"))
    # lamp
    glow(ctx, W * 0.2, ty - 60, 360, hexc("ffd88a"), 0.4)
    poly(ctx, [(W * 0.15, ty - 240), (W * 0.27, ty - 240), (W * 0.24, ty - 190), (W * 0.18, ty - 190)])
    fill(ctx, hexc("2a4a3a"))
    ctx.set_line_width(10)
    ctx.set_source_rgba(0.2, 0.3, 0.25, 1)
    ctx.move_to(W * 0.21, ty)
    ctx.line_to(W * 0.21, ty - 200)
    ctx.stroke()


SCENES_DV = {"dvplaya": sc_dvplaya, "dvrock": sc_dvrock, "dvoffice": sc_dvoffice}

# ------------------------------------------------------------------ Wow! signal scenes
def _stars(ctx, t, n=160, ymax=1.0, seed=7):
    rnd = np.random.default_rng(seed)
    for k in range(n):
        ctx.arc(rnd.random() * W, rnd.random() * H * ymax, 0.8 + rnd.random() * 2.2, 0, TAU)
        ctx.set_source_rgba(1, 1, 1, 0.3 + 0.6 * abs(math.sin(t * 0.7 + k)))
        ctx.fill()


def _milkyway(ctx, t):
    ctx.save()
    ctx.translate(W * 0.5, H * 0.35)
    ctx.rotate(-0.6)
    for k in range(6):
        ellipse(ctx, 0, 0, W * (1.1 - k * 0.12), 120 - k * 14)
        ctx.set_source_rgba(0.75, 0.7, 0.95, 0.05)
        ctx.fill()
    rnd = np.random.default_rng(9)
    for k in range(260):
        ctx.arc(rnd.normal(0, W * 0.4), rnd.normal(0, 60), 0.6 + rnd.random() * 1.2, 0, TAU)
        ctx.set_source_rgba(1, 1, 1, 0.5 * rnd.random())
        ctx.fill()
    ctx.restore()


def sc_weear(ctx, t, o):
    night = o.get("night")
    if night:
        sky(ctx, hexc("03050e"), hexc("1c2440"), H * 0.5)
        _stars(ctx, t, 140, 0.5)
    else:
        sky(ctx, hexc("2a5a90"), hexc("c0d4e4"), H * 0.5)
    # farmland
    ctx.rectangle(-20, H * 0.5, W + 40, H)
    fill(ctx, lin(0, H * 0.5, 0, H, [(0, hexc("2a3a22") if night else hexc("5a7a3a")), (1, hexc("141c10") if night else hexc("3a5224"))]))
    for k in range(6):
        ctx.move_to(0, H * (0.52 + k * 0.03))
        ctx.line_to(W, H * (0.52 + k * 0.03))
        ctx.set_line_width(2)
        ctx.set_source_rgba(0, 0, 0, 0.12)
        ctx.stroke()
    # ground plane in perspective (aluminium)
    poly(ctx, [(W * 0.2, H * 0.6), (W * 0.8, H * 0.6), (W * 1.05, H * 0.9), (W * -0.05, H * 0.9)])
    fill(ctx, lin(0, H * 0.6, 0, H * 0.9, [(0, hexc("5a6270") if night else hexc("b8c0c8")), (1, hexc("2a3038") if night else hexc("8a929a"))]))
    for k in range(9):
        y = H * (0.6 + 0.3 * (k / 8) ** 1.3)
        ctx.move_to(W * 0.2 - (y - H * 0.6) * 0.83, y)
        ctx.line_to(W * 0.8 + (y - H * 0.6) * 0.83, y)
        ctx.set_line_width(2)
        ctx.set_source_rgba(1, 1, 1, 0.12)
        ctx.stroke()
    # flat reflector at the back (tall wall)
    poly(ctx, [(W * 0.22, H * 0.6), (W * 0.78, H * 0.6), (W * 0.76, H * 0.46), (W * 0.24, H * 0.46)])
    fill(ctx, lin(0, H * 0.46, 0, H * 0.6, [(0, hexc("7a8490") if night else hexc("d8dee4")), (1, hexc("4a525c") if night else hexc("a8b0b8"))]))
    ctx.set_line_width(2)
    for k in range(14):
        x = W * (0.24 + k * 0.04)
        ctx.move_to(x, H * 0.46)
        ctx.line_to(x, H * 0.6)
        ctx.set_source_rgba(0, 0, 0, 0.2)
        ctx.stroke()
    # curved paraboloid wall at the front
    ctx.move_to(W * -0.05, H * 0.9)
    ctx.curve_to(W * 0.2, H * 0.7, W * 0.8, H * 0.7, W * 1.05, H * 0.9)
    ctx.line_to(W * 1.05, H * 1.02)
    ctx.line_to(W * -0.05, H * 1.02)
    ctx.close_path()
    fill(ctx, lin(0, H * 0.75, 0, H, [(0, hexc("8a94a0") if night else hexc("e0e6ea")), (1, hexc("3a4048") if night else hexc("9aa2aa"))]))
    # feed horns building in the middle
    rrect(ctx, W * 0.44, H * 0.66, W * 0.12, H * 0.05, 6)
    fill(ctx, hexc("8a3a2a"))
    if night:
        ctx.rectangle(W * 0.46, H * 0.675, 30, 20)
        fill(ctx, hexc("ffcf7a"))
    if o.get("beam"):
        poly(ctx, [(W * 0.5, H * 0.66), (W * 0.3, 0), (W * 0.7, 0)])
        ctx.set_source_rgba(0.5, 0.8, 1, 0.08 + 0.04 * math.sin(t * 2))
        ctx.fill()
        for k in range(4):
            r = ((t * 120 + k * 150) % 600)
            ctx.arc(W * 0.5, H * 0.66, r + 50, math.pi * 1.35, math.pi * 1.65)
            ctx.set_line_width(4)
            ctx.set_source_rgba(0.6, 0.9, 1, 0.5 * (1 - r / 600))
            ctx.stroke()


def sc_wecomputer(ctx, t, o):
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, 0, H, [(0, hexc("c8c0a8")), (1, hexc("8a826e"))]))
    ctx.rectangle(0, H * 0.78, W, H * 0.22)
    fill(ctx, hexc("4a4a3e"))
    # mainframe cabinets with tape reels
    for k in range(3):
        x = W * (0.04 + k * 0.2)
        rrect(ctx, x, H * 0.2, W * 0.18, H * 0.58, 6)
        fill(ctx, lin(x, 0, x + W * 0.18, 0, [(0, hexc("5a7a8a")), (1, hexc("3a5664"))]))
        for j in range(2):
            cx, cy = x + W * 0.09, H * (0.32 + j * 0.15)
            ctx.arc(cx, cy, 70, 0, TAU)
            fill(ctx, hexc("1a1c20"))
            ctx.save()
            ctx.translate(cx, cy)
            ctx.rotate(t * (1.5 if (j + k) % 2 else -1.2))
            for s in range(3):
                ctx.rotate(TAU / 3)
                rrect(ctx, 14, -10, 50, 20, 6)
                fill(ctx, hexc("4a4e56"))
            ctx.restore()
            ctx.arc(cx, cy, 14, 0, TAU)
            fill(ctx, hexc("c8c8c8"))
        for r in range(3):
            for c in range(6):
                lit = (int(t * 5) + r * 7 + c * 3 + k) % 4 == 0
                ctx.arc(x + 30 + c * 28, H * 0.66 + r * 28, 8, 0, TAU)
                fill(ctx, hexc("ff5a3a") if lit else hexc("5a2a20"))
    # line printer with fanfold paper
    px = W * 0.66
    rrect(ctx, px, H * 0.5, W * 0.3, H * 0.22, 10)
    fill(ctx, hexc("d8d4c4"))
    ctx.rectangle(px + 20, H * 0.52, W * 0.3 - 40, 20)
    fill(ctx, hexc("2a2a2a"))
    off = (t * 40) % 60
    for k in range(6):
        y0 = H * 0.5 - k * 60 - off
        poly(ctx, [(px + 30, y0), (px + W * 0.3 - 30, y0), (px + W * 0.3 - 30 - (k % 2) * 20, y0 - 60), (px + 30 + (k % 2) * 20, y0 - 60)])
        fill(ctx, hexc("f2f0e6"))
        ctx.rectangle(px + 30, y0 - 30, W * 0.3 - 60, 14)
        fill(ctx, (0.6, 0.85, 0.6, 0.35))
    # stack of printouts on the floor
    for k in range(8):
        rrect(ctx, px + 10, H * 0.86 - k * 10, W * 0.3, 12, 3)
        fill(ctx, hexc("f2f0e6") if k % 2 else hexc("dcd8c8"))
    ctx.rectangle(0, 0, W, H * 0.06)
    fill(ctx, (1, 1, 0.9, 0.3))


_WOW_COLS = None


def sc_weprintout(ctx, t, o):
    if o.get("kitchen"):
        ctx.rectangle(0, 0, W, H)
        fill(ctx, lin(0, 0, W, H, [(0, hexc("7a4e2a")), (1, hexc("4a2e18"))]))
        for k in range(10):
            ctx.rectangle(0, k * H / 10, W, 4)
            fill(ctx, (0, 0, 0, 0.12))
        glow(ctx, W * 0.9, H * 0.08, 500, hexc("ffd88a"), 0.35)
        ctx.arc(W * 0.9, H * 0.88, 80, 0, TAU)
        fill(ctx, hexc("e8e4da"))
        ctx.arc(W * 0.9, H * 0.88, 60, 0, TAU)
        fill(ctx, hexc("3a2214"))
    else:
        ctx.rectangle(0, 0, W, H)
        fill(ctx, hexc("2a2a30"))
    # fanfold paper with green bars
    px, pw = W * 0.08, W * 0.84
    ctx.rectangle(px, 0, pw, H)
    fill(ctx, hexc("f4f2e8"))
    for k in range(16):
        ctx.rectangle(px, k * 140, pw, 70)
        fill(ctx, (0.7, 0.88, 0.7, 0.35))
    for side in (px + 20, px + pw - 20):
        for k in range(40):
            ctx.arc(side, 20 + k * 50, 9, 0, TAU)
            fill(ctx, hexc("d8d4c8"))
    # columns of characters
    rnd = np.random.default_rng(1977)
    ctx.select_font_face("Courier", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(40)
    chars = "1111111112222234"
    for c in range(13):
        x = px + 70 + c * 68
        for r in range(36):
            y = 50 + r * 52
            ch = chars[rnd.integers(0, len(chars))] if rnd.random() < 0.55 else " "
            if c == 6 and 13 <= r <= 18:
                ch = "6EQUJ5"[r - 13]
            ctx.move_to(x, y)
            ctx.set_source_rgba(0.15, 0.15, 0.18, 0.85)
            ctx.show_text(ch)
    if o.get("wow"):
        cx, cy = px + 70 + 6 * 68 + 12, 50 + 15.5 * 52 - 12
        ctx.new_path()
        ctx.save()
        ctx.translate(cx, cy)
        ctx.scale(1, 3.1)
        ctx.arc(0, 0, 52, 0, TAU)
        ctx.restore()
        ctx.set_line_width(7)
        ctx.set_source_rgba(0.85, 0.1, 0.1, 0.9)
        ctx.stroke()
        ctx.select_font_face("Caveat")
        ctx.set_font_size(130)
        ctx.move_to(cx - 330, cy + 10)
        ctx.show_text("Wow!")
    if o.get("people"):
        for k, (x, y) in enumerate(((0.05, 0.95), (0.95, 0.9))):
            ellipse(ctx, W * x, H * y, 220, 160)
            fill(ctx, (0.1, 0.08, 0.08, 0.85))
    if not o.get("kitchen"):
        ctx.rectangle(0, 0, W, H)
        fill(ctx, rad(W * 0.5, H * 0.5, 300, 1100, [(0, (0, 0, 0, 0)), (1, (0, 0, 0, 0.5))]))


def sc_wesky(ctx, t, o):
    sky(ctx, hexc("02030a"), hexc("141a34"), H)
    _milkyway(ctx, t)
    _stars(ctx, t, 220, 0.85, 11)
    sx, sy = W * 0.62, H * 0.22
    if o.get("sagittarius"):
        pts = [(0.5, 0.18), (0.58, 0.14), (0.66, 0.2), (0.62, 0.3), (0.52, 0.3), (0.46, 0.24), (0.7, 0.28), (0.74, 0.36)]
        ctx.set_line_width(2)
        ctx.set_source_rgba(0.6, 0.8, 1, 0.5)
        for a, b in ((0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 0), (2, 6), (6, 7)):
            ctx.move_to(W * pts[a][0], H * pts[a][1])
            ctx.line_to(W * pts[b][0], H * pts[b][1])
        ctx.stroke()
        for p in pts:
            ctx.arc(W * p[0], H * p[1], 7, 0, TAU)
            fill(ctx, (0.9, 0.95, 1, 1))
        ctx.select_font_face("Poppins")
        ctx.set_font_size(36)
        ctx.move_to(W * 0.5, H * 0.42)
        ctx.set_source_rgba(0.7, 0.85, 1, 0.7)
        ctx.show_text("SAGITARIO")
    if o.get("signal"):
        glow(ctx, sx, sy, 160 + 30 * math.sin(t * 3), hexc("9fd8ff"), 0.6)
        ctx.arc(sx, sy, 10, 0, TAU)
        fill(ctx, (1, 1, 1, 1))
        for k in range(6):
            r = ((t * 260 + k * 180) % 1300)
            ctx.arc(sx, sy, r, 0.3, math.pi - 0.3)
            ctx.set_line_width(5)
            ctx.set_source_rgba(0.6, 0.9, 1, 0.6 * (1 - r / 1300))
            ctx.stroke()
    if o.get("comet"):
        cx, cy = W * 0.3, H * 0.3
        ctx.move_to(cx, cy)
        ctx.line_to(cx + 420, cy - 260)
        ctx.set_line_width(60)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_source(lin(cx, cy, cx + 420, cy - 260, [(0, (0.8, 0.95, 1, 0.6)), (1, (0.8, 0.95, 1, 0))]))
        ctx.stroke()
        glow(ctx, cx, cy, 90, hexc("dff4ff"), 0.9)
    if o.get("debris"):
        rnd = np.random.default_rng(5)
        for k in range(12):
            x = (rnd.random() * W + t * 30 * (1 + k % 3)) % W
            y = H * (0.1 + rnd.random() * 0.5)
            ctx.save()
            ctx.translate(x, y)
            ctx.rotate(t + k)
            ctx.rectangle(-14, -6, 28, 12)
            fill(ctx, hexc("b8bcc4"))
            ctx.rectangle(-40, -3, 22, 6)
            fill(ctx, hexc("3a5aa0"))
            ctx.restore()
    # horizon with a small dish
    ctx.move_to(-40, H)
    ctx.curve_to(W * 0.3, H * 0.8, W * 0.7, H * 0.8, W + 40, H)
    fill(ctx, hexc("06080c"))
    dx, dy = W * 0.5, H * 0.83
    ctx.save()
    ctx.translate(dx, dy)
    ctx.rotate(-0.3)
    ctx.arc(0, 0, 70, math.pi, 0)
    fill(ctx, hexc("2a2e36"))
    ctx.restore()
    if o.get("send"):
        for k in range(6):
            r = ((t * 260 + k * 180) % 1300)
            ctx.arc(dx, dy - 40, r, math.pi + 0.5, TAU - 0.5)
            ctx.set_line_width(5)
            ctx.set_source_rgba(1, 0.8, 0.4, 0.6 * (1 - r / 1300))
            ctx.stroke()


def _bigdish(ctx, x, y, s, t, tilt=-0.5):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    ctx.set_line_width(14)
    ctx.set_source_rgba(0.75, 0.78, 0.82, 1)
    for dx in (-120, 120):
        ctx.move_to(dx, 300)
        ctx.line_to(0, 40)
    ctx.stroke()
    ctx.rectangle(-30, 0, 60, 300)
    fill(ctx, hexc("b8bcc4"))
    ctx.rotate(tilt + 0.03 * math.sin(t * 0.3))
    ctx.save()
    ctx.translate(0, -60)
    ctx.scale(1, 0.55)
    ctx.arc(0, 0, 260, 0, math.pi)
    ctx.restore()
    fill(ctx, lin(-260, 0, 260, 0, [(0, hexc("eef0f2")), (1, hexc("9aa0aa"))]))
    ctx.set_line_width(6)
    ctx.set_source_rgba(0.6, 0.62, 0.66, 1)
    ctx.move_to(-200, -60)
    ctx.line_to(0, -280)
    ctx.line_to(200, -60)
    ctx.stroke()
    ctx.arc(0, -280, 16, 0, TAU)
    fill(ctx, hexc("5a5e66"))
    ctx.restore()


def sc_wedish(ctx, t, o):
    night = o.get("night")
    sky(ctx, hexc("03050e") if night else hexc("2a5a90"), hexc("2a3456") if night else hexc("c8d8e4"), H * 0.62)
    if night:
        _milkyway(ctx, t)
        _stars(ctx, t, 140, 0.6, 21)
    ctx.rectangle(-20, H * 0.62, W + 40, H)
    fill(ctx, lin(0, H * 0.62, 0, H, [(0, hexc("3a3426") if night else hexc("c8a878")), (1, hexc("1a160e") if night else hexc("8a6a48"))]))
    if o.get("array"):
        for k, (x, y, s) in enumerate(((0.2, 0.62, 0.35), (0.45, 0.6, 0.3), (0.72, 0.63, 0.38), (0.9, 0.6, 0.28))):
            _bigdish(ctx, W * x, H * y, s, t + k, -0.6 + k * 0.05)
    _bigdish(ctx, W * 0.5, H * 0.66, 1.0, t, -0.5)
    if o.get("send"):
        for k in range(6):
            r = ((t * 300 + k * 160) % 1200)
            ctx.arc(W * 0.45, H * 0.45, r, math.pi + 0.6, TAU - 0.2)
            ctx.set_line_width(6)
            ctx.set_source_rgba(1, 0.8, 0.4, 0.6 * (1 - r / 1200))
            ctx.stroke()


def sc_wenews(ctx, t, o):
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, W, H, [(0, hexc("5a3a22")), (1, hexc("2e1c10"))]))
    ctx.save()
    ctx.translate(W * 0.5, H * 0.55)
    ctx.rotate(-0.05 + 0.01 * math.sin(t * 0.5))
    rrect(ctx, -440, -620, 880, 1240, 4)
    fill(ctx, hexc("efeadc"))
    ctx.select_font_face("Playfair Display", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(64)
    ctx.set_source_rgba(0.1, 0.1, 0.1, 1)
    ctx.move_to(-400, -540)
    ctx.show_text("THE DAILY STAR")
    ctx.rectangle(-410, -515, 820, 6)
    fill(ctx, (0.1, 0.1, 0.1, 1))
    ctx.set_font_size(78)
    ctx.move_to(-400, -420)
    ctx.set_source_rgba(0.1, 0.1, 0.1, 1)
    ctx.show_text("¿UN MENSAJE")
    ctx.move_to(-400, -330)
    ctx.show_text("DEL ESPACIO?")
    # photo of the printout
    ctx.rectangle(-400, -280, 420, 420)
    fill(ctx, hexc("d8d4c4"))
    ctx.select_font_face("Courier", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(36)
    for k, ch in enumerate("6EQUJ5"):
        ctx.move_to(-210, -220 + k * 58)
        ctx.set_source_rgba(0.2, 0.2, 0.2, 1)
        ctx.show_text(ch)
    ctx.new_path()
    ctx.save()
    ctx.translate(-198, -70)
    ctx.scale(1, 3)
    ctx.arc(0, 0, 40, 0, TAU)
    ctx.restore()
    ctx.set_line_width(5)
    ctx.set_source_rgba(0.6, 0.1, 0.1, 0.9)
    ctx.stroke()
    # body text lines
    for k in range(18):
        x0 = 50 if k < 9 else -400
        y0 = -270 + (k % 9) * 44 if k < 9 else 180 + (k - 9) * 44
        ctx.rectangle(x0, y0, 350 if k < 9 else 800, 14)
        fill(ctx, (0.3, 0.3, 0.3, 0.5))
    ctx.restore()
    glow(ctx, W * 0.85, H * 0.1, 400, hexc("ffe0a0"), 0.25)


SCENES_WW = {"weear": sc_weear, "wecomputer": sc_wecomputer, "weprintout": sc_weprintout, "wesky": sc_wesky, "wedish": sc_wedish, "wenews": sc_wenews}

# ------------------------------------------------------------------ Rapa Nui scenes
def _moai(ctx, x, y, h, t=0.0, rot=0.0, col=None, pukao=False, lying=False, face=1.0):
    """Moai standing on (x, y) [base], height h. Elongated head, heavy brow, long nose, thin lips, long ears."""
    col = col or (hexc("8a7a68"), hexc("4e4236"))
    ctx.save()
    ctx.translate(x, y)
    if lying:
        ctx.rotate(-math.pi / 2 + 0.05)
    ctx.rotate(rot)
    w = h * 0.36
    # torso + head silhouette
    ctx.move_to(-w * 0.55, 0)
    ctx.line_to(-w * 0.6, -h * 0.35)
    ctx.curve_to(-w * 0.62, -h * 0.55, -w * 0.5, -h * 0.62, -w * 0.5, -h * 0.72)
    ctx.line_to(-w * 0.52, -h * 0.98)
    ctx.curve_to(-w * 0.3, -h * 1.02, w * 0.3, -h * 1.02, w * 0.52, -h * 0.98)
    ctx.line_to(w * 0.5, -h * 0.72)
    ctx.curve_to(w * 0.5, -h * 0.62, w * 0.62, -h * 0.55, w * 0.6, -h * 0.35)
    ctx.line_to(w * 0.55, 0)
    ctx.close_path()
    fill(ctx, lin(-w * 0.6, 0, w * 0.6, 0, [(0, col[0]), (0.6, col[0]), (1, col[1])]))
    if face > 0:
        sh = (0.15, 0.1, 0.07, 0.55 * face)
        # brow ridge shadow
        ctx.rectangle(-w * 0.44, -h * 0.86, w * 0.88, h * 0.05)
        fill(ctx, sh)
        # long nose
        poly(ctx, [(-w * 0.05, -h * 0.84), (w * 0.05, -h * 0.84), (w * 0.14, -h * 0.68), (-w * 0.14, -h * 0.68)])
        fill(ctx, (*col[1][:3], 0.85 * face))
        # lips
        ctx.rectangle(-w * 0.2, -h * 0.64, w * 0.4, h * 0.018)
        fill(ctx, sh)
        ctx.rectangle(-w * 0.16, -h * 0.615, w * 0.32, h * 0.012)
        fill(ctx, sh)
        # chin
        ctx.rectangle(-w * 0.3, -h * 0.58, w * 0.6, h * 0.02)
        fill(ctx, (0.15, 0.1, 0.07, 0.25 * face))
        # long ears
        for s_ in (-1, 1):
            rrect(ctx, s_ * w * 0.52 - (w * 0.08 if s_ > 0 else 0), -h * 0.88, w * 0.08, h * 0.22, w * 0.03)
            fill(ctx, (*col[1][:3], 0.9))
        # arms carved on the torso
        ctx.set_line_width(max(2, h * 0.008))
        ctx.set_source_rgba(0.15, 0.1, 0.07, 0.4 * face)
        for s_ in (-1, 1):
            ctx.move_to(s_ * w * 0.5, -h * 0.5)
            ctx.curve_to(s_ * w * 0.48, -h * 0.3, s_ * w * 0.3, -h * 0.18, s_ * w * 0.05, -h * 0.16)
        ctx.stroke()
    if pukao:
        ellipse(ctx, 0, -h * 1.03, w * 0.42, h * 0.07)
        fill(ctx, hexc("9a4a32"))
        ctx.rectangle(-w * 0.4, -h * 1.1, w * 0.8, h * 0.07)
        fill(ctx, hexc("8a3e2a"))
    ctx.restore()


def _islander(ctx, x, y, s, t, k=0, pull=0.0):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    lean = -0.25 * pull + 0.05 * math.sin(t * 3 + k)
    ctx.rotate(lean)
    ellipse(ctx, 0, -170, 22, 26)
    fill(ctx, hexc("2a1e16"))
    rrect(ctx, -26, -145, 52, 90, 18)
    fill(ctx, hexc("2a1e16"))
    rrect(ctx, -26, -70, 52, 26, 8)
    fill(ctx, hexc("c8b088"))
    for dx in (-14, 8):
        ctx.rectangle(dx, -48, 12, 48)
        fill(ctx, hexc("2a1e16"))
    ctx.restore()


def _rn_land(ctx, t, o, hor=0.5):
    if o.get("sunset"):
        sky(ctx, hexc("3a2a5a"), hexc("ff9a5a"), H * hor)
        glow(ctx, W * 0.2, H * hor, 360, hexc("ffd08a"), 0.7)
    else:
        sky(ctx, hexc("1e5a96"), hexc("b8d8ea"), H * hor)
        clouds(ctx, t, 230, 5, (1, 1, 1, 0.6), 10, 1.0, 121.0)
    sea(ctx, t, H * hor, [hexc("2a6a9a"), hexc("1a4a72"), hexc("0e2e4a")], amp=8, bands=4, speed=0.6)
    # grassy slope in front of the sea
    ctx.move_to(-40, H * (hor + 0.06))
    ctx.curve_to(W * 0.3, H * (hor + 0.03), W * 0.7, H * (hor + 0.05), W + 40, H * (hor + 0.04))
    ctx.line_to(W + 40, H + 20)
    ctx.line_to(-40, H + 20)
    ctx.close_path()
    g = (hexc("7a8a4a"), hexc("4a5a2a")) if not o.get("sunset") else (hexc("7a6a3a"), hexc("3a3020"))
    fill(ctx, lin(0, H * hor, 0, H, [(0, g[0]), (1, g[1])]))
    rnd = np.random.default_rng(31)
    for k in range(120):
        x = rnd.random() * W
        y = H * (hor + 0.07) + rnd.random() ** 1.4 * H * (0.93 - hor)
        ctx.move_to(x, y)
        ctx.line_to(x + 4 + math.sin(t * 1.5 + k) * 4, y - 14 - rnd.random() * 10)
        ctx.set_line_width(2)
        ctx.set_source_rgba(0.85, 0.85, 0.5, 0.35)
        ctx.stroke()
    for k in range(8):
        ellipse(ctx, rnd.random() * W, H * (0.66 + rnd.random() * 0.3), 30 + rnd.random() * 40, 12)
        fill(ctx, hexc("3a3430"))


def sc_rnisland(ctx, t, o):
    far = o.get("far")
    if o.get("sunset"):
        sky(ctx, hexc("3a2a5a"), hexc("ff9a5a"), H * 0.55)
    else:
        sky(ctx, hexc("1e5a96"), hexc("c8e0ee"), H * 0.55)
        clouds(ctx, t, 230, 6, (1, 1, 1, 0.6), 10, 1.0, 122.0)
    hor = H * 0.55
    # the island: grassy hills and volcanic cones
    sc_ = 0.35 if far else 1.0
    cx = W * 0.55
    pts = [(cx - W * 0.6 * sc_, hor + 4), (cx - W * 0.45 * sc_, hor - 140 * sc_), (cx - W * 0.3 * sc_, hor - 80 * sc_), (cx - W * 0.1 * sc_, hor - 230 * sc_),
           (cx + W * 0.05 * sc_, hor - 120 * sc_), (cx + W * 0.25 * sc_, hor - 170 * sc_), (cx + W * 0.45 * sc_, hor - 60 * sc_), (cx + W * 0.6 * sc_, hor + 4)]
    ctx.move_to(*pts[0])
    for a, b in zip(pts[1::2], pts[2::2]):
        ctx.curve_to(a[0], a[1], a[0], a[1], b[0], b[1])
    ctx.line_to(*pts[-1])
    ctx.close_path()
    fill(ctx, lin(0, hor - 230 * sc_, 0, hor, [(0, hexc("8a9a5a")), (1, hexc("5a6a3a"))]))
    if not far:
        for k in range(7):
            x = cx - W * 0.3 + k * W * 0.08
            _moai(ctx, x, hor - 6, 60, t, face=0.6)
        ctx.rectangle(cx - W * 0.33, hor - 8, W * 0.55, 10)
        fill(ctx, hexc("4a4038"))
    sea(ctx, t, hor, [hexc("2a6a9a"), hexc("1a4a72"), hexc("0e2e4a")], amp=14, bands=7, speed=1.0)
    # surf on black rocks
    if not far:
        for k in range(10):
            x = W * (0.05 + k * 0.1)
            ellipse(ctx, x, hor + 14, 40, 10)
            fill(ctx, hexc("1a1a1a"))
            ellipse(ctx, x, hor + 6, 50 * (0.6 + 0.4 * abs(math.sin(t * 1.2 + k))), 8)
            fill(ctx, (1, 1, 1, 0.6))
    brig(ctx, W * (0.2 if far else 0.12), H * 0.7, 0.55 if far else 0.4, t, name=False, torn=False)
    if o.get("boat"):
        bx, by = W * 0.55, H * 0.78 + math.sin(t * 1.3) * 8
        ctx.move_to(bx - 120, by)
        ctx.curve_to(bx - 80, by + 40, bx + 80, by + 40, bx + 120, by)
        ctx.close_path()
        fill(ctx, hexc("5a3a1e"))
        for k in range(4):
            _islander(ctx, bx - 60 + k * 40, by, 0.35, t, k)
        ctx.set_line_width(5)
        ctx.set_source_rgba(0.35, 0.22, 0.1, 1)
        a = math.sin(t * 2) * 0.4
        ctx.move_to(bx - 100, by)
        ctx.line_to(bx - 170, by + 40 + 20 * a)
        ctx.stroke()


def sc_rnmoai(ctx, t, o):
    hor = 0.48
    _rn_land(ctx, t, o, hor)
    base = H * 0.82
    if o.get("close"):
        _moai(ctx, W * 0.5, H * 1.05, H * 0.85, t, pukao=True)
    elif o.get("walk") or o.get("replica"):
        rock = 0.12 * math.sin(t * 2.4) if o.get("walk") else 0.0
        mx, my = W * 0.5, H * 0.86
        col = (hexc("b8aa98"), hexc("7a6c5c")) if o.get("replica") else None
        _moai(ctx, mx, my, H * 0.42, t, rot=rock, col=col)
        if o.get("ghost"):
            glow(ctx, mx, my - H * 0.25, 500, hexc("fff0c8"), 0.18)
        if o.get("people") or o.get("walk"):
            ctx.set_line_width(5)
            ctx.set_source_rgba(0.55, 0.42, 0.25, 1)
            top = (mx + math.sin(rock) * -H * 0.3, my - H * 0.3)
            for tx, ty in ((W * 0.12, H * 0.9), (W * 0.88, H * 0.9), (W * 0.5, H * 0.98)):
                ctx.move_to(*top)
                ctx.line_to(tx, ty - 60)
            ctx.stroke()
            if o.get("people"):
                for k, (px, py) in enumerate(((0.06, 0.92), (0.12, 0.93), (0.18, 0.91), (0.82, 0.92), (0.88, 0.93), (0.94, 0.91))):
                    pull = (math.sin(t * 2.4) if k < 3 else -math.sin(t * 2.4))
                    _islander(ctx, W * px, H * py, 0.9, t, k, max(0, pull))
        if o.get("replica"):
            for k in range(14):
                _islander(ctx, W * (0.05 + k * 0.07), H * 0.97, 0.7, t, k)
    elif o.get("logs"):
        my = H * 0.8
        for k in range(7):
            x = W * (0.12 + k * 0.12) + (t * 30) % (W * 0.12)
            ellipse(ctx, x, my + 30, 24, 24)
            fill(ctx, hexc("6a4a2a"))
            ctx.arc(x, my + 30, 10, 0, TAU)
            fill(ctx, hexc("8a6a3a"))
        rrect(ctx, W * 0.15, my - 10, W * 0.7, 30, 6)
        fill(ctx, hexc("7a5a32"))
        _moai(ctx, W * 0.82, my - 10, W * 0.62, t, lying=True, face=0.7)
        ctx.set_line_width(5)
        ctx.set_source_rgba(0.55, 0.42, 0.25, 1)
        ctx.move_to(W * 0.15, my)
        ctx.line_to(-20, my - 40)
        ctx.stroke()
        if o.get("people"):
            for k in range(5):
                _islander(ctx, W * (0.02 + k * 0.03), my - 10 + k * 4, 0.7, t, k, 1.0)
    else:
        # ahu platform with a row of moai facing inland (towards us)
        ctx.rectangle(W * 0.08, base - 30, W * 0.84, 40)
        fill(ctx, lin(0, base - 30, 0, base + 10, [(0, hexc("6a5e52")), (1, hexc("3a322a"))]))
        for k in range(4):
            _moai(ctx, W * (0.17 + k * 0.22), base - 30, H * (0.24 + 0.02 * (k % 2)), t, pukao=(k == 1))
        if o.get("fallen"):
            _moai(ctx, W * 0.3, H * 0.95, W * 0.4, t, lying=True, face=0.0)
        if o.get("people"):
            for k in range(6):
                _islander(ctx, W * (0.3 + k * 0.08), H * 0.96, 0.8, t, k)
    if o.get("fallen") and (o.get("close") or o.get("road")):
        pass
    if o.get("road"):
        poly(ctx, [(W * 0.45, H * hor + 60), (W * 0.55, H * hor + 60), (W * 0.9, H), (W * 0.1, H)])
        fill(ctx, (0.6, 0.5, 0.35, 0.35))
        for k, (x, y, s) in enumerate(((0.62, 0.62, 0.18), (0.3, 0.75, 0.28))):
            _moai(ctx, W * x, H * y, W * s, t, lying=True, face=0.0)


def sc_rnquarry(ctx, t, o):
    sky(ctx, hexc("1e5a96"), hexc("c8e0ee"), H * 0.35)
    clouds(ctx, t, 200, 5, (1, 1, 1, 0.6), 10, 1.0, 123.0)
    # volcano wall rising
    ctx.move_to(-40, H * 0.4)
    ctx.curve_to(W * 0.3, H * 0.22, W * 0.7, H * 0.2, W + 40, H * 0.36)
    ctx.line_to(W + 40, H + 20)
    ctx.line_to(-40, H + 20)
    ctx.close_path()
    fill(ctx, lin(0, H * 0.2, 0, H, [(0, hexc("8a7a5a")), (0.5, hexc("6a6a3a")), (1, hexc("3a3a20"))]))
    # rock face with carved outlines
    for k in range(6):
        x = W * (0.1 + k * 0.15)
        y = H * (0.36 + (k % 2) * 0.04)
        ctx.save()
        ctx.translate(x, y)
        ctx.rotate(-0.5 + k * 0.1)
        rrect(ctx, -40, -150, 80, 170, 30)
        ctx.set_line_width(4)
        ctx.set_source_rgba(0.25, 0.2, 0.15, 0.5)
        ctx.stroke()
        ctx.restore()
    # heads emerging from the slope, buried to the shoulders, at angles
    rnd = np.random.default_rng(8)
    for k in range(9):
        x = W * (0.05 + k * 0.11) + rnd.normal(0, 10)
        y = H * (0.6 + rnd.random() * 0.25)
        h = H * (0.18 + rnd.random() * 0.12)
        _moai(ctx, x, y, h, t, rot=rnd.normal(0, 0.15))
        ellipse(ctx, x, y + 6, h * 0.25, 18)
        fill(ctx, hexc("4a4a26"))
    if o.get("giant"):
        _moai(ctx, W * 1.05, H * 0.6, W * 1.0, t, lying=True, face=0.5, col=(hexc("9a8a72"), hexc("5e5040")))
    if o.get("tools"):
        for k in range(7):
            x, y = W * (0.25 + rnd.random() * 0.35), H * (0.76 + rnd.random() * 0.1)
            ctx.save()
            ctx.translate(x, y)
            ctx.rotate(rnd.random() * 3)
            ellipse(ctx, 0, 0, 34, 16)
            fill(ctx, hexc("2a2a2e"))
            ellipse(ctx, -8, -4, 12, 5)
            fill(ctx, (1, 1, 1, 0.15))
            ctx.restore()
    grass = np.random.default_rng(3)
    for k in range(90):
        x = grass.random() * W
        y = H * (0.5 + grass.random() * 0.5)
        ctx.move_to(x, y)
        ctx.line_to(x + 4 + math.sin(t * 1.5 + k) * 4, y - 16)
        ctx.set_line_width(2)
        ctx.set_source_rgba(0.85, 0.85, 0.5, 0.35)
        ctx.stroke()


SCENES_RN = {"rnisland": sc_rnisland, "rnmoai": sc_rnmoai, "rnquarry": sc_rnquarry}



# ------------------------------------------------------------------ Göbekli Tepe (Turquía)
GT_STONE = (hexc("d8c8a8"), hexc("a8957a"), hexc("6e5e4a"))


def _gt_sky(ctx, t, o, hor):
    if o.get("night"):
        sky(ctx, hexc("0a1028"), hexc("2a2a4a"), H * hor)
        _stars(ctx, t, n=140, ymax=hor * 0.9)
    elif o.get("sunset"):
        sky(ctx, hexc("3a2448"), hexc("f0905a"), H * hor)
        glow(ctx, W * 0.75, H * hor - 40, 380, hexc("ffd08a"), 0.7)
    else:
        sky(ctx, hexc("2a5e96"), hexc("e8d8b8"), H * hor)
        clouds(ctx, t, 260, 4, (1, 1, 1, 0.55), 8, 0.9, 141.0)


def _gt_hills(ctx, t, hor, night=False):
    c1, c2 = (hexc("8a7a62"), hexc("6e5e48")) if not night else (hexc("2a2836"), hexc("1e1c28"))
    ctx.move_to(-40, H * hor)
    for k in range(9):
        x = -40 + k * (W + 80) / 8
        ctx.line_to(x, H * hor - 40 - 50 * (0.5 + 0.5 * math.sin(k * 1.7)))
    ctx.line_to(W + 40, H * hor + 10)
    ctx.close_path()
    fill(ctx, lin(0, H * hor - 100, 0, H * hor, [(0, c1), (1, c2)]))


def _gt_ground(ctx, t, top, o):
    night = o.get("night")
    a, b = (hexc("c49a62"), hexc("7a5a36")) if not night else (hexc("3a3040"), hexc("1a1620"))
    if o.get("sunset"):
        a, b = hexc("b8824e"), hexc("5a3a22")
    ctx.move_to(-40, top + 30)
    ctx.curve_to(W * 0.3, top - 30, W * 0.7, top - 20, W + 40, top + 24)
    ctx.line_to(W + 40, H + 20)
    ctx.line_to(-40, H + 20)
    ctx.close_path()
    fill(ctx, lin(0, top, 0, H, [(0, a), (1, b)]))


def _tpillar(ctx, x, base, h, t=0.0, carve=1.0, arms=False, light=1.0, animals=True):
    """T-shaped limestone pillar standing on (x, base): narrow shaft + wide head block, with relief carvings."""
    w = h * 0.22
    hw, hh = h * 0.52, h * 0.2
    c0, c1, c2 = GT_STONE
    c0, c1, c2 = mix(c2, c0, light), mix(c2, c1, light), c2
    # shaft (seen from its broad side)
    poly(ctx, [(x - w / 2, base), (x - w / 2 * 0.94, base - h + hh), (x + w / 2 * 0.94, base - h + hh), (x + w / 2, base)])
    fill(ctx, lin(x - w / 2, 0, x + w / 2, 0, [(0, c1), (0.35, c0), (1, c2)]))
    # head block, sticking out to one side like a T seen from the front
    ctx.move_to(x - hw * 0.42, base - h + hh)
    ctx.line_to(x - hw * 0.45, base - h + hh * 0.15)
    ctx.curve_to(x - hw * 0.44, base - h - hh * 0.02, x - hw * 0.4, base - h, x - hw * 0.3, base - h)
    ctx.line_to(x + hw * 0.52, base - h + hh * 0.05)
    ctx.curve_to(x + hw * 0.6, base - h + hh * 0.1, x + hw * 0.6, base - h + hh * 0.4, x + hw * 0.55, base - h + hh)
    ctx.close_path()
    fill(ctx, lin(x - hw / 2, 0, x + hw * 0.6, 0, [(0, c1), (0.4, c0), (1, c2)]))
    # chips / texture
    rnd = np.random.default_rng(int(x) % 97 + 3)
    for k in range(14):
        ellipse(ctx, x + rnd.normal(0, w * 0.25), base - rnd.random() * (h - hh), 3 + rnd.random() * 6, 2 + rnd.random() * 3)
        fill(ctx, (*c2[:3], 0.25))
    if carve <= 0:
        return
    rel = (*mix(c2, (0, 0, 0, 1), 0.35)[:3], 0.75 * carve)
    hil = (1, 0.97, 0.88, 0.35 * carve * light)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    lw = max(2.0, h * 0.012)
    if arms:
        # carved arms running down the sides, hands meeting over the belly, belt and fox-skin loincloth
        for s_ in (-1, 1):
            ctx.move_to(x + s_ * w * 0.38, base - h + hh * 1.3)
            ctx.curve_to(x + s_ * w * 0.4, base - h * 0.55, x + s_ * w * 0.36, base - h * 0.42, x + s_ * w * 0.12, base - h * 0.36)
            ctx.set_line_width(lw * 2.2)
            ctx.set_source_rgba(*rel)
            ctx.stroke()
            for f in range(5):
                ctx.move_to(x + s_ * (w * 0.12 - f * 4), base - h * 0.37 + f * 3)
                ctx.line_to(x + s_ * (w * 0.02 + f * 2), base - h * 0.37 + f * 4)
            ctx.set_line_width(lw * 0.7)
            ctx.stroke()
        ctx.rectangle(x - w * 0.42, base - h * 0.31, w * 0.84, h * 0.03)
        fill(ctx, rel)
        poly(ctx, [(x - w * 0.1, base - h * 0.28), (x + w * 0.1, base - h * 0.28), (x + w * 0.05, base - h * 0.14), (x - w * 0.05, base - h * 0.14)])
        fill(ctx, (*rel[:3], rel[3] * 0.8))
        # V-shaped pendant / collar
        ctx.move_to(x - w * 0.22, base - h + hh * 1.2)
        ctx.line_to(x, base - h + hh * 1.9)
        ctx.line_to(x + w * 0.22, base - h + hh * 1.2)
        ctx.set_line_width(lw)
        ctx.set_source_rgba(*rel)
        ctx.stroke()
    if animals and not arms:
        # fox leaping down the shaft (head lower), boar on the head block, snakes, scorpion near the base
        fx, fy = x, base - h * 0.62
        s = w * 0.0062
        ctx.save()
        ctx.translate(fx, fy)
        ctx.scale(s, s)
        ctx.rotate(0.35 + 0.03 * math.sin(t * 2))
        # fox body
        ctx.move_to(-40, -8)
        ctx.curve_to(-20, -22, 20, -22, 34, -10)
        ctx.line_to(48, -18)
        ctx.line_to(46, -4)
        ctx.line_to(58, 2)
        ctx.line_to(40, 6)
        ctx.curve_to(20, 12, -20, 12, -40, 6)
        ctx.close_path()
        ctx.set_source_rgba(*rel)
        ctx.fill_preserve()
        ctx.set_source_rgba(*hil)
        ctx.set_line_width(1.5)
        ctx.stroke()
        # bared teeth
        for k in range(3):
            poly(ctx, [(46 + k * 4, 3), (48 + k * 4, 9), (50 + k * 4, 3)])
            fill(ctx, hil)
        for lx in (-30, -14, 16, 28):
            ctx.move_to(lx, 8)
            ctx.line_to(lx + (6 if lx > 0 else -6), 30)
        ctx.move_to(-40, -2)
        ctx.curve_to(-60, -8, -66, -20, -62, -34)
        ctx.set_line_width(5)
        ctx.set_source_rgba(*rel)
        ctx.stroke()
        ctx.restore()
        if True:
            # snakes slithering down (wavy lines with a little wiggle)
            for k in range(3):
                sx = x - w * 0.28 + k * w * 0.1
                ctx.move_to(sx, base - h * 0.42)
                y = base - h * 0.42
                while y < base - h * 0.15:
                    y += 6
                    ctx.line_to(sx + 7 * math.sin(y * 0.09 + t * 2.5 + k), y)
                ctx.set_line_width(lw * 1.1)
                ctx.set_source_rgba(*rel)
                ctx.stroke()
                ellipse(ctx, sx + 7 * math.sin(y * 0.09 + t * 2.5 + k), y + 4, lw * 1.6, lw * 2.2)
                fill(ctx, rel)
        # boar on the head block
        bx, by = x + hw * 0.1, base - h + hh * 0.55
        bs = hw * 0.55 / 70
        ctx.save()
        ctx.translate(bx, by)
        ctx.scale(bs, bs)
        ctx.move_to(-30, 0)
        ctx.curve_to(-30, -18, 20, -20, 30, -6)
        ctx.line_to(40, -2)
        ctx.line_to(36, 6)
        ctx.curve_to(10, 12, -20, 12, -30, 0)
        ctx.close_path()
        ctx.set_source_rgba(*rel)
        ctx.fill()
        for k in range(6):
            ctx.move_to(-22 + k * 7, -14)
            ctx.line_to(-24 + k * 7, -22)
        ctx.set_line_width(2)
        ctx.stroke()
        poly(ctx, [(34, 2), (42, -6), (38, 4)])
        fill(ctx, hil)
        for lx in (-20, -8, 14, 24):
            ctx.rectangle(lx, 8, 3, 12)
            fill(ctx, rel)
        ctx.restore()
        # scorpion low on the shaft, tail curling
        scx, scy = x + w * 0.18, base - h * 0.12
        ss = w * 0.2 / 40
        ctx.save()
        ctx.translate(scx, scy)
        ctx.scale(ss, ss)
        ellipse(ctx, 0, 0, 10, 16)
        fill(ctx, rel)
        ctx.move_to(0, -14)
        ctx.curve_to(-4, -30, 10 + 2 * math.sin(t * 3), -42, 14, -30)
        ctx.set_line_width(4)
        ctx.set_source_rgba(*rel)
        ctx.stroke()
        for s_ in (-1, 1):
            for k in range(3):
                ctx.move_to(s_ * 8, -6 + k * 6)
                ctx.line_to(s_ * 20, -10 + k * 8)
            ctx.move_to(s_ * 6, 14)
            ctx.line_to(s_ * 16, 26)
            ctx.set_line_width(2.5)
            ctx.stroke()
            ellipse(ctx, s_ * 18, 30, 5, 4)
            fill(ctx, rel)
        ctx.restore()


def _tractor(ctx, x, y, s, t):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    bob = 2 * math.sin(t * 9)
    # plough behind (to the left), cutting the furrow
    ctx.set_line_width(6)
    ctx.set_source_rgba(0.25, 0.22, 0.2, 1)
    ctx.move_to(-110, -30)
    ctx.line_to(-200, -10)
    ctx.stroke()
    for k in range(3):
        poly(ctx, [(-150 - k * 22, -14), (-140 - k * 22, -14), (-150 - k * 22, 6)])
        fill(ctx, hexc("3a3634"))
    # body
    rrect(ctx, -110, -110 + bob, 170, 70, 10)
    fill(ctx, hexc("c43a2a"))
    rrect(ctx, 20, -80 + bob, 110, 44, 8)
    fill(ctx, hexc("b0321f"))
    # cabin
    ctx.rectangle(-95, -200 + bob, 100, 92)
    ctx.set_line_width(7)
    ctx.set_source_rgba(0.2, 0.2, 0.22, 1)
    ctx.stroke()
    ctx.rectangle(-95, -200 + bob, 100, 92)
    fill(ctx, (0.75, 0.88, 0.95, 0.35))
    # farmer inside (adult with cap), arms on the wheel
    ellipse(ctx, -45, -160 + bob, 16, 18)
    fill(ctx, hexc("c8946a"))
    ctx.rectangle(-62, -186 + bob, 34, 10)
    fill(ctx, hexc("3a4a5a"))
    rrect(ctx, -64, -142 + bob, 38, 34, 8)
    fill(ctx, hexc("4a5a6a"))
    # exhaust + smoke puffs
    ctx.rectangle(90, -130 + bob, 8, 50)
    fill(ctx, hexc("2a2a2a"))
    for k in range(5):
        ph = (t * 1.2 + k * 0.2) % 1.0
        glow(ctx, 94 - ph * 60, -140 - ph * 140, 14 + ph * 30, (0.45, 0.42, 0.4), 0.45 * (1 - ph))
    # wheels (spokes rotate)
    for wx, r in ((-60, 58), (90, 34)):
        ctx.arc(wx, -30, r, 0, TAU)
        fill(ctx, hexc("1e1e20"))
        ctx.arc(wx, -30, r * 0.5, 0, TAU)
        fill(ctx, hexc("d8b040"))
        ctx.set_line_width(4)
        ctx.set_source_rgba(0.1, 0.1, 0.1, 1)
        for k in range(6):
            a = t * 4 + k * TAU / 6
            ctx.move_to(wx, -30)
            ctx.line_to(wx + math.cos(a) * r * 0.5, -30 + math.sin(a) * r * 0.5)
        ctx.stroke()
        for k in range(10):
            a = t * 4 + k * TAU / 10
            ctx.arc(wx + math.cos(a) * r * 0.92, -30 + math.sin(a) * r * 0.92, r * 0.08, 0, TAU)
            fill(ctx, hexc("2e2e30"))
    # dust kicked up behind
    for k in range(6):
        ph = (t * 1.5 + k / 6) % 1.0
        glow(ctx, -170 - ph * 120, -10 - ph * 50, 20 + ph * 40, (0.8, 0.66, 0.45), 0.4 * (1 - ph))
    ctx.restore()


def _digger(ctx, x, y, s, t, k=0, dig=True):
    """Archaeologist seen from the side, kneeling or digging with a trowel/shovel. Adult, hat."""
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    sw = math.sin(t * 3.2 + k * 1.3)
    ctx.rotate(0.25 + 0.08 * sw if dig else 0.03 * sw)
    rrect(ctx, -24, -120, 48, 80, 16)
    fill(ctx, hexc("b49a6a"))
    ellipse(ctx, 0, -140, 20, 22)
    fill(ctx, hexc("c8946a"))
    ellipse(ctx, 0, -156, 34, 8)
    fill(ctx, hexc("e8dcc0"))
    ellipse(ctx, 0, -162, 18, 12)
    fill(ctx, hexc("e8dcc0"))
    for dx in (-16, 4):
        ctx.rectangle(dx, -44, 14, 44)
        fill(ctx, hexc("5a5040"))
    ctx.set_line_width(9)
    ctx.set_source_rgba(0.72, 0.6, 0.42, 1)
    ctx.move_to(14, -100)
    ctx.line_to(46 + 10 * sw, -50 + 8 * sw)
    ctx.stroke()
    ctx.set_line_width(5)
    ctx.set_source_rgba(0.35, 0.25, 0.15, 1)
    ctx.move_to(46 + 10 * sw, -50 + 8 * sw)
    ctx.line_to(66 + 14 * sw, -8 + 8 * sw)
    ctx.stroke()
    ctx.restore()
    if dig:
        for j in range(4):
            ph = (t * 1.6 + j / 4 + k * 0.3) % 1.0
            px = x + s * (70 + ph * 120)
            py = y - s * (20 + 140 * ph * (1 - ph) * 2)
            ctx.arc(px, py, s * (5 + j), 0, TAU)
            fill(ctx, (0.55, 0.4, 0.25, 0.9 * (1 - ph)))


def _gt_trench(ctx, t, x0, y0, w, h, o):
    """Excavation trench cut into the ground with stratified walls and a string grid."""
    poly(ctx, [(x0, y0), (x0 + w, y0), (x0 + w - 40, y0 + h), (x0 + 40, y0 + h)])
    fill(ctx, lin(0, y0, 0, y0 + h, [(0, hexc("8a6a42")), (0.5, hexc("6a4e30")), (1, hexc("4a3622"))]))
    for k in range(5):
        yy = y0 + h * (k + 1) / 6
        ctx.move_to(x0 + 10, yy)
        for j in range(12):
            ctx.line_to(x0 + 10 + j * (w - 20) / 11, yy + 6 * math.sin(j * 1.3 + k))
        ctx.set_line_width(3)
        ctx.set_source_rgba(0.95, 0.85, 0.65, 0.18)
        ctx.stroke()
    ctx.set_line_width(2)
    ctx.set_source_rgba(1, 1, 1, 0.5)
    for k in range(5):
        ctx.move_to(x0 + k * w / 4, y0 - 4)
        ctx.line_to(x0 + k * w / 4 + 4 * math.sin(t + k), y0 - 30)
    ctx.move_to(x0, y0 - 24)
    ctx.line_to(x0 + w, y0 - 24 + 3 * math.sin(t * 1.3))
    ctx.stroke()
    for k in range(5):
        ctx.move_to(x0 + k * w / 4, y0 - 30)
        ctx.line_to(x0 + k * w / 4 + 2, y0 - 10)
        ctx.set_line_width(6)
        ctx.set_source_rgba(0.45, 0.32, 0.2, 1)
        ctx.stroke()


def sc_gtfield(ctx, t, o):
    hor = 0.44
    _gt_sky(ctx, t, o, hor)
    _gt_hills(ctx, t, hor, o.get("night"))
    top = H * (hor + 0.03)
    _gt_ground(ctx, t, top, o)
    # the hill itself: a low rounded mound in the middle distance
    ctx.move_to(W * 0.05, top + 40)
    ctx.curve_to(W * 0.25, top - 120, W * 0.75, top - 130, W * 0.98, top + 40)
    ctx.close_path()
    fill(ctx, lin(0, top - 130, 0, top + 40, [(0, hexc("d4aa70")), (1, hexc("a07a4a"))]))
    # a lone mulberry tree on the summit (the famous wishing tree)
    tx, ty = W * 0.62, top - 95
    ctx.set_line_width(10)
    ctx.set_source_rgba(0.3, 0.22, 0.15, 1)
    ctx.move_to(tx, ty + 6)
    ctx.line_to(tx + 3, ty - 50)
    ctx.stroke()
    for k in range(6):
        ellipse(ctx, tx + 34 * math.cos(k) + 3 * math.sin(t + k), ty - 70 + 18 * math.sin(k * 2), 34, 24)
        fill(ctx, hexc("4a6a32") if not o.get("night") else hexc("1a2a1c"))
    # furrows of the ploughed field
    rnd = np.random.default_rng(5)
    for k in range(16):
        y = top + 70 + (k ** 1.35) * 22
        ctx.move_to(-20, y)
        ctx.curve_to(W * 0.3, y - 14, W * 0.7, y + 10, W + 20, y - 4)
        ctx.set_line_width(2 + k * 0.5)
        ctx.set_source_rgba(0.35, 0.22, 0.12, 0.35)
        ctx.stroke()
    if o.get("wheat"):
        for k in range(220):
            x = rnd.random() * W
            y = top + 60 + rnd.random() ** 0.8 * (H - top - 60)
            sc = 0.5 + (y - top) / H
            sway = math.sin(t * 1.8 + x * 0.01) * 10 * sc
            ctx.move_to(x, y)
            ctx.line_to(x + sway, y - 70 * sc)
            ctx.set_line_width(2 * sc)
            ctx.set_source_rgba(0.85, 0.7, 0.35, 0.9)
            ctx.stroke()
            ellipse(ctx, x + sway, y - 76 * sc, 5 * sc, 13 * sc)
            fill(ctx, hexc("e8c060"))
    if o.get("flints") or o.get("plough"):
        for k in range(90 if o.get("flints") else 30):
            x = rnd.random() * W
            y = top + 80 + rnd.random() ** 0.9 * (H - top - 80)
            sz = 4 + (y - top) / H * 18
            ctx.save()
            ctx.translate(x, y)
            ctx.rotate(rnd.random() * 3)
            poly(ctx, [(-sz, 0), (0, -sz * 0.6), (sz * 1.2, -sz * 0.1), (sz * 0.2, sz * 0.5)])
            fill(ctx, hexc("5a5a66"))
            ctx.restore()
            if o.get("flints") and (math.sin(t * 2.5 + k * 2.3) > 0.93):
                glow(ctx, x, y - 4, sz * 2.5, (1, 1, 0.9), 0.8)
    if o.get("shelter"):
        # modern membrane roof over the excavation
        for px in (0.18, 0.42, 0.62, 0.86):
            ctx.set_line_width(8)
            ctx.set_source_rgba(0.3, 0.3, 0.32, 1)
            ctx.move_to(W * px, top - 30)
            ctx.line_to(W * px, top - 200)
            ctx.stroke()
        ctx.move_to(W * 0.12, top - 190)
        ctx.curve_to(W * 0.3, top - 260, W * 0.5, top - 170, W * 0.7, top - 250)
        ctx.curve_to(W * 0.8, top - 280, W * 0.9, top - 210, W * 0.92, top - 200)
        ctx.line_to(W * 0.92, top - 180)
        ctx.curve_to(W * 0.7, top - 220, W * 0.4, top - 150, W * 0.12, top - 170)
        ctx.close_path()
        fill(ctx, (0.96, 0.95, 0.92, 0.92))
        for k in range(5):
            _tpillar(ctx, W * (0.24 + k * 0.12), top - 40, 70 + 10 * (k % 2), t, carve=0)
    if o.get("dig") or o.get("bones"):
        deep = o.get("deep")
        x0, y0, tw, th = W * 0.12, H * 0.62, W * 0.76, H * (0.3 if deep else 0.2)
        _gt_trench(ctx, t, x0, y0, tw, th, o)
        ph = h_ = th * (1.4 if deep else 0.9)
        _tpillar(ctx, W * 0.5, y0 + th, h_, t, carve=0.8 if deep else 0.4)
        if o.get("bones"):
            rb = np.random.default_rng(12)
            for k in range(16):
                bx, by = x0 + 60 + rb.random() * (tw - 120), y0 + th * (0.5 + rb.random() * 0.45)
                ctx.save()
                ctx.translate(bx, by)
                ctx.rotate(rb.random() * 3)
                rrect(ctx, -26, -4, 52, 8, 4)
                fill(ctx, hexc("efe4cc"))
                for s_ in (-1, 1):
                    ctx.arc(s_ * 26, -4, 6, 0, TAU)
                    ctx.arc(s_ * 26, 4, 6, 0, TAU)
                    fill(ctx, hexc("efe4cc"))
                ctx.restore()
        _digger(ctx, x0 + 90, y0 + th * 0.9, 1.0, t, 0)
        _digger(ctx, x0 + tw - 210, y0 + th * 0.92, 0.95, t, 2)
        # sieve worker at the edge, shaking
        sx = W * 0.86 + 6 * math.sin(t * 14)
        ellipse(ctx, sx, y0 - 50, 70, 16)
        fill(ctx, hexc("6a5a3a"))
        for k in range(6):
            ph2 = (t * 2 + k / 6) % 1.0
            ctx.arc(sx - 40 + k * 16, y0 - 40 + ph2 * 60, 3, 0, TAU)
            fill(ctx, (0.6, 0.45, 0.28, 1 - ph2))
    if o.get("quarry"):
        # limestone bedrock with an unfinished pillar lying in it, still attached to the rock
        poly(ctx, [(-20, H * 0.58), (W * 0.4, H * 0.55), (W + 20, H * 0.6), (W + 20, H + 20), (-20, H + 20)])
        fill(ctx, lin(0, H * 0.55, 0, H, [(0, hexc("e4d8bc")), (1, hexc("a8987a"))]))
        rq = np.random.default_rng(21)
        for k in range(30):
            x, y = rq.random() * W, H * (0.6 + rq.random() * 0.38)
            ctx.move_to(x, y)
            ctx.line_to(x + 40 + rq.random() * 80, y + rq.normal(0, 10))
            ctx.set_line_width(3)
            ctx.set_source_rgba(0.45, 0.38, 0.3, 0.35)
            ctx.stroke()
        ctx.save()
        ctx.translate(W * 0.5, H * 0.78)
        ctx.rotate(-0.08)
        L, wd = W * 0.82, 110
        poly(ctx, [(-L / 2, -wd / 2), (L / 2 - 160, -wd / 2), (L / 2 - 160, -wd), (L / 2, -wd), (L / 2, wd * 0.55), (-L / 2, wd / 2)])
        fill(ctx, lin(0, -wd, 0, wd, [(0, hexc("f0e6cc")), (1, hexc("c8b896"))]))
        poly(ctx, [(-L / 2, -wd / 2), (L / 2 - 160, -wd / 2), (L / 2 - 160, -wd), (L / 2, -wd), (L / 2, wd * 0.55), (-L / 2, wd / 2)])
        ctx.set_line_width(16)
        ctx.set_source_rgba(0.35, 0.28, 0.2, 0.75)
        ctx.stroke()
        # measuring tape pulled along it
        ctx.set_line_width(6)
        ctx.set_source_rgba(1, 0.85, 0.2, 1)
        e = (-L / 2) + (L * (0.5 + 0.5 * math.sin(t * 0.8)))
        ctx.move_to(-L / 2, -wd / 2 - 40)
        ctx.line_to(e, -wd / 2 - 40)
        ctx.stroke()
        _text(ctx, "7 m", -40, -wd - 70, 60, (1, 1, 1, 0.95), font="DejaVu Sans", bold=True)
        ctx.restore()
        _digger(ctx, W * 0.15, H * 0.9, 1.0, t, 1)
    if o.get("stone"):
        sx, sy = W * 0.5, H * 0.8
        poly(ctx, [(sx - 170, sy + 20), (sx - 150, sy - 70), (sx + 190, sy - 80), (sx + 200, sy + 20)])
        fill(ctx, lin(sx - 170, 0, sx + 200, 0, [(0, GT_STONE[1]), (0.5, GT_STONE[0]), (1, GT_STONE[2])]))
        ctx.set_line_width(5)
        ctx.set_source_rgba(0.35, 0.28, 0.2, 0.6)
        ctx.move_to(sx - 100, sy - 40)
        ctx.curve_to(sx - 40, sy - 70, sx + 40, sy - 20, sx + 120, sy - 50)
        ctx.stroke()
        ellipse(ctx, sx, sy + 24, 230, 22)
        fill(ctx, hexc("6a4a2a"))
        # fresh scrape mark of the plough blade
        sc = 0.5 + 0.5 * math.sin(t * 6)
        glow(ctx, sx + 120, sy - 70, 60, (1, 0.95, 0.8), 0.35 * sc)
    if o.get("plough"):
        px = W * (1.1 - ((t * 0.09) % 1.4)) if not o.get("stone") else W * 0.86
        _tractor(ctx, px, H * 0.74, 1.15, t if not o.get("stone") else 0.0)
    if o.get("radar"):
        rx = W * (0.3 + 0.04 * math.sin(t * 0.6))
        ry = H * 0.86
        rrect(ctx, rx - 70, ry - 40, 140, 40, 8)
        fill(ctx, hexc("e0a020"))
        for wx in (rx - 50, rx + 50):
            ctx.arc(wx, ry, 18, 0, TAU)
            fill(ctx, hexc("222222"))
        ctx.set_line_width(6)
        ctx.set_source_rgba(0.2, 0.2, 0.2, 1)
        ctx.move_to(rx + 60, ry - 30)
        ctx.line_to(rx + 170, ry - 180)
        ctx.stroke()
        _digger(ctx, rx + 210, ry + 20, 1.0, t, 0, dig=False)
        for k in range(4):
            ph = (t * 0.8 + k / 4) % 1.0
            ellipse(ctx, rx, ry + 60 + ph * 60, 60 + ph * 260, 14 + ph * 50)
            ctx.set_line_width(3)
            ctx.set_source_rgba(0.4, 0.9, 1.0, 0.6 * (1 - ph))
            ctx.stroke()
    if o.get("landslide"):
        for k in range(60):
            ph = (t * 0.35 + k / 60) % 1.0
            x = W * (0.2 + (k * 37 % 60) / 100) + ph * W * 0.1
            y = top - 100 + ph * (H * 0.45)
            ctx.arc(x, y, 6 + (k % 5) * 3, 0, TAU)
            fill(ctx, (0.6, 0.45, 0.28, 0.9))
        poly(ctx, [(W * 0.25, top - 80), (W * 0.75, top - 90), (W * 0.9, H * 0.72), (W * 0.1, H * 0.72)])
        fill(ctx, (0.55, 0.4, 0.25, 0.35 + 0.1 * math.sin(t)))
        for k in range(4):
            _tpillar(ctx, W * (0.2 + k * 0.2), H * 0.82, 170, t, carve=0.3)
        ctx.rectangle(0, H * 0.74, W, H * 0.3)
        fill(ctx, lin(0, H * 0.72, 0, H, [(0, (0.6, 0.44, 0.27, 0.0)), (0.2, hexc("8a6a42")), (1, hexc("5a4028"))]))


def sc_gtpillar(ctx, t, o):
    night = o.get("night")
    # excavation pit walls behind, darker earth so subtitles read
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, 0, H, [(0, hexc("2a1e16") if not night else hexc("0a0a14")), (1, hexc("5a4028") if not night else hexc("1a1420"))]))
    for k in range(7):
        y = H * (0.08 + k * 0.12)
        ctx.move_to(-20, y)
        for j in range(14):
            ctx.line_to(-20 + j * (W + 40) / 13, y + 10 * math.sin(j * 1.1 + k * 2))
        ctx.set_line_width(4)
        ctx.set_source_rgba(0.9, 0.75, 0.5, 0.08)
        ctx.stroke()
    # wall of stacked stones behind the pillar
    rnd = np.random.default_rng(9)
    for r in range(9):
        for c in range(9):
            x = c * 130 - (r % 2) * 60 + rnd.normal(0, 6)
            y = H * 0.4 + r * 58
            rrect(ctx, x, y, 120, 50, 14)
            fill(ctx, (*mix(hexc("6a5440"), hexc("4a3a2c"), rnd.random())[:3], 1))
    light = 1.0
    if night:
        light = 0.75 + 0.1 * math.sin(t * 9) + 0.05 * math.sin(t * 23)
        glow(ctx, W * 0.15, H * 0.75, 700, hexc("ff9a3a"), 0.45 * light)
    _tpillar(ctx, W * 0.46, H * 1.02, H * 0.86, t, carve=1.0, arms=o.get("arms", False), light=light)
    # earth heaped at the foot
    ctx.move_to(-20, H * 0.95)
    ctx.curve_to(W * 0.3, H * 0.9, W * 0.7, H * 0.93, W + 20, H * 0.9)
    ctx.line_to(W + 20, H + 20)
    ctx.line_to(-20, H + 20)
    ctx.close_path()
    fill(ctx, hexc("4a3420"))
    if o.get("brush"):
        bx = W * 0.46 + 90 * math.sin(t * 3.2)
        by = H * 0.5 + 40 * math.cos(t * 1.6)
        ctx.save()
        ctx.translate(bx, by)
        ctx.rotate(-0.6 + 0.25 * math.sin(t * 3.2))
        rrect(ctx, -10, -150, 20, 120, 6)
        fill(ctx, hexc("8a5a2a"))
        poly(ctx, [(-18, -30), (18, -30), (24, 30), (-24, 30)])
        fill(ctx, hexc("2a2420"))
        ctx.restore()
        # forearm in a sleeve reaching in from the lower right, hand holding the brush
        hx, hy = bx + 50, by - 100
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_line_width(120)
        ctx.set_source_rgba(*hexc("b49a6a"))
        ctx.move_to(hx + 40, hy + 30)
        ctx.line_to(W + 120, H * 0.85)
        ctx.stroke()
        ellipse(ctx, hx, hy, 44, 34)
        fill(ctx, hexc("c8946a"))
        for k in range(14):
            ph = (t * 1.4 + k / 14) % 1.0
            glow(ctx, bx - 30 + (k % 5) * 18 - ph * 120, by + 30 + ph * 140, 12 + ph * 30, (0.85, 0.75, 0.6), 0.45 * (1 - ph))
    # floating dust motes in the light
    for k in range(30):
        x = (k * 131 + t * 14 * (1 + k % 3)) % W
        y = (k * 211 + math.sin(t * 0.7 + k) * 40) % (H * 0.9)
        ctx.arc(x, y, 2 + k % 3, 0, TAU)
        fill(ctx, (1, 0.9, 0.7, 0.25))


def _gt_ring(ctx, t, cx, cy, rx, ry, n, ph, buried=0.0, centre=True, light=1.0):
    """An oval enclosure of T-pillars joined by a stone wall, with two big pillars in the middle (drawn back to front)."""
    items = []
    for k in range(n):
        a = k / n * TAU + 0.3
        x, y = cx + rx * math.cos(a), cy + ry * math.sin(a)
        items.append((y, x, ph * (0.85 + 0.2 * ((k * 7) % 3) / 3)))
    if centre:
        items.append((cy - 6, cx - rx * 0.16, ph * 1.7))
        items.append((cy + 6, cx + rx * 0.16, ph * 1.75))
    # wall ring behind
    ellipse(ctx, cx, cy, rx * 1.08, ry * 1.12)
    ctx.set_line_width(ry * 0.22)
    ctx.set_source_rgba(0.42, 0.34, 0.26, 1)
    ctx.stroke()
    ellipse(ctx, cx, cy, rx * 1.0, ry * 1.0)
    fill(ctx, (0.62, 0.52, 0.4, 1))
    for y, x, h in sorted(items):
        hh = h * (1 - buried)
        if hh > 4:
            _tpillar(ctx, x, y, h, t, carve=0.4 * (1 - buried), animals=False, light=light)
    if buried > 0:
        ellipse(ctx, cx, cy + ry * 0.1, rx * 1.15, ry * 1.25)
        fill(ctx, (0.66, 0.5, 0.32, buried * 0.9))


def sc_gtcircle(ctx, t, o):
    hor = 0.22
    _gt_sky(ctx, t, o, hor)
    _gt_hills(ctx, t, hor)
    ctx.rectangle(0, H * hor, W, H)
    fill(ctx, lin(0, H * hor, 0, H, [(0, hexc("c09a66")), (1, hexc("7a5a36"))]))
    buried = 0.55 if o.get("buried") else 0.0
    if o.get("buried"):
        # faint outlines of many more buried rings across the hill (as seen in a survey)
        for k in range(9):
            cx = W * (0.15 + (k % 3) * 0.35)
            cy = H * (0.3 + (k // 3) * 0.08)
            ellipse(ctx, cx, cy, 120, 28)
            ctx.set_line_width(4)
            ctx.set_source_rgba(0.35, 0.25, 0.15, 0.35 + 0.25 * math.sin(t * 1.5 + k))
            ctx.stroke()
    _gt_ring(ctx, t, W * 0.5, H * 0.6, W * 0.42, H * 0.14, 12, H * 0.2, buried)
    if o.get("floor"):
        ellipse(ctx, W * 0.5, H * 0.6, W * 0.3, H * 0.08)
        fill(ctx, (1, 0.95, 0.85, 0.25 + 0.1 * math.sin(t * 2)))
    if o.get("people"):
        for k in range(4):
            x = W * (0.25 + k * 0.17) + 40 * math.sin(t * 0.4 + k)
            _digger(ctx, x, H * (0.78 + 0.03 * (k % 2)), 0.9, t, k, dig=(k % 2 == 0))
    # foreground lip of the excavation
    ctx.move_to(-20, H * 0.86)
    ctx.curve_to(W * 0.3, H * 0.82, W * 0.7, H * 0.84, W + 20, H * 0.82)
    ctx.line_to(W + 20, H + 20)
    ctx.line_to(-20, H + 20)
    ctx.close_path()
    fill(ctx, lin(0, H * 0.82, 0, H, [(0, hexc("7a5a36")), (1, hexc("3a2a18"))]))
    for k in range(40):
        x = (k * 97) % W
        ctx.move_to(x, H * 0.9 + (k % 5) * 20)
        ctx.line_to(x + 4 + math.sin(t * 1.5 + k) * 4, H * 0.88 + (k % 5) * 20 - 18)
        ctx.set_line_width(2)
        ctx.set_source_rgba(0.85, 0.8, 0.5, 0.35)
        ctx.stroke()


def sc_gtlab(ctx, t, o):
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, 0, H, [(0, hexc("22303a")), (1, hexc("10181e"))]))
    # shelves with sample bags and jars
    for r in range(3):
        y = H * (0.1 + r * 0.1)
        ctx.rectangle(W * 0.05, y + 70, W * 0.9, 12)
        fill(ctx, hexc("5a4a3a"))
        for k in range(8):
            x = W * 0.08 + k * 120
            rrect(ctx, x, y, 80, 70, 10)
            fill(ctx, (0.9, 0.88, 0.8, 0.85) if (k + r) % 2 else (0.6, 0.75, 0.8, 0.6))
    ty = H * 0.66
    ctx.rectangle(-20, ty, W + 40, 40)
    fill(ctx, hexc("d8d8d8"))
    ctx.rectangle(-20, ty + 40, W + 40, H)
    fill(ctx, hexc("2a3036"))
    # computer screen
    lx = W * 0.55
    rrect(ctx, lx - 260, ty - 420, 520, 360, 14)
    fill(ctx, hexc("2a2e34"))
    rrect(ctx, lx - 240, ty - 400, 480, 320, 6)
    fill(ctx, hexc("08141c"))
    if o.get("scan"):
        # geophysics map: noisy texture with rings appearing one after another
        rnd = np.random.default_rng(2)
        for k in range(160):
            ctx.rectangle(lx - 240 + rnd.random() * 470, ty - 400 + rnd.random() * 310, 10, 10)
            fill(ctx, (0.2, 0.5, 0.6, 0.3 * rnd.random()))
        nshow = int(t * 1.6) % 9 + 1
        for k in range(nshow):
            cx, cy = lx - 170 + (k % 3) * 160, ty - 340 + (k // 3) * 95
            ellipse(ctx, cx, cy, 60, 34)
            ctx.set_line_width(5)
            ctx.set_source_rgba(1, 0.85, 0.3, 0.9)
            ctx.stroke()
    else:
        # carbon-dating result counting up
        val = min(11600, int(t * 2600))
        _text(ctx, "DATACIÓN C-14", lx - 210, ty - 340, 44, (0.4, 1, 0.6, 1), font="DejaVu Sans", bold=True)
        _text(ctx, f"{val:,}".replace(",", ".") + " años", lx - 210, ty - 220, 74, (1, 1, 1, 1), font="DejaVu Sans", bold=True)
        n = int((t * 12) % 30) + 5
        ctx.move_to(lx - 220, ty - 120)
        for j in range(n):
            ctx.line_to(lx - 220 + j * 15, ty - 120 - 40 * math.exp(-((j - 18) / 5) ** 2) - 3 * math.sin(j * 1.7))
        ctx.set_line_width(3)
        ctx.set_source_rgba(0.4, 1, 0.6, 0.9)
        ctx.stroke()
    # microscope
    mx = W * 0.15
    ctx.rectangle(mx - 60, ty - 20, 120, 20)
    fill(ctx, hexc("3a3a3e"))
    ctx.set_line_width(22)
    ctx.set_source_rgba(0.25, 0.25, 0.28, 1)
    ctx.move_to(mx + 30, ty - 20)
    ctx.curve_to(mx + 60, ty - 120, mx + 30, ty - 200, mx - 10, ty - 230)
    ctx.stroke()
    rrect(ctx, mx - 40, ty - 300, 36, 120, 10)
    fill(ctx, hexc("e8e8ea"))
    # bone fragment in a tray, rotating slightly under a lamp
    glow(ctx, W * 0.15, ty - 60, 220, hexc("fff0c8"), 0.25)
    ctx.save()
    ctx.translate(W * 0.88, ty - 30)
    ctx.rotate(0.1 * math.sin(t))
    rrect(ctx, -80, -16, 160, 32, 10)
    fill(ctx, hexc("9aa0a8"))
    rrect(ctx, -50, -10, 100, 14, 6)
    fill(ctx, hexc("efe4cc"))
    ctx.restore()


def sc_gttimeline(ctx, t, o):
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, 0, H, [(0, hexc("1a1420")), (1, hexc("0a0a10"))]))
    _stars(ctx, t, n=60, ymax=0.4)
    mark = o.get("mark", 0)
    y = H * 0.5
    x0, x1 = W * 0.08, W * 0.92
    ctx.set_line_width(8)
    ctx.set_source_rgba(0.9, 0.8, 0.6, 0.9)
    ctx.move_to(x0, y)
    ctx.line_to(x1, y)
    ctx.stroke()
    poly(ctx, [(x1, y - 18), (x1 + 34, y), (x1, y + 18)])
    fill(ctx, (0.9, 0.8, 0.6, 0.9))
    yr = lambda bc: x0 + (9600 - bc) / (9600 + 2026) * (x1 - x0)  # noqa: E731
    pul = 0.5 + 0.5 * math.sin(t * 4)
    gx = yr(9600)
    glow(ctx, gx, y, 90 + 20 * pul, hexc("ffb040"), 0.6)
    ctx.arc(gx, y, 22, 0, TAU)
    fill(ctx, hexc("ffd070"))
    _tpillar(ctx, gx + 10, y - 50, 150, t, carve=0, animals=False)
    _text(ctx, "GÖBEKLI TEPE", gx - 30, y + 90, 44, (1, 0.85, 0.5, 1), font="DejaVu Sans", bold=True)
    _text(ctx, "9600 a.C.", gx - 30, y + 140, 40, (1, 1, 1, 0.9), font="DejaVu Sans")
    if mark >= 2:
        for bc, name, kind in ((3000, "STONEHENGE", "sh"), (2600, "PIRÁMIDES", "py")):
            x = yr(bc)
            ctx.arc(x, y, 16, 0, TAU)
            fill(ctx, hexc("c8d8ff"))
            up = name == "PIRÁMIDES"
            ly = y - 220 if up else y + 90
            if kind == "py":
                poly(ctx, [(x - 70, y - 40), (x, y - 140), (x + 70, y - 40)])
                fill(ctx, hexc("d8b878"))
                poly(ctx, [(x, y - 140), (x + 70, y - 40), (x + 20, y - 40)])
                fill(ctx, hexc("a88a58"))
            else:
                for dx in (-50, -20, 10, 40):
                    ctx.rectangle(x + dx - 10, y + 170 + 90, 20, 70)
                    fill(ctx, hexc("9a9aa2"))
                ctx.rectangle(x - 62, y + 250, 124, 16)
                fill(ctx, hexc("8a8a92"))
            _text(ctx, name, x - 120, ly if up else y + 220, 38, (0.8, 0.88, 1, 1), font="DejaVu Sans", bold=True)
            _text(ctx, f"{bc} a.C.", x - 90, (ly + 44) if up else y + 360, 34, (1, 1, 1, 0.85), font="DejaVu Sans")
        # gap bracket
        ctx.set_line_width(4)
        ctx.set_source_rgba(1, 0.7, 0.3, 0.8)
        ctx.move_to(gx, y - 300)
        ctx.line_to(yr(2600), y - 300)
        ctx.stroke()
        _text(ctx, "+7.000 años", gx + 120, y - 320, 52, (1, 0.75, 0.35, 1), font="DejaVu Sans", bold=True)
    if mark >= 3:
        for k, name in enumerate(("SIN ESCRITURA", "SIN RUEDA", "SIN AGRICULTURA")):
            a = min(1.0, max(0.0, t * 1.5 - k * 0.6))
            yy = y + 520 + k * 80
            _text(ctx, name, gx - 30, yy, 54, (1, 0.62, 0.5, a), font="DejaVu Sans", bold=True)
    x = yr(2026)
    ctx.arc(x, y, 14, 0, TAU)
    fill(ctx, (1, 1, 1, 1))
    _text(ctx, "HOY", x - 60, y + 70, 40, (1, 1, 1, 0.9), font="DejaVu Sans", bold=True)
    # a moving marker travelling along the line
    mx = x0 + ((t * 0.25) % 1.0) * (x1 - x0)
    glow(ctx, mx, y, 40, (1, 1, 1), 0.4)


def sc_gtfire(ctx, t, o):
    sky(ctx, hexc("060814"), hexc("1a1426"), H * 0.5)
    _stars(ctx, t, n=150, ymax=0.45)
    ctx.rectangle(0, H * 0.5, W, H)
    fill(ctx, lin(0, H * 0.5, 0, H, [(0, hexc("2a1e18")), (1, hexc("120c08"))]))
    fl = 0.8 + 0.15 * math.sin(t * 11) + 0.08 * math.sin(t * 27)
    fx, fy = W * 0.5, H * 0.78
    glow(ctx, fx, fy - 60, 900, hexc("ff8a2a"), 0.35 * fl)
    # pillars of the enclosure lit by the fire
    for k, (x, hgt) in enumerate(((0.12, 0.3), (0.32, 0.36), (0.68, 0.37), (0.88, 0.31))):
        _tpillar(ctx, W * x, H * 0.7, H * hgt, t, carve=0.6, animals=(k in (1, 2)), light=0.55 * fl)
    # people around the fire (adults in hides), seated and standing, swaying
    for k, (x, s, stand) in enumerate(((0.22, 0.95, True), (0.36, 0.85, False), (0.64, 0.85, False), (0.78, 0.95, True), (0.5, 1.05, False))):
        px, py = W * x, H * (0.86 if k == 4 else 0.82)
        ctx.save()
        ctx.translate(px, py)
        ctx.scale(s, s)
        ctx.rotate(0.04 * math.sin(t * 1.3 + k))
        hgt = 230 if stand else 150
        rrect(ctx, -38, -hgt, 76, hgt, 26)
        fill(ctx, hexc("1a100a"))
        ellipse(ctx, 0, -hgt - 26, 26, 30)
        fill(ctx, hexc("1a100a"))
        ctx.move_to(-38, -hgt + 20)
        ctx.line_to(38, -hgt + 30)
        ctx.set_line_width(4)
        ctx.set_source_rgba(1, 0.55, 0.2, 0.5 * fl)
        ctx.stroke()
        if k == 1:
            # one figure raises an arm, as if telling a story
            ctx.set_line_width(16)
            ctx.set_source_rgba(0.1, 0.06, 0.04, 1)
            ctx.move_to(20, -hgt + 30)
            ctx.line_to(70, -hgt - 40 - 20 * math.sin(t * 2))
            ctx.stroke()
        ctx.restore()
    # the fire
    for k in range(6):
        ctx.save()
        ctx.translate(fx - 70 + k * 28, fy)
        ctx.rotate(-0.6 + k * 0.24)
        rrect(ctx, -60, -8, 120, 16, 8)
        fill(ctx, hexc("3a2214"))
        ctx.restore()
    for k in range(7):
        ph = t * 3 + k
        hh = 110 + 40 * math.sin(ph * 1.7)
        x = fx - 60 + k * 20
        ctx.move_to(x - 26, fy)
        ctx.curve_to(x - 30, fy - hh * 0.5, x + 10 * math.sin(ph), fy - hh * 0.8, x + 4 * math.sin(ph * 1.3), fy - hh)
        ctx.curve_to(x + 20, fy - hh * 0.6, x + 26, fy - hh * 0.3, x + 26, fy)
        ctx.close_path()
        fill(ctx, (1, 0.45 + 0.1 * (k % 3), 0.1, 0.8))
    ellipse(ctx, fx, fy - 30, 50, 40)
    fill(ctx, (1, 0.9, 0.5, 0.8))
    # sparks rising
    for k in range(26):
        ph = (t * 0.6 + k / 26) % 1.0
        x = fx + 80 * math.sin(k * 2.7 + ph * 3)
        y = fy - 60 - ph * 700
        ctx.arc(x, y, 3, 0, TAU)
        fill(ctx, (1, 0.75, 0.3, 1 - ph))
    # roasting meat on a stick
    ctx.set_line_width(6)
    ctx.set_source_rgba(0.3, 0.2, 0.1, 1)
    ctx.move_to(fx - 200, fy - 40)
    ctx.line_to(fx + 200, fy - 70)
    ctx.stroke()
    ellipse(ctx, fx + 10, fy - 58, 50, 22)
    fill(ctx, hexc("6a2a14"))


SCENES_GT = {"gtfield": sc_gtfield, "gtpillar": sc_gtpillar, "gtcircle": sc_gtcircle, "gtlab": sc_gtlab,
             "gttimeline": sc_gttimeline, "gtfire": sc_gtfire}




# ------------------------------------------------------------------ Líneas de Nazca (Perú)
NZ_DARK = hexc("8a4a2a")
NZ_LIGHT = hexc("e8c898")


def _nz_pebbles(ctx, x0, y0, x1, y1, n, seed, persp=False, col=None):
    rnd = np.random.default_rng(seed)
    for k in range(n):
        x = x0 + rnd.random() * (x1 - x0)
        f = rnd.random()
        y = y0 + (f ** 1.6 if persp else f) * (y1 - y0)
        s = (2 + 8 * (y - y0) / max(1, (y1 - y0))) if persp else 3 + rnd.random() * 3
        ellipse(ctx, x, y, s * (1 + rnd.random()), s * 0.6)
        c = col or mix(hexc("6a3418"), hexc("9a5a34"), rnd.random())
        fill(ctx, c)


# --- geoglyph paths in unit coordinates (roughly -1..1), drawn as one continuous line
def _hummingbird(ctx):
    # beak
    ctx.move_to(0.0, -1.0)
    ctx.line_to(0.02, -0.45)
    # head + body
    ctx.curve_to(0.12, -0.42, 0.12, -0.3, 0.07, -0.25)
    # right wing (fanned feathers)
    ctx.line_to(0.12, -0.2)
    for k in range(5):
        a = -0.15 + k * 0.06
        ctx.line_to(0.75 - k * 0.03, a - 0.05)
        ctx.line_to(0.75 - k * 0.03, a + 0.01)
        ctx.line_to(0.14, a + 0.06)
    ctx.line_to(0.1, 0.25)
    # tail
    for k in range(4):
        x = 0.08 - k * 0.055
        ctx.line_to(x + 0.02, 0.62)
        ctx.line_to(x - 0.02, 0.62)
        ctx.line_to(x - 0.03, 0.3)
    ctx.line_to(-0.1, 0.25)
    # left wing
    for k in range(5):
        a = 0.09 - k * 0.06
        ctx.line_to(-0.14, a + 0.06)
        ctx.line_to(-0.75 + k * 0.03, a + 0.01)
        ctx.line_to(-0.75 + k * 0.03, a - 0.05)
    ctx.line_to(-0.12, -0.2)
    ctx.line_to(-0.07, -0.25)
    ctx.curve_to(-0.12, -0.3, -0.12, -0.42, -0.02, -0.45)
    ctx.line_to(0.0, -1.0)
    # legs
    ctx.move_to(0.05, 0.2)
    ctx.line_to(0.18, 0.38)
    ctx.move_to(-0.05, 0.2)
    ctx.line_to(-0.18, 0.38)


def _monkey(ctx):
    # spiral tail
    n = 160
    for i in range(n):
        a = i / n * 3.2 * TAU
        r = 0.32 * (1 - i / n) + 0.02
        x, y = 0.45 + r * math.cos(a), 0.3 + r * math.sin(a)
        if i == 0:
            ctx.move_to(x, y)
        else:
            ctx.line_to(x, y)
    ctx.move_to(0.77, 0.3)
    ctx.curve_to(0.8, -0.05, 0.5, -0.2, 0.2, -0.1)
    # body
    ctx.curve_to(0.0, -0.05, -0.2, -0.05, -0.3, -0.2)
    # head
    ctx.curve_to(-0.45, -0.45, -0.75, -0.3, -0.62, -0.08)
    ctx.curve_to(-0.55, 0.05, -0.4, 0.05, -0.3, 0.0)
    # arms with long fingers
    for s_ in (0, 1):
        bx = -0.25 + s_ * 0.35
        ctx.move_to(bx, -0.12)
        ctx.line_to(bx - 0.05, -0.55)
        for f in range(4):
            ctx.line_to(bx - 0.12 + f * 0.05, -0.75)
            ctx.line_to(bx - 0.1 + f * 0.05, -0.56)
    # legs
    for s_ in (0, 1):
        bx = -0.15 + s_ * 0.3
        ctx.move_to(bx, 0.0)
        ctx.line_to(bx + 0.02, 0.45)
        for f in range(3):
            ctx.line_to(bx - 0.06 + f * 0.06, 0.6)
            ctx.line_to(bx - 0.04 + f * 0.06, 0.46)


def _spider(ctx):
    ellipse(ctx, 0, -0.1, 0.16, 0.22)
    ctx.new_sub_path()
    ellipse(ctx, 0, 0.3, 0.22, 0.26)
    for s_ in (-1, 1):
        for k in range(4):
            y = -0.2 + k * 0.1
            ctx.move_to(s_ * 0.14, y)
            ctx.line_to(s_ * (0.45 + 0.05 * k), y - 0.3 + k * 0.15)
            ctx.line_to(s_ * (0.6 + 0.05 * k), y + 0.1 + k * 0.18)
    # the elongated appendage on one leg (as in the real glyph)
    ctx.move_to(0.6, 0.0)
    ctx.line_to(0.78, 0.15)


GLYPHS = {"hummingbird": _hummingbird, "monkey": _monkey, "spider": _spider}


def _nz_glyph(ctx, name, cx, cy, size, reveal=1.0, width=10.0, col=NZ_LIGHT, rot=0.0):
    ctx.save()
    ctx.translate(cx, cy)
    ctx.rotate(rot)
    ctx.scale(size, size)
    GLYPHS[name](ctx)
    ctx.restore()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    if reveal < 1.0:
        ctx.set_dash([max(0.1, reveal * size * 14), size * 30])
    if col is NZ_LIGHT:
        # dark halo of pushed-aside stones so the figure reads over the crossing lines
        ctx.set_line_width(width * 3.2)
        ctx.set_source_rgba(0.42, 0.18, 0.08, 1)
        ctx.stroke_preserve()
    ctx.set_line_width(width)
    ctx.set_source_rgba(*col[:3], 1)
    if reveal < 1.0:
        ctx.set_dash([max(0.1, reveal * size * 14), size * 30])
    ctx.stroke()
    ctx.set_dash([])


def sc_nzair(ctx, t, o):
    """Top-down view of the pampa from a plane: dark stony ground with pale lines, trapezoids and figures."""
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, W, H, [(0, hexc("94502c")), (0.5, hexc("8a4626")), (1, hexc("7a3e22"))]))
    _nz_pebbles(ctx, 0, 0, W, H, 900, 3)
    drift = (t * 18) % 400 if o.get("fly", True) else 0
    ctx.save()
    ctx.translate(0, drift - 200)
    # dry riverbed (huarango trees)
    ctx.move_to(-40, H * 0.05)
    ctx.curve_to(W * 0.3, H * 0.15, W * 0.1, H * 0.35, W + 40, H * 0.3)
    ctx.set_line_width(60)
    ctx.set_source_rgba(0.85, 0.72, 0.55, 0.35)
    ctx.stroke()
    # long straight lines and trapezoids criss-crossing
    rnd = np.random.default_rng(11)
    for k in range(o.get("nlines", 6 if (o.get("fig") or o.get("all")) else 9)):
        x0, y0 = rnd.random() * W, -200
        x1, y1 = rnd.random() * W, H + 400
        ctx.move_to(x0, y0)
        ctx.line_to(x1, y1)
        ctx.set_line_width(6 + rnd.random() * 10)
        ctx.set_source_rgba(*NZ_LIGHT[:3], 0.85)
        ctx.stroke()
    for k in range(o.get("ntrap", 2)):
        x, y = W * (0.2 + 0.6 * rnd.random()), H * (0.2 + 0.6 * rnd.random())
        poly(ctx, [(x - 30, y - 300), (x + 30, y - 300), (x + 140, y + 300), (x - 140, y + 300)])
        fill(ctx, (*NZ_LIGHT[:3], 0.8))
    ctx.restore()
    rev = o.get("reveal")
    rv = 1.0 if rev is None else min(1.0, max(0.02, t * rev))
    fig = o.get("fig")
    if fig:
        _nz_glyph(ctx, fig, W * 0.5, H * 0.52, W * 0.42, rv, 12)
    if o.get("all"):
        _nz_glyph(ctx, "hummingbird", W * 0.28, H * 0.3, W * 0.2, 1.0, 6)
        _nz_glyph(ctx, "monkey", W * 0.68, H * 0.56, W * 0.24, 1.0, 6)
        _nz_glyph(ctx, "spider", W * 0.3, H * 0.78, W * 0.14, 1.0, 6)
    if o.get("ai"):
        # boxes appearing over newly detected faint figures
        for k in range(int(t * 2) % 7 + 1):
            x, y = W * (0.15 + (k * 0.37) % 0.7), H * (0.15 + (k * 0.23) % 0.7)
            ctx.rectangle(x - 70, y - 70, 140, 140)
            ctx.set_line_width(5)
            ctx.set_source_rgba(0.3, 1, 0.6, 0.9)
            ctx.stroke()
            ctx.move_to(x - 40, y + 20)
            ctx.curve_to(x - 20, y - 40, x + 30, y - 30, x + 40, y + 10)
            ctx.set_line_width(4)
            ctx.set_source_rgba(*NZ_LIGHT[:3], 0.6)
            ctx.stroke()
    # shadow of the plane sliding across
    if o.get("shadow", True):
        px = (t * 140) % (W + 600) - 300
        py = H * 0.2 + 0.1 * px
        ctx.save()
        ctx.translate(px, py)
        ctx.rotate(0.3)
        ctx.set_source_rgba(0, 0, 0, 0.28)
        ellipse(ctx, 0, 0, 120, 16)
        ctx.fill()
        poly(ctx, [(-20, -150), (20, -150), (30, 150), (-30, 150)])
        ctx.fill()
        poly(ctx, [(-100, -40), (-90, 40), (-120, 40)])
        ctx.fill()
        ctx.restore()
    # heat shimmer haze
    glow(ctx, W * 0.5, H * 0.5, 900, hexc("ffd8a0"), 0.08 + 0.03 * math.sin(t))


def sc_nzdesert(ctx, t, o):
    hor = 0.42
    if o.get("sunset"):
        sky(ctx, hexc("2a1a40"), hexc("f08848"), H * hor)
    else:
        sky(ctx, hexc("3a74b4"), hexc("e8dcc4"), H * hor)
    # Andes foothills
    for k, (c, amp, base) in enumerate(((hexc("8a6a70"), 160, 0.0), (hexc("a0705a"), 90, 20))):
        ctx.move_to(-40, H * hor + base)
        for j in range(12):
            x = -40 + j * (W + 80) / 11
            ctx.line_to(x, H * hor + base - amp * (0.4 + 0.6 * abs(math.sin(j * 1.3 + k))))
        ctx.line_to(W + 40, H * hor + 40)
        ctx.line_to(-40, H * hor + 40)
        ctx.close_path()
        fill(ctx, c)
    if o.get("sunset"):
        # sun setting exactly at the end of the line
        sy = H * hor - 40 + min(60, t * 9)
        glow(ctx, W * 0.5, sy, 300, hexc("ffc070"), 0.9)
        ctx.arc(W * 0.5, sy, 46, 0, TAU)
        fill(ctx, hexc("fff0b0"))
    ctx.rectangle(-20, H * hor + 30, W + 40, H)
    fill(ctx, lin(0, H * hor, 0, H, [(0, hexc("a8603a")), (1, hexc("6a3418"))]))
    _nz_pebbles(ctx, -20, H * hor + 30, W + 20, H, 700, 4, persp=True)
    if o.get("line", True):
        # a straight pale line running to the horizon (perspective)
        poly(ctx, [(W * 0.49, H * hor + 32), (W * 0.51, H * hor + 32), (W * 0.72, H + 10), (W * 0.28, H + 10)])
        fill(ctx, lin(0, H * hor, 0, H, [(0, hexc("d8b088")), (1, NZ_LIGHT)]))
        # stones pushed to the edges form low borders
        for s_ in (-1, 1):
            ctx.move_to(W * (0.5 + s_ * 0.012), H * hor + 32)
            ctx.line_to(W * (0.5 + s_ * 0.23), H + 10)
            ctx.set_line_width(8)
            ctx.set_source_rgba(0.35, 0.16, 0.08, 0.8)
            ctx.stroke()
    if o.get("stakes"):
        # wooden stakes and a taut rope marking a new line
        for k in range(5):
            y = H * (0.55 + k * 0.09)
            x = W * 0.2 - k * 30
            ctx.rectangle(x - 9, y - 110, 18, 110)
            fill(ctx, hexc("6a4a2a"))
            ctx.rectangle(W * 0.8 + k * 30 - 9, y - 110, 18, 110)
            fill(ctx, hexc("6a4a2a"))
        ctx.move_to(W * 0.2, H * 0.55 - 100)
        ctx.line_to(W * 0.2 - 120, H * 0.91 - 100 + 6 * math.sin(t * 2))
        ctx.move_to(W * 0.8, H * 0.55 - 100)
        ctx.line_to(W * 0.8 + 120, H * 0.91 - 100 + 6 * math.sin(t * 2 + 1))
        ctx.set_line_width(3)
        ctx.set_source_rgba(0.95, 0.9, 0.75, 1)
        ctx.stroke()
    if o.get("pots"):
        rnd = np.random.default_rng(31)
        for k in range(8):
            x, y = W * (0.3 + rnd.random() * 0.4), H * (0.7 + rnd.random() * 0.25)
            ctx.save()
            ctx.translate(x, y)
            ctx.rotate(rnd.random() * 3)
            poly(ctx, [(-30, -10), (10, -24), (34, 0), (6, 18), (-24, 12)])
            fill(ctx, hexc("c8703a"))
            ctx.move_to(-20, -4)
            ctx.line_to(20, -10)
            ctx.set_line_width(5)
            ctx.set_source_rgba(0.15, 0.1, 0.08, 1)
            ctx.stroke()
            ctx.move_to(-14, 6)
            ctx.line_to(18, 2)
            ctx.set_source_rgba(0.95, 0.9, 0.8, 1)
            ctx.stroke()
            ctx.restore()
        glow(ctx, W * 0.5, H * 0.8, 120, (1, 1, 0.9), 0.15 + 0.1 * math.sin(t * 3))
    if o.get("broom"):
        # a woman sweeping the line clean with a broom (Maria Reiche), seen from behind
        bx = W * 0.45 + 30 * math.sin(t * 0.5)
        by = H * 0.86
        sw = math.sin(t * 4)
        ctx.set_line_width(8)
        ctx.set_source_rgba(0.45, 0.32, 0.18, 1)
        ctx.move_to(bx + 20, by - 160)
        ctx.line_to(bx + 90 + 30 * sw, by)
        ctx.stroke()
        poly(ctx, [(bx + 70 + 30 * sw, by - 6), (bx + 120 + 30 * sw, by - 6), (bx + 130 + 30 * sw, by + 14), (bx + 60 + 30 * sw, by + 14)])
        fill(ctx, hexc("c8a050"))
        rrect(ctx, bx - 40, by - 220, 80, 150, 26)
        fill(ctx, hexc("e8e4da"))
        poly(ctx, [(bx - 46, by - 90), (bx + 46, by - 90), (bx + 56, by - 10), (bx - 56, by - 10)])
        fill(ctx, hexc("6a6a70"))
        ellipse(ctx, bx, by - 248, 26, 30)
        fill(ctx, hexc("d8d4cc"))
        ellipse(ctx, bx, by - 262, 56, 12)
        fill(ctx, hexc("e8dcb8"))
        for k in range(8):
            ph = (t * 1.5 + k / 8) % 1.0
            glow(ctx, bx + 100 + ph * 140, by - ph * 80, 14 + ph * 26, (0.75, 0.5, 0.3), 0.4 * (1 - ph))
    if o.get("walk"):
        # people in a procession walking along the line (Nazca period), small and distant
        for k in range(6):
            ph = (t * 0.05 + k * 0.12) % 1.0
            y = H * (0.45 + ph * 0.5)
            x = W * 0.5 + (W * 0.2) * (ph - 0.0) * (0.2 if k % 2 else -0.2)
            s = 0.2 + ph * 0.9
            rrect(ctx, x - 16 * s, y - 90 * s, 32 * s, 90 * s, 10 * s)
            fill(ctx, (hexc("e0d0b0") if k % 2 else hexc("b84a2a")))
            ellipse(ctx, x, y - 104 * s, 13 * s, 15 * s)
            fill(ctx, hexc("7a4a2a"))
    # dust devils / heat haze
    for k in range(18):
        x = (k * 173 + t * 30) % (W + 100) - 50
        y = H * (0.5 + 0.03 * math.sin(k)) + k * 20
        ctx.arc(x, y, 3, 0, TAU)
        fill(ctx, (1, 0.9, 0.7, 0.25))


def sc_nzplane(ctx, t, o):
    sky(ctx, hexc("2a68b0"), hexc("d8e4ee"), H * 0.75)
    clouds(ctx, t, 260, 5, (1, 1, 1, 0.7), 30, 0.9, 77.0)
    # desert far below
    ctx.rectangle(0, H * 0.72, W, H)
    fill(ctx, lin(0, H * 0.72, 0, H, [(0, hexc("b07a52")), (1, hexc("8a4a2a"))]))
    for k in range(8):
        x = (k * 160 - t * 120) % (W + 200) - 100
        ctx.move_to(x, H * 0.72)
        ctx.line_to(x - 200, H)
        ctx.set_line_width(3)
        ctx.set_source_rgba(*NZ_LIGHT[:3], 0.7)
        ctx.stroke()
    # 1940s high-wing monoplane
    px, py = W * 0.5, H * 0.42 + 20 * math.sin(t * 0.9)
    ctx.save()
    ctx.translate(px, py)
    ctx.scale(1.45, 1.45)
    ctx.rotate(0.03 * math.sin(t * 0.7))
    ctx.move_to(-300, 0)
    ctx.curve_to(-200, -60, 160, -70, 260, -20)
    ctx.line_to(270, 30)
    ctx.curve_to(160, 50, -200, 40, -300, 0)
    ctx.close_path()
    fill(ctx, lin(0, -70, 0, 50, [(0, hexc("e8e2d0")), (1, hexc("a8a290"))]))
    poly(ctx, [(-300, 0), (-360, -110), (-310, -110), (-250, -10)])
    fill(ctx, hexc("c83a2a"))
    rrect(ctx, -280, -100, 560, 28, 12)
    fill(ctx, hexc("d03e2c"))
    for k in range(3):
        rrect(ctx, 40 + k * 60, -50, 46, 34, 6)
        fill(ctx, hexc("2a3e5a"))
    # pilot and passenger silhouettes
    ellipse(ctx, 160, -30, 14, 16)
    fill(ctx, hexc("1a1a1a"))
    ellipse(ctx, 100, -30, 14, 16)
    fill(ctx, hexc("1a1a1a"))
    # struts + wheels
    ctx.set_line_width(5)
    ctx.set_source_rgba(0.2, 0.2, 0.22, 1)
    ctx.move_to(20, 30)
    ctx.line_to(-30, -72)
    ctx.move_to(60, 30)
    ctx.line_to(30, 80)
    ctx.stroke()
    ctx.arc(30, 90, 18, 0, TAU)
    fill(ctx, hexc("1a1a1a"))
    # propeller spinning
    a = t * 40
    ctx.save()
    ctx.translate(276, 4)
    ctx.scale(0.25, 1)
    ctx.rotate(a)
    poly(ctx, [(-4, -100), (4, -100), (4, 100), (-4, 100)])
    fill(ctx, (0.1, 0.1, 0.1, 0.6))
    ctx.restore()
    ellipse(ctx, 276, 4, 10, 80)
    fill(ctx, (0.6, 0.6, 0.6, 0.25))
    ctx.restore()
    # wind streaks
    for k in range(12):
        y = (k * 157) % (H * 0.7)
        x = W - ((t * 900 + k * 200) % (W + 400))
        ctx.move_to(x, y)
        ctx.line_to(x + 120, y)
        ctx.set_line_width(2)
        ctx.set_source_rgba(1, 1, 1, 0.35)
        ctx.stroke()


def sc_nzmap(ctx, t, o):
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, 0, H, [(0, hexc("2a1c14")), (1, hexc("120c08"))]))
    # table with a large hand-drawn map
    poly(ctx, [(W * 0.04, H * 0.3), (W * 0.96, H * 0.28), (W * 0.98, H * 0.86), (W * 0.02, H * 0.88)])
    fill(ctx, lin(0, H * 0.3, 0, H * 0.9, [(0, hexc("efe2c2")), (1, hexc("d8c49c"))]))
    rnd = np.random.default_rng(8)
    n = int(min(1, t * 0.25) * 26) + 4 if o.get("grow") else 30
    for k in range(n):
        x0, y0 = W * (0.06 + rnd.random() * 0.88), H * (0.31 + rnd.random() * 0.55)
        a = rnd.random() * TAU
        L = 80 + rnd.random() * 300
        ctx.move_to(x0, y0)
        ctx.line_to(x0 + L * math.cos(a), y0 + L * math.sin(a) * 0.6)
        ctx.set_line_width(2.5)
        ctx.set_source_rgba(0.35, 0.2, 0.12, 0.8)
        ctx.stroke()
    _nz_glyph(ctx, "hummingbird", W * 0.3, H * 0.48, 90, 1.0, 3, hexc("5a2a1a"))
    _nz_glyph(ctx, "monkey", W * 0.7, H * 0.62, 110, 1.0, 3, hexc("5a2a1a"))
    _nz_glyph(ctx, "spider", W * 0.36, H * 0.75, 70, 1.0, 3, hexc("5a2a1a"))
    # lamp glow and a pencil drawing
    glow(ctx, W * 0.5, H * 0.45, 600, hexc("ffd890"), 0.3)
    pxx, pyy = W * 0.6 + 80 * math.sin(t * 1.4), H * 0.5 + 30 * math.cos(t * 2.1)
    ctx.set_line_width(14)
    ctx.set_source_rgba(0.85, 0.65, 0.2, 1)
    ctx.move_to(pxx, pyy)
    ctx.line_to(pxx + 180, pyy - 180)
    ctx.stroke()
    ellipse(ctx, pxx + 200, pyy - 220, 60, 46)
    fill(ctx, hexc("e0aa80"))


SCENES_NZ = {"nzair": sc_nzair, "nzdesert": sc_nzdesert, "nzplane": sc_nzplane, "nzmap": sc_nzmap}




# ------------------------------------------------------------------ Guerreros de terracota (China)
TC_CLAY = (hexc("b8a48a"), hexc("8e7a62"), hexc("5e4e3e"))


def _tcsoldier(ctx, x, base, h, t=0.0, paint=0.0, kneel=False, k=0, light=1.0, detail=True):
    """A life-size terracotta warrior standing on (x, base), height h, facing the viewer."""
    c0, c1, c2 = TC_CLAY
    c0 = mix(c2, c0, light)
    c1 = mix(c2, c1, light)
    u = h / 100.0
    face_tints = (hexc("c8a890"), hexc("bca088"), hexc("c4a48c"))
    col_robe = mix(c1, hexc("2a6a4a") if k % 2 else hexc("7a2a3a"), paint)
    col_armor = mix(c0, hexc("3a2a2a"), paint * 0.8)
    col_trim = mix(c1, hexc("d0a040"), paint)
    col_skin = mix(face_tints[k % 3], hexc("e8b898"), paint * 0.7)
    col_pants = mix(c1, hexc("3a5a9a"), paint)
    ctx.save()
    ctx.translate(x, base)
    if kneel:
        ctx.translate(0, 0)
        ctx.scale(1, 0.72)
    # legs / boots
    for s_ in (-1, 1):
        rrect(ctx, s_ * 7 * u - 6 * u, -32 * u, 12 * u, 32 * u, 3 * u)
        fill(ctx, col_pants)
        rrect(ctx, s_ * 7 * u - 7 * u, -6 * u, 14 * u, 6 * u, 2 * u)
        fill(ctx, mix(c2, hexc("2a1e18"), paint))
    # robe skirt
    poly(ctx, [(-17 * u, -62 * u), (17 * u, -62 * u), (20 * u, -30 * u), (-20 * u, -30 * u)])
    fill(ctx, col_robe)
    # armour vest of small plates
    rrect(ctx, -16 * u, -80 * u, 32 * u, 26 * u, 4 * u)
    fill(ctx, col_armor)
    if detail:
        for r in range(4):
            for c in range(5):
                ctx.rectangle(-14 * u + c * 5.8 * u, -78 * u + r * 6 * u, 4.6 * u, 4.6 * u)
                fill(ctx, (*col_trim[:3], 0.45 if paint < 0.5 else 0.9))
    # arms
    for s_ in (-1, 1):
        ctx.set_line_width(8 * u)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_source_rgba(*col_robe[:3], 1)
        ctx.move_to(s_ * 15 * u, -76 * u)
        if s_ < 0:
            ctx.line_to(-19 * u, -56 * u)
            ctx.line_to(-12 * u, -50 * u)
        else:
            ctx.line_to(19 * u, -60 * u)
            ctx.line_to(17 * u, -48 * u)
        ctx.stroke()
        ellipse(ctx, (-11 if s_ < 0 else 17) * u, (-49 if s_ < 0 else -47) * u, 3 * u, 3 * u)
        fill(ctx, col_skin)
    # neck + head with top-knot
    ctx.rectangle(-4 * u, -86 * u, 8 * u, 7 * u)
    fill(ctx, col_skin)
    ellipse(ctx, 0, -93 * u, 8.5 * u, 10 * u)
    fill(ctx, col_skin)
    ellipse(ctx, 4 * u, -103 * u, 5 * u, 4 * u)
    fill(ctx, mix(c2, hexc("1a1410"), max(paint, 0.4)))
    ctx.arc(0, -96 * u, 8.6 * u, math.pi, TAU)
    fill(ctx, mix(c2, hexc("1a1410"), max(paint, 0.4)))
    if detail and h > 60:
        # calm, individual face: brows, almond eyes, nose, upturned moustache, ears
        lw = max(1.0, 1.0 * u)
        ctx.set_source_rgba(0.22, 0.15, 0.1, 0.85)
        for s_ in (-1, 1):
            ellipse(ctx, s_ * 8.6 * u, -92 * u, 1.6 * u, 3 * u)
            fill(ctx, mix(col_skin, (0, 0, 0, 1), 0.15))
            ctx.move_to(s_ * 1.8 * u, -97.5 * u)
            ctx.line_to(s_ * 6 * u, -98.3 * u - (k % 3) * 0.3 * u)
            ctx.set_line_width(lw * 1.3)
            ctx.set_source_rgba(0.22, 0.15, 0.1, 0.9)
            ctx.stroke()
            ellipse(ctx, s_ * 3.8 * u, -95 * u, 1.7 * u, 0.8 * u)
            fill(ctx, (0.18, 0.12, 0.08, 0.9))
        ctx.move_to(0, -95 * u)
        ctx.line_to(-0.8 * u, -90.5 * u)
        ctx.line_to(0.8 * u, -90.3 * u)
        ctx.set_line_width(lw * 0.8)
        ctx.set_source_rgba(0.3, 0.2, 0.14, 0.6)
        ctx.stroke()
        for s_ in (-1, 1):
            ctx.move_to(0, -89.2 * u)
            ctx.curve_to(s_ * 1.5 * u, -89.5 * u, s_ * 2.8 * u, -89.5 * u, s_ * 3.4 * u, -90.4 * u + (k % 2) * 0.3 * u)
        ctx.set_line_width(lw * 0.8)
        ctx.set_source_rgba(0.2, 0.14, 0.1, 0.9)
        ctx.stroke()
        ctx.move_to(-2 * u, -87 * u)
        ctx.line_to(2 * u, -87 * u)
        ctx.set_line_width(lw * 0.8)
        ctx.stroke()
    ctx.restore()


def sc_tcfield(ctx, t, o):
    hor = 0.4
    sky(ctx, hexc("6a8ab4"), hexc("e8dcc0"), H * hor)
    # Mount Li in the distance
    ctx.move_to(-40, H * hor)
    for j in range(10):
        ctx.line_to(-40 + j * (W + 80) / 9, H * hor - 70 - 120 * abs(math.sin(j * 0.9 + 0.5)))
    ctx.line_to(W + 40, H * hor + 20)
    ctx.close_path()
    fill(ctx, hexc("7a8a90"))
    ctx.rectangle(-20, H * hor, W + 40, H)
    fill(ctx, lin(0, H * hor, 0, H, [(0, hexc("c8aa78")), (1, hexc("8a6a42"))]))
    # cracked dry earth (drought)
    rnd = np.random.default_rng(7)
    for k in range(70):
        x, y = rnd.random() * W, H * (hor + 0.05 + rnd.random() ** 0.8 * 0.55)
        ctx.move_to(x, y)
        for j in range(3):
            x += rnd.normal(0, 30)
            y += rnd.normal(0, 8)
            ctx.line_to(x, y)
        ctx.set_line_width(2)
        ctx.set_source_rgba(0.35, 0.25, 0.15, 0.45)
        ctx.stroke()
    # persimmon trees with orange fruit
    for k, tx in enumerate((0.1, 0.84)):
        X, Y = W * tx, H * (hor + 0.08)
        ctx.set_line_width(14)
        ctx.set_source_rgba(0.3, 0.2, 0.14, 1)
        ctx.move_to(X, Y + 30)
        ctx.line_to(X + 6, Y - 90)
        ctx.stroke()
        for j in range(7):
            ellipse(ctx, X + 60 * math.cos(j * 0.9) + 4 * math.sin(t + j), Y - 120 + 30 * math.sin(j * 1.7), 50, 36)
            fill(ctx, hexc("5a7a3a"))
        for j in range(9):
            ctx.arc(X + 70 * math.cos(j * 1.3), Y - 120 + 40 * math.sin(j * 2.1), 8, 0, TAU)
            fill(ctx, hexc("f08a2a"))
    if o.get("well", True):
        # the well being dug: round shaft with a wooden windlass and a rope bucket going up and down
        cx, cy = W * 0.5, H * 0.72
        ellipse(ctx, cx, cy, 210, 60)
        fill(ctx, hexc("2a1a10"))
        ellipse(ctx, cx, cy + 6, 180, 44)
        fill(ctx, hexc("140c06"))
        for s_ in (-1, 1):
            ctx.set_line_width(14)
            ctx.set_source_rgba(0.45, 0.32, 0.2, 1)
            ctx.move_to(cx + s_ * 200, cy + 10)
            ctx.line_to(cx + s_ * 130, cy - 230)
            ctx.stroke()
        ctx.set_line_width(16)
        ctx.move_to(cx - 140, cy - 220)
        ctx.line_to(cx + 140, cy - 220)
        ctx.stroke()
        ph = 0.5 + 0.5 * math.sin(t * 1.2)
        ctx.set_line_width(4)
        ctx.set_source_rgba(0.85, 0.75, 0.5, 1)
        ctx.move_to(cx, cy - 220)
        ctx.line_to(cx, cy - 40 - ph * 120)
        ctx.stroke()
        rrect(ctx, cx - 30, cy - 70 - ph * 120, 60, 50, 8)
        fill(ctx, hexc("6a4a2a"))
        # crank handle turning
        a = t * 2.4
        ctx.set_line_width(8)
        ctx.set_source_rgba(0.3, 0.2, 0.12, 1)
        ctx.move_to(cx + 140, cy - 220)
        ctx.line_to(cx + 140 + 40 * math.cos(a), cy - 220 + 40 * math.sin(a))
        ctx.stroke()
        # heaps of dug soil
        for s_ in (-1, 1):
            ctx.move_to(cx + s_ * 230, cy + 40)
            ctx.curve_to(cx + s_ * 280, cy - 70, cx + s_ * 380, cy - 60, cx + s_ * 430, cy + 50)
            ctx.close_path()
            fill(ctx, hexc("a86a42"))
        # farmers (adults, 1970s jackets) working at the well
        _farmer70(ctx, cx + 260, cy + 120, 1.0, t, 0, pull=True)
        _farmer70(ctx, cx - 300, cy + 140, 1.05, t, 1, pull=False)
    if o.get("head"):
        # a terracotta head and broken pieces just brought up, lying on the soil
        hx, hy = W * 0.5, H * 0.88
        ellipse(ctx, hx, hy + 30, 220, 30)
        fill(ctx, (0, 0, 0, 0.25))
        _tcsoldier(ctx, hx, hy + 1338, 1600, t, detail=True, k=2)
        ctx.rectangle(0, hy + 20, W, H)
        fill(ctx, lin(0, hy, 0, H, [(0, hexc("9a6a42")), (1, hexc("6a4a2a"))]))
        for j in range(6):
            ctx.save()
            ctx.translate(W * (0.2 + j * 0.12), hy + 60 + (j % 2) * 30)
            ctx.rotate(j)
            poly(ctx, [(-40, -10), (10, -30), (44, 4), (0, 26), (-30, 16)])
            fill(ctx, TC_CLAY[1])
            ctx.restore()
        glow(ctx, hx, hy - 120, 200, (1, 0.95, 0.8), 0.12 + 0.06 * math.sin(t * 2))
    if o.get("arrows"):
        for j in range(10):
            x, y = W * (0.25 + (j * 0.07) % 0.5), H * (0.84 + (j % 3) * 0.04)
            ctx.save()
            ctx.translate(x, y)
            ctx.rotate(-0.4 + j * 0.3)
            poly(ctx, [(0, -24), (8, 0), (0, 6), (-8, 0)])
            fill(ctx, hexc("4a7a6a"))
            ctx.rectangle(-2, 6, 4, 30)
            fill(ctx, hexc("3a5a4a"))
            ctx.restore()
            if math.sin(t * 3 + j * 1.7) > 0.9:
                glow(ctx, x, y - 10, 30, (0.8, 1, 0.9), 0.7)


def _farmer70(ctx, x, y, s, t, k, pull=True):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    sw = math.sin(t * 2.4 + k)
    ctx.rotate(0.06 * sw)
    for dx in (-18, 6):
        rrect(ctx, dx, -80, 16, 80, 6)
        fill(ctx, hexc("2a2a30"))
    rrect(ctx, -32, -200, 64, 128, 16)
    fill(ctx, hexc("3a5a8a") if k % 2 == 0 else hexc("4a5a4a"))
    for j in range(4):
        ctx.arc(0, -186 + j * 28, 3, 0, TAU)
        fill(ctx, hexc("1a1a1a"))
    ellipse(ctx, 0, -226, 24, 27)
    fill(ctx, hexc("d8a880"))
    ctx.arc(0, -232, 25, math.pi, TAU)
    fill(ctx, hexc("2a3a5a") if k % 2 == 0 else hexc("1a1a1a"))
    ctx.rectangle(-28, -236, 60, 8)
    fill(ctx, hexc("2a3a5a") if k % 2 == 0 else hexc("1a1a1a"))
    ctx.set_line_width(14)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_source_rgba(*(hexc("3a5a8a") if k % 2 == 0 else hexc("4a5a4a"))[:3], 1)
    if pull:
        ctx.move_to(-26, -180)
        ctx.line_to(-70, -160 - 30 * sw)
        ctx.move_to(26, -180)
        ctx.line_to(-60, -150 - 30 * sw)
        ctx.stroke()
    else:
        # digging with a hoe
        ctx.move_to(20, -180)
        ctx.line_to(60, -120 + 20 * sw)
        ctx.stroke()
        ctx.set_line_width(7)
        ctx.set_source_rgba(0.45, 0.32, 0.2, 1)
        ctx.move_to(60, -120 + 20 * sw)
        ctx.line_to(110, 0)
        ctx.stroke()
        poly(ctx, [(100, -6), (140, 4), (110, 14)])
        fill(ctx, hexc("5a5a5a"))
    ctx.restore()


def sc_tcpit(ctx, t, o):
    """Oblique view down into the long pit: earth walls separating corridors, rows of warriors to the horizon."""
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, 0, H, [(0, hexc("3a2c22")), (1, hexc("6a5440"))]))
    # roof girders of the museum hall
    if o.get("hall"):
        for k in range(8):
            ctx.move_to(-40, H * 0.02 + k * 34)
            ctx.line_to(W + 40, H * 0.04 + k * 30)
            ctx.set_line_width(6)
            ctx.set_source_rgba(0.55, 0.5, 0.45, 0.6)
            ctx.stroke()
    vx, vy = W * 0.5, H * 0.18
    ncor = 5
    paint = o.get("paint", 0.0)
    if o.get("fade"):
        paint = max(0.0, 1.0 - t * 0.22)
    rows = 9
    for r in range(rows, -1, -1):
        f = (r + 1) / (rows + 1)
        y = vy + (H * 1.02 - vy) * (1 - f) ** 1.6 * 1.0
        sc = (y - vy) / (H - vy)
        if sc <= 0.02:
            continue
        # earth wall ridges between corridors
        for c in range(ncor + 1):
            xw = vx + (c - ncor / 2) * (W * 0.34) * sc * 1.3
            ctx.rectangle(xw - 26 * sc, y - 120 * sc, 52 * sc, 120 * sc)
            fill(ctx, mix(hexc("5a4632"), hexc("8a6a4a"), sc))
        for c in range(ncor):
            for j in range(2):
                xs = vx + (c - ncor / 2 + 0.33 + j * 0.34) * (W * 0.34) * sc * 1.3
                if -100 < xs < W + 100:
                    kk = r * 7 + c * 3 + j
                    _tcsoldier(ctx, xs, y, 230 * sc, t, paint=paint, k=kk, light=0.65 + 0.35 * sc,
                               kneel=(o.get("archer") and r == 1 and c == 2 and j == 0), detail=sc > 0.25)
    if o.get("dust"):
        for k in range(26):
            x = (k * 151 + t * 22 * (1 + k % 3)) % W
            y = (k * 233 + math.sin(t + k) * 40) % H
            ctx.arc(x, y, 2 + k % 3, 0, TAU)
            fill(ctx, (1, 0.92, 0.75, 0.3))
    if o.get("flash"):
        glow(ctx, W * 0.7, H * 0.6, 260, (1, 1, 1), 0.4 * max(0.0, math.sin(t * 3)) ** 8)


def sc_tcsoldier(ctx, t, o):
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, 0, H, [(0, hexc("2a2018")), (1, hexc("4a3a2c"))]))
    for k in range(6):
        y = H * (0.1 + k * 0.15)
        ctx.move_to(-20, y)
        for j in range(12):
            ctx.line_to(-20 + j * (W + 40) / 11, y + 10 * math.sin(j * 1.2 + k))
        ctx.set_line_width(4)
        ctx.set_source_rgba(0.9, 0.75, 0.5, 0.07)
        ctx.stroke()
    paint = o.get("paint", 0.0)
    if o.get("fade"):
        paint = max(0.0, 1.0 - t * 0.25)
    # neighbours behind, slightly blurred by darkness
    for k, x in enumerate((0.12, 0.88)):
        _tcsoldier(ctx, W * x, H * 0.92, H * 0.6, t, paint=paint * 0.6, k=k + 4, light=0.55)
    _tcsoldier(ctx, W * 0.5, H * 1.45, H * 1.15, t, paint=paint, k=o.get("k", 1), kneel=o.get("kneel", False))
    if o.get("weapon"):
        # bronze sword / crossbow trigger glinting
        ctx.save()
        ctx.translate(W * 0.75, H * 0.55)
        ctx.rotate(-0.5)
        rrect(ctx, -10, -320, 20, 380, 6)
        fill(ctx, hexc("8a7a3a"))
        poly(ctx, [(-10, -320), (10, -320), (0, -370)])
        fill(ctx, hexc("b0a050"))
        ctx.rectangle(-40, 40, 80, 14)
        fill(ctx, hexc("6a5a2a"))
        ctx.restore()
        ph = (t * 0.6) % 1.0
        glow(ctx, W * 0.75 + 140 - ph * 250, H * 0.55 - 260 + ph * 300, 50, (1, 1, 0.85), 0.8 * math.sin(ph * math.pi))
    # dust in torchlight
    for k in range(24):
        x = (k * 131 + t * 16 * (1 + k % 3)) % W
        y = (k * 211 + math.sin(t * 0.7 + k) * 40) % H
        ctx.arc(x, y, 2 + k % 3, 0, TAU)
        fill(ctx, (1, 0.9, 0.7, 0.22))


def sc_tcmound(ctx, t, o):
    hor = 0.55
    if o.get("night"):
        sky(ctx, hexc("0a1028"), hexc("2a2a4a"), H * hor)
        _stars(ctx, t, n=140, ymax=0.45)
    else:
        sky(ctx, hexc("5a80b0"), hexc("e4d8c0"), H * hor)
        clouds(ctx, t, 300, 4, (1, 1, 1, 0.6), 10, 0.9, 41.0)
    # the burial mound: a flattened, tree-covered pyramid
    ctx.move_to(W * 0.02, H * hor + 30)
    ctx.line_to(W * 0.3, H * hor - 260)
    ctx.line_to(W * 0.7, H * hor - 260)
    ctx.line_to(W * 0.98, H * hor + 30)
    ctx.close_path()
    fill(ctx, lin(0, H * hor - 260, 0, H * hor, [(0, hexc("4a6a3a") if not o.get("night") else hexc("1a2a1c")), (1, hexc("3a5030") if not o.get("night") else hexc("101a12"))]))
    rnd = np.random.default_rng(14)
    for k in range(120):
        f = rnd.random()
        yy = H * hor - 250 + f * 270
        half = W * (0.2 + 0.28 * f)
        xx = W * 0.5 + (rnd.random() * 2 - 1) * half
        ellipse(ctx, xx + 2 * math.sin(t + k), yy, 14, 20)
        fill(ctx, (hexc("2e4a26") if not o.get("night") else hexc("0c160e")))
    ctx.rectangle(-20, H * hor + 20, W + 40, H)
    fill(ctx, lin(0, H * hor, 0, H, [(0, hexc("b49a6a") if not o.get("night") else hexc("2a2622")), (1, hexc("7a5e3a") if not o.get("night") else hexc("141210"))]))
    if o.get("scan"):
        # cut-away: the buried chamber outlined below the mound, scanner waves descending
        poly(ctx, [(W * 0.32, H * 0.72), (W * 0.68, H * 0.72), (W * 0.64, H * 0.86), (W * 0.36, H * 0.86)])
        ctx.set_line_width(5)
        ctx.set_source_rgba(0.4, 0.95, 1, 0.5 + 0.3 * math.sin(t * 3))
        ctx.stroke()
        ctx.rectangle(W * 0.44, H * 0.75, W * 0.12, H * 0.07)
        ctx.stroke()
        for k in range(4):
            ph = (t * 0.7 + k / 4) % 1.0
            ellipse(ctx, W * 0.5, H * hor + ph * H * 0.32, 80 + ph * 300, 20 + ph * 50)
            ctx.set_line_width(3)
            ctx.set_source_rgba(0.4, 0.95, 1, 0.6 * (1 - ph))
            ctx.stroke()
    if o.get("mercury"):
        # soil samples with a meter showing high readings
        rrect(ctx, W * 0.6, H * 0.76, 300, 180, 14)
        fill(ctx, hexc("2a2e34"))
        rrect(ctx, W * 0.6 + 20, H * 0.76 + 20, 260, 90, 6)
        fill(ctx, hexc("0a1a10"))
        v = min(1.0, t * 0.4)
        _text(ctx, "Hg", W * 0.6 + 34, H * 0.76 + 84, 54, (0.4, 1, 0.6, 1), font="DejaVu Sans", bold=True)
        ctx.rectangle(W * 0.6 + 120, H * 0.76 + 46, 140 * v, 30)
        fill(ctx, (1, 0.35 + 0.3 * (1 - v), 0.2, 1))
        _farmer70(ctx, W * 0.42, H * 0.98, 1.0, t, 2, pull=False)
    # a path with visitors walking toward the mound (small, adults)
    for k in range(5):
        ph = (t * 0.04 + k * 0.2) % 1.0
        x = W * (0.1 + ph * 0.25)
        y = H * (0.95 - ph * 0.3)
        s = 0.5 - ph * 0.3
        rrect(ctx, x - 16 * s, y - 90 * s, 32 * s, 90 * s, 10 * s)
        fill(ctx, hexc("3a4a6a") if k % 2 else hexc("6a3a3a"))
        ellipse(ctx, x, y - 104 * s, 13 * s, 15 * s)
        fill(ctx, hexc("d8a880"))


def sc_tctomb(ctx, t, o):
    """Imagined interior of the emperor's tomb, as the ancient chronicle described it."""
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, 0, H, [(0, hexc("0a0a1a")), (1, hexc("1a1410"))]))
    # ceiling with pearls as stars
    for k in range(120):
        x, y = (k * 97) % W, (k * 61) % int(H * 0.3)
        tw = 0.5 + 0.5 * math.sin(t * 2 + k)
        ctx.arc(x, y, 2 + tw * 2, 0, TAU)
        fill(ctx, (1, 0.95, 0.85, 0.4 + 0.5 * tw))
    # palace hall silhouettes
    for k in range(5):
        x = W * (0.1 + k * 0.2)
        rrect(ctx, x - 40, H * 0.32, 80, H * 0.35, 6)
        fill(ctx, hexc("4a2a1a"))
        poly(ctx, [(x - 90, H * 0.34), (x, H * 0.27), (x + 90, H * 0.34)])
        fill(ctx, hexc("6a3a1a"))
    glow(ctx, W * 0.5, H * 0.45, 500, hexc("ffb060"), 0.22 + 0.05 * math.sin(t * 9))
    # rivers of mercury: shimmering silver bands
    for k in range(3):
        y0 = H * (0.7 + k * 0.08)
        ctx.move_to(-20, y0)
        for j in range(30):
            x = -20 + j * (W + 40) / 29
            ctx.line_to(x, y0 + 14 * math.sin(j * 0.6 + t * 1.5 + k))
        ctx.line_to(W + 20, y0 + 60)
        ctx.line_to(-20, y0 + 60)
        ctx.close_path()
        fill(ctx, lin(0, y0 - 14, 0, y0 + 60, [(0, hexc("e8eef4")), (0.4, hexc("9aa4b0")), (1, hexc("4a5460"))]))
        for j in range(8):
            ph = (t * 0.3 + j / 8 + k * 0.1) % 1.0
            glow(ctx, ph * W, y0 + 10, 30, (1, 1, 1), 0.6)
    if o.get("crossbows"):
        # crossbows set as traps, aimed at the entrance
        for k in range(4):
            x, y = W * (0.12 + k * 0.25), H * 0.6
            ctx.save()
            ctx.translate(x, y)
            rrect(ctx, -60, -6, 120, 12, 4)
            fill(ctx, hexc("5a3a1a"))
            ctx.move_to(-30, -50)
            ctx.curve_to(10, -40, 10, 40, -30, 50)
            ctx.set_line_width(8)
            ctx.set_source_rgba(0.35, 0.25, 0.12, 1)
            ctx.stroke()
            poly(ctx, [(60, 0), (90, -8), (90, 8)])
            fill(ctx, hexc("8a7a3a"))
            ctx.restore()


def sc_tcscroll(ctx, t, o):
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, 0, H, [(0, hexc("1a1008")), (1, hexc("0a0604"))]))
    fl = 0.85 + 0.1 * math.sin(t * 9)
    glow(ctx, W * 0.22, H * 0.46, 600, hexc("ffb050"), 0.35 * fl)
    # oil lamp
    ellipse(ctx, W * 0.22, H * 0.52, 60, 20)
    fill(ctx, hexc("6a4a2a"))
    ctx.move_to(W * 0.22 - 10, H * 0.5)
    ctx.curve_to(W * 0.22 - 14, H * 0.47, W * 0.22 + 4 * math.sin(t * 6), H * 0.45, W * 0.22, H * 0.44)
    ctx.curve_to(W * 0.22 + 14, H * 0.47, W * 0.22 + 10, H * 0.49, W * 0.22 + 10, H * 0.5)
    fill(ctx, (1, 0.7, 0.3, 0.95))
    # bamboo-slip book unrolled on the table
    ctx.rectangle(0, H * 0.55, W, H)
    fill(ctx, hexc("3a2414"))
    n = 16
    for k in range(n):
        x = W * 0.18 + k * (W * 0.7 / n)
        ctx.rectangle(x, H * 0.58, W * 0.7 / n - 6, H * 0.3)
        fill(ctx, mix(hexc("d8c088"), hexc("b8a068"), (k % 3) / 3))
        # columns of characters (abstract strokes), appear one by one
        shown = int(t * 3) % (n + 6)
        if k < shown:
            for j in range(9):
                yy = H * 0.6 + j * 34
                ctx.move_to(x + 8, yy + (j % 2) * 4)
                ctx.line_to(x + W * 0.7 / n - 16, yy + 6)
                ctx.move_to(x + 16, yy - 6)
                ctx.line_to(x + 14 + (j % 3) * 4, yy + 14)
                ctx.set_line_width(3)
                ctx.set_source_rgba(0.12, 0.08, 0.05, 0.85)
                ctx.stroke()
    # brush held by a hand
    bx, by = W * 0.72 + 30 * math.sin(t * 1.4), H * 0.62 + 20 * math.cos(t * 2.2)
    ctx.set_line_width(12)
    ctx.set_source_rgba(0.55, 0.4, 0.2, 1)
    ctx.move_to(bx, by)
    ctx.line_to(bx + 120, by - 200)
    ctx.stroke()
    poly(ctx, [(bx - 6, by - 4), (bx + 6, by + 4), (bx - 4, by + 26)])
    fill(ctx, hexc("1a1a1a"))
    ellipse(ctx, bx + 130, by - 220, 50, 36)
    fill(ctx, hexc("d8a880"))
    ctx.set_line_width(70)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_source_rgba(*hexc("7a2a2a")[:3], 1)
    ctx.move_to(bx + 160, by - 230)
    ctx.line_to(W + 100, by - 400)
    ctx.stroke()


SCENES_TC = {"tcfield": sc_tcfield, "tcpit": sc_tcpit, "tcsoldier": sc_tcsoldier, "tcmound": sc_tcmound,
             "tctomb": sc_tctomb, "tcscroll": sc_tcscroll}




# ------------------------------------------------------------------ Stonehenge (Inglaterra)
SH_SARSEN = (hexc("b4ae9c"), hexc("8a8474"), hexc("5a564c"))
SH_BLUE = (hexc("7a8494"), hexc("5a6474"), hexc("3a4250"))

GB_COAST = [(-5.7, 50.05), (-4.2, 50.35), (-3.0, 50.7), (-1.3, 50.6), (0.3, 50.75), (1.4, 51.15), (0.9, 51.4), (1.75, 52.5),
            (1.7, 52.75), (0.3, 53.1), (-0.2, 53.6), (-1.0, 54.5), (-1.6, 55.3), (-2.0, 55.8), (-2.6, 56.1), (-2.8, 56.5),
            (-2.0, 57.2), (-1.8, 57.6), (-3.0, 57.7), (-4.0, 57.6), (-3.1, 58.6), (-5.0, 58.6), (-5.3, 58.3), (-5.7, 57.5),
            (-5.6, 56.5), (-6.2, 56.3), (-5.6, 55.4), (-5.0, 55.0), (-4.8, 54.8), (-3.5, 54.9), (-3.3, 54.5), (-3.0, 54.0),
            (-3.0, 53.4), (-4.6, 53.3), (-4.2, 53.0), (-4.7, 52.8), (-4.1, 52.4), (-4.6, 52.1), (-5.3, 51.9), (-5.0, 51.6),
            (-4.2, 51.6), (-3.2, 51.4), (-3.0, 51.2), (-4.2, 51.2), (-5.0, 50.6)]
SH_PLACES = {"stonehenge": (-1.83, 51.18), "preseli": (-4.73, 51.97), "scotland": (-3.4, 58.1), "westwoods": (-1.66, 51.4)}


def _gb_xy(lon, lat):
    s = H * 0.66 / (9.2 * 111)
    x = W * 0.5 + (lon + 2.3) * 111 * 0.62 * s
    y = H * 0.2 + (58.9 - lat) * 111 * s
    return x, y


def _stone(ctx, x, base, w, h, col, lean=0.0, k=0):
    c0, c1, c2 = col
    tilt = lean * h
    poly(ctx, [(x - w / 2, base), (x - w / 2 * 0.92 + tilt, base - h), (x + w / 2 * 0.9 + tilt, base - h * 1.02), (x + w / 2, base)])
    fill(ctx, lin(x - w / 2, 0, x + w / 2, 0, [(0, c1), (0.4, c0), (1, c2)]))
    rnd = np.random.default_rng(k + 5)
    for j in range(3):
        yy = base - h * (0.2 + 0.25 * j + 0.1 * rnd.random())
        ctx.move_to(x - w * 0.3, yy)
        ctx.line_to(x + w * (0.1 + 0.2 * rnd.random()), yy + 6 * rnd.normal())
        ctx.set_line_width(max(1.0, w * 0.03))
        ctx.set_source_rgba(*c2[:3], 0.5)
        ctx.stroke()
    for j in range(4):
        ellipse(ctx, x + rnd.normal(0, w * 0.2), base - rnd.random() * h, w * 0.08, w * 0.05)
        fill(ctx, (0.55, 0.62, 0.45, 0.35))


def _stonehenge(ctx, cx, cy, rx, ry, t, hgt, light=1.0, ruined=True):
    """Sarsen circle with lintels, inner trilithons and bluestones, drawn back to front."""
    sar = tuple(mix(SH_SARSEN[2], c, light) for c in SH_SARSEN)
    blu = tuple(mix(SH_BLUE[2], c, light) for c in SH_BLUE)
    items = []
    n = 30
    for k in range(n):
        a = k / n * TAU
        if ruined and (k in (4, 5, 11, 17, 18, 19, 23, 26) or (math.sin(a) > 0.35 and k % 2 == 0)):
            continue
        x, y = cx + rx * math.cos(a), cy + ry * math.sin(a)
        items.append((y, "s", x, k, a))
    for k in range(5):
        a = math.pi * (0.15 + k * 0.175) + math.pi
        x, y = cx + rx * 0.55 * math.cos(a), cy + ry * 0.45 * math.sin(a) - ry * 0.05
        items.append((y, "t", x, k, a))
    for k in range(18):
        a = k / 18 * TAU + 0.1
        x, y = cx + rx * 0.78 * math.cos(a), cy + ry * 0.78 * math.sin(a)
        items.append((y + 0.1, "b", x, k, a))
    items.sort()
    prev = None
    for y, kind, x, k, a in items:
        sc = 0.75 + 0.25 * (y - (cy - ry)) / (2 * ry)
        if kind == "s":
            w, h = hgt * 0.33 * sc, hgt * sc
            _stone(ctx, x, y, w, h, sar, k=k)
            if prev is not None and k - prev[3] == 1 and k % 3 != 0:
                px, py = prev[2], prev[0]
                ps = 0.75 + 0.25 * (py - (cy - ry)) / (2 * ry)
                poly(ctx, [(px - w * 0.3, py - hgt * ps - 4), (x + w * 0.3, y - h - 4), (x + w * 0.3, y - h - hgt * 0.16 * sc), (px - w * 0.3, py - hgt * ps - hgt * 0.16 * ps)])
                fill(ctx, lin(0, y - h - hgt * 0.16, 0, y - h, [(0, sar[0]), (1, sar[1])]))
            prev = (y, kind, x, k)
        elif kind == "t":
            th = hgt * (1.25 + 0.15 * (k == 2)) * sc
            w = hgt * 0.32 * sc
            for s_ in (-1, 1):
                _stone(ctx, x + s_ * w * 0.55, y, w, th, sar, k=k * 3 + s_)
            if k != 3:
                rrect(ctx, x - w * 1.15, y - th - hgt * 0.17 * sc, w * 2.3, hgt * 0.18 * sc, 4)
                fill(ctx, lin(0, y - th - hgt * 0.17, 0, y - th, [(0, sar[0]), (1, sar[1])]))
        else:
            _stone(ctx, x, y, hgt * 0.14 * sc, hgt * 0.5 * sc, blu, lean=0.03 * math.sin(k), k=k + 40)


def _sh_land(ctx, t, o, hor=0.5):
    if o.get("night"):
        sky(ctx, hexc("0a1028"), hexc("2a2a4a"), H * hor)
        _stars(ctx, t, n=160, ymax=hor * 0.9)
    elif o.get("sunrise"):
        sky(ctx, hexc("3a3a6a"), hexc("ffb070"), H * hor)
        sy = H * hor - 10 - min(140, t * 18)
        glow(ctx, W * 0.5, sy, 520, hexc("ffd890"), 0.85)
        ctx.arc(W * 0.5, sy, 52, 0, TAU)
        fill(ctx, hexc("fff2c0"))
    else:
        sky(ctx, hexc("4a6a94"), hexc("d8dce0"), H * hor)
        clouds(ctx, t, 300, 5, (1, 1, 1, 0.65), 12, 0.9, 61.0)
    ctx.move_to(-40, H * hor + 10)
    for j in range(10):
        ctx.line_to(-40 + j * (W + 80) / 9, H * hor - 18 * abs(math.sin(j * 1.1)))
    ctx.line_to(W + 40, H * hor + 30)
    ctx.line_to(-40, H * hor + 30)
    ctx.close_path()
    fill(ctx, hexc("5a7048") if not o.get("night") else hexc("1a2418"))
    ctx.rectangle(-20, H * hor + 20, W + 40, H)
    gc = (hexc("7a9a52"), hexc("4a6a32")) if not o.get("night") else (hexc("1e2a1a"), hexc("0e140c"))
    if o.get("sunrise"):
        gc = (hexc("7a7a48"), hexc("3a4a2a"))
    fill(ctx, lin(0, H * hor, 0, H, [(0, gc[0]), (1, gc[1])]))
    for k in range(80):
        x = (k * 137) % W
        y = H * hor + 40 + ((k * 89) % 100) / 100 * (H * (1 - hor) - 40)
        ctx.move_to(x, y)
        ctx.line_to(x + 4 + 5 * math.sin(t * 1.5 + k), y - 14 - (y - H * hor) * 0.03)
        ctx.set_line_width(2)
        ctx.set_source_rgba(0.85, 0.9, 0.6, 0.35)
        ctx.stroke()


def sc_shplain(ctx, t, o):
    hor = 0.5
    _sh_land(ctx, t, o, hor)
    light = 0.45 if o.get("night") else (0.75 if o.get("sunrise") else 1.0)
    if o.get("sunrise"):
        # long shadows and a beam of light along the axis
        poly(ctx, [(W * 0.47, H * hor), (W * 0.53, H * hor), (W * 0.8, H), (W * 0.2, H)])
        fill(ctx, (1, 0.85, 0.55, 0.18 + 0.05 * math.sin(t)))
    _stonehenge(ctx, W * 0.5, H * 0.64, W * 0.42, H * 0.1, t, H * 0.15, light=light)
    if o.get("crowd"):
        for k in range(26):
            x = W * (0.03 + (k * 0.37) % 0.94)
            y = H * (0.8 + (k % 4) * 0.04)
            s = 0.6 + (y - H * 0.8) / H * 3
            bob = 3 * math.sin(t * 2 + k)
            rrect(ctx, x - 16 * s, y - 90 * s + bob, 32 * s, 90 * s, 10 * s)
            fill(ctx, (hexc("3a3a4a"), hexc("6a3a3a"), hexc("3a5a6a"), hexc("5a5a3a"))[k % 4])
            ellipse(ctx, x, y - 104 * s + bob, 13 * s, 15 * s)
            fill(ctx, hexc("1a1a1a") if o.get("sunrise") else hexc("d8b090"))
            if k % 5 == 0:
                ctx.set_line_width(5 * s)
                ctx.set_source_rgba(0.1, 0.1, 0.1, 1)
                ctx.move_to(x + 10 * s, y - 80 * s + bob)
                ctx.line_to(x + 26 * s, y - 140 * s + bob - 10 * math.sin(t * 2 + k))
                ctx.stroke()
    if o.get("birds", True):
        for k in range(5):
            bx = (t * 40 + k * 230) % (W + 200) - 100
            by = H * (0.2 + 0.03 * k) + 10 * math.sin(t * 2 + k)
            ctx.move_to(bx - 14, by)
            ctx.line_to(bx, by + 6 * math.sin(t * 8 + k))
            ctx.line_to(bx + 14, by)
            ctx.set_line_width(3)
            ctx.set_source_rgba(0.15, 0.15, 0.2, 0.8)
            ctx.stroke()


def sc_shclose(ctx, t, o):
    sky(ctx, hexc("5a7aa4"), hexc("d8dce0"), H * 0.6)
    clouds(ctx, t, 300, 4, (1, 1, 1, 0.6), 14, 0.9, 63.0)
    ctx.rectangle(0, H * 0.82, W, H)
    fill(ctx, lin(0, H * 0.82, 0, H, [(0, hexc("6a8a4a")), (1, hexc("3a5a2a"))]))
    # a big sarsen on the left, a bluestone in front
    _stone(ctx, W * 0.2, H * 0.9, W * 0.5, H * 0.78, SH_SARSEN, k=3)
    _stone(ctx, W * 0.7, H * 0.95, W * 0.26, H * 0.44, SH_BLUE, k=8)
    if o.get("sample"):
        # hammer tapping the bluestone, chips flying
        a = -0.5 + 0.5 * max(0.0, math.sin(t * 5))
        ctx.save()
        ctx.translate(W * 0.95, H * 0.7)
        ctx.rotate(a)
        rrect(ctx, -12, -240, 24, 240, 8)
        fill(ctx, hexc("7a5a3a"))
        rrect(ctx, -60, -260, 120, 40, 6)
        fill(ctx, hexc("4a4a50"))
        ctx.restore()
        for k in range(6):
            ph = (t * 1.3 + k / 6) % 1.0
            x = W * 0.8 - ph * 200 + k * 10
            y = H * 0.62 - 150 * ph * (1 - ph) * 3 + ph * 120
            poly(ctx, [(x, y), (x + 8, y - 6), (x + 12, y + 4)])
            fill(ctx, (0.5, 0.56, 0.65, 1 - ph))
    if o.get("lichen", True):
        for k in range(12):
            ellipse(ctx, W * (0.1 + (k * 0.07) % 0.25), H * (0.3 + (k * 0.11) % 0.5), 20, 12)
            fill(ctx, (0.75, 0.8, 0.45, 0.35))


def sc_shmap(ctx, t, o):
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, 0, H, [(0, hexc("1a3a5a")), (1, hexc("0e2236"))]))
    for k in range(10):
        y = H * (0.1 + k * 0.09)
        ctx.move_to(0, y)
        for j in range(20):
            ctx.line_to(j * W / 19, y + 6 * math.sin(j * 0.8 + t * 1.2 + k))
        ctx.set_line_width(2)
        ctx.set_source_rgba(1, 1, 1, 0.06)
        ctx.stroke()
    pts = [_gb_xy(*p) for p in GB_COAST]
    ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)
    ctx.close_path()
    fill(ctx, lin(0, H * 0.2, 0, H * 0.9, [(0, hexc("6a8a5a")), (1, hexc("8aa06a"))]))
    ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)
    ctx.close_path()
    ctx.set_line_width(4)
    ctx.set_source_rgba(0.95, 0.95, 0.85, 0.8)
    ctx.stroke()
    sx, sy = _gb_xy(*SH_PLACES["stonehenge"])
    pul = 0.5 + 0.5 * math.sin(t * 4)
    glow(ctx, sx, sy, 50 + 10 * pul, hexc("ffd070"), 0.7)
    ctx.arc(sx, sy, 12, 0, TAU)
    fill(ctx, hexc("ffffff"))
    _text(ctx, "Stonehenge", sx + 24, sy + 14, 40, (1, 1, 1, 1), font="DejaVu Sans", bold=True)
    for key, label, km, col in (("preseli", "Gales", "225 km", hexc("7ac8ff")), ("scotland", "Escocia", "700 km", hexc("ff9a6a")),
                                ("westwoods", "", "25 km", hexc("ffe08a"))):
        if o.get("route") not in (key, "all") and not (key == "westwoods" and o.get("route") == "sarsen"):
            continue
        px, py = _gb_xy(*SH_PLACES[key])
        r = min(1.0, t * 0.5)
        ex, ey = sx + (px - sx) * r, sy + (py - sy) * r
        ctx.set_dash([18, 12], -t * 40)
        ctx.move_to(sx, sy)
        ctx.line_to(ex, ey)
        ctx.set_line_width(7)
        ctx.set_source_rgba(*col[:3], 1)
        ctx.stroke()
        ctx.set_dash([])
        ctx.arc(px, py, 14, 0, TAU)
        fill(ctx, col)
        if r >= 1.0:
            if label:
                _text(ctx, label, px - 200 if key == "preseli" else px + 24, py - 20, 44, (*col[:3], 1), font="DejaVu Sans", bold=True)
            _text(ctx, km, (px + sx) / 2 + 20, (py + sy) / 2 - 10, 46, (1, 1, 1, 1), font="DejaVu Sans", bold=True)
    # a small moving stone icon along the route
    if o.get("route") in ("preseli", "scotland"):
        px, py = _gb_xy(*SH_PLACES[o["route"]])
        ph = (t * 0.25) % 1.0
        x, y = px + (sx - px) * ph, py + (sy - py) * ph
        rrect(ctx, x - 14, y - 22, 28, 44, 6)
        fill(ctx, hexc("c8c8d0"))


def sc_shpreseli(ctx, t, o):
    hor = 0.48
    sky(ctx, hexc("5a6a84"), hexc("c8ccd0"), H * hor)
    clouds(ctx, t, 320, 6, (0.95, 0.95, 0.98, 0.75), 20, 0.9, 71.0)
    # rolling Welsh hills
    for k, (c, amp, base) in enumerate(((hexc("6a7a6a"), 120, 0), (hexc("5a6a4a"), 80, 30))):
        ctx.move_to(-40, H * hor + base)
        for j in range(12):
            ctx.line_to(-40 + j * (W + 80) / 11, H * hor + base - amp * (0.5 + 0.5 * math.sin(j * 0.9 + k * 2)))
        ctx.line_to(W + 40, H * hor + 60)
        ctx.line_to(-40, H * hor + 60)
        ctx.close_path()
        fill(ctx, c)
    ctx.rectangle(-20, H * hor + 50, W + 40, H)
    fill(ctx, lin(0, H * hor, 0, H, [(0, hexc("6a7a42")), (1, hexc("3a4a28"))]))
    # heather patches
    for k in range(40):
        ellipse(ctx, (k * 173) % W, H * hor + 80 + (k * 71) % int(H * 0.45), 40, 14)
        fill(ctx, (0.55, 0.35, 0.5, 0.35))
    # the rocky outcrop made of natural stone pillars
    base = H * 0.78
    for k in range(9):
        x = W * (0.15 + k * 0.085)
        hgt = H * (0.2 + 0.08 * math.sin(k * 1.7) + (0.06 if 2 < k < 7 else 0))
        _stone(ctx, x, base + (k % 2) * 10, W * 0.08, hgt, SH_BLUE, lean=0.02 * (k - 4) / 4, k=k + 60)
    if o.get("quarry"):
        # a pillar being levered out with wooden wedges; people pulling ropes (Neolithic, adults)
        lev = 0.06 * (0.5 + 0.5 * math.sin(t * 1.5))
        ctx.save()
        ctx.translate(W * 0.75, base + 20)
        ctx.rotate(-0.2 - lev)
        _stone(ctx, 0, 0, W * 0.08, H * 0.26, SH_BLUE, k=77)
        ctx.restore()
        for k in range(3):
            poly(ctx, [(W * 0.71 + k * 14, base + 10), (W * 0.72 + k * 14, base - 40), (W * 0.73 + k * 14, base + 10)])
            fill(ctx, hexc("8a6a3a"))
        for k in range(4):
            _neolithic(ctx, W * (0.92 - k * 0.06), H * 0.93, 0.9, t, k, pull=True)
        ctx.set_line_width(5)
        ctx.set_source_rgba(0.75, 0.62, 0.4, 1)
        ctx.move_to(W * 0.77, base - H * 0.2)
        ctx.line_to(W * 0.98, H * 0.93 - 150)
        ctx.stroke()
        glow(ctx, W * 0.3, H * 0.9, 120, hexc("ff8a3a"), 0.4 + 0.1 * math.sin(t * 9))


def _neolithic(ctx, x, y, s, t, k, pull=False):
    ctx.save()
    ctx.translate(x, y)
    ctx.scale(s, s)
    sw = math.sin(t * 2.5 + k * 1.3)
    ctx.rotate((-0.25 if pull else 0) + 0.05 * sw)
    for dx in (-18, 6):
        rrect(ctx, dx, -80, 14, 80, 6)
        fill(ctx, hexc("b8865a"))
    poly(ctx, [(-34, -200), (34, -200), (40, -70), (-40, -70)])
    fill(ctx, (hexc("8a6a42"), hexc("6a5a3a"), hexc("9a7a4a"))[k % 3])
    ctx.move_to(-34, -150)
    ctx.line_to(34, -140)
    ctx.set_line_width(5)
    ctx.set_source_rgba(0.35, 0.25, 0.15, 1)
    ctx.stroke()
    ellipse(ctx, 0, -226, 24, 27)
    fill(ctx, hexc("c8946a"))
    ctx.arc(0, -232, 26, math.pi * 0.9, TAU + 0.1)
    fill(ctx, hexc("3a2a1a"))
    ctx.set_line_width(13)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_source_rgba(0.75, 0.52, 0.36, 1)
    ctx.move_to(-20, -185)
    ctx.line_to(-80, -170 - 20 * sw)
    ctx.move_to(20, -185)
    ctx.line_to(-70, -160 - 20 * sw)
    ctx.stroke()
    ctx.restore()


def sc_shsledge(ctx, t, o):
    hor = 0.48
    _sh_land(ctx, t, o, hor)
    # timber rails laid on the ground in perspective, the sledge with a stone sliding along
    off = (t * 30) % 90
    for k in range(-2, 16):
        x = k * 90 - off
        poly(ctx, [(x, H * 0.79), (x + 40, H * 0.79), (x + 60, H * 0.87), (x + 20, H * 0.87)])
        fill(ctx, hexc("6a4a2a"))
    for yy in (0.8, 0.855):
        ctx.move_to(-20, H * yy)
        ctx.line_to(W + 20, H * yy - 10)
        ctx.set_line_width(16)
        ctx.set_source_rgba(0.55, 0.4, 0.25, 1)
        ctx.stroke()
    sx = W * 0.32 + 10 * math.sin(t * 0.5)
    rrect(ctx, sx - 200, H * 0.76, 400, 40, 10)
    fill(ctx, hexc("7a5a36"))
    ctx.save()
    ctx.translate(sx, H * 0.76 - 52)
    ctx.rotate(math.pi / 2)
    _stone(ctx, 0, 180, 110, 360, SH_BLUE, k=88)
    ctx.restore()
    ctx.set_line_width(6)
    ctx.set_source_rgba(0.8, 0.68, 0.45, 1)
    for k in range(3):
        ctx.move_to(sx + 200, H * 0.77 + k * 10)
        ctx.line_to(W * 0.98, H * 0.74 + k * 30)
    ctx.stroke()
    n = o.get("people", 6)
    for k in range(n):
        _neolithic(ctx, W * (0.6 + k * 0.07), H * (0.95 - (k % 2) * 0.03), 0.95, t, k, pull=True)


def sc_shfeast(ctx, t, o):
    sky(ctx, hexc("060814"), hexc("1a1426"), H * 0.52)
    _stars(ctx, t, n=150, ymax=0.45)
    ctx.rectangle(0, H * 0.5, W, H)
    fill(ctx, lin(0, H * 0.5, 0, H, [(0, hexc("1a2014")), (1, hexc("0a0c08"))]))
    _stonehenge(ctx, W * 0.5, H * 0.56, W * 0.32, H * 0.035, t, H * 0.09, light=0.35)
    fl = 0.8 + 0.15 * math.sin(t * 11) + 0.08 * math.sin(t * 27)
    fx, fy = W * 0.5, H * 0.82
    glow(ctx, fx, fy - 60, 800, hexc("ff8a2a"), 0.35 * fl)
    # timber houses of the nearby village
    for k, x in enumerate((0.1, 0.88)):
        poly(ctx, [(W * x - 90, H * 0.7), (W * x, H * 0.6), (W * x + 90, H * 0.7)])
        fill(ctx, hexc("3a2a18"))
        ctx.rectangle(W * x - 70, H * 0.7, 140, 70)
        fill(ctx, hexc("2a1e12"))
    for k, (x, s) in enumerate(((0.22, 0.95), (0.36, 0.85), (0.64, 0.85), (0.78, 0.95))):
        ctx.save()
        ctx.translate(W * x, H * 0.88)
        ctx.scale(s, s)
        ctx.rotate(0.04 * math.sin(t * 1.3 + k))
        rrect(ctx, -38, -200, 76, 200, 26)
        fill(ctx, hexc("1a100a"))
        ellipse(ctx, 0, -226, 26, 30)
        fill(ctx, hexc("1a100a"))
        ctx.restore()
    for k in range(7):
        ph = t * 3 + k
        hh = 110 + 40 * math.sin(ph * 1.7)
        x = fx - 60 + k * 20
        ctx.move_to(x - 26, fy)
        ctx.curve_to(x - 30, fy - hh * 0.5, x + 10 * math.sin(ph), fy - hh * 0.8, x + 4 * math.sin(ph * 1.3), fy - hh)
        ctx.curve_to(x + 20, fy - hh * 0.6, x + 26, fy - hh * 0.3, x + 26, fy)
        ctx.close_path()
        fill(ctx, (1, 0.45 + 0.1 * (k % 3), 0.1, 0.8))
    # pig roasting on a spit, turning
    ctx.set_line_width(6)
    ctx.set_source_rgba(0.3, 0.2, 0.1, 1)
    ctx.move_to(fx - 200, fy - 150)
    ctx.line_to(fx + 200, fy - 150)
    ctx.stroke()
    ctx.save()
    ctx.translate(fx, fy - 150)
    ctx.rotate(0.15 * math.sin(t * 1.5))
    ellipse(ctx, 0, 0, 120, 50)
    fill(ctx, hexc("8a3a1a"))
    ellipse(ctx, 110, -10, 34, 26)
    fill(ctx, hexc("7a321a"))
    ctx.restore()
    for k in range(24):
        ph = (t * 0.6 + k / 24) % 1.0
        ctx.arc(fx + 80 * math.sin(k * 2.7 + ph * 3), fy - 60 - ph * 700, 3, 0, TAU)
        fill(ctx, (1, 0.75, 0.3, 1 - ph))


SCENES_SH = {"shplain": sc_shplain, "shclose": sc_shclose, "shmap": sc_shmap, "shpreseli": sc_shpreseli,
             "shsledge": sc_shsledge, "shfeast": sc_shfeast}




# ------------------------------------------------------------------ Mapa de Piri Reis (Estambul)
PR_PARCH = (hexc("e8d2a0"), hexc("c8a870"), hexc("8a6a3a"))

# simplified coastlines in map-unit coords (0..1 across the surviving fragment)
PR_SA = [(0.05, 0.02), (0.16, 0.06), (0.24, 0.14), (0.34, 0.2), (0.42, 0.3), (0.46, 0.38), (0.44, 0.46), (0.4, 0.54),
         (0.36, 0.62), (0.34, 0.7), (0.38, 0.78), (0.5, 0.84), (0.66, 0.88), (0.82, 0.9), (0.96, 0.92), (0.96, 1.0), (0.0, 1.0), (0.0, 0.02)]
PR_AF = [(1.0, 0.18), (0.9, 0.2), (0.84, 0.28), (0.82, 0.36), (0.86, 0.44), (0.9, 0.5), (0.92, 0.6), (1.0, 0.64)]
PR_EU = [(1.0, 0.0), (0.88, 0.02), (0.84, 0.08), (0.88, 0.12), (1.0, 0.12)]
PR_ISLES = [(0.3, 0.1, 0.05, 0.02), (0.36, 0.13, 0.03, 0.015), (0.27, 0.15, 0.02, 0.01), (0.62, 0.24, 0.012, 0.01), (0.64, 0.33, 0.01, 0.008)]


def _pr_map(ctx, x0, y0, w, h, t, o):
    """Draw the surviving fragment of the 1513 map on gazelle-skin parchment."""
    # ragged parchment shape
    rnd = np.random.default_rng(3)
    edge = []
    for k in range(24):
        edge.append((x0 + w * k / 23, y0 + rnd.normal(0, 6)))
    for k in range(24):
        edge.append((x0 + w + rnd.normal(0, 6), y0 + h * k / 23))
    for k in range(24):
        edge.append((x0 + w - w * k / 23 - (w * 0.2 * (k / 23) ** 3), y0 + h + rnd.normal(0, 6)))
    for k in range(24):
        edge.append((x0 + rnd.normal(0, 6), y0 + h - h * k / 23))
    poly(ctx, edge)
    fill(ctx, lin(x0, y0, x0 + w, y0 + h, [(0, PR_PARCH[0]), (0.6, PR_PARCH[1]), (1, PR_PARCH[2])]))
    ctx.save()
    poly(ctx, edge)
    ctx.clip()
    # stains and wear
    for k in range(14):
        ellipse(ctx, x0 + rnd.random() * w, y0 + rnd.random() * h, 30 + rnd.random() * 60, 20 + rnd.random() * 40)
        fill(ctx, (0.55, 0.4, 0.2, 0.08))
    P = lambda pts: [(x0 + px * w, y0 + py * h) for px, py in pts]  # noqa: E731
    # rhumb lines radiating from compass roses
    for cx, cy in ((0.55, 0.35), (0.7, 0.7)):
        for k in range(16):
            a = k / 16 * TAU
            ctx.move_to(x0 + cx * w, y0 + cy * h)
            ctx.line_to(x0 + cx * w + math.cos(a) * w, y0 + cy * h + math.sin(a) * w)
        ctx.set_line_width(1.5)
        ctx.set_source_rgba(0.6, 0.3, 0.2, 0.35)
        ctx.stroke()
    # land: South America (left, coast bending east at the bottom), Africa and Iberia (right)
    for pts, col in ((PR_SA, hexc("b89858")), (PR_AF, hexc("b89858")), (PR_EU, hexc("b89858"))):
        poly(ctx, P(pts))
        fill(ctx, (*col[:3], 0.55))
        poly(ctx, P(pts))
        ctx.set_line_width(4)
        ctx.set_source_rgba(0.35, 0.22, 0.1, 0.9)
        ctx.stroke()
    for ix, iy, rx, ry in PR_ISLES:
        ellipse(ctx, x0 + ix * w, y0 + iy * h, rx * w, ry * h)
        fill(ctx, hexc("c84a3a"))
    # mountains, rivers and little animals inside South America
    for k in range(7):
        mx, my = x0 + w * (0.08 + (k % 4) * 0.06), y0 + h * (0.2 + (k // 4) * 0.25 + 0.05 * (k % 2))
        poly(ctx, [(mx - 18, my + 14), (mx, my - 14), (mx + 18, my + 14)])
        fill(ctx, (0.45, 0.3, 0.2, 0.75))
    ctx.move_to(x0 + w * 0.05, y0 + h * 0.4)
    ctx.curve_to(x0 + w * 0.2, y0 + h * 0.35, x0 + w * 0.25, y0 + h * 0.45, x0 + w * 0.38, y0 + h * 0.4)
    ctx.set_line_width(4)
    ctx.set_source_rgba(0.2, 0.35, 0.6, 0.8)
    ctx.stroke()
    # compass roses
    for cx, cy, r in ((0.55, 0.35, 0.06), (0.7, 0.7, 0.05)):
        X, Y, R = x0 + cx * w, y0 + cy * h, r * w
        for k in range(8):
            a = k / 8 * TAU + t * 0.05
            poly(ctx, [(X, Y), (X + math.cos(a - 0.2) * R * 0.4, Y + math.sin(a - 0.2) * R * 0.4), (X + math.cos(a) * R, Y + math.sin(a) * R), (X + math.cos(a + 0.2) * R * 0.4, Y + math.sin(a + 0.2) * R * 0.4)])
            fill(ctx, hexc("a83a2a") if k % 2 else hexc("2a4a7a"))
    # a little ship on the ocean (bobbing)
    sx, sy = x0 + w * 0.62, y0 + h * 0.52 + 4 * math.sin(t * 2)
    poly(ctx, [(sx - 40, sy), (sx + 40, sy), (sx + 28, sy + 16), (sx - 28, sy + 16)])
    fill(ctx, hexc("6a3a1a"))
    poly(ctx, [(sx - 4, sy), (sx - 4, sy - 60), (sx + 34, sy - 10)])
    fill(ctx, hexc("f0e6d0"))
    # lines of script (notes) — emphasised when asked
    notes = o.get("notes")
    for k, (nx, ny) in enumerate(((0.12, 0.62), (0.5, 0.12), (0.62, 0.8), (0.2, 0.8))):
        for j in range(4):
            yy = y0 + h * (ny + j * 0.025)
            ctx.move_to(x0 + w * nx, yy)
            for q in range(12):
                ctx.line_to(x0 + w * (nx + q * 0.012), yy + 3 * math.sin(q * 2.1 + j + k))
            ctx.set_line_width(2.5 if not notes else 3.5)
            ctx.set_source_rgba(0.25, 0.12, 0.08, 0.85)
            ctx.stroke()
        if notes:
            glow(ctx, x0 + w * (nx + 0.07), y0 + h * (ny + 0.04), 90, (1, 0.95, 0.6), 0.25 + 0.15 * math.sin(t * 3 + k))
    if o.get("compare"):
        # modern coastline overlay in a pale dashed line, with the real coast of South America turning south
        ctx.set_dash([14, 10], -t * 20)
        ctx.move_to(x0 + w * 0.05, y0 + h * 0.02)
        for px, py in ((0.2, 0.08), (0.34, 0.18), (0.46, 0.32), (0.44, 0.48), (0.36, 0.62), (0.28, 0.76), (0.22, 0.9), (0.18, 1.0)):
            ctx.line_to(x0 + px * w, y0 + py * h)
        ctx.set_line_width(5)
        ctx.set_source_rgba(0.1, 0.55, 0.9, 0.9)
        ctx.stroke()
        ctx.set_dash([])
    if o.get("south"):
        glow(ctx, x0 + w * 0.6, y0 + h * 0.88, 260, (1, 1, 1), 0.2 + 0.15 * math.sin(t * 3))
        ellipse(ctx, x0 + w * 0.62, y0 + h * 0.88, w * 0.35, h * 0.07)
        ctx.set_line_width(6)
        ctx.set_source_rgba(0.9, 0.2, 0.2, 0.85)
        ctx.stroke()
    ctx.restore()
    poly(ctx, edge)
    ctx.set_line_width(6)
    ctx.set_source_rgba(*PR_PARCH[2][:3], 0.8)
    ctx.stroke()
    if o.get("missing"):
        # the lost two thirds: dashed outline of the full map continuing to the right
        ctx.set_dash([20, 14])
        ctx.rectangle(x0, y0, w * 2.6, h)
        ctx.set_line_width(4)
        ctx.set_source_rgba(1, 1, 1, 0.5)
        ctx.stroke()
        ctx.set_dash([])


def sc_prmap(ctx, t, o):
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, 0, H, [(0, hexc("2a1a10")), (1, hexc("140c06"))]))
    # wooden table grain
    for k in range(18):
        y = H * (0.05 + k * 0.055)
        ctx.move_to(0, y)
        ctx.curve_to(W * 0.3, y + 8, W * 0.6, y - 8, W, y + 4)
        ctx.set_line_width(3)
        ctx.set_source_rgba(0.5, 0.3, 0.15, 0.25)
        ctx.stroke()
    glow(ctx, W * 0.5, H * 0.45, 800, hexc("ffd890"), 0.2)
    mw, mh = W * 0.86, H * 0.66
    x0 = W * 0.07 if not o.get("missing") else W * 0.04
    _pr_map(ctx, x0, H * 0.16, mw if not o.get("missing") else mw * 0.36, mh, t, o)
    if o.get("magnifier"):
        mx = W * (0.35 + 0.15 * math.sin(t * 0.6))
        my = H * (0.5 + 0.1 * math.cos(t * 0.5))
        ctx.arc(mx, my, 140, 0, TAU)
        fill(ctx, (1, 1, 0.95, 0.15))
        ctx.arc(mx, my, 140, 0, TAU)
        ctx.set_line_width(16)
        ctx.set_source_rgba(0.55, 0.42, 0.2, 1)
        ctx.stroke()
        ctx.set_line_width(26)
        ctx.move_to(mx + 100, my + 100)
        ctx.line_to(mx + 230, my + 230)
        ctx.set_source_rgba(0.25, 0.15, 0.08, 1)
        ctx.stroke()


def sc_prpalace(ctx, t, o):
    hor = 0.6
    if o.get("night"):
        sky(ctx, hexc("0a1028"), hexc("3a2a4a"), H * hor)
        _stars(ctx, t, n=120, ymax=0.5)
    else:
        sky(ctx, hexc("3a3a6a"), hexc("f0a060"), H * hor)
        glow(ctx, W * 0.75, H * hor - 60, 360, hexc("ffc070"), 0.6)
    # skyline of domes and minarets
    base = H * hor
    col = hexc("2a1e2a") if not o.get("night") else hexc("14101c")
    for k, (x, r) in enumerate(((0.22, 110), (0.5, 160), (0.78, 120))):
        X = W * x
        ctx.rectangle(X - r * 1.2, base - r * 0.9, r * 2.4, r * 0.9)
        fill(ctx, col)
        ctx.arc(X, base - r * 0.9, r, math.pi, TAU)
        fill(ctx, col)
        ctx.rectangle(X - 3, base - r * 1.9 - 30, 6, 40)
        fill(ctx, col)
        for s_ in (-1, 1):
            mx = X + s_ * r * 1.5
            ctx.rectangle(mx - 10, base - r * 2.4, 20, r * 2.4)
            fill(ctx, col)
            poly(ctx, [(mx - 12, base - r * 2.4), (mx, base - r * 2.8), (mx + 12, base - r * 2.4)])
            fill(ctx, col)
            ctx.rectangle(mx - 16, base - r * 1.8, 32, 8)
            fill(ctx, col)
    # lit windows
    for k in range(20):
        x, y = W * (0.05 + (k * 0.047) % 0.9), base - 30 - (k % 3) * 24
        a = 0.5 + 0.5 * math.sin(t * 0.8 + k * 1.7)
        ctx.rectangle(x, y, 10, 14)
        fill(ctx, (1, 0.8, 0.4, 0.4 + 0.5 * a))
    # the Bosphorus with reflections and boats
    ctx.rectangle(0, base, W, H)
    fill(ctx, lin(0, base, 0, H, [(0, hexc("3a3a5a") if not o.get("night") else hexc("0e1224")), (1, hexc("14182a"))]))
    for k in range(40):
        y = base + 20 + (k * 37) % int(H * 0.38)
        x = (k * 131 + t * 20) % W
        ctx.move_to(x, y)
        ctx.line_to(x + 50, y)
        ctx.set_line_width(3)
        ctx.set_source_rgba(1, 0.8, 0.5, 0.25)
        ctx.stroke()
    bx = (t * 30) % (W + 300) - 150
    poly(ctx, [(bx - 80, H * 0.75), (bx + 80, H * 0.75), (bx + 60, H * 0.78), (bx - 60, H * 0.78)])
    fill(ctx, hexc("1a1218"))
    for k in range(5):
        glow(ctx, W * (0.1 + k * 0.2), base + 60, 40, hexc("ffc070"), 0.2)


def sc_prlibrary(ctx, t, o):
    ctx.rectangle(0, 0, W, H)
    fill(ctx, lin(0, 0, 0, H, [(0, hexc("2a1c12")), (1, hexc("120a06"))]))
    # tiled arch at the back
    ctx.arc(W * 0.5, H * 0.32, W * 0.34, math.pi, TAU)
    ctx.line_to(W * 0.84, H * 0.62)
    ctx.line_to(W * 0.16, H * 0.62)
    ctx.close_path()
    fill(ctx, hexc("1e3a4a"))
    for r in range(6):
        for c in range(8):
            x, y = W * 0.18 + c * W * 0.08, H * 0.32 + r * H * 0.05
            ctx.rectangle(x, y, W * 0.07, H * 0.045)
            fill(ctx, (0.25 + 0.1 * ((r + c) % 2), 0.5, 0.6, 0.35))
    # shelves with old books and scrolls
    for s_ in (0, 1):
        x0 = W * 0.0 if s_ == 0 else W * 0.78
        for r in range(7):
            y = H * (0.08 + r * 0.11)
            ctx.rectangle(x0, y + H * 0.09, W * 0.22, 10)
            fill(ctx, hexc("4a3020"))
            for k in range(6):
                bw = W * 0.03
                ctx.rectangle(x0 + 6 + k * (bw + 4), y + H * 0.02 + (k % 2) * 6, bw, H * 0.07)
                fill(ctx, (hexc("6a2a1a"), hexc("3a4a2a"), hexc("5a4a2a"))[(k + r) % 3])
    # dust in a shaft of light
    poly(ctx, [(W * 0.35, 0), (W * 0.55, 0), (W * 0.75, H), (W * 0.35, H)])
    fill(ctx, (1, 0.9, 0.7, 0.07))
    for k in range(30):
        x = W * 0.4 + ((k * 61 + t * 12) % (W * 0.3))
        y = (k * 197 + t * 8 * (1 + k % 3)) % H
        ctx.arc(x, y, 2 + k % 3, 0, TAU)
        fill(ctx, (1, 0.9, 0.7, 0.35))
    # table with the rolled / unrolled parchment
    ctx.rectangle(0, H * 0.72, W, H)
    fill(ctx, hexc("3a2414"))
    if o.get("open"):
        un = min(1.0, t * 0.35)
        _pr_map(ctx, W * 0.2, H * 0.74, W * 0.6 * max(0.08, un), H * 0.18, t, {})
    else:
        rrect(ctx, W * 0.25, H * 0.76, W * 0.5, 60, 30)
        fill(ctx, lin(0, H * 0.76, 0, H * 0.76 + 60, [(0, PR_PARCH[0]), (1, PR_PARCH[2])]))
        ctx.rectangle(W * 0.48, H * 0.76, 20, 60)
        fill(ctx, hexc("8a2a2a"))
    if o.get("crate"):
        rrect(ctx, W * 0.6, H * 0.6, W * 0.3, H * 0.14, 6)
        fill(ctx, hexc("6a4a2a"))
        for k in range(3):
            ctx.rectangle(W * 0.6, H * 0.62 + k * H * 0.04, W * 0.3, 8)
            fill(ctx, hexc("4a3018"))


def sc_prship(ctx, t, o):
    sky(ctx, hexc("3a6aa4"), hexc("e8e0cc"), H * 0.55)
    clouds(ctx, t, 300, 5, (1, 1, 1, 0.7), 20, 0.9, 53.0)
    ctx.rectangle(0, H * 0.55, W, H)
    fill(ctx, lin(0, H * 0.55, 0, H, [(0, hexc("2a5a7a")), (1, hexc("0e2a3e"))]))
    for k in range(30):
        y = H * 0.56 + (k * 53) % int(H * 0.44)
        x = (k * 157 - t * 40) % (W + 100) - 50
        ctx.move_to(x, y)
        ctx.curve_to(x + 20, y - 8, x + 40, y - 8, x + 60, y)
        ctx.set_line_width(3)
        ctx.set_source_rgba(1, 1, 1, 0.35)
        ctx.stroke()
    # Ottoman galley: long hull, oars rowing, lateen sails with crescent flag
    bob = 8 * math.sin(t * 1.2)
    cx, cy = W * 0.5, H * 0.66 + bob
    ctx.move_to(cx - 420, cy - 30)
    ctx.curve_to(cx - 300, cy + 40, cx + 300, cy + 40, cx + 460, cy - 60)
    ctx.line_to(cx + 380, cy - 20)
    ctx.line_to(cx - 400, cy - 20)
    ctx.close_path()
    fill(ctx, lin(0, cy - 60, 0, cy + 40, [(0, hexc("8a4a22")), (1, hexc("4a2410"))]))
    ctx.rectangle(cx - 380, cy - 30, 760, 10)
    fill(ctx, hexc("c8a040"))
    for k in range(14):
        a = 0.5 + 0.35 * math.sin(t * 2.2 - k * 0.2)
        x = cx - 330 + k * 50
        ctx.move_to(x, cy - 10)
        ctx.line_to(x - 40 * math.cos(a), cy + 90 * math.sin(a))
        ctx.set_line_width(5)
        ctx.set_source_rgba(0.35, 0.22, 0.1, 1)
        ctx.stroke()
    for mx, hh in ((cx - 60, 420), (cx + 180, 330)):
        ctx.rectangle(mx - 7, cy - 20 - hh, 14, hh)
        fill(ctx, hexc("4a2a14"))
        sw = 14 * math.sin(t * 1.5)
        poly(ctx, [(mx - 180, cy - 40 - hh * 0.2), (mx + 20, cy - 20 - hh), (mx + 60 + sw, cy - 60 - hh * 0.25)])
        fill(ctx, hexc("f0e8d8"))
        ctx.move_to(mx - 180, cy - 40 - hh * 0.2)
        ctx.line_to(mx + 20, cy - 20 - hh)
        ctx.set_line_width(5)
        ctx.set_source_rgba(0.4, 0.25, 0.12, 1)
        ctx.stroke()
    fx, fy = cx - 53, cy - 460
    ctx.rectangle(fx, fy, 70 + 6 * math.sin(t * 5), 44)
    fill(ctx, hexc("c8202a"))
    ctx.arc(fx + 28, fy + 22, 12, 0, TAU)
    fill(ctx, hexc("ffffff"))
    ctx.arc(fx + 33, fy + 22, 10, 0, TAU)
    fill(ctx, hexc("c8202a"))


def sc_price(ctx, t, o):
    sky(ctx, hexc("3a5a8a"), hexc("dce8f0"), H * 0.55)
    ctx.rectangle(0, H * 0.55, W, H)
    fill(ctx, lin(0, H * 0.55, 0, H, [(0, hexc("2a4a6a")), (1, hexc("0e2030"))]))
    # ice cliffs of Antarctica
    ctx.move_to(-20, H * 0.6)
    for j in range(12):
        ctx.line_to(-20 + j * (W + 40) / 11, H * (0.42 + 0.03 * math.sin(j * 1.9)))
    ctx.line_to(W + 20, H * 0.62)
    ctx.close_path()
    fill(ctx, lin(0, H * 0.4, 0, H * 0.62, [(0, hexc("ffffff")), (1, hexc("a8c8e0"))]))
    for j in range(14):
        x = W * j / 13
        ctx.move_to(x, H * 0.46)
        ctx.line_to(x + 10, H * 0.6)
        ctx.set_line_width(3)
        ctx.set_source_rgba(0.5, 0.7, 0.85, 0.6)
        ctx.stroke()
    # icebergs drifting
    for k in range(3):
        x = (W * (0.2 + k * 0.33) + t * 10 * (k + 1)) % (W + 200) - 100
        poly(ctx, [(x - 80, H * 0.72), (x - 40, H * 0.64), (x + 30, H * 0.66), (x + 90, H * 0.72)])
        fill(ctx, hexc("eef6fc"))
    # snowfall
    for k in range(60):
        x = (k * 97 + t * 20) % W
        y = (k * 211 + t * 60 * (1 + k % 3)) % H
        ctx.arc(x, y, 2 + k % 3, 0, TAU)
        fill(ctx, (1, 1, 1, 0.7))


SCENES_PR = {"prmap": sc_prmap, "prpalace": sc_prpalace, "prlibrary": sc_prlibrary, "prship": sc_prship, "price": sc_price}



SCENES = {"island": sc_island, "harbour": sc_harbour, "hill": sc_hill, "deck": sc_deck, "jetty": sc_jetty,
          "kitchen": sc_kitchen, "tower": sc_tower, "gate": sc_gate, "black": sc_black}
SCENES.update(SCENES_P2)
SCENES.update(SCENES_MC)
SCENES.update(SCENES_RK)
SCENES.update(SCENES_OI)
SCENES.update(SCENES_HV)
SCENES.update(SCENES_AK)
SCENES.update(SCENES_TG)
SCENES.update(SCENES_VY)
SCENES.update(SCENES_DV)
SCENES.update(SCENES_WW)
SCENES.update(SCENES_RN)
SCENES.update(SCENES_GT)
SCENES.update(SCENES_NZ)
SCENES.update(SCENES_TC)
SCENES.update(SCENES_SH)
SCENES.update(SCENES_PR)


def render(scene, t, cam=(0.0, 0.0, 1.0, 0.0), actors=(), opts=None, snow=False):
    """cam = (pan_x, pan_y, zoom, rotation_deg) applied rigidly to the whole drawing; actors drawn in the same space."""
    opts = opts or {}
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    ctx = cairo.Context(surf)
    ctx.set_antialias(cairo.ANTIALIAS_GOOD)
    px, py, z, rot = cam
    z = z * opts.get("zoom", 1.0)
    fx, fy = opts.get("focus", (0.5, 0.5))
    ctx.translate(W * fx + px, H * fy + py)
    ctx.scale(z, z)
    ctx.rotate(math.radians(rot))
    ctx.translate(-W * fx, -H * fy)
    SCENES[scene](ctx, t, opts)
    busts = [a for a in actors if a.get("kind") == "bust"]
    blur = opts.get("bg_blur", 0)
    if blur:
        import cv2
        surf.flush()
        arr = np.ndarray((H, W, 4), np.uint8, buffer=surf.get_data())
        small = cv2.resize(arr[:, :, :3], (W // 4, H // 4), interpolation=cv2.INTER_AREA)
        arr[:, :, :3] = cv2.resize(cv2.GaussianBlur(small, (0, 0), blur), (W, H), interpolation=cv2.INTER_LINEAR)
        surf.mark_dirty()
        opts = dict(opts, bg_blur=0)
    for a in actors:
        kind = a.get("kind", "char")
        al = a.get("alpha", 1.0)
        if al <= 0.01 or kind == "bust":
            continue
        if al < 1:
            ctx.push_group()
        if kind == "char":
            character(ctx, a["name"], a["x"] * W, a["y"] * H, a["h"] * H, t + a.get("dt", 0), view=a.get("view", "front"),
                      expr=a.get("expr", "neutral"), look=a.get("look", 0.0), arm=a.get("arm", 0.0),
                      lantern=a.get("lantern", False), flare=a.get("flare", False))
        if al < 1:
            ctx.pop_group_to_source()
            ctx.paint_with_alpha(al)
    if snow:
        ctx.identity_matrix()
        snowflakes(ctx, t)
    surf.flush()
    buf = np.ndarray((H, W, 4), np.uint8, buffer=surf.get_data())
    out = buf[:, :, :3].copy()
    if busts:
        if True:
            s2 = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
            c2 = cairo.Context(s2)
            c2.set_antialias(cairo.ANTIALIAS_GOOD)
            c2.translate(W / 2 + px * 0.3, H / 2 + py * 0.3)
            c2.scale(z, z)
            c2.translate(-W / 2, -H / 2)
            for a in busts:
                bust(c2, a["name"], t, a.get("expr", "scared"), a.get("look", 0.0), a.get("zoom", 1.0))
            s2.flush()
            b2 = np.ndarray((H, W, 4), np.uint8, buffer=s2.get_data())
            al = b2[:, :, 3:4].astype(np.float32) / 255.0
            out = (out * (1 - al) + b2[:, :, :3]).clip(0, 255).astype(np.uint8)  # premultiplied
    return out
