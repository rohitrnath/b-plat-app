"""Single-view rim fit. A template is a shape prior, not a physical ruler."""

import cv2, numpy as np, base64, time
from pathlib import Path

cv2.setNumThreads(1)


def fit(im, boxes, mode):
    # Scale the long edge to 240. Search near the capture centre or a food proposal.
    H, W = im.shape[:2]
    w = 240
    h = round(w * H / W)
    im = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    edge = cv2.Canny(cv2.GaussianBlur(gray, (3, 3), 0.8), 15, 42)
    proximity = np.exp(
        -0.5 * (cv2.distanceTransform(255 - edge, cv2.DIST_L2, 3) / 1.35) ** 2
    )
    proximity = np.pad(proximity, 1)
    angle = np.arange(80) * np.pi / 40
    cs, sn = np.cos(angle), np.sin(angle)

    def evaluate(params):
        x, y, a, b, theta, p = params.T[:, :, None]
        # Equal angular sampling of a circle or a rounded rectangular rim
        scale = (abs(cs) ** p + abs(sn) ** p) ** (-1 / p)
        xx = scale * a * cs
        yy = scale * b * sn
        co = np.cos(theta)
        si = np.sin(theta)
        u = np.rint(x + xx * co - yy * si).astype(int)
        v = np.rint(y + xx * si + yy * co).astype(int)
        sample = proximity[(v + 1).clip(0, h + 1), (u + 1).clip(0, w + 1)]
        vis = ((u >= 0) & (u < w) & (v >= 0) & (v < h)).mean(1)
        support = 0.65 * sample.mean(1) + 0.35 * np.quantile(
            sample.reshape(-1, 8, 10).mean(2), 0.25, axis=1
        )
        if mode != "overhead":
            # A rim must enclose the food. Favour a continuous outer edge over texture inside the food.
            fx, fy = np.meshgrid(np.linspace(l, r, 9), np.linspace(t, bottom, 9))
            dx = fx.ravel() - x
            dy = fy.ravel() - y
            inside = (
                (abs((co * dx + si * dy) / a) ** p + abs((co * dy - si * dx) / b) ** p)
                <= 1
            ).mean(1)
            support -= np.maximum(0, b[:, 0] / a[:, 0] - 1.04)
            support += 0.8 * (inside - np.where(p[:, 0] == 2, 0.68, 0.91)).clip(max=0)
            support -= 0.23 * (
                abs((x[:, 0] - (l + r) / 2) / (r - l))
                + abs((y[:, 0] - (t + bottom) / 2) / (bottom - t))
            )
            for shrink in [0.90, 1.1]:
                ix = np.rint(x + (u - x) * shrink).astype(int)
                iy = np.rint(y + (v - y) * shrink).astype(int)
                support -= 0.09 * proximity[
                    (iy + 1).clip(0, h + 1), (ix + 1).clip(0, w + 1)
                ].mean(1)
        return support, vis

    def grid(*z):
        return np.stack(np.meshgrid(*z), -1).reshape(-1, len(z))

    if mode == "overhead":
        # Standard plate station. Accept both small and large dishes.
        pars = grid(
            np.arange(0.48, 0.69, 0.04) * w,
            np.arange(0.32, 0.65, 0.05) * h,
            np.arange(0.26, 0.54, 0.035) * h,
            np.arange(-0.70, 0.80, 0.15),
            [2.0, 5.0],
        )
        pars = np.insert(pars, 3, pars[:, 2], axis=1)
    else:
        valid = [
            b
            for b in boxes
            if b["score"] >= 0.18 and 0.12 < np.mean(b["box"][::2]) < 0.88
        ]
        if not valid:
            return None
        l, t, r, b = np.array(max(valid, key=lambda z: z["score"])["box"]) * [
            w,
            h,
            w,
            h,
        ]
        bottom = b
        pars = grid(
            (l + r) / 2 + np.arange(-2, 3) * (r - l) * 0.08,
            (t + b) / 2 + np.arange(-2, 3) * (b - t) * 0.095,
            np.arange(0.52, 0.94, 0.075) * (r - l),
            [0.52, 0.68, 0.84, 1.0],
            np.arange(-0.36, 0.43, 0.12),
            [2.0, 7.0],
        )
        pars[:, 3] *= pars[:, 2]
        pars = pars[(pars[:, 3] > 0.43 * (b - t)) & (pars[:, 3] < 1.12 * (b - t))]
    if len(pars) == 0:
        return None
    rng = np.random.default_rng(10)
    for k in [1, 0.45, 0]:
        score, vis = evaluate(pars)
        best = np.argsort(score)[-12:]
        if k:
            z = np.repeat(pars[best], 36, axis=0)
            z += k * rng.normal(size=z.shape) * [3.2, 3.2, 3.0, 3.0, 0.06, 0.0]
            if mode == "overhead":
                z[:, 3] = z[:, 2]
            pars = np.vstack([pars[best], z])
    j = best[-1]
    x, y, a, b, theta, p = pars[j]
    if min(a, b) < 8:
        return None
    u, v = np.meshgrid(np.arange(w) - x, np.arange(h) - y)
    rad = (
        abs((u * np.cos(theta) + v * np.sin(theta)) / a) ** p
        + abs((v * np.cos(theta) - u * np.sin(theta)) / b) ** p
    ) ** (1 / p)
    return (
        dict(
            x=x / w,
            y=y / h,
            radius=a / w,
            minor=b / h,
            angle_deg=np.degrees(theta),
            form="round" if p == 2 else "rounded rectangle",
            rim_score=float(score[j]),
            visible=vis[j],
            area=a * b * (np.pi if p == 2 else 3.83),
        ),
        rad,
        im,
    )


def geometry(im, r, mode):
    start = time.perf_counter()
    res = fit(im, r["boxes"], mode)
    if res is None:
        return dict(usable=False)
    out, rad, small = res
    mask = cv2.imdecode(np.frombuffer(base64.b64decode(r["mask"]), np.uint8), 0)
    mask = cv2.resize(mask, rad.shape[::-1], interpolation=cv2.INTER_NEAREST) > 0
    sat = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)[:, :, 1]
    rim = sat[(rad > 0.78) & (rad < 0.97)]
    cutoff = max(35, np.percentile(rim, 20) + 23) if rim.size else 45
    colored = (
        cv2.morphologyEx(
            (sat > cutoff).astype("uint8"), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)
        )
        > 0
    )
    inner = rad < 0.96
    out.update(
        mask_fraction=(mask & inner).sum() / out["area"],
        color_fraction=(colored & inner).sum() / out["area"],
        coverage=((mask | colored) & inner).sum() / out["area"],
        bbox_fraction=sum(
            (b["box"][2] - b["box"][0]) * (b["box"][3] - b["box"][1])
            for b in r["boxes"]
            if b["score"] > 0.18
        ),
    )
    out["usable"] = bool(
        out["rim_score"] >= 0.46
        and out["visible"] >= 0.8
        and 0.008 < out["coverage"] < 0.95
    )
    out["ms"] = 1000 * (time.perf_counter() - start)
    return out


if __name__ == "__main__":
    from geometry_eval import rows
    import json, sys

    for s in sys.argv[1:]:
        with open(s + "_rim.jsonl", "w") as f:
            for i, r in rows(s + "_geo").items():
                path = (
                    Path("..", i)
                    if s == "user"
                    else (
                        Path("side", i + ".jpg")
                        if s in ("side", "oblique")
                        else Path("images", i + ".png")
                    )
                )
                out = geometry(
                    cv2.imread(str(path)),
                    r,
                    (
                        "overhead"
                        if s in ["test", "train", "trainextra", "testextra"]
                        else "free"
                    ),
                )
                print(json.dumps(dict(id=i, **out)), file=f, flush=True)
