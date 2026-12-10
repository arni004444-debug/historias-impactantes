"""Depth estimation (MiDaS small, ONNX) -> normalized near=1 / far=0 depth map, cached next to the image."""
import os, sys
import numpy as np
import cv2
import onnxruntime as ort

MODEL = os.environ.get("MIDAS_ONNX", "/home/claude/depth/midas_small.onnx")
_sess = None


def depth_map(img_bgr):
    global _sess
    if _sess is None:
        _sess = ort.InferenceSession(MODEL, providers=["CPUExecutionProvider"])
    h, w = img_bgr.shape[:2]
    x = cv2.resize(img_bgr, (256, 256), interpolation=cv2.INTER_AREA)[:, :, ::-1].astype(np.float32) / 255.0
    x = (x - np.array([0.485, 0.456, 0.406], np.float32)) / np.array([0.229, 0.224, 0.225], np.float32)
    x = x.transpose(2, 0, 1)[None]
    name = _sess.get_inputs()[0].name
    d = _sess.run(None, {name: x})[0].squeeze()
    d = cv2.resize(d, (w, h), interpolation=cv2.INTER_CUBIC)
    lo, hi = np.percentile(d, 2), np.percentile(d, 98)
    d = np.clip((d - lo) / (hi - lo + 1e-6), 0, 1)
    # edge-aware smoothing so layers don't tear
    d = cv2.bilateralFilter(d.astype(np.float32), 9, 0.1, 7)
    return d.astype(np.float32)


def cached(path):
    cp = path + ".depth.npy"
    if os.path.exists(cp):
        return np.load(cp)
    d = depth_map(cv2.imread(path))
    np.save(cp, d)
    return d


if __name__ == "__main__":
    for p in sys.argv[1:]:
        d = cached(p)
        cv2.imwrite(p + ".depth.png", (d * 255).astype(np.uint8))
        print(p, d.shape)
