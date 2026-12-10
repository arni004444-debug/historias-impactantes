import cv2, numpy as np, sys
def toon(img, k=14):
    # 1) flatten shading into soft cel regions
    sm = img.copy()
    for _ in range(2):
        sm = cv2.bilateralFilter(sm, 9, 40, 9)
    ms = cv2.pyrMeanShiftFiltering(cv2.resize(sm, None, fx=0.5, fy=0.5), 7, 16)
    ms = cv2.resize(ms, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_CUBIC)
    # 2) soft posterize in LAB lightness (keeps hue gradients smooth)
    lab = cv2.cvtColor(ms, cv2.COLOR_BGR2LAB).astype(np.float32)
    L = lab[:, :, 0]
    q = 255 / k
    Lp = np.floor(L / q) * q + q / 2
    lab[:, :, 0] = 0.55 * Lp + 0.45 * L
    flat = cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)
    # 3) thin ink outlines from edges
    g = cv2.cvtColor(sm, cv2.COLOR_BGR2GRAY)
    e = cv2.Canny(cv2.GaussianBlur(g, (0, 0), 1.6), 30, 80)
    e = cv2.dilate(e, np.ones((2, 2), np.uint8))
    e = cv2.GaussianBlur(e.astype(np.float32) / 255, (0, 0), 0.8)
    ink = (flat.astype(np.float32) * (1 - 0.55 * e[:, :, None])).astype(np.uint8)
    # 4) slight saturation boost, illustration feel
    hsv = cv2.cvtColor(ink, cv2.COLOR_BGR2HSV).astype(np.float32)
    hsv[:, :, 1] *= 1.12
    hsv[:, :, 2] = 255 * (hsv[:, :, 2] / 255) ** 0.88  # lift shadows a little
    return cv2.cvtColor(np.clip(hsv, 0, 255).astype(np.uint8), cv2.COLOR_HSV2BGR)
if __name__ == "__main__":
    for p in sys.argv[1:]:
        im = cv2.imread(p); out = toon(im)
        cv2.imwrite(p.rsplit('/',1)[-1].replace('.png','_toon.png'), out)
