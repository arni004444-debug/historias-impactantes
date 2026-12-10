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
    lighthouse(ctx, tx, base, th, lit=lit, t=t)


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
    station(ctx, cx + w * 0.1, top + h * 0.03, th, t=t, lit=lit)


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
    # legs
    for sx in (-1, 1):
        rrect(ctx, x + sx * cw * 0.32 - s * 0.24, hip_y, s * 0.48, y - hip_y - s * 0.15, s * 0.12)
        fill(ctx, hexc("141824") if sx < 0 else hexc("0e111a"))
        ellipse(ctx, x + sx * cw * 0.32 + sx * s * 0.08, y - s * 0.1, s * 0.34, s * 0.14)
        fill(ctx, hexc("0a0b0f"))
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
        ellipse(ctx, 0, L1 + s * 0.12, s * 0.17, s * 0.2)
        fill(ctx, c["skin"] if sx < 0 else c["skin2"])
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
    fill(ctx, lin(x - cw, 0, x + cw, 0, [(0, mix(c["coat"], (1, 1, 1, 1), 0.08)), (0.52, c["coat"]), (0.53, c["coat2"]), (1, c["coat2"])]))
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
        ctx.rectangle(hx - hw * 0.45, hy + hh * 0.5, hw * 0.9, hh * 0.7)
        fill(ctx, c["skin2"])
        ellipse(ctx, hx, hy, hw, hh * 0.95)
        fill(ctx, lin(hx - hw, 0, hx + hw, 0, [(0, c["hair"]), (1, mix(c["hair"], (0, 0, 0, 1), 0.35))]))
        cy = hy - hh * 0.55
        ctx.move_to(hx - hw * 1.12, cy)
        ctx.curve_to(hx - hw * 1.3, cy - hh * 0.6, hx + hw * 1.3, cy - hh * 0.6, hx + hw * 1.12, cy)
        ctx.close_path()
        fill(ctx, c["cap"])
        ctx.rectangle(hx - hw * 1.1, cy - hh * 0.02, hw * 2.2, hh * 0.1)
        fill(ctx, hexc("0c0e14"))
        # collar
        ctx.move_to(x - cw * 0.6, shoulder_y)
        ctx.curve_to(x - cw * 0.3, shoulder_y - s * 0.35, x + cw * 0.3, shoulder_y - s * 0.35, x + cw * 0.6, shoulder_y)
        ctx.close_path()
        fill(ctx, c["coat2"])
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
    poly(ctx, [(W * 0.38, H * 0.76), (W * 0.5, H * 0.9), (W * 0.62, H * 0.76)])
    fill(ctx, mix(c["coat2"], (0, 0, 0, 1), 0.35))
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
    sea(ctx, t, H * 0.5, [hexc("22374f"), hexc("13233a"), hexc("08111e")], amp=16)
    island_mass(ctx, W * 0.66, H * 0.462, W * 0.42, t, lit=False)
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


SCENES = {"island": sc_island, "harbour": sc_harbour, "hill": sc_hill, "deck": sc_deck, "jetty": sc_jetty,
          "kitchen": sc_kitchen, "tower": sc_tower, "gate": sc_gate, "black": sc_black}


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
