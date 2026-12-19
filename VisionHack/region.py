from PIL import Image, ImageOps
import numpy as np, cv2


def locate(boxes):
    # Prefer central, larger food candidates. Abstain on small/edge-only proposals.
    valid = [
        b
        for b in boxes
        if b["score"] >= 0.18
        and 0.15 < sum(b["box"][::2]) / 2 < 0.85
        and 0.12 < sum(b["box"][1::2]) / 2 < 0.88
    ]
    return max(valid, key=lambda b: b["score"], default=None)


def crop(im, box, pad=0.08):
    a, b, c, d = box
    x, y = (c - a) * pad, (d - b) * pad
    return im.crop(
        tuple(
            round(max(0, min(1, v)) * s)
            for v, s in zip((a - x, b - y, c + x, d + y), im.size * 2)
        )
    )


def peaks(im):
    # White steamed pieces on a darker liner. Use inscribed disks to separate touching pieces.
    a = np.array(im)
    g = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)
    _, bw = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    d = cv2.distanceTransform(bw, cv2.DIST_L2, 5)
    h, w = g.shape
    d = cv2.GaussianBlur(d, (0, 0), min(h, w) * 0.025)
    r = float(d.max())
    if r < 0.05 * min(w, h):
        return []
    ys, xs = np.where(
        (d == cv2.dilate(d, np.ones((int(r) * 2 + 1,) * 2, np.uint8))) & (d > 0.57 * r)
    )
    return [
        [int(x), int(y), round(float(d[y, x]))]
        for y, x in zip(ys, xs)
        if min(x, w - x, y, h - y) > 0.6 * r
    ]
