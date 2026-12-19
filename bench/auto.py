"""Optional detector crop, dish inference and repeated-piece proposals."""

import base64, io, time
import numpy as np
from PIL import Image, ImageOps
from route import extract, apply, geometry, cv2, infer, external, names
from region import locate, peaks
from ensemble import match
from nutrition import lookup, profile


def rectangle(box, size, pad):
    a, b, c, d = box
    dx, dy = (c - a) * pad, (d - b) * pad
    return [
        round(min(1, max(0, v)) * s)
        for v, s in zip((a - dx, b - dy, c + dx, d + dy), size * 2)
    ]


def select(obs, im):
    box = locate(obs["boxes"])
    if not box:
        return None
    a, b, c, d = box["box"]
    if (
        not 0.018 < (c - a) * (d - b) < 0.42
        or min((c - a) * im.width, (d - b) * im.height) < 50
    ):
        return None
    for q in obs["boxes"]:
        u, v, w, h = q["box"]
        if (
            q["score"] >= 0.25
            and (w - u) * (h - v) > 0.02
            and not (
                a - 0.05 < (u + w) / 2 < c + 0.05 and b - 0.05 < (v + h) / 2 < d + 0.05
            )
        ):
            return None
    mask = cv2.imdecode(np.frombuffer(base64.b64decode(obs["mask"]), np.uint8), 0)
    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    # Peripheral utensils, hands and condiment cups often trigger FoodSeg.
    for i, (l, t, w, h, area) in enumerate(stats[1:], 1):
        if min(l, t, 240 - l - w, 180 - t - h) < 3 or area < 0.25 * stats[1:, 4].max():
            mask[labels == i] = 0
    x, y, X, Y = rectangle(box["box"], (240, 180), 0.14)
    if mask.sum() > 600 and mask[y:Y, x:X].sum() < mask.sum() * 0.70:
        return None
    return rectangle(box["box"], im.size, 0.05)


def repeated(im):
    # Require similar inscribed radii and persistence when the border is trimmed.
    im = im.copy()
    im.thumbnail((640, 640))
    w, h = im.size
    if min(w, h) < 75:
        return []

    def candidates(frame):
        a = np.array(frame)
        g = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)
        _, bw = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        if not bw.any() or bw.all():
            return []
        pts = peaks(frame)
        # A large continuous pale plate often produces peaks in its empty quadrants.
        if pts and bw.mean() > 255 * 2 / 3:
            return []
        if not 2 <= len(pts) <= 20:
            return []
        radii = np.array([p[2] for p in pts])
        if radii.std() / radii.mean() > 0.21 or radii.mean() < 0.052 * min(w, h):
            return []
        area = np.pi * (radii**2).sum() / w / h
        if not 0.16 <= area <= 0.80:
            return []
        return pts

    for frame in [im, ImageOps.invert(im)]:
        pts = candidates(frame)
        if not pts:
            continue
        x, y = round(w * 0.03), round(h * 0.03)
        other = candidates(frame.crop((x, y, w - x, h - y)))
        if len(pts) == len(other) and all(
            min(np.hypot(a - u - x, b - v - y) for u, v, _ in other) < 0.5 * r
            for a, b, r in pts
        ):
            return [[round(a / w, 4), round(b / h, 4)] for a, b, r in pts]
    return []


def describe(v):
    labels = [names[j] for j in np.argsort(-v) if v[j] > 0]
    if not labels:
        return "Unknown dish"
    for item in (
        "pizza",
        "noodles",
        "pasta",
        "fried rice",
        "scrambled eggs",
        "oatmeal",
        "bagels",
        "waffles",
        "brownies",
        "caesar salad",
    ):
        if any(item in l for l in labels):
            if item in ("noodles", "pasta", "fried rice") and any(
                "chicken" in l for l in labels
            ):
                return "Chicken " + item
            return next(l for l in labels if item in l)
    if (
        any(l in labels for l in ["lettuce", "mixed greens"])
        and len(labels) >= 3
        and labels[0] in ["mixed greens", "lettuce", "cucumbers", "tomatoes"]
    ):
        return "Mixed salad"
    return " & ".join(labels[:2])


def analyse(net, path, auto=True):
    t = time.perf_counter()
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    obs = extract(im, *net.net)
    r = geometry(cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR), obs, "overhead")
    p, g = np.array(obs["full"])
    rect = select(obs, im) if auto else None
    region = im.crop(rect) if rect else im
    pts = repeated(region)
    if pts:
        mask = cv2.imdecode(np.frombuffer(base64.b64decode(obs["mask"]), np.uint8), 0)
        l, t0, u, b = rect or [0, 0, im.width, im.height]
        if any(
            not mask[
                min(179, int((t0 + y * (b - t0)) * 180 / im.height)),
                min(239, int((l + x * (u - l)) * 240 / im.width)),
            ]
            for x, y in pts
        ):
            pts = []
    if rect:
        cp, cg = net.net[0].run(region)
        # Keep the full-view estimate when the crop loses a confident ingredient.
        if p.max() < 0.95 or (cp.max() >= 0.95 and np.all(cp[p >= 0.97] >= 0.6)):
            p, g = cp.astype(float), cg.astype(float)
        elif not pts:
            rect = None
            region = im
    base = apply(g * (p >= 0.85), r, net.fit)
    v = base.copy()
    core = time.perf_counter() - t
    route = bool(p.max() < 0.95 or pts)
    review = []
    unknown = []
    error = False
    dish = describe(v)
    source = "ingredient rules"
    count = None
    unit = None
    piece = None
    if route:
        try:
            buf = io.BytesIO()
            region.save(buf, "PNG")
            buf.seek(0)
            review = infer(buf, dish=not v.any() or bool(pts), pieces=bool(pts))
            z, unknown = external(review)
            if not v.any():
                v = z
            else:
                mask = (v > 0) & (z > 0)
                v[mask] = (v[mask] + z[mask]) / 2
            if review and (pts or not base.any()):
                dish = review[0]["name"].lower().strip()
                source = "Qwen dish suggestion"
            else:
                dish = describe(v)
        except Exception:
            error = True
    if pts and not error:
        # Only apply a serving multiplier for supported discrete foods.
        for terms, title, grams in [
            (
                ("dumpling", "momo", "har gow", "dim sum", "wonton", "gyoza"),
                "steamed dumpling",
                25,
            ),
            (("idli", "idly"), "idli", 25),
            (("dhokla",), "dhokla", 40),
            (("boiled egg", "hard cooked egg"), "eggs", 50),
            (("bagel",), "bagels", 95),
            (("waffle",), "waffles", 35),
            (("strawberr",), "strawberries", 12),
            (("meatball",), "meatballs", 28),
        ]:
            if any(s in dish for s in terms):
                count = len(pts)
                unit = grams
                piece = title
                j = match(title)
                if j is not None:
                    v = np.zeros_like(v)
                    v[j] = count * grams
                else:
                    v = np.zeros_like(v)
                break
    # Display-only fallback. Keep model inputs, routing and serving weights intact.
    if not rect and not pts and any(
        term in dish.lower() for term in ("rice cake", "ricecake", "mochi", "dumpling",
                                          "momo", "har gow", "dim sum", "idli", "idly")
    ):
        box = select(obs, im)
        if box:
            left, top, right, bottom = box
            local = repeated(im.crop(box))
            if local:
                mask = cv2.imdecode(np.frombuffer(base64.b64decode(obs["mask"]), np.uint8), 0)
                mapped = [[(left + x * (right - left)) / im.width,
                           (top + y * (bottom - top)) / im.height] for x, y in local]
                if all(mask[int(y * mask.shape[0]), int(x * mask.shape[1])] for x, y in mapped):
                    pts = mapped
    return dict(
        core=core,
        total=time.perf_counter() - t,
        route=route,
        error=error,
        review=review,
        unknown=unknown,
        top=float(p.max()),
        base=base.tolist(),
        final=v.tolist(),
        prob=p.tolist(),
        rim=bool(r["usable"]),
        crop=rect,
        auto=auto,
        dish=dish,
        dish_source=source,
        count=count,
        unit_g=unit,
        piece=piece,
        centres=pts,
    )
