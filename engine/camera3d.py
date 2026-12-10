"""2.5D camera: turns a still + depth map into a moving shot with real parallax and focus pulls.

Moves (all eased over the shot):
  dolly_in / dolly_out  : camera travels into / out of the scene (near layers grow faster than far ones)
  truck_left / truck_right : sideways travel, foreground slides past the background
  crane_up / crane_down : vertical travel
  orbit_left / orbit_right : sideways travel while keeping the subject centred (parallax swing)
  push_focus : slow dolly in + rack focus from background to foreground
"""
import math
import numpy as np
import cv2

W, H = 1080, 1920


def ease(p):
    p = min(max(p, 0.0), 1.0)
    return p * p * (3 - 2 * p)


class Shot:
    def __init__(self, img, depth, move="dolly_in", strength=1.0, focus=None):
        """img: BGR already covering WxH (with margin), depth: same size float 0..1 (1=near)."""
        self.img = img
        self.depth = depth
        self.move = move
        self.k = strength
        self.focus = focus
        h, w = img.shape[:2]
        self.gx, self.gy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
        self.ox = (w - W) / 2.0
        self.oy = (h - H) / 2.0
        # blurred versions for focus pulls / depth of field (computed at quarter size)
        if focus is not None or move == "push_focus":
            small = cv2.resize(img, (w // 3, h // 3), interpolation=cv2.INTER_AREA)
            self.blur = cv2.resize(cv2.GaussianBlur(small, (0, 0), 4), (w, h), interpolation=cv2.INTER_LINEAR)
        else:
            self.blur = None

    def params(self, p):
        e = ease(p)
        k = self.k
        tx = ty = 0.0
        z = 0.0  # dolly amount
        m = self.move
        if m == "dolly_in":
            z = 0.10 * k * e
        elif m == "dolly_out":
            z = 0.10 * k * (1 - e)
        elif m == "push_focus":
            z = 0.07 * k * e
        elif m == "truck_left":
            tx = 70 * k * (e - 0.5) * 2; z = 0.04
        elif m == "truck_right":
            tx = -70 * k * (e - 0.5) * 2; z = 0.04
        elif m == "crane_up":
            ty = 80 * k * (e - 0.5) * 2; z = 0.04
        elif m == "crane_down":
            ty = -80 * k * (e - 0.5) * 2; z = 0.04
        elif m == "orbit_left":
            tx = 90 * k * (e - 0.5) * 2; z = 0.05 + 0.03 * e
        elif m == "orbit_right":
            tx = -90 * k * (e - 0.5) * 2; z = 0.05 + 0.03 * e
        return tx, ty, z, e

    def set_life(self, water=False, sky=False, breath=0.0):
        """Per-pixel 'life' animation masks, computed on the prepared image."""
        h, w = self.img.shape[:2]
        y0, x0 = int(self.oy), int(self.ox)
        view = self.img[y0:y0 + H, x0:x0 + W]
        Dd = self.depth[y0:y0 + H, x0:x0 + W]
        hsv = cv2.cvtColor(view, cv2.COLOR_BGR2HSV)
        self.water = None
        if water:
            m = ((hsv[:, :, 0] > 85) & (hsv[:, :, 0] < 135) & (hsv[:, :, 1] > 25)).astype(np.float32)
            m *= (self.gy > H * 0.3).astype(np.float32) * (Dd < 0.85)
            self.water = cv2.GaussianBlur(m, (0, 0), 9)
        self.sky = None
        if sky:
            m = (Dd < 0.06).astype(np.float32) * (self.gy < H * 0.6).astype(np.float32)
            self.sky = cv2.GaussianBlur(m, (0, 0), 15)
        self.breath = breath

    def frame(self, p, shake=0.0, t=0.0):
        tx, ty, z, e = self.params(p)
        D = self.depth
        cx, cy = W / 2.0, H * 0.5
        # backward map: source = dest shifted by depth-scaled parallax
        # near pixels (D~1) move/scale more than far ones (D~0)
        par = 0.35 + 0.65 * D  # far layers still move a little
        # approximate: use depth sampled at destination location (works for moderate motion)
        Dd = D[int(self.oy):int(self.oy) + H, int(self.ox):int(self.ox) + W] if D.shape[0] >= H else cv2.resize(D, (W, H))
        pard = 0.35 + 0.65 * Dd
        scale = 1.0 + z * (0.5 + 1.5 * Dd)
        b = getattr(self, "breath", 0.0)
        if b:
            # near layers (characters, objects in front) gently breathe / sway
            scale = scale + b * np.clip(Dd - 0.45, 0, 1) * math.sin(t * 2.2)
        sx = cx + (self.gx - cx) / scale - tx * pard + self.ox
        sy = cy + (self.gy - cy) / scale - ty * pard + self.oy
        if b:
            sx = sx + 2.5 * np.clip(Dd - 0.45, 0, 1) * math.sin(t * 1.3)
        if getattr(self, "water", None) is not None:
            wv = self.water
            sx = sx + wv * (3.2 * np.sin(self.gy / 14.0 + t * 2.6) + 1.6 * np.sin(self.gx / 37.0 - t * 1.7))
            sy = sy + wv * (2.4 * np.sin(self.gx / 22.0 + t * 2.1))
        if getattr(self, "sky", None) is not None:
            sx = sx - self.sky * (p * 10.0)
        if shake:
            sx += shake * math.sin(t * 64.0) ; sy += shake * math.cos(t * 48.0)
        out = cv2.remap(self.img, sx, sy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        if self.blur is not None:
            if self.move == "push_focus":
                f = 0.15 + 0.75 * e  # focus travels from far to near
            else:
                f = self.focus
            bl = cv2.remap(self.blur, sx, sy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            a = np.clip(np.abs(Dd - f) * 2.2 - 0.15, 0, 1)
            a3 = (a * 255).astype(np.uint8)
            a3 = cv2.merge([a3, a3, a3])
            out = (out.astype(np.uint16) * (255 - a3) + bl.astype(np.uint16) * a3) // 255
            out = out.astype(np.uint8)
        return out


def prepare(img_bgr, depth, margin=1.12, crop=None):
    """Crop (fractions) then cover W*margin x H*margin so moves never show borders."""
    if crop:
        ih, iw = img_bgr.shape[:2]
        x0, y0, x1, y1 = crop
        sl = (slice(int(y0 * ih), int(y1 * ih)), slice(int(x0 * iw), int(x1 * iw)))
        img_bgr, depth = img_bgr[sl], depth[sl]
    tw, th = int(W * margin), int(H * margin)
    ih, iw = img_bgr.shape[:2]
    s = max(tw / iw, th / ih)
    nw, nh = math.ceil(iw * s), math.ceil(ih * s)
    im = cv2.resize(img_bgr, (nw, nh), interpolation=cv2.INTER_CUBIC if s > 1 else cv2.INTER_AREA)
    d = cv2.resize(depth, (nw, nh), interpolation=cv2.INTER_LINEAR)
    y0, x0 = (nh - th) // 2, (nw - tw) // 2
    im, d = im[y0:y0 + th, x0:x0 + tw], d[y0:y0 + th, x0:x0 + tw]
    bl = cv2.GaussianBlur(im, (0, 0), 1.2)
    im = cv2.addWeighted(im, 1.3, bl, -0.3, 0)
    return im, d
