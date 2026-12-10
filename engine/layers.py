"""2D cut-out animation layers (characters / props drawn separately and animated as rigid pieces).

A sprite is a PNG with alpha, or an image drawn on a flat chroma background (green #00FF00 by default) that is
keyed out here. Layers never deform: they only translate, scale and rotate as a whole, like the reference videos.

Layer spec (inside a beat's "layers" list):
  img      path to the sprite image
  key      "green" | "magenta" | "white" | "none" (alpha already in PNG)
  x, y     anchor position on screen (fractions); anchor is the bottom-centre of the sprite
  h        sprite height as a fraction of the screen height
  anim     list of: slide_up | slide_down | slide_left | slide_right | pop | fade | idle | push | walk_left | walk_right |
                    shake | turn (mirror flip at the word)
  word     word that triggers the entrance (default: beat start)
  z        parallax factor vs. the background camera (0 = glued to background, 0.4 = closer to camera)
  flip     true to mirror horizontally
"""
import math, os
import numpy as np
import cv2

W, H = 1080, 1920
_cache = {}


def ease(p):
    p = min(max(p, 0.0), 1.0)
    return p * p * (3 - 2 * p)


def back(p, s=1.7):
    p = min(max(p, 0.0), 1.0) - 1
    return p * p * ((s + 1) * p + s) + 1


def load_sprite(path, key="green"):
    ck = (path, key)
    if ck in _cache:
        return _cache[ck]
    im = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if im.shape[2] == 4 and key == "none":
        bgr, a = im[:, :, :3], im[:, :, 3]
    else:
        bgr = im[:, :, :3]
        hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV).astype(np.float32)
        if key == "green":
            d = np.abs(hsv[:, :, 0] - 60) / 30  # hue distance from pure green
            bgness = np.clip((1.3 - d) * 1.0, 0, 1) * np.clip((hsv[:, :, 1] - 70) / 80, 0, 1) * np.clip((hsv[:, :, 2] - 60) / 80, 0, 1)
        elif key == "magenta":
            d = np.abs(hsv[:, :, 0] - 150) / 30
            bgness = np.clip(1.3 - d, 0, 1) * np.clip((hsv[:, :, 1] - 70) / 80, 0, 1)
        else:  # white
            bgness = np.clip((hsv[:, :, 2] - 225) / 25, 0, 1) * np.clip((40 - hsv[:, :, 1]) / 40, 0, 1)
        a = (1 - bgness)
        # keep only the largest connected subject region(s), clean edges
        a = cv2.morphologyEx(a, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        a = cv2.GaussianBlur(a, (0, 0), 0.8)
        a = (np.clip(a, 0, 1) * 255).astype(np.uint8)
        if key == "green":  # despill green fringes
            b, g, r = cv2.split(bgr.astype(np.int16))
            g = np.minimum(g, np.maximum(r, b) + 10)
            bgr = cv2.merge([b, g, r]).clip(0, 255).astype(np.uint8)
    ys, xs = np.where(a > 20)
    if len(xs):
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        bgr, a = bgr[y0:y1, x0:x1], a[y0:y1, x0:x1]
    _cache[ck] = (np.ascontiguousarray(bgr), np.ascontiguousarray(a))
    return _cache[ck]


def composite(frame, bgr, a, M):
    """Warp sprite (bgr, alpha) by 2x3 affine M onto frame (in place), alpha-blended."""
    h, w = a.shape
    corners = np.array([[0, 0, 1], [w, 0, 1], [0, h, 1], [w, h, 1]], np.float32) @ M.T
    x0, y0 = np.floor(corners.min(0)).astype(int)
    x1, y1 = np.ceil(corners.max(0)).astype(int)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x1 <= x0 or y1 <= y0:
        return
    M2 = M.copy()
    M2[:, 2] -= (x0, y0)
    sz = (x1 - x0, y1 - y0)
    sb = cv2.warpAffine(bgr, M2, sz, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    sa = cv2.warpAffine(a, M2, sz, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    roi = frame[y0:y1, x0:x1]
    al = sa.astype(np.float32)[:, :, None] / 255.0
    frame[y0:y1, x0:x1] = (roi * (1 - al) + sb * al).astype(np.uint8)


def shadow(frame, bgr, a, M, strength=0.45):
    """Soft contact shadow under the sprite so it sits in the scene."""
    h, w = a.shape
    pts = np.array([[w / 2, h, 1]], np.float32) @ M.T
    cx, cy = pts[0]
    sw = np.linalg.norm(M[0, :2]) * w * 0.45
    if sw < 4:
        return
    ov = frame.copy()
    cv2.ellipse(ov, (int(cx), int(cy)), (int(sw), int(sw * 0.12)), 0, 0, 360, (0, 0, 0), -1, cv2.LINE_AA)
    ov = cv2.GaussianBlur(ov, (0, 0), 9)
    cv2.addWeighted(ov, strength, frame, 1 - strength, 0, frame)


def layer_matrix(spec, sprite_hw, t, t_in, t_shot_end, cam_dx=0.0, cam_dy=0.0, cam_zoom=1.0):
    h, w = sprite_hw
    target_h = spec.get("h", 0.6) * H
    s = target_h / h
    x = spec.get("x", 0.5) * W
    y = spec.get("y", 0.95) * H
    rot = 0.0
    opacity = 1.0
    anims = spec.get("anim", ["idle"])
    dt = t - t_in
    u = min(max(dt / 0.55, 0), 1)
    if "slide_up" in anims:
        y += (1 - ease(u)) * H * 0.6
    if "slide_down" in anims:
        y -= (1 - ease(u)) * H * 0.6
    if "slide_left" in anims:
        x += (1 - ease(u)) * W * 0.8
    if "slide_right" in anims:
        x -= (1 - ease(u)) * W * 0.8
    if "pop" in anims:
        s *= 0.6 + 0.4 * back(min(max(dt / 0.35, 0), 1))
    if "fade" in anims:
        opacity = ease(dt / 0.4)
    if "push" in anims:
        dur = max(t_shot_end - t_in, 0.5)
        s *= 1.0 + 0.10 * ease(dt / dur)
    for d in ("walk_left", "walk_right"):
        if d in anims:
            dur = max(t_shot_end - t_in, 0.5)
            x += (-1 if d == "walk_left" else 1) * W * 0.25 * (dt / dur - 0.5)
            y += -abs(math.sin(dt * 6.0)) * H * 0.006  # steps
            rot += 1.2 * math.sin(dt * 6.0)
    if "idle" in anims:  # living: gentle breathing bob and weight shift (rigid, no deformation)
        y += math.sin(t * 2.1 + x * 0.01) * H * 0.0025
        rot += 0.5 * math.sin(t * 1.3 + x * 0.02)
    if "shake" in anims and 0 <= dt < 0.6:
        x += 10 * math.sin(dt * 60) * (1 - dt / 0.6)
    # parallax vs. the background camera (rigid)
    z = spec.get("z", 0.25)
    x = W / 2 + (x - W / 2) * (cam_zoom ** (1 + z)) + cam_dx * (1 + z)
    y = H / 2 + (y - H / 2) * (cam_zoom ** (1 + z)) + cam_dy * (1 + z)
    s *= cam_zoom ** (1 + z)
    # sprite anchor: bottom-centre
    ang = math.radians(rot)
    ca, sa = math.cos(ang) * s, math.sin(ang) * s
    fx = -1.0 if spec.get("flip") else 1.0
    M = np.array([[ca * fx, -sa, 0], [sa * fx, ca, 0]], np.float32)
    ax, ay = w / 2, h
    M[:, 2] = np.array([x, y]) - M[:, :2] @ np.array([ax, ay])
    return M, opacity


def draw_layers(frame, layers, t, t_shot_end, base_dir, word_time_fn, beat_idx, cam=(0.0, 0.0, 1.0)):
    for spec in layers:
        t_in = word_time_fn(beat_idx, spec.get("word"), spec.get("_t0", 0.0))
        if t < t_in and "pop" not in spec.get("anim", []) and not any(a.startswith("slide") for a in spec.get("anim", [])):
            continue
        if t < t_in:
            continue
        bgr, a = load_sprite(os.path.join(base_dir, spec["img"]), spec.get("key", "green"))
        M, op = layer_matrix(spec, a.shape, t, t_in, t_shot_end, *cam)
        if spec.get("shadow", True):
            shadow(frame, bgr, a, M, 0.35 * op)
        if op < 1:
            a = (a.astype(np.float32) * op).astype(np.uint8)
        composite(frame, bgr, a, M)
